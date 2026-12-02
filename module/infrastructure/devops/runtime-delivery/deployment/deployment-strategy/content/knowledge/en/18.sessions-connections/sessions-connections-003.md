# Thiết kế graceful shutdown và thứ tự ngừng nhận yêu cầu

> **Chương:** Phiên và kết nối  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi một Pod hoặc instance cần dừng để deploy, scale down hay bảo trì, việc kết thúc process ngay lập tức có thể làm request đang xử lý bị ngắt, WebSocket bị rơi, RPC đang chạy thất bại hoặc client nhận lỗi kết nối. Graceful shutdown (dừng có kiểm soát) cho phép instance báo trước rằng nó sắp rời khỏi hệ thống, ngừng nhận công việc mới, hoàn tất hoặc đóng có chủ đích các request/connection đang tồn tại, rồi mới đóng dependency và thoát.

Thứ tự là yếu tố quyết định. Nếu đóng listener trước khi load balancer và service discovery ngừng gửi traffic, request mới vẫn có thể được định tuyến tới instance đang đóng. Nếu đóng database pool trước khi request đang chạy hoàn tất, handler có thể lỗi giữa chừng. Nếu chờ WebSocket vô hạn, rollout có thể không bao giờ hoàn tất và Pod cuối cùng vẫn bị kill khi hết termination grace period.

Sau bài học, người học có thể:

- Phân biệt ngừng nhận request mới, drain request đang chạy và đóng session dài hạn.
- Thiết kế state machine cho shutdown có giới hạn thời gian.
- Chọn thứ tự phối hợp giữa readiness, endpoint removal, load balancer và application listener.
- Drain HTTP/1.1 keep-alive, HTTP/2, gRPC, WebSocket và Server-Sent Events.
- Tính shutdown budget và xử lý session không thể tự kết thúc trong thời hạn.
- Cấu hình Kubernetes `preStop`, `SIGTERM`, `terminationGracePeriodSeconds`, readiness và PDB.
- Đóng outbound connection pool sau khi handler đã hoàn tất.
- Đo lường, kiểm thử và xử lý các tình huống shutdown không hoàn tất.

## 1. Graceful shutdown bảo vệ điều gì?

Một service có nhiều loại hoạt động tồn tại đồng thời:

- Request ngắn như HTTP GET/POST.
- Request dài như export report, upload hoặc streaming.
- Connection keep-alive được tái sử dụng cho nhiều request.
- HTTP/2 hoặc gRPC connection mang nhiều stream/RPC đồng thời.
- WebSocket/SSE giữ kết nối lâu để gửi dữ liệu liên tục.
- Outbound connection tới database, cache, broker hoặc service khác.

Graceful shutdown cần xử lý riêng từng loại. Việc đánh dấu Pod NotReady không tự đóng các kết nối đang mở. Việc đóng listener không tự hoàn tất các request đang chạy. Việc gọi `SIGTERM` không bảo đảm framework tự drain mọi protocol.

### 1.1. Ba mục tiêu cần đạt

1. **Ngăn nhận công việc mới:** hệ thống điều phối không chọn instance này cho request hoặc connection mới.
2. **Hoàn tất công việc đang tồn tại:** request/RPC ngắn được hoàn tất trong thời hạn; session dài được thông báo và đóng hoặc chuyển trạng thái theo policy.
3. **Đóng dependency an toàn:** chỉ đóng database pool, broker client và outbound connection sau khi handler không còn cần chúng.

### 1.2. Graceful shutdown khác restart và crash

| Tình huống | Đặc điểm | Kết quả mong muốn |
|---|---|---|
| Graceful shutdown | Có tín hiệu và thời gian để drain | Request hoàn tất hoặc được đóng có chủ đích |
| Restart cưỡng bức | Process dừng đột ngột hoặc hết grace period | Client có thể phải retry; server cần chịu được xử lý lại |
| Node/host crash | Không có cơ hội chạy shutdown hook | Client reconnect; trạng thái quan trọng phải nằm ngoài process |
| Rolling Update | Pod cũ bị thay thế dần | Pod mới Ready trước khi Pod cũ rời traffic |
| Scale down | Replica bị giảm | Các Pod bị chọn vẫn drain theo cùng chính sách |

Graceful shutdown giảm lỗi khi dừng có kế hoạch, nhưng không loại bỏ nhu cầu idempotency, retry và phục hồi khi process chết đột ngột.

## 2. Thứ tự ngừng nhận yêu cầu

Một trình tự phổ biến là: đánh dấu đang drain → readiness chuyển NotReady → chờ endpoint/load balancer cập nhật → ngừng nhận connection/request mới → drain request và session đang mở → đóng outbound dependency → thoát process.

Không nên hiểu đây là một chuỗi thời gian tuyệt đối giống nhau ở mọi nền tảng. Endpoint controller, ingress, cloud load balancer và application hook có thể hoạt động bất đồng bộ. Thiết kế cần đo propagation thực tế và có bước xác nhận thay vì chỉ sleep một khoảng thời gian tùy ý.

### 2.1. State machine gợi ý

