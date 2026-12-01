# Thiết kế chiến lược riêng cho hệ thống nhiều dịch vụ có phụ thuộc

Trong hệ thống nhiều dịch vụ, một lần phát hành có thể ảnh hưởng tới API, database, event, queue, cache và các workflow dùng chung. Nếu tất cả dịch vụ cùng chuyển phiên bản theo một lịch duy nhất, một thay đổi không tương thích ở một service có thể làm hỏng nhiều luồng nghiệp vụ. Ngược lại, nếu mỗi đội triển khai hoàn toàn độc lập mà không quản lý hợp đồng và thứ tự phụ thuộc, phiên bản mới của service này có thể không tương thích với phiên bản cũ của service khác.

Bài học này thuộc chương **Phối hợp chiến lược** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ thiết kế chiến lược triển khai riêng cho hệ thống nhiều dịch vụ có phụ thuộc, lập dependency graph, xác định thứ tự rollout provider/consumer, quản lý compatibility window cho API/event/schema, điều phối release theo từng service, đặt gate xuyên suốt workflow và lập kế hoạch rollback/roll-forward liên dịch vụ trên Kubernetes hoặc cloud.

## 1. Vì sao hệ thống nhiều dịch vụ cần phối hợp deployment?

Một nghiệp vụ người dùng thường đi qua nhiều service:

~~~text
Web / Mobile
    |
    v
API Gateway
    |
    v
Checkout Service
    |              \
    v               v
Pricing Service   Inventory Service
    |               |
    +-------+-------+
            |
            v
        Order DB
            |
            v
       Event Broker
            |
      +-----+------+
      |            |
      v            v
 Payment       Notification
 Service       Service
~~~

Một thay đổi tại Checkout có thể cần API mới từ Pricing, field mới trong Order DB và event mới cho Notification. Mỗi service có thể có đội sở hữu, lịch release và cách triển khai khác nhau. Không thể giả định toàn bộ thành phần được nâng cấp đồng thời.

Các nguyên nhân phổ biến gây lỗi liên dịch vụ:

- Consumer mới gọi API mà provider chưa hỗ trợ.
- Producer phát event schema mới nhưng consumer cũ không parse được.
- Service mới ghi database field mà service cũ không hiểu.
- Một migration xóa field trong khi một service vẫn đọc field đó.
- Feature flag bật ở service A nhưng service B chưa được triển khai tương thích.
- Một region đã chuyển version mới, region khác vẫn dùng version cũ.
- Autoscaling một service làm shared dependency quá tải.
- Rollback một service đơn lẻ khiến workflow quay lại trạng thái version skew không tương thích.

Vì vậy, cần phối hợp theo dependency và compatibility, không chỉ theo danh sách service.

## 2. Xây dependency graph trước khi lập release plan

Dependency graph mô tả service nào gọi, đọc, ghi hoặc phát dữ liệu cho service nào. Cần phân biệt các loại phụ thuộc vì chúng tạo ra thứ tự triển khai khác nhau.

### Các loại dependency

| Loại | Ví dụ | Điều cần kiểm tra khi deploy |
| --- | --- | --- |
| Synchronous API | Checkout gọi Pricing | API contract, timeout, retry, auth và version compatibility |
| Database/shared schema | Order và Reporting đọc cùng schema | Migration order, read/write compatibility và rollback |
| Event producer/consumer | Order phát OrderCreated | Schema evolution, ordering, replay và consumer support |
| Queue/job | Checkout enqueue fulfillment job | Payload compatibility, idempotency và retry |
| Cache/shared state | Nhiều service dùng Redis | Key format, TTL, invalidation và namespace |
| Identity/security | Nhiều service xác minh token | Issuer, audience, signing key và claim compatibility |
| Infrastructure | Nhiều service dùng gateway/mesh | Route, certificate, quota, policy và capacity |

### Ví dụ dependency graph

~~~text
                  API Gateway
                       |
                       v
                 Checkout API
                  /        \
                 v          v
             Pricing     Inventory
                 \          /
                  \        /
                   v      v
                   Order DB
                       |
                       v
                  Event Broker
                  /          \
                 v            v
             Payment      Notification
~~~

Nếu một service vừa là provider vừa là consumer, cần xác định cả chiều vào và chiều ra. Ví dụ Checkout gọi Pricing nhưng cũng phát OrderSubmitted cho Payment. Thay đổi contract của Checkout có thể yêu cầu phối hợp với cả Pricing và Payment.

### Dependency graph cần lưu những gì?

Mỗi edge nên ghi:

- Provider và consumer.
- Giao thức: HTTP/gRPC, SQL, event, queue hoặc cache.
- Contract/schema version hiện tại.
- Tương thích backward/forward đã được kiểm chứng tới đâu.
- Criticality và business flow liên quan.
- Owner của hai đầu.
- Timeout, retry và failure behavior.
- Region, shard hoặc tenant scope.
- Test/monitoring evidence.

