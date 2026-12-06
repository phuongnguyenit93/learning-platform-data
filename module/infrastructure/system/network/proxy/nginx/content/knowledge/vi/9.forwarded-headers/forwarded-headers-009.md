# Tiếp nhận PROXY protocol từ bộ cân bằng tải đáng tin cậy

## 1. Bài toán: Nginx thấy IP của load balancer thay vì IP client

Một hệ thống triển khai Nginx phía sau bộ cân bằng tải TCP có đường đi:

~~~mermaid
flowchart LR
    C["Client\n198.51.100.24"] -->|"TCP/TLS"| L["Load balancer\n10.0.1.10"]
    L -->|"TCP đến 10.0.1.20:8443"| N["Nginx\n10.0.1.20"]
    N -->|"proxy_pass"| A["Ứng dụng\n127.0.0.1:3000"]
~~~

Nếu bộ cân bằng tải thiết lập **một kết nối TCP mới** tới Nginx, địa chỉ nguồn ở lớp TCP mà Nginx nhìn thấy thường là `10.0.1.10` (địa chỉ của load balancer), không phải `198.51.100.24` của client.

Điều này ảnh hưởng trực tiếp tới:

- **Access log**: tất cả request có thể mang cùng một IP là load balancer.
- **Rate limiting**: `limit_req_zone $binary_remote_addr` có thể gom mọi người dùng vào một khóa.
- **Kiểm soát truy cập**: chặn/cho phép theo IP client không hoạt động như dự kiến.
- **Ứng dụng backend**: không biết IP gốc khi cần ghi nhận, chống lạm dụng hoặc điều tra sự cố.

**PROXY protocol** giải quyết việc truyền thông tin địa chỉ nguồn/đích của **kết nối phía trước** sang máy nhận kết nối phía sau. Bộ cân bằng tải gửi một phần mở đầu có cấu trúc ở đầu kết nối TCP; Nginx đọc phần đó và có thể dùng nó để phục hồi IP client khi bộ cân bằng tải được tin cậy.

Bài thuộc chương **Header và IP gốc** của mô-đun **NETWORK_PROXY_NGINX**. Nó bổ sung nền tảng mạng cần thiết khi cấu hình Nginx làm web server/reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng, kiểm soát truy cập, logging và chẩn đoán backend.

**Sau bài này, người học có thể:**

1. Phân biệt PROXY protocol với các HTTP header `X-Forwarded-For`, `X-Real-IP` và `Forwarded`.
2. Giải thích vị trí PROXY protocol trong kết nối TCP và quan hệ với TLS.
3. Cấu hình `listen ... proxy_protocol`, `set_real_ip_from` và `real_ip_header proxy_protocol` đúng mục đích.
4. Hiểu ranh giới tin cậy: chỉ chấp nhận kết nối từ load balancer được cho phép, **không** tin nguồn khai báo từ Internet.
5. Kiểm tra `$proxy_protocol_addr`, `$remote_addr` và `$realip_remote_addr` trước/sau khi thay đổi địa chỉ client.
6. Kiểm thử trên loopback với `curl --haproxy-protocol` hoặc gói PROXY v1 thủ công, rồi chẩn đoán các lỗi thường gặp.

## 2. PROXY protocol là gì? Nó nằm ở tầng nào?

PROXY protocol là quy ước truyền **siêu dữ liệu về kết nối gốc** từ một proxy/load balancer tới bên nhận kết nối tiếp theo. Trong triển khai thường gặp, các byte mô tả địa chỉ nguồn/đích được gửi **ngay trước dữ liệu của giao thức ứng dụng** trên kết nối TCP mới.

~~~text
Kết nối client → load balancer:
    src=198.51.100.24:53000
    dst=203.0.113.10:443

Kết nối load balancer → Nginx:
    TCP peer thực tế: 10.0.1.10
    PROXY metadata: 198.51.100.24:53000 → 203.0.113.10:443
    Phần tiếp theo: HTTP hoặc TLS, tùy kiến trúc
~~~

PROXY protocol **không phải một HTTP request header**. Nó được gửi trước request line `GET /... HTTP/1.1` hoặc, trong cấu hình TLS passthrough, trước bản tin TLS ClientHello.

### Hai định dạng thường gặp

**Phiên bản 1 (v1)** là một dòng văn bản ASCII kết thúc bằng CRLF. Ví dụ:

~~~text
PROXY TCP4 198.51.100.24 203.0.113.10 53000 443\r\n
~~~

Chuỗi biểu diễn một dòng kết thúc bằng **hai byte CRLF thực**, không phải các ký tự gõ ra `\r\n` khi gửi trên mạng. Các trường lần lượt thể hiện kiểu địa chỉ, IP nguồn, IP đích, cổng nguồn và cổng đích của kết nối mà proxy mô tả.

**Phiên bản 2 (v2)** là định dạng nhị phân, có phần đầu riêng và có thể mang những trường thông tin bổ sung tùy bên gửi/bên nhận. Không xem v2 bằng cách đọc như một dòng HTTP hoặc thay nó bằng một string UTF-8. Một số phiên bản Nginx hỗ trợ truy cập metadata mở rộng của v2 qua các biến PROXY protocol TLV; không nên dựa vào những TLV không được hai phía xác nhận hỗ trợ.

| Thuộc tính | PROXY v1 | PROXY v2 |
| --- | --- | --- |
| Biểu diễn | Dòng văn bản | Nhị phân |
| Vị trí truyền | Đầu kết nối tới backend | Đầu kết nối tới backend |
| Thông tin phổ biến | IP/cổng nguồn và đích | IP/cổng và các trường mở rộng theo hỗ trợ |
| Dễ xem bằng công cụ văn bản | Có | Không |
| Mục tiêu bảo mật | Không tự xác thực danh tính bên gửi | Không tự xác thực danh tính bên gửi |

Nginx cần phiên bản/build hỗ trợ định dạng bộ cân bằng tải đang gửi. Hãy kiểm tra tài liệu phiên bản gói Nginx đang chạy nếu dùng v2 hoặc các TLV mở rộng.

