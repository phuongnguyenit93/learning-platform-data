# Fork tác vụ, join và đọc kết quả theo hợp đồng

Structured Concurrency gom các tác vụ con có liên quan vào một phạm vi có vòng đời rõ ràng. Tác vụ cha mở một `StructuredTaskScope`, gọi `fork()` để chạy các công việc độc lập đồng thời, gọi `join()` để chờ và nhận kết quả theo chính sách đã chọn, rồi đóng scope. Nhờ vậy, lỗi và hủy tác vụ được xử lý ở cấp nhóm; tác vụ cha không rời khỏi scope khi các thread con vẫn còn chạy.

## Trạng thái phiên bản cần biết

Structured Concurrency được giới thiệu dưới dạng preview lần thứ ba trong Java 23 (JEP 480), tiếp tục qua các bản preview Java 24 đến Java 27. JDK 27 là lần preview thứ bảy (JEP 533). JEP 543 đã hoàn tất tính năng và được tích hợp vào JDK 28 ngày 17/10/2026; API final giữ nguyên chữ ký của preview Java 27. Tại ngày 29/11/2026, JDK 27 vẫn là bản GA mới nhất, còn JDK 28 mới ở giai đoạn Early Access và dự kiến GA vào tháng 03/2027. Vì vậy:

- Với JDK 28 Early Access hoặc bản GA sau này: dùng API final, không bật `--enable-preview`.
- Với JDK 27 GA: API vẫn là preview thứ bảy và cần bật `--enable-preview` khi biên dịch lẫn chạy. Chỉ dùng khi dự án chủ động chấp nhận phụ thuộc preview.
- Khi học hoặc bảo trì mã cũ, tránh sao chép API từ các vòng preview trước: các lớp scope chuyên biệt `ShutdownOnFailure`/`ShutdownOnSuccess` thuộc thiết kế cũ; `FailedException` của preview JDK 25/26 đã được thay bằng `ExecutionException` từ JDK 27. Hướng dẫn dưới đây dùng hợp đồng API final của JDK 28.

## 1. Ba vai trò: scope, subtask và joiner

`StructuredTaskScope<T, R, R_X extends Throwable>` có ba tham số kiểu:

- `T`: kiểu kết quả chung mà các subtask có thể trả về. Mỗi lần `fork()` vẫn có thể suy ra kiểu cụ thể `U extends T`, nên một scope có thể giữ các handle khác kiểu như `Subtask<User>` và `Subtask<List<Order>>`.
- `R`: kiểu kết quả mà `join()` trả về theo chính sách của joiner.
- `R_X`: kiểu exception mà `join()` có thể ném theo chính sách đó.

`Subtask<T>` là handle cho một công việc đã fork. Nó cho phép đọc trạng thái, kết quả hoặc exception sau khi scope owner đã `join()`. `Joiner<T, R, R_X>` định nghĩa điều kiện hoàn tất, cách tổng hợp kết quả và khi nào cần hủy các subtask còn lại.

Scope được tạo bằng các phương thức `StructuredTaskScope.open(...)` và nên được quản lý bằng `try`-with-resources. Thread gọi `open()` là *owner*: chỉ owner được gọi `fork()`, `join()` và `close()` trên scope đó. Mỗi `fork(Callable)` mặc định tạo một virtual thread để thực hiện công việc; có thể cấu hình `ThreadFactory` nếu cần chính sách tạo thread riêng.

## 2. Trình tự chuẩn: mở scope, fork, join, đọc kết quả

Ví dụ dưới đây lấy thông tin người dùng và danh sách đơn hàng từ hai dịch vụ độc lập. Hai lời gọi có thể chạy đồng thời, sau đó tác vụ cha ghép kết quả thành một đối tượng:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

record User(String id, String name) { }
record Order(String id) { }
record Dashboard(User user, List<Order> orders) { }

