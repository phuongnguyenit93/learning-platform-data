# Đóng scope và bảo đảm kết thúc các tác vụ con

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao tác vụ con không được tiếp tục chạy sau khi tác vụ cha rời khỏi scope.
- Phân biệt trách nhiệm của `join()` và `close()` trong `StructuredTaskScope`.
- Dùng try-with-resources để đóng scope trên cả đường chạy thành công và đường có exception.
- Hiểu cách `close()` hủy tác vụ chưa hoàn tất, gửi interrupt và chờ các thread con kết thúc.
- Viết tác vụ phản hồi interruption để quá trình đóng scope không bị treo.
- Nhận biết các quy tắc owner thread, thứ tự đóng scope lồng nhau và yêu cầu gọi `join()`.
- Chọn phương án ổn định bằng `ExecutorService` khi không thể dùng API preview.

## Trạng thái Structured Concurrency trong các bản JDK hiện hành

Structured Concurrency tổ chức các tác vụ đồng thời thành một đơn vị công việc có phạm vi rõ ràng. Một tác vụ cha mở scope, tạo các tác vụ con, chờ kết quả và đóng scope trước khi tiếp tục ra ngoài. Mục tiêu là bảo đảm các tác vụ con có vòng đời nằm trong vòng đời của tác vụ cha, nhờ đó giảm thread leak và đơn giản hóa việc hủy tác vụ khi có lỗi.

Structured Concurrency đã trải qua hai lần incubator trong JDK 19–20 và bảy lần preview từ JDK 21 đến JDK 27. JEP 543 hoàn tất API trong JDK 28, giữ nguyên hình dạng API của preview thứ bảy ở JDK 27.

Tại ngày 29-11-2026, cần phân biệt hai trạng thái:

| Bản JDK | Trạng thái | Cách sử dụng |
|---|---|---|
| JDK 27 — bản GA mới nhất | JEP 533, preview lần thứ bảy. | Phải bật preview khi biên dịch và chạy; không xem đây là API ổn định. |
| JDK 28 — Early Access | JEP 543 đã tích hợp API chính thức, không còn preview trong build EA hiện hành. | Có thể thử nghiệm và kiểm tra migration; JDK 28 chưa GA nên chưa dùng build EA làm nền tảng phát hành production. GA hiện được lên lịch vào tháng 3/2027. |
| JDK 28 — sau khi GA | API Structured Concurrency ổn định theo JEP 543. | Có thể dùng như API Java SE ổn định, không cần cờ preview. |

Ví dụ trong bài dùng API cuối cùng được tích hợp cho JDK 28: `StructuredTaskScope.open()`, `fork(...)`, `join()` và `close()`. API này có cùng hình dạng với JDK 27 preview thứ bảy. Nếu cần thử trên JDK 27 GA, phải bật preview:

```bash
javac --enable-preview --release 27 StructuredCloseDemo.java
java --enable-preview StructuredCloseDemo
```

Trên JDK 28 Early Access hoặc JDK 28 sau GA, API JEP 543 không cần `--enable-preview`; với JDK 28 GA, biên dịch theo release 28 như chương trình Java thông thường. Vì JDK 28 hiện vẫn là Early Access, hãy dùng build này để kiểm tra tương thích và xác nhận lại tài liệu của bản GA trước khi phát hành. Nếu hiện phải triển khai trên JDK 27 GA mà không chấp nhận preview, dùng phương án ổn định bằng `ExecutorService` ở cuối bài.

Với JDK 28 Early Access, có thể kiểm tra mã bằng:

```bash
javac --release 28 StructuredCloseDemo.java
java StructuredCloseDemo
```

## Vì sao cần đóng scope?

Giả sử một request cần gọi hai dịch vụ độc lập: một dịch vụ lấy thông tin người dùng và một dịch vụ lấy danh sách đơn hàng. Hai thao tác có thể chạy đồng thời. Nếu một thao tác thất bại hoặc request bị hủy, thao tác còn lại không nên tiếp tục chạy vô thời hạn trong khi request cha đã kết thúc.

`StructuredTaskScope` tạo một ranh giới vòng đời cho nhóm tác vụ. Các thread được tạo bởi `fork()` thuộc scope đó. Scope không được xem là đã đóng chỉ vì tác vụ cha đã có kết quả hoặc đã gặp exception; nó chỉ kết thúc sau khi các tác vụ con đã dừng.

