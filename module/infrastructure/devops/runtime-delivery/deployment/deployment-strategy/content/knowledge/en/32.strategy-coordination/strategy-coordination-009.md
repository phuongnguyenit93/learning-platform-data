# Nhận diện thiết kế quá phức tạp so với nhu cầu và năng lực vận hành

> **Chương: Phối hợp chiến lược.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này giúp đánh giá một thiết kế deployment có phù hợp với mức độ quan trọng của dịch vụ, SLO, rủi ro thay đổi và năng lực vận hành thực tế hay đang tạo ra độ phức tạp vượt quá lợi ích.

## 1. Vì sao cần nhận diện overengineering?

Một hệ thống có thể triển khai bằng nhiều lớp công cụ và chiến lược: Rolling Update, Blue-Green, Canary, traffic mirroring, feature flag, service mesh, GitOps, multi-region failover, progressive delivery controller và nhiều approval gate. Mỗi thành phần có thể giải quyết một vấn đề cụ thể. Nhưng khi ghép chúng mà không có nhu cầu tương ứng, nhóm vận hành phải quản lý thêm trạng thái, quyền, cấu hình, dependency, chi phí và failure mode.

Thiết kế phức tạp không tự động là thiết kế tốt. Một Canary controller không giúp giảm rủi ro nếu nhóm không có metric đáng tin cậy để quyết định tăng traffic. Blue-Green không tạo rollback an toàn nếu database schema đã phá tương thích. Multi-region rollout không tăng khả năng phục hồi nếu dữ liệu không thể đồng bộ hoặc không có người trực vận hành từng vùng.

Ngược lại, chọn Recreate chỉ vì dễ cấu hình cũng có thể là thiếu thiết kế nếu dịch vụ cần hoạt động liên tục. Mục tiêu không phải giảm số công cụ bằng mọi giá. Mục tiêu là chọn cơ chế có đủ khả năng đáp ứng yêu cầu, trong phạm vi mà tổ chức có thể hiểu, kiểm thử, quan sát và phục hồi.

Một chiến lược phù hợp cần trả lời được:

- Dịch vụ cần downtime tối đa bao nhiêu?
- Mức lỗi nào có thể chấp nhận và ảnh hưởng tới ai?
- Có cần giới hạn số người dùng chịu ảnh hưởng khi release lỗi không?
- Có đủ tài nguyên chạy song song các phiên bản không?
- Dữ liệu, session, queue và downstream có tương thích trong thời gian chuyển đổi không?
- Nhóm có thể vận hành và debug tất cả lớp routing/automation đã chọn không?
- Lợi ích giảm rủi ro có lớn hơn chi phí, độ trễ release và gánh nặng vận hành không?

## 2. Phân biệt độ phức tạp cần thiết và độ phức tạp không tạo giá trị

Một cơ chế là cần thiết khi nó giải quyết một yêu cầu có thể mô tả, đo lường và kiểm chứng. Một cơ chế có nguy cơ overengineering khi được thêm vào chỉ vì phổ biến, vì một hệ thống khác dùng nó hoặc vì có thể cấu hình được.

| Dấu hiệu | Độ phức tạp có lý do | Độ phức tạp ít giá trị |
| --- | --- | --- |
| Mục tiêu | Gắn với SLO, RTO, RPO, risk hoặc yêu cầu compliance | Không có yêu cầu cụ thể cần đáp ứng |
| Đo lường | Có metric/gate xác định hiệu quả | Không biết cơ chế có giúp giảm rủi ro không |
| Vận hành | Có owner, runbook, alert và người có kỹ năng | Chỉ một người hiểu, không có người thay thế |
| Failure mode | Đã liệt kê và diễn tập | Không rõ khi controller/proxy/policy lỗi thì điều gì xảy ra |
| Chi phí | Có estimate và budget | Chi phí node, license, network hoặc observability không được tính |
| Rollback | Có điều kiện và thao tác đã thử | Chỉ giả định đổi route hoặc image là đủ |
| Phạm vi | Áp dụng cho service có nhu cầu tương ứng | Mọi service bị buộc dùng cùng một cấu hình nặng |

