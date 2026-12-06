# Thiết kế quan hệ trace cho thông điệp và xử lý theo lô

Một request HTTP có thể kết thúc trước khi công việc của nó được xử lý xong. Ứng dụng có thể publish message vào broker, consumer xử lý message sau vài giây hoặc vài giờ, và một consumer khác có thể gom nhiều message thành một batch. Nếu chỉ tạo span cho HTTP request mà không truyền trace context qua message, trace sẽ bị đứt tại ranh giới messaging. Nếu một batch gồm nhiều message nhưng consumer chọn ngẫu nhiên một message làm parent, quan hệ nhân quả của các message còn lại sẽ bị mất.

Bài thực hành này xây dựng mô hình tracing cho luồng đặt hàng bất đồng bộ: API nhận request, publish các message, worker nhận một message hoặc một batch, xử lý từng phần tử và acknowledge kết quả. Ta sẽ inject/extract W3C Trace Context trong message headers, dùng remote parent cho xử lý một message, dùng span links cho batch có nhiều nguồn, và kiểm thử các quan hệ bằng OpenTelemetry Java SDK.

Mục tiêu là thiết kế trace phản ánh đúng quan hệ nhân quả. Parent-child phù hợp khi một operation có một parent rõ ràng; links phù hợp khi một operation phụ thuộc vào nhiều span khác nhau hoặc không nên kéo dài một trace qua khoảng chờ của message.

## Kịch bản thực hành

Ta xây dựng luồng:

1. order-api nhận POST /orders.
2. API tạo một span PRODUCER cho thao tác publish order.created.
3. Producer inject trace context vào headers của message trước khi gửi broker.
4. order-worker nhận message.
5. Nếu xử lý từng message, consumer extract context và tạo span CONSUMER có remote parent là producer span.
6. Nếu broker giao một batch gồm nhiều message, consumer tạo một batch span CONSUMER không có parent đơn nhất và thêm link đến producer SpanContext của từng message.
7. Các thao tác xử lý từng phần tử có thể là child spans của batch span.
8. Consumer ghi nhận kết quả, acknowledge hoặc retry theo semantics của broker.

~~~mermaid
flowchart TD
    A["HTTP POST /orders"] --> B["SERVER span"]
    B --> C["PRODUCER span: publish"]
    C --> D["Broker message headers"]
    D --> E["Single-message consumer"]
    D --> F["Batch consumer"]
    E --> G["CONSUMER span with remote parent"]
    F --> H["Batch CONSUMER span"]
    D -. "producer SpanContext" .-> H
    H --> I["Per-message processing spans"]
    G --> J["Acknowledge / retry"]
    I --> J
~~~

Trong ví dụ, broker có thể là Kafka, RabbitMQ hoặc message system khác. Phần code dùng Map<String, String> làm carrier để tập trung vào propagation; khi triển khai thật, thay carrier này bằng message headers/metadata của broker và giữ nguyên nguyên tắc inject/extract.

## Chuẩn bị project Java

Ví dụ sử dụng OpenTelemetry API/SDK và InMemorySpanExporter để quan sát spans trong test. Quản lý tất cả artifact OpenTelemetry bằng cùng một BOM và chọn version tương thích với JDK/Spring Boot của dự án.

Dependency minh họa cho Maven:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>1.x.y</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk-testing</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

1.x.y là placeholder, cần thay bằng version đã chọn. Nếu ứng dụng đã dùng Java Agent hoặc Spring Boot starter sở hữu OpenTelemetry SDK, không tự tạo một SDK/provider thứ hai trong production. Test harness có thể tạo SDK riêng để kiểm tra manual instrumentation, còn kiểm thử agent thật cần chạy JVM riêng và thu OTLP ở test receiver.

Trong Spring Boot, inject OpenTelemetry hoặc Tracer qua cấu hình ứng dụng. Không tạo OpenTelemetrySdk mới trong mỗi request. SDK/provider là thành phần dùng chung trong vòng đời JVM.

