# Ủy quyền xác thực qua auth_request và dịch vụ xác thực bên ngoài

## 1. Vì sao cần ủy quyền xác thực ở reverse proxy?

Trong module **NETWORK_PROXY_NGINX**, Nginx đứng trước các backend để tiếp nhận HTTP request, định tuyến theo virtual host/location và chuyển tiếp tới ứng dụng. Với một số hệ thống, trước khi chuyển request vào backend, Nginx cần hỏi một dịch vụ xác thực bên ngoài xem người gọi có được phép truy cập tài nguyên hay không.

Nginx cung cấp module **ngx_http_auth_request_module** với chỉ thị **auth_request**. Khi một request đi vào location được bảo vệ, Nginx tạo một subrequest tới URI xác thực. Dịch vụ xác thực có thể kiểm tra bearer token, session cookie, danh tính, role, tenant và policy rồi trả mã trạng thái:

- **2xx**: cho phép request gốc tiếp tục.
- **401 Unauthorized**: từ chối vì chưa xác thực hoặc credential không hợp lệ.
- **403 Forbidden**: danh tính đã được xác định nhưng không có quyền.
- **Mã khác**: Nginx coi kết quả xác thực là lỗi; request gốc không được chuyển tiếp như một request đã được cấp quyền.

```text
                    Client
                       |
                       | HTTP request
                       v
                    NGINX
                       |
                       | auth_request /_auth
                       v
              External auth service
                 |             |
             2xx allow      401 / 403 deny
                 |             |
                 v             v
           Application       Client error
                 |
                 v
              Response
```

Cơ chế này giúp tập trung quyết định truy cập ở một dịch vụ dùng chung. Nhiều virtual host hoặc location có thể hỏi cùng auth service, nhờ vậy ứng dụng không phải tự triển khai lại toàn bộ bước xác thực ở từng route.

auth_request chỉ là điểm tích hợp để Nginx hỏi một quyết định. Nginx không tự xác minh JWT, không tự kiểm tra mật khẩu và không tự hiểu role hay quyền nghiệp vụ. Những việc đó thuộc trách nhiệm của auth service hoặc ứng dụng.

Bài học giải thích cách cấu hình auth_request, chuyển credential và ngữ cảnh request tới auth service, lấy identity từ response, bảo vệ trust boundary, xử lý lỗi và kiểm thử bằng curl.

Sau bài học, người học có thể:

1. Giải thích luồng subrequest của auth_request.
2. Phân biệt 2xx, 401, 403 và lỗi dịch vụ xác thực.
3. Cấu hình internal location chuyển subrequest tới auth service.
4. Truyền Authorization, Cookie, URI, method và địa chỉ client theo cách có kiểm soát.
5. Dùng auth_request_set lấy identity headers từ kết quả xác thực.
6. Gửi danh tính đã xác minh tới backend bằng các header do Nginx ghi đè.
7. Phân biệt authentication, authorization ở gateway và kiểm tra quyền đối tượng trong ứng dụng.
8. Thiết kế fail-closed, timeout, logging và kiểm thử lỗi auth service.
9. Dùng curl kiểm tra truy cập thành công, 401, 403 và lỗi dịch vụ xác thực.

## 2. Module auth_request và điều kiện sử dụng

### 2.1. Kiểm tra module đã được build

auth_request thuộc **ngx_http_auth_request_module**. Module này không được build mặc định trong mọi bản Nginx; cần có tùy chọn build **--with-http_auth_request_module**.

Kiểm tra:

```bash
nginx -V 2>&1
```

Trong phần configure arguments, tìm:

```text
--with-http_auth_request_module
```

Nếu module không có trong binary, Nginx có thể báo lỗi unknown directive "auth_request" khi kiểm tra cấu hình. Hãy dùng package/build có module tương ứng hoặc build lại Nginx với tùy chọn phù hợp. Không thể bật một module còn thiếu chỉ bằng cách thêm directive vào file cấu hình.

### 2.2. Cú pháp auth_request

```nginx
auth_request uri | off;
```

- **uri** là URI nội bộ mà Nginx gọi bằng subrequest để lấy quyết định.
- **off** tắt kế thừa chỉ thị auth_request từ context cha.

Chỉ thị được dùng trong HTTP context như http, server hoặc location. Cách phổ biến là đặt ở location cần bảo vệ để chỉ những route đó mới gọi auth service.

Ví dụ:

```nginx
location /private/ {
    auth_request /_auth;
    proxy_pass http://app_backend;
}
```

Request tới /private/ sẽ phải qua subrequest /_auth trước khi Nginx chuyển tiếp request gốc tới app_backend.

### 2.3. Kết quả của subrequest

| Status từ auth service | Kết quả của request gốc |
| --- | --- |
| 200, 204 hoặc mã 2xx khác | Cho phép tiếp tục xử lý |
| 401 | Từ chối với 401 Unauthorized |
| 403 | Từ chối với 403 Forbidden |
| 3xx, 404, 429, 5xx hoặc status khác | Kết quả xác thực bị coi là lỗi |

Với 401, Nginx chuyển tiếp header WWW-Authenticate từ auth subrequest để client biết cơ chế xác thực cần dùng. Auth service nên trả header challenge phù hợp, ví dụ Bearer hoặc Basic theo thiết kế.

Các mã khác 2xx/401/403 không được hiểu là cho phép. Nginx xử lý chúng như lỗi của auth subrequest; trong nhiều trường hợp client nhận 500. Điều này tạo hành vi **fail-closed**: khi không xác định được quyền, request không được cấp quyền mặc định.

### 2.4. 401 và 403 khác nhau

- **401 Unauthorized**: request chưa cung cấp credential, credential hết hạn hoặc không hợp lệ. Client có thể cần đăng nhập hoặc gửi token mới.
- **403 Forbidden**: auth service đã nhận diện caller nhưng policy không cho phép caller truy cập tài nguyên này.