Đừng đánh giá thiết kế chỉ theo số lượng công cụ. Một policy phức tạp có thể thay thế nhiều thao tác thủ công và giảm rủi ro; một pipeline ngắn có thể che giấu nhiều thao tác thủ công không được kiểm soát. Hãy đánh giá tổng số trạng thái, tương tác và trách nhiệm mà nhóm phải duy trì.

## 3. Bắt đầu từ nhu cầu dịch vụ

Trước khi chọn strategy, lập profile của service. Các câu hỏi dưới đây giúp xác định mức bảo vệ cần thiết.

### 3.1. Mức quan trọng và tác động sự cố

- Dịch vụ phục vụ nội bộ, khách hàng, thanh toán, xác thực hay luồng dữ liệu cốt lõi?
- Một lần downtime ảnh hưởng bao nhiêu người dùng hoặc giao dịch?
- Có yêu cầu hợp đồng, pháp lý hoặc compliance về availability không?
- Lỗi có thể gây mất dữ liệu, ghi trùng, sai tiền hoặc vi phạm quyền riêng tư không?
- Có service fallback hoặc quy trình thủ công khi service ngừng không?

### 3.2. SLO và thời gian phục hồi

Ghi rõ:

- Availability SLO và error budget.
- Mức downtime tối đa cho một lần release.
- RTO cho rollback hoặc recovery.
- RPO nếu có khả năng mất dữ liệu.
- Thời gian phát hiện regression.
- Thời gian cần để chuyển traffic, drain connection và khởi động lại.

Không dùng từ “zero downtime” như một yêu cầu chung nếu chưa định nghĩa request nào, connection nào và khoảng thời gian nào được đo. Một deployment có thể không ngắt request mới nhưng vẫn làm gián đoạn WebSocket, stream hoặc job đang chạy.

### 3.3. Hình thái workload và state

| Đặc điểm | Ảnh hưởng tới lựa chọn |
| --- | --- |
| Stateless HTTP service | Rolling Update, Blue-Green hoặc Canary thường dễ triển khai hơn |
| Stateful service | Cần quan tâm schema, session, leader, quorum và data compatibility |
| Long-running request/stream | Cần drain, connection age và graceful shutdown |
| Queue consumer | Cần kiểm soát duplicate, checkpoint, ordering và consumer ownership |
| Batch job | Cần lịch chạy, checkpoint và chống chạy trùng |
| Serverless function | Cần tương thích event/config/trigger và semantics của invocation |
| Multi-region service | Cần regional rollout, data replication và failure-domain plan |

### 3.4. Năng lực vận hành hiện tại

Đánh giá trung thực nhóm có thể:

- Quản lý Kubernetes, cloud load balancer, Gateway hoặc service mesh ở mức nào?
- Xây dashboard theo release/version và business outcome không?
- Đặt health gate dựa trên dữ liệu đủ mẫu không?
- Phân tích lỗi giữa application, routing, database và identity không?
- Diễn tập rollback và data recovery không?
- Trực on-call, xử lý incident và cập nhật runbook không?
- Duy trì nhiều cluster/region và controller không?

Một chiến lược đòi hỏi kỹ năng mà nhóm chưa có không nhất thiết phải loại bỏ. Nhưng cần kế hoạch đào tạo, ownership và vận hành trước khi đưa vào production.

## 4. Đánh giá độ phức tạp trên toàn bộ vòng đời release

Không chỉ tính số bước triển khai. Hãy tính cả phần chuẩn bị, quan sát, xử lý lỗi và kết thúc release.

### 4.1. Các chiều độ phức tạp

| Chiều | Cần xem xét |
| --- | --- |
| Runtime components | Số Deployment, Pod pool, controller, proxy, agent và external service |
| Routing | Bao nhiêu lớp có thể chọn backend; selector, Gateway, mesh, LB, DNS |
| State | Schema, cache, session, queue, checkpoint và shared storage |
| Configuration | Bao nhiêu revision, flag, secret và policy cần phối hợp |
| Automation | Số pipeline, controller, webhook và reconciliation loop |
| Permissions | Số identity, role, trust policy và approval boundary |
| Observability | Metric, log, trace, dashboard, sampling và alert |
| Recovery | Số thao tác cần phối hợp để route-back hoặc forward-fix |
| People | Số team/owner cần tham gia và mức phụ thuộc chuyên gia |
| Cost | Compute overlap, network, storage, license và vận hành |

