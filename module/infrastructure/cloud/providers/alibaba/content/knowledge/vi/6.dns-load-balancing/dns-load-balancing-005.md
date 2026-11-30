# Listener, backend server group và health check trên Alibaba Cloud

## Mục tiêu học tập

Sau khi hoàn thành bài học này, người học có thể:

1. Giải thích vai trò riêng của **listener**, **backend server group** và **health check** trong kiến trúc cân bằng tải của Alibaba Cloud.
2. Phân biệt **Application Load Balancer (ALB)**, **Network Load Balancer (NLB)** và **Classic Load Balancer (CLB)** để chọn sản phẩm theo giao thức ứng dụng.
3. Thiết kế đường đi từ **DNS → listener → forwarding rule → server group → backend**, kể cả HTTPS, TLS ở backend và các ứng dụng chạy nhiều Availability Zone (AZ).
4. Lựa chọn backend type, port, trọng số, thuật toán phân phối, phương án thêm/bớt backend và connection draining phù hợp.
5. Cấu hình health check theo protocol, path, Host header, port, status code, interval, timeout và các ngưỡng healthy/unhealthy.
6. Hiểu giới hạn của health check, đặc biệt khi toàn bộ backend báo unhealthy, và chẩn đoán các lỗi 4xx/5xx, timeout, cấu hình mạng hoặc ứng dụng.
7. Xây dựng một bài thực hành triển khai, giám sát và kiểm soát chi phí cho API trên ECS hoặc ACK, đồng thời liên hệ đến tích hợp serverless khi phù hợp.

## 1. Vị trí của ba thành phần trong kiến trúc

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học triển khai ứng dụng lên ECS, container hoặc serverless, bảo vệ bằng VPC/RAM và giám sát vận hành. Khi có nhiều bản sao ứng dụng, người dùng không nên tự chọn từng máy chủ để gửi request. Một load balancer nhận traffic ở một địa chỉ ổn định và chuyển tiếp tới các backend đủ điều kiện.

Hình dung một cửa hàng trực tuyến có hai ECS chạy dịch vụ checkout, một máy ở AZ A và một máy ở AZ B:

~~~mermaid
flowchart LR
    U["Người dùng Internet"] --> DNS["DNS: api.shop.example.com"]
    DNS --> ALB["ALB Internet-facing"]
    ALB --> L80["HTTP listener :80"]
    L80 -- "Redirect HTTPS" --> L443["HTTPS listener :443 + certificate"]
    ALB --> L443
    L443 --> RULE["Forwarding rule: host/path"]
    RULE --> GROUP["Server group: sg-checkout"]
    GROUP --> ECS1["ECS-A 10.64.16.10:8080"]
    GROUP --> ECS2["ECS-B 10.64.17.10:8080"]
    GROUP -. "Health checks" .-> ECS1
    GROUP -. "Health checks" .-> ECS2
~~~

**Listener** quyết định load balancer nhận loại traffic nào ở cổng nào. **Server group** xác định tập backend và thuật toán phân phối. **Health check** liên tục đánh giá backend có đủ điều kiện nhận kết nối/yêu cầu mới hay không. Trong ALB, **forwarding rule** là lớp quyết định request sẽ tới group nào theo domain/path hoặc điều kiện khác.

Phân biệt:

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **DNS record** | Tên miền khách hàng được phân giải tới endpoint nào? | api.shop.example.com → CNAME của ALB |
| **Load balancer instance** | Dịch vụ nhận traffic chạy ở VPC/Region/AZ nào? | ALB Internet-facing, hai AZ |
| **Listener** | Nhận protocol/cổng nào và thực hiện TLS/redirect ra sao? | HTTPS cổng 443, chứng chỉ hợp lệ |
| **Forwarding rule** | Request phù hợp điều kiện nào và dùng backend group nào? | Host api.shop.example.com, path /orders |
| **Server group** | Backend nào tham gia, port, trọng số và thuật toán nào? | ECS-A và ECS-B trên 8080, weight 100 |
| **Health check** | Backend có sẵn sàng phục vụ không? | GET /actuator/health/readiness trả HTTP 200 |
| **VPC/security group** | Lưu lượng nào thực sự được phép đi từ LB đến backend? | Chỉ mở port ứng dụng từ nguồn LB hợp lệ |

**Điểm quan trọng:** DNS trả về địa chỉ của **load balancer** chứ không phải danh sách backend phải tự failover. Health check cũng không thay DNS: nó xử lý lựa chọn backend **sau** khi traffic đã đến load balancer.

## 2. Chọn đúng ALB, NLB hay CLB

Alibaba Cloud cung cấp nhiều loại Server Load Balancer, mỗi loại có giới hạn, giao thức và mô hình health check khác nhau.

| Khía cạnh | **ALB** | **NLB** | **CLB** |
| --- | --- | --- | --- |
| Tầng xử lý chính | Layer 7, hiểu HTTP request | Layer 4, xử lý kết nối TCP/UDP | Sản phẩm truyền thống hỗ trợ cả Layer 4 và Layer 7 |
| Listener tiêu biểu | HTTP, HTTPS, QUIC theo edition | TCP, UDP, TCPSSL | TCP, UDP, HTTP, HTTPS |
| Quy tắc nâng cao | Domain, path, header, query/method theo phiên bản, redirect/rewrite | Chủ yếu dựa trên kết nối/cổng | Một số kiểu HTTP/HTTPS host/path, vServer group |
| Backend group | Server, IP, Function Compute; một số edition có loại mở rộng | Server hoặc IP | Default, vServer, primary/secondary |
| Health check đặt chủ yếu ở | Server group hoặc health-check template | Server group | Listener/forwarding rule và nhóm backend liên quan |
| Trường hợp sử dụng | Website, REST API, HTTP/2, HTTPS, gRPC theo điều kiện | TCP service, UDP, throughput lớn, bảo toàn đặc tính kết nối | Hệ thống đang sử dụng CLB hoặc cần các tính năng tương thích hiện hữu |

Các lựa chọn theo edition có thể thay đổi. Ví dụ ALB Standard/WAF-enabled có khả năng health check HTTPS, trong khi ALB Basic không hỗ trợ HTTPS health check; ALB Extensible có giới hạn riêng. Trước khi triển khai, kiểm tra **edition, Region, protocol và backend group type** trên tài liệu sản phẩm tương ứng.

**Ví dụ chọn dịch vụ:**

- API Spring Boot dùng HTTPS, định tuyến **/orders** và **/catalog** tới hai nhóm backend → thường chọn **ALB**.
- TCP service riêng, không cần đọc HTTP path hoặc headers → xem xét **NLB**.
- Dịch vụ nội bộ đang dùng CLB với listener và vServer group đã ổn định → có thể tiếp tục theo cấu hình CLB; không áp quy tắc ALB vào CLB.

## 3. Listener: điểm vào và giao thức phía client

### 3.1. Listener là gì?

Listener gắn với một instance load balancer và nhận kết nối tới **protocol + port** định nghĩa. Nó có thể dùng chứng chỉ TLS, chính sách bảo mật, timeout và các quy tắc chuyển tiếp/redirect theo sản phẩm.

Ví dụ một ALB phục vụ ứng dụng shop:

| Listener | Client → ALB | Hành động | Backend sau listener |
| --- | --- | --- | --- |
| HTTP :80 | HTTP cleartext | Redirect 301/302 về HTTPS :443 | Thông thường không gửi business request về backend |
| HTTPS :443 | TLS/HTTPS | Kiểm tra Host và path rồi forward | sg-checkout hoặc sg-catalog |
| HTTPS :8443 (nếu cần) | TLS/HTTPS trên cổng khác | API riêng theo rule | sg-admin được kiểm soát truy cập |

**Listener port và backend port là hai khái niệm khác nhau.** Listener nhận HTTPS ở **443**, nhưng server group có thể dùng HTTP ở **8080** hoặc HTTPS ở **8443** nếu cấu hình sản phẩm và backend hỗ trợ. Không giả định hai cổng phải giống nhau.

### 3.2. HTTPS termination và kết nối backend

Khi HTTPS listener kết thúc TLS tại ALB:

