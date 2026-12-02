# Session persistence, connection draining và giới hạn kết nối trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud bằng các dịch vụ như VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện. Khi lưu lượng được đặt sau **Server Load Balancer (SLB)**, một ứng dụng không chỉ cần đưa request tới máy đang khỏe, mà còn phải xử lý ba câu hỏi: **người dùng có cần quay lại cùng backend không, làm cách nào ngừng một backend mà không cắt các request đang xử lý, và hệ thống có chịu được số lượng request/kết nối đang tăng không?**

Ba nhóm cơ chế tương ứng là **session persistence** (sticky session), **connection draining** (rút kết nối trước khi ngừng phục vụ) và **connection capacity/limits** (khả năng xử lý kết nối). Chúng tương tác với nhau nhưng giải quyết các vấn đề khác nhau. Chọn và kiểm thử đúng cả ba giúp hệ thống cân bằng tải có tính sẵn sàng, khả năng mở rộng và chi phí vận hành phù hợp.

> Bài thuộc chương **DNS và cân bằng tải**. Phần hướng dẫn tập trung vào Application Load Balancer (**ALB**), Network Load Balancer (**NLB**) và Classic Load Balancer (**CLB**) của Alibaba Cloud. Tính năng, thời gian chờ và hạn mức thay đổi theo loại sản phẩm, phiên bản, Region và chế độ triển khai; phải kiểm tra cấu hình thực tế trước khi thay đổi hệ thống production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **application session**, **TCP connection**, **HTTP keep-alive** và **sticky session** trên load balancer.
2. Giải thích cookie persistence của ALB/CLB và thuật toán source-IP hashing của NLB, cũng như các giới hạn khi backend thay đổi.
3. Tổ chức quy trình rút backend bằng **health check**, **ngừng nhận request mới**, **connection draining** và **graceful shutdown** tại ứng dụng.
4. Phân biệt **QPS/RPS**, **CPS** (new connections/second), **concurrent connections**, băng thông, timeout và **LCU** dùng để tính phí.
5. Thiết kế bài kiểm thử sticky session, request chậm, WebSocket và tải kết nối; biết các số liệu CloudMonitor nên quan sát.
6. Chọn cơ chế phù hợp cho website có đăng nhập, API stateless, ứng dụng TCP/gRPC và quy trình rolling update nhiều Zone.
7. Chẩn đoán nguyên nhân request mất session, bị ngắt trong lúc deploy hoặc không kết nối được khi lưu lượng tăng.

## 2. Các lớp cần phân biệt: DNS, load balancer, TCP và phiên ứng dụng

Giả sử `app.example.com` được cấu hình bằng **CNAME** trỏ đến tên miền ALB. Hai ECS `app-a` và `app-b` xử lý các request HTTP, còn dữ liệu đăng nhập/giỏ hàng được lưu trong một kho dùng chung.

~~~mermaid
flowchart TB
    C["Browser / API client"] -->|"Tra DNS app.example.com"| DNS["DNS: CNAME tới tên miền ALB"]
    DNS -->|"Phân giải địa chỉ dịch vụ"| LB["ALB HTTPS listener :443"]
    C -->|"HTTPS: nhiều request / connection"| LB
    subgraph VPC["VPC trong một Region"]
      LB --> SG["ALB server group"]
      SG --> A["ECS app-a — Zone A"]
      SG --> B["ECS app-b — Zone B"]
      A --> SH["Redis / database lưu session dùng chung"]
      B --> SH
    end
    OBS["CloudMonitor + access log + application metrics"] -.-> LB
    OBS -.-> A
    OBS -.-> B
~~~

| Khái niệm | Cấp hoạt động | Ý nghĩa |
| --- | --- | --- |
| **DNS record và TTL** | Phân giải tên miền | Xác định địa chỉ load balancer mà client tìm đến; không lưu trạng thái phiên đăng nhập và không buộc request đến một ECS. |
| **Load-balancing algorithm** | Listener/server group | Chọn backend bằng round robin, weighted round robin, least connections, hash hoặc cơ chế khác mà sản phẩm hỗ trợ. |
| **Session persistence (stickiness)** | Quy tắc chọn backend | Cố gắng gửi các request liên tiếp của cùng một client tới cùng backend khi điều kiện persistence còn hợp lệ. |
| **TCP connection** | Giao vận | Kết nối nguồn/đích/port/protocol; một kết nối HTTP keep-alive có thể xử lý nhiều request, đặc biệt HTTP/2 có multiplexing. |
| **Application session** | Ứng dụng | Trạng thái giỏ hàng, đăng nhập, giao dịch hoặc ngữ cảnh người dùng, thường được định danh bởi token/cookie ứng dụng. |
| **Health check** | Load balancer và backend | Phát hiện backend phù hợp để tiếp nhận lưu lượng; không kiểm chứng toàn bộ nghiệp vụ nếu endpoint kiểm tra quá đơn giản. |
| **Connection draining** | Thay đổi vòng đời backend | Cho phép request/kết nối đã thiết lập có khoảng thời gian hoàn thành khi backend ngừng nhận lưu lượng mới. |
| **Graceful shutdown** | Chính ứng dụng/OS | Dừng nhận công việc mới, hoàn thành việc đang xử lý, đóng socket và giải phóng tài nguyên trước khi tiến trình thoát. |

**Ví dụ phân biệt:** người dùng đăng nhập bằng cookie `SESSION_ID` của ứng dụng, trong khi ALB có thể thêm cookie `SERVERID` để ghi nhớ backend. Hai cookie có mục đích khác nhau. Nếu `app-a` ngừng hoạt động, ALB có thể chuyển request sang `app-b`; nếu state của `SESSION_ID` chỉ được lưu trong RAM của `app-a`, người dùng vẫn mất phiên dù ALB hoạt động đúng.

**DNS không thực hiện connection draining.** Giảm TTL hay chuyển CNAME có thể ảnh hưởng các lần phân giải tên về sau; kết nối TCP, DNS cache và phiên đang mở không biến mất hoặc được di chuyển đồng bộ chỉ vì bản ghi DNS thay đổi. Để đổi backend phía sau **một** load balancer đang chạy, thao tác trên server group và chính sách draining thích hợp.

## 3. Session persistence: giữ request của một client về cùng backend

### 3.1. Vì sao cần sticky session?

Xét một ứng dụng phiên đăng nhập được lưu trong bộ nhớ của từng ECS:

~~~text
Request 1: Client A -> ALB -> app-a -> tạo trạng thái session trong RAM app-a
Request 2: Client A -> ALB -> app-b -> app-b không có trạng thái đó
Kết quả: có thể bị yêu cầu đăng nhập lại hoặc mất giỏ hàng
~~~

