# Dữ liệu quan sát (telemetry) và vai trò trong hiểu hành vi hệ thống

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích telemetry là gì và vì sao hệ thống cần thu thập telemetry khi vận hành.
- Phân biệt traces, metrics và logs theo câu hỏi mà từng loại dữ liệu trả lời.
- Mô tả cách các tín hiệu được liên kết bằng resource, trace context và semantic conventions.
- Trình bày đường đi cơ bản của telemetry từ ứng dụng Java/Spring Boot qua OpenTelemetry Collector đến hệ thống lưu trữ và truy vấn.
- Dùng dữ liệu quan sát để hình thành giả thuyết, khoanh vùng nguyên nhân và kiểm chứng sự cố.

## 1. Telemetry là gì?

Telemetry là dữ liệu được một hệ thống tạo ra và gửi ra ngoài để mô tả trạng thái cũng như hành vi của chính hệ thống đó. Trong một ứng dụng đang chạy, telemetry có thể cho biết một yêu cầu HTTP đã đi qua những dịch vụ nào, mất bao lâu ở mỗi bước, số yêu cầu lỗi đang tăng hay một thao tác cơ sở dữ liệu phát sinh độ trễ bất thường.

Telemetry được thu thập trong lúc chương trình hoạt động. Nó giúp đội phát triển và vận hành quan sát những gì đã xảy ra trong môi trường thực tế, kể cả khi lỗi chỉ xuất hiện dưới một tải nhất định, trên một phiên bản cụ thể hoặc trong một chuỗi tương tác giữa nhiều dịch vụ.

Một cách phân biệt hữu ích:

- **Monitoring (giám sát)** thường tập trung vào các chỉ số và điều kiện đã xác định trước, chẳng hạn cảnh báo khi tỷ lệ lỗi vượt ngưỡng.
- **Observability (khả năng quan sát)** là khả năng suy luận trạng thái bên trong của hệ thống từ những dữ liệu mà hệ thống phát ra. Khi một vấn đề mới xuất hiện, người vận hành có thể đặt câu hỏi và lần theo bằng chứng thay vì chỉ kiểm tra một danh sách cảnh báo có sẵn.
- **Telemetry** là một phần dữ liệu đầu vào quan trọng để xây dựng khả năng quan sát. Có telemetry không tự động đồng nghĩa với hệ thống đã có observability tốt; dữ liệu còn phải đầy đủ ngữ cảnh, có chất lượng, có thể liên kết và có thể truy vấn.

Ví dụ, một trang thanh toán phản hồi chậm. Một cảnh báo monitoring có thể cho biết độ trễ p95 đã tăng. Telemetry giúp điều tra sâu hơn: trace của một yêu cầu cụ thể cho thấy dịch vụ thanh toán chờ dịch vụ tồn kho; metric cho thấy thời gian truy vấn cơ sở dữ liệu tăng; log có cùng trace ID ghi lại lỗi timeout. Ba góc nhìn bổ sung cho nhau để giải thích điều đang xảy ra.

## 2. Ba tín hiệu chính: traces, metrics và logs

OpenTelemetry chuẩn hóa cách tạo, xử lý và truyền ba loại tín hiệu quan sát phổ biến: traces, metrics và logs. Mỗi loại có cấu trúc và mục đích riêng.

### 2.1. Traces — hành trình của một yêu cầu

Trace mô tả đường đi của một yêu cầu hoặc một thao tác xuyên qua một hay nhiều thành phần. Một trace gồm các span có quan hệ cha-con. Mỗi span biểu diễn một công việc có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh riêng.

Ví dụ, người dùng đặt hàng qua một API. Trace có thể có cấu trúc như sau:

~~~text
Trace: POST /orders
|
+-- Span: gateway.handle
    |
    +-- Span: order-service.create
        |
        +-- Span: inventory-service.reserve
        |
        +-- Span: payment-service.authorize
            |
            +-- Span: database.insert-payment
~~~

Trace giúp trả lời:

- Yêu cầu đã đi qua những dịch vụ và thao tác nào?
- Bước nào chiếm phần lớn thời gian?
- Lỗi bắt đầu ở đâu và lan truyền qua các dịch vụ như thế nào?
- Hai sự kiện ở hai dịch vụ có thuộc cùng một yêu cầu hay không?

