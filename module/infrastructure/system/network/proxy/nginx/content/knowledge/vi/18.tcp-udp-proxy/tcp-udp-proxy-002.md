# Kiểm tra và nạp mô-đun stream trước khi cấu hình

## 1. Vì sao cần kiểm tra stream module trước?

Nginx thường được dùng làm web server hoặc reverse proxy HTTP. Khi cần chuyển tiếp những giao thức không phải HTTP, ví dụ TCP thuần hoặc UDP, Nginx cần **Stream module**.

Cần phân biệt hai trường hợp:

- **HTTP reverse proxy:** Nginx hiểu request line, header, URI, status và xử lý bằng `server`, `location`, `proxy_set_header`.
- **TCP/UDP proxy ở tầng transport:** Nginx chuyển tiếp luồng TCP hoặc datagram UDP giữa client và backend. Nó không xử lý URI hay HTTP header theo cách của HTTP module.

Stream module cung cấp ngữ cảnh `stream { ... }`, upstream cho TCP/UDP và các directive như `listen`, `proxy_pass`, `proxy_connect_timeout`, `proxy_timeout`. Tuy nhiên, module này **không phải lúc nào cũng được biên dịch hoặc nạp sẵn** trong bản Nginx đang chạy.

Nếu viết một khối `stream` khi module chưa có, `nginx -t` có thể báo:

```text
unknown directive "stream"
```

Đây thường là dấu hiệu Stream module chưa được nạp hoặc binary không có module đó. Cần xác định bản binary đang chạy, cách module được cung cấp và vị trí nạp module trước khi thêm cấu hình TCP/UDP.

Bài thuộc chương **Proxy TCP/UDP** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP proxy với TCP/UDP proxy của Stream module.
2. Kiểm tra phiên bản, tham số build và đường dẫn module của Nginx đang chạy.
3. Nhận biết Stream module được biên dịch tĩnh hay cung cấp dưới dạng dynamic module.
4. Cài đúng gói module theo repository và phiên bản Nginx của hệ thống.
5. Nạp module bằng `load_module` đúng ngữ cảnh main.
6. Đặt khối `stream` đúng cấp cấu hình, ngang hàng với `http`.
7. Kiểm tra cấu hình bằng `nginx -t` trước khi reload.
8. Nhận diện lỗi thiếu module, sai đường dẫn, ABI không tương thích và sai context.
9. Tạo cấu hình stream tối thiểu để chuyển tiếp TCP và UDP.

## 2. Stream module làm gì và khác HTTP module ở đâu?

Nginx có thể nhận kết nối HTTP ở tầng ứng dụng hoặc chuyển tiếp TCP/UDP ở tầng transport:

```text
HTTP reverse proxy
Client -- HTTP request --> Nginx http{} -- HTTP request --> Web app
                              │
                              ├─ server_name
                              ├─ location /api/
                              ├─ proxy_set_header
                              └─ proxy_read_timeout

Stream proxy
Client -- TCP/UDP data --> Nginx stream{} -- TCP/UDP data --> Service
                              │
                              ├─ listen
                              ├─ upstream
                              ├─ proxy_pass
                              └─ proxy_timeout
```

| Đặc điểm | HTTP module | Stream module |
|---|---|---|
| Lớp giao thức chính | HTTP application layer | TCP/UDP transport layer |
| Khối cấu hình | `http { ... }` | `stream { ... }` |
| Định tuyến phổ biến | `server_name`, `location`, URI | Địa chỉ/cổng và một số metadata preread |
| Chuyển tiếp | `proxy_pass http://...` hoặc `https://...` | `proxy_pass backend_name;` |
| Header HTTP | Có thể đọc và sửa | Không xử lý header HTTP như HTTP proxy |
| Routing theo URI | Có | Không theo cơ chế location HTTP |
| TCP service thuần | Không phải mục đích của HTTP proxy | Có |
| UDP service | Không phải mục đích của HTTP proxy | Có |

Ví dụ, nếu Nginx nhận request `GET /orders` rồi chuyển tới ứng dụng HTTP, dùng HTTP module. Nếu Nginx chuyển tiếp kết nối TCP tới PostgreSQL, SSH hoặc một dịch vụ TCP riêng, Stream module phù hợp hơn. Nếu cần proxy DNS qua UDP, Stream module cũng có thể đảm nhiệm.

**Không cần Stream module cho mọi cấu hình `proxy_pass`.** `proxy_pass http://app;` trong `location` là chức năng HTTP proxy module. Stream module cần thiết khi cấu hình một khối `stream` để proxy TCP/UDP.

