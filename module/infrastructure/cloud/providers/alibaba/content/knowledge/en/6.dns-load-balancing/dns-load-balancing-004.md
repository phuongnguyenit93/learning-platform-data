# Lựa chọn CLB, ALB và NLB trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong chương **DNS và cân bằng tải** của module **CLOUD_PROVIDERS_ALIBABA**, người học cần chọn đúng điểm tiếp nhận lưu lượng cho các ứng dụng trên Alibaba Cloud. Những ứng dụng đó có thể chạy trên ECS, container (ACK), serverless hoặc những backend dùng giao thức TCP/UDP. Chỉ tăng số lượng máy chủ chưa đủ để đạt tính sẵn sàng: còn cần phân phối lưu lượng, phát hiện backend lỗi, bảo vệ kết nối và cung cấp một endpoint ổn định cho người dùng.

Họ dịch vụ **Server Load Balancer (SLB)** gồm ba sản phẩm:

- **Application Load Balancer (ALB):** cân bằng tải **lớp 7 (L7)** cho HTTP, HTTPS và các giao thức ứng dụng được hỗ trợ; mạnh về định tuyến theo nội dung request.
- **Network Load Balancer (NLB):** cân bằng tải **lớp 4 (L4)** cho TCP, UDP và khả năng TLS offloading với TCPSSL; phù hợp với số lượng kết nối lớn hoặc giao thức không phải HTTP.
- **Classic Load Balancer (CLB):** sản phẩm cân bằng tải truyền thống hỗ trợ TCP, UDP, HTTP, HTTPS, với L4 và các chức năng L7 cơ bản; thường cần duy trì trong ứng dụng cũ hoặc khi đánh giá chuyển đổi.

Sau bài học, bạn có thể:

1. Giải thích điểm khác nhau giữa cân bằng tải L4 và L7, các thành phần listener, server group và health check.
2. Chọn CLB, ALB hoặc NLB theo giao thức, định tuyến, TLS, loại backend, độ sẵn sàng và hiệu năng.
3. Thiết kế DNS/CNAME, health check, bảo mật và triển khai nhiều Availability Zone (AZ).
4. Phân tích tác động của TLS termination, kết nối backend, địa chỉ IP client và Proxy Protocol.
5. Xây dựng một ma trận yêu cầu cho web/API, TCP/IoT, UDP, Kubernetes và hệ thống CLB hiện có.
6. Lập kế hoạch thử nghiệm và chuyển đổi an toàn, có giám sát và kiểm soát chi phí.

Các ví dụ là **mẫu giảng dạy**, không phải cấu hình production sẵn dùng. Tính năng cụ thể còn phụ thuộc **region, edition, loại listener/server group và thời điểm cung cấp**; cần tra tài liệu chính thức khi triển khai.

## 2. Lớp 4 và lớp 7 giải quyết hai bài toán khác nhau

**Layer 4** chủ yếu làm việc với giao thức vận chuyển, địa chỉ IP, port và trạng thái kết nối TCP/UDP. Nó có thể phân phối các kết nối đến nhiều máy chủ mà không cần đọc HTTP path hay cookie. Đây là trọng tâm của **NLB**.

