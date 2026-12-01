# Kiểm tra yêu cầu đang chạy, phiên người dùng và kết nối dài khi thay phiên bản

Khi thay phiên bản ứng dụng, traffic router có thể đã chuyển request mới sang bản phát hành mới trong khi request cũ vẫn đang xử lý trên instance phiên bản trước. Một số request kéo dài nhiều phút, upload/download chưa hoàn tất, giao dịch đang chờ commit, WebSocket hoặc gRPC stream có thể duy trì kết nối lâu sau khi cutover. Nếu terminate instance quá sớm, người dùng có thể mất phiên, request bị ngắt giữa chừng, message bị xử lý lại hoặc side effect đã thực hiện nhưng client không nhận được kết quả.

Bài học này thuộc chương **Kiểm thử chiến lược** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ kiểm tra in-flight request, session continuity và long-lived connection khi thay phiên bản; thiết kế readiness/drain/graceful shutdown; phối hợp load balancer, proxy và application; xác minh retry/idempotency; và thực hiện cutover/rollback mà không làm mất trạng thái nghiệp vụ.

## 1. Vì sao request đang chạy cần được kiểm tra khi deploy?

Một lần deploy không chỉ thay đổi nơi request mới được gửi tới. Nó còn tác động tới các request và connection đã được thiết lập trước đó:

- Request HTTP đang chờ database hoặc downstream API.
- Upload/download lớn đang truyền dữ liệu.
- Request tạo đơn, thanh toán hoặc cập nhật trạng thái đang ở giữa transaction.
- Long polling đang chờ event.
- HTTP/2 hoặc gRPC connection đang mang nhiều stream.
- WebSocket đang giữ phiên tương tác hai chiều.
- TCP connection của client hoặc service-to-service tồn tại lâu.
- Session được lưu trong memory của instance cũ.
- Worker đang xử lý một job nhưng chưa ghi checkpoint/acknowledgement.

Nếu instance bị dừng ngay khi traffic router đổi backend, request đang chạy có thể nhận connection reset, timeout hoặc response không đầy đủ. Client có thể retry; nếu server đã thực hiện side effect nhưng response chưa tới client, retry có thể tạo giao dịch trùng.

Một chiến lược triển khai an toàn phải phân biệt **ngừng nhận request mới** với **hoàn tất request đã nhận**. Hai việc này có thời điểm khác nhau và cần được kiểm thử riêng.

## 2. Phân biệt request, session và connection

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Request | Một thao tác hoặc đơn vị công việc được gửi tới service | POST /orders |
| Session | Trạng thái tương tác của người dùng qua nhiều request | Giỏ hàng, đăng nhập, workflow đang mở |
| Connection | Kênh truyền thông giữa client và server | TCP, TLS, HTTP keep-alive, WebSocket |

Một session có thể tồn tại qua nhiều connection. Một HTTP/2 connection có thể mang nhiều request/stream đồng thời. Một request có thể tồn tại lâu hơn thời gian cutover. Vì vậy, chỉ chuyển traffic của connection mới chưa đủ để bảo đảm session và request cũ được xử lý an toàn.

### Trạng thái cần quan sát

- **New:** request/connection mới được chấp nhận.
- **Active:** request đang xử lý hoặc connection đang có hoạt động.
- **Draining:** instance không nhận thêm công việc mới nhưng đang hoàn tất công việc hiện tại.
- **Idle:** connection còn mở nhưng không có request đang chạy.
- **Completed:** request đã hoàn tất và kết quả được ghi nhận.
- **Cancelled/Timed out:** request bị hủy hoặc vượt deadline.
- **Terminated:** process/connection đã kết thúc.

Một server có thể có rất nhiều connection Idle nhưng ít request Active; hoặc có ít connection nhưng mỗi connection mang nhiều stream. Đo cả số connection lẫn số request/stream đang chạy.

## 3. Vòng đời cutover và in-flight request

Một trình tự chuyển phiên bản có kiểm soát:

~~~text
                 Production traffic
                        |
                        v
                 Traffic router
                        |
                        v
                 Instance version A
                        |
                  Active requests
                        |
             Begin deployment/cutover
                        |
                        v
                Mark A as Draining
                        |
            +-----------+-----------+
            |                       |
            v                       v
      Stop new requests       Finish in-flight
            |                       |
            |                 +-----+-----+
            |                 |           |
            |                 v           v
            |              Complete   Deadline reached
            |                 |           |
            +-----------------+-----------+
                              |
                              v
                     Terminate version A
                              |
                              v
                     Version B serves traffic
~~~

Trong thực tế, một số bước có thể diễn ra song song. Ví dụ, version B có thể đã Ready và nhận request mới trong khi version A drain request cũ. Điều quan trọng là version A không bị terminate trước khi đạt drain condition hoặc hết deadline đã định nghĩa.

### Những câu hỏi cần trả lời

