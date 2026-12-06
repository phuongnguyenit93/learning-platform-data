# Dấu gạch chéo cuối đường dẫn với alias

## 1. Vì sao dấu gạch chéo cuối đường dẫn quan trọng?

Nginx có thể phục vụ file tĩnh từ một thư mục nằm ngoài document root của website bằng chỉ thị **alias**. Cấu hình này thường dùng để ánh xạ URL prefix như **/assets/** tới một thư mục vật lý như **/srv/www/static-assets/**.

Điểm dễ gây lỗi là dấu gạch chéo cuối của URI trong **location** và đường dẫn filesystem trong **alias**. Với một prefix location kết thúc bằng dấu gạch chéo, Nginx thay phần URI đã khớp bằng giá trị alias rồi nối phần URI còn lại vào đường dẫn đó.

Ví dụ chuẩn:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}
```

Request:

```text
/assets/app.css
```

được ánh xạ tới:

```text
/srv/www/static-assets/app.css
```

Nếu alias thiếu dấu gạch chéo cuối:

```nginx
location /assets/ {
    alias /srv/www/static-assets;
}
```

phần URI còn lại là **app.css** và được nối ngay sau chuỗi alias, tạo thành đường dẫn:

```text
/srv/www/static-assetsapp.css
```

File không tồn tại nên request thường trả 404. Lỗi này dễ bị nhầm với file thiếu hoặc quyền filesystem không đúng.

Trong module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; phần nội dung tĩnh giải quyết cách định tuyến URL tới đúng file trên filesystem. Hiểu rõ alias giúp virtual host phục vụ assets từ thư mục riêng, đồng thời giữ cấu hình location dễ kiểm thử và bảo trì.

Bài học tập trung vào cách Nginx ghép URI với alias, cách chọn dấu gạch chéo cuối nhất quán, khác biệt giữa **root** và **alias**, xử lý URL thư mục thiếu dấu gạch chéo, thứ tự location, regex capture, kiểm soát quyền truy cập và kiểm thử đường dẫn thực tế.

Sau bài học, người học có thể:

1. Giải thích cách Nginx ánh xạ URI sang filesystem bằng alias.
2. Chọn dấu gạch chéo cuối phù hợp giữa prefix location và alias directory.
3. Phân biệt alias với root qua đường dẫn vật lý được tạo ra.
4. Xử lý URL thư mục như /assets và /assets/ một cách nhất quán.
5. Hiểu location prefix, exact match, ^~ và regex ảnh hưởng tới việc chọn alias.
6. Dùng alias với regex capture đúng cách.
7. Chẩn đoán 404/403, lỗi quyền đọc và sai đường dẫn.
8. Kiểm thử cấu hình bằng nginx -t, curl và log.

## 2. Nginx ánh xạ URI sang đường dẫn filesystem như thế nào?

### 2.1. URI và đường dẫn filesystem là hai thứ khác nhau

Một request HTTP có request target, ví dụ:

```text
GET /assets/css/site.css?v=12 HTTP/1.1
Host: static.example.test
```

Trong đó:

- **/assets/css/site.css** là URI path.
- **v=12** là query string, không phải một phần của đường dẫn file.
- **/srv/www/static-assets/css/site.css** là đường dẫn vật lý trên máy chủ trong ví dụ cấu hình.

Nginx chọn một location dựa trên URI đã chuẩn hóa, sau đó dùng **root** hoặc **alias** để xác định file cần phục vụ.

### 2.2. alias thay thế phần URI đã khớp

Với prefix location:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}
```

Nginx thực hiện ý tưởng ánh xạ:

```text
URI request:       /assets/css/site.css
Prefix location:   /assets/
Phần còn lại:      css/site.css
Alias directory:   /srv/www/static-assets/
Filesystem path:   /srv/www/static-assets/css/site.css
```

Có thể hình dung:

```text
URI:     /assets/ + css/site.css
Alias:   /srv/www/static-assets/ + css/site.css
                     |
                     v
         /srv/www/static-assets/css/site.css
