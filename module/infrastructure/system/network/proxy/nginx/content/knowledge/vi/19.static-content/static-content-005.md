# Dùng try_files để tìm tệp và chuyển tới ứng dụng khi cần

Trong module **NETWORK_PROXY_NGINX**, Nginx thường đảm nhiệm cả việc phục vụ nội dung tĩnh lẫn chuyển tiếp request tới ứng dụng. Một request có thể cần đọc trực tiếp file HTML, CSS, JavaScript, ảnh hoặc tài liệu; một request khác lại cần được xử lý bởi backend như API, ứng dụng web hoặc front controller.

Directive **`try_files`** giúp Nginx kiểm tra lần lượt các đường dẫn file/thư mục theo URI hiện tại. Khi tìm thấy ứng viên phù hợp, Nginx xử lý request trong context hiện tại. Nếu không tìm thấy, tham số cuối quyết định hành động tiếp theo: chuyển nội bộ tới một URI, chuyển tới named location, hoặc trả một mã trạng thái như `=404`.

Một mẫu thường gặp:

```nginx
location / {
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_backend;
}
```

Nginx thử file tương ứng với URI, sau đó thử thư mục. Nếu cả hai đều không tồn tại, request được chuyển nội bộ tới `@application` để proxy tới backend. Người dùng vẫn truy cập một URL ban đầu; Nginx quyết định file tĩnh hay ứng dụng sẽ xử lý request.

Bài học tập trung vào **thứ tự kiểm tra, ánh xạ đường dẫn, internal redirect và fallback**. Nội dung gắn với `root`, `alias`, `location`, `index`, `proxy_pass`, cache, logging và chẩn đoán lỗi khi Nginx đứng trước backend.

Sau bài này, bạn có thể:

- Giải thích cú pháp và thứ tự xử lý của `try_files`.
- Phân biệt kiểm tra file, kiểm tra thư mục và fallback cuối cùng.
- Tính đường dẫn vật lý được tạo bởi `root` và `alias`.
- Chọn giữa URI fallback, named location và mã trạng thái `=404`.
- Hiểu internal redirect và cách Nginx chọn location lại.
- Thiết kế cấu hình phục vụ static assets, SPA và ứng dụng backend.
- Tránh trả HTML fallback cho một file JavaScript/CSS không tồn tại.
- Xử lý query string, URI đã chuẩn hóa và vòng lặp redirect.
- Dùng access log, error log, `$request_filename` và `nginx -T` để chẩn đoán.
- Dựng lab độc lập để kiểm tra file có tồn tại, file thiếu và request được chuyển tới backend.

## 1. Vai trò của try_files trong request lifecycle

Một reverse proxy có thể nhận request tới nhiều loại tài nguyên:

| Request | Cách xử lý thường phù hợp |
|---|---|
| `/index.html` | Đọc file HTML từ disk |
| `/assets/app.css` | Đọc CSS tĩnh |
| `/images/logo.svg` | Đọc ảnh tĩnh |
| `/api/orders` | Chuyển tới API backend |
| `/products/42` | Chuyển tới ứng dụng nếu không có file tương ứng |
| `/dashboard` trong SPA | Trả `index.html` để frontend router xử lý |
| `/downloads/manual.pdf` | Đọc file nếu tồn tại, nếu không thì trả 404 |

Nếu mọi request đều được proxy tới backend, ứng dụng phải xử lý cả file tĩnh và request động. Nếu mọi request đều được tìm trên disk, các route động sẽ trả 404. `try_files` cho phép kết hợp hai cách trong cùng một virtual host.

### 1.1. Luồng xử lý khái quát

```mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["Nginx chọn server và location"]
    B --> C["try_files kiểm tra ứng viên 1"]
    C -->|Tồn tại| D["Xử lý file trong context hiện tại"]
    C -->|Không tồn tại| E["Kiểm tra ứng viên tiếp theo"]
    E -->|Tồn tại| D
    E -->|Không còn ứng viên| F["Thực hiện fallback cuối"]
    F --> G["URI nội bộ / named location / =404"]
    G --> H["Ứng dụng hoặc handler đích xử lý"]
    D --> I["Trả response"]
    H --> I
```

Nginx chọn server/location trước khi chạy directive `try_files` ở context đó. `try_files` không phải một công cụ tìm kiếm location tùy ý. Khi tham số cuối là URI, Nginx thực hiện internal redirect và có thể chọn location khác cho URI mới. Khi tham số cuối là named location, Nginx chuyển tới handler nội bộ có tên tương ứng.

### 1.2. Cú pháp

```nginx
try_files file ... uri;
try_files file ... =code;
```

Các tham số đầu là những ứng viên cần kiểm tra. Ứng viên có thể là:

- Đường dẫn file tĩnh, ví dụ `/var/www/site/offline.html`.
- URI hoặc biến, ví dụ `$uri`, `$uri.html`.
- Một ứng viên thư mục có dấu gạch chéo cuối, ví dụ `$uri/`.

Tham số cuối là hành động khi tất cả ứng viên trước đó không tồn tại:

- URI, ví dụ `/index.html`.
- Named location, ví dụ `@application`.
- Mã trạng thái, ví dụ `=404` hoặc `=403`.

Tham số cuối không được xem như một ứng viên file thông thường. Nó xác định fallback.

### 1.3. Ví dụ tối giản

