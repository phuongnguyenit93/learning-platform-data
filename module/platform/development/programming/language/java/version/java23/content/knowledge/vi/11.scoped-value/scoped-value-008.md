# Ràng buộc không đổi khác với đối tượng bất biến sâu

`ScopedValue` cung cấp một cách truyền dữ liệu theo chiều gọi hàm trong một phạm vi thực thi có giới hạn. Khi một phương thức mở binding, các phương thức được gọi trực tiếp hoặc gián tiếp trong phạm vi đó có thể đọc cùng giá trị qua key `ScopedValue`. Binding không có thao tác `set` hoặc `remove` để thay đổi tại chỗ; muốn dùng giá trị khác phải mở một dynamic scope lồng nhau, và binding trước đó được khôi phục khi scope mới kết thúc.

**Điều cần phân biệt là binding có phạm vi không đồng nghĩa với object được bind là bất biến.** `ScopedValue` không đóng băng object, không tạo bản sao và không biến một record có field `final` thành immutable sâu. Nếu object được chia sẻ giữa nhiều thread, Java API yêu cầu object đó phải bất biến hoặc mọi truy cập phải được đồng bộ đúng cách. Vì vậy, thiết kế an toàn thường bind một immutable snapshot có toàn bộ object graph bất biến.

`ScopedValue` là API ổn định từ Java 25 qua JEP 506 và tiếp tục có trong JDK 27. Các ví dụ trong bài dùng API ổn định hiện hành, không cần `--enable-preview`.

## 1. Binding của ScopedValue là gì?

Một `ScopedValue<T>` là key để truy cập một giá trị kiểu `T` trong dynamic scope của thread hiện tại. Nó thường được khai báo là `private static final` trong class sở hữu context:

```java
private static final ScopedValue<RequestContext> CURRENT_REQUEST =
        ScopedValue.newInstance();
```

Binding được mở bằng `ScopedValue.where(key, value)` và thực thi qua `run` hoặc `call`:

```java
ScopedValue.where(CURRENT_REQUEST, context).run(() -> processRequest());
```

Trong `processRequest()` và các phương thức được gọi tiếp theo, code có quyền truy cập key có thể lấy context bằng:

```java
RequestContext context = CURRENT_REQUEST.get();
```

Các đặc điểm quan trọng:

- Binding có hiệu lực trên thread đang thực thi `run` hoặc `call`.
- Binding tồn tại trong thời gian callback và các lời gọi lồng nhau hoàn tất.
- Khi callback kết thúc bình thường hoặc ném exception, binding tự động trở về trạng thái trước đó.
- Không có `set` hoặc `remove` trên `ScopedValue`; một giá trị mới được bind bằng `where` trong một scope khác.
- Có thể dùng `where(key1, value1).where(key2, value2)` để mở nhiều binding cùng lúc. `Carrier` tạo ra là immutable và thread-safe; gọi `where` trên carrier trả về một carrier mới.
- `where(key, null)` được API cho phép. Khi cần phân biệt key chưa bind với key đang bind giá trị `null`, dùng `isBound()`; `get()` ném `NoSuchElementException` nếu chưa bind.

`ScopedValue` truyền context theo chiều từ caller xuống callee. Nó không phải vùng lưu trữ để một callee tùy ý thay đổi giá trị mà caller đã bind.

## 2. Binding không làm object trở nên bất biến

Giả sử một chương trình bind một record chứa danh sách:

```java
import java.lang.ScopedValue;
import java.util.ArrayList;
import java.util.List;

final class ShallowRecordExample {
    private static final ScopedValue<UserContext> CURRENT =
            ScopedValue.newInstance();

    record UserContext(List<String> roles) {
    }

    public static void main(String[] args) {
        List<String> roles = new ArrayList<>(List.of("reader"));
        UserContext context = new UserContext(roles);

        ScopedValue.where(CURRENT, context).run(() -> {
            roles.add("admin");
            System.out.println(CURRENT.get().roles());
        });
    }
}
```

Kết quả là `[reader, admin]`. Binding của `CURRENT` vẫn giữ nguyên cùng một reference `UserContext`, nhưng danh sách bên trong object đã bị thay đổi thông qua một reference khác. `record` tạo các component field `final`, nghĩa là reference `roles` không thể bị gán lại sau khi record được tạo; điều đó không làm cho object `ArrayList` mà reference trỏ tới trở nên bất biến.