```

Phần **/assets/** đã khớp được thay bằng đường dẫn alias. Nginx nối phần còn lại của URI vào alias để tạo đường dẫn file.

### 2.3. Dấu gạch chéo cuối phải được ghép nhất quán

Với directory mapping phổ biến, dùng cặp:

- Location prefix kết thúc bằng **/**.
- Alias directory cũng kết thúc bằng **/**.

Ví dụ:

```nginx
location /images/ {
    alias /data/www/images/;
}
```

Request **/images/logo.svg** được ánh xạ tới **/data/www/images/logo.svg**.

Dấu gạch chéo cuối của location được tính vào phần URI đã thay thế. Phần còn lại bắt đầu ngay bằng tên file hoặc thư mục con, không còn dấu slash đứng đầu. Vì vậy alias directory cần kết thúc bằng slash để phép nối tạo ra ranh giới thư mục đúng.

Đây là quy tắc dễ nhớ cho prefix alias tới thư mục: **/prefix/** đi cùng **/filesystem/directory/**.

### 2.4. Hai cấu hình sai thường gặp

**Sai trường hợp 1: location có slash, alias thiếu slash**

```nginx
location /images/ {
    alias /data/www/images;
}
```

Request **/images/logo.svg** có thể được ánh xạ thành:

```text
/data/www/imageslogo.svg
```

**Sai trường hợp 2: location không có slash cuối**

```nginx
location /images {
    alias /data/www/images/;
}
```

Request **/images/logo.svg** có phần còn lại bắt đầu bằng slash, có thể tạo đường dẫn có dấu slash kép. Trên một số filesystem, dấu slash kép bên trong đường dẫn vẫn được chuẩn hóa, nhưng location này còn khớp cả những URI như **/images-old/file.css**. Điều đó có thể tạo ánh xạ ngoài ý muốn.

Với thư mục công khai, hãy dùng prefix có ranh giới rõ ràng:

```nginx
location /images/ {
    alias /data/www/images/;
}
```

Không dựa vào việc filesystem có tự xử lý dấu slash kép để che giấu cấu hình thiếu nhất quán.

## 3. Khác biệt giữa alias và root

Cả **root** và **alias** đều giúp Nginx tìm file tĩnh, nhưng chúng tạo đường dẫn theo cách khác nhau.

### 3.1. root nối toàn bộ URI vào document root

Ví dụ:

```nginx
server {
    root /srv/www/site;

    location /assets/ {
        try_files $uri =404;
    }
}
```

Request **/assets/app.css** được ánh xạ tới **/srv/www/site/assets/app.css**.

Với root, Nginx nối URI path đầy đủ vào root directory.

### 3.2. alias thay phần URI prefix đã khớp

Ví dụ:

```nginx
server {
    location /assets/ {
        alias /srv/www/static-assets/;
    }
}
```

Cùng request **/assets/app.css** được ánh xạ tới **/srv/www/static-assets/app.css**.

Phần **/assets/** được thay bằng **/srv/www/static-assets/**. Thư mục vật lý không cần có tên assets.

### 3.3. Bảng so sánh

| Tiêu chí | root | alias |
| --- | --- | --- |
| Cách tạo đường dẫn | Nối URI path đầy đủ vào root | Thay phần URI khớp location bằng alias |
| Ví dụ location | /assets/ | /assets/ |
| Đường dẫn cấu hình | /srv/www/site | /srv/www/static-assets/ |
| URI | /assets/app.css | /assets/app.css |
| File được tìm | /srv/www/site/assets/app.css | /srv/www/static-assets/app.css |
| Khi phù hợp | URI phản ánh cấu trúc thư mục bên dưới document root | URL prefix cần trỏ tới thư mục có tên/vị trí khác |
| Điểm dễ lỗi | root đã chứa segment mà URI lại nối thêm segment tương tự | Dấu slash và ranh giới prefix không khớp |

### 3.4. Khi nào nên dùng root?

Nếu cấu trúc URL và thư mục vật lý tương ứng tự nhiên, root thường đơn giản hơn:

```nginx
server {
    listen 8080;
    server_name site.lab.test;

    root /srv/www/site;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

URL **/about.html** trỏ tới **/srv/www/site/about.html**; URL **/assets/app.css** trỏ tới **/srv/www/site/assets/app.css**.

### 3.5. Khi nào nên dùng alias?

Nếu URL cần ngắn hoặc ổn định trong khi file được lưu ở thư mục khác:

```nginx
location /downloads/ {
    alias /mnt/release-artifacts/;
}
```

URL **/downloads/v2/client.zip** trỏ tới **/mnt/release-artifacts/v2/client.zip**.

Alias cũng hữu ích khi cần tách file upload khỏi web root, tách assets do build tạo ra hoặc phục vụ một thư mục dữ liệu được mount từ volume riêng. Khi file nhạy cảm, cần kết hợp xác thực và quy tắc truy cập phù hợp.

## 4. Xử lý URL thiếu dấu gạch chéo cuối

### 4.1. /assets và /assets/ là hai URI khác nhau

Nếu cấu hình:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}
```

thì location prefix **/assets/** không khớp chính xác URI **/assets** vì URI đó thiếu dấu slash cuối.

Không nên giả định Nginx tự động thêm slash cho mọi alias directory. Quy tắc tự redirect đặc biệt của Nginx áp dụng cho một số location kết thúc bằng slash xử lý request qua các module proxy như proxy_pass, fastcgi_pass, uwsgi_pass, scgi_pass, memcached_pass hoặc grpc_pass. Alias phục vụ file tĩnh không nên dựa vào quy tắc redirect đó.

### 4.2. Tạo exact location để redirect

Có thể định nghĩa một exact match cho URI không có slash:

```nginx
server {
    location = /assets {
        return 308 /assets/$is_args$args;
    }

    location ^~ /assets/ {
        alias /srv/www/static-assets/;
        autoindex off;
    }
}
```

Khi client gọi **/assets**, Nginx trả redirect tới **/assets/**. Query string được giữ lại qua **$is_args$args**.

HTTP 308 giữ nguyên method khi redirect. Với tài nguyên tĩnh chỉ phục vụ GET/HEAD, 301 cũng thường được dùng. Chọn mã redirect theo semantics mà client và ứng dụng cần. Kiểm tra phiên bản Nginx nếu cần dùng mã 308.

### 4.3. Vì sao dùng exact match?

Dòng **location = /assets** chỉ khớp đúng URI **/assets**. Nó không bắt các đường dẫn con như **/assets/app.css**.

Location directory **location ^~ /assets/** xử lý các URI bắt đầu bằng **/assets/**.

| Request | Location | Kết quả |
| --- | --- | --- |
| /assets | Exact match | Redirect sang /assets/ |
| /assets/ | Prefix location | Tìm index hoặc xử lý directory |
| /assets/app.css | Prefix location | Tìm file trong alias directory |
| /assets/css/site.css | Prefix location | Tìm file trong thư mục con |
| /assets-old/app.css | Không khớp /assets/ | Đi qua location khác hoặc 404 |

### 4.4. Không dùng prefix thiếu ranh giới

Cấu hình:

```nginx
location /assets {
    alias /srv/www/static-assets/;
}
```

cũng có thể khớp:

- /assets/app.css
- /assets-old/app.css
- /assets_backup/data.json

Nếu mục tiêu là thư mục URL **/assets/**, prefix có slash giúp ranh giới rõ ràng. Với URI gốc không có slash, xử lý bằng exact match.

## 5. Thứ tự chọn location ảnh hưởng tới alias

Nginx không chọn location chỉ dựa vào thứ tự dòng trong file. Việc chọn location tuân theo quy tắc exact match, prefix và regex.

### 5.1. Exact match

Location có dấu bằng:

```nginx
location = /assets {
    return 308 /assets/;
}
```

Nếu URI khớp chính xác, Nginx chọn location này ngay.

### 5.2. Prefix location và ^~

Nginx tìm prefix location phù hợp dài nhất. Nếu prefix dài nhất có **^~**, Nginx không tiếp tục kiểm tra regex location:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
}
```