1. Client kết nối **TLS đến ALB**, kiểm tra chứng chỉ của tên miền.
2. ALB giải mã HTTP request để áp dụng forwarding rule.
3. ALB mở hoặc tái sử dụng kết nối đến backend theo **backend protocol** trong server group.
4. Backend trả response; ALB chuyển về client trên kết nối HTTPS phía trước.

Nếu backend protocol là **HTTP**, chặng ALB → backend không mã hóa bằng TLS dù chặng client → ALB là HTTPS. Nếu cần **end-to-end HTTPS**, chọn backend protocol HTTPS và cấu hình TLS trên backend, trong phạm vi ALB edition hỗ trợ. **ALB Basic Edition** có một số hạn chế HTTPS backend; phải kiểm tra phiên bản trước khi chọn.

~~~mermaid
flowchart LR
    C["Client"] -- "HTTPS :443" --> A["ALB HTTPS listener"]
    A -- "HTTP :8080 (phương án 1)" --> H["Backend HTTP"]
    A -- "HTTPS :8443 (phương án 2)" --> S["Backend HTTPS"]
~~~

Chỉ chọn **một phương án backend protocol phù hợp** cho server group; sơ đồ nêu hai lựa chọn. Nếu cấu hình HTTPS backend trong khi ứng dụng chỉ nghe HTTP, TLS handshake có thể thất bại và ALB trả **502 Bad Gateway**.

### 3.3. Phân biệt ALB và NLB trong TLS

- Với **ALB**, HTTPS listener xử lý HTTP/TLS ở Layer 7 để có thể định tuyến dựa trên host/path.
- Với **NLB**, listener **TCPSSL** xử lý TLS theo tính năng Layer 4; NLB không trở thành bộ định tuyến theo HTTP path.
- Với **CLB**, HTTPS listener chuyển tiếp HTTP đến backend theo mô hình sản phẩm; nếu cần TLS tới backend, nghiên cứu phương án ALB hoặc TCP pass-through tương ứng.

Đừng dùng tên gọi “HTTPS load balancer” chung chung khi thiết kế; cần mô tả rõ protocol từng đoạn kết nối, cách quản lý chứng chỉ và nơi giải mã.

### 3.4. Chứng chỉ và bảo mật listener

Kiểm tra chứng chỉ tương ứng domain, thời hạn, khóa riêng, TLS security policy, SNI cho nhiều host và giao thức HTTP/2/gRPC khi sử dụng. Mọi endpoint công khai cần được xem xét cùng:

- Cổng client được mở theo nhu cầu; không mặc định công khai cổng quản trị.
- Cơ chế redirect HTTP → HTTPS trên listener.
- WAF và bảo vệ ứng dụng khi hệ thống có yêu cầu.
- Chế độ Internet-facing hay internal-facing; ALB internal không mặc nhiên truy cập được từ Internet.
- Quyền RAM giới hạn người được sửa listener, thay chứng chỉ hoặc rule.
- Access log và audit log để phân tích request hoặc thay đổi cấu hình.

### 3.5. Forwarding rule và tính ưu tiên

ALB có thể dùng nhiều server group cho cùng một HTTPS listener theo host/path.

| Điều kiện minh họa | Hành động | Server group |
| --- | --- | --- |
| Host api.shop.example.com, path bắt đầu /orders | Forward | sg-orders |
| Host api.shop.example.com, path bắt đầu /catalog | Forward | sg-catalog |
| Host admin.shop.example.com | Forward theo policy bảo mật bổ sung | sg-admin |
| Không khớp rule đặc biệt | Default action của listener | sg-default hoặc response theo cấu hình |

Các rule có độ ưu tiên/điều kiện và hành động xác định. Cần đọc lại thứ tự hoặc logic match của chính phiên bản ALB; nếu rule quá rộng được áp trước, một request có thể không tới group dự kiến. Đặt tên nhóm dễ hiểu và kiểm tra bằng request có Host/path cụ thể.

## 4. Backend server group: tập điểm đích để phân phối lưu lượng

### 4.1. Server group chứa gì?

Server group là tập các backend đích, đồng thời mang cấu hình về backend protocol, thuật toán phân phối, health check và trong một số sản phẩm là connection draining.

Ví dụ một nhóm ALB:

| Backend | AZ | IP private | Backend port | Weight | Ban đầu |
| --- | --- | --- | --- | ---: | --- |
| ECS checkout-a | A | 10.64.16.10 | 8080 | 100 | Healthy |
| ECS checkout-b | B | 10.64.17.10 | 8080 | 100 | Healthy |

Hai backend cùng group có thể được thêm/bớt khi scale hoặc deploy. ALB server group được quản lý độc lập với ALB instance và có thể được dùng theo khả năng cho nhiều listener/ALB; tuy nhiên phải bảo đảm protocol và phạm vi mạng tương thích.

### 4.2. Loại backend group theo sản phẩm

| Dịch vụ | Loại group | Backend được hỗ trợ điển hình | Lưu ý |
| --- | --- | --- | --- |
| **ALB** | **Server** | ECS, ENI, ECI | Backend cùng VPC của server group |
| **ALB** | **IP** | Địa chỉ IP private | Remote IP có điều kiện; cần route thực tới mạng khác VPC/on-premises |
| **ALB** | **Function Compute** | Hàm Function Compute | Hàm cùng Region; health check có cách tính phí/điều kiện riêng |
| **ALB Extensible** | DNS và một số loại backend đặc thù | Domain hoặc dịch vụ mở rộng | Tính năng phụ thuộc edition, có thể ở preview/allowlist |
| **NLB** | **Server** | ECS, ENI, ECI | Backend cùng VPC của group |
| **NLB** | **IP** | IP private cùng VPC hoặc mạng reachable | Có thể kết hợp CEN/VPN/Express Connect khi cần |
| **CLB** | **Default server group** | Các backend dùng chung của instance | Thích hợp cấu hình đơn giản |
| **CLB** | **vServer group** | Các backend/port do người dùng xác định | Dùng với listener hoặc forwarding rule |
| **CLB** | **Primary/secondary group** | Hai backend primary/secondary | Mô hình chuyển dự phòng có đặc điểm health check riêng |

**Loại server group chọn khi tạo có thể không đổi được.** Nếu thay đổi từ ECS/ENI sang IP remote hoặc Function Compute, cần kiểm tra có phải tạo group mới và chuyển traffic không. Một địa chỉ IP được thêm thủ công sẽ không tự đổi trong server group nếu máy backend bị giải phóng hoặc thay IP.

### 4.3. Trọng số và thuật toán phân phối

Không phải mọi thuật toán được hỗ trợ giống nhau cho tất cả ALB/NLB/CLB.

| Thuật toán | Nguyên tắc | Dùng khi |
| --- | --- | --- |
| **Round robin** | Luân phiên backend đủ điều kiện | Năng lực backend tương đối đồng đều |
| **Weighted round robin (WRR)** | Phân phối theo tỷ lệ weight | Muốn máy mạnh nhận nhiều request hơn |
| **Weighted least connections (WLC)** | Xem weight và số kết nối đang hoạt động | Request có thời gian xử lý khác nhau, kết nối dài |
| **Consistent hash** | Ánh xạ đặc tính request/connection về backend | Cần affinity theo IP hoặc thuộc tính hỗ trợ, chấp nhận phân bố không đều |

Giả sử hai backend Healthy có weight **100** và **50**, khi dùng WRR với tải đủ lớn và đều, tỷ lệ lý thuyết là:

\[
P(A)=\frac{100}{100+50}\approx 66{,}7\%, \qquad
P(B)=\frac{50}{100+50}\approx 33{,}3\%
\]

Tỷ lệ thực tế có thể khác do health status, lưu lượng ít, connection reuse, thuật toán, phiên bản load balancer và các rule. **Weight không phải giới hạn lưu lượng hay cam kết năng lực.**

Đặt **weight=0** theo khả năng sản phẩm thường giúp loại backend khỏi lịch phân phối mới; với ALB, backend có weight 0 cũng **không tham gia health check**. Vì vậy weight=0 không chứng minh một backend đang Healthy. Để chuyển traffic có kiểm soát, hãy dùng cơ chế deregistration/draining được hỗ trợ và xác minh phiên bản dịch vụ.