Bật sticky session có thể giảm hiện tượng này khi backend **còn hoạt động** và client giữ được định danh persistence. Tuy nhiên, khi một backend bị lỗi, bị rút khỏi server group hoặc hết hạn cookie, request có thể được gửi sang backend khác. Vì vậy:

- **Sticky session là tối ưu định tuyến theo phiên**, không phải cơ chế bảo đảm tính bền vững của dữ liệu phiên.
- Với production có yêu cầu HA/rolling deploy, ưu tiên **stateless app server**; dùng signed token khi phù hợp hoặc lưu session trong kho dữ liệu dùng chung như Redis/database, với TTL, mã hóa và HA.
- Nếu ứng dụng bắt buộc có state cục bộ (ví dụ WebSocket session), cần thiết kế reconnect, resume và đồng bộ thông tin cần thiết khi backend thay đổi.

### 3.2. ALB: cookie insert và cookie rewrite

ALB phân phối request L7 (HTTP/HTTPS/QUIC theo listener hỗ trợ). Với **server group loại Server/IP** và ALB edition hỗ trợ, bật session persistence tại **ALB → Server Groups → Edit Server Group → Session Persistence**, sau đó chọn phương thức cookie:

| Phương thức | Cách hoạt động | Cần cấu hình |
| --- | --- | --- |
| **Insert Cookie** | ALB chèn `SERVERID`; theo tài liệu hiện hành, ALB còn chèn `SERVERCORSID` có thuộc tính `SameSite=None` phục vụ các kịch bản cross-origin. Những request tiếp theo gửi cookie phù hợp sẽ được định tuyến về backend đã ghi nhận. | Bật persistence và đặt **Session Persistence Timeout**; thời gian hợp lệ được tài liệu nêu là **1–86.400 giây**. |
| **Rewrite Cookie** | Backend phát hành một cookie có tên do ứng dụng chọn; ALB viết lại giá trị cookie để sử dụng cho việc định tuyến các request sau. | Chỉ định **Cookie Name** trong ALB; backend phải chủ động tạo cookie và quản lý vòng đời của nó. |

Ví dụ với insert cookie:

~~~text
Client                         ALB                         app-a
  | GET /cart -----------------> |                            |
  |                              | ------ GET /cart ---------->|
  | <--- Response + SERVERID ----|<--------- Response ---------|
  |                              |                            |
  | GET /checkout                |                            |
  | Cookie: SERVERID=... ------> | ------ GET /checkout ------>|
  | <--------- Response ---------|<--------- Response ---------|
~~~

**Giới hạn và lưu ý quan trọng của ALB:**

- **ALB Extensible Edition không hỗ trợ session persistence** theo tài liệu hiện hành. Với Basic/Standard/WAF-enabled cần kiểm tra tính năng và giới hạn theo phiên bản đang sử dụng.
- Session persistence không hỗ trợ khi **cross-zone load balancing bị tắt** trong server group tương ứng. Cần xem lại thiết kế Zone nếu vừa muốn bám backend vừa muốn tối ưu route cùng Zone.
- Không cần thiết lập persistence cho **Function Compute server group** theo cơ chế này.
- Nếu timeout quá dài, client cũ liên tục đến các backend cũ, gây **mất cân bằng tải** khi tăng số backend; quá ngắn có thể làm mất hiệu quả stickiness.
- Cookies của ALB chỉ có tác dụng nếu client **lưu và gửi lại cookie**; API client tự viết, curl, cross-origin credentials hoặc cookie policy của browser đều có thể ảnh hưởng.
- Nếu backend đang không khỏe, load balancer có thể phải định tuyến khác; **không giả định cookie còn hiệu lực sẽ buộc ALB gửi request vào backend đã hỏng**.

### 3.3. CLB: bám theo IP hoặc cookie tùy listener

Trong **Classic Load Balancer**, cơ chế persistence phụ thuộc tầng listener:

| CLB listener | Cơ chế | Giới hạn thời gian theo FAQ |
| --- | --- | --- |
| **TCP/UDP (L4)** | Bám backend dựa trên **source IP** của client. | Tối đa **3.600 giây** cho persistence L4 theo tài liệu FAQ. |
| **HTTP/HTTPS (L7)** | **Cookie insert** hoặc **cookie rewrite** tương tự nguyên tắc ALB. | Insert cookie **1–86.400 giây**; rewrite cookie do ứng dụng quản lý vòng đời. |

Một số tình huống cần kiểm tra riêng cho CLB:

- Với HTTP/HTTPS cookie insertion, các phản hồi **4xx** có thể không chèn cookie theo cách mong đợi.
- Một luồng **302 redirect** có thể làm thay đổi `SERVERID` hoặc khiến kiểm thử bị hiểu nhầm.
- Source IP persistence không giúp phân biệt nhiều người dùng nằm sau **cùng một NAT proxy**; tất cả có thể bị hút về cùng backend, gây lệch tải.
- L4 persistence **không dựa trên user session cookie** và không bảo đảm trạng thái đăng nhập ở tầng ứng dụng.

### 3.4. NLB: connection affinity và thuật toán hash ở L4

**Network Load Balancer** hoạt động ở L4. Với server group loại và listener tương ứng, lựa chọn thuật toán phân phối có thể gồm:

- **Source IP Hashing**: dùng consistent hashing theo **source IP**; request/connection cùng source IP có xu hướng được chọn về cùng backend.
- **Four-element Hashing**: hash bốn trường **source IP, destination IP, source port, destination port**, thích hợp phân phối theo luồng kết nối.
- **Round Robin / Weighted Round Robin**: phân phối lần lượt hoặc theo trọng số; không cam kết cùng client quay về cùng máy.
- **QUIC ID Hashing**: dùng QUIC Connection ID trong kịch bản được hỗ trợ.

Tại NLB Console, vào **NLB → Server Groups → Create/Edit → Scheduling Algorithm** và chọn thuật toán theo giao thức, phiên bản, server group. Đừng diễn giải `Source IP Hashing` như một HTTP cookie: NLB không cần đọc `SESSION_ID` hay `SERVERID` ở L7 để áp dụng thuật toán này.

**Giới hạn của affinity theo IP:** hai người dùng ở công ty có thể chia sẻ một public IP do NAT; địa chỉ IP của một người dùng có thể đổi khi chuyển Wi-Fi/4G hoặc dùng proxy; danh sách backend và trọng số có thể đổi khi scale. Do đó hash theo IP không phải danh tính ứng dụng và không bảo đảm liên kết backend bất biến.