1. Router ngừng gửi request mới tới instance cũ ở thời điểm nào?
2. Instance cũ nhận tín hiệu drain bằng cách nào?
3. Readiness/health check thay đổi khi nào?
4. Connection hiện tại được giữ, đóng mềm hay reset?
5. Request đang chạy có deadline tối đa bao lâu?
6. Khi hết grace period, request chưa xong được xử lý thế nào?
7. Client có retry không và retry có idempotent không?
8. Session có thể được instance mới tiếp tục không?
9. Có side effect nào đã commit nhưng response chưa trả về không?

## 4. Graceful shutdown: dừng nhận việc mới và hoàn tất việc đang làm

Graceful shutdown là quy trình ứng dụng chủ động rời khỏi traffic, cho phép request/job đang chạy hoàn tất trong một khoảng thời gian giới hạn, sau đó đóng tài nguyên.

Một quy trình thường gồm:

1. Chuyển trạng thái nội bộ từ Serving sang Draining.
2. Đánh dấu readiness không đạt để router ngừng chọn instance.
3. Chờ thay đổi endpoint/backend health lan tới router.
4. Ngừng accept connection mới hoặc từ chối request mới theo contract.
5. Gửi tín hiệu graceful close cho protocol hỗ trợ.
6. Chờ request/stream/job đang chạy hoàn tất.
7. Commit/rollback transaction và ghi trạng thái nghiệp vụ.
8. Đóng connection pool, listener, client và background worker.
9. Thoát process trước deadline termination.

Không phải mọi ứng dụng đều có cùng hook. Server cần triển khai drain state và shutdown handler theo runtime/ngôn ngữ đang dùng.

### Readiness phải phản ánh khả năng nhận request mới

Khi bắt đầu drain, readiness nên chuyển sang NotReady để Pod/instance không được chọn cho request mới theo cơ chế routing. Readiness không nên tiếp tục trả thành công chỉ vì process vẫn sống.

Tuy nhiên, việc cập nhật EndpointSlice hoặc health state của load balancer có độ trễ. Ứng dụng nên có thêm cơ chế từ chối accept công việc mới khi đã ở trạng thái Draining, và router phải có connection draining phù hợp.

### Không dùng liveness để drain

Liveness dùng để phát hiện process bị lỗi và cần restart. Đổi liveness thành fail trong lúc drain có thể khiến kubelet restart process trước khi request cũ hoàn tất. Dùng readiness/serving state cho drain; liveness tiếp tục kiểm tra process có tự phục hồi được hay không.

## 5. Kubernetes: preStop, SIGTERM và terminationGracePeriodSeconds

Khi Kubernetes terminate Pod, container runtime gửi tín hiệu dừng process, thường là SIGTERM trên Linux, rồi gửi SIGKILL nếu process chưa thoát khi hết thời gian grace. terminationGracePeriodSeconds xác định thời gian grace cho quá trình kết thúc Pod.

Lifecycle hook preStop được thực thi trong quá trình termination và thời gian chạy hook được tính trong termination grace period. Vì vậy, không cộng thời gian preStop ngoài grace period khi lập kế hoạch.

### Ví dụ cấu hình

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/checkout-api:v5
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: 8080
~~~

Ví dụ giả định ứng dụng cung cấp /drain để chuyển trạng thái sang Draining. Cần xác minh hook này không chỉ trả HTTP 200 rồi thoát ngay; nó phải kích hoạt logic drain đúng cách. Ứng dụng cũng phải xử lý SIGTERM vì không phải mọi tình huống kết thúc đều đi qua cùng một đường gọi hook.

### Tính ngân sách shutdown

Giả sử:

- PreStop/trigger drain cần tối đa 5 giây.
- Router cần khoảng 10 giây để ngừng gửi request mới.
- Request dài nhất được phép hoàn tất trong 60 giây.
- Cleanup connection/resource cần 5 giây.

Ngân sách tham khảo:

\[
T_{grace} \geq 5 + 10 + 60 + 5 = 80 \text{ giây}
\]

Có thể đặt 90 giây để có margin. Các thời gian phải đo trong môi trường thật. Nếu request không có deadline tối đa, không thể chọn grace period hữu hạn để bảo đảm tất cả request luôn hoàn tất.

### Lưu ý với Pod termination

- Pod bị đánh dấu terminating; endpoint/routing cập nhật theo cơ chế Kubernetes và controller liên quan.
- EndpointSlice có condition thể hiện endpoint terminating và readiness; hệ thống routing cần xử lý đúng.
- Kubelet thực thi lifecycle hook và gửi signal theo vòng đời container.
- Hết grace period, process có thể bị SIGKILL và không có cơ hội cleanup.
- Nếu node mất đột ngột hoặc bị force delete, graceful shutdown có thể không chạy như dự kiến.

Vì vậy, graceful shutdown cần kết hợp với request timeout, idempotency, durable state và retry an toàn.

## 6. Load balancer và connection draining

