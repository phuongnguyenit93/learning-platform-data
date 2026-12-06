# Xác thực cơ bản bằng auth_basic và bảo vệ tệp mật khẩu

## 1. Khi nào cần HTTP Basic Authentication?

Trong chương **Kiểm soát truy cập** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, **location**, **upstream**, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

HTTP Basic Authentication yêu cầu client cung cấp username và password trước khi truy cập tài nguyên. Nginx kiểm tra thông tin này bằng module **ngx_http_auth_basic_module** và một tệp người dùng riêng. Cơ chế phù hợp với:

- Trang quản trị nội bộ hoặc dashboard vận hành có số lượng người dùng nhỏ.
- Môi trường staging, preview hoặc tài liệu kỹ thuật cần giới hạn người xem.
- Endpoint hỗ trợ hoặc báo cáo chỉ dành cho một nhóm nhân sự.
- Một lớp bảo vệ bổ sung trước khi request tới ứng dụng.

Basic Authentication dễ triển khai và được nhiều trình duyệt, curl, HTTP client hỗ trợ. Tuy nhiên, client gửi cặp username/password được mã hóa Base64 trong header Authorization. Base64 có thể giải mã ngược, vì vậy thông tin đăng nhập chỉ được bảo vệ khi truyền qua TLS/HTTPS. Không bật Basic Authentication trên HTTP công khai.

Sau bài này, bạn có thể:

1. Giải thích challenge/response của HTTP Basic Authentication.
2. Bật xác thực bằng **auth_basic** và **auth_basic_user_file**.
3. Tạo, thêm, đổi và xóa tài khoản trong password file.
4. Chọn định dạng password hash tương thích với Nginx.
5. Đặt password file ngoài document root và giới hạn quyền filesystem.
6. Áp dụng xác thực cho đúng virtual host hoặc location.
7. Hiểu kế thừa cấu hình và dùng **auth_basic off** có chủ đích.
8. Kết hợp Basic Authentication với allow/deny khi cần.
9. Phân biệt lỗi 401, 403 và lỗi đọc password file.
10. Thực hành kiểm thử bằng Nginx, htpasswd và curl.

## 2. Basic Authentication hoạt động như thế nào?

### 2.1. Challenge và Authorization header

Khi client truy cập tài nguyên được bảo vệ mà chưa gửi thông tin xác thực, Nginx trả:

- HTTP status **401 Unauthorized**.
- Header **WWW-Authenticate: Basic realm="..."**.

Client có thể hiển thị hộp thoại đăng nhập hoặc yêu cầu người dùng nhập username/password. Sau khi có thông tin, client tạo chuỗi username:password, mã hóa Base64 và gửi trong header:

```http
Authorization: Basic dXNlcjpwYXNzd29yZA==
```

Giá trị Base64 chỉ là cách biểu diễn dữ liệu, không phải mã hóa bảo mật. Người có thể đọc header cũng có thể giải mã để lấy username/password. TLS bảo vệ header trên đường truyền.

### 2.2. Luồng xác thực

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant P as Password file
    C->>N: GET /private/
    N-->>C: 401 + WWW-Authenticate
    C->>N: GET /private/ + Authorization: Basic ...
    N->>P: Tìm username và kiểm tra password hash
    alt Credentials hợp lệ
        P-->>N: Password khớp
        N-->>C: 200 OK + tài nguyên
    else Không hợp lệ
        P-->>N: Không tìm thấy hoặc password sai
        N-->>C: 401 Unauthorized
    end