### 4.2. Complexity budget

Một cách thực tế là lập danh sách những thành phần mới mà chiến lược yêu cầu và chỉ giữ chúng nếu có lý do:

- Thành phần nào trực tiếp đáp ứng một SLO hoặc risk control?
- Thành phần nào chỉ được thêm vì công cụ có sẵn?
- Có cơ chế hiện tại nào đã giải quyết cùng vấn đề?
- Có thể dùng capability sẵn có của platform thay vì tự vận hành controller khác không?
- Nếu thành phần này lỗi hoặc không có người trực, release có bị block không?
- Có thể bỏ nó mà vẫn đáp ứng yêu cầu không?

Complexity budget không phải giới hạn cứng về số công cụ. Nó là cách buộc nhóm giải thích chi phí vận hành của mỗi thành phần và xem xét tổng thể thay vì chỉ đánh giá lợi ích riêng lẻ.

## 5. So sánh bốn chiến lược theo nhu cầu và năng lực

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime | Có thể có khoảng gián đoạn khi thay pool | Thường giảm downtime nếu còn đủ capacity và readiness đúng | Có thể cutover nhanh; vẫn có propagation/connection effects | Có thể giảm phạm vi ảnh hưởng; vẫn cần xử lý lỗi ở candidate |
| Tài nguyên | Thấp hơn trong lúc không chạy hai pool | Tăng theo surge và overlap | Cao hơn do hai pool cùng tồn tại | Phụ thuộc candidate capacity, minimum replicas và routing |
| Routing complexity | Thấp nếu thay tại một điểm | Thấp đến vừa | Vừa; cần backend selection rõ | Cao hơn; cần weight/cohort và promotion gates |
| Observability | Health và post-deploy check | Health theo từng wave | So sánh Blue/Green | Metric đủ mẫu theo cohort/version |
| Rollback | Redeploy version cũ; có thể mất thời gian | Rollout lại image cũ nếu state tương thích | Route-back nhanh nếu old pool còn tương thích | Giảm weight hoặc route-back nếu data/state cho phép |
| Data compatibility | Vẫn cần tương thích với schema mới | Hai version cùng chạy trong overlap | Hai pool cùng truy cập state hoặc dependency | Stable và candidate có thể cùng ghi state |
| Vận hành | Thấp nhất trong bốn mô hình cơ bản | Thấp đến vừa | Vừa đến cao | Cao |
| Phù hợp | Dịch vụ có downtime window và recovery rõ | Dịch vụ stateless hoặc có backward-compatible state | Cần kiểm thử candidate riêng và có capacity | Rủi ro release cao, traffic có thể phân nhóm và có metric tin cậy |

Không có chiến lược nào luôn tốt nhất. Rolling Update thường là điểm bắt đầu hợp lý cho service stateless có readiness tốt; Recreate có thể hợp lý cho workload ít quan trọng có downtime được chấp nhận; Blue-Green phù hợp khi cần candidate riêng và đủ tài nguyên; Canary phù hợp khi có thể kiểm soát cohort và đánh giá kết quả đáng tin cậy.

## 6. Khi nào thiết kế đã quá phức tạp?

Các dấu hiệu thường gặp:

### 6.1. Canary nhưng không có metric để quyết định

Pipeline tăng traffic theo các bước 1%, 5%, 10%, 25%, 50%, 100%, nhưng nhóm không có:

- Baseline theo cùng endpoint/region/cohort.
- Error và latency theo version.
- Business outcome đủ mẫu.
- Hard guardrail và điều kiện pause.
- Observation window phù hợp với traffic volume.

Khi đó Canary chỉ thêm bước và controller. Nó không tạo ra quyết định an toàn. Có thể bắt đầu với Rolling Update và health gate tốt hơn, hoặc xây telemetry trước khi dùng Canary.

### 6.2. Blue-Green nhưng không có capacity cho hai pool

Nhóm triển khai hai Deployment nhưng Green chỉ có một Pod nhỏ, không đủ tải production. Sau cutover, latency tăng và autoscaler chưa kịp mở rộng. Blue-Green tồn tại trên sơ đồ nhưng không có capacity để thực hiện mục tiêu chuyển đổi.

