# Baggage: dữ liệu truyền kèm và mục đích sử dụng

Khi một request đi qua nhiều dịch vụ Java/Spring Boot, trace context giúp các span ở những tiến trình khác nhau thuộc cùng một trace. Tuy nhiên, đôi khi dịch vụ phía sau còn cần một ít thông tin xuyên suốt request để bổ sung ngữ cảnh xử lý, chẳng hạn loại luồng nghiệp vụ hoặc phiên bản hợp đồng mà request đang sử dụng. OpenTelemetry cung cấp **Baggage** cho mục đích truyền các cặp key-value như vậy cùng context.

Baggage là dữ liệu ngữ cảnh được truyền từ dịch vụ này sang dịch vụ khác qua các header hoặc metadata của giao thức. Nó giúp các thành phần phía sau có thể đọc cùng một thông tin mà không cần thêm tham số vào mọi lời gọi hàm. Vì Baggage có thể vượt qua nhiều ranh giới dịch vụ, dữ liệu đưa vào phải nhỏ, có mục đích rõ ràng và được kiểm soát chặt chẽ.

## Baggage là gì?

Baggage là một tập các mục key-value gắn với OpenTelemetry Context. Mỗi mục có khóa và giá trị dạng chuỗi, có thể kèm metadata theo định dạng của W3C Baggage. Khi propagator phù hợp được bật, Baggage được inject vào request đi và extract từ request đến, nhờ đó các dịch vụ downstream có thể đọc các mục đã được truyền.

Ví dụ, một request đi qua ba dịch vụ:

```text
API Gateway
  | Baggage: request.class=priority
  v
Order Service
  | Baggage: request.class=priority
  v
Inventory Service
```

Nếu gateway đặt `request.class=priority` vào Baggage và các dịch vụ hỗ trợ W3C Baggage propagation, dịch vụ đơn hàng và dịch vụ kho có thể đọc giá trị đó trong context hiện tại. Thông tin này có thể giúp phân loại log hoặc bổ sung thuộc tính chẩn đoán khi cần.

Baggage không phải một loại span, metric hay log. Nó là dữ liệu context được truyền qua các ranh giới giao tiếp. Việc Baggage có được ghi vào span attributes hoặc logs hay không phụ thuộc vào mã ứng dụng hoặc instrumentation cụ thể; không nên giả định mọi Baggage entry tự động xuất hiện trong telemetry.

## Phân biệt Baggage với Trace Context

Trace Context và Baggage thường được truyền cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Mục đích | Dữ liệu điển hình |
| --- | --- | --- |
| W3C Trace Context (`traceparent`, `tracestate`) | Duy trì định danh trace và quan hệ giữa các span qua dịch vụ. | Trace ID, parent span ID, trace flags và state dành cho vendor. |
| W3C Baggage (`baggage`) | Truyền các cặp key-value bổ sung theo request. | `request.class=priority`, `workflow.name=checkout`. |

Trace Context cần thiết để ghép các span thành trace phân tán. Baggage là tùy chọn và chỉ nên mang thông tin bổ sung thực sự cần cho downstream. Một request có thể có trace context mà không có Baggage.

Ví dụ các HTTP header có thể xuất hiện cùng nhau:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
baggage: request.class=priority,workflow.name=checkout
```

`traceparent` nhận diện trace và span cha. Header `baggage` mang dữ liệu key-value. Không dùng Baggage để tự tạo trace ID hoặc thay thế cơ chế parent-child của span.

## Baggage khác Span Attributes và Resource như thế nào?

Ba khái niệm này đều có thể chứa key-value nhưng phạm vi và mục đích khác nhau:

| Khái niệm | Phạm vi | Câu hỏi cần trả lời |
| --- | --- | --- |
| Resource attributes | Thực thể tạo telemetry | Dịch vụ hoặc tiến trình nào tạo dữ liệu? |
| Span attributes | Một thao tác cụ thể | Span này đang thực hiện thao tác gì với thông tin nào? |
| Baggage | Context được truyền giữa các thành phần | Dịch vụ downstream cần biết thêm thông tin nào của request? |

Ví dụ `service.name=order-service` là Resource attribute; `http.request.method=POST` có thể là span attribute; `request.class=priority` có thể là Baggage nếu các dịch vụ phía sau cần đọc nó. Baggage không tự động trở thành Resource attribute hoặc span attribute. Nếu cần tìm kiếm Baggage trong trace, mã ứng dụng có thể chủ động đọc giá trị và ghi vào span attribute phù hợp, sau khi kiểm tra chính sách dữ liệu.

## W3C Baggage propagation qua HTTP

W3C Baggage định nghĩa header HTTP tên `baggage`. Các mục được biểu diễn dưới dạng danh sách key-value, phân tách bằng dấu phẩy. Giá trị cần tuân theo quy tắc mã hóa của chuẩn; ký tự đặc biệt có thể được percent-encode. Một ví dụ đơn giản:

```http
baggage: request.class=priority,workflow.name=checkout
```

Khi request đi qua một dịch vụ, instrumentation hoặc propagator thực hiện hai thao tác:

1. **Extract:** đọc header từ request đến và đưa các mục Baggage hợp lệ vào Context hiện tại.
2. **Inject:** đọc Baggage trong Context và ghi vào header của request đi.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory Service
    C->>O: HTTP request + traceparent + baggage
    Note over O: Extract Baggage vào Context
    O->>I: HTTP request + traceparent + baggage
    Note over I: Extract Baggage để xử lý
    I-->>O: HTTP response
    O-->>C: HTTP response
```

