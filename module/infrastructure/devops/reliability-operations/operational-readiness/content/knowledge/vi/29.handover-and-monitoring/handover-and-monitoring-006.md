# Theo dõi lưu lượng, lỗi, chi phí và yêu cầu hỗ trợ thực tế

Sau khi dịch vụ được bàn giao cho đội vận hành, việc theo dõi cần chuyển từ trạng thái “đã triển khai thành công” sang quan sát liên tục cách dịch vụ phục vụ người dùng, tiêu thụ tài nguyên và tạo ra nhu cầu hỗ trợ. Một deployment xanh chỉ cho biết quá trình phát hành đã hoàn tất theo các bước kỹ thuật; nó chưa chứng minh traffic thực tế bình thường, lỗi không tăng, chi phí nằm trong dự báo hoặc người dùng có thể hoàn thành công việc của họ.

Theo dõi sau bàn giao là hoạt động kết hợp telemetry kỹ thuật, tín hiệu nghiệp vụ, dữ liệu chi phí và yêu cầu hỗ trợ. Nhóm cần biết lưu lượng đến từ đâu, hành trình nào đang được sử dụng, lỗi xuất hiện ở bước nào, tài nguyên nào tạo ra chi phí, khách hàng đang gặp khó khăn gì và những vấn đề nào lặp lại. Các tín hiệu cần được liên kết với service, release, environment, tenant/cohort và khoảng thời gian để có thể điều tra từ triệu chứng đến nguyên nhân, đánh giá tác động và giao đúng owner.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, bài học này thuộc giai đoạn bàn giao và theo dõi sau khi dịch vụ được đưa vào vận hành. SERVICE_NAME xác định mục tiêu đánh giá readiness trước production từ ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. SERVICE_NAME_DESCRIBE nhấn mạnh quyết định ORR dựa trên bằng chứng để triển khai và bàn giao an toàn. Do đó, hoạt động theo dõi phải duy trì được trách nhiệm sau handover, phát hiện sớm sự lệch chuẩn, hỗ trợ xử lý yêu cầu thực tế và cung cấp bằng chứng cho các quyết định vận hành tiếp theo.

## Mục tiêu của hoạt động theo dõi sau bàn giao

Theo dõi không chỉ là mở dashboard và chờ alert. Một chương trình theo dõi hiệu quả phải trả lời được các câu hỏi vận hành:

- Dịch vụ có đang phục vụ đúng nhu cầu và lưu lượng dự kiến không?
- Traffic thay đổi ở API, journey, tenant, region hoặc cohort nào?
- Người dùng có hoàn thành được hành trình quan trọng không?
- Error rate, latency, timeout, retry và backlog thay đổi ra sao?
- Lỗi phát sinh từ ứng dụng, nền tảng, mạng hay dependency bên ngoài?
- Tài nguyên nào đang tiêu thụ chi phí và xu hướng chi phí có phù hợp với traffic không?
- Có dấu hiệu lãng phí, capacity thiếu hụt, quota hoặc giới hạn sắp chạm không?
- Yêu cầu hỗ trợ nào đang đến, mức độ nghiêm trọng và nhóm nào cần xử lý?
- Vấn đề nào lặp lại, có workaround nào đang che giấu lỗi gốc?
- Hành động nào cần đưa vào backlog, change plan, risk register hoặc ORR follow-up?

Kết quả mong đợi là đội vận hành có thể nhận biết trạng thái bình thường, phát hiện sai lệch, xác định mức tác động, phản hồi theo quy trình và chứng minh dịch vụ đang được vận hành trong giới hạn đã thống nhất.

### Bốn nhóm tín hiệu chính

| Nhóm | Câu hỏi cần trả lời | Ví dụ tín hiệu |
|---|---|---|
| Traffic và usage | Ai đang dùng, dùng chức năng nào và với cường độ bao nhiêu? | Request rate, active tenant, transaction volume, journey completion |
| Errors và reliability | Dịch vụ có hoạt động đúng và nhanh không? | Error rate, latency, timeout, retry, availability, queue age |
| Cost và efficiency | Chi phí phát sinh từ đâu và có tương xứng với giá trị/tải không? | Cost per request, cost per tenant, compute/storage/network usage |
| Support và user feedback | Người dùng gặp vấn đề gì và cần ai hỗ trợ? | Ticket volume, severity, time to first response, resolution time, recurring issue |

Bốn nhóm cần được đọc cùng nhau. Traffic tăng có thể làm chi phí tăng hợp lý; traffic không đổi nhưng chi phí tăng có thể cho thấy regression hoặc lãng phí. Ticket tăng cùng error rate có thể báo hiệu sự cố; ticket tăng nhưng telemetry ổn định có thể cho thấy vấn đề về UX, tài liệu hoặc quyền truy cập. Một metric đơn lẻ hiếm khi đủ để kết luận.

## Thiết lập baseline sau bàn giao

Baseline là mô tả có căn cứ về cách dịch vụ hoạt động trong điều kiện bình thường hoặc được kỳ vọng. Nó giúp phân biệt biến động tự nhiên với dấu hiệu bất thường và tạo điểm so sánh sau release, campaign, scale event hoặc incident.

### Baseline cần có những gì?

- Traffic bình thường theo giờ/ngày/tuần và theo region.
- Request/transaction mix theo endpoint hoặc business journey.
- Active user, tenant hoặc workload producer nếu phù hợp.
- Latency distribution, error rate và timeout theo operation.
- Retry, queue depth, consumer lag và background job duration.
- CPU, memory, storage, connection pool, network và autoscaling behavior.
- Cache hit/miss, database query profile và dependency usage.
- SLI/SLO hiện hành, error budget và burn rate.
- Cost theo service, environment, resource, tenant hoặc unit of work.
- Ticket volume, ticket category, severity và support response pattern.
- Known issue, accepted risk, maintenance window và seasonality.
- Release/configuration version và thời điểm baseline được tạo.

Baseline nên bao phủ đủ một chu kỳ hoạt động đại diện. Dịch vụ có traffic theo ngày làm việc cần quan sát ngày làm việc; dịch vụ có chu kỳ cuối tuần, payroll, billing hoặc campaign cần bao phủ chu kỳ đó hoặc ghi rõ dữ liệu chưa có. Không lấy vài phút đầu sau deploy làm baseline lâu dài vì cache, autoscaling và background processing có thể chưa ổn định.

### Phân biệt baseline, target và threshold

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Baseline | Mức quan sát được trong điều kiện tham chiếu | Request rate thường thấy theo giờ |
| Target | Mức mong muốn hoặc cam kết | SLO availability đã được duyệt |
| Warning threshold | Ngưỡng cần xem xét trước khi tác động nghiêm trọng | Queue age tăng vượt dải bình thường |
| Critical threshold | Ngưỡng cần phản ứng khẩn cấp | Critical journey error rate vượt guardrail |
| Forecast | Dự báo cho một giai đoạn tương lai | Traffic peak dự kiến trong campaign |
| Budget/limit | Mức tài nguyên hoặc chi phí được phép | Monthly cloud budget hoặc quota |

Không dùng baseline làm target nếu baseline hiện tại vốn đã không đáp ứng SLO. Không đặt threshold chỉ bằng cách lấy một phần trăm tùy ý từ baseline. Threshold cần dựa trên SLO, error budget, capacity headroom, thời gian phát hiện và thời gian phản ứng của đội vận hành.