### 4.4. Session affinity và ứng dụng có trạng thái

Load balancing không tự chia sẻ HTTP session giữa các backend. Nếu ứng dụng lưu session vào bộ nhớ ECS-A, request tiếp theo đi sang ECS-B có thể mất session.

Các hướng xử lý:

- Ưu tiên **stateless API**, lưu phiên hoặc state chia sẻ trong hệ thống phù hợp như Tair/Redis hoặc database.
- Nếu cần sticky session, kiểm tra cơ chế session persistence/affinity của sản phẩm, thời hạn và tác động khi backend lỗi.
- Không coi consistent hash bảo đảm mọi request của người dùng sẽ luôn tới một backend trong mọi tình huống.
- Với long-lived connection, chọn thuật toán và connection draining có tính đến số kết nối đồng thời.

### 4.5. Thêm/bớt backend và connection draining

Khi deploy phiên bản mới hoặc scale-in:

1. Đưa instance mới vào group theo cấu hình/automation được hỗ trợ.
2. Đợi health check thực sự Healthy, kiểm tra request trên phiên bản mới.
3. Tăng weight hoặc chuyển traffic từng phần nếu chính sách phát hành yêu cầu.
4. Khi rút một instance cũ, dừng nhận lưu lượng mới theo cơ chế backend removal/weight/draining của sản phẩm.
5. Cho phép xử lý các request/kết nối đang tồn tại trong **grace period** trước khi dừng ứng dụng.

**Connection draining** có ngữ nghĩa khác nhau theo sản phẩm và loại listener. NLB có thể duy trì kết nối hiện tại đến khi hết thời gian draining; ALB có khả năng xử lý graceful transition của request khi backend được rút. Kiểm tra thời gian timeout của chính dịch vụ và thử long-lived connection/WebSocket trước khi dùng trong production.

## 5. Health check: load balancer quyết định backend có đủ điều kiện nhận traffic

### 5.1. Health check hoạt động ra sao?

Một health check định kỳ gửi probe đến từng backend, ghi nhận thành công/thất bại và đổi trạng thái dựa trên **số lần liên tiếp**.

~~~mermaid
stateDiagram-v2
    [*] --> Initializing
    Initializing --> Healthy: Đủ lần kiểm tra thành công
    Initializing --> Unhealthy: Đủ lần thất bại
    Healthy --> Unhealthy: Đạt unhealthy threshold
    Unhealthy --> Healthy: Đạt healthy threshold
~~~

- **Healthy:** Backend đáp ứng điều kiện probe, thông thường có thể nhận traffic mới theo thuật toán và weight.
- **Unhealthy:** Backend liên tiếp không đạt probe; thông thường LB ngừng phân phối request/kết nối mới tới nó khi vẫn còn backend Healthy.
- **Initializing:** Chưa hoàn thành số lần cần để quyết định, ví dụ mới thêm backend.
- **Disabled:** Không thực hiện kiểm tra theo cấu hình; load balancer có thể tiếp tục đưa request vào backend bị lỗi.

**Health check không tự sửa ứng dụng.** Nó là tín hiệu giúp load balancer giảm traffic vào backend lỗi. Nếu tất cả các backend đều lỗi do phụ thuộc chung, health check không tạo ra một backend tốt.

### 5.2. Vị trí cấu hình theo sản phẩm

- **ALB:** Health check ở **server group**, có thể dùng **health check template**. Theo tài liệu hiện hành, health check mặc định bật với nhóm backend thông thường; riêng **Function Compute server group** mặc định tắt và nếu bật, probe được tính là request của Function Compute, có thể phát sinh phí.
- **NLB:** Health check được cấu hình theo **server group**, với protocol/threshold và nhiều thông số tương ứng TCP/UDP.
- **CLB:** Health check gắn với cấu hình **listener** và rule/nhóm backend có liên quan; không áp cách tìm health check của ALB vào giao diện CLB.

Khi một listener ALB sử dụng nhiều server group, trạng thái Healthy/Unhealthy hiển thị ở cấp listener có thể là **tổng hợp**. Một backend hoặc một server group lỗi có thể làm listener được hiển thị Unhealthy dù các backend khác vẫn hoạt động. Khi chẩn đoán cần mở **server group → backend cụ thể** trước khi kết luận toàn bộ listener mất dịch vụ.

### 5.3. Các loại health check

| Probe | Cách đánh giá | Phát hiện được | Không chứng minh được |
| --- | --- | --- | --- |
| **TCP** | Kiểm tra kết nối/port (SYN và handshake tương ứng) | Port có thể nhận TCP | API xử lý đúng, DB sẵn sàng, logic nghiệp vụ khỏe |
| **HTTP** | Gửi HEAD hoặc GET tới path và so sánh status code | Web app có trả HTTP đáp ứng điều kiện | Mọi endpoint hoặc mọi dependency đều hoạt động |
| **HTTPS** | HTTP probe trên kênh TLS | Backend phục vụ HTTPS trên port/protocol phù hợp | Chất lượng mọi luồng business |
| **UDP** | UDP probe/ICMP theo sản phẩm | Mức sẵn sàng của dịch vụ UDP theo logic probe | Tương đương một giao dịch ứng dụng thành công |
| **gRPC** | Gọi phương thức kiểm tra gRPC theo cấu hình | Backend gRPC đáp ứng code hợp lệ | Mọi RPC nghiệp vụ đều thành công |

Khả năng sử dụng protocol phụ thuộc **listener, backend group và edition**. ALB hỗ trợ HTTP/HTTPS/TCP/gRPC health check trong các edition phù hợp; NLB có TCP/HTTP/UDP probe; CLB có giới hạn riêng giữa TCP/UDP/HTTP/HTTPS listener.

Không chọn HTTP health check đi vào cổng chỉ phục vụ TLS nếu endpoint đó yêu cầu HTTPS. Protocol không khớp có thể khiến một backend khỏe bị báo Unhealthy.

### 5.4. Thông số thường phải điều chỉnh

| Thông số | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **Protocol** | TCP/HTTP/HTTPS/gRPC/UDP tùy sản phẩm | HTTP cho API port 8080 |
| **Port** | Cổng backend mà probe sẽ gọi | 8080, hoặc để trống dùng backend port |
| **Path** | Endpoint liveness/readiness | /actuator/health/readiness |
| **Method** | HEAD hoặc GET nếu là HTTP | GET nếu endpoint không hỗ trợ HEAD |
| **Host/domain** | Giá trị Host header khi ứng dụng kiểm tra host | api.shop.example.com |
| **HTTP status codes** | Tập code coi là Healthy | 2xx, có thể bao gồm 3xx theo yêu cầu |
| **Interval** | Khoảng cách giữa lần kiểm tra | 5 giây, giá trị minh họa |
| **Response timeout** | Thời gian tối đa đợi phản hồi | 3 giây, giá trị minh họa |
| **Healthy threshold** | Số lần thành công liên tiếp để Healthy | 3 |
| **Unhealthy threshold** | Số lần thất bại liên tiếp để Unhealthy | 3 |

Những giá trị trên là **ví dụ thiết kế**, không phải khuyến nghị cứng cho mọi loại LB. Tài liệu ALB hiện hành liệt kê mặc định phổ biến: **interval 2 giây, timeout 5 giây, healthy threshold 3, unhealthy threshold 3**, và mã HTTP Healthy là **2xx/3xx**. Các giá trị hợp lệ có giới hạn API cụ thể; phải kiểm tra phiên bản và lưu lượng ứng dụng.

**Cách tính thời gian phát hiện (ước lượng):**

Nếu interval = **5 giây**, unhealthy threshold = **3**, backend bắt đầu lỗi ngay sau một probe thành công, thời gian để có ba probe thất bại có thể vào khoảng **10–15 giây cộng timeout và sai số thực thi**, tùy lịch probe. Đây là ước lượng giúp hiểu trade-off, **không phải SLA phát hiện lỗi**. Các node load balancer có thể kiểm tra độc lập, nên log probe thực tế dày hơn interval cấu hình.

