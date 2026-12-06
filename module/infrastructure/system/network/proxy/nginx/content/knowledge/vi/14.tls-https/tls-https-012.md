# Xác minh chứng thư upstream bằng proxy_ssl_verify và CA tin cậy

Khi Nginx nhận một request HTTPS từ trình duyệt, kết nối **client → Nginx** có thể đã được mã hóa và xác thực bằng chứng thư của website. Nhưng nếu Nginx tiếp tục chuyển request sang backend bằng **proxy_pass https://...**, một kết nối TLS **Nginx → upstream** hoàn toàn mới được tạo ra. Chính Nginx lúc này là **TLS client** và phải quyết định có tin chứng thư mà upstream trình bày hay không.

Một lỗi cấu hình nghiêm trọng là nghĩ rằng chỉ cần sử dụng **https://** trong proxy_pass thì Nginx đã xác minh danh tính backend. Với HTTP proxy module, **proxy_ssl_verify mặc định là off**: nếu không bật xác minh và cấu hình tập CA tin cậy, đường truyền có thể được mã hóa nhưng Nginx chưa thực hiện kiểm tra chứng thư upstream như một TLS client an toàn cần làm. Điều này để ngỏ nguy cơ kết nối sai đích hoặc bị can thiệp trong những mô hình đe dọa thích hợp.

Bài thuộc chương **TLS và HTTPS**, module **NETWORK_PROXY_NGINX**. Người học sẽ cấu hình **proxy_ssl_verify**, **proxy_ssl_trusted_certificate**, **proxy_ssl_name**, **proxy_ssl_server_name** và **proxy_ssl_verify_depth**; phân biệt chứng thư frontend với chứng thư upstream; kiểm tra chuỗi CA, SAN, SNI; chẩn đoán 502 khi TLS handshake thất bại; và thực hành với CA nội bộ. Các khái niệm này gắn với Nginx làm web server/reverse proxy, virtual host, upstream load balancing, DNS, cache, WebSocket, gRPC, logging và kiểm soát kết nối đến backend.

## 1. Hai chặng TLS phải được xét độc lập

Giả sử người dùng truy cập **https://shop.example.test/api/orders** và Nginx gọi backend **https://orders.service.internal:8443**.

~~~mermaid
flowchart LR
    C["Browser<br/>TLS client"] -->|"TLS #1: HTTPS :443<br/>kiểm tra shop.example.test"| N["Nginx<br/>TLS server ở frontend<br/>TLS client ở upstream"]
    N -->|"TLS #2: HTTPS :8443<br/>phải kiểm tra orders.service.internal"| B["Backend API<br/>TLS server"]
    B --> DB[("Dữ liệu")]
~~~

Hai phiên TLS có **chứng thư, khóa riêng, tên máy chủ, cấu hình và ranh giới tin cậy riêng**.

| Thuộc tính | Client → Nginx | Nginx → upstream |
| --- | --- | --- |
| Vai trò Nginx | TLS server | **TLS client** |
| Bên cung cấp chứng thư server | Nginx | **Backend** |
| Tên cần xác minh | shop.example.test | **orders.service.internal** |
| Chứng thư/khóa phục vụ | ssl_certificate, ssl_certificate_key | Backend tự cấu hình certificate/key |
| Nginx xác minh peer bằng | Thường do client/browser xác minh Nginx | **proxy_ssl_verify**, CA tin cậy, tên chứng thư |
| CA tin cậy | Trust store của client/browser | **proxy_ssl_trusted_certificate** của Nginx |
| SNI tới peer | Browser gửi SNI tới Nginx | Nginx có thể gửi SNI qua **proxy_ssl_server_name** |

**Kết nối client → Nginx được bảo vệ tốt không tự bảo đảm kết nối Nginx → backend cũng được bảo vệ tốt.** Ngược lại, nếu Nginx dùng HTTP plaintext tới backend, không có TLS upstream để proxy_ssl_verify kiểm tra.

### 1.1. TLS mã hóa và TLS xác thực là hai yêu cầu khác nhau

Một kết nối HTTPS có thể thực hiện mã hóa trong khi phía client không xác minh đầy đủ **danh tính của server**. Trong trường hợp Nginx proxy đến một HTTPS upstream nhưng tắt proxy_ssl_verify, cấu hình không bảo đảm chứng thư được ký bởi CA tin cậy và tên trong chứng thư khớp server mong muốn.

Để xác thực upstream đúng, Nginx cần:

1. Nhận chứng thư và chuỗi trung gian do upstream trình bày.
2. Xây dựng đường tin cậy từ chứng thư đó tới một **CA được cấu hình tin cậy**.
3. Kiểm tra các điều kiện chứng thư áp dụng: chữ ký, thời hạn, ràng buộc CA và mục đích sử dụng liên quan.
4. Kiểm tra **hostname** được cấu hình để xác minh khớp danh tính trong chứng thư (thường SAN DNS/IP).
5. Chỉ gửi/tiếp tục request qua kết nối TLS sau khi handshake và chính sách xác minh thành công.

Chỉ có **proxy_pass https://...** giải quyết việc dùng TLS, chưa giải quyết toàn bộ danh sách trên.

## 2. CA, chứng thư leaf, intermediate và chuỗi tin cậy

Một backend có thể trình bày chuỗi:

~~~text
Chứng thư server (leaf)
  Subject/SAN: DNS:orders.service.internal
  Issuer: Company Issuing CA
       |
       v
Intermediate CA
  Subject: Company Issuing CA
  Issuer: Company Root CA
       |
       v
Root CA (trust anchor)
  Subject: Company Root CA
  Được Nginx tin một cách tường minh
~~~

Thông thường:

- **Leaf certificate** là chứng thư của backend, có khóa riêng tương ứng được backend giữ bí mật. Chứng thư này chứa hoặc được xác minh theo các định danh trong **Subject Alternative Name (SAN)**.
- **Intermediate certificate** do một CA trung gian phát hành. Backend nên cung cấp các chứng thư trung gian cần thiết cùng leaf để client xây dựng được chain.
- **Root CA** hoặc tập trust anchor phù hợp do phía Nginx lựa chọn. Đây là gốc của quan hệ tin cậy.
- **CA bundle** là tệp PEM chứa các chứng thư CA được phép tin. Không phải cứ có tên file chứa "ca" là tệp ấy đúng hoặc an toàn.

Khi dùng private PKI, có thể chỉ tin **CA nội bộ chuyên phát hành chứng thư backend** thay vì một trust store quá rộng. Nhưng việc thu hẹp trust store cần gắn với cơ chế cấp phát, gia hạn và rotation được tổ chức quản lý.

### 2.1. Backend phải gửi đủ chain, Nginx phải tin đúng CA

Một chuỗi triển khai đúng thường có:

~~~text
Trên backend:
  server-fullchain.pem = leaf + intermediate(s)
  server.key           = private key của leaf

Trên Nginx proxy:
  upstream-ca.pem      = root CA hoặc CA bundle được tin
~~~

Trong cấu hình backend Nginx (nếu backend cũng dùng Nginx):

~~~nginx
server {
    listen 8443 ssl;
    server_name orders.service.internal;

    ssl_certificate     /etc/nginx/tls/orders-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/orders.key;

    location /health {
        return 200 "backend ready\n";
    }
}
~~~

Trên Nginx proxy, **proxy_ssl_trusted_certificate** trỏ tới CA bundle để **xác minh**, không phải chứng thư frontend dùng để **phục vụ** website. Việc backend có gửi đủ intermediate hay không rất quan trọng: dù root CA đã tin, một leaf thiếu các intermediate cần thiết vẫn có thể gây lỗi xây dựng chuỗi.

### 2.2. SAN là danh tính cần so với tên upstream

Ví dụ chứng thư backend có:

~~~text
Subject Alternative Name:
    DNS:orders.service.internal
    DNS:orders-api.service.internal
~~~

Nếu Nginx kết nối tới IP **10.20.0.11** nhưng xác minh tên **orders.service.internal**, chứng thư phải hợp lệ với **orders.service.internal**. Một chứng thư chỉ có **DNS:other.service.internal** sẽ không hợp lệ cho tên đó dù hai tên cùng trỏ tới một IP.

