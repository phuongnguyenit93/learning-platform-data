# Xác định câu hỏi vận hành cần trả lời bằng dữ liệu quan sát

Một hệ thống có thể xuất ra hàng nghìn metric, log và trace nhưng người trực vẫn không biết vì sao người dùng không hoàn tất được giao dịch. Dashboard có thể đầy màu sắc mà không trả lời được request nào đang lỗi, lỗi bắt đầu từ phiên bản nào, dependency nào gây chậm hoặc có nên tiếp tục rollout hay không. Vấn đề thường bắt đầu từ việc thu thập dữ liệu trước khi xác định câu hỏi vận hành cần trả lời.

Quan sát hệ thống (observability) là khả năng suy luận trạng thái bên trong của hệ thống từ những tín hiệu mà nó phát ra. Trong vận hành, giá trị của observability nằm ở việc giúp nhóm trả lời những câu hỏi cụ thể: dịch vụ có đang đáp ứng nhu cầu người dùng không, điều gì thay đổi, thành phần nào đang gây ảnh hưởng, phạm vi tác động là bao nhiêu, cần hành động gì và bằng chứng nào xác nhận đã phục hồi.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, xác định câu hỏi vận hành cần trả lời bằng dữ liệu quan sát là nền tảng để chuẩn bị dashboard, alert, runbook và bàn giao on-call trước production. Module tập trung vào quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo và ứng phó sự cố; do đó mỗi tín hiệu cần gắn với một quyết định hoặc hành động vận hành. Operational Readiness Review (ORR) cần xác nhận nhóm có thể quan sát hành vi quan trọng, phát hiện suy giảm đủ sớm, điều tra theo phạm vi và chứng minh trạng thái phục hồi.

## 1. Bắt đầu từ câu hỏi, không bắt đầu từ dashboard

Trước khi chọn công cụ hoặc tạo metric, hãy mô tả quyết định mà người vận hành cần đưa ra. Một câu hỏi tốt có đối tượng, phạm vi, thời gian và kết quả cần biết.

Ví dụ:

- Dịch vụ có đang hoàn tất yêu cầu của người dùng trong SLO không?
- Lỗi tăng ở toàn bộ dịch vụ hay chỉ một endpoint, region hoặc nhóm tenant?
- Phiên bản mới có làm p99 latency hoặc tỷ lệ giao dịch thất bại tăng không?
- Request chậm đang chờ database, HTTP provider, queue hay lock nội bộ?
- Consumer có xử lý message nhanh hơn tốc độ message đến không?
- Database còn đủ connection, CPU, I/O và dung lượng để chịu peak traffic không?
- Certificate, token hoặc secret nào sắp hết hạn và workload nào phụ thuộc vào nó?
- Sau khi khôi phục dependency, backlog và dữ liệu nghiệp vụ đã trở về trạng thái đúng chưa?
- Người trực có thể xác định owner và runbook cho tín hiệu này không?

Một câu hỏi chung chung như “hệ thống có khỏe không?” thường không đủ để định nghĩa telemetry. Hãy phân rã thành câu hỏi có thể kiểm chứng, ví dụ “API tạo đơn có hoàn tất ít nhất tỷ lệ yêu cầu hợp lệ đã cam kết, với p99 latency dưới ngưỡng trong 5 phút gần nhất không?”.

### 1.1. Mẫu mô tả một câu hỏi vận hành

Với mỗi câu hỏi, ghi các thành phần sau:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Decision/question | Người vận hành cần biết hoặc quyết định điều gì? |
| Subject | Service, operation, dependency, job, queue hay tài nguyên nào? |
| Scope | Environment, region, zone, tenant, version hoặc cohort nào? |
| Time | Cần dữ liệu tức thời, theo cửa sổ, theo lịch hay theo vòng đời giao dịch? |
| Signal | Metric, log, trace, event, profile hoặc dữ liệu trạng thái nào trả lời được? |
| Definition | Công thức, đơn vị, điều kiện lọc và semantics của tín hiệu là gì? |
| Threshold/context | Khi nào giá trị đáng quan tâm và so sánh với baseline/SLO nào? |
| Action | Nếu câu trả lời là xấu, người trực cần làm gì? |
| Owner | Ai chịu trách nhiệm và ai được escalation? |
| Evidence | Dashboard, query, trace hoặc test nào chứng minh kết luận? |

Nếu không xác định được hành động hoặc người chịu trách nhiệm, tín hiệu có thể chỉ là dữ liệu tham khảo chứ chưa phải một cảnh báo vận hành hữu ích.

### 1.2. Phân biệt câu hỏi phát hiện, chẩn đoán và xác minh

- **Phát hiện (detect):** Có vấn đề không? Người dùng có bị ảnh hưởng không?
- **Khoanh vùng (scope):** Vấn đề ảnh hưởng dịch vụ, operation, region hoặc cohort nào?
- **Chẩn đoán (diagnose):** Thành phần hoặc thay đổi nào có khả năng gây ra vấn đề?
- **Quyết định (decide):** Có cần pause rollout, giảm tải, failover hay escalation không?
- **Xác minh (verify):** Sau hành động, SLI, dữ liệu và backlog đã phục hồi chưa?

Một metric tổng hợp có thể phát hiện lỗi nhưng không đủ để chẩn đoán. Một trace có thể giúp chẩn đoán một request nhưng không tự chứng minh toàn bộ dịch vụ đã đạt SLO. Cần phối hợp tín hiệu theo mục đích.

## 2. Xây dựng danh mục câu hỏi theo vòng đời dịch vụ

Các câu hỏi observability thay đổi theo giai đoạn phát triển và vận hành. Nên lập danh mục theo vòng đời thay vì chỉ tạo một dashboard chung.

