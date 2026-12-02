# Cải thiện telemetry và cảnh báo cho khoảng trống đã phát hiện

Postmortem có thể chỉ ra rằng đội phát hiện sự cố muộn, một user journey đã lỗi nhưng dashboard vẫn xanh, cảnh báo không đến đúng người trực hoặc tín hiệu có quá nhiều nhiễu để responder nhận ra điều quan trọng. Khi đó, hành động “thêm monitoring” nghe có vẻ hợp lý nhưng chưa đủ cụ thể. Nếu không xác định tín hiệu nào còn thiếu, ai cần nhận nó, thời điểm nào cần hành động và cách chứng minh cảnh báo hoạt động, khoảng trống cũ có thể vẫn tồn tại dưới một dashboard mới.

**Cải thiện telemetry và cảnh báo cho khoảng trống đã phát hiện** là năng lực chuyển phát hiện sau sự cố thành một hệ thống quan sát và cảnh báo có mục tiêu, có owner và có thể kiểm chứng. Nhóm cần xác định điều gì đã không được quan sát, chọn tín hiệu phản ánh đúng trạng thái kỹ thuật hoặc kết quả nghiệp vụ, thiết kế ngưỡng và điều kiện cảnh báo, route tới người có khả năng hành động, cung cấp runbook phù hợp và kiểm thử toàn bộ đường đi từ tín hiệu tới phản ứng.

Một telemetry tốt không chỉ tạo ra nhiều dữ liệu. Nó giúp trả lời câu hỏi vận hành đúng lúc: user journey nào đang hỏng, phạm vi ở đâu, mức độ thay đổi ra sao, dependency nào có dấu hiệu suy giảm và hành động tiếp theo cần ai thực hiện. Một alert tốt không chỉ firing; nó phải đủ chính xác, đủ sớm, có ngữ cảnh, đến đúng owner và tạo ra hành động hữu ích.

Bài học thuộc chương **Cải tiến phòng ngừa** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài học này tập trung vào việc khắc phục các khoảng trống telemetry và alerting được phát hiện trong incident/postmortem.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển một control gap trong postmortem thành yêu cầu quan sát và phát hiện cụ thể.
2. Chọn metric, log, trace, event, synthetic check hoặc integrity check phù hợp với failure mode.
3. Xây dựng SLI/SLO phản ánh user journey và business outcome.
4. Thiết kế alert threshold, window, burn rate, freshness và missing-data detection có cơ sở.
5. Phân biệt page, ticket, dashboard signal và informational event.
6. Thiết lập routing, ownership, acknowledgement, escalation và runbook.
7. Giảm alert fatigue, false positive, duplicate alert và blind spot.
8. Kiểm soát cardinality, sampling, privacy, retention và chi phí telemetry.
9. Kiểm thử end-to-end từ nguồn tín hiệu đến hành động của người trực.
10. Đo hiệu quả cải tiến sau khi triển khai bằng dữ liệu và diễn tập.

## 1. Bắt đầu từ khoảng trống đã được chứng minh

Không bắt đầu bằng câu “cần thêm dashboard”. Hãy quay lại causal analysis và xác định chính xác control nào không đạt mục tiêu.

Ví dụ:

- Business completion giảm nhưng chỉ có CPU và pod health alert.
- Queue backlog tăng nhưng không có tín hiệu oldest message age.
- Certificate hết hạn trước khi cảnh báo được gửi tới owner.
- Payment operation timeout nhưng không có cảnh báo pending/unknown vượt ngưỡng.
- Alert firing nhưng route tới team cũ, không có acknowledgement.
- Dashboard hiển thị dữ liệu cũ vì telemetry pipeline bị trễ nhưng không có freshness indicator.

### 1.1. Viết lại control gap thành detection requirement

Một requirement hữu ích cần nêu:

1. **Failure mode:** điều gì đã xảy ra hoặc có thể tái diễn?
2. **Observable condition:** tín hiệu nào có thể nhận biết failure mode?
3. **Impact relationship:** tín hiệu liên hệ thế nào với user/business impact?
4. **Detection objective:** cần phát hiện trước khi điều gì vượt ngưỡng?
5. **Scope:** service, region, tenant, operation hoặc dependency nào?
6. **Owner:** ai duy trì tín hiệu, rule và phản ứng?
7. **Action:** người nhận cần làm gì khi tín hiệu xuất hiện?
8. **Verification:** test nào chứng minh detection hoạt động?

Ví dụ:

> “Canary chỉ đo process health nên không phát hiện checkout completion giảm. Cần đo logical checkout completion theo revision và region, so sánh với baseline/SLO trong cửa sổ phù hợp, tự động dừng rollout theo guardrail đã được phê duyệt, route alert tới Release On-call và liên kết runbook rollback/verification. Kiểm thử bằng một canary exercise có failure injection.”

### 1.2. Phân biệt các loại khoảng trống

| Khoảng trống | Câu hỏi | Hướng cải thiện |
|---|---|---|
| Instrumentation gap | Không có dữ liệu cần thiết? | Thêm metric/log/trace/event |
| Signal quality gap | Có dữ liệu nhưng không phản ánh đúng impact? | Đổi định nghĩa SLI, unit hoặc aggregation |
| Threshold gap | Có metric nhưng ngưỡng không phù hợp? | Hiệu chỉnh threshold/window/burn rate |
| Coverage gap | Chỉ đo một region/cohort/path? | Bổ sung chiều quan sát và kiểm tra coverage |
| Freshness gap | Dữ liệu đến trễ hoặc bị đứng? | Đo ingestion lag/heartbeat/last update |
| Routing gap | Alert không đến đúng người? | Sửa ownership, schedule, escalation |
| Actionability gap | Người nhận không biết phải làm gì? | Runbook, context và decision criteria |
| Verification gap | Không biết alert có hoạt động? | Synthetic alert test và diễn tập |
| Governance gap | Rule không có owner/review? | Ownership, versioning và lifecycle |

### 1.3. Không nhầm mọi khoảng trống với alert gap

Một lỗi có thể cần sửa kiến trúc, capacity, permission hoặc automation thay vì thêm cảnh báo. Alert chỉ giúp phát hiện; nó không thay thế preventive control hoặc containment. Nếu postmortem cho thấy retry không có budget, ưu tiên sửa retry policy. Alert retry amplification là lớp phát hiện bổ sung, không phải biện pháp duy nhất.

## 2. Telemetry, monitoring và alerting khác nhau thế nào?