Ví dụ:

- Không gửi token tới /private/report: 401.
- Gửi token hợp lệ của role reader tới /private/admin: 403.
- Gửi token hợp lệ có role admin tới /private/admin: 2xx từ auth service và request được chuyển tiếp.

Không trả 401 cho mọi trường hợp bị từ chối. Phân biệt đúng giúp client xử lý login/refresh và giúp vận hành phân tích policy.

## 3. Luồng xử lý subrequest

### 3.1. Request gốc và auth subrequest

Giả sử client gửi:

```http
GET /private/reports/annual?year=2026 HTTP/1.1
Host: app.example.test
Authorization: Bearer example-token
```

Nginx chọn location /private/, sau đó tạo subrequest tới URI xác thực. Subrequest được xử lý nội bộ trong Nginx và không phải một request mới do client gửi trực tiếp.

Auth service cần biết những thông tin nào để quyết định:

- Credential từ Authorization hoặc session cookie.
- URI gốc cần truy cập.
- Method gốc.
- Host/tenant nếu chúng có ý nghĩa với policy.
- Địa chỉ client đã được Nginx xác định qua trust boundary.
- Các metadata khác đã được gateway chuẩn hóa.

Nginx không tự chuyển toàn bộ body của request gốc vào auth subrequest. Với cấu hình proxy auth phổ biến, tắt truyền body và đặt Content-Length rỗng. Nếu policy cần đọc body, hãy để ứng dụng kiểm tra phần đó hoặc thiết kế một giao thức xác thực riêng có giới hạn rõ ràng.

### 3.2. Dịch vụ xác thực trả kết quả

Ví dụ auth service trả:

```http
HTTP/1.1 204 No Content
X-Auth-User: alice
X-Auth-Roles: reader
Cache-Control: no-store
```

Mã 204 là 2xx nên Nginx cho request gốc tiếp tục. Header X-Auth-User và X-Auth-Roles chứa metadata mà Nginx có thể đọc bằng auth_request_set.

Nếu credential thiếu hoặc không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="private-area"
Cache-Control: no-store
```

Nếu credential hợp lệ nhưng thiếu quyền:

```http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
```

Auth service nên trả response ngắn, không cần body lớn. auth_request sử dụng status code làm quyết định chính; body của auth subrequest không được dùng như response body của request gốc.

### 3.3. Request gốc tiếp tục tới application

Khi subrequest trả 2xx, Nginx tiếp tục xử lý request gốc và có thể chuyển identity đã xác minh tới backend:

```nginx
auth_request_set $auth_user $upstream_http_x_auth_user;
auth_request_set $auth_roles $upstream_http_x_auth_roles;

proxy_set_header X-Authenticated-User $auth_user;
proxy_set_header X-Authenticated-Roles $auth_roles;
```

Ứng dụng nhận danh tính từ gateway và có thể dùng nó để ghi audit, lọc dữ liệu hoặc kiểm tra quyền chi tiết. Backend chỉ được tin các header này khi nó chỉ nhận traffic từ Nginx tin cậy và Nginx luôn ghi đè giá trị client gửi lên.

### 3.4. Sơ đồ tuần tự

```text
Client          NGINX          Auth service       Application
  |               |                 |                  |
  | GET /private  |                 |                  |
  |-------------->|                 |                  |
  |               | subrequest      |                  |
  |               |---------------->|                  |
  |               |                 | validate token   |
  |               |<----------------| 204 + identity   |
  |               |                                    |
  |               | proxy original request             |
  |               |----------------------------------->|
  |               |<-----------------------------------|
  |<--------------| response                           |
```

Nếu auth service trả 401 hoặc 403, bước chuyển tiếp tới application không diễn ra.

## 4. Cấu hình internal location cho auth service

### 4.1. Khai báo upstream

Auth service nên được định danh qua upstream để có thể thay đổi endpoint hoặc thêm nhiều instance:

```nginx
upstream auth_backend {
    server 127.0.0.1:3204;
}

