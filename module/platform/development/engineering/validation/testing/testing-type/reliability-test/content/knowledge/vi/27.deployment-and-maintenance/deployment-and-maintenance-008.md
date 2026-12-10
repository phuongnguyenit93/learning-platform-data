# Khởi động đồng loạt và áp lực lên dependency

Khi nhiều instance của một dịch vụ khởi động cùng lúc, chúng thường thực hiện gần như cùng một chuỗi thao tác: lấy cấu hình và secret, phân giải DNS, mở kết nối database, đăng ký service discovery, nạp cache, tải schema hoặc metadata, kết nối message broker và kiểm tra các dependency. Mỗi thao tác có thể bình thường khi một instance thực hiện, nhưng một đợt triển khai, restart hoặc autoscaling lớn có thể tạo ra hàng trăm hay hàng nghìn request trong một khoảng thời gian rất ngắn. Dependency phải xử lý burst này ngay khi chính hệ thống đang phục hồi.

Hiện tượng này thường được gọi là startup storm hoặc thundering herd. Nó có thể làm database cạn connection, cache bị stampede, identity provider quá tải, broker nhận quá nhiều consumer cùng lúc hoặc control plane bị nghẽn. Khi dependency chậm, các instance khởi động lại lâu hơn, probe thất bại và orchestration có thể tiếp tục restart hoặc tạo thêm instance. Một đợt triển khai tưởng như đơn giản vì thế có thể biến thành sự cố lan truyền.

Kiểm thử độ tin cậy cần chứng minh hệ thống có thể khởi động và mở rộng theo cách bảo vệ dependency. Điều đó đòi hỏi giới hạn concurrency, phân tán thời điểm khởi động, warm-up có quota, retry có backoff và jitter, readiness phản ánh đúng khả năng phục vụ, cùng quy trình rollout có kiểm soát. Bài học này hướng dẫn nhận diện áp lực khi khởi động đồng loạt, thiết kế các cơ chế giảm burst, xây kịch bản kiểm thử và đo bằng chứng rằng deployment không làm dependency mất khả năng phục vụ.

## 1. Startup storm là gì?

Startup storm xảy ra khi nhiều process hoặc instance bắt đầu hoạt động trong cùng một khoảng thời gian và đồng thời gọi các dependency dùng chung. Từng instance có thể có startup sequence hợp lệ, nhưng tổng lưu lượng khởi tạo vượt năng lực mà dependency có thể tiếp nhận.

Ví dụ, một service có 80 replica. Mỗi replica khi khởi động tạo 15 kết nối database, gọi 8 endpoint cấu hình và nạp 200 key cache. Nếu tất cả replica khởi động gần đồng thời, database có thể nhận một đợt mở kết nối rất lớn, configuration service nhận nhiều request trùng lặp và cache backend bị truy vấn dồn dập.

Các nguồn tạo startup storm thường gặp:

- Rolling deployment hoặc restart toàn bộ node.
- Autoscaling nhanh sau khi traffic tăng.
- Node pool hoặc cluster khởi động lại sau bảo trì.
- Khôi phục sau sự cố vùng hoặc dependency.
- Thay đổi secret/certificate khiến nhiều instance reload.
- Consumer group khởi động lại sau broker failover.
- Batch job hoặc worker được bật cùng lúc theo lịch.
- Cache flush hoặc key expiration đồng loạt khiến nhiều instance warm-up cùng lúc.

Startup storm không chỉ xảy ra ở ứng dụng web. Agent, scheduler, consumer, cron job, sidecar, service mesh proxy và background worker đều có thể tạo tải khởi tạo lên hệ thống dùng chung.

## 2. Vì sao khởi động đồng loạt gây áp lực lớn?

Startup traffic thường khác traffic bình thường ở chỗ nó có tính đồng bộ và lặp lại. Nhiều instance cùng cần cùng một tài nguyên trước khi có thể phục vụ request.

