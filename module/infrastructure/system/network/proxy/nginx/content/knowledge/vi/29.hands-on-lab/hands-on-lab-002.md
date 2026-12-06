# Tạo nhiều virtual host và xác minh server mặc định

## 1. Mục tiêu của bài thực hành

Trong chương **Bài thực hành** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Một máy Nginx có thể phục vụ nhiều website hoặc API trên cùng địa chỉ IP và cổng. Mỗi website được cấu hình trong một khối `server`. Nginx chọn khối phù hợp dựa trên listener đang nhận kết nối và tên host của request.

Bài thực hành này tạo ba virtual host:

- `alpha.lab.test`: website tĩnh thứ nhất.
- `beta.lab.test`: website tĩnh thứ hai.
- Default virtual host: nơi nhận request có Host không khớp với các tên đã khai báo.

Bạn sẽ kiểm tra Host hợp lệ, Host lạ, request truy cập bằng địa chỉ IP và request không có Host. Lab chạy trên loopback, dùng `curl --resolve` để mô phỏng DNS mà không phải sửa DNS hoặc file hosts của máy.

Sau bài này, bạn có thể:

1. Giải thích cách Nginx chọn virtual server theo địa chỉ, cổng và Host.
2. Tạo nhiều `server` block dùng chung một listener.
3. Khai báo nhiều tên miền trong `server_name`.
4. Chỉ định default server bằng tham số `default_server` của `listen`.
5. Phân biệt `default_server` với tên giả `_`.
6. Kiểm tra thứ tự ưu tiên exact, wildcard và regex trong `server_name`.
7. Dùng `curl --resolve` và Host header để xác minh routing.
8. Đọc access log để biết request được phục vụ bởi virtual host nào.
9. Phân biệt Host của HTTP với SNI trong TLS.
10. Thiết kế default vhost an toàn để xử lý Host không được nhận diện.

## 2. Virtual host hoạt động như thế nào?

### 2.1. Nhiều tên miền có thể dùng chung một IP và port

DNS có thể ánh xạ nhiều hostname tới cùng một địa chỉ IP:

```text
alpha.lab.test  ----+
                    |
beta.lab.test   ----+----> 192.0.2.50:80 (Nginx)
                    |
api.lab.test    ----+
```

TCP connection ban đầu cho biết địa chỉ đích và port. Với HTTP/1.1, header `Host` cho Nginx biết tên website client muốn truy cập. Với HTTP/2, thông tin authority được truyền bằng pseudo-header `:authority`.

Hai request có thể tới cùng IP và port nhưng được định tuyến tới hai server block khác nhau:

```http
GET / HTTP/1.1
Host: alpha.lab.test
```

```http
GET / HTTP/1.1
Host: beta.lab.test
```

Nginx có thể phục vụ hai request từ hai thư mục root khác nhau dù cùng IP và port.

### 2.2. server block và listen socket

Mỗi virtual host được khai báo bằng một khối `server` trong context `http`:

```nginx
http {
    server {
        listen 80;
        server_name alpha.lab.test;
        root /var/www/alpha;
    }

    server {
        listen 80;
        server_name beta.lab.test;
        root /var/www/beta;
    }
}
```

Cả hai server cùng lắng nghe port 80. Nginx phân biệt chúng theo tên host của request.

`listen` xác định địa chỉ và port mà server block tham gia. Các server block có cùng địa chỉ và port thường chia sẻ một listener; Nginx chọn virtual server bên trong nhóm đó.

### 2.3. Trình tự chọn virtual server

Có thể hiểu quy trình theo các bước:

1. Client kết nối tới địa chỉ IP và port của Nginx.
2. Nginx xác định nhóm server block gắn với listener tương ứng.
3. Nếu dùng TLS, Nginx có thể dùng SNI trong TLS ClientHello để chọn cấu hình TLS và certificate trước khi có HTTP request.
4. Khi đọc HTTP request, Nginx so khớp Host hoặc authority với các tên trong `server_name`.
5. Nếu có tên khớp, Nginx xử lý request bằng server block tương ứng.
6. Nếu không có tên khớp, Nginx dùng default server của listener đó.

