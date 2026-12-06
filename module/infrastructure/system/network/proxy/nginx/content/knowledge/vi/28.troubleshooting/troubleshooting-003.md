# Trả sai virtual host hoặc location do thứ tự và điều kiện khớp

## 1. Mục tiêu và phạm vi

Một request tới Nginx có thể được chuyển vào sai website, sai thư mục tĩnh hoặc sai backend dù cấu hình vẫn vượt qua kiểm tra cú pháp. Nguyên nhân thường nằm ở hai giai đoạn lựa chọn độc lập: Nginx chọn **server block** theo địa chỉ/port và hostname; sau đó chọn **location** theo URI đã chuẩn hóa. Thứ tự khai báo, modifier của location, wildcard/regex và internal redirect đều có thể làm kết quả khác với suy nghĩ ban đầu.

Trong module **NETWORK_PROXY_NGINX**, bài này tập trung vào cách chẩn đoán khi Nginx trả sai virtual host hoặc location do thứ tự và điều kiện khớp. Người học sẽ hiểu cách Nginx chọn server theo listen, server_name, SNI và Host; hiểu độ ưu tiên của location exact, prefix, ^~, regex phân biệt hoa/thường và regex không phân biệt hoa/thường; nhận biết tác động của URI normalization, rewrite và internal redirect; sau đó kiểm chứng bằng curl, nginx -T, access log và một ma trận test.

Sau bài học, người học có thể:

- Xác định request đang đi vào server block nào.
- Giải thích vì sao một server_name hoặc location cụ thể được chọn.
- Phân biệt default server với server_name dấu gạch dưới.
- Dự đoán thứ tự khớp exact, prefix và regex.
- Phát hiện lỗi do regex quá rộng, prefix thiếu dấu slash, query string hoặc URI rewrite.
- Dùng log và request thử để xác minh giả thuyết trước khi sửa cấu hình.

## 2. Luồng chọn virtual host

Nginx xử lý request theo hai bước chính:

1. Chọn server block phù hợp với địa chỉ đích và port mà connection đang sử dụng, sau đó xét hostname.
2. Trong server block đã chọn, tìm location phù hợp với URI của request.

~~~mermaid
flowchart TD
    A["Client kết nối IP:port"] --> B["Chọn nhóm listen phù hợp"]
    B --> C{"TLS có SNI?"}
    C -->|Có| D["Dùng SNI trong TLS handshake"]
    C -->|Không| E["Dùng default server cho TLS"]
    D --> F["Nhận HTTP request và Host / :authority"]
    E --> F
    F --> G{"Hostname khớp server_name?"}
    G -->|Có| H["Chọn server block khớp"]
    G -->|Không| I["Dùng default server của IP:port"]
    H --> J["Chuẩn hóa URI"]
    I --> J
    J --> K["Tìm location"]
    K --> L["Xử lý static, proxy hoặc internal redirect"]
~~~

Sơ đồ thể hiện luồng khái quát. Với HTTPS, việc chọn cấu hình TLS/certificate trong handshake và việc chọn server xử lý HTTP request có thể diễn ra ở hai thời điểm; nếu SNI và Host khác nhau, cần kiểm tra cả hai.

## 3. Nginx chọn server block như thế nào?

### 3.1. Địa chỉ và port trong listen

Nginx trước hết xét địa chỉ IP và port nhận connection. Những server block có listen phù hợp thuộc cùng nhóm virtual server để Nginx xét hostname.

Ví dụ:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
}

server {
    listen 80;
    server_name api.example.test;
}

server {
    listen 8080;
    server_name admin.example.test;
}
~~~

Request tới port 80 không thể được chọn vào server chỉ lắng nghe port 8080. Nếu request tới đúng port nhưng hostname không khớp server nào, Nginx dùng default server của địa chỉ/port đó.

0.0.0.0:80, một địa chỉ IP cụ thể trên port 80 và [::]:80 có thể tạo ra các nhóm listener khác nhau tùy cấu hình. Khi điều tra, luôn ghi lại IP đích, port và giao thức của request; không chỉ nhìn mỗi server_name.

### 3.2. Độ ưu tiên của server_name

Trong cùng nhóm listener, Nginx xét tên server theo thứ tự ưu tiên:

1. Tên chính xác, ví dụ www.example.test.
2. Wildcard bắt đầu bằng dấu sao, chọn wildcard cụ thể/dài nhất, ví dụ *.example.test.
3. Wildcard kết thúc bằng dấu sao, chọn wildcard cụ thể/dài nhất, ví dụ mail.*.
4. Regular expression theo thứ tự khai báo; regex đầu tiên khớp được chọn.

Ví dụ:

~~~nginx
server {
    listen 80;
    server_name www.example.test;
    # exact name
}

server {
    listen 80;
    server_name *.example.test;
    # wildcard
}

server {
    listen 80;
    server_name ~^shop[0-9]+\.example\.test$;
    # regex
}
~~~

