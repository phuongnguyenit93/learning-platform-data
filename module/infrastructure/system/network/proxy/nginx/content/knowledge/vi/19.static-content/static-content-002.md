# Phân biệt root và alias trong ánh xạ URI tới tệp

## 1. Bài toán: URL không phải là đường dẫn trên đĩa

Trong chương **Nội dung tĩnh** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Phạm vi module mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Khi phục vụ nội dung tĩnh, Nginx phải chuyển URI mà client yêu cầu thành đường dẫn tệp trong hệ thống filesystem.

Ví dụ client yêu cầu:

```http
GET /assets/css/site.css HTTP/1.1
Host: www.example.test
```

Nginx cần biết file nào tương ứng với URI đó, chẳng hạn:

```text
/srv/www/site/assets/css/site.css
```

Hai directive thường dùng để thực hiện ánh xạ này là `root` và `alias`. Cả hai đều chỉ ra vị trí trên filesystem, nhưng quy tắc ghép đường dẫn khác nhau:

- `root` nối URI vào thư mục gốc được khai báo.
- `alias` thay phần URI khớp với prefix của `location` bằng đường dẫn được khai báo.

Hiểu nhầm hai quy tắc này dễ gây 404, trỏ nhầm thư mục, lộ file ngoài ý muốn hoặc khiến một `location` regex khác giành quyền xử lý request.

Sau bài này, bạn có thể:

1. Giải thích cách Nginx chuyển URI thành đường dẫn file.
2. Phân biệt quy tắc nối URI của `root` với quy tắc thay prefix của `alias`.
3. Tính chính xác đường dẫn filesystem cho một request cụ thể.
4. Chọn directive phù hợp cho document root, thư mục assets, media và thư mục nằm ngoài web root.
5. Viết `location` prefix và regex an toàn, hiểu thứ tự chọn location.
6. Xử lý dấu `/` ở cuối, `try_files`, `index` và internal redirect.
7. Dùng biến Nginx và log để chẩn đoán đường dẫn thực tế.
8. Kiểm soát quyền truy cập, symlink, directory listing và lỗi ánh xạ tệp.

> **Phạm vi:** Các địa chỉ, hostname và thư mục trong ví dụ là dữ liệu minh họa cho môi trường lab; thay bằng đường dẫn và hostname của hệ thống do bạn quản lý.

## 2. Mô hình ánh xạ URI tới filesystem

### 2.1. URI và đường dẫn file là hai khái niệm khác nhau

URI là phần đường dẫn trong HTTP request, ví dụ `/images/logo.png`. Đường dẫn filesystem là vị trí tệp mà hệ điều hành nhìn thấy, ví dụ `/srv/media/logo.png`.

Một URI không tự chứa thông tin thư mục trên máy chủ. Nginx quyết định cách ánh xạ dựa trên:

- `server` đã được chọn theo địa chỉ, port và hostname.
- `location` khớp URI sau bước chuẩn hóa.
- `root` hoặc `alias` có hiệu lực trong context đó.
- Các thao tác nội bộ như rewrite, `try_files`, `index` hoặc internal redirect.
- Quyền đọc file và quy tắc filesystem của hệ điều hành.

```mermaid
flowchart TD
    A["HTTP request: /assets/css/site.css"] --> B["Chọn virtual server"]
    B --> C["Chuẩn hóa URI và chọn location"]
    C --> D{"Directive ánh xạ"}
    D -->|"root"| E["Thư mục root + URI"]
    D -->|"alias"| F["Thay location prefix bằng alias path"]
    E --> G["Đường dẫn filesystem"]
    F --> G
    G --> H{"File tồn tại và Nginx được phép đọc?"}
    H -->|Có| I["Trả nội dung tĩnh"]
    H -->|Không| J["404 hoặc lỗi filesystem"]
```

### 2.2. Quy tắc của root

Cú pháp:

```nginx
root path;
```

`root` có thể được đặt trong context `http`, `server` hoặc `location`. Nginx nối giá trị `root` với URI để tạo đường dẫn file. Ví dụ:

```nginx
server {
    listen 8080;
    server_name www.example.test;

    root /srv/www/site;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Với request:

```text
/assets/css/site.css
```

Nginx tìm file:

```text
/srv/www/site/assets/css/site.css
```

Công thức dễ nhớ:

```text
filesystem path = root path + request URI
```

Trong trường hợp trên:

```text
/srv/www/site + /assets/css/site.css
= /srv/www/site/assets/css/site.css
```

`root` giữ nguyên toàn bộ URI khi ghép vào thư mục. Vì vậy thư mục `assets` vẫn xuất hiện trong đường dẫn file.

### 2.3. Quy tắc của alias

Cú pháp:

```nginx
alias path;
```

`alias` được dùng trong context `location`. Với prefix location, Nginx thay phần URI khớp với prefix location bằng đường dẫn alias, sau đó nối phần URI còn lại.

Ví dụ:

```nginx
location /assets/ {
    alias /srv/cdn-files/;
}
```

Request:

```text
/assets/css/site.css
```

Phần khớp location là:

```text
/assets/
```

Phần còn lại là:

```text
css/site.css
```

Nginx thay prefix `/assets/` bằng `/srv/cdn-files/`, do đó file cần đọc là:

```text
/srv/cdn-files/css/site.css
```

Công thức:

```text
filesystem path = alias path + phần URI còn lại sau location prefix
```

### 2.4. So sánh trực tiếp cùng một URI

Giả sử request luôn là `/assets/css/site.css`:

| Cấu hình | Đường dẫn filesystem |
| --- | --- |
| `root /srv/www/site;` | `/srv/www/site/assets/css/site.css` |
| `alias /srv/cdn-files/;` trong `location /assets/` | `/srv/cdn-files/css/site.css` |

Sơ đồ:

```text
URI: /assets/css/site.css

root /srv/www/site
     + /assets/css/site.css
     = /srv/www/site/assets/css/site.css

location /assets/ + alias /srv/cdn-files/
     /assets/  -> /srv/cdn-files/
     css/site.css được nối vào
     = /srv/cdn-files/css/site.css
```

Đây là khác biệt cốt lõi. Đừng chọn directive theo cảm giác rằng `root` là “thư mục chính” còn `alias` là “thư mục phụ”; hãy tính đường dẫn đích cụ thể.

## 3. Khi nào nên dùng root, khi nào nên dùng alias?

### 3.1. Dùng root cho document root của website

Nếu cấu trúc thư mục trên đĩa phản ánh trực tiếp URI của website, `root` thường đơn giản và dễ bảo trì:

```text
/srv/www/site/
├── index.html
├── about/
│   └── index.html
├── assets/
│   ├── css/
│   │   └── site.css
│   └── js/
│       └── app.js
└── images/
    └── logo.png