- **Telemetry:** dữ liệu được phát ra từ hệ thống, ứng dụng và hành trình nghiệp vụ, như metrics, logs, traces, events và profiles.
- **Monitoring:** việc thu thập, tổng hợp, phân tích và trình bày telemetry để hiểu trạng thái hệ thống.
- **Alerting:** cơ chế đánh giá điều kiện và thông báo khi cần người hoặc automation hành động.
- **Observability:** khả năng suy luận trạng thái bên trong hệ thống từ các tín hiệu bên ngoài, kể cả khi câu hỏi chưa được dự đoán trước.

Telemetry là nguyên liệu. Monitoring giúp nhìn thấy trạng thái. Alerting chọn những điều kiện cần phản ứng. Một hệ thống có nhiều telemetry nhưng thiếu ownership và alert design vẫn có thể phát hiện sự cố muộn.

### 2.1. Các loại tín hiệu chính

| Tín hiệu | Trả lời câu hỏi | Dùng tốt cho |
|---|---|---|
| Metrics | Bao nhiêu, nhanh/chậm đến mức nào, xu hướng ra sao? | Rate, latency, errors, saturation, queue age, SLI |
| Structured logs | Sự kiện cụ thể nào xảy ra và với context gì? | Error details, audit, state transition, job outcome |
| Distributed traces | Một request đi qua những thành phần nào và chậm ở đâu? | Dependency path, fan-out, critical path |
| Events | Có thay đổi trạng thái hoặc business event nào? | Deploy, config, failover, payment/order lifecycle |
| Synthetic checks | Một hành trình giả lập có hoạt động không? | Login, checkout, API journey, DNS/TLS |
| Profiles | CPU/memory được tiêu thụ ở đâu? | Hot path, allocation, contention |
| Integrity/reconciliation checks | Dữ liệu có còn tuân thủ invariant? | Duplicate, missing, mismatch, stale projection |

Không có một loại tín hiệu nào trả lời mọi câu hỏi. Metric cho biết tỷ lệ timeout tăng, trace giúp xác định dependency span, log cho biết error signature, business event xác nhận thao tác có hoàn tất hay không.

## 3. Đặt user journey và business outcome làm trọng tâm

CPU, memory và pod readiness là tín hiệu quan trọng nhưng không tự đại diện cho trải nghiệm người dùng. Một service có thể trả HTTP 200 trong khi đơn hàng không được xử lý; worker có thể healthy nhưng queue age tăng; database có thể online nhưng một shard hoặc tenant không truy cập được.

### 3.1. Bắt đầu từ journey

Với mỗi critical journey, mô tả:

- Người dùng/actor bắt đầu từ đâu?
- Các bước đồng bộ và bất đồng bộ nào diễn ra?
- Kết quả nào được coi là thành công?
- Thời hạn hoàn tất là bao lâu?
- Nguồn dữ liệu nào xác nhận kết quả?
- Failure có thể xuất hiện ở client, gateway, service, dependency hoặc downstream không?

Ví dụ journey tạo đơn:

1. Client gửi yêu cầu.
2. Checkout xác thực và tạo logical order.
3. Inventory giữ hàng.
4. Payment provider xử lý.
5. Order/ledger ghi nhận trạng thái.
6. Event được publish.
7. Notification hoặc downstream fulfillment xử lý.

Nếu chỉ đo HTTP response của bước 2, hệ thống có thể bỏ sót lỗi ở bước 4–7.

### 3.2. Định nghĩa outcome trước khi chọn metric

| Journey | Outcome có ý nghĩa | Metric gợi ý |
|---|---|---|
| Login | Phiên đăng nhập hợp lệ được tạo | Successful login / eligible login attempts |
| Checkout | Logical order có trạng thái cuối hợp lệ | Completed logical orders / eligible operations |
| Payment | Giao dịch có kết quả được đối soát | Reconciled operations / submitted operations |
| Report | Báo cáo đúng và đủ trong freshness contract | Successful fresh reports / scheduled reports |
| Messaging | Event được xử lý đúng hạn | Processed events within deadline / accepted events |
| Data export | File đúng schema, đủ record và được giao đúng hạn | Valid delivered exports / expected exports |

Định nghĩa success/failure cần thống nhất với Product/Business/Data owner. Không chọn metric chỉ vì nó dễ thu thập.

## 4. Thiết kế SLI và SLO có thể vận hành

SLI (Service Level Indicator) là phép đo phản ánh mức dịch vụ. SLO (Service Level Objective) là mục tiêu cho SLI trong một cửa sổ xác định. Error budget thể hiện phần không đạt mục tiêu được chấp nhận theo chính sách SLO.

### 4.1. Chọn SLI phù hợp

Các nhóm SLI thường dùng:

- Availability/success: tỷ lệ thao tác thành công.
- Latency: tỷ lệ thao tác hoàn thành trong deadline.
- Freshness: dữ liệu/báo cáo được cập nhật trong thời hạn.
- Correctness/integrity: tỷ lệ operation tuân thủ invariant hoặc được reconciliation.
- Durability: dữ liệu được lưu và có thể khôi phục theo cam kết.
- Throughput/capacity: lượng công việc xử lý được trong thời hạn.

### 4.2. Công thức success ratio

\[
\text{Success ratio} =
\frac{\text{Eligible operations completed correctly}}
{\text{Eligible operations}}
\]

Định nghĩa eligible operations phải loại trừ đúng các trường hợp không thuộc phạm vi đo, ví dụ request bị client hủy trước khi service nhận. Không loại bỏ các lỗi thật chỉ để metric đẹp hơn.

### 4.3. Latency SLI

Thay vì chỉ dùng average latency, có thể đo tỷ lệ operation hoàn thành trong deadline:

\[
\text{Latency SLI} =
\frac{\text{Operations completed within } T}
{\text{Eligible operations}}
\]

Percentile như p95/p99 hữu ích cho phân tích phân phối, nhưng SLO dạng good events/total events thường dễ liên hệ error budget hơn.

### 4.4. Freshness và asynchronous journey

Với pipeline bất đồng bộ, đo:

- Oldest unprocessed event age.
- Time từ accepted tới processed.
- Tỷ lệ event xử lý trước deadline.
- Số event trong DLQ hoặc bị retry quá ngưỡng.
- Consumer lag theo partition/group.

Queue depth thấp không đảm bảo freshness tốt nếu một message cũ bị kẹt. Oldest age thường phản ánh trải nghiệm chậm trễ rõ hơn.

### 4.5. Integrity SLI

Với dữ liệu quan trọng, có thể đo:

- Tỷ lệ logical operations có final state được đối soát.
- Số duplicate side effects đã xác nhận.
- Số invariant violations theo time window.
- Tỷ lệ export vượt qua schema/checksum/record-count validation.
- Tỷ lệ downstream projection nằm trong freshness contract.

Không dùng metric integrity để tuyên bố “không mất dữ liệu” nếu coverage hoặc nguồn đối chiếu chưa đầy đủ.

## 5. Chọn telemetry theo failure mode

