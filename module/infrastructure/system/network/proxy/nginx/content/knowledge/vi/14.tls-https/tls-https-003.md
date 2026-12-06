# Cấu hình listen cho HTTPS và gắn chứng thư vào virtual host

## 1. Bài toán: một Nginx, nhiều website HTTPS

Trong chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**, Nginx không chỉ tiếp nhận HTTP để phục vụ file tĩnh hoặc chuyển tiếp tới backend. Khi làm cổng vào của ứng dụng, Nginx còn có thể **kết thúc kết nối TLS**: trình duyệt kết nối bằng HTTPS, Nginx xuất trình chứng thư số phù hợp với tên miền, giải mã HTTP request rồi tự xử lý hoặc dùng `proxy_pass` đến một ứng dụng phía sau.

Bài này tập trung vào ba thao tác có quan hệ trực tiếp:

1. Mở một **listener HTTPS** bằng `listen ... ssl`.
2. Gắn **chứng thư máy chủ** bằng `ssl_certificate` và **khóa riêng tương ứng** bằng `ssl_certificate_key`.
3. Đặt chúng vào đúng **virtual host `server { ... }`**, để Nginx trình chứng thư phù hợp khi nhiều tên miền dùng chung địa chỉ IP/cổng.

Ví dụ tối thiểu:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

Khối này là mẫu production về **cấu trúc**, chưa thể chạy nếu không có chứng thư, khóa, DNS và backend thực tế. Nginx chỉ phục vụ HTTPS thành công khi chứng thư/khóa hợp lệ, Nginx được phép đọc file, tên miền khớp và client tin cậy chuỗi chứng thư.

Các mục tiêu sau bài học:

- Phân biệt HTTPS listener với HTTP listener, hiểu TLS handshake xảy ra **trước khi xử lý HTTP request**.
- Viết đúng `listen 443 ssl;`, `server_name`, `ssl_certificate` và `ssl_certificate_key` trong một virtual host.
- Phân biệt **chứng thư**, **khóa riêng**, **chuỗi CA (chain)**, **SAN**, **SNI** và **default server**.
- Tạo và thử hai virtual host HTTPS trên loopback bằng chứng thư tự ký chỉ dành cho lab.
- Kiểm chứng chứng thư nào được Nginx trình bằng `curl --resolve --cacert` và `openssl s_client -servername`.
- Chẩn đoán lỗi thiếu file, sai khóa, sai hostname, thiếu intermediate CA, kết nối nhầm HTTP/HTTPS hoặc phiên bản TLS.
- Hiểu khác biệt giữa TLS ở phía client và HTTPS đến upstream backend khi triển khai reverse proxy.

Nội dung này hỗ trợ các phần tiếp theo của module: virtual host, `location`, upstream/cân bằng tải, cache, WebSocket, gRPC, kiểm soát truy cập, logging và xử lý lỗi trước các backend.

## 2. HTTPS gồm những lớp nào?

Một request HTTPS thường đi qua hai giai đoạn:

```text
Trình duyệt / curl                        NGINX
        |                                    |
        | 1. TCP connect tới IP:443          |
        |----------------------------------->|
        | 2. TLS ClientHello + SNI           |
        |----------------------------------->|
        | 3. Certificate, TLS handshake      |
        |<---------------------------------->|
        | 4. HTTP request qua kênh TLS       |
        |----------------------------------->|
        |                                    |
        |                chọn server/location, xử lý
        |                                    |
        | 5. HTTP response được mã hóa TLS   |
        |<-----------------------------------|
```

**TLS** bảo vệ kênh truyền và xác thực danh tính server qua chứng thư. **HTTP** là giao thức ứng dụng chạy bên trong kênh đó. Nginx phải chọn được chứng thư trong quá trình TLS handshake, **trước khi** đọc được header HTTP `Host`.

Có thể mô tả:

```text
https://app.example.com/orders
  |
  +-- DNS: app.example.com -> IP của gateway
  +-- TCP: kết nối tới IP:443
  +-- TLS: kiểm tra chứng thư cho app.example.com
  +-- HTTP: GET /orders, Host: app.example.com
  +-- Nginx: chọn location và phục vụ/proxy response
```

**Không phải chỉ đổi `http://` thành `https://` trong URL là đã cấu hình HTTPS.** Listener phải bật TLS, Nginx phải có chứng thư/khóa, và client phải xác minh được danh tính server.

### 2.1. Mối quan hệ giữa DNS, SNI và Host

| Thành phần | Thuộc giai đoạn | Dùng để làm gì? |
| --- | --- | --- |
| DNS | Trước kết nối | Tìm IP để client mở TCP connection |
| IP và cổng `listen` | TCP | Chọn listener Nginx đang nhận kết nối |
| SNI (Server Name Indication) | TLS ClientHello | Giúp server chọn chứng thư/TLS virtual host cho hostname |
| Chứng thư và SAN | TLS | Chứng minh khóa công khai gắn với tên máy chủ được cấp |
| HTTP `Host` / HTTP/2 `:authority` | HTTP sau TLS | Phục vụ chọn HTTP virtual host/route ứng dụng |
| `location` | HTTP trong `server` | Quyết định phục vụ file, `proxy_pass` hoặc cách xử lý |

DNS trả đúng IP không bảo đảm chứng thư có SAN đúng tên. SNI và HTTP Host thường cùng là hostname trên URL nhưng không phải một trường dữ liệu; công cụ kiểm thử có thể đặt chúng khác nhau. Không dùng một HTTP Host header để giả định đã kiểm tra đúng chứng thư từ TLS handshake.

## 3. Chỉ thị HTTPS cần biết

### 3.1. listen ... ssl

```nginx
listen 443 ssl;
```

Chỉ thị `listen` khai báo địa chỉ và cổng mà virtual host nhận kết nối. Tham số `ssl` nói rằng listener đó **nói TLS/HTTPS**, thay vì HTTP thuần.

Ví dụ thường gặp:

```nginx
listen 443 ssl;                 # IPv4 / địa chỉ mặc định của cấu hình
listen [::]:443 ssl;            # IPv6 khi máy đã cấu hình IPv6
listen 127.0.0.1:18443 ssl;     # Loopback cổng riêng cho lab
```