Dùng **^~** khi muốn static asset prefix được ưu tiên và không bị một regex location chung như **location ~ \.css$** hoặc **location ~ \.php$** bắt lại.

### 5.3. Regex location

Nếu prefix dài nhất không có ^~, Nginx có thể tiếp tục kiểm tra regex location theo thứ tự khai báo. Regex đầu tiên khớp sẽ được chọn.

Ví dụ:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}

location ~* \.css$ {
    expires 1h;
}
```

Request **/assets/app.css** có thể đi vào regex CSS location thay vì alias location, vì prefix location không có **^~**.

Nếu mục tiêu là mọi file trong **/assets/** đều do alias phục vụ, cấu hình:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
}
```

Các exact match vẫn được ưu tiên trước.

### 5.4. Bảng quy tắc tổng quát

| Loại location | Ví dụ | Vai trò |
| --- | --- | --- |
| Exact | location = /assets | Khớp đúng một URI |
| Prefix | location /assets/ | Khớp URI bắt đầu bằng prefix |
| Prefix ^~ | location ^~ /assets/ | Chọn prefix dài nhất và bỏ qua kiểm tra regex tiếp theo |
| Regex phân biệt hoa thường | location ~ \.css$ | Khớp theo regular expression |
| Regex không phân biệt hoa thường | location ~* \.jpg$ | Khớp regex không phân biệt hoa thường |

### 5.5. Không dùng ^~ nếu muốn regex xử lý file con

Có hệ thống muốn static directory chỉ xử lý ảnh, còn file PHP hoặc endpoint đặc biệt phải qua location khác. Khi đó cần thiết kế thứ tự và pattern cụ thể, thay vì thêm **^~** theo thói quen.

Ví dụ nếu alias chỉ phục vụ một nhóm đuôi file, có thể dùng regex alias riêng với capture và kiểm thử từng URI. Quy tắc location phải phản ánh chính sách routing thực tế.

## 6. Dùng alias với regex capture

### 6.1. Vì sao regex alias cần capture?