Tương tự, `final` trên một field chỉ ngăn gán lại reference. Nó không ngăn gọi phương thức làm thay đổi object được tham chiếu:

```java
final class RequestContext {
    private final List<String> roles;

    RequestContext(List<String> roles) {
        this.roles = roles;
    }

    List<String> roles() {
        return roles;
    }
}
```

Trong ví dụ này, `roles` không thể trỏ sang list khác sau constructor, nhưng caller vẫn có thể thêm hoặc xóa phần tử nếu giữ reference tới list, và người nhận từ `roles()` cũng có thể sửa list.

Đây là khác biệt giữa **binding bất biến** và **object bất biến**:

| Khái niệm | Điều được bảo đảm | Điều không được bảo đảm |
|---|---|---|
| Binding `ScopedValue` | Key được bind trong dynamic scope; binding tự kết thúc khi scope đóng | Object được bind không bị sửa |
| Field `final` | Reference hoặc giá trị primitive của field không được gán lại sau khi khởi tạo | Object mà reference trỏ tới bất biến |
| Record | Các component field được tạo là `final`; cú pháp dữ liệu gọn và rõ | Object graph của component bất biến sâu |
| Unmodifiable collection | Không thể sửa cấu trúc collection qua reference đó | Các phần tử bên trong collection bất biến |
| Deeply immutable object | Trạng thái quan sát được của toàn bộ object graph không thể bị thay đổi sau khi tạo | Không tự động được bảo đảm chỉ nhờ `final`, record hoặc `List.copyOf` |

## 3. Bất biến nông và bất biến sâu

Một object bất biến nông (shallowly immutable) ngăn thay đổi trực tiếp ở lớp ngoài cùng, nhưng vẫn có thể chứa object con mutable. Một object bất biến sâu (deeply immutable) không để lộ đường dẫn có thể sửa đổi bất kỳ phần trạng thái nào trong object graph sau khi tạo.

Ví dụ, record sau chỉ bất biến nông:

```java
record RequestContext(String traceId, List<String> roles) {
}
```

`traceId` là `String` bất biến, nhưng `roles` có thể là `ArrayList` mutable. Component field của record là final; danh sách vẫn có thể thay đổi.

Có thể tạo snapshot không sửa được của list trong compact constructor:

```java
import java.util.List;
import java.util.Objects;

record RequestContext(String traceId, List<String> roles) {
    RequestContext {
        Objects.requireNonNull(traceId, "traceId");
        roles = List.copyOf(roles);
    }
}
```

Trong ví dụ này, `List.copyOf` tạo một list không sửa được từ các phần tử đầu vào. Vì `String` là immutable, cả cấu trúc list lẫn các phần tử đều không thể bị thay đổi qua object context. Đối với đúng kiểu dữ liệu này, record đã có object graph bất biến sâu.

Tuy nhiên, `List.copyOf` chỉ sao chép cấu trúc collection, không sao chép sâu từng phần tử. Nếu phần tử là object mutable, trạng thái của phần tử vẫn có thể thay đổi:

```java
final class MutableRole {
    private String name;

    MutableRole(String name) {
        this.name = name;
    }

    void rename(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }
}

record RoleContext(List<MutableRole> roles) {
    RoleContext {
        roles = List.copyOf(roles); // Chỉ bảo vệ cấu trúc list
    }
}
```

Người giữ reference tới một `MutableRole` vẫn có thể gọi `rename`, kể cả khi list trong `RoleContext` không sửa được. Để đạt bất biến sâu, cần chuyển từng phần tử thành immutable value, tạo bản sao bất biến của phần tử, hoặc thiết kế sao cho không có reference mutable nào thoát ra ngoài.

Một số điểm cần nhớ:

- `Collections.unmodifiableList(list)` tạo view không sửa được; nếu code khác còn giữ `list` gốc thì thay đổi trên list gốc vẫn xuất hiện trong view.
- `List.copyOf(list)` tạo snapshot không sửa được về cấu trúc, nhưng là phép sao chép nông.
- `Map.copyOf(map)` cũng bảo vệ cấu trúc map, không làm các key/value mutable trở thành immutable.
- Record chỉ làm component field `final`; cần kiểm tra tính bất biến của từng component và toàn bộ object mà chúng tham chiếu.
- Một class có getter chỉ trả bản sao hoặc immutable value dễ kiểm soát hơn class để lộ trực tiếp collection mutable.