Không chỉ dựa vào sơ đồ kiến trúc tĩnh. Dùng service catalog, tracing, API gateway logs, event registry và repository references để xác minh dependency thực tế. Dynamic dependency có thể thay đổi theo feature flag hoặc tenant routing.

## 3. Phân biệt provider-first và consumer-first

Thứ tự triển khai phụ thuộc vào thay đổi nằm ở provider hay consumer.

### Khi provider mở rộng API

Nếu provider thêm endpoint/field mà không phá contract cũ:

1. Deploy provider hỗ trợ cả contract cũ và mới.
2. Xác minh provider mới vẫn phục vụ consumer cũ.
3. Deploy consumer bắt đầu sử dụng capability mới.
4. Quan sát consumer/provider metrics.
5. Chỉ loại bỏ contract cũ khi không còn consumer sử dụng và hết compatibility window.

Đây thường là cách an toàn cho thay đổi additive.

### Khi consumer cần capability mới

Consumer không nên được deploy để gọi một capability chưa tồn tại ở provider. Provider cần hỗ trợ capability trước, hoặc consumer phải có feature flag để chỉ bật sau khi provider sẵn sàng.

### Khi thay đổi breaking

Không thể chỉ đổi thứ tự deploy để giải quyết breaking change. Cần một giai đoạn tương thích:

- Provider hỗ trợ cả v1 và v2.
- Consumer chuyển dần từ v1 sang v2.
- Telemetry xác nhận không còn traffic v1.
- Sau compatibility window mới loại v1.

Nếu không thể duy trì hai contract cùng lúc, cần một migration/cutover có downtime hoặc maintenance window được phê duyệt.

### Ma trận thứ tự triển khai

| Thay đổi | Thứ tự khuyến nghị | Điều kiện trước khi bước tiếp |
| --- | --- | --- |
| Provider thêm field tùy chọn | Provider → Consumer | Consumer cũ vẫn hoạt động |
| Provider thêm endpoint mới | Provider → Consumer bật feature | Endpoint health/auth/quota đạt |
| Consumer đổi sang API mới | Provider hỗ trợ API mới → Consumer | Contract test và fallback sẵn sàng |
| Producer phát event schema mới | Consumer đọc được schema mới → Producer đổi format | Consumer cũ và mới đều được hỗ trợ trong overlap |
| Database thêm cột | Expand schema → App mới → Backfill → Contract sau cùng | App cũ/mới đọc ghi tương thích |
| Xóa API/field cũ | Chuyển hết consumer → xác minh usage zero → remove | Không còn caller trong window đã định nghĩa |
| Thay token claim/key | Verifier hỗ trợ key/claim mới → issuer chuyển → retire key cũ | Rotation window và token lifetime đã tính |

## 4. Thiết kế compatibility window

Compatibility window là khoảng thời gian các phiên bản hoặc contract khác nhau cùng tồn tại. Nó có thể dài hơn thời gian deploy vì queue, cache, session và client cũ còn tồn tại.

Ví dụ một API:

~~~text
Time -------------------------------------------------------->

Provider:   v1 + v2 supported ---------------------- retire v1
Consumer A: v1 -------- deploy -------- v2
Consumer B: v1 ---------------- deploy -------- v2
Mobile:     old clients -------------------------- expire
Queue:      old events ---------------------------- drain
~~~

Trong window, provider cần tiếp tục hỗ trợ những consumer chưa nâng cấp. Không retire API v1 chỉ vì service nội bộ đã chạy v2 nếu mobile client hoặc đối tác vẫn gọi v1.

### Xác định độ dài window

Tính tới:

- Thời gian rollout toàn bộ service và region.
- Thời gian rollback window.
- TTL cache/session/token.
- Queue retention và oldest message age.
- Consumer offline hoặc chạy theo lịch.
- Mobile/web client update cadence.
- Partner integration release cycle.
- Data backfill và reconciliation.
- Contract deprecation notice nếu có.

Compatibility window nên có owner, ngày bắt đầu, điều kiện kết thúc và metric chứng minh có thể retire contract cũ.

## 5. Expand–migrate–contract cho database dùng chung

Database migration là điểm dễ gây lỗi khi nhiều service cùng đọc/ghi schema. Không nên triển khai thay đổi phá hủy trong cùng bước với code mới nếu service cũ còn hoạt động.

### Quy trình