Default server là phương án dự phòng của một listener. Nó không phải website được chọn bằng cách so khớp một hostname đặc biệt.

### 2.4. default_server là thuộc tính của listen

Ví dụ:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name alpha.lab.test;
    root /var/www/alpha;
}
```

Tham số `default_server` đánh dấu server block mặc định cho địa chỉ và port đó. Request có Host không khớp sẽ vào server này.

Nếu không khai báo `default_server`, server block đầu tiên được Nginx đọc cho listener đó sẽ trở thành default. Dựa vào thứ tự file include để quyết định default có thể gây lỗi khi cấu hình mở rộng; nên khai báo tường minh.

Default server được xác định riêng theo từng địa chỉ và port. Listener IPv4 port 80 và listener IPv6 port 80 có thể cần default server tương ứng:

```nginx
listen 80 default_server;
listen [::]:80 default_server;
```

Nếu cấu hình IPv4 và IPv6 ở các server block khác nhau, phải kiểm tra default của từng listener. Lab trong bài chỉ dùng IPv4 loopback để dễ tái hiện.

### 2.5. server_name _ không phải wildcard

Tên `_` thường được dùng như một tên giả dễ nhận biết trong default server:

```nginx
server {
    listen 80 default_server;
    server_name _;
}
```

`_` không có nghĩa "khớp mọi hostname". Việc server block trở thành default đến từ `default_server` trên `listen`. Có thể đặt một tên khác trong default block mà nó vẫn là default server.

Không dùng `server_name *;` để tạo catch-all. Muốn xử lý hostname không khớp, hãy cấu hình default server cho listener.

## 3. Quy tắc so khớp server_name

Khi một listener có nhiều server block, Nginx tìm tên host theo thứ tự ưu tiên. Những quy tắc này hữu ích khi một domain có nhiều subdomain.

### 3.1. Tên chính xác

Tên chính xác có độ ưu tiên cao nhất:

```nginx
server {
    listen 80;
    server_name app.example.test;
}
```

Request có Host `app.example.test` sẽ khớp tên này. Có thể khai báo nhiều tên trong một server:

```nginx
server {
    listen 80;
    server_name example.test www.example.test shop.example.test;
}
```

Các tên cách nhau bằng khoảng trắng.

### 3.2. Wildcard bắt đầu bằng dấu sao

Wildcard dạng `*.example.test` khớp các subdomain phù hợp:

```nginx
server {
    listen 80;
    server_name *.example.test;
}
```

Wildcard dài nhất được ưu tiên trong nhóm wildcard bắt đầu bằng `*.`. Tên chính xác vẫn có độ ưu tiên cao hơn wildcard. Ví dụ, nếu có cả `api.example.test` và `*.example.test`, request tới `api.example.test` chọn server có tên chính xác.

### 3.3. Wildcard kết thúc bằng dấu sao

Nginx cũng hỗ trợ wildcard ở cuối tên, ví dụ:

```nginx
server {
    listen 80;
    server_name mail.*;
}
```

Trong nhóm wildcard kết thúc bằng `.*`, tên có phần cố định dài nhất được ưu tiên.

### 3.4. Regular expression

Tên server có thể dùng regular expression, bắt đầu bằng `~`:

```nginx
server {
    listen 80;
    server_name ~^user[0-9]+\.lab\.test$;
}
```

Có thể dùng `~*` nếu muốn so khớp không phân biệt chữ hoa/thường. Nginx xét regex theo thứ tự xuất hiện trong cấu hình và dùng regex đầu tiên khớp. Regex có thể tốn chi phí kiểm tra và làm cấu hình khó đọc; ưu tiên exact hoặc wildcard nếu đáp ứng được nhu cầu.

### 3.5. Thứ tự ưu tiên tổng quát

| Ưu tiên | Loại tên | Ví dụ |
| --- | --- | --- |
| 1 | Exact name | `api.example.test` |
| 2 | Wildcard dài nhất bắt đầu bằng `*.` | `*.service.example.test` |
| 3 | Wildcard dài nhất kết thúc bằng `.*` | `mail.*` |
| 4 | Regex đầu tiên khớp | `~^user[0-9]+\.lab\.test$` |
| Cuối cùng | Default server của listener | Không có tên nào khớp |

Không phải cứ khai báo hostname trong `server_name` là Nginx sẽ chọn server đó trước mọi tên khác. Cần xem loại pattern và thứ tự ưu tiên.

## 4. Chuẩn bị cấu trúc website

Lab dùng thư mục riêng trong `/tmp` để không tác động website đang chạy:

```bash
mkdir -p /tmp/nginx-vhost-lab/site-alpha
mkdir -p /tmp/nginx-vhost-lab/site-beta
mkdir -p /tmp/nginx-vhost-lab/site-default
mkdir -p /tmp/nginx-vhost-lab/logs
```

Tạo nội dung khác nhau để nhận biết server block đã được chọn:

```bash
printf '%s\n' 'SITE ALPHA - alpha.lab.test' \
  > /tmp/nginx-vhost-lab/site-alpha/index.html

