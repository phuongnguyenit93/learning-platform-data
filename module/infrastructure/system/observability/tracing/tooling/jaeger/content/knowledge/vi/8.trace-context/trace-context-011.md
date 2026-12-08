# Chẩn đoán trace bị tách thành nhiều phần hoặc thiếu quan hệ

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn cách tìm nguyên nhân khiến một yêu cầu phân tán xuất hiện thành nhiều trace riêng lẻ, thiếu span cha hoặc mất quan hệ giữa các dịch vụ trong Jaeger v2. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý chúng qua pipeline Collector, lưu trữ và cung cấp khả năng truy vấn. Để Jaeger hiển thị đúng một hành trình xuyên suốt, các thành phần tham gia phải truyền cùng trace context qua từng ranh giới thực thi và mạng.

Một trace có thể gồm nhiều span nhưng chỉ giữ được quan hệ khi span sau nhận đúng context của span trước. Nếu một dịch vụ không inject context vào request, dịch vụ nhận không extract context, tác vụ bất đồng bộ làm rơi context, hoặc một thành phần tạo root span mới ngoài ý muốn, Jaeger có thể hiển thị các trace riêng biệt. Bài học trình bày cách đọc W3C Trace Context, instrument propagation trong Java, xử lý messaging và fan-out/fan-in, phân biệt lỗi propagation với sampling hoặc mất dữ liệu trong Collector, rồi xác minh bằng trace thực tế.

## 1. Hiểu dấu hiệu của trace bị đứt đoạn

Trace ID nhận diện một trace. Các span thuộc cùng trace mang cùng Trace ID; mỗi span có Span ID riêng. Span con lưu quan hệ với span cha thông qua Parent Span ID. Vì vậy, một trace hoàn chỉnh có thể được hiểu là đồ thị các span liên kết bằng cùng Trace ID và quan hệ cha-con hoặc span link.

Ví dụ một hành trình thanh toán qua ba dịch vụ:

~~~text
Trace ID: T-123
checkout-api
└── payment.authorize (Span A)
    └── HTTP POST /authorize (Span B)
        └── payment-service
            └── payment.validate (Span C)
                └── payment-provider.request (Span D)
~~~

Nếu **payment-service** không nhận được context từ **checkout-api**, nó có thể bắt đầu trace mới:

~~~text
Trace ID: T-123
checkout-api
└── payment.authorize
    └── HTTP POST /authorize

Trace ID: T-987
payment-service
└── payment.validate
    └── payment-provider.request
~~~

Hai trace có thể cùng xảy ra trong một giao dịch nghiệp vụ, nhưng Jaeger không có đủ thông tin để tự ghép chúng thành một cây. Tìm kiếm theo service hoặc thời gian có thể làm người vận hành nhìn thấy cả hai trace, nhưng điều đó không khôi phục được quan hệ nhân quả đã mất.

Các dấu hiệu thường gặp gồm:

- Một request đi qua nhiều service nhưng Jaeger hiển thị nhiều Trace ID khác nhau.
- Span đầu tiên trong một service không có parent trong trace mà người vận hành đang xem.
- Một trace kết thúc tại span gửi HTTP hoặc publish message; trace phía nhận bắt đầu độc lập.
- Span xuất hiện đúng service nhưng quan hệ cha-con sai, hoặc span con gắn vào một root không liên quan.
- Trace chỉ thiếu một số nhánh bất đồng bộ, retry hoặc consumer xử lý message.
- Có trace ID trong log của hai service nhưng hai giá trị khác nhau tại cùng một lần gọi.

Trước khi kết luận propagation bị lỗi, hãy kiểm tra service, khoảng thời gian truy vấn, sampling và việc export. Một span bị loại bởi sampling hoặc bị drop trong pipeline có thể làm trace trông như bị đứt đoạn dù context đã được truyền chính xác.

## 2. W3C Trace Context: dữ liệu tạo nên quan hệ

OpenTelemetry thường dùng W3C Trace Context để truyền ngữ cảnh truy vết qua HTTP. Hai header chính là:

- **traceparent**: mang phiên bản, Trace ID, Parent ID và trace flags.
- **tracestate**: mang thông tin trạng thái bổ sung theo quy ước của các hệ thống tracing tham gia.

Một **traceparent** phiên bản **00** có cấu trúc:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
|  |                                |                |
|  |                                |                +-- trace flags
|  |                                +------------------- parent span ID
|  +---------------------------------------------------- trace ID
+------------------------------------------------------- version
~~~

