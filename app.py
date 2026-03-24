from flask import Flask, render_template, request, send_file, jsonify
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import google.generativeai as genai
import json
import uuid
import re

app = Flask(__name__)

# ========== ضع مفتاحك هنا ==========
GOOGLE_API_KEY = "AIzaSyCikWmG1TixrG4DqdpaSaeldqQLZG_bLRo"
genai.configure(api_key=GOOGLE_API_KEY)
model = genai.GenerativeModel( gemini-1.5-flash )

UPLOAD_FOLDER =  uploads 
OUTPUT_FOLDER =  outputs 
ALLOWED_EXTENSIONS = { png ,  jpg ,  jpeg }

app.config[ UPLOAD_FOLDER ] = UPLOAD_FOLDER
app.config[ OUTPUT_FOLDER ] = OUTPUT_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

def allowed_file(filename):
    return  .  in filename and filename.rsplit( . , 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_data_with_gemini(image_path):
    try:
        img = Image.open(image_path)
        prompt = """
        استخرج من هذه الصورة:
        1. الاسم الكامل
        2. تاريخ الميلاد (بصيغة YYYY/MM/DD)
        
        الرد بهذا التنسيق فقط:
        {"name": "الاسم", "birth_date": "التاريخ"}
        """
        response = model.generate_content([prompt, img])
        text = response.text
        match = re.search(r \{.*\} , text, re.DOTALL)
        if match:
            return json.loads(match.group())
        return { name :   ,  birth_date :   }
    except Exception as e:
        print(f"خطأ: {e}")
        return { name :   ,  birth_date :   }

def find_name_and_birth_location(image_path):
    img = cv2.imread(image_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mser = cv2.MSER_create()
    regions, _ = mser.detectRegions(gray)
    
    text_regions = []
    for region in regions:
        x, y, w, h = cv2.boundingRect(region)
        if w > 50 and h > 15:
            text_regions.append({ x : x,  y : y,  w : w,  h : h})
    
    text_regions.sort(key=lambda r: r[ y ])
    
    name_region = text_regions[0] if text_regions else { x : 300,  y : 280,  w : 400,  h : 40}
    birth_region = text_regions[1] if len(text_regions) > 1 else { x : 300,  y : 340,  w : 300,  h : 35}
    
    return name_region, birth_region

def erase_text_from_image(image_path, region):
    img = cv2.imread(image_path)
    x, y, w, h = region[ x ], region[ y ], region[ w ], region[ h ]
    img[y:y+h, x:x+w] = (255, 255, 255)
    cleaned_path = image_path.replace( . ,  _cleaned. )
    cv2.imwrite(cleaned_path, img)
    return cleaned_path

def write_text_on_image(image_path, text, region, font_path, font_size=36):
    img = Image.open(image_path)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(font_path, font_size)
    except:
        font = ImageFont.load_default()
    x, y, w, h = region[ x ], region[ y ], region[ w ], region[ h ]
    draw.text((x + w - 10, y + h//2), text, fill=(0,0,0), font=font, anchor="rm")
    return img

@app.route( / )
def index():
    return render_template( index.html )

@app.route( /upload , methods=[ POST ])
def upload_file():
    if  file  not in request.files:
        return jsonify({ error :  لا يوجد ملف }), 400
    file = request.files[ file ]
    if file.filename ==   :
        return jsonify({ error :  لم يتم اختيار ملف }), 400
    if file and allowed_file(file.filename):
        filename = f"upload_{uuid.uuid4().hex[:8]}.jpg"
        filepath = os.path.join(app.config[ UPLOAD_FOLDER ], filename)
        file.save(filepath)
        
        extracted_data = extract_data_with_gemini(filepath)
        name_region, birth_region = find_name_and_birth_location(filepath)
        
        return jsonify({
             success : True,
             filename : filename,
             extracted_data : extracted_data,
             name_region : name_region,
             birth_region : birth_region
        })
    return jsonify({ error :  نوع الملف غير مدعوم }), 400

@app.route( /design , methods=[ POST ])
def design_card():
    data = request.json
    filename = data.get( filename )
    name = data.get( name )
    birth = data.get( birth )
    name_region = data.get( name_region )
    birth_region = data.get( birth_region )
    
    if not filename or not name or not birth:
        return jsonify({ error :  بيانات ناقصة }), 400
    
    filepath = os.path.join(app.config[ UPLOAD_FOLDER ], filename)
    
    cleaned_path = erase_text_from_image(filepath, name_region)
    img_with_name = write_text_on_image(cleaned_path, name, name_region, "1b.ttf", 36)
    
    temp_path = cleaned_path.replace( . ,  _temp. )
    img_with_name.save(temp_path)
    cleaned_birth_path = erase_text_from_image(temp_path, birth_region)
    final_img = write_text_on_image(cleaned_birth_path, birth, birth_region, "2b.ttf", 31)
    
    output_filename = f"output_{uuid.uuid4().hex[:8]}.jpg"
    output_path = os.path.join(app.config[ OUTPUT_FOLDER ], output_filename)
    final_img.save(output_path)
    
    for f in [cleaned_path, temp_path]:
        if os.path.exists(f):
            os.remove(f)
    
    return jsonify({ success : True,  output_file : output_filename})

@app.route( /download/<filename> )
def download_file(filename):
    filepath = os.path.join(app.config[ OUTPUT_FOLDER ], filename)
    return send_file(filepath, as_attachment=True)

if __name__ ==  __main__ :
    print("🚀 الموقع شغال على http://localhost:5000")
    app.run(debug=True)