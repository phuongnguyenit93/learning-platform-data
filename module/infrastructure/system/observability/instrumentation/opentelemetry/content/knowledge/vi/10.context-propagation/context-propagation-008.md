# Phân biệt baggage, ContextKey và thuộc tính span

OpenTelemetry Java có nhiều cách mang thông tin ngữ cảnh, nhưng mỗi cách phục vụ một phạm vi khác nhau. **Baggage** mang các cặp key-value có thể được truyền qua ranh giới dịch vụ. **ContextKey** lưu giá trị có kiểu trong Context của tiến trình hiện tại. **Span attributes** mô tả một span cụ thể và được xuất cùng telemetry của span đó.

Ba cơ chế có thể phối hợp, nhưng không thể thay thế cho nhau. Chọn đúng cơ chế giúp truyền đúng dữ liệu đến đúng nơi, tránh làm lộ thông tin qua HTTP header và giữ trace dễ phân tích.

## 1. Nhìn nhanh sự khác nhau

| Cơ chế | Phạm vi chính | Có tự truyền sang dịch vụ khác? | Được xuất như telemetry? |
| --- | --- | --- | --- |
| Baggage | Ngữ cảnh cần đi cùng request qua nhiều dịch vụ | Có, nếu propagator tương ứng được cấu hình | Không tự trở thành span attribute |
| ContextKey | Dữ liệu nội bộ trong cùng tiến trình | Không; chỉ đi theo Context trong tiến trình | Không tự được xuất |
| Span attributes | Một span cụ thể | Không tự truyền sang dịch vụ khác | Có, cùng span |

Ví dụ, một request đến `order-service` có thể cần mang thông tin phân loại luồng xử lý:

- `Baggage`: `request.class=priority` nếu dịch vụ phía sau cũng cần biết phân loại này.
- `ContextKey`: một đối tượng nội bộ như `RequestPolicy` hoặc cờ điều khiển trong cùng JVM.
- `Span attribute`: `request.class=priority` trên span cần được phân tích trong backend.

Cùng một giá trị có thể xuất hiện ở nhiều cơ chế khi có mục đích rõ ràng. Việc sao chép phải được thực hiện tường minh; OpenTelemetry không tự biến mọi ContextKey hoặc Baggage thành span attributes.

## 2. Baggage: dữ liệu ngữ cảnh có thể truyền xuyên dịch vụ

Baggage là tập các cặp key-value gắn với Context. Nó phù hợp với thông tin nhỏ, có kiểm soát, cần được truyền qua nhiều thành phần trong một luồng xử lý.

Ví dụ:

- Phân loại request như `request.class=priority`.
- Nhóm xử lý hoặc tenant tier nếu chính sách cho phép.
- Một mã chiến dịch không nhạy cảm cần được các dịch vụ phía sau sử dụng.
- Metadata phục vụ định tuyến hoặc áp dụng chính sách đã được cho phép truyền.

Baggage không phải nơi lưu toàn bộ request, dữ liệu nghiệp vụ lớn hoặc bí mật. Giá trị baggage có thể được đưa vào HTTP header hoặc metadata của message, vì vậy cần xem nó như dữ liệu có thể rời khỏi tiến trình và đi qua nhiều hệ thống.

### 2.1 Tạo Baggage và lưu vào Context

Ví dụ tạo baggage trong Java:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Baggage baggage = Baggage.builder()
    .put("request.class", "priority")
    .put("tenant.tier", "gold")
    .build();

Context contextWithBaggage =
    baggage.storeInContext(Context.current());

try (Scope scope = contextWithBaggage.makeCurrent()) {
    processOrder();
}
```

Baggage được tạo độc lập rồi lưu vào Context. Khi Context được kích hoạt, mã chạy trong Scope có thể truy cập baggage hiện hành. Scope đóng sẽ khôi phục Context trước đó.

Trong ứng dụng Spring Boot, việc tạo baggage nên nằm ở ranh giới phù hợp, ví dụ sau khi xác thực và kiểm tra metadata đầu vào. Không nên tin tưởng trực tiếp giá trị do client gửi lên nếu giá trị đó có thể ảnh hưởng đến phân quyền hoặc định tuyến.

### 2.2 Đọc Baggage hiện hành

Có thể đọc giá trị bằng `Baggage.current()`:

```java
Baggage currentBaggage = Baggage.current();

String requestClass =
    currentBaggage.getEntryValue("request.class");

