# Thời gian startup, readiness và thời điểm tiếp nhận lưu lượng

*Chương: Tiến trình và khởi động lại*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần xác minh một service có thể khởi động lại, phục hồi trạng thái cần thiết và chỉ tiếp nhận lưu lượng khi đã đủ điều kiện phục vụ an toàn. Một process có thể đã chạy nhưng chưa thể xử lý request đúng: cấu hình chưa được nạp, secret chưa sẵn sàng, connection pool chưa tạo được kết nối, database chưa phục hồi, cache còn lạnh, consumer chưa khôi phục checkpoint hoặc dữ liệu trong bộ nhớ chưa nhất quán với nguồn bền vững.

Vì vậy, cần phân biệt **thời gian startup**, **readiness** và **thời điểm tiếp nhận lưu lượng**. Startup mô tả quá trình từ lúc process được tạo đến khi hoàn tất các bước khởi tạo cần thiết. Readiness là tín hiệu cho biết instance có thể nhận một loại traffic cụ thể theo policy. Thời điểm tiếp nhận traffic là lúc load balancer, gateway, service discovery hoặc broker thực sự bắt đầu gửi công việc đến instance. Ba mốc này liên quan nhưng không đồng nhất.

Khi process restart, bài kiểm thử còn phải xác minh trạng thái còn lại và tính nhất quán: checkpoint, lease, lock, message offset, transaction đang xử lý, cache, local file và dữ liệu đã commit được khôi phục theo đúng semantics. Một instance không nên báo ready chỉ vì process sống hoặc port đã mở. Nó cần chứng minh rằng các điều kiện phục vụ quan trọng đã đạt và có thể chịu tải được mở vào.

Bài học này hướng dẫn cách đo startup, thiết kế readiness gate, điều phối dependency, khôi phục trạng thái sau restart, mở traffic theo từng bước và kiểm thử các tình huống startup chậm, readiness flapping, restart loop và phục hồi không nhất quán.

## 1. Phân biệt startup, readiness và traffic admission

### 1.1. Startup

Startup là chuỗi hoạt động đưa process từ trạng thái chưa chạy đến trạng thái đã hoàn tất các bước khởi tạo bắt buộc. Tùy kiến trúc, chuỗi này có thể gồm:

- Nạp binary, runtime và thư viện.
- Đọc cấu hình và xác minh version.
- Lấy secret, token hoặc certificate.
- Khởi tạo logging, metrics và tracing.
- Thiết lập DNS, network và service discovery.
- Tạo connection pool đến database hoặc broker.
- Kiểm tra schema và compatibility.
- Phục hồi checkpoint hoặc trạng thái bền vững.
- Nạp cache hoặc dữ liệu tham chiếu.
- Đăng ký consumer, scheduler hoặc worker.
- Chạy self-check và business probe.

Không phải bước nào cũng phải hoàn tất trước khi process bắt đầu lắng nghe port. Một số ứng dụng mở management endpoint sớm để hệ thống điều phối quan sát startup; endpoint nghiệp vụ có thể vẫn chưa ready.

### 1.2. Readiness

Readiness là trạng thái cho biết instance có thể nhận công việc trong phạm vi đã xác định. Readiness có thể phụ thuộc vào:

- Cấu hình bắt buộc hợp lệ.
- Identity và credential còn hiệu lực.
- Hard dependency kết nối được.
- Database ở đúng role và có thể thực hiện thao tác cần thiết.
- Schema tương thích với build đang chạy.
- State recovery hoàn tất đến checkpoint yêu cầu.
- Worker pool và connection pool đạt mức tối thiểu.
- Queue/consumer có thể xử lý an toàn.
- Invariant dữ liệu quan trọng được xác minh.
- Instance còn capacity để nhận thêm traffic.

Readiness nên phản ánh khả năng phục vụ thực tế. Một service có thể ready cho health endpoint nhưng chưa ready cho luồng thanh toán; nếu kiến trúc hỗ trợ nhiều traffic class, có thể cần gate riêng cho từng chức năng hoặc chỉ mở route tương ứng khi dependency cần thiết đã đạt.

### 1.3. Traffic admission

Traffic admission là quyết định đưa instance vào tập đích nhận công việc. Nó có thể do load balancer, ingress, gateway, service mesh, scheduler hoặc broker điều khiển.

Một instance có thể đã báo ready nhưng traffic chưa đến vì endpoint chưa được đăng ký, health check của load balancer chưa hoàn tất, DNS hoặc service discovery chưa cập nhật, traffic policy chưa mở, canary/ramp-up chưa đến bước của instance đó hoặc broker chưa assign partition/consumer group chưa rebalance.

Ngược lại, traffic có thể đến quá sớm nếu hệ thống không gắn admission với readiness hoặc health state. Bài kiểm thử phải quan sát cả tín hiệu readiness lẫn thời điểm request thực sự đến.

### 1.4. Các mốc thời gian cần ghi

| Mốc | Ý nghĩa |
|---|---|
| T0 | Process được tạo hoặc container bắt đầu chạy |
| T1 | Runtime và cấu hình tối thiểu được nạp |
| T2 | Hard dependency kết nối thành công |
| T3 | State/checkpoint recovery hoàn tất |
| T4 | Startup checks hoàn tất |
| T5 | Readiness chuyển sang true |
| T6 | Endpoint được đăng ký vào routing/service discovery |
| T7 | Traffic đầu tiên được gửi đến instance |
| T8 | Instance đạt tải mục tiêu và SLI ổn định |

Có thể định nghĩa:
- **startup_duration = T4 - T0**
- **readiness_duration = T5 - T0**
- **admission_delay = T7 - T5**
- **time_to_first_success = thời điểm business probe thành công đầu tiên - T0**
- **time_to_stable_service = T8 - T0**

Định nghĩa chính xác phải thống nhất giữa dashboard, runbook và test. Không so sánh hai con số startup nếu một bên tính đến process running còn bên kia tính đến business probe thành công.

## 2. Vòng đời process và các trạng thái khởi động

### 2.1. State machine cơ bản

Một process có thể được mô hình hóa bằng các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Initializing
    Initializing --> RecoveringState
    RecoveringState --> CheckingDependencies
    CheckingDependencies --> Ready
    CheckingDependencies --> Degraded
    Degraded --> Ready
    Ready --> Serving
    Serving --> Draining
    Draining --> Stopped
    Initializing --> Failed
    RecoveringState --> Failed
    CheckingDependencies --> Failed
    Failed --> Restarting
    Restarting --> Initializing
    Stopped --> [*]