### 3.5. Chọn cách giữ trạng thái

| Bài toán | Gợi ý |
| --- | --- |
| Website cũ lưu session trên từng ECS | Có thể bật ALB/CLB cookie persistence trong giai đoạn chuyển đổi, nhưng cần lộ trình tách session state khỏi bộ nhớ máy. |
| API REST stateless, token xác thực độc lập | Thường **không cần** session persistence; ưu tiên phân tải đều và mở rộng backend. |
| WebSocket/long polling | Một kết nối đã mở thường cố định vào một backend; cần thiết kế reconnect và khôi phục state sau khi ngắt, đồng thời chọn draining timeout thích hợp. |
| Dịch vụ TCP nhiều kết nối ngắn | Chọn NLB, đánh giá source IP/four-tuple hashing và phân bố thực tế theo NAT. |
| Ứng dụng stateful yêu cầu không mất giỏ hàng sau failover | Lưu state dùng chung và kiểm thử failover; **sticky session một mình không đáp ứng yêu cầu**. |

## 4. Connection draining: rút backend mà giảm gián đoạn

### 4.1. Draining có tác dụng gì?

Khi cần vá lỗi, nâng cấp ECS, đổi container image hoặc thu hẹp server group, nếu loại backend rồi đóng tiến trình ngay lập tức, một số HTTP request, WebSocket hoặc kết nối TCP đang chạy có thể bị cắt. **Connection draining** cho backend đã nhận công việc một **khoảng thời gian rút kết nối**, đồng thời tránh giao công việc mới cho backend sắp dừng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant LB as ALB/NLB
    participant A as app-a (đang rút)
    participant B as app-b (healthy)
    C->>LB: Request 1 (xử lý chậm)
    LB->>A: Chuyển Request 1
    Note over LB,A: Bắt đầu draining / remove backend
    C->>LB: Request 2 mới
    LB->>B: Chuyển Request 2
    A-->>LB: Hoàn thành Request 1 nếu kịp timeout
    LB-->>C: Response 1
    B-->>LB: Hoàn thành Request 2
    LB-->>C: Response 2
    Note over A: Hết draining timeout hoặc hoàn tất rồi dừng an toàn
~~~

Thời gian draining cần đủ để công việc đã nhận hoàn tất, nhưng không được vô hạn. Nếu timeout hết trong khi kết nối vẫn chạy, load balancer **có thể chủ động đóng kết nối**. Vì vậy draining là **giới hạn thời gian chuyển tiếp**, không phải cam kết mọi request dài đều thành công.

### 4.2. ALB: cấu hình và giới hạn

Theo tài liệu ALB hiện hành:

- **Standard** và **WAF-enabled ALB** hỗ trợ connection draining; **Basic** và **Extensible Edition** không hỗ trợ.
- Cấu hình ở **ALB → Server Groups → Edit Server Group → Advanced Settings → Connection Draining**.
- **Connection Draining Timeout** cho phép **0–900 giây**, mặc định **300 giây** trong phần cấu hình server group được tài liệu mô tả. Giá trị **0** nghĩa là cắt kết nối ngay.
- Hỗ trợ xử lý các phiên **HTTP** và **WebSocket**; không áp dụng cho server group loại Function Compute theo tính năng này.
- ALB áp dụng draining khi **gỡ backend** hoặc khi **health check lỗi do vấn đề của backend**. Không suy diễn mọi lần sửa cấu hình server group đều kích hoạt đúng chu trình draining.
- Với request HTTP, nên đặt **draining timeout lớn hơn connection request timeout** của listener, để request đang thực thi có cơ hội hoàn thành trước khi ALB cắt phiên.

Ví dụ: API có các request dài tối đa khoảng 45 giây và listener request timeout 60 giây. Một draining timeout **90 giây** là điểm bắt đầu hợp lý để **thử nghiệm**, có thêm dự phòng cho độ trễ mạng và giải phóng tài nguyên. Đây không phải giá trị bắt buộc của Alibaba Cloud; lựa chọn cuối cùng phải dựa trên phân bố request duration và kiểm thử.

### 4.3. NLB: draining cho kết nối TCP/UDP

Với NLB, bật connection draining tại **NLB → Server Groups → Edit** cho loại backend phù hợp:

- Mặc định **disabled**.
- Khi bật, đặt timeout **0–900 giây**; **0** là ngắt ngay.
- Khi backend bị gỡ hoặc fail health check, NLB ngừng đưa **kết nối mới** đến backend; kết nối hiện có được duy trì theo chính sách draining.
- Nếu **disabled**, tài liệu NLB hiện hành cho biết NLB **không chủ động cắt các kết nối đang tồn tại ngay lập tức**; chúng có thể duy trì đến khi client đóng hoặc session hết hạn. Bật draining thêm **mốc thời gian tối đa** để chủ động đóng sau khi hết hạn.

Với giao thức **WebSocket**, TCP dài hạn hoặc streaming nhiều phút, một timeout ngắn có thể làm ngắt client. Ngược lại, timeout quá dài có thể khiến việc loại backend/giải phóng tài nguyên kéo dài. Cần kết hợp **reconnect/backoff ở client**, giao thức resume và **giám sát số connection còn mở**.

### 4.4. Draining tại load balancer khác graceful shutdown tại ứng dụng

Một quy trình rolling update có thể theo thứ tự:

1. **Chuẩn bị backend mới**: khởi động phiên bản mới, xác minh health check, dependencies và năng lực xử lý.
2. **Mở rộng server group**: thêm backend mới và đợi trạng thái healthy; nếu có sticky session, quan sát việc client cũ vẫn còn được định tuyến vào backend cũ.
3. **Đưa backend cũ vào trạng thái rút**: chủ động loại/điều chỉnh backend trong server group theo quy trình sản phẩm, kiểm tra draining bắt đầu.
4. **Ngừng nhận công việc mới trong ứng dụng**: thiết kế readiness/HTTP shutdown, ngừng lấy job mới từ queue, không bắt đầu transaction dài không cần thiết.
5. **Đợi request và kết nối đang chạy**: quan sát số request in-flight, active connections, error rate và timeout.
6. **Dừng tiến trình/giải phóng ECS hoặc container**: chỉ khi đã hết tải cần giữ hoặc thời hạn grace period cho phép.
7. **Xác nhận sau triển khai**: kiểm tra p95/p99 latency, tỷ lệ lỗi, số kết nối bị reset, session/logout và logging.

