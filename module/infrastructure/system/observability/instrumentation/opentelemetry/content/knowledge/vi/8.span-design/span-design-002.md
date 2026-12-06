# Phân biệt span kỹ thuật và span nghiệp vụ

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt span được tạo bởi instrumentation kỹ thuật với span mô tả một bước nghiệp vụ.
- Chọn ranh giới span có ý nghĩa trong ứng dụng Java/Spring Boot.
- Thiết kế quan hệ cha-con giữa HTTP, database, messaging span và business span.
- Tạo business span bằng OpenTelemetry Java API với tên, kind, attributes và lifecycle phù hợp.
- Quyết định khi nào dùng span, event hoặc link; xử lý lỗi và tác vụ bất đồng bộ đúng ngữ cảnh.
- Tránh span trùng lặp, trace quá chi tiết, cardinality cao và chi phí telemetry không cần thiết.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Spans là các đơn vị công việc cấu thành trace; cách thiết kế span quyết định người vận hành có thể hiểu request đi qua những thành phần nào và bước nghiệp vụ nào gây chậm hoặc thất bại.

Java agent có thể tự động tạo span cho HTTP server/client, JDBC và messaging framework. Những span đó cho biết ứng dụng đã nhận request, gọi dependency hoặc truy cập database như thế nào. Tuy nhiên, chúng thường không thể tự suy ra ý nghĩa nghiệp vụ như “kiểm tra hạn mức”, “giữ hàng” hoặc “phê duyệt thanh toán”. Business span bổ sung ngữ cảnh đó. Khi kết hợp đúng, trace vừa cho thấy đường đi kỹ thuật vừa giải thích công việc mà hệ thống đang thực hiện.

## 1. Span trong một trace

Span biểu diễn một đơn vị công việc có thời điểm bắt đầu và kết thúc. Một span thường có:

- Tên mô tả thao tác.
- Span context gồm trace ID, span ID và trace flags.
- Parent span hoặc quan hệ link với span khác.
- Span kind mô tả vai trò của thao tác.
- Thời gian bắt đầu/kết thúc, attributes, events và status.

Một trace là tập các span liên quan với nhau, thường được nối qua quan hệ cha-con và context propagation. Trace giúp trả lời request đã đi qua đâu; từng span giúp xác định một bước cụ thể mất bao lâu, gọi dependency nào hoặc kết thúc với kết quả gì.

Không phải mỗi lời gọi hàm đều cần một span. Một span hữu ích khi ranh giới công việc có ý nghĩa, có thời lượng hoặc kết quả cần quan sát, và có thể giúp trả lời câu hỏi vận hành. Nếu một span chỉ lặp lại tên method mà không thêm thông tin, nó làm trace dài hơn nhưng không giúp điều tra.

## 2. Span kỹ thuật

Span kỹ thuật mô tả hoạt động ở ranh giới framework, giao thức hoặc dependency. Chúng thường được tạo tự động bởi OpenTelemetry Java agent hoặc instrumentation library.

Ví dụ span kỹ thuật:

| Hoạt động | Span thường gặp | Span kind thường dùng |
|---|---|---|
| Nhận HTTP request | `POST /orders` | `SERVER` |
| Gọi HTTP service khác | `GET inventory-api/items/{sku}` | `CLIENT` |
| Gọi RPC | Tên service/method RPC | `CLIENT` hoặc `SERVER` |
| Gửi message | Publish đến topic/queue | `PRODUCER` |
| Nhận hoặc xử lý message | Consume/process message | `CONSUMER` |
| Truy cập database | Thao tác JDBC/database | `CLIENT` |
| Công việc nội bộ do instrumentation tạo | Thao tác framework nội bộ | `INTERNAL` |

Span kỹ thuật thường tuân theo semantic conventions của HTTP, RPC, database hoặc messaging. Nhờ đó, các dịch vụ dùng cùng instrumentation có thể tạo dữ liệu nhất quán mà không cần mỗi nhóm tự đặt tên và thuộc tính.

### 2.1. Java agent tạo span kỹ thuật như thế nào?