Trong Java, OpenTelemetry có propagator W3C Baggage. Với Java agent và các HTTP client/server được hỗ trợ, việc inject/extract có thể diễn ra tự động nếu propagator được bật. Nếu dùng thư viện giao tiếp riêng, nhóm phát triển cần cấu hình propagator và tích hợp inject/extract vào carrier của giao thức đó.

## Cấu hình propagator trong Java/Spring Boot

Với Java agent, có thể chọn các propagator qua biến môi trường `OTEL_PROPAGATORS`. Ví dụ:

```bash
export OTEL_PROPAGATORS=tracecontext,baggage
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar app.jar
```

`tracecontext` bật W3C Trace Context; `baggage` bật W3C Baggage. Cần xác minh agent và instrumentation thư viện đang dùng hỗ trợ propagator đã chọn. Việc bật propagator không tự bảo đảm mọi giao thức hoặc thư viện nội bộ đều inject/extract; các điểm giao tiếp phải có instrumentation hoặc tích hợp phù hợp.

Nếu ứng dụng tự cấu hình SDK, có thể thiết lập propagator trong quá trình khởi tạo. Ví dụ:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(
                io.opentelemetry.context.propagation.TextMapPropagator.composite(
                        W3CTraceContextPropagator.getInstance(),
                        W3CBaggagePropagator.getInstance())))
        .build();
```

Đoạn mã minh họa việc đăng ký hai propagator W3C. Trong ứng dụng thực tế, cần kết hợp cấu hình này với tracer/meter/logger provider và exporter của SDK đang dùng. Nếu Java agent đã quản lý SDK, để agent quản lý propagator theo cấu hình thay vì tạo thêm một SDK độc lập.

## Tạo và đọc Baggage bằng OpenTelemetry Java API

Ứng dụng có thể tạo Baggage entry từ Context hiện tại. Ví dụ sau thêm `request.class=priority` trong phạm vi một thao tác:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void processOrder() {
    Baggage baggage = Baggage.current().toBuilder()
            .put("request.class", "priority")
            .build();

    Context context = baggage.storeInContext(Context.current());
    try (Scope scope = context.makeCurrent()) {
        reserveInventory();
        chargePayment();
    }
}
```

`Baggage.current()` đọc Baggage hiện tại; `toBuilder()` tạo bản builder dựa trên các entry đang có; `put()` thêm hoặc cập nhật một entry; `storeInContext()` đặt Baggage vào Context mới. `makeCurrent()` kích hoạt context trong phạm vi `Scope`, và `try-with-resources` khôi phục context trước đó khi thoát khối.

Để đọc giá trị ở downstream:

```java
String requestClass = Baggage.current()
        .getEntryValue("request.class");

if ("priority".equals(requestClass)) {
    // Áp dụng xử lý phù hợp với chính sách của dịch vụ.
}
```

Giá trị có thể là `null` nếu entry không tồn tại. Mã ứng dụng phải xử lý trường hợp thiếu hoặc không hợp lệ. Không nên mặc định Baggage luôn có mặt, vì client bên ngoài có thể không gửi, propagator có thể không bật hoặc một dịch vụ trung gian có thể loại bỏ header.

## Baggage trong xử lý bất đồng bộ

Trong Java, Baggage là một phần của Context. Khi chuyển công việc sang executor, callback hoặc `CompletableFuture`, cần bảo đảm context chứa Baggage được truyền và khôi phục trong thread thực thi. Nếu context không được truyền, downstream code có thể không đọc được Baggage dù request ban đầu đã có entry.

