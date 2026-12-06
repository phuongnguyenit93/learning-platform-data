# W3C Trace Context: traceparent và tracestate

Trong kiến trúc nhiều dịch vụ, một request HTTP có thể đi từ API gateway đến ứng dụng Spring Boot, rồi gọi tiếp dịch vụ thanh toán hoặc kho hàng. Mỗi tiến trình tạo span riêng, nhưng người vận hành cần xem chúng như các phần của cùng một trace. W3C Trace Context định nghĩa cách truyền định danh trace và thông tin span cha qua các ranh giới tiến trình bằng HTTP headers.

Hai header cốt lõi là `traceparent` và `tracestate`. `traceparent` mang trace ID, parent span ID và trace flags để dịch vụ nhận tiếp tục trace. `tracestate` mang trạng thái bổ sung theo định dạng key-value của các hệ thống tracing tham gia. OpenTelemetry dùng propagator để inject và extract hai header này; mã ứng dụng không nên tự ghép hoặc phân tích chuỗi header.

## 1. Vai trò của W3C Trace Context

W3C Trace Context là chuẩn trung lập với ngôn ngữ và nhà cung cấp. Nó giúp các thành phần Java, Go, .NET hoặc các dịch vụ dùng nền tảng khác có thể trao đổi ngữ cảnh trace theo cùng một định dạng.

Khi dịch vụ A gửi request đến dịch vụ B:

1. Dịch vụ A đang có một span hiện hành trong OpenTelemetry `Context`.
2. Propagator inject thông tin trace vào header của request gửi đi.
3. Dịch vụ B extract header và khôi phục `SpanContext` từ xa.
4. Server span mới ở B dùng span của A làm parent, giữ nguyên trace ID.
5. Khi B gọi tiếp dịch vụ C, header được inject với span hiện hành ở B làm parent ID mới.

```mermaid
sequenceDiagram
    participant A as checkout-api
    participant B as payment-api
    participant C as inventory-api
    A->>B: HTTP + traceparent (trace T, parent A1)
    Note over B: Extract A1, tạo server span B1
    B->>C: HTTP + traceparent (trace T, parent B1)
    Note over C: Extract B1, tạo server span C1
    C-->>B: Response
    B-->>A: Response
```

Trace ID giữ nguyên trong cùng trace; parent span ID thay đổi theo span đang thực hiện lời gọi tiếp theo. Vì vậy, `traceparent` không phải một mã request tĩnh được sao chép nguyên xi qua mọi hop.

## 2. Cấu trúc header `traceparent`

Với phiên bản hiện tại `00`, `traceparent` có bốn trường, phân tách bằng dấu gạch ngang:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

| Trường | Độ dài | Ý nghĩa |
|---|---:|---|
| `version` | 2 ký tự hex | Phiên bản định dạng Trace Context; ví dụ `00` |
| `trace-id` | 32 ký tự hex | Định danh trace gồm 16 byte |
| `parent-id` | 16 ký tự hex | Span ID của span ở hop trước, gồm 8 byte |
| `trace-flags` | 2 ký tự hex | Các cờ điều khiển trace; bit thấp nhất hiện dùng cho sampled flag |

Header phiên bản `00` có dạng tổng cộng 55 ký tự, không tính tên header và dấu phân tách HTTP. Các trường ID được biểu diễn bằng hexadecimal chữ thường. Trace ID toàn số 0 và parent ID toàn số 0 không hợp lệ; chúng không thể đại diện cho một trace hoặc span thực.

### Trace ID và parent span ID

- **Trace ID** nhận diện toàn bộ trace, thường giữ nguyên khi request đi qua nhiều dịch vụ.
- **Parent span ID** nhận diện span đã tạo lời gọi hoặc gửi thông điệp đến tiến trình hiện tại.

