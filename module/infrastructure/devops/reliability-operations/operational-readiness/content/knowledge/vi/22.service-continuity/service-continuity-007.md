# Chuẩn bị vận hành suy giảm hoặc thao tác thay thế trong thời gian gián đoạn

Khi một thành phần quan trọng bị gián đoạn, dịch vụ không phải lúc nào cũng có thể tiếp tục hoạt động đầy đủ. Tuy nhiên, có thể vẫn duy trì một phần hành trình thiết yếu bằng cách chuyển sang chế độ read-only, dùng dữ liệu cache có giới hạn, chuyển traffic sang vùng khác, tạm dừng chức năng phụ hoặc thực hiện quy trình thủ công đã được phê duyệt. Nếu không chuẩn bị trước, nhóm có thể đưa ra workaround tùy hứng, tạo dữ liệu không nhất quán, xử lý trùng giao dịch hoặc khiến tình trạng suy giảm kéo dài mà không ai biết giới hạn chấp nhận được.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, khả năng duy trì dịch vụ trong thời gian gián đoạn là một phần của readiness và continuity planning. Bài học này hướng dẫn cách xác định chức năng thiết yếu, thiết kế degraded mode và thao tác thay thế, lựa chọn fallback/failover phù hợp, bảo vệ dữ liệu và giao dịch, đặt guardrail và giới hạn thời gian, kích hoạt và thoát khỏi chế độ suy giảm, điều phối con người và truyền thông, diễn tập phương án, rồi lưu bằng chứng cho Operational Readiness Review (ORR). Mục tiêu là duy trì dịch vụ ở mức an toàn có thể chấp nhận trong khi nhóm khôi phục năng lực đầy đủ.

## 1. Vận hành suy giảm là gì?

Degraded operation là trạng thái có chủ đích trong đó một phần chức năng, hiệu năng, tính mới của dữ liệu hoặc phạm vi phục vụ bị giới hạn để duy trì những năng lực quan trọng hơn trong lúc một dependency hoặc resource không khả dụng.

Ví dụ:

- Cho phép đọc thông tin sản phẩm từ cache nhưng tạm dừng cập nhật tồn kho.
- Duy trì đăng nhập và truy vấn tài khoản trong khi tắt báo cáo không thiết yếu.
- Nhận đơn hàng ở trạng thái pending khi payment provider gián đoạn, sau đó đối soát trước khi xác nhận.
- Chuyển traffic sang region dự phòng với capacity giới hạn.
- Tạm dừng consumer để bảo vệ dữ liệu khi schema hoặc downstream service gặp lỗi.
- Dùng quy trình thủ công có kiểm soát khi workflow tự động không hoạt động.

Degraded mode không phải là một trạng thái “mọi thứ vẫn ổn”. Nó có thể làm giảm trải nghiệm, tăng thời gian xử lý hoặc tạo công việc tồn đọng. Trạng thái này chỉ được xem là chấp nhận được khi chức năng còn lại, giới hạn, rủi ro và thời gian duy trì đã được xác định; owner có thẩm quyền đã chấp nhận; người dùng và đội hỗ trợ biết cách ứng xử.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Degraded mode | Service tiếp tục chạy với một phần chức năng hoặc chất lượng bị giới hạn. | Checkout nhận đơn pending nhưng chưa xác nhận thanh toán. |
| Fallback | Cơ chế thay thế được dùng khi đường xử lý chính thất bại. | Đọc từ cache khi database read replica không sẵn sàng. |
| Failover | Chuyển vai trò hoặc traffic sang hệ thống/instance dự phòng. | Promote database standby hoặc chuyển traffic sang region khác. |
| Workaround | Cách xử lý tạm thời để giảm tác động, có thể thủ công hoặc tự động. | Support tạo yêu cầu xử lý qua kênh dự phòng đã kiểm soát. |
| Manual operation | Con người thực hiện một phần bước nghiệp vụ thay cho automation. | Nhân viên vận hành nhập yêu cầu vào hàng đợi được kiểm soát. |
| Business continuity | Khả năng duy trì hoạt động nghiệp vụ ở mức đã định trong thời gian gián đoạn. | Tiếp nhận yêu cầu và xử lý theo quy trình thay thế. |
| Disaster recovery | Khôi phục công nghệ, dữ liệu và dịch vụ sau sự kiện nghiêm trọng. | Restore database và dựng lại service ở region dự phòng. |

Fallback hoặc failover có thể là một phần của degraded mode, nhưng không phải lúc nào cũng vậy. Failover có thể khôi phục đầy đủ nếu năng lực dự phòng đáp ứng yêu cầu; manual workaround có thể chỉ duy trì một phần nghiệp vụ.

### 1.2. Degraded mode phải có giới hạn

Mỗi chế độ cần mô tả:

- Chức năng nào tiếp tục hoạt động và chức năng nào bị tắt.
- Người dùng, tenant, region hoặc loại giao dịch nào được phục vụ.
- Dữ liệu có thể cũ đến mức nào và thao tác nào bị hạn chế.
- Throughput/concurrency tối đa và thời gian duy trì.
- Rủi ro về integrity, security, compliance và trải nghiệm.
- Người có quyền kích hoạt, gia hạn và kết thúc.
- Điều kiện chuyển sang chế độ nghiêm ngặt hơn hoặc ngừng phục vụ.

Không dùng một feature flag để gọi là degraded mode nếu chưa định nghĩa tác động, guardrail và cách thoát.

## 2. Xác định dịch vụ và hành trình thiết yếu

Không thể quyết định điều gì cần duy trì nếu chưa hiểu dịch vụ tạo ra giá trị gì và chức năng nào có thể tạm dừng.

### 2.1. Phân loại chức năng theo mức độ quan trọng

Một cách phân loại thực dụng:

| Nhóm | Mô tả | Ví dụ |
|---|---|---|
| Critical | Cần duy trì để bảo vệ người dùng, dữ liệu, nghĩa vụ pháp lý hoặc giao dịch cốt lõi. | Xác thực, ghi nhận giao dịch tài chính, kiểm soát quyền truy cập. |
| Essential | Nên duy trì để nghiệp vụ chính tiếp tục, có thể chấp nhận giới hạn ngắn hạn. | Tra cứu trạng thái đơn, tạo yêu cầu hỗ trợ, cập nhật dữ liệu ưu tiên. |
| Deferrable | Có thể trì hoãn và xử lý bù sau khi service phục hồi. | Báo cáo, export lớn, analytics, notification không khẩn cấp. |
| Optional | Có thể tắt trong thời gian gián đoạn mà không làm mất nghĩa vụ cốt lõi. | Recommendation, personalization hoặc tính năng phụ. |

