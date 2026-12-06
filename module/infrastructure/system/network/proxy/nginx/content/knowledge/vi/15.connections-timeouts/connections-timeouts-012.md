# HTTP/3 và QUIC: điều kiện hỗ trợ, UDP, TLS và cơ chế dự phòng

Một website đã bật HTTPS và HTTP/2 nhưng vẫn muốn phục vụ trình duyệt bằng HTTP/3. Chỉ thêm `http3 on;` vào Nginx là chưa đủ: HTTP/3 sử dụng QUIC trên UDP, cần module được build hỗ trợ, TLS 1.3, listener UDP, firewall/load balancer cho phép UDP và cơ chế quảng bá giao thức tới client. Nếu mạng chặn UDP/443, trình duyệt vẫn cần một đường TCP HTTPS hoạt động để quay về HTTP/2 hoặc HTTP/1.1.

HTTP/3 thường được nhắc đến như “HTTP/2 chạy trên UDP”, nhưng cách mô tả đó không chính xác. HTTP/3 dùng **QUIC**, một transport bảo mật chạy trên UDP, có tích hợp TLS 1.3 và quản lý stream ở transport layer. Nó thay thế TCP+TLS của HTTP/2 bằng QUIC+TLS, đồng thời giữ mô hình request/response và semantics HTTP ở lớp ứng dụng.

Bài thuộc chương **Kết nối và timeout** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm bài này là **điều kiện triển khai HTTP/3/QUIC, yêu cầu UDP, TLS 1.3, cách client dự phòng về HTTP/2/HTTP/1.1 và cách kiểm tra từng lớp**.

Sau khi học, bạn có thể:

- Phân biệt HTTP/3, QUIC, UDP, TLS 1.3, ALPN và HTTP/2.
- Kiểm tra Nginx có module HTTP/3 và TLS library phù hợp hay không.
- Cấu hình Nginx phục vụ HTTP/3 qua UDP/443 đồng thời giữ HTTPS qua TCP/443.
- Giải thích vai trò của `Alt-Svc`, QUIC connection ID, `reuseport` và `quic_retry`.
- Xác định vì sao UDP bị chặn ở firewall, NAT, CDN hoặc load balancer khiến client không vào được HTTP/3.
- Hiểu cơ chế fallback về HTTP/2 hoặc HTTP/1.1 khi QUIC không khả dụng.
- Đánh giá rủi ro 0-RTT replay, UDP flood và chính sách TLS/certificate.
- Kiểm tra bằng `curl`, `nginx -V`, `ss`, log và packet capture.
- Phân biệt HTTP/3 phía client với giao thức Nginx dùng khi proxy tới upstream/backend.

## 1. HTTP/3 và QUIC nằm ở đâu trong ngăn xếp mạng?

Với HTTP/1.1 và HTTP/2 thông thường, đường truyền dùng TCP; HTTPS bổ sung TLS phía trên TCP. Với HTTP/3, HTTP được ánh xạ lên QUIC, và QUIC chạy trên UDP:

```text
HTTP/1.1  ─┐
           ├── TLS (khi HTTPS) ── TCP ── IP
HTTP/2    ─┘

HTTP/3 ── QUIC (tích hợp TLS 1.3) ── UDP ── IP
```

```mermaid
flowchart TB
    subgraph TCP["Đường HTTPS truyền thống"]
      H1["HTTP/1.1 hoặc HTTP/2"] --> T["TLS"]
      T --> TCP["TCP"]
      TCP --> IP1["IP"]
    end
    subgraph QUIC["Đường HTTP/3"]
      H3["HTTP/3"] --> Q["QUIC + TLS 1.3"]
      Q --> UDP["UDP"]
      UDP --> IP2["IP"]
    end
```

Điểm quan trọng:

- **HTTP/3** định nghĩa cách HTTP request/response và header hoạt động trên QUIC.
- **QUIC** quản lý kết nối, stream, flow control, congestion control, retransmission và bảo mật transport.
- **UDP** là transport datagram mà QUIC sử dụng; UDP tự nó không cung cấp reliability hay encryption.
- **TLS 1.3** được tích hợp vào QUIC handshake để xác thực và thiết lập khóa mã hóa.
- **ALPN** thương lượng application protocol, chẳng hạn `h3` cho HTTP/3 và `h2` cho HTTP/2 qua TLS/TCP.

HTTP/3 không đơn giản là gửi các HTTP/2 frame qua UDP. Nó có framing, stream và cơ chế header compression riêng (QPACK), được thiết kế tương thích với semantics HTTP nhưng dùng transport QUIC.

### 1.1. Vì sao QUIC dùng UDP?

UDP cung cấp datagram đơn giản, không ép ứng dụng dùng cơ chế kết nối và retransmission của TCP. QUIC tự triển khai các chức năng cần thiết ở user space:

- Thiết lập kết nối và xác thực bằng TLS 1.3.
- Đánh số packet, phát hiện mất gói và gửi lại dữ liệu cần thiết.
- Điều khiển luồng ở mức connection và stream.
- Điều khiển tắc nghẽn để không gửi quá khả năng mạng.
- Quản lý nhiều stream độc lập trong một connection.
- Hỗ trợ thay đổi đường truyền trong một số điều kiện bằng connection ID và path validation.

Việc dùng UDP giúp QUIC triển khai transport mới mà không phải thay đổi TCP stack của hệ điều hành. Tuy nhiên, điều đó cũng khiến **UDP/443 phải được phép qua toàn bộ đường mạng**; một firewall chỉ mở TCP/443 sẽ không đủ cho HTTP/3.

### 1.2. HTTP/3 không bảo đảm mọi website nhanh hơn

HTTP/3 có thể giảm độ trễ thiết lập kết nối trong một số trường hợp, giảm ảnh hưởng của packet loss giữa các stream và hỗ trợ connection migration. Nhưng tốc độ thực tế còn phụ thuộc:

- RTT, packet loss, congestion và băng thông.
- Client/browser có hỗ trợ HTTP/3 hay không.
- QUIC implementation và TLS library.
- CPU của client, Nginx và backend.
- UDP có bị firewall, NAT, ISP hoặc load balancer xử lý kém không.
- Nội dung có bị giới hạn bởi backend/database hay không.
- Cấu hình HTTP/2 hiện tại đã được tối ưu tới mức nào.

Không nên bật HTTP/3 chỉ vì tên giao thức mới hơn. Hãy đo latency, throughput, lỗi kết nối và tài nguyên trên workload đại diện.

## 2. HTTP/2 và HTTP/3 khác nhau như thế nào?

| Đặc điểm | HTTP/1.1 over TLS | HTTP/2 over TLS | HTTP/3 over QUIC |
| --- | --- | --- | --- |
| Transport | TCP | TCP | UDP |
| Mã hóa phổ biến | TLS | TLS | TLS 1.3 tích hợp trong QUIC |
| ALPN | `http/1.1` | `h2` | `h3` |
| Multiplexing | Không có multiplexing stream chuẩn trong một connection như H2/H3 | Nhiều stream trên một TCP connection | Nhiều stream trên một QUIC connection |
| Head-of-line blocking ở transport | Một luồng TCP | Packet loss trên TCP có thể chặn dữ liệu của nhiều stream | Mất packet ảnh hưởng stream cần dữ liệu trong packet đó; stream khác có thể tiếp tục |
| Kết nối | TCP connection | TCP connection | QUIC connection trên UDP |
| Connection migration | Không có cơ chế HTTP chuẩn tương đương | TCP connection gắn với transport path | QUIC có connection ID và path validation |
| TLS | TLS 1.2/1.3 tùy cấu hình | TLS 1.2/1.3 tùy cấu hình | TLS 1.3 |
| Cổng thường dùng | TCP/443 | TCP/443 | UDP/443 |

### 2.1. Multiplexing và head-of-line blocking

