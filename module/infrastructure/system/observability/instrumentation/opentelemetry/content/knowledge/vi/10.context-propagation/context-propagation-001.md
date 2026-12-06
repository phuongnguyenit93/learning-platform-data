# ContextPropagators và TextMapPropagator

Trong một ứng dụng Java/Spring Boot, request thường đi qua nhiều thành phần: HTTP server nhận request, service nghiệp vụ gọi HTTP client, message producer gửi sự kiện và consumer xử lý sự kiện ở một tiến trình khác. Mỗi tiến trình có bộ nhớ và context thực thi riêng. Nếu không truyền thông tin ngữ cảnh qua các ranh giới này, trace có thể bị chia thành nhiều phần, logs không liên kết được với span và baggage nghiệp vụ không tới được dịch vụ cần dùng.

OpenTelemetry Java dùng **propagator** để mã hóa thông tin từ `Context` vào metadata của giao thức và khôi phục thông tin đó ở phía nhận. `ContextPropagators` là đối tượng tập hợp propagator mà một `OpenTelemetry` instance sử dụng. `TextMapPropagator` định nghĩa cách inject và extract context qua một carrier dạng key-value, chẳng hạn HTTP headers hoặc message headers.

Propagator không tạo span và không gửi telemetry tới Collector. Nó truyền context để instrumentation ở phía nhận có thể tạo span với quan hệ phù hợp. Việc xuất spans, metrics và logs vẫn do SDK exporter và pipeline tương ứng đảm nhiệm.

## 1. Context propagation giải quyết vấn đề gì?

Giả sử `order-service` nhận `POST /orders`, sau đó gọi `payment-service`. Ở phía Order Service, instrumentation tạo server span và client span. Nếu context được inject vào HTTP request, Payment Service có thể extract nó và tạo server span thuộc cùng trace. Các span có chung `trace_id`, nhưng mỗi span có `span_id` riêng.

```mermaid
sequenceDiagram
    participant Client
    participant Order as Order Service
    participant Payment as Payment Service
    Client->>Order: POST /orders
    Note over Order: SERVER span
    Order->>Payment: HTTP request + trace headers
    Note over Order: CLIENT span
    Note over Payment: Extract context, create SERVER span
    Payment-->>Order: HTTP response
    Order-->>Client: Response
```

Không có propagation, Payment Service có thể tạo một root span mới. Người vận hành sẽ thấy hai trace riêng dù hai thao tác thuộc cùng một request nghiệp vụ. Khi propagation hoạt động, context đi qua ranh giới dịch vụ và giữ được quan hệ parent–child.

Propagation cũng áp dụng cho messaging và tác vụ bất đồng bộ. Producer có thể inject context vào message headers; consumer extract context khi nhận message. Với batch consumer nhận nhiều message từ nhiều trace, links có thể phù hợp hơn việc chọn một message làm parent duy nhất. Việc truyền context và việc chọn parent hay links là hai quyết định liên quan nhưng không đồng nhất.

## 2. ContextPropagators và TextMapPropagator

Hai API có vai trò khác nhau:

| API | Trách nhiệm | Cách sử dụng |
|---|---|---|
| `ContextPropagators` | Giữ propagator được cấu hình cho một `OpenTelemetry` instance | Lấy propagator hiện hành qua `getTextMapPropagator()` |
| `TextMapPropagator` | Định nghĩa cách ghi và đọc context từ carrier key-value | Gọi `inject()` ở phía gửi và `extract()` ở phía nhận |
| `TextMapSetter<C>` | Cung cấp thao tác ghi một trường vào carrier kiểu `C` | Ghi tên header và giá trị vào HTTP/message headers |
| `TextMapGetter<C>` | Cung cấp thao tác đọc trường và liệt kê keys từ carrier kiểu `C` | Đọc metadata đã nhận để khôi phục context |

`ContextPropagators` được lấy từ `OpenTelemetry.getPropagators()`. Từ đó, ứng dụng lấy `TextMapPropagator` dùng cho các carrier dạng text map:

```java
TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();
```

