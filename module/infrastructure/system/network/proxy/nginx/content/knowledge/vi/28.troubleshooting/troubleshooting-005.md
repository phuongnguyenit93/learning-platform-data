# Lỗi 404 do root, alias, try_files và đường dẫn chuyển tới upstream

## 1. Hiểu đúng nguồn gốc của HTTP 404

HTTP 404 Not Found cho biết tài nguyên được yêu cầu không được tìm thấy theo cách xử lý hiện tại. Khi Nginx làm web server hoặc reverse proxy, cùng một status 404 có thể phát sinh ở nhiều nơi:

- Nginx tìm file tĩnh theo root hoặc alias nhưng đường dẫn thực tế không tồn tại.
- try_files kiểm tra các candidate rồi chuyển tới URI fallback không có handler hoặc file tương ứng.
- index chuyển request thư mục sang index URI, nhưng file index bị thiếu hoặc location mới xử lý sai.
- proxy_pass chuyển request tới backend với path khác API mong đợi; backend trả 404.
- Backend có route đúng nhưng ứng dụng không tìm thấy bản ghi hoặc endpoint tương ứng.
- Một internal redirect hoặc rewrite đưa request sang location khác với dự kiến.

Không nên sửa mọi lỗi 404 bằng cách đổi root, thêm fallback /index.html hoặc sửa route backend ngay lập tức. Trước hết phải xác định 404 do Nginx phục vụ file cục bộ hay do upstream trả về. Sau đó mới lần theo phép ánh xạ URI thành đường dẫn filesystem hoặc URI gửi tới backend.

Bài thuộc chương **Khắc phục sự cố** của module NETWORK_PROXY_NGINX. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt 404 do Nginx đọc file và 404 do upstream trả về.
2. Tính đường dẫn filesystem mà root và alias tạo ra.
3. Đọc đúng thứ tự candidate và internal redirect của try_files.
4. Kiểm tra ảnh hưởng của index, trailing slash và location matching.
5. Xác định URI thực tế được gửi upstream qua proxy_pass.
6. Dùng access log, error log và các biến chẩn đoán để tìm nguyên nhân.
7. Tạo test tái hiện lỗi và xác nhận bản sửa không phá route khác.
8. Áp dụng quy trình khắc phục an toàn cho static content và reverse proxy.

## 2. Phân loại 404 trước khi thay đổi cấu hình

Một trang 404 giống nhau ở trình duyệt không đủ để xác định thành phần gây lỗi. Hãy kết hợp status, access log, error log và log của backend.

### 2.1. Dấu hiệu 404 từ filesystem phía Nginx

Nếu Nginx đang phục vụ file cục bộ, error log thường có thông báo tương tự:

```text
open() "/srv/www/site/assets/app.css" failed (2: No such file or directory)
```

Thông báo cho biết Nginx đã thử mở một đường dẫn trên filesystem nhưng không tìm thấy file. Đường dẫn trong log là bằng chứng quan trọng: so sánh nó với vị trí file thật trong image/container hoặc máy chủ.

Nếu log ghi:

```text
open() "/srv/www/site/assets/app.css" failed (13: Permission denied)
```

đây là lỗi quyền truy cập, thường dẫn tới 403 chứ không phải lỗi thiếu file. Đừng đổi root khi nguyên nhân thực tế là user worker không có quyền đọc file hoặc quyền traverse một thư mục cha.

### 2.2. Dấu hiệu 404 từ upstream

Nếu Nginx proxy request và backend trả 404, access log thường có:

- $status bằng 404: status cuối Nginx gửi cho client.
- $upstream_status có giá trị 404: upstream đã trả 404 cho lần giao tiếp tương ứng.
- $upstream_addr cho biết địa chỉ peer được gọi.
- Log backend ghi nhận request path/method tương ứng.

Ví dụ một dòng log có thể cho thấy:

```text
status=404 upstream_status=404 upstream_addr=10.0.2.15:8080
```

Trong trường hợp này, Nginx có thể đã chuyển request thành công; backend không tìm thấy route hoặc tài nguyên. Hãy kiểm tra URI backend thực nhận, base path của ứng dụng, rewrite và route table trước khi sửa root/alias.

### 2.3. Dấu hiệu 404 do fallback hoặc internal redirect

Nếu error log không có open() thất bại ở path ban đầu nhưng response vẫn 404, kiểm tra:

- try_files đã chọn candidate cuối nào.
- URI fallback có được xử lý bởi location khác không.
- index có tạo internal redirect tới URI index không.
- Rewrite hoặc error_page có chuyển request sang URI khác không.
- Fallback SPA có trỏ tới file index thực sự tồn tại không.
- Một location exact hoặc regex có bắt request trước fallback dự kiến không.

Một internal redirect có thể khiến URI hiện tại thay đổi trong khi request ban đầu vẫn là URI client gửi. So sánh $request_uri với $uri để thấy sự khác nhau này.

### 2.4. Bảng phân biệt nhanh

| Dấu hiệu | Khả năng cao | Bước kiểm tra |
|---|---|---|
| Error log có open() ... failed (2: No such file or directory) | File local không tồn tại tại path Nginx tính ra | Kiểm tra $request_filename, root, alias, volume |
| Error log có Permission denied | Quyền file/thư mục hoặc security policy | User worker, mode/owner, SELinux/AppArmor |
| $status=404, $upstream_status=404 | Backend trả 404 | URI/method/Host gửi upstream và backend log |
| $status=404, $upstream_status rỗng | Có thể Nginx xử lý local hoặc internal redirect | try_files, index, error_page, location |
| $status khác 404 nhưng trang hiển thị giống 404 | Frontend tự hiển thị nội dung lỗi | Kiểm tra status thật và body |
| 404 chỉ xuất hiện ở một hostname | Virtual host hoặc default server sai | Host header, SNI, server_name, listener |
| 404 chỉ xuất hiện với /path/ hoặc /path | Boundary slash, index hoặc proxy URI | So sánh hai request và URI upstream |