~~~

Đây là mô hình khái niệm. Một runtime cụ thể có thể dùng tên trạng thái khác, nhưng vẫn cần phân biệt process lifecycle, application readiness và traffic routing.

### 2.2. Initialization

Trong giai đoạn initialization, ứng dụng nạp cấu hình và tạo các thành phần nội bộ. Các lỗi thường gặp:

- Config thiếu field hoặc sai version.
- Secret không truy cập được.
- Certificate chain hoặc hostname không hợp lệ.
- Dependency endpoint chưa phân giải được.
- Connection pool tạo quá nhiều connection cùng lúc.
- Schema migration chưa tương thích.
- Thread/worker pool chưa có đủ capacity.
- Local state hoặc file tạm còn sót từ lần chạy trước.

Lỗi cấu hình hoặc dữ liệu không hợp lệ thường là lỗi không thể tự khắc phục bằng retry vô hạn. Cần phân loại lỗi transient và permanent, giới hạn thời gian thử lại và ghi rõ lý do startup thất bại.

### 2.3. State recovery

Sau process restart, ứng dụng có thể cần phục hồi trạng thái từ nguồn bền vững:

- Checkpoint của consumer hoặc batch.
- Message offset và acknowledgement state.
- Lease hoặc leader ownership.
- Transaction đang xử lý hoặc kết quả chưa rõ.
- Local write-ahead log hoặc journal.
- Cache snapshot và version.
- File tạm, upload đang dang dở.
- Job schedule và execution history.
- Idempotency/inbox/outbox record.

Không nên nạp trạng thái cũ một cách mù quáng. Mỗi state cần có version, owner, thời điểm và quy tắc tương thích. Nếu checkpoint không khớp dữ liệu đã commit, service có thể bỏ qua event hoặc xử lý lặp.

### 2.4. Dependency checks

Dependency check nên tập trung vào điều kiện mà instance cần để phục vụ. Một TCP connect thành công chưa chắc chứng minh database có thể đọc/ghi; một DNS lookup thành công chưa chứng minh certificate hợp lệ; broker connection thành công chưa chứng minh consumer có quyền vào group hoặc publish topic.

Có thể chia check thành:
- Connectivity: endpoint và network path có truy cập được không?
- Authentication: identity/credential có hợp lệ không?
- Authorization: principal có đúng quyền cần thiết không?
- Capability: thao tác tối thiểu cần cho service có hoạt động không?
- Consistency: dependency đang ở đúng role, epoch hoặc recovery point không?
- Capacity: dependency và instance có đủ khả năng nhận tải không?

Không biến readiness thành một chuỗi truy vấn nặng liên tục. Dùng probe nhẹ, có timeout và cache ngắn khi phù hợp; các kiểm tra sâu hơn có thể chạy trong recovery validation trước khi mở traffic.

## 3. Startup probe, liveness và readiness

Nhiều nền tảng điều phối cung cấp các loại probe có mục đích khác nhau. Tên gọi và semantics cụ thể tùy nền tảng, nhưng nguyên tắc chung như sau.

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn thành giai đoạn khởi tạo cho phép đánh giá các probe khác chưa? | Có thể tiếp tục chờ trong budget hoặc restart khi vượt ngưỡng |
| Liveness | Process có còn tiến triển và không bị kẹt theo tiêu chí không? | Runtime có thể restart instance |
| Readiness | Instance có thể nhận traffic thuộc phạm vi này không? | Loại instance khỏi traffic, giữ process chạy để phục hồi |

### 3.1. Startup probe

Startup probe hữu ích khi ứng dụng cần thời gian khởi động dài hoặc phải phục hồi state. Nếu liveness bắt đầu kiểm tra quá sớm, runtime có thể restart process liên tục trước khi nó có cơ hội hoàn tất recovery.

Startup probe nên:
- Có timeout và failure budget phù hợp với startup duration đã đo.
- Chỉ đánh dấu thành công khi các bước khởi tạo cần thiết hoàn tất.
- Không phụ thuộc vào một dependency tùy chọn nếu service có thể khởi động ở degraded mode.
- Phân biệt lỗi cấu hình vĩnh viễn với dependency tạm thời.
- Ghi rõ lý do chưa hoàn tất.

Không đặt budget vô hạn. Nếu startup kéo dài hơn ngưỡng, cần cảnh báo hoặc fail có kiểm soát để tránh process treo vô thời hạn.

### 3.2. Liveness probe

Liveness dùng để phát hiện process không còn tiến triển hoặc rơi vào trạng thái cần restart. Nó không nên thất bại chỉ vì một dependency bên ngoài tạm thời chậm, nếu restart process không giúp khắc phục và còn có thể làm tăng tải dependency.

Ví dụ, database tạm ngừng trong 30 giây không nhất thiết có nghĩa process API bị deadlock. Readiness có thể chuyển false trong thời gian đó, trong khi liveness vẫn true để tránh restart storm.

Liveness nên kiểm tra dấu hiệu nội bộ có ý nghĩa như event loop/worker progress, deadlock hoặc trạng thái runtime không thể phục hồi. Tránh probe quá nặng hoặc gọi sâu qua nhiều dependency.

### 3.3. Readiness probe

Readiness nên phản ánh khả năng nhận traffic an toàn. Khi hard dependency mất, instance có thể chuyển not ready và được loại khỏi traffic; process vẫn chạy để retry dependency và phục hồi.

Một readiness check tốt cần:
- Có timeout ngắn và ổn định.
- Không tạo tải đáng kể lên dependency.
- Không bị ảnh hưởng bởi dependency tùy chọn không cần cho luồng hiện tại.
- Chỉ chuyển true sau state recovery và compatibility checks.
- Có hysteresis hoặc threshold để tránh flapping.
- Được kiểm chứng với request thực tế, không chỉ status endpoint.

### 3.4. Probe không thay thế business validation

Một endpoint health/ready trả 200 có thể chỉ chứng minh một số điều kiện kỹ thuật. Nó không tự chứng minh thao tác tạo đơn, ghi dữ liệu hoặc publish event hoạt động đúng.

Kết hợp:
- Probe kỹ thuật nhẹ.
- Synthetic transaction có dữ liệu thử.
- Assertion trên trạng thái dữ liệu.
- Metric SLI và error rate.
- Kiểm tra dependency role và replication position.
- Xác nhận traffic thật sau admission.

