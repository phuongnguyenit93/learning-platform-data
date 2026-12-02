# Xử lý WebSocket, gRPC stream và kết nối dài khi chuyển phiên bản

> **Chương:** Phiên và kết nối  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao WebSocket, gRPC streaming và kết nối TCP/HTTP dài không được chuyển phiên bản giống request HTTP ngắn.
2. Phân biệt việc ngừng nhận kết nối mới với việc hoàn tất stream/kết nối đang hoạt động.
3. Thiết kế quy trình drain, graceful shutdown, reconnect và resume có kiểm soát.
4. Phối hợp readiness, EndpointSlice, ingress/gateway, load balancer và termination grace period trên Kubernetes hoặc cloud.
5. Giữ tương thích protocol, session state và dữ liệu khi stable/candidate cùng chạy.
6. Nhận diện rủi ro của sticky session, connection affinity, Canary theo connection và reconnect storm.
7. Xây dựng metrics, alert, runbook và bài thực hành chuyển phiên bản không cắt đứt nghiệp vụ.

## 1. Vì sao kết nối dài làm thay đổi cách triển khai?

Với HTTP request ngắn, một request thường hoàn tất trong vài mili giây hoặc vài giây. Load balancer có thể chọn backend cho request tiếp theo và backend cũ có thể dừng sau khi request đang xử lý hoàn tất.

WebSocket và gRPC streaming duy trì một kết nối trong thời gian dài. Một kết nối có thể mang hàng trăm hoặc hàng nghìn message/stream item, tồn tại qua nhiều lần cập nhật cấu hình hoặc phát hành. Khi một Pod bị rút khỏi traffic, kết nối đã thiết lập có thể vẫn gắn với Pod đó.

Ví dụ một dịch vụ thông báo:

- Trình duyệt mở WebSocket để nhận sự kiện đơn hàng.
- Mobile app mở kết nối lâu dài để nhận cập nhật.
- Backend gửi event theo thời gian thực.
- Một số client có thể giữ kết nối nhiều giờ.
- Khi phát hành v2, Pod v1 bị thay thế trong khi client vẫn đang kết nối tới Pod v1.

Nếu chỉ chuyển traffic mới sang v2 rồi xóa Pod v1, các WebSocket đang hoạt động có thể bị reset. Người dùng có thể mất thông báo, client reconnect đồng loạt hoặc một message đang xử lý bị gửi lại.

gRPC streaming có vấn đề tương tự. Một RPC stream có thể truyền dữ liệu liên tục theo một HTTP/2 connection. Chuyển route không tự động chuyển stream đang chạy sang server mới. Nếu server cũ đóng connection, client cần xử lý trạng thái RPC, retry hoặc mở stream mới theo protocol của ứng dụng.

**Một connection không phải là một request có thể chuyển backend tùy ý giữa chừng.** Khi phát hành, cần lập kế hoạch cho cả vòng đời kết nối: ngừng nhận kết nối mới, báo cho client, cho stream hiện tại hoàn tất trong giới hạn, reconnect có backoff và resume từ trạng thái bền vững nếu nghiệp vụ yêu cầu.

## 2. Phân biệt request, connection và stream

### 2.1. HTTP request ngắn

Một request HTTP thông thường có vòng đời ngắn:

1. Client gửi request.
2. Load balancer chọn backend.
3. Backend xử lý và trả response.
4. Request hoàn tất.
5. Kết nối có thể được tái sử dụng cho request khác nếu keep-alive.

Với HTTP/1.1 keep-alive hoặc HTTP/2, TCP connection có thể tồn tại lâu hơn một request. Tuy nhiên, từng HTTP request vẫn có điểm bắt đầu/kết thúc riêng.

### 2.2. WebSocket

WebSocket bắt đầu bằng HTTP Upgrade handshake rồi chuyển sang giao thức hai chiều trên cùng connection. Sau handshake:

- Client và server có thể gửi frame hai chiều.
- Nhiều message đi qua cùng một connection.
- Load balancer thường giữ connection gắn với backend đã chọn.
- Thay đổi route chỉ ảnh hưởng các connection mới; connection cũ thường không tự chuyển backend.
- Muốn dừng có kiểm soát, server cần thực hiện WebSocket close handshake và client cần reconnect.

### 2.3. gRPC streaming

gRPC chạy trên HTTP/2 và có bốn kiểu RPC:

| Kiểu RPC | Luồng dữ liệu | Vòng đời |
|---|---|---|
| Unary | Một request, một response | Gần với HTTP request ngắn |
| Server streaming | Một request, nhiều response | Stream tồn tại tới khi server hoàn tất hoặc hủy |
| Client streaming | Nhiều request, một response | Client gửi nhiều message trước khi kết thúc |
| Bidirectional streaming | Hai bên gửi nhiều message | Hai chiều hoạt động đồng thời |

Một HTTP/2 connection có thể multiplex nhiều RPC stream. Drain một connection cần xem xét mọi RPC đang chạy trên connection đó. Không nên coi việc đóng một HTTP/2 connection đồng nghĩa chỉ hủy một RPC.

### 2.4. TCP và giao thức tùy biến

Một TCP connection có thể chứa protocol riêng, session state hoặc binary frame. Load balancer L4 thường phân phối connection khi thiết lập; nó không hiểu ranh giới message nghiệp vụ để di chuyển một phiên đang chạy.

Với giao thức tùy biến, ứng dụng cần định nghĩa:

- Cách báo server sắp dừng.
- Cách client nhận biết connection bị đóng.
- Cách xác thực lại khi reconnect.
- Cách resume từ sequence/cursor.
- Cách tránh xử lý trùng hoặc bỏ sót message.
- Cách giới hạn tuổi tối đa của connection.

## 3. Vòng đời drain của kết nối dài

### 3.1. Các trạng thái cần phân biệt

Một backend có thể trải qua:

1. **Accepting:** nhận connection mới và stream mới.
2. **Draining:** không nhận connection mới; thông báo cho connection hiện tại chuẩn bị kết thúc.
3. **Finishing:** hoàn tất các request/stream đang chạy trong giới hạn.
4. **Closed:** đóng connection và giải phóng tài nguyên.
5. **Terminated:** process kết thúc.

Sơ đồ:

```mermaid
stateDiagram-v2
    [*] --> Accepting
    Accepting --> Draining: readiness false / deregister
    Draining --> Finishing: ngừng nhận stream mới
    Finishing --> Closed: stream hoàn tất / close handshake
    Finishing --> ForcedClose: drain deadline hết
    Closed --> Terminated
    ForcedClose --> Terminated
```

Việc đánh dấu Pod NotReady hoặc deregister target thường ngăn định tuyến chọn backend cho traffic mới sau khi thay đổi lan truyền. Nó không tự động đóng WebSocket, kết thúc gRPC RPC hoặc chuyển trạng thái session.

### 3.2. Trình tự khuyến nghị

Một quy trình drain thường gồm:

1. Đánh dấu instance đang draining.
2. Chuyển readiness sang false để endpoint không được chọn cho traffic mới.
3. Cập nhật ingress/gateway/load balancer hoặc target group theo cơ chế nền tảng.
4. Ngừng accept connection mới tại listener hoặc báo router không gửi thêm.
5. Gửi tín hiệu graceful shutdown cho protocol: WebSocket close, HTTP/2 GOAWAY/gRPC graceful stop hoặc thông báo protocol riêng.
6. Cho RPC/message đang hoạt động hoàn tất trong thời hạn được cấp.
7. Client reconnect tới backend khỏe mạnh, có backoff và jitter.
8. Đóng các connection còn lại khi drain deadline hết.
9. Flush telemetry, giải phóng tài nguyên và kết thúc process.

Sơ đồ sequence:

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant P as Pod cũ
    participant R as Router / EndpointSlice
    participant C as Client
    participant N as Pod mới
    O->>P: Bắt đầu drain
    P->>P: Readiness false
    O->>R: Rút endpoint khỏi traffic mới
    R-->>P: Propagation trạng thái route
    P->>C: GOAWAY / WebSocket close notice
    C->>N: Reconnect với backoff
    N-->>C: Handshake và resume
    C-->>P: Hoàn tất stream hoặc close
    P->>P: Hết in-flight, flush và shutdown
```

Thứ tự chi tiết phụ thuộc framework và nền tảng. Readiness, EndpointSlice, gateway và cloud load balancer có thể cập nhật song song; ứng dụng phải chịu được một khoảng thời gian request/connection mới vẫn đến sau khi bắt đầu drain.

### 3.3. Drain không có nghĩa chờ vô hạn

Kết nối dài có thể tồn tại vô thời hạn. Nếu server chờ mọi connection tự đóng, rollout có thể không bao giờ hoàn tất.

Cần xác định:

- Maximum connection age.
- Maximum stream/RPC duration.
- Grace period sau khi gửi tín hiệu drain.
- Deadline cho từng request đang chạy.
- Thời điểm force close.
- Hành vi client khi nhận close/reset.
- Resume hoặc replay policy cho dữ liệu chưa xác nhận.

Các kết nối có thể chạy lâu hơn cửa sổ drain nên được thiết kế để reconnect/resume. Không thể bảo đảm zero interruption chỉ bằng cách tăng termination grace period.

## 4. WebSocket: close handshake và reconnect

### 4.1. Server chủ động đóng connection

Khi cần rút Pod, server nên gửi WebSocket Close frame trước khi đóng TCP connection. Close frame có thể chứa mã trạng thái và lý do ngắn gọn.

Một số mã thường gặp:

| Mã | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| 1000 | Normal Closure | Kết thúc bình thường |
| 1001 | Going Away | Endpoint/server rời đi |
| 1008 | Policy Violation | Client vi phạm policy |
| 1011 | Internal Error | Lỗi server không xử lý được |
| 1012 | Service Restart | Server đóng do restart/service maintenance |
| 1013 | Try Again Later | Client nên thử lại sau |

Chỉ dùng mã phù hợp với nguyên nhân. Với drain do phát hành, 1012 có thể giúp client hiểu cần reconnect vì server đang restart. Nếu cần giảm tốc reconnect hoặc server đang quá tải, 1013 có thể phù hợp hơn.

Close handshake là trao đổi protocol, không phải bằng chứng message đã được xử lý bền vững. Nếu message quan trọng, cần acknowledgement/cursor riêng.

### 4.2. Client reconnect có backoff và jitter

Nếu hàng nghìn client nhận close cùng lúc và lập tức reconnect, hệ thống có thể tạo reconnect storm.

Client nên:

- Dùng exponential backoff.
- Thêm random jitter để phân tán thời điểm retry.
- Có giới hạn retry và trạng thái offline.
- Reset backoff sau khi connection ổn định đủ lâu.
- Tôn trọng retry hint nếu protocol/app có truyền.
- Làm mới credential/token khi cần.
- Không tạo nhiều socket song song cho cùng session.
- Có timeout cho handshake và kiểm tra mạng.

Ví dụ pseudocode:

```text
attempt = 0

while reconnect_is_allowed:
    delay = min(base_delay * (2 ** attempt), max_delay)
    delay = random_between(delay * 0.5, delay)

    wait(delay)

    result = connect_and_authenticate()

    if result.connected:
        resume_from(last_acknowledged_cursor)
        break

    attempt = attempt + 1