Dashboard loadDashboard(String userId)
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open()) {
        Subtask<User> userTask = scope.fork(
                () -> userService.findById(userId));

        Subtask<List<Order>> ordersTask = scope.fork(
                () -> orderService.findByUserId(userId));

        // Chờ theo chính sách mặc định: tất cả thành công hoặc có lỗi.
        scope.join();

        // Chỉ đọc kết quả sau khi join() hoàn tất thành công.
        return new Dashboard(userTask.get(), ordersTask.get());
    }
}
```

`userService` và `orderService` là các dependency của ứng dụng. Điểm quan trọng của ví dụ là thứ tự thao tác:

1. `open()` tạo scope và xác định thread hiện tại là owner.
2. Mỗi `fork()` khởi chạy một subtask và trả về một handle có kiểu kết quả tương ứng.
3. `join()` chờ các subtask theo chính sách joiner.
4. Khi `join()` trả về bình thường, owner dùng `get()` để đọc kết quả của các subtask thành công.
5. Khi thoát khối `try`, `close()` bảo đảm các thread thuộc scope đã kết thúc.

Không gọi `get()` ngay sau `fork()` để chờ riêng từng task. `Subtask.get()` không phải thao tác chờ; nó chỉ đọc kết quả đã hoàn tất và sẽ ném `IllegalStateException` nếu subtask chưa hoàn tất hoặc không thành công. `join()` là điểm đồng bộ của cả nhóm.

## 3. Hợp đồng mặc định của `open()` và `join()`

`StructuredTaskScope.open()` không tham số dùng chính sách mặc định tương đương `Joiner.awaitAllSuccessfulOrThrow()`:

- Nếu tất cả subtask thành công, `join()` trả về `null`.
- Nếu một subtask thất bại, scope bị hủy, các subtask chưa hoàn tất bị interrupt và `join()` ném `ExecutionException` với exception của một subtask thất bại làm `cause`.
- Nếu thread owner bị interrupt trong lúc chờ, `join()` ném `InterruptedException`.

Vì `join()` mặc định trả về `null`, các handle trả về từ `fork()` là nơi đọc kết quả. Đây là lý do ví dụ ở phần trước giữ lại `userTask` và `ordersTask`.

Khi xử lý lỗi, hãy xem `ExecutionException.getCause()` để biết nguyên nhân từ subtask. Nếu phương thức có thể truyền exception lên caller, khai báo `throws ExecutionException, InterruptedException`. Nếu bắt `InterruptedException` để xử lý tại chỗ, thường cần khôi phục interrupt status bằng `Thread.currentThread().interrupt()` trước khi kết thúc hoặc chuyển lỗi.

Nếu nhiều subtask thất bại gần như cùng lúc, không nên phụ thuộc vào việc một subtask cụ thể luôn là nguyên nhân được chọn. Hãy xử lý `cause` như nguyên nhân đại diện do chính sách joiner trả về.

## 4. Đọc kết quả đúng theo trạng thái `Subtask`

Sau khi owner đã join, `Subtask.state()` cho biết kết quả của từng công việc:

| Trạng thái | Ý nghĩa | API được phép dùng |
| --- | --- | --- |
| `SUCCESS` | Subtask hoàn tất thành công | `get()` để lấy kết quả |
| `FAILED` | Subtask ném exception/error hoặc không tạo được thread | `exception()` để lấy nguyên nhân |
| `UNAVAILABLE` | Không có kết quả/exception khả dụng; có thể chưa chạy, còn chạy hoặc hoàn tất sau khi scope bị hủy | Không gọi `get()` hoặc `exception()` |

Ví dụ kiểm tra trạng thái trước khi đọc:

```java
void reportUserTask(Subtask<User> userTask) {
    // Caller phải gọi scope.join() trước khi gọi phương thức này.
    switch (userTask.state()) {
        case SUCCESS -> System.out.println(userTask.get());
        case FAILED -> System.err.println(userTask.exception());
        case UNAVAILABLE -> System.err.println("User task không có kết quả");
    }
}
```

Với chính sách mặc định `open()`, khi `join()` trả về bình thường thì tất cả subtask đã thành công, vì vậy có thể gọi `get()` trực tiếp. Nếu `join()` ném exception do một subtask thất bại, luồng xử lý sau câu lệnh `join()` không tiếp tục như một nhánh thành công. Nếu cần thu thập cả trạng thái thành công, thất bại và chưa khả dụng, hãy chọn một `Joiner` có hợp đồng trả về danh sách các handle, chẳng hạn `Joiner.allUntil(...)`, rồi kiểm tra `state()` trước khi đọc từng handle.

Không gọi `get()` trên subtask `FAILED` hoặc `UNAVAILABLE`; cũng không gọi `exception()` trên subtask `SUCCESS`. Các trường hợp đọc sai trạng thái đều có thể dẫn đến `IllegalStateException`.

## 5. Chọn joiner theo loại kết quả cần đọc

Joiner quyết định `join()` trả về gì. Ba chính sách dựng sẵn thường đủ cho các trường hợp phổ biến:

| Joiner | Hành vi | Hợp đồng của `join()` | Khi phù hợp |
| --- | --- | --- | --- |
| `awaitAllSuccessfulOrThrow()` | Chờ mọi subtask thành công; hủy khi có lỗi | Trả `null`, hoặc ném `ExecutionException` | Các subtask khác kiểu và cần đọc qua từng handle |
| `allSuccessfulOrThrow()` | Chờ mọi subtask thành công; hủy khi có lỗi | Trả `List<T>` theo thứ tự fork, hoặc ném `ExecutionException` | Các subtask cùng kiểu kết quả |
| `anySuccessfulOrThrow()` | Kết thúc khi có một subtask thành công; hủy phần còn lại | Trả kết quả thành công, hoặc ném `ExecutionException` nếu tất cả thất bại | Thử nhiều nguồn/endpoint và chấp nhận kết quả đầu tiên thành công |

### Các subtask cùng kiểu: lấy danh sách trực tiếp từ `join()`

Khi tất cả công việc trả cùng một kiểu, `allSuccessfulOrThrow()` giúp bỏ việc lưu từng `Subtask`:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

List<String> fetchAll(List<Callable<String>> tasks)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow())) {
        for (Callable<String> task : tasks) {
            scope.fork(task);
        }
        return scope.join();
    }
}
```

