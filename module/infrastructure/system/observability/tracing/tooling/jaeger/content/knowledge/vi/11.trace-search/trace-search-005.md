# Tra cứu trực tiếp bằng trace ID từ log, cảnh báo hoặc ứng dụng

## Mục tiêu và bối cảnh

Khi một request thất bại hoặc có độ trễ bất thường, log thường là nơi đội vận hành phát hiện đầu tiên. Một dòng log có thể chứa `trace_id`; cảnh báo có thể đính kèm trace exemplar; ứng dụng có thể trả trace ID trong response header để người dùng gửi lại khi báo lỗi. Từ định danh đó, người vận hành có thể mở đúng trace trong Jaeger và xem toàn bộ các span liên quan.

Jaeger v2 cung cấp Query API và Jaeger UI để tìm trace đã được lưu trong storage. Tra cứu trực tiếp bằng trace ID thường nhanh hơn lọc theo service, operation và khoảng thời gian khi đã có định danh từ nguồn khác. Tuy nhiên, trace ID chỉ là khóa tương quan. Nó không chứng minh trace đã được lấy mẫu, ingest thành công hoặc còn trong thời hạn lưu trữ.

Bài học này thuộc chương **Tìm kiếm trace** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Nội dung tập trung vào cách lấy đúng trace ID từ log, cảnh báo và ứng dụng; cách xác nhận định dạng; tra cứu trong Jaeger UI hoặc API; và xử lý trường hợp không tìm thấy trace.

## Trace ID là gì và khác Span ID như thế nào?

`trace_id` định danh toàn bộ hành trình phân tán. Mọi span thuộc cùng trace chia sẻ trace ID đó, kể cả khi được tạo trong các tiến trình hoặc dịch vụ khác nhau. `span_id` định danh một thao tác cụ thể bên trong trace. Một trace thường có nhiều span ID nhưng chỉ có một trace ID.

Theo OpenTelemetry Trace API:

- Trace ID có 16 byte, được biểu diễn bằng 32 ký tự hexadecimal chữ thường.
- Span ID có 8 byte, được biểu diễn bằng 16 ký tự hexadecimal chữ thường.
- Cả hai định danh hợp lệ đều phải có ít nhất một byte khác 0.
- Cặp `(trace_id, span_id)` xác định một span; chỉ có span ID thì không đủ để xác định duy nhất span trên toàn hệ thống.