Chỉ sử dụng `listen [::]:443 ssl;` khi máy có IPv6 phù hợp và bạn thực sự muốn nhận kết nối IPv6; không mở cổng ra ngoài môi trường lab ngoài ý muốn.

Cách cấu hình cũ dùng chỉ thị `ssl on;` đã lỗi thời và bị loại bỏ ở các phiên bản Nginx hiện đại. Dùng **tham số `ssl` trong `listen`**, không sao chép `ssl on;` từ tài liệu cũ.

### 3.2. server_name

```nginx
server_name app.example.com;
```

`server_name` định nghĩa các hostname mà virtual host phục vụ, ví dụ:

```nginx
server_name app.example.com www.example.com;
```

Nhưng **server_name không tự cấp chứng thư**. Chứng thư phải chứa những tên miền mà client sẽ truy cập, thường trong extension **Subject Alternative Name (SAN)**. Nếu người dùng mở `www.example.com` mà chứng thư chỉ có `app.example.com`, trình duyệt vẫn có thể báo hostname mismatch.

### 3.3. ssl_certificate và ssl_certificate_key

```nginx
ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
ssl_certificate_key /etc/nginx/private/app.key;
```

- `ssl_certificate`: file PEM chứa **chứng thư máy chủ** và có thể kèm intermediate certificates theo chuỗi CA.
- `ssl_certificate_key`: file PEM chứa **private key** tương ứng với public key trong chứng thư.
- Hai chỉ thị này thường đặt trong `server` và cũng có thể xuất hiện ở ngữ cảnh `http` để dùng giá trị chung, tùy thiết kế.

Đừng nhầm `ssl_certificate_key` với chứng thư CA và đừng đưa private key vào đường dẫn public/static, Git, tài liệu debug hoặc email. Nếu private key bị lộ, cần xử lý như một sự cố bảo mật và cấp lại khóa/chứng thư theo quy trình.

### 3.4. Một virtual host HTTPS tự chứa

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location = /health {
        default_type text/plain;
        return 200 "HTTPS ready\n";
    }
}
```

Ví dụ có thể trả `/health` mà không cần backend. Khi request qua TLS thành công, người dùng nhận HTTP 200. Tuy nhiên, `nginx -t` thành công chỉ chứng minh cấu hình và khả năng đọc một số tài nguyên cần thiết, **không** chứng minh chứng thư đã được trình duyệt tin cậy hay DNS đã trỏ chính xác.

## 4. Chứng thư, khóa riêng và chuỗi tin cậy

Một chứng thư X.509 máy chủ có thông tin về danh tính, public key, hiệu lực và chữ ký số. Trình duyệt sẽ kiểm tra một số điều kiện quan trọng:

1. Chứng thư còn hiệu lực theo thời gian.
2. Tên hostname trong URL được chứng thư bao phủ, thông thường qua **SAN**.
3. Chữ ký/chứng thư liên kết được tới một **CA được client tin cậy**.
4. Chuỗi chứng thư và các kiểm tra chính sách có hợp lệ theo client hay không.
5. Trong TLS handshake, server có khả năng dùng private key tương ứng để chứng minh quyền sở hữu khóa.

### 4.1. Leaf, intermediate và root

```text
Root CA (client đã tin cậy)
         |
         v
Intermediate CA
         |
         v
Leaf certificate: app.example.com
         |
         v
Private key tương ứng: chỉ nằm ở server
```

Trong môi trường production, `ssl_certificate` thường trỏ đến **fullchain PEM** gồm chứng thư leaf **ở đầu**, tiếp theo là intermediate CA cần thiết. Root CA thường đã nằm trong trust store của client và thường không cần gửi trong fullchain.

Ví dụ có thể là:

```text
-----BEGIN CERTIFICATE-----
[PEM của leaf cho app.example.com]
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
[PEM của intermediate CA]
-----END CERTIFICATE-----
```

Đây là sơ đồ, không phải chứng thư thực để copy chạy. Nếu thứ tự trong file sai hoặc thiếu intermediate, một số client có thể không xây dựng được chuỗi tin cậy dù listener HTTPS vẫn mở.

Không dùng `ssl_certificate` trỏ nhầm private key, và cũng không dùng `ssl_certificate_key` trỏ nhầm chứng thư.

### 4.2. SAN quan trọng hơn Common Name

Một chứng thư dành cho:

```text
DNS:app.example.com
DNS:api.example.com
```

có thể được dùng cho cả hai tên, nếu public CA và các điều kiện khác hợp lệ. Nhưng nếu chứng thư chỉ có SAN `DNS:app.example.com`, nó **không mặc nhiên** hợp lệ cho `api.example.com`.

Chứng thư wildcard như `*.example.com` có quy tắc khớp tên riêng và không tự bao phủ mọi cấp tên miền tùy ý. Khi thiết kế virtual hosts, ghi rõ hostname nào cần nằm trong SAN và tránh cấp chứng thư bao phủ tên không cần thiết.

### 4.3. Khóa được phép đọc nhưng không được công khai

Một mô hình Linux phổ biến:

```bash
sudo chown root:root /etc/nginx/private/app.key
sudo chmod 600 /etc/nginx/private/app.key
```

Nginx master process thường được khởi động với quyền phù hợp để đọc private key trước khi tạo worker. Quyền thực tế thay đổi theo môi trường container, systemd, rootless deployment hoặc cơ chế quản lý bí mật. Vì vậy, cấp quyền **tối thiểu cần thiết** cho tiến trình Nginx, thay vì đặt `chmod 777` hoặc làm key có thể tải qua HTTP.

**Chứng thư public** có thể được chia sẻ; **private key** tuyệt đối không chia sẻ để “kiểm tra chứng thư”.

## 5. Nhiều virtual host HTTPS và SNI

Giả sử một Nginx có một địa chỉ IP/cổng và hai tên miền:

```text
app.example.com   ----\
                       \           203.0.113.10:443
                        >-------- NGINX
                       /          |           |
admin.example.com ----/           v           v
                              app server   admin server
