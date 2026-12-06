# Nginx là gì và những bài toán mà proxy Nginx giải quyết

## 1. Bức tranh tổng quan

Khi một ứng dụng web có vài người dùng, ta có thể mở trực tiếp cổng của ứng dụng (chẳng hạn cổng 3000 hoặc 8080) để nhận HTTP request. Khi hệ thống cần phục vụ tên miền, HTTPS, nhiều ứng dụng, nhiều bản sao backend và lượng truy cập lớn hơn, cách làm này nhanh chóng bộc lộ hạn chế: mỗi dịch vụ phải tự xử lý kết nối từ Internet, chứng chỉ, định tuyến và một phần công việc vận hành.

**Nginx** (đọc gần giống *engine-x*) là phần mềm máy chủ web và proxy có kiến trúc xử lý kết nối theo sự kiện. Trong triển khai phổ biến, Nginx đứng ở phía trước các ứng dụng để nhận HTTP/HTTPS từ client, xử lý một số yêu cầu ngay tại Nginx và chuyển các yêu cầu còn lại tới backend phù hợp.

Nginx có thể đảm nhiệm nhiều vai trò:

- **Web server:** phục vụ trực tiếp HTML, CSS, JavaScript, ảnh và tệp tĩnh.
- **Reverse proxy:** nhận request thay mặt một hoặc nhiều máy chủ ứng dụng.
- **Load balancer:** phân phối request tới nhiều backend trong cùng một nhóm.
- **TLS terminator:** thiết lập kết nối HTTPS với client và quản lý chứng chỉ ở điểm vào.
- **HTTP cache:** lưu tạm phản hồi đủ điều kiện để giảm tải và độ trễ cho backend.
- **Cổng kiểm soát lưu lượng:** áp dụng giới hạn tốc độ, giới hạn kết nối, quy tắc truy cập và ghi log tập trung.

Nginx cũng có thể proxy một số giao thức khác, chẳng hạn WebSocket, gRPC và TCP/UDP khi được cấu hình đúng module và giao thức. Tuy nhiên, Nginx **không thay thế logic nghiệp vụ, cơ sở dữ liệu, cơ chế xác thực của ứng dụng hay toàn bộ hệ thống bảo mật**.

### Sau bài này, người học có thể

1. Giải thích Nginx khác gì với ứng dụng backend và phân biệt reverse proxy với forward proxy.
2. Mô tả đường đi của request qua tên miền, virtual host, location và upstream.
3. Chọn đúng vai trò của Nginx cho các nhu cầu HTTPS, phục vụ tệp tĩnh, định tuyến, cân bằng tải và cache.
4. Đọc một cấu hình reverse proxy cơ bản, dự đoán backend nhận URI nào và kiểm tra lỗi thường gặp.
5. Nhận ra giới hạn của Nginx để thiết kế hệ thống có khả năng vận hành, mở rộng và chẩn đoán.

## 2. Reverse proxy đứng ở đâu trong hệ thống?

Giả sử một hệ thống có giao diện web chạy ở cổng 3000 và API chạy trên hai máy ở cổng 8080. Người dùng chỉ cần truy cập một địa chỉ công khai. Nginx nhận request, chọn cách xử lý dựa trên tên miền và đường dẫn, sau đó trả response cho client.

~~~mermaid
flowchart LR
    C["Trình duyệt / Client"] -->|"HTTPS: 443"| N["Nginx<br/>Virtual host + location"]
    N -->|"/static/*"| S["Tệp tĩnh<br/>trên máy chủ"]
    N -->|"/"| W["Frontend<br/>127.0.0.1:3000"]
    N -->|"/api/*"| U["Upstream API"]
    U --> A1["API 1<br/>10.0.0.11:8080"]
    U --> A2["API 2<br/>10.0.0.12:8080"]
    A1 --> D[("Cơ sở dữ liệu")]
    A2 --> D
~~~

Luồng xử lý điển hình:

1. Client phân giải tên miền thành địa chỉ IP và kết nối tới Nginx.
2. Nếu dùng HTTPS, Nginx và client thực hiện bắt tay TLS; Nginx xuất trình chứng chỉ phù hợp.
3. Nginx chọn khối cấu hình máy chủ theo cổng nhận request và tên miền; sau đó chọn quy tắc <code>location</code>.
4. Với tệp tĩnh, Nginx có thể tự đọc và gửi tệp. Với request động, Nginx mở hoặc tái sử dụng kết nối tới backend.
5. Backend trả response cho Nginx; Nginx chuyển response về client, có thể thêm header, ghi log hoặc cache nếu đã cấu hình.

Người dùng thường không biết ứng dụng thực sự chạy ở cổng nào hoặc trên máy nào. Chính Nginx tạo ra **một điểm vào ổn định** để backend có thể thay đổi độc lập với URL công khai.

### Reverse proxy khác forward proxy

| Tiêu chí | Reverse proxy | Forward proxy |
| --- | --- | --- |
| Đứng thay cho | Một hoặc nhiều server đích | Một hoặc nhiều client |
| Phía thường triển khai | Hạ tầng cung cấp ứng dụng | Mạng phía người dùng / tổ chức |
| Bên ngoài thường thấy | Một địa chỉ dịch vụ công khai | Địa chỉ proxy để đi ra Internet |
| Ví dụ | Nginx chuyển <code>/api</code> tới cụm API | Proxy công ty cho máy nhân viên truy cập web |

Nginx trong module này chủ yếu được xét ở vai trò **reverse proxy**. Khả năng proxy TCP/UDP qua <code>stream</code> thuộc phạm vi khác với định tuyến HTTP theo <code>Host</code> hoặc URI.

## 3. Những bài toán thực tế được giải quyết

| Bài toán | Cơ chế Nginx | Giá trị đem lại |
| --- | --- | --- |
| Cần một tên miền cho nhiều ứng dụng | <code>server_name</code> và <code>location</code> | Gom frontend, API và tài nguyên tĩnh dưới một điểm vào |
| Backend chỉ lắng nghe cổng nội bộ | <code>proxy_pass</code> | Không cần công khai trực tiếp mọi cổng backend |
| Nhiều bản sao backend | <code>upstream</code> và thuật toán cân bằng tải | Chia lưu lượng, tăng năng lực phục vụ |
| Trình duyệt yêu cầu HTTPS | <code>listen ... ssl</code>, chứng chỉ và khóa TLS | Mã hóa kết nối giữa client và điểm vào |
| Tệp tĩnh tốn tài nguyên ứng dụng | <code>root</code> hoặc <code>alias</code> | Nginx phục vụ tệp mà không gọi backend |
| Nội dung công khai được đọc lặp lại | <code>proxy_cache</code> | Giảm số lượt xử lý của backend khi cache hợp lệ |
| Cần kết nối hai chiều, lâu dài | WebSocket Upgrade và timeout phù hợp | Hỗ trợ chat, cập nhật thời gian thực |
| Dịch vụ sử dụng gRPC | <code>grpc_pass</code>, HTTP/2 | Đưa dịch vụ gRPC qua một điểm vào |
| Client gửi quá nhiều request | <code>limit_req</code>, <code>limit_conn</code>, <code>allow</code>/<code>deny</code> | Giảm tải đột biến, giới hạn truy cập theo chính sách |
| Khó biết request chậm ở đâu | Access log, error log, chỉ số thời gian upstream | Phân biệt độ trễ tại proxy, kết nối và backend |

Các cơ chế trên giải quyết những nhóm vấn đề khác nhau. Ví dụ, cân bằng tải giúp phân phối công việc nhưng không tự làm cơ sở dữ liệu chịu tải tốt hơn; cache giúp đọc nhanh nhưng có nguy cơ trả dữ liệu cũ nếu quy tắc hết hạn sai; TLS ở Nginx mã hóa chặng client → Nginx, chưa mặc nhiên mã hóa chặng Nginx → backend.

## 4. Các khối cấu hình cần hiểu

