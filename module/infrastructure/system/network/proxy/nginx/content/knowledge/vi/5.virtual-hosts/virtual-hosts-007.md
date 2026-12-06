# Chạy nhiều tên miền và nhiều ứng dụng trên cùng Nginx

## 1. Bài toán: một Nginx, nhiều website và backend

Một máy chủ Nginx có thể đồng thời phục vụ trang bán hàng, API, trang tài liệu và kênh WebSocket, dù các website dùng chung một địa chỉ IP công khai. Nginx nhận request ở một vài cổng như 80 và 443, chọn **virtual host** bằng tên miền, sau đó chọn cách xử lý đường dẫn và chuyển tiếp đến ứng dụng phù hợp.

Ví dụ hệ thống có ba tên miền:

| Tên miền công khai | Vai trò | Đích xử lý |
| --- | --- | --- |
| `app.example.com` | Giao diện người dùng | Ứng dụng frontend ở `127.0.0.1:3000` |
| `api.example.com` | REST API | Ứng dụng API ở `127.0.0.1:4000` |
| `docs.example.com` | Tài liệu tĩnh | Tệp trong `/srv/www/docs` |

Đây là ví dụ về **name-based virtual hosting**: nhiều hostname có thể dùng cùng IP/cổng nhưng nhận cấu hình riêng. Các địa chỉ `example.com` và `example.test` trong bài mang tính minh họa; khi triển khai cần dùng tên miền thực do bạn quản lý, DNS và chứng chỉ phù hợp.

Bài thuộc chương **Virtual host** của mô-đun **NETWORK_PROXY_NGINX**. Người học sẽ thực hành Nginx làm **web server và reverse proxy**, đồng thời thấy cách kiến trúc nhiều website liên quan đến `server_name`, `listen`, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Sau bài học, bạn có thể:

1. Vẽ và giải thích đường đi của request từ tên miền đến ứng dụng.
2. Định nghĩa nhiều HTTP `server` block trên cùng IP/cổng mà không xung đột.
3. Chọn giữa **tách ứng dụng theo subdomain** và **tách ứng dụng theo đường dẫn**.
4. Cấu hình reverse proxy với backend riêng và phân biệt URI phía client với URI phía upstream.
5. Tổ chức HTTPS, default host, log và kiểm thử từng website.
6. Xác định nguyên nhân khi một tên miền trả nhầm website, 404, 502 hoặc chứng chỉ TLS sai.

## 2. Sơ đồ kiến trúc và thứ tự định tuyến

~~~mermaid
flowchart LR
    C["Trình duyệt / ứng dụng di động"] --> D["DNS\nTên miền → IP"]
    D --> N["Nginx\ncùng IP:443"]
    N -->|"Host: app.example.com"| A["server: app.example.com"]
    N -->|"Host: api.example.com"| B["server: api.example.com"]
    N -->|"Host: docs.example.com"| T["server: docs.example.com"]
    A -->|"proxy_pass"| F["Frontend :3000"]
    B -->|"proxy_pass"| P["API :4000"]
    T -->|"root / try_files"| S[("Tệp tài liệu")]
~~~

Có ba quyết định khác nhau, diễn ra theo thứ tự logic:

1. **Kết nối đến đâu?** Client phân giải DNS và kết nối đến IP/cổng mà Nginx lắng nghe. Với HTTPS còn có bắt tay TLS.
2. **Thuộc website nào?** Nginx chọn HTTP virtual server theo địa chỉ/cổng, tên trong HTTP `Host` hoặc `:authority`, đồng thời có thể sử dụng TLS SNI ở bước bắt tay.
3. **Xử lý đường dẫn thế nào?** Trong server block đã chọn, `location` quyết định trả tệp, chuyển hướng, proxy tới ứng dụng hay trả lỗi.

Điểm quan trọng là **`server_name` chọn website, `location` chọn cách xử lý URI trong website đó, còn `proxy_pass` chọn đích backend**. Nhiều website không nhất thiết phải có nhiều tiến trình Nginx hoặc mỗi tên miền một IP.

Một ví dụ request:

~~~http
GET /v1/products HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Nếu kết nối đến Nginx trên cổng đã cấu hình cho `api.example.com`, request vào server block API. Sau đó `location /` có thể proxy đến `127.0.0.1:4000`. Frontend `app.example.com` và tài liệu `docs.example.com` không tham gia xử lý request này dù dùng chung listener.

## 3. DNS, IP, cổng và server block: điều kiện để nhiều tên miền cùng hoạt động

### 3.1. Các tên miền có thể trỏ đến cùng IP

Ví dụ bản ghi DNS:

~~~text
app.example.com   A    203.0.113.10
api.example.com   A    203.0.113.10
docs.example.com  A    203.0.113.10
~~~

`203.0.113.10` là IP dành cho tài liệu ví dụ. Trong triển khai thực, dùng IP được gán hợp lệ cho máy hoặc load balancer. Có thể sử dụng bản ghi `AAAA` cho IPv6 hoặc `CNAME` theo thiết kế DNS, miễn client cuối cùng kết nối được tới Nginx.

**DNS giúp tìm địa chỉ kết nối; DNS không tự chọn `server { ... }` của Nginx.** Sau khi kết nối, client vẫn gửi tên máy chủ trong request HTTP và thường gửi SNI với HTTPS.

### 3.2. Một địa chỉ/cổng có nhiều server block

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_pass http://127.0.0.1:4000;
    }
}
~~~

Đây là **hai server block** cùng dùng cổng 80, nhưng khác `server_name`. Nginx không mở một listener TCP riêng cho mỗi tên miền theo mô hình này. Số socket hệ điều hành thực tế còn phụ thuộc cấu hình bind, địa chỉ và các tùy chọn như `reuseport`.

