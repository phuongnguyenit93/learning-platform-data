# Dashboard, cảnh báo và ngưỡng gắn với triệu chứng ảnh hưởng người dùng

Dashboard và cảnh báo của nền tảng tracing chỉ hữu ích khi chúng giúp nhóm vận hành nhận ra tác động tới người dùng và tìm được nguyên nhân. Một cảnh báo như CPU Jaeger tăng cao có thể chỉ ra áp lực tài nguyên, nhưng chưa cho biết người dùng có bị chậm hoặc lỗi hay không. Ngược lại, tỷ lệ lỗi của dịch vụ tăng có thể ảnh hưởng trực tiếp đến khách hàng dù các Pod Jaeger vẫn khỏe mạnh.

Với Jaeger v2, nên thiết kế hai lớp quan sát có liên kết: lớp triệu chứng của ứng dụng như tỷ lệ lỗi, độ trễ và lưu lượng; lớp sức khỏe pipeline tracing như OTLP receiver, processor, exporter, storage và Query service. Cảnh báo ưu tiên triệu chứng người dùng, còn metric nội bộ của Jaeger giúp xác định vì sao dữ liệu trace có thể thiếu hoặc truy vấn chậm. Các ngưỡng cần gắn với SLI/SLO, baseline, cửa sổ đánh giá và mức độ khẩn cấp thay vì chọn một con số tùy ý.

## 1. Bắt đầu từ triệu chứng người dùng

Người dùng không quan tâm CPU của Jaeger là 70% hay 90%; họ quan tâm request có thành công, phản hồi có nhanh và chức năng có sẵn sàng hay không. Vì vậy, dashboard cấp dịch vụ nên bắt đầu bằng những câu hỏi:

- Người dùng có gọi được chức năng chính không?
- Tỷ lệ request lỗi có vượt mức chấp nhận không?
- Request chậm có ảnh hưởng tới một phần đáng kể người dùng không?
- Lưu lượng có giảm bất thường hoặc tăng vượt năng lực không?
- Sự cố đang ảnh hưởng một service, một vùng hay toàn hệ thống?

Các tín hiệu thường dùng là RED:

- **Rate:** tốc độ request hoặc operation.
- **Errors:** số lượng và tỷ lệ request lỗi.
- **Duration:** độ trễ, thường xem p50, p95 và p99.

Có thể bổ sung availability, saturation, queue age và business outcome. Với dịch vụ quan trọng, hãy xác định trước request nào được tính vào SLI, lỗi nào được coi là ảnh hưởng người dùng và latency budget là bao nhiêu.

## 2. Phân biệt triệu chứng ứng dụng với sức khỏe Jaeger

Hai dashboard nên trả lời hai nhóm câu hỏi khác nhau:

| Triệu chứng ứng dụng | Sức khỏe Jaeger |
|---|---|
| Request error ratio tăng | OTLP refused spans tăng |
| p95/p99 latency tăng | Query API latency tăng |
| Request rate giảm bất thường | Receiver/exporter throughput giảm |
| Người dùng không hoàn tất thao tác | Storage write/query errors |
| Một dependency làm request chậm | Exporter queue hoặc Kafka lag tăng |
| SLO burn rate tăng | Collector/Jaeger restart, OOM hoặc disk pressure |

Nếu ứng dụng trả lỗi nhưng Jaeger pipeline khỏe, hãy điều tra span để tìm service hoặc dependency gây lỗi. Nếu ứng dụng khỏe nhưng Jaeger exporter lỗi, trải nghiệm người dùng có thể chưa bị ảnh hưởng ngay, nhưng khả năng điều tra sự cố đang suy giảm. Cả hai tình huống đều cần cảnh báo, nhưng mức độ ưu tiên khác nhau.

Jaeger self-monitoring không thay thế metrics trực tiếp từ ứng dụng. SPM hoặc span metrics có thể giúp phân tích service, nhưng nếu trace bị sampling hoặc ingestion hỏng thì SPM dựa trên span cũng có thể thiếu dữ liệu. Với SLO quan trọng, nên dùng application metrics hoặc gateway metrics làm nguồn đo chính, sau đó dùng Jaeger để drill down.