Tên chính xác có ưu tiên cao hơn wildcard và regex. Với nhiều regex server_name, thứ tự trong cấu hình hiệu lực có ý nghĩa; regex rộng đặt trước có thể chiếm hostname mà regex phía sau mong muốn xử lý.

### 3.3. Default server và server_name dấu gạch dưới

default_server là thuộc tính của listen, không phải một giá trị đặc biệt của server_name.

~~~nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    return 444;
}
~~~

Block này nhận request không khớp hostname nào khác trên các listener tương ứng. server_name _ chỉ là một tên placeholder thông thường; tự nó không làm block trở thành catch-all. Nếu không khai báo default_server, server block đầu tiên cho địa chỉ/port đó sẽ là default server.

Default server được xác định riêng cho từng địa chỉ/port. Cần cấu hình và kiểm tra riêng cho HTTP/HTTPS, IPv4/IPv6 nếu các listener đó được dùng.

### 3.4. SNI và HTTP Host

Với HTTPS:

- **SNI (Server Name Indication)** được client gửi trong TLS handshake để Nginx chọn cấu hình TLS/certificate phù hợp trước khi HTTP request được gửi.
- **Host** trong HTTP/1.1 hoặc :authority trong HTTP/2 được dùng khi xử lý HTTP request để chọn virtual host tương ứng.

Nếu client gửi SNI www.example.test nhưng Host lại là api.example.test, certificate có thể thuộc website thứ nhất trong khi HTTP request được xử lý theo hostname thứ hai. Đây là lý do phải kiểm tra cả certificate mà client nhận và nội dung response.

Kiểm tra certificate theo SNI:

~~~bash
openssl s_client -connect 203.0.113.10:443 \
  -servername www.example.test -showcerts
~~~

Địa chỉ 203.0.113.10 là ví dụ; thay bằng IP của môi trường. Dùng -servername để chỉ rõ hostname SNI. Khi cần kiểm tra HTTP routing qua TLS, dùng curl --resolve như mục sau để URL hostname, SNI và Host được đặt nhất quán.

### 3.5. Các nguyên nhân chọn sai virtual host

- Request đi vào IP hoặc port khác với listener dự kiến.
- Hostname không khớp chính xác, wildcard hoặc regex.
- Có một default_server khác đang nhận request.
- Không khai báo default_server, khiến server block đầu tiên trở thành default ngoài ý muốn.
- Cấu hình IPv4 và IPv6 không giống nhau.
- SNI và HTTP Host khác nhau.
- Có server block trùng server_name trên cùng listener; Nginx có thể cảnh báo tên bị xung đột và bỏ qua một khai báo.
- Một file include chứa virtual host khác được nạp trước hoặc sau ngoài dự kiến.

## 4. Thuật toán chọn location

Nginx chọn location dựa trên URI đã chuẩn hóa. Query string không tham gia vào việc so khớp location.

### 4.1. Thứ tự xử lý

Với các location cùng thuộc một server block, có thể nhớ quy tắc:

1. Tìm exact location location = /path; nếu khớp, chọn ngay.
2. Tìm prefix location dài nhất.
3. Nếu prefix dài nhất có modifier ^~, chọn prefix đó và bỏ qua việc tìm regex.
4. Nếu không có ^~, kiểm tra regex location theo thứ tự xuất hiện trong cấu hình; regex đầu tiên khớp sẽ được chọn.
5. Nếu không regex nào khớp, dùng prefix location dài nhất đã ghi nhận.

### 4.2. Bảng modifier

| Cú pháp | Kiểu khớp | Hành vi |
| --- | --- | --- |
| location = /healthz | Exact | Chỉ khớp URI chính xác /healthz, chọn ngay |
| location /images/ | Prefix | Khớp URI bắt đầu bằng /images/; prefix dài nhất được ghi nhận |
| location ^~ /assets/ | Prefix ưu tiên | Nếu đây là prefix dài nhất, không xét regex location |
| location ~ \.php$ | Regex phân biệt hoa/thường | Regex đầu tiên khớp được chọn nếu không bị ^~ chặn |
| location ~* \.(jpg|png)$ | Regex không phân biệt hoa/thường | Regex đầu tiên khớp được chọn nếu không bị ^~ chặn |
| location / | Prefix | Thường là fallback cho URI còn lại |

Không có quy tắc “regex dài nhất thắng”. Trong nhóm regex location, thứ tự khai báo quyết định regex nào được chọn đầu tiên.

### 4.3. Ví dụ exact location

~~~nginx
location = /healthz {
    access_log off;
    return 204;
}

location / {
    proxy_pass http://app_backend;
}
~~~

/healthz đi vào exact location và trả 204. /healthz?verbose=1 cũng khớp vì query string không tham gia so khớp; /healthz/ là URI khác và đi theo location prefix /.

### 4.4. Prefix dài nhất