### 2.1. Stream không phải HTTP server thứ hai

Trong `stream`, một `server` thường khai báo cổng lắng nghe và backend đích:

```nginx
stream {
    upstream tcp_service {
        server 127.0.0.1:9000;
    }

    server {
        listen 9001;
        proxy_pass tcp_service;
    }
}
```

Không đặt `location /...`, `server_name` hoặc `proxy_set_header` vào server block stream. Các directive đó thuộc ngữ cảnh HTTP. Cấu hình stream làm việc với kết nối TCP/UDP và dữ liệu transport.

## 3. Kiểm tra đúng Nginx binary trước khi kiểm tra module

Một máy có thể cài nhiều bản Nginx: bản từ repository hệ điều hành, bản từ repository chính thức Nginx, hoặc bản tự biên dịch. Lệnh `nginx` trong PATH chưa chắc là binary mà service đang chạy.

Trước tiên, kiểm tra binary và phiên bản:

```bash
which nginx
nginx -v
nginx -V 2>&1
```

- `which nginx` cho biết đường dẫn binary được shell tìm thấy trên Linux.
- `nginx -v` in phiên bản.
- `nginx -V` in phiên bản cùng tham số configure/build; đầu ra chi tiết thường được ghi vào stderr nên ví dụ chuyển hướng `2>&1` để đọc chung.

Trên hệ thống dùng systemd, có thể xem service đang gọi binary/cấu hình nào:

```bash
systemctl show nginx -p ExecStart
systemctl status nginx
```

Tên service và cách khởi chạy có thể khác theo bản cài. Nếu Nginx chạy trong container, hãy kiểm tra binary và file cấu hình **bên trong đúng container**, không chỉ binary trên host.

### 3.1. Tìm dấu hiệu Stream module trong configure arguments

Trong kết quả `nginx -V`, chú ý:

```text
--with-stream
--with-stream=dynamic
--modules-path=/usr/lib/nginx/modules
```

Hai cách build Stream module chính:

| Configure argument | Ý nghĩa |
|---|---|
| `--with-stream` | Biên dịch Stream module vào Nginx binary (static) |
| `--with-stream=dynamic` | Biên dịch Stream module thành dynamic module, thường là file `ngx_stream_module.so` |
| Không có tùy chọn stream | Binary có thể không có Stream module; vẫn cần kiểm tra cách package/vendor cung cấp module riêng |

Nếu module được biên dịch tĩnh, Nginx đã có khả năng hiểu `stream` và **không cần `load_module`** cho module đó. Nếu module là dynamic, cần file shared object phù hợp và phải nạp module trước khi dùng directive `stream`.

**Đừng chỉ dựa vào một dòng configure argument.** Một số nhà cung cấp đóng gói module dynamic riêng; cần kiểm tra thêm package đã cài, file module, file cấu hình nạp module và binary thực tế của service.

### 3.2. modules-path là gì?

Tham số `--modules-path` cho biết thư mục module dynamic theo build. Ví dụ:

```text
--modules-path=/usr/lib/nginx/modules
```

Một bản phân phối khác có thể dùng `/usr/lib64/nginx/modules` hoặc vị trí khác. Không sao chép một đường dẫn từ máy khác nếu chưa kiểm tra trên máy hiện tại.

Có thể xem cấu hình Nginx được nạp:

```bash
sudo nginx -T
```

`nginx -T` kiểm tra và in toàn bộ cấu hình Nginx đọc được, bao gồm file include và các dòng `load_module` nếu có. Nó giúp tìm xem package đã tự nạp module qua file include hay chưa. Lệnh này **không thay thế `nginx -V`**: hai lệnh trả lời hai câu hỏi khác nhau.

## 4. Static module và dynamic module

### 4.1. Module biên dịch tĩnh

Nếu Nginx được build với `--with-stream`, Stream module nằm trong binary. Ví dụ cấu hình không cần dòng `load_module`:

```nginx
events {
    worker_connections 1024;
}

http {
    # Cấu hình HTTP hiện có.
}

stream {
    # Cấu hình TCP/UDP.
}
```

Khi đó, thêm `load_module modules/ngx_stream_module.so;` một cách không cần thiết có thể dẫn đến lỗi nạp module trùng hoặc lỗi module không tồn tại. Hãy kiểm tra trạng thái build trước khi thêm.

### 4.2. Module biên dịch động

Nếu module được build với `--with-stream=dynamic`, Nginx tạo file dynamic module, thường có tên `ngx_stream_module.so`.

Nginx phải nạp module đó bằng directive `load_module` trước khi dùng khối `stream`:

```nginx
load_module modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

http {
    # Cấu hình HTTP hiện có.
}

stream {
    # Cấu hình TCP/UDP.
}
```

Directive `load_module` thuộc **main context** (ngữ cảnh cấp cao nhất), không đặt trong `http`, `server`, `location` hoặc bên trong `stream`.

Đường dẫn tương đối như `modules/ngx_stream_module.so` được phân giải theo prefix của Nginx. Nếu không chắc prefix/modules path, dùng đường dẫn tuyệt đối mà package cài đặt cung cấp, hoặc kiểm tra `--prefix` và `--modules-path` trong `nginx -V`.

### 4.3. Package có thể tự nạp module

Nhiều bản phân phối đóng gói dynamic module thành gói riêng và tạo file cấu hình tự động nạp module. Trên một số hệ Debian/Ubuntu, tên gói có thể là `libnginx-mod-stream`; ở repository hoặc hệ điều hành khác, tên có thể là `nginx-mod-stream`, `nginx-module-stream` hoặc tên vendor riêng.

Các lệnh tìm gói tham khảo:

```bash
# Debian/Ubuntu:
apt-cache search nginx | grep -i stream

# RHEL/Rocky/Alma hoặc hệ dùng DNF:
dnf search nginx | grep -i stream
```

Tên gói, repository và phiên bản phụ thuộc nguồn cài Nginx. Hãy cài module từ **cùng repository/vendor và nhánh phiên bản** với binary đang chạy. Tránh tải file `.so` bất kỳ từ Internet rồi chép vào thư mục module.

Sau khi cài, kiểm tra các file cấu hình module-enabled:

```bash
sudo nginx -T 2>&1 | grep -nE 'load_module|modules-enabled|stream'
```

Nếu package đã thêm `load_module` và file main config đã include file đó, không khai báo nạp lại lần thứ hai.

## 5. Nạp dynamic module đúng ngữ cảnh

### 5.1. Cấu trúc nginx.conf tổng quát

Một file cấu hình Nginx điển hình có các ngữ cảnh cấp cao nhất như `events`, `http` và `stream`. `load_module` cũng nằm ở cấp cao nhất:

```nginx
# Main context:
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {
    worker_connections 2048;
}

http {
    # HTTP servers, locations, upstream HTTP...
}

stream {
    # TCP/UDP servers và upstream stream...
}
```

Đường dẫn trong ví dụ chỉ minh họa. Thay bằng vị trí file module thật trên máy.

Nếu module được package tự động include, file chính có thể trông như sau:

```nginx
# Main context:
include /etc/nginx/modules-enabled/*.conf;

events {
    worker_connections 2048;
}

http {
    # ...
}
```

Một file trong `modules-enabled` có thể chứa:

```nginx
load_module modules/ngx_stream_module.so;
```

Điều quan trọng là lệnh include này phải được đặt ở **main context**. Nếu nó nằm trong `http`, nội dung file include không thể dùng `load_module` đúng ngữ cảnh.

### 5.2. Không nạp module hai lần

Các lỗi thường gặp:

- Tự thêm `load_module` dù package đã tạo file nạp module.
- Khai báo hai đường dẫn khác nhau nhưng cùng trỏ tới một module.
- Nạp module tĩnh rồi cố nạp thêm bản dynamic cùng module.
- Include file module-enabled hai lần.

Nginx có thể báo lỗi tương tự:

```text
module "ngx_stream_module" is already loaded
```

Cách sửa là tìm tất cả vị trí nạp module trong cấu hình được include và giữ lại **một cơ chế nạp phù hợp** với cách module được cung cấp. Không xóa hàng loạt file package-managed khi chưa biết vai trò của chúng.

### 5.3. Module phải tương thích với binary

Dynamic module không phải một file plugin tùy ý. Nó phải được build tương thích với phiên bản và build configuration của Nginx đang chạy. Nếu module đến từ package khác repository hoặc một binary Nginx khác, có thể gặp lỗi symbol/ABI khi nạp.

Các dấu hiệu:

```text
dlopen() ".../ngx_stream_module.so" failed
undefined symbol: ...
module is not binary compatible
```

Khi gặp lỗi này:

1. Xác nhận binary Nginx mà service đang dùng.
2. Xác nhận phiên bản và vendor/package của binary.
3. Xác nhận module package cùng nguồn và phiên bản tương thích.
4. Xác nhận đường dẫn, quyền đọc file và dependency hệ thống.
5. Cài lại đúng module package từ repository phù hợp nếu cần.

Không giải quyết bằng cách đổi tên file .so hoặc copy module của phiên bản khác.