| Trạng thái | Hành động | Điều kiện chuyển tiếp |
|---|---|---|
| `RUNNING` | Nhận request và connection mới bình thường | Nhận tín hiệu shutdown |
| `DRAINING` | Ghi nhận drain mode, readiness trả NotReady | Endpoint/service discovery bắt đầu loại instance |
| `DEREGISTERING` | Chờ routing layer ngừng chọn instance cho kết nối mới | Propagation/ack đạt hoặc hết propagation budget |
| `STOP_ACCEPTING` | Đóng listener hoặc từ chối connection mới; phát tín hiệu protocol phù hợp | Không còn connection/request mới hợp lệ |
| `DRAINING_ACTIVE` | Hoàn tất request/RPC đang chạy; thông báo và đóng session dài | Active work bằng 0 hoặc hết drain deadline |
| `CLOSING_DEPENDENCIES` | Đóng pool và client outbound theo thứ tự | Dependency đã đóng hoặc đạt close timeout |
| `EXITED` | Process thoát với mã trạng thái phù hợp | Hoàn tất |
| `FORCED_EXIT` | Hết grace period hoặc lỗi không thể phục hồi | Hệ thống runtime buộc kết thúc |

`DRAINING` và `STOP_ACCEPTING` là hai mốc khác nhau. Trong giai đoạn đầu, ứng dụng có thể vẫn giữ listener mở để các request đã được định tuyến trước đó hoàn tất handshake hoặc nhận phản hồi có kiểm soát. Sau khi routing layer đã ngừng gửi connection mới, ứng dụng mới đóng listener hoặc chuyển sang từ chối connection mới.

### 2.2. Sơ đồ thứ tự

```mermaid
flowchart TD
    A[Nhận SIGTERM hoặc lệnh drain] --> B[Đặt trạng thái DRAINING]
    B --> C[Readiness trả NotReady]
    C --> D[Endpoint / ingress / load balancer cập nhật]
    D --> E[Chờ propagation và xác nhận deregistration]
    E --> F[Ngừng nhận connection mới]
    F --> G[Drain request và RPC đang chạy]
    F --> H[Thông báo, đóng session dài hạn]
    G --> I{Còn active work khi hết deadline?}
    H --> I
    I -->|Có| J[Đóng cưỡng bức theo policy, ghi metric]
    I -->|Không| K[Đóng DB/cache/broker outbound pool]
    J --> K
    K --> L[Thoát process]
```

Thứ tự thực tế giữa request ngắn và session dài có thể chạy song song sau khi ngừng nhận mới. Tuy nhiên, outbound dependency chỉ nên đóng khi các handler/session cần nó đã hoàn tất hoặc đã được chuyển sang trạng thái không còn sử dụng dependency đó.

### 2.3. Tại sao readiness phải đổi trước?

Readiness cho biết instance có nên nhận traffic mới hay không. Khi bắt đầu drain, endpoint nên được đánh dấu không sẵn sàng trước khi listener bị đóng. Điều này cho routing layer thời gian cập nhật danh sách backend.

Readiness không phải cơ chế đóng kết nối. Một HTTP keep-alive hoặc HTTP/2 connection đã được thiết lập có thể tiếp tục gửi request/stream đến instance cũ. Vì vậy, cần thêm protocol drain và giới hạn thời gian connection.

### 2.4. Không phụ thuộc vào sleep cố định

Một lệnh `sleep 10` trong shutdown hook không chứng minh mọi load balancer đã cập nhật. Thời gian propagation phụ thuộc EndpointSlice, ingress controller, cloud LB, health check interval, connection draining và mạng.

Ưu tiên:

- Theo dõi endpoint state hoặc deregistration acknowledgement nếu nền tảng cung cấp.
- Đo thời gian từ readiness false đến request mới cuối cùng tới instance.
- Chọn propagation budget dựa trên p99/p99.9 thực đo và thêm margin.
- Có timeout rõ ràng để shutdown không chờ vô hạn.
- Nếu không thể nhận acknowledgement, giữ một khoảng chờ có căn cứ và tiếp tục quan sát lỗi connection.

## 3. Ngừng nhận request mới nhưng giữ request đang chạy

### 3.1. Drain mode ở application

Ứng dụng nên có một cờ drain mode được bật một lần và không tự quay về `RUNNING` trong cùng vòng đời process. Khi cờ được bật:

- Readiness endpoint trả trạng thái không sẵn sàng.
- Admission middleware từ chối request mới nếu request đến sau mốc stop-accepting.
- Request đã được nhận tiếp tục chạy trong giới hạn thời gian.
- Metrics ghi số request active và thời gian drain.
- Endpoint quản trị chỉ cho phép thao tác drain từ nguồn tin cậy.

Ví dụ pseudo-code:

```text
on_shutdown_signal():
    if compare_and_set(state, RUNNING, DRAINING):
        stop_advertising_readiness()
        notify_routing_layer_if_supported()
        wait_until_endpoint_propagation_or_deadline()
        state = STOP_ACCEPTING
        stop_accepting_new_connections()
        state = DRAINING_ACTIVE
        wait_for_active_requests_until(request_deadline)
        notify_and_close_long_lived_sessions()
        close_outbound_dependencies()
        exit_process()
```