Khi xác minh bằng **IP address**, chứng thư cần có **IP SAN** phù hợp; một SAN kiểu DNS chứa chuỗi "10.20.0.11" không nên được coi là chứng thư IP đúng chuẩn. Thiết kế thường dễ vận hành hơn khi dùng một **tên DNS ổn định** làm danh tính TLS, trong khi địa chỉ backend có thể thay đổi.

## 3. Những chỉ thị Nginx quyết định xác minh upstream

Trong HTTP proxy module, các chỉ thị quan trọng sau được đặt ở ngữ cảnh **http**, **server** hoặc **location** phù hợp.

| Chỉ thị | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| **proxy_pass https://...** | Dùng TLS để kết nối tới upstream HTTP | Không tự bật kiểm tra chứng thư |
| **proxy_ssl_verify on;** | Bật xác minh chứng thư HTTPS upstream | Mặc định thông thường là **off** |
| **proxy_ssl_trusted_certificate /path/ca.pem;** | Tệp PEM chứa các CA được tin khi xác minh upstream | Phải được quản trị và đọc được bởi Nginx |
| **proxy_ssl_verify_depth 2;** | Đặt giới hạn độ sâu chain khi xác minh | Cần phù hợp số tầng CA thực tế |
| **proxy_ssl_server_name on;** | Cho phép gửi TLS SNI khi kết nối upstream | Mặc định thông thường là **off** |
| **proxy_ssl_name orders.service.internal;** | Tên được dùng để xác minh chứng thư và làm server name cho SNI | Mặc định liên quan tới **$proxy_host** |
| **proxy_ssl_protocols TLSv1.2 TLSv1.3;** | Giới hạn phiên bản TLS cho kết nối upstream | Phụ thuộc Nginx/OpenSSL và chính sách hệ thống |
| **proxy_ssl_certificate /path/client.crt;** | Chứng thư client mà Nginx cung cấp cho upstream nếu cần mTLS | Không thay thế proxy_ssl_trusted_certificate |
| **proxy_ssl_certificate_key /path/client.key;** | Khóa riêng cho chứng thư client ở chặng upstream | Bảo vệ quyền đọc và rotation |

Hai phần phải được bật và thiết lập đồng thời cho chính sách xác minh:

~~~nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-roots.pem;
~~~

Nhưng để xác minh **đúng server**, còn phải kiểm tra **proxy_ssl_name** và cách gửi SNI. Nếu Nginx dùng một **upstream group** tên **orders_pool**, tên này thường **không có trong SAN của backend**; lúc đó phải chỉ định tên định danh thực.

### 3.1. Những giá trị mặc định dễ khiến triển khai sai

Các giá trị cần đặc biệt chú ý ở cấu hình proxy HTTP thông thường:

~~~text
proxy_ssl_verify           off
proxy_ssl_server_name      off
proxy_ssl_verify_depth     1
proxy_ssl_name             $proxy_host
~~~

Tùy bản Nginx và OpenSSL, mặc định phiên bản TLS hoặc các tính năng khác có thể thay đổi. Khi cần độ tin cậy ở production, hãy **khai báo chính sách mong muốn một cách tường minh** và xác nhận với bản chạy thực tế; không dựa vào giả định rằng mọi HTTPS client đều tự xác minh chứng thư.

## 4. Cấu hình tối thiểu an toàn khi proxy_pass trỏ trực tiếp hostname

Giả sử:

- Backend cung cấp HTTPS ở **orders.service.internal:8443**.
- Chứng thư backend có SAN **DNS:orders.service.internal**.
- Backend gửi đủ leaf và intermediate cần thiết.
- Nginx có tệp **/etc/nginx/ca/upstream-roots.pem** chứa CA gốc phù hợp.
- Backend chỉ có thể được gọi từ các proxy được phép.

Ví dụ trong ngữ cảnh **http**:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        proxy_pass https://orders.service.internal:8443;

        # Xác minh chứng thư TLS do backend trình bày.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-roots.pem;
        proxy_ssl_verify_depth 2;

        # Gửi SNI và đối chiếu đúng danh tính DNS của backend.
        proxy_ssl_server_name on;
        proxy_ssl_name orders.service.internal;

        # Header HTTP là một khía cạnh khác với xác minh TLS.
        proxy_set_header Host orders.service.internal;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

Ở đây, **ssl_certificate** của server block phục vụ **client → Nginx**, còn **proxy_ssl_trusted_certificate** được dùng ở **Nginx → backend**. Hai chỉ thị không thể thay thế nhau. Nếu chứng thư frontend hợp lệ nhưng upstream dùng chứng thư sai CA, request vẫn có thể bị Nginx từ chối khi proxy và client nhận lỗi gateway.

Với **proxy_pass https://orders.service.internal:8443** trực tiếp, tên mặc định mà Nginx dùng để xác minh thường dựa trên hostname proxy_pass; vẫn nên cấu hình rõ **proxy_ssl_name** khi muốn một hợp đồng định danh dễ kiểm tra, nhất là khi triển khai phát triển thành upstream group hoặc dùng biến.

### 4.1. HTTPS upstream là một kết nối mới, không dùng lại chứng thư frontend

Nginx không chuyển nguyên kết nối TLS giữa browser và backend khi thực hiện **HTTP reverse proxy** có TLS termination. Nó giải mã HTTP phía frontend, tạo request HTTP tới upstream rồi mã hóa qua một kết nối TLS mới. Vì thế:

- Có thể dùng **hai CA khác nhau** ở hai chặng.
- Có thể có **hai hostname khác nhau**, shop.example.test và orders.service.internal.
- Browser không thể tự kiểm tra chứng thư backend trong mô hình TLS termination này.
- Nginx phải tự bảo vệ đường upstream theo chính sách tổ chức.

Nếu muốn browser trực tiếp kết thúc TLS với backend, đó là bài toán **TLS passthrough** bằng stream/TCP hoặc kiến trúc khác, không phải chỉ bật proxy_ssl_verify.

## 5. Host header, SNI và tên xác minh chứng thư là ba khái niệm

Đây là điểm gây lỗi 502 phổ biến nhất khi backend đặt sau **upstream group**, dùng IP, hoặc nhiều virtual hosts cùng IP.

| Thuộc tính | Tầng giao thức | Cấu hình/biến Nginx | Ai dùng? |
| --- | --- | --- | --- |
| **Host** | HTTP header | proxy_set_header Host ... | Ứng dụng hoặc HTTP virtual host |
| **SNI** | TLS ClientHello | proxy_ssl_server_name on; và proxy_ssl_name | TLS server chọn certificate/config |
| **Tên dùng xác minh** | Chính sách TLS của Nginx | proxy_ssl_name | Nginx so với tên trong chứng thư upstream |
| **Địa chỉ kết nối** | TCP/IP | IP của server upstream | Hệ điều hành kết nối tới peer thực |

Chúng có thể giống nhau trong ứng dụng đơn giản, nhưng không bắt buộc:

~~~text
TCP destination:       10.20.0.11:8443
TLS SNI:               orders.service.internal
TLS verified name:     orders.service.internal
HTTP Host:             orders.service.internal
~~~

### 5.1. Vì sao proxy_set_header Host không tự sửa lỗi TLS?

~~~nginx
proxy_set_header Host orders.service.internal;
~~~

Đó là **HTTP header**, thường chỉ được gửi sau khi TLS handshake upstream hoàn tất. Nếu Nginx đang xác minh chứng thư theo tên **orders_pool** và không khớp SAN, TLS handshake/xác minh có thể thất bại **trước khi backend nhận được Host**. Chỉnh Host không thay thế việc chỉnh **proxy_ssl_name**.

Ngược lại, nếu TLS đã hợp lệ nhưng ứng dụng backend cần một Host khác để chọn route, chỉ đặt proxy_ssl_name cũng **không tự thay header Host**. Phải tách hai mục tiêu: **xác thực danh tính TLS** và **định tuyến HTTP**.

### 5.2. SNI giúp backend chọn đúng chứng thư

Backend có thể phục vụ hai hostname qua cùng IP:

~~~text
10.20.0.11:8443
    SNI orders.service.internal  -> certificate orders
    SNI users.service.internal   -> certificate users
    không có SNI                -> default certificate
