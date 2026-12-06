# Phân biệt HTTP proxy với FastCGI, uWSGI và SCGI

## 1. Bốn cách Nginx chuyển yêu cầu đến ứng dụng

Trong chương **Reverse proxy** của module **NETWORK_PROXY_NGINX**, client thường gửi HTTP hoặc HTTPS tới Nginx. Nginx tiếp nhận request, chọn `server` và `location`, sau đó có thể tự phục vụ nội dung hoặc chuyển request đến ứng dụng phía sau (**backend**).

Tuy nhiên, **“chuyển đến backend” không nhất thiết đồng nghĩa “gửi HTTP đến backend”**. Nginx hỗ trợ nhiều giao thức phía upstream:

- **HTTP proxy:** dùng `proxy_pass`, backend nói HTTP (ví dụ Node.js, Go, Java, Gunicorn HTTP, một dịch vụ REST).
- **FastCGI:** dùng `fastcgi_pass`, backend nói giao thức FastCGI (thường gặp nhất là PHP-FPM).
- **uWSGI:** dùng `uwsgi_pass`, backend nói **giao thức uwsgi** (thường là máy chủ uWSGI phục vụ ứng dụng Python).
- **SCGI:** dùng `scgi_pass`, backend nói giao thức SCGI (thường là ứng dụng hoặc hệ thống cũ có SCGI server).

Bốn chỉ thị **không thay thế trực tiếp cho nhau**: chúng tạo những định dạng request khác nhau trên kết nối từ Nginx đến backend. Nếu chọn sai, Nginx có thể kết nối được tới cổng TCP nhưng không giao tiếp được với tiến trình phía sau, dẫn đến 502 hoặc lỗi tương tự.

Đây là kiến thức nền cho các phần tiếp theo của module **NETWORK_PROXY_NGINX**, từ virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS đến cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Trong bài này, trọng tâm là **chọn đúng giao thức upstream, hiểu dữ liệu được chuyển đi và kiểm tra nó**.

Sau khi học, người học cần có thể nhìn vào loại listener của backend để chọn `proxy_pass` / `fastcgi_pass` / `uwsgi_pass` / `scgi_pass`; phân biệt HTTP header với CGI/WSGI parameter; viết cấu hình mẫu cho từng loại; và xác định lỗi do sai giao thức hay sai đường dẫn, socket hoặc quyền truy cập.

## 2. Một request phía client, bốn giao thức phía backend

```text
Trình duyệt / curl
        |
        | HTTP/1.1, HTTP/2, HTTPS tùy listener của Nginx
        v
+------------------------------+
|            NGINX             |
|  listen -> server -> location |
+------------------------------+
      |          |          |           |
      |          |          |           |
      v          v          v           v
  proxy_pass  fastcgi_pass uwsgi_pass  scgi_pass
      |          |          |           |
     HTTP      FastCGI     uwsgi        SCGI
      |          |          |           |
  HTTP app    PHP-FPM     uWSGI app   SCGI server
```

Nginx **luôn nhận HTTP** ở ví dụ HTTP module này; khác biệt nằm ở đoạn **Nginx → upstream**. HTTPS ở phía client không yêu cầu backend phải nhận HTTPS. Nginx có thể giải mã TLS rồi chuyển request sang HTTP, FastCGI, uwsgi hoặc SCGI qua mạng nội bộ. Quyết định bảo mật đường upstream vẫn phải dựa trên mức tin cậy của mạng và thiết kế hệ thống.

### Bảng so sánh trọng tâm

| Tiêu chí | HTTP proxy | FastCGI | uwsgi | SCGI |
| --- | --- | --- | --- | --- |
| Chỉ thị chuyển tiếp | `proxy_pass` | `fastcgi_pass` | `uwsgi_pass` | `scgi_pass` |
| Module Nginx | `ngx_http_proxy_module` | `ngx_http_fastcgi_module` | `ngx_http_uwsgi_module` | `ngx_http_scgi_module` |
| Giao thức với backend | HTTP | FastCGI (bản ghi nhị phân) | uwsgi (giao thức riêng) | SCGI (truyền tham số CGI dạng netstring) |
| Dữ liệu về request | Method, URI, HTTP headers, body | Tham số CGI/FastCGI và dữ liệu body | Các tham số uwsgi và dữ liệu body | Các tham số SCGI và dữ liệu body |
| Backend thường gặp | Node.js, Java, Go, Python HTTP server | PHP-FPM; các FastCGI server khác | uWSGI server mở socket uwsgi | Dịch vụ có SCGI listener |
| Có thể `curl http://...` trực tiếp đến listener? | Có, nếu backend nhận HTTP | Không, vì đó không phải HTTP server | Không, nếu listener nói uwsgi | Không, vì listener nói SCGI |
| Khai báo tham số | `proxy_set_header` khi cần | `fastcgi_param` / `fastcgi_params` | `uwsgi_param` / `uwsgi_params` | `scgi_param` / `scgi_params` |
| Địa chỉ backend | TCP hoặc Unix socket tùy cấu hình | TCP hoặc Unix socket | TCP hoặc Unix socket | TCP hoặc Unix socket |

