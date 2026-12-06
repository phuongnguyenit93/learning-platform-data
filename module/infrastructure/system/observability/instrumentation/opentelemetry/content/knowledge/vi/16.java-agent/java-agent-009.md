# Annotation và tùy chọn đo phương thức theo khả năng được hỗ trợ

OpenTelemetry Java Agent có thể tạo span cho một phương thức nghiệp vụ mà không cần viết thủ công toàn bộ vòng đời span. Hai cách thường dùng là gắn annotation `@WithSpan` lên phương thức và cấu hình method instrumentation của Java Agent cho những class/method được chọn.

Annotation phù hợp khi nhóm phát triển có thể sửa mã nguồn và muốn khai báo rõ ranh giới nghiệp vụ ngay tại method. Tùy chọn method instrumentation phù hợp khi cần quan sát một số method đã có sẵn mà không muốn thêm annotation vào mã nguồn. Cả hai đều dựa vào khả năng instrumentation của agent; chỉ thêm annotation dependency vào ứng dụng không tự làm phát sinh span.

## 1. Annotation hoạt động cùng Java Agent

OpenTelemetry Java instrumentation annotations cung cấp các annotation để mô tả method cần tạo span và tham số cần ghi thành span attribute. Các annotation thường dùng:

- `@WithSpan`: yêu cầu instrumentation tạo span quanh method.
- `@SpanAttribute`: đánh dấu tham số method cần đưa vào attributes của span.

Dependency annotation thường dùng trong Maven:

```xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-instrumentation-annotations</artifactId>
</dependency>
```

Nếu dự án quản lý phiên bản bằng OpenTelemetry Instrumentation BOM, dependency có thể kế thừa version từ BOM. Hãy đồng bộ version annotation artifact với dòng instrumentation/agent mà dự án sử dụng.

Annotation chỉ là metadata trên bytecode. OpenTelemetry Java Agent hoặc một instrumentation implementation tương thích phải đọc annotation và áp dụng logic tạo span. Nếu ứng dụng chỉ có OpenTelemetry API/SDK nhưng không có instrumentation xử lý annotation, method sẽ không tự được instrument chỉ nhờ annotation.

## 2. Dùng @WithSpan để tạo span quanh method

Ví dụ service Spring Boot:

```java
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.instrumentation.annotations.WithSpan;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    @WithSpan(value = "order.submit", kind = SpanKind.INTERNAL)
    public OrderResult submit(CreateOrderCommand command) {
        validate(command);
        reserveInventory(command);
        return saveOrder(command);
    }

    private void validate(CreateOrderCommand command) {
        // Validate nghiệp vụ.
    }

    private void reserveInventory(CreateOrderCommand command) {
        // Gọi inventory service.
    }

    private OrderResult saveOrder(CreateOrderCommand command) {
        // Lưu đơn hàng.
        return OrderResult.accepted();
    }
}
```

Khi method được gọi và instrumentation hỗ trợ annotation, agent tạo span `order.submit` quanh lần thực thi method. Span được kết thúc theo lifecycle do instrumentation quản lý, kể cả khi method ném exception theo cách mà instrumentation hỗ trợ.

Các điểm cần nhớ:

- `@WithSpan` đặt trên method muốn quan sát.
- `value` cho phép khai báo tên span ổn định.
- `kind` mô tả vai trò của span, ví dụ INTERNAL hoặc CLIENT.
- Nếu không khai báo tên, tên mặc định phụ thuộc quy tắc của instrumentation/version; nên chỉ định rõ khi tên là một phần hợp đồng quan sát.
- Không tự gọi `end()` trên span được tạo và quản lý bởi annotation instrumentation.

Span tạo bởi `@WithSpan` thường lấy Context hiện hành làm parent. Nếu method được gọi trong HTTP request đã được agent instrument, span nghiệp vụ sẽ trở thành con của span request khi Context được truyền đúng.

