# Chọn cách tích hợp theo mục tiêu và ràng buộc ứng dụng

Một ứng dụng Java/Spring Boot có thể đưa telemetry vào OpenTelemetry (OTel) theo nhiều cách. Có thể gắn Java agent khi khởi chạy JVM để tự động instrument các thư viện được hỗ trợ; dùng thư viện tích hợp hoặc SDK được cấu hình theo vòng đời Spring Boot; viết instrumentation thủ công cho nghiệp vụ; hoặc giữ hệ sinh thái Micrometer hiện có và kết nối nó với pipeline OTel. Mỗi cách có mức độ can thiệp, phạm vi quan sát và yêu cầu vận hành khác nhau.

Vì vậy, lựa chọn phù hợp bắt đầu từ mục tiêu quan sát và ràng buộc của ứng dụng. Một dịch vụ cũ cần có trace nhanh mà không sửa mã thường phù hợp với Java agent. Một dịch vụ cần mô tả chính xác các bước nghiệp vụ có thể cần thêm OTel API thủ công. Một hệ thống Spring Boot đã dùng Actuator và Micrometer nên cân nhắc cách tích hợp để tận dụng instrumentation và metric hiện có, tránh xuất trùng dữ liệu.

## Xác định điều cần đạt trước khi chọn công cụ

Trước khi thêm dependency hoặc thay đổi lệnh khởi chạy, hãy trả lời bốn nhóm câu hỏi:

1. **Cần quan sát điều gì?** Chỉ cần request HTTP và truy vấn cơ sở dữ liệu, hay cần cả các bước nghiệp vụ như xác nhận tồn kho, tính giá và phát thông điệp?
2. **Ứng dụng có thể thay đổi ở đâu?** Nhóm vận hành có quyền sửa JVM startup, Docker image hoặc manifest Kubernetes không? Nhóm phát triển có thể thêm dependency và sửa mã nguồn không?
3. **Runtime và framework có được hỗ trợ không?** Phiên bản Java, Spring Boot, HTTP client, JDBC driver, messaging client và cách đóng gói có tương thích với agent hoặc starter định chọn không?
4. **Telemetry sẽ được quản lý thế nào?** Cần xuất những tín hiệu nào, tới Collector nào, dùng giao thức nào, sampling ra sao và dữ liệu nào phải được loại bỏ hoặc bảo vệ?

Các câu trả lời này quyết định điểm đặt instrumentation, cách khởi tạo SDK và cách vận chuyển dữ liệu. Không nên chọn một thư viện chỉ vì nó dễ thêm vào `pom.xml` nếu ứng dụng không thể chạy nó trong runtime thực tế.

## Các cách tích hợp phổ biến trong hệ sinh thái Java

### Java agent: ưu tiên khi muốn tự động instrument ứng dụng hiện có

OpenTelemetry Java agent được nạp vào JVM qua tùy chọn `-javaagent`. Agent tự cấu hình phần lớn SDK và bổ sung instrumentation cho nhiều framework, thư viện và driver được hỗ trợ. Nhờ vậy, nhóm phát triển thường có thể bắt đầu thu thập span cho HTTP server, HTTP client, JDBC và các thành phần khác mà không phải sửa từng điểm gọi trong mã nghiệp vụ.