Ánh xạ failure mode tới tín hiệu cần thiết giúp tránh thu thập dữ liệu tràn lan.

| Failure mode | Tín hiệu cần cân nhắc | Alert/điều tra |
|---|---|---|
| Latency tăng ở dependency | Client-side dependency latency, server latency, queue/wait time | So sánh caller và dependency |
| Retry storm | Attempts/logical operation, retry reason, retry budget exhaustion | Phát hiện amplification |
| Thread/connection pool cạn | Active/idle/wait/rejected, pool acquisition latency | Phân biệt pool wait với service time |
| Queue backlog | Oldest age, lag, throughput, DLQ, partition skew | Phát hiện freshness breach |
| Data mismatch | Reconciliation result, invariant violation, duplicate/missing | Alert theo data class và scope |
| Certificate sắp hết hạn | Expiry timestamp, renewal state, handshake errors | Alert theo lead time và owner |
| Regional outage | Synthetic journey, regional SLI, dependency health | So sánh region/cohort |
| Deployment regression | SLI theo revision/canary cohort, change events | Auto-stop/rollback guardrail |
| Telemetry pipeline outage | Last sample, ingestion lag, dropped spans/logs | Phát hiện blind spot |
| Unauthorized mutation | Audit events, actor/object/permission anomaly | Security escalation theo policy |

### 5.1. Đo tại đúng lớp

Kết hợp:

- **Client/business layer:** người dùng hoàn thành được journey không?
- **Service layer:** endpoint/worker xử lý ra sao?
- **Dependency layer:** database, broker, identity hoặc provider hoạt động thế nào?
- **Platform layer:** node, network, storage, control plane có vấn đề không?
- **Data layer:** state, reconciliation, freshness và invariant có đạt không?

Nếu chỉ đo một lớp, incident có thể xảy ra giữa hai lớp mà không tạo tín hiệu rõ ràng.

### 5.2. Đo cả request path và data path

Một API có thể trả 202 nhưng event chưa được xử lý. Một payment request có thể timeout sau khi provider capture. Telemetry phải nối correlation ID/logical operation ID qua các bước, với dữ liệu nhạy cảm được xử lý theo policy.

## 6. Thiết kế metrics có ngữ nghĩa rõ

Metric cần có tên, đơn vị, loại, labels và semantics nhất quán.

### 6.1. Chọn metric type phù hợp

- **Counter:** tổng số event tích lũy, ví dụ request total, retries total.
- **Gauge:** giá trị tại một thời điểm, ví dụ queue depth, active connections.
- **Histogram:** phân phối giá trị, ví dụ request duration, queue wait.
- **Summary:** thống kê quantile do client tính, tùy hệ thống và khả năng tổng hợp.

Không dùng gauge để biểu diễn tổng event tích lũy hoặc counter để biểu diễn trạng thái tức thời.

### 6.2. Tên và đơn vị

Tên metric nên thể hiện điều đo và đơn vị:

- http_server_request_duration_seconds
- dependency_connection_wait_seconds
- queue_oldest_message_age_seconds
- payment_operations_total
- integrity_violations_total

Tránh tên mơ hồ như latency, errors, status_value nếu không có namespace và semantics rõ.

### 6.3. Labels hữu ích nhưng có giới hạn

Labels thường hữu ích:

- service, environment, region.
- operation hoặc route template.
- dependency logical name.
- outcome class.
- revision/canary cohort.

Không đưa giá trị có cardinality rất cao vào metric labels như:

- user ID, email, order ID.
- raw URL/query string.
- request ID, trace ID.
- exception message tự do.
- token hoặc PII.

Giữ các ID này trong logs/traces có kiểm soát truy cập. High cardinality làm tăng bộ nhớ, chi phí và độ khó truy vấn.

### 6.4. Tránh metric label tạo cardinality tăng không giới hạn

Ví dụ, label customer_id có hàng triệu giá trị có thể tạo hàng triệu time series. Nếu cần phân tích theo tenant, cân nhắc:

- Top-N hoặc cohort aggregate.
- Tenant tier/region thay vì ID cụ thể.
- Query trong data warehouse/log system có access control.
- Sampling hoặc on-demand diagnostics.

## 7. Structured logs và trace context

Metrics cho biết xu hướng; logs/traces giúp giải thích từng trường hợp.

### 7.1. Structured logging

Log nên có field ổn định:

- Timestamp UTC.
- Service, environment, region, revision.
- Event name và severity.
- Operation type và outcome.
- Correlation/trace ID.
- Dependency name hoặc error class.
- Duration và retry attempt nếu phù hợp.

Không log password, token, secret, raw card data hoặc PII không cần thiết. Redact hoặc tokenize theo policy.

### 7.2. Distributed tracing

Trace giúp tìm:

- Span nào chiếm latency?
- Request có fan-out tới dependency nào?
- Timeout xảy ra ở caller hay server?
- Retry tạo thêm bao nhiêu attempt?
- Có span bị mất do instrumentation/sampling?

### 7.3. Sampling và incident evidence

Head-based sampling có thể bỏ lỡ trace lỗi hiếm. Tail-based sampling có thể giữ trace chậm/lỗi nhưng tăng chi phí. Chọn chiến lược theo volume, privacy, retention và nhu cầu điều tra.

Không suy ra “không có lỗi” từ việc không thấy trace nếu sampling không đảm bảo giữ lỗi.

### 7.4. Correlation cho asynchronous flows

Giữ logical operation/event ID xuyên qua producer, broker và consumer. Trace context nên được propagate theo chuẩn và có giới hạn. Nếu không thể nối một trace duy nhất qua toàn bộ async lifecycle, cần event correlation và business operation reference.

## 8. Đo freshness và sức khỏe của telemetry pipeline

Một dashboard có thể xanh vì không có lỗi, hoặc vì dữ liệu đã ngừng đến. Cần giám sát chính hệ thống telemetry.

Các tín hiệu nên cân nhắc:

- Last sample timestamp.
- Ingestion delay.
- Dropped metric/log/span count.
- Collector/exporter health.
- Queue backlog của telemetry pipeline.
- Scrape failures và target availability.
- Schema/parse errors.
- Sampling rate và data retention.

### 8.1. Missing data không đồng nghĩa zero

Nếu metric không có sample:

- Có thể service không phát request.
- Có thể exporter chết.
- Có thể scrape fail.
- Có thể label/query thay đổi.
- Có thể telemetry pipeline bị nghẽn.

Dashboard và alert cần phân biệt zero với no data.

### 8.2. Dead-man/heartbeat signal

Với job hoặc pipeline quan trọng, có thể phát heartbeat/success event theo lịch. Nếu heartbeat không đến trong thời hạn, cảnh báo missing execution hoặc missing telemetry.

Phải phân biệt:

- Job không chạy.
- Job chạy nhưng không phát heartbeat.
- Heartbeat bị mất ở pipeline.
- Job hoàn tất nhưng output không hợp lệ.

Một heartbeat đơn lẻ không chứng minh business output đúng.

## 9. Thiết kế alert có thể hành động

Alert cần kích hoạt khi người nhận có một hành động cụ thể để giảm impact hoặc xác minh rủi ro.

### 9.1. Page, ticket và informational alert

| Loại | Khi dùng | Kỳ vọng |
|---|---|---|
| Page | Impact nghiêm trọng hoặc sắp vượt ngưỡng cần phản ứng ngay | On-call acknowledge và hành động |
| Ticket/task | Có việc cần xử lý nhưng không cần đánh thức ngay | Owner xử lý theo priority/SLA |
| Informational | Thông tin thay đổi hoặc xu hướng để tham khảo | Không tạo escalation tự động |
| Dashboard-only | Dữ liệu phục vụ điều tra/quan sát | Người dùng chủ động tra cứu |

Không biến mọi threshold crossing thành page. Alert quá nhiều làm giảm khả năng nhận ra tín hiệu nghiêm trọng.

### 9.2. Alert phải có action

Mỗi page nên trả lời:

- Điều gì đã vượt ngưỡng?
- Service/region/operation nào?
- Tác động hoặc rủi ro có thể là gì?
- Từ khi nào và trong bao lâu?
- Dashboard/query nào mở ra context?
- Runbook nào hướng dẫn bước đầu?
- Owner/on-call nào chịu trách nhiệm?

Nếu không có hành động cụ thể, cân nhắc dashboard hoặc ticket thay vì page.

### 9.3. Symptom-based và cause-based alert

- **Symptom-based:** phát hiện user journey/SLI đang suy giảm.
- **Cause-based:** phát hiện resource/dependency bất thường có thể gây impact.

Ưu tiên symptom alert để nhận biết user impact. Cause alert bổ sung chẩn đoán và cảnh báo sớm nếu có cơ sở. Một CPU alert không nên thay thế checkout failure alert.

### 9.4. Alert không phải RCA

Alert nói điều kiện đã xảy ra, không tự kết luận nguyên nhân. Ví dụ DB connection wait tăng không đồng nghĩa database là root cause; caller có thể giữ connection do downstream chậm hoặc pool config sai.

## 10. Chọn ngưỡng và cửa sổ cảnh báo

Ngưỡng cần dựa trên SLO, baseline, traffic volume, business risk và thời gian cần để hành động. Không sao chép một con số cố định giữa các service.

### 10.1. Static threshold

Phù hợp với điều kiện có ngưỡng rõ:

- Certificate còn ít ngày trước expiry.
- Queue age vượt freshness deadline.
- Disk free dưới mức an toàn đã được capacity owner xác nhận.
- Số invariant violation lớn hơn zero đối với invariant bắt buộc.

Static threshold cần giải thích:

- Vì sao chọn ngưỡng?
- Window/for duration là bao lâu?
- Có hysteresis/recovery threshold không?
- Có phân đoạn theo region/tenant/workload không?

### 10.2. Dynamic/baseline threshold

Phù hợp với metric có chu kỳ và biến động bình thường:

- Traffic theo giờ/ngày.
- Queue depth theo lịch batch.
- Latency theo workload.

Dynamic threshold cần kiểm soát seasonality, deployment, holidays và traffic mix. Không để model học “bình thường mới” khi hệ thống đang degraded kéo dài.

### 10.3. Rate và ratio

Tỷ lệ error có thể tăng rất cao khi chỉ có vài request. Kết hợp:

- Error ratio.
- Absolute error count.
- Request volume.
- Minimum sample/traffic floor.
- Business impact.

Với low-volume critical operations, một lỗi duy nhất có thể đáng page dù tỷ lệ không ổn định. Policy phải phản ánh criticality.

### 10.4. Hysteresis và recovery threshold

Nếu alert firing ở 5% error và resolve ở 4,9%, trạng thái có thể chập chờn. Dùng cửa sổ, hysteresis hoặc recovery threshold phù hợp để giảm flapping. Không giữ alert firing quá lâu sau khi impact đã hết nếu điều đó làm người trực mất niềm tin.

## 11. SLO burn-rate alerting

Burn rate cho biết error budget đang bị tiêu thụ nhanh hơn tốc độ cho phép bao nhiêu lần. Nó hữu ích để phát hiện một sự suy giảm có thể làm SLO thất bại trước khi hết cửa sổ đánh giá.

### 11.1. Công thức khái niệm

\[
\text{Burn rate} =
\frac{\text{Observed error ratio}}
{\text{Allowed error ratio}}
\]

Nếu SLO success target là 99,9%, allowed error ratio là 0,1%. Error ratio quan sát 1% tương ứng burn rate 10 lần. Đây chỉ là ví dụ số học; chọn window và page threshold theo SLO policy của service.

### 11.2. Multi-window alert

Một mô hình phổ biến kết hợp:

- Cửa sổ ngắn để phát hiện burn nhanh.
- Cửa sổ dài hơn để tránh page vì spike rất ngắn.
- Điều kiện cả hai cửa sổ cùng vượt threshold.

Điều này giúp cân bằng tốc độ phát hiện và false positives. Các tổ chức có thể dùng các mức burn khác nhau cho page và ticket; cần chuẩn hóa theo error budget và response model.

### 11.3. Ví dụ PromQL minh họa

```promql
# Ví dụ: error ratio cho một user journey.
sum(rate(journey_operations_total{
  environment="production",
  journey="checkout",
  outcome="error"
}[5m]))
/
sum(rate(journey_operations_total{
  environment="production",
  journey="checkout"
}[5m]))
```

```promql
# Ví dụ: burn rate với error budget 0.1% (SLO 99.9%).
# Thay metric labels và threshold theo SLI/SLO thực tế.
(
  sum(rate(journey_operations_total{
    journey="checkout", outcome="error"
  }[5m]))
  /
  sum(rate(journey_operations_total{
    journey="checkout"
  }[5m]))
) / 0.001
```

Các biểu thức chỉ minh họa cách tính. Cần xử lý no-data, low traffic, counter resets, label scope, recording rules và multi-window policy trước khi dùng production.

## 12. Alert cho queue, asynchronous work và freshness

Đo queue depth một mình có thể bỏ sót message bị kẹt hoặc consumer không tiến triển.

Nên xem xét:

- Oldest message age.
- Consumer lag theo group/partition.
- Enqueue rate so với processing rate.
- Time-to-drain estimate.
- DLQ count/rate.
- Retry/redelivery rate.
- Event processing success trong deadline.
- Missing heartbeat hoặc scheduled run.