**Quan trọng:** PROXY protocol **không được mã hóa hay ký xác thực một cách mặc định**. Giá trị IP trong metadata chỉ đáng tin nếu kết nối đến từ thiết bị/hạ tầng mà bạn đã xác thực và kiểm soát. Một client có thể tự tạo các byte PROXY hợp lệ khi nó kết nối trực tiếp tới listener đang mở công khai.

## 3. PROXY protocol khác X-Forwarded-For ở đâu?

Đây là điểm dễ nhầm nhất trong mô hình nhiều lớp proxy.

| Đặc điểm | PROXY protocol | `X-Forwarded-For` | `Forwarded` |
| --- | --- | --- | --- |
| Vị trí | Phần mở đầu của kết nối tới bên nhận | Header HTTP | Header HTTP chuẩn hóa về cú pháp |
| Dùng cho HTTP bắt buộc không? | Không; nằm ngoài cú pháp HTTP | Có, áp dụng ở tầng HTTP | Có, áp dụng ở tầng HTTP |
| Có thể mang IP client? | Có | Có | Có |
| Có thể mang cổng nguồn/đích? | Có, theo định dạng | Không có cấu trúc cổng chuẩn cho chuỗi XFF cơ bản | Có cú pháp thông số như `for`, `host`, `proto` |
| Có tự chứng minh nguồn đáng tin? | Không | Không | Không |
| Bên nhận phải hỗ trợ giao thức? | Có, phải biết đọc phần mở đầu | Ứng dụng/proxy HTTP đọc header | Ứng dụng/proxy HTTP đọc header |
| Khi truyền tiếp tới ứng dụng HTTP | Không tự biến thành header | Thường được Nginx chủ động gán lại | Cần chính sách tạo/chuyển tiếp riêng |

Ví dụ request HTTP mang XFF:

~~~http
GET /api/users HTTP/1.1
Host: api.example.test
X-Forwarded-For: 198.51.100.24
~~~

Một client độc hại cũng có thể **tự gửi header này**. Nếu ứng dụng tin giá trị từ bất kỳ request nào, kẻ tấn công có thể giả danh địa chỉ IP trong log, hạn mức hoặc policy. Tương tự, nếu Nginx nhận PROXY protocol từ kết nối trực tiếp không được kiểm soát, client có thể khai báo IP giả trong phần đầu PROXY.

**Kết luận:** cả PROXY protocol lẫn forwarded headers đều cần **ranh giới tin cậy**. Điểm khác nhau chủ yếu nằm ở **vị trí trên luồng mạng** và cách bên nhận phân tích chúng.

## 4. Hai việc cấu hình riêng: đọc metadata và áp dụng Real IP

Nginx cần ít nhất hai quyết định rõ ràng:

1. **Listener có mong đợi PROXY protocol không?**
2. **Khi nào địa chỉ trong PROXY protocol được dùng làm IP client chính thức?**

### 4.1. Cho phép Nginx đọc PROXY protocol trên listener

~~~nginx
server {
    listen 10.0.1.20:8080 proxy_protocol;
    server_name app.example.test;

    location / {
        return 200 "PROXY metadata received\n";
    }
}
~~~

Ở đây `proxy_protocol` là **tham số của `listen`**. Nó yêu cầu những kết nối tới listener này bắt đầu bằng phần mở đầu PROXY protocol hợp lệ.

Tác động:

- Bộ cân bằng tải **phải** gửi PROXY protocol tới listener.
- Kết nối HTTP bình thường gửi thẳng `GET / HTTP/1.1` vào listener đó sẽ không khớp giao thức đầu vào, thường bị đóng hoặc báo lỗi khi đọc phần đầu.
- Kết nối HTTPS bình thường bắt đầu trực tiếp bằng TLS ClientHello cũng không hoạt động nếu listener chờ phần đầu PROXY trước TLS.
- Không thể cho rằng cùng một socket sẽ tự nhận cả kết nối **có PROXY** và **không PROXY** nếu không có lớp phân tách giao thức khác.
- Nếu có nhiều HTTP `server` block dùng cùng địa chỉ/cổng, cấu hình listener cần nhất quán, tránh trộn giả định có/không có PROXY trên một endpoint.

**`listen ... proxy_protocol` chỉ yêu cầu phân tích metadata; bản thân nó không đủ để bảo đảm mọi directive và ứng dụng đều coi địa chỉ khai báo là client IP đáng tin.**

### 4.2. Dùng Real IP module để cập nhật `$remote_addr` từ nguồn tin cậy

Cấu hình ví dụ khi **chỉ load balancer `10.0.1.10` được phép kết nối**:

~~~nginx
http {
    # Chỉ tin đúng IP của load balancer/nguồn kết nối được quản trị.
    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    server {
        listen 10.0.1.20:8080 proxy_protocol;
        server_name app.example.test;

        location / {
            return 200 "client=$remote_addr\n";
        }
    }
}
~~~

`set_real_ip_from` chỉ ra **địa chỉ IP hoặc mạng của peer được phép cung cấp địa chỉ thay thế**. `real_ip_header proxy_protocol` yêu cầu Real IP module lấy địa chỉ mới từ metadata PROXY protocol, không phải từ header HTTP.

Bản Nginx phải có module **ngx_http_realip_module**. Tùy phương án đóng gói, module có thể được tích hợp trong binary hoặc cần được bật khi build. Nên kiểm tra `nginx -V`, cấu hình đang chạy và `nginx -t` để xác nhận directive được hỗ trợ.

Khi peer `10.0.1.10` kết nối và gửi metadata khai báo `198.51.100.24`:

- `$proxy_protocol_addr` chứa địa chỉ nguồn được khai báo trong phần PROXY.
- `$remote_addr` **sau khi Real IP được áp dụng** có thể trở thành `198.51.100.24`.
- `$realip_remote_addr` ghi lại địa chỉ peer ban đầu trước khi thay đổi, ở đây là `10.0.1.10`.
- `$proxy_protocol_port` chứa cổng nguồn được khai báo trong phần PROXY.

Nếu `real_ip_header proxy_protocol` không được cấu hình hoặc peer không nằm trong tập tin cậy, `$remote_addr` có thể tiếp tục là IP kết nối thực tế của load balancer hoặc nguồn khác. Khi debug, **không đồng nhất `$proxy_protocol_addr` với `$remote_addr`**.

