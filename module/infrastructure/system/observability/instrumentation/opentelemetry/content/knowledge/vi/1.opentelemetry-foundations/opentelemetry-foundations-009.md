# Mức trưởng thành của từng tín hiệu và từng cách triển khai

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt mức ổn định do dự án OpenTelemetry công bố với mức trưởng thành vận hành của một hệ thống.
- Đánh giá riêng traces, metrics và logs thay vì gán một nhãn trưởng thành chung cho toàn bộ hệ thống.
- Nhận biết phần việc của Java agent, Spring Boot starter, OpenTelemetry API/SDK và OpenTelemetry Collector.
- Chọn cách triển khai phù hợp, kết hợp tự động hóa với instrumentation thủ công và xác định những điểm cần kiểm tra trước khi đưa telemetry vào production.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module tập trung tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs với ngữ cảnh thống nhất. Người học tìm hiểu spans, context propagation, sampling, semantic conventions và cách xuất telemetry qua Collector nhằm chẩn đoán một yêu cầu đi qua nhiều dịch vụ.

Trong một ứng dụng thực tế, traces có thể đã được thu thập đầy đủ trong khi metrics mới chỉ có số liệu JVM, còn logs vẫn nằm trong các tệp văn bản rời rạc. Một nhóm có thể dùng Java agent ổn định cho HTTP và JDBC nhưng vẫn đang thử nghiệm một instrumentation library tự viết. Vì vậy, câu hỏi “hệ thống đã trưởng thành với OpenTelemetry chưa?” cần được tách thành những câu hỏi nhỏ hơn: từng tín hiệu đã đạt đến đâu, từng thành phần đang dùng có mức ổn định nào, và cách triển khai đã được vận hành tốt đến mức nào?

## 1. Hai khái niệm trưởng thành cần phân biệt

### 1.1. Mức ổn định của thành phần OpenTelemetry

OpenTelemetry gồm nhiều lớp: specification, API, SDK, instrumentation libraries, exporters và các thành phần của Collector. Mỗi lớp và mỗi thành phần có thể có trạng thái phát triển khác nhau. Trong tài liệu của dự án, các mức thường gặp gồm:

| Trạng thái | Ý nghĩa khi lựa chọn | Cách sử dụng thận trọng |
|---|---|---|
| Development | Thiết kế hoặc chức năng còn đang được phát triển; hành vi có thể thay đổi đáng kể. | Thử nghiệm có giới hạn, tránh đặt thành phụ thuộc bắt buộc của production. |
| Alpha | Đã có bản triển khai để đánh giá nhưng API, cấu hình hoặc hành vi chưa cam kết ổn định. | Dùng trong thử nghiệm có kế hoạch nâng cấp và phương án thay thế. |
| Beta | Đã trưởng thành hơn, có thể dùng để kiểm chứng trong môi trường gần production; vẫn cần xem cam kết tương thích cụ thể. | Đánh giá rủi ro thay đổi và kiểm tra tương thích ở mỗi lần nâng phiên bản. |
| Stable | Thành phần đã có cam kết ổn định theo phạm vi mà dự án công bố. | Có thể làm nền tảng production khi phiên bản, cấu hình, bảo mật và vận hành cũng đáp ứng yêu cầu. |

Một số tài liệu hoặc registry còn dùng nhãn như `Experimental` hay `Deprecated`. Cần đọc định nghĩa của chính thành phần đó. `Deprecated` thường mô tả trạng thái vòng đời cần chuyển đổi, không phải một bậc trưởng thành cao hơn `Stable`.

Không suy ra trạng thái của cả hệ sinh thái từ một nhãn. Ví dụ, việc OTLP đã được hỗ trợ không chứng minh mọi exporter, receiver, processor hay instrumentation library đều Stable. Tương tự, một signal có data model đã ổn định không có nghĩa mọi thư viện Java ghi signal đó đều có cùng mức ổn định.

Khi đánh giá một dependency, hãy ghi rõ tên artifact hoặc component, phiên bản, ngôn ngữ, trạng thái được công bố và phạm vi cam kết. Tra cứu đúng tài liệu của phiên bản đang triển khai; không lấy trạng thái của phiên bản mới nhất để áp dụng ngược cho một phiên bản cũ.