~~~nginx
location / {
    return 200 "root\n";
}

location /images/ {
    return 200 "images\n";
}

location /images/private/ {
    return 403;
}
~~~

/images/logo.png khớp /images/; /images/private/key.png khớp prefix dài hơn /images/private/. Thứ tự khai báo prefix thông thường không làm prefix ngắn hơn thắng prefix dài hơn.

### 4.5. ^~ ngăn regex location

~~~nginx
location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(css|js|png)$ {
    return 403;
}
~~~

Request /assets/site.css có prefix dài nhất là /assets/ với ^~, nên regex chặn file CSS không được xét. Nếu bỏ ^~, regex ~* có thể được chọn thay cho prefix /assets/.

### 4.6. Regex location và thứ tự khai báo

~~~nginx
location ~* \.(jpg|png|gif)$ {
    expires 30d;
}

location ~* ^/private/ {
    deny all;
}
~~~

Request /private/photo.jpg khớp regex đầu tiên về đuôi ảnh, nên có thể không đi vào regex /private/ phía sau. Nếu mục tiêu là chặn toàn bộ /private/, hãy đặt regex chặn trước regex ảnh hoặc dùng một prefix ^~ /private/ phù hợp.

## 5. Những bẫy thường gặp trong điều kiện khớp

### 5.1. Prefix /api khớp cả /apix

location /api là prefix và cũng khớp /apix, /api-old hoặc /api/users. Nếu chỉ muốn namespace API có dấu slash, dùng:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

Exact /api xử lý đường dẫn gốc của namespace; prefix /api/ chỉ nhận các đường dẫn con. Nếu ứng dụng yêu cầu giữ nguyên /api/ ở backend, cấu hình proxy_pass không kèm URI suffix như ví dụ trên.

### 5.2. Regex quá rộng

Regex:

~~~nginx
location ~* \.(jpg|png|css|js)$ {
    root /srv/static;
}
~~~

có thể bắt cả /api/users/avatar.jpg, dù request đó đáng ra phải đến API. Nếu API namespace phải được ưu tiên, có thể dùng location ^~ /api/ hoặc thiết kế regex cụ thể hơn theo cấu trúc route.

### 5.3. Regex phân biệt hoa/thường

location ~ \.png$ không khớp /image.PNG; location ~* \.png$ không phân biệt hoa/thường. Chọn modifier theo chính sách URL của ứng dụng. Không thêm ~* chỉ để “cho chắc” nếu hệ thống phân biệt hoa/thường ở route.

### 5.4. Query string không tham gia so khớp

Các request sau có cùng path để chọn location:

- /products?id=10
- /products?id=20

Nginx chọn location theo URI path /products; query string vẫn có thể được chuyển tới ứng dụng hoặc dùng trong các directive/biến khác. Không viết regex location để tìm ?id=... trong URI.

### 5.5. Dấu slash cuối

location /docs/ không tương đương location /docs. Request /docs có thể đi vào location khác. Nếu muốn chuẩn hóa URL, tạo exact location cho /docs và redirect tới /docs/, hoặc xử lý route trong ứng dụng.

Với prefix location kết thúc bằng slash và dùng proxy_pass, Nginx có một hành vi đặc biệt: khi client yêu cầu đúng path prefix nhưng thiếu slash cuối (ví dụ /docs trong khi location là /docs/), Nginx thường tự trả redirect 301 sang URI có slash cuối. Hành vi này áp dụng cho một số directive upstream như proxy_pass; exact location có thể được dùng để định nghĩa hành vi riêng. Hãy quy định rõ slash policy và kiểm tra bằng request thực tế.

### 5.6. server_name dấu gạch dưới không sửa được default server

Nếu block có server_name _ nhưng không có listen ... default_server, block đó không tự động nhận mọi hostname lạ. Kiểm tra default_server trên listener và server block đầu tiên nếu chưa khai báo.

## 6. URI được chuẩn hóa trước khi chọn location

Nginx không so khớp location trên chuỗi request thô theo cách đơn giản. URI được chuẩn hóa trước khi location search:

- Giải mã các chuỗi %XX.
- Xử lý thành phần . và .. trong path.
- Gộp nhiều dấu slash liên tiếp thành một slash nếu merge_slashes đang bật (mặc định bật).

Ví dụ, /a/../images/logo.png có thể được chuẩn hóa thành /images/logo.png trước khi so khớp. Vì vậy log request_uri và uri có thể khác nhau.

Các biến thường dùng:

| Biến | Nội dung |
| --- | --- |
| $request_uri | URI gốc từ request, bao gồm query string; không thay đổi trong quá trình xử lý |
| $uri | URI hiện tại đã chuẩn hóa, có thể thay đổi khi rewrite/internal redirect |
| $args | Query string hiện tại |
| $host | Host lấy từ request line/Host header hoặc tên server phù hợp làm fallback |
| $server_name | Tên server của server block đang xử lý request |
| $request_filename | Đường dẫn file được tạo từ root/alias và URI hiện tại |