### Baseline có phiên bản và thời hạn

Ghi lại thời điểm, release, environment, query, filter, nguồn dữ liệu và người xác nhận baseline. Sau thay đổi lớn về traffic mix, kiến trúc, quota, pricing, SLO hoặc business journey, cần xem lại baseline. Baseline cũ vẫn có giá trị lịch sử nhưng không tự động đại diện cho trạng thái hiện tại.

## Theo dõi traffic và mức sử dụng thực tế

Traffic cho biết dịch vụ đang được sử dụng như thế nào. Theo dõi chỉ tổng request mỗi giây có thể che mất sự thay đổi trong workload mix, tenant distribution hoặc hành trình nghiệp vụ.

### Những chỉ số traffic cơ bản

| Chỉ số | Ý nghĩa | Cách phân tích |
|---|---|---|
| Request rate | Số request theo đơn vị thời gian | Theo service, endpoint, method, region và status |
| Transaction rate | Số giao dịch nghiệp vụ được tạo/hoàn tất | Phân biệt attempted, accepted, completed và failed |
| Active users/sessions | Người dùng hoặc phiên hoạt động | Theo cohort/tenant, tránh đưa identifier cá nhân vào metric |
| Active tenants | Số tenant có sử dụng trong cửa sổ | Nhận diện tenant mới, tenant lớn và thay đổi phân bố |
| Concurrency | Số request/session đang xử lý đồng thời | Liên hệ với thread, connection và worker pool |
| Payload size | Kích thước request/response | Theo percentile và endpoint |
| Traffic mix | Tỷ lệ operation hoặc journey | Phát hiện chức năng mới chiếm tỷ trọng cao |
| Geographic distribution | Phân bố theo region/zone | Liên hệ network latency và failover |
| Retry rate | Tỷ lệ request được thử lại | Phát hiện timeout hoặc client retry storm |
| Background throughput | Số job/event được xử lý | So sánh production rate với backlog và schedule |

Đối với transaction, cần phân biệt request được gửi, request được chấp nhận, transaction được commit và workflow hoàn tất. Ví dụ, API tạo đơn trả HTTP 202 không có nghĩa đơn hàng đã thanh toán và được fulfillment. Business telemetry nên theo dõi state transition cuối cùng của hành trình.

### Phân tích traffic theo chiều

Traffic nên được phân tích theo các chiều có ý nghĩa và có cardinality kiểm soát:

- Service và component.
- Endpoint/API operation hoặc business journey.
- HTTP method/status class hoặc error class.
- Region/zone và deployment ring.
- Tenant tier/cohort thay vì identifier tự do.
- Client type hoặc application version.
- Release/build hoặc feature flag cohort.
- Time window và business calendar.
- Dependency hoặc downstream operation.

Không tạo metric label cho từng user ID, request ID, email hoặc giá trị tùy ý. Cardinality quá cao làm tăng chi phí telemetry và có thể làm hệ thống monitoring suy giảm. Identifier chi tiết nên nằm trong log/trace có quyền truy cập, được sampling và retention phù hợp.

### So sánh actual với forecast

So sánh traffic thực tế với forecast theo cùng khoảng thời gian và cùng định nghĩa. Nếu forecast dự đoán 10.000 transaction hoàn tất/ngày nhưng dashboard đếm 10.000 request nhận vào, hai số không tương đương. Ghi rõ đơn vị đo, nguồn, filter, timezone và trạng thái nghiệp vụ.

Các câu hỏi phân tích:
- Traffic tăng do người dùng mới, tenant mới, campaign hay retry?
- Tăng tập trung ở endpoint nào?
- Tỷ lệ transaction hoàn tất có tăng cùng request rate không?
- Traffic có dịch chuyển sang region hoặc tenant lớn không?
- Có job/batch chạy trùng peak không?
- Có thay đổi client version hoặc feature flag không?
- Traffic tăng có vượt capacity, quota hoặc support coverage không?

### Phát hiện traffic bất thường

Bất thường có thể là spike, drop, shift, seasonality break hoặc phân bố lệch. Một spike không phải lúc nào cũng xấu: campaign có thể tạo tăng trưởng dự kiến. Một traffic drop có thể do outage, DNS, auth, client release hoặc thay đổi business behavior.

Khi phát hiện:
1. Xác nhận dữ liệu telemetry đang cập nhật và query/filter đúng.
2. So sánh với baseline và forecast cùng khung thời gian.
3. Phân rã theo region, endpoint, tenant cohort và client version.
4. Kiểm tra release, feature flag, routing và dependency.
5. Đối chiếu business event và support request.
6. Đánh giá capacity, quota và cost impact.
7. Ghi nhận kết luận, mức độ tin cậy và hành động tiếp theo.

## Theo dõi lỗi và độ tin cậy

Theo dõi lỗi cần phân biệt lỗi kỹ thuật với kết quả nghiệp vụ. Một request có status 200 vẫn có thể trả dữ liệu sai hoặc workflow không hoàn tất. Ngược lại, một số lỗi 4xx do client gửi dữ liệu không hợp lệ có thể không phản ánh lỗi availability của service nhưng vẫn tạo nhu cầu hỗ trợ.

### Phân loại lỗi

| Nhóm lỗi | Ví dụ | Hướng điều tra |
|---|---|---|
| Client/input | Validation failure, malformed request, unsupported version | API contract, client behavior, documentation |
| Authentication/authorization | Token expired, permission denied, identity provider error | Identity, role, policy, clock, token audience |
| Application | Exception, unhandled state, business rule defect | Release, code path, feature flag, logs/traces |
| Dependency | Timeout, 5xx, throttling, connection failure | Dependency health, quota, retry, vendor status |
| Infrastructure | CPU/memory/disk/network saturation, node failure | Platform, autoscaling, capacity, failure domain |
| Data | Constraint violation, stale read, migration mismatch, duplicate | Schema, consistency, transaction, replay |
| Configuration | Missing setting, wrong endpoint, certificate or secret issue | Config version, deployment, secret rotation |
| Operational | Queue backlog, scheduled job failure, alert routing gap | Worker, schedule, permissions, runbook |

### Tỷ lệ lỗi cần đúng mẫu số

Error rate có thể được tính theo request, transaction hoặc journey. Mỗi loại trả lời câu hỏi khác nhau. Ví dụ:

- Request error rate = số request lỗi / tổng request được tính trong phạm vi.
- Transaction failure rate = số transaction thất bại / tổng transaction đã bắt đầu.
- Journey failure rate = số hành trình không hoàn tất / tổng hành trình bắt đầu.
- Dependency failure rate = số call đến dependency lỗi / tổng call tương ứng.

Định nghĩa phải chỉ rõ loại lỗi nào được tính, loại nào loại trừ, cách xử lý timeout, cancellation, retry và duplicate. Nếu retry thành công sau một lần lỗi, request-level error và journey-level success có thể kể câu chuyện khác nhau.

### Theo dõi latency và tail behavior

Theo dõi p50, p90, p95, p99 và maximum khi phù hợp. Average có thể che giấu nhóm request rất chậm. Phân tích theo endpoint, region, tenant cohort, payload size và dependency call.