## 4. Tạo context bất biến sâu để bind

Một cách triển khai phù hợp là thiết kế context như một snapshot chỉ chứa value bất biến. Ví dụ:

```java
import java.lang.ScopedValue;
import java.util.List;
import java.util.Objects;

public class ScopedValueContextExample {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, List<String> roles) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            roles = List.copyOf(roles);
        }
    }

    public static void main(String[] args) {
        RequestContext context = new RequestContext(
                "req-42", List.of("reader", "report-viewer"));

        ScopedValue.where(CURRENT_REQUEST, context).run(
                ScopedValueContextExample::processRequest);
    }

    private static void processRequest() {
        RequestContext context = CURRENT_REQUEST.get();
        authorize(context);
        System.out.println("Processing " + context.requestId());
    }

    private static void authorize(RequestContext context) {
        if (!context.roles().contains("reader")) {
            throw new SecurityException("Missing reader role");
        }
    }
}
```

Context này có object graph bất biến sâu vì `String` bất biến, `List.copyOf` bảo vệ cấu trúc list, và các phần tử list cũng là `String`. Caller có thể sửa list nguồn sau khi tạo context mà không làm thay đổi snapshot đã bind. Callee chỉ đọc context; không có phương thức nào để sửa danh sách roles.

Nếu context chứa nhiều loại dữ liệu, có thể gộp chúng vào một record duy nhất thay vì tạo rất nhiều key `ScopedValue`. Tất cả component cần được đánh giá đệ quy: `final` reference tới một service mutable, một map mutable hoặc một object có setter vẫn không tạo ra context bất biến sâu.

## 5. Khi nào phải đồng bộ hóa?

Tài liệu Java SE quy định rằng khi một scoped value được chia sẻ giữa các thread, giá trị được bind phải là object bất biến hoặc mọi truy cập tới giá trị đó phải được đồng bộ phù hợp. Đây là điều kiện về object `T`, không phải về binding.

Nếu bắt buộc chia sẻ object mutable, tất cả thread đọc và ghi phải tuân theo cùng một cơ chế đồng bộ và cùng một lock. Chỉ đồng bộ hóa các lần ghi mà để đọc không đồng bộ vẫn có thể tạo data race. Việc dùng `volatile` cho reference cũng không tự làm cho các field mutable bên trong object an toàn khi truy cập đồng thời.

Ví dụ sau minh họa một object mutable tự bảo vệ trạng thái bằng cùng một monitor:

```java
final class SynchronizedCounter {
    private long value;

    synchronized void increment() {
        value++;
    }

    synchronized long value() {
        return value;
    }
}
```

Nếu bind `SynchronizedCounter` và nhiều thread cùng truy cập, cả phương thức đọc lẫn ghi đều đồng bộ trên cùng instance. Cách này đáp ứng nguyên tắc đồng bộ hóa, nhưng vẫn tạo trạng thái dùng chung mutable, cần kiểm soát contention và vòng đời. Với request context, principal, tenant, trace metadata hoặc cấu hình chỉ đọc, immutable snapshot thường đơn giản và dễ kiểm chứng hơn.

Không nên hiểu `ConcurrentHashMap` hoặc một collection thread-safe là bảo đảm toàn bộ object graph an toàn. Collection có thể bảo vệ thao tác trên cấu trúc của nó, nhưng object mutable được lưu làm value vẫn cần bất biến hoặc cơ chế đồng bộ riêng.

## 6. Nested scope và khôi phục binding

Một scoped value có thể được bind lại trong dynamic scope lồng nhau. Khi scope trong kết thúc, binding bên ngoài được khôi phục:

```java
import java.lang.ScopedValue;

final class NestedBindingExample {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    static void run() {
        ScopedValue.where(TENANT, "tenant-a").run(() -> {
            System.out.println(TENANT.get()); // tenant-a

            ScopedValue.where(TENANT, "tenant-b").run(() ->
                    System.out.println(TENANT.get())); // tenant-b

            System.out.println(TENANT.get()); // tenant-a
        });
    }
}
```