Ví dụ:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
```

Trong một số hệ thống Jaeger cũ, trace ID 64-bit có thể được hiển thị dưới dạng 16 ký tự hexadecimal. Với dữ liệu OTLP/OpenTelemetry hiện đại, định dạng chuẩn là trace ID 128-bit, tức 32 ký tự. Không tự thêm số 0, cắt bớt hoặc đổi ID chỉ vì độ dài khác kỳ vọng; trước hết xác định nguồn dữ liệu và định dạng API đang sử dụng.

Trace ID không phải request ID nghiệp vụ. Một request ID do API gateway tạo ra có thể dùng để tìm log hoặc đối chiếu ticket, nhưng không tự động là trace ID. Chỉ dùng giá trị được instrumentation hoặc trace context cung cấp để truy vấn Jaeger.

## Trace ID trong W3C Trace Context

OpenTelemetry thường dùng W3C Trace Context để truyền thông tin tracing qua HTTP. Header `traceparent` có cấu trúc:

```text
<version>-<trace-id>-<parent-id>-<trace-flags>
```

Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong ví dụ này:

- `00` là version của định dạng header.
- `4bf92f3577b34da6a3ce929d0e0e4736` là trace ID.
- `00f067aa0ba902b7` là span ID của thao tác cha được truyền sang request kế tiếp.
- `01` là trace flags; bit sampled được bật.

Khi service B nhận request, nó giữ trace ID, tạo span ID mới cho server span và đặt parent span ID bằng ID được truyền trong header. Khi service B gọi service C, header mới vẫn giữ trace ID nhưng parent ID đổi thành span ID hiện tại của service B. Nhờ vậy, Jaeger có thể ghép span từ nhiều dịch vụ thành một trace.

`tracestate` có thể mang thông tin riêng của tracing vendor. Không dùng `tracestate` thay cho trace ID. Cũng không copy nguyên `traceparent` làm giá trị tìm kiếm: hãy lấy đúng phần trace ID hoặc dùng trace ID được log correlation ghi riêng.

## Lấy trace ID từ log

### Ghi trace context thành trường có cấu trúc

Log nên ghi `trace_id`, `span_id` và có thể `trace_flags` thành các trường riêng thay vì chỉ ghép vào nội dung message. OpenTelemetry Logs Data Model có các trường TraceId và SpanId; với log format không phải OTLP, quy ước tương thích dùng tên `trace_id`, `span_id` và `trace_flags` ở dạng hexadecimal chữ thường.

Ví dụ JSON log:

```json
{
  "timestamp": "2026-12-08T10:15:30.125Z",
  "severity": "ERROR",
  "service": "checkout-service",
  "service_version": "2.4.1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "message": "Payment authorization timed out"
}
```

Với cấu trúc này, hệ thống log có thể lọc chính xác theo `trace_id` và `span_id`. Nếu chỉ ghi ID trong chuỗi message, truy vấn thường phụ thuộc vào full-text index và dễ nhầm với ID khác.

### Tích hợp MDC trong ứng dụng Java

OpenTelemetry Java agent có instrumentation cho một số logging framework để đưa trace ID, span ID và trace flags vào MDC. Với Logback/Log4j, tên key mặc định thường là `trace_id`, `span_id` và `trace_flags`, nhưng cần kiểm tra instrumentation và phiên bản agent đang dùng. Spring Boot/Micrometer hoặc cấu hình logging riêng có thể dùng tên key khác như `traceId`/`spanId`.

Ví dụ Logback pattern khi MDC đã được populate:

```xml
<pattern>
  %d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [%thread] \
  trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags} \
  %logger{36} - %msg%n
