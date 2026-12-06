# Ghi Attributes với khóa có kiểu dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò của `AttributeKey<T>` và `Attributes` trong OpenTelemetry Java.
- Chọn đúng kiểu string, boolean, long, double hoặc array cho một attribute.
- Khai báo các khóa dùng chung dưới dạng hằng số có kiểu dữ liệu.
- Ghi attributes lên span, span event, link, metric measurement và log record.
- Thiết kế tên thuộc tính nhất quán, kiểm soát cardinality và tránh dữ liệu nhạy cảm.
- Kiểm thử kiểu và giá trị attributes trước khi xuất telemetry qua OTLP.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Trong một trace, attributes bổ sung thông tin về request, thao tác database, message hoặc nghiệp vụ để người vận hành hiểu điều gì đã xảy ra.

Một ứng dụng có thể ghi `order.id` dưới dạng chuỗi ở một service và số nguyên ở service khác. Backend khi đó nhận hai kiểu dữ liệu cho cùng một tên thuộc tính, gây khó khăn khi lọc, truy vấn hoặc tổng hợp. OpenTelemetry Java cung cấp `AttributeKey<T>` để khai báo tên khóa gắn với kiểu dữ liệu, giúp mã nguồn nhất quán hơn và phát hiện một số lỗi ngay khi biên dịch.

## 1. Attribute và AttributeKey

Attribute là một cặp key-value mô tả một đặc điểm của telemetry. Ví dụ:

```text
http.request.method = "POST"
http.response.status_code = 201
app.order.is_priority = true
app.order.processing.duration = 0.245
```

Trong OpenTelemetry Java, `AttributeKey<T>` đại diện cho tên thuộc tính cùng kiểu giá trị `T`. `T` giúp API biết kiểu dữ liệu dự kiến khi ghi giá trị.

| Kiểu Java trong AttributeKey | Kiểu attribute | Ví dụ |
|---|---|---|
| `AttributeKey<String>` | String | `http.request.method = "POST"` |
| `AttributeKey<Boolean>` | Boolean | `app.order.is_priority = true` |
| `AttributeKey<Long>` | Integer 64-bit | `http.response.status_code = 201L` |
| `AttributeKey<Double>` | Số thực 64-bit | `app.order.risk_score = 0.82` |
| `AttributeKey<List<String>>` | Mảng string | `app.validation.rules = ["address", "sku"]` |
| `AttributeKey<List<Long>>` | Mảng integer 64-bit | `app.retry.delays_ms = [100L, 250L]` |
| `AttributeKey<List<Boolean>>` | Mảng boolean | `app.validation.results = [true, false]` |
| `AttributeKey<List<Double>>` | Mảng số thực | `app.sample.values = [0.1, 0.5]` |

OpenTelemetry attribute hỗ trợ các giá trị scalar và mảng đồng nhất. Không truyền trực tiếp object tùy ý, entity JPA, DTO, map lồng nhau hoặc exception object làm attribute value. Hãy chuyển thành một giá trị đơn giản có ý nghĩa và kiểu rõ ràng.

## 2. Khai báo khóa có kiểu dữ liệu

Nên khai báo khóa dùng chung dưới dạng `static final` để các lớp trong ứng dụng tái sử dụng cùng tên và kiểu.

```java
import io.opentelemetry.api.common.AttributeKey;

public final class OrderAttributes {
    private OrderAttributes() {}

    public static final AttributeKey<String> CHANNEL =
        AttributeKey.stringKey("app.order.channel");

    public static final AttributeKey<Long> ITEM_COUNT =
        AttributeKey.longKey("app.order.item_count");

    public static final AttributeKey<Boolean> PRIORITY =
        AttributeKey.booleanKey("app.order.is_priority");

    public static final AttributeKey<Double> RISK_SCORE =
        AttributeKey.doubleKey("app.order.risk_score");
}
```

Các factory method phổ biến gồm:

- `AttributeKey.stringKey(name)` tạo khóa String.
- `AttributeKey.booleanKey(name)` tạo khóa Boolean.
- `AttributeKey.longKey(name)` tạo khóa integer 64-bit.
- `AttributeKey.doubleKey(name)` tạo khóa số thực 64-bit.
- `AttributeKey.stringArrayKey(name)`, `longArrayKey(name)`, `booleanArrayKey(name)` và `doubleArrayKey(name)` tạo khóa cho mảng cùng kiểu.

Ví dụ sử dụng các khóa đã khai báo:

```java
span.setAttribute(OrderAttributes.CHANNEL, channel);
span.setAttribute(OrderAttributes.ITEM_COUNT, (long) items.size());
span.setAttribute(OrderAttributes.PRIORITY, priority);
span.setAttribute(OrderAttributes.RISK_SCORE, riskScore);
```

Nếu truyền một giá trị không tương thích với kiểu của khóa, Java compiler thường phát hiện lỗi. Ví dụ `AttributeKey<Long>` không nhận một `String`. Điều này giảm lỗi do viết tên key và kiểu value không thống nhất ở nhiều nơi.

### 2.1. Vì sao nên dùng khóa dùng chung?

Khai báo khóa ở một nơi giúp:

- Tránh lỗi chính tả khi lặp lại tên attribute.
- Giữ kiểu dữ liệu nhất quán giữa các lớp và dịch vụ.
- Tập trung tài liệu về ý nghĩa của thuộc tính.
- Dễ tìm nơi ghi, kiểm thử và thay đổi thuộc tính.
- Giảm nguy cơ cùng một key bị dùng với các kiểu khác nhau.

Không cần tạo một lớp chứa mọi key trong hệ thống. Có thể chia theo miền như `HttpAttributes`, `OrderAttributes`, `PaymentAttributes` hoặc theo module sở hữu thuộc tính.

### 2.2. Kiểu dữ liệu không thay thế quy ước ngữ nghĩa

`AttributeKey<Long>` cho biết value là số nguyên 64-bit; nó không chứng minh tên key hoặc ý nghĩa value đúng với semantic conventions. Ví dụ, mã trạng thái HTTP cần dùng tên và kiểu theo HTTP conventions của phiên bản đang áp dụng. Trước khi tự khai báo key chuẩn, hãy kiểm tra instrumentation hoặc semantic conventions đã cung cấp thuộc tính tương ứng chưa.

Với thuộc tính riêng của ứng dụng, nên dùng namespace riêng như `app.order.channel` hoặc `app.payment.provider`. Tránh tạo tên tùy ý trùng với thuộc tính chuẩn nhưng có ý nghĩa khác.

## 3. Chọn kiểu dữ liệu phù hợp

### 3.1. String

Dùng String cho tên, trạng thái, loại thao tác, route template hoặc giá trị phân loại có tập lựa chọn rõ ràng.

```java
private static final AttributeKey<String> PAYMENT_METHOD =
    AttributeKey.stringKey("app.payment.method");

span.setAttribute(PAYMENT_METHOD, "card");
```

Không dùng String cho mọi giá trị chỉ vì nó tiện. Một số thuộc tính có kiểu số hoặc boolean sẽ dễ truy vấn và tổng hợp hơn nếu được ghi đúng kiểu.

### 3.2. Boolean

Dùng Boolean cho trạng thái đúng/sai, ví dụ đơn hàng có ưu tiên hay thao tác có được retry hay không.

```java
private static final AttributeKey<Boolean> RETRIED =
    AttributeKey.booleanKey("app.request.retried");

span.setAttribute(RETRIED, retryCount > 0);
```

Tránh ghi chuỗi `"true"` hoặc `"false"` nếu ý nghĩa của thuộc tính là boolean. Boolean giúp backend lọc và biểu diễn đúng kiểu dữ liệu.

### 3.3. Long

Dùng `long` cho số đếm, kích thước, số lần thử hoặc mã số nguyên. Java `int` có thể được chuyển sang `long` khi ghi attribute.

```java
private static final AttributeKey<Long> RETRY_COUNT =
    AttributeKey.longKey("app.request.retry_count");

span.setAttribute(RETRY_COUNT, (long) retryCount);
```

OTel attribute integer sử dụng số nguyên 64-bit. Nếu domain có số nguyên lớn, hãy giữ kiểu `long` từ nguồn thay vì chuyển sang String.

### 3.4. Double

Dùng `double` cho điểm số, tỷ lệ hoặc phép đo dạng số thực khi attribute là mô tả của span/log. Với phép đo theo thời gian hoặc số lượng cần tổng hợp, hãy cân nhắc dùng metric instrument thay vì chỉ gắn một attribute.

```java
private static final AttributeKey<Double> FRAUD_SCORE =
    AttributeKey.doubleKey("app.payment.fraud_score");

span.setAttribute(FRAUD_SCORE, 0.82d);
```

