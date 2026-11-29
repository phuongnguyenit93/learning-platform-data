# Chọn `ScopedValue`, tham số tường minh hoặc `ThreadLocal` theo nhu cầu

Ba cách này đều có thể giúp một phương thức truy cập dữ liệu được tạo ở nơi khác, nhưng chúng giải quyết các bài toán khác nhau. **Tham số tường minh là lựa chọn mặc định khi dữ liệu là đầu vào trực tiếp của phương thức. `ScopedValue` phù hợp để truyền một chiều dữ liệu ngữ cảnh qua nhiều tầng lời gọi trong một phạm vi thực thi có giới hạn. `ThreadLocal` vẫn hữu ích cho trạng thái mutable gắn với từng thread hoặc để tương thích với API hiện có, nhưng cần quản lý vòng đời cẩn thận.**

`ScopedValue` đã trở thành API chính thức từ Java 25 theo JEP 506. Các ví dụ trong bài dùng API ổn định của Java 25 trở lên, không cần `--enable-preview`. Java 23 chỉ là một trong các phiên bản preview trước khi API được hoàn thiện.

## 1. Bảng chọn nhanh

| Nhu cầu | Nên chọn | Vì sao |
| --- | --- | --- |
| Phương thức cần dữ liệu để thực hiện nhiệm vụ của nó | Tham số tường minh | Phụ thuộc hiện rõ trong chữ ký; dễ đọc, kiểm thử và tái sử dụng. |
| Nhiều tầng gọi trung gian cần cùng đọc một ngữ cảnh, nhưng không cần sửa nó | `ScopedValue` | Truyền một chiều trong dynamic scope; tự khôi phục binding khi phạm vi kết thúc. |
| Trạng thái mutable riêng cho từng thread, ví dụ bộ đệm hoặc tích hợp thư viện cũ | `ThreadLocal` | Mỗi thread có một giá trị riêng và có thể cập nhật bằng `set`. |
| Chuyển dữ liệu giữa các tác vụ độc lập hoặc qua executor/message queue | Tham số, task object hoặc message | Dữ liệu đi cùng tác vụ một cách rõ ràng; không giả định thread kế tiếp có cùng context. |
| Ngữ cảnh request cần được đọc xuyên suốt nhiều lớp | `ScopedValue` | Không phải thêm cùng một tham số vào mọi phương thức trung gian. |

Đừng chọn chỉ vì một API có vẻ ngắn hơn hoặc nhanh hơn. Hãy xét dữ liệu có phải đầu vào trực tiếp hay không, ai được phép thay đổi nó, phạm vi sống của nó và ranh giới thread của tác vụ.

## 2. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 20 | JEP 429 | Incubator API. |
| Java 21 | JEP 446 | Preview lần đầu. |
| Java 22 | JEP 464 | Preview lần hai. |
| Java 23 | JEP 481 | Preview lần ba. |
| Java 24 | JEP 487 | Preview lần bốn. |
| Java 25 | JEP 506 | Chính thức, không còn preview. |

Với dự án mới, hãy dùng `ScopedValue` theo API chính thức từ Java 25. Không sao chép nguyên các ví dụ từ giai đoạn preview nếu chúng dùng API cũ. API hiện hành tạo binding bằng `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`; các phương thức preview cũ `runWhere(...)` và `callWhere(...)` không còn là cách gọi hiện hành.

## 3. Tham số tường minh: lựa chọn mặc định

Nếu một phương thức cần `RequestContext` để thực hiện công việc, hãy truyền context qua tham số:

```java
record RequestContext(String requestId, String tenantId) {}

static void handleRequest(RequestContext context) {
    validate(context);
    loadOrders(context);
    writeAuditLog(context);
}

static void writeAuditLog(RequestContext context) {
    System.out.println("request=" + context.requestId());
}
```

Người đọc nhìn vào chữ ký `handleRequest(RequestContext context)` là biết phương thức phụ thuộc vào dữ liệu nào. Cách này có các ưu điểm:

- Phụ thuộc hiển thị trong API, không cần biết một biến ngữ cảnh toàn cục.
- Dễ viết unit test vì test truyền thẳng dữ liệu cần thiết.
- Có thể gọi phương thức từ thread, executor hoặc callback khác bằng cách truyền dữ liệu cùng tác vụ.
- Dễ kiểm soát việc thay đổi dữ liệu: mỗi phương thức chỉ nhận những gì nó cần.

Nếu chỉ có một vài phương thức dùng dữ liệu, hoặc dữ liệu là một phần thiết yếu của hợp đồng phương thức, không cần đưa `ScopedValue` hay `ThreadLocal` vào.