**Đặc biệt với Kubernetes ACK:** thời gian `terminationGracePeriodSeconds`, `preStop`, readiness probe và quy trình cập nhật Endpoint/target của load balancer phải phối hợp với draining timeout. Không đặt grace period 10 giây rồi giả định ALB có 120 giây để chờ request nếu container đã bị terminate sau 10 giây.

### 4.5. Tương tác giữa persistence và draining

Giả sử client đang có cookie sticky tới `app-a`. Khi `app-a` bắt đầu draining, ALB cần ngừng cấp việc mới cho backend đó theo hành vi sản phẩm; các request mới có thể phải đến `app-b`. Nếu session chỉ có trong RAM `app-a`, client sẽ mất trạng thái ngay lúc chuyển. Vì vậy:

- Draining giúp **hoàn tất công việc hiện tại**, không **di chuyển dữ liệu session**.
- Sticky session giúp **giữ vị trí xử lý request mới khi backend còn hợp lệ**, không **phục hồi phiên sau khi backend bị rút**.
- Session store dùng chung, idempotency key, retry có kiểm soát và thiết kế checkpoint giải quyết những bài toán mà hai tính năng trên không tự xử lý được.

## 5. Giới hạn kết nối: các chỉ số không thể thay thế nhau

### 5.1. RPS/QPS, CPS và concurrent connections

| Chỉ số | Ký hiệu | Đơn vị | Ý nghĩa |
| --- | --- | --- | --- |
| **Requests per second / Queries per second** | RPS/QPS | request/s | Số request HTTP/HTTPS được xử lý mỗi giây. |
| **New connections per second** | CPS | connection/s | Tốc độ thiết lập TCP/UDP connection mới trong một giây. |
| **Concurrent connections** | CC | connection | Số kết nối hiện đang được xử lý tại một thời điểm. |
| **Active connections** | — | connection | Thường là TCP ở trạng thái `ESTABLISHED` theo định nghĩa metric của sản phẩm. |
| **Inactive connections** | — | connection | Các kết nối TCP không ở `ESTABLISHED` và/hoặc UDP được thống kê tùy metric. |
| **Bytes transferred/bandwidth** | — | byte, bit/s | Lượng dữ liệu và tốc độ truyền; ảnh hưởng hiệu năng/cước. |
| **Connection/request timeout** | — | giây | Khi kết nối rỗi hoặc request chậm, load balancer/ứng dụng có thể ngắt. |
| **LCU (Load Balancer Capacity Unit)** | LCU | đơn vị quy đổi để tính phí | Đo mức sử dụng theo nhiều chiều; **LCU billing không đồng nghĩa giới hạn kỹ thuật cứng**. |

**Ví dụ định lượng:** 1.000 connection mới mỗi giây, mỗi connection sống trung bình **120 giây** thì mức đồng thời ở trạng thái ổn định xấp xỉ:

\[
\text{CC} \approx \text{CPS} \times \text{mean connection lifetime}
= 1{,}000 \times 120 = 120{,}000.
\]

Đây là cách ước tính theo **Little's Law** khi lưu lượng tương đối ổn định, chứ không phải quota của Alibaba Cloud. Nếu dùng HTTP/2 multiplexing hoặc HTTP keep-alive, **một TCP connection có thể vận chuyển nhiều request**: hệ thống có thể đạt **QPS cao nhưng CPS thấp**. Nếu client mở/đóng TCP liên tục thì CPS tăng dù QPS không đổi.

Ngược lại, 10.000 WebSocket đang mở có thể làm **concurrent connections cao** dù số request HTTP mới rất thấp. Không thể dự đoán khả năng chịu tải chỉ bằng một chỉ số.

### 5.2. Giới hạn sản phẩm và cấu hình cần tra cứu

| Sản phẩm/đặc điểm | Giá trị tham khảo từ tài liệu chính thức | Cần hiểu đúng |
| --- | --- | --- |
| **ALB upgraded**, giới hạn connection đến **một backend/IP** trong **một Zone** | **250.000 concurrent connections**, theo trang quota ALB hiện hành | Giới hạn áp dụng cho upgraded ALB; vượt có thể gây lỗi phân bổ port. Phân phối thêm backend/IP giúp giảm tải lên một đích. |
| **ALB listener** idle connection timeout | **1–600 giây**, mặc định **15 giây** theo listener docs hiện hành | Idle timeout không phải session cookie timeout hay draining timeout. |
| **ALB listener** connection request timeout | **1–600 giây** trong advanced settings | Giới hạn thời gian request, phải phối hợp với request lâu và draining. |
| **ALB server group** insert-cookie persistence | **1–86.400 giây** | Hết hạn sticky không có nghĩa application session hết hạn theo cùng thời điểm. |
| **ALB Standard/WAF** connection draining | **0–900 giây**, mặc định **300 giây** | Trên server group; không hỗ trợ ở Basic/Extensible theo tài liệu hiện hành. |
| **NLB** connection draining | **0–900 giây**, mặc định tắt | Khi bật, timeout giới hạn thời gian giữ kết nối sau khi rút backend. |
| **NLB per VIP**, khả năng hiệu năng tối đa công bố | **200.000 new connections/s**, **5.000.000 concurrent connections** trên mỗi VIP | Giá trị cực đại của thiết kế tự mở rộng, không phải số được bảo đảm ngay lập tức cho mọi tài khoản, Region hoặc workload. |
| **CLB** persistence | L4 source-IP tối đa **3.600 giây**, L7 insert cookie tối đa **86.400 giây** | Khả năng kết nối CLB phụ thuộc **instance specification** và loại listener; tra thông số của instance thật. |

NLB có thể tự mở rộng năng lực VIP theo tải; theo tài liệu, tổng khả năng instance phụ thuộc số Zone/VIP, nhưng **thời gian scale, quota tài khoản, loại listener, đường truyền, bộ xử lý TLS và năng lực backend** đều có thể trở thành điểm nghẽn sớm hơn. Không sử dụng giá trị **5 triệu** như một SLA bảo đảm cho bất kỳ bài test đơn lẻ nào.

**ALB upgraded:** các instance tạo từ 25/02/2025 mặc định dùng kiến trúc upgraded theo thông báo sản phẩm; kiểm tra trạng thái instance hiện có trước khi áp hạn mức/quy tắc dành riêng cho upgraded ALB.

### 5.3. Hệ số LCU khác hạn mức kết nối

ALB/NLB có thể tính phí bằng các **LCU** dựa trên mức sử dụng theo các chiều như:

- **New connections**: cao khi client tạo nhiều kết nối ngắn.
- **Concurrent connections**: cao với keep-alive, TCP session, WebSocket tồn tại lâu.
- **Processed bytes**: cao khi truyền file, hình ảnh hoặc streaming.
- **Rule evaluations** (ALB): tăng khi nhiều rule được đánh giá, theo quy tắc sản phẩm.