Latency cần đo đúng boundary:
- Client-perceived latency.
- Gateway/edge latency.
- Application processing time.
- Database/query time.
- Dependency call duration.
- Queue wait và end-to-end completion time.

Không cộng các percentile độc lập để suy ra end-to-end percentile. Dùng trace hoặc histogram cùng boundary để phân tích request cụ thể.

### Timeout, retry và circuit breaker

Retry có thể giúp vượt lỗi tạm thời nhưng cũng khuếch đại tải khi dependency đang suy giảm. Theo dõi:
- Timeout rate và timeout duration.
- Retry attempts per request.
- Retry success/failure.
- Circuit breaker open/half-open events.
- Connection pool wait và exhaustion.
- Duplicate operation hoặc idempotency conflict.
- Queue redelivery và dead-letter rate.

Nếu retry tăng cùng dependency latency và queue depth, có nguy cơ retry storm. Kiểm tra backoff, jitter, retry budget, timeout hierarchy và idempotency. Không tăng retry limit một cách phản xạ vì điều đó có thể kéo dài request và làm tăng tải downstream.

### Error budget và SLO

Theo dõi error budget còn lại và burn rate theo các cửa sổ phù hợp với policy. Error budget giúp đánh giá mức rủi ro của release và ưu tiên reliability work. Khi burn rate tăng nhanh, cần xác định journey, region, tenant và nguyên nhân, sau đó cân nhắc freeze change, giảm traffic hoặc kích hoạt incident process theo quy định.

Không dùng một dashboard availability chung cho mọi capability nếu SLO khác nhau. SLI phải đo đúng user-visible outcome và có định nghĩa ổn định. Khi SLI query hoặc SLO target thay đổi, ghi version và thời điểm hiệu lực để so sánh lịch sử chính xác.

## Dashboard phục vụ người vận hành

Dashboard cần hỗ trợ một câu hỏi hoặc quyết định cụ thể. Không tạo một trang chứa hàng trăm panel mà không có thứ tự ưu tiên.

### Các dashboard nên có

| Dashboard | Người dùng chính | Nội dung |
|---|---|---|
| Service overview | On-call, service owner | Availability, latency, error, traffic, dependency health |
| User journey | Product, operations, support | Journey started/completed/failed, conversion, pending state |
| Dependency | Technical lead, platform team | Call rate, latency, error, timeout, quota, vendor status |
| Capacity | SRE/platform | CPU, memory, storage, connection, queue, autoscaling, headroom |
| Cost | FinOps, service owner | Cost by service/resource/unit, forecast, anomaly, budget |
| Support operations | Support lead, service owner | Ticket volume, severity, response/resolution, recurring themes |
| Release health | Release owner, on-call | Version/cohort, canary metrics, errors, rollback/feature flag |
| Security/operations | Security and operations | Access events, audit, certificate, policy and control status |

### Thiết kế dashboard dễ dùng

- Đặt SLI/SLO và tình trạng user journey ở phần đầu.
- Hiển thị traffic, errors và latency theo cùng time range.
- Cho phép drill-down từ service đến component/dependency.
- Hiển thị release marker, deployment và incident annotation.
- Ghi timezone, unit, query/filter và refresh time.
- Dùng percentile/histogram cho latency, không chỉ average.
- Phân biệt actual, baseline, target và threshold.
- Hiển thị missing telemetry hoặc stale data.
- Có link đến runbook, service catalog và incident process.
- Giới hạn label/cardinality và không lộ dữ liệu nhạy cảm.
- Có dashboard riêng cho on-call và dashboard phân tích dài hạn.

Một dashboard không có data freshness indicator có thể khiến người trực tin rằng dịch vụ bình thường trong khi telemetry pipeline đã ngừng. Theo dõi chính pipeline observability: scrape delay, ingestion lag, dropped events, trace sampling và alert evaluation health.

## Alerting từ tín hiệu vận hành

Dashboard giúp người xem chủ động điều tra; alert cần yêu cầu hành động. Alert tốt phải gắn với tác động hoặc nguy cơ rõ ràng, có owner, severity, route và runbook.

### Nguyên tắc thiết kế alert

- Alert trên user-visible symptom hoặc SLO burn khi có thể.
- Dùng saturation/queue/dependency signals để cảnh báo sớm.
- Có ngưỡng, cửa sổ và duration được kiểm chứng.
- Tránh page cho mọi lỗi đơn lẻ hoặc metric nhiễu.
- Phân biệt page, ticket và informational notification.
- Có owner và escalation route.
- Có runbook với bước triage và điều kiện hành động.
- Có deduplication, grouping, inhibition và maintenance handling.
- Kiểm tra alert end-to-end từ firing đến acknowledgement.
- Theo dõi alert noise, false positive và missed detection.

### Page, ticket và notification

| Loại | Khi dùng | Kỳ vọng |
|---|---|---|
| Page | Tác động đang diễn ra hoặc cần phản ứng ngay ngoài giờ | Có người nhận và hành động trong thời gian mục tiêu |
| Ticket | Cần xử lý nhưng không yêu cầu phản ứng tức thời | Có owner, priority và deadline |
| Notification | Thông tin hoặc xu hướng cần biết | Không tạo nghĩa vụ phản ứng khẩn cấp |

Không nâng mọi cảnh báo thành page. Paging quá nhiều gây alert fatigue; cảnh báo quan trọng dễ bị bỏ qua. Ngược lại, vấn đề critical chỉ tạo ticket có thể bị xử lý quá muộn.

### Theo dõi chất lượng alert

Các chỉ số hữu ích:
- Alert count theo service/severity.
- Actionable alert ratio.
- False positive rate.
- Alert-to-incident conversion.
- Time to acknowledge.
- Time to engage correct owner.
- Duplicate page rate.
- Unowned alert count.
- Silenced/muted duration.
- Missed alert discovered after incident.

Review alert sau incident và theo chu kỳ. Nếu alert không dẫn đến hành động, hãy xem có thể chuyển thành dashboard metric hoặc ticket hay cần thay đổi threshold/query.

## Theo dõi chi phí và hiệu quả sử dụng tài nguyên

Chi phí vận hành cần được theo dõi cùng traffic, capacity và kết quả nghiệp vụ. Một hóa đơn tăng không tự động là vấn đề; cần biết tăng do tăng trưởng, thay đổi pricing, scale, data retention, network egress hay inefficiency.

### Các lớp chi phí

- Compute: VM, container, serverless invocation, accelerator.
- Storage: block, object, database storage, snapshot, backup.
- Database: instance hours, IOPS, query/throughput tier, read replica.
- Network: egress, NAT, load balancer, inter-zone/inter-region traffic.
- Messaging: broker capacity, partition, request, retention, data transfer.
- Observability: log ingestion, metric series/cardinality, trace volume, retention.
- Security: scanning, key management, audit storage, security service usage.
- Vendor/API: request quota, transaction, seat, license, support tier.
- Backup/DR: replicated storage, restore test, reserved capacity.
- Support operations: ticket handling effort, on-call load and repeated manual work.

### Cost allocation và ownership

Mỗi chi phí nên được gắn với service, environment, team hoặc business capability bằng tag/label/account structure. Tag cần chuẩn hóa và được kiểm tra tự động; thiếu tag khiến chi phí rơi vào shared/unallocated bucket.

