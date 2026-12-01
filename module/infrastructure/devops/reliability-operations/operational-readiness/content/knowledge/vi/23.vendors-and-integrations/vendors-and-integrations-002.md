# Đối chiếu cam kết của phụ thuộc với mục tiêu của dịch vụ

Một dịch vụ có thể được thiết kế với mục tiêu availability 99,95%, nhưng vẫn không đạt mục tiêu nếu một nhà cung cấp thanh toán, identity provider, DNS, database managed hoặc API bên ngoài chỉ cam kết mức thấp hơn hoặc có điều kiện loại trừ rộng. Ngược lại, nhà cung cấp có thể công bố SLA rất cao nhưng cách đo, cửa sổ bảo trì, giới hạn quota và thời gian hỗ trợ không phù hợp với hành trình nghiệp vụ mà dịch vụ cần bảo vệ.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Đối chiếu cam kết của phụ thuộc với mục tiêu của dịch vụ giúp đội ngũ hiểu rõ mức độ tin cậy thực tế của chuỗi cung cấp, xác định phần rủi ro mà tổ chức phải tự quản lý và chuẩn bị phương án khi dependency không đáp ứng kỳ vọng.

Bài học này hướng dẫn cách lập danh mục dependency và vendor, phân biệt SLA/SLI/SLO/OLA, chuyển cam kết hợp đồng thành giả định kỹ thuật, phân bổ availability và latency budget, đánh giá quota/capacity, RTO/RPO, support và maintenance, xác định trách nhiệm hai bên, xây dựng monitoring và fallback, quản lý bằng chứng hợp đồng, đồng thời đưa kết quả vào Operational Readiness Review (ORR).

## 1. Vì sao phải đối chiếu mục tiêu dịch vụ với cam kết của phụ thuộc?

Dependency có thể là một thành phần nội bộ, nền tảng dùng chung, nhà cung cấp SaaS, cloud service, API của đối tác hoặc một hệ thống ở tầng sâu hơn mà đội ngũ không trực tiếp quản lý. Mỗi dependency có phạm vi kiểm soát, cách đo và mức cam kết khác nhau.

Một dịch vụ thường phụ thuộc vào nhiều lớp:

- Runtime và nền tảng hạ tầng.
- DNS, network, load balancer và certificate.
- Identity provider và authorization service.
- Database, cache, object storage và message broker.
- API của đối tác hoặc nhà cung cấp bên ngoài.
- Dịch vụ thanh toán, email, SMS, bản đồ hoặc xác minh danh tính.
- Hệ thống nội bộ khác do team khác sở hữu.
- Nhà cung cấp phụ của vendor chính (fourth-party dependency).

Nếu một dependency critical có sự cố, dịch vụ phía trên có thể không hoàn thành nghiệp vụ dù ứng dụng vẫn chạy. Một API có availability tốt nhưng trả kết quả quá chậm, từ chối quota hoặc hỗ trợ incident không kịp thời vẫn có thể làm SLO của dịch vụ bị vi phạm.

### Các câu hỏi cần trả lời

- Mục tiêu dịch vụ của chúng ta là gì và được đo ở đâu?
- Dependency nào nằm trên critical path của nghiệp vụ?
- Vendor cam kết availability, latency, support hoặc recovery ở mức nào?
- Cam kết có cùng định nghĩa, cửa sổ đo và phạm vi với SLO nội bộ không?
- Những tình huống nào bị loại trừ khỏi SLA?
- Quota và capacity có đủ cho peak traffic và burst không?
- Khi vendor gặp sự cố, ai phát hiện, ai liên hệ và ai quyết định degraded mode?
- Có fallback, redundancy hoặc phương án rời vendor không?
- Những giả định nào chưa được chứng minh bằng test hoặc hợp đồng?

### Cam kết tốt không tự động tạo ra dịch vụ tin cậy

SLA là một phần của quan hệ thương mại và vận hành. Nó có thể quy định điều kiện dịch vụ, cách đo, loại trừ và remedy như service credit. Nó không tự động bảo đảm trải nghiệm người dùng, tính đúng đắn dữ liệu hoặc thời gian khôi phục của toàn bộ hệ thống.

Đội dịch vụ vẫn phải thiết kế timeout, retry, circuit breaker, capacity, observability, failover và quy trình ứng phó phù hợp với rủi ro của mình.

## 2. Phân biệt SLA, SLO, SLI và OLA

Các thuật ngữ này có liên quan nhưng phục vụ mục đích khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| SLI (Service Level Indicator) | Chỉ số đo trải nghiệm hoặc hành vi dịch vụ | Tỷ lệ giao dịch thanh toán thành công |
| SLO (Service Level Objective) | Mục tiêu nội bộ cho SLI trong một cửa sổ | 99,9% giao dịch đủ điều kiện hoàn tất trong 30 giây |
| SLA (Service Level Agreement) | Cam kết giữa các bên, thường có điều kiện và remedy | Vendor cam kết 99,9% monthly availability theo định nghĩa hợp đồng |
| OLA (Operational Level Agreement) | Cam kết phối hợp giữa các nhóm nội bộ | Platform phản hồi incident P1 trong 15 phút |

SLO có thể chặt hơn SLA để tổ chức có khoảng đệm trước khi vi phạm cam kết với khách hàng hoặc trước khi dependency gây tác động. OLA giúp các nhóm nội bộ phối hợp nhưng không thay thế hợp đồng với vendor.