Không suy ra rằng “LCU cho 3.000 connections” nghĩa là load balancer chỉ cho tối đa 3.000 kết nối. **Hệ số LCU là đơn vị quy đổi chi phí**, còn **capacity/quota** là giới hạn kỹ thuật riêng và phải đọc bảng quota tương ứng. Dự toán cần xem **giờ cao điểm** thay vì chỉ dùng tổng request mỗi ngày.

### 5.4. Thiết kế tránh cạn kết nối ở tầng backend

Ngay cả khi ALB/NLB chưa chạm mức giới hạn, backend có thể nghẽn vì:

- **File descriptors** hoặc `ulimit -n` quá nhỏ; tiến trình không nhận thêm socket.
- **Thread/event-loop/worker pool** bị bão hòa, request queue tăng.
- **Database connection pool** hết số kết nối; request đang chờ DB làm tăng concurrency.
- **Keep-alive/idle timeout** không phối hợp giữa client, LB và backend; tạo nhiều socket chờ.
- **Source-port exhaustion/SNAT**, nhất là luồng qua NAT hoặc ít backend IP.
- **Một backend bị dồn tải** do sticky session quá dài hoặc nhiều client cùng IP qua proxy.
- **Timeout/retry storm**: client đồng loạt retry khi backend chậm khiến CPS/QPS tăng hơn tải gốc.

Ví dụ: ALB khỏe nhưng mỗi ECS chỉ có 100 DB connections. Với 8.000 request đồng thời cần DB, pool có thể trở thành nút thắt ngay cả khi ALB hỗ trợ hàng trăm nghìn connection. Hãy đo thời gian chờ DB pool và hạn chế concurrency ở ứng dụng, đồng thời scale backend/DB đúng chỗ.

## 6. Thiết kế mẫu: API đa Zone và rolling deployment

### 6.1. Kiến trúc được đề xuất

~~~mermaid
flowchart TB
  User["Browser / API / WebSocket"] --> DNS["DNS: app.example.com\nCNAME tới ALB domain"]
  DNS --> ALB["Internet-facing ALB\nHTTPS listener :443"]
  ALB --> G["Server Group\nhealth check + draining"]
  subgraph VPC["VPC cùng Region, nhiều Zone"]
    G --> A["ECS app-a\nZone A"]
    G --> B["ECS app-b\nZone B"]
    G --> C["ECS app-c\nZone B"]
    A --> S["Session state / cache dùng chung"]
    B --> S
    C --> S
    A --> DB["RDS theo cấu hình HA"]
    B --> DB
    C --> DB
  end
  MON["CloudMonitor + SLS access logs + alerting"] -.-> ALB
  MON -.-> G
~~~

Quyết định đề xuất:

- **DNS:** dùng CNAME trỏ đến **tên miền ALB** theo hướng dẫn Alibaba Cloud; không hard-code VIP động vào record A khi sản phẩm không khuyến nghị.
- **Session:** với REST API có access token và stateless backend, để **persistence off**; nếu ứng dụng cần stickiness tạm thời, bật **insert cookie** với timeout gần thời lượng phiên nghiệp vụ và kiểm thử sự phân tải.
- **Draining:** bật trên server group hỗ trợ; chọn timeout dựa trên **request duration p99** và hành vi WebSocket.
- **Health check:** dùng endpoint `/healthz` hoặc readiness phản ánh khả năng tiếp nhận request; không đưa các truy vấn nặng làm health check.
- **Capacity:** theo dõi CPS, CC, QPS, request duration, 4xx/5xx, timeout và backend load; thiết lập ngưỡng cảnh báo và kịch bản scale.
- **Khôi phục:** backend mới phải có cấu hình, schema, session store và kết nối DB cần thiết trước khi nhận production traffic.

### 6.2. Tình huống thay thế một ECS khi đang có 500 session

Giả sử `app-a` phục vụ 500 session; một số client đang WebSocket 10 phút, phần lớn request dưới 2 giây.

1. Thêm `app-c`, đợi health check khỏe và quan sát số request mới.
2. Bật draining 120 giây như một **giả định thử nghiệm**; đặt application graceful shutdown phù hợp, **dài hơn khoảng rút kết nối khi hạ tầng chạy cho phép**.
3. Đưa `app-a` ra khỏi khả năng nhận request mới.
4. Quan sát `app-a` còn bao nhiêu connection; các WebSocket 10 phút có thể bị đóng ở 120 giây, nên client cần reconnect sang `app-b`/`app-c`.
5. Vì session state được lưu dùng chung, request chuyển backend không làm mất đăng nhập; nếu chỉ lưu tại `app-a` thì 500 session có thể gặp lỗi dù draining hoàn tất.
6. Khi hoàn thành, kiểm tra 5xx/timeout, tỷ lệ reconnect, kết nối bị drop và khả năng rollback.

Không nên đặt draining **900 giây** theo thói quen “càng dài càng tốt”. Chọn thời gian theo đặc điểm traffic, chính sách deploy, hiệu năng hệ thống và khả năng duy trì backend cũ.

## 7. Thực hành ALB: cấu hình, kiểm thử sticky session và draining

### 7.1. Môi trường lab

Chuẩn bị một ALB edition có hỗ trợ cả hai tính năng (ví dụ **Standard ALB**), một HTTPS/HTTP listener, server group loại **Server** và hai ECS `ecs-a`, `ecs-b` ở VPC cùng Region, tốt nhất khác Zone. Cả hai ECS trả về **backend ID** khác nhau trên endpoint `/backend`.

Ví dụ response khi được gửi tới `ecs-a`:

~~~json
{
  "backend": "ecs-a",
  "instance": "10.20.1.10",
  "requestId": "example-request-1"
}
~~~

Response mẫu từ `ecs-b` sẽ có `"backend": "ecs-b"`. Tên miền thử nghiệm `app.example.com` và các địa chỉ private chỉ minh họa; thay bằng tài nguyên lab hợp lệ, dùng HTTPS/TLS đúng chứng chỉ.

**Quyền và chi phí:** tài khoản cần quyền RAM cho ALB, server group, listener và ECS; kiểm soát security group chỉ cho phép traffic ALB tới backend port; bảo đảm không đưa ứng dụng lab đang thử nghiệm ra public mà thiếu xác thực. ALB và ECS có thể phát sinh phí ngay cả khi không có request.

### 7.2. Bước 1 — Kiểm thử baseline khi không bật sticky