Các trường có ý nghĩa:

| Trường | Độ dài ở version 00 | Ý nghĩa |
|---|---:|---|
| Version | 2 ký tự hex | Phiên bản định dạng |
| Trace ID | 32 ký tự hex | Định danh trace, không được toàn số 0 |
| Parent ID | 16 ký tự hex | Span ID của span gửi context, không được toàn số 0 |
| Trace flags | 2 ký tự hex | Các cờ trace; bit thấp nhất biểu thị sampled |

Trong ví dụ trên, trace flag **01** cho biết cờ sampled được bật. Đây là tín hiệu sampling trong trace context, không phải bằng chứng rằng backend đã lưu thành công span. Dữ liệu vẫn có thể bị mất khi export, Collector xử lý hoặc storage ghi nhận.

**tracestate** là trường tùy chọn cho thông tin vendor-specific. Ứng dụng thông thường nên để propagator của OpenTelemetry xử lý header này, không tự phân tích, nối chuỗi hoặc ghi đè thủ công. Định dạng và giới hạn của W3C Trace Context cần được tuân thủ để tránh tạo header không hợp lệ.

Trace context không phải là toàn bộ thông tin của request. **Baggage** là cơ chế riêng để truyền các cặp key-value qua các thành phần; nó không thay thế Trace ID, Span ID hoặc quan hệ cha-con. Baggage có thể làm lộ dữ liệu nếu mang thông tin cá nhân, token hoặc dữ liệu nội bộ. Chỉ truyền những key được cho phép, có giới hạn kích thước và không đưa bí mật vào baggage.

## 3. Những ranh giới thường làm mất context

Hãy lập sơ đồ các ranh giới trong đường đi của request. Mỗi lần chuyển từ thành phần này sang thành phần khác đều cần xác định ai tạo context, ai inject, ai extract và cơ chế nào thực hiện việc đó.

| Ranh giới | Cơ chế cần có | Dấu hiệu nếu thiếu |
|---|---|---|
| HTTP client → HTTP server | Inject vào header và extract ở phía nhận | Hai service có Trace ID khác nhau |
| Service → message broker | Inject vào message headers hoặc metadata | Producer và consumer tạo trace độc lập |
| Consumer → downstream service | Extract message context rồi inject vào request tiếp theo | Trace đứt tại consumer hoặc khi gọi tiếp |
| Thread → executor | Chụp và bọc Context cho tác vụ | Span trong worker thread trở thành root |
| Callback/CompletionStage → callback khác | Context được giữ hoặc khôi phục tại callback | Một nhánh bất đồng bộ mất parent |
| Retry hoặc dead-letter queue | Giữ context gốc hoặc tạo link có chủ đích | Trace retry không thể liên hệ với lần xử lý trước |
| Gateway → service mesh/proxy | Proxy và ứng dụng bảo toàn header trace context | Header bị xóa, thay thế hoặc tạo mới |

Một số framework và thư viện có thể tự động instrument HTTP, messaging, database hoặc executor. Khi agent đã thực hiện propagation, tránh thêm một lớp inject/extract hoặc span thủ công trùng lặp. Hãy xác định chính xác thành phần nào sở hữu propagation trước khi thay đổi mã.

Các proxy, API gateway và service mesh cũng có thể tham gia đường đi của header. Cần kiểm tra chính sách allowlist/denylist header, thao tác chuẩn hóa header, cấu hình tracing của proxy và việc proxy có tạo span mới hay không. Không phải mọi header tùy ý đều được chuyển qua mọi hop.

## 4. Truyền context qua HTTP trong Java

OpenTelemetry cung cấp **TextMapPropagator** để inject và extract context vào carrier. Carrier có thể là map header, request builder hoặc cấu trúc metadata của thư viện mạng. Dùng propagator được cấu hình trên đối tượng **OpenTelemetry** để tuân thủ cấu hình W3C hiện tại.

Ví dụ phía gửi dùng một map làm carrier minh họa:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

public final class PaymentHttpClient {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    private final OpenTelemetry openTelemetry;
    private final PaymentTransport transport;

    public PaymentHttpClient(
        OpenTelemetry openTelemetry,
        PaymentTransport transport
    ) {
        this.openTelemetry = openTelemetry;
        this.transport = transport;
    }

    public PaymentResponse authorize(PaymentRequest request) {
        Span span = openTelemetry.getTracer("checkout")
            .spanBuilder("POST /payments/authorize")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            Map<String, String> headers = new HashMap<>();

            openTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);

