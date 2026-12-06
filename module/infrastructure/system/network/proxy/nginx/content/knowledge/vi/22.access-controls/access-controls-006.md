# Kết hợp điều kiện truy cập bằng satisfy

## 1. Vì sao cần kết hợp nhiều điều kiện truy cập?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Một dịch vụ nội bộ thường cần nhiều lớp kiểm tra trước khi cho request đi tiếp:

- Client phải đến từ mạng nội bộ hoặc một địa chỉ quản trị được phép.
- Người dùng phải đăng nhập bằng username/password.
- Một dịch vụ xác thực bên ngoài phải xác nhận người dùng có quyền truy cập tài nguyên.
- Token JWT hoặc cơ chế đăng nhập tập trung có thể được kiểm tra bởi module tương ứng.

Nginx cung cấp chỉ thị **satisfy** để kết hợp kết quả của một số module kiểm soát truy cập HTTP.

Có hai chế độ:

- **satisfy all**: mọi cơ chế access được cấu hình trong phạm vi phải cho phép request.
- **satisfy any**: chỉ cần ít nhất một cơ chế access được cấu hình cho phép request.

Giá trị mặc định là **all**.

Ví dụ, một trang quản trị có thể yêu cầu client vừa thuộc mạng quản trị vừa vượt qua Basic Authentication. Trong trường hợp khác, một cổng hỗ trợ có thể cho phép truy cập nếu client ở mạng quản trị **hoặc** đăng nhập hợp lệ.

Sự khác nhau giữa AND và OR có ảnh hưởng trực tiếp đến bảo mật. Nếu dùng any, một điều kiện được chấp thuận có thể đủ để cho qua các điều kiện còn lại. Vì vậy, phải xác định rõ điều kiện nào được xem là đủ để cấp quyền.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa của satisfy all và satisfy any.
2. Phân biệt kết quả kiểm tra của allow/deny, Basic Authentication và auth_request.
3. Thiết kế chính sách yêu cầu đồng thời nhiều điều kiện.
4. Thiết kế chính sách cho phép một trong nhiều cơ chế xác thực.
5. Đọc bảng quyết định AND/OR và dự đoán HTTP status.
6. Hiểu thứ tự rule allow/deny và quy tắc kế thừa.
7. Kết hợp IP allowlist với Basic Authentication hoặc dịch vụ authorization.
8. Xử lý đúng địa chỉ client khi Nginx đứng sau load balancer.
9. Phân biệt access control với rate limiting và giới hạn HTTP method.
10. Kiểm thử cấu hình, log và các trường hợp truy cập được phép/từ chối.

## 2. satisfy hoạt động ở đâu?

Chỉ thị:

~~~nginx
satisfy all;
~~~

có cú pháp:

~~~nginx
satisfy all | any;
~~~

Chỉ thị có thể đặt trong các context:

- http
- server
- location

Giá trị mặc định:

~~~nginx
satisfy all;
~~~

Nó kết hợp quyết định từ các module HTTP access được Nginx hỗ trợ, gồm:

- **ngx_http_access_module**: kiểm soát theo địa chỉ client bằng allow và deny.
- **ngx_http_auth_basic_module**: xác thực username/password bằng HTTP Basic Authentication.
- **ngx_http_auth_request_module**: ủy quyền bằng kết quả của một subrequest tới dịch vụ khác.
- **ngx_http_auth_jwt_module**: xác minh JWT nếu module có trong bản Nginx đang dùng; tài liệu core ghi nhận từ Nginx 1.13.10.
- **ngx_http_auth_oidc_module**: tích hợp OpenID Connect khi module và phiên bản hỗ trợ; tài liệu core ghi nhận từ Nginx 1.27.4.

Các module bổ sung có thể không được build hoặc không có trong mọi gói Nginx. Trước khi dùng, kiểm tra đúng binary, phiên bản, package và tính năng được cung cấp.

### 2.1. satisfy không phải bộ máy điều kiện tổng quát

satisfy chỉ kết hợp các quyết định từ những module access được tài liệu Nginx liệt kê. Nó không tự kết hợp mọi directive trong Nginx thành biểu thức logic tùy ý.

Các cơ chế sau có nhiệm vụ riêng:

| Cơ chế | Mục đích | Có được satisfy kết hợp trực tiếp không? |
| --- | --- | --- |
| allow / deny | Cho phép hoặc chặn theo địa chỉ client | Có |
| auth_basic | Kiểm tra username/password | Có |
| auth_request | Gọi dịch vụ ngoài để quyết định quyền | Có |
| auth_jwt / auth_oidc | Xác minh token hoặc danh tính theo module tương ứng | Có, nếu module được hỗ trợ |
| limit_req | Giới hạn tốc độ request | Không |
| limit_conn | Giới hạn số kết nối đồng thời | Không |
| limit_except | Giới hạn HTTP method | Không phải cơ chế satisfy; có thể dùng cùng location |
| proxy_cache | Cache response | Không |
| TLS client certificate | Xác minh client certificate trong TLS handshake | Không nên coi là một nhánh satisfy của các module HTTP kể trên |

Rate limiting, giới hạn method và TLS vẫn có thể được dùng cùng access control, nhưng chúng được xử lý theo cơ chế riêng. satisfy không biến chúng thành các nhánh AND/OR.

Các directive **allow** và **deny** cùng tạo thành một quyết định của access module. satisfy kết hợp quyết định IP đó với kết quả Basic Authentication, auth_request hoặc module access khác; nó không coi từng dòng allow/deny là một nhánh độc lập.

## 3. Hiểu satisfy all như phép AND

Với:

~~~nginx
satisfy all;
~~~

request chỉ được phép nếu mọi cơ chế access được cấu hình và áp dụng đều chấp thuận.

Ví dụ, một trang quản trị yêu cầu đồng thời:

1. Client thuộc mạng quản trị.
2. Người dùng cung cấp thông tin Basic Authentication hợp lệ.

~~~nginx
server {
    listen 443 ssl;
    server_name admin.example.test;

    ssl_certificate /etc/nginx/tls/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/admin-privkey.pem;

    location /admin/ {
        satisfy all;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Admin area";
        auth_basic_user_file /etc/nginx/htpasswd-admin;

        proxy_pass http://admin_backend;
    }
}
~~~

