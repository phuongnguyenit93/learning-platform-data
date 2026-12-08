# Theo dõi span được receiver nhận, từ chối và được exporter gửi

Trong Jaeger v2, trace đi qua một pipeline dựa trên OpenTelemetry Collector: receiver tiếp nhận OTLP, processor xử lý span, exporter chuyển dữ liệu tới thành phần kế tiếp hoặc storage. Muốn biết pipeline có đang vận hành tốt hay không, cần theo dõi số span receiver chấp nhận, số span bị từ chối và số span exporter gửi thành công hoặc thất bại. Ba nhóm số liệu này giúp khoanh vùng chặng đầu tiên có bất thường khi trace không xuất hiện trong Jaeger.

Các bộ đếm receiver và exporter thường là cumulative counters. Vì vậy, cần quan sát tốc độ tăng theo thời gian, không chỉ nhìn giá trị tổng. Receiver accepted tăng cho biết dữ liệu đã qua ranh giới tiếp nhận của receiver; nó không chứng minh trace đã được ghi bền vững vào storage. Exporter sent tăng cho biết exporter đã gửi thành công tới đích mà nó giao tiếp; nếu đích là một Collector hoặc Jaeger receiver trung gian, đây vẫn chưa phải bằng chứng backend cuối cùng đã lưu trace.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung hướng dẫn đọc internal telemetry của Jaeger v2/Collector, phân biệt accepted, refused, dropped, sent và send_failed, xây dashboard Prometheus/Grafana, viết PromQL để so sánh các chặng, đặt cảnh báo và thực hiện runbook khi dữ liệu truy vết bị gián đoạn.

## 1. Vị trí receiver và exporter trong pipeline

Receiver là điểm vào của một pipeline. Với tracing, receiver thường nhận OTLP/gRPC hoặc OTLP/HTTP từ SDK, agent hay Collector upstream. Sau khi nhận, receiver chuyển telemetry vào traces pipeline.

Exporter là điểm ra của pipeline. Nó có thể gửi span tới Jaeger storage exporter, OTLP endpoint khác, Kafka hoặc backend được cấu hình. Một deployment có thể có nhiều receiver, processor và exporter; cần hiểu rõ từng pipeline thay vì cộng tất cả số liệu thành một con số duy nhất.

~~~mermaid
flowchart LR
    A["OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Receiver accepted / refused"]
    C --> D["Processors"]
    D --> E["Exporter queue / retry"]
    E --> F["Exporter sent / send_failed"]
    F --> G["Jaeger v2 storage path"]
    G --> H[("Trace storage")]
    H --> I["Jaeger Query"]
~~~

Các điểm đo chính:

| Điểm đo | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Receiver accepted spans | Receiver đã chấp nhận số span theo semantics của component | Dữ liệu có tới được receiver không? |
| Receiver refused spans | Receiver từ chối hoặc không tiếp nhận được số span | Receiver có quá tải hoặc gặp lỗi không? |
| Processor accepted/refused/dropped | Processor nhận, từ chối hoặc loại span theo component semantics | Span có bị loại trong pipeline không? |
| Exporter sent spans | Exporter đã gửi thành công số span tới đích kế tiếp | Pipeline có chuyển dữ liệu ra ngoài được không? |
| Exporter send_failed spans | Số span thuộc các lần export thất bại | Đích export có lỗi hoặc quá tải không? |
| Exporter enqueue_failed spans | Dữ liệu không enqueue được vào sending queue, nếu exporter cung cấp metric này | Queue có đầy hoặc không ghi được dữ liệu không? |
| Storage write evidence | Kết quả ghi ở backend lưu trữ | Trace có thực sự tới storage không? |
| Query result | Trace có truy vấn được qua Jaeger Query không? | Người dùng có thể điều tra trace không? |

Tên và tính sẵn có của metric phụ thuộc Jaeger v2 release, Collector distribution, component và telemetry configuration. Hãy xác nhận metric endpoint thực tế trước khi dựng dashboard. Không phải mọi exporter đều cung cấp cùng một tập metrics.

## 2. Receiver accepted spans

Receiver accepted spans là bộ đếm số span receiver đã chấp nhận để chuyển vào pipeline theo semantics của receiver/component. Với OTLP receiver, đây là tín hiệu quan trọng để xác nhận request telemetry đã tới đúng tiến trình và được receiver tiếp nhận.

Trong nhiều bản OpenTelemetry Collector, metric thường gặp có tên:

~~~text
otelcol_receiver_accepted_spans
~~~

Metric có thể mang các labels như receiver, transport hoặc data_type tùy version và cấu hình. Khi dùng Prometheus, counter có thể được biểu diễn với hậu tố _total tùy exporter và naming convention. Hãy xem /metrics hoặc metric catalog của binary đang chạy để dùng đúng tên.