Một span thường chứa tên thao tác, thời lượng, trạng thái, thuộc tính (attributes), sự kiện (events) và liên kết (links) khi cần. Trace ID nhận diện toàn bộ trace; span ID nhận diện một span trong trace. Khi các dịch vụ truyền đúng trace context, các span có thể được ghép thành một hành trình thống nhất.

Trace không phải bản ghi mọi lệnh CPU hay mọi dòng code đã chạy. Việc tạo span cần có chủ đích: đặt ranh giới quanh thao tác có ý nghĩa như xử lý HTTP, gọi dịch vụ từ xa, truy vấn cơ sở dữ liệu hoặc xử lý một công việc nền.

### 2.2. Metrics — xu hướng và mức độ

Metric là phép đo dạng số được ghi nhận theo thời gian. Metric thường được tổng hợp để nhận biết xu hướng, so sánh tải và phát hiện thay đổi bất thường.

Các dạng metric thường gặp:

| Dạng | Ý nghĩa | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng, biểu diễn số lần hoặc tổng lượng tích lũy | Tổng số yêu cầu HTTP |
| Gauge | Giá trị có thể tăng hoặc giảm, biểu diễn trạng thái tại một thời điểm | Số kết nối đang mở |
| Histogram | Phân bố các phép đo, phù hợp với thời lượng hoặc kích thước | Độ trễ xử lý yêu cầu |

Metric giúp trả lời:

- Lưu lượng hiện tại là bao nhiêu và đang tăng hay giảm?
- Tỷ lệ lỗi thay đổi thế nào theo thời gian?
- Độ trễ p50, p95 hoặc p99 có vượt mục tiêu dịch vụ không?
- Tài nguyên như bộ nhớ, CPU, hàng đợi hoặc kết nối đang được sử dụng ra sao?

Metric phù hợp để theo dõi xu hướng trên một tập lớn sự kiện. Ví dụ, histogram độ trễ cho thấy 5% yêu cầu chậm nhất đang mất nhiều thời gian hơn trước. Tuy nhiên, metric tổng hợp thường không cho biết chính xác yêu cầu riêng lẻ nào chậm; trace có thể giúp tìm yêu cầu và bước gây chậm.

Khi thiết kế metric, cần kiểm soát số lượng giá trị thuộc tính khác nhau (cardinality). Những thuộc tính có quá nhiều giá trị, như user ID, order ID hoặc URL chứa mã định danh, có thể tạo ra số lượng chuỗi thời gian rất lớn, làm tăng chi phí lưu trữ và truy vấn. Hãy ưu tiên các chiều có tập giá trị hữu hạn và có ích cho phân tích, chẳng hạn HTTP method, route đã chuẩn hóa, status code hoặc tên dịch vụ phụ thuộc.

### 2.3. Logs — sự kiện và thông điệp chi tiết

Log là bản ghi về một sự kiện xảy ra trong chương trình. Một bản ghi có thể chứa thời điểm, mức độ nghiêm trọng, nội dung, tên logger và các thuộc tính có cấu trúc.

Log giúp trả lời:

- Ứng dụng đã ghi nhận sự kiện gì tại thời điểm xảy ra vấn đề?
- Vì sao một thao tác bị từ chối hoặc thất bại?
- Giá trị nghiệp vụ hoặc trạng thái nào liên quan đến sự kiện?
- Có thông báo lỗi hoặc stack trace nào giúp xác định nguyên nhân?

Log có thể rất hữu ích khi cần chi tiết của một sự kiện, nhưng log rời rạc và chỉ có văn bản tự do sẽ khó tổng hợp hoặc liên kết. Log có cấu trúc, có timestamp chính xác và có các thuộc tính nhất quán sẽ dễ truy vấn hơn.

Khi có thể, log trong quá trình xử lý một yêu cầu nên mang trace ID và span ID tương ứng. Nhờ đó, người điều tra có thể mở trace để xem toàn bộ hành trình hoặc lọc log theo trace ID để xem các sự kiện chi tiết của chính yêu cầu đó.

### 2.4. So sánh và phối hợp các tín hiệu