Kết quả:

- Client ngoài mạng quản trị bị từ chối dù biết mật khẩu.
- Client trong mạng quản trị nhưng không có credential hợp lệ bị yêu cầu xác thực hoặc bị từ chối.
- Chỉ client trong mạng được phép và có credential hợp lệ mới đi tiếp tới backend.

Đây là mô hình phù hợp khi hai yếu tố đều bắt buộc.

### 3.1. Bảng quyết định cho satisfy all

Giả sử có hai cơ chế: kiểm tra IP và Basic Authentication.

| IP được phép? | Basic Auth hợp lệ? | satisfy all |
| --- | --- | --- |
| Có | Có | Cho phép |
| Có | Không | Từ chối |
| Không | Có | Từ chối |
| Không | Không | Từ chối |

Với nhiều cơ chế hơn, nguyên tắc tương tự: mọi cơ chế được cấu hình phải chấp thuận.

### 3.2. satisfy all là mặc định

Hai cấu hình sau có cùng chế độ kết hợp:

~~~nginx
location /admin/ {
    satisfy all;
    allow 10.20.0.0/16;
    deny all;
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/htpasswd-admin;
}
~~~

và:

~~~nginx
location /admin/ {
    allow 10.20.0.0/16;
    deny all;
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/htpasswd-admin;
}
~~~

Nếu không khai báo satisfy, Nginx dùng all. Tuy nhiên, ghi rõ satisfy all trong location nhạy cảm có thể giúp người đọc cấu hình hiểu chính sách ngay.

## 4. Hiểu satisfy any như phép OR

Với:

~~~nginx
satisfy any;
~~~

request được phép nếu ít nhất một module access được cấu hình cho phép.

Ví dụ, cổng hỗ trợ có thể cho phép:

- Client từ mạng vận hành nội bộ; **hoặc**
- Người dùng ở ngoài mạng đăng nhập bằng Basic Authentication hợp lệ.

~~~nginx
server {
    listen 443 ssl;
    server_name support.example.test;

    ssl_certificate /etc/nginx/tls/support-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/support-privkey.pem;

    location /support/ {
        satisfy any;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Support portal";
        auth_basic_user_file /etc/nginx/htpasswd-support;

        proxy_pass http://support_backend;
    }
}
~~~

Kết quả:

- Client trong mạng 10.20.0.0/16 được phép theo nhánh IP, kể cả khi không gửi Basic credential.
- Client ngoài mạng bị nhánh IP từ chối nhưng vẫn có thể được phép nếu Basic Authentication thành công.
- Client ngoài mạng và không có credential hợp lệ bị từ chối.

**Cấu hình này chủ động cho phép mạng nội bộ bỏ qua mật khẩu.** Chỉ dùng khi việc tin cậy toàn bộ client trong mạng đó là chính sách đã được phê duyệt.

### 4.1. Bảng quyết định cho satisfy any

| IP được phép? | Basic Auth hợp lệ? | satisfy any |
| --- | --- | --- |
| Có | Có | Cho phép |
| Có | Không | Cho phép |
| Không | Có | Cho phép |
| Không | Không | Từ chối |

### 4.2. Một nhánh được phép có thể bỏ qua nhánh còn lại

Đây là điểm dễ gây lỗi nhất khi chuyển từ all sang any.

Ví dụ:

~~~nginx
satisfy any;
allow 10.20.0.0/16;
deny all;
auth_basic "Admin";
auth_basic_user_file /etc/nginx/htpasswd-admin;
~~~

Nếu client thuộc allowlist, điều kiện IP đã đủ để cấp quyền. Basic Authentication không còn là yêu cầu bắt buộc cho client đó.

Nếu mục tiêu là bắt buộc mọi quản trị viên đăng nhập, phải dùng satisfy all hoặc thiết kế một policy authorization khác đáp ứng đúng yêu cầu.

### 4.3. Tránh allow all trong satisfy any

Cấu hình:

~~~nginx
satisfy any;
allow all;
deny all;
auth_basic "Restricted";
auth_basic_user_file /etc/nginx/htpasswd;
~~~

đã cho phép mọi client qua nhánh access module. Basic Authentication không còn hạn chế quyền truy cập như người viết cấu hình có thể nghĩ.

Hãy rà soát từng nhánh được cấu hình và tự hỏi: nếu chỉ nhánh này chấp thuận, request có nên được phép hay không?

## 5. allow và deny: thứ tự rule bên trong nhánh IP

ngx_http_access_module kiểm tra các rule theo thứ tự khai báo cho tới khi tìm thấy rule khớp đầu tiên.

Ví dụ:

~~~nginx
location /internal/ {
    deny 192.0.2.25;
    allow 10.20.0.0/16;
    allow 192.0.2.0/24;
    deny all;
}
~~~

Kết quả:

- 192.0.2.25 bị từ chối bởi rule đầu tiên.
- Các địa chỉ thuộc 10.20.0.0/16 được phép.
- Các địa chỉ thuộc 192.0.2.0/24, ngoại trừ .25, được phép.
- Mọi địa chỉ còn lại bị từ chối bởi deny all.

Nếu đặt deny all trước allowlist, các rule phía sau không còn cơ hội cho phép client đã bị rule trước khớp.

### 5.1. Hỗ trợ IPv4, IPv6 và UNIX socket

allow và deny hỗ trợ:

- Một địa chỉ IPv4 hoặc IPv6.
- CIDR IPv4 hoặc IPv6.
- all.
- unix: để áp dụng cho UNIX-domain sockets trong phiên bản hỗ trợ.

Ví dụ:

~~~nginx
location /ops/ {
    allow 10.20.0.0/16;
    allow 2001:db8:1200::/48;
    deny all;
}
~~~

Dải 2001:db8::/32 là dải địa chỉ IPv6 dành cho tài liệu minh họa. Thay bằng prefix thực tế của mạng được tin cậy.

### 5.2. Quy tắc kế thừa allow/deny

Các directive allow/deny được kế thừa từ cấp cấu hình trước **chỉ khi cấp hiện tại không khai báo bất kỳ allow hoặc deny nào**.

Ví dụ:

~~~nginx
server {
    allow 10.20.0.0/16;
    deny all;

    location /reports/ {
        # Kế thừa allow/deny từ server.
    }

    location /public/ {
        allow all;
        # Các rule ở cấp location này thay bộ rule kế thừa.
    }
}
~~~