Nginx tổ chức cấu hình theo **context** (phạm vi đặt directive):

- <code>events</code>: một số thiết lập xử lý kết nối.
- <code>http</code>: các cấu hình dùng cho xử lý HTTP, ví dụ log format, cache zone, upstream và virtual host.
- <code>upstream</code>: định nghĩa nhóm backend và cách lựa chọn máy nhận request.
- <code>server</code>: một virtual host, thường gắn với cổng và tên miền.
- <code>location</code>: quy tắc xử lý một nhóm URI bên trong virtual host.

Một cấu trúc rút gọn có dạng:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Đây là sơ đồ cấu trúc, không có nghĩa phải chèn thêm một khối <code>http</code> vào bất kỳ tệp cấu hình nào. Trong nhiều bản cài Linux, tệp <code>nginx.conf</code> đã có <code>http</code> và <code>include /etc/nginx/conf.d/*.conf;</code> bên trong; tệp thuộc <code>conf.d</code> thường chỉ cần các khối <code>upstream</code> và <code>server</code>. Cần kiểm tra cấu trúc cấu hình đang dùng trước khi dán ví dụ.

Hai bước chọn đích nên tách bạch:

1. **Virtual host:** Nginx chọn cấu hình <code>server</code> phù hợp với địa chỉ/cổng lắng nghe và tên miền được gửi; <code>default_server</code> xử lý trường hợp không khớp theo cấu hình.
2. **Location:** trong server đã chọn, Nginx xét các quy tắc đường dẫn. Có so khớp chính xác (<code>=</code>), tiền tố, tiền tố ưu tiên (<code>^~</code>) và biểu thức chính quy (<code>~</code>/<code>~*</code>). Quy tắc chọn không đơn thuần là “khai báo trước thì thắng”.

Ví dụ, request <code>GET /api/users</code> có thể đi tới nhóm API, còn <code>GET /static/logo.svg</code> được đọc từ đĩa. Cùng một tên miền nhưng vòng xử lý hoàn toàn khác nhau.

## 5. Cấu hình reverse proxy đầu tiên

Giả sử đây là môi trường minh họa:

- Tên miền: <code>app.example.test</code> (tên miền dành cho ví dụ).
- Frontend: <code>127.0.0.1:3000</code>.
- Hai API: <code>10.0.0.11:8080</code> và <code>10.0.0.12:8080</code>.
- Tệp tĩnh: <code>/srv/www/app/static/</code>.

Ví dụ dưới đây được đặt **trực tiếp trong context <code>http</code>** (chẳng hạn một tệp <code>conf.d</code> đã được include ở đó):

~~~nginx
upstream frontend_pool {
    server 127.0.0.1:3000;
    keepalive 16;
}

upstream api_pool {
    least_conn;
    server 10.0.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 80;
    server_name app.example.test;

    access_log /var/log/nginx/app.access.log;
    error_log /var/log/nginx/app.error.log warn;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;

    location /static/ {
        alias /srv/www/app/static/;
        expires 1d;
    }

    location /api/ {
        proxy_pass http://api_pool;
    }

    location / {
        proxy_pass http://frontend_pool;
    }
}
~~~

Đọc cấu hình theo kết quả thực tế:

| Request | Nginx xử lý ra sao? |
| --- | --- |
| <code>GET /static/logo.svg</code> | Tìm tệp <code>/srv/www/app/static/logo.svg</code> |
| <code>GET /api/users?page=1</code> | Chuyển tới một API trong <code>api_pool</code>, giữ URI <code>/api/users?page=1</code> |
| <code>GET /dashboard</code> | Chuyển tới frontend ở cổng 3000 |

<code>proxy_pass</code> đưa request đến backend. <code>upstream</code> đặt tên cho một nhóm đích và cho phép Nginx chọn server trong nhóm. Với <code>least_conn</code>, Nginx ưu tiên backend có ít kết nối đang hoạt động hơn theo cơ chế của thuật toán; nếu không khai báo thuật toán, cân bằng tải HTTP mặc định dùng round robin có trọng số.

### Một dấu gạch chéo có thể đổi đường dẫn backend nhận

Với cùng request <code>/api/users</code>, hai phương án cấu hình **thay thế nhau** dưới đây tạo URI khác nhau tại backend (không đặt cả hai vào cùng một <code>server</code>):

~~~nginx
# Phương án A: backend nhận /api/users
location /api/ {
    proxy_pass http://api_pool;
}

# Phương án B: backend nhận /users
location /api/ {
    proxy_pass http://api_pool/;
}
~~~

Ở phương án B, <code>proxy_pass</code> có thành phần URI là dấu <code>/</code> ở cuối, nên Nginx thay tiền tố khớp với <code>location /api/</code> bằng <code>/</code>. Cách xử lý còn phụ thuộc dạng location và rewrite, nên phải kiểm tra URI thực nhận ở backend khi đổi quy tắc.

Tương tự, <code>root</code> và <code>alias</code> không hoán đổi tùy ý: <code>root</code> nối URI với thư mục gốc, còn <code>alias</code> thay phần đường dẫn khớp location. Với <code>location /static/</code> và <code>alias /srv/www/app/static/;</code>, dấu <code>/</code> cuối giúp ánh xạ thư mục như dự kiến.

### Các header cần lưu ý

| Header | Vì sao thường được chuyển? |
| --- | --- |
| <code>Host</code> | Giúp backend biết tên miền công khai được client yêu cầu |
| <code>X-Real-IP</code> | Cung cấp IP mà Nginx quan sát được của bên gửi trực tiếp |
| <code>X-Forwarded-For</code> | Ghi chuỗi địa chỉ qua các proxy, phục vụ log và các cơ chế nhận diện IP |
| <code>X-Forwarded-Proto</code> | Báo request phía client dùng HTTP hay HTTPS, hữu ích cho redirect và URL tuyệt đối |

Các giá trị <code>X-Forwarded-*</code> chỉ đáng tin khi backend có **mô hình tin cậy proxy** rõ ràng. Backend nên chặn truy cập trực tiếp từ Internet hoặc chỉ tin header do proxy được ủy quyền đưa vào. Nếu trước Nginx còn có CDN/load balancer, <code>$remote_addr</code> có thể là IP của tầng đó; khi cần IP client thật phải cấu hình <code>set_real_ip_from</code> và <code>real_ip_header</code> đúng dải proxy đáng tin.

## 6. HTTPS và cân bằng tải không giải quyết mọi thứ

### TLS termination

HTTPS giúp client xác minh máy chủ và bảo mật dữ liệu trên đường truyền. Mô hình thường gặp:

~~~text
Client --HTTPS--> Nginx --HTTP trong mạng tin cậy--> Backend
~~~

Để chuyển từ ví dụ HTTP sang HTTPS, thay server HTTP dùng cho ứng dụng bằng một server chuyển hướng và một server xử lý cổng 443. Phần cấu hình rút gọn:

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name app.example.test;

    ssl_certificate     /etc/ssl/app/fullchain.pem;
    ssl_certificate_key /etc/ssl/app/privkey.pem;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://frontend_pool;
    }
}
~~~

Đường dẫn chứng chỉ chỉ mang tính minh họa; cần thay bằng chứng chỉ/khóa hợp lệ và bổ sung các location ứng dụng từ ví dụ trước. Directive <code>http2 on;</code> dùng cho phiên bản Nginx hỗ trợ nó (từ 1.25.1); các bản cũ thường khai báo HTTP/2 cùng directive <code>listen</code>. Có thể cấu hình HTTPS từ Nginx tới backend nếu môi trường yêu cầu mã hóa cả chặng nội bộ. Nginx **không tự cấp phát hay gia hạn chứng chỉ** nếu không được tích hợp với một cơ chế quản lý chứng chỉ phù hợp.

### Cân bằng tải và khả năng sẵn sàng

Một upstream có thể dùng round robin, <code>least_conn</code>, <code>ip_hash</code> hoặc trọng số tùy bài toán và phiên bản Nginx. Tuy nhiên:

- Request phân tán không có nghĩa trạng thái phiên làm việc tự đồng bộ. Backend cần stateless, session store dùng chung hoặc chiến lược session affinity phù hợp.
- Các tham số như <code>max_fails</code>/<code>fail_timeout</code> hỗ trợ nhận biết lỗi thụ động trong cấu hình upstream phù hợp; không nên hiểu đó là kiểm tra sức khỏe chủ động đầy đủ trong mọi bản Nginx.
- Retry sang backend khác có thể gây hệ quả cho thao tác không idempotent nếu không kiểm soát điều kiện thử lại.
- Một máy Nginx duy nhất vẫn là điểm lỗi đơn. Khả năng sẵn sàng cao cho điểm vào cần thêm cơ chế dự phòng Nginx hoặc load balancer phía trước.

Nginx có thể phân phối request rất hiệu quả, nhưng hiệu năng hệ thống cuối cùng vẫn phụ thuộc database, CPU ứng dụng, kết nối mạng, hàng đợi và từng dịch vụ phụ thuộc.

## 7. Những tính năng được mở rộng từ reverse proxy

### Cache HTTP

Khi backend tạo phản hồi công khai ít thay đổi, Nginx có thể lưu phản hồi trong khoảng thời gian quy định. Lần truy cập tiếp theo đủ điều kiện sẽ lấy từ cache, không cần gọi backend.

~~~nginx
# Đặt ở context http:
proxy_cache_path /var/cache/nginx/public
    levels=1:2
    keys_zone=public_cache:10m
    max_size=1g
    inactive=10m;

# Đặt bên trong server thích hợp:
location /public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 1m;
    add_header X-Cache $upstream_cache_status always;
    proxy_pass http://api_pool;
}
~~~

Ví dụ dùng hai đoạn ở **hai context khác nhau**, không phải một tệp cấu hình độc lập. Header <code>X-Cache</code> giúp quan sát trạng thái như MISS hoặc HIT. Chỉ cache khi hiểu rõ quy tắc phân biệt người dùng, query parameter, cookie, header xác thực và tính nhất quán. Không nên tự ý cache response riêng tư hoặc dữ liệu tài khoản.

### WebSocket

WebSocket thường khởi đầu bằng HTTP/1.1 Upgrade rồi giữ một kết nối hai chiều. Reverse proxy cần chuyển các header nâng cấp giao thức và đặt timeout thích hợp cho kết nối lâu:

~~~nginx
# Đặt ở context http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Đặt trong server:
location /ws/ {
    proxy_pass http://frontend_pool;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
~~~

Nginx chỉ chuyển tiếp đúng giao thức; backend vẫn phải triển khai WebSocket. Lưu ý: khi thêm <code>proxy_set_header</code> bên trong một location, việc kế thừa các directive cùng loại từ cấp server có thể thay đổi; cần khai báo lại các header cần thiết như <code>X-Forwarded-For</code> nếu backend sử dụng chúng.

### gRPC

gRPC thường sử dụng HTTP/2. Nginx có thể tiếp nhận kết nối HTTP/2 từ client rồi chuyển request tới backend bằng <code>grpc_pass</code>:

~~~nginx
# Đặt ở context http:
upstream grpc_pool {
    server 127.0.0.1:50051;
}

# Đặt trong server HTTPS đã bật HTTP/2:
location / {
    grpc_pass grpc://grpc_pool;
}
~~~

Ví dụ trên dành cho một virtual host phục vụ gRPC; thực tế có thể dùng tên miền riêng hoặc cấu hình routing phù hợp. <code>grpc://</code> là kết nối gRPC không TLS tới upstream; <code>grpcs://</code> dành cho upstream gRPC dùng TLS. Không thể thay máy chủ gRPC bằng HTTP/1.1 backend thông thường chỉ bằng cách đổi directive.

### Giới hạn lưu lượng và truy cập

Rate limiting giúp giảm tải từ các client gửi nhiều request trong thời gian ngắn:

~~~nginx
# Context http: tạo vùng lưu trạng thái theo địa chỉ IP
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

# Trong server, ở location cần bảo vệ:
location /api/ {
    limit_req zone=per_ip burst=20 nodelay;
    limit_req_status 429;
    proxy_pass http://api_pool;
}
~~~

Giới hạn này theo khóa IP Nginx đang nhận diện, **không đồng nghĩa** với quota theo tài khoản người dùng. Khi có nhiều proxy phía trước hoặc nhiều bản Nginx, cần xác định đúng IP thực và phạm vi chia sẻ trạng thái. Có thể bổ sung <code>allow</code>/<code>deny</code> cho các mạng nội bộ, <code>limit_conn</code> cho số kết nối và cơ chế xác thực phù hợp. Nginx là một lớp bảo vệ bổ sung, không tự biến ứng dụng thành hệ thống chống tấn công đầy đủ.

## 8. Logging và chẩn đoán lỗi

Muốn biết request chậm do Nginx hay do backend, cần thu thập cả kết quả HTTP và thời gian xử lý upstream.

~~~nginx
# Khai báo log_format trong context http:
log_format upstream_timing
    '$remote_addr "$request" status=$status '
    'request_time=$request_time '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time';

# Đặt trong server:
access_log /var/log/nginx/app.access.log upstream_timing;
error_log  /var/log/nginx/app.error.log warn;
~~~

Trong log trên, <code>$request_time</code> là thời gian Nginx xử lý request, còn <code>$upstream_response_time</code> phản ánh thời gian nhận phản hồi từ upstream (có thể có nhiều giá trị khi xảy ra retry). Hai chỉ số giúp khoanh vùng nguyên nhân nhưng chưa đủ để thay thế tracing và metric từ ứng dụng. Cần kiểm soát việc ghi token, cookie và dữ liệu cá nhân vào log.

| Hiện tượng | Hướng điều tra đầu tiên |
| --- | --- |
| **502 Bad Gateway** | Backend từ chối kết nối, lỗi giao thức, đóng kết nối sớm; kiểm tra error log, IP/cổng và backend |
| **504 Gateway Timeout** | Backend không phản hồi đúng hạn hoặc trục trặc kết nối; kiểm tra timeout và xử lý chậm |
| **503 Service Unavailable** | Backend hoặc cấu hình giới hạn/từ chối dịch vụ; kiểm tra upstream và chính sách giới hạn |
| **404 Not Found** | Sai location, URI chuyển tiếp, <code>root</code>/<code>alias</code> hoặc route của ứng dụng |
| **403 Forbidden** | Quyền đọc tệp, chỉ mục thư mục hoặc chính sách <code>allow</code>/<code>deny</code> |
| **413 Content Too Large** | Body request vượt <code>client_max_body_size</code> đang cấu hình |
| **429 Too Many Requests** | Rate limit đang từ chối request nếu đã đặt <code>limit_req_status 429</code> |
| **499 trong access log Nginx** | Client đã đóng kết nối trước khi Nginx trả xong response; cần tìm nguyên nhân, không mặc định quy lỗi cho backend |
| Vòng lặp HTTP ↔ HTTPS | Ứng dụng hiểu sai scheme hoặc chuỗi proxy; kiểm tra redirect và <code>X-Forwarded-Proto</code> |

Quy trình kiểm tra gọn trên một máy Linux chạy Nginx qua systemd:

~~~bash
# Kiểm tra cú pháp và tham chiếu cấu hình trước khi reload
sudo nginx -t

# Chỉ reload sau khi kiểm tra thành công
sudo systemctl reload nginx

# Giả lập tên miền trỏ vào Nginx cục bộ
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/api/health

# Kiểm tra đường dẫn tệp tĩnh
curl -I --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/static/logo.svg
~~~

Các lệnh minh họa giả định backend đã chạy, tệp tồn tại và tên miền/cổng khớp cấu hình HTTP ở mục 5. Nếu đã thay bằng cấu hình HTTPS ở mục 6 thì cần kiểm tra qua cổng 443 với chứng chỉ hợp lệ. Khi có lỗi, đọc error log tương ứng, thử kết nối thẳng tới backend từ máy Nginx và đối chiếu URI/backend nhận được. Không nên tăng timeout trước khi biết vì sao upstream chậm.

## 9. Giới hạn, đánh đổi và những hiểu nhầm hay gặp

1. **Nginx không tự sửa ứng dụng chậm.** Cache, keepalive hoặc cân bằng tải có thể giảm tải ở một số điểm; truy vấn database thiếu index vẫn gây chậm.
2. **Một lớp proxy làm tăng điểm cần cấu hình.** Sai header, URI, timeout, buffer hoặc TLS có thể khiến hệ thống lỗi dù backend hoạt động bình thường.
3. **Không phải mọi request đều nên cache.** Response phụ thuộc phiên đăng nhập, quyền truy cập và dữ liệu vừa thay đổi cần quy tắc cache riêng.
4. **Đặt Nginx trước backend không mặc định chặn đường truy cập trực tiếp.** Firewall, chính sách mạng và cấu hình lắng nghe backend vẫn phải đúng.
5. **Nginx không tự đảm bảo high availability.** Cần xử lý sức khỏe backend, điểm vào dự phòng và sự phụ thuộc dữ liệu trong thiết kế tổng thể.
6. **Proxy không mặc nhiên hiểu danh tính người dùng.** Rate limit theo IP, xác thực ứng dụng và quota theo tài khoản là các cơ chế khác nhau.
7. **WebSocket, gRPC và upload lớn cần cấu hình phù hợp.** Các yêu cầu dài hoặc streaming liên quan đến giao thức, timeout và buffering; không thể giả định một cấu hình HTTP ngắn sẽ phù hợp mọi loại lưu lượng.

## 10. Bài thực hành tư duy

Một đội phát triển có ba thành phần: giao diện quản trị ở cổng 3000, API tại hai máy cổng 8080 và thư mục ảnh tĩnh. Họ muốn phục vụ tất cả bằng <code>https://app.example.test</code>, trong khi các cổng backend chỉ truy cập được từ mạng nội bộ.

**Bước 1 — Thiết kế đường đi:** vẽ bảng ánh xạ <code>/</code> → frontend, <code>/api/</code> → upstream API, <code>/static/</code> → thư mục ảnh. Nêu rõ API mong đợi URI bắt đầu bằng <code>/api/</code> hay cần bỏ tiền tố đó.

**Bước 2 — Chọn chức năng:** dùng virtual host và location cho định tuyến, upstream cho hai API, TLS termination cho HTTPS, access/error log để quan sát. Chỉ thêm cache khi biết dữ liệu nào công khai và có thể lưu tạm.

**Bước 3 — Dự đoán lỗi:**

- Nếu <code>/api/users</code> bị 404 nhưng gọi backend trực tiếp với <code>/users</code> thành công, hãy kiểm tra quy tắc URI của <code>proxy_pass</code>.
- Nếu mọi đường dẫn API đều trả 502, hãy kiểm tra địa chỉ/port upstream, trạng thái tiến trình và kết nối mạng từ máy Nginx.
- Nếu người dùng bị chuyển hướng liên tục giữa HTTP và HTTPS, hãy kiểm tra chặng TLS và thông tin scheme mà backend tin cậy.

**Bước 4 — Xác minh:** kiểm tra cú pháp với <code>nginx -t</code>, reload, thử từng nhóm URL, xem access/error log, rồi so sánh request thực nhận ở backend với đường dẫn dự kiến.

Khi hoàn thành, người học nên trả lời được câu hỏi cốt lõi: **“Một request được Nginx nhận tại đâu, quy tắc nào quyết định đích đến, request tới backend có hình dạng gì và quan sát lỗi ở đâu?”** Đó là nền tảng để đi sâu vào virtual host, upstream, HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập và hiệu năng ở các bài tiếp theo.