Khi B nhận header từ A, `parent-id` trong header là span ID từ xa của A. B tạo span mới với ID riêng và quan hệ parent trỏ đến span của A. Khi B gọi C, propagator dùng span B đang current làm parent ID trong header mới.

### Trace flags và sampled bit

`trace-flags` là trường bit. Trong phiên bản hiện hành, bit thấp nhất (bit 0) là sampled flag:

- `00`: sampled flag không được bật.
- `01`: sampled flag được bật.

Các bit còn lại được dành cho mục đích mở rộng; ứng dụng không nên tự gán ý nghĩa riêng hoặc ghi đè chúng bằng logic không tuân theo chuẩn. Sampled flag truyền quyết định lấy mẫu trong trace context để các dịch vụ có thể phối hợp. Nó không phải bằng chứng rằng toàn bộ span đã được lưu thành công ở backend: exporter hoặc Collector vẫn có thể gặp lỗi, và chính sách ở từng ranh giới tin cậy có thể cần được kiểm soát.

Với OpenTelemetry SDK, `ParentBased` sampler thường dùng trạng thái sampled của parent để quyết định span con. Điều này tránh mỗi dịch vụ tự lấy mẫu độc lập rồi làm trace bị đứt đoạn. Tỷ lệ lấy mẫu cho trace gốc do root sampler quyết định.

## 3. Header `tracestate` dùng để làm gì?

`tracestate` là header tùy chọn, mang danh sách các mục key-value do những hệ thống tracing tham gia định nghĩa. Nó bổ sung thông tin vendor-specific cho trace context, ví dụ trạng thái nội bộ phục vụ việc phối hợp giữa các hệ thống quan sát.

Ví dụ minh họa:

```text
tracestate: vendorA=opaque-value,vendorB=other-state
```

Khác với `traceparent`, `tracestate` không chứa trace ID hoặc parent span ID. Nó không thay thế traceparent và cũng không phải nơi lưu metadata nghiệp vụ tùy ý. Nếu cần truyền dữ liệu nghiệp vụ được cho phép qua nhiều dịch vụ, hãy xem xét W3C Baggage với allowlist và chính sách bảo mật riêng.

Một số quy tắc quan trọng:

- Mỗi mục có dạng `key=value`; danh sách được phân tách bằng dấu phẩy.
- Thứ tự các mục có ý nghĩa; mục được cập nhật gần nhất nằm ở đầu danh sách.
- Danh sách không được vượt quá 32 mục và tổng độ dài không vượt quá 512 ký tự theo giới hạn của chuẩn.
- Mỗi vendor chỉ nên ghi hoặc cập nhật mục thuộc quyền sở hữu của mình; khi cập nhật, mục đó được đưa lên đầu.
- Khi chuyển tiếp, các thành phần cần giữ những mục không thuộc quyền sở hữu của mình nếu hợp lệ và giới hạn cho phép; mục ở cuối có thể bị loại khi cần đáp ứng giới hạn.

Giá trị trong `tracestate` có thể là chuỗi opaque mà chỉ vendor sở hữu nó hiểu. Dịch vụ trung gian không nên diễn giải, sửa hoặc làm mất dữ liệu vendor khác khi không cần thiết.

## 4. Quan hệ giữa `traceparent` và `tracestate`

`traceparent` là nền tảng để nối span giữa các tiến trình. `tracestate` bổ sung thông tin tùy chọn cho các hệ thống tracing có nhu cầu phối hợp.

| Tình huống | `traceparent` | `tracestate` |
|---|---|---|
| Tạo trace mới | Tạo trace ID và span ID mới | Thường vắng mặt nếu chưa có trạng thái vendor |
| Tiếp nhận request có trace hợp lệ | Dùng trace ID và parent ID từ xa để tạo quan hệ parent | Đọc danh sách hợp lệ nếu có |
| Gửi request đến dịch vụ tiếp theo | Giữ trace ID, thay parent ID bằng span hiện hành và phát trace flags phù hợp | Giữ các mục hợp lệ, cập nhật mục vendor của mình nếu cần |
| Không dùng tính năng vendor-specific | Vẫn cần để propagation tracing | Có thể không gửi |