Khi một location khai báo allow/deny riêng, đừng giả định các rule ở server vẫn tự động được cộng vào danh sách. Hãy viết đầy đủ chính sách tại location nếu cần một bộ rule khác.

## 6. Kết hợp IP và Basic Authentication với satisfy all

Đây là mẫu thường dùng để bảo vệ trang quản trị hoặc tài liệu nội bộ.

~~~nginx
location /admin/ {
    satisfy all;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Administration";
    auth_basic_user_file /etc/nginx/htpasswd-admin;

    proxy_pass http://admin_backend;
}
~~~

Ý nghĩa:

- allow/deny kiểm tra địa chỉ client.
- auth_basic yêu cầu username/password.
- auth_basic_user_file chỉ tới file thông tin đăng nhập.
- satisfy all yêu cầu cả hai cơ chế cùng cho phép.

### 6.1. Basic Authentication phải đi qua HTTPS

HTTP Basic Authentication gửi credential trong header Authorization theo dạng mã hóa Base64. Base64 không phải mã hóa bảo mật; người có thể đọc traffic sẽ khôi phục được username/password.

Do đó:

- Bật TLS cho endpoint yêu cầu Basic Authentication.
- Dùng certificate hợp lệ.
- Bảo vệ file htpasswd khỏi truy cập công khai.
- Chỉ cấp quyền đọc file cho tài khoản Nginx cần thiết.
- Dùng mật khẩu mạnh và quy trình thay đổi/thu hồi credential.
- Không ghi Authorization header vào access log.

### 6.2. auth_basic off có thể hủy xác thực kế thừa

Nếu server khai báo:

~~~nginx
server {
    auth_basic "Private site";
    auth_basic_user_file /etc/nginx/htpasswd;
}
~~~

một location con có thể tắt Basic Authentication bằng:

~~~nginx
location /health/ {
    auth_basic off;
}
~~~

Điều này có thể phù hợp với health check công khai, nhưng cũng có thể vô tình mở một endpoint nhạy cảm. Khi rà soát cấu hình, tìm mọi vị trí có auth_basic off và xác nhận mục đích.

## 7. Kết hợp IP allowlist với dịch vụ authorization bằng auth_request

Khi quyền truy cập phụ thuộc user, tenant, role hoặc trạng thái tài khoản, một file htpasswd có thể không đủ. Nginx có thể gửi subrequest tới dịch vụ authorization bằng **auth_request**.

Quy tắc cơ bản:

- Subrequest trả mã 2xx: cho phép request gốc.
- Subrequest trả 401 hoặc 403: từ chối với status tương ứng.
- Status khác được xem là lỗi xử lý authorization.
- Với response 401, header WWW-Authenticate từ subrequest được chuyển cho client.

Module ngx_http_auth_request_module có từ Nginx 1.5.4 và không được build mặc định trong mọi binary. Khi build từ source, module cần tùy chọn **--with-http_auth_request_module**; hãy kiểm tra package/build option của instance thực tế.

### 7.1. Sơ đồ

~~~text
Client
  |
  | GET /reports/monthly
  v
Nginx
  |
  +-- allow/deny: client thuộc mạng nội bộ?
  |
  +-- auth_request: gửi subrequest tới auth service
  |       |
  |       +-- 2xx  -> authorization pass
  |       +-- 401  -> authentication required
  |       +-- 403  -> access denied
  |       +-- khác -> authorization error
  |
  +-- satisfy all: các cơ chế đều phải chấp thuận
  |
  v
Reports backend
~~~

### 7.2. Cấu hình yêu cầu cả IP và authorization service

~~~nginx
http {
    upstream auth_service {
        server 10.20.2.20:8080;
    }

    upstream reports_backend {
        server 10.20.3.11:8080;
    }

    server {
        listen 443 ssl;
        server_name reports.example.test;

        ssl_certificate /etc/nginx/tls/reports-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/reports-privkey.pem;

        location /reports/ {
            satisfy all;

            allow 10.20.0.0/16;
            deny all;

            auth_request /_authorize;

            auth_request_set $authenticated_user
                $upstream_http_x_auth_user;

            proxy_set_header X-Authenticated-User $authenticated_user;
            proxy_set_header X-Original-URI $request_uri;

            proxy_pass http://reports_backend;
        }

        location = /_authorize {
            internal;

            proxy_pass http://auth_service/verify;

            proxy_pass_request_body off;
            proxy_set_header Content-Length "";

            proxy_set_header Host auth.internal;
            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
            proxy_set_header Authorization $http_authorization;
            proxy_set_header Cookie $http_cookie;
        }
    }
}
~~~

Trong ví dụ:

- Client phải nằm trong mạng allowlist.
- Dịch vụ authorization phải trả 2xx.
- Subrequest gửi URI, method và thông tin credential cần thiết tới auth service.
- auth_request_set lấy header X-Auth-User từ response authorization.
- Nginx ghi đè header X-Authenticated-User gửi tới reports backend bằng giá trị đã nhận từ dịch vụ tin cậy.
- location = /_authorize có internal để client không gọi trực tiếp endpoint nội bộ.

Dịch vụ authorization phải xác minh credential, quyền và tenant theo logic ứng dụng. Không tin một header danh tính do client tự gửi. Chỉ chuyển identity đã được auth service xác minh.

### 7.3. satisfy any với auth_request

Có thể dùng satisfy any nếu policy cho phép một trong hai đường truy cập:

- Client thuộc mạng vận hành tin cậy; hoặc
- Dịch vụ authorization xác nhận user có quyền.

~~~nginx
location /partner-tools/ {
    satisfy any;

    allow 10.20.0.0/16;
    deny all;

    auth_request /_authorize;

    proxy_pass http://partner_backend;
}
~~~

Khi client ở trong mạng 10.20.0.0/16, nhánh IP có thể đủ để cho phép request. Client ngoài mạng phải được auth service chấp thuận.

Chỉ dùng mô hình này nếu mạng nội bộ thực sự là một yếu tố cấp quyền độc lập. Nếu auth service phải kiểm tra user cho mọi request, dùng satisfy all.

### 7.4. Xử lý lỗi của auth service