1. **Expand:** thêm cột/bảng/index mới theo cách không làm code cũ lỗi.
2. **Deploy compatible code:** code mới có thể đọc/ghi schema cũ và mới theo kế hoạch.
3. **Migrate/backfill:** chuyển dữ liệu có checkpoint, rate limit và reconciliation.
4. **Switch reads/writes:** chuyển service sang field/format mới.
5. **Observe:** xác minh không còn read/write vào cấu trúc cũ.
6. **Contract:** chỉ xóa field/bảng cũ khi hết compatibility và rollback window.

### Ví dụ đổi customer_name sang display_name

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

Sau khi expand:

- Code cũ tiếp tục đọc/ghi customer_name.
- Code tương thích mới có thể đọc cả hai, ưu tiên display_name nếu có.
- Backfill display_name từ customer_name theo batch.
- Chuyển writer sang field mới và quan sát.
- Sau khi mọi consumer cũ đã dừng, mới cân nhắc xóa customer_name.

Không xóa field cũ ngay sau khi deploy một service mới. Một reporting job chạy hàng đêm có thể vẫn đọc field cũ sau vài giờ.

### Dual-write cần thận trọng

Ghi cả hai field giúp giữ tương thích nhưng có thể tạo inconsistency nếu một write thành công và write còn lại thất bại. Ưu tiên transaction trong cùng database, trigger/CDC có kiểm soát hoặc migration state machine. Định nghĩa nguồn dữ liệu chuẩn và reconciliation.

## 6. Event và queue compatibility giữa producer/consumer

Producer và consumer thường deploy độc lập. Message có thể tồn tại lâu hơn release, được retry hoặc replay từ DLQ. Vì vậy, consumer mới phải đọc được event cũ trong thời gian cần thiết; producer mới phải phát event mà consumer đang chạy có thể hiểu.

### Thứ tự an toàn

1. Mở rộng consumer để đọc schema cũ và mới.
2. Deploy consumer mới và xác minh event cũ vẫn xử lý được.
3. Chuyển producer phát schema mới.
4. Theo dõi parse error, retry, lag và DLQ.
5. Chờ message cũ được xử lý hoặc có replay plan.
6. Chỉ retire schema cũ khi queue/stream/DLQ không còn event cần hỗ trợ.

### Schema evolution

- Thêm field tùy chọn trước khi yêu cầu field đó.
- Dùng default hợp lý cho consumer cũ.
- Không đổi nghĩa field hiện hữu mà không version hóa.
- Consumer bỏ qua field chưa biết nếu contract cho phép.
- Giữ event ID ổn định để idempotency.
- Duy trì ordering và partition key.
- Ghi producer/schema version vào metadata.

### Poison message và replay

Nếu event mới không tương thích với consumer cũ, message có thể retry rồi vào DLQ. Trước khi replay, kiểm tra side effect đã xảy ra chưa. Replay bằng consumer version có schema support và idempotency; không gửi lại toàn bộ event mù quáng.

## 7. API compatibility giữa service và client

API contract cần quản lý cả provider, consumer nội bộ và client bên ngoài.

Các thay đổi thường an toàn hơn:

- Thêm endpoint mới.
- Thêm field response tùy chọn.
- Thêm query parameter có default tương thích.
- Mở rộng enum nếu consumer xử lý unknown value.

Các thay đổi rủi ro:

- Xóa/đổi tên field.
- Đổi kiểu dữ liệu.
- Thay semantics hoặc đơn vị của field.
- Đổi auth scope hoặc token claim.
- Thay status code/error behavior.
- Giảm timeout hoặc giới hạn payload.

### Contract test

Consumer-driven contract test xác minh provider đáp ứng các kỳ vọng của consumer. Provider contract test giúp phát hiện breaking change trước promotion.

Một release gate có thể yêu cầu:

- Contract test của tất cả consumer đã đăng ký.
- Test backward compatibility với version trước.
- Test unknown/optional fields.
- Test error semantics và timeout.
- Test auth/scope/tenant context.
- Test payload size và rate limit.

Không chỉ kiểm tra schema syntactically; cần kiểm tra behavior và semantics. Ví dụ field amount vẫn là number nhưng đổi từ đơn vị đồng sang đơn vị xu vẫn là breaking change.

## 8. Chọn chiến lược triển khai riêng cho từng service

Không nhất thiết mọi service trong một business flow phải dùng cùng deployment strategy. Chọn theo criticality, statefulness, traffic, dependency và khả năng rollback.

| Loại service | Strategy có thể phù hợp | Lý do và điều kiện |
| --- | --- | --- |
| Stateless API gateway | Rolling Update hoặc Blue-Green | Cần availability cao và route có thể chuyển có kiểm soát |
| Pricing API | Canary | Dễ đo latency/price correctness theo route và cohort |
| Inventory writer | Rolling Update có compatibility gate | Cần tránh ghi trùng và giữ consistency |
| Payment service | Canary/Blue-Green với gate nghiêm ngặt | Side effect tài chính, cần idempotency và reconciliation |
| Notification worker | Rolling Update hoặc consumer cohort | Cần schema compatibility, retry và tránh gửi trùng |
| Batch job | Recreate có maintenance hoặc versioned job | Có thể cần một writer duy nhất và checkpoint |
| Stateful service | Rolling/Blue-Green theo state migration plan | Cần session/data compatibility và drain |
| Internal low-risk tool | Recreate | Có thể chấp nhận maintenance window |