```mermaid
flowchart TD
    A[Tác vụ cha mở scope] --> B[fork tác vụ con]
    B --> C[Tác vụ con chạy đồng thời]
    C --> D[join lấy kết quả hoặc lỗi]
    D --> E[close đóng scope]
    E --> F[Hết tác vụ con còn chạy]
    F --> G[Tác vụ cha tiếp tục ra ngoài scope]
```

Đặc tính quan trọng là tác vụ con không được phép sống lâu hơn scope cha. Nếu còn tác vụ đang chạy khi scope đóng, `close()` sẽ yêu cầu chúng dừng và chờ chúng kết thúc.

## Phân biệt `join()` và `close()`

Hai phương thức có trách nhiệm khác nhau:

| Phương thức | Trách nhiệm |
|---|---|
| `join()` | Chờ các tác vụ con đạt outcome theo chính sách của scope; trả kết quả hoặc ném exception. |
| `close()` | Đóng scope; nếu còn tác vụ chưa hoàn tất thì hủy scope, interrupt các thread đó và chờ tất cả kết thúc. |

Với `StructuredTaskScope.open()` mặc định, `join()` chờ tất cả tác vụ thành công hoặc dừng sớm khi một tác vụ thất bại. Nếu tất cả thành công, `join()` trả về `null`; nếu có tác vụ thất bại, nó ném `ExecutionException` với exception của một tác vụ thất bại làm cause và hủy các tác vụ còn lại. Khi nhiều tác vụ cùng thất bại, không nên dựa vào thứ tự cụ thể của exception được chọn.

`join()` không thay thế `close()`. Sau khi đã lấy outcome, scope vẫn cần được đóng. Ngược lại, `close()` không trả về kết quả của các tác vụ. Nó bảo đảm vòng đời kết thúc và dọn các tác vụ còn chạy.

## Dùng try-with-resources để đóng scope

`StructuredTaskScope` triển khai `AutoCloseable`, vì vậy nên mở scope trong try-with-resources. Java sẽ gọi `close()` khi rời khỏi block, kể cả khi block kết thúc bằng `return` hoặc exception.

