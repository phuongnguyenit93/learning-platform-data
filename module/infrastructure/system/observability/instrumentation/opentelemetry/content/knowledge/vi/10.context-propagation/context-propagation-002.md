# Vật mang ngữ cảnh (carrier), TextMapGetter và TextMapSetter

Khi một ứng dụng truyền trace context qua HTTP hoặc message broker, dữ liệu ngữ cảnh cần được đặt vào một cấu trúc mà hai phía giao tiếp có thể đọc và ghi. Cấu trúc đó được gọi là **carrier**. Trong OpenTelemetry Java, `TextMapGetter` và `TextMapSetter` là hai adapter mô tả cách đọc và ghi các trường dạng chuỗi trên carrier; `TextMapPropagator` sử dụng chúng để inject context vào carrier gửi đi và extract context từ carrier nhận vào.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, carrier là cầu nối giữa `Context` nội bộ của ứng dụng Java/Spring Boot và các giao thức như HTTP, Kafka hoặc messaging. Bài này trình bày vai trò của carrier, hợp đồng của getter/setter, cách cấu hình propagator, ví dụ inject/extract và các yêu cầu về tên header, giá trị, bảo mật và kiểm tra propagation.

## 1. Carrier là vật mang dữ liệu qua ranh giới giao tiếp

`Context` của OpenTelemetry là đối tượng nội bộ trong một tiến trình. Khi request rời khỏi tiến trình qua HTTP hoặc message broker, không thể gửi trực tiếp object Java `Context` sang service khác. Thay vào đó, propagator chuyển các thông tin cần thiết thành các cặp key-value dạng chuỗi và đặt chúng vào carrier của giao thức.

Các carrier thường gặp:

| Giao thức hoặc môi trường | Carrier | Ví dụ trường |
|---|---|---|
| HTTP client | Request headers | `traceparent`, `tracestate`, `baggage` |
| HTTP server | Incoming request headers | Các header trace nhận từ caller |
| Kafka | Message headers | Header gắn với record được publish |
| JMS hoặc broker khác | Message properties/headers | Metadata đi cùng message |
| RPC | Metadata của request | Các trường propagation được giao thức hỗ trợ |
| Kiểm thử hoặc tích hợp nội bộ | `Map<String, String>` | Map mô phỏng header để test inject/extract |

Carrier chỉ là nơi lưu và vận chuyển các trường. Nó không tự hiểu trace ID, span ID hay Baggage. Việc diễn giải các trường thuộc về propagator. Ví dụ, HTTP headers có thể chứa `traceparent`, nhưng chính `W3CTraceContextPropagator` mới biết cách phân tích giá trị theo W3C Trace Context.

```mermaid
flowchart LR
    A[OpenTelemetry Context] --> B[TextMapPropagator]
    B -->|inject| C[TextMapSetter]
    C --> D[Outbound carrier]
    D --> E[HTTP or message transport]
    E --> F[Inbound carrier]
    F --> G[TextMapGetter]
    G -->|extract| H[TextMapPropagator]
    H --> I[New Context]
```

## 2. TextMapGetter và TextMapSetter làm gì?

OpenTelemetry Java tách phần hiểu định dạng propagation khỏi phần thao tác với carrier. `TextMapGetter` đọc dữ liệu từ carrier; `TextMapSetter` ghi dữ liệu vào carrier. Nhờ vậy, cùng một propagator có thể dùng với nhiều kiểu carrier mà không cần biết đó là `HttpHeaders`, Kafka `Headers` hay `Map`.

### 2.1. TextMapGetter

`TextMapGetter<C>` là adapter chỉ đọc, trong đó `C` là kiểu carrier. Hai thao tác quan trọng:

- `keys(C carrier)`: trả về danh sách hoặc iterable tên các trường hiện có trong carrier.
- `get(C carrier, String key)`: lấy giá trị của trường có tên tương ứng; trả về `null` nếu trường không tồn tại hoặc không có giá trị phù hợp.

Getter không nên sửa carrier. Nó cần xử lý trường hợp carrier không có key, giá trị rỗng hoặc khác biệt về cách viết hoa/thường theo quy tắc của giao thức. Với HTTP, tên header không phân biệt chữ hoa và chữ thường; adapter phải tuân theo đặc tính này.

### 2.2. TextMapSetter

`TextMapSetter<C>` là adapter ghi, cung cấp thao tác:

- `set(C carrier, String key, String value)`: ghi giá trị vào trường có tên `key` trên carrier.

Setter được gọi trong quá trình inject. Với HTTP headers, thao tác ghi thường nên thay thế giá trị cũ của cùng header để tránh header propagation bị nhân đôi. Với message headers hỗ trợ nhiều giá trị, cần định nghĩa chính sách thay thế hoặc loại bỏ header cũ trước khi thêm giá trị mới.