### 1.2. Mức trưởng thành vận hành của hệ thống

Trạng thái Stable của thư viện là một thuộc tính của thành phần phần mềm. Mức trưởng thành vận hành cho biết đội ngũ đã dùng thành phần đó để tạo ra telemetry có ích và duy trì nó trong thực tế đến đâu. Có thể dùng thang đánh giá nội bộ sau cho từng signal:

| Mức | Tên gọi thực hành | Dấu hiệu nhận biết |
|---|---|---|
| 0 | Chưa thu thập | Không có dữ liệu đáng tin cậy hoặc dữ liệu không đến được nơi quan sát. |
| 1 | Thu thập cơ bản | Signal được tạo và xuất đi; có thể xác định dịch vụ và kiểm tra dữ liệu đến backend. |
| 2 | Có ngữ cảnh | Dữ liệu có resource attributes, semantic conventions và liên kết với các tín hiệu liên quan khi phù hợp. |
| 3 | Sẵn sàng vận hành | Có kiểm soát sampling, cardinality, khối lượng, chi phí, bảo mật, lưu giữ và xử lý sự cố. |
| 4 | Được tối ưu và quản trị | Có tiêu chuẩn dùng chung, kiểm tra chất lượng tự động, mục tiêu dịch vụ và quy trình cải tiến dựa trên dữ liệu. |

Đây là thang thực hành để đội ngũ tự đánh giá, không phải trạng thái chính thức do OpenTelemetry cấp. Một signal ở mức 4 vẫn có thể dựa trên một instrumentation library Alpha; khi đó cần ghi nhận rủi ro phụ thuộc riêng. Ngược lại, dùng toàn bộ thư viện Stable không tự động đưa hệ thống lên mức vận hành 3 hoặc 4.

## 2. Đánh giá riêng từng tín hiệu

### 2.1. Traces: theo dõi đường đi của một yêu cầu

Trace mô tả hành trình của một yêu cầu hoặc một công việc qua nhiều thành phần. Trace gồm các span có quan hệ cha-con hoặc quan hệ liên kết. Trace context mang trace ID, span ID và thông tin sampling; context propagation chuyển ngữ cảnh qua biên HTTP, messaging hoặc lời gọi giữa các dịch vụ.

Có thể đánh giá traces theo các dấu hiệu sau:

| Mức | Dấu hiệu đối với traces |
|---|---|
| 0 | Không có span hữu ích, hoặc trace chỉ xuất hiện cục bộ và không được xuất đi. |
| 1 | Java agent hoặc SDK tạo được span cho các luồng chính như HTTP server/client và một số thao tác database; trace đến backend và có `service.name`. |
| 2 | Trace context được truyền qua các dịch vụ; các span có quan hệ đúng; tên span và attributes mô tả thao tác theo semantic conventions; các đoạn nghiệp vụ quan trọng có custom span khi cần. |
| 3 | Có chính sách head sampling hoặc tail sampling phù hợp; kiểm soát kích thước span và dữ liệu nhạy cảm; kiểm tra mất span, lỗi exporter, độ trễ và tải lên Collector. |
| 4 | Trace được dùng thường xuyên để điều tra luồng xuyên dịch vụ, phân tích latency và xác định điểm nghẽn; quy ước instrumentation được kiểm tra trong CI hoặc review. |

Ví dụ, một yêu cầu tạo đơn hàng đi qua API Gateway, `orders-service`, `inventory-service` và `payment-service`. Nếu mỗi dịch vụ tạo một trace riêng, người vận hành phải tự ghép log và timestamp, nên chưa đạt mức có ngữ cảnh. Khi trace context được truyền liên tục, các span cùng trace ID và thể hiện quan hệ gọi nhau, người vận hành có thể xác định dịch vụ nào làm tăng latency.

