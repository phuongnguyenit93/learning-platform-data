# Trace bị chia cắt do mất ngữ cảnh hoặc cấu hình propagator khác nhau

Một request đi qua nhiều dịch vụ chỉ tạo thành một trace liên tục khi các dịch vụ truyền và khôi phục đúng trace context. Nếu một service không inject context vào request tiếp theo, service nhận không extract được header, hoặc hai service dùng các propagator không tương thích, service phía sau có thể tạo một trace mới với Trace ID khác. Trong Jaeger, kết quả thường xuất hiện thành nhiều trace riêng: trace đầu kết thúc ở một dịch vụ, trace sau bắt đầu bằng một root span khác.

Jaeger v2 tiếp nhận span qua OpenTelemetry/OTLP, lưu trữ và hiển thị quan hệ giữa các span. Jaeger không tự nối hai trace có Trace ID khác nhau và cũng không thể khôi phục parent context đã bị mất trước khi span được gửi tới backend. Vì vậy, cần điều tra ở ranh giới giữa các service: header hoặc metadata được inject, transport có giữ chúng không, SDK phía nhận có dùng propagator tương ứng không, và context có được truyền qua thread, coroutine, queue hoặc callback hay không.

Bài viết này hướng dẫn nhận diện trace bị chia cắt, phân biệt lỗi propagation với sampling/export loss, kiểm tra W3C Trace Context và B3, xử lý HTTP/gRPC/message broker, chuẩn hóa cấu hình SDK và xác minh kết quả trong Jaeger.

## 1. Trace context và vai trò của propagator

Một trace được ghép từ nhiều span. Mỗi span có Trace ID, Span ID và có thể có Parent Span ID. Các span cùng một trace chia sẻ Trace ID; quan hệ cha-con được biểu diễn bằng Parent Span ID. Khi một service gọi service khác, client span của bên gửi thường là parent của server span bên nhận.

Trace context là thông tin cần truyền qua ranh giới tiến trình để service tiếp theo tiếp tục trace hiện tại. Propagator chịu trách nhiệm:

- **Inject**: serialize context hiện tại thành header hoặc metadata của transport.
- **Extract**: đọc header/metadata từ request đến và khôi phục context.
- **Propagate**: giữ Trace ID, parent span, trace flags và trạng thái liên quan khi context đi qua nhiều service.

OpenTelemetry tách API tạo span khỏi cơ chế truyền context. SDK có thể tạo span đúng nhưng trace vẫn bị chia cắt nếu propagator không được cấu hình hoặc transport không chuyển header. Jaeger v2 nhận span đã được SDK tạo; nó không thay thế propagator trong ứng dụng.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant P as Propagator A
    participant H as HTTP/gRPC headers
    participant Q as Propagator B
    participant B as Service B
    A->>A: Tạo client span
    A->>P: Inject current context
    P->>H: Ghi traceparent / tracestate
    H->>Q: Chuyển header qua network
    Q->>B: Extract remote context
    B->>B: Tạo server span có parent
    B-->>A: Response
~~~

Nếu bước inject, chuyển tiếp hoặc extract thất bại, service B không có remote parent hợp lệ. SDK có thể tạo root span mới, khiến trace bị tách.

## 2. Nhận diện trace bị chia cắt trong Jaeger

Mở trace trong Jaeger UI và kiểm tra các dấu hiệu:

- Request nghiệp vụ xuất hiện thành hai hoặc nhiều Trace ID khác nhau.
- Trace đầu kết thúc ở client span gọi downstream, nhưng không có server span tương ứng.
- Trace thứ hai bắt đầu bằng một root server span tại service downstream.
- Thời điểm và operation của hai trace gần nhau, nhưng không có quan hệ parent-child.
- Một service có thể xuất hiện như root ở nhiều trace dù thực tế nó thường được gọi bởi upstream.
- Span có cùng request correlation ID nghiệp vụ nhưng khác Trace ID.

Ví dụ:

~~~text
Trace A: 4bf92f3577b34da6a3ce929d0e0e4736
  checkout-api
    └── HTTP POST payment-api   (client span)

Trace B: 9a4f2c8e1d7345a6b8c9012d34567890
  payment-api                   (root server span)
    └── database query
~~~