## 4. Thiết kế readiness gate theo dependency

### 4.1. Phân loại dependency

Không phải mọi dependency đều phải sẵn sàng trước khi instance nhận mọi loại traffic.

| Loại dependency | Ví dụ | Readiness policy |
|---|---|---|
| Hard dependency | Database chính của luồng ghi | Chưa ready cho luồng ghi nếu không truy cập được |
| Conditional dependency | Payment provider chỉ cần cho thanh toán | Có thể mở luồng đọc, giữ luồng thanh toán ở trạng thái degraded |
| Optional dependency | Search index cho trang tìm kiếm nâng cao | Có thể phục vụ chức năng khác nếu degraded mode được định nghĩa |
| Operational dependency | Metrics/log collector | Cần khả năng quan sát tối thiểu; không nhất thiết chặn mọi request |
| Recovery dependency | Checkpoint store, KMS hoặc backup catalog trong lúc phục hồi | Phải đạt trước khi hoàn tất state recovery |

Readiness có thể được chia theo route hoặc capability. Nếu chỉ có một boolean readiness cho toàn service, chọn policy rõ ràng và tránh đưa dependency không thiết yếu vào gate khiến service mất availability không cần thiết.

### 4.2. Dependency graph và readiness

Ví dụ:

~~~mermaid
flowchart TD
    A["Process created"] --> B["Config and identity loaded"]
    B --> C["Network and DNS ready"]
    C --> D["Database role and schema verified"]
    C --> E["Broker connectivity verified"]
    D --> F["Durable state reconciled"]
    E --> F
    F --> G["Worker and connection pools ready"]
    G --> H["Business self-check"]
    H --> I["Readiness true"]
    I --> J["Endpoint registration"]
    J --> K["Traffic admission"]
    K --> L["Stable SLI"]
~~~

Các nhánh độc lập có thể chạy song song. Tuy nhiên, state reconciliation có thể cần cả database lẫn broker; business self-check phải đợi những bước đó.

### 4.3. Gate cần có timeout và kết quả rõ

Mỗi gate nên định nghĩa:
- Điều kiện đầu vào.
- Probe hoặc thao tác xác minh.
- Timeout.
- Retry policy.
- Ngưỡng thành công.
- Phân loại lỗi.
- Hành động khi thất bại.
- Evidence được lưu.

Ví dụ: database readiness có thể yêu cầu kết nối đúng primary, xác thực thành công và đọc được một record kiểm tra. Không nên chạy migration hoặc ghi dữ liệu nghiệp vụ trong mỗi probe.

### 4.4. Degraded readiness

Một số service có thể hoạt động ở chế độ suy giảm. Ví dụ API đọc dùng database nhưng không gọi search; trang sản phẩm phục vụ cache trong khi search index đang rebuild; consumer dừng nhận message mới nhưng API đọc vẫn hoạt động; payment route bị khóa trong khi checkout không thanh toán vẫn cho phép.

Degraded mode cần được thiết kế và công bố. Không báo ready toàn diện nếu một capability trọng yếu không thể thực hiện. Dùng route-level admission, feature flag hoặc status riêng để điều khiển chính xác.

## 5. Khôi phục trạng thái còn lại sau process restart

### 5.1. Phân biệt durable state và ephemeral state

**Durable state** được lưu ở nơi có thể phục hồi qua process restart, ví dụ database, log bền vững, object store hoặc broker checkpoint.

**Ephemeral state** chỉ tồn tại trong memory hoặc local temporary storage, ví dụ:
- Cache không có backing store.
- In-flight request context.
- Worker-local queue.
- Lock trong memory.
- Connection state.
- Temporary file chưa commit.
- Timer hoặc scheduled callback.
- Session cache.

Sau restart, ephemeral state thường mất. Ứng dụng cần xác định state nào có thể tái tạo, state nào phải được lưu bền vững và state nào cần xử lý như unknown.

### 5.2. State inventory

Trước khi viết readiness gate, lập inventory:

| State | Nguồn chuẩn | Hành vi khi restart | Gate trước traffic |
|---|---|---|---|
| Database record | Database primary | Giữ nguyên theo durability | Schema và invariant đạt |
| Consumer offset | Broker/checkpoint store | Resume từ offset hợp lệ | Offset/owner xác minh |
| In-flight message | Broker và inbox | Redelivery hoặc tiếp tục | Dedup sẵn sàng |
| Lease/leader | Coordination store | Reacquire với fencing | Ownership duy nhất |
| Cache | Cache hoặc nguồn chuẩn | Warm-up hoặc rebuild | Không dùng snapshot stale |
| Local temp file | Filesystem local | Xóa, resume hoặc reconcile | Không có file dangling ảnh hưởng dữ liệu |
| Connection pool | Runtime | Tạo lại connection | Connection mới dùng credential hợp lệ |
| Scheduled job | Durable job store | Tính toán missed schedule | Không chạy trùng |
| Idempotency record | Database | Giữ key và kết quả | Retry an toàn |

### 5.3. Khôi phục checkpoint và offset

Consumer hoặc batch worker thường lưu checkpoint để biết đã xử lý đến đâu. Cần phân biệt:
- Message đã nhận.
- Message đang xử lý.
- Business effect đã commit.
- Acknowledgement/offset đã commit.
- Message có thể được redeliver.

Nếu business effect commit nhưng offset chưa được lưu, message có thể được xử lý lại. Consumer cần inbox/dedup hoặc business operation idempotent. Nếu offset được commit trước business effect, process crash có thể làm mất message.

Readiness cho consumer cần kiểm tra checkpoint, group ownership và khả năng xử lý redelivery an toàn trước khi nhận thêm partition hoặc message.

### 5.4. Lease, lock và leader ownership

Một process có thể chết trong khi giữ lease hoặc lock. Sau restart:
- Lease cũ có thể còn hiệu lực trong một khoảng thời gian.
- Worker mới có thể chưa được phép tiếp quản.
- Worker cũ có thể vẫn chạy ở host khác dù process local đã restart.
- Hai worker có thể cùng nghĩ mình sở hữu tác vụ nếu không có fencing.

Dùng lease expiry, epoch/version hoặc fencing token để xác định owner hiện tại. Trước khi readiness của worker độc quyền chuyển true, xác minh nó có quyền sở hữu hợp lệ và worker cũ không thể commit bằng token cũ.