Sampling là một phần của trưởng thành vận hành. Head sampling quyết định giữ trace từ đầu dựa trên thông tin có sẵn tại thời điểm bắt đầu; cách này đơn giản và giới hạn chi phí nhưng có thể loại bỏ một trace trước khi biết nó kết thúc bằng lỗi. Tail sampling quyết định sau khi đã quan sát các span của trace; cách này có thể ưu tiên giữ trace lỗi hoặc chậm, nhưng đòi hỏi Collector hoặc hệ thống xử lý có khả năng gom các span cùng trace và cần thiết kế tài nguyên, timeout, routing phù hợp. Không nên đặt tỷ lệ sampling cao chỉ để “có nhiều dữ liệu”; cần cân bằng khả năng điều tra, tải hệ thống và chi phí lưu trữ.

Các span nên mô tả thao tác, không biến mọi giá trị nghiệp vụ thành tên span. Tránh đưa email, token, nội dung request, mã khách hàng hoặc định danh duy nhất vào span name hay attributes nếu không có lý do và chính sách bảo vệ phù hợp. Với dữ liệu có cardinality cao, cần cân nhắc khả năng truy vấn và chi phí.

### 2.2. Metrics: đo hành vi tổng hợp của hệ thống

Metrics là các phép đo được tổng hợp theo thời gian. Trong ứng dụng Java, chúng thường dùng để theo dõi số request, tỷ lệ lỗi, thời gian xử lý, số kết nối, hàng đợi và tài nguyên JVM. Counter phù hợp với giá trị tăng dần; histogram mô tả phân bố như latency; gauge hoặc các công cụ đo tương đương thể hiện giá trị có thể tăng giảm.

| Mức | Dấu hiệu đối với metrics |
|---|---|
| 0 | Không có metric đáng tin cậy hoặc không biết metric thuộc dịch vụ/môi trường nào. |
| 1 | Có metric nền tảng như JVM, HTTP request và thời gian xử lý; metric được xuất và truy vấn được. |
| 2 | Metric có resource attributes và tên/đơn vị/ý nghĩa nhất quán; dimensions được chọn có chủ đích; có thể đối chiếu với traces. |
| 3 | Có ngân sách cardinality, cấu hình histogram phù hợp, chính sách temporality và chu kỳ xuất rõ ràng; cảnh báo được kiểm thử và tránh tạo chuỗi thời gian không kiểm soát. |
| 4 | Metric gắn với SLI/SLO, được dùng trong capacity planning và cải tiến hiệu năng; chất lượng metric được quản trị qua tiêu chuẩn chung. |

Rủi ro phổ biến nhất là cardinality. Nếu mỗi `order.id`, `user.id`, URL chứa mã động hoặc exception message trở thành một label, số chuỗi thời gian có thể tăng rất nhanh. Hãy ưu tiên các dimension có tập giá trị hữu hạn và hữu ích cho việc phân tích, chẳng hạn phương thức HTTP, route đã chuẩn hóa, trạng thái kết quả hoặc loại thao tác. Dữ liệu định danh từng request thường phù hợp hơn với trace hoặc log có kiểm soát.

Trong Spring Boot, đội ngũ có thể đã dùng Micrometer và Spring Boot Actuator trước khi đưa OpenTelemetry vào. Khi đó cần quyết định rõ đường xuất metrics: dùng tích hợp/bridge phù hợp, dùng OpenTelemetry SDK trực tiếp, hoặc duy trì một đường thu thập đã được chuẩn hóa. Không cấu hình hai đường instrumentation cùng tạo một metric giống nhau mà không có chủ đích, vì có thể dẫn đến số liệu trùng lặp hoặc cách đặt tên khác nhau.

### 2.3. Logs: ghi lại sự kiện và chi tiết có ngữ cảnh

Logs thường mô tả sự kiện cụ thể: một đơn hàng được tạo, một thao tác bị từ chối, hoặc một dependency trả về lỗi. Một log record có thể mang timestamp, severity, body, attributes và resource. Khi được kết nối với OpenTelemetry, record còn có thể mang trace ID và span ID để chuyển từ một trace sang các log liên quan.