~~~

Nếu Nginx không gửi SNI và default certificate không chứa **orders.service.internal**, việc xác minh có thể thất bại dù root CA đã đúng. Thêm:

~~~nginx
proxy_ssl_server_name on;
proxy_ssl_name orders.service.internal;
~~~

giúp Nginx gửi tên TLS phù hợp và xác minh danh tính mong muốn. **SNI là dữ liệu định tuyến TLS, không phải bằng chứng danh tính của backend**; bước xác minh chứng thư bằng CA và hostname vẫn bắt buộc.

## 6. Trường hợp upstream group: tên pool không phải tên trong SAN

Ví dụ một upstream có hai instance cùng cung cấp dịch vụ orders:

~~~nginx
# Đặt trong http { ... }.
upstream orders_pool {
    server 10.20.0.11:8443 weight=2;
    server 10.20.0.12:8443 weight=1;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        proxy_pass https://orders_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Cả hai instance phải trình bày chứng thư hợp lệ cho
        # một danh tính dịch vụ chung.
        proxy_ssl_name orders.service.internal;
        proxy_ssl_server_name on;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host orders.service.internal;
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

Nếu không thiết lập **proxy_ssl_name**, Nginx thường lấy tên từ **$proxy_host**. Với **proxy_pass https://orders_pool**, đó có thể là **orders_pool**, không nằm trong SAN của chứng thư do backend trình bày. Kết quả là **certificate verify failed** mặc dù IP, cổng, TLS protocol và CA đều hợp lệ.

### 6.1. Mỗi server phải có chứng thư phù hợp với danh tính chung

Với cấu hình trên:

~~~text
10.20.0.11:8443 -> cert SAN: orders.service.internal
10.20.0.12:8443 -> cert SAN: orders.service.internal
~~~

Cả hai backend có thể dùng **chứng thư khác nhau**, thậm chí được cấp ở các thời điểm khác nhau, miễn là mỗi chứng thư đều có chain tin cậy, tên phù hợp và policy TLS hợp lệ. Không bắt buộc chia sẻ **cùng một private key** giữa hai instance; việc tách chứng thư/khóa riêng có thể giảm ảnh hưởng khi một node bị lộ khóa.

Nếu một backend chỉ có chứng thư **orders-b.internal** không chứa SAN cho **orders.service.internal**, request được cân bằng đến node đó có thể lỗi 502, tạo hiện tượng “lúc được lúc không”. Đây là lỗi nhất quán chứng thư của pool, không thể sửa đúng bằng việc tắt proxy_ssl_verify.

### 6.2. SNI và thuật toán load balancing độc lập

Round robin, weight hoặc least_conn quyết định **backend nào nhận request**; **proxy_ssl_name/verify** quyết định **backend đã chọn có đúng danh tính được phép không**. Một backend được chọn theo weight lớn nhưng chứng thư sai vẫn phải bị từ chối. Tăng weight của các node còn lại để che lỗi node sai certificate không phải sửa gốc rễ.

## 7. Khi Nginx kết nối theo IP hoặc DNS động

### 7.1. Kết nối đến IP nhưng xác minh theo hostname

Nếu chưa dùng upstream group và có địa chỉ backend tĩnh:

~~~nginx
location /api/ {
    proxy_pass https://10.20.0.11:8443;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
    proxy_ssl_verify_depth 2;
    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;
    proxy_set_header Host orders.service.internal;
}
~~~

**IP là địa chỉ kết nối**, còn **orders.service.internal** là danh tính TLS yêu cầu. Cách này hữu ích khi server có SAN DNS đúng mà traffic tới nó được điều khiển bằng IP hoặc service discovery ngoài DNS. Nếu mục tiêu là xác minh trực tiếp một IP, chứng thư phải có IP SAN hợp lệ và cấu hình tên xác minh tương ứng; không nên lấy CN dạng chuỗi IP làm bằng chứng đầy đủ.

### 7.2. Proxy_pass có biến và runtime DNS

Một tình huống khác là hostname có thể đổi IP khi backend triển khai lại:

~~~nginx
# Trong http { ... }.
resolver 10.0.0.53 valid=20s ipv6=off;
resolver_timeout 3s;

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        set $backend_name orders.service.internal;
        proxy_pass https://$backend_name:8443$request_uri;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
        proxy_ssl_verify_depth 2;
        proxy_ssl_name orders.service.internal;
        proxy_ssl_server_name on;
        proxy_set_header Host orders.service.internal;
    }
}
~~~

Trong ví dụ, **resolver** giúp tìm địa chỉ cho hostname qua biến ở runtime; **proxy_ssl_verify** xác minh chứng thư của server sau khi kết nối. Hai việc là **độc lập**: DNS trả đúng IP không thay cho xác minh TLS, và chứng thư được tin cậy không sửa được lỗi **no resolver defined**.

**$request_uri** giữ URI gốc từ client (gồm query string). Khi proxy_pass dùng biến, các quy tắc URI khác proxy_pass tĩnh có/không dấu slash; nếu có rewrite, phải thiết kế lại URI gửi backend. Không nhận hostname đích trực tiếp từ query/header do client điều khiển, vì có thể tạo SSRF/open proxy.

## 8. Vì sao proxy_ssl_verify_depth quan trọng?

**proxy_ssl_verify_depth** quy định giới hạn độ sâu của chuỗi chứng thư khi Nginx xác minh TLS upstream. Giá trị mặc định thường là **1**; trong PKI có intermediate, cần chọn mức phù hợp chain thực tế.

~~~nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/internal-root.pem;
proxy_ssl_verify_depth 2;
~~~

Với chain **leaf → intermediate → root**, mức cho phép xác minh phải đủ cho đường chain mà Nginx/OpenSSL xây dựng. Không nên chọn depth thật lớn vô điều kiện: muốn tăng khi cần phải biết cấu trúc CA thực tế.

Một số điều cần phân biệt:

- **Depth không phải số backend** trong upstream group.
- **Depth không phải TTL** của certificate.
- **Depth không thay thế CA tin cậy** hoặc kiểm tra hostname.
- **Depth không sửa được intermediate thiếu** nếu backend không cung cấp chain và Nginx cũng không có dữ liệu để xây dựng đường tin cậy.
- Thay depth phải đi cùng kiểm tra chain thực tế qua openssl, không chỉ thay tới khi hết lỗi.

### 8.1. Chứng thư không hợp lệ về mục đích sử dụng

Một chứng thư backend nên có thuộc tính phù hợp vai trò **TLS server**, ví dụ Extended Key Usage **serverAuth** khi chính sách sử dụng EKU được áp dụng. Một CA certificate lại cần ràng buộc **CA:TRUE** và quyền ký chứng thư phù hợp. Không nên dùng chứng thư người dùng (clientAuth) tùy ý làm chứng thư server chỉ vì hai chứng thư đều là tệp PEM hợp lệ.

### 8.2. Thời gian và đồng hồ hệ thống

Nginx có thể từ chối certificate nếu **Not Before** nằm trong tương lai hoặc **Not After** đã qua. Hãy kiểm tra:

~~~bash
openssl x509 -in backend.crt -noout -dates
~~~

Nếu ngày trên certificate hợp lệ nhưng Nginx log báo hết hạn/chưa hiệu lực, cần kiểm tra **đồng hồ và đồng bộ thời gian của host/container**. Không giải quyết bằng cách tắt xác minh TLS. Gia hạn cần hoàn tất trước hạn, tính cả thời gian phát hành và triển khai fullchain tới toàn bộ backend.

## 9. CA nội bộ, CA công khai và giới hạn trust store

### 9.1. CA công khai không mặc nhiên là trust store dùng bởi Nginx upstream

Trình duyệt thường có kho CA của hệ điều hành hoặc riêng ứng dụng. **Nginx không tự động áp dụng cùng kho CA đó để xác minh upstream chỉ vì proxy_pass dùng HTTPS**. Đối với xác minh qua HTTP proxy, người vận hành phải cấu hình **proxy_ssl_trusted_certificate** phù hợp.

Nếu upstream dùng chứng thư CA công khai, đường dẫn trỏ tới CA bundle được quản lý của hệ điều hành hoặc một tệp CA phù hợp có thể được sử dụng **sau khi xác minh đường dẫn thực tế**:

~~~nginx
proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-roots.pem;
proxy_ssl_verify on;
~~~

Tên file trên là placeholder có chủ đích; không khẳng định một đường dẫn CA bundle hệ điều hành cụ thể tồn tại trên mọi bản phân phối Linux, container hoặc Windows.

### 9.2. CA nội bộ dành riêng cho backend

Với private PKI:

~~~text
Tổ chức quản lý Root CA / Issuing CA
         |
         +--> backend A: SAN orders.service.internal
         |
         +--> backend B: SAN orders.service.internal
         |
         +--> backend C: SAN users.service.internal

Nginx proxy orders chỉ tin CA được phép và chỉ
chấp nhận server có danh tính orders.service.internal.
~~~

**Chỉ tin CA không đủ để giới hạn vào đúng một backend.** Nếu cùng CA phát hành chứng thư cho nhiều tên, Nginx còn phải xác minh tên đúng qua **proxy_ssl_name**. Điều này ngăn một backend được CA tin nhưng thuộc hostname khác trở thành upstream hợp lệ cho dịch vụ orders.

### 9.3. Không dùng file private key của CA như trust bundle

**proxy_ssl_trusted_certificate** cần **chứng thư CA công khai ở định dạng PEM**, không cần khóa riêng của CA. Tuyệt đối không copy **root-ca.key** hoặc **issuing-ca.key** vào Nginx proxy để "giúp kiểm tra TLS".

Private key của CA phải được bảo vệ theo chính sách PKI, tốt nhất ở môi trường phát hành/thiết bị quản lý khóa thích hợp. Proxy chỉ cần tài liệu trust được cấp phát và kiểm soát thay đổi.

### 9.4. Kiểm tra fingerprint khi phân phối CA

Nếu CA bundle được chuyển từ hệ thống quản lý certificate sang proxy, cần kiểm tra nguồn và fingerprint theo kênh đáng tin cậy, chẳng hạn:

~~~bash
openssl x509 -in upstream-root-ca.pem -noout -subject -issuer -fingerprint -sha256
~~~

Fingerprint giúp đối chiếu một certificate cụ thể, không tự chứng minh certificate đó là CA đáng tin nếu nguồn đối chiếu cũng bị giả mạo. Khi CA rotation, phải có quy trình xác nhận certificate mới trước khi đưa vào trust store.

## 10. Không nhầm với mTLS: xác minh server và xuất trình client certificate

Có hai chiều kiểm tra trong **mutual TLS (mTLS)**:

~~~mermaid
sequenceDiagram
    participant N as Nginx TLS client
    participant B as Backend TLS server
    N->>B: TLS ClientHello + SNI
    B-->>N: Server certificate + chain
    Note over N: proxy_ssl_verify<br/>kiểm tra CA và hostname
    B-->>N: CertificateRequest (nếu mTLS)
    N->>B: Client certificate + proof of possession
    Note over B: Backend kiểm tra CA/client identity
    N->>B: HTTP request trên TLS đã thiết lập
~~~

Trong HTTP proxy Nginx:

~~~nginx
location /api/ {
    proxy_pass https://orders.service.internal:8443;

    # Nginx kiểm tra chứng thư SERVER của backend.
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-root.pem;
    proxy_ssl_verify_depth 2;
    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;

    # Backend có thể yêu cầu Nginx xuất trình chứng thư CLIENT.
    proxy_ssl_certificate /etc/nginx/mtls/proxy-client.crt;
    proxy_ssl_certificate_key /etc/nginx/mtls/proxy-client.key;
}
~~~

**proxy_ssl_certificate** và **proxy_ssl_certificate_key** cho Nginx xuất trình danh tính **client** khi backend yêu cầu, nhưng **không** thay thế **proxy_ssl_verify**. Ngược lại, bật proxy_ssl_verify chỉ xác minh chứng thư **server**, không tự làm backend xác thực Nginx bằng mTLS.

Backend phải cấu hình CA tin cậy cho **client certificate** và chính sách identity/authorization phù hợp. Một chứng thư client hợp lệ không nên tự động được coi là quyền truy cập mọi API.

Các chỉ thị frontend như **ssl_client_certificate** và **ssl_verify_client** thuộc mô hình Nginx **xác minh client truy cập vào Nginx**, không phải cách thay thế proxy_ssl_trusted_certificate khi Nginx tự kết nối đến upstream.

## 11. Log lỗi: phân biệt DNS, TCP, TLS, chứng thư và HTTP

Nhiều lỗi upstream HTTPS cuối cùng xuất hiện ở client dưới dạng **502 Bad Gateway**, nhưng phải xác định lỗi nằm ở **bước nào**.

~~~mermaid
flowchart TD
    A["Nginx proxy tới HTTPS backend"] --> B{"Có IP backend?"}
    B -->|"Không"| D["DNS/resolver lỗi<br/>host not found / no resolver"]
    B -->|"Có"| C{"TCP kết nối được?"}
    C -->|"Không"| E["connect() failed / timeout<br/>IP, port, firewall"]
    C -->|"Có"| F{"TLS handshake thành công?"}
    F -->|"Không"| G["Protocol/cipher/SNI/mTLS/cert<br/>xem error log"]
    F -->|"Có"| H{"Certificate hợp lệ với CA + hostname?"}
    H -->|"Không"| I["upstream SSL certificate verify error"]
    H -->|"Có"| J["Gửi HTTP request<br/>kiểm tra route/status/latency"]
~~~

Sơ đồ trên **tách các nguyên nhân để chẩn đoán**, không mô tả hai TLS handshake liên tiếp: Nginx thực hiện kiểm tra chứng thư **trong quá trình thiết lập TLS**, trước khi chấp nhận kết nối và gửi HTTP request. Một lỗi xác minh certificate có thể khiến toàn bộ handshake upstream thất bại.

| Triệu chứng/log minh họa | Nhóm nguyên nhân | Kiểm tra trọng tâm |
| --- | --- | --- |
| **host not found in upstream** lúc nginx -t | Tên tĩnh không phân giải khi nạp config | DNS tại host/container Nginx, tên upstream |
| **no resolver defined to resolve ...** | Hostname qua biến nhưng thiếu resolver runtime | resolver trong http/server/location phù hợp |
| **connect() failed (111: Connection refused)** | TCP đã có IP nhưng backend từ chối cổng | Backend listener, IP, cổng, firewall |
| **SSL_do_handshake() failed ...** | Lỗi TLS handshake nhiều nguyên nhân | Protocol/cipher, SNI, certificate, mTLS, alert từ server |
| **upstream SSL certificate verify error: ...** | Không xây được chain, sai CA, hết hạn, sai hostname... | proxy_ssl_trusted_certificate, SAN, issuer, time, depth |
| **certificate has expired** hoặc verify code liên quan | Certificate quá hạn | Not After, đồng hồ máy và rotation |
| **hostname mismatch** hoặc verify code liên quan | Tên xác minh không thuộc SAN | proxy_ssl_name, SNI, certificate thực tế |
| **unable to get local issuer certificate** | Thiếu CA/intermediate hoặc trust bundle sai | Chain backend gửi và CA bundle Nginx dùng |
| **upstream timed out while reading response header** | TLS có thể xong nhưng backend không trả header kịp | Backend latency, proxy_read_timeout, saturation |
| **HTTP 404/503 từ backend** | Giao thức HTTP đã hoạt động, có thể lỗi route/ứng dụng | Host header, URI, upstream app logs |

Mẫu thông báo và error code có thể khác giữa phiên bản Nginx/OpenSSL; không phụ thuộc vào một chuỗi log chính xác từng ký tự. Một dòng **SSL_do_handshake failed** không tự chứng minh nguyên nhân là CA; nó có thể do TLS protocol, client certificate, hoặc backend đóng kết nối.

### 11.1. Phân biệt không kết nối được với không xác minh được

~~~text
DNS OK -> TCP refused             => chưa tới bước certificate validation
DNS OK -> TCP OK -> TLS alert      => xem handshake, SNI, protocol, mTLS
DNS OK -> TCP OK -> TLS cert chain => Nginx kiểm tra CA/hostname
TLS verified -> backend HTTP 404  => kiểm tra request Host/path, không phải CA
~~~