### 5.5. Cache và dữ liệu dẫn xuất

Cache có thể rỗng sau restart hoặc còn dữ liệu stale nếu được snapshot. Cần xác định:
- Cache có thể rebuild từ source of truth không?
- Version/watermark của cache là gì?
- TTL và invalidation event có được khôi phục không?
- Warm-up có tạo tải lớn lên database không?
- Có thể phục vụ dữ liệu stale trong degraded mode không?
- Khi cache rebuild, request có được admission theo tốc độ không?

Không coi cache warm là điều kiện bắt buộc cho mọi API. Nhưng nếu cache chứa dữ liệu ảnh hưởng correctness hoặc authorization, cần kiểm tra version và freshness trước khi sử dụng.

### 5.6. Transaction outcome unknown

Một process có thể restart sau khi gửi lệnh commit nhưng trước khi nhận acknowledgement. Khi đó, transaction có thể đã commit hoặc rollback. Không được tự động xem nó là thất bại.

Dùng transaction ID, idempotency key hoặc business reference để tra cứu trạng thái. Nếu phải retry, giữ nguyên key. Readiness của worker xử lý transaction pending cần đợi reconciliation hoặc áp dụng cơ chế idempotent trước khi nhận workload mới.

## 6. Xác minh tính nhất quán sau restart

### 6.1. Định nghĩa invariant

Invariant là điều kiện phải đúng sau khi process khởi động lại. Ví dụ:
- Không có acknowledged write bị mất ngoài RPO.
- Một operation ID không tạo nhiều business effect.
- Consumer offset không vượt quá dữ liệu đã commit.
- Lease owner chỉ có một epoch hợp lệ.
- Cache version không mới hơn nguồn chuẩn nếu chưa được xác minh.
- Job đã hoàn thành không bị chạy lại ngoài semantics.
- File upload tạm không bị công bố như file hoàn tất.
- Số dư và quan hệ aggregate giữ đúng quy tắc nghiệp vụ.

Invariant cần được diễn đạt thành query, assertion hoặc business probe có thể chạy tự động.

### 6.2. So sánh trước và sau restart

Chụp inventory trước restart:
- Transaction ID và commit state.
- Business key và record count theo partition.
- Message ID, offset và checkpoint.
- Job ID và execution status.
- Lease/epoch.
- Cache generation/version.
- File/object manifest và checksum.
- Queue depth và oldest message age.

Sau restart, thu cùng dữ liệu và đối chiếu theo key. Tổng số record có thể giống nhau dù một record bị mất và record khác bị duplicate; vì vậy cần kiểm tra ID, nội dung và quan hệ.

### 6.3. Kiểm tra read-after-restart

Chạy các probe nghiệp vụ:
- Đọc record vừa commit trước restart.
- Đọc record ở ranh giới checkpoint.
- Gửi lại operation có kết quả trước đó với cùng idempotency key.
- Xử lý lại message có thể redeliver.
- Truy vấn dữ liệu qua replica nếu service có read replica.
- Kiểm tra object được tham chiếu trong database.
- Xác minh quyền và tenant boundary.

Nếu hệ thống có eventual consistency, xác định bounded convergence window. Không yêu cầu mọi projection đồng bộ tức thì nếu contract cho phép lag; nhưng phải chứng minh lag giảm và không có event bị bỏ qua.

### 6.4. Reconciliation trước khi báo ready

Một số reconciliation có thể chạy trước traffic; một số khác có thể tiếp tục sau khi mở một phần traffic. Phân loại:
- **Blocking reconciliation:** cần hoàn tất trước thao tác có nguy cơ sai dữ liệu.
- **Background reconciliation:** có thể chạy song song nếu dữ liệu đang được bảo vệ và degraded mode cho phép.
- **Post-recovery audit:** kiểm tra toàn bộ sau khi service restored.

Nếu reconciliation phát hiện sai lệch, readiness policy phải biết capability nào cần khóa. Không nên mở luồng ghi khi transaction outcome hoặc ownership chưa rõ.

## 7. Readiness và thời điểm nhận traffic sau restart

### 7.1. Routing lifecycle

Một luồng admission điển hình:

~~~mermaid
sequenceDiagram
    participant P as Process
    participant R as Readiness controller
    participant D as Service discovery / Load balancer
    participant C as Client
    P->>P: Initialize and recover state
    P->>R: Readiness=false
    P->>P: Verify hard dependencies and invariants
    P->>R: Readiness=true
    R->>D: Publish healthy endpoint
    D->>D: Apply health and routing policy
    C->>D: Send request
    D->>P: Route request
    P-->>C: Business response
~~~

Thời gian giữa readiness true và traffic đầu tiên phụ thuộc cơ chế propagation. Đo riêng để phát hiện delay hoặc endpoint stale.

### 7.2. Tránh traffic đến quá sớm

Các lỗi thường gặp:
- Port mở trước khi dependency sẵn sàng.
- Readiness trả true ngay sau khi process tạo xong.
- Load balancer cache endpoint healthy cũ.
- DNS TTL khiến client tiếp tục gửi đến instance chưa ready.
- Gateway không tôn trọng readiness state.
- Worker nhận message trước khi checkpoint recovery xong.
- Scheduler chạy job trước khi leader ownership được xác minh.

Test phải xác minh đường traffic thật, không chỉ gọi trực tiếp readiness endpoint.

### 7.3. Tránh chậm admission không cần thiết

Readiness quá bảo thủ có thể kéo dài outage dù service đã có khả năng phục vụ một số chức năng. Ví dụ cache optional chưa warm nhưng API đọc database vẫn có thể hoạt động.

Để giảm thời gian:
- Tách hard dependency và optional dependency.
- Chạy các bước độc lập song song.
- Dùng cache warm-up theo background có giới hạn.
- Mở capability theo route hoặc feature.
- Chuẩn bị artifact/config/credential trước khi restart.
- Đo critical path và tối ưu bước nằm trên đường quyết định readiness.

Không đánh đổi correctness để rút ngắn startup. Chỉ bỏ gate khi đã chứng minh dependency không cần thiết cho capability đang mở.

### 7.4. Traffic ramp-up

Sau khi instance ready, không nhất thiết gửi ngay 100% traffic. Có thể mở theo các bước:
- Synthetic/internal traffic.
- Một tỷ lệ nhỏ request.
- Tăng dần theo capacity và SLI.
- Mở đủ traffic khi error rate, latency và resource ổn định.