Việc khôi phục xảy ra kể cả khi callback ném exception. Đây là lý do binding phù hợp với context có vòng đời rõ như một request hoặc một thao tác nghiệp vụ. Nested rebinding thay đổi giá trị được nhìn thấy trong scope lồng nhau; nó không sửa object đã bind ở scope ngoài. Nếu hai scope cùng bind một object mutable rồi sửa object đó, thay đổi bên trong object vẫn tồn tại sau khi scope trong kết thúc.

Có thể bind nhiều key bằng một `Carrier`:

```java
ScopedValue.where(USER, user)
        .where(TRACE_ID, traceId)
        .run(() -> handleRequest());
```

`Carrier` gom các mapping key-value để chạy một thao tác. Nó không biến các object value thành immutable; từng value vẫn phải đáp ứng yêu cầu bất biến hoặc đồng bộ hóa khi chia sẻ qua thread.

## 7. Chia sẻ qua thread và Structured Concurrency

Binding của `ScopedValue` là per-thread. Nó không tự động trở thành biến toàn cục cho mọi thread trong process. API hỗ trợ kế thừa binding trong cấu trúc task có giới hạn: khi dùng `StructuredTaskScope`, các binding hiện hành được chụp tại thời điểm mở scope và được kế thừa bởi các thread chạy subtask qua `fork`.

Có hai điều kiện cần phân biệt:

1. **Phạm vi kế thừa:** binding được truyền trong mô hình structured task nơi các task con kết thúc trong thời gian scope của task cha còn tồn tại. Không giả định mọi thread tự tạo hoặc mọi tác vụ gửi vào executor đều tự động nhận binding.
2. **An toàn của value:** object được kế thừa qua thread vẫn phải immutable hoặc mọi truy cập phải đồng bộ. Việc API truyền binding an toàn không làm object mutable trở nên thread-safe.

Trong JDK 27, `StructuredTaskScope` vẫn là preview API. Có thể dùng `ScopedValue` độc lập với API preview này cho truyền context trong cùng thread. Nếu cần tích hợp với structured concurrency, hãy bật và kiểm soát preview theo đúng JDK mục tiêu; không trình bày `StructuredTaskScope` như API ổn định.

Với thread hoặc executor không có cơ chế kế thừa scoped binding, hãy truyền context tường minh qua tham số hoặc mở binding mới bên trong tác vụ được gửi đi. Không dùng `InheritableThreadLocal` như một cách thay thế mặc định cho cơ chế kế thừa có cấu trúc.

## 8. ScopedValue so với ThreadLocal

`ScopedValue` nên được ưu tiên khi mục tiêu là truyền một giá trị theo chiều từ caller xuống callee trong phạm vi có giới hạn. `ThreadLocal` vẫn có trường hợp sử dụng riêng, nhưng hai API không có cùng ngữ nghĩa:

| Tiêu chí | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Gán giá trị | Bind khi mở scope bằng `where` | Gán/thay đổi bằng `set` |
| Kết thúc vòng đời | Tự động khi scope kết thúc | Phải quản lý, thường cần `remove` |
| Cách truyền | Theo dynamic call scope | Theo thread đang truy cập |
| Thay đổi từ callee | Không sửa binding hiện tại; có thể mở scope lồng nhau | Có thể gọi `set` thay giá trị của thread |
| Kế thừa task | Có hỗ trợ trong cấu trúc `StructuredTaskScope` | `InheritableThreadLocal` có cơ chế riêng và chi phí kế thừa |
| Phù hợp | Request context, security principal, tenant, trace metadata chỉ đọc | Trạng thái mutable thực sự gắn với thread và có vòng đời được quản lý rõ |

Không nên chuyển mọi `ThreadLocal` sang `ScopedValue` máy móc. Trước khi thay thế, xác định xem dữ liệu có thực sự là context chỉ đọc được truyền xuống trong một thao tác hay là trạng thái mutable gắn với thread. Nếu là trường hợp thứ nhất, `ScopedValue` thường có hợp đồng rõ hơn và tránh quên xóa dữ liệu sau khi xử lý.

## 9. API ổn định và lịch sử preview

