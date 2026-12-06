# Phục vụ tệp tĩnh trực tiếp và quan hệ với reverse proxy

## 1. Vai trò của Nginx khi phục vụ nội dung tĩnh

Một website thường có hai nhóm nội dung:

- **Tệp tĩnh:** HTML, CSS, JavaScript, ảnh, font, PDF và các tệp đã được tạo sẵn trên filesystem hoặc storage.
- **Nội dung động:** API, trang render theo dữ liệu người dùng, truy vấn database, đăng nhập, giỏ hàng hoặc xử lý giao dịch.

Nginx có thể đọc tệp tĩnh trực tiếp từ filesystem và trả về client mà không chuyển request qua ứng dụng backend. Với nội dung động, Nginx thường làm reverse proxy để chuyển request tới một hoặc nhiều upstream.

```text
                       Client
                          |
                          v
                    Nginx :443
                          |
             +------------+------------+
             |                         |
       Request /assets/...       Request /api/...
             |                         |
             v                         v
       Static file handler        Reverse proxy
             |                         |
             v                         v
    /srv/www/site/public/       Application upstream
    CSS, JS, images, fonts       API / business logic
             |                         |
             +------------+------------+
                          |
                          v
                       Response
```

Phục vụ tệp tĩnh trực tiếp giúp giảm request vào backend, tránh dùng worker hoặc connection database cho thao tác đọc file, đồng thời tận dụng sendfile, cache header, conditional request và range request. Backend có thể tập trung vào nghiệp vụ động.

Bài thuộc chương **Nội dung tĩnh** của module NETWORK_PROXY_NGINX. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Cấu hình Nginx phục vụ tệp trực tiếp bằng root và alias.
2. Hiểu cách Nginx ghép URI với đường dẫn filesystem.
3. Dự đoán kết quả chọn location khi static path và proxy path cùng tồn tại.
4. Dùng try_files, index và named location để phục vụ file hoặc chuyển request sang backend.
5. Phân biệt fallback cho SPA với fallback tới ứng dụng server-side.
6. Cấu hình MIME type, cache header, conditional request và range request.
7. Dùng compression và tối ưu truyền tệp phù hợp.
8. Bảo vệ file nhạy cảm, thư mục ẩn và đường dẫn filesystem.
9. Kiểm tra lỗi 403/404, quyền truy cập file, log và hành vi reverse proxy.

## 2. Static content và reverse proxy giải quyết hai loại request khác nhau

Một virtual host có thể phục vụ tệp tĩnh và proxy nội dung động trong cùng một server block.

| Request | Cách xử lý thường phù hợp | Ví dụ |
|---|---|---|
| /assets/app.css | Đọc trực tiếp từ filesystem | CSS đã build |
| /images/logo.svg | Đọc trực tiếp từ filesystem | Logo |
| /downloads/manual.pdf | Đọc trực tiếp hoặc qua storage nội bộ | Tài liệu tải xuống |
| /api/orders | Reverse proxy tới backend | API nghiệp vụ |
| /login | Reverse proxy hoặc ứng dụng render | Xác thực |
| /dashboard | Static SPA shell hoặc backend render | Giao diện động |

Một request static thường chỉ cần Nginx tìm được file, có quyền đọc và trả response. Request dynamic cần backend khỏe, kết nối upstream, ứng dụng xử lý và có thể truy cập database hoặc dịch vụ khác.

Không nên proxy mọi request chỉ vì ứng dụng có backend. Nếu file CSS đã nằm trong thư mục public, chuyển nó qua backend thường làm tăng hop, tải ứng dụng và độ trễ. Ngược lại, không nên phục vụ trực tiếp file riêng tư chỉ vì file có trên disk. Tệp cần xác thực hoặc kiểm tra quyền nên đi qua ứng dụng, hoặc dùng cơ chế internal redirect được kiểm soát như X-Accel-Redirect.

## 3. root: ghép URI vào document root

Directive root đặt thư mục gốc dùng để tạo đường dẫn filesystem. Nginx nối giá trị root với URI của request.

Ví dụ:

```nginx
server {
    listen 80;
    server_name www.example.test;

    root /srv/www/site/public;
    index index.html;
}
```

Nếu client yêu cầu:

```http
GET /images/logo.svg HTTP/1.1
Host: www.example.test
```

Nginx tìm file:

```text
/srv/www/site/public/images/logo.svg
```

Công thức khái niệm:

```text
filesystem path = root + request URI
/srv/www/site/public + /images/logo.svg
= /srv/www/site/public/images/logo.svg
```

root có thể được đặt ở context được directive hỗ trợ như http, server hoặc location. Đặt ở server thường giúp các location dùng chung một document root; location cụ thể có thể đặt root khác khi có nhu cầu.

### 3.1. Cấu trúc thư mục ví dụ

```text
/srv/www/site/
└── public/
    ├── index.html
    ├── favicon.ico
    ├── assets/
    │   ├── app.8f31c2.css
    │   └── app.2a9d11.js
    ├── images/
    │   └── logo.svg
    └── downloads/
        └── guide.pdf
```