```

Đây là pseudocode; cần thêm jitter, giới hạn attempt, xử lý token và phân biệt lỗi tạm thời với lỗi xác thực trong implementation thật.

### 4.3. Resume session bằng cursor hoặc sequence

Để reconnect không làm mất message, protocol nghiệp vụ có thể dùng:

- Message ID tăng dần.
- Sequence number theo session/partition.
- Cursor/offset cuối cùng client đã xác nhận.
- Resume token có thời hạn và scope rõ.
- Acknowledgement sau khi client xử lý thành công.
- Deduplication key để xử lý message gửi lại.

Luồng ví dụ:

1. Server gửi event có sequence 120.
2. Client xử lý và xác nhận đã hoàn tất tới sequence 120.
3. Connection bị đóng khi Pod drain.
4. Client reconnect và gửi cursor 120.
5. Server mới xác thực session và replay từ sequence 121.
6. Client bỏ qua message trùng nếu replay có overlap.

Không dùng một cursor toàn cục nếu thứ tự chỉ được bảo đảm trong từng partition. Cần xác định semantics ordering và retention của event source.

### 4.4. Session state không nên chỉ nằm trong memory của Pod

Nếu session, subscription, cursor hoặc state quan trọng chỉ nằm trong RAM của Pod cũ, client reconnect sang Pod mới có thể mất context.

Các lựa chọn:

- Lưu session metadata trong Redis/database dùng chung với TTL và version.
- Lưu subscription state bền vững nếu cần khôi phục sau restart.
- Dùng token stateless có chữ ký cho context không nhạy cảm và có thể xác minh.
- Lưu cursor/offset trong durable store.
- Rebuild subscription từ identity và client request sau reconnect.

Không lưu access token hoặc dữ liệu nhạy cảm trong query string nếu có thể tránh. Resume token cần có expiry, audience/scope và khả năng revoke phù hợp.

### 4.5. Client cũ và server mới

Trong thời gian rollout, client có thể reconnect tới server phiên bản mới. Server mới cần duy trì protocol compatibility:

- Hỗ trợ subprotocol đã được client thương lượng.
- Giữ message schema cũ trong cửa sổ hỗ trợ.
- Thêm field optional thay vì đổi semantics field hiện tại.
- Xử lý field/enum không biết theo contract.
- Có thể thương lượng protocol version trong handshake.
- Không yêu cầu client update ngay nếu ứng dụng hỗ trợ reconnect của client cũ.

## 5. gRPC streaming: GOAWAY và graceful stop

### 5.1. GOAWAY làm gì?

HTTP/2 GOAWAY thông báo rằng endpoint sẽ không nhận thêm stream mới trên connection đó. Nó giúp client ngừng tạo RPC mới trên connection cũ và chuyển sang connection khác.

GOAWAY không di chuyển RPC đang chạy sang server khác. RPC đã được chấp nhận có thể tiếp tục tới khi hoàn tất hoặc bị hủy theo deadline. Client cần xử lý RPC chưa hoàn tất theo semantics của ứng dụng.

Một số proxy/gateway có thể phát GOAWAY hoặc đóng connection theo cách riêng. Hành vi phụ thuộc HTTP/2 implementation, load balancer và cấu hình. Hãy xác minh đường đi thực tế thay vì giả định GOAWAY từ server luôn tới được client qua mọi proxy.

### 5.2. Graceful shutdown của gRPC server

Nhiều framework gRPC cung cấp API graceful shutdown, ví dụ server ngừng nhận RPC mới và chờ RPC đang chạy hoàn tất. Có thể thiết kế:

1. Ngừng nhận connection/RPC mới.
2. Gửi GOAWAY theo hành vi framework.
3. Chờ active RPC giảm về 0 trong một khoảng thời gian.
4. Nếu deadline hết, force stop để process không treo vô hạn.
5. Client reconnect và retry RPC phù hợp.

Trong gRPC Go, `GracefulStop()` chờ RPC đang hoạt động kết thúc; `Stop()` dừng ngay. Một pattern thường dùng là chạy graceful stop và dùng timer/context để gọi Stop khi hết deadline. API cụ thể khác theo ngôn ngữ/framework.

### 5.3. Retry không giống resume stream

Unary RPC có thể retry nếu lỗi là transient, method idempotent hoặc có idempotency key. Streaming RPC phức tạp hơn:

- Client streaming có thể đã gửi một phần request.
- Server streaming có thể đã gửi một phần response.
- Bidirectional stream có thể đã trao đổi state hai chiều.
- Client không biết chắc message cuối đã được server xử lý hay chưa khi connection reset.

Không tự retry toàn bộ stream nếu hành động có side effect. Cần sequence, acknowledgement, deduplication hoặc resume token ở tầng ứng dụng.

### 5.4. Keepalive và maximum connection age

gRPC keepalive giúp phát hiện connection chết hoặc giữ đường mạng hoạt động, nhưng không thay thế graceful drain.

Có thể dùng maximum connection age để phân tán vòng đời connection, giúp client định kỳ reconnect và giảm số connection tồn tại quá lâu. Cần phối hợp:

- Maximum connection age.
- Grace period trước khi force close.
- Client reconnect backoff.
- Server max concurrent streams.
- Load balancer idle timeout.
- RPC deadline và application heartbeat.

Nếu server đặt max age quá ngắn, client có thể reconnect liên tục. Nếu quá dài, rollout phải chờ các connection rất cũ kết thúc.

## 6. Phân biệt connection draining, request timeout và idle timeout

| Khái niệm | Điều khiển điều gì? | Không bảo đảm điều gì? |
|---|---|---|
| Connection draining | Không nhận connection mới và cho connection hiện tại kết thúc trong giới hạn | Không tự resume session/message |
| Request/RPC deadline | Thời gian tối đa cho một request/RPC | Không nhất thiết đóng toàn bộ connection |
| Idle timeout | Đóng connection không có hoạt động trong một khoảng | Không giới hạn stream đang gửi message liên tục |
| Maximum connection age | Tuổi tối đa của connection | Không bảo đảm RPC đang chạy đã hoàn tất |
| Termination grace period | Thời gian Pod/process được phép kết thúc | Không tự làm proxy/client drain đúng |
| Deregistration delay | Khoảng thời gian load balancer xử lý target đang bị rút | Không đồng nhất với tuổi tối đa của WebSocket/gRPC stream |

Không dùng một timeout duy nhất cho tất cả. Ví dụ, WebSocket có heartbeat mỗi 30 giây sẽ không bị idle timeout 60 giây đóng nếu heartbeat được tính là activity; nhưng nó vẫn có thể tồn tại hàng giờ. Maximum connection age hoặc drain deadline mới giới hạn tuổi.

## 7. Kubernetes: readiness, preStop và termination grace period

### 7.1. Điều gì xảy ra khi Pod bị xóa?

Khi Pod bắt đầu termination:

- Pod được đánh dấu đang kết thúc.
- EndpointSlice controller cập nhật trạng thái endpoint tương ứng.
- Endpoint terminating không còn được xem như endpoint Ready thông thường cho traffic mới; các condition ready, serving, terminating mô tả trạng thái khác nhau.
- Kubelet thực hiện preStop nếu có.
- Sau đó container nhận tín hiệu SIGTERM.
- Khi hết terminationGracePeriodSeconds, tiến trình còn lại có thể bị SIGKILL.

Một số hoạt động xảy ra đồng thời qua control plane, kubelet, proxy và cloud controller. Không dựa vào một thứ tự tuyệt đối rằng mọi load balancer đã cập nhật xong trước khi preStop chạy.

### 7.2. Ví dụ Deployment

Manifest minh họa:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: realtime-gateway
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: realtime-gateway
  template:
    metadata:
      labels:
        app: realtime-gateway
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: gateway
          image: registry.example.com/realtime-gateway:v2
          ports:
            - name: websocket
              containerPort: 8080
            - name: grpc
              containerPort: 9090
            - name: admin
              containerPort: 9000
          readinessProbe:
            httpGet:
              path: /health/ready
              port: admin
            periodSeconds: 3
            failureThreshold: 1
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: admin
                scheme: HTTP
```