Nếu `traceparent` không hợp lệ, receiver phải bỏ qua trace context không hợp lệ; `tracestate` đi kèm cũng không thể được dùng để khôi phục trace. Nếu `traceparent` hợp lệ nhưng `tracestate` không hợp lệ, receiver có thể tiếp tục trace theo traceparent và bỏ tracestate không hợp lệ.

## 5. Validation và xử lý header không hợp lệ

Trace context đến từ mạng và có thể bị thiếu, sai định dạng, lặp hoặc bị thay đổi bởi proxy. Receiver cần dùng propagator tuân theo chuẩn thay vì tin mọi chuỗi header.

Với phiên bản `00`, các điều kiện thường gặp khiến `traceparent` không hợp lệ gồm:

- Thiếu trường hoặc sai số lượng dấu phân tách.
- Version không đúng độ dài hoặc không phải hexadecimal chữ thường hợp lệ.
- Trace ID không đủ 32 ký tự hoặc toàn số 0.
- Parent ID không đủ 16 ký tự hoặc toàn số 0.
- Trace flags không đủ hai ký tự hexadecimal.
- Header phiên bản `00` có phần mở rộng không được phép.
- Có nhiều giá trị `traceparent` xung đột hoặc header bị gộp sai định dạng.

Khi traceparent không hợp lệ, dịch vụ nên bắt đầu trace mới theo chính sách instrumentation, thay vì tự đoán ID hoặc nối vào một parent không xác định. Với phiên bản tương lai, parser phải tuân theo quy tắc tương thích của W3C: không tự giả định mọi version có cấu trúc mở rộng giống nhau và không chỉnh sửa các trường chưa hiểu.

Header HTTP không phân biệt chữ hoa/chữ thường ở tên trường. Thư viện HTTP có thể chuẩn hóa tên header; điều quan trọng là giá trị được giữ đúng và không bị proxy tạo bản sao xung đột. Không log toàn bộ header không chọn lọc vì request có thể mang metadata nhạy cảm ở các header khác.

## 6. Cấu hình W3C propagator trong OpenTelemetry Java

OpenTelemetry Java cung cấp `W3CTraceContextPropagator` để xử lý `traceparent` và `tracestate`. Khi tự cấu hình SDK, có thể đăng ký propagator như sau:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(
                W3CTraceContextPropagator.getInstance()))
        .build();
```

Đoạn mã chỉ minh họa đăng ký propagator. Ứng dụng production còn cần cấu hình tracer provider, sampler, span processor và exporter, đồng thời quản lý vòng đời SDK. Nếu Java agent hoặc Spring Boot starter đã khởi tạo SDK, hãy cấu hình propagator qua integration đó thay vì đăng ký một SDK toàn cục thứ hai.

Với Java agent hoặc SDK autoconfigure, có thể chọn propagator qua biến môi trường:

```bash
OTEL_PROPAGATORS=tracecontext
```

Nếu ứng dụng cũng cần truyền W3C Baggage, có thể cấu hình `tracecontext,baggage`. Baggage và Trace Context là hai định dạng khác nhau, dù thường được inject/extract bởi cùng một composite propagator.

## 7. Inject và extract qua HTTP carrier

Propagator làm việc với một carrier trừu tượng thông qua `TextMapSetter` và `TextMapGetter`. Trong HTTP, carrier thường là headers của request. Ví dụ dưới đây dùng `Map<String, String>` để minh họa cách API hoạt động; ứng dụng thực tế nên dùng adapter tương ứng với HTTP client/server.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

public final class TraceHeaders {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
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

    public static Map<String, String> inject(
            OpenTelemetry openTelemetry, Context context) {
        TextMapPropagator propagator = openTelemetry.getPropagators()
                .getTextMapPropagator();
        Map<String, String> headers = new HashMap<>();
        propagator.inject(context, headers, SETTER);
        return headers;
    }

    public static Context extract(
            OpenTelemetry openTelemetry, Map<String, String> headers) {
        TextMapPropagator propagator = openTelemetry.getPropagators()
                .getTextMapPropagator();
        return propagator.extract(Context.current(), headers, GETTER);
    }
}
```