upstream app_backend {
    server 127.0.0.1:3205;
}
```

Các upstream này phải được khai báo trong HTTP context. Trong production, auth service thường nằm trong mạng nội bộ hoặc service network được kiểm soát.

### 4.2. Location bảo vệ

```nginx
location /private/ {
    auth_request /_auth;

    auth_request_set $auth_user $upstream_http_x_auth_user;
    auth_request_set $auth_roles $upstream_http_x_auth_roles;

    proxy_set_header X-Authenticated-User $auth_user;
    proxy_set_header X-Authenticated-Roles $auth_roles;
    proxy_set_header Authorization "";

    proxy_pass http://app_backend;
}
```

Các dòng có ý nghĩa:

- auth_request /_auth: hỏi auth service trước khi truy cập backend.
- auth_request_set: lấy identity header từ auth subrequest sau khi hoàn tất.
- proxy_set_header: ghi đè identity header gửi tới app.
- Authorization "": không chuyển credential gốc tới app nếu kiến trúc đã xác thực ở gateway và app không cần token đó.
- proxy_pass: chỉ chuyển request sau khi access check thành công.

Nếu backend cần token để gọi service khác theo mô hình delegation, hãy thiết kế token exchange hoặc forwarding rõ ràng. Không tự động chuyển credential gốc tới mọi backend.

### 4.3. Internal auth endpoint

```nginx
location = /_auth {
    internal;

    proxy_pass http://auth_backend/verify;

    proxy_pass_request_body off;
    proxy_set_header Content-Length "";

    proxy_set_header Host $host;
    proxy_set_header Authorization $http_authorization;
    proxy_set_header Cookie $http_cookie;

    proxy_set_header X-Original-URI $request_uri;
    proxy_set_header X-Original-Method $request_method;
    proxy_set_header X-Real-IP $remote_addr;
}
```

Các điểm cần hiểu:

- internal chỉ cho phép URI này được gọi qua internal redirect/subrequest. Client gọi trực tiếp /_auth sẽ nhận 404.
- proxy_pass http://auth_backend/verify gửi subrequest tới endpoint /verify của auth service.
- proxy_pass_request_body off ngăn body request gốc được chuyển tới auth service.
- Content-Length "" xóa header Content-Length khi body không được gửi.
- Authorization và Cookie được chuyển tới auth service để kiểm tra credential.
- X-Original-URI và X-Original-Method cung cấp ngữ cảnh request gốc.
- X-Real-IP truyền địa chỉ client mà Nginx đang quan sát.

Auth service phải kiểm tra credential và policy. Không coi các header identity do client tự gửi là dữ liệu đáng tin. Với địa chỉ client, chỉ dùng $remote_addr sau khi cấu hình trust proxy/real IP phù hợp với topology; không tin chuỗi X-Forwarded-For do client tùy ý cung cấp.

### 4.4. Đặt timeout cho auth service

Có thể đặt timeout riêng trong internal location:

```nginx
location = /_auth {
    internal;

    proxy_pass http://auth_backend/verify;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";

    proxy_connect_timeout 2s;
    proxy_send_timeout 3s;
    proxy_read_timeout 3s;
}
```

Các giá trị chỉ là ví dụ cho lab. Production cần chọn timeout dựa trên latency thực, tải auth service và yêu cầu thời gian phản hồi. Timeout quá ngắn có thể tạo lỗi xác thực giả; timeout quá dài làm request giữ connection và worker lâu khi auth service gặp sự cố.

### 4.5. Cấu hình hoàn chỉnh tối thiểu

```nginx
upstream auth_backend {
    server 127.0.0.1:3204;
}

upstream app_backend {
    server 127.0.0.1:3205;
}

server {
    listen 8080;
    server_name app.lab.test;

    location /private/ {
        auth_request /_auth;

        auth_request_set $auth_user $upstream_http_x_auth_user;
        auth_request_set $auth_roles $upstream_http_x_auth_roles;

        proxy_set_header Host $host;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Authenticated-Roles $auth_roles;
        proxy_set_header Authorization "";

        proxy_pass http://app_backend;
    }

    location = /_auth {
        internal;

        proxy_pass http://auth_backend/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
        proxy_set_header X-Real-IP $remote_addr;

        proxy_connect_timeout 2s;
        proxy_read_timeout 3s;
    }

    location / {
        return 404;
    }
}
```

Nếu file được include bên trong http hiện có, không lồng thêm một khối http mới. Cấu hình upstream và server phải nằm trong HTTP context.

## 5. Lấy identity từ auth response bằng auth_request_set

### 5.1. Cú pháp

```nginx
auth_request_set $variable value;
```

Chỉ thị tạo biến sau khi auth subrequest kết thúc. Có thể lấy các biến từ upstream response, ví dụ:

- $upstream_http_x_auth_user
- $upstream_http_x_auth_roles
- $upstream_status

Ví dụ:

```nginx
auth_request_set $auth_user $upstream_http_x_auth_user;
auth_request_set $auth_roles $upstream_http_x_auth_roles;
auth_request_set $auth_result $upstream_status;
```

auth_request_set cho phép giữ kết quả từ subrequest để sử dụng ở phần xử lý request gốc, chẳng hạn proxy headers hoặc access log.

### 5.2. Tên header thành biến

Tên header được chuyển thành chữ thường và dấu gạch ngang thành dấu gạch dưới:

| Header từ auth service | Nginx variable |
| --- | --- |
| X-Auth-User | $upstream_http_x_auth_user |
| X-Auth-Roles | $upstream_http_x_auth_roles |
| X-Auth-Tenant | $upstream_http_x_auth_tenant |
| X-Auth-Request-ID | $upstream_http_x_auth_request_id |

Chỉ lấy những header auth service chủ động trả về. Không dùng một header do client gửi làm nguồn identity.

### 5.3. Gửi identity tới backend

Ví dụ:

```nginx
auth_request_set $auth_user $upstream_http_x_auth_user;
auth_request_set $auth_tenant $upstream_http_x_auth_tenant;