| Dependency | Hoạt động lúc startup | Rủi ro khi nhiều instance cùng khởi động |
|---|---|---|
| Database | Mở pool, kiểm tra schema, đọc metadata | Connection spike, authentication load, lock hoặc query burst |
| Cache | Nạp key nóng, đọc cấu hình, kiểm tra trạng thái | Cache stampede, miss storm, eviction |
| Identity provider | Lấy token, xác thực workload, tải JWKS | Token endpoint hoặc key endpoint quá tải |
| Configuration service | Đọc cấu hình và feature flags | Request trùng lặp, rate limit, control-plane saturation |
| DNS/service discovery | Resolve hostname, đăng ký endpoint | Query spike, registration churn |
| Message broker | Mở connection, join consumer group, subscribe | Rebalance storm, connection churn, partition movement |
| Object storage | Tải artifact, model hoặc file cấu hình | Request burst, throttling |
| Secret manager/KMS | Lấy secret, unwrap key, xác minh certificate | Rate limit hoặc giới hạn concurrency |
| Telemetry backend | Gửi metric, log và trace khi process mới chạy | Ingestion burst và queue collector |

Một dependency có thể có đủ throughput cho workload ổn định nhưng không đủ capacity cho burst startup. Vì vậy, cần đo cả steady-state capacity và startup capacity.

### 2.1. Tải khởi tạo cộng dồn với tải người dùng

Trong rollout, một số instance cũ vẫn phục vụ traffic trong khi instance mới đang warm-up. Dependency phải xử lý cả request production lẫn startup request. Nếu chỉ benchmark startup khi không có traffic thật, kết quả có thể đánh giá quá cao headroom.

### 2.2. Retry làm burst kéo dài

Nếu dependency trả 429, 503 hoặc timeout, tất cả instance có thể retry theo cùng lịch. Burst ban đầu biến thành các đợt retry đồng bộ. Retry không có jitter hoặc giới hạn có thể làm dependency tiếp tục quá tải dù số request gốc đã giảm.

### 2.3. Probe thất bại có thể khuếch đại sự cố

Nếu startup hoặc liveness probe dùng dependency đang quá tải, nhiều instance có thể bị restart dù process vẫn còn khả năng phục hồi. Restart tạo thêm startup traffic, làm dependency yếu hơn và tiếp tục kích hoạt probe failure. Probe cần phản ánh đúng loại lỗi mà nó được thiết kế để phát hiện.

## 3. Phân biệt startup, readiness và liveness

Ba trạng thái này có ý nghĩa khác nhau:

- **Startup:** process đang thực hiện khởi tạo cần thiết để bắt đầu hoạt động.
- **Readiness:** instance có đủ khả năng nhận loại traffic được định tuyến đến nó.
- **Liveness:** process còn sống và có thể tiếp tục chạy; nếu không, cần restart.

Một process có thể đã startup xong nhưng chưa ready vì cache hoặc dependency quan trọng chưa sẵn sàng. Một instance chưa ready không nên nhận traffic người dùng. Ngược lại, một dependency bên ngoài đang tạm lỗi không nhất thiết có nghĩa process cần restart.

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup probe | Ứng dụng đã hoàn thành giai đoạn khởi tạo tối đa cho phép chưa? | Chờ trong giới hạn; sau ngưỡng có thể restart process |
| Readiness probe | Instance có thể nhận traffic theo hợp đồng hiện tại không? | Ngừng route traffic mới đến instance |
| Liveness probe | Process có bị treo hoặc không thể tự phục hồi không? | Restart theo chính sách |

Không gộp mọi dependency check vào liveness. Nếu database tạm thời chậm và liveness fail trên tất cả instance, orchestration có thể restart cả cụm và tạo thêm tải lên database. Readiness có thể phản ánh khả năng phục vụ; liveness nên kiểm tra tình trạng process mà restart thực sự có thể khắc phục.

### 3.1. Readiness theo khả năng phục vụ

Readiness nên dựa trên các điều kiện cần cho traffic mà instance nhận. Nếu service có nhiều route với dependency khác nhau, một readiness tổng thể quá nghiêm có thể loại toàn bộ instance dù một số route vẫn phục vụ được. Có thể dùng readiness theo capability hoặc phân loại traffic, nếu nền tảng hỗ trợ.

### 3.2. Không đánh dấu ready quá sớm

Nếu instance được đánh dấu ready ngay sau khi mở port, load balancer có thể gửi traffic khi connection pool chưa được tạo, cache chưa có dữ liệu hoặc schema chưa tương thích. Cần xác định những bước bắt buộc trước khi nhận traffic và những bước có thể tiếp tục nền sau readiness.