1. Đưa hai backend vào server group với trọng số bằng nhau, đợi health check **healthy**.
2. Chưa bật session persistence; dùng một client gọi liên tiếp endpoint `/backend`, **không** truyền cookie.
3. Ghi nhận `backend`, status code và header; với weighted round robin, request có thể được phân phối qua cả hai backend.
4. Không lấy **thứ tự xen kẽ tuyệt đối** làm tiêu chí pass: thuật toán, keep-alive, concurrency và trạng thái backend có thể ảnh hưởng kết quả.

~~~bash
# Thay URL bằng tên miền lab có chứng chỉ hợp lệ.
for i in 1 2 3 4 5 6 7 8; do
  curl --fail-with-body --silent --show-error \
    https://app.example.com/backend
  printf '\n'
done
~~~

### 7.3. Bước 2 — Bật cookie persistence

Trong ALB Console:

1. Chọn Region và đúng server group.
2. **Edit Server Group → Session Persistence → Enable**.
3. Chọn **Insert Cookie**; đặt timeout thử nghiệm, ví dụ **120 giây**.
4. Lưu và kiểm tra các request sau khi cấu hình. Nếu muốn **Rewrite Cookie**, phải để ứng dụng phát hành cookie thích hợp và khai báo tên đúng ở ALB.
5. Không tắt cross-zone load balancing trong tình huống cần dùng persistence.

Dùng một **cookie jar** cho **cùng một client**:

~~~bash
# Ghi cookie ALB phát hành từ response đầu tiên.
curl --fail-with-body --silent --show-error \
  --dump-header headers.txt \
  --cookie-jar sticky.cookies \
  https://app.example.com/backend

# Gửi lại cookie đã lưu và cập nhật jar theo response.
for i in 1 2 3 4 5; do
  curl --fail-with-body --silent --show-error \
    --cookie sticky.cookies --cookie-jar sticky.cookies \
    https://app.example.com/backend
  printf '\n'
done

# Xem Set-Cookie trong response, chú ý không đăng cookie thật lên công khai.
grep -i '^set-cookie:' headers.txt
~~~

**Kết quả mong đợi:** trong lúc hai backend khỏe và cookie chưa hết hạn, các request dùng cùng cookie jar có xu hướng trả cùng `backend`. Hãy kiểm tra lại trên trình duyệt thật nếu ứng dụng dùng CORS, SameSite hoặc nhiều domain. Cookie `SERVERID` là thông tin hỗ trợ điều phối, **không** phải chứng chỉ xác thực người dùng; đừng dùng nó làm căn cứ cấp quyền ứng dụng.

### 7.4. Bước 3 — Kiểm thử draining với request chậm

Giả sử ứng dụng có endpoint `/slow?seconds=20` giữ request trong khoảng 20 giây và sau đó trả backend ID. Chỉ tạo endpoint này trong **lab** hoặc môi trường tải kiểm soát; không mở một API tùy ý giữ request dài cho người dùng Internet công cộng.

1. Trong server group, bật **Connection Draining** và đặt **60 giây** để thử (timeout listener phải phù hợp).
2. Gọi endpoint chậm từ một terminal và ghi lại thời điểm bắt đầu.
3. Trong khi request còn chạy, **remove `ecs-a`** hoặc thực hiện thao tác đưa nó khỏi nhóm đích theo quy trình sản phẩm. Đảm bảo request đang kiểm tra **thực sự được `ecs-a` xử lý**; nếu không, phép thử không chứng minh draining của `ecs-a`.
4. Gửi request `/backend` mới; kỳ vọng đi tới `ecs-b` khi `ecs-a` đã ngừng nhận tải mới.
5. Quan sát response request chậm có được trả trước khi hết timeout 60 giây không; kiểm tra CloudMonitor/ALB log và ứng dụng.
6. Lặp lại với thời gian xử lý dài hơn timeout để quan sát phản hồi lỗi/ngắt kết nối theo thiết kế; chỉ chạy trong lab an toàn.

~~~bash
# Thử request lâu. Không đặt --max-time thấp hơn thời gian app cần.
time curl --silent --show-error --max-time 40 \
  https://app.example.com/slow?seconds=20
~~~

**Không** giải phóng ECS hoặc kill tiến trình ngay lúc bắt đầu draining, vì điều đó có thể cắt request dù ALB vẫn có thời gian giữ kết nối. Khi test WebSocket, thêm kịch bản reconnect và ngắt kết nối có kiểm soát.

### 7.5. Bước 4 — Kiểm thử NLB/CLB theo mục tiêu phù hợp

Nếu dịch vụ là TCP/UDP thay vì HTTP:

- Tạo NLB server group có hai backend, chọn thuật toán `Source IP Hashing` và kiểm tra các client với **source IP khác nhau**, bao gồm client cùng NAT để thấy khả năng lệch tải.
- Bật connection draining của NLB, đặt timeout thử nghiệm rồi gỡ một backend trong lúc có kết nối TCP đang mở; quan sát thời gian đóng và retry.
- Với CLB HTTP/HTTPS, thực hiện kiểm thử `SERVERID`/cookie tương tự ALB; với CLB TCP/UDP, phân tích source-IP stickiness.

Đừng dùng `curl --cookie` để kiểm chứng affinity của một listener TCP thuần; công cụ và phép thử phải tương ứng **tầng giao thức**.

### 7.6. Bước 5 — Thu dọn

Sau lab, xác minh không có khách hàng hoặc DNS production phụ thuộc vào ALB. Xem dependency của backend/server group/listener, xóa tài nguyên thử theo quy trình được phép và kiểm tra hóa đơn, cảnh báo và access log. Không xóa ngay Redis, database, ECS hoặc những tài nguyên chung đang được ứng dụng khác dùng.

## 8. Giám sát giới hạn và lập kế hoạch tải

### 8.1. Những metric nên đặt lên dashboard