Đây là trình tự khái niệm. Trong triển khai thực tế, request drain và session close có thể diễn ra song song với deadline riêng. Cần tránh gọi shutdown handler nhiều lần làm lặp side effect; tín hiệu lặp nên idempotent.

### 3.2. Request mới đến sau khi bắt đầu drain

Có thể có race giữa endpoint removal và routing cache. Nếu request mới vẫn tới instance:

- Nếu listener vẫn mở trong propagation phase, server có thể trả `503 Service Unavailable` hoặc phản hồi retryable phù hợp cho request chưa được nhận.
- Với HTTP/1.1, có thể trả header `Connection: close` cho response cuối cùng trong thời gian drain để client không tái sử dụng connection.
- Không trả lỗi cho request đã bắt đầu xử lý chỉ vì drain mode vừa bật.
- Client cần retry có backoff/jitter và idempotency key cho thao tác ghi.

Không retry tự động một POST có side effect nếu client không biết request đã commit hay chưa. Với thao tác quan trọng, cần idempotency key hoặc truy vấn trạng thái trước khi gửi lại.

### 3.3. Giới hạn thời gian request

Request có thể kéo dài hơn termination grace period. Mỗi loại request cần deadline riêng:

- Request API thông thường: deadline ngắn theo SLO.
- Export/report: có thể lưu job và trả job ID thay vì giữ HTTP connection.
- Upload: hỗ trợ resume/chunk hoặc từ chối phần mới khi đang drain.
- Streaming: gửi thông báo kết thúc và cho client reconnect.
- Transaction quan trọng: hoàn tất transaction nguyên tử hoặc rollback transaction chưa commit.

Không để request không giới hạn giữ process sống mãi. Nếu deadline kết thúc, trả lỗi/close có chủ đích và ghi rõ trạng thái để client xử lý.

## 4. Drain theo giao thức kết nối

Mỗi protocol có cách báo cho peer rằng server sắp ngừng phục vụ. Đóng TCP socket đột ngột là phương án cuối cùng vì client có thể thấy reset hoặc timeout.

### 4.1. HTTP/1.1 keep-alive

HTTP/1.1 có thể tái sử dụng một TCP connection cho nhiều request. Sau khi instance vào drain:

- Không nhận connection mới sau thời điểm stop-accepting.
- Hoàn tất request đang chạy.
- Với response cuối cùng trên connection đang drain, gửi `Connection: close` nếu phù hợp để báo client không tái sử dụng connection.
- Đóng socket sau khi response đã flush.
- Đặt idle timeout và maximum connection age để connection không tồn tại vô hạn.

Header `Connection: close` không phải cách đóng mọi kết nối ngay lập tức; nó báo peer đóng sau response hiện tại. Proxy có thể quản lý connection pool riêng nên phải kiểm tra cả kết nối client→proxy và proxy→backend.

### 4.2. HTTP/2

HTTP/2 cho phép nhiều stream đồng thời trên một connection. Đóng TCP ngay có thể làm nhiều stream đang hoạt động bị ảnh hưởng.

Graceful drain thường dùng frame `GOAWAY` để thông báo endpoint không nhận stream mới trên connection đó. Các stream đã được chấp nhận có thể hoàn tất theo deadline. Client có thể thiết lập connection mới tới endpoint khác.

Cần kiểm tra:

- Server/proxy có gửi GOAWAY khi shutdown không?
- Stream nào đã được chấp nhận và stream nào cần retry?
- Client có retry an toàn và giữ request ID/idempotency key không?
- Connection có được đóng sau khi active stream về 0 hoặc hết timeout không?

### 4.3. gRPC

gRPC thường chạy trên HTTP/2 và có thể có unary RPC, client/server streaming hoặc bidirectional streaming. Dùng graceful stop API của server library để ngừng nhận RPC mới và chờ RPC đang chạy trong giới hạn.

Với stream dài, cần deadline hoặc protocol-level signal để client reconnect. Một số thư viện có graceful stop với timeout; sau timeout có thể force stop. Kiểm tra hành vi chính xác của runtime/language và phiên bản gRPC đang dùng.

### 4.4. WebSocket

WebSocket là connection dài hạn. Khi drain:

1. Đánh dấu instance không nhận handshake mới.
2. Gửi close frame với mã phù hợp, thường `1001 Going Away`, kèm thông báo ngắn nếu ứng dụng có quy ước.
3. Cho client thời gian đóng handshake và lưu state cần thiết.
4. Đóng socket trước drain deadline.
5. Client reconnect tới endpoint mới với backoff và jitter.

Nếu session cần tiếp tục sau reconnect, lưu state ở shared store hoặc cung cấp resume token/cursor. Sticky session chỉ giúp định tuyến vào cùng backend trong thời gian connection còn sống; nó không bảo đảm session sống qua Pod termination.

### 4.5. Server-Sent Events (SSE)

SSE giữ HTTP response mở để server gửi event một chiều. Khi drain:

- Gửi event báo server sắp đóng nếu client protocol có hỗ trợ.
- Flush event cuối và đóng response có chủ đích.
- Client reconnect và gửi `Last-Event-ID` nếu cơ chế event ID được triển khai.
- Server mới tiếp tục từ cursor đã lưu, tránh mất hoặc gửi lặp ngoài kiểm soát.

