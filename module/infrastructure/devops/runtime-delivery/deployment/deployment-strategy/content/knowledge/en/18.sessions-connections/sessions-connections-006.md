# Giữ an toàn cho giao dịch đang chạy khi instance bị thay thế

> **Phạm vi bài học:** Phiên và kết nối (Sessions & Connections) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn thay thế Pod/instance trong Rolling Update, Canary, Blue-Green, Recreate hoặc khi node bị drain mà vẫn bảo vệ request, session, kết nối và transaction đang chạy. Trọng tâm là graceful shutdown, connection draining, readiness, load balancer propagation, database transaction, WebSocket/gRPC và retry an toàn.

## 1. Vì sao thay instance có thể làm hỏng giao dịch đang chạy?

Một instance có thể đang xử lý nhiều loại công việc khi hệ thống quyết định thay thế nó:

- HTTP request đang đọc dữ liệu hoặc chờ downstream.
- Giao dịch checkout đang cập nhật order và payment.
- Database transaction đã mở nhưng chưa commit.
- gRPC call hoặc HTTP/2 stream còn hoạt động.
- WebSocket/SSE đang giữ kết nối lâu dài.
- Consumer đang xử lý message nhưng chưa commit và ACK.
- Background job đang gọi dịch vụ ngoài.
- Người dùng đang giữ session trong memory của instance.

Nếu Pod bị dừng ngay khi rollout, request có thể mất giữa chừng. Client có thể nhận timeout dù database đã commit; retry không an toàn có thể tạo giao dịch trùng. Một kết nối WebSocket có thể bị đóng mà client không biết cần khôi phục trạng thái từ đâu. Worker có thể ACK message trước khi lưu kết quả, khiến công việc bị mất.

Mục tiêu của **graceful shutdown** là đưa instance ra khỏi luồng nhận công việc mới, cho phép công việc đang chạy hoàn tất trong một giới hạn thời gian, đóng tài nguyên đúng thứ tự và chỉ buộc dừng khi đã có chính sách xử lý phần còn lại.

~~~text
          Trước khi thay instance
 Client ────────────────> Instance A
                            |
                            +── HTTP request đang chạy
                            +── DB transaction đang mở
                            +── WebSocket đang kết nối
                            +── Worker đang xử lý message

          Bắt đầu drain
 Load Balancer ──> Instance B (Ready)
       |
       +── Ngừng đưa request mới đến A
                            |
                            +── Request đang chạy tiếp tục
                            +── Transaction commit/rollback
                            +── WebSocket được thông báo reconnect
                            +── Worker ngừng nhận job mới

          Kết thúc drain
 Instance A ──> đóng listener/pool ──> process exit
~~~

Graceful shutdown không bảo đảm mọi kết nối sống mãi. Nó tạo một khoảng chuyển tiếp có kiểm soát để giảm request bị cắt, tránh side effect trùng và giúp client tiếp tục công việc một cách an toàn.

## 2. Phân biệt session, connection, request và transaction

Các khái niệm này thường bị gộp chung, nhưng mỗi loại có vòng đời và cách phục hồi khác nhau.

| Thành phần | Ý nghĩa | Khi instance bị thay thế |
| --- | --- | --- |
| **Session** | Trạng thái người dùng hoặc ứng dụng qua nhiều request | Cần giữ ở kho dùng chung, token hoặc cơ chế khôi phục |
| **Connection** | Kênh giao tiếp đang mở giữa client và server | Có thể drain, đóng có thông báo hoặc reconnect |
| **Request** | Một lần gọi API hoặc thao tác protocol | Cần hoàn tất, trả lỗi có thể retry hoặc tiếp tục bằng operation ID |
| **Transaction** | Một đơn vị thay đổi dữ liệu có ranh giới commit/rollback | Phải commit hoặc rollback có kiểm soát |
| **Stream** | Luồng dữ liệu nhiều message trên một connection | Cần dừng nhận stream mới, hoàn tất hoặc resume |
| **Background job** | Công việc bất đồng bộ được scheduler/broker giao | Cần checkpoint, lease, ACK đúng thứ tự và idempotency |

Một session có thể tồn tại lâu hơn một connection. Người dùng có thể mở nhiều connection trong cùng session. Một HTTP request có thể mở transaction database; một WebSocket connection có thể gửi nhiều command và mỗi command có transaction riêng.

Khi thay instance, không nhất thiết phải giữ nguyên TCP connection. Điều quan trọng là giữ được trạng thái nghiệp vụ và có thể hoàn tất hoặc tiếp tục công việc mà không gây mất dữ liệu.

## 3. Vòng đời connection draining

Một quy trình drain tốt có các giai đoạn rõ ràng:

1. **Mark draining:** instance chuyển sang trạng thái đang dừng; readiness trả về không sẵn sàng.
2. **Remove from new traffic:** EndpointSlice, ingress, service mesh hoặc load balancer ngừng chọn instance cho request mới.
3. **Wait for propagation:** chờ dataplane và connection pool cập nhật route.
4. **Stop accepting new work:** ngừng nhận connection/request mới; connection hiện tại có thể tiếp tục trong giới hạn.
5. **Finish in-flight work:** cho request, transaction và job đang chạy hoàn tất.
6. **Close long-lived connections:** gửi thông báo reconnect/GOAWAY hoặc đóng stream theo protocol.
7. **Close dependencies:** đóng database pool, broker connection và client nội bộ sau khi handler đã kết thúc.
8. **Exit before deadline:** process kết thúc trong termination grace period.

### 3.1. Đánh dấu draining trước khi đóng listener

Ứng dụng nên có một trạng thái nội bộ như STARTING, READY, DRAINING và STOPPED. Khi nhận tín hiệu drain:

- Readiness endpoint chuyển sang không đạt.
- Service discovery không còn quảng bá instance như backend sẵn sàng.
- Router nội bộ từ chối phân công công việc mới.
- Các handler đang chạy tiếp tục đến điểm hoàn tất an toàn.
- Metrics ghi số request/stream/job còn hoạt động.

Không nên dùng liveness probe để thể hiện trạng thái drain. Liveness trả lỗi có thể khiến kubelet restart container, trong khi mục tiêu là dừng có kiểm soát. Readiness dùng để loại instance khỏi traffic; liveness dùng để phát hiện process không còn hoạt động đúng.

### 3.2. Thời gian propagation của routing

Readiness trả false không làm mọi load balancer dừng gửi request ngay lập tức. Có thể có độ trễ do:

- Kubernetes EndpointSlice controller và kube-proxy.
- Ingress controller hoặc Gateway cập nhật endpoint.
- Service mesh xDS propagation.
- Cloud load balancer health check interval.
- Connection pool ở client giữ connection cũ.
- DNS cache hoặc service discovery cache.
- HTTP keep-alive và HTTP/2 connection multiplexing.

Cần đo thời gian thực tế ở từng lớp. Một khoảng chờ cố định chỉ là buffer; không thay thế health/endpoint acknowledgement nếu nền tảng cung cấp tín hiệu đó.

### 3.3. Không nhận request mới nhưng vẫn hoàn tất request cũ

Sau khi instance vào DRAINING, server cần phân biệt:

- Connection mới: từ chối hoặc không còn nhận.
- Request mới trên connection cũ: có thể từ chối bằng status phù hợp hoặc kết thúc theo protocol.
- Request đã bắt đầu: cho phép hoàn tất trong giới hạn.
- Request có side effect chưa rõ kết quả: dùng operation ID để đối soát trước retry.

Không đóng toàn bộ socket ngay khi readiness chuyển false. Điều đó có thể cắt các request đang chạy và làm mất cơ hội hoàn tất transaction.

## 4. Xác định ngân sách thời gian drain

Termination grace period phải đủ cho propagation, request đang chạy, transaction và cleanup. Tuy nhiên, đặt thời gian quá dài làm rollout chậm và giữ tài nguyên.

Một ngân sách minh họa:

| Giai đoạn | Thời gian mẫu | Điều kiện hoàn tất |
| --- | ---: | --- |
| Mark draining | 1 giây | Readiness đã báo không sẵn sàng |
| Route propagation | 10 giây | Gateway/LB ngừng chọn backend mới |
| Finish short requests | 20 giây | Request trong giới hạn đã hoàn tất |
| Finish transaction/job | 30 giây | Commit/rollback/checkpoint xong |
| Close streams and pools | 10 giây | Connection được đóng đúng thứ tự |
| Safety margin | 10 giây | Có thời gian cho shutdown cuối |

Các giá trị chỉ minh họa; không cộng máy móc nếu một số giai đoạn diễn ra song song. Cần đo p95/p99 request duration, thời gian transaction dài nhất, thời gian drain thực tế và giới hạn của load balancer.

### 4.1. Quan hệ giữa các timeout

Cần phối hợp:

- Request timeout ở Gateway/client.
- Maximum request duration của ứng dụng.
- Database statement/transaction timeout.
- Load balancer deregistration delay.
- Broker visibility timeout hoặc consumer lease.
- WebSocket/gRPC graceful shutdown timeout.
- preStop hook duration.
- terminationGracePeriodSeconds.
- Deadline của pipeline/rollout.

Termination grace period phải bao phủ thời gian preStop cộng thời gian ứng dụng xử lý SIGTERM và thoát. Nếu preStop chờ 20 giây trong grace period 60 giây, ứng dụng còn tối đa khoảng 40 giây cho phần shutdown tiếp theo.

### 4.2. Đặt giới hạn cho công việc dài

Nếu request có thể chạy 20 phút nhưng Pod chỉ được giữ 60 giây, không thể dựa vào graceful shutdown để bảo vệ toàn bộ công việc. Cần thiết kế:

- Chia nhỏ thành job có checkpoint.
- Lưu tiến độ bền vững.
- Cho phép resume từ cursor/sequence.
- Dùng idempotency key cho mỗi bước.
- Đưa tác vụ dài sang queue/background worker.
- Có chính sách cancel hoặc chuyển owner.

Không giữ một HTTP request vô hạn chỉ để tránh mất công việc. Hãy biến công việc dài thành workflow có trạng thái.

## 5. Kubernetes Pod termination và graceful shutdown

Khi Pod bị xóa hoặc thay thế, Kubernetes thực hiện quy trình termination có thời hạn. Ứng dụng cần phối hợp với kubelet, EndpointSlice và load balancer.

### 5.1. Trình tự tổng quát

Khi Pod bị đánh dấu terminating:

- Control plane cập nhật trạng thái endpoint; endpoint terminating không còn được xem là ready cho traffic thông thường.
- Kubelet chạy lifecycle preStop hook nếu được cấu hình.
- Sau khi preStop hoàn tất, kubelet gửi tín hiệu TERM đến process trong container.
- Ứng dụng cần ngừng nhận công việc mới và drain các hoạt động đang chạy.
- Hết termination grace period, process còn sống có thể bị gửi KILL.

Việc cập nhật endpoint và chạy preStop diễn ra trong quá trình termination; propagation qua các proxy/load balancer không đồng bộ tức thì. Hành vi chi tiết phụ thuộc phiên bản Kubernetes và dataplane. Vì vậy, ứng dụng vẫn cần chịu được một khoảng thời gian ngắn request mới có thể đến backend đang drain.

