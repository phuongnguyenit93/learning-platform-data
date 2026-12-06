# Cấu hình Host gửi tới ứng dụng và ảnh hưởng đến virtual host upstream

## 1. Bối cảnh và mục tiêu

Nginx làm **reverse proxy** tạo ra hai chặng HTTP có thể mang **hai giá trị Host khác nhau**:

1. **Client → Nginx:** trình duyệt truy cập `shop.example.test`, Nginx chọn virtual host công khai.
2. **Nginx → backend:** Nginx kết nối đến `10.0.0.11:9000` hoặc `upstream app_pool` và gửi một request HTTP mới; Host của request này được quyết định bởi cấu hình proxy.

Nếu backend vận hành nhiều virtual host chung IP:port, Host gửi từ Nginx có thể quyết định website/tenant nào được chọn. Cấu hình sai thường biểu hiện thành 404, redirect tới tên miền nội bộ hoặc phản hồi từ default site dù kết nối đến đúng backend.

Bài thuộc chương **Reverse proxy**, mô-đun **NETWORK_PROXY_NGINX**. Người học dùng kiến thức này khi làm web server, virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS, đồng thời liên hệ cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước ứng dụng.

Sau bài học, người học có thể:

- Phân biệt Host client gửi và Host upstream nhận; dự đoán virtual host được chọn ở từng tầng.
- Phân biệt `$host`, `$http_host`, `$proxy_host`, `$server_name`.
- Chọn cách gửi Host công khai, Host cố định của backend hoặc để mặc định.
- Hiểu vì sao HTTP Host, TLS SNI và tên chứng chỉ HTTPS backend cần được thiết kế cùng nhau.
- Kiểm tra header thực nhận, phát hiện lỗi kế thừa `proxy_set_header` và đánh giá ảnh hưởng đến redirect, cache, tenant và bảo mật.

## 2. Hai lần chọn virtual host trên một request

Một request đến frontend:

~~~http
GET /products/42 HTTP/1.1
Host: shop.example.test
~~~

Cấu hình Nginx:

~~~nginx
upstream app_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 80;
    server_name shop.example.test;

    location / {
        proxy_pass http://app_pool;
    }
}
~~~

Cây xử lý:

~~~text
Client
Host: shop.example.test
       │
       ▼
Nginx public :80
server_name shop.example.test
       │
       │ proxy_pass http://app_pool
       │ Host gửi upstream là giá trị nào?
       ▼
10.0.0.11:9000 hoặc 10.0.0.12:9000
       │
       ├─ Host: app.internal.test    → app chính
       ├─ Host: admin.internal.test  → app quản trị
       └─ Host khác                 → default virtual host
~~~

**Hostname dùng để chọn `server` ở Nginx public không được tự động dùng lại làm Host của request upstream.** Nếu backend chỉ nhận `app.internal.test`, request chứa `Host: app_pool` hoặc `Host: shop.example.test` có thể rơi vào site mặc định của backend.

Địa chỉ kết nối TCP và giá trị Host là hai phần khác nhau. Nginx có thể kết nối tới `10.0.0.11:9000` nhưng gửi `Host: app.internal.test`. Backend dùng IP/port để nhận kết nối và có thể dùng Host để quyết định virtual host.

### 2.1. Host mặc định của Nginx proxy

Khi không ghi đè, HTTP proxy module dùng các giá trị mặc định tương đương:

~~~nginx
proxy_set_header Host $proxy_host;
proxy_set_header Connection close;
~~~

`$proxy_host` là tên và port từ đích được khai báo trong `proxy_pass`. Với `proxy_pass http://app_pool;`, tên Host mặc định là `app_pool`; Nginx **không mặc nhiên thay thành IP của thành viên vừa được chọn**.

| Bước | Giá trị trong ví dụ |
|---|---|
| Host client gửi | `shop.example.test` |
| Virtual host Nginx public | `shop.example.test` |
| Backend thực được chọn | `10.0.0.11:9000` |
| Host proxy mặc định | `app_pool` |
| Virtual host backend mong đợi | `app.internal.test` |

Vì vậy, đổi `proxy_pass` từ một hostname sang tên upstream group có thể làm thay đổi Host **ngay cả khi IP backend không đổi**.

### 2.2. HTTP/2 và gRPC

Trong HTTP/1.1, Host là trường header bắt buộc trong request thông thường. HTTP/2 dùng thông tin authority (thường qua pseudo-header `:authority`). Nginx xử lý request theo giao thức và module tương ứng; điều quan trọng về mặt kiến trúc vẫn là: **tên dịch vụ mà backend nhận có thể khác tên dịch vụ mà client truy cập**. Với gRPC, dùng `grpc_pass` và `grpc_set_header` theo module gRPC, không sao chép máy móc `proxy_set_header`.