            return transport.post(
                "/payments/authorize",
                headers,
                request
            );
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

Trong ví dụ, span client được đặt thành context hiện hành trước khi inject. Vì vậy, **traceparent** chứa Trace ID của trace hiện tại và Span ID của span client. Service nhận có thể tạo span server với parent là span client đó.

Carrier **Map** chỉ để minh họa API. Trong ứng dụng thực tế, hãy truyền các giá trị này vào header của HTTP client tương ứng. Nếu Java agent hoặc thư viện HTTP đã tự động tạo client span và inject header, dùng instrument tự động thay cho đoạn mã thủ công để tránh span trùng.

Ở phía nhận, extract context trước khi tạo span xử lý:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;

import java.util.Map;

public final class PaymentEndpoint {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(
                Map<String, String> carrier,
                String key
            ) {
                return carrier == null ? null : carrier.get(key);
            }
        };

    private final OpenTelemetry openTelemetry;

    public PaymentEndpoint(OpenTelemetry openTelemetry) {
        this.openTelemetry = openTelemetry;
    }

    public PaymentResponse handle(
        Map<String, String> headers,
        PaymentRequest request
    ) {
        Context extracted = openTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.current(), headers, GETTER);

        Span span = openTelemetry.getTracer("payment")
            .spanBuilder("POST /payments/authorize")
            .setParent(extracted)
            .setSpanKind(SpanKind.SERVER)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            return processPayment(request);
        } finally {
            span.end();
        }
    }

    private PaymentResponse processPayment(PaymentRequest request) {
        // Thực hiện xử lý thanh toán.
        throw new UnsupportedOperationException("Implement payment flow");
    }
}
~~~

Đây là ví dụ instrument thủ công ở mức API. Trong ứng dụng Servlet, Spring, Netty hoặc framework HTTP đã được Java agent hỗ trợ, server span thường được tạo và context được extract tự động. Không tạo server span thứ hai cho cùng request nếu agent đã làm việc đó. Khi cần thêm span nghiệp vụ, hãy tạo span con bên trong context server hiện hành.

### Những lỗi thường gặp khi inject/extract

- Inject **Context.root()** hoặc một context mới thay vì **Context.current()**, khiến trace bắt đầu lại.
- Tạo span client nhưng inject context trước khi span client được đặt làm current, khiến Parent ID trỏ tới span trước đó.
- Extract sau khi đã tạo span server, khiến span server trở thành root hoặc có parent sai.
- Dùng tên header không đúng hoặc carrier getter không đọc được header thực tế.
- Proxy loại bỏ **traceparent** hoặc **tracestate** khi chuyển tiếp request.
- Tạo thủ công một **traceparent** không hợp lệ, ID toàn số 0 hoặc sai độ dài.
- Dùng hai SDK hoặc hai bộ propagator khác nhau trong cùng một request path mà không có chủ đích.

## 5. Giữ context qua executor và luồng bất đồng bộ

Trong Java, context hiện hành thường gắn với phạm vi thực thi hiện tại. Khi chuyển công việc sang thread khác, không nên giả định context tự động đi theo. Nếu tác vụ worker tạo span mà không có context được truyền, span có thể trở thành root mới.

Có thể chụp context trước khi submit và bọc **Runnable**:

~~~java
import io.opentelemetry.context.Context;

public void submitInventoryCheck(Executor executor) {
    Context captured = Context.current();

    executor.execute(captured.wrap(() -> {
        checkInventory();
    }));
}
~~~

Khi **checkInventory()** tạo span, context được khôi phục trong lúc tác vụ chạy. Wrapper sẽ khôi phục context trước đó khi tác vụ kết thúc, kể cả khi tác vụ ném exception.

Một cách khác là bọc executor một lần ở nơi khởi tạo nếu toàn bộ tác vụ gửi qua executor đó cần giữ context. Cách triển khai phụ thuộc phiên bản API và framework đang dùng. Không bọc cùng executor nhiều lần theo các lớp service, vì điều đó làm luồng thực thi khó hiểu và có thể gây chi phí không cần thiết.

Với **CompletableFuture**, hãy chú ý nơi callback được thực thi. Callback chạy trên common pool hoặc executor khác có thể không có context mà bạn mong đợi. Chụp context tại điểm đăng ký và bọc callback bằng context đó, hoặc sử dụng tích hợp propagation chính thức của framework đang chạy. Không chỉ kiểm tra callback đầu tiên; các bước **thenApply**, **thenCompose**, **handle** hoặc callback xử lý lỗi đều có thể là ranh giới cần xác minh.