Endpoint /internal/drain là endpoint nội bộ do ứng dụng triển khai. Khi nhận lệnh, nó phải idempotent, chuyển trạng thái sang draining, làm readiness trả false, ngừng accept connection mới và kích hoạt graceful close/GOAWAY. Port admin không nên được expose công khai; giới hạn truy cập bằng network policy hoặc thiết kế listener nội bộ phù hợp.

Ví dụ chỉ minh họa cơ chế. Cần kiểm tra hành vi preStop và network path của cluster thực tế. Hook httpGet phải có thể gọi được trong lúc Pod termination. Nếu endpoint không sẵn sàng, dùng cơ chế phù hợp với runtime/image.

### 7.3. Ngân sách thời gian shutdown

terminationGracePeriodSeconds bao gồm cả thời gian chạy preStop và thời gian process xử lý SIGTERM. Không cộng thời gian preStop bên ngoài grace period.

Một ngân sách có thể lập như sau:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| Báo draining và readiness false | 2 giây |
| Propagation tới router/load balancer | 8 giây |
| Cho RPC/stream hiện tại hoàn tất | 90 giây |
| Flush log, metric và đóng dependency | 10 giây |
| Buffer cho scheduling/cleanup | 10 giây |
| **Tổng** | **120 giây** |

Các con số là ví dụ để lập kế hoạch, không phải mặc định cho mọi cluster. Đo thời gian propagation và phân bố stream duration trong môi trường thực tế. Nếu một stream có thể chạy vô hạn, cần protocol resume hoặc maximum lifetime thay vì tăng grace period vô hạn.

### 7.4. Readiness và PDB

Readiness false giúp Pod ngừng được chọn làm endpoint phục vụ thông thường sau khi trạng thái lan truyền. PodDisruptionBudget có thể giới hạn số Pod bị voluntary disruption đồng thời, nhưng không bảo đảm một WebSocket hay RPC cụ thể được resume.

Trong rollout, cân nhắc:

- maxUnavailable và maxSurge.
- Số Pod Ready còn lại trong lúc drain.
- Capacity để nhận các reconnect.
- PDB cho disruption ngoài rollout do Deployment controller quản lý theo cơ chế riêng.
- Autoscaling/node capacity trong giai đoạn tăng kết nối.

PDB không thay thế graceful shutdown. Một Pod có thể được phép terminate theo rollout policy nhưng vẫn cần drain connection đúng cách.

## 8. Ingress, gateway và cloud load balancer

### 8.1. Xác minh từng lớp

Một đường kết nối có thể là:

Client → Cloud Load Balancer → Ingress/Gateway → Service → Pod

Mỗi lớp có thể giữ state connection và timeout riêng. Khi drain, kiểm tra:

- Cloud LB có hỗ trợ connection draining cho target type đang dùng không?
- Deregistration delay có áp dụng cho connection đã thiết lập hay chỉ ảnh hưởng lựa chọn target mới?
- Ingress có đóng WebSocket/gRPC connection khi upstream endpoint bị rút không?
- Gateway có phát GOAWAY hay reset connection?
- Idle timeout và maximum connection age là bao nhiêu?
- Có hỗ trợ HTTP/2 end-to-end hay terminate tại proxy?
- Health check của target có độc lập với readiness không?

Không giả định thay đổi EndpointSlice lập tức đóng connection hiện tại tại mọi tầng.

### 8.2. WebSocket qua proxy

Đảm bảo proxy hỗ trợ WebSocket Upgrade và giữ connection hai chiều. Kiểm tra:

- HTTP/1.1 Upgrade header được chuyển đúng.
- Proxy timeout đủ dài cho session.
- Ping/pong hoặc heartbeat được hỗ trợ.
- Close frame không bị proxy thay bằng reset không rõ nguyên nhân.
- Reconnect route có thể chọn Pod mới.
- TLS termination và authentication hoạt động lại khi handshake.