## 3. Chuyển SLI và SLO thành cảnh báo

SLI là phép đo mức độ phục vụ người dùng. SLO là mục tiêu mong muốn cho SLI trong một cửa sổ thời gian. Ví dụ:

| SLI | Cách đo | SLO minh họa |
|---|---|---|
| Availability | Request hợp lệ không trả lỗi do dịch vụ | 99.9% trong 30 ngày |
| Latency | Request hoàn tất dưới ngưỡng đã định | 95% dưới 300 ms |
| Successful checkout | Giao dịch hoàn tất thành công | 99.5% trong 7 ngày |

Các con số chỉ là ví dụ, không phải khuyến nghị mặc định. Mỗi dịch vụ cần SLO dựa trên kỳ vọng người dùng, kiến trúc, chi phí và thỏa thuận vận hành.

Không nên tạo cảnh báo cho mọi lần SLI chạm ngưỡng trong một khoảng rất ngắn. Cảnh báo cần phản ánh tốc độ tiêu thụ error budget và thời gian còn lại trước khi SLO có nguy cơ bị vi phạm.

### Error budget và burn rate

Error budget là phần lỗi hoặc thời gian không sẵn sàng mà SLO cho phép. Burn rate biểu thị tốc độ tiêu thụ error budget so với tốc độ kỳ vọng.

Ví dụ, SLO availability 99.9% có error budget 0.1% trong cửa sổ SLO. Nếu trong một khoảng ngắn hệ thống tiêu thụ budget nhanh gấp nhiều lần tốc độ bình thường, cần cảnh báo ngay cả khi tỷ lệ lỗi tuyệt đối chưa vượt một ngưỡng cố định.

Burn rate hữu ích vì nó kết hợp mức độ lỗi và thời gian. Một lỗi đơn lẻ trong dịch vụ có traffic thấp không nhất thiết cần paging; lỗi kéo dài hoặc tăng nhanh trên dịch vụ có nhiều request có thể cần xử lý khẩn cấp.

## 4. Chọn ngưỡng dựa trên tác động và baseline

Ngưỡng cảnh báo nên dựa trên:

1. SLO hoặc latency/error budget.
2. Baseline theo giờ, ngày và chu kỳ traffic.
3. Tỷ lệ request bị ảnh hưởng, không chỉ số lượng tuyệt đối.
4. Thời gian duy trì triệu chứng.
5. Mức độ quan trọng của service và hành trình người dùng.
6. Khả năng phát hiện sớm trước khi người dùng báo lỗi.

Ngưỡng tĩnh dễ hiểu và ổn định, phù hợp với SLO rõ ràng. Ngưỡng động hoặc anomaly detection có thể phát hiện thay đổi so với baseline, nhưng cần kiểm soát seasonality, dữ liệu thiếu và false positive. Không dùng anomaly detector làm nguồn paging duy nhất nếu chưa đánh giá chất lượng cảnh báo.

### Thêm traffic floor

Tỷ lệ lỗi có thể nhảy cao khi số request rất thấp. Ví dụ, một lỗi trên hai request tạo error ratio 50%, nhưng chưa chắc phản ánh sự cố diện rộng. Alert nên kết hợp tỷ lệ lỗi với số request tối thiểu hoặc tổng số lỗi trong cửa sổ.

Ví dụ logic:

~~~text
Alert khi:
  error_ratio > 5%
  AND request_rate > 10 requests/second
  FOR 5 minutes
~~~

Đây chỉ là ví dụ về cách kết hợp điều kiện. Ngưỡng 5%, 10 request/giây và 5 phút phải được điều chỉnh theo SLO và traffic thực tế.

## 5. Dashboard tổng quan cho người trực vận hành

Dashboard cấp dịch vụ nên cho phép xác định tác động trong vài giây. Một bố cục hữu ích:

1. **Tình trạng SLO:** availability, latency objective và error budget còn lại.
2. **RED:** request rate, error ratio và p50/p95/p99.
3. **Phạm vi ảnh hưởng:** service, region, zone, version hoặc tenant nếu có thể phân quyền.
4. **Dependency:** service downstream, database, queue và external API.
5. **Triển khai gần đây:** release, config change, rollout và feature flag.
6. **Liên kết điều tra:** dashboard chi tiết, log và Jaeger trace.