if (requestClass != null) {
    applyRequestPolicy(requestClass);
}
```

Nếu key không tồn tại, giá trị trả về có thể là `null`; hãy xử lý trường hợp thiếu. Baggage là metadata truyền theo request, không phải nguồn xác thực danh tính. Không dùng một giá trị baggage do bên ngoài cung cấp làm bằng chứng người gọi đã được cấp quyền.

### 2.3 Baggage được truyền qua HTTP như thế nào?

Để baggage đi qua ranh giới dịch vụ, cần có propagator xử lý baggage. Với W3C Baggage, các cặp key-value được mã hóa trong HTTP header `baggage`. Trace context thường được truyền riêng trong `traceparent`.

Ví dụ minh họa header:

```http
traceparent: 00-<trace-id>-<parent-span-id>-01
baggage: request.class=priority,tenant.tier=gold
```

Khi dịch vụ nhận request, instrumentation hoặc propagator extract header và đưa baggage vào Context của request. Khi dịch vụ gọi tiếp một dịch vụ khác, propagator inject baggage hiện hành vào outbound request nếu định dạng đó được bật.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant Client
    participant Order as order-service
    participant Payment as payment-service
    Client->>Order: HTTP request
    Note over Order: Extract trace context và baggage
    Order->>Payment: HTTP request + traceparent + baggage
    Note over Payment: Extract vào Context mới
    Payment-->>Order: Response
    Order-->>Client: Response
```

Baggage chỉ được truyền nếu propagator tương ứng được cấu hình và instrumentation sử dụng propagator đó. Chỉ tạo `Baggage` trong Java chưa đủ để bảo đảm header được gửi đi.

## 3. ContextKey: dữ liệu nội bộ trong cùng tiến trình

ContextKey là khóa có kiểu dùng để lưu và lấy giá trị từ OpenTelemetry Context. Nó hữu ích cho dữ liệu phục vụ quá trình thực thi nội bộ, đặc biệt khi muốn truyền thông tin qua call stack hoặc qua task bất đồng bộ đã capture Context.

Ví dụ có thể lưu:

- Một đối tượng policy nội bộ đã được xác thực.
- Nhãn phân loại chỉ dùng trong một tiến trình.
- Một đối tượng correlation nội bộ không cần gửi qua network.
- Một giá trị phục vụ helper hoặc thư viện trong call chain.

ContextKey không phải giao thức truyền dữ liệu xuyên dịch vụ. Khi HTTP client instrumentation inject trace context, ContextKey tùy chỉnh không tự xuất hiện trong header.

### 3.1 Khai báo ContextKey có kiểu

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;

private static final ContextKey<String> REQUEST_CLASS =
    ContextKey.named("request.class");

Context context = Context.current()
    .with(REQUEST_CLASS, "priority");

try (Scope scope = context.makeCurrent()) {
    String requestClass = Context.current().get(REQUEST_CLASS);
    processOrder(requestClass);
}
```

ContextKey giữ kiểu dữ liệu khi đọc và ghi. Tên key giúp nhận diện giá trị trong Context, nhưng không biến nó thành thuộc tính telemetry hay baggage.

Nên khai báo key ở một vị trí ổn định và dùng lại cùng key trong các thành phần cần chia sẻ dữ liệu. Tránh tạo nhiều ContextKey khác nhau với cùng mục đích hoặc tên gây nhầm lẫn.

### 3.2 ContextKey đi qua tác vụ bất đồng bộ

ContextKey đi cùng Context snapshot. Khi capture Context và bọc Runnable bằng `Context.wrap(...)`, worker có thể đọc giá trị đó trong thời gian tác vụ chạy.

```java
Context taskContext = Context.current()
    .with(REQUEST_CLASS, "priority");

executor.execute(taskContext.wrap(() -> {
    String requestClass = Context.current().get(REQUEST_CLASS);
    generateReport(requestClass);
}));
```

Context wrapper kích hoạt snapshot trên worker và khôi phục Context trước đó khi Runnable kết thúc. Scope được quản lý bởi wrapper. Không chuyển một Scope đã mở từ thread request sang thread worker.

### 3.3 ContextKey không tự truyền qua HTTP

Giả sử `REQUEST_CLASS` chứa `priority`. Khi ứng dụng gọi dịch vụ khác, giá trị này không tự động được serialize thành HTTP header. Nếu dịch vụ đích cần dữ liệu, hãy chọn một cách truyền có chủ đích:

- Đưa dữ liệu vào Baggage nếu nó phù hợp để truyền xuyên dịch vụ và được cho phép.
- Đưa vào header hoặc message metadata riêng nếu đó là hợp đồng ứng dụng.
- Không truyền nếu dữ liệu chỉ cần cho xử lý nội bộ.

Không nên giả định mọi giá trị trong Context đều được propagator truyền đi. Propagator chỉ xử lý những loại dữ liệu và định dạng mà nó được thiết kế để hỗ trợ.

## 4. Span attributes: dữ liệu mô tả một span

Span attributes là các cặp key-value gắn với một span. Chúng giúp người vận hành tìm kiếm và phân tích thao tác cụ thể trong trace backend.

Ví dụ:

```java
Span span = Span.current();