Nếu không thể duy trì hai pool đủ tải, cân nhắc Rolling Update có surge được tính toán, Canary với candidate capacity tối thiểu đã kiểm chứng hoặc một maintenance window.

### 6.3. Nhiều lớp routing cùng làm một việc

Một request có thể đi qua CDN rule, external LB, Ingress, Gateway API, service mesh và một proxy riêng; nhiều lớp cùng có thể rewrite backend hoặc weight.

Nếu không có owner và source of truth rõ, nhóm khó biết thay đổi nào đang có hiệu lực. Giữ một lớp làm traffic control chính; các lớp khác chỉ xử lý nhiệm vụ riêng như TLS termination, WAF hoặc regional ingress.

### 6.4. Quá nhiều feature flag cho một release

Một release cần 12 flag để bật từng phần nhỏ, nhưng không có owner, expiry hoặc dependency map. Các tổ hợp flag tăng theo cấp số nhân và khó kiểm thử.

Dùng flag khi cần tách deploy khỏi activation, giới hạn cohort hoặc có kill switch thật sự. Nếu một flag chỉ tồn tại vài giờ để điều khiển một bước pipeline và không cần runtime control, có thể dùng release orchestration thay vì thêm một flag lâu dài.

### 6.5. Automation nhiều hơn khả năng debug

Controller tự patch Service, Gateway, Deployment, HPA, ConfigMap và feature flag nhưng không có log correlation hoặc dry-run. Khi một bước fail, operator không biết state nào đã thay đổi.

Automation nên có state machine, idempotency, audit, precondition, timeout và recovery action. Nếu không thể quan sát hoặc can thiệp an toàn, giảm phạm vi automation trước khi tăng thêm.

### 6.6. Quy trình rollback có nhiều bước thủ công không diễn tập

Runbook yêu cầu đổi route, sửa config, restore schema, rotate secret và replay queue nhưng chưa từng diễn tập. Số bước nhiều không đồng nghĩa recovery tốt. Đơn giản hóa bằng compatibility window, automation có kiểm soát và diễn tập định kỳ.

## 7. Anti-patterns khi chọn deployment strategy

| Anti-pattern | Vì sao không phù hợp | Hướng điều chỉnh |
| --- | --- | --- |
| Dùng Canary cho mọi service | Thêm routing/metric/approval ngay cả khi rủi ro rất thấp | Phân loại service theo impact và release risk |
| Dùng Blue-Green nhưng thiếu capacity | Candidate không chịu được traffic thật | Tính full capacity hoặc chọn Rolling/maintenance |
| Dùng Recreate cho dịch vụ có SLO nghiêm ngặt | Downtime không đáp ứng yêu cầu | Rolling hoặc progressive delivery |
| Dùng service mesh chỉ để chia 5% traffic | Chi phí control plane và debug có thể vượt lợi ích | Dùng Gateway/LB hiện có nếu hỗ trợ |
| Dùng traffic mirroring cho endpoint có side effect | Giao dịch, message hoặc notification có thể bị nhân đôi | Mock/disable side effect hoặc dùng dữ liệu cô lập |
| Tạo feature flag thay cho authorization | Có thể mở đường truy cập không hợp lệ | Giữ authorization phía server độc lập |
| Chạy nhiều controller cùng sửa một route | Reconcile conflict và khó xác định state | Chỉ định một owner cho traffic resource |
| Dùng rollback image làm kế hoạch phục hồi duy nhất | Schema/config/secret có thể không tương thích | Expand-contract, recovery config và data plan |
| Canary weight tăng tự động dù metric thiếu | Quyết định dựa trên thiếu dữ liệu | Pause khi telemetry không đủ |
| Multi-region cho service không có nhu cầu | Tăng replication, routing và on-call burden | Chọn topology đáp ứng RTO/RPO thực tế |

## 8. Ma trận lựa chọn dựa trên service profile

Một cách chọn có hệ thống là chấm từng service theo các chiều:

| Chiều | Thấp | Trung bình | Cao |
| --- | --- | --- | --- |
| Impact khi lỗi | Nội bộ, có workaround | Một nhóm khách hàng | Giao dịch cốt lõi/an toàn/dữ liệu |
| Downtime tolerance | Có maintenance window | Chỉ vài phút | Gần như không chấp nhận |
| Data/state risk | Stateless | Có session/cache/queue | Schema, leader, quorum hoặc irreversible writes |
| Traffic control | Một backend đơn giản | Có LB/Gateway | Cần cohort, region hoặc protocol-specific routing |
| Observability | Health cơ bản đủ | Metric theo version | Business metric và sample analysis |
| Ops maturity | Nhóm nhỏ, ít trực | Có on-call/runbook | SRE/platform, automation và incident practice |
| Capacity headroom | Rất hạn chế | Có surge nhỏ | Có thể duy trì hai pool hoặc candidate riêng |

Gợi ý định hướng:

- Impact thấp + downtime tolerance cao + ít state: Recreate có thể đủ.
- Impact vừa + stateless + readiness tốt: Rolling Update thường cân bằng.
- Impact cao + cần test candidate riêng + có capacity: Blue-Green.
- Impact cao + có traffic segmentation + telemetry tốt + on-call sẵn sàng: Canary.
- Stateful/quorum/data migration: quyết định theo compatibility và recovery design trước, sau đó mới chọn cơ chế rollout binary.

Đây là định hướng ban đầu. Nếu một service có yêu cầu đặc biệt về protocol, data consistency, legal controls hoặc regional availability, phải điều chỉnh theo thiết kế cụ thể.

## 9. Dùng scoring model nhưng không biến điểm số thành quyết định tự động

Có thể dùng ma trận trọng số để so sánh phương án. Ví dụ thang 1–5, điểm cao nghĩa là phù hợp hơn với yêu cầu:

| Tiêu chí | Trọng số ví dụ | Recreate | Rolling | Blue-Green | Canary |
| --- | ---: | ---: | ---: | ---: | ---: |
| Downtime requirement | 25% | 1 | 4 | 5 | 5 |
| Resource budget | 15% | 5 | 4 | 2 | 3 |
| Risk containment | 25% | 1 | 3 | 4 | 5 |
| Operational capability | 20% | 5 | 4 | 3 | 2 |
| Data compatibility | 15% | 2 | 3 | 3 | 3 |

Điểm trong bảng chỉ là ví dụ minh họa, không phải xếp hạng phổ quát. Nhóm phải tự đặt trọng số theo service profile. Một chiến lược không được chọn chỉ vì tổng điểm cao nếu nó vi phạm điều kiện bắt buộc như downtime tối đa, data safety hoặc capacity.

### 9.1. Hard constraints trước weighted score

Trước khi cộng điểm, loại phương án không đáp ứng:

- Downtime vượt giới hạn.
- Không đủ tài nguyên tối thiểu.
- Không có rollback/recovery khả thi.
- Không tương thích dữ liệu trong thời gian mixed-version.
- Không có khả năng quan sát gate bắt buộc.
- Không có owner trực hoặc năng lực ứng cứu.

Sau đó mới dùng scoring để so sánh các phương án còn lại. Điều này tránh việc một chiến lược có điểm cao ở chi phí nhưng vi phạm yêu cầu an toàn vẫn được chọn.

## 10. Thiết kế theo năng lực vận hành

Năng lực vận hành không chỉ là có người biết lệnh kubectl. Một chiến lược cần các năng lực xuyên suốt.

### 10.1. Readiness và health

Nhóm phải phân biệt:

- Process sống.
- Ứng dụng sẵn sàng nhận request.
- Dependency thiết yếu hoạt động.
- Business flow thành công.

Nếu chỉ có liveness probe mà không có readiness hoặc business check, Rolling/Blue-Green/Canary có thể chuyển traffic tới Pod đang chạy nhưng chưa phục vụ được.

### 10.2. Observability

Tối thiểu cần:

- Release ID/version trong log/trace/metric.
- Error rate và latency theo version.
- Request volume và saturation.
- Dependency health.
- Business outcome phù hợp với service.
- Dashboard và alert có owner.