```

Nginx có thể chọn chứng thư khác nhau bằng **SNI** trong TLS ClientHello:

```nginx
server {
    listen 443 ssl default_server;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name admin.example.com;

    ssl_certificate     /etc/nginx/certs/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/admin.key;

    location / {
        proxy_pass http://127.0.0.1:3001;
    }
}
```

Với client gửi SNI `app.example.com`, Nginx có thể chọn chứng thư app. Với SNI `admin.example.com`, nó có thể chọn chứng thư admin. Cả hai dùng chung cổng 443.

### 5.1. default_server nghĩa là gì?

`default_server` chọn virtual host mặc định cho **địa chỉ/cổng listen tương ứng**. Khi client không gửi SNI hoặc gửi SNI không khớp virtual host phù hợp, chứng thư của default server thường là chứng thư được trình trong TLS handshake.

Điều này **không** có nghĩa chứng thư mặc định sẽ hợp lệ cho mọi hostname. Trình duyệt vẫn phải kiểm tra SAN. Nếu client truy cập tên không được chứng thư bao phủ, kết quả hợp lý là lỗi chứng thư.

Chỉ một virtual host được đánh dấu `default_server` cho cùng địa chỉ/cổng tương ứng. Khai báo hai default server cho cùng listen có thể làm `nginx -t` thất bại.

### 5.2. Chọn chứng thư bằng SNI khác chọn HTTP route

Quá trình chọn cấu hình có nhiều thời điểm:

```text
TCP accept IP:port
    |
    +-- default virtual server của listen
    |
TLS ClientHello
    |
    +-- SNI giúp chọn TLS server/certificate
    |
TLS handshake hoàn tất
    |
HTTP request, Host/:authority
    |
    +-- xử lý HTTP virtual host và location
```

Không phải tất cả cấu hình đều có thể thay đổi ở cùng thời điểm. Ví dụ, lựa chọn phiên bản giao thức TLS qua `ssl_protocols` diễn ra rất sớm. Theo hướng dẫn Nginx, khi đặt `ssl_protocols` cho nhiều virtual host chia sẻ listener, nên đặt chính sách giao thức tại **default server** tương ứng, vì thư viện TLS có thể dùng giá trị từ server mặc định trước khi lựa chọn dựa trên SNI hoàn tất.

Nếu SNI và HTTP Host khác nhau, routing và chứng thư có thể không cùng ý nghĩa. Đừng xem việc response HTTP 200 là đủ để kết luận client đã xác thực đúng hostname. Trên hệ thống nhiều tenant có yêu cầu chặt, cần thiết kế chính sách xử lý Host/SNI không hợp lệ riêng.

### 5.3. Không phải lúc nào cần hai chứng thư

Nếu một chứng thư có SAN cho cả `app.example.com` và `admin.example.com`, có thể dùng chung chứng thư và private key cho hai virtual host, khi đó phải chấp nhận phạm vi truy cập khóa và chính sách vận hành tương ứng.

Ngược lại, nếu muốn cô lập bí mật, chu kỳ gia hạn hoặc tên miền thuộc các đơn vị khác nhau, có thể chọn chứng thư riêng mỗi virtual host.

## 6. Lab: tạo hai virtual host HTTPS trên loopback

Lab này chạy trên Linux có Nginx, OpenSSL và curl; không cần DNS công khai và không yêu cầu backend Node.js. Mục tiêu là kiểm chứng **HTTPS listener, chứng thư và SNI** bằng hai tên miền thử nghiệm.

Địa chỉ và tài nguyên:

| Thành phần | Giá trị lab |
| --- | --- |
| Listener Nginx | `127.0.0.1:18443` |
| Virtual host A | `app.lab.test` |
| Virtual host B | `admin.lab.test` |
| Chứng thư A | `/etc/nginx/tls-lab/app.crt` |
| Khóa riêng A | `/etc/nginx/tls-lab/app.key` |
| Chứng thư B | `/etc/nginx/tls-lab/admin.crt` |
| Khóa riêng B | `/etc/nginx/tls-lab/admin.key` |

**Các tên miền `.test` và chứng thư tự ký chỉ dành cho lab.** Chứng thư tự ký không được trình duyệt tin cậy mặc định; không đưa private key lab lên máy production và không dùng chứng thư tự ký thay chứng thư CA hợp lệ trên website công khai.

### 6.1. Kiểm tra Nginx và OpenSSL

```bash
nginx -v
nginx -V
openssl version
curl --version
sudo nginx -T
```

Trong output `nginx -V`, kiểm tra build Nginx có module HTTPS/TLS tương ứng (thường thấy `--with-http_ssl_module`) và phiên bản thư viện TLS. Nếu `listen ... ssl` báo không có SSL module, việc tạo file chứng thư không sửa được lỗi build.

Ví dụ lab sử dụng OpenSSL hỗ trợ `req -addext`, thường có trong OpenSSL 1.1.1 trở lên. Các bước cài đặt Nginx/OpenSSL sẽ khác nhau tùy hệ điều hành; bài này không yêu cầu thay gói của production.

### 6.2. Tạo thư mục chứa khóa riêng

Trên máy lab:

```bash
sudo install -d -m 700 /etc/nginx/tls-lab
```

Thư mục chỉ nên được truy cập bởi tài khoản quản trị và tiến trình cần đọc khóa. Đừng lưu private key trong thư mục `root`/static có thể được Nginx phục vụ ra Internet.

### 6.3. Tạo chứng thư tự ký có SAN đúng hostname

Cho host A:

```bash
sudo openssl req -x509 -newkey rsa:2048 -nodes -days 7 \
  -keyout /etc/nginx/tls-lab/app.key \
  -out /etc/nginx/tls-lab/app.crt \
  -subj "/CN=app.lab.test" \
  -addext "subjectAltName=DNS:app.lab.test"
```

Cho host B:

```bash
sudo openssl req -x509 -newkey rsa:2048 -nodes -days 7 \
  -keyout /etc/nginx/tls-lab/admin.key \
  -out /etc/nginx/tls-lab/admin.crt \
  -subj "/CN=admin.lab.test" \
  -addext "subjectAltName=DNS:admin.lab.test"