Khi deregister một VM/target hoặc chuyển backend pool, load balancer có thể ngừng gửi connection mới tới instance cũ nhưng giữ connection hiện có trong một khoảng drain delay.

Các cơ chế thường gặp:

- Deregistration delay hoặc connection draining timeout.
- Health check chuyển target sang draining/unhealthy.
- Proxy ngừng chọn backend cho request mới.
- HTTP keep-alive timeout.
- Graceful reload của reverse proxy.
- Target group/backend pool thay đổi.

Thời gian draining phải tương thích với request timeout và protocol. Nếu load balancer đóng connection sau 30 giây nhưng upload có thể mất 2 phút, upload có nguy cơ bị ngắt.

### Một ngân sách timeout tổng thể

Xác định các timeout liên quan:

| Timeout | Mục đích |
| --- | --- |
| Client timeout | Thời gian client chờ response |
| Edge/LB idle timeout | Thời gian load balancer chờ hoạt động trên connection |
| Proxy upstream timeout | Thời gian proxy chờ backend |
| Application request deadline | Thời gian app cho phép xử lý request |
| Dependency timeout | Thời gian gọi DB/API downstream |
| Drain timeout | Thời gian giữ connection/request hiện tại |
| Process shutdown grace | Thời gian process có để kết thúc |

Các timeout cần được thiết kế nhất quán. Thông thường, deadline xử lý nội bộ phải ngắn hơn deadline của caller để app có thời gian trả lỗi có kiểm soát. Drain deadline phải phù hợp với loại request dài nhất được hỗ trợ và grace period của runtime.

Không đặt mọi timeout bằng nhau. Nếu downstream timeout bằng client timeout, app có thể không còn thời gian trả response hoặc ghi trạng thái sau khi dependency lỗi.

## 7. HTTP keep-alive và HTTP/1.1

HTTP keep-alive cho phép nhiều request tuần tự dùng lại một TCP connection. Khi deploy, connection đã mở tới instance cũ có thể vẫn được tái sử dụng ngay cả khi router không gửi connection mới tới instance đó.

Các điểm cần kiểm tra:

- Server có ngừng nhận request mới trên connection đang drain không?
- Keep-alive timeout có giới hạn thời gian giữ connection không?
- Client có retry request khi connection đóng không?
- Proxy có đóng idle connection khi deregister backend không?
- Request đang chạy có được hoàn tất trước khi close không?

Một server có thể gửi Connection: close cho response cuối cùng để báo client không tiếp tục dùng connection đó. Tuy nhiên, không được cắt connection trước khi response hiện tại hoàn tất.

### Kiểm thử keep-alive

1. Mở một client giữ connection và gửi request định kỳ.
2. Bắt đầu drain instance cũ.
3. Xác minh request mới được route sang version mới.
4. Xác minh request đang chạy trên version cũ hoàn tất.
5. Xác minh connection cũ được đóng theo policy.
6. Kiểm tra client reconnect và không lặp side effect.

## 8. HTTP/2 và gRPC: connection có nhiều stream

HTTP/2 dùng một connection TCP để multiplex nhiều stream. Đếm connection không đủ để biết còn bao nhiêu request đang chạy. gRPC thường sử dụng HTTP/2 và có thể giữ channel lâu dài.

Khi drain:

- Không nhận stream mới trên connection cũ.
- Cho stream đang chạy hoàn tất trong grace window.
- Gửi tín hiệu protocol phù hợp để client tạo connection mới.
- Không làm mất metadata/trailer/status của RPC đang xử lý.
- Xử lý deadline và cancellation propagation.

### GOAWAY trong HTTP/2

Server có thể gửi frame GOAWAY để thông báo sẽ không nhận thêm stream mới trên connection. Client có thể thiết lập connection mới tới backend hiện hành. Stream đã được chấp nhận cần được xử lý theo semantics của protocol và trạng thái xử lý.

GOAWAY không tự bảo đảm request có side effect sẽ không được gửi lại. Nếu client không biết server đã xử lý tới đâu, retry vẫn cần idempotency.

### gRPC graceful shutdown

Server gRPC thường có API graceful stop/shutdown theo runtime. Mục tiêu là ngừng nhận RPC mới và cho RPC đang chạy kết thúc trong giới hạn. Khi hết grace deadline, server có thể force stop và các RPC còn lại bị hủy.

Kiểm thử cả:

- Unary RPC ngắn.
- Unary RPC kéo dài.
- Client-streaming.
- Server-streaming.
- Bidirectional streaming.
- Deadline/cancellation.
- Reconnect và name resolution sau cutover.

Không giả định mọi gRPC client tự reconnect theo cách phù hợp với nghiệp vụ. Kiểm tra retry policy, wait-for-ready, backoff và idempotency của từng RPC.

## 9. WebSocket và kết nối hai chiều lâu dài