## 6. Đặt stream block ở đâu?

`stream` là một ngữ cảnh cấp cao nhất, cùng cấp với `http` và `events`:

```nginx
events {
    worker_connections 2048;
}

http {
    server {
        listen 80;
        server_name web.example.test;

        location / {
            return 200 "HTTP module\n";
        }
    }
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 9001;
        proxy_pass tcp_backend;
    }
}
```

Không đặt `stream` bên trong `http` hoặc bên trong `server` HTTP. Nếu làm vậy, Nginx có thể báo:

```text
"stream" directive is not allowed here
```

Tương tự, nếu `stream` chưa được nạp, Nginx có thể báo `unknown directive "stream"` ngay cả khi block được đặt đúng vị trí.

### 6.1. Include file stream riêng

Có thể tổ chức cấu hình stream thành file riêng:

```nginx
stream {
    include /etc/nginx/stream-conf.d/*.conf;
}
```

Các file trong thư mục được include phải chứa directive hợp lệ bên trong ngữ cảnh stream, ví dụ `upstream` và `server`, không bọc thêm một khối `stream` nữa.

Ví dụ file `/etc/nginx/stream-conf.d/tcp-proxy.conf`:

```nginx
upstream app_tcp {
    server 127.0.0.1:9000;
}

server {
    listen 9001;
    proxy_pass app_tcp;
}
```

Cách tách file giúp quản lý nhiều dịch vụ TCP/UDP dễ hơn, nhưng chỉ thực hiện khi main config thực sự include thư mục đó. Không giả định mọi package đều tạo sẵn thư mục `stream-conf.d`.

## 7. Kiểm tra cấu hình và kích hoạt an toàn

Sau khi module được nạp và cấu hình stream được thêm, hãy kiểm tra theo thứ tự:

### Bước 1 — Kiểm tra phiên bản/build

```bash
nginx -V 2>&1
```

Xác nhận phiên bản, configure arguments, modules path và binary đang dùng.

### Bước 2 — Kiểm tra cấu hình được include

```bash
sudo nginx -T
```

Tìm `load_module`, file include và khối `stream`. Chú ý output có thể chứa thông tin nội bộ; không đăng nguyên văn lên nơi công khai.

### Bước 3 — Kiểm tra cú pháp và khả năng nạp module

```bash
sudo nginx -t
```

`nginx -t` kiểm tra cấu hình và nạp dynamic module được khai báo. Nếu module không tồn tại, không tương thích hoặc directive sai context, lệnh phải báo lỗi. Lệnh này không kiểm tra backend đã mở cổng hoặc service có trả dữ liệu đúng hay không.

### Bước 4 — Reload sau khi test thành công

```bash
sudo systemctl reload nginx
```

Hoặc dùng `sudo nginx -s reload` theo cách quản lý tiến trình hiện tại. Chỉ reload sau khi `nginx -t` thành công. Nếu service không dùng systemd, dùng cơ chế reload phù hợp với cách cài.

### Bước 5 — Xác minh listener

```bash
sudo ss -lntup
```

Tìm cổng TCP/UDP mà stream server khai báo. Nếu không thấy listener, kiểm tra cấu hình được nạp, quyền bind port, xung đột cổng và log service.

### Bước 6 — Kiểm thử giao thức thực tế

Dùng client phù hợp: `nc`/`socat` cho TCP, `nc -u`/`socat` cho UDP, hoặc client chuyên biệt của dịch vụ. Một cấu hình pass syntax không chứng minh backend xử lý đúng protocol.

## 8. Cấu hình stream TCP tối thiểu sau khi module đã sẵn sàng

Ví dụ proxy một dịch vụ TCP từ cổng 19001 đến backend 19000:

```nginx
stream {
    upstream tcp_echo_pool {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:19001;
        proxy_pass tcp_echo_pool;

        proxy_connect_timeout 3s;
        proxy_timeout 30s;
    }
}
```

Giải thích:

- `upstream tcp_echo_pool` đặt tên nhóm backend TCP.
- `server 127.0.0.1:19000` là địa chỉ dịch vụ đích.
- `listen 127.0.0.1:19001` mở cổng nhận TCP ở loopback.
- `proxy_pass tcp_echo_pool` chuyển tiếp kết nối tới nhóm.
- `proxy_connect_timeout` giới hạn thời gian thiết lập kết nối upstream.
- `proxy_timeout` giới hạn khoảng thời gian giữa các lần đọc/ghi liên tiếp trong phiên stream; không phải deadline tổng cố định của một kết nối.