Nếu hai span thuộc cùng request nhưng Trace ID khác nhau, hãy kiểm tra propagation trước. Nếu Trace ID giống nhau nhưng thiếu một vài span, nguyên nhân có thể là sampling, exporter failure, queue drop, storage indexing delay hoặc retention; đó không nhất thiết là lỗi propagator.

### 2.1. Những trường cần đối chiếu

| Trường | Cần kiểm tra | Dấu hiệu bất thường |
| --- | --- | --- |
| Trace ID | Có giống nhau giữa upstream và downstream không? | Khác nhau tại đúng ranh giới service |
| Span ID | Có duy nhất cho từng span không? | Trùng lặp bất thường hoặc không hợp lệ |
| Parent Span ID | Server span có trỏ về client span mong đợi không? | Parent rỗng hoặc trỏ sai span |
| Trace flags | Cờ sampled có được truyền nhất quán không? | Upstream và downstream đưa ra quyết định sampling khác nhau |
| Span kind | Client/server hoặc producer/consumer có hợp lý không? | Thiếu span ở một phía của lời gọi |
| Start/end time | Hai span có khớp thời gian request không? | Khoảng cách lớn bất thường hoặc sai clock |
| Links | Quan hệ bất đồng bộ có được biểu diễn bằng span link không? | Cố tìm parent-child cho một quan hệ vốn là fan-in/fan-out |

Trace ID là dấu hiệu nhanh nhất để xác định trace bị tách. Parent Span ID giúp tìm chính xác bước bị mất liên kết. Span link biểu diễn quan hệ nhân quả không nhất thiết là quan hệ cha-con, đặc biệt với message processing và batch.

## 3. Phân biệt mất context với mất span

Không phải mọi trace thiếu span đều do propagator. Trước khi thay cấu hình, phân loại hiện tượng:

| Hiện tượng | Trace ID | Quan hệ parent | Nguyên nhân cần điều tra |
| --- | --- | --- | --- |
| Trace bị chia thành hai | Khác nhau | Không nối được | Header bị mất, extract sai, propagator không tương thích, context không qua async boundary |
| Thiếu span giữa trace | Giống nhau ở span còn lại | Có khoảng trống | Sampling, SDK không tạo span, exporter/collector drop, storage visibility |
| Có trace nhưng thiếu downstream service | Upstream có Trace ID; downstream không có span | Không có server span | Downstream chưa instrument, request không tới, receiver sampling/export lỗi |
| Span xuất hiện thành root bất ngờ | Có thể là Trace ID mới | Parent ID rỗng | Extract không tìm thấy context hoặc instrumentation tạo span ngoài context |
| Nhiều span có cùng Trace ID nhưng thiếu thứ tự | Giống nhau | Parent có thể đúng | Clock skew, span chưa hoàn tất, ingest trễ hoặc UI đang hiển thị dữ liệu chưa đủ |

Sampling không thường tạo một Trace ID mới cho cùng request; nó quyết định span/trace nào được ghi hoặc export. Với parent-based sampling, SDK downstream có thể kế thừa sampled flag từ remote parent. Nếu context bị mất, downstream có thể coi request là root và áp dụng root sampling policy khác, khiến cả Trace ID lẫn sampling decision thay đổi.

Một Collector filter hoặc exporter drop có thể làm span biến mất sau khi context đã được truyền đúng. Vì vậy, kiểm tra Trace ID ở SDK và log correlation trước khi kết luận propagator là nguyên nhân.

## 4. W3C Trace Context

W3C Trace Context là định dạng phổ biến để truyền context qua HTTP. Header chính là `traceparent`; `tracestate` mang thông tin vendor-specific bổ sung. `baggage` là header riêng theo W3C Baggage, không nằm trong `traceparent`.

Ví dụ:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
baggage: tenant=team-a,request-class=interactive
~~~

Cấu trúc `traceparent` phiên bản 00:

~~~text
version-trace-id-parent-id-trace-flags
00     - 4bf92f3577b34da6a3ce929d0e0e4736
       - 00f067aa0ba902b7
       - 01
~~~

| Phần | Độ dài | Ý nghĩa |
| --- | ---: | --- |
| version | 2 ký tự hex | Phiên bản định dạng |
| trace-id | 32 ký tự hex | Trace ID 16 byte, không được toàn số 0 |
| parent-id | 16 ký tự hex | Span ID 8 byte của span đang truyền context, không được toàn số 0 |
| trace-flags | 2 ký tự hex | Cờ trace; bit sampled là bit thấp nhất |