Ví dụ cấu hình qua biến môi trường khi chạy ứng dụng:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar app.jar
```

Ví dụ này minh họa xuất traces và metrics qua OTLP/gRPC tới Collector. Việc thu thập logs cần được thiết kế riêng theo logging framework và khả năng hỗ trợ của agent/SDK đang dùng; không nên cho rằng mọi dòng log của ứng dụng tự động được xuất thành OTel logs. Nếu dùng OTLP/HTTP protobuf, cần cấu hình protocol và endpoint tương ứng với cổng HTTP của Collector, thường là `4318`.

**Phù hợp khi:** cần triển khai nhanh trên nhiều dịch vụ, không muốn sửa mã nguồn, có quyền thay đổi JVM startup hoặc cấu hình container, và các thư viện chính đã được agent hỗ trợ.

**Cần cân nhắc khi:** môi trường không cho phép thêm Java agent, runtime không tương thích, ứng dụng chạy native image, hoặc nhóm cần kiểm soát rất chi tiết cách tạo telemetry. Agent cũng không hiểu đầy đủ ngữ nghĩa nghiệp vụ riêng; khi đó có thể bổ sung instrumentation thủ công qua OTel API.

### Spring Boot integration hoặc SDK autoconfiguration: ưu tiên khi muốn quản lý trong ứng dụng

Một ứng dụng có thể khởi tạo OTel SDK thông qua thư viện tích hợp Spring Boot hoặc cơ chế SDK autoconfiguration được hỗ trợ. Cách này đặt cấu hình và vòng đời telemetry trong quá trình khởi tạo ứng dụng. Nhóm có thể quản lý các bean, dependency và cấu hình theo cách quen thuộc của Spring, đồng thời chủ động chọn các thư viện instrumentation cần dùng.

Khác biệt quan trọng là **Spring Boot Actuator không đồng nghĩa với OpenTelemetry**. Actuator cung cấp endpoint quản trị và tích hợp Micrometer; để xuất telemetry theo OTel vẫn cần cấu hình bridge, registry, SDK hoặc exporter phù hợp. Một starter OTel cũng cần được kiểm tra phiên bản Spring Boot, Java, dependency và tính năng mà nó thực sự cung cấp. Không nên giả định mọi starter đều thay thế đầy đủ Java agent hoặc tự động instrument mọi thư viện.

**Phù hợp khi:** nhóm có quyền sửa dependency và cấu hình ứng dụng, muốn khởi tạo SDK rõ ràng trong Spring context, cần tích hợp với cơ chế cấu hình/bean của Spring, hoặc không thể sửa lệnh JVM để gắn agent.

**Cần cân nhắc khi:** dự án có nhiều ứng dụng với cấu hình không đồng nhất, cần bao phủ nhiều thư viện mà agent đã hỗ trợ tốt, hoặc phải tự chịu trách nhiệm cập nhật và cấu hình instrumentation. Cần kiểm tra rõ starter có tự tạo SDK hay chỉ cung cấp API/bridge để tránh thiếu SDK hoặc khởi tạo nhiều SDK ngoài ý muốn.

### Manual instrumentation: bổ sung ngữ nghĩa nghiệp vụ

Instrumentation thủ công dùng OTel API trực tiếp trong mã Java. Cách này cho phép tạo span, metric hoặc log tại các ranh giới nghiệp vụ mà thư viện tự động không thể nhận biết, ví dụ:

- `order.validate` để đo bước kiểm tra đơn hàng;
- `inventory.reserve` để biểu diễn thao tác giữ hàng;
- `payment.authorize` để theo dõi bước yêu cầu xác thực thanh toán;
- metric đếm số đơn hàng được tạo thành công theo một nhóm kênh có số lượng giá trị hữu hạn.

Ví dụ lấy tracer từ OTel API:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public void reserveInventory(String sku) {
    Tracer tracer = GlobalOpenTelemetry.getTracer("com.example.orders");
    Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("inventory.item_category", categoryOf(sku));
        inventoryClient.reserve(sku);
    } finally {
        span.end();
    }
}
```

Đoạn mã giả định OTel API đã được nối với SDK đang hoạt động, chẳng hạn SDK do Java agent hoặc Spring Boot integration cung cấp. Nếu API chạy ở chế độ no-op vì không có SDK, đoạn mã vẫn biên dịch và chạy nhưng không tạo dữ liệu được xuất. Không cần tự khởi tạo SDK trong mỗi lớp nghiệp vụ.

**Phù hợp khi:** cần trace các bước nghiệp vụ, đo logic nội bộ, bổ sung thông tin mà instrumentation tự động không biết, hoặc cần instrument thư viện nội bộ.

**Cần cân nhắc khi:** muốn instrument hàng loạt dịch vụ nhanh, không có quy ước chung giữa các nhóm, hoặc mã thủ công có nguy cơ tạo span trùng với agent. Nên đóng gói instrumentation dùng chung trong thư viện nội bộ thay vì sao chép cùng một đoạn mã ở nhiều service.

### Micrometer: giữ cách đo lường hiện có trong Spring Boot