| Tín hiệu | Đơn vị quan sát | Câu hỏi tiêu biểu | Điểm mạnh |
|---|---|---|---|
| Trace | Một hành trình gồm nhiều span | Yêu cầu cụ thể đã chậm ở bước nào? | Thể hiện quan hệ và thời gian xuyên dịch vụ |
| Metric | Phép đo được tổng hợp theo thời gian | Vấn đề xảy ra thường xuyên đến mức nào? | Nhẹ để theo dõi xu hướng, cảnh báo và tải |
| Log | Một sự kiện riêng lẻ | Điều gì đã được ghi nhận tại thời điểm đó? | Cung cấp nội dung và chi tiết của sự kiện |

Không có tín hiệu nào thay thế hoàn toàn hai tín hiệu còn lại. Metric thường phát hiện dấu hiệu; trace khoanh vùng đường đi và span bất thường; log bổ sung chi tiết của sự kiện. Khi cả ba cùng chia sẻ ngữ cảnh phù hợp, việc điều tra sẽ nhanh và có căn cứ hơn.

## 3. Ngữ cảnh để hiểu dữ liệu: resource, scope và thuộc tính

Một con số hoặc một log chỉ có ý nghĩa khi biết nó đến từ đâu và mô tả thao tác nào. OpenTelemetry cung cấp một số khái niệm để gắn ngữ cảnh vào telemetry.

### 3.1. Resource — thực thể phát ra telemetry

Resource mô tả thực thể tạo ra dữ liệu, thường là một dịch vụ hoặc một tiến trình đang chạy. Các thuộc tính resource thường dùng gồm:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| service.name | Tên dịch vụ logic | order-service |
| service.version | Phiên bản đang chạy | 2.3.1 |
| service.instance.id | Định danh một instance | order-pod-7f9c |
| deployment.environment.name | Môi trường triển khai | production |
| host.name | Tên máy chủ hoặc node | node-03 |

Resource giúp phân biệt telemetry của các dịch vụ, phiên bản, môi trường và instance. Ví dụ, khi lỗi chỉ xuất hiện sau một lần triển khai, có thể lọc theo service.version để so sánh phiên bản mới với phiên bản trước.

Tên dịch vụ cần ổn định và phản ánh dịch vụ logic. Không nên gắn một giá trị mới cho service.name ở mỗi yêu cầu hoặc dùng ID người dùng làm tên dịch vụ. Các thông tin thay đổi theo từng thao tác thuộc về span, log hoặc metric phù hợp, không phải resource.

### 3.2. Instrumentation scope — thành phần tạo dữ liệu

Instrumentation scope cho biết thư viện hoặc thành phần đo đạc nào đã tạo telemetry, thường gồm tên và phiên bản instrumentation. Nó giúp phân biệt dữ liệu do thư viện HTTP, thư viện truy cập cơ sở dữ liệu hay mã instrumentation nội bộ tạo ra.

Resource trả lời “thực thể nào phát ra dữ liệu?”, còn instrumentation scope trả lời “thành phần đo đạc nào tạo ra dữ liệu?”. Hai khái niệm này phục vụ những mục đích khác nhau.

### 3.3. Attributes và semantic conventions

Attributes là các cặp khóa-giá trị gắn vào span, metric hoặc log để bổ sung ngữ cảnh. Ví dụ, span của một yêu cầu HTTP có thể chứa method, route đã chuẩn hóa, status code và tên dịch vụ đích.

Semantic conventions (quy ước ngữ nghĩa) xác định tên và cách dùng thuộc tính theo một quy ước chung. Khi nhiều nhóm cùng dùng một tên thuộc tính cho cùng một ý nghĩa, dữ liệu có thể được truy vấn và so sánh thống nhất. Nếu mỗi dịch vụ tự đặt tên khác nhau cho cùng một khái niệm, dashboard và truy vấn tổng hợp sẽ khó duy trì.

Hãy chọn thuộc tính có ý nghĩa vận hành, giữ kiểu dữ liệu nhất quán và tránh đưa dữ liệu nhạy cảm vào telemetry. Không ghi mật khẩu, token truy cập, khóa bí mật, thông tin thanh toán hoặc dữ liệu cá nhân không cần thiết. Với đường dẫn HTTP, nên dùng route mẫu như /orders/{orderId} thay vì URL có mã định danh thực tế.

