# Giữ dữ liệu ngữ cảnh nhỏ, rõ chủ sở hữu và dễ kiểm thử

`ScopedValue` giúp truyền dữ liệu ngữ cảnh qua nhiều tầng lời gọi mà không phải thêm tham số vào mọi phương thức trung gian. Tuy nhiên, nếu gom quá nhiều dữ liệu vào một context, công khai key cho toàn ứng dụng hoặc bind ở một phạm vi không rõ ràng, code sẽ khó hiểu và khó kiểm thử giống như khi dùng một biến toàn cục.

Một cách dùng dễ duy trì là giữ context nhỏ và bất biến, gom những giá trị luôn đi cùng nhau vào một `record`, giới hạn quyền truy cập key, và bind context tại ranh giới của một thao tác nghiệp vụ. Các tầng bên dưới chỉ đọc dữ liệu cần thiết. Khi `run()` hoặc `call()` kết thúc, binding tự động được khôi phục, kể cả khi có ngoại lệ.

`ScopedValue` là API ổn định từ Java 25 theo JEP 506 và tiếp tục ổn định trong JDK 27. Bài viết dùng API hiện hành `ScopedValue.where(...).run(...)` và `ScopedValue.where(...).call(...)`; không dùng các phương thức preview cũ như `runWhere()` hoặc `callWhere()`.

## 1. Vì sao context cần nhỏ và có ranh giới rõ?

Trong một yêu cầu web, nhiều tầng có thể cần một số thông tin chung:

- `requestId` để ghi log và liên kết trace.
- `tenantId` để chọn phạm vi dữ liệu.
- `userId` hoặc principal để ghi audit.
- Locale để định dạng thông báo.

Những giá trị này có thể cần đến ở một tầng sâu, dù các phương thức trung gian không trực tiếp sử dụng chúng. Đây là trường hợp phù hợp với `ScopedValue`.

Ngược lại, không nên đưa mọi thứ liên quan đến request vào một context lớn. Ví dụ, một `HttpServletRequest`, đối tượng transaction mutable, repository, service, toàn bộ entity graph hoặc một cache lớn thường có vòng đời và quyền sở hữu riêng. Bind chúng chỉ để tránh truyền tham số sẽ khiến context trở thành một kho trạng thái khó kiểm soát.

Một context tốt nên trả lời được ba câu hỏi:

1. **Dữ liệu nào thực sự cần truyền ngầm?** Chỉ giữ metadata cần thiết ở nhiều tầng.
2. **Ai tạo và bind dữ liệu?** Thường là request boundary hoặc application service bắt đầu thao tác.
3. **Khi nào dữ liệu hết hiệu lực?** Khi thao tác được truyền vào `run()` hoặc `call()` kết thúc.

Nếu một giá trị chỉ được một hoặc hai phương thức sử dụng, tham số tường minh thường dễ đọc hơn. `ScopedValue` có ích khi dữ liệu đi qua nhiều tầng trung gian mà các tầng đó không cần khai báo lại tham số.

## 2. Gom các giá trị liên quan vào một record

Scoped Values được thiết kế để dùng với số lượng binding tương đối nhỏ. Nếu một nhóm giá trị luôn được truyền cùng nhau, hãy tạo một kiểu context có tên và bind một key duy nhất thay vì tạo một `ScopedValue` cho từng trường.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