### 2.1. Accepted tăng có nghĩa gì?

Nếu receiver accepted spans tăng đều khi ứng dụng tạo trace, đó là dấu hiệu dữ liệu đã tới receiver. Nhưng cần hiểu giới hạn của tín hiệu:

- Receiver có thể chấp nhận batch rồi chuyển sang processor.
- Processor phía sau vẫn có thể filter hoặc drop span.
- Exporter có thể enqueue nhưng gửi thất bại.
- Exporter có thể gửi tới một Collector/Jaeger receiver khác, chưa phải storage cuối.
- Storage exporter/backend có thể gặp lỗi sau đó.

Do đó, không dùng receiver accepted làm chỉ số duy nhất để khẳng định trace đã lưu thành công.

### 2.2. Phân tích tốc độ accepted

Dùng hàm rate để xem tốc độ span được receiver chấp nhận trong một cửa sổ thời gian:

~~~promql
sum by (receiver, transport) (
  rate(otelcol_receiver_accepted_spans[5m])
)
~~~

Nếu labels không tồn tại trong phiên bản đang chạy, bỏ chúng khỏi by. Nếu có nhiều pipeline hoặc receiver, giữ chiều phân biệt phù hợp để tránh cộng nhầm dữ liệu từ các nguồn khác nhau.

Dùng increase để xem tổng số span trong khoảng thời gian:

~~~promql
sum by (receiver) (
  increase(otelcol_receiver_accepted_spans[15m])
)
~~~

rate phù hợp cho dashboard tốc độ hiện tại; increase hữu ích khi so sánh tổng lượng span trong một khoảng sự cố.

### 2.3. Accepted bằng 0

Accepted bằng 0 không luôn là lỗi. Có thể ứng dụng không phát trace trong khoảng đó, sampling không chọn trace, traffic giảm hoặc scrape target không hoạt động.

Kiểm tra theo thứ tự:

1. Ứng dụng có request hoặc operation tạo span không?
2. SDK có chọn trace để export theo sampling policy không?
3. SDK exporter có kết nối tới endpoint không?
4. Receiver có đang chạy và được scrape đúng không?
5. Service/port/NetworkPolicy có cho phép traffic không?
6. Metric có bị đổi tên hoặc label sau khi nâng Collector/Jaeger không?

So sánh với request rate của ứng dụng và SDK exporter diagnostics trước khi kết luận receiver hỏng.

## 3. Receiver refused spans

Receiver refused spans biểu thị số span receiver không chấp nhận theo semantics của component. Metric thường gặp trong OpenTelemetry Collector là:

~~~text
otelcol_receiver_refused_spans
~~~

Một số nguyên nhân:

- Receiver quá tải hoặc không đủ tài nguyên.
- Payload không hợp lệ hoặc vượt giới hạn.
- Protocol, authentication hoặc TLS không phù hợp.
- Request bị từ chối do giới hạn của receiver.
- Process đang shutdown hoặc chưa sẵn sàng.
- Lỗi decode hoặc validation.
- Thành phần nhận không thể chuyển dữ liệu vào pipeline.

Cần xem receiver logs và status code ở phía client để xác định nguyên nhân cụ thể. Refused spans không nhất thiết đồng nghĩa receiver đã nhận rồi chủ động drop; ý nghĩa chính xác phụ thuộc receiver implementation.

### 3.1. Tốc độ refused

~~~promql
sum by (receiver, transport) (
  rate(otelcol_receiver_refused_spans[5m])
)
~~~

Nếu metric không có label transport, dùng label hiện có hoặc chỉ tổng hợp theo receiver.

### 3.2. Tỷ lệ refused trên tổng tiếp nhận

Một tỷ lệ hữu ích là refused chia cho accepted cộng refused:

~~~promql
100 *
sum(rate(otelcol_receiver_refused_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_receiver_accepted_spans[5m]))
  +
  sum(rate(otelcol_receiver_refused_spans[5m])),
  1e-9
)
~~~

Đây là tỷ lệ refused trong tổng span được receiver báo cáo ở hai counter này, không phải tỷ lệ mất trace end-to-end. Nếu receiver không cung cấp refused metric hoặc semantics không tương thích, không dùng công thức này như một SLI chính thức.

Cần tránh chia cho 0 khi hệ thống không có traffic. Có thể chỉ hiển thị tỷ lệ khi tổng accepted + refused vượt một ngưỡng tối thiểu.

### 3.3. Refused tăng đột ngột

Khi refused tăng:

- Kiểm tra receiver error logs.
- Kiểm tra CPU, memory, GC và throttling.
- Kiểm tra request size, gRPC max message size và HTTP body limit.
- Kiểm tra TLS/authentication failures.
- Kiểm tra số kết nối đồng thời và network reset.
- Kiểm tra restart/OOMKill và pod readiness.
- So sánh accepted rate với refused rate.

