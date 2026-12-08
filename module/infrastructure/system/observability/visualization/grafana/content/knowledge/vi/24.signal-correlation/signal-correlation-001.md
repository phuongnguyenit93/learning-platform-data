# Thiết kế hành trình điều tra từ metric đến log, trace và profile

> **Chương:** Liên kết tín hiệu  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố. Bài học mở rộng hành trình này sang continuous profiling để hiểu chi phí CPU, bộ nhớ và thời gian thực thi ở cấp hàm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **metrics, logs, traces và profiles** trong cùng một quy trình quan sát hệ thống.
2. Thiết kế luồng điều tra từ tín hiệu tổng hợp phát hiện bất thường đến bằng chứng chi tiết theo request, span, log event và stack trace.
3. Phân biệt **correlation** (liên kết ngữ cảnh) với **causation** (quan hệ nhân quả); không kết luận nguyên nhân chỉ vì hai tín hiệu trùng thời điểm.
4. Xác định các thuộc tính chung cần chuẩn hóa: service name, environment, region, version, namespace, trace ID và span ID.
5. Giải thích cách trace context được truyền giữa các service qua HTTP, gRPC và message queue, cùng vai trò của W3C Trace Context hoặc propagator tương thích.
6. Sử dụng **exemplars** để đi từ điểm dữ liệu metrics tới trace khi backend và instrumentation hỗ trợ.
7. Cấu hình hành trình từ logs Loki tới traces Tempo bằng trace ID, parsed fields, derived fields hoặc data links phù hợp.
8. Cấu hình hành trình từ trace tới logs theo service, trace ID, thời gian và datasource có quyền truy cập.
9. Hiểu cách liên kết trace với continuous profiles từ Grafana Pyroscope hoặc nguồn profiling tương thích, đồng thời nhận biết giới hạn của sampling và dữ liệu không có trace context.
10. Giữ time range, variables, labels, datasource UID và quyền truy cập khi chuyển giữa dashboards và Explore.
11. Chẩn đoán lỗi correlation do thiếu context propagation, sai tên thuộc tính, clock skew, sampling, retention, tenant hoặc cấu hình link.
12. Hoàn thành lab điều tra sự cố checkout và ghi rõ bằng chứng, giả thuyết, giới hạn dữ liệu trước khi kết luận.

**Câu hỏi trung tâm:** “Từ một biểu đồ báo bất thường, người trực có thể lần theo đúng service, thời gian và request để tìm logs, trace và profile liên quan hay không?”

## 2. Bốn tín hiệu trả lời bốn loại câu hỏi

Observability không chỉ là gom bốn loại dữ liệu vào một dashboard. Mỗi tín hiệu có mô hình dữ liệu, độ phân giải và cách lấy mẫu khác nhau.

| Tín hiệu | Dữ liệu điển hình | Câu hỏi chính | Điểm mạnh | Giới hạn cần nhớ |
|---|---|---|---|---|
| **Metrics** | Time series số có labels | Điều gì đang tăng, giảm hoặc vượt ngưỡng? | Tổng hợp nhanh, so xu hướng và cảnh báo | Không giữ toàn bộ chi tiết của từng request |
| **Logs** | Sự kiện có timestamp và nội dung | Thành phần ghi nhận điều gì tại thời điểm đó? | Thông điệp, mã lỗi, ngữ cảnh ứng dụng | Có thể thiếu, trễ, lặp hoặc quá nhiều |
| **Traces** | Trace gồm các spans liên kết | Một request đi qua những thành phần nào và chậm ở đâu? | Thể hiện đường đi và thời gian từng span | Sampling có thể bỏ qua request; context propagation có thể đứt |
| **Profiles** | Mẫu stack/call path được tổng hợp theo thời gian | CPU hoặc tài nguyên bị tiêu tốn ở hàm nào? | Tìm hot path, allocation và contention | Thường là mẫu thống kê, không phải bản ghi chính xác của mọi request |

### 2.1. Ví dụ một sự cố checkout

Trong 10 phút vừa qua:

- Prometheus cho thấy p95 latency của service checkout tăng từ 180 ms lên 1,4 s.
- Error ratio 5xx tăng, nhưng chỉ tập trung ở một region.
- Loki có nhiều log thông báo timeout khi gọi payment.
- Tempo cho thấy một nhóm traces có span gọi payment kéo dài.
- Pyroscope cho thấy CPU tăng ở hàm mã hóa payload trong checkout.

Các dữ kiện này **liên quan về service, thời gian hoặc request**, nhưng không tự chứng minh hàm mã hóa gây timeout payment. Có thể có hai vấn đề song song. Người điều tra phải so sánh trace/span, logs, profile và thay đổi deployment để hình thành, kiểm tra giả thuyết.

### 2.2. Hành trình tổng quát

~~~mermaid
flowchart TD
    A["Metrics: phát hiện p95 / 5xx bất thường"] --> B["Chọn service, region, version và time range"]
    B --> C["Exemplar hoặc data link mở trace"]
    C --> D["Trace: tìm span chậm / lỗi"]
    D --> E["Trace-to-logs: mở log đúng trace và thời gian"]
    D --> F["Trace-to-profile: xem stack samples nếu có tương quan"]
    E --> G["Đối chiếu sự kiện, dependency và deployment"]
    F --> G
    G --> H["Kiểm chứng giả thuyết bằng dữ liệu độc lập"]
~~~

Mỗi mũi tên cần một cơ chế liên kết được cấu hình và kiểm thử. Nếu thiếu exemplar, trace ID, context propagation hoặc quyền datasource, dashboard không thể tự suy ra request liên quan.

## 3. Chuẩn hóa danh tính giữa các tín hiệu

Liên kết chỉ đáng tin khi các nguồn có thể nói về cùng một đối tượng. Nên thống nhất semantic conventions hoặc một quy ước nội bộ rõ ràng.

### 3.1. Các thuộc tính nên đối chiếu

| Khái niệm | Prometheus labels minh họa | Loki labels/fields minh họa | Tempo resource/span attributes minh họa | Profile labels minh họa |
|---|---|---|---|---|
| Service | service | service_name | service.name | service_name |
| Environment | environment | env | deployment.environment | env |
| Region | region | region | cloud.region | region |
| Namespace | namespace | namespace | k8s.namespace.name | namespace |
| Version | version | version | service.version | version |
| Instance | instance, pod | pod, host | service.instance.id | instance |
| Request correlation | exemplar trace ID | trace_id field | Trace ID | Chỉ có nếu profile integration/context hỗ trợ |