## 4. Liên kết telemetry xuyên dịch vụ bằng context propagation

Trong hệ thống phân tán, một yêu cầu có thể đi từ API gateway đến order service, rồi gọi inventory service và payment service. Mỗi dịch vụ có thể tạo span riêng. Để các span thuộc cùng một trace, ngữ cảnh theo dõi phải được truyền qua ranh giới tiến trình.

Context propagation là cơ chế truyền ngữ cảnh thực thi giữa các thành phần. Với tracing, ngữ cảnh thường mang trace ID, span ID hiện tại và thông tin cờ trace. W3C Trace Context định nghĩa các header phổ biến như traceparent và tracestate để các hệ thống tương thích có thể trao đổi ngữ cảnh.

Luồng đơn giản:

1. Dịch vụ A nhận yêu cầu và tạo span gốc hoặc tiếp tục trace đã có.
2. Khi A gọi dịch vụ B, instrumentation chèn trace context vào metadata của lời gọi, thường là HTTP headers.
3. Dịch vụ B đọc context, tạo span con hoặc span tiếp nối phù hợp.
4. Khi B gọi dịch vụ C, context tiếp tục được truyền.
5. Backend nhận các span có cùng trace ID và dựng lại hành trình.

Nếu một dịch vụ làm mất context, trace có thể bị chia thành nhiều phần rời rạc. Các span vẫn có thể được thu thập, nhưng người điều tra khó xác định quan hệ giữa chúng. Vì vậy cần kiểm tra cả chiều gửi và chiều nhận context, đặc biệt tại gateway, HTTP client, message broker và các tác vụ bất đồng bộ.

Baggage là dữ liệu ngữ cảnh tùy chọn có thể được truyền cùng context, chẳng hạn một mã phân nhóm phục vụ xử lý. Baggage có thể lan truyền qua nhiều dịch vụ; chỉ đưa vào đó dữ liệu được phép chia sẻ và thật sự cần thiết. Không truyền token, thông tin xác thực hoặc dữ liệu cá nhân nhạy cảm.

## 5. OpenTelemetry trong ứng dụng Java/Spring Boot

OpenTelemetry là bộ tiêu chuẩn và công cụ mã nguồn mở cho việc tạo, thu thập và xuất telemetry. OpenTelemetry không phải một hệ thống lưu trữ hay giao diện dashboard. Nó cung cấp API, SDK, instrumentation và giao thức để chuyển dữ liệu đến các hệ thống quan sát phù hợp.

Các thành phần thường gặp:

- **API** cung cấp giao diện để ứng dụng hoặc thư viện tạo span, metric và log.
- **SDK** thực thi việc thu thập, áp dụng cấu hình, xử lý và xuất dữ liệu. Nếu ứng dụng chỉ có API mà chưa cấu hình SDK phù hợp, dữ liệu có thể không được xuất ra ngoài.
- **Instrumentation** bổ sung việc đo đạc. Auto-instrumentation có thể tự động tạo telemetry cho framework và thư viện được hỗ trợ; manual instrumentation cho phép nhóm phát triển tạo span hoặc metric quanh nghiệp vụ riêng.
- **Exporter** chuyển telemetry từ SDK đến đích, thường qua OTLP.
- **OpenTelemetry Collector** nhận telemetry, xử lý theo cấu hình và chuyển tiếp đến một hoặc nhiều backend.

### 5.1. Bắt đầu với Spring Boot

Với một ứng dụng Spring Boot, có thể dùng Java agent để tự động instrument các thành phần được hỗ trợ như máy chủ HTTP, HTTP client và một số thư viện truy cập dữ liệu. Cách này giúp có trace nền tảng mà không cần tự viết span cho mọi lời gọi thư viện.

Ví dụ cấu hình minh họa khi chạy ứng dụng:

~~~bash
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_RESOURCE_ATTRIBUTES=service.version=2.3.1,deployment.environment.name=staging
export JAVA_TOOL_OPTIONS="-javaagent:/otel/opentelemetry-javaagent.jar"
~~~