Nếu receiver đang từ chối do quá tải, tăng replica có thể hữu ích với receiver stateless. Nhưng trước khi scale, kiểm tra backend và processor có đủ throughput hay không. Nếu chặng sau đã nghẽn, scale receiver có thể đẩy backlog lớn hơn vào exporter/storage.

## 4. Exporter sent spans

Exporter sent spans là số span exporter gửi thành công tới đích của exporter. Trong Collector, metric thường gặp là:

~~~text
otelcol_exporter_sent_spans
~~~

Exporter có thể gửi tới Jaeger v2, Collector gateway, Kafka hoặc storage component. Đích cụ thể phụ thuộc cấu hình pipeline. Vì vậy, phải đọc exporter name và pipeline để hiểu sent có nghĩa là gửi tới đâu.

### 4.1. Sent không phải lúc nào cũng là stored

Ví dụ một kiến trúc có Collector gateway gửi OTLP tới Jaeger v2:

~~~text
SDK -> Collector A -> OTLP exporter -> Jaeger v2 receiver -> storage exporter -> backend
~~~

Metric sent của Collector A chỉ xác nhận export thành công tới Jaeger receiver. Nó không chứng minh Jaeger storage exporter đã ghi trace vào backend. Cần theo dõi exporter/storage metrics ở Jaeger v2 và backend write evidence riêng.

Nếu exporter gửi trực tiếp tới storage, success vẫn chỉ có ý nghĩa theo acknowledgement của storage client. Hãy hiểu semantics của exporter và backend trước khi dùng metric làm bằng chứng durability.

### 4.2. Tốc độ sent

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_sent_spans[5m])
)
~~~

Giữ label pipeline hoặc destination nếu metric có để phân biệt nhiều đường export. Tránh cộng exporter của trace, metrics và logs vào cùng một biểu đồ spans.

### 4.3. So sánh accepted và sent

Một so sánh đơn giản:

~~~promql
sum(rate(otelcol_receiver_accepted_spans[5m]))
-
sum(rate(otelcol_exporter_sent_spans[5m]))
~~~

Không diễn giải chênh lệch này ngay lập tức là mất dữ liệu. Hai metric có thể thuộc receiver/exporter khác pipeline, khác instance hoặc khác thời điểm; processor có thể drop/filter, tail sampling có thể giữ/bỏ trace, exporter có thể batch và retry, và nhiều receiver có thể fan-out sang nhiều exporter.

Chỉ so sánh khi đã xác định cùng pipeline, cùng data type, cùng phạm vi instance và hiểu processor semantics. Nếu một pipeline có nhiều nhánh exporter, tổng sent có thể lớn hơn accepted do một span được gửi tới nhiều đích.

## 5. Exporter send_failed spans và enqueue failures

Metric thường gặp:

~~~text
otelcol_exporter_send_failed_spans
otelcol_exporter_enqueue_failed_spans
~~~

send_failed thường phản ánh số span thuộc các lần export không thành công. enqueue_failed phản ánh việc không enqueue được dữ liệu vào sending queue nếu exporter có queue. Ý nghĩa chính xác, metric availability và retry behavior tùy exporter/version.

### 5.1. Send failure rate

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
~~~

Theo dõi cả số tuyệt đối và tỷ lệ. Một vài failure có thể là transient và được retry thành công; failure kéo dài cùng queue growth là dấu hiệu nghiêm trọng hơn.

### 5.2. Enqueue failure

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_enqueue_failed_spans[5m])
)
~~~

Nếu metric tăng, kiểm tra queue capacity, queue storage, disk, memory và exporter state. Với persistent queue, kiểm tra PVC, filesystem và quyền ghi. Với in-memory queue, process restart có thể làm mất dữ liệu đang chờ.

### 5.3. Sent và failed cùng tăng

Sent và failed có thể cùng tăng trong cùng cửa sổ. Điều đó không mâu thuẫn: một phần batch gửi thành công, một phần thất bại. Cần xem failure rate, queue size, retry và backend errors thay vì yêu cầu failed phải bằng 0 trong mọi thời điểm.

### 5.4. Retry có thể làm số lần gửi khác số span duy nhất

Exporter có thể retry một batch sau lỗi tạm thời. Counter của exporter được định nghĩa theo component và có thể phản ánh span trong các lần gửi thành công/thất bại, không nên dùng một mình để suy ra số trace duy nhất. Nếu cần đối chiếu dữ liệu, dùng TraceId test đã biết và query storage.

## 6. Processor metrics: tìm chênh lệch giữa receiver và exporter

Receiver accepted và exporter sent không nhất thiết bằng nhau. Processor có thể:

- Filter span theo service, attribute hoặc điều kiện.
- Tail sample trace.
- Enrich hoặc transform attributes.
- Drop dữ liệu khi memory limiter kích hoạt.
- Chuyển đổi hoặc phân nhánh pipeline.

Một số Collector version có processor metrics như accepted, refused hoặc dropped spans. Tên metric và semantics phụ thuộc processor. Kiểm tra metric catalog của binary đang chạy thay vì giả định tất cả processor đều phát cùng bộ metrics.

### 6.1. Phân biệt drop có chủ đích và drop ngoài ý muốn

Ví dụ tail sampling loại trace không khớp policy. Số span exporter gửi thấp hơn receiver accepted là điều có thể dự đoán. Nhưng nếu memory limiter từ chối dữ liệu do bộ nhớ cao, đó là dấu hiệu pipeline không đáp ứng capacity.

Với từng processor, ghi lại:

- Policy hoặc điều kiện xử lý.
- Số span nhận vào.
- Số span giữ lại.
- Số span bị loại hoặc từ chối nếu metric có.
- Lý do drop.
- Owner của policy.

Không bật sampling/filter mà không có dashboard thể hiện số liệu đầu vào và đầu ra tương ứng.

### 6.2. Tail sampling và đơn vị đếm

Tail sampling quyết định theo trace, trong khi các metrics receiver/exporter thường đếm span. Một trace có thể gồm nhiều span. Vì vậy, không so sánh số trace được giữ với số span được gửi rồi kết luận có mất dữ liệu.

Khi đánh giá tail sampling, theo dõi decision metrics của processor nếu có, và dùng workload test biết số trace cùng số span trên mỗi trace. Xác nhận mọi span của một trace được định tuyến tới đúng sampler instance.

## 7. Internal telemetry của Jaeger v2 và Collector

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Internal telemetry của tiến trình có thể cung cấp metrics cho receiver, processor, exporter và runtime. Cách bật endpoint và bộ metric có thể thay đổi theo release/distribution.

Cần xác minh:

1. Jaeger v2 binary đang dùng có expose internal metrics không.
2. Telemetry metrics endpoint bind trên địa chỉ/port nào.
3. Metrics level có đủ chi tiết cho receiver/exporter spans không.
4. Prometheus có scrape đúng pod và port không.
5. Metric names và labels thực tế là gì.
6. Có nhiều pipeline/receiver/exporter cần phân biệt không.
7. Endpoint có được bảo vệ khỏi truy cập không cần thiết không.

### 7.1. Cấu hình metrics endpoint

Cấu hình internal telemetry là một phần của service telemetry trong Collector-based config. Schema cụ thể phụ thuộc version. Một số release dùng cấu hình metrics address/level kiểu cũ; release khác có thể dùng readers và pull exporter. Hãy dùng ví dụ từ tài liệu Jaeger v2/Collector đúng release.

Không sao chép block service.telemetry.metrics từ một version khác mà chưa kiểm tra parser. Nếu config sai, Jaeger có thể không khởi động hoặc metrics endpoint không được tạo.

### 7.2. Expose endpoint có kiểm soát

Metrics endpoint thường chỉ cần được Prometheus hoặc monitoring agent nội bộ truy cập. Dùng ClusterIP hoặc pod monitor/service monitor theo nền tảng. Không expose endpoint nội bộ ra Internet.

Giới hạn NetworkPolicy theo namespace/monitoring identity. Metrics không chứa trace payload đầy đủ nhưng có thể tiết lộ tên service, topology, traffic và lỗi vận hành.

### 7.3. Prometheus scrape

Tùy môi trường, có thể dùng ServiceMonitor, PodMonitor hoặc scrape config tĩnh. Kiểm tra:

- Label selector khớp service/pod.
- Port name khớp Service.
- Path đúng.
- Scrape interval phù hợp.
- Target trạng thái UP.
- Không scrape trùng cùng endpoint qua nhiều job.
- Relabeling không xóa label phân biệt receiver/exporter.

Nếu target DOWN, metric không có sample mới. Một dashboard không có dữ liệu có thể là lỗi scrape chứ không phải receiver ngừng nhận span.

## 8. Đọc metric names và labels đúng cách

Các tên dưới đây là những metric thường gặp trong Collector telemetry; chúng cần được xác nhận trên binary đang chạy:

| Metric thường gặp | Loại | Diễn giải |
|---|---|---|
| otelcol_receiver_accepted_spans | Counter | Span receiver chấp nhận |
| otelcol_receiver_refused_spans | Counter | Span receiver từ chối |
| otelcol_processor_accepted_spans | Counter | Span processor chấp nhận, nếu component phát |
| otelcol_processor_refused_spans | Counter | Span processor từ chối, nếu component phát |
| otelcol_processor_dropped_spans | Counter | Span processor loại, nếu component phát |
| otelcol_exporter_sent_spans | Counter | Span exporter gửi thành công |
| otelcol_exporter_send_failed_spans | Counter | Span export thất bại |
| otelcol_exporter_enqueue_failed_spans | Counter | Span enqueue thất bại, nếu queue/component phát |
| otelcol_exporter_queue_size | Gauge | Số request hoặc phần tử trong queue theo implementation |
| otelcol_exporter_queue_capacity | Gauge | Capacity của queue theo implementation |

Metric queue có thể đếm requests/batches thay vì spans. Không lấy queue_size chia cho accepted_spans để suy ra số span đang chờ nếu đơn vị khác nhau.

Labels có thể gồm receiver, exporter, processor, pipeline, transport, data_type hoặc các dimension khác. Tên label cũng có thể thay đổi. Mở endpoint /metrics và kiểm tra series thực tế.

### 8.1. Counter và gauge

Counter chỉ tăng trong vòng đời process, có thể reset khi process restart. Dùng rate() hoặc increase() để phân tích tốc độ và tổng trong khoảng.

Gauge thể hiện trạng thái tại thời điểm scrape, ví dụ queue size hoặc memory usage. Dùng gauge trực tiếp hoặc avg_over_time/max_over_time khi cần tổng hợp.

Không áp dụng rate() lên gauge. Không cộng counter của nhiều pod rồi dùng giá trị tuyệt đối để so sánh giữa các lần restart mà không tính reset.

### 8.2. Label cardinality

Không thêm TraceId, SpanId, request ID hoặc user ID làm label cho internal metrics. Các giá trị gần như duy nhất sẽ tạo cardinality rất cao. Dùng labels ổn định như receiver/exporter/pipeline và đưa ID cụ thể vào log hoặc trace test có kiểm soát.

## 9. PromQL cho dashboard receiver và exporter

Các truy vấn dưới đây là mẫu. Thay metric names và labels theo endpoint thực tế.

### 9.1. Receiver accepted spans/second

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_accepted_spans[5m])
)
~~~

Dùng để quan sát ingest rate theo receiver. Nếu có nhiều transport, có thể thêm transport vào grouping khi label tồn tại.

### 9.2. Receiver refused spans/second

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_refused_spans[5m])
)
~~~

Đặt cùng panel hoặc panel cạnh accepted để nhận ra lúc refused tăng trong khi accepted giảm.

### 9.3. Exporter sent spans/second

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_sent_spans[5m])
)
~~~

Nếu có nhiều pipeline, group theo pipeline và exporter để xác định đường gửi cụ thể.

### 9.4. Exporter send failures/second

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
~~~

Một đợt failure ngắn có thể được retry thành công. Kết hợp với queue growth và backend logs để đánh giá mức độ ảnh hưởng.

### 9.5. Tổng accepted và refused trong 15 phút

~~~promql
sum(increase(otelcol_receiver_accepted_spans[15m]))
sum(increase(otelcol_receiver_refused_spans[15m]))
~~~

Dùng để lập báo cáo trong incident window. Nếu có nhiều receiver, group theo receiver để tránh che giấu một receiver lỗi giữa nhiều receiver khỏe.

### 9.6. Refused ratio

~~~promql
100 *
sum(rate(otelcol_receiver_refused_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_receiver_accepted_spans[5m]))
  +
  sum(rate(otelcol_receiver_refused_spans[5m])),
  1e-9
)
~~~

Chỉ dùng khi accepted/refused cùng phạm vi, cùng đơn vị và semantics. Nếu metric không có sample, xử lý no-data rõ ràng thay vì hiển thị 0% như thể đã xác minh thành công.

### 9.7. Exporter failure ratio

~~~promql
100 *
sum(rate(otelcol_exporter_send_failed_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_exporter_sent_spans[5m]))
  +
  sum(rate(otelcol_exporter_send_failed_spans[5m])),
  1e-9
)
~~~

Tỷ lệ này là tỷ lệ giữa counter send success/failure được exporter báo cáo, không phải tỷ lệ trace mất cuối cùng. Một số component có semantics retry hoặc batch khác nhau; xác minh trước khi dùng làm SLI.

### 9.8. Queue utilization

Nếu queue size và capacity cùng đơn vị:

~~~promql
100 *
max by (exporter) (otelcol_exporter_queue_size)
/
clamp_min(max by (exporter) (otelcol_exporter_queue_capacity), 1)
~~~

Không dùng query này nếu queue_size và capacity không cùng đơn vị hoặc metric không tồn tại. Với persistent queue, theo dõi thêm volume usage và storage errors.

### 9.9. Kiểm tra target scrape

~~~promql
up{job=~".*jaeger.*|.*otel.*"}
~~~