Tên ở bảng là ví dụ thường gặp, không phải schema bắt buộc cho mọi stack. Với OpenTelemetry, resource attributes và semantic conventions có thể khác phiên bản; cần kiểm tra dữ liệu thật trong từng datasource.

### 3.2. Giữ service identity ổn định

Nên dùng một service name logic ổn định xuyên suốt:

- service.name đại diện service logic;
- service.version đại diện phiên bản phát hành;
- deployment.environment đại diện môi trường;
- service.instance.id đại diện instance nếu cần.

Không thay service name thành tên pod hoặc tên release mỗi lần deploy. Nếu metrics dùng service=checkout còn logs dùng service_name=checkout-api-v2 và traces dùng service.name=checkout, link theo tên có thể không khớp. Cần một mapping được quản lý hoặc chuẩn hóa ở instrumentation/collector.

### 3.3. Không biến mọi thuộc tính thành metric label

Trace ID, request ID, user ID và raw URL thường có cardinality cao. Đưa chúng thành Prometheus labels sẽ làm số time series tăng mạnh. Dùng:

- exemplar để gắn trace ID vào một điểm metric khi được hỗ trợ;
- log field hoặc structured metadata cho trace ID;
- span attributes trong trace;
- profile labels có cardinality được kiểm soát.

Không đưa bí mật, token, email hoặc dữ liệu cá nhân vào labels hay URLs.

## 4. Trace context: điều kiện để liên kết đúng request

Một trace không tự nối các service chỉ vì chúng cùng tên. Ứng dụng cần **instrumentation** và **context propagation**.

### 4.1. Trace ID và span ID

- **Trace ID:** định danh trace tổng thể, dùng để gom các spans thuộc cùng một request/operation.
- **Span ID:** định danh một span trong trace.
- **Parent span ID:** chỉ ra quan hệ cha-con giữa các spans.
- **Trace flags:** mang một số thông tin điều khiển như sampled flag trong các định dạng tương thích.

Một trace có thể gồm spans từ gateway, checkout, payment và database. Trace ID chung cho phép tìm toàn bộ trace; span ID giúp xác định một thao tác cụ thể.

### 4.2. W3C Trace Context

Với HTTP, W3C Trace Context thường truyền ngữ cảnh qua header **traceparent** và có thể có **tracestate**. Ví dụ minh họa header:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Các thành phần thể hiện version, trace ID, parent span ID và trace flags. Giá trị trên chỉ là ví dụ định dạng, không phải trace ID thật của hệ thống.

OpenTelemetry SDK/agent thường dùng propagator để inject/extract context. Nếu một service nhận request nhưng không trích xuất hoặc truyền tiếp context, trace có thể bị tách thành nhiều trace độc lập.

### 4.3. Truyền context qua các ranh giới

Kiểm tra riêng các luồng:

- HTTP/gRPC service-to-service;
- message queue producer → broker → consumer;
- job nền hoặc scheduled task;
- callback/asynchronous worker;
- gateway/proxy có lọc hoặc ghi đè headers.

Với queue, context có thể cần được inject vào message metadata/headers và extract ở consumer. Không giả định header HTTP tự đi qua mọi hệ thống bất đồng bộ.

### 4.4. Trace ID trong logs

Ứng dụng nên ghi trace ID và, khi hữu ích, span ID vào log record có cấu trúc. Khi log được phát ra trong context của span, người điều tra có thể tìm logs của request cụ thể.

Ví dụ JSON minh họa:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.120Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment dependency timeout"
}
~~~

Đây là cấu trúc ví dụ. Cần xác minh tên field, cách ghi hoa/thường và định dạng ID của ứng dụng thực tế.

### 4.5. Không phải mọi log đều có trace ID

Log xảy ra ngoài request context (startup, cron, background process, lỗi trước khi tạo span) có thể không có trace ID. Không tự tạo một ID ngẫu nhiên rồi coi đó là trace thật. Có thể tìm bằng service, timestamp, instance, correlation ID nghiệp vụ hoặc các thuộc tính khác, nhưng phải ghi rõ độ chắc chắn thấp hơn.

## 5. Metrics → traces bằng exemplars

Exemplar là metadata gắn với một sample/điểm metric để cung cấp liên kết tới một quan sát cụ thể, thường là trace. Nó giúp chuyển từ biểu đồ tổng hợp sang trace đại diện cho một request.

### 5.1. Exemplar trả lời điều gì?

Một histogram latency có thể tổng hợp hàng nghìn requests trong mỗi bucket. Exemplar có thể đính kèm trace ID của một request mẫu vào điểm metric tương ứng. Khi Grafana và datasource được cấu hình đúng, người xem có thể chọn exemplar để mở trace.

**Exemplar không phải bản ghi của mọi request.** Nó chỉ có thể xuất hiện khi instrumentation, client/exporter, Prometheus hoặc backend metrics và Grafana hỗ trợ lưu/hiển thị exemplar.

### 5.2. Luồng exemplar

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng instrumented
    participant Prom as Prometheus
    participant Graf as Grafana
    participant Tempo as Tempo
    App->>Prom: Metric sample + exemplar trace ID
    Prom-->>Graf: Query metrics và exemplars
    Graf->>Tempo: Mở trace theo exemplar
    Tempo-->>Graf: Trace và spans
~~~

### 5.3. Điều kiện cần kiểm tra

1. Ứng dụng phát metric có exemplar, thường từ histogram observation hoặc instrumentation tương thích.
2. Exemplar chứa trace ID hợp lệ và trace được export tới backend traces.
3. Prometheus/backend metrics được cấu hình để nhận và giữ exemplars theo khả năng phiên bản.
4. Datasource Prometheus trong Grafana có thể trả exemplar.
5. Grafana panel/visualization có hiển thị exemplar markers.
6. Datasource Tempo được chọn làm đích trace, và người xem có quyền truy cập.
7. ID được chuyển đúng định dạng; trace còn nằm trong retention và được tìm thấy.