WebSocket duy trì kết nối hai chiều sau handshake HTTP. Khi chuyển phiên bản, một WebSocket có thể tồn tại hàng giờ và không tự chuyển backend chỉ vì load balancer đổi target.

Các lựa chọn:

- Cho kết nối hiện tại tiếp tục tới khi người dùng đóng, trong rollback/drain window.
- Chủ động gửi thông báo server đang bảo trì và yêu cầu reconnect.
- Đóng kết nối bằng close frame với mã/lý do phù hợp.
- Dùng reconnect token/cursor để client tiếp tục từ vị trí đã nhận.
- Lưu session/subscription state bên ngoài process.

### Reconnect không được làm mất event

Nếu server gửi event nhưng client mất kết nối trước khi xác nhận nhận, client có thể không biết event đã được xử lý hay chưa. Dùng sequence number, cursor hoặc acknowledgement để client tiếp tục từ vị trí xác định.

Ví dụ:

~~~json
{
  "type": "notification",
  "event_id": "evt-1008",
  "sequence": 8042,
  "payload": {
    "message": "Order status changed"
  }
}
~~~

Client lưu cursor đã xử lý và deduplicate theo event_id/sequence. Khi reconnect sang version mới, server có thể replay event sau cursor theo retention policy.

### Kiểm tra phiên WebSocket

- Handshake mới đi tới backend mới sau cutover.
- Connection cũ nhận tín hiệu drain theo thời hạn.
- Close frame được gửi và client xử lý đúng.
- Client reconnect với token/cursor hợp lệ.
- Không gửi duplicate notification hoặc bỏ sót sequence.
- Authentication/session key vẫn tương thích giữa hai phiên bản.

## 10. TCP, SSH tunnel và protocol tùy chỉnh

Một số hệ thống dùng TCP connection dài cho database proxy, game server, message gateway, file transfer hoặc giao thức riêng. Load balancer có thể không hiểu request-level semantics, chỉ biết connection.

Khi drain TCP:

- Ngừng nhận connection mới tới backend cũ.
- Cho connection hiện tại hoàn tất nếu protocol hỗ trợ.
- Có cơ chế heartbeat và timeout cho client.
- Có tín hiệu reconnect/redirect hoặc retry endpoint.
- Dùng sequence/ack để xác định dữ liệu đã được nhận.
- Có resume offset cho file transfer hoặc stream nếu cần.

Với protocol không hỗ trợ graceful close hoặc resume, việc terminate có thể làm mất phiên. Cần thiết kế client reconnect và application-level recovery trước khi chọn cutover nhanh.

## 11. Session continuity giữa các phiên bản

Session continuity là khả năng người dùng tiếp tục workflow sau khi request được chuyển sang phiên bản mới hoặc backend khác.

Rủi ro thường gặp:

- Session lưu trong memory của instance cũ.
- Cookie chứa format mà version mới không đọc được.
- Token ký bằng key đã bị thay hoặc thu hồi.
- Session serialization thay đổi giữa v1/v2.
- Sticky session giữ người dùng ở backend cũ đã drain.
- Cache local chưa được warm trên version mới.
- User đang có workflow nhiều bước nhưng state chỉ nằm trong process.

### Externalize session state

Với service cần khả năng chuyển backend, lưu session ở nơi dùng chung như Redis/database hoặc dùng token stateless có chữ ký. Cần cân nhắc latency, availability, consistency, encryption và TTL.

Không đưa dữ liệu nhạy cảm trực tiếp vào token nếu không có mã hóa phù hợp. Signed token chỉ bảo vệ tính toàn vẹn, không che giấu nội dung.

### Session schema compatibility

Nếu session object thay đổi:

1. Định nghĩa schema version.
2. Phiên bản mới đọc được format cũ trong rollback window.
3. Ghi format mới theo chiến lược tương thích hoặc migration có kiểm soát.
4. Tránh xóa field cũ trước khi không còn session cần đọc.
5. Có fallback/expiry cho session không thể migrate.

Ví dụ:

~~~json
{
  "session_id": "sess-42",
  "schema_version": 2,
  "user_ref": "user-123",
  "cart": {
    "items": []
  },
  "updated_at": "2026-11-30T15:00:00Z"
}
~~~

Phiên bản ứng dụng cần parse schema_version và quyết định cách đọc. Không dựa vào thứ tự field hoặc giả định session luôn được tạo bởi code mới.

## 12. Sticky session: khi nào hữu ích và khi nào gây cản trở?

Sticky session/affinity cố gắng gửi request tiếp theo của cùng client tới cùng backend, thường dựa vào cookie hoặc source IP.

Có thể hữu ích khi:

- Ứng dụng cũ lưu state local và chưa thể externalize ngay.
- Cần duy trì một kết nối hoặc workflow trong thời gian ngắn.
- Hệ thống có session affinity được thiết kế và kiểm thử.

Có thể gây vấn đề khi:

- Backend cũ đã bắt đầu drain nhưng client vẫn bị sticky route về đó.
- Cookie affinity không được cập nhật sau cutover.
- Một backend lỗi nhưng sticky session giữ traffic ở backend đó.
- Blue và Green dùng session format khác nhau.
- Traffic phân bố lệch, làm một số instance quá tải.

Sticky session không thay thế shared session state. Nếu cần giữ affinity trong drain window, phải có giới hạn thời gian, cơ chế hết hạn và fallback khi backend cũ không còn healthy.

## 13. Upload, download và request dài

Request dài có thể gồm upload file lớn, export report, video streaming, bulk import hoặc truy vấn phức tạp.

### Upload

Rủi ro:

- Client đã gửi một phần body khi backend bị terminate.
- Proxy buffering có thể giữ body ở proxy nhưng backend đổi giữa chừng.
- Retry toàn bộ upload có thể tạo object trùng hoặc tốn băng thông.
- Upload đã ghi file tạm nhưng chưa finalize.

Kiểm soát:

- Đặt upload deadline và giới hạn kích thước.
- Dùng resumable upload với offset/chunk ID.
- Ghi file vào object storage với key ổn định và trạng thái finalize.
- Dùng idempotency key cho thao tác tạo tài nguyên.
- Chỉ công bố object khi upload hoàn tất và checksum hợp lệ.

### Download/export

Rủi ro:

- Stream response bị ngắt.
- Export job đang tạo file dở.
- Client tải lại tạo thêm job hoặc snapshot.

Kiểm soát:

- Tách tạo export job khỏi tải file.
- Lưu artifact hoàn chỉnh ở object storage.
- Dùng URL có thời hạn hoặc download token tương thích.
- Hỗ trợ Range request/resume nếu phù hợp.
- Không để một connection HTTP giữ process trong thời gian quá dài khi có mô hình job async tốt hơn.

### Long-running request

Với request có thể kéo dài nhiều phút, cân nhắc chuyển thành asynchronous job:

1. Client gửi yêu cầu tạo job.
2. API lưu job ID và trả trạng thái accepted.
3. Worker xử lý độc lập với vòng đời request HTTP.
4. Client poll hoặc nhận notification khi hoàn tất.
5. Deploy API không làm mất job đã lưu bền vững.

Đây thường là thiết kế bền vững hơn việc kéo dài connection không giới hạn.

## 14. Retry, timeout và idempotency khi connection bị ngắt

Connection reset không cho client biết chắc server đã xử lý tới đâu. Ví dụ server commit đơn hàng rồi connection đứt trước response; client retry có thể tạo đơn thứ hai.

Các nguyên tắc:

- Dùng idempotency key ổn định cho operation có side effect.
- Lưu operation state bền vững.
- Đặt deadline xuyên suốt client → gateway → service → dependency.
- Retry chỉ khi có policy an toàn và có backoff/jitter.
- Không retry POST/operation không idempotent một cách mù quáng.
- Phân biệt timeout trước khi server nhận request và timeout sau khi server đã xử lý.
- Trả operation ID để client có thể query trạng thái.

### Ví dụ idempotency header

~~~http
POST /v1/orders HTTP/1.1
Host: checkout.example.com
Idempotency-Key: order-create-tenant7-req902
Content-Type: application/json
~~~

Server cần lưu key cùng kết quả hoặc trạng thái operation. Khi client retry cùng key, server trả lại kết quả đã biết hoặc trạng thái đang xử lý, không tạo operation mới.

### Timeout budget

Một deadline tổng thể nên được truyền xuống các dependency. Ví dụ:

| Lớp | Timeout ví dụ |
| --- | ---: |
| Client | 15 giây |
| Gateway | 13 giây |
| Application deadline | 11 giây |
| Pricing dependency | 3 giây |
| Database query | 2 giây |

Đây chỉ là ví dụ minh họa. Thời gian thực tế phụ thuộc SLO và route. Tổng thời gian các bước phải nằm trong deadline của caller, đồng thời để lại thời gian trả response và cleanup. Request dài cần policy riêng thay vì kéo mọi timeout của API lên rất lớn.

## 15. Kiểm tra request và connection theo từng deployment strategy

| Strategy | Request/connection cũ | Session | Rủi ro nổi bật |
| --- | --- | --- | --- |
| Recreate | Các instance cũ bị dừng; phải drain trong grace window hoặc request bị ngắt | Cần session store dùng chung hoặc chấp nhận mất phiên | Khoảng không có backend và interruption đồng loạt |
| Rolling Update | Pod/instance cũ được thay từng batch; request cũ cần drain trước terminate | Session phải đọc được bởi cả version cũ/mới trong overlap | Một phần request tới version cũ, phần mới tới version mới |
| Blue-Green | Connection hiện tại có thể vẫn ở Blue sau khi route mới sang Green | Session/token/cache phải tương thích hai nhóm | Cutover không chuyển connection đang tồn tại; rollback state có thể không tương thích |
| Canary | Connection mới có thể được chia giữa stable/candidate; long-lived connection có thể làm traffic weight lệch | Session cohort cần nhất quán theo policy | Candidate nhận tỷ lệ connection khác tỷ lệ request/stream thực tế |