### 5.2. Ví dụ Deployment có readiness, preStop và grace period

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 6
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "curl --max-time 2 -fsS -X POST http://127.0.0.1:8080/admin/drain || echo drain-endpoint-unavailable; sleep 10"
~~~

Trong ví dụ:

- Endpoint /readyz phải trả trạng thái không sẵn sàng khi ứng dụng đã vào DRAINING.
- Endpoint /admin/drain là API nội bộ của ứng dụng, cần giới hạn quyền truy cập.
- Khoảng sleep 10 giây là buffer minh họa cho propagation; phải đo và hiệu chỉnh theo Gateway/service mesh/LB thực tế.
- preStop nằm trong termination grace period, không được cộng thêm bên ngoài 90 giây.
- Sau preStop, process nhận SIGTERM và phải tiếp tục graceful shutdown.
- maxUnavailable: 0 và maxSurge: 1 giúp duy trì capacity khi Rolling Update, nhưng không tự bảo đảm request đang chạy được hoàn tất.

Nếu ứng dụng không có admin endpoint, có thể dùng một cơ chế tương đương để chuyển trạng thái drain. Không để lệnh preStop gọi endpoint không tồn tại hoặc thất bại âm thầm mà vẫn coi Pod đã drain.

### 5.3. Không lạm dụng sleep trong preStop

Sleep chỉ tạo khoảng đệm cho propagation. Nó không:

- Xác nhận load balancer đã ngừng gửi traffic.
- Chờ database transaction hoàn tất.
- Bảo đảm WebSocket đã reconnect.
- Ngăn worker nhận message mới.
- Thay thế SIGTERM handler.
- Bảo đảm process thoát trước deadline.

Nếu sleep 30 giây nhưng ứng dụng không xử lý SIGTERM đúng cách, Pod vẫn có thể bị KILL khi grace period hết. Cần quan sát drain duration và số request còn hoạt động.

### 5.4. SIGTERM và shutdown handler

Ứng dụng cần bắt SIGTERM để:

1. Chuyển state sang DRAINING.
2. Ngừng accept connection hoặc request mới theo protocol.
3. Chờ active handler hoàn tất.
4. Commit/rollback transaction.
5. Dừng poll queue và hoàn tất/nhả lease.
6. Đóng outbound connection pool.
7. Flush log/telemetry cần thiết.
8. Thoát process trước deadline.

Nếu process không bắt SIGTERM, runtime có thể dừng ngay hoặc kết thúc theo hành vi mặc định, làm request đang chạy bị cắt.

### 5.6. Job và CronJob cũng có thể chạy lại

Kubernetes Job theo dõi số lần hoàn tất và có thể tạo Pod thay thế khi Pod trước thất bại. CronJob còn có thể khởi tạo lần chạy mới theo lịch; concurrencyPolicy chỉ điều khiển quan hệ giữa các lần chạy của cùng CronJob, không thay thế idempotency trong handler. Vì vậy, completions bằng 1 không phải cam kết business operation chỉ thực hiện một lần.

Với job có side effect:

- Tạo operation ID ổn định từ lịch chạy hoặc business key, không sinh key mới mỗi lần Pod start.
- Lưu checkpoint và trạng thái bền vững trước khi đánh dấu hoàn tất.
- Dùng unique constraint/idempotency key để chặn hai Pod cùng thực hiện một logical operation.
- Khi nhận SIGTERM, ngừng claim job mới; job chưa hoàn tất phải được retry/resume an toàn.
- Kiểm tra concurrencyPolicy, startingDeadlineSeconds, activeDeadlineSeconds và backoffLimit theo loại công việc.
- Đối soát side effect nếu Pod bị kill sau khi hệ thống ngoài đã xử lý nhưng trước khi Job ghi nhận kết quả.

Không dựa vào số Pod Job hoặc trạng thái Complete để suy ra một payment, email hay shipment chỉ xảy ra đúng một lần. Điều đó phải được bảo vệ ở business layer.

### 5.5. Kiểm tra trạng thái Pod trong rollout

~~~bash
kubectl -n production get pods -l app=checkout -w
kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout
kubectl -n production describe pod <pod-name>
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Quan sát:

- Pod mới Ready trước khi Pod cũ bị loại.
- EndpointSlice cập nhật điều kiện endpoint khi Pod terminating.
- Log ứng dụng có mốc drain-start, active-request count và shutdown-complete.
- Không có request tăng đột biến vào Pod đang terminating.
- Pod kết thúc trước grace period; không thường xuyên xuất hiện SIGKILL/forced termination.

## 6. HTTP/1.1, HTTP/2 và gRPC

Mỗi protocol có cách báo cho peer rằng server sắp ngừng nhận công việc mới.

### 6.1. HTTP/1.1 keep-alive

Một TCP connection có thể được tái sử dụng cho nhiều HTTP request. Khi drain:

- Không nhận connection mới sau khi route propagation hoàn tất.
- Đóng idle keep-alive connection.
- Cho request đang chạy hoàn tất.
- Có thể gửi Connection: close để báo client không tái sử dụng connection.
- Client cần retry request an toàn nếu connection bị đóng trước response.

Không đóng socket ngay giữa response body. Với streaming response, cần deadline và cơ chế resume hoặc client reconnect.

### 6.2. HTTP/2 GOAWAY

HTTP/2 multiplex nhiều stream trên một connection. Đóng TCP connection ngay có thể làm nhiều request đồng thời bị ảnh hưởng.

GOAWAY cho client biết server không muốn nhận thêm stream mới trên connection. Server có thể:

- Gửi GOAWAY với last-stream-id phù hợp.
- Cho stream đã được chấp nhận hoàn tất.
- Cho client mở connection mới tới instance khác.
- Dùng một khoảng grace để xử lý stream đang chạy.
- Đóng connection khi hết deadline.

Client cần hiểu rằng stream chưa được xử lý có thể retry, còn stream đã xử lý nhưng response bị mất có thể có kết quả không rõ. Với thao tác ghi, dùng idempotency key hoặc operation status API.

### 6.3. gRPC graceful stop

gRPC server cần dừng nhận RPC mới và cho RPC hiện tại hoàn tất trong một khoảng thời gian. Sau deadline, có thể force stop các RPC còn lại. Client cần:

- Retry RPC phù hợp theo retry policy.
- Dùng deadline cho từng RPC.
- Không retry thao tác ghi nếu không có idempotency.
- Dùng request ID để truy vấn kết quả nếu response bị mất.
- Hỗ trợ reconnect đến endpoint mới.

Không phải mọi RPC đều an toàn để retry. Một RPC streaming hoặc mutation cần protocol riêng để resume/đối soát.

## 7. WebSocket, SSE và kết nối dài hạn

Kết nối dài hạn có thể tồn tại lâu hơn termination grace period. Không nên kỳ vọng instance sẽ giữ mọi WebSocket cho đến khi người dùng đóng trình duyệt.

### 7.1. WebSocket drain

Một quy trình phù hợp:

1. Đánh dấu server DRAINING và ngừng upgrade connection mới.
2. Gửi thông báo ứng dụng rằng server sắp restart.
3. Cho client lưu trạng thái cần thiết hoặc sequence cursor.
4. Đóng WebSocket với close code phù hợp, ví dụ 1012 (Service Restart), trước deadline.
5. Client reconnect với backoff và jitter.
6. Client resume từ cursor/last acknowledged sequence.
7. Server mới xác thực session và tiếp tục workflow.

Không chỉ gửi close frame rồi giả định client tự khôi phục. Cần định nghĩa reconnect protocol và cách tránh xử lý trùng message.

### 7.2. Server-Sent Events (SSE)

SSE client có thể reconnect và gửi Last-Event-ID. Server mới cần giữ event history đủ lâu để tiếp tục từ cursor đó. Nếu event đã hết retention, trả trạng thái rõ ràng để client resync snapshot thay vì bỏ qua dữ liệu.

### 7.3. Không dựa vào sticky session để giữ connection sống

Sticky session chỉ giúp router ưu tiên cùng backend khi request mới đến. Khi instance bị thay thế, connection hiện tại vẫn bị đóng. Session affinity không thay thế shared state, reconnect và resume.

## 8. Giữ session khi instance bị thay thế

### 8.1. Session trong memory

Lưu session trong memory của Pod đơn giản nhưng dễ mất khi:

- Rolling Update thay Pod.
- Node bị drain hoặc crash.
- HPA scale down.
- Pod reschedule sang node khác.
- Traffic chuyển region.
- Process restart.

Nếu session chứa giỏ hàng, workflow, trạng thái đăng nhập hoặc tiến độ người dùng, mất session có thể làm người dùng mất công việc hoặc bị đăng xuất.

### 8.2. Shared session store

Có thể lưu session trong Redis, database hoặc distributed cache:

~~~text
Client
  |
  +---- request 1 ----> Instance A
  |                       |
  |                       +---- read/write session ----+
  |                                                    |
  +---- request 2 ----> Instance B                     v
                                                   Shared Session Store
~~~

Cần thiết kế:

- TTL và sliding expiration.
- Atomic update hoặc optimistic locking.
- Session version/schema.
- Encryption và access control.
- HA/replication và backup.
- Giới hạn kích thước session.
- Cleanup session hết hạn.
- Xử lý concurrent requests cùng session.

Shared store giảm phụ thuộc vào vòng đời Pod nhưng trở thành dependency quan trọng. Nếu Redis hoặc session DB gặp sự cố, ứng dụng cần hành vi fallback rõ ràng.

### 8.3. Stateless session và signed token

JWT hoặc token ký có thể chứa claim cần thiết để xác thực mà không cần session server-side cho mỗi request. Tuy nhiên:

- Token đã phát hành vẫn có thời hạn và key rotation.
- Thu hồi token có thể cần denylist hoặc version check.
- Không nên nhét toàn bộ trạng thái nghiệp vụ dài hạn vào token.
- Claim/schema phải tương thích giữa phiên bản cũ và mới.
- Secret/signing key phải được phân phối trước khi issuer dùng key mới.

Stateless authentication không tự bảo vệ giỏ hàng, transaction hay workflow đang chạy. Những state này vẫn cần lưu bền vững.

### 8.4. Sticky session

Sticky routing có thể hữu ích khi ứng dụng còn state cục bộ trong giai đoạn chuyển tiếp, nhưng có giới hạn:

- Không bảo vệ khi Pod/node chết đột ngột.
- Không bảo đảm connection đang mở không bị đóng.
- Có thể gây tải lệch giữa instance.
- Có thể làm failover chậm hoặc phụ thuộc cookie affinity.
- Không giải quyết schema compatibility của session.

Dùng sticky session như một tối ưu routing, không coi đó là chiến lược persistence.

## 9. Bảo vệ database transaction đang chạy

Database transaction cần được xử lý trước khi đóng connection pool.

### 9.1. Không đóng pool trước khi handler hoàn tất

Nếu shutdown handler đóng database pool ngay khi nhận SIGTERM, các request đang chạy có thể gặp lỗi connection giữa transaction. Thứ tự phù hợp:

1. Ngừng nhận request/job mới.
2. Chờ handler đang chạy đạt điểm hoàn tất.
3. Commit hoặc rollback transaction.
4. Đóng connection pool.
5. Flush telemetry và thoát.