### 2.1. Trước khi phát hành

- Service và dependency nào đã được instrument?
- SLI/SLO nào sẽ được dùng để đánh giá readiness?
- Baseline throughput, latency, error rate và saturation là bao nhiêu?
- Có thể phân biệt traffic canary với stable cohort không?
- Migration, rollout và rollback có phát ra event hoặc version marker để truy vết không?
- Alert và dashboard có hoạt động trong môi trường production-like không?
- Telemetry pipeline có đủ capacity, retention và quyền truy cập không?

### 2.2. Trong vận hành bình thường

- Người dùng có nhận được kết quả đúng và đúng hạn không?
- SLO và error budget đang ở trạng thái nào?
- Traffic, workload mix và dữ liệu có thay đổi so với baseline không?
- Tài nguyên còn headroom cho peak và autoscaling không?
- Queue, replication và các tác vụ nền có theo kịp không?
- Có dependency hoặc certificate sắp trở thành rủi ro không?

### 2.3. Khi có sự cố

- Sự cố bắt đầu khi nào và tín hiệu đầu tiên là gì?
- Request hoặc workflow nào bị ảnh hưởng?
- Phạm vi theo region, tenant, version và dependency ra sao?
- Lỗi xảy ra ở lớp network, TLS, authentication, application hay data?
- Thay đổi nào diễn ra ngay trước khi tín hiệu xấu đi?
- Có workaround hoặc mitigation nào đang hoạt động?
- Hành động vừa thực hiện có làm SLI tốt lên không?

### 2.4. Sau sự cố và trong quá trình cải tiến

- Bao lâu nhóm phát hiện và xác nhận sự cố?
- Mất bao lâu để khoanh vùng và phục hồi?
- Tín hiệu nào đến chậm, thiếu hoặc gây nhiễu?
- Có phần tác động nào không được telemetry ghi nhận?
- Alert nào không dẫn đến hành động hoặc không có owner?
- Runbook có đủ bằng chứng để người trực khác lặp lại điều tra không?
- Cần thêm instrumentation, thay SLI hay điều chỉnh retention nào?

## 3. Ưu tiên câu hỏi theo mức độ quan trọng

Không phải câu hỏi nào cũng cần trả lời trong vài giây. Hãy phân loại theo tác động, thời hạn và quyết định liên quan.

| Nhóm ưu tiên | Ví dụ | Kỳ vọng |
|---|---|---|
| Critical/user-impacting | Giao dịch sai, mất dữ liệu, API thiết yếu không hoạt động | Phát hiện nhanh, alert có escalation và runbook rõ |
| SLO guardrail | Success rate, latency, freshness hoặc completion | Theo dõi liên tục theo cửa sổ SLO và burn rate |
| Capacity/protection | Connection pool, CPU, queue, storage và quota | Phát hiện trước khi cạn headroom |
| Security/operational risk | Access denied bất thường, secret expiry, audit gap | Có owner và quy trình xử lý theo mức rủi ro |
| Diagnostic | Query chậm, lock contention, retry path | Truy vấn khi điều tra, không nhất thiết alert trực tiếp |
| Planning/trend | Growth, seasonality, cost và capacity forecast | Tổng hợp theo ngày/tuần/tháng |

Ưu tiên nên dựa trên impact và khả năng hành động. Một metric có thể rất thú vị về kỹ thuật nhưng không cần alert nếu không có quyết định nào thay đổi khi nó biến động.

## 4. Chuyển câu hỏi thành tín hiệu phù hợp

Các loại telemetry bổ sung cho nhau. Chọn loại tín hiệu theo câu hỏi cần trả lời và độ chi tiết cần thiết.

### 4.1. Metrics — xu hướng và mức độ

Metrics là các phép đo có cấu trúc theo thời gian, thường được tổng hợp thành time series. Chúng phù hợp để trả lời:

- Bao nhiêu request đến hoặc hoàn tất mỗi giây?
- Tỷ lệ lỗi và latency thay đổi ra sao?
- Bao nhiêu connection đang active hoặc pending?
- Queue depth, oldest age và consumer lag có tăng không?
- CPU, memory, disk và network còn headroom không?

Các loại metric thường gặp:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng theo sự kiện; dùng rate/delta để phân tích | `http_requests_total`, `db_errors_total` |
| Gauge | Giá trị có thể tăng hoặc giảm | `active_connections`, `queue_depth`, `memory_used_bytes` |
| Histogram | Phân phối quan sát được theo bucket/count/sum | Request duration, query duration, payload size |
| Summary | Phân vị được tính tại nơi instrument theo semantics của thư viện | Quantile latency cục bộ |

Đối với latency, histogram thường thuận lợi cho việc tổng hợp percentile qua nhiều instance hơn quantile đã tính riêng, tùy hệ thống metrics. Cần kiểm tra cách backend xử lý bucket, histogram schema và query trước khi dùng làm SLI.

### 4.2. Logs — sự kiện và ngữ cảnh chi tiết

Log phù hợp để trả lời:

- Request cụ thể thất bại ở bước nào?
- Validation hoặc authorization từ chối vì lý do gì?
- Dependency trả status/error code nào?
- Migration hoặc background job đã xử lý record nào?
- Một thay đổi cấu hình đã được nạp lúc nào?

Ưu tiên structured log với timestamp, severity, service, environment, version, operation, trace ID, request/correlation ID và error classification. Tránh log toàn bộ payload hoặc secret. Một dòng log cần giúp điều tra mà không làm lộ dữ liệu nhạy cảm.

### 4.3. Traces — đường đi của request