## 3. Chọn SpanKind phù hợp

SpanKind mô tả vai trò của thao tác trong trace, không phải mức độ quan trọng của method.

| SpanKind | Khi dùng | Ví dụ |
| --- | --- | --- |
| `INTERNAL` | Công việc nội bộ trong tiến trình | `order.submit`, `inventory.reserve` |
| `CLIENT` | Một thao tác gọi hệ thống bên ngoài | Một client operation tùy chỉnh chưa có instrumentation |
| `SERVER` | Nhận request từ hệ thống khác | Một server boundary tùy chỉnh chưa được agent hỗ trợ |
| `PRODUCER` | Phát message | Gửi message qua transport tự xây dựng |
| `CONSUMER` | Nhận hoặc xử lý message | Consumer boundary tùy chỉnh |

Với method nghiệp vụ thông thường, `INTERNAL` thường phù hợp. Không đặt `CLIENT` chỉ vì method gọi một repository hoặc helper nội bộ. Nếu HTTP client, JDBC hoặc messaging library đã được agent instrument, hãy để instrumentation tương ứng tạo span kỹ thuật.

## 4. Ghi tham số bằng @SpanAttribute

`@SpanAttribute` đánh dấu tham số cần ghi thành span attribute. Dùng tên attribute ổn định và có ý nghĩa truy vấn.

```java
import io.opentelemetry.instrumentation.annotations.SpanAttribute;
import io.opentelemetry.instrumentation.annotations.WithSpan;

@WithSpan("order.submit")
public OrderResult submit(
        @SpanAttribute("order.channel") String channel,
        @SpanAttribute("order.priority") boolean priority) {

    return processOrder(channel, priority);
}
```

Span có thể chứa attributes:

- `order.channel=mobile`
- `order.priority=true`

Chỉ đánh dấu các tham số thực sự hữu ích cho chẩn đoán. Không đưa toàn bộ request object, access token, mật khẩu, cookie, dữ liệu thanh toán hoặc payload lớn thành span attributes. Với ID có cardinality cao như order ID, cân nhắc nhu cầu điều tra, quyền riêng tư và chi phí backend trước khi ghi.

Không giả định mọi kiểu Java đều được chuyển đổi thành attribute giống nhau. Hãy dùng các kiểu scalar được instrumentation hỗ trợ và kiểm tra tài liệu của phiên bản agent khi muốn ghi kiểu phức tạp. Nếu cần biểu diễn object, nên trích xuất một vài giá trị nhỏ, an toàn và có kiểu rõ ràng thay vì serialize toàn bộ object.

## 5. Kết hợp annotation với Context và span hiện hành

Span do `@WithSpan` tạo sẽ được kích hoạt trong Context theo cách instrumentation quản lý. Các lời gọi bên trong method có thể tạo span con thông qua agent hoặc OpenTelemetry API.

Mã nghiệp vụ có thể bổ sung thông tin vào span hiện hành:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.instrumentation.annotations.WithSpan;

@WithSpan("payment.authorize")
public PaymentResult authorize(PaymentCommand command) {
    Span.current().setAttribute(
        "payment.provider",
        command.provider()
    );

    return paymentClient.authorize(command);
}
```

Ở đây, `@WithSpan` quản lý vòng đời span `payment.authorize`; mã method chỉ thêm attribute. HTTP client instrumentation có thể tạo span con cho lời gọi `paymentClient` nếu client library được hỗ trợ.

Không lưu span hiện hành vào field của Spring singleton để dùng cho request khác. Không kết thúc span do annotation instrumentation sở hữu. Nếu cần lifecycle đặc biệt, hãy tạo span thủ công bằng Tracer và quản lý Scope/end trong chính mã tạo span.

## 6. Instrument method không dùng annotation bằng Java Agent

Một số phiên bản OpenTelemetry Java Agent hỗ trợ cấu hình method instrumentation để chọn class và method cần tạo span. Tùy chọn thường được dùng là `otel.instrumentation.methods.include`.

Ví dụ cấu hình qua system property:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  '-Dotel.instrumentation.methods.include=com.example.orders.OrderService[submit,validate];com.example.inventory.InventoryService[reserve]' \
  -jar application.jar
```

