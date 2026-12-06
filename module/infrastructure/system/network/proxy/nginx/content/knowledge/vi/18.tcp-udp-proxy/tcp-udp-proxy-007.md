# TLS termination và TLS passthrough ở tầng stream

## 1. Hai cách đặt điểm kết thúc TLS trong Nginx

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Ngoài HTTP reverse proxy, Nginx còn có **stream module** để chuyển tiếp kết nối TCP và UDP ở tầng transport.

Khi một client mở kết nối TLS tới Nginx, có hai kiến trúc thường gặp:

- **TLS termination:** Nginx sở hữu điểm kết thúc TLS. Nginx nhận handshake, trình bày certificate, giải mã dữ liệu rồi chuyển tiếp luồng TCP đã giải mã tới backend. Nếu cần, Nginx có thể thiết lập một phiên TLS mới ở chặng upstream.
- **TLS passthrough:** Nginx không giải mã TLS. Nó đọc một phần ClientHello để biết thông tin có thể quan sát như SNI hoặc ALPN, chọn backend rồi chuyển tiếp nguyên luồng TLS. Backend mới là nơi kết thúc TLS và trình bày certificate cho client.

Sơ đồ khái quát:

~~~text
A. TLS TERMINATION

Client -- TLS --> Nginx [giải mã TLS]
                       |
                       +-- TCP plaintext --> Backend
                       |
                       +-- TLS mới -------> Backend (nếu bật TLS upstream)


B. TLS PASSTHROUGH

Client ======== TLS nguyên vẹn ========> Nginx stream
                                           |
                                           +== TLS nguyên vẹn ==> Backend
                                                                  [giải mã TLS]
~~~

Điểm đặt TLS termination quyết định **thành phần nào giữ private key, xác minh client certificate, nhìn thấy dữ liệu sau giải mã và chịu trách nhiệm cho TLS policy**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt TLS termination và TLS passthrough ở tầng stream.
- Cấu hình stream server kết thúc TLS bằng listen ssl, certificate và private key.
- Cấu hình TLS passthrough bằng ssl_preread, SNI và proxy_pass.
- Hiểu giới hạn của ClientHello inspection và trường hợp thiếu SNI.
- Phân biệt stream proxy với HTTP reverse proxy và gRPC proxy.
- Mã hóa lại chặng Nginx → backend bằng TLS khi cần.
- Xác định điểm xác minh client certificate trong từng kiến trúc.
- Hiểu PROXY protocol, TCP/UDP và timeout của stream.
- Kiểm thử certificate, SNI, backend selection, logging và lỗi kết nối.

## 2. Stream module hoạt động ở tầng TCP/UDP

Nginx có hai nhóm xử lý cần phân biệt:

| Nhóm | Module/ngữ cảnh | Nginx hiểu gì? | Ví dụ |
| --- | --- | --- | --- |
| HTTP reverse proxy | http {} | HTTP request, method, URI, header, status, cookie và HTTP/2 theo module | Web server, REST API, WebSocket, gRPC |
| TCP/UDP proxy | stream {} | Luồng byte TCP hoặc datagram UDP, trạng thái kết nối và thông tin transport | TLS passthrough, SMTP, database TCP, DNS UDP, MQTT |
| TLS trong stream | Stream SSL module | TLS handshake và dữ liệu TLS ở điểm kết thúc | TCP service có TLS |
| TLS preread trong stream | Stream SSL preread module | Một số trường có thể đọc trong ClientHello, không giải mã phiên TLS | Định tuyến theo SNI/ALPN |

Khối stream {} đặt ở **main context**, cùng cấp với http {}, không đặt bên trong http, server hoặc location của HTTP.

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    # Cấu hình web server và HTTP reverse proxy.
}

stream {
    # Cấu hình TCP/UDP proxy.
}
~~~

Stream proxy chuyển tiếp luồng byte. Nó không tự hiểu HTTP method, URL path, cookie, JSON, protobuf hoặc gRPC method. Vì vậy, stream rất phù hợp để chuyển tiếp một kết nối TLS nguyên vẹn hoặc một giao thức TCP tùy biến, nhưng không thay thế HTTP module khi cần xử lý ở tầng ứng dụng.

### 2.1. Module cần có trong bản Nginx

Các module liên quan thường không được build mặc định trong mọi gói Nginx:

- **Stream core:** --with-stream.
- **Stream SSL:** --with-stream_ssl_module.
- **Stream SSL preread:** --with-stream_ssl_preread_module.

Nhà cung cấp có thể đóng gói module động thay vì build tĩnh. Cần kiểm tra binary thực tế:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Tìm các build option liên quan đến stream, stream_ssl và stream_ssl_preread. Nếu dùng dynamic module, kiểm tra cấu hình load_module ở main context và đúng đường dẫn module của package đang cài.

Stream core và stream SSL module có từ Nginx 1.9.0; SSL preread module có từ **Nginx 1.11.5**. Các module này không được build mặc định theo tài liệu build từ source. Nếu triển khai trên bản Nginx cũ hoặc gói do nhà cung cấp biên dịch, hãy kiểm tra tính năng thực tế thay vì chỉ dựa vào số phiên bản.

Không suy luận module có sẵn chỉ vì lệnh nginx -t trên một cấu hình HTTP cũ thành công. Khi thiếu module, Nginx có thể báo unknown directive stream hoặc unknown directive ssl_preread.

## 3. TLS termination: Nginx giải mã TLS trước khi proxy

Trong kiến trúc termination, Nginx nhận TLS connection từ client và kết thúc handshake tại listener stream. Certificate và private key của hostname được cài ở Nginx.

Ví dụ TCP service dùng TLS ở cổng client 7443:

~~~nginx
stream {
    upstream application_tcp {
        server 10.20.1.11:7000;
        server 10.20.1.12:7000;
    }

    server {
        listen 7443 ssl;

        ssl_certificate     /etc/nginx/tls/service-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/service-privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_connect_timeout 5s;
        proxy_timeout 10m;

        proxy_pass application_tcp;
    }
}
~~~

Luồng xử lý:

1. Client kết nối tới Nginx ở cổng 7443.
2. Nginx trình bày certificate và hoàn tất TLS handshake.
3. Nginx giải mã dữ liệu nhận từ client.
4. Stream proxy chuyển tiếp byte ứng dụng đã giải mã tới backend TCP ở cổng 7000.
5. Dữ liệu backend trả về được Nginx mã hóa lại trong TLS connection gửi cho client.

Trong ví dụ, chặng Nginx → backend là **TCP không mã hóa**. Chỉ dùng cách này khi mạng backend và yêu cầu bảo mật cho phép.

### 3.1. Certificate và private key nằm ở Nginx

Với TLS termination:

- Client xác minh certificate do Nginx trình bày.
- Nginx cần đọc private key tương ứng.
- Nginx lựa chọn TLS protocol/cipher theo cấu hình và thư viện TLS.
- Nginx có thể yêu cầu client certificate nếu bật mTLS.
- Backend không trực tiếp tham gia TLS handshake của client.