if (span.getSpanContext().isValid()) {
    span.setAttribute("request.class", "priority");
    span.setAttribute("order.channel", "mobile");
}
```

Các attributes này được lưu cùng span và được xuất qua trace pipeline nếu span được ghi nhận và export. Chúng không tự động được truyền sang dịch vụ tiếp theo như baggage.

Span attributes phù hợp với thông tin mô tả thao tác:

- HTTP method hoặc route theo semantic conventions.
- Kết quả của một bước nghiệp vụ.
- Loại lỗi.
- Kênh xử lý đơn hàng.
- Số lần retry hoặc một trạng thái quan sát được.

Không nên đưa dữ liệu lớn, bí mật hoặc dữ liệu cá nhân không cần thiết vào attributes. Các thuộc tính có giá trị thay đổi liên tục cũng cần được đánh giá về cardinality và chi phí truy vấn.

### 4.1 Attributes không tự trở thành Context

Khi gọi:

```java
span.setAttribute("request.class", "priority");
```

giá trị được gắn vào span đó. Lời gọi này không cập nhật Baggage, không tạo ContextKey và không thay đổi Context hiện hành.

Nếu span con cần cùng thông tin, có thể:

- Đọc giá trị từ Baggage hoặc ContextKey hiện hành và gắn rõ ràng lên span con.
- Thiết kế instrumentation để thêm attributes tại đúng span.
- Dùng Resource nếu thông tin thực sự mô tả thực thể phát telemetry thay vì một request.

Không sao chép mọi thuộc tính của span cha sang span con một cách tự động. Mỗi span nên mang những attributes có ý nghĩa cho thao tác mà nó đại diện.

## 5. Cùng một thông tin có thể cần ở nhiều phạm vi

Ví dụ `request.class=priority` được xác định tại `order-service`. Dịch vụ cần dùng giá trị này trong xử lý nội bộ, truyền đến `payment-service` và tìm kiếm trace trong backend.

Có thể dùng ba cơ chế theo mục đích:

| Mục đích | Cơ chế | Cách dùng |
| --- | --- | --- |
| Truyền sang payment-service | Baggage | Đưa key-value vào Context và bật baggage propagator |
| Đọc trong helper cùng JVM | ContextKey | Lưu giá trị có kiểu trong Context hiện hành |
| Tìm request trong trace backend | Span attribute | Gắn thuộc tính vào span phù hợp |

Đây là ba bản sao có chủ đích của cùng một khái niệm nghiệp vụ. Cần đảm bảo chúng được tạo từ một nguồn dữ liệu đáng tin cậy và có quy tắc đồng bộ rõ ràng. Nếu giá trị được cập nhật trong quá trình xử lý, hãy xác định liệu dịch vụ downstream và span đã tạo có cần giữ giá trị ban đầu hay giá trị mới.

## 6. Baggage không phải span attributes và cũng không phải Resource

Ba loại dữ liệu thường bị nhầm:

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| Resource attributes | Thực thể phát telemetry | `service.name=order-service` |
| Baggage | Metadata cần truyền theo Context qua các dịch vụ | `request.class=priority` |
| Span attributes | Chi tiết của một thao tác | `order.result=accepted` |

Resource thường mô tả service, instance, version hoặc môi trường. Baggage mô tả metadata cần đi cùng luồng xử lý. Span attributes mô tả thao tác cụ thể.

Không đặt `request.id` hoặc `request.class` vào Resource chỉ vì chúng có mặt trong mọi span của một request. Resource không đại diện cho request; nó đại diện cho nguồn phát telemetry.

## 7. Cấu hình propagator trong OpenTelemetry Java

Để trace context và baggage đi qua HTTP, SDK hoặc Java agent cần cấu hình propagator phù hợp. W3C Trace Context xử lý trace identifiers và sampling flags; W3C Baggage xử lý các cặp baggage.

Trong môi trường dùng Java agent, có thể cấu hình danh sách propagator qua biến:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Với SDK tự cấu hình, cần bảo đảm propagator được chọn trong cấu hình OpenTelemetry. Không chỉ cấu hình Baggage API mà bỏ qua propagator nếu muốn gửi baggage qua network.

Khi dùng HTTP client/server instrumentation, agent hoặc thư viện sẽ thực hiện inject/extract theo propagator đã cấu hình. Với transport tùy chỉnh hoặc message broker chưa có instrumentation, ứng dụng cần tích hợp TextMapPropagator với carrier và getter/setter tương ứng.

### 7.1 Kiểm tra propagation end-to-end

Một kiểm tra hữu ích:

1. Tạo baggage tại ranh giới vào của dịch vụ đầu tiên.
2. Xác nhận `Baggage.current()` đọc được key trong xử lý request.
3. Gọi một dịch vụ downstream qua HTTP client đã instrument.
4. Kiểm tra request có header baggage theo cấu hình.
5. Xác nhận dịch vụ downstream extract được giá trị.
6. Kiểm tra span attributes chỉ xuất hiện ở những span mà ứng dụng chủ động gắn.
7. Xác nhận ContextKey không xuất hiện trong header nếu chưa có cơ chế truyền riêng.

Nếu trace liên kết đúng nhưng baggage không đến downstream, hãy kiểm tra propagator và cấu hình header. Trace Context và Baggage là hai loại dữ liệu riêng; việc truyền `traceparent` không tự chứng minh rằng baggage cũng được truyền.

## 8. Bảo mật và quyền riêng tư của Baggage

Baggage có thể đi qua nhiều dịch vụ và hệ thống trung gian. Một giá trị được thêm ở đầu luồng có thể xuất hiện trong request header ở nhiều hop. Vì vậy, baggage cần được xem như dữ liệu có thể bị quan sát bởi các thành phần nhận request.

Không đưa vào baggage:

- Access token, refresh token, session cookie hoặc API key.
- Mật khẩu, khóa bí mật hoặc thông tin xác thực.
- Email, số điện thoại, địa chỉ hoặc dữ liệu cá nhân nếu không có cơ sở và kiểm soát phù hợp.
- Payload lớn hoặc dữ liệu nghiệp vụ không cần thiết.
- Giá trị do client cung cấp có thể bị lợi dụng để vượt qua chính sách.

Các nguyên tắc:

- Chỉ allowlist những key thực sự cần truyền.
- Xác thực và chuẩn hóa giá trị tại ranh giới tin cậy.
- Giới hạn số lượng key và kích thước tổng thể.
- Xem xét việc loại bỏ baggage khi đi qua ranh giới đối tác hoặc bên ngoài.
- Không dùng baggage để quyết định quyền truy cập hoặc xác thực người dùng.
- Không ghi toàn bộ baggage vào log hoặc span một cách mặc định.

Baggage có thể ảnh hưởng đến kích thước header và bị từ chối bởi proxy hoặc server khi vượt giới hạn. Hãy giữ dữ liệu nhỏ, ổn định và có mục đích rõ ràng.

## 9. Cardinality và chi phí

Baggage không tự tạo metric series, nhưng nếu ứng dụng sao chép giá trị baggage thành metric attributes, giá trị có độ phân biệt cao có thể làm cardinality tăng mạnh. Span attributes cũng có thể làm tăng chi phí lưu trữ và truy vấn, đặc biệt khi chứa ID duy nhất hoặc chuỗi lớn.

Ví dụ:

- `request.class=priority|standard`: tập giá trị nhỏ, thường dễ kiểm soát.
- `tenant.id` với hàng triệu tenant: cần đánh giá kỹ trước khi đưa vào metric dimensions.
- `request.id` duy nhất cho mỗi request: không phù hợp làm metric attribute.
- `user.email`: có thể nhạy cảm và không nên đưa vào baggage hoặc telemetry nếu không cần thiết.

Chọn Baggage vì cần truyền metadata, không phải vì muốn biến mọi giá trị thành dimension trong backend. Chọn span attributes vì cần điều tra span, không phải để thay thế hệ thống lưu trữ dữ liệu nghiệp vụ.

## 10. Ví dụ phối hợp cả ba cơ chế trong Spring Boot

Giả sử một request đã được xác thực tại `order-service`. Ứng dụng muốn:

- Truyền `request.class` đến dịch vụ thanh toán.
- Giữ một đối tượng policy nội bộ trong call chain.
- Tìm các span xử lý request theo `request.class`.

Ví dụ minh họa:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final ContextKey<RequestPolicy> REQUEST_POLICY =
        ContextKey.named("request.policy");

    private final PaymentClient paymentClient;

    public OrderService(PaymentClient paymentClient) {
        this.paymentClient = paymentClient;
    }

    public PaymentResult submit(
            Order order,
            RequestPolicy validatedPolicy) {

        Baggage baggage = Baggage.builder()
            .put("request.class", validatedPolicy.requestClass())
            .build();

        Context context = baggage.storeInContext(Context.current())
            .with(REQUEST_POLICY, validatedPolicy);

        try (Scope scope = context.makeCurrent()) {
            Span currentSpan = Span.current();

            if (currentSpan.getSpanContext().isValid()) {
                currentSpan.setAttribute(
                    "request.class",
                    validatedPolicy.requestClass()
                );
            }

            RequestPolicy policy =
                Context.current().get(REQUEST_POLICY);

            return paymentClient.authorize(order, policy);
        }
    }
}
```