HTTP/2 multiplex nhiều stream trên một TCP connection. Nếu một TCP packet bị mất, TCP phải đảm bảo thứ tự byte trước khi giao tiếp dữ liệu cho tầng trên; các stream khác có thể phải chờ dù dữ liệu của chúng đã tới.

QUIC quản lý reliability và ordering theo stream. Khi một packet mất, các stream không cần dữ liệu nằm trong packet bị mất vẫn có thể tiếp tục tiến triển. Điều này giảm dạng head-of-line blocking do TCP transport gây ra giữa các stream.

Tuy nhiên:

- Congestion control vẫn áp dụng cho connection.
- Mất packet vẫn tốn băng thông và có thể làm chậm stream bị ảnh hưởng.
- Một stream có thể chờ dữ liệu bị mất của chính nó.
- Flow control, CPU và backend vẫn có thể là bottleneck.

Không diễn giải “HTTP/3 không có head-of-line blocking” thành “HTTP/3 không bị chậm khi mạng mất gói”.

### 2.2. HTTP/3 vẫn dùng semantics HTTP quen thuộc

Các khái niệm như method, status code, URI, header, cache control, authentication và cookie vẫn thuộc HTTP. Thay đổi lớn nằm ở cách truyền chúng qua stream/frame của HTTP/3 và transport QUIC.

Ví dụ request vẫn có thể là:

```http
GET /products/42 HTTP/3
Host: app.example.test
Accept: application/json
```

Đây là biểu diễn minh họa semantics HTTP; HTTP/3 thực tế dùng pseudo-header và QPACK, không gửi dòng request text như HTTP/1.1.

## 3. Điều kiện hỗ trợ HTTP/3 trong Nginx

Trước khi sửa cấu hình, cần kiểm tra **binary Nginx thực sự đang chạy** có HTTP/3 hay không.

### 3.1. Module HTTP/3 không mặc định có trong mọi build

HTTP/3 của Nginx được giới thiệu từ nhánh **1.25.0**. Khi build từ source, cần bật module bằng tùy chọn:

```bash
./configure --with-http_v3_module
```

Module không được bật mặc định trong mọi bản build. Gói cài đặt của Linux distribution, container image hoặc nhà cung cấp có thể:

- Đã build HTTP/3.
- Không build HTTP/3.
- Build module theo cách khác.
- Liên kết TLS library không có QUIC support cần thiết.

Kiểm tra:

```bash
nginx -v
nginx -V
```

Trong output `nginx -V`, xem configure arguments có `--with-http_v3_module` không. Nhưng chỉ thấy flag là chưa đủ để chứng minh toàn bộ runtime path, UDP listener và TLS handshake đang hoạt động. Cần chạy `nginx -t`, kiểm tra listener và thực hiện client test.

### 3.2. TLS library phải hỗ trợ QUIC

QUIC dùng TLS 1.3 theo giao diện tích hợp với QUIC; không phải mọi thư viện TLS hoặc bản OpenSSL cũ đều cung cấp API phù hợp để build Nginx HTTP/3.

Khi build từ source, phải dùng TLS library và phiên bản được tài liệu Nginx của bản đang triển khai hỗ trợ cho QUIC, đồng thời kiểm tra build options thực tế. Các lựa chọn và yêu cầu phiên bản có thể thay đổi theo Nginx release và thư viện TLS; không suy luận từ việc máy có lệnh `openssl version` là HTTP/3 chắc chắn dùng được.

**Cần kiểm tra đồng thời:**

1. Nginx version và configure arguments.
2. HTTP/3 module có trong binary đang chạy.
3. TLS library/linkage có QUIC support tương thích.
4. Hệ điều hành/kernel có UDP networking phù hợp.
5. Listener UDP/443 được mở.
6. Client có HTTP/3 support để kiểm thử.

### 3.3. Phân biệt compile-time và runtime

| Kiểm tra | Công cụ | Cho biết gì? | Không chứng minh điều gì? |
| --- | --- | --- | --- |
| Phiên bản | `nginx -v` | Version của binary | Không chứng minh module đã bật |
| Build options | `nginx -V` | Các configure arguments | Không chứng minh UDP/firewall hoạt động |
| Cú pháp | `nginx -t` | Nginx chấp nhận cấu hình hiện tại | Không chứng minh client bắt tay QUIC thành công |
| Listener UDP | `ss -lunp` | UDP socket đang listen | Không chứng minh packet đi từ Internet tới được |
| Client HTTP/3 | `curl --http3-only` hoặc browser devtools | Kết nối HTTP/3 thực tế từ client hỗ trợ | Không chứng minh mọi mạng/client đều dùng H3 |
| Packet capture | `tcpdump` | Có UDP packet đến/đi | Không đọc được nội dung HTTP nếu traffic đã mã hóa |

Nếu binary không hỗ trợ directive `http3` hoặc tham số `quic` trong `listen`, dừng ở bước kiểm tra build; đừng cố sửa bằng cách thêm header `Alt-Svc`.

## 4. TLS 1.3, ALPN và certificate

### 4.1. QUIC yêu cầu TLS 1.3

HTTP/3 chạy trên QUIC, và QUIC sử dụng TLS 1.3 để thiết lập khóa và xác thực peer. HTTP/3 không chạy trên TLS 1.2.

Nếu cùng một Nginx phục vụ HTTP/2/HTTP/1.1 qua TCP và HTTP/3 qua UDP, có thể cho phép TLS 1.2 và TLS 1.3 trên listener HTTPS TCP để tương thích client cũ, nhưng **đường QUIC chỉ dùng TLS 1.3**.