Trong các framework reactive như Reactor, việc chuyển thread và quản lý context có mô hình riêng. Ưu tiên instrumentation và cơ chế context propagation do framework hỗ trợ. Không thay thế Reactor Context bằng cách dựa vào **ThreadLocal** thuần túy, vì một chuỗi reactive có thể đổi thread nhiều lần trong cùng một request.

Một vấn đề khác là thread pool tái sử dụng thread. Nếu scope không được đóng, context của request trước có thể rò sang request tiếp theo. Luôn dùng **try-with-resources** cho **Scope**, không giữ scope mở qua thời gian sống của task và không tự sửa context bằng các thao tác thread-local thủ công.

## 6. Propagation qua messaging, retry và dead-letter queue

Message broker tạo ranh giới bất đồng bộ. Producer cần inject context vào message metadata hoặc headers; consumer cần extract context từ đúng message trước khi xử lý. Không thể dựa vào context của thread đang poll message vì thread consumer thường xử lý nhiều message thuộc các trace khác nhau.

Luồng cơ bản:

~~~mermaid
sequenceDiagram
    participant A as Order Service
    participant Q as Message Broker
    participant B as Payment Consumer
    participant J as Jaeger v2
    A->>A: Tạo producer span
    A->>Q: Publish message + traceparent
    Q-->>B: Deliver message + headers
    B->>B: Extract context, tạo consumer span
    B->>J: Export spans qua OTLP
    A->>J: Export spans qua OTLP
~~~

Ví dụ phía producer inject context vào map metadata:

~~~java
TextMapSetter<Map<String, String>> setter =
    (carrier, key, value) -> carrier.put(key, value);

Map<String, String> headers = new HashMap<>();

openTelemetry.getPropagators()
    .getTextMapPropagator()
    .inject(Context.current(), headers, setter);

broker.publish(topic, headers, payload);
~~~

Consumer extract context từ metadata của message:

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
    .extract(Context.current(), message.headers(), getter);

Span consumerSpan = openTelemetry.getTracer("payment-consumer")
    .spanBuilder("payments.process")
    .setParent(messageContext)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    process(message.payload());
} finally {
    consumerSpan.end();
}
~~~

Tên API broker, cách lưu header và kiểu carrier trong ví dụ có thể khác nhau theo client. Các thư viện Kafka, RabbitMQ, JMS hoặc messaging khác có thể đã có instrumentation tích hợp. Nếu dùng Java agent, kiểm tra phiên bản và danh sách instrumentation được bật trước khi thêm propagation thủ công.

### Batch, fan-out và fan-in

Không phải mọi quan hệ giữa các span đều là cha-con. Một consumer có thể nhận một batch gồm nhiều message, mỗi message có context từ một trace khác nhau. Chọn một message làm parent của span batch sẽ tạo quan hệ sai cho các message còn lại. Trường hợp này phù hợp với **span link**: span xử lý batch có thể liên kết tới nhiều context nguồn.

Tương tự, một thao tác tổng hợp có thể chờ nhiều tác vụ song song. Nếu các tác vụ có các parent khác nhau hoặc một span tổng hợp đại diện cho một công việc độc lập, dùng span link để biểu diễn quan hệ thay vì tạo cây cha-con giả tạo.

Retry cũng cần một quy ước rõ ràng. Nếu retry là một phần của cùng thao tác đang diễn ra và context gốc còn hợp lệ, có thể tiếp tục trace với span mới. Nếu message được lưu lại và xử lý lại sau một khoảng thời gian dài, hoặc dead-letter queue được xử lý bởi một quy trình độc lập, cân nhắc tạo trace mới và liên kết tới context gốc bằng span link. Hãy giữ metadata cần thiết qua retry/DLQ, đồng thời không để header cũ bị ghi đè ngoài ý muốn.

## 7. Phân biệt lỗi propagation, sampling và mất dữ liệu

Một trace bị thiếu span có ít nhất ba nhóm nguyên nhân khác nhau:

1. **Propagation sai:** span ở dịch vụ sau không có context đúng, nên tạo Trace ID mới hoặc parent sai.
2. **Sampling có chủ đích:** SDK hoặc Collector loại trace/span theo chính sách sampling.
3. **Export hoặc pipeline mất dữ liệu:** span được tạo và có thể đã được lấy mẫu, nhưng exporter, receiver, processor, storage hoặc query không đưa nó tới kết quả mong đợi.

Các dấu hiệu giúp phân biệt:

| Dấu hiệu quan sát | Hướng điều tra ưu tiên |
|---|---|
| Trace ID khác nhau giữa log của hai service cho cùng request | Inject/extract, proxy header, context root |
| Trace ID giống nhau nhưng thiếu một số span | Sampling, exporter, Collector processor, storage |
| Span server có Trace ID đúng nhưng Parent ID không khớp span client | Extract sai, span client chưa current khi inject, header bị thay thế |
| Trace biến mất khi tải cao | Queue exporter, batch, memory limiter, network, storage capacity |
| Trace chỉ mất ở consumer hoặc tác vụ nền | Message headers, executor, callback, reactive context |
| Chỉ thiếu trace lỗi hoặc trace chậm | Head sampling đã loại sớm, hoặc tail sampling chưa nhận đủ span |

Head sampling tại SDK quyết định sớm, trước khi toàn bộ hành trình hoàn tất. Nếu SDK không ghi nhận trace, Collector không thể khôi phục các span đã bị loại. Tail sampling tại Collector có thể chọn trace theo thuộc tính tổng thể như lỗi hoặc độ trễ, nhưng cần Collector nhận đủ các span liên quan trong thời gian quyết định.

Khi triển khai tail sampling trên nhiều Collector, cần định tuyến các span cùng Trace ID tới cùng điểm xử lý sampling hoặc dùng kiến trúc phân phối bảo đảm điều đó. Nếu các span của một trace được gửi tới nhiều Collector độc lập, mỗi Collector chỉ thấy một phần trace và quyết định sampling có thể sai. Kiểm tra cấu hình load balancing theo trace ID, thời gian chờ quyết định, giới hạn bộ nhớ và metrics của processor tail sampling.

Trong Jaeger v2, OTLP receiver và các processor của Collector không tự sửa một Trace ID hoặc Parent ID bị sai từ ứng dụng. Pipeline có thể lọc, biến đổi hoặc drop dữ liệu theo cấu hình, nhưng không thể suy ra quan hệ cha-con đã mất. Vì vậy, cần kiểm tra cả application instrumentation lẫn pipeline.

## 8. Quy trình chẩn đoán trong Jaeger v2

Chọn một request thử nghiệm có thể tái hiện và ghi lại thời điểm, mã nghiệp vụ không nhạy cảm, Trace ID ở từng service và các bước dự kiến. Thực hiện theo thứ tự sau:

1. **Xác định Trace ID ở điểm vào.** Lấy Trace ID từ span server đầu tiên hoặc log có tích hợp trace context.
2. **So sánh tại từng hop.** Đối chiếu Trace ID trong log hoặc telemetry của service gọi và service nhận. Trace ID thay đổi ngay sau một hop thường chỉ ra propagation bị mất hoặc bị thay thế.
3. **Kiểm tra Parent Span ID.** Nếu Trace ID giống nhau, so sánh Parent ID của span nhận với Span ID của span gửi context. Parent không khớp có thể do inject context quá sớm, extract từ sai carrier hoặc tạo span ngoài scope mong đợi.
4. **Kiểm tra header trên đường truyền.** Quan sát header tại client, proxy và server trong môi trường kiểm thử an toàn. Xác nhận **traceparent** không bị xóa, ghi đè hoặc chuyển thành giá trị không hợp lệ.
5. **Kiểm tra bất đồng bộ.** Xác minh message có metadata trace context và consumer extract từ đúng message. Với executor, kiểm tra context được chụp tại điểm submit và khôi phục khi task chạy.
6. **Kiểm tra sampling.** Xem sampler SDK/agent, cờ sampled trong context và cấu hình tail sampling ở Collector. Đừng suy luận sampling chỉ từ một trace không xuất hiện trên UI.
7. **Kiểm tra đường export.** Đối chiếu log ứng dụng, exporter metrics, OTLP receiver, processor drop counters, exporter storage và tình trạng backend.
8. **Mở trace trong Jaeger UI.** Chọn service và khoảng thời gian chính xác, mở trace theo Trace ID đã ghi nhận, kiểm tra cây span, thời lượng, kind, parent và span link.

Nếu Trace ID khác nhau, tập trung vào propagation trước. Nếu Trace ID giống nhau nhưng có khoảng trống, kiểm tra sampling và export trước khi thay đổi mã tạo span. Nếu Jaeger không có trace nào dù ứng dụng log cho biết span đã được tạo, kiểm tra OTLP endpoint, receiver, pipeline và storage.

