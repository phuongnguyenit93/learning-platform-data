# Truyền ngữ cảnh qua HTTP, gRPC và thuộc tính thông điệp

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách OpenTelemetry truyền trace context qua ranh giới tiến trình bằng propagator và carrier.
- Mô tả cách W3C Trace Context được truyền trong HTTP headers.
- Phân biệt HTTP headers với gRPC metadata và áp dụng cùng một mô hình inject/extract.
- Truyền context qua message headers hoặc thuộc tính metadata của message broker.
- Cấu hình TextMapPropagator trong ứng dụng Java/Spring Boot và viết adapter cho carrier riêng.
- Phân biệt parent context với span links khi xử lý message đơn, fan-out hoặc batch.
- Kiểm tra propagation xuyên dịch vụ và bảo vệ hệ thống khỏi baggage hoặc context không đáng tin cậy.

## 1. Vì sao phải truyền context qua ranh giới dịch vụ?

Trong một ứng dụng đơn tiến trình, OpenTelemetry Context có thể được kích hoạt trên thread để các thư viện tạo span con và ghi log có trace ID tương ứng. Nhưng khi một dịch vụ gọi dịch vụ khác qua HTTP hoặc gRPC, hay gửi message qua broker, công việc đã vượt qua ranh giới JVM. Context trong bộ nhớ của tiến trình gửi không tự xuất hiện trong tiến trình nhận.

Nếu không truyền context, mỗi dịch vụ có thể tạo trace riêng. Backend vẫn nhận được các span, nhưng khó biết chúng thuộc cùng một yêu cầu nghiệp vụ. Khi truyền context đúng cách, dịch vụ nhận có thể tiếp tục trace đã bắt đầu ở dịch vụ gửi, tạo quan hệ cha-con hoặc liên kết (link) theo mô hình xử lý.

Ví dụ một yêu cầu tạo đơn hàng:

~~~text
Client
  |
  v
order-service
  |  HTTP: traceparent / tracestate
  v
inventory-service
  |  gRPC metadata
  v
warehouse-service
  |
  |  message headers
  v
shipment-worker
~~~

Mỗi ranh giới truyền thông cần chuyển một phần ngữ cảnh từ tiến trình này sang tiến trình khác. Với HTTP và gRPC, ngữ cảnh thường được đặt trong headers hoặc metadata. Với message broker, ngữ cảnh thường được đặt trong headers hoặc message attributes để consumer có thể đọc khi nhận message.

## 2. Các khái niệm: propagator, carrier, inject và extract

OpenTelemetry tách logic định dạng context khỏi loại phương tiện truyền thông. Nhờ đó, cùng một propagator có thể làm việc với HTTP headers, gRPC metadata hoặc message headers thông qua adapter tương ứng.

Các khái niệm chính:

- **Context:** ngữ cảnh hiện hành trong tiến trình, thường chứa span hiện hành và các giá trị context khác.
- **Propagator:** thành phần mã hóa thông tin cần truyền vào carrier và giải mã thông tin đó ở phía nhận.
- **Carrier:** cấu trúc chứa các trường truyền qua ranh giới, ví dụ HTTP headers, gRPC Metadata hoặc message headers.
- **Inject:** đọc thông tin từ Context và ghi vào carrier trước khi gửi.
- **Extract:** đọc các trường từ carrier ở phía nhận và tạo Context để xử lý tiếp.
- **TextMapSetter:** adapter cho phép propagator ghi một cặp key-value vào carrier.
- **TextMapGetter:** adapter cho phép propagator đọc key-value từ carrier.

Luồng tổng quát:

~~~text
Tiến trình gửi                                  Tiến trình nhận

Context.current()                               Carrier nhận được
      |                                               |
      v                                               v
Propagator.inject(context, carrier)       Propagator.extract(base, carrier)
      |                                               |
      v                                               v
HTTP headers / gRPC metadata / message headers  Context được khôi phục
      |                                               |
      +---------------- mạng / broker ---------------+
                                                      |
                                                      v
                                              Tạo span xử lý tiếp
~~~