Trong ví dụ này:

- Baggage chứa giá trị cần truyền qua dịch vụ nếu baggage propagator được bật.
- ContextKey giữ đối tượng `RequestPolicy` cho xử lý nội bộ trong tiến trình.
- Span attribute ghi nhận phân loại request trên span hiện hành để tìm kiếm trong backend.
- Scope chỉ kích hoạt Context trong thời gian xử lý của phương thức.

Ví dụ giả định `validatedPolicy` đã được xác thực và `PaymentClient` dùng HTTP client instrumentation hoặc cơ chế truyền phù hợp. Không truyền toàn bộ đối tượng policy qua baggage; chỉ chọn giá trị nhỏ cần thiết cho downstream.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ ContextKey tự đi qua HTTP | Dịch vụ đích không nhận được giá trị | Dùng Baggage hoặc hợp đồng header/message riêng |
| Nghĩ Span attribute tự được inject vào request | Downstream không có metadata mong muốn | Gắn Baggage và cấu hình propagator |
| Bật Baggage API nhưng quên propagator | Baggage không được truyền xuyên dịch vụ | Cấu hình `tracecontext,baggage` và kiểm tra header |
| Đưa token vào Baggage | Bí mật lan truyền qua nhiều hop | Không truyền credential trong baggage |
| Sao chép mọi Baggage thành span attributes | Telemetry phình to, lộ dữ liệu và tăng cardinality | Chỉ allowlist key có ích |
| Dùng Resource cho request metadata | Nguồn phát telemetry bị mô tả sai | Dùng Baggage hoặc span attributes |
| Dùng Baggage làm cơ chế phân quyền | Metadata có thể bị giả mạo hoặc thay đổi | Dùng identity và authorization đã xác thực |
| Dùng span attributes thay cho ContextKey | Dữ liệu nội bộ bị đưa vào telemetry không cần thiết | Dùng ContextKey cho dữ liệu chỉ cần trong JVM |