Đây là gợi ý, không phải quy tắc cứng. Một service stateless nhưng có side effect không idempotent vẫn có rủi ro cao; một stateful service có externalized state tốt có thể hỗ trợ Rolling Update.

### Phân bổ strategy theo service

Ví dụ:

- API Gateway dùng Rolling Update với maxUnavailable thấp.
- Pricing dùng Canary theo region và route.
- Inventory dùng Rolling Update sau khi contract/schema tương thích.
- Payment dùng Blue-Green với smoke test sandbox và business gate.
- Notification worker dùng consumer rollout có kiểm soát concurrency và DLQ.

Release coordinator theo dõi các gate liên dịch vụ nhưng không buộc mọi service chuyển version cùng lúc.

## 9. Phối hợp release theo dependency graph

Một release nhiều service nên có các phase:

### Phase 1 — Prepare

- Freeze dependency graph và contract changes.
- Xác định owner, release ID và risk tier.
- Chạy contract test, integration test và data migration review.
- Kiểm tra capacity của shared dependencies.
- Chuẩn bị dashboard, rollback và feature flag.

### Phase 2 — Expand compatibility

- Mở rộng API provider.
- Mở rộng consumer để đọc event/schema mới.
- Expand database schema.
- Deploy compatible versions mà chưa bật behavior mới.

### Phase 3 — Enable capability

- Bật feature flag theo cohort.
- Chuyển producer phát event mới.
- Chuyển consumer gọi API mới.
- Tăng traffic theo từng bước và gate.

### Phase 4 — Observe and promote

- Đánh giá end-to-end business flow.
- Kiểm tra error/latency theo từng service/version/region.
- Kiểm tra queue lag, retry, data correctness và dependency capacity.
- Promote hoặc pause/rollback theo evidence.

### Phase 5 — Contract and cleanup

- Xác nhận không còn consumer cũ.
- Drain queue/session/cache compatibility window.
- Xóa API/schema cũ trong release riêng.
- Thu hồi feature flag/temporary adapter.
- Đóng rollback window và lưu evidence.

Không gộp contract cleanup vào cùng release với bước chuyển traffic nếu vẫn còn khả năng cần rollback về version cũ.

## 10. Orchestration và choreography

Có hai cách tổ chức phối hợp:

### Orchestration

Một release coordinator hoặc pipeline điều phối các bước theo dependency graph:

- Kiểm tra precondition.
- Gọi pipeline của từng service.
- Chờ health/contract gate.
- Mở bước tiếp theo.
- Pause hoặc chạy recovery khi gate fail.

Ưu điểm là nhìn được toàn bộ workflow và trạng thái. Nhược điểm là coordinator có thể trở thành điểm phức tạp hoặc bottleneck nếu ôm quá nhiều logic.

### Choreography

Các service/pipeline phát event trạng thái và service khác phản ứng theo contract:

- Provider publish CapabilityReady.
- Consumer deploy khi điều kiện đạt.
- Release controller quan sát các event và tổng hợp trạng thái.

Ưu điểm là các team tự chủ hơn. Nhược điểm là khó tái dựng thứ tự và trạng thái toàn cục nếu event thiếu correlation ID, schema hoặc owner.

### Kết hợp

Có thể dùng orchestrator cho các gate quan trọng và choreography cho thông báo/trạng thái giữa team. Dù chọn cách nào, cần:

- Release ID chung.
- Dependency graph có version.
- State machine và timeout.
- Retry/idempotency cho pipeline action.
- Audit trail.
- Pause/cancel semantics.
- Manual intervention path.

## 11. State machine cho một release nhiều service

Một release coordinator có thể quản lý trạng thái:

~~~text
PLANNED
   |
   v
VALIDATED
   |
   v
COMPATIBILITY_EXPANDED
   |
   v
CANDIDATE_DEPLOYED
   |
   v
INTEGRATION_VERIFIED
   |
   v
TRAFFIC_PROMOTION
   |
   v
SOAKING
   |
   +-------> ROLLBACK / ROLL_FORWARD
   |
   v
PROMOTED
   |
   v
CONTRACT_CLEANUP
   |
   v
CLOSED
~~~

Mỗi transition cần:

- Precondition.
- Actor/automation identity.
- Timeout/deadline.
- Evidence.
- Retry behavior.
- Failure state.
- Recovery action.
- Owner.