Các chiều thường dùng:
- Service ID và component.
- Environment (production, staging, development).
- Team/cost center và owner.
- Region/zone.
- Product/capability.
- Tenant tier hoặc cohort khi policy và billing model cho phép.
- Resource type và usage unit.
- Vendor/product/contract.

Không đưa customer identity hoặc dữ liệu cá nhân vào cost label. Nếu cần phân tích theo tenant, dùng identifier được kiểm soát hoặc nhóm tier.

### Unit economics

Tổng chi phí không cho biết hiệu quả nếu traffic và business volume thay đổi. Theo dõi chi phí trên đơn vị có ý nghĩa:
- Cost per request.
- Cost per successful transaction.
- Cost per active tenant.
- Cost per completed workflow.
- Cost per GB stored hoặc transferred.
- Cost per message processed.
- Cost per support case resolved.

Định nghĩa mẫu số nhất quán. Cost per request có thể giảm trong khi cost per successful transaction tăng nếu lỗi hoặc retry tăng. Cost per active tenant có thể che giấu tenant lớn; nên phân tích theo cohort/tier.

### Actual, forecast và budget

Theo dõi:
- Actual cost theo ngày/tháng.
- Forecast đến cuối kỳ.
- Budget và variance.
- Committed/reserved spend.
- One-time cost của migration, restore hoặc campaign.
- Cost anomaly và resource chưa được phân bổ.
- Unit cost theo traffic/transaction.
- Cost của non-production và idle resource.

Forecast cần dùng pricing hiện hành, committed discount, usage trend và kế hoạch growth. Ghi giả định và nguồn dữ liệu. Không extrapolate một ngày spike thành cả tháng mà không xem tính mùa vụ hoặc event.

### Phát hiện cost anomaly

Một anomaly có thể là:
- Compute scale tăng ngoài dự kiến.
- Log/trace ingestion tăng do debug hoặc cardinality.
- Retry làm tăng API/vendor call.
- Egress tăng sau thay đổi architecture.
- Storage/backup tăng do retention hoặc snapshot.
- Idle resource không được tắt.
- Quota/plan thay đổi giá.
- Một tenant hoặc job tạo tải bất thường.

Khi phát hiện:
1. Xác minh billing data đã cập nhật và phân loại theo đúng account/service.
2. So sánh actual với baseline, forecast và cùng chu kỳ trước.
3. Drill-down resource, region, usage type và tag.
4. Liên hệ usage với traffic, error, retry, deployment và job schedule.
5. Xác định tăng trưởng hợp lý hay inefficiency.
6. Đánh giá tác động nếu giảm scale, sampling hoặc retention.
7. Giao owner và theo dõi cost after change.

Không giảm tài nguyên chỉ để đạt budget nếu làm mất capacity headroom, backup coverage, security logging hoặc SLO. Cost optimization cần có guardrail và xác nhận của service owner.

## Liên hệ traffic, lỗi và chi phí

Phân tích đa tín hiệu giúp phân biệt tăng trưởng lành mạnh với sự cố hoặc lãng phí.

| Quan sát | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| Traffic tăng, cost tăng, unit cost ổn định | Tăng trưởng sử dụng bình thường | Business volume, forecast, capacity |
| Traffic ổn định, cost tăng | Inefficiency, pricing, telemetry hoặc resource leak | Resource usage, billing detail, deployment |
| Traffic tăng, error và latency tăng | Capacity hoặc dependency bottleneck | Saturation, queue, downstream latency |
| Traffic giảm, error tăng | Outage, auth, routing hoặc client issue | Journey funnel, region, release, DNS |
| Retry tăng, vendor cost tăng | Timeout/throttling gây retry amplification | Retry trace, vendor quota, circuit breaker |
| Log volume tăng, cost tăng | Debug logging/cardinality hoặc incident noise | Log level change, ingestion rate, labels |
| CPU thấp nhưng latency cao | Lock, I/O, network hoặc dependency wait | Trace spans, database wait, connection pool |
| Ticket tăng, metrics ổn định | UX, access, documentation hoặc workflow issue | Ticket taxonomy, user journey, feedback |
| Ticket giảm nhưng error tăng | Reporting friction hoặc support channel bị lỗi | Intake availability, telemetry, customer contact |
| Queue age tăng và cost tăng | Worker throughput thấp hoặc retry loop | Consumer lag, worker saturation, dead-letter |

### Correlation không chứng minh causation

Hai metric tăng cùng lúc chưa chứng minh một metric gây ra metric kia. Cần so sánh timestamp, cohort, component và thay đổi gần đây. Dùng trace, request ID, deployment annotation và controlled comparison khi phù hợp. Ghi giả thuyết và mức tin cậy thay vì khẳng định nguyên nhân khi chỉ có tương quan.

## Theo dõi yêu cầu hỗ trợ thực tế

Support request là tín hiệu trực tiếp về trải nghiệm và nhu cầu của người dùng. Chúng bổ sung góc nhìn mà telemetry kỹ thuật không thể quan sát đầy đủ: câu hỏi về quy trình, khó hiểu giao diện, thiếu quyền, lỗi dữ liệu, onboarding, hành vi bất thường hoặc kỳ vọng không được đáp ứng.

### Phân loại yêu cầu hỗ trợ

| Category | Ví dụ | Nhóm xử lý thường gặp |
|---|---|---|
| Access/account | Không đăng nhập, thiếu role, tenant chưa provision | Identity/platform/service owner |
| Functional issue | Hành động nghiệp vụ không hoàn tất hoặc kết quả sai | Application/product team |
| Performance | Chậm, timeout, trang tải lâu | SRE/application/platform |
| Data issue | Dữ liệu thiếu, trùng, sai trạng thái hoặc không đồng bộ | Data owner/application |
| Integration | API key, webhook, callback, partner connection | Integration owner/vendor |
| How-to/documentation | Không biết thao tác, thiếu hướng dẫn | Support/documentation owner |
| Billing/cost | Usage, quota, invoice hoặc cost allocation | FinOps/vendor/account owner |
| Security/privacy | Nghi ngờ truy cập trái phép hoặc lộ dữ liệu | Security/privacy response |
| Change/request | Cần tính năng, cấu hình hoặc quota mới | Product/change process |
| Incident communication | Cần cập nhật tác động, workaround hoặc ETA | Incident communications lead |

Ticket taxonomy cần đủ chi tiết để phân tích xu hướng nhưng không quá phức tạp khiến agent chọn sai category. Có thể cho phép category ban đầu rồi cập nhật sau triage.

### Trường thông tin tối thiểu của ticket

- Ticket ID và internal incident/problem/change ID nếu liên quan.
- Thời điểm tạo, lần cập nhật và timezone.
- Requester/customer segment hoặc tenant reference theo policy.
- Service, component, environment, region và release nếu biết.
- Category, severity/priority và business impact.
- Mô tả triệu chứng và hành động người dùng đã thử.
- Error code, correlation/request ID đã được làm sạch.
- Ảnh chụp/log attachment đã kiểm tra dữ liệu nhạy cảm.
- Owner/queue, status, next action và due time.
- First response time, resolution time và reopen count.
- Resolution summary, workaround và knowledge article.
- Customer communication status và follow-up.