printf '%s\n' 'SITE BETA - beta.lab.test' \
  > /tmp/nginx-vhost-lab/site-beta/index.html

printf '%s\n' 'DEFAULT VHOST - unmatched host' \
  > /tmp/nginx-vhost-lab/site-default/index.html
```

Kiểm tra file:

```bash
find /tmp/nginx-vhost-lab -maxdepth 2 -type f -print
```

Kết quả phải có ba file `index.html` trong ba thư mục site.

## 5. Cấu hình ba virtual host

### 5.1. Tạo file cấu hình riêng cho lab

Tạo `/tmp/nginx-vhost-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-vhost-lab/nginx.pid;
error_log /tmp/nginx-vhost-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    default_type  text/html;

    log_format vhost_lab escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"http_host":"$http_host",'
        '"host":"$host",'
        '"selected_server":"$server_name",'
        '"server_addr":"$server_addr",'
        '"server_port":"$server_port",'
        '"status":$status,'
        '"uri":"$uri"}';

    access_log /tmp/nginx-vhost-lab/logs/access.json vhost_lab;

    # Default virtual host của listener 127.0.0.1:18080.
    server {
        listen 127.0.0.1:18080 default_server;
        server_name _;

        root /tmp/nginx-vhost-lab/site-default;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }

    # Website thứ nhất.
    server {
        listen 127.0.0.1:18080;
        server_name alpha.lab.test www.alpha.lab.test;

        root /tmp/nginx-vhost-lab/site-alpha;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }

    # Website thứ hai.
    server {
        listen 127.0.0.1:18080;
        server_name beta.lab.test www.beta.lab.test;

        root /tmp/nginx-vhost-lab/site-beta;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
```

Lab chỉ phục vụ các file HTML nên đặt `default_type text/html` và không cần phụ thuộc vào vị trí file `mime.types` của package. Khi mở rộng lab để phục vụ CSS, JavaScript hoặc ảnh, hãy thêm MIME map bằng đường dẫn include hợp lệ của hệ thống.

### 5.2. Vì sao default server được đặt trước?

Trong lab, default server được đặt trước để dễ đọc. Nhưng Nginx chọn nó vì có `default_server` trong directive `listen`, không phải chỉ vì nó đứng đầu file.

Có thể chuyển block default xuống cuối file mà vẫn giữ hành vi nếu tham số `default_server` không thay đổi. Đặt block default ở đầu thường giúp người vận hành tìm thấy chính sách fallback nhanh hơn.

### 5.3. Kiểm tra cấu hình

Chạy:

```bash
nginx -t -c /tmp/nginx-vhost-lab/nginx.conf
```

Nếu thành công, Nginx sẽ xác nhận cú pháp và việc kiểm tra cấu hình hoàn tất.

Nếu gặp lỗi:

- Kiểm tra dấu chấm phẩy cuối directive.
- Kiểm tra đường dẫn root và log.
- Kiểm tra listener port 18080 có bị process khác sử dụng không.
- Nếu thêm MIME map, kiểm tra đường dẫn include `mime.types`.
- Kiểm tra Nginx có quyền đọc thư mục site và ghi log không.

Xem cấu hình sau khi include:

```bash
nginx -T -c /tmp/nginx-vhost-lab/nginx.conf
```

Lệnh này có thể hiển thị đường dẫn và thông tin cấu hình nội bộ. Chỉ chia sẻ output sau khi đã rà soát dữ liệu nhạy cảm.

### 5.4. Khởi động Nginx lab

```bash
nginx -c /tmp/nginx-vhost-lab/nginx.conf
```

Kiểm tra listener:

```bash
ss -ltnp | grep 18080
```

Nếu không có listener, xem error log:

```bash
tail -n 50 /tmp/nginx-vhost-lab/logs/error.log
```

Lab sử dụng PID file riêng nên lệnh signal cần dùng cùng file cấu hình lab.

## 6. Xác minh virtual host bằng curl

### 6.1. Truy cập alpha.lab.test

`curl --resolve` ánh xạ hostname tới IP chỉ cho lần gọi curl, không thay đổi DNS hệ thống:

```bash
curl -i --resolve alpha.lab.test:18080:127.0.0.1 \
  http://alpha.lab.test:18080/
```

Kết quả mong đợi:

```text
HTTP/1.1 200 OK

SITE ALPHA - alpha.lab.test
```

Nginx chọn server có `server_name alpha.lab.test` và trả file từ `site-alpha`.

### 6.2. Truy cập beta.lab.test

```bash
curl -i --resolve beta.lab.test:18080:127.0.0.1 \
  http://beta.lab.test:18080/
```

Kết quả mong đợi:

```text
HTTP/1.1 200 OK

SITE BETA - beta.lab.test
```

Nginx chọn server thứ hai và trả file từ `site-beta`.

### 6.3. Truy cập bằng địa chỉ IP

```bash
curl -i http://127.0.0.1:18080/
```

Host mà curl tạo ra là địa chỉ IP 127.0.0.1. Vì tên này không khớp alpha hoặc beta, Nginx dùng default server.

Kết quả mong đợi:

```text
HTTP/1.1 200 OK

DEFAULT VHOST - unmatched host
```

### 6.4. Gửi hostname không được khai báo

```bash
curl -i -H 'Host: unknown.lab.test' \
  http://127.0.0.1:18080/
```

Kết quả vẫn phải đến từ default server:

```text
HTTP/1.1 200 OK

DEFAULT VHOST - unmatched host
```

Đây là phép thử quan trọng để xác minh fallback. Request có hostname không được khai báo không được tự động đi vào website alpha hoặc beta.

### 6.5. Truy cập hostname phụ

```bash
curl -i --resolve www.alpha.lab.test:18080:127.0.0.1 \
  http://www.alpha.lab.test:18080/
```

Nginx phải chọn site alpha vì cả hai hostname được khai báo trong cùng `server_name`.

### 6.6. Kiểm tra request không có Host

HTTP/1.0 không bắt buộc Host. Có thể gửi request thô bằng `nc`:

```bash
printf 'GET / HTTP/1.0\r\n\r\n' | nc -v 127.0.0.1 18080
```

Nginx dùng default server của listener khi không có hostname phù hợp. Nếu môi trường không có `nc`, dùng công cụ HTTP khác cho phép gửi request HTTP/1.0 không có Host.

### 6.7. Thử một port không có listener

```bash
curl -i --max-time 2 http://127.0.0.1:18081/
```

Request này không thể được xử lý bởi default server của port 18080 vì nó kết nối tới port khác. Thông thường client nhận lỗi kết nối bị từ chối hoặc timeout.

Phân biệt hai trường hợp:

- Host lạ trên port có listener: Nginx chọn default server.
- Port không có listener: TCP connection không tới được Nginx server block nào.

## 7. Đọc access log để biết server nào đã xử lý request

Lab ghi các trường:

| Biến | Ý nghĩa |
| --- | --- |
| `$http_host` | Giá trị Host client gửi, thường giữ cả port nếu có |
| `$host` | Host đã chuẩn hóa mà Nginx sử dụng, có fallback theo request/server |
| `$server_name` | Tên server của cấu hình đang xử lý request |
| `$server_addr` | Địa chỉ local nhận request |
| `$server_port` | Port local nhận request |
| `$status` | HTTP status cuối cùng |
| `$uri` | URI hiện tại, không bao gồm query string |

Xem log:

```bash
tail -n 30 /tmp/nginx-vhost-lab/logs/access.json
```

Khi gửi request tới alpha, trường `selected_server` phản ánh server block alpha. Với Host lạ, trường này phải phản ánh default server.

Nếu nhiều hostname nằm trong một server block, `$server_name` có thể hiển thị tên cấu hình của server thay vì đúng chuỗi Host client gửi. Dùng `$host` và `$http_host` để xem hostname request, dùng `$server_name` để nhận diện cấu hình được chọn.

Không ghi toàn bộ request URI có query string nếu query có thể chứa token hoặc dữ liệu nhạy cảm. Lab dùng `$uri` để tránh ghi query string.

## 8. Kiểm tra thứ tự ưu tiên server_name

Có thể mở rộng lab bằng một wildcard server:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name *.lab.test;

    root /tmp/nginx-vhost-lab/site-wildcard;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Tạo file index cho site wildcard rồi thử hostname `gamma.lab.test`. Request tới gamma sẽ khớp wildcard, còn alpha và beta vẫn khớp tên chính xác.

Nếu thêm exact server cho `gamma.lab.test`, exact name sẽ thắng wildcard. Khi dùng regex, hãy đặt regex cụ thể trước regex tổng quát hơn vì Nginx dùng regex đầu tiên khớp. Tránh nhiều regex chồng lấn nếu có thể thay bằng exact hoặc wildcard.

## 9. Default virtual host trong production

### 9.1. Không phục vụ nhầm website khi Host lạ

Default vhost có thể chỉ trả 404:

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;

    server_name _;
    return 404;
}
```

Hoặc đóng kết nối ngay bằng mã riêng của Nginx:

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;

    server_name _;
    return 444;
}
```

`444` không phải HTTP status chuẩn; Nginx đóng kết nối mà không gửi response HTTP thông thường. Client có thể hiển thị lỗi kết nối thay vì một trang 444.

Dùng 404 nếu muốn client nhận response HTTP rõ ràng. Dùng 444 nếu chính sách yêu cầu đóng request Host không hợp lệ và đã cân nhắc ảnh hưởng đến monitoring/client.

### 9.2. Không để default vhost trỏ vào nội dung nhạy cảm

Không dùng thư mục chứa source code, file backup, file cấu hình hoặc dữ liệu nội bộ làm root của default vhost. Nếu default server chỉ có nhiệm vụ từ chối hostname lạ, không cần khai báo root website.

Không để default vhost vô tình trỏ tới site production đầu tiên. Khi thêm domain mới, kiểm tra lại default server để Host sai không hiển thị nội dung ngoài ý muốn.

### 9.3. Kiểm tra cả IPv4 và IPv6

Nếu Nginx lắng nghe cả IPv4 và IPv6, kiểm tra default cho cả hai listener:

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    return 404;
}
```

