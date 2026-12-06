# Cách proxy_set_header thiết lập, ghi đè hoặc loại bỏ header gửi upstream

## 1. Mục tiêu bài học

Trong chương **Header và IP gốc** của module **NETWORK_PROXY_NGINX**, chúng ta dùng Nginx làm web server và reverse proxy, vận hành virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging trước các backend. Khi Nginx đứng giữa client và backend, **những HTTP request header mà backend nhận được có thể khác header client đã gửi**. Directive `proxy_set_header` là một công cụ quan trọng để chủ động kiểm soát điều đó.

Ví dụ: một client gửi request có `Host: api.example.test` và `X-Debug: client-value`. Nginx có thể giữ nguyên, thay thành giá trị do proxy chọn, thêm một header chưa có, hoặc không chuyển một header nhất định cho backend.

Sau bài này, bạn có thể:

1. Giải thích `proxy_set_header` hoạt động trên **request gửi từ Nginx tới HTTP upstream**, khác với header của response trả về client.
2. Phân biệt ba hành vi: **thiết lập/thêm**, **ghi đè**, **loại bỏ** header bằng giá trị rỗng.
3. Nêu chính xác các trường hợp mặc định của `Host` và `Connection`, và hiểu quy tắc **kế thừa theo context** khi có `proxy_set_header` ở cấp con.
4. Cấu hình `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto` và request ID phù hợp với ranh giới tin cậy.
5. Xử lý những header đặc biệt như `Upgrade`/`Connection` khi proxy WebSocket, và biết khi nào nên tránh tự sửa `Authorization`, `Content-Length` hay các header nội dung.
6. Dùng `nginx -t`, request thử và quan sát ở backend để xác minh **header thực sự được gửi**, thay vì chỉ dựa trên việc cấu hình hợp lệ.

> **Phạm vi:** Bài tập trung vào `proxy_set_header` của HTTP reverse proxy dùng `proxy_pass`. Những cơ chế khác như `grpc_set_header` cho gRPC, `fastcgi_param` cho FastCGI hoặc `add_header` trên response có quy tắc riêng.

## 2. Header đi qua reverse proxy như thế nào?

Khi Nginx nhận một HTTP request, nó đọc header do client cung cấp, chọn virtual host và `location`, áp các quy tắc proxy, rồi tạo **một request mới** tới upstream. Request mới có thể chứa:

- Các header được Nginx chuyển tiếp từ request client.
- Những header Nginx tạo hoặc thiết lập lại bằng `proxy_set_header`.
- Các header được tạo theo cơ chế HTTP/proxy liên quan đến kết nối và nội dung.

```mermaid
flowchart LR
    C["Client"] -->|"Host: api.example.test<br/>X-Debug: from-client<br/>Authorization: Bearer ... "| N["Nginx reverse proxy"]
    N -->|"Host: api.example.test<br/>X-Debug: from-proxy<br/>X-Request-ID: ...<br/>(Authorization có thể bị loại)"| B["HTTP upstream / backend"]
    B -->|"HTTP response"| N
    N -->|"HTTP response"| C
```

Sơ đồ minh họa **một yêu cầu đã được cấu hình**: không phải mọi request mặc định đều được Nginx thêm `X-Request-ID` hoặc xóa `Authorization`. Những thao tác này chỉ xảy ra khi bạn chủ động cấu hình phù hợp.

### 2.1. Cú pháp

```nginx
proxy_set_header <ten-header> <gia-tri>;
```

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_set_header Host $host;
    proxy_set_header X-Service-Name "public-api";
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Debug "";
}
```

Mỗi dòng trên là một directive đơn giản, kết thúc bằng dấu `;`:

- `Host $host`: đặt header `Host` của request tới upstream bằng biến `$host` tại thời điểm xử lý request.
- `X-Service-Name "public-api"`: đặt giá trị cố định; nếu client cũng gửi header này, giá trị của Nginx sẽ thay thế ở request upstream.
- `X-Request-ID $request_id`: đặt giá trị từ biến do Nginx cung cấp.
- `X-Debug ""`: **không chuyển header `X-Debug`** tới upstream, dù client có gửi hay không.

Header name trong HTTP không phân biệt chữ hoa/chữ thường; `X-Debug` và `x-debug` cùng chỉ một tên trường về mặt HTTP. Nginx có thể chuẩn hóa cách ghi tên header khi chuyển tiếp; backend cần kiểm tra tên theo quy tắc HTTP thay vì giả định nguyên trạng chữ hoa/thường.

### 2.2. Phân biệt header request với header response

`proxy_set_header` thay đổi request mà Nginx **gửi tới backend**. Nó không tự thay đổi các header trong response backend trả cho client.

| Mục đích | Cơ chế thường dùng | Hướng dữ liệu |
| --- | --- | --- |
| Đặt `Host` hoặc `X-Request-ID` gửi backend | `proxy_set_header` | Nginx → upstream |
| Quyết định có chuyển các header request gốc không | `proxy_pass_request_headers` | Nginx → upstream |
| Thêm header vào response Nginx trả client | `add_header` (ngữ nghĩa riêng) | Nginx → client |
| Che một header response từ upstream | `proxy_hide_header` | Upstream → Nginx → client |
| Điều chỉnh `Location`/`Refresh` của response proxy | `proxy_redirect` | Upstream → client |

Ví dụ `proxy_set_header Authorization "";` không xóa header `Authorization` trong request đã được client gửi tới Nginx; nó chỉ ngăn header ấy xuất hiện ở request proxy chuyển tiếp đến backend. Nếu cần tránh ghi lộ token, bạn còn phải kiểm soát access log, tracing và các thành phần trung gian.

## 3. Ba hành vi của proxy_set_header

### 3.1. Thiết lập hoặc thêm header

Nếu client không gửi một header, Nginx có thể tự tạo nó ở phía upstream:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header X-Service-Name "edge-nginx";
    proxy_set_header X-Request-ID $request_id;
}
```

