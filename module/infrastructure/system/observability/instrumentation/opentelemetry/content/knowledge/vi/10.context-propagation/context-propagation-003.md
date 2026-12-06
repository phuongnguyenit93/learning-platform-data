# Chèn (inject) và trích xuất (extract) ngữ cảnh qua ranh giới

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao trace context phải được truyền qua ranh giới HTTP, RPC và messaging.
- Phân biệt inject/extract với việc tạo span và export telemetry.
- Mô tả vai trò của `TextMapPropagator`, `TextMapSetter` và `TextMapGetter` trong OpenTelemetry Java.
- Áp dụng W3C Trace Context (`traceparent`, `tracestate`) và W3C Baggage đúng mục đích.
- Tích hợp propagation tự động bằng Java agent hoặc thực hiện thủ công qua OpenTelemetry API.
- Kiểm soát trust boundary, dữ liệu baggage và sampling khi nhận context từ hệ thống khác.
- Kiểm thử trace xuyên dịch vụ và chẩn đoán lỗi propagation.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Khi một request đi từ `orders-api` sang `inventory-api`, hai tiến trình cần chia sẻ thông tin nhận diện trace để các span ở hai dịch vụ được hiển thị trong cùng một trace.

Trong cùng một tiến trình, OpenTelemetry dùng `Context` để giữ current span và các giá trị liên quan. Khi request vượt qua ranh giới tiến trình, Context không tự đi theo lời gọi mạng. Ứng dụng phải serialize phần ngữ cảnh cần thiết vào carrier, chẳng hạn HTTP headers hoặc message headers. Bên nhận đọc carrier và khôi phục ngữ cảnh. Hai thao tác đó lần lượt gọi là **inject** và **extract**.

Propagation chỉ truyền metadata liên kết công việc. Nó không gửi span đã thu thập đến backend và cũng không tự tạo span mới. Instrumentation hoặc mã ứng dụng vẫn chịu trách nhiệm tạo span ở mỗi service; exporter và Collector chịu trách nhiệm vận chuyển telemetry đến nơi lưu trữ.

## 1. Vì sao cần inject và extract?

Giả sử `web-api` nhận một request, sau đó gọi `orders-api`, rồi `orders-api` gọi `inventory-api`. Mỗi dịch vụ chạy trong một process riêng. Nếu không truyền trace context, mỗi dịch vụ có thể tạo một trace độc lập. Người vận hành sẽ thấy các đoạn telemetry riêng lẻ và phải tự suy luận chúng thuộc cùng một request.

Khi propagation hoạt động:

1. `web-api` có một current span và inject context của span đó vào HTTP request gửi đi.
2. `orders-api` extract context từ HTTP headers.
3. Server instrumentation của `orders-api` tạo span dựa trên context vừa extract.
4. Khi `orders-api` gọi `inventory-api`, client instrumentation tiếp tục inject context của span hiện tại.
5. `inventory-api` extract context và tạo span tiếp nối trace.

Trace ID được giữ xuyên các dịch vụ; mỗi span vẫn có span ID riêng. Nhờ đó, backend có thể hiển thị các span theo quan hệ cha-con hoặc link.

```mermaid
sequenceDiagram
    participant A as web-api
    participant B as orders-api
    participant C as inventory-api
    A->>B: HTTP request + traceparent
    Note over B: Extract context, create server span
    B->>C: HTTP request + updated traceparent
    Note over C: Extract context, create server span
    C-->>B: HTTP response
    B-->>A: HTTP response
```

Header ở mỗi bước mang context của span gửi tương ứng. Trace ID được giữ nguyên, còn parent span ID thay đổi khi một span mới được tạo.

## 2. Carrier và TextMapPropagator

### 2.1. Carrier là gì?

Carrier là nơi chứa dữ liệu propagation khi đi qua một ranh giới. Carrier thường là một cấu trúc key-value:

- HTTP request/response headers.
- Message headers của Kafka, RabbitMQ hoặc JMS.
- Metadata của gRPC.
- Một map hoặc object do framework cung cấp.