Không dùng `double` để biểu diễn giá trị tiền cần độ chính xác thập phân tuyệt đối. Nếu cần ghi số tiền, cân nhắc lưu số nguyên theo đơn vị nhỏ nhất cùng mã tiền tệ, ví dụ `amount_minor=12500L` và `currency=VND`, với quy ước đơn vị được ghi rõ.

### 3.5. Array

Dùng array khi một thuộc tính thực sự là một danh sách các giá trị cùng kiểu, chẳng hạn danh sách validation code hoặc tập feature được bật.

```java
import java.util.List;
import io.opentelemetry.api.common.AttributeKey;

private static final AttributeKey<List<String>> VALIDATION_RULES =
    AttributeKey.stringArrayKey("app.validation.rules");

span.setAttribute(VALIDATION_RULES,
    List.of("address_present", "sku_valid", "stock_available"));
```

Danh sách nên có kích thước giới hạn và ý nghĩa ổn định. Không ghi toàn bộ danh sách ID người dùng, order ID hoặc nội dung request vào array attribute. Ưu tiên danh sách ngắn các mã phân loại đã được kiểm soát.

## 4. Attributes collection

Khi cần tạo nhiều thuộc tính cùng lúc, OpenTelemetry Java cung cấp `Attributes` như một collection bất biến của các cặp key-value.

```java
import io.opentelemetry.api.common.Attributes;

Attributes attributes = Attributes.builder()
    .put(OrderAttributes.CHANNEL, channel)
    .put(OrderAttributes.ITEM_COUNT, (long) items.size())
    .put(OrderAttributes.PRIORITY, priority)
    .build();
```

`Attributes.builder()` là nơi thêm hoặc cập nhật các cặp. `build()` tạo collection để gắn vào span event, link hoặc API nhận `Attributes`.

Ví dụ thêm event vào span:

```java
span.addEvent("order.validated", attributes);
```

Attributes collection hữu ích khi một nhóm thuộc tính cùng mô tả một sự kiện hoặc liên kết. Với một thuộc tính đơn lẻ trên span, có thể gọi trực tiếp `span.setAttribute(key, value)`.

### 4.1. Tính bất biến và tái sử dụng

Sau khi build, `Attributes` là collection bất biến. Có thể tái sử dụng một collection nếu các giá trị thực sự giống nhau và không chứa dữ liệu thay đổi theo request. Không lưu `Attributes` có request ID, user ID hoặc giá trị riêng của một request vào biến static để dùng chung cho request khác.

Với array attribute, ưu tiên danh sách bất biến như `List.of(...)` và không thay đổi danh sách sau khi ghi. Không dùng một mutable list dùng chung giữa nhiều request.

### 4.2. Xử lý key trùng

Trong một collection, không nên thêm cùng một key nhiều lần với giá trị khác nhau. Nếu cần cập nhật giá trị, hãy tạo collection mới hoặc quyết định rõ giá trị cuối cùng trước khi build. Cũng không dùng cùng tên key với kiểu dữ liệu khác nhau giữa các nơi ghi.

## 5. Ghi attributes lên Span, Event và Link

### 5.1. Span attributes

Span mô tả một đơn vị công việc trong trace. Attributes bổ sung thông tin có thể giúp phân loại hoặc chẩn đoán span.

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute(OrderAttributes.CHANNEL, channel);
    span.setAttribute(OrderAttributes.ITEM_COUNT, (long) items.size());
    orderService.create(items);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Các key ở ví dụ là thuộc tính riêng của ứng dụng. Nếu span mô tả HTTP, database hoặc messaging, ưu tiên semantic conventions tương ứng thay vì tự đặt lại các trường chuẩn.

### 5.2. Event attributes

Event đánh dấu một thời điểm có ý nghĩa trong vòng đời span. Ví dụ, span xử lý đơn hàng có thể ghi event `order.validated` với các thuộc tính mô tả kết quả kiểm tra.

```java
private static final AttributeKey<String> VALIDATION_RESULT =
    AttributeKey.stringKey("app.order.validation_result");

Attributes validationAttributes = Attributes.builder()
    .put(OrderAttributes.ITEM_COUNT, (long) items.size())
    .put(VALIDATION_RESULT, "passed")
    .build();

span.addEvent("order.validated", validationAttributes);
```

Event nên đại diện cho một mốc đáng chú ý, không dùng thay cho log dòng liên tục. Không ghi toàn bộ dữ liệu đầu vào vào event.

### 5.3. Link attributes