Ramp-up hữu ích khi cache lạnh, JIT/runtime warm-up, connection pool mới hoặc replica vừa phục hồi. Cần đặt stop condition để tự động dừng tăng tải khi error rate, p99, queue age hoặc resource saturation vượt ngưỡng.

## 8. Readiness flapping và restart loop

### 8.1. Readiness flapping

Readiness flapping là trạng thái chuyển true/false liên tục. Nguyên nhân có thể:
- Probe timeout quá ngắn.
- Dependency dao động.
- Pool tạo connection chậm.
- Một metric nhiễu được dùng trực tiếp làm gate.
- Probe có side effect hoặc tải quá nặng.
- Không có hysteresis/debounce.

Hậu quả:
- Endpoint liên tục bị thêm/xóa khỏi routing.
- Connection churn.
- Traffic dồn sang replica còn lại.
- Retry tăng.
- Capacity giảm dù process vẫn hoạt động.

Dùng threshold ổn định, success/failure window, cooldown hoặc hysteresis phù hợp. Tránh giữ readiness true khi hard dependency thực sự không còn đáp ứng; mục tiêu là lọc nhiễu, không che giấu lỗi.

### 8.2. Restart loop

Restart loop xảy ra khi process khởi động, thất bại và bị restart liên tục. Nguyên nhân:
- Config hoặc secret sai.
- Startup budget quá ngắn.
- Liveness bắt đầu quá sớm.
- Dependency tạm lỗi nhưng process thoát ngay.
- Migration hoặc recovery không idempotent.
- Resource limit quá thấp.
- Startup tạo quá nhiều request đến dependency.

Cần phân loại:
- Permanent startup failure: config/schema/permission sai.
- Transient startup failure: dependency tạm unavailable.
- Internal hang: process không tiến triển.
- Resource failure: OOM, CPU starvation hoặc file descriptor exhaustion.

Không restart liên tục một process đang thực hiện recovery dài nếu restart làm mất tiến độ hoặc tạo thêm tải. Có thể giữ process sống nhưng not ready trong một budget có giám sát.

### 8.3. Backoff khi restart

Nếu cần restart, áp dụng backoff có giới hạn để tránh restart storm. Ghi restart count, exit reason, thời gian startup và readiness. Khi vượt ngưỡng, cảnh báo và giữ trạng thái rõ ràng để operator điều tra.

## 9. Đo startup và readiness trong điều kiện thực tế

### 9.1. Các metric cần theo dõi

| Metric | Mục đích |
|---|---|
| process_start_time_seconds | Thời điểm process bắt đầu |
| startup_duration_seconds | Thời gian hoàn tất startup |
| readiness_transition_total | Số lần readiness thay đổi |
| readiness_duration_seconds | Thời gian từ start đến ready |
| time_to_first_success_seconds | Thời gian đến business probe thành công đầu tiên |
| traffic_admission_delay_seconds | Delay từ ready đến traffic đầu tiên |
| restart_count | Số lần restart |
| startup_failures_total | Số lần startup thất bại theo loại |
| dependency_ready_duration_seconds | Thời gian dependency gate |
| state_recovery_duration_seconds | Thời gian khôi phục state/checkpoint |
| reconciliation_failures_total | Số lần invariant/reconciliation thất bại |
| inflight_requests_at_drain | Request còn xử lý khi shutdown |
| queue_oldest_age_seconds | Tuổi message lâu nhất sau restart |

Dùng label có cardinality hợp lý như service, version, instance class và failure reason. Không đưa request ID hoặc secret value vào label metric.

### 9.2. Phân tích percentile

Startup time có thể khác nhau giữa instance do cache, image pull, node placement, database recovery và tải nền. Theo dõi p50, p90, p95, p99 và max theo nhóm deployment. Một average tốt có thể che giấu một nhóm instance mất quá lâu để ready.

Đặt startup budget theo SLO vận hành và dữ liệu lịch sử. Nếu một phần nhỏ instance thường mất lâu hơn, cần xác định nguyên nhân thay vì tăng timeout cho toàn bộ.

### 9.3. Phân biệt startup duration và service recovery time

Service recovery time có thể dài hơn startup duration vì:
- Traffic routing chưa cập nhật.
- Replica cần bắt kịp.
- Cache/search cần rebuild.
- Consumer backlog cần drain.
- Business reconciliation cần hoàn tất.
- Capacity phải tăng dần.

Đo riêng:
- Process startup.
- Readiness.
- Traffic admission.
- First successful business operation.
- Stable service.
- Fully recovered.

Các mốc này giúp biết cần tối ưu code khởi động, control plane, dependency, dữ liệu hay traffic policy.

## 10. Thiết kế bài kiểm thử restart và readiness

### 10.1. Xác định giả thuyết

Ví dụ:

> Khi một worker restart sau khi business transaction commit nhưng trước khi message ack, worker mới chỉ báo ready sau khi inbox/checkpoint được nạp. Message redelivery không tạo business effect trùng và worker tiếp tục xử lý message mới trong giới hạn thời gian startup đã định.

Giả thuyết khác:

> Khi database chưa đạt primary role hợp lệ, API instance không được đưa vào traffic ghi. Khi database sẵn sàng và state reconciliation hoàn tất, readiness chuyển true và traffic được mở trong budget.

### 10.2. Baseline

Trước khi inject restart, ghi:
- Build/config/secret version.
- Số instance và replica.
- Dependency health và role.
- Database transaction inventory.
- Message offset/checkpoint.
- Queue depth/oldest age.
- Cache generation.
- Readiness và routing membership.
- Startup duration lịch sử.
- SLI latency/error rate.
- Resource usage và connection pool.

Baseline giúp so sánh trạng thái trước và sau restart.

### 10.3. Kịch bản nên bao phủ