### 5.5. Chọn endpoint đo readiness thay vì chỉ kiểm tra port

Ví dụ một ứng dụng checkout mở port TCP 8080 và có thread xử lý request bị kẹt. **TCP health check vẫn có thể thành công**, nhưng request mua hàng timeout. HTTP health check tới một endpoint phù hợp có thể phản ánh sớm hơn khả năng xử lý.

Đối với Spring Boot:

| Endpoint | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| **/actuator/health/liveness** | Tiến trình còn sống về mặt runtime | Hữu ích cho quyết định restart tiến trình/container |
| **/actuator/health/readiness** | Instance đã sẵn sàng nhận request chưa | Thường phù hợp để quyết định backend có nhận traffic mới |
| **/actuator/health** | Health tổng hợp theo cấu hình indicator | Cần xem các dependency nào đang được tính |
| **/readyz** (tự xây dựng) | Chính sách readiness do ứng dụng định nghĩa | Hữu ích khi phải đo khả năng phục vụ ngắn gọn và ổn định |

Không coi các endpoint này tự kiểm tra toàn bộ database, payment gateway, OSS hoặc event bus. Với Spring Boot Actuator, cần cấu hình health indicators và readiness đúng mục đích. Một dependency dùng chung bị lỗi có thể làm **mọi backend đồng thời Unhealthy**, dẫn tới mất khả năng định tuyến theo chuẩn hoặc kích hoạt chế độ fail-open.

Nguyên tắc:

1. **Liveness:** Nhẹ, không phụ thuộc nhiều dịch vụ mạng; nếu liveness chết, restart có thể phù hợp.
2. **Readiness:** Cho biết instance có thể xử lý request mới không; khi deploy/migration có thể chuyển Not Ready trước khi dừng.
3. Không dùng endpoint business có authentication, trả 301 tới login, tạo giao dịch hoặc ghi dữ liệu làm health check.
4. Không bật chế độ coi **HTTP 4xx/5xx là Healthy** chỉ để làm status “xanh”. Sửa path, method, Host header hoặc vấn đề ứng dụng trước.
5. Bảo vệ thông tin nhạy cảm của Actuator; health endpoint tối giản có thể được LB gọi nhưng không được công khai toàn bộ metrics/config/env.

### 5.6. Ví dụ Spring Boot Actuator

Thêm dependency Spring Boot Actuator vào dự án theo phiên bản Spring Boot đang dùng, sau đó cấu hình tối thiểu:

~~~yaml
# application.yml – ví dụ cho ứng dụng Spring Boot có Actuator
server:
  port: 8080

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
~~~

Trong cấu hình phù hợp, endpoint readiness là **/actuator/health/readiness**. Hãy kiểm tra thực tế đường dẫn, trạng thái trả về và chính sách truy cập trước khi gán vào ALB. Cấu hình health indicator tùy nhu cầu, không mặc định readiness tự kiểm tra mọi dependency.

Kiểm tra trực tiếp trên máy backend:

~~~bash
# Từ ECS backend hoặc môi trường được phép kết nối
curl -i --max-time 5 http://127.0.0.1:8080/actuator/health/readiness

# Nếu ứng dụng định tuyến theo tên miền/Host
curl -i --max-time 5 \
  -H "Host: api.shop.example.com" \
  http://10.64.16.10:8080/actuator/health/readiness

# Kiểm tra chỉ port mở (không đánh giá logic ứng dụng)
nc -vz 10.64.16.10 8080
~~~

Mục tiêu là trả **HTTP 200** khi instance sẵn sàng; khi không sẵn sàng cần trạng thái không Healthy theo quy tắc đã chọn. Một endpoint trả 200 nhưng không thể xử lý request nghiệp vụ do hàng đợi hoặc dependency nghẽn vẫn tạo **false positive**; cần kết hợp metric, synthetic test và giám sát giao dịch thực.

## 6. Hành vi khi backend Unhealthy và giới hạn của failover

### 6.1. Một backend lỗi

Giả sử có hai ECS A/B cùng Healthy:

1. A mất khả năng xử lý hoặc không trả probe.
2. Sau đủ lần thất bại, A chuyển sang **Unhealthy**.
3. Load balancer thông thường ngừng gửi **request/kết nối mới** tới A và phân phối cho B.
4. A phục hồi và đạt healthy threshold thì được đưa trở lại theo thuật toán/weight.

Khi B phải gánh toàn bộ traffic, nếu không có đủ capacity, B cũng có thể quá tải. Vì thế health check **không thay thế autoscaling, đa AZ, capacity planning và stress test**.

### 6.2. Tất cả backend đều lỗi: fail-open / best-effort

Đây là hành vi rất dễ bị hiểu sai:

- Tài liệu **ALB** mô tả **fail-open**: khi toàn bộ server trong một server group fail health check đồng thời, ALB vẫn có thể tiếp tục gửi request tới tất cả backend theo thuật toán, để tránh cắt toàn bộ dịch vụ.
- Tài liệu **NLB** mô tả **best-effort mode** tương tự: khi mọi backend không đạt health check, NLB vẫn chuyển request tới các server.
- Đối với **CLB**, hãy đọc tài liệu loại listener/health check tương ứng, không tự suy đoán hành vi giống hệt ALB/NLB.

**Hệ quả:** Không thể dựa vào một probe thất bại để tin rằng chắc chắn sẽ không còn request đến backend. Nếu cần ngừng traffic để bảo trì, dùng cơ chế loại backend/draining hoặc quản lý listener/rule đã được kiểm tra theo sản phẩm.

Fail-open cũng giải thích tại sao health check toàn đỏ nhưng đôi khi request vẫn vào ứng dụng và trả 5xx. Khi điều tra, cần biết trạng thái ở cấp **backend, group và listener**, cùng cơ chế fail-open hiện hành.

### 6.3. Health check chỉ kiểm tra một điều kiện đã định nghĩa

| Tình huống | Health check có thể báo | Giới hạn |
| --- | --- | --- |
| Port 8080 mở nhưng API bị treo logic | TCP Healthy | Không chứng minh business request thành công |
| HTTP /health trả 200 nhưng DB lỗi | HTTP Healthy | Endpoint chưa phản ánh phụ thuộc cần thiết |
| HTTP /health trả 403 do filter auth | HTTP Unhealthy | Ứng dụng có thể vẫn phục vụ người dùng hợp lệ |
| Cả hai backend đều có DB dùng chung bị down | Cả hai Unhealthy | ALB/NLB có thể fail-open; không tạo DB khỏe hơn |
| Mạng từ LB đến backend bị chặn | Unhealthy | Kiểm tra route/security/iptables/source IP, không chỉ app |
| Backend mới weight=0 trong ALB | Không tham gia probe | Không thể suy ra backend Healthy từ việc không nhận cảnh báo |

## 7. Nguồn IP của health check và kiểm soát mạng

Health check được gửi từ các node load balancer tới private IP/port của backend. Nếu firewall hệ điều hành hoặc network ACL chặn probe, ứng dụng có thể chạy tốt nhưng bị đánh dấu Unhealthy.

### 7.1. Không dùng cùng một allowlist cho ALB, NLB và CLB

| Sản phẩm | Nguồn probe theo tài liệu chính thức | Cách kiểm chứng |
| --- | --- | --- |
| **ALB đã nâng cấp** | **Local IP** trong dải vSwitch của instance | Xem Local IP và vSwitch trên ALB instance details |
| **ALB chưa nâng cấp** | **100.64.0.0/10** theo tài liệu ALB | Xác định trạng thái ALB instance đang dùng |
| **NLB** | **Local IP** của NLB ở VPC, có thể nhiều IP qua AZ | Xem toàn bộ Local IP của NLB instance, đối chiếu iptables/ACL |
| **CLB** | **100.64.0.0/10** cho CLB health checks | Đọc tài liệu CLB và kiểm tra firewall hệ điều hành |