Một số proxy có timeout riêng cho upstream idle hoặc downstream idle. Heartbeat cần nhỏ hơn timeout phù hợp, nhưng không nên tạo traffic vô ích quá dày.

### 8.3. gRPC qua proxy

Xác minh:

- HTTP/2 được hỗ trợ trên từng hop.
- Proxy không downgrade hoặc terminate protocol theo cách làm thay đổi semantics.
- GOAWAY được truyền hoặc có hành vi tương đương.
- Max connection age/idle timeout của proxy không xung đột với server.
- RPC deadline phù hợp với giới hạn drain.
- Retry policy không tự lặp side effect không idempotent.

Nếu gateway kết thúc HTTP/2 ở phía client rồi mở HTTP/2 connection riêng tới backend, GOAWAY ở một hop có thể không được truyền nguyên trạng tới client. Kiểm thử với đúng topology.

## 9. Session affinity và trạng thái dùng chung

### 9.1. Sticky session không giải quyết migration

Session affinity có thể giữ client ở cùng backend cho các request mới, nhưng nó không bảo đảm:

- Connection dài được chuyển sang backend khác.
- Session state tồn tại khi Pod bị terminate.
- Reconnect luôn quay lại đúng Pod.
- Canary không ảnh hưởng stable qua cache/shared state.
- Client không bị kẹt vào backend draining.

Khi Pod cũ bị rút, affinity cookie có thể trỏ tới backend đã biến mất. Gateway cần chọn backend khỏe mạnh và ứng dụng phải phục hồi session từ state dùng chung.

### 9.2. Tách connection state khỏi business state

Connection object và socket thường chỉ sống trong process. Business state cần tồn tại qua reconnect nên lưu ở nơi bền vững hoặc có thể tái tạo:

- User/tenant identity và authorization context.
- Subscription filters.
- Last acknowledged sequence/cursor.
- Workflow/job ID.
- Idempotency key.
- Protocol version.
- Session expiry và revocation metadata.

Không serialize nguyên trạng object runtime của một framework để chuyển từ Pod v1 sang Pod v2 nếu format không có contract/versioning. Lưu state nghiệp vụ tối thiểu và tái tạo connection/session ở server mới.

### 9.3. Authentication khi reconnect

Reconnect là một lần thiết lập kết nối mới. Server cần xác thực lại:

- Access token còn hạn hay cần refresh.
- Resume token thuộc đúng user/tenant/session không.
- Token có bị revoke không.
- Scope có đủ cho subscription yêu cầu không.
- Client có đang replay cursor ngoài retention không.
- Một session có cho phép nhiều connection đồng thời không.

Không coi resume token là bằng chứng thay thế toàn bộ authorization. Token phải được ký/xác minh, có expiry và scope; tránh ghi token đầy đủ vào log.

## 10. Tương thích protocol trong giai đoạn version skew

### 10.1. Server cũ và mới có thể cùng phục vụ client

Trong Rolling Update hoặc Canary, client cũ có thể kết nối tới server mới và client mới có thể kết nối tới server cũ.

Cần xác định ma trận:

| Client | Server cũ | Server mới |
|---|---|---|
| Client v1 | Baseline | Phải hỗ trợ protocol v1 trong cửa sổ tương thích |
| Client v2 | Chỉ kết nối nếu v2 có fallback v1 | Hỗ trợ protocol v2 |
| Worker v1 | Đọc message v1 | Phải đọc được message mới nếu queue còn payload cũ |
| Worker v2 | Có thể cần adapter | Đọc message v1/v2 theo contract |

Nếu client v2 chỉ hiểu message v2, không gửi message v2 cho tới khi server/consumer cũ không còn nằm trong đường phục vụ của cohort đó.

### 10.2. Protocol negotiation

Có thể thương lượng version bằng:

- WebSocket subprotocol trong handshake.
- Header/API version trước khi Upgrade nếu client/server hỗ trợ.
- gRPC service/method version hóa hoặc protobuf contract tương thích.
- Capability negotiation ở message đầu tiên của session.
- Feature flags chỉ sau khi protocol compatibility đã được bảo đảm.

Không thay đổi ý nghĩa field hiện có mà không version hóa. Với Protobuf, giữ field number đã dùng, không tái sử dụng field number đã xóa; reader nên xử lý unknown fields theo semantics của protocol.

### 10.3. Message ordering và delivery semantics

Reconnect có thể tạo overlap giữa connection cũ và mới. Cần xác định:

- At-most-once, at-least-once hay effectively-once ở tầng nghiệp vụ.
- Message nào cần acknowledgement.
- Cursor có theo session hay partition.
- Có thể replay bao lâu.
- Deduplication key là gì.
- Message ordering được bảo đảm trong phạm vi nào.
- Server xử lý message đang in-flight thế nào khi drain.

Đừng tuyên bố exactly-once chỉ vì transport có ACK. Exactly-once end-to-end cần kiểm soát cả persistence, retry và side effect.

## 11. Áp dụng cho Rolling Update, Blue-Green và Canary

### 11.1. Rolling Update

- Pod mới phải Ready trước khi Pod cũ bị rút theo rollout policy.
- Khi Pod cũ bắt đầu terminate, đánh dấu draining và phát tín hiệu protocol.
- Giới hạn số Pod drain đồng thời để không tạo reconnect burst.
- Giữ đủ capacity ở Pod mới cho connection chuyển sang.
- Theo dõi active connections theo version, không chỉ request rate.
- Chỉ xóa Pod sau khi stream hoàn tất hoặc drain deadline hết.

Rolling Update có thể làm số connection mới phân bố dần sang version mới, nhưng connection cũ vẫn có thể giữ ở Pod cũ trong một thời gian.

### 11.2. Blue-Green

Blue và Green thường cùng tồn tại. Chuyển route sang Green chỉ ảnh hưởng connection mới; connection đã thiết lập tới Blue vẫn có thể tiếp tục.

