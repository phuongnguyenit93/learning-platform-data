# Scoped Values (`ScopedValue`) trong Java

`ScopedValue` là API trong `java.lang` dùng để truyền một giá trị từ nơi gọi đến các phương thức được gọi sâu bên dưới mà không phải thêm tham số vào toàn bộ chuỗi phương thức. Giá trị chỉ tồn tại trong một phạm vi thực thi xác định, được đọc trong phạm vi đó và tự động trở về trạng thái chưa bind khi phạm vi kết thúc.

API này phù hợp với dữ liệu ngữ cảnh thường chỉ được đọc trong một yêu cầu hoặc một tác vụ, chẳng hạn mã yêu cầu, tenant, người dùng đã xác thực, locale hay thông tin tracing. Nó đặc biệt hữu ích khi ứng dụng dùng nhiều virtual thread và cần truyền ngữ cảnh theo cách có vòng đời rõ ràng.

## Trạng thái tính năng và phiên bản nên dùng

Scoped Values đã trải qua các vòng preview trước khi trở thành API ổn định:

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 23 | JEP 481 | Preview lần thứ ba |
| Java 24 | JEP 487 | Preview lần thứ tư |
| Java 25 | JEP 506 | Chính thức, không còn preview |
| Java 26 và Java 27 | — | API ổn định được kế thừa từ Java 25 |

Ở Java 23, Scoped Values vẫn là preview nên mã thử nghiệm phải bật preview. Từ Java 25, `ScopedValue` là API chính thức, thuộc module `java.base`, package `java.lang`; chương trình dùng riêng API này không cần `--enable-preview`. Vì vậy, ví dụ trong bài sử dụng API đã ổn định từ Java 25 và tiếp tục có trong JDK 27.

Một điểm cần tách riêng là `StructuredTaskScope`: đây là API của Structured Concurrency và vẫn đang ở trạng thái preview trong JDK 27. Phần kế thừa binding sang tác vụ con ở dưới sẽ ghi rõ giới hạn này. Không cần bật preview khi chỉ sử dụng `ScopedValue` trong cùng luồng.

## Vì sao cần ScopedValue?

Giả sử một request đi qua controller, service, repository và một số lớp tiện ích. Nhiều phương thức ở giữa không cần biết `requestId` hay `tenantId`, nhưng một phương thức sâu bên dưới lại cần các giá trị đó để ghi log hoặc áp dụng chính sách dữ liệu.

Có hai cách thường gặp:

- Truyền tham số qua từng phương thức. Cách này minh bạch và vẫn là lựa chọn tốt khi dữ liệu là đầu vào trực tiếp của các phương thức, nhưng chữ ký của nhiều phương thức có thể bị phình ra chỉ để chuyển tiếp ngữ cảnh.
- Dùng `ThreadLocal`. Cách này cho phép phương thức sâu đọc dữ liệu gắn với luồng hiện tại, nhưng bất kỳ mã nào có quyền truy cập biến đều có thể thay đổi nó. Vòng đời cũng phụ thuộc vào việc gọi `remove()` đúng lúc; với thread pool, dữ liệu cũ có thể còn lại trên luồng và ảnh hưởng tác vụ tiếp theo.

`ScopedValue` cung cấp một lựa chọn có vòng đời ràng buộc với một thao tác. Mã gọi thiết lập binding khi bắt đầu xử lý; các phương thức được gọi trong phạm vi đó có thể đọc giá trị; khi thao tác kết thúc, binding tự động được khôi phục. API không cung cấp thao tác `set()` để một phương thức ở sâu bên dưới tùy ý thay đổi binding của bên gọi.

## Mô hình hoạt động

Một `ScopedValue<T>` là một khóa có kiểu. Mã khai báo khóa, thường bằng một trường `private static final`, rồi bind khóa với một giá trị trong một thao tác `run()` hoặc `call()`. Các phương thức được gọi trực tiếp hoặc gián tiếp trong thao tác đó có thể đọc giá trị bằng `get()` nếu chúng truy cập được khóa.

Binding có các đặc điểm sau:

1. **Theo luồng hiện tại:** mỗi luồng có binding riêng. Hai luồng có thể dùng cùng một khóa nhưng đọc hai giá trị khác nhau.
2. **Có phạm vi động:** binding tồn tại trong thời gian thao tác được truyền cho `run()` hoặc `call()` đang chạy, bao gồm các lời gọi lồng nhau trên luồng đó.
3. **Tự khôi phục:** khi thao tác kết thúc bình thường hoặc ném exception, binding được gỡ bỏ hoặc trở về binding trước đó.
4. **Có thể bind lồng nhau:** phạm vi bên trong có thể bind lại cùng khóa. Khi phạm vi trong kết thúc, giá trị của phạm vi ngoài được khôi phục.
5. **Chỉ đọc từ phía nhận:** `ScopedValue` không có `set()`. Mã nhận có thể đọc dữ liệu nhưng không thể thay đổi binding hiện hành qua API này.