Trong Stream module, `proxy_pass` nhận tên upstream hoặc địa chỉ đích, không dùng scheme `http://`. Cấu hình này không đọc HTTP path hoặc header.

### 8.1. TCP load balancing

Có thể thêm nhiều backend:

```nginx
stream {
    upstream tcp_app_pool {
        least_conn;
        server 10.0.0.11:9000;
        server 10.0.0.12:9000;
        server 10.0.0.13:9000;
    }

    server {
        listen 9001;
        proxy_pass tcp_app_pool;
    }
}
```

Một kết nối TCP được gắn với một peer backend trong suốt phiên kết nối. Nginx không phân phối từng byte hoặc từng message trong cùng một kết nối sang backend khác. Khi client tạo kết nối TCP mới, Nginx mới chọn peer mới.

## 9. Cấu hình stream UDP tối thiểu

UDP không thiết lập kết nối TCP. Stream module vẫn duy trì một phiên proxy logic dựa trên thông tin client/endpoint để ghép datagram request với phản hồi upstream trong khoảng thời gian cấu hình.

Ví dụ chuyển tiếp UDP từ cổng 19054 tới dịch vụ test backend ở cổng 19053:

```nginx
stream {
    upstream udp_backend {
        server 127.0.0.1:19053;
    }

    server {
        listen 127.0.0.1:19054 udp;
        proxy_pass udp_backend;

        proxy_timeout 5s;
    }
}
```

Từ khóa `udp` trong `listen` là bắt buộc để Nginx mở socket UDP. Nếu bỏ `udp`, listener mặc định là TCP.

### 9.1. UDP session và timeout

Do UDP không có handshake TCP, Nginx phải quản lý trạng thái phiên proxy trong một khoảng thời gian. `proxy_timeout` trong stream kiểm soát khoảng thời gian giữa các lần đọc/ghi; khi không có hoạt động phù hợp trong thời gian đó, phiên có thể bị đóng.

Với DNS, ứng dụng game hoặc telemetry, timeout cần dựa vào nhịp datagram và thời gian phản hồi mong đợi. Đặt quá ngắn có thể đóng phiên trước phản hồi; đặt quá dài có thể giữ trạng thái và tài nguyên không cần thiết.

### 9.2. DNS dùng cả TCP và UDP

DNS thường sử dụng UDP cho truy vấn thông thường và TCP trong một số tình huống như response lớn hoặc zone transfer. Có thể cấu hình listener TCP và UDP cùng một port:

```nginx
stream {
    upstream dns_backend {
        server 10.0.0.53:53;
    }

    server {
        listen 53 udp;
        proxy_pass dns_backend;
        proxy_timeout 5s;
    }

    server {
        listen 53;
        proxy_pass dns_backend;
        proxy_timeout 30s;
    }
}
```

Hai listener sử dụng hai transport khác nhau dù cùng số port. Cần bảo đảm Nginx có quyền bind port 53 và không có DNS service khác chiếm các socket tương ứng. Trong production, xem xét giới hạn truy cập, capacity, logging và khả năng chịu lỗi của DNS backend.

## 10. Các module stream mở rộng không tự động có sẵn

Stream core module cung cấp proxy TCP/UDP. Một số tính năng TLS bổ sung cần module tương ứng:

| Module | Mục đích | Configure option thường gặp |
|---|---|---|
| `ngx_stream_ssl_module` | TLS termination cho kết nối stream và các directive SSL stream | `--with-stream_ssl_module` |
| `ngx_stream_ssl_preread_module` | Đọc một số thông tin TLS ClientHello như SNI mà không kết thúc TLS | `--with-stream_ssl_preread_module` |
| `ngx_stream_realip_module` | Thay đổi địa chỉ client theo header/protocol tin cậy trong stream | `--with-stream_realip_module` |

Không suy luận rằng nạp `ngx_stream_module.so` đồng nghĩa tất cả module mở rộng trên đã được build. Package/vendor có thể đóng gói các capability khác nhau; kiểm tra tài liệu và build options tương ứng.

### 10.1. TLS termination trong stream

Nếu có Stream SSL module, Nginx có thể nhận TLS ở listener stream:

```nginx
stream {
    server {
        listen 8443 ssl;

        ssl_certificate     /etc/nginx/tls/service.crt;
        ssl_certificate_key /etc/nginx/tls/service.key;

        proxy_pass 127.0.0.1:9000;
    }
}
```

Đây là TCP proxy có kết thúc TLS ở Nginx rồi chuyển tiếp dữ liệu tới backend. Nó khác HTTP TLS termination vì Nginx không xử lý URI/header HTTP trong stream context.

### 10.2. TLS preread và định tuyến theo SNI