Quy trình:

1. Deploy Green và xác minh readiness/protocol.
2. Warm-up dependency và xác minh capacity.
3. Chuyển kết nối mới sang Green.
4. Đánh dấu Blue draining.
5. Gửi WebSocket close/GOAWAY theo protocol.
6. Chờ reconnect và stream hoàn tất trong drain window.
7. Theo dõi active connection Blue về 0 hoặc đạt ngưỡng force close đã phê duyệt.
8. Chỉ dừng Blue khi rollback và data compatibility cho phép.

Giữ Blue trong thời gian rollback không nhất thiết có nghĩa Blue tiếp tục nhận connection mới. Có thể giữ nó ở chế độ standby để phục hồi nhanh, nhưng cần xác định state/data của connection đã chuyển đi đâu.

### 11.3. Canary

Canary theo tỷ lệ connection khác với Canary theo request:

- 5% connection mới vào Canary không có nghĩa 5% message hoặc 5% thời lượng kết nối vào Canary.
- Một số ít client có session cực dài có thể chiếm phần lớn tài nguyên Canary.
- Stable và Canary có thể cùng dùng session store, cache và event stream.
- Client reconnect có thể được định tuyến sang version khác.
- Canary có thể tạo protocol/message mới mà stable chưa hiểu.

Cần đo theo connection và theo message, giới hạn cohort ổn định, tránh chuyển một session qua lại giữa stable/canary ngoài kế hoạch và bảo đảm cả hai version hiểu state dùng chung.

### 11.4. Recreate

Recreate dừng phiên bản cũ trước khi phiên bản mới hoạt động. Với kết nối dài, đây thường là chiến lược gây gián đoạn rõ nhất:

- Tất cả connection bị đóng.
- Client phải reconnect sau khi service mới sẵn sàng.
- Có thể tạo reconnect storm.
- Cần resume/cursor để không mất event.
- Chỉ chọn khi downtime hoặc reconnect hàng loạt đã được chấp nhận và kiểm thử.

## 12. Thiết kế ngân sách thời gian và capacity

### 12.1. Shutdown budget

Ngân sách kết thúc Pod cần thỏa:

`propagation + drain duration + cleanup + safety buffer ≤ termination grace period`

Trong đó:

- Propagation: thời gian route/readiness thay đổi tới các lớp định tuyến.
- Drain duration: thời gian chờ RPC/stream hiện tại.
- Cleanup: flush telemetry, đóng dependency.
- Safety buffer: dự phòng scheduling và process shutdown.

Nếu maximum stream duration lớn hơn grace period, cần reconnect/resume hoặc chính sách force close. Không đặt grace period rất dài mà không đánh giá tốc độ rollout, capacity và chi phí tài nguyên.

### 12.2. Capacity cho reconnect

Khi nhiều client chuyển sang Pod mới:

- Connection count có thể tăng đột biến.
- TLS handshake và authentication tạo CPU spike.
- Session restore đọc Redis/database.
- Subscription replay tạo tải event broker.
- Client retry có thể đồng bộ nếu thiếu jitter.

Ước lượng peak reconnect rate và kiểm thử trên staging/load test. Có thể giới hạn concurrent handshake, áp backoff, rate limit và chia đợt drain.

### 12.3. Giới hạn connection age

Đặt maximum connection age có thể giúp phân tán reconnect theo thời gian thay vì để hàng triệu session tồn tại mãi. Chọn giá trị dựa trên:

- Mức chịu reconnect của client.
- Thời gian replay/resume.
- Tần suất token refresh.
- Chi phí handshake.
- Giới hạn proxy/LB.
- Yêu cầu latency và trải nghiệm người dùng.

Có thể thêm jitter vào connection age để tránh mọi connection được mở cùng lúc bị đóng cùng thời điểm.

## 13. Monitoring và alert cho kết nối dài

Không chỉ theo dõi HTTP request rate và Pod Ready. Cần quan sát connection lifecycle:

| Metric | Ý nghĩa |
|---|---|
| Active connections theo app version | Biết Pod/version nào còn giữ session |
| Connection age histogram | Phân bố tuổi kết nối |
| Active RPC/stream theo method | Biết loại stream còn hoạt động khi drain |
| Drain duration | Thời gian từ bắt đầu drain tới close |
| Forced close count | Số connection bị đóng khi hết deadline |
| WebSocket close code | Phân biệt restart, normal close và lỗi |
| gRPC status code | Phát hiện UNAVAILABLE/CANCELLED/deadline |
| Reconnect attempts/rate | Phát hiện reconnect storm |
| Resume success/failure | Xác nhận client có khôi phục được state |
| Duplicate/gap sequence | Phát hiện mất hoặc xử lý trùng message |
| Handshake/auth latency | Phát hiện quá tải lúc reconnect |
| Session restore latency/error | Đo khả năng phục hồi session |
| GOAWAY/reset count | Phát hiện hành vi đóng connection |
| Capacity/saturation | CPU, memory, file descriptors, network và queue |

Gắn release ID/version, protocol version và close reason vào log/trace với cardinality phù hợp. Không dùng user ID, raw token hoặc session secret làm metric label.

### 13.1. Guardrail promotion

Có thể đặt điều kiện pause Canary hoặc rollout khi:

- WebSocket close bất thường tăng vượt baseline.
- gRPC UNAVAILABLE hoặc connection reset tăng.
- Reconnect rate vượt capacity dự kiến.
- Resume success giảm.
- Sequence gap/duplicate tăng.
- Active connection candidate không giảm sau drain.
- Forced close vượt ngưỡng.
- Session restore latency hoặc dependency saturation tăng.

Ngưỡng phải dựa trên baseline và SLO của dịch vụ. Một tỷ lệ reconnect cao trong đợt phát hành có thể là bình thường nếu có kế hoạch drain; điều cần kiểm soát là lỗi, mất dữ liệu và tải đột biến.