Inject thường được thực hiện trong tiến trình gửi ngay trước khi gửi request hoặc message. Extract được thực hiện trong tiến trình nhận trước khi tạo span xử lý. Nếu instrumentation tự động đã làm hai việc này, không cần tự inject hoặc extract thêm cùng một context.

## 3. W3C Trace Context

W3C Trace Context là định dạng phổ biến để truyền thông tin trace giữa các hệ thống tương thích. Hai header chính là:

| Header | Vai trò |
|---|---|
| traceparent | Mang trace ID, parent span ID và trace flags |
| tracestate | Mang thông tin trạng thái bổ sung theo quy ước của các hệ thống tham gia trace |

Một giá trị traceparent có dạng minh họa:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Giá trị này gồm version, trace ID, parent ID và trace flags. Ứng dụng thông thường không nên tự tách chuỗi hoặc tự ghép header. Hãy dùng W3C Trace Context propagator để kiểm tra định dạng, inject và extract theo specification.

Trace ID nhận diện trace xuyên dịch vụ; parent span ID chỉ span cha ở phía gửi; trace flags mang thông tin như quyết định sampled. tracestate cho phép các hệ thống bổ sung thông tin vendor-specific theo định dạng chuẩn. Không tự thêm dữ liệu tùy ý vào tracestate nếu không tuân theo quy tắc của W3C.

### 3.1. Baggage là gì?

Baggage là tập các cặp key-value có thể được truyền cùng context qua nhiều dịch vụ. Nó có thể mang một số metadata phục vụ xử lý xuyên dịch vụ, chẳng hạn mã phân vùng hoặc nhóm xử lý, nếu chính sách cho phép.

Baggage khác span attributes:

- Span attributes gắn với một span cụ thể và được xuất trong trace.
- Baggage được truyền qua các ranh giới dịch vụ và có thể tiếp tục lan truyền qua nhiều thành phần.

Không đưa token, mật khẩu, session cookie, thông tin thanh toán hoặc dữ liệu cá nhân nhạy cảm vào baggage. Chỉ truyền các khóa được allowlist, có kích thước nhỏ và có mục đích rõ ràng. Nếu consumer không cần một trường baggage, hãy tránh truyền tiếp trường đó.

## 4. Truyền context qua HTTP

HTTP thường sử dụng request headers làm carrier. Với W3C Trace Context, propagator ghi các header như traceparent và tracestate; nếu cấu hình baggage propagator, header baggage cũng có thể được sử dụng.

Trong ứng dụng Java/Spring Boot, Java agent hoặc HTTP instrumentation tương thích thường tự inject context vào lời gọi HTTP client và extract context ở HTTP server. Đây là lựa chọn ưu tiên vì instrumentation hiểu vòng đời request, tạo span và truyền context đồng bộ với span đó.

Chỉ cần viết propagation thủ công khi dùng HTTP client/server chưa được instrument, một HTTP stack tùy chỉnh hoặc một carrier riêng.

### 4.1. Inject context vào HTTP headers

Ví dụ dùng Map làm carrier minh họa:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.HashMap;
import java.util.Map;

public class HttpHeaderPropagation {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    public Map<String, String> createOutgoingHeaders(
            OpenTelemetry openTelemetry) {
        Map<String, String> headers = new HashMap<>();
        openTelemetry.getPropagators()
            .getTextMapPropagator()
            .inject(Context.current(), headers, SETTER);
        return headers;
    }
}
~~~

Trong lời gọi thực tế, headers được tạo phải được gắn vào HTTP request trước khi gửi. Map chỉ là carrier minh họa; HTTP client cụ thể có thể dùng kiểu HttpHeaders, builder hoặc một API header khác.

Inject cần chạy khi Context của thao tác gửi đang được kích hoạt. Nếu cần một span client riêng, hãy tạo span đó, kích hoạt nó bằng Scope rồi inject Context hiện hành để request phía nhận nối vào đúng span client.

### 4.2. Extract context từ HTTP headers

Ở phía nhận, TextMapGetter đọc các header. Ví dụ dưới đây dùng Map với cách tra cứu không phân biệt chữ hoa/chữ thường:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;