Không yêu cầu người dùng gửi password, token, full payment details hoặc dữ liệu cá nhân không cần thiết. Hướng dẫn họ cung cấp timestamp, hành động, error message và reference ID đã làm sạch.

### Severity và priority

Severity phản ánh mức tác động; priority phản ánh thứ tự xử lý theo urgency và business need. Không nên dùng hai khái niệm thay thế nhau.

| Mức | Tác động tham khảo | Xử lý |
|---|---|---|
| Critical | Nhiều người dùng hoặc capability cốt lõi bị gián đoạn, có rủi ro dữ liệu/bảo mật nghiêm trọng | Kích hoạt incident process và paging theo policy |
| High | Chức năng quan trọng suy giảm, nhiều người bị ảnh hưởng hoặc workaround hạn chế | Ưu tiên xử lý, owner rõ và cập nhật định kỳ |
| Medium | Tác động giới hạn, có workaround và không gây nguy cơ tức thời | Ticket có deadline và theo dõi |
| Low | Câu hỏi, yêu cầu cải tiến hoặc lỗi nhỏ | Xử lý theo queue/backlog |

Mức thực tế phải theo incident/support policy của tổ chức. Một ticket từ khách hàng quan trọng không tự động là Critical nếu không có impact tương ứng; ngược lại, một lỗi âm thầm gây sai dữ liệu có thể rất nghiêm trọng dù ít người báo.

### Theo dõi vòng đời support request

Các trạng thái phổ biến:
- New: yêu cầu vừa được nhận.
- Triaged: đã phân loại và đánh giá impact.
- Assigned: đã có owner/queue.
- In progress: đang điều tra hoặc thực hiện.
- Waiting on requester: cần thông tin từ người gửi.
- Waiting on dependency/vendor: đang chờ bên ngoài.
- Mitigated: đã có workaround giảm tác động.
- Resolved: đã xử lý và xác minh.
- Closed: hoàn tất theo quy trình.
- Reopened: vấn đề tái diễn hoặc giải pháp không hiệu quả.

Trạng thái “waiting” cần có next update time và owner theo dõi. Không để ticket nằm chờ vô thời hạn. Nếu chờ vendor, liên kết vendor case ID và cập nhật nội bộ; nếu chờ requester, nêu rõ thông tin cần cung cấp.

### Chỉ số support operations

- Ticket volume theo service/category/severity.
- New versus reopened ticket.
- Time to first response.
- Time to triage/assign.
- Time to mitigation và time to resolution.
- SLA attainment theo support policy.
- Backlog age và unassigned ticket.
- Escalation rate.
- Customer satisfaction/feedback nếu được thu thập phù hợp.
- Repeat contact rate và recurring issue.
- Ticket deflection/knowledge article usage khi đo đúng cách.

Không tối ưu chỉ số thời gian đóng ticket bằng cách đóng sớm mà chưa xác minh kết quả. Đo reopen, repeat contact và user outcome để tránh tạo động cơ xử lý bề mặt.

## Từ yêu cầu hỗ trợ đến incident, problem và change

Không phải ticket nào cũng là incident. Quy trình cần chuyển đúng loại record để vấn đề được xử lý ở cấp độ phù hợp.

### Khi nào nâng thành incident?

Nâng ticket thành incident khi có tác động đang diễn ra hoặc nguy cơ ảnh hưởng đến availability, integrity, confidentiality, critical journey hoặc SLO. Dấu hiệu:
- Nhiều ticket cùng triệu chứng trong một cửa sổ.
- Error/latency/availability vượt guardrail.
- Một tenant/region lớn không thể sử dụng capability quan trọng.
- Data corruption, duplicate transaction hoặc security event.
- Dependency outage hoặc cascade failure.
- Cần điều phối nhiều team, vendor hoặc communications.

Ticket có thể được liên kết với incident thay vì xóa hoặc thay thế. Giữ requester context và communication history.

### Problem management

Problem record phù hợp khi cần tìm và loại bỏ nguyên nhân gốc của incident lặp lại hoặc lỗi tiềm ẩn. Tạo problem khi:
- Có nhiều incident cùng root cause.
- Workaround tồn tại lâu nhưng chưa có permanent fix.
- Lỗi tái diễn sau khi đóng ticket.
- Có known error cần tài liệu hóa.
- Technical debt làm tăng support burden hoặc operational risk.

Problem record cần root cause status, known workaround, owner, corrective action và verification.

### Change management

Change record cần khi giải pháp yêu cầu thay đổi production configuration, code, infrastructure, data hoặc access. Đánh giá impact, test, approval, rollout, rollback và evidence. Không thực hiện thay đổi production tùy tiện trong ticket support mà bỏ qua change policy.

### Feedback loop

Support insight cần được đưa về:
- Product backlog cho UX hoặc capability gap.
- Engineering backlog cho defect và reliability improvement.
- Documentation/runbook cho hướng dẫn thiếu.
- Access review cho role/provisioning issue.
- Capacity plan cho demand growth.
- Vendor management cho dependency/support issue.
- ORR/risk register cho readiness gap và residual risk.

Một ticket chỉ được coi là đóng vòng khi người gửi nhận được phản hồi phù hợp và hành động dài hạn có owner nếu vấn đề cần giải quyết tiếp.

## Hỗ trợ yêu cầu trong ca trực và bàn giao

Đội vận hành cần biết ticket nào có thể xử lý trong support queue, ticket nào phải gọi on-call, và ticket nào cần chuyển đến service owner hoặc security response. Handover giữa ca cần giữ nguyên bối cảnh.

### Quy tắc escalation

Escalate ngay theo policy khi:
- Có dấu hiệu security/privacy incident.
- Critical user journey ngừng hoạt động hoặc data integrity bị đe dọa.
- Nhiều người dùng/tenant cùng bị ảnh hưởng.
- SLO burn hoặc impact tăng nhanh.
- Ticket trùng cho thấy incident chưa được nhận diện.
- Support team không có quyền hoặc kỹ năng để xử lý an toàn.
- Cần hành động production có rủi ro hoặc quyền cao.
- Vendor dependency cần emergency route.

### Handover ticket

Handover cần nêu:
- Ticket/incident ID và requester context cần thiết.
- Impact và severity hiện tại.
- Triệu chứng đã xác minh và giả thuyết chưa xác minh.
- Timeline và evidence reference.
- Các bước đã thử, kết quả và workaround.
- Owner hiện tại, owner tiếp theo và next checkpoint.
- Vendor case/dependency status nếu có.
- Dữ liệu cần requester bổ sung.
- Security/privacy handling constraints.
- Điều kiện escalate hoặc close.

Không chuyển ticket bằng cách chỉ đổi assignee mà không ghi bối cảnh. Người nhận cần xác nhận ownership và biết khi nào phải cập nhật requester.

## Liên kết support với telemetry mà không xâm phạm quyền riêng tư

Correlation giữa ticket và telemetry giúp giảm thời gian điều tra, nhưng cần giới hạn dữ liệu và quyền truy cập.

### Correlation fields

Có thể dùng:
- Request ID hoặc trace ID do hệ thống sinh.
- Incident ID và ticket ID.
- Service/release/environment/region.
- Operation name hoặc endpoint template.
- Timestamp và timezone.
- Tenant cohort hoặc pseudonymous reference.
- Error class và dependency operation.

