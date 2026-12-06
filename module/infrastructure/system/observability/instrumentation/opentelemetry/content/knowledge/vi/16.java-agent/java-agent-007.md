# HTTP, JDBC, messaging và các điểm được đo tự động

OpenTelemetry Java agent có thể tự tạo spans cho nhiều thư viện và framework phổ biến mà không cần sửa từng lời gọi trong mã nguồn. Với ứng dụng Java/Spring Boot, các điểm thường được instrument gồm HTTP server, HTTP client, JDBC và messaging. Nhờ vậy, một request có thể được theo dõi từ lúc đi vào ứng dụng, qua các lời gọi dịch vụ và truy vấn database, đến lúc gửi hoặc nhận message.

Java agent thực hiện instrumentation lúc JVM khởi động bằng cách biến đổi bytecode của các thư viện được hỗ trợ. Agent tạo và cấu hình OpenTelemetry SDK, quản lý context propagation, thu thập attributes theo Semantic Conventions và xuất telemetry qua exporter. Cách này giúp có trace kỹ thuật nhanh, nhưng phạm vi tự động phụ thuộc phiên bản agent, thư viện, framework và cách ứng dụng gọi API. Các bước nghiệp vụ riêng vẫn có thể cần span thủ công.

## 1. Java agent hoạt động như thế nào?

Java agent được nạp vào JVM bằng tùy chọn `-javaagent`. Agent cài các instrumentation modules để can thiệp vào những điểm gọi của thư viện đã hỗ trợ, ví dụ servlet request, HTTP client execution, JDBC statement hoặc message producer/consumer.

```mermaid
flowchart TD
    A[JVM khởi động] --> B[Nạp opentelemetry-javaagent.jar]
    B --> C[Agent cấu hình SDK và instrumentation]
    C --> D[Ứng dụng Spring Boot chạy]
    D --> E[HTTP server/client]
    D --> F[JDBC]
    D --> G[Messaging client]
    E --> H[Spans và context propagation]
    F --> H
    G --> H
    H --> I[OTLP exporter]
    I --> J[OpenTelemetry Collector]
```

Agent có thể tạo span mà không yêu cầu ứng dụng gọi `tracer.spanBuilder(...)` cho từng HTTP request hoặc SQL statement. Tuy nhiên, agent chỉ quan sát được những thư viện và đường thực thi có instrumentation tương thích. Một thư viện tự viết, giao thức nội bộ hoặc API chưa được hỗ trợ có thể không tạo span tự động.

Java agent không phải Collector. Agent chạy cùng tiến trình ứng dụng, tạo và xuất telemetry. Collector là dịch vụ riêng nhận telemetry từ nhiều ứng dụng, xử lý và định tuyến đến backend.

## 2. Cài Java agent cho Spring Boot