Không tự gắn một rule **0.0.0.0/0** vào backend để sửa health check. Thay vào đó, xác định nguồn LB hợp lệ và cho phép **đúng nguồn/port** trong phạm vi sản phẩm, VPC, security group và host firewall. Alibaba Cloud có xử lý đặc thù với ECS security group cho một số nguồn probe; điều quan trọng là không vô tình chặn bằng iptables/third-party firewall, network ACL hoặc route sai.

### 7.2. Bảo vệ dữ liệu và đường truyền backend

- Chọn **internal-facing** nếu ứng dụng chỉ phục vụ hệ thống nội bộ.
- Chỉ mở listener công khai thực sự cần thiết như 443, không đặt DB trực tiếp sau LB để public khi không có yêu cầu được phê duyệt.
- Nếu yêu cầu mã hóa toàn tuyến, dùng HTTPS backend khi ALB hỗ trợ hoặc thiết kế TCP/TLS phù hợp.
- Quản lý chứng chỉ và hạn dùng; kiểm tra TLS policy, SNI và client-IP forwarding.
- Không tin mù quáng mọi **X-Forwarded-For/X-Forwarded-Proto** do client gửi; chỉ tin thông tin được proxy đáng tin cậy thiết lập theo cấu hình sản phẩm.
- Với NLB, xem xét **client IP preservation** hoặc **Proxy Protocol** theo loại group và listener; kiểm tra ứng dụng thực sự hỗ trợ protocol đó trước khi bật.

## 8. DNS kết nối tới listener như thế nào?

Ở public API, luồng thường là **tên miền → DNS CNAME của ALB → listener → backend**. Các bước cụ thể:

1. Tạo ALB Internet-facing hoặc chọn ALB đã được cấu hình.
2. Tạo HTTPS listener, chứng chỉ và forwarding rule.
3. Lấy **DNS name** của ALB trong console.
4. Tại Alibaba Cloud DNS hoặc DNS provider hiện có, tạo **CNAME** cho **api.shop.example.com** trỏ tới DNS name ALB.
5. Dùng chính tên miền ứng dụng để gửi HTTPS request và kiểm tra routing/backend.

Theo tài liệu Alibaba Cloud **tháng 8/2026**, các ALB mới được nâng cấp cơ chế domain: **không nên dùng trực tiếp DNS name do ALB cấp làm địa chỉ truy cập nghiệp vụ**; có thể trả 403, bị từ chối hoặc redirect. Hãy tạo **tên miền riêng + CNAME**; tránh gán cố định bản ghi A vào một VIP/EIP của ALB vì khả năng thay đổi IP và phân bố nhiều AZ.

~~~text
api.shop.example.com          CNAME  <dns-name-của-ALB>
                               |
                               +--> ALB HTTPS listener :443
                                    |
                                    +--> sg-checkout :8080
                                    +--> sg-catalog  :8080
~~~

Trong ví dụ trên, dấu ngoặc nhọn chỉ là placeholder; DNS name thực phải lấy từ console. Không gán CNAME vào backend ECS hoặc vào **server group**. Cần kiểm tra TTL DNS, cache resolver và thời gian hiệu lực khi thay đổi bản ghi. DNS là lớp phân giải tên, còn health check backend là lớp quyết định phân phối bên trong load balancer.

**Phân biệt hai khái niệm cùng chữ DNS:** ALB Extensible Edition có **DNS-type server group** để dùng domain làm backend theo điều kiện riêng. Điều đó hoàn toàn khác với **CNAME công khai trỏ tên ứng dụng đến ALB** và không phải bắt buộc cho một ALB thông thường.

## 9. Thiết kế mẫu: HTTPS API trên hai AZ

### 9.1. Kiến trúc mong muốn

Một ứng dụng bán hàng chạy API trên hai ECS ở VPC private; front-end HTTPS công khai đi qua ALB. Database RDS nằm trên mạng riêng, ảnh trong OSS. Sử dụng ALB như điểm vào; ECS không cần nhận request trực tiếp từ Internet.

| Thành phần | Giá trị minh họa | Lý do |
| --- | --- | --- |
| Region | Singapore, mã Region chọn theo console | Phù hợp vị trí người dùng |
| VPC | 10.64.0.0/16 | Không chồng lấn các mạng cần kết nối |
| vSwitch app AZ A | 10.64.16.0/24 | ECS A |
| vSwitch app AZ B | 10.64.17.0/24 | ECS B |
| ECS A | 10.64.16.10:8080 | Checkout API phiên bản 1 |
| ECS B | 10.64.17.10:8080 | Checkout API phiên bản 1 |
| ALB | Internet-facing, hai AZ được hỗ trợ | Phân phối client request |
| HTTP listener | :80, redirect tới HTTPS | Giảm truy cập HTTP |
| HTTPS listener | :443, TLS certificate của api.shop.example.com | Endpoint public được mã hóa |
| Server group | sg-checkout, HTTP :8080 | Hai backend trong VPC |
| Routing | Host api.shop.example.com, path /orders | Forward tới sg-checkout |
| Health check | HTTP GET /actuator/health/readiness, port 8080 | Kiểm tra readiness ứng dụng |
| DNS | api.shop.example.com CNAME → ALB | Tên truy cập ổn định |
| Giám sát | CloudMonitor, ALB access log, log ứng dụng | Quan sát latency/5xx/health |

Với production, hãy kiểm tra điều kiện AZ của ALB, quota, khả năng mở rộng, chính sách mạng và yêu cầu bảo mật. Một sơ đồ hai AZ không bảo đảm HA nếu database chỉ có một điểm lỗi hoặc cả hai backend cùng phụ thuộc một service không có dự phòng.

### 9.2. Ví dụ thay đổi trong quá trình release

Đội phát triển muốn triển khai phiên bản checkout mới:

1. Chuẩn bị ECS C tại AZ B hoặc group canary theo tính năng ALB được hỗ trợ.
2. Xác minh HTTP readiness và smoke test của backend mới **trước** khi đưa vào traffic.
3. Thêm ECS C vào group tương ứng, xem health status trong ALB.
4. Dùng weight/rule phù hợp để chuyển một phần traffic nếu quy trình phát hành cần canary.
5. Theo dõi 5xx, latency p95/p99 và log ứng dụng.
6. Giảm lưu lượng tới ECS cũ, dùng draining/graceful shutdown và đảm bảo request đang chạy hoàn tất.
7. Nếu lỗi tăng, rollback rule/weight/backend group theo kế hoạch đã kiểm thử.

Trong quá trình release, nếu readiness của bản mới sai path thì backend có thể luôn Unhealthy. Không nên tắt health check để ép phát hành; hãy sửa endpoint hoặc tham số probe và thử lại.

### 9.3. Mối quan hệ với ACK và Function Compute

- **ACK:** Workload có thể được kết nối với ALB qua **ALB Ingress Controller** hoặc cơ chế ingress tương thích. Controller quản lý listener, rule và backend group theo khai báo Kubernetes; nên tránh sửa tay các tài nguyên do controller sở hữu rồi bị reconciliation ghi đè.
- **Readiness probe của Kubernetes** và **ALB health check** là hai cơ chế khác nhau. Cần cấu hình cả hai nhất quán về endpoint, thời điểm pod sẵn sàng và logic scale/rolling update.
- **Function Compute:** ALB có loại Function Compute server group trong các phiên bản hỗ trợ. Khi bật health check cho loại này, probe có thể tạo các invocation và chi phí; không áp mô hình port/ENI như ECS cho mọi serverless backend.

## 10. Quy trình thao tác trong Alibaba Cloud console

Các tên menu có thể thay đổi theo phiên bản console. Quy trình sau dành cho **ALB**; với **NLB/CLB** cần sử dụng màn hình và giới hạn tương ứng.

### Bước 1 – Xác minh VPC, ECS và cổng ứng dụng

- Xác nhận ECS A/B chạy, có private IP, cùng VPC được chọn và nằm trên các AZ dự định.
- Trên từng ECS, kiểm tra ứng dụng nghe port 8080 và endpoint health trả status dự kiến.
- Rà soát security group, firewall hệ điều hành và routing để ALB có thể truy cập backend.
- Đặt tag/resource group theo môi trường và owner để theo dõi chi phí, sự cố.