## 12. Checklist lựa chọn

- [ ] Dữ liệu có cần truyền sang dịch vụ khác không? Nếu có, xem xét Baggage hoặc metadata theo hợp đồng.
- [ ] Dữ liệu chỉ cần dùng trong cùng JVM? Dùng ContextKey hoặc một cơ chế context nội bộ phù hợp.
- [ ] Dữ liệu cần tìm kiếm/phân tích trên một span? Dùng span attributes.
- [ ] Baggage propagator đã được cấu hình và kiểm tra end-to-end chưa?
- [ ] Giá trị baggage đã được xác thực, allowlist và giới hạn kích thước chưa?
- [ ] ContextKey có tên và kiểu dữ liệu nhất quán không?
- [ ] Span attributes có tuân thủ semantic conventions khi phù hợp không?
- [ ] Có tránh sao chép dữ liệu nhạy cảm hoặc cardinality cao không?
- [ ] Resource chỉ chứa thông tin mô tả thực thể phát telemetry?
- [ ] Đã xác minh ContextKey không tự xuất hiện trong HTTP header và span attributes không tự được propagate?

Baggage, ContextKey và span attributes giải quyết ba nhu cầu khác nhau: truyền metadata qua dịch vụ, chia sẻ dữ liệu trong tiến trình và mô tả thao tác trong telemetry. Khi chọn đúng phạm vi, ứng dụng Java/Spring Boot có thể duy trì ngữ cảnh xuyên dịch vụ mà vẫn giữ dữ liệu nội bộ gọn, trace dễ phân tích và ranh giới bảo mật rõ ràng.