Distributed trace thể hiện một request hoặc workflow đi qua những service/span nào, mất bao lâu ở mỗi bước và lỗi xuất hiện ở đâu. Trace phù hợp để trả lời:

- Request chậm do gateway, application, database hay provider?
- Một thao tác gọi dependency bao nhiêu lần?
- Có retry, fan-out hoặc queue wait nào không?
- Một workflow bất đồng bộ liên kết producer và consumer thế nào?

Trace không phải mẫu thống kê đầy đủ nếu có sampling. Dùng metrics để phát hiện xu hướng tổng thể và trace để điều tra đường đi cụ thể. Với lỗi hiếm hoặc latency cao, có thể dùng tail sampling hoặc quy tắc giữ trace lỗi theo khả năng của backend.

### 4.4. Events — thay đổi và mốc thời gian

Event giúp trả lời “điều gì đã thay đổi và xảy ra khi nào?”. Ví dụ:

- Release bắt đầu/kết thúc, traffic stage thay đổi.
- Feature flag bật/tắt.
- Config revision được nạp.
- Database failover hoặc schema migration bắt đầu.
- Certificate/secret được rotation.
- Autoscaler tăng/giảm replica.
- Incident bắt đầu, mitigation và recovery được xác nhận.

Đưa event vào cùng timeline với metrics/logs/traces giúp xác định tương quan. Tương quan thời gian là bằng chứng để điều tra, nhưng không tự chứng minh quan hệ nhân quả.

### 4.5. Profiles — nơi tiêu tốn tài nguyên trong code

Profiling giúp trả lời hàm, call path hoặc loại allocation nào tiêu tốn CPU/memory. Dùng khi metrics cho thấy CPU/heap pressure nhưng chưa biết code path nào gây ra. Profile cần được thu thập có kiểm soát, cân nhắc overhead, quyền truy cập và dữ liệu nhạy cảm.

## 5. Chọn mô hình tín hiệu cho từng câu hỏi

### 5.1. Golden Signals

Bốn nhóm tín hiệu thường dùng để đánh giá service:

- **Latency:** thời gian xử lý yêu cầu thành công và thất bại; cần phân biệt vì lỗi nhanh có thể làm latency trung bình trông tốt hơn.
- **Traffic:** tốc độ request hoặc công việc đến.
- **Errors:** tỷ lệ hoặc số lỗi theo định nghĩa có ý nghĩa.
- **Saturation:** mức tài nguyên hoặc hàng đợi đang tiến gần giới hạn.

Golden Signals giúp phát hiện service đang suy giảm ở góc nhìn tổng thể. Chúng cần được bổ sung bằng correctness, freshness và completion cho hệ thống bất đồng bộ hoặc có nghiệp vụ quan trọng.

### 5.2. RED cho service request-driven

RED thường được dùng cho từng service/operation:

- Rate: số request mỗi giây.
- Errors: số hoặc tỷ lệ request lỗi.
- Duration: phân phối thời gian xử lý.

RED trả lời service đang nhận bao nhiêu request, có bao nhiêu lỗi và mất bao lâu. Cần định nghĩa request hợp lệ, loại lỗi client/server và thời điểm bắt đầu/kết thúc đo.

### 5.3. USE cho tài nguyên

USE tập trung vào từng resource:

- Utilization: mức sử dụng tài nguyên.
- Saturation: lượng công việc chờ hoặc vượt năng lực.
- Errors: lỗi liên quan tài nguyên.

Ví dụ với disk: utilization/throughput, queue depth/latency và I/O error. Với connection pool: active/total, pending wait và acquire timeout. USE giúp phát hiện giới hạn tài nguyên trước khi suy luận nguyên nhân ở tầng ứng dụng.

### 5.4. SLI cho workflow và dữ liệu

Với hệ thống asynchronous, cần câu hỏi ngoài RED:

- Message được xử lý trước deadline với tỷ lệ bao nhiêu?
- Tuổi message cũ nhất là bao lâu?
- Dữ liệu có mới hơn watermark yêu cầu không?
- Bao nhiêu workflow đang pending/unknown quá hạn?
- Bao nhiêu event bị duplicate, mất hoặc vào DLQ?

Một consumer có thể xử lý đều đặn nhưng chậm hơn tốc độ message đến. Chỉ nhìn processing rate mà không so với arrival rate và backlog sẽ bỏ sót sự suy giảm.

## 6. Xác định SLI từ câu hỏi người dùng

SLI (Service Level Indicator) là phép đo chất lượng dịch vụ theo góc nhìn đã định nghĩa. Bắt đầu từ hành vi người dùng hoặc cam kết nghiệp vụ, sau đó mới chọn metric kỹ thuật để giải thích.

### 6.1. Ví dụ chuyển câu hỏi thành SLI

| Câu hỏi | SLI có thể dùng | Diagnostic signals |
|---|---|---|
| Người dùng có tạo đơn thành công không? | Tỷ lệ yêu cầu tạo đơn hợp lệ hoàn tất đúng | HTTP errors, DB query, provider latency, validation failure |
| Người dùng có tra cứu trạng thái mới không? | Freshness/age của trạng thái đơn | Consumer lag, projection delay, cache age |
| Thanh toán có hoàn tất đúng hạn không? | Completion rate trước deadline | Provider status, retry, queue age, reconciliation mismatch |
| Job có xử lý hết dữ liệu đến hạn không? | Completion ratio và oldest job age | Worker concurrency, queue depth, DB pool wait |
| API có đáp ứng nhanh không? | p95/p99 latency theo operation | CPU, GC, query duration, downstream spans |

### 6.2. Định nghĩa SLI không mơ hồ

Với mỗi SLI, ghi:

- Event đủ điều kiện vào mẫu số.
- Event được tính là thành công.
- Cách xử lý timeout, cancellation và client error.
- Đơn vị, cửa sổ, aggregation và percentile.
- Phạm vi service/operation/region/tenant.
- Nguồn dữ liệu và độ trễ telemetry.
- Điều kiện loại trừ và lý do.

Ví dụ, nếu đo availability theo request, cần xác định request nào là valid request. Không loại bỏ server error chỉ vì nó xảy ra sau timeout ở gateway; không đếm retry attempt như một business request mới nếu SLI được định nghĩa theo giao dịch nghiệp vụ.

### 6.3. SLI, SLO và alert là ba khái niệm khác nhau

- SLI là phép đo.
- SLO là mục tiêu hoặc ngưỡng chất lượng mong muốn trong một cửa sổ.
- Alert là cơ chế thông báo khi một điều kiện cần hành động xảy ra.

Không phải mọi metric đều cần SLO và không phải mọi metric đều cần alert. Một diagnostic metric có thể hữu ích trong dashboard nhưng không nên đánh thức on-call nếu không có hành động tương ứng.

## 7. Bản đồ câu hỏi và tín hiệu theo tầng hệ thống

Để điều tra được từ đầu đến cuối, hãy gắn câu hỏi với các tầng liên quan.

| Tầng | Câu hỏi vận hành | Dữ liệu quan sát phù hợp |
|---|---|---|
| User/client | Người dùng thấy lỗi hoặc chậm ở đâu? | RUM/synthetic, client error, journey completion |
| Edge/gateway | Request bị từ chối, rate limit hay timeout ở edge? | Access log, status code, route, WAF/rate-limit metrics |
| Application | Operation nào lỗi hoặc chậm? | RED metrics, structured logs, traces, exception class |
| Runtime | Thread, heap, GC hoặc scheduler có bị nghẽn? | Runtime metrics, thread dump, profile |
| Data store | Query, lock, connection hoặc replication có vấn đề? | DB metrics, slow query, lock wait, pool metrics |
| Messaging | Producer/consumer có theo kịp và giữ ordering? | Publish/consume rate, lag, oldest age, DLQ, trace context |
| Network | DNS, TLS, route hoặc socket có lỗi? | DNS/TLS errors, flow logs, connection metrics |
| Platform | Node, container, storage hoặc autoscaling có vấn đề? | CPU/memory pressure, restart, disk/network, scheduler events |
| External provider | Provider có đáp ứng quota và contract? | Client metrics, status/latency, provider request ID |

Một sự cố có thể đi qua nhiều tầng. Bản đồ giúp người trực chuyển từ câu hỏi “người dùng bị ảnh hưởng không?” sang “tầng nào đang tạo ra ảnh hưởng?” mà không cần mở mọi dashboard một cách ngẫu nhiên.

## 8. Correlation và context xuyên suốt request

Để liên kết metrics, logs và traces, cần một bộ context nhất quán.

Các thuộc tính hữu ích:

- Service name và service namespace.
- Environment, region, zone và deployment/version.
- Operation hoặc route template.
- Trace ID và span ID trong log/trace.
- Request/correlation ID nếu có vòng đời riêng.
- Tenant class hoặc workload class ở dạng an toàn, cardinality thấp.
- Dependency name và outcome classification.
- Release ID/config revision hoặc feature flag cohort khi phù hợp.

Không dùng raw URL có ID, email, token hoặc user ID làm metric label. Dùng route template như `/orders/{orderId}` để giảm cardinality. Trace/log có thể chứa định danh chi tiết hơn khi được kiểm soát truy cập và retention.

### 8.1. Context propagation

Trong distributed system, trace context cần được truyền qua HTTP/gRPC, message header và các boundary bất đồng bộ. Khi consumer xử lý message, có thể tạo span liên kết (link) với producer context thay vì giả định mọi message luôn nằm trong một parent-child trace dài.

Nếu context bị mất tại gateway, scheduler hoặc message broker, trace sẽ bị chia đoạn. Cần test propagation qua các đường quan trọng, kể cả retry và dead-letter path.

### 8.2. Correlation ID không thay thế trace

Correlation ID hữu ích để tìm tất cả log của một workflow. Trace ID mô tả quan hệ span và thời gian của một lần thực thi. Một workflow có thể tạo nhiều trace qua retry hoặc bước bất đồng bộ; cần quy tắc liên kết business ID với trace mà không làm lộ thông tin nhạy cảm.

## 9. Thiết kế dashboard để trả lời câu hỏi

Dashboard nên được tổ chức theo quyết định vận hành, không theo danh sách metric mà từng nhóm có sẵn.

### 9.1. Dashboard tổng quan dịch vụ

Nên trả lời:

- SLI quan trọng đang ở trạng thái nào?
- SLO/error budget có nguy cơ bị tiêu thụ nhanh không?
- Traffic và throughput có bất thường không?
- Có incident hoặc release nào đang diễn ra?
- Dependency quan trọng nào đang degraded?
- Ai là owner và runbook ở đâu?

### 9.2. Dashboard điều tra

Nên hỗ trợ drill-down theo:

- Operation/route.
- Region/zone/instance/version.
- Canary/stable cohort.
- Dependency.
- Error class/status code.
- Tenant/workload class theo mức phân đoạn an toàn.
- Thời gian trước/sau một event hoặc release.

### 9.3. Dashboard capacity

Nên trả lời:

- Tải hiện tại và forecast peak là bao nhiêu?
- CPU, memory, storage, network và connection còn headroom không?
- Pool/queue nào đang chờ hoặc chạm giới hạn?
- Autoscaling có tăng replica đủ nhanh không?
- Dependency có quota hoặc capacity ceiling nào?
- Backlog cần bao lâu để drain nếu tốc độ hiện tại giữ nguyên?