### Bước 2 – Tạo ALB instance

Trong **ALB → Instances**, chọn Region, VPC, internet-facing hoặc internal-facing, các zone/vSwitch và thông số mạng. Đảm bảo các zone hỗ trợ và còn IP cho hệ thống. Kiểm tra loại edition và đặc tính giá/LCU/traffic cần theo dõi.

### Bước 3 – Tạo server group

Trong **ALB → Server Groups**:

1. Tạo **sg-checkout** với type **Server**, chọn VPC.
2. Chọn backend protocol **HTTP** nếu ECS dùng HTTP :8080.
3. Chọn thuật toán **weighted round robin** để bắt đầu đơn giản.
4. Bật health check ở group, chọn HTTP, GET, port 8080, path /actuator/health/readiness, status code 2xx hoặc 2xx/3xx theo yêu cầu.
5. Chọn timeout, interval và healthy/unhealthy thresholds sau khi đo latency thực.
6. Thêm ECS A/B, port 8080, weight ban đầu bằng nhau.
7. Kiểm tra từng ECS thuộc đúng group và trạng thái health.

### Bước 4 – Tạo HTTPS listener

Trong **ALB instance → Listener**, tạo HTTPS listener port 443, gắn chứng chỉ của tên miền ứng dụng, chọn backend group và các forwarding rules cần thiết. Có thể tạo HTTP listener :80 và rule **Redirect to HTTPS :443**. Xác nhận TLS security policy, timeout, access controls và đường đi backend.

### Bước 5 – Tạo DNS CNAME

Tạo CNAME tên miền của ứng dụng trỏ đến DNS name của ALB. Không dùng trực tiếp tên ALB để thử hoạt động nghiệp vụ trong các instance đã áp dụng chính sách tên miền nâng cấp. Kiểm tra DNS bằng công cụ resolver và truy cập HTTPS bằng tên miền thật.

### Bước 6 – Kiểm tra hành vi và xử lý sự cố

1. Gửi request đến endpoint /orders và đối chiếu log backend A/B.
2. Kiểm tra status của listener, group và từng backend.
3. Mô phỏng lỗi **trên tài nguyên lab được phép**, ví dụ dừng service ở ECS A; xem A chuyển Unhealthy sau ngưỡng.
4. Xác nhận request mới được chuyển sang B khi B vẫn Healthy.
5. Khởi động lại A, đợi Healthy rồi kiểm tra traffic quay lại.
6. Kiểm tra phản hồi 4xx/5xx, CloudMonitor, access log và ứng dụng.
7. Thu hồi tài nguyên lab đúng quy trình, đối chiếu không còn khoản phí không cần thiết.

**Lưu ý:** Trước khi tạo hoặc xóa tài nguyên có tính phí, cần có môi trường lab được phép và hiểu hạn mức ngân sách. Việc kiểm tra logic với sơ đồ và command nội bộ vẫn có giá trị nếu không cấp tài nguyên thật.

## 11. Chẩn đoán lỗi health check và forwarding

### 11.1. Đi theo đường đi của request

Hãy kiểm tra theo thứ tự:

~~~mermaid
flowchart TD
    A["DNS có trỏ CNAME đúng ALB?"] --> B{"HTTPS listener active?"}
    B -- "Không" --> L["Kiểm tra port/certificate/listener status"]
    B -- "Có" --> C{"Forwarding rule chọn đúng group?"}
    C -- "Không" --> R["Kiểm tra Host/path/rule priority"]
    C -- "Có" --> D{"Backend có Healthy?"}
    D -- "Không" --> H["Probe protocol/path/Host/status/timeout"]
    D -- "Có" --> E{"ALB đến backend kết nối được?"}
    E -- "Không" --> N["VPC, SG, ACL, iptables, backend port"]
    E -- "Có" --> F["Kiểm tra TLS backend, log, app 5xx, latency"]
~~~

**Đừng bắt đầu bằng mở tất cả cổng.** Đặt câu hỏi mỗi lớp nên có dữ liệu trả lời: DNS, listener, rule, group, probe, network và application.

### 11.2. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đúng chỗ |
| --- | --- | --- |
| Tên miền chưa phân giải | CNAME sai, TTL cache, bản ghi xung đột | DNS provider, resolver và tên ALB trong console |
| Truy cập trực tiếp DNS name ALB trả 403 | Chính sách domain mới của ALB hoặc Host không hợp lệ | Dùng tên miền riêng có CNAME, kiểm tra listener/rule |
| TLS handshake thất bại từ client | Cert sai domain/hết hạn, policy TLS không tương thích | HTTPS listener, certificate và TLS policy |
| HTTPS listener nhận request nhưng trả 404 | Rule không khớp hoặc backend trả 404 | Host/path, default action, access log và upstream status |
| Backend HTTP health check 404 | Path sai hoặc endpoint không tồn tại | Test chính xác path/method/port/Host |
| Backend trả 403 cho probe | Auth middleware, firewall, allowlist hoặc Host | Cho phép probe đúng scope, dùng health endpoint tối giản |
| HTTP health check 400 | Host header không hợp lệ, protocol mismatch hoặc request format | Cấu hình health check Host, protocol, HTTP version |
| Backend báo 5xx | Ứng dụng lỗi hoặc dependency không sẵn sàng | Application log, metrics và trạng thái dependency |
| ALB trả 502 khi forward | Backend protocol sai, lỗi TLS handshake, reset kết nối | So sánh HTTP/HTTPS backend, listener và log 502 |
| 504/timeout khi truy cập backend | App chậm, timeout hoặc kết nối mạng | ALB/backend timeout, latency, network và tải |
| Chỉ một ECS không nhận traffic | Unhealthy, weight=0, sai group/port | Backend status, weight, rule và server group ID |
| Cả group đỏ mà vẫn có traffic | ALB fail-open hoặc NLB best-effort khi mọi backend lỗi | Health status từng node, lỗi ứng dụng và nguồn phụ thuộc chung |
| Probe thất bại dù curl localhost trả 200 | Nguồn LB bị chặn, Host/path khác, port sai | Local IP/100.64 range phù hợp, SG/ACL/iptables, test từ mạng LB |
| Probe quá nhiều trong log | Các node LB kiểm tra độc lập | Điều chỉnh interval nếu phù hợp, phân biệt probe và request người dùng |
| Traffic dồn một ECS | Weight/thuật toán/hash, ít client hoặc backend còn lại Unhealthy | Group algorithm, weight, health status, active connections |

### 11.3. Dùng status code ALB và backend để phân biệt lỗi

ALB access log có thể chứa **status** phía ALB và **upstream_status** từ backend. So sánh:

- Nếu hai mã giống nhau, lỗi có thể do ứng dụng backend tạo ra.
- Nếu ALB trả **502/504** nhưng backend không có response tương ứng, cần kiểm tra lỗi giao tiếp ALB ↔ backend và timeout.
- Nếu request không đến backend dự kiến, ưu tiên kiểm tra forwarding rule và trạng thái/weight.

Theo tài liệu Alibaba Cloud 2026, nên dùng **ALB instance diagnostics**, health check status và access logs trước khi sửa cấu hình. Với health check đang Unhealthy, kiểm tra server group cụ thể và không chỉ dựa vào màu hiển thị ở listener.

### 11.4. Trường hợp tất cả node bị loại do một lỗi chung

Ví dụ ứng dụng đặt readiness phụ thuộc việc gọi RDS, cả hai ECS cùng trỏ tới một RDS đang bảo trì. Khi RDS gián đoạn, cả hai readiness trả 503 và group toàn Unhealthy. Trên ALB có thể xảy ra **fail-open**, traffic lại được gửi tới cả hai server đang lỗi.

Hướng giải quyết:

1. Phân biệt lỗi của **một backend riêng lẻ** và lỗi của **dependency dùng chung**.
2. Quyết định endpoint readiness nên đánh giá những gì; tránh làm mọi instance không sẵn sàng chỉ vì một dependency tùy chọn.
3. Dùng timeout, circuit breaker, retry có kiểm soát và fallback ở ứng dụng cho những phụ thuộc phù hợp.
4. Thiết kế HA của RDS hoặc dịch vụ dữ liệu; một ALB nhiều backend không tự loại bỏ single point of failure ở database.
5. Đặt cảnh báo riêng cho **tất cả backend Unhealthy**, tỷ lệ 5xx, latency và dependency.