## 14. Runbook chuyển phiên bản khi có WebSocket/gRPC stream

### Trước rollout

1. Lập inventory loại connection, protocol version và tuổi kết nối.
2. Xác định session state nào chỉ nằm trong memory.
3. Kiểm tra client reconnect/resume và backoff.
4. Xác minh close handshake, GOAWAY và proxy behavior.
5. Chọn drain deadline, max connection age và termination grace period.
6. Kiểm tra capacity của version mới khi nhận reconnect.
7. Xác nhận database/message schema tương thích với cả version stable và candidate.
8. Bật dashboard active connection, stream duration và reconnect.

### Khi bắt đầu rollout

1. Deploy Pod mới và chờ readiness.
2. Chạy handshake/smoke test WebSocket và gRPC.
3. Mở traffic mới theo rollout policy.
4. Chọn một batch Pod cũ để drain.
5. Đánh dấu readiness false và deregister.
6. Gửi close notice/GOAWAY và ngừng nhận stream mới.
7. Theo dõi active connection, in-flight RPC và reconnect.
8. Chỉ tiếp tục batch tiếp theo khi capacity và guardrail đạt.

### Khi drain không hoàn tất

- Xác định connection nào có tuổi hoặc stream duration bất thường.
- Kiểm tra client có nhận close/GOAWAY không.
- Kiểm tra proxy có giữ connection hay reset.
- Kiểm tra RPC deadline và heartbeat.
- Không tăng grace period mù quáng nếu stream không có giới hạn.
- Cho client reconnect/resume hoặc force close theo policy đã công bố.
- Ghi nhận connection bị force close và kiểm tra gap/duplicate.

### Khi rollback

1. Dừng mở rộng candidate.
2. Định tuyến connection mới về stable.
3. Drain candidate bằng cùng quy trình.
4. Xác minh stable hiểu session state và message do candidate tạo.
5. Giữ protocol compatibility cho client đã kết nối với candidate.
6. Đối soát cursor, acknowledgement và side effect.
7. Chỉ đóng candidate khi active connection về 0 hoặc đã xử lý theo force-close policy.

## 15. Ví dụ thực hành: phát hành realtime gateway v1 sang v2

### Bối cảnh

Một realtime gateway có 6 Pod v1. Mỗi Pod giữ khoảng 8.000 WebSocket connection và phục vụ một số gRPC bidirectional stream. Client có thể kết nối trong nhiều giờ. Phiên bản v2 thêm message field event_revision và thay đổi cách lưu subscription metadata.

### Phân tích

- Pod Ready không cho biết có bao nhiêu connection còn mở.
- Route mới có thể đưa connection mới tới v2 nhưng connection hiện tại vẫn ở v1.
- Nếu v2 ghi subscription state mới mà v1 không hiểu, rollback có thể làm session lỗi.
- Đóng tất cả Pod cùng lúc tạo reconnect storm và tải lớn lên auth/session store.
- Nếu không có cursor/ack, client có thể bỏ sót hoặc xử lý lặp event.

### Kế hoạch

1. Mở rộng schema/session store để v1 và v2 cùng đọc được.
2. Phát hành v2 reader hiểu metadata cũ và mới.
3. Kiểm thử client cũ với server v2 và client mới với server v1.
4. Xác nhận WebSocket close code và gRPC graceful stop qua proxy.
5. Mở traffic mới sang v2 theo batch nhỏ.
6. Bắt đầu drain một Pod v1; đánh dấu NotReady, gửi close/GOAWAY và ngừng stream mới.
7. Client reconnect với exponential backoff+jitter, xác thực lại và resume từ cursor cuối.
8. Theo dõi active connection, resume success, sequence gap, reconnect rate và session restore latency.
9. Chỉ drain batch tiếp theo khi v2 còn đủ capacity.
10. Giữ session metadata cũ và protocol compatibility trong rollback window.
11. Chỉ dọn format cũ khi không còn v1 reader/writer và rollback window đã đóng.

### Tiêu chí dừng

Pause rollout nếu:

- Reconnect rate vượt giới hạn capacity.
- Resume thất bại hoặc sequence gap tăng.
- v2 không đọc được session state do v1 tạo.
- gRPC stream bị reset trước khi drain deadline.
- WebSocket handshake/auth latency tăng bất thường.
- Database/session store bị quá tải.

Nếu v2 có lỗi, chuyển connection mới về v1 chỉ khi state do v2 tạo vẫn tương thích. Nếu không, giữ adapter/forward fix hoặc phục hồi state trước khi rollback.

## 16. Các lỗi thường gặp và cách phòng tránh