### 3.3. Không đợi mọi dependency tùy chọn

Một dependency phục vụ tính năng best-effort không nhất thiết phải chặn toàn bộ instance trở thành ready. Nếu nghiệp vụ cho phép graceful degradation, readiness có thể chỉ yêu cầu critical path sẵn sàng, trong khi tính năng tùy chọn được đánh dấu degraded.

## 4. Lập bản đồ startup sequence và dependency

Trước khi kiểm thử, ghi lại chuỗi khởi tạo của một instance:

1. Process bắt đầu và đọc tham số runtime.
2. Tải cấu hình và secret.
3. Xác minh certificate, token hoặc workload identity.
4. Resolve DNS và service discovery.
5. Khởi tạo client và connection pool.
6. Kiểm tra schema hoặc compatibility.
7. Nạp cache hoặc metadata cần thiết.
8. Đăng ký consumer, scheduler hoặc background worker.
9. Chạy startup validation.
10. Đánh dấu readiness và nhận traffic.

Với từng bước, xác định dependency được gọi, số request hoặc connection trên mỗi instance, timeout, retry policy, khả năng cache kết quả, điều kiện bắt buộc trước readiness, tài nguyên được giữ sau startup và cách đo thành công/thất bại.

~~~mermaid
flowchart TD
    A[Instance starts] --> B[Load config and secrets]
    A --> C[Resolve DNS and identity]
    A --> D[Create database pool]
    A --> E[Connect to broker]
    B --> F[Warm required cache]
    C --> F
    D --> G[Startup validation]
    E --> G
    F --> G
    G --> H[Readiness]
    H --> I[Receive user traffic]
~~~

Sơ đồ thực tế cần ghi cả dependency dùng chung giữa nhiều service. Một config service hoặc identity provider có thể là điểm hội tụ của toàn bộ workload khi cluster khởi động.

## 5. Đo startup load riêng với workload bình thường

Không chỉ đo request rate tổng. Tách traffic theo nguồn và mục đích:

- User request.
- Startup/configuration request.
- Connection establishment và authentication.
- Cache warm-up.
- Health/readiness probe.
- Consumer subscription và rebalance.
- Retry và background refresh.

Các metric hữu ích:

- Instance start rate và concurrent starting instances.
- Thời gian từ process start đến startup complete.
- Thời gian từ startup complete đến ready.
- Dependency QPS theo client/service và operation.
- Connection open/close rate và active pool count.
- Authentication/token request rate.
- Cache warm-up QPS, miss và eviction.
- Retry attempt và retry delay distribution.
- Thời gian consumer group ổn định.
- Dependency latency, throttle, error và saturation.

Nếu không phân biệt startup traffic với traffic người dùng, nhóm có thể không biết dependency bị quá tải do rollout hay do workload sản phẩm.

## 6. Giới hạn số instance khởi động đồng thời

Một cách giảm startup storm là giới hạn số instance được tạo hoặc restart trong cùng thời điểm.

Các cơ chế có thể dùng:

- Rolling update với maxSurge và maxUnavailable phù hợp.
- Giới hạn concurrency của deployment controller.
- Batch restart theo nhóm nhỏ.
- Autoscaler scale-out theo bước.
- Giới hạn số consumer cùng tham gia group.
- Queue hoặc semaphore cho các tác vụ warm-up.
- Admission control ở dependency hoặc client.

Ví dụ cấu hình Kubernetes minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 12
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: example/order-api:stable
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
~~~

Đây là cấu hình minh họa. maxSurge giới hạn số pod bổ sung trong rollout; maxUnavailable giới hạn số pod có thể không sẵn sàng theo chiến lược. Giá trị phù hợp phụ thuộc số replica, thời gian startup, capacity dependency và mức dự phòng cần duy trì. Probe path phải phản ánh semantics thật của ứng dụng.

Giới hạn số instance chỉ giảm đồng thời ở tầng orchestrator. Nếu mỗi instance warm-up quá nặng hoặc mở quá nhiều connection, dependency vẫn có thể quá tải. Cần kết hợp giới hạn instance với giới hạn công việc trên mỗi instance.