Phân loại phải dựa trên business impact analysis và yêu cầu thực tế. Một chức năng “phụ” về mặt UI có thể là critical đối với kiểm soát gian lận hoặc audit.

### 2.2. Lập bản đồ hành trình thiết yếu

Với mỗi hành trình, ghi:

- Người dùng hoặc hệ thống khởi tạo.
- Kết quả nghiệp vụ mong muốn.
- Các service/dependency tham gia.
- Dữ liệu được đọc/ghi và system of record.
- SLI/SLO, deadline và mức gián đoạn chấp nhận.
- Side effect: payment, email, webhook, shipment hoặc external API.
- Chức năng nào có thể bỏ qua, trì hoãn hoặc thay thế.
- Điều kiện nào bắt buộc phải từ chối request để bảo vệ dữ liệu.

### 2.3. Ví dụ service checkout

| Bước | Dependency | Nếu dependency lỗi | Chế độ thay thế có thể xem xét |
|---|---|---|---|
| Đọc catalog | Catalog DB/cache | Không thể tải một số thuộc tính. | Dùng cache có timestamp và freshness limit. |
| Kiểm tra tồn kho | Inventory service | Không biết số lượng mới nhất. | Không xác nhận tồn kho; có thể nhận yêu cầu pending nếu business cho phép. |
| Authorization payment | Payment provider | Không xác định giao dịch đã charge hay chưa. | Không gửi charge mới với key khác; ghi pending và reconcile. |
| Tạo đơn | Order DB | Không thể ghi nhận trạng thái chuẩn. | Có thể từ chối hoặc lưu intent trong durable queue nếu đã thiết kế. |
| Gửi email | Notification provider | Người dùng chưa nhận xác nhận. | Ghi notification outbox và gửi lại sau. |
| Báo cáo | Analytics pipeline | Báo cáo chậm. | Trì hoãn, không ảnh hưởng checkout. |

Không phải mọi workaround trong bảng đều mặc nhiên an toàn. Ví dụ nhận order pending chỉ phù hợp nếu có idempotency, durable storage, giới hạn backlog, quy tắc expiry và quy trình đối soát được kiểm chứng.

## 3. Phân tích dependency và failure mode

Degraded mode cần bắt nguồn từ những failure mode có thể xảy ra, không chỉ từ danh sách tính năng. Một dependency có thể lỗi hoàn toàn, chậm, trả dữ liệu sai, rate-limit hoặc mất kết nối theo từng vùng.

### 3.1. Các dạng gián đoạn

- **Unavailable:** dependency không thể kết nối hoặc trả lỗi liên tục.
- **Degraded performance:** latency cao, throughput thấp hoặc timeout tăng.
- **Partial failure:** một region, partition, tenant hoặc operation bị ảnh hưởng.
- **Stale data:** dữ liệu đọc được nhưng không đủ mới.
- **Inconsistent state:** replica hoặc service khác nhau có trạng thái mâu thuẫn.
- **Capacity exhaustion:** quota, connection, disk, thread hoặc queue cạn.
- **Control-plane failure:** không thể deploy, scale, cấp quyền hoặc điều khiển hạ tầng.
- **Security restriction:** credential bị revoke, key unavailable hoặc policy chặn truy cập.
- **Telemetry failure:** mất metric/log/trace khiến không thể xác định chắc trạng thái.

### 3.2. Dependency map và blast radius

Với từng dependency, ghi owner, criticality, mode lỗi, timeout, retry policy, fallback, data semantics và đường escalation. Đánh dấu dependency nào là single point of failure và dependency nào có thể làm lan truyền sự cố.

Một fallback không có giới hạn có thể làm blast radius lớn hơn. Ví dụ khi database chậm, chuyển tất cả read sang cache không giới hạn có thể gây cache stampede hoặc trả dữ liệu cũ. Khi payment provider rate-limit, retry mạnh hơn có thể làm tình hình tệ hơn.

### 3.3. Phân tích theo failure mode

| Failure mode | Triệu chứng | Rủi ro nếu tiếp tục hoạt động | Kiểm soát cần xem xét |
|---|---|---|---|
| Timeout dependency | Request chờ lâu, thread/connection bị giữ. | Exhaustion và retry storm. | Deadline, circuit breaker, bulkhead, queue có giới hạn. |
| Data stale | Cache/replica trả giá trị cũ. | Quyết định nghiệp vụ sai. | Freshness limit, read-only, cảnh báo stale và từ chối thao tác nhạy cảm. |
| Provider rate limit | 429/503 tăng. | Retry làm tăng tải và duplicate. | Retry budget, backoff, pending state và provider status. |
| Region outage | Một vùng không phục vụ. | Failover quá tải hoặc dữ liệu lệch. | Capacity check, routing, consistency và failback plan. |
| Message broker unavailable | Producer/consumer không tiến triển. | Mất message hoặc backlog không giới hạn. | Durable buffer, producer backpressure và queue bound. |
| Identity provider unavailable | Không xác thực được principal. | Bỏ qua auth có thể tạo rủi ro nghiêm trọng. | Giữ fail-closed cho thao tác nhạy cảm; break-glass theo policy. |
| KMS/secret store unavailable | Không lấy được secret/key. | Không thể xử lý hoặc decrypt dữ liệu. | Cache key/secret an toàn nếu được thiết kế; recovery access và key policy. |
| Observability outage | Không có metric/log mới. | Quyết định dựa trên dữ liệu thiếu. | Synthetic probe, fallback telemetry và giới hạn thao tác rủi ro. |

## 4. Thiết kế degraded mode

Một degraded mode cần được mô tả như một chế độ vận hành có state, điều kiện vào, hành vi, giới hạn và điều kiện thoát. Thiết kế nên ưu tiên bảo vệ tính toàn vẹn dữ liệu, an toàn người dùng và khả năng phục hồi.

### 4.1. Nguyên tắc thiết kế

- **Fail safe:** khi không thể xác minh điều kiện an toàn, từ chối hoặc giới hạn thao tác có rủi ro cao.
- **Preserve correctness:** không tạo dữ liệu hoặc side effect mà hệ thống không thể đối soát.
- **Bound resource usage:** giới hạn queue, retry, cache, concurrency và manual workload.
- **Make state visible:** người dùng và operator biết service đang ở degraded mode.
- **Keep critical path small:** ưu tiên hành trình quan trọng và tắt chức năng phụ.
- **Time-bound:** có thời hạn, review interval và escalation nếu kéo dài.
- **Reversible where possible:** có cách quay lại normal mode hoặc chuyển sang phương án khác.
- **Auditable:** mọi quyết định, thao tác thủ công và ngoại lệ đều có record.