### Recreate

Trước khi dừng toàn bộ nhóm cũ:

- Ngừng nhận request mới.
- Drain request và connection trong giới hạn.
- Chờ job/transaction đang chạy hoặc lưu checkpoint.
- Xác nhận session được lưu bền vững.
- Đặt maintenance/retry behavior cho client nếu có khoảng downtime.

Nếu không thể drain toàn bộ trong thời gian bảo trì, cần đánh giá chuyển workload dài sang async job hoặc dùng strategy khác.

### Rolling Update

- Drain từng Pod trước khi giảm replica.
- Đặt maxUnavailable và maxSurge phù hợp.
- Đảm bảo Pod mới Ready trước khi giảm Pod cũ.
- Theo dõi request đang chạy trên Pod terminating.
- Bảo đảm session schema và API tương thích giữa v1/v2.

### Blue-Green

- Route request mới sang Green.
- Cho connection hiện tại ở Blue hoàn tất hoặc đóng mềm.
- Duy trì Blue trong rollback window.
- Không terminate Blue khi còn session/stream quan trọng.
- Xác nhận Green và Blue dùng state tương thích.

### Canary

- Phân biệt traffic weight ở request-level, connection-level hay session-level.
- Không chia một session nhất quán qua hai version nếu workflow không hỗ trợ.
- Theo dõi long-lived connection cohort riêng.
- Tăng weight theo request/operation sau khi capacity và health gate đạt.
- Có policy chuyển session cũ khi candidate được promote.

## 16. Thiết kế drain state trong ứng dụng

Ứng dụng nên có state machine nội bộ để quản lý vòng đời:

~~~text
STARTING
   |
   v
SERVING
   |
   | drain signal
   v
DRAINING
   |
   | no new work; wait for active work
   v
QUIESCENT
   |
   | close resources
   v
STOPPED
~~~

### Ý nghĩa từng trạng thái

- **STARTING:** khởi tạo config, secret, client và dependency.
- **SERVING:** nhận request/connection mới.
- **DRAINING:** không nhận công việc mới; xử lý phần đang chạy.
- **QUIESCENT:** không còn request/job cần giữ process.
- **STOPPED:** đã đóng listener và resource.

Health endpoint có thể trả:

~~~json
{
  "instance_id": "checkout-7d8a",
  "application_version": "v5.2.1",
  "lifecycle_state": "draining",
  "ready_for_new_requests": false,
  "active_requests": 3,
  "active_streams": 1,
  "drain_started_at": "2026-11-30T15:10:00Z"
}
~~~

Chỉ công bố metadata vận hành an toàn; không đưa session, token hoặc payload người dùng vào endpoint. Endpoint cần được bảo vệ và có thể chỉ truy cập từ hệ thống health/operations.

### Deadline và force close

Khi hết drain deadline:

1. Ghi số request/stream còn lại.
2. Hủy các operation có thể cancel an toàn.
3. Ghi durable state hoặc checkpoint nếu có.
4. Đóng connection theo protocol.
5. Kết thúc process trước SIGKILL.

Không kéo dài shutdown vô hạn. Nếu request không thể hoàn tất, trả lỗi có kiểm soát hoặc cho client resume bằng operation ID/cursor.

## 17. Kiểm thử in-flight request trước release

Kiểm thử cần tạo request đủ dài để chạy xuyên qua thời điểm cutover. Chỉ chạy smoke test ngắn không phát hiện lỗi drain.

### Bộ tình huống tối thiểu

| Test | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Request ngắn | Gửi request trong lúc rolling update | Request thành công trên version cũ hoặc mới |
| Request dài | Giữ request xử lý lâu hơn thời gian cutover | Request hoàn tất hoặc bị hủy theo contract rõ |
| Request ghi dữ liệu | Tạo order khi instance bắt đầu drain | Không mất hoặc tạo duplicate order |
| Upload lớn | Upload file qua thời điểm chuyển backend | Hoàn tất hoặc resume được từ checkpoint |
| HTTP keep-alive | Giữ connection và gửi request liên tục | Request mới không bị gửi vào instance đã drain |
| HTTP/2/gRPC | Duy trì nhiều stream qua cutover | Stream hiện tại hoàn tất, stream mới reconnect đúng |
| WebSocket | Giữ session và nhận event qua deploy | Reconnect/resume không mất hoặc duplicate event |
| Session | Đăng nhập và thực hiện workflow nhiều bước | Session được tiếp tục trên version mới |
| Timeout | Ép request vượt drain deadline | Cleanup và retry không tạo side effect lặp |
| Rollback | Chuyển traffic trở lại version cũ | Session/data/connection state vẫn tương thích |