### 4.6. Database và outbound connection pool

Sau khi request/stream đã kết thúc, đóng pool theo thứ tự:

1. Ngừng nhận request/handler mới có thể tạo truy vấn.
2. Chờ handler và transaction đang chạy hoàn tất.
3. Dừng scheduler/producer nội bộ có thể mở connection mới theo policy riêng.
4. Flush telemetry/log cần thiết.
5. Đóng broker, cache và database pool theo thứ tự dependency.
6. Thoát process.

Không đóng database pool ngay khi nhận SIGTERM nếu HTTP handler còn đang chạy. Ngược lại, không giữ pool mở sau khi tất cả handler đã dừng quá lâu; connection có thể giữ quota và làm shutdown kéo dài.

## 5. Session dài hạn và trạng thái cần bảo toàn

### 5.1. Session không đồng nghĩa connection

Một user session có thể tồn tại lâu hơn một TCP connection. Ví dụ user đăng nhập trên trình duyệt, connection WebSocket bị đóng rồi mở lại; session xác thực vẫn tồn tại nếu token/cookie và server-side state còn hợp lệ.

Phân biệt:

- **Transport connection:** TCP/TLS/QUIC connection.
- **Protocol stream:** HTTP/2 stream, gRPC RPC hoặc SSE response.
- **Application session:** trạng thái đăng nhập, giỏ hàng, workflow hoặc phiên tương tác.
- **Server-local state:** dữ liệu chỉ nằm trong memory của một instance.

Graceful shutdown có thể đóng transport mà không làm mất application session nếu state được lưu bền vững hoặc client có thể khôi phục. Trạng thái quan trọng không nên chỉ nằm trong memory của Pod nếu cần sống qua deploy.

### 5.2. Chuyển session hoặc reconnect

Các lựa chọn:

- **Reconnect:** client kết nối lại tới instance khác và tải session từ shared store.
- **Resume token/cursor:** client gửi token/cursor để tiếp tục stream hoặc workflow.
- **Session handoff:** server ghi checkpoint rồi cấp thông tin tiếp tục cho instance mới.
- **Close and restart:** đóng session có chủ đích và yêu cầu người dùng khởi động lại luồng.

Không phải session nào cũng cần migrate. Chọn cách phù hợp với tính chất nghiệp vụ và chi phí đồng bộ.

### 5.3. Xử lý session không thể đóng ngay

Nếu một WebSocket hoặc stream không thể kết thúc trong deadline:

- Gửi thông báo và close frame trước deadline.
- Lưu cursor/checkpoint hoặc state tối thiểu.
- Đặt maximum lifetime để session có cơ hội reconnect định kỳ.
- Có policy force close khi hết grace period.
- Ghi metric số session bị force close và nguyên nhân.

Không cho một session vô hạn chặn rollout. Với kết nối quan trọng, thiết kế reconnect/resume là một phần của protocol ứng dụng.

## 6. Tính shutdown budget

Kubernetes hoặc process supervisor chỉ dành cho ứng dụng một khoảng thời gian trước khi kết thúc cưỡng bức. Shutdown plan phải nằm trong ngân sách đó.

### 6.1. Các thành phần thời gian

Gọi:

- (T_{prop}): thời gian readiness/endpoint/load balancer propagation chưa được tiêu thụ trước khi process bắt đầu phần drain sau SIGTERM.
- (T_{req}): thời gian chờ request/RPC đang chạy.
- (T_{session}): thời gian thông báo và đóng session dài hạn.
- (T_{deps}): thời gian đóng outbound dependency và flush dữ liệu.
- (T_{hook}): thời gian chạy `preStop` hoặc hook trước tín hiệu process.
- (T_{margin}): khoảng dự phòng cho scheduling, jitter và sai số đo.

Nếu propagation wait, request drain và session drain được thực hiện sau hook, ước lượng bảo thủ là:

\[
T_{grace} \geq T_{hook} + T_{prop} + \max(T_{req}, T_{session}) + T_{deps} + T_{margin}
\]

Nếu request drain và session drain chạy tuần tự, phải dùng tổng thời gian của hai giai đoạn thay vì `max`. Nếu `preStop` đã chờ hết propagation window, không cộng lại cùng khoảng đó vào `T_{prop}`; hãy tính mỗi khoảng thời gian đúng một lần. Cần tính theo cách triển khai thực tế, không dùng công thức để che đi một bước đang chờ vô hạn.

### 6.2. Ví dụ

Giả sử đo staging cho thấy:

| Thành phần | Ngân sách |
|---|---:|
| Hook bật drain mode rồi trả về | 3 giây |
| Endpoint/LB propagation còn lại sau hook | 8 giây |
| Request/RPC đang chạy | 20 giây |
| WebSocket close/reconnect notice | 15 giây |
| Đóng outbound pool và flush | 5 giây |
| Margin | 10 giây |

