# Quy tắc hợp lệ của directive trong từng ngữ cảnh Nginx

Trong chương **Cấu hình** của module **NETWORK_PROXY_NGINX**, một trong những kỹ năng quan trọng nhất là biết **directive (chỉ thị) nào được phép xuất hiện ở đâu**. Nginx có thể xử lý web tĩnh, virtual host, reverse proxy, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn truy cập và logging; nhưng mỗi chức năng chỉ hoạt động khi được khai báo **đúng ngữ cảnh (context)**.

Ví dụ, `proxy_pass` là một directive rất quen thuộc khi cấu hình reverse proxy HTTP, song đặt nó trực tiếp bên trong `http { }` hay `server { }` có thể gây lỗi:

```text
nginx: [emerg] "proxy_pass" directive is not allowed here
```

Bài học này hướng dẫn cách đọc cấu trúc cấu hình, xác định ngữ cảnh hợp lệ, hiểu phạm vi kế thừa và tự chẩn đoán lỗi khi dùng Nginx trước các backend.

Sau bài học, bạn có thể:

- Nhận diện các ngữ cảnh `main`, `events`, `http`, HTTP `server`, `location`, `upstream` và `stream`.
- Phân biệt directive thường kết thúc bằng `;` với directive tạo block `{ ... }`.
- Đọc bảng `Context` của tài liệu Nginx và xác định một directive có hợp lệ trong vị trí đang viết hay không.
- Tổ chức `include` đúng vị trí, đặc biệt khi tách cấu hình thành các file trong `conf.d` và `sites-enabled`.
- Giải thích các thông báo `directive is not allowed here`, `unknown directive` và những lỗi thiếu dấu `;` hoặc dấu ngoặc.
- Kiểm tra cấu hình với `nginx -t` trước khi reload và phân biệt lỗi cú pháp, lỗi ngữ cảnh với lỗi backend khi vận hành.

## 1. Directive, block và context khác nhau thế nào?

**Directive** là một câu lệnh cấu hình Nginx, gồm tên directive và các đối số. Hai dạng thường gặp:

**Directive đơn (simple directive)** kết thúc bằng dấu chấm phẩy `;`:

```nginx
worker_processes auto;
server_name example.test;
proxy_read_timeout 30s;
```

**Directive dạng khối (block directive)** có phần thân trong dấu ngoặc nhọn `{ }`:

```nginx
events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
        location / {
            return 200 "OK\n";
        }
    }
}
```

Dấu `{` mở một ngữ cảnh con; dấu `}` đóng ngữ cảnh đó. Mỗi directive bên trong được kiểm tra dựa trên **ngữ cảnh chứa nó**. Một số block còn có cú pháp nội bộ riêng, chẳng hạn `map` định nghĩa các cặp giá trị và `upstream` khai báo backend.

Có thể hình dung cây cấu hình như sau:

```mermaid
flowchart TD
    MAIN["main<br/>Cấp ngoài cùng"]
    EVENTS["events"]
    HTTP["http"]
    STREAM["stream<br/>Nếu có module"]
    HS["server<br/>HTTP virtual host"]
    LOC["location<br/>HTTP request routing"]
    UP["upstream<br/>HTTP backend pool"]
    MAP["map<br/>Biến HTTP"]
    SS["server<br/>TCP/UDP endpoint"]
    SUP["upstream<br/>TCP/UDP backend pool"]
    MAIN --> EVENTS
    MAIN --> HTTP
    MAIN --> STREAM
    HTTP --> HS
    HTTP --> UP
    HTTP --> MAP
    HS --> LOC
    STREAM --> SS
    STREAM --> SUP
```

Trong sơ đồ, **`main` là tên gọi ngữ cảnh cấp cao nhất**, không phải một block viết thành `main { ... }`. Những directive như `worker_processes` thường được đặt trực tiếp ngoài các block.

### Ba quy tắc nền tảng

1. **Mỗi directive có tập context được phép:** ví dụ `worker_connections` thuộc `events`, còn `proxy_pass` dùng để chuyển tiếp HTTP thường đặt trong `location`.
2. **Tên giống nhau chưa chắc là cùng ngữ nghĩa:** `server` bên trong `http` là virtual host; `server` bên trong `upstream` là một backend; `server` bên trong `stream` là điểm lắng nghe TCP/UDP. Ý nghĩa do **context và module** quyết định.
3. **Có hỗ trợ module không đồng nghĩa đặt directive ở đâu cũng được:** binary đã có module HTTP SSL vẫn không cho phép đưa `ssl_certificate` vào mọi block; bộ phân tích cấu hình sẽ kiểm tra ngữ cảnh cụ thể.