Danh sách kết quả có thứ tự tương ứng với thứ tự gọi `fork()`, không phải thứ tự subtask hoàn tất. Trong mã ứng dụng, hãy cân nhắc tách phần tạo `Callable` và phần chạy scope thành một phương thức riêng để không làm pipeline Stream khó đọc.

### Các subtask cùng kiểu: lấy kết quả đầu tiên thành công

Khi có nhiều nguồn thay thế và chỉ cần một kết quả hợp lệ, dùng `anySuccessfulOrThrow()`:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

String fetchFromReplicas(List<Replica> replicas)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>anySuccessfulOrThrow())) {
        for (Replica replica : replicas) {
            scope.fork(replica::fetch);
        }
        return scope.join();
    }
}
```

Joiner hủy scope sau khi một subtask thành công. Các subtask còn lại nhận interrupt; việc hủy không thể rollback một yêu cầu đã gửi tới hệ thống bên ngoài. Nếu mọi replica đều thất bại, `join()` ném `ExecutionException`.

## 6. Đọc từng lỗi khi cần giữ cả kết quả thành công và thất bại

Chính sách fail-fast mặc định dừng scope khi có subtask thất bại. Nếu nghiệp vụ cần đợi mọi subtask hoàn tất rồi tự phân loại từng kết quả, dùng `Joiner.allUntil(_ -> false)` để không tự hủy scope khi một subtask hoàn tất. `join()` trả về danh sách handle theo thứ tự fork; sau đó đọc trạng thái từng handle:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

void runBatchAndReport() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allUntil(subtask -> false),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {
        scope.fork(() -> fetch("A"));
        scope.fork(() -> fetch("B"));
        scope.fork(() -> fetch("C"));

        List<Subtask<String>> outcomes = scope.join();
        for (Subtask<String> outcome : outcomes) {
            switch (outcome.state()) {
                case SUCCESS -> consume(outcome.get());
                case FAILED -> logFailure(outcome.exception());
                case UNAVAILABLE -> logUnavailable();
            }
        }
    }
}
```

Với predicate luôn trả `false`, joiner không yêu cầu hủy khi subtask hoàn tất. Ví dụ đặt timeout hai giây; nếu hết hạn trước khi mọi subtask xong, `join()` vẫn trả danh sách handle và những subtask chưa có outcome sẽ ở trạng thái `UNAVAILABLE`. Cách này hữu ích cho batch độc lập cần báo cáo lỗi theo từng mục, nhưng không phù hợp nếu một lỗi phải dừng toàn bộ công việc ngay lập tức.