**Đừng suy ra giao thức từ ngôn ngữ lập trình.** Một ứng dụng Python có thể được phục vụ bằng HTTP qua Gunicorn hoặc bằng uwsgi qua uWSGI; ứng dụng PHP có thể được phục vụ qua PHP-FPM/FastCGI hoặc đứng sau một HTTP server khác. Giao thức phụ thuộc **listener cụ thể mà Nginx kết nối tới**, không phụ thuộc đuôi file hoặc tên framework.

## 3. HTTP proxy: Nginx tạo request HTTP tới backend

### 3.1. Cách truyền dữ liệu

Khi Nginx dùng `proxy_pass http://127.0.0.1:3000;`, nó kết nối đến backend HTTP và gửi request theo giao thức HTTP: có method, đường dẫn, phiên bản giao thức, headers và body (nếu có). Backend tạo một HTTP response gồm status, headers và nội dung; Nginx đọc response rồi chuyển tới client.

```text
Client gửi:
GET /api/users?active=1 HTTP/1.1
Host: app.lab.test

Nginx gửi tới HTTP backend (minh họa):
GET /api/users?active=1 HTTP/1.1
Host: app.lab.test
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: http
```

HTTP request thực tế do Nginx sinh ra có thể có thêm các headers khác. HTTP/1.1 phía upstream được chọn bằng `proxy_http_version 1.1` khi cần, vì phiên bản HTTP proxy mặc định của nhiều phiên bản Nginx là 1.0; phải xem cấu hình và phiên bản thật nếu phụ thuộc hành vi cụ thể.

### 3.2. Cấu hình mẫu

Giả sử backend HTTP lắng nghe ở `127.0.0.1:3000` và Nginx nhận request ở `127.0.0.1:18080`. Khối sau đặt trong ngữ cảnh `http`, chẳng hạn file được include từ `http { ... }`:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name http.lab.test;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

Trong ví dụ này, URI `/orders?id=5` thường được backend nhận nguyên dạng vì `proxy_pass` không có phần URI sau host/cổng và không có rewrite làm thay đổi URI.

Kiểm thử:

```bash
curl --noproxy '*' -i \
  --resolve 'http.lab.test:18080:127.0.0.1' \
  'http://http.lab.test:18080/orders?id=5'
```

Có thể kiểm tra trực tiếp backend HTTP bằng:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3000/orders?id=5'
```

Nếu gọi trực tiếp thành công nhưng qua Nginx trả lỗi, tập trung vào việc Nginx chọn `server`/`location` nào, giá trị `proxy_pass`, header forwarding và error log.

### 3.3. Dấu gạch chéo trong `proxy_pass`

Với prefix location `/api/`:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

Request `/api/users?id=5` thường đến backend dưới URI `/users?id=5`: phần `/api/` được thay bằng `/` từ `proxy_pass`.

Nếu thay bằng:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

backend thường nhận `/api/users?id=5` nếu không có rewrite trước đó. Đây là **cơ chế thay tiền tố URI của HTTP proxy**, không phải chuyển hướng HTTP 301/302 ngoài trình duyệt. Quy tắc với `rewrite`, regex location hoặc `proxy_pass` chứa biến có ngoại lệ; phải thử bằng request thực tế.

## 4. FastCGI: gửi tham số thực thi đến FastCGI server

### 4.1. Vì sao FastCGI khác HTTP?

FastCGI là giao thức trao đổi dữ liệu giữa web server và một chương trình hoặc trình quản lý tiến trình ứng dụng tồn tại lâu dài. Nó dùng các bản ghi có cấu trúc để mang **tham số CGI**, luồng dữ liệu request và response. FastCGI tránh phải khởi chạy một tiến trình CGI mới cho từng request như CGI truyền thống.

Trong hệ PHP phổ biến:

```text
Client -- HTTP/HTTPS --> Nginx
                            |
                            | FastCGI
                            v
                     PHP-FPM pool
                            |
                            v
                      index.php
```

**PHP-FPM không mặc định là một HTTP server.** Nếu pool PHP-FPM đang nghe FastCGI ở `127.0.0.1:9000` hoặc Unix socket, dùng `fastcgi_pass`. Không dùng `proxy_pass http://127.0.0.1:9000;` để gọi trực tiếp listener FastCGI.

Ngoài PHP-FPM, các chương trình khác cũng có thể triển khai FastCGI; tên giao thức không có nghĩa chỉ PHP được dùng.

### 4.2. Tham số mà backend cần

FastCGI server cần biết script nào phải chạy và request nào đang được xử lý. Nginx truyền thông tin qua `fastcgi_param`, ví dụ:

| Tham số | Vai trò |
| --- | --- |
| `SCRIPT_FILENAME` | Đường dẫn file script tuyệt đối mà runtime cần thực thi |
| `SCRIPT_NAME` | Tên script tương ứng với request |
| `REQUEST_METHOD` | GET, POST, PUT, ... |
| `QUERY_STRING` | Query string hiện tại |
| `CONTENT_TYPE` | Kiểu nội dung request body |
| `CONTENT_LENGTH` | Độ dài body theo request |
| `DOCUMENT_ROOT` | Thư mục gốc web |
| `REMOTE_ADDR` | IP của peer mà Nginx nhận, tùy thiết lập real IP |