Một website logic cũng có thể dùng **hai server block**, chẳng hạn một block ở cổng 80 để redirect và một block ở cổng 443 để phục vụ HTTPS. Vì vậy số hostname, số server block và số socket không có quan hệ một-một.

### 3.3. Cổng của Nginx khác cổng backend

| Thành phần | Địa chỉ/cổng | Ý nghĩa |
| --- | --- | --- |
| Listener công khai Nginx | `203.0.113.10:443` | Điểm client gửi HTTPS request đến. |
| Frontend nội bộ | `127.0.0.1:3000` | Đích kết nối mà Nginx tạo tới frontend. |
| API nội bộ | `127.0.0.1:4000` | Đích kết nối mà Nginx tạo tới API. |
| Nginx lab | `127.0.0.1:8080` | Listener chỉ cho thử nghiệm cục bộ. |

Các ứng dụng backend không nhất thiết phải lắng nghe trên IP công khai. Đặt chúng ở loopback hoặc mạng nội bộ có kiểm soát giúp giảm điểm truy cập trực tiếp từ bên ngoài. Nhưng `127.0.0.1` có nghĩa là **loopback của môi trường mạng chứa tiến trình Nginx**: nếu Nginx và backend ở hai container khác nhau, `127.0.0.1:4000` trong container Nginx **không** tự trỏ tới container API.

### 3.4. Ngữ cảnh cấu hình

HTTP virtual server nằm trong `http { ... }`. Các directive như `upstream`, `map`, `log_format`, `limit_req_zone` thường khai báo ở `http`; `listen` và `server_name` nằm trong `server`; `proxy_pass` thường nằm trong `location`.

Nếu tệp `/etc/nginx/conf.d/multi-site.conf` đã được `include` **bên trong `http`**, hãy viết trực tiếp các khối `upstream` và `server`, **không lồng thêm `http { ... }`**.