Các panel cần dùng cùng time range và timezone. Đặt annotation cho deployment hoặc incident để người vận hành so sánh thời điểm triệu chứng bắt đầu với thay đổi hệ thống.

Không đặt quá nhiều biểu đồ tài nguyên ở đầu dashboard người dùng. CPU, memory, GC, thread pool và disk phù hợp cho dashboard chẩn đoán của service; chúng giúp giải thích nguyên nhân sau khi đã xác định triệu chứng.

## 6. Dashboard sức khỏe Jaeger

Dashboard riêng cho Jaeger/Collector cần cho biết pipeline có tiếp nhận, xử lý, lưu và truy vấn trace ổn định không.

| Khu vực | Panel nên có |
|---|---|
| Ingestion | OTLP request rate, accepted/refused spans, request errors |
| Processing | Processor drops, memory limiter refusals, batch/queue state |
| Export | Sent spans, send failures, retry rate, queue utilization |
| Storage | Write latency/errors, connection health, disk/PVC usage |
| Query | Query rate, latency, errors, timeout |
| Runtime | CPU, memory, GC, restart, OOMKilled |
| Buffer | Kafka lag, partition health, persistent queue disk usage nếu dùng |

Tên metric chính xác phụ thuộc Jaeger v2 distribution, OpenTelemetry Collector version và exporter được đóng gói. Trước khi viết dashboard, kiểm tra metrics endpoint của đúng image. Tránh sao chép tên metric từ một bản Collector khác rồi cho rằng chúng tồn tại trong Jaeger deployment.

Dashboard sức khỏe cần có cảnh báo về mất dữ liệu telemetry. Ví dụ, receiver accepted spans vẫn cao nhưng exporter sent spans giảm và queue tăng có thể báo hiệu backend đang chậm hoặc không khả dụng.

## 7. Dashboard SPM và liên kết trace

Service Performance Monitoring có thể dùng span metrics để trình bày RED theo service và operation. Các panel thường gồm:

- Request/operation rate theo service.
- Error count và error ratio.
- Duration histogram và percentile.
- Top operation theo latency hoặc error.
- So sánh các service hoặc environment.

SPM dựa trên span chịu ảnh hưởng của sampling và filter. Nếu chỉ giữ trace lỗi hoặc trace chậm, metrics tạo từ các span được giữ không đại diện cho toàn bộ traffic. Với số liệu SLO, ưu tiên metrics được đo trực tiếp ở ứng dụng/gateway hoặc bảo đảm pipeline span metrics nhận dữ liệu đầy đủ theo thiết kế.

Từ panel có exemplar hoặc trace reference, người vận hành có thể mở trace mẫu. Liên kết nên giữ service, environment và thời gian để tìm đúng dữ liệu. Trace ID không nên trở thành label của metrics vì cardinality sẽ tăng rất lớn.

## 8. Dùng trace để tìm nguyên nhân sau khi alert kích hoạt

Khi alert báo p95 latency tăng:

1. Xác định service và operation bị ảnh hưởng.
2. So sánh latency theo phiên bản và environment.
3. Tìm trace chậm trong đúng khoảng thời gian.
4. Mở trace waterfall để xác định span chiếm thời gian lớn.
5. Kiểm tra downstream call, database, queue hoặc lock.
6. So sánh trace thành công và trace lỗi.
7. Đối chiếu log có cùng trace ID.

Khi alert báo error ratio tăng:

- Lọc trace có span status ERROR.
- Kiểm tra exception/event và status description.
- Xác định service đầu tiên phát sinh lỗi.
- Phân biệt lỗi gốc với lỗi lan truyền từ dependency.
- Kiểm tra retry có làm tăng latency hoặc tạo duplicate request không.

Trace giúp giải thích một request cụ thể. Metrics cho biết phạm vi và xu hướng tổng thể. Không dùng một trace bất thường để kết luận toàn bộ service đang lỗi.

## 9. Thiết kế cảnh báo cho Jaeger pipeline