Backend có thể thấy:

```http
X-Service-Name: edge-nginx
X-Request-ID: 4bcae2a2e9e83a0ed2d8d7893f0dc3aa
```

Request ID trong ví dụ chỉ mang tính minh họa, **không phải ID được tạo bởi một lần chạy thực tế**. Giá trị từ `$request_id` thường do Nginx tạo cho mỗi request. Nó hữu ích để đối chiếu log, nhưng không phải bằng chứng xác thực danh tính người dùng.

### 3.2. Ghi đè header client đã gửi

Giả sử client gửi:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
X-Service-Name: forged-client-value
X-Forwarded-Proto: http
```

Cấu hình:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_set_header X-Service-Name "edge-nginx";
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Nếu client kết nối **trực tiếp với Nginx bằng HTTPS**, upstream nhận `X-Service-Name: edge-nginx` và `X-Forwarded-Proto: https`, bất kể client đã cố gửi giá trị khác. Nếu client kết nối tới Nginx qua HTTP, `$scheme` là `http`; biến này mô tả kết nối **đến Nginx**, không nhất thiết giao thức ban đầu khi có load balancer kết thúc TLS ở phía trước.

Về ngữ nghĩa HTTP, `proxy_set_header` tạo một trường với giá trị đã cấu hình cho request upstream và thay thế cách chuyển trường trùng tên từ client. Đó là lý do nên ghi đè những header có ý nghĩa tin cậy, thay vì chuyển nguyên giá trị client có thể tự khai.

### 3.3. Loại bỏ header bằng giá trị rỗng

Đây là điểm dễ bị bỏ sót nhất:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    # Không gửi các header này tới upstream.
    proxy_set_header X-Debug "";
    proxy_set_header X-Forwarded-Host "";
    proxy_set_header X-Internal-Token "";
}
```

**Khi giá trị mà `proxy_set_header` tạo ra là chuỗi rỗng, header đó sẽ không được gửi tới upstream.** Điều này đúng cả khi chuỗi rỗng xuất phát từ literal `""` hoặc từ một biến được đánh giá thành rỗng.

Ví dụ:

```nginx
# Tắt chuyển tiếp cookies cho một route không dùng session cookie.
proxy_set_header Cookie "";

# Không chuyển token Authorization cho backend công khai không cần nó.
proxy_set_header Authorization "";

# Ngăn backend nhận Accept-Encoding từ client.
proxy_set_header Accept-Encoding "";
```

Không sao chép các dòng này vào mọi route: xóa `Cookie` hoặc `Authorization` có thể làm hỏng đăng nhập/ủy quyền; bỏ `Accept-Encoding` có thể làm thay đổi cơ chế nén response, caching và lượng dữ liệu giữa proxy với backend. Chỉ loại bỏ header sau khi xác định đúng hợp đồng của backend.

**Giá trị rỗng không đồng nghĩa gửi `Header:` rỗng.** Với `proxy_set_header`, Nginx không chuyển trường ấy. Nếu backend cần phân biệt “header vắng mặt” và “header tồn tại nhưng rỗng”, phải thiết kế cơ chế khác phù hợp với giao thức và ứng dụng.

## 4. Header nào được chuyển tiếp khi không cấu hình?

Mặc định, Nginx thường chuyển tiếp các request header không bị nó xử lý đặc biệt, nhưng **không thể coi request upstream là bản sao nguyên trạng của request client**. Khi dùng HTTP proxy, Nginx mặc định đặt lại hai trường thông dụng:

```nginx
# Hai cách thiết lập lại mặc định thường được tài liệu Nginx mô tả:
proxy_set_header Host       $proxy_host;
proxy_set_header Connection close;
```

Như vậy:

- `Host` mặc định thường mang host trong đích `proxy_pass` (biến `$proxy_host`), **không mặc nhiên là Host do client gửi**.
- `Connection` mặc định thường là `close`. Khi muốn dùng keepalive hoặc WebSocket, cần đặt chính sách kết nối phù hợp với phiên bản Nginx và giao thức upstream.
- Các header khác từ client có thể được chuyển nếu không có quy tắc chặn/ghi đè và `proxy_pass_request_headers` đang cho phép.

Ví dụ:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://app_backend;
    }
}
```

Backend có thể thấy `Host: app_backend` thay vì `Host: api.example.test`. Điều này có thể ảnh hưởng virtual host backend, sinh absolute URL, redirect, cookie domain hoặc logic nhận diện tenant.

Nếu backend cần tên host công khai, hãy **đặt rõ**:

```nginx
proxy_set_header Host $host;
```

Nếu backend cần host cố định nội bộ khác, hãy khai báo hằng số đó:

```nginx
proxy_set_header Host internal-api.example.test;
```

Không nhất thiết có một giá trị `Host` đúng cho mọi kiến trúc. Cần dựa trên hợp đồng backend.

### 4.1. Phân biệt các biến thường dùng cho Host

| Biến | Ý nghĩa | Tình huống sử dụng |
| --- | --- | --- |
| `$proxy_host` | Host/port từ đích `proxy_pass` | Khi backend cần authority của upstream |
| `$host` | Host được Nginx xác định theo thứ tự request line, `Host` request và tên `server` phù hợp | Khi cần giữ tên host client dùng để truy cập, với điều kiện host đã được chấp nhận |
| `$http_host` | Giá trị header `Host` mà client gửi, có thể gồm cổng | Khi cần chuyển chính xác Host header, đã xét trường hợp thiếu/sai |
| `$server_name` | Tên server theo cấu hình của khối `server` xử lý request | Khi muốn dùng tên virtual host được quản trị |

`$host` và `$http_host` **không tự biến hostname do client nhập thành dữ liệu đáng tin**. Nếu Host quyết định tenant, redirect hoặc kiểm soát quyền, phải kiểm tra tên miền thuộc tập cho phép; có thể dùng `server_name` rõ ràng và default virtual host từ chối Host lạ.

Ví dụ:

```nginx
# Dùng khi backend kỳ vọng host public sau khi Nginx đã giới hạn host.
proxy_set_header Host $host;