## 7. Phân tán thời điểm khởi động bằng jitter

Jitter thêm độ lệch ngẫu nhiên hoặc có kiểm soát vào thời điểm thực hiện một hành động. Thay vì tất cả instance retry hoặc warm cache đúng cùng một giây, chúng phân bố hành động trong một khoảng thời gian.

Jitter có thể áp dụng cho startup delay trước khi gọi dependency không thiết yếu, retry backoff, cache warm-up, periodic refresh và lease renewal, consumer reconnect, background job và scheduled task.

Ví dụ, nếu 100 instance đều bắt đầu warm-up sau đúng 10 giây, burst vẫn còn nguyên. Có thể chọn thời điểm trong một khoảng được giới hạn, đồng thời bảo đảm critical initialization không bị trì hoãn quá lâu.

### 7.1. Exponential backoff với jitter

Một dạng delay có thể dùng:

\[
d_n = \min(d_{\max}, d_{\text{base}} \times 2^n) + J_n
\]

Trong đó \(J_n\) là jitter được chọn trong phạm vi định trước. Một lựa chọn khác là full jitter:

\[
d_n = U(0, \min(d_{\max}, d_{\text{base}} \times 2^n))
\]

Jitter cần có giới hạn và không vượt deadline tổng thể. Với startup, không nên để một instance chờ vô hạn; sau số lần hoặc thời gian tối đa, chuyển sang trạng thái degraded hoặc fail startup có thông báo rõ.

### 7.2. Tránh jitter chỉ ở một lớp

Nếu client có jitter nhưng proxy hoặc SDK bên dưới retry đồng bộ, burst vẫn có thể xuất hiện ở dependency. Xác định lớp chịu trách nhiệm retry và kiểm tra tổng số attempt qua toàn bộ call chain.

## 8. Giới hạn connection pool và request concurrency

Mỗi instance có thể tạo connection pool riêng. Khi số instance tăng, tổng connection tiềm năng cũng tăng:

\[
\text{Potential connections} =
\text{instance count} \times \text{pool size per instance}
\]

Ví dụ, 40 instance với pool tối đa 30 connection có thể tạo 1.200 connection. Nếu database chỉ dành 600 connection cho workload ứng dụng, cấu hình pool không phù hợp dù từng instance riêng lẻ trông hợp lý.

Hãy tính pool tối đa nhân với replica tối đa, connection dành cho migration/monitoring/admin, pool của worker/background job, connection tạm trong rolling update và connection của phiên bản cũ cùng mới.

### 8.1. Mở pool dần

Không nhất thiết mở tối đa mọi connection ngay khi startup. Có thể tạo pool với giới hạn thấp, mở rộng theo nhu cầu và dùng connection validation có kiểm soát. Cần cân bằng giữa thời gian chờ request đầu tiên và áp lực lên database.

### 8.2. Giới hạn concurrency theo dependency

Một instance có thể sẵn sàng xử lý nhiều request nhưng chỉ nên có một số lượng giới hạn lời gọi đồng thời đến dependency. Dùng bulkhead hoặc semaphore theo dependency giúp một backend chậm không chiếm toàn bộ worker.

### 8.3. Connection lifetime và reconnect

Nếu nhiều instance có cùng connection lifetime, chúng có thể reconnect đồng loạt. Có thể phân tán thời điểm refresh/reconnect, đồng thời xử lý connection reset với backoff. Không tạo vòng lặp reconnect nóng khi dependency từ chối kết nối.

## 9. Cache warm-up mà không tạo cache stampede

Cache cold sau restart có thể làm tỷ lệ miss tăng mạnh. Nếu mọi instance cùng nạp toàn bộ key nóng, nguồn dữ liệu nhận một burst lớn.

Biện pháp:

- Warm-up theo danh sách key ưu tiên.
- Chia batch nhỏ và giới hạn QPS.
- Dùng single-flight để nhiều request cùng key chia sẻ một lần nạp.
- Phân tán thời điểm warm-up giữa instance.
- Warm-up sau khi dependency đạt readiness.
- Theo dõi hit ratio và backend load trước khi tăng tốc.
- Cho phép warm-up dừng và tiếp tục sau lỗi.