Getter và setter chỉ chuyển đổi giữa carrier với chuỗi. Chúng không nên tự tạo trace ID, tự parse `traceparent` hoặc tự mã hóa Baggage; những việc đó thuộc trách nhiệm của propagator.

## 3. TextMapPropagator kết hợp Context với carrier

`TextMapPropagator` định nghĩa cách truyền context qua một carrier dạng text map. Hai thao tác chính:

- `inject(Context, carrier, setter)`: đọc context, chuyển các giá trị được propagator hỗ trợ thành trường và ghi qua setter.
- `extract(Context, carrier, getter)`: đọc trường qua getter, giải mã chúng và trả về một Context mới chứa thông tin được trích xuất.

Propagator cũng cung cấp danh sách `fields()` để mô tả những tên trường mà nó sử dụng. Ứng dụng thường không cần tự xử lý danh sách này khi inject/extract thông thường; danh sách có ích khi tích hợp carrier, kiểm thử hoặc quản lý các header do propagator sở hữu.

OpenTelemetry Java thường dùng W3C Trace Context và W3C Baggage. Trace Context truyền định danh trace, span cha và trạng thái trace qua các trường như `traceparent` và `tracestate`. Baggage truyền các cặp key-value được cho phép qua trường `baggage`.

Không tự ghép chuỗi `traceparent` hoặc tự parse trace ID nếu đã có propagator chuẩn. Dùng propagator giúp tuân thủ định dạng, kiểm tra dữ liệu đầu vào và giữ cách xử lý nhất quán giữa các service.

## 4. Cấu hình propagator trong OpenTelemetry

Ứng dụng lấy propagator đang được cấu hình từ `OpenTelemetry` instance dùng chung:

```java
TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();
```

Khi khởi tạo SDK thủ công, có thể cấu hình W3C Trace Context và Baggage cùng nhau:

```java
ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()
    )
);

OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(propagators)
    .build();
```

Nếu dùng Java agent hoặc Spring Boot starter, propagator có thể được cấu hình bằng thuộc tính chuẩn, ví dụ `OTEL_PROPAGATORS=tracecontext,baggage`, tùy phiên bản và distribution. Mã ứng dụng nên lấy propagator từ SDK instance đang được quản lý thay vì tạo một propagator riêng không khớp với cấu hình chung.

## 5. Ví dụ đơn giản với Map carrier

`Map<String, String>` là carrier dễ dùng để minh họa và kiểm thử. Ví dụ dưới đây định nghĩa setter và getter cho Map:

```java
private static final TextMapSetter<Map<String, String>> MAP_SETTER =
    (carrier, key, value) -> carrier.put(key, value);

private static final TextMapGetter<Map<String, String>> MAP_GETTER =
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
```

Inject context hiện hành vào Map:

```java
Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator = openTelemetry.getPropagators()
    .getTextMapPropagator();

propagator.inject(Context.current(), headers, MAP_SETTER);
```

Extract context từ Map ở phía nhận:

```java
Context extracted = propagator.extract(
    Context.current(),
    headers,
    MAP_GETTER
);
```

Map ví dụ dùng key phân biệt chữ hoa/thường. Điều đó phù hợp để minh họa API nhưng không tự mô phỏng đầy đủ HTTP header semantics. Nếu dùng Map làm HTTP carrier thật, getter nên tìm key không phân biệt hoa/thường và setter nên tránh tạo hai key chỉ khác cách viết hoa.

## 6. Tích hợp HTTP headers trong Java/Spring Boot

HTTP request và response dùng headers làm carrier. Với Spring, có thể viết adapter cho `HttpHeaders`:

```java
private static final TextMapSetter<HttpHeaders> HTTP_SETTER =
    (headers, key, value) -> headers.set(key, value);

private static final TextMapGetter<HttpHeaders> HTTP_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(HttpHeaders headers) {
            return headers.keySet();
        }

        @Override
        public String get(HttpHeaders headers, String key) {
            return headers.getFirst(key);
        }
    };
```

`HttpHeaders` của Spring xử lý tên header theo quy tắc không phân biệt chữ hoa/thường. Getter lấy một giá trị cho một trường; các header W3C được propagator chuẩn xử lý theo định dạng của chúng. Setter dùng `set` để thay thế giá trị cùng tên thay vì thêm một bản sao.

### 6.1. Inject trước khi gửi request

Phía client inject context vào request headers trước khi request được gửi đi:

```java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

TextMapPropagator propagator = openTelemetry.getPropagators()
    .getTextMapPropagator();
propagator.inject(Context.current(), headers, HTTP_SETTER);

HttpEntity<OrderRequest> entity = new HttpEntity<>(request, headers);
restTemplate.exchange(
    inventoryUrl,
    HttpMethod.POST,
    entity,
    InventoryResponse.class
);
```