proxy_set_header X-Authenticated-User $auth_user;
proxy_set_header X-Authenticated-Tenant $auth_tenant;
proxy_set_header X-Authenticated-Roles $upstream_http_x_auth_roles;
```

Có thể truyền role, tenant, subject ID hoặc request ID đã được auth service xác minh. Hạn chế số lượng và độ dài header; không gửi toàn bộ token claims hoặc thông tin cá nhân không cần thiết.

### 5.4. Không tin header do client giả mạo

Client có thể gửi:

```http
X-Authenticated-User: administrator
X-Authenticated-Roles: admin
```

Nginx phải ghi đè các header này sau khi auth service trả kết quả. Không dùng cấu hình chỉ thêm một header mới mà vẫn để nguyên header cùng tên từ client.

Trong location bảo vệ, đặt proxy_set_header rõ ràng cho mọi header identity mà backend sử dụng. Backend cũng cần được giới hạn network access để client không thể gọi trực tiếp và tự gửi header giả.

### 5.5. 401 challenge

Auth service có thể trả:

```http
WWW-Authenticate: Bearer realm="private-area"
```

Khi subrequest trả 401, Nginx chuyển tiếp header WWW-Authenticate cùng status 401 về client. Đây là cách chuẩn để client biết cần gửi bearer token hoặc thực hiện cơ chế đăng nhập phù hợp.

Nếu dùng cookie session thay vì bearer token, thiết kế luồng login/logout và CSRF riêng; auth_request không tự tạo form login hoặc tự quản lý session.

## 6. Authentication và authorization ở những tầng khác nhau

### 6.1. Authentication

Authentication trả lời: **caller là ai?**

Auth service có thể xác minh:

- Bearer token hoặc API key.
- Session cookie.
- Chữ ký và thời hạn JWT.
- Token introspection với identity provider.
- Session state trong database/cache.
- Client certificate nếu kiến trúc truyền danh tính qua mTLS.

Nginx chuyển credential tới auth service; chính auth service chịu trách nhiệm xác minh.

### 6.2. Authorization

Authorization trả lời: **caller có được làm hành động này trên tài nguyên này không?**

Auth service có thể dùng:

- Role-based access control (RBAC).
- Attribute-based access control (ABAC).
- Tenant membership.
- Scope trong access token.
- Method và URI gốc.
- Policy theo thời gian, mạng hoặc trạng thái tài khoản.

Ví dụ:

| Identity | Resource | Method | Quyết định |
| --- | --- | --- | --- |
| alice, reader | /private/reports | GET | Allow |
| alice, reader | /private/admin | GET | Deny |
| root, admin | /private/admin | GET | Allow |
| anonymous | /private/reports | GET | Deny |

### 6.3. Kiểm tra quyền đối tượng vẫn thuộc ứng dụng

Gateway có thể quyết định user được vào nhóm route /private/, nhưng chưa chắc user được đọc mọi report ID.

Ví dụ user Alice có thể truy cập /private/reports/42 nhưng không có quyền xem /private/reports/99. Nếu policy phụ thuộc owner, trạng thái bản ghi hoặc quan hệ nghiệp vụ, ứng dụng thường là nơi có đủ dữ liệu để quyết định.

Một thiết kế an toàn có thể gồm:

1. Auth service xác thực danh tính và quyền route/scope chung.
2. Nginx chỉ chuyển request khi auth service cho phép.
3. Application kiểm tra quyền trên object cụ thể và tenant của object.
4. Application ghi audit cho hành động nghiệp vụ.

Không coi một lần auth_request thành công là bằng chứng user được phép đọc mọi object phía sau route.

### 6.4. Request body không được chuyển tới auth subrequest

Auth service thường quyết định dựa trên credential, URI, method và metadata. Nó không nhận body gốc khi cấu hình proxy_pass_request_body off.

Nếu quyền phụ thuộc nội dung body, ví dụ chuyển tiền với amount hoặc resource ID trong JSON, hãy để application xác thực và kiểm tra policy sau khi parse/validate body. Không cho phép auth service quyết định một giao dịch chỉ dựa trên URI chung.

## 7. Bảo vệ dịch vụ xác thực và trust boundary

### 7.1. Auth service không phải public endpoint

Internal location nên gọi auth service qua:

- Private network hoặc service mesh.
- Loopback khi auth service chạy cùng host.
- TLS/mTLS khi traffic đi qua network không thể mặc định tin cậy.
- Firewall/security group chỉ cho phép Nginx kết nối.
- Service discovery và health monitoring phù hợp.

Không expose endpoint /verify trực tiếp cho internet chỉ vì Nginx đang gọi nó. Client chỉ truy cập application route; internal auth URI được đánh dấu internal.

### 7.2. Không tin header identity từ client

Các header như X-Authenticated-User, X-Auth-Roles, X-Tenant-ID có thể bị client tự tạo. Chỉ tin chúng khi:

- Nginx xóa/ghi đè giá trị client gửi.
- Auth service trả identity đã xác minh.
- Backend chỉ nhận request từ gateway tin cậy.
- Không có đường truy cập trực tiếp tới backend bỏ qua gateway.

Nếu một load balancer khác đứng trước Nginx, cấu hình real IP và trusted proxy CIDR trước khi dùng địa chỉ client cho policy. Không tin mọi địa chỉ trong X-Forwarded-For.

### 7.3. Chuyển credential tối thiểu

Auth service cần credential để xác minh. Backend không nhất thiết cần credential đó.

Có thể dùng:

```nginx
proxy_set_header Authorization "";
proxy_set_header X-Authenticated-User $auth_user;
```

Nginx chỉ gửi identity đã xác minh. Nếu ứng dụng cần token để gọi dịch vụ khác, cân nhắc token exchange với scope/audience phù hợp thay vì chuyển tiếp access token của client tới mọi upstream.

### 7.4. TLS tới auth service

Nếu auth service chạy trên host khác, dùng TLS để bảo vệ token/cookie trên đường truyền. Với hệ thống nội bộ nhạy cảm, mTLS giúp xác thực cả Nginx client và auth service server.

Ví dụ proxy HTTPS cần cấu hình chứng thư CA và server name phù hợp:

```nginx
location = /_auth {
    internal;

    proxy_pass https://auth.internal.example/verify;
    proxy_ssl_server_name on;
    proxy_ssl_name auth.internal.example;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    proxy_ssl_verify on;
}
```

Đường dẫn CA và hostname phải khớp môi trường thực tế. Không tắt xác minh chứng thư để chữa lỗi TLS; kiểm tra chain, SAN, expiry và trust store.

### 7.5. Không log credential

Tránh ghi Authorization hoặc Cookie vào access log, error log hay debug log. Có thể ghi request ID, status xác thực, route, latency và subject ID đã được chuẩn hóa nếu policy cho phép.

Nếu cần audit credential, ghi kết quả hoặc identifier không nhạy cảm thay vì giá trị token nguyên văn.

## 8. Timeout, lỗi auth service và fail-closed

### 8.1. Khi auth service chậm hoặc không khả dụng

Nếu auth service timeout, không phản hồi hoặc trả status bất thường, Nginx không có quyết định allow hợp lệ. Request phải bị chặn và báo lỗi thay vì tự động cho phép.

Đây là **fail-closed**. Nó bảo vệ tài nguyên khi dependency xác thực gặp sự cố, nhưng cũng có thể làm route được bảo vệ tạm thời không truy cập được.

### 8.2. Không dùng fail-open tùy tiện

Một cấu hình fail-open có thể cho request đi tiếp khi auth service lỗi. Điều đó làm giảm availability của dependency nhưng tạo rủi ro truy cập trái phép.

Không thay 5xx thành 2xx bằng error_page hoặc logic tùy tiện. Nếu hệ thống cần degraded mode, định nghĩa một policy riêng có giới hạn tài nguyên, thời gian, đối tượng và audit; không coi mọi lỗi auth service là allow.

### 8.3. Timeout phù hợp

Chọn:

- proxy_connect_timeout: giới hạn thời gian thiết lập kết nối tới auth service.
- proxy_send_timeout: giới hạn khoảng thời gian giữa các lần ghi request tới auth service.
- proxy_read_timeout: giới hạn khoảng thời gian giữa các lần đọc response từ auth service.

Các timeout này không nhất thiết là tổng thời gian tuyệt đối của toàn bộ request. Chúng cần được đặt theo latency và behavior của auth service.

Ví dụ:

```nginx
location = /_auth {
    internal;
    proxy_pass http://auth_backend/verify;

    proxy_pass_request_body off;
    proxy_set_header Content-Length "";

    proxy_connect_timeout 1s;
    proxy_send_timeout 2s;
    proxy_read_timeout 2s;
}
```

Đây chỉ là ví dụ cho lab. Không copy timeout thấp vào production khi chưa đo p95/p99 của auth service.

### 8.4. Auth service cần capacity riêng

Mỗi request vào protected location có thể tạo một auth subrequest. Khi traffic tăng, auth service cũng nhận lượng request tương ứng.

Cần theo dõi:

- Auth requests per second.
- p50/p95/p99 latency.
- 2xx, 401, 403 và 5xx.
- Timeout/connect error.
- Connection pool và queue.
- Dependency như identity provider, Redis hoặc database.
- Tỷ lệ auth request theo route.

Có thể triển khai nhiều auth instance sau upstream load balancing, nhưng phải giữ semantics nhất quán giữa các instance và bảo đảm session/token state được chia sẻ phù hợp.

## 9. Logging và chẩn đoán auth_request

### 9.1. Ghi trạng thái subrequest

Có thể capture status từ auth subrequest:

```nginx
auth_request_set $auth_status $upstream_status;
```

Sau đó dùng trong log format:

```nginx
log_format auth_audit
    'request="$request" status=$status '
    'auth_status="$auth_status" '
    'request_time=$request_time '
    'remote_addr=$remote_addr '
    'request_id="$request_id"';