1. **Chỉ đánh dấu Pod NotReady rồi chờ.** Connection hiện tại vẫn có thể tồn tại; cần protocol-level drain.
2. **Xóa Pod ngay sau khi route switch.** WebSocket/gRPC stream bị reset; đợi drain hoặc force close theo deadline.
3. **Cho mọi client reconnect cùng lúc.** Tạo handshake/auth storm; dùng exponential backoff và jitter.
4. **Giả định gRPC stream tự retry/resume.** Retry transport không khôi phục message đã trao đổi; thiết kế cursor/ack ở tầng ứng dụng.
5. **Dùng close frame nhưng không có resume.** Connection đóng sạch nhưng event có thể bị mất; dùng sequence và replay khi nghiệp vụ cần.
6. **Dùng sticky session làm session store.** Pod mất thì session state mất; lưu business state dùng chung hoặc có thể tái tạo.
7. **Canary theo connection nhưng đánh giá theo request.** Connection dài làm phân bố traffic lệch; đo active connection và message theo version.
8. **Blue-Green chuyển route rồi tắt Blue ngay.** Connection cũ vẫn gắn với Blue; drain Blue trước khi terminate.
9. **Grace period ngắn hơn stream duration.** Process bị SIGKILL khi RPC còn chạy; giới hạn stream hoặc hỗ trợ reconnect/resume.
10. **Grace period dài vô hạn.** Rollout bị treo và tài nguyên cũ bị giữ; đặt drain deadline và force-close policy.
11. **Không kiểm tra proxy GOAWAY/close semantics.** Client không nhận tín hiệu drain đúng; test toàn bộ network path.
12. **Heartbeat lớn hơn idle timeout.** Proxy đóng connection tưởng như idle; đồng bộ heartbeat và timeout theo từng hop.
13. **Heartbeat quá dày.** Tạo traffic và CPU không cần thiết; chọn interval dựa trên timeout và failure detection.
14. **Không xác thực lại khi reconnect.** Resume token bị dùng sai scope hoặc sau khi revoke; kiểm tra identity, expiry và authorization.
15. **Không version hóa message/session state.** Server mới không hiểu state cũ; dùng schema version và decoder tương thích.
16. **Đóng connection nhưng không ghi telemetry.** Không biết client bị close chủ động hay reset; ghi close reason, version và drain duration.
17. **PDB được xem là bảo đảm không gián đoạn stream.** PDB chỉ giới hạn voluntary disruption; vẫn cần connection lifecycle logic.
18. **Không tính reconnect capacity.** Version mới Ready nhưng quá tải khi nhận session chuyển sang; load test handshake, replay và restore.

## 17. Checklist trước khi chuyển phiên bản

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Connection inventory | Có bao nhiêu WebSocket/gRPC/TCP connection và tuổi tối đa? | Dashboard |
| Protocol | Client/server cũ-mới có tương thích? | Compatibility matrix |
| Drain | Server có ngừng accept và gửi tín hiệu đúng? | Integration test |
| Reconnect | Client có backoff và jitter? | Client test/load test |
| Resume | Cursor/ack/dedup có hoạt động? | Replay test |
| Session state | State có tồn tại ngoài memory Pod? | Session design |
| Authentication | Reconnect xác thực và authorize lại? | Security test |
| Proxy/LB | GOAWAY, close, timeout và deregistration có đúng? | Topology test |
| Kubernetes | Readiness, preStop và grace period đã phối hợp? | Termination rehearsal |
| Capacity | Version mới chịu được reconnect burst? | Load test |
| Observability | Có active connection, age, drain, reset, resume metrics? | Dashboard/alerts |
| Rollback | Stable đọc được state do candidate tạo? | Rollback rehearsal |
| Data compatibility | Message/session schema giữ tương thích? | Schema/contract test |
| Ownership | Ai quyết định force close và pause rollout? | Runbook |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao chuyển traffic sang Pod mới không tự chuyển WebSocket đang mở?

*Gợi ý trả lời:* WebSocket là connection hai chiều đã thiết lập và thường gắn với backend cũ. Router chỉ chọn backend cho connection mới; cần close handshake và client reconnect.

**Câu 2.** HTTP/2 GOAWAY có tự di chuyển gRPC stream đang chạy không?

*Gợi ý trả lời:* Không. GOAWAY báo connection không nhận stream mới; RPC đang chạy có thể hoàn tất hoặc bị hủy theo deadline. Client cần reconnect/resume theo semantics ứng dụng.

**Câu 3.** Vì sao cần backoff và jitter khi drain nhiều Pod?

*Gợi ý trả lời:* Nhiều client có thể nhận tín hiệu đóng cùng lúc. Backoff/jitter phân tán reconnect, giảm handshake/auth storm và bảo vệ backend mới.

**Câu 4.** Vì sao cursor và acknowledgement cần ở tầng nghiệp vụ?

*Gợi ý trả lời:* Transport close không cho biết message cuối đã được xử lý bền vững hay chưa. Cursor/ack giúp replay đúng phần còn thiếu và deduplicate message trùng.

**Câu 5.** Pod đã NotReady thì có thể kết thúc process ngay không?

*Gợi ý trả lời:* Không mặc định. Readiness ngăn traffic mới sau propagation nhưng connection hiện tại vẫn có thể sống. Cần drain và graceful shutdown trong grace period.

**Câu 6.** Canary 5% connection có bảo đảm chỉ 5% message đi qua candidate không?

*Gợi ý trả lời:* Không. Connection có thời lượng khác nhau và một connection có thể gửi rất nhiều message. Cần đo connection age, message volume và session distribution.

**Câu 7.** Sticky session có thay thế được session store dùng chung không?

*Gợi ý trả lời:* Không. Affinity chỉ ảnh hưởng lựa chọn backend; khi Pod dừng, client reconnect có thể tới Pod khác. State cần được lưu bền vững hoặc tái tạo.

**Câu 8.** Khi nào nên force close stream còn hoạt động?

*Gợi ý trả lời:* Khi drain deadline đã hết và process cần kết thúc theo policy. Client phải có reconnect/resume hoặc hành vi lỗi rõ ràng; ghi telemetry và đối soát message/state.

## Kết luận

Chuyển phiên bản cho WebSocket, gRPC streaming và kết nối dài cần quản lý vòng đời connection từ lúc ngừng nhận kết nối mới tới khi stream hoàn tất, client reconnect và session được khôi phục. Readiness, EndpointSlice và load balancer giúp thay đổi định tuyến; chúng không tự di chuyển connection hoặc bảo đảm message đã được xử lý.

Hãy triển khai protocol-level drain: WebSocket close handshake, HTTP/2 GOAWAY/gRPC graceful stop, deadline cho stream, reconnect có backoff/jitter và resume bằng cursor/ack khi nghiệp vụ cần. Lưu session state ngoài memory của Pod, giữ protocol/data compatibility trong rollback window và đo active connection theo version. Chỉ kết thúc Pod khi drain hoàn tất hoặc force-close policy được kích hoạt; chỉ promotion khi reconnect capacity, resume correctness và business guardrail đạt.