# Dùng khi backend yêu cầu authority cố định, không phụ thuộc Host client.
# proxy_set_header Host internal-api.example.test;
```

Với HTTPS **từ Nginx đến upstream**, `Host` HTTP và tên SNI TLS là hai khái niệm riêng. Khi backend yêu cầu SNI, cần cấu hình `proxy_ssl_server_name` / `proxy_ssl_name` thích hợp; đổi mỗi `proxy_set_header Host` chưa chắc giải quyết lỗi TLS kết nối upstream.

## 5. Kế thừa proxy_set_header: quy tắc quan trọng giữa http, server và location

`proxy_set_header` được khai báo trong các context `http`, `server` và `location`. Các directive này **chỉ được kế thừa từ cấp cha khi cấp hiện tại không khai báo bất kỳ `proxy_set_header` nào**.

Điều đó khác với trực giác “khai báo mới ở `location` chỉ bổ sung một header, còn mọi header cấp `http` vẫn giữ nguyên”.

Ví dụ dễ mắc lỗi:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-Proto $scheme;

    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_backend;

            # Một dòng này làm tập proxy_set_header cấp cha
            # không còn tự động được kế thừa vào location.
            proxy_set_header X-Route-Name "api";
        }
    }
}
```

Trong `location /api/`, Nginx dùng nhóm `proxy_set_header` được định nghĩa ở chính location; những định nghĩa `Host`, `X-Request-ID`, `X-Forwarded-Proto` ở `http` **không tự được cộng vào**. Đây có thể gây mất request ID, bỏ thiếu forwarded scheme hoặc thay đổi Host backend nhận.

Cách sửa là khai báo đầy đủ nhóm header cần thiết ở chính nơi đang cấu hình:

```nginx
location /api/ {
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Route-Name "api";
}
```

### 5.1. Dùng snippet để tránh lặp và tránh quên

Khi có nhiều `location` proxy HTTP, có thể tạo snippet dùng chung:

```nginx
# /etc/nginx/snippets/proxy-headers.conf
proxy_set_header Host $host;
proxy_set_header X-Request-ID $request_id;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
```

Và include tại mỗi `location`:

```nginx
location /api/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_set_header X-Route-Name "api";
    proxy_pass http://app_backend;
}

location /reports/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_set_header X-Route-Name "reports";
    proxy_pass http://app_backend;
}
```

`include` đưa nội dung tệp vào đúng context nơi nó được gọi. Vì vậy snippet gồm `proxy_set_header` có thể được dùng cùng các dòng riêng của location, tránh dựa vào kế thừa từ `http`.

**Giới hạn:** snippet minh họa giả định Nginx là biên trực tiếp nhìn thấy client, không có proxy tin cậy ở trước. Khi đứng sau load balancer, cách tính và chuyển IP gốc phải được thiết kế lại như phần sau. Một snippet không thể dùng an toàn cho mọi môi trường chỉ bằng cách đổi tên file.

### 5.2. Khi xóa một dòng ở cấp con, điều gì xảy ra?

Nếu xóa hết `proxy_set_header` ở `location`, location có thể **kế thừa lại toàn bộ tập header từ cấp cha gần nhất**. Vì vậy việc xóa dòng `proxy_set_header X-Debug "";` không chỉ “bật trở lại X-Debug”: nó còn có thể làm các directive cấp cha được áp dụng trở lại. Khi review diff, luôn kiểm tra danh sách header có hiệu lực ở context cuối cùng.

## 6. X-Real-IP và X-Forwarded-For: hiểu đúng độ tin cậy

Header liên quan tới địa chỉ IP thường được ứng dụng dùng để log, giới hạn tốc độ, phát hiện gian lận và đôi khi quyết định chính sách. Chính vì thế, nó là nơi cần phân biệt **header do proxy thiết lập** và **chuỗi do client tự khai**.

### 6.1. Ba giá trị không giống nhau

| Giá trị | Nguồn | Có thể tin trực tiếp không? |
| --- | --- | --- |
| `$remote_addr` | IP peer mà Nginx nhìn thấy (có thể được realip module điều chỉnh theo cấu hình) | Tin theo cấu hình kết nối và danh sách proxy tin cậy; không mặc nhiên là IP người dùng cuối |
| `$http_x_forwarded_for` | Header `X-Forwarded-For` client/peer gửi tới Nginx | **Không**, nếu nguồn chưa được xác thực là proxy tin cậy |
| `$proxy_add_x_forwarded_for` | Giá trị XFF nhận được, nối thêm `$remote_addr`; nếu chưa có XFF thì dùng `$remote_addr` | Có thể mang theo phần chuỗi do nguồn không tin cậy tạo; cần chính sách trust chain |

Ví dụ client trực tiếp truy cập Nginx từ IP `203.0.113.20` và tự gửi:

```http
X-Forwarded-For: 198.51.100.7
```

Nếu dùng:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

Backend có thể nhận:

```http
X-Forwarded-For: 198.51.100.7, 203.0.113.20
```

Phần IP đầu tiên do client khai hoàn toàn có thể là giả. Nếu backend tin “IP bên trái cùng chắc chắn là người dùng thật”, hệ thống có thể ghi log sai hoặc áp giới hạn tốc độ sai.

### 6.2. Trường hợp Nginx là edge trực tiếp công khai

Nếu **client kết nối thẳng tới Nginx** và không có reverse proxy tin cậy ở phía trước, một cấu hình đơn giản là **ghi đè** các header nhận diện nguồn:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;

    # Không chuyển các khai báo forwarded-host tự phát của client.
    proxy_set_header X-Forwarded-Host "";
}
```

Ở đây `X-Forwarded-For` là IP peer Nginx quan sát được, không lấy chuỗi `X-Forwarded-For` tùy ý từ request. Điều này phù hợp khi Nginx là **điểm bắt đầu của vùng tin cậy**. Backend vẫn phải chỉ chấp nhận header nguồn từ những proxy thuộc hạ tầng được tin cậy, chẳng hạn không để backend công khai nhận request trực tiếp có header giả mạo.

### 6.3. Trường hợp có load balancer hoặc CDN phía trước

Sơ đồ điển hình:

```text
Client → CDN/Load Balancer → Nginx → Backend
```

Trong mô hình này, `$remote_addr` ban đầu có thể là IP load balancer, không phải IP người dùng cuối. Cần:

1. Xác định rõ proxy nào được tin cậy, bằng IP/CIDR được quản lý và cơ chế mạng cho phép.
2. Ngăn người dùng truy cập trực tiếp vào Nginx theo đường bypass CDN/LB nếu chính sách phụ thuộc vào thông tin mà LB thiết lập.
3. Nếu sử dụng `ngx_http_realip_module`, cấu hình `set_real_ip_from`, `real_ip_header` và có thể `real_ip_recursive` dựa trên topology thực tế; không cấu hình tin cậy toàn bộ Internet.
4. Kiểm tra lại `$remote_addr`, `$realip_remote_addr` (nếu module hỗ trợ), chuỗi XFF và điều backend thực sự nhận.
5. Quy định rõ chặng nào xóa giá trị client tự gửi, chặng nào nối thêm giá trị và chặng nào tính địa chỉ gốc đáng tin.

Ví dụ khai báo minh họa **chỉ khi** dải `192.0.2.0/24` đại diện cho load balancer được quản trị trong lab:

```nginx
# Có thể đặt ở http/server theo context directive realip.
set_real_ip_from 192.0.2.0/24;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

**Không sao chép CIDR minh họa vào production.** Những IP trong `192.0.2.0/24` thuộc dải tài liệu; cần sử dụng địa chỉ LB/CDN thật được cập nhật. Cấu hình realip chỉ an toàn khi **kết nối đến Nginx từ proxy tin cậy đã được kiểm soát** và chuỗi header đầu vào được chuẩn hóa theo hợp đồng.

### 6.4. Vì sao X-Forwarded-Proto cũng cần ranh giới tin cậy?

`proxy_set_header X-Forwarded-Proto $scheme;` báo **giao thức từ peer tới Nginx**. Nếu load balancer đã kết thúc HTTPS rồi chuyển HTTP nội bộ tới Nginx, `$scheme` là `http` dù client bên ngoài ban đầu dùng HTTPS.

Nếu backend dùng giá trị này để tạo absolute URL, xác định secure cookie hoặc chuyển hướng HTTPS, sai giá trị có thể gây redirect loop và thiết lập cookie không đúng. Cần để thành phần ở biên **kiểm soát và thiết lập giá trị trusted**, rồi Nginx áp chính sách phù hợp. Không chuyển nguyên `$http_x_forwarded_proto` từ một peer bất kỳ mà không xác minh.

Ví dụ một hệ thống **chỉ tiếp nhận HTTPS public** tại LB, còn LB chuyển HTTP nội bộ tới Nginx qua mạng riêng và không cho phép bypass, có thể chủ động đặt:

```nginx
# Chỉ đúng khi kiến trúc bảo đảm mọi request hợp lệ đến từ HTTPS public.
proxy_set_header X-Forwarded-Proto https;
```

Nếu có cả HTTP và HTTPS ở phía ngoài, không thể gắn cứng giá trị này. Phải thiết kế cách truyền scheme ban đầu đáng tin, và test cả hai đường đi.

## 7. Cấu hình HTTP proxy hoàn chỉnh minh họa thiết lập, ghi đè và loại bỏ