```nginx
server {
    listen 80;
    server_name files.example.test;

    root /srv/www/files;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Với request `GET /reports/q4.pdf`, Nginx kiểm tra file tương ứng dưới document root. Nếu file không tồn tại, nó thử thư mục tương ứng. Nếu cả hai đều không tồn tại, trả 404.

Mẫu này phù hợp khi server chỉ nên phục vụ những file có thật. Không có fallback tới ứng dụng.

## 2. Cách try_files tạo đường dẫn file

Để hiểu `try_files`, trước hết phải hiểu cách Nginx ánh xạ URI thành đường dẫn vật lý trên filesystem. Directive `root` và `alias` có quy tắc khác nhau.

### 2.1. root: nối URI vào document root

Ví dụ:

```nginx
server {
    root /srv/www/site;

    location /images/ {
        try_files $uri =404;
    }
}
```

Request:

```text
GET /images/logo.svg HTTP/1.1
Host: www.example.test
```

Đường dẫn file được kiểm tra:

```text
/srv/www/site/images/logo.svg
```

Với `root`, Nginx nối URI đã xử lý vào giá trị root. Prefix của URI vẫn nằm trong đường dẫn.

### 2.2. root ở server và location

`root` có thể được đặt trong server hoặc location. Nếu location không có root riêng, cấu hình root được kế thừa từ cấp trên theo quy tắc directive.

Ví dụ:

```nginx
http {
    server {
        listen 80;
        server_name www.example.test;
        root /srv/www/site;

        location / {
            try_files $uri $uri/ =404;
        }

        location /private/ {
            root /srv/www/restricted;
            try_files $uri =404;
        }
    }
}
```

Với request `/private/report.pdf` trong location có root riêng, đường dẫn được tạo bằng root đó cộng URI. Vì vậy cần tính đường dẫn thực tế trước khi đặt file.

### 2.3. alias: thay thế phần URI khớp location

`alias` thay thế phần URI đã khớp location bằng một đường dẫn filesystem.

```nginx
location /downloads/ {
    alias /srv/archive/;
}
```

Request `/downloads/manual.pdf` được ánh xạ tới:

```text
/srv/archive/manual.pdf
```

Khác với root, prefix `/downloads/` không được nối thêm vào alias path. Alias thay thế prefix location đã khớp.

### 2.4. Dấu slash cuối với alias

Khi location là prefix có dấu slash, alias path thường cũng nên kết thúc bằng slash để ánh xạ rõ ràng:

```nginx
location /downloads/ {
    alias /srv/archive/;
}
```

Nếu bỏ slash hoặc thay đổi cách kết hợp prefix, đường dẫn kết quả có thể khác mong muốn. Hãy kiểm tra `$request_filename` trong môi trường thử nghiệm và xác minh file thực tế được truy cập.

### 2.5. Khi nào nên dùng root, khi nào dùng alias?

| Tình huống | Lựa chọn thường dễ hiểu |
|---|---|
| Toàn bộ website nằm dưới một document root | `root` |
| URI prefix tương ứng trực tiếp với thư mục con trong root | `root` |
| Một URI prefix cần ánh xạ sang một thư mục độc lập | `alias` |
| Nhiều location dùng cùng một document tree | `root` ở server |
| Thư mục vật lý không có cùng tên prefix URI | `alias` |

Với cấu hình `try_files` nhiều fallback, `root` thường dễ tính toán và bảo trì hơn. Khi dùng `alias`, kiểm tra kỹ path mapping của từng location; không sao chép ví dụ root sang alias mà không xác minh đường dẫn.

### 2.6. $uri, $request_uri và $request_filename

| Biến | Ý nghĩa |
|---|---|
| `$uri` | URI path hiện tại đã được chuẩn hóa, không bao gồm query string |
| `$request_uri` | URI gốc client gửi, gồm query string |
| `$document_root` | Giá trị root/alias hiện hành theo request context |
| `$request_filename` | Đường dẫn filesystem tương ứng request hiện tại |

Ví dụ client gọi:

```text
/products/42?campaign=spring
```

Có thể thấy:

- `$request_uri` giữ `/products/42?campaign=spring`.
- `$uri` là `/products/42`.
- `$request_filename` là đường dẫn filesystem Nginx tính theo cấu hình hiện hành.

Dùng `$uri` cho kiểm tra file thường phù hợp hơn vì query string không phải một phần của tên file. Dùng `$request_uri` khi cần ghi nhận URL ban đầu hoặc chuyển metadata tới backend.

### 2.7. URI được chuẩn hóa

Nginx xử lý URI theo quy tắc chuẩn hóa trước khi chọn location và ánh xạ file, bao gồm giải mã một số encoded characters và xử lý dấu chấm/đường dẫn theo quy tắc URI. Vì vậy đường dẫn filesystem không nhất thiết là chuỗi byte y nguyên mà client gửi.

Không tự nối chuỗi URI từ input client vào một đường dẫn file ngoài cơ chế chuẩn của Nginx. Dùng `root`/`alias`, kiểm tra quyền truy cập và không tạo một biến upstream/file path tùy ý từ dữ liệu không tin cậy.

## 3. Thứ tự ứng viên và hành vi khi tìm thấy

`try_files` kiểm tra các ứng viên theo thứ tự khai báo. Ứng viên đầu tiên phù hợp sẽ quyết định xử lý request.

### 3.1. Thứ tự có ý nghĩa

```nginx
location / {
    try_files $uri $uri.html $uri/ @application;
}
```

Thứ tự trên có nghĩa:

1. Thử file theo URI hiện tại.
2. Nếu không có, thử biến thể có đuôi `.html`.
3. Nếu không có, thử thư mục theo URI.
4. Nếu không có, chuyển tới named location `@application`.

Nếu `$uri.html` tồn tại, Nginx dùng file đó; không tiếp tục thử thư mục hoặc backend.

### 3.2. Kiểm tra thư mục bằng slash cuối

```nginx
try_files $uri $uri/ @application;
```

`$uri/` biểu thị kiểm tra thư mục. Nếu thư mục tồn tại, Nginx tiếp tục xử lý trong context hiện tại; module index có thể tìm file index nếu được cấu hình.

Nếu directory tồn tại nhưng không có index và autoindex tắt, kết quả có thể là 403 thay vì fallback sang ứng dụng. Đây là điểm cần thử rõ ràng khi thiết kế route.

### 3.3. Kiểm tra file có đuôi mở rộng

Một số ứng dụng lưu nội dung không có extension trong URI nhưng file trên disk có extension:

```nginx
location / {
    try_files $uri $uri.html =404;
}
```

Request `/about` có thể được phục vụ từ file `about.html` nếu file đó tồn tại. Không dùng quy tắc này nếu có thể tạo nhầm mapping giữa URI và file riêng tư.

### 3.4. Tham số cuối =404

```nginx
location /assets/ {
    try_files $uri =404;
}
```

Nếu file không tồn tại, Nginx trả 404 ngay. Đây là lựa chọn tốt cho static assets vì file JavaScript/CSS thiếu không nên trả nội dung HTML của ứng dụng.

Có thể dùng mã khác nếu có lý do cụ thể:

```nginx
try_files $uri =403;
```

Tuy nhiên, 403 thường biểu thị bị từ chối truy cập, còn 404 biểu thị tài nguyên không tồn tại/không được công bố. Chọn status đúng semantics của ứng dụng.

## 4. Ba kiểu fallback quan trọng

### 4.1. Fallback tới một URI

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Nếu không tìm thấy file hoặc thư mục, Nginx internal redirect tới `/index.html`. Sau đó Nginx chọn location cho URI mới và xử lý như một request nội bộ.

Cách này thường dùng cho Single Page Application (SPA), nơi frontend router xử lý các path như `/users/42` sau khi trình duyệt tải `index.html`.

### 4.2. Fallback tới named location

```nginx
location / {
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_backend;
}
```

Named location có tên bắt đầu bằng `@`. Client không thể yêu cầu trực tiếp `/@application` như một URI thông thường; đây là đích chuyển nội bộ.

Dùng named location khi muốn giữ request ở cùng URL bên ngoài nhưng chuyển xử lý sang một handler khác, chẳng hạn reverse proxy, FastCGI hoặc một logic nội bộ.

### 4.3. Fallback tới mã trạng thái

```nginx
location /assets/ {
    try_files $uri =404;
}
```

Nếu không tồn tại, kết thúc bằng status. Không có request proxy hoặc internal redirect tới ứng dụng.

### 4.4. So sánh ba lựa chọn

| Fallback cuối | Kết quả | Trường hợp dùng |
|---|---|---|
| `/index.html` | Internal redirect tới URI mới, chọn location lại | SPA |
| `@application` | Chuyển tới named location nội bộ | Proxy/FastCGI fallback |
| `=404` | Trả HTTP 404 | Static file bắt buộc phải tồn tại |
| `=403` | Trả HTTP 403 | Chính sách từ chối có chủ đích |

## 5. Internal redirect và chọn location lại

Khi `try_files` dùng URI làm tham số cuối, Nginx thực hiện **internal redirect**. Đây là thay đổi URI nội bộ trong cùng request processing, không phải redirect HTTP 301/302 gửi về browser.

### 5.1. Internal redirect không tạo round trip client

Ví dụ:

```nginx
location / {
    try_files $uri /index.html;
}
```

Client yêu cầu `/products/42`. Nếu file không tồn tại, Nginx chuyển nội bộ tới `/index.html` và trả response cho request ban đầu. Browser vẫn hiển thị URL `/products/42`.

Không có status 301/302 và browser không cần gửi request mới chỉ vì internal redirect.

### 5.2. Location có thể được chọn lại

Sau internal redirect tới URI, Nginx có thể chạy lại quá trình chọn location cho URI mới. Ví dụ:

```nginx
location / {
    try_files $uri /index.html;
}

