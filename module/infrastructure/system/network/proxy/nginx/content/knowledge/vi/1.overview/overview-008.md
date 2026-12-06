# Kiến thức đầu vào và lộ trình học từ cấu hình đơn giản đến vận hành

## 1. Học Nginx để giải quyết vấn đề gì?

**Nginx** (đọc gần như “engine-x”) thường đứng ở cửa ngõ của ứng dụng web. Nó có thể phục vụ tệp tĩnh, tiếp nhận yêu cầu HTTP/HTTPS rồi chuyển tiếp đến ứng dụng phía sau (**reverse proxy**), phân phối lưu lượng giữa nhiều backend, giữ kết nối WebSocket/gRPC, lưu cache và thực thi một số chính sách bảo vệ trước khi yêu cầu đến ứng dụng.

Trong module **NETWORK_PROXY_NGINX**, người học thực hành từ một cấu hình `server` đơn giản đến hệ thống có **virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi**. Mục tiêu là hiểu yêu cầu đi qua những thành phần nào, chọn đúng chỉ thị Nginx và chứng minh cấu hình hoạt động bằng kiểm thử thực tế.

Luồng thường gặp:

```text
Trình duyệt / ứng dụng khách
       |
       | DNS -> TCP -> TLS (khi dùng HTTPS) -> HTTP
       v
Nginx :80 / :443
       |-- virtual host (server_name)
       |-- lựa chọn location
       |-- chặn/giới hạn, cache, ghi log
       |
       +----> tệp tĩnh
       |
       +----> upstream (backend A / backend B / ...)
```

**Phân biệt vai trò:** Web server có thể tự trả nội dung; reverse proxy nhận yêu cầu thay cho backend và chuyển tiếp đến backend. Nginx có thể đảm nhiệm đồng thời cả hai vai trò trong các `server` hoặc `location` khác nhau.

## 2. Kiến thức đầu vào cần có

Không cần từng vận hành hệ thống lớn. Tuy nhiên, nên biết các khái niệm dưới đây trước khi bắt đầu; mỗi mục có một cách tự kiểm tra.

| Nhóm kiến thức | Cần hiểu | Tự kiểm tra |
| --- | --- | --- |
| Linux và dòng lệnh | Đường dẫn tuyệt đối, quyền đọc tệp, tiến trình, dịch vụ, `sudo`, trình sửa văn bản | Tìm tệp cấu hình, đọc log, dùng `systemctl status nginx` trên hệ dùng systemd |
| Mạng căn bản | IP, cổng, DNS, localhost, TCP, client/server, firewall | Giải thích vì sao `127.0.0.1:3000` chỉ tiếp nhận kết nối trên máy cục bộ |
| HTTP | Method, URL, path, query string, header, mã trạng thái 2xx/3xx/4xx/5xx | Dùng `curl -i` quan sát status và header |
| Web và backend | Tệp HTML tĩnh, API, đường dẫn `/health`, backend lắng nghe một cổng | Chạy hoặc chuẩn bị ứng dụng HTTP trả về `200 OK` |
| TLS/HTTPS | Chứng chỉ, tên miền, CA, khóa riêng, handshake, phân biệt HTTP và HTTPS | Giải thích lỗi chứng chỉ không khớp hostname |
| Cấu hình và kiểm thử | Khối cấu hình, dấu `;`, kiểm tra cú pháp trước khi reload | Phân biệt `nginx -t`, reload và restart |

Nên có **một máy Linux/VM/container**, Nginx đã cài, `curl`, quyền sửa cấu hình trong môi trường thực hành và **một hoặc hai backend HTTP thử nghiệm** (ví dụ chạy ở cổng 3000 và 3001). Máy riêng hoặc môi trường lab tránh ảnh hưởng dịch vụ đang phục vụ người dùng. Docker là một lựa chọn tiện dụng, nhưng không bắt buộc.

Trước mỗi bài lab, xác định rõ ba điều: **Nginx đang nghe ở cổng nào**, **backend đang nghe ở địa chỉ nào**, và **client sẽ gửi hostname/path nào**.

## 3. Mô hình cấu hình cần nắm trước

Nginx tổ chức cấu hình theo **ngữ cảnh**. Một chỉ thị hợp lệ ở ngữ cảnh này có thể không hợp lệ ở ngữ cảnh khác.