Không dùng email, tên thật, số điện thoại hoặc raw payload làm label metric. Nếu cần đối chiếu user cụ thể, thực hiện trong hệ thống có quyền phù hợp và audit.

### Hướng dẫn requester gửi thông tin hữu ích

Support form hoặc knowledge article có thể yêu cầu:
- Thời điểm xảy ra và timezone.
- Trang/chức năng/API đang dùng.
- Các bước tái hiện.
- Thông báo lỗi đã làm sạch.
- Request/reference ID nếu hiển thị.
- Môi trường và tenant reference theo hướng dẫn.
- Kết quả mong đợi và kết quả thực tế.
- Mức độ ảnh hưởng và có workaround không.

Không yêu cầu requester tự thu thập packet kỹ thuật phức tạp hoặc gửi dữ liệu nhạy cảm qua email không được bảo vệ. Support agent có thể hướng dẫn họ dùng kênh an toàn được tổ chức phê duyệt.

## Theo dõi sau release và progressive rollout

Trong giai đoạn ngay sau release, theo dõi cần tập trung vào thay đổi so với baseline và sự khác biệt giữa cohort đã nhận release với cohort chưa nhận.

### Release marker và cohort

Dashboard nên hiển thị:
- Deployment start/end và rollout stage.
- Build/image digest.
- Feature flag state.
- Region/tenant/cohort đã nhận release.
- Traffic percentage hoặc request count theo version.
- Error, latency, SLO và business outcome theo cohort.
- Rollback hoặc config change event.

So sánh cohort cần kiểm soát khác biệt về traffic, region, tenant size và time window. Nếu cohort mới có tỷ lệ lỗi cao, xác minh không phải do traffic mix khác nhau.

### Giai đoạn quan sát

Mỗi rollout gate cần quy định:
- Cửa sổ quan sát hoặc số lượng transaction tối thiểu.
- SLI/SLO và business KPI.
- Error/latency/saturation guardrail.
- Dependency health và quota.
- Cost anomaly hoặc retry amplification.
- Alert route và người trực.
- Điều kiện mở rộng, giữ nguyên hoặc rollback.
- Người có thẩm quyền chuyển giai đoạn.

Không đặt thời gian quan sát cố định cho mọi service. Một service có giao dịch hiếm hoặc batch theo ngày cần quan sát đủ chu kỳ để kiểm tra hành vi đó.

### Sau khi hoàn tất rollout

Tiếp tục theo dõi trend, ticket, cost và capacity sau khi canary kết thúc. Một regression có thể chỉ xuất hiện khi cache ấm, data volume tăng, batch chạy hoặc nhiều tenant hoạt động đồng thời. Gắn post-release observation vào release record và chuyển finding thành action có owner.

## Quản lý chi phí telemetry và chất lượng dữ liệu quan sát

Monitoring cũng tiêu thụ tài nguyên và có thể tạo chi phí đáng kể. Log quá chi tiết, metric cardinality cao và trace sampling không phù hợp có thể làm chi phí tăng hoặc làm observability platform quá tải.

### Kiểm soát telemetry cost

- Chuẩn hóa metric label và tránh label có giá trị không giới hạn.
- Dùng log level phù hợp; không để debug logging kéo dài trong production.
- Sampling trace theo policy và tăng sampling có mục tiêu khi điều tra.
- Thiết lập retention theo loại dữ liệu và nhu cầu incident/audit.
- Giảm duplicate event và noisy log.
- Theo dõi ingestion, dropped data và query cost.
- Gắn chi phí observability với service/team.
- Giữ audit/security log theo yêu cầu bắt buộc, không tối ưu bằng cách xóa control cần thiết.

### Data quality của telemetry

Kiểm tra:
- Missing metrics hoặc missing dimensions.
- Delayed ingestion và out-of-order events.
- Duplicate log/event.
- Clock skew.
- Broken trace propagation.
- Incorrect service/environment labels.
- Query/filter thay đổi mà không version hóa.
- Cardinality explosion.
- Sampling bias hoặc loss ở peak load.

Một dashboard đẹp nhưng dữ liệu thiếu không phải bằng chứng vận hành đáng tin. Theo dõi pipeline telemetry như một dependency quan trọng và có alert cho chính monitoring system.

## Review định kỳ và operational feedback

Theo dõi cần có nhịp review phù hợp với criticality và volatility. Review có thể hằng ngày trong giai đoạn sau release, hằng tuần cho trend và hằng tháng cho cost/capacity, nhưng lịch cụ thể cần theo policy và hoạt động thực tế.

### Daily/shift review

- Incident và alert đang mở.
- Traffic/error/latency so với baseline.
- Queue/backlog và dependency status.
- Ticket critical/high và next update.
- On-call coverage và handover.
- Cost anomaly có tác động tức thời.
- Change/release sắp tới có rủi ro.

### Weekly service review

- SLI/SLO và error budget trend.
- Recurring error, incident và support theme.
- Capacity headroom, growth và quota.
- Cost actual/forecast và unit economics.
- Alert noise, unowned alert và runbook gap.
- Problem/change action và overdue item.
- Vendor issue và support performance.
- Customer/user feedback và documentation need.

### Monthly/quarterly review

- SLO suitability và business journey changes.
- Forecast, architecture/capacity và cost optimization.
- Support volume trend và staffing/coverage.
- Vendor contract/entitlement và dependency risk.
- Backup/restore, failover và operational exercise.
- Risk acceptance expiry và ORR follow-up.
- Ownership, service catalog và documentation freshness.

Không biến review thành cuộc họp đọc dashboard. Mỗi review cần câu hỏi, quyết định và action. Ghi rõ người quyết định, evidence, owner, due date và tiêu chí đóng.

## Runbook theo dõi và triage

Một runbook nên hướng dẫn người trực đi từ tín hiệu đến quyết định an toàn. Các bước phải phù hợp với quyền và công cụ thực tế.

### Triage khi traffic tăng bất thường

1. Xác minh metric và cửa sổ thời gian.
2. So sánh baseline/forecast.
3. Phân rã theo endpoint, region, tenant cohort và client version.
4. Kiểm tra release/feature flag/campaign.
5. Xem concurrency, queue, CPU, memory, database và dependency.
6. Kiểm tra error, latency, retry và cost trend.
7. Xác định có cần scale, rate limit hoặc degrade feature theo policy.
8. Ghi incident/change nếu cần và theo dõi SLO.

### Triage khi error tăng

1. Xác nhận user-visible impact và SLI.
2. Phân loại lỗi client/application/dependency/infrastructure/data.
3. Dùng trace/request ID để tìm component và dependency.
4. So sánh version/cohort trước và sau release.
5. Kiểm tra recent change, config, certificate và quota.
6. Đánh giá retry/circuit breaker/queue.
7. Kích hoạt incident và vendor route khi đạt trigger.
8. Áp dụng mitigation đã được phê duyệt, xác minh recovery.

### Triage khi cost tăng

1. Xác minh billing period và data freshness.
2. So sánh actual, forecast, budget và unit cost.
3. Drill-down theo service/resource/region/tag.
4. Đối chiếu traffic, retry, log volume, storage và deployment.
5. Xác định growth hợp lý, pricing change hay inefficiency.
6. Đánh giá risk của việc giảm resource/retention/sampling.
7. Giao owner cho optimization và theo dõi sau thay đổi.