Scoped Values được phát triển qua nhiều giai đoạn trước khi ổn định:

| JDK | JEP | Trạng thái |
|---|---:|---|
| Java 20 | [JEP 429](https://openjdk.org/jeps/429) | Incubator |
| Java 21 | [JEP 446](https://openjdk.org/jeps/446) | Preview lần 1 |
| Java 22 | [JEP 464](https://openjdk.org/jeps/464) | Preview lần 2 |
| Java 23 | [JEP 481](https://openjdk.org/jeps/481) | Preview lần 3 |
| Java 24 | [JEP 487](https://openjdk.org/jeps/487) | Preview lần 4 |
| Java 25 | [JEP 506](https://openjdk.org/jeps/506) | Hoàn tất, API ổn định |
| Java 26 và Java 27 | — | Tiếp tục ổn định |

Trên JDK 25 trở lên, dùng cú pháp hiện hành `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`; không bật `--enable-preview` cho ScopedValue. Một số preview API cũ đã thay đổi qua các vòng phát triển, vì vậy không sao chép ví dụ cũ dùng các helper như `runWhere` hoặc `callWhere` vào mã hiện tại. API cho phép bind giá trị `null`; nếu cần phân biệt trường hợp đó với trạng thái chưa bind, kiểm tra `isBound()` trước khi đọc. `get()` ném `NoSuchElementException` khi chưa bind. Tham số mặc định của `orElse` phải khác null, vì vậy không dùng `orElse(null)`.

## 10. Hướng dẫn áp dụng

- Dùng `ScopedValue` để truyền context chỉ đọc qua chuỗi lời gọi mà không phải thêm tham số vào mọi phương thức trung gian.
- Khai báo key `private static final` trong phạm vi class hoặc nest cần quyền truy cập; coi key là capability để đọc dữ liệu.
- Bind một immutable snapshot thay vì object service, collection hoặc context có setter.
- Với record, kiểm tra mọi component. `final` component không làm object được tham chiếu bất biến.
- Sao chép collection đầu vào bằng `List.copyOf` hoặc `Map.copyOf` để bảo vệ cấu trúc, sau đó bảo đảm các phần tử và value cũng bất biến.
- Nếu cần chia sẻ object mutable qua thread, đồng bộ hóa mọi lần đọc và ghi bằng cùng một cơ chế; cân nhắc chuyển sang immutable snapshot trước.
- Không giả định thread mới hoặc tác vụ executor tự động nhận binding. Dùng structured task inheritance khi có cấu trúc hỗ trợ, hoặc truyền/bind context tường minh.
- Dùng `isBound()` hoặc `orElseThrow()` khi binding là bắt buộc; dùng `orElse(nonNullDefault)` khi có giá trị mặc định hợp lệ.
- Chỉ bind số lượng key vừa phải. Nếu cần truyền nhiều metadata liên quan, gộp vào một record immutable thay vì tạo nhiều scoped values độc lập.

## Kết luận

`ScopedValue` làm cho **binding** có vòng đời giới hạn và không thể bị thay đổi tại chỗ trong scope hiện tại. Nó không làm cho **object được bind** trở nên bất biến. `final`, record và collection không sửa được chỉ bảo vệ một phần cấu trúc; muốn chia sẻ an toàn giữa các thread, cần một object graph bất biến sâu hoặc đồng bộ hóa mọi truy cập. Với request context và metadata chỉ đọc, hãy tạo immutable snapshot, bind snapshot trong `where(...).run/call`, và để scope tự khôi phục binding khi thao tác kết thúc.

## Tài liệu tham khảo

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506)
- [Java SE 27 API — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html)
- [Java SE 27 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
- [Java SE 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle — Significant Changes in JDK 25, Scoped Values](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
- [JEP 429 — Scoped Values (Incubator), JDK 20](https://openjdk.org/jeps/429)
- [JEP 446 — Scoped Values (Preview), JDK 21](https://openjdk.org/jeps/446)
- [JEP 464 — Scoped Values (Second Preview), JDK 22](https://openjdk.org/jeps/464)
- [JEP 481 — Scoped Values (Third Preview), JDK 23](https://openjdk.org/jeps/481)
- [JEP 487 — Scoped Values (Fourth Preview), JDK 24](https://openjdk.org/jeps/487)