```

Nginx xác thực trước khi trả tài nguyên của location. Nếu xác thực thành công, request tiếp tục qua các bước xử lý khác như phục vụ file tĩnh hoặc proxy tới upstream.

### 2.3. Realm là gì?

**Realm** là tên vùng bảo vệ được gửi trong challenge. Ví dụ:

```nginx
auth_basic "Staging - restricted access";
```

Trình duyệt có thể hiển thị tên này trong hộp thoại đăng nhập. Realm giúp client phân biệt các vùng xác thực; nó không phải username, password, tên role hay cơ chế phân quyền chi tiết.

### 2.4. Basic Authentication không thay thế authorization của ứng dụng

Basic Authentication trả lời câu hỏi “client có cung cấp thông tin đăng nhập hợp lệ không?”. Nó không tự biết người dùng được phép xem đơn hàng nào, sửa tài khoản nào hoặc thực hiện thao tác nghiệp vụ nào.

Nếu nhiều người dùng cần role, tenant, audit trail, đăng xuất tập trung, MFA hoặc thu hồi session theo chính sách, nên dùng cơ chế xác thực/ủy quyền ở ứng dụng hoặc identity provider. Basic Authentication của Nginx thích hợp với cổng bảo vệ đơn giản, không phải hệ thống quản lý danh tính đầy đủ.

## 3. Hai directive cốt lõi

### 3.1. auth_basic

Cú pháp:

```nginx
auth_basic string | off;
```

- **string**: bật HTTP Basic Authentication và dùng chuỗi đó làm realm.
- **off**: tắt Basic Authentication được kế thừa từ cấp cấu hình cha.

Directive có thể đặt trong context http, server, location và limit_except. Mặc định là off.

Ví dụ:

```nginx
location /reports/ {
    auth_basic "Private reports";
}
```

### 3.2. auth_basic_user_file

Cú pháp:

```nginx
auth_basic_user_file file;
```

Directive chỉ định tệp chứa username và password hash. Nó có thể đặt trong context http, server, location và limit_except.

Ví dụ:

```nginx
location /reports/ {
    auth_basic "Private reports";
    auth_basic_user_file /etc/nginx/auth/reports.htpasswd;
}
```

Tệp người dùng có định dạng mỗi dòng một tài khoản:

```text
# comment
alice:$6$salt$hashed-password
bob:$apr1$salt$hashed-password
```

Nginx đọc username, lấy hash tương ứng và kiểm tra password client gửi. Username không được chứa dấu hai chấm vì dấu này phân cách username và password hash. Tệp có thể có dòng comment bắt đầu bằng ký tự #.

### 3.3. Phải khai báo cả hai directive

**auth_basic** bật challenge; **auth_basic_user_file** cung cấp nguồn tài khoản để kiểm tra. Nếu chỉ bật auth_basic mà không có user file phù hợp, Nginx không có danh sách credentials để xác thực.

Không đặt password trực tiếp trong nginx.conf. Cấu hình chỉ nên chứa realm và đường dẫn tới file; password hash nằm trong file riêng có quyền truy cập hạn chế.

## 4. Tạo và quản lý password file

### 4.1. Chuẩn bị thư mục riêng

Đặt password file ngoài document root, chẳng hạn:

```text
/etc/nginx/
├── nginx.conf
├── conf.d/
└── auth/
    └── reports.htpasswd