Các biến trên minh họa những thông tin quan trọng: tên dịch vụ, điểm nhận OTLP, giao thức, thuộc tính resource và vị trí Java agent. Đường dẫn agent, endpoint, giao thức và cấu hình TLS phải phù hợp với môi trường triển khai thực tế. Trong production, cần cấu hình xác thực và mã hóa đường truyền theo hạ tầng; không dùng chế độ kết nối không bảo mật của môi trường thử nghiệm.

Auto-instrumentation cho biết các thao tác kỹ thuật như nhận HTTP request hoặc gọi HTTP client. Tuy nhiên, nó không phải lúc nào cũng hiểu ý nghĩa nghiệp vụ. Có thể bổ sung manual instrumentation cho một bước quan trọng, ví dụ xác thực đơn hàng hoặc tính phí vận chuyển.

### 5.2. Tạo span cho một thao tác nghiệp vụ

Đoạn Java sau minh họa cách tạo span quanh một thao tác. Ví dụ giả định OpenTelemetry SDK đã được cấu hình và ứng dụng có một Tracer phù hợp:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {
    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public void validateOrder(String orderId) {
        Span span = tracer.spanBuilder("order.validate").startSpan();

        try (Scope scope = span.makeCurrent()) {
            // Chỉ thêm định danh nếu chính sách dữ liệu cho phép.
            span.setAttribute("order.validation.type", "standard");
            validateBusinessRules(orderId);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateBusinessRules(String orderId) {
        // Thực hiện kiểm tra nghiệp vụ.
    }
}
~~~

startSpan() bắt đầu đo thời gian; makeCurrent() đặt span vào context hiện tại để các thao tác lồng bên trong có thể tiếp tục trace; recordException() ghi nhận ngoại lệ; setStatus() đánh dấu span lỗi; end() kết thúc span. Khối try-with-resources đóng scope để khôi phục context trước đó, kể cả khi có ngoại lệ.

Trong mã thực tế, nên quản lý Tracer qua cấu hình hoặc dependency injection và đặt tên span ổn định. Không đưa dữ liệu có cardinality cao hoặc dữ liệu nhạy cảm vào attributes nếu không có nhu cầu rõ ràng và chính sách cho phép. Với thao tác đã được auto-instrumentation bao phủ, chỉ thêm span nghiệp vụ khi nó cung cấp ranh giới hoặc ngữ cảnh mới có ích.

## 6. Đưa telemetry qua OpenTelemetry Collector

Collector là thành phần trung gian có thể chạy như agent gần ứng dụng hoặc gateway dùng chung. Nó tách ứng dụng khỏi chi tiết của backend và tập trung các bước nhận, xử lý, định tuyến và xuất telemetry.

Một pipeline Collector thường gồm:

1. **Receiver** nhận dữ liệu từ ứng dụng hoặc hệ thống khác, ví dụ OTLP qua gRPC hay HTTP.
2. **Processor** xử lý dữ liệu, ví dụ gom lô (batch), giới hạn bộ nhớ, lọc hoặc lấy mẫu theo cấu hình.
3. **Exporter** gửi dữ liệu đến backend hoặc một đích tiếp theo.
4. **Pipeline** kết nối receiver, processor và exporter cho từng loại tín hiệu.

Sơ đồ luồng:

~~~text
Spring Boot application
  |  traces / metrics / logs
  |  OTLP
  v
OpenTelemetry Collector
  |  receive -> process -> export
  +-----------------------> Trace backend
  +-----------------------> Metrics backend
  +-----------------------> Log backend
~~~

Ví dụ cấu hình tối giản để kiểm tra Collector trong môi trường học tập:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Cấu hình này nhận cả ba tín hiệu qua OTLP, gom lô và xuất thông tin ra đầu ra debug để kiểm tra. Nó phục vụ minh họa luồng dữ liệu; một hệ thống thực tế cần exporter phù hợp với backend, giới hạn tài nguyên, chính sách lọc, bảo mật mạng, xác thực và cấu hình lưu giữ dữ liệu. Tên và khả năng của receiver, processor, exporter phụ thuộc bản phân phối Collector được triển khai.

Collector có thể áp dụng một số chính sách tập trung. Ví dụ, processor batch giúp giảm chi phí gửi nhiều bản ghi nhỏ; memory limiter giúp kiểm soát áp lực bộ nhớ; filter có thể loại bỏ dữ liệu không cần thiết; sampling có thể giảm lượng trace được lưu. Các chính sách này phải được thiết kế cẩn thận để không loại bỏ dữ liệu cần cho điều tra hoặc làm sai lệch cách diễn giải số liệu.

## 7. Sampling, chất lượng dữ liệu và chi phí

Một hệ thống có lưu lượng lớn có thể tạo ra lượng span rất lớn. Sampling là kỹ thuật chọn một phần trace để thu thập hoặc lưu, nhằm cân bằng giữa khả năng điều tra, chi phí lưu trữ và tải xử lý.

Hai cách tiếp cận thường gặp:

- **Head sampling** quyết định lấy mẫu khi trace bắt đầu, dựa trên thông tin có tại thời điểm đó. Cách này đơn giản và kiểm soát lượng dữ liệu sớm, nhưng chưa biết kết quả cuối cùng của trace.
- **Tail sampling** quyết định sau khi đã quan sát các span của trace, có thể ưu tiên trace lỗi hoặc trace chậm. Cách này cần giữ và xử lý trace trong Collector, do đó đòi hỏi tài nguyên và cấu hình phù hợp.

Sampling có thể làm mất bằng chứng nếu tỷ lệ lấy mẫu quá thấp hoặc chính sách không giữ các trường hợp hiếm nhưng quan trọng. Cần xem xét lưu lượng, mục tiêu điều tra, yêu cầu tuân thủ và chi phí. Metric thường được dùng để quan sát xu hướng tổng thể; không nên suy ra tỷ lệ lỗi chính xác chỉ từ số trace đã được lấy mẫu nếu không hiểu chính sách sampling.

Chất lượng telemetry còn phụ thuộc vào:

- **Tính đầy đủ:** các ranh giới quan trọng có được instrument hay không; context có được truyền qua các lời gọi hay không.
- **Tính nhất quán:** tên dịch vụ, route, thuộc tính và semantic conventions có thống nhất giữa các nhóm hay không.
- **Tính chính xác:** đồng hồ hệ thống, timestamp, đơn vị đo và trạng thái lỗi có đáng tin cậy hay không.
- **Tính an toàn:** dữ liệu nhạy cảm có bị thu thập hoặc truyền đi ngoài ý muốn hay không.
- **Tính bền vững:** ứng dụng và Collector có xử lý được khi backend chậm, mất kết nối hoặc quá tải hay không.

Telemetry cũng có chi phí CPU, bộ nhớ, mạng và lưu trữ. Việc thêm quá nhiều span, log ở mức debug hoặc metric với cardinality cao có thể làm tăng chi phí và gây ảnh hưởng đến ứng dụng. Cần đo tác động, đặt mức chi tiết hợp lý và rà soát dữ liệu thực tế sau khi triển khai.

## 8. Dùng telemetry để điều tra một sự cố

Giả sử người dùng phản ánh thao tác tạo đơn hàng chậm. Một quy trình điều tra có thể thực hiện như sau:

1. **Xác định phạm vi:** kiểm tra metric lưu lượng, tỷ lệ lỗi và histogram độ trễ của endpoint tạo đơn hàng. Xác định thời điểm bắt đầu và xem vấn đề ảnh hưởng đến toàn bộ yêu cầu hay chỉ một nhóm.
2. **Chọn trace đại diện:** mở một trace chậm trong khoảng thời gian có vấn đề. Kiểm tra thời lượng từng span và quan hệ cha-con.
3. **Khoanh vùng bước bất thường:** nếu span gọi inventory service chiếm phần lớn thời gian, so sánh các trace khác và xem có cùng biểu hiện hay không.
4. **Đọc log có liên kết:** lọc log theo trace ID hoặc span ID để tìm timeout, retry, lỗi kết nối hoặc thông tin bổ sung.
5. **Đối chiếu ngữ cảnh:** kiểm tra resource như service version, deployment environment và instance để xem vấn đề có tập trung ở một phiên bản hoặc node.
6. **Kiểm chứng giả thuyết:** đối chiếu metric của dịch vụ phụ thuộc, kiểm tra thay đổi triển khai và thử lại trong điều kiện có thể tái hiện.
7. **Đánh giá sau xử lý:** tiếp tục theo dõi metric và trace để xác nhận độ trễ đã trở về mức mong đợi và không phát sinh lỗi mới.

Không nên kết luận nguyên nhân chỉ từ một span hoặc một dòng log. Một span dài có thể do dịch vụ đích chậm, hàng đợi, retry, kết nối mạng hoặc thời gian chờ tài nguyên. Cần đối chiếu nhiều tín hiệu và xem xét bối cảnh trước khi thay đổi hệ thống.

## 9. Những lỗi thiết kế telemetry thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Đặt service.name khác nhau giữa các instance của cùng dịch vụ | Khó nhóm và so sánh dữ liệu | Dùng tên dịch vụ logic ổn định; đưa định danh instance vào thuộc tính riêng |
| Không truyền trace context qua HTTP hoặc message broker | Trace bị đứt đoạn | Kiểm tra instrumentation và cơ chế inject/extract context ở mỗi ranh giới |
| Tạo span cho mọi hàm nhỏ | Trace quá dày, khó đọc và tốn tài nguyên | Tập trung vào ranh giới có ý nghĩa vận hành hoặc nghiệp vụ |
| Dùng ID duy nhất làm nhãn metric | Cardinality và chi phí tăng mạnh | Chỉ dùng chiều có tập giá trị hữu hạn; dùng trace hoặc log cho điều tra từng thực thể |
| Ghi log không có cấu trúc hoặc thiếu trace ID | Khó truy vấn và liên kết với trace | Dùng log có cấu trúc và đưa context vào log khi phù hợp |
| Gửi token hoặc dữ liệu cá nhân vào attributes | Rủi ro lộ dữ liệu | Áp dụng allowlist, lọc và kiểm tra dữ liệu trước khi xuất |
| Chỉ kiểm tra ứng dụng mà bỏ qua Collector | Không phát hiện dữ liệu bị loại, nghẽn hoặc lỗi xuất | Theo dõi sức khỏe Collector và xác minh dữ liệu đến backend |
| Sampling không phù hợp | Thiếu trace quan trọng hoặc chi phí quá cao | Chọn chính sách dựa trên mục tiêu vận hành và kiểm tra tác động |

## 10. Nguyên tắc thiết kế telemetry có ích

Khi instrument một dịch vụ Java/Spring Boot, hãy bắt đầu từ các câu hỏi vận hành cần trả lời. Chọn metric để theo dõi lưu lượng, lỗi, độ trễ và tài nguyên; chọn span quanh các ranh giới HTTP, truy cập dữ liệu, gọi dịch vụ và nghiệp vụ quan trọng; dùng log để ghi lại sự kiện cần giải thích.

Tiếp theo, thống nhất resource và semantic conventions để dữ liệu từ các dịch vụ có thể so sánh. Đảm bảo trace context được truyền qua các ranh giới đồng bộ và bất đồng bộ. Cấu hình OTLP và Collector để có đường đi rõ ràng từ ứng dụng đến backend, đồng thời theo dõi lỗi xuất và mức tiêu thụ tài nguyên.

Cuối cùng, kiểm tra telemetry như kiểm tra một tính năng của hệ thống: tạo một yêu cầu mẫu, xác nhận trace có đủ span, metric có đơn vị và nhãn hợp lý, log có thể liên kết, Collector nhận và xuất dữ liệu thành công. Kiểm tra cả trường hợp lỗi, timeout và tải cao. Dữ liệu quan sát chỉ hữu ích khi người vận hành có thể tin tưởng và dùng nó để trả lời câu hỏi thực tế.

## Kết luận

Telemetry cung cấp bằng chứng về hành vi của hệ thống trong lúc vận hành. Traces mô tả hành trình, metrics cho thấy xu hướng định lượng, còn logs ghi lại sự kiện chi tiết. Resource, instrumentation scope, semantic conventions và context propagation tạo ngữ cảnh để liên kết các tín hiệu xuyên dịch vụ. Trong ứng dụng Java/Spring Boot, OpenTelemetry chuẩn hóa cách instrument và xuất dữ liệu; Collector tiếp nhận, xử lý và định tuyến telemetry đến backend. Thiết kế tốt cần cân bằng khả năng điều tra, chất lượng dữ liệu, bảo mật và chi phí.