Đoạn mã minh họa ranh giới inject thủ công. Trong ứng dụng dùng Spring HTTP client instrumentation hoặc Java agent, integration thường đã inject context tự động. Không inject thêm lần nữa nếu client instrumentation đã làm việc đó; hãy kiểm tra header và trace thực tế trước khi bổ sung adapter thủ công.

### 6.2. Extract khi nhận request

Ở phía server, extract context từ incoming headers rồi dùng context đó làm parent khi tạo server span:

```java
Context extracted = propagator.extract(
    Context.current(),
    request.getHeaders(),
    HTTP_GETTER
);

Span serverSpan = tracer.spanBuilder("POST /inventory/reservations")
    .setSpanKind(SpanKind.SERVER)
    .setParent(extracted)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleReservation(request.getBody());
} finally {
    serverSpan.end();
}
```

Trong ví dụ, `request` đại diện cho đối tượng có `HttpHeaders`; API cụ thể phụ thuộc framework HTTP đang dùng. Nếu Spring Web instrumentation đã extract context và tạo server span, không tạo server span thủ công trùng lặp. Cách tích hợp thông thường là để instrumentation quản lý ranh giới HTTP, còn ứng dụng bổ sung span nghiệp vụ bên trong.

## 7. Carrier cho Kafka và message headers

Với message broker, carrier thường là metadata đi cùng message thay vì HTTP headers. Kafka cung cấp `Headers` trên record. Setter có thể ghi giá trị chuỗi dưới dạng bytes UTF-8; getter đọc lại bytes và chuyển thành chuỗi:

```java
private static final TextMapSetter<Headers> KAFKA_SETTER =
    (headers, key, value) -> {
        headers.remove(key);
        headers.add(key, value.getBytes(StandardCharsets.UTF_8));
    };

private static final TextMapGetter<Headers> KAFKA_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Headers headers) {
            List<String> keys = new ArrayList<>();
            for (Header header : headers) {
                keys.add(header.key());
            }
            return keys;
        }

        @Override
        public String get(Headers headers, String key) {
            Header header = headers.lastHeader(key);
            if (header == null || header.value() == null) {
                return null;
            }
            return new String(header.value(), StandardCharsets.UTF_8);
        }
    };
```

Ví dụ trên chọn header cuối cùng nếu carrier có nhiều trường trùng tên. Trong ứng dụng thực tế, nên tránh duplicate propagation headers và xác định chính sách rõ ràng cho header lặp. Với Kafka instrumentation đã hỗ trợ propagation, ưu tiên integration đó để xử lý producer/consumer context và span links theo đúng phiên bản thư viện.

### 7.1. Inject ở producer

Producer tạo hoặc đang có một span producer. Inject context khi span producer đã được đặt thành current để message mang context của operation publish:

```java
Span producerSpan = tracer.spanBuilder("orders publish")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

try (Scope scope = producerSpan.makeCurrent()) {
    propagator.inject(Context.current(), record.headers(), KAFKA_SETTER);
    kafkaTemplate.send(record);
} finally {
    producerSpan.end();
}
```

### 7.2. Extract ở consumer

Consumer extract context từ headers và tạo consumer span với context nhận được:

```java
Context extracted = propagator.extract(
    Context.current(),
    record.headers(),
    KAFKA_GETTER
);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(extracted)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    process(record.value());
} finally {
    consumerSpan.end();
}
```

Các ví dụ producer/consumer là mã minh họa cho ranh giới propagation. Kafka instrumentation có thể tự tạo span và inject/extract headers. Nếu dùng instrumentation tự động, tránh tạo span producer/consumer trùng lặp. Với một consumer xử lý batch gồm nhiều message từ nhiều trace, mô hình links có thể phù hợp hơn việc chọn một parent duy nhất.

## 8. Quy tắc thiết kế getter/setter cho carrier riêng

Khi tích hợp một carrier chưa có adapter sẵn, cần xác định rõ hợp đồng của nó:

1. **Enumerate keys:** getter phải trả về các tên trường có trong carrier để propagator có thể đọc.
2. **Read value:** getter trả về giá trị chuỗi tương ứng hoặc `null` khi không có.
3. **Write value:** setter ghi chính xác key/value mà propagator cung cấp.
4. **Case sensitivity:** tuân theo quy tắc của giao thức; HTTP header không phân biệt hoa/thường.
5. **Multiple values:** xác định cách đọc và ghi khi carrier cho phép nhiều giá trị cùng key.
6. **Encoding:** chuyển đổi bytes/strings theo encoding của giao thức; với ví dụ Kafka dùng UTF-8.
7. **No hidden parsing:** không tự giải mã `traceparent`, `tracestate` hoặc `baggage` trong getter/setter.
8. **No accidental leakage:** chỉ cho phép các trường propagation cần thiết đi qua carrier.

