# Bài toán tác vụ con tồn tại lâu hơn công việc cha

> Cập nhật ngày 29-11-2026. Structured Concurrency được hoàn tất theo JEP 543 trong JDK 28. JDK 28 hiện ở giai đoạn Early Access; API đã ổn định trong bản này. Trên JDK 27, `StructuredTaskScope` vẫn là preview lần thứ bảy và cần bật preview khi biên dịch lẫn chạy.

Một công việc cha thường tách thành nhiều tác vụ con để gọi dịch vụ, truy vấn dữ liệu hoặc xử lý các phần độc lập cùng lúc. Nếu công việc cha kết thúc trong khi một tác vụ con vẫn chạy, tác vụ đó có thể trở thành công việc mồ côi (*orphan task*): nó tiếp tục tiêu thụ tài nguyên dù kết quả không còn được người gọi cần đến.

Tình huống này thường xuất hiện khi chương trình khởi chạy thread, gửi tác vụ vào executor hoặc tạo `CompletableFuture` rồi trả về mà không chờ, hủy hay chuyển quyền sở hữu tác vụ cho một thành phần khác. Structured Concurrency giải quyết trường hợp các tác vụ con thực sự thuộc về cùng một yêu cầu: vòng đời của chúng được giới hạn trong một scope, và công việc cha không thể rời scope khi các luồng con vẫn còn chạy.

## 1. Vì sao tác vụ con có thể sống lâu hơn công việc cha?

Hãy xét một handler cần trả về hồ sơ người dùng. Trong lúc xử lý, nó gửi thêm một tác vụ cập nhật cache vào executor dùng chung:

```java
import java.util.concurrent.ExecutorService;

class ProfileService {
    private final ExecutorService executor;

    ProfileService(ExecutorService executor) {
        this.executor = executor;
    }

    Profile loadProfile(String userId) {
        executor.submit(() -> refreshCache(userId));
        return readProfile(userId);
    }

    private void refreshCache(String userId) {
        // Có thể mất nhiều thời gian để đọc và ghi cache
    }

    private Profile readProfile(String userId) {
        return new Profile(userId);
    }
}

record Profile(String userId) {}
```

`loadProfile` có thể trả về ngay sau `readProfile`, trong khi `refreshCache` vẫn chạy. Executor được quản lý bên ngoài `ProfileService`, nên việc phương thức cha kết thúc không làm executor tự hủy tác vụ đã gửi. Đây có thể là hành vi có chủ ý nếu cập nhật cache là công việc nền độc lập. Nhưng nếu `refreshCache` là một phần của yêu cầu hiện tại, vòng đời của nó đang tách khỏi vòng đời yêu cầu.

Một biến thể phổ biến khác là tạo thread trực tiếp:

```java
record Request(String id) {}

class UnstructuredHandler {
    void handleRequest(Request request) {
        Thread.ofVirtual().start(() -> writeAuditRecord(request));
        sendResponse(request);
    }

    private void writeAuditRecord(Request request) {
        // Ghi audit có thể tiếp tục sau khi handleRequest trả về
    }

    private void sendResponse(Request request) {
        // Gửi response cho caller
    }
}
```

Thread ảo nhẹ hơn platform thread, nhưng điều đó không tự ràng buộc vòng đời của thread vào `handleRequest`. Phương thức có thể trả response trong khi `writeAuditRecord` còn tiếp tục chạy.

## 2. Hậu quả của tác vụ mồ côi

Khi tác vụ con tồn tại sau công việc cha, chương trình có thể gặp các vấn đề sau:

- **Tốn tài nguyên:** tác vụ vẫn giữ thread, socket, connection, buffer hoặc bộ nhớ sau khi kết quả của nó không còn được dùng.
- **Ghi dữ liệu sai thời điểm:** tác vụ nền có thể cập nhật cache hoặc ghi dữ liệu sau khi yêu cầu đã thất bại, bị hủy hoặc đã trả kết quả khác.
- **Lỗi khó quan sát:** nếu `Future` bị bỏ quên, ngoại lệ của tác vụ có thể không được đọc; log và trace cũng khó liên kết lỗi với yêu cầu ban đầu.
- **Thiếu ngữ cảnh:** tác vụ có thể chạy sau khi request context, security context hoặc scoped value của công việc cha đã hết phạm vi.
- **Khó hủy đồng bộ:** người gọi cần tự giữ handle của mọi `Future`, theo dõi trạng thái và quyết định khi nào phải gọi `cancel(true)`.