### 4.3. Đặt cấu hình trust ở phạm vi nào?

`set_real_ip_from` và `real_ip_header` của HTTP Real IP module có thể được khai báo tại các ngữ cảnh được module hỗ trợ như `http`, `server` hoặc `location`. Với hệ thống chỉ có **một ranh giới nhận PROXY từ LB**, đặt rõ tại `http` hoặc `server` của listener liên quan thường dễ kiểm soát hơn so với rải rác nhiều location.

Ví dụ cấu hình cụ thể tại server:

~~~nginx
server {
    listen 10.0.1.20:8443 ssl proxy_protocol;
    server_name api.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    ssl_certificate /etc/nginx/tls/api.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/api.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Đây là mẫu **TLS passthrough qua LB**: load balancer gửi phần đầu PROXY rồi chuyển tiếp luồng TLS tới Nginx. Nginx nghe 8443, đọc metadata PROXY, sau đó xử lý TLS. Tệp chứng chỉ phải tồn tại, LB phải thực sự hỗ trợ PROXY protocol theo kiểu này, và **đường kết nối từ LB tới Nginx phải được khóa ở tầng mạng**.

Dòng `X-Forwarded-For $remote_addr` ở đây có chủ đích tạo **chuỗi một IP đã được Nginx xác thực từ PROXY protocol** thay vì nối theo header XFF bất kỳ do client cung cấp. Nếu hệ thống có CDN hoặc nhiều trusted proxy phía trước, cần thiết kế chính sách đầy đủ để giữ chuỗi hợp lệ thay vì luôn ghi đè bằng một IP.

## 5. Ranh giới tin cậy: chỉ chấp nhận LB được kiểm soát

**Lỗ hổng nguy hiểm:** đặt `listen 0.0.0.0:443 ssl proxy_protocol;` trên một endpoint Internet có thể kết nối trực tiếp mà không giới hạn nguồn. Kẻ tấn công có thể gửi phần đầu PROXY v1/v2 tự tạo với IP giả.

Ngay cả khi `set_real_ip_from` đã giới hạn việc **ghi đè `$remote_addr`**, một cấu hình khác vẫn có thể sử dụng trực tiếp `$proxy_protocol_addr` mà không kiểm tra peer. Vì vậy **không được dựa vào tính hợp lệ của cú pháp PROXY để suy ra tính xác thực của client**.

### Các lớp bảo vệ nên phối hợp

1. **Mạng:** chỉ cho phép IP/mạng chính xác của load balancer truy cập cổng PROXY listener của Nginx. Dùng firewall, security group, private subnet, ACL hoặc mTLS/IPsec theo hạ tầng.
2. **Nguồn tin cậy trong Nginx:** cấu hình `set_real_ip_from` khớp với những địa chỉ LB thực sự được phép; hạn chế dùng CIDR rộng như toàn bộ mạng nội bộ nếu nhiều máy khác có thể kết nối.
3. **Điểm vào độc lập:** nếu cần cho client truy cập trực tiếp không qua LB, dùng **listener hoặc địa chỉ/cổng khác** không yêu cầu PROXY protocol; không trộn hai kiểu trên một endpoint.
4. **Giới hạn egress và truy cập backend:** không để dữ liệu client IP giả mạo trong header trở thành bằng chứng xác thực người dùng hay quyền quản trị.
5. **Quản trị thay đổi:** khi thêm LB mới, thay IP hoặc bật cross-zone balancing, cập nhật cả firewall và danh sách `set_real_ip_from` sau khi xác minh nguồn.
6. **Quan sát:** ghi lại IP peer thực tế và IP được khai báo; cảnh báo nếu có nhiều kết nối không mang phần đầu PROXY đúng định dạng hoặc từ nguồn ngoài dự kiến.

### Một sai lầm tinh vi với allow/deny

Sau khi Real IP module thay `$remote_addr` bằng **client IP**, các quy tắc kiểm soát địa chỉ HTTP thông thường sẽ xét client IP ở giai đoạn phù hợp, không nhất thiết còn là IP của load balancer.

Vì thế **không** nên cố bảo vệ cổng PROXY listener bằng giả định:

~~~nginx
# Không dùng một mình cách này để chặn mọi kết nối không qua LB
# khi đã thay $remote_addr bằng Real IP.
allow 10.0.1.10;
deny all;
~~~

Quy tắc `allow`/`deny` trong ngữ cảnh HTTP có mục đích giới hạn **client được phục vụ nội dung**. Để đảm bảo **chỉ LB kết nối vào socket PROXY**, hãy thực thi ở tầng mạng trước khi Nginx tiếp nhận và tin vào metadata.

### Ví dụ mô hình đáng tin và không đáng tin

~~~mermaid
flowchart TD
    C["Client Internet"] --> LB["Load balancer tin cậy\n10.0.1.10"]
    LB -->|"PROXY header + HTTP/TLS"| NG["Nginx PROXY listener\nchỉ mở cho 10.0.1.10"]
    C -. "Kết nối trực tiếp: firewall chặn" .-> NG
    X["Host không được tin cậy\n10.0.1.99"] -. "Không được phép gửi PROXY" .-> NG
    NG --> APP["Backend HTTP"]
~~~

Tập IP thực phải phản ánh mô hình mạng thực tế. Nếu request có thể đi từ CDN qua nhiều load balancer, cần biết thiết bị nào **trực tiếp mở TCP connection tới Nginx**; đó là peer mà `set_real_ip_from` dùng để xét trust.

## 6. Thứ tự PROXY protocol và TLS

PROXY protocol được gửi **trước luồng ứng dụng** trên kết nối tới Nginx. Với HTTPS, có hai kiến trúc khác nhau.

### 6.1. Load balancer TCP passthrough, Nginx kết thúc TLS

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as LB TCP
    participant N as Nginx :8443
    C->>L: TCP connect + TLS ClientHello
    L->>N: TCP connect
    L->>N: PROXY v1/v2 header
    L->>N: Chuyển tiếp TLS ClientHello
    N->>N: Parse PROXY, rồi bắt tay TLS
    N-->>C: Chứng chỉ/HTTPS qua LB
~~~

Mẫu Nginx:

~~~nginx
server {
    listen 8443 ssl proxy_protocol;
    server_name app.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    ssl_certificate /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Điều kiện:** LB gửi PROXY protocol trước TLS payload, backend Nginx có chứng chỉ hợp lệ cho hostname công khai, và đường 8443 chỉ cho LB tin cậy. Nếu LB không gửi PROXY nhưng Nginx yêu cầu, TLS handshake sẽ thất bại ngay tại đầu kết nối; đây không phải lỗi chứng chỉ do SNI.

### 6.2. Load balancer kết thúc HTTPS, chuyển HTTP tới Nginx

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as LB HTTPS
    participant N as Nginx :8080
    C->>L: HTTPS
    L->>L: Terminate TLS
    L->>N: PROXY header rồi HTTP request
    N->>N: Parse PROXY, xử lý HTTP
    N-->>L: HTTP response
    L-->>C: HTTPS response
~~~

Nếu loại LB **hỗ trợ gửi PROXY header trên kết nối HTTP phía sau**, Nginx cần:

~~~nginx
server {
    listen 8080 proxy_protocol;
    server_name api.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Không dùng `ssl` cho listener này** nếu LB đã giải mã TLS và gửi HTTP plaintext tới Nginx. Nếu LB tái mã hóa HTTPS ở chặng sau thì cần cấu hình TLS riêng, tương ứng với protocol thực LB gửi.

Một vấn đề khác là `$scheme` tại Nginx sẽ là `http` trong ví dụ plaintext. Nếu ứng dụng cần biết client gốc sử dụng HTTPS, phải có chính sách **xác định scheme từ LB tin cậy**, chẳng hạn một header đã được LB ghi đè/chuẩn hóa và mạng kết nối có kiểm soát. Không tự tin header `X-Forwarded-Proto` từ client không đáng tin; trong hệ thống có cả HTTP và HTTPS đầu vào, không được gán cứng `https` nếu không chắc.

**PROXY protocol chủ yếu mang siêu dữ liệu địa chỉ nguồn/đích**; nó không tự khôi phục scheme HTTPS của request sau khi LB đã giải mã TLS. Một số PROXY v2 TLV có thể cung cấp metadata TLS nếu cả hai phía hỗ trợ, nhưng không được mặc định Nginx/ứng dụng sẽ tự chuyển metadata đó thành `X-Forwarded-Proto`.

## 7. Ví dụ gửi PROXY protocol từ một load balancer TCP

Một phần cấu hình HAProxy ở chế độ TCP minh họa luồng **TLS passthrough**:

~~~haproxy
frontend https_in
    bind :443
    mode tcp
    default_backend nginx_tls_backends

backend nginx_tls_backends
    mode tcp
    server nginx1 10.0.1.20:8443 send-proxy-v2
~~~

Ở đây HAProxy chấp nhận kết nối TCP ở cổng 443 và tạo kết nối tới Nginx `10.0.1.20:8443`, gửi PROXY protocol **v2** ở đầu mỗi kết nối. Các dòng chỉ mô tả kỹ thuật cần chú ý; cấu hình production còn cần timeout, health check, logging và các chính sách vận hành khác.

Nginx bên nhận có thể dùng:

~~~nginx
server {
    listen 10.0.1.20:8443 ssl proxy_protocol;
    server_name app.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    ssl_certificate /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

`10.0.1.10` là IP ví dụ của HAProxy phía Nginx, còn `10.0.1.20` là IP ví dụ của Nginx. **Phải thay bằng địa chỉ thực** và bảo đảm HAProxy đi tới Nginx bằng đúng địa chỉ nguồn được tin cậy.

Nếu HAProxy cấu hình `send-proxy` thay vì `send-proxy-v2`, nó gửi PROXY v1. Phía Nginx cần hỗ trợ định dạng mà LB gửi; `listen ... proxy_protocol` không đồng nghĩa bạn có thể dùng một Nginx quá cũ để đọc v2.

### Health check cũng phải phù hợp

Một số load balancer gửi probe TCP/HTTP health check khác với request thật. Nếu probe kết nối trực tiếp vào Nginx PROXY listener nhưng không gửi PROXY preface, Nginx có thể đóng kết nối hoặc ghi lỗi. Cần:

- Cấu hình health check hỗ trợ PROXY protocol khi hạ tầng cho phép; hoặc
- Dùng **một listener health check riêng** không yêu cầu PROXY, được giới hạn mạng thích hợp; hoặc
- Dùng cơ chế kiểm tra ở LB bảo đảm tương thích với luồng PROXY/TLS/HTTP của backend.

**Không** bỏ `proxy_protocol` khỏi listener production chỉ để một probe không tương thích báo xanh. Cần kiểm tra cả trạng thái health check lẫn truy cập HTTP/TLS thực tế.

## 8. Đọc đúng các biến địa chỉ sau Real IP

Bốn giá trị quan trọng nhất khi kiểm tra:

| Biến | Điều thường biểu diễn | Lưu ý |
| --- | --- | --- |
| `$remote_addr` | Địa chỉ client hiện tại theo Nginx. | Có thể là IP LB **trước khi Real IP**, hoặc IP client từ PROXY **sau khi Real IP** nếu peer trusted. |
| `$proxy_protocol_addr` | IP nguồn được khai báo trong phần PROXY protocol. | Chỉ là metadata nhận được; không tự chứng minh tính xác thực. |
| `$realip_remote_addr` | IP nguồn ban đầu trước khi Real IP thay thế. | Hữu ích để ghi lại peer LB; có thể rỗng khi không thay thế. |
| `$proxy_protocol_port` | Cổng nguồn được khai báo trong metadata PROXY. | Không nhất thiết bằng cổng TCP thực phía LB. |

Một số bản Nginx còn có biến metadata địa chỉ đích/port hoặc TLV cho PROXY v2. Hãy dùng biến có mặt trên **phiên bản Nginx đang chạy**, không giả định mọi bản hỗ trợ toàn bộ mở rộng.

### Trước và sau khi áp dụng Real IP

Giả sử kết nối Nginx thực tế tới từ LB `10.0.1.10`, PROXY header ghi client `198.51.100.24`:

| Trạng thái cấu hình | `$remote_addr` | `$proxy_protocol_addr` | `$realip_remote_addr` |
| --- | --- | --- | --- |
| Có `listen proxy_protocol`, **không** áp dụng Real IP | `10.0.1.10` | `198.51.100.24` | Thường không có giá trị thay thế |
| Có Real IP và peer `10.0.1.10` được tin cậy | `198.51.100.24` | `198.51.100.24` | `10.0.1.10` |
| Có Real IP nhưng peer trực tiếp không được tin cậy | IP peer TCP thực | Giá trị trong PROXY preface nếu parse được | Không có thay thế từ peer không tin cậy |

**Điều cần tránh:** lấy trực tiếp `$proxy_protocol_addr` để làm khóa rate limiting hoặc kiểm soát truy cập trên listener mà client không được ngăn truy cập. Chỉ dùng metadata để đưa vào `$remote_addr` sau khi đã thực hiện chính sách tin cậy có kiểm soát.

### Ví dụ log để quan sát

Định nghĩa trong ngữ cảnh `http`:

~~~nginx
log_format proxy_peer_trace
    'peer_before_realip=$realip_remote_addr '
    'declared_client=$proxy_protocol_addr '
    'effective_client=$remote_addr '
    'declared_port=$proxy_protocol_port '
    'host=$host request="$request" '
    'status=$status upstream=$upstream_addr';

server {
    listen 10.0.1.20:8080 proxy_protocol;
    server_name app.example.test;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    access_log /var/log/nginx/proxy-peer-trace.log proxy_peer_trace;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Mẫu trên là **minh họa** cho mạng riêng đã khóa nguồn. Nếu phần tử `$realip_remote_addr` có giá trị, bạn có thể quan sát IP LB ban đầu đồng thời với IP đã được dùng làm `$remote_addr`. Không đưa thông tin định danh nhạy cảm hoặc giá trị header do client cung cấp vào log công khai.

## 9. Chuyển tiếp IP gốc từ Nginx tới ứng dụng HTTP

**Nginx nhận PROXY protocol không có nghĩa Nginx sẽ tự gửi PROXY protocol tiếp cho mọi HTTP backend.** Thông thường, HTTP reverse proxy phía sau chỉ hiểu HTTP headers, nên Nginx phải gửi thông tin client bằng cơ chế phù hợp.

Một cách có kiểm soát khi Nginx nằm **ngay sau LB PROXY tin cậy**:

~~~nginx
location / {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_pass http://127.0.0.1:3000;
}
~~~

Nếu Real IP được áp dụng đúng, `$remote_addr` đã biểu diễn IP client được nhận từ peer trusted. Việc đặt `X-Forwarded-For $remote_addr` **ghi đè** XFF do client gửi và tránh cho backend vô tình tin vào chuỗi giả mạo.

Trong nhiều hướng dẫn proxy thông thường, bạn sẽ gặp:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

Biến `$proxy_add_x_forwarded_for` **nối thêm `$remote_addr` vào header XFF hiện có**. Nếu header đầu vào được client tự tạo và chưa được làm sạch ở ranh giới tin cậy, chuỗi kết quả vẫn chứa các giá trị client giả mạo ở phần đầu. Chỉ dùng cách nối chuỗi khi đã thiết kế rõ chuỗi trusted proxies và logic parse IP ở backend.

### Mạng nhiều lớp proxy

Ví dụ:

~~~text
Client → CDN → L4 load balancer (PROXY) → Nginx → API
~~~

Địa chỉ trong PROXY preface có thể là địa chỉ peer ngay trước LB (ví dụ CDN), **không nhất thiết là IP người dùng cuối cùng**. Nếu mục tiêu là IP người dùng cuối từ CDN, cần xem chính sách CDN, IP trusted, header mà CDN đã chuẩn hóa và toàn bộ chuỗi proxy. **Không thể suy ra IP người dùng cuối chỉ vì đã bật PROXY protocol.**

Khi hạ tầng dùng `real_ip_header X-Forwarded-For` với `real_ip_recursive` thay vì PROXY, cách chọn IP và trust chain khác. Không bật đồng thời hai ý tưởng và mặc định Nginx sẽ tự kết hợp chúng; một ngữ cảnh Real IP chọn nguồn header theo cấu hình đang có, cần thiết kế rõ nguồn sự thật.

### Một lưu ý về WebSocket, gRPC và backend khác HTTP

WebSocket bắt đầu qua HTTP request upgrade trong các cách triển khai HTTP/1.1 phổ biến; thông tin client IP thường được chuyển tiếp bằng header khi kết nối đi qua HTTP reverse proxy. Với gRPC trên HTTP/2, metadata, bảo mật giữa các hop và header phải được cấu hình theo giao thức/ứng dụng tương ứng. **Đừng mặc định `proxy_pass` HTTP là cơ chế tương đương `grpc_pass`.**

Nếu dùng Nginx `stream` làm TCP proxy, khả năng **nhận hoặc gửi tiếp PROXY protocol** thuộc các directive của stream module; cách cấu hình khác với HTTP `proxy_set_header`. Bài này tập trung vào Nginx HTTP listener nhận PROXY protocol và chuyển IP gốc sang HTTP backend.

## 10. Thực hành cô lập trên loopback: nhận PROXY v1 và xem IP đã được thay thế

Bài lab dùng **một Nginx** lắng nghe `127.0.0.1:18080` và không cần load balancer thật. Bạn sẽ giả lập phần mở đầu PROXY v1 bằng một TCP client ở **chính máy lab**, sau đó quan sát biến Real IP.

**Không triển khai cấu hình lab ra IP công khai.** Vì ví dụ tin `127.0.0.1`, bất kỳ chương trình nào có thể kết nối local port đều có thể gửi PROXY preface với IP tùy ý. Đây là môi trường kiểm thử chủ động, **không** phải cấu hình trust production.

### 10.1. Cấu hình lab

Đặt trong tệp Nginx được `include` tại ngữ cảnh `http`; nếu tệp đã ở ngữ cảnh `http`, không lồng thêm `http { ... }`:

~~~nginx
log_format proxy_lab
    'tcp_peer=$realip_remote_addr '
    'proxy_claim=$proxy_protocol_addr '
    'effective=$remote_addr '
    'proxy_port=$proxy_protocol_port '
    'host=$host uri=$request_uri status=$status';

server {
    listen 127.0.0.1:18080 proxy_protocol;
    server_name proxy-lab.example.test;

    # Chỉ minh họa trust trên loopback để kiểm thử.
    set_real_ip_from 127.0.0.1;
    real_ip_header proxy_protocol;

    access_log /var/log/nginx/proxy-lab-access.log proxy_lab;

    location / {
        default_type text/plain;
        return 200 "claim=$proxy_protocol_addr effective=$remote_addr peer=$realip_remote_addr\n";
    }
}
~~~

Các biến trong response mang mục đích **chẩn đoán ở lab**. Không nên mở endpoint tương tự ra Internet nếu nó tiết lộ thông tin cấu trúc mạng hoặc được ứng dụng dùng làm yếu tố phân quyền.

### 10.2. Kiểm tra cấu hình và reload

Trên máy Nginx có systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Chỉ reload sau khi `nginx -t` thành công** và đã xác nhận không có server khác chiếm listener 18080. Nếu dịch vụ Nginx chưa chạy, cần dùng `start` theo quy trình của môi trường; container không dùng systemd thì áp dụng cách quản lý tương ứng.

Trong kết quả `ss`, tìm listener `127.0.0.1:18080`. Nếu đường dẫn `/var/log/nginx/` không tồn tại hoặc không ghi được, điều chỉnh log path theo quyền của môi trường lab.

### 10.3. Thử một request không có PROXY header

~~~bash
curl -v --resolve proxy-lab.example.test:18080:127.0.0.1 \
  http://proxy-lab.example.test:18080/
~~~

**Kỳ vọng:** request **không** được xử lý thành công theo HTTP thông thường. Listener yêu cầu phần mở đầu PROXY protocol trước request line, trong khi lệnh curl này gửi HTTP ngay. Kết nối có thể bị đóng và error log có thông báo về phần đầu PROXY không hợp lệ. Không khẳng định Nginx phải trả một mã HTTP cụ thể, vì thất bại có thể xảy ra **trước khi request HTTP được phân tích**.

### 10.4. Thử request có PROXY header bằng curl

Nếu curl có hỗ trợ tùy chọn `--haproxy-protocol`:

~~~bash
curl -i --haproxy-protocol \
  --resolve proxy-lab.example.test:18080:127.0.0.1 \
  http://proxy-lab.example.test:18080/
~~~

Tùy chọn này yêu cầu curl gửi phần đầu PROXY protocol v1 trước HTTP request. Với kết nối qua loopback, địa chỉ nguồn được khai báo thường là loopback mà curl sử dụng, không phải một IP public ngẫu nhiên.

Khi test hợp lệ, bạn có thể thấy body tương tự:

~~~text
claim=127.0.0.1 effective=127.0.0.1 peer=127.0.0.1
~~~

Kết quả thực phụ thuộc địa chỉ nguồn và phiên bản công cụ. Quan trọng nhất là request **được parse**, trong khi request HTTP thông thường ở bước 10.3 không tương thích listener.

### 10.5. Giả lập một client IP cụ thể bằng PROXY v1 và netcat

Để nhìn rõ Real IP đã thay `$remote_addr`, có thể tự tạo header **chỉ trong lab loopback**:

~~~bash
printf 'PROXY TCP4 198.51.100.23 127.0.0.1 54321 18080\r\nGET / HTTP/1.1\r\nHost: proxy-lab.example.test\r\nConnection: close\r\n\r\n' \
  | nc 127.0.0.1 18080
~~~

Chuỗi `printf` phát ra CRLF thật nhờ `\r\n`; đây là thứ tự byte đúng cho một PROXY v1 header rồi đến HTTP request. `198.51.100.23` là IP dành cho tài liệu; nó là **địa chỉ được khai báo để minh họa**, không phải nguồn TCP thật. `127.0.0.1` vẫn là peer TCP thực tế từ phía hệ điều hành.

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

claim=198.51.100.23 effective=198.51.100.23 peer=127.0.0.1
~~~

Từ response:

- `claim` là IP được **khai báo** trong PROXY protocol.
- `effective` là `$remote_addr` sau khi Real IP tin peer 127.0.0.1 và áp dụng địa chỉ được khai báo.
- `peer` là địa chỉ kết nối ban đầu, được ghi lại trong `$realip_remote_addr`.

**Bài học bảo mật lớn nhất của lab:** bạn vừa có thể khai báo một IP khác địa chỉ TCP thật bằng phần đầu PROXY. Vì vậy trong production chỉ được tin nguồn **load balancer do bạn kiểm soát** và phải chặn direct access.

### 10.6. Đọc log và đối chiếu

~~~bash
sudo tail -n 50 /var/log/nginx/proxy-lab-access.log
~~~

Ví dụ một dòng:

~~~text
tcp_peer=127.0.0.1 proxy_claim=198.51.100.23 effective=198.51.100.23 proxy_port=54321 host=proxy-lab.example.test uri=/ status=200
~~~

Nếu `claim` có giá trị nhưng `effective` vẫn là 127.0.0.1, hãy kiểm tra `set_real_ip_from`, `real_ip_header proxy_protocol`, Real IP module và peer thực tế. Nếu lệnh không kết nối được, xác minh listener, địa chỉ loopback, cổng, cấu hình và công cụ `nc` có sẵn.

### 10.7. Kiểm tra chính sách rate limiting sau Real IP

Sau khi hiểu lab, trong cấu hình phù hợp có thể định nghĩa:

~~~nginx
# Trong http.
limit_req_zone $binary_remote_addr zone=client_per_ip:10m rate=5r/s;
~~~

Áp dụng tại location phục vụ API:

~~~nginx
location /api/ {
    limit_req zone=client_per_ip burst=10 nodelay;
    proxy_pass http://127.0.0.1:3000;
}
~~~

Khi Real IP đã áp dụng đúng và chỉ tin LB, `$binary_remote_addr` tương ứng với **địa chỉ client hiệu lực**. Nếu chưa áp dụng Real IP, nhiều client có thể bị gom vào một khóa là IP của LB, gây hạn chế sai người. Nếu cho kẻ tấn công giả PROXY header trực tiếp, họ có thể đổi khóa giới hạn tùy ý. Vì vậy rate limiting không thay thế bảo vệ socket PROXY.

## 11. Chẩn đoán lỗi khi nhận PROXY protocol

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra / xử lý |
| --- | --- | --- |
| Trình duyệt/curl HTTP trực tiếp bị đóng kết nối | Listener yêu cầu PROXY preface, client thường không gửi. | Chỉ truy cập qua LB hỗ trợ PROXY hoặc listener trực tiếp riêng. |
| Error log có `broken header while reading PROXY protocol` | Byte đầu tiên không phải PROXY v1/v2 hợp lệ; LB hoặc health check không gửi. | Kiểm tra LB mode, phần đầu kết nối, probe và cổng. |
| HTTPS handshake thất bại ngay | LB không gửi PROXY nhưng Nginx yêu cầu, hoặc hai bên khác định dạng/chuỗi protocol. | Xác nhận thứ tự **PROXY → TLS** và `listen ... ssl proxy_protocol`. |
| Nginx vẫn thấy IP của LB | Thiếu `real_ip_header proxy_protocol`, thiếu trust hoặc Real IP module. | Ghi cả `$remote_addr`, `$proxy_protocol_addr` và `$realip_remote_addr`. |
| Client IP thay đổi thành giá trị giả | Listener PROXY mở công khai hoặc nguồn trust quá rộng. | Khóa cổng ở tầng mạng; thu hẹp `set_real_ip_from`, rà soát mọi nơi dùng `$proxy_protocol_addr`. |
| Mọi người dùng bị rate limit chung | Khóa theo IP peer LB thay vì IP đã phục hồi. | Kiểm tra `$binary_remote_addr` sau Real IP và vị trí `limit_req`. |
| Header `X-Forwarded-For` chứa IP lạ | Proxy nối header client chưa được làm sạch. | Thiết kế lại trust chain, cân nhắc ghi đè bằng IP đã xác minh. |
| Chứng chỉ HTTPS đúng nhưng backend sinh link HTTP | LB kết thúc TLS, Nginx thấy `$scheme=http`. | Chính sách chuyển scheme từ LB trusted, kiểm tra Host/Proto. |
| Health check báo unhealthy nhưng request thật có thể chạy | Probe không gửi PROXY header hoặc không dùng TLS đúng. | Sử dụng probe tương thích hoặc listener health riêng. |
| HTTP 502 sau khi thêm PROXY | Nginx xử lý được request nhưng upstream/backend không reachable; hoặc Host sai. | Phân biệt client–Nginx với Nginx–backend qua access/error log. |
| PROXY v1 hoạt động nhưng v2 lỗi | Nginx phiên bản/build hoặc LB không tương thích v2. | Kiểm tra version và cấu hình send-proxy-v2 thực tế. |
| Client nối thẳng thấy response của site khác | Default server/Host/SNI khác dự kiến hoặc endpoint direct chưa được khóa. | Kiểm tra firewall, listener, virtual host và TLS SNI. |
| Sau reload vẫn thấy dữ liệu cũ | Sửa sai instance, file chưa include hoặc LB đi đến máy khác. | `nginx -T`, service log, cấu hình LB và định tuyến thực. |

### Phân biệt lỗi PROXY protocol với lỗi upstream

Một request có thể đi qua các giai đoạn:

~~~mermaid
flowchart TD
    A["TCP connect tới Nginx"] --> B{"Đầu kết nối có PROXY hợp lệ?"}
    B -->|"Không"| C["Đóng kết nối / log lỗi preface"]
    B -->|"Có"| D{"HTTP/TLS phù hợp listener?"}
    D -->|"Không"| E["Lỗi handshake hoặc parse HTTP"]
    D -->|"Có"| F["Chọn server và location"]
    F --> G{"Backend hoạt động?"}
    G -->|"Không"| H["502/504, xem upstream log"]
    G -->|"Có"| I["Response HTTP bình thường"]
~~~

Nếu error log ghi lỗi đọc PROXY preface, không nên lập tức sửa `proxy_pass` hoặc backend. Ngược lại, nếu đã có access log HTTP cho request và `$upstream_addr` chỉ rõ backend, lỗi có thể xảy ra **sau khi** Nginx đã nhận PROXY thành công.

## 12. Quy trình kiểm tra trước khi bật trên production

### 12.1. Xác nhận toàn bộ hợp đồng LB → Nginx

Ghi lại những yếu tố này trước khi đổi cấu hình:

| Yếu tố | Cần thống nhất |
| --- | --- |
| Giao thức LB gửi | PROXY v1 hay v2? |
| Bộ cân bằng tải thực hiện gì với TLS | Passthrough, terminate, re-encrypt? |
| Thứ tự byte backend nhận | PROXY rồi TLS ClientHello, hay PROXY rồi HTTP? |
| Listener backend | IP/cổng riêng, `listen ... proxy_protocol`, có `ssl` hay không? |
| IP peer đáng tin | IP LB hoặc danh sách IP subnet tối thiểu, có thể thay đổi thế nào? |
| Firewall/security group | Chỉ cho phép LB truy cập cổng PROXY chưa? |
| Nguồn IP client gốc | IP client trực tiếp, IP CDN, hay một proxy trung gian khác? |
| DNS và health check | LB probe đã tương thích với PROXY chưa? |
| Phần mềm hỗ trợ | Nginx build có module Real IP và PROXY v1/v2 cần thiết không? |
| Ứng dụng downstream | Cần XFF/X-Real-IP, Host, scheme và chính sách trust nào? |

### 12.2. Triển khai an toàn theo chặng

1. Kiểm tra version/build Nginx và chuẩn bị listener riêng chưa phục vụ traffic công khai.
2. Khóa ingress cổng PROXY chỉ cho các IP load balancer được xác minh.
3. Bật PROXY protocol ở **cả hai phía**, đúng định dạng và đúng thứ tự.
4. Cấu hình `set_real_ip_from` và `real_ip_header proxy_protocol` theo peer thật.
5. Kiểm tra cú pháp bằng `sudo nginx -t`; chỉ reload/start theo quy trình phù hợp nếu kiểm tra đạt.
6. Thử một request qua LB, rồi đối chiếu `$realip_remote_addr`, `$proxy_protocol_addr` và `$remote_addr`.
7. Kiểm tra response ứng dụng, log, rate limit và ACL theo IP; đặc biệt thử một request từ **hai client IP khác nhau**.
8. Xác nhận health check, TCP/HTTP/TLS, WebSocket/gRPC streaming và lỗi backend đều vận hành như hợp đồng.
9. Giám sát tỷ lệ đóng kết nối trước HTTP, `502/504`, log parse PROXY, sự thay đổi peer IP và các giá trị bất thường.
10. Chỉ chuyển traffic production khi cả đường thành công và đường lỗi đã được xác minh; có phương án quay lại cấu hình LB và Nginx **đồng bộ**, tránh một phía tiếp tục yêu cầu PROXY còn phía kia đã ngừng gửi.

**Không bật `proxy_protocol` chỉ trên Nginx rồi kỳ vọng LB tự hiểu.** Đây là thay đổi giao thức đầu kết nối; hai đầu phải triển khai đồng bộ.

## 13. Bài tập và câu hỏi tự kiểm tra

**Câu 1.** Load balancer chuyển kết nối TCP mới tới Nginx. Vì sao `$remote_addr` mặc định có thể là IP của LB?

**Câu 2.** PROXY protocol có phải là HTTP header tương tự `X-Forwarded-For` không? Nó xuất hiện lúc nào?

**Câu 3.** Một listener `listen 8443 ssl proxy_protocol;` mong đợi byte nào trước: PROXY header hay TLS ClientHello?

**Câu 4.** `listen ... proxy_protocol` và `real_ip_header proxy_protocol` khác nhau thế nào?

**Câu 5.** `set_real_ip_from 10.0.1.10;` giúp gì, và vì sao nó không thay thế firewall giới hạn kết nối tới listener?

**Câu 6.** Khi có Real IP tin LB, vì sao `$proxy_protocol_addr` có thể bằng `$remote_addr` nhưng khác `$realip_remote_addr`?

**Câu 7.** Trên một HTTP listener yêu cầu PROXY protocol, curl gửi HTTP request bình thường không có preface thường sẽ thế nào?

**Câu 8.** Vì sao gửi `X-Forwarded-For: 198.51.100.24` do client tự khai báo không chứng minh người dùng có IP đó?

**Câu 9.** Nếu LB kết thúc HTTPS rồi gửi HTTP tới Nginx, `$scheme` phía Nginx là gì và nên làm gì để backend biết scheme public đúng?

**Câu 10.** Một CDN đứng trước LB. Địa chỉ nguồn trong PROXY preface nhất thiết là IP cuối của người dùng không?

**Câu 11.** Vì sao `limit_req_zone $binary_remote_addr` có thể giới hạn nhầm toàn bộ người dùng khi chưa cấu hình Real IP?

**Câu 12.** Khi Nginx báo lỗi đọc PROXY header, ba yếu tố nào nên kiểm tra trước khi điều tra backend application?

**Câu 13.** Trong lab, phần đầu PROXY khai `198.51.100.23` trong khi peer TCP thực là `127.0.0.1`. Điều này minh họa rủi ro bảo mật nào?

**Câu 14.** Health check của LB gửi TCP/TLS trực tiếp không có PROXY header vào listener đang yêu cầu PROXY. Tại sao có thể báo unhealthy?

### Đáp án tham khảo

1. Vì kết nối đến Nginx được mở bởi LB, nên peer TCP mà hệ điều hành nhìn thấy là LB.
2. Không. Nó là phần mở đầu ngoài cú pháp HTTP, xuất hiện trước dữ liệu HTTP hoặc TLS trên kết nối tới backend.
3. PROXY header trước, sau đó mới TLS ClientHello.
4. `listen` làm Nginx phân tích phần đầu PROXY; `real_ip_header` kết hợp với trust list cho Real IP module dùng IP khai báo làm IP client hiệu lực.
5. Nó chỉ định peer đáng tin cho cơ chế thay Real IP, nhưng không ngăn host không tin cậy kết nối và gửi dữ liệu giả lên socket.
6. `$proxy_protocol_addr` và `$remote_addr` là IP client khai báo/đã phục hồi, còn `$realip_remote_addr` lưu peer ban đầu là LB.
7. Có thể bị đóng kết nối hoặc ghi lỗi parse trước khi có HTTP response hợp lệ.
8. Vì đó là header do client có thể tự tạo; chỉ đáng tin khi được trusted proxy chuẩn hóa và chuỗi trust được kiểm soát.
9. Thường là `http` nếu Nginx nhận plaintext; cần chuyển thông tin scheme đáng tin từ LB hoặc thiết kế listener/chính sách rõ ràng.
10. Không. Nó có thể là IP CDN hoặc proxy ngay trước LB; muốn IP người dùng cuối cần chính sách tin cậy nhiều hop.
11. Vì mọi request có thể dùng cùng `$remote_addr` là IP LB trước khi Real IP được áp dụng.
12. LB có gửi PROXY không, v1/v2 có tương thích không, thứ tự PROXY–TLS/HTTP và cổng listener có đúng không.
13. Một client có thể tự **giả mạo metadata IP** nếu kết nối trực tiếp được phép; phải giới hạn nguồn LB và trust Real IP.
14. Vì Nginx chờ PROXY preface đầu kết nối, nên probe thường không tuân thủ protocol và có thể thất bại.

**Kết luận:** `listen ... proxy_protocol` giúp Nginx **nhận được metadata kết nối**, còn `set_real_ip_from` và `real_ip_header proxy_protocol` giúp Nginx **sử dụng metadata đó trong phạm vi peer tin cậy**. PROXY protocol tự nó không tạo ra một kênh xác thực; bảo vệ cổng bằng firewall và thiết kế trust chain mới là điều kiện quyết định. Khi triển khai, hãy kiểm tra đồng thời thứ tự PROXY/TLS/HTTP, IP peer thật, IP được khai báo, IP hiệu lực và hành vi của các ứng dụng phía sau.