public class HttpContextExtraction {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.entrySet().stream()
                    .filter(entry -> entry.getKey().equalsIgnoreCase(key))
                    .map(Map.Entry::getValue)
                    .findFirst()
                    .orElse(null);
            }
        };

    public Context extract(
            OpenTelemetry openTelemetry,
            Map<String, String> incomingHeaders) {
        return openTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), incomingHeaders, GETTER);
    }
}
~~~

Context.root() được dùng làm Context nền để tránh vô tình kế thừa context không liên quan từ thread xử lý request. Sau khi extract, server instrumentation hoặc mã tạo span có thể dùng Context nhận được làm parent.

Trong Spring MVC hoặc WebFlux đã được instrument, server instrumentation thường thực hiện extraction trước khi gọi controller. Không extract lại bằng code nghiệp vụ nếu không có một ranh giới truyền thông độc lập cần xử lý.

### 4.3. Tạo span phía server từ Context đã extract

Ví dụ minh họa một server handler tự quản lý instrumentation:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void handle(Context extractedContext) {
    Span serverSpan = tracer.spanBuilder("GET /inventory")
        .setSpanKind(SpanKind.SERVER)
        .setParent(extractedContext)
        .startSpan();

    try (Scope scope = serverSpan.makeCurrent()) {
        loadInventory();
    } finally {
        serverSpan.end();
    }
}
~~~

Trong hệ thống thật, tên span và attributes HTTP phải tuân theo HTTP semantic conventions, chẳng hạn route đã chuẩn hóa, method và response status. Đoạn mã chỉ minh họa vị trí sử dụng Context đã extract.

### 4.4. Những lưu ý riêng của HTTP

- HTTP header names không phân biệt chữ hoa/chữ thường; getter nên xử lý phù hợp với carrier.
- Không ghi đè hoặc xóa các header nghiệp vụ không liên quan khi inject trace context.
- Không tự sửa traceparent để thay trace ID hoặc sampled flag.
- Tránh đưa toàn bộ URL có query string vào span attributes nếu query có thể chứa token hoặc dữ liệu cá nhân.
- Kiểm tra proxy, API gateway và load balancer có giữ lại các header propagation cần thiết không.
- Giới hạn kích thước header; không dùng baggage làm nơi truyền payload lớn.

## 5. Truyền context qua gRPC metadata

gRPC chạy trên HTTP/2 và sử dụng metadata để truyền các trường kèm theo RPC. Về mặt propagation, gRPC metadata đóng vai trò carrier tương tự HTTP headers. W3C Trace Context vẫn có thể dùng các key như traceparent và tracestate; không cần một trace ID format riêng cho gRPC.

Với OpenTelemetry Java agent hoặc gRPC instrumentation tương thích, client và server interceptor thường tự inject/extract context. Nếu tự instrument gRPC hoặc dùng stack chưa được hỗ trợ, có thể tạo adapter TextMapSetter và TextMapGetter cho io.grpc.Metadata.

### 5.1. Adapter cho Metadata

Ví dụ dưới đây minh họa cách đọc và ghi các trường ASCII của W3C Trace Context:

~~~java
import io.grpc.Metadata;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;

public final class GrpcMetadataCarrier {
    private GrpcMetadataCarrier() {}

    public static final TextMapSetter<Metadata> SETTER =
        (carrier, key, value) -> {
            Metadata.Key<String> metadataKey =
                Metadata.Key.of(key, Metadata.ASCII_STRING_MARSHALLER);
            carrier.put(metadataKey, value);
        };

    public static final TextMapGetter<Metadata> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Metadata carrier) {
                return carrier.keys();
            }

            @Override
            public String get(Metadata carrier, String key) {
                Metadata.Key<String> metadataKey =
                    Metadata.Key.of(key, Metadata.ASCII_STRING_MARSHALLER);
                return carrier.get(metadataKey);
            }
        };
}
~~~

W3C Trace Context dùng giá trị văn bản ASCII, phù hợp với ASCII metadata key/value. Metadata key của gRPC phải tuân theo quy tắc tên của gRPC; không dùng các key dành riêng cho giao thức. Các metadata dạng binary có hậu tố -bin cần marshaller nhị phân riêng và không được xử lý như trường text map.

### 5.2. Inject ở gRPC client

Trước khi gọi RPC, tạo Metadata và inject Context hiện hành:

~~~java
Metadata outgoingMetadata = new Metadata();