## 2. Các ngữ cảnh quan trọng

### 2.1. `main`: cấu hình cấp ngoài cùng

Ví dụ:

```nginx
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 1024;
}

http {
    # Cấu hình HTTP nằm ở đây.
}
```

Những directive điển hình tại `main`:

- `worker_processes`: đặt số worker process.
- `pid`: chỉ định vị trí file PID.
- `events { ... }`: mở context cấu hình cơ chế sự kiện.
- `http { ... }`: mở context xử lý HTTP.
- `stream { ... }`: mở context TCP/UDP khi Nginx có module stream tương ứng.
- `load_module`: nạp mô-đun động; thuộc context `main`, thường đặt ở đầu file trước khi dùng directive của module đó.

Không viết `worker_processes` trong `http` hay `server`: nó điều khiển worker của toàn bộ Nginx, không phải từng virtual host.

### 2.2. `events`: vận hành kết nối và cơ chế sự kiện

```nginx
events {
    worker_connections 2048;
    multi_accept off;
}
```

`worker_connections` chỉ hợp lệ trong `events`, không thuộc `http` hay `server`. Một số directive event, như `use epoll;`, phụ thuộc nền tảng và phương thức event được hỗ trợ. Nginx thường tự chọn phương thức phù hợp; không cần đặt `use` trong bài thực hành cơ bản.

`worker_connections` là số kết nối tối đa cấu hình cho **mỗi worker**; các kết nối đến backend cũng dùng tài nguyên này. Không suy trực tiếp từ giá trị đó ra số request HTTP đồng thời hoặc request mỗi giây.

### 2.3. `http`: ngữ cảnh chung cho giao thức HTTP

```nginx
http {
    include mime.types;
    default_type application/octet-stream;

    log_format main '$remote_addr "$request" $status';

    server {
        listen 8080;
        server_name example.test;
    }
}
```

Trong `http`, có thể đặt cấu hình dùng chung cho nhiều virtual host, định nghĩa nhóm upstream, khai báo vùng giới hạn request, tạo biến với `map`, hoặc tạo các block `server`.

Một số directive **chỉ khai báo ở tầng `http`** (không đặt trực tiếp trong `server` hay `location`):

- `log_format`: định nghĩa một định dạng access log HTTP.
- `map`: ánh xạ biến đầu vào thành biến mới.
- `limit_req_zone` và `limit_conn_zone`: khai báo vùng trạng thái dùng để giới hạn request/kết nối.
- `proxy_cache_path`: khai báo vùng cache và vị trí lưu cache.
- `upstream { ... }`: khai báo nhóm máy chủ backend HTTP.

Nhiều directive khác có thể đặt tại `http` rồi được áp dụng cho các `server`/`location` con theo quy tắc kế thừa của **chính directive đó**. Ví dụ: `proxy_read_timeout`, `client_max_body_size`, `proxy_set_header`.

### 2.4. HTTP `server`: virtual host

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        location / {
            return 200 "Hello\n";
        }
    }
}
```

Trong HTTP `server`, thường khai báo:

- `listen`: cổng/địa chỉ lắng nghe cho HTTP server đó.
- `server_name`: hostname được phục vụ.
- `root`: document root mặc định cho server.
- `ssl_certificate`, `ssl_certificate_key` khi cấu hình HTTP TLS phù hợp.
- `access_log`, `error_log` để cấu hình logging.
- `location` để xử lý các nhóm đường dẫn request.

**Không đặt `upstream { ... }` bên trong HTTP `server { ... }`.** Định nghĩa upstream HTTP là cấu hình cùng cấp với HTTP `server`, đều nằm trong `http`.

### 2.5. `location`: xử lý đường dẫn HTTP

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }

        location /health {
            return 200 "healthy\n";
        }
    }
}
```

`location` là nơi thường dùng để:

- Phục vụ file tĩnh bằng `root` hoặc `alias`.
- Chuyển tiếp HTTP bằng `proxy_pass`, hoặc gRPC bằng `grpc_pass` khi module/tính năng tương ứng có sẵn.
- Dùng `try_files` để chọn file/URI dự phòng.
- Áp dụng timeout, cache, header, access control và giới hạn request theo tuyến.
- Trả về phản hồi trực tiếp bằng `return`.