Thông thường, ứng dụng không cần tự gọi các API này cho HTTP hoặc thư viện messaging đã được Java Agent/Spring instrumentation hỗ trợ. Instrumentation sẽ tự inject và extract. API trực tiếp hữu ích khi tích hợp transport riêng, carrier tùy chỉnh hoặc thư viện chưa có instrumentation tương ứng.

## 3. Hai thao tác cốt lõi: inject và extract

`inject()` lấy thông tin từ một `Context` rồi ghi các trường cần thiết vào carrier. Đây là thao tác ở phía gửi, trước khi request hoặc message rời khỏi tiến trình.

`extract()` đọc các trường từ carrier và tạo một `Context` chứa thông tin đã khôi phục. Đây là thao tác ở phía nhận, trước khi tạo span xử lý hoặc gọi logic cần kế thừa context.

```java
TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();

// Phía gửi
propagator.inject(Context.current(), carrier, setter);

// Phía nhận
Context extracted = propagator.extract(Context.current(), carrier, getter);
```

`Context.current()` ở phía gửi thường chứa span hiện tại. Ở phía nhận, context trả về từ `extract()` được dùng làm parent context cho span server/consumer hoặc được đặt current trong phạm vi xử lý. `extract()` không tự tạo span và cũng không tự đặt context mới thành current; ứng dụng hoặc instrumentation phải thực hiện bước tạo span và quản lý `Scope`.

Các propagator chuẩn thường bỏ qua header thiếu hoặc không hợp lệ theo quy tắc của chuẩn. Ứng dụng không nên tự phân tích `traceparent` bằng chuỗi thủ công nếu đã có propagator chuẩn.

## 4. Carrier và TextMapSetter

Carrier là cấu trúc lưu metadata của giao thức. Với HTTP, carrier thường là request headers; với Kafka hoặc message broker khác, carrier là message headers. Với transport riêng, carrier có thể là một `Map<String, String>` hoặc một cấu trúc key-value khác.

`TextMapSetter<C>` định nghĩa cách propagator ghi một cặp key-value vào carrier. Ví dụ với map:

```java
TextMapSetter<Map<String, String>> setter = (carrier, key, value) -> {
    if (carrier != null) {
        carrier.put(key, value);
    }
};
```

Với HTTP client, setter sẽ gọi API thêm hoặc thay header của request builder. Với message producer, setter ghi vào message headers theo kiểu dữ liệu mà broker yêu cầu. Không nên ghi vào body nghiệp vụ chỉ để truyền trace context nếu giao thức đã có vùng metadata dành riêng.

## 5. TextMapGetter đọc context từ carrier

`TextMapGetter<C>` cung cấp hai thao tác: `keys()` liệt kê tên trường hiện có và `get()` đọc giá trị theo tên trường. Ví dụ với map:

```java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<Map<String, String>>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier == null
                ? Collections.emptyList()
                : carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            if (carrier == null || key == null) {
                return null;
            }
            for (Map.Entry<String, String> entry : carrier.entrySet()) {
                if (entry.getKey().equalsIgnoreCase(key)) {
                    return entry.getValue();
                }
            }
            return null;
        }
    };
```

Ví dụ tìm key không phân biệt hoa thường để phù hợp với cách HTTP headers thường được xử lý. Carrier thực tế có thể có API riêng để đọc header; hãy dùng API đó và bảo đảm `keys()` cùng `get()` nhìn thấy cùng một tập trường.

## 6. Ví dụ inject và extract với Map

Đoạn mã sau minh họa round-trip trên một carrier map. Trong ứng dụng thật, map có thể được thay bằng HTTP headers hoặc message headers:

```java
Map<String, String> headers = new HashMap<>();

TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();

// Gửi: lấy context hiện tại và ghi metadata vào carrier.
propagator.inject(Context.current(), headers, setter);

// Nhận: khôi phục context từ metadata.
Context extracted = propagator.extract(Context.root(), headers, getter);

Span serverSpan = tracer.spanBuilder("message.handle")
    .setParent(extracted)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleMessage(message);
} finally {
    serverSpan.end();
}
```