Nếu request và session drain chạy song song, tổng ước lượng là 3 + 8 + max(20, 15) + 5 + 10 = 46 giây. Nếu tuần tự, cần 61 giây. Có thể cấu hình grace period 75–90 giây sau khi kiểm thử và tính cả giới hạn của nền tảng. Đây chỉ là ví dụ; hãy dùng p99/p99.9 và worst-case có thể kiểm soát.

### 6.3. Deadline lồng nhau

Các timeout phải giảm dần theo tầng:

- Client request timeout không được dài hơn khả năng server hoàn tất request.
- Application drain deadline phải ngắn hơn process grace period.
- `preStop` hook phải nằm trong tổng termination grace period, không được coi là thời gian miễn phí.
- Load balancer deregistration delay và idle timeout phải phù hợp với application drain.
- Session max lifetime/close timeout phải có điểm kết thúc trước khi process bị kill.

Nếu load balancer chờ 60 giây nhưng Pod chỉ có 30 giây grace period, Pod có thể bị kill trước khi LB ngừng gửi traffic. Nếu app chờ request 120 giây nhưng grace period là 60 giây, request dài có thể bị cắt ở giây 60.

## 7. Graceful shutdown trên Kubernetes

### 7.1. Pod termination diễn ra thế nào?

Khi Pod bị xóa hoặc Deployment thay thế Pod, Kubernetes bắt đầu termination. Control plane bắt đầu cập nhật EndpointSlice để đánh dấu endpoint đang terminating/not-ready, trong khi kubelet chạy `preStop` hook nếu có; hai hoạt động này có thể diễn ra đồng thời. Sau khi hook hoàn tất, container nhận tín hiệu dừng (thường là `SIGTERM`); hết `terminationGracePeriodSeconds`, runtime có thể gửi `SIGKILL`.

Một số hoạt động như endpoint propagation và `preStop` có thể diễn ra bất đồng bộ. Không dựa vào giả định rằng mọi proxy đã bỏ endpoint trước khi hook bắt đầu. Ứng dụng cần readiness false, drain mode và quan sát request còn đến trong khoảng propagation.

`terminationGracePeriodSeconds` là tổng thời gian cho termination, bao gồm cả thời gian chạy `preStop`. Nếu hook chờ 20 giây và grace period là 60 giây, ứng dụng sau SIGTERM chỉ còn khoảng 40 giây cho phần còn lại.