Nếu auth service không phản hồi, trả 5xx hoặc timeout, Nginx không nên tự xem đó là kết quả authorization thành công.

Cần thiết kế:

- Timeout phù hợp cho subrequest.
- Nhiều auth service instance nếu cần độ sẵn sàng.
- Logging và monitoring cho status subrequest.
- Chính sách fail closed cho tài nguyên nhạy cảm.
- Quy trình xử lý khi auth service gián đoạn.

Với satisfy any, hãy đánh giá kỹ mọi nhánh khác: nếu IP allowlist vẫn cho phép, request có thể tiếp tục theo nhánh đó mà không cần auth service. Đây là hệ quả của OR, không phải cơ chế tự động fail closed.

## 8. Kết hợp Basic Authentication và auth_request

Một số hệ thống cần hai bước riêng:

- Basic Authentication xác minh credential ở Nginx.
- auth_request hỏi ứng dụng xem user đã xác thực có được phép truy cập tài nguyên cụ thể hay không.

Có thể dùng:

~~~nginx
location /finance/ {
    satisfy all;

    auth_basic "Finance portal";
    auth_basic_user_file /etc/nginx/htpasswd-finance;

    auth_request /_finance_authorize;

    proxy_pass http://finance_backend;
}
~~~

Nếu thêm allow/deny, cả điều kiện IP cũng phải đạt.

Mô hình này hữu ích khi Basic Authentication chỉ là lớp đăng nhập chung còn ứng dụng vẫn cần kiểm tra quyền theo tài nguyên. Tuy nhiên, tránh duy trì hai hệ thống danh tính độc lập nếu không có lý do rõ ràng; việc cấp, đổi và thu hồi credential phải nhất quán.

## 9. Kết hợp JWT hoặc OpenID Connect

Tài liệu core Nginx liệt kê auth_jwt và auth_oidc là các module có thể được satisfy kết hợp cùng access, Basic Authentication và auth_request trong các phiên bản tương ứng.

Ví dụ minh họa về ý tưởng:

~~~nginx
location /api/private/ {
    satisfy all;

    allow 10.20.0.0/16;
    deny all;

    # Cấu hình auth_jwt hoặc auth_oidc theo module đang cài.

    proxy_pass http://api_backend;
}
~~~

Không copy ví dụ này như một cấu hình hoàn chỉnh. JWT/OIDC cần thêm cấu hình issuer, key/JWKS, audience, claim và chính sách token theo module/edition đang sử dụng.

Nếu cần IP **hoặc** JWT, satisfy any có thể biểu diễn policy đó. Nhưng nếu IP được phép là đủ, mọi client trong mạng đó có thể đi qua mà không cần token. Hãy xác định đây có phải điều mong muốn hay không.

## 10. Kết hợp access control với giới hạn method

satisfy không giới hạn HTTP method. Nếu chỉ cho phép GET/HEAD hoặc chỉ một số method, dùng cơ chế method control riêng như limit_except.

Ví dụ:

~~~nginx
location /downloads/ {
    satisfy all;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Downloads";
    auth_basic_user_file /etc/nginx/htpasswd-downloads;

    limit_except GET HEAD {
        deny all;
    }

    proxy_pass http://downloads_backend;
}
~~~

Trong ví dụ:

- satisfy all yêu cầu IP và Basic Authentication.
- limit_except chặn các method ngoài GET/HEAD.
- Một request POST không được phép chỉ vì IP và mật khẩu hợp lệ.

Kiểm thử method riêng bằng curl:

~~~bash
curl -i -X GET https://downloads.example.test/file
curl -i -X POST https://downloads.example.test/file
curl -i -X DELETE https://downloads.example.test/file
~~~

Không nhầm access authentication với quyền thao tác. Người được xem tài liệu chưa chắc được phép upload, sửa hoặc xóa tài liệu.

## 11. Kết hợp access control với rate limiting

Một request có thể được xác thực và được phép truy cập nhưng vẫn vượt giới hạn tốc độ. Hai loại kiểm soát này phục vụ mục tiêu khác nhau.

Ví dụ:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_rate:10m
        rate=5r/m;

    server {
        location /login/ {
            satisfy all;

            allow 10.20.0.0/16;
            deny all;

            auth_basic "Login gateway";
            auth_basic_user_file /etc/nginx/htpasswd-operators;

            limit_req zone=login_rate burst=3 nodelay;
            limit_req_status 429;

            proxy_pass http://login_backend;
        }
    }
}
~~~

- satisfy all kiểm tra quyền truy cập.
- limit_req giới hạn tốc độ request theo key đã định nghĩa.
- limit_req_status 429 đặt status khi request bị giới hạn.
- Một user hợp lệ vẫn có thể bị giới hạn nếu gửi quá nhiều request.

Tương tự, limit_conn kiểm soát số kết nối đồng thời. satisfy không bỏ qua hoặc hợp nhất các giới hạn này.

## 12. Địa chỉ client khi Nginx đứng sau reverse proxy

allow/deny thường dựa trên địa chỉ client mà Nginx nhìn thấy. Nếu Nginx nằm sau load balancer hoặc CDN, địa chỉ peer TCP có thể là IP của proxy phía trước.

Ví dụ:

~~~text
Client 203.0.113.25
      |
      v
Load balancer 198.51.100.10
      |
      v
Nginx
~~~

Nếu không cấu hình Real IP, Nginx có thể thấy 198.51.100.10. Khi đó allow/deny có thể cho phép hoặc chặn theo IP của load balancer thay vì client cuối.

### 12.1. Cấu hình trusted proxy

HTTP Real IP module không được build mặc định trong mọi bản Nginx. Khi build từ source, cần tùy chọn **--with-http_realip_module**; kiểm tra module có sẵn trước khi dùng các directive Real IP.

Ví dụ:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    set_real_ip_from 198.51.100.0/24;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        location /admin/ {
            satisfy all;

            allow 203.0.113.0/24;
            deny all;

            auth_basic "Admin";
            auth_basic_user_file /etc/nginx/htpasswd-admin;
        }
    }
}
~~~

Các IP và dải mạng trong ví dụ là địa chỉ tài liệu minh họa. Thay bằng địa chỉ hoặc CIDR chính xác của proxy/load balancer được tin cậy.