### Test với synthetic identity

Dùng test user/tenant riêng, test payment provider hoặc sandbox. Không tạo giao dịch thật khi mô phỏng timeout/duplicate. Gắn correlation ID và idempotency key để truy vết toàn bộ flow.

### Kiểm thử tải đồng thời

Trong lúc deploy, tạo hỗn hợp:

- Request ngắn với RPS cao.
- Request dài và upload.
- WebSocket/gRPC stream.
- Request phụ thuộc database/cache.
- Session nhiều bước.
- Retry có kiểm soát.

Quan sát error, latency, connection reset, active request count, drain duration và business result. Không chỉ kiểm tra CPU.

## 18. Quan sát drain và session continuity

Dashboard cho deployment nên hiển thị:

- Active request count theo instance/version.
- Active stream count theo protocol.
- Open/idle connection count.
- Connection age và longest active request.
- Draining instance count và drain duration.
- Requests completed/cancelled/forced at shutdown.
- Client reconnect rate và connection reset.
- Session lookup failure, invalid token và auth failure.
- Retry count, duplicate idempotency hit và timeout.
- In-flight transaction/job và checkpoint status.

### Metric gợi ý

| Metric | Ý nghĩa |
| --- | --- |
| http_server_active_requests | Số HTTP request đang xử lý |
| server_open_connections | Số connection mở theo protocol |
| server_active_streams | Số stream đang chạy |
| server_drain_duration_seconds | Thời gian từ bắt đầu drain tới quiescent |
| server_drain_forced_total | Số request/stream bị force close |
| client_reconnect_total | Số lần client reconnect |
| session_lookup_failures_total | Số lỗi đọc session |
| request_retry_total | Số request retry |
| idempotency_duplicate_total | Số lần phát hiện operation trùng |

Tên metric là gợi ý; chọn instrumentation theo framework và protocol. Tránh gắn user ID, session ID hoặc request ID làm label vì cardinality và privacy.

### Alert có thể hành động

- Drain duration vượt termination grace budget.
- Pod/VM bị terminate khi active request vẫn cao.
- Connection reset tăng đột ngột sau cutover.
- Session lookup/auth failure tăng theo version.
- Client reconnect storm sau khi promote.
- Request retry và duplicate operation tăng.
- Longest active request thường xuyên vượt deadline.
- Số instance Draining không giảm hoặc bị kẹt.

## 19. Thực hành: kiểm tra Checkout API có request và session đang chạy

**Bối cảnh:** Checkout API v4 chạy trên bốn instance. Nhóm chuẩn bị v5 và dùng Rolling Update hoặc Blue-Green. Người dùng có thể gửi request tạo đơn mất 20–40 giây do Pricing/Inventory dependency; client dùng HTTP keep-alive và session lưu trong Redis. Một số WebSocket nhận thông báo trạng thái đơn hàng.

### Phần A — Lập baseline

1. Đo RPS, p95/p99, active requests và open connections.
2. Xác định request dài nhất và timeout ở client, gateway, app, dependency.
3. Đo thời gian drain và termination hiện tại.
4. Kiểm tra session schema, token signing key và Redis availability.
5. Xác định WebSocket reconnect, cursor và event retention behavior.

### Phần B — Chuẩn bị v5

1. Xác minh v5 đọc được session schema hiện tại.
2. Giữ API response và database schema tương thích với v4.
3. Cấu hình readiness chuyển NotReady khi drain.
4. Triển khai /drain hoặc shutdown handler.
5. Đặt termination grace và LB drain timeout dựa trên request duration đo được.
6. Gắn version và instance ID vào logs/metrics.

### Phần C — Thực hiện cutover

1. Chạy request tạo đơn dài có idempotency key.
2. Bắt đầu Rolling Update hoặc chuyển traffic sang Green.
3. Xác minh request đang chạy trên v4 hoàn tất.
4. Xác minh request mới được route tới v5.
5. Giữ HTTP keep-alive/WebSocket để quan sát drain/reconnect.
6. Kiểm tra session tiếp tục được đọc sau khi request chuyển version.
7. Theo dõi connection reset, retries, duplicate order và notification sequence.

### Phần D — Kiểm tra force timeout và rollback

1. Mô phỏng request vượt drain deadline bằng test handler có kiểm soát.
2. Xác minh app ghi trạng thái và trả lỗi/resume contract đúng.
3. Chuyển traffic về v4 trong môi trường thực hành.
4. Kiểm tra session v5 tạo ra có được v4 đọc an toàn không.
5. Đối soát order, inventory reservation, payment sandbox và WebSocket event.
6. Ghi rõ request nào hoàn tất, bị cancel, retry hoặc cần reconciliation.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Version routing | Traffic route, release ID và backend version |
| In-flight | Request active, duration, outcome và correlation ID |
| Drain | Readiness transition, drain start/end và forced close |
| Connection | Keep-alive, HTTP/2/gRPC/WebSocket/TCP reconnect behavior |
| Session | Session store, schema version, token key và continuity result |
| Timeout | Client/LB/proxy/app/dependency/grace timeout budget |
| Retry | Retry count, idempotency key và duplicate detection |
| Business state | Order/payment/inventory/event reconciliation |
| Health | Error, latency, connection reset và reconnect rate |
| Rollback | Version đích, session/data compatibility và kết quả |