Nếu có server block khác dùng địa chỉ/port cụ thể thay vì wildcard, cần xem từng listener thực tế. Default server không phải cấu hình toàn cục áp dụng cho mọi địa chỉ và port.

### 9.4. TLS, SNI và HTTP Host

Với HTTPS, có hai thời điểm chọn cấu hình:

- SNI trong TLS ClientHello cho Nginx biết tên server trước khi gửi certificate.
- HTTP Host hoặc HTTP/2 `:authority` được đọc sau khi TLS handshake hoàn tất và dùng để chọn virtual server xử lý request.

Nếu client gửi SNI cho alpha nhưng Host cho beta, certificate đã được chọn trong TLS handshake theo SNI trước khi Nginx đọc Host. Sau đó request HTTP có thể được định tuyến theo Host. Vì vậy, cấu hình DNS, SNI, certificate và Host cần nhất quán.

Với Nginx từ 1.19.4, default TLS server có thể từ chối handshake không có server name phù hợp:

```nginx
server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;

    server_name _;
    ssl_reject_handshake on;
}
```

Directive này từ chối TLS handshake ngay ở default server. Nếu phiên bản Nginx cũ hơn, cần cấu hình certificate mặc định hợp lệ và quyết định response sau handshake, ví dụ 404 hoặc 444.