Giá trị cuối `01` trong ví dụ cho biết sampled bit được bật. `00` thường biểu thị sampled bit không được bật. Không diễn giải toàn bộ byte flags như một boolean; các bit khác có ý nghĩa theo phiên bản chuẩn và implementation.

Header có thể bị proxy, API gateway hoặc middleware xóa nếu không nằm trong danh sách header được chuyển tiếp. Khi đó, service phía sau không thể extract remote parent dù upstream đã tạo client span.

### 4.1. Các lỗi thường gặp với W3C

- Gateway chỉ forward một số header và loại `traceparent` hoặc `tracestate`.
- Ứng dụng tự tạo HTTP request nhưng không dùng instrumentation hoặc không gọi inject.
- Middleware tạo span mới nhưng không đặt nó làm current span trước khi inject.
- Service nhận không cài W3C propagator hoặc dùng cấu hình chỉ extract B3.
- Header bị viết lại, nối nhiều giá trị hoặc biến đổi không đúng định dạng.
- Một thư viện tạo request ở background thread không mang execution context hiện tại.
- Context bị thay thế bởi một context rỗng trong framework adapter.

Kiểm tra header ở cả hai phía của proxy. Không chỉ xem request tại client; cần xác nhận header thực sự tới được server và được SDK extract.

## 5. B3 propagation và hệ thống dùng định dạng cũ

Một số hệ thống service mesh hoặc instrumentation cũ dùng B3 propagation. B3 có hai dạng chính:

**B3 multi-header**

~~~http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-ParentSpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
~~~

**B3 single-header**

~~~http
b3: 4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-1
~~~

B3 có thể biểu diễn Trace ID 64-bit hoặc 128-bit tùy cấu hình và implementation. Tên header, độ dài ID và cách biểu diễn sampling phải tuân theo B3 specification và thư viện đang dùng.

Nếu service A inject B3 nhưng service B chỉ extract W3C, B có thể không tìm thấy remote context. Ngược lại, service A chỉ gửi W3C còn service B chỉ hiểu B3 cũng tạo ra cùng hiện tượng. Một proxy có thể forward W3C nhưng bỏ các header `X-B3-*`, hoặc ngược lại.

Không nên bật nhiều định dạng một cách tùy tiện. Nếu cần giai đoạn chuyển tiếp, cấu hình composite propagator rõ ràng và kiểm tra hành vi khi request chứa đồng thời W3C và B3. Khi hai định dạng mang Trace ID hoặc parent ID khác nhau, kết quả phụ thuộc thứ tự và implementation của propagator. Mục tiêu cuối cùng nên là một chuẩn chung, thường là W3C Trace Context, sau khi tất cả service và gateway hỗ trợ.

## 6. Chuẩn hóa propagator giữa các service

Propagator phải được cấu hình nhất quán trên các ứng dụng tham gia cùng trace. Với OpenTelemetry SDK, nhiều ngôn ngữ hỗ trợ biến môi trường `OTEL_PROPAGATORS`. Giá trị thường dùng là `tracecontext,baggage`; các lựa chọn B3 phụ thuộc SDK và package propagator đã cài.

Ví dụ cấu hình môi trường:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Không giả định biến này được hỗ trợ hoặc có cùng danh sách propagator trong mọi SDK version. Kiểm tra tài liệu SDK theo ngôn ngữ và phiên bản, cũng như các thư viện instrumentation được nạp trong tiến trình. Một số SDK cho phép đặt global propagator bằng code; cấu hình code có thể ghi đè hoặc thay thế cấu hình mặc định.

### 6.1. Ma trận tương thích

| Service | Inject | Extract | Kết quả mong đợi |
| --- | --- | --- | --- |
| API Gateway | W3C | W3C | Giữ Trace ID từ client và tạo server/client spans đúng |
| checkout-api | W3C | W3C | Gọi payment-api với cùng Trace ID |
| payment-api | W3C | W3C | Server span có parent là client span của checkout-api |
| legacy-service | B3 trong giai đoạn chuyển tiếp | W3C + B3 nếu SDK hỗ trợ | Đọc được context cũ; cần kiểm thử định dạng ưu tiên |
| message consumer | W3C qua message metadata | W3C từ metadata | Consumer span nối với producer context hoặc dùng span link |