Tên cấu hình, giới hạn lưu trữ và đường dẫn UI phụ thuộc phiên bản Prometheus/Grafana và backend tương thích. Hãy kiểm tra cấu hình thực tế, không sao chép một tham số từ phiên bản khác mà chưa xác minh.

### 5.4. Chọn exemplar trên Time series

Khi exemplar được bật và có dữ liệu:

- Chọn khoảng thời gian có spike latency/5xx.
- Quan sát marker exemplar trên biểu đồ.
- Mở marker và kiểm tra trace ID/đích datasource.
- Xác minh trace service, timestamp và duration phù hợp với điểm metric.
- Nếu trace không tìm thấy, kiểm tra sampling, retention, ID mapping và time range.

Nếu không có marker, có thể instrumentation chưa phát exemplar hoặc backend không lưu/không trả chúng. Không kết luận metrics không có lỗi chỉ vì không có exemplar.

### 5.5. Exemplar và cardinality

Exemplar là nơi thích hợp để gắn một trace ID mẫu với metric observation; không cần tạo label Prometheus trace_id trên mọi time series. Dùng trace ID như label thông thường có thể tạo một series mới cho từng request, gây cardinality và chi phí lưu trữ rất lớn.

## 6. Metrics → logs khi không có exemplar

Không phải stack nào cũng phát exemplar. Một data link từ panel metrics tới Explore Loki vẫn hữu ích nếu có thể truyền service, environment, region và time range.

### 6.1. Link theo phạm vi thay vì giả vờ có request ID

Ví dụ panel 5xx theo service có thể mở Loki với:

- service name;
- environment;
- region nếu label tồn tại;
- khoảng thời gian bao quanh spike;
- filter level/error hoặc status code field phù hợp.

Đây là **correlation theo phạm vi và thời gian**, không đảm bảo mỗi log thuộc đúng request tạo ra điểm metric.

### 6.2. Query Loki minh họa

Giả sử Loki có stream labels service_name, env, region, còn level là JSON field:

~~~logql
{service_name="checkout", env="prod", region="ap-southeast-1"}
| json
| level="error"
~~~

Trước khi dùng, kiểm tra labels bằng Explore Loki. Nếu level đã là stream label, không cần parse JSON để lọc nó. Nếu JSON field có tên khác, sửa query theo schema thật.

### 6.3. Tạo data link từ panel

Một data link thường cần:

1. Datasource đích là Loki hoặc dashboard/Explore phù hợp.
2. Query đích có các biến hoặc giá trị service/environment cần thiết.
3. Time range được chuyển theo khoảng đang xem hoặc một cửa sổ quanh điểm được chọn.
4. URL/target an toàn, không chứa credentials.
5. Người dùng Viewer có quyền đọc datasource Loki.

Grafana có các biến ngữ cảnh và cơ chế data link khác nhau theo panel/phiên bản. Cần dùng editor của phiên bản triển khai để chọn đúng field/variable thay vì hard-code cú pháp không được hỗ trợ.

## 7. Logs → traces bằng trace ID và derived fields

Đây là hành trình phổ biến: đọc một log lỗi, bấm trace ID để mở trace tương ứng trong Tempo.

### 7.1. Điều kiện của log record

Log cần chứa trace ID theo một field có thể parse. Ví dụ:

~~~json
{
  "level": "error",
  "service_name": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "payment dependency timeout"
}
~~~

Field có thể nằm trong JSON, logfmt hoặc format text có quy ước. Tránh field không ổn định như một phần của message tự do nếu có thể ghi structured logging.

### 7.2. Derived field trong Loki datasource

Grafana Loki datasource có thể hỗ trợ cấu hình **derived fields** để trích một giá trị từ log line/parsed field và tạo liên kết tới datasource khác, ví dụ Tempo.

Cách thiết lập khái niệm:

1. Mở cấu hình Loki datasource được quản trị.
2. Thêm derived field có tên hiển thị, ví dụ Trace ID.
3. Chọn field đã parse hoặc regex phù hợp với định dạng log.
4. Cấu hình datasource đích là Tempo.
5. Chọn cách truyền giá trị trích xuất vào trace query/URL theo tính năng của phiên bản.
6. Lưu cấu hình theo quy trình quản trị và thử với một log record có trace thật.

Giao diện có thể gọi là Derived fields, Correlations hoặc dùng editor khác tùy phiên bản. Không sửa trực tiếp datasource production nếu không có quyền.

### 7.3. Regex minh họa

Với trace ID 32 ký tự hex trong log text, một regex khái niệm:

~~~regex
trace_id[=: ]+([0-9a-fA-F]{32})
~~~

Regex cần điều chỉnh theo log format thực tế. Nếu trace ID nằm trong JSON field đã parse, dùng field extraction có cấu trúc thường bền vững hơn regex trên raw line.

### 7.4. Trace ID không phải stream label mặc định tốt

Trong Loki, stream labels quyết định phân nhóm/stream và có ảnh hưởng mạnh đến cardinality. Đưa trace_id thành stream label tạo số stream rất lớn. Thông thường nên giữ trace ID trong log body/parsed field hoặc structured metadata theo khả năng pipeline và phiên bản, rồi dùng derived field để tạo link.

### 7.5. Kiểm thử link

- Chọn log có trace ID thật.
- Bấm link.
- Xác nhận Tempo nhận đúng trace ID.
- Kiểm tra trace hiển thị service và thời gian phù hợp.
- Thử một log không có trace ID.
- Thử một ID sai format.
- Thử với Viewer không có quyền Tempo.

Nếu không có trace ID, link phải vắng mặt hoặc báo rõ; không đưa người dùng tới một trace ngẫu nhiên.

## 8. Traces → logs: xem sự kiện quanh span

Từ một trace trong Tempo, người điều tra thường muốn xem logs cùng service trong khoảng thời gian span thực thi.

### 8.1. Trace-to-logs cần ánh xạ attributes

Cấu hình cần biết:

- Trace resource attribute chứa service name;
- span/resource attribute chứa environment, namespace, pod hoặc instance nếu có;
- log stream label/field tương ứng;
- trace ID field trong logs nếu muốn filter chính xác;
- Loki datasource UID/đích;
- cách mở logs trong khoảng thời gian phù hợp.