Không coi $upstream_status rỗng là bằng chứng tuyệt đối rằng upstream chưa được gọi: internal redirect, nhiều lần proxy hoặc cách ghi log có thể làm giá trị phức tạp hơn. Dùng nó cùng error log và backend log.

## 3. Tính đường dẫn file từ root

root đặt thư mục gốc dùng để tạo đường dẫn file. Nginx nối giá trị root với URI request, giữ phần URI sau khi chuẩn hóa theo quy tắc xử lý request.

Ví dụ:

```nginx
server {
    listen 80;
    server_name app.example.test;

    root /srv/www/site;

    location /assets/ {
        try_files $uri =404;
    }
}
```

Với request:

```text
GET /assets/app.css
```

đường dẫn file Nginx kiểm tra là:

```text
/srv/www/site/assets/app.css
```

Có thể biểu diễn:

```text
filesystem path = root + normalized URI
               = /srv/www/site + /assets/app.css
               = /srv/www/site/assets/app.css
```

### 3.1. Lỗi thường gặp: root đã chứa phần URI nhưng location cũng chứa phần đó

Giả sử file thật nằm ở:

```text
/srv/www/site/assets/app.css
```

Cấu hình sau dễ bị sai:

```nginx
location /assets/ {
    root /srv/www/site/assets;
}
```

Nginx vẫn nối toàn bộ URI /assets/app.css vào root, tạo ra:

```text
/srv/www/site/assets/assets/app.css
```

Phần assets bị lặp nên file không được tìm thấy. Có hai cách sửa tùy cấu trúc mong muốn:

**Cách 1: root ở thư mục cha của URI**

```nginx
server {
    root /srv/www/site;

    location /assets/ {
        try_files $uri =404;
    }
}
```

**Cách 2: dùng alias để thay prefix /assets/ bằng thư mục đích**

```nginx
location /assets/ {
    alias /srv/www/site/assets/;
}
```

Với request /assets/app.css, alias trên ánh xạ tới /srv/www/site/assets/app.css. Phân biệt rõ hai phép ánh xạ trước khi thay directive.

### 3.2. root có thể đặt ở server hoặc location

root có thể được khai báo ở http, server hoặc location. Nếu một location không khai báo root riêng, nó dùng giá trị được kế thừa từ context cha.

Khi debug, đừng chỉ tìm dòng root gần request nhất trong file. Cấu hình có thể được chia qua nhiều file include, và một location có thể override giá trị ở server context. Dùng nginx -T trong môi trường được bảo vệ để xem cấu hình thực sự đã nạp.

Các biến hữu ích:

- $document_root: giá trị root hoặc alias áp dụng cho request theo context hiện tại.
- $request_filename: đường dẫn filesystem được tạo từ URI và cấu hình root/alias hiện tại.
- $uri: URI hiện tại đã chuẩn hóa, có thể thay đổi sau rewrite/internal redirect.
- $request_uri: URI ban đầu từ client, bao gồm query string.

### 3.3. Kiểm tra file trong đúng môi trường chạy

Một file có thể tồn tại trên máy developer nhưng không có trong container production vì:

- Docker build không COPY thư mục assets vào image.
- Volume mount ghi đè thư mục đã có sẵn trong image bằng thư mục rỗng trên host.
- Pipeline deploy thiếu artifact static.
- Case của tên file khác nhau giữa Windows/macOS và Linux.
- Symlink trỏ tới vị trí không tồn tại trong container.
- Release directory mới không chứa asset tương ứng với HTML đang phục vụ.

Hãy kiểm tra filesystem bên trong đúng container/pod hoặc release đang chạy. Ví dụ:

```bash
docker exec nginx-edge ls -l /srv/www/site/assets/app.css
docker exec nginx-edge ls -ld /srv/www/site /srv/www/site/assets
```

Thay tên container và đường dẫn theo hệ thống. Nếu Nginx chạy trong Kubernetes, kiểm tra image, volumeMount, ConfigMap/PersistentVolume và pod cụ thể đang nhận request. Không chỉ kiểm tra thư mục trên node hoặc trong workspace build.

## 4. Phân biệt root và alias

Hai directive đều xác định nơi Nginx tìm file, nhưng cách ánh xạ URI khác nhau.

### 4.1. root nối toàn bộ URI

Cấu hình:

```nginx
location /images/ {
    root /data/www;
}
```

Request:

```text
/images/logo.png
```

Đường dẫn:

```text
/data/www/images/logo.png
```

Nginx giữ nguyên prefix /images/ trong phần URI nối vào root.

### 4.2. alias thay thế phần URI khớp location

Cấu hình:

```nginx
location /images/ {
    alias /data/www/image-store/;
}
```

Request:

```text
/images/logo.png
```

Đường dẫn:

```text
/data/www/image-store/logo.png
```

Phần URI khớp với prefix location /images/ được thay bằng đường dẫn alias. Phần còn lại logo.png được nối vào alias path.

| Request URI | Directive | Đường dẫn kết quả |
|---|---|---|
| /images/logo.png | root /data/www; | /data/www/images/logo.png |
| /images/logo.png | alias /data/www/image-store/; | /data/www/image-store/logo.png |
| /downloads/a.zip | root /srv/files; | /srv/files/downloads/a.zip |
| /downloads/a.zip | alias /mnt/archive/; trong location /downloads/ | /mnt/archive/a.zip |