Không để warm-up đọc toàn bộ dữ liệu production nếu chỉ một phần key cần thiết cho critical path. Nếu nguồn có replica lag, kiểm tra version và freshness trước khi nạp.

### 9.1. Cache stampede theo key

Single-flight có thể hợp nhất request cùng key trong một process. Nếu 50 process độc lập cùng miss một key, mỗi process vẫn có thể gọi nguồn. Cần xác định phạm vi coalescing và có thể bổ sung distributed coordination hoặc quota ở nguồn.

### 9.2. TTL jitter

Nếu nhiều key được ghi cùng thời điểm với cùng TTL, chúng có thể hết hạn cùng lúc. TTL jitter phân tán thời điểm expiry, nhưng phải giữ freshness budget tối đa. Không cộng jitter dương khiến dữ liệu vượt giới hạn tuổi nghiệp vụ.

## 10. Khởi động consumer và rebalance message broker

Khi nhiều consumer cùng tham gia một group, broker có thể phải phân phối lại partition. Một đợt restart lớn có thể gây rebalance liên tục, tăng thời gian message không được xử lý và tạo thêm request tới broker.

Kiểm soát:

- Giới hạn số consumer restart đồng thời.
- Dùng rollout từng nhóm nhỏ.
- Tránh scale consumer lên quá capacity partition hoặc downstream.
- Cấu hình session timeout, heartbeat và cooperative rebalance theo broker.
- Giới hạn prefetch và in-flight message.
- Chỉ tăng consumer concurrency khi downstream còn headroom.
- Theo dõi rebalance count, assignment duration và lag.

Readiness của consumer cần phản ánh khả năng nhận và xử lý message an toàn. Một process có thể kết nối broker nhưng chưa hoàn tất assignment hoặc chưa có downstream capacity.

## 11. Database migration và startup lock

Một số ứng dụng chạy schema migration khi startup. Nếu nhiều replica cùng chạy migration, chúng có thể tranh lock, thực thi DDL lặp hoặc làm database bị chặn trong thời gian dài.

Thiết kế an toàn thường gồm:

- Migration được chạy bởi một job hoặc leader được điều phối.
- Có lock hoặc cơ chế concurrency control ở nguồn có thẩm quyền.
- Migration có version và trạng thái thực thi.
- Ứng dụng kiểm tra schema compatibility trước khi ready.
- Expand/contract để phiên bản cũ và mới có thể cùng tồn tại trong rollout.
- Có kế hoạch xử lý khi migration dừng giữa chừng.

Không giả định mọi migration đều idempotent. Một DDL có thể đã commit dù client timeout; trước khi chạy lại, kiểm tra migration history và schema thực tế.

### 11.1. Tách migration khỏi startup của mọi replica

Nếu tất cả replica cùng kiểm tra và thực thi migration, startup load lên database tăng và có thể gây lock contention. Một pipeline có thể chạy migration một lần, xác minh hoàn tất, sau đó mới cho rollout ứng dụng tiếp tục.

### 11.2. Compatibility trong rolling deployment

Trong thời gian rollout, phiên bản cũ và mới có thể truy cập cùng schema. Migration cần giữ tương thích trong giai đoạn chuyển đổi. Nếu schema mới khiến phiên bản cũ lỗi ngay khi pod mới khởi động, rollout có thể gây outage trước khi phiên bản mới chiếm toàn bộ traffic.

## 12. Startup khi dependency đang suy giảm

Một dependency có thể chậm hoặc unavailable đúng lúc instance cần khởi động. Cần phân loại:

- Dependency bắt buộc để phục vụ critical path.
- Dependency cần cho một số route.
- Dependency tùy chọn có thể degraded.
- Dependency chỉ dùng cho background task.

| Loại dependency | Khi không sẵn sàng |
|---|---|
| Critical và bắt buộc trước mọi traffic | Chưa ready; retry có giới hạn và backoff |
| Critical cho một capability riêng | Chỉ capability đó chưa ready nếu routing hỗ trợ |
| Optional/best effort | Cho phép startup degraded, không chặn toàn bộ service |
| Background only | Hoãn đăng ký hoặc xử lý sau readiness theo chính sách |

