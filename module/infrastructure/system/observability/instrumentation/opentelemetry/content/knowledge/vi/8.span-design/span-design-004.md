# INTERNAL, SERVER, CLIENT, PRODUCER và CONSUMER

Span là đơn vị ghi nhận một hoạt động trong trace. Nó có thời điểm bắt đầu và kết thúc, tên, loại hoạt động, context, attributes, events, links và trạng thái. Trong ứng dụng Java/Spring Boot, một request có thể đi qua nhiều lớp nội bộ, gọi dịch vụ HTTP khác, gửi message vào broker rồi được một consumer xử lý bất đồng bộ. Chọn đúng SpanKind giúp người đọc trace hiểu thành phần nào đang nhận request, gọi dịch vụ, xử lý nội bộ hay trao đổi message.

OpenTelemetry định nghĩa năm SpanKind: INTERNAL, SERVER, CLIENT, PRODUCER và CONSUMER. Kind mô tả vai trò của span tại ranh giới đang được quan sát. Nó không phải mức độ nghiêm trọng, không cho biết request thành công hay thất bại và cũng không thay thế quan hệ parent-child giữa các span.

## 1. SpanKind mô tả vai trò của hoạt động

Năm loại span được chọn theo hoạt động mà span đại diện:

| SpanKind | Vai trò | Ví dụ trong Java/Spring Boot |
|---|---|---|
| INTERNAL | Hoạt động nội bộ trong tiến trình, không đại diện cho request gửi/nhận qua ranh giới dịch vụ | Kiểm tra đơn hàng, tính giá, áp dụng quy tắc nghiệp vụ |
| SERVER | Tiếp nhận và xử lý request đến từ một client hoặc hệ thống khác | Spring MVC controller nhận HTTP request |
| CLIENT | Gửi request đến một dịch vụ hoặc tài nguyên từ xa | Gọi REST API, truy vấn database qua client được instrument |
| PRODUCER | Tạo hoặc gửi message đến hệ thống messaging | Publish event vào Kafka hoặc RabbitMQ |
| CONSUMER | Nhận hoặc xử lý message từ hệ thống messaging | Listener xử lý message trong Kafka hoặc RabbitMQ |

Có thể nhớ theo hướng của hoạt động:

- **SERVER:** request đi vào thành phần đang quan sát.
- **CLIENT:** request đi ra khỏi thành phần đang quan sát.
- **PRODUCER:** message được phát đi.
- **CONSUMER:** message được nhận hoặc xử lý.
- **INTERNAL:** công việc diễn ra bên trong tiến trình.

SpanKind thường được xác định khi tạo span bằng `SpanBuilder.setSpanKind(...)`. Nếu không chỉ định, span mặc định có kind INTERNAL.

## 2. Quan hệ giữa các span trong một request

Một trace thường có nhiều span liên kết bằng parent-child. Một server span có thể là điểm bắt đầu của request tại service; các internal span mô tả công việc bên trong; client span biểu diễn lời gọi sang service khác. Khi context được truyền đúng, server span ở service đích có thể tiếp tục trace đó.

~~~mermaid
flowchart TD
    A["API Gateway / Client"] --> B["SERVER: orders-service"]
    B --> C["INTERNAL: order.validate"]
    B --> D["CLIENT: inventory-service"]
    D --> E["SERVER: inventory-service"]
    E --> F["INTERNAL: stock.check"]
    B --> G["PRODUCER: orders topic"]
    G -. "trace context trong message" .-> H["CONSUMER: fulfillment-service"]
    H --> I["INTERNAL: fulfillment.process"]
~~~

Sơ đồ thể hiện vai trò của span trong một luồng xử lý. Đường nét đứt biểu diễn context được truyền qua message; quan hệ thực tế được thể hiện bằng parent context hoặc span links tùy cách consumer xử lý một message hay một batch.

Không phải mỗi phương thức Java đều cần một span. Nên tạo span tại ranh giới có ý nghĩa vận hành: request đến, lời gọi ra ngoài, thao tác nghiệp vụ đáng quan sát hoặc xử lý message. Nếu tạo span cho mọi getter, setter hoặc hàm nhỏ, trace sẽ nhiều chi tiết nhưng khó đọc và tốn tài nguyên.