| Ngữ cảnh / thành phần | Vai trò và vị trí thông dụng |
| --- | --- |
| `events { ... }` | Thiết lập xử lý kết nối ở mức cấu hình chính |
| `http { ... }` | Chứa cấu hình HTTP, `server`, `upstream`, cache zone, log format… |
| `server { ... }` | Một virtual host, chọn theo địa chỉ/cổng và `Host`/SNI phù hợp |
| `location ... { ... }` | Xử lý yêu cầu dựa trên URI đã chuẩn hóa và quy tắc chọn location |
| `upstream ten_nhom { ... }` | Định nghĩa một nhóm máy chủ backend để `proxy_pass` sử dụng |
| `stream { ... }` | Proxy TCP/UDP ở tầng truyền tải; khác proxy HTTP trong `http` |

Ở nhiều bản cài, tệp `/etc/nginx/nginx.conf` chứa `http { include /etc/nginx/conf.d/*.conf; }`. Khi đó, tệp trong `conf.d` **đã nằm trong ngữ cảnh `http`**: viết trực tiếp `server` hoặc `upstream` vào đó, không bọc thêm một `http { ... }`. Các bản phân phối có thể sử dụng `sites-available`/`sites-enabled` hoặc tổ chức khác; hãy xem cấu hình thực tế bằng `nginx -T` trước khi chọn đường dẫn.

Các cặp khái niệm dễ nhầm:

- **`listen` và `server_name`:** `listen` chọn socket Nginx nhận kết nối; `server_name` giúp chọn virtual host trên socket đó. DNS phải trỏ hostname về đúng địa chỉ nhưng DNS không tự tạo virtual host.
- **`root` và `alias`:** `root` ghép URI với thư mục gốc; `alias` thay tiền tố URI khớp với `location` bằng một đường dẫn thư mục. Dấu `/` ở cuối đường dẫn có thể ảnh hưởng ánh xạ.
- **`proxy_pass` có và không có phần URI:** Trong `location /api/`, `proxy_pass http://app;` thường giữ URI `/api/users`; còn `proxy_pass http://app/;` thay tiền tố `/api/` bằng `/`, cho backend nhận `/users`. Cần thử với URI thực tế, nhất là khi có rewrite.
- **Reload và restart:** Reload sau khi cú pháp hợp lệ cho phép Nginx thay cấu hình theo cơ chế graceful; restart dừng và khởi động lại dịch vụ, có thể ảnh hưởng các kết nối hiện hữu.
- **Reverse proxy và forward proxy:** Reverse proxy bảo vệ/đại diện các máy chủ phía sau; forward proxy phục vụ client truy cập tới đích khác.

Khi có nhiều `location`, Nginx ưu tiên khớp chính xác `=`; sau đó xét tiền tố dài nhất và biểu thức chính quy theo các quy tắc ưu tiên, trong đó `^~` có thể ngăn xét regex. Đừng suy rằng các `location` chạy lần lượt từ trên xuống.

## 4. Lộ trình học có mốc nghiệm thu

| Giai đoạn | Học và thực hành | Bằng chứng đạt |
| --- | --- | --- |
| 0. Chuẩn bị | Cài Nginx, hiểu vị trí config/log, lệnh `curl`, cổng và quyền | `nginx -t` thành công; biết nơi đọc access/error log |
| 1. Web server cơ bản | `listen`, `server`, `return`, `root`, `index`, `try_files` | Trả `200` cho trang tĩnh và `404` cho đường dẫn thiếu |
| 2. Định tuyến HTTP | Virtual host, `server_name`, `location`, `root`/`alias`, redirect | Hai hostname hoặc hai đường dẫn nhận kết quả khác nhau |
| 3. Reverse proxy | `proxy_pass`, header forwarded, URI, timeout và mã lỗi backend | Request qua Nginx đến backend; backend thấy đúng path/headers |
| 4. Cân bằng tải | `upstream`, round robin, `least_conn`, passive failure | Nhiều instance nhận request; biết điều gì xảy ra khi một instance lỗi |
| 5. HTTPS | Chứng chỉ, khóa riêng, TLS termination, chuyển hướng HTTP → HTTPS | `curl` xác thực được hostname và certificate chain |
| 6. Tính năng nâng cao | Cache có chọn lọc, WebSocket upgrade, gRPC proxy | Quan sát cache hit/miss; thử kết nối WebSocket hoặc gRPC thực |
| 7. Bảo vệ biên | Allow/deny, giới hạn request, giới hạn kết nối/timeout, tin cậy proxy phía trước | Yêu cầu vượt ngưỡng bị giới hạn; IP thật được xử lý đúng chuỗi tin cậy |
| 8. Quan sát và khắc phục lỗi | Access/error log, upstream timing, `curl -v`, `openssl`, reload/rollback | Chẩn đoán được tình huống 403/404/502/504 có bằng chứng |
| 9. Bài tổng hợp | Tích hợp cấu hình với backend, HTTPS, log, kiểm thử lỗi | Có cấu hình, lệnh kiểm thử, kết quả và cách khôi phục phiên bản trước |