**`proxy_pass` không phải directive cấu hình chung cho toàn bộ `http` hay `server`**: trong cấu hình HTTP thông thường, đặt nó trong `location`. Có một số context đặc biệt mà từng directive hỗ trợ; khi cần dùng trong `if`/`limit_except`, phải kiểm tra riêng mục `Context` trong tài liệu chính thức.

Một `location` có thể xuất hiện bên trong HTTP `server` và Nginx còn hỗ trợ một số dạng `location` lồng nhau theo quy tắc riêng. Tuy nhiên, không được tự suy rằng mọi kiểu lồng hoặc mọi directive đều hợp lệ trong `location` con.

### 2.6. HTTP `upstream`: nhóm backend

```nginx
http {
    upstream api_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 16;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Dưới `upstream api_pool { ... }`, các dòng `server 127.0.0.1:9001;` là **backend member**, không phải HTTP virtual host. `keepalive 16;` ở đây điều khiển số kết nối upstream nhàn rỗi được cache theo worker (khi cấu hình/bản Nginx hỗ trợ), không phải directive đặt trong `location`.

Bạn **không thể** đặt `listen 8080;` trong block `upstream` HTTP, vì `listen` phục vụ ngữ cảnh HTTP `server` hoặc stream `server`, tùy module.

### 2.7. `stream`: proxy TCP/UDP, khác `http`

Nếu build Nginx có hỗ trợ stream, sơ đồ cấu hình có thể là:

```nginx
events {
    worker_connections 1024;
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_backend;
    }
}
```

Ở đây `proxy_pass tcp_backend;` là **directive của stream proxy** bên trong stream `server`, còn trong HTTP reverse proxy `proxy_pass http://api_pool;` thường thuộc `location`. Hai directive cùng tên nhưng thuộc module và context khác nhau.

Trong `stream`:

- `stream { ... }` ở cấp `main`.
- `upstream { ... }` định nghĩa nhóm backend TCP/UDP.
- `server { ... }` định nghĩa điểm tiếp nhận kết nối TCP/UDP.
- Không có `location` dựa trên đường dẫn URL như trong HTTP.

Một bản Nginx có `--with-stream=dynamic` vẫn cần file mô-đun động được cài và nạp bằng `load_module`. Nếu mô-đun chưa có/nạp, Nginx có thể báo `unknown directive "stream"`.

### 2.8. Các block đặc biệt: `map`, `if` và `limit_except`