### Kiểm tra định nghĩa trước khi so sánh

Không so sánh hai tỷ lệ availability nếu chúng dùng định nghĩa khác nhau. Cần đối chiếu:

- Thành phần hoặc endpoint được tính.
- Thành công/thất bại được định nghĩa thế nào.
- Cửa sổ đo: rolling window, calendar month hoặc một khoảng khác.
- Đơn vị đo: request, transaction, phút, tenant hay region.
- Mẫu traffic và điều kiện đủ tiêu chuẩn.
- Planned maintenance có bị loại trừ không.
- Lỗi do client, network, quota hoặc cấu hình có bị loại trừ không.
- Cách xử lý partial outage và degradation.
- Nguồn dữ liệu được dùng để xác nhận.

Ví dụ, vendor có thể tính availability của control plane nhưng không tính lỗi ở một API cụ thể, hoặc chỉ tính request tới endpoint do họ kiểm soát. SLI của dịch vụ nội bộ có thể đo toàn bộ hành trình người dùng và bao gồm lỗi do integration.

### Service credit không phải recovery plan

Service credit hoặc khoản bồi hoàn là remedy thương mại theo điều khoản. Nó không khôi phục giao dịch thất bại, không bù dữ liệu mất và không làm người dùng nhận được kết quả đúng hạn. Không dùng giá trị credit để thay thế đánh giá business impact hoặc phương án giảm thiểu.

## 3. Lập danh mục dependency và mức độ quan trọng

Đối chiếu cam kết chỉ hiệu quả khi biết dịch vụ phụ thuộc vào điều gì và dependency nằm ở đâu trong luồng nghiệp vụ.

### Dependency inventory

Với mỗi dependency, ghi:

- Tên dịch vụ/vendor và sản phẩm cụ thể.
- Owner nội bộ và contact vận hành.
- Provider account, region, endpoint hoặc tenant liên quan.
- Loại phụ thuộc: synchronous, asynchronous, data, control plane hoặc support.
- Service/operation sử dụng dependency.
- Mức độ critical và blast radius.
- SLI/SLO nội bộ liên quan.
- SLA/contract reference và ngày hết hạn.
- Quota, capacity và giới hạn kỹ thuật.
- Failure mode, fallback và recovery procedure.
- Fourth-party dependency nếu đã biết.

### Phân loại theo tác động

| Tier | Đặc điểm | Ví dụ |
|---|---|---|
| Critical | Không thể hoàn thành nghiệp vụ trọng yếu nếu dependency unavailable và không có fallback đủ dùng | Payment authorization, primary database |
| High | Một phần chức năng quan trọng bị ảnh hưởng hoặc degraded đáng kể | Identity provider, inventory service |
| Medium | Có thể trì hoãn, dùng cache hoặc xử lý bù trong thời gian giới hạn | Email notification, reporting API |
| Low | Ảnh hưởng giới hạn, có thể tạm dừng mà không làm hỏng giao dịch chính | Analytics enrichment không critical |

Tier cần được xác định theo từng business operation. Cùng một vendor có thể critical với thanh toán nhưng chỉ medium với báo cáo.

### Dependency graph

Sơ đồ cần thể hiện các thành phần trên critical path, luồng đồng bộ/bất đồng bộ, data store, trust boundary và fallback. Với dependency nhiều tầng, ghi cả nhà cung cấp phụ quan trọng nếu có thông tin.

~~~mermaid
flowchart TD
    U[Người dùng] --> A[Order Service]
    A --> I[Identity Provider]
    A --> D[Order Database]
    A --> P[Payment Vendor]
    A --> Q[Message Broker]
    Q --> W[Notification Worker]
    W --> N[Email/SMS Vendor]
~~~

Sơ đồ là ví dụ minh họa. Owner cần xác minh đường đi thật, điểm nào đồng bộ, điểm nào có thể xử lý trễ và điều gì xảy ra khi từng dependency lỗi.

### Phân biệt dependency runtime và dependency quản trị

Một dịch vụ có thể tiếp tục xử lý traffic khi control plane của vendor gặp sự cố, nhưng không thể scale, thay đổi cấu hình hoặc tạo resource mới. Ngược lại, một API runtime có thể lỗi trong khi trang quản trị vendor vẫn hoạt động.

Ghi rõ dependency nào ảnh hưởng:

- Data plane/runtime traffic.
- Control plane và khả năng thay đổi.
- Identity/admin access.
- Monitoring và support portal.
- Billing, quota và provisioning.

Điều này giúp tránh giả định rằng một trạng thái “vendor operational” có nghĩa mọi khả năng tích hợp đều hoạt động.

## 4. Chuyển SLA thành yêu cầu kỹ thuật có thể kiểm chứng

Hợp đồng thường dùng ngôn ngữ thương mại. Đội kỹ thuật cần chuyển điều khoản thành giả định, metric, giới hạn và hành động vận hành.

### Bảng đối chiếu cam kết