Với prefix location, Nginx biết phần prefix cần thay thế. Với regex location, không có một prefix cố định theo cùng cách. Vì vậy alias trong regex location cần tham chiếu capture để tạo đường dẫn file.

Ví dụ:

```nginx
location ~ ^/avatars/([A-Za-z0-9_-]+\.(?:png|jpe?g|webp))$ {
    alias /srv/www/user-avatars/$1;
}
```

Request **/avatars/alex.png** có capture **$1** là **alex.png**, nên file được tìm tại **/srv/www/user-avatars/alex.png**.

### 6.2. Allowlist phần tên file

Regex ở ví dụ trên giới hạn ký tự tên file và phần mở rộng được chấp nhận. Cách này giúp tránh việc đưa nguyên URI tùy ý vào đường dẫn filesystem.

Không dùng một alias động kiểu:

```nginx
location /files/ {
    alias /srv/private/$arg_path;
}
```

Giá trị query parameter do client kiểm soát có thể chứa ký tự hoặc đường dẫn ngoài ý muốn. Nếu cần truy cập file theo ID, nên ánh xạ ID đã xác thực qua ứng dụng hoặc một cấu trúc lưu trữ có kiểm soát, không nối trực tiếp input thô vào filesystem path.

### 6.3. Capture phải được dùng đúng vị trí

Nếu regex có nhiều capture, cần đặt tên hoặc số capture rõ ràng:

```nginx
location ~ ^/media/([0-9]{4})/([A-Za-z0-9_-]+\.webp)$ {
    alias /srv/media/$1/$2;
}
```

Request **/media/2026/banner.webp** trỏ tới **/srv/media/2026/banner.webp**.

Regex cần giới hạn phạm vi ký tự theo naming convention. Không cho phép capture chứa slash tùy ý nếu không có yêu cầu rõ ràng. Sau khi sửa regex, kiểm tra cả đường dẫn hợp lệ lẫn input bất thường.

## 7. Alias, index và try_files

### 7.1. Phục vụ index file

Nếu alias trỏ tới directory, có thể dùng index:

```nginx
location /docs/ {
    alias /srv/documentation/public/;
    index index.html;
}
```

Request **/docs/** có thể được xử lý bằng file **/srv/documentation/public/index.html**. Internal redirect tới URI index tiếp tục được xử lý qua location phù hợp.

Nếu không có index file và autoindex tắt, request tới directory có thể trả 403 hoặc lỗi liên quan tùy cấu hình và quyền filesystem. Không nên bật directory listing chỉ để che lỗi thiếu index.

### 7.2. try_files để trả 404 có chủ đích

Có thể kiểm tra file tồn tại trước khi phục vụ:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    try_files $uri =404;
}
```

Trong location alias, Nginx dùng cơ chế ánh xạ filesystem của location để kiểm tra candidate path. Hãy xác nhận hành vi bằng **nginx -t** và request thử trên đúng phiên bản Nginx.

Nếu không có yêu cầu fallback đặc biệt, alias tự trả lỗi khi file không tồn tại; try_files chủ yếu giúp thể hiện rõ hành vi fallback hoặc 404 trong cấu hình.

### 7.3. try_files và internal redirect

Một cấu hình có nhiều candidate:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    try_files $uri $uri/ =404;
}
```

Nginx thử file, sau đó thử directory, cuối cùng trả 404. Khi dùng directory candidate, cần hiểu việc index/internal redirect có thể chọn location lại. Không tạo fallback quay về chính URI một cách vòng lặp.

### 7.4. Không nhầm URI với filesystem path trong try_files

**$uri** là URI đã chuẩn hóa; **$request_filename** là đường dẫn file được Nginx tính từ root/alias cho request hiện tại. Khi chẩn đoán, hai biến có mục đích khác nhau.

Có thể ghi log tạm thời:

```nginx
log_format static_path
    'uri="$uri" request_uri="$request_uri" '
    'request_filename="$request_filename" '
    'document_root="$document_root" '
    'status=$status';

access_log /var/log/nginx/static-path.log static_path;
```

Đặt log_format trong **http** context và access_log trong server/location phù hợp. Đừng để log debug hoặc log path quá chi tiết lâu dài nếu nó làm lộ cấu trúc filesystem nội bộ.

## 8. Quyền filesystem và bảo vệ nội dung tĩnh

### 8.1. Nginx worker phải đọc được file

Alias có thể trỏ tới thư mục ngoài document root. Process worker của Nginx phải có quyền:

- Traverse (x) trên mọi thư mục cha trong đường dẫn.
- Read (r) trên file cần phục vụ.
- Read và traverse trên thư mục nếu cần đọc index.
- Quyền phù hợp với ACL, SELinux hoặc AppArmor nếu hệ thống bật các lớp kiểm soát đó.