File ssl_certificate nên chứa leaf certificate trước, theo sau là intermediate chain phù hợp. ssl_certificate_key phải là private key tương ứng. Bảo vệ khóa theo nguyên tắc quyền tối thiểu; không đặt private key trong repository, web root hoặc log.

### 3.2. Termination không có nghĩa Nginx hiểu giao thức ứng dụng

Dù Nginx đã giải mã TLS, nếu dùng **stream module**, Nginx vẫn xử lý dữ liệu ở tầng byte stream. Nó không tự phân tích HTTP request bên trong.

Ví dụ client gửi HTTPS/HTTP tới một stream TLS listener, Nginx có thể giải mã rồi chuyển byte HTTP plaintext tới backend. Nhưng Nginx stream không tự:

- Chọn location theo /api/ hoặc /admin/.
- Thay đổi HTTP Host, X-Forwarded-For hoặc cookie.
- Thực hiện HTTP authentication.
- Ghi log method, path và HTTP status theo HTTP access log.
- Dùng proxy_cache, proxy_set_header hoặc grpc_pass.

Nếu mục tiêu là kết thúc HTTPS cho website và reverse proxy theo hostname/path, dùng **HTTP module**:

~~~nginx
http {
    upstream web_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.com;

        ssl_certificate /etc/nginx/tls/app-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app-privkey.pem;

        location / {
            proxy_pass http://web_backend;
        }
    }
}
~~~

Đây là HTTP TLS termination, khác với stream TLS termination. Nếu cần HTTP routing, authentication theo URL, header manipulation hoặc gRPC proxy, hãy chọn đúng module ứng dụng.

## 4. Mã hóa lại chặng Nginx tới backend sau termination

Có thể kết thúc TLS phía client tại Nginx rồi tạo một phiên TLS mới tới backend. Đây là mô hình **TLS termination + TLS re-encryption**:

~~~text
Client
  |
  | TLS session 1
  v
Nginx [giải mã TLS session 1]
  |
  | TLS session 2
  v
Backend [giải mã TLS session 2]
~~~

Trong stream module, cấu hình TLS tới upstream bằng các chỉ thị proxy_ssl_*:

~~~nginx
stream {
    upstream secure_application {
        server app-1.internal.example:7443;
        server app-2.internal.example:7443;
    }

    server {
        listen 7443 ssl;

        ssl_certificate /etc/nginx/tls/public-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/public-privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_pass secure_application;

        proxy_ssl on;
        proxy_ssl_server_name on;
        proxy_ssl_name app.internal.example;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 3;

        proxy_connect_timeout 5s;
        proxy_timeout 10m;
    }
}
~~~

Các vai trò:

| Chỉ thị | Vai trò |
| --- | --- |
| listen 7443 ssl | Kết thúc TLS từ client tại Nginx. |
| ssl_certificate | Certificate Nginx trình bày cho client. |
| ssl_certificate_key | Private key tương ứng certificate phía client. |
| proxy_pass | Chọn TCP upstream. |
| proxy_ssl on | Bật TLS trên kết nối Nginx → upstream. |
| proxy_ssl_server_name on | Gửi SNI tới backend TLS. |
| proxy_ssl_name | Tên backend dùng cho SNI và xác minh certificate. |
| proxy_ssl_verify on | Bật xác minh certificate backend. |
| proxy_ssl_trusted_certificate | CA bundle dùng để xác minh certificate backend. |
| proxy_ssl_verify_depth | Độ sâu kiểm tra certificate chain. |

**Không nhầm hai bộ chỉ thị:** ssl_certificate và ssl_certificate_key phục vụ TLS client → Nginx; proxy_ssl_* điều khiển TLS Nginx → backend.

Trong stream module, proxy_ssl mặc định tắt; proxy_ssl_verify và proxy_ssl_server_name cũng mặc định tắt. Nếu backend dùng TLS trong production, hãy bật xác minh certificate và SNI một cách tường minh, đặt proxy_ssl_name đúng SAN và cài CA trust thích hợp. Không tắt xác minh để che lỗi certificate.

## 5. Mutual TLS tại điểm termination

Khi Nginx kết thúc TLS, nó có thể yêu cầu client trình bày certificate và xác minh certificate đó bằng CA tin cậy.

~~~nginx
stream {
    upstream private_tcp_service {
        server 10.20.1.11:7000;
    }

    server {
        listen 7443 ssl;

        ssl_certificate /etc/nginx/tls/server-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/server-privkey.pem;

        ssl_client_certificate /etc/nginx/ca/client-ca.pem;
        ssl_verify_client on;
        ssl_verify_depth 2;

        proxy_pass private_tcp_service;
    }
}
~~~

Trong cấu hình này:

- Nginx trình bày server certificate cho client.
- Client phải gửi certificate được CA phù hợp ký.
- Nginx xác minh certificate client trong TLS handshake.
- Client không có certificate hợp lệ sẽ không hoàn tất được kết nối theo chính sách yêu cầu.

Các biến như $ssl_client_verify, $ssl_client_s_dn và $ssl_client_serial có thể cung cấp thông tin certificate trong stream context cho log hoặc logic cấu hình phù hợp.

### 5.1. Nginx xác minh certificate không đồng nghĩa backend nhận được identity

Vì stream proxy không phân tích giao thức ứng dụng, Nginx không tự thêm HTTP header hoặc gRPC metadata chứa subject certificate vào payload TCP.

Nếu backend cần biết client identity, phải thiết kế một cơ chế rõ ràng, ví dụ:

- Backend tự thực hiện mTLS end-to-end bằng TLS passthrough.
- Dùng giao thức ứng dụng có trường identity được ký/xác thực.
- Dùng một gateway ứng dụng có khả năng chuyển identity theo kênh tin cậy.
- Dùng một cơ chế metadata ngoài băng có xác thực và kiểm soát truy cập.

Không được giả định rằng backend biết client certificate chỉ vì Nginx đã xác minh nó ở chặng trước. Nếu dùng PROXY protocol hoặc một cơ chế truyền identity riêng, backend phải hỗ trợ và xác minh nguồn gửi.

## 6. TLS passthrough: Nginx không giải mã TLS

Trong TLS passthrough, Nginx chuyển tiếp kết nối TCP chứa TLS handshake và dữ liệu mã hóa tới backend. Nginx có thể dùng **SSL preread** để đọc một số trường từ ClientHello trước khi chuyển tiếp.

~~~text
Client
  |
  | TLS ClientHello (SNI, ALPN...)
  v
Nginx stream [đọc ClientHello, không giải mã TLS]
  |
  | Chọn upstream theo SNI
  v
Backend [nhận TLS nguyên vẹn, kết thúc handshake]
~~~

Cấu hình tối thiểu:

~~~nginx
stream {
    upstream app_tls {
        server 10.20.1.11:443;
        server 10.20.1.12:443;
    }

    server {
        listen 443;

        ssl_preread on;
        proxy_pass app_tls;

        proxy_connect_timeout 5s;
        proxy_timeout 1h;
    }
}
~~~

Lưu ý:

- listen 443 **không có** tham số ssl; Nginx không kết thúc TLS.
- ssl_preread on yêu cầu Nginx đọc thông tin cần thiết trong ClientHello.
- proxy_pass chuyển tiếp kết nối TCP tới backend.
- Backend mới trình bày certificate và hoàn tất TLS handshake với client.
- Nginx không có private key của website trong cấu hình passthrough này.

Không thêm ssl_certificate vào server passthrough chỉ vì thấy cổng 443. Nếu bật TLS termination ở listener, kiến trúc đã thay đổi.

## 7. Định tuyến TLS passthrough theo SNI

SNI (Server Name Indication) là extension trong TLS ClientHello, cho phép client nêu hostname mà nó muốn kết nối. Nginx SSL preread module có thể cung cấp giá trị qua biến **$ssl_preread_server_name**.

Một Nginx listener có thể dùng SNI để chọn backend:

~~~nginx
stream {
    map $ssl_preread_server_name $selected_tls_backend {
        api.example.com  api_tls_backend;
        mail.example.com mail_tls_backend;
        db.example.com   db_tls_backend;
        default          fallback_tls_backend;
    }

    upstream api_tls_backend {
        server 10.20.1.11:443;
        server 10.20.1.12:443;
    }

    upstream mail_tls_backend {
        server 10.20.2.11:443;
    }

    upstream db_tls_backend {
        server 10.20.3.11:443;
    }

    upstream fallback_tls_backend {
        server 10.20.9.10:443;
    }

    server {
        listen 443;

        ssl_preread on;
        proxy_pass $selected_tls_backend;

        proxy_connect_timeout 5s;
        proxy_timeout 1h;
    }
}
~~~

Nginx thực hiện:

1. Nhận kết nối TCP.
2. Đọc ClientHello nhờ SSL preread.
3. Lấy hostname trong SNI.
4. Dùng map chọn tên upstream đã khai báo.
5. Chuyển tiếp luồng TCP TLS nguyên vẹn tới upstream đó.
6. Backend nhận handshake gốc và tự trình bày certificate.

### 7.1. map phải dùng giá trị đã kiểm soát

Map phía trên ánh xạ hostname được phép tới các upstream tĩnh. Đây là lựa chọn dễ kiểm soát hơn việc ghép trực tiếp một hostname do client gửi thành địa chỉ upstream tùy ý.

Không biến Nginx thành open proxy bằng cách dùng dữ liệu SNI không tin cậy làm địa chỉ kết nối tùy ý. Chỉ route tới các upstream đã xác định hoặc một tập đích được kiểm soát.

### 7.2. SNI không phải xác thực

Client có thể tự gửi SNI. SNI chỉ giúp định tuyến, không chứng minh client được quyền truy cập hostname hoặc backend.

Backend vẫn phải thực hiện TLS certificate, mTLS, authentication và authorization theo yêu cầu. Một client có thể gửi SNI của dịch vụ khác để thử định tuyến; vì vậy cần firewall, policy, default backend và kiểm soát dịch vụ phía sau.

### 7.3. Trường hợp client không gửi SNI

Nếu ClientHello không có SNI, $ssl_preread_server_name rỗng. Map sẽ đi vào nhánh default.

Cần quyết định rõ:

- Chuyển đến backend mặc định có chính sách an toàn.
- Từ chối kết nối ở tầng mạng/ứng dụng bằng cách định tuyến tới một backend từ chối.
- Dùng IP/port riêng nếu client cũ không hỗ trợ SNI.
- Theo dõi tỷ lệ kết nối không có SNI trước khi thay đổi chính sách.

Không giả định mọi TLS client đều gửi SNI hoặc mọi kết nối trên cổng 443 đều có thể định tuyến theo hostname.

### 7.4. Encrypted ClientHello (ECH)

Với ECH, phần ClientHello chứa tên đích thực có thể được mã hóa. Một thiết bị trung gian chỉ quan sát bên ngoài có thể không nhìn thấy inner SNI. Khi đó, SSL preread không thể dùng tên đã được mã hóa để route theo cách thông thường; nó có thể chỉ thấy outer/public name hoặc không có thông tin phù hợp.

Nếu hệ thống có ECH, thiết kế route cần phối hợp với DNS/ECH configuration và fallback rõ ràng. Không xem SNI preread là cơ chế định tuyến luôn thấy hostname gốc trong mọi cấu hình TLS hiện đại.

## 8. Định tuyến theo ALPN và thông tin ClientHello

Ngoài SNI, SSL preread module có thể đọc:

- **$ssl_preread_alpn_protocols:** danh sách ALPN client quảng bá trong ClientHello.
- **$ssl_preread_protocol:** phiên bản TLS được client quảng bá trong ClientHello.

Biến ALPN có từ **Nginx 1.13.10**; biến protocol có từ **Nginx 1.15.2**. Giá trị protocol biểu diễn phiên bản SSL/TLS cao nhất client hỗ trợ theo ClientHello, không phải kết quả thương lượng cuối cùng với backend.

ALPN (Application-Layer Protocol Negotiation) cho phép client nêu giao thức ứng dụng muốn thương lượng, ví dụ h2 hoặc http/1.1.

Có thể dùng map để route các kết nối có ALPN phù hợp:

~~~nginx
stream {
    map $ssl_preread_alpn_protocols $alpn_backend {
        ~\bh2\b          h2_tls_backend;
        ~\bhttp/1[.]1\b  http1_tls_backend;
        default          fallback_tls_backend;
    }

    upstream h2_tls_backend {
        server 10.20.1.11:443;
    }

    upstream http1_tls_backend {
        server 10.20.2.11:443;
    }

    upstream fallback_tls_backend {
        server 10.20.9.10:443;
    }

    server {
        listen 443;

        ssl_preread on;
        proxy_pass $alpn_backend;
    }
}
~~~

Đây là định tuyến theo danh sách ALPN mà client quảng bá, **không phải bằng chứng backend đã thương lượng thành công giao thức đó**. Backend vẫn quyết định ALPN trong TLS handshake.

### 8.1. Route theo cả SNI và ALPN

Có thể tạo map theo hostname trước, sau đó dùng map khác cho ALPN hoặc thiết kế một map kết hợp biến. Cần kiểm thử các trường hợp:

- Client gửi SNI nhưng không gửi ALPN.
- Client quảng bá cả h2 và http/1.1.
- Client gửi hostname không nằm allowlist.
- Client không gửi SNI.
- Backend không hỗ trợ ALPN mà client yêu cầu.

Đừng suy luận HTTP/2 chỉ từ việc client quảng bá h2. Với TLS passthrough, Nginx không đọc HTTP/2 frames để xác nhận nội dung request.