- set_real_ip_from xác định peer nào được phép gửi địa chỉ thay thế.
- real_ip_header chọn header chứa địa chỉ client.
- real_ip_recursive on giúp tìm địa chỉ không thuộc trusted proxy trong chuỗi header khi có nhiều proxy.

**Không đặt set_real_ip_from 0.0.0.0/0 hoặc ::/0 để tin mọi nguồn.** Nếu client kết nối trực tiếp có thể tự gửi X-Forwarded-For, việc tin header tùy ý có thể cho phép giả mạo IP và vượt allowlist.

### 12.2. Xác minh IP thực tế

Có thể log:

~~~nginx
log_format access_policy
    'remote=$remote_addr '
    'original_peer=$realip_remote_addr '
    'request="$request" '
    'status=$status';

access_log /var/log/nginx/access-policy.log access_policy;
~~~

- $remote_addr là địa chỉ client sau khi Real IP module điều chỉnh nếu cấu hình áp dụng.
- $realip_remote_addr giữ địa chỉ peer ban đầu trước khi thay thế.

So sánh hai giá trị để xác nhận Nginx đang tin đúng proxy. Không dùng header do client gửi trực tiếp làm bằng chứng địa chỉ đáng tin.

## 13. Quy tắc kế thừa và location matching

satisfy, allow/deny, auth_basic và auth_request đều có phạm vi cấu hình riêng. Một location được chọn có thể làm thay đổi policy so với server-level.

### 13.1. allow/deny chỉ kế thừa khi cấp hiện tại không khai báo rule

Ví dụ:

~~~nginx
server {
    allow 10.20.0.0/16;
    deny all;

    location /reports/ {
        # Kế thừa allow/deny ở server.
    }

    location /public/ {
        allow all;
        # Bộ rule ở location này thay bộ rule kế thừa.
    }
}
~~~

Khi location có một directive allow hoặc deny, Nginx không cộng tất cả rule của cấp cha vào rule set tại location đó.

### 13.2. auth_basic có thể kế thừa và bị tắt

~~~nginx
server {
    auth_basic "Private";
    auth_basic_user_file /etc/nginx/htpasswd;

    location /health/ {
        auth_basic off;
    }
}
~~~

Kiểm tra các ngoại lệ auth_basic off để chắc chắn chúng chỉ mở endpoint dự kiến.

### 13.3. Xác nhận location thực sự được chọn

Một request có thể được xử lý bởi:

- Exact location.
- Prefix location.
- Prefix có modifier ưu tiên.
- Regex location.
- Location mới sau internal redirect.

Không đặt policy ở một location rồi giả định mọi URI liên quan đều đi qua location đó. Kiểm thử cả URI gốc, URI con, file trực tiếp và các endpoint được rewrite.

Dùng:

~~~bash
sudo nginx -T
sudo nginx -t
~~~

để xem cấu hình hiệu lực và kiểm tra cú pháp trước khi reload.

## 14. Những lỗi thiết kế satisfy thường gặp

### 14.1. Dùng any trong khi cần all

Ví dụ:

~~~nginx
satisfy any;
allow 10.20.0.0/16;
deny all;
auth_basic "Admin";
auth_basic_user_file /etc/nginx/htpasswd;
~~~

Người viết muốn yêu cầu IP nội bộ và mật khẩu, nhưng any chỉ cần một nhánh cho phép. Client trong mạng nội bộ có thể vào mà không cần mật khẩu.

Sửa thành satisfy all nếu cả hai điều kiện đều bắt buộc.

### 14.2. Quên deny all

Ví dụ:

~~~nginx
location /internal/ {
    allow 10.20.0.0/16;
}
~~~

Khi không có rule deny phù hợp, client khác có thể không bị chặn theo ý định. Đối với allowlist, thường kết thúc bằng deny all:

~~~nginx
location /internal/ {
    allow 10.20.0.0/16;
    deny all;
}
~~~

### 14.3. Đặt deny all trước allowlist

Ví dụ sai:

~~~nginx
location /internal/ {
    deny all;
    allow 10.20.0.0/16;
}
~~~

Rule deny all khớp trước và kết thúc việc kiểm tra. Đặt rule cụ thể trước rule tổng quát.

### 14.4. Tin X-Forwarded-For từ mọi client

Nếu Nginx dùng header này mà không giới hạn trusted proxy, client có thể tự khai một IP được phép. Dùng Real IP module với set_real_ip_from chỉ cho proxy tin cậy và chặn đường kết nối trực tiếp nếu kiến trúc yêu cầu.

### 14.5. Coi Basic Authentication là mã hóa

Basic Authentication không mã hóa credential. Dùng HTTPS và không ghi Authorization header vào log.

### 14.6. Coi satisfy là rate limiter

satisfy không giới hạn request rate hoặc connection count. Dùng limit_req/limit_conn riêng và theo dõi status do các directive này tạo ra.

### 14.7. Cho rằng auth_request trả 500 là từ chối bình thường

auth_request xem status khác 2xx, 401 và 403 là lỗi. Kiểm tra timeout, 5xx và trạng thái auth service. Thiết kế fail closed cho tài nguyên nhạy cảm và không dựa vào sự cố auth service để cấp quyền.

### 14.8. Chỉ kiểm thử từ một địa chỉ

Một cấu hình satisfy any có thể cho phép IP nội bộ nhưng yêu cầu mật khẩu từ mạng ngoài. Nếu chỉ thử từ mạng nội bộ, bạn có thể bỏ sót việc Basic Authentication bị bypass. Luôn thử từng nhánh và tổ hợp.

## 15. Logging và chẩn đoán access decision

Một access log hữu ích:

~~~nginx
http {
    log_format access_policy
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'peer=$realip_remote_addr '
        'request="$request" '
        'status=$status '
        'request_time=$request_time';

    server {
        access_log /var/log/nginx/access-policy.log access_policy;
    }
}
~~~

Các status thường gặp:

| Status | Ý nghĩa có thể gặp | Kiểm tra |
| ---: | --- | --- |
| 200/2xx | Request được phép và backend xử lý thành công | Kiểm tra upstream và response. |
| 301/302 | Redirect trước hoặc sau access policy | Kiểm tra URI và location đích. |
| 401 | Basic Authentication yêu cầu credential hoặc auth_request trả 401 | Kiểm tra WWW-Authenticate và auth service. |
| 403 | allow/deny hoặc authorization từ chối | Kiểm tra IP sau Real IP, rule order và auth_request. |
| 429 | Rate limiting từ chối request nếu limit_req_status được cấu hình | Kiểm tra limit_req zone và tốc độ. |
| 500 | Lỗi nội bộ hoặc lỗi authorization subrequest | Kiểm tra error log và auth service. |
| 502/504 | Auth/backend upstream không khả dụng hoặc timeout | Kiểm tra kết nối, DNS, timeout và upstream logs. |

Không log mật khẩu, Authorization header, cookie session hoặc token. Nếu cần tương quan request, dùng request ID và log thông tin tối thiểu.

### 15.1. Các lệnh kiểm tra

~~~bash
# Kiểm tra cấu hình.
sudo nginx -t

# In toàn bộ cấu hình được nạp.
sudo nginx -T

# Xem build options và module.
nginx -V 2>&1

# Kiểm tra request không gửi credential.
curl -i https://admin.example.test/admin/

# Kiểm tra Basic Authentication.
curl -i -u operator https://admin.example.test/admin/
~~~

Khi test Basic Authentication, curl sẽ hỏi mật khẩu nếu chỉ truyền username. Tránh đặt password trực tiếp trong command line vì có thể lộ qua shell history hoặc process list.

## 16. Lab A: kết hợp IP và Basic Authentication bằng satisfy all

Lab này kiểm tra chính sách AND. Chỉ client từ mạng được phép và có credential hợp lệ mới truy cập được.

### 16.1. Sơ đồ

~~~text
Client
  |
  v
Nginx :8443
  |
  +-- IP allowlist
  |
  +-- Basic Authentication
  |
  +-- satisfy all
  |
  v
Protected backend
~~~

Điều kiện:

- Nginx HTTP access module.
- Nginx Basic Authentication module.
- Certificate lab cho HTTPS.
- Một backend hoặc static response để quan sát kết quả.
- Một client trong mạng allowlist và một client ngoài mạng đó.

### 16.2. Tạo file mật khẩu

Dùng htpasswd từ Apache HTTP Server utilities:

~~~bash
sudo htpasswd -c /etc/nginx/htpasswd-lab operator
~~~

Lệnh yêu cầu nhập mật khẩu tương tác. Bảo đảm Nginx worker có quyền đọc file và người dùng không liên quan không thể đọc file.

Chuẩn bị một backend lab ở **127.0.0.1:9002** để trả nội dung thử nghiệm. Dùng một backend thật hoặc static server riêng; không dùng directive return trong location để giả lập response được bảo vệ vì return thuộc rewrite phase và có thể kết thúc request trước access phase.

### 16.3. Cấu hình

~~~nginx
server {
    listen 8443 ssl;
    server_name access-lab.example.test;

    ssl_certificate /etc/nginx/tls-lab/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls-lab/server-privkey.pem;

    location /protected/ {
        satisfy all;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Access lab";
        auth_basic_user_file /etc/nginx/htpasswd-lab;

        proxy_pass http://127.0.0.1:9002;
    }
}
~~~

Thay CIDR bằng mạng lab thực tế. Dùng backend lab để quan sát response sau khi access phase cho phép request; không thay proxy_pass bằng return trong ví dụ này vì return có thể kết thúc request ở rewrite phase trước khi access checks được thực hiện.

### 16.4. Kiểm thử

Thử từ client thuộc mạng allowlist:

~~~bash
# Không có credential.
curl -i https://access-lab.example.test:8443/protected/

# Có credential.
curl -i -u operator https://access-lab.example.test:8443/protected/
~~~

Kết quả mong đợi:

- Không credential hợp lệ: 401.
- Credential hợp lệ và IP được phép: 200.
- Credential hợp lệ nhưng IP ngoài allowlist: 403.

Nếu chỉ có một máy lab, hãy dùng hai network namespace/VM hoặc hai host có địa chỉ khác nhau để kiểm tra IP policy. Không thể mô phỏng địa chỉ client thật chỉ bằng cách thêm X-Forwarded-For khi Nginx không tin proxy gửi header đó.

## 17. Lab B: thay satisfy all bằng satisfy any

Dùng cùng cấu hình Lab A nhưng đổi:

~~~nginx
satisfy any;
~~~

Giữ nguyên allow/deny và Basic Authentication.

Thử lại từ hai mạng:

| Client | Credential | Kết quả mong đợi |
| --- | --- | --- |
| IP được phép | Không có | 200 |
| IP được phép | Hợp lệ | 200 |
| IP ngoài allowlist | Hợp lệ | 200 |
| IP ngoài allowlist | Không có hoặc sai | 401/403 tùy nhánh access/auth được xử lý |

Điều cần quan sát: client thuộc mạng allowlist được phép theo nhánh IP mà không cần password. Client ngoài mạng cần vượt qua Basic Authentication.

Sau lab, khôi phục satisfy all nếu chính sách thực tế yêu cầu cả IP và password.

## 18. Lab C: kết hợp IP và auth_request

Lab này minh họa kiểm tra IP cùng dịch vụ authorization. Dùng auth service giả lập trong môi trường lab; không kết nối tới dịch vụ xác thực production.

### 18.1. Cấu hình Nginx

~~~nginx
http {
    upstream lab_auth {
        server 127.0.0.1:9001;
    }

    upstream lab_app {
        server 127.0.0.1:9002;
    }

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        location /reports/ {
            satisfy all;

            allow 127.0.0.1;
            deny all;

            auth_request /_auth;

            proxy_pass http://lab_app;
        }

        location = /_auth {
            internal;

            proxy_pass http://lab_auth/verify;
            proxy_pass_request_body off;
            proxy_set_header Content-Length "";
            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
        }
    }
}
~~~

### 18.2. Kết quả của auth service

Cấu hình mock auth service để trả các response:

- 204 hoặc 200: cho phép.
- 401: yêu cầu đăng nhập.
- 403: từ chối quyền.
- 500: lỗi authorization service.

Thử request:

~~~bash
curl -i http://127.0.0.1:8080/reports/monthly
~~~

Khi auth service trả 2xx và IP thỏa allowlist, request được chuyển tới app backend. Khi auth service trả 401/403, Nginx từ chối theo status tương ứng.