```

Không đặt file trong /usr/share/nginx/html, /var/www/html hoặc bất kỳ thư mục nào có thể được phục vụ trực tiếp qua root/alias.

Tạo thư mục:

```bash
sudo install -d -o root -g www-data -m 0750 /etc/nginx/auth
```

Ví dụ giả định Nginx worker thuộc group www-data. Trên hệ thống khác, group có thể là nginx; xác định worker group thực tế trước khi đặt quyền.

### 4.2. Tạo user đầu tiên bằng htpasswd

htpasswd thuộc bộ công cụ Apache HTTP Server; trên Debian/Ubuntu thường có trong gói apache2-utils, trên một số hệ khác có trong httpd-tools.

Tạo password file mới và nhập mật khẩu tương tác:

```bash
sudo htpasswd -5 -c /etc/nginx/auth/reports.htpasswd alice
```

- **-c**: tạo file mới. Nếu file đã tồn tại, tùy chọn này sẽ ghi đè và cắt nội dung cũ.
- **-5**: tạo hash theo SHA-512 crypt().
- **alice**: username được thêm vào file.

Lệnh yêu cầu nhập và xác nhận password, không đưa password rõ vào command line.

Nginx hỗ trợ password được mã hóa bằng hàm hệ thống crypt(), định dạng Apache apr1 và một số định dạng RFC 2307. SHA-512 crypt() có thể dùng khi crypt() trên nền tảng hỗ trợ định dạng đó. Hãy kiểm tra trên đúng hệ điều hành và xác minh đăng nhập trong lab trước khi triển khai.

### 4.3. Thêm user mà không ghi đè file

Để thêm user thứ hai, bỏ tùy chọn -c:

```bash
sudo htpasswd -5 /etc/nginx/auth/reports.htpasswd bob
```

Nếu dùng -c lần nữa, file cũ sẽ bị ghi đè và các tài khoản hiện tại có thể mất. Đây là lỗi quản trị phổ biến khi thêm user.

### 4.4. Đổi password

Dùng lại username đã tồn tại:

```bash
sudo htpasswd -5 /etc/nginx/auth/reports.htpasswd alice
```

htpasswd sẽ cập nhật hash của user đó sau khi nhập password mới. Sau khi đổi, kiểm tra một lần đăng nhập thành công với password mới và xác nhận password cũ không còn được chấp nhận.

### 4.5. Xóa user

Dùng tùy chọn -D:

```bash
sudo htpasswd -D /etc/nginx/auth/reports.htpasswd bob
```

Sau khi xóa, user bob không còn bản ghi trong file. Hãy kiểm tra lại request của user đó và lưu audit change theo quy trình quản trị tài khoản.

### 4.6. Bảo vệ password file sau khi tạo

Đặt owner, group và mode:

```bash
sudo chown root:www-data /etc/nginx/auth/reports.htpasswd
sudo chmod 0640 /etc/nginx/auth/reports.htpasswd
sudo chmod 0750 /etc/nginx/auth
```

Mô hình này cho phép root quản lý file; worker thuộc group www-data chỉ đọc. Thư mục cha cho phép worker traverse. Nếu worker group khác, thay group cho đúng.

Kiểm tra:

```bash
namei -l /etc/nginx/auth/reports.htpasswd
stat /etc/nginx/auth/reports.htpasswd
```

Worker cần quyền đọc trên password file và quyền traverse trên từng thư mục cha. Không cấp 777 hoặc quyền ghi cho Nginx worker nếu chỉ cần xác thực.

### 4.7. Không đưa password vào command line

Không dùng:

```bash
htpasswd -b /etc/nginx/auth/reports.htpasswd alice MySecretPassword
```

Tùy chọn -b đặt password trực tiếp trên command line. Giá trị này có thể xuất hiện trong shell history, process listing, log công cụ hoặc bản ghi tự động hóa. Hãy dùng chế độ nhập tương tác hoặc luồng bí mật phù hợp.

## 5. Định dạng password hash Nginx hỗ trợ

### 5.1. Các định dạng được tài liệu Nginx liệt kê

Module ngx_http_auth_basic_module hỗ trợ:

| Nhóm | Định dạng | Ghi chú |
| --- | --- | --- |
| Hệ thống crypt() | Hash do hàm crypt() tạo | Có thể tạo bằng htpasswd hoặc openssl passwd; khả năng cụ thể phụ thuộc nền tảng |
| Apache apr1 | MD5-based Apache variant | Nginx hỗ trợ để tương thích, nhưng là định dạng cũ |
| RFC 2307 PLAIN | Password rõ | Không nên sử dụng |
| RFC 2307 SHA | SHA-1 không salt | Không nên sử dụng; dễ bị rainbow table |
| RFC 2307 SSHA | Salted SHA-1 | Có thể gặp trong dữ liệu LDAP cũ; không phải lựa chọn hash mới lý tưởng |

Không phải mọi định dạng mà một công cụ tạo password file hỗ trợ đều được Nginx hỗ trợ. Đặc biệt, không mặc định htpasswd -B (bcrypt) sẽ hoạt động với Nginx: bcrypt không nằm trong danh sách định dạng được module Nginx tài liệu hóa. Dùng định dạng crypt() tương thích đã kiểm chứng hoặc cơ chế xác thực khác nếu cần thuật toán password hashing mạnh hơn.

### 5.2. Tạo SHA-512 crypt

Trên hệ thống có htpasswd hỗ trợ -5:

```bash
htpasswd -5 -c /etc/nginx/auth/reports.htpasswd alice
```

Hoặc tạo hash bằng OpenSSL:

```bash
openssl passwd -6
```

OpenSSL sẽ yêu cầu password và in ra hash SHA-512-crypt. Có thể đưa hash vào bản ghi:

```text
alice:$6$salt$sha512-crypt-hash
```

Không dùng ví dụ hash giả này làm password thật. Đảm bảo crypt() trong môi trường Nginx hỗ trợ định dạng hash đã chọn và test xác thực thực tế.

### 5.3. APR1-MD5 và các định dạng cũ

Có thể tạo APR1 bằng:

```bash
htpasswd -m -c /etc/nginx/auth/legacy.htpasswd alice
```

Nginx hỗ trợ Apache MD5 variant (apr1), nhưng đây là thuật toán cũ. Chỉ dùng khi cần tương thích dữ liệu cũ hoặc môi trường đã được đánh giá; ưu tiên định dạng crypt() phù hợp với hệ thống mới.

Không dùng {PLAIN} hoặc {SHA} cho tài khoản mới. Tài liệu Nginx cảnh báo SHA ở đây là SHA-1 không salt và không phù hợp cho password mới.

### 5.4. Chọn thuật toán có kiểm chứng

Quy trình lựa chọn:

1. Xem định dạng được Nginx hỗ trợ trong tài liệu module.
2. Xem htpasswd/OpenSSL trên hệ thống tạo hash hỗ trợ tùy chọn nào.
3. Xác minh thư viện crypt() của hệ điều hành có thể kiểm tra định dạng đó.
4. Tạo một user thử nghiệm.
5. Kiểm tra đăng nhập đúng và sai trên Nginx lab.
6. Chỉ sau khi test mới dùng cùng định dạng cho tài khoản thật.

Không đổi toàn bộ password file sang một định dạng mới nếu chưa xác minh phiên bản Nginx, thư viện hệ thống và quá trình rollback.

## 6. Bảo vệ password file khỏi truy cập trái phép

### 6.1. Đặt ngoài web root

Password file chứa username và hash. Dù hash không phải password rõ, kẻ tấn công có thể tải file và thực hiện password guessing offline nếu file bị lộ.

Đặt file ngoài mọi đường dẫn được Nginx phục vụ. Ví dụ:

- Web content: /srv/www/site.
- Password file: /etc/nginx/auth/site.htpasswd.

Không đặt password file dưới /srv/www/site/.htpasswd rồi cho rằng dấu chấm đầu tên file tự động bảo vệ nó. Cấu hình static server có thể phục vụ file đó nếu không có rule chặn.

### 6.2. Quyền filesystem tối thiểu

Ví dụ:

| Thành phần | Owner/group | Mode | Mục đích |
| --- | --- | --- | --- |
| /etc/nginx/auth | root:www-data | 0750 | Root quản lý, worker được traverse |
| site.htpasswd | root:www-data | 0640 | Root ghi, worker chỉ đọc |
| nginx.conf | root:root hoặc group quản trị | 0640 | Worker không cần ghi cấu hình |

Nếu worker chạy dưới group nginx, dùng group đó thay cho www-data. Kiểm tra toàn bộ path bằng namei -l; chỉ mode của file cuối không đủ nếu thư mục cha không cho traverse.

### 6.3. Không mount password file vào nơi công khai

Trong container, mount file password dưới path riêng chỉ đọc nếu có thể. Ví dụ volume read-only:

```yaml
volumes:
  - ./secrets/site.htpasswd:/etc/nginx/auth/site.htpasswd:ro