Java agent được nạp cùng JVM và instrument các thư viện nằm trong phạm vi hỗ trợ. Khi một request đến Spring MVC hoặc một HTTP client được instrument thực hiện lời gọi, agent có thể tạo span, lấy thông tin từ framework và truyền trace context qua ranh giới giao tiếp.

Ví dụ, khi `orders-api` nhận `POST /orders` và gọi `inventory-api`, agent có thể tạo:

```text
SERVER  POST /orders
  CLIENT GET inventory-api/items/{sku}
```

Span đầu mô tả request đến; span thứ hai mô tả lời gọi HTTP đi. Nếu ứng dụng truy cập JDBC, instrumentation tương ứng có thể tạo thêm database client span. Phạm vi chính xác phụ thuộc phiên bản agent, framework và thư viện được hỗ trợ.

### 2.2. Giá trị và giới hạn của span kỹ thuật

Span kỹ thuật giúp xác định:

- Request đến dịch vụ nào và trả về trạng thái gì.
- Lời gọi HTTP/RPC hoặc database nào có latency cao.
- Dependency nào trả lỗi hoặc timeout.
- Context có được truyền qua service boundary hay không.
- Một thao tác framework mất bao lâu.

Chúng không nhất thiết cho biết vì sao một nghiệp vụ được thực hiện hoặc bước nào trong quy trình kinh doanh đang chờ. Ví dụ, trace có thể cho thấy ba lời gọi database và hai lời gọi HTTP, nhưng không giải thích lời gọi nào thuộc bước “tính giá”, “giữ kho” hay “ủy quyền thanh toán”.

## 3. Span nghiệp vụ

Business span (span nghiệp vụ) mô tả một bước có ý nghĩa trong quy trình của ứng dụng. Nó thường được tạo thủ công bằng OpenTelemetry API hoặc qua một abstraction như Spring Observation/Micrometer Tracing.

Ví dụ:

- `order.validate`: kiểm tra điều kiện của đơn hàng.
- `order.reserve`: giữ hàng trong kho.
- `payment.authorize`: yêu cầu ngân hàng hoặc cổng thanh toán cấp phép.
- `invoice.issue`: phát hành hóa đơn.
- `shipment.plan`: lập kế hoạch giao hàng.

Business span thường dùng kind `INTERNAL` khi nó mô tả công việc nội bộ trong một service. Nếu span biểu diễn một thao tác giao tiếp qua network hoặc messaging, hãy dùng instrumentation và span kind theo semantics của thao tác đó thay vì ép mọi span thành `INTERNAL`.

### 3.1. Khi nào cần business span?

Tạo business span khi ít nhất một trong các điều kiện sau có ý nghĩa:

- Bước nghiệp vụ có thời lượng cần đo riêng.
- Có thể thất bại vì một lý do nghiệp vụ hoặc dependency cụ thể.
- Bước này kết hợp nhiều lời gọi kỹ thuật và cần một ranh giới tổng hợp.
- Người vận hành cần phân biệt các giai đoạn của một quy trình.
- Có thuộc tính nghiệp vụ an toàn và hữu ích để chẩn đoán.

Không tạo business span cho mọi method, getter, mapper hoặc helper nhỏ. Những thao tác quá nhỏ thường không có giá trị điều tra độc lập. Hãy chọn các bước mà người vận hành hoặc chủ sản phẩm có thể gọi tên và hiểu ý nghĩa.

### 3.2. Business span bổ sung cho technical span

Business span không thay thế span HTTP, JDBC hoặc messaging. Nó cung cấp một lớp ngữ nghĩa cao hơn. Ví dụ:

```text
SERVER  POST /orders
  INTERNAL order.submit
    INTERNAL order.validate
    CLIENT   GET inventory-api/items/{sku}
    INTERNAL order.calculate_total
    CLIENT   POST payment-api/authorizations
    CLIENT   INSERT orders
```

Trace cho thấy `order.submit` là quy trình tổng thể; các business span con giải thích giai đoạn; technical span cho thấy lời gọi dependency thực tế bên trong từng giai đoạn. Quan hệ cha-con phải phản ánh context thực thi, không chỉ là sơ đồ quy trình mong muốn.