location = /index.html {
    root /srv/www/spa;
    add_header Cache-Control "no-cache";
}
```

Request không tìm thấy file được chuyển nội bộ tới `/index.html`; location exact được chọn để phục vụ file index.

Điều này giúp áp dụng header/cache policy riêng cho fallback URI.

### 5.3. Named location không phải URI path

```nginx
location / {
    try_files $uri @app;
}

location @app {
    proxy_pass http://app_backend;
}
```

Nginx chuyển tới handler `@app`. Không có một URI `/@app` được gửi tới backend chỉ vì tên location như vậy. Request URI ban đầu vẫn là ngữ cảnh của request cần xử lý.

### 5.4. Không nhầm internal redirect với rewrite redirect

| Cơ chế | Hành vi |
|---|---|
| `try_files ... /index.html` | Internal redirect tới URI mới |
| `try_files ... @app` | Internal transfer tới named location |
| `return 301 https://...` | HTTP redirect gửi status và Location cho client |
| `rewrite ... last` | Thay URI và tìm location mới |
| `rewrite ... break` | Thay URI trong location hiện tại theo semantics rewrite |

Dùng internal redirect khi muốn Nginx thay handler xử lý request mà giữ URL bên ngoài. Dùng HTTP redirect khi muốn browser/client điều hướng sang URL khác.

## 6. Kết hợp try_files với reverse proxy