| Nội dung vendor cam kết | Câu hỏi kỹ thuật | Bằng chứng cần có |
|---|---|---|
| Availability | Endpoint/region nào được tính? Lỗi nào bị loại trừ? | SLI nội bộ, vendor status và synthetic probe |
| Latency/performance | Có percentile hoặc giới hạn thời gian không? | Histogram, timeout budget và load test |
| Capacity/quota | Request rate, concurrency, payload và burst limit? | Quota record, usage metric và capacity test |
| Durability | Dữ liệu nào được bảo vệ, phạm vi replication? | Contract, data architecture và restore/consistency test |
| RTO/RPO | Thời gian và mức mất dữ liệu áp dụng cho dịch vụ nào? | Recovery evidence, backup/replication design |
| Support | Kênh, giờ hỗ trợ, response target và escalation? | Support plan, contact test và incident runbook |
| Maintenance | Thông báo trước bao lâu, vùng ảnh hưởng? | Maintenance policy, calendar và communication path |
| Security | Audit, encryption, access, notification và control nào? | Security documentation, assessment và contract terms |

Không coi một dòng SLA là yêu cầu hoàn chỉnh. Ghi cả phạm vi, giả định, loại trừ và cách xác minh.

### Ma trận khoảng cách

Với mỗi SLI/SLO của dịch vụ, so sánh:

- Mục tiêu nội bộ.
- Cam kết hoặc khả năng được vendor công bố.
- Mức phụ thuộc thực tế trong critical path.
- Khoảng đệm hoặc resilience control của dịch vụ.
- Rủi ro còn lại và người chấp nhận rủi ro.

Ví dụ, nếu dịch vụ cần 99,95% availability nhưng dependency critical chỉ có cam kết 99,9%, phần chênh lệch cần được xử lý bằng kiến trúc redundancy, degraded mode, queueing hoặc một mục tiêu SLO thực tế được phê duyệt. Không được giả định vendor luôn đạt mức tối đa.

## 5. Phân bổ availability budget cho dependency

Availability của dịch vụ end-to-end phụ thuộc vào topology và cách các thành phần kết hợp.

### Dependency nối tiếp (series)

Nếu một request cần tất cả dependency nối tiếp đều hoạt động, availability tổng thể thường thấp hơn availability của từng thành phần.

Với giả định độc lập và mỗi thành phần phải hoạt động:

**A_total ≈ A₁ × A₂ × ... × Aₙ**

Ví dụ, một luồng cần hai dependency nối tiếp có availability lần lượt 99,95% và 99,9%. Availability kết hợp xấp xỉ:

0,9995 × 0,999 = 0,9985005, tương đương khoảng 99,85005%.

Đây là mô hình đơn giản. Nó giả định sự kiện lỗi độc lập, định nghĩa availability tương thích và không có fallback. Trong thực tế, lỗi tương quan, network chung, region chung hoặc control plane chung có thể làm availability thấp hơn.

### Dependency song song (redundancy)

Nếu một trong hai dependency độc lập đủ để phục vụ request, availability lý thuyết của cấu hình song song có thể là:

**A_parallel ≈ 1 − (1 − A₁) × (1 − A₂)**

Redundancy chỉ có giá trị khi failover hoạt động, dữ liệu tương thích, capacity đủ và không có shared failure domain. Hai endpoint khác nhau nhưng cùng region, identity provider hoặc network path có thể vẫn có common-mode failure.

### Phân bổ error budget

Từ SLO của dịch vụ, phân bổ ngân sách rủi ro cho các dependency và thành phần nội bộ. Có thể cân nhắc:

- Mức độ critical của từng dependency.
- Tần suất và thời lượng outage lịch sử.
- Mức độ kiểm soát của đội dịch vụ.
- Khả năng fallback hoặc degraded mode.
- Mức độ lỗi tương quan.
- Thời gian phát hiện và chuyển đổi.

Không chia error budget đều theo số dependency. Dependency critical trên mọi giao dịch cần mức bảo vệ cao hơn một integration có thể trì hoãn.

### Error budget của dependency không cộng trực tiếp

Không cộng các phần trăm SLA hoặc phút outage một cách máy móc. Cần mô hình hóa topology, cửa sổ đo, partial failure, traffic mix và hành vi fallback. Nếu vendor SLA tính theo tháng còn SLO dịch vụ dùng rolling 30 ngày, phải chuẩn hóa cửa sổ khi phân tích.

## 6. Đối chiếu latency budget và timeout

Availability không phải mục tiêu duy nhất. Dependency có thể trả lời thành công nhưng quá chậm, khiến request end-to-end vi phạm SLO.

### Phân rã latency

Đối với request đồng bộ:

**End-to-end latency = thời gian xử lý nội bộ + thời gian dependency trên critical path + overhead truyền thông**

Nếu các dependency chạy song song, latency của nhánh chậm nhất có thể quyết định critical path. Nếu chạy nối tiếp, thời gian có thể cộng dồn.

### Timeout budget

Mỗi call cần timeout nhỏ hơn hoặc bằng phần budget còn lại của request. Ví dụ một API có deadline 2 giây không nên cho từng dependency timeout 2 giây rồi còn retry nhiều lần.

Thiết kế cần:

- End-to-end deadline.
- Connect timeout và request/read timeout.
- Retry count và backoff.
- Tổng thời gian retry không vượt deadline.
- Cancellation propagation khi caller đã hết thời gian chờ.
- Timeout khác nhau theo operation và dependency.

Không đặt timeout quá dài để che giấu dependency chậm. Timeout quá ngắn cũng có thể tạo lỗi giả khi latency bình thường biến động. Chọn giá trị từ SLO, percentile quan sát và failure test.

### Vendor latency commitment