## 20. Runbook thay phiên bản có request dài hoặc connection lâu

### Trước cutover

1. Xác định protocol và loại request/connection dài đang hỗ trợ.
2. Đo request duration, connection age, session TTL và drain time.
3. Xác định timeout budget giữa client, gateway, proxy, app và dependency.
4. Kiểm tra session/data compatibility giữa version cũ và mới.
5. Kiểm tra idempotency, retry và operation state.
6. Xác nhận readiness/drain hook và termination grace.
7. Kiểm tra load balancer deregistration delay và proxy behavior.
8. Chuẩn bị dashboard và synthetic test.

### Trong cutover

1. Đảm bảo version mới Ready và đủ capacity.
2. Chuyển traffic mới theo strategy.
3. Đánh dấu instance cũ Draining.
4. Theo dõi active requests/streams/connections.
5. Cho request hiện tại hoàn tất trong grace budget.
6. Xử lý request quá deadline theo cancellation/resume contract.
7. Chỉ terminate khi quiescent hoặc hết deadline đã định nghĩa.

### Sau cutover

1. Xác nhận request mới đi tới version mới.
2. Kiểm tra session continuity và auth.
3. Kiểm tra reconnect/stream resume và event sequence.
4. Đối soát operation timeout, retry và duplicate.
5. Giữ version cũ trong rollback window theo yêu cầu.
6. Ghi lại drain result và các request bị force close.

## 21. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Terminate ngay sau khi đổi route | Request cũ bị reset | Drain và chờ active work |
| Grace period ngắn hơn request tối đa | Process bị SIGKILL khi còn xử lý | Đặt deadline hữu hạn và grace budget phù hợp |
| Chỉ kiểm tra số connection | Bỏ sót nhiều stream trên HTTP/2 | Theo dõi request/stream và connection |
| Readiness vẫn thành công khi drain | Router tiếp tục gửi request mới | Chuyển readiness sang NotReady |
| Dùng liveness để báo drain | Kubelet có thể restart process | Dùng readiness/lifecycle state |
| Session chỉ lưu trong memory | User mất phiên khi đổi backend | Externalize session hoặc token stateless |
| Session schema không tương thích | Version mới/rollback không đọc được session | Version hóa và giữ reader tương thích |
| Sticky session vô thời hạn | Client bị giữ ở backend cũ/lỗi | Giới hạn affinity và có fallback |
| Retry sau connection reset không idempotent | Tạo order/payment duplicate | Idempotency key và operation state |
| LB drain timeout quá ngắn | Upload/gRPC/WebSocket bị ngắt | Cấu hình theo protocol và workload |
| WebSocket reconnect không có cursor | Mất hoặc lặp event | Sequence, acknowledgement và resume |
| Worker bị terminate khi đang xử lý | Message redelivery hoặc mất checkpoint | Graceful stop, durable checkpoint và idempotency |
| Chỉ test smoke request ngắn | Không phát hiện lỗi long-lived connection | Kiểm thử request kéo dài xuyên qua cutover |

## 22. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt request, session, connection và stream.
2. Giải thích tại sao request cũ có thể tiếp tục sau khi route đã đổi.
3. Thiết kế drain state và graceful shutdown có deadline.
4. Cấu hình readiness, preStop, SIGTERM và terminationGracePeriodSeconds phù hợp.
5. Phối hợp load balancer/proxy draining với application shutdown.
6. Kiểm tra HTTP keep-alive, HTTP/2, gRPC, WebSocket và TCP connection.
7. Bảo đảm session continuity và schema compatibility giữa các phiên bản.
8. Xử lý upload/download/request dài bằng resume hoặc async job khi phù hợp.
9. Thiết kế retry/idempotency cho connection reset và timeout không rõ kết quả.
10. So sánh tác động của Recreate, Rolling Update, Blue-Green và Canary tới in-flight work.
11. Quan sát drain duration, active streams, reconnect và duplicate operation.
12. Thực hiện cutover/rollback có kiểm thử và bằng chứng nghiệp vụ.

Thay phiên bản an toàn đòi hỏi xử lý riêng request mới, request đang chạy, session và connection đã mở. Traffic router có thể đổi backend cho request mới nhưng không tự di chuyển stream hoặc session đang tồn tại. Khi ứng dụng có drain state, timeout budget, session tương thích, reconnect/resume và idempotency, nhóm triển khai có thể thay phiên bản mà vẫn giữ được tính liên tục của workflow và trạng thái nghiệp vụ.