### 9.4. Dashboard incident/recovery

Nên hiển thị timeline incident, dependency state, release/config change, mitigation, SLI, retry, queue backlog và action owner. Người trực cần thấy hành động nào vừa thực hiện và tín hiệu nào xác nhận hành động có hiệu quả.

### 9.5. Quy tắc trình bày

- Đặt SLI và mức độ tác động lên đầu.
- Ghi rõ đơn vị, aggregation, cửa sổ và timezone.
- Dùng cùng filter/service identity trên các panel liên quan.
- Có đường dẫn sang log/trace/runbook phù hợp.
- Đánh dấu deploy, config change, failover và incident event.
- Không dùng màu sắc làm tín hiệu duy nhất; có label và giá trị cụ thể.
- Tránh dashboard có quá nhiều panel không gắn với câu hỏi.

## 10. Từ câu hỏi đến alert có thể hành động

Alert cần phản ánh điều kiện mà người nhận có thể hoặc phải hành động. Không biến mọi metric thành notification.

### 10.1. Alert nên có đủ ngữ cảnh

Một alert vận hành nên cung cấp:

- Điều gì đang xảy ra và service/operation nào bị ảnh hưởng.
- Mức độ nghiêm trọng và phạm vi.
- Giá trị quan sát, threshold, cửa sổ và số mẫu.
- SLI/SLO hoặc deadline bị đe dọa.
- Dashboard/query để điều tra.
- Owner, escalation và runbook.
- Điều kiện xác nhận đã phục hồi hoặc đóng alert.

### 10.2. Alert symptom và alert cause

- **Symptom alert:** người dùng hoặc workflow đang bị ảnh hưởng, ví dụ success rate giảm hoặc oldest message age vượt deadline.
- **Cause alert:** một thành phần có dấu hiệu gây vấn đề, ví dụ database connection pool pending hoặc certificate sắp hết hạn.

Symptom alert giúp ưu tiên tác động. Cause alert giúp phát hiện sớm và chẩn đoán. Cần tránh tạo nhiều alert cho cùng một sự cố mà không có grouping hoặc dependency context.

### 10.3. Threshold, duration và sample size

Chọn threshold theo baseline/SLO, có thời gian duy trì và minimum sample khi phù hợp. Hard invariant như giao dịch sai hoặc truy cập trái phép đã xác nhận có thể cần phản ứng ngay. Với traffic thấp, percentile từ vài mẫu không đủ tin cậy; trạng thái thiếu dữ liệu nên được biểu diễn riêng.

### 10.4. Alert fatigue

Đánh giá alert qua:

- Tỷ lệ alert dẫn đến hành động.
- Số alert trùng trong một incident.
- False positive/false negative.
- Thời gian từ trigger đến acknowledgement.
- Alert không có owner hoặc runbook.
- Alert bị silence quá lâu.

Alert không còn dẫn đến quyết định cần được sửa, hạ mức hoặc loại bỏ theo change control. Không âm thầm tắt alert đang bảo vệ một luồng quan trọng.

## 11. Quan sát dependency và luồng end-to-end

Service map và dependency inventory giúp trả lời “dịch vụ này cần gì để hoạt động?” và “lỗi ở đâu có thể lan truyền?”.

Với mỗi dependency, xác định:

- Owner và criticality.
- Operation/endpoint được gọi.
- Request rate, error rate và latency.
- Timeout, retry và circuit breaker state.
- Connection/pool/queue và quota.
- Health/readiness và cách kiểm tra chức năng.
- SLI hoặc freshness cần thiết.
- Fallback/degraded mode và runbook.

Một service map tự động từ trace có thể bỏ sót dependency chỉ xuất hiện trong backup, secret rotation, scheduled job hoặc disaster recovery. Đối chiếu trace với inventory/architecture và xác nhận owner.

### 11.1. Kiểm tra luồng nghiệp vụ end-to-end

Một request tạo đơn có thể đi qua edge, API, database, broker, payment provider và notification worker. Mỗi service có thể xanh riêng nhưng workflow vẫn thất bại nếu event không được publish hoặc consumer không hoàn tất. Tạo SLI cho kết quả cuối cùng và liên kết trace/event theo business transaction reference an toàn.

### 11.2. Quan sát degraded mode

Nếu dependency không bắt buộc cho mọi hành vi, dịch vụ có thể hoạt động ở chế độ suy giảm. Cần đo rõ chức năng nào bị tắt, tỷ lệ fallback, dữ liệu bị trì hoãn và điều kiện phục hồi. Không để fallback âm thầm trả dữ liệu cũ hoặc kết quả không chính xác.

## 12. Đo lường capacity và hiệu năng

Các câu hỏi capacity thường hướng đến xu hướng và giới hạn, không chỉ trạng thái tức thời.

- Traffic tăng bao nhiêu theo ngày/tuần/mùa vụ?
- Throughput hoàn tất có tăng tương ứng với arrival rate không?
- p95/p99 thay đổi thế nào khi concurrency tăng?
- Pool, thread, queue hoặc storage nào là bottleneck đầu tiên?
- Có headroom cho replica surge khi rollout không?
- Tải nền/batch có cạnh tranh với traffic người dùng không?
- Backlog drain time là bao lâu nếu dependency chỉ xử lý được một phần capacity?

Kết hợp metric tức thời với trend, capacity model và load test. Dữ liệu quan sát production cho biết hành vi thật; load test cho biết giới hạn dưới điều kiện thử nghiệm; forecast giúp dự đoán nhu cầu tương lai. Không dùng một loại bằng chứng thay thế hoàn toàn hai loại còn lại.