Trong ví dụ, `Context.root()` tạo context nền sạch cho lần extract. Với framework đã quản lý context hoặc khi cần giữ các giá trị context khác, hãy dùng context nền phù hợp theo kiến trúc. Với HTTP server instrumentation tự động, không cần tự extract và tạo server span lần nữa.

Nếu cần kiểm tra carrier sau inject, có thể xem các key do propagator cung cấp qua `fields()`:

```java
Collection<String> fields = propagator.fields();
```

`fields()` cho biết tên các trường mà propagator có thể ghi. Không giả định mọi propagator đều ghi cùng một tập header; danh sách phụ thuộc chuẩn và cấu hình đang dùng.

## 7. W3C Trace Context

W3C Trace Context là chuẩn phổ biến để truyền nhận dạng trace qua HTTP và các giao thức có metadata tương tự. Hai header chính là `traceparent` và `tracestate`.

`traceparent` chứa phiên bản định dạng, trace ID, parent ID và trace flags. Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Trong ví dụ, trace ID xác định trace xuyên dịch vụ; parent ID là span ID của thao tác phía gửi; trace flags chứa cờ như sampled. `tracestate` dành cho thông tin bổ sung theo hệ sinh thái vendor và có thể vắng mặt.

OpenTelemetry Java cung cấp `W3CTraceContextPropagator` để xử lý chuẩn này:

```java
TextMapPropagator traceContextPropagator =
    W3CTraceContextPropagator.getInstance();
```

Propagator chịu trách nhiệm định dạng, xác thực và khôi phục trace context theo chuẩn. Không tự tạo trace ID hoặc parent ID để lấp header thiếu. Nếu header không hợp lệ, phía nhận cần xử lý như một context không có parent hợp lệ theo chính sách của instrumentation.

## 8. W3C Baggage

Trace Context truyền thông tin nhận diện trace và quan hệ span. **Baggage** truyền các cặp key-value do ứng dụng lựa chọn qua ranh giới dịch vụ. Ví dụ, ứng dụng có thể truyền tên workflow hoặc nhóm xử lý để thành phần downstream áp dụng chính sách nghiệp vụ phù hợp.

OpenTelemetry Java có `W3CBaggagePropagator`:

```java
TextMapPropagator baggagePropagator =
    W3CBaggagePropagator.getInstance();
```

Baggage được lưu trong OpenTelemetry `Context` và được inject/extract qua header `baggage`. Giá trị baggage không tự động trở thành span attributes, log fields hoặc metric attributes. Nếu muốn dùng một giá trị trong span hoặc log, ứng dụng cần đọc nó từ context và chủ động ghi vào tín hiệu thích hợp.

Ví dụ đặt baggage trong context:

```java
Baggage baggage = Baggage.current().toBuilder()
    .put("workflow.name", "checkout")
    .put("tenant.tier", "standard")
    .build();

try (Scope scope = baggage.storeInContext(Context.current()).makeCurrent()) {
    callDownstreamService();
}
```

Đoạn mã minh họa cách lưu baggage vào context hiện tại trong một scope. Khi propagator có hỗ trợ W3C Baggage được cấu hình, giá trị phù hợp sẽ được truyền qua carrier khi inject. Chỉ truyền những giá trị cần thiết và được phép chia sẻ qua các dịch vụ.

Không đưa access token, mật khẩu, thông tin thanh toán, email, dữ liệu cá nhân hoặc dữ liệu bí mật vào baggage. Header có thể đi qua nhiều dịch vụ, proxy và hệ thống ghi log. Baggage không phải kênh bảo mật, cơ chế xác thực hay nguồn dữ liệu đáng tin cậy để cấp quyền. Giới hạn kích thước và số lượng phần tử; lọc hoặc loại bỏ giá trị không đáng tin cậy tại trust boundary.

## 9. Kết hợp nhiều propagator

Một ứng dụng thường cần truyền cả trace context và baggage. `TextMapPropagator.composite(...)` cho phép kết hợp nhiều propagator vào một propagator tổng hợp; `ContextPropagators.create(...)` đặt propagator đó vào `OpenTelemetry` instance.