Khi nhiều giá trị luôn đi cùng nhau, gom chúng vào một `record` hoặc class context thay vì thêm hàng loạt tham số rời rạc. Điều này vẫn giữ dependency tường minh mà không làm chữ ký quá dài.

## 4. `ScopedValue`: truyền ngữ cảnh một chiều qua nhiều tầng lời gọi

Giả sử một request đi qua nhiều lớp: controller gọi service, service gọi repository, repository gọi audit. Chỉ một vài tầng sâu mới cần `requestId` hoặc `tenantId`; các tầng trung gian không sử dụng chúng.

`ScopedValue` cho phép đặt một binding trong phạm vi thực thi. Các phương thức được gọi trực tiếp hoặc gián tiếp trong phạm vi đó có thể đọc giá trị qua key, mà không cần nhận tham số context.

```java
import java.lang.ScopedValue;

record RequestContext(String requestId, String tenantId) {}

final class RequestContextHolder {
    private RequestContextHolder() {}

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    static void handle(RequestContext context) {
        ScopedValue.where(CURRENT, context).run(() -> processRequest());
    }

    private static void processRequest() {
        loadOrders();
        writeAuditLog();
    }

    private static void loadOrders() {
        RequestContext context = CURRENT.get();
        System.out.println("Load tenant: " + context.tenantId());
    }

    private static void writeAuditLog() {
        RequestContext context = CURRENT.get();
        System.out.println("Audit request: " + context.requestId());
    }
}
```

`CURRENT` là key để truy cập giá trị; `where(CURRENT, context)` tạo một `Carrier` chứa binding; `run(...)` thực thi phần công việc với binding đó. Khi lambda kết thúc, binding tự trở về trạng thái trước đó, kể cả khi công việc ném exception.

`ScopedValue` phù hợp khi dữ liệu có tính chất:

- Được thiết lập bởi caller và được các callee đọc.
- Có vòng đời gắn với một thao tác hoặc một nhánh xử lý cụ thể.
- Ít thay đổi trong suốt thao tác; tốt nhất là một object immutable.
- Được nhiều tầng gọi cần đến, trong khi phần lớn tầng trung gian không cần xử lý trực tiếp.

Đây là một **implicit method parameter**: tiện cho context xuyên tầng, nhưng dependency không hiện trên chữ ký của các phương thức đọc nó. Vì vậy, chỉ dùng khi lợi ích của việc tránh truyền tham số qua nhiều tầng lớn hơn chi phí về tính minh bạch.

## 5. `run(...)`, `call(...)`, đọc binding và phạm vi lồng nhau

Dùng `run(...)` khi khối công việc không trả về kết quả:

```java
ScopedValue.where(CURRENT, context).run(() -> processRequest());
```

Dùng `call(...)` khi cần trả về kết quả:

```java
String result = ScopedValue.where(CURRENT, context)
    .call(() -> buildResponse());
```

Một key chỉ có thể được đọc khi đang bound trong thread hiện tại. `get()` ném `NoSuchElementException` nếu chưa có binding. Nếu binding là tùy chọn, kiểm tra `isBound()`, hoặc dùng `orElse(...)` / `orElseThrow(...)` theo hợp đồng của ứng dụng.

Binding lồng nhau được hỗ trợ. Binding bên trong chỉ có hiệu lực trong phạm vi lồng đó; khi trở về, giá trị bên ngoài được khôi phục:

```java
ScopedValue.where(CURRENT, outerContext).run(() -> {
    processOuterRequest();

    ScopedValue.where(CURRENT, innerContext).run(() -> {
        processNestedRequest();
    });

    // CURRENT lại trỏ tới outerContext ở đây.
    writeOuterAuditLog();
});
```

Đây là điểm khác biệt quan trọng với `ThreadLocal`: không phải tự lưu giá trị cũ rồi khôi phục thủ công trong `finally` khi tạo một phạm vi lồng.

## 6. Gom nhiều giá trị vào một context

API cho phép một `Carrier` chứa nhiều binding:

```java
ScopedValue.where(REQUEST_ID, requestId)
    .where(TENANT_ID, tenantId)
    .where(TRACE_ID, traceId)
    .run(() -> processRequest());
```

Tuy nhiên, tài liệu API khuyến nghị giữ số lượng `ScopedValue` đang sử dụng ở mức nhỏ. Nếu các giá trị luôn đi cùng nhau, hãy gom chúng vào một `record` và bind một key duy nhất:

```java
record RequestContext(String requestId, String tenantId, String traceId) {}

private static final ScopedValue<RequestContext> CURRENT =
    ScopedValue.newInstance();
```