### 9.5. Không dùng Host tùy ý để tạo redirect hoặc URL backend

Host là dữ liệu từ request. Không phản chiếu Host chưa kiểm tra vào redirect, absolute URL hoặc header gửi tới backend nếu ứng dụng yêu cầu hostname cố định.

Có thể dùng tên server đã định nghĩa trong cấu hình khi backend cần host nội bộ:

```nginx
location / {
    proxy_pass http://app_backend;
    proxy_set_header Host app.internal;
}
```

Nếu backend cần hostname public, chỉ chấp nhận tên nằm trong allowlist và thiết kế quy tắc rõ ràng cho từng virtual host.

## 10. Các lỗi thường gặp khi tạo nhiều virtual host

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mọi domain đều hiện cùng website | Host không khớp hoặc server_name cấu hình sai | Kiểm tra Host request và nginx -T |
| Host lạ vào website alpha | Alpha đang là default server hoặc không khai báo default tường minh | Kiểm tra listen default_server |
| server_name _ không bắt được Host lạ | Nghĩ _ là wildcard | Đặt default_server trên listen |
| Nginx báo duplicate default server | Có hơn một default_server cho cùng listener | Chỉ giữ một default cho mỗi address:port |
| Domain chạy IPv4 nhưng sai trên IPv6 | Default/listen IPv6 chưa được cấu hình tương ứng | Kiểm tra listen [::]:port |
| Trình duyệt báo certificate sai | SNI không khớp certificate hoặc default TLS server được chọn | Kiểm tra DNS, SNI và certificate |
| Request vào nhầm server khi thêm wildcard | Thứ tự ưu tiên server_name khác dự kiến | Kiểm tra exact, wildcard và regex |
| Host lạ trả connection refused | Client gọi sai port hoặc listener chưa chạy | Kiểm tra ss -ltnp |
| nginx -t thành công nhưng site trả 404 | Root hoặc file index sai, try_files không tìm thấy | Kiểm tra root, quyền file và log |
| Thay đổi file nhưng không có hiệu lực | Chỉnh file không được include hoặc chưa reload | Kiểm tra nginx -T và reload |
| Access log khó xác định vhost | Chỉ ghi status/URI mà không ghi Host/server_name | Thêm host, selected_server và server_port vào log |
| Host có port gây so khớp sai | Nhầm server_name với raw Host header | Dùng hostname không kèm port trong server_name |