Không phải cảnh báo nội bộ nào cũng cần paging. Phân loại theo tác động:

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Query service không phục vụ, storage mất khả năng ghi, trace ingestion bị gián đoạn diện rộng | Paging/on-call ngay |
| High | Exporter failures kéo dài, queue gần đầy, Kafka lag vượt outage budget | Điều tra khẩn cấp |
| Warning | CPU hoặc memory cao nhưng chưa ảnh hưởng request/queue | Theo dõi và xử lý theo giờ làm việc |
| Informational | Một lần retry hoặc rollout đã drain thành công | Ghi nhận, không paging |

Mức độ phải dựa trên SLO của nền tảng tracing và yêu cầu điều tra sự cố. Nếu mất trace có thể làm vi phạm yêu cầu audit hoặc incident response, mức độ ưu tiên có thể cao hơn một hệ thống chỉ dùng cho debug không bắt buộc.

### Cảnh báo mất dữ liệu

Một số điều kiện nên theo dõi:

- Refused/dropped spans tăng liên tục.
- Exporter send failures vượt ngưỡng.
- Queue utilization gần 100% hoặc enqueue failures xuất hiện.
- Consumer lag tăng nhanh và thời gian backlog vượt retention budget.
- Storage write errors hoặc disk full.
- Jaeger Pod restart/OOM liên tục.
- Query error rate hoặc latency tăng mạnh.

Không cảnh báo chỉ vì có một retry. Retry là cơ chế bình thường trong hệ thống phân tán; cảnh báo cần xem tỷ lệ, thời gian kéo dài và khả năng phục hồi.

## 10. Ví dụ PromQL cho triệu chứng ứng dụng

Các truy vấn dưới đây minh họa cách tính, không khẳng định tên metric có sẵn trong mọi hệ thống. Thay metric và label bằng dữ liệu thực tế từ application instrumentation hoặc span metrics.

Error ratio:

~~~promql
sum(rate(http_server_request_duration_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_request_duration_seconds_count[5m]))
~~~

Request rate:

~~~promql
sum by (service_name) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

p95 latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Khi dùng metric từ spanmetrics, tên counter, histogram và status label có thể khác. Kiểm tra unit, temporality, aggregation và label mapping. Nếu denominator bằng 0, biểu thức error ratio có thể trả NaN hoặc không có chuỗi; dashboard cần hiển thị trạng thái no traffic riêng.

## 11. Ví dụ PromQL cho sức khỏe exporter

Collector thường cung cấp metric về số lượng span gửi và lỗi export, nhưng tên metric phụ thuộc phiên bản. Dưới đây là dạng truy vấn khái quát; thay tên metric theo exposition thực tế:

~~~promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
~~~

Và tỷ lệ lỗi export:

~~~promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_exporter_sent_spans[5m]))
  +
  sum(rate(otelcol_exporter_send_failed_spans[5m])),
  1
)
~~~

Tên metric và cách đếm retry có thể thay đổi giữa Collector releases. Một số exporter có thể phát metric theo request thay vì span. Đọc HELP/TYPE, labels và unit trước khi dùng công thức. Nếu exporter queue đang retry, không cộng hoặc so sánh các counter khác semantics như thể chúng cùng đơn vị.

## 12. Multi-window và multi-burn-rate alerting

Một cửa sổ ngắn phát hiện sự cố nhanh nhưng dễ nhiễu; cửa sổ dài ổn định hơn nhưng có thể phát hiện muộn. Multi-window alert dùng nhiều cửa sổ để xác nhận cả tốc độ lỗi gần đây và xu hướng kéo dài.

Một thiết kế thường dùng:

- Cửa sổ ngắn để phát hiện burn rate rất cao.
- Cửa sổ dài hơn để xác nhận lỗi không chỉ là spike tức thời.
- Một điều kiện traffic floor để tránh báo động khi gần như không có request.
- Nhóm theo service và environment để không tạo hàng trăm alert riêng lẻ.

Không sao chép ngưỡng burn rate từ một tổ chức khác. Tính từ SLO, cửa sổ đánh giá, error budget và mức độ chấp nhận thời gian phát hiện của dịch vụ.