```java
TextMapPropagator composite = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance());

ContextPropagators propagators = ContextPropagators.create(composite);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(propagators)
    .build();
```

Ví dụ tập trung vào cấu hình propagator; ứng dụng hoàn chỉnh còn cần cấu hình tracer provider, meter provider, Resource và exporter. Khi composite được dùng, cùng một lần `inject()` hoặc `extract()` sẽ gọi các propagator thành phần theo cấu hình.

Với SDK autoconfigure hoặc Java Agent, có thể cấu hình danh sách propagator bằng thuộc tính `OTEL_PROPAGATORS` nếu cách tích hợp và phiên bản đang dùng hỗ trợ. Danh sách chuẩn thường gặp gồm `tracecontext` và `baggage`. Khi dùng cơ chế tự động, hãy kiểm tra giá trị mặc định của đúng bản agent/starter thay vì khởi tạo một propagator độc lập không được SDK sử dụng.

Không cấu hình hai propagator cạnh tranh ghi cùng một header với ngữ nghĩa khác nhau. Nếu cần hỗ trợ chuẩn cũ trong giai đoạn chuyển đổi, xác định rõ thứ tự ưu tiên, cách xử lý header xung đột và thời hạn loại bỏ chuẩn cũ.

## 10. Tích hợp với HTTP trong Java/Spring Boot

Với thư viện HTTP được OpenTelemetry Java Agent hoặc Spring instrumentation hỗ trợ, việc inject/extract thường được thực hiện tự động. Ví dụ, client instrumentation lấy context hiện tại và ghi trace headers vào request; server instrumentation đọc headers và tạo server span với parent từ xa.

Nếu cần tích hợp một HTTP client tùy chỉnh, có thể inject trước khi gửi:

```java
Map<String, String> headers = new HashMap<>();
propagator.inject(Context.current(), headers, setter);

headers.forEach(requestBuilder::header);
```

Ở phía nhận, framework hoặc adapter đọc headers vào carrier và extract trước khi tạo span xử lý. Trong Spring MVC/WebFlux, hãy ưu tiên instrumentation tương thích với framework để tránh tạo server span trùng hoặc quên khôi phục context trong lifecycle request.

Không truyền trace context bằng query parameter hoặc URL path. Header metadata phù hợp hơn và tránh làm trace ID xuất hiện trong access log URL, cache key hoặc lịch sử trình duyệt. Nếu gateway xóa các header chuẩn, cần cấu hình gateway giữ lại những header cần thiết và kiểm tra chính sách trust.

## 11. Tích hợp với messaging và carrier tùy chỉnh

Với Kafka hoặc message broker khác, producer inject context vào message headers trước khi publish. Consumer đọc headers và extract context trước khi xử lý. Tên API carrier tùy thuộc client; nguyên tắc vẫn là cung cấp `TextMapSetter` và `TextMapGetter` phù hợp.

```java
TextMapSetter<Map<String, byte[]>> messageSetter = (carrier, key, value) ->
    carrier.put(key, value.getBytes(StandardCharsets.UTF_8));

TextMapGetter<Map<String, byte[]>> messageGetter =
    new TextMapGetter<Map<String, byte[]>>() {
        @Override
        public Iterable<String> keys(Map<String, byte[]> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, byte[]> carrier, String key) {
            byte[] value = carrier.get(key);
            return value == null
                ? null
                : new String(value, StandardCharsets.UTF_8);
        }
    };
```

Map trong ví dụ mô phỏng message headers có giá trị byte array. API broker thực tế có thể hỗ trợ nhiều header trùng tên hoặc kiểu header riêng; adapter cần đọc đúng giá trị theo quy tắc của broker. Hãy tuân thủ giới hạn kích thước và quy tắc encoding. Nếu instrumentation messaging đã hỗ trợ client đang dùng, hãy để instrumentation quản lý propagation thay vì thêm một lớp inject/extract thứ hai.

