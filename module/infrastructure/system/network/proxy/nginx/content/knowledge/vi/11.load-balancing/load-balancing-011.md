# Phân biệt cân bằng tải HTTP với cân bằng kết nối TCP

Khi một dịch vụ có nhiều backend, Nginx có thể phân phối lưu lượng ở **hai mức khác nhau**: **request HTTP** hoặc **kết nối TCP**. Thoạt nhìn cả hai đều sử dụng một nhóm upstream, địa chỉ backend, thuật toán round robin hay weight; nhưng **đơn vị được chọn, thông tin Nginx hiểu được, thời điểm chuyển backend và ranh giới bảo mật** không giống nhau.

Hãy tưởng tượng một trình duyệt mở một kết nối TCP rồi gửi nhiều HTTP request đến cùng hostname. Nếu Nginx hoạt động ở tầng HTTP, nó có thể lựa chọn backend **cho từng HTTP request**. Nếu Nginx chỉ làm TCP proxy, nó chọn backend **cho kết nối TCP**; mọi byte và các HTTP request đi trong kết nối ấy tiếp tục đến cùng một backend trong suốt phiên đó. Nhầm lẫn hai mô hình dễ dẫn đến kết luận sai về tỷ lệ cân bằng tải, session affinity, hiệu quả HTTP keep-alive, xử lý WebSocket/gRPC, TLS và khả năng retry.

Bài học thuộc chương **Cân bằng tải** trong module **NETWORK_PROXY_NGINX**. Người học sẽ phân biệt **http** và **stream** của Nginx, cấu hình được các ví dụ minh họa, dự đoán kết quả với nhiều request trên một kết nối, và chọn giải pháp phù hợp cho web server, reverse proxy, upstream, TLS/HTTPS, caching, logging, giới hạn truy cập và các giao thức trước backend.

## 1. Phân biệt hai đơn vị cân bằng tải

### 1.1. Cân bằng tải HTTP: mỗi request là một cơ hội chọn backend

Nginx trong ngữ cảnh **http** hiểu cấu trúc HTTP: request line, method, URI, header, status và các quy tắc location. Với mỗi HTTP request cần được proxy, nó lựa chọn một upstream peer theo thuật toán đang cấu hình. Nếu không có ràng buộc affinity hoặc các điều kiện đặc biệt khác, hai request kế tiếp trên **cùng kết nối client → Nginx** vẫn có thể đi tới **hai backend khác nhau**.

~~~mermaid
flowchart LR
    C["Client<br/>một kết nối TCP keep-alive"] --> N["Nginx http<br/>đọc từng HTTP request"]
    N -->|"GET /api/a"| A["Backend A"]
    N -->|"GET /api/b"| B["Backend B"]
    N -->|"POST /api/c"| D["Backend C"]
~~~

Ví dụ mang tính nguyên tắc:

~~~text
Client -- TCP connection #1 --> Nginx HTTP
    Request 1: GET /api/items       -> Backend A
    Request 2: GET /api/orders      -> Backend B
    Request 3: POST /api/orders     -> Backend A
~~~

Không nên coi thứ tự A–B–A là cam kết tuyệt đối của thuật toán: nhiều worker, kết nối song song, cache, lỗi peer hoặc retry đều có thể thay đổi kết quả. Điểm cần ghi nhớ là **cân bằng tải HTTP không nhất thiết gắn một client TCP connection với đúng một backend**.

### 1.2. Cân bằng kết nối TCP: mỗi phiên là một cơ hội chọn backend

Nginx trong ngữ cảnh **stream** làm việc với luồng byte ở tầng TCP. Thông thường, khi một client mở **một TCP connection** tới Nginx, Nginx chọn **một upstream peer** rồi chuyển byte hai chiều giữa hai socket. Nó không cần phân tích HTTP request trong luồng.

~~~mermaid
flowchart LR
    C["Client<br/>TCP connection #1"] --> S["Nginx stream<br/>chọn peer khi kết nối"]
    S --> A["Backend A<br/>giữ toàn phiên"]
    C2["Client<br/>TCP connection #2"] --> S
    S --> B["Backend B<br/>phiên khác"]
~~~

Ví dụ cùng một kết nối TCP chứa nhiều HTTP/1.1 request:

~~~text
Client -- TCP connection #1 --> Nginx stream --> Backend A
    Request 1: GET /api/items       -> Backend A
    Request 2: GET /api/orders      -> Backend A
    Request 3: POST /api/orders     -> Backend A

Client -- TCP connection #2 --> Nginx stream --> Backend B
    Request 4: GET /api/items       -> Backend B
~~~

Trong ví dụ này, Nginx stream không biết ba request đầu có những đường dẫn nào. Nó chỉ chuyển byte của kết nối #1 đến backend A. **Kết nối mới** có thể được chọn sang backend khác theo round robin hoặc weight.

### 1.3. Bảng so sánh nhanh

| Tiêu chí | HTTP load balancing | TCP connection load balancing |
| --- | --- | --- |
| Ngữ cảnh Nginx | **http { ... }** | **stream { ... }** |
| Đơn vị lựa chọn thường dùng | **Một HTTP request** được proxy | **Một kết nối TCP** |
| Hiểu method, path, header HTTP? | Có | Không, với TCP proxy thuần túy |
| Dùng server_name và location theo Host/URI? | Có | Không dùng location HTTP trong stream |
| Chuyển request trên cùng client TCP connection tới peer khác? | Có thể, giữa các HTTP request | Không, trong phiên TCP đang proxy |
| Can thiệp URI/header/cookie? | Có, qua các chỉ thị HTTP | Không khi chỉ chuyển byte TCP |
| TLS thông thường | Có thể kết thúc TLS và đọc HTTP | Có thể chuyển nguyên TLS hoặc kết thúc TLS ở tầng stream |
| Đánh giá traffic phân phối | Request được gửi upstream | Kết nối upstream được thiết lập |
| Trường hợp tiêu biểu | Website, REST API, reverse proxy, cache | TCP tùy ý, TLS passthrough, giao thức không phải HTTP |

**Cả hai đều có thể dùng upstream và weight**, nhưng các upstream được định nghĩa **trong ngữ cảnh khác nhau**. Không lấy nguyên một cấu hình upstream ở http rồi cho rằng nó tự được chia sẻ với stream.

## 2. HTTP và TCP không phải hai tên của cùng một thuật toán

Round robin, weighted round robin hay least connections là **thuật toán lựa chọn peer**. HTTP và TCP là **mức ngữ nghĩa của lưu lượng** mà Nginx xử lý.

Ta có hai câu hỏi độc lập:

1. **Chọn lúc nào?** Mỗi request HTTP hay mỗi kết nối TCP?
2. **Chọn theo nguyên tắc nào?** Round robin, weight, least connections, hash...?

Ví dụ:

~~~text
Nginx HTTP:
    request 1 -> peer A
    request 2 -> peer B
    request 3 -> peer A

Nginx stream TCP:
    connection 1 -> peer A
    connection 2 -> peer B
    connection 3 -> peer A
~~~

Nếu dùng weight 3:1 cho hai peer A và B, trong điều kiện mọi peer đều đủ điều kiện và không có yếu tố khác, tỷ lệ danh nghĩa là:

~~~text
HTTP:  khoảng 75% số request proxy tới A; 25% tới B.
TCP:   khoảng 75% số kết nối mới tới A; 25% tới B.
~~~