## 3. INTERNAL: hoạt động bên trong tiến trình

INTERNAL đại diện cho một hoạt động nội bộ không phải request server/client và không phải thao tác producer/consumer messaging. Đây là kind mặc định của OpenTelemetry.

Trong Spring Boot, INTERNAL phù hợp với những thao tác nghiệp vụ có thời lượng hoặc rủi ro đáng quan sát, chẳng hạn:

- Kiểm tra điều kiện đặt hàng.
- Tính tổng tiền và áp dụng chiết khấu.
- Chạy một bước trong workflow.
- Chuyển đổi dữ liệu trước khi gọi dịch vụ khác.
- Thực hiện một tác vụ nền không đại diện cho việc gửi hoặc nhận message.

Ví dụ:

~~~java
Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateCustomer(order);
    validateItems(order);
    validatePaymentMethod(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

Span `order.validate` mô tả một bước nghiệp vụ. Các span con có thể được tạo bởi thư viện hoặc thao tác bên trong khi context của span đang active.

Nếu thao tác rất nhỏ và không cần điều tra độc lập, có thể chỉ ghi attributes hoặc events trên span cha thay vì tạo thêm span. Ví dụ, thêm `app.validation.result` hoặc một event cho mốc quan trọng.

## 4. SERVER: xử lý request đi vào

SERVER span mô tả phía nhận request. Với ứng dụng Spring Boot, đây thường là span bao quanh vòng đời xử lý HTTP request tại server. Instrumentation của Java Agent hoặc thư viện Spring có thể tự tạo span này.

SERVER span thường chứa thông tin giúp xác định:

- Phương thức HTTP và route template.
- Mã trạng thái trả về.
- Server address hoặc protocol nếu được hỗ trợ.
- Service nhận request và Resource tương ứng.
- Exception hoặc lỗi xảy ra trong quá trình xử lý.

Tên span nên ổn định và có cardinality thấp. Với HTTP, dùng method và route template như `POST /orders/{orderId}` thay vì URL đầy đủ chứa order ID, query string hoặc giá trị do người dùng nhập.

Ví dụ tạo server span thủ công khi không có instrumentation tự động:

~~~java
Span serverSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setParent(extractedContext)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    createOrder(request);
} catch (RuntimeException exception) {
    serverSpan.recordException(exception);
    serverSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    serverSpan.end();
}
~~~

`extractedContext` là context đã được trích xuất từ request headers bằng propagator. Nếu Java Agent hoặc Spring instrumentation đã tạo SERVER span, không tạo thêm một server span thủ công cho cùng request. Khi đó, hãy bổ sung INTERNAL span cho logic nghiệp vụ nếu cần.

SERVER span biểu diễn thời gian xử lý request tại phía nhận. Nó không nhất thiết bao gồm thời gian client chờ qua mọi lớp mạng, proxy hoặc gateway trước khi request đến ứng dụng.

## 5. CLIENT: gọi dịch vụ hoặc tài nguyên từ xa

CLIENT span mô tả hoạt động gửi request ra ngoài. Trong ứng dụng Java/Spring Boot, ví dụ thường gặp là:

- Gọi REST API bằng RestClient, WebClient hoặc HTTP client.
- Gọi gRPC service.
- Truy cập database qua driver/client.
- Gửi request đến một dịch vụ từ xa được instrument.

Ví dụ gọi một service inventory:

~~~java
Span clientSpan = tracer.spanBuilder("GET inventory")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();

try (Scope scope = clientSpan.makeCurrent()) {
    inventoryClient.getAvailability(productId);
} catch (RuntimeException exception) {
    clientSpan.recordException(exception);
    clientSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    clientSpan.end();
}
~~~

Khi client span được active, HTTP instrumentation có thể inject trace context vào outbound request headers. Service nhận request trích xuất context đó và tạo SERVER span tiếp nối trace.

CLIENT span nên ghi nhận thông tin về thao tác gọi từ góc nhìn caller. Các thuộc tính cụ thể phụ thuộc giao thức và semantic conventions, ví dụ method, server address, peer service hoặc database system. Tránh ghi toàn bộ URL, query, câu lệnh có dữ liệu nhạy cảm hoặc request body.

Không tự tạo CLIENT span nếu HTTP client hoặc Java Agent đã instrument lời gọi đó. Tạo span thủ công trùng với span tự động có thể làm trace xuất hiện hai lớp client span cho cùng một request.