Một số phiên bản Grafana/Tempo hỗ trợ cấu hình Trace to logs hoặc trace-to-logs correlation. Tên trường và cách truyền context có thể khác nhau; hãy thử với đúng plugin/version.

### 8.2. Hai mức tìm logs

**Mức 1 — Theo trace ID:** chính xác nhất khi logs có trace ID:

~~~logql
{service_name="checkout"} |= "4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Đây là ví dụ tìm chuỗi trace ID trong log line. Nếu trace ID là parsed field, filter field có cấu trúc có thể tốt hơn. Query này không giả định trace ID là stream label.

**Mức 2 — Theo service và time range:** dùng khi log không có trace ID hoặc chỉ cần bối cảnh rộng:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Mức 2 có thể trả logs của nhiều requests đồng thời. Không khẳng định mọi dòng thuộc trace đang xem.

### 8.3. Cửa sổ thời gian

Span có start time và duration. Logs có timestamp riêng. Khi chuyển từ trace sang logs, có thể cần:

- khoảng bao quanh span với một ít thời gian trước/sau;
- timezone thống nhất;
- kiểm tra clock skew giữa hosts;
- cân nhắc log ingestion delay;
- giữ trace ID nếu có.

Nếu chỉ dùng time range của toàn dashboard mà trace xảy ra trong một khoảng rất nhỏ, kết quả logs có thể quá rộng.

## 9. Profiles: từ trace/metrics tới stack và hot path

Continuous profiling bổ sung góc nhìn về **chi phí thực thi**. Grafana Pyroscope hoặc backend profiling tương thích có thể thu thập và hiển thị profile theo service, thời gian và labels.

### 9.1. Profile cho biết gì?

Tùy runtime, agent và profile type, có thể có:

- CPU profile: nơi tiêu tốn CPU;
- allocation/alloc-space: nơi tạo allocations;
- in-use/heap: bộ nhớ còn giữ;
- goroutine/thread profile: trạng thái luồng thực thi;
- mutex/block/wait: contention hoặc chờ đợi nếu runtime hỗ trợ.

Không phải mọi ngôn ngữ, agent hay môi trường đều hỗ trợ tất cả loại. Xác minh loại profile thực tế trước khi đặt tên panel.

### 9.2. Flame graph

Flame graph biểu diễn stack samples:

- Chiều rộng của một nhánh thường phản ánh phần mẫu/tỷ trọng tương đối.
- Các khung hàm xếp theo call stack.
- Một nhánh rộng có thể là hot path đáng điều tra.
- Chiều cao biểu diễn độ sâu stack, không phải thời lượng đơn lẻ của một request.

Flame graph dựa trên sampling/statistics. Không diễn giải một nhánh rộng là bằng chứng duy nhất rằng hàm đó gây latency cho một trace cụ thể.

### 9.3. Profiles theo service và time range

Hành trình thường là:

1. Metrics cho thấy CPU hoặc latency của checkout tăng.
2. Chọn service/environment/time range phù hợp.
3. Mở profile datasource Pyroscope.
4. Chọn profile type (ví dụ CPU).
5. So sánh khoảng trước và trong sự cố.
6. Dùng flame graph/differential view để tìm function stack có tỷ trọng tăng.
7. Quay lại trace/logs để kiểm tra hàm hoặc request có liên quan không.

Profiles thường tổng hợp nhiều hoạt động trong một khoảng thời gian, không nhất thiết gắn với một trace ID duy nhất.

### 9.4. Trace-to-profile correlation

Một số stack/version có thể hỗ trợ liên kết giữa span và profile hoặc span profiles. Khả năng này phụ thuộc instrumentation, profile format, labels và tích hợp datasource. Không giả định mọi trace đều có profile tương ứng.

Để liên kết đáng tin:

- service identity phải khớp;
- time range/profile window phải bao phủ span;
- profile type và runtime phải tương thích;
- nếu có span/trace context trong profile, phải được thu thập và giữ đúng;
- datasource đích phải có quyền;
- sampling/profile granularity đủ cho câu hỏi.

Nếu chỉ có profile tổng hợp theo service và time range, ghi đó là **bằng chứng ở cấp service/time window**, không phải stack chính xác của request.

### 9.5. Không nhầm CPU profile với latency breakdown

CPU profile cho biết nơi thread tiêu tốn CPU trong thời gian được lấy mẫu. Một span chậm có thể chờ network/database/lock và không tiêu tốn CPU nhiều. Khi trace cho thấy span DB chiếm 900 ms nhưng CPU profile không có hot function tương ứng, đó không phải mâu thuẫn: thời gian chờ không đồng nghĩa thời gian CPU.

## 10. Cấu hình Grafana correlations và data links

Grafana có nhiều cơ chế liên kết. Chọn cơ chế theo câu hỏi và khả năng datasource.

| Cơ chế | Nguồn → đích thường gặp | Dùng khi |
|---|---|---|
| **Exemplars** | Metrics → Trace | Metric observation có trace ID mẫu |
| **Data links** | Panel/field → dashboard hoặc Explore | Chuyển theo labels, time range hoặc field |
| **Derived fields** | Loki log field → Tempo | Trích trace ID từ log line/field |
| **Trace to logs** | Tempo span → Loki | Xem log theo service/time/trace ID |
| **Correlations** | Field/context ở một datasource → query datasource khác | Tạo đường liên kết có mapping |
| **Profiles links** | Trace/metrics → Pyroscope | Điều tra stack/profile trong khoảng liên quan |

Tên gọi và khả năng có thể thay đổi theo Grafana version, datasource plugin và edition. Kiểm tra menu/config của môi trường triển khai.

### 10.1. Data link nên truyền gì?

Một link từ panel metrics có thể cần:

- service;
- environment;
- region/cluster;
- version;
- timestamp hoặc time range;
- trace ID nếu có;
- datasource đích.

Không truyền toàn bộ labels một cách vô điều kiện. Chỉ truyền dimensions có ý nghĩa ở đích và được cho phép.

### 10.2. Correlation không thay thế query gốc

Một link có thể mở Explore với filter được điền sẵn. Người dùng vẫn cần xem query thực tế, datasource và time range. Không coi việc click được link là bằng chứng query đích trả đúng dữ liệu.

