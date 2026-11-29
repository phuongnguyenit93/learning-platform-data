# Chủ sở hữu scope và giới hạn gọi `fork`, `join`, `close`

`StructuredTaskScope` tổ chức một nhóm tác vụ con thành một đơn vị công việc có vòng đời rõ ràng. Một thread mở scope sẽ trở thành *owner* (chủ sở hữu). Chỉ owner đó được gọi `fork()`, `join()` và `close()`. Các tác vụ con chạy đồng thời trong những thread riêng, nhưng không được tự quản lý scope cha.

Ba lời gọi có thứ tự và vai trò riêng:

- `fork()` tạo tác vụ con. Owner gọi các lần `fork()` trong giai đoạn khởi chạy, trước khi scope được join.
- `join()` chờ kết quả của nhóm tác vụ theo chính sách của scope. Với scope mặc định, nó chờ tất cả tác vụ thành công hoặc dừng sớm khi có tác vụ thất bại.
- `close()` đóng scope, hủy và interrupt các tác vụ còn chạy, rồi chờ tất cả thread con kết thúc. Nếu owner đã fork ít nhất một tác vụ mà chưa từng gọi `join()`, `close()` vẫn đóng và chờ xong nhưng sau đó ném `IllegalStateException`.

## Trạng thái tính năng và API hiện hành

Structured Concurrency được thử nghiệm qua các giai đoạn sau:

| Phiên bản Java | JEP | Trạng thái |
|---|---|---|
| Java 19 | JEP 428 | Incubator lần đầu |
| Java 20 | JEP 437 | Incubator lần thứ hai |
| Java 21 | JEP 453 | Preview lần đầu |
| Java 22 | JEP 462 | Preview lần thứ hai |
| Java 23 | JEP 480 | Preview lần thứ ba |
| Java 24 | JEP 499 | Preview lần thứ tư |
| Java 25 | JEP 505 | Preview lần thứ năm; API được thiết kế lại đáng kể |
| Java 26 | JEP 525 | Preview lần thứ sáu |
| Java 27 | JEP 533 | Preview lần thứ bảy |
| Java 28 | JEP 543 | Đã tích hợp để trở thành API chính thức; JDK 28 vẫn là Early Access, chưa GA tại ngày 29-11-2026 |

Tại ngày 29-11-2026, JDK 27 là bản Java mới nhất đã GA; Structured Concurrency trong JDK 27 vẫn là preview API lần thứ bảy. Mã chạy trên JDK 27 cần bật preview khi biên dịch và chạy. JEP 543 đã được tích hợp vào JDK 28 Early Access để đưa API ra khỏi preview; bản final giữ nguyên API của JDK 27, nhưng JDK 28 chưa GA và lịch phát hành dự kiến là tháng 3-2027. Vì vậy, phân biệt rõ môi trường: JDK 27 GA vẫn cần preview flag; bản JDK 28 EA đã tích hợp JEP 543 dùng API final không cần preview flag.

Phần ví dụ bên dưới trình bày API `open()` và `Joiner` đã ổn định về hình dạng từ JDK 27 và được giữ nguyên trong JDK 28 theo JEP 543. Khi triển khai, dùng bản JDK đã được dự án chấp nhận; đừng coi JDK 28 EA là bản GA.

Các ví dụ cũ dùng constructor như `new StructuredTaskScope.ShutdownOnFailure()` hoặc `new StructuredTaskScope.ShutdownOnSuccess()` thuộc những phiên bản API preview trước Java 25. API được thiết kế lại ở JEP 505; không dùng các constructor cũ trong dự án hiện đại.

## Scope owner là ai?

Owner là thread gọi phương thức tĩnh `StructuredTaskScope.open()`. Quyền sở hữu gắn với thread này trong suốt vòng đời scope:

1. Owner mở scope.
2. Owner gọi `fork()` để tạo các tác vụ con.
3. Owner gọi `join()` để nhận kết quả hoặc exception theo chính sách của scope.
4. Owner đóng scope, thường tự động qua `try-with-resources`.