### 12.1. Phân biệt backlog tăng và consumer ngừng tiến triển

Backlog tăng có thể do traffic tăng nhưng consumer vẫn xử lý đều. Consumer lag tăng và oldest age không giảm có thể cho thấy stuck partition hoặc throughput không đủ.

Một alert có thể kết hợp:

- Oldest age vượt freshness objective.
- Consumer progress/offset không thay đổi trong một khoảng.
- DLQ hoặc retry vượt mức cho phép.

### 12.2. Tránh alert chỉ dựa trên queue depth tuyệt đối

Queue depth 10.000 có thể bình thường với một pipeline nhưng nguy hiểm với pipeline khác. Dùng age/deadline, throughput, partition distribution và business freshness contract.

## 13. Alert cho data integrity

Data integrity cần tín hiệu khác với availability.

Ví dụ:

- Duplicate logical operation đã xác nhận.
- Ledger/provider reconciliation mismatch vượt phạm vi chấp nhận.
- Invariant bắt buộc bị vi phạm.
- Export checksum/record count không khớp.
- Projection freshness vượt deadline.
- Unauthorized mutation hoặc access anomaly.

### 13.1. Phân loại mức phản ứng

- **Page ngay:** invariant critical bị vi phạm, unauthorized mutation, financial side effect có thể nhân bản hoặc đang lan rộng theo policy.
- **Page/ticket theo policy:** reconciliation mismatch cần người kiểm tra trước deadline.
- **Dashboard/trend:** drift nhỏ trong ngưỡng đã chấp nhận và có owner xử lý định kỳ.

Không tự đặt ngưỡng chấp nhận cho financial/security data. Data Owner, Security, Payment hoặc Compliance owner phải xác định.

### 13.2. Không alert trên dữ liệu chưa đủ semantics

Nếu event được giao at-least-once, count message delivery không phải duplicate business operation. Nếu projection có eventual consistency, mismatch trong vài giây có thể bình thường. Cần định nghĩa logical key, grace period và authoritative source.

## 14. Alert cho deployment và change

Nhiều incident liên quan rollout, config, schema migration hoặc feature flag. Kết hợp change events với SLI theo cohort:

- Serving revision/traffic share.
- Canary vs control cohort.
- Business completion và latency.
- Dependency saturation.
- Error signatures theo version.
- Rollout state và controller action.

### 14.1. Guardrail cho canary

Guardrail có thể:

- Dừng rollout tự động.
- Giảm traffic về cohort an toàn.
- Yêu cầu approval trước bước mở rộng.
- Page Release On-call nếu impact vượt ngưỡng.

Guardrail cần có:

- Metric có semantics đúng.
- Baseline/control cohort phù hợp.
- Minimum traffic và evaluation window.
- Stop/rollback action đã được thử.
- Cơ chế xác nhận action effective.
- Cách tránh false positive do traffic mix hoặc telemetry delay.

### 14.2. Không để auto-rollback tạo rủi ro mới

Rollback có thể không an toàn với schema migration, stateful change hoặc side effect đã commit. Phải có compatibility policy, staged migration và owner approval cho các trường hợp cần thiết. Guardrail tự động chỉ được thực hiện trong phạm vi action đã được thiết kế, thử nghiệm và ủy quyền.

## 15. Routing, ownership và acknowledgement

Một alert không có owner chỉ là một thông báo bị bỏ ngỏ.

### 15.1. Metadata cần có

- Service/component và environment.
- Alert owner/team.
- On-call schedule hoặc escalation target.
- Severity/urgency theo policy.
- Runbook link.
- Dashboard/query link.
- Alert description và expected action.
- Related SLO/incident/change nếu có.

### 15.2. End-to-end routing

1. Rule đánh giá điều kiện.
2. Alert manager/grouping phân loại và deduplicate.
3. Routing chọn team/on-call theo ownership.
4. Notification tới đúng kênh/person.
5. On-call acknowledge.
6. Nếu không acknowledge trong thời hạn policy, escalation tới fallback.
7. Người nhận mở runbook, kiểm tra impact và cập nhật incident record.

### 15.3. Kiểm tra ownership định kỳ

Kiểm tra:

- Team/rotation còn tồn tại?
- Schedule có primary và backup?
- Timezone và holiday coverage đúng?
- Escalation target có quyền truy cập?
- Runbook/dashboard link còn hoạt động?
- Alert owner có nhận review khi service ownership đổi?

Không dựa vào tên team tĩnh nếu ownership và lịch trực thường xuyên thay đổi.

## 16. Runbook và alert context

Alert nên dẫn tới hành động ban đầu an toàn và rõ.

Runbook cần có:

- Ý nghĩa alert và failure mode thường gặp.
- Cách xác nhận user/business impact.
- Dashboard/query cần mở.
- Scope và dependency cần kiểm tra.
- Hành động read-only đầu tiên.
- Điều kiện escalate IC/domain owner.
- Mitigation được phép và authority cần thiết.
- Stop condition/side effect.
- Recovery verification.
- Kênh và owner cập nhật.

### 16.1. Tránh runbook chỉ liệt kê lệnh

Một runbook tốt giải thích khi nào dùng lệnh, điều kiện tiên quyết, expected output, rủi ro và cách xác minh. Không đưa destructive command vào alert body hoặc hướng dẫn chạy mà không có guardrail.

### 16.2. Link và phiên bản

Alert nên trỏ tới canonical runbook version. Kiểm tra link access từ account on-call, không chỉ từ người viết. Nếu runbook thay đổi, alert metadata phải được cập nhật và test lại.

## 17. Giảm alert fatigue

Alert fatigue xảy ra khi số lượng, độ nhiễu hoặc cách trình bày cảnh báo khiến người trực khó nhận ra tín hiệu quan trọng.

### 17.1. Nguồn gây fatigue

- Threshold quá nhạy hoặc không theo baseline.
- Nhiều rule phát cảnh báo cho cùng một failure.
- Page cho lỗi tự phục hồi, không cần hành động.
- Alert flapping.
- Không có dedup/grouping.
- Thiếu owner hoặc runbook.
- Alert không được retire sau khi service thay đổi.
- Dashboard không phân biệt no-data với zero.

### 17.2. Các biện pháp

- Gộp alert cùng incident/failure domain khi phù hợp.
- Page theo user impact/SLO burn, dùng cause alerts để bổ sung context.
- Đặt for-duration, hysteresis và recovery threshold.
- Dùng ticket cho công việc không khẩn cấp.
- Tạo silence/maintenance window có thời hạn và owner.
- Review alert không có action hoặc không có acknowledgement.
- Retire rule trùng/lỗi thời.

Không silence một alert quan trọng vô thời hạn chỉ vì nó noisy. Sửa nguyên nhân gây noise và giữ một cách phát hiện thay thế.