Span link biểu diễn quan hệ giữa span hiện tại với một span context khác mà không nhất thiết là quan hệ cha-con. Link attributes có thể mô tả lý do hoặc loại liên kết.

```java
Attributes linkAttributes = Attributes.builder()
    .put(AttributeKey.stringKey("app.message.relation"), "batch_member")
    .build();

Span span = tracer.spanBuilder("orders.batch.process")
    .addLink(messageContext, linkAttributes)
    .startSpan();
```

Ví dụ giả định `messageContext` là `SpanContext` hợp lệ đã được extract hoặc lưu từ message. Link hữu ích khi một batch xử lý nhiều message hoặc khi công việc bất đồng bộ có nhiều nguồn đầu vào.

## 6. Attributes trong Metrics và Logs

### 6.1. Metric measurement attributes

Metric attributes trở thành dimensions để nhóm và tổng hợp phép đo. Do đó, cần đặc biệt chú ý cardinality.

```java
private static final AttributeKey<String> ORDER_CHANNEL =
    AttributeKey.stringKey("app.order.channel");

LongCounter ordersCreated = meter.counterBuilder("app.orders.created")
    .setDescription("Number of successfully created orders")
    .setUnit("{order}")
    .build();

ordersCreated.add(1, Attributes.of(ORDER_CHANNEL, channel));
```

Nếu `channel` chỉ có một số giá trị như `web`, `mobile`, `store`, dimension này có thể phù hợp. Không thêm `order.id` hoặc `user.id` làm metric attributes vì mỗi giá trị riêng lẻ có thể tạo một time series mới.

### 6.2. Log record attributes

Log record có thể mang attributes để mô tả sự kiện, ví dụ loại thanh toán hoặc mã kết quả. Khi dùng OpenTelemetry Logs API, các key có kiểu dữ liệu cũng giúp thống nhất cấu trúc log.

```java
logger.logRecordBuilder()
    .setBody("Payment authorization completed")
    .setAttribute(AttributeKey.stringKey("app.payment.provider"), "bank-a")
    .setAttribute(AttributeKey.booleanKey("app.payment.approved"), true)
    .emit();
```

Ví dụ mô tả Logs API; `logger` cần được tạo từ OpenTelemetry LoggerProvider đã cấu hình. Nếu ứng dụng dùng SLF4J/Logback và Collector thu gom stdout, hãy dùng structured logging và mapping phù hợp. Trace ID/span ID trong MDC là context correlation; không nên nhầm chúng với Resource attributes.

### 6.3. Cùng một ý nghĩa, nhiều signal

Một thuộc tính như `app.order.channel` có thể xuất hiện trên span, metric và log nếu có mục đích rõ ràng. Tuy nhiên, cùng tên và cùng kiểu không có nghĩa phải ghi ở mọi nơi. Hãy chọn signal dựa trên câu hỏi cần trả lời:

- Span: request hoặc thao tác cụ thể có đặc điểm gì?
- Metric: cần nhóm và tổng hợp theo dimension nào?
- Log: sự kiện cụ thể nào đã xảy ra và có chi tiết nào cần điều tra?

## 7. Tên khóa và semantic conventions

Tên attribute cần ổn định, dễ hiểu và nhất quán giữa các dịch vụ. Với thuộc tính riêng, dùng namespace của ứng dụng hoặc domain để tránh va chạm.

Ví dụ:

| Tên khóa | Kiểu | Ý nghĩa |
|---|---|---|
| `app.order.channel` | String | Kênh tạo đơn hàng. |
| `app.order.item_count` | Long | Số mặt hàng trong đơn. |
| `app.order.is_priority` | Boolean | Đơn hàng có ưu tiên hay không. |
| `app.payment.risk_score` | Double | Điểm rủi ro theo mô hình ứng dụng. |
| `app.validation.rules` | Array of String | Các mã rule đã được áp dụng. |

Với thuộc tính chuẩn như HTTP method, response status, database system hoặc messaging destination, hãy dùng semantic conventions đúng phiên bản. Instrumentation libraries hoặc artifact semantic conventions có thể cung cấp hằng số typed key; tên class và package phụ thuộc phiên bản artifact.

Không tạo hai key khác nhau chỉ vì cách viết khác nhau, ví dụ `order.channel`, `app.order.channel` và `orderChannel` cùng biểu diễn một khái niệm. Hãy thống nhất một tên và tài liệu hóa kiểu dữ liệu của nó.

## 8. Cardinality và dữ liệu nhạy cảm

