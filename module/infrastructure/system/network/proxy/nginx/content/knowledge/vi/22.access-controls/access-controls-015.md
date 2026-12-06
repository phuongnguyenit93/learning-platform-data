# Bảo vệ endpoint quản trị, trang trạng thái và hệ thống log

## 1. Vì sao phải bảo vệ cả giao diện quản trị, status và log?

Trong chương **Kiểm soát truy cập** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Một reverse proxy thường có nhiều endpoint dành cho vận hành hơn các URL mà người dùng cuối truy cập. Ví dụ:

- **Endpoint quản trị:** giao diện admin, API thay đổi cấu hình, trang deploy hoặc công cụ hỗ trợ.
- **Trang trạng thái:** Nginx status, health check, metrics hoặc dashboard giám sát.
- **Hệ thống log:** access log, error log, audit log, log collector và bản sao lưu.

Những bề mặt này có giá trị cao đối với người vận hành và cả kẻ tấn công. Giao diện quản trị có thể thay đổi dữ liệu hoặc cấu hình; status page có thể tiết lộ địa chỉ, lưu lượng và tình trạng backend; log có thể chứa danh tính người dùng, đường dẫn nội bộ, thông tin lỗi hoặc dữ liệu nhạy cảm.

Bảo vệ chúng cần nhiều lớp: giới hạn mạng, xác thực, TLS, giới hạn quyền filesystem, ghi nhận truy cập và kiểm soát thời gian lưu log. Chỉ đổi URL thành một đường dẫn khó đoán hoặc chỉ đặt Basic Authentication ở một location không đủ để tạo ranh giới an toàn.

Sau bài này, bạn có thể:

1. Xác định endpoint quản trị, status và log nào cần được bảo vệ.
2. Tách listener quản trị khỏi listener phục vụ người dùng công khai.
3. Kết hợp allow/deny với Basic Authentication bằng satisfy all.
4. Bảo vệ trang trạng thái bằng stub_status và giới hạn nguồn truy cập.
5. Phân biệt stub_status của Nginx open source với status API của Nginx Plus.
6. Cấu hình access log và error log riêng cho endpoint nhạy cảm.
7. Thiết kế log format không ghi password, token, cookie hoặc query string nhạy cảm.
8. Bảo vệ log files bằng quyền filesystem, rotation và centralized logging.
9. Xử lý đúng địa chỉ client khi Nginx đứng sau load balancer.
10. Kiểm tra 401, 403, status exposure, log permissions và hoạt động audit bằng một lab độc lập.

## 2. Xác định tài sản và ranh giới tin cậy

### 2.1. Endpoint quản trị

Các đường dẫn thường gặp gồm:

| Nhóm | Ví dụ | Rủi ro khi bị lộ |
| --- | --- | --- |
| Web admin | /admin/, /console/, /manage/ | Đọc hoặc thay đổi dữ liệu và cấu hình |
| Admin API | /api/admin/, /internal/ops/ | Gọi thao tác đặc quyền bằng script |
| Deploy/control | /deploy/, /reload/, /maintenance/ | Thay đổi phiên bản hoặc trạng thái dịch vụ |
| Support tools | /support/, /debug/, /actuator/ | Lộ cấu hình, môi trường, dependency |
| Backup/export | /export/, /reports/private/ | Lộ dữ liệu hoặc bản sao nội bộ |

Tên đường dẫn chỉ là ví dụ. Phải kiểm kê cả host riêng, URI rewrite, route proxy, API và các ứng dụng backend. Một admin route có thể tồn tại dưới nhiều hostname hoặc được truy cập qua location khác nếu cấu hình không nhất quán.

### 2.2. Trang trạng thái và metrics

Một trang trạng thái có thể tiết lộ:

- Số lượng kết nối và request.
- Lưu lượng đang xử lý và mức độ nhàn rỗi.
- Thời điểm hệ thống nhận nhiều kết nối hoặc bị giới hạn tài nguyên.
- Tình trạng hoạt động của các thành phần nếu dùng status API mở rộng.
- Thông tin phiên bản hoặc cấu hình nếu endpoint trả thêm dữ liệu.

Thông tin này giúp vận hành, nhưng cũng hỗ trợ đối phương nhận biết thời điểm hệ thống bận, cấu trúc dịch vụ hoặc thay đổi trong môi trường.

### 2.3. Log là dữ liệu vận hành có độ nhạy cảm

Access log và error log có thể chứa:

- Địa chỉ IP, username, đường dẫn và thời điểm truy cập.
- Query string, referer, user-agent hoặc thông tin do client gửi.
- Tên host, địa chỉ backend, đường dẫn filesystem và thông báo lỗi.
- Token, session ID hoặc dữ liệu cá nhân nếu log format ghi nhầm header/URL.
- Dấu vết hoạt động quản trị và các request bị từ chối.

Log không phải dữ liệu công khai. Không tạo location để phục vụ trực tiếp thư mục log qua HTTP. Chỉ người và hệ thống có nhiệm vụ vận hành/điều tra mới được đọc log theo quyền phù hợp.

### 2.4. Mô hình bảo vệ nhiều lớp

Một mô hình thực tế:

```mermaid
flowchart TD
    C["Client / operator"] --> F["Firewall / private network"]
    F --> N["Nginx management listener"]
    N --> A["IP allowlist"]
    A --> B["Basic auth / application auth"]
    B --> R["Admin route / status endpoint"]
    R --> U["Private upstream or Nginx status"]
    N --> L["Access and error logs"]
    L --> P["Protected log directory"]
    P --> S["Rotation / secure log collector"]
```

Mỗi lớp giải quyết một vấn đề:

- Firewall/private listener giới hạn ai có thể kết nối tới cổng quản trị.
- allow/deny giới hạn nguồn IP ở Nginx.
- Basic Authentication hoặc cơ chế ứng dụng xác minh danh tính.
- TLS bảo vệ credentials và nội dung trên đường truyền.
- Backend private ngăn client đi vòng qua Nginx.
- Log permissions và collector bảo vệ dữ liệu sau khi ghi.

## 3. Tách listener quản trị khỏi traffic công khai

### 3.1. Dùng địa chỉ hoặc cổng quản trị riêng