## 11. Quy trình kiểm thử khi thêm domain mới

1. Xác định domain, IP và port mà client sẽ kết nối.
2. Xác nhận DNS A/AAAA trỏ tới đúng địa chỉ Nginx.
3. Tạo thư mục root và quyền đọc cho worker.
4. Tạo server block với exact server_name.
5. Xác nhận server block dùng đúng listen address/port.
6. Xác định default server cho listener đó.
7. Kiểm tra tên wildcard/regex có thể xung đột không.
8. Với HTTPS, kiểm tra SNI, certificate và Host.
9. Chạy nginx -t.
10. Đọc nginx -T để xác nhận file được include.
11. Reload Nginx theo quy trình vận hành.
12. Test hostname hợp lệ bằng curl --resolve.
13. Test Host lạ và Host là địa chỉ IP.
14. Test IPv4 và IPv6 nếu cả hai được bật.
15. Kiểm tra access log để xác nhận selected server.
16. Kiểm tra default vhost không phục vụ nội dung ngoài ý muốn.

## 12. Lab mở rộng: default server từ chối Host không nhận diện

Sau khi hoàn tất lab cơ bản, thay nội dung default block:

```nginx
server {
    listen 127.0.0.1:18080 default_server;
    server_name _;

    access_log /tmp/nginx-vhost-lab/logs/default-reject.json vhost_lab;

    return 404;
}
```