## Mô hình message và carrier

Định nghĩa một message tối giản. Ví dụ dùng Java record (Java 16+); với JDK cũ hơn, thay record bằng DTO có constructor và accessor tương ứng:

~~~java
record AppMessage(
    String id,
    String type,
    byte[] payload,
    Map<String, String> headers
) {}
~~~

id là định danh message do broker hoặc producer cấp. Không đưa payload hoặc credential vào trace context. Headers chứa các trường propagation cần thiết, thường gồm traceparent và có thể có tracestate; baggage chỉ được chuyển nếu ứng dụng có allowlist rõ ràng.

Tạo getter/setter cho carrier Map:

~~~java
static final TextMapSetter<Map<String, String>> HEADER_SETTER =
    (carrier, key, value) -> carrier.put(key, value);

static final TextMapGetter<Map<String, String>> HEADER_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    };
~~~

Lấy propagator đã cấu hình trong SDK:

~~~java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();
~~~

Trong production, cấu hình W3C Trace Context phù hợp với các service tham gia. Không tự copy toàn bộ HTTP headers vào message. Chỉ inject propagation fields được phép; không chuyển Authorization, cookie, session token hoặc headers nội bộ không liên quan.

### Ánh xạ carrier vào Spring Kafka

Với Kafka, carrier thực tế là org.apache.kafka.common.header.Headers. Setter thêm giá trị UTF-8 vào header; getter đọc header cuối cùng của key. W3C traceparent và tracestate là các key đơn trong message:

~~~java
static final TextMapSetter<Headers> KAFKA_SETTER =
    (headers, key, value) ->
        headers.add(key, value.getBytes(StandardCharsets.UTF_8));

static final TextMapGetter<Headers> KAFKA_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Headers headers) {
            List<String> keys = new ArrayList<>();
            headers.forEach(header -> keys.add(header.key()));
            return keys;
        }

        @Override
        public String get(Headers headers, String key) {
            Header header = headers.lastHeader(key);
            return header == null
                ? null
                : new String(header.value(), StandardCharsets.UTF_8);
        }
    };
~~~

Producer inject vào headers của ProducerRecord trước khi gửi:

~~~java
ProducerRecord<String, byte[]> record =
    new ProducerRecord<>("orders", orderId, payload);

propagator.inject(Context.current(), record.headers(), KAFKA_SETTER);
kafkaTemplate.send(record);
~~~

Trong code production, đặt đoạn inject bên trong producer span đã được makeCurrent. Nếu send trả về CompletableFuture hoặc callback, kết thúc producer span khi kết quả send hoàn tất, không phải ngay sau dòng gửi.

Listener xử lý một record có thể extract trực tiếp:

~~~java
@KafkaListener(topics = "orders", groupId = "orders-worker-single")
void onOne(ConsumerRecord<String, byte[]> record) {
    Context extracted = propagator.extract(
        Context.root(), record.headers(), KAFKA_GETTER
    );
    processOneWithContext(extracted, record.value());
}
~~~

Với batch listener, cấu hình listener container factory bằng setBatchListener(true), sau đó nhận List<ConsumerRecord<String, byte[]>>. Extract context của từng record và chuyển các SpanContext hợp lệ thành links cho batch span theo mẫu ở bước 3. Trong lab có thể chạy single listener và batch listener bằng hai consumer groups riêng để so sánh; production cần chọn group/mode theo topology thực tế để tránh xử lý cùng message hai lần ngoài chủ đích.

## Bước 1: tạo producer span và inject context

Producer span bao quanh thao tác gửi message. Span này thường có kind PRODUCER và là child của span hiện hành nếu publish phát sinh từ một HTTP request hoặc operation khác.