Vấn đề cốt lõi là quyền sở hữu tác vụ không rõ ràng. Nếu tác vụ là một phần của công việc cha, công việc cha phải chịu trách nhiệm chờ kết quả hoặc hủy tác vụ trước khi kết thúc. Nếu tác vụ là công việc nền độc lập, cần chuyển quyền sở hữu cho một thành phần sống lâu hơn, chẳng hạn dịch vụ quản lý executor hoặc hàng đợi công việc.

## 3. Ràng buộc vòng đời bằng Structured Concurrency

Structured Concurrency tổ chức tác vụ con trong một `StructuredTaskScope`. Luồng mở scope là *owner*. Owner gọi `fork(...)` để tạo tác vụ con, gọi `join()` để nhận kết quả của nhóm tác vụ, rồi đóng scope. Cách dùng phổ biến là đặt scope trong `try-with-resources`:

```text
request handler (owner)
    |
    +-- open StructuredTaskScope
    |       |
    |       +-- fork: fetch user
    |       |
    |       +-- fork: fetch orders
    |       |
    |       +-- join: chờ kết quả / xử lý lỗi
    |       |
    |       +-- close: bảo đảm các luồng con đã kết thúc
    |
    +-- trả kết quả cho caller
```

Điểm quan trọng là `close()` không cho luồng owner đi tiếp ra ngoài scope khi các thread thực thi tác vụ con còn chạy. Nếu scope chưa có kết quả hoàn tất, `close()` hủy scope, ngắt các tác vụ chưa kết thúc rồi chờ tất cả thread đó kết thúc. Nhờ vậy tác vụ con không tiếp tục tồn tại sau ranh giới vòng đời của scope.

## 4. Ví dụ: hai tác vụ con thuộc cùng một yêu cầu

Giả sử trang tổng quan cần thông tin người dùng và danh sách đơn hàng. Hai lời gọi độc lập có thể chạy đồng thời, nhưng cả hai đều là thành phần của một lần tải trang:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id, String name) {}
record Order(String id) {}
record Dashboard(User user, List<Order> orders) {}

class DashboardService {
    Dashboard load(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> fetchUser(userId));
            var orders = scope.fork(() -> fetchOrders(userId));

            // Chờ cả hai tác vụ thành công hoặc xử lý lỗi của một tác vụ
            scope.join();