### 10.3. Tránh hard-code datasource UID sai môi trường

Dashboard provisioned ở lab, staging và prod có thể dùng datasource UIDs khác nhau. Dùng datasource variables hoặc cấu hình provisioning phù hợp khi cần; kiểm tra UID ở môi trường đích. Không copy một URL Explore có UID của lab rồi phát hành như thể nó hoạt động ở prod.

## 11. Giữ thời gian và timezone xuyên suốt hành trình

Correlation thường thất bại dù trace ID đúng vì logs/metrics nằm ngoài khoảng thời gian đang xem.

### 11.1. Các mốc thời gian khác nhau

- Metric sample timestamp;
- exemplar timestamp;
- trace start/end;
- log event timestamp;
- log ingestion timestamp;
- profile sample/window;
- thời gian deploy/incident.

Một event có thể xảy ra lúc 10:00:01 UTC nhưng được ingest vào Loki lúc 10:00:08 UTC. Nếu query logs quá hẹp hoặc dùng sai timestamp field, dòng log có thể không xuất hiện.

### 11.2. Clock skew

Các node không đồng bộ clock có thể làm thứ tự event nhìn sai. Kiểm tra NTP/clock synchronization và timezone hiển thị. Không tự sắp xếp nhân quả theo timestamp khi clock giữa hệ thống chưa đáng tin.

### 11.3. Mở rộng time range có chủ đích

Khi bấm từ exemplar, thường cần trace cụ thể. Khi bấm từ panel service-level, có thể cần một khoảng bao quanh spike. Khi mở logs từ span, khoảng nên bao phủ span và log delay.

Tránh mở toàn bộ 24 giờ cho mọi click nếu mục tiêu chỉ là xem vài phút sự cố; quá nhiều logs/traces khiến điều tra chậm và dễ bỏ sót.

### 11.4. Relative và absolute time

Dashboard dùng Last 1h sẽ dịch theo hiện tại. Incident đã kết thúc cần time range tuyệt đối để tái hiện. Khi chia sẻ URL, kiểm tra from/to hoặc tham số time range được truyền đúng theo cơ chế Grafana hỗ trợ, không tự dựng URL không hợp lệ.

## 12. Sampling, retention và khoảng trống correlation

Không có một trace cho mọi request trong nhiều hệ thống. Sampling có thể head-based, tail-based hoặc theo chính sách backend. Profiles cũng lấy mẫu; logs có thể bị drop hoặc giới hạn retention.

### 12.1. Không tìm thấy trace không có nghĩa request không xảy ra

Các khả năng:

- Request không được sample.
- Trace bị drop trong pipeline.
- Context propagation đứt nên trace ID khác.
- Trace đã hết retention.
- Sai tenant/datasource.
- Trace ID bị parse sai.
- Query time range/timezone không đúng.

Hãy kiểm tra trạng thái sampling và pipeline trước khi kết luận ứng dụng không tạo trace.

### 12.2. Exemplar không bảo đảm trace còn tồn tại

Metrics có thể được lưu lâu hơn traces. Một exemplar cũ có trace ID hợp lệ về format nhưng trace đã hết retention. Link cần thể hiện rõ không tìm thấy trace, và người trực có thể chuyển sang logs hoặc dữ liệu tổng hợp.

### 12.3. Profiles có sampling bias

Profile samples phụ thuộc profiler, runtime, interval và loại profile. Một hàm ngắn hiếm khi chạy có thể không xuất hiện. Một profile không có hàm đó không chứng minh hàm không được thực thi.

### 12.4. Logs có thể thiếu hoặc trùng

- Sampling logs;
- drop do pipeline/backpressure;
- retry gây duplicate;
- multiline parsing sai;
- timestamp parse sai;
- log level không đồng nhất.

Đếm log error không đồng nghĩa đếm số request lỗi. Dùng metrics chuẩn cho tỷ lệ/tổng, logs để hiểu sự kiện và trace để xem request path.

## 13. Bảo mật và phân quyền trong liên kết tín hiệu

Một dashboard có thể cho Viewer đọc Prometheus nhưng không được phép xem logs nhạy cảm hoặc traces của tenant khác.

### 13.1. Quyền phải được kiểm tra ở datasource đích

Kiểm tra:

- quyền dashboard/folder;
- quyền truy cập Prometheus/Loki/Tempo/Pyroscope;
- tenant/organization scope;
- datasource proxy và credentials;
- quyền mở Explore;
- quyền truy cập dashboard đích.

Một link có thể hoạt động với Admin nhưng thất bại với Viewer. Nghiệm thu bằng đúng vai trò vận hành.

### 13.2. Không nhúng secrets vào links

Không đưa API keys, bearer tokens, passwords hoặc session secrets vào data link/URL, panel description, variables hoặc screenshot. Dùng datasource credentials và cơ chế auth được quản lý.

### 13.3. Lọc dữ liệu nhạy cảm

Logs và traces có thể chứa email, phone, user ID, request/response body, authorization headers, session IDs hoặc dữ liệu thanh toán. Cấu hình redaction ở instrumentation/collector/pipeline và kiểm tra quyền truy cập. Chỉ dùng trace ID như correlation key; không để trace chứa dữ liệu nhạy cảm ngoài chính sách.

### 13.4. Tenant boundaries

Nếu Prometheus, Loki và Tempo có multi-tenancy, link phải mở đúng tenant. Một trace ID giống nhau ở hai tenant không có nghĩa cùng một trace. Kiểm tra tenant context và datasource UID thay vì chỉ nhìn tên service.

## 14. Quy trình chẩn đoán khi một link không hoạt động