Ví dụ hoàn chỉnh theo API cuối cùng trong JDK 28 Early Access; cùng hình dạng API này có trong JDK 27 preview thứ bảy:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class StructuredCloseDemo {
    record Dashboard(String user, List<String> orders) {}

    static String fetchUser() throws InterruptedException {
        Thread.sleep(200);
        return "Alice";
    }

    static List<String> fetchOrders() throws InterruptedException {
        Thread.sleep(300);
        return List.of("A-100", "A-101");
    }

    static Dashboard loadDashboard()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var userTask = scope.fork(() -> fetchUser());
            var ordersTask = scope.fork(() -> fetchOrders());

            scope.join();

            return new Dashboard(userTask.get(), ordersTask.get());
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        System.out.println(loadDashboard());
    }
}
```

Hai lời gọi `fork()` bắt đầu hai tác vụ con. `join()` chờ outcome. Khi cả hai thành công, chương trình đọc kết quả bằng `Subtask.get()`. Khi rời block, try-with-resources gọi `close()`; nếu các tác vụ đã hoàn tất thì không còn công việc cần chờ.

Ví dụ dùng API cuối cùng của JDK 28 và tương thích với JDK 27 preview thứ bảy; không dùng các lớp hoặc factory cũ của các vòng preview trước. `StructuredTaskScope.open()` mặc định tạo virtual thread cho mỗi tác vụ con.

## `close()` làm gì khi còn tác vụ đang chạy?

Theo hợp đồng API cuối cùng trong JDK 28, `close()` thực hiện theo thứ tự:

1. Nếu `join()` chưa hoàn tất với một outcome, `close()` hủy scope nếu scope chưa bị hủy.
2. Việc hủy scope gửi interrupt đến các thread đang thực thi tác vụ con chưa hoàn tất và ngăn tác vụ mới bắt đầu trong scope.
3. `close()` chờ tất cả thread được tạo trong scope kết thúc.
4. Chỉ sau khi các thread đó kết thúc, lời gọi `close()` mới hoàn tất và tác vụ cha mới tiếp tục ra ngoài block.

Nếu `join()` đã hoàn tất với outcome, `close()` không cần khởi tạo hủy lần nữa; nó vẫn bảo đảm các thread của scope đã kết thúc trước khi trả về. Ở JDK 27 preview thứ bảy, đặc tả `close()` mô tả việc hủy scope trước khi chờ nếu scope chưa bị hủy. Điểm tinh chỉnh của JDK 28 là chỉ khởi tạo hủy khi `join()` chưa hoàn tất với outcome. Trong cả hai bản, ranh giới quan trọng vẫn là không có tác vụ con tiếp tục chạy sau khi `close()` hoàn tất.

Nếu thread cha bị interrupt trong lúc `close()` đang chờ, `close()` vẫn tiếp tục chờ cho đến khi các thread con kết thúc; trước khi trả về, nó đặt lại interrupted status của thread cha.

Đây là bảo đảm về vòng đời, không phải cơ chế cưỡng bức giết thread. Java gửi tín hiệu interrupt; tác vụ con phải hợp tác và kết thúc. Nếu tác vụ bỏ qua interrupt hoặc chờ mãi trong một thao tác không thể interrupt, `close()` có thể chờ vô thời hạn.

## Viết tác vụ con phản hồi interruption

Tác vụ con nên dùng các API interruptible khi phù hợp, truyền tiếp `InterruptedException` hoặc dọn dẹp rồi ném lại exception. Không nên bắt exception và bỏ qua nó.

```java
static String fetchRemoteData() throws InterruptedException {
    try {
        while (true) {
            checkAndReadNextChunk();
            if (allDataReceived()) {
                return "complete";
            }
        }
    } catch (InterruptedException ex) {
        releaseRequestResources();
        throw ex;
    }
}
```

Trong ví dụ, `checkAndReadNextChunk()` đại diện cho thao tác I/O có khả năng ném `InterruptedException`; các hàm nghiệp vụ còn lại được cung cấp bởi ứng dụng. Khi scope gửi interrupt, tác vụ rời vòng xử lý, giải phóng tài nguyên và truyền exception để thread kết thúc.

Nếu dùng vòng lặp CPU-bound không có thao tác interruptible, hãy kiểm tra cờ interrupt định kỳ:

```java
static void calculate() throws InterruptedException {
    while (hasMoreWork()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }

        calculateNextPart();
    }
}
```

Tránh viết `catch (InterruptedException ignored) {}` rồi tiếp tục làm việc. Cách đó ngăn scope đóng nhanh và có thể làm request cha bị treo tại `close()`.

## Khi một tác vụ con thất bại

Với scope mặc định, nếu một tác vụ con thất bại, `join()` ném `ExecutionException` và scope hủy các tác vụ con còn lại. Tuy vậy, exception từ `join()` không làm `close()` bỏ qua bước chờ.

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> fetchUser());
    scope.fork(() -> fetchOrders());

    scope.join();
} catch (ExecutionException ex) {
    System.err.println("Một tác vụ con thất bại: " + ex.getCause());
}
```

Khi `join()` ném `ExecutionException`, Java rời block và gọi `close()`. Scope đã được hủy theo chính sách mặc định; `close()` vẫn đợi các thread còn lại kết thúc trước khi chương trình đi vào `catch` bên ngoài. Vì vậy, `catch` không chạy trong lúc các tác vụ con của scope vẫn còn hoạt động.

Nếu một tác vụ con không phản hồi interrupt, `catch` có thể bị trì hoãn vì `close()` chưa thể hoàn tất. Hãy thiết kế tác vụ con có điểm dừng rõ ràng và timeout ở tầng I/O phù hợp với yêu cầu hệ thống.

## Điều gì xảy ra khi tác vụ cha gặp lỗi trước `join()`?

Sau khi đã gọi `fork()`, owner phải thử gọi `join()` để lấy outcome. Cả API JDK 27 preview thứ bảy và API cuối cùng của JDK 28 đều quy định `close()` sẽ ném `IllegalStateException` sau khi đóng scope nếu owner đã fork tác vụ nhưng không gọi `join()`.

Điều này có nghĩa là try-with-resources vẫn thực hiện đóng scope và chờ các thread con, nhưng việc bỏ qua `join()` là vi phạm giao thức sử dụng. Nếu thân try cũng ném exception, exception phát sinh từ `close()` được Java ghi nhận là suppressed theo quy tắc try-with-resources; exception ban đầu vẫn là exception chính.