Tắt proxy_ssl_verify chỉ để mọi request hết 502 có thể **che mất lỗi danh tính upstream**, đồng thời làm suy yếu bảo mật. Chỉ thay đổi khi đã biết nguyên nhân và có kế hoạch sửa certificate/CA đúng.

### 11.2. Một backend sai chứng thư trong pool

Giả sử ba backend:

~~~text
A -> cert hợp lệ cho orders.service.internal
B -> cert hợp lệ cho orders.service.internal
C -> cert sai hostname hoặc hết hạn
~~~

Nếu weighted round robin chọn C một phần thời gian, client có thể thấy lỗi **502 không đều**. Hãy đối chiếu **$upstream_addr** với error log của Nginx, kiểm tra trực tiếp certificate của từng IP và xác định backend nào đang được chọn. **Không tăng retries vô hạn** để che node lỗi và gây thêm tải lên các peer còn lại.

## 12. Dùng openssl và curl để kiểm chứng chứng thư backend

Các lệnh dưới đây là thao tác **chẩn đoán trong môi trường bạn có quyền quản trị**. Thay hostname/IP/cổng/CA file bằng giá trị thật; không vô hiệu hóa xác minh TLS để lấy một kết quả giả thành công.

### 12.1. Xem certificate mà backend thực sự trình bày

~~~bash
openssl s_client \
  -connect 10.20.0.11:8443 \
  -servername orders.service.internal \
  -showcerts \
  </dev/null
~~~

Tham số:

- **-connect** chọn IP:port cần kết nối, không nhất thiết qua DNS.
- **-servername** gửi SNI backend mong đợi.
- **-showcerts** hiển thị các certificate mà server thực sự gửi, giúp phát hiện thiếu intermediate hoặc sai virtual host.

**Chỉ chạy s_client và thấy handshake thành công chưa đủ chứng minh certificate hợp lệ**: phải bật các kiểm tra rõ ràng và đọc kết quả verify. Với OpenSSL phù hợp:

~~~bash
openssl s_client \
  -connect 10.20.0.11:8443 \
  -servername orders.service.internal \
  -verify_hostname orders.service.internal \
  -CAfile /etc/nginx/ca/orders-root-ca.pem \
  -verify_return_error \
  </dev/null
~~~

Khi hợp lệ, output có thể báo **Verify return code: 0 (ok)**. Nếu không, đọc mã lỗi cụ thể; không chỉ grep một dòng rồi bỏ qua lỗi trước đó. Tùy phiên bản OpenSSL có thể khác nhau về hỗ trợ một số option, cần kiểm tra **openssl version**.

### 12.2. Kiểm tra hostname SAN, issuer và thời hạn

~~~bash
openssl x509 -in backend.crt -noout -subject -issuer -dates
openssl x509 -in backend.crt -noout -ext subjectAltName
openssl x509 -in backend.crt -noout -text
~~~

**-ext subjectAltName** hữu ích ở các phiên bản OpenSSL hỗ trợ; nếu không có, kiểm tra phần X509v3 Subject Alternative Name trong output **-text**. Certificate có tên khớp nhưng đã hết hạn hoặc có chain sai vẫn không hợp lệ.

### 12.3. Xác minh chain với CA bundle

~~~bash
# Trường hợp backend dùng intermediate.
openssl verify \
  -CAfile upstream-root-ca.pem \
  -untrusted upstream-intermediates.pem \
  -verify_hostname orders.service.internal \
  backend-leaf.pem
~~~

**-untrusted** chỉ cung cấp các intermediate để xây chain; nó không đồng nghĩa đưa những certificate đó thành trust anchor. Nếu backend thiếu intermediate mà Nginx không có cách xây chain, kết nối có thể thất bại dù root CA đúng.

### 12.4. curl --resolve để thử đúng IP nhưng giữ tên TLS

~~~bash
curl -v \
  --cacert /etc/nginx/ca/orders-root-ca.pem \
  --resolve orders.service.internal:8443:10.20.0.11 \
  https://orders.service.internal:8443/health
~~~

Ở đây curl kết nối đến **10.20.0.11**, nhưng URL vẫn mang tên **orders.service.internal** để gửi Host/SNI và xác minh certificate. Lệnh này kiểm tra **backend trực tiếp**, không chứng minh Nginx đã cấu hình proxy_ssl_verify on; phải kiểm tra cấu hình Nginx và request **đi qua Nginx** riêng.

Không dùng **curl -k/--insecure** hoặc **openssl -verify_quiet** như một cách xác nhận an toàn: các tùy chọn có thể làm che thông tin hoặc bỏ qua xác minh cần thiết. Nếu buộc phải so sánh một ca lỗi trong lab cô lập, đánh dấu rõ rằng kết nối không được xác thực; production phải dùng kết quả verify thật.

## 13. Lab: dựng CA riêng và xác minh HTTPS upstream trên localhost

Lab này giúp tự kiểm chứng sự khác biệt giữa:

1. Một TLS backend có chứng thư được **CA test ký**, SAN đúng.
2. Nginx proxy tới backend với **proxy_ssl_verify on** và CA tin cậy.
3. Cấu hình sai **proxy_ssl_name** hoặc CA khiến Nginx **từ chối upstream**.

Các cổng chỉ bind **127.0.0.1** để tránh công khai dịch vụ. Chỉ chạy ở máy/VM/container **thử nghiệm**, với quyền và OpenSSL phù hợp. **Không đưa khóa riêng CA của lab vào production**; khóa này chỉ phục vụ phát hành certificate thử trong môi trường cô lập.

### 13.1. Tạo CA test và chứng thư server có SAN

Trên máy lab có OpenSSL, tạo thư mục làm việc:

~~~bash
mkdir -p "$HOME/nginx-tls-lab"
cd "$HOME/nginx-tls-lab"
umask 077

# CA riêng, ngắn hạn, CHỈ dùng trong lab.
openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -keyout root-ca.key -out root-ca.crt -days 2 \
  -subj "/CN=Nginx TLS Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

# Tạo private key và CSR của backend lab.
openssl req -new -newkey rsa:2048 -sha256 -nodes \
  -keyout backend.key -out backend.csr \
  -subj "/CN=backend.lab.test"

# Khai báo SAN và mục đích serverAuth của leaf certificate.
printf '%s\n' \
  'subjectAltName=DNS:backend.lab.test' \
  'basicConstraints=critical,CA:FALSE' \
  'keyUsage=critical,digitalSignature,keyEncipherment' \
  'extendedKeyUsage=serverAuth' \
  > backend.ext

# Ký leaf bằng CA lab.
openssl x509 -req -in backend.csr \
  -CA root-ca.crt -CAkey root-ca.key -CAcreateserial \
  -out backend.crt -days 2 -sha256 -extfile backend.ext
~~~

Các lệnh **-addext** cần phiên bản OpenSSL hỗ trợ; nếu công cụ báo unknown option, dùng cấu hình OpenSSL tương đương thay vì bỏ SAN hoặc CA constraints. **-nodes** tạo private key không mã hóa để dễ chạy trong lab, nên cần giữ bí mật bằng quyền file và xóa an toàn theo chính sách sau buổi học; không xem đây là quy trình PKI sản xuất.

Điểm cần kiểm tra:

~~~bash
openssl x509 -in root-ca.crt -noout -subject -fingerprint -sha256
openssl x509 -in backend.crt -noout -subject -issuer -dates
openssl x509 -in backend.crt -noout -ext subjectAltName
openssl verify -CAfile root-ca.crt \
  -verify_hostname backend.lab.test backend.crt
~~~

Kỳ vọng leaf có **DNS:backend.lab.test**, còn bước verify cuối thành công vì root-ca.crt là trust anchor được chỉ định. Không cần cài CA lab vào trust store toàn hệ điều hành.

### 13.2. Cài đặt chỉ các file cần cho Nginx lab

Ví dụ với Nginx Linux khởi động bằng quyền có thể mở certificate/key:

~~~bash
# Thư mục cấu hình/chứng thư lab, không dùng cho website thật.
sudo install -d -m 0700 /etc/nginx/tls-lab
sudo install -m 0644 root-ca.crt /etc/nginx/tls-lab/root-ca.crt
sudo install -m 0644 backend.crt /etc/nginx/tls-lab/backend.crt
sudo install -m 0600 backend.key /etc/nginx/tls-lab/backend.key
~~~