Trong triển khai thực tế, ghi lại SDK version, instrumentation library, inject format, extract formats, proxy behavior và transport cho từng service. Đừng chỉ ghi một biến môi trường chung nếu một service dùng framework hoặc agent có cấu hình riêng.

### 6.2. Tránh cấu hình lệch một chiều

Một propagator có hai chiều: inject và extract. Service có thể extract W3C nhưng inject B3; service kế tiếp chỉ extract W3C sẽ bị đứt trace. Cần kiểm tra cả hai chiều của mỗi service, không chỉ giá trị cấu hình mà process thực sự đã nạp.

Nếu dùng composite propagator, kiểm tra danh sách và thứ tự. Không để một thư viện tự cài propagator global sau khi ứng dụng đã khởi tạo instrumentation khác. Việc khởi tạo SDK, auto-instrumentation agent và framework middleware phải có thứ tự xác định.

## 7. Truyền context qua HTTP và gRPC

### 7.1. HTTP client và server

Với HTTP, client instrumentation thường inject context vào request headers và server instrumentation extract từ incoming headers. Nếu dùng instrumentation tự động, xác nhận framework adapter đã bật và request đi qua thư viện được instrument.

Với HTTP client tự viết hoặc thư viện chưa được instrument, cần gọi inject trước khi gửi request. Ở phía server, extract context trước khi tạo span xử lý hoặc để server instrumentation làm việc đó. Không tạo span server mới trong context rỗng nếu đã có remote context hợp lệ.

Ví dụ pseudocode dùng OpenTelemetry propagation API:

~~~python
from opentelemetry import propagate

headers = {}
propagate.inject(headers)

# Gửi HTTP request bằng thư viện client.
response = http_client.post(
    "https://payment.internal/charge",
    headers=headers,
    json=payload,
)
~~~

Phía nhận, instrumentation HTTP thường tự extract. Nếu ứng dụng tự quản lý transport, có thể extract context từ carrier rồi tạo span trong context đó:

~~~python
from opentelemetry import propagate, trace

remote_context = propagate.extract(request.headers)

with tracer.start_as_current_span(
    "handle-payment",
    context=remote_context,
):
    handle_payment()
~~~

Ví dụ minh họa API Python; cách truy cập header và cách truyền context cụ thể phụ thuộc framework. Không gọi extract lần thứ hai nếu instrumentation tự động đã tạo server span trong đúng context, vì điều đó có thể tạo span lồng sai hoặc double instrumentation.

### 7.2. gRPC metadata

gRPC truyền context qua metadata. Instrumentation của client/server cần hỗ trợ inject/extract các metadata key tương ứng. Nếu dùng interceptor tự viết, kiểm tra rằng:

- Client interceptor inject trước khi gửi RPC.
- Server interceptor extract trước khi tạo server span.
- Metadata không bị loại bởi proxy hoặc service mesh.
- Key tuân theo quy tắc metadata của gRPC, thường là chữ thường.
- Context được giữ qua callback và async completion handler.

Đừng giả định HTTP header middleware sẽ tự áp dụng cho mọi gRPC client/server. Kiểm tra instrumentation dành riêng cho gRPC và phiên bản runtime.

## 8. Truyền context qua queue và tác vụ bất đồng bộ

Trace thường bị đứt ở message broker vì HTTP instrumentation không tự truyền context qua message. Producer phải inject context vào message headers hoặc metadata; consumer phải extract trước khi xử lý message.

~~~mermaid
sequenceDiagram
    participant P as Producer service
    participant K as Message broker
    participant C as Consumer service
    P->>P: Tạo producer span
    P->>P: Inject trace context vào message headers
    P->>K: Publish message
    K->>C: Deliver message + headers
    C->>C: Extract context
    C->>C: Tạo consumer span
~~~

Ví dụ metadata khái niệm:

~~~json
{
  "headers": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
    "tracestate": "vendor=value"
  },
  "payload": {
    "event": "payment-requested"
  }
}
~~~

Các nguyên tắc quan trọng:

- Inject context vào từng message, không chỉ vào connection tới broker.
- Consumer extract từ message đang xử lý, không dùng context của một message trước đó.
- Khi retry, xác định retry là tiếp tục cùng trace hay tạo một span/trace mới có link tới lần xử lý trước.
- Với batch chứa nhiều message từ nhiều trace, không chọn tùy tiện một message làm parent cho toàn batch; dùng span links để biểu diễn nhiều quan hệ nguồn nếu instrumentation hỗ trợ.
- Với fan-out, mỗi consumer có thể có span riêng nối tới producer context hoặc link tới span nguồn.
- Không serialize toàn bộ execution context hoặc object nội bộ vào message; chỉ truyền propagation fields được chuẩn hóa.

Với tác vụ nền, scheduler hoặc workflow engine, lưu trace context cùng metadata của job nếu muốn nối trace qua thời gian. Đặt giới hạn retention cho context metadata và không đưa baggage nhạy cảm vào message.

## 9. Context bị mất trong thread, coroutine và callback

Ngay cả khi HTTP header đúng, trace vẫn có thể bị tách nếu ứng dụng mất context bên trong một tiến trình trước khi gửi downstream request.

Các tình huống phổ biến:

- Tạo thread mới nhưng không truyền context.
- Dùng executor hoặc thread pool không có context propagation.
- Chuyển sang coroutine/task mà framework không tích hợp OpenTelemetry context.
- Callback được gọi sau khi span cha đã kết thúc.
- Tạo task nền trong context rỗng.
- Lưu context vào biến global dùng chung giữa nhiều request, gây trộn trace.
- Tạo span thủ công nhưng không đặt nó làm current span khi gọi downstream.

Dùng context propagation mechanism của SDK hoặc framework thay vì tự lưu Trace ID trong biến toàn cục. Với thread pool, kiểm tra wrapper/interceptor để capture context lúc submit và restore context lúc chạy. Với async runtime, dùng integration chính thức hoặc API context-aware của framework.

Không giữ một span mở lâu hơn vòng đời request chỉ để chờ background job nếu thiết kế nghiệp vụ không phù hợp. Với tác vụ chạy sau, tạo span riêng và liên kết với context nguồn bằng parent hoặc span link theo mô hình phù hợp.

## 10. Proxy, ingress và service mesh có thể làm mất header

Reverse proxy, ingress controller, API gateway và service mesh thường có chính sách allowlist hoặc header transformation. Một cấu hình chỉ forward một số header có thể vô tình loại `traceparent`, `tracestate`, `baggage`, `b3` hoặc `X-B3-*`.

Kiểm tra:

1. Header ở request trước khi rời service A.
2. Header tại ingress/proxy sau khi nhận.
3. Header sau khi proxy forward tới service B.
4. Header mà middleware/SDK của service B thực sự extract.
5. Header có bị xóa hoặc viết lại bởi authentication, routing hoặc header normalization không.

Nếu dùng Envoy hoặc ingress, kiểm tra cấu hình header forwarding/allowlist và tracing integration của proxy. Nếu proxy tự tạo span, xác nhận nó inject context xuống upstream thay vì tạo một trace độc lập. Tránh để cả proxy và ứng dụng cùng inject các định dạng xung đột.

### 10.1. Bảo vệ trust boundary

Không tin trace context do client Internet gửi như một danh tính đã xác thực. Trace context dùng để nối quan sát, không phải cơ chế authorization. Ở ranh giới public, có thể cần policy tạo trace mới, giới hạn baggage hoặc loại bỏ vendor-specific tracestate không được tin cậy, tùy yêu cầu bảo mật và khả năng liên kết trace xuyên ranh giới.

Nếu xóa context ở ranh giới tin cậy, trace bị tách là hành vi có chủ đích. Ghi rõ policy này và dùng span link hoặc correlation ID an toàn nếu cần giữ quan hệ điều tra. Không xóa header một cách vô tình do proxy mặc định.

## 11. Baggage và tracestate không thay thế traceparent

Ba loại thông tin thường bị nhầm:

| Header | Vai trò | Có quyết định Trace ID/parent không? |
| --- | --- | --- |
| `traceparent` | Trace ID, parent span ID và trace flags | Có |
| `tracestate` | Thông tin trạng thái vendor-specific đi cùng trace | Không tự xác định Trace ID |
| `baggage` | Thuộc tính key-value được truyền giữa các service | Không |