Spring Boot thường sử dụng Micrometer làm facade cho metrics và tích hợp với Actuator. Nếu hệ thống đã có `MeterRegistry`, `Observation` hoặc Micrometer Tracing, không nhất thiết phải thay toàn bộ mã đo lường ngay lập tức. Có thể tiếp tục dùng API hiện tại và chọn registry hoặc bridge tương thích để đưa metrics/traces vào pipeline quan sát chung.

Micrometer và OTel có phạm vi giao nhau nhưng không phải cùng một API. Một registry OTLP có thể xuất metrics từ Micrometer; một bridge tracing có thể chuyển observation/tracing sang OpenTelemetry. Khả năng và cấu hình cụ thể phụ thuộc phiên bản Spring Boot, Micrometer và bridge được chọn. Việc xuất metrics qua Micrometer không tự động bảo đảm traces và logs cũng đã được tích hợp.

**Phù hợp khi:** ứng dụng đã có nhiều metric Micrometer, dashboard và cảnh báo đang dựa trên tên metric hiện hữu, hoặc nhóm muốn chuyển dần sang chuẩn vận chuyển OTel mà không viết lại toàn bộ instrumentation.

**Cần cân nhắc khi:** có nhiều registry cùng xuất một metric, cả Micrometer và OTel cùng instrument một thao tác, hoặc quy ước tên/nhãn không nhất quán. Hãy chọn một đường xuất chính cho mỗi tín hiệu và xác minh dữ liệu không bị nhân đôi.

## So sánh để lựa chọn

| Cách tích hợp | Điểm mạnh | Ràng buộc chính | Trường hợp phù hợp |
| --- | --- | --- | --- |
| Java agent | Tự động instrument nhiều thư viện; ít thay đổi mã nguồn; cấu hình tập trung qua JVM/env. | Cần gắn agent khi khởi chạy; phụ thuộc phạm vi hỗ trợ và tương thích runtime. | Dịch vụ hiện có cần nhanh chóng có traces và metrics kỹ thuật. |
| Spring Boot integration / SDK autoconfiguration | Quản lý SDK trong vòng đời ứng dụng; tích hợp dependency và cấu hình theo Spring. | Cần quản lý dependency, cấu hình và instrumentation được chọn; phải xác minh tính năng starter. | Ứng dụng kiểm soát được mã và cấu hình, không thể hoặc không muốn gắn agent. |
| Manual OTel API | Kiểm soát ngữ nghĩa nghiệp vụ và điểm đo chính xác. | Cần thiết kế, bảo trì và kiểm thử mã instrumentation. | Bổ sung span/metric cho nghiệp vụ riêng hoặc thư viện nội bộ. |
| Micrometer + registry/bridge | Tận dụng metric và observation đã có trong Spring Boot. | Phải quản lý mapping, phiên bản và tránh xuất trùng; không tự bao phủ mọi tín hiệu. | Ứng dụng đã đầu tư vào Actuator/Micrometer và cần chuyển tiếp có kiểm soát. |

Các cách này có thể kết hợp, nhưng cần xác định rõ ai sở hữu SDK, ai tạo từng loại span/metric và đường xuất nào được dùng. Một cấu hình thường gặp là Java agent tạo span kỹ thuật, mã thủ công bổ sung span nghiệp vụ, còn Collector nhận OTLP và định tuyến dữ liệu. Một cấu hình khác là Spring Boot integration khởi tạo SDK, Micrometer tiếp tục cung cấp metrics và OTel API được dùng cho các span đặc thù.

## Chọn theo ràng buộc thực tế

### Ứng dụng cũ, nhiều dịch vụ, ít khả năng sửa mã

Nếu có quyền thay đổi image hoặc lệnh JVM, hãy thử Java agent trước. Chuẩn hóa `service.name`, resource attributes và endpoint OTLP bằng cấu hình môi trường. Kiểm tra agent có hỗ trợ framework, HTTP client và driver đang dùng không. Sau đó bổ sung manual instrumentation chỉ cho những bước nghiệp vụ mà trace tự động chưa giải thích được.

### Ứng dụng Spring Boot mới, kiểm soát dependency và cấu hình