Điều chỉnh job selector theo Prometheus labels. Nếu up bằng 0 hoặc series biến mất, xử lý scrape configuration trước khi kết luận receiver không nhận telemetry.

## 10. Thiết kế dashboard Grafana

Dashboard nên trả lời câu hỏi vận hành theo trình tự pipeline, không chỉ hiển thị một counter tổng.

Một layout tham khảo:

| Panel | Nội dung | Mục đích |
|---|---|---|
| Ingest rate | Receiver accepted spans/s | Tốc độ dữ liệu vào |
| Receiver refusal | Refused spans/s và refused ratio | Phát hiện receiver từ chối |
| Processor outcomes | Accepted/refused/dropped theo processor | Tìm điểm drop trong pipeline |
| Export throughput | Exporter sent spans/s | Tốc độ chuyển dữ liệu ra |
| Export failures | Send failed và enqueue failed | Phát hiện lỗi đích hoặc queue |
| Queue pressure | Queue size/capacity | Phát hiện backlog |
| Process health | CPU, memory, restarts, GC | Phát hiện thiếu tài nguyên |
| Storage health | Write errors, disk, shard status | Xác minh backend |
| Query health | Query errors và latency | Xác minh trace có thể điều tra |

### 10.1. Biến dashboard

Có thể tạo variables cho:

- cluster.
- namespace.
- pod.
- receiver.
- exporter.
- pipeline.
- transport.

Giữ variable dựa trên label ổn định. Không tạo variable TraceId hoặc user ID cho dashboard tổng quan.

### 10.2. Đồng bộ thời gian

Khi điều tra một trace cụ thể, đặt cùng time range cho dashboard receiver, exporter, Jaeger và storage. Chú ý scrape interval và rate window: cửa sổ quá ngắn có thể nhiễu hoặc không đủ sample; cửa sổ quá dài che giấu spike.

### 10.3. Annotation sự kiện

Đánh dấu các sự kiện:

- Deployment/Helm upgrade.
- Collector/Jaeger restart.
- Sampling policy change.
- Storage maintenance.
- NetworkPolicy hoặc certificate rotation.
- Backend disk watermark.
- Scaling và node drain.

Annotation giúp đối chiếu metric spike với thay đổi hệ thống.

## 11. Cảnh báo vận hành

Cảnh báo cần dựa trên triệu chứng có ý nghĩa và thời gian kéo dài phù hợp. Tránh alert cho mọi spike ngắn hoặc khi hệ thống không có traffic.

Ví dụ cảnh báo refused rate:

~~~yaml
groups:
  - name: tracing-pipeline
    rules:
      - alert: OTelReceiverRefusingSpans
        expr: |
          sum(rate(otelcol_receiver_refused_spans[5m])) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Receiver is refusing trace spans"
          description: "Inspect receiver logs, resource pressure and OTLP transport."
~~~

Đây là rule minh họa. Trong production, điều chỉnh ngưỡng, group theo cluster/receiver và xử lý no-data. Nếu một receiver chủ động refuse trong test hoặc policy, cần silence/label phù hợp để không tạo alert giả.

Ví dụ exporter send failure:

~~~yaml
- alert: OTelExporterSendFailures
  expr: |
    sum(rate(otelcol_exporter_send_failed_spans[5m])) > 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Trace exporter sends are failing"
    description: "Check exporter queue, retry behavior and downstream health."
~~~

Kết hợp với queue utilization cao hoặc enqueue failures để nâng mức cảnh báo. Một vài send failure được retry có thể không gây mất dữ liệu; failure kéo dài cùng backlog tăng là tình huống nghiêm trọng hơn.

### 11.1. Alert cho ingest bất thường

Accepted rate giảm có thể là sự cố hoặc thay đổi traffic. So sánh với request rate hoặc baseline cùng khung giờ. Không đặt alert accepted bằng 0 trên service vốn không có traffic liên tục.

### 11.2. Alert cho exporter throughput gap

Có thể cảnh báo khi receiver accepted cao nhưng exporter sent thấp trong cùng pipeline. Tuy nhiên, phải tính processor drops, sampling và fan-out. Nếu không có metrics processor, điều kiện này chỉ là tín hiệu cần điều tra, không chứng minh dữ liệu bị mất.

## 12. Chẩn đoán theo mẫu triệu chứng

### 12.1. Accepted bằng 0, refused bằng 0

Khả năng:

- Không có traffic hoặc không có span được sampled.
- SDK endpoint sai nên request chưa tới receiver.
- Receiver không được scrape.
- Metrics endpoint thay đổi hoặc scrape target DOWN.
- Service/NetworkPolicy chặn traffic.

Hướng xử lý: kiểm tra app request rate, SDK export logs, endpoint connectivity, receiver startup logs và Prometheus up.