## 9. So sánh termination và passthrough

| Tiêu chí | TLS termination tại Nginx stream | TLS passthrough qua Nginx stream |
| --- | --- | --- |
| TLS handshake kết thúc ở đâu? | Nginx | Backend |
| Ai trình bày server certificate cho client? | Nginx | Backend |
| Private key server đặt ở đâu? | Nginx | Backend |
| Nginx giải mã payload? | Có, sau TLS handshake | Không |
| Nginx đọc được SNI trước handshake? | Có thể chọn certificate/handshake theo cấu hình TLS phù hợp | Có thể dùng ssl_preread để route |
| Nginx có thể xác minh client certificate? | Có, nếu bật mTLS tại Nginx | Không; backend xác minh trong TLS end-to-end |
| Chặng Nginx → backend | TCP plaintext hoặc TLS mới | Luồng TLS nguyên vẹn |
| Nginx stream hiểu HTTP path/header? | Không | Không |
| Nginx có thể thay HTTP header? | Không trong stream proxy | Không |
| Dùng cùng một certificate ở backend? | Không bắt buộc | Backend phải có certificate phù hợp |
| Phù hợp khi backend cần tự quản TLS? | Ít phù hợp hơn | Phù hợp |
| Có thể tập trung TLS policy ở edge? | Có | Không; backend chịu trách nhiệm TLS |

### 9.1. Chọn termination khi nào?

Phù hợp khi:

- Muốn quản lý certificate tập trung ở edge.
- Muốn xác minh client certificate tại Nginx.
- Muốn giảm tải TLS handshake ở backend.
- Giao thức ứng dụng sau giải mã là một TCP protocol mà stream proxy có thể chuyển tiếp.
- Có yêu cầu re-encrypt tới backend nếu cần bảo vệ chặng nội bộ.

Nếu cần xử lý HTTP semantics sau giải mã, chọn HTTP module thay vì stream termination.

### 9.2. Chọn passthrough khi nào?

Phù hợp khi:

- Backend cần trực tiếp sở hữu private key và TLS policy.
- Muốn giữ TLS end-to-end tới dịch vụ.
- Nhiều ứng dụng có certificate riêng và cần route theo SNI.
- Backend cần tự xác minh client certificate.
- Nginx chỉ cần chọn đích theo SNI/ALPN và chuyển tiếp TCP.

Đổi lại, Nginx không thể áp chính sách dựa trên nội dung đã mã hóa như URL path, HTTP headers, user token hoặc gRPC method.

## 10. TLS passthrough không phải HTTP reverse proxy

Một nhầm lẫn phổ biến là cho rằng sau khi route theo SNI, Nginx có thể route tiếp theo HTTP path.

Ví dụ client truy cập:

~~~text
https://api.example.com/orders/123
~~~

Trong TLS passthrough, Nginx có thể nhìn thấy **api.example.com** trong ClientHello và chuyển kết nối tới backend API. Nhưng /orders/123 nằm bên trong TLS ciphertext. Nginx stream không đọc được path đó.

Tương tự, Nginx không thể dùng stream passthrough để:

- Chọn backend theo HTTP Host header bên trong TLS.
- Route /api/ sang backend A và /admin/ sang backend B.
- Thêm X-Forwarded-For vào HTTP request.
- Xác thực JWT trong HTTP Authorization header.
- Cache response HTTP.
- Route theo gRPC service/method dựa trên HTTP/2 path.

Nếu cần những tính năng này, kết thúc TLS ở HTTP module:

~~~nginx
http {
    upstream api_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    upstream admin_backend {
        server 10.20.2.11:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.com;

        ssl_certificate /etc/nginx/tls/app-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app-privkey.pem;

        location /api/ {
            proxy_pass http://api_backend;
        }

        location /admin/ {
            proxy_pass http://admin_backend;
        }
    }
}
~~~

Với gRPC, dùng HTTP/2 listener và grpc_pass trong HTTP module. Chỉ thị http2 on có từ Nginx 1.25.1; các bản cũ thường dùng tham số http2 trong listen. Stream passthrough có thể chuyển TLS tới gRPC server, nhưng không phân tích gRPC method hoặc metadata.

## 11. PROXY protocol khi Nginx đứng giữa load balancer và backend

Trong một số kiến trúc, Nginx nhận TCP connection từ load balancer. Khi đó địa chỉ peer mà Nginx nhìn thấy có thể là load balancer, không phải client cuối.

PROXY protocol cho phép proxy phía trước gửi metadata về địa chỉ nguồn/đích ở đầu kết nối TCP. Nginx stream có thể:

- Nhận PROXY protocol từ load balancer bằng tham số proxy_protocol ở listener.
- Gửi PROXY protocol tới backend bằng chỉ thị proxy_protocol on.

Ví dụ Nginx nhận PROXY protocol từ load balancer:

~~~nginx
stream {
    upstream tls_backend {
        server 10.20.1.11:443;
    }

    server {
        listen 443 proxy_protocol;

        ssl_preread on;
        proxy_pass tls_backend;
    }
}
~~~

Cấu hình trên giả định **mọi kết nối tới listener này đều đi qua load balancer gửi PROXY protocol**. Client kết nối trực tiếp mà không có PROXY header sẽ không tạo luồng TLS hợp lệ cho listener này.

Ví dụ Nginx gửi PROXY protocol tới backend:

~~~nginx
stream {
    upstream tls_backend {
        server 10.20.1.11:443;
    }

    server {
        listen 443;
        ssl_preread on;

        proxy_protocol on;
        proxy_pass tls_backend;
    }
}
~~~

Backend phải hỗ trợ PROXY protocol và được cấu hình để đọc header này trước dữ liệu giao thức. Nếu backend không hỗ trợ, byte PROXY header có thể làm hỏng TLS handshake.

Trong stream proxy, **proxy_protocol on** gửi PROXY protocol phiên bản 1 ở dạng text. Từ **Nginx 1.31.4**, có thể dùng **proxy_protocol v2** để gửi định dạng binary nếu backend hỗ trợ. Chọn đúng định dạng theo khả năng của backend; không bật v2 chỉ vì listener phía trước có dùng một phiên bản PROXY protocol khác.

### 11.1. PROXY protocol không phải HTTP header

PROXY protocol được gửi ở đầu TCP connection, không nằm trong HTTP header hoặc gRPC metadata. Nó không tự được hiểu bởi mọi backend. Chỉ bật khi backend được cấu hình hỗ trợ cùng phiên bản/format.

### 11.2. Không tin nguồn PROXY protocol tùy ý

Một client có thể tự tạo PROXY header giả nếu được kết nối trực tiếp tới listener chờ PROXY protocol. Chỉ cho phép các load balancer tin cậy kết nối tới cổng đó bằng firewall/security group và thiết kế mạng. Không phơi listener PROXY protocol ra Internet nếu không có ranh giới tin cậy.