Canary cần thêm baseline, cohort, sample size và observation window. Nếu nhóm chưa thể duy trì chúng, không nên giả định có thể vận hành Canary chỉ vì controller hỗ trợ.

### 10.3. Incident response

Cần có:

- Người quyết định pause/abort.
- Runbook route-back hoặc forward-fix.
- Cách giữ bằng chứng và release state.
- Cơ chế liên lạc với database/network/security owner.
- Diễn tập rollback và phục hồi dữ liệu.

### 10.4. Ownership và support

Mỗi controller, Gateway, feature flag service và release pipeline phải có owner. Nếu một platform team vận hành thành phần chung, phải có SLO/support path và quy định trách nhiệm giữa platform team và service team.

## 11. Chuẩn hóa nền tảng nhưng không ép mọi service cùng chiến lược

Một tổ chức có thể chuẩn hóa:

- Artifact bất biến và release metadata.
- Health/readiness contract.
- Logging/metrics/tracing conventions.
- Approval và audit.
- Security baseline và least privilege.
- Runbook format.
- Rollback/recovery record.

Nhưng không nhất thiết chuẩn hóa mọi service vào cùng một strategy. Có thể cung cấp một số profile được hỗ trợ:

| Profile | Dùng khi | Capability nền tảng |
| --- | --- | --- |
| Basic | Service ít rủi ro, downtime chấp nhận được | Recreate hoặc Rolling đơn giản, health check |
| Standard | Service production thông thường | Rolling Update, rollout status, rollback runbook |
| Isolated candidate | Cần kiểm tra version mới trước cutover | Blue-Green, preview endpoint, capacity checks |
| Progressive | Cần giảm blast radius theo cohort | Canary, traffic weight, automated/manual gates |
| Stateful/quorum | Có leader, schema hoặc data migration | Compatibility workflow, ordered rollout, recovery plan |

Profile là lựa chọn được hỗ trợ, không phải nhãn cố định cho cả vòng đời service. Một service có thể chuyển profile khi SLO, tải, dữ liệu hoặc năng lực vận hành thay đổi.

## 12. Giảm độ phức tạp mà không làm mất kiểm soát

Một quy trình refactor strategy có thể gồm:

1. Vẽ request path và release state hiện tại.
2. Liệt kê mọi controller, route, flag, job và permission có thể thay đổi.
3. Xác định source of truth cho desired state và traffic.
4. Ghi rõ yêu cầu nào mỗi thành phần đang đáp ứng.
5. Đo tần suất sử dụng và failure mode của thành phần.
6. Loại bỏ trùng lặp hoặc thành phần không có owner.
7. Giữ lại health, security, audit và recovery gate bắt buộc.
8. Diễn tập trên staging/canary service trước khi thay đổi production workflow.
9. Đo lead time, change failure rate, recovery time và toil trước/sau.

### 12.1. Không xóa guardrail chỉ để làm pipeline ngắn hơn

Một bước approval, policy check hoặc compatibility test có thể ngăn lỗi nghiêm trọng. Trước khi bỏ, xác định:

- Nó đang bảo vệ rủi ro nào?
- Có guardrail khác tương đương không?
- Có bằng chứng cho thấy rủi ro không còn không?
- Nếu bỏ, detection/recovery time thay đổi thế nào?

Mục tiêu là bỏ trùng lặp và giảm state không cần thiết, giữ những kiểm soát có giá trị.

## 13. Ví dụ chọn strategy theo ba service

### 13.1. Internal reporting API

Đặc điểm:

- Người dùng nội bộ.
- Có thể bảo trì ngắn ngoài giờ.
- Stateless, không có long-lived connection.
- Có health endpoint và smoke test.
- Nhóm nhỏ, chưa có Canary telemetry.

Rolling Update với readiness probe và rollout status có thể đủ. Nếu deployment rất nhỏ và downtime được chấp nhận, Recreate cũng có thể hợp lý. Canary nhiều bước hoặc service mesh chỉ để chia traffic có thể không mang lại lợi ích tương xứng.

### 13.2. Payment authorization API

Đặc điểm:

- Ảnh hưởng trực tiếp tới giao dịch.
- Downtime tolerance thấp.
- Có side effect với payment provider.
- Business outcome quan trọng hơn HTTP 200.
- Cần data compatibility và idempotency.