Nhiều hệ Nginx cung cấp file `fastcgi_params` hoặc `fastcgi.conf` gồm các tham số thông dụng. **Nội dung hai file không hoàn toàn giống nhau trên mọi bản phân phối**. Đặc biệt cần kiểm tra liệu `SCRIPT_FILENAME` đã tồn tại trong file được include hay chưa, để không vô tình thiết lập trùng hoặc sai đường dẫn.

### 4.3. Cấu hình PHP-FPM với `fastcgi_pass`

Giả sử ứng dụng có public root là `/srv/php-lab/public`, file `index.php` có thật và PHP-FPM đã được cấu hình để nghe Unix socket `/run/php/php-fpm.sock`. **Đường dẫn socket chỉ là giả định trong lab**; đường dẫn thực có thể là `/run/php/php8.3-fpm.sock`, `/run/php-fpm/www.sock` hoặc đường dẫn khác.

```nginx
server {
    listen 127.0.0.1:18081;
    server_name php.lab.test;
    root /srv/php-lab/public;
    index index.php;

    location / {
        try_files $uri $uri/ /index.php$is_args$args;
    }

    # Chỉ cho phép thực thi script PHP có thật trong public root.
    location ~ \.php$ {
        try_files $uri =404;

        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;

        fastcgi_pass unix:/run/php/php-fpm.sock;
        fastcgi_connect_timeout 3s;
        fastcgi_read_timeout 30s;
    }
}
```

Để xem kết quả, có thể tạo file `/srv/php-lab/public/index.php` trong **môi trường lab**:

```php
<?php
header('Content-Type: text/plain; charset=utf-8');
echo "php-fpm working\n";
echo "method=" . $_SERVER['REQUEST_METHOD'] . "\n";
echo "path=" . $_SERVER['REQUEST_URI'] . "\n";
```

Phải cấp quyền đọc cần thiết cho user chạy PHP-FPM và phù hợp với cấu hình web root. **Không mở quyền ghi bừa bãi hoặc đặt tệp upload vào thư mục cho phép thực thi script.**

Kiểm thử từ client:

```bash
curl --noproxy '*' -i \
  --resolve 'php.lab.test:18081:127.0.0.1' \
  'http://php.lab.test:18081/index.php?topic=nginx'
```

Nginx nhận HTTP, kiểm tra đường dẫn script và chuyển request **bằng FastCGI** đến PHP-FPM. Client vẫn nhận HTTP response thông thường. Không thể kết luận FastCGI listener hoạt động bằng `curl http://127.0.0.1:9000/`, vì curl gửi HTTP chứ không phải bản ghi FastCGI.

### 4.4. An toàn khi chuyển script

Các lỗi thực tế hay xảy ra gồm:

- **Sai `SCRIPT_FILENAME`:** trỏ tới script không tồn tại, sai thư mục root hoặc lỗi khi dùng `alias`. Hậu quả có thể là thông báo “Primary script unknown”, lỗi 404 hoặc 502 tùy tình huống.
- **Sai socket hoặc quyền socket:** Nginx không kết nối tới PHP-FPM, thường thấy 502 và lỗi kết nối hoặc permission denied trong error log.
- **Bật thực thi PHP trên tệp không đáng tin:** nếu URL upload có thể trở thành script PHP, nguy cơ thực thi mã ngoài ý muốn rất cao. Phải giới hạn location thực thi và tách vùng upload.
- **Xử lý `PATH_INFO` sai:** ứng dụng có thể cần tách phần đường dẫn script và phần path bổ sung. Nếu dùng `fastcgi_split_path_info`, phải hiểu regex và quy tắc xử lý URI, tuyệt đối không lấy đường dẫn không kiểm soát rồi đưa thẳng vào `SCRIPT_FILENAME`.
- **Tham số trùng lặp:** include file tham số có sẵn `SCRIPT_FILENAME` rồi khai báo lặp có thể gây hành vi khó đoán. Kiểm tra cấu hình đã nạp bằng `nginx -T`.

`try_files $uri =404` trong location PHP là một lớp kiểm tra file có thật; nó không thay thế chính sách bảo mật thư mục và cấu hình PHP-FPM.

## 5. uWSGI: phân biệt tên phần mềm với giao thức uwsgi

### 5.1. WSGI, uWSGI và uwsgi không đồng nhất

Có ba thuật ngữ thường bị gọi lẫn nhau:

- **WSGI (Web Server Gateway Interface):** đặc tả giao diện giữa Python web application và server Python; ứng dụng nhận đối tượng environment và một callback phản hồi. Đây là **giao diện phần mềm**, không phải giao thức mạng mà Nginx nói chuyện trực tiếp.
- **uWSGI:** phần mềm application server có thể chạy ứng dụng Python WSGI và hỗ trợ nhiều kiểu socket/giao thức.
- **uwsgi:** tên **giao thức trên dây** mà Nginx dùng khi cấu hình `uwsgi_pass`. Nó là một giao thức riêng, không phải HTTP.

Một uWSGI process có thể mở **listener uwsgi** hoặc **listener HTTP**. Việc lựa chọn chỉ thị Nginx phải dựa trên listener đang dùng:

| uWSGI được cấu hình nghe | Giao thức phía backend | Cấu hình Nginx |
| --- | --- | --- |
| `socket = 127.0.0.1:3031` (kiểu uwsgi) | uwsgi | `uwsgi_pass 127.0.0.1:3031;` |
| `http-socket = 127.0.0.1:3031` (kiểu HTTP) | HTTP | `proxy_pass http://127.0.0.1:3031;` |

Đường kết nối và cổng có thể giống nhau; **giao thức thực tế của listener** mới quyết định cách cấu hình. Không suy rằng cứ là Python thì cần `uwsgi_pass`; Gunicorn hoặc ASGI server có HTTP listener dùng `proxy_pass`.

### 5.2. Cấu hình Nginx với listener uwsgi

Giả sử một uWSGI server đã chạy và nhận giao thức uwsgi ở `127.0.0.1:3031`:

```nginx
server {
    listen 127.0.0.1:18082;
    server_name python.lab.test;

    location / {
        include uwsgi_params;
        uwsgi_pass 127.0.0.1:3031;
        uwsgi_connect_timeout 3s;
        uwsgi_read_timeout 30s;
    }
}
```

File `uwsgi_params` của Nginx cung cấp tập tham số thông thường (chẳng hạn `REQUEST_METHOD`, `QUERY_STRING`, `PATH_INFO`, `SERVER_NAME`). Nếu backend cần thêm một giá trị cụ thể:

```nginx
uwsgi_param APP_ENV lab;
```

Chỉ thị tham số bổ sung phải nằm trong ngữ cảnh phù hợp và tương thích với cách include các tham số hiện có. Không gắn nhầm `proxy_set_header` để thay thế `uwsgi_param`: đó là hai cơ chế dành cho hai giao thức khác nhau.

Có thể kiểm thử HTTP phía trước bằng:

```bash
curl --noproxy '*' -i \
  --resolve 'python.lab.test:18082:127.0.0.1' \
  'http://python.lab.test:18082/health'
```

**Điều kiện:** Listener uWSGI ở cổng 3031 đã chạy và ứng dụng có route `/health`. Nếu không có, Nginx có thể trả lỗi upstream. Cấu hình Nginx không tự tạo ra ứng dụng uWSGI.

### 5.3. Minh họa ứng dụng WSGI tối thiểu

Một file Python WSGI có thể định nghĩa callable:

```python
def application(environ, start_response):
    method = environ.get("REQUEST_METHOD", "?")
    path = environ.get("PATH_INFO", "/")
    body = (method + " " + path + "\n").encode("utf-8")

    start_response("200 OK", [
        ("Content-Type", "text/plain; charset=utf-8"),
        ("Content-Length", str(len(body)))
    ])
    return [body]
```

Có thể cấu hình uWSGI chạy callable trên listener uwsgi, ví dụ với binary có hỗ trợ Python và tùy chọn tương ứng:

```bash
uwsgi --socket 127.0.0.1:3031 \
  --wsgi-file app.py --callable application \
  --master --processes 1
```

Đây là ví dụ lab; lệnh có thể cần cài uWSGI và plugin Python phù hợp. Trong production cần service manager, quyền chạy riêng và cấu hình xử lý tín hiệu, log, giới hạn tài nguyên. Nếu chuyển sang `--http-socket 127.0.0.1:3031`, **phải đổi Nginx sang HTTP `proxy_pass`**, không giữ `uwsgi_pass`.

### 5.4. Khi nào nên chọn uwsgi?

Chọn `uwsgi_pass` khi backend **đã chủ động xuất giao thức uwsgi** và vận hành nhóm ứng dụng theo cơ chế đó. Nếu backend HTTP có sẵn, `proxy_pass` là lựa chọn trực tiếp hơn và dễ kiểm thử độc lập. Nếu triển khai một ASGI application (như ứng dụng cần WebSocket), không tự suy rằng giao thức uwsgi là lựa chọn phù hợp; cần xem server/framework và giao thức listener thực tế.

## 6. SCGI: một giao thức khác để chuyển tham số CGI

### 6.1. SCGI hoạt động ra sao?

**SCGI (Simple Common Gateway Interface)** là giao thức truyền các biến môi trường CGI và body tới ứng dụng server lâu dài. Phần tham số được mã hóa dạng **netstring** và phía server phải hiểu định dạng SCGI. Nó ít gặp trong các stack web mới nhưng vẫn có mặt ở một số ứng dụng hoặc hệ thống tích hợp cũ.

Với SCGI, Nginx **không** gửi HTTP request line như `GET / HTTP/1.1` đến upstream. Nó đóng gói metadata theo SCGI, chuyển body và chờ phản hồi do SCGI server tạo.

```text
Client HTTP
     |
     v
   Nginx
     |
     | SCGI: tham số CGI + request body
     v
 SCGI backend :4000
```

### 6.2. Cấu hình mẫu

Giả sử một backend thực sự nói SCGI đã nghe tại `127.0.0.1:4000`:

```nginx
server {
    listen 127.0.0.1:18083;
    server_name scgi.lab.test;

    location / {
        include scgi_params;
        scgi_pass 127.0.0.1:4000;
        scgi_connect_timeout 3s;
        scgi_read_timeout 30s;
    }
}
```