## 12. Timeout và vòng đời TCP connection trong stream

Các chỉ thị thường dùng:

| Chỉ thị | Ý nghĩa |
| --- | --- |
| proxy_connect_timeout | Thời gian tối đa để Nginx thiết lập kết nối tới upstream. |
| proxy_timeout | Khoảng thời gian tối đa giữa các thao tác đọc/ghi liên tiếp trên hai phía connection. |
| proxy_socket_keepalive | Bật TCP SO_KEEPALIVE trên socket kết nối tới upstream. |
| proxy_buffer_size | Kích thước buffer dữ liệu proxy trong stream. |
| proxy_half_close | Điều khiển việc hỗ trợ half-close của TCP trong các phiên bản có directive này. |

Ví dụ:

~~~nginx
stream {
    upstream tcp_service {
        server 10.20.1.11:7000;
    }

    server {
        listen 7443 ssl;

        ssl_certificate /etc/nginx/tls/server-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/server-privkey.pem;

        proxy_connect_timeout 5s;
        proxy_timeout 30m;
        proxy_socket_keepalive on;

        proxy_pass tcp_service;
    }
}
~~~

proxy_timeout không phải tổng thời gian sống tối đa của kết nối. Nó điều khiển khoảng thời gian giữa các lần đọc/ghi liên tiếp; một TCP stream có traffic định kỳ có thể tồn tại lâu hơn nhiều.

### 12.1. TCP SO_KEEPALIVE khác proxy_timeout

- proxy_timeout là timeout do Nginx áp dụng cho hoạt động đọc/ghi.
- proxy_socket_keepalive on bật TCP keepalive probes ở tầng hệ điều hành trên socket upstream.
- TCP keepalive không phải application heartbeat.
- TCP keepalive không thay thế timeout của Nginx hoặc health check ứng dụng.

Nếu backend hoặc firewall đóng connection idle sau 60 giây, chỉ bật SO_KEEPALIVE không đảm bảo kết nối sống nếu timer OS chưa gửi probe hoặc middlebox có chính sách riêng.

### 12.2. Connection dài cần capacity planning

TLS passthrough và TCP tunnel có thể giữ socket trong thời gian dài. Tính toán cần xem:

- Số connection đồng thời.
- Số worker và worker_connections.
- File descriptor limit của process và hệ điều hành.
- Socket ở cả client và upstream.
- Memory buffer, TLS state ở backend và Nginx.
- Timeout idle của load balancer/firewall/NAT.
- Backlog, connection rate và reconnect storm.

worker_connections là giới hạn số connection trên mỗi worker, không phải số client cuối cùng một cách đơn giản; một proxy connection thường dùng socket phía client và socket phía upstream.

## 13. UDP proxy và giới hạn so với TLS/TCP

Stream module cũng hỗ trợ UDP proxy. Ví dụ DNS UDP:

~~~nginx
stream {
    upstream dns_servers {
        server 10.20.1.53:53;
        server 10.20.1.54:53;
    }

    server {
        listen 53 udp;

        proxy_timeout 5s;
        proxy_responses 1;

        proxy_pass dns_servers;
    }
}
~~~

UDP không có TCP handshake và không duy trì một connection byte stream theo cùng cách TCP. Nginx tạo trạng thái phiên UDP theo địa chỉ nguồn/đích và thời gian timeout để ghép datagram với upstream.

Lưu ý:

- listen ... udp cần được khai báo cho UDP listener.
- proxy_responses có thể chỉ định số response UDP kỳ vọng cho một phiên trong một số mô hình request/response.
- proxy_timeout kiểm soát thời gian chờ giữa các hoạt động datagram.
- DNS có thể dùng TCP hoặc UDP tùy kích thước, truncation và client behavior.
- TLS thông thường chạy trên TCP; DTLS và QUIC có cơ chế khác. Không bật stream SSL listener TCP rồi giả định nó tự xử lý TLS-over-UDP hoặc QUIC.

HTTP/3/QUIC được xử lý bởi các tính năng HTTP/3 tương ứng của Nginx và build TLS/QUIC, không phải chỉ thị stream ssl thông thường.

## 14. Logging và quan sát stream connection

Stream log format có thể ghi thông tin kết nối:

~~~nginx
stream {
    log_format stream_access
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'protocol=$protocol '
        'status=$status '
        'bytes_sent=$bytes_sent '
        'bytes_received=$bytes_received '
        'session_time=$session_time '
        'upstream_addr=$upstream_addr '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_bytes_sent=$upstream_bytes_sent '
        'upstream_bytes_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-access.log stream_access;

    upstream tls_backend {
        server 10.20.1.11:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass tls_backend;
    }
}
~~~

Một số biến hữu ích:

| Biến | Ý nghĩa |
| --- | --- |
| $remote_addr | Địa chỉ peer kết nối tới Nginx. |
| $protocol | Giao thức transport, ví dụ TCP hoặc UDP. |
| $status | Trạng thái xử lý session ở stream layer. |
| $bytes_sent | Số byte gửi tới client. |
| $bytes_received | Số byte nhận từ client. |
| $session_time | Thời gian session stream tồn tại. |
| $upstream_addr | Địa chỉ upstream được chọn. |
| $upstream_connect_time | Thời gian kết nối upstream. |
| $upstream_bytes_sent | Số byte gửi tới upstream. |
| $upstream_bytes_received | Số byte nhận từ upstream. |

**Stream access log thường được ghi khi session kết thúc.** Với connection TLS/TCP sống lâu, log có thể chỉ xuất hiện sau khi client/backend đóng kết nối hoặc timeout xảy ra. Để theo dõi số connection đang mở theo thời gian thực, kết hợp metrics hệ điều hành, Nginx status/monitoring và số liệu backend.

### 14.1. SNI và log

Biến $ssl_preread_server_name có thể được ghi vào stream log khi SSL preread được bật. Cần cân nhắc quyền riêng tư và dữ liệu hostname; không ghi nội dung nhạy cảm không cần thiết.

Ví dụ:

~~~nginx
stream {
    log_format tls_route
        'remote=$remote_addr '
        'sni=$ssl_preread_server_name '
        'alpn=$ssl_preread_alpn_protocols '
        'protocol=$ssl_preread_protocol '
        'upstream=$upstream_addr '
        'status=$status '
        'session_time=$session_time';

    access_log /var/log/nginx/tls-route.log tls_route;
}
~~~

Log SNI giúp biết vì sao map chọn backend nào. Nếu SNI rỗng, kiểm tra client handshake và nhánh default.

### 14.2. Không thể log HTTP status trong stream passthrough

Khi TLS passthrough, Nginx không giải mã HTTP. Nó không biết backend trả HTTP 200, 404 hay 500. Stream log chỉ phản ánh thông tin kết nối/transport mà Nginx quan sát được. Muốn biết HTTP status hoặc gRPC status, cần telemetry ở backend hoặc một điểm kết thúc TLS có hiểu giao thức ứng dụng.