Nếu một service không đạt gate, coordinator cần biết các service nào đã được deploy và những contract nào đã được mở rộng. Không thể giả định rollback toàn bộ theo thứ tự ngược sẽ luôn an toàn vì database/event side effect có thể không đảo được.

## 12. Release train và deploy độc lập

Release train nhóm nhiều thay đổi theo một lịch phát hành định kỳ. Nó hữu ích khi cần phối hợp các thay đổi phụ thuộc chặt hoặc có cửa sổ kiểm thử tích hợp. Tuy nhiên, release train không nên biến mọi service thành một monolith deploy.

Deploy độc lập phù hợp khi:

- Contract tương thích ngược/tiến.
- Feature mới có thể bật bằng flag sau khi các dependency sẵn sàng.
- Mỗi service có test và telemetry đủ độc lập.
- Rollback/roll-forward của từng service có thể quản lý.

Release train phù hợp khi:

- Thay đổi breaking cần coordinated cutover.
- Có data migration liên quan nhiều service.
- Thay đổi protocol/identity cần đồng bộ.
- Tích hợp cần một cửa sổ end-to-end.

Có thể phát hành artifact độc lập nhưng dùng một release campaign chung để điều phối compatibility. Đây thường là cân bằng giữa tự chủ team và an toàn liên dịch vụ.

## 13. Traffic management ở cấp hệ thống

Canary của một service không nhất thiết là Canary của toàn bộ workflow. Nếu Checkout v2 gọi Pricing v1 và Inventory v2, một request có thể đi qua nhiều tổ hợp version.

### Version matrix

| Checkout | Pricing | Inventory | Kết quả cần xác minh |
| --- | --- | --- | --- |
| v1 | v1 | v1 | Baseline hiện tại |
| v2 | v1 | v1 | Consumer mới có tương thích provider cũ? |
| v2 | v2 | v1 | Pricing contract mới có tương thích Inventory/Checkout? |
| v2 | v2 | v2 | Workflow đầy đủ sau promotion |
| v1 | v2 | v1 | Provider mới có backward compatible với consumer cũ? |

Không phải lúc nào cũng cần test mọi tổ hợp. Dùng dependency graph và compatibility contract để chọn các tổ hợp có thể tồn tại trong rollout/rollback window.

### Canary cohort theo business flow

Nếu có thể, chọn cohort theo end-to-end request hoặc tenant segment để các bước của một workflow đi qua phiên bản tương thích. Tuy nhiên, tránh ép tất cả service vào cùng version nếu chúng không có shared release lifecycle.

Gắn trace với release IDs của các service tham gia để xác định tổ hợp version thực tế. Theo dõi business success rate theo workflow, không chỉ health từng service.

## 14. Capacity và shared dependency khi nhiều service cùng rollout

Nhiều service scale-up cùng lúc có thể gây thundering herd lên:

- Cluster/node pool.
- Container registry.
- Database.
- Redis/cache.
- Message broker.
- External API quota.
- Network/NAT/load balancer.

### Lập capacity budget tổng

Với mỗi service, tính:

- Desired replicas.
- Surge/overlap replicas.
- Startup/warm-up concurrency.
- Connection pool per instance.
- Request/queue rate.
- Shared dependency consumption.

Tổng connection database:

\[
C_{db,total} = \sum_{s=1}^{n} (N_s \times P_s) + C_{other}
\]

Trong đó \(N_s\) là số instance có thể chạy đồng thời của service s và \(P_s\) là pool size tối đa mỗi instance.

### Tránh rollout đồng loạt

- Stagger rollout theo dependency layer.
- Giới hạn concurrent deployment campaigns.
- Giới hạn image pulls và warm-up.
- Pre-scale node pool trước release.
- Tính tổng connection/queue/API budget.
- Đặt autoscaling cap và quota theo môi trường.
- Không tăng traffic đồng thời ở nhiều service nếu chưa biết tác động tổng.

Một service candidate có thể hoạt động tốt riêng lẻ nhưng làm shared database quá tải khi nhiều candidate khác cũng warm-up cùng lúc.

## 15. Observability xuyên suốt nhiều dịch vụ

Dashboard theo service là cần thiết nhưng chưa đủ. Cần có view end-to-end theo business workflow và release campaign.

### Các chiều telemetry

- Release campaign ID.
- Service name và service version.
- Config/feature flag revision.
- Region/zone.
- Route/operation.
- Dependency name/version.
- Tenant cohort đã được phê duyệt.
- Trace/correlation ID.
- Business operation ID.

### Tín hiệu cần theo dõi