File `scgi_params` cần cung cấp các biến mà backend yêu cầu, thường có `REQUEST_METHOD`, `QUERY_STRING`, `CONTENT_LENGTH` và tham số đánh dấu `SCGI=1`. Trên một số hệ thống, file include có thể khác hoặc chưa tồn tại; kiểm tra cấu hình được include thực tế trước khi dùng. Nếu backend cần một tham số riêng:

```nginx
scgi_param APP_ENV lab;
```

Thêm tham số vào cùng ngữ cảnh chứa các tham số SCGI cần thiết; không vô tình xóa các tham số bắt buộc. Ví dụ này **không cài SCGI backend**. Nếu không có listener SCGI tại cổng 4000, request tới Nginx sẽ thất bại dù cú pháp `scgi_pass` đúng.

Kiểm tra từ client thông qua Nginx:

```bash
curl --noproxy '*' -i \
  --resolve 'scgi.lab.test:18083:127.0.0.1' \
  'http://scgi.lab.test:18083/health'
```

`curl http://127.0.0.1:4000/` không phải phép thử giao thức SCGI hợp lệ. Cần công cụ hoặc server nói SCGI thật để kiểm tra trực tiếp listener này.

### 6.3. Cách chọn SCGI trong dự án mới

SCGI thường là lựa chọn do **hợp đồng giao thức của ứng dụng hiện hữu** quyết định. Nếu đang viết backend mới và HTTP đã đáp ứng yêu cầu, HTTP upstream thường dễ triển khai, quan sát, kiểm thử và tích hợp với các công cụ chuẩn hơn. Không chuyển một backend SCGI sang `proxy_pass` bằng cách chỉ sửa một dòng trong Nginx; trước tiên phải thay hoặc bổ sung listener HTTP tương ứng ở phía ứng dụng.

## 7. Chỉ thị cùng vai trò nhưng khác tên và semantics

Bốn module Nginx có nhiều chỉ thị tương tự về mục đích, nhưng **không dùng chung prefix**. Ví dụ:

| Nhu cầu | HTTP | FastCGI | uwsgi | SCGI |
| --- | --- | --- | --- | --- |
| Chuyển đến backend | `proxy_pass` | `fastcgi_pass` | `uwsgi_pass` | `scgi_pass` |
| Thêm metadata/parameter | `proxy_set_header` | `fastcgi_param` | `uwsgi_param` | `scgi_param` |
| Timeout kết nối | `proxy_connect_timeout` | `fastcgi_connect_timeout` | `uwsgi_connect_timeout` | `scgi_connect_timeout` |
| Timeout đọc upstream | `proxy_read_timeout` | `fastcgi_read_timeout` | `uwsgi_read_timeout` | `scgi_read_timeout` |
| Timeout gửi upstream | `proxy_send_timeout` | `fastcgi_send_timeout` | `uwsgi_send_timeout` | `scgi_send_timeout` |
| Buffer response | `proxy_buffering` | `fastcgi_buffering` | `uwsgi_buffering` | `scgi_buffering` |

Các timeout “send” và “read” thường giới hạn khoảng thời gian giữa những lần ghi/đọc liên tiếp, **không phải tổng thời gian request**. Vì thế đặt `*_read_timeout 30s` không nhất thiết khiến request bị ngắt sau đúng 30 giây nếu upstream liên tục gửi dữ liệu.

### 7.1. Tham số không phải HTTP headers thông thường

Trong HTTP, Nginx có thể chuyển hoặc sửa header như:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

Trong FastCGI, uwsgi và SCGI, server phía sau thường nhận metadata dạng **tham số giao thức/biến môi trường**, chẳng hạn:

```nginx
fastcgi_param REQUEST_METHOD $request_method;
uwsgi_param REQUEST_METHOD $request_method;
scgi_param REQUEST_METHOD $request_method;
```

Ba dòng trên chỉ minh họa **ba ngữ cảnh backend khác nhau**, không được gom vào một location để cùng xử lý một request. Các file `fastcgi_params`, `uwsgi_params` và `scgi_params` thường có các tham số nền. Luôn kiểm tra file có tồn tại, các biến bắt buộc và quy tắc override kế thừa của mỗi module.

Một ứng dụng sử dụng `HTTP_X_FORWARDED_FOR` hoặc biến tương đương phải xử lý chuỗi IP theo **proxy tin cậy**. Tham số/header được gửi từ client có thể bị làm giả; chỉ dựa vào giá trị tự khai để phân quyền hoặc ghi nhận IP thật là không an toàn.

### 7.2. URI và script: hai cơ chế khác nhau

Với `proxy_pass`, điểm dễ sai là **phần URI phía sau upstream** và tiền tố `location`. Với FastCGI phục vụ script, điểm dễ sai hơn là **mapping từ URI client sang `SCRIPT_FILENAME`, `SCRIPT_NAME` và có thể là `PATH_INFO`**.

Đối với uwsgi/SCGI, backend thường dùng các tham số như `PATH_INFO`, `SCRIPT_NAME` và `QUERY_STRING` theo hợp đồng ứng dụng. Không tự áp dụng quy tắc thay tiền tố URI của `proxy_pass http://backend/` vào `uwsgi_pass` hay `scgi_pass`.