## 15. Bảo mật và các ranh giới tin cậy

### 15.1. Với TLS termination

- Bảo vệ private key tại Nginx.
- Dùng certificate chain hợp lệ và TLS protocol được hỗ trợ.
- Bật mTLS nếu client certificate là yêu cầu.
- Xác minh TLS upstream nếu mã hóa lại chặng backend.
- Chặn truy cập trực tiếp backend nếu backend chỉ tin Nginx.
- Không giả định stream có thể thêm HTTP header để chuyển identity.
- Log metadata vừa đủ, không ghi payload nhạy cảm.

### 15.2. Với TLS passthrough

- Backend chịu trách nhiệm certificate, private key, TLS policy và mTLS.
- Nginx chỉ dùng thông tin ClientHello có thể đọc để route.
- SNI không phải authentication hoặc authorization.
- Dùng map allowlist và default backend an toàn.
- Không dùng dữ liệu client để tạo upstream tùy ý.
- Hạn chế cổng listener bằng firewall/security group.
- Backend phải có khả năng xử lý trực tiếp TLS và xác thực client nếu cần.

### 15.3. TLS 1.3 và giới hạn quan sát

SSL preread không giải mã TLS 1.3. Nó chỉ đọc thông tin có trong ClientHello. Sau khi handshake tiếp tục, các phần lớn nội dung giao thức được mã hóa. Không thể dùng stream preread để đọc HTTP headers, certificate của server trong TLS handshake hay dữ liệu ứng dụng.

Với ECH, tên SNI thực có thể bị che. Với client không gửi SNI, không thể định tuyến theo hostname. Với ALPN, Nginx chỉ thấy danh sách client đề xuất, không xác nhận giao thức cuối cùng đã thương lượng.

### 15.4. Chống route sai và lộ dịch vụ

- Tạo default upstream riêng cho hostname không được nhận diện.
- Có thể route default tới backend từ chối hoặc endpoint kiểm soát.
- Không dùng default trỏ vào dịch vụ quản trị nhạy cảm.
- Hạn chế upstream có thể truy cập từ Nginx.
- Kiểm soát ai được sửa map/upstream config.
- Theo dõi số kết nối SNI rỗng hoặc hostname không hợp lệ.
- Kiểm tra rằng các backend không thể bị truy cập trực tiếp ngoài thiết kế.

## 16. Lab A: TLS passthrough route theo SNI

Lab này dùng hai TLS backend độc lập. Mỗi backend sở hữu certificate riêng và tự kết thúc TLS. Nginx chỉ đọc SNI và chuyển tiếp TCP.

### 16.1. Sơ đồ

~~~text
Client
  |
  | TLS ClientHello: api.lab.test
  v
Nginx stream :443
  |
  | ssl_preread reads SNI
  v
Map: api.lab.test
  |
  v
Backend A :8443 [TLS termination]

Client
  |
  | TLS ClientHello: mail.lab.test
  v
Nginx stream :443
  |
  | ssl_preread reads SNI
  v
Map: mail.lab.test
  |
  v
Backend B :8443 [TLS termination]
~~~

### 16.2. Điều kiện

- Nginx có stream core và stream SSL preread module.
- Hai backend lab lắng nghe TLS trên cổng 8443.
- Backend A có certificate SAN api.lab.test.
- Backend B có certificate SAN mail.lab.test.
- Nginx lắng nghe cổng 443.
- DNS lab hoặc file hosts trỏ hai hostname về IP Nginx.
- Firewall chỉ cho phép luồng cần thiết trong lab.

### 16.3. Cấu hình stream

~~~nginx
stream {
    map $ssl_preread_server_name $tls_target {
        api.lab.test  api_lab;
        mail.lab.test mail_lab;
        default       fallback_lab;
    }

    upstream api_lab {
        server 127.0.0.1:8443;
    }

    upstream mail_lab {
        server 127.0.0.1:9443;
    }

    upstream fallback_lab {
        server 127.0.0.1:10443;
    }

    log_format sni_lab
        'remote=$remote_addr '
        'sni=$ssl_preread_server_name '
        'protocol=$ssl_preread_protocol '
        'alpn=$ssl_preread_alpn_protocols '
        'upstream=$upstream_addr '
        'session_time=$session_time '
        'status=$status';

    access_log /var/log/nginx/sni-lab.log sni_lab;

    server {
        listen 443;

        ssl_preread on;
        proxy_connect_timeout 5s;
        proxy_timeout 5m;

        proxy_pass $tls_target;
    }
}
~~~

Các cổng 8443, 9443 và 10443 chỉ là giá trị lab. Không để fallback trỏ tới dịch vụ nhạy cảm.

### 16.4. Kiểm tra SNI và certificate backend

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -s reload
~~~

Thử kết nối với hostname:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername api.lab.test \
  -showcerts
~~~

Nếu backend A được chọn, certificate trình bày cho client phải là certificate của backend A. Thử hostname thứ hai:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername mail.lab.test \
  -showcerts
~~~

Kết quả mong đợi là certificate từ backend B. Nginx không có certificate của hai hostname này trong cấu hình passthrough.

### 16.5. Thử thiếu SNI và SNI không xác định

~~~bash
# Không gửi servername.
openssl s_client -connect 127.0.0.1:443

# Gửi hostname không nằm trong map.
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername unknown.lab.test
~~~

Hai trường hợp này đi vào fallback_lab. Kiểm tra log SNI và xác nhận fallback có chính sách an toàn.

### 16.6. Thử lỗi backend

Tạm dừng backend A trong lab, sau đó kết nối api.lab.test. Quan sát:

- Nginx ghi lỗi connect hoặc timeout.
- Backend B vẫn có thể phục vụ hostname mail.
- Nginx không thể hoàn tất TLS thay backend A.
- Client nhận lỗi kết nối do upstream không khả dụng.

Không dừng backend production để thực hiện bài này.

## 17. Lab B: TLS termination tại Nginx stream

Lab này dùng một TCP echo service không TLS ở backend. Client kết nối TLS tới Nginx; Nginx giải mã và chuyển byte plaintext tới echo service.

### 17.1. Sơ đồ

~~~text
TLS client
   |
   | TLS
   v
Nginx stream :7443 [TLS termination]
   |
   | TCP plaintext
   v
TCP echo backend :7000
~~~

### 17.2. Điều kiện

- Nginx có stream core và stream SSL module.
- Có certificate lab cho hostname tcp.lab.test.
- TCP echo backend lắng nghe ở 127.0.0.1:7000.
- Nginx có thể bind 127.0.0.1:7443.
- Client test hỗ trợ TLS và truyền dữ liệu TCP.

### 17.3. Cấu hình