Connection pool có thể ngừng cấp connection mới khi drain bắt đầu, nhưng phải cho các transaction hiện tại kết thúc trong giới hạn.

### 9.2. Transaction dài và lock

Transaction dài có thể giữ lock, gây ảnh hưởng đến các instance còn lại. Cần:

- Giới hạn statement_timeout/transaction timeout phù hợp.
- Tránh mở transaction trong khi chờ external API lâu.
- Chia công việc dài thành bước nhỏ.
- Dùng outbox/saga khi cần phối hợp nhiều hệ thống.
- Đo thời gian transaction và số transaction active khi drain.
- Có chính sách cancel/rollback khi hết deadline.

Không cố giữ transaction mở suốt một workflow nhiều phút nếu có thể lưu state machine và thực hiện từng transaction ngắn.

### 9.3. Commit thành công nhưng response bị mất

Tình huống:

1. App gửi COMMIT.
2. Database commit thành công.
3. Network/Pod bị dừng trước khi client nhận response.
4. Client thấy timeout và retry.

Client không thể suy ra transaction thất bại chỉ vì không nhận response. Dùng idempotency key, unique constraint và operation status để truy vấn kết quả trước khi thực hiện lại.

### 9.4. Phân biệt shutdown graceful và crash recovery

Graceful shutdown có thể chờ transaction hoàn tất. Nhưng node crash, OOM kill hoặc mất điện không cho ứng dụng cơ hội chạy handler. Database sẽ rollback transaction chưa commit khi connection mất; transaction đã commit vẫn tồn tại.

Thiết kế phải an toàn trong cả hai trường hợp. Không dựa vào preStop như cơ chế bảo vệ dữ liệu duy nhất.

## 10. Background job và queue consumer

Worker cũng cần drain. Việc dừng nhận message mới phải diễn ra trước khi đóng broker connection.

Một trình tự an toàn:

1. Đánh dấu consumer DRAINING.
2. Ngừng poll hoặc nhận message mới.
3. Cho message đang xử lý hoàn tất trong giới hạn.
4. Commit business state/outbox.
5. ACK sau khi kết quả bền vững.
6. Nếu không hoàn tất, không ACK; để broker redeliver.
7. Đóng channel/connection.
8. Worker mới xử lý lại bằng idempotency key.

### 10.1. Visibility timeout và lease

Nếu job có thể chạy lâu hơn visibility timeout, broker có thể giao lại cho worker khác trong khi worker cũ vẫn chạy. Cần:

- Extend visibility/lease trong lúc xử lý.
- Checkpoint tiến độ.
- Dùng fencing token hoặc conditional state transition.
- Giữ idempotency key ổn định.
- Dừng gia hạn khi worker bắt đầu shutdown nếu không thể hoàn tất an toàn.

### 10.2. Không ACK chỉ để rollout nhanh

ACK sớm làm broker nghĩ job đã hoàn tất. Nếu Pod bị dừng sau ACK nhưng trước khi commit, công việc có thể mất vĩnh viễn. Chấp nhận redelivery có kiểm soát tốt hơn đánh dấu hoàn tất sai.

### 10.3. CronJob và scheduler

Khi thay instance có scheduler chạy trong mỗi Pod, cần tránh nhiều replica cùng chạy một job. Dùng leader election, distributed lock hoặc scheduler trung tâm; job phải có idempotency và lease. Không chỉ dựa vào lifecycle shutdown để ngăn duplicate schedule.

## 11. Load balancer, service mesh và connection pool

### 11.1. Deregistration delay

Một số cloud load balancer hỗ trợ deregistration delay/draining timeout. Khi instance bị deregister, load balancer ngừng gửi connection mới và cho connection hiện tại một khoảng thời gian kết thúc.

Cần cấu hình delay phù hợp với:

- Maximum request duration.
- WebSocket/gRPC stream.
- HTTP keep-alive.
- Health check interval.
- Client retry behavior.
- Instance termination deadline.

Nếu load balancer chờ 5 phút nhưng Kubernetes chỉ cho Pod sống 60 giây, Pod vẫn bị kết thúc trước khi load balancer drain xong. Hai timeout phải được căn chỉnh.

### 11.2. Service mesh

Service mesh có thể quản lý endpoint propagation, connection pool, outlier detection và retry. Tuy nhiên, retry tự động có thể lặp side effect nếu method không idempotent. Cần kiểm tra:

- Retry policy theo method/status.
- Request timeout và per-try timeout.
- Max connection age.
- Drain/termination behavior của sidecar.
- Sidecar shutdown order và grace period.
- mTLS certificate/session compatibility.

Nếu sidecar bị dừng trước application hoặc ngược lại không đúng thứ tự, outbound request đang chạy có thể thất bại. Kiểm tra cơ chế native sidecar/sidecar lifecycle theo phiên bản Kubernetes và mesh đang dùng.

### 11.3. Client connection pool

Các service gọi nhau thường giữ HTTP/gRPC connection lâu dài. Khi backend thay thế, client cần:

- Refresh endpoint/connection pool.
- Tôn trọng GOAWAY hoặc connection close.
- Không tiếp tục gửi request lên endpoint đã drain.
- Retry chỉ với operation an toàn.
- Giới hạn reconnect storm bằng backoff/jitter.

## 12. Phối hợp drain với Rolling Update, Canary, Blue-Green và Recreate

### 12.1. Rolling Update

Nhiều Pod được thay dần. Cần:

- maxSurge/maxUnavailable phù hợp capacity.
- Readiness chỉ báo Ready khi app thực sự nhận request.
- Pod cũ vào drain trước khi process dừng.
- Pod mới Ready và warm-up trước khi nhận traffic.
- Session và transaction không phụ thuộc memory của Pod cũ.
- Quan sát active requests và terminating duration.