## 6. PRODUCER: gửi message

PRODUCER span đại diện cho hoạt động tạo hoặc gửi message vào hệ thống messaging. Ví dụ, service orders publish sự kiện OrderCreated lên Kafka topic hoặc gửi message vào RabbitMQ queue.

Producer span thường có:

- Tên destination hoặc topic/queue theo convention.
- Operation liên quan đến gửi message.
- Message system như Kafka hoặc RabbitMQ.
- Thuộc tính về destination, message ID hoặc batch nếu phù hợp và được hỗ trợ.
- Context được inject vào message headers để consumer tiếp tục trace.

Ví dụ minh họa:

~~~java
Span producerSpan = tracer.spanBuilder("orders publish")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

try (Scope scope = producerSpan.makeCurrent()) {
    Map<String, String> headers = new HashMap<>();

    TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

    openTelemetry.getPropagators()
        .getTextMapPropagator()
        .inject(Context.current(), headers, setter);

    messageProducer.send("orders", payload, headers);
} catch (RuntimeException exception) {
    producerSpan.recordException(exception);
    producerSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    producerSpan.end();
}
~~~

Đoạn code minh họa việc tạo span và inject context vào carrier của message. Trong ứng dụng thực tế, dùng header API của broker và instrumentation tương ứng; không nhất thiết phải tự tạo producer span nếu Kafka/RabbitMQ instrumentation đã làm việc này.

Context propagation rất quan trọng với messaging. Nếu producer không inject context, consumer có thể tạo một trace mới và mất liên kết với request đã tạo message. Với hệ thống hỗ trợ header, W3C Trace Context thường mang traceparent và tracestate; propagator chịu trách nhiệm mã hóa và trích xuất các giá trị đó.

Producer span mô tả thao tác gửi ở phía producer. Nó không đại diện cho thời gian message nằm trong broker hoặc thời gian consumer xử lý message.

## 7. CONSUMER: nhận hoặc xử lý message

CONSUMER span mô tả hoạt động nhận hoặc xử lý message ở phía consumer. Trong Spring Boot, consumer có thể là Kafka listener, Rabbit listener hoặc thành phần nhận message từ một broker khác.

Consumer cần trích xuất context từ message headers trước khi tạo span. Ví dụ:

~~~java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };

Context messageContext = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), headers, getter);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(messageContext)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    processOrder(payload);
} catch (RuntimeException exception) {
    consumerSpan.recordException(exception);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    consumerSpan.end();
}
~~~

Trong ví dụ, `Context.root()` được dùng làm context nền để tránh vô tình kế thừa context còn sót lại trên thread xử lý message. Nếu framework hoặc instrumentation đã quản lý context đúng cách, hãy tuân theo cơ chế đó. Không dùng context của một request không liên quan làm parent cho consumer span.

### 7.1. Một message và một batch message

Khi xử lý một message, consumer span có thể dùng context đã trích xuất từ producer làm parent. Trace khi đó thể hiện producer và consumer trong cùng một trace, tùy chính sách propagation và sampling.

Khi một consumer xử lý một batch gồm nhiều message từ các trace khác nhau, chọn một producer làm parent có thể tạo quan hệ gây hiểu nhầm. Trong trường hợp này, có thể tạo consumer span không có parent và thêm links đến các producer span context của từng message:

~~~java
SpanBuilder builder = tracer.spanBuilder("orders process batch")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent();