access_log /var/log/nginx/auth-audit.log auth_audit;
```

Đặt log_format trong HTTP context. Tùy request và cách Nginx xử lý upstream, biến upstream status có thể chứa nhiều giá trị; hãy kiểm tra log thực tế trước khi parse tự động.

### 9.2. Không ghi token hoặc cookie

Không đưa $http_authorization hay $http_cookie vào log. Chúng có thể chứa bearer token, session ID hoặc dữ liệu cá nhân.

Có thể ghi:

- Request ID.
- URI đã loại bỏ query nhạy cảm nếu cần.
- HTTP status của request gốc.
- Auth subrequest status.
- Latency.
- IP client đã được trust/normalize.
- Subject ID nội bộ không nhạy cảm nếu được policy cho phép.

### 9.3. Phân biệt lỗi xác thực và lỗi ứng dụng

| Triệu chứng | Diễn giải | Nơi kiểm tra |
| --- | --- | --- |
| 401 | Credential thiếu/hết hạn/không hợp lệ | Client credential, auth service |
| 403 | Policy từ chối | Role, scope, tenant, URI/method |
| 500 khi gọi protected route | Auth subrequest trả status không được hỗ trợ hoặc lỗi nội bộ | Nginx error log, auth service status |
| 502/504 | Không kết nối được auth upstream hoặc timeout tùy luồng | Network, DNS, timeout |
| Backend không có access log | Request bị chặn trước proxy_pass | Auth decision và Nginx access log |
| Backend nhận user sai | Header identity không được ghi đè hoặc backend bypass gateway | proxy_set_header, network ACL |
| unknown directive auth_request | Module không có trong binary | nginx -V/build options |
| /_auth truy cập trực tiếp trả 404 | internal đang hoạt động như mong đợi | Nginx location/internal |

### 9.4. Quy trình điều tra

1. Xác định request có vào protected location hay không.
2. Kiểm tra module auth_request trong binary.
3. Xác nhận internal auth location được chọn và auth service có nhận request.
4. Đọc status auth service trả về: 2xx, 401, 403 hay status lỗi.
5. Kiểm tra credential và policy mà auth service đã đánh giá.
6. Kiểm tra header identity được capture bằng auth_request_set.
7. Kiểm tra Nginx có ghi đè các header client tự gửi trước khi proxy tới app.
8. Xác nhận backend không thể bị truy cập trực tiếp từ client.
9. Đối chiếu request ID, Nginx log và auth service log; không ghi token.

## 10. Lab: Nginx hỏi dịch vụ xác thực Node.js trước backend

Lab dùng Nginx, Node.js và curl trên Linux. Auth service và application chỉ bind loopback. Mục tiêu là quan sát 401, 403, allow, identity header và lỗi khi auth service unavailable.

### 10.1. Sơ đồ và cổng

```text
Client
  |
  v
NGINX 127.0.0.1:18084
  |
  +---- auth_request /_auth ----> Auth service 127.0.0.1:3204
  |
  +---- allowed request -------> App backend 127.0.0.1:3205