### 4.2. Ma trận chức năng trong degraded mode

| Chức năng | Normal mode | Degraded mode | Điều kiện an toàn |
|---|---|---|---|
| Đăng nhập | Xác thực qua identity provider. | Có thể giữ session hiện tại trong thời hạn policy; không bỏ qua xác thực mới. | Session/token còn hợp lệ, revoke và risk check vẫn hoạt động. |
| Đọc dữ liệu | Đọc từ primary/replica. | Đọc cache hoặc replica với freshness indicator. | Dữ liệu nằm trong freshness limit và không dùng cho quyết định nhạy cảm. |
| Ghi giao dịch | Ghi và xác nhận ngay. | Nhận intent/pending hoặc từ chối có thông báo. | Durable storage, idempotency, expiry và reconciliation đã được thử. |
| Payment | Authorization và capture theo flow chuẩn. | Không tự ý capture offline nếu không có hợp đồng cho phép. | Provider reference, idempotency và quy tắc xử lý trạng thái không rõ. |
| Notification | Gửi đồng bộ hoặc qua provider. | Lưu outbox và gửi sau. | Outbox durable, retry có giới hạn và không gửi trùng. |
| Báo cáo | Dữ liệu gần real-time. | Tạm dừng hoặc hiển thị thời điểm dữ liệu cuối. | Không trình bày dữ liệu stale như dữ liệu hiện tại. |
| Admin action | Thực hiện theo approval flow. | Có thể chuyển sang quy trình break-glass. | Dual control, audit, thời hạn và hậu kiểm. |

### 4.3. State machine cho service mode

Một service có thể dùng các trạng thái như:

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Degraded: Trigger được xác nhận
    Degraded --> Restricted: Guardrail degraded bị vượt
    Restricted --> Recovering: Dependency/guardrail ổn định
    Degraded --> Recovering: Recovery criteria đạt
    Recovering --> Normal: Validation và approval đạt
    Recovering --> Degraded: Kiểm tra phục hồi thất bại
    Restricted --> Incident: Rủi ro vượt giới hạn an toàn
    Incident --> Recovering: Có recovery plan được duyệt