### 7.3. Có thể sử dụng `upstream` với các giao thức khác

`upstream` định nghĩa một nhóm địa chỉ backend trong ngữ cảnh `http`, nhưng chỉ thị tiêu thụ nhóm đó vẫn phải khớp giao thức của backend:

```nginx
upstream php_pool {
    server unix:/run/php/php-fpm.sock;
}

# Trong location PHP tương ứng:
fastcgi_pass php_pool;
```

Đây là **đoạn minh họa hai ngữ cảnh**: `upstream` thuộc `http`, còn `fastcgi_pass` phải nằm trong location/handler phù hợp và có bộ FastCGI params đầy đủ. Một group có nhiều backend có thể dùng cùng cơ chế cân bằng tải, nhưng tất cả member của group phải nhận đúng giao thức mà chỉ thị pass sử dụng.

## 8. Unix socket, TCP và TLS

### 8.1. Hai kiểu địa chỉ upstream

Có thể chọn TCP:

```nginx
proxy_pass   http://127.0.0.1:3000;
fastcgi_pass 127.0.0.1:9000;
uwsgi_pass   127.0.0.1:3031;
scgi_pass    127.0.0.1:4000;
```

Hoặc Unix socket khi các tiến trình chạy trên cùng máy:

```nginx
fastcgi_pass unix:/run/php/php-fpm.sock;
uwsgi_pass   unix:/run/uwsgi/app.sock;
scgi_pass    unix:/run/scgi/app.sock;
```

Mỗi dòng trên là ví dụ cho **loại location riêng**; địa chỉ/socket phải đúng với backend đã mở. Tên socket trong tài liệu không có nghĩa file đó đã tồn tại.

**TCP** dễ dùng khi Nginx và backend ở các máy/container khác nhau; **Unix socket** tiện khi chúng cùng host và không cần mở cổng TCP. Unix socket phụ thuộc đường dẫn và quyền truy cập file/socket; lỗi permission có thể tạo 502 dù backend vẫn chạy.

### 8.2. HTTPS đến Nginx không thay đổi giao thức upstream

```text
Client -- HTTPS --> Nginx -- FastCGI --> PHP-FPM
Client -- HTTPS --> Nginx -- uwsgi ---> uWSGI server
Client -- HTTPS --> Nginx -- HTTP ----> HTTP backend
```

TLS ở cạnh client có thể kết thúc tại Nginx. Đường Nginx → backend cần được đặt trong vùng tin cậy và bảo vệ tương ứng. Với HTTP upstream, khi cần mã hóa và xác thực upstream có thể dùng `proxy_pass https://...` kèm cấu hình xác minh chứng chỉ. **Không thể chuyển một FastCGI/uwsgi/SCGI listener thành HTTPS HTTP server bằng cách thay `pass` thành `proxy_pass https://...`**: backend phải có listener hỗ trợ giao thức mới.

Nếu cần mã hóa một giao thức không phải HTTP trên mạng không tin cậy, dùng giải pháp vận chuyển bảo mật tương thích với giao thức, hạ tầng và phiên bản thực tế; không giả định các module có cùng tính năng TLS như HTTP proxy.

## 9. Cách xác minh đúng giao thức ở máy thật

### 9.1. Kiểm tra cấu hình Nginx và module

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

- `nginx -v`: phiên bản.
- `nginx -V`: tham số biên dịch, module tích hợp và một phần thông tin build; các module động có thể cần được nạp riêng.
- `nginx -t`: kiểm tra cú pháp và khả năng mở một số tài nguyên cần thiết.
- `nginx -T`: in cấu hình Nginx hợp nhất từ các file include.

Nếu xuất hiện `unknown directive "uwsgi_pass"` hoặc lỗi module khác, kiểm tra Nginx build, các module được cài và việc nạp module. Nếu `include uwsgi_params` không tìm thấy file, kiểm tra đường dẫn config/include của gói; không đổi bừa thành file tham số của giao thức khác.

### 9.2. Xác định listener thực sự của backend

Dùng lệnh trên Linux:

```bash
sudo ss -lntp
sudo ss -xlpn
```

Các lệnh này cho thấy TCP listeners và một số Unix socket đang lắng nghe. Từ đó đối chiếu với cấu hình backend:

- Listener `127.0.0.1:3000` của HTTP app → `proxy_pass http://127.0.0.1:3000;`.
- Listener FastCGI của PHP-FPM → `fastcgi_pass` đúng TCP port hoặc Unix socket.
- Listener uWSGI kiểu `socket` → `uwsgi_pass`; nếu uWSGI kiểu `http-socket` → `proxy_pass`.
- Listener SCGI → `scgi_pass`.

**Chỉ nhìn cổng không đủ để biết giao thức.** Cổng 9000 hay 3031 có thể được ứng dụng tự chọn lại cho bất kỳ listener nào. Đọc cấu hình và log khởi động của backend để xác nhận.

### 9.3. Kiểm tra bằng curl đúng chỗ

Curl chuẩn có thể gọi **Nginx qua HTTP**, hoặc gọi trực tiếp **HTTP backend**. Nó không thể tự suy đoán hay gửi FastCGI, uwsgi, SCGI chỉ vì đổi URL.