Ví dụ:

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
```

Dòng này cho phép TCP HTTPS có TLS 1.2/1.3 theo hỗ trợ của build; nó không có nghĩa QUIC sẽ hạ cấp xuống TLS 1.2.

### 4.2. ALPN thương lượng protocol

ALPN (Application-Layer Protocol Negotiation) cho phép client và server thống nhất protocol ứng dụng trong quá trình TLS negotiation:

- `h3`: HTTP/3 trên QUIC.
- `h2`: HTTP/2 trên TLS/TCP.
- `http/1.1`: HTTP/1.1 trên TLS/TCP.

Với QUIC, TLS 1.3 handshake tích hợp trong transport; ALPN chọn HTTP/3. Với TCP TLS, ALPN có thể chọn HTTP/2 hoặc HTTP/1.1.

Không cần tự thêm một header HTTP để giả lập ALPN. Nếu build Nginx và TLS library đúng, Nginx thực hiện negotiation theo protocol được cấu hình và client hỗ trợ.

### 4.3. Certificate vẫn phải hợp lệ

HTTP/3 không bỏ qua certificate. Client vẫn cần xác minh certificate theo hostname, thời hạn, chain và trust store. Cần:

- Certificate bao phủ hostname public, ví dụ `app.example.test`.
- Private key được bảo vệ.
- Chain đầy đủ theo CA.
- Đồng bộ certificate giữa các edge instances nếu có nhiều node.
- Theo dõi gia hạn và reload an toàn.
- Cấu hình TLS phù hợp với yêu cầu bảo mật.

QUIC mã hóa phần lớn packet sau handshake. Packet capture UDP/443 không hiển thị HTTP headers ở dạng plaintext như HTTP không mã hóa; dùng Nginx access log và công cụ client để quan sát HTTP layer.

## 5. Cấu hình Nginx phục vụ HTTP/3 cùng HTTP/2 và HTTP/1.1

Một edge server thường nên phục vụ cả QUIC/UDP và HTTPS/TCP trên cùng cổng public 443. Khi đó client có nhiều đường kết nối và có thể fallback.

Ví dụ cho Nginx có HTTP/3 module:

```nginx
server {
    # HTTP/3 qua QUIC/UDP.
    listen 443 quic reuseport;

    # HTTPS qua TCP để phục vụ HTTP/2 và HTTP/1.1.
    listen 443 ssl;

    # HTTP/2 trên TCP (cú pháp hiện hành).
    http2 on;

    # Bật HTTP/3.
    http3 on;

    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    # TCP HTTPS có thể dùng TLS 1.2/1.3.
    # QUIC bắt buộc TLS 1.3.
    ssl_protocols TLSv1.2 TLSv1.3;

    # Quảng bá HTTP/3 cho client qua HTTPS response.
    add_header Alt-Svc 'h3=":443"; ma=86400' always;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

Thay hostname, certificate path, backend và network policy bằng giá trị thực của môi trường. Đừng đặt certificate private key trong thư mục public hoặc đưa private key vào image/repository.

### 5.1. Vai trò của từng dòng listener

| Cấu hình | Vai trò |
| --- | --- |
| `listen 443 quic reuseport;` | Mở listener QUIC trên UDP/443; `reuseport` tạo socket theo worker để phân phối packet theo cơ chế hệ điều hành |
| `listen 443 ssl;` | Mở HTTPS trên TCP/443 |
| `http2 on;` | Bật HTTP/2 trên listener TLS/TCP |
| `http3 on;` | Bật HTTP/3 trên QUIC listener |
| `ssl_certificate` / `ssl_certificate_key` | Certificate và private key cho hostname |
| `ssl_protocols` | Phiên bản TLS cho listener TLS; QUIC vẫn chỉ TLS 1.3 |
| `Alt-Svc` | Thông báo client có thể thử HTTP/3 trên alternative service |
| `proxy_pass` | Chuyển request tới backend; không tự biến upstream thành HTTP/3 |

### 5.2. Vì sao dùng cùng port 443 cho TCP và UDP?

TCP và UDP có không gian socket riêng. Có thể cùng sử dụng số port 443:

```text
TCP/443  -> HTTPS, HTTP/2, HTTP/1.1
UDP/443  -> QUIC, HTTP/3
```

Điều này thuận tiện cho client và firewall, nhưng **mở TCP/443 không tự mở UDP/443**. Network ACL, cloud firewall, host firewall, Kubernetes Service, load balancer và NAT đều cần được kiểm tra riêng cho UDP.

### 5.3. Cú pháp HTTP/2 phụ thuộc phiên bản Nginx

Trong Nginx mới, cách khai báo HTTP/2 thường là:

```nginx
listen 443 ssl;
http2 on;
```

Directive `http2 on;` được giới thiệu từ 1.25.1. Trên các phiên bản cũ hơn, cấu hình phổ biến là:

```nginx
listen 443 ssl http2;
```

Chọn cú pháp theo binary thực tế; không ghép cả hai cách chỉ để “chắc chắn”. Nếu dùng Nginx cũ chưa hỗ trợ HTTP/3, việc thêm `listen 443 quic`/`http3 on` sẽ không làm binary có thêm tính năng.

### 5.4. Nhiều worker và reuseport

QUIC dùng UDP và một connection có thể tạo nhiều packet trong suốt vòng đời. Khi có nhiều worker, `reuseport` thường được dùng trong listener QUIC để mỗi worker có socket UDP riêng và hệ điều hành phân phối datagram.

Điều cần lưu ý:

- Tất cả worker phải dùng cấu hình và trạng thái TLS/QUIC tương thích.
- Nhiều worker/instance vẫn cần đủ file descriptors và tài nguyên.
- Khi có load balancer trước Nginx, cần kiểm tra nó phân phối UDP flow phù hợp; không suy ra hành vi TCP listener cũng áp dụng cho UDP.
- QUIC connection ID hỗ trợ xử lý thay đổi đường truyền, nhưng không có nghĩa mọi middlebox UDP đều tự biết định tuyến đúng.
- Kiểm thử nhiều worker và reload trong môi trường staging trước khi triển khai.

## 6. Alt-Svc: cách client biết server có HTTP/3

Nhiều client bắt đầu bằng HTTPS qua TCP, nhận header `Alt-Svc`, sau đó thử kết nối HTTP/3.

Ví dụ response:

```http
HTTP/2 200
Alt-Svc: h3=":443"; ma=86400
Content-Type: text/html
```

Ý nghĩa:

- `h3`: alternative service dùng HTTP/3.
- `:443`: cùng hostname hiện tại trên port 443.
- `ma=86400`: thời gian client có thể cache thông tin alternative service, tính bằng giây trong ví dụ.

`Alt-Svc` **không phải redirect**. URL của trang vẫn là `https://app.example.test/`; browser có thể dùng transport HTTP/3 để truy cập cùng origin. Nó cũng không phải bằng chứng client đã kết nối thành công bằng QUIC.

### 6.1. Chỉ quảng bá sau khi UDP/443 sẵn sàng

Nếu Nginx phát `Alt-Svc` nhưng UDP/443 bị firewall chặn, client có thể thử HTTP/3 rồi fallback. Điều này gây kết nối chậm hoặc cảnh báo trong môi trường không ổn định.

Trước khi quảng bá:

1. Binary có HTTP/3.
2. UDP/443 được listen.
3. Firewall và load balancer cho phép UDP.
4. TLS/certificate hợp lệ.
5. Client test có thể bắt tay HTTP/3.
6. Các response/virtual host cần quảng bá có header đúng.

Nếu đang tắt HTTP/3 hoặc bảo trì UDP path, có thể trả:

```nginx
add_header Alt-Svc 'clear' always;
```

Header `Alt-Svc: clear` yêu cầu client xóa alternative service cache cho origin tương ứng theo cơ chế giao thức. Hành vi cụ thể của client/cache cần kiểm tra; nó không thay thế việc khắc phục hoặc đóng UDP listener.

### 6.2. Header Alt-Svc có thể bị mất do kế thừa add_header

Nginx có quy tắc kế thừa `add_header` theo context. Nếu `server` đặt Alt-Svc nhưng một `location` tự khai báo `add_header` khác, header ở context cha có thể không được kế thừa như dự đoán trên một số phiên bản/cấu hình.

Kiểm tra response của nhiều route:

- Trang chủ.
- API.
- Trang lỗi.
- Location tĩnh.
- Location proxy.

Dùng `curl -D -` hoặc browser devtools để xác nhận header thực sự xuất hiện. Không chỉ nhìn cấu hình source rồi kết luận mọi response đều quảng bá H3.

### 6.3. Alt-Svc khác DNS HTTPS/SVCB record

DNS có thể cung cấp HTTPS/SVCB records chứa thông tin service và ALPN, nhưng `Alt-Svc` là một cơ chế HTTP response header riêng. Một website có thể dùng Alt-Svc mà không cần tự tạo DNS HTTPS record, tùy client và kiến trúc.

Không nhầm `Alt-Svc` với `Location`:

| Header | Ý nghĩa |
| --- | --- |
| `Alt-Svc: h3=":443"` | Client có thể thử protocol/endpoint thay thế cho cùng origin |
| `Location: https://...` | HTTP redirect sang URL khác |
| `Strict-Transport-Security` | Browser ghi nhớ chính sách HTTPS cho domain |
| DNS HTTPS/SVCB | DNS công bố thông tin service/protocol/endpoint |

## 7. UDP/443: firewall, load balancer và NAT

HTTP/3 chỉ hoạt động khi QUIC packet đi được hai chiều. Một cấu hình Nginx hoàn hảo vẫn không giúp client nếu UDP bị chặn ở bất kỳ hop nào.

### 7.1. Mở cả TCP và UDP

Tối thiểu, edge public thường cần:

```text
Inbound TCP/443  -> HTTPS, HTTP/2, HTTP/1.1
Inbound UDP/443  -> QUIC, HTTP/3
```

Ví dụ kiểm tra listener trên Linux:

```bash
sudo ss -ltnp | grep ':443'
sudo ss -lunp | grep ':443'
```

- `ss -ltnp` kiểm tra TCP listening socket.
- `ss -lunp` kiểm tra UDP listening socket.

Có TCP/443 nhưng không có UDP/443 là dấu hiệu HTTP/2/HTTP/1.1 có thể hoạt động trong khi HTTP/3 không có listener.

### 7.2. Firewall và cloud network ACL

Phải kiểm tra từng lớp:

- Host firewall trên máy Nginx.
- Security group/firewall rule ở cloud.
- Network ACL/subnet route.
- Kubernetes Service/Ingress controller.
- Load balancer listener và target group.
- CDN/WAF hoặc DDoS protection phía trước.
- Firewall/NAT ở mạng client.

Một số load balancer chỉ hỗ trợ TCP/TLS termination, hoặc chỉ hỗ trợ UDP theo loại sản phẩm/listener riêng. Nếu load balancer kết thúc QUIC, Nginx phía sau có thể chỉ nhận HTTP/1.1 hoặc HTTP/2 qua TCP. Nếu muốn QUIC tới Nginx origin, phải chọn kiến trúc chuyển UDP phù hợp.

**Không đủ bằng chứng khi chỉ thấy curl trên localhost thành công.** Cần kiểm tra từ mạng client hoặc điểm ngoài cùng mà người dùng thực sự đi qua.

### 7.3. NAT và UDP idle timeout

NAT/firewall có thể lưu trạng thái UDP trong một khoảng thời gian. Khi connection im lặng quá lâu, mapping có thể bị xóa. QUIC có cơ chế keepalive/path validation và connection migration, nhưng không thể buộc mọi NAT/middlebox giữ mapping vô hạn.

Các dấu hiệu:

- HTTP/3 hoạt động lúc đầu nhưng lỗi sau một thời gian idle.
- Một mạng Wi-Fi hoạt động, mạng di động khác không.
- Client kết nối lại được sau khi chuyển sang TCP.
- Packet UDP đi được một chiều nhưng response không quay về.
- Load balancer có idle timeout ngắn hơn ứng dụng mong muốn.

Cần đo timeout thực tế và cấu hình QUIC/edge phù hợp, không tăng HTTP client keepalive timeout để chữa một UDP NAT mapping bị hết hạn.

### 7.4. QUIC connection migration

QUIC dùng connection ID để định danh connection độc lập hơn với cặp IP/port của đường truyền hiện tại. Điều này cho phép endpoint có thể xác minh và chuyển sang path mới khi địa chỉ mạng client thay đổi, nếu cả hai bên và mạng hỗ trợ.

Ví dụ:

```text
Client Wi-Fi: 198.51.100.10:50000
       |
       | QUIC connection ID = CID-A
       v
Nginx edge

Client chuyển sang mạng di động:
203.0.113.20:62000
       |
       | tiếp tục dùng CID-A / path validation
       v
Nginx edge
```

Đây là khả năng của giao thức, **không phải bảo đảm mọi lần đổi IP đều không gián đoạn**. Firewall, NAT, load balancer, worker routing, CID handling và chính sách bảo mật có thể làm path migration thất bại; client khi đó có thể tạo connection mới hoặc fallback.

### 7.5. UDP và chống tấn công

Mở UDP/443 làm tăng bề mặt nhận datagram. Cần:

- Dùng firewall/security group và DDoS protection phù hợp.
- Giới hạn tài nguyên, theo dõi packet rate và handshake failures.
- Cập nhật Nginx, TLS library và hệ điều hành.
- Đánh giá `quic_retry` để yêu cầu client xác minh địa chỉ trước khi server cấp nhiều trạng thái kết nối.
- Không log payload nhạy cảm hoặc bật debug rộng không cần thiết.
- Kiểm tra khả năng chống UDP amplification và spoofing ở network edge.

## 8. quic_retry: xác minh địa chỉ nguồn trước khi tạo trạng thái

QUIC có cơ chế Retry packet cho server yêu cầu client chứng minh khả năng nhận packet tại địa chỉ nguồn mà nó khai báo. Trong Nginx có directive:

```nginx
quic_retry on;
```

Directive này bật QUIC address validation qua Retry trong các trường hợp phù hợp. Nó có thể giúp giảm nguy cơ server bị lợi dụng để phản hồi tới địa chỉ giả mạo trước khi xác minh khả năng nhận của peer.

Cần hiểu:

- Retry không phải HTTP redirect.
- Retry không phải HTTP request retry sang backend.
- Retry không thay firewall, DDoS protection hay rate limiting.
- Nó có thể tăng một lượt trao đổi packet ban đầu và ảnh hưởng handshake latency.
- Cần kiểm thử tương thích client, NAT và load balancer trước khi bật rộng.

Ví dụ đặt trong server hỗ trợ QUIC:

```nginx
server {
    listen 443 quic reuseport;
    listen 443 ssl;
    http3 on;

    quic_retry on;

    server_name app.example.test;
    ssl_certificate /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;
}
```

Chọn bật hay không dựa trên threat model, lưu lượng, khả năng của edge và kết quả đo; không coi một directive là giải pháp toàn diện chống DDoS.

## 9. 0-RTT early data và nguy cơ replay

TLS 1.3 có cơ chế early data, thường gọi là **0-RTT**, cho phép client gửi một số dữ liệu sớm trong quá trình nối lại session. QUIC có thể sử dụng cơ chế này để giảm độ trễ cho một số request.

Nhưng early data có **nguy cơ replay**: một attacker có thể ghi lại và phát lại dữ liệu trong những điều kiện tấn công phù hợp. Vì vậy không nên mặc định mọi request đều an toàn khi gửi bằng 0-RTT.

### 9.1. Tắt early data nếu ứng dụng chưa có thiết kế replay-safe

Nginx có directive:

```nginx
ssl_early_data off;
```

Đây là hướng an toàn để bắt đầu nếu chưa đánh giá request semantics. Không cần bật early data chỉ để tuyên bố website đã hỗ trợ HTTP/3.

Nếu có lý do rõ ràng để bật:

```nginx
ssl_early_data on;

location / {
    proxy_pass http://127.0.0.1:9000;

    # Báo cho backend request có đến trong TLS early data hay không.
    proxy_set_header Early-Data $ssl_early_data;
}
```

Ứng dụng phía sau phải biết xử lý header `Early-Data` theo chính sách bảo mật và từ chối hoặc xử lý an toàn các thao tác không replay-safe. Nginx không tự hiểu nghiệp vụ của `POST /payments` hoặc `POST /orders`.

### 9.2. Không coi method GET là an toàn tuyệt đối trong mọi ứng dụng

HTTP GET theo semantics được kỳ vọng safe, nhưng ứng dụng có thể vi phạm bằng cách:

- Thực hiện thao tác thay đổi dữ liệu.
- Xác nhận hoặc hủy giao dịch.
- Ghi nhận lượt sử dụng mang tính quyết định.
- Thực hiện hành động quản trị qua URL.
- Gửi lệnh đến hệ thống bên ngoài.

Vì vậy cần đánh giá **hành vi endpoint thực tế**, không chỉ method. Những request thay đổi trạng thái phải có xác thực, authorization và cơ chế chống replay/dedup phù hợp.

### 9.3. Early data không phải “bỏ qua TLS”

0-RTT vẫn dựa trên session/khóa TLS đã được thiết lập trước đó và có giới hạn bảo mật riêng. Nó không có nghĩa gửi plaintext, cũng không bảo đảm request được server chấp nhận. Server có thể từ chối early data hoặc client fallback sang handshake/đường request khác tùy protocol.

Không bật `ssl_early_data on;` nếu chưa có kế hoạch kiểm thử replay và phối hợp backend.

## 10. HTTP/3 ở edge không tự làm upstream dùng HTTP/3

Một Nginx reverse proxy có thể nhận HTTP/3 từ browser nhưng chuyển request đến backend qua HTTP/1.1:

```text
Browser
  -- HTTP/3 over QUIC/UDP -->
Nginx edge
  -- HTTP/1.1 over TCP -->
Backend API
```

Đây là kiến trúc hợp lệ và phổ biến. Nginx xử lý HTTP/3 ở phía client-facing; `proxy_pass` dùng giao thức upstream được module HTTP proxy hỗ trợ/cấu hình. Không suy ra rằng client dùng HTTP/3 thì backend cũng phải dùng HTTP/3.

Ví dụ:

```nginx
upstream app_pool {
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
}

server {
    listen 443 quic reuseport;
    listen 443 ssl;
    http2 on;
    http3 on;

    server_name app.example.test;

    ssl_certificate /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    add_header Alt-Svc 'h3=":443"; ma=86400' always;

    location /api/ {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host app.example.test;
    }
}
```

Đoạn upstream ở đây là HTTP/1.1. Nếu backend hỗ trợ HTTP/2 upstream và Nginx version/module phù hợp, có thể cấu hình theo khả năng HTTP proxy tương ứng. **Không đặt `grpc_pass` hoặc HTTP/2 upstream thành HTTP/3 chỉ vì listener phía client có `http3 on;`.**

### 10.1. gRPC và HTTP/3

gRPC truyền thống dùng HTTP/2. Một Nginx có thể nhận HTTP/3 cho website/API thông thường, trong khi gRPC vẫn đi theo cấu hình HTTP/2 và `grpc_pass` riêng. Không thay cấu hình gRPC bằng `proxy_pass` hoặc assume mọi gRPC client sẽ tự chuyển sang HTTP/3.

Kiểm tra protocol thực tế của từng service và hỗ trợ của client, Nginx module, backend. HTTP/3 phía browser và gRPC phía service-to-service là hai yêu cầu triển khai có thể độc lập.

### 10.2. Load balancing vẫn thuộc upstream logic

Khi Nginx nhận HTTP/3, việc chọn backend vẫn có thể dùng round robin, `least_conn`, `ip_hash` hoặc hash phù hợp ở upstream HTTP. QUIC connection ID không tự quyết định backend ứng dụng theo cookie/session.

Nếu có nhiều Nginx edge, cần xem cách load balancer phân phối UDP/QUIC connection. Nếu QUIC bị terminate ở CDN, origin có thể không nhìn thấy QUIC connection ID hay HTTP/3 transport ban đầu.

## 11. Fallback về HTTP/2 hoặc HTTP/1.1

Một triển khai production thường **không chỉ phục vụ HTTP/3**. Nó phục vụ TCP HTTPS song song để các client không hỗ trợ QUIC hoặc mạng chặn UDP vẫn truy cập được.

### 11.1. Client có thể bắt đầu bằng TCP rồi học HTTP/3

Một luồng thường gặp:

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx edge
    C->>N: HTTPS/TCP (ALPN h2 hoặc http/1.1)
    N-->>C: Response + Alt-Svc: h3=":443"
    Note over C: Lưu alternative service
    C->>N: Thử QUIC/UDP 443
    alt QUIC hoạt động
      N-->>C: HTTP/3 response
    else UDP bị chặn / handshake lỗi
      Note over C: Fallback về TCP HTTPS
      C->>N: HTTPS/TCP (h2 hoặc http/1.1)
      N-->>C: HTTP response
    end
```

Thứ tự chính xác phụ thuộc client, cache Alt-Svc, DNS service records, connection history và network policy. Nhưng thiết kế server nên bảo đảm đường TCP HTTPS luôn hoạt động khi muốn fallback.

### 11.2. Các lý do fallback

- Browser/client chưa hỗ trợ HTTP/3.
- `curl` build không có HTTP/3 support.
- UDP/443 bị chặn bởi firewall/NAT/ISP.
- QUIC handshake hoặc certificate validation thất bại.
- Load balancer/CDN không hỗ trợ UDP/QUIC.
- Alt-Svc chưa được quảng bá hoặc đã hết hạn.
- Client đánh dấu alternative service tạm thời không khả dụng sau lỗi.
- Chính sách doanh nghiệp/proxy bắt buộc TCP.

### 11.3. Không nên redirect HTTP/3 sang HTTP/2

HTTP/3 và HTTP/2 là các protocol transport/application mapping cho cùng origin. Fallback thường do client chọn alternative connection, không cần server trả redirect URL sang “HTTP/2”.

URL vẫn là `https://app.example.test/`. Client có thể dùng H3, H2 hoặc H1.1 mà người dùng không cần thay URL.

### 11.4. Đừng quảng bá H3 khi chỉ có UDP nhưng không có TCP fallback

Nếu server chỉ listen QUIC/UDP, client không hỗ trợ H3 hoặc mạng chặn UDP sẽ không có đường HTTPS TCP dự phòng. Trong đa số website công khai, nên giữ cả:

```nginx
listen 443 quic reuseport;
listen 443 ssl;
http2 on;
http3 on;
```

Nếu sản phẩm/thiết bị chuyên biệt chỉ dùng HTTP/3, đó là quyết định kiến trúc riêng cần tài liệu hóa; không phải cấu hình web công khai mặc định.

## 12. HTTP/3, HTTP/2 và HTTP/1.1 qua CDN/load balancer

Trong topology thực tế, protocol mà browser dùng không nhất thiết là protocol mà origin Nginx thấy.

```text
Browser --HTTP/3/QUIC--> CDN
CDN --HTTP/2/TCP-------> Edge Nginx
Edge Nginx --HTTP/1.1-> Backend
```

Hoặc:

```text
Browser --HTTP/2/TCP--> L4 load balancer
L4 load balancer --UDP/TCP passthrough--> Nginx edge
Nginx edge --HTTP/1.1--> Backend
```

Các kiến trúc có thể khác nhau. Hãy trả lời rõ:

1. TLS/QUIC được terminate ở đâu?
2. Load balancer là L4 UDP passthrough hay HTTP/3-aware proxy?
3. Nginx nhận TCP hay UDP?
4. Client protocol được truyền tới origin qua header/tracing nào, nếu cần?
5. Certificate ở edge nào và ai quản lý?
6. UDP path có được giữ end-to-end qua NAT/firewall không?

Nếu CDN đã terminate HTTP/3, Nginx origin không nhất thiết cần HTTP/3 module. Nó chỉ cần hỗ trợ protocol mà CDN dùng khi kết nối tới origin.

### 12.1. UDP passthrough và QUIC termination khác nhau

**UDP passthrough:** load balancer chuyển datagram tới Nginx mà không giải mã QUIC. Nginx mới là endpoint QUIC/TLS, cần certificate và HTTP/3 module.

**QUIC termination:** CDN/load balancer nhận QUIC, giải mã HTTP/3 và có thể chuyển request tới Nginx bằng HTTP/2 hoặc HTTP/1.1. Nginx không thấy transport QUIC phía client.

Không nhầm một listener UDP đơn thuần với một HTTP/3-aware proxy; thiết bị phải hỗ trợ đúng QUIC behavior nếu muốn terminate giao thức.

### 12.2. Load balancer phải xử lý connection affinity phù hợp

QUIC connection có thể thay đổi đường IP/port trong quá trình sống. Một L4 load balancer chỉ hash cố định theo 5-tuple có thể cần thiết kế đặc biệt nếu connection migration khiến tuple thay đổi. Hỗ trợ QUIC-aware routing, connection ID routing hoặc chính sách tương ứng phụ thuộc sản phẩm.

Không tự giả định một LB đã hỗ trợ TCP/UDP sẽ tự xử lý mọi trường hợp QUIC migration đúng.

## 13. HTTP/3, connection ID và timeout

### 13.1. QUIC connection không đồng nhất với UDP datagram

Một QUIC connection bao gồm nhiều packet/datagram theo thời gian. Datagram là đơn vị vận chuyển ở UDP; connection được nhận dạng theo cơ chế QUIC, có connection ID và trạng thái giao thức.

Vì vậy:

- Một connection có thể gửi nhiều datagram.
- Một datagram có thể chứa nhiều QUIC packet.
- Một connection có thể có nhiều stream HTTP/3.
- Thời gian idle của QUIC connection không phải HTTP keepalive timeout phía client hoặc upstream của Nginx.
- Socket UDP listening của server không phải một socket TCP riêng cho từng client theo cùng cách HTTP/1.1 keepalive.

### 13.2. HTTP keepalive directives không thay thế QUIC timeout

Các directive như `keepalive_timeout` của HTTP core điều khiển HTTP connection persistence ở context tương ứng. Upstream `keepalive_timeout` điều khiển idle HTTP connections tới backend. Chúng không phải một bộ điều khiển chung cho QUIC idle timeout.

QUIC transport có cơ chế idle timeout được thương lượng/điều khiển theo giao thức và implementation. Nginx HTTP/3 có các directive riêng trong HTTP/3 module cho một số tham số QUIC. Cần đọc tài liệu của đúng phiên bản trước khi điều chỉnh; không lấy `keepalive_timeout 60s;` rồi kết luận UDP connection sẽ tồn tại 60 giây.

### 13.3. Phân biệt lỗi HTTP idle với UDP mapping hết hạn

| Triệu chứng | Lớp cần xem |
| --- | --- |
| Client gửi request mới sau khi response xong, TCP socket bị đóng | HTTP client keep-alive |
| Nginx mở TCP mới tới backend sau mỗi request | HTTP upstream keep-alive |
| QUIC connection mất sau thời gian không có packet | QUIC idle timeout hoặc NAT/firewall UDP timeout |
| UDP request tới Nginx nhưng response không quay về | Firewall/NAT/routing/UDP load balancer |
| QUIC connection vẫn sống nhưng backend trả 504 | HTTP upstream/read timeout và backend latency |
| Browser fallback H2 sau khi QUIC path lỗi | Alt-Svc, QUIC handshake và TCP fallback |

## 14. Logging và quan sát HTTP/3

Access log Nginx vẫn hữu ích cho HTTP request đã được xử lý, nhưng cần phân biệt **protocol client** và protocol upstream.

Ví dụ log:

```nginx
log_format http_protocol_trace
    'time="$time_iso8601" '
    'remote="$remote_addr" '
    'host="$host" '
    'request="$request" '
    'status=$status '
    'http_version="$server_protocol" '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'connection=$connection '
    'connection_requests=$connection_requests';

access_log /var/log/nginx/http-protocol.log http_protocol_trace;
```

`$server_protocol` có thể giúp xác định phiên bản HTTP request mà Nginx xử lý (ví dụ HTTP/3, HTTP/2 hoặc HTTP/1.1 theo build/version). Kiểm tra biến thực tế trên phiên bản đang chạy; không suy protocol chỉ từ cổng 443.

`$upstream_addr` chỉ cho biết địa chỉ backend được chọn. Nó không cho biết upstream cũng dùng HTTP/3. Giao thức upstream cần xác định từ cấu hình/module và quan sát phía backend.

### 14.1. Các chỉ số nên theo dõi

- Tỷ lệ request H3/H2/H1.1.
- Tỷ lệ QUIC handshake thành công/thất bại.
- UDP packet rate, packet loss và retransmission.
- Tỷ lệ client fallback về TCP.
- Request latency p50/p95/p99 theo protocol.
- CPU, memory và số connection/stream.
- HTTP status 4xx/5xx và upstream failure.
- Tỷ lệ lỗi TLS/certificate/ALPN.
- Số packet bị firewall/drop, nếu thiết bị có metric.
- Dung lượng log và error patterns.

Không đánh giá H3 chỉ bằng tổng request count. Nếu client liên tục thử UDP rồi fallback, số request cuối vẫn có thể thành công trong khi trải nghiệm handshake xấu.

### 14.2. Packet capture không đọc được HTTP plaintext

Có thể dùng:

```bash
sudo tcpdump -ni any udp port 443
sudo tcpdump -ni any tcp port 443
```

Packet capture giúp xác nhận UDP/TCP packet có đến interface, hướng đi và thời điểm. QUIC encrypt phần lớn transport/application data, nên capture thông thường không cho thấy path/header HTTP ở plaintext. Dùng access log, browser devtools, curl verbose hoặc công cụ phân tích QUIC phù hợp để kết hợp.

### 14.3. Log không có request chưa chắc không có UDP traffic

Nếu UDP packet đến nhưng QUIC handshake không hoàn thành, Nginx có thể không tạo access log HTTP tương ứng. Hãy đối chiếu:

- UDP listener.
- Firewall counters.
- Packet capture.
- Error log ở mức phù hợp.
- Client verbose output.
- QUIC handshake/metrics của edge hoặc load balancer.

Đừng chỉ tìm access log để kết luận client chưa gửi QUIC packet.

## 15. Lab: cấu hình Nginx HTTP/3 và kiểm tra fallback

Lab yêu cầu Nginx binary đã build với HTTP/3 module và TLS library phù hợp. Nếu máy hiện tại không có, có thể dùng một staging VM/container có build hỗ trợ; **không thể biến binary không hỗ trợ thành HTTP/3 bằng cách chỉ thêm cấu hình**.

### 15.1. Xác minh trước khi viết cấu hình

```bash
nginx -v
nginx -V
curl -V
```

Kiểm tra:

- Nginx version và configure args có HTTP/3 module.
- Build dùng TLS library tương thích QUIC.
- `curl -V` liệt kê HTTP/3 trong capabilities/features (tùy bản build).
- Certificate lab hợp lệ cho `h3.lab.example.test`.
- TCP/443 và UDP/443 có thể mở trong lab.
- Nếu chạy container, publish cả TCP và UDP cùng port 443.

Nếu `curl` không hỗ trợ HTTP/3, không dùng lỗi `curl --http3-only` làm bằng chứng Nginx lỗi; hãy dùng client có hỗ trợ H3 hoặc cài bản curl phù hợp trong môi trường lab.

### 15.2. Cấu hình Nginx lab

Đặt server block sau trong context `http` của instance lab. Cần có certificate/key do lab tạo và quyền đọc phù hợp:

```nginx
server {
    listen 127.0.0.1:443 quic reuseport;
    listen 127.0.0.1:443 ssl;

    http2 on;
    http3 on;

    server_name h3.lab.example.test;

    ssl_certificate     /etc/nginx/certs/h3-lab-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/h3-lab-privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;

    add_header Alt-Svc 'h3=":443"; ma=60' always;

    location / {
        default_type text/plain;
        return 200 "hello from nginx\nprotocol=$server_protocol\n";
    }
}
```

Địa chỉ `127.0.0.1` giúp lab chỉ bind loopback trên máy. Khi kiểm thử từ một máy khác, cần bind IP interface phù hợp và cấu hình firewall; không đổi sang public listener nếu chưa kiểm tra certificate, DNS và security policy.

### 15.3. Nạp cấu hình và xác nhận hai listener

```bash
sudo nginx -t
sudo nginx -s reload

sudo ss -ltnp | grep ':443'
sudo ss -lunp | grep ':443'
```

Kỳ vọng có TCP listener và UDP listener ở port 443 theo cấu hình. Nếu UDP không xuất hiện, xem error log, quyền bind, cổng đang dùng và khả năng build/module.

### 15.4. Thêm hostname lab vào phép thử curl

Có thể dùng `--resolve` để trỏ hostname đến loopback mà không thay DNS toàn hệ thống.

Thử HTTP/3 bắt buộc:

```bash
curl -v --http3-only \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

Nếu certificate dùng CA lab, cung cấp CA tin cậy:

```bash
curl -v --http3-only \
  --cacert /etc/nginx/certs/lab-ca.pem \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

`--http3-only` buộc client dùng HTTP/3; nếu curl không có H3 hoặc UDP/QUIC không hoạt động, request sẽ lỗi thay vì âm thầm chứng minh fallback.

### 15.5. Kiểm tra HTTP/2 qua TCP

```bash
curl -v --http2 \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

Nếu certificate lab dùng CA nội bộ, thêm `--cacert` như trên. Kết quả verbose sẽ cho biết protocol đã thương lượng nếu curl build hỗ trợ và handshake thành công.

### 15.6. Kiểm tra HTTP/1.1 qua TCP

```bash
curl -v --http1.1 \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

Cùng một hostname/certificate, Nginx có thể phục vụ H1.1, H2 và H3 qua transport tương ứng.

### 15.7. Kiểm tra fallback và Alt-Svc

Lần đầu truy cập TCP HTTPS để nhận Alt-Svc:

```bash
curl -v --http2 \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  --alt-svc ./h3-alt-svc-cache.txt \
  https://h3.lab.example.test/
```

Sau đó dùng client curl có hỗ trợ Alt-Svc cache và HTTP/3 để thử lại theo khả năng của bản build. Cú pháp và hành vi Alt-Svc cache có thể khác giữa các phiên bản curl; xem `curl --help all` và `curl -V`.

Để thử đường fallback có chủ đích, chặn UDP/443 ở môi trường lab rồi thử client có hỗ trợ H3 theo chế độ fallback (không dùng `--http3-only`). Kỳ vọng client có thể dùng TCP HTTPS nếu đã có alternative service và fallback được hỗ trợ. **Không thay đổi firewall của máy production hoặc máy đang cung cấp dịch vụ để làm phép thử này.**

### 15.8. Phân tích kết quả

| Phép thử | Kết quả mong đợi | Nếu thất bại, kiểm tra |
| --- | --- | --- |
| `nginx -t` | Cấu hình hợp lệ | Module/version, directive, certificate path |
| TCP listener 443 | Có socket TCP | `listen 443 ssl`, bind, port conflict |
| UDP listener 443 | Có socket UDP | `listen 443 quic`, build, firewall/local port |
| `curl --http2` | HTTP/2 qua TLS/TCP | ALPN, certificate, HTTP2 config |
| `curl --http1.1` | HTTP/1.1 qua TLS/TCP | TLS listener và certificate |
| `curl --http3-only` | HTTP/3 qua QUIC/UDP | H3 support của curl, Nginx module, UDP path, TLS 1.3 |
| Alt-Svc response | Header `h3=":443"` | `add_header` inheritance, response status, đúng virtual host |
| UDP bị chặn, client fallback | TCP HTTPS vẫn thành công | TCP listener, fallback behavior, Alt-Svc/client cache |

## 16. Troubleshooting theo từng lớp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `nginx -t` báo unknown directive `http3` | Binary không có HTTP/3 module hoặc version không hỗ trợ | `nginx -v`/`nginx -V`, build flags |
| `listen 443 quic` báo lỗi | Module/build hoặc cú pháp không phù hợp | Đối chiếu version, module, tài liệu build |
| HTTP/2 chạy, HTTP/3 không chạy | TCP/443 mở nhưng UDP/443 bị chặn hoặc không listen | `ss -lunp`, firewall counters, packet capture |
| UDP listener có nhưng client không handshake | Firewall/NAT/LB, TLS library, cert, ALPN hoặc client support | Thử từ ngoài, xem curl verbose và error log |
| `curl --http3-only` báo unsupported | curl binary không build H3 | `curl -V`, dùng client hỗ trợ |
| Browser không dùng H3 dù server đã bật | Chưa nhận Alt-Svc, UDP bị chặn, cache alternative service hoặc policy client | Xem response headers, browser devtools, network path |
| H3 chạy local nhưng không chạy qua CDN | CDN không hỗ trợ/không bật QUIC, UDP listener hoặc rule | Kiểm tra protocol terminate ở đâu và CDN product config |
| H3 hoạt động nhưng origin log chỉ HTTP/2 | CDN/LB đã terminate QUIC và dùng H2 tới origin | Đối chiếu kiến trúc từng hop |
| H3 handshake lỗi certificate | Certificate/SNI/chain không hợp lệ | Kiểm tra hostname, cert chain, trust store |
| H3 hoạt động nhưng HTTP/2 lỗi | TCP listener/ALPN/HTTP2 config | `listen 443 ssl`, `http2 on`, TLS |
| H3 request bị timeout khi idle | QUIC idle timeout, NAT/firewall UDP timeout | Kiểm tra keepalive/timeout từng hop và path |
| Chuyển Wi-Fi sang 4G thì connection bị đứt | Path migration không được hỗ trợ qua middlebox/LB hoặc path validation thất bại | Thử mạng khác, LB routing, connection ID |
| Nhiều worker nhưng QUIC packet xử lý không ổn định | Listener UDP/reuseport/worker routing | Kiểm tra `reuseport` và phiên bản/OS |
| Alt-Svc có trong root nhưng không có ở API route | `add_header` kế thừa bị override ở location | `nginx -T` và curl từng route |
| Nginx trả HTTP/3 nhưng backend chậm | Backend/DB/upstream latency | `$upstream_response_time` và backend metrics |
| UDP packet đến nhưng không có access log | QUIC handshake chưa tạo HTTP request hoặc lỗi trước HTTP layer | Packet capture, error log, client trace |
| QUIC CPU cao hơn TCP | TLS/crypto/packet processing, traffic profile hoặc build | Benchmark H2/H3 cùng workload |
| Nginx không có UDP socket sau reload | Cấu hình listener không được nạp, port conflict hoặc thiếu module | `nginx -t`, `nginx -T`, `ss` |
| HTTP/3 trả 421 hoặc virtual host sai | SNI/authority/server selection hoặc proxy/CDN routing | Kiểm tra hostname/SNI và default server |
| Một số client không hỗ trợ H3 truy cập lỗi | Không còn TCP fallback | Giữ `listen 443 ssl` và kiểm tra H2/H1.1 |
| Bật 0-RTT rồi thao tác ghi bị lặp | Early data có thể replay | Tắt early data hoặc thiết kế idempotency/replay defense |

### 16.1. Trình tự điều tra ngắn

1. **Client support:** curl/browser có HTTP/3 không?
2. **Nginx build:** HTTP/3 module và QUIC TLS library đã sẵn sàng chưa?
3. **Listener:** có UDP/443 và TCP/443 không?
4. **Network:** UDP có đi được hai chiều qua firewall/NAT/LB/CDN không?
5. **TLS/ALPN:** certificate hợp lệ, TLS 1.3 và `h3` negotiation đúng không?
6. **Discovery:** client đã nhận Alt-Svc hoặc thông tin H3 chưa?
7. **HTTP layer:** virtual host, route, header và response có đúng không?
8. **Upstream:** backend protocol, latency và status có vấn đề không?
9. **Fallback:** khi UDP bị chặn, TCP HTTPS có hoạt động không?

## 17. Checklist triển khai HTTP/3 production

1. Xác nhận phiên bản Nginx và HTTP/3 module có trong binary đang chạy.
2. Kiểm tra TLS library có QUIC support tương thích với build.
3. Chuẩn bị certificate, private key, hostname, chain và quy trình gia hạn.
4. Cấu hình listener QUIC trên UDP/443 và HTTPS trên TCP/443.
5. Bật HTTP/2 trên TCP để hỗ trợ client fallback.
6. Bật HTTP/3 và dùng cú pháp đúng với Nginx version.
7. Dùng `reuseport` theo mô hình multi-worker phù hợp; kiểm tra hệ điều hành và load balancer.
8. Mở UDP/443 ở host firewall, cloud security group, network ACL, Kubernetes và CDN/LB.
9. Xác nhận UDP có đường đi hai chiều từ các mạng client đại diện.
10. Chỉ phát Alt-Svc khi endpoint H3 thực sự sẵn sàng.
11. Kiểm tra `add_header` ở mọi location/response cần quảng bá.
12. Đánh giá `quic_retry`, UDP DDoS protection và resource limits.
13. Giữ `ssl_early_data off` cho tới khi có thiết kế chống replay được kiểm thử.
14. Kiểm tra QUIC idle timeout, NAT/firewall timeout và connection migration.
15. Xác định protocol mỗi hop; không giả định HTTP/3 client-facing làm upstream tự dùng H3.
16. Kiểm tra gRPC/WebSocket/API riêng theo protocol và module tương ứng.
17. Đo tỷ lệ H3/H2/H1.1, handshake, fallback, packet loss, latency và tài nguyên.
18. Thử từ nhiều mạng: LAN, Wi-Fi, mobile, VPN và mạng doanh nghiệp có UDP filtering.
19. Duy trì đường TCP HTTPS hoạt động và có kế hoạch rollback Alt-Svc.
20. Chạy `nginx -t`, kiểm tra `nginx -T`, listener, curl test và staging trước rollout.

## 18. Bài tập vận dụng có đáp án

**Câu 1.** HTTP/3 có chạy trực tiếp trên TCP không?

**Đáp án:** Không. HTTP/3 chạy trên QUIC, và QUIC sử dụng UDP. HTTP/2/HTTP/1.1 vẫn có thể phục vụ qua TLS/TCP song song.

**Câu 2.** Mở TCP/443 trên firewall nhưng không mở UDP/443. Trình duyệt có dùng HTTP/3 được không?

**Đáp án:** Thông thường không thể thiết lập QUIC trực tiếp tới server qua đường đó. H2/H1.1 qua TCP vẫn có thể hoạt động nếu listener TCP được bật.

**Câu 3.** Vì sao HTTP/3 cần TLS 1.3?

**Đáp án:** QUIC tích hợp TLS 1.3 vào transport handshake và dùng nó để xác thực, thiết lập khóa bảo mật. QUIC không dùng TLS 1.2.

**Câu 4.** `nginx -v` cho thấy version mới, có thể kết luận HTTP/3 đã bật không?

**Đáp án:** Không. Cần kiểm tra HTTP/3 module, build options, TLS library, cấu hình listener và client handshake.

**Câu 5.** `Alt-Svc: h3=":443"` có phải redirect browser sang một URL khác không?

**Đáp án:** Không. Nó quảng bá alternative service/protocol cho cùng origin; URL vẫn giữ nguyên. Client quyết định thử H3 theo khả năng và policy.

**Câu 6.** Vì sao Nginx cần cả `listen 443 quic reuseport;` và `listen 443 ssl;`?

**Đáp án:** Listener QUIC nhận UDP/443, còn listener SSL nhận TCP/443 để phục vụ H2/H1.1 và fallback. Hai transport dùng cùng số port nhưng là socket khác nhau.

**Câu 7.** Browser dùng HTTP/3 đến Nginx. Backend có bắt buộc phải dùng HTTP/3 không?

**Đáp án:** Không. Nginx có thể terminate HTTP/3 ở edge và proxy tới backend bằng HTTP/1.1 hoặc protocol upstream được hỗ trợ/cấu hình riêng.

**Câu 8.** `proxy_http_version 1.1;` có làm client-facing listener chuyển thành HTTP/1.1 không?

**Đáp án:** Không. Nó điều khiển giao thức Nginx dùng khi proxy tới upstream, không thay đổi protocol client đã dùng tới Nginx.

**Câu 9.** QUIC connection ID có nghĩa client đổi mạng sẽ không bao giờ mất kết nối?

**Đáp án:** Không. Connection ID hỗ trợ migration, nhưng cần path validation và middlebox/LB tương thích; connection vẫn có thể bị gián đoạn.

**Câu 10.** Vì sao HTTP/3 có thể tiếp tục một số stream khi packet khác bị mất trong khi HTTP/2 qua TCP bị ảnh hưởng rộng hơn?

**Đáp án:** QUIC quản lý reliability/order theo stream thay vì một luồng byte TCP duy nhất; mất packet không chứa dữ liệu của stream khác không nhất thiết chặn stream đó. Congestion/flow control vẫn có thể ảnh hưởng.

**Câu 11.** Có nên bật `ssl_early_data on;` cho mọi API để giảm latency?

**Đáp án:** Không. Early data có rủi ro replay. Chỉ bật khi các thao tác được đánh giá replay-safe, backend xử lý `Early-Data` và có cơ chế chống lặp phù hợp.

**Câu 12.** Local curl HTTP/3 thành công nhưng client ngoài Internet thất bại. Nên kiểm tra đâu trước?

**Đáp án:** UDP/443 qua firewall, cloud ACL, NAT, CDN và load balancer; kiểm tra từ mạng client thật, không chỉ loopback.

**Câu 13.** Một CDN terminate HTTP/3 rồi kết nối origin bằng HTTP/2. Nginx origin có bắt buộc build HTTP/3 không?

**Đáp án:** Không. Origin chỉ cần hỗ trợ protocol CDN sử dụng trên chặng CDN→origin; QUIC kết thúc ở CDN.

**Câu 14.** Packet capture thấy UDP/443 nhưng không có access log. Có thể kết luận Nginx không nhận packet không?

**Đáp án:** Không. Packet có thể tới interface nhưng QUIC handshake chưa hoàn thành hoặc lỗi trước HTTP request. Cần xem error log, client trace và QUIC handshake.

**Câu 15.** Bật HTTP/3 nhưng không còn `listen 443 ssl;`. Hậu quả với client không hỗ trợ QUIC?

**Đáp án:** Client không có đường TCP HTTPS fallback tới listener đó. Với website công khai, thường giữ TCP HTTPS song song.

**Câu 16.** H3 hoạt động nhưng upstream vẫn dùng HTTP/1.1. Đây có phải lỗi cấu hình?

**Đáp án:** Không. Protocol client-facing và upstream là hai chặng độc lập. Cấu hình này hoàn toàn hợp lệ nếu backend và Nginx được thiết kế như vậy.

## 19. Ghi nhớ khi triển khai

HTTP/3 chỉ thành công khi **đủ cả bốn nhóm điều kiện**:

- **Build và TLS:** Nginx có HTTP/3 module, TLS library hỗ trợ QUIC, certificate hợp lệ và TLS 1.3.
- **Network:** UDP/443 được mở và đi được hai chiều qua firewall, NAT, CDN/load balancer.
- **Discovery và client:** Alt-Svc hoặc cơ chế discovery tương ứng cho phép client thử H3; client có hỗ trợ.
- **Fallback và vận hành:** TCP/443 vẫn phục vụ H2/H1.1, có log/metrics và quy trình xử lý lỗi QUIC.

**Kết luận:** HTTP/3 là HTTP chạy trên QUIC/UDP, với TLS 1.3 và multiplexing stream ở transport mới. Nginx cần được build hỗ trợ, mở UDP/443, cấu hình listener QUIC song song với HTTPS/TCP và quảng bá H3 đúng thời điểm. Giữ HTTP/2/HTTP/1.1 làm đường dự phòng để client vẫn truy cập được khi UDP không khả dụng. Đánh giá thành công bằng handshake, tỷ lệ fallback, latency và độ ổn định trên mạng thật — không chỉ bằng việc `nginx -t` chấp nhận cấu hình.

## Tài liệu tham khảo

- [Nginx — ngx_http_v3_module](https://nginx.org/en/docs/http/ngx_http_v3_module.html)
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Nginx — ngx_http_core_module: listen](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)
- [Nginx — ngx_http_headers_module: add_header](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header)
- [Nginx — ngx_http_ssl_module: ssl_early_data](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_early_data)
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000)
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001)
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204)
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838)