## 13. Alert phải có hành động rõ ràng

Một alert tốt cần giúp người trực biết:

- Triệu chứng nào đang xảy ra?
- Service, operation và environment nào bị ảnh hưởng?
- Bắt đầu từ khi nào và kéo dài bao lâu?
- Mức độ ảnh hưởng tới SLO hoặc error budget?
- Dashboard nào cung cấp thêm ngữ cảnh?
- Runbook nào hướng dẫn bước điều tra đầu tiên?
- Khi nào cần gọi nhóm phụ trách dependency hoặc nền tảng?

Ví dụ nội dung alert:

~~~text
Alert: CheckoutHighErrorRate
Service: checkout-api
Environment: production
Symptom: Error ratio vượt SLO threshold trong 5 phút
Impact: Checkout requests có nguy cơ thất bại
Links: Service dashboard | Jaeger search | Runbook
First action: So sánh trace lỗi với trace thành công trong cùng time window
~~~

Không đưa trace payload, user identifier hoặc dữ liệu nhạy cảm vào alert message. Dùng link có kiểm soát quyền truy cập để mở log và trace.

## 14. Grouping, deduplication và inhibition

Một lỗi ở database có thể khiến nhiều service cùng phát alert. Nếu mỗi service tạo một page riêng, on-call sẽ nhận nhiều thông báo trùng lặp. Alertmanager hoặc hệ thống quản lý alert có thể group theo cluster, environment, dependency hoặc incident fingerprint.

Nguyên tắc:

- Group các triệu chứng có chung nguyên nhân khả dĩ.
- Giữ thông tin service/operation bị ảnh hưởng trong danh sách chi tiết.
- Deduplicate alert lặp lại từ cùng sự cố.
- Dùng inhibition để giảm alert thứ cấp khi đã có alert nguyên nhân gốc.
- Không inhibit cảnh báo mất telemetry nếu nó che khuất khả năng điều tra.

Ví dụ, khi storage backend down, nhiều cảnh báo exporter failure có thể được gom dưới một incident storage. Tuy nhiên, alert về user-facing error rate vẫn cần hiển thị để cho biết tác động thực tế.

## 15. Tránh cảnh báo nhiễu

Các nguyên nhân phổ biến:

- Cửa sổ đánh giá quá ngắn.
- Không có traffic floor.
- Threshold không theo baseline hoặc SLO.
- Alert trên CPU/memory mà không có triệu chứng.
- Metric reset sau restart nhưng rule không dùng rate/increase phù hợp.
- Missing data bị hiểu nhầm là zero.
- Sampling hoặc scrape failure làm metric thiếu.
- Một deployment ngắn hạn tạo spike hợp lệ.

Phân biệt no data với zero. Nếu metrics backend không scrape được, biểu đồ có thể rỗng; điều đó không có nghĩa request rate bằng 0. Tạo alert riêng cho scrape target down hoặc telemetry pipeline unavailable.

Thử nghiệm alert với dữ liệu lịch sử và các tình huống giả lập trước khi paging. Theo dõi số lần alert không cần hành động và điều chỉnh rule theo feedback của on-call.

## 16. Liên kết dashboard với log và trace

Một dashboard tốt cung cấp đường đi tới dữ liệu chi tiết:

- Từ service panel tới log query với service và time range.
- Từ exemplar hoặc trace ID tới Jaeger trace.
- Từ exporter error panel tới Jaeger/Collector logs.
- Từ storage error panel tới dashboard backend.
- Từ alert tới runbook và incident record.

Giữ time range nhất quán khi chuyển giữa các công cụ. Nếu link chỉ truyền trace ID mà không có environment hoặc tenant, người dùng có thể mở nhầm instance. Không đặt credential trong URL.

## 17. Runbook cho các tình huống thường gặp

### Error rate ứng dụng tăng

1. Xác nhận tỷ lệ và số request bị ảnh hưởng.
2. Xem deployment annotation và thay đổi gần nhất.
3. Tìm trace lỗi theo service/time range.
4. Xác định span đầu tiên có status ERROR.
5. Kiểm tra dependency và log tương ứng.
6. Áp dụng rollback hoặc mitigation theo runbook của service.