Cách này cũng giúp các giá trị liên quan có cùng vòng đời và cùng một hợp đồng dữ liệu.

## 7. `ThreadLocal`: trạng thái riêng của từng thread

`ThreadLocal<T>` cung cấp một giá trị độc lập cho mỗi thread. Mã chạy trong thread có thể đọc hoặc thay đổi giá trị bằng `get()` và `set()`:

```java
private static final ThreadLocal<String> CURRENT_REQUEST =
    new ThreadLocal<>();

static void handleRequest(String requestId) {
    CURRENT_REQUEST.set(requestId);
    try {
        processRequest();
    } finally {
        CURRENT_REQUEST.remove();
    }
}

static void writeAuditLog() {
    String requestId = CURRENT_REQUEST.get();
    System.out.println("Audit request: " + requestId);
}
```

`ThreadLocal` vẫn là API Java hợp lệ và không phải API legacy. Nó phù hợp với những trường hợp thật sự cần state mutable riêng từng thread, ví dụ bộ đệm tái sử dụng hoặc tích hợp thư viện được thiết kế quanh `ThreadLocal`.

Ví dụ, `DecimalFormat` có trạng thái mutable và không được thiết kế để nhiều thread dùng chung cùng một instance. Một formatter riêng cho mỗi thread là trường hợp sử dụng phù hợp:

```java
import java.text.DecimalFormat;
import java.math.BigDecimal;

private static final ThreadLocal<DecimalFormat> MONEY_FORMAT =
    ThreadLocal.withInitial(() -> new DecimalFormat("#,##0.00"));

static String formatMoney(BigDecimal amount) {
    return MONEY_FORMAT.get().format(amount);
}
```

Ở đây, formatter được tái sử dụng bởi các tác vụ chạy lần lượt trên cùng worker thread. Vì nó không giữ dữ liệu của request cụ thể, có thể giữ nó như cache theo thread; nếu giá trị lưu là tài nguyên lớn hoặc state gắn với một request, hãy dọn bằng `remove()` khi request kết thúc.

Nhưng với request context chỉ cần truyền một chiều, `ThreadLocal` có những rủi ro:

- Giá trị có thể bị bất kỳ mã nào có quyền truy cập key thay đổi bằng `set()`.
- Binding không tự kết thúc khi phương thức xử lý xong. Giá trị tồn tại đến khi gọi `remove()` hoặc thread kết thúc.
- Với thread pool, một worker được tái sử dụng cho request tiếp theo. Nếu quên `remove()`, request sau có thể đọc nhầm context của request trước.
- `ThreadLocal` gắn với thread, không gắn với một thao tác logic. Khi công việc chuyển thread, giá trị không tự đi theo.

Luôn dùng `try/finally` để gọi `remove()` ở điểm kết thúc sở hữu giá trị. Nếu thiết kế có phạm vi lồng nhau, cần lưu và khôi phục binding trước đó thay vì chỉ `remove()` một cách vô điều kiện.

## 8. `ScopedValue` và ranh giới thread

Binding của `ScopedValue` là per-thread. Các lời gọi đồng bộ trên cùng thread nhìn thấy binding hiện tại. Việc chia sẻ sang thread con được hỗ trợ trong trường hợp có cấu trúc: khi dùng `StructuredTaskScope`, binding tại thời điểm mở scope được kế thừa bởi các subtask được tạo qua `fork(...)`.

Có một điểm cần phân biệt ở JDK hiện hành: `ScopedValue` đã ổn định từ Java 25, nhưng `StructuredTaskScope` vẫn là preview API trong JDK 27. Vì vậy, không nên coi toàn bộ cơ chế structured concurrency là API ổn định chỉ vì `ScopedValue` đã final.

Binding cũng **không tự động truyền** sang mọi ranh giới bất đồng bộ. Đừng giả định một task gửi vào `ExecutorService`, `CompletableFuture` hoặc một thread tùy ý sẽ nhận được context của caller. Khi chuyển công việc sang một tác vụ độc lập, hãy truyền context rõ ràng cùng task, hoặc thiết lập binding trong chính task đó nếu kiến trúc cho phép.

Nếu một giá trị `ScopedValue` được chia sẻ qua nhiều thread, bản thân object nên immutable; nếu không, mọi truy cập mutable phải được đồng bộ đúng cách. Binding không làm cho object được bind tự động trở thành immutable hay thread-safe.

## 9. So sánh chi tiết