Có thể chọn Canary hoặc Blue-Green nếu có traffic control, business metric, đủ capacity và recovery plan. Shadow traffic chỉ được dùng nếu payment side effect bị chặn hoặc sandbox hóa. Cần approval cho promotion và đối soát giao dịch. Một pipeline đơn giản nhưng không có business gate là chưa đủ.

### 13.3. Stateful metadata cluster

Đặc điểm:

- Có leader/quorum.
- Nhiều node tham gia consensus.
- Binary mới có version-skew constraint.
- Schema/log format có thể không downgrade được.

Chọn thứ tự nâng cấp member theo tài liệu sản phẩm, duy trì quorum và kiểm tra catch-up/leader transfer. Blue-Green hai cluster chỉ phù hợp khi có replication/cutover/fencing rõ. Canary một voter không tương đương Canary HTTP và không được thực hiện nếu consensus protocol không hỗ trợ mixed-version.

## 14. Ghi lại quyết định kiến trúc

Một quyết định deployment strategy nên ghi:

- Service và owner.
- Service profile và business impact.
- SLO, downtime tolerance, RTO/RPO.
- State/data compatibility constraints.
- Traffic path và source of truth.
- Strategy được chọn và lý do.
- Các phương án đã cân nhắc và vì sao không chọn.
- Resource/cost estimate.
- Operational skills và on-call owner.
- Health/business gates.
- Rollback/forward-fix plan.
- Failure modes và residual risk.
- Ngày xem xét lại và trigger để đổi strategy.

### 14.1. Trigger xem xét lại

Đánh giá lại khi:

- SLO hoặc mức quan trọng dịch vụ thay đổi.
- Traffic/peak load tăng đáng kể.
- Có thêm region, tenant hoặc data residency requirement.
- Service chuyển từ stateless sang stateful.
- Có migration/schema mới.
- Đội vận hành hoặc ownership thay đổi.
- Chi phí/incident/toil của strategy hiện tại vượt budget.

Không cần họp lại cho mọi release. Review strategy theo thay đổi có ý nghĩa và theo chu kỳ phù hợp với mức rủi ro.

## 15. Bài thực hành: chọn strategy cho một dịch vụ nội bộ

### Bối cảnh

Một API báo cáo nội bộ có 30 request/giây ở giờ cao điểm, có thể downtime tối đa 10 phút vào ban đêm. Dịch vụ stateless, một Deployment ba replica, có readiness probe nhưng chưa có metric business theo version. Nhóm có hai người trực vận hành, chưa dùng service mesh và ngân sách không cho phép chạy hai pool đầy đủ liên tục.

### Nhiệm vụ

1. Xác định các hard constraints.
2. Chọn strategy phù hợp giữa bốn lựa chọn.
3. Nêu những thành phần cần có để strategy hoạt động an toàn.
4. Nêu thành phần nào hiện chưa có lý do để thêm.
5. Xác định điều kiện khiến nhóm cần xem xét strategy khác.

### Gợi ý lời giải

Downtime 10 phút được chấp nhận, workload stateless và nhóm chưa có telemetry theo version. Rolling Update với readiness probe, rollout status, smoke test và rollback runbook có thể đáp ứng mà không cần duy trì hai pool đầy đủ. Recreate có thể cân nhắc nếu muốn đơn giản hơn và maintenance window đủ, nhưng phải xác minh downtime thực tế. Blue-Green không phù hợp với budget nếu phải chạy hai pool đủ tải; Canary chưa có metric business và sample analysis để promotion có căn cứ.

Nếu dịch vụ trở thành dependency cốt lõi, downtime tolerance giảm hoặc có business impact lớn hơn, nhóm cần bổ sung observability và xem xét Blue-Green/Canary với capacity và on-call phù hợp.

## 16. Bài thực hành: phát hiện một thiết kế overengineered

### Bối cảnh

Một service CRUD nội bộ được triển khai qua:

- GitOps controller.
- Hai Ingress controller.
- Service mesh.
- Blue-Green hai pool.
- Shadow traffic 100%.
- Canary 1%, 5%, 10%, 25%, 50%, 100%.
- Sáu feature flag cho cùng một tính năng.
- Hai pipeline cùng có quyền sửa route.
- Một nhóm nhỏ chỉ có một người hiểu toàn bộ hệ thống.