| Nhóm | Metric/quan sát gợi ý | Điều muốn phát hiện |
| --- | --- | --- |
| **Connection rate** | New connections/s (ví dụ NLB `InstanceNewConnection`) | Spike khi client retry, reconnect, DDoS, TLS handshake tạo tải. |
| **Concurrent connections** | ALB `LoadBalancerMaxConnection`, NLB `InstanceMaxConnection` | Tải các connection sống lâu, so với giới hạn và năng lực backend. |
| **Active/drop connections** | NLB `InstanceActiveConnection`, `InstanceDropConnection` | Socket đang mở và kết nối bị rơi bất thường. |
| **Requests và errors** | QPS, HTTP 4xx/5xx, backend response time | Ứng dụng nghẽn hoặc lỗi sau thay đổi cấu hình/rollout. |
| **Backend health** | Healthy/unhealthy host count, health-check failures | Backend chưa sẵn sàng hoặc mất tính đa Zone. |
| **Sticky behavior** | Phân bố request theo backend ID, session migration/relogin | Độ lệch tải do persistence, session store lỗi hoặc cookie không được gửi. |
| **Draining** | Active/in-flight requests trên backend cũ, socket resets và deploy duration | Backend bị kill sớm, timeout quá ngắn hoặc long-lived connection kéo dài. |
| **Capacity bottleneck** | CPU, memory, FD, app queue, DB pool waits, Redis errors | Nút thắt ở ECS/ACK/RDS trước khi đạt thông số load balancer. |
| **Cost** | LCU, processed bytes, EIP/public bandwidth, SLS log volume | Mức sử dụng khiến phí tăng và cấu hình vượt nhu cầu. |

NLB CloudMonitor có namespace **`acs_nlb`**; metric và chiều dimension (instance, listener, VIP/Zone) được tài liệu nêu cụ thể. Với ALB, dùng danh sách metric của ALB CloudMonitor đang áp dụng cho edition/instance. Khi dùng log access qua **Simple Log Service (SLS)**, tính cả chi phí lưu trữ, truy vấn và retention.

### 8.2. Xây dựng tải thử có căn cứ

Không chạy tải áp lực trên production hoặc tài nguyên không được phép. Thực hiện trong một môi trường lab đủ cách ly, tăng dần tải và ghi lại các biểu đồ:

1. **Baseline:** 1–10 client, request ngắn, kiểm tra status/route.
2. **Sticky load:** cùng cookie jar liên tục; so backend distribution khi thêm máy mới hoặc đổi trọng số.
3. **Keep-alive/HTTP2:** cùng QPS nhưng tái sử dụng kết nối để đo CPS và CC.
4. **Connection churn:** tạo/đóng kết nối liên tục để đánh giá CPS, TLS CPU và port churn.
5. **Long-lived connections:** WebSocket/gRPC/TCP, đánh giá concurrent connections, idle timeout và draining.
6. **Failure and rollout:** backend unhealthy, remove backend, deploy ACK/ECS; quan sát error/reconnect, DB pool, connection resets.
7. **Cost:** xem mức tăng LCU, băng thông và lưu log khi nâng tải.

Một bảng kết quả tối thiểu nên gồm:

| Thời điểm thử | QPS/RPS | CPS | CC | HTTP 5xx/drop | p95 latency | Healthy backends | Ghi chú |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline | Đo | Đo | Đo | Đo | Đo | Đo | Persistence off |
| Persistence on | Đo | Đo | Đo | Đo | Đo | Đo | Cookie 120s |
| Add backend | Đo | Đo | Đo | Đo | Đo | Đo | Quan sát tải lệch |
| Draining | Đo | Đo | Đo | Đo | Đo | Đo | Rút backend chậm |
| Long-lived | Đo | Đo | Đo | Đo | Đo | Đo | WebSocket/TCP |

Các ô “Đo” cần thay bằng số liệu thực tế thu được; tài liệu không tự đặt con số giả làm kết quả benchmark.

## 9. Khắc phục sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Cùng người dùng lúc vào `ecs-a`, lúc vào `ecs-b` | Persistence chưa bật, cookie bị bỏ, hết hạn, ALB edition không hỗ trợ, backend lỗi | Xem server group, cookie `SERVERID`/`SERVERCORSID`, health, CORS và domain |
| Browser giữ login được, curl cứ đổi backend | Curl mặc định không lưu và gửi lại cookie | Dùng `--cookie-jar` và `--cookie`, kiểm tra header |
| CLB HTTP 4xx/302 làm sticky có vẻ thất bại | Cookie insertion/redirect có hành vi đặc biệt | Xem response status, header và SERVERID; thử endpoint 200 và đối chiếu tài liệu CLB |
| Lưu lượng bị dồn vào một ECS | Cookie timeout dài, source IP hash gom client sau NAT, trọng số sai | Xem phân bố request theo backend, top source IP và session persistence |
| Sau khi gỡ backend, request đang chạy bị 502/reset | Draining không bật, timeout quá ngắn, ứng dụng đã dừng trước khi drain | So draining setting với app shutdown, listener timeout, thời điểm terminate |
| NLB tắt draining nhưng connection chưa ngắt sau remove | Theo mô hình NLB, connection cũ có thể sống đến khi client đóng/session expire | Nếu cần thời hạn chấm dứt rõ, bật draining và chọn timeout |
| WebSocket bị ngắt theo chu kỳ khi deploy | Draining timeout ngắn hơn tuổi kết nối, client không reconnect | Kiểm tra close code và log, bổ sung reconnect/resume |
| Client gặp lỗi sau thời gian không hoạt động | ALB/NLB idle timeout, backend keep-alive timeout hoặc firewall timeouts | Xem timeout cả client–LB và LB–backend, log idle |
| Có QPS thấp nhưng hàng trăm nghìn CC | TCP/WebSocket giữ lâu hoặc idle connections lớn | Xem active/inactive CC, socket age, keep-alive, timeout |
| CPS tăng cao sau rollout | Retry storm, health check chập chờn, không tái sử dụng kết nối | Đo new connection, TLS handshake, client retry/backoff |
| ALB có lỗi port allocation tới một backend | Hạn mức connection từ một Zone tới backend/IP trên upgraded ALB bị chạm | Đối chiếu quota 250.000/Zone/backend IP, thêm backend/IP, kiểm tra vSwitch IP reserve |
| Số liệu LCU tăng nhưng client count ít | Persistent connections lớn, chuyển nhiều dữ liệu hoặc rule evaluations | Phân tích ba/bốn chiều billing, không chỉ đếm người dùng |
| Sau cập nhật DNS vẫn đến endpoint cũ | DNS TTL, recursive cache hoặc TCP connection cũ vẫn mở | Kiểm tra `dig`, cache, client DNS và connection hiện tại; phân biệt DNS cutover với backend draining |

**Trình tự điều tra:** xác nhận DNS/listener → kiểm tra server group/persistence → xem health và trạng thái backend → kiểm tra cookie/hash/connection → đối chiếu timeout/draining → quan sát CloudMonitor và access log → kiểm tra app/DB pool. Tránh mở toàn quyền mạng hoặc thay toàn bộ thuật toán cân bằng tải khi chưa xác định lỗi ở lớp nào.

## 10. Bài tập tổng hợp và tiêu chí đánh giá