Kiểm tra và reload:

```bash
nginx -t -c /tmp/nginx-vhost-lab/nginx.conf
nginx -c /tmp/nginx-vhost-lab/nginx.conf -s reload
```

Gửi request hợp lệ:

```bash
curl -i --resolve alpha.lab.test:18080:127.0.0.1 \
  http://alpha.lab.test:18080/
```

Request phải tiếp tục nhận site alpha. Gửi Host lạ:

```bash
curl -i -H 'Host: attacker.invalid' \
  http://127.0.0.1:18080/
```

Request phải nhận 404 từ default server. Kiểm tra log để xác minh Host lạ đã đi vào default vhost.

Nếu muốn dùng 444, thay `return 404;` bằng `return 444;` rồi kiểm tra cách client hiển thị việc kết nối bị đóng. Không kỳ vọng curl in ra HTTP response có status 444.

## 13. Dừng và dọn lab

Dừng Nginx bằng graceful quit:

```bash
nginx -c /tmp/nginx-vhost-lab/nginx.conf -s quit
```

Xác nhận PID file đã được dọn và listener 18080 không còn:

```bash
test ! -f /tmp/nginx-vhost-lab/nginx.pid
ss -ltnp | grep 18080
```

Nếu lab vẫn còn process, kiểm tra PID và error log trước khi dừng thủ công. Chỉ xóa thư mục lab sau khi xác nhận không còn process sử dụng:

```bash
rm -rf /tmp/nginx-vhost-lab
```

Lệnh xóa chỉ dành cho đúng thư mục tạm do bài lab tạo. Kiểm tra đường dẫn trước khi chạy.

## 14. Bài tập tự đánh giá

### Bài tập A — Hai domain cùng IP

Hai domain alpha và beta trỏ về cùng IP, cùng port 80. Nginx có hai server block với server_name khác nhau. Vì sao Nginx chọn được website đúng?

**Đáp án:** Sau khi xác định listener, Nginx so khớp Host của request với server_name để chọn virtual server tương ứng.

### Bài tập B — Host không khớp

Request tới port 80 có Host là unknown.example.test, không server_name nào khớp. Nginx chọn server nào?

**Đáp án:** Default server được khai báo cho listener address:port đó. Nếu không khai báo rõ default_server, server block đầu tiên cho listener thường là mặc định.

### Bài tập C — server_name _ có phải catch-all?

Một cấu hình có server_name _; nhưng không có default_server. Người vận hành nghĩ mọi Host lạ sẽ vào block đó.

**Đáp án:** _ chỉ là tên giả thông thường. Cần khai báo default_server trên listen để block trở thành default của listener.

### Bài tập D — Exact và wildcard