Với root /srv/www/site/public, URI /images/logo.svg ánh xạ tới /srv/www/site/public/images/logo.svg. Nginx cần quyền traverse các thư mục cha và quyền đọc file. Đường dẫn đúng nhưng worker process không có quyền đọc vẫn có thể trả 403.

root là đường dẫn filesystem, không phải URL public. Nếu file nằm trên object storage hoặc CDN từ xa, cần thiết kế origin/storage integration hoặc reverse proxy phù hợp; root không tự tải file qua HTTP.

## 4. alias: thay thế phần prefix của location

alias ánh xạ một location tới một thư mục hoặc file khác. Khác với root, alias **thay thế phần URI đã khớp location** bằng đường dẫn alias.

Ví dụ:

```nginx
location /media/ {
    alias /srv/cdn/media/;
}
```

Request /media/products/item-01.jpg được ánh xạ tới:

```text
/srv/cdn/media/products/item-01.jpg
```

So sánh:

| Request URI | Với root /srv/www/site/public | Với alias của /media/ |
|---|---|---|
| /media/a.jpg | /srv/www/site/public/media/a.jpg | /srv/cdn/media/a.jpg |
| /media/2026/a.jpg | /srv/www/site/public/media/2026/a.jpg | /srv/cdn/media/2026/a.jpg |

Dùng alias khi URL prefix không trùng cấu trúc thư mục trên disk, hoặc khi cần ánh xạ một vùng URL tới thư mục riêng.

### 4.1. Dấu slash cuối cần nhất quán

Với location dạng prefix trỏ tới thư mục, thường viết cả hai phía có dấu slash cuối:

```nginx
location /media/ {
    alias /srv/cdn/media/;
}
```

Điều này giúp phần prefix được thay thế rõ ràng. Cấu hình sai dấu slash có thể tạo đường dẫn không như mong đợi hoặc gây lỗi khi Nginx ghép phần URI còn lại.

### 4.2. alias với regex location

Nếu dùng alias trong regex location, cấu hình cần capture phần đường dẫn và tham chiếu capture đó trong alias:

```nginx
location ~ ^/users/(?<user_id>[0-9]+)/files/(.+)$ {
    alias /srv/user-files/$user_id/$2;
}
```

Ví dụ chỉ minh họa kỹ thuật capture; khi triển khai cần kiểm tra pattern, tên capture, quyền truy cập và cách chuẩn hóa đường dẫn. Với cấu trúc đơn giản, prefix location thường dễ đọc và ít lỗi hơn.

Không thay root bằng alias theo cảm tính. Hãy xác định URI nào được giữ lại và phần nào được thay thế, sau đó kiểm tra bằng một request cụ thể.

## 5. location matching: Nginx chọn nơi xử lý request

Trong cùng một server block, Nginx dùng thuật toán chọn location. Việc chọn sai location có thể khiến file tĩnh bị gửi vào backend, route API bị tìm trên filesystem hoặc quy tắc bảo vệ file bị bỏ qua.

Các dạng phổ biến:

| Cú pháp | Ý nghĩa |
|---|---|
| location = /path | Khớp chính xác URI |
| location ^~ /prefix/ | Prefix ưu tiên; nếu được chọn, bỏ qua bước tìm regex |
| location /prefix/ | Prefix thông thường |
| location ~ regex | Regex phân biệt hoa/thường |
| location ~* regex | Regex không phân biệt hoa/thường |
| location / | Prefix rộng nhất, thường làm fallback |

Quy trình khái quát:

1. Nginx kiểm tra exact location có modifier bằng dấu bằng.
2. Nếu không khớp, tìm prefix dài nhất.
3. Nếu prefix dài nhất có modifier ^~, dùng prefix đó và không xét regex.
4. Nếu không có ^~, Nginx xét regex location theo thứ tự khai báo; regex đầu tiên khớp được chọn.
5. Nếu không regex nào khớp, dùng prefix dài nhất đã tìm được.

Ví dụ:

```nginx
location = /healthz {
    return 200 "ok\n";
}

location /assets/ {
    root /srv/www/site/public;
}

location ~* \.(?:css|js|png|jpg|svg)$ {
    expires 1h;
}

location / {
    proxy_pass http://app_pool;
}
```

Request /assets/app.css có thể được xử lý bởi regex theo đuôi file vì prefix /assets/ không dùng ^~. Nếu muốn prefix assets được ưu tiên trước regex khác, có thể dùng location ^~ /assets/; nhưng phải cân nhắc các regex bảo mật như chặn file ẩn. Một ^~ quá rộng có thể khiến regex deny không được xét.

### 5.1. Vì sao location matching quan trọng với static content?

Giả sử có:

```nginx
location /api/ {
    proxy_pass http://app_pool;
}

location / {
    root /srv/www/site/public;
    try_files $uri $uri/ =404;
}
```

Request /api/orders đi vào location /api/ và được proxy. Request /assets/app.css đi vào location / và được tìm trong document root.