Ví dụ:

```bash
namei -l /srv/www/static-assets/css/site.css
stat /srv/www/static-assets/css/site.css
```

namei -l giúp xem quyền trên từng thành phần của path. Chỉ thay đổi owner/group/mode sau khi xác định user worker thực tế và chính sách filesystem.

Không dùng chmod -R 777 để sửa lỗi 403. Cách đó cấp quyền ghi không cần thiết và có thể biến thư mục chứa nội dung tĩnh thành nơi bị sửa trái phép.

### 8.2. Tách file công khai và file riêng tư

Nếu alias phục vụ file public, đặt nó ở thư mục chỉ chứa nội dung được phép công khai:

```nginx
location ^~ /public-files/ {
    alias /srv/app/public-files/;
    autoindex off;
}
```

Không trỏ alias public tới thư mục chứa backup, config, upload chưa kiểm duyệt, secret hoặc file tạm.

### 8.3. internal cho file chỉ được trả qua ứng dụng

Với file cần xác thực ở ứng dụng trước, có thể dùng location nội bộ:

```nginx
location ^~ /_protected-files/ {
    internal;
    alias /srv/app/protected-files/;
}
```

Client không thể gọi trực tiếp URI nội bộ này. Ứng dụng có thể trả header **X-Accel-Redirect** tới URI nội bộ sau khi đã xác thực và quyết định quyền truy cập.

Cơ chế này yêu cầu backend và Nginx thống nhất URI nội bộ. Không gửi tên file tùy ý vào X-Accel-Redirect nếu ứng dụng chưa kiểm tra quyền và chuẩn hóa đường dẫn.

### 8.4. Giới hạn method

Với tài nguyên chỉ cho tải xuống:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    autoindex off;

    limit_except GET HEAD {
        deny all;
    }
}
```

limit_except giới hạn các method được phép trong location. Cần kiểm thử HEAD, GET và method không được phép để bảo đảm hành vi phù hợp.

### 8.5. Symlink và đường dẫn ngoài dự kiến

Nếu thư mục alias chứa symlink, file đích có thể nằm ngoài thư mục được dự định. Đánh giá có cần chính sách **disable_symlinks** hay không, và kiểm tra ownership/permission của target.

Đường dẫn alias cố định và quyền filesystem tối thiểu là nền tảng. Không coi việc URI đã được chuẩn hóa là lý do để nối mọi biến client-controlled vào đường dẫn.

## 9. Cache cho static assets

Alias thường phục vụ CSS, JavaScript, hình ảnh, font hoặc file build. Cache header giúp trình duyệt và CDN giảm số lần tải lại.

### 9.1. Cache cho file có version trong tên

Ví dụ file build có content hash:

```text
/assets/app.8a31f2c.css
/assets/main.54b10de.js
```

Có thể cache dài vì khi nội dung thay đổi, tên file cũng đổi:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    autoindex off;

    expires 30d;
}
```

Nginx tạo Expires và Cache-Control max-age theo chỉ thị expires. Chỉ dùng cache dài khi asset có URL versioned/content hash và quy trình deploy không ghi đè nội dung dưới cùng một tên.

### 9.2. File HTML và manifest thường cần chính sách khác

HTML thường trỏ tới tên asset mới sau deploy, vì vậy cache HTML quá lâu có thể khiến client giữ tham chiếu tới asset cũ hoặc asset đã bị xóa.

Có thể dùng location riêng:

```nginx
location = /index.html {
    root /srv/www/site;
    expires -1;
}
```

Đây là ví dụ chính sách cache riêng; chọn no-cache, no-store hoặc thời gian phù hợp với yêu cầu ứng dụng. Không áp dụng một expires dài cho mọi file chỉ vì chúng được phục vụ qua alias.

### 9.3. Không cache file nhạy cảm

Không thêm public hoặc thời hạn cache dài cho file cần xác thực hoặc chứa dữ liệu riêng tư. Cache policy phải phù hợp với quyền truy cập và khả năng chia sẻ cache giữa người dùng.

## 10. Cấu hình hoàn chỉnh cho thư mục assets

Ví dụ một virtual host phục vụ assets từ thư mục riêng:

```nginx
server {
    listen 8080;
    server_name static.lab.test;

    location = /assets {
        return 308 /assets/$is_args$args;
    }

    location ^~ /assets/ {
        alias /srv/www/static-assets/;
        autoindex off;
        try_files $uri =404;

        expires 30d;
    }

    location / {
        return 404;
    }
}
```

Các quyết định:

- Exact match /assets chuẩn hóa URL sang /assets/.
- Prefix ^~ /assets/ có ranh giới rõ và không bị regex location chung bắt lại.
- Alias path kết thúc bằng slash tương ứng với location URI.
- autoindex off giữ directory listing tắt.
- try_files thể hiện rõ 404 khi file không tồn tại.
- expires 30d phù hợp với tài sản có tên versioned; nếu file có thể bị ghi đè dưới cùng URL, giảm thời gian cache hoặc đổi chiến lược.

Nếu file này nằm trong conf.d đã được include trong http, không bọc thêm một khối http. Đường dẫn /srv/www/static-assets/ phải tồn tại và worker phải có quyền đọc.

## 11. Lab: kiểm tra dấu slash và alias trên Linux

Lab tạo một thư mục assets nhỏ, cấu hình Nginx loopback và dùng curl để quan sát URL, status và redirect. Không cần mở cổng ra mạng ngoài.

### 11.1. Sơ đồ lab

| Thành phần | Giá trị |
| --- | --- |
| Nginx listener | **127.0.0.1:18080** |
| Host kiểm thử | **static.lab.test** |
| Alias directory | **/srv/static-alias-lab/assets/** |
| File CSS | **/srv/static-alias-lab/assets/css/site.css** |
| File hình | **/srv/static-alias-lab/assets/img/logo.txt** |

### 11.2. Tạo file thử nghiệm

Trên Linux:

```bash
sudo mkdir -p /srv/static-alias-lab/assets/css
sudo mkdir -p /srv/static-alias-lab/assets/img

printf 'body { color: navy; }\n' | sudo tee /srv/static-alias-lab/assets/css/site.css
printf 'logo-placeholder\n' | sudo tee /srv/static-alias-lab/assets/img/logo.txt
printf '<h1>Static alias lab</h1>\n' | sudo tee /srv/static-alias-lab/assets/index.html
```

Thiết lập quyền đọc tối thiểu phù hợp với user/group của Nginx. Ví dụ nếu worker thuộc group www-data:

```bash
sudo chgrp -R www-data /srv/static-alias-lab
sudo chmod 750 /srv/static-alias-lab
sudo chmod 750 /srv/static-alias-lab/assets
sudo chmod 750 /srv/static-alias-lab/assets/css
sudo chmod 750 /srv/static-alias-lab/assets/img
sudo chmod 640 /srv/static-alias-lab/assets/css/site.css
sudo chmod 640 /srv/static-alias-lab/assets/img/logo.txt
sudo chmod 640 /srv/static-alias-lab/assets/index.html
```

Tên group và quyền cần điều chỉnh theo cài đặt thực tế. Nếu worker không thuộc group www-data, hãy chọn group phù hợp thay vì sao chép nguyên lệnh.

### 11.3. Cấu hình Nginx đúng

Tạo file cấu hình được include trong http context, ví dụ **static-alias-lab.conf**:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name static.lab.test;

    location = /assets {
        return 308 /assets/$is_args$args;
    }

    location ^~ /assets/ {
        alias /srv/static-alias-lab/assets/;
        autoindex off;
        try_files $uri =404;
    }

    location / {
        return 404;
    }
}
```

Nếu hệ thống include file này ở một vị trí khác, điều chỉnh cấu trúc để server nằm trong http context. Không đặt server của HTTP trong stream.

Kiểm tra và reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

### 11.4. Kiểm tra URL thiếu slash

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets'
```

Kỳ vọng status 308 và header Location trỏ tới /assets/. Nếu có query string, kiểm tra nó được giữ lại.

### 11.5. Kiểm tra file trong alias directory

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets/css/site.css'

curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets/img/logo.txt'
```

Kỳ vọng HTTP 200 và nội dung file tương ứng. Nếu trả 404, kiểm tra đường dẫn alias sau khi ghép suffix, tên file và quyền truy cập từng thư mục cha.

### 11.6. Kiểm tra file không tồn tại

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets/missing.css'
```

Kỳ vọng 404. Không nên trả nội dung index hoặc directory listing cho một file không tồn tại nếu cấu hình yêu cầu static file chính xác.