Carrier không nhất thiết là `Map<String, String>`. OpenTelemetry không cần biết chi tiết cách framework lưu headers; nó tương tác với carrier thông qua getter và setter do ứng dụng hoặc instrumentation cung cấp.

### 2.2. TextMapSetter và TextMapGetter

Trong OpenTelemetry Java:

- `TextMapSetter<C>` ghi một key-value vào carrier kiểu `C` khi inject.
- `TextMapGetter<C>` đọc value và liệt kê keys từ carrier kiểu `C` khi extract.
- `TextMapPropagator` điều phối việc inject/extract theo một định dạng propagation.

Một propagator có thể xử lý trace context, baggage hoặc kết hợp nhiều định dạng. Ứng dụng nên dùng propagator được cấu hình bởi SDK/agent thay vì tự parse header theo cách riêng.

### 2.3. Luồng inject/extract tổng quát

```text
Sender                                  Receiver
------                                  --------
Context.current()                       Incoming carrier
       |                                      |
       v                                      v
TextMapPropagator.inject(...)          TextMapPropagator.extract(...)
       |                                      |
       v                                      v
Carrier headers/message metadata        Extracted Context
       |                                      |
       v                                      v
Send request/message                    Create server/consumer span
```

Inject đọc context hiện tại và ghi các trường cần truyền vào carrier. Extract đọc carrier và trả về một Context mới; muốn dùng context đó làm current, ứng dụng cần kích hoạt nó bằng Scope hoặc truyền nó làm parent khi tạo span.

## 3. W3C Trace Context

W3C Trace Context là định dạng phổ biến để truyền thông tin trace qua HTTP và các carrier khác. Hai header chính là:

| Header | Vai trò |
|---|---|
| `traceparent` | Mang trace ID, parent span ID và trace flags. |
| `tracestate` | Mang trạng thái mở rộng do vendor hoặc hệ thống tracing sử dụng, theo định dạng W3C. |

### 3.1. Cấu trúc `traceparent`

Một giá trị `traceparent` phiên bản `00` có dạng:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các thành phần:

1. `00`: version của định dạng header.
2. `4bf92f3577b34da6a3ce929d0e0e4736`: trace ID gồm 32 ký tự hex.
3. `00f067aa0ba902b7`: parent span ID gồm 16 ký tự hex.
4. `01`: trace flags; bit sampled được biểu diễn trong byte flags này.

Trace ID và span ID không được là toàn số 0. Header phải tuân thủ định dạng và quy tắc validation của W3C. Không tự nối chuỗi hoặc thay parent span ID bằng tay; hãy để propagator xử lý.

### 3.2. `tracestate`

`tracestate` cho phép vendor truyền trạng thái bổ sung theo các member có quy tắc đặt tên và kích thước của W3C. Ứng dụng thông thường không cần tự tạo hoặc sửa `tracestate`. Hãy bảo toàn nó qua các ranh giới khi propagator hỗ trợ và không dùng nó để truyền dữ liệu nghiệp vụ tùy ý.

### 3.3. Trace flags và sampling

Trace flags có bit sampled để biểu thị quyết định sampling được truyền trong trace context. Với parent-based sampler, quyết định từ remote parent có thể ảnh hưởng đến việc ghi span con. Vì vậy, context nhận từ bên ngoài có thể tác động đến lượng telemetry được ghi.

Không xem sampled flag là cơ chế bảo mật hoặc bằng chứng request đáng tin cậy. Sampling policy phải được thiết kế phù hợp với trust boundary và yêu cầu vận hành. Tail sampling ở Collector có thể đưa ra quyết định dựa trên toàn trace sau khi nhận đủ các span, nhưng vẫn cần kiến trúc đảm bảo các span cùng trace đến đúng nơi xử lý.

## 4. W3C Baggage

Baggage là tập key-value có thể được truyền cùng trace context qua các service boundary. Nó phù hợp cho metadata nhỏ cần đi theo request qua nhiều dịch vụ, ví dụ một nhóm phân loại đã được cho phép hoặc mã phiên bản quy trình.