Ví dụ:

```bash
curl --noproxy '*' -i \
  --resolve 'php.lab.test:18081:127.0.0.1' \
  'http://php.lab.test:18081/index.php'
```

Lệnh có giá trị vì **Nginx nhận HTTP từ curl**, rồi dùng `fastcgi_pass` tới PHP-FPM. Nếu backend không nói HTTP, đừng dùng kết quả `curl http://backend-socket:port` để kết luận nó bị hỏng.

Khi cần kiểm tra backend trực tiếp, dùng công cụ giao thức chuyên dụng hoặc log/runtime phù hợp; với PHP-FPM, có thể xem service status, socket và log pool. Với uWSGI/SCGI, xem log server và kiểm tra listener/ứng dụng bằng giao thức tương ứng.

## 10. Chẩn đoán lỗi khi cấu hình sai giao thức

Một quy trình bền vững là phân biệt **kết nối**, **giao thức**, **tham số**, rồi **ứng dụng**.

| Hiện tượng | Khả năng | Hướng xác minh |
| --- | --- | --- |
| HTTP 502 khi backend tắt | Connection refused hoặc Unix socket không tồn tại | `ss -lntp`, `ss -xlpn`, log backend và error log Nginx |
| HTTP 502 kèm `permission denied` | Nginx không truy cập được Unix socket | Quyền/owner/group của socket và thư mục cha; policy OS |
| HTTP 502 / upstream trả header không hợp lệ | Chọn sai giao thức, backend trả dữ liệu không đúng format hoặc đóng sớm | Đối chiếu listener protocol với `*_pass`, xem error log |
| HTTP 504 | Nginx chờ kết nối hoặc response upstream quá giới hạn | Các chỉ thị `*_connect_timeout` và `*_read_timeout`, log độ trễ |
| PHP trả `Primary script unknown` hoặc 404 | `SCRIPT_FILENAME` sai, script không tồn tại | Kiểm tra `root`, `fastcgi_script_name`, file thực tế, PHP-FPM log |
| HTTP backend nhận sai path | Sai dấu `/` ở `proxy_pass` hoặc rewrite | Ghi nhận request URI tại backend, so với cấu hình `location` |
| uWSGI backend không nhận request | Dùng `uwsgi_pass` cho HTTP listener hoặc ngược lại | Xem `socket` / `http-socket` và log uWSGI |
| SCGI trả lỗi dù TCP mở | Backend không nói SCGI hoặc thiếu tham số | Xác minh giao thức listener và `scgi_params` |
| Header IP/host sai | Thiếu cấu hình forwarded headers/params hoặc proxy phía trước | Xem metadata backend nhận, danh sách proxy tin cậy |
| 404/403 từ ứng dụng | Route không tồn tại hoặc policy từ chối | Log ứng dụng và access log upstream; không mặc định quy lỗi cho Nginx |

### 10.1. Log và thông tin upstream dùng chung

Có thể định nghĩa một log format chung ở **ngữ cảnh `http`**:

```nginx
log_format upstream_lab
    'host=$host request="$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';
```

Trong `server` hoặc `location` có thể dùng:

```nginx
access_log /var/log/nginx/upstream-lab-access.log upstream_lab;
```

`$upstream_addr`, `$upstream_status` và `$upstream_response_time` có ích với nhiều loại upstream; chúng cho thấy Nginx đã cố gọi địa chỉ nào, nhận mã gì và mất bao lâu. Khi một request không đi tới backend, giá trị upstream có thể là dấu `-`.

Kiểm tra lỗi:

```bash
sudo tail -n 100 /var/log/nginx/error.log
sudo journalctl -u nginx -n 100 --no-pager
```

Đường dẫn log có thể khác theo bản cài. Không bật log chứa cookie/token nhạy cảm chỉ để debug giao thức. Đầu ra `nginx -T` cũng có thể chứa bí mật cấu hình; kiểm duyệt trước khi chia sẻ.

### 10.2. Quy trình chẩn đoán sáu bước

1. **Chỉ ra listener:** Ứng dụng chạy ở IP/cổng hay Unix socket nào? Nó nói giao thức gì?
2. **Kiểm tra hoạt động:** Tiến trình còn chạy không, socket có mở không, Nginx có quyền kết nối không?
3. **Đối chiếu chỉ thị:** HTTP ↔ `proxy_pass`; FastCGI ↔ `fastcgi_pass`; uwsgi ↔ `uwsgi_pass`; SCGI ↔ `scgi_pass`.
4. **Kiểm tra tham số:** Với HTTP xem Host, method, URI và header; với FastCGI/uWSGI/SCGI xem include params, `SCRIPT_FILENAME` hoặc `PATH_INFO` khi có.
5. **Kiểm tra response:** `curl -i` vào Nginx, đối chiếu mã 4xx/5xx với access/error log và log ứng dụng.
6. **Khoanh vùng timeout hoặc logic:** Nếu đã qua bước kết nối và giao thức, xem tốc độ backend, route, quyền file và chính sách ứng dụng.