### 11.7. Kiểm tra prefix gần giống

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets-old/css/site.css'
```

Kỳ vọng 404 từ location / của lab. URI /assets-old/ không được xem là con của /assets/.

Phép thử này giúp phát hiện cấu hình prefix thiếu dấu slash như location /assets.

### 11.8. Tái hiện lỗi alias thiếu slash

Trong môi trường lab, thay tạm:

```nginx
alias /srv/static-alias-lab/assets/;
```

bằng:

```nginx
alias /srv/static-alias-lab/assets;
```

Kiểm tra cấu hình rồi gọi lại /assets/css/site.css. Đường dẫn ghép có thể thành:

```text
/srv/static-alias-lab/assetscss/site.css
```

Request thường trả 404. Đọc error log để xem chính xác Nginx đang cố mở file nào. Sau thử nghiệm, khôi phục slash cuối và kiểm tra/reload lại.

### 11.9. Kiểm tra quyền filesystem

Nếu đường dẫn được ghép đúng nhưng trả 403 hoặc Nginx log báo permission denied:

```bash
namei -l /srv/static-alias-lab/assets/css/site.css
stat /srv/static-alias-lab/assets/css/site.css
sudo tail -n 50 /var/log/nginx/error.log
```

Kiểm tra quyền traverse trên từng thư mục, quyền read trên file, user worker, ACL và SELinux/AppArmor. Sửa đúng quyền cần thiết rồi thử lại.

### 11.10. Kiểm tra root để so sánh

Thêm một thư mục song song:

```bash
sudo mkdir -p /srv/static-alias-lab/root-assets
printf 'root mapping\n' | sudo tee /srv/static-alias-lab/root-assets/root.txt
```

Thêm location vào server:

```nginx
location ^~ /root-assets/ {
    root /srv/static-alias-lab;
    try_files $uri =404;
}
```

Request /root-assets/root.txt được tìm tại /srv/static-alias-lab/root-assets/root.txt. So sánh với alias /assets/, nơi Nginx thay URI prefix bằng alias directory.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| /assets/file.css trả 404 | Alias thiếu slash cuối, tên file sai hoặc file không tồn tại | Đọc error log và kiểm tra đường dẫn ghép |
| /assets trả 404 | Location /assets/ không khớp URI thiếu slash | Thêm exact location redirect |
| /assets-old/file.css bị phục vụ nhầm | Prefix location dùng /assets thay vì /assets/ | Kiểm tra ranh giới prefix |
| File có tồn tại nhưng trả 403 | Worker thiếu quyền traverse/read hoặc bị SELinux/AppArmor chặn | namei -l, error log, ACL/security context |
| CSS/JS đi vào PHP regex location | Regex location được chọn sau prefix thường | Dùng ^~ hoặc thiết kế location rõ hơn |
| File con không map đúng trong regex alias | Capture không được khai báo hoặc tham chiếu sai | Kiểm tra regex và $1, $2 |
| Directory trả 403 | Thiếu index và autoindex tắt | Kiểm tra index và quyền directory |
| File cũ còn trong browser | Cache header dài hoặc URL không versioned | Kiểm tra Expires/Cache-Control và deploy naming |
| Alias vô tình lộ file riêng tư | Trỏ vào thư mục chứa dữ liệu nhạy cảm hoặc thiếu kiểm soát truy cập | Rà soát alias root, ACL, internal và quyền |
| try_files trả 404 dù file tồn tại | Candidate path, alias mapping hoặc location được chọn không đúng | Ghi $request_filename, kiểm tra nginx -T |
| Request có dấu slash kép cho kết quả khác | URI normalization hoặc cấu hình merge_slashes/location | Kiểm tra $request_uri, $uri, merge_slashes |

### 12.1. Quy trình điều tra 404

1. Ghi lại URL đầy đủ, method và Host.
2. Xác định location thực sự được chọn.
3. Kiểm tra dấu slash cuối của location và alias.
4. Tính phần URI suffix sau prefix.
5. Ghép suffix vào alias directory để xác định file vật lý.
6. Kiểm tra file bằng stat và quyền đường dẫn bằng namei -l.
7. Đọc error log để phân biệt file not found và permission denied.
8. Kiểm tra lại bằng curl sau khi sửa.

### 12.2. Xem cấu hình Nginx đã nạp

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
```

nginx -T hiển thị cấu hình sau khi include, hữu ích để tìm location bị định nghĩa ở file khác. Kết quả có thể chứa đường dẫn nội bộ hoặc thông tin nhạy cảm; kiểm duyệt trước khi chia sẻ.

### 12.3. Ghi log đường dẫn trong lúc debug

Có thể tạo log format tạm thời trong http:

```nginx
log_format alias_debug
    'uri="$uri" request_uri="$request_uri" '
    'file="$request_filename" status=$status';

access_log /var/log/nginx/alias-debug.log alias_debug;
```

Sau khi xác định nguyên nhân, bỏ log debug nếu không còn cần thiết. Tránh ghi log path nhạy cảm vào nơi người dùng không được phép đọc.

## 13. Các quy tắc an toàn khi dùng alias