Một thread khác không thể thay owner gọi `fork()`, `join()` hoặc `close()`. Nếu gọi từ thread sai, API ném `WrongThreadException`. Việc truyền tham chiếu scope vào một tác vụ con không chuyển quyền sở hữu cho tác vụ đó.

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> {
        // Không hợp lệ: lambda này chạy trên thread con,
        // không phải thread đã mở scope.
        // scope.fork(() -> doMoreWork());
        // scope.join();
        // scope.close();
        return fetchData();
    });

    scope.join(); // Owner gọi trên thread mở scope
}
```

Tác vụ con chỉ thực hiện công việc của nó và trả kết quả. Owner quyết định tạo tác vụ, chờ nhóm tác vụ và đóng scope. Cách tổ chức này giữ cấu trúc cha–con rõ ràng và ngăn một tác vụ tự ý làm hỏng vòng đời của nhóm.

## Vòng đời hợp lệ của scope

```text
Thread T1 (owner)
    |
    +-- StructuredTaskScope.open()
    |       |
    |       +-- capture context / scoped-value bindings
    |
    +-- fork(task A) --------> Thread T2 chạy task A
    |
    +-- fork(task B) --------> Thread T3 chạy task B
    |
    +-- join()  <------------- chờ theo chính sách Joiner
    |
    +-- đọc kết quả / xử lý lỗi
    |
    +-- close() -------------- cancel/interrupt nếu còn việc,
    |                           chờ T2 và T3 kết thúc
    |
    +-- tiếp tục sau scope
```

`StructuredTaskScope` được thiết kế để dùng với `try-with-resources`. Khối `try` xác định phạm vi mà các tác vụ con được phép tồn tại. Khi rời khối, `close()` bảo đảm các thread do scope tạo đã kết thúc trước khi luồng owner tiếp tục.

## Giới hạn gọi `fork()`

`fork()` tạo một subtask trong scope và trả về đối tượng `Subtask` làm handle để owner đọc kết quả sau khi join.

```java
var subtask = scope.fork(() -> fetchProfile());
```

Với API mặc định, mỗi lần `fork(Callable)` tạo một thread mới, mặc định là virtual thread. `fork(Runnable)` dùng cho tác vụ không cần trả kết quả. Owner có thể fork nhiều tác vụ trong giai đoạn khởi chạy.

Các giới hạn chính:

- Chỉ owner được gọi `fork()`.
- Không được gọi `fork()` sau khi `join()` đã trả outcome, dù outcome là bình thường hay exception theo chính sách của scope.
- Không được gọi `fork()` sau khi scope đã đóng.
- Nếu scope đã bị cancel, lời gọi `fork()` không khởi chạy thread mới; handle trả về ở trạng thái `UNAVAILABLE`.
- Với scope mở bên trong một binding của `ScopedValue`, các binding hiện hành tại thời điểm fork phải khớp với binding đã được chụp khi mở scope. Nếu không, API báo `StructureViolationException`.

Ví dụ không hợp lệ:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchA());
    scope.join();

    scope.fork(() -> fetchB()); // IllegalStateException: đã join
}
```

Hãy hoàn tất danh sách tác vụ trước khi gọi `join()`. Nếu sau khi join bạn nhận ra còn công việc khác, hãy mở một scope mới với vòng đời riêng hoặc thực hiện công việc đó tuần tự theo thiết kế.

## Giới hạn gọi `join()`

`join()` là điểm đồng bộ để owner đợi các tác vụ con theo chính sách của scope:

```java
scope.fork(() -> fetchProfile());
scope.fork(() -> fetchOrders());

scope.join();
```

Với `StructuredTaskScope.open()` mặc định trong JDK 27:

- Nếu tất cả tác vụ con thành công, `join()` trả về `null`.
- Nếu một tác vụ con thất bại, scope bị cancel, các tác vụ chưa hoàn tất bị interrupt và `join()` ném `ExecutionException` với exception của tác vụ lỗi làm cause.
- Nếu thread owner bị interrupt trong lúc chờ, `join()` ném `InterruptedException` và xóa interrupt status khi ném.

Các giới hạn:

- Chỉ owner được gọi `join()`.
- `join()` chỉ được gọi một lần để lấy outcome, trừ trường hợp lần gọi trước ném `InterruptedException`; khi đó owner có thể gọi lại để tiếp tục chờ.
- Không gọi `fork()` sau khi đã join.
- Phải có một lần gọi `join()` sau khi fork tác vụ để lấy outcome. Nếu rời scope mà đã fork nhưng chưa từng attempt `join()`, `close()` sẽ ném `IllegalStateException` sau khi đã đóng scope.

`join()` không phải phương thức lấy kết quả riêng lẻ của từng tác vụ. Nó chờ và trả outcome của cả scope. Sau khi join thành công, owner mới đọc kết quả từ từng `Subtask` bằng `get()`; nếu dùng Joiner tạo sẵn kết quả tổng hợp, owner có thể nhận kết quả trực tiếp từ `join()`.

## Giới hạn gọi `close()`