Tải artifact `opentelemetry-javaagent.jar` từ bản phát hành phù hợp, sau đó gắn agent vào lệnh chạy JVM. Ví dụ:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar checkout-service.jar
```

Có thể cấu hình bằng biến môi trường thay cho system properties:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Trong triển khai container, cần bảo đảm file agent tồn tại trong image và đường dẫn `-javaagent` đúng với vị trí thực tế. Agent phải được nạp khi JVM khởi động; thêm cấu hình sau khi ứng dụng đã chạy không tự gắn agent vào tiến trình hiện tại.

Một số lưu ý khi triển khai:

- Chọn phiên bản Java agent tương thích với phiên bản Java, Spring Boot và các thư viện trong ứng dụng.
- Dùng cùng một phiên bản agent giữa các instance trong cùng đợt triển khai nếu muốn hành vi instrumentation nhất quán.
- Đặt `service.name` ổn định để phân biệt dịch vụ; dùng `service.version` và `deployment.environment.name` làm Resource attributes khi cần.
- Cấu hình endpoint, giao thức, TLS và xác thực theo môi trường.
- Kiểm tra log khởi động để biết agent đã được nạp và exporter có cấu hình hợp lệ.

## 3. HTTP server: đo request đi vào ứng dụng

Với Spring MVC hoặc Spring WebFlux và các server framework được hỗ trợ, Java agent có thể tạo server span khi request HTTP đi vào ứng dụng. Span này thường bao trùm thời gian xử lý request ở phía server.

Một server span có thể ghi nhận:

- HTTP method như `GET`, `POST` hoặc `DELETE`.
- Route template, ví dụ `/orders/{orderId}`.
- HTTP response status code.
- Thông tin server hoặc scheme theo Semantic Conventions.
- Trace context được extract từ header inbound nếu header hợp lệ và propagator được bật.

Các thuộc tính HTTP hiện hành thường dùng tên như `http.request.method`, `http.response.status_code`, `http.route`, `server.address` và `url.scheme`. Tên và tập thuộc tính cụ thể có thể phụ thuộc phiên bản semantic conventions và instrumentation module.

### Route template và URL thực tế

Ưu tiên route template như `/orders/{orderId}` thay vì đường dẫn chứa ID thật như `/orders/8f91...`. Route template giúp nhóm trace theo endpoint và tránh cardinality không cần thiết. URL đầy đủ hoặc query string có thể chứa token, email, mã giao dịch hoặc dữ liệu người dùng; không bật capture rộng nếu chưa có chính sách lọc.

Agent không thể tự hiểu mọi quy tắc nghiệp vụ trong controller. Nếu cần ghi nhận loại đơn hàng, giai đoạn xử lý hoặc kết quả quyết định nghiệp vụ, hãy bổ sung span nghiệp vụ ở tầng phù hợp thay vì kỳ vọng HTTP instrumentation tự suy ra.

## 4. HTTP client: đo lời gọi dịch vụ đi ra

Khi ứng dụng gọi một dịch vụ khác bằng HTTP client được hỗ trợ, agent có thể tạo client span quanh lời gọi outbound. Những thư viện thường gặp trong hệ sinh thái Java gồm các triển khai HTTP client của JDK, Apache HttpClient, OkHttp hoặc các tích hợp Spring được hỗ trợ ở phiên bản agent tương ứng.

Client span giúp tách thời gian ứng dụng xử lý nội bộ khỏi thời gian chờ dịch vụ downstream. Ví dụ, server span `POST /orders` có thể chứa client span `POST` đến `payment-api`. Nếu client span chiếm gần toàn bộ thời gian server span, cần điều tra dependency thanh toán hoặc đường mạng.

Khi context propagation hoạt động:

1. Server span của request hiện tại được đặt trong Context.
2. HTTP client instrumentation tạo client span làm span con.
3. Propagator inject `traceparent` và các header được cấu hình vào request outbound.
4. Dịch vụ nhận extract context và tạo server span tiếp nối cùng trace.

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as checkout-api
    participant B as payment-api
    U->>A: POST /orders
    Note over A: Server span A1
    A->>B: POST /payments + traceparent(parent=A2)
    Note over A: Client span A2
    Note over B: Extract A2, tạo server span B1
    B-->>A: Payment response
    A-->>U: Order response
```

Nếu HTTP client hoặc wrapper nội bộ không được agent hỗ trợ, lời gọi có thể không tạo client span hoặc không tự inject context. Khi đó, kiểm tra thư viện thực tế và cân nhắc instrumentation thủ công ở adapter outbound.

## 5. JDBC: đo thao tác database

Java agent có thể instrument JDBC để tạo client spans quanh các thao tác database được hỗ trợ. Span thường phản ánh thời gian thực thi statement hoặc operation ở phía client, giúp phát hiện truy vấn chậm và xác định dịch vụ gọi database.

Các thông tin có thể xuất hiện theo phiên bản instrumentation và semantic conventions gồm:

- Hệ quản trị database, ví dụ PostgreSQL hoặc MySQL.
- Namespace/database được truy cập.
- Tên operation như `SELECT`, `INSERT`, `UPDATE`.
- Địa chỉ server hoặc cổng nếu có thể xác định.
- Nội dung truy vấn khi instrumentation được cấu hình để thu thập và chính sách dữ liệu cho phép.

Các thuộc tính chuẩn hiện hành có thể gồm `db.system.name`, `db.namespace`, `db.operation.name`, `server.address` và `server.port`. Tên cụ thể thay đổi theo phiên bản semantic conventions; không tự giả định mọi phiên bản agent phát cùng một tập trường.

### SQL text và dữ liệu nhạy cảm

SQL text có thể giúp nhận diện truy vấn chậm, nhưng query hoặc bind parameters có thể chứa email, số tài khoản, dữ liệu cá nhân hay thông tin nghiệp vụ. Không bật capture nội dung truy vấn rộng trên production nếu chưa xác định rõ trường nào được phép ghi và cách làm sạch.