Kiểm tra vendor có cam kết latency hay chỉ availability. Nếu có, xác định:

- Percentile hay maximum được dùng.
- Request class và region.
- Payload size hoặc concurrency.
- Cách xử lý throttling và queueing.
- Thời gian đo và loại trừ.

Nếu không có cam kết latency, đội dịch vụ phải dùng telemetry thực tế, capacity test và guardrail để bảo vệ trải nghiệm.

## 7. Đánh giá quota, throughput và capacity

Một vendor có availability tốt vẫn có thể từ chối request khi tổ chức vượt quota hoặc giới hạn concurrency.

### Các giới hạn cần xác minh

- Requests per second/minute.
- Concurrent requests hoặc connections.
- Burst allowance và token bucket behavior.
- Daily/monthly transaction limit.
- Payload, batch size và file size.
- Rate limit theo account, tenant, API key hoặc region.
- Provisioned capacity và cách tăng quota.
- Thời gian xử lý yêu cầu nâng quota.
- Hành vi khi vượt giới hạn: 429, throttling, queue hay hard rejection.

### Capacity model

Ước lượng nhu cầu theo:

- Average và peak traffic.
- Burst duration và arrival pattern.
- Số lần gọi dependency trên mỗi business operation.
- Retry amplification.
- Batch/replay/reconciliation workload.
- Growth forecast và seasonal peak.
- Headroom cần cho failover khi một provider/region mất khả năng phục vụ.

Ví dụ, 300 đơn/giây nhưng mỗi đơn tạo hai API call và tỷ lệ retry 5% có thể tạo nhu cầu cao hơn 600 request/giây. Phải tính cả retry và background job thay vì chỉ nhìn số giao dịch.

### Quota headroom

Theo dõi mức sử dụng so với quota và cảnh báo trước khi chạm ngưỡng. Có owner chịu trách nhiệm xin tăng quota và xác minh việc tăng đã được áp dụng. Không dựa vào một email xác nhận nếu control plane chưa thể hiện limit mới.

### Test capacity có kiểm soát

Load test cần tuân thủ giới hạn hợp đồng và tránh tạo giao dịch thật không được phép. Dùng sandbox/test tenant hoặc môi trường được vendor chấp thuận. Ghi rõ điều kiện test và không suy rộng kết quả sandbox sang production nếu hai môi trường có capacity khác nhau.

## 8. Đối chiếu RTO, RPO và khả năng phục hồi

RTO và RPO phải được hiểu theo từng loại dữ liệu và dịch vụ. Một vendor có thể có cam kết recovery cho nền tảng nhưng không bảo đảm thời gian khôi phục integration hoặc tính nhất quán dữ liệu của tổ chức.

### RTO

Recovery Time Objective là thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng về mức chấp nhận được sau gián đoạn. Khi đọc cam kết vendor, xác định:

- RTO áp dụng cho sản phẩm, region và failure domain nào.
- Đồng hồ RTO bắt đầu ở thời điểm nào.
- “Recovered” có nghĩa control plane hoạt động hay transaction thành công?
- Có phụ thuộc vào customer action hoặc approval không?
- RTO là cam kết, mục tiêu hay kết quả trung bình lịch sử?

### RPO

Recovery Point Objective là mức mất dữ liệu tối đa có thể chấp nhận theo thời gian hoặc điểm phục hồi. Kiểm tra:

- Dữ liệu nào được replicate/backup.
- Replication synchronous hay asynchronous.
- RPO có thay đổi theo region hoặc service tier không.
- Event/message đã được acknowledge có được bảo vệ không.
- Restore có thể tạo duplicate hoặc inconsistency không.

### Recovery chain

Ngay cả khi vendor khôi phục trong RTO, dịch vụ vẫn có thể cần:

- Reconnect và refresh credential.
- Kiểm tra schema/version compatibility.
- Replay queue hoặc reconcile transaction.
- Xác minh dữ liệu và idempotency.
- Chuyển traffic/failback.
- Chạy synthetic transaction và xác nhận SLI.

Đo RTO end-to-end của dịch vụ, không chỉ lấy RTO do vendor công bố.

## 9. Đối chiếu support, escalation và communication

Khi dependency critical gặp sự cố, khả năng nhận được hỗ trợ phù hợp có thể ảnh hưởng trực tiếp tới thời gian phục hồi.

### Những nội dung cần xác minh

- Support tier và sản phẩm/account được bao phủ.
- Kênh mở case: portal, phone, API hoặc emergency channel.
- Giờ hỗ trợ và múi giờ.
- Severity definition và điều kiện được xếp P1/critical.
- Response time target và khác biệt với resolution time.
- Quy trình escalation nếu không có phản hồi.
- Technical account manager hoặc named support contact nếu có.
- Cách vendor cập nhật status và incident timeline.
- Cách chia sẻ log, trace, diagnostic bundle và dữ liệu nhạy cảm.
- Quy trình thông báo security incident hoặc data breach.

### Response time không phải resolution time

Cam kết phản hồi trong 30 phút có thể chỉ có nghĩa vendor xác nhận đã nhận case. Nó không có nghĩa sự cố sẽ được khắc phục trong 30 phút.

Đội dịch vụ cần biết:

- Ai mở case và cung cấp thông tin.
- Ai theo dõi cập nhật.
- Khi nào escalation.
- Ai quyết định fallback hoặc degraded mode.
- Khi nào thông báo stakeholder.
- Cách ghi nhận vendor case ID vào incident record.