### 17.3. Đo chất lượng alert

Theo dõi:

- Actionable page rate.
- False positive và false negative được xác nhận.
- Duplicate pages trên mỗi incident.
- Page không có acknowledgement.
- Alert-to-incident conversion.
- Số page ngoài giờ và phân bố theo service.
- Thời gian từ condition onset tới alert và acknowledgement.
- Số alert không có owner/runbook.

Không tối ưu chỉ số bằng cách tăng threshold tới mức bỏ lỡ incident.

## 18. Thiết kế dashboard phục vụ triage

Dashboard nên giúp responder chuyển từ symptom tới scope và dependency nhanh chóng.

Một dashboard incident có thể có:

1. Business SLI/SLO theo journey.
2. Error/latency/throughput theo service và revision.
3. Dependency latency, errors, saturation và wait time.
4. Queue age/lag/DLQ/processing rate.
5. Deployment/config/feature flag events.
6. Region/tenant/cohort comparison ở mức phù hợp quyền.
7. Telemetry pipeline freshness và health.
8. Current alerts, owner và incident links.

### 18.1. Bố cục dashboard

- Dòng đầu: user impact và SLO.
- Tiếp theo: service health và change markers.
- Tiếp theo: dependencies và capacity.
- Cuối: logs/traces/drill-down links và telemetry health.

Không nhồi tất cả metric vào một trang. Dùng dashboard tổng quan và dashboard chuyên sâu theo service/dependency.

### 18.2. Annotation

Đánh dấu deploy, config change, failover, feature flag và mitigation trên timeline. Annotation phải lấy từ change/audit source đáng tin, không chỉ nhập thủ công sau khi đã biết sự cố.

## 19. Kiểm thử telemetry và alert end-to-end

Một rule trong repository không chứng minh alert sẽ đến đúng người. Cần kiểm tra toàn bộ đường đi.

### 19.1. Các lớp kiểm thử

1. **Instrumentation test:** service phát metric/log/trace đúng semantics.
2. **Pipeline test:** collector nhận, transform và lưu tín hiệu.
3. **Query test:** dashboard/query trả kết quả đúng trong known test data.
4. **Rule test:** điều kiện firing/recovery hoạt động.
5. **Routing test:** alert đến đúng team/on-call.
6. **Acknowledgement test:** người trực nhận và xác nhận.
7. **Runbook test:** link, quyền và bước đầu khả thi.
8. **Response exercise:** responder biết hành động và escalation.
9. **Recovery test:** alert resolve khi condition thực sự hết, không chỉ khi dữ liệu biến mất.

### 19.2. Test positive và negative

- Positive: tạo điều kiện test đã kiểm soát để alert phải firing.
- Negative: trạng thái bình thường hoặc low-volume không nên tạo page sai.
- Missing-data: exporter/pipeline ngừng gửi sample phải được nhận biết.
- Recovery: điều kiện trở lại bình thường thì alert resolve theo policy.
- Routing: primary không ack thì fallback hoạt động.

Không tạo lỗi trên production nếu chưa có phê duyệt, giới hạn blast radius và kế hoạch rollback. Ưu tiên staging, synthetic test endpoint hoặc controlled game day.

### 19.3. Test theo failure mode trong postmortem

Mỗi control gap nên có test chứng minh:

- Gap: canary bỏ sót business regression.
- Test: inject một lỗi có kiểm soát trong canary cohort.
- Expected: SLI giảm, guardrail firing và rollout dừng.
- Verify: serving share không mở rộng, on-call nhận alert, runbook link mở được.

Test không đạt phải tạo action mới hoặc giữ gap ở trạng thái chưa đóng.

## 20. Mẫu quy trình cải thiện từ postmortem

```mermaid
flowchart TD
    A["Postmortem xác định control gap"] --> B["Viết failure mode và detection objective"]
    B --> C["Chọn business/service signals"]
    C --> D["Instrument metrics, logs, traces hoặc events"]
    D --> E["Thiết kế SLI, threshold và alert policy"]
    E --> F["Gắn owner, routing, runbook và escalation"]
    F --> G["Test signal, rule, notification và response"]
    G --> H{"Test đạt và có thể hành động?"}
    H -->|Không| I["Sửa instrumentation, threshold hoặc routing"]
    I --> G
    H -->|Có| J["Rollout có kiểm soát"]
    J --> K["Theo dõi quality, fatigue và detection lead time"]
    K --> L["Review hiệu quả và cập nhật control record"]
```

## 21. Ví dụ cấu hình alert rule

Đoạn YAML sau minh họa cấu trúc rule cho queue age. Tên metric, labels, threshold và routing chỉ là ví dụ; thay theo SLO, policy, Prometheus version và alert manager của tổ chức.

```yaml
groups:
  - name: checkout-async-alerts
    rules:
      - alert: CheckoutQueueOldestMessageTooOld
        expr: |
          max by (region, consumer_group) (
            queue_oldest_message_age_seconds{
              environment="production",
              service="checkout"
            }
          ) > 300
        for: 5m
        labels:
          severity: page
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Checkout queue age exceeds the approved freshness threshold"
          description: >
            Oldest message age is above the configured limit for at least
            five minutes. Check consumer progress, partition skew and
            downstream dependency health.
          runbook_url: "https://runbooks.example.invalid/checkout/queue-age"
          dashboard_url: "https://monitoring.example.invalid/d/checkout-async"
```

Các điểm phải xác minh trước production:

- Metric thực sự đo oldest unprocessed message age.
- Threshold 300 giây có căn cứ từ freshness objective.
- Label consumer_group không tạo cardinality ngoài kiểm soát.
- Alert grouping không tạo page riêng cho từng partition không cần thiết.
- for duration phù hợp với deadline nghiệp vụ.
- Routing team/schedule tồn tại và có fallback.
- Runbook link truy cập được từ on-call account.
- Alert có test firing, recovery và missing-data.

## 22. Ví dụ PromQL cho các khoảng trống thường gặp

Các truy vấn dưới đây là ví dụ minh họa. Cần thay metric/label theo instrumentation thực tế và kiểm tra semantics trước khi dùng.

### 22.1. Retry amplification

```promql
# Logical ratio: số attempts trên mỗi logical operation.
sum by (service, dependency) (
  rate(dependency_attempts_total{
    environment="production"
  }[5m])
)
/
sum by (service, dependency) (
  rate(logical_operations_total{
    environment="production"
  }[5m])
)
```

Ratio tăng có thể do retry, fan-out hoặc instrumentation mismatch. Đối chiếu attempt reason, operation semantics và volume trước khi kết luận.

### 22.2. Business completion