```

State machine là ví dụ. Tên trạng thái, trigger, transition và quyền quyết định cần phù hợp với incident taxonomy và architecture của service.

### 4.4. Mô tả mỗi mode bằng contract

Mỗi mode nên có một record với:

- Mode ID, version và owner.
- Failure condition/trigger và nguồn tín hiệu.
- Các chức năng được giữ, tắt hoặc thay thế.
- Data semantics: freshness, consistency, write behavior và expiry.
- Capacity limit, rate limit, queue bound và thời gian tối đa.
- Security/access policy và audit requirement.
- User-facing behavior/message.
- Monitoring/alert và escalation.
- Điều kiện exit, validation và rollback.
- Approval, review date và expiry.

## 5. Các chiến lược thay thế phổ biến

### 5.1. Read-only mode

Read-only mode giữ khả năng truy vấn trong khi tạm dừng ghi. Phù hợp khi write path không an toàn nhưng dữ liệu hiện có vẫn đáng tin cậy.

Điều cần xác minh:

- Tất cả write endpoint, background job và admin action đều bị chặn đúng cách.
- Cache/replica có freshness phù hợp và hiển thị thời điểm cập nhật.
- Không có write side effect ẩn từ lazy update, audit hoặc event handler.
- Người dùng nhận thông báo rõ thao tác nào bị tạm dừng.
- Có kế hoạch xử lý request đã gửi trước khi mode được kích hoạt.

Không dùng read-only nếu dữ liệu đọc có thể sai hoặc stale đến mức gây quyết định nguy hiểm.

### 5.2. Cache fallback

Cache fallback có thể duy trì read path khi database hoặc upstream chậm. Phải xác định cache key, TTL, freshness objective, invalidation và behavior khi cache miss.

Guardrail:

- Hiển thị dữ liệu có timestamp hoặc freshness indicator khi phù hợp.
- Không dùng stale cache cho authorization, balance, inventory reservation hoặc quyết định cần dữ liệu hiện thời nếu chưa có policy.
- Giới hạn stale window và số request.
- Tránh cache stampede khi dependency phục hồi.
- Không ghi vào cache như thể đã commit vào system of record.
- Theo dõi hit/miss, age, eviction và fallback usage.

### 5.3. Queue-and-process-later

Có thể nhận yêu cầu và xử lý sau nếu nghiệp vụ cho phép trì hoãn. Cần durable queue/outbox, idempotency, deadline, capacity limit và trạng thái pending rõ ràng.

Điều kiện tối thiểu:

- Message được ghi bền vững trước khi trả lời đã nhận.
- Client retry không tạo intent trùng.
- Queue có quota/limit và backpressure khi gần đầy.
- Có thứ tự xử lý hoặc sequence check nếu nghiệp vụ cần.
- Message hết hạn được xử lý theo policy.
- Người dùng không bị thông báo “hoàn tất” khi mới chỉ được nhận.
- Có reconciliation và notification khi kết quả cuối cùng khác dự kiến.

Nếu không thể bảo đảm durable acceptance, phải từ chối request hoặc hướng dẫn kênh thay thế được duyệt.

### 5.4. Manual workaround

Quy trình thủ công có thể duy trì một phần nghiệp vụ khi automation hỏng. Nhưng thao tác thủ công thường có throughput thấp và nguy cơ sai sót cao hơn.

Thiết kế cần:

- Form hoặc biểu mẫu chuẩn có unique reference.
- Người tạo và người kiểm tra tách biệt khi thao tác critical.
- Kiểm tra quyền, tenant và dữ liệu đầu vào.
- Idempotency/deduplication để tránh nhập trùng.
- Hạn mức số lượng và thời gian làm việc.
- Nhật ký ai làm gì, lúc nào, dựa trên bằng chứng nào.
- Quy trình nhập lại/reconcile vào hệ thống chính sau phục hồi.
- Hướng dẫn hủy/compensate khi request đã hết hạn.

Không dùng spreadsheet cá nhân hoặc tin nhắn tự do làm system of record cho giao dịch critical nếu chưa có kiểm soát truy cập, audit và đối soát.

### 5.5. Feature degradation và feature flag

Feature flag có thể tắt chức năng không thiết yếu để bảo vệ critical path. Flag cần owner, default an toàn, scope, expiry và audit. Không để flag tạm thời tồn tại vĩnh viễn hoặc có trạng thái khác nhau không kiểm soát giữa region.

Trước khi kích hoạt:

- Xác minh flag có thể áp dụng mà không cần deploy.
- Kiểm tra dependency và side effect bị thay đổi.
- Xác định user segment/tenant bị ảnh hưởng.
- Kiểm tra flag có thể bật lại an toàn không.
- Ghi thông báo người dùng và support guidance.

### 5.6. Failover sang region hoặc provider khác

Failover có thể duy trì service khi region/provider chính mất khả năng phục vụ. Trước khi chuyển:

- Kiểm tra capacity dự phòng ở peak/incident traffic.
- Xác minh data replication lag và consistency model.
- Xác định primary/leader authority để tránh split-brain.
- Kiểm tra DNS, routing, certificate, secret và identity.
- Định nghĩa traffic shift từng bước và stop criteria.
- Xác minh backup/restore và quyền truy cập ở vùng đích.
- Chuẩn bị failback và data reconciliation.

Không failover chỉ vì một health check lỗi nếu chưa xác định vùng đích đủ khả năng và trạng thái dữ liệu an toàn. Failover có thể biến một lỗi cục bộ thành outage toàn hệ thống nếu capacity dự phòng không đủ.

### 5.7. Store-and-forward cho notification/integration

Notification hoặc webhook có thể được lưu để gửi lại sau khi provider phục hồi. Cần outbox, retry budget, idempotency hoặc deduplication, expiry và dead-letter handling. Không gửi hàng loạt ngay khi provider phục hồi nếu có thể gây rate-limit hoặc spam người dùng.

## 6. Bảo vệ dữ liệu và giao dịch trong chế độ suy giảm

Đây là phần quan trọng nhất của nhiều degraded mode. Nếu service không biết một thao tác đã commit hay chưa, không nên tạo một side effect mới chỉ để làm người dùng thấy tiến trình tiếp tục.

### 6.1. Xác định consistency requirement

Với mỗi dữ liệu/operation, ghi:

- System of record.
- Consistency model và mức stale tối đa.
- Có cho phép eventual consistency không?
- Có cần ordering theo entity/sequence không?
- Idempotency key và duplicate policy.
- Deadline/expiry và business state transition.
- Reconciliation source và owner.

### 6.2. Tách accepted, pending và completed

Một request có thể được nhận vào durable queue nhưng chưa hoàn tất nghiệp vụ. API/UI phải phân biệt:

- **Rejected:** request không được nhận; người dùng cần hành động khác.
- **Accepted/Pending:** đã ghi nhận bền vững, đang chờ xử lý.
- **Processing:** đang được xử lý, kết quả chưa cuối cùng.
- **Completed:** kết quả đã được xác nhận ở system of record.
- **Failed/Expired:** không thể hoàn tất; cần thông báo hoặc compensation.

Không trả trạng thái completed khi chỉ ghi được message vào queue. Nếu response bị timeout, client cần truy vấn bằng request reference/idempotency key trước khi gửi lại.

### 6.3. Bảo vệ payment và giao dịch tài chính

Nếu provider không phản hồi, trạng thái giao dịch có thể là unknown. Không gửi charge mới với idempotency key khác. Tra cứu theo provider reference/key, giữ trạng thái pending, đối soát webhook/statement và xử lý theo payment state machine.

Các kiểm soát cần có:

- Unique business transaction reference.
- Idempotency key ổn định qua retry.
- Provider status query hoặc reconciliation feed.
- Dual control cho manual adjustment/refund.
- Audit log và giới hạn quyền.
- Không ghi nhận hoàn tất trước khi có xác nhận authoritative.

### 6.4. Backlog và giới hạn dữ liệu chờ xử lý

Queue có thể tích lũy nhanh hơn năng lực xử lý sau phục hồi. Tính ước lượng:

\[
Backlog\ growth = Arrival\ rate - Processing\ rate
\]

Nếu arrival rate là 120 message/giây và processing rate là 80 message/giây, backlog tăng khoảng 40 message/giây. Với queue limit, cần xác định lúc nào backpressure hoặc reject được kích hoạt để tránh cạn storage.

Đặt giới hạn theo count, bytes, age và tenant fairness. Cần có policy khi queue gần đầy: giảm nhận mới, ưu tiên critical event, từ chối có thông báo hoặc chuyển sang kênh thay thế đã phê duyệt.

### 6.5. Reconciliation sau khi dependency phục hồi

Trước khi xóa backlog hoặc mở lại ghi:

- Đối chiếu accepted/pending request với system of record.
- Tìm duplicate, missing event và unknown outcome.
- Replay theo checkpoint với idempotency.
- Xác minh sequence/order và deadline.
- Xử lý expired request và compensation.
- Kiểm tra data invariant, balance và aggregate.
- Ghi số lượng thành công, thất bại, pending và ngoại lệ.

## 7. Capacity và giới hạn của chế độ thay thế

Một workaround thường có năng lực thấp hơn đường chính. Nếu không tính capacity, giải pháp có thể hoạt động vài phút rồi trở thành nguồn gây outage mới.

### 7.1. Capacity assessment

Ước lượng:

- Peak arrival rate và burst.
- Processing throughput ở degraded mode.
- Queue/storage headroom và thời gian đến khi đầy.
- Manual processing capacity theo ca.
- Region/provider failover capacity.
- Database connection, CPU, memory và network.
- Catch-up rate cần để drain backlog sau phục hồi.

### 7.2. Giới hạn và admission control

Degraded mode nên có quota, concurrency limit, rate limit hoặc admission control. Khi chạm ngưỡng, cần hành động xác định: reject, defer, shed optional traffic hoặc chuyển restricted mode.

Không chấp nhận vô hạn request pending nếu không có storage, retention, owner và thời gian xử lý. Giới hạn phải được truyền đạt để người dùng không hiểu nhầm request đã được hoàn tất.

### 7.3. Catch-up capacity sau gián đoạn

Khi dependency phục hồi, hệ thống phải vừa xử lý traffic mới vừa drain backlog. Nếu chỉ dùng toàn bộ capacity cho backlog, người dùng mới có thể tiếp tục bị ảnh hưởng; nếu chỉ ưu tiên traffic mới, backlog cũ có thể không bao giờ được xử lý.

Định nghĩa:

- Tỷ lệ capacity dành cho traffic mới và backlog.
- Priority theo age, business criticality và deadline.
- Rate limit khi gọi provider/downstream.
- Thời gian mục tiêu để backlog trở về normal.
- Điều kiện pause replay nếu SLI/SLO xấu đi.

## 8. Security, privacy và compliance trong workaround

Quy trình thay thế không được trở thành đường vòng bỏ qua kiểm soát bảo mật. Manual process hoặc degraded mode thường làm tăng quyền tạm thời và số người tham gia, vì vậy cần kiểm soát rõ.

### 8.1. Identity và authorization

- Giữ xác thực và authorization cho hành động nhạy cảm.
- Không dùng shared account hoặc credential cá nhân không được phê duyệt.
- Dùng break-glass có approval, time limit và audit.
- Duy trì tenant isolation và least privilege.
- Thu hồi quyền tạm thời khi mode kết thúc.

### 8.2. Data handling

- Chỉ thu thập dữ liệu tối thiểu cần thiết.
- Mã hóa dữ liệu lưu/chuyển theo policy.
- Giới hạn quyền truy cập biểu mẫu, export và queue.
- Mask dữ liệu nhạy cảm trong ticket/chat/log.
- Áp dụng retention và secure disposal sau khi nhập lại dữ liệu.

### 8.3. Audit và separation of duties

Với giao dịch critical, người nhập và người phê duyệt nên tách biệt khi policy yêu cầu. Lưu actor, timestamp, reason, reference, before/after và approval. Không cho phép sửa record thủ công mà không có audit trail.

## 9. Kích hoạt degraded mode và điều phối quyết định

Degraded mode cần được kích hoạt theo trigger và quyền hạn rõ ràng. Tránh cả hai cực: bật quá sớm gây giảm chức năng không cần thiết, hoặc bật quá muộn khiến sự cố lan rộng.

### 9.1. Trigger kích hoạt

Ví dụ:

- Dependency critical không khả dụng hoặc latency vượt timeout budget.
- Error budget burn/SLI vi phạm đến mức cần bảo vệ critical path.
- Queue age/backlog dự báo vượt deadline hoặc storage limit.
- Region chính mất khả năng phục vụ và failover đã được xác minh.
- Data consistency không đủ để thực hiện write operation.
- Provider rate limit kéo dài và retry budget cạn.
- Security incident buộc phải tắt chức năng hoặc cô lập thành phần.
- Control plane/telemetry lỗi khiến thao tác thường không còn an toàn.

### 9.2. Ai có quyền kích hoạt?

| Vai trò | Trách nhiệm |
|---|---|
| On-call/operator | Phát hiện, xác minh tín hiệu, đề xuất mode và thực hiện bước đã được ủy quyền. |
| Incident commander | Điều phối incident, đánh giá trigger và ra quyết định theo authority matrix. |
| Service owner | Chấp nhận phạm vi degraded service và tác động tới người dùng. |
| Data owner | Phê duyệt thay đổi write behavior, replay hoặc reconciliation. |
| Security owner | Xác nhận guardrail/security exception khi có liên quan. |
| Business owner | Chấp nhận ảnh hưởng nghiệp vụ, manual capacity và thông điệp khách hàng. |
| Dependency owner | Xác nhận tình trạng upstream/downstream và recovery estimate. |

Quy trình khẩn cấp có thể cho phép on-call kích hoạt một mode đã phê duyệt trước mà không cần chờ đủ mọi bên. Trường hợp đó phải có post-activation notification, audit và thời hạn review.

### 9.3. Activation checklist

- Xác nhận failure mode và phạm vi ảnh hưởng.
- Chọn degraded mode đúng với failure mode.
- Xác minh precondition, dependency và capacity của mode thay thế.
- Kiểm tra data semantics và side effect.
- Ghi incident/change record và người quyết định.
- Bật feature flag/routing/config theo runbook.
- Xác minh behavior thực tế và user-facing message.
- Bật dashboard/alert cho degraded mode.
- Thông báo support/stakeholder theo audience.
- Đặt thời điểm review tiếp theo và expiry.

## 10. Theo dõi và vận hành trong degraded mode

Khi mode đã kích hoạt, cần giám sát cả chất lượng còn lại lẫn rủi ro do workaround tạo ra.

### 10.1. Metric cần theo dõi

| Nhóm | Metric/Signal | Câu hỏi vận hành |
|---|---|---|
| Service health | Availability, error, latency, saturation. | Critical path còn phục vụ được không? |
| Degraded usage | Request theo mode, feature disabled, fallback count. | Bao nhiêu người dùng bị ảnh hưởng? |
| Data freshness | Cache age, replica lag, stale read count. | Dữ liệu có vượt freshness limit không? |
| Pending work | Queue depth, oldest age, backlog growth. | Có nguy cơ quá hạn hoặc đầy storage không? |
| Manual operation | Requests per operator, processing time, error/rework. | Quy trình thủ công có quá tải hoặc sai sót không? |
| Dependency | Provider status, timeout, rate-limit, retry. | Dependency đã phục hồi đủ ổn định chưa? |
| Integrity | Duplicate, unknown outcome, reconciliation mismatch. | Có giao dịch cần điều tra hoặc bù không? |
| Security | Break-glass use, access change, audit event. | Có quyền tạm thời hoặc đường truy cập bất thường không? |

### 10.2. Alert cho mode suy giảm

Alert cần phản ánh:

- Degraded mode được kích hoạt ngoài dự kiến hoặc kéo dài quá thời hạn.
- Queue/backlog tăng nhanh hoặc oldest age vượt deadline.
- Cache age vượt freshness limit.
- Manual queue vượt capacity theo ca.
- Fallback error rate hoặc failure rate tăng.
- Failover region gần chạm capacity.
- Reconciliation mismatch/duplicate vượt tolerance.
- Break-glass hoặc exception sắp hết hạn.
- Dependency đã phục hồi nhưng mode chưa được review.

Mỗi alert cần owner, runbook và action. Không page chỉ vì mode đang active nếu đó là trạng thái đã được phê duyệt; nhưng cần alert nếu guardrail của mode bị vi phạm.

### 10.3. Review interval và expiry

Mode cần review theo chu kỳ phù hợp với severity và tốc độ thay đổi. Mỗi lần review cập nhật:

- Dependency status và recovery estimate.
- Impact/user count và function limitation.
- Capacity/backlog/freshness.
- Data integrity và security status.
- Mitigation/workaround hiệu quả hay không.
- Có nên tiếp tục, chuyển mode hoặc dừng nhận request.
- Người quyết định và thời điểm review tiếp theo.

Không để degraded mode hoạt động vô thời hạn. Nếu cần gia hạn, ghi lý do, risk acceptance, owner và expiry mới.

## 11. Truyền thông cho người dùng và đội hỗ trợ

Thông điệp phải mô tả chính xác điều gì vẫn hoạt động, điều gì bị hạn chế và người dùng nên làm gì. Tránh hứa thời gian phục hồi nếu chưa có thông tin đáng tin cậy.

### 11.1. Audience và nội dung

| Audience | Nội dung cần biết |
|---|---|
| End user | Chức năng bị hạn chế, request có được nhận không, trạng thái pending và cách kiểm tra kết quả. |
| Customer support | Câu trả lời chuẩn, cách tra cứu reference, khi nào chuyển escalation. |
| Internal operations | Mode, trigger, guardrail, owner, manual queue và review interval. |
| Business owner | Impact, throughput giới hạn, backlog, risk và quyết định cần đưa ra. |
| Dependency/provider team | Triệu chứng, request/reference, thời điểm và tác động liên quan. |
| Security/compliance | Thay đổi quyền, data handling, audit và exception. |

### 11.2. Mẫu thông báo degraded mode

```text
Service: <service>
Status: Operating with limitations
Effective from: <timestamp and timezone>