Thay satisfy all bằng satisfy any để quan sát tác động của nhánh IP. Vì loopback được allow, request có thể được phép theo IP mà không cần auth service chấp thuận. Đây là minh họa trực tiếp cho sự khác nhau giữa AND và OR.

### 18.3. Kiểm tra internal endpoint

Thử gọi trực tiếp:

~~~bash
curl -i http://127.0.0.1:8080/_auth
~~~

Kết quả mong đợi: 404 do location có internal không phục vụ request trực tiếp từ client. Request này chỉ được gọi nội bộ qua auth_request.

## 19. Troubleshooting: lỗi kết hợp điều kiện truy cập

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Client nội bộ không cần password dù đã cấu hình Basic Auth | satisfy any cho phép nhánh IP là đủ | Đổi sang satisfy all nếu password bắt buộc. |
| User có password đúng vẫn bị 403 | IP không nằm allowlist trong satisfy all | Kiểm tra $remote_addr và CIDR. |
| Client ngoài mạng vẫn truy cập được | satisfy any và Basic Auth thành công, hoặc allow all | Kiểm tra từng nhánh access. |
| Mọi client đều bị 403 | deny all đứng trước allowlist hoặc IP thực tế khác dự kiến | Kiểm tra thứ tự rule và Real IP. |
| Allowlist hoạt động với một location nhưng không hoạt động ở location khác | Rule allow/deny ở location con thay bộ rule kế thừa | Dùng nginx -T và viết rõ rule tại location. |
| Basic Auth không xuất hiện | auth_basic off hoặc request vào location khác | Kiểm tra location matching và kế thừa. |
| Basic Auth luôn trả 401 | Sai credential, file không đọc được hoặc password hash không được hỗ trợ | Kiểm tra htpasswd và error log. |
| auth_request luôn trả 500 | Auth service không khả dụng hoặc trả status không hợp lệ | Kiểm tra subrequest, upstream status và timeout. |
| auth_request trả 401 nhưng muốn 403 | Auth service quyết định sai loại từ chối | Phân biệt chưa xác thực với đã xác thực nhưng không có quyền. |
| Auth service cho phép nhưng request vẫn 403 | satisfy all còn một nhánh access khác từ chối | Kiểm tra allow/deny và các module access khác. |
| IP allowlist cho phép sai người dùng | Nginx tin X-Forwarded-For từ nguồn không đáng tin | Thu hẹp set_real_ip_from và chặn direct access. |
| Nginx thấy IP load balancer thay vì client | Chưa cấu hình Real IP hoặc PROXY protocol đúng | Kiểm tra peer, real_ip_header và trusted proxy. |
| Client gửi X-Forwarded-For giả và được phép | Trusted proxy cấu hình quá rộng hoặc traffic bypass proxy | Chỉ tin proxy thực tế và giới hạn đường kết nối. |
| Request hợp lệ bị 429 | limit_req độc lập với satisfy | Kiểm tra rate limit zone và burst. |
| POST bị từ chối dù access checks đều pass | limit_except hoặc method policy chặn | Kiểm tra HTTP method và location. |
| Health check không truy cập được | Health endpoint kế thừa auth/access policy | Thiết kế ngoại lệ hẹp và kiểm tra không mở tài nguyên khác. |
| PURGE hoặc API quản trị bị truy cập ngoài ý muốn | Một nhánh satisfy any quá rộng | Rà soát mọi đường cấp quyền và log. |

### Quy trình chẩn đoán

1. Xác định server và location được chọn cho URI.
2. Xác định satisfy hiện tại là all hay any; nếu không khai báo thì mặc định all.
3. Liệt kê các module access thực sự được cấu hình ở location.
4. Kiểm tra allow/deny theo thứ tự và rule kế thừa.
5. Kiểm tra Basic Authentication và file user.
6. Nếu có auth_request, kiểm tra subrequest URI, status, header và timeout.
7. Kiểm tra địa chỉ client sau Real IP, không chỉ nhìn header X-Forwarded-For.
8. Đối chiếu các status 401, 403, 429, 500 và 502/504.
9. Kiểm tra limit_req, limit_conn và limit_except như các lớp độc lập.
10. Thử từng tổ hợp IP/credential/authorization để phát hiện nhánh any vô tình cấp quyền.
11. Không log password, cookie hoặc token.
12. Chạy nginx -t và nginx -T trước khi reload.

## 20. Checklist thiết kế chính sách satisfy

Trước khi triển khai:

- Viết policy bằng ngôn ngữ rõ ràng: yêu cầu tất cả điều kiện hay chỉ một điều kiện?
- Liệt kê từng module access sẽ tham gia quyết định.
- Chọn satisfy all nếu mọi điều kiện đều bắt buộc.
- Chọn satisfy any chỉ khi từng nhánh riêng lẻ thực sự đủ để cấp quyền.
- Đặt allow cụ thể trước deny tổng quát.
- Kiểm tra quy tắc kế thừa allow/deny ở location con.
- Xác nhận auth_basic không bị tắt ngoài dự kiến.
- Nếu dùng auth_request, quy định rõ 2xx, 401, 403 và lỗi dịch vụ.
- Chỉ tin IP/header từ proxy được xác minh.
- Dùng HTTPS cho Basic Authentication.
- Giới hạn quyền đọc file mật khẩu và secret.
- Kiểm tra các location internal redirect hoặc rewrite.
- Áp dụng limit_req/limit_conn và method policy riêng nếu cần.
- Kiểm thử mọi tổ hợp IP, credential và authorization.
- Theo dõi log 401/403/429 và lỗi auth service.
- Rà soát policy sau mỗi thay đổi location hoặc reverse proxy.

## 21. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Thiết kế chính sách AND

Một trang quản trị chỉ cho phép nhân viên trong VPN và phải đăng nhập bằng Basic Authentication. Viết cấu hình satisfy phù hợp. Giải thích kết quả khi IP đúng nhưng mật khẩu sai.

### Bài 2. Thiết kế chính sách OR

Một cổng hỗ trợ cho phép nhân viên ở mạng vận hành truy cập trực tiếp, còn đối tác bên ngoài phải đăng nhập. Viết cấu hình satisfy any và mô tả rủi ro khi mở rộng CIDR.