</pattern>
```

Với log JSON, hãy cấu hình encoder ghi các MDC key thành field riêng. Không giả định thêm `%X{trace_id}` là đủ nếu agent chưa bật logging instrumentation hoặc log được phát ngoài phạm vi span hiện hành.

### Khi log không có trace ID

Một số nguyên nhân thường gặp:

- Log được ghi trước khi server span được tạo hoặc sau khi span đã kết thúc.
- Code chạy trên executor/thread khác và context không được truyền.
- Logging instrumentation/MDC bridge chưa được bật hoặc key trong pattern không đúng.
- Log được phát từ tiến trình nền không có trace context.
- SDK có span context nhưng trace không được recording do sampler.
- Log pipeline đã loại field `trace_id` hoặc chuyển tên field khi parse.

Nếu log được ghi trong một request có trace nhưng không có ID, kiểm tra context propagation và cấu hình MDC trước khi thay đổi Jaeger. Jaeger không thể bổ sung trace ID vào log đã được ghi mà không có context.

## Lấy trace ID từ cảnh báo và metric exemplar

Không phải mọi alert đều gắn với một trace duy nhất. Cảnh báo `p99 latency > SLO` thường tổng hợp nhiều request trong một khoảng thời gian; không nên gắn tùy tiện trace ID của một request bất kỳ rồi xem đó là nguyên nhân của toàn bộ cảnh báo.

Có hai trường hợp cần phân biệt:

1. **Cảnh báo gắn với một request cụ thể:** ví dụ hệ thống hỗ trợ khách hàng gửi trace ID của request lỗi. Có thể dùng ID đó để mở đúng trace.
2. **Cảnh báo tổng hợp từ metric:** ví dụ histogram latency hoặc error rate vượt ngưỡng. Dùng metric exemplar nếu backend metrics lưu trace ID của một phép đo mẫu; exemplar cung cấp liên kết từ điểm đo đến trace đại diện.

Exemplar giúp chuyển từ biểu đồ metric sang một trace cụ thể. Nó không có nghĩa trace đó là request duy nhất gây ra cảnh báo hoặc đại diện đầy đủ cho toàn bộ population. Khi điều tra p95/p99, hãy xem nhiều trace và so sánh với metric tổng thể.

Một alert payload có thể mang các trường sau nếu nguồn sự kiện thực sự có dữ liệu:

```json
{
  "alert": "CheckoutRequestFailed",
  "service": "checkout-service",
  "environment": "production",
  "observed_at": "2026-12-08T10:15:30Z",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "runbook": "checkout-error-investigation"
}
```

Nếu alert chỉ có service, thời gian và metric label, hãy bắt đầu tìm kiếm theo service/operation/time range trong Jaeger rồi chọn trace đại diện. Không tự tạo trace ID từ alert name hoặc request ID.

## Lấy trace ID từ ứng dụng Java/Spring Boot

Ứng dụng có thể đưa trace ID vào response header để người gọi gửi lại khi báo lỗi. Đây là một header tùy biến của ứng dụng, ví dụ `X-Trace-Id`; nó không thay thế header W3C `traceparent` dùng để truyền context giữa các dịch vụ.

Với OpenTelemetry API, lấy ID từ span hiện hành:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import jakarta.servlet.http.HttpServletResponse;

void addTraceIdHeader(HttpServletResponse response) {
    SpanContext context = Span.current().getSpanContext();
    if (context.isValid()) {
        response.setHeader("X-Trace-Id", context.getTraceId());
    }
}
```

Gọi helper khi server span đang active, chẳng hạn trong tầng web đã được instrumentation bao quanh. Nếu gọi sau khi request span đã kết thúc hoặc trên thread không có context, `Span.current()` có thể trả về span không hợp lệ và không có trace ID.

Với Spring Boot dùng Micrometer Tracing thay vì truy cập OpenTelemetry API trực tiếp, có thể lấy trace ID từ current span của Micrometer Tracer. Không khởi tạo trace ID mới chỉ để trả response header; ID phải thuộc request đang xử lý.

Trước khi công bố trace ID ra response, cân nhắc chính sách API và quyền truy cập telemetry. Trace ID không phải credential, nhưng có thể giúp người có quyền query tìm ra attributes, URL, exception và dữ liệu vận hành nhạy cảm. Chỉ cung cấp ID khi phù hợp với mô hình hỗ trợ và bảo mật.

## Tra cứu trace ID trong Jaeger UI

Khi đã có trace ID, thực hiện các bước sau:

1. Mở Jaeger UI, mặc định thường là `http://localhost:16686` trong môi trường local.
2. Chọn chức năng tìm kiếm trace và nhập trace ID đầy đủ vào trường Trace ID.
3. Kiểm tra ID không có khoảng trắng, dấu ngoặc, dấu nháy hoặc phần `span_id` ghép nhầm vào.
4. Mở kết quả để xem trace timeline, root span, span con, service, duration, status, attributes, events và links.
5. Nếu cần điều tra một thao tác cụ thể, dùng `span_id` lấy từ log để xác định span tương ứng trong trace.

Khi truy vấn bằng ID, không cần đoán operation hoặc service trước. Tuy nhiên, UI vẫn chỉ hiển thị trace còn trong storage và thuộc backend mà query service đang đọc. Nếu môi trường có nhiều cluster hoặc tenant, xác nhận đang mở đúng Jaeger endpoint.

### Tra cứu bằng Query API v3

Jaeger v2.23 cung cấp HTTP Query API v3 ổn định trên query HTTP port mặc định `16686`. Có thể lấy trace theo ID bằng endpoint:

```text
GET /api/v3/traces/{trace-id-hex-string}
```

Ví dụ:

```bash
curl --fail --silent --show-error \
  "http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736?prettyPrint=true"
```

API trả dữ liệu trace theo định dạng OTLP JSON. Đây là API phù hợp cho tích hợp tự động cần truy xuất trace theo ID. Với client gRPC, Jaeger v2 cung cấp `jaeger.api_v3.QueryService` trên cổng mặc định `16685`.

Jaeger UI có thể dùng một số endpoint HTTP nội bộ dưới `/api/`; các endpoint nội bộ không phải hợp đồng tích hợp ổn định và có thể thay đổi. Với ứng dụng bên ngoài, ưu tiên Query API v3 được tài liệu hóa thay vì phụ thuộc vào endpoint nội bộ mà UI đang gọi.

## Dùng trace ID để đi từ log đến span cụ thể

Một quy trình thường gặp khi nhận log lỗi:

1. Tìm log theo error code, service, pod hoặc khoảng thời gian.
2. Lấy `trace_id` từ field có cấu trúc; giữ thêm `span_id`, timestamp, service version và environment.
3. Mở trace trong Jaeger UI hoặc gọi Query API v3 bằng trace ID.
4. Xác định span có `span_id` trùng với log để biết thao tác phát log.
5. Đọc span cha và các span con để hiểu request đi qua những dependency nào.
6. Kiểm tra attributes, status và events để tìm bằng chứng về HTTP/database/messaging operation.
7. Đối chiếu các log khác có cùng trace ID để ghép diễn biến giữa dịch vụ.
8. Ghi lại trace ID và span ID trong ticket/runbook để đội khác có thể mở lại đúng dữ liệu.

Trace ID tìm toàn bộ trace; span ID giúp khoanh vùng một thao tác. Nếu nhiều log trong cùng trace có span ID khác nhau, đó là bình thường: mỗi log được phát trong context của span tương ứng.

## Ví dụ điều tra từ log lỗi

Giả sử log aggregator trả về:

```json
{
  "timestamp": "2026-12-08T10:15:30.125Z",
  "level": "ERROR",
  "service": "payment-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "authorization provider timeout"
}
```

Thực hiện:

1. Sao chép nguyên `trace_id` là `4bf92f3577b34da6a3ce929d0e0e4736`.
2. Dán vào trường Trace ID trong Jaeger UI hoặc dùng endpoint Query API v3.
3. Mở trace và tìm span `00f067aa0ba902b7`.
4. Xem span cha để xác định caller nào khởi tạo payment operation.
5. Xem span con hoặc client span để xác định payment-service chờ provider ở đâu.
6. Đối chiếu các log khác cùng trace ID để biết gateway/checkout trả lỗi nào về cho người dùng.

Ví dụ trace có thể hiển thị:

```text
api-gateway       SERVER   POST /checkout
  |
  +-- checkout-service SERVER   checkout.submit
        |
        +-- payment-service SERVER   POST /authorize  [ERROR]
              |
              +-- payment-provider CLIENT  authorize [timeout]
```

Trace cho thấy quan hệ và thời gian giữa các thao tác. Log cung cấp nội dung lỗi chi tiết. Cần kết hợp cả hai để xác định liệu timeout đến từ provider, mạng, connection pool hay timeout policy trong payment-service.

## Khi có trace ID nhưng Jaeger không tìm thấy trace

Không tìm thấy trace theo ID không nhất thiết có nghĩa log sai. Có nhiều điểm trong vòng đời telemetry có thể khiến trace không xuất hiện.