| ID | Fault/scenario | Điều cần xác minh |
|---|---|---|
| START-01 | Cold start bình thường | Startup và readiness trong budget |
| START-02 | Dependency chậm | Instance giữ not ready nhưng không restart storm |
| START-03 | Hard dependency unavailable | Traffic không đến instance chưa an toàn |
| START-04 | Optional dependency unavailable | Degraded capability hoạt động đúng |
| START-05 | Process crash khi có request in-flight | Transaction outcome được xác định, retry an toàn |
| START-06 | Consumer crash sau commit trước ack | Redelivery không tạo duplicate effect |
| START-07 | Restart với checkpoint cũ | Resume đúng offset và không bỏ event |
| START-08 | Lease còn tồn tại sau restart | Không có hai owner; fencing hợp lệ |
| START-09 | Cache lạnh hoặc stale | Warm-up có giới hạn, không dùng dữ liệu sai |
| START-10 | Readiness probe flapping | Routing ổn định theo hysteresis |
| START-11 | Startup lặp do config sai | Fail rõ ràng, không retry vô hạn |
| START-12 | Traffic ramp-up sau restart | SLI và capacity đạt ở từng bước |
| START-13 | Nhiều replica restart đồng thời | Capacity còn lại và dependency không quá tải |
| START-14 | Credential hết hạn trong lúc restart | Instance dùng credential hợp lệ trước readiness |

### 10.4. Thực hiện theo bước

1. Chọn service/worker và environment thử nghiệm.
2. Xác định hard dependency, optional dependency và state cần phục hồi.
3. Ghi baseline cùng transaction/message inventory.
4. Chạy workload đại diện có operation ID rõ ràng.
5. Inject restart hoặc dependency fault tại cửa sổ đã chọn.
6. Quan sát startup phase và readiness transition.
7. Xác minh dependency role, config, credential và state recovery.
8. Xác minh instance chưa nhận traffic trước khi gate đạt.
9. Mở traffic hoặc consumer assignment theo policy.
10. Kiểm tra business probe, SLI, queue và connection pool.
11. Đối chiếu dữ liệu trước/sau restart.
12. Theo dõi đến stable service và fully recovered.
13. Cleanup fixture và lưu evidence.

### 10.5. Điều kiện dừng

Dừng test nếu:
- Traffic đến instance chưa ready ngoài phạm vi dự kiến.
- Hai instance cùng sở hữu lease/leader độc quyền.
- Có acknowledged write bị mất hoặc duplicate effect.
- Database primary hoặc broker role không rõ.
- Queue/backlog tăng vượt ngưỡng.
- Restart loop làm giảm capacity dưới mức an toàn.
- Readiness/telemetry mất khiến không xác định được trạng thái.
- Không thể khôi phục routing, checkpoint hoặc fixture.

## 11. Ví dụ: API khởi động lại khi database phục hồi chậm

### 11.1. Tình huống

Một API có ba replica. Một replica restart sau deployment trong lúc database primary đang failover. Process API chạy được, nhưng database endpoint tạm trỏ đến node chưa sẵn sàng ghi.

### 11.2. Hành vi sai

Nếu readiness chỉ kiểm tra port mở:
- Load balancer đưa replica mới vào routing.
- Request ghi đến database chưa sẵn sàng.
- Client retry.
- Connection pool liên tục tạo kết nối lỗi.
- Replica khác chịu tải tăng.
- Error rate và p99 tăng.

### 11.3. Hành vi mong đợi

- Process khởi động nhưng readiness false.
- Dependency check xác minh database role và khả năng ghi theo probe an toàn.
- Connection pool không retry vô hạn.
- Khi primary hợp lệ, state/schema check hoàn tất.
- Readiness chuyển true.
- Endpoint được đăng ký và traffic được ramp-up.
- Request đã commit trước failover được đọc lại đúng.
- Không có duplicate effect do client retry.

### 11.4. Assertion

| Assertion | Bằng chứng |
|---|---|
| Không có traffic ghi trước DB readiness | Ingress log và readiness timeline |
| DB role đúng | Role/epoch/primary probe |
| Readiness đạt trong budget | Transition metric |
| Connection pool ổn định | Pool wait/create/error |
| Business write/read thành công | Transaction ID và business probe |
| Không mất/trùng dữ liệu | Inventory và reconciliation |
| SLI phục hồi | Error rate, p95/p99 và throughput |

## 12. Ví dụ: Consumer restart sau commit nhưng trước acknowledgement

### 12.1. Tình huống

Consumer nhận message, ghi business effect vào database rồi process bị dừng trước khi ack. Broker giao lại message sau khi consumer khởi động.

### 12.2. Trạng thái cần phục hồi

- Consumer group membership.
- Partition assignment.
- Offset/checkpoint.
- Inbox record.
- Business transaction.
- Lease/worker ownership.
- Retry/dead-letter state.

### 12.3. Hành vi mong đợi

Consumer mới không báo ready để nhận partition cho đến khi cấu hình và inbox store truy cập được. Khi message được redeliver, inbox record nhận diện message đã commit và bỏ qua business effect lần hai. Consumer tiếp tục từ offset theo semantics của broker.

### 12.4. Assertion

- Một message ID có một processed record.
- Business effect chỉ xuất hiện một lần.
- Offset không vượt qua message chưa được xử lý theo contract.
- Consumer group ổn định sau rebalance.
- Backlog giảm theo capacity.
- Readiness không flapping trong quá trình khởi tạo.

## 13. Ví dụ: Cache lạnh và traffic ramp-up

### 13.1. Tình huống

Tất cả API replica restart. Cache trong memory bị mất. Khi load balancer đưa tất cả replica vào traffic cùng lúc, request cache miss dồn xuống database.

### 13.2. Giả thuyết

Nếu traffic được mở toàn bộ ngay khi process ready, cache miss đồng loạt sẽ làm database vượt capacity. Nếu warm-up có giới hạn và traffic ramp-up theo SLI, service duy trì error rate và latency trong ngưỡng.

### 13.3. Kịch bản

- Khởi động với cache rỗng.
- Tạo workload đại diện.
- Mở traffic ở tỷ lệ nhỏ.
- Theo dõi cache miss, DB QPS, pool wait, CPU và p99.
- Tăng traffic theo bước khi các metric ổn định.
- Inject DB latency hoặc giới hạn capacity trong một lần test riêng.
- Xác minh stop condition dừng ramp-up khi ngưỡng vượt.

### 13.4. Assertion

- DB QPS không vượt capacity budget.
- Cache warm-up không tạo stampede.
- p95/p99 và error rate nằm trong target.
- Traffic không tăng khi readiness hoặc SLI chưa ổn định.
- Dữ liệu cache có version/freshness hợp lệ.

## 14. Graceful shutdown và drain trước restart

Readiness và startup có liên hệ trực tiếp với shutdown. Một lần restart an toàn cần ngừng nhận công việc mới trước khi dừng process.