```

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx | 127.0.0.1:18084 |
| Auth service | 127.0.0.1:3204 |
| Application backend | 127.0.0.1:3205 |
| Host test | auth.lab.test |

### 10.2. Tạo auth service và backend

Tạo file server.js:

```javascript
const http = require("node:http");

let authUnavailable = false;
let backendRequests = 0;

const authServer = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/admin/fail") {
    authUnavailable = url.searchParams.get("enabled") === "1";
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("authUnavailable=" + authUnavailable + "\n");
    return;
  }

  if (url.pathname !== "/verify") {
    res.writeHead(404, { "Cache-Control": "no-store" });
    res.end("not found\n");
    return;
  }

  if (authUnavailable) {
    res.writeHead(503, {
      "Content-Type": "text/plain",
      "Cache-Control": "no-store"
    });
    res.end("auth service unavailable\n");
    return;
  }

  const authorization = req.headers.authorization || "";
  const match = /^Bearer\s+(\S+)$/i.exec(authorization);

  if (!match) {
    res.writeHead(401, {
      "WWW-Authenticate": 'Bearer realm="private-area"',
      "Cache-Control": "no-store"
    });
    res.end();
    return;
  }

  const token = match[1];
  let user;
  let role;

  if (token === "reader-token") {
    user = "alice";
    role = "reader";
  } else if (token === "admin-token") {
    user = "root";
    role = "admin";
  } else {
    res.writeHead(401, {
      "WWW-Authenticate": 'Bearer realm="private-area"',
      "Cache-Control": "no-store"
    });
    res.end();
    return;
  }

  const originalUri = req.headers["x-original-uri"] || "/";

  if (originalUri.startsWith("/private/admin") && role !== "admin") {
    res.writeHead(403, { "Cache-Control": "no-store" });
    res.end();
    return;
  }

  res.writeHead(204, {
    "X-Auth-User": user,
    "X-Auth-Roles": role,
    "Cache-Control": "no-store"
  });
  res.end();
});

const appServer = http.createServer((req, res) => {
  backendRequests += 1;

  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store"
  });

  res.end(JSON.stringify({
    backendRequests,
    path: req.url,
    authenticatedUser: req.headers["x-authenticated-user"] || null,
    authenticatedRoles: req.headers["x-authenticated-roles"] || null,
    authorizationForwarded: Boolean(req.headers.authorization)
  }) + "\n");
});

authServer.listen(3204, "127.0.0.1", () => {
  console.log("auth service listening on 127.0.0.1:3204");
});

appServer.listen(3205, "127.0.0.1", () => {
  console.log("application backend listening on 127.0.0.1:3205");
});
```

Chạy:

```bash
node server.js
```

Lab dùng token giả lập để kiểm tra luồng. Không dùng các token này cho môi trường thật. Trong production, auth service phải xác minh chữ ký, issuer, audience, expiry, revocation/session và policy theo identity provider.

### 10.3. Cấu hình Nginx

Tạo file được include trong HTTP context:

```nginx
upstream auth_lab_service {
    server 127.0.0.1:3204;
}

upstream auth_lab_app {
    server 127.0.0.1:3205;
}

server {
    listen 127.0.0.1:18084;
    server_name auth.lab.test;

    location /private/ {
        auth_request /_auth;

        auth_request_set $auth_user $upstream_http_x_auth_user;
        auth_request_set $auth_roles $upstream_http_x_auth_roles;
        auth_request_set $auth_status $upstream_status;

        proxy_set_header Host $host;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Authenticated-Roles $auth_roles;
        proxy_set_header Authorization "";

        proxy_pass http://auth_lab_app;
    }

    location = /_auth {
        internal;

        proxy_pass http://auth_lab_service/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
        proxy_set_header X-Real-IP $remote_addr;

        proxy_connect_timeout 1s;
        proxy_read_timeout 2s;
    }

    location / {
        return 404;
    }
}
```

Nếu file đã được include trong khối http hiện có, không thêm một khối http lồng nhau. Upstream và server phải ở HTTP context. Xác nhận module auth_request có trong binary trước khi reload.

### 10.4. Kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Nếu hệ thống không dùng systemd, dùng cách reload tương ứng. Chỉ reload khi nginx -t thành công. Xác nhận Nginx bind 127.0.0.1:18084, auth service bind 127.0.0.1:3204 và backend bind 127.0.0.1:3205.

### 10.5. Request không có credential

```bash
curl --noproxy '*' -i \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Kỳ vọng:

- HTTP 401 Unauthorized.
- Header WWW-Authenticate: Bearer realm="private-area".
- Backend không được gọi vì auth service từ chối trước proxy_pass.

Có thể kiểm tra counter backend bằng cách gửi request hợp lệ ở bước tiếp theo và quan sát backendRequests.

### 10.6. Credential không hợp lệ

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer invalid-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Kỳ vọng 401. Auth service không trả identity header cho token không hợp lệ và backend không nhận request.

### 10.7. Reader được phép truy cập route thường

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer reader-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Kỳ vọng HTTP 200 từ backend với JSON tương tự:

```json
{
  "path": "/private/hello",
  "authenticatedUser": "alice",
  "authenticatedRoles": "reader",
  "authorizationForwarded": false
}
```

Backend nhận identity đã xác minh. authorizationForwarded là false vì Nginx xóa Authorization trước khi chuyển request tới application.

### 10.8. Reader bị từ chối route admin

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer reader-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/admin
```

Kỳ vọng 403 Forbidden. Token hợp lệ nhưng role reader không được phép truy cập /private/admin. Backend không nhận request bị từ chối.

### 10.9. Admin được phép truy cập route admin

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer admin-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/admin
```

Kỳ vọng HTTP 200 với authenticatedUser là root và role admin.

### 10.10. Kiểm tra header giả mạo