Nếu thêm một regex location xử lý đuôi .css, .js, .jpg, regex có thể được chọn thay prefix / trừ khi prefix dùng ^~. Khi có nhiều quy tắc static, proxy, deny và cache, cần xem toàn bộ tập location thay vì chỉ đọc một block riêng lẻ.

## 6. try_files: kiểm tra file trước khi fallback

Directive try_files kiểm tra lần lượt sự tồn tại của file/directory theo root hoặc alias hiện hành. Nếu không tìm thấy, Nginx có thể chuyển nội bộ tới URI, named location hoặc trả status.

Ví dụ static-only:

```nginx
server {
    root /srv/www/site/public;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Ý nghĩa:

- Thử file tương ứng với biến $uri.
- Nếu không có, thử directory $uri/.
- Nếu cả hai không tồn tại, trả 404.

Ví dụ static kết hợp backend:

```nginx
location / {
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_pool;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

Nginx phục vụ file tồn tại trực tiếp. Nếu URI không tương ứng file hoặc directory, request được chuyển nội bộ tới named location @application, nơi Nginx proxy tới backend.

### 6.1. Tách assets để file thiếu không rơi vào backend

Một cấu hình thực tế nên tách đường dẫn assets:

```nginx
location /assets/ {
    root /srv/www/site/public;
    try_files $uri =404;
}

location /api/ {
    proxy_pass http://app_pool;
}

location / {
    root /srv/www/site/public;
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_pool;
}
```

Nếu /assets/missing.css không tồn tại, Nginx trả 404 ngay. Điều này tránh backend nhận một request file tĩnh sai đường dẫn và vô tình trả HTML của ứng dụng với status 200.

try_files không tự xác thực người dùng hoặc quyết định quyền nghiệp vụ. Nó chỉ kiểm tra đường dẫn file/directory và chọn hành động tiếp theo.

### 6.2. try_files và internal redirect

Tham số cuối của try_files có thể là URI, named location hoặc status. Khi chuyển tới URI khác, Nginx có thể thực hiện internal redirect và chọn location lại theo URI mới.

Điều này cũng liên quan đến index: khi một directory request được giải quyết bằng index file, Nginx có thể chuyển nội bộ tới URI của index, sau đó chọn location tương ứng lần nữa.

## 7. index và xử lý directory request

Khi client yêu cầu một directory như /, Nginx có thể trả file index nếu được cấu hình:

```nginx
server {
    root /srv/www/site/public;
    index index.html index.htm;
}
```

Request / tìm file index trong document root. Request /docs/ có thể tìm:

```text
/srv/www/site/public/docs/index.html
/srv/www/site/public/docs/index.htm
```

Nếu không có index và autoindex tắt, Nginx thường không hiển thị danh sách file; request directory có thể trả 403. Không bật directory listing chỉ để che lỗi thiếu index.

### 7.1. Directory slash và redirect

Nginx thường chuẩn hóa request directory bằng dấu slash cuối khi cần xử lý index. Nếu người dùng truy cập /docs trong khi thư mục thực là docs/, Nginx có thể redirect sang /docs/ để giữ URL nhất quán. Hãy kiểm tra redirect và canonical URL, nhất là khi ứng dụng tạo link tương đối.

### 7.2. autoindex

autoindex có thể tạo danh sách file của directory:

```nginx
location /public-downloads/ {
    root /srv/www/site;
    autoindex on;
}
```

Chỉ bật khi directory listing là tính năng được chủ động yêu cầu. Nếu không, giữ autoindex off để tránh vô tình tiết lộ tên file, cấu trúc thư mục hoặc bản backup.

## 8. Kết hợp static content và reverse proxy trong một virtual host

Ví dụ hoàn chỉnh:

```nginx
upstream app_pool {
    server 127.0.0.1:9000;
    server 127.0.0.1:9001;
}

server {
    listen 80;
    server_name app.example.test;

    root /srv/www/app/public;
    index index.html;

    # Assets build sẵn: chỉ phục vụ file tồn tại.
    location /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }

    # API luôn đi tới ứng dụng.
    location /api/ {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # File tồn tại được phục vụ trực tiếp; route động fallback backend.
    location / {
        try_files $uri $uri/ @application;
    }

    location @application {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Luồng xử lý:

- /assets/app.js: Nginx tìm file trong /srv/www/app/public/assets/app.js; thiếu file thì 404.
- /api/orders: location /api/ được chọn và request đi tới upstream.
- /about.html: nếu file tồn tại, Nginx trả trực tiếp.
- /account/profile: nếu không có file hoặc directory, Nginx chuyển sang named location @application.

Mẫu này giúp phân tách static assets, API và route động. Khi triển khai production, frontend TLS có thể được thêm vào server HTTPS; việc phục vụ file tĩnh không yêu cầu một cơ chế reverse proxy riêng.

### 8.1. proxy_pass có URI và không có URI

Trong HTTP proxy, phần URI ở cuối proxy_pass ảnh hưởng cách Nginx chuyển path. Ví dụ:

```nginx
location /api/ {
    proxy_pass http://app_pool;
}
```

Nginx chuyển URI request tới upstream theo cách giữ phần URI tương ứng. Còn:

```nginx
location /api/ {
    proxy_pass http://app_pool/;
}
```

phần prefix /api/ được thay bằng / theo quy tắc proxy_pass trong prefix location. Điều này có thể thay đổi route backend nhận. Khi static fallback dùng named location, cấu hình proxy cũng cần được kiểm tra với URI ứng dụng mong đợi.

## 9. SPA fallback và server-side fallback

Hai kiểu fallback thường bị nhầm lẫn.

### 9.1. Single Page Application (SPA)

Một SPA có thể chỉ có một file HTML shell; router phía browser xử lý các path như /users/42 hoặc /settings.

```nginx
server {
    root /srv/www/spa/dist;
    index index.html;

    location /api/ {
        proxy_pass http://api_pool;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Nếu /users/42 không phải file/directory thật, Nginx trả nội dung /index.html; browser JavaScript đọc URL và render route. API cần location riêng để request /api/... không bị trả HTML shell.

### 9.2. Ứng dụng server-side

Nếu route /users/42 cần backend truy vấn dữ liệu và render response, dùng named location proxy fallback:

```nginx
location / {
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_pool;
}
```

Không dùng /index.html fallback cho ứng dụng server-side nếu route phải được xử lý bởi backend. Ngược lại, không proxy mọi route SPA vào backend nếu static shell đã được build sẵn và browser router chịu trách nhiệm.

## 10. MIME type và Content-Type

Khi trả file, Nginx cần gửi Content-Type phù hợp. Ví dụ CSS là text/css, JavaScript là MIME JavaScript phù hợp, PNG là image/png, SVG là image/svg+xml.

Cấu hình thường có:

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
}
```

File mime.types ánh xạ phần mở rộng sang MIME type. Nếu không có mapping, default_type được sử dụng. Đường dẫn file MIME types tùy package; hãy kiểm tra file được cài cùng Nginx.

| Phần mở rộng | Content-Type ví dụ |
|---|---|
| .html | text/html |
| .css | text/css |
| .js | application/javascript hoặc MIME JavaScript phù hợp |
| .json | application/json |
| .svg | image/svg+xml |
| .png | image/png |
| .jpg | image/jpeg |
| .pdf | application/pdf |
| .woff2 | font/woff2 |

Nếu browser tải file thay vì render, hoặc JavaScript bị từ chối do MIME, hãy kiểm tra response header Content-Type, file mime.types và default_type. Không sửa bằng cách gán tất cả file thành text/plain.

## 11. Conditional request, ETag và Range

Nginx static file handler hỗ trợ các cơ chế HTTP giúp tiết kiệm băng thông.

### 11.1. Last-Modified và If-Modified-Since

Response static thường có thể chứa Last-Modified. Browser gửi lại If-Modified-Since khi kiểm tra file đã thay đổi chưa. Nếu file không đổi, Nginx có thể trả 304 Not Modified mà không gửi lại toàn bộ nội dung.

### 11.2. ETag và If-None-Match

ETag là validator đại diện phiên bản representation. Client gửi If-None-Match; nếu ETag vẫn khớp, server có thể trả 304. Có thể bật/tắt ETag bằng directive etag theo nhu cầu, nhưng không nên tắt chỉ vì chưa hiểu header.

### 11.3. Range request

Client có thể chỉ yêu cầu một phần file:

```http
GET /downloads/video.mp4 HTTP/1.1
Range: bytes=0-1023
```

Server có thể trả 206 Partial Content kèm Content-Range. Range hữu ích cho resume download, media seeking và tải file lớn. Static handler có thể xử lý trực tiếp range request.

| Response | Ý nghĩa thường gặp |
|---|---|
| 200 OK | Trả representation đầy đủ |
| 206 Partial Content | Trả phần byte được yêu cầu |
| 304 Not Modified | Client có thể dùng bản cache đã có |
| 416 Range Not Satisfiable | Range không hợp lệ hoặc nằm ngoài kích thước representation |

Dùng curl -I để xem header; dùng curl với header Range để kiểm tra range. Không dùng status 200 làm bằng chứng mọi conditional/range request đều được xử lý đúng.

## 12. Cache header cho static assets

Nginx có thể đặt cache policy qua HTTP response header. Cache ở browser/CDN khác với cache proxy của Nginx: header điều khiển việc client và intermediary lưu response, còn proxy_cache là cơ chế Nginx cache response từ upstream.

### 12.1. Assets có tên file fingerprint

Các file build có hash trong tên, ví dụ:

```text
app.8f31c2.css
vendor.2a9d11.js
logo.4e91aa.svg
```

Khi nội dung thay đổi, build tạo tên file mới. Các URL cũ không bị thay đổi nội dung, nên có thể cache dài:

```nginx
location /assets/ {
    try_files $uri =404;
    add_header Cache-Control "public, max-age=31536000, immutable";
}
```

immutable gợi ý browser không cần revalidate file trong thời gian freshness nếu URL không đổi. Chỉ áp dụng cache dài khi tên file thực sự được version hóa/fingerprint và có quy trình build/deploy đúng.

### 12.2. HTML entry point thường cần revalidate

File index.html thường trỏ tới tên asset mới sau mỗi lần deploy. Nếu cache HTML quá lâu, browser có thể tiếp tục tham chiếu file cũ đã bị xóa.

Ví dụ:

```nginx
location = /index.html {
    add_header Cache-Control "no-cache";
}
```

no-cache cho phép lưu response nhưng yêu cầu revalidate trước khi dùng bản cache; nó khác no-store, vốn chỉ thị không lưu. Với nội dung nhạy cảm, policy có thể cần private hoặc no-store theo yêu cầu dữ liệu.

### 12.3. expires và add_header

Directive expires có thể tạo Expires và Cache-Control: max-age=...:

```nginx
location ~* \.(?:css|js|png|jpg|svg|woff2)$ {
    expires 7d;
}
```

Có thể dùng add_header Cache-Control để đặt policy chi tiết hơn. Tránh tạo nhiều header Cache-Control mâu thuẫn bằng cách kết hợp expires và add_header mà không hiểu kết quả. add_header cũng có quy tắc kế thừa: giá trị ở cấp cha chỉ được kế thừa khi cấp hiện tại không khai báo add_header nào; hãy kiểm tra cấu hình thực tế nếu có header chung ở server/http.

Không đặt public, immutable cho response chứa dữ liệu riêng tư của user. Cache policy phải phản ánh quyền truy cập và khả năng thay đổi nội dung.

## 13. Compression và tối ưu truyền tệp

### 13.1. gzip động

Nginx có thể nén response phù hợp bằng gzip:

```nginx
http {
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types
        text/css
        application/javascript
        application/json
        image/svg+xml;
}
```

HTML thường được module gzip xử lý khi bật. gzip_types bổ sung các MIME type khác. Nén giúp giảm băng thông cho text-based assets nhưng tiêu thụ CPU; ảnh JPEG/PNG, video hoặc file đã nén thường không hưởng lợi nhiều.

gzip_vary on giúp response có Vary: Accept-Encoding, để cache phân biệt representation nén và không nén.

### 13.2. gzip_static

Nếu build pipeline đã tạo file .gz cạnh file gốc, module gzip_static có thể phục vụ bản nén sẵn:

```nginx
location /assets/ {
    gzip_static on;
    try_files $uri =404;
}
```

Module ngx_http_gzip_static_module có thể cần được build hoặc nạp riêng tùy package. Không giả định directive này luôn có sẵn. Bản nén phải tương ứng chính xác với file gốc và được deploy cùng nhau.

### 13.3. sendfile và tcp_nopush

Các tối ưu thường dùng cho static delivery:

```nginx
http {
    sendfile on;
    tcp_nopush on;
}
```

- sendfile on cho phép Nginx dùng cơ chế sendfile của hệ điều hành để truyền dữ liệu file hiệu quả hơn trong các điều kiện hỗ trợ.
- tcp_nopush on có thể tối ưu cách gửi header và dữ liệu file theo packet khi kết hợp sendfile trên nền tảng hỗ trợ.

Đây không phải giải pháp thay thế cho kiểm thử hiệu năng. Hành vi phụ thuộc OS, filesystem, storage, TLS, kích thước file và network path.

### 13.4. open_file_cache

Với workload có nhiều file tĩnh và tần suất truy cập cao, có thể cân nhắc cache metadata/file descriptor:

```nginx
http {
    open_file_cache max=10000 inactive=30s;
    open_file_cache_valid 60s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;
}
```

Các giá trị chỉ là ví dụ. Cache này lưu thông tin file mở và lỗi tra cứu theo cơ chế Nginx; nó không phải cache nội dung HTTP giống proxy_cache. Cần cân nhắc cập nhật file, deploy atomic và thời gian metadata có hiệu lực.

## 14. Bảo vệ filesystem và nội dung không được public

Phục vụ file trực tiếp nghĩa là Nginx có thể đọc đường dẫn mà cấu hình cho phép ánh xạ tới. Cần giới hạn document root ở thư mục public được thiết kế rõ ràng.

### 14.1. Không đặt document root ở thư mục source/project

Không nên đặt document root ở thư mục dự án còn chứa .env, file cấu hình, source code, backup hoặc dữ liệu riêng tư.

Nên tạo thư mục public riêng:

```text
/srv/www/app/
├── .env
├── config/
├── private/
└── public/
    ├── index.html
    └── assets/
```

và cấu hình:

```nginx
root /srv/www/app/public;
```

Chỉ nội dung được phép công khai mới được đặt trong document root.

### 14.2. Chặn file ẩn và file backup

Ví dụ:

```nginx
# Chặn đường dẫn file/thư mục ẩn, ngoại trừ .well-known.
location ~ /\.(?!well-known) {
    deny all;
}

# Chặn các đuôi backup thường gặp.
location ~* \.(?:bak|old|orig|swp|sql|env)$ {
    deny all;
}
```

Regex cần được kiểm tra cùng thứ tự và các location khác. Nếu một prefix location dùng ^~, Nginx có thể không xét regex deny; tránh tạo prefix ^~ rộng khiến quy tắc bảo vệ bị bỏ qua. Không dựa duy nhất vào regex: cách an toàn nhất vẫn là không đặt secret/backup trong document root.

### 14.3. autoindex và file riêng tư

Giữ directory listing tắt trừ khi có yêu cầu rõ ràng:

```nginx
autoindex off;
```

Với file riêng tư, không dùng URL public trỏ trực tiếp tới thư mục chứa dữ liệu. Một phương án là backend xác thực user rồi trả header X-Accel-Redirect tới location nội bộ:

```nginx
location /_protected_files/ {
    internal;
    alias /srv/private-files/;
}
```

Backend chỉ gửi X-Accel-Redirect: /_protected_files/report.pdf sau khi đã xác minh quyền. Request client gọi trực tiếp /_protected_files/report.pdf sẽ không được phục vụ vì location có internal. Nginx đọc file sau internal redirect và gửi tới client.

Cơ chế này giúp backend giữ quyền quyết định truy cập trong khi Nginx đảm nhiệm truyền file lớn. Phải bảo đảm header nội bộ chỉ do backend tin cậy tạo ra và mapping path không cho phép truy cập file ngoài vùng cho phép.

### 14.4. Quyền filesystem và symlink

Worker process của Nginx cần:

- Quyền execute/traverse trên từng thư mục cha.
- Quyền read trên file.
- Quyền phù hợp với SELinux/AppArmor hoặc cơ chế bảo vệ tương đương.
- Đường dẫn mount/storage sẵn sàng và có quyền truy cập.

Khi gặp 403, kiểm tra quyền từng thành phần đường dẫn bằng lệnh namei -l /srv/www/app/public/assets/app.css và log Nginx. Không sửa bằng chmod -R 777; hãy cấp quyền tối thiểu cho user/group chạy Nginx.

Nếu ứng dụng cho phép upload file hoặc symlink trong vùng public, đánh giá nguy cơ symlink trỏ ra ngoài document root. Nginx có directive disable_symlinks để giới hạn cách xử lý symlink trong các trường hợp được hỗ trợ; cần kiểm tra tác động tới filesystem và hiệu năng trước khi bật.

## 15. Log và chẩn đoán lỗi static content

Một access log cơ bản có thể cho biết file request trả status nào và mất bao lâu:

```nginx
log_format static_diag
    '$remote_addr "$request" status=$status '
    'bytes=$body_bytes_sent request_time=$request_time '
    'referer="$http_referer" user_agent="$http_user_agent"';

access_log /var/log/nginx/static_access.log static_diag;
error_log  /var/log/nginx/error.log warn;
```

Tránh ghi cookie, authorization token hoặc dữ liệu riêng tư không cần thiết. Với static assets, thường không cần log nội dung file.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| 404 | File không tồn tại, root/alias sai, URI bị rewrite | Kiểm tra URI, document root và filesystem path |
| 403 | Permission/traverse thiếu, directory không có index, deny rule hoặc SELinux/AppArmor | Error log, namei -l, security policy |
| CSS/JS tải về thay vì render | MIME type sai hoặc default_type không phù hợp | Response Content-Type, mime.types |
| API trả HTML index | SPA fallback áp dụng cả /api/ | Tạo location /api/ riêng |
| File static đi vào backend | Regex/location matching hoặc try_files fallback | nginx -T, upstream log và location precedence |
| File không cập nhật sau deploy | Cache browser/CDN hoặc URL không fingerprint | Cache-Control, ETag, versioned asset name |
| 304 lặp lại | Conditional request/revalidation bình thường hoặc validator không như mong muốn | ETag, Last-Modified, request headers |
| Download resume không hoạt động | Range header bị bỏ qua ở một lớp hoặc response không hỗ trợ | Range, Content-Range, status 206/416 |
| 502/504 | Request rơi vào reverse proxy hoặc backend lỗi | upstream address/status/time và error log |
| File ẩn bị truy cập được | Regex deny bị bypass bởi location precedence hoặc file đặt trong public root | Kiểm tra ^~, regex order và document root |

### Quy trình điều tra

1. Dùng nginx -T để xác nhận server block, root, alias, location và include thực tế.
2. Xác định location được chọn cho URI gặp lỗi.
3. Tính đường dẫn filesystem theo quy tắc root hoặc alias.
4. Kiểm tra file có tồn tại và Nginx worker có quyền đọc/traverse không.
5. Kiểm tra Content-Type, cache header, ETag, Last-Modified và Range nếu lỗi liên quan browser.
6. Nếu request được proxy, xem upstream address/status/time và log backend.
7. Chỉ reload sau khi nginx -t thành công.

nginx -t xác nhận cú pháp và cấu hình có thể được nạp; nó không chứng minh mọi file đều tồn tại, mọi quyền filesystem đều đúng hoặc backend hoạt động.

## 16. Lab: static files và API trong cùng virtual host

Lab tạo một thư mục public, một backend Node.js nhỏ và Nginx làm static server/reverse proxy. Các lệnh dưới đây là hướng dẫn thực hành; chưa được chạy trên môi trường thực tế trong lúc soạn bài.

### 16.1. Tạo cây thư mục và file tĩnh

```bash
mkdir -p /tmp/nginx-static-lab/public/assets
mkdir -p /tmp/nginx-static-lab/media

cat > /tmp/nginx-static-lab/public/index.html <<'EOF'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Nginx static lab</title>
  <link rel="stylesheet" href="/assets/site.css">
</head>
<body>
  <h1>Nginx phục vụ file tĩnh</h1>
  <p>CSS được đọc trực tiếp từ filesystem.</p>
  <p><a href="/api/hello">Gọi backend API</a></p>
</body>
</html>
EOF

cat > /tmp/nginx-static-lab/public/assets/site.css <<'EOF'
body { font-family: sans-serif; margin: 2rem; }
h1 { color: #245; }
EOF

printf 'media file from alias\n' > /tmp/nginx-static-lab/media/example.txt
```

Trong lab, thư mục public là document root. Thư mục media nằm ngoài public root để minh họa alias.

### 16.2. Chạy backend động

Mở terminal và chạy Node.js backend ở port 19000:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "application/json" });
  res.end(JSON.stringify({
    backend: "application",
    path: req.url,
    message: "response from reverse proxy"
  }) + "\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("application backend on 127.0.0.1:19000");
});
'
```

Backend này chỉ dùng để kiểm tra proxy route. Nó không có authentication, database hoặc logic production.

### 16.3. Cấu hình Nginx

Đặt server block sau trong context http:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name static-lab.test;

    root /tmp/nginx-static-lab/public;
    index index.html;

    location /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=3600";
    }

    location /media/ {
        alias /tmp/nginx-static-lab/media/;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location / {
        try_files $uri $uri/ @application;
    }

    location @application {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
    }
}
```

Trong lab:

- / được xử lý bằng index.html.
- /assets/site.css được Nginx phục vụ trực tiếp.
- /media/example.txt được ánh xạ qua alias.
- /api/hello được chuyển tới Node.js backend.
- /unknown/route không có file nên fallback tới named location @application.

### 16.4. Kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Chỉ reload khi nginx -t thành công. Nếu cổng đã được sử dụng, đổi đồng bộ Nginx và backend. Nếu Nginx chạy trong container, 127.0.0.1 trong container không mặc nhiên trỏ tới host hoặc container khác.

### 16.5. Kiểm thử static, alias và proxy

```bash
curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/assets/site.css

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/media/example.txt

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/api/hello

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/unknown/route
```

Quan sát:

- HTML/CSS/media trả nội dung từ filesystem.
- API và unknown route trả JSON từ backend.
- /assets/missing.css phải trả 404 vì location assets không fallback tới ứng dụng.

### 16.6. Kiểm tra cache, MIME và Range

```bash
curl -I -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/assets/site.css

curl -i -H 'Host: static-lab.test' \
  -H 'Range: bytes=0-9' \
  http://127.0.0.1:18080/assets/site.css
```

Kiểm tra Content-Type, Cache-Control, Last-Modified, ETag nếu được gửi và status Range. File CSS ngắn có thể trả 206 Partial Content nếu range hợp lệ.

Để kiểm tra conditional request, sao chép ETag từ response rồi gửi:

```bash
curl -i -H 'Host: static-lab.test' \
  -H 'If-None-Match: "ETAG_VALUE_FROM_RESPONSE"' \
  http://127.0.0.1:18080/assets/site.css
```

Thay ETAG_VALUE_FROM_RESPONSE bằng giá trị thật. Nếu validator còn khớp và request không yêu cầu representation khác, response có thể là 304 Not Modified.

### 16.7. Dọn lab

Dừng backend Node.js bằng Ctrl+C. Gỡ riêng server block lab, chạy nginx -t rồi reload cấu hình hợp lệ. Chỉ xóa thư mục thử nghiệm do bạn tạo sau khi không còn cấu hình tham chiếu tới nó; không sửa/xóa cấu hình production ngoài phạm vi.

## 17. Bài tập tự kiểm tra

### Bài 1 — root mapping

Với root /srv/www/site/public, request /images/a.png ánh xạ tới file nào?

**Đáp án:** /srv/www/site/public/images/a.png, vì Nginx nối URI vào root.

### Bài 2 — alias mapping

Với:

```nginx
location /media/ {
    alias /srv/cdn/media/;
}
```

request /media/a.jpg ánh xạ tới đâu?

**Đáp án:** /srv/cdn/media/a.jpg; alias thay prefix /media/ bằng /srv/cdn/media/.

### Bài 3 — try_files

try_files $uri $uri/ =404 làm gì khi file không tồn tại?

**Đáp án:** thử file, thử directory, rồi trả 404 nếu cả hai không tồn tại.

### Bài 4 — API và SPA fallback

Một SPA dùng try_files $uri $uri/ /index.html. Vì sao cần location /api/ riêng?

**Đáp án:** để API không bị trả HTML shell của SPA khi URI API không phải file trên filesystem.

### Bài 5 — Static file missing

/assets/missing.js không tồn tại. Vì sao nên để location assets trả 404 thay vì fallback backend?

**Đáp án:** tránh backend trả HTML hoặc response động với status 200 cho một URL asset bị thiếu, giúp phát hiện lỗi deploy/cache rõ ràng.

### Bài 6 — Location precedence

Prefix /assets/ và regex kết thúc bằng .css cùng khớp. Regex có thể được chọn không?

**Đáp án:** có, nếu prefix không dùng ^~; sau khi tìm prefix dài nhất, Nginx xét regex theo thứ tự khai báo. ^~ có thể ngăn bước regex.

### Bài 7 — Cache policy

Có nên đặt public, max-age=31536000, immutable cho index.html của SPA không?

**Đáp án:** thường không. HTML entry point có thể đổi sau deploy và tham chiếu asset mới; thường dùng no-cache để revalidate. Cache dài phù hợp hơn với asset có fingerprint trong tên.

### Bài 8 — MIME type

CSS được trả với Content-Type application/octet-stream. Cần kiểm tra gì?

**Đáp án:** mime.types, directive types và default_type; không gán mọi file thành cùng một MIME type.

### Bài 9 — 403 khi file tồn tại

File có thật nhưng Nginx trả 403. Những nguyên nhân nào cần kiểm tra?

**Đáp án:** quyền đọc file, quyền traverse thư mục cha, directory thiếu index, deny rule và SELinux/AppArmor.

### Bài 10 — Private file

Một file báo cáo chỉ user đã đăng nhập mới được tải. Có nên đặt file trong public root và chỉ dựa vào URL khó đoán không?

**Đáp án:** không. Dùng backend xác thực/quyết định quyền rồi stream file hoặc phát X-Accel-Redirect tới internal location.

### Bài 11 — Conditional request

Client gửi If-None-Match khớp ETag hiện tại. Response nào có thể được trả?

**Đáp án:** 304 Not Modified, cho phép client dùng representation đã cache.

### Bài 12 — Range request

Client gửi Range: bytes=0-99. Status thành công thường gặp là gì?

**Đáp án:** 206 Partial Content, kèm Content-Range cho phần byte được trả.

## 18. Checklist và tài liệu tham khảo

Trước khi triển khai static content cùng reverse proxy, hãy kiểm tra:

- [ ] root trỏ đúng thư mục public; không để source, secret, backup hoặc dữ liệu riêng tư trong document root.
- [ ] Dùng alias khi cần thay prefix URL; kiểm tra dấu slash và đường dẫn filesystem thực.
- [ ] Đã hiểu exact, prefix, ^~ và regex location precedence.
- [ ] Assets có location riêng và file thiếu trả 404 phù hợp.
- [ ] API có location riêng, không bị SPA fallback nuốt request.
- [ ] try_files có fallback đúng mục tiêu: status, SPA index hoặc named proxy location.
- [ ] index và autoindex phù hợp; directory listing không bị bật ngoài ý muốn.
- [ ] MIME types, Content-Type, ETag, Last-Modified và Range hoạt động đúng.
- [ ] Cache policy phân biệt asset fingerprint, HTML entry point và dữ liệu riêng tư.
- [ ] Compression chỉ áp dụng cho MIME type phù hợp; module gzip_static đã được xác nhận nếu dùng.
- [ ] sendfile, open_file_cache và các tối ưu được đo bằng workload thật.
- [ ] File ẩn, file backup và thư mục nhạy cảm không public.
- [ ] Worker Nginx có quyền tối thiểu để đọc/traverse filesystem.
- [ ] Nếu dùng X-Accel-Redirect, location có internal và backend chỉ phát header sau xác thực.
- [ ] Log đủ chẩn đoán nhưng không chứa token/cookie hoặc nội dung nhạy cảm.
- [ ] nginx -t thành công trước reload; đã kiểm thử bằng client thực tế.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): root, alias, location, try_files, index, sendfile, open_file_cache.
- [Nginx — Serving Static Content](https://docs.nginx.com/nginx/admin-guide/web-server/serving-static-content/): cấu hình root và alias để phục vụ tệp.
- [Nginx — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): expires và add_header.
- [Nginx — ngx_http_gzip_module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html): nén response bằng gzip.
- [Nginx — ngx_http_gzip_static_module](https://nginx.org/en/docs/http/ngx_http_gzip_static_module.html): phục vụ file gzip đã tạo sẵn.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): reverse proxy và X-Accel-Redirect.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): cache-control, validator và revalidation.
- [MDN — Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests): partial content và tải tiếp file.

**Ghi nhớ:** Nginx có thể tự phục vụ file tồn tại bằng root hoặc alias, đồng thời chuyển request động sang upstream bằng reverse proxy. location quyết định ai xử lý request; try_files quyết định file có tồn tại và fallback đi đâu; cache header, MIME, range và quyền filesystem quyết định nội dung được phân phối đúng, nhanh và an toàn. Thiết kế tốt tách rõ public assets, API và route động để mỗi loại request đi qua đúng đường xử lý.