### Bài 3. Đọc bảng quyết định

Cho ba cơ chế: IP allowlist, Basic Authentication và auth_request. Lập bảng kết quả cho satisfy all và satisfy any với các tổ hợp pass/fail. Giải thích trường hợp auth_request trả 500.

### Bài 4. Sửa lỗi thứ tự allow/deny

Cấu hình sau không hoạt động như mong đợi:

~~~nginx
location /internal/ {
    deny all;
    allow 10.20.0.0/16;
}
~~~

Sửa thứ tự và giải thích vì sao rule đầu tiên khớp quyết định kết quả.

### Bài 5. Kết hợp auth_request

Một báo cáo chỉ được truy cập từ mạng công ty và auth service phải xác nhận user có role analyst. Viết cấu hình satisfy all, auth_request và internal authorization location.

### Bài 6. Phân tích satisfy any

Một location dùng satisfy any với allow 10.20.0.0/16, deny all và auth_basic. Một user nội bộ không gửi credential vẫn truy cập được. Giải thích đây có phải lỗi Nginx hay là hệ quả của policy.

### Bài 7. Real IP và trusted proxy

Nginx đứng sau hai load balancer. Hãy mô tả cách cấu hình set_real_ip_from, real_ip_header và real_ip_recursive. Vì sao không được tin mọi địa chỉ gửi X-Forwarded-For?

### Bài 8. Access control và rate limit

Một API chỉ cho user hợp lệ truy cập và tối đa 10 request/giây cho mỗi IP. Chỉ thị nào quyết định quyền truy cập? Chỉ thị nào giới hạn tốc độ? Vì sao satisfy không thay thế limit_req?

### Bài 9. Kế thừa location

Server có allow/deny ở cấp server. Một location con thêm một directive allow. Hãy giải thích vì sao bộ rule cấp server có thể không còn được kế thừa nguyên vẹn.

### Bài 10. Kiểm thử toàn diện

Thiết kế ma trận kiểm thử gồm IP nội bộ/ngoài mạng, Basic Auth hợp lệ/sai/thiếu và auth_request pass/401/403/500. Xác định status mong đợi và các trường hợp cần kiểm tra riêng.

### Câu hỏi tự kiểm tra

1. satisfy có những giá trị nào?
2. Giá trị mặc định của satisfy là gì?
3. satisfy all biểu diễn phép logic nào?
4. satisfy any biểu diễn phép logic nào?
5. Những module access nào được core Nginx liệt kê cho satisfy?
6. allow/deny được kiểm tra theo thứ tự nào?
7. Vì sao cần đặt deny all sau allowlist?
8. Điều gì xảy ra nếu satisfy any và IP allowlist pass nhưng Basic Auth fail?
9. Khi nào nên dùng satisfy all?
10. Khi nào satisfy any phù hợp?
11. auth_request trả 2xx có nghĩa gì?
12. auth_request trả 401 hoặc 403 có ý nghĩa gì?
13. Vì sao status khác 2xx/401/403 từ auth_request được xem là lỗi?
14. auth_request location nên dùng internal để làm gì?
15. auth_request_set có thể lấy thông tin nào từ subrequest?
16. Vì sao Basic Authentication cần HTTPS?
17. auth_basic off có thể gây tác động gì tới cấu hình kế thừa?
18. allow/deny được kế thừa như thế nào ở location con?
19. Vì sao phải giới hạn set_real_ip_from?
20. real_ip_header và real_ip_recursive có vai trò gì?
21. satisfy có điều khiển limit_req hoặc limit_conn không?
22. satisfy có thay thế limit_except không?
23. Vì sao cần thử cả client nội bộ và client ngoài mạng?
24. Nên log thông tin gì để chẩn đoán mà không làm lộ credential?

## 22. Kiến thức cần ghi nhớ

- **satisfy all** là mặc định và yêu cầu mọi cơ chế access được cấu hình đều cho phép request.
- **satisfy any** cho phép request khi ít nhất một cơ chế access được cấu hình chấp thuận.
- Các module access được core Nginx liệt kê gồm access (allow/deny), auth_basic, auth_request, auth_jwt và auth_oidc khi module/phiên bản hỗ trợ.
- allow/deny kiểm tra rule tuần tự tới rule khớp đầu tiên; với allowlist, đặt deny all ở cuối.
- satisfy any với IP allowlist và Basic Authentication có nghĩa client trong allowlist có thể vào mà không cần password.
- satisfy all phù hợp khi cần đồng thời IP và xác thực; satisfy any chỉ phù hợp khi từng nhánh là điều kiện đủ để cấp quyền.
- auth_request dùng subrequest: 2xx cho phép, 401/403 từ chối, status khác là lỗi.
- auth_request location nên được bảo vệ bằng internal; identity từ auth service phải được xác minh và ghi đè header client trước khi chuyển tới backend.
- allow/deny chỉ kế thừa từ cấp cha khi cấp hiện tại không khai báo allow hoặc deny.
- Basic Authentication cần HTTPS; không log Authorization hoặc mật khẩu.
- Khi đứng sau proxy, chỉ tin địa chỉ/header từ proxy được khai báo bằng set_real_ip_from.
- satisfy không thay thế rate limiting, giới hạn method, TLS policy hoặc authorization trong ứng dụng.
- Luôn kiểm thử từng nhánh pass/fail và các tổ hợp AND/OR trước khi đưa cấu hình lên production.

### Tài liệu chính thức để đối chiếu

- Nginx — Core module (satisfy): https://nginx.org/en/docs/http/ngx_http_core_module.html#satisfy
- Nginx — HTTP access module (allow/deny): https://nginx.org/en/docs/http/ngx_http_access_module.html
- Nginx — HTTP Basic Authentication module: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html
- Nginx — HTTP auth request module: https://nginx.org/en/docs/http/ngx_http_auth_request_module.html
- Nginx — HTTP Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Nginx — Building from sources (module build options): https://nginx.org/en/docs/configure.html

Các hostname, IP, CIDR, tài khoản, upstream và certificate trong ví dụ chỉ để minh họa. Trước production, kiểm tra module thực tế, location được chọn, địa chỉ client sau trusted proxy, chính sách all/any và mọi nhánh có thể cấp quyền.