| Nhóm | Metric/tín hiệu |
| --- | --- |
| Service health | Error rate, p95/p99, saturation, readiness |
| Dependency | Call latency, timeout, retry, circuit breaker |
| Workflow | End-to-end completion, state transition và business failure |
| Messaging | Queue lag, oldest age, retry, DLQ và schema errors |
| Data | Migration progress, replication lag, reconciliation mismatch |
| Routing | Version mix, traffic share, region/tenant cohort |
| Capacity | Desired/Ready replicas, connection pool, quota |
| Security | Auth failure, permission drift, certificate/key status |

### Trace theo release campaign

Một trace có thể ghi service versions khác nhau:

~~~text
Trace: checkout-flow-901
  API Gateway v8
    Checkout v5
      Pricing v3
      Inventory v4
      Order v6
        Event Broker
          Payment Consumer v2
          Notification Consumer v7
~~~

Khi business flow lỗi, biết chính xác tổ hợp version giúp khoanh vùng nhanh hơn so với xem riêng từng deployment dashboard.

Không đưa raw customer data hoặc secret vào trace attributes. Dùng correlation reference và access control phù hợp.

## 16. Quality gate ở cấp service và cấp workflow

Hai lớp gate cần cùng tồn tại:

### Service-level gate

- Unit/integration/contract test pass.
- Readiness và health đạt.
- Error/latency/capacity trong ngưỡng.
- Security/policy gate pass.
- Artifact/config đúng release.

### Workflow-level gate

- End-to-end business journey hoàn tất.
- Cross-service state nhất quán.
- Event/queue không backlog bất thường.
- Không duplicate side effect.
- Data reconciliation đạt.
- Region/tenant cohort trọng yếu không bị regression.

Một service có thể pass health check nhưng workflow vẫn lỗi vì contract hoặc business state. Không promote toàn bộ campaign chỉ dựa vào HTTP 200 của từng service.

### Promotion decision

| Kết quả | Hành động |
| --- | --- |
| Tất cả service và workflow gate pass | Cho phép bước tiếp theo |
| Một service thiếu capacity, code vẫn khỏe | Pause traffic và scale/pre-warm |
| Contract test fail | Dừng rollout dependency liên quan, sửa contract |
| Workflow business failure | Giữ traffic, khoanh vùng service/state |
| Data mismatch | Ngừng promotion, bảo vệ write path và reconciliation |
| Security gate fail | Chặn promotion theo policy |
| Shared dependency saturation | Giãn rollout, giới hạn concurrency hoặc giảm tải |

## 17. Rollback liên dịch vụ: không phải lúc nào cũng đảo ngược theo thứ tự

Rollback một service có thể làm service khác lỗi nếu contract hoặc state đã thay đổi.

Ví dụ:

1. Payment v2 phát event PaymentAuthorizedV2.
2. Order v2 đã lưu field mới.
3. Notification v2 đọc event mới.
4. Rollback Order về v1 nhưng v1 không hiểu field/event mới.

Chuyển image về version cũ không tự đảo dữ liệu, event hoặc side effect. Cần đánh giá compatibility và state trước khi rollback.

### Recovery options

- **Traffic rollback:** route request về version cũ nếu state tương thích.
- **Config rollback:** khôi phục config/feature flag revision.
- **Roll-forward:** phát bản sửa tương thích khi schema/state không thể đảo.
- **Adapter:** chuyển đổi contract/event cho version cũ.
- **Compensation:** xử lý side effect nghiệp vụ đã xảy ra.
- **Data repair:** sửa dữ liệu theo runbook có checkpoint và audit.
- **Pause/containment:** dừng consumer/traffic để tránh tạo thêm sai lệch.

### Thứ tự rollback cần xét

- Service nào đang gọi service nào?
- Consumer nào đã nhận event schema mới?
- Database field nào đã được ghi?
- Queue nào còn message mới?
- Cache/session nào đã thay format?
- Side effect nào không thể đảo?
- Có thể giữ provider mới chạy backward-compatible trong khi rollback consumer không?

Đôi khi phương án an toàn là giữ provider mới hỗ trợ cả hai contract, rollback consumer về behavior cũ, sau đó sửa provider trong release tiếp theo. Không nhất thiết rollback mọi service cùng lúc.

## 18. Feature flag để tách deploy khỏi release behavior

Feature flag cho phép deploy code trước rồi bật behavior sau khi dependency sẵn sàng.

Ví dụ:

1. Deploy Pricing API hỗ trợ endpoint v2 nhưng chưa có consumer gọi.
2. Deploy Checkout có code gọi endpoint v2 nhưng flag đang off.
3. Xác minh cả hai version hoạt động.
4. Bật flag cho internal tenant.
5. Mở dần cohort và theo dõi.
6. Khi ổn định, bật rộng hơn.
7. Sau compatibility window, retire endpoint cũ và xóa flag.

### Quản lý flag