~~~java
void publishOrderCreated(
        Tracer tracer,
        TextMapPropagator propagator,
        Broker broker,
        String orderId) {

    Span span = tracer.spanBuilder("publish order.created")
        .setSpanKind(SpanKind.PRODUCER)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        Map<String, String> headers = new HashMap<>();
        propagator.inject(Context.current(), headers, HEADER_SETTER);

        AppMessage message = new AppMessage(
            UUID.randomUUID().toString(),
            "order.created",
            serialize(orderId),
            headers
        );

        broker.publish("orders", message);
        span.setAttribute("messaging.destination.name", "orders");
        span.setAttribute("messaging.operation.name", "publish");
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "message publish failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Broker và serialize là abstraction của bài thực hành. Trong ứng dụng thật, chờ kết quả gửi theo semantics của client. Nếu API publish trả về future/callback, không kết thúc span ngay sau khi đăng ký callback; kết thúc khi send hoàn tất hoặc thất bại. Khi callback chạy ở thread khác, khôi phục context cần thiết trong callback nhưng không giữ Scope mở trên thread ban đầu.

Có thể gắn các semantic attributes như messaging system, destination, operation name/type và message ID nếu convention version đang dùng định nghĩa chúng và policy dữ liệu cho phép. Các tên attribute messaging đã thay đổi qua các đợt semantic convention; kiểm tra phiên bản convention của instrumentation. message.id có thể hữu ích trong trace nhưng không nên trở thành metric label.

### Kiểm tra header sau publish

Sau khi inject, kiểm tra:

- traceparent tồn tại và đúng định dạng W3C.
- Trace ID bằng Trace ID của span producer.
- Parent ID trong header bằng Span ID của producer.
- tracestate chỉ có nội dung được policy cho phép.
- Baggage không chứa token, PII hoặc giá trị chưa xác thực.

Không hardcode Trace ID/Span ID vào test. Lấy ID từ chính span được tạo trong lần chạy đó.

## Bước 2: consumer xử lý một message

Với một message có một producer context rõ ràng, consumer có thể extract context và dùng nó làm remote parent. Consumer span thường có kind CONSUMER.

~~~java
void consumeOne(
        Tracer tracer,
        TextMapPropagator propagator,
        AppMessage message) {

    Context extracted = propagator.extract(
        Context.root(),
        message.headers(),
        HEADER_GETTER
    );

    Span span = tracer.spanBuilder("process order.created")
        .setSpanKind(SpanKind.CONSUMER)
        .setParent(extracted)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("messaging.destination.name", "orders");
        span.setAttribute("messaging.operation.name", "process");
        processOrder(message);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "message processing failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Kết quả mong đợi:

- Consumer và producer có cùng Trace ID.
- Parent Span ID của consumer bằng Span ID của producer.
- Consumer span có kind CONSUMER.
- Lỗi xử lý được ghi nhận theo policy; message chỉ được acknowledge sau khi thao tác đạt điều kiện thành công.

Nếu message không có trace context hợp lệ, extract trả context không có remote span hợp lệ. Consumer vẫn cần xử lý message bình thường và có thể tạo một root span mới. Không từ chối message chỉ vì trace header thiếu hoặc sai định dạng, trừ khi ứng dụng có một giao thức bảo mật riêng yêu cầu header đó.

## Bước 3: consumer nhận một batch từ nhiều producer

Một batch có thể gồm message được tạo bởi nhiều request hoặc nhiều trace độc lập. Không có một producer span duy nhất làm parent đúng cho toàn bộ batch.

Nếu lấy context của message đầu tiên làm parent, trace sẽ thể hiện sai rằng mọi message khác đều phát sinh từ producer đầu tiên. Các producer còn lại mất liên hệ nhân quả trực tiếp với consumer operation.

Với batch, dùng một batch consumer span và thêm link đến từng producer SpanContext:

~~~java
void consumeBatch(
        Tracer tracer,
        TextMapPropagator propagator,
        List<AppMessage> messages) {

    List<SpanContext> producerContexts = messages.stream()
        .map(message -> propagator.extract(
            Context.root(),
            message.headers(),
            HEADER_GETTER
        ))
        .map(context -> Span.fromContext(context).getSpanContext())
        .filter(SpanContext::isValid)
        .collect(Collectors.toList());

    SpanBuilder builder = tracer.spanBuilder("process orders batch")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent()
        .setAttribute("messaging.destination.name", "orders")
        .setAttribute("messaging.operation.name", "process")
        .setAttribute("messaging.batch.message_count", (long) messages.size());

    producerContexts.forEach(builder::addLink);

    Span batchSpan = builder.startSpan();
    try (Scope scope = batchSpan.makeCurrent()) {
        for (AppMessage message : messages) {
            processOrder(message);
        }
    } catch (RuntimeException error) {
        batchSpan.recordException(error);
        batchSpan.setStatus(StatusCode.ERROR, "batch processing failed");
        throw error;
    } finally {
        batchSpan.end();
    }
}
~~~

Các điểm quan trọng:

- Extract từng message từ Context.root() để không vô tình dùng context hiện hành của thread poll làm parent.
- Chỉ thêm links từ SpanContext hợp lệ.
- Gọi setNoParent() để batch span không nhận một message làm parent duy nhất.
- Thêm links trước startSpan().
- Giữ batch size trong giới hạn đã thiết kế; không tạo một span có hàng chục nghìn links.

messaging.batch.message_count minh họa attribute số lượng message trong batch. Tên key cuối cùng cần theo semantic conventions version của hệ thống; nếu convention không định nghĩa key đó, dùng custom attribute có namespace của ứng dụng.

### Khi batch lớn

Span links cũng có giới hạn. SDK có span limits cho số links được giữ; khi batch vượt giới hạn, một phần links có thể bị drop. Chọn một trong các chiến lược:

1. Giới hạn batch size ở broker/listener để số links tối đa nằm trong ngân sách.
2. Tạo một batch span mô tả poll/flush và các child spans theo từng message; mỗi child span có link đến producer context của message tương ứng.
3. Chia batch thành các nhóm nhỏ, mỗi nhóm có span riêng và links đến các producer trong nhóm.

Không âm thầm chỉ giữ link của message đầu tiên. Nếu cần sampling hoặc giới hạn links, ghi nhận rõ chính sách và kiểm thử số links thực tế trong SpanData.

## Bước 4: tạo child span cho từng message trong batch

Batch span mô tả operation tổng thể; child spans mô tả kết quả từng phần tử. Cách này hữu ích khi một message trong batch lỗi nhưng các message khác vẫn thành công.

~~~java
void processBatchItems(
        Tracer tracer,
        List<AppMessage> messages) {

    Span batch = tracer.spanBuilder("process orders batch")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent()
        .startSpan();

    try (Scope scope = batch.makeCurrent()) {
        for (AppMessage message : messages) {
            Span item = tracer.spanBuilder("process order item")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
            try (Scope itemScope = item.makeCurrent()) {
                item.setAttribute("app.message.type", message.type());
                processOrder(message);
            } catch (RuntimeException error) {
                item.recordException(error);
                item.setStatus(StatusCode.ERROR, "item processing failed");
                // Chính sách batch quyết định tiếp tục hay dừng.
            } finally {
                item.end();
            }
        }
    } finally {
        batch.end();
    }
}
~~~

Đoạn này minh họa parent-child trong nội bộ batch. Nếu cần truy vết producer cụ thể cho từng item, tạo mỗi item span với link đến producer SpanContext tương ứng, hoặc dùng span xử lý message riêng có remote parent nếu message được xử lý độc lập. Không tạo hai span consumer tương đương cho cùng một lần xử lý chỉ để vừa có parent vừa có link.

Nếu batch thất bại một phần, quyết định status của batch span theo hợp đồng nghiệp vụ: batch được coi là hoàn tất có lỗi, hay chỉ các item lỗi được retry. Ghi số lượng thành công/thất bại bằng attributes có cardinality thấp; không đưa toàn bộ message IDs thành metric dimensions.

## Bước 5: retry và redelivery

Message có thể được giao lại vì consumer crash, timeout, negative acknowledgment hoặc broker redelivery. Mỗi lần thử xử lý là một operation mới với thời gian và kết quả riêng.

Một mô hình dễ hiểu:

- Producer span mô tả lần publish ban đầu.
- Consumer attempt span mô tả từng lần xử lý.
- Retry/backoff không cần giữ một span đang mở trong toàn bộ thời gian chờ.
- Mỗi attempt có thể dùng remote producer context làm parent nếu muốn tất cả attempt là các nhánh của message gốc.
- Hoặc tạo trace mới cho attempt và thêm link đến producer context/attempt trước nếu thời gian chờ dài hoặc trace boundary cần tách riêng.

Ghi attempt number dưới dạng integer attribute trong trace khi cần điều tra; giới hạn và chuẩn hóa giá trị. Không dùng message ID hoặc attempt ID làm metric labels.

Không tạo một span kéo dài hàng giờ trong lúc message nằm trong retry queue. Điều đó làm trace dài, giữ state không cần thiết và khó phân biệt thời gian chờ broker với thời gian xử lý thực tế.

## Bước 6: kiểm thử quan hệ parent và links

Trong unit test, dùng InMemorySpanExporter để thu các spans đã kết thúc:

~~~java
InMemorySpanExporter exporter = InMemorySpanExporter.create();
SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .setPropagators(ContextPropagators.create(
        W3CTraceContextPropagator.getInstance()
    ))
    .build();

Tracer tracer = openTelemetry.getTracer("orders.messaging.test");
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();
~~~

Đóng provider và exporter trong @AfterEach/finally để giải phóng tài nguyên. Trong test nhỏ, SimpleSpanProcessor export ngay khi span kết thúc; production thường dùng BatchSpanProcessor.

### Test producer và single consumer

Tạo một producer span, inject context vào message headers, rồi gọi consumeOne. Lấy hai SpanData theo tên và xác minh:

~~~java
assertEquals(
    producerData.getSpanContext().getTraceId(),
    consumerData.getSpanContext().getTraceId()
);
assertEquals(
    producerData.getSpanContext().getSpanId(),
    consumerData.getParentSpanContext().getSpanId()
);
assertEquals(SpanKind.PRODUCER, producerData.getKind());
assertEquals(SpanKind.CONSUMER, consumerData.getKind());
~~~

Không so sánh Span ID với literal cố định. Tìm span theo name/kind hoặc giữ SpanContext từ chính thao tác test.

### Test batch consumer

Tạo ba message với ba producer spans khác nhau, inject context riêng vào headers, rồi gọi consumeBatch. Xác minh batch span không có parent đơn nhất và links chứa các producer contexts:

~~~java
assertFalse(batchData.getParentSpanContext().isValid());
assertEquals(3, batchData.getLinks().size());

Set<String> linkedSpanIds = batchData.getLinks().stream()
    .map(link -> link.getSpanContext().getSpanId())
    .collect(Collectors.toSet());

assertTrue(linkedSpanIds.contains(producerA.getSpanId()));
assertTrue(linkedSpanIds.contains(producerB.getSpanId()));
assertTrue(linkedSpanIds.contains(producerC.getSpanId()));
~~~

Đoạn test giả định batch nhỏ hơn span link limit và mỗi message có một producer context hợp lệ. Bổ sung test cho header thiếu, traceparent sai định dạng, batch rỗng và batch vượt link limit.

## Bước 7: kiểm thử propagation ở integration test

Unit test carrier Map chỉ kiểm tra propagator. Integration test cần chạy producer và consumer thực tế qua broker hoặc test broker:

1. Khởi động broker test và Collector/test OTLP receiver nếu cần kiểm tra export.
2. Chạy order-api với đúng Java Agent/SDK config của môi trường.
3. Gửi một HTTP request tạo message.
4. Chờ producer send completion và consumer xử lý message.
5. Thu spans ở test receiver hoặc backend test.
6. Xác minh server → producer → single consumer có parent chain đúng.
7. Gửi nhiều request độc lập và cho consumer nhận batch.
8. Xác minh batch span có links tới các producer spans, không có parent giả từ message đầu tiên.
9. Thử redelivery và xác nhận mỗi attempt có span riêng.
10. Dừng ứng dụng graceful để exporter flush xong trước khi kết thúc test.

Nếu Java Agent đã instrument Kafka/RabbitMQ client hoặc Spring messaging listener, kiểm tra spans tự động trước khi thêm instrumentation thủ công. Có thể chỉ cần thêm business span hoặc links ở điểm batch boundary; không tạo lại span publish/receive/process đã được agent sở hữu.

## Bước 8: xử lý lỗi từng message và acknowledge

Một batch có thể có kết quả hỗn hợp. Thiết kế trace phải giúp phân biệt:

| Kết quả | Span item | Batch span | Broker action |
|---|---|---|---|
| Tất cả thành công | Các item spans thành công | Hoàn tất bình thường | Acknowledge batch |
| Một item lỗi, retry riêng | Item lỗi ghi exception/error | Batch thể hiện partial failure theo policy | Retry hoặc requeue item lỗi |
| Một item lỗi, batch rollback | Item lỗi ghi exception/error | Batch ERROR | Không acknowledge batch |
| Message không hợp lệ, đưa DLQ | Item ghi lỗi phân loại | Batch phản ánh kết quả theo policy | Publish DLQ và acknowledge theo quy trình |

Không đánh dấu toàn bộ batch thành công nếu một phần tử chưa được xử lý và broker sẽ retry. Ngược lại, nếu lỗi một item không làm batch thất bại theo semantics hệ thống, không cần biến batch span thành ERROR một cách máy móc; ghi outcome của item và batch rõ ràng.

Span chỉ quan sát operation; nó không quyết định transaction commit hoặc acknowledgment. Ack phải tuân theo semantics của broker và transaction boundary của ứng dụng.

## Bước 9: attributes và dữ liệu cần giữ

Với producer, consumer và batch spans, chọn attributes có ích và ổn định:

| Nhóm | Ví dụ | Ghi chú |
|---|---|---|
| Messaging system | messaging.system | Giá trị chuẩn hóa theo convention |
| Destination | messaging.destination.name | Topic/queue name |
| Operation | messaging.operation.name | publish, process hoặc operation theo convention version |
| Batch size | messaging.batch.message_count | Số lượng message, không phải danh sách ID |
| Consumer group | messaging.consumer.group.name | Nếu có và convention hỗ trợ |
| Message ID | messaging.message.id hoặc key theo convention | Chỉ dùng khi policy cho phép; không làm metric label |
| Retry attempt | app.messaging.retry.attempt | Custom attribute có kiểu số và giới hạn |

Tên key và giá trị cần đối chiếu semantic conventions version của hệ thống. Không trộn key cũ và mới mà không có migration plan.

Không ghi:

- Message payload đầy đủ.
- Access token, cookie, API key hoặc secret.
- Email, số điện thoại hoặc dữ liệu cá nhân không cần thiết.
- Toàn bộ broker headers không được kiểm tra.
- Message ID vào metric dimensions hoặc tên span.

Đối với metrics, dùng các dimensions bounded như destination, operation, outcome và consumer group nếu số lượng group được kiểm soát. Dùng trace links để biểu diễn quan hệ nhân quả thay vì tạo một metric series cho từng message.

## Bước 10: quan sát kết quả ở backend

Sau khi test, mở trace và xác minh topology:

**Trường hợp single-message**

- HTTP server span là ancestor của producer span.
- Consumer span dùng producer span làm remote parent.
- Trace ID xuyên suốt cùng một trace.

**Trường hợp batch**

- Producer spans có thể thuộc nhiều Trace ID khác nhau.
- Batch consumer span có links đến từng producer SpanContext hợp lệ.
- Batch span không nhận một producer bất kỳ làm parent.
- Per-message child spans có thể thể hiện xử lý chi tiết bên trong batch.

Backend có thể hiển thị links ở khu vực riêng với parent-child tree. Nếu UI không hiển thị links, kiểm tra OTLP receiver/exporter và backend có giữ span links hay không; kiểm tra SpanData trước export để phân biệt lỗi instrumentation với giới hạn hiển thị.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Consumer tạo trace ID mới cho message đơn | Header không được inject/forward hoặc extractor không đọc đúng carrier | Kiểm tra traceparent, getter và broker header mapping |
| Consumer parent là span poll loop | Extract dùng context hiện hành hoặc code không đặt parent rõ | Extract từ Context.root() và set parent remote |
| Batch span nối vào message đầu tiên | Dùng một extracted context làm parent cho cả batch | Tạo batch span setNoParent() và addLink cho từng producer |
| Batch span không có links | Link được thêm sau startSpan() hoặc context không hợp lệ | Extract trước, lọc valid SpanContext và add links trước start |
| Chỉ thấy một số links | Batch vượt span link limit hoặc header thiếu | Kiểm tra SDK SpanLimits, batch size và dropped links |
| Trace bị đứt khi retry | Retry worker không giữ context hoặc message headers bị thay | Giữ context gốc hoặc tạo link rõ ràng cho từng attempt |
| Span publish kết thúc quá sớm | Kết thúc span ngay sau khi đăng ký async send | Kết thúc khi send future/callback hoàn tất |
| Có hai producer/consumer spans | Java Agent và custom instrumentation cùng instrument | Chọn owner cho messaging operation |
| Batch báo thành công dù một item lỗi | Batch status không phản ánh partial failure | Xác định batch contract và ghi outcome từng item |
| Trace payload chứa dữ liệu nhạy cảm | Ghi body hoặc forward mọi headers | Redact ở nguồn, allowlist baggage và attributes |
| Backend không hiển thị links | Backend/UI không hỗ trợ hoặc pipeline làm mất links | Kiểm tra SpanData trước export rồi kiểm tra OTLP/backend |

## Tiêu chí nghiệm thu

- Producer span có kind PRODUCER và bao trùm thao tác publish.
- Context được inject vào message headers trước khi gửi.
- Single-message consumer extract context và dùng đúng remote parent.
- Batch consumer không chọn một message làm parent cho cả batch.
- Batch span có links tới mọi producer contexts hợp lệ trong giới hạn đã đặt.
- Links được thêm trước khi span bắt đầu.
- Batch size và link limits được thiết kế, đo lường và kiểm thử.
- Retry/redelivery có operation spans riêng và quan hệ tới message gốc rõ ràng.
- Exception, partial failure và acknowledgment phản ánh đúng semantics nghiệp vụ.
- Java Agent và manual instrumentation không tạo spans trùng.
- Không ghi payload, secrets hoặc PII vào attributes/baggage.
- Metrics chỉ dùng dimensions có cardinality được kiểm soát.
- Unit test kiểm tra parent IDs và link SpanContexts; integration test xác minh broker propagation.

## Tài liệu tham khảo

- OpenTelemetry messaging semantic conventions: https://opentelemetry.io/docs/specs/semconv/messaging/
- OpenTelemetry Java instrumentation: https://opentelemetry.io/docs/languages/java/instrumentation/
- OpenTelemetry context propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- OpenTelemetry trace API and links: https://opentelemetry.io/docs/specs/otel/trace/api/

Thực hành này tạo hai kiểu quan hệ rõ ràng: một message có một nguồn nhân quả chính thì consumer có thể dùng remote parent; một batch có nhiều nguồn thì batch span dùng links để giữ mọi quan hệ mà không gán parent sai. Khi kết hợp producer/consumer spans, batch links, retry attempts và kiểm thử SpanData, trace sẽ phản ánh được cả luồng bất đồng bộ lẫn xử lý theo lô trong hệ thống Java/Spring Boot.