Ví dụ dưới đây coi Nginx là edge trực tiếp, backend ở `127.0.0.1:9000`, cổng thử `8080`. Dùng để quan sát header và cách override; cần backend chạy nếu muốn nhận response thành công.

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_pass http://api_backend;

            # 1) Host: thiết lập tên host backend dùng.
            proxy_set_header Host $host;

            # 2) Thông tin request: đặt/ghi đè bằng giá trị Nginx kiểm soát.
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Proxy-Name "edge-nginx";

            # 3) Thông tin địa chỉ: giả định client kết nối trực tiếp.
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;

            # 4) Loại bỏ các giá trị do client tự cung cấp.
            proxy_set_header X-Forwarded-Host "";
            proxy_set_header X-Internal-Debug "";
        }
    }
}
```

**Giải thích ý định:**

- `X-Request-ID` và `X-Proxy-Name` cung cấp metadata phục vụ trace/log. Backend có thể dùng request ID để gắn log, nhưng không dùng nó làm yếu tố xác thực.
- `X-Real-IP`/`X-Forwarded-For` lấy IP mà Nginx đã quan sát ở biên. Nếu có LB/CDN phía trước, cấu hình này phải được thay đổi.
- `X-Forwarded-Proto` bằng `http` trong lab cổng 8080; khi Nginx trực tiếp nhận HTTPS, giá trị sẽ là `https`.
- `X-Forwarded-Host` và `X-Internal-Debug` không được chuyển tới backend, kể cả khi client gửi. Đây là ví dụ về xóa header upstream, không phải cấm client gửi request tới Nginx.

Hãy phân biệt **ghi đè request header** với **chặn toàn bộ request**: nếu chỉ muốn loại bỏ một header rủi ro nhưng vẫn xử lý request, `proxy_set_header Header "";` là cơ chế thích hợp. Nếu yêu cầu là từ chối request bất hợp lệ, cần chính sách kiểm tra và `return`/backend validation riêng.

### 7.1. Khi backend cần Host nội bộ

Giả sử upstream ở `10.0.0.10:9000` sử dụng virtual host tên `internal-api.example.test`. Có thể chọn:

```nginx
location /api/ {
    proxy_pass http://10.0.0.10:9000;

    proxy_set_header Host internal-api.example.test;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Điều này khác với `proxy_set_header Host $host;`. Nếu backend tạo redirect tuyệt đối dựa trên Host, cần quyết định rõ có cho phép dùng Host nội bộ hay muốn ứng dụng biết host công khai qua một header được proxy kiểm soát. Không nên xử lý bằng cách tin mọi `X-Forwarded-Host` client gửi.

## 8. WebSocket: trường hợp header Connection và Upgrade

Một số header liên quan **một chặng kết nối** (*hop-by-hop*) không được chuyển tiếp mặc định theo cách giống các end-to-end header. Với WebSocket qua HTTP/1.1, client gửi yêu cầu nâng cấp giao thức qua `Upgrade` và `Connection`; proxy phải gửi các header nâng cấp phù hợp tới upstream.

Một mẫu thường dùng:

```nginx
# Đặt trong http { ... }.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_backend {
    server 127.0.0.1:9001;
}

server {
    listen 8080;
    server_name ws.example.test;

    location /ws/ {
        proxy_pass http://ws_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 1h;
    }
}
```

Đọc cấu hình:

- `$http_upgrade` lấy giá trị header `Upgrade` từ request client.
- `proxy_set_header Upgrade $http_upgrade;` gửi header Upgrade tới backend **khi biến có giá trị**; nếu rỗng, field bị bỏ.
- `map` chọn `Connection: upgrade` cho request có Upgrade, và `Connection: close` ở trường hợp không có.
- `proxy_http_version 1.1` thể hiện rõ giao thức proxy tới backend cho bài thực hành, tránh phụ thuộc default của phiên bản.
- `proxy_read_timeout 1h` là timeout giữa các lần đọc khi backend không gửi dữ liệu; WebSocket nhàn rỗi lâu có thể cần ping/pong phù hợp.

**Không áp cấu hình WebSocket cho mọi API chỉ vì chúng cùng dùng Nginx.** HTTP/2 và HTTP/3 có quy tắc riêng với header hop-by-hop; các phiên bản Nginx và giao thức upstream khác nhau cần cấu hình khác nhau. Chỉ thêm `Upgrade`/`Connection` ở `location` thực sự hỗ trợ upgrade.

## 9. Phối hợp với upstream keepalive và header Connection

Nginx có thể tái sử dụng kết nối HTTP tới backend khi đã cấu hình phù hợp. `Connection: close` có thể cản trở chủ đích keepalive; trong một số cấu hình HTTP/1.1 thường dùng:

```nginx
upstream api_backend {
    server 127.0.0.1:9000;
    keepalive 32;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Connection "";
    }
}
```

Dòng `proxy_set_header Connection "";` khiến Nginx **không gửi trường Connection** tới backend theo cách set header ấy, chứ không yêu cầu tạo một trường `Connection:` rỗng. Khi dùng keepalive, còn phải xét phiên bản Nginx, cơ chế pool, giới hạn backend, idle timeout và chính sách đóng kết nối. Không xem việc xóa header Connection là bảo đảm mọi request đều dùng lại cùng một TCP connection.

Cần hiểu mối quan hệ giữa hai ví dụ:

- WebSocket yêu cầu nâng cấp kết nối đúng cách theo giao thức tương ứng; `Connection: upgrade` thường cần ở luồng HTTP/1.1.
- HTTP API thông thường có thể muốn reuse connection mà không gửi `Connection: close`.
- Hai mục đích có thể khác nhau theo từng `location`; dùng cấu hình thích hợp cho từng loại traffic.

## 10. Những header nên cân nhắc kỹ trước khi can thiệp

### 10.1. Authorization, Cookie và thông tin nhạy cảm

`Authorization` và `Cookie` thường mang ngữ cảnh xác thực. Nếu Nginx thực hiện xác thực ở edge nhưng backend không cần credential người dùng, bạn có thể muốn loại bỏ:

```nginx
# Chỉ dùng khi backend thực sự không cần các credential này.
proxy_set_header Authorization "";
proxy_set_header Cookie "";
```

Nhưng một backend dùng token để phân quyền theo dữ liệu sẽ cần `Authorization` hoặc một cơ chế truyền danh tính được tin cậy. Xóa tùy tiện có thể gây HTTP 401/403 hoặc, nghiêm trọng hơn, làm backend không còn đủ thông tin áp chính sách. Việc thay bằng một header `X-User-ID` tùy ý cũng không bảo đảm an toàn nếu backend nhận request trực tiếp hoặc Nginx chuyển giá trị do client gửi không kiểm soát.

Khi cần mô hình “gateway xác thực, backend tin danh tính đã xác thực”, phải có ranh giới mạng, xác thực giữa các dịch vụ, quy tắc chuẩn hóa header và kiểm tra quyền theo tài nguyên.

### 10.2. Content-Length, Transfer-Encoding, Content-Type

Các header liên quan body có ảnh hưởng đến parsing, streaming và tương thích ứng dụng:

- `Content-Type` cho biết kiểu biểu diễn của nội dung.
- `Content-Length` và `Transfer-Encoding` liên quan đến framing/độ dài dữ liệu HTTP.
- `Expect`, `TE`, `Trailer` và các header kết nối khác có quy tắc giao thức riêng.

Không tự đặt `Content-Length` bằng giá trị bất kỳ hoặc chuyển các header hop-by-hop một cách mù quáng. Nginx và upstream phải nhất quán về framing request; sai khác có thể gây lỗi xử lý hoặc rủi ro request smuggling trong kiến trúc nhiều proxy. Khi cần chỉnh body hoặc giao thức, dùng cơ chế Nginx được hỗ trợ và test với backend, không chỉ đổi header.

### 10.3. Accept-Encoding và cache

Trong một số tình huống proxy cần nhận response không nén từ upstream để áp filter hoặc caching cụ thể:

```nginx
proxy_set_header Accept-Encoding "";
```

Điều này ngăn header `Accept-Encoding` client gửi được chuyển tới upstream; backend có thể chọn trả nội dung không nén. **Đây không phải lời cam kết backend bắt buộc trả không nén**, vì backend có thể có cấu hình riêng. Cần xem `Vary`, cache key, `Content-Encoding`, kích thước response và hiệu năng trước khi áp dụng.

### 10.4. Header do client tự tạo mang tiền tố X-Internal

Không phải header bắt đầu bằng `X-` đều do proxy tạo ra. Client có thể gửi:

```http
X-Internal-User: admin
X-Forwarded-For: 127.0.0.1
X-Verified: true
```

Nếu backend dùng những header này để xác thực mà Nginx không xóa hoặc ghi đè, attacker có thể giả mạo. Bài học cơ bản: **giá trị tin cậy phải do thành phần được tin cậy cấp**, và backend chỉ được chấp nhận khi request đến qua kênh đã kiểm soát.

Có thể xóa header không dùng, sau đó chủ động phát header có nguồn gốc tin cậy:

```nginx
# Đừng nhận dữ liệu giả mạo cho header nội bộ này.
proxy_set_header X-Internal-User "";

# Nếu gateway đã xác thực danh tính, chính sách phát một header
# riêng phải lấy từ kết quả xác thực đã được chứng thực.
```

Không dùng `$http_x_internal_user` như nguồn “đã xác thực”: đó chỉ là giá trị header mà peer gửi đến.

## 11. proxy_pass_request_headers off khác gì proxy_set_header ... ""?

`proxy_pass_request_headers` cho biết Nginx có chuyển **các request header từ client** tới upstream hay không. Mặc định cơ chế này được bật. Khi đặt `off`, những header request client gửi không được chuyển nguyên vẹn; các trường do Nginx chủ động cấu hình bằng `proxy_set_header` vẫn có thể được tạo theo cấu hình.

```nginx
location /internal/ {
    proxy_pass http://127.0.0.1:9000;

    # Không chuyển nguyên nhóm header từ client.
    proxy_pass_request_headers off;

    # Chỉ đặt những header mà backend thực sự yêu cầu.
    proxy_set_header Host internal-api.example.test;
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Proxy-Name "edge-nginx";
}
```

So sánh:

| Cơ chế | Phạm vi | Khi nên cân nhắc |
| --- | --- | --- |
| `proxy_set_header X-Secret "";` | Loại bỏ **một header tên cụ thể** ở request tới upstream | Muốn chặn một trường không nên chuyển |
| `proxy_set_header X-Secret "safe";` | Đặt/ghi đè **một header cụ thể** | Muốn proxy sở hữu giá trị truyền vào |
| `proxy_pass_request_headers off;` | Không chuyển nguyên nhóm header từ request client | Backend có hợp đồng header đầu vào rất hạn chế |
| `add_header X-Debug "x";` | Thêm header ở **response** theo context và status áp dụng | Muốn client nhìn thấy metadata trong response |

`proxy_pass_request_headers off` có thể làm mất `Authorization`, `Cookie`, `Accept`, `Content-Type` hoặc các header khác mà ứng dụng cần. Nó **không phải lựa chọn mặc định hợp lý** cho API có authentication và body phức tạp; nếu dùng phải kiểm thử đầy đủ các phương thức GET/POST/PUT, body và HTTP protocol.

## 12. Kiểm thử header upstream trong lab

### 12.1. Chuẩn bị một endpoint echo header

Để xác nhận chính xác header **backend nhận**, cần một ứng dụng thử trả về hoặc log danh sách request header. Có thể dùng backend echo do nhóm quản lý ở `127.0.0.1:9000` với route minh họa `/api/debug/headers`; route này chỉ nên mở trong lab, không để công khai trong production.

Nginx ví dụ:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;

        proxy_set_header Host $host;
        proxy_set_header X-Proxy-Name "nginx-lab";
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Debug "";
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Giả sử backend có route echo phù hợp, thử:

```bash
sudo nginx -t
sudo nginx -s reload

curl -i \
  -H 'Host: api.example.test' \
  -H 'X-Proxy-Name: client-forged' \
  -H 'X-Debug: from-client' \
  -H 'X-Forwarded-For: 1.2.3.4' \
  'http://127.0.0.1:8080/api/debug/headers'
```

Nếu Nginx là biên trực tiếp và backend có route echo, kỳ vọng:

- Backend nhận `Host: api.example.test`.
- Backend nhận `X-Proxy-Name: nginx-lab`, dù client đã gửi giá trị khác.
- Backend không nhận `X-Debug`.
- Backend nhận `X-Request-ID` do Nginx sinh.
- Backend nhận `X-Forwarded-For` bằng địa chỉ peer mà Nginx thấy (thường là `127.0.0.1` trong bài lab), không phải `1.2.3.4` client tự khai.
- Backend nhận `X-Forwarded-Proto: http` vì bài lab nhận HTTP ở cổng 8080.

Response có thể là 404/502 nếu backend chưa có route echo hoặc chưa chạy; đó không phải bằng chứng rằng `proxy_set_header` không hoạt động.

### 12.2. Đo tác dụng của kế thừa bằng một thay đổi nhỏ

Bắt đầu từ:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Request-ID $request_id;

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Xác nhận backend nhận Host và request ID. Sau đó thêm **một dòng** vào `location`:

```nginx
proxy_set_header X-Lab-Case "local";
```

Chạy `nginx -t`, reload, gọi lại route echo. Quan sát những thiết lập header từ `http` có được kế thừa nữa không. Cuối cùng, thêm lại toàn bộ `Host` và `X-Request-ID` ngay trong location rồi kiểm thử lần thứ ba.

Bài thử này làm rõ quy tắc kế thừa: việc thêm một directive ở cấp con có thể làm thay đổi **cả nhóm header** chứ không chỉ một tên mới.

### 12.3. Kiểm tra cấu hình đã include và log

```bash
# Kiểm tra cấu hình trên đĩa.
sudo nginx -t

# In cấu hình đã đọc, bao gồm các tệp include.
sudo nginx -T

# Sau khi reload, xem log Nginx và ứng dụng echo.
sudo tail -n 100 /var/log/nginx/error.log
```

`nginx -T` hữu ích để tìm nhiều `proxy_set_header` ở `http`, `server` và `location` hoặc những snippet include. Nhưng đầu ra này **không chứng minh các header thực sự được phát**; cần quan sát phía upstream hoặc trace ở một môi trường được kiểm soát. Không chia sẻ đầu ra `nginx -T` nếu chứa đường dẫn secret, tài khoản hay giá trị cấu hình nhạy cảm.

Nếu Nginx đang được quản lý bởi Kubernetes Ingress Controller/API Gateway, cấu hình thực tế có thể do controller sinh ra và ghi đè. Khi đó cần sửa nguồn khai báo/annotation/custom resource tương ứng, không chỉ sửa thủ công tệp sinh ra.

## 13. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần xem | Cách xử lý |
| --- | --- | --- |
| Backend nhận `Host: api_backend` thay vì host công khai | Default `Host $proxy_host` hoặc Host bị ghi đè | Cấu hình `proxy_set_header Host $host` hoặc host cố định phù hợp |
| Không thấy `X-Request-ID` sau khi thêm header trong `location` | Quy tắc kế thừa: cấp con khai báo `proxy_set_header` | Đặt đầy đủ nhóm cần thiết trong location hoặc include snippet |
| Backend còn nhận `X-Forwarded-For` giả | Dùng `$proxy_add_x_forwarded_for` với input XFF chưa tin cậy; backend tin nhầm phần tử | Chuẩn hóa IP tại ranh giới tin cậy và xác định chuỗi trusted proxy |
| Ứng dụng bị redirect loop HTTP/HTTPS | `X-Forwarded-Proto` không phản ánh đúng scheme ban đầu | Xác minh nơi TLS kết thúc, trusted forwarded scheme, backend config |
| WebSocket trả 400/426 hoặc không upgrade | Không truyền Upgrade/Connection phù hợp | Cấu hình map/HTTP version và kiểm tra từng hop |
| Cookie/session hoặc Bearer token không tới ứng dụng | `proxy_set_header Cookie "";` hoặc `Authorization "";` | Chỉ loại bỏ header trên route không cần; kiểm tra luồng auth |
| Backend nhận header đã chủ động đặt `""` | Đang quan sát request khác, location khác, có proxy tiếp theo hoặc backend tự điền | Kiểm tra route đang match, `nginx -T` và log/echo cuối chuỗi |
| Backend không hiểu body POST sau khi tắt forwarding | `proxy_pass_request_headers off` làm thiếu header quan trọng | Khôi phục header cần thiết hoặc bỏ `off`, test body |
| Chỉnh `add_header` nhưng backend không nhận header | `add_header` là response header | Dùng `proxy_set_header` trong request proxy |
| HTTPS upstream lỗi dù Host đã đúng | Host HTTP và TLS SNI khác nhau | Kiểm tra `proxy_ssl_server_name`, `proxy_ssl_name`, cert chain |

Khi điều tra, hãy theo thứ tự: **request vào Nginx → location được chọn → nhóm proxy_set_header có hiệu lực → request tới backend → log và phản hồi của ứng dụng**. Mã 200 đơn lẻ không chứng minh headers an toàn; cần so sánh tên, giá trị, trường bị xóa và ranh giới tin cậy.

## 14. Bài tập thực hành

### Bài tập A — Dự đoán kết quả khi client gửi header trùng tên

Client gửi:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
X-Region: forged
X-Debug: client-value
```

Proxy:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header X-Region "asia";
    proxy_set_header X-Debug "";
    proxy_set_header X-Proxy "nginx";
}
```

**Câu hỏi:** Backend nhận giá trị nào cho `X-Region`, `X-Debug` và `X-Proxy`?

**Đáp án:** `X-Region: asia` thay `forged`; `X-Debug` không được gửi; `X-Proxy: nginx` được thêm. Các header khác còn phụ thuộc default, cấu hình cấp con và các cơ chế proxy liên quan.

### Bài tập B — Sửa lỗi kế thừa

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://127.0.0.1:9000;
            proxy_set_header X-Route "api";
        }
    }
}
```

**Yêu cầu:** sửa sao cho backend vẫn có `Host` và `X-Forwarded-Proto`, đồng thời có `X-Route`.

**Đáp án gợi ý:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Route "api";
}
```