Không để process restart liên tục chỉ vì dependency tạm lỗi nếu restart không thể sửa lỗi đó. Có thể giữ process sống, báo readiness false hoặc degraded, tiếp tục retry có giới hạn và phát tín hiệu vận hành.

## 13. Circuit breaker, rate limit và admission control trong startup

Các cơ chế này có thể bảo vệ dependency trong giai đoạn khởi tạo:

- **Rate limit:** giới hạn tốc độ request khởi tạo đến một backend.
- **Concurrency limit:** giới hạn số lời gọi đang chạy đồng thời.
- **Circuit breaker:** tạm ngừng lời gọi khi dependency liên tục thất bại.
- **Bulkhead:** tách pool startup khỏi pool xử lý request người dùng.
- **Admission control:** chỉ cho phép instance hoặc tác vụ warm-up tiếp tục khi còn capacity.

Circuit breaker cần có half-open probe giới hạn để kiểm tra dependency phục hồi. Không cho tất cả instance cùng probe tại một thời điểm khi breaker đóng lại; probe cũng có thể tạo startup herd thứ hai.

## 14. Graceful startup và graceful shutdown

Startup storm thường liên quan đến restart, vì vậy shutdown cũng cần được thiết kế:

- Ngừng nhận traffic mới trước khi đóng tài nguyên.
- Readiness chuyển false trước khi process thoát.
- Consumer dừng nhận message mới và hoàn tất hoặc trả lại message theo semantics.
- Đóng connection pool và client có deadline.
- Ghi checkpoint hoặc trạng thái operation nếu cần.
- Không xóa dữ liệu bền vững trong cleanup.

Graceful shutdown giúp rollout không tạo nhiều request dang dở và retry đồng loạt. Nếu process bị kill trước khi hoàn tất, hệ thống cần idempotency và redelivery để bảo vệ side effect.

### 14.1. Termination grace period

Thời gian shutdown cần đủ cho drain nhưng không giữ instance vô hạn. Nếu thời gian quá ngắn, request bị cắt và caller retry; nếu quá dài, rollout chậm và capacity thay thế xuất hiện muộn. Đo thời gian drain thực tế thay vì chọn một con số tùy ý.

## 15. Thiết kế rollout có kiểm soát

Các chiến lược triển khai khác nhau tạo áp lực khác nhau:

| Chiến lược | Đặc điểm | Rủi ro startup |
|---|---|---|
| Rolling update | Thay instance theo từng nhóm | Có thể tạo overlap giữa old/new |
| Blue-green | Khởi tạo môi trường mới trước khi chuyển traffic | Warm-up và dependency load tăng trên toàn bộ green |
| Canary | Chỉ mở một phần traffic cho phiên bản mới | Cần giới hạn cả startup và traffic canary |
| Recreate | Dừng phiên bản cũ rồi khởi động phiên bản mới | Có thể tạo outage và startup burst lớn |
| Scale-out | Thêm instance khi tải tăng | Autoscaler có thể tạo nhiều instance trong thời gian ngắn |

Không chiến lược nào tự động tránh startup storm. Rolling update có thể giảm số instance đồng thời nhưng nếu mỗi pod warm-up quá nặng vẫn gây burst. Blue-green giữ hai môi trường cùng tồn tại có thể làm tổng connection pool vượt giới hạn.

### 15.1. Tính cả overlap

Khi dùng max surge hoặc blue-green, tính pool và startup load của cả phiên bản cũ lẫn mới. Không chỉ tính replica cuối cùng sau khi rollout hoàn tất.

### 15.2. Rollout gate

Trước khi mở batch tiếp theo, kiểm tra dependency latency/error, connection usage, cache warm-up, backend QPS, consumer lag, startup duration, readiness và user-facing SLI. Nếu gate thất bại, pause rollout hoặc rollback theo quy trình. Không tiếp tục tăng số instance chỉ vì deployment controller đang tiến triển.

## 16. Kịch bản kiểm thử startup storm

Kịch bản cần mô phỏng cả tải khởi tạo lẫn traffic người dùng. Mỗi lần chạy ghi rõ số instance, startup sequence, dependency quota và điều kiện dừng.