### Triage khi support request tăng

1. Nhóm ticket theo category, severity, service và thời điểm.
2. Tìm ticket có cùng triệu chứng hoặc request ID.
3. Đối chiếu telemetry và release marker.
4. Xác định incident/problem hay yêu cầu độc lập.
5. Chỉ định owner và cập nhật requester.
6. Tạo knowledge/runbook update nếu thiếu hướng dẫn.
7. Chuyển recurring issue vào problem/backlog.
8. Review trend sau khi giải pháp được triển khai.

### Ví dụ decision tree

    Signal detected
      |
      v
    Validate telemetry and time window
      |
      v
    Is there user or business impact?
      |-- No --> Create observation/ticket and monitor trend
      |
      +-- Yes
            |
            v
       Is impact critical or spreading?
            |-- Yes --> Declare/coordinate incident and page owner
            |
            +-- No --> Assign support/engineering ticket with priority
            |
            v
       Correlate traffic, errors, cost, release and dependencies
            |
            v
       Apply approved mitigation and verify SLI/business recovery
            |
            v
       Create problem/change actions and hand over follow-up

Decision tree chỉ là khung triage; severity, paging và quyền thay đổi phải theo incident policy của tổ chức.

## Mẫu operational monitoring record

Một record theo dõi có thể tổng hợp tín hiệu và action trong một khoảng thời gian. Mẫu dưới đây chỉ minh họa cấu trúc.

    monitoring_review:
      id: MON-2026-12-01-orders-api
      service: orders-api
      environment: production
      period:
        start: 2026-12-01T00:00:00Z
        end: 2026-12-02T00:00:00Z
        timezone: UTC
      release:
        id: REL-2026.12.4
        artifact_digest: approved-artifact-reference
      traffic:
        request_volume: measured-value-reference
        completed_transactions: measured-value-reference
        baseline_comparison: within-approved-range
      reliability:
        sli_dashboard: restricted-dashboard-reference
        error_budget_state: measured-state
        notable_errors:
          - category: dependency-timeout
            impact: limited-cohort
      cost:
        actual: billing-report-reference
        forecast: approved-forecast-reference
        unit_cost: measured-unit-cost
        anomaly: none-or-described
      support:
        new_tickets: measured-count
        critical_tickets: measured-count
        recurring_categories:
          - category-reference
      actions:
        - id: ACT-001
          owner: service-owner
          due_at: 2026-12-03T12:00:00Z
          status: open
          completion_criteria: documented-and-verified
      reviewed_by: operations-reviewer
      reviewed_at: 2026-12-02T08:00:00Z

Các giá trị đo trong mẫu phải lấy từ hệ thống thực tế. Không điền số giả hoặc trạng thái “within range” nếu chưa đối chiếu target/baseline. Reference đến dashboard, billing và ticket cần có quyền truy cập và retention phù hợp.

## Mẫu support ticket có liên kết telemetry

    support_request:
      ticket_id: SUP-0001
      created_at: 2026-12-01T10:14:00Z
      service: orders-api
      environment: production
      region: region-a
      category: performance
      severity: high
      requester_reference: approved-pseudonymous-reference
      summary: checkout request times out
      impact:
        affected_journey: checkout
        affected_scope: limited-cohort
      diagnostics:
        request_id: sanitized-request-reference
        trace_id: restricted-trace-reference
        observed_at: 2026-12-01T10:12:30Z
        error_class: dependency-timeout
      correlation:
        incident_id: INC-0001
        release_id: REL-2026.12.4
      ownership:
        queue: commerce-oncall
        owner: assigned-support-owner
        next_update_at: 2026-12-01T11:00:00Z
      status: in-progress
      resolution:
        workaround: pending
        verified_outcome: pending

Không lưu raw credential, payment data hoặc thông tin cá nhân không cần thiết. Ticket system nên kiểm soát quyền đọc attachment và link telemetry; người nhận chỉ truy cập dữ liệu theo vai trò.

## Ví dụ thực tế: traffic, lỗi, cost và support cùng tăng

Một ngày sau khi release checkout service, traffic tăng 35% so với cùng khung giờ của tuần trước. Error rate tăng nhẹ, p99 latency tăng mạnh và ticket về checkout timeout tăng. Chi phí compute và payment API cũng tăng nhanh hơn traffic.

### Điều tra ban đầu

On-call xác minh telemetry freshness, so sánh cùng time window và tách traffic theo region, tenant cohort và client version. Nhóm thấy phần lớn tăng trưởng đến từ một cohort đã bật feature flag mới. Trace cho thấy request gọi payment provider nhiều lần hơn do timeout và retry. Queue age tăng ở worker xử lý trạng thái payment.

### Đánh giá tác động

Product owner xác nhận người dùng có thể tạo checkout nhưng một số giao dịch bị pending lâu. Support team liên kết ticket với incident, thu thập request ID đã làm sạch và cập nhật requester. SRE xem error budget và dependency latency; FinOps drill-down thấy cost tăng do compute scale, retry call và log volume. Vendor owner kiểm tra quota/support status.

### Mitigation và xác minh

Theo runbook, release owner giảm cohort của feature flag và application team điều chỉnh retry theo cấu hình đã được review. Nhóm kiểm tra idempotency để tránh tạo duplicate payment, đối chiếu pending transaction và xác minh queue drain. Sau mitigation, p99, retry rate, queue age, transaction completion và ticket arrival rate được theo dõi qua cùng cửa sổ.

### Follow-up

Incident được đóng sau khi business flow và data reconciliation đạt tiêu chí. Problem record theo dõi nguyên nhân retry amplification; change record quản lý điều chỉnh client timeout/backoff; cost review đánh giá log volume và unit cost. Runbook được cập nhật với dấu hiệu retry amplification và dashboard được bổ sung panel theo feature cohort.

Ví dụ cho thấy telemetry, support request và cost data cần liên kết để phát hiện nguyên nhân. Chỉ nhìn CPU hoặc tổng request sẽ không đủ để hiểu vấn đề.

## Tích hợp theo dõi vào Operational Readiness Review

ORR cần xác minh đội nhận bàn giao có thể duy trì theo dõi thực tế và xử lý các tín hiệu sau khi mở production traffic. Người đánh giá nên kiểm tra:

1. Có baseline được tạo từ chu kỳ đại diện, có version, owner và nguồn không?
2. Traffic được đo theo request, transaction và business journey với định nghĩa rõ không?
3. Có phân tích theo endpoint, region, tenant cohort, client version và release không?
4. Error taxonomy phân biệt client, application, dependency, infrastructure, data và configuration không?
5. Latency có percentile và boundary rõ, không dựa riêng vào average không?
6. SLI/SLO và error budget có dashboard, query version và review owner không?
7. Alert có page/ticket/notification đúng severity, owner, route và runbook không?
8. Có theo dõi alert quality, telemetry freshness và observability pipeline không?
9. Cost có được phân bổ theo service/environment/owner và so sánh actual/forecast/budget không?
10. Có unit cost và cost anomaly detection phù hợp với workload không?
11. Support request có taxonomy, severity, owner, lifecycle và escalation path không?
12. Có liên kết ticket với incident, telemetry, release và dependency bằng reference an toàn không?
13. Có quy trình nâng ticket thành incident/problem/change và feedback về backlog không?
14. On-call có runbook triage cho traffic, errors, cost và support spike không?
15. Dashboard, alert, ticket và cost report có timezone, retention và quyền truy cập phù hợp không?
16. Có nhịp review, action owner, deadline và evidence đóng action không?
17. Sau release có rollout marker, cohort comparison, guardrail và rollback trigger không?
18. Có thể bàn giao ticket, incident và action xuyên ca mà không mất ownership không?