for (Context messageContext : messageContexts) {
    SpanContext producerContext =
        Span.fromContext(messageContext).getSpanContext();

    if (producerContext.isValid()) {
        builder.addLink(producerContext);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(messages);
} finally {
    batchSpan.end();
}
~~~

Links biểu diễn mối liên hệ với nhiều span mà không ép chúng thành một cây parent-child duy nhất. Đây là cách hữu ích khi batch gom các message độc lập. Hãy kiểm tra semantic conventions và khả năng hiển thị links của backend đang dùng.

## 8. Chọn kind đúng theo ranh giới

Có thể dùng các câu hỏi sau để quyết định:

| Câu hỏi | Kind phù hợp |
|---|---|
| Hoạt động này có phải xử lý request đến ứng dụng không? | SERVER |
| Hoạt động này có phải gửi request đến hệ thống từ xa không? | CLIENT |
| Hoạt động này có phải gửi message đến broker không? | PRODUCER |
| Hoạt động này có phải nhận hoặc xử lý message không? | CONSUMER |
| Đây là công việc nội bộ trong tiến trình? | INTERNAL |

Một số trường hợp cần phân biệt:

- Gọi database qua JDBC là CLIENT span nếu span mô tả thao tác client gửi truy vấn đến database.
- Xử lý nghiệp vụ sau khi lấy dữ liệu là INTERNAL span.
- HTTP controller nhận request là SERVER span.
- Gửi event lên Kafka là PRODUCER span.
- Listener xử lý event là CONSUMER span.
- Hàm kiểm tra dữ liệu bên trong listener có thể là INTERNAL span con của CONSUMER span.

Không chọn kind chỉ dựa trên tên class hoặc framework. Hãy xem hoạt động đang quan sát và ranh giới mà nó đại diện.

## 9. Span name, attributes, events và status

SpanKind chỉ nói lên vai trò của span. Để trace hữu ích, cần thiết kế cả tên span, attributes, events và status.

### 9.1. Đặt tên span ổn định

Tên span nên ngắn, mô tả thao tác và tránh giá trị thay đổi theo từng request.

| Không nên | Nên dùng |
|---|---|
| `POST /orders/928381` | `POST /orders/{orderId}` |
| `GET https://inventory.internal/items/sku-123?user=...` | `GET inventory item` hoặc tên theo convention của HTTP instrumentation |
| `process-message-7d91...` | `orders process` |
| `validate-order-928381` | `order.validate` |

Tên span có cardinality cao khiến việc nhóm và so sánh trace khó hơn. Dùng route template, tên operation và destination ổn định theo semantic conventions.

### 9.2. Chọn attributes có ích

Ưu tiên semantic conventions đã được định nghĩa cho HTTP, RPC, database và messaging. Thuộc tính riêng nên có namespace rõ ràng và ý nghĩa nhất quán.

Ví dụ:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
http.response.status_code = 201
messaging.system = "kafka"
messaging.destination.name = "orders"
app.order.type = "express"
~~~

Không đưa access token, cookie, password, payload đầy đủ, email hoặc user ID vào attributes nếu không có nhu cầu và chính sách bảo vệ rõ ràng. Tránh dùng ID duy nhất làm metric dimension; trong trace, chỉ giữ định danh khi có lý do chẩn đoán và đã đánh giá quyền riêng tư.

### 9.3. Events và exception

Event phù hợp để ghi một mốc đáng chú ý trong vòng đời span, ví dụ exception hoặc bước xử lý quan trọng. Không tạo event cho từng vòng lặp nhỏ nếu điều đó làm trace phình to.

Khi có exception, có thể ghi exception vào span và đặt status ERROR:

~~~java
try {
    performOperation();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
}
~~~

Không nên đưa dữ liệu nhạy cảm vào exception message hoặc status description. Với hoạt động thành công, status mặc định UNSET thường đã đủ; chỉ đặt OK khi có lý do rõ ràng theo chính sách instrumentation.

## 10. Context propagation và thread boundary

SpanKind không tự truyền trace context. Context propagation đảm bảo span ở service hoặc consumer tiếp tục đúng trace.

Với HTTP, client instrumentation inject context vào request headers; server instrumentation extract context từ headers. Với messaging, producer inject context vào message headers và consumer extract trước khi xử lý.

Trong Java, context cũng cần được giữ khi công việc chuyển sang executor, scheduler hoặc reactive pipeline. Nếu một callback chạy trên thread khác mà context không được truyền, span con có thể trở thành root span hoặc gắn nhầm parent.

Java Agent và các thư viện instrumentation thường hỗ trợ propagation cho framework phổ biến. Với executor hoặc thư viện tự xây dựng, cần xác minh context propagation hoặc dùng cơ chế context-aware wrapper phù hợp.

Không tự truyền trace ID bằng một biến toàn cục hay ThreadLocal tự quản lý khi OpenTelemetry Context đã cung cấp cơ chế chuẩn. Tự xây dựng propagation dễ gây rò rỉ context giữa request và lỗi khi tái sử dụng thread.

## 11. Tránh span trùng và trace quá chi tiết

Một ứng dụng Spring Boot có thể dùng Java Agent để tự động instrument HTTP server, HTTP client, JDBC và messaging. Khi bổ sung manual instrumentation, cần xác định span nào đã được tạo tự động.

Các nguyên tắc thực tế:

1. Dùng auto instrumentation cho ranh giới framework và thư viện được hỗ trợ.
2. Tạo manual INTERNAL span cho các bước nghiệp vụ quan trọng chưa được instrument.
3. Không tạo manual SERVER hoặc CLIENT span trùng với span tự động của cùng request.
4. Dùng PRODUCER/CONSUMER cho thao tác messaging nếu instrumentation chưa bao phủ.
5. Giữ span name ổn định và tránh span cho hàm quá nhỏ.
6. Đảm bảo mỗi span được kết thúc đúng một lần, kể cả khi có exception.

Nếu trace có hai CLIENT span giống nhau cho một HTTP request, kiểm tra Java Agent, starter và code thủ công có cùng instrument request đó không. Nếu span không có parent như mong đợi, kiểm tra context propagation và thời điểm gọi `makeCurrent()`.

## 12. Ví dụ trace xuyên dịch vụ

Giả sử khách hàng gửi request tạo đơn hàng:

1. `orders-service` nhận HTTP request và tạo SERVER span.
2. Service tạo INTERNAL span `order.validate` để kiểm tra dữ liệu.
3. Service gọi `inventory-service`; CLIENT span được tạo ở phía orders.
4. `inventory-service` nhận request và tạo SERVER span có context nối với CLIENT span.
5. `orders-service` publish `OrderCreated` lên Kafka bằng PRODUCER span.
6. `fulfillment-service` nhận message, extract context và tạo CONSUMER span.
7. Consumer tạo INTERNAL span `fulfillment.reserve` để thực hiện nghiệp vụ.

Trace cho thấy đường đi đồng bộ qua HTTP và đường đi bất đồng bộ qua messaging. Khoảng thời gian broker giữ message có thể được quan sát bằng timestamp của producer và consumer hoặc telemetry riêng của broker; không nên kéo dài producer span cho toàn bộ thời gian chờ message được xử lý.

## 13. Checklist thiết kế SpanKind

- [ ] Mỗi span được chọn kind theo vai trò thực tế của hoạt động.
- [ ] Request đến ứng dụng dùng SERVER span.
- [ ] Request đi ra hệ thống từ xa dùng CLIENT span.
- [ ] Hoạt động nghiệp vụ nội bộ dùng INTERNAL span khi cần quan sát độc lập.
- [ ] Gửi message dùng PRODUCER span.
- [ ] Nhận hoặc xử lý message dùng CONSUMER span.
- [ ] Một batch gồm nhiều message dùng links khi không có một parent duy nhất phù hợp.
- [ ] Span name ổn định, không chứa ID hoặc URL động không cần thiết.
- [ ] Attributes ưu tiên semantic conventions và không chứa secret.
- [ ] Exception được ghi nhận và status lỗi được đặt phù hợp.
- [ ] Context được inject/extract qua HTTP, messaging và thread boundary.
- [ ] Không tạo span thủ công trùng với auto instrumentation.
- [ ] Span được kết thúc đúng một lần trong mọi nhánh xử lý.

## 14. Kết luận

Năm SpanKind mô tả năm vai trò chính của hoạt động trong trace: INTERNAL cho công việc nội bộ, SERVER cho request đến, CLIENT cho request đi ra, PRODUCER cho gửi message và CONSUMER cho nhận hoặc xử lý message. Chọn đúng kind giúp người đọc trace hiểu ranh giới hoạt động và diễn giải quan hệ giữa các service.

Trong ứng dụng Java/Spring Boot, nên kết hợp auto instrumentation cho HTTP, database và messaging với manual INTERNAL span cho nghiệp vụ quan trọng. Context propagation phải được duy trì qua request, message và thread boundary; span name và attributes cần ổn định, có ý nghĩa và được kiểm soát. Khi các nguyên tắc này được áp dụng nhất quán, trace sẽ phản ánh rõ luồng yêu cầu xuyên dịch vụ và hỗ trợ chẩn đoán hiệu quả.