Có server cho api.example.test và server cho *.example.test. Request tới api.example.test chọn server nào?

**Đáp án:** Exact name được ưu tiên trước wildcard.

### Bài tập E — Nginx trả site sai sau khi thêm IPv6

Domain truy cập qua IPv4 đúng, qua IPv6 lại vào default site.

**Đáp án:** Kiểm tra listener IPv6, server block có listen [::]:80 phù hợp và default server cho socket IPv6.

### Bài tập F — Certificate không khớp

Client kết nối HTTPS với SNI alpha.example.test nhưng gửi HTTP Host beta.example.test.

**Đáp án:** Certificate đã được chọn theo SNI trong TLS handshake trước khi HTTP Host được đọc. Host sau đó có thể chọn server xử lý request; cần bảo đảm SNI và Host nhất quán.

### Bài tập G — Không có listener

Client gọi port 18081 trong khi Nginx chỉ nghe port 18080. Có thể default server port 18080 xử lý request không?

**Đáp án:** Không. Default server chỉ áp dụng trong listener address:port mà Nginx đang nhận kết nối.

## 15. Checklist hoàn thành lab

- [ ] Đã tạo hai website có nội dung khác nhau.
- [ ] Đã tạo default website hoặc default response riêng.
- [ ] Ba server block dùng chung listener lab.
- [ ] Mỗi website có server_name chính xác.
- [ ] Default block có default_server trên listen.
- [ ] Hiểu server_name _ không phải wildcard.
- [ ] Đã kiểm tra exact, wildcard và regex precedence.
- [ ] nginx -t hoàn tất thành công.
- [ ] Đã xác minh cấu hình include bằng nginx -T.
- [ ] Host alpha trả nội dung alpha.
- [ ] Host beta trả nội dung beta.
- [ ] Host phụ www.alpha.lab.test trả site alpha.
- [ ] Host lạ được xử lý bởi default server.
- [ ] Request bằng IP được xử lý bởi default server.
- [ ] Đã thử request HTTP/1.0 không có Host nếu có công cụ.
- [ ] Đã phân biệt Host không khớp với port không có listener.
- [ ] Access log ghi Host, server_name, server_addr và status.
- [ ] Hiểu default server được xác định theo từng address:port.
- [ ] Đã xem xét listener IPv4 và IPv6.
- [ ] Với HTTPS, đã phân biệt SNI và HTTP Host.
- [ ] Default vhost production không phục vụ nội dung nhạy cảm.
- [ ] Đã dừng Nginx lab và kiểm tra listener sau khi hoàn tất.

## 16. Tài liệu tham khảo

- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html) — trình tự chọn listener, server name và default server.
- [NGINX: Server names](https://nginx.org/en/docs/http/server_names.html) — exact, wildcard, regex và thứ tự ưu tiên tên.
- [NGINX: ngx_http_core_module — listen](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen) — địa chỉ, port và tham số default_server.
- [NGINX: ngx_http_core_module — server_name](https://nginx.org/en/docs/http/ngx_http_core_module.html#server_name) — cấu hình hostname của virtual server.
- [NGINX: ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html) — SNI, certificate và ssl_reject_handshake.
- [curl: --resolve](https://curl.se/docs/manpage.html#--resolve) — ánh xạ hostname tới IP cho một lần gọi curl mà không sửa DNS.

---

### Ghi nhớ

Nhiều virtual host có thể dùng chung một IP và port. Nginx chọn server block theo listener rồi so khớp Host với server_name; nếu không có tên phù hợp, nó dùng default server của đúng listener đó.

default_server là tham số của listen. server_name _ chỉ là tên giả và không tự biến server block thành catch-all. Với HTTPS, SNI chọn cấu hình TLS/certificate trước khi HTTP Host được đọc. Luôn kiểm thử hostname hợp lệ, Host lạ, truy cập bằng IP, IPv4/IPv6 và log của default vhost trước khi đưa domain mới vào production.