Bằng chứng có thể gồm baseline report, SLI/SLO dashboard, traffic profile, error taxonomy, alert exercise, paging acknowledgement, cost allocation/forecast, support workflow, sample ticket đã redact, incident/problem record, runbook, review minutes và action tracker. Bằng chứng phải chỉ rõ service, environment, release, khoảng thời gian và người chịu trách nhiệm.

Nếu dashboard có metric nhưng không ai sở hữu, alert không có route hoặc ticket không có owner, readiness chưa được chứng minh. Nếu chi phí chỉ xem ở cấp toàn tổ chức, service owner có thể không biết resource nào đang tạo cost. Nếu support request không được phân loại và liên kết với telemetry, các vấn đề lặp lại có thể tiếp tục bị xử lý như những trường hợp riêng lẻ.

## Checklist theo dõi sau bàn giao

- [ ] Service owner, operations owner, support owner và on-call route được công bố.
- [ ] Baseline traffic, error, latency, capacity và cost có nguồn, cửa sổ và version.
- [ ] Traffic phân biệt request, transaction, journey và background workload.
- [ ] Có breakdown theo endpoint, region, tenant cohort, release và client version.
- [ ] Error taxonomy và mẫu số error rate được định nghĩa.
- [ ] Latency percentile, timeout, retry, queue và dependency health được theo dõi.
- [ ] SLI/SLO, error budget và dashboard có owner.
- [ ] Alert có severity, route, runbook, acknowledgement và fallback.
- [ ] Telemetry pipeline có freshness, ingestion lag và dropped-data monitoring.
- [ ] Cost được phân bổ theo service/resource/environment/team.
- [ ] Actual, forecast, budget variance và unit cost được review.
- [ ] Cost anomaly được đối chiếu với traffic, retry, logging và deployment.
- [ ] Support ticket có taxonomy, severity, owner, lifecycle và next update.
- [ ] Ticket liên kết incident/problem/change khi phù hợp.
- [ ] Requester được hướng dẫn cung cấp evidence an toàn và tối thiểu.
- [ ] Có quy trình escalation cho security, data integrity và critical journey.
- [ ] Handover xuyên ca ghi owner, impact, evidence, next action và checkpoint.
- [ ] Review cadence có record, decision, owner và deadline.
- [ ] Finding lặp lại được đưa vào problem/backlog/runbook/ORR follow-up.
- [ ] Release observation có cohort, guardrail, stop và rollback condition.
- [ ] Dashboard, ticket attachment và telemetry tuân thủ classification/access/retention.
- [ ] Cost optimization không làm suy giảm SLO, security logging hoặc recovery.
- [ ] Có ví dụ thực tế chứng minh đội đã xử lý tín hiệu và xác minh outcome.

Mục không áp dụng cần ghi lý do. Mục đạt cần có dashboard, ticket, exercise, review record hoặc bằng chứng vận hành tương ứng. Không đánh dấu đạt chỉ vì công cụ đã được cài đặt; cần chứng minh dữ liệu được thu thập đúng, cảnh báo đến đúng người, yêu cầu hỗ trợ được xử lý và action có thể theo dõi đến khi đóng.

## Những sai lầm thường gặp

- **Chỉ xem tổng request rate:** bỏ sót thay đổi workload mix và business outcome. Phân tích journey, endpoint và transaction.
- **Dùng average latency:** che giấu tail latency. Theo dõi percentile và trace theo boundary.
- **Đếm HTTP 200 là transaction thành công:** bỏ qua workflow pending hoặc thất bại sau response. Theo dõi business state completion.
- **Không có baseline:** không biết traffic/error/cost có bất thường hay không. Tạo baseline theo chu kỳ đại diện.
- **Threshold dựa trên cảm tính:** tạo false positive hoặc phát hiện muộn. Dựa trên SLO, capacity và response time.
- **Page cho mọi lỗi:** gây alert fatigue. Phân biệt page, ticket và notification.
- **Không giám sát telemetry pipeline:** dashboard có thể hiển thị dữ liệu cũ. Theo dõi freshness và ingestion health.
- **Metric label có user/request ID:** tạo cardinality và rủi ro privacy. Dùng cohort và correlation reference có kiểm soát.
- **Chỉ nhìn hóa đơn tổng:** không biết service/resource nào tạo cost. Dùng tagging, allocation và unit economics.
- **Cắt resource để giảm cost:** làm mất headroom hoặc backup/logging. Đánh giá guardrail và SLO trước khi tối ưu.
- **Không liên hệ retry với vendor cost:** bỏ sót retry amplification. Theo dõi attempt, dependency latency và cost per success.
- **Đóng ticket nhanh nhưng không xác minh:** tạo reopen và repeat contact. Đo outcome, recurrence và customer feedback.
- **Ticket không có owner hoặc next update:** yêu cầu bị bỏ quên khi đổi ca. Bắt buộc ownership và checkpoint.
- **Mọi ticket đều là incident:** làm quá tải incident process. Dùng severity và impact criteria.
- **Không nâng ticket lặp thành problem:** tiếp tục xử lý triệu chứng. Nhóm pattern và theo dõi root cause.
- **Không liên kết ticket với release:** khó tìm regression. Ghi release/cohort và deployment marker.
- **Không phân biệt waiting on vendor với resolved:** vấn đề vẫn mở nhưng bị bỏ quên. Theo dõi vendor case và next update.
- **Không review sau release:** regression có thể xuất hiện sau warm-up, batch hoặc traffic peak. Có post-release observation.
- **Review chỉ đọc dashboard:** không tạo quyết định hoặc action. Ghi owner, deadline và evidence đóng action.
- **Lưu ticket attachment không kiểm soát:** có thể lộ PII, secret hoặc dữ liệu production. Redact và giới hạn quyền.
- **Tối ưu cost bằng cách giảm telemetry bắt buộc:** làm suy yếu khả năng phát hiện/điều tra. Giữ control cần thiết và tối ưu theo policy.

Theo dõi lưu lượng, lỗi, chi phí và yêu cầu hỗ trợ thực tế giúp đội vận hành hiểu dịch vụ đang tạo ra giá trị và rủi ro như thế nào sau bàn giao. Khi baseline rõ, traffic và business outcome được đo đúng, lỗi được phân loại, chi phí gắn với usage, support request có owner và telemetry được liên kết an toàn, nhóm có thể phát hiện bất thường sớm, xử lý đúng tuyến và biến phản hồi thực tế thành cải tiến. Đây là phần tiếp nối của Operational Readiness Review: readiness chỉ được duy trì khi dịch vụ tiếp tục được quan sát, hỗ trợ và điều chỉnh dựa trên bằng chứng production.