```promql
# Tỷ lệ logical checkout operation hoàn tất đúng.
sum(rate(journey_operations_total{
  journey="checkout",
  outcome="success"
}[5m]))
/
sum(rate(journey_operations_total{
  journey="checkout"
}[5m]))
```

Định nghĩa outcome success phải phản ánh kết quả nghiệp vụ cuối cùng, không chỉ HTTP status. Với async flow, cần window đủ dài và cơ chế liên kết logical operation.

### 22.3. Telemetry freshness

```promql
# Ví dụ: thời gian từ lần sample cuối tới hiện tại.
time() - timestamp(up{job="checkout-telemetry"})
```

Truy vấn này chỉ kiểm tra freshness của series up được scrape; nó không chứng minh mọi business metric hoặc trace đều đang đến. Cần thêm telemetry pipeline health và last-event timestamp cho các nguồn quan trọng.

## 23. Mẫu telemetry/alert coverage matrix

Dùng bảng này để nối postmortem với kiểm soát mới:

| Failure mode/control gap | Signal | Alert objective | Owner | Verification |
|---|---|---|---|---|
| Business regression không được phát hiện | Journey completion SLI | Page khi burn vượt policy | Service on-call | Canary failure exercise |
| Queue stale | Oldest message age + progress | Page trước freshness deadline | Consumer owner | Pause consumer trong staging |
| Retry amplification | Attempts/logical operation | Cảnh báo khi ratio vượt baseline/policy | Client/service owner | Inject retryable dependency failure |
| Data mismatch | Reconciliation/invariant result | Escalate theo data policy | Data/Payment owner | Seed mismatch trong test dataset |
| Certificate expiry | Expiry horizon + renewal state | Ticket/page theo lead time | Platform/security owner | Test certificate rotation |
| Alert route lỗi | Delivery/ack telemetry | Escalate nếu không ack | On-call operations | Routing game day |
| Telemetry pipeline đứng | Last sample/ingestion lag | Page owner telemetry | Observability owner | Stop exporter trong staging |

Matrix nên có thêm link rule, dashboard, runbook, review date và lifecycle status trong hệ thống quản lý thực tế.

## 24. Đo hiệu quả sau khi cải tiến

Không đánh giá thành công chỉ bằng số metric hoặc số alert mới.

### 24.1. Detection effectiveness

- Time from impact onset to first useful signal.
- Time from signal to alert firing.
- Time from alert firing to acknowledgement.
- Time from acknowledgement to first effective action.
- Tỷ lệ incident có business-impact signal.
- Tỷ lệ failure mode trong postmortem có detection test.

### 24.2. Alert quality

- Actionable page rate.
- False positive/false negative được xác nhận.
- Duplicate pages per incident.
- Alert flapping.
- Page không có owner hoặc runbook.
- Tỷ lệ alert được acknowledge trong mục tiêu.

### 24.3. Observability coverage

- Critical journey có SLI.
- Region/tenant/operation coverage.
- Dependency path có trace/context.
- Data pipeline có freshness/integrity signal.
- Telemetry source có owner và retention.
- Monitoring pipeline có self-health signals.

### 24.4. Không tối ưu MTTD bằng cách tăng noise

MTTD có thể giảm nếu alert firing quá nhạy, nhưng false positive và fatigue tăng. Đánh giá cùng:

- Precision/actionability.
- Coverage/recall của failure modes đã biết.
- False negatives trong game day.
- On-call load.
- Impact trước khi containment.

## 25. Quản lý chi phí, quyền riêng tư và retention

Telemetry có chi phí lưu trữ, xử lý và truy vấn. Thu thập mọi thứ với độ chi tiết cao có thể làm tăng chi phí và tạo rủi ro dữ liệu.

### 25.1. Nguyên tắc tối thiểu cần thiết

- Chỉ thu thập field phục vụ vận hành/điều tra đã xác định.
- Không ghi secret, credential hoặc dữ liệu thanh toán nhạy cảm.
- Mask/tokenize PII theo policy.
- Giới hạn quyền truy cập logs/traces và audit evidence.
- Đặt retention theo yêu cầu vận hành, bảo mật và pháp lý.
- Dùng sampling có chủ đích, giữ lỗi/slow traces khi phù hợp.
- Review high-cardinality labels và unused metrics.

### 25.2. Không hy sinh evidence quan trọng chỉ để giảm chi phí

Với audit, payment, security hoặc data integrity, retention có thể là yêu cầu kiểm soát. Phải phối hợp Data/Security/Compliance owner trước khi rút ngắn retention hoặc sampling các sự kiện cần truy vết.

### 25.3. Data lineage và schema

Khi đổi metric name, label hoặc log schema:

- Version hóa thay đổi.
- Kiểm tra dashboard/rule phụ thuộc.
- Duy trì compatibility trong giai đoạn chuyển tiếp.
- Cập nhật consumer và runbook.
- Xác minh không tạo khoảng trống telemetry khi rollout.

## 26. Vận hành vòng đời alert

Alert là một control cần owner duy trì.

### 26.1. Lifecycle

1. Đề xuất từ incident/postmortem hoặc SLO review.
2. Viết requirement và owner.
3. Instrument/query/rule implementation.
4. Peer review và test.
5. Rollout theo môi trường/phạm vi.
6. Theo dõi firing/actionability/fatigue.
7. Review định kỳ và sau incident.
8. Retire khi failure mode, service hoặc ownership không còn.

### 26.2. Metadata cần quản lý

- Alert name và unique ID.
- Service/owner/team.
- Failure mode hoặc control gap được xử lý.
- Severity và page/ticket policy.
- SLI/metric/query reference.
- Threshold/window và rationale.
- Runbook/dashboard links.
- Test evidence.
- Created/changed/reviewed date.
- Dependent services và deprecation plan.

### 26.3. Review sau mỗi incident

Hỏi:

- Alert có firing không?
- Có firing đủ sớm không?
- Có đúng scope và severity không?
- Có đến đúng owner không?
- Người nhận có hiểu và hành động được không?
- Có alert nào thiếu, thừa hoặc gây nhiễu?
- Dashboard/trace/log có đủ context?

Ghi phát hiện vào backlog cải tiến với owner và acceptance criteria.