Ví dụ header minh họa:

```http
baggage: tenant-tier=gold,workflow=checkout-v2
```

Baggage khác span attributes:

| Baggage | Span attributes |
|---|---|
| Được inject/extract qua ranh giới nếu propagator hỗ trợ. | Gắn vào span cụ thể trong telemetry. |
| Theo request/context và có thể được nhiều dịch vụ đọc. | Mô tả một span hoặc thao tác. |
| Có thể làm tăng header size và được gửi đến downstream services. | Được export cùng span theo sampling và processor. |
| Cần kiểm soát key/value, trust và quyền riêng tư. | Cần kiểm soát cardinality, kích thước và dữ liệu nhạy cảm. |

Baggage không tự động trở thành span attribute trong mọi cấu hình. Nếu cần ghi một baggage member lên span, phải dùng cơ chế instrumentation hoặc span processor được cấu hình rõ ràng và chỉ chọn các key an toàn.

### 4.1. Không dùng Baggage làm nơi chứa bí mật

Baggage có thể đi qua nhiều dịch vụ, proxy, gateway và log trung gian. Không đưa password, access token, session cookie, email, số điện thoại hoặc payload cá nhân vào baggage. Không dùng baggage để quyết định quyền truy cập hoặc thay thế xác thực.

Giới hạn số lượng key, kích thước value và tổng header size. Chỉ cho phép các key đã được thống nhất; lọc hoặc xóa baggage không được tin cậy ở ingress nếu cần.

## 5. Cấu hình propagator trong OpenTelemetry Java

OpenTelemetry Java có các propagator cho W3C Trace Context và W3C Baggage. Có thể kết hợp chúng bằng composite propagator.

Ví dụ cấu hình rõ ràng khi tự tạo SDK:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()));

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(propagators)
    // Configure tracer, meter and logger providers here.
    .build();
```

Đoạn mã minh họa cách gắn composite propagator vào SDK; ứng dụng cần cấu hình các provider và exporter theo môi trường. Java agent hoặc SDK autoconfigure có thể đã cấu hình propagator mặc định. Trước khi tự ghi đè, hãy kiểm tra cấu hình hiện tại và danh sách propagator được phiên bản đang dùng hỗ trợ.

Với Java agent, có thể cấu hình danh sách propagator bằng `OTEL_PROPAGATORS` trong các phiên bản hỗ trợ. Giá trị thường gặp gồm `tracecontext`, `baggage` và `b3`; danh sách mặc định và hỗ trợ cụ thể phải được xác nhận theo phiên bản agent. Chỉ bật định dạng cần tương tác với hệ thống xung quanh.

## 6. Inject thủ công vào HTTP request

Trong ứng dụng đã dùng Java agent hoặc HTTP instrumentation được hỗ trợ, inject/extract thường diễn ra tự động. Nếu tự tích hợp một transport hoặc HTTP client chưa được instrument, có thể dùng `TextMapPropagator`.

Ví dụ carrier là `Map<String, String>`:

```java
Map<String, String> headers = new HashMap<>();

TextMapSetter<Map<String, String>> setter = Map::put;

TextMapPropagator propagator = openTelemetry.getPropagators()
    .getTextMapPropagator();

propagator.inject(Context.current(), headers, setter);

httpClient.send(request.withHeaders(headers));
```

Ví dụ giả định `openTelemetry` và `httpClient` đã được cấu hình, còn `request.withHeaders(...)` là API minh họa của HTTP client. Trong ứng dụng thực tế, setter cần ghi vào đúng header collection của client. Hãy inject context trong lúc span client hiện hành đã được kích hoạt để downstream nhận đúng parent span.

### 6.1. Tạo client span trước khi inject

Nếu muốn trace thể hiện lời gọi HTTP đi, client span nên được tạo và kích hoạt trước khi inject. Khi đó `Context.current()` chứa client span; downstream server span có thể trở thành child của client span.

```java
Span clientSpan = tracer.spanBuilder("GET inventory-api/items/{sku}")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();