| Triệu chứng | Kiểm tra theo thứ tự |
|---|---|
| Exemplar marker không xuất hiện | Metric có exemplar? instrumentation/exporter hỗ trợ? backend nhận và trả exemplar? panel hỗ trợ? |
| Click exemplar nhưng Tempo không tìm thấy | Trace ID, datasource đích, tenant, sampling, retention, time range |
| Log có trace ID nhưng không có link | Field extraction, derived field regex, datasource mapping, config/plugin |
| Link mở Tempo nhưng sai trace | Regex bắt nhầm ID, field format sai, URL interpolation sai |
| Trace-to-logs trả quá nhiều logs | Thiếu trace ID filter, time range rộng, service mapping không đủ |
| Trace-to-logs trả No data | Attribute mapping, Loki labels, log ingestion delay, permissions |
| Link profile trống | Profile datasource, service labels, profile type, retention/window |
| Profile không khớp span | Chỉ có profile service-level; thiếu span context; lệch thời gian |
| Viewer không mở được Explore | RBAC, datasource permissions, folder/datasource access |
| Link lab hoạt động, prod thất bại | UID, tenant, labels, URL/base path, provisioning |
| Service name khác nhau giữa nguồn | Instrumentation/collector mapping và schema từng backend |
| Trace bị tách thành nhiều phần | Propagator, headers, async context, gateway, messaging |
| Timestamp log trước/sau bất thường | Clock skew, parse timestamp, timezone, ingestion delay |

### 14.1. Kiểm tra từ đầu đến cuối, không chỉ nhìn URL

Khi link hỏng:

1. Ghi source panel/log/span và giá trị field đã chọn.
2. Xác minh giá trị trace ID/service/region được trích đúng.
3. Mở Explore datasource đích trực tiếp.
4. Chạy query thủ công với cùng time range và tenant.
5. So kết quả với link đã tạo.
6. Thử bằng Viewer.
7. Kiểm tra provisioning/config có ghi đè thay đổi UI không.

### 14.2. Không chữa lỗi bằng cách mở rộng quyền vô điều kiện

Nếu Viewer không có quyền đọc Loki, không cấp Admin chỉ để link hoạt động. Xác định dữ liệu nào được phép xem và thiết kế đường điều tra theo đúng vai trò.

## 15. Case study: checkout p95 tăng và payment timeout

### 15.1. Tín hiệu ban đầu

Dashboard Grafana cho service checkout, environment prod, region ap-southeast-1:

- p95 tăng từ 180 ms lên 1,4 s;
- 5xx ratio tăng từ 0,2% lên 4,8%;
- RPS tương đối ổn định;
- deployment version mới xuất hiện gần thời điểm spike.

Đây là các dấu hiệu cần điều tra, chưa phải kết luận deployment gây ra lỗi.

### 15.2. Bước 1 — Từ metrics tới exemplar/trace

Người trực mở Time series p95, tìm vùng spike và chọn exemplar nếu có. Trace mở ra cho thấy:

- root span thuộc checkout;
- span gọi payment kéo dài 900 ms;
- các span khác ngắn hơn;
- trace được sample và có trace ID.

Nếu không có exemplar, người trực có thể tìm trace theo service/time trong Tempo, nhưng kết quả rộng hơn và không chắc là đúng request đã tạo điểm metric.

### 15.3. Bước 2 — Từ trace tới logs

Từ trace, mở logs theo trace ID hoặc theo service/time:

~~~logql
{service_name="checkout", env="prod"}
| json
| trace_id="TRACE_ID_FROM_LAB"
~~~

Thay TRACE_ID_FROM_LAB bằng ID thực từ trace lab. Nếu pipeline đã parse JSON, query dùng field filter sau json. Nếu pipeline lưu trace ID dưới tên khác, phải đổi theo schema thực.

Logs cho thấy một thông điệp payment dependency timeout. Người điều tra tiếp tục xem logs của payment service với cùng trace ID nếu context được truyền qua.

### 15.4. Bước 3 — Từ trace tới profile

Mở profile CPU của checkout trong khoảng bao quanh spike. Flame graph cho thấy tỷ trọng CPU ở hàm encode payload tăng so với khoảng trước deployment.

Điều này gợi ý một giả thuyết CPU regression trong checkout. Tuy nhiên, span payment chậm 900 ms có thể là thời gian chờ I/O; CPU profile checkout không tự giải thích timeout payment.

### 15.5. Bước 4 — Kiểm chứng giả thuyết

So sánh:

- trace của version cũ và mới;
- span duration của payment;
- profile CPU trước/sau deploy;
- logs payment timeout;
- metrics CPU, connection pool và dependency latency;
- cùng region và time range.

Nếu version mới chỉ xuất hiện ở region lỗi, profile CPU tăng cùng thời điểm và trace cho thấy encode span dài hơn, bằng chứng mạnh hơn cho regression. Nếu span payment chậm nhưng CPU checkout bình thường, điều tra tiếp network/payment/database.

### 15.6. Kết luận đúng mức

Kết luận có thể là: “Trong khoảng thời gian này, checkout p95 và 5xx tăng ở region A; traces mẫu cho thấy payment span chậm, logs cùng trace ghi timeout; profile checkout cho thấy CPU ở encode tăng sau rollout. Cần kiểm tra thêm payment/network trước khi khẳng định một nguyên nhân duy nhất.”

Cách viết này phân biệt **quan sát**, **tương quan**, **giả thuyết** và **bằng chứng xác nhận**.

## 16. Lab: dựng hành trình metrics → logs → traces → profiles

### 16.1. Điều kiện đầu vào

- Grafana có Prometheus datasource.
- Loki datasource nếu thực hiện log correlation.
- Tempo datasource nếu thực hiện trace correlation.
- Pyroscope/profile datasource nếu thực hiện profiling.
- Tài khoản Viewer hoặc role lab có quyền xem đúng các nguồn.
- Dữ liệu lab hoặc dữ liệu đã được phép sử dụng.

Nếu một datasource không có trong môi trường, đánh dấu phần tương ứng **NOT APPLICABLE/BLOCKED** và ghi lý do. Không giả định stack có đủ bốn tín hiệu.

### 16.2. Bước A — Xác minh service và metric

Trong Explore Prometheus:

~~~promql
up
~~~

Nếu có request metric:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

Ghi service, labels, time range, sample freshness và query duration. Nếu metric không có service label, dùng label đã xác minh hoặc ghi dependency thiếu.

### 16.3. Bước B — Kiểm tra trace context

Gửi một request lab qua ít nhất hai services có instrumentation. Kiểm tra:

- trace có root span;
- span con thuộc service tiếp theo;
- trace ID giữ nguyên qua ranh giới;
- propagation headers/message context hoạt động;
- trace được export và tìm thấy trong Tempo.

Không dùng request production hoặc dữ liệu khách hàng làm fixture.