## 3. Các biến $host, $http_host, $proxy_host và $server_name

| Biến | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| `$http_host` | Giá trị Host header nhận từ request | Có thể chứa port, có thể rỗng nếu không có Host; chịu ảnh hưởng dữ liệu client |
| `$host` | Tên host Nginx xác định theo thứ tự: request line, Host header, rồi tên server được chọn | Có fallback; thông thường không mang phần port như `$http_host` |
| `$proxy_host` | Tên/port của đích trong `proxy_pass` | Có thể là hostname backend hoặc tên nhóm upstream |
| `$server_name` | Tên chính của virtual host Nginx đã chọn | Không phải tên virtual host mà backend nhất thiết phải phục vụ |

Ví dụ request:

~~~http
GET /items HTTP/1.1
Host: shop.example.test:8080
~~~

Nginx đang xử lý khối `server_name shop.example.test;` và `proxy_pass http://app_pool;` thì các giá trị thường là:

~~~text
$http_host   = shop.example.test:8080
$host        = shop.example.test
$server_name = shop.example.test
$proxy_host  = app_pool
~~~

Nếu `proxy_pass http://127.0.0.1:9000;` thì `$proxy_host` đại diện cho `127.0.0.1:9000`. Host và `$server_name` thường tình cờ giống nhau trên site đơn giản, nhưng chúng phục vụ mục đích khác nhau.

**Port công khai:** Nếu ứng dụng dựa vào Host để tạo URL có port `:8080`, `proxy_set_header Host $host;` có thể làm mất phần port. `$http_host` có thể giữ port, nhưng cần chính sách cho Host mà client được phép gửi, tránh chuyển nguyên giá trị chưa được kiểm soát. Khi biết public origin cố định, cấu hình ứng dụng hoặc proxy dùng origin đó rõ ràng hơn.

**Host bị thiếu:** `$http_host` có thể rỗng; Nginx có thể không chuyển header Host nếu `proxy_set_header` đánh giá thành chuỗi rỗng. `$host` có fallback về server name, nhưng một HTTP/1.1 request Host không hợp lệ có thể bị Nginx từ chối trước khi proxy.

## 4. Ba chiến lược gửi Host đến backend

### 4.1. Giữ Host công khai bằng $host