Kiểu dữ liệu không quyết định một attribute có an toàn cho metrics hay không. Một `Long` như user ID vẫn có thể có cardinality rất cao; một String như HTTP method có thể có cardinality thấp.

| Attribute | Cardinality thường gặp | Khuyến nghị |
|---|---|---|
| HTTP method | Thấp | Phù hợp cho span và metric. |
| Route template | Thấp đến vừa nếu chuẩn hóa | Dùng route template, tránh raw path. |
| Order channel | Thấp nếu tập giá trị hữu hạn | Có thể dùng làm metric dimension. |
| HTTP status code | Thấp | Phù hợp theo convention. |
| Request ID | Rất cao | Không dùng làm metric dimension; chỉ ghi trace/log khi cần. |
| User ID | Rất cao và có thể nhạy cảm | Tránh thu thập hoặc áp dụng chính sách nghiêm ngặt. |
| Email/token | Nhạy cảm | Không ghi vào telemetry. |
| Exception message | Có thể rất cao và chứa dữ liệu | Không dùng làm metric attribute; lọc trước khi ghi log/trace. |

Trước khi ghi attribute, hãy hỏi: giá trị này có cần thiết để điều tra không, có tập giá trị giới hạn không, có chứa dữ liệu nhạy cảm không, và nó thuộc signal nào? Collector processor có thể lọc dữ liệu, nhưng không thay thế kiểm soát tại nguồn.

## 9. Các lỗi kiểu dữ liệu thường gặp

### 9.1. Một key được ghi bằng nhiều kiểu

Ví dụ một service ghi `app.order.item_count` là `Long`, service khác ghi cùng key là String `"5"`. Backend có thể không thể tổng hợp hoặc truy vấn thống nhất. Hãy định nghĩa key và kiểu ở một thư viện dùng chung hoặc tài liệu schema.

### 9.2. Dùng String cho số hoặc Boolean

Ghi `"503"` thay vì số nguyên `503`, hoặc `"false"` thay vì Boolean `false`, làm giảm khả năng lọc và tổng hợp theo kiểu. Chọn kiểu đúng với ý nghĩa của trường.

### 9.3. Dùng Double cho số cần độ chính xác tuyệt đối

Số thực nhị phân có thể không biểu diễn chính xác một số thập phân. Với tiền tệ hoặc giá trị cần chính xác, dùng số nguyên theo đơn vị nhỏ nhất hoặc một quy ước khác được tài liệu hóa rõ.

### 9.4. Ghi object tùy ý

Không gọi `toString()` trên DTO lớn rồi đưa toàn bộ kết quả vào attribute. Cách này tạo payload khó truy vấn, có thể lộ dữ liệu và làm tăng kích thước span. Chọn một vài trường có ý nghĩa và chuyển về kiểu scalar/array được hỗ trợ.

### 9.5. Array không đồng nhất

Một array attribute phải chứa các phần tử cùng kiểu. Không trộn String, Long và Boolean trong cùng một danh sách. Nếu cần mô tả nhiều loại thông tin, hãy dùng các key riêng.

## 10. Kiểm thử Attributes trong Java

Kiểm thử nên xác minh cả tên, kiểu và giá trị, không chỉ kiểm tra span có tồn tại.

### 10.1. Unit test với in-memory exporter

Với instrumentation thủ công, có thể dùng `InMemorySpanExporter` và SDK testing để thu span. Sau khi kết thúc span, kiểm tra:

- Span có đúng tên và kind.
- Attribute key xuất hiện với giá trị đúng.
- String, Boolean, Long, Double và array giữ đúng kiểu.
- Event/link attributes được gắn đúng vị trí.
- Không có key bị ghi bằng kiểu khác ở một nhánh code.
- Không có dữ liệu nhạy cảm hoặc giá trị cardinality cao ngoài dự kiến.

Tên method truy cập dữ liệu của exporter/test API có thể thay đổi theo phiên bản; hãy dùng phiên bản `opentelemetry-sdk-testing` tương thích với SDK trong dự án.

### 10.2. Kiểm thử metrics

Dùng metric reader hoặc exporter trong test để kiểm tra tên metric, instrument type, đơn vị và attributes của data point. Đặc biệt kiểm tra số lượng tổ hợp dimensions khi chạy với nhiều giá trị đầu vào.

### 10.3. Kiểm thử logs

Nếu dùng OpenTelemetry Logs SDK, kiểm tra body, severity, timestamp, Resource và typed attributes. Nếu dùng structured logging qua stdout, kiểm tra JSON/log schema trước khi Collector nhận dữ liệu.