**75% kết nối không có nghĩa 75% request hay 75% băng thông.** Một kết nối TCP có thể gửi vài byte rồi đóng hoặc có thể giữ nhiều giờ, truyền hàng triệu message. Do đó, cùng trọng số nhưng hiệu quả tải thực tế giữa HTTP và TCP có thể khác rất lớn.

### 2.1. Ví dụ định lượng

Giả sử một TCP proxy dùng weight A:B=1:1 và có hai kết nối:

| Kết nối | Backend được chọn | Số HTTP request bên trong | Tổng dữ liệu |
| --- | --- | ---: | ---: |
| TCP #1 | A | 100 | 20 MiB |
| TCP #2 | B | 1 | 100 KiB |

Theo **số kết nối**: A và B mỗi bên nhận 50%. Theo **số HTTP request thực sự**: A nhận 100/101 (khoảng 99%), B chỉ 1/101. Theo **bytes**, độ lệch còn có thể khác. Cân bằng kết nối không có thông tin để tự phân lại 99 HTTP request đã nằm trong kết nối #1.

Với HTTP proxy, Nginx có thể chọn backend cho mỗi request, nhưng nếu các request có chi phí rất khác nhau thì **chia đều số request cũng chưa chắc chia đều CPU hoặc latency**.

## 3. Hai module Nginx: http và stream

Nginx có hai nhóm cấu hình chính liên quan đến bài này:

~~~nginx
# Ví dụ cấu trúc ở cấp cao nhất, không lồng http vào stream.
events {
    worker_connections 1024;
}

http {
    upstream web_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18081;
        location / {
            proxy_pass http://web_pool;
        }
    }
}

stream {
    upstream tcp_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18082;
        proxy_pass tcp_pool;
    }
}
~~~

Ví dụ cho thấy sự khác biệt trong cú pháp:

- **http upstream** đứng trong khối http; server HTTP có thể chứa **location** và **proxy_pass http://web_pool**.
- **stream upstream** đứng trong khối stream; server TCP dùng **proxy_pass tcp_pool** ngay trong **stream server**, không có location HTTP.
- Hai nhóm upstream khác tên (**web_pool** và **tcp_pool**), và thuộc hai miền cấu hình độc lập dù cùng dùng những backend địa chỉ IP/cổng.
- Ở stream, Nginx không nhận biết được **/api**, **Host** hay **Content-Type** để chọn backend theo các quy tắc HTTP.

**Lưu ý cài đặt:** module **ngx_stream_module** có thể là module động hoặc không được cài sẵn trong một số bản đóng gói. Muốn dùng stream, Nginx phải có module tương ứng được build/cài và nạp đúng cách. Có thể kiểm tra phiên bản/tùy chọn build bằng **nginx -V**, xem cấu hình đang nạp qua **nginx -T**, rồi chạy **nginx -t**. Đừng chèn stream vào bên trong http hoặc giả định hệ thống nào cũng hỗ trợ stream khi chưa kiểm tra.

### 3.1. Vì sao stream không xử lý đường dẫn /api?

HTTP request chạy trên TCP nhưng phần đầu của luồng byte mới chứa request line và header HTTP/1.1; với HTTPS, phần đó lại **được mã hóa**. Stream proxy không sử dụng HTTP parser để bóc tách URI và location. Nó cũng không làm rewrite **/api** hoặc tự thêm các header **X-Forwarded-For**. Những việc đó thuộc HTTP reverse proxy hoặc các hệ thống chuyên xử lý giao thức ở tầng ứng dụng.