Service không có SLO riêng, không có business metric theo version và traffic thấp. Khi release lỗi, nhóm mất hai giờ để xác định controller nào đã đổi route.

### Nhiệm vụ

1. Xác định các điểm trùng lặp và rủi ro vận hành.
2. Phân biệt control nào có thể giữ, gộp hoặc bỏ.
3. Đề xuất một kiến trúc release tối giản đáp ứng nhu cầu.
4. Nêu các guardrail bắt buộc phải giữ.
5. Đặt chỉ số để đánh giá sau khi đơn giản hóa.

### Gợi ý lời giải

Hai Ingress controller và service mesh cùng làm traffic selection có thể tạo nhiều source of truth. Hai pipeline cùng sửa route gây race và khó audit. Canary nhiều bước và shadow 100% không có metric theo version tạo tải nhưng không giúp quyết định. Sáu flag cho cùng một tính năng làm tăng tổ hợp trạng thái.

Nhóm có thể thống nhất một traffic controller/source of truth, dùng Rolling Update hoặc một mô hình Blue-Green đơn giản nếu thực sự cần candidate isolation, giảm flag thành một flag có owner/expiry nếu cần tách deploy khỏi activation, và chỉ bật shadow sau khi có side-effect controls và metric so sánh. Giữ artifact digest, readiness, security policy, audit, smoke test và recovery runbook.

Đánh giá thay đổi bằng thời gian release, số thao tác thủ công, số lỗi do route conflict, recovery time, compute cost và số controller cần on-call. Không bỏ guardrail chỉ để giảm số bước.

## 17. Checklist nhận diện thiết kế quá phức tạp

### Nhu cầu

- [ ] Có SLO, downtime tolerance, RTO/RPO và impact profile.
- [ ] Có lý do cụ thể cho từng strategy/control.
- [ ] Đã phân loại stateless, stateful, queue, stream và long-lived connection.
- [ ] Đã xác định data/schema compatibility.

### Độ phức tạp

- [ ] Có inventory controller, route, proxy, flag, pipeline và permission.
- [ ] Có source of truth rõ cho desired state và traffic.
- [ ] Không có hai automation cùng sửa một resource.
- [ ] Mỗi thành phần có owner, runbook và failure mode.
- [ ] Có resource/cost estimate cho overlap, test và observability.

### Năng lực vận hành

- [ ] Health và business gate có metric đủ tin cậy.
- [ ] Nhóm có thể debug các lớp routing đã chọn.
- [ ] Có người trực và escalation path.
- [ ] Rollback/forward-fix đã được diễn tập.
- [ ] Có audit, least privilege và approval phù hợp.

### Giá trị và cải tiến

- [ ] Đã so sánh lợi ích với toil, cost và failure modes.
- [ ] Không chọn Canary nếu thiếu sample/metric/owner.
- [ ] Không chọn Blue-Green nếu không đủ capacity hoặc data compatibility.
- [ ] Không chọn Recreate khi downtime vượt giới hạn.
- [ ] Đã xem xét bỏ/gộp các lớp trùng lặp.
- [ ] Có trigger và ngày review lại quyết định.

## Ghi nhớ

Chiến lược deployment tốt là chiến lược đáp ứng được yêu cầu về downtime, blast radius, dữ liệu, tài nguyên và recovery trong khả năng vận hành của nhóm. Đừng chọn Canary, Blue-Green, service mesh hoặc multi-region chỉ vì công cụ hỗ trợ; mỗi lớp cần một mục tiêu đo được, owner, observability và runbook. Đồng thời, đừng chọn chiến lược đơn giản nếu nó vi phạm SLO hoặc làm tăng rủi ro dữ liệu.

Bắt đầu từ service profile và hard constraints, sau đó so sánh các phương án còn khả thi theo chi phí, độ phức tạp và năng lực vận hành. Chuẩn hóa artifact, health, security, audit và recovery contract; cho phép service chọn profile phù hợp. Review lại khi SLO, state, traffic, ownership hoặc năng lực vận hành thay đổi.