Ví dụ capture context hiện tại khi tạo tác vụ:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    String requestClass = Baggage.current()
            .getEntryValue("request.class");
    processWithClass(requestClass);
}));
```

`Context.wrap` tạo wrapper để context đã capture trở thành current khi task chạy. Với framework hoặc thư viện đã hỗ trợ context propagation, ưu tiên cơ chế tích hợp đó. Tránh giữ `Scope` mở trên thread gọi trong lúc chờ tác vụ chạy ở thread khác; scope cần có vòng đời ngắn trong đúng thread thực thi.

## Baggage qua messaging và công việc nền

Với message broker, Baggage có thể được truyền trong message headers hoặc metadata cùng với trace context. Producer inject context vào message; consumer extract context khi nhận message. Nhờ vậy, consumer có thể đọc thông tin đã được truyền từ request ban đầu.

```text
HTTP request
  -> Order Service
       -> publish OrderCreated
            headers:
              traceparent: ...
              baggage: workflow.name=checkout
                 -> Order Consumer
                      đọc workflow.name từ Context
```

Việc inject/extract phụ thuộc instrumentation của messaging client và broker. Nếu thư viện không được hỗ trợ tự động, cần tích hợp propagator vào message carrier theo API của thư viện. Không giả định Baggage tự động đi qua mọi hàng đợi, scheduler hoặc hệ thống lưu trữ; một số nền tảng có thể loại bỏ hoặc giới hạn metadata.

Khi message được giữ lâu trong queue, hãy cân nhắc Baggage có còn phù hợp tại thời điểm consumer xử lý hay không. Không truyền những giá trị tạm thời hoặc bí mật chỉ vì chúng có trong request ban đầu. Với batch gồm nhiều message độc lập, không gộp Baggage của một message làm context chung cho tất cả; mỗi message cần giữ context và quan hệ trace thích hợp.

## Mục đích sử dụng phù hợp

Baggage phù hợp với thông tin bổ sung nhỏ, không nhạy cảm và cần được truyền qua nhiều dịch vụ. Một số trường hợp có thể cân nhắc:

- Phân loại luồng nghiệp vụ, ví dụ `workflow.name=checkout`.
- Nhận diện phiên bản hợp đồng hoặc schema không nhạy cảm, ví dụ `contract.version=v2`.
- Ghi nhận nhóm xử lý đã được chuẩn hóa, ví dụ `request.class=priority`, nếu chính sách hệ thống cho phép.
- Truyền một nhãn chẩn đoán ngắn để downstream có thể thêm vào logs hoặc span attributes theo allowlist.

Baggage không nên dùng làm kho dữ liệu nghiệp vụ, cơ chế xác thực hoặc kênh truyền payload. Nếu downstream cần dữ liệu nghiệp vụ đầy đủ, hãy dùng request/message schema hoặc gọi dịch vụ có thẩm quyền. Nếu cần truyền credential, token hoặc thông tin phân quyền, hãy dùng cơ chế bảo mật được thiết kế cho mục đích đó, không dùng Baggage.

## Rủi ro bảo mật, kích thước và cardinality

Baggage thường được truyền qua ranh giới dịch vụ và có thể tới hệ thống do bên thứ ba vận hành. Bất kỳ dịch vụ nào trong chuỗi cũng có thể đọc các giá trị đó. Do vậy, không đưa vào Baggage:

- Access token, session cookie, API key, mật khẩu hoặc credential.
- Dữ liệu cá nhân, email, số điện thoại hoặc thông tin thanh toán.
- Nội dung request, dữ liệu nghiệp vụ chi tiết hoặc thông tin bí mật.
- Giá trị do client tùy ý cung cấp mà chưa được xác thực và chuẩn hóa.

Ngoài bảo mật, Baggage có thể làm header lớn hơn ở mọi lời gọi downstream. Nhiều entry hoặc giá trị dài làm tăng kích thước request, có thể vượt giới hạn proxy, gateway hoặc server. Giá trị có cardinality cao cũng có thể làm tăng chi phí nếu được sao chép vào span attributes hoặc logs.

Áp dụng các nguyên tắc sau:

1. Dùng allowlist cho key được phép truyền.
2. Giới hạn số entry và độ dài key/value theo chính sách của hệ thống.
3. Xác thực và chuẩn hóa giá trị trước khi đưa vào Context.
4. Chỉ truyền tới các dịch vụ cần dùng; loại bỏ Baggage khi đi qua ranh giới không tin cậy.
5. Không tự động sao chép toàn bộ Baggage vào span attributes hoặc logs.
6. Theo dõi kích thước header và lỗi request do metadata vượt giới hạn.

Không dùng Baggage để quyết định quyền truy cập hoặc bỏ qua kiểm tra bảo mật ở downstream. Một client có thể tự gửi header Baggage với giá trị giả mạo. Dịch vụ nhận phải xem dữ liệu là đầu vào không đáng tin cậy, chỉ dùng sau khi kiểm tra theo chính sách.

## Kiểm tra Baggage đã được truyền đúng

Để kiểm tra trong môi trường thử nghiệm, tạo một entry không nhạy cảm ở dịch vụ đầu tiên, gửi request tới dịch vụ tiếp theo và đọc Baggage trong Context tại downstream:

1. Bật propagator `tracecontext,baggage` ở các tiến trình liên quan.
2. Tạo `request.class=priority` trong Context của request thử nghiệm.
3. Gọi endpoint downstream qua HTTP client đã được instrument.
4. Ở downstream, đọc `Baggage.current().getEntryValue("request.class")`.
5. Xác minh giá trị nhận được là `priority` và trace context vẫn liên kết các span.
6. Thử request không có Baggage để xác nhận downstream xử lý giá trị thiếu an toàn.

Nếu cần kiểm tra ở tầng HTTP, có thể quan sát header `baggage` tại client và server trong môi trường test. Không bật log toàn bộ header trong production vì header có thể chứa dữ liệu không mong muốn. Nếu Baggage mất giữa các dịch vụ, kiểm tra propagator, instrumentation của client/server, context scope và proxy/gateway có lọc header hay không.

## Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Downstream không đọc được entry | Chưa bật Baggage propagator hoặc context không được inject/extract. | Kiểm tra `OTEL_PROPAGATORS`, instrumentation và header. |
| Baggage có ở HTTP request nhưng API trả `null` | Entry bị loại, sai key, hoặc context không current tại nơi đọc. | Kiểm tra chính tả key, extract và context scope. |
| Baggage mất sau khi submit executor | Context không được truyền sang thread mới. | Capture context và dùng wrapper hoặc tích hợp context propagation. |
| Header quá lớn | Quá nhiều entry hoặc giá trị dài. | Giới hạn key/value, allowlist và loại bỏ dữ liệu không cần thiết. |
| Giá trị downstream không đáng tin | Client có thể tự gửi Baggage tùy ý. | Xác thực và chuẩn hóa; không dùng Baggage làm căn cứ phân quyền. |
| Trace liên kết nhưng không có Baggage | Trace Context và Baggage là hai propagator riêng. | Bật cả `tracecontext` và `baggage` nếu cần cả hai. |

## Nguyên tắc sử dụng trong hệ thống Java/Spring Boot

- Chỉ dùng Baggage khi có nhu cầu truyền ngữ cảnh nhỏ qua ranh giới dịch vụ.
- Dùng W3C Baggage propagator cùng Trace Context khi cần cả hai loại thông tin.
- Đặt và đọc Baggage qua OpenTelemetry Context API; quản lý `Scope` bằng `try-with-resources`.
- Bảo đảm context được truyền qua executor, callback, messaging và các client không đồng bộ.
- Không coi Baggage là span attribute, log hoặc dữ liệu nghiệp vụ; chỉ sao chép có chọn lọc khi có mục đích.
- Không truyền bí mật, dữ liệu cá nhân, credential hoặc giá trị không được kiểm soát.
- Giới hạn kích thước, số entry và phạm vi dịch vụ nhận Baggage.
- Kiểm thử trường hợp thiếu, sai định dạng, bị proxy loại bỏ và giá trị do client gửi.

Baggage giúp các dịch vụ Java/Spring Boot chia sẻ một lượng nhỏ ngữ cảnh xuyên suốt request mà không phải thêm tham số vào mọi API nghiệp vụ. Hãy dùng nó cho metadata đã được chuẩn hóa và thật sự cần ở downstream, bật propagator phù hợp, giữ context qua các ranh giới đồng bộ/bất đồng bộ và kiểm soát chặt dữ liệu được truyền. Khi được dùng đúng phạm vi, Baggage bổ sung cho Trace Context và giúp traces, metrics, logs có thể được phân tích với ngữ cảnh nghiệp vụ nhất quán.