| Tiêu chí | Tham số tường minh | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- | --- |
| Phạm vi | Theo lời gọi/phương thức | Dynamic scope có giới hạn | Theo từng thread |
| Đọc dữ liệu | Qua tham số | `get()` trên key | `get()` trên biến |
| Thay đổi binding | Truyền giá trị mới hoặc trả kết quả | Không sửa binding hiện tại; có thể rebind trong scope lồng | `set()` bất kỳ lúc nào |
| Tự dọn binding khi kết thúc | Không áp dụng | Có, kể cả khi ném exception | Không; cần `remove()` |
| Hiển thị dependency | Rõ nhất | Ngầm qua key | Ngầm qua biến |
| Dùng cho context chỉ đọc | Rất phù hợp | Rất phù hợp khi qua nhiều tầng | Có thể, nhưng mutable hơn mức cần thiết |
| Dùng cho state mutable riêng thread | Không phải mục đích chính | Không phù hợp với binding thay đổi liên tục | Phù hợp |
| Qua nhiều thread | Truyền theo task | Hỗ trợ kế thừa trong cấu trúc được hỗ trợ | Không tự truyền với `ThreadLocal` thường |

## 10. Các lỗi thiết kế nên tránh

**Dùng `ScopedValue` cho dữ liệu cần cập nhật liên tục.** Binding được thiết kế theo hướng một chiều. Nếu cần thay đổi trạng thái qua nhiều bước, hãy trả kết quả, truyền object có quyền sở hữu rõ ràng, hoặc dùng một cơ chế state phù hợp.

**Dùng `ScopedValue` để che mọi tham số.** Nếu một phương thức có đầu vào nghiệp vụ rõ ràng, hãy để đầu vào đó trên chữ ký. Đừng biến toàn bộ dependency thành context ngầm.

**Bind quá nhiều key riêng lẻ.** Gom các giá trị liên quan vào một context record khi chúng có cùng vòng đời.

**Bind một object mutable rồi cho nhiều thread cùng sửa.** `ScopedValue` không cung cấp đồng bộ và không làm object trở nên immutable.

**Quên `ThreadLocal.remove()` trong worker pool.** Giá trị có thể tồn tại qua nhiều tác vụ trên cùng worker và làm rò rỉ context giữa các request.

**Dùng `InheritableThreadLocal` như cơ chế truyền context tổng quát.** Nó sao chép giá trị theo thời điểm tạo thread, không theo từng tác vụ gửi vào pool; thread worker được tạo trước có thể không nhận context mới, còn thread mới có thể giữ bản sao ngoài phạm vi mong muốn.

**Dùng API preview cũ của Scoped Values.** Với Java 25+, dùng `ScopedValue.where(...).run(...)` hoặc `.call(...)`; không dựa vào ví dụ preview dùng `runWhere(...)` hay `callWhere(...)`.

## 11. Quy trình ra quyết định

1. Xác định phương thức nào thực sự cần dữ liệu. Nếu đó là đầu vào trực tiếp, truyền tham số.
2. Nếu nhiều tầng trung gian không sử dụng dữ liệu nhưng các callee sâu cần đọc cùng một context bất biến, cân nhắc `ScopedValue`.
3. Nếu mỗi thread cần một vùng state mutable riêng hoặc phải tương thích với API dựa trên thread-local, dùng `ThreadLocal` và quản lý `remove()`.
4. Xác định nơi bắt đầu và kết thúc context. Với `ScopedValue`, đặt binding sát ranh giới thao tác; với `ThreadLocal`, bảo đảm cleanup trên mọi đường thực thi.
5. Xác định ranh giới concurrency. Truyền context cùng task khi chuyển sang executor hoặc tác vụ độc lập; chỉ dựa vào kế thừa `ScopedValue` trong cấu trúc mà API hỗ trợ.
6. Dùng kiểu context immutable và chỉ cấp quyền truy cập key cho mã cần đọc nó.

## Tài liệu tham khảo

- [JEP 506 – Scoped Values](https://openjdk.org/jeps/506): API được hoàn thiện trong Java 25.
- [Java SE 27 API – `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): dynamic scope, `where`, `run`, `call`, rebinding, per-thread binding và kế thừa.
- [Java SE 27 API – `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html): gom nhiều binding và thực thi `run`/`call`.
- [Java SE 27 API – `ThreadLocal`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html): giá trị riêng từng thread, `set`, `get` và `remove`.
- [Java SE 27 API – `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): kế thừa scoped-value binding; API này vẫn là preview trong JDK 27.
- [Oracle Java 25 – Scoped Values](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): hướng dẫn sử dụng Scoped Values trong core libraries.
- [Oracle Java 24 – Thread-Local Variables](https://docs.oracle.com/en/java/javase/24/core/thread-local-variables.html): các vấn đề về mutable state, lifetime và thread pool khi dùng ThreadLocal.