Gửi một identity header giả cùng token reader:

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer reader-token' \
  -H 'X-Authenticated-User: attacker' \
  -H 'X-Authenticated-Roles: admin' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Kỳ vọng backend vẫn nhận alice và reader, không nhận attacker hoặc admin. Nginx phải ghi đè các header identity client tự gửi.

### 10.11. Kiểm tra internal location

Gọi trực tiếp:

```bash
curl --noproxy '*' -i \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/_auth
```

Kỳ vọng 404 do internal. Client không thể gọi trực tiếp endpoint xác thực thông qua URI này.

### 10.12. Kiểm tra auth service lỗi

Bật chế độ lỗi của auth service trên loopback:

```bash
curl --noproxy '*' 'http://127.0.0.1:3204/admin/fail?enabled=1'
```

Gọi một request có token hợp lệ qua Nginx:

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer admin-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Auth service trả 503. Nginx coi đây là lỗi auth subrequest và không cho request đi tới backend. Client thường nhận 500 do auth_request xử lý status ngoài 2xx/401/403 như lỗi.

Khôi phục auth service:

```bash
curl --noproxy '*' 'http://127.0.0.1:3204/admin/fail?enabled=0'
```

Thử lại request hợp lệ để xác nhận luồng hoạt động bình thường.

### 10.13. Đối chiếu backend request count và log

Backend chỉ tăng backendRequests cho request được phép. Đối chiếu:

- Không credential: 401, backend không tăng.
- Token sai: 401, backend không tăng.
- Reader vào route admin: 403, backend không tăng.
- Reader vào route thường: 200, backend tăng.
- Admin vào route admin: 200, backend tăng.
- Auth service 503: request bị chặn, backend không tăng.

Kết quả này chứng minh access check xảy ra trước khi Nginx proxy request gốc.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| unknown directive auth_request | Module không được build vào binary | nginx -V, build/package options |
| Mọi request đều 401 | Auth service không nhận Authorization/Cookie hoặc token validation sai | Internal location, header forwarding, auth logs |
| Mọi request đều 403 | Policy role/tenant/URI sai hoặc identity mapping không đúng | Auth decision log, original URI/method |
| Request nhận 500 | Auth subrequest trả status ngoài 2xx/401/403 hoặc lỗi nội bộ | Nginx error log và auth service status |
| Request nhận 502/504 | Không kết nối được auth upstream hoặc timeout | Upstream address, network, timeout |
| Backend không thấy request hợp lệ | Auth service không trả 2xx hoặc location không như dự kiến | Status subrequest, nginx -T |
| Backend nhận identity header giả | Nginx không ghi đè header client hoặc backend có đường bypass | proxy_set_header, network ACL |
| Auth service không thấy URI gốc | Thiếu X-Original-URI hoặc biến request không đúng | Cấu hình internal location |
| Auth service không cần body nhưng nhận Content-Length | Chưa tắt proxy request body hoặc chưa xóa Content-Length | proxy_pass_request_body off, Content-Length "" |
| Client gọi /_auth nhận 404 | Internal location đang chặn truy cập trực tiếp | Đây là hành vi mong đợi |
| 401 không có challenge header | Auth service không trả WWW-Authenticate hoặc response bị xử lý ở tầng khác | Response auth service và Nginx headers |
| Auth service quá tải | Mỗi request protected tạo thêm subrequest | RPS, latency, connection pool, scale auth |
| Backend không biết tenant/user | Auth service chưa trả identity header hoặc Nginx chưa capture | auth_request_set, header name mapping |