```

Đảm bảo UID/GID trong container đọc được file. Không commit password file vào Git repository công khai, image layer hoặc artifact build. Quản lý file qua secret store hoặc quy trình phân phối bí mật của môi trường.

### 6.4. Backup và rotation

Password file là dữ liệu xác thực. Bảo vệ backup tương đương file gốc:

- Giới hạn ai được đọc backup.
- Mã hóa nơi lưu backup nếu chính sách yêu cầu.
- Không đính kèm file vào ticket/log không kiểm soát.
- Khi user rời nhóm, xóa hoặc đổi credentials kịp thời.
- Dùng password riêng cho từng người, tránh tài khoản dùng chung.
- Lưu dấu vết thay đổi tài khoản mà không ghi password rõ.

Nếu password file bị lộ, thay password cho các tài khoản trong file và điều tra nơi file có thể đã bị sao chép.

## 7. Áp dụng xác thực theo phạm vi

### 7.1. Bảo vệ một location

Ví dụ chỉ bảo vệ /internal/:

```nginx
server {
    listen 443 ssl;
    server_name docs.example.test;

    ssl_certificate     /etc/nginx/tls/docs/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/docs/privkey.pem;

    location / {
        root /srv/www/docs;
        index index.html;
    }

    location ^~ /internal/ {
        root /srv/www/docs;

        auth_basic "Internal documentation";
        auth_basic_user_file /etc/nginx/auth/docs.htpasswd;
    }
}
```

Request / không yêu cầu Basic Authentication; request dưới /internal/ yêu cầu credentials. Hãy kiểm tra các nested location, regex location và internal redirect để chắc chắn tài nguyên nhạy cảm không bị phục vụ qua một location khác không có auth.

### 7.2. Bảo vệ toàn bộ virtual host

Đặt hai directive ở cấp server:

```nginx
server {
    listen 443 ssl;
    server_name staging.example.test;

    auth_basic "Staging site";
    auth_basic_user_file /etc/nginx/auth/staging.htpasswd;

    location / {
        root /srv/www/staging;
        index index.html;
    }
}
```

Các location con kế thừa cấu hình xác thực nếu không định nghĩa lại directive tương ứng. Cách này phù hợp khi toàn bộ virtual host là môi trường riêng tư.

### 7.3. Tắt xác thực được kế thừa bằng auth_basic off

Giả sử toàn bộ server cần đăng nhập nhưng health check phải công khai:

```nginx
server {
    listen 443 ssl;
    server_name staging.example.test;

    auth_basic "Staging site";
    auth_basic_user_file /etc/nginx/auth/staging.htpasswd;

    location = /health {
        auth_basic off;
        return 200 "ok\n";
    }

    location / {
        root /srv/www/staging;
        index index.html;
    }
}
```

auth_basic off hủy hiệu lực auth_basic được kế thừa từ cấp cha. Chỉ dùng cho endpoint thực sự được phép công khai; health endpoint không nên trả thông tin nội bộ, biến môi trường hoặc trạng thái nhạy cảm.

### 7.4. Kế thừa directive

Các directive auth được kế thừa từ cấp cấu hình cha khi cấp hiện tại không định nghĩa lại directive tương ứng. Khi thêm auth_basic ở location con, hãy kiểm tra auth_basic_user_file có đang kế thừa đúng file mong muốn hay không.

Để tránh nhầm lẫn, khai báo rõ cặp directive ở location có chính sách riêng:

```nginx
location /admin/ {
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

Dùng nginx -T để xem cấu hình đã được include và xác minh location thực tế trước khi triển khai.

## 8. Kết hợp Basic Authentication với giới hạn địa chỉ IP

### 8.1. satisfy all

Có thể yêu cầu cả địa chỉ IP hợp lệ và password đúng:

```nginx
location /admin/ {
    satisfy all;

    allow 192.0.2.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

Với satisfy all, các cơ chế kiểm soát truy cập liên quan đều phải cho phép request. Client cần đến từ dải IP được phép và cung cấp credentials hợp lệ.

### 8.2. satisfy any

Nếu dùng:

```nginx
location /admin/ {
    satisfy any;

    allow 192.0.2.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

Request có thể được cho phép nếu một trong các cơ chế cho phép. Với cấu hình này, IP trong dải allow có thể truy cập mà không cần password; người ngoài dải cần vượt qua Basic Authentication. Chỉ dùng khi đây là chính sách mong muốn.

### 8.3. Thứ tự allow và deny

Các rule allow/deny được xét theo thứ tự. Đặt dải cho phép trước rule deny all:

```nginx
allow 192.0.2.0/24;
allow 198.51.100.10;
deny all;
```

Không nhầm satisfy any với “bắt buộc cả hai yếu tố”. Nếu yêu cầu vừa IP đúng vừa password đúng, dùng satisfy all và kiểm thử từ cả hai mạng được phép/từ chối.

## 9. Basic Authentication và reverse proxy

### 9.1. Bảo vệ route trước khi proxy tới upstream

Có thể yêu cầu đăng nhập trước khi chuyển request tới backend:

```nginx
upstream reports_backend {
    server 127.0.0.1:9000;
}

server {
    listen 443 ssl;
    server_name reports.example.test;

    location /reports/ {
        auth_basic "Reports";
        auth_basic_user_file /etc/nginx/auth/reports.htpasswd;

        proxy_pass http://reports_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Nginx xác thực request trước khi chuyển tiếp. Nếu backend cũng cần biết user đã xác thực, thiết kế header identity riêng một cách có kiểm soát. Không chuyển nguyên header Authorization tới backend nếu không cần; Basic credentials có thể bị log hoặc xử lý ngoài dự kiến ở ứng dụng.

### 9.2. Không tin header identity do client tự gửi

Nếu Nginx tự thêm header user đã xác thực, trước khi gửi upstream cần ghi đè giá trị client cung cấp. Ví dụ:

```nginx
proxy_set_header X-Authenticated-User $remote_user;
```

$remote_user chứa username đã được xác thực bằng HTTP Basic. Backend chỉ nên tin header này khi request đến từ Nginx qua một đường mạng được kiểm soát và không thể truy cập trực tiếp từ client bên ngoài. Nếu backend có thể được gọi trực tiếp, phải có cơ chế xác thực riêng hoặc giới hạn network phù hợp.

### 9.3. Không cache chung response được bảo vệ

Response từ route xác thực có thể phụ thuộc username hoặc quyền người dùng. Không bật shared proxy_cache theo URL chung nếu response khác nhau theo danh tính.

Nếu buộc phải cache, phải thiết kế cache key và điều kiện bypass/no-cache dựa trên identity, đồng thời chứng minh không thể phát response của user này cho user khác. Với trang admin hoặc báo cáo cá nhân, cách an toàn đơn giản là không cache dùng chung.

### 9.4. TLS phải bảo vệ toàn bộ chặng mang credentials

Nếu TLS kết thúc ở load balancer phía trước Nginx, header Basic được gửi tiếp tới Nginx qua hop nội bộ. Hãy bảo vệ hop này bằng TLS hoặc một network segment được kiểm soát theo threat model. Không giả định “đã có HTTPS ở browser” nghĩa là mọi chặng nội bộ đều được mã hóa.

## 10. Kiểm thử bằng curl và trình duyệt

### 10.1. Request chưa xác thực

```bash
curl -i https://staging.example.test/internal/
```

Kỳ vọng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Staging site"
```

### 10.2. Đăng nhập bằng curl

Dùng tùy chọn -u chỉ với username để curl yêu cầu password tương tác:

```bash
curl -i -u alice https://staging.example.test/internal/
```

Không đặt password trực tiếp trong lệnh hoặc script nếu không có cơ chế secret handling phù hợp.

### 10.3. Kiểm tra credentials sai

Nhập password sai:

```bash
curl -i -u alice https://staging.example.test/internal/
```

Kỳ vọng 401 Unauthorized. Đảm bảo không có response private được trả khi credentials sai.

### 10.4. Kiểm tra một location công khai

Nếu server có /health được cấu hình auth_basic off:

```bash
curl -i https://staging.example.test/health
```

Kỳ vọng endpoint trả trạng thái công khai theo thiết kế mà không yêu cầu đăng nhập.

### 10.5. Kiểm tra bằng trình duyệt

Truy cập URL được bảo vệ qua HTTPS. Trình duyệt có thể hiển thị hộp thoại username/password khi nhận challenge. Sau khi đăng nhập, trình duyệt thường giữ credentials trong phạm vi protection space và gửi lại cho các request thuộc vùng đó.

Để kiểm tra thu hồi quyền, đóng phiên/trình duyệt hoặc dùng một client mới; đừng dựa vào hộp thoại đang mở để kết luận password cũ vẫn hợp lệ.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Luôn nhận 401 dù nhập đúng | Hash không tương thích, username sai, file không được đọc đúng | Kiểm tra định dạng hash, user record và error log |
| 401 ngay cả khi chưa nhập password | Request đi vào location được bảo vệ | Kiểm tra auth_basic kế thừa từ server/http |
| Không thấy hộp thoại đăng nhập | Client không xử lý challenge hoặc proxy làm mất header | Kiểm tra WWW-Authenticate trong response |
| Nginx báo lỗi mở password file | Sai path, worker không có quyền đọc hoặc thiếu quyền traverse thư mục cha | namei -l, stat, error log |
| Thêm user nhưng user cũ biến mất | Đã dùng htpasswd -c khi file đã tồn tại | Khôi phục backup và thêm user không dùng -c |
| File password bị tải qua URL | File nằm trong document root hoặc alias công khai | Di chuyển file ngoài web root và kiểm tra URI |
| User IP allow không cần password | satisfy any đang cho phép một điều kiện là đủ | Xem satisfy; dùng all nếu cần cả hai |
| User đúng nhưng bị 403 | Một access rule khác hoặc quyền filesystem từ chối | Kiểm tra allow/deny, satisfy, error log |
| Đổi hash nhưng login không hoạt động | Định dạng hash không được Nginx hỗ trợ hoặc crypt() khác nền tảng | Tạo user thử và xác minh trên đúng máy |
| Backend nhận Basic credentials ngoài ý muốn | Header Authorization được proxy tiếp | Kiểm tra proxy_set_header và log/backend |
| Response user này xuất hiện với user khác | Shared cache key không phân biệt identity hoặc response bị cache sai | Tắt shared cache hoặc thiết kế bypass/no-cache an toàn |

### 11.1. Kiểm tra cấu hình đã nạp

```bash
sudo nginx -t
sudo nginx -T
```

nginx -T có thể in cả cấu hình nhạy cảm; chỉ lưu/chia sẻ phần liên quan và che thông tin nội bộ trước khi gửi cho người khác.

### 11.2. Kiểm tra quyền password file

```bash
namei -l /etc/nginx/auth/reports.htpasswd
stat /etc/nginx/auth/reports.htpasswd
```

Đảm bảo worker có quyền traverse tất cả thư mục cha và đọc file. Nếu vừa thay owner/group, kiểm tra process worker và supplementary groups thực tế.

### 11.3. Phân biệt 401 và 403

- **401 Unauthorized**: thiếu credentials hoặc username/password không hợp lệ; response thường có WWW-Authenticate.
- **403 Forbidden**: request bị từ chối bởi một policy khác sau khi xác thực hoặc do quyền truy cập tài nguyên.

Không sửa 403 bằng cách thay password hash nếu nguyên nhân là IP rule, filesystem permission hoặc policy khác.

## 12. Lab: bảo vệ thư mục tĩnh bằng auth_basic

Lab chạy một Nginx instance độc lập trên loopback. Một thư mục /private/ yêu cầu Basic Authentication; password file nằm ngoài thư mục web. Chỉ dùng HTTP loopback trong lab. Mọi môi trường truy cập qua mạng thật phải dùng HTTPS.

### 12.1. Tạo cấu trúc lab

```bash
mkdir -p /tmp/nginx-auth-lab/www/private
mkdir -p /tmp/nginx-auth-lab/auth
printf 'This report is protected.\n' > /tmp/nginx-auth-lab/www/private/index.html
```

Ví dụ dưới đây giả định worker user/group là www-data:

```bash
sudo chown -R root:www-data /tmp/nginx-auth-lab/www
sudo find /tmp/nginx-auth-lab/www -type d -exec chmod 0750 {} \;
sudo find /tmp/nginx-auth-lab/www -type f -exec chmod 0640 {} \;
sudo chown root:www-data /tmp/nginx-auth-lab/auth
sudo chmod 0750 /tmp/nginx-auth-lab/auth
```

Nếu worker chạy bằng nginx, thay group cho phù hợp. Master process cần quyền đọc cấu hình; worker cần quyền đọc web file và password file.

### 12.2. Tạo password file

Tạo user alice bằng SHA-512 crypt():

```bash
sudo htpasswd -5 -c /tmp/nginx-auth-lab/auth/users.htpasswd alice
sudo chown root:www-data /tmp/nginx-auth-lab/auth/users.htpasswd
sudo chmod 0640 /tmp/nginx-auth-lab/auth/users.htpasswd
```

Nhập password tương tác. Nếu máy lab chưa cài htpasswd, cài gói công cụ phù hợp với distribution hoặc dùng openssl passwd -6 để tạo hash rồi ghi bản ghi username:hash vào file. Xác minh Nginx và thư viện crypt() của hệ thống hỗ trợ định dạng đã chọn.

### 12.3. Cấu hình Nginx lab

Tạo file /tmp/nginx-auth-lab.conf:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-auth-lab.pid;
error_log /tmp/nginx-auth-lab-error.log info;

events {
    worker_connections 128;
}

http {
    access_log /tmp/nginx-auth-lab-access.log;

    server {
        listen 127.0.0.1:18087;
        server_name localhost;

        location = /health {
            auth_basic off;
            return 200 "ok\n";
        }

        location /private/ {
            alias /tmp/nginx-auth-lab/www/private/;
            index index.html;

            auth_basic "Private lab";
            auth_basic_user_file /tmp/nginx-auth-lab/auth/users.htpasswd;
        }
    }
}
```

Cấu hình là một instance độc lập cấp main. Nếu worker user không phải www-data, thay directive user và group sở hữu các thư mục. Không dán nguyên khối events/http vào Nginx production đang chạy.

### 12.4. Kiểm tra và khởi động

```bash
sudo nginx -t -c /tmp/nginx-auth-lab.conf
sudo nginx -c /tmp/nginx-auth-lab.conf
```

Kết quả mong đợi là syntax is ok và test is successful.

### 12.5. Request không có credentials

```bash
curl -i http://127.0.0.1:18087/private/
```

Kỳ vọng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Private lab"
```

### 12.6. Request với credentials đúng

```bash
curl -i -u alice http://127.0.0.1:18087/private/
```

Curl sẽ yêu cầu nhập password. Kỳ vọng 200 OK và body This report is protected.

### 12.7. Request với credentials sai

Thử nhập password sai:

```bash
curl -i -u alice http://127.0.0.1:18087/private/
```

Kỳ vọng 401 Unauthorized; nội dung file không được trả về.

### 12.8. Kiểm tra endpoint công khai

```bash
curl -i http://127.0.0.1:18087/health
```

Kỳ vọng 200 OK mà không cần credentials. Endpoint này minh họa auth_basic off tại location con.

### 12.9. Kiểm tra password file không nằm trong web root

Password file nằm ở /tmp/nginx-auth-lab/auth/, còn web content ở /tmp/nginx-auth-lab/www/private/. Hai cây thư mục độc lập. Kiểm tra cấu hình không có root hoặc alias nào trỏ tới thư mục auth.

### 12.10. Dừng instance lab

```bash
sudo nginx -s quit -c /tmp/nginx-auth-lab.conf
```

Dừng sau khi Nginx đã hoàn tất xử lý connection. Chỉ dọn /tmp/nginx-auth-lab sau khi xác minh đó là dữ liệu lab và không còn process sử dụng.

## 13. Bài tập thực hành

### Bài tập A — Đọc challenge

Một request không có Authorization nhận 401 và WWW-Authenticate: Basic realm="Internal".

**Câu hỏi:** Nginx đang yêu cầu client làm gì?

**Đáp án:** Client cần cung cấp username/password cho protection space có realm Internal, rồi gửi lại request với header Authorization: Basic ....

### Bài tập B — Base64 có bảo vệ password không?

Một nhóm vận hành cho rằng header Authorization: Basic ... an toàn vì chuỗi đã được Base64.

**Đáp án:** Không. Base64 là encoding có thể giải mã ngược. Phải dùng HTTPS/TLS để bảo vệ credentials trên đường truyền.

### Bài tập C — Thêm user mới

File đã có user alice. Lệnh nào thêm bob mà không xóa tài khoản hiện tại?

**Đáp án:**

```bash
htpasswd -5 /etc/nginx/auth/reports.htpasswd bob
```

Không dùng -c khi file đã tồn tại.

### Bài tập D — Vì sao bcrypt không đăng nhập được?

File được tạo bằng htpasswd -B, nhưng Nginx không xác thực thành công.

**Đáp án:** htpasswd -B tạo bcrypt. bcrypt không nằm trong danh sách định dạng được module auth_basic tài liệu hóa. Chọn định dạng Nginx hỗ trợ như crypt() phù hợp với hệ thống hoặc APR1 khi cần tương thích cũ, rồi test lại.

### Bài tập E — User đúng nhưng vẫn bị 403

Basic Authentication đã thành công, nhưng IP của client không thuộc allow list và location dùng satisfy all.

**Đáp án:** Request vẫn bị từ chối vì phải đồng thời thỏa mãn IP rule và password. Kiểm tra dải allow/deny hoặc chính sách satisfy.

### Bài tập F — Vì sao worker không đọc được password file?

File mode 0640, owner root:nginx, nhưng worker chạy dưới group www-data.

**Đáp án:** Worker không thuộc group có quyền đọc file. Cần cấp quyền qua group hoặc ACL phù hợp, đồng thời bảo đảm quyền traverse trên thư mục cha. Không mở quyền ghi hoặc dùng 777.

### Bài tập G — Có nên cache route được bảo vệ?

Một location dùng Basic Authentication và proxy_cache chung theo URL. Hai user đăng nhập khác nhau có thể nhận nội dung cá nhân hóa.

**Đáp án:** Không nên dùng shared cache theo URL chung. Tắt cache dùng chung hoặc thiết kế cache key/bypass/no-cache bảo đảm phân biệt identity và không thể phát response của user này cho user khác.

## 14. Checklist triển khai auth_basic

- [ ] Đã xác định chính xác virtual host/location cần bảo vệ.
- [ ] auth_basic có realm dễ nhận biết và không chứa thông tin nhạy cảm.
- [ ] auth_basic_user_file trỏ tới đúng password file.
- [ ] Password file nằm ngoài document root và mọi đường dẫn có thể phục vụ qua root/alias.
- [ ] Định dạng password hash nằm trong danh sách Nginx hỗ trợ và đã test trên đúng hệ thống.
- [ ] Không dùng {PLAIN} hoặc {SHA} cho password mới.
- [ ] Không giả định htpasswd -B bcrypt tương thích với Nginx.
- [ ] htpasswd -c chỉ dùng khi tạo file mới; thêm user không dùng -c.
- [ ] Password không xuất hiện trong command line, shell history hoặc log.
- [ ] Password file thuộc owner/group phù hợp; worker chỉ có quyền đọc.
- [ ] Các thư mục cha cho worker quyền traverse, không có quyền ghi thừa.
- [ ] Password file và backup được bảo vệ như dữ liệu xác thực.
- [ ] HTTPS bảo vệ toàn bộ chặng truyền credentials.
- [ ] auth_basic off chỉ áp dụng cho endpoint thực sự được phép công khai.
- [ ] satisfy all/any phản ánh đúng chính sách IP và password.
- [ ] Backend không tin header identity do client tự gửi.
- [ ] Không cache chung response cá nhân hóa theo URL mà bỏ qua identity.
- [ ] Đã thử credentials đúng, sai, user bị xóa và endpoint công khai.
- [ ] Đã kiểm tra 401, 403, WWW-Authenticate và error log.
- [ ] Đã chạy nginx -t trước reload và kiểm tra request sau triển khai.

## 15. Tài liệu tham khảo

- [NGINX ngx_http_auth_basic_module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html) — directive auth_basic, auth_basic_user_file, context và password formats.
- [Apache htpasswd](https://httpd.apache.org/docs/current/en/programs/htpasswd.html) — tạo, thêm, đổi, xóa user; tùy chọn SHA-512 crypt() và lưu ý không đưa password lên command line.
- [RFC 7617 — The Basic HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617) — định dạng Basic credentials, Base64 và yêu cầu bảo vệ bằng TLS.
- [NGINX ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html) — allow, deny và cách kết hợp với satisfy.

---

### Ghi nhớ

auth_basic bật challenge HTTP Basic và xác định realm; auth_basic_user_file trỏ tới danh sách username cùng password hash. Nginx kiểm tra credentials trước khi cho request tiếp tục. Khi tạo hoặc cập nhật file, dùng htpasswd tương tác, tránh -b và chỉ dùng -c khi tạo mới.

Basic Authentication gửi credentials bằng Base64, không phải mã hóa; HTTPS là bắt buộc trên mạng thật. Password file phải nằm ngoài web root, có quyền filesystem tối thiểu và dùng định dạng hash mà Nginx hỗ trợ. Kiểm thử cả 401, 403, quyền đọc file, kế thừa auth_basic và các endpoint được miễn xác thực trước khi triển khai.