Khi debug, ghi cả $request_uri và $uri. Chỉ ghi $uri có thể che mất path ban đầu; chỉ ghi $request_uri lại không cho thấy URI đã bị rewrite.

## 7. Internal redirect có thể kích hoạt location search lần nữa

Một request có thể đi qua nhiều location trong cùng vòng đời. Khi Nginx thực hiện internal redirect, nó có thể tìm location mới dựa trên URI mới.

### 7.1. rewrite ... last

last kết thúc xử lý rewrite hiện tại và bắt đầu location search mới:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    proxy_pass http://new_backend;
}
~~~

Request /old/item được đổi thành /new/item, sau đó Nginx tìm location cho URI mới và có thể chọn /new/.

### 7.2. rewrite ... break

break dừng xử lý rewrite directives trong location hiện tại và tiếp tục xử lý trong location đó; nó không khởi động location search mới như last.

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://legacy_backend;
}
~~~

Đây là một mẫu cần kiểm tra kỹ vì URI thay đổi nhưng context location vẫn là /legacy/. Nếu mục tiêu là chuyển sang một location khác, dùng last hoặc thiết kế route rõ ràng hơn.

### 7.3. try_files, index và error_page

- try_files có thể chuyển sang URI cuối cùng bằng internal redirect nếu không tìm thấy file phù hợp.
- index có thể tạo internal redirect tới URI index, ví dụ /docs/ chuyển tới /docs/index.html.
- error_page có thể chuyển xử lý tới URI hoặc named location.
- X-Accel-Redirect từ upstream có thể yêu cầu Nginx chuyển tới URI nội bộ khác.

Khi request vào location đúng nhưng response có vẻ do location khác tạo ra, kiểm tra các directive này và theo dõi $uri sau redirect.

### 7.4. Named location

Named location như @fallback không được chọn bằng URI prefix/regex từ client. Nó được dùng trong một số luồng internal redirect:

~~~nginx
location / {
    try_files $uri @app_fallback;
}

location @app_fallback {
    proxy_pass http://app_backend;
}
~~~

Không gửi request trực tiếp tới @app_fallback; đây là nhãn nội bộ trong cấu hình.

## 8. root, alias và đường dẫn file

Một số trường hợp người vận hành nghĩ location bị chọn sai nhưng thực tế location đúng, còn phép ánh xạ file sai.

### 8.1. root nối thêm URI

~~~nginx
location /images/ {
    root /srv/www;
}
~~~

Request /images/logo.png được ánh xạ tới /srv/www/images/logo.png.

### 8.2. alias thay thế prefix location

~~~nginx
location /images/ {
    alias /srv/media/;
}
~~~

Request /images/logo.png được ánh xạ tới /srv/media/logo.png. Với alias, phần URI khớp location được thay bằng đường dẫn alias. Cần căn chỉnh dấu slash cuối của location và alias để tránh tạo đường dẫn sai.

### 8.3. Dùng request_filename để kiểm tra

Có thể thêm $request_filename vào access log để biết Nginx đang kiểm tra file ở đâu. Nếu location đúng nhưng file trả 404, kiểm tra:

- root hay alias đang có hiệu lực.
- URI đã qua internal redirect hay chưa.
- File có tồn tại và quyền đọc có phù hợp không.
- Symlink có được phép theo disable_symlinks không.
- Container bind mount có đúng thư mục trên host không.

## 9. proxy_pass và URI được gửi tới backend

Chọn đúng location chưa đủ; URI chuyển tới upstream còn phụ thuộc proxy_pass.

### 9.1. proxy_pass không có URI suffix

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
}
~~~

Với request /api/users?id=7, backend thường nhận path /api/users?id=7 theo URI request được xử lý.

### 9.2. proxy_pass có URI suffix

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Ở đây URI prefix khớp location /api/ được thay bằng /. Request /api/users?id=7 được chuyển tới backend dưới dạng /users?id=7.

| Cấu hình | Request từ client | URI tới backend |
| --- | --- | --- |
| proxy_pass http://api_backend; | /api/users?id=7 | /api/users?id=7 |
| proxy_pass http://api_backend/; | /api/users?id=7 | /users?id=7 |

Nếu backend trả 404 vì route không tồn tại, kiểm tra path thực tế nhận được ở backend trước khi thay đổi location. Đừng thêm/bớt slash theo cảm tính.

## 10. Cấu hình mẫu có thứ tự rõ ràng

Ví dụ dưới đây có default server, virtual host ứng dụng, health endpoint, namespace API, assets và fallback cho SPA:

~~~nginx
http {
    upstream app_backend {
        server 127.0.0.1:3000;
        keepalive 16;
    }

    log_format routing escape=json
        '{'
          '"time":"$time_iso8601",'
          '"host":"$host",'
          '"server_name":"$server_name",'
          '"request":"$request",'
          '"request_uri":"$request_uri",'
          '"uri":"$uri",'
          '"request_filename":"$request_filename",'
          '"status":$status,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status"'
        '}';

    server {
        listen 80 default_server;
        listen [::]:80 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 80;
        listen [::]:80;
        server_name example.test www.example.test;

        root /srv/www/example/public;
        index index.html;
        access_log /var/log/nginx/routing.log routing;

        location = /healthz {
            access_log off;
            return 204;
        }

        location = /api {
            return 308 /api/;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend;
        }

        location ^~ /assets/ {
            try_files $uri =404;
            expires 7d;
        }

        location / {
            try_files $uri $uri/ /index.html;
        }
    }
}
~~~

Đây là mẫu rút gọn cho HTTP trong lab. Trong production, bổ sung TLS, upstream address phù hợp, timeout, forwarded headers và access policy theo kiến trúc thực tế. Đường dẫn root và log phải tồn tại, đúng permission.

Với thứ tự này:

- Host không khớp website nào đi vào default server và bị đóng kết nối.
- example.test và www.example.test đi vào virtual host ứng dụng.
- /healthz đi vào exact location.
- /api được redirect sang /api/; /api/... được proxy mà vẫn giữ prefix API.
- /assets/... được xử lý như static file và không bị regex location khác can thiệp.
- Các URI còn lại được thử tìm file/thư mục; nếu không có thì fallback tới /index.html.

## 11. Tái hiện request để kiểm tra virtual host

### 11.1. Gửi Host header trên HTTP

Để gửi request tới một IP nhưng kiểm tra hostname cụ thể:

~~~bash
curl -i -H 'Host: example.test' http://127.0.0.1/
curl -i -H 'Host: unknown.test' http://127.0.0.1/
~~~

Request đầu kiểm tra virtual host example.test; request sau kiểm tra default server. Dùng IP/port đúng với listener của Nginx.

### 11.2. Dùng --resolve cho HTTPS

~~~bash
curl -i --resolve example.test:443:203.0.113.10 \
  https://example.test/healthz
~~~

--resolve ánh xạ hostname:port tới IP được chỉ định trong lần gọi curl. URL vẫn dùng example.test, nên curl gửi SNI và Host phù hợp với hostname đó. Thay IP ví dụ bằng địa chỉ môi trường.

### 11.3. Thử SNI và Host khác nhau

Để điều tra mismatch, có thể dùng openssl s_client chỉ định SNI rồi gửi HTTP Host khác qua cùng kết nối TLS trong môi trường test:

~~~bash
openssl s_client -connect 203.0.113.10:443 \
  -servername www.example.test -quiet
~~~

Sau khi handshake hoàn tất, nhập request HTTP có Host: api.example.test và kết thúc header bằng một dòng trống. Cách này giúp quan sát riêng certificate được chọn theo SNI và virtual host xử lý HTTP theo Host. Không dùng request giả lập để gửi dữ liệu nhạy cảm.

## 12. Kiểm tra cấu hình hiệu lực

### 12.1. Dùng nginx -T

nginx -T kiểm tra cấu hình và in toàn bộ cấu hình sau khi mở rộng các file include:

~~~bash
sudo nginx -T
~~~

Tập trung kiểm tra:

- Các listen thuộc đúng IP/port.
- Server block nào có default_server.
- server_name có bị trùng hoặc bị khai báo ở file khác không.
- Include order và các file thực sự được nạp.
- Các location exact/prefix/regex và thứ tự regex.
- rewrite, try_files, index, error_page và proxy_pass.

Output có thể chứa hostname nội bộ, đường dẫn và giá trị nhạy cảm. Không đưa nguyên output vào ticket/chat công khai nếu chưa lọc.

### 12.2. Phân biệt nginx -t và nginx -T

| Lệnh | Dùng để làm gì | Không chứng minh điều gì |
| --- | --- | --- |
| nginx -t | Kiểm tra cú pháp và khả năng mở các file cấu hình | Không chứng minh request sẽ chọn đúng server/location |
| nginx -T | Kiểm tra và in cấu hình hiệu lực sau include | Không mô phỏng request hoặc chứng minh backend hoạt động |
| nginx -V | Xem version và build options | Không cho biết cấu hình runtime đã được reload hay chưa |

Sau khi sửa file, chạy nginx -t trước khi reload. nginx -T rất hữu ích để đọc cấu hình hiệu lực, nhưng vẫn cần request thử với Host/URI thật để xác nhận routing.

### 12.3. Kiểm tra cảnh báo duplicate server name

Sau khi validate, đọc stderr/error log để tìm cảnh báo dạng conflicting server name ... ignored. Cảnh báo này cho biết có tên server xung đột trong cùng listener; một khai báo có thể bị bỏ qua. Tìm tất cả file include liên quan, loại bỏ khai báo trùng hoặc gộp server block theo thiết kế.