maxUnavailable: 0 giúp giữ số Pod available theo chiến lược Deployment, nhưng không bảo vệ từng request khỏi bị cắt nếu shutdown handler sai.

### 12.2. Canary

Canary có thể dùng pool riêng hoặc một phần Pod trong cùng service. Khi giảm tỷ lệ hoặc abort:

- Dừng route request mới đến Canary.
- Drain connection đang mở trên Canary.
- Cho transaction/job hoàn tất hoặc chuyển state.
- Kiểm tra side effect và dữ liệu do Canary ghi.
- Không xóa Canary Pod ngay khi traffic weight về 0 nếu còn connection/stream active.

### 12.3. Blue-Green

Sau khi chuyển route sang Green:

- Xác nhận route propagation.
- Giữ Blue sẵn sàng trong rollback window.
- Drain request/connection còn lại ở Blue.
- Xác minh Blue có thể đọc dữ liệu Green đã ghi nếu cần rollback.
- Chỉ scale down Blue sau khi hết thời hạn giữ và không còn connection/job phụ thuộc.

Không dùng thời gian scale-down delay ngắn làm bằng chứng mọi WebSocket hoặc transaction đã hoàn tất. Cần theo dõi active connection/request count.

### 12.4. Recreate

Recreate dừng toàn bộ Pod cũ trước khi tạo mới, nên có thể có downtime. Cần thông báo maintenance nếu không có backend dự phòng. Vẫn phải drain transaction và connection trước khi stop; Recreate không làm request đang chạy tự hoàn tất.

### 12.5. Node drain và eviction

Khi node bị drain, Pod có thể bị eviction. Cần kiểm tra:

- PodDisruptionBudget có đủ healthy replica.
- Graceful termination của ứng dụng.
- Local storage/session có được di chuyển hoặc lưu bền vững.
- Worker có thể nhả lease.
- Stateful workload có shutdown ordering riêng.

PodDisruptionBudget bảo vệ một số voluntary disruption thông qua eviction API. Nó không thay thế readiness, preStop, termination grace period hoặc chiến lược rolling update của Deployment; workload controller có thể quản lý rollout theo chiến lược riêng.

## 13. Ví dụ triển khai shutdown handler

Pseudocode:

~~~text
on SIGTERM:
    state = DRAINING
    readiness = NOT_READY
    stop_accepting_new_jobs()
    stop_accepting_new_connections()

    wait_until(
        active_http_requests == 0
        and active_transactions == 0
        and active_jobs == 0
        and active_streams == 0
    ) until shutdown_deadline

    if deadline reached:
        cancel_only_operations_with_safe_cancel_policy()
        persist_checkpoints()
        leave_unfinished_messages_unacked()
        mark_unknown_external_operations_for_reconciliation()

    close_http_server()
    close_database_pool()
    close_broker_channels()
    flush_telemetry()
    exit
~~~

Đây là mô tả logic, không phải code có thể chạy trực tiếp. Các counter phải được tăng/giảm an toàn, deadline phải dùng monotonic clock trong process và từng loại công việc cần quy tắc cancel riêng.

### 13.1. Mẫu state machine

| State | Nhận request mới | Request đang chạy | Worker nhận job mới | Readiness |
| --- | --- | --- | --- | --- |
| STARTING | Không | Không | Không | False |
| READY | Có | Có | Có | True |
| DRAINING | Không/giới hạn | Tiếp tục trong deadline | Không | False |
| STOPPING | Không | Chỉ cleanup | Không | False |
| STOPPED | Không | Không | Không | Không có endpoint |

Chuyển state cần đơn điệu: READY → DRAINING → STOPPING → STOPPED. Không tự quay lại READY trong cùng một termination cycle.

### 13.2. Đếm active work đúng cách

- Mỗi request tăng counter khi bắt đầu và giảm trong finally/defer.
- Mỗi stream có registration và deregistration.
- Mỗi job có lease/operation state bền vững.
- Không chỉ đếm connection; một HTTP/2 connection có thể chứa nhiều stream.
- Không đếm request đã trả response nhưng background side effect vẫn đang chạy như đã hoàn tất.
- Tách active request, active transaction, active job và active stream để thấy đúng điểm nghẽn.

## 14. Quan sát và tiêu chí hoàn tất drain

Cần metric để biết instance đã thực sự ngừng nhận việc và có thể terminate an toàn.

| Tín hiệu | Mục đích | Cảnh báo khi |
| --- | --- | --- |
| readiness state | Xác nhận instance đã bị loại khỏi endpoint | Vẫn Ready sau drain-start |
| active_http_requests | Số request đang chạy | Không giảm hoặc vượt deadline |
| active_db_transactions | Transaction chưa kết thúc | Transaction kéo dài bất thường |
| active_streams | WebSocket/gRPC/SSE còn mở | Không drain theo kế hoạch |
| new_requests_on_draining_instance | Request mới còn đến sau khi drain | Propagation hoặc router có vấn đề |
| connection_pool_in_use | Connection DB đang dùng | Không về ngưỡng đóng pool |
| worker_inflight_jobs | Job đang xử lý | Không hoàn tất hoặc không checkpoint |
| termination_duration | Thời gian từ drain-start đến exit | Gần/chạm grace period |
| forced_kill_total | Process bị KILL sau grace period | Tăng bất thường |
| retry_after_shutdown | Retry do connection đóng | Tăng hoặc gây duplicate |
| session_reconnect_success | Client khôi phục session | Tỷ lệ reconnect giảm |
| transaction_unknown_total | Commit/side effect chưa rõ kết quả | Cần reconciliation |