**`map`** thuộc tầng `http` khi tạo biến HTTP:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }
}
```

Các dòng `default upgrade;` và `'' close;` thuộc cú pháp của `map`. Chúng không biến `map` thành một HTTP `server` và không cho phép đặt `location` trong đó.

**`if`** của module rewrite trong HTTP chỉ có một số context hợp lệ, thường là HTTP `server` hoặc `location`. Khối `if` còn có giới hạn đối với directive con; không được xem nó như một ngữ cảnh chứa tùy ý mọi directive khác.

```nginx
server {
    listen 8080;

    if ($request_method = TRACE) {
        return 405;
    }

    location / {
        return 200 "OK\n";
    }
}
```

Ví dụ chỉ minh họa `if` kết hợp `return` hợp lệ trong ngữ cảnh HTTP `server`. Với routing, hạn chế lạm dụng `if`: ưu tiên chọn `location`, `map` hoặc xử lý rõ ràng theo thiết kế.

**`limit_except`** có thể xuất hiện trong HTTP `location` để giới hạn một số phương thức request theo các directive được phép trong context này:

```nginx
location /private/ {
    limit_except GET {
        deny all;
    }
}
```

Ví dụ chỉ mang tính minh họa: cú pháp `limit_except GET` cũng cho phép HEAD theo quy tắc của Nginx. Các directive trong `limit_except` phải được xác nhận hợp lệ riêng; không phải mọi directive ở `location` đều được đặt vào `limit_except`.

## 3. Bảng tra cứu context thường gặp

Bảng dưới đây mô tả **vị trí thường dùng/hợp lệ nổi bật**, hữu ích khi viết cấu hình HTTP reverse proxy. Một directive có thể có thêm context do module định nghĩa; hãy kiểm tra tài liệu cho phiên bản và module đang dùng nếu cần trường hợp đặc biệt.

| Directive hoặc block | Ngữ cảnh hợp lệ điển hình | Ví dụ áp dụng |
|---|---|---|
| `worker_processes` | `main` | `worker_processes auto;` |
| `pid` | `main` | `pid /run/nginx.pid;` |
| `load_module` | `main` | `load_module modules/ngx_stream_module.so;` |
| `events { }` | `main` | Mở block event |
| `worker_connections` | `events` | `worker_connections 2048;` |
| `http { }` | `main` | Mở block HTTP |
| HTTP `server { }` | `http` | Một HTTP virtual host |
| `listen` (HTTP) | HTTP `server` | `listen 8080;` |
| `server_name` (HTTP) | HTTP `server` | `server_name example.test;` |
| HTTP `location { }` | HTTP `server`; một số kiểu `location` lồng hợp lệ | `location /api/ { ... }` |
| HTTP `upstream { }` | `http` | Nhóm backend |
| `server` của HTTP upstream | HTTP `upstream` | `server 127.0.0.1:9000;` |
| `proxy_pass` (HTTP) | HTTP `location` (trường hợp thông dụng) | `proxy_pass http://api_pool;` |
| `proxy_set_header` | `http`, HTTP `server`, `location` | `proxy_set_header Host $host;` |
| `proxy_read_timeout` | `http`, HTTP `server`, `location` | `proxy_read_timeout 30s;` |
| `grpc_pass` | HTTP `location` (trường hợp thông dụng) | `grpc_pass grpc://grpc_pool;` |
| `root` | `http`, HTTP `server`, `location` và một số context con hợp lệ | `root /srv/www;` |
| `alias` | `location` | `alias /srv/files/;` |
| `try_files` | HTTP `server`, `location` | `try_files $uri =404;` |
| `log_format` (HTTP) | `http` | Định nghĩa định dạng access log HTTP |
| `access_log` (HTTP) | `http`, HTTP `server`, `location` và một số context con | Ghi log request |
| `client_max_body_size` | `http`, HTTP `server`, `location` | `client_max_body_size 10m;` |
| `map { }` (HTTP) | `http` | Tạo biến dựa trên biến khác |
| `limit_req_zone` | `http` | Khai báo vùng rate limit |
| `limit_req` | `http`, HTTP `server`, `location` | Áp dụng giới hạn request |
| `limit_conn_zone` | `http` | Khai báo vùng giới hạn kết nối |
| `limit_conn` | `http`, HTTP `server`, `location` | Áp dụng giới hạn kết nối |
| `proxy_cache_path` | `http` | Khai báo đường dẫn/vùng cache |
| `proxy_cache` | `http`, HTTP `server`, `location` | Chọn vùng cache cho proxy |
| `ssl_certificate` (HTTP) | `http`, HTTP `server` | Chứng chỉ cho TLS |
| `ssl_certificate_key` (HTTP) | `http`, HTTP `server` | Khóa riêng cho TLS |
| `stream { }` | `main`, khi có stream module | Mở cấu hình TCP/UDP |
| Stream `server { }` | `stream` | Điểm lắng nghe TCP/UDP |
| Stream `upstream { }` | `stream` | Nhóm backend TCP/UDP |
| `include` | Nhiều/ngữ cảnh bất kỳ theo core config | Nạp nội dung file vào vị trí hiện tại |

**Chú ý:** bảng thể hiện vị trí và module trong trường hợp phổ biến, **không phải danh sách mọi context**. Một số directive như `log_format` hay `proxy_pass` cũng có phiên bản cho stream, nhưng **context tương ứng khác nhau**. Khi gặp tên directive giống nhau, hãy mở đúng trang tài liệu của HTTP/stream module.

## 4. Đọc thông tin `Context` trong tài liệu Nginx

Tài liệu chính thức của từng directive thường chỉ ra các mục như:

```text
Syntax:   proxy_read_timeout time;
Default:  proxy_read_timeout 60s;
Context:  http, server, location
```

Cách diễn giải:

- **Syntax:** thứ tự đối số và dấu kết thúc.
- **Default:** giá trị mặc định khi không khai báo, có thể phụ thuộc phiên bản/bản build.
- **Context:** các ngữ cảnh được phép khai báo directive đó.
- **Module:** module cung cấp directive; có thể yêu cầu bật tùy chọn build hoặc nạp dynamic module.

Ví dụ `proxy_read_timeout` được phép đặt tại `http`, HTTP `server` hoặc `location`. Đặt nó trong `events` hoặc `upstream` HTTP sẽ không hợp lệ.

Đọc dòng `Context: server` cần xác nhận bạn đang xem tài liệu của **HTTP module** hay **stream module**. Hai nơi đều có chữ `server`, nhưng không được xem chúng là hoán đổi được.