### 11.1. Checklist kiểm tra cấu hình

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V
sudo tail -n 100 /var/log/nginx/error.log
```

Kiểm tra:

1. Module đã được build.
2. auth_request nằm trong location cần bảo vệ.
3. URI auth được xử lý bởi exact internal location.
4. Auth service nhận đúng credential và request context.
5. Auth service trả status đúng semantics.
6. Identity headers được capture và ghi đè.
7. Backend không thể bị truy cập trực tiếp từ client.
8. Timeout và log không làm lộ credential.

## 12. Vận hành và mở rộng

### 12.1. Scale auth service

```nginx
upstream auth_backend {
    least_conn;
    server 10.10.0.21:8080;
    server 10.10.0.22:8080;
    keepalive 32;
}
```

Chỉ dùng địa chỉ minh họa trong mạng private thực tế. Nếu auth service giữ session state trong memory riêng của từng instance, cần session store chung hoặc cơ chế token stateless đã được xác minh.

### 12.2. Kết nối keepalive

Có thể cấu hình upstream keepalive để tái sử dụng connection tới auth service. Khi dùng HTTP proxy, cần cấu hình version/header phù hợp, ví dụ:

```nginx
location = /_auth {
    internal;

    proxy_pass http://auth_backend/verify;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
}
```

Upstream keepalive lưu idle connections theo worker; nó không phải giới hạn tổng số connection. Theo dõi connection count và capacity của auth service.

### 12.3. Tránh cache quyết định xác thực thiếu kiểm soát

Auth result phụ thuộc credential, session, revocation, role và policy. Nếu cache 2xx quá lâu, token đã revoke hoặc user vừa bị khóa có thể tiếp tục truy cập.

Mặc định nên để auth decision được kiểm tra theo request hoặc chỉ cache khi có thiết kế rõ ràng về key, TTL, revocation và invalidation. Không cache 401/403 hoặc allow decision một cách tùy tiện ở CDN/proxy.

### 12.4. WebSocket và gRPC

Với WebSocket, auth_request có thể bảo vệ HTTP handshake trước khi Nginx chuyển sang kết nối upgraded. Khi handshake đã thành công, auth_request không kiểm tra từng WebSocket frame. Nếu quyền thay đổi trong phiên, ứng dụng cần cơ chế thu hồi/kết thúc connection hoặc kiểm tra quyền ở tầng message.

Với gRPC, Nginx có module gRPC proxy riêng. Cần kiểm thử auth_request trên đúng location/protocol/version; metadata và status mapping của gRPC không giống response HTTP thông thường. Kiểm tra quyền method/resource trong ứng dụng gRPC nếu policy cần hiểu message hoặc resource ID.

### 12.5. Audit và correlation ID

Có thể truyền request ID tới auth service và application:

```nginx
proxy_set_header X-Request-ID $request_id;
```

Đặt header này trong internal auth location và location app. Nếu có load balancer trước Nginx, quyết định dùng request ID do Nginx tạo hay tiếp nhận ID upstream phải theo trust policy; không tin một ID client gửi tùy ý làm định danh audit duy nhất.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| auth_request tự xác minh JWT | Sai: nó gọi dịch vụ khác để lấy quyết định |
| Mọi status 2xx đều bị từ chối trừ 200 | Sai: mọi status 2xx đều cho phép |
| 401 và 403 giống nhau | Sai: 401 là chưa xác thực hợp lệ; 403 là đã nhận diện nhưng thiếu quyền |
| Auth service trả 500 thì Nginx cho qua | Sai: status ngoài 2xx/401/403 là lỗi, không được allow mặc định |
| internal là một cơ chế xác thực | Sai: nó chỉ giới hạn URI được gọi nội bộ |
| Auth subrequest cần nhận toàn bộ body | Thường không; body thường được tắt để tránh truyền dữ liệu không cần thiết |
| Backend có thể tin mọi X-Authenticated-User | Sai: Nginx phải ghi đè header và backend phải chỉ tin gateway |
| Auth_request kiểm tra quyền trên từng object tự động | Sai: policy object-level thường cần application kiểm tra |
| Một lần auth thành công bảo vệ toàn bộ WebSocket session vĩnh viễn | Sai: handshake được kiểm tra; frame sau đó cần cơ chế ứng dụng nếu quyền có thể thay đổi |
| Cache allow decision luôn an toàn | Sai: revocation và thay đổi role có thể không được áp dụng kịp |
| Timeout auth service nên fail-open để giữ uptime | Sai: cần fail-closed mặc định hoặc degraded mode được thiết kế riêng |
| Nginx chuyển body request sang auth service mặc định | Sai: ví dụ chuẩn tắt body và xóa Content-Length |

## 14. Bài tập thực hành

### Bài 1 — Vẽ luồng auth_request

Vẽ Client → Nginx → Auth service → Application. Chỉ rõ thời điểm Nginx tạo subrequest và thời điểm request gốc được phép proxy.

### Bài 2 — Phân loại status

Cho auth service trả lần lượt 204, 401, 403, 429 và 503. Giải thích kết quả tương ứng ở Nginx và vì sao 429/503 không phải allow.

### Bài 3 — Cấu hình internal location

Viết cấu hình location = /_auth có internal, proxy_pass, tắt request body và truyền Authorization, Cookie, URI gốc, method gốc.

### Bài 4 — Capture identity

Auth service trả X-Auth-User, X-Auth-Roles, X-Auth-Tenant. Viết auth_request_set và proxy_set_header để gửi identity đã xác minh tới backend.

### Bài 5 — Header spoofing

Gửi X-Authenticated-User: admin từ client bằng curl nhưng không có token hợp lệ. Chứng minh backend không nhận request. Sau đó gửi token reader và header giả; backend phải nhận identity reader từ auth service.

### Bài 6 — Phân biệt 401 và 403

Thiết kế policy: anonymous nhận 401, reader được xem report nhưng không được vào admin, admin được phép. Viết bảng test request/response.

### Bài 7 — Auth service unavailable

Làm auth service trả 503 hoặc timeout. Kiểm tra Nginx fail-closed và xác nhận backend không nhận request. Đề xuất alert và timeout phù hợp.

### Bài 8 — Resource-level authorization

Một user được phép vào /private/reports/ nhưng chỉ xem report thuộc tenant của mình. Giải thích phần nào auth service có thể kiểm tra và phần nào application cần xác minh sau khi truy vấn object.

### Bài 9 — Audit và logging

Thiết kế log có request ID, request status, auth status, latency và subject ID. Chỉ ra các trường tuyệt đối không nên log như bearer token hoặc session cookie.

### Tiêu chí nghiệm thu

- Giải thích đúng module và status semantics của auth_request.
- Cấu hình được internal auth location và upstream auth service.
- Tắt request body khi không cần và truyền đúng request context.
- Dùng auth_request_set để lấy identity headers.
- Ghi đè header client trước khi chuyển tới backend.
- Phân biệt 401, 403 và lỗi auth service.
- Bảo vệ trust boundary, credential và kết nối tới auth service.
- Thiết kế fail-closed, timeout, logging và monitoring.
- Kiểm thử được allow, deny, internal URI, spoofed header và cold auth failure.
- Hiểu giới hạn của gateway authorization với object-level policy, WebSocket và gRPC.

## 15. Tài liệu tham khảo chính thức

- [NGINX HTTP Authentication Request Module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html): cú pháp auth_request, status semantics và auth_request_set.
- [NGINX HTTP Proxy Module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): chuyển tiếp subrequest tới auth service.
- [NGINX HTTP Proxy Module — proxy_pass_request_body](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass_request_body): bật/tắt chuyển body request.
- [NGINX Core Module — internal](https://nginx.org/en/docs/http/ngx_http_core_module.html#internal): giới hạn URI chỉ được gọi nội bộ.
- [NGINX Core Module — error_page](https://nginx.org/en/docs/http/ngx_http_core_module.html#error_page): xử lý status/error response.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa 401, 403 và WWW-Authenticate.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách truyền bearer token trong Authorization header.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): nguyên tắc kiểm tra quyền và deny by default.