record RequestContext(
        String requestId,
        String tenantId,
        String userId,
        Locale locale,
        Set<String> permissions) {

    RequestContext {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(userId);
        Objects.requireNonNull(locale);
        permissions = Set.copyOf(permissions);
    }
}
```

Record này gom các giá trị nhỏ, có ý nghĩa rõ ràng và thường cần đi cùng nhau trong một request. `Set.copyOf()` tạo bản sao không thể sửa đổi của tập quyền, tránh việc caller giữ một tham chiếu mutable rồi thay đổi nội dung sau khi context đã được tạo.

`record` chỉ cung cấp tính bất biến nông (*shallow immutability*). Các thành phần kiểu `String` và `Locale` là bất biến; nếu một record chứa `List`, `Map`, mảng hoặc object mutable, cần sao chép phòng vệ hoặc chọn kiểu dữ liệu bất biến thích hợp. Không nên cho rằng khai báo `record` tự động làm mọi object bên trong trở nên bất biến.

### Chọn số lượng trường vừa đủ

| Nên đưa vào context | Nên giữ ngoài context |
| --- | --- |
| Request ID, correlation ID | DTO nghiệp vụ lớn chỉ dùng ở một tầng |
| Tenant ID, user ID đã xác thực | Toàn bộ HTTP request/response |
| Locale hoặc timezone đã chọn | Entity graph hoặc collection lớn |
| Metadata tracing bất biến | Connection, transaction hoặc session mutable |
| Tập quyền đã chuẩn hóa và bất biến | Service, repository hoặc dependency injection container |

Không cần tạo một `RequestContext` chung cho mọi loại tác vụ nếu các tác vụ có dữ liệu và vòng đời khác nhau. Có thể dùng những record nhỏ theo từng ranh giới, chẳng hạn `RequestContext`, `JobContext` hoặc `MessageContext`, để tên kiểu thể hiện đúng ý nghĩa.

## 3. Giữ key trong phạm vi sở hữu rõ ràng

Một `ScopedValue` object vừa là key vừa là capability để đọc giá trị đang bind. Mã có quyền truy cập key mới gọi được `get()` trên key đó. Vì vậy, không nên công khai key cho toàn bộ ứng dụng nếu không cần thiết.

Một mẫu đơn giản là đóng gói key và các thao tác truy cập trong một lớp:

```java
import java.lang.ScopedValue;

final class RequestContextScope {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestContextScope() { }

    static RequestContext current() {
        return CURRENT.get();
    }

    static boolean isBound() {
        return CURRENT.isBound();
    }

    static <R, X extends Throwable> R callWith(
            RequestContext context,
            ScopedValue.CallableOp<? extends R, X> operation) throws X {
        return ScopedValue.where(CURRENT, context).call(operation);
    }

    static void runWith(RequestContext context, Runnable operation) {
        ScopedValue.where(CURRENT, context).run(operation);
    }
}
```

Key `CURRENT` là `private static final`. Mã bên ngoài lớp không thể tự bind một giá trị khác trực tiếp vào key; nó chỉ sử dụng các phương thức mà lớp chủ sở hữu cung cấp. Trong ứng dụng lớn, có thể giới hạn các phương thức `current()`, `callWith()` và `runWith()` ở package hoặc module phù hợp thay vì mặc định public.

Không nên trả key từ một getter công khai, lưu key trong registry toàn cục hoặc truyền key cho plugin không đáng tin cậy. Việc kiểm soát quyền truy cập key là một phần của thiết kế bảo mật, đặc biệt khi context chứa danh tính người dùng hoặc metadata tenant.

## 4. Bind tại ranh giới của thao tác

Lớp nhận request hoặc application service bắt đầu use case thường là nơi phù hợp để tạo context. Sau đó, nó mở phạm vi bằng `callWith()` hoặc `runWith()`. Các tầng bên dưới chỉ đọc context khi thực sự cần.

```java
import java.util.Locale;

final class OrderEndpoint {
    Response handle(CreateOrderRequest request, AuthenticatedUser user) {
        RequestContext context = new RequestContext(
                request.requestId(),
                user.tenantId(),
                user.userId(),
                Locale.forLanguageTag(request.languageTag()),
                user.permissions());

        return RequestContextScope.callWith(context,
                () -> OrderService.create(request.order()));
    }
}