Một pattern phổ biến là phục vụ file nếu tồn tại, nếu không thì proxy tới ứng dụng:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name app.example.test;
        root /srv/www/app;

        location / {
            try_files $uri $uri/ @application;
        }

        location @application {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

### 6.1. Request file tĩnh

Với `GET /images/logo.svg` và file `/srv/www/app/images/logo.svg` tồn tại, Nginx phục vụ file trực tiếp. Không tạo upstream request.

### 6.2. Request ứng dụng

Với `GET /orders/42` và file tương ứng không tồn tại, Nginx chuyển tới `@application`. Backend nhận request và xử lý route `/orders/42`.

### 6.3. Query string

Giả sử client gọi:

```text
/orders/42?include=items
```

`$uri` dùng cho file check không chứa query string. Khi proxy tới named location, request URI gốc thường vẫn được giữ trong quá trình xử lý; hãy xác minh bằng backend log nếu có rewrite hoặc internal redirect khác trong cấu hình.

Nếu fallback tới một URI mới và cần chuyển query string theo cách cụ thể, viết rõ tham số, ví dụ:

```nginx
try_files $uri /index.php?$query_string;
```

Không nối query string vào tên file candidate để kiểm tra filesystem.

### 6.4. Header forwarded

Khi chuyển request tới ứng dụng, backend có thể cần Host, client IP và scheme:

```nginx
location @application {
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Chỉ tin `X-Forwarded-For` theo mô hình proxy đáng tin cậy. Nếu Nginx đứng sau một load balancer, cần cấu hình real IP/trusted proxy phù hợp; không mặc định mọi giá trị client gửi đều đúng.

## 7. Phân tách static assets và request động

Không phải mọi URI thiếu file đều nên chuyển tới backend. Một file CSS/JS bị thiếu mà fallback tới SPA index có thể trả HTTP 200 với HTML thay vì 404. Browser sẽ báo lỗi MIME hoặc parse JavaScript, làm lỗi khó chẩn đoán.

### 7.1. Static assets trả 404 khi thiếu

```nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/app;

    location ^~ /assets/ {
        try_files $uri =404;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    location /api/ {
        proxy_pass http://api_backend;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Trong ví dụ:

- `/assets/...` phải là file có thật; thiếu thì 404.
- `/api/...` được chuyển thẳng tới API backend.
- Các URI còn lại được thử như file/thư mục, sau đó fallback tới SPA index.

### 7.2. Vì sao dùng ^~ cho assets?

`^~` yêu cầu Nginx dừng kiểm tra regex locations nếu prefix này là prefix dài nhất được chọn. Điều này hữu ích khi có regex location khác xử lý extension như `\.php$` hoặc `\.(js|css)$` và ta muốn assets luôn theo chính sách riêng.

Cần hiểu toàn bộ location precedence của server. `^~` không làm location này được ưu tiên hơn exact match; exact location vẫn có ưu tiên riêng.

### 7.3. Cấu hình cache cho static files

Ví dụ:

```nginx
location ^~ /assets/ {
    try_files $uri =404;

    expires 1y;
    add_header Cache-Control "public, immutable";
}
```

Chỉ dùng cache dài hạn và `immutable` khi tên file có version/hash hoặc quy trình deploy bảo đảm URL thay đổi khi nội dung thay đổi. Nếu file được ghi đè tại cùng URL, browser có thể tiếp tục dùng bản cũ.

Với file không versioned như `/favicon.ico` hoặc `/config.json`, cân nhắc TTL ngắn hơn hoặc cache policy phù hợp.

### 7.4. Không trả index.html cho mọi lỗi

Cấu hình SPA fallback ở root có thể làm một request API hoặc asset bị thiếu nhận index HTML nếu location không được phân tách. Điều này có thể gây:

- HTTP 200 giả cho một resource không tồn tại.
- MIME type không đúng.
- Lỗi JavaScript khó hiểu thay vì 404.
- Cache HTML ở nơi dự kiến cache asset.
- Che giấu lỗi deploy thiếu file.

Hãy khai báo API và assets rõ ràng trước location fallback tổng quát.

## 8. SPA fallback: trả index.html cho route phía client

Single Page Application thường có các route như `/users/42` hoặc `/settings/profile` được xử lý bởi JavaScript router. Server chỉ có một file HTML entry point.

Cấu hình cơ bản:

```nginx
server {
    listen 80;
    server_name spa.example.test;
    root /srv/www/spa;

    index index.html;

    location /assets/ {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

### 8.1. Khi request là file thực

`GET /assets/main.abc123.js`: file tồn tại, Nginx phục vụ file JS.

### 8.2. Khi request là route frontend

`GET /users/42`: không có file hoặc directory tương ứng; Nginx internal redirect tới `/index.html`. JavaScript router đọc path `/users/42` và render giao diện phù hợp.

### 8.3. Khi file asset bị thiếu

`GET /assets/missing.js`: location assets trả 404. Không fallback sang index.html. Đây là hành vi mong muốn vì browser cần biết asset thực sự không tồn tại.

### 8.4. Giới hạn của SPA fallback

Không nên fallback mọi URI không tồn tại sang index nếu server còn phục vụ API, file tải xuống, health endpoint hoặc route nhạy cảm. Phân chia namespace rõ ràng:

- `/api/`: backend API.
- `/assets/`: static file, thiếu thì 404.
- `/downloads/`: file download, thiếu thì 404 hoặc policy phù hợp.
- `/`: SPA routes, fallback index.

## 9. PHP front controller và try_files

Một ứng dụng PHP có thể dùng front controller `index.php` để xử lý route động. Pattern thường gặp:

```nginx
server {
    listen 80;
    server_name php.example.test;
    root /srv/www/php-app;

    location / {
        try_files $uri $uri/ /index.php?$query_string;
    }

    location ~ \.php$ {
        try_files $uri =404;

        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_pass unix:/run/php/php-fpm.sock;
    }
}
```

### 9.1. Luồng request

1. Nginx thử file/dir theo URI.
2. Nếu không tồn tại, internal redirect tới `/index.php` và giữ query string theo cấu hình.
3. Location regex PHP được chọn cho URI mới.
4. `try_files $uri =404;` trong PHP location xác nhận script thực sự tồn tại.
5. FastCGI gửi script tới PHP-FPM.

### 9.2. Vì sao kiểm tra file PHP lần nữa?

Không nên chuyển một path PHP tùy ý tới PHP-FPM nếu file không tồn tại hoặc không nằm trong ứng dụng. `try_files $uri =404;` trong PHP handler giúp tránh gửi script path không có thật tới FPM.

Cần bổ sung chính sách chặn file nhạy cảm, cấu hình PHP-FPM phù hợp và kiểm tra các alias/root path. Ví dụ trên là pattern minh họa; cấu hình PHP production còn phụ thuộc distro, PHP-FPM socket, FastCGI params và framework.

### 9.3. Không thực thi mọi file có đuôi .php

Một location regex `~ \.php$` có thể khớp mọi file PHP dưới document root. Nếu ứng dụng chỉ cho phép một front controller, cân nhắc cấu hình chỉ cho phép `index.php` hoặc chặn các file PHP không mong muốn. Tránh để file upload có đuôi PHP bị thực thi.

## 10. Location precedence và try_files

`try_files` chạy trong location đã được chọn. Do đó, phải hiểu location precedence để biết request có tới được directive mong muốn hay không.

Thứ tự khái quát:

1. Exact location `location = /path` được xét trước.
2. Nginx tìm prefix location dài nhất.
3. Nếu prefix dài nhất có `^~`, không kiểm tra regex locations.
4. Nếu không, regex locations được xét theo thứ tự khai báo; regex đầu tiên khớp có thể được chọn.
5. Nếu không có regex khớp, dùng prefix location dài nhất.

Ví dụ:

```nginx
location = /health {
    return 200 "ok\n";
}

location ^~ /assets/ {
    try_files $uri =404;
}

location ~* \.(php)$ {
    try_files $uri =404;
    # FastCGI config
}

location / {
    try_files $uri $uri/ @application;
}
```

### 10.1. Exact location có thể bỏ qua fallback chung

Request `/health` đi vào exact location và không chạy `try_files` của location `/`. Điều này hữu ích cho endpoint health riêng.

### 10.2. Regex location có thể nhận request trước prefix fallback

Một request tới file `/uploads/file.php` có thể khớp regex PHP nếu không bị prefix `^~` chặn. Nếu upload directory không nên thực thi PHP, cần một location policy riêng để từ chối script trong thư mục upload.

### 10.3. try_files không phải location router

`try_files` kiểm tra filesystem và chọn fallback cuối. Nó không tự tìm một location có URI giống tên file. Chỉ khi fallback là URI internal redirect, Nginx mới thực hiện quá trình chọn location lại cho URI mới.

## 11. Tránh vòng lặp internal redirect

Một cấu hình fallback sai có thể làm request chuyển nội bộ qua lại giữa các location hoặc lặp tới giới hạn internal redirects.

### 11.1. Vòng lặp SPA phổ biến

Ví dụ cấu hình lỗi:

```nginx
location / {
    try_files $uri /missing.html;
}

location = /missing.html {
    try_files $uri /;
}
```

Nếu `/missing.html` cũng không tồn tại, request có thể quay lại `/` và tiếp tục lặp. Nginx giới hạn số internal redirects và có thể log lỗi `rewrite or internal redirection cycle`.

Sửa bằng cách bảo đảm fallback cuối là file thực sự tồn tại hoặc kết thúc bằng status:

```nginx
location / {
    try_files $uri /index.html;
}

location = /index.html {
    try_files /index.html =404;
}
```

Tuy nhiên, nếu index file không tồn tại, trả 404 sẽ rõ ràng hơn. Cấu hình fallback phải có điểm kết thúc.

### 11.2. Fallback vào chính location

Cấu hình:

```nginx
location / {
    try_files $uri /;
}
```

Nếu URI không tồn tại, internal redirect tới `/` và có thể chạy lại cùng logic. Nếu `/` cũng không có file index hợp lệ, có thể tạo vòng lặp.

Thay bằng named location hoặc status rõ ràng:

```nginx
location / {
    try_files $uri @application;
}
```

### 11.3. Named location giúp tránh URI vòng lại

Named location là một handler nội bộ riêng:

```nginx
location / {
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_backend;
}
```

Request không quay lại location `/` qua một URI mới. Nginx chuyển tới named location đã khai báo.

### 11.4. Log lỗi internal redirect

Khi gặp lỗi, kiểm tra error log. Một thông báo dạng:

```text
rewrite or internal redirection cycle while internally redirecting to "/index.html"
```

cho biết request bị chuyển nội bộ lặp. Kiểm tra:

- File fallback có tồn tại không?
- Root/alias của fallback location có đúng không?
- Location exact/regex nào được chọn sau internal redirect?
- Có error_page/rewrite/try_files khác tạo chuỗi vòng không?
- Có index directive tạo internal redirect tiếp không?

## 12. Quyền filesystem và khả năng đọc file

`try_files` chỉ hữu ích khi Nginx worker có thể truy cập file. File tồn tại nhưng quyền truy cập sai có thể gây lỗi khi phục vụ.

### 12.1. User của worker

Nginx master thường đọc cấu hình và quản lý worker; worker chạy dưới user được cấu hình hoặc user service manager cấp. User này cần quyền traverse các thư mục cha và quyền đọc file.

Ví dụ trên Linux:

```bash
namei -l /srv/www/app/assets/main.js
ls -l /srv/www/app/assets/main.js
ps -eo user,pid,comm | grep nginx
```

`namei -l` giúp xem quyền từng thư mục trong đường dẫn. Quyền đọc file không đủ nếu worker không có quyền execute/traverse thư mục cha.

### 12.2. Permission và ownership

Không dùng `chmod -R 777` để sửa lỗi 403. Xác định user/group thực tế, owner của deployment artifact và quyền tối thiểu cần thiết.

### 12.3. SELinux/AppArmor/container mount

Trên một số môi trường, quyền Unix có thể đúng nhưng SELinux/AppArmor hoặc container mount policy vẫn chặn Nginx đọc file. Kiểm tra audit log/security policy và mount namespace trước khi đổi permission.

### 12.4. File symlink và chính sách bảo vệ

Nếu document root chứa symlink, xác định Nginx có được phép đi theo symlink hay không và có cần directive `disable_symlinks` phù hợp. Tránh để symlink do người dùng ghi có thể trỏ ra ngoài thư mục dữ liệu công khai.

## 13. Security khi kết hợp try_files và static content

### 13.1. Không phục vụ file cấu hình/secret

Document root chỉ nên chứa nội dung được phép công khai. Không đặt file .env, private key, backup database, source archive hoặc secret trong cây static có thể truy cập.

Có thể chặn các path nhạy cảm:

```nginx
location ~ /\.(?!well-known) {
    deny all;
}
```

Đây chỉ là một lớp phòng vệ. Cần bảo đảm secrets nằm ngoài document root và có quyền filesystem phù hợp.

### 13.2. Upload directory không nên thực thi script

Nếu ứng dụng cho phép upload file, tách vùng upload khỏi code tree và không để regex handler PHP/script thực thi nội dung người dùng tải lên.

Ví dụ:

```nginx
location ^~ /uploads/ {
    try_files $uri =404;
    types { }
    default_type application/octet-stream;
}
```

Tùy ứng dụng, có thể cần Content-Disposition, MIME allowlist, download authorization và malware scanning. Cấu hình này không thay thế kiểm tra nội dung upload.

### 13.3. Không để fallback mở rộng quyền truy cập

Nếu file riêng tư không tồn tại trong public root, fallback sang ứng dụng có thể khiến ứng dụng trả dữ liệu theo route riêng. Ngược lại, một file nội bộ vô tình nằm trong root có thể được phục vụ trực tiếp trước khi backend kiểm tra authorization.

Chỉ phục vụ file công khai bằng static location. Tài liệu riêng tư nên được xác thực/ủy quyền ở backend hoặc một cơ chế file delivery chuyên biệt.

### 13.4. Phân biệt 404 và 403

- 404: tài nguyên không được tìm thấy hoặc cố ý không tiết lộ sự tồn tại.
- 403: tài nguyên tồn tại nhưng truy cập bị từ chối theo policy.

Không đổi mọi lỗi filesystem thành 404/403 một cách tùy tiện. Kiểm tra log để phân biệt file không tồn tại, permission denied và directory index bị cấm.

## 14. Logging và chẩn đoán try_files

Một log format riêng có thể ghi URI, filename và upstream:

```nginx
http {
    log_format file_trace
        'time="$time_iso8601" '
        'client=$remote_addr '
        'request="$request" '
        'uri="$uri" '
        'request_uri="$request_uri" '
        'filename="$request_filename" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    access_log /var/log/nginx/file-trace.log file_trace;
}
```

### 14.1. Đọc log để biết file hay backend xử lý

Nếu request được phục vụ trực tiếp từ disk, upstream address có thể rỗng. Nếu request fallback tới named location proxy, `$upstream_addr` có thể cho thấy backend peer.

Ví dụ minh họa:

```text
request="GET /assets/app.css HTTP/1.1" filename="/srv/www/app/assets/app.css" status=200 upstream="-"
request="GET /orders/42 HTTP/1.1" filename="/srv/www/app/orders/42" status=200 upstream="127.0.0.1:9000"
request="GET /assets/missing.js HTTP/1.1" filename="/srv/www/app/assets/missing.js" status=404 upstream="-"
```

Giá trị thực tế phụ thuộc location, request processing và log format. Đây là dấu hiệu hữu ích nhưng cần đối chiếu error log và backend logs.

### 14.2. $request_filename

Dùng biến `$request_filename` để xem đường dẫn mà Nginx tính cho request trong context hiện tại. Nếu path không như mong muốn, kiểm tra:

- Root/alias được kế thừa từ đâu?
- URI có prefix nào?
- Location nào đã được chọn?
- Có rewrite/internal redirect thay đổi URI không?
- Có symlink hoặc filesystem mount khác không?

### 14.3. Error log

Các thông báo thường gặp:

| Thông báo | Ý nghĩa có thể | Kiểm tra |
|---|---|---|
| `open() failed (2: No such file or directory)` | File không tồn tại hoặc path mapping sai | Root/alias, deploy artifact, URI |
| `open() failed (13: Permission denied)` | Worker không có quyền đọc/traverse | Owner, mode, SELinux/AppArmor |
| `directory index of ... is forbidden` | Directory tồn tại nhưng không có index và autoindex tắt | Index file và index directive |
| `rewrite or internal redirection cycle` | Internal redirect lặp | Fallback URI, location, index, error_page |
| Backend trả 404 | Fallback đã tới ứng dụng nhưng route không tồn tại | Backend route, original URI, query string |
| Backend trả 502/504 | Proxy fallback tới upstream nhưng kết nối/response lỗi | Upstream address, connect/read timeout |

### 14.4. nginx -T

`nginx -T` in cấu hình hiệu lực sau khi include. Nó giúp tìm root/alias, location, try_files và proxy handler thực sự được nạp.

Output có thể chứa hostname nội bộ, đường dẫn, token hoặc thông tin nhạy cảm trong cấu hình. Chỉ chia sẻ trong phạm vi tin cậy và che secrets trước khi gửi ra ngoài.

## 15. Lab độc lập: file tĩnh, fallback named location và 404

Lab dùng một Nginx instance riêng trên loopback. Một HTTP server nội bộ giả lập backend ứng dụng; frontend dùng `try_files` để chọn file tĩnh hoặc proxy fallback.

**Mục tiêu:**

- File tồn tại được phục vụ trực tiếp.
- File trong thư mục assets bị thiếu trả 404.
- Request route động không có file được chuyển tới backend.
- Access log cho thấy request nào đi upstream.
- Cấu hình được kiểm tra bằng `nginx -t` trước khi khởi động.

Lab cần Linux thử nghiệm có Nginx và curl. Cổng frontend là `18080`, backend mock là `19000`. Không dùng PID, port hoặc thư mục của Nginx production.

### 15.1. Tạo cây file

```bash
mkdir -p /tmp/nginx-try-files-lab/www/assets
mkdir -p /tmp/nginx-try-files-lab/www/docs
mkdir -p /tmp/nginx-try-files-lab/logs
```

Tạo HTML:

```bash
cat > /tmp/nginx-try-files-lab/www/index.html <<'EOF'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>try_files lab</title>
  <link rel="stylesheet" href="/assets/app.css">
</head>
<body>
  <h1>Static file served by Nginx</h1>
</body>
</html>
EOF
```

Tạo CSS:

```bash
cat > /tmp/nginx-try-files-lab/www/assets/app.css <<'EOF'
body { font-family: sans-serif; }
h1 { color: navy; }
EOF
```

Tạo file index trong directory docs:

```bash
cat > /tmp/nginx-try-files-lab/www/docs/index.html <<'EOF'
<!doctype html>
<html><body><h1>Docs directory index</h1></body></html>
EOF
```

Cây file mong đợi:

```text
/tmp/nginx-try-files-lab/
├── logs/
└── www/
    ├── index.html
    ├── assets/
    │   └── app.css
    └── docs/
        └── index.html
```

### 15.2. Cấu hình Nginx độc lập

Lưu file `/tmp/nginx-try-files-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-try-files-lab/nginx.pid;
error_log /tmp/nginx-try-files-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format try_files_lab
        'request="$request" '
        'uri="$uri" '
        'request_uri="$request_uri" '
        'filename="$request_filename" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status"';

    access_log /tmp/nginx-try-files-lab/logs/access.log try_files_lab;

    upstream app_backend {
        server 127.0.0.1:19000;
    }

    # Backend mock: trả nội dung text cho mọi request.
    server {
        listen 127.0.0.1:19000;
        server_name app-backend.local;

        default_type text/plain;

        location / {
            return 200 "APP FALLBACK: uri=$request_uri\n";
        }
    }

    # Frontend: thử file, rồi chuyển ứng dụng nếu cần.
    server {
        listen 127.0.0.1:18080;
        server_name try-files.local;

        root /tmp/nginx-try-files-lab/www;
        index index.html;

        # Static assets phải tồn tại; thiếu thì trả 404.
        location ^~ /assets/ {
            try_files $uri =404;
        }

        # Thư mục docs có index.html; route động khác tới app.
        location / {
            try_files $uri $uri/ @application;
        }

        location @application {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

Hai server cùng nằm trong HTTP context nhưng dùng listener khác nhau. Backend mock không cần tiến trình ứng dụng riêng; nó trả text để ta thấy request đã được proxy tới backend.

### 15.3. Kiểm tra cấu hình

```bash
nginx -t \
  -c /tmp/nginx-try-files-lab/nginx.conf \
  -p /tmp/nginx-try-files-lab/
```

Nếu Nginx báo port đã được sử dụng, chọn cổng loopback khác và sửa đồng bộ trong config/lệnh curl. Không dừng một service không liên quan chỉ để lấy cổng.

### 15.4. Khởi động lab

Nếu kiểm tra thành công:

```bash
nginx \
  -c /tmp/nginx-try-files-lab/nginx.conf \
  -p /tmp/nginx-try-files-lab/
```

Lệnh start tạo một Nginx instance riêng dùng PID/log/config lab. Không chạy lại nếu instance đã hoạt động.

### 15.5. Test file index

```bash
curl -i http://127.0.0.1:18080/
```

Kết quả mong đợi là HTTP 200 và nội dung HTML có tiêu đề `Static file served by Nginx`. Access log không cần upstream peer cho file này.

### 15.6. Test static asset

```bash
curl -i http://127.0.0.1:18080/assets/app.css
```

Kết quả mong đợi là HTTP 200 và nội dung CSS. Nginx đọc file trực tiếp từ document root.

### 15.7. Test file static bị thiếu

```bash
curl -i http://127.0.0.1:18080/assets/missing.js
```

Kết quả mong đợi là HTTP 404. Request không đi tới named location `@application` vì location `^~ /assets/` có fallback `=404`.

### 15.8. Test directory index

```bash
curl -i http://127.0.0.1:18080/docs/
```

Nginx kiểm tra `$uri/`, tìm thấy thư mục docs. Directive `index index.html;` tiếp tục tìm index file và trả HTML của docs. Nếu bỏ index file, kết quả có thể là 403 khi autoindex tắt; thử nghiệm này giúp phân biệt directory tồn tại với file index tồn tại.

### 15.9. Test request được chuyển tới ứng dụng

```bash
curl -i 'http://127.0.0.1:18080/orders/42?include=items'
```

Không có file `orders/42` hoặc directory tương ứng, nên Nginx chuyển tới `@application`. Backend mock trả body tương tự:

```text
APP FALLBACK: uri=/orders/42?include=items
```

Query string được giữ trong request tới backend theo ví dụ này. Nếu thêm rewrite hoặc URI fallback khác, hãy kiểm tra lại request URI mà backend nhận.

### 15.10. Đọc access log

```bash
tail -n 30 /tmp/nginx-try-files-lab/logs/access.log
```

Quan sát:

- Request `/` và `/assets/app.css` được phục vụ từ file, upstream thường là dấu gạch ngang.
- Request `/assets/missing.js` trả 404, không có upstream.
- Request `/orders/42?...` có upstream `127.0.0.1:19000`.
- `$request_filename` cho thấy path Nginx đã tính để kiểm tra.

### 15.11. Thử lỗi root path

Trong bản sao cấu hình lab, tạm đổi root thành thư mục không tồn tại:

```nginx
root /tmp/nginx-try-files-lab/does-not-exist;
```

Chạy `nginx -t`, reload đúng instance lab và gọi lại `/assets/app.css`. File không còn được tìm thấy, nên assets location trả 404.

Khôi phục root:

```nginx
root /tmp/nginx-try-files-lab/www;
```

Kiểm tra và reload lại. Không thực hiện phép thử trên cấu hình production.

### 15.12. Dừng lab

Dừng đúng instance:

```bash
nginx -s quit \
  -c /tmp/nginx-try-files-lab/nginx.conf \
  -p /tmp/nginx-try-files-lab/
```

Xác nhận Nginx lab đã dừng trước khi dọn thư mục. Không dùng PID/config mặc định của hệ thống để dừng Nginx production.

## 16. Các pattern cấu hình thường dùng

### 16.1. Chỉ phục vụ static files

```nginx
server {
    listen 80;
    server_name static.example.test;
    root /srv/www/static;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Phù hợp với website chỉ phục vụ file tĩnh. File thiếu trả 404.

### 16.2. Static file trước, backend sau

```nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/app;

    location / {
        try_files $uri $uri/ @application;
    }

    location @application {
        proxy_pass http://app_backend;
    }
}
```

Phù hợp khi ứng dụng backend xử lý các route không tương ứng file tĩnh.

### 16.3. SPA fallback

```nginx
server {
    listen 80;
    server_name spa.example.test;
    root /srv/www/spa;

    location ^~ /assets/ {
        try_files $uri =404;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    location /api/ {
        proxy_pass http://api_backend;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Phù hợp khi frontend router xử lý route động. Tách assets/API để tránh fallback sai.

### 16.4. File tĩnh có biến thể .html

```nginx
location / {
    try_files $uri $uri.html =404;
}
```

Phù hợp với website tĩnh muốn URL `/about` map tới `about.html`. Kiểm tra quy tắc URL và không để mapping làm lộ file ngoài phạm vi public.

### 16.5. PHP front controller

```nginx
location / {
    try_files $uri $uri/ /index.php?$query_string;
}

location = /index.php {
    include fastcgi_params;
    fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
    fastcgi_pass unix:/run/php/php-fpm.sock;
}

location ~ \.php$ {
    return 404;
}
```

Đây là một biến thể giới hạn front controller. Cấu hình thực tế cần kiểm tra FastCGI params, socket và location precedence; không áp dụng nguyên xi nếu ứng dụng cần thực thi nhiều script PHP.

### 16.6. File download có kiểm tra tồn tại

```nginx
location /downloads/ {
    alias /srv/archive/;
    try_files $uri =404;
}
```

Ví dụ này cho thấy ý tưởng fallback 404 trong alias location; đường dẫn thực tế cần được kiểm thử với phiên bản/cấu hình Nginx cụ thể. Khi dùng alias, xác minh mapping bằng log và một file thử nghiệm; không giả định root và alias tạo path giống nhau.

## 17. Những lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| File có trên disk nhưng trả 404 | Root/alias sai hoặc location khác được chọn | `$request_filename`, location precedence, error log |
| File CSS thiếu nhưng trả HTML 200 | Root fallback trả SPA index | Tách `/assets/` và dùng `=404` |
| Route động trả 404 thay vì tới backend | Fallback cuối không phải named location/URI mong muốn | Kiểm tra `try_files` và location |
| Backend nhận URI khác dự kiến | Internal redirect/rewrite thay đổi URI | Log `$request_uri` và `$uri`, kiểm tra query string |
| Directory tồn tại nhưng trả 403 | Không có index file và autoindex tắt | `index`, quyền directory, index file |
| 403 dù file có tồn tại | Worker không có quyền đọc/traverse hoặc SELinux/AppArmor | Ownership, mode, audit log |
| 500 rewrite/internal redirect cycle | URI fallback quay lại location tạo vòng lặp | Error log, fallback file, index/error_page |
| File tĩnh bị proxy tới backend | Location static không được chọn hoặc try_files mapping sai | Location precedence, root/alias |
| PHP-FPM nhận script path không tồn tại | PHP location không xác minh file | `try_files $uri =404;` trong PHP handler |
| File upload có thể thực thi | Regex script handler áp dụng lên uploads | Tách upload location, deny script |
| Query string mất sau fallback | URI fallback/rewrite không chuyển args theo yêu cầu | Dùng `?$query_string` khi cần |
| Request riêng tư được phục vụ tĩnh | File đặt trong document root công khai | Di chuyển secret ra ngoài root, authorization |
| Nginx báo open() failed (2) | File không tồn tại/path sai | Kiểm tra filesystem và path mapping |
| Nginx báo open() failed (13) | Permission denied | User worker, thư mục cha, security module |
| Access log không có upstream | File được phục vụ trực tiếp hoặc request kết thúc trước proxy | Đối chiếu location/status |
| Upstream 502/504 | Fallback đã proxy nhưng backend lỗi/chậm | Upstream logs, connect/read timeout |

### 17.1. Kiểm tra theo thứ tự

1. Xác định server block được chọn.
2. Xác định location được chọn theo URI.
3. Xác định root/alias hiện hành.
4. Tính đường dẫn filesystem hoặc xem `$request_filename`.
5. Kiểm tra file, directory và quyền truy cập.
6. Kiểm tra ứng viên try_files theo đúng thứ tự.
7. Nếu fallback tới URI, kiểm tra location mới và internal redirect.
8. Nếu fallback tới named location, kiểm tra proxy/FastCGI handler.
9. Đối chiếu upstream status/time và backend log.

### 17.2. Không tăng quyền filesystem một cách mù quáng

Nếu Nginx trả 403, đừng lập tức dùng chmod 777. Xác định user worker, quyền traverse thư mục, SELinux/AppArmor, container mount và owner của deployment artifact. Sửa đúng nguyên nhân với quyền tối thiểu.

## 18. Bài tập vận dụng có đáp án

### Bài 1. Thứ tự kiểm tra

Cấu hình:

```nginx
try_files $uri $uri.html $uri/ =404;
```

URI `/guide` không tồn tại nhưng `/guide.html` tồn tại. Nginx làm gì?

**Đáp án:** Nginx kiểm tra `$uri` trước, không thấy; tiếp tục `$uri.html`, thấy file và phục vụ file đó. Không tiếp tục kiểm tra directory hoặc trả 404.

### Bài 2. root mapping

`root /srv/www/site;` và request `/images/logo.png`. Đường dẫn vật lý được kiểm tra là gì?

**Đáp án:** `/srv/www/site/images/logo.png`, vì root được nối với URI.

### Bài 3. alias mapping

`location /downloads/ { alias /srv/archive/; }` và request `/downloads/manual.pdf`. Đường dẫn vật lý là gì?

**Đáp án:** `/srv/archive/manual.pdf`. Alias thay prefix location bằng thư mục vật lý.

### Bài 4. Kiểm tra directory

`try_files $uri $uri/ @app;` gặp URI tương ứng với directory tồn tại nhưng không có index file. Kết quả có chắc chắn là @app không?

**Đáp án:** Không. Directory candidate đã tồn tại, Nginx tiếp tục xử lý directory trong context hiện tại. Nếu không có index và autoindex tắt, kết quả có thể là 403. Cần kiểm tra index behavior.

### Bài 5. Static asset fallback

Vì sao `/assets/missing.js` thường nên trả 404 thay vì fallback tới `/index.html`?

**Đáp án:** Browser đang cần JavaScript nhưng nhận HTML có thể gây MIME/parse error và che giấu lỗi deploy. Static assets nên có location riêng với `try_files $uri =404;`.

### Bài 6. Named location

`try_files $uri @application;` chuyển request tới `@application`. Client có nhìn thấy URL mới không?

**Đáp án:** Không. Named location là handler nội bộ, không phải HTTP redirect. URL bên ngoài vẫn là request ban đầu.

### Bài 7. URI fallback

`try_files $uri /index.html;` và request `/users/42`. Browser có nhận 301 không?

**Đáp án:** Không. Đây là internal redirect. Nginx trả nội dung index cho request ban đầu; browser vẫn giữ URL `/users/42`.

### Bài 8. =404

`try_files $uri =404;` không tìm thấy file. Nginx có gọi upstream không?

**Đáp án:** Không. Fallback là mã status, request kết thúc bằng HTTP 404.

### Bài 9. Query string

Client gọi `/orders/42?include=items`. Có nên dùng `$request_uri` để kiểm tra file không?

**Đáp án:** Thường không. `$request_uri` gồm query string; dùng `$uri` để kiểm tra path file. Dùng `$request_uri` khi cần ghi log URL gốc hoặc chuyển metadata.

### Bài 10. Internal redirect loop

Nginx báo `rewrite or internal redirection cycle` sau khi file không tồn tại. Cần kiểm tra gì?

**Đáp án:** Fallback URI có thể quay lại cùng location, file fallback không tồn tại, hoặc index/error_page/rewrite tạo vòng. Bảo đảm fallback cuối có file thật, named location hoặc status kết thúc.

### Bài 11. Backend route

`try_files $uri $uri/ @app;` với `/orders/42` không có file. Backend nhận request nào?

**Đáp án:** Backend nhận request route ban đầu theo cấu hình named location, trừ khi có rewrite/internal redirect khác thay đổi URI. Kiểm tra backend log để xác minh.

### Bài 12. Location precedence

Có `location ^~ /assets/` và `location ~* \.js$`. Request `/assets/app.js` đi vào đâu?

**Đáp án:** Prefix `/assets/` dài nhất có `^~` nên Nginx không kiểm tra regex location; request vào assets location.

### Bài 13. PHP front controller

Vì sao cần `try_files $uri =404;` trong PHP handler?

**Đáp án:** Để xác nhận script file thực sự tồn tại trước khi gửi path tới PHP-FPM, giảm nguy cơ thực thi path không hợp lệ.

### Bài 14. File tồn tại nhưng 403

Có file và path đúng nhưng Nginx trả 403. Những nguyên nhân nào cần kiểm tra?

**Đáp án:** Quyền đọc file, quyền traverse thư mục cha, user worker, SELinux/AppArmor, index file và chính sách access/deny.

### Bài 15. Upstream log

Access log có `upstream="127.0.0.1:9000"`. Điều đó gợi ý gì?

**Đáp án:** Request đã đi qua upstream proxy handler. Nếu upstream rỗng, request có thể đã được phục vụ trực tiếp từ disk hoặc kết thúc trước khi proxy; cần đối chiếu location/status.

### Bài 16. SPA và API

Một server có `location / { try_files $uri /index.html; }` và API `/api/orders`. Vì sao cần location API riêng?

**Đáp án:** Nếu API route bị fallback sang index, client có thể nhận HTML 200 thay vì JSON/API response. Khai báo `location /api/` proxy tới backend trước fallback tổng quát.

## 19. Checklist triển khai

- [ ] Đã xác định file tĩnh nào được phép công khai trong document root.
- [ ] Đã chọn `root` hoặc `alias` và tính đúng filesystem path.
- [ ] Đã hiểu `$uri` khác `$request_uri` và `$request_filename`.
- [ ] Các candidate trong `try_files` được đặt theo thứ tự ưu tiên mong muốn.
- [ ] Directory candidate `$uri/` có index behavior rõ ràng.
- [ ] Fallback cuối là URI, named location hoặc status có chủ đích.
- [ ] URI fallback có file thật và không tạo internal redirect loop.
- [ ] Named location có proxy/FastCGI handler đúng và chuyển tiếp header cần thiết.
- [ ] API, assets, uploads, downloads và SPA routes được tách rõ.
- [ ] Static assets thiếu trả 404 thay vì HTML fallback ngoài ý muốn.
- [ ] Cache TTL phù hợp với versioning/hash của asset.
- [ ] PHP front controller xác minh script tồn tại và giới hạn script được phép chạy.
- [ ] Secrets, backup và file cấu hình riêng tư nằm ngoài document root.
- [ ] Worker có quyền traverse thư mục và đọc file theo nguyên tắc tối thiểu.
- [ ] Đã kiểm tra symlink, SELinux/AppArmor và container mounts nếu có.
- [ ] Access log ghi URI, filename, status và upstream cần thiết.
- [ ] Đã kiểm tra error log cho permission, missing file và redirect cycle.
- [ ] Đã thử file tồn tại, file thiếu, directory index, API route và backend unavailable.
- [ ] Đã chạy `nginx -t` và reload đúng instance.
- [ ] Đã xác minh response thực tế sau deploy.

## 20. Tổng kết

`try_files` cho phép Nginx kiểm tra lần lượt file hoặc directory dựa trên URI và cấu hình `root`/`alias`. Khi tìm thấy ứng viên, request được xử lý trong context hiện tại; nếu không, tham số cuối quyết định internal redirect tới URI, chuyển tới named location hoặc trả status như `=404`.

Một cấu hình rõ ràng thường phân tách static assets, API và route ứng dụng. File CSS/JS thiếu nên trả 404; route SPA có thể fallback tới `index.html`; route động của backend có thể fallback tới named location `@application`. Cần hiểu location precedence, index handling, query string và internal redirect để tránh loop hoặc trả sai nội dung.

Hãy kiểm tra filesystem mapping, quyền worker, access/error log và upstream status. `try_files` chỉ giải quyết lựa chọn handler theo file/directory; nó không thay thế authorization của ứng dụng, kiểm tra health backend hay chính sách bảo vệ file riêng tư.

## Tài liệu tham khảo

- [NGINX — ngx_http_core_module: try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files)
- [NGINX — ngx_http_core_module: root](https://nginx.org/en/docs/http/ngx_http_core_module.html#root)
- [NGINX — ngx_http_core_module: alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias)
- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [NGINX — ngx_http_index_module](https://nginx.org/en/docs/http/ngx_http_index_module.html)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — Beginner's Guide: Serving Static Content](https://nginx.org/en/docs/beginners_guide.html#static)