## 13. Đảm bảo chất lượng của telemetry

Observability chỉ hữu ích khi dữ liệu đúng, đủ, kịp thời và có thể truy cập.

### 13.1. Completeness

- Các instance và phiên bản quan trọng có instrument không?
- Có khoảng trống metric khi pod restart hoặc exporter lỗi không?
- Trace context có bị mất ở gateway, queue hoặc scheduler không?
- Log có bị drop khi buffer đầy hoặc sink unavailable không?
- Có workload không phát telemetry do dùng thư viện/đường code khác không?

### 13.2. Freshness và latency

Đo thời gian từ lúc sự kiện xảy ra đến lúc metric/log/trace có thể truy vấn. Alert evaluation chỉ đáng tin nếu dữ liệu đến trước thời hạn quyết định. Với pipeline streaming, theo dõi ingest lag, export failure, queue backlog và storage indexing delay.

### 13.3. Accuracy và semantics

Ghi rõ đơn vị, aggregation, reset behavior của counter, histogram bucket và định nghĩa error. Counter reset sau restart có thể làm query rate sai nếu backend không xử lý đúng. Một request bị retry có thể được tính một hay nhiều lần tùy SLI. Cần test instrumentation bằng traffic đã biết.

### 13.4. Coverage

Đối chiếu service inventory, deployment inventory và telemetry resource attributes để phát hiện service chưa có tín hiệu. Cảnh báo khi một service critical không gửi telemetry trong khoảng thời gian dự kiến. Phân biệt service không có traffic với exporter hoặc collector bị lỗi.

## 14. Cardinality, sampling và chi phí

Thu thập càng nhiều không đồng nghĩa observability càng tốt. Thiết kế telemetry cần cân bằng độ chi tiết, chi phí lưu trữ, khả năng truy vấn và quyền riêng tư.

### 14.1. Cardinality

Cardinality tăng khi metric label có nhiều giá trị khác nhau. Các label như request ID, user ID, email, raw URL hoặc timestamp có thể tạo hàng triệu time series và làm backend tốn tài nguyên.

Thực hành tốt:

- Dùng route template thay vì raw path.
- Không đưa user/request/transaction ID vào metric labels.
- Chuẩn hóa error class thay vì message tự do.
- Chọn tập label nhỏ, ổn định và có mục đích.
- Dùng logs/traces cho định danh chi tiết với kiểm soát truy cập.

### 14.2. Sampling

Head sampling quyết định lấy trace ở đầu request; tail sampling quyết định sau khi có thông tin span/kết quả. Tail sampling có thể ưu tiên lỗi hoặc latency cao nhưng cần buffer và capacity ở collector/backend.

Ghi rõ sampling policy và tỷ lệ giữ. Nếu trace bị sample, không dùng số trace thu được như tổng số request. Dùng metric counter/histogram làm nguồn thống kê tổng thể.

### 14.3. Retention và chi phí

Định nghĩa retention theo mục đích:

- Metrics tổng hợp có thể cần lưu lâu để phân tích xu hướng và SLO.
- Logs chi tiết thường cần retention theo severity/domain và yêu cầu điều tra.
- Trace có thể giữ ngắn hơn, ưu tiên lỗi hoặc request cần điều tra.
- Audit/security events tuân theo policy và yêu cầu pháp lý của tổ chức.

Theo dõi ingest volume, storage growth, query cost, dropped data và budget. Không rút ngắn retention hoặc giảm sampling trong lúc incident nếu điều đó làm mất bằng chứng cần thiết mà không có phê duyệt.

## 15. Bảo mật và quyền riêng tư của dữ liệu quan sát

Telemetry có thể chứa URL, query, payload, user identifier, IP, token hoặc dữ liệu nghiệp vụ. Trước khi phát ra, xác định dữ liệu nào được phép thu thập và ai được xem.

Nguyên tắc:

- Không log password, access token, private key, session cookie hoặc secret.
- Mask/tokenize dữ liệu cá nhân và payment data theo policy.
- Không đưa payload nhạy cảm vào span attribute hoặc exception message.
- Dùng RBAC theo team, environment và loại dữ liệu.
- Mã hóa khi truyền và khi lưu theo tiêu chuẩn của tổ chức.
- Có audit cho truy vấn/export dữ liệu quan sát nhạy cảm.
- Đặt retention và xóa dữ liệu theo policy.
- Phân tách telemetry production với môi trường phát triển khi cần.

Một trace có thể được chia sẻ trong incident channel; vì vậy không giả định trace chỉ là dữ liệu kỹ thuật vô hại. Chỉ thu thập thuộc tính cần để trả lời câu hỏi vận hành.

## 16. Instrumentation và chuẩn hóa thuộc tính

Để các câu hỏi có thể được trả lời xuyên service, cần quy ước instrumentation nhất quán.

### 16.1. Resource attributes

Các thuộc tính nhận diện resource thường gồm service name, service version, deployment environment, namespace, region và instance identity theo chuẩn telemetry đang dùng. Dùng semantic conventions phù hợp với SDK/backend, tránh tự đặt tên khác nhau giữa các service cho cùng một khái niệm.

### 16.2. Span và log attributes

Span nên mô tả operation có ý nghĩa, thời gian, outcome và dependency. Không tạo span cho mọi hàm nhỏ nếu nó làm trace quá lớn và không giúp điều tra. Log nên có timestamp chuẩn, severity, event name, service/version và correlation context.

### 16.3. Ví dụ structured log