final class OrderService {
    static Response create(OrderDraft draft) {
        RequestContext context = RequestContextScope.current();

        Audit.log(
                context.requestId(),
                context.userId(),
                "create-order");

        return OrderRepository.insert(context.tenantId(), draft);
    }
}
```

Trong ví dụ, `OrderEndpoint` sở hữu thời điểm bind context. `OrderService` đọc các trường cần thiết nhưng không thể thay đổi binding. `OrderDraft` vẫn được truyền bằng tham số vì đó là dữ liệu đầu vào trực tiếp của nghiệp vụ.

Ranh giới này cũng giúp xác định rõ vòng đời. Khi `OrderService.create()` hoàn tất, `callWith()` khôi phục binding trước đó. Nếu đây là request ngoài cùng, key trở lại trạng thái chưa bind.

### Dùng `call()` hay `run()`?

- Dùng `call()` khi thao tác có kết quả cần trả về cho caller.
- Dùng `run()` khi thao tác chỉ thực hiện công việc và không trả kết quả.

`Carrier` do `where()` tạo ra là bất biến và an toàn luồng. Có thể nối nhiều binding bằng `.where(key, value)`. Tuy nhiên, bản thân việc tạo `Carrier` chưa mở phạm vi; binding chỉ có hiệu lực khi gọi `run()` hoặc `call()` trên carrier.

Không nên giữ một carrier chứa request context trong singleton hoặc cache dùng chung sau khi request kết thúc. Carrier có thể giữ tham chiếu đến các giá trị đã bind; giữ nó lâu hơn vòng đời nghiệp vụ có thể kéo dài thời gian giữ object không cần thiết.

## 5. Không dùng Scoped Value thay cho mọi tham số

Scoped Value là một dạng tham số ngầm định, nhưng không phải mọi dữ liệu đều nên trở thành context. Hãy phân biệt dữ liệu đầu vào trực tiếp với metadata xuyên tầng.

| Loại dữ liệu | Cách truyền phù hợp |
| --- | --- |
| `orderId` mà phương thức xử lý trực tiếp | Tham số phương thức |
| `OrderDraft` là dữ liệu chính của use case | Tham số phương thức |
| `requestId` cần cho logging ở nhiều tầng | Scoped Value |
| `tenantId` được nhiều tầng dùng để giới hạn dữ liệu | Scoped Value hoặc tham số tường minh tùy ranh giới bảo mật |
| Kết quả truy vấn cần trả về caller | Giá trị trả về hoặc kiểu kết quả |
| Trạng thái mutable cần được nhiều tác vụ cập nhật | Thiết kế đồng bộ, aggregate hoặc storage riêng |

Nếu dùng Scoped Value cho mọi dependency, chữ ký phương thức sẽ trông gọn hơn nhưng dependency thật trở nên khó nhìn thấy. Một phương thức `calculatePrice()` nên nhận giá, số lượng và chính sách giá mà nó xử lý trực tiếp. Chỉ những metadata thực sự cần xuyên qua nhiều tầng mới nên nằm trong context.

Với dữ liệu nhạy cảm như quyền truy cập, không dùng context để bỏ qua kiểm tra authorization. Scoped Value giúp truyền thông tin đã xác thực; mỗi thao tác vẫn phải thực hiện chính sách truy cập phù hợp với tài nguyên đang được yêu cầu.

## 6. Giữ context bất biến và tránh chia sẻ trạng thái mutable

Binding Scoped Value là theo từng thread. Khi giá trị được chia sẻ sang các thread con trong cấu trúc đồng thời được hỗ trợ, object được bind phải bất biến hoặc mọi truy cập phải được đồng bộ phù hợp.

Ví dụ này không an toàn về mặt thiết kế:

```java
final class MutableRequestContext {
    String tenantId;
    final List<String> auditEvents = new ArrayList<>();
}
```

Nếu object này được bind và nhiều tác vụ cùng sửa `auditEvents`, Scoped Value không tự bảo vệ danh sách khỏi race condition. Nó chỉ quản lý binding của tham chiếu, không quản lý đồng bộ nội dung object.

Thay vào đó, hãy dùng record context và sao chép phòng vệ các collection mutable bằng `List.copyOf()` hoặc `Set.copyOf()` ngay trong constructor. Nếu cần cập nhật context trong một phần xử lý lồng nhau, hãy tạo một giá trị mới rồi rebind trong phạm vi con:

```java
RequestContext outer = RequestContextScope.current();
RequestContext inner = new RequestContext(
        outer.requestId(),
        outer.tenantId(),
        outer.userId(),
        outer.locale(),
        Set.of("read", "elevated-audit"));

RequestContextScope.callWith(inner, () -> {
    performPrivilegedStep();
    return null;
});