openTelemetry.getPropagators()
    .getTextMapPropagator()
    .inject(Context.current(), outgoingMetadata, GrpcMetadataCarrier.SETTER);
~~~

Metadata sau đó phải được gắn vào RPC bằng ClientInterceptor hoặc cơ chế attach metadata của gRPC. Đoạn mã chỉ thực hiện inject; nó không tự gắn metadata vào lời gọi stub.

Nếu có client span, hãy kích hoạt span client trước khi inject. Khi đó Context được truyền sẽ mang span client làm ngữ cảnh cha cho server span ở phía nhận.

### 5.3. Extract ở gRPC server

ServerInterceptor có thể đọc metadata đến, extract Context và kích hoạt nó trong phạm vi gọi handler:

~~~java
Context extractedContext = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(
        Context.root(),
        incomingMetadata,
        GrpcMetadataCarrier.GETTER
    );
~~~

Server instrumentation cần dùng Context đã extract để tạo server span hoặc đặt Context vào phạm vi xử lý RPC. Khi server span được kích hoạt, các lời gọi downstream từ handler có thể tiếp tục cùng trace.

### 5.4. Lưu ý khi dùng gRPC

- Gắn metadata propagation tại interceptor phù hợp để tránh lặp code trong từng RPC method.
- Kiểm tra interceptor client và server có chạy đúng thứ tự với interceptor xác thực hoặc retry.
- Không dùng metadata để truyền payload nghiệp vụ lớn; protobuf message vẫn là nơi chứa dữ liệu RPC.
- Không để token xác thực và baggage bị trộn lẫn; credential cần cơ chế bảo mật riêng.
- Kiểm tra giới hạn metadata của gRPC và hạ tầng trung gian.
- Khi dùng retry, xác định mỗi attempt có span riêng hay chỉ một span tổng thể, để trace phản ánh đúng các lần gọi.

## 6. Truyền context qua message headers và thuộc tính thông điệp

Với message broker, producer và consumer không nhất thiết hoạt động đồng thời. Context cần được lưu cùng message để consumer có thể khôi phục khi nhận message sau đó.

Các carrier phổ biến:

- Kafka headers.
- AMQP message properties hoặc headers.
- RabbitMQ headers.
- JMS message properties.
- Attributes hoặc metadata của message trong cloud messaging service.

Không nên đưa traceparent vào payload nghiệp vụ nếu broker cung cấp headers hoặc metadata riêng. Header giúp tách thông tin quan sát khỏi schema dữ liệu nghiệp vụ và cho phép consumer đọc context mà không cần giải mã payload.

### 6.1. Producer inject context vào message

Ví dụ dùng Map làm message headers:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.HashMap;
import java.util.Map;

public class OrderPublisher {
    private static final TextMapSetter<Map<String, String>> SETTER =
        Map::put;

    private final Tracer tracer;
    private final TextMapPropagator propagator;
    private final MessageSender sender;

    public void publish(OrderEvent event) {
        Span producerSpan = tracer.spanBuilder("orders publish")
            .setSpanKind(SpanKind.PRODUCER)
            .startSpan();

        try (Scope scope = producerSpan.makeCurrent()) {
            Map<String, String> headers = new HashMap<>();
            propagator.inject(Context.current(), headers, SETTER);
            sender.send(event, headers);
        } finally {
            producerSpan.end();
        }
    }
}
~~~

Trong ví dụ, MessageSender và OrderEvent là kiểu thuộc ứng dụng; MessageSender là adapter gửi message và giữ headers. TextMapPropagator cần được lấy từ OpenTelemetry SDK hoặc inject vào publisher qua dependency injection. Khi producer span đang là Context hiện hành, inject sẽ ghi context của thao tác publish vào headers.

Với Kafka, adapter thực tế có thể dùng Kafka Headers; với AMQP, adapter có thể ghi vào message properties. Cần giữ nguyên giá trị text, không chuyển traceparent thành kiểu số hoặc thay đổi chữ hoa/chữ thường bên trong giá trị.

### 6.2. Consumer extract context từ message

Khi consumer nhận message, extract từ headers trước khi tạo span xử lý:

~~~java
Context extractedContext = propagator.extract(
    Context.root(),
    message.headers(),
    MESSAGE_GETTER
);

Span processSpan = tracer.spanBuilder("orders process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(extractedContext)
    .startSpan();

try (Scope scope = processSpan.makeCurrent()) {
    processOrder(message.payload());
} finally {
    processSpan.end();
}
~~~

message, MESSAGE_GETTER và processOrder là các thành phần minh họa. Getter phải đọc các trường propagation từ loại header cụ thể của broker. Dùng Context.root() làm nền giúp tránh vô tình gắn message vào Context của worker thread đang tái sử dụng.

Với một message đơn, có thể dùng Context producer đã extract làm parent theo mô hình instrumentation đang áp dụng. Một số messaging convention hoặc mô hình xử lý bất đồng bộ có thể ưu tiên biểu diễn quan hệ bằng span link. Hãy tuân theo semantic conventions và phiên bản instrumentation của broker, đặc biệt khi consumer xử lý message theo lô.

### 6.3. Message headers không thay thế message schema

Trace context là metadata quan sát. Nó không thay thế event ID, schema version, partition key, correlation ID hoặc dữ liệu nghiệp vụ của message. Nếu ứng dụng cần correlation ID phục vụ nghiệp vụ, hãy định nghĩa riêng và không coi nó tương đương trace ID.

Message có thể được lưu lâu, phát lại hoặc chuyển qua nhiều consumer. Vì vậy, header propagation phải tương thích với vòng đời message và không chứa dữ liệu tạm thời không phù hợp để lưu trữ.

## 7. Message đơn, fan-out và xử lý batch

Mô hình parent và link cần phản ánh đúng quan hệ giữa message tạo ra và thao tác xử lý.

### 7.1. Xử lý một message

Khi consumer xử lý một message riêng lẻ, Context producer có thể được dùng làm parent của span xử lý nếu phù hợp với messaging semantic conventions và mô hình instrumentation đang dùng. Điều này tạo quan hệ xuyên tiến trình rõ ràng giữa producer và consumer.

Một số pipeline bất đồng bộ chọn span link để thể hiện quan hệ mà không buộc consumer span trở thành con trực tiếp của producer span. Link cũng hữu ích khi công việc được khởi chạy từ nhiều nguồn hoặc cần giữ một trace độc lập.

### 7.2. Xử lý nhiều message trong một batch

Một consumer có thể nhận nhiều message rồi xử lý trong một span batch. Mỗi message có thể đến từ một trace khác nhau. Không nên chọn tùy tiện một message làm parent duy nhất cho toàn bộ batch, vì điều đó làm sai lệch quan hệ của các message còn lại.

Trong trường hợp batch, có thể tạo span xử lý mới và thêm link đến SpanContext của từng message:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

SpanBuilder builder = tracer.spanBuilder("orders process batch")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent();

for (Message message : messages) {
    Context messageContext = propagator.extract(
        Context.root(),
        message.headers(),
        MESSAGE_GETTER
    );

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

Ví dụ dùng span links để biểu diễn nhiều nguồn context. Trong triển khai thực tế, cần xử lý giới hạn số link, dữ liệu message không hợp lệ và các convention cụ thể của broker. Nếu batch quá lớn, cân nhắc giới hạn hoặc chiến lược liên kết phù hợp để không làm trace quá nặng.

### 7.3. Fan-out và fan-in

Một message có thể tạo nhiều công việc downstream (fan-out), hoặc một thao tác có thể tổng hợp kết quả từ nhiều message (fan-in). Khi có nhiều nguồn cha, span links thường biểu đạt quan hệ tốt hơn việc chọn một parent duy nhất.

Hãy phân biệt:

- Parent thể hiện quan hệ cây với một span cha.
- Link thể hiện quan hệ với một hoặc nhiều span khác mà không thay đổi cây cha-con của span hiện tại.

Chọn parent hoặc link theo semantics của thao tác và convention của instrumentation, không chỉ theo cách dễ triển khai nhất.

## 8. Cấu hình propagator trong Java/Spring Boot

OpenTelemetry Java thường dùng W3C Trace Context và Baggage propagator. Có thể cấu hình qua biến môi trường:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Với SDK được cấu hình bằng code, có thể ghép propagator:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator propagator = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance()
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(ContextPropagators.create(propagator))
    .build();
~~~

Đoạn mã chỉ minh họa phần cấu hình propagator; ứng dụng cần bổ sung tracer provider, meter provider, logger provider và exporter phù hợp. Nếu dùng Java agent hoặc Spring Boot starter đã cấu hình propagator, hãy điều chỉnh bằng cơ chế của integration đó thay vì tạo SDK thứ hai.

Trong ứng dụng Spring Boot, nên inject OpenTelemetry hoặc TextMapPropagator vào adapter HTTP, gRPC hoặc message broker cần propagation thủ công. Không tạo một propagator mới cho từng request; propagator có thể được dùng chung vì nó không giữ trạng thái riêng cho từng message.

## 9. Tự động instrumentation và propagation thủ công

Java agent và instrumentation thư viện có thể tự động thực hiện inject/extract tại những ranh giới được hỗ trợ. Điều này giảm lỗi do quên truyền context hoặc triển khai carrier không đúng.

| Ranh giới | Instrumentation có thể tự làm | Khi nào cần code thủ công |
|---|---|---|
| HTTP client/server | Tạo span và inject/extract headers | HTTP stack tùy chỉnh hoặc thư viện chưa được hỗ trợ |
| gRPC client/server | Interceptor instrumentation truyền metadata | gRPC tự cấu hình hoặc interceptor riêng chưa được instrument |
| Kafka producer/consumer | Instrumentation broker có thể inject/extract message headers | Broker/client version không được hỗ trợ hoặc adapter riêng |
| AMQP/JMS | Tùy thư viện và phiên bản instrumentation | Message carrier tùy chỉnh hoặc thiếu instrumentation |

Không thực hiện propagation hai lần. Nếu agent đã inject traceparent, code thủ công không nên tự inject lần nữa hoặc thay giá trị header. Hai lớp instrumentation cùng tạo span cũng có thể dẫn đến span trùng hoặc cây trace khó hiểu.

Trước khi viết adapter thủ công:

1. Xác định thư viện và phiên bản đang dùng.
2. Kiểm tra Java agent hoặc starter có instrument thư viện đó không.
3. Kiểm tra trace thực tế để xác định header đã được inject/extract chưa.
4. Chỉ bổ sung phần còn thiếu.
5. Kiểm tra không có header trùng, span trùng hoặc parent sai.

## 10. Ranh giới tin cậy và an toàn dữ liệu

Trace context đến từ request hoặc message bên ngoài có thể do hệ thống khác tạo. Không nên mặc định mọi giá trị đều đáng tin cậy.

Các rủi ro thường gặp:

- Client có thể gửi traceparent giả hoặc trace flags yêu cầu sampled, làm tăng lượng telemetry.
- Baggage có thể chứa dữ liệu cá nhân, token hoặc giá trị quá lớn.
- Proxy có thể thêm, xóa hoặc thay đổi header.
- Message được lưu lâu có thể giữ baggage không còn phù hợp với consumer hiện tại.
- Một context từ tenant khác có thể làm lộ quan hệ hoặc metadata nếu hệ thống chia sẻ backend không đúng cách.

Các biện pháp:

- Chỉ chấp nhận các propagator đã được cho phép và tuân theo định dạng chuẩn.
- Không tin baggage từ nguồn ngoài; lọc theo allowlist và giới hạn kích thước.
- Không dùng trace ID làm cơ chế xác thực hoặc phân quyền.
- Đặt chính sách trust boundary cho context đến từ internet, tenant khác hoặc broker dùng chung.
- Khi không tin cậy parent context bên ngoài, có thể tạo trace mới và giữ quan hệ với context đến bằng span link nếu phù hợp.
- Không ghi token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào headers propagation.
- Kiểm tra cấu hình proxy và gateway để giữ đúng header cần thiết mà không mở đường cho header tùy ý.

Sampling flags trong traceparent là gợi ý trong trace context, không phải cơ chế cấp quyền. Hệ thống nhận vẫn cần áp dụng chính sách sampling và bảo vệ tài nguyên của mình.

## 11. Xử lý lỗi và context không hợp lệ

Không phải carrier nào cũng có trace context hợp lệ. Header có thể vắng mặt, sai định dạng, bị cắt hoặc đến từ một phiên bản không tương thích.

Khi extract:

- Nếu không có traceparent hợp lệ, propagator trả về Context không có remote span context hợp lệ; ứng dụng có thể bắt đầu trace mới.
- Nếu tracestate không hợp lệ, propagator áp dụng quy tắc của W3C và không nên tự sửa chuỗi bằng logic nghiệp vụ.
- Nếu baggage không hợp lệ hoặc vượt giới hạn, cần xử lý theo quy tắc propagator và chính sách của ứng dụng.
- Không làm request nghiệp vụ thất bại chỉ vì trace context không hợp lệ, trừ khi ứng dụng có một yêu cầu riêng về metadata đó.

Không log toàn bộ headers khi propagation lỗi. Header có thể chứa thông tin xác thực hoặc dữ liệu nhạy cảm. Chỉ ghi loại lỗi và tên trường cần chẩn đoán, đồng thời che nội dung.

## 12. Kiểm tra propagation xuyên dịch vụ

Một kiểm tra end-to-end nên đi qua ít nhất một HTTP hoặc gRPC call và một message broker nếu kiến trúc có sử dụng.

Quy trình kiểm tra:

1. Gửi request vào order-service và xác nhận server span được tạo.
2. Gọi inventory-service qua HTTP; kiểm tra trace ID ở server span phía nhận giống trace ID phía gửi.
3. Gọi warehouse-service qua gRPC; kiểm tra metadata có traceparent và server span nối đúng ngữ cảnh.
4. Publish một message; kiểm tra message headers có trường propagation.
5. Consume message; kiểm tra span xử lý dùng parent hoặc link theo convention đã chọn.
6. Xử lý batch gồm message từ nhiều trace; xác nhận span batch có links đến các context hợp lệ.
7. Gửi request không có traceparent; xác nhận dịch vụ nhận vẫn xử lý nghiệp vụ và bắt đầu trace mới nếu được sampling.
8. Gửi baggage không nằm trong allowlist; xác nhận nó không được truyền tiếp hoặc lưu vào telemetry.
9. Kiểm tra trace trên backend để xác nhận không có span trùng do manual và auto instrumentation cùng chạy.

### 12.1. Các dấu hiệu cần chú ý

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Mỗi dịch vụ có trace ID khác nhau | Header không được inject hoặc extract | Kiểm tra propagator, carrier và interceptor |
| Span server trở thành root ngoài dự kiến | Context không được extract hoặc không được dùng làm parent | Kiểm tra thời điểm extract và setParent |
| Có hai span client cho cùng một request | Auto instrumentation và code thủ công cùng tạo span | Kiểm tra agent và adapter |
| HTTP hoạt động nhưng gRPC bị đứt trace | Metadata interceptor chưa gắn hoặc thứ tự sai | Kiểm tra client/server interceptor |
| Producer có trace nhưng consumer không có | Message headers không được lưu hoặc getter đọc sai | Kiểm tra broker header mapping |
| Batch có một parent không đại diện các message khác | Chọn một message tùy tiện làm parent | Dùng links cho các nguồn context |
| Trace bị nối với request không liên quan | Dùng Context của worker thread thay vì Context.root() khi extract | Kiểm tra base context |
| Baggage xuất hiện ngoài dự kiến | Propagator cho phép truyền quá rộng | Áp dụng allowlist và lọc |

## 13. Nguyên tắc thiết kế carrier và adapter

Carrier adapter là phần nối giữa propagator và thư viện truyền thông. Adapter tốt cần đơn giản và chỉ làm nhiệm vụ đọc/ghi trường propagation.

- Không thay đổi định dạng giá trị do propagator tạo.
- Đọc key theo quy tắc của carrier: HTTP không phân biệt hoa thường; gRPC metadata yêu cầu key hợp lệ; message headers có thể cho phép nhiều giá trị.
- Khi ghi, tránh tạo nhiều giá trị mâu thuẫn cho cùng một propagation key.
- Không xóa các header hoặc message attributes không thuộc quyền quản lý của adapter.
- Xử lý null carrier và giá trị vắng mặt theo hợp đồng API.
- Không log giá trị carrier khi có thể chứa baggage hoặc metadata nhạy cảm.
- Dùng một adapter được kiểm thử và tái sử dụng thay vì viết logic inject/extract riêng trong từng handler.

Với broker có header nhiều giá trị, cần xác định rõ quy tắc đọc khi một key xuất hiện nhiều lần. Các trường W3C Trace Context có quy tắc định dạng riêng; không gộp các giá trị tùy tiện bằng dấu phẩy.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ tạo span mà không inject context | Dịch vụ nhận bắt đầu trace riêng | Inject qua carrier trước khi gửi |
| Inject Context gốc thay vì Context của span client/producer | Span phía nhận nối sai parent | Kích hoạt span gửi rồi inject Context hiện hành |
| Extract sau khi đã tạo span server | Span server không nối được remote parent | Extract trước khi tạo span |
| Dùng Context.current() của worker làm base khi extract message | Message bị nối vào request không liên quan | Dùng Context.root() làm base |
| Tự parse traceparent | Sai định dạng hoặc bỏ qua quy tắc W3C | Dùng W3C propagator |
| Dùng HTTP headers cho payload nghiệp vụ lớn | Tăng kích thước header và rủi ro vận chuyển | Giữ payload trong body hoặc message schema |
| Ghi trace context vào payload dù broker có headers | Trộn telemetry với hợp đồng nghiệp vụ | Dùng message headers/attributes |
| Một message được chọn làm parent của cả batch | Mất quan hệ với các message còn lại | Dùng span links cho nhiều nguồn |
| Bật cả auto và manual propagation trùng lặp | Span hoặc header bị trùng | Xác minh instrumentation hiện có |
| Tin baggage từ nguồn bên ngoài | Rò rỉ hoặc lan truyền dữ liệu không an toàn | Allowlist, giới hạn và lọc |

## 15. Nguyên tắc áp dụng trong Java/Spring Boot

Với HTTP và gRPC, ưu tiên Java agent hoặc instrumentation thư viện đã hỗ trợ để tạo span và truyền context tự động. Với message broker, kiểm tra instrumentation theo client và phiên bản broker; nếu cần tự triển khai, dùng TextMapPropagator cùng TextMapGetter/TextMapSetter cho headers hoặc metadata.

Tại phía gửi, inject Context của thao tác gửi đang được kích hoạt. Tại phía nhận, extract từ carrier trước khi tạo span xử lý. Với message batch hoặc fan-in, dùng span links để thể hiện nhiều nguồn context thay vì chọn một parent không đại diện. Dùng Context.root() khi extract carrier từ một request hoặc message độc lập để tránh kế thừa context không liên quan của thread.

Cuối cùng, xác minh trace xuyên toàn bộ đường đi. Kiểm tra trace ID, parent span ID, links, headers và metadata ở từng ranh giới; đồng thời kiểm soát baggage, kích thước carrier và trust boundary. Khi các adapter tuân theo cùng quy ước, telemetry của ứng dụng Java/Spring Boot có thể liên kết yêu cầu đồng bộ và công việc bất đồng bộ qua HTTP, gRPC và message broker.

## Tài liệu tham khảo

- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [W3C Baggage](https://www.w3.org/TR/baggage/)
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Propagators specification](https://opentelemetry.io/docs/specs/otel/context/api-propagators/)
- [OpenTelemetry Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/)

## Kết luận

Truyền context xuyên dịch vụ dựa trên cùng mô hình propagator và carrier: inject Context vào HTTP headers, gRPC metadata hoặc message headers ở phía gửi; extract trước khi tạo span xử lý ở phía nhận. W3C Trace Context cung cấp định dạng phổ biến cho traceparent và tracestate, còn Baggage chỉ nên mang metadata nhỏ đã được cho phép. Java agent và instrumentation tương thích thường tự thực hiện propagation; code thủ công nên giới hạn ở carrier chưa được hỗ trợ. Khi xử lý message batch hoặc fan-in, span links giúp thể hiện nhiều nguồn context. Thiết kế đúng parent, link, adapter và trust boundary giúp trace nối chính xác qua HTTP, gRPC và message broker.