## 4. So sánh span kỹ thuật và span nghiệp vụ

| Tiêu chí | Span kỹ thuật | Span nghiệp vụ |
|---|---|---|
| Mục đích | Mô tả giao tiếp, framework hoặc dependency | Mô tả bước trong quy trình ứng dụng |
| Nguồn tạo | Thường là Java agent/instrumentation library | Thường là mã ứng dụng hoặc Observation |
| Ranh giới | HTTP request, RPC, database, message | Validate order, reserve stock, authorize payment |
| Tên | Theo semantic conventions của thao tác | Theo từ vựng nghiệp vụ ổn định |
| Kind | Thường `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER` | Thường `INTERNAL` cho công việc nội bộ |
| Attributes | Method, route, status, database system, destination | Loại đơn hàng, kênh, kết quả nghiệp vụ đã được kiểm soát |
| Người dùng dữ liệu | Platform/SRE/developer | Developer, SRE và nhóm sở hữu nghiệp vụ |
| Cách kiểm chứng | So với framework, dependency và conventions | So với quy trình nghiệp vụ và câu hỏi điều tra |

Hai loại span có thể cùng xuất hiện trong một trace. Một span kỹ thuật cũng có thể chứa business attributes nếu phù hợp, nhưng không nên biến span HTTP hoặc JDBC thành nơi gánh toàn bộ quy trình nghiệp vụ.

## 5. Thiết kế ranh giới và quan hệ cha-con

### 5.1. Bắt đầu từ câu hỏi cần trả lời

Trước khi tạo span, hãy xác định câu hỏi điều tra. Ví dụ:

- Vì sao tạo đơn hàng mất hơn hai giây?
- Bước giữ hàng hay bước thanh toán làm quy trình chậm?
- Một lỗi thanh toán xuất phát từ timeout kỹ thuật hay bị từ chối theo quy tắc nghiệp vụ?
- Request có bị chờ trong hàng đợi trước khi worker xử lý không?

Sau đó xác định ranh giới có thể đo được và đặt span ở nơi bắt đầu/kết thúc của ranh giới đó. Không đặt span chỉ vì một class hoặc method tồn tại.

### 5.2. Dùng parent-child để mô tả công việc lồng nhau

Span con thường là một phần công việc của span cha. Ví dụ `order.submit` có thể là cha của `order.validate`, `order.reserve` và các lời gọi client. Khi span cha đang current, span được tạo tiếp theo sẽ tự kế thừa context hiện tại theo cơ chế mặc định của OpenTelemetry Java.

Một request HTTP có thể có server span ở ngoài cùng. Business span được tạo trong quá trình xử lý request sẽ trở thành span con. Các instrumentation của JDBC hoặc HTTP client chạy bên trong business span có thể tạo thêm span con theo context hiện hành.

Không tạo một span cha giả chỉ để ép các thao tác vào cùng cây. Nếu hai công việc chỉ có quan hệ phụ thuộc hoặc cùng xử lý một message batch nhưng không có quan hệ cha-con tự nhiên, hãy cân nhắc span link.

### 5.3. Tránh lặp lại toàn bộ request

Server span thường đã bao trùm thời gian xử lý HTTP request. Nếu tạo một business span `request.handle` có cùng thời điểm bắt đầu/kết thúc và không thêm ngữ nghĩa, trace sẽ có hai span gần như trùng nhau. Có thể tạo `order.submit` bên trong server span nếu đây là một bước nghiệp vụ rõ ràng, nhưng không cần tạo span tổng quát thứ hai chỉ để đo lại toàn bộ request.

### 5.4. Ví dụ trace của quy trình đặt hàng

```mermaid
flowchart TD
    HTTP[SERVER POST /orders]
    SUBMIT[INTERNAL order.submit]
    VALIDATE[INTERNAL order.validate]
    STOCK[CLIENT inventory lookup]
    PAYMENT[INTERNAL payment.authorize]
    PAYAPI[CLIENT payment gateway request]
    SAVE[CLIENT database insert]
    HTTP --> SUBMIT
    SUBMIT --> VALIDATE
    SUBMIT --> STOCK
    SUBMIT --> PAYMENT
    PAYMENT --> PAYAPI
    SUBMIT --> SAVE
```