| Kịch bản | Cách tạo áp lực | Điều cần xác minh |
|---|---|---|
| Cold start toàn cụm | Khởi động nhiều instance với cache lạnh | Dependency không vượt giới hạn và service ready có kiểm soát |
| Rolling restart | Restart theo batch tăng dần | Batch size và rollout gate giữ SLI |
| Autoscale burst | Tăng replica nhanh theo tải | Startup rate được giới hạn |
| Database connection storm | Cho nhiều instance mở pool cùng lúc | Tổng connection và auth rate nằm trong capacity |
| Config/secret burst | Làm mới config hoặc secret đồng loạt | Rate limit, cache và retry không tạo herd |
| Cache warm-up | Xóa cache hoặc khởi động cache node mới | Warm-up có quota và không stampede |
| Broker rebalance | Restart nhiều consumer | Assignment ổn định và lag trong giới hạn |
| Dependency degraded | Làm chậm config/DB/identity trong startup | Retry có jitter; process không restart loop |
| Probe failure | Tạo dependency lỗi nhưng process còn sống | Liveness không khuếch đại sự cố |
| Node pool recovery | Khởi động lại nhóm node | Startup concurrency và capacity control hoạt động |
| Migration contention | Nhiều replica cùng khởi động trong lúc migration | Migration chỉ chạy theo cơ chế điều phối |
| Startup retry storm | Cho dependency trả 503 trong một khoảng | Retry budget và backoff bảo vệ dependency |

### 16.1. Tăng quy mô theo bậc

Bắt đầu với một nhóm nhỏ, đo dependency QPS và thời gian ready. Tăng dần số instance khởi động đồng thời đến mức mục tiêu. Ghi lại điểm mà latency, throttle hoặc connection usage bắt đầu vượt ngưỡng.

### 16.2. Giữ traffic nền

Trong rollout, duy trì một workload người dùng đại diện. Điều này cho thấy startup có cạnh tranh với production traffic hay không. Nếu chỉ khởi động instance trong môi trường không có tải, kết quả chưa phản ánh điều kiện vận hành.

### 16.3. Thử dependency recovery

Sau khi dependency phục hồi, quan sát xem các instance retry có đồng bộ lại không. Xác minh half-open probe, jitter và gradual recovery không tạo một đợt burst mới.

## 17. Tiêu chí đạt

Một bài kiểm thử startup có thể đặt các tiêu chí:

- Số instance khởi động đồng thời nằm trong giới hạn đã thiết kế.
- Startup request rate và connection rate không vượt capacity dependency.
- Retry có backoff, jitter, deadline và budget.
- Readiness chỉ true khi critical path có thể phục vụ.
- Liveness không restart hàng loạt chỉ vì dependency ngoài process tạm lỗi.
- Cache warm-up và migration có concurrency control.
- Consumer group ổn định trong giới hạn thời gian.
- Rollout pause/rollback khi gate không đạt.
- User-facing SLI không vi phạm mục tiêu ngoài ngân sách đã định.
- Tổng connection tính cả surge và phiên bản cũ/mới vẫn trong quota.
- Dependency phục hồi mà không xuất hiện retry/probe storm thứ hai.
- Instance không ready được xử lý rõ ràng, không nhận traffic ngoài ý muốn.

Không yêu cầu mọi instance ready cùng lúc. Một rollout an toàn thường cố ý phân tán thời điểm ready để dependency có thời gian hấp thụ tải. Thời gian rollout dài hơn một chút có thể là hành vi đúng nếu giữ được SLI và headroom.

## 18. Ví dụ: 60 instance khởi động sau bảo trì node

Giả sử một service có 60 replica. Mỗi replica cần mở tối đa 12 connection database, lấy token từ identity provider, tải cấu hình và warm 50 key cache. Database có giới hạn connection dành cho service là 500, identity provider có quota request theo giây và cache có giới hạn concurrency refresh.

### 18.1. Phân tích trước khi chạy

- Tổng pool tiềm năng là 720 connection nếu tất cả instance mở đủ 12.
- Nếu 60 instance cùng lấy token và warm cache, request burst có thể vượt quota.
- Trong lúc restart, traffic người dùng vẫn cần được phục vụ bởi replica còn lại.
- Cần giữ headroom cho migration, monitoring và workload khác.