Thứ tự trên có chủ ý: học **chọn đúng virtual host và location** trước khi học proxy, rồi học **dòng chảy từ Nginx đến upstream** trước khi tối ưu cache hay giới hạn lưu lượng.

## 5. Thực hành nền: từ phản hồi đầu tiên đến trang tĩnh

### 5.1. Khảo sát môi trường

Trên máy thực hành, chạy:

```bash
nginx -v
sudo nginx -t
sudo nginx -T
curl --version
```

`nginx -t` kiểm tra cú pháp và một số tài nguyên mà Nginx cần mở; `nginx -T` còn in cấu hình hợp nhất từ các `include`. Đầu ra `nginx -T` có thể chứa thông tin nhạy cảm từ tệp cấu hình, vì vậy không công khai nguyên bản lên diễn đàn hoặc hệ thống log bên ngoài.

Tạo một tệp cấu hình `server` riêng trong thư mục thực sự được `http` include. Ví dụ:

```nginx
server {
    listen 8080;
    server_name localhost;
    default_type text/plain;

    location = /health {
        return 200 "nginx ready\n";
    }
}
```

Kiểm thử và nạp lại:

```bash
sudo nginx -t
sudo systemctl reload nginx
curl -i http://127.0.0.1:8080/health
```

Trên hệ không chạy systemd, có thể dùng `sudo nginx -s reload` nếu Nginx đã chạy và quyền truy cập pid phù hợp. Phải sửa đúng tệp đang được Nginx nạp; một tệp đặt sai thư mục có thể có cú pháp đúng nhưng không được sử dụng.

**Đạt** khi response có `200 OK` và nội dung `nginx ready`. Nếu `connection refused`, kiểm tra dịch vụ/cổng; nếu trả nội dung từ server khác, kiểm tra socket và host matching.

### 5.2. Phục vụ tệp tĩnh

Giả sử `/srv/www/site/index.html` đã tồn tại và user chạy worker của Nginx có quyền đọc file, đi qua thư mục cha. Có thể dùng một server riêng:

```nginx
server {
    listen 8081;
    server_name site.example.test;
    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Kiểm thử virtual host mà chưa cấu hình DNS:

```bash
curl -i -H "Host: site.example.test" http://127.0.0.1:8081/
curl -i -H "Host: site.example.test" http://127.0.0.1:8081/not-found
```

Đường dẫn không tồn tại phải cho `404`. Với ứng dụng SPA, đôi khi cần fallback về `/index.html`; chỉ làm điều đó cho route của SPA, vì fallback mọi URL có thể khiến API hoặc tệp thiếu bị trả sai `200`.

### 5.3. Virtual host, location và ánh xạ đường dẫn

Tạo thêm một `server` trên cùng `listen` với `server_name` khác, rồi gửi các giá trị `Host` khác nhau để thấy cách chọn virtual host. Phân biệt rõ `location = /health`, `location /assets/` và `location ~ \.php$` khi phân tích ưu tiên định tuyến.

Nếu dùng:

```nginx
location /images/ {
    alias /srv/shared-images/;
}
```

thì URI `/images/logo.png` được ánh xạ tới `/srv/shared-images/logo.png`. Tránh thay tùy tiện `alias` bằng `root` vì đường dẫn sẽ khác. Luôn thử trường hợp có và không có dấu `/` cuối URI.

## 6. Thực hành reverse proxy và cân bằng tải

Chuẩn bị một backend HTTP lắng nghe ở `127.0.0.1:3000`, có endpoint `/health` và trả về ít nhất hostname/instance ID để phân biệt khi nâng cấp lên nhiều backend.

Ví dụ dưới đây dành cho **ngữ cảnh `http`** (có thể đặt trong tệp được include bên trong `http`):

```nginx
upstream app_backend {
    server 127.0.0.1:3000;
}