// Sau callWith(), context ngoài lại có hiệu lực.
```

Không sửa object context đang được chia sẻ. Rebinding làm rõ rằng một thao tác con đang dùng một góc nhìn hoặc metadata khác, còn caller vẫn giữ context ban đầu.

## 7. Giữ số lượng Scoped Value ở mức hợp lý

Tài liệu API lưu ý Scoped Values được thiết kế để dùng với số lượng tương đối nhỏ. Cơ chế tra cứu binding có cache theo thread; khi ứng dụng sử dụng quá nhiều key theo chu kỳ, tỷ lệ cache hit có thể giảm.

Vì vậy, nếu một request luôn cần `requestId`, `tenantId`, `userId` và `locale`, hãy cân nhắc bind một `ScopedValue<RequestContext>` thay vì bốn key riêng biệt. Điều này cũng giúp người đọc nhận ra chúng cùng thuộc một đơn vị ngữ cảnh.

Không cần gộp các giá trị có vòng đời hoặc quyền sở hữu khác nhau chỉ để giảm số key. Ví dụ, context request và context giao dịch có thể có ranh giới riêng. Chọn cấu trúc dựa trên quan hệ nghiệp vụ trước, sau đó mới cân nhắc số lượng binding.

Không thiết kế ứng dụng dựa trên một con số cache cố định hoặc tự điều chỉnh system property nội bộ để bù cho quá nhiều key. Kích thước cache là chi tiết triển khai của JDK; cách thiết kế bền vững là giữ số binding hợp lý và đo hiệu năng trong workload thật khi cần.

## 8. Kiểm thử Scoped Value mà không để rò rỉ trạng thái

Vì binding tự động kết thúc khi `run()` hoặc `call()` hoàn tất, bài kiểm thử có thể tự tạo context cho từng trường hợp. Không cần một bước `tearDown()` để gọi `remove()` như khi dùng `ThreadLocal`.

Ví dụ dùng JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Locale;
import java.util.Set;
import org.junit.jupiter.api.Test;

class RequestContextScopeTest {
    private RequestContext sample(String requestId, String tenantId) {
        return new RequestContext(
                requestId,
                tenantId,
                "user-1",
                Locale.US,
                Set.of("read"));
    }

    @Test
    void contextIsAvailableOnlyInsideTheBinding() {
        RequestContext context = sample("req-1", "tenant-a");

        String tenant = RequestContextScope.callWith(
                context,
                () -> RequestContextScope.current().tenantId());

        assertEquals("tenant-a", tenant);
        assertFalse(RequestContextScope.isBound());
    }

    @Test
    void nestedBindingRestoresTheOuterContext() {
        RequestContext outer = sample("req-outer", "tenant-a");
        RequestContext inner = sample("req-inner", "tenant-b");

        String result = RequestContextScope.callWith(outer, () -> {
            String before = RequestContextScope.current().tenantId();

            String nested = RequestContextScope.callWith(
                    inner,
                    () -> RequestContextScope.current().tenantId());

            String after = RequestContextScope.current().tenantId();
            return before + "/" + nested + "/" + after;
        });

        assertEquals("tenant-a/tenant-b/tenant-a", result);
        assertFalse(RequestContextScope.isBound());
    }

    @Test
    void bindingIsRestoredWhenTheOperationThrows() {
        RequestContext context = sample("req-error", "tenant-a");

        assertThrows(IllegalStateException.class,
                () -> RequestContextScope.callWith(context, () -> {
                    assertEquals("tenant-a",
                            RequestContextScope.current().tenantId());
                    throw new IllegalStateException("simulated failure");
                }));

        assertFalse(RequestContextScope.isBound());
    }

    @Test
    void readingAnUnboundContextFailsFast() {
        assertFalse(RequestContextScope.isBound());
        assertThrows(java.util.NoSuchElementException.class,
                RequestContextScope::current);
    }
}
```

Các bài kiểm thử trên xác nhận bốn thuộc tính quan trọng: giá trị có mặt trong phạm vi bind, binding lồng nhau khôi phục giá trị ngoài, ngoại lệ không làm rò rỉ binding và việc đọc context bắt buộc ngoài phạm vi sẽ thất bại rõ ràng.

### Kiểm thử độc lập và chạy song song

Binding được quản lý theo thread. Các bài kiểm thử chạy trên những thread khác nhau có binding độc lập, nhưng vẫn nên tránh chia sẻ context mutable giữa test. Không dùng một static mutable context giả lập rồi sửa giá trị trong từng test; hãy bind một record mới cho mỗi trường hợp.

Với một context tùy chọn, có thể kiểm tra `isBound()` hoặc dùng `orElse(defaultValue)`. Với context bắt buộc như tenant hoặc principal đã xác thực, nên để `get()` thất bại hoặc dùng `orElseThrow()` để phát hiện test thiếu setup. Không dùng giá trị mặc định như `"anonymous"` để che giấu một test hoặc request bị thiếu ngữ cảnh bắt buộc.

## 9. Truyền context sang tác vụ bất đồng bộ