```json
{
  "timestamp": "2026-12-01T10:15:30.125Z",
  "severity": "ERROR",
  "service.name": "order-api",
  "service.version": "2026.12.01-rc2",
  "deployment.environment": "production",
  "operation": "create_order",
  "dependency.name": "payment-provider",
  "error.type": "upstream_timeout",
  "trace_id": "[trace-id]",
  "correlation_id": "[safe-correlation-reference]"
}
```

Ví dụ không chứa payload, token hoặc thông tin định danh người dùng. Tên field thực tế cần nhất quán với schema log và backend.

### 16.4. Ví dụ truy vết một operation

```mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> A[Order API]
    A --> DB[(Order DB)]
    A --> P[Payment Provider]
    A --> Q[Message Broker]
    Q --> W[Notification Worker]
```

Với luồng này, một trace hoặc tập trace liên quan cần giúp trả lời request dừng ở DB, provider hay publish message. Metrics cho biết lỗi/latency có phổ biến không; logs cho biết outcome cụ thể; event release/config giúp đặt sự kiện vào timeline.

## 17. Ví dụ thực hành: thiết kế observability cho checkout

Giả sử một dịch vụ checkout nhận request, ghi order, gọi payment provider và publish event để worker gửi thông báo.

### 17.1. Câu hỏi ưu tiên

1. Checkout có hoàn tất đúng tỷ lệ và thời gian cam kết không?
2. Nếu checkout lỗi, lỗi xảy ra trước hay sau khi payment được ghi nhận?
3. Provider timeout có tạo giao dịch không chắc chắn hoặc retry duplicate không?
4. Event sau khi tạo order có được publish và consume đúng hạn không?
5. Database còn đủ connection/capacity trong peak không?
6. Một release mới có làm canary tệ hơn stable không?

### 17.2. Ánh xạ câu hỏi sang telemetry

| Câu hỏi | Signal chính | Drill-down |
|---|---|---|
| Checkout hoàn tất đúng hạn? | Checkout completion SLI, p95/p99 | Operation, region, client cohort |
| Payment lỗi ở đâu? | Payment outcome/error rate | Trace span, provider response class, safe payment reference |
| Có giao dịch không chắc chắn? | Unknown/pending payment count và age | Structured log, provider status query, reconciliation record |
| Event có được xử lý? | Publish success, consumer lag, oldest message age | Broker partition, worker version, DLQ |
| Database còn headroom? | Active/pending pool, query latency, DB saturation | Pool metrics, slow query, lock wait |
| Release có regression? | Canary vs stable SLI/error/latency | Release event, version, trace sample |

### 17.3. Alert và hành động

- Checkout completion giảm: alert cho service on-call, kiểm tra provider, DB và application spans.
- Payment unknown tăng: hard business alert cho payment owner, giữ trạng thái pending và chạy reconciliation theo quy trình.
- Oldest message age vượt deadline: alert cho messaging/worker owner, kiểm tra consumer capacity và dependency.
- DB pool pending tăng kèm p99 tăng: kiểm tra query/transaction/lock trước khi tăng pool.
- Canary correctness violation: pause rollout và kích hoạt release runbook.

Ví dụ cho thấy một câu hỏi có thể cần nhiều tín hiệu. Không nên tạo một dashboard riêng cho mỗi metric; hãy xây đường dẫn từ SLI đến diagnostic và action.

## 18. Từ observability đến runbook

Một tín hiệu chỉ hoàn chỉnh khi người trực biết cách sử dụng nó.

Runbook cho alert nên nêu:

1. Câu hỏi alert đang trả lời và tác động có thể có.
2. Định nghĩa metric/query, đơn vị, threshold, window và sample size.
3. Dashboard và filter cần mở.
4. Log/trace query hoặc event timeline để drill-down.
5. Các nguyên nhân thường gặp và cách phân biệt.
6. Hành động an toàn đầu tiên và các thao tác cần approval.
7. Owner của service/dependency và escalation path.
8. Tín hiệu xác nhận đã phục hồi.
9. Cách ghi incident evidence và follow-up.

Ví dụ alert “consumer lag tăng” cần cho biết partition/group, oldest message age, arrival/processing rate, DLQ và dependency. Hướng xử lý có thể là giảm producer, tăng consumer concurrency trong giới hạn downstream, pause workload không thiết yếu hoặc xử lý poison message. Runbook cần nêu rõ khi nào không được replay toàn bộ queue.

## 19. Kiểm thử câu hỏi observability trước production

Không chỉ kiểm tra exporter có gửi dữ liệu. Cần chứng minh nhóm có thể trả lời câu hỏi và đưa ra quyết định.

Các bài kiểm thử:

- Tạo request thành công và thất bại đã biết, xác minh metric/log/trace phản ánh đúng.
- Gây latency tăng có kiểm soát, kiểm tra p95/p99 và alert.
- Làm dependency timeout, xác minh trace chỉ ra đúng span và error class.
- Tạo queue backlog thử nghiệm, kiểm tra oldest age và completion SLI.
- Deploy canary test, xác minh version/cohort được phân biệt.
- Làm exporter/collector mất kết nối, kiểm tra telemetry health alert.
- Kiểm tra context propagation qua HTTP, broker và worker.
- Kiểm tra masking, RBAC và không xuất hiện secret trong log/trace.
- Diễn tập runbook với người trực không tham gia thiết kế dashboard.

### 19.1. Kiểm tra khả năng trả lời, không chỉ kiểm tra dữ liệu đến

Đặt câu hỏi cho người trực: “Trong 5 phút vừa qua, operation nào bị ảnh hưởng?”, “Release nào đang chạy trên cohort lỗi?”, “Request mẫu chậm nhất chờ ở đâu?”, “Ai là owner của dependency?” và “Sau mitigation, tín hiệu nào xác nhận phục hồi?”. Nếu người trực không trả lời được bằng dashboard/query và runbook, instrumentation hoặc thiết kế giao diện còn thiếu.