try (Scope scope = clientSpan.makeCurrent()) {
    Map<String, String> headers = new HashMap<>();
    propagator.inject(Context.current(), headers, Map::put);
    return httpClient.get(inventoryUrl, headers);
} catch (RuntimeException error) {
    clientSpan.recordException(error);
    clientSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    clientSpan.end();
}
```

Đây là ví dụ rút gọn; trong production nên dùng instrumentation HTTP client có sẵn nếu thư viện được hỗ trợ, vì instrumentation đó còn xử lý span name, semantic conventions, status và lỗi giao thức.

## 7. Extract từ HTTP request ở service nhận

Bên nhận dùng getter để đọc headers và gọi `extract`. Ví dụ carrier vẫn là `Map<String, String>`:

```java
TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

Context extracted = propagator.extract(Context.root(), headers, getter);

Span serverSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setParent(extracted)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    return orderService.submit(request);
} finally {
    serverSpan.end();
}
```

Trong server framework thực tế, instrumentation thường tự extract context và tạo server span. Ví dụ trên mô tả nguyên tắc cho một transport tự xây dựng; không thêm manual server span nếu agent/framework đã tạo span cho cùng request.

`Context.root()` làm context nền để extract. Nếu ứng dụng có một context nền hợp lệ cần giữ lại, có thể truyền context đó theo thiết kế; không dùng current context của một request khác làm base cho request mới.

## 8. Propagation qua messaging

HTTP headers không phải carrier duy nhất. Với Kafka, RabbitMQ hoặc JMS, trace context thường được lưu trong message headers.

### 8.1. Producer inject

Trước khi gửi message, producer instrumentation hoặc mã ứng dụng inject context vào message headers. Context nên là context hiện hành của producer span.

```java
Map<String, String> messageHeaders = new HashMap<>();
propagator.inject(Context.current(), messageHeaders, Map::put);
messageBroker.publish("orders.created", payload, messageHeaders);
```

`messageBroker.publish(...)` là API minh họa. Với broker thật, setter phải chuyển key-value thành header format của broker; một số broker dùng byte array thay cho String.

### 8.2. Consumer extract

Consumer đọc headers, extract context rồi tạo consumer/process span. Nếu instrumentation broker đã làm việc này, không tạo span consumer thứ hai.

```java
Context messageContext = propagator.extract(
    Context.root(), messageHeaders, messageHeaderGetter);

Span consumerSpan = tracer.spanBuilder("orders.created process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(messageContext)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    orderHandler.handle(payload);
} finally {
    consumerSpan.end();
}
```

Đây là mô hình một message với một parent context. Khi xử lý batch gồm nhiều message thuộc các trace khác nhau, một span không thể có nhiều parent. Khi đó có thể tạo span xử lý batch với links đến các `SpanContext` nguồn.

### 8.3. Retry và dead-letter queue

Khi message được retry hoặc chuyển sang dead-letter queue, cần quyết định context nào tiếp tục được truyền. Có thể giữ trace context của lần xử lý ban đầu và bổ sung span/event mô tả retry, hoặc tạo một trace mới có link đến context ban đầu nếu công việc đã tách rời. Không ghi đè trace headers bằng dữ liệu không rõ nguồn và không để retry tạo chuỗi parent vô hạn khó đọc.

## 9. Propagation qua RPC và framework Java

Với gRPC, metadata của RPC đóng vai trò carrier. Instrumentation gRPC có thể tự inject/extract W3C Trace Context hoặc propagator được cấu hình. Nếu tự triển khai interceptor, dùng `TextMapPropagator` với getter/setter tương ứng metadata và tránh parse `traceparent` bằng tay.

Với Spring Boot:

- Spring MVC và HTTP client có thể được Java agent hoặc instrumentation Spring hỗ trợ tự động.
- WebClient/WebFlux cần propagation phù hợp với reactive context và phiên bản instrumentation.
- Kafka, RabbitMQ và JMS cần instrumentation đúng broker/client version hoặc adapter propagation riêng.
- `@Async`, executor và CompletableFuture là ranh giới trong tiến trình; cần in-process context propagation. Không inject HTTP headers cho một tác vụ chỉ đổi thread trong cùng JVM.

Hãy kiểm tra danh sách instrumentation được hỗ trợ của Java agent và framework đang dùng trước khi viết adapter thủ công. Một số thư viện có API hook riêng và không dùng cùng carrier abstraction như HTTP.

## 10. Baggage trong Java

OpenTelemetry Java cung cấp Baggage API để tạo và đọc các key-value gắn với Context.

Ví dụ tạo baggage:

```java
Baggage baggage = Baggage.builder()
    .put("workflow", "checkout-v2")
    .put("tenant-tier", "gold")
    .build();