Scoped Value không tự động được kế thừa bởi mọi thread hoặc mọi tác vụ trong executor. Nếu gửi công việc sang `ExecutorService`, hãy lấy context hiện tại và bind lại trong thân tác vụ:

```java
RequestContext captured = RequestContextScope.current();

executor.execute(() ->
        RequestContextScope.runWith(captured, () -> {
            BackgroundJob.process();
        }));
```

Việc truyền tường minh ở ranh giới gửi tác vụ giúp người đọc biết context nào được chuyển sang công việc nền. Nó cũng tránh việc một thread pool vô tình dùng binding của request trước.

Trong Structured Concurrency, các tác vụ con được tạo qua `StructuredTaskScope` có thể kế thừa binding được chụp khi scope được mở. Tuy nhiên, Structured Concurrency vẫn là Preview trong JDK 27 theo JEP 533; nếu dùng, cần bật preview tương ứng. Không được suy luận rằng mọi API bất đồng bộ hoặc `CompletableFuture` đều tự động truyền Scoped Value.

Nếu tác vụ nền có thể sống lâu hơn request, hãy quyết định rõ dữ liệu nào được phép tồn tại sau request. Chỉ truyền snapshot context nhỏ cần thiết, không giữ nguyên một object request lớn hoặc tài nguyên có vòng đời ngắn.

## 10. Checklist thiết kế và kiểm thử

- Context chỉ chứa metadata cần truyền qua nhiều tầng.
- Dữ liệu nghiệp vụ trực tiếp vẫn được truyền bằng tham số hoặc giá trị trả về.
- Các giá trị luôn đi cùng nhau được gom vào một record nhỏ.
- Record dùng kiểu bất biến hoặc sao chép phòng vệ các collection mutable.
- Key là `private static final` trong lớp sở hữu; không công khai key nếu không cần.
- Request boundary hoặc application service chịu trách nhiệm bind context.
- Dùng `run()` hoặc `call()` để giới hạn thời gian sống; không tự quản lý cleanup.
- Không dùng Scoped Value như một kênh trả kết quả hoặc chia sẻ trạng thái mutable.
- Với executor độc lập, truyền context và bind lại rõ ràng.
- Kiểm thử trường hợp có binding, không có binding, nested rebinding và ngoại lệ.
- Không dùng fallback để che giấu context bắt buộc bị thiếu.
- Giữ số binding ở mức hợp lý; không dựa vào chi tiết cache nội bộ của JDK.

## 11. Trạng thái theo phiên bản Java

Scoped Values đã trải qua các mốc phát triển sau:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 20 | JEP 429 | Incubator |
| Java 21 | JEP 446 | Preview lần đầu |
| Java 22 | JEP 464 | Preview lần thứ hai |
| Java 23 | JEP 481 | Preview lần thứ ba |
| Java 24 | JEP 487 | Preview lần thứ tư |
| Java 25 | JEP 506 | Chính thức, không cần bật preview |
| Java 26–27 | — | API ổn định |

Một số ví dụ cũ dùng `ScopedValue.runWhere()` hoặc `ScopedValue.callWhere()`. Hai phương thức này đã bị loại bỏ trong Java 24 để API dùng nhất quán dạng fluent `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`. Java 25 cũng không cho phép dùng `null` làm giá trị dự phòng trong `orElse()`; nên cung cấp fallback có ý nghĩa hoặc dùng `orElseThrow()`.

Với JDK 25 trở lên, có thể sử dụng API ổn định mà không cần `--enable-preview`. Nếu dự án vẫn biên dịch ở mức Java 23 hoặc 24, Scoped Values trong các release đó vẫn là Preview và cần bật preview tương ứng. Không lấy trạng thái final của JDK 25 để suy ra source level thấp hơn cũng có API ổn định.

## Tài liệu tham khảo

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — lý do thiết kế và trạng thái chính thức từ Java 25.
- [ScopedValue (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, binding theo thread, capability, rebinding, kế thừa trong StructuredTaskScope và hướng dẫn giữ số binding nhỏ.
- [ScopedValue.Carrier (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — carrier bất biến, cách kết hợp nhiều binding bằng `where()` và thực thi qua `run()` hoặc `call()`.
- [StructuredTaskScope (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — quy tắc kế thừa binding và trạng thái Preview của Structured Concurrency.
- [Oracle Java 25 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — xác nhận Scoped Values trở thành tính năng chính thức trong Java 25.