## 12. Kiểm soát tính sẵn sàng, hiệu năng và chi phí

### 12.1. Các metric và log cần theo dõi

| Tín hiệu | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Healthy/unhealthy backend count** | Có bao nhiêu backend đủ điều kiện nhận traffic | Cảnh báo khi giảm hoặc bằng 0 |
| **HTTP 4xx/5xx, upstream status** | Lỗi phía client/ALB/backend | Xác định nơi tạo lỗi |
| **Request count / QPS** | Khối lượng request qua listener/rule | Scale và capacity planning |
| **Latency p95/p99** | Độ trễ đuôi của API | Phát hiện quá tải hoặc dependency chậm |
| **Active connections** | Lượng kết nối đang tồn tại | Chọn thuật toán, draining, giới hạn ứng dụng |
| **Health check failure reasons** | Sai path, timeout, từ chối kết nối | Sửa nguyên nhân theo backend |
| **ECS/ACK CPU, RAM, network, log** | Mức sử dụng năng lực backend | Auto Scaling và xử lý sự cố |
| **ALB/NLB usage/LCU, EIP/data transfer** | Chi phí cân bằng tải và lưu lượng | Budget, cost allocation và tối ưu |

Alibaba Cloud có **CloudMonitor** và các khả năng access log qua sản phẩm tương ứng (ví dụ tích hợp **Simple Log Service** cho ALB). Cần bật các loại log phù hợp, thời gian lưu giữ và cảnh báo trước khi có sự cố. Health check status một mình không đủ để đo chất lượng trải nghiệm người dùng.

### 12.2. Các lỗi thiết kế làm tăng chi phí

- Chạy cả public ALB lẫn public NLB cho cùng một dịch vụ đơn giản mà không có nhu cầu rõ ràng.
- Duy trì nhiều instance/listener/group không dùng tới sau lab.
- Bật health check Function Compute quá dày mà không tính invocation.
- Cho request đi vòng qua các zone/Region không cần thiết, tăng traffic transfer.
- Tạo quá nhiều log hoặc giữ log quá lâu; không gắn tag phân bổ theo project.
- Chọn thuật toán không phù hợp làm một backend quá tải, buộc tăng tài nguyên không cần thiết.

Các khoản phí phụ thuộc loại LB, instance edition, LCU/connection/traffic, public network/EIP, log và sản phẩm đi kèm. Hãy xem **trang Billing của ALB/NLB/CLB đang sử dụng**, không suy ra giá từ một con số ví dụ.

### 12.3. Trách nhiệm chung trong vận hành

Alibaba Cloud vận hành hạ tầng LB theo phạm vi dịch vụ; khách hàng quản lý cấu hình listener, cert, server group, health endpoint, quyền RAM, routing, security group, backend, scale và khả năng khôi phục. Một load balancer có nhiều AZ chỉ phát huy hiệu quả khi các backend và dependency được thiết kế đủ năng lực chịu lỗi.

## 13. Bài thực hành: xây dựng cân bằng tải và kiểm tra failover

**Bối cảnh:** Dự án shop có API Spring Boot chạy trên hai ECS cùng VPC, khác AZ; mỗi ECS nghe HTTP 8080. Người dùng truy cập **api.shop.example.com** bằng HTTPS; hệ thống muốn tiếp tục phục vụ khi một ECS bị lỗi.

### Nhiệm vụ A – Thiết kế

Đề xuất một bảng gồm:

1. Loại load balancer và lý do chọn.
2. Listener public: protocol/port, TLS cert, HTTP→HTTPS.
3. Server group: backend type, protocol, port, thuật toán, weight, ECS/AZ.
4. Health check: protocol, path, method, status codes, interval, timeout, thresholds.
5. DNS CNAME, security group/backend firewall và nguồn IP health check.
6. Giám sát, ngân sách, cách rollback và xử lý khi mọi backend cùng lỗi.

**Kết quả mẫu:** ALB HTTPS :443 → group HTTP :8080, ECS-A/ECS-B weight 100, HTTP GET readiness trả 200; DNS CNAME tới ALB. Xác minh hai backend đều Healthy trước khi đưa traffic production.

### Nhiệm vụ B – Tính phân phối

Giả sử hai backend có weight 80 và 20, cùng Healthy và thuật toán WRR. Khi có nhiều request độc lập và tổng 1.000 request:

\[
E[A] \approx 1000 \times \frac{80}{100} = 800,\quad
E[B] \approx 1000 \times \frac{20}{100} = 200
\]

Kết quả là **ước lượng**, không phải ràng buộc tuyệt đối. Giải thích vì sao consistent hash, connection reuse hoặc một backend Unhealthy có thể tạo phân phối khác.

### Nhiệm vụ C – Phát hiện và phục hồi lỗi

Trong môi trường lab được phép:

1. Dùng curl kiểm tra readiness của từng ECS.
2. Kiểm tra DNS CNAME và HTTPS listener bằng tên miền ứng dụng.
3. Xác nhận request có thể tới hai ECS khi đều Healthy.
4. Dừng application service trên ECS-A, theo dõi health check và xác nhận ECS-B tiếp nhận request mới.
5. Khởi động lại ECS-A và kiểm tra điều kiện trở về Healthy.
6. Cố ý đặt sai path health check trong lab, quan sát Unhealthy, rồi sửa path.
7. Phân tích tình huống **cả hai backend đều Unhealthy**: giải thích fail-open của ALB, các cảnh báo cần có và giới hạn của health check.

Không cần mô phỏng mất dịch vụ thật trên production. Nếu chỉ có môi trường lý thuyết, hoàn thành bảng trạng thái/route và mô tả kết quả dự kiến theo tài liệu chính thức.

### Nhiệm vụ D – Phân tích tình huống

| Hiện tượng | Nguyên nhân có thể | Bằng chứng cần thu thập |
| --- | --- | --- |
| Client dùng DNS name ALB trực tiếp, nhận 403 | Chính sách domain ALB mới | CNAME của tên riêng, listener log |
| ECS trả 200 khi curl localhost nhưng Unhealthy | Probe từ ALB bị chặn hoặc path/Host khác | Local IP/iptables/ACL, method và Host |
| ECS-B không nhận request | Bị Unhealthy, weight=0 hoặc sai group | Listener rule, group ID, backend status |
| ALB trả 502 sau khi bật backend HTTPS | Backend vẫn chỉ nghe HTTP | Cấu hình group protocol, TLS handshake log |
| Cả hai ECS báo Unhealthy nhưng request vẫn tới | ALB fail-open | Nhóm backend, health history, access log |
| Đã rút ECS-A nhưng WebSocket bị ngắt | Draining/timeout không phù hợp | Active connections và grace period |

### Tiêu chí đạt