Sơ đồ minh họa một cấu trúc có thể có. Cấu trúc thực tế phụ thuộc thứ tự và context của các lời gọi trong ứng dụng. Nếu các thao tác chạy song song, không nên vẽ quan hệ cha-con tuần tự chỉ vì chúng nằm trong cùng một use case.

## 6. Tạo business span bằng OpenTelemetry Java API

Ví dụ sau tạo span cho bước gửi đơn hàng:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

public OrderResult submit(OrderRequest request) {
    Span span = tracer.spanBuilder("order.submit")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("app.order.channel", request.channel());
        span.setAttribute("app.order.item_count", (long) request.items().size());

        OrderResult result = orderWorkflow.submit(request);
        span.setAttribute("app.order.outcome", result.outcome());
        return result;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
```

Ví dụ giả định `tracer` đã được cấu hình và inject từ OpenTelemetry API, còn `request` và `result` là kiểu của ứng dụng. `makeCurrent()` đặt span làm current trong phạm vi `Scope`; try-with-resources bảo đảm context trước đó được khôi phục; `finally` bảo đảm span được kết thúc.

Mặc định, `spanBuilder` kế thừa current context làm parent nếu có. Vì vậy, khi phương thức chạy trong HTTP server span, `order.submit` trở thành span con của server span. Nếu gọi phương thức ngoài context, span có thể trở thành root span; hãy cân nhắc liệu đó có đúng với mô hình trace hay không.

### 6.1. Attributes của business span

Attributes nên trả lời câu hỏi về nghiệp vụ, ví dụ:

- `app.order.channel`: kênh tạo đơn hàng với tập giá trị hữu hạn.
- `app.order.item_count`: số mặt hàng.
- `app.order.outcome`: kết quả như `accepted`, `rejected` hoặc `pending`.
- `app.payment.provider`: loại provider nếu không tiết lộ thông tin nhạy cảm.

Không đưa order ID, email, số điện thoại, token hoặc payload đầy đủ vào span theo mặc định. ID riêng lẻ có cardinality cao; dữ liệu cá nhân cần được bảo vệ. Nếu cần tra cứu một giao dịch cụ thể, hãy áp dụng chính sách dữ liệu và quyền truy cập rõ ràng, đồng thời cân nhắc liệu log có cấu trúc phù hợp hơn.

### 6.2. Tên span nghiệp vụ

Tên span nên:

- Ngắn và ổn định qua các lần triển khai.
- Mô tả động từ và đối tượng, ví dụ `order.validate`, `payment.authorize`.
- Không chứa ID, timestamp, URL động hoặc kết quả riêng lẻ.
- Không phụ thuộc tên class/method nếu tên đó không có ý nghĩa nghiệp vụ.
- Được dùng nhất quán giữa các dịch vụ thực hiện cùng một loại thao tác khi phù hợp.

Tên `order.submit` có thể được giữ ổn định dù code được refactor từ `OrderService.submit()` sang một workflow khác. Tên span phản ánh ý nghĩa quan sát, không nhất thiết phản ánh cấu trúc source code.

## 7. Khi nào dùng Span, Event hoặc Attribute?

Không phải mọi mốc trong một thao tác đều cần span con. Có thể dùng event hoặc attribute để giữ trace gọn.

| Cần mô tả | Cách phù hợp | Ví dụ |
|---|---|---|
| Một đơn vị công việc có thời lượng riêng | Span con | `order.validate` |
| Một mốc xảy ra bên trong span | Span event | `inventory.reservation_confirmed` |
| Một đặc điểm của toàn bộ thao tác | Span attribute | `app.order.channel=web` |
| Quan hệ với một công việc khác không phải parent | Span link | Batch consumer liên kết nhiều message context |

Ví dụ event:

```java
span.addEvent("order.validation.completed",
    Attributes.of(
        AttributeKey.stringKey("app.order.validation_result"), "passed"));
```

Nếu validation chỉ là một mốc nhanh bên trong `order.submit`, event có thể đủ. Nếu validation có nhiều bước, latency đáng kể hoặc cần điều tra độc lập, tạo span `order.validate` sẽ hữu ích hơn.

Không tạo span cho từng vòng lặp nhỏ nếu số lượng phần tử có thể lớn. Một event hoặc attribute tổng hợp có thể mô tả kết quả tốt hơn mà không tạo hàng nghìn span.

## 8. Xử lý lỗi và kết quả nghiệp vụ

Lỗi kỹ thuật và kết quả nghiệp vụ cần được phân biệt. Một khoản thanh toán bị từ chối có thể là kết quả hợp lệ theo quy tắc kinh doanh, không nhất thiết là lỗi hệ thống. Nếu mọi kết quả `rejected` đều được đặt span status `ERROR`, dashboard lỗi có thể phản ánh sai tình trạng dịch vụ.

Ví dụ:

- Gateway timeout hoặc kết nối database thất bại: thao tác kỹ thuật không hoàn thành; span liên quan thường cần ghi nhận lỗi và status phù hợp.
- Thanh toán bị từ chối do hạn mức: có thể ghi `app.payment.outcome=rejected` và event giải thích loại kết quả; không nhất thiết đánh dấu span lỗi nếu request được xử lý đúng theo nghiệp vụ.
- Validation phát hiện dữ liệu không hợp lệ: tùy hợp đồng API và semantics, đây có thể là kết quả nghiệp vụ bình thường hoặc lỗi của thao tác; cần nhất quán với cách hệ thống định nghĩa lỗi.

Khi có exception làm thao tác thất bại, có thể dùng `recordException(error)` và đặt status `ERROR`. Không ghi toàn bộ exception message nếu có thể chứa dữ liệu nhạy cảm. Đừng đánh dấu span cha lỗi chỉ vì một child span có lỗi đã được xử lý và workflow vẫn hoàn thành theo thiết kế.

## 9. Span trong tác vụ bất đồng bộ và messaging

### 9.1. Giữ context khi chuyển thread

Khi business workflow submit tác vụ sang executor, context hiện tại cần được capture và khôi phục trong worker. Nếu không, span con trong worker có thể trở thành root hoặc gắn vào một context khác.

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.recalculate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();
    try (Scope scope = span.makeCurrent()) {
        recalculationService.recalculate(orderId);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
```

Ví dụ giả định `Context`, `tracer`, `Scope` và `orderId` đã có trong ứng dụng. Cần import các kiểu OpenTelemetry tương ứng và xác minh executor chưa được agent/framework propagation tự động để tránh bọc context hai lần.

Một số executor/framework đã được Java agent instrument để propagation tự động. Trước khi bọc thủ công, hãy xác minh instrumentation hiện tại để tránh xử lý trùng hoặc tạo parent không mong muốn.

### 9.2. Producer và consumer span

Với messaging, producer span mô tả việc gửi message; consumer span mô tả việc nhận hoặc xử lý message. Trace context được inject vào message headers và extract ở consumer để nối hai phía.

Business span có thể nằm bên trong consumer span, ví dụ `order.fulfill` mô tả nghiệp vụ xử lý message `orders.created`. Không cần tự tạo một consumer span nếu instrumentation của broker đã tạo span đó; hãy bổ sung business span con nếu cần quan sát bước nghiệp vụ.

### 9.3. Span links cho batch hoặc nhiều nguồn

Một span chỉ có một parent. Nếu một worker xử lý batch gồm nhiều message thuộc nhiều trace, không nên chọn tùy tiện một message làm parent của cả batch. Span links có thể liên kết span xử lý với nhiều span context nguồn.

Links cũng hữu ích cho công việc được lên lịch hoặc xử lý tách rời khi quan hệ với request ban đầu là liên quan nhưng không còn là quan hệ cha-con trực tiếp. Hãy ghi rõ ý nghĩa link bằng attributes có cardinality thấp.

## 10. Sampling và chi phí của business span

Mỗi span bổ sung kích thước trace, lượng dữ liệu export và chi phí lưu trữ/truy vấn. Business span có giá trị khi nó làm rõ quy trình; tạo quá nhiều span nhỏ sẽ tăng chi phí và làm trace khó đọc.

Head sampling thường quyết định giữ trace khi trace/span bắt đầu. Vì vậy, attributes được gắn sau thời điểm bắt đầu không thể dùng để thay đổi quyết định head sampling ban đầu. Tail sampling có thể quyết định sau khi quan sát trace, nhưng cần Collector hoặc thành phần xử lý có khả năng gom các span của cùng trace và được cấp đủ tài nguyên.

Nếu cần ưu tiên trace có lỗi hoặc latency cao, hãy thiết kế sampling policy ở đúng thành phần và xác định attributes có sẵn khi quyết định được đưa ra. Không tạo business span chỉ để “ép” một trace được giữ lại. Cần đo span rate, kích thước trace, tỷ lệ export và chi phí backend sau khi bổ sung instrumentation.

## 11. Tránh instrumentation trùng lặp

Một thao tác có thể bị instrument bởi nhiều lớp:

- Java agent tạo HTTP client span.
- Spring Observation hoặc Micrometer Tracing cũng tạo span cho cùng HTTP client.
- Mã ứng dụng tự tạo custom span bao quanh đúng lời gọi đó.

Kết quả có thể là nhiều span cùng tên hoặc cùng thời gian, làm người đọc không biết span nào đại diện cho thao tác thực. Trước khi thêm span thủ công, hãy kiểm tra trace hiện tại với agent và framework đang bật.

Một cách phân công rõ ràng:

| Ranh giới | Cơ chế ưu tiên | Phần bổ sung |
|---|---|---|
| HTTP server/client | Java agent hoặc instrumentation Spring đã chọn | Business span ở use case, nếu có giá trị |
| JDBC/database | JDBC instrumentation | Business span cho bước nghiệp vụ sử dụng dữ liệu |
| Messaging producer/consumer | Instrumentation broker | Business span bên trong xử lý message |
| Quy trình nghiệp vụ | OpenTelemetry API hoặc Spring Observation | Event cho mốc nhỏ trong cùng bước |

Nếu dùng cả Java agent và Spring Observation, xác định rõ instrumentation owner cho từng boundary. Tắt hoặc điều chỉnh instrumentation dư thừa bằng cấu hình được hỗ trợ; không xóa các span kỹ thuật cần thiết chỉ để trace trông ngắn hơn.

## 12. Kiểm thử thiết kế span

Kiểm thử nên xác minh cấu trúc và ngữ nghĩa của trace, không chỉ số lượng span.

### 12.1. Unit test cho business span

Dùng SDK testing hoặc in-memory exporter để kiểm tra:

- Span có tên ổn định và kind phù hợp.
- Span được tạo trong đúng parent context.
- Attributes phản ánh kết quả nghiệp vụ và không chứa dữ liệu nhạy cảm.
- Event được dùng cho mốc nhỏ; span con được dùng cho công việc có thời lượng riêng.
- Span kết thúc khi thành công và khi có exception.
- Status phản ánh lỗi thực tế, không nhầm kết quả nghiệp vụ bình thường với lỗi kỹ thuật.

### 12.2. Integration test với Java agent

Chạy ứng dụng trong JVM có gắn agent và gửi request qua HTTP, database hoặc messaging. Xác nhận technical spans đã có, sau đó kiểm tra business spans được đặt đúng bên trong cây trace. So sánh trước/sau khi bật instrumentation thủ công để phát hiện span trùng.

### 12.3. Kiểm thử bất đồng bộ

Gửi request tạo tác vụ executor hoặc message và xác nhận context được truyền đúng. Với batch nhiều message, kiểm tra links thay vì tạo một parent tùy tiện. Kiểm tra worker không vô tình kế thừa context của request khác do thread reuse.

### 12.4. Kiểm tra chất lượng vận hành

Quan sát span count, trace size, latency, export failure và sampling rate. Kiểm tra dashboard có thể trả lời câu hỏi nghiệp vụ đã đặt ra. Nếu span mới không giúp xác định bước chậm hoặc nguyên nhân lỗi, hãy xem lại ranh giới và attributes.

## 13. Quy trình thiết kế span cho một use case

1. **Viết câu hỏi điều tra.** Xác định điều cần biết khi request chậm hoặc thất bại.
2. **Liệt kê technical spans đã có.** Chạy Java agent hoặc instrumentation hiện tại và quan sát trace mẫu.
3. **Chia use case thành bước nghiệp vụ.** Chọn các giai đoạn có ý nghĩa và có thể đo riêng.
4. **Đặt tên và kind.** Dùng tên ổn định; business work nội bộ thường dùng `INTERNAL`.
5. **Thiết kế cây trace.** Để context hiện tại quyết định parent-child; dùng links cho quan hệ nhiều nguồn hoặc tách rời.
6. **Chọn attributes/events.** Ghi thông tin giúp điều tra, kiểm soát cardinality và dữ liệu nhạy cảm.
7. **Định nghĩa lỗi và kết quả.** Phân biệt lỗi kỹ thuật với kết quả nghiệp vụ như declined hoặc rejected.
8. **Kiểm thử với agent và SDK.** Xác minh span không trùng, parent đúng và lifecycle hoàn chỉnh.
9. **Đánh giá chi phí.** Theo dõi trace size, span rate, sampling và khả năng đọc của trace.

## 14. Những nhầm lẫn thường gặp

- **Java agent đã tạo span HTTP nên không cần business span.** Agent mô tả ranh giới kỹ thuật; business span bổ sung ngữ nghĩa của use case.
- **Mỗi method cần một span.** Chỉ tạo span cho đơn vị công việc có giá trị điều tra độc lập.
- **Business span thay thế JDBC hoặc HTTP span.** Giữ technical spans để biết dependency và thao tác thực tế.
- **Mọi span nghiệp vụ đều phải là root span.** Khi đang xử lý request hoặc message, business span thường là con của context hiện tại.
- **Span event và span con có thể thay thế nhau.** Event đánh dấu mốc; span con mô tả một đơn vị công việc có lifecycle riêng.
- **Kết quả rejected luôn là lỗi.** Kết quả nghiệp vụ hợp lệ cần được phân biệt với lỗi kỹ thuật.
- **Tác vụ async tự động giữ context.** Cần xác minh instrumentation hoặc capture/restore context rõ ràng.
- **Trace càng nhiều span càng tốt.** Span dư thừa làm tăng chi phí và giảm khả năng đọc.

## 15. Checklist tự đánh giá

- [ ] Tôi phân biệt được technical span và business span.
- [ ] Tôi biết Java agent/instrumentation hiện tại đã tạo những span kỹ thuật nào.
- [ ] Tôi chỉ tạo business span cho bước nghiệp vụ có ý nghĩa quan sát.
- [ ] Tên span ổn định, không chứa ID hoặc dữ liệu thay đổi theo request.
- [ ] Span kind phản ánh vai trò của thao tác.
- [ ] Parent-child phản ánh context thực thi; links dùng cho quan hệ nhiều nguồn hoặc tách rời.
- [ ] Tôi chọn span, event và attribute theo đúng mục đích.
- [ ] Tôi phân biệt lỗi kỹ thuật với kết quả nghiệp vụ hợp lệ.
- [ ] Context được truyền đúng qua executor và messaging.
- [ ] Tôi kiểm tra span trùng, trace size, sampling và chi phí sau khi instrument.

## Kết luận

Span kỹ thuật cho biết ứng dụng giao tiếp với framework, database, HTTP service và broker như thế nào. Business span giải thích các bước quan trọng của quy trình như xác thực đơn hàng, giữ hàng hoặc cấp phép thanh toán. Kết hợp hai loại trong cùng trace giúp người vận hành chuyển từ triệu chứng kỹ thuật sang nguyên nhân ở cấp nghiệp vụ. Để trace hữu ích, hãy chọn ranh giới có ý nghĩa, dùng parent-child hoặc links đúng ngữ cảnh, đặt tên và attributes ổn định, phân biệt lỗi với kết quả nghiệp vụ, đồng thời kiểm thử instrumentation trùng lặp và chi phí dữ liệu.