## 27. Những lỗi thường gặp khi cải thiện telemetry

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Thêm alert mà không có control gap cụ thể | Alert noise tăng | Bắt đầu từ failure mode và detection objective |
| Chỉ đo CPU/memory | Bỏ sót user journey/business impact | Thêm business SLI và async outcome |
| Dùng HTTP 200 làm success | Che giấu side effect/data failure | Đo logical operation outcome |
| Dùng average latency | Che tail latency | Dùng distribution/threshold phù hợp |
| Chỉ xem queue depth | Bỏ sót message cũ bị kẹt | Đo oldest age và consumer progress |
| Không phân biệt zero với no-data | Dashboard xanh giả | Alert telemetry freshness/missing series |
| Threshold không có baseline | False positives/negatives | Dùng SLO, traffic và risk context |
| Page cho mọi metric | Alert fatigue | Page khi có hành động khẩn cấp |
| Không có owner/runbook | Alert không chuyển thành response | Gắn routing, ack và runbook |
| Test rule nhưng không test routing | Alert không tới người trực | End-to-end notification exercise |
| High-cardinality labels | Chi phí và query chậm | Aggregate/cohort và giữ IDs ở logs |
| Sampling làm mất trace lỗi | Điều tra không đủ evidence | Tail sampling hoặc error retention |
| Thêm alert nhưng không sửa kiến trúc | Failure path vẫn tồn tại | Sửa preventive/mitigating controls |
| Không giám sát telemetry pipeline | Blind spot không được nhận biết | Self-monitor collector/ingestion |
| Không retire alert cũ | Noise và ownership drift | Lifecycle review |
| Đóng action khi rule merge | Chưa chứng minh hiệu quả | Test failure, route, ack và recovery |

## 28. Bài tập tình huống

**Tình huống A — Business journey lỗi, infrastructure xanh.** CPU, memory và pod readiness bình thường nhưng checkout completion giảm.

*Yêu cầu:* Đề xuất SLI, metric definition, labels, alert condition và test canary.

**Tình huống B — Queue depth ổn định nhưng message rất cũ.**

*Yêu cầu:* Chọn oldest-age/progress signals và điều kiện page theo freshness objective.

**Tình huống C — Alert firing nhưng không có acknowledgement.**

*Yêu cầu:* Kiểm tra routing, on-call schedule, fallback, acknowledgement telemetry và game day.

**Tình huống D — Retry volume tăng nhưng request volume không tăng.**

*Yêu cầu:* Định nghĩa attempts/logical operation, kiểm tra instrumentation và thiết kế alert amplification.

**Tình huống E — Dashboard không có sample nhưng hiển thị zero.**

*Yêu cầu:* Thiết kế no-data detection, last sample timestamp và health monitoring cho collector.

**Tình huống F — Payment timeout có thể đã commit.**

*Yêu cầu:* Chọn telemetry cho pending/unknown, reconciliation, duplicate side effects và Security/Payment escalation.

**Tình huống G — Certificate hết hạn trước khi ticket được xử lý.**

*Yêu cầu:* Thiết kế expiry horizon, owner, lead time, escalation và synthetic rotation test.

**Tình huống H — Một alert tạo 200 page mỗi ngày.**

*Yêu cầu:* Phân tích grouping, deduplication, threshold, actionability và lựa chọn page/ticket.

**Tình huống I — Canary dừng vì CPU spike nhưng business outcome bình thường.**

*Yêu cầu:* Xác định false positive, baseline, minimum traffic và guardrail đa tín hiệu.

**Tình huống J — Canary không dừng dù business completion giảm.**

*Yêu cầu:* Kiểm tra metric coverage, query, evaluation window, rollout controller và routing.

**Tình huống K — Trace không có lỗi vì sampling.**

*Yêu cầu:* Thiết kế sampling giữ error/slow traces, privacy và cost guardrails.

**Tình huống L — Alert link runbook bị 403 với on-call.**

*Yêu cầu:* Xác định access test, ownership và cách kiểm thử từ account thực tế.

**Tình huống M — Region B không có alert và không có telemetry.**

*Yêu cầu:* Phân biệt unaffected với unobserved; tạo coverage/freshness signal.

**Tình huống N — Một data invariant violation xuất hiện một lần.**

*Yêu cầu:* Làm việc với Data Owner để xác định severity, alert route, evidence và false-positive policy.

**Tình huống O — Telemetry pipeline bị nghẽn cùng lúc service incident.**

*Yêu cầu:* Thiết kế self-monitoring độc lập và fallback signal.

**Tình huống P — Alert mới có test unit nhưng chưa có game day.**

*Yêu cầu:* Viết acceptance criteria cho firing, routing, acknowledgement, runbook và recovery.

## 29. Checklist cải thiện telemetry và cảnh báo

**Liên kết với postmortem**

- [ ] Có control gap/failure mode cụ thể được trích từ evidence.
- [ ] Detection objective nêu impact cần phát hiện và thời gian mong muốn.
- [ ] Phân biệt việc cần instrumentation, signal, threshold, routing, action hoặc kiến trúc.
- [ ] Có owner và acceptance criteria.

**Telemetry**

- [ ] Critical journey có SLI phản ánh business outcome.
- [ ] Metrics có semantics, unit, labels và cardinality hợp lý.
- [ ] Logs/traces/events có correlation và context phù hợp.
- [ ] Async flow có oldest age, progress, DLQ và integrity signals khi cần.
- [ ] No-data, ingestion lag và collector health được quan sát.
- [ ] Privacy, access, sampling, retention và cost được review.

**Alert**

- [ ] Page/ticket/informational được phân biệt theo urgency/action.
- [ ] Threshold/window có căn cứ từ SLO, baseline và risk.
- [ ] Có low-traffic/no-data/hysteresis handling.
- [ ] Alert có owner, routing, acknowledgement và escalation.
- [ ] Alert có dashboard/runbook link hoạt động.
- [ ] Alert body có symptom, scope, time và action rõ.
- [ ] Dedup/grouping và fatigue được đánh giá.

**Verification**

- [ ] Instrumentation và query được test.
- [ ] Positive, negative, missing-data và recovery cases được test.
- [ ] Notification tới đúng on-call và fallback.
- [ ] Runbook được thử bằng quyền của responder.
- [ ] Game day/failure injection chứng minh control gap đã được xử lý.
- [ ] Hiệu quả và noise được theo dõi sau rollout.
- [ ] Alert cũ được review/retire khi không còn phù hợp.

## Ghi nhớ

**Cải thiện telemetry và alerting phải bắt đầu từ khoảng trống đã được chứng minh, rồi nối failure mode với tín hiệu, ngưỡng, owner, hành động và bài kiểm tra.** Ưu tiên user journey và business outcome; kết hợp metrics, logs, traces, events, synthetic và integrity checks; đo cả sức khỏe của telemetry pipeline; phân biệt page với ticket; và bảo đảm alert đến đúng người cùng runbook có thể thực hiện.

Một rule chỉ được coi là cải tiến hoàn tất khi nó phát hiện đúng điều kiện trong phạm vi cần bảo vệ, không tạo nhiễu quá mức, được route và acknowledge đúng, hỗ trợ hành động an toàn và vượt qua kiểm thử end-to-end. Sau rollout, tiếp tục đo detection lead time, actionability, false positives, missed signals và on-call load để kiểm soát hiệu quả lâu dài.