**Quy trình tra cứu an toàn:** tìm đúng tên directive → xác nhận module → đọc `Syntax` → đọc `Context` → so với cây block hiện tại → kiểm tra phiên bản/bản build → chạy `nginx -t`.

## 5. `include` không tạo ngữ cảnh mới

Đây là nguyên nhân phổ biến gây lỗi khi cấu hình được chia thành nhiều file.

Giả sử cấu hình chính:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/conf.d/*.conf;
}
```

Và file `/etc/nginx/conf.d/app.conf`:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Cấu hình này hợp lệ về **cách lồng context** vì Nginx đọc nội dung `app.conf` **ngay trong context `http`** tại vị trí câu `include`.

Nếu di chuyển cùng câu lệnh include ra cấp `main`:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

include /etc/nginx/conf.d/*.conf;
```

thì file `app.conf` bắt đầu bằng HTTP `server { ... }` sẽ được phân tích ở cấp `main`, nơi HTTP `server` không hợp lệ. Bạn có thể thấy lỗi dạng:

```text
nginx: [emerg] "server" directive is not allowed here in /etc/nginx/conf.d/app.conf:1
```

Những điểm phải ghi nhớ:

- `include` **chèn nội dung** của file tại đúng vị trí xuất hiện, không tự thêm block `http` hoặc `server`.
- Một file `.conf` không có ngữ cảnh độc lập chỉ vì tên hoặc vì nằm trong `conf.d`/`sites-enabled`.
- Nếu file đã có `http { ... }`, phải include nó ở context cho phép `http` (thường là `main`); **không thể include cả block `http` bên trong block `http` khác**.
- Nếu file chỉ chứa các `location`, thông thường nó phải được include **bên trong HTTP `server`**.
- Nếu file chỉ chứa directive xử lý từng tuyến như `proxy_set_header`, cần xác nhận context của từng directive trước khi include.

Các hệ thống phân phối Nginx có thể dùng tên thư mục khác nhau. Kiểm tra chính xác vị trí `include` trong cấu hình thực tế thay vì dựa vào tên thư mục.

## 6. Kế thừa cấu hình khác với hợp lệ ngữ cảnh

Một directive **hợp lệ** trong `http`, `server` và `location` không có nghĩa các mức luôn cộng dồn giá trị theo cùng một quy tắc.

Ví dụ:

```nginx
http {
    proxy_read_timeout 30s;
    client_max_body_size 10m;

    server {
        listen 8080;

        location /api/ {
            proxy_read_timeout 60s;
            proxy_pass http://127.0.0.1:9000;
        }

        location /upload/ {
            client_max_body_size 50m;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

- `proxy_read_timeout 30s;` ở tầng `http` là cấu hình chung. `location /api/` khai báo `60s` nên thay giá trị mà location đó kế thừa.
- `client_max_body_size 10m;` được áp dụng chung, còn `/upload/` ghi đè thành `50m`.
- Các location khác không tự nhận giá trị mới từ một location ngang hàng.

Với directive có danh sách giá trị, **kế thừa có thể khác**. Chẳng hạn, đối với `proxy_set_header`, các khai báo ở cấp trên chỉ được kế thừa nếu ở cấp hiện tại **không có khai báo `proxy_set_header` nào**. Vì vậy:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Location `/api/` có `proxy_set_header` của riêng nó; không nên mặc định nghĩ hai dòng `Host` và `X-Forwarded-Proto` ở cấp `http` được tự động cộng dồn. Hãy khai báo toàn bộ các header cần thiết trong cùng context nếu muốn kiểm soát chắc chắn.

Một số directive khác có cơ chế kế thừa riêng, thậm chí thay đổi theo phiên bản. Đọc mục mô tả hành vi của **chính directive**, không chỉ dòng `Context`.

## 7. Cấu hình minh họa có tổ chức ngữ cảnh đúng

Giả sử có hai backend HTTP chạy ở `127.0.0.1:9001` và `127.0.0.1:9002`. Mục tiêu là đưa Nginx nghe cổng 8080, proxy API, hỗ trợ tuyến WebSocket và áp dụng rate limit cho API.

```nginx
# ===== main =====
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # ===== http: khai báo biến, vùng limit và nhóm backend =====
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    limit_req_zone $binary_remote_addr zone=api_limit:10m rate=5r/s;

    upstream app_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 16;
    }

    # ===== HTTP virtual host =====
    server {
        listen 8080;
        server_name localhost;

        location = /health {
            return 200 "ok\n";
        }

        location /api/ {
            limit_req zone=api_limit burst=10 nodelay;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://app_pool;
        }

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 1h;
            proxy_pass http://app_pool;
        }
    }
}
```

Giải thích vị trí:

1. `worker_processes` ở cấp `main`, vì điều chỉnh các worker của Nginx.
2. `worker_connections` nằm trong `events`, vì thuộc cấu hình quản lý kết nối.
3. `map`, `limit_req_zone` và `upstream` nằm trong `http` vì chúng khai báo tài nguyên dùng chung cho nhiều virtual host/location.
4. `listen` và `server_name` nằm trong HTTP `server`, vì định danh điểm tiếp nhận yêu cầu và virtual host.
5. `return`, `limit_req`, `proxy_set_header`, `proxy_read_timeout` và HTTP `proxy_pass` được dùng trong `location` để điều khiển tuyến request cụ thể.
6. `location /ws/` đặt header chuyển đổi giao thức WebSocket. Điều này chỉ có ý nghĩa nếu backend thật sự hỗ trợ WebSocket và client dùng giao thức phù hợp.

Đoạn này minh họa **cấu trúc context**. Để chạy end-to-end, bạn phải có Nginx đã cài, backend thực tế và cấu hình mạng phù hợp. Rate limit áp dụng theo IP mà Nginx nhìn thấy; nếu đứng sau proxy khác, cần xử lý địa chỉ client tin cậy cẩn thận. Cấu hình này chưa bật HTTPS hoặc cache.

### Mở rộng: HTTPS và cache nên đặt ở đâu?

Khi thêm TLS cho HTTP virtual host:

```nginx
http {
    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Đây là mẫu **không chạy được nếu các file chứng chỉ chưa tồn tại** hoặc binary thiếu module HTTP SSL. Ngữ cảnh hợp lệ của `ssl_certificate` và `ssl_certificate_key` với HTTP là `http` và HTTP `server`; ví dụ đặt trong `server` để mỗi virtual host dùng chứng chỉ phù hợp. Việc chọn giao thức TLS còn chịu quy tắc lựa chọn virtual server và một số thiết lập cần xét ở default server.

Đối với cache HTTP:

```nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2 keys_zone=api_cache:10m inactive=10m max_size=1g;

    server {
        listen 8080;

        location /api/ {
            proxy_cache api_cache;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

`proxy_cache_path` khai báo ở `http`; `proxy_cache` có thể áp dụng ở `http`, HTTP `server` hoặc `location`. Thư mục cache cần quyền ghi phù hợp, và cấu hình cache thực tế còn cần chính sách key, thời hạn, cách xử lý response và phương thức HTTP. Không suy rằng mọi API đều nên bật cache.

## 8. Lỗi thường gặp và cách sửa

### Lỗi 1: HTTP `server` đặt ở cấp `main`

**Sai:**

```nginx
events {}

server {
    listen 8080;
}
```

Dạng lỗi thường gặp:

```text
"server" directive is not allowed here
```

**Sửa:** bọc HTTP `server` trong `http`:

```nginx
events {}

http {
    server {
        listen 8080;
    }
}
```

Lưu ý `server` cũng là tên một directive khác trong `upstream` hoặc một block trong `stream`; phải dựa vào mục đích để đặt vào đúng ngữ cảnh.

### Lỗi 2: `location` nằm trực tiếp trong `http`

**Sai:**

```nginx
http {
    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

**Sửa:** đặt HTTP `location` trong một HTTP `server`:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

### Lỗi 3: `proxy_pass` nằm trực tiếp trong HTTP `server`

**Sai:**

```nginx
http {
    server {
        listen 8080;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

**Sửa:** đặt HTTP `proxy_pass` trong `location` phù hợp:

```nginx
http {
    server {
        listen 8080;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

### Lỗi 4: `limit_req_zone` nằm trong `server`

**Sai:**

```nginx
http {
    server {
        listen 8080;
        limit_req_zone $binary_remote_addr zone=reqs:10m rate=5r/s;
    }
}
```

**Sửa:** tạo vùng ở tầng `http`, rồi áp dụng giới hạn trong `server`/`location`:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=reqs:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=reqs burst=10 nodelay;
            return 200 "ok\n";
        }
    }
}
```

### Lỗi 5: nhầm HTTP proxy với stream proxy

**Sai ý định:** muốn proxy TCP nhưng lại viết:

```nginx
http {
    server {
        listen 15432;
        location / {
            proxy_pass tcp_backend;
        }
    }
}
```

**Sửa:** dùng `stream` với cú pháp của stream proxy, nếu module stream đã có:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_backend;
    }
}
```

Đoạn `stream` này thuộc context `main` của cấu hình tổng thể, không nằm trong `http`.

### Lỗi 6: `unknown directive` dù đặt đúng tầng

Thông báo `unknown directive "stream"`, `unknown directive "grpc_pass"` hay tương tự **khác** thông báo `directive is not allowed here`:

- `unknown directive` thường gợi ý **sai tên directive**, tính năng không tồn tại ở phiên bản đó, hoặc module cung cấp directive chưa được build/nạp.
- `directive is not allowed here` thường nghĩa directive **được nhận diện**, nhưng xuất hiện tại context không hợp lệ.
- `invalid number of arguments` nghĩa directive được nhận diện nhưng số lượng đối số sai.
- `unexpected "}"`, `directive ... is not terminated by ";"` hoặc `unexpected end of file, expecting "}"` báo lỗi cú pháp/dấu phân cách.

Ngoài ra, lỗi ở một file `include` có thể bị gắn số dòng của chính file include. Cần tìm **cả vị trí dòng lỗi và block cha** trong file cấu hình chính.

## 9. Cách xác minh cấu hình từng bước

### 9.1. Xác định binary và mô-đun

```bash
nginx -v 2>&1
nginx -V 2>&1
```

Lệnh `nginx -V` cho thấy tùy chọn biên dịch. Với module động, phải kiểm tra việc cài/nạp module và vị trí `load_module` trong cấu hình. Lưu ý một module có thể được tích hợp sẵn theo mặc định mà không xuất hiện với cờ `--with-...` tương ứng.

### 9.2. Kiểm tra cú pháp trước khi reload

```bash
nginx -t
```

Khi hợp lệ, Nginx thường báo dạng:

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

Đường dẫn trong log chỉ là ví dụ. Khi lỗi, Nginx thường chỉ ra file và dòng; hãy đọc vị trí trong cây context, không chỉ xem directive ở dòng đó.

Nếu đang thử một file cấu hình riêng:

```bash
nginx -t -c /path/to/nginx.conf
```

Chỉ dùng đường dẫn thực tế của bạn. Trường hợp service sử dụng `-p` hoặc các tham số khởi chạy khác, cần kiểm tra đúng môi trường và tham số tương ứng.

### 9.3. In cấu hình thực tế để tìm `include`

```bash
nginx -T
```

`nginx -T` kiểm tra và in cấu hình cùng các nội dung được include, giúp xác định directive xuất hiện tại block nào. Đầu ra có thể chứa đường dẫn file và giá trị cấu hình cần bảo vệ; rà soát trước khi chia sẻ ra ngoài nhóm vận hành.

Khi gặp lỗi, nên làm theo trình tự:

1. **Đọc thông báo:** tên directive, loại lỗi, đường dẫn file và số dòng.
2. **Tìm block cha:** đi từ dòng lỗi ra các dấu `{` và `}` để xác định `main`/`http`/`server`/`location`/`upstream`/`stream`.
3. **Xác định module:** HTTP hay stream, có đang dùng mô-đun động không, phiên bản có hỗ trợ directive không.
4. **Đối chiếu Syntax và Context:** xem directive có đúng vị trí và đối số không.
5. **Sửa ở đúng cấp:** chuyển định nghĩa vùng/cache/upstream về `http`, giữ cấu hình tuyến tại `location`, hoặc đưa nhóm file include vào context phù hợp.
6. **Chạy lại `nginx -t`:** chỉ reload khi cấu hình đã vượt qua kiểm tra cú pháp và các file tham chiếu hợp lệ.
7. **Kiểm tra hành vi:** gửi request thật tới virtual host/backend để xác nhận routing, TLS, WebSocket hoặc giới hạn lưu lượng hoạt động như mong đợi.

Lệnh `nginx -t` kiểm tra cấu hình và các file cần mở, **không xác minh rằng backend đang chạy hoặc hoạt động đúng**. Cấu hình có thể hợp lệ nhưng request vẫn trả `502 Bad Gateway` hoặc `504 Gateway Timeout` vì lỗi kết nối, timeout hoặc backend.

### 9.4. Reload sau khi kiểm tra

```bash
nginx -t
nginx -s reload
```

Chỉ chạy bước reload khi `nginx -t` thành công và khi bạn thực sự muốn áp dụng thay đổi. Với systemd có thể dùng lệnh quản lý service phù hợp hệ thống. Việc reload không thay thế bước kiểm tra request/response sau triển khai.

## 10. Bài thực hành: tìm context đúng

Cho các yêu cầu:

| Yêu cầu | Chọn nơi khai báo | Vì sao |
|---|---|---|
| Tăng số kết nối cấu hình cho mỗi worker | `events` | Thuộc quản lý sự kiện/kết nối |
| Định nghĩa nhóm API backend để nhiều route dùng chung | `http` → `upstream` | Nhóm backend HTTP được khai báo ở tầng HTTP |
| Đổi hostname của virtual host | HTTP `server` | `server_name` mô tả host |
| Chuyển tiếp `/api/` về backend | HTTP `server` → `location /api/` | `proxy_pass` HTTP cho tuyến request |
| Định nghĩa vùng rate limit 10 MB | `http` | `limit_req_zone` khai báo vùng dùng chung |
| Áp dụng rate limit cho `/login/` | HTTP `location /login/` | `limit_req` áp dụng hạn mức cho route |
| Định nghĩa định dạng access log HTTP | `http` | `log_format` của HTTP nằm ở cấp HTTP |
| Đặt chứng chỉ riêng cho virtual host HTTPS | HTTP `server` | `ssl_certificate` cho virtual host |
| Proxy TCP không dùng đường dẫn URI | `stream` → `server` | Đây là proxy TCP/UDP, không phải HTTP `location` |
| Nạp module stream từ file `.so` | `main` | `load_module` thuộc cấp ngoài cùng |

### Bài tập A: sửa ba lỗi ngữ cảnh

Xem cấu hình **sai**:

```nginx
worker_processes auto;
worker_connections 1024;

http {
    server {
        listen 8080;
        upstream api_pool {
            server 127.0.0.1:9000;
        }
        proxy_pass http://api_pool;
    }
}
```

Có ba lỗi trực tiếp về context:

1. `worker_connections` đang ở `main`, phải chuyển vào `events { ... }`.
2. `upstream api_pool { ... }` đang ở HTTP `server`, phải chuyển ra tầng `http`.
3. HTTP `proxy_pass` đang ở `server`, phải đưa vào `location` phù hợp.

Bản đã sửa:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream api_pool {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://api_pool;
        }
    }
}
```

### Bài tập B: đánh giá hai file include

Một file `api-locations.conf` chỉ có:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Đặt câu `include api-locations.conf;` trong `http` hay trong HTTP `server`?

**Đáp án:** đặt trong HTTP `server`. Nơi đó `location` có ý nghĩa xử lý request cho virtual host. Nếu include trực tiếp ở `http`, `location` sẽ không hợp lệ tại đó.

### Bài tập C: phân biệt ba thông báo

Hãy giải thích ý nghĩa và bước kiểm tra đầu tiên:

1. `"proxy_pass" directive is not allowed here`: kiểm tra block cha, có thể đang đặt HTTP `proxy_pass` ở `server` hoặc `http` thay vì `location`.
2. `unknown directive "stream"`: kiểm tra module stream và việc nạp module động; đồng thời kiểm tra tên directive/phiên bản.
3. `"server" directive is not allowed here` trong file `conf.d/app.conf`: kiểm tra file đó được include trong context nào; với HTTP `server` thông thường, điểm include phải nằm trong `http`.

## 11. Những nguyên tắc nên ghi nhớ

- Cấu trúc Nginx là **cây ngữ cảnh**, từ `main` đến các block con.
- Directive hợp lệ khi **đúng cú pháp, đúng module và đúng context**; nội dung và vị trí đều quan trọng.
- `server`, `upstream` và `proxy_pass` có thể xuất hiện trong cả HTTP và stream với vai trò khác nhau; kiểm tra module đang xét.
- `include` không tự tạo context; nội dung file được phân tích ở nơi include.
- Context hợp lệ **không đủ** để suy diễn kế thừa: mỗi directive có quy tắc ghi đè/ghép giá trị riêng.
- Dùng `nginx -t` để phát hiện lỗi cấu hình; dùng `nginx -T` để đối chiếu cây cấu hình và các file include; dùng request thực tế và log để xác minh hành vi trước backend.

Khi thành thạo các quy tắc này, bạn có thể mở rộng cấu hình Nginx cho TLS/HTTPS, cache, WebSocket, gRPC, cân bằng tải, giới hạn lưu lượng và logging mà vẫn giữ được cấu trúc rõ ràng, dễ kiểm thử và dễ chẩn đoán lỗi.