~~~nginx
stream {
    upstream echo_backend {
        server 127.0.0.1:7000;
    }

    log_format termination_lab
        'remote=$remote_addr '
        'protocol=$protocol '
        'status=$status '
        'upstream=$upstream_addr '
        'bytes_in=$bytes_received '
        'bytes_out=$bytes_sent '
        'session_time=$session_time';

    access_log /var/log/nginx/termination-lab.log termination_lab;

    server {
        listen 127.0.0.1:7443 ssl;

        ssl_certificate /etc/nginx/tls-lab/tcp-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls-lab/tcp-privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_connect_timeout 3s;
        proxy_timeout 60s;

        proxy_pass echo_backend;
    }
}
~~~

### 17.4. Kiểm tra handshake và dữ liệu

~~~bash
sudo nginx -t
sudo nginx -s reload

openssl s_client \
  -connect 127.0.0.1:7443 \
  -servername tcp.lab.test
~~~

Sau khi TLS handshake thành công, nhập chuỗi thử nghiệm và xác nhận echo backend trả lại nội dung. Nginx giải mã TLS rồi chuyển byte tới backend. Backend không cần biết TLS ở chặng client, nhưng phải hiểu giao thức plaintext mà lab đang sử dụng.

### 17.5. Thử re-encryption

Nếu backend echo được thay bằng TLS TCP server, thêm:

~~~nginx
proxy_ssl on;
proxy_ssl_server_name on;
proxy_ssl_name echo.internal.example;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca-lab/backend-ca.pem;
~~~

Nginx sẽ tạo một TLS session mới tới backend. Backend cần certificate hợp lệ cho tên được xác minh. Client vẫn nhìn thấy certificate public do Nginx trình bày.

## 18. Troubleshooting: lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| unknown directive stream | Stream module không được build/load | Kiểm tra nginx -V, package và dynamic module. |
| unknown directive ssl_preread | Thiếu stream SSL preread module | Kiểm tra build option --with-stream_ssl_preread_module. |
| unknown directive ssl trong stream server | Thiếu stream SSL module hoặc sai context | Kiểm tra --with-stream_ssl_module và vị trí server. |
| Passthrough trả certificate không mong đợi | SNI map chọn sai backend hoặc backend default certificate | Kiểm tra $ssl_preread_server_name, map và cert backend. |
| Tất cả hostname đi vào default | Client không gửi SNI hoặc map không khớp | Log SNI, kiểm tra hostname và nhánh default. |
| Nginx trả lỗi handshake trong termination | Certificate/key sai, quyền file, protocol hoặc TLS library | Kiểm tra error log, chain, key và nginx -t. |
| Passthrough handshake timeout | Backend không nghe cổng, firewall hoặc route sai | Kiểm tra upstream connectivity và proxy_connect_timeout. |
| Backend TLS nhận dữ liệu không hợp lệ | Đã termination ở Nginx nhưng backend vẫn đợi TLS, hoặc PROXY header không được hỗ trợ | Xác định backend mong plaintext hay TLS; kiểm tra proxy_ssl và PROXY protocol. |
| Backend nhận TLS nhưng không có SNI | Nginx không bật upstream SNI trong mô hình re-encryption | Kiểm tra proxy_ssl_server_name và proxy_ssl_name. |
| TLS verify upstream thất bại | CA, SAN, chain hoặc tên xác minh sai | Kiểm tra proxy_ssl_trusted_certificate, proxy_ssl_name. |
| HTTP path không route đúng trong stream | Stream không đọc được nội dung HTTP đã mã hóa hoặc không có HTTP parser | Dùng HTTP module nếu cần path/header routing. |
| Client certificate không được backend thấy | Nginx đã terminate TLS và stream không tự truyền identity vào app protocol | Dùng passthrough hoặc thiết kế kênh identity tin cậy riêng. |
| PROXY protocol làm handshake hỏng | Một phía gửi PROXY header, phía kia không mong đợi | Bật/tắt đồng bộ và giới hạn peer được tin cậy. |
| Connection đóng sau thời gian idle | proxy_timeout, backend hoặc middlebox idle timeout | Đối chiếu timeout và heartbeat của giao thức. |
| UDP query không có response | Sai listen udp, upstream, proxy_responses hoặc timeout | Kiểm tra datagram flow và log stream. |
| Stream access log chưa xuất hiện | Session chưa kết thúc | Kiểm tra connection đang mở và metrics realtime. |
| SNI không đúng khi dùng ECH | Inner ClientHello name được mã hóa | Kiểm tra ECH/public name và fallback route. |

### Quy trình chẩn đoán

1. Xác định listener thuộc http hay stream.
2. Xác định Nginx có stream core, stream SSL và SSL preread module cần thiết không.
3. Xác định ai là TLS endpoint: Nginx hay backend.
4. Với passthrough, kiểm tra SNI, ALPN, nhánh map và default backend.
5. Với termination, kiểm tra certificate, key, protocol và quyền đọc.
6. Nếu re-encrypt, kiểm tra proxy_ssl, SNI, verify và CA trust.
7. Xác nhận backend mong đợi plaintext, TLS hay PROXY protocol.
8. Kiểm tra proxy_connect_timeout, proxy_timeout và idle timeout của middlebox.
9. Dùng openssl s_client để xác định certificate client thực sự nhìn thấy.
10. Kiểm tra stream access/error log và số byte/session duration.
11. Nếu cần HTTP path/header hoặc gRPC method routing, xác định lại module và điểm TLS termination.
12. Không dùng SNI hoặc IP client làm bằng chứng xác thực người dùng.

## 19. Checklist thiết kế trước production

### Với TLS termination

- Nginx có stream SSL module hoặc dùng đúng HTTP module theo nhu cầu.
- Certificate SAN bao phủ hostname client dùng.
- Private key được bảo vệ và Nginx có quyền đọc.
- TLS protocol/cipher phù hợp chính sách và thư viện TLS.
- Nếu cần mTLS, CA client và ssl_verify_client được cấu hình đúng.
- Chặng upstream plaintext chỉ dùng khi được phép; nếu cần, bật TLS re-encryption.
- Khi re-encrypt, bật xác minh certificate backend, SNI và CA trust.
- Backend được giới hạn truy cập, không bỏ qua ranh giới tin cậy.
- Logging và monitoring không làm lộ dữ liệu nhạy cảm.

### Với TLS passthrough

- Nginx có stream SSL preread module.
- Client gửi SNI hoặc có phương án route khi SNI rỗng.
- Map chỉ chọn các upstream đã được kiểm soát.
- Default backend có hành vi an toàn.
- Backend tự sở hữu certificate/key và TLS policy.
- Backend thực hiện mTLS/authentication nếu cần.
- Hiểu rằng Nginx không đọc được HTTP headers/path hay gRPC metadata bên trong TLS.
- ECH/ALPN và client cũ được kiểm thử.
- Firewall giới hạn cổng/backend và không biến SNI thành open proxy.
- Có metric cho số kết nối, session duration, upstream failures và SNI không xác định.