### 16.4. Bước C — Kiểm tra logs có trace ID

Tạo hoặc chọn log record lab phát ra trong context của trace. Xác minh structured field trace ID và span ID nếu có.

Trong Explore Loki:

~~~logql
{service_name="checkout", env="lab"}
| json
| trace_id="TRACE_ID_FROM_LAB"
~~~

Thay TRACE_ID_FROM_LAB bằng ID thực từ trace lab. Nếu pipeline chưa parse JSON, kiểm tra log line và chỉnh parser phù hợp.

### 16.5. Bước D — Cấu hình log-to-trace link

1. Mở Loki datasource config trong môi trường lab.
2. Thêm derived field theo field/regex trace ID.
3. Chọn Tempo datasource đích.
4. Lưu theo quyền lab.
5. Mở log có trace ID.
6. Bấm link và so ID trace.
7. Thử log không có trace ID và Viewer không có Tempo permission.

Ghi kết quả từng trường hợp.

### 16.6. Bước E — Kiểm tra metrics exemplar

Nếu instrumentation và Prometheus hỗ trợ:

1. Phát metric observation có exemplar trong lab.
2. Xác minh exemplar được backend lưu/trả.
3. Mở Time series tương ứng trong Grafana.
4. Bật/quan sát exemplar markers.
5. Click exemplar để mở Tempo.
6. Đối chiếu trace ID và thời gian.

Nếu không có exemplar support, ghi rõ phần này chưa thực hiện được. Có thể làm data link theo service/time nhưng không đánh dấu là exemplar test PASS.

### 16.7. Bước F — Trace-to-logs

Từ trace trong Tempo, dùng cấu hình trace-to-logs nếu có. Xác minh:

- service mapping;
- trace ID mapping;
- time range;
- Loki datasource UID;
- quyền Viewer;
- kết quả không trả logs ngoài tenant/scope.

Nếu không có trace ID trong logs, kiểm thử đường service/time và ghi rõ độ chính xác thấp hơn.

### 16.8. Bước G — Profiles

Nếu có Pyroscope:

1. Chọn service và profile type có dữ liệu.
2. Chọn khoảng thời gian trước và trong tình huống lab.
3. Mở flame graph.
4. So sánh top stack functions/differential profile.
5. Nếu stack hỗ trợ span profiles/correlation, mở profile từ trace và xác minh context.
6. Nếu không, ghi profile chỉ liên hệ ở cấp service/time range.

Không kết luận profile không có hot path nghĩa là không có bottleneck; xem sampling interval, runtime và loại profile.

### 16.9. Bước H — Hoàn thành bảng nghiệm thu

| Hành trình | PASS khi | Bằng chứng |
|---|---|---|
| Metrics → Explore | Query có đúng service/scope/time | Query và labels |
| Metrics → exemplar → trace | Marker mở đúng trace ID | Screenshot/trace ID đã che thông tin |
| Metrics → data link → logs | Loki mở đúng service/time | Query đích và kết quả |
| Logs → trace | Derived field mở đúng Tempo trace | Log record và trace |
| Trace → logs | Logs có cùng trace hoặc scope đã nêu | Query Loki |
| Trace → profile | Có profile tương ứng hoặc ghi rõ service/time-level | Profile type/window |
| Viewer permissions | Vai trò mục tiêu mở được dữ liệu cho phép | Kết quả thử quyền |
| No data/retention | Không báo giả Healthy; lý do được xác định | Kết quả truy vấn |
| Time consistency | Timestamp/timezone khớp trong sai số chấp nhận | Các mốc thời gian |

## 17. Dashboard design cho correlation

Một dashboard tốt cho hành trình điều tra nên tổ chức các panel theo trình tự:

~~~text
[Variables: environment / region / service / version]
[Time range]

1. User impact
   - Availability, 5xx ratio, RPS, p95
   - Freshness / No data

2. Timeline
   - Error/latency time series
   - Deployment / incident annotations
   - Exemplars nếu có

3. Scope
   - Errors by region/version/route
   - Dependency metrics
   - Top error patterns

4. Investigation links
   - Explore Loki
   - Tempo trace search
   - Pyroscope profiles
   - Runbook / release dashboard
~~~

### 17.1. Panel links phải giữ scope

Nếu panel tổng theo region, link cần truyền region đang chọn. Nếu panel theo service/version, link nên giữ cả service và version khi datasource đích có thuộc tính đó. Không truyền một giá trị All rộng sang query đích nếu nó có thể làm truy vấn quá lớn hoặc vượt tenant.

### 17.2. Giữ đường quay lại

Người điều tra cần quay lại dashboard tổng quan với time range và variables cũ. Dùng dashboard links hoặc navigation có hỗ trợ; kiểm tra URL sau khi chuyển để chắc chắn ngữ cảnh không bị mất.

### 17.3. Tránh nhồi toàn bộ raw data vào một dashboard

Dashboard overview nên giúp phát hiện và định hướng. Explore Loki/Tempo và profile view là nơi xem chi tiết. Một bảng raw logs hàng nghìn dòng không làm correlation tốt hơn nếu không có filter và context.

## 18. Provisioning và quản lý cấu hình liên kết

Correlation có thể được cấu hình ở dashboard JSON, datasource settings, plugin config hoặc provisioning tùy chức năng. Không phải tất cả đều nằm trong một file dashboard.

### 18.1. Các cấu hình cần quản lý

- datasource UIDs và mappings giữa Prometheus/Loki/Tempo/Pyroscope;
- exemplar settings;
- derived fields;
- trace-to-logs settings;
- correlations/data links;
- variables và query filters;
- time range behavior;
- permissions/tenant scope;
- redaction và secret handling.

### 18.2. Review theo môi trường

Khi đưa dashboard từ lab sang staging/prod:

1. Kiểm tra datasource UID/variables.
2. Kiểm tra service labels và resource attributes.
3. Kiểm tra link đích, base URL và tenant.
4. Kiểm tra quyền Viewer.
5. Kiểm tra trace retention/sampling và Loki retention.
6. Kiểm tra profile datasource và loại profile.
7. Thử link thực tế sau provisioning.
8. Ghi cấu hình có phụ thuộc phiên bản/plugin nào.