## 13. Access log phục vụ chẩn đoán routing

Một log format riêng trong môi trường staging giúp so sánh request ban đầu, URI hiện tại và server/location outcome:

~~~nginx
log_format routing_debug escape=json
    '{'
      '"time":"$time_iso8601",'
      '"remote_addr":"$remote_addr",'
      '"host":"$host",'
      '"server_name":"$server_name",'
      '"request":"$request",'
      '"request_uri":"$request_uri",'
      '"uri":"$uri",'
      '"args":"$args",'
      '"request_filename":"$request_filename",'
      '"status":$status,'
      '"request_time":$request_time,'
      '"upstream_addr":"$upstream_addr",'
      '"upstream_status":"$upstream_status"'
    '}';

access_log /var/log/nginx/routing-debug.log routing_debug;
~~~

Đặt log_format trong context http; access_log có thể đặt ở http, server hoặc location. Ví dụ ghi log ở server context để quan sát các location trong virtual host, trừ location có access_log riêng hoặc tắt access log.

$server_name cho biết tên server block đang xử lý; $host phản ánh hostname của request hoặc fallback. $request_uri giữ path gốc cùng query string, còn $uri có thể đổi sau internal redirect. $request_filename giúp phát hiện ánh xạ root/alias sai. Các biến upstream cho biết request có đi tới backend hay không.

Không log query string, Authorization header, cookie hoặc body nếu không có nhu cầu và chính sách bảo vệ dữ liệu. Với hệ thống nhiều traffic, chỉ bật log debug chi tiết trong thời gian ngắn và giới hạn dung lượng.

## 14. Debug rewrite và location

### 14.1. Bật rewrite log có kiểm soát

rewrite_log on ghi các thao tác rewrite ở mức notice:

~~~nginx
server {
    rewrite_log on;
    error_log /var/log/nginx/rewrite.log notice;
}
~~~

Dùng trong staging hoặc một khoảng thời gian điều tra có giới hạn. Sau khi tái hiện lỗi, tắt hoặc hạ log để tránh tăng dung lượng và lộ thông tin request.

### 14.2. Debug log

Nginx cần được build với --with-debug để sử dụng debug log đầy đủ. Kiểm tra build options:

~~~bash
nginx -V 2>&1
~~~

Nếu binary hỗ trợ, có thể cấu hình error_log ... debug; và giới hạn client bằng debug_connection trong context events, ví dụ:

~~~nginx
events {
    debug_connection 127.0.0.1;
}
~~~

Debug log có dung lượng lớn và có thể ghi chi tiết hoạt động request; không bật rộng trên production hoặc giữ lâu hơn cần thiết.

## 15. Quy trình chẩn đoán từng bước

Khi request trả sai website, sai file hoặc sai backend, thực hiện theo thứ tự:

1. **Ghi lại request chính xác:** protocol, IP đích, port, SNI, Host, method, path và query string.
2. **Xác nhận listener:** tìm server block có listen phù hợp; kiểm tra IPv4/IPv6 và default server.
3. **Xác nhận virtual host:** so sánh hostname với exact/wildcard/regex server_name; kiểm tra SNI nếu là HTTPS.
4. **Đọc cấu hình hiệu lực:** dùng nginx -T để xác nhận file include và thứ tự khai báo.
5. **Tính location được chọn:** exact trước; tìm prefix dài nhất; xét ^~; sau đó kiểm tra regex theo thứ tự.
6. **Kiểm tra URI hiện tại:** so sánh $request_uri và $uri; tìm rewrite, try_files, index, error_page hoặc X-Accel-Redirect.
7. **Kiểm tra ánh xạ file/proxy:** xác minh $request_filename, root/alias và URI thực tế gửi tới upstream.
8. **Sửa một nguyên nhân mỗi lần:** giữ diff nhỏ và không thay nhiều location cùng lúc.
9. **Validate và reload:** chỉ reload sau khi nginx -t thành công.
10. **Tái hiện lại cùng request:** xác minh status, body, server_name, upstream và log.

Không bắt đầu bằng cách đổi thứ tự file ngẫu nhiên. Hãy xác định server/location nào được chọn bằng bằng chứng trước khi chỉnh cấu hình.