## 20. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Chọn kiến trúc

Một tổ chức có ba dịch vụ TLS riêng: API, mail và database. Mỗi backend cần giữ certificate và mTLS policy của riêng nó. Hãy thiết kế TLS passthrough route theo SNI, map hostname tới ba upstream và mô tả default route.

### Bài 2. Termination và re-encryption

Một dịch vụ cần Nginx quản lý certificate public nhưng yêu cầu mã hóa cả mạng nội bộ. Viết cấu hình stream termination ở client và TLS re-encryption tới backend. Giải thích vai trò của hai bộ certificate/key và CA trust.

### Bài 3. HTTP path routing

Một nhóm muốn dùng stream TLS passthrough để route /api/ tới backend A và /admin/ tới backend B. Giải thích tại sao không thể làm việc này khi TLS chưa được giải mã. Đề xuất cấu hình HTTP module sau khi termination.

### Bài 4. Không có SNI

Một client cũ không gửi SNI. Hãy mô tả giá trị của $ssl_preread_server_name, nhánh map được chọn và các phương án hỗ trợ client này.

### Bài 5. Client certificate

Trong mô hình passthrough, backend cần xác minh client certificate. Thành phần nào thực hiện việc đó? Nếu chuyển sang termination tại Nginx, vì sao backend không tự động biết certificate của client?

### Bài 6. PROXY protocol

Load balancer gửi PROXY protocol tới Nginx và Nginx cần gửi tiếp tới backend. Hãy viết hai phía cấu hình và giải thích hậu quả khi một phía không được cấu hình hỗ trợ.

### Bài 7. TLS upstream verification

Nginx kết thúc TLS ở edge và kết nối tới backend TLS có certificate cho service.internal.example. Hãy chọn proxy_ssl_server_name, proxy_ssl_name, proxy_ssl_verify và trusted certificate phù hợp. Vì sao tắt verify không phải cách sửa đúng?

### Bài 8. ECH và ALPN

Một client gửi ECH và ALPN h2. Giải thích dữ liệu nào SSL preread có thể quan sát, dữ liệu nào có thể bị che, và vì sao ALPN client quảng bá không chứng minh backend đã chọn HTTP/2.

### Bài 9. Timeout và capacity

Một dịch vụ giữ 40.000 TCP connections dài. Hãy lập kế hoạch kiểm tra worker_connections, file descriptor, memory, proxy_timeout, heartbeat, NAT idle timeout và reconnect storm.

### Câu hỏi tự kiểm tra

1. TLS termination khác TLS passthrough ở điểm nào?
2. Với termination, certificate server được trình bày bởi thành phần nào?
3. Với passthrough, ai kết thúc TLS handshake?
4. stream {} đặt ở context nào trong Nginx?
5. Stream module khác HTTP module về khả năng đọc request như thế nào?
6. ssl_preread on giải mã toàn bộ TLS traffic hay chỉ đọc ClientHello?
7. $ssl_preread_server_name lấy giá trị từ đâu?
8. Vì sao SNI không phải authentication?
9. Nếu client không gửi SNI, map sẽ xử lý ra sao?
10. ECH ảnh hưởng định tuyến theo SNI như thế nào?
11. ALPN có thể giúp route dựa trên thông tin nào?
12. Vì sao stream passthrough không thể route theo HTTP path?
13. proxy_ssl on dùng ở chặng nào?
14. ssl_certificate khác proxy_ssl_certificate ở điểm nào?
15. Khi nào cần proxy_ssl_verify on?
16. Ai xác minh client certificate trong TLS passthrough?
17. Vì sao stream termination không tự thêm HTTP header chứa client identity?
18. PROXY protocol được truyền ở đâu trong TCP connection?
19. Vì sao listener chờ PROXY protocol không thể nhận client kết nối trực tiếp bình thường?
20. proxy_timeout có phải tổng thời gian sống tối đa của connection không?
21. TCP SO_KEEPALIVE khác proxy_timeout như thế nào?
22. UDP proxy khác TCP stream ở mô hình session ra sao?
23. Vì sao stream access log có thể chỉ xuất hiện khi connection kết thúc?
24. Khi cần HTTP/gRPC routing, nên chọn module nào?

## 21. Kiến thức cần ghi nhớ

- **TLS termination** kết thúc TLS tại Nginx. Nginx sở hữu certificate/private key phía client, giải mã dữ liệu rồi chuyển tiếp TCP plaintext hoặc thiết lập TLS mới tới backend.
- **TLS passthrough** giữ nguyên TLS stream tới backend. Nginx không sở hữu private key của backend và không giải mã application data.
- **Stream module** làm việc ở tầng TCP/UDP. Dù đã termination TLS ở stream, Nginx vẫn không tự hiểu HTTP method, path, header hoặc gRPC metadata.
- **SSL preread** đọc một số thông tin trong ClientHello như SNI, ALPN và protocol để định tuyến; nó không giải mã TLS.
- **SNI không phải danh tính xác thực.** Dùng map allowlist và default route an toàn; xử lý client không có SNI và ECH.
- Với TLS re-encryption, proxy_ssl on, SNI, proxy_ssl_name, CA trust và proxy_ssl_verify on bảo vệ chặng Nginx → backend.
- mTLS được xác minh tại nơi kết thúc TLS. Passthrough để backend xác minh client certificate; termination tại Nginx chuyển trách nhiệm xác minh tới Nginx.
- PROXY protocol truyền địa chỉ peer ở đầu TCP connection, không phải HTTP header. Hai đầu phải hỗ trợ và chỉ tin nguồn gửi được kiểm soát.
- proxy_timeout là khoảng chờ giữa các thao tác đọc/ghi, không phải giới hạn tổng thời gian sống của TCP session.
- UDP proxy có mô hình datagram/session riêng; TLS TCP, DTLS và QUIC không phải cùng một cơ chế.
- Khi cần HTTP path/header routing hoặc gRPC method/metadata routing, hãy dùng HTTP module và kết thúc TLS ở lớp có khả năng hiểu giao thức ứng dụng.

### Tài liệu chính thức để đối chiếu

- Nginx — Stream core module: https://nginx.org/en/docs/stream/ngx_stream_core_module.html
- Nginx — Stream SSL module: https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html
- Nginx — Stream SSL preread module: https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html
- Nginx — Stream proxy module: https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html
- Nginx — Stream upstream module: https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html
- RFC 6066 — TLS Server Name Indication: https://www.rfc-editor.org/rfc/rfc6066
- RFC 7301 — TLS Application-Layer Protocol Negotiation: https://www.rfc-editor.org/rfc/rfc7301

Các địa chỉ, certificate, cổng và timeout trong ví dụ chỉ để minh họa. Khi triển khai, xác nhận Nginx build/module, TLS library, khả năng của client/backend và ranh giới mạng; kiểm thử riêng từng hostname, SNI, ALPN, default route và chặng TLS upstream.