### Kiểm thử support path

Trước production, xác minh quyền truy cập portal, thông tin account, support entitlement, contact và quy trình severity escalation. Nếu có thể, thực hiện test case không gây sự cố thật hoặc xác minh quy trình với account team. Không đợi tới incident mới phát hiện subscription hết hạn hoặc contact đã cũ.

## 10. Maintenance window, deprecation và thay đổi vendor

Vendor có thể thực hiện bảo trì, nâng cấp, thay đổi API hoặc ngừng sản phẩm. Những thay đổi này ảnh hưởng tới lịch release, capacity và compatibility của dịch vụ.

### Maintenance

Xác định:

- Planned maintenance có được tính vào SLA không.
- Thời gian thông báo trước.
- Có thể chọn maintenance window không.
- Phạm vi region/tenant/API bị ảnh hưởng.
- Có degradation hoặc connection reset trong thời gian bảo trì không.
- Cách nhận notification và xác nhận hoàn tất.

### Deprecation và API lifecycle

Ghi:

- Version API hiện dùng.
- Ngày thông báo deprecation và ngày ngừng hỗ trợ.
- Thời gian migration.
- Breaking changes và compatibility requirement.
- Sandbox/test environment.
- Owner và kế hoạch nâng cấp.

Không chờ tới ngày vendor ngừng API mới bắt đầu migration. Đưa deprecation notice vào change/release workflow và service dependency review.

### Vendor change management

Thay đổi phía vendor có thể gồm endpoint, certificate, IP range, authentication, schema, quota, region hoặc policy. Cần có kênh nhận thông báo, người đánh giá tác động và cơ chế kiểm thử trước khi áp dụng.

## 11. Shared responsibility và ranh giới hỗ trợ

Vendor có thể quản lý hạ tầng hoặc nền tảng, nhưng tổ chức vẫn chịu trách nhiệm với cách cấu hình, sử dụng và tích hợp dịch vụ. Cần xác định rõ phần nào do vendor, phần nào do khách hàng và phần nào cần phối hợp.

### Ma trận trách nhiệm

| Hạng mục | Vendor | Đội dịch vụ/tổ chức |
|---|---|---|
| Availability nền tảng | Vận hành và báo cáo theo phạm vi hợp đồng | Thiết kế resilience và theo dõi trải nghiệm end-to-end |
| IAM/access | Bảo vệ control plane và cơ chế identity của sản phẩm | Quản lý account, role, credential và least privilege |
| Data protection | Cung cấp control/feature theo sản phẩm và hợp đồng | Chọn cấu hình, phân loại dữ liệu, backup và kiểm tra restore |
| Monitoring | Cung cấp status/telemetry được hỗ trợ | Xây SLI, alert, synthetic check và incident detection |
| Capacity/quota | Công bố giới hạn và xử lý quota request | Forecast, theo dõi usage và tránh vượt giới hạn |
| Incident response | Điều tra và thông báo theo support terms | Triage, mitigation, cung cấp evidence và communication |
| Change/deprecation | Thông báo thay đổi theo policy | Đánh giá tác động, migration và kiểm thử |
| Compliance evidence | Cung cấp report/certificate trong phạm vi | Đánh giá phạm vi, kiểm soát sử dụng và lưu evidence |

Ma trận cần được tùy chỉnh theo sản phẩm và hợp đồng. Không suy ra trách nhiệm chỉ từ tên dịch vụ “managed”; phải đọc tài liệu và điều khoản thực tế.

### Những điểm thường bị bỏ sót

- Ai rotate secret và ai thông báo certificate expiry?
- Ai kiểm soát encryption key và quyền khôi phục?
- Ai chịu trách nhiệm backup dữ liệu được export ra khỏi vendor?
- Ai xác minh restore và consistency?
- Ai xử lý lỗi ở network path giữa hai bên?
- Ai thông báo regulator/customer khi có security incident?
- Ai lưu audit log và bảo toàn evidence?

## 12. Monitoring độc lập và xác minh cam kết

Không nên chỉ dựa vào status page của vendor để xác định dịch vụ nội bộ có đang hoạt động. Status page có thể dùng phạm vi khác, cập nhật trễ hoặc không phản ánh lỗi riêng theo account/region.

### Các nguồn quan sát

- Vendor status page và incident feed.
- API health/status endpoint.
- Synthetic transaction từ môi trường/region của tổ chức.
- Internal request success rate và latency.
- Dependency timeout, retry và circuit breaker metrics.
- Quota usage, throttling và rejected request.
- Data consistency và business reconciliation.
- Support case status và communication timeline.

### Synthetic monitoring

Synthetic check cần mô phỏng hành trình đại diện mà không gây side effect không mong muốn. Với payment, dùng sandbox hoặc giao dịch test được vendor chấp thuận. Với identity, kiểm tra flow test account. Với email, xác minh message tới mailbox kiểm thử.

Định nghĩa:

- Tần suất chạy.
- Region/network path.
- Account/tenant và test data.
- Success criteria.
- Timeout và retry.
- Owner khi check thất bại.
- Cách bảo vệ credential và dữ liệu.

### Đối chiếu dữ liệu vendor và nội bộ

Khi vendor báo availability 100% nhưng SLI nội bộ suy giảm, kiểm tra:

- Endpoint/operation cụ thể.
- Account, region và network path.
- Client-side timeout hoặc quota.
- Authentication/authorization.
- Data validation và business rejection.
- Partial degradation không được tính trong SLA.

Ghi rõ khác biệt định nghĩa trước khi gửi claim hoặc escalations. Không mặc định một bên đo sai khi hai hệ thống đo hai phạm vi khác nhau.

## 13. Thiết kế fallback, degraded mode và resilience

Khi dependency không đáp ứng, dịch vụ cần biết có thể tiếp tục phần nghiệp vụ nào, phần nào phải trì hoãn và phần nào cần từ chối an toàn.

### Các cơ chế phổ biến

- Timeout và cancellation.
- Bounded retry với exponential backoff và jitter.
- Circuit breaker.
- Bulkhead/concurrency isolation.
- Queueing và asynchronous completion.
- Cache với freshness/consistency policy.
- Secondary provider hoặc alternate region.
- Read-only/degraded mode.
- Feature flag để tắt integration không critical.
- Manual reconciliation hoặc compensation.

### Đánh giá fallback

Với mỗi fallback, xác định:

- Điều kiện kích hoạt và người quyết định.
- Dữ liệu nào được đọc/ghi ở từng chế độ.
- Có thể mất tính năng hoặc freshness tới mức nào.
- Cách chuyển lại primary provider.
- Cách xử lý transaction đang in-flight.
- Idempotency, duplicate và reconciliation.
- Capacity khi toàn bộ traffic chuyển sang fallback.
- Cách xác minh phục hồi.

### Fallback không được giả định là vô hạn

Secondary vendor có thể có quota thấp hơn hoặc không được cấu hình cho peak load. Cache có thể trả dữ liệu cũ. Queue có thể tích lũy backlog vượt deadline. Manual process có thể không đủ người.

Diễn tập failover phải kiểm tra cả khả năng chuyển sang và chuyển về, dữ liệu, capacity, quyền và monitoring.

## 14. Fourth-party risk và concentration risk

Vendor chính có thể phụ thuộc vào cloud, DNS, identity, CDN hoặc nhà cung cấp dữ liệu khác. Sự cố ở tầng này có thể ảnh hưởng nhiều dịch vụ cùng lúc.

### Fourth-party dependency

Thu thập thông tin phù hợp về:

- Region và cloud/provider nền tảng.
- Subprocessor xử lý dữ liệu.
- Dịch vụ identity, network, storage và messaging.
- Địa điểm xử lý/lưu trữ dữ liệu.
- Quy trình thông báo thay đổi hoặc incident ở subprocessor.
- Khả năng thay thế hoặc chuyển dữ liệu.

Không phải lúc nào vendor cũng công khai toàn bộ sơ đồ phụ thuộc. Ghi rõ mức thông tin đã xác nhận và khoảng trống.

### Concentration risk

Nếu nhiều service critical cùng phụ thuộc một vendor, một outage có thể gây blast radius lớn. Cân nhắc:

- Phân tách failure domain.
- Alternate provider hoặc region.
- Giảm coupling và có chế độ degraded.
- Đa dạng hóa network/identity path khi khả thi.
- Kế hoạch exit/migration.
- Diễn tập khi vendor hoặc region chính mất khả năng phục vụ.

Multi-vendor không tự động giảm rủi ro. Nó có thể làm tăng độ phức tạp, chi phí, data consistency và vận hành. Cần đánh giá lợi ích thực tế so với overhead.

## 15. Quản lý hợp đồng, bằng chứng và ngoại lệ

Thông tin về SLA và support thường nằm trong hợp đồng, service description, order form, support plan, security addendum hoặc portal. Cần có nguồn chuẩn và owner để biết điều khoản nào đang có hiệu lực.

### Hồ sơ cần lưu

- Hợp đồng và service description hiện hành.
- SLA/Service Level Terms và các amendment.
- Support plan, severity matrix và contact.
- Quota/limit record và phê duyệt tăng quota.
- Maintenance/deprecation policy.
- Security/compliance report trong phạm vi được phép.
- Data processing/subprocessor terms nếu liên quan.
- Incident notice và service review của vendor.
- Service credit/claim history nếu có.
- Kết quả capacity, synthetic và recovery test nội bộ.

### Kiểm soát phiên bản hợp đồng

Ghi:

- Vendor/product/plan.
- Contract/order reference.
- Ngày hiệu lực và ngày hết hạn.
- Region/account/tenant được bao phủ.
- SLA version và amendment.
- Owner thương mại và owner kỹ thuật.
- Ngày review tiếp theo.

Không dựa vào một trang marketing công khai nếu hợp đồng của tổ chức có điều khoản riêng. Khi có mâu thuẫn, xác định tài liệu có hiệu lực theo hợp đồng và chuyển legal/procurement review khi cần.

### Quản lý ngoại lệ

Nếu cam kết vendor thấp hơn mục tiêu dịch vụ hoặc không có cam kết phù hợp:

- Ghi rõ gap và phạm vi ảnh hưởng.
- Đánh giá likelihood, impact và duration.
- Xác định resilience control hoặc degraded mode.
- Ghi owner và kế hoạch giảm rủi ro.
- Có người có thẩm quyền chấp nhận rủi ro.
- Đặt thời hạn review hoặc expiry.
- Đưa gap vào ORR decision và service risk register.