Nếu hạ tầng cho phép, bind virtual host quản trị vào địa chỉ private hoặc interface quản trị:

```nginx
server {
    listen 10.20.0.10:8443 ssl;
    server_name admin.example.internal;

    ssl_certificate     /etc/nginx/tls/admin/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/admin/privkey.pem;

    # Admin locations...
}
```

Địa chỉ 10.20.0.10 là ví dụ. Địa chỉ này phải thực sự được gán trên máy Nginx. Firewall/security group chỉ nên cho phép VPN, bastion hoặc subnet quản trị kết nối tới cổng này.

Một listener riêng giúp tránh việc admin host vô tình được phục vụ trên listener public. Nó cũng tạo ranh giới dễ kiểm tra trong firewall, load balancer và monitoring.

### 3.2. Nếu phải dùng chung listener public

Có thể bảo vệ một virtual host hoặc prefix quản trị bằng IP allowlist và xác thực. Tuy nhiên, hãy kiểm tra mọi server block, location, rewrite và alias để bảo đảm không có đường dẫn khác dẫn tới cùng tài nguyên mà thiếu lớp bảo vệ.

Dùng location chính xác hoặc prefix có chủ đích. Với route admin dạng prefix, có thể dùng:

```nginx
location ^~ /admin/ {
    # Access policy and proxy configuration
}
```

Tiền tố ^~ khiến Nginx không tiếp tục kiểm tra regex location sau khi đã chọn prefix này. Nó hữu ích khi cấu hình có các regex location phục vụ file tĩnh hoặc route khác. Vẫn phải kiểm tra toàn bộ location tree bằng cấu hình thực tế.

### 3.3. Không công khai upstream quản trị

Nếu Nginx proxy tới ứng dụng admin, backend nên chỉ listen trên loopback hoặc private network:

```nginx
upstream admin_backend {
    server 127.0.0.1:9000;
}
```

Nếu backend lắng nghe trên interface public, client có thể gọi thẳng backend và bỏ qua allowlist, TLS termination hoặc Basic Authentication tại Nginx. Firewall cũng cần ngăn truy cập trực tiếp từ các mạng không tin cậy.

### 3.4. TLS bảo vệ credentials và phiên quản trị

Basic Authentication gửi username/password trong header Authorization dưới dạng Base64. Base64 không phải mã hóa. Nếu dùng Basic Authentication, mọi kết nối qua mạng phải dùng HTTPS/TLS; không dùng HTTP thuần cho cổng quản trị.

Nếu TLS kết thúc ở load balancer phía trước Nginx, đánh giá cả hop load balancer → Nginx và Nginx → backend. Chặng nội bộ cũng cần TLS hoặc một mạng riêng được kiểm soát phù hợp với threat model.

## 4. Giới hạn nguồn truy cập bằng allow và deny

### 4.1. Cấu hình allowlist

Module ngx_http_access_module cung cấp hai directive:

- allow: cho phép địa chỉ hoặc mạng được chỉ định.
- deny: từ chối địa chỉ hoặc mạng được chỉ định.

Ví dụ chỉ cho subnet quản trị:

```nginx
location ^~ /admin/ {
    allow 10.20.0.0/24;
    deny all;

    # Authentication and proxy directives...
}
```

Có thể chỉ định IPv4, IPv6, một địa chỉ đơn hoặc CIDR. Chọn subnet nhỏ nhất phù hợp với các máy quản trị thực tế.

### 4.2. Quy tắc được xét theo thứ tự

Nginx kiểm tra các rule theo thứ tự và dừng ở rule khớp đầu tiên. Ví dụ:

```nginx
allow 10.20.0.0/24;
deny 10.20.0.15;
deny all;
```

Cấu hình trên không đạt mục tiêu loại trừ 10.20.0.15, vì rule allow subnet khớp trước. Đặt ngoại lệ deny trước:

```nginx
deny 10.20.0.15;
allow 10.20.0.0/24;
deny all;
```

Ở cùng cấp cấu hình, allow/deny được kế thừa từ cấp cha chỉ khi cấp hiện tại không khai báo allow hoặc deny nào. Khi thêm rule ở location con, hãy kiểm tra xem các rule ở server/http có còn được kế thừa hay đã bị thay thế.

### 4.3. Kết hợp IP và password với satisfy all

Có thể yêu cầu cả hai điều kiện cùng đúng:

```nginx
location ^~ /admin/ {
    satisfy all;

    allow 10.20.0.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

    proxy_pass http://admin_backend;
}
```

Với satisfy all, request phải được IP access module cho phép và Basic Authentication xác thực thành công. Đây là lựa chọn phù hợp khi chính sách yêu cầu người dùng vừa ở trong mạng quản trị vừa có credentials hợp lệ.

satisfy mặc định là all; khai báo tường minh trong location nhạy cảm giúp người đọc cấu hình hiểu rõ chính sách.

### 4.4. Tránh satisfy any nếu không có chủ đích