Available:
- <functions that remain available>

Limited or unavailable:
- <functions and affected scope>

Request handling:
- <rejected / accepted-pending / read-only / delayed>
- Reference/status lookup: <approved channel>

User guidance:
- <safe action; avoid retrying if outcome is unknown>

Next update:
- <time/channel>
```

### 11.3. Hướng dẫn support

Support cần biết cách nhận diện request đã được nhận hay chưa, cách tra cứu bằng reference, trường hợp nào không được retry, cách xử lý khách hàng có giao dịch không rõ trạng thái và khi nào cần escalation. Không yêu cầu khách hàng gửi lại thông tin nhạy cảm qua kênh không an toàn.

## 12. Thoát khỏi degraded mode và phục hồi bình thường

Dependency vừa trả lời thành công không có nghĩa đã sẵn sàng nhận toàn bộ traffic hoặc backlog. Exit cần có tiêu chí kỹ thuật và nghiệp vụ, đồng thời chuyển trạng thái theo bước.

### 12.1. Exit criteria

- Dependency chính ổn định trong observation window phù hợp.
- Capacity đủ cho traffic mới và catch-up backlog.
- SLI/SLO và error budget burn nằm trong recovery threshold.
- Data freshness/consistency đáp ứng yêu cầu.
- Pending transaction đã được xử lý hoặc có kế hoạch đối soát.
- Queue/job có checkpoint, retry và DLQ rõ ràng.
- Security control, credential và permission trở lại trạng thái được duyệt.
- Manual workaround đã dừng nhận request mới và nhập/reconcile phần còn lại.
- Feature flag/routing/config có thể chuyển về normal mode an toàn.
- Owner bắt buộc xác nhận và người quyết định phê duyệt exit.

### 12.2. Exit theo wave

1. Xác minh dependency và recovery state.
2. Giữ degraded mode trong lúc thử synthetic/functional journey.
3. Mở một phần traffic hoặc một nhóm tenant/region.
4. Quan sát SLI, capacity, queue và data integrity.
5. Tăng traffic theo wave khi guardrail đạt.
6. Resume consumer/batch với rate limit và checkpoint.
7. Nhập/reconcile manual record và đóng kênh thay thế theo kế hoạch.
8. Gỡ feature flag/mitigation sau khi xác minh.
9. Theo dõi heightened monitoring và đặt reopen criteria.

### 12.3. Failback sau failover

Failback về region/provider chính có thể phức tạp hơn failover. Cần xác minh replication direction, data divergence, write authority, DNS TTL, session affinity và capacity. Không bật lại primary cũ nếu có nguy cơ split-brain hoặc hai nơi cùng nhận write không được kiểm soát.

### 12.4. Đóng mode và follow-up

Ghi thời điểm kết thúc, trạng thái backlog, số lượng giao dịch xử lý thủ công, exception còn lại, quyền tạm thời đã thu hồi và owner của action item. Giữ audit trail và review hiệu quả của mode sau sự kiện.

## 13. Manual operation: kiểm soát từ đầu đến cuối

Manual workaround có thể giúp duy trì nghiệp vụ, nhưng cũng tạo một hệ thống song song dễ mất kiểm soát. Cần thiết kế quy trình rõ ràng và có giới hạn.

### 13.1. Intake và xác thực

- Mỗi request có reference duy nhất.
- Xác minh danh tính, quyền và tenant.
- Validate dữ liệu bắt buộc và business precondition.
- Kiểm tra request trùng bằng idempotency key hoặc business reference.
- Ghi timestamp, người tiếp nhận và nguồn yêu cầu.

### 13.2. Approval và thực thi

- Xác định thao tác nào cần dual approval.
- Phân quyền theo least privilege.
- Dùng form/queue có audit thay vì ghi chú rời rạc.
- Kiểm tra giới hạn amount, volume hoặc loại giao dịch.
- Ghi before/after, actor, approver và evidence.
- Tách người tạo với người phê duyệt cho thao tác critical khi policy yêu cầu.

### 13.3. Đối soát và đóng yêu cầu

- Cập nhật kết quả cuối vào system of record.
- Liên kết manual reference với transaction ID chính thức.
- Xử lý duplicate, expired hoặc rejected request.
- Xác nhận người dùng đã nhận trạng thái cuối.
- Lưu hồ sơ theo retention policy.
- Hủy file tạm hoặc quyền truy cập khi không còn cần.

### 13.4. Giới hạn manual capacity

Ước lượng số request mỗi operator xử lý an toàn mỗi giờ, thời gian nghỉ/đổi ca, error/rework rate và số request đang chờ. Khi gần capacity, cần giảm intake, ưu tiên theo business criticality hoặc từ chối có hướng dẫn. Không tăng quota chỉ vì backlog tăng nếu không có nhân lực và kiểm soát bổ sung.

## 14. Rehearsal và kiểm thử degraded mode

Một mode chưa được thử có thể thất bại do flag không áp dụng, cache stale, queue đầy, manual team không đủ người hoặc exit path không hoạt động.

### 14.1. Loại diễn tập

- Tabletop để kiểm tra trigger, quyền quyết định, communication và escalation.
- Functional test trong staging để kiểm tra flag, read-only, queue và fallback.
- Failover exercise để xác minh routing, capacity và consistency.
- Manual workflow rehearsal để đo throughput và lỗi nhập liệu.
- Recovery/failback rehearsal để kiểm tra thoát mode và reconciliation.
- Game day/fault injection trong phạm vi đã phê duyệt để kiểm tra end-to-end.

### 14.2. Tình huống nên thử

| Tình huống | Hành vi cần xác minh |
|---|---|
| Database read path chậm | Cache fallback, freshness limit và read-only behavior. |
| Write database unavailable | Reject/pending policy, durable acceptance và user message. |
| Payment provider rate-limit | Circuit breaker, idempotency, pending state và reconciliation. |
| Message broker unavailable | Backpressure, durable outbox và queue capacity. |
| Region failover | Capacity, routing, data authority và failback. |
| Manual process overload | Admission control, prioritization, shift handover và audit. |
| Identity provider unavailable | Fail-closed behavior và break-glass control. |
| Telemetry unavailable | Fallback signal, uncertainty handling và stop criteria. |
| Dependency phục hồi nhưng backlog lớn | Catch-up capacity, rate limit và SLO protection. |
| Degraded mode quá hạn | Escalation, risk review và quyết định gia hạn/dừng. |

### 14.3. Tiêu chí rehearsal đạt

- Trigger được phát hiện và mode kích hoạt đúng thẩm quyền.
- Chức năng được giữ/tắt đúng như contract.
- Không vi phạm data/security invariant.
- Capacity/queue/manual workload nằm trong giới hạn.
- Người dùng và support nhận đúng thông tin.
- Monitoring cảnh báo khi guardrail bị vượt.
- Exit/failback hoàn tất và reconciliation đạt.
- Gap có owner, due date và retest.

## 15. Ví dụ xuyên suốt: Checkout hoạt động khi Payment Provider gián đoạn

Giả sử Payment Provider chính bắt đầu trả timeout và 429. Checkout Service vẫn có thể đọc catalog, kiểm tra một số thông tin không nhạy cảm và tạo intent pending, nhưng không thể xác nhận thanh toán.

### 15.1. Kích hoạt mode

On-call xác nhận provider degradation qua error rate, latency và status channel. Incident commander kích hoạt mode `payment-pending` theo playbook đã phê duyệt. Checkout giữ idempotency key, ghi intent bền vững và trả trạng thái pending; không gửi charge mới với key khác.

### 15.2. Giới hạn hoạt động

- Tắt auto-retry không có giới hạn.
- Giới hạn số intent pending và tuổi tối đa.
- Giữ catalog read path với freshness indicator.
- Không xác nhận đơn đã thanh toán trước provider confirmation.
- Hướng dẫn support tra cứu theo order/payment reference.
- Alert khi queue gần đầy hoặc pending age vượt deadline.

### 15.3. Theo dõi và đối soát

Payment operations tra cứu provider reference và webhook. Giao dịch có trạng thái unknown được đối soát trước khi retry. Queue xử lý kết quả theo idempotency key; các request hết hạn chuyển sang trạng thái cần hỗ trợ hoặc compensation theo business policy.

### 15.4. Thoát mode

Khi provider ổn định trong observation window, nhóm thử sandbox/synthetic flow, xác nhận quota và capacity, sau đó mở traffic theo wave. Pending transaction được xử lý có giới hạn, support nhận danh sách ngoại lệ và incident commander xác nhận exit. Chỉ khi reconciliation đạt mới bật lại toàn bộ flow tự động.

## 16. Hồ sơ mode và runbook

Mỗi degraded mode nên có tài liệu riêng, dễ tìm từ alert catalog và service overview. Runbook cần nêu trigger, precondition, thao tác, guardrail, verification và exit.

### 16.1. Mẫu degraded mode specification

```yaml
degraded_mode:
  id: checkout-payment-pending-v1
  service: checkout
  owner: checkout-service-owner
  purpose: preserve_order_intake_during_payment_provider_outage
  trigger:
    signals:
      - payment_provider_timeout_rate
      - payment_provider_429_rate
    activation_policy: incident_commander_approval
  behavior:
    available:
      - catalog_read
      - cart_read
      - order_intent_acceptance
    limited:
      - payment_confirmation
    disabled:
      - unbounded_payment_retry
  data_policy:
    pending_state_required: true
    idempotency_key_required: true
    max_pending_age: "2h"
    reconcile_before_completion: true
  guardrails:
    max_pending_count: 5000
    max_intake_per_second: 40
    stop_on_storage_headroom_below: "20%"
  communications:
    user_status: payment_pending
    support_runbook: runbooks/checkout-payment-pending
  exit:
    provider_stable_window: "30m"
    reconciliation_required: true
    approval: service_owner_and_incident_commander
  review:
    interval: "15m"
    expiry: "4h"