Ở phía client, gọi `inject` với Context hiện hành sau khi client span đã được đặt current. Khi đó traceparent gửi đi mang span client làm parent ID. Ở phía server, gọi `extract` trước khi tạo server span; span mới cần dùng Context đã extract làm parent. Instrumentation HTTP có sẵn thường tự làm các bước này, nên không thêm inject/extract thủ công nếu agent hoặc framework instrumentation đã xử lý.

## 8. Tạo server span từ context đã extract

Ví dụ minh họa cách dùng context từ request đến để tạo span server:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context remoteContext = TraceHeaders.extract(openTelemetry, requestHeaders);
Span serverSpan = tracer.spanBuilder("POST /orders")
        .setSpanKind(SpanKind.SERVER)
        .setParent(remoteContext)
        .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleOrderRequest();
} finally {
    serverSpan.end();
}
```

`setParent(remoteContext)` thiết lập parent một cách tường minh. Nếu tạo span sau khi đặt `remoteContext` thành current, API cũng có thể lấy parent từ Context hiện hành. Dùng một trong hai cách phù hợp với cấu trúc xử lý; không vô tình kết hợp cả hai nguồn parent khác nhau.

Trong Spring MVC/WebFlux, servlet container hoặc HTTP server instrumentation, server span thường được tạo tự động. Ví dụ thủ công nhằm giải thích ranh giới extract-parent; tránh tạo thêm server span thủ công quanh request đã được instrument.

## 9. Proxy, gateway và ranh giới tin cậy

API gateway, reverse proxy, service mesh hoặc load balancer có thể chuyển tiếp request giữa các tiến trình. Để trace không bị đứt, các thành phần này cần giữ `traceparent` và `tracestate` theo chính sách W3C hoặc thực hiện propagation bằng instrumentation của chính chúng.

Một số tình huống cần lưu ý:

- Proxy chỉ chuyển tiếp HTTP: giữ các header hợp lệ, không tạo bản sao xung đột và không cắt bỏ `tracestate` khi không cần thiết.
- Gateway có instrumentation: tạo span cho thao tác gateway và inject context mới, trong đó parent ID là span gateway.
- Gateway kết thúc một miền tin cậy: có thể áp dụng chính sách làm sạch hoặc tái khởi tạo trace context để tránh tin cậy metadata do client bên ngoài tự gửi.
- Header bị mất ở một hop: dịch vụ tiếp theo có thể tạo trace mới, khiến trace bị chia thành nhiều phần.

Trace context là metadata phục vụ quan sát, không phải thông tin xác thực. Không dùng trace ID, sampled flag hoặc tracestate để cấp quyền, xác định danh tính người dùng hay quyết định giao dịch được phép. Ở ingress công khai, cần cân nhắc chính sách sampling để client bên ngoài không thể ép hệ thống ghi nhận toàn bộ lưu lượng bằng cách tự đặt sampled flag. Việc tin parent sampled hay áp dụng root policy phải do cấu hình sampler và ranh giới tin cậy quyết định.

## 10. Bảo vệ dữ liệu trong trace context

`traceparent` chủ yếu chứa ID ngẫu nhiên và cờ; `tracestate` có thể chứa thông tin vendor-specific. Dù vậy, các header này vẫn có thể tiết lộ thông tin về nền tảng quan sát hoặc hành trình request. Cần:

- Không nhét token, password, email, dữ liệu thanh toán hoặc thông tin cá nhân vào `tracestate`.
- Không dùng `tracestate` thay cho Baggage hoặc header nghiệp vụ.
- Giới hạn số lượng và độ dài mục tracestate theo chuẩn.
- Không tin giá trị header đến từ client như dữ liệu đã xác thực.
- Chỉ chuyển tiếp hoặc ghi log những metadata cần thiết qua ranh giới tin cậy.
- Xem xét làm sạch context ở ingress nếu hệ thống không muốn giữ trạng thái do bên ngoài cung cấp.

Nếu cần truyền metadata nghiệp vụ an toàn, định nghĩa schema và allowlist riêng, giới hạn kích thước, kiểm tra giá trị tại nơi nhận và không đưa secret vào header.

## 11. Chẩn đoán lỗi propagation

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mỗi dịch vụ có trace ID khác nhau | Header không được inject/extract hoặc bị proxy loại bỏ | Kiểm tra `traceparent` tại từng hop và propagator đang cấu hình |
| Trace ID giống nhưng parent-child sai | Header được inject trước khi client span thành current hoặc extract sai thời điểm | Kiểm tra thứ tự tạo span, `makeCurrent()` và inject/extract |
| Không thấy `tracestate` ở dịch vụ sau | Header bị lọc, sai định dạng hoặc danh sách vượt giới hạn | Kiểm tra header sau mỗi proxy và quy tắc giới hạn |
| Không có span tại backend dù traceparent có sampled flag | SDK/exporter/Collector gặp lỗi hoặc sampler/processor khác can thiệp | Kiểm tra span recording, exporter logs và Collector pipeline |
| Trace từ Internet tạo quá nhiều dữ liệu | Ingress tin sampled flag từ nguồn không tin cậy | Kiểm tra root sampler và chính sách trust boundary |
| Trace bị tách sau gateway | Gateway không inject context mới hoặc header không được chuyển tiếp | Kiểm tra instrumentation gateway và header outbound |

Khi chẩn đoán, lấy một request cụ thể và kiểm tra giá trị traceparent ở từng ranh giới: trước khi gửi, sau proxy, khi server nhận và khi server gọi dịch vụ kế tiếp. Trace ID nên giữ nguyên trong cùng trace; parent ID thay đổi theo span phát request. Sau khi xác nhận propagation, mới kiểm tra sampler, exporter và Collector nếu span vẫn không xuất hiện.

## Checklist triển khai

- [ ] Dùng W3C Trace Context propagator cho `traceparent` và `tracestate`.
- [ ] Hiểu đúng version, trace ID, parent ID và trace flags của `traceparent`.
- [ ] Giữ nguyên trace ID qua các hop và dùng span hiện hành làm parent ID khi inject.
- [ ] Dùng parent-based sampling khi cần kế thừa quyết định từ parent.
- [ ] Xử lý header không hợp lệ bằng propagator chuẩn, không tự đoán ID.
- [ ] Giữ các mục `tracestate` hợp lệ của vendor khác và tuân thủ giới hạn danh sách.
- [ ] Cấu hình gateway/proxy để chuyển tiếp hoặc tái inject context theo đúng vai trò.
- [ ] Không dùng trace context làm cơ chế xác thực hoặc nơi chứa dữ liệu nhạy cảm.
- [ ] Tránh inject/extract thủ công khi Java agent hoặc framework instrumentation đã làm việc đó.
- [ ] Kiểm tra propagation tại từng hop trước khi điều tra exporter và backend.

`traceparent` tạo nên mối liên hệ xuyên dịch vụ bằng trace ID, parent span ID và trace flags. `tracestate` bổ sung trạng thái riêng của các hệ thống tracing mà vẫn giữ khả năng tương tác theo chuẩn chung. Khi OpenTelemetry Java dùng W3C propagator và các gateway chuyển tiếp header đúng cách, các span từ nhiều dịch vụ Java/Spring Boot có thể được nối thành một trace nhất quán và dễ chẩn đoán.