Không “sửa” 502 bằng cách tăng timeout khi backend trả dữ liệu sai giao thức: timeout lớn không thể biến HTTP thành FastCGI hoặc ngược lại.

## 11. Bài thực hành so sánh

### Bài 1 — Nhận diện giao thức từ mô tả

Với mỗi tình huống, chọn chỉ thị và lý do:

| Tình huống | Chỉ thị phù hợp |
| --- | --- |
| Node.js mở HTTP trên TCP 3000 | `proxy_pass http://127.0.0.1:3000;` |
| PHP-FPM mở FastCGI trên Unix socket | `fastcgi_pass unix:/đường-dẫn-socket;` |
| uWSGI mở `--socket 127.0.0.1:3031` | `uwsgi_pass 127.0.0.1:3031;` |
| uWSGI mở `--http-socket 127.0.0.1:3031` | `proxy_pass http://127.0.0.1:3031;` |
| Ứng dụng cũ có SCGI listener ở cổng 4000 | `scgi_pass 127.0.0.1:4000;` |

Giải thích vì sao tên ngôn ngữ hoặc framework không đủ để chọn giao thức.

### Bài 2 — Chạy HTTP proxy

Dùng backend HTTP ở cổng 3000, tạo virtual host cổng 18080 theo mục 3, chạy `nginx -t`, reload và `curl --resolve` vào Nginx. So sánh đường dẫn client gửi với đường dẫn backend nhận. Sau đó đổi `proxy_pass` có phần URI `/` trong `location /api/` và quan sát backend nhận đường dẫn gì.

### Bài 3 — PHP-FPM và FastCGI

Nếu môi trường có PHP-FPM, xác định đường dẫn socket thật, script index và file tham số của Nginx. Thực hiện request qua `php.lab.test:18081`, ghi nhận status và nội dung. Cố tình dùng sai đường dẫn socket trên **máy lab** rồi đọc error log, sửa về đường dẫn chính xác. Kiểm tra sự khác biệt giữa lỗi “socket không tồn tại” và “Primary script unknown”.

### Bài 4 — uWSGI dùng hai kiểu listener

Nếu có uWSGI và Python WSGI application, chạy thử một listener uwsgi và xác nhận `uwsgi_pass` thành công. Sau đó dùng listener HTTP trên cổng khác, chuyển Nginx sang `proxy_pass`. Ghi lại tại sao dùng chéo hai chỉ thị có thể dẫn tới 502 dù TCP vẫn kết nối được.

### Bài 5 — SCGI theo hợp đồng backend

Nếu đã có SCGI server, xác định `SCGI=1`, `CONTENT_LENGTH` và các tham số backend yêu cầu; cấu hình `scgi_pass` và kiểm thử qua Nginx. Nếu không có SCGI server trong lab, chỉ phân tích cấu hình và quy trình chẩn đoán; không giả lập thành công bằng một HTTP server.

### Ma trận nghiệm thu

| Bằng chứng | Kỳ vọng |
| --- | --- |
| Cấu hình `nginx -t` | PASS trên máy có đủ include và listener phù hợp |
| Phần giải thích | Phân biệt giao thức phía client và phía upstream |
| Giao thức | Chọn đúng chỉ thị cho HTTP, FastCGI, uwsgi, SCGI |
| Dữ liệu request | Giải thích HTTP headers và các CGI/uwsgi/SCGI parameters |
| URI và script | Phân biệt `proxy_pass` URI với `SCRIPT_FILENAME` của FastCGI |
| Xác minh | Biết khi nào curl trực tiếp backend là hợp lệ |
| Xử lý lỗi | Phân biệt sai socket, sai protocol, sai tham số và timeout |
| Vận hành | Có log/status và cách khôi phục cấu hình thử nghiệm |

## 12. Cách ghi nhớ và tài liệu tham khảo

Khi chuẩn bị một `location` mới, hãy hỏi: **“Ứng dụng phía sau đang nghe giao thức gì?”**. Từ câu trả lời đó, chọn bộ chỉ thị `*_pass`, `*_param` / `*_set_header` và `*_timeout` tương ứng. Sau đó mới kiểm tra đường dẫn, header/parameter, quyền socket và chính sách upstream.

Một ứng dụng nói HTTP có thể được gọi trực tiếp bằng curl. PHP-FPM/FastCGI, uwsgi và SCGI cần Nginx hoặc công cụ hiểu đúng giao thức. Khi xây dựng hệ thống có nhiều backend, `upstream` và các chức năng cân bằng tải có thể dùng chung ý tưởng quản lý địa chỉ, nhưng **mỗi đường đi vẫn cần khớp giao thức của backend**.

Tài liệu chính thức để tra lại cú pháp và các trường hợp đặc biệt:

- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_pass` và header HTTP.
- [NGINX HTTP FastCGI Module](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html) — `fastcgi_pass`, `fastcgi_param`, xử lý response FastCGI.
- [NGINX HTTP uWSGI Module](https://nginx.org/en/docs/http/ngx_http_uwsgi_module.html) — `uwsgi_pass` và `uwsgi_param`.
- [NGINX HTTP SCGI Module](https://nginx.org/en/docs/http/ngx_http_scgi_module.html) — `scgi_pass` và `scgi_param`.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — định nghĩa nhóm backend.