### 18.2. Thiết kế rollout

1. Giới hạn số instance mới khởi động trong một batch.
2. Đặt pool khởi tạo nhỏ và mở rộng theo nhu cầu.
3. Thêm jitter cho token refresh và cache warm-up.
4. Dùng readiness sau khi critical dependency đã sẵn sàng.
5. Pause rollout nếu database pool wait hoặc identity latency vượt gate.
6. Chỉ bắt đầu batch kế tiếp khi batch hiện tại ổn định.

### 18.3. Bằng chứng

Thu thập startup rate, connection open rate, identity QPS, cache warm-up QPS, readiness duration, database pool wait, user p95/p99 và error rate. So sánh với baseline khi không rollout.

### 18.4. Tiêu chí đạt

- Database connection không vượt quota.
- Identity và cache không bị throttle kéo dài.
- User-facing SLI giữ trong mục tiêu.
- Rollout không tạo restart loop.
- Tất cả instance cuối cùng ready trong thời hạn đã đặt.
- Sau rollout, dependency và resource usage trở về steady state.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho mọi instance khởi động cùng lúc | Dependency nhận burst lớn | Giới hạn batch và startup concurrency |
| Chỉ tính pool theo một instance | Tổng connection vượt quota | Nhân với replica tối đa và surge |
| Retry theo chu kỳ cố định | Retry herd kéo dài overload | Exponential backoff và jitter |
| Liveness phụ thuộc database | Restart loop khi database lỗi | Tách liveness khỏi dependency readiness |
| Readiness true ngay khi port mở | Traffic vào instance chưa sẵn sàng | Kiểm tra critical path |
| Warm toàn bộ cache đồng thời | Cache stampede và source overload | Warm-up theo quota, single-flight |
| Mọi replica chạy migration | Lock contention hoặc DDL trùng | Migration job/leader được điều phối |
| Bật tất cả consumer cùng lúc | Rebalance storm | Rollout consumer theo nhóm |
| Không tính blue-green overlap | Tổng tài nguyên vượt giới hạn | Tính capacity cho cả hai môi trường |
| Chỉ test startup khi không có traffic | Bỏ sót cạnh tranh với production | Giữ traffic nền trong bài test |
| Không pause rollout khi dependency xấu | Sự cố lan rộng | Gate, pause và rollback rõ ràng |
| Chỉ đo thời gian process start | Không biết khi nào instance phục vụ được | Đo startup complete và readiness riêng |

## 20. Checklist trước khi kết luận

- [ ] Startup sequence và dependency graph đã được lập.
- [ ] Startup traffic được tách khỏi user traffic.
- [ ] Replica count, surge và tổng connection được tính ở quy mô tối đa.
- [ ] Startup concurrency có giới hạn.
- [ ] Retry dùng backoff, jitter, deadline và retry budget.
- [ ] Cache warm-up có quota, coalescing và freshness check.
- [ ] Migration có một cơ chế điều phối và kiểm tra trạng thái trước retry.
- [ ] Consumer rollout và rebalance được đo.
- [ ] Startup, readiness và liveness có semantics riêng.
- [ ] Liveness không tạo restart storm khi dependency ngoài process tạm lỗi.
- [ ] Readiness chỉ true khi critical path có thể nhận traffic.
- [ ] Rollout có gate pause/rollback dựa trên dependency và SLI.
- [ ] Bài test duy trì traffic nền đại diện.
- [ ] Dependency recovery không tạo retry/probe storm thứ hai.
- [ ] Metrics, logs, traces và deployment timeline đủ để đối soát.

Khởi động đồng loạt là một dạng tải riêng và cần được thiết kế như một phần của capacity planning. Giới hạn số instance, phân tán retry và warm-up, kiểm soát connection pool, tách probe đúng semantics và đặt rollout gate giúp dependency hấp thụ quá trình triển khai mà không mất khả năng phục vụ. Kiểm thử cần chạy ở quy mô đại diện, giữ traffic nền, tạo dependency degradation và đo từ process start đến readiness cùng trạng thái steady state. Khi các giới hạn và bằng chứng này được xác minh, đội vận hành có thể triển khai, restart và scale hệ thống mà không biến một đợt khởi động thành sự cố dây chuyền.