### 10.4. Kiểm thử tương thích xuyên dịch vụ

Tạo một request đi qua ít nhất hai dịch vụ và xác nhận các thuộc tính dùng chung có cùng tên, kiểu và ý nghĩa. Kiểm tra dashboard hoặc truy vấn backend có thể lọc cùng key mà không cần ép kiểu thủ công.

## 11. Quy trình thiết kế typed attributes

1. **Xác định câu hỏi quan sát.** Attribute phải giúp trả lời câu hỏi về request, thao tác hoặc sự kiện.
2. **Kiểm tra semantic conventions.** Nếu đã có key chuẩn, dùng đúng tên và kiểu của convention.
3. **Chọn namespace cho thuộc tính riêng.** Ví dụ `app.order.*` hoặc `app.payment.*`.
4. **Chọn kiểu dữ liệu.** Dùng String, Boolean, Long, Double hoặc array đồng nhất theo ý nghĩa.
5. **Khai báo `AttributeKey<T>` dùng chung.** Đặt key ở module sở hữu và tái sử dụng trong các instrumentation.
6. **Chọn signal phù hợp.** Không đưa mọi chi tiết vào metric; không dùng span thay cho log sự kiện.
7. **Đánh giá cardinality và privacy.** Loại bỏ ID hoặc dữ liệu nhạy cảm không cần thiết.
8. **Kiểm thử dữ liệu xuất ra.** Kiểm tra key, type, value, Resource, scope và schema backend.

## 12. Những nhầm lẫn thường gặp

- **`AttributeKey<T>` chỉ là hằng số tên.** Nó còn gắn tên với kiểu giá trị dự kiến.
- **Kiểu đúng nghĩa là semantic convention đúng.** Kiểu chỉ là một phần; tên và ý nghĩa vẫn phải khớp quy ước.
- **Mọi số đều nên là Double.** Số đếm và mã nguyên nên dùng Long; phép đo thực mới cân nhắc Double.
- **Long ID phù hợp làm metric dimension vì không phải String.** Cardinality phụ thuộc số giá trị khác nhau, không phụ thuộc kiểu.
- **Attributes collection có thể sửa sau khi build.** `Attributes` là collection bất biến; hãy tạo collection mới khi cần dữ liệu khác.
- **Có thể đưa object hoặc map vào attribute.** Chỉ dùng kiểu scalar và array được hỗ trợ; chuyển object thành các trường đơn giản có chọn lọc.
- **Cùng một key có thể mang kiểu khác nhau ở mỗi dịch vụ.** Cần thống nhất schema xuyên dịch vụ để truy vấn đáng tin cậy.

## 13. Checklist tự đánh giá

- [ ] Tôi giải thích được `AttributeKey<T>` và `Attributes`.
- [ ] Tôi chọn đúng String, Boolean, Long, Double hoặc array cùng kiểu.
- [ ] Tôi khai báo các key dùng chung dưới dạng hằng số có kiểu.
- [ ] Tôi dùng semantic conventions cho thuộc tính chuẩn.
- [ ] Tôi dùng namespace riêng cho thuộc tính nghiệp vụ.
- [ ] Tôi ghi attributes đúng vị trí trên span, event, link, metric hoặc log.
- [ ] Tôi kiểm soát cardinality và loại bỏ dữ liệu nhạy cảm.
- [ ] Tôi không truyền object tùy ý hoặc array không đồng nhất.
- [ ] Tôi kiểm thử tên, kiểu và giá trị của attributes.
- [ ] Tôi xác nhận các dịch vụ dùng cùng key có cùng kiểu và ý nghĩa.

## Kết luận

`AttributeKey<T>` giúp ứng dụng Java gắn tên attribute với kiểu dữ liệu dự kiến, còn `Attributes` gom nhiều cặp key-value thành collection có thể dùng cho span event, link và các API telemetry khác. Dùng khóa typed được khai báo tập trung giúp giảm lỗi chính tả và sai kiểu giữa các lớp. Tuy nhiên, kiểu dữ liệu chỉ là một phần của thiết kế: tên và ý nghĩa cần tuân theo semantic conventions, metric dimensions phải có cardinality phù hợp, và dữ liệu nhạy cảm phải được loại bỏ. Khi schema attributes được kiểm thử và chia sẻ nhất quán, traces, metrics và logs trở nên dễ truy vấn và liên kết hơn trong hệ thống Java/Spring Boot.