`close()` kết thúc vòng đời scope. Nó thường được gọi tự động bởi `try-with-resources`:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchA());
    scope.fork(() -> fetchB());
    scope.join();
}
// close() đã chạy trước khi thực thi tiếp ở đây
```

Hành vi của `close()`:

1. Chỉ owner được gọi.
2. Nếu scope chưa bị cancel, `close()` cancel scope và interrupt các tác vụ chưa hoàn tất.
3. `close()` chờ tất cả thread con kết thúc trước khi trả về.
4. Nếu thread owner bị interrupt trong lúc `close()` đang chờ, phương thức vẫn tiếp tục chờ cho đến khi các thread con kết thúc, rồi đặt lại interrupt status của owner.
5. Nếu owner đã fork nhưng chưa từng attempt `join()`, `close()` ném `IllegalStateException` sau khi đóng và chờ các thread con kết thúc.

Việc gọi `close()` không thay thế `join()`. `join()` lấy outcome theo chính sách; `close()` dọn dẹp vòng đời và bảo đảm không còn thread con chạy vượt khỏi scope.

Subtask nên phản hồi interruption và dừng nhanh khi bị cancel. Nếu subtask bỏ qua interrupt hoặc mắc trong thao tác không interruptible, `close()` có thể phải chờ rất lâu, thậm chí vô thời hạn.

## Ví dụ đúng: fork, join, đọc kết quả và close

Ví dụ dùng scope mặc định để gọi đồng thời hai dịch vụ. `User` và `List<Order>` là hai kiểu kết quả khác nhau nên scope dùng type parameter `Object` làm kiểu kết quả chung.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id, String name) { }
record Order(String id, int total) { }
record Dashboard(User user, List<Order> orders) { }

public class DashboardService {
    public Dashboard loadDashboard(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.<Object>open()) {
            var userTask = scope.fork(() -> fetchUser(userId));
            var ordersTask = scope.fork(() -> fetchOrders(userId));

            // Owner chờ toàn bộ nhóm theo chính sách mặc định.
            scope.join();

            // Chỉ đọc kết quả sau join.
            User user = userTask.get();
            List<Order> orders = ordersTask.get();

            return new Dashboard(user, orders);
        }
        // try-with-resources gọi close() trên chính owner thread.
    }

    private User fetchUser(String userId) {
        return new User(userId, "Lan");
    }

    private List<Order> fetchOrders(String userId) {
        return List.of(new Order("O-100", 250));
    }
}
```

Luồng owner mở scope, fork hai tác vụ, join, đọc kết quả rồi rời khối `try`. `close()` tự động chạy trên cùng owner thread. Nếu một tác vụ thất bại, chính sách mặc định cancel scope và `join()` ném `ExecutionException`; khi đó `close()` vẫn bảo đảm các tác vụ còn chạy được interrupt và kết thúc trước khi phương thức thoát.

## Vì sao phải gọi `join()` trước khi rời scope?

`join()` làm rõ rằng owner đã chờ outcome của nhóm tác vụ. Nếu bỏ `join()`:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchA());
    scope.fork(() -> fetchB());
} // close cancel và chờ, sau đó ném IllegalStateException
```

Scope vẫn được đóng an toàn: các tác vụ bị interrupt và `close()` chờ chúng kết thúc. Nhưng vì owner chưa attempt `join()`, API báo `IllegalStateException` để chỉ ra rằng chương trình bỏ qua điểm lấy outcome. Không nên dựa vào exception này như một cơ chế điều khiển bình thường.

Nếu cần hủy tác vụ vì lỗi hoặc điều kiện nghiệp vụ, hãy để chính sách Joiner quyết định thời điểm cancel và để owner gọi `join()` để lấy outcome. Sau đó `close()` hoàn tất dọn dẹp.

## Scope lồng nhau và thứ tự đóng

Một subtask có thể mở scope con để tiếp tục chia nhỏ công việc. Mỗi scope con có owner là thread đã mở nó. Scope phải được đóng theo thứ tự ngược với thứ tự mở: scope con đóng trước, scope cha đóng sau.

```java
try (var parent = StructuredTaskScope.open()) {
    parent.fork(() -> {
        try (var child = StructuredTaskScope.open()) {
            child.fork(() -> fetchPartA());
            child.fork(() -> fetchPartB());
            child.join();
        }
        return processCombinedParts();
    });

    parent.join();
}
```

Ở ví dụ này, thread con là owner của `child`; thread ngoài là owner của `parent`. Mỗi owner chỉ quản lý scope do chính thread đó mở. `try-with-resources` giúp đóng child trước khi tác vụ con trả kết quả, rồi parent join và đóng sau.

Nếu owner cố đóng scope cha trong khi scope lồng bên trong vẫn còn mở, API có thể đóng các scope con theo thứ tự ngược, đóng scope cha rồi ném `StructureViolationException`. Hãy giữ cấu trúc mở/đóng lồng nhau tương ứng trong mã nguồn.

## Kết hợp với ScopedValue

Khi mở scope, thread owner chụp các binding `ScopedValue` hiện hành. Những tác vụ được fork trong scope kế thừa các binding đó. Vì `close()` đợi tất cả tác vụ con kết thúc, binding của phạm vi cha không bị phục hồi trước khi tác vụ con dùng xong.

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void handleRequest(String requestId) throws Exception {
    ScopedValue.where(REQUEST_ID, requestId).run(() -> {
        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> {
                audit(REQUEST_ID.get()); // Kế thừa binding khi scope được mở
                return null;
            });
            scope.join();
        }
    });
}
```