Hãy tổ chức luồng điều khiển sao cho sau giai đoạn fork luôn có một lần thử `join()`. Nếu `join()` bị interrupt, exception đó báo rằng lần chờ bị ngắt; khi try-with-resources đóng scope, `close()` sẽ hủy và chờ các tác vụ còn lại.

## Quy tắc owner thread và thứ tự đóng scope lồng nhau

`fork()`, `join()` và `close()` chỉ được gọi bởi owner thread — thread đã mở scope. Tác vụ con không được tự đóng scope cha. Ngoài ra:

- Không gọi `fork()` sau khi owner đã gọi `join()`.
- `join()` chỉ được gọi một lần để lấy outcome, trừ khi lần gọi trước ném `InterruptedException`.
- Dùng try-with-resources cho mỗi scope để bảo đảm scope lồng nhau đóng theo thứ tự ngược với thứ tự mở.
- Nếu cố đóng scope ngoài trước khi scope lồng bên trong đã đóng, runtime sẽ đóng các scope lồng theo thứ tự ngược rồi ném `StructureViolationException` để báo vi phạm cấu trúc. Quy tắc này có trong JDK 27 preview và API cuối cùng của JDK 28.

Ví dụ cấu trúc lồng nhau đúng:

```java
try (var outer = StructuredTaskScope.open()) {
    var child = outer.fork(() -> {
        try (var inner = StructuredTaskScope.open()) {
            var detail = inner.fork(() -> fetchDetail());
            inner.join();
            return detail.get();
        }
    });

    outer.join();
    System.out.println(child.get());
}
```

Scope `inner` được đóng trong thread thực thi tác vụ con trước khi tác vụ con kết thúc. Sau đó owner của `outer` join và đóng scope ngoài. Mỗi scope được đóng bởi đúng owner thread của nó.

## Tương tác với Scoped Values

JDK 27 preview và API cuối cùng trong JDK 28 cho phép các binding `ScopedValue` hiện hành được scope chụp lại khi mở. Các tác vụ con được fork sẽ kế thừa các binding đó. Vì `close()` không cho tác vụ cha tiếp tục cho đến khi tất cả tác vụ con kết thúc, binding ở tác vụ cha không bị khôi phục trước khi tác vụ con ngừng sử dụng nó.

Để giữ cấu trúc đúng, hãy bind `ScopedValue` trước khi mở `StructuredTaskScope`, sau đó mới fork các tác vụ. Nếu mở scope trước rồi mới thay đổi binding và fork trong binding mới, JDK 27 preview hoặc JDK 28 có thể ném `StructureViolationException` vì binding lúc fork không khớp binding đã chụp khi mở scope.

Lưu ý: cơ chế này là một phần của StructuredTaskScope preview ở JDK 27. Giá trị được chia sẻ giữa các thread nên bất biến hoặc mọi truy cập mutable phải được đồng bộ hóa phù hợp.

## Phương án ổn định khi đang triển khai trên JDK 27

Khi hệ thống phải chạy trên JDK 27 GA và không chấp nhận preview, `ExecutorService` là lựa chọn ổn định. API này triển khai `AutoCloseable` từ JDK 19. Có thể dùng try-with-resources để bảo đảm executor ngừng nhận tác vụ mới và chờ các tác vụ đã submit kết thúc:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