Context contextWithBaggage = baggage.storeInContext(Context.current());

try (Scope scope = contextWithBaggage.makeCurrent()) {
    callDownstreamService();
}
```

Khi W3C Baggage propagator được cấu hình, inject context hiện hành có thể đưa các baggage member được phép vào header `baggage`. Ở service nhận, extract khôi phục baggage vào context.

### 10.1. Đọc baggage

```java
Baggage baggage = Baggage.current();
String workflow = baggage.getEntryValue("workflow");
```

Giá trị có thể không tồn tại; xử lý `null` hoặc dùng default phù hợp. Không giả định mọi request đều mang baggage hoặc mọi upstream đều đáng tin cậy.

### 10.2. Baggage không phải metadata nội bộ miễn phí

Mỗi lần inject, baggage có thể được gửi đến downstream. Baggage lớn làm tăng header size, ảnh hưởng proxy và có thể vượt giới hạn của gateway. Chỉ truyền những key có ích, đặt giới hạn kích thước và không sao chép toàn bộ request metadata vào baggage.

Không dùng baggage để truyền thông tin xác thực, quyền truy cập hoặc dữ liệu cá nhân. Nếu baggage đến từ internet hoặc một tenant không đáng tin cậy, cần lọc/allow-list trước khi truyền tiếp.

## 11. Trust boundary và bảo mật propagation

Trace headers và baggage là dữ liệu đầu vào từ hệ thống khác. Chúng hữu ích cho observability nhưng không được xem là nguồn xác thực.

Các nguyên tắc:

- Không dùng trace ID, sampled flag hoặc baggage để cấp quyền truy cập.
- Xác định ingress nào được phép giữ remote parent và ingress nào cần bắt đầu trace mới hoặc áp dụng policy riêng.
- Giới hạn baggage keys bằng allow-list; xóa các key không được phép trước khi forward.
- Không ghi token, cookie, email, số điện thoại hoặc payload nhạy cảm vào baggage.
- Giới hạn header size và xử lý header malformed theo cách an toàn.
- Tránh cho phép client tùy ý ép sampling rate bằng trace flags; cấu hình sampler phù hợp trust boundary.
- Không log toàn bộ headers chứa credentials hoặc dữ liệu nhạy cảm.

Propagator chuẩn sẽ kiểm tra định dạng và bỏ qua context không hợp lệ theo hành vi của implementation. Tuy nhiên, validation cú pháp không đồng nghĩa dữ liệu đến từ nguồn đáng tin cậy. Chính sách tin cậy phải được thực hiện ở gateway, middleware hoặc instrumentation layer.

## 12. Sampling và propagation

Trace context có trace flags, trong đó có sampled bit. Khi downstream nhận context, sampler kiểu parent-based có thể tuân theo quyết định của parent. Điều này giúp các service trong cùng trace nhất quán hơn.

Một số lưu ý:

- Nếu upstream không sample trace, downstream parent-based sampler thường không ghi span con theo chính sách tương ứng.
- Nếu upstream sample, downstream có thể tiếp tục ghi span để trace không bị đứt.
- Head sampling quyết định sớm, thường dựa trên context và thuộc tính sẵn có lúc bắt đầu.
- Tail sampling quyết định sau khi Collector quan sát trace; cần gom các span cùng trace và cấu hình tài nguyên phù hợp.
- Baggage không nên được dùng làm cơ chế tùy tiện để thay đổi sampling policy.

Trong hệ thống có nhiều trust domain, cần quyết định có chấp nhận remote sampled flag hay không. Chính sách này phụ thuộc gateway và yêu cầu chi phí/điều tra; không nên mặc định mọi client bên ngoài đều có quyền yêu cầu hệ thống ghi toàn bộ trace.

## 13. Các lỗi propagation thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mỗi service có trace ID khác nhau | Header không được inject, bị proxy xóa hoặc receiver không extract. | Kiểm tra `traceparent` trên request đi và đến. |
| Trace ID giống nhưng parent-child sai | Inject trước khi client span trở thành current hoặc dùng context cũ. | Kiểm tra thời điểm tạo/kích hoạt client span và parent span ID. |
| Downstream không có span | Instrumentation không bật, sampler không ghi hoặc request không đến service. | Kiểm tra agent logs, sampler, server instrumentation và exporter. |
| Baggage không xuất hiện | Propagator chưa bật `baggage`, key bị lọc hoặc carrier không giữ header. | Kiểm tra `OTEL_PROPAGATORS`, header và cấu hình allow-list. |
| HTTP 431 hoặc request bị từ chối | Headers quá lớn, thường do baggage hoặc metadata dư thừa. | Đo kích thước headers; giảm key/value và giới hạn baggage. |
| Trace bị đứt qua messaging | Producer không inject hoặc consumer không extract message headers. | Kiểm tra header encoding của broker và instrumentation version. |
| Trace bị chia sau gRPC | Metadata propagation chưa được cấu hình hoặc interceptor không chạy. | Kiểm tra gRPC metadata và client/server interceptors. |
| Lượng trace tăng bất thường | Remote sampled flag được tin cậy quá rộng hoặc sampler cấu hình sai. | Kiểm tra trust boundary và parent-based sampling policy. |

## 14. Kiểm thử inject/extract trong Java

Kiểm thử nên xác minh dữ liệu được ghi vào carrier và context được khôi phục đúng ở phía nhận.

### 14.1. Unit test với Map carrier

Một test cơ bản có thể:

1. Tạo span và kích hoạt span làm current.
2. Inject context vào `Map<String, String>` bằng setter.
3. Xác nhận `traceparent` xuất hiện và có định dạng hợp lệ.
4. Extract map vào `Context.root()` bằng getter.
5. Tạo span mới với extracted context làm parent.
6. Xác nhận trace ID giữ nguyên và parent span ID bằng span ID đã inject.

Không nên kiểm tra chuỗi `traceparent` bằng cách tự viết parser trong production code. Trong test, có thể kiểm tra header tồn tại và xác minh context sau extract thông qua API OpenTelemetry.

### 14.2. Integration test HTTP

Chạy hai service thử nghiệm. Gửi request qua service A đến service B và kiểm tra:

- Server span của A và client span của A có cùng trace ID.
- Server span của B có trace ID tương ứng.
- Parent span ID của B tham chiếu đến client span của A khi mô hình instrumentation sử dụng quan hệ cha-con đó.
- Resource `service.name` khác nhau theo service, còn trace ID được giữ xuyên suốt.

### 14.3. Integration test messaging

Gửi message có trace context trong headers; consumer extract và tạo span xử lý. Xác minh trace ID, parent hoặc links theo mô hình đã chọn. Kiểm tra retry và dead-letter flow không làm mất hoặc ghi đè context ngoài dự kiến.

### 14.4. Kiểm thử trust boundary

Gửi baggage có key được cho phép và key bị cấm. Xác minh ingress chỉ forward key nằm trong allow-list. Thử traceparent malformed, baggage quá lớn và header chứa dữ liệu không hợp lệ; ứng dụng phải xử lý an toàn và không log bí mật.

## 15. Quy trình triển khai cho Java/Spring Boot

1. **Kiểm kê ranh giới.** Liệt kê HTTP, RPC, messaging và các transport mà request đi qua.
2. **Chọn propagator.** Dùng W3C Trace Context và chỉ bật baggage khi có nhu cầu cụ thể; thêm định dạng khác chỉ khi hệ thống tích hợp yêu cầu.
3. **Xác định instrumentation owner.** Kiểm tra Java agent hoặc framework đã tự inject/extract chưa.
4. **Bổ sung thủ công khi cần.** Dùng `TextMapPropagator` với getter/setter đúng carrier; không parse header bằng tay.
5. **Thiết kế baggage policy.** Allow-list key, giới hạn kích thước và loại dữ liệu nhạy cảm.
6. **Thiết kế trust và sampling.** Quyết định cách xử lý remote parent và sampled flag tại ingress.
7. **Kiểm thử xuyên dịch vụ.** Xác minh trace ID, parent span ID, links và resource của từng service.
8. **Theo dõi vận hành.** Kiểm tra header size, propagation failures, sampling rate và exporter/Collector pipeline.

## 16. Những nhầm lẫn thường gặp

- **Inject gửi span đến backend.** Inject chỉ ghi context metadata vào carrier; exporter mới gửi telemetry.
- **Extract tự tạo server span.** Extract chỉ trả Context; instrumentation hoặc mã ứng dụng tạo span dựa trên context đó.
- **Traceparent là toàn bộ telemetry.** Nó chỉ mang trace ID, parent span ID và flags; không chứa span attributes hoặc event.
- **Baggage giống span attributes.** Baggage được truyền qua boundary; span attributes mô tả span cụ thể.
- **Baggage là nơi an toàn để gửi tenant/user secrets.** Baggage có thể được forward đến nhiều dịch vụ và không phải kênh xác thực.
- **Mọi HTTP client cần tự inject bằng code.** Java agent hoặc instrumentation framework thường đã làm việc này cho thư viện được hỗ trợ.
- **Context propagation trong executor và propagation qua HTTP là một việc.** Executor cần in-process context wrapping; HTTP cần inject/extract qua carrier.
- **Remote sampled flag luôn đáng tin.** Sampling decision từ remote context cần được xem xét theo trust boundary.

## 17. Checklist tự đánh giá

- [ ] Tôi giải thích được inject, extract và carrier.
- [ ] Tôi biết vai trò của `TextMapPropagator`, `TextMapSetter` và `TextMapGetter`.
- [ ] Tôi hiểu cấu trúc và vai trò của `traceparent` và `tracestate`.
- [ ] Tôi phân biệt W3C Baggage với span attributes.
- [ ] Tôi biết Java agent có thể tự propagation cho instrumentation được hỗ trợ.
- [ ] Tôi có thể inject/extract thủ công bằng carrier phù hợp khi cần.
- [ ] HTTP, RPC và messaging đều truyền context qua đúng metadata.
- [ ] Tôi giới hạn baggage keys, kích thước và dữ liệu nhạy cảm.
- [ ] Tôi có trust policy cho remote parent và sampled flag.
- [ ] Tôi kiểm thử trace ID, parent span ID và links qua nhiều dịch vụ.

## Kết luận

Inject và extract nối ngữ cảnh tracing qua các ranh giới tiến trình. `TextMapPropagator` dùng setter để ghi context vào carrier ở phía gửi và getter để khôi phục context ở phía nhận. W3C Trace Context mang trace ID, parent span ID và flags; W3C Baggage truyền metadata nhỏ đã được cho phép. Trong Java/Spring Boot, Java agent thường xử lý propagation tự động cho thư viện được hỗ trợ, còn `TextMapPropagator` giúp tích hợp transport riêng. Cần tách propagation khỏi việc tạo span và export telemetry, đồng thời kiểm soát trust boundary, baggage, sampling và header size. Khi inject/extract được kiểm thử đầu cuối, trace có thể theo request xuyên HTTP, RPC và messaging để hỗ trợ chẩn đoán toàn hệ thống.