| Mức | Dấu hiệu đối với logs |
|---|---|
| 0 | Log nằm rải rác, khó tìm, thiếu thời gian hoặc không xác định được dịch vụ phát sinh. |
| 1 | Log được thu gom tập trung, có timestamp, severity và resource/service identity; có thể truy vấn theo dịch vụ. |
| 2 | Log có cấu trúc; trường được chuẩn hóa; trace ID/span ID được gắn khi có context; người vận hành có thể chuyển từ trace sang log liên quan. |
| 3 | Có chính sách lọc/redact dữ liệu nhạy cảm, quyền truy cập, retention, giới hạn volume và xử lý log khi exporter hoặc backend gián đoạn. |
| 4 | Log được quản trị theo schema và mục đích; sự kiện nghiệp vụ quan trọng có định nghĩa rõ; quy trình điều tra và audit được kiểm soát. |

Một ứng dụng có thể xuất traces và metrics bằng OpenTelemetry SDK nhưng tiếp tục ghi logs qua SLF4J/Logback ra stdout. Nền tảng triển khai hoặc Collector có thể thu gom stdout và chuyển log đến backend. Cách này vẫn có thể phù hợp nếu log có cấu trúc, resource identity và trace context được gắn đúng cách. Việc Collector có `logs` pipeline hoặc backend nhận OTLP logs không chứng minh ứng dụng đã tạo log record có chất lượng.

Với Java, cần kiểm tra đúng logging framework và phiên bản khi chọn appender, bridge hoặc cơ chế inject trace context vào MDC. Nếu dùng một appender OpenTelemetry và đồng thời thu gom stdout của cùng log record, hãy kiểm tra để tránh gửi hai bản giống nhau. Không ghi access token, mật khẩu, thông tin thanh toán hoặc dữ liệu cá nhân vào log chỉ vì backend có khả năng tìm kiếm chúng.

### 2.4. Không gộp điểm trưởng thành của ba tín hiệu

Ví dụ một dịch vụ có thể được đánh giá như sau:

| Tín hiệu | Mức vận hành | Nhận xét |
|---|---:|---|
| Traces | 3 | Có trace xuyên dịch vụ, sampling và kiểm soát dữ liệu. |
| Metrics | 2 | Có metric HTTP/JVM và resource attributes, nhưng chưa có ngân sách cardinality và SLO. |
| Logs | 1 | Log đã tập trung nhưng chưa có cấu trúc và liên kết trace. |

Điểm tổng hợp “2” có thể dùng để báo cáo nhanh, nhưng không đủ để lập kế hoạch. Hành động tiếp theo ở ví dụ này là cải thiện logs và metrics; tăng sampling traces không giải quyết được hai khoảng trống đó. Khi báo cáo, luôn giữ bảng theo từng signal cùng các rủi ro thành phần liên quan.

## 3. Mức trưởng thành của từng cách triển khai

Các cách triển khai là những phương thức đưa instrumentation và telemetry vào hệ thống. Chúng không phải các bậc bắt buộc phải đi qua theo thứ tự. Một ứng dụng có thể dùng Java agent cho instrumentation phổ biến, OpenTelemetry API cho span nghiệp vụ và Collector làm điểm nhận, xử lý, định tuyến dữ liệu.

### 3.1. Java agent: tự động instrumentation

OpenTelemetry Java agent có thể tự động tạo telemetry cho nhiều thư viện và framework được hỗ trợ mà không cần sửa mã nguồn ứng dụng. Đây thường là cách nhanh để bắt đầu với traces cho HTTP server/client, database và các thư viện phổ biến; phạm vi cụ thể phụ thuộc phiên bản agent và instrumentation tương ứng.

Ví dụ cấu hình khởi chạy tối giản cho traces và metrics:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Đây là ví dụ minh họa; cần kiểm tra các biến cấu hình và protocol được phiên bản agent đang dùng hỗ trợ. Endpoint trong ví dụ dùng kết nối nội bộ không mã hóa cho môi trường thử nghiệm. Production cần thiết kế TLS, xác thực, network policy và quản lý secret phù hợp.