Không coi service credit, email trao đổi hoặc lời hứa miệng là biện pháp giảm rủi ro kỹ thuật nếu chưa có bằng chứng và quyền hạn phù hợp.

## 16. Runbook khi dependency/vendor suy giảm

Runbook cần giúp người trực xác định lỗi thuộc vendor hay integration, bảo vệ giao dịch và biết khi nào phải escalation.

### Bước 1: Xác định phạm vi

- Service, operation, endpoint và region nào bị ảnh hưởng?
- Có phải tất cả tenant/account hay chỉ một nhóm?
- Availability, latency, quota hay data correctness đang suy giảm?
- Vendor status có incident hoặc maintenance không?
- SLI/SLO nội bộ đang bị ảnh hưởng ở mức nào?

### Bước 2: Kiểm tra integration

- Credential, certificate và permission còn hợp lệ không?
- Network/DNS/TLS path có hoạt động không?
- Request format, API version và schema có thay đổi không?
- Có vượt quota hoặc rate limit không?
- Timeout, retry và circuit breaker có hoạt động đúng không?
- Có release/config change gần thời điểm bắt đầu không?

### Bước 3: Bảo vệ nghiệp vụ

- Dừng hoặc giới hạn retry gây amplification.
- Bật degraded mode hoặc queue nếu đã được kiểm thử.
- Tạm dừng operation không critical theo policy.
- Giữ idempotency key và trạng thái transaction.
- Không ACK hoặc đánh dấu hoàn tất khi kết quả nghiệp vụ chưa xác định.
- Ghi nhận operation cần reconciliation.

### Bước 4: Mở vendor case và escalation

- Dùng account/support entitlement đã xác minh.
- Cung cấp timestamp, region, endpoint, request/correlation ID đã làm sạch.
- Ghi vendor case ID vào incident record.
- Theo dõi response target và escalation path.
- Yêu cầu status update và scope ảnh hưởng.
- Không gửi secret hoặc dữ liệu cá nhân ngoài kênh được phê duyệt.

### Bước 5: Phục hồi và xác minh

- Theo dõi vendor recovery notice nhưng xác minh bằng synthetic/internal SLI.
- Giảm dần traffic về primary nếu đang dùng fallback.
- Xử lý queue và reconciliation theo thứ tự an toàn.
- Kiểm tra duplicate, missing transaction và data consistency.
- Xác nhận latency, error rate và business success trở về mục tiêu.
- Ghi timeline, impact và follow-up.

Không chuyển toàn bộ traffic về vendor ngay khi status page chuyển xanh. Xác minh endpoint, account và nghiệp vụ cụ thể trước khi kết thúc degraded mode.

## 17. Kiểm thử readiness của dependency

Trước production, cần kiểm tra cam kết và hành vi thực tế bằng test có phạm vi được phép.

### Kịch bản kiểm thử

- Synthetic success/failure cho operation critical.
- Latency tăng dần và timeout.
- Rate limit/quota exhaustion trong sandbox hoặc test account.
- Credential/certificate hết hạn trong môi trường thử nghiệm.
- Vendor API trả lỗi 5xx, 429 hoặc response không hợp lệ.
- DNS/network interruption hoặc connection reset.
- Primary provider unavailable và failover sang secondary.
- Queue accumulation và replay sau khi dependency phục hồi.
- Data consistency, idempotency và reconciliation.
- Vendor support escalation/contact verification.
- Maintenance/deprecation notification workflow.
- Recovery/failback và xác minh end-to-end.

### Tiêu chí chấp nhận

- Dependency inventory và owner đầy đủ.
- SLI/SLO nội bộ có metric độc lập.
- SLA được đối chiếu về định nghĩa, phạm vi, cửa sổ và loại trừ.
- Latency/timeout budget phù hợp end-to-end deadline.
- Quota có headroom và quy trình nâng limit.
- RTO/RPO và data responsibility được hiểu rõ.
- Support channel, severity và escalation được kiểm chứng.
- Fallback/degraded mode có capacity và dữ liệu an toàn.
- Alert phát hiện lỗi theo account/region/operation phù hợp.
- Runbook có owner, action và điều kiện phục hồi.
- Contract evidence và risk acceptance có thể truy xuất.

Không gửi load test hoặc fault injection vào production/vendor nếu chưa được phê duyệt và thống nhất phạm vi với nhà cung cấp.

## 18. Ví dụ: đối chiếu payment vendor với SLO của Order Service

Giả sử Order Service đặt mục tiêu 99,9% payment authorization thành công trong 5 giây. Payment vendor công bố monthly availability 99,9% cho API chính, support P1 response target 30 phút và quota 600 request/giây cho account hiện tại.

Đội dịch vụ phát hiện:

- Một order tạo hai call tới vendor khi retry một lần.
- Peak traffic dự báo 280 order/giây, tương đương 560 call/giây trước retry.
- Retry trong tình huống provider chậm có thể đẩy tổng request vượt quota.
- SLA availability không bao gồm một số lỗi do client quota và maintenance đã thông báo.
- Response target 30 phút dài hơn thời gian mà đội muốn giữ degraded mode trước khi escalation nội bộ.
- Vendor có RTO cho platform nhưng không cung cấp cam kết latency p99 cho account/region cụ thể.

Nhóm thực hiện:

1. Ghi rõ SLI nội bộ đo authorization end-to-end, bao gồm client-side timeout và business result.
2. Xác định quota headroom và retry amplification bằng load model.
3. Giới hạn retry, thêm jitter, circuit breaker và concurrency cap.
4. Đặt alert cho 429, latency, error rate và quota utilization.
5. Xây queue/degraded flow cho loại operation được phép xử lý trễ.
6. Xác minh idempotency và reconciliation trước khi replay.
7. Kiểm tra support portal, P1 escalation và vendor case workflow.
8. Diễn tập provider slowdown và failback trong sandbox.
9. Ghi gap về latency commitment và response target vào risk register; owner đánh giá alternate provider và business tolerance.

SLA 99,9% không tự động chứng minh SLO 99,9% của Order Service được bảo đảm. Đội phải tính cả integration, quota, retry, network và thời gian nghiệp vụ.

## 19. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận dependency critical có owner, mục tiêu đo lường, cam kết phù hợp và phương án khi vendor không đáp ứng.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Dependency inventory/graph | Vendor, product, owner, critical path và fourth-party risk |
| SLI/SLO mapping | Mục tiêu dịch vụ và metric nội bộ cho từng operation |
| SLA/contract review | Phạm vi, định nghĩa, cửa sổ, loại trừ, remedy và version |
| Gap/risk assessment | Chênh lệch giữa SLO và cam kết/khả năng dependency |
| Availability/latency model | Series/parallel topology, budget và timeout allocation |
| Capacity/quota evidence | Peak, burst, retry amplification, headroom và quota |
| Recovery assessment | RTO/RPO, backup/replication và recovery chain |
| Support/escalation | Support plan, severity, response target, contact và test |
| Shared responsibility matrix | Việc vendor và tổ chức chịu trách nhiệm |
| Monitoring | Synthetic, internal SLI, vendor status, quota và dependency telemetry |
| Resilience test | Timeout, throttling, outage, fallback, queue và failback |
| Contract/owner record | Contract reference, effective date, renewal và owner |
| Runbook/risk acceptance | Hành động, owner, escalation và ngoại lệ được phê duyệt |

### Câu hỏi ORR

- Mọi dependency trên critical path đã có owner và tier chưa?
- SLO nội bộ có được đo độc lập với SLA vendor không?
- Định nghĩa availability và latency của hai bên có thực sự so sánh được không?
- Loại trừ trong hợp đồng có tạo khoảng trống đáng kể không?
- Quota có đủ cho peak, retry, replay và failover không?
- RTO/RPO của vendor có phù hợp mục tiêu phục hồi end-to-end không?
- Support response và escalation có đáp ứng nhu cầu incident không?
- Shared responsibility có rõ với IAM, data, backup, monitoring và incident không?
- Có synthetic check và alert theo account/region/operation không?
- Fallback có được diễn tập với capacity và reconciliation không?
- Contract, support entitlement và contact còn hiệu lực không?
- Gap có owner, mitigation, risk acceptance và review date không?

Nếu một dependency critical có cam kết thấp hơn mục tiêu dịch vụ, ORR cần bằng chứng về resilience control hoặc quyết định chấp nhận rủi ro có thẩm quyền trước khi kết luận readiness.

## 20. Checklist trước khi bàn giao

Trước khi xác nhận dependency/vendor readiness:

- [ ] Dependency inventory bao gồm owner, service, operation, region và criticality.
- [ ] Dependency graph chỉ rõ critical path, failure domain và fallback.
- [ ] SLI/SLO nội bộ được định nghĩa theo trải nghiệm nghiệp vụ.
- [ ] SLA/OLA được phân biệt và có nguồn điều khoản hiện hành.
- [ ] Định nghĩa, cửa sổ, phạm vi và loại trừ được đối chiếu.
- [ ] Availability và latency budget được phân bổ theo topology.
- [ ] Timeout, retry, cancellation và deadline được kiểm tra end-to-end.
- [ ] Quota, concurrency, burst và headroom đã được tính.
- [ ] RTO/RPO và recovery chain đã được đánh giá.
- [ ] Support plan, contact, severity và escalation đã được xác minh.
- [ ] Maintenance, deprecation và vendor change notification có owner.
- [ ] Shared responsibility cho security, data, backup và incident được ghi rõ.
- [ ] Monitoring độc lập, synthetic check và quota alert hoạt động.
- [ ] Fallback/degraded mode, idempotency và reconciliation đã được thử.
- [ ] Contract evidence, renewal và support entitlement còn hiệu lực.
- [ ] Gap có mitigation, owner, risk acceptance và next review date.
- [ ] Runbook và bằng chứng được đưa vào ORR.

## Kết luận

Mục tiêu của dịch vụ phải được đối chiếu với cách dependency thực sự hoạt động và những gì vendor cam kết trong phạm vi hợp đồng. SLA, SLO, quota, latency, RTO/RPO và support response đo những khía cạnh khác nhau; không thể dùng một tỷ lệ availability để đại diện cho toàn bộ trải nghiệm nghiệp vụ.

Khi dependency được lập danh mục, cam kết được chuyển thành yêu cầu kỹ thuật, khoảng cách được đo và fallback được diễn tập, đội vận hành có thể hiểu rõ rủi ro còn lại. ORR cần xem bằng chứng từ contract review, telemetry, capacity/recovery test, support escalation và risk ownership để quyết định dịch vụ có đủ điều kiện bàn giao và đưa vào production hay không.