`ScopedValue` là khóa truy cập dữ liệu, vì vậy quyền truy cập vào chính đối tượng khóa cũng là quyền truy cập vào giá trị đang bind. Hãy giới hạn phạm vi hiển thị của khóa theo nhu cầu, thay vì công khai mọi khóa cho toàn bộ ứng dụng.

## API cốt lõi

| API | Ý nghĩa |
|---|---|
| `ScopedValue.newInstance()` | Tạo khóa mới, ban đầu chưa bind trong mọi luồng. |
| `ScopedValue.where(key, value)` | Tạo một `Carrier` chứa ánh xạ khóa–giá trị. |
| `Carrier.where(key, value)` | Tạo `Carrier` mới từ ánh xạ hiện có và bổ sung hoặc thay thế ánh xạ cho khóa đó. |
| `Carrier.run(Runnable)` | Chạy thao tác không trả kết quả với các binding trong `Carrier`. |
| `Carrier.call(CallableOp)` | Chạy thao tác có trả kết quả với các binding trong `Carrier`. |
| `get()` | Đọc giá trị đang bind trên luồng hiện tại; ném `NoSuchElementException` nếu chưa bind. |
| `isBound()` | Kiểm tra khóa có đang bind trên luồng hiện tại hay không. |
| `orElse(other)` | Trả giá trị đang bind hoặc giá trị mặc định khi chưa bind. |
| `orElseThrow(supplier)` | Trả giá trị đang bind hoặc ném exception do supplier tạo ra. |

`Carrier` là bất biến và an toàn khi chia sẻ giữa các luồng. Mỗi lần gọi `where()` trên một `Carrier` tạo ra một `Carrier` mới; nó không sửa đối tượng cũ. Binding chỉ thực sự có hiệu lực khi gọi `run()` hoặc `call()`.

Từ Java 25, `orElse(null)` không còn hợp lệ. Hãy dùng một giá trị mặc định không null, kiểm tra `isBound()`, hoặc dùng `orElseThrow()` nếu ngữ cảnh là bắt buộc. `get()` cũng không trả về `null` để biểu thị trạng thái chưa bind; trường hợp chưa bind được báo bằng `NoSuchElementException`.

## Ví dụ: truyền ngữ cảnh request qua nhiều lớp

Ví dụ dưới đây bind một đối tượng ngữ cảnh ở điểm bắt đầu xử lý request. Phương thức `loadOrders()` không nhận `RequestContext` làm tham số nhưng vẫn đọc được mã request và tenant vì nó chạy trong cùng phạm vi binding.

```java
public final class RequestContextDemo {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private record RequestContext(
            String requestId,
            String tenantId,
            String userId) {}

    private RequestContextDemo() {}

    public static void main(String[] args) {
        var context = new RequestContext("req-2048", "tenant-acme", "user-17");

        ScopedValue.where(CURRENT, context).run(RequestContextDemo::handleRequest);

        // Binding đã kết thúc sau khi run() trả về.
        System.out.println("Context còn bind: " + CURRENT.isBound());
    }

    private static void handleRequest() {
        RequestContext context = CURRENT.get();
        System.out.printf("Xử lý request %s của tenant %s%n",
                context.requestId(), context.tenantId());

        loadOrders();
    }

    private static void loadOrders() {
        RequestContext context = CURRENT.get();
        System.out.printf("Đọc đơn hàng cho user %s, request %s%n",
                context.userId(), context.requestId());
    }
}
```

Kết quả minh họa:

```text
Xử lý request req-2048 của tenant tenant-acme
Đọc đơn hàng cho user user-17, request req-2048
Context còn bind: false
```

Ví dụ này cho thấy `ScopedValue` phù hợp với ngữ cảnh xuyên suốt một chuỗi lời gọi. Giá trị được thiết lập một lần ở ranh giới request, sau đó các thành phần cần nó có thể đọc trực tiếp. Không cần thêm tham số chỉ để chuyển tiếp context qua các lớp trung gian.

### Khi thao tác cần trả kết quả

Nếu thao tác cần trả về một giá trị, dùng `call()`:

```java
String summary = ScopedValue.where(CURRENT, context)
        .call(() -> buildSummary());
```

`call()` trả kết quả của lambda và vẫn khôi phục binding khi lambda hoàn tất, kể cả khi lambda ném exception. `run()` phù hợp với thao tác không trả kết quả; `call()` phù hợp với thao tác có kết quả.

### Bind nhiều giá trị

Có thể tích lũy nhiều ánh xạ trong cùng một `Carrier`:

```java
ScopedValue.where(REQUEST_ID, requestId)
        .where(TENANT_ID, tenantId)
        .run(() -> processRequest());
```

Tuy nhiên, không nên tạo quá nhiều khóa ScopedValue riêng lẻ. Bộ nhớ đệm tra cứu theo luồng của API được thiết kế cho số lượng khóa tương đối nhỏ. Nếu nhiều trường cùng tạo thành một ngữ cảnh, hãy gom chúng vào một `record` bất biến rồi bind một `ScopedValue<Context>` duy nhất, như ví dụ request ở trên.

## Phạm vi lồng nhau và rebinding

Một phạm vi bên trong có thể tạm thời thay thế giá trị của phạm vi bên ngoài. Đây là *rebinding*:

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

ScopedValue.where(USER, "alice").run(() -> {
    System.out.println(USER.get()); // alice

    ScopedValue.where(USER, "service-account").run(() -> {
        System.out.println(USER.get()); // service-account
    });

    System.out.println(USER.get()); // alice
});
```

Giá trị `service-account` chỉ có hiệu lực trong phạm vi trong. Khi `run()` bên trong kết thúc, binding `alice` của phạm vi ngoài được khôi phục. Cơ chế này hữu ích khi một phần công việc cần chạy dưới một ngữ cảnh tạm thời, nhưng không làm thay đổi ngữ cảnh của request bao quanh.

## Dùng ScopedValue với nhiều luồng

Binding mặc định chỉ áp dụng cho luồng hiện tại. Việc tạo một luồng mới bằng `new Thread(...)`, `Thread.ofVirtual().start(...)`, gửi tác vụ vào `ExecutorService` hoặc dùng một executor bất kỳ không tự động làm binding trở nên khả dụng trong luồng thực thi mới. Không nên xem `ScopedValue` là cơ chế truyền context tự động cho mọi tác vụ bất đồng bộ.

Binding có thể được kế thừa trong mô hình có cấu trúc thông qua `StructuredTaskScope`: scope được mở khi binding đang có hiệu lực sẽ chụp các binding đó; những tác vụ được tạo bằng `fork()` trong scope có thể đọc các giá trị đã chụp. Scope bảo đảm các tác vụ con kết thúc trước khi phạm vi của tác vụ cha được đóng, nhờ đó binding không bị kết thúc quá sớm khi tác vụ con còn chạy.

Ví dụ minh họa dưới đây dùng `StructuredTaskScope`:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void loadInParallel(String requestId) throws Exception {
    ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> loadCustomer());
            scope.fork(() -> loadOrders());
            scope.join();
            return null;
        }
    });
}
```

Trong `loadCustomer()` và `loadOrders()`, mã có thể gọi `REQUEST_ID.get()` để đọc cùng mã request. Điều này áp dụng cho các tác vụ con được fork trong scope đã mở dưới binding đó. Một luồng được tạo độc lập ở nơi khác không nhận binding này.

**Lưu ý phiên bản:** `StructuredTaskScope` vẫn là preview trong JDK 27 (JEP 533). Để thử ví dụ trên bằng JDK 27, cần bật preview ở cả bước biên dịch và chạy:

```bash
javac --release 27 --enable-preview Example.java
java --enable-preview Example
```

Phần `ScopedValue` trong ví dụ là API ổn định; cờ preview chỉ cần vì `StructuredTaskScope`. Nếu dự án chưa chấp nhận preview, hãy truyền dữ liệu cần thiết qua tham số hoặc dùng cơ chế truyền context được framework hỗ trợ cho executor đang sử dụng.

Khi một giá trị được chia sẻ với nhiều luồng, đối tượng được bind nên bất biến. Nếu đối tượng có thể bị thay đổi đồng thời, mọi thao tác truy cập phải được đồng bộ phù hợp. `ScopedValue` làm cho binding có phạm vi rõ ràng; nó không tự biến một đối tượng mutable thành thread-safe.

## ScopedValue và ThreadLocal

| Tiêu chí | `ScopedValue` | `ThreadLocal` / `InheritableThreadLocal` |
|---|---|---|
| Mục đích phù hợp | Truyền một chiều dữ liệu ngữ cảnh đến các lời gọi phía dưới | Lưu trạng thái riêng của từng luồng, có thể thay đổi |
| Cập nhật giá trị | Bind qua `where(...).run()` hoặc `where(...).call()`; không có `set()` | `set()` có thể được gọi nhiều lần |
| Vòng đời | Gắn với phạm vi của thao tác và tự khôi phục khi thao tác kết thúc | Tồn tại đến khi gọi `remove()` hoặc luồng kết thúc |
| Phạm vi đọc | Các lời gọi trên cùng luồng trong dynamic scope; tác vụ `StructuredTaskScope` có quy tắc kế thừa riêng | Mỗi luồng có bản sao riêng; `InheritableThreadLocal` có thể truyền giá trị khi tạo luồng con |
| Dữ liệu chia sẻ | Nên dùng dữ liệu bất biến hoặc đồng bộ nếu chia sẻ liên luồng | Có thể giữ trạng thái mutable riêng cho từng luồng |
| Ví dụ phù hợp | Request ID, tenant, principal, tracing context, locale | Bộ đệm mutable theo luồng hoặc thư viện cũ yêu cầu trạng thái gắn với luồng |