```

Đây là mẫu cấu trúc, không phải cấu hình khuyến nghị. Trigger, pending age, count, rate, storage headroom và review interval phải dựa trên SLO, capacity, provider contract và business policy.

### 16.2. Mẫu degraded mode runbook

```text
Mode ID / version:
Service / environment:
Owner / approver:

Activation:
- Trigger and evidence:
- Preconditions:
- Decision authority:
- Change/incident reference:

Behavior:
- Available functions:
- Limited/disabled functions:
- Data freshness/consistency:
- Queue/manual process limits:
- User/support message:

Operations:
- Dashboard and alerts:
- Review interval:
- Escalation contacts:
- Stop conditions:

Exit:
- Dependency recovery criteria:
- Data reconciliation:
- Traffic/worker resume sequence:
- Approval:
- Reopen criteria:

Evidence:
- Activation record:
- Review log:
- Exit validation:
- Residual risk/action owner:
```

## 17. Bằng chứng cần có trong hồ sơ ORR

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Business criticality | Critical journey, function tier và impact analysis. | Biết điều gì phải duy trì và điều gì có thể trì hoãn. |
| Dependency | Dependency map, owner và failure mode. | Fallback gắn với rủi ro thực tế. |
| Degraded mode contract | Mode specification, state machine, limits và expiry. | Hành vi trong mode có định nghĩa rõ. |
| Data safety | Consistency/freshness, idempotency, queue và reconciliation policy. | Không tạo mất/trùng/sai giao dịch. |
| Capacity | Queue/storage/manual/failover/catch-up capacity. | Workaround không tạo overload mới. |
| Security | Access, approval, audit, privacy và break-glass. | Mode thay thế không bỏ qua kiểm soát. |
| Activation/exit | Trigger, authority, stop, exit và failback criteria. | Biết khi nào vào/ra mode và ai quyết định. |
| Monitoring | Dashboard, degraded metrics, alert và review cadence. | Mode có thể được giám sát khi đang hoạt động. |
| Communications | User/support/business templates và escalation. | Người dùng hiểu đúng trạng thái và hành động. |
| Rehearsal | Tabletop, functional, failover, manual và recovery test. | Phương án đã được thử. |
| Ownership | Service/data/security/business owner và backup. | Có người chịu trách nhiệm trong suốt mode. |
| Exit evidence | Reconciliation, SLI/SLO, cleanup và residual risk. | Có thể trở về normal mode an toàn. |

Evidence cần ghi môi trường, mode version, service, timestamp/timezone, người thực hiện, reviewer, test scope và giới hạn. Không đưa secret, credential hoặc dữ liệu cá nhân vào runbook/ORR; dùng reference có kiểm soát.

## 18. Điều kiện nghiệm thu cho degraded operation

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| CONT-CRIT-01 | Critical journey và chức năng có thể trì hoãn được phân loại. | Business impact/function map. |
| CONT-DEP-02 | Dependency failure mode và owner được xác định. | Dependency map và failure analysis. |
| CONT-MODE-03 | Degraded mode có contract, state, behavior, limit và expiry. | Mode specification và runbook. |
| CONT-DATA-04 | Data consistency, freshness, idempotency và reconciliation được bảo vệ. | Data policy, test và reconciliation evidence. |
| CONT-CAP-05 | Queue, storage, failover và manual capacity có giới hạn. | Capacity test và guardrail configuration. |
| CONT-SEC-06 | Authorization, audit, privacy và break-glass vẫn được kiểm soát. | Access/security review và exercise record. |
| CONT-ACT-07 | Trigger, approval, stop criteria và escalation hoạt động. | Tabletop/activation test. |
| CONT-OBS-08 | Degraded mode có dashboard, alert và review interval. | Monitoring/notification test. |
| CONT-COM-09 | User/support communication và manual guidance đã sẵn sàng. | Message template và support rehearsal. |
| CONT-EXIT-10 | Exit/failback có dependency, data và traffic validation. | Recovery rehearsal và reconciliation result. |
| CONT-OWN-11 | Owner, backup và quyền quyết định được xác định. | RACI/contact matrix và approval record. |
| CONT-ORR-12 | Evidence và residual risk được ghi nhận. | ORR evidence register và sign-off. |

Các giới hạn về thời gian, freshness, queue size, throughput và mức degraded service phải được xác định theo SLO, RTO/RPO, business impact và policy. Không dùng con số minh họa trong bài làm cấu hình chung. Nếu chưa chứng minh được data safety, security hoặc capacity, không kích hoạt workaround tương ứng cho production.

## 19. Những lỗi thường gặp

**Gọi mọi fallback là degraded mode.** Không có giới hạn hoặc exit criteria nên trạng thái tạm thời kéo dài. Viết mode contract rõ ràng.

**Tiếp tục ghi khi system of record không sẵn sàng.** Có thể tạo dữ liệu không nhất quán. Chỉ nhận pending khi có durable storage, idempotency và reconciliation.

**Dùng cache stale cho quyết định nhạy cảm.** Inventory, balance hoặc authorization có thể sai. Đặt freshness limit và fail-safe.

**Retry vô hạn khi provider lỗi.** Retry storm làm tăng tải và duplicate. Dùng budget, backoff, jitter và pending state.

**Failover mà không kiểm tra capacity/data authority.** Vùng dự phòng quá tải hoặc split-brain. Kiểm tra capacity, replication và write authority.

**Dùng spreadsheet cá nhân cho manual operation.** Thiếu audit, access control và dedup. Dùng workflow có reference, approval và reconciliation.

**Không đặt giới hạn queue/backlog.** Storage cạn trước khi dependency phục hồi. Dùng admission control và alert theo age/bytes/count.

**Không nói rõ request đã được nhận hay hoàn tất.** Người dùng gửi lại và tạo duplicate. Tách accepted/pending/completed và cung cấp reference.

**Bỏ qua security khi chuyển sang thủ công.** Quy trình thay thế có thể tạo shared account hoặc quyền rộng. Giữ least privilege, dual control và audit.

**Không có review interval/expiry.** Degraded mode bị quên sau khi incident channel đóng. Đặt owner, expiry và escalation.

**Gỡ mitigation ngay khi dependency vừa sống lại.** Dependency có thể chưa ổn định hoặc backlog chưa drain. Dùng observation window và staged exit.

**Không diễn tập failback/manual process.** Phương án chỉ tồn tại trên giấy. Rehearsal và đo capacity thực tế.

## 20. Checklist trước ORR

- [ ] Critical journey và chức năng có thể trì hoãn được đã được phân loại.
- [ ] Dependency map có owner, failure mode và blast radius.
- [ ] Mỗi degraded mode có trigger, state, behavior, limit, expiry và exit criteria.
- [ ] Read-only/cache/queue/manual/failover strategy được chọn theo data semantics.
- [ ] Request accepted/pending/completed/rejected được phân biệt rõ.
- [ ] Idempotency, duplicate handling, deadline và reconciliation đã được thử.
- [ ] Cache freshness, queue/backlog và manual capacity có giới hạn.
- [ ] Admission control/backpressure có stop/reject behavior.
- [ ] Security, tenant isolation, audit và break-glass vẫn hoạt động.
- [ ] User/support/business communication đã được chuẩn bị.
- [ ] Dashboard/alert theo dõi degraded usage, data age, backlog và expiry.
- [ ] Có owner, backup, approval và review cadence.
- [ ] Failover/failback có capacity, consistency và routing validation.
- [ ] Manual workflow có reference, dual control, audit và reconciliation.
- [ ] Exit sequence có traffic wave, backlog catch-up và verification.
- [ ] Đã diễn tập activation, degraded operation và exit trong môi trường phù hợp.
- [ ] Residual risk và giới hạn chưa kiểm thử được ghi rõ.
- [ ] ORR evidence có mode version, timestamp, owner và kết quả xác minh.

Một phương án vận hành suy giảm sẵn sàng khi nhóm biết chính xác chức năng nào được duy trì, dữ liệu và giao dịch được bảo vệ ra sao, giới hạn capacity nào không được vượt, ai có quyền kích hoạt và điều kiện nào cho phép trở về bình thường. Workaround cần được diễn tập từ lúc kích hoạt đến lúc đối soát và thoát mode; nếu không chứng minh được an toàn dữ liệu, bảo mật hoặc năng lực, phải giới hạn hoặc từ chối thao tác. Những tiêu chí này giúp duy trì phần dịch vụ thiết yếu trong thời gian gián đoạn mà không tạo thêm rủi ro khó phục hồi.