Bài thực hành đạt khi người học vẽ được đường đi của request, giải thích vai trò của listener/group/health check; thiết kế được hệ thống hai AZ; chứng minh bằng status/log hoặc bảng kiểm tra có căn cứ rằng lỗi một backend được phát hiện; biết fail-open; bảo vệ đúng cổng và theo dõi chi phí.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đồng nhất listener port với backend port | Gửi request sai cổng | Xác định rõ client protocol/port và backend protocol/port |
| Chọn ALB để phân phối UDP bất kỳ | Không phù hợp chức năng L7 | Dùng NLB/CLB khi yêu cầu UDP theo khả năng hỗ trợ |
| Chọn HTTPS backend khi ECS chỉ có HTTP | TLS handshake lỗi, có thể trả 502 | Cấu hình đúng backend protocol hoặc bật TLS thật trên ECS |
| Trỏ DNS A vào một IP riêng của ALB | Không theo thiết kế DNS nhiều AZ | Sử dụng CNAME tới ALB DNS name |
| Gọi trực tiếp DNS name ALB làm URL production | Có thể nhận 403/reject theo chính sách mới | Dùng tên miền ứng dụng và CNAME |
| Dùng một server group cho các service khác policy | Health check/path/port không tương thích | Tách group theo service, protocol và readiness |
| Dùng TCP probe để đánh giá toàn bộ sức khỏe ứng dụng | Port mở nhưng business request lỗi | Dùng HTTP readiness phù hợp và metric ứng dụng |
| Cho phép 4xx/5xx là Healthy để tránh đỏ dashboard | Backend lỗi vẫn nhận traffic | Sửa lỗi auth, path, Host hoặc endpoint |
| Tắt health check khi backend thất bại | LB tiếp tục gửi traffic tới backend lỗi | Tìm root cause và phục hồi probe |
| Nghĩ mọi backend Unhealthy đồng nghĩa không có traffic | Bỏ sót fail-open/best-effort | Đọc hành vi theo ALB/NLB, đặt cảnh báo all-unhealthy |
| Chặn IP nguồn probe theo quy tắc của sản phẩm khác | False negative và mất traffic | Kiểm tra Local IP/range cụ thể của LB |
| Không có route hoặc SG tới backend | Listener vẫn active nhưng request thất bại | Kiểm tra VPC, ACL, SG, iptables và port |
| Weight=0 nhưng tưởng backend đang được kiểm tra | Không phát hiện backend chưa sẵn sàng | Kiểm tra đặc tính weight=0 của ALB |
| Không xử lý session và draining | Mất phiên/request khi chuyển backend | Stateless app, shared session, graceful shutdown |
| Chỉ giám sát health check | Bỏ sót 5xx, latency hoặc dependency lỗi | Theo dõi error rate, p95/p99, logs, synthetic checks |

## 15. Câu hỏi tự kiểm tra

**1. Listener, server group và health check khác nhau ở đâu?**

Listener nhận traffic trên protocol/cổng cụ thể; server group chứa các backend được phân phối; health check đánh giá backend nào đủ điều kiện nhận traffic mới.

**2. API phục vụ HTTPS :443 ở phía client nhưng ECS chỉ nghe HTTP :8080 có hợp lệ không?**

Có nếu ALB terminate TLS ở listener HTTPS và group dùng backend protocol HTTP, port 8080. Nếu cần mã hóa ALB→ECS thì phải dùng backend HTTPS và cấu hình server TLS phù hợp.

**3. ALB trả 502 sau khi chọn backend protocol HTTPS, nhưng ECS chỉ trả HTTP. Nguyên nhân?**

ALB cố thực hiện TLS handshake tới backend HTTP nên thất bại; cần khớp backend protocol với dịch vụ thực.

**4. Hai ECS Healthy, weight 100 và 50, WRR chia traffic thế nào?**

Lý thuyết khoảng 2:1 khi có đủ request tương đồng. Thực tế phụ thuộc connection behavior, thuật toán và trạng thái của từng backend.

**5. Health check TCP thành công có chứng minh API truy vấn được RDS không?**

Không. TCP chỉ kiểm tra port/kết nối. Nên dùng HTTP readiness phù hợp và các metric/synthetic transaction để đánh giá ứng dụng.

**6. Vì sao cả nhóm ALB Unhealthy nhưng access log vẫn thấy request?**

ALB có cơ chế fail-open khi mọi backend cùng thất bại; hệ thống vẫn có thể chuyển request theo thuật toán. Cần xử lý nguyên nhân chung và giám sát lỗi ứng dụng.

**7. Vì sao một HTTP health check nhận 403 nhưng người dùng hợp lệ vẫn gọi API được?**

Probe có thể bị chặn bởi authentication, filter IP hoặc Host header; cần dùng endpoint health tối giản và đúng method/path/Host.

**8. Có nên gắn IP tĩnh của ECS vào DNS để client tự chuyển sang máy khác không?**

Thông thường nên để DNS CNAME trỏ tới ALB; ALB xử lý phân phối và health check. DNS TTL và cache không thể thay thế failover backend.

**9. NLB có thể dùng server group kiểu IP để kết nối backend on-premises không?**

Có trong các kịch bản và điều kiện hỗ trợ với **private IP** và đường kết nối mạng thực tế như CEN; không hỗ trợ thêm địa chỉ public bất kỳ làm IP backend.

**10. Khi scale-in hoặc rolling deployment, health check có thay thế connection draining không?**

Không. Health check quyết định khả năng nhận traffic mới; draining/graceful shutdown giúp xử lý các kết nối/request đã tồn tại theo cơ chế dịch vụ.

## 16. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **ALB** | Application Load Balancer, cân bằng tải Layer 7 cho HTTP/HTTPS và tính năng liên quan |
| **NLB** | Network Load Balancer, cân bằng tải Layer 4 cho TCP/UDP và các protocol hỗ trợ |
| **CLB** | Classic Load Balancer, sản phẩm SLB thế hệ truyền thống |
| **Listener** | Thành phần nhận protocol/port của request phía client |
| **Forwarding rule** | Quy tắc chọn xử lý request và server group |
| **Backend server group** | Tập backend tham gia cân bằng tải và thông số điều phối |
| **Weight** | Trọng số phân phối lưu lượng trong thuật toán hỗ trợ |
| **WRR** | Weighted Round Robin, round robin có trọng số |
| **WLC** | Weighted Least Connections, phân phối theo tải kết nối và weight |
| **Health check** | Probe đánh giá trạng thái backend theo điều kiện định trước |
| **Healthy threshold** | Số lần probe thành công liên tiếp để chuyển Healthy |
| **Unhealthy threshold** | Số lần probe thất bại liên tiếp để chuyển Unhealthy |
| **Fail-open** | Khi mọi backend Unhealthy, một số LB vẫn tiếp tục forward theo chính sách |
| **Connection draining** | Cơ chế cho phép kết nối/request đang chạy hoàn tất khi rút backend |
| **CNAME** | Bản ghi DNS ánh xạ một tên miền tới DNS name khác |
| **TLS termination** | Giải mã TLS tại load balancer trước khi xử lý request |
| **End-to-end HTTPS** | Mã hóa cả client→LB và LB→backend theo hỗ trợ sản phẩm |
| **Readiness** | Trạng thái ứng dụng sẵn sàng tiếp nhận request mới |
| **Liveness** | Tín hiệu tiến trình ứng dụng còn hoạt động |
| **LCU** | Load Balancer Capacity Unit, đơn vị tính phí/năng lực của một số loại LB |

## Tài liệu tham khảo chính thức

Các nguồn được đối chiếu với tài liệu Alibaba Cloud cập nhật trong năm **2026**. Cấu hình, tính năng, giá và giới hạn có thể khác giữa Region/edition; khi triển khai cần đọc đúng hướng dẫn của phiên bản đang dùng.

1. [Application Load Balancer – What is ALB?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb).
2. [ALB – Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group).
3. [ALB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).
4. [ALB – Listener forwarding rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-forwarding-rules-for-a-listener).
5. [ALB – End-to-end HTTPS encryption](https://www.alibabacloud.com/help/en/slb/application-load-balancer/end-to-end-data-transfer-over-https).
6. [ALB – Configure a CNAME record](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb).
7. [ALB – Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).
8. [ALB – Error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description).
9. [NLB – Server groups](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-a-server-group).
10. [NLB – Health check overview](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-overview/).
11. [NLB – Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-health-check-exception-troubleshooting-method).
12. [CLB – Listeners](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/listener-overview/).
13. [CLB – Server groups](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/backend-server-overview).
14. [CLB – Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/configure-and-manage-health-checks).
15. [CLB – Health check FAQs](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/support/faq-about-health-checks).

**Ghi nhớ:** Muốn load balancer phục vụ ổn định, cần đúng cả **đường vào** (DNS/listener), **đường chuyển tiếp** (rule/server group/port/protocol), **tín hiệu sức khỏe** (probe/threshold), **đường mạng và quyền truy cập** (VPC/SG/TLS), cùng **quan sát thực tế** (log/metric và kiểm thử lỗi). Một trạng thái Healthy trên dashboard chỉ là một phần của bằng chứng hệ thống đang phục vụ tốt.