Nếu `baggage` bị mất, trace vẫn có thể liên tục nhưng thiếu thuộc tính nghiệp vụ. Nếu `tracestate` bị mất, vendor-specific sampling hoặc tracing behavior có thể thay đổi; tuy nhiên, Trace ID và parent vẫn được xác định bởi `traceparent`. Nếu `traceparent` bị mất hoặc không parse được, khả năng nối trace bị ảnh hưởng trực tiếp.

Baggage có thể được forward qua nhiều service và vô tình lan truyền dữ liệu nhạy cảm. Chỉ đưa các giá trị không nhạy cảm, giới hạn kích thước và kiểm soát key được phép. Không đưa token, session, email hoặc dữ liệu cá nhân vào baggage.

## 12. Sampling có thể làm trace trông như bị chia cắt

Sampling cần được phân tích sau khi đã xác nhận context propagation. Với head sampling, SDK quyết định sớm có ghi/export span hay không. Parent-based sampler thường kế thừa sampling decision từ remote parent khi context được extract thành công.

Nếu service B không extract được parent context, nó có thể tạo root span và áp dụng root sampler. Kết quả có thể là:

- Service A giữ trace nhưng service B không giữ trace.
- Service A loại trace nhưng service B lại giữ root trace mới.
- Các service dùng sampling policy khác nhau nên số span quan sát được không đồng đều.

Cần đối chiếu `trace_flags` trong `traceparent`, SDK sampler config và span export metrics. Nếu Trace ID giống nhau nhưng thiếu span, xem xét sampling/export/storage. Nếu Trace ID khác nhau bắt đầu tại một service boundary, kiểm tra extract/inject trước.

Collector-side filtering hoặc tail sampling cũng có thể loại span/trace. Khi tail sampling phân tán, cần bảo đảm span của cùng trace tới đúng sampler instance hoặc dùng kiến trúc hỗ trợ state/affinity. Không nhầm một trace bị loại với một trace bị chia thành hai Trace ID.

## 13. Quy trình chẩn đoán theo từng ranh giới

Thực hiện trên một request có thể tái hiện và dùng dữ liệu thử nghiệm:

1. **Chọn một request**: ghi request ID nghiệp vụ không nhạy cảm, timestamp và service path.
2. **Mở trace upstream trong Jaeger**: ghi Trace ID, client Span ID, span kind và thời gian.
3. **Kiểm tra log correlation**: đối chiếu Trace ID/Span ID trong structured log của service gửi và service nhận.
4. **Kiểm tra outbound carrier**: xác nhận `traceparent` hoặc B3 được inject trước khi request/message rời service.
5. **Kiểm tra transport**: so sánh header trước và sau ingress, proxy, service mesh hoặc broker.
6. **Kiểm tra inbound carrier**: xác nhận service nhận thấy đúng giá trị và không bị parse error.
7. **Kiểm tra SDK**: xác nhận propagator đã được khởi tạo, extract format phù hợp và server span có remote parent.
8. **Kiểm tra async boundary**: nếu trace đứt trong cùng service, kiểm tra thread, coroutine, executor, callback và queue.
9. **Kiểm tra sampling**: so sánh sampled flag, sampler policy và dropped/export metrics.
10. **Kiểm tra collector/storage**: xác nhận span được OTLP receiver nhận, pipeline xử lý và exporter ghi thành công.
11. **Lặp lại sau khi sửa**: dùng cùng request path và xác nhận Trace ID duy nhất xuyên qua các service mong đợi.

Không log toàn bộ header hoặc baggage trong production. Khi cần quan sát propagation, chỉ ghi các trường trace context đã được lọc, bảo vệ output và dùng request thử nghiệm.

## 14. Ví dụ kiểm tra W3C qua HTTP

Có thể tạo request thử với một `traceparent` hợp lệ để kiểm tra server instrumentation có extract được context hay không. Ví dụ dùng `curl`:

~~~bash
curl -v \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  -H 'tracestate: vendor=value' \
  https://service-b.example.internal/test
~~~

Đây là phép thử trên môi trường staging hoặc endpoint thử nghiệm. Server instrumentation phải tạo server span với Trace ID đã truyền và remote parent tương ứng. Không dùng cùng một Trace ID giả cho traffic production; trace context test nên được nhận diện và giới hạn.

Khi cần kiểm tra hai service:

- Gửi request tới service A.
- Xác nhận A tạo server span trong trace test.
- Xác nhận outbound request từ A có `traceparent` với cùng Trace ID nhưng parent ID được cập nhật thành Span ID hiện tại.
- Xác nhận service B extract context và tạo server span có cùng Trace ID.
- Mở Jaeger và kiểm tra quan hệ client/server.

Không yêu cầu server span của B có Parent Span ID bằng Span ID của root A nếu A đã tạo client span. Parent của server span B thường là client span A đã inject; đó là quan hệ mong đợi.

## 15. Ma trận nguyên nhân và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Downstream luôn tạo Trace ID mới | Không có header hoặc extract không hỗ trợ định dạng | Kiểm tra inject/extract và propagator |
| Header có ở client nhưng mất sau ingress | Proxy allowlist hoặc rewrite | Cho phép forward đúng header; kiểm tra cả chiều request |
| W3C upstream, B3 downstream | Propagator không tương thích | Chuẩn hóa W3C hoặc cấu hình composite có kiểm thử |
| HTTP liên tục nhưng queue consumer bị tách | Context không được serialize vào message metadata | Inject lúc publish và extract lúc consume |
| Trace đứt trong cùng service | Context không qua thread/coroutine/callback | Dùng context propagation integration của SDK/framework |
| Cùng Trace ID nhưng thiếu span | Sampling, exporter, queue hoặc storage | Kiểm tra sampled flag, drop/export metrics và storage |
| Span server có parent rỗng | Extract thất bại hoặc span tạo trong context rỗng | Kiểm tra carrier và thứ tự instrumentation |
| Trace ID đúng nhưng baggage mất | Baggage propagator hoặc policy lọc | Kiểm tra `baggage` riêng; không nhầm với traceparent |
| Trace đứt tại ranh giới public | Chính sách reset context có chủ đích | Xác nhận security policy và dùng liên kết nghiệp vụ an toàn nếu cần |
| Có hai bộ header xung đột | Nhiều propagator inject hoặc proxy rewrite | Chọn một chuẩn chính và loại bỏ giá trị xung đột |

## 16. Checklist phòng ngừa

- [ ] Các service tham gia trace thống nhất định dạng propagation, ưu tiên W3C Trace Context nếu hệ sinh thái hỗ trợ.
- [ ] Cả inject và extract được cấu hình, không chỉ một chiều.
- [ ] SDK, instrumentation agent và framework integration có phiên bản tương thích.
- [ ] HTTP/gRPC middleware chuyển tiếp đúng metadata.
- [ ] Ingress, gateway và service mesh không vô tình loại trace headers.
- [ ] Message producer inject context vào từng message và consumer extract đúng message.
- [ ] Thread, coroutine, executor và callback giữ execution context.
- [ ] B3 chỉ được duy trì trong giai đoạn chuyển tiếp có kiểm soát.
- [ ] Không có W3C/B3 header xung đột trong cùng request.
- [ ] Sampling policy và trace flags được kiểm tra cùng propagation.
- [ ] Collector/exporter/storage metrics được dùng để phân biệt drop với mất context.
- [ ] Baggage không chứa credential hoặc dữ liệu nhạy cảm.
- [ ] Có smoke test xác nhận Trace ID và Parent Span ID xuyên qua các service.
- [ ] Policy reset context tại trust boundary được ghi nhận rõ ràng.

## 17. Nguyên tắc ghi nhớ

Trace liên tục phụ thuộc vào context được truyền xuyên suốt, không chỉ vào việc mọi service đều gửi span tới cùng Jaeger backend. Hãy kiểm tra Trace ID trước, rồi Parent Span ID, header/metadata tại từng ranh giới và cấu hình propagator ở cả hai đầu. Nếu Trace ID giống nhau nhưng thiếu span, chuyển hướng điều tra sang sampling, exporter, collector hoặc storage.

W3C Trace Context cung cấp một định dạng chuẩn để truyền Trace ID, parent span và flags; B3 có thể cần thiết trong hệ thống cũ nhưng phải được chuyển đổi có kiểm soát. Với HTTP/gRPC, kiểm tra middleware và proxy; với message broker, inject/extract context trên từng message; với async task, giữ context qua execution boundary. Khi các bước này được xác minh, Jaeger v2 sẽ hiển thị được quan hệ trace mà các ứng dụng đã tạo ra, và đội vận hành có thể khoanh vùng chính xác nơi context bị mất.