static Dashboard loadDashboardWithExecutor()
        throws InterruptedException, ExecutionException {
    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        var user = executor.submit(() -> fetchUser());
        var orders = executor.submit(() -> fetchOrders());

        return new Dashboard(user.get(), orders.get());
    }
}
```

`ExecutorService.close()` thực hiện orderly shutdown và chờ các tác vụ đã submit hoàn tất. Đây là API ổn định, không cần bật preview. Tuy nhiên, `ExecutorService` không cung cấp đầy đủ chính sách structured cancellation và outcome qua `join()` như `StructuredTaskScope`; khi một tác vụ lỗi, ứng dụng phải tự quyết định có hủy các `Future` còn lại hay không. Khi JDK 28 GA, ưu tiên API `StructuredTaskScope` ổn định nếu bài toán cần ràng buộc quan hệ cha-con, chính sách join và hủy tác vụ theo scope.

| Nhu cầu | Cách phù hợp |
|---|---|
| Chạy JDK 27 GA và chỉ dùng API ổn định | `ExecutorService` trong try-with-resources. |
| Thử nghiệm Structured Concurrency trên JDK 27 GA | `StructuredTaskScope` với `--enable-preview` cho cả compile và runtime. |
| Thử nghiệm API đã final hóa trên JDK 28 Early Access | `StructuredTaskScope` không cần preview flag; chỉ dùng để đánh giá trước GA. |
| Phát hành trên JDK 28 GA trở đi | `StructuredTaskScope` là API ổn định theo JEP 543. |

Không gọi `ExecutorService` là bản thay thế hoàn toàn cho Structured Concurrency. Nó cung cấp vòng đời executor và cơ chế quản lý tác vụ; cấu trúc quan hệ cha-con, quy tắc join và chính sách hủy vẫn cần ứng dụng tự tổ chức.

## Lỗi thường gặp

- **Chỉ gọi `join()` rồi quên đóng scope:** `join()` lấy outcome; try-with-resources gọi `close()` để kết thúc vòng đời scope.
- **Nghĩ `close()` chỉ giải phóng một object:** nó hủy tác vụ chưa xong, gửi interrupt và chờ tất cả thread con kết thúc.
- **Bắt rồi bỏ qua `InterruptedException` trong tác vụ con:** task có thể không kết thúc, khiến `close()` chờ vô thời hạn.
- **Cho rằng `close()` ép dừng thread ngay lập tức:** interrupt là yêu cầu hợp tác, không phải cưỡng bức dừng thread.
- **Fork rồi rời block mà chưa gọi `join()`:** scope vẫn được đóng nhưng `close()` ném `IllegalStateException` sau khi đóng.
- **Gọi `fork`, `join` hoặc `close` từ thread khác:** các thao tác này chỉ dành cho owner thread.
- **Đóng scope ngoài khi scope trong chưa đóng:** thứ tự đóng bị vi phạm và có thể phát sinh `StructureViolationException`.
- **Dùng API từ preview cũ:** dùng đúng `open/fork/join/close` của JDK 27 preview thứ bảy hoặc JDK 28 final; không sao chép ví dụ `ShutdownOnFailure` hoặc `ShutdownOnSuccess` từ các vòng preview trước.
- **Quên phân biệt JDK:** JDK 27 GA cần `--enable-preview`; JDK 28 API theo JEP 543 đã final hóa và không cần cờ này. Build JDK 28 EA vẫn là bản thử nghiệm, chưa phải bản GA để phát hành.

## Kết luận

Trong Structured Concurrency, `close()` là ranh giới bảo đảm các tác vụ con không sống lâu hơn scope. Khi cần hủy, scope gửi interrupt và chờ mọi thread con kết thúc; try-with-resources giúp thực hiện bước này cả khi thân block return hoặc ném exception. Tác vụ con phải phản hồi interruption để việc đóng không bị treo. Luôn gọi `join()` sau khi fork, đóng scope theo đúng owner thread và thứ tự lồng nhau. Tại ngày 29-11-2026, JDK 27 GA vẫn yêu cầu preview, còn JEP 543 đã final hóa API trong JDK 28 Early Access; đợi JDK 28 GA để dùng API này trong production mà không bật preview. Khi phải dùng JDK 27 GA và không chấp nhận preview, `ExecutorService` là phương án ổn định để quản lý vòng đời executor, nhưng ứng dụng phải tự tổ chức chính sách hủy và xử lý lỗi.

## Tài liệu tham khảo

- [Java SE 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — trạng thái preview, hợp đồng `join()`, `close()`, owner thread, cancellation, interruption và scope lồng nhau.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — trạng thái Structured Concurrency trong JDK 27.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — hoàn tất API trong JDK 28 sau bảy lần preview.
- [Java SE 28 Early Access API — `StructuredTaskScope`](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — hợp đồng API đã final hóa trong build JDK 28 EA; tài liệu EA vẫn có thể thay đổi.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — xác nhận Structured Concurrency là preview lần thứ bảy.
- [Oracle Java 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — cách bật preview khi biên dịch và chạy, cùng cảnh báo tương thích giữa các phiên bản.
- [Java SE 27 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — API ổn định `AutoCloseable` và quản lý vòng đời executor.
- [JDK Releases](https://ops.java/releases/) — lịch GA dự kiến cho JDK 28.