### Latency p95/p99 tăng

1. Xác định operation và region bị ảnh hưởng.
2. So sánh p50 với p95/p99 để biết toàn bộ traffic chậm hay chỉ tail.
3. Mở trace chậm và xem span duration.
4. Kiểm tra database, queue, network và downstream calls.
5. Đối chiếu CPU, saturation và connection pool của service.

### Exporter failures hoặc queue tăng

1. Kiểm tra storage/Kafka availability.
2. Xem exporter logs và retry errors.
3. Kiểm tra queue capacity và tốc độ tăng backlog.
4. Ước lượng thời gian trước khi queue đầy hoặc retention hết.
5. Khôi phục backend hoặc giảm ingest có kiểm soát.
6. Xác minh trace mẫu được ghi và truy vấn lại sau phục hồi.

### Query API chậm

1. Xác nhận ảnh hưởng tới tất cả hay một loại query.
2. Kiểm tra time range, limit và cardinality của filter.
3. Kiểm tra storage latency và shard/partition health.
4. Kiểm tra Query service CPU/memory và concurrency.
5. Dùng trace mẫu để xác minh query path sau khi xử lý.

## 18. Kiểm tra chất lượng cảnh báo

Định kỳ đánh giá:

- Alert có phát hiện sự cố trước hoặc cùng lúc người dùng báo không?
- Có alert nào không dẫn tới hành động không?
- Có triệu chứng người dùng nào chưa được cảnh báo?
- Ngưỡng có còn phù hợp với traffic và SLO mới không?
- Runbook có dẫn tới đúng dashboard và dữ liệu không?
- Alert grouping có che mất một service bị ảnh hưởng không?
- Khi Jaeger mất telemetry, có cảnh báo độc lập để phát hiện không?

Sau mỗi incident, cập nhật SLI, ngưỡng, cửa sổ, dashboard và runbook dựa trên dữ liệu thực tế. Không tăng threshold chỉ để giảm số alert nếu điều đó làm bỏ sót tác động người dùng.

## 19. Checklist triển khai

Trước khi đưa dashboard và alert vào production:

- SLI/SLO được định nghĩa theo hành trình người dùng.
- RED metrics được đo từ nguồn có semantics rõ ràng.
- Application symptoms và Jaeger self-health có dashboard riêng.
- SPM được ghi chú rõ ảnh hưởng của sampling/filtering.
- Threshold gắn với SLO, baseline, traffic floor và duration.
- Latency dùng histogram/percentile phù hợp.
- No data được phân biệt với zero.
- Exporter failures, queue pressure, storage và Query có cảnh báo.
- Alert severity phản ánh tác động và thời gian phục hồi.
- Grouping/deduplication không che mất triệu chứng quan trọng.
- Mỗi alert có owner, dashboard, runbook và hành động đầu tiên.
- Link tới log/trace giữ đúng environment/tenant và không chứa credential.
- Rule đã được thử với dữ liệu lịch sử hoặc failure scenario.
- Có quy trình review sau incident và điều chỉnh ngưỡng.

## 20. Kết luận

Dashboard và cảnh báo nên bắt đầu từ triệu chứng ảnh hưởng người dùng: request lỗi, latency tăng, availability giảm hoặc chức năng không hoàn tất. SLI/SLO và error budget cung cấp cơ sở để chọn ngưỡng; traffic floor, cửa sổ đánh giá và grouping giúp giảm nhiễu. Dashboard sức khỏe Jaeger theo dõi khả năng nhận, xử lý, lưu và truy vấn trace để bảo đảm công cụ điều tra vẫn đáng tin cậy.

Với Jaeger v2, hãy giữ hai lớp quan sát riêng nhưng liên kết được: metrics ứng dụng cho biết mức độ ảnh hưởng, còn self-monitoring của Jaeger/Collector cho biết pipeline tracing có đang hoạt động không. Dùng SPM và trace để drill down, xác minh metric names theo đúng release, và gắn mỗi cảnh báo với dashboard cùng runbook cụ thể. Như vậy, on-call có thể ưu tiên đúng sự cố và đi từ triệu chứng tới nguyên nhân với ít thao tác hơn.