Java agent có lợi thế về tốc độ triển khai và độ bao phủ các thư viện được hỗ trợ. Tuy nhiên, agent không tự hiểu mọi khái niệm nghiệp vụ của ứng dụng. Nó có thể ghi nhận lời gọi repository hoặc HTTP, nhưng không biết ranh giới “xác nhận đơn hàng” hay “áp dụng chính sách giảm giá” nếu không có instrumentation bổ sung. Cũng không nên giả định rằng bật agent đồng nghĩa mọi log của ứng dụng tự động trở thành OpenTelemetry Logs; đường logs phải được kiểm tra riêng.

Khi đánh giá mức trưởng thành của agent, cần kiểm tra phiên bản agent, danh sách instrumentation được bật, ma trận tương thích với Spring Boot và các thư viện thực tế, cách cấu hình theo môi trường, khả năng tắt một instrumentation gây trùng lặp và kết quả kiểm thử khi nâng phiên bản.

### 3.2. Spring Boot starter hoặc cấu hình SDK: quản lý tích hợp ở cấp ứng dụng

Starter hoặc cơ chế autoconfigure giúp ứng dụng Spring Boot cấu hình OpenTelemetry theo quy ước của framework. Đội ngũ có thể quản lý dependency, cấu hình exporter, resource attributes và vòng đời SDK theo cách gần với cấu hình ứng dụng hiện có. Tên artifact, cách cấu hình và phạm vi hỗ trợ thay đổi theo thư viện được chọn; cần đối chiếu tài liệu của chính starter và phiên bản Spring Boot.

Cách này hữu ích khi muốn tích hợp có kiểm soát vào quy trình build/deploy, chia sẻ cấu hình giữa các dịch vụ hoặc dùng các bean được quản lý trong ứng dụng. Đổi lại, nhóm phải chịu trách nhiệm tương thích dependency, thứ tự khởi tạo và shutdown, cấu hình SDK, exporter và việc tránh tạo nhiều instance SDK ngoài ý muốn.

Starter không tự động bảo đảm mọi signal đều đã trưởng thành. Một starter có thể cấu hình traces tốt nhưng chưa cung cấp bridge logs mà nhóm cần; metrics có thể vẫn đến từ Micrometer; một instrumentation library đi kèm có thể có trạng thái khác với API/SDK nền.

### 3.3. Instrumentation thủ công bằng OpenTelemetry API

Instrumentation thủ công bổ sung ngữ cảnh nghiệp vụ mà agent không thể suy ra. Nên dùng nó cho ranh giới có ý nghĩa như xử lý đơn hàng, quyết định định tuyến hoặc gọi một quy trình quan trọng. Tránh tạo span cho mọi hàm nhỏ, vì điều đó làm trace khó đọc và tăng chi phí.