```

Ý nghĩa các tham số:

- `req -x509`: tạo chứng thư X.509 tự ký phục vụ lab.
- `-newkey rsa:2048`: tạo khóa RSA mới kích thước 2048 bit (đủ cho minh họa; production cần tuân chính sách mã hóa hiện hành).
- `-nodes`: tạo private key không mã hóa bằng passphrase để Nginx lab có thể nạp không tương tác. Chính vì vậy phải bảo vệ file bằng quyền truy cập.
- `-days 7`: chứng thư thử nghiệm chỉ có hiệu lực 7 ngày.
- `-subj`: đặt subject Common Name.
- `-addext "subjectAltName=..."`: gắn SAN mà client hiện đại dùng để xác minh hostname.

Không dùng hai lệnh trên để cấp chứng thư cho `example.com` của người khác hoặc cho hostname public thật. Để vận hành website thật cần quy trình xác thực quyền kiểm soát tên miền và CA tin cậy.

Bảo vệ file:

```bash
sudo chmod 600 /etc/nginx/tls-lab/app.key
sudo chmod 600 /etc/nginx/tls-lab/admin.key
sudo chmod 644 /etc/nginx/tls-lab/app.crt
sudo chmod 644 /etc/nginx/tls-lab/admin.crt
```

Trong mô hình lab Nginx master chạy đủ quyền đọc khóa. Nếu Nginx chạy rootless, cần điều chỉnh quyền/secret mount an toàn theo user thực, không mở quyền private key cho toàn hệ thống.

### 6.4. Kiểm tra SAN, ngày hết hạn và cặp key/cert

```bash
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -noout -subject -issuer -dates -ext subjectAltName

openssl x509 -in /etc/nginx/tls-lab/admin.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Kỳ vọng thấy SAN lần lượt chứa `DNS:app.lab.test` và `DNS:admin.lab.test`. Issuer của mỗi chứng thư tự ký chính là subject hoặc mang cùng danh tính chủ thể tùy cách sinh, nhưng điều này **không có nghĩa CA công khai tin cậy chứng thư đó**.

Kiểm tra chứng thư A còn ít nhất một ngày tính từ thời điểm kiểm thử:

```bash
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -checkend 86400 -noout
```

`-checkend 86400` dùng 86.400 giây. Nếu chứng thư sẽ hết hạn trong khoảng đó, lệnh báo tình trạng tương ứng và trả mã thoát khác 0.

Để kiểm tra public key trong chứng thư và private key tương ứng, có thể so sánh dấu băm của public key:

```bash
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -pubkey -noout | openssl dgst -sha256

sudo openssl pkey -in /etc/nginx/tls-lab/app.key \
  -pubout | openssl dgst -sha256
```

Hai giá trị băm public key phải tương ứng. **Không in private key**, không copy nó vào log. `nginx -t` cũng kiểm tra việc nạp và ghép chứng thư/khóa khi cấu hình SSL được sử dụng.

## 7. Cấu hình Nginx đầy đủ cho hai host HTTPS

Giả sử file `/etc/nginx/conf.d/tls-lab.conf` được include bên trong `http { ... }`. Xác nhận bằng `sudo nginx -T`; đừng đặt thêm khối `http` vào file đã được include trong `http`.

```nginx
# Virtual host mặc định trên 127.0.0.1:18443.
server {
    listen 127.0.0.1:18443 ssl default_server;
    server_name app.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/app.crt;
    ssl_certificate_key /etc/nginx/tls-lab/app.key;

    # Đặt chính sách phiên bản TLS tại default server.
    ssl_protocols TLSv1.2 TLSv1.3;

    location = /health {
        default_type text/plain;
        return 200 "app.lab.test HTTPS OK\n";
    }

    location / {
        default_type text/plain;
        return 404 "app route not found\n";
    }
}

# Virtual host thứ hai: riêng chứng thư và riêng nội dung.
server {
    listen 127.0.0.1:18443 ssl;
    server_name admin.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/admin.crt;
    ssl_certificate_key /etc/nginx/tls-lab/admin.key;

    location = /health {
        default_type text/plain;
        return 200 "admin.lab.test HTTPS OK\n";
    }

    location / {
        default_type text/plain;
        return 404 "admin route not found\n";
    }
}
```

Phân tích:

- Hai virtual host cùng lắng nghe **địa chỉ loopback và cổng 18443** với TLS, không mở công khai ra Internet.
- Mỗi server khai báo đúng `server_name` và một cặp `ssl_certificate`/`ssl_certificate_key`.
- Host A là **default_server** để có hành vi xác định khi client thiếu SNI hoặc SNI không khớp.
- `ssl_protocols TLSv1.2 TLSv1.3;` đặt trong default server để tránh cấu hình phiên bản không nhất quán trên cùng listener. Nếu bản Nginx/OpenSSL lab không hỗ trợ TLS 1.3, cần xác nhận khả năng trước khi dùng hoặc điều chỉnh chính sách phiên bản cho tương thích.
- Hai `location = /health` giúp xác nhận request được xử lý ở virtual host nào; chúng không phụ thuộc backend HTTP.
- Cổng 18443 khác cổng HTTPS thông dụng 443 nhưng vẫn hoạt động như HTTPS khi URL dùng `https://...:18443`.

Tránh việc **có listener nhưng thiếu chứng thư**. Nếu không có cặp chứng thư/khóa hiệu lực cho HTTPS server, Nginx thường báo lỗi khi kiểm tra hoặc nạp cấu hình thay vì tự có chứng thư hợp lệ.

### 7.1. Vì sao không dùng listen 443 ngay trong lab?

Cổng 443 có thể đang phục vụ website khác hoặc được giám sát. Dùng `127.0.0.1:18443` để:

- không yêu cầu sửa DNS;
- không cần truy cập Internet;
- không gây xung đột với HTTPS production;
- kiểm thử được SNI, chứng thư và hostname bằng `curl --resolve`.

Sau khi làm lab, có thể chuyển ý tưởng sang public `listen 443 ssl;` và `listen [::]:443 ssl;` nếu hệ thống có IPv4/IPv6 cùng chứng thư production hợp lệ. Đừng giữ private key thử nghiệm trên endpoint public.

## 8. Kiểm tra cú pháp và reload an toàn

Trước tiên:

```bash
sudo nginx -t
```

Thông báo thành công có nghĩa cú pháp hợp lệ và Nginx có thể nạp cấu hình/chứng thư trong điều kiện kiểm tra. Sau đó, khi Nginx đang chạy:

```bash
sudo systemctl reload nginx
```

Trên hệ không dùng systemd, có thể sử dụng lệnh reload tương ứng, ví dụ:

```bash
sudo nginx -s reload
```

Đảm bảo tiến trình Nginx đang chạy và đường dẫn cấu hình/PID đúng với bản cài trước khi reload. Nếu `nginx -t` thất bại, **không reload**, mà sửa đúng lỗi được báo.