**Không copy root-ca.key** vào Nginx. Private key của backend chỉ cần ở phần server TLS, không phải là dữ liệu cần proxy_ssl_trusted_certificate. Với Nginx không chạy master bằng root hoặc dùng sandbox/container khác, quyền/path phải được quản trị viên điều chỉnh để tiến trình có thể đọc các file cần thiết, mà vẫn bảo vệ private key.

### 13.3. Khai báo backend TLS và proxy trong cùng Nginx lab

Đặt các khối dưới đây **bên trong http { ... }** của một cấu hình lab Nginx đã có. Nếu file được include trong http, đừng thêm một khối http lồng bên trong.

~~~nginx
# Hai upstream peers giả lập không cần thiết cho kiểm chứng TLS tối thiểu.
# Dùng một peer IP để danh tính TLS được xác minh qua proxy_ssl_name.
upstream lab_tls_backend {
    server 127.0.0.1:19443;
}

server {
    listen 127.0.0.1:19443 ssl;
    server_name backend.lab.test;
    ssl_certificate     /etc/nginx/tls-lab/backend.crt;
    ssl_certificate_key /etc/nginx/tls-lab/backend.key;

    location / {
        default_type text/plain;
        return 200 "backend TLS: request accepted\n";
    }
}

server {
    listen 127.0.0.1:18094;
    server_name _;

    location / {
        proxy_pass https://lab_tls_backend;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/root-ca.crt;
        proxy_ssl_verify_depth 2;
        proxy_ssl_server_name on;
        proxy_ssl_name backend.lab.test;

        proxy_set_header Host backend.lab.test;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
~~~

Điểm cốt lõi: **proxy_pass https://lab_tls_backend** chọn upstream **có tên pool khác tên SAN**, nên bắt buộc đặt **proxy_ssl_name backend.lab.test** để kiểm tra đúng danh tính. Chứng thư root-ca.crt là CA tin cậy của proxy; backend.crt là leaf mà server TLS xuất trình.

### 13.4. Kiểm tra cấu hình và hai đường kết nối

~~~bash
sudo nginx -t
sudo nginx -s reload

# Kiểm tra trực tiếp backend, ép tên backend.lab.test trỏ localhost.
curl -v \
  --cacert "$HOME/nginx-tls-lab/root-ca.crt" \
  --resolve backend.lab.test:19443:127.0.0.1 \
  https://backend.lab.test:19443/health

# Kiểm tra thông qua Nginx reverse proxy có verify upstream.
curl -i http://127.0.0.1:18094/health
~~~

Lệnh đầu xác minh backend từ **curl → backend**; lệnh sau kiểm thử **Nginx → HTTPS backend**. Nếu cấu hình, chứng thư và CA đúng, response qua proxy thường có status **200** và body **backend TLS: request accepted**.

Lab dùng HTTP plaintext ở cổng **18094** để chỉ tập trung vào xác minh TLS **Nginx → upstream**. Điều đó không có nghĩa frontend plaintext là cấu hình phù hợp trên internet; hệ thống thật cần HTTPS frontend theo chính sách.

### 13.5. Thử tên sai: CA đúng nhưng hostname mismatch

Trong Nginx proxy lab, đổi riêng:

~~~nginx
proxy_ssl_name wrong.lab.test;
~~~

Giữ nguyên **proxy_ssl_verify on**, CA tin cậy và chứng thư backend. Sau nginx -t/reload, gọi qua proxy lần nữa. Vì leaf chỉ có SAN **backend.lab.test**, tên **wrong.lab.test** không khớp; Nginx phải **từ chối xác minh**, thường dẫn đến 502. Error log cho biết lỗi xác minh tương ứng.

Sau thí nghiệm, khôi phục:

~~~nginx
proxy_ssl_name backend.lab.test;
~~~

**Lưu ý:** đổi proxy_ssl_name cũng thay đổi SNI được gửi nếu proxy_ssl_server_name on. Với lab có một TLS server duy nhất, certificate vẫn có thể được trả mặc định; trên backend nhiều virtual host, tên SNI sai có thể khiến nó chọn certificate khác. Hai đường dẫn này đều là lỗi thực tế cần nhận diện.

### 13.6. Thử sai CA: hostname đúng nhưng chain không được tin

Tạo một CA không liên quan trong **lab**:

~~~bash
cd "$HOME/nginx-tls-lab"
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout unrelated-ca.key -out unrelated-ca.crt -days 2 \
  -subj "/CN=Unrelated Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE"
sudo install -m 0644 unrelated-ca.crt /etc/nginx/tls-lab/unrelated-ca.crt
~~~

Sau đó thay riêng trust path trong Nginx proxy:

~~~nginx
proxy_ssl_trusted_certificate /etc/nginx/tls-lab/unrelated-ca.crt;
~~~

Giữ tên **backend.lab.test** và SNI đúng. Vì certificate backend được root-ca.crt ký, CA không liên quan không xây được chain tin cậy; Nginx phải **từ chối** và log thường báo lỗi issuer/chain. Khôi phục đường dẫn root-ca.crt sau thử nghiệm.

Không sửa bằng cách đặt **proxy_ssl_verify off**: nếu tắt kiểm tra, test sẽ không còn kiểm chứng mục tiêu của bài học.

### 13.7. Thu dọn lab và những giới hạn

Sau lab, ngừng listener, bỏ các cấu hình thí nghiệm và quản lý file certificate/key theo chính sách môi trường. Đây là CA tự phát hành, thời hạn **2 ngày** và backend cùng chạy trên localhost, **không phải mô hình production**. Lab chứng minh CA trust + hostname/SNI và hướng kết nối TLS, chưa thay thế security review, kiểm tra revocation, rotation, PKI doanh nghiệp hay giám sát sự cố thực.

## 14. Vận hành: CA rotation, certificate renewal và nhiều backend

### 14.1. Gia hạn leaf không nhất thiết phải đổi trust CA

Nếu backend gia hạn leaf mới **cùng danh tính, được CA đang tin cậy ký** và cung cấp chain đầy đủ, Nginx có thể tiếp tục xác minh mà không cần đổi proxy_ssl_trusted_certificate. Tuy nhiên, cần tính tới kết nối cũ, cách backend reload chứng thư, SNI và thời điểm thay node.

Nếu backend đổi sang **CA khác**, Nginx phải biết CA mới trước khi bắt đầu dùng leaf mới. Một quy trình rotation an toàn có thể:

1. Kiểm tra nguồn, fingerprint và phạm vi được phép của CA mới.
2. Thêm CA mới vào bundle của proxy **trong giai đoạn chuyển tiếp**, nếu chính sách cho phép.
3. Kiểm tra nginx -t và reload cấu hình tin cậy mới có kiểm soát.
4. Cấp leaf mới cho một backend thử nghiệm, xác minh cả hostname và chain qua proxy.
5. Rollout dần tới mọi upstream peer, đo 502/SSL verify errors.
6. Khi chắc chắn không còn leaf phụ thuộc CA cũ, loại bỏ CA cũ khỏi bundle và reload có kiểm soát.

Giai đoạn tin đồng thời hai CA phải có giới hạn thời gian và kiểm soát thay đổi; để mãi CA cũ trong trust store làm tăng bề mặt tin cậy không cần thiết.

### 14.2. Kiểm tra certificate theo từng IP của pool

Trước khi đổi load balancing weight hoặc cho một node mới nhận traffic, thử TLS trực tiếp từng peer:

~~~bash
openssl s_client -connect 10.20.0.11:8443 \
  -servername orders.service.internal \
  -verify_hostname orders.service.internal \
  -CAfile /etc/nginx/ca/orders-root-ca.pem \
  -verify_return_error </dev/null

openssl s_client -connect 10.20.0.12:8443 \
  -servername orders.service.internal \
  -verify_hostname orders.service.internal \
  -CAfile /etc/nginx/ca/orders-root-ca.pem \
  -verify_return_error </dev/null
~~~

Nếu có DNS service discovery, một hostname có thể trả nhiều IP; kiểm tra từng địa chỉ quan trọng để tránh “thỉnh thoảng 502” khi Nginx chọn node bị quên gia hạn certificate.

### 14.3. Cơ chế thu hồi chứng thư là vấn đề bổ sung

**proxy_ssl_verify on** chủ yếu cung cấp kiểm tra chain, chữ ký, thời hạn, hostname và policy TLS liên quan. **Không nên mặc định** rằng nó tự truy vấn OCSP/CRL mới nhất và kiểm tra thu hồi trực tuyến cho mọi upstream certificate.

Nginx/OpenSSL có các khả năng liên quan đến CRL, ví dụ **proxy_ssl_crl** ở HTTP proxy khi bản cài hỗ trợ; nhưng quản lý phân phối, cập nhật và tính sẵn sàng của CRL/OCSP là một phần **thiết kế PKI và vận hành riêng**, không tự hoàn tất nhờ bật verify. **ssl_stapling** trên HTTPS frontend cũng không phải giải pháp tự động cho kiểm tra chứng thư backend.

## 15. Bảo mật bổ sung cho upstream HTTPS

### 15.1. Không cho client tự chọn địa chỉ upstream

Cấu hình kiểu:

~~~nginx
# Ví dụ KHÔNG AN TOÀN nếu $arg_target là URL/tên do client quyết định.
set $target $arg_target;
proxy_pass https://$target;
~~~

có thể cho client điều hướng Nginx tới địa chỉ nội bộ ngoài ý muốn (**SSRF/open proxy**) hoặc tới một hostname khác. Việc bật proxy_ssl_verify không tự khắc phục SSRF: kẻ tấn công có thể chọn một endpoint dùng certificate hợp lệ cho hostname do họ kiểm soát. Cần **allowlist cố định cho đích upstream**, kiểm soát network egress và không lấy trực tiếp hostname TLS từ dữ liệu user.

### 15.2. Trust store càng rộng càng cần chính sách danh tính chặt

Nếu Nginx tin hàng trăm public CAs nhưng ứng dụng chỉ cần một backend nội bộ, việc xác minh hostname vẫn bảo vệ đúng tên đích trong điều kiện PKI hoạt động, nhưng trust store rộng làm tăng số bên được phép phát hành chứng thư cho tên đó. Tổ chức có thể chọn private CA hoặc CA bundle được giới hạn, với kế hoạch rotation, audit và quản lý khóa phù hợp.

### 15.3. Không chia sẻ khóa bí mật trong log hoặc tài liệu

Khi chẩn đoán:

- Có thể ghi **certificate subject, issuer, SAN, thời hạn, fingerprint và upstream_addr** khi phù hợp.
- Không đăng **private key**, password file, Authorization, cookie hoặc dữ liệu khách hàng.
- Quyền đọc private key backend và mTLS client key chỉ dành cho tiến trình/nhân sự cần thiết.
- Không cài test CA vào hệ điều hành production chỉ để một lệnh curl “hết lỗi”.

### 15.4. Kết nối TLS hợp lệ không thay thế ứng dụng an toàn

Một upstream có chứng thư hợp lệ vẫn có thể trả HTTP 500, thực hiện hành vi nghiệp vụ sai, chấp nhận request không được xác thực hoặc xử lý file nguy hiểm. **proxy_ssl_verify** bảo vệ một phần của **danh tính và kênh truyền**, không thay authorization, validation, rate limiting hay giám sát.

## 16. Logging và monitoring để phát hiện lỗi certificate sớm

Ví dụ log HTTP tại Nginx proxy:

~~~nginx
# Trong ngữ cảnh http.
log_format tls_upstream_trace
    'rid="$request_id" request="$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'total_time=$request_time';

access_log /var/log/nginx/tls-upstream.log tls_upstream_trace;
error_log /var/log/nginx/tls-upstream-error.log warn;
~~~

**Access log** giúp liên kết request với peer được chọn và status, còn **error log** thường chứa thông điệp về certificate verify, SSL handshake, DNS hoặc kết nối TCP. Một request có thể thử nhiều peer; khi đó **$upstream_addr** có thể chứa nhiều địa chỉ.

**$upstream_connect_time** có thể bao gồm giai đoạn thiết lập kết nối tới upstream, kể cả công việc TLS handshake theo loại proxy, nhưng nó **không phải công cụ thay thế** để xác nhận certificate được tin cậy; phải xem cấu hình verify và log lỗi. Không có một biến HTTP access log phổ quát tự động xuất ra toàn bộ chain certificate của từng upstream request.

Các số liệu đáng theo dõi:

| Metric/cảnh báo | Ý nghĩa |
| --- | --- |
| Số **502** do SSL handshake/certificate verify error | Có thể có node/CA/SNI sai |
| Tỷ lệ lỗi theo **$upstream_addr** | Phát hiện một backend trong pool có certificate sai |
| Thời gian hết hạn leaf và intermediate | Gia hạn trước khi request bị từ chối |
| Thay đổi fingerprint/issuer không mong muốn | Phát hiện rotation ngoài kế hoạch hoặc đích sai |
| Thời gian TLS handshake và upstream connect | Điều tra hiệu năng/kết nối, không đồng nghĩa xác minh thành công |
| Số lần reload cấu hình CA thất bại | Tránh tin rằng cấu hình mới đã được áp dụng khi nginx -t lỗi |
| Số lần upstream DNS đổi IP | Xác định node mới chưa được chuẩn bị certificate đúng |
| Lỗi mTLS từ phía backend | Phân biệt backend từ chối client cert với Nginx từ chối server cert |

Với hệ thống nhiều Nginx replicas, xác minh mọi replica đang sử dụng cùng phiên bản CA bundle, policy TLS và cấu hình proxy_ssl_name; một pod dùng CA cũ có thể gây tỷ lệ lỗi ngẫu nhiên dù các pod khác bình thường.

## 17. Checklist triển khai xác minh TLS upstream

1. **Vẽ topology:** xác định nơi TLS frontend kết thúc và chặng nào thực sự dùng HTTPS tới backend.
2. **Chọn danh tính dịch vụ:** DNS/SAN mà mọi backend phải trình bày, độc lập với IP hoặc tên upstream group.
3. **Chuẩn bị CA tin cậy:** tệp PEM CA bundle lấy từ nguồn quản trị PKI; không chứa private key.
4. **Bật xác minh:** đặt **proxy_ssl_verify on** và **proxy_ssl_trusted_certificate** rõ ràng.
5. **Chỉnh chain depth:** kiểm tra intermediate(s) rồi chọn **proxy_ssl_verify_depth** phù hợp.
6. **Cấu hình SNI:** đặt **proxy_ssl_server_name on**, **proxy_ssl_name** khớp danh tính server certificate.
7. **Tách HTTP Host:** cấu hình **proxy_set_header Host** dựa trên hợp đồng ứng dụng, không trông đợi Host tự thay SNI.
8. **Kiểm tra từng backend IP:** dùng openssl s_client -servername -verify_hostname -CAfile -verify_return_error.
9. **Kiểm tra bản ghi DNS và port:** xác định Nginx chọn đúng IP; DNS đúng không đồng nghĩa TLS đúng.
10. **Kiểm tra Nginx config:** chạy nginx -t, reload có kiểm soát, thử một request đi qua proxy.
11. **Thử âm tính trong staging:** sai hostname, sai CA, certificate hết hạn, thiếu intermediate, SNI off nếu backend cần SNI.
12. **Kiểm tra mTLS riêng:** nếu backend yêu cầu client certificate, khai báo proxy_ssl_certificate/key và cấu hình backend verify client.
13. **Theo dõi log và expiry:** theo dõi 502, SSL handshake error, issuer/fingerprint, từng upstream_addr.
14. **Thiết kế CA rotation:** hỗ trợ giai đoạn chuyển tiếp có kiểm soát, loại bỏ CA cũ đúng thời hạn.
15. **Giữ bảo vệ mạng và ứng dụng:** firewall/NetworkPolicy, auth, rate limit, không dùng user-supplied URL làm upstream.
16. **Đánh giá lại khi đổi giao thức:** HTTP proxy dùng nhóm **proxy_ssl_***; gRPC và stream dùng các nhóm chỉ thị tương ứng.

### 17.1. Ghi chú về gRPC và stream TCP

Bài này nhắm tới **HTTP reverse proxy qua proxy_pass https://...**. Khi dùng **grpc_pass grpcs://...**, các chỉ thị xác minh upstream thuộc nhóm **grpc_ssl_*** như **grpc_ssl_verify**, **grpc_ssl_trusted_certificate**, **grpc_ssl_name** và **grpc_ssl_server_name**. Khi Nginx làm **stream/TCP proxy** và tự dùng TLS tới upstream, ngữ cảnh và module chỉ thị cũng phải kiểm tra riêng.

Không sao chép nguyên location/proxy_ssl_* của HTTP proxy sang gRPC hay stream mà không kiểm tra đúng module, protocol, ngữ cảnh và phiên bản. Với **TLS passthrough**, Nginx không kết thúc TLS upstream kiểu HTTP proxy; việc xác minh danh tính server thường thuộc client TLS cuối hoặc tầng có vai trò TLS client.

## 18. Bài tập vận dụng

### Tình huống A — HTTPS nhưng không xác minh backend

Một cấu hình:

~~~nginx
location /api/ {
    proxy_pass https://orders.service.internal:8443;
}
~~~

**Yêu cầu:** xác định Nginx đã mã hóa chặng nào, proxy_ssl_verify có mặc định bật không, và viết cấu hình tối thiểu để Nginx xác minh chứng thư backend bằng CA nội bộ. Vì sao bật HTTPS không đủ?

### Tình huống B — Nginx upstream group gây hostname mismatch

~~~nginx
upstream orders_pool {
    server 10.20.0.11:8443;
    server 10.20.0.12:8443;
}

location /api/ {
    proxy_pass https://orders_pool;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
}
~~~

Hai backend đều có SAN **DNS:orders.service.internal**. **Yêu cầu:** vì sao xác minh tên mặc định có thể sai, và cần bổ sung những dòng **proxy_ssl_name**, **proxy_ssl_server_name** nào? **Gợi ý:** tên pool không phải hostname trên chứng thư.

### Tình huống C — CA đúng, thiếu intermediate

Leaf certificate do **Issuing CA** ký; Nginx tin **Root CA** nhưng backend chỉ trả leaf, không gửi Issuing CA. Lệnh openssl s_client báo **unable to get local issuer certificate**.

**Yêu cầu:** xác định nơi cần sửa **fullchain** và vì sao tăng proxy_ssl_verify_depth hoặc tắt proxy_ssl_verify không phải giải pháp đúng cho intermediate bị thiếu.

### Tình huống D — SNI thiếu ở backend nhiều virtual host

Một IP có hai TLS virtual hosts, tên **users.service.internal** và **orders.service.internal**. Nginx proxy đến orders nhưng backend luôn gửi chứng thư users.

**Yêu cầu:** phân biệt SNI và Host, cấu hình proxy_ssl_server_name/proxy_ssl_name, giải thích vì sao thay Host sau TLS handshake không sửa được certificate đã chọn.

### Tình huống E — Một backend hết hạn trong pool

Upstream có ba backend, chỉ backend C hết hạn chứng thư. Client chỉ thỉnh thoảng nhận 502.

**Yêu cầu:** dùng **$upstream_addr**, error log và openssl s_client với -connect từng IP, -servername, -verify_hostname và -CAfile để cô lập lỗi. Tại sao tăng retry hoặc tắt verify không nên là cách xử lý lâu dài?

### Tình huống F — Kết nối bằng IP nhưng chứng thư chỉ có DNS SAN

Nginx dùng proxy_pass **https://10.20.0.11:8443**, leaf có SAN **DNS:orders.service.internal**.

**Yêu cầu:** viết cấu hình để vẫn xác minh đúng danh tính DNS với SNI, phân biệt IP đích và tên trên certificate. Nếu muốn xác minh bằng IP thay vì DNS, chứng thư cần thuộc tính gì?

### Tình huống G — Backend yêu cầu mTLS

Backend yêu cầu client certificate từ Nginx, trong khi Nginx phải xác minh server certificate của backend.

**Yêu cầu:** chỉ ra hai hướng kiểm tra khác nhau, dùng nhóm **proxy_ssl_certificate/key** cho hướng nào và **proxy_ssl_verify/trusted_certificate** cho hướng nào. Có được bỏ hướng xác minh server khi đã xuất trình client certificate không?

### Tình huống H — CA rotation

Trong đợt thay CA, backend A dùng CA cũ, backend B dùng CA mới. Chỉ một số Nginx pods đã được cập nhật trust bundle.

**Yêu cầu:** thiết kế rollout chấp nhận CA cũ/mới tạm thời có kiểm soát, xác minh mọi peer, điều kiện loại bỏ CA cũ và metric phát hiện pod dùng bundle lỗi thời.

### Tình huống I — Lab xác minh âm tính

Chạy lab phần 13 với **backend.lab.test**. Ghi kết quả khi:

1. CA đúng và proxy_ssl_name đúng.
2. CA đúng nhưng proxy_ssl_name = **wrong.lab.test**.
3. proxy_ssl_name đúng nhưng tệp CA thuộc một root không liên quan.

**Yêu cầu:** so sánh status client, thông điệp error log và bước xác minh thất bại, rồi khôi phục cấu hình an toàn.

### Câu hỏi tự kiểm tra

1. Kết nối TLS client → Nginx có chứng minh backend upstream được xác thực không?
2. Mặc định **proxy_ssl_verify** của HTTP proxy thường là gì?
3. **proxy_ssl_trusted_certificate** cần chứa certificate nào, có cần private key CA không?
4. **ssl_certificate** ở server frontend khác **proxy_ssl_trusted_certificate** thế nào?
5. Tại sao **proxy_set_header Host** không thay được **proxy_ssl_name**?
6. **proxy_ssl_server_name on** ảnh hưởng thành phần nào của TLS?
7. Khi proxy_pass https://orders_pool, vì sao tên mặc định có thể không khớp SAN của backend?
8. Nếu Nginx kết nối IP nhưng kiểm tra DNS SAN, phải cấu hình gì?
9. **proxy_ssl_verify_depth** ảnh hưởng chain, hay ảnh hưởng số server upstream?
10. Thiếu intermediate thường biểu hiện thế nào dù root CA đã tin?
11. Certificate có đúng SAN nhưng đã hết hạn có được chấp nhận không?
12. **proxy_ssl_certificate/key** giải quyết điều gì của mTLS?
13. **openssl s_client** cần option nào để kiểm tra hostname, SNI và CA?
14. **curl --resolve** kiểm thử được điều gì và không kiểm thử được điều gì về cấu hình Nginx?
15. Vì sao mTLS client certificate không tự thay thế xác minh server certificate?
16. **proxy_ssl_verify on** có tự bảo đảm mọi upstream certificate được kiểm tra OCSP/CRL trực tuyến không?
17. Vì sao lỗi **connect() refused** và lỗi **certificate verify** cần được chẩn đoán khác nhau?
18. Tại sao CA rotation phải xem xét từng Nginx replica và từng backend peer?
19. Nếu backend dùng gRPC qua grpcs://, có nên áp nguyên proxy_ssl_* của HTTP proxy không?
20. Vì sao cho client chọn hostname upstream vẫn nguy hiểm ngay cả khi bật proxy_ssl_verify?

**Kết luận:** với Nginx làm HTTPS reverse proxy, **proxy_pass https://... chỉ bắt đầu một chặng TLS tới backend**. Để xác thực backend, cần **proxy_ssl_verify on**, tệp **proxy_ssl_trusted_certificate** chứa CA tin cậy, độ sâu chain phù hợp và **proxy_ssl_name** khớp SAN; bật **proxy_ssl_server_name on** khi cần gửi SNI để backend chọn đúng chứng thư. Hãy tách CA trust, danh tính TLS, Host header và IP kết nối thành những thành phần riêng, kiểm thử cả ca thành công/lỗi bằng openssl và curl, rồi giám sát expiry/CA rotation trên mọi upstream peer. **Không tắt xác minh TLS để che 502**: mục tiêu là kết nối đúng backend được tin cậy, không chỉ là làm HTTP request trả 200.