**Layer 7** hiểu cấu trúc HTTP: hostname, URL path, header và một số thuộc tính request. Nó có thể gửi /api/* tới một nhóm backend, /static/* tới nhóm khác, thực hiện chuyển hướng hoặc thay đổi header khi tính năng hỗ trợ. Đây là trọng tâm của **ALB**.

Ví dụ một website nhận hai request:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.com

GET /static/logo.png HTTP/1.1
Host: shop.example.com
~~~

ALB có thể định tuyến theo path hoặc host. NLB có thể chuyển tiếp TCP/443 tới reverse proxy/backend, nhưng **không tự chọn server group dựa trên /api/orders hay /static/logo.png**.

**Lưu ý:** Một dịch vụ dùng TCP/443 chưa chắc là HTTP. Nó có thể là giao thức nhị phân trên TLS. Ngược lại, việc NLB có thể phục vụ một website qua TCP không đồng nghĩa nó có khả năng xử lý HTTP như ALB.

| Câu hỏi | Nếu cần L7 | Nếu cần L4 |
| --- | --- | --- |
| Quyết định dựa vào gì? | HTTP Host, path, header, query hoặc rule ứng dụng được hỗ trợ | Protocol, port, IP, kết nối và thuật toán chia tải |
| Client chủ yếu là gì? | Trình duyệt, mobile API, microservice HTTP | Thiết bị IoT, TCP client, game/UDP, TCP tùy chỉnh |
| Có cần rewrite/redirect? | Đánh giá ALB và edition | NLB không xử lý HTTP routing/rewrite |
| Cần truyền một protocol TCP/UDP tùy chỉnh? | ALB không phải lựa chọn mặc định | Đánh giá NLB |

## 3. Các thành phần của một load balancer

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Instance** | Tài nguyên LB trong Alibaba Cloud | ALB website production |
| **Network type** | Internet-facing hoặc internal-facing | Public website hoặc API riêng trong VPC |
| **Listener** | Tiếp nhận protocol/port | HTTPS/443, TCP/1883, UDP/5000 |
| **Forwarding rule** | Chọn nhóm đích dựa trên điều kiện được hỗ trợ | Host shop.example.com, path /api/* |
| **Server group** | Tập backend và health check liên quan | Nhóm ECS chạy API |
| **Backend** | ECS, IP hoặc loại target mà sản phẩm hỗ trợ | ECS private IP:8080 |
| **Health check** | Phát hiện backend có thể nhận traffic | GET /health/ready hoặc TCP connect |
| **DNS record** | Trỏ hostname của tổ chức tới endpoint LB | CNAME cho api.example.com |
| **Security controls** | Giới hạn nguồn, port, TLS và quyền truy cập | Security Group, ACL, WAF, authentication |

Sơ đồ dùng ALB cho web và API:

~~~mermaid
flowchart TD
    U["Trình duyệt"] --> DNS["DNS shop.example.com"]
    DNS --> ALB["ALB HTTPS listener :443"]
    ALB --> Rule{"Host / path"}
    Rule -->|"/api/*"| API["Server group API"]
    Rule -->|"/static/*"| WEB["Server group Web"]
    API --> A["ECS A tại AZ-1"]
    API --> B["ECS B tại AZ-2"]
    WEB --> C["Backend Web"]
~~~

Sơ đồ dùng NLB cho thiết bị:

~~~mermaid
flowchart LR
    Client["Thiết bị TCP/UDP"] --> NLB["NLB Layer 4"]
    NLB --> SG["Server group"]
    SG --> GW1["Gateway A"]
    SG --> GW2["Gateway B"]
~~~

**DNS chọn endpoint, load balancer chọn backend.** DNS thông thường không dùng path HTTP để chọn ECS cụ thể; route trong LB không thay chức năng phân giải tên.

## 4. ALB: ưu tiên cho website, API và Ingress HTTP

**Application Load Balancer** xử lý traffic **HTTP, HTTPS và QUIC** trong các listener được hỗ trợ. Nó cung cấp cơ chế định tuyến L7, TLS offloading và tích hợp với hệ sinh thái cloud-native. Alibaba Cloud mô tả ALB là thành phần Ingress chính thức phù hợp các ứng dụng trên Kubernetes/ACK.

### 4.1. Khi nào ALB hợp lý?

- Website cần định tuyến theo hostname hoặc đường dẫn: /api/*, /admin/*, /web/*.
- API nhiều nhóm backend dùng chung hostname, có yêu cầu chuyển hướng HTTP→HTTPS, rewrite hoặc điều kiện HTTP nâng cao.
- Ứng dụng cần chứng chỉ frontend tập trung, chính sách HTTPS/TLS và tích hợp WAF theo edition.
- Hệ thống gRPC/HTTP2, WebSocket, SSE hoặc QUIC với listener/edition được hỗ trợ.
- Kubernetes Ingress cần quản lý routing HTTP mà không tự vận hành một reverse proxy bên ngoài.
- Cần quan sát mã HTTP, độ trễ, backend health và lưu lượng request ở tầng ứng dụng.

Ví dụ ma trận rule:

| Điều kiện ALB | Server group | Ý nghĩa |
| --- | --- | --- |
| Host shop.example.com và path /api/* | api-backends | API độc lập với frontend |
| Host shop.example.com và path /catalog/* | catalog-backends | Module catalog |
| Host admin.example.com và path /* | admin-backends | Backoffice riêng |
| Không khớp rule | default-backends | Xử lý mặc định đã xác minh |

Không mặc định mọi điều kiện nâng cao có mặt ở mọi edition ALB. Các rule theo cookie, query string, method hoặc source IP cần kiểm tra phiên bản sản phẩm và bảng tính năng edition tương ứng.

### 4.2. ALB có những edition nào?

Theo tài liệu Alibaba Cloud năm 2026, các edition ALB được mô tả gồm **Basic**, **Standard**, **WAF-enabled** và **Extensible**; danh mục có thể khác theo thời điểm hoặc region.

| Nhu cầu | Điều cần xác minh |
| --- | --- |
| Routing Host/Path cơ bản | Edition hiện tại có hỗ trợ đúng rule không? |
| Query/cookie/method và điều kiện phức tạp | Cần edition nào, giới hạn của rule là gì? |
| WAF tích hợp | Có edition/WAF 3.0 phù hợp và billing ra sao? |
| gRPC, QUIC, HTTP/3, WebSocket | Listener/backend protocol có hỗ trợ trong edition này không? |
| Auth hoặc extension nâng cao | Khả năng và phụ thuộc của edition Extensible hoặc tính năng tương ứng |

Không chọn edition cao nhất theo thói quen. Hãy ghi rõ chức năng cần dùng rồi mới chọn edition, vì tính năng khác nhau sẽ ảnh hưởng cả bảo mật và chi phí.

### 4.3. Frontend TLS và backend protocol là hai quyết định

Một cấu hình phổ biến:

~~~text
Browser -- HTTPS/TLS :443 --> ALB -- HTTP :8080 --> ECS API
~~~

TLS được kết thúc ở ALB (**TLS termination/offloading**). Điều đó không có nghĩa đoạn ALB→ECS tự được mã hóa. Nếu cần mã hóa tới backend, chọn backend HTTPS được edition/server group hỗ trợ, quản lý certificate và xác minh handshake hai phía.

Với gRPC, cần kiểm tra HTTPS listener có bật HTTP/2 và backend protocol gRPC có được edition/server group hỗ trợ. Ví dụ tài liệu hiện hành nêu rằng **ALB Extensible Edition không hỗ trợ một số backend protocol/QUIC mà edition khác hỗ trợ**; không thể suy từ tên edition rằng mọi tính năng đều tồn tại.

### 4.4. ALB với ACK và serverless

Trong ACK, Ingress/controller có thể tạo hoặc quản lý cấu hình ALB theo khả năng tích hợp. Cần phân biệt **Ingress rule** (ý định của Kubernetes), **ALB listener/forwarding rule** (cấu hình thực tế) và **backend service/pod** (ứng dụng nhận request).

Với Function Compute hoặc dịch vụ serverless, loại server group và listener tương thích phải được xác minh. Không giả định rằng mọi function đều có thể dùng làm backend cho mọi listener.

## 5. NLB: ưu tiên cho TCP/UDP và lượng kết nối lớn

**Network Load Balancer** cung cấp khả năng chuyển tiếp Layer 4 cho các listener **TCP**, **UDP** và **TCPSSL**. Nó được tối ưu cho xử lý nhiều kết nối đồng thời, traffic TCP/UDP và tính đàn hồi theo tải, không dùng HTTP path để chọn backend.

### 5.1. Các tình huống nổi bật

- Gateway IoT/MQTT với nhiều TCP session dài.
- Dịch vụ UDP như game, voice hoặc giao thức datagram được thiết kế phù hợp.
- Hệ thống truyền dữ liệu hoặc giao thức TCP nhị phân tùy chỉnh.
- Cần tính năng TLS offloading cho TCP bằng listener TCPSSL.
- Các backend IP có đường mạng phù hợp, bao gồm một số trường hợp hybrid hoặc cross-region được hỗ trợ.
- Cần quản lý lượng kết nối mới, all-port listening hoặc khả năng L4 chuyên biệt nếu loại listener/region hỗ trợ.

NLB có thể xử lý quy mô rất lớn theo tài liệu sản phẩm, nhưng số liệu quảng bá về concurrency hay bandwidth **không phải SLA hiệu năng cho mọi instance/workload**. Phải xem quota và đo tải trên mô hình thật.

### 5.2. Listener TCP, UDP và TCPSSL

| Listener | Chức năng | Ví dụ |
| --- | --- | --- |
| TCP | Cân bằng tải TCP ở lớp 4 | MQTT/TCP hoặc socket tùy chỉnh |
| UDP | Chuyển tiếp gói UDP theo tính năng được hỗ trợ | Game gateway hoặc telemetry UDP |
| TCPSSL | Offload TLS cho TCP phía frontend | Kết nối TCP có mã hóa client→NLB |

NLB TCPSSL **khác ALB HTTPS**: cả hai có thể xử lý TLS, nhưng NLB không tự đọc nội dung HTTP để định tuyến theo URI/cookie. Khi dùng TCPSSL offloading, đoạn **NLB→backend có thể là plaintext** theo cấu hình; yêu cầu mã hóa end-to-end phải được thiết kế riêng theo tính năng hỗ trợ.

### 5.3. Client IP Preservation và Proxy Protocol v2

Có ứng dụng cần IP client thật để ghi log hoặc áp dụng kiểm soát truy cập. IP mà backend thấy phụ thuộc vào listener, server group và đường mạng.

Theo tài liệu NLB:

- **Client IP Preservation** có thể giữ nguồn IP khi loại server group/đường đi được hỗ trợ.
- **Proxy Protocol v2** truyền thông tin về client khi trường hợp cấu hình yêu cầu, ví dụ với TCPSSL, IP-type target hoặc kết nối IPv6 client tới backend IPv4.
- Backend hoặc tầng proxy đứng trước backend phải **parse được Proxy Protocol v2**. Nếu không, header PROXY sẽ khiến ứng dụng hiểu sai dữ liệu và có thể hỏng kết nối.

Ví dụ:

~~~text
Client 198.51.100.42:43000
    -> NLB TCP listener
    -> Gateway TCP 10.20.30.11:1883

Backend muốn thấy IP thực:
- Sử dụng Client IP Preservation khi được hỗ trợ.
- Hoặc bật Proxy Protocol v2 nếu backend tương thích.
~~~

IP minh họa không phải địa chỉ hệ thống thật. Đừng bật Proxy Protocol chỉ để “tăng bảo mật” khi broker, database hoặc ứng dụng không hiểu loại header này.

### 5.4. IP-type backend không tự tạo mạng liên vùng

Nếu server group NLB sử dụng IP target ở mạng remote, vẫn phải có đường đi qua VPC, CEN/Transit Router, VPN hoặc Express Connect tương ứng. Xác minh route, return path, Security Group/firewall, khả năng health check, độ trễ và chi phí truyền data.

Một IP có thể được nhập vào trường target không chứng minh NLB có thể đến IP đó. Đối với workload nhiều region, cần xem loại backend remote IP và khả năng routing được dịch vụ chấp nhận.

## 6. CLB: hiểu đúng vai trò và lộ trình

**Classic Load Balancer** hỗ trợ listener **TCP, UDP, HTTP, HTTPS** và các tính năng cân bằng tải L4/L7 cơ bản. Nó có thể vẫn là thành phần hợp lệ trong hệ thống cũ đang vận hành ổn định, nhất là khi các ứng dụng trên ECS không cần routing HTTP nâng cao.

CLB đáng được đánh giá khi:

- Đang duy trì một hệ thống đã có CLB với monitoring, runbook và SLA phù hợp.
- Ứng dụng đơn giản, không có yêu cầu mới về L7, TCPSSL, cloud-native Ingress hoặc quy mô kết nối.
- Cần giữ nguyên tương thích trong thời gian lập kế hoạch di chuyển, benchmark và chấp thuận thay đổi.

Tuy nhiên, tài liệu Alibaba Cloud hiện hành khuyến nghị cân nhắc **ALB hoặc NLB** cho các tình huống đa AZ và yêu cầu tính năng/đàn hồi cao hơn. Một số chính sách mua CLB theo specification và billing cũng đã thay đổi. Không mặc định một CLB hiện có thể được mua mới với cùng điều khoản hoặc cấu hình.

### 6.1. CLB HTTP không tương đương ALB HTTP

CLB có L7 cơ bản, nhưng ALB cung cấp tính năng routing theo nội dung phong phú và tích hợp cloud-native chuyên biệt. Nếu cần rule HTTP header/cookie/query, WAF tích hợp hay Kubernetes Ingress hiện đại, xem tài liệu ALB edition thay vì giả định CLB đáp ứng.

### 6.2. Chọn phương án nâng cấp CLB theo nhu cầu

| Hệ thống hiện tại | Nhu cầu mới | Sản phẩm nên đánh giá |
| --- | --- | --- |
| CLB HTTPS cơ bản | Phân luồng theo hostname, path, rule HTTP phức tạp | ALB |
| CLB TCP | Nhiều kết nối đồng thời, TCPSSL hoặc backend IP | NLB |
| CLB UDP | Tăng đàn hồi, cần tính năng L4 mới | NLB |
| CLB ổn định, không phát sinh nhu cầu | Duy trì hoạt động và tiết kiệm thay đổi | Giữ CLB có kiểm soát, định kỳ rà soát |

Di chuyển CLB→ALB/NLB không chỉ là đổi tên. Listener, server group, DNS/IP, TLS, session, health check, log, quota và billing có thể khác đáng kể.

## 7. Bảng so sánh thực dụng

| Tiêu chí | CLB | ALB | NLB |
| --- | --- | --- | --- |
| Vai trò | Truyền thống L4 + L7 cơ bản | L7 HTTP nâng cao | L4 TCP/UDP đàn hồi |
| Listener chính | TCP/UDP/HTTP/HTTPS | HTTP/HTTPS/QUIC | TCP/UDP/TCPSSL |
| Routing theo Host/Path | Một số khả năng cơ bản | **Nổi bật** | Không dựa vào nội dung HTTP |
| Routing theo Header/Cookie/Query | Hạn chế hơn ALB | Theo edition | Không |
| Raw TCP tùy chỉnh | Có | Không phải mục tiêu | **Phù hợp** |
| UDP | Có | Không phải UDP listener tổng quát | **Phù hợp** |
| TLS offloading | HTTPS | HTTPS/QUIC theo tính năng | TCPSSL theo tính năng |
| Cloud-native HTTP Ingress | Hạn chế hơn | **Ưu tiên** | Phù hợp service L4, không thay L7 |
| IP backend liên mạng | Theo hỗ trợ CLB | Theo server group/remote IP | IP-type target theo hỗ trợ |
| Source IP ở backend | Theo listener và header | Theo proxy header HTTP | Preservation / Proxy Protocol v2 |
| Health check | Có | Có, nhiều lựa chọn L7 | TCP/HTTP/UDP theo group |
| HA/scale | Theo giới hạn CLB | Đàn hồi, đa AZ | Đàn hồi, đa AZ |
| Kiểm soát HTTP/WAF | Cơ bản | Có tích hợp/edition phù hợp | Cần lớp L7 khác khi muốn xử lý HTTP |
| Cân nhắc | Hệ thống hiện có | Web/API/HTTP routing | TCP/UDP/IoT/kết nối dài |

**Bảng dùng để định hướng**, không chứng nhận tính năng tại mọi region/edition. Khi quyết định thật, phải đối chiếu phiên bản dịch vụ và khả năng server group/attachment hiện hành.

## 8. Quy trình chọn sản phẩm

~~~mermaid
flowchart TD
    Start["Xác định protocol thực tế"] --> A{"Cần routing theo HTTP Host/Path/Header,\nWAF hoặc Ingress L7?"}
    A -->|Có| ALB["Đánh giá ALB và edition"]
    A -->|Không| B{"Cần TCP/UDP tùy chỉnh,\nkết nối lớn hoặc L4 đặc thù?"}
    B -->|Có| NLB["Đánh giá NLB listener/server group"]
    B -->|Không| C{"Đang duy trì CLB ổn định?"}
    C -->|Có| CLB["Giữ CLB có kế hoạch rà soát"]
    C -->|Không| Review["Làm rõ giao thức và các ràng buộc"]
    ALB --> Checks["Xác minh region, HA, TLS, DNS, quota, cost"]
    NLB --> Checks
    CLB --> Checks
    Review --> Checks
~~~

Câu hỏi cần trả lời trước khi tạo instance:

1. **Protocol:** HTTP(S), gRPC, QUIC, TCP hay UDP?
2. **Quy tắc routing:** Có cần host/path/header/cookie không?
3. **TLS:** Client→LB và LB→backend mã hóa thế nào?
4. **Backend:** ECS, ACK, Function Compute, IP on-premises hoặc loại target khác?
5. **Lưu lượng:** QPS, CPS, concurrent connections, throughput, số phiên dài?
6. **IP client:** Có cần X-Forwarded-For, Client IP Preservation hay Proxy Protocol?
7. **Endpoint:** Internet-facing, internal-facing, private DNS và nhiều AZ?
8. **Vận hành:** Monitoring, health check, chi phí, cách triển khai và rollback?

Không nên chọn NLB chỉ vì thấy con số concurrency quảng bá cao, hoặc chọn ALB vì tên “Application” có vẻ bao quát mọi ứng dụng.

## 9. DNS: hostname, CNAME và đường truy cập

Với ứng dụng thực tế, người dùng nên truy cập **tên miền thuộc quyền quản lý tổ chức**. DNS trả lời tên miền về endpoint LB, còn LB chọn backend theo listener/rule.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant D as DNS Resolver
    participant L as ALB / NLB
    participant B as Backend
    C->>D: Resolve api.example.com
    D-->>C: DNS response theo cấu hình
    C->>L: Kết nối tới endpoint
    L->>B: Forward theo listener và routing
    B-->>L: Response
    L-->>C: Response
~~~

### 9.1. ALB/NLB mới và CNAME

Theo tài liệu Alibaba Cloud được cập nhật trong năm 2026, **ALB/NLB mới có DNS name phục vụ làm CNAME target**, nhưng người dùng **không nên truy cập trực tiếp DNS name do dịch vụ cấp**. Truy cập trực tiếp có thể bị từ chối hoặc chuyển hướng tùy cơ chế bảo vệ.

Ví dụ bản ghi **minh họa**, cần thay target bằng giá trị Console:

~~~dns
api.example.com.   300   IN   CNAME   alb-xxxx.alb.aliyuncsslb.com.
tcp.example.com.   300   IN   CNAME   nlb-xxxx.nlb.aliyuncsslb.com.
~~~

Tên alb-xxxx và nlb-xxxx chỉ là placeholder. Một số DNS provider không hỗ trợ CNAME ở **zone apex** theo cách thông thường; cần kiểm tra alias/flattening khi muốn dùng domain gốc.

### 9.2. DNS công khai và DNS riêng

Website public có thể dùng Internet-facing ALB/NLB và public DNS. API dùng trong VPC nên cân nhắc internal-facing LB và private DNS/PrivateZone theo cấu hình mạng được hỗ trợ.

Một tên miền phân giải được ra IP private **không tự tạo route** giữa VPC, region hoặc on-premises. Cần có kết nối mạng, route, SG/ACL và backend đáp ứng.

### 9.3. TTL, cache và failover

**TTL** là thông tin cache DNS, không phải cam kết mọi client chuyển endpoint đúng tại thời điểm TTL kết thúc. Resolver, hệ điều hành và connection pool có thể lưu dữ liệu hoặc giữ phiên TCP lâu hơn.

Khi chuyển traffic CLB→ALB/NLB, cấu hình hostname mới trước, cân nhắc giảm TTL sớm, quan sát client còn đi đường cũ và giữ rollback. Không giả định thay CNAME sẽ chấm dứt ngay các phiên TCP cũ.

### 9.4. Host, SNI và chứng chỉ

Client HTTPS cần chứng chỉ hợp lệ cho **hostname mà nó truy cập**. Kiểm thử trực tiếp qua IP hoặc DNS name do LB cấp có thể không gửi đúng HTTP Host và TLS SNI; lỗi chứng chỉ/route lúc này chưa chứng minh backend hỏng. Hãy kiểm thử bằng custom domain đã cấu hình.

## 10. Health check, backend readiness và điều phối lỗi

Health check giúp xác định backend đang đủ điều kiện nhận traffic. Đây là kiểm tra trong phạm vi cấu hình, **không** bảo đảm ứng dụng đã vượt qua mọi phụ thuộc bên ngoài.

| Phương pháp | Kiểm tra | Điểm cần chú ý |
| --- | --- | --- |
| TCP | Port có phản hồi thiết lập kết nối | Ứng dụng có thể mở port nhưng logic nghiệp vụ đang lỗi |
| HTTP | Endpoint trả mã trạng thái hợp lệ | Host, path, method GET/HEAD, expected codes phải khớp |
| HTTPS | Endpoint với TLS theo hỗ trợ | Kiểm tra TLS và tương thích listener/server group |
| UDP | Probe theo cách sản phẩm hỗ trợ | UDP không có handshake như TCP, cần hiểu cách xác định healthy |

NLB có health check TCP, HTTP, UDP tùy cấu hình. ALB cung cấp cơ chế phù hợp với backend HTTP/HTTPS/gRPC hoặc TCP theo tính năng server group; CLB cũng có health check theo listener. Không tự suy ra cùng một phương pháp áp dụng được mọi loại backend.

### 10.1. Ví dụ readiness HTTP

~~~http
GET /health/ready HTTP/1.1
Host: api.example.com
~~~

Nếu service sẵn sàng, nó có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"ready"}
~~~

Nếu health check dùng HEAD nhưng backend chỉ hỗ trợ GET, hoặc server yêu cầu Host đúng mà probe không gửi, backend có thể bị đánh dấu Unhealthy. Cấu hình health check phải phản ánh cách server thực tế trả lời.

### 10.2. Liveness và readiness không giống nhau

- **Liveness:** tiến trình còn chạy.
- **Readiness:** instance đã sẵn sàng nhận request mới.
- **Dependency health:** database/cache/queue có đủ điều kiện phục vụ các thao tác cần thiết.

Kiểm tra quá nông có thể cho phép backend lỗi xử lý request. Kiểm tra quá sâu có thể khiến toàn bộ backend đồng loạt Unhealthy khi phụ thuộc chung gặp sự cố. Chọn probe theo nhu cầu sẵn sàng phục vụ và cân nhắc độ ổn định.

### 10.3. Connection draining và các phiên dài

Khi bảo trì hoặc scale-in, cần đánh giá **connection draining/graceful removal** theo khả năng sản phẩm. WebSocket, SSE, tệp lớn, TCP stream và phiên MQTT dài có thể cần timeout và quy trình đóng kết nối phù hợp.

Draining không bảo đảm mọi client giữ kết nối mãi mãi. Ứng dụng cần retry/backoff, idempotency hoặc reconnect khi được phép, tránh tạo retry storm làm quá tải backend còn lại.

### 10.4. Multi-AZ không đồng nghĩa multi-region

ALB và NLB được thiết kế hỗ trợ triển khai đa AZ theo region và điều kiện sản phẩm. Có backend ở hai AZ giúp chịu được lỗi của một vùng khả dụng khi health check/đường mạng chuyển traffic đúng. Nhưng **một instance đa AZ trong một region không tự là DR giữa nhiều region**.

Đối với NLB, không dùng một VIP của một AZ làm địa chỉ production rồi giả định đã nhận cơ chế zone failover từ DNS. Cần kiểm tra hostname/CNAME, cơ chế rút endpoint của AZ lỗi và hành vi DNS theo hướng dẫn sản phẩm.


## 11. Bảo mật trên cả frontend và backend

Load balancer là điểm tập trung lưu lượng, nên một rule sai có thể làm nhiều backend bị lộ cùng lúc. Thiết kế bảo mật phải trải từ client qua LB đến backend, cùng các dịch vụ được gọi phía sau.

### 11.1. Public LB và private backend

Một mô hình web thường gặp:

~~~mermaid
flowchart LR
    Internet["Internet"] --> LB["Public ALB, HTTPS :443"]
    LB --> APP1["Private ECS AZ-1 :8080"]
    LB --> APP2["Private ECS AZ-2 :8080"]
    APP1 --> DB["Private database"]
    APP2 --> DB
~~~

Backend ECS không cần EIP chỉ để nhận request từ LB. Security Group, network ACL, firewall hệ điều hành và route table phải cho phép **chỉ các luồng cần thiết**. Đừng mở port 8080 từ 0.0.0.0/0 vào backend vì thấy public ALB đang phục vụ Internet.

Nguồn của health check hoặc traffic forwarded có thể là IP LB/vSwitch hoặc dải nguồn cụ thể theo loại sản phẩm. Phải đọc tài liệu hiện hành và kiểm tra IP backend nhìn thấy, không tự đoán mọi health check dùng IP của trình duyệt.

### 11.2. ALB/WAF và NLB không cùng khả năng lọc HTTP

Với website/API, ALB cung cấp tích hợp hoặc edition WAF theo khả năng dịch vụ, cùng một số quy tắc truy cập L7. WAF là lớp bảo vệ bổ sung, **không** thay thế authentication, authorization, kiểm tra dữ liệu đầu vào và cập nhật bản vá ứng dụng.

NLB chủ yếu xử lý L4. Nếu cần lọc yêu cầu theo URL/cookie, kiểm tra payload HTTP, áp dụng chính sách HTTP-level hoặc routing theo tenant, cần có lớp L7 tương ứng hoặc chọn ALB.

### 11.3. Địa chỉ IP nguồn không luôn đến backend như dự đoán

Với ALB hoặc CLB listener HTTP, địa chỉ client có thể được chuyển qua **X-Forwarded-For** hoặc header liên quan theo cấu hình. Backend cần có **trusted proxy configuration**, vì client có thể tự gửi một header X-Forwarded-For giả.

Với NLB, vấn đề thường là Client IP Preservation hoặc Proxy Protocol. Phân biệt **IP nguồn ở tầng mạng** với **IP được truyền trong header/gói protocol**. Chỉ dựa vào một giá trị client tự kiểm soát để cấp đặc quyền là rủi ro bảo mật.

### 11.4. TLS end-to-end phải được vẽ theo từng chặng

~~~text
Client -- TLS --> ALB/NLB -- TLS hoặc plaintext tùy cấu hình --> Backend
~~~

Frontend HTTPS/TCPSSL không tự động đồng nghĩa TLS đến backend. Cần xác minh listener protocol, chứng chỉ, security policy, TLS version, backend protocol, trust chain, SNI và yêu cầu compliance. Nếu tổ chức cần mTLS, xác minh hỗ trợ thực tế và có thể triển khai thêm lớp xác thực phù hợp.

### 11.5. Quyền RAM và quy trình thay đổi

Người quản trị phải có quyền RAM phù hợp để xem/tạo/sửa LB, server group, listener, certificate, DNS và các rule liên quan. Không dùng AccessKey của chủ tài khoản Alibaba Cloud trong CI/CD. Các thay đổi ở LB có thể tác động toàn bộ request; nên đi qua review, audit, IaC phù hợp và kế hoạch rollback.

## 12. Đánh giá hiệu năng với chỉ số đúng

Không dùng một con số QPS quảng bá để kết luận tất cả workload sẽ chạy tốt. Hãy xác định tải thực tế theo giao thức.

| Chỉ số | Ý nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| **QPS/RPS** | Request HTTP mỗi giây | Website/API, ALB hoặc CLB HTTP |
| **CPS** | Kết nối TCP mới mỗi giây | NLB, hệ thống client mở/ngắt liên tục |
| **Concurrent connections** | Kết nối đang mở đồng thời | IoT, MQTT, WebSocket, TCP stream |
| **Throughput/Bandwidth** | Lượng dữ liệu truyền mỗi giây | Video/audio, upload/download, payload lớn |
| **Latency p50/p95/p99** | Thời gian hoàn tất request ở các phân vị | Chất lượng API, độ trễ nhạy cảm |
| **TLS handshakes** | Khối lượng thiết lập phiên TLS | HTTPS, TCPSSL, nhiều kết nối ngắn |
| **Rule evaluations** | Công việc xử lý các quy tắc forwarding | ALB routing phức tạp; có thể ảnh hưởng LCU |

Ví dụ:

- Một web API xử lý **10.000 request/giây** qua HTTP keep-alive nhưng chỉ tạo 1.000 kết nối mới/giây: QPS cao hơn CPS nhiều.
- Một hệ thống có **500.000 thiết bị giữ TCP lâu** nhưng mỗi phút gửi ít bản tin: số kết nối đồng thời là yếu tố quan trọng, không thể chỉ xem RPS.
- Một dịch vụ truyền tệp có ít client nhưng tệp lớn: throughput có thể quyết định cấu hình hơn số request.

Những con số trên dùng để so sánh kiểu tải, **không phải benchmark hay SLA** của bất kỳ loại LB nào. Cần đo từ dữ liệu thật và xem quotas/giới hạn region.

### 12.1. LB không thay được capacity backend

Có thể mở rộng LB để nhận nhiều request hơn nhưng các ECS hoặc database vẫn là điểm nghẽn. Phải xem CPU, RAM, thread pool, database connection pool, autoscaling, giới hạn cổng và tình trạng backend.

Một thuật toán round-robin có thể chia đều số request nhưng không chia đều tài nguyên tiêu thụ nếu request nặng nhẹ khác nhau. Hãy chọn thuật toán theo workload và khả năng hỗ trợ server group, có thể cân nhắc weighted least connections hoặc hashing khi phù hợp.

### 12.2. Sticky session có thực sự cần?

Nếu ứng dụng lưu session trong bộ nhớ từng ECS và kỳ vọng user luôn vào một ECS, cân bằng tải có thể cần session persistence. Nhưng sticky session khiến việc scale hoặc failover khó hơn. Nếu có thể, nên quản lý trạng thái phiên qua cơ chế chung hoặc thiết kế stateless. Khi không thể, kiểm tra session persistence hỗ trợ theo listener/edition và test khi một backend lỗi.

## 13. Chi phí: instance, LCU, Internet và dịch vụ đi kèm

Tổng chi phí không chỉ là số LB. Với ALB/NLB theo cơ chế thanh toán hiện hành, cần xem:

1. **Instance fee** theo thời gian hoặc hình thức gói áp dụng.
2. **LCU fee** theo mức sử dụng tài nguyên cân bằng tải.
3. **Internet data transfer** khi load balancer có public access qua EIP hoặc phương thức Internet được hỗ trợ.
4. **Chi phí đi kèm** như WAF, log, chứng chỉ trả phí nếu có, DNS, backend ECS, NAT, CEN và truyền dữ liệu giữa các mạng.

**Load Balancer Capacity Unit (LCU)** là đơn vị định lượng mức tải. Các metric để quy đổi LCU **khác nhau giữa ALB, NLB và CLB**, và có thể khác theo loại protocol. Vì vậy không lấy công thức LCU cho NLB TCP áp cho ALB HTTPS. Nhiều dịch vụ tính LCU theo mức sử dụng cao nhất giữa các nhóm chỉ số tương ứng trong một kỳ, nhưng phải dùng công thức chính thức của đúng loại LB và cơ chế tính phí.

### 13.1. Bảng dự toán mẫu

| Hạng mục | Dữ liệu cần thu thập | Nơi kiểm tra |
| --- | --- | --- |
| Số instance và thời gian chạy | Instance-hours | Billing/Console |
| LCU | CPS, concurrent connections, throughput hoặc rule evaluations theo sản phẩm | Monitoring/LCU calculator |
| EIP/Internet transfer | GB inbound/outbound theo mô hình tính phí áp dụng | EIP và Billing |
| WAF/TLS | Edition, tính năng, khối lượng SSL offloading | Product/billing docs |
| Logs | Dung lượng, retention, truy vấn | Logging service |
| Backend | ECS/ACK/Function Compute/RDS và storage | Billing theo tài nguyên |

Không kết luận **NLB rẻ hơn ALB** hoặc ngược lại khi chưa so trên cùng workload và tính năng. Một lớp reverse proxy tự vận hành có thể giảm phí một dịch vụ nhưng tăng chi phí ECS và vận hành. Đưa chi phí đó vào quyết định.

### 13.2. Các tác động gián tiếp

- Ghi log quá chi tiết gây tăng chi phí lưu trữ.
- TLS handshakes hoặc kết nối mới tăng đột biến có thể nâng LCU.
- Public egress và đường đi qua NAT/CEN có thể tạo hóa đơn ngoài LB.
- Multi-AZ còn phụ thuộc traffic giữa các AZ và cấu trúc backend.
- Tạo nhiều instance tạm trong sandbox mà quên xóa có thể gây phí kéo dài.

Giá, quota, billing option và resource plan thay đổi theo thời điểm/region. Kiểm tra **buy page/Billing** trước khi cam kết ngân sách, không dùng một đơn giá tĩnh trong bài học.

## 14. Case study 1: website thương mại điện tử

**Yêu cầu:** Website shop.example.com dùng HTTPS; đường /api/* phải đến nhóm API, /web/* đến frontend, quản lý certificate tập trung, redirect HTTP→HTTPS, health check readiness, triển khai hai AZ.

**Đề xuất: ALB.** Nhu cầu L7 dựa trên Host/Path là tiêu chí quyết định.

~~~mermaid
flowchart TD
    C["Browser"] --> DNS["DNS shop.example.com"]
    DNS --> ALB["Public ALB HTTPS :443"]
    ALB -->|"/api/*"| API["API server group"]
    ALB -->|"/web/*"| WEB["Web server group"]
    API --> A1["API ECS AZ-1"]
    API --> A2["API ECS AZ-2"]
    WEB --> W1["Web ECS AZ-1"]
    WEB --> W2["Web ECS AZ-2"]
    A1 --> DB["Private database"]
    A2 --> DB
~~~

Ví dụ **mô tả yêu cầu**, không phải YAML đầu vào trực tiếp của Alibaba Cloud:

~~~yaml
load_balancer:
  product: ALB
  network_type: internet-facing
  domain: shop.example.com
  zones: [az-a, az-b]
  listener:
    protocol: HTTPS
    port: 443
    certificate_ref: company-cert
  rules:
    - path: /api/*
      server_group: api-backends
    - path: /web/*
      server_group: web-backends
  health_check:
    protocol: HTTP
    path: /health/ready
    expected_status: 200
~~~

Nếu chọn NLB TCP/443, website vẫn có thể chạy khi backend là một proxy HTTP tự quản lý. Nhưng bản thân NLB không có rule /api và /web; kiến trúc sẽ phải vận hành thêm một lớp L7. Vì vậy ALB thường phù hợp hơn cho yêu cầu này.

**Cần kiểm tra:** ALB edition, khả năng xử lý Host/Path, backend HTTPS nếu yêu cầu, nguồn health check, vSwitch IP, custom CNAME, TLS certificate và chi phí LCU.

## 15. Case study 2: MQTT/IoT và UDP telemetry

**Yêu cầu:** Nhiều thiết bị giữ kết nối TCP dài tới gateway MQTT, có thể đồng thời có luồng UDP telemetry. Hệ thống cần nhiều backend, kiểm tra healthy, bảo vệ TLS và ghi nhận IP nguồn.

**Đề xuất: NLB** với listener TCP/TCPSSL hoặc UDP phù hợp protocol thực tế.

~~~mermaid
flowchart LR
    IoT["Thiết bị IoT"] --> DNS["iot.example.com"]
    DNS --> NLB["NLB L4 TCP/TCPSSL/UDP"]
    NLB --> SG["Gateway server group"]
    SG --> A["Gateway AZ-1"]
    SG --> B["Gateway AZ-2"]
    A --> P["Message processing"]
    B --> P
~~~

Khi thiết kế, phải xem:

- **Protocol:** MQTT thông thường sử dụng TCP; MQTTS là MQTT được bảo vệ bằng TLS. UDP telemetry là protocol riêng, không phải MQTT/TCP.
- **Connection duration:** phiên dài, timeout, reconnect/backoff, yêu cầu sticky session.
- **Health check:** TCP port mở có đủ phản ánh gateway còn phục vụ được không, hay cần endpoint HTTP readiness?
- **Client IP:** preservation hoặc Proxy Protocol v2, backend có parse được header không?
- **TLS:** vị trí kết thúc mã hóa và yêu cầu end-to-end.
- **Security:** xác thực thiết bị, cho phép đúng nguồn/cổng, chống lạm dụng.
- **Chi phí:** CPS, concurrent connections, throughput và traffic public.

ALB không thích hợp cho UDP tùy ý hoặc TCP binary protocol không phải HTTP. Nếu thiết bị thực tế dùng API HTTPS thay vì MQTT/TCP, có thể đánh giá ALB dựa trên giao thức mới.

## 16. Case study 3: giữ CLB hay nâng cấp?

Một hệ thống ERP chạy trên ba ECS đã dùng **CLB HTTPS** nhiều năm. Website không có routing phức tạp; hệ thống hiện ổn định nhưng cần tăng số người truy cập trong tương lai.

| Câu hỏi | Hành động đề xuất |
| --- | --- |
| Đang có nút thắt CPS/QPS/HA hay feature không? | Đo baseline trước, không kết luận từ cảm nhận |
| Cần routing HTTP nâng cao, Ingress/WAF? | Đánh giá ALB, edition và phụ thuộc |
| Chủ yếu là TCP/UDP và cần scale mạnh? | Đánh giá NLB |
| CLB vẫn đáp ứng đầy đủ? | Có thể giữ CLB có kiểm soát trong thời gian chuẩn bị |
| Có kế hoạch thay đổi với rollback? | Chỉ cutover khi kiểm thử giao thức và ứng dụng đạt yêu cầu |

Giữ CLB hợp lệ không có nghĩa bỏ qua đánh giá vòng đời sản phẩm. Tổ chức cần theo dõi khả năng mua mới, chính sách billing, sự khác biệt HA và tính năng của CLB hiện hành.

## 17. Thực hành cấu hình ALB/NLB trong sandbox

**Điều kiện:** Có môi trường Alibaba Cloud được phép dùng, VPC/vSwitch phù hợp, backend thử nghiệm và ngân sách cho LB/EIP. Có thể thay thực hành thật bằng sơ đồ và mô phỏng nếu không có quyền tạo tài nguyên.

### Phần A — ALB HTTPS theo path

1. Chuẩn bị hai server group **api-backends** và **web-backends**, mỗi nhóm có backend hợp lệ.
2. Tạo ALB Internet-facing hoặc internal-facing theo bài toán; chọn ít nhất hai AZ nếu region hỗ trợ/yêu cầu và chuẩn bị vSwitch phù hợp.
3. Tạo listener HTTPS/443, gắn chứng chỉ cho domain thử nghiệm.
4. Tạo rule cho **/api/** và **/web/**; thiết lập default rule theo ý định thiết kế.
5. Cấu hình health check đúng method, path, Host và mã phản hồi.
6. Cấu hình **custom domain CNAME tới DNS name ALB**.
7. Kiểm tra đường tới mỗi server group, backend healthy, status HTTP/TLS, latency và negative test.
8. Ghi chi phí tạm tính, xóa tài nguyên test khi không còn dùng.

Ví dụ kiểm thử tại môi trường đã cấu hình DNS thật:

~~~bash
dig api.example.com
curl --connect-timeout 5 -i https://api.example.com/api/health
curl --connect-timeout 5 -i https://api.example.com/web/index.html
~~~

Không dùng tùy chọn bỏ xác minh TLS để gọi kết quả “thành công bảo mật”. Nếu hostname và chứng chỉ chưa phù hợp, cần cấu hình lại đúng.

### Phần B — NLB TCP cho gateway

1. Chuẩn bị hai TCP backend có khả năng nhận kết nối và trả lời bằng protocol thử nghiệm.
2. Tạo NLB với listener TCP ở port phù hợp, liên kết server group.
3. Chọn health check TCP hoặc HTTP theo khả năng backend, xác nhận backend đều Healthy.
4. Tạo custom domain CNAME theo hướng dẫn NLB.
5. Kiểm tra đường TCP từ client được phép và quan sát load distribution.
6. Nếu cần IP client, xem cấu hình preservation/Proxy Protocol và thử nghiệm backend compatibility trước khi bật.
7. Trong sandbox, mô phỏng một backend lỗi bằng cách thay trạng thái readiness hoặc dừng server theo phê duyệt; theo dõi health và phiên mới.
8. Xem concurrent connections, CPS, throughput và chi phí dự kiến.

Ví dụ:

~~~bash
nslookup tcp.example.com
nc -vz -w 3 tcp.example.com 1883
~~~

TCP connect thành công mới chỉ chứng minh khả năng thiết lập kết nối. Nó không chứng minh MQTT authentication, xử lý payload hay TLS đã đúng.

### Phần C — Ma trận kiểm thử

| Test | ALB | NLB |
| --- | --- | --- |
| Client đi đúng hostname | CNAME/TLS hợp lệ | CNAME và cổng TCP hợp lệ |
| Backend khỏe | Readiness trả mã đúng | TCP/HTTP check phù hợp |
| Routing | /api và /web vào đúng nhóm | Kết nối phân phối tới gateway |
| Negative test | Path/Host không hợp lệ không vào nhầm nhóm | Cổng không mở không nhận kết nối |
| Backend lỗi | Request mới chuyển tới backend khỏe | Session mới không vào backend lỗi sau phát hiện |
| Giới hạn security | Backend không lộ port public không cần thiết | IP client/Proxy Protocol đúng theo thiết kế |
| Quan sát | HTTP status/latency/healthy count | CPS/connections/throughput/healthy count |
| Chi phí | Instance/LCU/EIP | Instance/LCU/EIP |

## 18. Di chuyển CLB sang ALB hoặc NLB

Chuyển đổi sản phẩm làm thay đổi **endpoint và cách vận hành** ngay cả khi backend không đổi. Vì vậy cần thiết kế cutover DNS/traffic và rollback.

1. **Kiểm kê CLB:** listener, port, protocol, source IP, backend, health check, certificate, cookie/session persistence, SG/ACL, DNS/IP, metrics và giá.
2. **Chọn đích:** CLB HTTP/HTTPS cần L7 phong phú → ALB; CLB TCP/UDP cần scale/feature mới → NLB.
3. **So sánh hành vi:** header, TLS, backend encryption, source IP, Proxy Protocol, health check, listener timeout, sticky session, connection draining.
4. **Tạo LB mới song song:** dựng listener và server group, kiểm tra quota/edition/region.
5. **Test ứng dụng:** HTTP status và Host/Path, login, cookie, gRPC/WebSocket nếu dùng; TCP protocol, UDP, reconnect và TLS nếu dùng.
6. **Đo trước/sau:** QPS/CPS, concurrent connections, bandwidth, latency, 4xx/5xx, healthy hosts và LCU.
7. **Cutover DNS:** dùng hostname tổ chức; giảm TTL theo quy trình trước khi đổi, quan sát client cache và giữ phương án route về CLB.
8. **Theo dõi đủ thời gian:** bao gồm phiên dài, giờ cao điểm và ít nhất một vòng deploy/health transition cần thiết.
9. **Ngừng CLB cũ khi được phê duyệt:** cập nhật IaC, runbook và Billing sau khi xác nhận ổn định.

Các lỗi dễ gặp:

- Backend nhận **X-Forwarded-For** hoặc **Host/X-Forwarded-Proto** khác kỳ vọng.
- Health check nguồn hoặc method khác khiến tất cả backend Unhealthy.
- Frontend TLS đúng nhưng backend protocol HTTP/HTTPS không tương thích.
- NLB TCPSSL bật Proxy Protocol nhưng server không hiểu header.
- NLB DNS name được dùng trực tiếp thay vì hostname CNAME riêng.
- Sticky session hoặc timeout đổi làm mất phiên.
- CNAME thay rồi nhưng một số client vẫn giữ TCP connection cũ.
- Chi phí instance/LCU/EIP cao hơn dự báo.

**Cutover DNS thành công chưa chứng minh migration hoàn tất.** Cần kiểm tra hành vi khi mất một AZ, khi backend unhealthy và khi traffic tăng đột biến.

## 19. Troubleshooting: nhận diện lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| DNS không phân giải | Thiếu/sai CNAME, sai zone, cache chưa cập nhật | Dig/nslookup, authoritative DNS, TTL |
| Truy cập DNS name ALB/NLB cấp sẵn gặp 403/redirect | Endpoint cấp sẵn không dành cho truy cập trực tiếp với instance mới | Dùng custom domain CNAME |
| HTTPS certificate mismatch | Host/SNI/chứng chỉ khác nhau | Kiểm tra DNS, certificate và listener |
| ALB trả 404 | Không khớp path/host hoặc default rule | Đối chiếu URI, Host, priority và rule |
| ALB trả 502 | Backend protocol mismatch, backend lỗi, TLS hoặc timeout | Test trực tiếp backend, log và protocol |
| ALB trả 503 hoặc backend Unhealthy | Không có backend đủ điều kiện hoặc health check sai | Xem health check method/path/port/status |
| NLB TCP connect nhưng protocol lỗi | TCPSSL/backend mode sai, Proxy Protocol không tương thích | Đối chiếu listener/backend và header PROXY |
| UDP mất gói | Route/ACL/port, backend không lắng nghe hoặc quy tắc probe sai | Kiểm thử đúng UDP payload và log |
| Chỉ một AZ không hoạt động | VSwitch/IP capacity, SG, route, backend health | So sánh cấu hình từng AZ |
| Backend log IP của LB thay vì client | Preservation/XFF/Proxy Protocol chưa cấu hình phù hợp | Kiểm tra loại listener/server group |
| Chuyển DNS nhưng client còn vào CLB cũ | DNS cache hoặc giữ kết nối cũ | Theo dõi TTL, resolver và connection pool |
| Chi phí tăng | LCU, lượng data, EIP, WAF/log hoặc traffic vòng | Đối chiếu Billing theo giờ và metrics |

**Phân biệt lớp lỗi:** DNS error xảy ra trước khi thiết lập kết nối; TCP timeout khác TLS handshake; HTTP 401/403 của ứng dụng có thể xảy ra khi LB hoạt động tốt. Không quy mọi 403 cho ALB hoặc mọi 502 cho sự cố mạng.

## 20. Bài tập chọn sản phẩm

### Bài 1 — Multi-service HTTPS

Một ứng dụng cần /v1/* chuyển tới phiên bản cũ, /v2/* tới nhóm API mới; dùng HTTPS chung domain và nhiều AZ.

**Gợi ý:** ALB. Cần chọn edition hỗ trợ path routing, cấu hình đúng listener, rule, default action, certificate, CNAME và health check.

### Bài 2 — UDP telemetry

Hàng nghìn gateway gửi datagram UDP qua Internet, cần server group đa AZ, không sử dụng HTTP.

**Gợi ý:** NLB UDP. Kiểm tra loại backend, health check UDP, Security Group/ACL, reliability của giao thức và giám sát throughput.

### Bài 3 — CLB cũ vẫn ổn định

Hệ thống ERP đang dùng CLB HTTPS, không có yêu cầu routing nâng cao và chưa đo được tải.

**Gợi ý:** Tiếp tục vận hành có kiểm soát, thu thập baseline và lập kế hoạch so sánh ALB. Không di chuyển ngay khi chưa có dữ liệu và rollback.

### Bài 4 — Healthy nhưng API trả lỗi

NLB TCP health check thành công nhưng ứng dụng trả lỗi nghiệp vụ do database không kết nối được.

**Gợi ý:** TCP health chỉ kiểm tra port/khả năng thiết lập kết nối. Đánh giá HTTP readiness nếu gateway hỗ trợ, nhưng tránh để phụ thuộc chung khiến tất cả backend đồng loạt bị loại không kiểm soát.

### Bài 5 — Mất client IP sau chuyển TCPSSL

Backend chỉ thấy địa chỉ của load balancer và cần log nguồn thật.

**Gợi ý:** Xem tài liệu NLB về Proxy Protocol v2/Client IP Preservation theo listener và server group. Không bật Proxy Protocol nếu backend không parse được.

### Bài 6 — Hai giao thức khác nhau

Doanh nghiệp có website HTTPS cần WAF và broker MQTT/TCP phục vụ rất nhiều thiết bị.

**Gợi ý:** Cân nhắc **ALB cho website** và **NLB cho MQTT**, mỗi loại một mục tiêu. Đánh giá chi phí riêng của hai instance cùng các kênh log và vận hành.

## 21. Checklist trước khi triển khai production

- [ ] Đã xác định protocol thực tế và yêu cầu routing L4/L7.
- [ ] Đã chọn sản phẩm dựa trên chức năng và kiểm tra edition/region.
- [ ] Đã đối chiếu listener với backend protocol và target type.
- [ ] Đã xác định vị trí TLS termination, chứng chỉ, SNI và backend encryption.
- [ ] Đã cấu hình hostname của tổ chức và CNAME đúng theo quy định sản phẩm.
- [ ] Đã kiểm tra network type public/private và đường kết nối qua VPC.
- [ ] Đã có multi-AZ phù hợp và đủ backend khỏe ở các AZ.
- [ ] Health check có ý nghĩa, đúng method, path, Host và expected status.
- [ ] Backend được giới hạn SG/ACL/firewall, không phơi cổng public không cần thiết.
- [ ] Đã xử lý client IP và trusted headers/Proxy Protocol theo loại listener.
- [ ] Đã định nghĩa timeout, draining, session persistence và reconnect.
- [ ] Đã thử cả positive/negative cases và backend/zone failure.
- [ ] Đã có dashboard latency, errors, backend health, QPS/CPS/throughput.
- [ ] Đã tính instance + LCU + Internet transfer + log/WAF và có cảnh báo chi phí.
- [ ] Đã lưu IaC/runbook, người chịu trách nhiệm, kế hoạch cutover và rollback.

Để chọn đúng, hãy bắt đầu từ **giao thức và yêu cầu định tuyến của ứng dụng**, rồi xác minh backend, bảo mật, khả năng mở rộng, DNS và chi phí. **ALB** thường là lựa chọn chính cho HTTP/HTTPS với routing theo nội dung; **NLB** nổi bật cho TCP/UDP và kết nối quy mô lớn; **CLB** cần được cân nhắc theo khả năng tương thích và lộ trình hệ thống hiện có.

## 22. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud dưới đây dùng để kiểm tra tính năng, phiên bản, giới hạn và giá tại thời điểm triển khai:

1. [Server Load Balancer product family overview](https://www.alibabacloud.com/help/en/slb/product-overview/slb-overview) — định vị CLB, ALB và NLB.
2. [What is Application Load Balancer?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb) — use case HTTP/HTTPS/QUIC và cloud-native.
3. [ALB Edition Feature Comparison](https://www.alibabacloud.com/help/en/slb/application-load-balancer/functional-characteristics) — các tính năng theo edition.
4. [Create and manage ALB listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners) — listener và protocol.
5. [ALB server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — backend protocol và health checks.
6. [What is Network Load Balancer?](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/what-is-nlb/) — listener và backend.
7. [NLB versus CLB features](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/functions-and-features/) — so sánh L4.
8. [CLB listeners](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/listener-overview/) — TCP, UDP, HTTP, HTTPS.
9. [Configure CNAME for ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb) và [NLB instance DNS](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-instance/) — thiết kế tên miền.
10. [NLB health checks](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/) — TCP/HTTP/UDP checks.
11. [Client IP through NLB](https://www.alibabacloud.com/help/en/slb/network-load-balancer/use-cases/obtain-client-ip-addresses) — IP preservation và Proxy Protocol.
12. [ALB billing](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules) và [NLB billing](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/nlb-billable-items) — đơn vị tính phí.

Các liên kết mô tả sản phẩm ở thời điểm công bố. Khi đưa hệ thống thực lên Alibaba Cloud, phải xác nhận lại tính năng được hỗ trợ trong **region, edition và tài khoản** đang sử dụng, cùng bảng giá và quota mới nhất.