```nginx
location ^~ /admin/ {
    satisfy any;

    allow 10.20.0.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

Với satisfy any, chỉ cần một cơ chế cho phép request. Một client từ subnet allow có thể truy cập mà không cần password. Cấu hình này thường không phù hợp nếu mục tiêu là yêu cầu đồng thời IP và credentials.

Chỉ dùng satisfy any khi đã mô tả rõ các nhánh được phép, chẳng hạn một mạng quản trị chuyên dụng được tin cậy hoàn toàn và người dùng bên ngoài mạng đó phải xác thực. Hãy kiểm thử từ từng nhánh.

### 4.5. Địa chỉ client khi đứng sau load balancer

Nếu Nginx nhận kết nối từ load balancer, biến $remote_addr có thể là địa chỉ của load balancer thay vì địa chỉ client cuối. Khi đó allow/deny theo $remote_addr có thể cho phép nhầm hoặc từ chối tất cả người dùng.

Chỉ tin header địa chỉ client từ các proxy đã được xác định:

```nginx
http {
    set_real_ip_from 10.20.0.5;
    set_real_ip_from 10.20.0.6;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
```

Các địa chỉ trên là ví dụ cho hai load balancer được tin cậy. Chỉ thêm địa chỉ/CIDR của proxy thực sự kiểm soát được. Không dùng set_real_ip_from 0.0.0.0/0 hoặc tin mọi header X-Forwarded-For do client gửi.

Firewall cũng nên bảo đảm chỉ load balancer hợp lệ mới có thể kết nối tới listener phía sau. Nếu backend hoặc Nginx nhận kết nối trực tiếp từ Internet, đối phương có thể tự đặt header forwarded để giả mạo IP.

## 5. Bảo vệ endpoint quản trị

### 5.1. Kết hợp IP allowlist và Basic Authentication

Ví dụ bảo vệ admin route và proxy tới backend private:

```nginx
upstream admin_backend {
    server 127.0.0.1:9000;
}

server {
    listen 10.20.0.10:8443 ssl;
    server_name admin.example.internal;

    ssl_certificate     /etc/nginx/tls/admin/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/admin/privkey.pem;

    location ^~ /admin/ {
        satisfy all;

        allow 10.20.0.0/24;
        deny all;

        auth_basic "Admin portal";
        auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

        proxy_pass http://admin_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Basic credentials đã được Nginx kiểm tra.
        # Không chuyển Authorization tới backend nếu backend không cần.
        proxy_set_header Authorization "";
    }
}
```

Nginx kiểm tra IP và credentials trước khi chuyển request. Dòng proxy_set_header Authorization "" ngăn chuyển header Authorization của client tới upstream. Nếu backend cần một cơ chế xác thực riêng, hãy cấu hình credential hoặc service identity riêng thay vì chuyển nguyên password Basic của người vận hành.

### 5.2. Không coi Basic Authentication là phân quyền nghiệp vụ

Basic Authentication xác nhận cặp username/password. Nó không tự phân biệt admin chỉ đọc, admin thay đổi cấu hình, người duyệt deploy hoặc người quản lý tài khoản.

Nếu ứng dụng có nhiều vai trò, hãy tiếp tục kiểm tra role/permission ở ứng dụng. Một lớp Nginx bảo vệ toàn bộ admin host không thay thế authorization ở từng chức năng.

Với admin UI chạy trong trình duyệt, ứng dụng vẫn cần các biện pháp bảo vệ CSRF phù hợp. Trình duyệt có thể tự gửi credentials Basic trong các request thuộc protection space; việc có Basic Authentication không tự loại bỏ rủi ro CSRF.

### 5.3. Giới hạn phương thức nếu ứng dụng có chính sách rõ

Nếu một endpoint chỉ cho phép một số HTTP method, có thể áp dụng limit_except:

```nginx
location ^~ /admin/read-only/ {
    satisfy all;

    allow 10.20.0.0/24;
    deny all;

    auth_basic "Read-only admin";
    auth_basic_user_file /etc/nginx/auth/admin-readonly.htpasswd;

    limit_except GET HEAD {
        deny all;
    }

    proxy_pass http://admin_backend;
}
```

Ví dụ chỉ cho GET và HEAD. Đây chỉ là lớp hạn chế method ở Nginx; ứng dụng vẫn phải kiểm tra quyền và method hợp lệ. Không dùng cách này nếu route cần POST cho login, logout hoặc thao tác đọc hợp lệ.

### 5.4. Không để route admin xuất hiện qua alias hoặc location khác

Kiểm tra:

- Regex location có thể bắt URI admin trước khi prefix được chọn không.
- Rewrite/internal redirect có chuyển request sang location không được bảo vệ không.
- Một hostname khác có proxy tới cùng backend mà thiếu auth không.
- Static alias/root có vô tình phục vụ bản export, file cấu hình hoặc backup không.
- Backend có mở cổng trực tiếp ngoài listener private không.

Dùng nginx -T để xem cấu hình sau khi include. Lệnh này có thể hiển thị thông tin nội bộ; chỉ người có quyền vận hành mới được chạy và chia sẻ output.

## 6. Bảo vệ trang trạng thái bằng stub_status

### 6.1. stub_status cung cấp dữ liệu gì?

Module ngx_http_stub_status_module cung cấp trạng thái cơ bản của Nginx:

| Trường | Ý nghĩa |
| --- | --- |
| Active connections | Số client connection đang hoạt động, bao gồm cả Waiting |
| accepts | Tổng số client connection đã được accept |
| handled | Tổng số connection được xử lý |
| requests | Tổng số HTTP request |
| Reading | Số connection Nginx đang đọc request header |
| Writing | Số connection Nginx đang gửi response |
| Waiting | Số client connection idle chờ request tiếp theo |

stub_status giúp quan sát hoạt động cơ bản của listener. Nó không phải dashboard đầy đủ cho upstream, không trả nội dung log và không thay thế metrics/telemetry của ứng dụng.

### 6.2. Kiểm tra module có được build hay không

ngx_http_stub_status_module không được build mặc định trong mọi bản Nginx. Module cần được bật bằng tùy chọn build:

```bash
nginx -V 2>&1 | grep -- --with-http_stub_status_module
```

Nếu không thấy tùy chọn, directive stub_status có thể báo unknown directive. Hãy kiểm tra package/build options hoặc cài bản Nginx có module phù hợp. Không tạo endpoint giả để thay thế nếu module chưa có.

### 6.3. Chỉ mở status trên loopback

Nếu agent monitoring chạy cùng máy, bind listener vào loopback:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /basic_status {
        stub_status;

        allow 127.0.0.1;
        deny all;

        access_log /var/log/nginx/status-access.log admin_audit;
    }
}
```

Dùng location exact match để chỉ tạo đúng endpoint /basic_status. Listener chỉ bind vào 127.0.0.1 nên máy khác không thể kết nối qua interface mạng. allow/deny thêm lớp giới hạn ở HTTP.

Nếu cần cả IPv6 loopback, cấu hình listener [::1]:8081 và rule allow ::1 theo cách triển khai của hệ thống.

### 6.4. Cho phép monitoring từ mạng quản trị

Nếu collector ở máy khác, bind status listener vào interface private và yêu cầu cả IP lẫn password qua TLS:

```nginx
server {
    listen 10.20.0.10:8444 ssl;
    server_name metrics.example.internal;

    ssl_certificate     /etc/nginx/tls/metrics/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/metrics/privkey.pem;

    location = /basic_status {
        stub_status;

        satisfy all;
        allow 10.20.0.0/24;
        deny all;

        auth_basic "Nginx metrics";
        auth_basic_user_file /etc/nginx/auth/metrics.htpasswd;

        access_log /var/log/nginx/status-access.log admin_audit;
    }
}
```

Firewall chỉ cho monitoring subnet kết nối tới cổng 8444. Tài khoản metrics nên riêng biệt và chỉ cấp cho collector cần đọc số liệu.

### 6.5. Phân biệt stub_status với status API của Nginx Plus

stub_status là module trạng thái cơ bản của Nginx open source. Nginx Plus có các module/status API riêng với nhiều dữ liệu hơn, chẳng hạn thông tin upstream và server zone. Hai cơ chế có directive, khả năng và điều kiện triển khai khác nhau.

Không lấy ví dụ cấu hình status API của Nginx Plus rồi áp dụng vào Nginx open source mà chưa kiểm tra edition/module. Dù dùng cơ chế nào, endpoint status phải được giới hạn nguồn truy cập và không đặt công khai.

### 6.6. Không biến health check thành status dump

Health check công khai, nếu thật sự cần, nên chỉ trả kết quả tối thiểu như 200/503. Không trả số kết nối, danh sách upstream, hostname nội bộ, phiên bản hoặc chi tiết dependency cho mọi client Internet.

Tách endpoint readiness/liveness khỏi trang trạng thái vận hành. Health check của load balancer chỉ cần thông tin để quyết định instance có nhận traffic hay không; dashboard vận hành có thể có nhiều dữ liệu hơn và cần quyền truy cập chặt hơn.

## 7. Bảo vệ access log và error log

### 7.1. Phân biệt hai loại log

- **Access log:** ghi nhận request và response theo log format đã cấu hình.
- **Error log:** ghi cảnh báo và lỗi trong quá trình Nginx xử lý request, kết nối, cấu hình hoặc upstream.

Các directive thường dùng:

| Directive | Vai trò | Context |
| --- | --- | --- |
| log_format | Định nghĩa trường và cấu trúc access log | http |
| access_log | Chọn file/collector và format access log | http, server, location, limit_except |
| error_log | Chọn file/collector và mức độ error log | main, http, server, location và các context được hỗ trợ |

Access log giúp điều tra ai truy cập endpoint nào và kết quả ra sao. Error log giúp chẩn đoán lỗi cấu hình, permission, upstream hoặc kết nối. Cả hai đều có thể chứa dữ liệu nhạy cảm và cần được bảo vệ.

### 7.2. Tạo log format riêng cho endpoint quản trị

Format mặc định combined có các trường như $request, $remote_user, $http_referer và $http_user_agent. Biến $request chứa request line, thường bao gồm query string. Nếu query string có token hoặc dữ liệu cá nhân, log mặc định có thể lưu lại chúng.

Có thể tạo format riêng, chỉ ghi metadata cần thiết:

```nginx
http {
    log_format admin_audit escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"user":"$remote_user",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes_sent":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_time":"$upstream_response_time"}';
}
```

Format trên ghi URI path qua $uri, không ghi query string như $request_uri hoặc $args. escape=json giúp escape ký tự đặc biệt trong giá trị log để dữ liệu có thể được phân tích theo JSON.

escape=json có từ Nginx 1.11.8. Nếu phiên bản cũ không hỗ trợ, bỏ tham số này và dùng cơ chế escaping mặc định; không dùng escape=none cho dữ liệu client không tin cậy.

$username ở đây được lấy từ $remote_user sau Basic Authentication. Chỉ giữ trường user nếu cần cho audit và chính sách dữ liệu cho phép; nếu không, bỏ trường này hoặc dùng định danh đã được ứng dụng chuẩn hóa.

### 7.3. Những dữ liệu không nên ghi trực tiếp

Không thêm các trường sau vào access log quản trị nếu không có nhu cầu được đánh giá rõ:

- $http_authorization: có thể chứa Basic credentials hoặc bearer token.
- $http_cookie: có thể chứa session cookie.
- $request hoặc $request_uri: có thể chứa query string nhạy cảm.
- $args: chứa toàn bộ query parameters.
- Request body: có thể chứa password, token, dữ liệu cá nhân hoặc nội dung biểu mẫu.
- $http_referer: có thể mang URL và query string của trang trước.
- Secret, API key, database URL hoặc private key được ứng dụng gửi trong header.

Nếu đường dẫn path cũng chứa dữ liệu cá nhân, cân nhắc không ghi URI đầy đủ; thay bằng route label hoặc dữ liệu đã chuẩn hóa ở tầng ứng dụng.

### 7.4. Log Nginx không thay thế audit log của ứng dụng

Nginx có thể ghi nhận client IP, username Basic, method, URI, status, thời gian xử lý và upstream. Nhưng Nginx không biết chắc một thao tác nghiệp vụ đã thay đổi đối tượng nào, giá trị trước/sau là gì hoặc vì sao ứng dụng chấp nhận hành động.

Các thao tác như thêm/xóa user, đổi role, thay cấu hình, export dữ liệu hoặc dùng quyền break-glass cần audit event ở ứng dụng. Log ứng dụng nên ghi actor, action, object, result, reason và correlation ID theo chính sách; không ghi password, token hoặc session ID thô.

### 7.5. Không tắt log cho endpoint nhạy cảm

Không dùng access_log off chỉ để tránh lưu request admin. Việc tắt log làm mất dấu vết điều tra và phát hiện truy cập bất thường.

Thay vào đó, chọn format an toàn, chỉ ghi trường cần thiết, giới hạn người đọc và đặt retention hợp lý. Nếu cần loại bỏ health check khỏi access log vì khối lượng lớn, dùng điều kiện logging rõ ràng và giữ audit log cho admin/status endpoints.

## 8. Bảo vệ log files trên filesystem và log collector

### 8.1. Tách thư mục log quản trị

Ví dụ:

```text
/var/log/nginx/
├── access.log
├── error.log
├── admin/
│   ├── access.log
│   └── error.log
└── status/
    └── access.log
```

Tách log giúp áp dụng owner/group, quyền đọc, retention và cảnh báo riêng cho endpoint nhạy cảm. Đường dẫn là ví dụ; chọn vị trí theo quy ước hệ điều hành và hệ thống quản lý log.

### 8.2. Quyền filesystem tối thiểu

Ví dụ trên Linux, thư mục log do root quản lý và nhóm vận hành chỉ được đọc:

```bash
sudo install -d -o root -g adm -m 0750 /var/log/nginx/admin
sudo touch /var/log/nginx/admin/access.log
sudo touch /var/log/nginx/admin/error.log
sudo chown root:adm /var/log/nginx/admin/access.log
sudo chown root:adm /var/log/nginx/admin/error.log
sudo chmod 0640 /var/log/nginx/admin/access.log
sudo chmod 0640 /var/log/nginx/admin/error.log
```

Mẫu này giả định master process có quyền mở/ghi file log và nhóm adm được phép đọc. Nếu Nginx chạy không có master root hoặc dùng service account riêng, điều chỉnh owner/group theo process thực tế. Không cấp 777 hoặc quyền ghi cho mọi người.

Người vận hành chỉ cần đọc log không nên có quyền sửa/xóa log. Tài khoản triển khai không nên tự động có quyền đọc mọi log nếu không cần thiết.

### 8.3. Bảo vệ log ở trạng thái lưu trữ

Log có thể được đọc bởi người có quyền trên máy, backup hoặc hệ thống collector. Hãy:

- Giới hạn quyền đọc và rà soát thành viên nhóm có quyền.
- Bảo vệ backup và bản export như log gốc.
- Dùng mã hóa khi lưu trữ hoặc truyền qua mạng không tin cậy theo chính sách.
- Ghi nhận và giám sát việc truy cập log.
- Dùng centralized logging hoặc storage có kiểm soát để hạn chế việc sửa/xóa dấu vết tại máy nguồn.
- Cảnh báo khi log ngừng ghi hoặc filesystem gần đầy.

### 8.4. Rotation và reopen log files

Log cần được rotate để tránh tăng vô hạn và làm đầy filesystem. Sau khi logrotate đổi tên hoặc tạo file mới, Nginx phải mở lại file log. Có thể gửi tín hiệu reopen qua:

```bash
sudo nginx -s reopen
```

Hoặc gửi USR1 tới master process theo quy trình của hệ thống. Không chỉ truncate file đang mở rồi cho rằng Nginx sẽ tự mở lại đúng file; worker có thể tiếp tục ghi vào file descriptor cũ.

Ví dụ logrotate đơn giản:

```text
/var/log/nginx/admin/*.log {
    daily
    rotate 30
    missingok
    notifempty
    compress
    delaycompress
    sharedscripts
    postrotate
        /usr/sbin/nginx -s reopen
    endscript
}
```

Đường dẫn binary, pid file và số ngày giữ log cần khớp với máy triển khai. Giá trị rotate 30 chỉ là ví dụ; retention thực tế phải theo yêu cầu pháp lý, hợp đồng và chính sách nội bộ.

### 8.5. Centralized logging

Có thể chuyển log tới hệ thống tập trung qua agent hoặc syslog. Khi log đi qua mạng, dùng kênh truyền có xác thực và mã hóa theo thiết kế collector. Không gửi log chứa token hoặc dữ liệu cá nhân tới dịch vụ bên ngoài nếu chưa có cơ sở pháp lý và chính sách dữ liệu phù hợp.

Giữ timestamp, hostname/service identity và correlation ID đủ để ghép log giữa Nginx và backend. Nếu log được chuyển đổi sang JSON, kiểm tra escaping và khả năng chống log injection từ dữ liệu client.

### 8.6. Giới hạn dung lượng và thời gian lưu

Log quá nhiều có thể làm đầy disk và khiến Nginx hoặc ứng dụng không còn chỗ ghi. Cần theo dõi:

```bash
df -h /var/log/nginx
du -sh /var/log/nginx
find /var/log/nginx -type f -name '*.log' -printf '%s %p\n'
```

Lệnh find có thể tốn I/O khi có rất nhiều file; chỉ chạy kiểm kê toàn cây theo tần suất phù hợp. Dùng metrics filesystem và alert thay vì chỉ kiểm tra thủ công khi đã có sự cố.

## 9. Địa chỉ client và audit log khi có reverse proxy phía trước

### 9.1. Xác định nguồn IP có độ tin cậy

Nếu có CDN, load balancer hoặc ingress ở trước Nginx, access log có thể ghi địa chỉ proxy thay vì client. Chỉ cấu hình real IP module với các proxy được tin cậy. Không chấp nhận header forwarded từ bất kỳ nguồn nào.

Ví dụ:

```nginx
http {
    set_real_ip_from 10.20.0.5;
    set_real_ip_from 10.20.0.6;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
```

Sau khi thiết lập, $remote_addr có thể phản ánh địa chỉ client được xác định qua chuỗi proxy tin cậy. Hãy kiểm tra bằng request từ mạng hợp lệ và request có header X-Forwarded-For giả từ mạng không tin cậy.

### 9.2. Không tin header identity do client gửi

Nếu backend nhận header như X-Authenticated-User hoặc X-Admin-Role, Nginx phải ghi đè giá trị do client gửi. Backend chỉ tin header này khi đường gọi tới backend được giới hạn cho Nginx và header được tạo từ nguồn xác thực đáng tin.

Không dùng header tùy ý từ client làm bằng chứng quyền admin. Nếu cần identity propagation giữa các dịch vụ, thiết kế token/service identity có chữ ký hoặc cơ chế xác thực nội bộ phù hợp.

### 9.3. Correlation ID

Một request admin có thể đi qua CDN, Nginx, API gateway và backend. Correlation ID giúp ghép sự kiện trong các log. Nếu client có thể tự gửi request ID, hãy chuẩn hóa/kiểm tra độ dài và ký tự hoặc tạo ID mới ở gateway tin cậy. Không cho phép dữ liệu client tạo log line mới bằng ký tự CR/LF hoặc delimiter không được escape.

## 10. Cấu hình tham khảo kết hợp admin, status và log

Ví dụ này minh họa ba bề mặt riêng. Các IP, hostname, certificate và upstream là giá trị mẫu cần thay bằng môi trường thực tế.

```nginx
http {
    log_format admin_audit escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"user":"$remote_user",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_time":"$upstream_response_time"}';

    upstream admin_backend {
        server 127.0.0.1:9000;
    }

    # Admin host chỉ bind vào interface private.
    server {
        listen 10.20.0.10:8443 ssl;
        server_name admin.example.internal;

        ssl_certificate     /etc/nginx/tls/admin/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/admin/privkey.pem;

        access_log /var/log/nginx/admin/access.log admin_audit;
        error_log  /var/log/nginx/admin/error.log warn;

        location ^~ /admin/ {
            satisfy all;

            allow 10.20.0.0/24;
            deny all;

            auth_basic "Admin portal";
            auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

            proxy_pass http://admin_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header Authorization "";
        }
    }

    # Status chỉ dành cho agent chạy cùng máy.
    server {
        listen 127.0.0.1:8081;
        server_name localhost;

        access_log /var/log/nginx/status/access.log admin_audit;

        location = /basic_status {
            stub_status;
            allow 127.0.0.1;
            deny all;
        }
    }

    # Nếu collector ở máy khác, dùng listener private + TLS + auth.
    server {
        listen 10.20.0.10:8444 ssl;
        server_name metrics.example.internal;

        ssl_certificate     /etc/nginx/tls/metrics/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/metrics/privkey.pem;

        access_log /var/log/nginx/status/access.log admin_audit;

        location = /basic_status {
            stub_status;

            satisfy all;
            allow 10.20.0.0/24;
            deny all;

            auth_basic "Nginx metrics";
            auth_basic_user_file /etc/nginx/auth/metrics.htpasswd;
        }
    }
}
```

Trước khi áp dụng:

- Tạo các thư mục log và password file với owner/group/mode phù hợp.
- Bảo đảm các địa chỉ 10.20.0.10 thực sự được gán trên máy Nginx.
- Firewall chỉ cho subnet quản trị và monitoring kết nối tới các cổng private.
- Đảm bảo upstream admin chỉ truy cập được từ Nginx.
- Kiểm tra Nginx có module stub_status.
- Chọn certificate hợp lệ và xác minh TLS.
- Nếu có load balancer phía trước, chỉ trust đúng proxy CIDR trong real IP configuration.
- Kiểm tra location khác không tạo đường vòng tới cùng admin backend.
- Chạy nginx -t trước reload và thử cả request được phép lẫn bị từ chối.

Không sao chép nguyên cấu hình mẫu nếu listener, user/group, certificate, module hoặc network của máy khác với ví dụ.

## 11. Kiểm tra và chẩn đoán

### 11.1. Kiểm tra cấu hình và listener

```bash
sudo nginx -t
sudo nginx -T
ss -lnt
```

Xác nhận:

- Listener admin chỉ bind vào IP/interface quản trị.
- Status local chỉ bind vào loopback nếu agent chạy cùng máy.
- Không có listener public khác phục vụ admin/status.
- Các location exact/prefix và rule allow/deny được chọn như dự kiến.
- Password file và log directory có quyền phù hợp.

nginx -T có thể in thông tin nội bộ; không gửi output đầy đủ vào ticket công khai hoặc chat không được kiểm soát.

### 11.2. Kiểm tra truy cập quản trị

| Thử nghiệm | Kết quả mong đợi |
| --- | --- |
| Client ngoài allowlist, không có credentials | Bị từ chối |
| Client trong allowlist, không có credentials | 401 challenge |
| Client trong allowlist, password sai | 401 |
| Client trong allowlist, password đúng | Request được chuyển tới backend |
| Client ngoài allowlist, password đúng | Bị từ chối do IP policy |
| Backend bị gọi trực tiếp từ mạng public | Không thể kết nối |

Với satisfy all, client cần thỏa mãn cả IP policy và authentication. Nếu kết quả khác, kiểm tra real IP configuration, thứ tự allow/deny, satisfy và location được chọn.

### 11.3. Kiểm tra status endpoint

```bash
curl -i http://127.0.0.1:8081/basic_status
```

Kỳ vọng trang trạng thái cơ bản. Thử từ máy khác: kết nối tới listener loopback phải thất bại vì cổng không bind vào interface mạng.

Nếu Nginx báo unknown directive stub_status, kiểm tra build options:

```bash
nginx -V 2>&1
```

Tìm tùy chọn --with-http_stub_status_module. Nếu không có, cài/build Nginx với module phù hợp hoặc bỏ endpoint status khỏi cấu hình.

### 11.4. Kiểm tra log format và dữ liệu nhạy cảm

Gửi request thử có query giả lập chứa một chuỗi đánh dấu, sau đó kiểm tra access log. Nếu format dùng $uri, query string không được ghi trong trường URI. Không dùng password/token thật làm dữ liệu thử.

Tìm các trường không được phép:

```bash
grep -R -E 'Authorization|Bearer |session|token=' /var/log/nginx/admin
```

Đây là bước kiểm tra mẫu, không phải bộ phát hiện đầy đủ. Có thể cần kiểm tra log collector, APM, application log và bản sao lưu vì dữ liệu nhạy cảm có thể bị ghi ở tầng khác.

### 11.5. Phân biệt lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Admin luôn trả 403 | IP không thuộc allowlist, real IP sai hoặc deny rule khớp trước | Kiểm tra $remote_addr, proxy chain và thứ tự rule |
| Admin trả 401 dù password đúng | Sai user file, hash hoặc worker không đọc được file | Kiểm tra auth file, permission và error log |
| IP ngoài mạng quản trị vẫn vào được | Listener public, satisfy any hoặc rule access chưa áp dụng | Kiểm tra listen, firewall, satisfy và location |
| Status page lộ ra Internet | Listener bind 0.0.0.0/public hoặc thiếu allow/deny | Bind loopback/private, kiểm tra firewall |
| stub_status báo unknown directive | Module không được build | Kiểm tra nginx -V và package |
| Status trả 404 | Sai exact location, server_name hoặc listener | Kiểm tra Host header, port và location |
| Access log không ghi request | access_log off, sai path hoặc quyền ghi | Kiểm tra cấu hình kế thừa, file owner và error log |
| Log tăng quá nhanh | Bot scan, request lặp hoặc log format quá lớn | Phân tích status/path, rate limit và rotation |
| Query token xuất hiện trong log | Dùng $request hoặc $request_uri trong format | Chuyển sang format không ghi args và xử lý log cũ theo quy trình |
| Log không chuyển sang file mới sau rotation | Nginx chưa reopen log file | Gửi nginx -s reopen và kiểm tra postrotate |
| IP client luôn là load balancer | Chưa cấu hình real IP hoặc proxy không nằm trong trust list | Kiểm tra set_real_ip_from và real_ip_header |
| Backend nhận Basic Authorization | Proxy đang chuyển header Authorization | Xóa header ở proxy_set_header nếu backend không cần |

## 12. Lab: bảo vệ admin endpoint và status page trên loopback

Lab chạy một Nginx instance độc lập trên Linux. Endpoint /admin/ yêu cầu IP local và Basic Authentication; /basic_status chỉ bind vào loopback. Access log ghi method, URI path và status nhưng không ghi query string hay header Authorization.

Lab chỉ dùng HTTP trên loopback. Môi trường có thể truy cập qua mạng thật phải dùng HTTPS và firewall/private network.

### 12.1. Tạo cấu trúc lab

```bash
mkdir -p /tmp/nginx-admin-guard-lab/www/admin
mkdir -p /tmp/nginx-admin-guard-lab/auth
mkdir -p /tmp/nginx-admin-guard-lab/logs

printf 'Admin endpoint is protected.\n' \
  > /tmp/nginx-admin-guard-lab/www/admin/index.html
```

Ví dụ giả định worker user/group là www-data. Thay group theo hệ thống thực tế.

```bash
sudo chown -R root:www-data /tmp/nginx-admin-guard-lab/www
sudo find /tmp/nginx-admin-guard-lab/www -type d -exec chmod 0750 {} \;
sudo find /tmp/nginx-admin-guard-lab/www -type f -exec chmod 0640 {} \;

sudo chown root:www-data /tmp/nginx-admin-guard-lab/auth
sudo chmod 0750 /tmp/nginx-admin-guard-lab/auth

sudo chown root:adm /tmp/nginx-admin-guard-lab/logs
sudo chmod 0750 /tmp/nginx-admin-guard-lab/logs
```

Nginx master cần mở được log files; worker cần đọc web content và password file. Nếu chạy Nginx dưới user không phải root, điều chỉnh quyền log theo service account.

### 12.2. Tạo password file

Tạo user lab bằng SHA-512 crypt nếu htpasswd và crypt() của hệ thống hỗ trợ:

```bash
sudo htpasswd -5 -c /tmp/nginx-admin-guard-lab/auth/users.htpasswd alice
sudo chown root:www-data /tmp/nginx-admin-guard-lab/auth/users.htpasswd
sudo chmod 0640 /tmp/nginx-admin-guard-lab/auth/users.htpasswd
```

Nhập password tương tác. Không đưa password trực tiếp vào command line. Nếu hệ thống không hỗ trợ tùy chọn -5, dùng định dạng hash được Nginx hỗ trợ và xác minh trên chính môi trường lab.

### 12.3. Cấu hình Nginx lab

Tạo file /tmp/nginx-admin-guard-lab/nginx.conf:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-admin-guard-lab/nginx.pid;
error_log /tmp/nginx-admin-guard-lab/logs/error.log warn;

events {
    worker_connections 128;
}

http {
    log_format admin_audit escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"user":"$remote_user",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time}';

    server {
        listen 127.0.0.1:18088;
        server_name localhost;

        location ^~ /admin/ {
            satisfy all;

            allow 127.0.0.1;
            deny all;

            auth_basic "Admin lab";
            auth_basic_user_file /tmp/nginx-admin-guard-lab/auth/users.htpasswd;

            alias /tmp/nginx-admin-guard-lab/www/admin/;
            index index.html;

            access_log /tmp/nginx-admin-guard-lab/logs/admin-access.log admin_audit;
        }
    }

    server {
        listen 127.0.0.1:18089;
        server_name localhost;

        location = /basic_status {
            stub_status;

            allow 127.0.0.1;
            deny all;

            access_log /tmp/nginx-admin-guard-lab/logs/status-access.log admin_audit;
        }
    }
}
```

Đây là cấu hình cấp main độc lập. Nếu Nginx build không có stub_status, bỏ server thứ hai hoặc cài build có module. Nếu worker user khác www-data, thay directive user và quyền thư mục tương ứng. Không dán nguyên khối events/http vào cấu hình production đang chạy.

### 12.4. Kiểm tra và khởi động

```bash
sudo nginx -t -c /tmp/nginx-admin-guard-lab/nginx.conf
sudo nginx -c /tmp/nginx-admin-guard-lab/nginx.conf
```

Kỳ vọng Nginx xác nhận syntax is ok và test is successful.

### 12.5. Truy cập admin khi chưa xác thực

```bash
curl -i http://127.0.0.1:18088/admin/
```

Kỳ vọng HTTP 401 và header WWW-Authenticate. Nội dung file không được trả về.

### 12.6. Truy cập admin với password đúng

```bash
curl -i -u alice http://127.0.0.1:18088/admin/
```

Curl yêu cầu nhập password tương tác. Kỳ vọng HTTP 200 và body Admin endpoint is protected.

### 12.7. Thử password sai

```bash
curl -i -u alice http://127.0.0.1:18088/admin/
```

Nhập password sai. Kỳ vọng 401 và nội dung admin không được trả về.

### 12.8. Truy cập status page

```bash
curl -i http://127.0.0.1:18089/basic_status
```

Kỳ vọng thông tin Active connections, accepts, handled, requests, Reading, Writing và Waiting. Cổng 18089 chỉ bind vào loopback.

### 12.9. Kiểm tra access log

```bash
tail -n 30 /tmp/nginx-admin-guard-lab/logs/admin-access.log
tail -n 30 /tmp/nginx-admin-guard-lab/logs/status-access.log
tail -n 30 /tmp/nginx-admin-guard-lab/logs/error.log
```

Kiểm tra log có method, path, status và thời gian xử lý. Query string và Authorization header không được ghi bởi format mẫu.

### 12.10. Kiểm tra listener và dừng lab

```bash
ss -lnt '( sport = :18088 or sport = :18089 )'
sudo nginx -s quit -c /tmp/nginx-admin-guard-lab/nginx.conf
```

Kết quả ss phải cho thấy hai listener chỉ bind 127.0.0.1. Dừng Nginx sau khi hoàn tất kiểm tra. Chỉ xóa thư mục lab sau khi chắc chắn đó là dữ liệu thử nghiệm và không còn process sử dụng.

## 13. Bài tập thực hành

### Bài tập A — Chọn listener cho status page

Agent monitoring chạy cùng máy Nginx. Bạn nên bind status endpoint vào địa chỉ nào?

**Đáp án:** Loopback, ví dụ 127.0.0.1:8081. Máy khác không thể kết nối qua interface mạng; vẫn có thể bổ sung allow/deny và access log.

### Bài tập B — Kết hợp IP và password

Admin endpoint chỉ dành cho subnet 10.20.0.0/24 và user có password hợp lệ.

**Đáp án gợi ý:**

```nginx
satisfy all;
allow 10.20.0.0/24;
deny all;
auth_basic "Admin";
auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
```

Cả IP policy và Basic Authentication phải cho phép request.

### Bài tập C — Vì sao allowlist nhận sai IP?

Nginx nằm sau load balancer. Access log ghi địa chỉ load balancer cho mọi request.

**Đáp án:** Nginx đang thấy peer trực tiếp là load balancer. Chỉ cấu hình real IP từ các proxy tin cậy bằng set_real_ip_from và real_ip_header; không tin X-Forwarded-For từ nguồn tùy ý.

### Bài tập D — Vì sao query token xuất hiện trong log?

Format dùng $request_uri.

**Đáp án:** $request_uri bao gồm query string. Chuyển sang format dùng $uri nếu chỉ cần path, hoặc tạo route label đã chuẩn hóa; không log token hoặc session secret.

### Bài tập E — stub_status báo unknown directive

**Câu hỏi:** cần kiểm tra gì?

**Đáp án:** Kiểm tra nginx -V xem build có --with-http_stub_status_module. Module này không được build mặc định trong mọi bản Nginx.

### Bài tập F — Logrotate đã đổi tên file nhưng Nginx ghi vào file cũ

**Đáp án:** Nginx vẫn giữ file descriptor cũ. Gửi nginx -s reopen hoặc USR1 tới master process theo cấu hình pid/service để mở file mới.

### Bài tập G — Nginx log có đủ audit thay đổi quyền admin không?

Một admin gửi POST /admin/users/42/role, Nginx log status 200.

**Đáp án:** Chưa đủ. Nginx chỉ cho biết request và response. Ứng dụng cần ghi actor, đối tượng, hành động, kết quả và lý do thay đổi theo audit policy, đồng thời không ghi password/token/session ID thô.

## 14. Checklist triển khai

- [ ] Đã kiểm kê toàn bộ admin host, API, deploy route, status page và đường dẫn log.
- [ ] Listener quản trị chỉ bind vào interface private hoặc được firewall giới hạn.
- [ ] TLS bảo vệ credentials và nội dung trên mọi hop mạng phù hợp.
- [ ] Upstream admin không thể bị truy cập trực tiếp từ mạng public.
- [ ] allow/deny dùng đúng CIDR, đúng thứ tự và có deny all khi cần.
- [ ] Địa chỉ client sau load balancer chỉ được tin từ proxy CIDR đã xác định.
- [ ] satisfy all được dùng khi cần đồng thời IP allowlist và authentication.
- [ ] satisfy any chỉ được dùng khi có chính sách cho phép rõ ràng.
- [ ] Basic Authentication không thay thế role/permission và CSRF protection của ứng dụng.
- [ ] Password file nằm ngoài web root, có quyền đọc tối thiểu.
- [ ] Status page dùng stub_status hoặc status API phù hợp edition/module.
- [ ] stub_status chỉ bind loopback/private interface và được giới hạn nguồn truy cập.
- [ ] Health check công khai chỉ trả thông tin tối thiểu.
- [ ] Access log dùng format riêng cho endpoint nhạy cảm.
- [ ] Log format không ghi Authorization, cookie, token, password, request body hoặc query string nhạy cảm.
- [ ] URI path cũng được đánh giá nếu có thể chứa dữ liệu cá nhân.
- [ ] Error log không để debug level kéo dài trong production.
- [ ] Log directory và files có owner/group/mode phù hợp.
- [ ] Log backup và collector có kiểm soát quyền đọc, tính toàn vẹn và truyền tải.
- [ ] Logrotate có reopen file; dung lượng và retention được giám sát.
- [ ] Ứng dụng ghi audit event cho thay đổi đặc quyền và thao tác quản trị.
- [ ] Đã kiểm thử client trong/ngoài allowlist, password đúng/sai, status endpoint và log output.
- [ ] Đã chạy nginx -t, kiểm tra listener bằng ss và rà soát cấu hình nạp bằng nginx -T.

## 15. Tài liệu tham khảo

- [NGINX ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html) — allow, deny, thứ tự rule và kế thừa.
- [NGINX ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — stub_status, build option và các trường trạng thái.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — log_format, access_log, buffering, syslog và biến log.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html) — error_log và các context hỗ trợ.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu cần loại bỏ/che, bảo vệ log, integrity, retention và monitoring.

---

### Ghi nhớ

Endpoint quản trị cần có ranh giới mạng riêng, xác thực và TLS; backend không được mở đường truy cập vòng qua Nginx. Khi yêu cầu đồng thời IP và password, dùng allow/deny cùng satisfy all. Status page nên bind loopback nếu agent chạy cùng máy; nếu monitoring từ xa, dùng listener private, TLS và xác thực.

Log cũng là dữ liệu nhạy cảm. Dùng log format có chủ đích, không ghi Authorization, cookie, token, password, request body hoặc query string có bí mật. Bảo vệ log files bằng quyền filesystem, rotation, retention và collector có kiểm soát. Access log của Nginx hỗ trợ điều tra request; các thay đổi nghiệp vụ và quyền admin vẫn cần audit event ở ứng dụng.