Ví dụ minh họa tạo span cho thao tác nghiệp vụ:

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.channel", channel);
    return orderRepository.save(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Đoạn mã giả định `tracer` đã được khởi tạo từ OpenTelemetry SDK/API và các kiểu `Span`, `Scope`, `StatusCode` đã được import từ API tương ứng. Trong mã thật, cần bảo đảm `Scope` luôn được đóng, span luôn được kết thúc và exception attributes không làm lộ dữ liệu nhạy cảm. Nên dùng tên span ổn định như `order.create`, không ghép mã đơn hàng vào tên span.

Instrumentation thủ công có thể tăng độ chính xác nghiệp vụ nhưng cũng tạo trách nhiệm bảo trì. Đội ngũ cần quy ước tên span, attributes, xử lý lỗi, context propagation qua executor hoặc tác vụ bất đồng bộ, và kiểm thử để tránh span bị thiếu hoặc kết thúc sai thời điểm.

API metrics cũng có thể được dùng để tạo phép đo nghiệp vụ có tập dimension giới hạn, chẳng hạn số đơn hàng theo kênh. Hãy thống nhất tên, đơn vị và ý nghĩa metric; tránh đưa ID riêng lẻ vào attributes. Với logs, ưu tiên log có cấu trúc và gắn trace context thông qua cơ chế tích hợp đã được kiểm tra.

### 3.4. OpenTelemetry Collector: xử lý và định tuyến telemetry

Collector là thành phần nhận telemetry từ ứng dụng hoặc agent, xử lý theo pipeline rồi xuất đến một hoặc nhiều backend. Một pipeline thường gồm receiver, processor và exporter. Collector có thể giúp chuẩn hóa resource attributes, batch dữ liệu, giới hạn bộ nhớ, lọc hoặc định tuyến theo môi trường.

Ví dụ pipeline OTLP tối giản cho cả ba signal:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true # Chỉ minh họa cho môi trường thử nghiệm

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Đây là cấu hình khung để giải thích cấu trúc pipeline; cần kiểm tra tên component, khả năng hỗ trợ signal, cấu hình TLS và schema theo bản phân phối/phiên bản Collector thực tế. Trong production, không dùng `insecure: true`; cần bật TLS và cấu hình xác thực, giới hạn truy cập, tài nguyên, retry/queue và giám sát chính Collector. Không phải mọi bản phân phối Collector đều đóng gói cùng một tập receiver, processor và exporter.

Collector không tự tạo ra span nghiệp vụ, metric ứng dụng hoặc log có cấu trúc còn thiếu. Một pipeline `traces` đang chạy chỉ chứng minh Collector có đường nhận/xử lý/export traces; nó không chứng minh ứng dụng đã instrument đúng. Trạng thái của từng component Collector cũng phải được kiểm tra riêng, đặc biệt với component đóng góp từ distribution mở rộng.

### 3.5. Kết hợp các phương thức

Trong ứng dụng Java/Spring Boot, một kiến trúc kết hợp thường đem lại độ bao phủ và khả năng kiểm soát tốt:

1. Dùng Java agent để thu thập spans và metrics tự động từ framework/thư viện đã hỗ trợ.
2. Dùng OpenTelemetry API để thêm span nghiệp vụ tại một số ranh giới quan trọng.
3. Giữ logs có cấu trúc qua logging framework hiện có; bổ sung trace context bằng bridge/appender phù hợp hoặc thu gom stdout theo thiết kế nền tảng.
4. Gửi telemetry đến Collector để batch, áp dụng chính sách và định tuyến đến backend.
5. Theo dõi chính agent, SDK và Collector để phát hiện lỗi export, queue đầy hoặc dữ liệu bị loại bỏ.

Khi kết hợp, cần kiểm tra instrumentation trùng lặp. Ví dụ, agent và thư viện tích hợp trong ứng dụng cùng instrument một lời gọi HTTP có thể tạo hai span tương tự. Tương tự, metrics từ Micrometer và OpenTelemetry có thể bị xuất hai lần nếu cấu hình bridge không rõ ràng. Hãy xác định một nguồn có trách nhiệm chính cho từng nhóm dữ liệu và ghi lại ngoại lệ có chủ đích.

## 4. Ma trận lựa chọn phương thức theo tín hiệu

| Phương thức | Traces | Metrics | Logs | Trách nhiệm chính của đội ngũ |
|---|---|---|---|---|
| Java agent | Bao phủ tốt các thư viện được hỗ trợ; cần custom span cho ngữ nghĩa nghiệp vụ. | Có thể thu thập một số phép đo/runtime instrumentation tùy phiên bản và tích hợp. | Cần xác minh bridge/appender hoặc đường thu gom log riêng. | Quản lý agent, tương thích thư viện, cấu hình và instrumentation trùng lặp. |
| Spring Boot starter/SDK | Cấu hình SDK và instrumentation theo tích hợp của starter. | Có thể tạo/export metric qua SDK hoặc bridge. | Phụ thuộc module logs, logging framework và bridge được chọn. | Quản lý dependency, lifecycle, autoconfiguration và cấu hình theo môi trường. |
| API thủ công | Tạo span nghiệp vụ và context theo logic ứng dụng. | Tạo metric nghiệp vụ với tên, đơn vị và dimensions có kiểm soát. | Có thể phát log record qua tích hợp phù hợp; thường vẫn cần logging framework. | Duy trì quy ước, kiểm thử và chất lượng instrumentation trong mã nguồn. |
| Collector | Nhận, xử lý và định tuyến traces đã được tạo. | Nhận, xử lý và định tuyến metrics đã được tạo. | Nhận, xử lý và định tuyến logs đã được tạo. | Vận hành pipeline, component, bảo mật, tài nguyên và độ tin cậy của luồng dữ liệu. |

Không có hàng nào trong bảng thay thế hoàn toàn các hàng còn lại. Collector không thay thế instrumentation; agent không thay thế hiểu biết nghiệp vụ; API thủ công không cần tái tạo instrumentation phổ biến mà agent đã cung cấp. Hãy chọn phương thức theo signal còn thiếu, mức kiểm soát cần có và năng lực vận hành của nhóm.

## 5. Cách đánh giá một triển khai cụ thể

Có thể thực hiện đánh giá theo trình tự sau:

1. **Liệt kê signal cần có.** Với từng dịch vụ, ghi rõ traces, metrics, logs nào phục vụ điều tra, cảnh báo hoặc mục tiêu vận hành. Không mặc định mọi dịch vụ cần cùng mức chi tiết.
2. **Vẽ đường đi của dữ liệu.** Xác định thư viện tạo telemetry, cách xuất OTLP, Collector nào nhận, processor nào xử lý và backend nào lưu trữ. Với logs, ghi rõ nguồn là OTel Logs API, appender hay stdout/file collector.
3. **Kiểm tra trạng thái từng thành phần.** Ghi artifact/component, phiên bản, trạng thái stability, phạm vi tương thích và lịch nâng cấp. Đặc biệt kiểm tra instrumentation libraries và các component Collector được triển khai.
4. **Chấm mức vận hành theo từng signal.** Dùng thang 0–4 ở phần 1.2; kèm bằng chứng như trace xuyên dịch vụ, dashboard metric, truy vấn log và kết quả kiểm thử.
5. **Kiểm tra các điều kiện production.** Đánh giá context propagation, sampling, cardinality, batching, queue, retry, TLS, xác thực, quyền truy cập, retention và dữ liệu nhạy cảm.
6. **Chọn khoảng trống ưu tiên.** Ưu tiên vấn đề ảnh hưởng trực tiếp đến khả năng phát hiện và chẩn đoán sự cố. Không tăng độ chi tiết của mọi signal nếu backend, ngân sách hoặc đội vận hành chưa đáp ứng.

Một bảng đánh giá có thể ghi theo mẫu:

| Hạng mục | Nội dung cần ghi |
|---|---|
| Signal | Traces / metrics / logs |
| Nguồn tạo | Java agent, SDK, logging framework hoặc nền tảng runtime |
| Đường xuất | OTLP/gRPC, OTLP/HTTP hoặc đường thu gom khác |
| Thành phần và phiên bản | Artifact, instrumentation library, receiver, processor, exporter |
| Trạng thái upstream | Development / Alpha / Beta / Stable / trạng thái được tài liệu công bố |
| Mức vận hành | 0–4, kèm bằng chứng |
| Khoảng trống | Thiếu propagation, metric trùng, log không cấu trúc, giới hạn bảo mật... |
| Hành động tiếp theo | Việc cụ thể, người phụ trách và tiêu chí hoàn thành |

## 6. Ví dụ: đánh giá dịch vụ tạo đơn hàng

Giả sử `orders-service` là ứng dụng Spring Boot. Nhóm đã gắn Java agent và gửi dữ liệu đến Collector. Trace hiển thị các lời gọi HTTP và database, nhưng bước xác nhận đơn hàng chưa có span nghiệp vụ. Metrics có request count và JVM usage, nhưng chưa có histogram latency theo route đã chuẩn hóa. Logs được thu gom từ stdout, mỗi dòng có timestamp nhưng chưa có trace ID.

Đánh giá ban đầu:

| Tín hiệu | Mức | Bằng chứng và khoảng trống |
|---|---:|---|
| Traces | 2 | Có trace xuyên một số lời gọi kỹ thuật; cần bổ sung span `order.create` và kiểm tra propagation qua messaging. |
| Metrics | 2 | Có metric nền tảng; cần thống nhất histogram, dimensions và ngưỡng cardinality. |
| Logs | 1 | Log tập trung nhưng chưa có cấu trúc chuẩn và liên kết với trace. |

Nhóm có thể tiến hành theo từng bước: thêm custom span cho thao tác tạo đơn hàng; kiểm tra trace context qua các lời gọi bất đồng bộ; chuẩn hóa metric latency theo route; tích hợp trace ID/span ID vào log qua cơ chế tương thích với logging framework; sau đó thiết lập sampling, redaction và giới hạn volume. Mỗi thay đổi cần có kiểm tra đầu-cuối để xác nhận dữ liệu thực sự đến backend và có thể truy vấn.

Ví dụ này cho thấy việc đã cài agent và Collector mới chỉ xác nhận một phần của triển khai. Mức trưởng thành được quyết định bởi chất lượng dữ liệu, khả năng liên kết, kiểm soát vận hành và việc dữ liệu giúp giải quyết câu hỏi thực tế như “vì sao tạo đơn hàng chậm?” hay “lỗi xuất hiện ở dịch vụ nào?”.

## 7. Những nhầm lẫn thường gặp

- **Một signal Stable nghĩa là mọi cách triển khai signal đó đều Stable.** Không đúng. Phải kiểm tra API, SDK, instrumentation library, exporter và Collector component riêng.
- **OTLP nhận được dữ liệu nghĩa là instrumentation đã đầy đủ.** Không đúng. Giao thức chỉ vận chuyển dữ liệu; nó không tạo ra ngữ cảnh nghiệp vụ còn thiếu.
- **Bật Java agent là đã có đủ traces, metrics và logs.** Không nên giả định như vậy. Phạm vi hỗ trợ và cách xuất từng signal phụ thuộc agent, phiên bản và tích hợp.
- **Collector có pipeline cho logs thì logs đã có chất lượng.** Pipeline có thể chuyển tiếp log thiếu schema, thiếu trace context hoặc chứa dữ liệu nhạy cảm.
- **Tăng sampling hoặc tăng số lượng attributes luôn làm observability tốt hơn.** Dữ liệu dư thừa hoặc cardinality cao có thể làm tăng chi phí, gây quá tải và khiến truy vấn khó hơn.
- **Có thể chấm một điểm duy nhất cho cả dịch vụ.** Điểm tổng hợp che khuất signal yếu nhất; cần giữ đánh giá riêng để chọn hành động đúng.

## 8. Checklist tự đánh giá

- [ ] Tôi phân biệt được trạng thái stability của OpenTelemetry component với mức trưởng thành vận hành của hệ thống.
- [ ] Tôi biết traces, metrics và logs của dịch vụ được tạo ở đâu và đi qua những thành phần nào.
- [ ] Tôi kiểm tra trạng thái và phiên bản của từng API, SDK, instrumentation library và Collector component đang dùng.
- [ ] Traces có context propagation đúng qua các ranh giới đồng bộ và bất đồng bộ quan trọng.
- [ ] Metrics có tên, đơn vị và dimensions rõ ràng; cardinality được kiểm soát.
- [ ] Logs có cấu trúc, resource identity và trace context khi phù hợp; dữ liệu nhạy cảm được bảo vệ.
- [ ] Sampling, batching, retry, queue, TLS, xác thực và retention có cấu hình phù hợp môi trường.
- [ ] Tôi có thể nêu bằng chứng cho mức trưởng thành của từng signal và xác định hành động tiếp theo.

## Kết luận

Đánh giá OpenTelemetry cần thực hiện ở hai lớp. Lớp thứ nhất là trạng thái ổn định của từng specification, API, SDK, instrumentation library và Collector component. Lớp thứ hai là mức trưởng thành vận hành riêng của traces, metrics và logs trong hệ thống. Java agent, Spring Boot starter, API thủ công và Collector đảm nhiệm các vai trò khác nhau; chúng có thể kết hợp để đạt độ bao phủ, ngữ cảnh và khả năng kiểm soát phù hợp. Một triển khai trưởng thành là triển khai mà đội ngũ hiểu nguồn gốc dữ liệu, kiểm chứng được đường đi của từng signal, quản lý được rủi ro và dùng telemetry để trả lời các câu hỏi vận hành cụ thể.