Nếu nhóm kiểm soát mã nguồn và vòng đời ứng dụng, có thể chọn một Spring Boot integration hoặc SDK autoconfiguration được duy trì và tương thích với phiên bản đang chạy. Lập danh sách instrumentation cần thiết cho HTTP server/client, JDBC, messaging và logging. Đảm bảo chỉ có một cấu hình SDK có chủ đích, sau đó bổ sung OTel API ở các điểm nghiệp vụ cần quan sát.

### Hệ thống đã dùng Actuator và Micrometer rộng rãi

Giữ các metric đang có trong giai đoạn đầu và xác định registry/bridge để xuất dữ liệu theo cách thống nhất. Kiểm tra tên metric, đơn vị, temporality và nhãn trước khi thay đổi dashboard hoặc cảnh báo. Có thể đưa traces vào qua Java agent hoặc OTel SDK, nhưng cần bảo đảm các metric không được xuất song song qua hai pipeline.

### Runtime bị giới hạn hoặc dùng native image

Không mặc định Java agent hoạt động giống trên JVM thông thường. Kiểm tra hỗ trợ của agent, framework và native-image build; nếu không tương thích, cân nhắc instrumentation và SDK được tích hợp trực tiếp, cùng những thư viện có hỗ trợ runtime đó. Kiểm tra cả exporter, TLS, context propagation và khả năng thu thập khi chạy trong môi trường thực tế.

### Môi trường có yêu cầu bảo mật hoặc mạng nghiêm ngặt

Ưu tiên gửi telemetry tới Collector nội bộ qua OTLP, cấu hình TLS và xác thực theo chính sách tổ chức. Xác định dữ liệu nhạy cảm có thể xuất hiện trong span attributes, baggage hoặc logs; lọc hoặc loại bỏ trước khi dữ liệu rời khỏi vùng tin cậy. Nếu ứng dụng không được phép kết nối Internet, Collector có thể làm điểm nhận và định tuyến nội bộ, nhưng cần quản lý dung lượng hàng đợi, retry và tình trạng mất dữ liệu khi backend gián đoạn.

## Thiết kế đường xuất và vận hành

Sau khi chọn cách instrument, cần chọn cách vận chuyển telemetry. Với Java/Spring Boot, OTLP thường là lựa chọn phù hợp để gửi dữ liệu tới OpenTelemetry Collector. Collector tách ứng dụng khỏi backend, đồng thời cung cấp nơi tập trung cấu hình receiver, processor và exporter.

```mermaid
flowchart LR
    A[Spring Boot service] --> B[Java agent hoặc SDK]
    A --> C[Manual OTel API]
    A --> D[Micrometer bridge / registry]
    B --> E[OTLP]
    C --> E
    D --> E
    E --> F[OpenTelemetry Collector]
    F --> G[Trace backend]
    F --> H[Metrics backend]
    F --> I[Logs pipeline]
```

Sơ đồ thể hiện các nguồn instrumentation có thể cùng tồn tại; không có nghĩa mọi ứng dụng cần cả ba. Nếu một tín hiệu được tạo bởi nhiều đường, cần kiểm tra xem chúng có mô tả cùng thao tác và có bị xuất trùng hay không.

Khi cấu hình, thống nhất tối thiểu các thông tin sau:

- **Resource:** `service.name`, phiên bản dịch vụ, namespace và môi trường triển khai. Tên dịch vụ phải ổn định và phân biệt được từng service.
- **Protocol và endpoint:** OTLP/gRPC hoặc OTLP/HTTP; chọn đúng cổng và cấu hình TLS/xác thực.
- **Signals:** xác định rõ traces, metrics và logs được tạo ở đâu, xuất bằng exporter nào và backend nào nhận chúng.
- **Sampling:** chọn head sampling ở SDK hoặc tail sampling tại Collector theo nhu cầu; lưu ý tail sampling cần định tuyến các span cùng trace tới cùng bộ xử lý.
- **Bảo vệ dữ liệu:** tránh secrets và dữ liệu cá nhân trong attributes, baggage, metric labels và logs; áp dụng lọc ở điểm phù hợp.
- **Chi phí:** kiểm soát metric cardinality, tỷ lệ sampling, batch, queue, retry và tài nguyên của agent/SDK/Collector.

Không nên mặc định cấu hình exporter giống nhau cho mọi môi trường. Development có thể dùng Collector cục bộ; staging cần kiểm tra kết nối và dữ liệu; production cần TLS, xác thực, giới hạn mạng, sampling và chính sách lưu trữ phù hợp.