Hoặc qua environment variable:

```bash
# POSIX shell
export OTEL_INSTRUMENTATION_METHODS_INCLUDE='com.example.orders.OrderService[submit,validate];com.example.inventory.InventoryService[reserve]'
```

Trong PowerShell, đặt cùng giá trị bằng `$env:OTEL_INSTRUMENTATION_METHODS_INCLUDE = 'com.example.orders.OrderService[submit,validate];com.example.inventory.InventoryService[reserve]'`.

Cú pháp minh họa liệt kê class đầy đủ tên package, sau đó là các method trong dấu ngoặc vuông. Có thể khai báo nhiều class selector, phân tách bằng dấu chấm phẩy. Cần kiểm tra cú pháp, giới hạn match và trạng thái hỗ trợ trong tài liệu đúng phiên bản agent đang triển khai; đây là khả năng phụ thuộc phiên bản và không nên giả định có mặt trong mọi bản Java Agent.

Method instrumentation phù hợp khi:

- Không thể sửa source code của thư viện nội bộ.
- Muốn thử nghiệm tracing cho một số method cụ thể.
- Cần quan sát một điểm nghiệp vụ trước khi quyết định thêm annotation.
- Muốn bổ sung span cho code legacy mà không thay đổi binary/source.

Nên bắt đầu với một danh sách method hẹp. Instrument quá nhiều method nhỏ có thể tạo rất nhiều span, làm tăng overhead và khiến trace khó đọc.

## 7. Chọn annotation hay method include?

| Tiêu chí | `@WithSpan` | Method include |
| --- | --- | --- |
| Thay đổi source | Có | Không nhất thiết |
| Chỉ định tên span tại method | Có thể khai báo rõ bằng annotation | Theo quy tắc của agent/version |
| Gắn tham số bằng annotation | Có thể dùng `@SpanAttribute` | Không nên giả định có cơ chế tham số tương đương |
| Phạm vi chọn | Method có annotation được hỗ trợ | Class/method được cấu hình |
| Quản lý trong code review | Dễ thấy tại method | Nằm trong cấu hình deployment |
| Phù hợp | Mã nghiệp vụ do nhóm sở hữu | Legacy hoặc thử nghiệm instrumentation |

Không có cách nào luôn tốt hơn. Chọn theo quyền kiểm soát source, yêu cầu triển khai và khả năng của agent. Nếu method quan trọng và thuộc mã nguồn do nhóm sở hữu, annotation làm ranh giới tracing hiển thị ngay tại code. Nếu cần quan sát tạm thời hoặc không thể sửa source, method include có thể tiện hơn.

## 8. Khi cần kiểm soát chi tiết, dùng OpenTelemetry API

Annotation phù hợp với span đơn giản bao quanh method. Nếu cần thêm event, attributes theo điều kiện, thay đổi status hoặc kiểm soát ranh giới bất đồng bộ, dùng Tracer API có thể rõ ràng hơn.