Kiểm tra cấu hình hiệu lực:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -T` in cả nội dung tệp được include; đầu ra có thể chứa giá trị nhạy cảm trong cấu hình nên cần rà soát trước khi chia sẻ. Đường dẫn file phụ thuộc gói cài: có môi trường dùng `conf.d/*.conf`, có môi trường dùng `sites-available` và symlink trong `sites-enabled`. Tệp chỉ có hiệu lực nếu thực sự được include vào cấu hình mà instance Nginx đang chạy.

## 4. Thực hành: ba tên miền trên cùng Nginx, dùng HTTP cục bộ

Ví dụ này **tách biệt khỏi production**: Nginx nhận HTTP ở `127.0.0.1:8080`, phục vụ ba hostname khác nhau. Bạn không phải chỉnh DNS công khai hoặc có chứng chỉ TLS để quan sát cơ chế chọn virtual host.

**Điều kiện chuẩn bị:** Nginx đã cài và có cấu hình `http` hợp lệ; một frontend đang lắng nghe ở `127.0.0.1:3000`; một API ở `127.0.0.1:4000`; thư mục `/srv/www/docs` có tệp `index.html` và worker Nginx có quyền đọc. Nếu thiếu backend, các endpoint proxy có thể trả 502; các phản hồi tĩnh vẫn có thể hoạt động.

### 4.1. Tạo các nhóm upstream

Trong ngữ cảnh `http`:

~~~nginx
upstream frontend_app {
    server 127.0.0.1:3000;
}

upstream backend_api {
    server 127.0.0.1:4000;
}
~~~

`frontend_app` và `backend_api` là tên nhóm backend. Nhiều ứng dụng được phân biệt rõ ràng, dễ bổ sung nhiều server trong từng nhóm để cân bằng tải về sau.

### 4.2. Khối mặc định cho hostname lạ

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    default_type text/plain;
    return 404 "Unknown virtual host\n";
}
~~~

`default_server` thuộc tham số `listen` và xác định block nhận request không khớp hostname khác trên cùng tập địa chỉ/cổng. `server_name _;` chỉ là một tên placeholder, **không phải wildcard đặc biệt**.

Trong production HTTPS, việc xử lý tên không hợp lệ còn phải xét bước TLS/SNI và chứng chỉ trước khi HTTP request được đọc.

### 4.3. Virtual host frontend

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://frontend_app;
    }
}
~~~

Mọi HTTP request đến hostname `app.example.test` trên listener này được xử lý theo server block frontend, trừ khi các `location` khác được khai báo và khớp ưu tiên hơn.

`proxy_set_header Host $host;` giúp backend biết hostname mà Nginx xử lý. `X-Forwarded-For` có thể chứa danh sách IP qua nhiều proxy; ứng dụng không nên tin tùy ý header này nếu chưa xác định những proxy được phép cung cấp thông tin.

### 4.4. Virtual host API

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name api.example.test;

    access_log /var/log/nginx/api-access.log;
    error_log  /var/log/nginx/api-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://backend_api;
    }
}
~~~

Dù request cùng gửi đến `127.0.0.1:8080`, hostname `api.example.test` khiến nó vào block API, rồi đi đến cổng 4000. Nếu frontend và API đều có đường dẫn `/health`, hai endpoint có thể trả kết quả khác nhau vì thuộc hai ứng dụng khác nhau.

### 4.5. Virtual host tài liệu tĩnh

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name docs.example.test;

    root /srv/www/docs;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Ở đây Nginx đọc tệp trực tiếp từ filesystem, không cần `proxy_pass`. URI `/guide/start.html` được ánh xạ tới tệp dưới `/srv/www/docs` theo `root` và quy tắc xử lý URI của Nginx.

Các ví dụ ở mục 4.1–4.5 là **những mảnh cấu hình được ghép cùng ngữ cảnh `http`**. Không đặt lại các khối `upstream` hoặc server block trùng tên ở nhiều tệp include. Chỉ tạo một default server cho cùng nhóm `listen`.

### 4.6. Kiểm tra trước khi áp dụng

Trên môi trường Linux có systemd quản lý Nginx:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Chỉ reload nếu `nginx -t` thành công.** Nếu Nginx đang dừng, sau khi kiểm tra có thể cần `sudo systemctl start nginx`. Trong container, thao tác reload tùy cơ chế quản lý tiến trình của image/orchestrator.

Kiểm tra listener:

~~~bash
sudo ss -ltnp
~~~

Tìm `127.0.0.1:8080`. Nếu có xung đột với site khác trên cổng 8080, hãy chọn cổng khác trong toàn bộ cấu hình lab trước khi thử.

### 4.7. Kiểm tra từng hostname mà không chỉnh DNS

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/

curl -i --resolve api.example.test:8080:127.0.0.1 \
  http://api.example.test:8080/health

curl -i --resolve docs.example.test:8080:127.0.0.1 \
  http://docs.example.test:8080/

curl -i --resolve unknown.example.test:8080:127.0.0.1 \
  http://unknown.example.test:8080/
~~~

Lệnh `--resolve` yêu cầu curl gửi kết nối đến IP chỉ định, trong khi vẫn dùng hostname trong URL và HTTP request. Phản hồi phụ thuộc backend/tệp thực tế:

| Hostname | Kết quả kỳ vọng về định tuyến | Điều kiện |
| --- | --- | --- |
| `app.example.test` | Nginx proxy đến frontend cổng 3000 | Frontend đang chạy. |
| `api.example.test` | Nginx proxy đến API cổng 4000 | Backend có endpoint `/health` nếu muốn thấy 200. |
| `docs.example.test` | Nginx đọc tệp tài liệu | Có `/srv/www/docs/index.html` và quyền đọc. |
| `unknown.example.test` | Default server trả 404 | Default server trong lab được nạp. |

Nếu gửi request đến `http://127.0.0.1:8080/` mà không chỉ định Host của ứng dụng, bạn có thể nhận **default server**. Đây là hành vi dự kiến, không chứng minh frontend hoặc API bị lỗi.

## 5. Chọn tổ chức ứng dụng theo subdomain hay theo đường dẫn?

Có hai cách phổ biến để đưa nhiều ứng dụng qua cùng Nginx.

### Cách A: mỗi ứng dụng một subdomain

~~~text
https://app.example.com/        → frontend :3000
https://api.example.com/v1/     → API      :4000
https://docs.example.com/       → tệp tĩnh
~~~

Mỗi hostname thường có một HTTP `server` block riêng. Ưu điểm:

- Phân biệt nguồn web theo hostname, thuận tiện áp dụng certificate, log và policy riêng.
- Dễ chuyển một ứng dụng sang cụm backend khác mà không đổi đường dẫn public.
- Có thể dùng `server_name` và log để nhận diện rõ ứng dụng.

Đánh đổi: trình duyệt xem `https://app.example.com` và `https://api.example.com` là **hai web origin khác nhau**, dù cùng miền gốc. Khi frontend gọi API qua JavaScript, có thể cần cấu hình CORS và xử lý cookie/credentials đúng cách.

### Cách B: nhiều ứng dụng dưới cùng hostname

~~~text
https://portal.example.com/         → frontend :3000
https://portal.example.com/api/     → API      :4000
https://portal.example.com/docs/    → tài liệu
~~~

Một server block có thể dùng nhiều `location`. Với cùng scheme, hostname và cổng, các đường dẫn này thuộc **cùng web origin** trong trình duyệt; nhờ đó giảm nhu cầu CORS cho các lệnh gọi API từ cùng origin. Tuy nhiên cần quản lý cẩn thận URI prefix, cookie `Path`, redirect, tuyến route của backend và quy tắc ưu tiên `location`.

### Bảng quyết định

| Tiêu chí | Nhiều subdomain | Nhiều đường dẫn chung host |
| --- | --- | --- |
| Ranh giới hostname | Tách theo `server_name` | Dùng chung `server_name` |
| Ranh giới ứng dụng | Thường rõ ràng hơn | Phụ thuộc chính sách `location` |
| Trình duyệt/CORS | Gọi chéo subdomain có thể cần CORS | Thường cùng origin nếu scheme/port giống |
| Chứng chỉ TLS | Cần chứng chỉ bao phủ từng hostname hoặc chứng chỉ SAN/wildcard phù hợp | Một hostname phục vụ các đường dẫn |
| Proxy URI | Thường giữ nguyên URI | Cần đặc biệt chú ý prefix `/api/` |
| Log và policy | Dễ tách theo block | Cần phân biệt theo location/app |

Có thể **kết hợp hai cách**: `app.example.com` và `api.example.com` là hai virtual host; bên trong `app.example.com`, `/assets/` được trả bằng Nginx, `/ws/` được proxy tới dịch vụ realtime.

## 6. Ví dụ định tuyến theo đường dẫn và bẫy `proxy_pass`

Một hostname `portal.example.test` phục vụ frontend ở cổng 3000 và API ở cổng 4000:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name portal.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:4000;
    }

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Với cấu hình này, request `GET /api/users?id=1` đến location `/api/` và được gửi tới API với đường dẫn `/api/users?id=1`, vì `proxy_pass` **không có phần URI** sau địa chỉ upstream.

Nếu API chỉ định nghĩa endpoint `/users`, bạn có thể cần **bỏ prefix `/api/`**:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:4000/;
}
~~~

Khi `proxy_pass` có phần URI là `/`, Nginx thường thay phần URI khớp với tiền tố location `/api/` bằng `/`. Vì thế `/api/users?id=1` sẽ được upstream nhận thành `/users?id=1` trong tình huống prefix location thông thường.

| Request công khai | `proxy_pass http://127.0.0.1:4000;` | `proxy_pass http://127.0.0.1:4000/;` |
| --- | --- | --- |
| `/api/users` | `/api/users` | `/users` |
| `/api/v1/items?q=x` | `/api/v1/items?q=x` | `/v1/items?q=x` |
| `/api/health` | `/api/health` | `/health` |

**Hai khối location phía trên là phương án thay thế, không được khai báo cả hai trùng `location /api/` trong một server block.** Quy tắc thay URI của `proxy_pass` có ngoại lệ khi dùng regex location, biến trong `proxy_pass` hoặc thay đổi URI bằng rewrite; không nên suy rộng bảng đơn giản cho mọi cấu hình.

### `/api` khác `/api/`

Khi ứng dụng công khai API dưới prefix `/api/`, nên quyết định rõ hành vi của đường dẫn thiếu slash `/api`. Ví dụ:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

HTTP `308` giữ nguyên phương thức request theo ngữ nghĩa redirect, hữu ích khi API có POST/PUT; tuy nhiên client vẫn phải thực hiện redirect, nên có thể chọn xử lý trực tiếp tùy hợp đồng API. Tránh dùng prefix `location /api`` nếu mục tiêu chỉ là `/api/`, vì prefix đó cũng có thể khớp các URI như `/apix`.

### Một đường dẫn có thể dùng backend khác

~~~nginx
server {
    listen 127.0.0.1:8082;
    server_name portal.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:4000;
    }

    location /media/ {
        proxy_pass http://127.0.0.1:5000;
    }

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Đây là **một virtual host** nhưng có **ba backend**. Ngược lại, nhiều virtual host có thể cùng trỏ tới một backend. Vì vậy, tên website và số lượng ứng dụng phía sau Nginx cần được mô hình hóa riêng.

## 7. Đưa nhiều tên miền lên HTTPS

Trong production, client thường truy cập qua cổng 443. HTTPS thêm một giai đoạn quan trọng: **TLS SNI** giúp Nginx chọn certificate phù hợp trước khi đọc request HTTP.

### 7.1. Hai hostname, hai chứng chỉ hoặc một chứng chỉ bao phủ cả hai

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx :443
    participant A as Frontend/API
    C->>N: TCP connect đến IP:443
    C->>N: TLS ClientHello, SNI=app.example.com
    N-->>C: Certificate hợp lệ cho app.example.com
    C->>N: HTTPS request, Host=app.example.com
    Note over N: Chọn server block và location
    N->>A: HTTP/TLS tới backend theo proxy_pass
    A-->>N: Response
    N-->>C: HTTPS response
~~~

Tên miền `app.example.com` và `api.example.com` có thể dùng hai certificate khác nhau hoặc một certificate chứa đủ SAN tên miền. Certificate wildcard như `*.example.com` chỉ phù hợp với những tên được phạm vi wildcard bao phủ và vẫn cần cấu hình đúng. **Chứng chỉ hợp lệ theo hostname và được client tin cậy** mới khiến HTTPS thành công.

Ví dụ minh họa hai block HTTPS, giả định file chứng chỉ tồn tại:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name api.example.com;

    ssl_certificate     /etc/nginx/tls/api.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/api.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:4000;
    }
}
~~~

Cần thiết lập thêm chính sách TLS, quyền đọc private key, header/proxy policy và kiểm tra phiên bản Nginx phù hợp môi trường. Ví dụ chưa có HTTP redirect, default HTTPS server và quy trình gia hạn certificate; đây là **cấu hình mô tả cơ chế chọn vhost**, không phải bộ cấu hình production hoàn chỉnh.

### 7.2. HTTP → HTTPS và tránh redirect hostname lạ

Có thể tạo block chuyển hướng riêng cho từng hostname:

~~~nginx
server {
    listen 80;
    server_name app.example.com;
    return 301 https://app.example.com$request_uri;
}

server {
    listen 80;
    server_name api.example.com;
    return 301 https://api.example.com$request_uri;
}
~~~

Cách dùng đích cố định tránh vô ý xây dựng redirect từ một giá trị Host không mong đợi. Đồng thời cần khai báo default HTTP server phù hợp để xử lý hostname không khớp. Nginx có default server theo nhóm `listen`; `server_name _;` tự nó **không** biến một block thành default.

### 7.3. SNI, Host và tên miền không nhất quán

TLS SNI được gửi trong ClientHello, trước khi header HTTP được giải mã. Header HTTP `Host` hay `:authority` được dùng ở giai đoạn sau. Hai tên có thể khác nhau nếu client gửi request bất thường; cấu hình và giao thức có thể dẫn tới chứng chỉ sai tên, route không mong đợi hoặc request bị từ chối.

Kiểm tra đúng hostname với curl:

~~~bash
curl -i --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/

curl -i --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
~~~

Thay IP minh họa bằng IP thực để thử nghiệm. `--resolve` giữ hostname ở URL để cả SNI và Host phù hợp. Chỉ chạy HTTPS khi certificate được tin cậy; nếu dùng CA riêng, cung cấp CA cho curl bằng `--cacert` theo môi trường lab, thay vì xem việc bỏ kiểm tra chứng chỉ là xác minh TLS thành công.

Khi HTTP/3/QUIC được bật, Nginx còn cần listener UDP và cấu hình phiên bản phù hợp. Việc Nginx nghe TCP 443 không tự chứng minh hỗ trợ HTTP/3.

## 8. Khi Nginx phục vụ nhiều ứng dụng: đặt tên upstream và cân bằng tải

Tách hostname không đồng nghĩa bạn chỉ có một backend cho mỗi site. Một API có thể có hai replica:

~~~nginx
upstream api_cluster {
    server 10.0.1.11:4000;
    server 10.0.1.12:4000;
}

server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://api_cluster;
    }
}
~~~

Nếu không cấu hình thuật toán khác, Nginx thường phân phối request giữa backend trong nhóm theo **round robin**. Tuy nhiên, trạng thái lỗi, timeout, số kết nối, session affinity và loại request sẽ ảnh hưởng đến kết quả thực tế; số request quan sát ở mỗi backend không nhất thiết chính xác bằng nhau trong một mẫu nhỏ.

Có thể giữ nhiều nhóm upstream:

~~~nginx
upstream frontend_cluster {
    server 10.0.2.11:3000;
    server 10.0.2.12:3000;
}

upstream api_cluster {
    server 10.0.1.11:4000;
    server 10.0.1.12:4000;
}
~~~

Sau đó mỗi server block tham chiếu nhóm tương ứng. Việc định nghĩa nhóm trong `http` giúp tránh lặp danh sách địa chỉ backend ở nhiều `location`, còn `server_name` vẫn phụ trách định tuyến theo hostname.

**Ranh giới triển khai:** tên upstream, socket backend, biến môi trường ứng dụng và hạ tầng DNS nội bộ là các khái niệm khác nhau. Ví dụ `127.0.0.1` ở một pod/container Nginx không trỏ tới pod/container khác; hãy dùng hostname dịch vụ nội bộ hoặc địa chỉ mà mạng thực tế cho phép truy cập.

## 9. WebSocket và gRPC trong mô hình nhiều virtual host

Nhiều ứng dụng có giao thức yêu cầu proxy được cấu hình thêm, nhưng nguyên tắc **hostname → server block → location → backend** vẫn giữ nguyên.

### 9.1. WebSocket trên một subdomain hoặc đường dẫn riêng

Ví dụ `app.example.com/ws/` kết nối đến ứng dụng realtime. Trong ngữ cảnh `http` có thể định nghĩa:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

Sau đó đặt một location trong **server block ứng dụng**:

~~~nginx
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;

    proxy_pass http://127.0.0.1:3001;
}
~~~

`Upgrade` và `Connection` cần thiết cho đường chuyển tiếp WebSocket dựa trên HTTP/1.1 vì đây là các hop-by-hop header không được Nginx tự chuyển tiếp theo cách thông thường. Backend phải hỗ trợ nâng cấp giao thức tại URI tương ứng; Nginx không tự biến một HTTP API bất kỳ thành WebSocket.

**Kết nối dài khi reload:** WebSocket đang hoạt động thuộc worker quản lý kết nối và có thể chịu ảnh hưởng của vòng đời worker, chính sách shutdown và timeout. Khi triển khai nhiều vhost, nên kiểm tra việc reload đối với request dài, không chỉ một lệnh GET ngắn.

### 9.2. gRPC trên virtual host chuyên dụng

Một dịch vụ gRPC thường được triển khai dưới `grpc.example.com` hoặc một route phù hợp và dùng `grpc_pass` thay vì `proxy_pass` HTTP thông thường. Ví dụ chỉ minh họa vị trí directive:

~~~nginx
server {
    listen 443 ssl;
    # Với bản Nginx hỗ trợ directive này và module HTTP/2:
    http2 on;

    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/tls/grpc.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/grpc.example.com.key;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
~~~

Ví dụ giả định Nginx được build với module gRPC/HTTP/2 và hỗ trợ `http2 on;` (các bản cũ có thể dùng cú pháp khác). Backend cổng 50051 phải nói đúng giao thức được khai báo. Với backend gRPC dùng TLS, cần dùng `grpcs://` và cấu hình xác minh TLS upstream phù hợp. Không mặc định `proxy_pass http://...` xử lý đúng lưu lượng gRPC.

Khi kiểm thử, sử dụng client gRPC thích hợp; `curl -i` gửi HTTP thường không đủ xác minh gRPC, stream, metadata hoặc status gRPC.

## 10. Những tác động phát sinh khi nhiều website dùng chung một Nginx

### 10.1. CORS, cookies và origin của trình duyệt

Trình duyệt xác định **web origin** từ bộ ba scheme, hostname và port. Vì vậy:

- `https://app.example.com` và `https://api.example.com` là hai origin khác nhau.
- `https://app.example.com` và `http://app.example.com` cũng là hai origin khác nhau.
- `https://portal.example.com/api/` và `https://portal.example.com/` có cùng origin nếu cả hai dùng cùng cổng.

Frontend JavaScript gọi API trên hostname khác có thể yêu cầu API cung cấp header CORS phù hợp. Nếu dùng cookie hoặc xác thực dựa trên credential, cần xét `Access-Control-Allow-Origin`, credential policy, `SameSite`, `Secure`, phạm vi `Domain`/`Path` và hành vi browser. **Nginx không tự giải quyết CORS chỉ vì các tên miền được phục vụ trên cùng máy**.

Tránh cấu hình `Access-Control-Allow-Origin: *` cùng mục đích cho phép credential của trình duyệt; cần áp dụng chính sách origin cụ thể theo tài nguyên và đối tượng truy cập.

### 10.2. Host và các header chuyển tiếp

Ví dụ thông tin thường cần chuyển tiếp:

~~~nginx
proxy_set_header Host              $host;
proxy_set_header X-Real-IP         $remote_addr;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Những header này giúp backend tạo URL, ghi log, nhận biết scheme và áp dụng routing dựa trên hostname. Khi Nginx nằm sau CDN/load balancer, `$remote_addr` mặc định có thể là IP proxy trước. Để xác định IP người dùng phục vụ bảo mật/rate limit, phải cấu hình **trusted proxy** và module Real IP đúng, tránh tin trực tiếp một header do client tự khai.

Backend cũng cần biết **base path public** khi đặt sau `/api/`. Một ứng dụng cho rằng nó đang phục vụ `/` có thể sinh redirect hoặc đường dẫn tài nguyên sai khi được publish dưới `/api/`. Việc giải quyết thuộc hợp đồng URL giữa proxy và backend, không chỉ là đổi hostname.

### 10.3. Cache: tránh dùng nhầm phản hồi giữa các site

Nếu bật proxy cache cho nhiều vhost, cần kiểm tra cache key có phân biệt **hostname/ứng dụng** hay không. Giả sử hai website dùng chung zone cache và cùng có URI `/profile`; nếu cache key không tách đủ ngữ cảnh, một nội dung có thể bị dùng sai giữa các site.

Ví dụ cache key có thông tin hostname:

~~~nginx
# Đặt trong location được cấu hình proxy_cache phù hợp:
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Đây chỉ là một thành phần của thiết kế cache. Khi response phụ thuộc người dùng, cookie, Authorization, method hay header khác, **không thể kết luận cache an toàn chỉ vì có `$host` trong khóa**. Cần tuân thủ chính sách cache của HTTP, phân biệt tài nguyên công khai/cá nhân và kiểm tra các điều kiện cache bypass hoặc cấm cache; đừng bật cache tùy tiện cho API có dữ liệu riêng tư.

### 10.4. Giới hạn lưu lượng theo host hoặc ứng dụng

Có thể áp dụng chính sách riêng cho API:

~~~nginx
# Trong http:
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;

# Trong location của server API:
limit_req zone=api_per_ip burst=20 nodelay;
limit_req_status 429;
~~~

Zone chứa trạng thái hạn mức giữa các worker trong cùng instance Nginx, còn vị trí `limit_req` xác định request nào phải tuân thủ chính sách. **Không đặt nhầm `limit_req` trong server frontend** nếu mục tiêu chỉ giới hạn API. Nếu Nginx có nhiều instance, mỗi instance có zone riêng; giới hạn toàn cụm cần cách điều phối rộng hơn.

### 10.5. Giới hạn truy cập website nội bộ

Một Nginx có thể đồng thời phục vụ site công khai và site quản trị. Khi đó block admin cần được cấu hình riêng về xác thực, mạng và logging; **chỉ giấu hostname hoặc dùng một cổng lạ không tạo ra bảo mật**.

Ví dụ chính sách IP ở server/location admin:

~~~nginx
location / {
    allow 192.0.2.0/24;
    deny all;

    proxy_pass http://127.0.0.1:9000;
}
~~~

Địa chỉ CIDR trên chỉ để minh họa; phải thay bằng dải mạng thực được phép và hiểu đúng IP client sau các proxy đáng tin cậy. Kiểm soát truy cập theo IP thường chỉ là một lớp, không thay thế xác thực và phân quyền của ứng dụng quản trị.

## 11. Logging và quan sát: request thực sự vào site nào?

Khi nhiều website cùng chạy, vấn đề phổ biến nhất là “đúng IP nhưng trả nhầm ứng dụng”. Nên ghi được **Host client yêu cầu**, **server block được chọn**, **đường dẫn** và **upstream**.

Trong ngữ cảnh `http`:

~~~nginx
log_format vhost_debug
    'remote=$remote_addr '
    'host=$host http_host=$http_host '
    'selected=$server_name '
    'uri="$request_uri" status=$status '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';
~~~

Trong từng HTTP server block:

~~~nginx
access_log /var/log/nginx/app-access.log vhost_debug;
~~~

Có thể đặt log riêng cho API và tài liệu bằng đường dẫn khác. Cần bảo đảm thư mục log tồn tại và Nginx có quyền ghi; không ghi token, mật khẩu hay thông tin nhạy cảm trong query/header nếu không có chính sách bảo vệ log.

| Biến | Giúp chẩn đoán |
| --- | --- |
| `$host` | Tên host Nginx xác định từ request hoặc fallback; có thể không giống nguyên văn header. |
| `$http_host` | Header `Host` phía HTTP do client gửi, nếu có. |
| `$server_name` | Tên server chính của virtual server đã xử lý request. |
| `$server_addr` / `$server_port` | Địa chỉ/cổng phía local của kết nối. |
| `$ssl_server_name` | Tên SNI trong bắt tay TLS, nếu có. |
| `$request_uri` | URI gốc của request, gồm query string. |
| `$upstream_addr` | Backend được kết nối, nếu có; có thể chứa nhiều địa chỉ khi thử lại. |
| `$upstream_status` | HTTP status từ upstream khi có response tương ứng. |
| `$status` | Status Nginx trả về phía client. |

Nếu request đến sai host, `$server_name` thường cho thấy nó đi vào default server hoặc block khác dự kiến. Nếu `$server_name` đúng nhưng `$upstream_addr` sai, kiểm tra `location` và `proxy_pass`. Nếu backend đúng nhưng response lỗi, kiểm tra error log và chính ứng dụng.

## 12. Quy trình triển khai và kiểm thử nhiều hostname

Một quy trình thực tế nên tách **thao tác cấu hình** khỏi **xác minh behavior**:

### Bước 1. Lập bảng định tuyến trước khi viết config

| Hostname | Cổng nhận | Đường dẫn | Đích | TLS |
| --- | --- | --- | --- | --- |
| `app.example.com` | 443 | `/` | Frontend pool :3000 | Chứng chỉ app hoặc SAN |
| `app.example.com` | 443 | `/ws/` | WebSocket :3001 | Cùng listener HTTPS |
| `api.example.com` | 443 | `/` | API pool :4000 | Chứng chỉ API hoặc SAN |
| `docs.example.com` | 443 | `/` | Tệp tài liệu | Chứng chỉ docs hoặc SAN |

Bảng giúp phát hiện nhu cầu route, chứng chỉ và chính sách truy cập trước khi Nginx nhận lưu lượng.

### Bước 2. Xác minh backend độc lập

Trên chính máy/container có Nginx:

~~~bash
curl -i http://127.0.0.1:3000/
curl -i http://127.0.0.1:4000/health
~~~

Đổi địa chỉ nếu backend nằm trong mạng khác. Nếu request trực tiếp chưa chạy, cần xử lý ứng dụng hoặc kết nối upstream trước khi đánh giá proxy.

### Bước 3. Nạp đúng tệp cấu hình

Đặt các `server` và `upstream` vào tệp được `http` include theo kiểu đóng gói đang dùng. Kiểm tra lỗi hoặc khai báo trùng:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Chú ý các cảnh báo như `conflicting server name`, lỗi `duplicate default server`, directive đặt sai context hoặc tham chiếu certificate không tồn tại. `nginx -T` có thể in cấu hình nhạy cảm; bảo vệ đầu ra.

### Bước 4. Áp dụng bằng reload có điều kiện

Nếu `nginx -t` đạt và instance được systemd quản lý:

~~~bash
sudo systemctl reload nginx
systemctl status nginx --no-pager
~~~

Sau reload, kiểm tra cổng:

~~~bash
sudo ss -ltnp
~~~

Với môi trường container, dùng quy trình reload/triển khai tương ứng. Nếu service chưa chạy, việc reload đơn thuần không thay thế `start`. Việc sửa file không tự tạo hiệu lực khi Nginx chưa nạp lại cấu hình.

### Bước 5. Thử đúng hostname, giao thức và port

Ở lab cổng 8080:

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/

curl -i --resolve api.example.test:8080:127.0.0.1 \
  http://api.example.test:8080/health

curl -i --resolve docs.example.test:8080:127.0.0.1 \
  http://docs.example.test:8080/
~~~

Ở HTTPS thực, kiểm tra chứng chỉ, DNS, SNI và response bằng hostname đúng. Thử thêm hostname không có trong cấu hình để xác nhận default server, và thử đường dẫn sai để xác nhận mã 404 dự kiến.

### Bước 6. Xác minh chiều từ bên ngoài vào

Khi localhost chạy nhưng truy cập bên ngoài thất bại, kiểm tra:

- DNS `A`/`AAAA`/`CNAME`, TTL và IP thực mà client phân giải.
- Firewall, security group, NAT, reverse proxy/CDN phía trước, port mapping.
- `listen` ở `127.0.0.1` hay địa chỉ public/wildcard.
- Chứng chỉ và TLS SNI của từng tên miền.
- Access log/error log trong từng server block.

Một listener ở `127.0.0.1:8080` có chủ đích **không** nhận kết nối từ máy ngoài qua IP công khai. Không cần mở cổng lab ra Internet để chứng minh bài thực hành thành công.

## 13. Bảng chẩn đoán lỗi trong hệ thống nhiều vhost

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra ưu tiên |
| --- | --- | --- |
| Hai tên miền hiển thị cùng một trang | Một hoặc cả hai vào default server; `server_name` sai/trùng; DNS chỉ đến instance không đúng | `curl --resolve`, `nginx -T`, `$server_name` trong log. |
| Request tới IP trần hiển thị trang lạ | Host là IP hoặc không khớp hostname đã khai báo | Kiểm tra `default_server` của IP/cổng, thử với hostname đúng. |
| Website A chạy nhưng B trả 502 | Upstream của B không hoạt động hoặc không reachable | `curl` trực tiếp backend B, `$upstream_addr` và error log. |
| Domain mới HTTP chạy nhưng HTTPS sai certificate | Chưa có server block/certificate cho 443 hoặc SNI sai | `curl --resolve` cho HTTPS, certificate SAN, `listen 443 ssl`. |
| `502 Bad Gateway` chỉ trong container | `127.0.0.1` trỏ về container Nginx, backend ở container khác | Xác nhận network namespace, service DNS và port backend. |
| API luôn 404 dưới `/api/` | Backend cần bỏ hoặc giữ prefix khác với proxy mapping | Kiểm tra dấu `/` trong `proxy_pass` và URL backend thực. |
| Frontend tải nhưng gọi API bị CORS | Frontend và API ở hai origin khác nhau | Xem request `Origin`/preflight, chính sách CORS của API. |
| Cookie đăng nhập không được gửi | Domain/Path/SameSite/Secure hoặc điều kiện browser sai | Xem Set-Cookie, request credentials, HTTPS, chính sách cookie. |
| WebSocket không upgrade | Thiếu header `Upgrade`/`Connection` hoặc backend không hỗ trợ route | Kiểm tra handshake 101, WebSocket client và upstream. |
| gRPC gọi thất bại dù HTTP GET thành công | Listener HTTP/2, `grpc_pass` hoặc giao thức upstream chưa đúng | Dùng gRPC client, xem error log và cấu hình HTTP/2. |
| Response cache xuất hiện ở host không mong đợi | Cache key, bypass hoặc chính sách cache thiếu ngữ cảnh host/người dùng | Rà soát `proxy_cache_key`, request headers và cache policy. |
| Rate limit áp nhầm nhiều người | Nginx nhận IP của một proxy phía trước hoặc khóa giới hạn không đúng | Xác minh trusted proxies, `$remote_addr` và zone. |
| Thay cấu hình mà vẫn trả website cũ | Tệp không được include, reload thất bại, cache/CDN hoặc sai instance | `nginx -t`, `nginx -T`, journal và thử request trực tiếp. |

### Hai kỹ thuật giảm thời gian điều tra

**Tách lỗi chọn host và lỗi backend.** Trong một server block, có thể tạo tạm endpoint kiểm tra ở môi trường lab:

~~~nginx
location = /__whoami {
    default_type text/plain;
    return 200 "site=app\n";
}
~~~

Thử endpoint với đúng Host. Nếu không nhận `site=app`, tập trung vào DNS/địa chỉ/cổng/`server_name`; nếu nhận đúng nhưng `/api` trả 502, tập trung vào location và upstream. Không giữ endpoint debug công khai chứa thông tin nhạy cảm.

**Thử trực tiếp Nginx, bỏ qua DNS/CDN khi cần.** `curl --resolve` giúp xác định Nginx ở một IP cụ thể đang phục vụ hostname thế nào. Nếu truy cập trực tiếp đúng nhưng đi qua CDN sai, vấn đề có thể nằm ở cấu hình CDN, cache hoặc route trung gian.

## 14. Bài tập và câu hỏi tự kiểm tra

**Câu 1.** Có ba hostname `app.example.com`, `api.example.com` và `docs.example.com` cùng trỏ về một IP. Có bắt buộc chạy ba tiến trình Nginx hoặc mở ba cổng HTTP riêng không?

**Câu 2.** Một request đến `api.example.com/v1/users` đã vào đúng server block API. Directive nào thường quyết định backend sẽ nhận request này?

**Câu 3.** Vì sao cùng một path `/health` có thể được xử lý bởi các ứng dụng khác nhau dù client kết nối cùng IP/cổng?

**Câu 4.** Khi dùng `location /api/`, `proxy_pass http://backend;` và `proxy_pass http://backend/;` khác nhau thế nào trong cách chuyển URI?

**Câu 5.** Website `portal.example.com` đặt frontend ở `/` và API ở `/api/` có cần CORS cho lời gọi JavaScript từ frontend sang API trong cùng scheme/host/port không?

**Câu 6.** Vì sao HTTP `Host` và TLS SNI đều quan trọng khi Nginx phục vụ nhiều tên miền HTTPS?

**Câu 7.** Nginx chạy trong container A, API chạy trong container B. Dùng `proxy_pass http://127.0.0.1:4000;` ở container A có luôn đến API không?

**Câu 8.** Nếu một website public và một website admin dùng cùng Nginx, liệu chỉ đặt `server_name admin.example.com` có đủ bảo vệ admin khỏi người ngoài không?

**Câu 9.** Nginx dùng chung cache zone cho hai hostname. Vì sao cần xem xét cache key và chính sách dữ liệu riêng tư?

**Câu 10.** Bạn thấy `nginx -t` thành công nhưng `api.example.com` trả 502. Nên kiểm tra những tầng nào theo thứ tự?

### Đáp án gợi ý

1. Không. Name-based virtual hosting cho phép nhiều hostname dùng chung một listener; từng hostname có server block hoặc nhóm cấu hình phù hợp.
2. `location` xác định cách xử lý đường dẫn; `proxy_pass`/`upstream` xác định backend.
3. Vì Nginx chọn virtual host bằng tên request trước khi áp dụng `location`.
4. Không có URI trong `proxy_pass` thường giữ prefix `/api/`; có URI `/` thì prefix được thay bằng `/` trong location prefix thông thường.
5. Không cần CORS cho lời gọi cùng origin theo tiêu chí scheme, host và port; vẫn cần xét xác thực, cookie và chính sách truy cập.
6. SNI dùng để chọn cấu hình/chứng chỉ trong bước bắt tay TLS; Host/`:authority` dùng ở HTTP khi lựa chọn virtual server và route sau đó.
7. Không. Loopback của container A không phải loopback của B; phải dùng mạng/dịch vụ backend có thể truy cập từ A.
8. Không. Cần xác thực, phân quyền và kiểm soát truy cập ở mạng/proxy/ứng dụng theo yêu cầu.
9. Nếu khóa cache không phân biệt đủ hostname, người dùng hoặc các yếu tố tạo response, nội dung có thể bị dùng sai giữa các site.
10. Xác nhận Host/SNI và server block; xem `location`, `proxy_pass`, reachability của backend, error log và trạng thái ứng dụng.

Khi chạy nhiều tên miền và nhiều ứng dụng trên cùng Nginx, hãy giữ một sơ đồ định tuyến nhất quán: **DNS/IP/cổng → server block theo hostname → location theo URI → upstream hoặc tài nguyên tĩnh**. Kiểm tra riêng từng chặng sẽ giúp cấu hình mở rộng có kiểm soát, phát hiện sớm lỗi routing và duy trì được chính sách TLS, logging, cache và truy cập cho từng ứng dụng.