Log nên có instance ID, Pod UID, version, region, drain reason, drain start/end, active counts, termination deadline và operation reference. Không ghi session token hoặc dữ liệu nhạy cảm.

### 14.1. Điều kiện drain hoàn tất

Có thể xem instance sẵn sàng terminate khi:

- Readiness đã false.
- Endpoint/router đã ngừng chọn instance cho traffic mới hoặc đã qua propagation budget đã đo.
- Không còn request/transaction/job cần hoàn tất.
- Stream đã đóng hoặc được chuyển sang reconnect/resume.
- Worker đã ngừng poll và xử lý ACK đúng thứ tự.
- Database pool không còn transaction active.
- Các operation UNKNOWN đã được lưu để reconciliation.
- Log/telemetry quan trọng đã flush.

Nếu một điều kiện không đạt trước deadline, cần thực hiện chính sách timeout đã định; không giả định tất cả công việc đã thành công.

## 15. Runbook xử lý khi instance phải thay thế

### Trước rollout hoặc node drain

- Xác định maximum request duration và transaction timeout.
- Đo p95/p99 drain time và propagation delay.
- Cấu hình readiness, preStop, SIGTERM handler và termination grace period.
- Xác nhận session không phụ thuộc memory của Pod.
- Kiểm tra WebSocket/gRPC reconnect/resume.
- Xác nhận queue ACK sau commit và idempotency.
- Kiểm tra database pool shutdown ordering.
- Xác minh PDB, maxSurge/maxUnavailable và capacity.
- Thử nghiệm với request dài, stream và transaction trong staging.

### Khi bắt đầu drain

1. Ghi drain-start và lý do thay thế.
2. Chuyển readiness sang false.
3. Ngừng nhận công việc mới.
4. Chờ endpoint/LB/service mesh propagation.
5. Đóng idle connection và thông báo client reconnect.
6. Cho request, transaction và job đang chạy hoàn tất.
7. Theo dõi active counts và deadline.

### Khi sắp hết grace period

- Không ACK job chưa commit.
- Lưu checkpoint của công việc có thể resume.
- Ghi operation UNKNOWN nếu side effect ngoài chưa xác định.
- Hủy công việc chỉ khi có cancel policy an toàn.
- Không đóng DB pool khi transaction còn active nếu vẫn còn thời gian hoàn tất.
- Gửi cảnh báo nếu forced termination có nguy cơ.

### Sau khi instance dừng

- Xác nhận Pod/process đã kết thúc.
- Kiểm tra không còn endpoint trỏ đến instance cũ.
- Theo dõi request retry và duplicate suppression.
- Đối soát transaction/job có trạng thái UNKNOWN.
- Xác nhận client reconnect và session restore.
- Kiểm tra error rate, latency và queue lag sau rollout.
- Lưu drain duration và cập nhật ngân sách nếu cần.

## 16. Bài thực hành: thay Pod khi checkout đang có giao dịch

### Mục tiêu

- Quan sát request đang chạy khi Pod bị thay thế.
- Xác minh readiness và EndpointSlice loại Pod khỏi traffic mới.
- Kiểm tra preStop/SIGTERM và termination grace period.
- Bảo vệ database transaction và worker message.
- Thử reconnect WebSocket/gRPC.
- Đo thời gian drain và phát hiện forced kill.

### Điều kiện lab

- Kubernetes cluster thử nghiệm và kubectl.
- Deployment checkout có ít nhất 3 replica.
- Endpoint readiness và admin drain.
- PostgreSQL sandbox.
- Một endpoint giả lập request kéo dài 20–30 giây.
- WebSocket hoặc gRPC demo nếu có.
- Queue/worker demo có message đang xử lý.
- Dashboard/log theo Pod UID và active work.
- Không thực hiện thử nghiệm kill hoặc transaction lỗi trên production.

### Thực hành A — HTTP request đang chạy

1. Deploy checkout với readiness và graceful shutdown handler.
2. Gửi request kéo dài 20 giây đến một Pod.
3. Xác nhận active_http_requests tăng.
4. Xóa Pod hoặc bắt đầu Rolling Update.
5. Quan sát readiness chuyển false và EndpointSlice cập nhật.
6. Xác nhận request đã bắt đầu được hoàn tất.
7. Kiểm tra client nhận response thành công hoặc lỗi retry có kiểm soát.
8. Lặp lại với preStop propagation buffer bằng 0 và 10 giây để so sánh.

### Thực hành B — Database transaction

1. Bắt đầu transaction cập nhật order trong sandbox.
2. Giữ transaction mở có kiểm soát trong vài giây.
3. Bắt đầu drain Pod.
4. Xác nhận handler hoàn tất COMMIT hoặc ROLLBACK trước khi pool đóng.
5. Mô phỏng mất response sau commit và retry cùng idempotency key.
6. Xác minh order chỉ có một logical operation thành công.

### Thực hành C — WebSocket reconnect

1. Mở WebSocket và trao đổi message có sequence number.
2. Bắt đầu drain Pod.
3. Server gửi thông báo restart và close frame.
4. Client reconnect đến Pod khác.
5. Client gửi last acknowledged sequence.
6. Server resume hoặc resync snapshot.
7. Xác nhận không mất hoặc xử lý trùng message.

### Thực hành D — Worker đang xử lý

1. Publish một job có operation key.
2. Worker nhận và bắt đầu xử lý.
3. Bắt đầu rollout trong lúc job đang chạy.
4. Xác nhận worker ngừng poll job mới.
5. Cho job hoàn tất, commit rồi ACK; hoặc để job chưa xong được redeliver.
6. Xác nhận worker mới không tạo side effect trùng.