- Có owner.
- Có purpose và release reference.
- Có cohort/region scope.
- Có default safe value.
- Có audit event khi thay đổi.
- Có expiry/removal date.
- Không dùng flag để thay thế authorization.
- Không để flag tạo quá nhiều tổ hợp version chưa được kiểm thử.

Feature flag có thể trở thành technical debt. Đưa việc xóa flag vào release cleanup và lưu evidence.

## 19. Rollout theo region và tenant

Hệ thống phân vùng có thể triển khai theo region hoặc tenant cohort để giới hạn blast radius. Nhưng phải hiểu data residency, replication và routing semantics.

### Region-by-region

1. Chọn region ít rủi ro hoặc staging-like nhưng có traffic đại diện.
2. Xác minh capacity và dependency local.
3. Deploy provider/consumer compatible.
4. Chạy business journey và kiểm tra replication.
5. Promote region tiếp theo.
6. Giữ region ổn định làm đối chứng nếu kiến trúc cho phép.

Không dùng region ít traffic để kết luận hiệu năng cho region peak load nếu traffic mix khác nhau.

### Tenant cohort

- Chọn tenant nội bộ hoặc test tenant trước.
- Sau đó chọn cohort nhỏ có dữ liệu và traffic đại diện.
- Đảm bảo routing giữ workflow nhất quán.
- Theo dõi tenant-specific business SLI.
- Có phương án chuyển tenant về behavior cũ.

Không để một tenant có data schema hoặc feature flag khác biệt mà không ghi nhận; đó có thể là nguồn lỗi chỉ xuất hiện ở một cohort.

## 20. Ví dụ phối hợp release cho Checkout workflow

**Bối cảnh:** Hệ thống gồm Checkout, Pricing, Inventory, Order, Payment và Notification. Release mới bổ sung trường delivery_window, cập nhật cách tính giá và phát event OrderSubmitted v2.

### Dependency và thay đổi

| Service | Thay đổi | Dependency cần phối hợp |
| --- | --- | --- |
| Pricing | Thêm endpoint quote v2 | Checkout |
| Inventory | Trả reservation token | Checkout, Order |
| Order | Thêm delivery_window và event v2 | Checkout, Payment, Notification |
| Payment | Đọc OrderSubmitted v2 | Order |
| Notification | Hiển thị delivery window | Order |
| Checkout | Gọi Pricing v2, Inventory reservation v2 | Pricing, Inventory, Order |

### Kế hoạch theo phase

**Phase A — Contract expansion**

1. Expand Order DB bằng field delivery_window nullable.
2. Deploy Order consumer/provider có thể đọc schema cũ và mới.
3. Deploy Payment và Notification đọc được OrderSubmitted v1/v2.
4. Deploy Pricing hỗ trợ quote v1/v2.
5. Deploy Inventory hỗ trợ reservation token nhưng chưa bắt buộc consumer dùng.

**Phase B — Compatible application**

1. Deploy Checkout code có thể gọi Pricing/Inventory v2 nhưng feature flag off.
2. Deploy Order code có thể ghi delivery_window khi được cung cấp.
3. Chạy contract và end-to-end test trên tổ hợp version đang tồn tại.
4. Kiểm tra queue consumer, retry, idempotency và DLQ.

**Phase C — Enable behavior**

1. Bật feature flag cho internal tenant.
2. Xác minh quote, reservation, order, payment và notification.
3. Mở 5% tenant cohort.
4. Theo dõi business completion, duplicate payment, reservation expiry và queue lag.
5. Tăng cohort theo gate.

**Phase D — Promote và cleanup**

1. Mở rộng feature cho các tenant/region còn lại.
2. Backfill delivery_window và đối soát.
3. Xác minh không còn consumer/producer v1 trong compatibility window.
4. Retire API/event v1 trong release riêng.
5. Contract database field cũ nếu có.
6. Xóa feature flag và đóng campaign.

### Điều kiện rollback

- Nếu Pricing v2 lỗi, tắt flag để Checkout quay về quote v1.
- Nếu Payment consumer v2 lỗi nhưng event v2 đã phát, giữ adapter/consumer tương thích và xử lý queue trước khi rollback Order.
- Nếu Order DB đã có dữ liệu mới, bảo đảm code cũ bỏ qua field mới hoặc đọc được default.
- Nếu payment side effect không rõ kết quả, reconciliation trước replay.
- Nếu một region lỗi, pause region promotion và xác minh replication/routing trước failover.

## 21. Thực hành: lập deployment campaign nhiều dịch vụ

### Phần A — Vẽ dependency graph

1. Liệt kê service, database, queue, event và external API.
2. Ghi provider/consumer và owner.
3. Gắn contract/schema version.
4. Xác định synchronous và asynchronous dependency.
5. Đánh dấu critical business flow và data boundary.