## 16. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Hostname lạ hiển thị website mặc định | Default server không được cấu hình như dự kiến | listen ... default_server, server block đầu tiên |
| Domain đúng nhưng vào sai website | Listener/hostname mismatch hoặc duplicate server_name | IP/port, $host, $server_name, cảnh báo error log |
| HTTPS trả certificate sai | SNI sai hoặc listener 443 chọn default TLS server | openssl s_client -servername, cert/SAN |
| /api/users trả file tĩnh | Prefix API không thắng hoặc regex/static rule bắt trước | Prefix dài nhất, ^~, regex order |
| /apix bị chuyển vào API | Dùng location /api quá rộng | Đổi thành /api/ và xử lý exact /api |
| /assets/app.css trả 403 | Regex CSS rộng được xét trước prefix thông thường | Dùng ^~ /assets/ hoặc sửa regex |
| /image.PNG trả 404 | Regex ~ phân biệt hoa/thường | Xác định có cần ~* không |
| /docs và /docs/ có kết quả khác nhau | Slash policy chưa được định nghĩa | Exact location và redirect rõ ràng |
| Query string thay đổi nhưng location không đổi | Query string không tham gia location matching | Kiểm tra $args, không sửa regex location |
| Location đúng nhưng backend trả 404 | proxy_pass có/không có URI suffix làm thay đổi path | Log URI tại backend và so sánh proxy_pass |
| File tồn tại nhưng Nginx trả 404 | root/alias mapping sai hoặc URI đã redirect | $request_filename, permission, try_files |
| nginx -t pass nhưng routing sai | Cú pháp đúng không đồng nghĩa logic khớp đúng | Request matrix và access log |
| Chỉnh file nhưng hành vi không đổi | Nginx chưa reload hoặc file không được include | nginx -T, process/master và reload |

## 17. Lab: tái hiện lỗi thứ tự location

### 17.1. Chuẩn bị hai route

Trong server block lab, thêm cấu hình:

~~~nginx
location /api/ {
    return 200 "api-prefix\n";
}

location ~* \.(css|js|png)$ {
    return 403;
}

location / {
    return 200 "fallback\n";
}
~~~

Kiểm tra:

~~~bash
nginx -t
nginx -s reload
curl -i -H 'Host: lab.example.test' http://127.0.0.1/api/users
curl -i -H 'Host: lab.example.test' http://127.0.0.1/api/logo.png
~~~

/api/users vào prefix API. /api/logo.png có prefix /api/, nhưng prefix không có ^~; Nginx tiếp tục xét regex và regex đuôi .png có thể được chọn, trả 403.

### 17.2. Sửa bằng ^~

Thay:

~~~nginx
location /api/ {
    return 200 "api-prefix\n";
}
~~~

bằng:

~~~nginx
location ^~ /api/ {
    return 200 "api-prefix\n";
}
~~~

Sau khi nginx -t và reload, gọi lại /api/logo.png. Prefix /api/ có ^~, nên regex .png bị bỏ qua và response là api-prefix.

### 17.3. Tái hiện lỗi prefix thiếu dấu slash

Thử:

~~~nginx
location /api {
    return 200 "api\n";
}

location / {
    return 200 "fallback\n";
}
~~~

Gửi request:

~~~bash
curl -i -H 'Host: lab.example.test' http://127.0.0.1/apix
curl -i -H 'Host: lab.example.test' http://127.0.0.1/api-old
~~~

Cả hai request đều bắt đầu bằng /api, nên bị prefix này nhận. Sửa thành exact /api cộng prefix /api/ như mục 5.1 để chỉ nhận đúng namespace.

### 17.4. Tái hiện default server

Tạo hai server block trên cùng port:

~~~nginx
server {
    listen 8081 default_server;
    server_name _;
    return 200 "default\n";
}

server {
    listen 8081;
    server_name lab.example.test;
    return 200 "lab-vhost\n";
}
~~~

Kiểm tra:

~~~bash
curl -i -H 'Host: lab.example.test' http://127.0.0.1:8081/
curl -i -H 'Host: other.example.test' http://127.0.0.1:8081/
~~~

Request đầu trả lab-vhost; request sau trả default. Thử bỏ default_server và đặt block khác lên trước để quan sát server block đầu tiên trở thành default.

### 17.5. Khôi phục cấu hình lab

Sau khi hoàn tất, đưa server block về cấu hình ban đầu hoặc xóa các rule thử nghiệm. Chạy nginx -t, reload và gửi smoke test cho route bình thường. Không thực hiện thử nghiệm trên listener production.

## 18. Bài tập tình huống và lời giải

### Bài 1 — Host lạ hiển thị website chính

**Tình huống:** Nginx có hai server block cho site-a.example.test và site-b.example.test. Request có Host unknown.example.test lại trả nội dung site A.

**Đáp án:** kiểm tra default server. Nếu không khai báo default_server, server block đầu tiên của listener có thể nhận hostname không khớp. Tạo default server riêng và kiểm tra cả IPv4/IPv6.

### Bài 2 — /api/avatar.png trả 403

**Tình huống:** Có location /api/ proxy API và regex location ~* \.(png|jpg)$ deny file ảnh.

**Đáp án:** prefix /api/ được ghi nhận nhưng regex vẫn được xét vì prefix không có ^~. Nếu toàn bộ API namespace phải ưu tiên, dùng location ^~ /api/ hoặc thu hẹp regex.

### Bài 3 — /api-old bị gửi tới backend API

**Tình huống:** Cấu hình dùng location /api.

