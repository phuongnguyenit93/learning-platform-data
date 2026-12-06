# Kiểm chứng khả năng liên kết ở backend mà không giả định giao diện giống nhau

Một hệ thống observability có thể lưu traces, metrics và logs ở ba backend khác nhau. Một request có thể xuất hiện trong trace backend dưới dạng trace, trong log backend dưới dạng nhiều log records và trong metrics backend dưới dạng một điểm dữ liệu của histogram. Giá trị của việc liên kết các tín hiệu là giúp người vận hành đi từ dấu hiệu bất thường tới bằng chứng chi tiết: từ latency cao tới trace, từ trace tới log của đúng span, hoặc từ log lỗi tới toàn bộ request xuyên dịch vụ.

OpenTelemetry cung cấp context và data model để giữ mối liên hệ đó. Tuy nhiên, việc dữ liệu có đủ trace context không đồng nghĩa backend tự động hiển thị nút hoặc trang liên kết. Mỗi backend có cách lưu field, index, query, exemplar và điều hướng riêng. Vì vậy cần kiểm chứng cả hai lớp: telemetry đã mang đủ thông tin liên kết hay chưa, và backend có khả năng truy vấn hoặc điều hướng dựa trên thông tin đó hay không.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, các ứng dụng Java/Spring Boot phát traces, metrics và logs có Resource identity thống nhất. Collector chuyển dữ liệu tới backend tương ứng. Bài này tập trung vào cách kiểm chứng correlation ở tầng dữ liệu, truy vấn và khả năng backend, không giả định mọi sản phẩm có giao diện giống nhau.

## 1. Phân biệt dữ liệu correlation và liên kết trên giao diện

Có hai điều kiện độc lập:

1. **Dữ liệu correlation:** telemetry có các khóa chung như trace ID, span ID, service identity và timestamp để xác định những record thuộc cùng request hoặc cùng nguồn phát.
2. **Backend correlation:** backend lưu giữ các khóa đó đúng kiểu dữ liệu, hỗ trợ truy vấn tương ứng và có thể cung cấp liên kết điều hướng nếu sản phẩm hỗ trợ.

Ví dụ, một log record có trace ID hợp lệ nhưng backend đã parse nó thành text field bị phân tích token hoặc đổi định dạng thì truy vấn exact-match có thể không hoạt động. Ngược lại, backend có tính năng trace-to-logs nhưng log không có trace ID thì không thể tìm đúng log của trace.

| Hướng liên kết | Dữ liệu cần có | Backend cần hỗ trợ |
|---|---|---|
| Logs → traces | Trace ID, tùy trường hợp có Span ID | Truy vấn trace theo ID hoặc link tới trace backend |
| Traces → logs | Trace ID trong log; service/resource và timestamp để thu hẹp kết quả | Truy vấn log theo trace ID, time range và Resource |
| Metrics → traces | Exemplar chứa trace context | Lưu exemplar và cho phép truy vấn hoặc điều hướng tới trace |
| Traces → metrics | Service/resource, operation và khoảng thời gian | Truy vấn metrics theo cùng service/operation/time window |
| Correlation giữa services | Trace ID xuyên suốt request và service identity | Tìm trace và lọc spans theo service |

Không phải mọi hướng liên kết đều là một đường dẫn UI tự động. Traces → metrics thường là truy vấn theo Resource, operation và thời gian; metrics → traces thường cần exemplar. Hãy xác định rõ backend đang hỗ trợ query, link hay cả hai.

## 2. Các khóa correlation trong OpenTelemetry

Trace context có hai định danh quan trọng:

- **Trace ID:** định danh toàn bộ trace, được giữ xuyên suốt các service tham gia request.
- **Span ID:** định danh một span cụ thể bên trong trace.

Trace ID giúp gom các spans thành một request phân tán. Span ID giúp xác định log được phát trong ngữ cảnh của thao tác nào. Một log record được tạo khi span đang active có thể mang cả Trace ID và Span ID.

W3C Trace Context truyền trace context giữa các dịch vụ qua header HTTP như **traceparent** và có thể có **tracestate**. Ứng dụng không nên tự sinh một trace ID mới cho mỗi log hoặc tự ghi đè context đang được propagate. Java Agent hoặc SDK phải tạo và truyền context theo instrumentation phù hợp.