### Thực hành E — Hết grace period

1. Tạo request dài hơn termination grace period trong lab.
2. Bắt đầu drain và quan sát deadline.
3. Xác nhận ứng dụng ghi trạng thái/checkpoint hoặc hủy theo policy.
4. Kiểm tra Pod có bị forced kill không.
5. Đối soát transaction/job và retry sau khi Pod mới phục vụ.
6. Điều chỉnh request/job timeout hoặc grace period theo số liệu.

### Nhật ký lab

| Tình huống | Active work khi drain | Grace period | Kết quả | Forced kill | Bằng chứng |
| --- | ---: | ---: | --- | --- | --- |
| Request 20s | 1 request | 90s | Hoàn tất | Không | HTTP response/log |
| DB transaction | 1 transaction | 90s | Commit/rollback | Không | DB state |
| WebSocket | 1 stream | 90s | Reconnect/resume | Không | Sequence cursor |
| Queue job | 1 job | 90s | Commit rồi ACK | Không | Operation ledger |
| Request quá dài | 1 request | 30s | Cancel/checkpoint theo policy | Theo kết quả lab | Drain log |

Các con số là ví dụ. Ghi Pod UID, version, request/operation ID, timestamp và trạng thái trước/sau để có thể tái lập.

## 17. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Xóa Pod ngay khi bắt đầu rollout | Request/transaction đang chạy bị cắt | Drain, readiness false và graceful shutdown |
| Chỉ thêm sleep trong preStop | Không bảo đảm request hoặc transaction hoàn tất | Có drain state và SIGTERM handler thực sự |
| Đóng DB pool ngay khi nhận SIGTERM | Transaction lỗi giữa chừng | Chờ handler và transaction kết thúc trước khi đóng pool |
| Coi readiness false là mọi LB đã cập nhật | Request vẫn có thể đến trong propagation window | Đo delay, dùng buffer và chịu được request đến muộn |
| Dùng liveness để drain | Kubelet có thể restart container thay vì để shutdown | Dùng readiness và shutdown state riêng |
| Cho request chạy vô hạn | Pod giữ lâu hoặc bị KILL khi grace hết | Maximum duration, checkpoint và resume |
| Dựa vào sticky session | Session/connection vẫn mất khi Pod chết | Shared session store và reconnect protocol |
| Coi WebSocket tự reconnect là đủ | Có thể mất message hoặc xử lý trùng | Sequence, cursor, ACK và idempotency |
| ACK job trước commit | Công việc có thể mất khi Pod dừng | Commit bền vững rồi mới ACK |
| Retry mọi request sau connection reset | Side effect có thể lặp | Chỉ retry an toàn, dùng idempotency key |
| PDB được coi là cơ chế graceful shutdown | Pod vẫn có thể bị dừng mà app không drain đúng | PDB kết hợp lifecycle và rollout strategy |
| Chỉ test request ngắn | Bỏ sót stream, transaction và job dài | Test nhiều loại active work |
| Không đo forced termination | Không biết drain budget có đủ không | Metric termination duration và SIGKILL |

## 18. Tự kiểm tra kiến thức

1. Phân biệt session, connection, request và transaction khi thay instance.
2. Vì sao readiness false không bảo đảm load balancer ngừng gửi request ngay lập tức?
3. preStop hook được tính vào hay cộng thêm termination grace period?
4. Vì sao sleep trong preStop không thay thế SIGTERM handler?
5. Khi nào nên gửi GOAWAY trong HTTP/2 và vì sao không đóng socket ngay?
6. WebSocket cần thông tin nào để reconnect và resume an toàn?
7. Vì sao sticky session không bảo vệ được connection đang mở khi Pod bị thay?
8. Thứ tự đúng khi shutdown database pool và handler đang chạy là gì?
9. Nếu COMMIT thành công nhưng response bị mất, client cần làm gì trước khi retry?
10. Vì sao worker phải ACK sau khi kết quả đã được lưu bền vững?
11. PDB có thay thế readiness, preStop và graceful shutdown không?
12. Cần những metric nào để xác nhận drain đã hoàn tất?

**Gợi ý đối chiếu:** (1) session là trạng thái qua nhiều request; connection là kênh mở; request là một lần gọi; transaction là đơn vị commit/rollback; (2) EndpointSlice, proxy, health check và connection pool cần thời gian propagation; (3) preStop nằm bên trong grace period; (4) sleep chỉ tạo buffer, không dừng nhận việc, hoàn tất request hay đóng dependency đúng thứ tự; (5) khi bắt đầu drain để client không mở stream mới và hoàn tất stream đã nhận; (6) session/auth, last acknowledged sequence hoặc cursor và quy tắc dedup; (7) Pod bị thay thế vẫn đóng TCP connection và state local; (8) ngừng nhận việc mới, chờ handler/transaction hoàn tất rồi mới đóng pool; (9) tra operation status bằng idempotency key trước khi thực hiện lại; (10) để broker redeliver nếu process chết trước commit, tránh mất job; (11) không, PDB chỉ giới hạn một số voluntary disruption qua eviction API; (12) readiness, active request/transaction/stream/job, endpoint propagation, connection pool, termination duration và forced kill.

---

**Nguyên tắc vận hành:** trước khi thay instance, đưa nó ra khỏi traffic mới, chờ route propagation, hoàn tất hoặc checkpoint công việc đang chạy, rồi mới đóng connection và process. Session phải sống độc lập với Pod; transaction phải có ranh giới commit rõ; stream cần reconnect/resume; worker cần ACK sau commit và idempotency cho redelivery. Grace period phải dựa trên số liệu thực tế và có chính sách rõ cho công việc chưa hoàn tất khi hết hạn.