            return new Dashboard(user.get(), orders.get());
        }
    }

    private User fetchUser(String userId) {
        return new User(userId, "Duke");
    }

    private List<Order> fetchOrders(String userId) {
        return List.of(new Order("order-101"), new Order("order-102"));
    }
}
```

Trên JDK 28, `StructuredTaskScope.open()` dùng chính sách mặc định: `join()` chờ tất cả tác vụ thành công hoặc một tác vụ thất bại. Nếu tất cả thành công, owner đọc kết quả bằng `Subtask.get()` và tạo `Dashboard`. Nếu một tác vụ thất bại, scope hủy các tác vụ còn lại và `join()` ném `ExecutionException` với lỗi của tác vụ thất bại làm `cause`.

`try-with-resources` gọi `close()` trong mọi đường thoát khỏi khối lệnh, kể cả khi `join()` ném ngoại lệ. Owner chỉ tiếp tục ra ngoài scope sau khi các thread con đã kết thúc. Như vậy `load(...)` không thể trả một `Dashboard` trong khi hai tác vụ con của lần tải trang vẫn âm thầm chạy ở phía sau.

## 5. Điều gì xảy ra khi công việc cha kết thúc sớm?

Không phải mọi đường thực thi đều đi đến `join()` bình thường. Owner có thể bị ngắt, một phép tính trong khối `try` có thể ném ngoại lệ, hoặc chương trình có thể rời khối trước khi các tác vụ hoàn tất. `try-with-resources` vẫn gọi `close()`.

`close()` xử lý trường hợp này theo các bước:

1. Nếu `join()` chưa hoàn tất với một outcome, scope được hủy.
2. Các thread đang chạy tác vụ con chưa hoàn tất nhận tín hiệu interrupt.
3. Owner chờ cho đến khi tất cả thread thực thi tác vụ con kết thúc.
4. Sau đó owner mới hoàn tất việc đóng scope và đi tiếp ra ngoài khối tài nguyên.

Có một quy tắc sử dụng cần nhớ: sau khi đã `fork()` tác vụ, owner phải thử gọi `join()` để nhận outcome. Nếu đóng scope sau khi fork mà chưa từng thử `join()`, `close()` vẫn đóng scope và chờ các thread con, sau đó ném `IllegalStateException` để báo lỗi cấu trúc sử dụng.

Nếu owner bị interrupt trong lúc `join()`, `join()` ném `InterruptedException`. Khi `try-with-resources` đóng scope, `close()` sẽ hủy và chờ các tác vụ con. Nếu chính owner bị interrupt trong lúc `close()` đang chờ, `close()` tiếp tục chờ cho đến khi các thread con kết thúc rồi đặt lại trạng thái interrupted của owner.

## 6. Hủy tác vụ là hợp tác

Structured Concurrency không cưỡng bức dừng một thread. Khi scope bị hủy, các thread đang chạy tác vụ chưa hoàn tất nhận tín hiệu interrupt. Tác vụ con phải phản hồi tín hiệu đó bằng cách thoát khỏi vòng lặp, dừng I/O có thể ngắt hoặc giải phóng tài nguyên.

Ví dụ một tác vụ có vòng lặp cần kiểm tra trạng thái interrupt:

```java
class InterruptibleWorker {
    static void performWork() throws InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }

        throw new InterruptedException("Task cancelled");
    }

    private static void doOneUnitOfWork() {
        // Thực hiện một phần công việc hữu hạn
    }
}
```

Nếu một API ném `InterruptedException`, hãy để ngoại lệ truyền lên khi chữ ký cho phép, hoặc khôi phục cờ interrupt trước khi kết thúc:

```java
try {
    blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Một tác vụ bỏ qua interrupt hoặc bị mắc trong thao tác không thể ngắt có thể khiến `close()` chờ vô thời hạn. Vì vậy, mọi tác vụ được đưa vào scope cần có cách kết thúc khi bị hủy; với I/O, nên cấu hình timeout và dùng API có khả năng phản hồi interruption.

## 7. Chờ tất cả hay dừng khi đã đủ kết quả?

Chính sách mặc định phù hợp khi công việc cha cần mọi kết quả. Có những trường hợp owner chỉ cần một kết quả thành công đầu tiên, chẳng hạn gọi hai replica dự phòng. Khi đó có thể dùng `Joiner.anySuccessfulOrThrow()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

class ReplicaClient {
    String fetchFromAnyReplica() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(() -> fetchFromPrimary());
            scope.fork(() -> fetchFromReplica());

            return scope.join();
        }
    }

    private String fetchFromPrimary() {
        return "primary result";
    }

    private String fetchFromReplica() {
        return "replica result";
    }
}
```

Khi một tác vụ thành công, Joiner hủy các tác vụ còn lại vì owner đã có kết quả cần thiết. Nếu tất cả tác vụ đều thất bại, `join()` ném `ExecutionException`. `close()` vẫn chờ các thread bị interrupt kết thúc trước khi phương thức trả về.

Có thể đặt timeout khi công việc cha có ngân sách thời gian rõ ràng:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

class TimedRemoteCall {
    static void callWithTimeout() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                config -> config.withTimeout(Duration.ofSeconds(2)))) {
            scope.fork(() -> callRemoteService());
            scope.join();
        }
    }

    private static String callRemoteService() {
        return "response";
    }
}
```

Timeout bắt đầu tính từ lúc mở scope. Khi hết hạn trước hoặc trong lúc `join()` chờ, scope bị hủy và các tác vụ chưa hoàn tất bị interrupt. Với chính sách Joiner mặc định, `join()` ném `ExecutionException` có `StructuredTaskScope.CancelledByTimeoutException` làm nguyên nhân. Timeout chỉ phát tín hiệu hủy; nó không bảo đảm tác vụ không hợp tác sẽ dừng ngay lập tức.

## 8. Giữ ngữ cảnh và tài nguyên đúng vòng đời

Một lợi ích khác của việc giữ tác vụ trong scope là ngữ cảnh có thời hạn được kế thừa nhất quán. Khi scope được mở bên trong một binding của `ScopedValue`, các thread con được fork trong scope kế thừa binding đó. Owner không thể rời `close()` trong khi thread con vẫn chạy, nên binding không bị khôi phục về trạng thái trước đó khi tác vụ con còn sử dụng.

Giá trị chia sẻ qua `ScopedValue` nên là immutable hoặc mọi truy cập đến nó phải được đồng bộ hóa thích hợp. Không nên đưa mutable request context dùng chung vào nhiều thread mà không có quy tắc đồng bộ.

Tương tự, nếu tác vụ con sử dụng connection, file hoặc tài nguyên có thời hạn, hãy bảo đảm tài nguyên còn hiệu lực cho đến khi các tác vụ hoàn tất. Scope quản lý vòng đời thread; nó không tự động đóng mọi tài nguyên mà tác vụ đã mở. Tác vụ con vẫn phải dùng `try-with-resources` hoặc cơ chế quản lý tài nguyên tương ứng.

## 9. Khi nào tác vụ nền nên sống độc lập?

Không phải tác vụ nào cũng là con của request. Gửi email sau khi tạo đơn, xử lý video, lập chỉ mục hoặc tiêu thụ message queue có thể tiếp tục sau khi HTTP request đã trả response. Đây là công việc nền có vòng đời độc lập.

Trong trường hợp đó, hãy giao quyền sở hữu rõ ràng cho thành phần sống lâu hơn request, ví dụ:

- một dịch vụ quản lý `ExecutorService` và chịu trách nhiệm shutdown khi ứng dụng dừng;
- một hàng đợi bền vững để worker xử lý và retry sau khi request kết thúc;
- một scheduler hoặc workflow engine quản lý trạng thái, timeout và retry.

Không nên tạo một tác vụ nền độc lập rồi bỏ mất handle và cơ chế quan sát lỗi. Cần có chính sách ghi log, retry, timeout, giám sát và shutdown phù hợp với vòng đời của thành phần sở hữu nó.

Hãy dùng Structured Concurrency khi tác vụ con là một phần của cùng một công việc và kết quả của nó cần được hoàn tất, hủy hoặc thu nhận trước khi công việc cha kết thúc. Hãy dùng cơ chế background work khi tác vụ được giao cho một chủ sở hữu độc lập và có thể tiếp tục hợp lệ sau request.

## 10. Trạng thái theo phiên bản Java

| JDK | JEP | Trạng thái Structured Concurrency |
| --- | --- | --- |
| 19 | [JEP 428](https://openjdk.org/jeps/428) | Incubator lần 1 |
| 20 | [JEP 437](https://openjdk.org/jeps/437) | Incubator lần 2 |
| 21 | [JEP 453](https://openjdk.org/jeps/453) | Preview lần 1 |
| 22 | [JEP 462](https://openjdk.org/jeps/462) | Preview lần 2 |
| 23 | [JEP 480](https://openjdk.org/jeps/480) | Preview lần 3 |
| 24 | [JEP 499](https://openjdk.org/jeps/499) | Preview lần 4 |
| 25 | [JEP 505](https://openjdk.org/jeps/505) | Preview lần 5; API chuyển sang mô hình `open(...)` và `Joiner` |
| 26 | [JEP 525](https://openjdk.org/jeps/525) | Preview lần 6 |
| 27 | [JEP 533](https://openjdk.org/jeps/533) | Preview lần 7 |
| 28 | [JEP 543](https://openjdk.org/jeps/543) | API hoàn tất; không còn cần bật preview |

Tại ngày 29-11-2026, JDK 27 là bản phát hành GA với Structured Concurrency ở preview lần 7. JDK 28 đang ở Early Access và đã tích hợp JEP 543 để hoàn tất API mà không đổi hình dạng API so với preview lần 7. Bản Early Access phù hợp để kiểm tra và chuẩn bị nâng cấp; hãy chờ bản GA trước khi dùng JDK 28 làm nền tảng production.

Nếu phải thử API trên JDK 27, bật preview ở cả biên dịch và chạy:

```bash
javac --release 27 --enable-preview StructuredTaskScopeDemo.java
java --enable-preview StructuredTaskScopeDemo
```

Trên JDK 28 Early Access có JEP 543, Structured Concurrency đã là API ổn định nên không cần `--enable-preview` cho tính năng này. Không dùng lại các ví dụ preview cũ của Java 23 như `ShutdownOnFailure` hoặc `ShutdownOnSuccess`; API hiện hành dùng `StructuredTaskScope.open(...)` và `Joiner`.

## Tài liệu tham khảo

- [JEP 480 — Structured Concurrency (Third Preview), JDK 23](https://openjdk.org/jeps/480)
- [JEP 533 — Structured Concurrency (Seventh Preview), JDK 27](https://openjdk.org/jeps/533)
- [JEP 543 — Structured Concurrency, JDK 28](https://openjdk.org/jeps/543)
- [StructuredTaskScope — Java SE 28 Early Access API](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle Java 27 Core Libraries Guide — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [OpenJDK review: Implement JEP 543 and remove preview annotations](https://mail.openjdk.org/archives/list/core-libs-dev@openjdk.org/msg75715.html)