**Đáp án:** prefix này khớp mọi URI bắt đầu bằng /api. Dùng location = /api cho đường dẫn gốc và location /api/ cho route con.

### Bài 4 — /file.PNG không khớp rule ảnh

**Đáp án:** regex ~ phân biệt hoa/thường. Nếu URL cần không phân biệt hoa/thường, dùng ~*; nếu không, giữ phân biệt và sửa link/client theo quy ước.

### Bài 5 — /api/users?id=1 và /api/users?id=2 đi cùng location

**Đáp án:** đây là hành vi đúng. Query string không tham gia chọn location; cả hai có path /api/users. Dùng $args hoặc logic ứng dụng nếu cần phân biệt tham số.

### Bài 6 — /old/item chuyển sang backend khác

**Đáp án:** tìm rewrite last, try_files, error_page hoặc internal redirect. last thực hiện location search mới với URI đã rewrite; kiểm tra $uri trong log.

### Bài 7 — Certificate đúng nhưng nội dung website sai

**Đáp án:** kiểm tra SNI và Host. Certificate được chọn trong TLS handshake, còn HTTP routing dùng Host/:authority. Dùng curl --resolve để test nhất quán.

### Bài 8 — Static file trả 404 dù file tồn tại

**Đáp án:** ghi $request_filename, xem root/alias, slash cuối, URI normalization và internal redirect. Kiểm tra permission và bind mount nếu Nginx chạy trong container.

### Bài 9 — nginx -t thành công nhưng request vẫn vào regex sai

**Đáp án:** nginx -t kiểm tra cú pháp, không mô phỏng location selection. Dùng nginx -T, tính lại prefix dài nhất, ^~ và thứ tự regex, sau đó gửi request test.

### Bài 10 — Một vhost hoạt động trên IPv4 nhưng sai trên IPv6

**Đáp án:** kiểm tra các listen cho 0.0.0.0, IP cụ thể và [::]. Default server và server_name phải được cấu hình nhất quán trên từng nhóm listener được sử dụng.

## 19. Checklist trước khi kết luận và sửa lỗi

- [ ] Ghi lại IP đích, port, HTTP/HTTPS, SNI, Host và URI đầy đủ.
- [ ] Xác nhận request đi vào đúng nhóm listen.
- [ ] Xác định default server cho từng địa chỉ/port.
- [ ] Kiểm tra exact, wildcard và regex server_name.
- [ ] Kiểm tra cảnh báo duplicate server name.
- [ ] Đọc cấu hình hiệu lực bằng nginx -T.
- [ ] Áp dụng đúng thứ tự exact, longest prefix, ^~, regex first-match.
- [ ] Kiểm tra regex có quá rộng hoặc sai hoa/thường không.
- [ ] Kiểm tra prefix /api so với /api/ và slash cuối.
- [ ] Phân biệt $request_uri, $uri, $args và $request_filename.
- [ ] Kiểm tra rewrite, try_files, index, error_page và named location.
- [ ] Xác minh root, alias và URI được gửi tới upstream.
- [ ] Ghi log đủ để xác định $host, $server_name, $uri và upstream.
- [ ] Sửa một nguyên nhân mỗi lần và lưu diff.
- [ ] Chạy nginx -t trước reload.
- [ ] Tái hiện lại cùng request sau reload và xác nhận kết quả.

## 20. Kết luận

Nginx chọn virtual host dựa trên listener và hostname; với HTTPS, SNI tham gia chọn cấu hình TLS trước khi HTTP Host được xử lý. Sau khi chọn server block, Nginx chọn location theo exact match, prefix dài nhất, modifier ^~ và thứ tự regex. Regex đầu tiên khớp được chọn, không phải regex dài nhất. Query string không tham gia location matching, còn rewrite và internal redirect có thể làm Nginx tìm location lần nữa.

Khi request đi sai website hoặc backend, hãy tái hiện chính xác IP/port/SNI/Host/path, đọc cấu hình hiệu lực, xác định server block, tính location theo thuật toán và đối chiếu $request_uri, $uri, $request_filename cùng upstream log. Chỉ thay đổi cấu hình sau khi có bằng chứng, kiểm tra bằng nginx -t, reload có kiểm soát và chạy lại cùng request để xác nhận.

## 21. Tài liệu tham khảo

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): lựa chọn server block theo địa chỉ, port và hostname.
- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html): exact, wildcard, regex và thứ tự ưu tiên server_name.
- [Nginx — Location directive](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): thuật toán lựa chọn location.
- [Nginx — Rewrite module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): rewrite, last, break và rewrite log.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass và cách thay URI.
- [Nginx — Core module](https://nginx.org/en/docs/http/ngx_http_core_module.html): URI normalization, root, alias, try_files, index và biến request.
- [Nginx — Debugging log](https://nginx.org/en/docs/debugging_log.html): debug build và debug connection.