## 9. Instrumentation tự động và thủ công: tránh tạo quan hệ giả

OpenTelemetry Java agent có thể instrument nhiều thư viện HTTP client/server, database, messaging và framework. Với các thành phần này, agent thường tạo span và thực hiện propagation tự động. Instrument thủ công phù hợp để bổ sung ngữ nghĩa nghiệp vụ ở nơi agent không hiểu được ý nghĩa của thao tác.

Khi một trace có hai span server cho cùng một request hoặc hai span client cho cùng một lần gọi, hãy kiểm tra xem ứng dụng có tạo span thủ công trùng với agent hay không. Cũng cần kiểm tra liệu cả agent và SDK do ứng dụng khởi tạo có đang export cùng telemetry theo hai đường khác nhau.

Một nguyên tắc hữu ích:

- Để agent xử lý các ranh giới kỹ thuật mà nó hỗ trợ.
- Tạo span thủ công cho bước nghiệp vụ chưa được instrument.
- Dùng event cho mốc bên trong span nếu không cần thời lượng độc lập.
- Dùng span link cho quan hệ nhiều nguồn hoặc công việc tách rời về thời gian.
- Chỉ tự inject/extract khi thư viện không hỗ trợ hoặc khi cần một carrier tùy chỉnh có kiểm soát.

Không nên sửa Trace ID hoặc Parent Span ID bằng cách gán giá trị tự tạo. Quan hệ phải được hình thành từ context đã extract hoặc từ liên kết có chủ đích. Việc ghép chuỗi ID trong mã ứng dụng làm sai mô hình dữ liệu và có thể tạo trace không nhất quán.

## 10. Bảo mật và ranh giới tin cậy

Trace context thường đi qua nhiều dịch vụ và có thể đến từ client bên ngoài. **traceparent** là metadata tương quan, không phải bằng chứng xác thực người gửi. Không dùng Trace ID để cấp quyền, xác định danh tính người dùng hoặc quyết định nghiệp vụ bảo mật.

Tại ranh giới tin cậy, hãy quyết định có chấp nhận trace context từ nguồn bên ngoài hay không. Có thể cho phép truyền trace context để tương quan request, nhưng cần giới hạn kích thước header, xử lý giá trị sai định dạng và kiểm soát baggage. Không tin tưởng baggage do client gửi nếu ứng dụng dùng nó cho quyết định nội bộ. Tránh ghi toàn bộ header hoặc baggage vào log.

Nếu gateway chủ động tạo trace mới tại ranh giới công cộng, hãy giữ quan hệ với context bên ngoài theo chính sách tracing đã chọn, chẳng hạn dùng link nếu cần liên hệ mà không nhận parent trực tiếp. Cách làm cụ thể phụ thuộc yêu cầu bảo mật và mô hình quan sát của hệ thống; quan trọng là hành vi phải nhất quán và được ghi nhận rõ.

## 11. Checklist xác minh quan hệ trace

- [ ] Trace ID được giữ nguyên qua các HTTP hop cần nằm trong cùng trace.
- [ ] **traceparent** được inject sau khi span gửi đã trở thành context hiện hành.
- [ ] Service nhận extract context trước khi tạo span server hoặc span consumer.
- [ ] Propagator và carrier getter/setter đọc, ghi đúng header hoặc message metadata.
- [ ] Proxy, gateway và service mesh bảo toàn các header được phép.
- [ ] Executor, callback và luồng reactive giữ context theo cơ chế của framework.
- [ ] Message consumer extract context từ đúng message, không dùng context của thread poll.
- [ ] Batch/fan-in dùng span link khi có nhiều parent nguồn.
- [ ] Retry và dead-letter queue có chính sách giữ context hoặc liên kết trace gốc rõ ràng.
- [ ] Không có hai lớp instrumentation tạo span trùng cho cùng một ranh giới.
- [ ] Sampling được kiểm tra ở SDK/agent và Collector; tail sampling nhận đủ span theo Trace ID.
- [ ] Pipeline OTLP và storage không drop span ngoài dự kiến.
- [ ] Trace được xác minh trong Jaeger UI bằng Trace ID, Parent Span ID và các span liên quan.

Một trace xuyên suốt là kết quả của context được tạo, truyền và khôi phục đúng ở mọi ranh giới. Khi kiểm tra lần lượt Trace ID, Parent Span ID, carrier, sampling và đường export, người vận hành có thể khoanh vùng chính xác nơi trace bị tách hoặc span bị thiếu, rồi sửa đúng thành phần gây ra vấn đề.