### 14.1. Thứ tự drain

Một quy trình khái quát:
1. Chuyển readiness sang false.
2. Ngừng nhận request/message/job mới.
3. Đợi routing propagation hoặc xác nhận traffic mới đã dừng.
4. Hoàn tất request đang xử lý trong deadline.
5. Commit/ack hoặc lưu checkpoint theo contract.
6. Đóng connection pool và flush telemetry.
7. Nhả lease/leader ownership.
8. Dừng process.
9. Khởi động process mới và phục hồi state.

Nếu shutdown bị ép trước khi drain hoàn tất, transaction outcome có thể unknown và message có thể redeliver. Recovery logic vẫn phải xử lý an toàn.

### 14.2. Deadline và forced termination

Graceful shutdown cần deadline hữu hạn. Nếu request không thể hoàn tất, hành vi phải rõ:
- Hủy và rollback nếu chưa commit.
- Tra cứu transaction nếu commit outcome không rõ.
- Không ack message khi business effect chưa commit.
- Cho phép redelivery và dedup nếu cần.
- Ghi in-flight count và lý do forced termination.

Không kéo dài shutdown vô hạn vì một request treo. Nhưng cũng không đặt deadline quá ngắn khiến mọi deploy đều cắt request hợp lệ.

### 14.3. Kiểm thử rolling restart

Trong rolling restart, giữ đủ capacity trong lúc từng replica được drain và thay thế. Kiểm tra:
- Replica còn lại chịu được tải.
- Readiness của replica mới chỉ true sau recovery.
- Không có khoảng thời gian mọi replica cùng not ready.
- Endpoint cũ được loại khỏi routing.
- Request in-flight được hoàn tất hoặc retry an toàn.
- Không có hai worker cùng giữ ownership.
- SLI không vượt ngưỡng trong toàn quá trình.

## 15. Startup performance và tối ưu critical path

### 15.1. Phân rã thời gian startup

Không chỉ nhìn tổng duration. Đo từng phase:
- Runtime/image initialization.
- Config/secret retrieval.
- Network/DNS.
- Dependency connection.
- State recovery.
- Cache warm-up.
- Worker initialization.
- Business self-check.
- Endpoint registration.

Nếu tổng startup tăng, breakdown giúp xác định phần nào chiếm critical path.

### 15.2. Song song hóa an toàn

Có thể chạy song song các bước độc lập:
- Nạp config và khởi tạo telemetry.
- Kiểm tra network đến nhiều dependency.
- Warm-up cache độc lập theo partition.
- Tạo connection pool theo giới hạn.
- Chuẩn bị worker chưa nhận message.

Không song song hóa các bước có dependency ordering như migration trước khi schema lock được xác minh, consumer start trước checkpoint recovery, hoặc mở traffic trước fencing.

### 15.3. Giảm công việc đồng bộ trên startup path

Các cách cải thiện:
- Chuẩn bị image và artifact trước deployment.
- Cache config/metadata có version và validation.
- Dùng connection pool warm-up giới hạn.
- Chạy index rebuild hoặc cache fill nền khi degraded mode cho phép.
- Tách management endpoint khỏi business readiness.
- Giảm số truy vấn health check.
- Dùng checkpoint nhỏ hoặc incremental recovery.
- Tối ưu critical dependency thay vì tối ưu bước ngoài critical path.

Mọi tối ưu cần giữ invariant. Bỏ qua kiểm tra state chỉ để đạt startup target có thể tạo lỗi dữ liệu khó phát hiện hơn.

## 16. Quan sát startup, readiness và admission

### 16.1. Log có cấu trúc

Mỗi phase nên ghi:
- Instance ID và process generation.
- Build/config version.
- Phase name.
- Start/end timestamp.
- Duration.
- Dependency reference.
- Outcome và error class.
- Readiness transition reason.
- Checkpoint/version đã phục hồi.
- Admission event hoặc first request timestamp.

Không ghi secret hoặc payload nhạy cảm. Dùng correlation ID cho startup run và deployment ID.

### 16.2. Dashboard

Một dashboard hữu ích có thể hiển thị:
- Startup duration theo version.
- Time to ready và time to first business success.
- Readiness true/false theo instance.
- Endpoint count trong load balancer.
- Traffic rate theo instance generation.
- Restart count và exit reason.
- Dependency readiness duration.
- State recovery/checkpoint duration.
- Queue lag và replication lag.
- p95/p99, error rate, throughput và saturation.

Dashboard nên giúp xác định instance nào đang khởi động, instance nào ready nhưng chưa nhận traffic và instance nào nhận traffic quá sớm.

### 16.3. Alert

Alert phù hợp:
- Startup duration vượt budget.
- Instance restart loop.
- Readiness flapping.
- Service không đủ ready replica.
- Traffic đến instance not ready.
- Admission delay vượt ngưỡng.
- State recovery hoặc reconciliation thất bại.
- Queue/replica lag không giảm sau restart.
- Business probe thất bại sau khi readiness true.

Alert cần kèm runbook và thông tin đủ để phân biệt startup chậm với dependency outage.

## 17. Mẫu đặc tả kiểm thử startup/readiness

Mẫu YAML dưới đây mô tả một scenario. Thay placeholder bằng dữ liệu đã xác nhận; không đánh dấu pass khi chưa có evidence.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"
  config_version: "<config-reference>"

startup:
  expected_budget: "<duration>"
  phases:
    - "initialize"
    - "load-config-and-identity"
    - "verify-hard-dependencies"
    - "recover-durable-state"
    - "reconcile-invariants"
    - "business-self-check"
  startup_probe:
    timeout: "<duration>"
    failure_budget: "<count-or-duration>"
  liveness:
    criteria: "<internal-progress-check>"
  readiness:
    hard_dependencies: ["<dependency>"]
    optional_capabilities: ["<capability>"]
    state_recovery_gate: "<checkpoint-and-invariant-check>"
    success_criteria: "<business-readiness-condition>"

state:
  checkpoint_before: "<reference>"
  transaction_inventory: "<artifact-reference>"
  message_offsets: "<artifact-reference>"
  lease_epoch: "<version>"
  cache_generation: "<version>"
  expected_invariants: ["<invariant>"]

traffic:
  admission_method: "<load-balancer-service-discovery-broker>"
  initial_share: "<percentage-or-count>"
  ramp_steps: ["<step>"]
  stop_conditions:
    - "<error-rate-or-latency-threshold>"
    - "<data-integrity-condition>"