Các giá trị ID được biểu diễn dưới dạng chuỗi hexadecimal. Trace ID có 32 ký tự hex; Span ID có 16 ký tự hex. Khi backend nhận dữ liệu, kiểm tra giá trị không bị cắt, thêm prefix, đổi sang UUID có dấu gạch ngang hoặc bị chuyển thành số. Dùng exact-match trên giá trị chuẩn.

OpenTelemetry LogRecord có trường trace context riêng cho Trace ID và Span ID. Khi log được chuyển sang backend khác, exporter hoặc log pipeline có thể ánh xạ chúng thành field như **trace_id**, **trace.id**, **traceId**, **span_id** hoặc tên riêng của vendor. Tên field có thể khác, nhưng giá trị phải giữ nguyên semantics.

## 3. Resource identity giúp phân biệt nguồn phát

Trace ID nối các record trong cùng request; Resource attributes giúp xác định request đến từ dịch vụ và môi trường nào. Các thuộc tính thường cần được giữ nhất quán gồm:

| Resource attribute | Ý nghĩa |
|---|---|
| service.name | Tên logic của dịch vụ |
| service.namespace | Nhóm hoặc miền dịch vụ |
| service.version | Phiên bản đang chạy |
| service.instance.id | Instance cụ thể |
| deployment.environment.name | Môi trường triển khai |
| k8s.namespace.name | Kubernetes namespace nếu có |

Không dùng tên pod thay cho service.name: mỗi replica sẽ bị xem là một service khác nhau. Không gán cùng một Resource environment cố định tại gateway chung nếu gateway nhận telemetry từ nhiều môi trường.

Backend có thể lưu Resource attributes trong metadata riêng, trong label, hoặc lặp lại thành field của từng record. Kiểm tra cách backend biểu diễn chúng trước khi tạo query. Khi so sánh traces và logs, dùng cùng service identity và environment để tránh ghép log từ service khác có trace ID bị ghi sai.

## 4. Đưa trace context vào log của Java/Spring Boot

Để liên kết log với trace, log cần được phát trong context của span đang active. Java Agent và logging instrumentation có thể đưa trace ID/span ID vào MDC hoặc log record tùy framework, bridge và cấu hình. Với ứng dụng dùng OpenTelemetry Logs SDK, context có thể được gắn trực tiếp vào LogRecord.

Một log JSON minh họa sau khi đã được instrumentation bổ sung context:

~~~json
{
  "timestamp": "2026-12-05T09:15:21.438Z",
  "severity_text": "ERROR",
  "body": "Payment provider timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service_name": "checkout-api",
  "service_version": "2.8.0",
  "deployment_environment": "staging",
  "exception_type": "java.net.SocketTimeoutException"
}
~~~

Đây là ví dụ cấu trúc dữ liệu đã được chuẩn hóa. Tên field thực tế phụ thuộc logging encoder, appender và backend mapping. Nếu Collector nhận log dạng text tự do, cần parse có kiểm soát hoặc thay đổi ứng dụng để phát structured JSON. Không dùng regex phỏng đoán trace ID từ nội dung message nếu có thể truyền nó thành field riêng.

Một log line không có Trace ID có thể được phát ngoài request context, chẳng hạn log khởi động, scheduled task hoặc background worker không gắn với trace. Không tự điền trace ID giả cho các log này. Nếu log được phát trong request nhưng thiếu ID, cần kiểm tra context propagation và logging instrumentation.

## 5. Context propagation trong luồng xử lý bất đồng bộ

Trong Spring Boot, request có thể đi qua servlet filter, controller, service, executor, CompletableFuture, Reactor pipeline hoặc message consumer. Trace context chỉ được liên kết đúng nếu instrumentation truyền context qua các ranh giới đó.

Các tình huống cần kiểm tra:

- Thread pool: context phải được capture khi submit task và restore khi task chạy.
- CompletableFuture: callback chạy ở thread khác vẫn cần context đúng.
- Reactor: context reactive không đồng nhất với ThreadLocal; cần instrumentation tương thích.
- Messaging: producer inject trace context vào message metadata; consumer extract context khi xử lý.
- Scheduled/background job: nếu bắt đầu một trace mới, log phải gắn với trace mới đó.

Không tự copy Trace ID từ một request trước đó vào thread-local dùng chung. Thread pool tái sử dụng thread; context không được restore hoặc clear đúng cách có thể làm log của request sau mang nhầm trace ID.