Không phải mọi `ThreadLocal` đều cần được thay thế. Nếu mục tiêu là lưu một trạng thái mutable thực sự thuộc riêng về một luồng, `ThreadLocal` vẫn có chỗ dùng. Nếu mục tiêu là truyền một giá trị chỉ đọc theo vòng đời của một thao tác, `ScopedValue` thường phù hợp hơn và giảm rủi ro quên dọn trạng thái sau request.

## Thực hành nên áp dụng

1. **Khai báo khóa có phạm vi truy cập hẹp.** Thường dùng `private static final ScopedValue<Context>`. Chỉ mở rộng quyền truy cập khi các thành phần khác thực sự cần đọc context.
2. **Bind ở ranh giới nghiệp vụ.** Ví dụ, bind request context ở đầu request, transaction metadata ở đầu thao tác transaction, hoặc tracing context ở nơi bắt đầu span.
3. **Ưu tiên giá trị bất biến.** Dùng `record` hoặc đối tượng chỉ đọc cho request context. Nếu chia sẻ liên luồng, dữ liệu phải bất biến hoặc được đồng bộ.
4. **Dùng `get()` cho ngữ cảnh bắt buộc.** Khi thiếu binding là lỗi lập trình hoặc lỗi luồng xử lý, để `get()` báo `NoSuchElementException` hoặc dùng `orElseThrow()` với exception theo miền nghiệp vụ.
5. **Dùng fallback có chủ đích.** `orElse()` dành cho ngữ cảnh thật sự tùy chọn. Fallback có thể che giấu việc một tác vụ mới không nhận được binding, vì vậy không nên dùng nó cho dữ liệu bắt buộc.
6. **Gom dữ liệu liên quan.** Thay vì tạo hàng chục khóa, hãy gom request metadata vào một context object và bind một khóa.
7. **Giữ tham số tường minh khi phù hợp.** Nếu chỉ một hoặc hai phương thức cần dữ liệu, tham số thường dễ hiểu và dễ kiểm thử hơn một phụ thuộc ngầm.
8. **Kiểm tra ranh giới luồng.** Khi chuyển từ xử lý tuần tự sang executor, callback hoặc tác vụ bất đồng bộ, xác định rõ context được truyền bằng tham số, cơ chế framework hay `StructuredTaskScope`.
9. **Đo hiệu năng theo ứng dụng.** API được thiết kế để tra cứu hiệu quả và kế thừa binding trong structured task; điều đó không thay thế benchmark trên workload thực tế.

## Khi nào nên chọn từng cách?

| Tình huống | Lựa chọn nên cân nhắc |
|---|---|
| Dữ liệu là đầu vào trực tiếp của một phương thức | Tham số phương thức |
| Context chỉ đọc được nhiều lớp trong cùng một request hoặc tác vụ | `ScopedValue` |
| Context cần được chia sẻ cho các tác vụ con có cấu trúc | `ScopedValue` kết hợp `StructuredTaskScope` (hiện vẫn preview trong JDK 27) |
| Trạng thái mutable thuộc riêng một luồng hoặc thư viện yêu cầu `ThreadLocal` | `ThreadLocal`, kèm quản lý vòng đời cẩn thận |
| Tác vụ chạy trên executor hoặc luồng độc lập không có cơ chế kế thừa phù hợp | Truyền context tường minh hoặc dùng cơ chế context propagation của framework |

## Biên dịch và chạy

Với chương trình chỉ dùng `ScopedValue`, đặt mức tương thích tối thiểu là Java 25 hoặc cao hơn. Ví dụ, dùng JDK 27 để biên dịch cho Java 25:

```bash
javac --release 25 RequestContextDemo.java
java RequestContextDemo
```

Không cần `--enable-preview` cho `ScopedValue`. Chỉ bật preview khi chương trình đồng thời sử dụng một API preview như `StructuredTaskScope` trong JDK 27.

## Tài liệu tham khảo

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — quyết định hoàn tất tính năng trong Java 25.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — API, vòng đời binding, rebinding và lưu ý hiệu năng.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — cách tích lũy binding và thực thi `run()` / `call()`.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — trạng thái các tính năng của JDK 27.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — quy tắc kế thừa ScopedValue binding trong tác vụ con; API vẫn preview.