Kiểm tra listener:

```bash
sudo ss -lntp
```

Tìm địa chỉ `127.0.0.1:18443` trong danh sách. Nếu không có, cần kiểm tra dịch vụ, lệnh reload và cách file được include.

### 8.1. Tại sao phải kiểm tra bằng client sau reload?

`nginx -t` **không** xác minh toàn bộ đường mạng, hostname, SNI và trust store của client. Có thể cấu hình đúng cú pháp nhưng trình duyệt vẫn cảnh báo vì:

- certificate không được CA tin cậy;
- hostname trong URL không có trong SAN;
- chứng thư hết hạn hoặc chưa tới ngày hiệu lực;
- thiếu intermediate trong chain;
- thời gian của máy client sai.

Vì thế, bước kiểm thử TLS từ client là bắt buộc.

## 9. Dùng curl --resolve để kiểm thử HTTPS và SNI

`curl --resolve` cho phép ánh xạ hostname:port đến IP riêng **chỉ trong một lần chạy curl**. URL vẫn sử dụng hostname, nhờ đó curl có thể dùng đúng **SNI** và xác minh đúng hostname của chứng thư.

### 9.1. Kiểm tra virtual host app

```bash
curl --noproxy '*' -i \
  --cacert /etc/nginx/tls-lab/app.crt \
  --resolve 'app.lab.test:18443:127.0.0.1' \
  'https://app.lab.test:18443/health'
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

app.lab.test HTTPS OK
```

Có thể thấy thêm `Server`, `Date` và các header khác. Kết quả quan trọng là:

1. URL bắt đầu bằng **`https://`**.
2. `curl` hoàn tất TLS verification vì đã chỉ định chứng thư tự ký lab làm nguồn tin cậy qua `--cacert`.
3. SAN chứng thư có tên `app.lab.test`.
4. Body xác nhận route của virtual host app.

Với chứng thư **CA công khai**, không cần trỏ `--cacert` vào leaf nếu hệ thống client có trust store tin cậy phù hợp. Ở lab này, `--cacert app.crt` chỉ là cách chủ động tin cậy chứng thư tự ký đã tạo.

### 9.2. Kiểm tra virtual host admin

```bash
curl --noproxy '*' -i \
  --cacert /etc/nginx/tls-lab/admin.crt \
  --resolve 'admin.lab.test:18443:127.0.0.1' \
  'https://admin.lab.test:18443/health'
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

admin.lab.test HTTPS OK
```

Hai request đi vào **cùng IP:port** nhưng chứng thư/SNI khác nhau và HTTP response đến từ hai virtual host khác nhau.

### 9.3. Cố tình kiểm tra trust store sai

Nếu bỏ `--cacert` ở lab:

```bash
curl --noproxy '*' -i \
  --resolve 'app.lab.test:18443:127.0.0.1' \
  'https://app.lab.test:18443/health'
```

Curl thường báo lỗi xác minh chứng thư tự ký (thường là lỗi mã 60). Đó là điều bình thường với chứng thư không được CA công khai tin cậy.

Có thể dùng `curl -k`/`--insecure` **chỉ để khoanh vùng lỗi kết nối trong môi trường lab**, nhưng:

- `-k` tắt xác minh chứng thư, kể cả kiểm tra hostname/trust chain;
- curl trả HTTP 200 sau `-k` không chứng minh TLS an toàn;
- **không** giữ `-k` trong script hoặc hướng dẫn production như biện pháp chữa lỗi.

Nếu đã biết cert đúng nhưng client không tin CA, giải pháp là thiết lập chuỗi CA/trust hợp lệ, không phải bỏ verification.

### 9.4. HTTP Host khác TLS SNI

Ví dụ gửi HTTP Host khác nhưng URL vẫn là `app.lab.test`:

```bash
curl --noproxy '*' -i \
  --cacert /etc/nginx/tls-lab/app.crt \
  --resolve 'app.lab.test:18443:127.0.0.1' \
  -H 'Host: admin.lab.test' \
  'https://app.lab.test:18443/health'
```

TLS SNI/certificate verification vẫn gắn với hostname trong URL là `app.lab.test`, còn HTTP Host đã bị thay thành `admin.lab.test`. Tùy cách Nginx chọn virtual host và cấu hình an toàn, HTTP response có thể chịu ảnh hưởng của Host khác. Phép thử này cho thấy **Host header không phải là SNI**. Không dùng kỹ thuật “đổi Host” để lách kiểm tra danh tính TLS.

## 10. Xem chứng thư thực sự bằng openssl s_client

Curl thuận tiện để kiểm tra request hoàn chỉnh. `openssl s_client` giúp nhìn riêng vào **TLS handshake**, SNI và chứng thư được server trình.

### 10.1. Gửi SNI app

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -verify_hostname app.lab.test \
  -CAfile /etc/nginx/tls-lab/app.crt \
  -verify_return_error < /dev/null
```

Ý nghĩa:

- `-connect` chọn IP:port.
- `-servername` gửi SNI cho Nginx.
- `-verify_hostname` xác minh hostname của chứng thư.
- `-CAfile` tin cậy chứng thư tự ký trong lab.
- `-verify_return_error` khiến lỗi xác minh TLS được xử lý nghiêm ngặt hơn.

Khi chạy thành công, kiểm tra phần certificate chain và thông báo xác minh, thường có `Verify return code: 0 (ok)`. Đừng dựa chỉ vào việc TCP socket mở để khẳng định TLS xác thực thành công.

### 10.2. Gửi SNI admin

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername admin.lab.test \
  -verify_hostname admin.lab.test \
  -CAfile /etc/nginx/tls-lab/admin.crt \
  -verify_return_error < /dev/null
```

Nếu dùng `-CAfile app.crt` cho admin, việc xác minh có thể thất bại vì hai chứng thư tự ký khác nhau. Nếu dùng `-verify_hostname app.lab.test` trong request admin, phải xem mismatch theo đúng chứng thư được chọn.

### 10.3. Xem SAN của chứng thư đang được Nginx trình

```bash
openssl s_client -connect 127.0.0.1:18443 \
  -servername admin.lab.test < /dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -ext subjectAltName
```

Mong đợi thấy subject/SAN của `admin.lab.test`. Đây là chứng thư **đang phục vụ trên socket**, không chỉ là file chứng thư nằm trên đĩa.