| Nguyên nhân | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| Trace bị sampling loại ở SDK | Log có trace ID nhưng không có trace được export | Kiểm tra sampler, trace flags và sampling policy tại thời điểm request. |
| Exporter không gửi được | Ứng dụng ghi lỗi OTLP, timeout hoặc queue đầy | Kiểm tra SDK exporter log, queue/drop metrics và endpoint receiver. |
| Collector/Jaeger từ chối hoặc filter span | Receiver refused, processor filter hoặc tail sampling drop | Kiểm tra receiver metrics, processor config và sampling decision. |
| Storage ghi thất bại | Ingest có hoạt động nhưng exporter/storage báo lỗi | Kiểm tra Jaeger storage exporter, queue, backend health và dung lượng. |
| Trace đã hết retention | Trace từng tồn tại nhưng tìm lại sau thời gian dài không có kết quả | Kiểm tra retention policy và thời điểm trace được ghi. |
| Đang mở nhầm môi trường/cluster | Cùng service name nhưng trace không xuất hiện | Xác nhận endpoint, tenant, namespace và storage backend. |
| Trace ID bị cắt hoặc biến đổi | Độ dài/hex không hợp lệ hoặc không khớp log nguồn | Lấy lại field gốc, tránh cắt chuỗi, đổi chữ hoặc nối span ID. |
| Log ghi trace ID nhưng span không được recording | Span context hợp lệ nhưng sampler không ghi dữ liệu | Kiểm tra sampled flag và SDK sampler; ID trong log không bảo đảm có bản ghi trace. |
| Lệch thời gian tìm kiếm | Tìm bằng service/time không ra kết quả dù ID đúng | Tra cứu bằng ID trước; sau đó kiểm tra time range và clock skew. |

### Phân biệt trace ID hợp lệ với trace đã được lưu

Một trace ID có thể được tạo từ context ngay cả khi SDK không ghi span do sampling. Log correlation vẫn có thể đưa ID vào log record, nhưng không có trace tương ứng trong Jaeger storage. Tương tự, `trace_flags` có sampled bit tắt thường cho biết trace không được lấy mẫu theo W3C Trace Context, nhưng không nên dựa vào một field duy nhất nếu pipeline có custom behavior.

Nếu trace không được lưu, tìm kiếm lặp lại trong UI không làm dữ liệu xuất hiện. Cần kiểm tra sampling policy, exporter và ingest pipeline ở đúng thời điểm request xảy ra.

### Kiểm tra định dạng ID trước khi kết luận

- Trace ID OTLP hiện đại thường có 32 ký tự hex, không có `0x` prefix.
- Span ID thường có 16 ký tự hex.
- Loại bỏ khoảng trắng ở đầu/cuối nhưng không thay đổi nội dung ID.
- Không copy toàn bộ `traceparent` vào trường Trace ID.
- Không nhầm request ID, correlation ID nghiệp vụ hoặc log event ID với trace ID.
- Nếu nguồn là Jaeger legacy 64-bit, kiểm tra định dạng và API tương ứng trước khi chuẩn hóa.

## Tìm trace từ cảnh báo tổng hợp

Với cảnh báo latency hoặc error rate, hãy dùng trace exemplar hoặc bộ lọc tìm kiếm thay vì gán một trace bất kỳ làm nguyên nhân.

Quy trình:

1. Đọc alert labels: service, operation, environment, region và thời gian bắt đầu.
2. Nếu alert chứa trace ID từ request cụ thể, tra cứu trực tiếp bằng ID.
3. Nếu alert có metric exemplar, mở exemplar để lấy trace ID mẫu.
4. Nếu không có ID, tìm trong Jaeger theo service/operation và time range tương ứng.
5. Chọn nhiều trace đại diện gồm trace lỗi, trace chậm và trace bình thường.
6. So sánh critical path, span lỗi, dependency và service version.
7. Đối chiếu với metric tổng hợp để xác định phạm vi và tần suất sự cố.

Không nên đưa trace ID vào label metric có cardinality cao. Trace ID thay đổi theo từng request; dùng nó làm label sẽ tạo lượng time series rất lớn. Exemplar là cơ chế phù hợp hơn để gắn một số phép đo mẫu với trace.