### Phần B — Xác định compatibility

1. Liệt kê breaking/additive changes.
2. Tạo version compatibility matrix.
3. Chọn thứ tự provider/consumer.
4. Xây expand–migrate–contract cho database.
5. Xác định event retention/DLQ replay support.
6. Xác định feature flag và compatibility window.

### Phần C — Chọn strategy theo service

1. Chọn Recreate/Rolling/Blue-Green/Canary theo state, risk và SLO.
2. Đặt capacity, traffic và health gate riêng.
3. Xác định service nào cần canary cohort.
4. Kiểm tra shared dependency khi nhiều service rollout.
5. Lập release coordinator state machine.

### Phần D — Thực hiện và recovery

1. Deploy compatible provider/consumer.
2. Chạy end-to-end test trên tổ hợp version.
3. Bật feature theo cohort.
4. Theo dõi service-level và workflow-level metrics.
5. Mô phỏng một dependency fail.
6. Pause/rollback/roll-forward theo compatibility và data state.
7. Đối soát dữ liệu và đóng compatibility window.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Dependency graph | Service, provider/consumer, protocol và owner |
| Contract | API/event/schema versions và compatibility matrix |
| Release campaign | Campaign ID, phase, dependency order và timeline |
| Strategy | Strategy theo service và lý do lựa chọn |
| Capacity | Replicas/instances, surge, shared dependency budget |
| Gates | Contract, health, SLO, business và data gate |
| Traffic | Region/tenant cohort, weight và observed share |
| Compatibility | API/schema/event/session window và deprecation |
| Recovery | Rollback/roll-forward/adapter/compensation plan |
| Data | Migration, backfill, reconciliation và side effects |
| Observability | Trace version matrix, queue lag, business SLI |
| Closure | Cleanup, flag removal, contract retirement và owner |

## 22. Những lỗi phối hợp thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Deploy consumer trước provider | Consumer gọi API chưa tồn tại | Provider mở rộng capability trước |
| Producer phát event mới trước consumer | Message parse fail và vào DLQ | Consumer hỗ trợ schema mới trước producer |
| Xóa database field ngay sau deploy | Service/job cũ lỗi | Expand–migrate–contract |
| Giả định mọi service cùng version | Version skew gây lỗi workflow | Compatibility matrix và trace version |
| Rollback toàn bộ theo thứ tự ngược | State/event không thể đảo | Kiểm tra state và chọn recovery theo service |
| Chỉ test từng service riêng | End-to-end contract lỗi | Workflow-level integration gate |
| Canary chỉ đo service metric | Business flow lỗi không được phát hiện | Business SLI và data reconciliation |
| Nhiều service warm-up đồng thời | Shared DB/cache/broker quá tải | Stagger rollout và capacity budget |
| Feature flag không có owner/expiry | Tích lũy behavior path chưa kiểm thử | Flag lifecycle và cleanup |
| Retire API theo lịch deploy nội bộ | Mobile/partner/queue còn consumer cũ | Usage telemetry và compatibility window |
| Release coordinator thiếu timeout/state | Pipeline treo hoặc chạy bước sai | State machine, deadline và recovery action |
| Không gắn release campaign ID | Khó nối event giữa nhiều pipeline | Correlation ID chung và audit trail |

## 23. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Xây dependency graph cho hệ thống nhiều service.
2. Phân biệt synchronous, database, event, queue, cache và infrastructure dependency.
3. Xác định provider/consumer và thứ tự rollout phù hợp.
4. Thiết kế compatibility window cho API, event, schema, token và client.
5. Áp dụng expand–migrate–contract cho database.
6. Duy trì producer/consumer compatibility khi event được retry hoặc replay.
7. Chọn deployment strategy riêng cho từng service theo risk/state/SLO.
8. Điều phối release bằng orchestrator, choreography hoặc mô hình kết hợp.
9. Đặt service-level và workflow-level quality gate.
10. Phối hợp traffic ramp, capacity và shared dependency.
11. Quan sát version matrix, business flow và data correctness.
12. Chọn rollback, roll-forward, adapter, compensation hoặc containment theo state.
13. Quản lý feature flag, region/tenant cohort và deprecation.
14. Lập deployment campaign có evidence và cleanup criteria.

Trong hệ thống nhiều dịch vụ, an toàn triển khai đến từ hợp đồng tương thích và thứ tự chuyển đổi có chủ đích. Mỗi service có thể dùng strategy khác nhau, miễn là các phiên bản có thể cùng tồn tại trong compatibility window và workflow end-to-end được kiểm tra. Khi dependency graph, release campaign, capacity, health/business gate và recovery plan được liên kết bằng một release ID, nhóm có thể triển khai độc lập mà vẫn kiểm soát được tác động liên dịch vụ.