### 12.2. Accepted tăng, refused cũng tăng

Khả năng receiver đang nhận một phần traffic nhưng từ chối phần còn lại do quá tải, payload hoặc request errors.

Hướng xử lý: xem refused ratio theo receiver/transport, CPU/memory, request size, receiver logs và client retry. Xác định lỗi xảy ra với một protocol hay mọi protocol.

### 12.3. Accepted tăng nhưng exporter sent không tăng

Khả năng:

- Processor đang filter/sample span.
- Exporter chưa được nối trong pipeline.
- Exporter queue bị nghẽn.
- Exporter gửi lỗi hoặc chưa có scrape metric.
- Metrics thuộc receiver và exporter khác pipeline.
- Collector/Jaeger đang buffer dữ liệu.

Hướng xử lý: kiểm tra pipeline config, processor metrics/logs, exporter queue, send failures và labels. Xác nhận cùng một instance/pipeline trước khi so sánh.

### 12.4. Exporter send_failed tăng, queue tăng

Đây thường là dấu hiệu downstream không theo kịp hoặc không khả dụng. Kiểm tra network, TLS/auth, destination health, backend write rejection và queue storage. Ước lượng thời gian queue có thể đầy theo tốc độ enqueue và drain.

### 12.5. Exporter sent tăng nhưng Jaeger không tìm thấy trace

Exporter có thể gửi thành công tới một receiver trung gian, không phải storage cuối. Hoặc Query service có filter/time range sai, retention đã hết hạn, hay Jaeger storage exporter gặp lỗi riêng.

Hướng xử lý: xác định đích exporter, kiểm tra Jaeger receiver accepted, Jaeger storage exporter/backend write, rồi kiểm tra Query path.

### 12.6. Metrics biến mất sau nâng cấp

Có thể internal telemetry config, metric names, labels, scrape port hoặc endpoint đã thay đổi. Kiểm tra release notes và /metrics thực tế. Cập nhật dashboard/alerts theo metric catalog mới; không tạo recording rule để che giấu sự thay đổi chưa được hiểu.

## 13. Runbook điều tra một khoảng thời gian mất trace

Khi nhận báo cáo “trace không xuất hiện”, thực hiện:

1. Ghi service, thời gian UTC, TraceId nếu có và request correlation ID an toàn.
2. Xác nhận ứng dụng đã tạo span và span đã kết thúc.
3. Xem SDK sampling decision và exporter logs.
4. Kiểm tra receiver accepted/refused tại Collector hoặc Jaeger.
5. Kiểm tra processor drops, memory limiter và tail sampling decisions.
6. Kiểm tra exporter sent/send_failed/enqueue_failed.
7. Kiểm tra queue size, retry và pod restarts.
8. Kiểm tra Jaeger v2 receiver và storage exporter.
9. Kiểm tra backend write failures, shard health và disk.
10. Kiểm tra Jaeger Query với đúng time range/service/filter.
11. Xác định chặng đầu tiên có chênh lệch không giải thích được.
12. Ghi nhận impact, thời gian bắt đầu/kết thúc và hành động khắc phục.

Nếu không có TraceId, dùng một workload canary có trace ID đã biết và đối chiếu từng chặng. Không gửi request production chứa dữ liệu nhạy cảm chỉ để thử.

## 14. Thực hành: xác minh receiver và exporter bằng trace canary

Mục tiêu là chứng minh một trace test đi qua receiver, pipeline và exporter theo đúng kỳ vọng.

### Bước 1: Chuẩn bị canary

Dùng một service test phát trace với service.name cố định, operation dễ nhận biết và TraceId được ghi lại từ test harness. Ghi số span dự kiến trong trace. Không dùng user data thật.

### Bước 2: Ghi baseline metrics

Trước khi gửi, ghi giá trị counter receiver accepted/refused và exporter sent/send_failed. Xác nhận Prometheus scrape target UP và metric labels tương ứng.

### Bước 3: Gửi workload

Gửi một lượng nhỏ trace qua OTLP. Đợi đủ scrape interval và batch/export delay. Không giả định metric tăng ngay lập tức khi request vừa hoàn thành.

### Bước 4: Đối chiếu receiver

Tính increase của accepted/refused trong khoảng test. Xác nhận receiver accepted tăng phù hợp và refused không tăng ngoài dự kiến. Nếu sampling ở SDK, so sánh với số span được chọn để export, không so với số request thô.

### Bước 5: Đối chiếu processor

Kiểm tra filter/tail sampling và processor metrics. Ghi rõ số span được giữ hoặc loại theo policy. Một chênh lệch có giải thích được không phải lỗi.

### Bước 6: Đối chiếu exporter