Có thể thay các dòng chung bằng `include` snippet đặt trong chính location.

### Bài tập C — Phân biệt client IP thật và chuỗi XFF

Một client trực tiếp có IP `203.0.113.10` gửi `X-Forwarded-For: 10.0.0.1`. So sánh:

```nginx
# Phương án 1
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

# Phương án 2
proxy_set_header X-Forwarded-For $remote_addr;
```

**Câu hỏi:** Khi Nginx là proxy edge trực tiếp, phương án nào tránh chuyển lại IP client đã tự khai? Khi đặt Nginx sau CDN, cần bổ sung những thông tin gì trước khi chọn?

**Đáp án:** Phương án 2 thay XFF đầu vào bằng IP peer Nginx quan sát; phương án 1 giữ phần `10.0.0.1` rồi nối thêm `203.0.113.10`. Sau CDN/LB cần xác định peer tin cậy, cách xử lý header tại biên, cấu hình realip và đường bypass.

### Bài tập D — Phối hợp header với WebSocket

Client gửi request nâng cấp WebSocket tới `/ws/chat`. Hãy nêu ba directive/biến thường cần trong một reverse proxy Nginx để chuyển việc upgrade tới upstream HTTP/1.1 và lý do không nên copy cấu hình này cho mọi `location`.