~~~nginx
location / {
    proxy_pass http://app_pool;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Với client `Host: shop.example.test`, backend nhận `Host: shop.example.test`. Cách này đúng khi backend đã cấu hình virtual host đó, hoặc ứng dụng đa tenant dùng hostname công khai làm một phần lựa chọn tenant.

Nếu backend chỉ nhận `app.internal.test`, kết quả có thể là 404. Vì vậy câu hỏi đầu tiên khi chọn `$host` là: **backend có thực sự phục vụ host công khai này không?**

### 4.2. Dùng Host nội bộ cố định

~~~nginx
location / {
    proxy_pass http://app_pool;

    proxy_set_header Host app.internal.test;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
~~~

Backend nhận hai thông tin khác nhau:

~~~http
Host: app.internal.test
X-Forwarded-Host: shop.example.test
X-Forwarded-Proto: http
~~~

- **Host nội bộ** giúp chọn virtual host đúng.
- **X-Forwarded-Host** cho ứng dụng biết hostname công khai, nếu ứng dụng được cấu hình chỉ tin header từ proxy đáng tin cậy.
- **X-Forwarded-Proto** cho biết giao thức mà Nginx trực tiếp nhìn thấy. Nếu Nginx đứng sau CDN kết thúc TLS và nhận HTTP nội bộ, giá trị `$scheme` có thể là `http` dù browser dùng HTTPS.

Cần tránh để backend tin các header forwarded do client bất kỳ tự gửi trực tiếp. Chỉ dùng chúng trong mô hình proxy tin cậy có ranh giới mạng rõ ràng.

### 4.3. Giữ Host mặc định bằng $proxy_host

Nếu backend phục vụ hostname dùng trong `proxy_pass`, có thể không cần ghi đè Host:

~~~nginx
location / {
    proxy_pass http://app.internal.test;
}
~~~

Ở đây `$proxy_host` phù hợp với hostname của backend. Nhưng nếu chuyển thành `proxy_pass http://app_pool;`, Host mặc định thay thành `app_pool`. Điều này không phù hợp nếu backend không có virtual host tên như vậy.

### 4.4. Chuyển Host raw bằng $http_host khi thật sự cần

~~~nginx
proxy_set_header Host $http_host;
~~~

Giá trị này có thể giữ port công khai hoặc cách client biểu diễn Host, nhưng cũng có thể trống và phụ thuộc dữ liệu không đáng tin từ bên ngoài. Không dùng giá trị raw để quyết định tenant, sinh link reset mật khẩu hoặc tạo redirect mà chưa kiểm tra hostname được cho phép.

### 4.5. Bảng lựa chọn

| Nhu cầu | Host upstream gợi ý | Điều kiện cần kiểm tra |
|---|---|---|
| Backend phục vụ các hostname công khai | `$host` | Allowlist hostname, cấu hình tenant và public URL |
| Backend chỉ có một virtual host nội bộ | `app.internal.test` cố định | Cấu hình public origin/forwarded headers tin cậy |
| Backend sử dụng đúng hostname trong proxy_pass | `$proxy_host` | Đổi tên upstream group có thể đổi Host |
| Cần giữ port công khai | Giá trị authority được kiểm chứng | Đừng tin chuỗi Host raw từ client tùy ý |
| Nhiều tenant và cache chung | Host public đã được xác thực | Tách tenant và cache key, kiểm soát auth |

## 5. Thực hành: hai virtual host trên cùng backend

Một cách kiểm chứng đơn giản là dùng chính Nginx làm frontend trên cổng 8080 và làm backend mô phỏng trên cổng 9000. Tệp sau **độc lập** và phù hợp cho lab, không chèn nguyên khối vào một `http` đã tồn tại:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_pool {
        server 127.0.0.1:9000;
    }

    # Backend: virtual host mặc định.
    server {
        listen 9000 default_server;
        server_name _;
        return 404 "backend-default-vhost\n";
    }

    # Backend: virtual host ứng dụng chính.
    server {
        listen 9000;
        server_name app.internal.test;

        add_header X-Demo-Vhost "app.internal.test" always;
        add_header X-Demo-Host "$http_host" always;

        location / {
            return 200 "backend-selected\n";
        }
    }

    # Frontend: từ chối hostname không được cấu hình.
    server {
        listen 8080 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 8080;
        server_name shop.example.test;

        location / {
            proxy_pass http://app_pool;
            proxy_set_header Host app.internal.test;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
~~~

Cấu hình này chỉ nhằm minh họa HTTP trên các cổng lab. `return 444` là mã riêng của Nginx để đóng kết nối. Tên `_` không phải wildcard; **`default_server`** mới quyết định virtual host mặc định trên listener tương ứng.

Trước tiên, gửi request thẳng tới backend:

~~~bash
curl -i -H 'Host: app.internal.test' \
  http://127.0.0.1:9000/products/42

curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:9000/products/42
~~~

Dự kiến: request đầu được backend chọn `app.internal.test`, trả `200` và header `X-Demo-Vhost`; request thứ hai vào default backend và trả `404`. **IP và port giống nhau, chỉ Host khác nhau.**

Gửi qua frontend:

~~~bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/products/42
~~~

Dự kiến nhận `200` và `X-Demo-Host: app.internal.test`. Lúc này frontend đã chuyển Host sang đúng virtual host backend.

Trong lab, đổi riêng dòng `proxy_set_header Host app.internal.test;` thành:

~~~nginx
proxy_set_header Host $host;
~~~

Sau khi kiểm tra cấu hình và reload, request công khai có thể nhận `404` vì backend chỉ nhận `app.internal.test`. Nếu bỏ dòng `Host` hoàn toàn và không có cấu hình Host ở cấp cha, Host mặc định là `app_pool`, backend cũng vào default vhost.

**Bài học:** `nginx -t` có thể thành công trong cả ba cách cấu hình. Muốn biết cách nào đúng, phải đối chiếu nhu cầu virtual host của backend và kiểm tra request thật.

## 6. Quy tắc kế thừa proxy_set_header dễ gây lỗi

`proxy_set_header` cho phép khai báo ở ngữ cảnh `http`, `server` hoặc `location`. Các chỉ thị này **chỉ được kế thừa từ cấp cha khi cấp hiện tại không khai báo bất kỳ proxy_set_header nào**.

Ví dụ:

~~~nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            proxy_pass http://app_pool;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
~~~

Vì `location /api/` có `proxy_set_header X-Request-ID ...`, hai khai báo ở `http` không được kế thừa như người vận hành thường tưởng.

Nếu cần Host và Proto trong location đó, phải khai báo lại:

~~~nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;
}
~~~

Các header cần thiết khác như `X-Real-IP`, `X-Forwarded-For` cũng phải được quản lý đồng bộ. Với cấu hình dùng chung qua `include`, đặt nội dung trong đúng ngữ cảnh, tránh trùng hoặc bỏ sót.

Khi một route đột nhiên trả 404 sau khi thêm header trace, xem toàn bộ nhóm `proxy_set_header` trong `nginx -T`. Host đã được đặt ở cấp cha có thể không còn hiệu lực tại location vừa sửa.

## 7. HTTP Host, TLS SNI và chứng chỉ HTTPS upstream

### 7.1. Hai tầng riêng trên kết nối đến backend

Nếu backend dùng HTTPS, Nginx phải thực hiện **TLS handshake trước khi gửi HTTP Host**:

~~~text
Browser --HTTPS--> Nginx public
                      │
                      ├─ TCP tới 10.0.0.11:8443
                      ├─ TLS ClientHello + SNI: app.internal.test
                      ├─ Backend gửi certificate cho app.internal.test
                      └─ HTTP request Host: app.internal.test
                                     │
                                     ▼
                          HTTPS backend / virtual host
~~~

Có ba tên/địa chỉ không nhất thiết trùng nhau:

- IP:port dùng để kết nối.
- SNI/tên để xác minh chứng chỉ của backend.
- HTTP Host dùng chọn virtual host của backend sau TLS.

**`proxy_set_header Host` không tự đặt SNI.** Kết nối TLS thành công cũng chưa khẳng định Host HTTP sẽ chọn đúng ứng dụng.

### 7.2. Cấu hình SNI và xác minh certificate

Giả sử mọi backend trên cổng 8443 có chứng chỉ phù hợp `app.internal.test`, do CA nội bộ ký. Trong ngữ cảnh `http`:

~~~nginx
upstream secure_app_pool {
    server 10.0.0.11:8443;
    server 10.0.0.12:8443;
}
~~~

Trong `server` frontend:

~~~nginx
location / {
    proxy_pass https://secure_app_pool;

    # Host HTTP cho virtual host phía ứng dụng.
    proxy_set_header Host app.internal.test;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    # Tên TLS SNI và tên cần xác minh của certificate.
    proxy_ssl_server_name on;
    proxy_ssl_name app.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ssl/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
~~~

Giải thích:

1. `proxy_pass https://secure_app_pool;` kết nối TLS tới một server thành viên.
2. `proxy_ssl_server_name on;` cho phép gửi SNI tới upstream.
3. `proxy_ssl_name app.internal.test;` chọn tên dùng cho SNI và xác minh danh tính upstream.
4. `proxy_ssl_verify on;` bật xác thực chứng chỉ server.
5. `proxy_ssl_trusted_certificate` chỉ định tập CA tin cậy.
6. `proxy_set_header Host app.internal.test;` kiểm soát Host HTTP sau khi TLS handshake hoàn tất.

Mọi backend trong pool cần cung cấp chứng chỉ và virtual host tương thích. Nếu một node cấu hình sai, một phần request có thể lỗi TLS/502 còn node khác vẫn khỏe.

Theo mặc định thông thường, `proxy_ssl_server_name` là `off` và `proxy_ssl_verify` là `off`. Vì vậy, việc `proxy_pass` dùng `https://` **không có nghĩa Nginx tự động xác minh danh tính backend một cách đầy đủ**. Khi yêu cầu xác thực, phải bật các chỉ thị thích hợp và cung cấp CA đúng.

### 7.3. Vì sao đổi Host vẫn không sửa được TLS?

Nếu backend chọn chứng chỉ dựa trên SNI nhưng SNI gửi đi thiếu hoặc sai, TLS handshake có thể thất bại trước khi backend đọc Host HTTP. Ngược lại, SNI và chứng chỉ đúng nhưng Host HTTP là `secure_app_pool` thì server HTTP phía backend có thể vẫn chọn default vhost, trả 404/421 tùy hệ thống.

SNI phía browser tới Nginx công khai (ví dụ `shop.example.test`) **không tự biến thành** SNI phía Nginx tới backend (ví dụ `app.internal.test`). Đây là hai kết nối TLS khác nhau.

Khi backend có nhiều node HTTPS, việc gửi cùng một Host/SNI nội bộ cho mọi node chỉ đúng nếu tất cả node đều cung cấp tên đó. Không trỏ Host nội bộ theo IP được chọn mà không hiểu topology, CA và virtual host.

## 8. Public origin, X-Forwarded-Host và X-Forwarded-Proto

### 8.1. Backend nhận Host nội bộ đúng nhưng tạo URL sai

Giả sử Nginx gửi `Host: app.internal.test` và backend xử lý request đúng. Tuy nhiên, ứng dụng trả:

~~~http
HTTP/1.1 302 Found
Location: http://app.internal.test/login
~~~

Trình duyệt bên ngoài có thể không phân giải được `app.internal.test`. Nguyên nhân là ứng dụng hiểu **Host phục vụ nội bộ** như **URL công khai**.

Những cách xử lý:

- Cấu hình một **public base URL** rõ ràng tại ứng dụng, chẳng hạn `https://shop.example.test`.
- Hoặc cung cấp `X-Forwarded-Host`, `X-Forwarded-Proto` và port công khai được chuẩn hóa; cấu hình framework **chỉ tin những header này khi request đến từ reverse proxy đáng tin cậy**.
- Nếu phù hợp, `proxy_redirect` có thể sửa một số header `Location`/`Refresh` của response, nhưng nó xử lý **phản hồi upstream**, không thay thế cách chọn Host HTTP ở request.

Không nên dựa hoàn toàn vào `proxy_redirect` để che vấn đề public origin, vì ứng dụng có thể tạo URL tuyệt đối trong HTML, email, tài liệu API, cookie hoặc callback OAuth/OIDC.

### 8.2. Tin forwarded headers ở đúng nơi

Một nhóm header thường dùng:

~~~nginx
proxy_set_header Host app.internal.test;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

Đây là các header **do Nginx chủ động đặt khi kết nối backend**. Dù vậy, phía ứng dụng phải giới hạn các proxy được tin. Nếu backend có thể bị truy cập trực tiếp và chấp nhận `X-Forwarded-Host` từ client bất kỳ, attacker có thể giả mạo URL công khai trong luồng khôi phục mật khẩu, redirect hoặc ghi log.

`$proxy_add_x_forwarded_for` nối thêm địa chỉ client mà Nginx thấy vào chuỗi `X-Forwarded-For` có sẵn. Phần có sẵn có thể do client tự gửi. Nếu backend cần IP thật cho auth hoặc rate limit, phải dựa vào **chuỗi proxy đáng tin**, không lấy tùy tiện phần tử đầu trong header làm danh tính.

### 8.3. Nginx ở sau CDN hoặc load balancer

~~~text
Browser --HTTPS--> CDN/LB --HTTP--> Nginx --HTTP--> App
                   TLS kết thúc    $scheme=http
~~~

Nếu Nginx dùng `X-Forwarded-Proto $scheme`, app nhận `http` dù browser đang dùng HTTPS. Một app tự ép HTTPS có thể trả redirect liên tục hoặc thiết lập cookie không như mong muốn.

Cách giải quyết là xác định tầng chịu trách nhiệm public host/scheme, truyền thông tin qua ranh giới proxy tin cậy, hoặc sử dụng HTTPS giữa edge và origin. **Không mặc nhiên tin `X-Forwarded-Proto` hoặc `X-Forwarded-Host` mà bất kỳ client Internet nào gửi.**

## 9. Kiểm soát Host hợp lệ và tránh định tuyến nhầm tenant

Host có thể ảnh hưởng tới lựa chọn tenant, đường dẫn đăng nhập, URL reset mật khẩu, callback SSO và quyền truy cập. Chuyển tiếp `$host` mà không kiểm soát hostname được phép có thể đưa request vào tenant sai hoặc tạo URL ngoài ý muốn.

Ví dụ hệ thống chỉ phục vụ một hostname trên cổng 8080:

~~~nginx
server {
    listen 8080 default_server;
    server_name _;
    return 444;
}

server {
    listen 8080;
    server_name shop.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_set_header Host shop.example.test;
    }
}
~~~

Đây chỉ là **phương án minh họa**: server mặc định từ chối Host lạ bằng mã đặc thù Nginx `444`. `server_name _` là tên quy ước, **không phải** ký tự đại diện; yếu tố khiến nó là default vhost là `default_server` trên listener đó. Với TLS, vẫn cần xem thiết kế default certificate/SNI trước khi xử lý HTTP.

Nếu hệ thống cố ý phục vụ nhiều hostname công khai, phải có allowlist/mapping tương ứng; không dùng một Host cố định để vô tình gộp tất cả tenant.

### 9.1. Host ảnh hưởng tới chính sách giới hạn lưu lượng

Nếu Nginx dùng `limit_req_zone` với khóa bao gồm `$host`, mỗi host hợp lệ có thể được tính riêng. Việc gửi cùng Host nội bộ vào backend không tự thay đổi giá trị `$host` của request mà frontend dùng cho rate limit.

Tuy nhiên, nếu chính backend thực hiện rate limit theo Host nhận được, chuyển nhiều tên miền công khai về một Host nội bộ có thể gom mọi tenant vào một nhóm. Phải xác định rõ **tầng nào tính giới hạn và dựa trên khóa nào**.

## 10. Host và cache: tránh chia sẻ nhầm response

Một nguy cơ ít được chú ý khi dùng reverse proxy cho nhiều virtual host là **cache key không phản ánh Host public**.

HTTP proxy cache trong Nginx có cache key mặc định:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

Nếu hai hostname công khai cùng đi qua `proxy_pass http://app_pool;`, `$proxy_host` giống nhau cho cả hai. Khi backend trả response khác nhau theo Host công khai nhưng URI giống nhau, cache key mặc định có thể trùng.

Ví dụ:

~~~text
Host: shop-a.example.test  GET /catalog  -> nội dung A
Host: shop-b.example.test  GET /catalog  -> nội dung B

$proxy_host   = app_pool  (cả hai)
$request_uri = /catalog   (cả hai)
~~~

Trong trường hợp đó, cần đánh giá cache key tách theo hostname đã xác thực, ví dụ:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Một minh họa đặt trong ngữ cảnh phù hợp:

~~~nginx
# Đặt trong http:
proxy_cache_path /var/cache/nginx/public
                 levels=1:2 keys_zone=public_cache:10m inactive=10m;

# Đặt trong server đã kiểm soát Host hợp lệ:
location /public/ {
    proxy_pass http://app_pool;
    proxy_set_header Host $host;

    proxy_cache public_cache;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 1m;
}
~~~

Ví dụ chỉ dành cho nội dung công khai có thể cache. Việc thêm `$host` mới **phân chia** cache theo hostname; nó chưa bảo đảm an toàn đối với Authorization, cookie, session, response riêng tư, `Cache-Control` hoặc `Vary`. Các yếu tố này cần chính sách bỏ qua/không lưu cache phù hợp và kiểm thử bằng nhiều user/tenant.

Nếu backend dùng Host nội bộ cố định cho mọi request nhưng nội dung thay đổi theo tenant lưu trong header khác, cache key cần phản ánh danh tính tenant tin cậy đó, không chỉ hostname.

## 11. WebSocket và gRPC cũng cần Host/authority phù hợp

### 11.1. WebSocket bắt đầu bằng HTTP handshake

Backend WebSocket có thể chọn virtual host qua Host giống endpoint HTTP thông thường. Đồng thời, Nginx cần cấu hình header nâng cấp kết nối.

Khai báo biến trong `http`:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

Trong server có `upstream ws_pool` phù hợp:

~~~nginx
location /ws/ {
    proxy_pass http://ws_pool;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 60s;
}
~~~

Nếu backend WebSocket chỉ chấp nhận `ws.internal.test`, dùng Host cố định tương ứng. Một kết nối TCP thành công nhưng Host sai vẫn có thể dẫn đến 404 hoặc không nâng cấp được, dù đã truyền đủ `Upgrade`.

### 11.2. gRPC có nhóm chỉ thị riêng

gRPC dùng HTTP/2 và định danh dịch vụ qua authority/method path. Khi dùng `grpc_pass`, phải xem các chỉ thị thuộc module gRPC như `grpc_set_header`. **`proxy_set_header` của HTTP proxy module không phải chỉ thị để cấu hình request đi qua `grpc_pass`.**

Khi backend gRPC có nhiều virtual host, xác minh authority/Host mà backend nhận, cấu hình SNI nếu dùng TLS và đường dẫn phương thức RPC. Dùng client gRPC thật để kiểm tra request/status/trailers; `curl -I` chỉ là phép thử HTTP cơ bản.

### 11.3. Không kết luận mọi lỗi upstream do Host

Host đúng không thể sửa vấn đề thiếu `Upgrade`, sai HTTP/2, timeout, backend không lắng nghe, route sai URI hoặc kết nối mạng hỏng. Ngược lại, TLS thành công không chứng minh virtual host HTTP đúng. Cần phân loại lỗi theo tầng.

## 12. Kiểm tra thực tế bằng curl, nginx và log

### 12.1. Đổi Host khi gọi trực tiếp backend

Nếu backend chạy trên `127.0.0.1:9000`, thử:

~~~bash
curl -i -H 'Host: app.internal.test' \
  http://127.0.0.1:9000/health

curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:9000/health
~~~

Khi hai request có status/body khác nhau, backend có thể đang chọn virtual host hoặc thực hiện logic theo Host. Với lab mục 5, request đầu trả `200`; request thứ hai trả `404`.

Kiểm tra đường qua frontend:

~~~bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/health
~~~

Dùng `curl -i` để thấy status và các header debug của lab, rồi so sánh với request trực tiếp.

### 12.2. HTTPS upstream và SNI

Khi backend có chứng chỉ cho `app.internal.test` và IP là `10.0.0.11`:

~~~bash
curl -v --resolve app.internal.test:8443:10.0.0.11 \
  https://app.internal.test:8443/health
~~~

`--resolve` ép kết nối tới IP chỉ định nhưng giữ hostname URL cho SNI và kiểm tra chứng chỉ. Client phải tin CA đã phát hành chứng chỉ. **Không dùng `-k` làm bằng chứng chứng chỉ production hợp lệ.**

Nếu frontend public dùng HTTPS nhưng DNS chưa trỏ đến máy test:

~~~bash
curl -v --resolve shop.example.test:443:203.0.113.10 \
  https://shop.example.test/health
~~~

`203.0.113.10` chỉ là IP dành cho tài liệu, phải thay bằng địa chỉ thực. Thử cả frontend và backend giúp xác định lỗi nằm ở chặng nào.

### 12.3. Logging các biến để chẩn đoán

Một log format cho môi trường thử nghiệm:

~~~nginx
http {
    log_format host_debug
        'server="$server_name" client_host="$host" '
        'raw_host="$http_host" proxy_host="$proxy_host" '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'status=$status location="$sent_http_location" rt=$request_time';

    access_log /var/log/nginx/host-debug.log host_debug;

    # Các server/upstream được đặt hoặc include tại đây.
}
~~~

Đoạn này minh họa **vị trí** khai báo `log_format` trong `http`, không được chèn `http` lồng vào cấu hình `http` có sẵn. Log ở frontend phản ánh các biến phía Nginx; nếu muốn chứng minh chính xác Host đã được gửi tới backend, cần log hoặc endpoint echo từ backend.

Nên bổ sung request ID để nối log hai tầng khi chẩn đoán. Hạn chế ghi query, token hoặc dữ liệu nhạy cảm vào log debug trên hệ thống thật.

### 12.4. Kiểm tra cấu hình và trạng thái reload

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` kiểm tra cú pháp và một số điều kiện tệp/khởi tạo. `nginx -T` in nội dung đã đọc từ các file `include`; nó giúp tìm tất cả `proxy_pass`, `proxy_set_header` và các context có liên quan. Không chia sẻ bản dump rộng rãi vì có thể chứa secret.

Cú pháp hợp lệ chưa chứng minh backend chọn virtual host đúng. Sau khi thay đổi cấu hình và reload bằng công cụ phù hợp với hệ thống, gửi request thử qua frontend rồi quan sát response, `access_log` và `error_log`. `nginx -T` nhìn cấu hình trên đĩa tại thời điểm kiểm tra; nếu chưa reload thành công, worker đang chạy có thể vẫn xử lý bằng cấu hình trước đó.

### 12.5. Ma trận lỗi thường gặp

| Dấu hiệu | Nguồn gốc có thể | Cách kiểm tra |
|---|---|---|
| Frontend proxy tới đúng IP nhưng nhận 404 | Host sai, backend chọn default vhost | Đổi Host khi curl trực tiếp backend |
| Đổi `proxy_pass` từ hostname sang `upstream app_pool` thì route hỏng | Host mặc định thành `app_pool` | Đặt Host mong đợi tường minh |
| Thêm header trace rồi backend nhận Host khác | Không kế thừa `proxy_set_header` từ cấp cha | Xem `nginx -T` tại đúng location |
| Backend redirect đến `app.internal.test` | App nhầm Host nội bộ là public origin | Cấu hình public URL hoặc forwarded headers tin cậy |
| Redirect HTTPS lặp sau CDN | App nhận sai scheme do TLS kết thúc ở edge | Kiểm tra topology và X-Forwarded-Proto đáng tin |
| TLS upstream lỗi khi verify cert | SNI, tên chứng chỉ hoặc CA sai | Kiểm tra `proxy_ssl_name`, SNI, trusted CA |
| TLS ổn nhưng HTTP trả site khác | HTTP Host khác vhost backend | Kiểm tra `proxy_set_header Host` |
| Hai domain công khai nhận chung cache | Cache key không phân biệt Host/tenant | Kiểm tra `proxy_cache_key`, auth/cookie |
| WebSocket handshake trả 404 | Host sai hoặc thiếu cấu hình Upgrade | Thử client WebSocket và log backend |
| gRPC không hoạt động | Authority/SNI/HTTP2 hoặc dùng sai module | Test RPC thật với `grpc_pass`/`grpc_set_header` |
| Host ngoài dự kiến được xử lý bởi site chính | Chưa có default virtual host phù hợp | Rà soát listener và `default_server` |

## 13. Bài tập thực hành

### Bài 1 — Host mặc định với upstream group

~~~nginx
upstream payments_pool {
    server 10.0.0.21:8000;
    server 10.0.0.22:8000;
}

location /payments/ {
    proxy_pass http://payments_pool;
}
~~~

Client gửi `Host: pay.example.test`. Backend chỉ chấp nhận `payments.internal.test`.

**Câu hỏi:** Host mặc định Nginx thường gửi là gì? Sửa ra sao?

**Gợi ý:** `payments_pool` do `$proxy_host`. Để backend chọn đúng virtual host, đặt `proxy_set_header Host payments.internal.test;`. Nếu cần public host để sinh URL, cung cấp thông tin public origin qua cấu hình ứng dụng hoặc header trusted.

### Bài 2 — Hai ứng dụng cần chiến lược Host khác nhau

Ứng dụng A phục vụ tenant theo hostname công khai `a.example.test`, `b.example.test`. Ứng dụng B chỉ biết virtual host `app.internal.test` nhưng phải tạo link công khai `shop.example.test`.

**Gợi ý:** A cân nhắc `Host $host` sau khi kiểm soát hostname; B dùng Host cố định nội bộ, kèm public URL hoặc X-Forwarded-Host từ proxy được tin cậy. Cả hai cần thử login, cookie, callback và cache.

### Bài 3 — Vì sao TLS backend vẫn lỗi?

~~~nginx
proxy_pass https://secure_app_pool;
proxy_set_header Host app.internal.test;
proxy_ssl_verify on;
~~~

Certificate backend chỉ có tên `app.internal.test`. Tại sao cấu hình vẫn có thể gây lỗi xác thực?

**Gợi ý:** Host HTTP không thiết lập SNI; cần xác nhận `proxy_ssl_server_name`, `proxy_ssl_name`, CA tin cậy và tên trong certificate. TLS handshake diễn ra trước khi backend nhận Host.

### Bài 4 — Bẫy kế thừa proxy_set_header

Ở cấp `http`:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Trong một location:

~~~nginx
proxy_pass http://app_pool;
proxy_set_header X-Request-ID $request_id;
~~~

**Câu hỏi:** Header ở cấp cha còn tự được kế thừa không?

**Gợi ý:** Không theo quy tắc nhóm vì location đã có một `proxy_set_header`. Khai báo lại các header cần thiết hoặc dùng tổ chức include phù hợp.

### Bài 5 — Cache của hai tenant

Hai domain công khai dùng chung `app_pool`. Backend trả catalogue khác nhau theo Host. Cả hai bật proxy cache với key mặc định.

**Gợi ý:** `$proxy_host` có thể giống nhau, dẫn tới key trùng. Cần đánh giá đưa host/tenant được xác thực vào key, cùng chính sách Authorization, cookie và response riêng tư.

### Bài 6 — Chẩn đoán 502 theo thứ tự

Client gọi `https://shop.example.test/health` gặp 502; gọi trực tiếp backend qua HTTP với Host `app.internal.test` lại trả 200.

**Yêu cầu:** đề xuất thứ tự điều tra.

**Gợi ý:** Xem log Nginx và phương thức proxy HTTP hay HTTPS; thử từ chính máy Nginx tới backend; nếu dùng HTTPS thì kiểm tra SNI/certificate; xác minh Host thực nhận; kiểm tra DNS/mạng/timeout và kết quả reload. **502 không đủ để kết luận Host sai**, vì còn nhiều nguyên nhân khác ở đường kết nối.

## 14. Những điểm cần nhớ

- **Host client gửi và Host upstream nhận có thể khác nhau.** Mặc định Nginx HTTP proxy dùng `$proxy_host`, không mặc nhiên giữ Host công khai.
- **`proxy_set_header Host $host;`** phù hợp khi backend phục vụ đúng hostname công khai; **Host cố định** phù hợp khi backend có virtual host nội bộ.
- **Tên upstream group không phải tên virtual host backend.** Khi chuyển `proxy_pass` sang upstream group, cần kiểm tra Host mặc định.
- **Với HTTPS backend, SNI và xác minh certificate là một tầng riêng với HTTP Host.** Cần thiết lập `proxy_ssl_server_name`, `proxy_ssl_name` và CA/verify theo chính sách.
- **`proxy_set_header` được kế thừa theo cả nhóm.** Thêm một header ở location có thể làm mất các thiết lập từ cấp cha.
- **Host ảnh hưởng đến routing, URL tuyệt đối, tenant, cache và kiểm soát truy cập.** Phải thiết kế ranh giới tin cậy cho Host và forwarded headers.
- **Kiểm thử bằng request thật ở cả hai chặng.** So sánh cùng IP:port với nhiều Host, đọc log backend và frontend, đối chiếu `nginx -T` rồi xác minh sau reload.

Tài liệu tham khảo chính thức cho các chỉ thị: [HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [HTTP gRPC module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html) và [biến HTTP core](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables). Các hostname, IP và cổng trong bài phục vụ minh họa; thay theo hệ thống thật và kiểm tra khả năng tương thích của bản Nginx đang triển khai.