### 10.4. Client không gửi SNI

```bash
openssl s_client -connect 127.0.0.1:18443 \
  < /dev/null 2>/dev/null |
  openssl x509 -noout -subject -ext subjectAltName
```

Kỳ vọng Nginx trình chứng thư **app**, vì app là `default_server` trên listener 18443. Nếu client yêu cầu một hostname khác chưa được SAN bao phủ, nó không được mặc nhiên coi chứng thư default là hợp lệ.

Một phép thử không có SNI và một phép thử dùng đúng SNI giúp nhận ra vì sao IP chung vẫn phục vụ nhiều chứng thư mà không cần nhiều cổng 443.

## 11. Cấu hình production: fullchain, tên miền và cổng 443

Trong môi trường có DNS và chứng thư CA hợp lệ cho `app.example.com`, cấu trúc cơ bản là:

```nginx
server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    location = /health {
        default_type text/plain;
        return 200 "healthy\n";
    }

    location / {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Đây vẫn là một mẫu cần điều chỉnh theo môi trường, không nên copy nguyên lên Internet nếu chưa có chứng thư/khóa, backend, firewall, IPv6 và chính sách truy cập thích hợp.

Những điểm quan trọng:

- `listen 443 ssl;` bật TLS trên listener.
- `listen [::]:443 ssl;` bổ sung IPv6; chỉ dùng khi hệ thống có IPv6 và mong muốn mở listener đó.
- `default_server` cần phù hợp với thiết kế nhiều virtual host trên cùng địa chỉ/cổng.
- `ssl_certificate` trỏ tới file **fullchain** do nhà cung cấp chứng thư hoặc ACME client cấp, theo định dạng Nginx chấp nhận.
- `ssl_certificate_key` phải là khóa riêng tương ứng.
- `server_name` phải phù hợp các tên miền nằm trong SAN chứng thư.
- Nếu dùng HTTPS cho một hostname khác cũng ở cổng 443, khai báo một virtual host riêng có chứng thư phù hợp hoặc sử dụng một chứng thư SAN dùng chung theo thiết kế.

### 11.1. Chuyển HTTP sang HTTPS ở cổng 80

Có thể thêm một virtual host HTTP để chuyển hướng:

```nginx
server {
    listen 80;
    server_name app.example.com;

    return 308 https://app.example.com$request_uri;
}
```

`308` là chuyển hướng vĩnh viễn, giữ method/body theo quy tắc HTTP. Một số hệ thống chọn 301 tùy yêu cầu tương thích; nên cân nhắc hành vi client cũ và endpoint API.

Dùng hostname đích **cố định, được quản lý** thay vì phản chiếu mọi giá trị `Host` không tin cậy thành địa chỉ chuyển hướng. Lưu ý: chuyển hướng HTTP sang HTTPS **không sửa** việc thiếu chứng thư, SAN sai hay chuỗi CA không được tin cậy.

Khi dùng ACME HTTP-01 challenge để cấp chứng thư, cần bảo đảm route challenge và cấu hình redirect phù hợp với công cụ ACME; không đổi HTTP route production bừa bãi rồi làm mất khả năng gia hạn.

### 11.2. TLS ở client khác TLS tới backend

Cấu hình:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

mô tả:

```text
Client -- HTTPS/TLS --> Nginx -- HTTP --> Backend
```

Nginx **kết thúc TLS phía client**. Kết nối tới backend ở ví dụ là HTTP thuần trên loopback; cần đánh giá rủi ro theo vị trí backend và mạng tin cậy.

Nếu muốn HTTPS cả phía backend:

```nginx
location / {
    proxy_pass https://backend.internal.example:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/certs/backend-ca.pem;
}
```

Các chỉ thị `proxy_ssl_*` kiểm soát TLS **Nginx → upstream**, khác với `ssl_certificate`/`ssl_certificate_key` của listener **client → Nginx**. Nếu backend không hỗ trợ HTTPS, chỉ đổi `proxy_pass http://...` thành `https://...` sẽ gây lỗi kết nối.

### 11.3. HTTP/2 và chứng thư

HTTP/2 trên Nginx HTTPS cần phiên bản/module thích hợp và thương lượng ALPN với client. Từ Nginx 1.25.1 có chỉ thị `http2 on;` trong HTTP/2 module, thay cho một số cách khai báo HTTP/2 trên tham số `listen` đã được đánh dấu deprecated ở phiên bản mới.

Ví dụ **chỉ trên bản có hỗ trợ**:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    http2 on;
}
```

Đừng thêm `http2 on;` vào bản Nginx cũ rồi giả định hoạt động; kiểm tra `nginx -V`, tài liệu bản cài và `nginx -t`. HTTP/2 không thay thế TLS certificate validation và không phải điều kiện bắt buộc cho một listener HTTPS HTTP/1.1.

## 12. Bảo mật: cài được HTTPS chưa đủ để an toàn

### 12.1. Phiên bản giao thức TLS

Ví dụ hiện đại thường giới hạn ở:

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
```

Lựa chọn này cần tương thích phiên bản Nginx/OpenSSL và chính sách an ninh đang áp dụng. Tránh bật các giao thức cũ chỉ vì một client lỗi thời không kết nối được mà chưa đánh giá rủi ro. Ngược lại, không cấu hình một cipher suite không được build hỗ trợ rồi khiến `nginx -t`/handshake thất bại.

Các lựa chọn cipher, certificate type, curves và session resumption có điều kiện phụ thuộc chính sách bảo mật và thư viện TLS. **Bài này không yêu cầu tự chọn danh sách cipher tùy tiện**; ưu tiên baseline được kiểm duyệt, cập nhật theo Nginx/OpenSSL thật.

### 12.2. HSTS chỉ sau khi HTTPS đã đúng

Có thể đặt trong virtual host HTTPS production:

```nginx
add_header Strict-Transport-Security "max-age=300" always;
```

HSTS hướng dẫn browser tiếp tục dùng HTTPS trong thời gian khai báo. Chỉ bật khi hostname, certificate, redirect và khả năng gia hạn đã được kiểm chứng. Giá trị `max-age=300` ngắn cho quá trình rollout có kiểm soát; sau đó chính sách có thể được nâng theo yêu cầu thực tế.