- Dùng đường dẫn filesystem tuyệt đối để cấu hình dễ kiểm tra.
- Với directory mapping, ghép **/prefix/** với **/absolute/directory/**.
- Xử lý URI gốc không slash bằng exact location.
- Dùng **^~** khi static prefix phải thắng các regex location chung.
- Với regex alias, dùng capture giới hạn ký tự và extension.
- Không nối trực tiếp query parameter hoặc header do client gửi vào alias path.
- Tách nội dung public khỏi upload, backup, secret và file tạm.
- Giữ **autoindex off** trừ khi có yêu cầu directory listing rõ ràng.
- Dùng quyền filesystem tối thiểu; không sửa lỗi bằng **chmod 777**.
- Cân nhắc **internal** và X-Accel-Redirect cho file cần ứng dụng xác thực.
- Chọn Cache-Control theo vòng đời nội dung và URL versioning.
- Kiểm tra URI thiếu slash, URI gần giống, file thiếu, regex và quyền đọc sau mỗi thay đổi.

## 14. Bài tập thực hành

### Bài 1 — Tính đường dẫn alias

Cho cấu hình:

```nginx
location /media/ {
    alias /mnt/content/media/;
}
```

Tính đường dẫn vật lý cho các URI:

- /media/photo.jpg
- /media/2026/banner.webp
- /media/css/site.css

Giải thích phần prefix được thay thế và phần suffix được nối.

### Bài 2 — Tìm lỗi dấu slash

Cho:

```nginx
location /assets/ {
    alias /srv/app/assets;
}
```

Một request /assets/app.js trả 404 dù file /srv/app/assets/app.js tồn tại. Xác định đường dẫn mà Nginx có thể đang tìm và sửa cấu hình.

### Bài 3 — Phân biệt root và alias

Viết hai location phục vụ cùng URI /images/logo.png: một dùng root /srv/site, một dùng alias /srv/static-images/. Nêu đường dẫn vật lý trong mỗi trường hợp.

### Bài 4 — Chuẩn hóa slash

Thiết kế exact location cho /downloads để redirect sang /downloads/, giữ query string và phục vụ các file con bằng alias.

### Bài 5 — Location precedence

Có một regex location ~* \.css$ dùng chung cho toàn website và một alias prefix /assets/. Giải thích khi nào regex được chọn và cách ^~ thay đổi kết quả.

### Bài 6 — Regex alias

Viết location chỉ cho phép file avatar có tên gồm chữ, số, dấu gạch ngang và underscore, đuôi png/jpg/webp. Dùng capture để ánh xạ vào /srv/avatars/.

### Bài 7 — Quyền filesystem

File có tồn tại nhưng Nginx trả 403. Viết các bước kiểm tra worker user, quyền traverse thư mục cha, quyền đọc file và security policy của hệ điều hành.

### Bài 8 — Cache static content

Đề xuất cache policy cho file build có content hash và file HTML thay đổi mỗi lần deploy. Giải thích vì sao không nên dùng cùng thời hạn cache dài cho cả hai.

### Bài 9 — Kiểm thử hồi quy

Tạo checklist curl cho /assets, /assets/, file tồn tại, file không tồn tại, /assets-old/, query string, HEAD và method không được phép. Ghi status và Location header kỳ vọng.

### Tiêu chí nghiệm thu

- Tính đúng đường dẫn filesystem từ URI và alias.
- Giải thích được vì sao slash cuối của prefix location và alias directory cần ghép nhất quán.
- Phân biệt đúng root và alias.
- Xử lý URI thiếu slash bằng exact location.
- Hiểu exact, prefix, ^~ và regex location precedence.
- Dùng regex capture an toàn khi alias.
- Chẩn đoán được 404 và 403 bằng log cùng quyền filesystem.
- Không để alias public trỏ vào dữ liệu riêng tư.
- Kiểm thử được redirect, file mapping, missing file và prefix gần giống.

## 15. Tài liệu tham khảo chính thức

- [NGINX Core Module — alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): cách thay URI prefix bằng đường dẫn filesystem.
- [NGINX Core Module — root](https://nginx.org/en/docs/http/ngx_http_core_module.html#root): cách nối URI vào document root.
- [NGINX Core Module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): exact, prefix, regex và thứ tự chọn location.
- [NGINX Core Module — try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files): kiểm tra file theo root/alias và fallback.
- [NGINX Core Module — index](https://nginx.org/en/docs/http/ngx_http_index_module.html#index): xử lý index file và internal redirect.
- [NGINX Core Module — disable_symlinks](https://nginx.org/en/docs/http/ngx_http_core_module.html#disable_symlinks): kiểm soát truy cập qua symbolic link.
- [NGINX Core Module — expires](https://nginx.org/en/docs/http/ngx_http_headers_module.html#expires): thiết lập Expires và Cache-Control cho nội dung.
- [NGINX Internal Redirects](https://nginx.org/en/docs/http/ngx_http_core_module.html#internal): giới hạn URI chỉ được gọi qua internal redirect.