Ưu tiên ghi operation, database system và thông tin định danh database cần thiết. Nếu cần SQL text, kiểm tra cấu hình instrumentation của phiên bản đang dùng, dùng statement sanitization khi được hỗ trợ và xác minh rằng bind values không bị ghi. Không log connection string hoặc credential.

JDBC span không phải thời gian transaction nghiệp vụ đầy đủ. Một transaction có thể gồm nhiều statement, thời gian chờ connection pool, xử lý ở ứng dụng và commit/rollback. Nếu cần đo toàn bộ transaction, bổ sung span nghiệp vụ hoặc span cho ranh giới transaction phù hợp.

## 6. Messaging: producer và consumer spans

Trong kiến trúc bất đồng bộ, một dịch vụ có thể gửi message vào Kafka, JMS hoặc broker khác; một worker nhận message và xử lý sau đó. Java agent có thể instrument một số client libraries để tạo spans cho thao tác publish/send và receive/process. Phạm vi hỗ trợ phụ thuộc thư viện, phiên bản và module instrumentation của agent.

Các khái niệm thường gặp:

- **Producer span**: mô tả thao tác gửi message đến destination.
- **Consumer span**: mô tả thao tác nhận hoặc xử lý message.
- **Messaging context propagation**: trace context được inject vào message headers/properties và extract ở consumer.
- **Batch processing**: một lần xử lý có thể nhận nhiều message thuộc nhiều trace khác nhau; quan hệ có thể cần span links thay vì một parent duy nhất.

Semantic Conventions của messaging có thể mô tả hệ thống, destination, operation và message metadata, ví dụ các trường `messaging.system`, `messaging.destination.name` và `messaging.operation.type`. Tập thuộc tính chính xác phụ thuộc phiên bản conventions và loại broker.

```mermaid
sequenceDiagram
    participant A as order-api
    participant K as Kafka
    participant W as fulfillment-worker
    A->>K: Publish OrderCreated + trace context
    Note over A: Producer span
    K->>W: Deliver message
    Note over W: Extract context, tạo consumer/process span
    W->>W: Reserve inventory
```

Không phải mọi broker hoặc connector đều truyền context giống nhau. Kiểm tra message headers thực tế và instrumentation producer/consumer. Nếu consumer xử lý theo batch, xác định quan hệ trace phù hợp cho từng message và cách instrumentation biểu diễn links hoặc parent context.

## 7. Một trace xuyên HTTP, JDBC và messaging

Một luồng đặt hàng có thể được thể hiện thành các span kỹ thuật liên kết:

| Span | Loại thao tác | Điểm đo |
|---|---|---|
| `POST /orders` | HTTP server | Request vào checkout API |
| `SELECT` hoặc database operation | JDBC client | Đọc dữ liệu đơn hàng hoặc tồn kho |
| `POST` đến payment API | HTTP client | Gọi dịch vụ thanh toán |
| `INSERT` hoặc database operation | JDBC client | Lưu kết quả xử lý |
| Publish message | Messaging producer | Phát `OrderCreated` |
| Process message | Messaging consumer | Worker nhận và xử lý sự kiện |

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[JDBC client span]
    A --> C[HTTP client span: payment-api]
    A --> D[JDBC client span: persist order]
    A --> E[Messaging producer span]
    E -. trace context .-> F[Messaging consumer span]
    F --> G[JDBC client span: reserve inventory]