Nếu có Stream SSL preread module, Nginx có thể đọc SNI trong ClientHello để chọn backend mà không giải mã TLS:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app-a.example.test app_a;
        app-b.example.test app_b;
        default             fallback;
    }

    upstream app_a {
        server 10.0.0.11:443;
    }

    upstream app_b {
        server 10.0.0.12:443;
    }

    upstream fallback {
        server 10.0.0.13:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

Cấu hình này chỉ đọc metadata ClientHello và chuyển tiếp TCP/TLS nguyên vẹn. Nginx không xác minh certificate server của backend theo mô hình HTTP proxy trong ví dụ này; client TLS kết nối trực tiếp tới backend cuối cùng. Đây là tính năng mở rộng, không phải điều kiện cần để proxy TCP/UDP cơ bản.

## 11. Lỗi thường gặp khi kiểm tra và nạp stream module

| Thông báo/triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `unknown directive "stream"` | Stream module chưa được build/nạp hoặc đang chạy binary khác | Kiểm tra `nginx -V`, package, `load_module` và binary service |
| `"stream" directive is not allowed here` | Đặt `stream` trong `http` hoặc `server` | Chuyển `stream` về main context, ngang hàng `http` |
| `unknown directive "load_module"` | Binary quá cũ hoặc build không hỗ trợ dynamic module loading | Kiểm tra phiên bản/build; dùng package/build phù hợp |
| `dlopen() ... cannot open shared object file` | Sai path, package chưa cài hoặc quyền đọc thiếu | Kiểm tra modules path, file và quyền |
| `undefined symbol` | Module không tương thích binary/ABI hoặc thiếu dependency | Dùng module cùng vendor/version/build |
| `module ... is already loaded` | Package đã nạp module và cấu hình nạp lần nữa | Tìm include/duplicate load_module, giữ một cơ chế |
| `unknown directive "proxy_pass"` trong stream | Sai context hoặc thiếu Stream proxy module/build không đúng | Xác nhận block stream và module package |
| `listen ... udp` không bind được | Cổng đã có service khác hoặc thiếu quyền | Kiểm tra `ss -lntup`, port và quyền |
| `nginx -t` thành công nhưng kết nối thất bại | Backend không chạy, firewall hoặc giao thức sai | Test backend trực tiếp và xem error log |
| TCP hoạt động nhưng UDP không | Thiếu `udp`, backend không hỗ trợ UDP hoặc timeout không phù hợp | Kiểm tra listener UDP và datagram path |

### Quy trình chẩn đoán

1. Chạy `which nginx` và `nginx -V` để xác nhận binary/version/build.
2. Kiểm tra module package, file module và modules path.
3. Dùng `nginx -T` để tìm vị trí `load_module`, include và khối `stream`.
4. Chạy `nginx -t`; đọc lỗi đầu tiên và sửa đúng nguyên nhân.
5. Sau khi test đạt, reload Nginx theo service manager.
6. Dùng `ss -lntup` xác nhận TCP/UDP listener.
7. Kiểm thử từ client bằng công cụ đúng protocol và xem error log.
8. Nếu module load lỗi, đối chiếu version/vendor/ABI trước khi sửa cấu hình stream.

**Không sửa cấu hình ứng dụng để chữa lỗi module.** Nếu Nginx chưa hiểu directive `stream`, lỗi nằm ở build/nạp module hoặc context, chưa phải ở backend TCP/UDP.

## 12. Lab: kiểm tra stream module và chạy TCP/UDP proxy loopback

Lab dưới đây giúp kiểm tra module trước, sau đó mới thêm cấu hình stream. Các lệnh là hướng dẫn cho Linux; chưa được thực thi trên môi trường thật trong lúc soạn bài.

### 12.1. Kiểm tra binary

```bash
which nginx
nginx -v
nginx -V 2>&1
sudo nginx -T
```

Xác nhận một trong hai điều kiện:

- Binary có `--with-stream` (static), hoặc
- Có dynamic module stream đúng build, file module tồn tại và được nạp qua `load_module` hoặc cấu hình package-managed.

Nếu chưa có, tra cứu package đúng repository/version của Nginx đang cài rồi cài module tương ứng. Không tiếp tục thêm `stream { ... }` khi module chưa sẵn sàng.

### 12.2. Chuẩn bị backend TCP echo

Mở terminal thứ nhất và chạy một TCP echo server đơn giản bằng `socat`:

```bash
socat -v TCP-LISTEN:19000,bind=127.0.0.1,reuseaddr,fork SYSTEM:'cat'
```

Nếu máy chưa có `socat`, cài công cụ từ repository hệ điều hành hoặc dùng một TCP echo server thử nghiệm tương đương. Backend chỉ bind loopback để giới hạn phạm vi lab.

### 12.3. Cấu hình TCP stream proxy

Đặt khối sau ở main context của Nginx (không đặt trong `http`). Nếu đã có `stream` block, thêm upstream/server vào block hiện có thay vì tạo một khối trùng:

```nginx
stream {
    upstream lab_tcp_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:19001;
        proxy_pass lab_tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 30s;
    }
}
```

Kiểm tra rồi reload:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -lntp | grep -E ':19000|:19001'
```

### 12.4. Kiểm thử TCP

Ở terminal khác:

```bash
printf 'hello over tcp\n' | nc -w 2 127.0.0.1 19001
```

Kỳ vọng backend echo trả lại nội dung. Cú pháp tùy phiên bản `nc`; nếu bản netcat của bạn dùng tùy chọn khác, xem `nc --help` hoặc dùng client TCP tương đương. Có thể kết nối trực tiếp tới 19000 trước để xác nhận backend, rồi mới thử qua 19001.

### 12.5. Chuẩn bị backend UDP echo

Mở terminal khác:

```bash
socat -v UDP-RECVFROM:19053,bind=127.0.0.1,fork SYSTEM:'cat'
```

Lệnh này tạo backend nhận datagram UDP và trả dữ liệu echo trong môi trường lab. Hành vi chi tiết của socat có thể khác theo phiên bản; nếu không nhận được phản hồi, kiểm tra trực tiếp backend trước khi quy lỗi cho Nginx.

### 12.6. Cấu hình UDP stream proxy

Thêm server UDP vào khối `stream` hiện có:

```nginx
upstream lab_udp_backend {
    server 127.0.0.1:19053;
}

server {
    listen 127.0.0.1:19054 udp;
    proxy_pass lab_udp_backend;
    proxy_timeout 5s;
}
```

Kiểm tra và reload lại sau khi thêm cấu hình:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -lunp | grep -E ':19053|:19054'
```

### 12.7. Kiểm thử UDP

Có thể gửi một datagram qua Nginx bằng socat:

```bash
printf 'hello over udp\n' | socat -T2 - UDP:127.0.0.1:19054
```

Nếu client không thấy response, kiểm tra theo thứ tự: backend UDP có echo đúng không, Nginx có listener UDP không, có firewall hoặc port conflict không, và timeout có đủ dài cho phản hồi không. UDP không có handshake nên cần kiểm tra request/response datagram thực tế.

### 12.8. Dọn lab

Dừng hai tiến trình socat bằng `Ctrl+C`. Gỡ riêng cấu hình lab khỏi `stream` block, chạy `nginx -t` và reload khi hợp lệ. Chỉ dừng hoặc xóa các tiến trình/file do bạn tạo cho lab; không sửa/xóa cấu hình production ngoài phạm vi.

## 13. Bài tập tự kiểm tra

### Bài 1 — Khi nào cần stream?

Bạn cần reverse proxy một API HTTP ở đường dẫn `/api/orders`. Có bắt buộc dùng Stream module không?

**Đáp án:** không. HTTP proxy module và `location` xử lý trường hợp này. Stream module dành cho proxy TCP/UDP tầng transport.

### Bài 2 — Nhận biết static module

`nginx -V` có `--with-stream`. Có cần thêm `load_module modules/ngx_stream_module.so;` không?

**Đáp án:** không, nếu đó là binary thực sự đang chạy và Stream module đã được biên dịch tĩnh. Không nạp thêm dynamic module trùng.

### Bài 3 — Nhận biết dynamic module

Build có `--with-stream=dynamic`. Cần làm gì trước khi dùng `stream { ... }`?

**Đáp án:** bảo đảm file module đúng phiên bản/build tồn tại và được nạp bằng `load_module` ở main context hoặc thông qua cấu hình package-managed đã include.

### Bài 4 — Đặt load_module

Có thể đặt `load_module` trong `http` không?

**Đáp án:** không. Directive này thuộc main context, ở cấp cao nhất của cấu hình.

### Bài 5 — Đặt stream

Có thể đặt `stream` bên trong `http` không?

**Đáp án:** không. `stream` và `http` là hai context cấp cao nhất ngang hàng.

### Bài 6 — Vì sao unknown directive?

Nginx báo `unknown directive "stream"`. Hai nhóm nguyên nhân đầu tiên cần kiểm tra?

**Đáp án:** Stream module chưa có/chưa nạp, hoặc Nginx đang chạy binary/cấu hình khác với binary bạn vừa kiểm tra. Cũng cần xác nhận đúng context sau khi module sẵn sàng.

### Bài 7 — TCP hay UDP?

Bạn cần proxy DNS cả truy vấn UDP lẫn TCP. Có thể dùng cùng port 53 không?

**Đáp án:** có, khai báo hai stream server riêng: một `listen 53 udp;` và một `listen 53;` (TCP mặc định), với backend phù hợp.

### Bài 8 — HTTP header trong stream

Có thể dùng `proxy_set_header Host $host;` trong stream server không?

**Đáp án:** không. Đó là directive HTTP proxy. Stream proxy không xử lý HTTP header theo cách này.

### Bài 9 — nginx -t có kiểm tra backend không?

`nginx -t` thành công có chứng minh backend TCP đã lắng nghe và trả dữ liệu đúng không?

**Đáp án:** không. Nó kiểm tra cấu hình và nạp module. Cần dùng công cụ client protocol để kiểm tra kết nối/backend thật.

### Bài 10 — ABI mismatch

Module file tồn tại nhưng Nginx báo `undefined symbol` hoặc không tương thích binary. Nên làm gì?

**Đáp án:** xác minh module package có cùng vendor/version/build với binary service; cài module phù hợp từ repository tương ứng. Không đổi tên file hoặc dùng module từ bản Nginx khác.

## 14. Checklist trước khi viết cấu hình TCP/UDP production

- [ ] Đã xác nhận đúng binary Nginx mà service đang chạy.
- [ ] Đã kiểm tra version và build options bằng `nginx -V`.
- [ ] Đã xác định Stream module static hay dynamic.
- [ ] Nếu dynamic, module package/file đúng phiên bản, vendor và ABI.
- [ ] `load_module` chỉ xuất hiện một lần và nằm ở main context nếu cần.
- [ ] `stream` nằm ngang hàng `http`, không lồng vào HTTP server.
- [ ] Các file include stream được include từ đúng context.
- [ ] TCP listener không có `udp`; UDP listener có `udp` rõ ràng.
- [ ] Backend address/port và firewall đã được kiểm tra.
- [ ] Timeout và giới hạn kết nối phù hợp protocol/workload.
- [ ] Optional stream SSL/SSL preread modules đã được xác nhận nếu dùng.
- [ ] `nginx -t` thành công trước reload.
- [ ] Listener được xác minh bằng `ss` và client test theo đúng protocol.
- [ ] Có logging/monitoring, giới hạn truy cập và quy trình rollback.

## 15. Tổng kết và tài liệu tham khảo

- Stream module cung cấp proxy TCP/UDP ở tầng transport; HTTP proxy module tiếp tục xử lý URI, header và HTTP semantics.
- Module có thể được biên dịch tĩnh với `--with-stream` hoặc dynamic với `--with-stream=dynamic`. Cách cài và tên package phụ thuộc vendor/repository.
- Dynamic module cần được nạp bằng `load_module` ở main context, tương thích với binary đang chạy và không bị nạp hai lần.
- `stream { ... }` là context cấp cao nhất, ngang hàng với `http { ... }`. Các file include phải được nạp từ context tương ứng.
- `nginx -V` kiểm tra build/version; `nginx -T` kiểm tra cấu hình được include; `nginx -t` kiểm tra cú pháp và khả năng nạp module.
- TCP listener dùng `listen` mặc định; UDP listener phải khai báo `udp`. Cần kiểm thử thực tế sau khi reload.
- TLS termination và SNI preread trong stream cần module mở rộng riêng; không mặc định có chỉ vì Stream core module đã được nạp.

Tài liệu chính thức:

- [Nginx — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): context `stream`, listener, upstream và các directive cơ bản.
- [Nginx — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): proxy TCP/UDP, timeout và kết nối upstream.
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html): các tùy chọn build như `--with-stream` và `--with-stream=dynamic`.
- [Nginx — load_module](https://nginx.org/en/docs/ngx_core_module.html#load_module): nạp dynamic module ở main context.
- [Nginx — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html): TLS trong stream.
- [Nginx — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html): đọc SNI/ALPN mà không kết thúc TLS.

Trước khi viết bất kỳ cấu hình TCP/UDP nào, hãy trả lời ba câu hỏi: **Nginx binary đang chạy có Stream module không, module được nạp theo cách nào, và khối stream được đặt đúng context chưa?** Khi ba điều kiện này được xác nhận, việc kiểm thử listener/backend mới có ý nghĩa; nếu thiếu module hoặc sai context, cấu hình proxy phía sau chưa thể hoạt động.