### 7.2. Ví dụ Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-service
  namespace: prod
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: api-service
  template:
    metadata:
      labels:
        app: api-service
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
            - name: admin
              containerPort: 8081
          readinessProbe:
            httpGet:
              path: /ready
              port: admin
            periodSeconds: 2
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /live
              port: admin
            periodSeconds: 10
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: admin
```

Ví dụ giả định ứng dụng cung cấp endpoint quản trị `/internal/drain` để bật drain mode, làm readiness chuyển NotReady rồi trả về. Sau đó handler `SIGTERM` tiếp tục chờ propagation budget trước khi đóng listener. Endpoint này phải được bảo vệ, không expose công khai. Thay image digest bằng artifact đã xác minh. Cấu hình thực tế cần được kiểm tra theo ingress, service mesh và load balancer đang dùng.

### 7.3. Readiness và liveness có mục tiêu khác nhau

- Readiness: instance có nhận traffic mới hay không. Khi drain bắt đầu, trả NotReady.
- Liveness: process còn sống và có thể tiếp tục chạy hay không. Không đổi liveness thành fail chỉ để rút instance khỏi traffic; kubelet có thể restart process và cắt request đang chạy.
- Startup probe: dành cho ứng dụng khởi động chậm, tránh liveness kiểm tra quá sớm.

Không dùng liveness fail như tín hiệu drain. Dùng readiness và application drain state.

### 7.4. `preStop` và `SIGTERM`

`preStop` chạy trước khi container nhận `SIGTERM`. Hook có thể gọi endpoint nội bộ để ứng dụng:

1. Chuyển sang drain mode.
2. Đánh dấu readiness false.
3. Chờ routing propagation trong giới hạn.
4. Trả kết quả cho hook; sau đó kubelet gửi SIGTERM.

Ứng dụng vẫn cần xử lý SIGTERM idempotent vì Pod có thể bị dừng theo đường khác hoặc hook không chạy như dự kiến. Không đặt toàn bộ logic shutdown trong `preStop` rồi giả định process sẽ luôn nhận đủ tín hiệu.

### 7.5. PodDisruptionBudget

PDB giới hạn số Pod sẵn sàng bị gián đoạn đồng thời bởi các voluntary disruption như eviction qua Eviction API. PDB hỗ trợ bảo vệ capacity khi node drain hoặc thao tác bảo trì, nhưng không thay thế graceful shutdown và không bảo đảm một connection sẽ hoàn tất.

PDB cũng không phải cơ chế giới hạn mọi lần xóa Pod do controller rollout; Deployment rollout được điều khiển bởi `maxUnavailable`/`maxSurge`. Cần cấu hình cả rollout strategy, PDB, readiness và termination grace period theo capacity thực tế.

### 7.6. Tác động của autoscaling và node drain

Scale down do HPA hoặc cluster autoscaler cũng có thể kết thúc Pod. Graceful shutdown phải hoạt động cho mọi nguyên nhân termination, không chỉ khi deploy. Với node drain, PDB có thể làm eviction chờ; khi node mất đột ngột, hook không có cơ hội chạy.

## 8. Load balancer, ingress và service mesh

### 8.1. Endpoint removal chưa chắc đóng connection

Service/EndpointSlice removal thường ảnh hưởng lựa chọn backend cho connection mới. Connection đã tồn tại ở load balancer, ingress hoặc sidecar có thể tiếp tục gửi request tới backend cũ.

Cần kiểm tra riêng:

- Client → external load balancer.
- Load balancer → ingress/gateway.
- Ingress → Pod.
- Sidecar/proxy → upstream service.
- Service mesh endpoint discovery và connection pool.

Mỗi hop có health check, endpoint cache và connection-drain policy riêng.

### 8.2. Deregistration delay

Một số cloud load balancer cho phép đặt thời gian deregistration/draining. Trong thời gian này, LB ngừng tạo connection mới tới target nhưng có thể cho connection đang hoạt động hoàn tất theo chính sách provider.

Không đặt delay quá ngắn nếu có request dài; cũng không đặt quá dài nếu target đã không còn phục vụ hoặc capacity cần được giải phóng. So sánh delay với app drain deadline và termination grace period.

### 8.3. Service mesh

Sidecar có thể giữ connection pool và retry riêng. Khi Pod drain:

- Proxy cần nhận biết endpoint đang terminating.
- Upstream connection pool phải ngừng mở connection mới tới endpoint đó.
- Active request/stream được drain theo timeout.
- Proxy và application phải phối hợp thứ tự dừng; sidecar không được thoát trước khi app hoàn tất nếu traffic còn đi qua sidecar.

Một số mesh có lifecycle coordination riêng giữa proxy và application container. Kiểm tra hành vi của phiên bản mesh đang dùng, đặc biệt thứ tự container termination và proxy shutdown.

## 9. Ứng dụng với Rolling Update, Blue-Green, Canary và Recreate

### 9.1. Rolling Update

Rolling Update thay Pod theo từng đợt. Để tránh mất capacity:

- Pod mới phải Ready trước khi Pod cũ bị loại theo chiến lược.
- Pod cũ chuyển NotReady trước khi đóng listener.
- Giữ thời gian drain phù hợp với request/session dài.
- `maxUnavailable: 0` có thể giữ capacity nhưng cần tài nguyên cho surge replica.
- Kiểm tra PDB, HPA và node capacity để rollout không bị kẹt.

### 9.2. Blue-Green

Blue-Green chuyển traffic từ blue sang green. Sau cutover:

- Ngừng gửi connection mới đến blue.
- Cho request và session hiện tại trên blue drain.
- Giữ blue sống trong rollback window nếu cần quay lại.
- Nếu rollback, bảo đảm green/blue không cùng xử lý một session hoặc transaction theo cách gây duplicate.

Không scale down blue ngay khi DNS/load balancer đổi route; connection cũ có thể vẫn tồn tại.

### 9.3. Canary

Canary giảm dần traffic vào stable và tăng vào candidate. Khi dừng canary:

- Ngừng mở connection mới đến candidate.
- Giữ hoặc đóng stream đang hoạt động theo deadline.
- Đo connection distribution thực tế; tỷ lệ request không nhất thiết bằng tỷ lệ connection, đặc biệt với HTTP/2 và WebSocket.
- Nếu abort, chuyển request mới về stable và drain candidate đang hoạt động.

### 9.4. Recreate

Recreate dừng phiên bản cũ trước khi tạo phiên bản mới nên có thể gây downtime. Graceful shutdown vẫn cần để hoàn tất request, lưu session state và đóng dependency. Nếu downtime được chấp nhận, thông báo client và dùng maintenance response/retry policy để giảm lỗi.

### 9.5. So sánh

| Chiến lược | Vai trò của graceful shutdown | Rủi ro session/connection |
|---|---|---|
| Recreate | Drain trước khi dừng toàn bộ old replicas | Downtime rõ; session dài cần reconnect/resume |
| Rolling Update | Drain từng Pod khi Pod mới Ready | Connection phân tán giữa Pod cũ/mới; cần readiness và grace budget |
| Blue-Green | Drain toàn bộ blue sau khi traffic chuyển sang green | Connection cũ có thể còn bám blue trong rollback window |
| Canary | Drain candidate khi abort hoặc kết thúc wave | HTTP/2/WebSocket có thể làm phân phối request khác tỷ lệ traffic cấu hình |

## 10. Quan sát và đo graceful shutdown

Không thể chứng minh shutdown tốt chỉ bằng việc Pod biến mất khỏi `kubectl get pods`. Cần đo từ lúc bắt đầu drain đến request/connection cuối cùng và xác nhận không có lỗi tăng bất thường.

### 10.1. Metric cần có

| Metric | Ý nghĩa |
|---|---|
| `shutdown_phase` | Giai đoạn shutdown hiện tại |
| `shutdown_duration_seconds` | Tổng thời gian shutdown |
| `shutdown_forced_total` | Số lần phải force close hoặc bị hết grace period |
| `active_requests` | Request đang xử lý |
| `active_http2_streams` | Stream HTTP/2 đang hoạt động |
| `active_grpc_rpcs` | RPC đang chạy |
| `active_websocket_sessions` | WebSocket còn mở |
| `active_sse_streams` | SSE stream còn mở |
| `connection_drain_duration_seconds` | Thời gian từ drain đến connection cuối |
| `requests_after_not_ready_total` | Request mới vẫn đến sau khi readiness false |
| `shutdown_dependency_close_seconds` | Thời gian đóng DB/cache/broker pool |
| `termination_grace_remaining_seconds` | Ngân sách shutdown còn lại |

Tên metric tùy ứng dụng. Tránh label theo raw user ID, session ID hoặc connection ID vì cardinality cao và có thể chứa thông tin nhạy cảm.

### 10.2. Log và trace

Ghi các mốc:

- Shutdown signal received.
- Drain mode enabled và readiness changed.
- Endpoint/LB deregistration requested/acknowledged.
- Stop accepting new connections.
- Active request/session count theo loại.
- Last request/stream completed.
- Outbound pool close started/completed.
- Grace deadline reached hoặc forced close.
- Process exit code và termination reason.

Gắn Pod UID, release version, node/zone và trace ID nếu có. Không log cookie, token, payload riêng tư hoặc nội dung session.

### 10.3. Guardrail

Ví dụ guardrail cần xác định theo SLO:

- Không có request bị reset tăng vượt ngưỡng trong rollout.
- Số request đến Pod sau deregistration giảm về 0 trong propagation budget.
- Tỷ lệ shutdown bị force không vượt ngưỡng.
- p95/p99 latency không tăng bất thường khi drain replica.
- Số WebSocket reconnect và lỗi gRPC không vượt mức chấp nhận.
- Pod mới Ready trước khi Pod cũ rời capacity cần thiết.

## 11. Xử lý lỗi và tình huống biên

### 11.1. Hết termination grace period

Khi hết grace period, container có thể bị `SIGKILL`. Mọi request/connection còn lại bị cắt. Hãy:

- Chọn grace period dựa trên số đo và deadline thật.
- Giới hạn request/stream để không vượt shutdown budget.
- Force close session dài có thông báo và reconnect/resume.
- Ghi metric và alert khi shutdown thường xuyên chạm deadline.
- Không tăng grace period vô hạn để che một handler bị treo.

### 11.2. Pod bị kill trước khi nhận SIGTERM

Node crash, OOM kill hoặc runtime failure có thể bỏ qua graceful hook. Client phải có reconnect/retry; server cần state bền vững, idempotency và transaction để phục hồi. Graceful shutdown là đường tối ưu cho termination có kế hoạch, không phải bảo đảm duy nhất về độ tin cậy.

### 11.3. Load balancer vẫn gửi traffic sau khi app đã đóng listener

Đây thường là race hoặc propagation budget không đủ. Xem log theo timestamp, endpoint state, LB health check và connection pool. Có thể giữ listener ở chế độ trả lỗi retryable trong một khoảng chuyển tiếp, nhưng phải tránh xử lý side effect sau khi đã tuyên bố không nhận request mới.

### 11.4. Request ghi đã commit nhưng client không nhận response

Server có thể commit database rồi connection bị đóng trước khi response đến client. Client retry có thể tạo duplicate. Dùng idempotency key, unique constraint hoặc trạng thái operation có thể truy vấn để bảo đảm retry an toàn.

### 11.5. Session sticky không rời Pod

Sticky session có thể tiếp tục định tuyến client vào Pod cũ dù Pod đã NotReady nếu proxy giữ connection hoặc cookie affinity. Kiểm tra chính sách stickiness, connection pool và thời gian affinity. Có thể cần giảm maximum connection age hoặc gửi close/reconnect signal.

### 11.6. Shutdown lặp hoặc nhiều tín hiệu

SIGTERM có thể được gửi lặp hoặc endpoint drain bị gọi nhiều lần. Dùng state transition nguyên tử; lần gọi sau đọc trạng thái hiện tại và tiếp tục/return mà không khởi tạo một quy trình shutdown mới gây race.

## 12. Runbook shutdown cho một Pod

Khi Pod chuẩn bị bị thay thế:

1. Nhận tín hiệu termination hoặc drain request.
2. Ghi release version, Pod UID và timestamp vào log.
3. Bật drain mode; readiness trả NotReady.
4. Xác nhận endpoint/service discovery và load balancer bắt đầu loại Pod.
5. Trong propagation window, quan sát request mới còn đến; xử lý theo policy.
6. Ngừng accept connection mới; phát GOAWAY/close signal phù hợp với protocol.
7. Chờ active request/RPC hoàn tất theo deadline.
8. Thông báo WebSocket/SSE và đóng session hoặc lưu resume cursor.
9. Xác nhận không còn handler sử dụng database/cache/broker pool.
10. Flush telemetry và đóng outbound dependencies.
11. Thoát trước khi termination grace period hết.
12. Nếu deadline bị chạm, ghi số request/session bị force close và điều tra.

Nếu rollout bị pause giữa quá trình drain, không tự đưa Pod về Ready nếu nó đã đóng listener hoặc bắt đầu shutdown. Chỉ resume phục vụ nếu ứng dụng có state machine cho phép hủy drain an toàn và mọi dependency/listener vẫn khỏe; nếu không, để Pod kết thúc và giữ capacity bằng replica mới.

## 13. Bài thực hành: kiểm chứng thứ tự graceful shutdown

Thực hiện trên Kubernetes staging hoặc môi trường local có load balancer/proxy. Dùng request giả lập; không thử trên production.

1. **Tạo service mẫu.** Có endpoint `/ready`, `/live`, `/internal/drain`, API request có thời gian xử lý và metric active request.
2. **Mở nhiều kiểu kết nối.** Tạo HTTP/1.1 keep-alive, HTTP/2/gRPC stream và WebSocket/SSE nếu ứng dụng hỗ trợ.
3. **Ghi baseline.** Đo request rate, active connection, latency và số session trước rollout.
4. **Bắt đầu drain.** Gọi internal drain endpoint hoặc xóa Pod; ghi timestamp readiness false.
5. **Đo propagation.** Theo dõi EndpointSlice, ingress/LB và request mới cuối cùng đến Pod.
6. **Kiểm tra protocol.** Xác nhận HTTP response hoàn tất, HTTP/2 GOAWAY/gRPC graceful stop, WebSocket close frame và SSE reconnect theo thiết kế.
7. **Kiểm tra dependency.** Giữ một request đang truy vấn database; xác minh DB pool chỉ đóng sau khi request hoàn tất hoặc deadline được xử lý.
8. **Thử session dài.** Giữ WebSocket lâu hơn drain deadline; xác minh server thông báo, force close có kiểm soát và client reconnect/resume.
9. **Thử timeout.** Cấu hình grace period ngắn trong staging; xác minh metric báo forced shutdown và không tuyên bố drain thành công giả.
10. **Thử rollout.** Cập nhật Deployment với `maxSurge`/`maxUnavailable` phù hợp; xác minh Pod mới Ready trước khi Pod cũ rời capacity.
11. **Thử failure.** Mô phỏng Pod OOM/kill để xác nhận client retry và idempotency bảo vệ thao tác ghi.
12. **Báo cáo.** So sánh thời gian drain p50/p95/p99, số connection reset, reconnect, request đến sau readiness false và số lần chạm grace deadline.

Bảng kết quả:

| Chỉ số | Kết quả |
|---|---|
| `terminationGracePeriodSeconds` | … |
| `preStop` duration | … |
| Readiness false → endpoint removed | … |
| Endpoint removed → request mới cuối cùng | … |
| Active request drain duration p50/p95/p99 | … |
| HTTP/2 active stream cuối cùng kết thúc | … |
| gRPC active RPC cuối cùng kết thúc | … |
| WebSocket/SSE close và reconnect result | … |
| Outbound pool close duration | … |
| Request/connection bị force close | … |
| Request reset/5xx trong rollout | … |
| Pod mới Ready trước Pod cũ termination | … |
| Shutdown chạm grace deadline | … |

**Tiêu chí hoàn thành:** người học chứng minh readiness và endpoint removal diễn ra trước khi listener bị đóng; request đang chạy có thời hạn hoàn tất; session dài được thông báo/đóng hoặc resume; dependency đóng sau handler; và shutdown hoàn thành trong grace budget với metric xác nhận.

## 14. Checklist trước khi bật graceful shutdown

- [ ] Ứng dụng có state machine shutdown idempotent.
- [ ] Readiness chuyển NotReady ngay khi drain bắt đầu.
- [ ] Liveness không bị dùng nhầm để rút traffic.
- [ ] Đã đo endpoint/LB/service mesh propagation.
- [ ] Listener chỉ ngừng nhận connection mới sau khi routing layer có thời gian cập nhật.
- [ ] HTTP/1.1 keep-alive được đóng sau response cuối phù hợp.
- [ ] HTTP/2/gRPC có graceful drain/GOAWAY theo library.
- [ ] WebSocket/SSE có close/reconnect/resume policy.
- [ ] Request/RPC có deadline và retry/idempotency phù hợp.
- [ ] Active handler hoàn tất trước khi DB/cache/broker pool đóng.
- [ ] `preStop` và `SIGTERM` phối hợp đúng; tính cả hook vào grace period.
- [ ] `terminationGracePeriodSeconds` lớn hơn shutdown budget có margin.
- [ ] PDB, `maxSurge`, `maxUnavailable`, HPA và node drain được kiểm tra cùng nhau.
- [ ] Có metric active connection/request, drain duration và forced shutdown.
- [ ] Đã diễn tập Pod bị kill đột ngột và client reconnect/retry.
- [ ] Runbook xác định người chịu trách nhiệm và cách xử lý khi drain không hoàn tất.

**Nguyên tắc vận hành:** báo cho hệ thống routing ngừng chọn instance trước; sau đó ngừng nhận connection mới, drain request/session hiện tại, rồi mới đóng outbound dependency và process. Hãy đo từng khoảng thời gian, đặt deadline có margin và thiết kế reconnect/idempotency cho những kết nối không thể bảo đảm hoàn tất trước khi instance dừng.