fault:
  type: "process_restart | dependency_delay | state_recovery_delay | crash_before_ack"
  trigger: "<deterministic-trigger>"
  duration: "<bounded-duration>"
  target: "<instance-or-worker>"
  fault_id: "<unique-fault-id>"

evidence:
  startup_timeline: "<artifact-reference>"
  readiness_transitions: "<metric-or-log-reference>"
  routing_events: "<artifact-reference>"
  business_probes: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"
  sli_metrics: "<dashboard-or-query-reference>"

assessment:
  startup_duration: "<observed-duration>"
  time_to_ready: "<observed-duration>"
  admission_delay: "<observed-duration>"
  time_to_first_success: "<observed-duration>"
  stable_service_time: "<observed-duration>"
  result: "pass | fail | inconclusive"
  limitations: ["<evidence-gap>"]
~~~

## 18. Những sai lầm thường gặp

- **Coi process running là ready:** port mở không chứng minh dependency và state đã sẵn sàng. Dùng readiness gate phù hợp.
- **Dùng liveness để kiểm tra dependency bên ngoài:** dependency chậm có thể gây restart storm. Tách readiness và liveness.
- **Readiness chỉ trả 200 cố định:** không phản ánh config, role, checkpoint hoặc business state. Gắn probe với điều kiện thực tế.
- **Đưa mọi dependency tùy chọn vào readiness:** một chức năng phụ có thể làm cả service mất traffic. Phân loại capability và degraded mode.
- **Mở traffic ngay khi readiness true:** routing propagation hoặc capacity warm-up có thể chưa xong. Đo admission và ramp-up.
- **Bỏ qua state sau restart:** offset, lease hoặc transaction unknown có thể làm mất/trùng dữ liệu. Lập state inventory và reconciliation.
- **Khôi phục checkpoint không cùng durability boundary:** consumer có thể bỏ event hoặc xử lý lặp. Đối chiếu business state và checkpoint.
- **Không fencing worker cũ:** hai worker có thể cùng thực hiện tác vụ độc quyền. Dùng lease và fencing token.
- **Warm cache đồng loạt:** database có thể quá tải. Giới hạn warm-up và traffic ramp.
- **Probe quá nặng:** health check tạo tải lên dependency và tự gây sự cố. Dùng probe nhẹ, timeout và chu kỳ hợp lý.
- **Không có hysteresis:** readiness flapping làm routing churn. Dùng threshold và cooldown có căn cứ.
- **Restart process khi dependency tạm lỗi:** có thể làm mất tiến độ và tăng tải. Giữ not ready nếu process còn tiến triển.
- **Không đo time to first success:** startup có thể xong nhưng service chưa phục vụ được. Dùng business probe.
- **Không phân biệt service restored và fully recovered:** backlog hoặc reconciliation còn tồn tại. Ghi hai mốc riêng.
- **Không kiểm tra traffic path thật:** direct health endpoint thành công nhưng load balancer vẫn route sai. Kiểm tra ingress/routing events và request thực tế.

## 19. Checklist xác nhận startup và readiness an toàn

- [ ] Startup, readiness, traffic admission và stable service có định nghĩa riêng.
- [ ] Startup timeline có timestamp và phase duration.
- [ ] Hard, conditional, optional và operational dependency được phân loại.
- [ ] Startup probe có budget và không bị liveness restart quá sớm.
- [ ] Liveness kiểm tra tiến triển nội bộ, không phản ứng quá mức với dependency tạm lỗi.
- [ ] Readiness kiểm tra hard dependency và capability thực sự cần.
- [ ] Degraded mode và route/capability admission được định nghĩa.
- [ ] State inventory bao gồm checkpoint, offset, lease, transaction, cache và job.
- [ ] State recovery và reconciliation hoàn tất trước gate tương ứng.
- [ ] Worker cũ bị fencing trước khi worker mới nhận ownership độc quyền.
- [ ] Request/message đang xử lý có semantics shutdown/retry rõ.
- [ ] Không có acknowledged write bị mất hoặc duplicate effect sau restart.
- [ ] Traffic không đến instance trước khi readiness/routing gate đạt.
- [ ] Traffic ramp-up có stop condition theo SLI và capacity.
- [ ] Readiness flapping và restart loop được quan sát/cảnh báo.
- [ ] Startup duration, time to ready và time to first success được đo.
- [ ] Service restored và fully recovered có tiêu chí riêng.
- [ ] Cleanup, evidence và run ID được lưu sau test.

## 20. Tiêu chí kết luận

Một bài kiểm thử startup/readiness đạt khi:

1. Process hoàn tất startup trong budget đã định hoặc có trạng thái lỗi rõ ràng.
2. Hard dependency, configuration, identity và credential được xác minh trước readiness.
3. State còn lại sau restart được phục hồi theo checkpoint, transaction và ownership semantics.
4. Invariant dữ liệu quan trọng đúng sau restart.
5. Instance không nhận traffic trước khi readiness và admission policy cho phép.
6. Traffic ramp-up không làm vượt SLI, capacity hoặc retry budget.
7. Liveness không tạo restart storm do dependency tạm thời.
8. Readiness không flapping ngoài ngưỡng đã định.
9. Request/message in-flight được hoàn tất, retry hoặc đối soát an toàn.
10. Time to first business success, service restored và fully recovered được ghi nhận bằng evidence.

Phân loại:
- **PASS:** startup/readiness/admission theo đúng contract; trạng thái sau restart nhất quán; không có traffic quá sớm, mất dữ liệu hoặc tác dụng phụ trùng; SLI và thời gian đạt mục tiêu.
- **FAIL:** instance nhận traffic khi chưa an toàn, state recovery sai, restart gây mất/trùng dữ liệu, readiness/liveness tạo vòng lặp hoặc SLI vượt ngưỡng.
- **INCONCLUSIVE:** thiếu timeline, không xác minh được routing thật, checkpoint/transaction outcome không rõ hoặc telemetry không đủ để kết luận.

Startup nhanh chỉ có ý nghĩa khi service thực sự sẵn sàng. Khi process khởi động theo dependency, state được khôi phục và đối soát, readiness phản ánh khả năng phục vụ, còn traffic được mở theo capacity và SLI, hệ thống có thể restart thường xuyên mà vẫn giữ được hành vi nghiệp vụ đúng và thời gian phục hồi có thể đo lường.