server {
    listen 8082;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

Kiểm thử:

```bash
curl -i -H "Host: app.example.test" http://127.0.0.1:8082/health
```

Tự trả lời: backend thấy đường dẫn nào, `Host` nào và `X-Forwarded-Proto` nào? `proxy_pass` chuyển request bằng giao thức HTTP đến backend; Nginx vẫn là endpoint mà client kết nối.

Để tập cân bằng tải, chạy thêm instance ở cổng 3001 rồi đổi upstream thành:

```nginx
upstream app_backend {
    server 127.0.0.1:3000 max_fails=3 fail_timeout=10s;
    server 127.0.0.1:3001 max_fails=3 fail_timeout=10s;
}
```

Mặc định, Nginx phân phối theo **weighted round robin** (khi không đặt trọng số thì các backend được chia theo vòng). Có thể đặt `least_conn;` ở đầu `upstream` để ưu tiên backend có ít kết nối đang hoạt động hơn; lựa chọn phù hợp phải dựa trên dạng tải thực tế. `max_fails`/`fail_timeout` là một phần cơ chế kiểm tra lỗi **thụ động**, không tương đương active health check liên tục. Khi thử ngắt một backend, xét cả thời gian timeout và khả năng một request đang thực hiện vẫn thất bại.

**Câu hỏi bắt buộc:** Khi backend trả `404`, Nginx có tự sinh `502` không? Không: `404` từ backend thường được chuyển về client; `502` phổ biến khi Nginx không thể nhận phản hồi hợp lệ từ upstream. Phân biệt nguồn tạo mã lỗi bằng access/error log.

## 7. Chuyển từ HTTP sang HTTPS

TLS termination tại Nginx cho phép client nói HTTPS với Nginx, trong khi kết nối từ Nginx đến backend có thể dùng HTTP trên mạng nội bộ được kiểm soát hoặc HTTPS khi cần bảo mật đầu cuối. Trước khi cấu hình, cần có **hostname thực**, chứng chỉ và khóa riêng phù hợp với hostname, cùng quyết định ai chịu trách nhiệm cấp/gia hạn chứng chỉ.

Một cấu hình nền, khi chứng chỉ đã được cấp và đường dẫn tệp chính xác:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /path/to/fullchain.pem;
    ssl_certificate_key /path/to/privatekey.pem;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

server {
    listen 80;
    server_name app.example.com;
    return 301 https://$host$request_uri;
}
```

Các `server` này dùng `upstream app_backend` đã định nghĩa ở trên và chỉ là mẫu; **đường dẫn `/path/to/...` phải được thay bằng tệp có thật**. Khi triển khai ACME HTTP-01, có thể cần bố trí riêng đường dẫn xác minh chứng chỉ trước khi bật redirect toàn bộ.

Kiểm tra bằng `curl -Iv https://app.example.com/` và `openssl s_client -connect app.example.com:443 -servername app.example.com`. Lỗi kết nối TLS khác lỗi HTTP của backend: kiểm tra DNS, cổng, SNI, thời hạn và chuỗi CA trước khi kết luận proxy hỏng. Không sử dụng `curl -k` làm bằng chứng chứng chỉ hợp lệ; tùy lab có thể dùng `--cacert` để tin CA thử nghiệm. Bảo vệ private key bằng quyền truy cập tối thiểu; chỉ bật HSTS sau khi chắc chắn toàn bộ hostname cần thiết đã phục vụ HTTPS ổn định.

## 8. Chủ đề nâng cao và điểm dễ sai

### 8.1. Cache có kiểm soát

Cache ở Nginx có ích khi nhiều client yêu cầu cùng một nội dung có thể dùng chung. Cấu hình thường bao gồm vùng lưu trữ trong `http`:

```nginx
proxy_cache_path /var/cache/nginx levels=1:2
                 keys_zone=public_assets:10m max_size=1g
                 inactive=30m use_temp_path=off;
```

Và ở `location` phục vụ tài nguyên được phép cache:

```nginx
location /assets/ {
    proxy_pass http://app_backend;
    proxy_cache public_assets;
    proxy_cache_valid 200 10m;
    add_header X-Cache-Status $upstream_cache_status always;
}
```

Thư mục cache phải tồn tại hoặc được Nginx tạo phù hợp và có quyền ghi. Kiểm tra `MISS`, sau đó `HIT` qua `X-Cache-Status`, đồng thời xem cache key, `Cache-Control`, cookie, header xác thực và quy tắc vô hiệu hóa. **Chỉ cache dữ liệu công khai an toàn để dùng chung**; response theo phiên người dùng, chứa thông tin cá nhân hoặc cần nhất quán tức thì phải được đánh giá riêng.

### 8.2. WebSocket và gRPC

WebSocket bắt đầu bằng HTTP Upgrade; ở nhiều cấu hình Nginx, cần chủ động chuyển các header hop-by-hop cho backend:

```nginx
# Đặt trong ngữ cảnh http
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Đặt bên trong location WebSocket
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
proxy_pass http://app_backend;
proxy_read_timeout 1h;
```

Các dòng cuối là **chỉ thị cần chèn vào một `location`**, không phải cấu hình server hoàn chỉnh. Kiểm thử handshake `101 Switching Protocols`, dữ liệu hai chiều và việc đóng kết nối khi timeout. `proxy_read_timeout` là khoảng chờ giữa các lần đọc từ upstream, không mặc định là tổng thời lượng phiên.

gRPC dùng HTTP/2 và được proxy bằng chỉ thị `grpc_pass`, chẳng hạn `grpc_pass grpc://grpc_backend;` trong `location` thích hợp sau khi định nghĩa `upstream grpc_backend`. Cần kiểm tra khả năng hỗ trợ HTTP/2, mã trạng thái gRPC, timeout và TLS của cả hai phía. **Không thay `grpc_pass` bằng `proxy_pass` theo thói quen**, vì đó là hai kiểu proxy khác nhau.

### 8.3. Giới hạn lưu lượng, truy cập và tin cậy địa chỉ IP

Định nghĩa vùng giới hạn ở `http`:

```nginx
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;
```

Áp dụng tại một `location` có `proxy_pass` tới backend:

```nginx
limit_req zone=api_per_ip burst=20 nodelay;
```

Thử gửi request vượt ngưỡng và quan sát mã phản hồi cùng log; Nginx mặc định thường trả `503` cho request bị `limit_req` từ chối, có thể thay đổi bằng `limit_req_status` (ví dụ 429). `allow`/`deny` hữu ích cho route quản trị, nhưng không thay thế xác thực và phân quyền của ứng dụng.

Nếu có CDN hoặc load balancer đứng trước Nginx, `$remote_addr` ban đầu có thể là địa chỉ proxy. Chỉ dùng `set_real_ip_from` với dải proxy **thực sự tin cậy** và cấu hình `real_ip_header` theo kiến trúc; không coi `X-Forwarded-For` do client tự gửi là danh tính đáng tin.

## 9. Vận hành, chẩn đoán và khôi phục

Một lần thay cấu hình an toàn có nhịp cố định: **ghi lại phiên bản đang chạy → sửa nhỏ → `nginx -t` → reload → kiểm tra luồng thực → đọc log**. Nếu lỗi, phục hồi tệp cấu hình trước đó rồi kiểm tra và reload lại. Cần hiểu `reload` thành công không bảo đảm backend hoặc TLS hoạt động đúng; chỉ request thực tế mới xác nhận điều đó.

Các tín hiệu nên quan sát gồm số request và mã HTTP, độ trễ tổng `$request_time`, độ trễ upstream `$upstream_response_time`, backend được chọn `$upstream_addr`, cùng tỷ lệ timeout và lỗi 5xx. Nếu định nghĩa `log_format`, hãy đặt ở ngữ cảnh `http`; bảo đảm log không vô tình ghi token, cookie nhạy cảm hoặc dữ liệu cá nhân.

| Triệu chứng | Hướng kiểm tra đầu tiên |
| --- | --- |
| Không kết nối được Nginx | Nginx có chạy không, `listen` đúng cổng/IP chưa, firewall hay port mapping có chặn không? |
| `404 Not Found` | Đúng `Host`/`server_name` và `location` chưa? URI bị `proxy_pass` đổi ra sao? Tệp tĩnh có tồn tại không? |
| `403 Forbidden` | Quyền tệp/thư mục, `deny`, thiếu index khi autoindex bị tắt, chính sách bảo mật hệ thống |
| `502 Bad Gateway` | Backend chết/sai cổng, socket/refused, lỗi giao thức, upstream đóng kết nối, lỗi TLS upstream |
| `504 Gateway Timeout` | Kết nối hoặc phản hồi backend quá lâu; xem `proxy_connect_timeout`, `proxy_read_timeout` và thời gian xử lý ứng dụng |
| Vòng lặp redirect / sai scheme | Header `X-Forwarded-Proto`, logic redirect ở backend, HTTP↔HTTPS qua nhiều proxy |
| WebSocket ngắt sớm | Header Upgrade, timeout, heartbeat, proxy trung gian |
| Dữ liệu cache sai | Cache key, thời gian sống, cookie/auth, biến thể theo host/query/header |
| TLS báo lỗi | Hostname/SNI, chứng chỉ và chain, hạn dùng, cổng 443, trust store của client |

Bộ lệnh chẩn đoán nền:

```bash
sudo nginx -t
curl -v -H "Host: app.example.test" http://127.0.0.1:8082/health
curl -i http://127.0.0.1:3000/health
sudo ss -lntp
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Đường dẫn log, quyền truy cập và tên dịch vụ tùy bản cài. Khi so sánh `curl` gọi trực tiếp backend với `curl` đi qua Nginx, hãy giữ cùng URI và header cần thiết để khoanh vùng lỗi. Chỉ tăng timeout sau khi xác định nguyên nhân chậm; timeout lớn có thể che giấu backend treo và giữ tài nguyên lâu hơn.

## 10. Bài tổng hợp cuối lộ trình

Dựng một hệ thống nhỏ gồm trang tĩnh `site.example.test`, API `app.example.test`, hai backend trả instance ID, và Nginx làm điểm vào. Có thể dùng hostname `.test` kèm file hosts và cổng lab; với HTTPS thực, dùng tên miền và chứng chỉ phù hợp.

Yêu cầu nghiệm thu:

1. **Định tuyến:** Hai virtual host đi đến đúng đích; `/health` trả 200, route không tồn tại trả lỗi phù hợp.
2. **Reverse proxy:** API nhận được path và header mong đợi; có thử trường hợp `proxy_pass` giữ và thay tiền tố URI.
3. **Cân bằng tải:** Các request lần lượt xuất hiện ở hai backend; khi tắt một backend, quan sát lỗi/thời gian phục hồi và mô tả giới hạn của cơ chế passive failure.
4. **HTTPS:** Client xác thực được chứng chỉ và hostname; HTTP được chuyển hướng hợp lý; request đến ứng dụng biết scheme gốc.
5. **Nâng cao:** Chọn một endpoint công khai để cache và quan sát hit/miss; thử một endpoint WebSocket hoặc gRPC nếu backend hỗ trợ.
6. **Kiểm soát truy cập:** Route quản trị có chính sách truy cập; route API có giới hạn lưu lượng và mã lỗi xác định khi vượt ngưỡng.
7. **Vận hành:** Lưu cấu hình đã kiểm tra, lệnh curl/kiểm thử cùng kết quả, mẫu log hữu ích, một tình huống lỗi 502/504 và quy trình rollback.

**Sản phẩm học tập** nên gồm: sơ đồ request đi từ client tới Nginx/backend; tệp cấu hình có chú thích ngữ cảnh; các lệnh kiểm thử tái lập; bảng kết quả mong đợi và thực tế; nhật ký chẩn đoán một lỗi đã chủ động tạo ra. Có đủ bằng chứng này thì người học không chỉ nhớ chỉ thị Nginx mà còn có thể giải thích và vận hành đường đi của một request web.

## 11. Cách tự học tiếp sau khi hoàn thành

Khi đã đạt các mốc trên, mở rộng theo nhu cầu thực tế: HTTP/2 và HTTP/3 trên phiên bản Nginx đang dùng, chính sách timeout theo loại workload, upstream TLS và xác thực backend, giám sát/tổng hợp log, cấu hình dưới dạng mã nguồn và quy trình phát hành có kiểm thử tự động. Trước khi dùng một chỉ thị mới, luôn đối chiếu **phiên bản Nginx, mô-đun được biên dịch và ngữ cảnh mà chỉ thị được phép xuất hiện**.

Tham khảo cú pháp trực tiếp từ tài liệu chính thức: [NGINX Documentation](https://nginx.org/en/docs/), đặc biệt nhóm [HTTP Core](https://nginx.org/en/docs/http/ngx_http_core_module.html), [HTTP Proxy](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [HTTP Upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) và [Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html).