Getter nên là thao tác đọc thuần. Setter chỉ nên ghi các trường được propagator yêu cầu, không sao chép toàn bộ Context vào header. Với carrier có giới hạn kích thước, cần lưu ý giới hạn header/message và không đưa Baggage lớn vào propagation.

## 9. Baggage và kiểm soát dữ liệu truyền đi

W3C Baggage cho phép truyền các cặp key-value xuyên nhiều service. Khi propagator có Baggage, các giá trị được phép có thể được ghi vào header `baggage` và extract ở phía nhận.

Baggage không phải kho lưu secret. Giá trị có thể đi qua nhiều service, proxy, gateway và hệ thống log. Không đưa access token, mật khẩu, session secret, email hoặc dữ liệu cá nhân nhạy cảm vào Baggage. Chỉ truyền các key có mục đích rõ ràng, kích thước nhỏ và chính sách chia sẻ phù hợp.

Carrier có thể đến từ caller không đáng tin cậy. Vì vậy, phía nhận không nên coi giá trị extract được là dữ liệu đã xác thực. Không dùng Baggage để quyết định quyền truy cập, danh tính người dùng hoặc tenant security boundary. Thông tin bảo mật cần được xác minh bằng cơ chế xác thực và authorization riêng.

## 10. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace bị tách ở service nhận | Không inject, không extract hoặc dùng propagator khác nhau | Kiểm tra `traceparent`, cấu hình propagator và carrier |
| Getter không tìm thấy header | So sánh tên header phân biệt hoa/thường | Tuân theo case sensitivity của giao thức |
| Header bị lặp | Setter append thay vì replace hoặc request đã được instrument tự động | Kiểm tra setter và tắt thao tác inject trùng |
| Extract trả về context rỗng | Carrier không có trường, getter đọc sai encoding hoặc giá trị không hợp lệ | Kiểm tra keys/get và dữ liệu carrier trước extract |
| Kafka consumer không nối trace | Headers bị loại bỏ, serialize sai hoặc consumer dùng getter sai | Kiểm tra record headers trước và sau broker |
| Baggage bị thiếu hoặc quá lớn | Propagator chưa bật, key không được phép hoặc vượt giới hạn carrier | Kiểm tra `OTEL_PROPAGATORS` và giới hạn header |
| Context bị tin cậy sai | Dùng Baggage như thông tin xác thực | Xác minh danh tính bằng authentication/authorization riêng |

## 11. Kiểm tra propagation end-to-end

Một quy trình kiểm tra cho ứng dụng Java/Spring Boot:

1. Tạo một request có span hiện hành ở service gửi.
2. Inject context vào HTTP headers hoặc message headers bằng propagator đang cấu hình.
3. Quan sát carrier trước khi gửi để xác nhận các trường cần thiết xuất hiện đúng một lần.
4. Nhận carrier ở service đích và dùng getter để extract context.
5. Tạo server/consumer span với context extract làm parent, hoặc dùng instrumentation tự động đã thực hiện bước này.
6. Xác nhận trace ID giữ nguyên và span ID của phía nhận có quan hệ với span phía gửi.
7. Thử header thiếu, sai định dạng, khác chữ hoa/thường và Baggage không hợp lệ để xác nhận hệ thống xử lý an toàn.
8. Kiểm tra không có secret hoặc dữ liệu nhạy cảm trong carrier.

Khi viết unit test cho adapter, có thể dùng Map carrier để xác minh getter/setter. Sau đó cần kiểm tra thêm trên carrier thật như `HttpHeaders` hoặc Kafka `Headers`, vì các giao thức có quy tắc riêng về chữ hoa/thường, nhiều giá trị, encoding và kích thước.

## 12. Những điểm cần ghi nhớ

- Carrier là cấu trúc mang các trường propagation qua HTTP, message broker hoặc RPC.
- `TextMapGetter` đọc keys và values từ carrier; `TextMapSetter` ghi key/value vào carrier.
- `TextMapPropagator` thực hiện inject Context vào carrier và extract Context từ carrier.
- Getter/setter không tự parse hoặc tạo trace ID; định dạng thuộc về propagator.
- HTTP headers không phân biệt hoa/thường; setter nên tránh tạo header propagation trùng lặp.
- Kafka message headers có thể chứa nhiều giá trị; cần quy tắc đọc/ghi rõ ràng.
- Dùng cùng cấu hình propagator ở các service và kiểm tra carrier thực tế.
- Baggage có thể lan truyền rộng; không chứa secret hoặc dùng làm thông tin xác thực.