Với carrier tùy chỉnh, bảo đảm getter đọc đúng giá trị mà setter ghi, giữ được các trường cần thiết và xử lý trường hợp header lặp hoặc thiếu theo quy ước transport. Không serialize toàn bộ đối tượng `Context` vào message; chỉ truyền các trường được propagator định nghĩa.

## 12. Context propagation không phải span links

Propagation truyền context qua carrier để phía nhận tiếp tục hoặc khôi phục ngữ cảnh. Span links ghi quan hệ tham chiếu giữa span hiện tại với một hoặc nhiều `SpanContext` khác. Hai cơ chế thường xuất hiện cùng nhau nhưng giải quyết hai bài toán khác nhau.

| Tình huống | Cách thiết kế thường phù hợp |
|---|---|
| HTTP request đồng bộ từ Order sang Payment | Inject/extract context để server span tiếp tục trace bằng parent từ xa |
| Consumer xử lý một message theo luồng tiếp nối | Propagate message context và tạo span với parent phù hợp |
| Consumer xử lý batch từ nhiều trace | Extract từng message context, tạo span batch và thêm links tới các nguồn |
| Job nền độc lập cần truy về request đã lập lịch | Lưu context nguồn theo định dạng phù hợp và thêm link vào root span của job |

Không dùng links để che giấu lỗi inject/extract trong một lời gọi HTTP đồng bộ cần parent–child. Ngược lại, không ép batch nhiều nguồn vào một parent duy nhất chỉ vì carrier có thể chứa nhiều header. Hãy xác định đúng mô hình nhân quả trước khi chọn cách tạo span.

## 13. Trust boundary và bảo vệ metadata

Trace headers và baggage thường đến từ bên ngoài tiến trình. Một client không đáng tin cậy có thể gửi traceparent giả, baggage lớn hoặc giá trị được thiết kế để gây áp lực lên log và backend. Propagator xử lý định dạng theo chuẩn nhưng không biến metadata đầu vào thành dữ liệu đã được xác thực.

Ở ranh giới hệ thống, cần cân nhắc:

- Chỉ chấp nhận propagation headers cần thiết từ các nguồn được phép.
- Loại bỏ hoặc ghi đè metadata không đáng tin cậy nếu chính sách bảo mật yêu cầu bắt đầu trace mới ở biên tin cậy.
- Giới hạn tổng kích thước header và số lượng baggage entries.
- Không dùng baggage làm căn cứ xác thực, phân quyền hoặc chọn tenant có quyền truy cập.
- Không đưa secrets hoặc dữ liệu cá nhân vào trace headers.
- Tránh ghi nguyên văn toàn bộ header vào access log.
- Giữ trace context và baggage qua gateway chỉ khi chính sách trust cho phép.

Nếu gateway tạo trace mới tại biên tin cậy, có thể ghi nhận mối liên hệ với context đầu vào theo chính sách quan sát, nhưng cần tránh tin cậy trace ID do client tùy ý cung cấp. Quyết định này thuộc thiết kế bảo mật và tracing của hệ thống, không phải một thiết lập chung áp dụng cho mọi ứng dụng.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Downstream tạo trace mới | Client không inject hoặc server không extract | Kiểm tra `traceparent` qua từng hop và instrumentation đã bật |
| Chỉ có trace ID nhưng không có baggage | Baggage propagator chưa được cấu hình hoặc key không nằm trong context | Kiểm tra composite propagator và `Baggage.current()` |
| Header không xuất hiện | Carrier setter không được gọi đúng hoặc request đã được tạo trước khi inject | Kiểm tra thứ tự inject và API header của client |
| Extract trả context không hợp lệ | Header thiếu, sai định dạng hoặc bị gateway xóa | Kiểm tra giá trị nhận thực tế và propagator chuẩn |
| Trace bị nhân đôi | Agent và code thủ công cùng inject/extract hoặc cùng tạo span | Kiểm tra instrumentation tự động trước khi thêm code |
| Context bị mất sau khi đổi thread | Task không được bọc hoặc framework không truyền context | Kiểm tra executor/reactive context và instrumentation tương ứng |
| Baggage không tới dịch vụ đích | Propagator không có trong cấu hình hoặc middleware xóa header | Kiểm tra `OTEL_PROPAGATORS`, carrier fields và gateway |
| Header quá lớn | Baggage chứa quá nhiều hoặc giá trị dài | Giới hạn entries, kích thước và phạm vi truyền |
| Trace từ client bên ngoài được tin cậy không phù hợp | Trust boundary chưa được xác định | Xem xét chính sách extract, restart trace và lọc metadata |