## 20. Mẫu observability question catalog

Có thể duy trì một catalog cho từng service hoặc operation.

```yaml
observability_questions:
  - id: OBS-001
    question: "Checkout có hoàn tất đúng SLO không?"
    scope:
      service: checkout-api
      operation: create_checkout
      environment: production
    signal:
      type: sli
      name: checkout_completion_rate
      definition: "Valid checkout operations completed successfully within deadline"
      window: "5m and SLO window"
    dimensions:
      - region
      - service_version
      - outcome_class
    threshold:
      source: approved_slo
      insufficient_data: unknown
    action:
      pause_release_if: "approved release guardrail is breached"
      runbook: "[runbook reference]"
      owner: "checkout-oncall"
    evidence:
      dashboard: "[dashboard reference]"
      query: "[versioned query reference]"

  - id: OBS-002
    question: "Consumer có xử lý message trước deadline không?"
    scope:
      service: notification-worker
      workload: notification-events
    signal:
      type: freshness_and_completion
      metrics:
        - consumer_lag
        - oldest_message_age
        - completion_rate
    dimensions:
      - consumer_group
      - partition
      - region
    action:
      runbook: "[queue recovery runbook]"
      owner: "messaging-oncall"
```

Đây là mẫu catalog, không phải cấu hình của một sản phẩm telemetry cụ thể. Tên metric, query, threshold và owner cần được liên kết với hệ thống thật. Không lưu dữ liệu cá nhân hoặc secret trong catalog.

## 21. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Thu thập metric trước khi xác định câu hỏi | Dashboard nhiều dữ liệu nhưng không hỗ trợ quyết định | Lập question catalog và gắn action/owner |
| Chỉ theo dõi CPU/memory | Bỏ sót correctness, freshness và workflow failure | Bắt đầu từ hành vi người dùng và nghiệp vụ |
| Chỉ có metric tổng | Không khoanh vùng version/region/operation | Chọn dimension an toàn, có cardinality kiểm soát |
| Dùng log làm nguồn thống kê duy nhất | Query tốn kém và metric có thể thiếu do sampling/drop | Dùng metrics cho tổng thể, logs cho chi tiết |
| Dùng trace sample để tính availability | Kết quả sai do sampling | Dùng counter/histogram SLI và trace để điều tra |
| Không có context propagation | Trace bị đứt giữa service/queue | Chuẩn hóa trace context và kiểm thử end-to-end |
| Alert không có owner/runbook | Người trực nhận thông báo nhưng không biết hành động | Gắn ownership, escalation và recovery evidence |
| Alert cho mọi metric | Alert fatigue và bỏ lỡ tín hiệu quan trọng | Chỉ alert khi có hành động, dùng dashboard cho diagnostic |
| Cardinality không kiểm soát | Backend tốn tài nguyên và query chậm | Tránh ID/raw URL trong metric labels |
| Không quan sát telemetry pipeline | Dashboard trống bị hiểu nhầm là hệ thống bình thường | Có telemetry health, freshness và dropped-data signals |
| Log/trace chứa secret hoặc dữ liệu nhạy cảm | Rủi ro bảo mật và quyền riêng tư | Masking, data minimization, RBAC và retention |
| Không diễn tập câu hỏi với on-call | Dashboard chỉ người thiết kế mới hiểu | Kiểm thử runbook và khả năng trả lời độc lập |

## 22. Checklist ORR cho observability

Reviewer cần xác nhận:

1. Các câu hỏi vận hành quan trọng được viết rõ theo detect, scope, diagnose, decide và verify.
2. Mỗi câu hỏi có service/operation, scope, time window, signal, owner và action.
3. SLI/SLO phản ánh hành vi người dùng hoặc cam kết nghiệp vụ.
4. Golden Signals/RED/USE và freshness/completion được áp dụng phù hợp với workload.
5. Metrics, logs, traces, events và profiles được chọn theo mục đích, không thu thập tràn lan.
6. Context propagation và correlation hoạt động qua các boundary quan trọng.
7. Dashboard hỗ trợ drill-down theo operation, region, version, dependency và cohort.
8. Alert có threshold, window, sample size, severity, owner và runbook.
9. Telemetry có completeness, freshness, accuracy và coverage được kiểm tra.
10. Cardinality, sampling, retention, ingest cost và storage được quản lý.
11. Secret và dữ liệu nhạy cảm được loại bỏ/mask; quyền truy cập và audit phù hợp.
12. Có telemetry cho dependency, capacity, queue, data correctness và recovery.
13. On-call đã thực hành trả lời câu hỏi bằng dashboard/query và thực hiện runbook.
14. Có bằng chứng xác minh sau mitigation/release/rollback, không chỉ trạng thái exporter healthy.

Các thiếu sót có thể chặn phát hành gồm: không đo được SLI quan trọng; không thể phân biệt canary/stable hoặc phạm vi lỗi; thiếu tín hiệu cho dependency/workflow critical; alert không có owner hoặc runbook; telemetry không đủ tin cậy; và dữ liệu quan sát làm lộ secret hoặc thông tin nhạy cảm. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

Khi bắt đầu từ câu hỏi vận hành và gắn mỗi câu hỏi với tín hiệu, ngữ cảnh, ngưỡng và hành động, observability trở thành công cụ hỗ trợ quyết định thay vì một kho dữ liệu rời rạc. Đây là cơ sở để nhóm phát hiện suy giảm, điều tra có hệ thống, xác minh phục hồi và bàn giao trách nhiệm vận hành production dựa trên bằng chứng.