Kiểm tra sent, send_failed, enqueue_failed và queue. Xác nhận exporter gửi tới đích dự kiến và backlog được drain.

### Bước 7: Kiểm tra Jaeger và storage

Tìm TraceId trong Jaeger Query/UI. Nếu exporter sent tăng nhưng trace chưa có, kiểm tra Jaeger receiver, storage exporter và backend logs. Ghi lại ranh giới cuối cùng đã xác nhận.

### Bước 8: Kiểm tra sau restart nếu cần

Trong staging, tạo backlog nhỏ rồi restart component theo kịch bản kiểm thử. Xác nhận behavior của in-memory/persistent queue và ghi lại span nào được giữ/mất. Không thực hiện fault injection trên production nếu chưa có change plan.

### Bước 9: Lưu kết quả

Ghi accepted, refused, processor outcomes, sent, failed, queue high-water mark, TraceId và kết quả query. Lưu cùng Jaeger/Collector versions để có thể so sánh sau upgrade.

## 15. Những sai lầm khi đọc receiver/exporter metrics

- Coi receiver accepted là bằng chứng storage đã ghi.
- Coi exporter sent là bằng chứng Jaeger UI chắc chắn tìm thấy trace.
- So sánh receiver và exporter khác pipeline hoặc khác instance.
- Cộng metrics của nhiều exporter fan-out rồi so với một receiver.
- So sánh trace count với span count.
- Dùng giá trị counter tuyệt đối thay cho rate/increase.
- Quên counter reset sau pod restart.
- Coi refused bằng 0 là hệ thống khỏe khi target scrape DOWN.
- Coi send_failed tăng luôn đồng nghĩa dữ liệu mất vĩnh viễn dù retry còn hoạt động.
- Dùng queue size như số span khi queue thực tế đếm request/batch.
- Giả định mọi Collector/Jaeger release có cùng metric names và labels.
- Dùng TraceId hoặc user ID làm metric labels.
- Đặt alert accepted=0 mà không xét traffic và sampling.
- Không kiểm tra processor drops hoặc tail sampling.
- Không xác minh query path và retention sau khi exporter gửi thành công.

## 16. Nguyên tắc vận hành

- Theo dõi receiver accepted và refused riêng biệt.
- Theo dõi exporter sent, send_failed và enqueue_failed nếu component cung cấp.
- Theo dõi processor outcomes và tail sampling decisions.
- Phân biệt counter với gauge và dùng rate/increase đúng cách.
- Giữ labels receiver/exporter/pipeline để xác định đúng đường dữ liệu.
- So sánh metrics chỉ khi cùng pipeline, instance scope và đơn vị.
- Không coi receiver acceptance hoặc exporter success là durable storage acknowledgement.
- Theo dõi queue, retry, memory, restart và backend health.
- Xác minh metric names/labels trên đúng Jaeger v2 release.
- Scrape internal telemetry trong mạng monitoring được kiểm soát.
- Dùng TraceId canary để kiểm tra end-to-end.
- Kết hợp metrics, logs, storage evidence và Query API.
- Đặt alert có traffic context và no-data handling.
- Ghi lại sampling/filter policy để giải thích chênh lệch accepted/sent.
- Chạy runbook khi có dấu hiệu refused, failed hoặc throughput gap.

## 17. Checklist hoàn thành

- [ ] Hiểu receiver và exporter trong Jaeger v2/Collector pipeline.
- [ ] Phân biệt accepted, refused, dropped, sent và send_failed.
- [ ] Xác định receiver/exporter names và pipeline thực tế.
- [ ] Xác minh internal telemetry endpoint và scrape target.
- [ ] Xác nhận metric names/labels trên binary đang chạy.
- [ ] Theo dõi receiver accepted spans/s bằng rate.
- [ ] Theo dõi receiver refused spans/s và refused ratio.
- [ ] Theo dõi processor accepted/refused/dropped nếu có.
- [ ] Theo dõi exporter sent spans/s.
- [ ] Theo dõi exporter send_failed và enqueue_failed nếu có.
- [ ] Theo dõi queue size/capacity với đúng đơn vị.
- [ ] Phân biệt counter reset với traffic giảm.
- [ ] So sánh metrics trong cùng pipeline và cùng scope.
- [ ] Kiểm tra Jaeger storage write riêng với receiver/exporter upstream.
- [ ] Có dashboard theo receiver, processor, exporter và storage.
- [ ] Có cảnh báo refused, exporter failure và queue pressure.
- [ ] Có canary TraceId để xác minh end-to-end.
- [ ] Có runbook điều tra trace không xuất hiện.
- [ ] Không dùng high-cardinality identifiers làm metric labels.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector Contrib — Prometheus exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusexporter)
- [Prometheus — Query functions: rate and increase](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Kubernetes — Configure liveness, readiness and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