```

Cấu hình:

```nginx
server {
    listen 8080;
    server_name www.example.test;

    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Ánh xạ:

| URI | File |
| --- | --- |
| `/` | `/srv/www/site/index.html` |
| `/about/` | `/srv/www/site/about/index.html` |
| `/assets/css/site.css` | `/srv/www/site/assets/css/site.css` |
| `/images/logo.png` | `/srv/www/site/images/logo.png` |

Với document root, URI và cây thư mục có cùng cấu trúc nên `root` tránh phải viết nhiều `alias`.

### 3.2. Dùng alias khi URL và thư mục vật lý khác nhau

Một ứng dụng có thể công khai URI `/media/` nhưng lưu file tại `/mnt/storage/user-media/`, nằm ngoài document root:

```text
/srv/www/site/
└── index.html

/mnt/storage/user-media/
├── avatar/
│   └── user-42.png
└── documents/
    └── brochure.pdf
```

Cấu hình:

```nginx
server {
    listen 8080;
    server_name www.example.test;

    root /srv/www/site;

    location /media/ {
        alias /mnt/storage/user-media/;
    }
}
```

Ánh xạ:

| URI | File |
| --- | --- |
| `/media/avatar/user-42.png` | `/mnt/storage/user-media/avatar/user-42.png` |
| `/media/documents/brochure.pdf` | `/mnt/storage/user-media/documents/brochure.pdf` |

Ở đây `alias` thích hợp vì prefix URL `/media/` được thay bằng thư mục vật lý `/mnt/storage/user-media/`.

### 3.3. Dùng root cho prefix vẫn giữ tên thư mục

Nếu muốn `/media/` ánh xạ thành thư mục con `media` bên trong một web root, hãy dùng `root`:

```nginx
server {
    root /srv/www/site;

    location /media/ {
        # Kế thừa root từ server.
    }
}
```

Request `/media/avatar/user-42.png` sẽ tìm:

```text
/srv/www/site/media/avatar/user-42.png
```

Nếu dùng `alias /srv/www/site/media/;` trong cùng location, kết quả cũng là:

```text
/srv/www/site/media/avatar/user-42.png
```

Hai cấu hình tình cờ cho cùng kết quả ở ví dụ này, nhưng cách tính khác nhau. Nếu đổi URI prefix thành `/uploads/`, `root` vẫn nối cả `uploads`; `alias` vẫn thay prefix bằng thư mục được chỉ định.

### 3.4. Bảng quyết định

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Toàn bộ website nằm dưới một document root | `root` | URI phản ánh cấu trúc thư mục |
| URI prefix cần trỏ tới thư mục vật lý khác tên | `alias` | Thay prefix URL bằng đường dẫn lưu trữ |
| Thư mục con có cùng tên với URI | `root` thường đơn giản hơn | Không cần thay prefix |
| Regex location với nhóm capture trong đường dẫn | `alias` có capture | Có thể tạo đường dẫn từ phần khớp |
| SPA cần fallback về `index.html` trong document root | `root` + `try_files` | Cấu hình phổ biến, dễ hiểu |
| File riêng tư nằm ngoài document root | `alias` kết hợp `internal` hoặc cơ chế cấp quyền | Không công khai trực tiếp thư mục |

## 4. Dấu gạch chéo cuối đường dẫn

Dấu `/` ở cuối `location` và `alias` rất quan trọng khi ánh xạ thư mục.

### 4.1. Cặp dấu slash nên tương ứng

Cấu hình rõ ràng:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

Request:

```text
/images/photo.jpg
```

Kết quả:

```text
/srv/data/images/photo.jpg
```

Prefix `/images/` được thay bằng `/srv/data/images/`; phần còn lại là `photo.jpg`.

### 4.2. Thiếu slash ở alias path

Ví dụ dễ gây lỗi:

```nginx
location /images/ {
    alias /srv/data/images;
}
```

Khi nối phần URI còn lại, đường dẫn có thể bị ghép thành dạng:

```text
/srv/data/imagesphoto.jpg
```

Vì vậy khi ánh xạ một thư mục bằng prefix location, thường dùng dấu `/` ở cuối cả location và alias path:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

Không áp dụng quy tắc này máy móc cho alias tới một file cụ thể hoặc regex alias; hãy tính lại phần prefix được thay và phần capture được nối.

### 4.3. Xử lý URI không có slash cuối

Với:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

request `/images/photo.jpg` khớp như mong đợi. Request `/images` không có slash cuối không phải cùng URI với `/images/`. Nếu muốn canonical URL có slash cuối, xử lý riêng:

```nginx
location = /images {
    return 301 /images/;
}

location /images/ {
    alias /srv/data/images/;
}
```

Quy tắc tự động redirect slash của Nginx được áp dụng trong một số prefix location kết thúc bằng slash khi dùng các directive xử lý proxy/FastCGI/gRPC khác; không nên dựa vào hành vi đó để thay cho quy tắc URL của một thư mục alias tĩnh.

### 4.4. Tránh prefix quá rộng

Cấu hình:

```nginx
location /images {
    alias /srv/data/images/;
}
```

có prefix có thể khớp cả URI như `/images-old/file.txt`, tùy cách chọn location và các location cạnh tranh. Với thư mục URL, ưu tiên prefix có slash:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

và khai báo exact location cho `/images` nếu cần redirect hoặc trả nội dung riêng.

## 5. Thứ tự chọn location ảnh hưởng trực tiếp tới root và alias

### 5.1. Nginx chọn location như thế nào?

Một request có thể khớp nhiều location. Quy tắc khái quát:

1. Location exact `location = /path` được xét ưu tiên cao nhất.
2. Nginx tìm prefix location dài nhất.
3. Nếu prefix dài nhất có `^~`, Nginx không xét các regex location sau đó.
4. Nếu không có `^~`, Nginx xét regex location theo thứ tự khai báo; regex đầu tiên khớp sẽ được chọn.
5. Nếu không có regex khớp, prefix location dài nhất được dùng.

Do đó, request `/images/logo.png` có thể vào regex location xử lý `.png` thay vì prefix alias `/images/` nếu regex khớp và prefix không có `^~`.

### 5.2. Regex location có thể ghi đè prefix alias

Ví dụ:

```nginx
server {
    root /srv/www/site;

    location /images/ {
        alias /srv/cdn/images/;
    }

    location ~* \.(png|jpg|jpeg)$ {
        root /srv/fallback;
    }
}
```

Request `/images/logo.png` có thể được regex location xử lý. Khi đó đường dẫn sẽ dựa trên `root /srv/fallback` thay vì alias `/srv/cdn/images/`.

Nếu muốn toàn bộ prefix `/images/` được xử lý bởi location đó trước regex, dùng `^~`:

```nginx
location ^~ /images/ {
    alias /srv/cdn/images/;
}
```

`^~` chặn việc xét regex location sau khi prefix này được chọn. Chỉ dùng khi thực sự muốn prefix đó sở hữu mọi URI bên dưới.

### 5.3. Regex location và capture group với alias

Khi URI có cấu trúc cần trích một phần để tạo đường dẫn, regex location có thể dùng capture:

```nginx
location ~ ^/avatars/(?<user_id>[0-9]+)/(?<file_name>[^/]+\.(?:png|jpg|jpeg))$ {
    alias /srv/avatar-store/$user_id/$file_name;
}
```

Request:

```text
/avatars/42/profile.png
```

có capture:

- `user_id = 42`
- `file_name = profile.png`

Đường dẫn:

```text
/srv/avatar-store/42/profile.png
```

Khi dùng regex location với `alias`, cần tham chiếu capture group trong giá trị alias. Không nên viết một alias tĩnh rồi giả định Nginx tự loại phần URI khớp regex giống prefix location.

Regex cần chặn dấu `/` trong từng thành phần nếu thiết kế chỉ cho phép một cấp thư mục. Đồng thời giới hạn ký tự và kiểu ID theo định dạng ứng dụng thay vì chấp nhận chuỗi tùy ý.

## 6. root/alias kết hợp try_files và index

### 6.1. try_files với root

`try_files` kiểm tra lần lượt file hoặc thư mục có tồn tại theo root/alias hiện hành. Ví dụ website thông thường:

```nginx
server {
    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

- `$uri`: thử file tương ứng URI.
- `$uri/`: thử thư mục tương ứng URI.
- `=404`: nếu không có ứng viên nào tồn tại, trả 404.

Với SPA, fallback có thể là một URI nội bộ:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Nếu request `/settings/profile` không có file vật lý, Nginx chuyển nội bộ sang `/index.html`. Đây là URI fallback, không phải đường dẫn file tuyệt đối.

Cần tách API khỏi fallback SPA để lỗi API không bị trả HTML:

```nginx
location ^~ /api/ {
    proxy_pass http://app_backend;
}

location / {
    try_files $uri $uri/ /index.html;
}
```

### 6.2. try_files trong alias location

Ví dụ thư mục ảnh nằm ngoài document root:

```nginx
location /images/ {
    alias /srv/cdn/images/;
    try_files $uri =404;
}
```

Các đường dẫn thử được đánh giá theo ánh xạ `alias` của location hiện hành. Không tự nối thêm prefix `/images/` vào đường dẫn alias một lần nữa. Khi kiểm thử, hãy thử cả file tồn tại, file không tồn tại và URI con có nhiều cấp để xác nhận kết quả filesystem thực tế.

Trong một số cấu hình phức tạp có regex, rewrite hoặc biến, `try_files` có thể khó đọc. Nếu mục tiêu chỉ là phục vụ file tĩnh, hãy giữ quy tắc ánh xạ đơn giản và dùng `=404` khi không cần fallback.

### 6.3. index và internal redirect

Ví dụ:

```nginx
server {
    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Khi client yêu cầu `/docs/`, Nginx tìm thư mục `/srv/www/site/docs/`. Nếu tìm thấy index file, module index có thể thực hiện internal redirect tới URI index, ví dụ `/docs/index.html`; request được xử lý lại theo location phù hợp.

Điều này quan trọng khi nhiều location có `root` hoặc `alias` khác nhau. Đừng chỉ tính đường dẫn cho URI ban đầu; hãy kiểm tra cả URI sau internal redirect.

### 6.4. autoindex không phải index

`index` chỉ định tên file index được tìm trong thư mục, ví dụ `index.html`. `autoindex on` tạo danh sách nội dung thư mục khi không tìm thấy index file. Mặc định autoindex thường tắt.

Không bật directory listing cho thư mục chứa dữ liệu người dùng hoặc file triển khai nếu chưa có chủ đích. Nếu chỉ muốn phục vụ file có tên cụ thể, có thể đặt:

```nginx
location /downloads/ {
    alias /srv/downloads/;
    autoindex off;
}
```

## 7. Biến giúp kiểm tra đường dẫn thực tế

Nginx cung cấp một số biến hữu ích:

| Biến | Ý nghĩa |
| --- | --- |
| `$uri` | URI hiện tại sau chuẩn hóa, có thể thay đổi qua rewrite/internal redirect |
| `$request_uri` | URI nguyên bản client gửi, gồm query string |
| `$document_root` | Giá trị root hoặc alias áp dụng cho request hiện tại |
| `$request_filename` | Đường dẫn filesystem tương ứng với request hiện tại theo root/alias |
| `$realpath_root` | Đường dẫn root đã giải quyết symbolic link |

Khi debug, `$request_filename` đặc biệt hữu ích vì cho biết Nginx đang tính tới file nào.

Ví dụ log:

```nginx
log_format static_path
    '$remote_addr "$request" '
    'uri="$uri" request_uri="$request_uri" '
    'document_root="$document_root" '
    'request_filename="$request_filename" '
    'status=$status';

server {
    listen 8080;
    server_name static.example.test;

    root /srv/www/site;
    access_log /var/log/nginx/static-path.log static_path;

    location /images/ {
        alias /srv/cdn/images/;
    }
}
```

Khi request `/images/logo.png` đến, log giúp đối chiếu URI và đường dẫn file mà Nginx tính ra. Nếu `$request_filename` đúng nhưng status là 404, kiểm tra file có thực sự tồn tại và quyền truy cập. Nếu đường dẫn sai, kiểm tra location được chọn, root/alias có hiệu lực và slash cuối.

Không ghi log quá chi tiết trên mọi request production nếu lượng log lớn hoặc đường dẫn tiết lộ cấu trúc nội bộ. Dùng log debug/path trong thời gian chẩn đoán và bảo vệ quyền đọc file log.

## 8. Quyền truy cập và an toàn filesystem

### 8.1. root và alias không tự giới hạn quyền đọc

`root` và `alias` chỉ xác định cách ánh xạ URI. Chúng không tự cấp quyền truy cập cho người dùng và không thay thế authorization. Nginx worker phải có quyền traverse các thư mục cha và đọc file đích.

Nếu file tồn tại nhưng Nginx không có quyền đọc, có thể thấy lỗi `Permission denied` trong error log thay vì 404 thông thường. Cần kiểm tra owner, group, mode, ACL, SELinux/AppArmor và quyền của user chạy worker.

### 8.2. Không ánh xạ thư mục nhạy cảm ra URL công khai

Tránh đặt alias tới thư mục chứa:

- File cấu hình và secret.
- Private key, token, credential.
- Backup database hoặc bản dump.
- Source code và file môi trường.
- File tạm hoặc upload chưa qua kiểm tra.
- Dữ liệu riêng tư của người dùng mà chưa kiểm tra quyền.

Ví dụ không an toàn:

```nginx
location / {
    alias /srv/application/;
}
```

Nếu `/srv/application/` chứa cả source code và cấu hình runtime, request URI có thể làm lộ file không nên public. Hãy tạo một thư mục public riêng chỉ chứa tài nguyên được phép phân phối.

### 8.3. Symlink và thư mục con

Một đường dẫn nằm bên dưới web root vẫn có thể dẫn qua symbolic link tới nơi khác. Việc chuẩn hóa URI ngăn một số dạng traversal bằng `..`, nhưng không biến root/alias thành sandbox filesystem tuyệt đối.

Có thể cân nhắc `disable_symlinks` theo mô hình triển khai:

```nginx
location /public-files/ {
    alias /srv/public-files/;
    disable_symlinks on;
}
```

Directive này có tác động hiệu năng và cách xử lý symlink phụ thuộc filesystem/quyền. Chỉ bật sau khi kiểm tra yêu cầu của ứng dụng và tài liệu Nginx; không coi nó thay thế quyền filesystem tối thiểu.

### 8.4. Tên file do người dùng kiểm soát

Nếu người dùng tải file lên và tên file được dùng để tạo URL, không ghép trực tiếp input tùy ý vào alias variable hoặc đường dẫn filesystem. Hãy:

- Tạo tên lưu trữ an toàn phía server, ví dụ UUID.
- Chuẩn hóa và xác thực ID/path theo allowlist.
- Không cho ký tự `/`, `..` hoặc separator không mong muốn lọt vào thành phần tên.
- Lưu metadata và quyền sở hữu trong ứng dụng.
- Kiểm tra authorization trước khi phát URL hoặc thực hiện internal redirect.
- Không tin header `Host`, query string hay header tùy ý làm đường dẫn file.

### 8.5. Phục vụ file riêng tư qua internal location

Có thể dùng `internal` để chỉ cho phép request nội bộ Nginx đi vào location, ví dụ qua cơ chế `X-Accel-Redirect` do backend đã xác thực phát ra:

```nginx
location /_protected_files/ {
    internal;
    alias /srv/private-files/;
}
```

Backend kiểm tra user và quyền truy cập trước, rồi trả header internal redirect tới URI nội bộ phù hợp. Client không thể gọi trực tiếp location `internal`. Cần giới hạn backend được phép phát header đó và không để user tự chọn URI nội bộ.

Đây là một mô hình tích hợp, không phải chỉ thêm `internal` là có hệ thống phân quyền hoàn chỉnh. Quyền truy cập vẫn phải được xác minh ở ứng dụng trước khi cấp file.

## 9. Cache và header cho nội dung tĩnh

Sau khi ánh xạ đúng file, có thể cấu hình cache cho assets. Ví dụ:

```nginx
location ^~ /assets/ {
    alias /srv/cdn-assets/;

    expires 7d;
    add_header X-Content-Type-Options nosniff always;
}
```

`expires 7d` tạo header thời gian hết hạn cache cho client. Với file có tên chứa hash/version bất biến, có thể dùng cache dài hơn:

```nginx
location ^~ /assets/ {
    alias /srv/cdn-assets/;

    add_header Cache-Control "public, max-age=31536000, immutable" always;
}
```

Chỉ dùng `immutable` khi URL thay đổi mỗi lần nội dung thay đổi, ví dụ `app.a1b2c3.js`. Nếu URL luôn là `/assets/app.js` nhưng file thay đổi tại chỗ, cache một năm có thể khiến client giữ bản cũ.

`expires` và `add_header Cache-Control` cùng tác động tới header cache. Hãy kiểm tra response thực tế để tránh giá trị Cache-Control trùng hoặc mâu thuẫn. Cũng cần kiểm tra quy tắc kế thừa `add_header`: location con khai báo header riêng có thể làm mất các header cấp cha theo hành vi kế thừa của phiên bản Nginx đang dùng.

Cache không sửa được ánh xạ sai. Trước tiên phải bảo đảm URI trả đúng file, MIME type phù hợp và quyền truy cập đúng.

## 10. Các lỗi root/alias thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Request `/assets/app.js` tìm `/srv/www/assets/app.js` thay vì `/srv/cdn/app.js` | Dùng `root` trong khi muốn thay prefix | Dùng `alias` với prefix location phù hợp |
| Request `/images/a.png` tìm đường dẫn bị ghép sai | Prefix và alias path có slash không tương ứng | Tính phần URI còn lại và chuẩn hóa slash cuối |
| File tồn tại nhưng trả 404 | Location khác được chọn, path sai, file không tồn tại hoặc Nginx không đọc được | Log `$request_filename`, error log, quyền filesystem |
| Alias đúng ở một URI nhưng sai URI khác | Prefix location quá rộng hoặc regex location khác giành quyền | Rà soát thứ tự location, dùng `^~` khi cần |
| File .png từ thư mục alias bị tìm dưới root khác | Regex location xử lý extension được chọn trước | Dùng `^~` cho prefix hoặc sắp xếp regex phù hợp |
| URI thư mục trả 403/404 | Thiếu index, quyền thư mục hoặc autoindex tắt | Kiểm tra index, quyền và chính sách listing |
| SPA trả 404 khi refresh route | Không có fallback `index.html` | Dùng `try_files` với fallback URI nội bộ |
| SPA trả HTML cho API 404 | API rơi vào location fallback SPA | Tách location `/api/` khỏi location SPA |
| `try_files` kiểm tra sai file | Đường dẫn đang được đánh giá trong root/alias khác dự kiến | Xác minh location và `$request_filename` |
| Regex alias tạo path sai | Không dùng capture hoặc capture cho phép slash | Đặt capture rõ và giới hạn từng thành phần |
| File trả 403 Permission denied | Worker không có quyền traverse/read hoặc bị MAC policy chặn | Kiểm tra owner/group/mode/ACL/SELinux/AppArmor |
| File riêng tư bị truy cập trực tiếp | Alias công khai thư mục private | Tách thư mục public/private, dùng authorization và internal |
| Nội dung cũ vẫn xuất hiện | Cache TTL dài nhưng URL không version hóa | Dùng fingerprint hoặc giảm TTL/revalidate |
| `nginx -t` pass nhưng request sai file | Cú pháp hợp lệ nhưng logic ánh xạ/location sai | Gửi request thực tế và đối chiếu `$request_filename` |

## 11. Lab: so sánh root và alias trên cùng một Nginx

Lab tạo hai thư mục có cấu trúc khác nhau, rồi dùng hai URI prefix để phục vụ nội dung. Chỉ chạy trong môi trường thử nghiệm, dùng port riêng.

### 11.1. Tạo cấu trúc file

Trong Linux lab:

```bash
sudo mkdir -p /tmp/nginx-root-alias-lab/site/assets
sudo mkdir -p /tmp/nginx-root-alias-lab/cdn

printf 'served by root\n' | sudo tee /tmp/nginx-root-alias-lab/site/assets/root.txt
printf 'served by alias\n' | sudo tee /tmp/nginx-root-alias-lab/cdn/alias.txt
```

Cây thư mục:

```text
/tmp/nginx-root-alias-lab/
├── site/
│   └── assets/
│       └── root.txt
└── cdn/
    └── alias.txt
```

### 11.2. Cấu hình Nginx lab

Tạo file cấu hình độc lập `/tmp/nginx-root-alias-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-root-alias-lab.pid;
error_log /tmp/nginx-root-alias-lab-error.log info;

events {
    worker_connections 256;
}

http {
    log_format path_lab
        '$request status=$status uri="$uri" '
        'root="$document_root" file="$request_filename"';

    access_log /tmp/nginx-root-alias-lab-access.log path_lab;

    server {
        listen 127.0.0.1:18081;
        server_name localhost;

        root /tmp/nginx-root-alias-lab/site;

        location /assets/ {
            # root nối toàn bộ URI vào site.
        }

        location /cdn/ {
            alias /tmp/nginx-root-alias-lab/cdn/;
        }
    }
}
```

Đây là cấu hình cấp `main` riêng cho lab. Nếu Nginx hiện tại đã có `events` và `http`, không dán nguyên hai khối đó vào cấu hình đang chạy. PID, log và port phải riêng biệt.

Kiểm tra và khởi động:

```bash
sudo nginx -t -c /tmp/nginx-root-alias-lab.conf
sudo nginx -c /tmp/nginx-root-alias-lab.conf
```

### 11.3. Gửi request thử

Thử đường root:

```bash
curl -i http://127.0.0.1:18081/assets/root.txt
```

Kết quả mong đợi là nội dung `served by root`. Nginx ánh xạ:

```text
URI:  /assets/root.txt
root: /tmp/nginx-root-alias-lab/site
file: /tmp/nginx-root-alias-lab/site/assets/root.txt
```

Thử đường alias:

```bash
curl -i http://127.0.0.1:18081/cdn/alias.txt
```

Kết quả mong đợi là nội dung `served by alias`. Nginx ánh xạ:

```text
URI:   /cdn/alias.txt
alias: /tmp/nginx-root-alias-lab/cdn/
file:  /tmp/nginx-root-alias-lab/cdn/alias.txt
```

### 11.4. Quan sát đường dẫn trong access log

Đọc log:

```bash
tail -n 20 /tmp/nginx-root-alias-lab-access.log
tail -n 20 /tmp/nginx-root-alias-lab-error.log
```

Đối chiếu `$document_root` và `$request_filename`. Sau đó đổi thử `root` sang `/tmp/nginx-root-alias-lab/cdn` nhưng giữ URI `/cdn/alias.txt`; dự đoán Nginx sẽ tìm file dưới `cdn/cdn/alias.txt`. Khôi phục cấu hình sau khi quan sát.

### 11.5. Thử lỗi slash và location regex

Trong lab, thử hai thay đổi riêng:

1. Bỏ slash cuối của alias path, gửi lại request và đọc `$request_filename`.
2. Thêm regex location cho `.txt` với một `root` khác, gửi lại `/assets/root.txt`; quan sát regex có thể giành quyền xử lý prefix location.

Sau mỗi lần sửa, chạy `nginx -t` trước khi reload đúng instance lab. Khôi phục cấu hình ban đầu trước khi kết thúc.

### 11.6. Dừng instance lab

```bash
sudo nginx -s quit -c /tmp/nginx-root-alias-lab.conf
```

Không dùng `systemctl restart nginx` để dừng một instance lab có PID riêng.

## 12. Bài tập thực hành

### Bài tập A — Tính đường dẫn với root

Cấu hình:

```nginx
server {
    root /var/www/app;

    location /static/ {
        # Không khai báo root riêng.
    }
}
```

Client yêu cầu `/static/img/logo.svg`.

**Câu hỏi:** Nginx tìm file ở đâu?

**Đáp án:** `/var/www/app/static/img/logo.svg`, vì `root` nối toàn bộ URI vào document root kế thừa.

### Bài tập B — Tính đường dẫn với alias

Cấu hình:

```nginx
location /static/ {
    alias /opt/cdn/;
}
```

Client yêu cầu `/static/img/logo.svg`.

**Câu hỏi:** Nginx tìm file ở đâu?

**Đáp án:** `/opt/cdn/img/logo.svg`, vì prefix `/static/` được thay bằng `/opt/cdn/`.

### Bài tập C — Chọn directive cho thư mục ngoài web root

Website có document root `/srv/www/site`, còn file người dùng được lưu tại `/mnt/user-files/`. URL mong muốn là `/files/<id>.pdf`.

**Yêu cầu:** viết location phù hợp và nêu điều kiện bảo mật.

**Đáp án gợi ý:**

```nginx
location /files/ {
    alias /mnt/user-files/;
    autoindex off;
}
```

Cần xác thực quyền người dùng trước khi cấp URL hoặc dùng `internal`/`X-Accel-Redirect` nếu file riêng tư. Không để thư mục lưu file chứa dữ liệu khác được public.

### Bài tập D — Phát hiện regex location ghi đè alias

Cấu hình có:

```nginx
location /images/ {
    alias /srv/cdn/images/;
}

location ~* \.(png|jpg)$ {
    root /srv/www;
}
```

Client yêu cầu `/images/logo.png`.

**Câu hỏi:** Vì sao file có thể được tìm dưới `/srv/www/images/logo.png`? Sửa ra sao nếu muốn alias luôn xử lý prefix này?

**Đáp án:** Regex location khớp phần mở rộng và có thể được chọn sau prefix location dài nhất. Dùng `location ^~ /images/` nếu muốn ngăn regex location cạnh tranh xử lý URI thuộc prefix.

### Bài tập E — Regex alias với capture

URI có dạng `/avatars/42/profile.png`, file lưu ở `/srv/avatar-store/42/profile.png`.

**Yêu cầu:** viết regex location và alias dùng capture group.

**Đáp án:**

```nginx
location ~ ^/avatars/(?<user_id>[0-9]+)/(?<file_name>[^/]+\.(?:png|jpg))$ {
    alias /srv/avatar-store/$user_id/$file_name;
}
```

Cần giới hạn ID và tên file, không cho capture chứa dấu slash tùy ý.

### Bài tập F — SPA và API

Ứng dụng SPA có document root `/srv/www/app`. Route `/settings/profile` cần fallback về `index.html`, nhưng `/api/unknown` phải trả lỗi API thực.

**Đáp án gợi ý:**

```nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}

location / {
    root /srv/www/app;
    try_files $uri $uri/ /index.html;
}
```

API được tách khỏi fallback SPA để response API không bị thay bằng HTML.

### Bài tập G — Tìm nguyên nhân 404

Access log cho thấy:

```text
uri="/media/photo.jpg"
document_root="/srv/www"
request_filename="/srv/www/media/photo.jpg"
status=404
```

Nhưng file thật nằm tại `/mnt/media/photo.jpg`.

**Câu hỏi:** cần thay đổi gì?

**Đáp án:** Nếu muốn `/media/` ánh xạ trực tiếp tới `/mnt/media/`, dùng:

```nginx
location /media/ {
    alias /mnt/media/;
}
```

Sau đó xác minh location thực sự được chọn và kiểm tra lại `$request_filename`.

## 13. Checklist trước khi đưa nội dung tĩnh lên production

- [ ] Đã xác định URI public và đường dẫn filesystem mong muốn cho từng location.
- [ ] Dùng `root` khi cần nối toàn bộ URI vào document root.
- [ ] Dùng `alias` khi cần thay prefix location bằng thư mục/file vật lý khác.
- [ ] Đã tính URI đại diện và đối chiếu `$request_filename`.
- [ ] Prefix location và alias path có slash cuối tương ứng khi ánh xạ thư mục.
- [ ] Đã xử lý URI có/không có slash cuối theo canonical URL mong muốn.
- [ ] Đã rà soát thứ tự exact, prefix, `^~` và regex location.
- [ ] Regex alias tham chiếu capture group đúng và giới hạn từng path component.
- [ ] `try_files` fallback là file, directory, URI nội bộ hoặc status code đúng mục đích.
- [ ] Đã tách API khỏi fallback SPA và kiểm tra internal redirect/index.
- [ ] Directory listing (`autoindex`) chỉ bật khi có chủ đích.
- [ ] Thư mục public không chứa secret, source, backup hoặc file riêng tư.
- [ ] Quyền traverse/read của Nginx worker được thiết lập tối thiểu cần thiết.
- [ ] Symlink và upload filename được kiểm soát theo chính sách filesystem.
- [ ] File riêng tư có authorization ở ứng dụng; `internal` chỉ dùng trong luồng nội bộ đã kiểm soát.
- [ ] Cache TTL phù hợp với versioning/fingerprint của URL; `immutable` chỉ dùng cho nội dung bất biến theo URL.
- [ ] Log và error log đủ để chẩn đoán nhưng không tiết lộ dữ liệu nhạy cảm.
- [ ] Đã thử file tồn tại, file thiếu, thư mục, regex cạnh tranh và quyền bị từ chối.
- [ ] `nginx -t` thành công trước reload và đã kiểm tra request thực tế sau thay đổi.

---

### Ghi nhớ

`root` **nối toàn bộ URI** vào thư mục được khai báo. `alias` **thay phần URI khớp với location** bằng đường dẫn được khai báo rồi nối phần còn lại. Với `location /assets/`, `root /srv/www;` tìm `/srv/www/assets/file.css`, còn `alias /srv/cdn/;` tìm `/srv/cdn/file.css`.

Để ánh xạ đúng, hãy xét cùng lúc URI, location thực sự được chọn, dấu slash cuối, capture group, `try_files` và internal redirect. Dùng `$request_filename` để xác minh đường dẫn Nginx tính ra. Cuối cùng, nhớ rằng root/alias chỉ ánh xạ file: quyền đọc, authorization, symlink, directory listing và việc tách dữ liệu riêng tư khỏi web root vẫn phải được thiết kế riêng.