## 15. Kiểm thử inject/extract

Một bài kiểm thử round-trip giúp xác nhận propagator ghi và đọc đúng carrier:

1. Tạo một SDK kiểm thử có `W3CTraceContextPropagator` và `W3CBaggagePropagator`.
2. Tạo span và đặt span thành current trong một scope.
3. Đặt một baggage entry không nhạy cảm vào context.
4. Gọi `inject()` vào map hoặc carrier giả lập.
5. Xác nhận các trường cần thiết xuất hiện trong carrier theo `fields()` của propagator.
6. Gọi `extract()` từ carrier vào context mới.
7. Xác nhận `SpanContext` được khôi phục có cùng trace ID, span ID và flags cần thiết.
8. Xác nhận baggage key/value được khôi phục đúng.
9. Thử header thiếu, sai định dạng, key viết hoa/thường khác nhau và baggage vượt giới hạn.

Ngoài unit test, cần integration test qua HTTP client/server hoặc message broker thực tế. Xác nhận middleware và gateway giữ headers, span phía nhận có parent phù hợp và context được khôi phục trong toàn bộ lifecycle. Nếu dùng Java Agent, test trên đúng agent version và thư viện đang triển khai vì hành vi tự động phụ thuộc instrumentation được hỗ trợ.

## 16. Quy trình chẩn đoán propagation trong production

Khi trace bị đứt giữa hai dịch vụ, có thể lần theo đường truyền:

1. Xác định span client hoặc producer ở dịch vụ gửi.
2. Kiểm tra propagator đang cấu hình trong `OpenTelemetry` instance và carrier có được inject trước khi gửi không.
3. Kiểm tra gateway, proxy hoặc broker có giữ lại trace headers không.
4. Kiểm tra phía nhận có extract bằng cùng chuẩn và tạo span với context đã extract không.
5. Xác nhận span phía nhận có trace ID và parent span ID tương ứng.
6. Nếu trace tiếp tục nhưng baggage thiếu, kiểm tra riêng baggage propagator và giá trị trong context.
7. Nếu lỗi chỉ xảy ra ở async callback hoặc thread pool, kiểm tra context propagation qua thread boundary.
8. Nếu dữ liệu từ client ngoài không đáng tin cậy, kiểm tra chính sách trust boundary.

Đừng chỉ kiểm tra xem header `traceparent` có tồn tại ở request đầu tiên. Hãy kiểm tra qua từng hop, vì một proxy hoặc adapter có thể loại bỏ header ở giữa luồng. Với messaging, xác nhận header được ghi vào đúng message đang publish và consumer đọc đúng message nhận được.

## 17. Nguyên tắc thiết kế

`ContextPropagators` xác định propagator mà OpenTelemetry instance sử dụng; `TextMapPropagator` cung cấp API inject/extract qua carrier key-value; `TextMapSetter` và `TextMapGetter` nối API đó với HTTP headers, message headers hoặc carrier tùy chỉnh. Dùng propagator chuẩn W3C cho trace context và baggage khi phù hợp, kết hợp chúng trong một cấu hình thống nhất và để instrumentation tự động xử lý những thư viện đã được hỗ trợ.

Khi tự tích hợp transport, inject ở phía gửi và extract ở phía nhận trước khi tạo span. Giữ context qua các ranh giới thread/asynchronous bằng cơ chế tương thích, phân biệt propagation với span links và áp dụng chính sách trust cho metadata bên ngoài. Nhờ đó, traces và baggage có thể đi xuyên các dịch vụ Java/Spring Boot trong khi vẫn giữ được quan hệ xử lý và giới hạn dữ liệu được truyền.