```

Đồ thị thực tế phụ thuộc vào cách gửi message và semantic conventions. Tác vụ consumer chạy sau khi request ban đầu đã kết thúc có thể phù hợp hơn với một trace liên kết bằng span link hoặc messaging context theo mô hình async, thay vì kéo dài request span đến khi worker hoàn tất.

## 8. Cấu hình bật/tắt instrumentation

Java agent có các thuộc tính cấu hình để bật hoặc tắt từng instrumentation module. Điều này hữu ích khi một thư viện không tương thích, span bị trùng hoặc cần giới hạn dữ liệu.

Ví dụ tắt JDBC instrumentation:

```bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
```

Hoặc dùng system property:

```bash
-Dotel.instrumentation.jdbc.enabled=false
```

Tên module cấu hình phụ thuộc instrumentation đang dùng; hãy tra danh sách cấu hình của đúng phiên bản Java agent. Có thể tắt mặc định toàn bộ instrumentation rồi bật riêng từng module, nhưng cách này cần quản lý cẩn thận vì dễ bỏ sót một điểm đo cần thiết.

Không nên tắt instrumentation chỉ vì thấy nhiều span. Trước tiên xem span nào trùng, có thuộc cùng ranh giới thao tác không, có phải một span client/server hợp lệ hay không và liệu trace có đang ghi nhận đúng hành vi mong muốn.

## 9. Phối hợp Java agent với span thủ công

Auto instrumentation rất tốt ở ranh giới kỹ thuật: HTTP, JDBC, messaging. Nó không tự biết ý nghĩa nghiệp vụ như “kiểm tra hạn mức”, “áp dụng coupon” hoặc “chọn kho”. Có thể bổ sung span thủ công ở các bước nghiệp vụ có thời lượng hoặc kết quả cần điều tra.

Ví dụ:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("orders.validate_credit_limit")
        .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateCreditLimit(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Khi span thủ công là current, các HTTP/JDBC spans được agent tạo bên trong có thể trở thành span con. Cách phối hợp này tạo trace có cả góc nhìn nghiệp vụ lẫn kỹ thuật.

Tránh tạo span thủ công bao quanh đúng một HTTP hoặc JDBC operation đã được agent instrument nếu span mới không bổ sung ngữ nghĩa. Điều đó có thể làm trace lặp tầng và khó xác định thời gian thực sự của thao tác. Nếu muốn thêm nghiệp vụ, đặt span ở ranh giới nghiệp vụ rõ ràng.

## 10. Attributes, cardinality và dữ liệu nhạy cảm

Auto instrumentation có thể thu thập URL, route, database metadata, destination hoặc một phần statement tùy cấu hình. Trước khi đưa agent vào production, cần kiểm tra dữ liệu thực tế được phát ra.

- Ưu tiên route template thay vì raw path chứa ID động.
- Không capture query string hoặc HTTP headers tùy tiện; chúng có thể chứa token và thông tin cá nhân.
- Không ghi SQL bind parameters, password hoặc connection string.
- Dùng các thuộc tính có tập giá trị hợp lý cho metrics; tránh ID giao dịch và message ID làm metric dimensions.
- Kiểm soát message destination và operation name để tránh giá trị động ngoài dự kiến.
- Dùng Resource attributes ổn định như `service.name` và `service.version` để nhận diện nguồn phát.

Collector có thể lọc hoặc biến đổi telemetry, nhưng dữ liệu nhạy cảm đã rời ứng dụng trước khi đến Collector. Cần cấu hình capture tối thiểu ngay tại agent và xác minh output ở môi trường thử nghiệm trước khi triển khai rộng.

## 11. Những gì auto instrumentation không bảo đảm

Java agent không thể tự động đo mọi thứ trong ứng dụng. Các giới hạn thường gặp:

- Chỉ hỗ trợ một tập thư viện/framework và phiên bản nhất định.
- Wrapper, proxy hoặc client tùy chỉnh có thể che khuất điểm gọi mà instrumentation mong đợi.
- Tác vụ async tự xây dựng có thể không truyền Context nếu không có integration tương thích.
- Logic nghiệp vụ không được tự suy ra từ tên method hoặc dữ liệu request.
- Một số attributes có thể bị bỏ qua để giảm chi phí hoặc vì không có dữ liệu tại điểm instrument.
- Sampling có thể loại span khỏi dữ liệu xuất; không thấy span ở backend không nhất thiết có nghĩa agent không instrument.
- Exporter/Collector có thể lỗi dù span đã được tạo trong ứng dụng.

Vì vậy, cần phân biệt ba bước: instrumentation tạo span, sampler quyết định ghi nhận, và exporter chuyển dữ liệu ra ngoài. Chẩn đoán theo từng bước sẽ nhanh hơn việc chỉ nhìn backend rồi kết luận agent không hoạt động.

## 12. Kiểm tra sau khi bật agent

Một quy trình xác minh thực tế:

1. Xác nhận JVM khởi động với đúng `-javaagent` và không có lỗi nạp agent.
2. Xác nhận Resource có `service.name` đúng với dịch vụ.
3. Gửi một request HTTP vào Spring Boot và kiểm tra server span.
4. Thực hiện một HTTP outbound call và kiểm tra client span cùng trace context.
5. Thực hiện truy vấn JDBC và kiểm tra database span, attributes và nội dung query có đúng chính sách.
6. Publish và consume một message qua broker được hỗ trợ; kiểm tra producer/consumer spans và headers propagation.
7. Kiểm tra span name, kind, parent, attributes, status và timestamp.
8. Kiểm tra exporter gửi OTLP đến Collector; đối chiếu log/metrics của Collector nếu dữ liệu không đến backend.
9. Lặp lại khi sampler giảm tỷ lệ để xác nhận cách diễn giải trace bị thiếu.

Không chỉ kiểm tra một trace thành công. Cần kiểm tra cả request lỗi, timeout, retry, consumer xử lý trễ và message batch nếu đó là các tình huống quan trọng của dịch vụ.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có span nào | Agent không được nạp, SDK/exporter chưa cấu hình hoặc sampler loại dữ liệu | Kiểm tra JVM args, agent startup log, sampler và exporter |
| Có HTTP server span nhưng thiếu client span | HTTP client không được hỗ trợ hoặc lời gọi đi qua wrapper tùy chỉnh | Xác định implementation client và phiên bản instrumentation |
| Trace bị tách ở HTTP downstream | Header không được inject/extract hoặc proxy làm mất `traceparent` | Kiểm tra headers tại từng hop và propagator |
| JDBC span có nhưng không thấy database name | Driver hoặc metadata không cung cấp thông tin, hay phiên bản convention khác | Kiểm tra driver, agent version và attributes thực tế |
| SQL text chứa dữ liệu nhạy cảm | Query capture đang bật hoặc sanitization chưa đủ | Tắt/giới hạn capture, làm sạch tại nguồn và kiểm tra output |
| Không có messaging spans | Broker client hoặc phiên bản chưa được hỗ trợ | Kiểm tra danh sách instrumentation, producer/consumer library và config enablement |
| Messaging trace không nối được | Message headers không mang context hoặc consumer không extract | Kiểm tra `traceparent` trong message properties/headers |
| Có span trùng lặp | Agent và instrumentation thủ công cùng đo một ranh giới | Xác định ownership từng span và loại bỏ phần trùng |
| Agent tạo quá nhiều dữ liệu | Bật instrumentation không cần thiết, attributes/cardinality cao hoặc sampling quá rộng | Xem lại module, capture settings và sampler |
| Agent hoạt động nhưng backend không có dữ liệu | Exporter, endpoint, TLS, Collector hoặc backend lỗi | Kiểm tra pipeline theo thứ tự SDK → exporter → Collector → backend |

## Checklist triển khai

- [ ] Java agent được nạp qua `-javaagent` trước khi Spring Boot khởi động.
- [ ] Phiên bản agent tương thích với Java, Spring Boot và các thư viện được dùng.
- [ ] `service.name`, endpoint OTLP, protocol và Resource attributes được cấu hình rõ.
- [ ] HTTP server/client spans và context propagation hoạt động đúng.
- [ ] JDBC spans ghi đúng database operation và không làm lộ query parameters.
- [ ] Messaging producer/consumer spans nối context qua message headers.
- [ ] Instrumentation module được bật/tắt có chủ đích theo phiên bản agent.
- [ ] Span thủ công bổ sung ngữ nghĩa nghiệp vụ và không trùng span tự động.
- [ ] URL, header, SQL và message metadata được kiểm tra về dữ liệu nhạy cảm/cardinality.
- [ ] Đã kiểm tra cả request thành công, lỗi, timeout, retry và xử lý bất đồng bộ.
- [ ] Đã phân biệt lỗi instrumentation, sampling và export khi troubleshooting.

Java agent giúp ứng dụng Spring Boot có ngay các span kỹ thuật tại những ranh giới phổ biến: HTTP server/client, JDBC và messaging. Các span này cung cấp bức tranh về request, dependency và luồng message; context propagation nối chúng thành trace xuyên dịch vụ. Kết hợp auto instrumentation với span nghiệp vụ có chọn lọc, cấu hình capture an toàn và xác minh theo đúng phiên bản agent sẽ tạo ra telemetry đủ chi tiết để chẩn đoán mà vẫn kiểm soát được chi phí và dữ liệu phát ra.