Hãy mở scope bên trong phạm vi binding mà các tác vụ con cần kế thừa. Nếu scope được mở trước rồi mới bind ScopedValue, sau đó fork trong binding mới, API phát hiện cấu trúc không khớp và ném `StructureViolationException`. Giá trị được chia sẻ giữa các thread nên bất biến hoặc mọi truy cập phải được đồng bộ.

## Những lỗi thường gặp

| Cách dùng sai | Hệ quả | Cách làm đúng |
|---|---|---|
| Thread con gọi `scope.fork()` | `WrongThreadException` | Chỉ owner tạo tác vụ con |
| Thread con gọi `scope.join()` hoặc `scope.close()` | `WrongThreadException` | Owner quản lý vòng đời scope |
| Gọi `fork()` sau `join()` | `IllegalStateException` | Fork xong toàn bộ rồi mới join |
| Fork tác vụ nhưng rời scope mà chưa attempt `join()` | `close()` ném `IllegalStateException` sau khi dọn dẹp | Gọi `join()` để lấy outcome |
| Đọc `Subtask.get()` trước khi join | Trạng thái subtask chưa được bảo đảm; API ném `IllegalStateException` | Join xong rồi mới đọc kết quả |
| Đóng scope cha trước scope con | `StructureViolationException` | Đóng scope theo thứ tự LIFO |
| Subtask không phản hồi interrupt | `close()` có thể chờ rất lâu | Thiết kế tác vụ có điểm dừng/cancel rõ ràng |
| Dùng constructor `ShutdownOnFailure` từ ví dụ cũ | Mã dựa trên API preview đã được thiết kế lại | Dùng `StructuredTaskScope.open()` và `Joiner` hiện hành |

## Checklist trước khi dùng scope

1. Thread nào gọi `open()`? Đó phải là thread duy nhất quản lý scope.
2. Tất cả lời gọi `fork()` đã hoàn tất trước khi owner gọi `join()` chưa?
3. Owner đã gọi `join()` để nhận outcome chưa?
4. Kết quả `Subtask.get()` chỉ được đọc sau join và trên owner thread chưa?
5. `try-with-resources` có bảo đảm `close()` chạy trên owner thread không?
6. Tác vụ con có phản hồi interruption để `close()` không bị treo không?
7. Scope lồng nhau có được đóng theo thứ tự ngược lúc mở không?
8. Nếu dùng ScopedValue, scope có được mở trong đúng binding cần kế thừa không?
9. Dự án có chủ động bật preview và chấp nhận việc API có thể thay đổi ở JDK tiếp theo không?

## Biên dịch và chạy trên JDK 27

Với JDK 27 GA, Structured Concurrency vẫn là preview (JEP 533). Cần bật preview ở cả bước biên dịch và chạy:

```bash
javac --release 27 --enable-preview StructuredScopeDemo.java
java --enable-preview StructuredScopeDemo
```

Trên JDK 28 Early Access đã tích hợp JEP 543, API này là final và không cần `--enable-preview`; tuy nhiên JDK 28 chưa phải bản GA tại ngày 29-11-2026. Không dùng ví dụ constructor-based từ các bản preview cũ. API hiện hành sử dụng `StructuredTaskScope.open()`, `scope.fork(...)`, `scope.join()` và `try-with-resources` để đóng scope.

## Tài liệu tham khảo

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — trạng thái preview trong Java 27.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — hoàn tất API trong JDK 28, không thay đổi API so với preview thứ bảy của JDK 27.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — owner, `open()`, `fork()`, `join()`, `close()`, Joiner và cấu hình.
- [Java SE 27 Guide: Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — quy trình mở scope, fork, join, xử lý kết quả và đóng scope.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — JDK 27 GA tháng 9-2026; JDK 28 dự kiến GA tháng 3-2027.
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505) — thiết kế lại API ở Java 25, chuyển sang `open()` và `Joiner`.
- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) — trạng thái tính năng trong Java 23.