```java
Span span = tracer.spanBuilder("order.submit")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.channel", channel);
    span.addEvent("order.validation.started");

    OrderResult result = processOrder();

    span.setAttribute("order.result", "accepted");
    return result;
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Với cách thủ công, ứng dụng sở hữu span do mình tạo và phải bảo đảm Scope đóng đúng cách, span kết thúc đúng một lần. Không kết hợp annotation và manual span quanh cùng một thao tác nếu cả hai chỉ mô tả một ranh giới; trace sẽ có span trùng.

## 9. Exception và kết quả method

Instrumentation của `@WithSpan` có thể quan sát method kết thúc bình thường hoặc ném exception theo khả năng của phiên bản đang dùng. Với span thủ công, ứng dụng chịu trách nhiệm ghi exception và status theo kết quả thao tác.

Không nên đánh dấu span thành công trước khi toàn bộ công việc mà span đại diện kết thúc. Nếu exception được xử lý và method trả về kết quả dự phòng, hãy quyết định status dựa trên semantics của thao tác chứ không chỉ dựa trên việc có exception từng xảy ra.

Nếu cùng exception đã được ghi trên span kỹ thuật con, tránh ghi lặp không cần thiết trên mọi span cha. Span nghiệp vụ có thể ghi nhận kết quả cuối cùng hoặc event tóm tắt nếu điều đó giúp điều tra.

## 10. Phương thức bất đồng bộ và lifecycle của span

Với method trả về `CompletableFuture`, `CompletionStage`, Reactor `Mono`/`Flux` hoặc kiểu bất đồng bộ khác, cần xác minh instrumentation cụ thể kết thúc span ở thời điểm nào.

Một method có thể trả về publisher/future trước khi công việc thực sự hoàn tất. Nếu span kết thúc ngay khi method trả về, nó chỉ đo thời gian tạo hoặc trả đối tượng bất đồng bộ, không đo toàn bộ thời gian xử lý. Một số instrumentation/version có hỗ trợ theo dõi completion cho các kiểu trả về nhất định; không nên giả định mọi kiểu async đều được hỗ trợ giống nhau.

Đối với tác vụ bất đồng bộ:

- Dùng integration của framework để truyền Context qua scheduler/executor nếu có.
- Xác minh span bao trùm thời gian thực hiện mà nhóm muốn đo.
- Nếu cần lifecycle riêng, tạo span thủ công và kết thúc tại completion/cancellation thực tế.
- Không giữ Scope mở trên thread request trong khi task chạy ở worker thread.
- Xử lý task rejection, exception, timeout và cancellation để span không bị bỏ quên hoặc kết thúc hai lần.

## 11. Tránh span trùng với auto-instrumentation

Java Agent có thể đã tạo span cho HTTP server, HTTP client, JDBC, messaging hoặc executor. Khi thêm annotation hoặc method include, cần xem trace hiện tại trước để chọn ranh giới mới.

Ví dụ:

| Span tự động đã có | Span method mới | Đánh giá |
| --- | --- | --- |
| HTTP server `POST /orders` | `order.submit` | Bổ sung nghiệp vụ, thường hữu ích |
| HTTP client `POST /payments` | Method chỉ bao đúng HTTP call | Có thể trùng; xem lại phạm vi |
| JDBC query | `order.persist` bao nhiều bước persistence | Có thể bổ sung nếu có ý nghĩa nghiệp vụ |
| Kafka producer | Method chỉ gọi producer một lần | Có thể trùng với span producer |

Span nghiệp vụ nên bao trùm một bước có ý nghĩa riêng. Span kỹ thuật tự động mô tả ranh giới thư viện. Hai lớp có thể lồng nhau nếu mỗi span trả lời một câu hỏi khác nhau.

## 12. Tên span, attributes và cardinality

Tên span cần ổn định giữa các lần gọi. Nên dùng:

- `order.submit`
- `inventory.reserve`
- `payment.authorize`

Tránh tên có giá trị động:

- `order.submit.12345`
- `payment.authorize.user-987`
- `inventory.reserve.sku-ABC`

ID động nên được cân nhắc làm attribute nếu thực sự cần truy vết và được phép lưu. Không đưa secret hoặc dữ liệu cá nhân vào tên/attributes.

Với `@SpanAttribute`, chọn key ổn định và kiểu nhất quán. Các giá trị có cardinality cao có thể làm tăng chi phí index và truy vấn. Không dùng span attributes như kho lưu payload.

## 13. Kiểm tra annotation và method instrumentation

Sau khi cấu hình, gửi request thử qua method được chọn và xác minh:

1. Agent khởi động với đúng JAR và version.
2. Annotation dependency có mặt trên classpath nếu code dùng `@WithSpan`.
3. Instrumentation xử lý annotation được hỗ trợ và không bị disable.
4. Method include được cấu hình đúng cú pháp theo phiên bản.
5. Span xuất hiện với tên và SpanKind dự kiến.
6. Span có parent phù hợp với request hiện hành.
7. Attributes từ `@SpanAttribute` có đúng tên và kiểu.
8. Exception được phản ánh đúng khi method thất bại.
9. Async span có lifecycle đúng với thời điểm completion.
10. Không có span trùng với HTTP/JDBC/messaging auto-instrumentation.
11. Collector nhận được trace và backend hiển thị đúng Resource.

Nếu không thấy span, kiểm tra agent debug log trong môi trường thử nghiệm, tên method/class, classloader, cấu hình module và sampler. Span có thể đã được tạo nhưng bị DROP hoặc exporter không gửi được; cần phân biệt các trường hợp này.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Thêm `@WithSpan` nhưng không có span | Thiếu Java Agent hoặc annotation instrumentation không hoạt động | Kiểm tra agent/version và hỗ trợ annotation |
| `@SpanAttribute` không xuất hiện | Tham số chưa được đánh dấu hoặc kiểu không được hỗ trợ | Kiểm tra annotation, key và kiểu dữ liệu |
| Span name khó nhóm | Dùng tên động hoặc mặc định không phù hợp | Đặt tên ổn định bằng annotation hoặc API |
| Span method không có parent | Context không được truyền tới method | Kiểm tra server/client và async propagation |
| Có hai span cho cùng HTTP call | Method instrumentation trùng client instrumentation | Giữ span kỹ thuật, điều chỉnh ranh giới span nghiệp vụ |
| Async span kết thúc quá sớm | Instrumentation không theo dõi completion của kiểu trả về | Kiểm tra hỗ trợ version hoặc quản lý lifecycle thủ công |
| Method include không có hiệu lực | Cú pháp hoặc option không được hỗ trợ trong version hiện tại | Đối chiếu tài liệu/version của Java Agent |
| Trace quá nhiều span nhỏ | Instrument quá rộng hoặc method helper | Thu hẹp danh sách method và đánh giá giá trị chẩn đoán |

## 15. Checklist triển khai

- [ ] Xác nhận Java Agent và instrumentation version tương thích.
- [ ] Thêm annotation artifact tương thích nếu dùng `@WithSpan`/`@SpanAttribute`.
- [ ] Đặt `@WithSpan` trên method có ranh giới nghiệp vụ rõ.
- [ ] Chọn tên span ổn định và SpanKind phù hợp.
- [ ] Chỉ đánh dấu tham số cần thiết bằng `@SpanAttribute`.
- [ ] Không ghi secret, payload lớn hoặc dữ liệu cá nhân không cần thiết.
- [ ] Kiểm tra method include theo đúng cú pháp/version agent nếu dùng.
- [ ] Giới hạn số method được instrument.
- [ ] Xác minh parent context và span lifecycle.
- [ ] Kiểm tra riêng method trả về Future/Publisher.
- [ ] Tránh span trùng với auto-instrumentation.
- [ ] Xác nhận trace đến Collector và backend.

Annotation và method instrumentation cung cấp cách khai báo ranh giới span ở mức phương thức. `@WithSpan` và `@SpanAttribute` phù hợp với mã nguồn do nhóm sở hữu; method include hữu ích khi cần chọn method từ cấu hình agent mà không sửa source, nếu phiên bản đang dùng hỗ trợ. Chọn method có ý nghĩa, đặt tên và attributes ổn định, kiểm tra async lifecycle và tránh trùng với instrumentation kỹ thuật sẽ giúp trace Java/Spring Boot vừa có ngữ cảnh nghiệp vụ vừa giữ được chi tiết tự động.