### 18.3. Tránh chỉnh UI rồi bị provisioning ghi đè

Nếu datasource hoặc dashboard được quản lý bằng code, cập nhật nguồn cấu hình có kiểm soát và review. Chỉ sửa UI có thể không tồn tại sau lần đồng bộ tiếp theo.

Không commit API keys hoặc datasource secrets vào dashboard JSON. Dùng secret management được tổ chức hỗ trợ.

## 19. Checklist trước khi công bố hành trình correlation

- [ ] Service identity thống nhất hoặc có mapping được tài liệu hóa.
- [ ] Environment/region/version/namespace có tên và semantics rõ.
- [ ] Trace context được inject/extract qua các service cần liên kết.
- [ ] Async/message queue có cơ chế truyền context riêng.
- [ ] Logs có structured trace ID khi được phát trong request context.
- [ ] Trace ID không được đưa thành Prometheus/Loki stream label có cardinality cao.
- [ ] Exemplars được kiểm tra end-to-end nếu được sử dụng.
- [ ] Metrics panel có data link thay thế khi không có exemplar.
- [ ] Loki derived field trích đúng trace ID và chọn đúng Tempo datasource.
- [ ] Trace-to-logs giữ đúng service/time/trace ID khi khả dụng.
- [ ] Profile datasource có service labels và profile type đúng.
- [ ] Không diễn giải profile tổng hợp là stack chính xác của một request nếu không có span correlation.
- [ ] Time range, timezone, clock skew và ingestion delay đã được kiểm tra.
- [ ] Sampling/retention được giải thích khi trace/profile không tìm thấy.
- [ ] Links hoạt động với Viewer, không chỉ Admin.
- [ ] Tenant boundaries và datasource UIDs đúng môi trường.
- [ ] Không có credentials, tokens hoặc dữ liệu nhạy cảm trong links/screenshots.
- [ ] Correlation được kiểm thử bằng một trace ID lab thực.
- [ ] Link không có trace ID được xử lý rõ ràng.
- [ ] No data/timeout/permission error không bị nhầm với Healthy.
- [ ] Correlation hỗ trợ kiểm tra giả thuyết, không được trình bày như bằng chứng nhân quả tự động.
- [ ] Cấu hình được provision/review và không bị ghi đè ngoài dự kiến.
- [ ] Có runbook/đường quay lại dashboard tổng quan.

## 20. Bài tập tự đánh giá

### Bài tập A — Chọn tín hiệu

Một dashboard cho thấy CPU 95%, p95 latency 2 giây và 5xx tăng. Hãy mô tả câu hỏi metrics, logs, traces và profiles có thể trả lời. Nêu một giới hạn của từng tín hiệu.

### Bài tập B — Trace context bị đứt

Gateway tạo trace ID A, service checkout tạo trace ID B. Liệt kê các điểm cần kiểm tra trong propagator, HTTP headers, async task và instrumentation. Vì sao cùng timestamp không chứng minh A và B là cùng request?

### Bài tập C — Exemplar không mở trace

Panel có exemplar marker nhưng click không tìm thấy trace. Nêu ít nhất năm khả năng và thứ tự kiểm tra: trace ID, Tempo datasource, tenant, sampling, retention, time range và permissions.

### Bài tập D — Logs-to-trace

Log JSON có trace_id nhưng không có link. Hãy thiết kế derived field, nêu cách chọn datasource Tempo, regex/field extraction và phép thử với log không có trace ID.

### Bài tập E — Trace-to-logs

Một span kéo dài từ 10:00:00 đến 10:00:02. Logs được ingest trễ 8 giây. Vì sao truy vấn một khoảng rất hẹp theo ingestion time có thể bỏ sót log? Đề xuất cửa sổ thời gian và cách xác minh timestamp.

### Bài tập F — Profile không thấy bottleneck

Trace cho thấy DB span chờ 900 ms, CPU profile không có hot function rõ ràng. Vì sao hai dữ kiện không mâu thuẫn? Cần kiểm tra wait time, network/database metrics và profile type nào?

### Bài tập G — Cardinality

Một nhóm định thêm trace_id vào labels metric để tạo link. Giải thích tác động lên time series count và đề xuất exemplar hoặc log field/derived field.

### Bài tập H — Correlation sai service

Prometheus dùng service=checkout, Loki dùng service_name=checkout-api, Tempo dùng service.name=checkout. Hãy đề xuất mapping/chuẩn hóa và các query thử để chứng minh liên kết đúng.

### Bài tập I — Viewer permissions

Admin mở được logs/traces nhưng Viewer chỉ xem metrics. Dashboard có nên cấp Admin cho mọi người để links hoạt động không? Hãy thiết kế phương án quyền phù hợp và cách hiển thị khi Viewer không có quyền.

### Bài tập J — Không tìm thấy trace

Một log có trace ID hợp lệ nhưng Tempo không có trace. Phân biệt sampling, export failure, retention, wrong tenant và parse error. Mỗi giả thuyết cần một phép kiểm tra.

### Bài tập K — Đánh giá kết luận

Metrics cho thấy p95 tăng sau deploy, trace có payment span chậm, profile có CPU encode tăng. Viết một kết luận gồm: quan sát, tương quan, giả thuyết và bằng chứng còn thiếu trước khi quy nguyên nhân cho deployment.

## 21. Ghi nhớ

**Correlation là đường đi giữ ngữ cảnh giữa các tín hiệu.** Metrics giúp phát hiện và khoanh vùng; exemplars có thể nối một điểm metric tới trace; logs cung cấp sự kiện và trace ID; traces cho thấy request path và span timing; profiles giúp tìm stack/hot path theo thời gian. Không có tín hiệu nào thay thế hoàn toàn tín hiệu còn lại.

Hãy chuẩn hóa service identity và resource attributes, truyền trace context qua mọi ranh giới cần thiết, giữ trace ID trong logs/fields thay vì labels cardinality cao, và cấu hình links theo đúng schema, time range, datasource, tenant và quyền. Profiles thường là bằng chứng thống kê ở cấp service/time window trừ khi stack có span-level correlation. Cuối cùng, kiểm thử từng hành trình bằng dữ liệu lab và phân biệt rõ **đã liên kết được**, **có tương quan**, và **đã chứng minh nguyên nhân**.