## 7. Những quy tắc cấu trúc không được bỏ qua

- Chỉ thread owner được gọi `fork()`, `join()` và `close()`; không chuyển scope sang thread khác để điều khiển.
- Gọi tất cả `fork()` trước `join()`. Không fork thêm sau khi đã join.
- Sau khi fork, phải gọi `join()` để lấy outcome trước khi rời scope. Dùng `try`-with-resources để luôn đóng scope.
- `close()` chờ các thread con kết thúc, kể cả khi `join()` ném lỗi. Subtask phải phản hồi interrupt; nếu bỏ qua interrupt hoặc mắc trong thao tác không thể ngắt, việc đóng scope có thể chờ rất lâu.
- Không chia sẻ mutable state giữa các subtask nếu không có đồng bộ phù hợp. Ưu tiên trả kết quả riêng từ từng `Callable`, sau đó tổng hợp ở owner sau `join()`.
- Các binding `ScopedValue` hiện có tại thời điểm mở scope được kế thừa bởi thread chạy subtask. Nếu chia sẻ object qua binding, object nên immutable hoặc mọi truy cập phải được đồng bộ.

## 8. Cấu hình timeout và xử lý exception

Có thể cấu hình scope bằng overload `open(UnaryOperator<Configuration>)`, ví dụ đặt tên scope để quan sát hoặc giới hạn thời gian chờ:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

Dashboard loadDashboardWithTimeout(String userId)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withName("load-dashboard")
                            .withTimeout(Duration.ofSeconds(2)))) {
        var user = scope.fork(() -> userService.findById(userId));
        var orders = scope.fork(() -> orderService.findByUserId(userId));
        scope.join();
        return new Dashboard(user.get(), orders.get());
    }
}
```

Timeout bắt đầu khi scope được mở. Khi hết hạn trước hoặc trong lúc `join()`, scope bị hủy và các subtask chưa hoàn tất bị interrupt; joiner quyết định kết quả hoặc exception trả về. Với các joiner dựng sẵn có hậu tố `OrThrow`, timeout thường được biểu diễn qua `ExecutionException` có `CancelledByTimeoutException` làm cause. Không coi timeout là bảo đảm rằng thao tác từ xa đã được thu hồi; dịch vụ bên ngoài có thể vẫn đang xử lý request.

## 9. Biên dịch theo JDK đang dùng

JDK 28 Early Access đã tích hợp JEP 543 và dùng API final. Với bản JDK 28 có JEP 543, biên dịch và chạy mà không cần preview flags:

```bash
javac -d out StructuredConcurrencyExample.java
java -cp out StructuredConcurrencyExample
```

JDK 27 GA vẫn cung cấp API dưới dạng preview thứ bảy (JEP 533). Nếu cần tái hiện hoặc bảo trì mã trên JDK 27, phải bật preview ở cả compiler và runtime:

```bash
javac --enable-preview --release 27 -d out StructuredConcurrencyExample.java
java --enable-preview -cp out StructuredConcurrencyExample
```

Không trộn class file được biên dịch với preview của JDK 27 với giả định rằng runtime khác sẽ hỗ trợ cùng preview. Khi chuyển sang JDK 28 final, biên dịch lại bằng JDK 28 và bỏ cờ preview.

## Tài liệu tham khảo

- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543): hoàn tất Structured Concurrency trong JDK 28.
- [StructuredTaskScope — Java SE 28 API (JDK 28 Early Access)](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html): hợp đồng `open`, `fork`, `join`, `close`, joiner và cấu hình scope.
- [StructuredTaskScope.Subtask — Java SE 28 API (JDK 28 Early Access)](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): cách đọc `state`, `get` và `exception`.
- [StructuredTaskScope.Joiner — Java SE 28 API (JDK 28 Early Access)](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): chính sách `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `awaitAllSuccessfulOrThrow` và `allUntil`.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): phiên bản preview cuối cùng trong JDK 27, có API tương thích với bản final.
- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480): trạng thái preview của tính năng trong Java 23.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): lịch GA dự kiến của JDK 28.