Nếu mục tiêu là chia traffic **/api/** sang cụm API và **/static/** sang cụm file tĩnh theo path, hãy chọn HTTP proxy (hoặc một tầng L7 tương đương). Nếu cần chuyển nguyên TLS/TCP tới một server mà proxy không cần thấy request HTTP, stream phù hợp hơn.

## 4. Cấu hình HTTP load balancing cho website và API

Ví dụ HTTP dùng weighted round robin giữa hai backend có cùng API contract:

~~~nginx
# Đặt trong ngữ cảnh http của Nginx.
upstream http_api_pool {
    server 10.0.1.11:8080 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 weight=1 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api.key;

    location ^~ /api/ {
        proxy_pass http://http_api_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Forwarded "";
        proxy_set_header Connection "";
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

Đây là mô hình **Nginx trực tiếp nhận HTTPS ở edge**, không có proxy khác phía trước; nếu có CDN/LB thì phải sửa cách xác định IP và scheme công khai theo trust boundary. Chứng chỉ và backend IP chỉ là ví dụ; không chạy nguyên bản trên máy sản xuất.

**Giải thích:**

1. TLS được Nginx kết thúc ở **listen 443 ssl**, nên Nginx có thể đọc HTTP Host và URI.
2. **location ^~ /api/** quyết định request API đi tới pool nào.
3. **proxy_pass http://http_api_pool** chọn upstream HTTP và giữ nguyên URI trong trường hợp không rewrite, vì không khai báo phần URI cuối.
4. Các **server weight=3/1** điều chỉnh tỷ lệ lựa chọn **HTTP request** gần 75%/25% trong điều kiện bình thường.
5. **keepalive 16** điều khiển pool kết nối idle tới upstream theo cơ chế tương ứng; nó không biến round robin thành affinity cho một client.
6. Backend vẫn phải có xác thực, phân quyền và cùng API contract trên mọi instance.

### 4.1. Nginx HTTP có thể làm gì mà stream TCP không làm?

Trong **http**, bạn có thể cấu hình riêng từng URI:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location ^~ /api/ {
        proxy_pass http://http_api_pool;
    }

    location /static/ {
        root /srv/www;
        expires 1h;
    }
}
~~~

Ngoài routing theo path, các tính năng HTTP có thể gồm **proxy_cache**, **client_max_body_size**, thay/kiểm soát header, xác thực theo location, **limit_req**, request/response buffering, rewrite và logging HTTP status. Chúng không tự xuất hiện nếu chỉ khai báo TCP stream.

Đặc biệt, việc HTTP proxy **có thể** phân phối theo từng request không có nghĩa Nginx tự tạo được session consistency. Nếu backend lưu session chỉ trong RAM, các request nối tiếp có thể thấy trạng thái khác nhau; cần session store dùng chung hoặc affinity theo nhu cầu nghiệp vụ.

## 5. Cấu hình TCP connection load balancing cho một dịch vụ

Ví dụ stream TCP dùng weighted round robin. Nó không giả định dữ liệu bên trong phải là HTTP:

~~~nginx
# Đặt trong ngữ cảnh stream của Nginx, không phải http.
upstream tcp_service_pool {
    server 10.0.2.11:9000 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.2.12:9000 weight=1 max_fails=2 fail_timeout=10s;
}

server {
    listen 9000;
    proxy_connect_timeout 3s;
    proxy_timeout 60s;
    proxy_pass tcp_service_pool;
}
~~~

Nginx chọn peer khi một client TCP connection cần được proxy rồi chuyển byte hai chiều. Chỉ thị **proxy_timeout** ở stream là thời gian chờ giữa các thao tác đọc/ghi trên những chiều truyền tương ứng, **không phải tổng thời lượng tối đa cố định của mọi phiên**.

Với một backend TCP tùy ý, không thể tự suy rằng server sẽ trả HTTP 200 hay cho phép gửi request HTTP. Cần client và công cụ kiểm thử **đúng giao thức dịch vụ** đó. Ví dụ nếu upstream là database TCP, phải dùng driver phù hợp hoặc công cụ kiểm tra kết nối, chứ không dùng curl HTTP để suy luận hành vi protocol.

### 5.1. Nginx stream không hiểu HTTP Host hoặc URI

Một số điều **không làm được** bằng TCP stream thuần túy:

- Chọn backend dựa trên **GET /api/orders** so với **GET /static/app.js**.
- Chèn header **X-Forwarded-Proto** hoặc **X-Request-ID** vào một HTTP request.
- Trả response HTTP 302/404 riêng theo location URI.
- Bật **proxy_cache** HTTP hoặc giới hạn request body bằng **client_max_body_size**.
- Phân phối hai HTTP request cùng một TCP connection sang hai peer khác nhau.

Ngược lại, stream có thể proxy **giao thức TCP không phải HTTP** mà Nginx HTTP module không hiểu. Đây là lý do phân biệt **ngữ nghĩa xử lý** thay vì nghĩ stream là “HTTP proxy nhanh hơn”.

### 5.2. Một kết nối lâu dài có thể làm lệch tải

Giả sử backend A nhận kết nối TCP dùng để đồng bộ dữ liệu nhiều giờ, còn B nhận các kết nối ngắn. Dù round robin phân phối **số kết nối mới** tương đối đều, B có thể rảnh hơn hoặc A có thể giữ nhiều tài nguyên. Khi workload chủ yếu là kết nối lâu dài, cần theo dõi **active connections, bytes/second, session duration, CPU và memory**, không chỉ đếm số lần chấp nhận kết nối.

## 6. HTTP keep-alive và HTTP/2 làm khác biệt dễ bị bỏ sót

### 6.1. HTTP/1.1 keep-alive: nhiều request dùng cùng một TCP connection

Một trình duyệt hoặc HTTP client có thể giữ kết nối TCP tới Nginx và gửi nhiều request HTTP/1.1 nối tiếp. HTTP load balancer nhận từng request và có thể chọn các backend khác nhau. TCP load balancer thì chỉ thấy một kết nối và gắn nó với peer đã chọn.

| Yêu cầu trên cùng client TCP connection | Nginx HTTP | Nginx TCP stream |
| --- | --- | --- |
| GET /a | Có thể chọn A | Chọn A khi mở kết nối |
| GET /b | Có thể chọn B | Vẫn A |
| GET /c | Có thể chọn A hoặc C | Vẫn A |

Thứ tự backend HTTP phụ thuộc thuật toán và các trạng thái vận hành; bảng mang tính minh họa chứ không bảo đảm yêu cầu thứ hai luôn sang B.

### 6.2. HTTP/2: nhiều stream HTTP trên một kết nối

Với HTTP/2, một client có thể ghép **nhiều stream HTTP đồng thời** trên một kết nối TCP/TLS. Nếu Nginx **kết thúc HTTP/2** ở lớp HTTP, nó có thể xử lý và phân phối các request/stream HTTP tới backend theo chính sách proxy. Nếu Nginx làm **TCP/TLS passthrough**, toàn bộ kết nối HTTP/2 được mã hóa đi tới **một peer**; Nginx stream không đọc từng HTTP/2 stream.

~~~mermaid
flowchart TD
    H["Client<br/>1 TCP + TLS, nhiều HTTP/2 streams"] --> D{"Kiểu proxy"}
    D -->|"Nginx HTTP kết thúc TLS/HTTP2"| L["Đọc request từng stream"]
    L --> A["Request #1 -> Backend A"]
    L --> B["Request #2 -> Backend B"]
    D -->|"Nginx TCP passthrough"| T["Giữ một TCP/TLS connection"]
    T --> C["Tất cả HTTP/2 streams -> Backend C"]
~~~

Điều này đặc biệt đáng chú ý khi client hoặc service mesh tái sử dụng kết nối dài. Dù Nginx stream dùng weight=1:1, **một kết nối HTTP/2 có hàng nghìn request** vẫn chỉ đi một backend.

### 6.3. Kết nối keepalive tới upstream là chuyện khác

Có **hai chặng** cần phân biệt:

~~~text
Client <--- kết nối thứ nhất ---> Nginx <--- kết nối thứ hai ---> Backend
~~~

HTTP keep-alive giữa **client và Nginx** giúp tái sử dụng socket phía client. Upstream keepalive giữa **Nginx và backend** giúp tái sử dụng socket phía server. Chúng không bắt buộc gắn một-một; Nginx có thể nhận nhiều request trên cùng client connection rồi sử dụng những kết nối upstream khác nhau. Vì vậy, đừng suy việc cấu hình **keepalive** trong upstream có nghĩa Nginx HTTP phải giữ mọi request của một client ở cùng peer.

## 7. TLS termination, TLS passthrough và SNI

TLS là một khác biệt kiến trúc quan trọng khi quyết định dùng HTTP hay TCP load balancing.

### 7.1. Nginx HTTP kết thúc TLS, nhìn được Host và URI

~~~text
Client --HTTPS--> Nginx HTTP (giải mã TLS) --HTTP/HTTPS--> Backend
                         |
                         +-- đọc Host, path, header, method
                         +-- chọn location /api/, /static/, ...
                         +-- cấu hình cache, limit, auth, logging
~~~

Khi Nginx có chứng chỉ TLS phù hợp và xử lý HTTP ở edge, nó mới thực hiện được path-based routing cho HTTPS. Chặng từ Nginx đến backend có thể dùng HTTP nội bộ hoặc HTTPS theo yêu cầu bảo mật riêng. TLS termination không có nghĩa lưu lượng nội bộ tự được mã hóa.

### 7.2. Nginx stream chuyển nguyên TLS (passthrough)

~~~text
Client --TLS mã hóa--> Nginx stream --TLS vẫn mã hóa--> Backend
                      (không giải mã payload HTTP)
~~~

Trong trường hợp này, **chứng chỉ và quá trình kết thúc TLS** thường nằm ở backend. Nginx stream chuyển dữ liệu TCP/TLS đến backend, không đọc được HTTP path hoặc header bên trong TLS, nên không dùng được location HTTP để chia traffic theo **/api/**.

Ví dụ khái niệm cấu hình TCP passthrough:

~~~nginx
# Trong stream { ... }.
upstream tls_backends {
    server 10.0.2.11:443;
    server 10.0.2.12:443;
}

server {
    listen 443;
    proxy_pass tls_backends;
}
~~~

**Không đặt listen 443 ssl** trong ví dụ passthrough này: một stream server dùng **listen ... ssl** để kết thúc TLS tại Nginx sẽ là mô hình khác. Trong cấu hình passthrough đơn giản, Nginx không cần chứng chỉ của website, còn backend phải có chứng chỉ hợp lệ cho tên miền mà client đang truy cập.

### 7.3. ssl_preread có thể quan sát SNI, nhưng không đọc HTTP path

Trong một số tình huống, Nginx stream sử dụng module **ngx_stream_ssl_preread_module** để đọc một phần metadata trong **TLS ClientHello** mà **không kết thúc TLS**. Một ví dụ là hostname **SNI**, từ đó chuyển **kết nối TCP** tới một nhóm backend thích hợp.

~~~nginx
# Các khối dưới đây đặt bên trong stream { ... }.
# Yêu cầu module stream_ssl_preread được cài/nạp.
map $ssl_preread_server_name $tcp_target {
    app.example.test app_tls_pool;
    api.example.test api_tls_pool;
    default          default_tls_pool;
}

upstream app_tls_pool {
    server 10.0.2.11:443;
}
upstream api_tls_pool {
    server 10.0.2.12:443;
}
upstream default_tls_pool {
    server 10.0.2.13:443;
}

server {
    listen 443;
    ssl_preread on;
    proxy_pass $tcp_target;
}
~~~

Cấu hình minh họa chọn **pool theo tên SNI**, không phải chọn backend theo **Host** hay **URI path** của HTTP request. Tất cả dữ liệu HTTP sau ClientHello vẫn được chuyển như một luồng TLS tới peer được chọn. Có client không gửi SNI; trong các môi trường có **Encrypted ClientHello (ECH)**, tên SNI hữu ích cho định tuyến có thể bị che khuất hoặc chỉ phản ánh tên ngoài. Phải thiết kế nhánh mặc định, backend certificate và kiểm tra tương thích thực tế.

**SNI cũng không phải bằng chứng xác thực tên miền.** Client có thể khai báo giá trị SNI theo ý muốn, vì vậy quy tắc phân luồng phải kèm chính sách mạng và kiểm tra TLS thích hợp ở nơi kết thúc TLS.

### 7.4. Stream vẫn có thể kết thúc TLS

Không nên khẳng định mọi cấu hình stream đều bắt buộc passthrough. Nếu module SSL stream được hỗ trợ, Nginx có thể **kết thúc TLS ở lớp stream** rồi chuyển dữ liệu plaintext tới một upstream TCP, hoặc sử dụng TLS cho chặng tới backend. Nhưng dù đã kết thúc TLS ở stream, nếu chỉ dùng proxy TCP thì nó **không tự trở thành HTTP reverse proxy có location/cache/header rewriting**. Muốn xử lý HTTP, cần ngữ cảnh HTTP hoặc tầng ứng dụng tương ứng.

## 8. WebSocket, SSE và gRPC: chọn mức cân bằng dựa trên giao thức

| Workload | HTTP proxy thường làm gì? | TCP stream proxy thường làm gì? | Điểm vận hành quan trọng |
| --- | --- | --- | --- |
| REST API GET/POST | Chọn theo HTTP request; có thể route theo path | Chọn theo TCP connection | REST thường hợp với L7 nếu cần URI/header |
| WebSocket | Xử lý HTTP Upgrade rồi chuyển thành đường truyền hai chiều tới peer đã chọn | Chọn peer cho TCP connection chứa cả handshake và traffic | Một WebSocket sống lâu không tự được cân bằng lại |
| Server-Sent Events (SSE) | Một HTTP response mở lâu; cần xét response buffering | Chuyển byte của một connection tới peer | Nhiều SSE lâu dài cần quan sát active sessions |
| gRPC qua HTTP/2 | Có thể làm reverse proxy gRPC bằng **grpc_pass** và định tuyến dịch vụ phù hợp | TLS/TCP passthrough giữ cả kết nối HTTP/2 ở một peer | Một HTTP/2 connection có nhiều RPC streams |
| Database dùng TCP riêng | Nginx http không tự hiểu protocol database | Stream TCP có thể chuyển tiếp kết nối | Đặt thời gian chờ và cơ chế failover phù hợp |
| TLS service khác HTTP | HTTP proxy không nhất thiết phù hợp | Stream có thể passthrough hoặc kết thúc TLS theo cấu hình | SNI/PROXY protocol/trust cần xét riêng |

### 8.1. WebSocket qua HTTP không phải “mỗi message một lần cân bằng”

WebSocket thường bắt đầu từ request HTTP Upgrade; HTTP reverse proxy quyết định backend **khi thiết lập kết nối nâng cấp**. Sau khi nâng cấp, dữ liệu WebSocket được trao đổi trên kết nối tới backend đã chọn. Nginx **không chọn lại backend cho mỗi WebSocket message**.

Ví dụ cấu hình HTTP Upgrade cơ bản:

~~~nginx
# Trong http { ... }.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_pool {
    server 10.0.2.21:8080;
    server 10.0.2.22:8080;
}

server {
    listen 80;
    server_name ws.example.test;

    location /ws/ {
        proxy_pass http://ws_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 1h;
    }
}
~~~

Với hệ thống WebSocket có hàng chục nghìn kết nối giữ lâu, cần đánh giá độ lệch số **kết nối đang hoạt động**, không chỉ số lần HTTP Upgrade đã đến từng instance. Cần heartbeat/ping phù hợp để các timeout không cắt kết nối đang có ý nghĩa.

### 8.2. gRPC và HTTP/2 không thể suy từ ví dụ HTTP/1.1

gRPC thường chạy trên HTTP/2 và dùng **grpc_pass** ở Nginx HTTP module với các điều kiện giao thức phù hợp. Khi Nginx làm L7 gRPC proxy, mỗi RPC được thể hiện theo HTTP/2 stream và việc chọn upstream diễn ra ở tầng ứng dụng được proxy; một RPC streaming vẫn có thể sống lâu.

Nếu Nginx dùng stream TLS passthrough trước gRPC backend, toàn bộ kết nối HTTP/2 được chọn tới **một** peer. Điều này có thể tạo lệch tải lớn khi một client dùng số lượng ít kết nối nhưng rất nhiều RPC.

Không copy nguyên **proxy_pass**, **proxy_set_header** và timeout từ ví dụ REST sang gRPC; cần đọc đúng nhóm chỉ thị **grpc_*** và thử với gRPC client.

## 9. Tính liên tục phiên, sticky routing và trạng thái backend

TCP stream chọn một peer cho một kết nối; về mặt kỹ thuật, điều này khiến mọi byte trên **kết nối đó** đi cùng một backend. Tuy nhiên, đó **không phải session affinity của người dùng xuyên nhiều kết nối**:

- Người dùng có thể đóng TCP connection rồi mở connection mới; round robin có thể chọn backend khác.
- Một trình duyệt có thể mở **nhiều kết nối TCP** đồng thời và chúng có thể đi các peer khác nhau.
- Một mobile client có thể reconnect sau đổi mạng và được chọn sang peer khác.
- Nhiều người dùng sau NAT có thể dùng cùng IP nhưng không phải cùng session.

Ở HTTP, nếu cần duy trì session, có thể dùng **session store dùng chung**, token có thể xác minh trên mọi backend hoặc cơ chế affinity được chọn có ý thức. Ở TCP, ứng dụng có state gắn với một kết nối cần thiết kế quy trình reconnect, phục hồi state hoặc chia sẻ dữ liệu khi peer chết.

**Kết nối giữ nguyên peer trong khi sống** không đồng nghĩa **backend xử lý giao dịch bền vững**. Với database protocol hoặc message stream, nếu peer lỗi giữa chừng, Nginx không thể tự phục hồi transaction đã chạy dở bằng cách chuyển một nửa luồng byte sang peer khác.

## 10. Health checks, lỗi và retry khác nhau thế nào?

### 10.1. HTTP proxy có ngữ nghĩa lỗi ở mức request

Trong ngữ cảnh HTTP, Nginx có thể nhận diện một số lỗi kết nối, timeout hoặc HTTP response từ upstream. Các chỉ thị như **proxy_next_upstream** xác định điều kiện được cân nhắc thử peer khác:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_next_upstream error timeout;
        proxy_next_upstream_tries 2;
    }
}
~~~

Nginx chỉ có thể retry khi các điều kiện giao thức và trạng thái truyền response/body cho phép. Nó không thể tùy ý chuyển backend sau khi đã gửi một phần response tới client. Request không idempotent như POST đặt hàng cần được bảo vệ để tránh thao tác lặp; không bật retry non_idempotent tùy tiện. **proxy_request_buffering off** còn làm giới hạn khả năng retry sau khi đã bắt đầu streaming request body.

### 10.2. TCP proxy chỉ có thể thử peer khác trong giới hạn phiên

Trong ngữ cảnh stream, **proxy_next_upstream** cũng tồn tại nhưng ngữ nghĩa khác: nó liên quan đến việc thử server khác khi **không thiết lập được kết nối** tới peer trước:

~~~nginx
upstream tcp_pool {
    server 10.0.2.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.2.12:9000 max_fails=2 fail_timeout=10s;
}

server {
    listen 9000;
    proxy_connect_timeout 3s;
    proxy_next_upstream on;
    proxy_next_upstream_tries 2;
    proxy_pass tcp_pool;
}
~~~

Sau khi đã nối thành công và trao đổi dữ liệu của một phiên TCP, việc backend đứt kết nối **không có nghĩa Nginx có thể nối sang peer khác và tiếp tục luồng ở đúng vị trí cũ**. Backend mới không có trạng thái phiên TCP/transaction trước đó. Ứng dụng hoặc client phải tự có cơ chế reconnect, retry và đồng bộ trạng thái tương ứng.

### 10.3. Passive health và giới hạn suy luận

Trong nhiều triển khai Nginx Open Source, **max_fails** và **fail_timeout** cho phép đánh dấu peer tạm không khả dụng dựa trên **thất bại giao tiếp được quan sát**. Đây không phải cam kết rằng Nginx đã chủ động gọi endpoint healthcheck của ứng dụng và xác minh database/logic nghiệp vụ còn khỏe.

| Sự cố | HTTP load balancing | TCP connection load balancing |
| --- | --- | --- |
| Backend từ chối TCP connection | Có thể thử peer khác nếu còn điều kiện | Có thể thử peer khác trước khi thiết lập phiên |
| Backend trả HTTP 500 | Nginx HTTP biết status, cách retry do chính sách | Stream không đọc HTTP status bên trong |
| Backend kết nối được nhưng API nghiệp vụ lỗi | Có thể quan sát HTTP status/log, cần health app phù hợp | Kết nối TCP thành công không chứng minh app khỏe |
| Backend ngắt giữa phiên đang truyền | Không thể tùy ý phát lại dữ liệu đã trả client | Không thể chuyển nguyên phiên sang peer mới |
| POST/giao dịch có tác dụng phụ | Cần idempotency/retry policy | Cần transaction recovery ở ứng dụng/client |

Health checks chủ động có thể phụ thuộc phiên bản, module hoặc sản phẩm Nginx. Không kết luận phiên bản đang chạy có tính năng đó chỉ vì một ví dụ trên mạng sử dụng cú pháp tương tự.

## 11. Client IP, PROXY protocol và ranh giới tin cậy

Trong HTTP reverse proxy, Nginx có thể chủ động gửi metadata bằng header:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Forwarded "";
}
~~~

Đoạn này giả định **Nginx là proxy biên trực tiếp nhận request**; nếu đứng sau CDN/load balancer phải xác định lại client IP qua proxy đáng tin cậy. Các header **X-Forwarded-For/X-Real-IP** đều là dữ liệu HTTP, không phải bằng chứng xác thực nếu backend cho phép client gọi trực tiếp hoặc tin header chưa được kiểm soát.

### 11.1. Stream không thể tự chèn X-Forwarded-For vào TCP payload

Với TCP stream, Nginx không hiểu HTTP header nên không thể dùng **proxy_set_header** của HTTP module để thêm X-Forwarded-For. Backend TCP thường nhìn thấy IP peer là **Nginx**. Nếu ứng dụng/backend cần biết địa chỉ client gốc, một lựa chọn thường gặp là **PROXY protocol** do proxy gửi trên kết nối mới.

~~~nginx
# Đặt trong stream { ... }.
upstream tcp_pool {
    server 10.0.2.11:9000;
    server 10.0.2.12:9000;
}

server {
    listen 9000;
    proxy_pass tcp_pool;
    proxy_protocol on;
}
~~~

**proxy_protocol on** trong stream proxy khiến Nginx gửi một **PROXY protocol header** tới upstream trước byte payload ứng dụng. **Backend buộc phải hỗ trợ và được cấu hình nhận PROXY protocol** trên cổng này. Nếu backend chỉ biết HTTP thuần hoặc protocol tùy ý không hiểu PROXY, các byte đầu sẽ bị diễn giải sai và kết nối có thể thất bại.

PROXY protocol **không phải X-Forwarded-For** và không phải HTTP header. Cần quản lý chính xác ai có quyền gửi PROXY protocol tới backend; nếu ai cũng có thể kết nối trực tiếp và tự gửi header giả, IP ghi trong PROXY protocol cũng có thể bị giả mạo.

### 11.2. Khi Nginx nhận PROXY protocol từ proxy phía trước

Một Nginx stream nằm sau load balancer có thể cấu hình listener để **mong đợi** PROXY protocol từ LB:

~~~nginx
# Chỉ dùng khi LB thật sự gửi PROXY protocol.
server {
    listen 9001 proxy_protocol;
    proxy_pass tcp_pool;
}
~~~

Listener như vậy không phải endpoint TCP thông thường dành cho client tùy ý: client gửi thẳng payload không có PROXY header có thể bị từ chối hoặc không được xử lý đúng. Cần giới hạn nguồn kết nối bằng firewall/network policy, xác định đúng phiên bản protocol, và kiểm tra proxy chain. **Nhận PROXY protocol** và **gửi PROXY protocol tới upstream** là hai chiều độc lập, không tự động tương đương.

## 12. Giới hạn lưu lượng, buffering và cache theo từng lớp

### 12.1. Chính sách tầng HTTP

Khi làm HTTP reverse proxy, Nginx có thể:

- Dùng **limit_req** để hạn chế tần suất HTTP request theo khóa được định nghĩa.
- Dùng **client_max_body_size**, **proxy_request_buffering** để xử lý body upload.
- Dùng **proxy_buffering** và **proxy_cache** cho response phù hợp.
- Chặn phương thức hoặc đường dẫn theo **location**, kiểm tra header/cookie.
- Đọc status HTTP từ upstream để phân tích lỗi nghiệp vụ và vận hành.

### 12.2. Chính sách tầng stream

Ở stream, Nginx có các cơ chế riêng cho **số kết nối**, **tốc độ byte**, timeout hoặc giới hạn phiên theo module và cấu hình; chúng không tương đương với việc hiểu HTTP request. Ví dụ, giới hạn số kết nối TCP đồng thời theo IP không tự biến thành giới hạn **số HTTP request/giây**, vì một kết nối keep-alive có thể mang rất nhiều request.

Một công thức suy luận:

~~~text
HTTP request rate (requests/s) ≠ TCP connection rate (connections/s)
HTTP request concurrency    ≠ Số kết nối TCP đang mở
Số request mỗi backend      ≠ Tổng số byte mỗi backend nhận
~~~

Với ứng dụng WebSocket hoặc database TCP, **giới hạn kết nối** có thể quan trọng. Với REST API, **rate limit theo request hoặc account** thường phù hợp hơn. Không dùng một cơ chế L4 để thay hoàn toàn hạn mức bảo mật/kinh doanh tại backend.

## 13. Lab so sánh hai đường proxy với cùng backend HTTP

Mục tiêu lab là **quan sát đơn vị phân phối** bằng một cặp backend giả lập có thể hiển thị danh tính. Hai cổng vào Nginx đưa đến **cùng hai backend HTTP**, nhưng một cổng dùng **HTTP proxy** và một cổng dùng **TCP stream**:

~~~text
Client -> 127.0.0.1:18081 -> Nginx HTTP   -> backend A/B
Client -> 127.0.0.1:18082 -> Nginx stream -> backend A/B

Backend A: 127.0.0.1:19081
Backend B: 127.0.0.1:19082
~~~

Backend của lab là server HTTP chỉ để có một protocol dễ gửi bằng curl. **Dùng HTTP ở phía sau stream không biến stream thành HTTP proxy**: Nginx stream vẫn chỉ chuyển các byte HTTP như bất kỳ payload TCP nào.

### 13.1. Cấu hình lab ở hai ngữ cảnh

Giả sử Nginx có module stream và file được nạp ở **ngữ cảnh top-level**, nơi cho phép đặt cả hai khối **http** và **stream**. Nếu file của bạn được include **bên trong http**, không dán nguyên ví dụ chứa http/stream vào đó. Hãy ghép từng phần vào đúng ngữ cảnh hiện có.

~~~nginx
# Các khối này thuộc cấp cao nhất của file cấu hình ví dụ.
# events đã được Nginx cấu hình riêng trong cấu hình chính.

http {
    # Backend giả lập A.
    server {
        listen 127.0.0.1:19081;
        server_name _;
        default_type text/plain;

        location / {
            return 200 "backend=A path=$request_uri\n";
        }
    }

    # Backend giả lập B.
    server {
        listen 127.0.0.1:19082;
        server_name _;
        default_type text/plain;

        location / {
            return 200 "backend=B path=$request_uri\n";
        }
    }

    upstream http_demo_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18081;
        server_name _;

        location / {
            proxy_pass http://http_demo_pool;
            proxy_set_header Host $host;
        }
    }
}

stream {
    upstream stream_demo_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18082;
        proxy_pass stream_demo_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
~~~

**Tránh trùng khối http/events ở máy thật.** Nginx thông thường đã có **events** và **http** trong cấu hình chính. Muốn thử theo cách ghép cấu hình, đặt backend/proxy HTTP vào http hiện có và **stream** ở top-level sau khi xác nhận module stream đã được nạp. Không thay đổi các file khác trong bài tập chỉ để lắp lab nếu môi trường không có quyền hoặc thiếu module.

### 13.2. Xác nhận backend và một request đơn

Sau khi đưa vào đúng config và xác minh các cổng localhost chưa bị chiếm:

~~~bash
sudo nginx -t
sudo nginx -s reload

curl -sS http://127.0.0.1:19081/identify
curl -sS http://127.0.0.1:19082/identify

curl -i http://127.0.0.1:18081/identify
curl -i http://127.0.0.1:18082/identify
~~~

Hai backend giả lập lần lượt trả **backend=A** và **backend=B**. Cả hai cổng proxy 18081/18082 đều có thể trả response HTTP từ backend; khác biệt chính nằm ở **đơn vị được cân bằng**, không phải việc curl có thể đọc response.

### 13.3. Nhiều HTTP request trong **một** TCP connection

Đây là phép thử quan trọng nhất:

~~~bash
# Dùng một tiến trình curl cho hai URL cùng origin và HTTP/1.1.
curl -v --http1.1 \
  http://127.0.0.1:18081/a \
  http://127.0.0.1:18081/b

curl -v --http1.1 \
  http://127.0.0.1:18082/a \
  http://127.0.0.1:18082/b
~~~

Quan sát **-v** để xác nhận curl **thực sự tái sử dụng cùng kết nối TCP** giữa /a và /b. Curl có thể mở lại kết nối nếu server đóng nó hoặc vì lý do khác; **nếu không thấy tái sử dụng kết nối, lần thử đó chưa chứng minh sự khác biệt**.

Khi một TCP connection được tái sử dụng thành công:

| Cổng thử | Nginx chọn peer theo | Hai response /a và /b có thể đến từ |
| --- | --- | --- |
| 18081 (HTTP) | Từng request HTTP | A rồi B, hoặc một chuỗi theo trạng thái HTTP upstream |
| 18082 (stream TCP) | Cùng một TCP connection | **Cùng backend**, A/A hoặc B/B |

HTTP proxy **có thể** chọn hai backend khác nhau; không bảo đảm cặp response luôn A/B nếu nhiều worker hoặc các request khác tác động trạng thái. TCP stream có tính chất chắc chắn hơn tại đây: **khi hai request đi trong cùng kết nối đã thiết lập, chúng đi tới cùng peer của kết nối đó**.

### 13.4. Nhiều kết nối riêng biệt

~~~bash
for i in $(seq 1 20); do
    curl -sS -H 'Connection: close' \
      http://127.0.0.1:18082/identify
done
~~~

Mỗi lời gọi curl ở đây là một tiến trình riêng; client mở kết nối TCP mới để gọi stream proxy. Với round robin và hai backend khỏe, số kết nối được chọn về lâu dài có xu hướng xấp xỉ **1:1**. Nếu dùng weight A:B=3:1 trong stream upstream, kỳ vọng khoảng **75% kết nối mới** tới A, không nhất thiết 75% số HTTP request khi mỗi kết nối có số request khác nhau.

### 13.5. Giới hạn của lab

- Hai backend A/B nằm trong cùng tiến trình/máy Nginx để dễ quan sát, không mô phỏng công suất máy độc lập.
- Kết quả quan sát phụ thuộc số worker, trạng thái keepalive, cách curl tái sử dụng connection và lượng request khác đang chạy.
- Lab dùng HTTP plaintext qua stream để thấy nội dung; HTTPS passthrough cần backend thực có TLS và kiểm tra certificate, SNI riêng.
- Đây không phải benchmark công suất; không suy rằng stream luôn nhanh hơn HTTP chỉ từ số lần curl.

## 14. Logging: đếm request HTTP khác đếm phiên TCP

### 14.1. Access log trong http

Ví dụ đặt **trong ngữ cảnh http**:

~~~nginx
log_format http_lb
    'req="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time upstream_time="$upstream_response_time"';

access_log /var/log/nginx/http-lb.log http_lb;
~~~

Thông thường, một request HTTP tạo một bản ghi access log khi hoàn tất. **$upstream_addr** có thể liệt kê nhiều peer nếu đã retry. Khi đo load balancing HTTP, xác định rõ đang đếm **HTTP request của client**, **upstream attempt**, hay **response thành công**.

### 14.2. Access log trong stream

Ví dụ đặt **trong ngữ cảnh stream** khi stream log module khả dụng:

~~~nginx
log_format tcp_lb
    'peer="$remote_addr:$remote_port" '
    'upstream="$upstream_addr" '
    'session_time=$session_time '
    'bytes_received=$bytes_received bytes_sent=$bytes_sent';

access_log /var/log/nginx/tcp-lb.log tcp_lb;
~~~

Stream log ghi nhận **phiên/connection**, không có thông tin HTTP URI, method hoặc status nghiệp vụ bên trong TCP/TLS payload. Các biến **$bytes_received** và **$bytes_sent** biểu diễn byte Nginx nhận/gửi trên kết nối client ở tầng stream theo ý nghĩa của module, khác **$request_length** trong HTTP.

Với dịch vụ TCP, nên quan sát:

- **Số phiên mới/giây** và **số phiên đồng thời** tới từng upstream.
- **Thời gian phiên** và kết nối bị cắt sớm.
- **Lưu lượng byte** vào/ra trên từng peer.
- **Kết nối tới upstream thất bại** và lỗi timeout.
- **CPU, memory, network I/O** thực tế của backend.

**Không so sánh trực tiếp** số dòng http-lb.log và tcp-lb.log rồi kết luận thuật toán này cân bằng tốt hơn: mẫu số của chúng khác nhau.

## 15. Bảo mật và giới hạn triển khai

### 15.1. TLS passthrough giữ nội dung HTTP kín đối với Nginx

Khi Nginx stream chuyển nguyên TLS:

- Nginx không thấy HTTP header/path/body để áp dụng các kiểm tra L7 theo URI.
- TLS certificate được xác minh ở nơi client kết thúc TLS với backend, không tự kiểm chứng vì Nginx đang chuyển byte.
- Các thành phần bảo mật dựa trên HTTP (WAF theo request, auth theo path, cache policy) phải nằm ở backend hoặc một tầng L7 khác.
- Nếu backend bị gọi trực tiếp qua mạng khác, các chính sách đặt ở Nginx có thể bị bỏ qua; cần network policy rõ ràng.

### 15.2. PROXY protocol và forwarded headers phải có nguồn đáng tin cậy

PROXY protocol và X-Forwarded-For đều có thể bị giả khi nguồn gửi không tin cậy. Tất cả listener/backend tin metadata client IP phải hạn chế peer được kết nối và xác định proxy nào có quyền tạo thông tin đó. Tránh dùng IP lấy từ client tự khai để quyết định danh tính, phân quyền hoặc hạn mức thanh toán.

### 15.3. Cân bằng tải không tự giải quyết session/transaction

Cả HTTP và TCP load balancing đều không bảo đảm backend có cùng dữ liệu hoặc trạng thái. Session store, giao dịch database, idempotency, version API và chính sách rollback phải được thiết kế riêng.

### 15.4. Giới hạn kết nối không thay thế giới hạn request

Nếu cần chặn 100 request/giây mỗi người dùng, chỉ giới hạn 10 TCP connection/địa chỉ có thể không hiệu quả khi client giữ một connection rồi gửi nhiều request. Nếu cần chặn quá nhiều TCP sessions từ một nguồn, HTTP rate limit theo URI cũng không mô tả đầy đủ một dịch vụ TCP thuần túy.

## 16. Chọn HTTP hay TCP cho một hệ thống cụ thể

| Yêu cầu | Phù hợp hơn | Vì sao |
| --- | --- | --- |
| Route **/api/** và **/static/** tới pool khác nhau | **HTTP** | Cần đọc URI và location |
| Thay hoặc kiểm soát header Host, X-Forwarded-Proto | **HTTP** | Cần hiểu HTTP request |
| Cache response API GET theo chính sách | **HTTP** | Cần HTTP caching semantics |
| Cân bằng một protocol TCP không phải HTTP | **TCP stream** | Chuyển byte mà không cần parser HTTP |
| Passthrough TLS tới backend giữ chứng chỉ | **TCP stream** | Không kết thúc TLS ở Nginx |
| Chọn pool TLS theo SNI mà không giải mã HTTP | **TCP stream + ssl_preread** (nếu hỗ trợ) | SNI thuộc handshake, không phải URI |
| Phân phối request độc lập trên kết nối HTTP/2 dài | **HTTP/gRPC-aware proxy** | Cần nhìn được từng HTTP/2 stream/RPC |
| Một kết nối database phải giữ state phiên | **TCP stream**, kèm thiết kế reconnect | Chọn peer cho phiên TCP |
| Giới hạn HTTP requests/giây theo route | **HTTP** | Có thông tin URI/request |
| Quan sát status/latency từng HTTP request | **HTTP** | Có metadata HTTP |
| Quan sát kết nối/byte/độ dài phiên TCP | **TCP stream** | Log theo connection |

Thực tế có thể **kết hợp hai tầng**: một lớp TCP passthrough chọn cụm TLS theo SNI, và lớp HTTP ở phía sau kết thúc TLS, phân phối từng request theo path. Nhưng thiết kế đó cần giải quyết **nguồn IP gốc, PROXY protocol, TLS, timeout, health check, logging và số hop**, không chỉ thêm hai lần proxy_pass.

### 16.1. Quy trình quyết định

~~~mermaid
flowchart TD
    A["Ứng dụng cần cân bằng lưu lượng"] --> B{"Nginx có cần xem HTTP path/header?"}
    B -->|"Có"| H["Ưu tiên HTTP reverse proxy"]
    B -->|"Không"| C{"Có cần TLS passthrough<br/>hoặc protocol TCP riêng?"}
    C -->|"Có"| T["Cân nhắc stream TCP proxy"]
    C -->|"Không"| D{"Muốn chọn từng HTTP request<br/>trên keep-alive/HTTP2?"}
    D -->|"Có"| H
    D -->|"Không"| E["Đánh giá lại đặc tính kết nối,<br/>bảo mật và backend"]
    H --> V["Đo request rate, latency,<br/>HTTP status và upstream"]
    T --> W["Đo connection rate, active sessions,<br/>bytes và session duration"]
~~~

## 17. Sự cố thường gặp và cách nhận biết

| Triệu chứng | Lý do có thể | Cách kiểm tra |
| --- | --- | --- |
| Stream có weight 1:1 nhưng A xử lý phần lớn request HTTP | Một kết nối keep-alive/HTTP2 chứa nhiều request | Đếm TCP sessions và HTTP requests ở backend |
| Nginx stream không route được /api/ | Stream không phân tích HTTP URI | Chuyển routing path sang HTTP proxy |
| Backend HTTPS báo lỗi chứng chỉ qua stream passthrough | Backend trả certificate sai hostname hoặc thiếu TLS config | Kiểm tra SNI và chứng chỉ tại backend |
| Sau khi thêm PROXY protocol, backend trả lỗi ngay khi kết nối | Backend không hỗ trợ PROXY header | Kiểm tra thiết lập listener và protocol hai đầu |
| HTTP request tới nhiều backend làm session “mất” | State lưu RAM trên một instance | Session store/token chung hoặc affinity phù hợp |
| Stream log không có URI và HTTP status | Log theo TCP session, không hiểu HTTP | Dùng backend log hoặc HTTP proxy nếu cần chi tiết |
| gRPC load không cân dù TCP connection được chia đều | Một kết nối HTTP/2 chứa nhiều RPC stream | Đo per-RPC tại backend, cân nhắc gRPC-aware proxy |
| Retry sau khi backend TCP chết làm transaction hỏng | Không thể chuyển phiên đang chạy dở | Retry/reconnect ở client và recovery ứng dụng |
| HTTP proxy tạo 502/504 nhưng TCP port kiểm tra vẫn mở | Backend trả lỗi HTTP hoặc timeout ở tầng ứng dụng | Xem upstream status/time, backend log, health app |
| nginx -t báo unknown directive stream | Stream module chưa có hoặc chưa nạp; hoặc đặt sai ngữ cảnh | Xem nginx -V, module load và vị trí stream top-level |
| CDN → Nginx → backend mất IP gốc | Chỉ thấy peer gần nhất, chưa có hợp đồng forwarded/PROXY | Kiểm tra trust boundary và truyền metadata ở từng hop |
| Giới hạn 10 TCP connections vẫn có hàng nghìn HTTP request | Keep-alive/multiplexing gửi nhiều request mỗi socket | Dùng giới hạn request L7 hoặc auth nghiệp vụ |

Khi phân tích một hệ thống, hãy **vẽ topology trước**: tại tầng nào TLS kết thúc, Nginx đang chạy **http** hay **stream**, request/connection nào thực sự là đơn vị chọn peer, và backend có khả năng phục hồi khi kết nối bị đứt hay không.

## 18. Bài tập vận dụng

### Tình huống A — 100 request trên một kết nối

Client gửi **100 request HTTP/1.1** qua cùng một TCP keep-alive connection. Nginx có hai backend A/B với weight 1:1.

**Câu hỏi:** trong HTTP proxy, request có thể phân chia giữa A/B không? Với stream TCP proxy thì sao? **Gợi ý:** HTTP có thể lựa chọn lại theo từng request; stream giữ toàn bộ 100 request trong một kết nối ở peer đã chọn.

### Tình huống B — Cùng weight nhưng traffic lệch

Hai backend có weight 1:1. Stream proxy nhận hai kết nối: một kết nối gửi 1.000 message, kết nối khác gửi 1 message.

**Câu hỏi:** cân bằng số kết nối có đồng nghĩa cân bằng số message không? Cần bổ sung những metric nào? **Gợi ý:** đo message/s tại backend, byte rate, active sessions và thời gian phiên.

### Tình huống C — Route hai API theo path

Hệ thống cần proxy **/catalog/** tới service A và **/payment/** tới service B, cả hai dùng cùng domain HTTPS.

**Câu hỏi:** chọn http hay stream? TLS cần kết thúc ở đâu để Nginx đọc được URI? **Gợi ý:** HTTP reverse proxy phải nhìn được HTTP request, thường Nginx cần kết thúc TLS trước khi chọn location.

### Tình huống D — HTTPS certificate giữ tại backend

Yêu cầu Nginx không giữ private key của website, backend tự kết thúc TLS, nhưng vẫn muốn cân bằng nhiều máy cùng phục vụ một domain.

**Câu hỏi:** sử dụng mô hình nào? Nếu muốn phân nhóm theo SNI, cần module gì? Nginx có đọc được path không? **Gợi ý:** stream passthrough; ssl_preread có thể đọc SNI nhưng không đọc URI.

### Tình huống E — gRPC qua một kết nối dài

Một service gRPC dùng một HTTP/2 connection rồi tạo hàng nghìn RPC. Stream round robin phân phối TCP connection khá đều nhưng một backend quá tải.

**Câu hỏi:** vì sao? Nếu muốn phân phối từng RPC/stream, cần khả năng ở tầng nào? **Gợi ý:** hiểu gRPC/HTTP2 ở một lớp proxy L7 phù hợp.

### Tình huống F — Backend TCP lỗi giữa giao dịch

Nginx stream proxy một kết nối đang thực hiện giao dịch; backend chết sau khi nhận nửa luồng dữ liệu.

**Câu hỏi:** proxy_next_upstream có thể chuyển nửa dữ liệu còn lại sang máy khác không? Backend/client cần cơ chế gì để hồi phục? **Gợi ý:** không thể tiếp tục nguyên trạng phiên đã mất; cần reconnect và transaction recovery.

### Tình huống G — Truyền IP gốc

TCP proxy đứng trước một backend cần biết client IP. Đồng nghiệp bật **proxy_protocol on**, nhưng backend không được cấu hình hỗ trợ PROXY protocol và bắt đầu lỗi.

**Câu hỏi:** giải thích byte đầu upstream nhận, hai chiều gửi/nhận PROXY protocol, giới hạn nguồn tin cậy. Vì sao chỉ thêm X-Forwarded-For không có ý nghĩa với stream TCP thuần?

### Tình huống H — Kiểm chứng bằng lab

Sử dụng hai listener lab **18081** (HTTP) và **18082** (stream). Gọi hai URL trong cùng tiến trình curl, bật **-v** để xem có reuse TCP connection không. Khi nào bạn mới có thể khẳng định hai response của stream đã đi cùng một peer?

**Gợi ý:** phải xác nhận client thực sự tái sử dụng cùng socket; nếu mở hai kết nối độc lập, stream có thể round robin sang peer khác như dự kiến.

### Câu hỏi tự kiểm tra

1. HTTP load balancing và TCP connection load balancing khác nhau ở **đơn vị lựa chọn** nào?
2. Nginx HTTP dùng ngữ cảnh gì, Nginx TCP dùng ngữ cảnh gì?
3. Vì sao cùng một TCP keep-alive connection có thể đưa request đến hai backend trong HTTP proxy?
4. Tại sao stream proxy không tự phân phối từng HTTP/2 stream tới nhiều backend?
5. Weight 3:1 áp dụng lên số request hay số kết nối trong từng mô hình?
6. Cân bằng 50% số kết nối có bảo đảm cân bằng 50% bytes hoặc CPU không?
7. Khi nào cần kết thúc TLS tại Nginx để route theo URI?
8. TLS passthrough khác TLS termination ở điểm nào?
9. ssl_preread có thể đọc thông tin gì, và vì sao nó không đọc HTTP Host/path trong TLS?
10. WebSocket được chọn backend khi nào? Nginx có chọn lại theo từng message không?
11. Với gRPC, tại sao một kết nối HTTP/2 dài làm lệch tải ở TCP stream proxy?
12. HTTP proxy và TCP stream proxy có cùng điều kiện retry khi backend ngắt giữa phiên không?
13. Vì sao PROXY protocol cần backend hỗ trợ và nguồn kết nối đáng tin cậy?
14. Access log HTTP và access log stream có mẫu số khác nhau như thế nào?
15. Nếu yêu cầu giới hạn 100 HTTP request/giây, vì sao chỉ giới hạn số TCP connections là chưa đủ?

**Kết luận:** cân bằng tải **HTTP** quyết định **backend cho từng HTTP request** trong một mô hình Nginx hiểu method/URI/header; cân bằng tải **TCP** quyết định **backend cho từng kết nối**, rồi chuyển luồng byte hai chiều mà không tự đọc HTTP. Cùng một round robin hoặc weight có thể tạo tỷ lệ **request** và tỷ lệ **connection** khác hẳn nhau khi có keep-alive, HTTP/2, WebSocket hoặc gRPC streaming. Muốn chọn đúng, trước hết xác định **Nginx cần hiểu giao thức tới mức nào**, nơi kết thúc TLS, trạng thái phiên/backend, cơ chế retry/health và các metric thật cần cân bằng; sau đó mới cấu hình **http** hoặc **stream** phù hợp.