**Bối cảnh:** nền tảng đào tạo trực tuyến chạy sau một ALB Standard trên Alibaba Cloud. Hai ECS `app-a` (Zone A), `app-b` (Zone B) xử lý HTTPS, mỗi ECS còn lưu một phần session trong bộ nhớ. Hệ thống muốn tăng lên bốn ECS. Bài học livestream sử dụng WebSocket, giao dịch đăng ký khóa học có request kéo dài đến 35 giây. Trong đợt deploy trước, người học bị đăng xuất và đôi khi nhận 502.

### Yêu cầu

1. Vẽ sơ đồ DNS → ALB listener → server group → hai/ bốn ECS → kho session dùng chung; ghi rõ các thành phần ở tầng nào.
2. Phân biệt ứng dụng nên để **persistence on/off** trong giai đoạn chuyển đổi. Đề xuất thời gian cookie thử nghiệm, giải thích vì sao thời gian này **không bằng** thời hạn xác thực `SESSION_ID`.
3. Lập kế hoạch đưa state từ RAM của từng ECS sang Redis/database có HA; đề xuất phép thử khi một ECS bị kill giữa phiên.
4. Chọn **draining timeout** tương ứng request 35 giây, listener request timeout và các WebSocket lâu hơn; mô tả điều kiện cần có ở client để WebSocket phục hồi sau khi bị đóng.
5. Mô tả rolling update: thêm backend mới, đợi healthy, rút backend cũ, giữ graceful shutdown và theo dõi metrics.
6. Định nghĩa dashboard tối thiểu gồm **QPS, CPS, CC, p95, HTTP 5xx, reconnect WebSocket, số backend healthy, CPU và DB pool wait**.
7. Một bài kiểm thử có 800 new connections/s, mỗi kết nối sống trung bình 90 giây. Dùng công thức ước tính CC trong điều kiện ổn định; giải thích vì sao con số không bằng số request HTTP đang chạy nếu keep-alive.
8. Đội phát triển đề nghị dùng NLB Source IP Hashing để thay cookie, trong khi người dùng chủ yếu đi qua proxy của trường học. Chỉ ra tác động lên phân phối tải và lý do cần hoặc không cần sticky.
9. Sau khi tăng số ECS, traffic vẫn chủ yếu dồn vào backend cũ. Kiểm tra các khả năng từ session cookie, source-IP hash, thuật toán và trọng số trước khi tăng thêm ECS.

**Gợi ý kết quả cho câu 7:** \(800 \times 90 = 72{,}000\) concurrent connections **ước tính** trong điều kiện ổn định; phải so với số đo thực tế của load balancer và backend.

### Tiêu chí đạt

| Nhóm | Dấu hiệu đạt |
| --- | --- |
| **Hiểu persistence** | Không nhầm cookie ALB với cookie đăng nhập; nêu được giới hạn khi backend không khỏe |
| **Hiểu draining** | Có phân biệt backend rút request mới, tiếp tục request đang chạy và graceful shutdown |
| **Hiểu capacity** | Phân biệt được QPS, CPS, CC, idle timeout, quota và LCU tính phí |
| **Kiến trúc** | Đã tính session store dùng chung, multi-zone, health check và khả năng rollback |
| **Kiểm chứng** | Có test với cookie jar, request chậm, WebSocket, backend removal và dashboard tải |
| **An toàn/vận hành** | Có kiểm soát quyền RAM, SG, phí và không đưa lab load test lên production trái phép |

### Câu hỏi tự kiểm tra

1. Bật sticky session có bảo đảm ứng dụng không mất session khi ECS chết không? Vì sao?
2. Trong ALB, insert cookie và rewrite cookie khác nhau thế nào?
3. Tại sao dùng Source IP Hashing trên NLB có thể gây lệch tải khi người dùng chung một proxy?
4. Connection draining có cho phép một WebSocket tồn tại vô hạn sau khi backend bị rút không?
5. Nếu backend bị kill sau 5 giây nhưng ALB có draining timeout 60 giây, request 20 giây có chắc thành công không?
6. 10.000 request/s tương đương 10.000 new TCP connections/s không? Khi nào khác?
7. LCU billing có phải quota cứng của số connection load balancer không?
8. Cần quan sát những metric nào khi client gặp lỗi `connection reset` trong lúc deploy?
9. Sửa DNS CNAME có tự chuyển các TCP connection đang mở sang backend mới không?

**Định hướng đáp án:** (1) Không, phải có session state dùng chung/failover; (2) ALB tự phát cookie so với backend phát cookie để ALB viết lại; (3) nhiều user có chung source IP; (4) không, bị giới hạn theo timeout; (5) không, ứng dụng đã dừng; (6) không, keep-alive/HTTP2 làm nhiều request dùng chung connection; (7) không; (8) draining, backend termination, resets, active connections, timeouts, 5xx và health; (9) không.

## 11. Ghi nhớ và tài liệu chính thức

**Session persistence quyết định xu hướng cùng client đến cùng backend; connection draining giảm rủi ro cắt công việc khi backend rút; connection limits yêu cầu đo đồng thời nhiều chiều: CPS, CC, QPS, băng thông và năng lực backend.** Một kiến trúc cân bằng tải tốt còn cần session store HA, health check, graceful shutdown, theo dõi CloudMonitor/SLS, cấu hình DNS chính xác và quy trình triển khai có rollback.

### Tài liệu Alibaba Cloud tham khảo

- [ALB — Configure session persistence](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-session-persistence-1)
- [ALB — Create and manage server groups (persistence, draining, ranges)](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group)
- [ALB — Configure connection draining](https://www.alibabacloud.com/help/en/slb/application-load-balancer/smooth-transition-of-alb-request-by-connection-graceful-interrupt)
- [ALB — Create and manage listeners (idle/request timeouts)](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners)
- [ALB — Quotas and limits](https://www.alibabacloud.com/help/en/slb/application-load-balancer/quotas-and-limits)
- [ALB — ALB monitoring metrics](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-monitoring-metrics)
- [ALB — ALB billing rules and LCU](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules)
- [NLB — Create and manage a server group](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-and-manage-a-server-group)
- [NLB — Performance and usage limits](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/restrictions-on-use)
- [NLB — NLB monitoring metrics](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/nlb-monitoring-metrics/)
- [NLB — NLB billing and LCU](https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/nlb-billable-items)
- [CLB — FAQ about session persistence](https://www.alibabacloud.com/help/en/slb/faq-about-session-persistence)
- [CLB — Listener FAQ and troubleshooting](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/support/faq-about-clb)
- [CLB — Monitoring information](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/view-monitoring-information-about-clb)