**Không** vội thêm `includeSubDomains` hoặc `preload` khi chưa chắc mọi tên miền liên quan đều phục vụ HTTPS đúng; browser có thể nhớ chính sách và khiến rollback khó hơn. Header HSTS qua một HTTP response không được trình duyệt tin cậy như khi nhận qua HTTPS hợp lệ.

### 12.3. Private key và vòng đời chứng thư

- Để private key trong secret store hoặc file chỉ người/tiến trình được phép mới đọc.
- Không commit file `.key` vào repository, không in trong build log và không đưa vào image công khai.
- Theo dõi **ngày hết hạn** và thử nghiệm tự động gia hạn trước khi tới hạn.
- Nếu dùng ACME/Let's Encrypt hoặc CA khác, công cụ gia hạn phải cập nhật cả certificate chain và khóa tương ứng theo quy trình.
- Sau khi file chứng thư thay đổi, cần xác nhận Nginx đã **nạp lại** chứng thư mới qua reload/thao tác hỗ trợ tương ứng; chỉ chép file mới vào đĩa không bảo đảm mọi kết nối mới lập tức dùng nó.
- Khi thay khóa hoặc phát hiện khóa lộ, xem xét thu hồi/cấp lại và khắc phục nơi lưu trữ không an toàn.

### 12.4. Không giả định một địa chỉ IP chỉ có một website

SNI cho phép nhiều chứng thư/virtual host chia sẻ IP/cổng. Nhưng một hostname chưa được khai báo hoặc một client rất cũ không hỗ trợ SNI có thể nhận chứng thư mặc định. Với hệ thống nhiều tenant, cần chính sách cho domain không được nhận diện và cách kiểm tra Host/SNI nhằm tránh phục vụ nhầm nội dung.

Không chỉ dựa vào `server_name _;` để coi mọi request lạ đã được chặn: đây chỉ là một tên cấu hình, không phải quy tắc wildcard thần kỳ. Cơ chế lựa chọn mặc định phụ thuộc `listen`/`default_server` và các quy tắc server name matching.

## 13. Chẩn đoán lỗi HTTPS theo từng giai đoạn

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `nginx -t` báo `cannot load certificate` | Đường dẫn sai, PEM sai hoặc không thể đọc file | File thực tế, quyền đọc, định dạng PEM |
| Báo `key values mismatch` | Chứng thư không khớp private key | So sánh public key của cert/key, đường dẫn |
| Báo `permission denied` | Nginx không đọc được key/cert | Quyền file, quyền thư mục cha, SELinux/AppArmor/secret mount |
| `unknown directive` / `no "ssl" parameter` | Cú pháp sai, HTTP SSL module thiếu hoặc phiên bản không hỗ trợ | `nginx -V`, `listen ... ssl`, `nginx -t` |
| Kết nối HTTP trực tiếp vào cổng HTTPS | URL dùng `http://...:18443` thay `https://...:18443` | Kiểm tra scheme và lỗi 400/handshake |
| `curl: (60) SSL certificate problem` | Chứng thư tự ký không được tin cậy, thiếu CA chain hoặc hostname mismatch | `--cacert` lab, CA chain, SAN |
| Chứng thư app xuất hiện khi gọi admin | SNI sai/thiếu, `server_name` không khớp hoặc listener/default sai | `openssl s_client -servername admin...`, `nginx -T` |
| Client nói hostname không khớp | SAN thiếu tên trong URL | `openssl x509 -ext subjectAltName` |
| Chứng thư hết hạn | Không gia hạn/nạp lại chứng thư mới | `openssl x509 -dates`, kiểm tra socket sau reload |
| Browser không tin dù cert còn hạn | Chain thiếu intermediate hoặc root không tin cậy | Fullchain và trust store client |
| Handshake không thống nhất TLS version | Client/server không có phiên bản giao thức chung | `openssl s_client -tls1_2/-tls1_3`, `ssl_protocols` |
| HTTPS vào được nhưng `/api` trả 502 | TLS client-side tốt, HTTP backend hỏng | `proxy_pass`, backend listener, error log |
| Chỉ lỗi khi đi qua CDN/LB | TLS termination hoặc SNI tại nhiều tầng khác nhau | Sơ đồ TLS từng hop, chứng thư từng hop |
| `nginx -t` OK nhưng port không nghe | File chưa được include, Nginx chưa chạy/reload, lỗi bind | `nginx -T`, service status, `ss -lntp` |
| HTTP/2 báo unknown directive | Nginx không có HTTP/2 module hoặc version khác | `nginx -V`, thử không bật HTTP/2 |

### 13.1. Quy trình chẩn đoán từ ngoài vào

1. **DNS/IP/port:** có kết nối được tới đúng địa chỉ/cổng không?
2. **TLS listener:** Nginx có `listen ... ssl` và cặp chứng thư/key hợp lệ không?
3. **SNI/hostname:** client gửi tên gì, Nginx trình chứng thư nào và SAN có khớp không?
4. **Trust/chain:** client có tin CA, chứng thư còn hạn và chain đầy đủ không?
5. **HTTP virtual host:** `server_name` và `location` nào đang trả response?
6. **Upstream (nếu có):** backend dùng HTTP hay HTTPS, có lỗi 502/504 nào không?
7. **Nạp cấu hình:** đã `nginx -t`, reload và kiểm tra socket thực sau reload chưa?

Đừng tìm lỗi `proxy_pass` khi TLS handshake chưa thành công: lúc đó request chưa tới HTTP reverse proxy layer.

### 13.2. Các lệnh nhanh

```bash
# Phiên bản/các module:
nginx -v
nginx -V

# Cấu hình đang nạp:
sudo nginx -t
sudo nginx -T

# Cổng và tiến trình:
sudo ss -lntp

# Kiểm tra file cert:
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -noout -subject -dates -ext subjectAltName

# Log lỗi (đường dẫn thực tế có thể khác):
sudo tail -n 100 /var/log/nginx/error.log
```

Không chia sẻ nguyên output `nginx -T` nếu cấu hình chứa bí mật, header xác thực hoặc thông tin mạng nội bộ.

## 14. Bài thực hành nâng cao

### Bài 1 — Virtual host nào trình chứng thư nào?

Chạy cấu hình lab ở mục 7. Với cùng IP/cổng `127.0.0.1:18443`:

1. Gọi `app.lab.test` bằng `curl --resolve --cacert app.crt`.
2. Gọi `admin.lab.test` bằng `curl --resolve --cacert admin.crt`.
3. Dùng `openssl s_client -servername` để quan sát SAN chứng thư từng host.
4. Bỏ SNI và quan sát chứng thư mặc định.
5. Giải thích vì sao server có thể chọn hai chứng thư mà không cần hai IP.

### Bài 2 — Sửa lỗi SAN không khớp

Trong lab, tạo một hostname khác như `other.lab.test` trỏ tới cùng listener nhưng **không nằm trong SAN** của chứng thư được trình. Dùng curl vẫn bật certificate verification. Ghi thông báo lỗi tên miền.

Giải thích vì sao thêm `server_name other.lab.test;` nhưng không cấp lại/đổi chứng thư có SAN đúng **không** tự chữa mismatch.

### Bài 3 — So sánh chứng thư tự ký và chứng thư CA

Gọi `app.lab.test` không có `--cacert`, sau đó có `--cacert app.crt`. Đối chiếu:

- tính hợp lệ của hostname trong SAN;
- chữ ký tự ký và nguồn tin cậy;
- response 200 chỉ xuất hiện sau khi TLS verification thành công;
- vì sao `-k` là công cụ chẩn đoán, không phải giải pháp production.

### Bài 4 — Cố tình đặt sai khóa

Trên lab riêng, tạm đổi:

```nginx
ssl_certificate     /etc/nginx/tls-lab/app.crt;
ssl_certificate_key /etc/nginx/tls-lab/admin.key;
```

Chạy **`sudo nginx -t`** và ghi lại lỗi mismatch; **không reload** cấu hình sai. Khôi phục `app.key`, kiểm tra lại rồi mới reload.

Bài tập chứng minh Nginx cần private key **tương ứng** chứng thư, không phải một file key bất kỳ.

### Bài 5 — Listener, HTTP và HTTPS

So sánh:

```nginx
# Listener HTTP thuần, ví dụ trên cổng 18080.
listen 127.0.0.1:18080;

# Listener HTTPS, ví dụ trên cổng 18443.
listen 127.0.0.1:18443 ssl;
```

Gửi đúng scheme/port cho từng listener. Ghi lại điều gì xảy ra nếu dùng `http://` vào port HTTPS hoặc `https://` vào port HTTP. Giải thích vì sao tên cổng không làm tự động bật TLS; chính cấu hình listener quyết định giao thức.

### Bài 6 — HTTPS ở gateway, HTTP ở backend

Giả sử ứng dụng HTTP chạy ở `127.0.0.1:3000`. Thay location app bằng:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Thử request từ `https://app.lab.test:18443/api/health`. Backend phải thực sự có endpoint phù hợp. Nếu backend nhận `X-Forwarded-Proto: https`, điều đó phản ánh kết nối phía client **đến Nginx** là HTTPS, không chứng minh đường **Nginx → backend** đã được TLS mã hóa.

Không tin tưởng vô điều kiện bất kỳ `X-Forwarded-*` do client gửi; ứng dụng cần mô hình proxy tin cậy.

### Bài 7 — Chuẩn bị checklist triển khai production

Thiết kế cho hai hostname `app.example.com` và `admin.example.com`:

- Chọn địa chỉ IP:443 và virtual host mặc định.
- Chọn chứng thư riêng hoặc chung, liệt kê SAN cần có.
- Xác định nơi lưu fullchain và private key, quyền file, cách gia hạn.
- Xác định listener IPv4/IPv6, firewall, TLS policy và HTTP → HTTPS redirect.
- Chuẩn bị phép kiểm thử SNI, chain, hostname, ngày hết hạn.
- Xác định backend HTTP hay HTTPS và chính sách TLS cho từng hop.
- Chuẩn bị rollback và giám sát lỗi handshake sau triển khai.

**Không** chấp nhận tiêu chí “truy cập bằng `curl -k` được 200” làm bằng chứng website HTTPS production đã an toàn.

## 15. Ma trận nghiệm thu

| Kiểm tra | Bằng chứng đạt |
| --- | --- |
| Có listener HTTPS | `listen ... ssl` ở cổng đúng, kiểm tra bằng `ss` và curl HTTPS |
| Có certificate và private key | `ssl_certificate`/`ssl_certificate_key` trỏ file tồn tại và khớp |
| Chọn đúng vhost | SNI app nhận chứng thư app, SNI admin nhận chứng thư admin |
| SAN phù hợp URL | Xác minh hostname thành công, không cần `-k` |
| Chứng thư lab không tin mặc định | Curl thất bại khi không `--cacert`; thành công khi tin cậy cert lab |
| Default server đúng | Khi thiếu SNI, kiểm tra chứng thư mặc định theo cấu hình |
| Nginx syntax | `nginx -t` PASS |
| Reverse proxy nếu có | TLS client-side và đường upstream được phân biệt rõ |
| Bảo mật | Private key không công khai, chain/fullchain và ngày hết hạn được kiểm tra |
| Vận hành | Có hướng dẫn reload, test sau reload và cách khoanh vùng lỗi |
| Giải thích | Phân biệt DNS, SNI, HTTP Host, `server_name` và `location` |

Khi hoàn thành, người học phải có thể giải thích **vì sao một listener HTTPS có thể phục vụ nhiều virtual host với chứng thư khác nhau**, và có thể chỉ ra chứng thư thực Nginx đang trình cho từng hostname bằng phép kiểm thử xác minh TLS thay vì suy đoán từ tên file.

## 16. Tài liệu tham khảo

- [NGINX HTTP SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): `ssl_certificate`, `ssl_certificate_key`, `ssl_protocols` và các chỉ thị TLS.
- [NGINX: Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): cấu hình chứng thư, nhiều server HTTPS và SNI.
- [NGINX HTTP Core Module — listen](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen): `listen`, `ssl` và `default_server`.
- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): lựa chọn virtual host và request processing.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` và HTTPS tới upstream bằng `proxy_ssl_*`.
- [OpenSSL req manual](https://docs.openssl.org/master/man1/openssl-req/): tạo CSR/chứng thư tự ký với SAN trong lab.
- [OpenSSL s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/): kết nối TLS, SNI và kiểm tra certificate chain.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `--cacert`, `-i` và `--insecure`.