Khi điều tra, tạo một request thử nghiệm qua nhiều tầng và xác nhận trace ID giống nhau ở server span, client span, message consumer span và log tương ứng. Span ID phải khác nhau giữa các thao tác; điều đó là bình thường.

## 6. Kiểm chứng đường liên kết logs → traces

Đường logs → traces dựa trên việc log backend lưu trace ID có thể truy vấn và người vận hành có cách mở trace tương ứng.

Thực hiện theo trình tự:

1. Tạo một request có kết quả xác định, ví dụ một request thanh toán thử nghiệm trong staging.
2. Lấy Trace ID từ trace backend.
3. Tìm log backend bằng exact-match trên trường trace ID.
4. Xác nhận log có cùng Trace ID và service/environment phù hợp.
5. Nếu có Span ID, xác nhận log thuộc span mong đợi trong trace.
6. Kiểm tra backend có thể mở trace theo ID hoặc cung cấp link tới trace backend.

Tên trường truy vấn không đồng nhất. Một backend có thể dùng trace_id, backend khác dùng trace.id, hoặc cần cấu hình mapping từ field chuẩn sang field nội bộ. Tạo một bảng mapping cho từng backend thay vì giả định query field của sản phẩm này dùng được cho sản phẩm khác.

Field trace ID nên được lưu dưới dạng keyword/exact string, không tokenize như nội dung văn bản. Không chuyển nó thành số nguyên vì giá trị dài hơn giới hạn số nguyên chính xác ở nhiều hệ thống.

## 7. Kiểm chứng đường liên kết traces → logs

Ở chiều ngược lại, trace backend cần có khả năng truy vấn log records liên quan. Có hai cách thường gặp:

- Trace backend hoặc observability platform truy vấn log backend theo trace ID.
- Người vận hành sao chép Trace ID từ trace và chạy truy vấn trực tiếp ở log backend.

Truy vấn nên lọc theo nhiều điều kiện:

- Trace ID exact-match.
- Khoảng thời gian quanh start/end time của trace.
- service.name hoặc service instance nếu cần.
- Environment/tenant.
- Span ID nếu cần log của một span cụ thể.

Khoảng thời gian giúp giảm lượng dữ liệu phải quét và tránh nhầm log cũ nếu backend có mapping hoặc retention phức tạp. Dùng UTC hoặc timestamp có timezone rõ ràng; kiểm tra sự khác nhau giữa event timestamp và ingestion timestamp.

Nếu backend cung cấp trace-to-logs link tự động, xác minh query được tạo ra có dùng đúng trace ID, time range và Resource fields. Không đánh giá tính năng chỉ qua việc một nút xuất hiện trên màn hình.

## 8. Liên kết metrics với traces bằng exemplars

Metrics thường tổng hợp nhiều request thành một time series. Vì vậy một metric data point không có một Trace ID duy nhất đại diện cho toàn bộ nhóm. **Exemplar** giải quyết một phần vấn đề này bằng cách giữ một measurement mẫu kèm trace context, thường gồm Trace ID và Span ID.

Ví dụ, một histogram ghi nhận thời lượng request. Một exemplar có thể lưu trace context của một request nằm trong bucket tương ứng. Khi metrics backend hỗ trợ exemplars, người vận hành có thể truy vấn mẫu đó và mở trace để xem chi tiết request.

Một exemplar minh họa:

~~~json
{
  "value": 0.842,
  "timestamp": "2026-12-05T09:15:21.438Z",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Đây là biểu diễn khái niệm; định dạng lưu trữ và query exemplar phụ thuộc backend. Không phải exporter hoặc metrics store nào cũng giữ exemplar. Một số backend chỉ hỗ trợ exemplar với loại metric hoặc giao thức ingest nhất định.

Để kiểm chứng:

1. Xác nhận SDK/Collector tạo exemplar và exemplar có trace context.
2. Kiểm tra exporter không loại bỏ exemplar khi chuyển đổi protocol.
3. Gửi metric tới backend có hỗ trợ exemplar.
4. Truy vấn data point và xác nhận exemplar được lưu cùng metric.
5. Mở trace bằng Trace ID trong exemplar.
6. Kiểm tra trace còn tồn tại trong trace backend và người dùng có quyền truy cập.

Nếu metrics hiển thị đúng nhưng không có exemplar, không kết luận traces bị lỗi. Hãy kiểm tra lần lượt instrumentation, sampler, SDK reader/exporter, Collector pipeline, exporter protocol và khả năng lưu exemplar của backend.

## 9. Traces → metrics là truy vấn theo ngữ cảnh

Không phải mọi liên kết metrics-traces đều cần exemplar. Từ một trace, người vận hành có thể xác định:

- Service và service instance.
- Operation/span name.
- Span kind như SERVER hoặc CLIENT.
- Khoảng thời gian trace hoạt động.
- Status và thuộc tính liên quan.

Sau đó dùng các thuộc tính này để truy vấn metrics cùng service và operation trong khoảng thời gian phù hợp. Đây là correlation theo Resource và thời gian, không phải quan hệ một-một giữa trace và metric data point.

Ví dụ, khi một trace cho thấy request gọi dependency mất 800 ms, truy vấn histogram duration của client spans thuộc service đó trong cửa sổ thời gian quanh request. Nếu p95 của dependency cũng tăng trong khoảng đó, có bằng chứng cho thấy vấn đề rộng hơn một request riêng lẻ.

Khi xây query, bảo đảm metric và span có cùng boundary. Server span đo thời gian xử lý request ở service; client span đo thời gian gọi dependency. Không so sánh server duration với metric client duration rồi kết luận chúng là cùng một đại lượng.

## 10. Backend có thể triển khai correlation theo nhiều cách

Backend không nhất thiết dùng cùng giao diện hoặc cùng thuật ngữ. Hãy đánh giá theo capability thay vì vị trí nút bấm.

| Capability | Câu hỏi cần kiểm tra | Bằng chứng |
|---|---|---|
| Exact trace lookup | Có truy vấn được trace theo ID không? | Query trả đúng một trace hoặc trace tương ứng |
| Log field search | Có tìm log bằng trace ID chính xác không? | Log record trả về có cùng ID |
| Trace-to-logs | Có truy vấn log theo trace, service và time range không? | Kết quả chỉ ra log liên quan |
| Logs-to-traces | Có mở trace từ log record không? | Trace lookup dùng đúng Trace ID |
| Exemplar storage | Metrics backend có giữ trace context trên exemplar không? | Exemplar đọc lại vẫn có ID |
| Exemplar navigation | Có mở trace từ exemplar không? | Link hoặc query tới trace backend hoạt động |
| Resource filtering | Có lọc cùng service/environment trên các tín hiệu không? | Query cho ra cùng identity |
| Retention compatibility | Log, trace và metric còn tồn tại trong khoảng thời gian tương ứng không? | Các truy vấn đều trả dữ liệu trong retention |

Một số sản phẩm cung cấp trace-to-logs hoặc logs-to-traces qua cấu hình data source, derived field, field mapping, query template hay data link. Một số hệ thống chỉ cung cấp API/query và yêu cầu người vận hành tự mở backend khác. Cả hai cách đều có thể đáp ứng correlation nếu dữ liệu và quyền truy cập được giữ đúng.

Không suy ra tính năng chỉ từ tên sản phẩm. Phiên bản, edition, plugin, cấu hình data source và quyền của người dùng có thể làm capability khác nhau ngay trong cùng một backend.

## 11. Lập bảng mapping cho từng backend

Khi dùng nhiều backend, lập một bảng hợp đồng field để nhóm phát triển và vận hành biết tên nào tương ứng với trường OpenTelemetry:

| Ý nghĩa chuẩn | Log backend | Trace backend | Metrics backend |
|---|---|---|---|
| Trace ID | Field exact string theo mapping | Trace identifier | Exemplar trace context |
| Span ID | Field exact string theo mapping | Span identifier | Exemplar span context nếu được giữ |
| Service name | Field/label Resource | Resource attribute | Resource hoặc metric label |
| Environment | Field/label Resource | Resource attribute | Resource hoặc metric label |
| Event timestamp | Timestamp field | Span start/end time | Data point timestamp |
| Operation | Log attribute nếu có | Span name | Metric dimension nếu được cấu hình |

Tên cụ thể phụ thuộc backend. Ví dụ một log backend có thể lưu Trace ID thành **trace_id**, một hệ thống khác dùng **trace.id**; metrics backend có thể lưu Resource thành labels, Resource group hoặc metadata riêng. Không đổi tên tùy tiện ở Collector chỉ để làm cho một backend trông giống backend khác nếu việc đó phá semantic convention hoặc làm mất dữ liệu gốc.

Nên giữ một tên chuẩn nội bộ trong hợp đồng telemetry và cấu hình mapping tại ranh giới backend. Nếu phải đổi tên, ghi rõ mapping và kiểm thử query sau thay đổi.

## 12. Kiểm chứng bằng query hoặc API, không chỉ bằng UI

Giao diện có thể thay đổi giữa phiên bản hoặc bị ẩn theo quyền. Một kiểm chứng đáng tin cậy nên có thể chạy lại bằng query/API:

1. Gửi request thử nghiệm và ghi lại Trace ID đã biết.
2. Query trace backend bằng ID đó.
3. Query log backend bằng cùng Trace ID.
4. Query logs theo Trace ID, service và time range để kiểm tra lọc chéo.
5. Query metrics trong cùng time range và Resource.
6. Nếu có exemplar, đọc data point và xác nhận Trace ID của exemplar.
7. Kiểm tra target link hoặc endpoint API được tạo ra nếu backend cung cấp navigation.

Kết quả nên lưu lại trong test report gồm request marker, Trace ID, service, thời điểm, query đã dùng và số record tìm được. Không cần lưu dữ liệu nhạy cảm hoặc toàn bộ log body; chỉ lưu metadata đủ để tái lập phép kiểm tra.

Nếu UI cung cấp một thao tác điều hướng, kiểm tra URL hoặc query đích có đúng Trace ID và backend đích hay không. Nếu UI không có thao tác đó nhưng query thủ công vẫn trả đúng dữ liệu, correlation ở tầng dữ liệu vẫn hoạt động; chỉ capability điều hướng tích hợp chưa có hoặc chưa được cấu hình.

## 13. Ví dụ query minh họa theo từng loại backend

Các cú pháp sau chỉ minh họa cách tìm cùng một Trace ID. Tên field và cú pháp thực tế phải được thay theo schema của backend đang dùng.

LogQL-style query:

~~~text
{service_name="checkout-api"} | json | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

SQL-style query:

~~~sql
SELECT timestamp, service_name, span_id, severity_text, body
FROM application_logs
WHERE trace_id = '4bf92f3577b34da6a3ce929d0e0e4736'
ORDER BY timestamp;
~~~

Search API-style filter:

~~~json
{
  "query": {
    "term": {
      "trace_id.keyword": "4bf92f3577b34da6a3ce929d0e0e4736"
    }
  }
}
~~~

Không copy nguyên query trên vào mọi backend. Ví dụ LogQL cần label selector và parser phù hợp; SQL cần bảng/cột đúng; search API cần field exact-match đã được index. Mục tiêu là xác minh giá trị trace ID được truy vấn như một định danh chính xác.

## 14. Kiểm tra timestamp, clock skew và retention

Correlation có thể thất bại dù trace ID đúng nếu các backend tìm kiếm theo cửa sổ thời gian không tương thích.

Các yếu tố cần kiểm tra:

- Log event timestamp là thời điểm sự kiện xảy ra hay thời điểm Collector nhận log.
- Trace backend dùng span start/end time theo UTC hay timezone khác.
- Metrics backend gắn exemplar vào data point timestamp nào.
- Host/container có đồng bộ clock bằng NTP hoặc cơ chế tương đương không.
- Pipeline có thêm độ trễ do batch, queue, retry hoặc export không.
- Retention của logs, traces và metrics có chênh lệch hay không.

Log có thể đến backend sau trace do batching hoặc retry. Khi query traces → logs, dùng time range có độ rộng phù hợp và ưu tiên event timestamp nếu backend hỗ trợ. Không dùng một cửa sổ quá hẹp chỉ quanh thời điểm ingest.

Retention cũng ảnh hưởng correlation: trace có thể hết hạn trước log hoặc ngược lại. Exemplar còn được lưu trong metrics nhưng trace được tham chiếu đã hết retention thì liên kết không thể mở được. Đặt retention theo nhu cầu điều tra và quy định lưu trữ của hệ thống.

## 15. Sampling và sự không đầy đủ của correlation

Sampling có thể làm một hướng liên kết không còn dữ liệu đích:

- Head sampling ở Java Agent có thể loại trace trước khi spans tới Collector.
- Tail sampling ở Collector có thể giữ hoặc loại trace sau khi nhận spans.
- Logs có thể được export độc lập với traces, nên log còn nhưng trace đã bị sample out.
- Exemplar chỉ có thể tham chiếu trace context có trong measurement và trace đó phải còn được lưu.

Vì vậy, không yêu cầu mọi log đều phải mở được trace. Hãy xác định chính sách sampling và mục tiêu correlation. Với request lỗi cần điều tra, có thể dùng sampler giữ lỗi hoặc chính sách tail sampling phù hợp; nhưng phải đánh giá chi phí và bảo đảm các spans của cùng trace được xử lý đúng.

Nếu logs được giữ 100% còn traces chỉ giữ một tỷ lệ, một log có trace ID vẫn hữu ích để nhóm log cùng request, nhưng trace backend có thể không tìm thấy trace. Có thể phân biệt rõ ba trạng thái trong test report: trace context không được tạo, trace không được gửi, hoặc trace đã được sample out.

## 16. Không dùng Baggage thay cho trace ID

W3C Baggage truyền các thuộc tính context bổ sung giữa services, ví dụ tenant class hoặc thông tin nghiệp vụ đã được phép propagate. Baggage không thay thế Trace ID hoặc Span ID:

- Trace ID xác định trace.
- Span ID xác định span.
- Baggage mang metadata bổ sung theo policy.

Không đưa thông tin nhạy cảm, credential, email hoặc dữ liệu cá nhân vào Baggage. Baggage có thể được propagate qua nhiều service và có thể được ghi vào telemetry nếu instrumentation cấu hình như vậy. Chỉ truyền các key cần thiết, giới hạn kích thước và xác định rõ trust boundary.

Không tự tạo một baggage key chứa Trace ID để làm correlation. Dùng trace context chuẩn do OpenTelemetry quản lý.

## 17. Bảo mật và quyền truy cập khi liên kết

Correlation giúp người vận hành nhìn thấy nhiều dữ liệu liên quan trong cùng một request. Điều đó cũng có nghĩa quyền truy cập phải được đánh giá trên toàn bộ đường liên kết.

Ví dụ, người dùng có quyền xem log có thể bấm sang trace backend. Nếu trace backend có dữ liệu nhạy cảm hoặc tenant khác, link có thể mở ra dữ liệu mà người dùng không được phép xem. Tương tự, một query template có thể bỏ mất filter tenant khi chuyển backend.

Kiểm tra:

- Trace ID không phải secret và không thay thế authentication.
- Người dùng có quyền đọc cả backend nguồn lẫn backend đích hay không.
- Tenant/environment filter có được giữ khi chuyển sang backend khác không.
- Log body, span attributes và exemplar không làm lộ dữ liệu nhạy cảm.
- Query link có thể bị sửa Trace ID hoặc tenant trong URL hay không.
- Backend có audit log cho truy vấn dữ liệu nhạy cảm không.

Không dùng Trace ID làm bằng chứng người dùng được quyền truy cập request. Mọi backend vẫn phải thực thi authentication và authorization riêng.

## 18. Quy trình kiểm chứng correlation end-to-end

Một bài kiểm chứng có thể thực hiện bằng một request marker riêng trong staging:

1. Chọn một endpoint thử nghiệm và tạo request với marker không chứa dữ liệu nhạy cảm.
2. Xác nhận Java Agent/SDK tạo trace và propagate context qua các service.
3. Lấy Trace ID và Span ID từ trace backend.
4. Tìm log của request bằng Trace ID; kiểm tra Span ID, service identity và timestamp.
5. Từ log record, query trace backend bằng cùng Trace ID.
6. Từ trace, query metrics theo service, operation và time window.
7. Nếu metrics backend hỗ trợ exemplar, xác nhận exemplar có Trace ID và mở được trace.
8. Lặp lại với request lỗi và request đi qua async/message boundary.
9. Lặp lại với sampling được bật để hiểu record nào có thể bị thiếu.
10. Kiểm tra tenant, environment và quyền truy cập ở cả ba backend.

Kết quả mong đợi:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Trace propagation | Trace ID nhất quán qua các service |
| Span identity | Mỗi span có Span ID riêng |
| Log correlation | Log trong span context có đúng Trace ID/Span ID |
| Resource consistency | Service/environment đúng trên traces, logs và metrics |
| Metrics correlation | Metrics phản ánh đúng operation và time window |
| Exemplars | Nếu được hỗ trợ, exemplar giữ trace context hợp lệ |
| Backend query | Exact-match và time-range query trả dữ liệu mong đợi |
| UI navigation | Nếu được hỗ trợ, link mở đúng backend và đúng ID |
| Authorization | Người dùng chỉ xem được tenant và dữ liệu được cấp quyền |

Không đánh dấu toàn bộ correlation là PASS chỉ vì một log record có trace ID. Cần ghi rõ từng hướng liên kết đã kiểm chứng và capability nào backend không hỗ trợ.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Trace có nhưng không tìm thấy log | Logging instrumentation không đưa context vào log hoặc log pipeline bỏ field | Kiểm tra active span, MDC/LogRecord và parser |
| Log có trace ID nhưng trace backend không tìm thấy | Trace bị sample out, export lỗi hoặc retention hết hạn | Kiểm tra sampler, exporter failures và retention |
| Log tìm được nhưng link mở sai trace | Field mapping sai hoặc ID bị biến đổi | Kiểm tra exact value, field type và link template |
| Chỉ một số service có trace ID trong log | Async context propagation hoặc logging config không đồng nhất | Kiểm tra thread pool, Reactor, messaging và agent version |
| Span ID trong log không khớp span | Log phát ngoài active span hoặc context bị stale | Kiểm tra span lifecycle và MDC cleanup |
| Metrics có nhưng không có exemplar | SDK/exporter/backend không giữ exemplar hoặc sampling loại trace | Kiểm tra từng chặng từ measurement tới backend |
| Exemplar có ID nhưng không mở được trace | Trace không tồn tại, retention khác nhau hoặc thiếu quyền | Query trace trực tiếp và kiểm tra authorization |
| Traces và logs không khớp thời gian | Clock skew hoặc dùng ingestion timestamp | Đồng bộ clock và truy vấn theo event timestamp |
| Query trả quá nhiều log | Thiếu exact-match, service hoặc time filter | Dùng field keyword và điều kiện Resource |
| Link hoạt động với admin nhưng không với user | Quyền backend hoặc datasource khác nhau | Kiểm tra RBAC/tenant và quyền truy vấn cross-backend |
| Correlation sai tenant | Dùng Resource/header do client tự khai báo làm trust source | Xác thực workload identity và gắn tenant từ nguồn tin cậy |

## 20. Quy trình vận hành và duy trì correlation

1. Chuẩn hóa trace context theo W3C Trace Context và dùng OpenTelemetry SDK/Agent tương thích.
2. Đảm bảo logging instrumentation gắn Trace ID và Span ID khi có active span.
3. Phát logs có cấu trúc hoặc parse field correlation thành trường riêng.
4. Giữ Resource identity nhất quán giữa traces, metrics và logs.
5. Xác định backend field mapping cho Trace ID, Span ID, service, environment và timestamp.
6. Xác nhận log backend hỗ trợ exact-match và trace backend hỗ trợ lookup theo ID.
7. Xác nhận metrics backend có lưu exemplar nếu cần metrics-to-traces.
8. Kiểm tra sampling, retention, clock synchronization và tenant authorization.
9. Tạo kiểm thử end-to-end cho request thành công, request lỗi và async/message flow.
10. Ghi lại query/API và capability thực tế của từng backend; chỉ mô tả UI navigation khi đã kiểm chứng trên đúng phiên bản và quyền người dùng.
11. Chạy lại kiểm thử sau khi đổi Java Agent, Collector, exporter, backend mapping hoặc retention policy.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, correlation bền vững bắt đầu từ trace context và Resource identity được giữ đúng qua ứng dụng Java/Spring Boot, Collector và backend. Trace ID/Span ID cho phép tìm logs và traces; exemplars có thể nối metrics về trace; service, environment và timestamp giúp thu hẹp truy vấn. Kiểm chứng bằng query/API và capability matrix giúp phân biệt dữ liệu đã liên kết với tính năng điều hướng mà từng backend thực sự cung cấp, kể cả khi giao diện của chúng khác nhau.