## Bảo mật khi chia sẻ trace ID

Trace ID tự nó không phải token xác thực và không nên được dùng để cấp quyền truy cập. Tuy vậy, người có quyền query bằng ID có thể xem span attributes, URL, exception message, service topology và metadata vận hành. Vì vậy, quyền truy cập Jaeger UI/Query API phải được kiểm soát như quyền truy cập dữ liệu observability nội bộ.

Khi đưa trace ID vào response hoặc ticket:

- Chỉ chia sẻ với người hoặc hệ thống có quyền xem telemetry.
- Không đưa access token, cookie, password hoặc payload nhạy cảm vào log để “giúp tìm trace”.
- Redact dữ liệu nhạy cảm ở SDK/Collector trước khi lưu.
- Giữ trace ID trong thời gian cần thiết theo chính sách log/ticket.
- Không expose Query API công khai chỉ vì muốn hỗ trợ người dùng gửi trace ID.
- Dùng TLS và authentication/authorization cho query endpoint ở môi trường dùng chung.

Trace ID giúp tìm dữ liệu; nó không thay thế kiểm soát truy cập vào dữ liệu đó.

## Checklist tra cứu nhanh

- [ ] Đã lấy đúng field `trace_id` từ log, alert, exemplar hoặc ứng dụng.
- [ ] Đã phân biệt trace ID với span ID, request ID và toàn bộ `traceparent`.
- [ ] Định dạng ID hợp lệ; không bị cắt hoặc biến đổi khi copy.
- [ ] Đang truy cập đúng Jaeger cluster, environment và tenant.
- [ ] Đã thử tìm trực tiếp bằng Trace ID trong Jaeger UI.
- [ ] Nếu tự động hóa, dùng Query API v3 thay vì endpoint HTTP nội bộ của UI.
- [ ] Nếu trace không có, kiểm tra sampling, exporter, receiver, processor, storage và retention.
- [ ] Nếu tìm từ alert tổng hợp, dùng exemplar hoặc nhiều trace đại diện.
- [ ] Đã dùng span ID để khoanh vùng log/operation cụ thể khi cần.
- [ ] Việc chia sẻ trace ID tuân thủ quyền truy cập telemetry.

## Ghi nhớ

Trace ID là định danh của toàn bộ trace; span ID xác định một thao tác bên trong trace. Lấy trace ID từ field có cấu trúc trong log, từ alert gắn với request cụ thể, từ metric exemplar hoặc từ SpanContext hiện hành trong ứng dụng. Với W3C Trace Context, trace ID là phần thứ hai của `traceparent`; parent ID là span ID, không phải trace ID.

Trong Jaeger v2, có thể nhập trace ID trực tiếp vào Jaeger UI hoặc dùng Query API v3 `GET /api/v3/traces/{trace-id}` trên cổng query HTTP mặc định `16686`. Nếu không tìm thấy, kiểm tra định dạng, sampling, export, ingest, storage, retention và môi trường đang truy vấn. Một trace ID hợp lệ không bảo đảm trace đã được lấy mẫu hoặc còn được lưu.

## Tài liệu tham khảo

- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query API v3, HTTP `/api/v3/*`, gRPC QueryService và các API nội bộ.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): Jaeger UI và cổng truy vấn mặc định.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): định dạng TraceId, SpanId và SpanContext.
- [OpenTelemetry – Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): W3C `traceparent`, truyền context và tương quan trace giữa dịch vụ.
- [OpenTelemetry – Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): TraceId, SpanId và resource context trong log record.
- [OpenTelemetry – Trace Context in non-OTLP Log Formats](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/): tên field `trace_id`, `span_id`, `trace_flags` cho log JSON và format khác.
- [Jaeger v2.23 – Security](https://www.jaegertracing.io/docs/2.23/deployment/security/): bảo vệ Query API và dữ liệu trace.