### 4.3. Trailing slash phải nhất quán

Với prefix location và alias, cách viết dấu / ở cuối cần được kiểm tra cẩn thận:

```nginx
location /images/ {
    alias /data/www/image-store/;
}
```

Đây là dạng dễ đọc: location kết thúc bằng / và alias path cũng kết thúc bằng /. Request /images/logo.png được ánh xạ thành /data/www/image-store/logo.png.

Nếu location và alias path không thống nhất dấu slash, phép ghép phần còn lại có thể tạo đường dẫn sai. Khi gặp 404, viết ra phép thay thế prefix cụ thể thay vì thử thêm/bớt slash ngẫu nhiên.

Với prefix location kết thúc bằng slash và một số directive proxy/fastcgi/grpc, Nginx còn có xử lý đặc biệt cho request đúng bằng prefix nhưng thiếu slash cuối: có thể trả redirect 301 thêm slash. Kiểm tra riêng /images và /images/ thay vì chỉ test path con.

### 4.4. alias trong regex location

Khi dùng alias trong regex location, cấu hình phải dùng capture group để chỉ rõ phần URI cần nối vào đường dẫn filesystem:

```nginx
location ~ ^/user-files/(.+\.(?:png|jpg))$ {
    alias /data/user-files/$1;
}
```

Request /user-files/avatar.png ánh xạ tới /data/user-files/avatar.png. Capture group $1 là phần tên file được regex bắt.

Nếu regex không có capture phù hợp hoặc tham chiếu nhầm $1, đường dẫn có thể sai hoặc không hợp lệ. Với regex location, hãy kiểm tra cả pattern, capture và giá trị cuối cùng; tránh viết regex quá rộng cho các thư mục nhạy cảm.

### 4.5. Khi nào nên dùng root, khi nào nên dùng alias?

- Dùng root khi cấu trúc filesystem phản chiếu URI, ví dụ URI /assets/a.css tương ứng file root/assets/a.css.
- Dùng alias khi một prefix URI đại diện cho một thư mục filesystem khác, ví dụ /downloads/a.zip ánh xạ vào /mnt/archive/a.zip.
- Dùng exact location cho một file cố định nếu điều đó làm route rõ hơn.
- Không dùng alias để che một cấu trúc thư mục chưa rõ; hãy ghi rõ phép ánh xạ và kiểm tra quyền truy cập.
## 5. Đọc và sửa try_files

try_files kiểm tra lần lượt các candidate theo root hoặc alias áp dụng cho location. Candidate đầu tiên tồn tại sẽ được dùng để xử lý request. Nếu không candidate nào tồn tại, tham số cuối cùng được dùng làm URI internal redirect, named location hoặc mã status tùy cách viết.

### 5.1. Cách hoạt động cơ bản

Ví dụ:

```nginx
server {
    root /srv/www/site;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Với request /docs/guide.html, Nginx lần lượt kiểm tra:

1. File /srv/www/site/docs/guide.html.
2. Thư mục /srv/www/site/docs/guide.html/.
3. Nếu không có candidate phù hợp, trả status 404.

Trong ví dụ, =404 là kết quả cuối cùng khi không tìm thấy file hoặc thư mục. Nó không phải tên file và cũng không phải URI fallback.

### 5.2. Fallback SPA và lỗi che giấu 404 API

Ứng dụng single-page application thường cần trả index.html cho route frontend do client-side router quản lý:

```nginx
server {
    root /srv/www/site;

    location ^~ /api/ {
        proxy_pass http://api_backend;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Nếu request /dashboard không phải file hoặc thư mục, Nginx internal redirect sang /index.html. Trình duyệt nhận shell HTML, rồi JavaScript xử lý route /dashboard.

Một lỗi thường gặp là dùng fallback SPA cho cả API:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Nếu không có location API cụ thể, request /api/orders có thể rơi vào fallback và trả HTML index với status 200 thay vì 404 của API. Điều này làm frontend báo lỗi khó hiểu vì client mong JSON nhưng nhận HTML.

Hãy phân tách route:

- API có location riêng và proxy tới upstream.
- Static assets được phục vụ từ filesystem.
- Frontend route mới dùng fallback index.html.
- Admin/private path có ACL riêng, không được fallback vào nội dung công khai.

Dùng ^~ cho prefix API khi cần ngăn regex location chung bắt request API trước location proxy dự kiến.

### 5.3. Fallback tới named location

try_files có thể chuyển request sang named location:

```nginx
server {
    root /srv/www/site;

    location / {
        try_files $uri $uri/ @application;
    }

    location @application {
        proxy_pass http://app_backend;
    }
}
```

Nginx thử file và thư mục trước. Nếu không tồn tại, nó chuyển nội bộ tới @application để proxy request. Named location không phải URI public mà client có thể gọi trực tiếp.

Cách này hữu ích khi một server vừa phục vụ file tĩnh có sẵn vừa chuyển các route còn lại tới ứng dụng. Cần kiểm tra backend có nhận URI và method đúng như mong muốn; đừng giả định fallback named location tự loại bỏ prefix hoặc rewrite path.

### 5.4. try_files không kiểm tra upstream

try_files kiểm tra file hoặc thư mục cục bộ dựa trên root/alias. Nó không gửi request tới backend để hỏi route có tồn tại không.

Cấu hình sau không kiểm tra API upstream:

```nginx
location /api/ {
    try_files $uri =404;
    proxy_pass http://api_backend;
}
```

Ở đây try_files có thể kết thúc bằng 404 trước khi proxy_pass được thực hiện, vì Nginx đang tìm file cục bộ. Với route API, thông thường hãy proxy trực tiếp:

```nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}
```

Nếu cần fallback có điều kiện giữa static file và backend, thiết kế thứ tự xử lý rõ ràng và test từng nhánh. Không đặt try_files một cách máy móc trong mọi location.

### 5.5. Cách kiểm tra từng candidate

Để debug try_files:

1. Ghi URI client gửi và URI hiện tại.
2. Xác định root/alias có hiệu lực tại location đã chọn.
3. Viết ra từng candidate filesystem theo đúng thứ tự.
4. Kiểm tra file/thư mục đó trong container hoặc máy đang chạy.
5. Xác định tham số cuối là status, URI hay named location.
6. Nếu là URI fallback, kiểm tra location được chọn sau internal redirect.
7. Nếu là named location, kiểm tra handler trong named location.

Không đổi candidate cuối sang /index.html chỉ để làm hết 404. Làm vậy có thể che lỗi deploy thiếu asset hoặc làm API trả HTML sai contract.

## 6. Kiểm tra index và trailing slash

index xử lý request tới thư mục bằng cách tìm một trong các file index được cấu hình. Directive này thường được dùng cùng root để phục vụ trang chủ hoặc directory index.

### 6.1. index tạo internal redirect

Ví dụ:

```nginx
server {
    root /srv/www/site;
    index index.html index.htm;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Khi client request /docs/ và thư mục /srv/www/site/docs tồn tại, Nginx tìm index.html rồi index.htm trong thư mục đó. Nếu tìm thấy index.html, request được xử lý qua URI index tương ứng; location matching có thể được thực hiện lại cho URI index.

Nếu file index không tồn tại, Nginx không tự tạo trang. Tùy cấu hình và module khác, request có thể dẫn tới 403/404. Kiểm tra error log và sự tồn tại của file thay vì suy đoán từ việc thư mục có tồn tại.

### 6.2. Phân biệt /docs và /docs/

Đường dẫn có dấu slash cuối có thể ảnh hưởng xử lý thư mục:

| Request | Điều cần kiểm tra |
|---|---|
| /docs | Có redirect sang /docs/ hay không; URI có map tới file hay directory |
| /docs/ | index directive có tìm thấy index file hay không |
| /docs/index.html | File index có truy cập trực tiếp được không |
| /docs/missing.html | Nginx trả 404 theo expected hay fallback khác |

Nếu URI tương ứng với một thư mục nhưng không có slash cuối, Nginx thường chuyển hướng để thêm slash trước khi xử lý index. Kiểm tra status và Location header của redirect; không tự giả định 301 hay 302 khi chưa xem cấu hình/version.

### 6.3. Alias và index cần được xem cùng nhau

Nếu location dùng alias cho một thư mục, hãy xác minh file index nằm ở đường dẫn alias thực tế. Ví dụ:

```nginx
location /manual/ {
    alias /srv/docs/current/;
    index index.html;
}
```

Request /manual/ cần tìm file /srv/docs/current/index.html. Nếu file thực tế lại được deploy ở /srv/docs/current/manual/index.html, cấu hình thư mục không khớp.

Khi alias và index cùng xuất hiện, theo dõi cả URI ban đầu, alias path và URI index sau internal redirect. Một location mới có thể được chọn khi Nginx xử lý URI index; nếu location mới có root khác, đường dẫn kiểm tra có thể thay đổi.

### 6.4. Autoindex không phải giải pháp cho mọi 404

autoindex on tạo danh sách nội dung thư mục khi không tìm thấy file index trong trường hợp phù hợp. Nó không sửa một root/alias sai hoặc file bị thiếu. Không bật autoindex trên thư mục private chỉ để kiểm tra nhanh vì có thể làm lộ tên file và cấu trúc thư mục.

Trong production, chỉ bật autoindex khi danh sách thư mục là một chức năng được chủ động thiết kế và bảo vệ bằng ACL/auth phù hợp.

## 7. Đường dẫn URI gửi tới upstream qua proxy_pass

Khi Nginx làm reverse proxy, 404 có thể do backend nhận một URI khác với URI mà ứng dụng định nghĩa. Điểm quan trọng là proxy_pass có hoặc không có phần URI phía sau upstream.

### 7.1. proxy_pass không kèm URI

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

Với request:

```text
/api/orders/42?expand=items
```

Nginx chuyển URI request tới upstream theo quy tắc proxy_pass không kèm URI. Trong trường hợp thông thường không có rewrite làm thay đổi URI, backend nhận /api/orders/42?expand=items.

Nếu backend chỉ khai báo route /orders/42, nó có thể trả 404 vì vẫn nhận prefix /api. Kiểm tra log backend để xác nhận path thực nhận.

### 7.2. proxy_pass có URI để thay prefix

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

Với request /api/orders/42?expand=items, phần URI khớp location /api/ được thay bằng / ở proxy_pass. Backend thường nhận:

```text
/orders/42?expand=items
```

Đây là cách thường dùng khi public API có prefix /api nhưng ứng dụng backend được mount ở root.

Ví dụ thay prefix bằng một base path khác:

```nginx
location /api/ {
    proxy_pass http://api_backend/internal/;
}
```

Request /api/orders/42 được chuyển thành /internal/orders/42. Nếu backend không có route /internal/orders/42, nó sẽ trả 404 dù Nginx kết nối upstream thành công.

### 7.3. Bảng so sánh proxy_pass

Giả sử location là /api/ và client gọi /api/orders/42?expand=items:

| Cấu hình | URI backend thường nhận |
|---|---|
| proxy_pass http://api_backend; | /api/orders/42?expand=items |
| proxy_pass http://api_backend/; | /orders/42?expand=items |
| proxy_pass http://api_backend/internal/; | /internal/orders/42?expand=items |

Quy tắc này áp dụng cho trường hợp prefix location thông thường, không có rewrite làm thay đổi URI và không dùng biến trong proxy_pass. Nếu URI đã thay đổi qua rewrite hoặc proxy_pass được tạo động bằng biến, quy tắc xử lý khác; đọc tài liệu module proxy và xác minh request target backend nhận.

### 7.4. Slash boundary ở /api và /api/

Nếu cấu hình chỉ có:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

request /api/ khớp location, còn /api không khớp prefix /api/ theo cùng cách. Với prefix location kết thúc bằng slash và xử lý proxy, Nginx có thể tự trả 301 cho request đúng bằng prefix nhưng thiếu slash cuối.

Test cả hai URI:

```bash
curl -i http://127.0.0.1/api
curl -i http://127.0.0.1/api/
curl -i http://127.0.0.1/api/orders/42
```

Kiểm tra Location header, status và URI backend thực nhận. Nếu API contract cần /api và /api/ có hành vi khác nhau, khai báo location exact hoặc redirect có chủ đích thay vì dựa vào tình cờ.
## 8. Dùng log và biến Nginx để tìm đường dẫn sai

Khi status 404 không nói rõ nguyên nhân, thêm thông tin chẩn đoán vào access log trong môi trường thử nghiệm. Các biến sau giúp đối chiếu request với filesystem và upstream:

- $request_uri: URI gốc client gửi, gồm query string.
- $uri: URI hiện tại đã chuẩn hóa; có thể thay đổi qua rewrite/internal redirect.
- $document_root: giá trị root/alias hiệu lực.
- $request_filename: đường dẫn file Nginx tính cho request.
- $status: status cuối Nginx gửi client.
- $upstream_addr: địa chỉ backend được gọi.
- $upstream_status: status từ upstream.
- $upstream_response_time: thời gian phản hồi upstream.

### 8.1. Tạo access log phục vụ debug

Khai báo log_format trong context http:

```nginx
http {
    log_format path_debug
        '$time_iso8601 request_id=$request_id '
        'host=$host server=$server_name '
        'method=$request_method request_uri="$request_uri" uri="$uri" '
        'root="$document_root" filename="$request_filename" '
        'status=$status upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time" '
        'cache=$upstream_cache_status';

    access_log /var/log/nginx/path-debug.log path_debug;
}
```

Đảm bảo không khai báo log_format lồng bên trong server hoặc location. Trong các block server/location, có thể chọn access_log riêng nếu cần. Kiểm tra cấu hình bằng nginx -t trước khi reload.

Ví dụ dòng log:

```text
request_uri="/assets/missing.css" uri="/assets/missing.css"
root="/srv/www/site" filename="/srv/www/site/assets/missing.css"
status=404 upstream_addr="-" upstream_status="-"
```

Đây là dấu hiệu request được xử lý cục bộ và không có upstream status cho lần request đó.

Ví dụ khác:

```text
request_uri="/api/missing" uri="/api/missing"
status=404 upstream_addr="127.0.0.1:18082" upstream_status="404"
```

Đây là dấu hiệu backend đã trả 404. Hãy mở log backend và xác nhận URI nó nhận được.

### 8.2. Ghi nhận đường dẫn sau internal redirect

Nếu try_files chuyển /dashboard sang /index.html, $request_uri vẫn có thể giữ /dashboard trong khi $uri hiện tại đổi thành /index.html. Tùy thời điểm log và handler, các biến đường dẫn cho biết context đang xử lý request ở cuối quá trình.

Để hiểu toàn bộ luồng:

1. Ghi request URI ban đầu.
2. Xem location ban đầu được chọn theo URI đã chuẩn hóa.
3. Xem tham số cuối của try_files hoặc index tạo URI internal redirect nào.
4. Xác định location mới xử lý URI sau redirect.
5. Đối chiếu request filename và status cuối.

Không chỉ dựa vào $request_filename trong một access log để suy ra mọi candidate try_files đã thử; biến này phản ánh tên file hiện tại theo context cuối, không phải danh sách tất cả candidate.

### 8.3. Khi custom error page che mất nguồn 404

Cấu hình error_page có thể chuyển một status sang URI khác. Với proxy, proxy_intercept_errors on cho phép Nginx xử lý một số response lỗi từ upstream bằng error_page thay vì chuyển nguyên response body về client.

Ví dụ:

```nginx
location /api/ {
    proxy_intercept_errors on;
    error_page 404 /errors/not-found.json;
    proxy_pass http://api_backend;
}

location = /errors/not-found.json {
    root /srv/www/site;
    internal;
}
```

Trong trường hợp này, client có thể nhận body lỗi do Nginx phục vụ, dù upstream ban đầu trả 404. Khi điều tra, đối chiếu $upstream_status với $status và log backend. Nếu bỏ qua proxy_intercept_errors/error_page, có thể nhầm trang lỗi tùy biến là lỗi filesystem ban đầu.

Custom error page cần được kiểm tra có file thật và không tạo vòng internal redirect. Không dùng trang lỗi để biến lỗi backend thành status 200 trừ khi đó là contract được thiết kế rõ ràng.

## 9. Quy trình điều tra theo từng bước

Khi gặp một URL trả 404, thực hiện theo thứ tự sau để giảm thay đổi thử-sai.

### Bước 1: Ghi lại request chính xác

Ghi đủ:

- Scheme: HTTP hay HTTPS.
- Host header và SNI nếu là HTTPS.
- Method.
- Path và query string.
- HTTP version.
- Header ảnh hưởng route như Authorization, Origin hoặc Accept.
- Thời điểm và request ID nếu có.

Cùng path nhưng khác hostname có thể vào server block khác. Cùng hostname nhưng khác dấu slash có thể vào location hoặc upstream URI khác.

### Bước 2: Xác nhận virtual host

Dùng curl gửi Host header khi test HTTP:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1/assets/app.css
```

Với HTTPS, dùng hostname URL và --resolve để giữ SNI:

```bash
curl -i \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/assets/app.css
```

Kiểm tra server_name, listener và default_server. Nếu hostname lạ vào default server, kết quả có thể là 404 dù file tồn tại trong virtual host khác.

### Bước 3: Xác định location được chọn

Đọc cấu hình đã nạp bằng nginx -T trong môi trường được bảo vệ. Kiểm tra:

- Exact location có khớp không.
- Prefix dài nhất nào được chọn.
- Prefix có ^~ có ngăn regex không.
- Regex location nào được xét đầu tiên.
- Có rewrite hoặc internal redirect không.

Dùng route marker hoặc access log trong môi trường test nếu cần xác nhận location cụ thể.

### Bước 4: Nếu phục vụ file, tính đường dẫn filesystem

Viết ra phép ánh xạ:

```text
root /srv/www/site + URI /assets/app.css
= /srv/www/site/assets/app.css

alias /srv/www/image-store/ với location /images/
và URI /images/logo.png
= /srv/www/image-store/logo.png
```

Sau đó kiểm tra file trong đúng container/pod, phân biệt file không tồn tại với lỗi quyền đọc. Kiểm tra symlink, volume mount, case-sensitive filename và artifact release.

### Bước 5: Nếu có try_files hoặc index, theo dõi internal redirect

Liệt kê candidate theo thứ tự và xác nhận file tồn tại. Nếu candidate cuối là URI hoặc named location, mở handler tương ứng và kiểm tra location mới. Với SPA, bảo đảm API có location riêng để lỗi API không rơi vào index.html.

### Bước 6: Nếu proxy, xác minh URI backend nhận

So sánh proxy_pass có URI và không có URI. Kiểm tra backend access log, Host header và method. Nếu có thể, gọi backend trực tiếp từ cùng network với Nginx bằng đúng path để xem nó có trả 404 hay không.

### Bước 7: Kiểm tra rewrite và error handling

Tìm rewrite, try_files, index, error_page và proxy_intercept_errors. Một internal redirect hoặc custom error page có thể làm response cuối khác nơi phát sinh lỗi đầu tiên.

### Bước 8: Thay đổi nhỏ, test lại, so sánh

Sửa đúng một nguyên nhân, chạy nginx -t, reload theo quy trình, rồi gửi lại đúng request ban đầu. Chạy thêm regression test cho các route lân cận như /api, /api/, /assets, /assets/ và một hostname khác.

## 10. Lab: phân biệt 404 cục bộ và 404 từ upstream

Lab tạo một Nginx web server có static assets, alias directory, SPA fallback và API backend nhỏ. Hai loại 404 sẽ có log khác nhau.

### 10.1. Chuẩn bị thư mục

Tạo cấu trúc:

```text
/srv/www/site/
  index.html
  assets/
    app.css
/srv/docs/current/
  index.html
/srv/www/image-store/
  logo.txt
```

Nội dung file có thể đơn giản:

```text
/srv/www/site/index.html: frontend shell
/srv/www/site/assets/app.css: body { color: black; }
/srv/docs/current/index.html: documentation home
/srv/www/image-store/logo.txt: image-store fixture
```

Nếu dùng Docker, mount các thư mục trên vào container Nginx ở đúng đường dẫn. Tạo file trong container test hoặc trong thư mục host được mount; không chỉ tạo ở một nơi mà container không nhìn thấy.

### 10.2. Tạo backend giả lập

Ví dụ Node.js backend nghe loopback port 18082:

```javascript
const http = require("node:http");

http.createServer((req, res) => {
  console.log(req.method, req.url);

  if (req.url === "/orders/42") {
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end('{"id":42,"status":"ok"}');
  }

  res.writeHead(404, { "Content-Type": "application/json" });
  res.end(JSON.stringify({ error: "route_not_found", path: req.url }));
}).listen(18082, "127.0.0.1");
```

Backend trả 200 cho /orders/42 và 404 cho các path còn lại. Log terminal cho biết URI mà Nginx đã chuyển tiếp.

### 10.3. Cấu hình Nginx

```nginx
upstream app_backend {
    server 127.0.0.1:18082;
}

server {
    listen 127.0.0.1:18081;
    server_name app.example.test;

    root /srv/www/site;
    index index.html;

    location ^~ /api/ {
        proxy_pass http://app_backend/;
    }

    location /manual/ {
        alias /srv/docs/current/;
        index index.html;
    }

    location /images/ {
        alias /srv/www/image-store/;
    }

    location ^~ /assets/ {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Cấu hình proxy_pass có URI / ở cuối sẽ bỏ prefix /api/ khi chuyển tiếp tới backend. Vì vậy, /api/orders/42 trở thành /orders/42. Location API dùng ^~ để tránh regex location chung bắt request API. SPA fallback chỉ áp dụng cho route còn lại.

Trong lab này Nginx và Node backend chạy cùng network namespace trên một máy. Nếu chạy trong hai container, không dùng 127.0.0.1 để gọi container backend; thay bằng DNS service name và port của backend trong Docker network.

### 10.4. Kiểm tra các route thành công

Kiểm tra static asset:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/assets/app.css
```

Expected: HTTP 200 và nội dung CSS.

Kiểm tra alias:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/images/logo.txt
```

Expected: HTTP 200 và nội dung fixture từ /srv/www/image-store/logo.txt.

Kiểm tra index của alias directory:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/manual/
```

Expected: HTTP 200 và nội dung documentation home.

Kiểm tra SPA fallback:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/dashboard
```

Expected: HTTP 200 và frontend shell từ index.html.

Kiểm tra API:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/api/orders/42
```

Expected: HTTP 200 và JSON từ backend. Terminal backend ghi GET /orders/42.

### 10.5. Tạo hai loại 404 để so sánh

404 cục bộ: request một file không tồn tại:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/assets/missing.css
```

Expected: HTTP 404, access log có status 404 và upstream_status rỗng hoặc dấu gạch ngang. Với try_files, Nginx kiểm tra candidate theo chế độ test file nên không nhất thiết ghi open() failed cho mỗi candidate thiếu; dùng request_filename và cấu hình root để xác định path. Nếu static handler trực tiếp cố mở file thiếu, error log có thể ghi open() failed.

404 upstream: request một API route backend không có:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/api/missing
```

Expected: HTTP 404 với JSON route_not_found. Backend ghi GET /missing; access log Nginx có upstream_status 404 và upstream_addr tương ứng.

So sánh hai kết quả để xác nhận status giống nhau nhưng nguồn phát sinh khác nhau.

### 10.6. Kiểm tra path boundary và dọn lab

Gửi thêm:

```bash
curl -i http://127.0.0.1:18081/api
curl -i http://127.0.0.1:18081/api/
curl -i http://127.0.0.1:18081/manual
curl -i http://127.0.0.1:18081/manual/
```

Ghi nhận redirect, status và path backend nhận. Sau lab, dừng backend thử nghiệm, gỡ server block và file fixture do bạn tạo, chạy nginx -t rồi reload cấu hình hợp lệ. Không xóa hoặc thay đổi file thuộc môi trường dùng chung hay production.
## 11. Những nguyên nhân dễ bị bỏ sót

### 11.1. Hostname và default server

File có thể tồn tại và đường dẫn root đúng nhưng request vẫn 404 vì client đi vào server block khác. Kiểm tra Host header, SNI, listener và server_name. Khi có nhiều file cấu hình include, đừng dựa vào tên file hoặc thứ tự tên file để đoán server block cuối cùng; hãy xem nginx -T và test bằng hostname thực tế.

### 11.2. Case-sensitive filename

Linux phân biệt chữ hoa/chữ thường trong tên file. File App.css không giống app.css. Developer dùng filesystem không phân biệt case có thể không thấy lỗi cho tới khi deploy lên Linux. Kiểm tra chính xác tên file trong image/release và giữ quy ước chữ thường cho asset URL nếu phù hợp.

### 11.3. Quyền truy cập và symlink

Lỗi quyền thường xuất hiện dưới dạng 403 với Permission denied. Kiểm tra user worker, quyền execute/traverse trên mọi thư mục cha, ACL, SELinux/AppArmor và đích symlink. Không giải quyết bằng chmod 777; cấp quyền đọc/traverse tối thiểu cho worker và giữ private key/secret ngoài thư mục public.

Một symlink có thể trỏ tới đường dẫn tồn tại trên host nhưng không tồn tại trong container. Kiểm tra đích symlink từ bên trong đúng container/pod.

### 11.4. Volume mount và release không đồng bộ

Nếu HTML tham chiếu /assets/app.abc123.css nhưng release mới chỉ có app.def456.css, Nginx trả 404 cho asset cũ. Điều này thường xuất hiện khi deploy frontend và static files không nguyên tử hoặc cache HTML lâu hơn asset retention.

Giữ asset có version/hash trong thời gian HTML cũ còn được phục vụ. Triển khai asset trước HTML tham chiếu asset mới; khi rollback, bảo đảm asset của release trước vẫn còn.

### 11.5. 404 được cache

Nếu proxy cache lưu response 404, backend có thể đã được sửa nhưng client vẫn nhận 404 từ cache cho tới khi entry hết hạn hoặc được purge theo cơ chế triển khai.

Kiểm tra:

- $upstream_cache_status có phải HIT không.
- Cache key có bao gồm host và URI/query cần thiết không.
- Có proxy_cache_valid 404 hoặc Cache-Control/Expires từ backend làm response 404 được cache không.
- Cache zone có dùng chung giữa virtual host nhưng key không phân biệt tenant/host không.
- Có lớp CDN hoặc cache khác phía trước Nginx không.

Ví dụ cấu hình có thể chủ động cache 404:

```nginx
http {
    proxy_cache_path /var/cache/nginx/api
        keys_zone=api_cache:10m
        max_size=100m;

    server {
        location /api/ {
            proxy_cache api_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 30s;
            proxy_pass http://api_backend;
        }
    }
}
```

Ví dụ này cần được đặt đúng cấu trúc context: proxy_cache_path trong http, còn proxy_cache và proxy_cache_valid trong location/server. Nếu response 404 được cache 30 giây, sửa backend ngay sau đó chưa chắc làm request kế tiếp đi tới upstream. Dùng log cache status để xác nhận. Chỉ bypass/purge cache theo quy trình được kiểm soát; không xóa toàn bộ cache production như một bước debug tùy tiện.

### 11.6. Rewrite và error_page

Một rewrite có thể thay đổi URI trước proxy hoặc internal redirect. Một error_page có thể đổi nơi tạo body lỗi. Khi client nhận 404, tìm tất cả rewrite, try_files, index và error_page có thể tác động route đó.

Nếu bật proxy_intercept_errors, đối chiếu status upstream với status cuối. Nếu dùng error_page cho nhiều status, kiểm tra URI error handler có tồn tại và không rơi vào một location tạo vòng lặp.

### 11.7. Host header tới upstream

Một số backend định tuyến theo Host header. Nginx mặc định có thể gửi Host theo upstream host; cấu hình proxy_set_header Host $host; thay đổi giá trị này thành hostname client yêu cầu.

Nếu backend chỉ phục vụ api.internal nhưng Nginx gửi app.example.test, backend có thể trả 404 dù path đúng. Kiểm tra Host backend thực nhận trong log; cấu hình Host theo contract ứng dụng và test cả hostname public lẫn hostname upstream.
## 12. Bài tập tự kiểm tra

1. **root:** Request /assets/app.css với root /srv/www/site được ánh xạ tới file nào?  
   **Đáp án:** /srv/www/site/assets/app.css.

2. **alias:** Với location /images/ và alias /data/image-store/, request /images/logo.png trỏ tới đâu?  
   **Đáp án:** /data/image-store/logo.png; alias thay phần prefix location đã khớp.

3. **try_files:** Trong try_files $uri $uri/ =404;, tham số cuối có ý nghĩa gì?  
   **Đáp án:** Nếu không candidate nào tồn tại, Nginx trả 404.

4. **SPA fallback:** Vì sao không nên dùng /index.html làm fallback chung cho API?  
   **Đáp án:** API route thiếu có thể trả HTML frontend với status 200, che mất 404 JSON mà client mong đợi.

5. **proxy_pass:** Với location /api/ và proxy_pass http://backend/;, request /api/orders/42 thường tới backend dưới path nào?  
   **Đáp án:** /orders/42; phần prefix /api/ được thay bằng URI / trong proxy_pass.

6. **Upstream 404:** Những dấu hiệu nào giúp nhận ra backend trả 404?  
   **Đáp án:** $upstream_status có 404, $upstream_addr có peer và backend log ghi request tương ứng.

7. **Local 404:** Error log có open() failed (2: No such file or directory) cho biết điều gì?  
   **Đáp án:** Nginx đã tính một filesystem path nhưng không tìm thấy file ở đó.

8. **Index:** Vì sao thư mục tồn tại vẫn có thể không phục vụ được trang mặc định?  
   **Đáp án:** Không có file index được cấu hình, file sai path/quyền hoặc internal redirect tới location khác.

9. **Cache:** Backend đã sửa route nhưng Nginx vẫn trả 404. Cần kiểm tra biến nào?  
   **Đáp án:** $upstream_cache_status, cùng cache key, TTL và cache layer phía trước.

10. **Host:** Vì sao file tồn tại nhưng request vẫn 404?  
    **Đáp án:** Request có thể vào virtual host/default server khác với server block chứa file.

## 13. Checklist và tài liệu tham khảo

Trước khi kết luận và sửa lỗi 404, hãy kiểm tra:

- [ ] Đã ghi chính xác scheme, Host/SNI, method, path, query và HTTP version.
- [ ] Đã xác định request vào đúng virtual host và listener.
- [ ] Đã phân biệt status cuối với upstream status.
- [ ] Đã xem error log để tìm open() failed, No such file hoặc Permission denied.
- [ ] Đã tính đường dẫn từ root hoặc alias thay vì đoán.
- [ ] Đã kiểm tra root/alias kế thừa và override qua các file include.
- [ ] Đã kiểm tra file bên trong đúng container/pod/release đang phục vụ request.
- [ ] Đã xác minh case-sensitive filename, symlink, volume mount và quyền thư mục cha.
- [ ] Đã liệt kê candidate try_files theo đúng thứ tự.
- [ ] Đã kiểm tra URI internal redirect và location được chọn sau redirect.
- [ ] Đã kiểm tra index file và trailing slash của thư mục.
- [ ] API có location riêng, không rơi vào SPA fallback.
- [ ] Đã xác định URI backend nhận sau proxy_pass/rewrite.
- [ ] Đã kiểm tra Host header và method backend thực nhận.
- [ ] Đã kiểm tra proxy_intercept_errors và error_page nếu có.
- [ ] Đã kiểm tra cache status, cache key và negative-cache TTL nếu response có thể được cache.
- [ ] Đã chạy lại request gốc và regression test cho path lân cận sau khi sửa.
- [ ] Đã chạy nginx -t trước reload và theo dõi log sau thay đổi.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): root, alias, try_files, index, error_page và các biến request filename.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy_intercept_errors, proxy_set_header và proxy cache.
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): chọn virtual host và xử lý request.
- [Nginx — Configuring logging](https://nginx.org/en/docs/http/ngx_http_log_module.html): access log, log_format và biến ghi log.
- [Nginx — Serving static content](https://nginx.org/en/docs/beginners_guide.html#static): cấu hình root và phục vụ file tĩnh.

**Ghi nhớ:** Khi gặp 404, trước tiên xác định response đến từ filesystem Nginx, internal redirect, upstream hay cache. Với file local, tính đúng đường dẫn từ root/alias và theo dõi try_files/index. Với reverse proxy, xác minh URI và Host backend thực nhận sau proxy_pass. Dùng access log, error log và backend log để chứng minh nguyên nhân trước khi thay đổi cấu hình.