## Quy trình ra quyết định và triển khai

1. **Liệt kê mục tiêu quan sát:** chọn request, dependency và nghiệp vụ cần đo; xác định tín hiệu cần có.
2. **Kiểm tra ràng buộc:** phiên bản Java/Spring Boot, thư viện, runtime, cách đóng gói, quyền sửa JVM startup và dependency.
3. **Chọn cách tích hợp nền:** Java agent nếu ưu tiên tự động và có thể gắn agent; Spring Boot integration/SDK nếu cần quản lý trong ứng dụng; Micrometer bridge nếu cần tận dụng hệ thống metrics hiện có.
4. **Bổ sung instrumentation còn thiếu:** dùng OTel API cho các bước nghiệp vụ quan trọng, tránh lặp span mà agent hoặc thư viện đã tạo.
5. **Chuẩn hóa metadata và propagation:** đặt Resource, dùng Semantic Conventions, kiểm tra context qua HTTP, messaging và tác vụ bất đồng bộ.
6. **Cấu hình xuất và bảo vệ:** gửi OTLP tới Collector, thiết lập TLS/xác thực, sampling, lọc dữ liệu và giới hạn tài nguyên.
7. **Kiểm chứng trên luồng thật:** gửi một request đầu cuối và kiểm tra trace, metric, log, Resource, quan hệ span, dữ liệu bị loại và trạng thái exporter.

Một lần kiểm tra đầu cuối nên trả lời được: trace có đi qua các dịch vụ liên quan không; span nào thể hiện thao tác nghiệp vụ; metric có tăng đúng một lần và có cardinality kiểm soát được không; log có liên kết với trace không; Collector có nhận và chuyển tiếp dữ liệu không; dữ liệu nhạy cảm có bị xuất ngoài ý muốn không. Nếu một câu trả lời chưa rõ, cần điều chỉnh điểm instrument hoặc cấu hình trước khi nhân rộng sang các dịch vụ khác.

## Những lựa chọn dễ gây lỗi

- **Cài agent, starter và tự khởi tạo SDK cùng lúc mà không xác định quyền sở hữu:** có thể tạo nhiều provider, nhiều exporter hoặc dữ liệu trùng. Chọn một cơ chế khởi tạo SDK chính; chỉ kết hợp khi hiểu rõ cách các thành phần chia sẻ API và SDK.
- **Cho rằng Actuator tự động có đầy đủ OTel:** Actuator/Micrometer cần registry hoặc bridge phù hợp; traces, metrics và logs có thể có các đường tích hợp khác nhau.
- **Chỉ dùng automatic instrumentation cho nghiệp vụ:** trace có thể cho biết lời gọi JDBC chậm nhưng không giải thích bước nghiệp vụ nào đang thực hiện. Bổ sung span có ý nghĩa ở ranh giới nghiệp vụ.
- **Tự instrument mọi hàm:** tạo quá nhiều span, tăng overhead và làm trace khó đọc. Chọn đơn vị công việc có ích khi chẩn đoán.
- **Đưa ID động vào metric labels hoặc tên span:** làm tăng cardinality và khiến dữ liệu khó tổng hợp.
- **Không kiểm tra propagation trong async:** context có thể mất khi chuyển thread hoặc qua message broker, khiến trace bị đứt.
- **Chỉ kiểm tra ứng dụng đã khởi động:** ứng dụng có thể chạy bình thường nhưng SDK không xuất dữ liệu, endpoint Collector sai hoặc backend không nhận tín hiệu. Hãy kiểm tra dữ liệu đầu cuối.

Không có một cách tích hợp duy nhất phù hợp cho mọi ứng dụng Java. Chọn nền tảng theo quyền kiểm soát runtime, độ bao phủ thư viện và khả năng vận hành; sau đó bổ sung instrumentation theo mục tiêu nghiệp vụ. Khi chuẩn hóa Resource, propagation, Semantic Conventions và OTLP qua Collector, các dịch vụ Java/Spring Boot có thể cung cấp traces, metrics và logs có ngữ cảnh thống nhất mà vẫn giữ được cách phát triển phù hợp với từng ứng dụng.