**Đáp án định hướng:** `proxy_http_version 1.1;`, `proxy_set_header Upgrade $http_upgrade;` và `proxy_set_header Connection $connection_upgrade;` cùng `map` ở `http`. Cách xử lý nâng cấp kết nối chỉ phù hợp các route yêu cầu, còn API thường và HTTP/2 có ngữ nghĩa khác.

### Bài tập E — Thiết kế hợp đồng header

Một endpoint nội bộ chỉ cần Host cố định, request ID do proxy tạo và token truy cập do gateway đã xác thực. Người dùng có thể truy cập trực tiếp Nginx ngoài edge trong một môi trường thử nghiệm.

**Yêu cầu:** đề xuất cách ngăn client giả `X-Authenticated-User` hoặc `X-Forwarded-For` và trình bày vì sao chỉ đổi tên header không đủ bảo mật.

**Đáp án định hướng:** dùng ranh giới mạng đáng tin; xóa/ghi đè header giả mạo tại proxy edge; chỉ phát danh tính từ kết quả xác thực đã được kiểm chứng, kiểm tra giữa các hop và không để backend nhận request tùy ý từ Internet. Tên header không chứng minh nguồn gốc.

## 15. Checklist vận hành

- [ ] Đã xác định header nào backend cần, giá trị đến từ client hay Nginx, và điều kiện tin cậy của từng trường.
- [ ] Hiểu `proxy_set_header Header value;` có thể tạo/ghi đè trường, còn giá trị rỗng làm trường bị bỏ.
- [ ] Kiểm tra `Host`: muốn dùng `$proxy_host`, `$host`, `$http_host` hay giá trị cố định?
- [ ] Nếu có proxy phía trước, đã xác định nguồn IP và scheme đáng tin; không tin XFF/XFP từ client tùy ý.
- [ ] Đã rà soát kế thừa `proxy_set_header` giữa `http`, `server` và `location`.
- [ ] Chỉ dùng `proxy_pass_request_headers off` khi có hợp đồng header rõ ràng và đã thử các API cần auth/body.
- [ ] Với WebSocket, đã đặt `Upgrade`/`Connection`/HTTP version đúng route; kiểm thử upgrade và kết nối dài.
- [ ] Không tự ý thay `Content-Length`, `Transfer-Encoding` hoặc những header framing nhạy cảm.
- [ ] Chạy `nginx -t`, reload có kiểm soát và dùng backend echo/log để kiểm tra request upstream thực tế.
- [ ] Xác minh không ghi log hoặc chuyển tiếp token, cookie và thông tin riêng tư ngoài mục đích cho phép.

---

### Ghi nhớ

`proxy_set_header` điều khiển **tên và giá trị HTTP request header mà Nginx gửi tới upstream**. Với một header cụ thể, nó có thể thêm mới, ghi đè giá trị client gửi hoặc loại bỏ trường bằng giá trị rỗng. Những chỉ thị này có **quy tắc kế thừa theo nhóm**, vì vậy một dòng mới trong `location` có thể làm mất các thiết lập ở `http` hoặc `server` nếu không được khai báo lại.

Khi xử lý `Host`, IP gốc và các header `X-Forwarded-*`, quan trọng nhất là **nguồn tin cậy của giá trị**. Header do client gửi không trở nên đáng tin chỉ vì mang tên “forwarded” hoặc “internal”. Sau khi cấu hình, kiểm tra bằng `nginx -t` và xác minh ở backend để bảo đảm giá trị đi qua proxy đúng như dự kiến.
