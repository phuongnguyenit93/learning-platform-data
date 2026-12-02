# Giới hạn thời gian chờ và phân biệt nguyên nhân thất bại

Khi một tác vụ được chia thành nhiều subtask chạy đồng thời, ứng dụng thường cần một giới hạn thời gian cho toàn bộ thao tác. Nếu quá thời hạn, các subtask còn chạy phải được yêu cầu dừng; nếu một subtask thất bại, ứng dụng cần biết lỗi gốc để quyết định retry, trả lỗi dịch vụ hay dùng kết quả dự phòng.

Structured Concurrency gom các subtask vào một `StructuredTaskScope`. Với API mới nhất của JDK 27, có thể cấu hình timeout cho scope bằng `withTimeout(Duration)`. Tuy nhiên, **Structured Concurrency vẫn là preview trong JDK 27**. JEP 543 đã được tích hợp vào JDK 28 để hoàn thiện API mà không thay đổi so với preview thứ bảy, nhưng JDK 28 chưa phải bản GA tại thời điểm 2026-11-29. Bài này dùng cú pháp JDK 27 cho phần Structured Concurrency và đưa ra phương án ổn định bằng `ExecutorService`/`Future` cho các dự án chưa thể dùng preview.

## 1. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 19 | JEP 428 | Incubator lần đầu. |
| Java 20 | JEP 437 | Incubator lần hai. |
| Java 21 | JEP 453 | Preview lần đầu. |
| Java 22 | JEP 462 | Preview lần hai. |
| Java 23 | JEP 480 | Preview lần ba. |
| Java 24 | JEP 499 | Preview lần bốn. |
| Java 25 | JEP 505 | Preview lần năm; API được tổ chức lại quanh `open(...)` và `Joiner`. |
| Java 26 | JEP 525 | Preview lần sáu. |
| Java 27 | JEP 533 | Preview lần bảy; bổ sung cấu hình timeout và cách biểu diễn exception hiện hành. |
| Java 28 | JEP 543 | Đã tích hợp để hoàn thiện Structured Concurrency, không thay đổi API so với JDK 27; bản phát hành GA vẫn đang chờ. |

Ở JDK 27, `StructuredTaskScope`, `Subtask`, `Joiner`, `Configuration` và `CancelledByTimeoutException` đều là preview API. Cần bật preview khi biên dịch và chạy. Khi dùng JDK 28 có JEP 543 đã tích hợp, API trở thành API chuẩn và không cần `--enable-preview`.

Không sao chép nguyên ví dụ từ những preview cũ. Mã hiện hành dùng `StructuredTaskScope.open(...)`, `Joiner.timeout()` và `ExecutionException`; một số phiên bản preview trước có tên lớp, kiểu exception và callback khác.

## 2. Timeout của scope giới hạn điều gì?

Timeout cấu hình trên `StructuredTaskScope` là **ngân sách thời gian cho cả nhóm subtask**, không phải timeout riêng cho từng subtask. Khi mở scope với `withTimeout(duration)`, đồng hồ bắt đầu ngay lúc scope được mở. Nếu thời hạn hết trước hoặc trong khi gọi `join()`, scope bị hủy và các subtask chưa hoàn tất bị interrupt.

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

Duration budget = Duration.ofMillis(800);

try (var scope = StructuredTaskScope.open(
        configuration -> configuration.withTimeout(budget))) {

    var profile = scope.fork(() -> fetchProfile());
    var orders = scope.fork(() -> fetchOrders());

    scope.join();

    // Chỉ đọc kết quả sau khi join hoàn tất thành công.
    return new Dashboard(profile.get(), orders.get());
}
```

Với `open(configuration -> configuration.withTimeout(budget))`, Joiner mặc định đợi tất cả subtask thành công; nếu một subtask thất bại thì scope bị hủy. Nếu timeout hết trước hoặc trong `join()`, `join()` ném `ExecutionException` có cause là `StructuredTaskScope.CancelledByTimeoutException`.

Vì thời gian bắt đầu ngay khi scope được mở, giai đoạn gọi `fork(...)` và phần xử lý trước `join()` đều tiêu thụ ngân sách. Nếu cần một deadline chung cho nhiều bước liên tiếp, hãy tính thời gian còn lại trước khi mở scope tiếp theo thay vì cấp lại toàn bộ timeout ban đầu.

## 3. Phân biệt ba nguyên nhân thường gặp

Với Joiner mặc định của `open(configuration -> ...)`, hai trường hợp đầu đều xuất hiện dưới dạng `ExecutionException`. Phải xem `getCause()` để phân biệt:

| Nguyên nhân | Điều quan sát được tại `join()` | Cách nhận diện |
| --- | --- | --- |
| Hết timeout của scope | `ExecutionException` | `getCause()` là `StructuredTaskScope.CancelledByTimeoutException`. |
| Một subtask thất bại | `ExecutionException` | `getCause()` là exception/error gốc của subtask, ví dụ `IOException`, `HttpTimeoutException` hoặc `IllegalArgumentException`. |
| Thread sở hữu scope bị interrupt | `InterruptedException` trực tiếp | Đây là việc thread đang gọi `join()` bị ngắt; không phải lỗi từ một subtask và cũng không phải timeout của scope. |

Một timeout riêng của HTTP client hoặc database thường là exception do chính subtask ném ra. Ví dụ, `HttpTimeoutException` là lỗi của request đó; nó khác với `CancelledByTimeoutException` do deadline toàn scope hết hạn.

## 4. Ví dụ hoàn chỉnh: gọi hai dịch vụ với một deadline chung

Giả sử trang tổng quan cần hồ sơ khách hàng và danh sách đơn hàng từ hai dịch vụ độc lập. Cả hai request chạy đồng thời, nhưng toàn bộ thao tác chỉ được phép mất tối đa 900 ms.

```java
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;

record Profile(String name) {}
record Order(String id) {}
record Dashboard(Profile profile, List<Order> orders) {}

static Dashboard loadDashboard()
        throws InterruptedException, ExecutionException, TimeoutException, IOException {

    Duration budget = Duration.ofMillis(900);

    try (var scope = StructuredTaskScope.<Object>open(
            configuration -> configuration.withTimeout(budget))) {

        var profile = scope.fork(() -> fetchProfile());
        var orders = scope.fork(() -> fetchOrders());

        scope.join();

        return new Dashboard(profile.get(), orders.get());

    } catch (ExecutionException exception) {
        Throwable cause = exception.getCause();

        if (cause instanceof StructuredTaskScope.CancelledByTimeoutException) {
            TimeoutException timeout = new TimeoutException(
                "Loading dashboard exceeded the 900 ms budget");
            timeout.initCause(cause);
            throw timeout;
        }

        if (cause instanceof IOException ioException) {
            throw ioException;
        }

        // Giữ lại ExecutionException cho các lỗi chưa được phân loại.
        throw exception;
    }
}

static Profile fetchProfile() throws IOException {
    // Gọi profile service; có thể ném IOException hoặc HttpTimeoutException.
    return new Profile("Ada");
}

static List<Order> fetchOrders() throws IOException {
    // Gọi order service.
    return List.of(new Order("ORD-100"));
}
```

Ở ví dụ này:

- Nếu deadline 900 ms của scope hết trước khi hai request hoàn tất, cause là `CancelledByTimeoutException`; hàm chuyển nó thành `TimeoutException` ở tầng ứng dụng.
- Nếu profile service ném `IOException`, `join()` ném `ExecutionException` có cause là `IOException`; hàm chuyển tiếp lỗi gốc.
- Nếu request tự có timeout ngắn hơn deadline chung và ném `HttpTimeoutException`, đó vẫn là lỗi từ subtask. Có thể phân loại riêng trước nhánh `IOException` nếu nghiệp vụ cần retry request đó.
- Nếu thread gọi `loadDashboard()` bị interrupt trong lúc `join()`, `InterruptedException` được truyền ra ngoài. Khối `try` vẫn đóng scope và chờ các subtask kết thúc.

Trong code thực tế, hãy đặt timeout của từng HTTP/database request ngắn hơn hoặc bằng ngân sách toàn scope. Deadline tổng không thay thế timeout ở từng client, bởi một subtask có thể gọi nhiều hệ thống hoặc dùng API không có cơ chế interrupt.

## 5. Vì sao phải xem `ExecutionException.getCause()`?

`ExecutionException` là lớp bọc kết quả thất bại của Joiner mặc định. Nó cho biết một subtask làm nhóm công việc thất bại, còn `getCause()` cho biết nguyên nhân cụ thể.

```java
try {
    scope.join();
} catch (ExecutionException exception) {
    Throwable cause = exception.getCause();

    if (cause instanceof StructuredTaskScope.CancelledByTimeoutException) {
        // Deadline chung của scope đã hết.
    } else if (cause instanceof java.net.http.HttpTimeoutException) {
        // Một HTTP request riêng bị timeout.
    } else if (cause instanceof IOException) {
        // Lỗi I/O khác từ dịch vụ hoặc hệ thống file.
    } else {
        // Lỗi chưa được dự kiến.
    }
}
```

Không nên chỉ ghi log `ExecutionException` rồi trả về một lỗi chung. Nếu không xem cause, hệ thống có thể nhầm deadline toàn thao tác với lỗi mạng, lỗi xác thực hoặc bug trong một subtask.

## 6. Đọc trạng thái từng subtask sau khi join

`Subtask` có ba trạng thái:

| Trạng thái | Ý nghĩa | Có thể gọi |
| --- | --- | --- |
| `SUCCESS` | Subtask hoàn tất thành công. | `get()` để lấy kết quả. |
| `FAILED` | Subtask kết thúc bằng exception hoặc error. | `exception()` để lấy lỗi gốc. |
| `UNAVAILABLE` | Kết quả chưa có hoặc không còn được công bố. Subtask có thể chưa xong, được fork sau khi scope hủy, hoặc hoàn tất sau khi scope đã hủy. | Không gọi `get()` hay `exception()` để lấy kết quả. |

Ví dụ kiểm tra trạng thái sau khi `join()` đã trả về hoặc ném exception:

```java
import java.util.concurrent.StructuredTaskScope.Subtask;

static void report(String name, Subtask<?> subtask) {
    switch (subtask.state()) {
        case SUCCESS -> System.out.println(name + " succeeded: " + subtask.get());
        case FAILED -> System.err.println(name + " failed: " + subtask.exception());
        case UNAVAILABLE -> System.out.println(name + " has no available outcome");
    }
}
```

`UNAVAILABLE` không tự nói lên nguyên nhân là timeout. Nó chỉ cho biết không có kết quả để đọc. Muốn biết scope bị timeout hay do subtask thất bại, hãy kiểm tra outcome của `join()` và cause của exception trước.

Với Joiner mặc định, một subtask thất bại sẽ làm scope hủy các subtask còn lại. Vì vậy, sau lỗi đầu tiên có thể có một subtask ở `FAILED`, một subtask ở `SUCCESS` nếu nó hoàn tất trước khi bị hủy, và các subtask khác ở `UNAVAILABLE`.

## 7. Timeout của scope và timeout riêng của subtask

Một thao tác lớn có thể có nhiều tầng timeout:

```text
Request tổng: 900 ms
├── Profile HTTP request: tối đa 600 ms
└── Orders HTTP request: tối đa 700 ms
```

- Nếu profile request hết 600 ms trước, subtask profile ném `HttpTimeoutException`. Joiner mặc định hủy scope do subtask thất bại; cause của `ExecutionException` là `HttpTimeoutException`.
- Nếu cả hai request chưa hoàn tất khi ngân sách 900 ms của scope hết, scope bị hủy do timeout; cause là `CancelledByTimeoutException`.
- Nếu thread điều phối bị interrupt, `join()` ném `InterruptedException` bất kể hai deadline trên còn hay hết.

Thứ tự xảy ra quyết định nguyên nhân đầu tiên mà Joiner mặc định báo về. Nếu một lỗi subtask xuất hiện trước deadline và làm scope bị hủy, ứng dụng nhận lỗi subtask; nếu timeout scope xảy ra trước, ứng dụng nhận timeout scope. Không nên dựa vào thời gian log gần nhau để suy đoán nguyên nhân.

## 8. Timeout là yêu cầu hủy, không phải cưỡng chế dừng thread

Khi timeout hết, scope hủy các subtask chưa hoàn tất bằng cách interrupt thread đang chạy chúng. Java không cưỡng chế dừng một thread tại bất kỳ lệnh nào. Subtask phải hợp tác với interrupt để kết thúc nhanh.

Ví dụ một subtask dùng thao tác có thể interrupt:

```java
static String fetchWithDelay(long delayMillis) throws InterruptedException {
    Thread.sleep(delayMillis);
    return "completed";
}
```

Khi thread bị interrupt trong `Thread.sleep`, phương thức ném `InterruptedException` và subtask có thể kết thúc. Với vòng lặp tính toán dài, kiểm tra `Thread.currentThread().isInterrupted()` định kỳ và thoát sớm khi cần.

Không nuốt interrupt:

```java
// Không nên: xóa tín hiệu hủy rồi tiếp tục chạy.
try {
    performInterruptibleWork();
} catch (InterruptedException ignored) {
    // tiếp tục xử lý như chưa có gì xảy ra
}
```

Nếu phương thức có thể khai báo `InterruptedException`, hãy truyền exception đó lên caller. Nếu buộc phải chuyển thành unchecked exception, khôi phục interrupt status trước khi ném:

```java
try {
    performInterruptibleWork();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Task interrupted", exception);
}
```

## 9. `close()` vẫn phải chờ subtask kết thúc

`StructuredTaskScope` được thiết kế để không cho subtask thoát khỏi phạm vi sở hữu. Khi đóng scope, `close()` hủy scope nếu cần, interrupt các subtask chưa xong rồi chờ tất cả thread trong scope kết thúc.

Điều đó có nghĩa timeout 900 ms không bảo đảm phương thức bao ngoài luôn trả về đúng sau 900 ms. Nếu một subtask bỏ qua interrupt hoặc bị kẹt trong thao tác không thể interrupt, `close()` có thể chờ rất lâu, thậm chí vô thời hạn.

Vì vậy:

- Chọn API I/O có hỗ trợ interrupt hoặc timeout riêng.
- Đặt timeout ở tầng client để thao tác mạng có giới hạn rõ ràng.
- Không giữ lock lâu trong khi thực hiện I/O có thể bị hủy.
- Với vòng lặp CPU-bound, kiểm tra interrupt theo chu kỳ.
- Không bắt `InterruptedException` rồi tiếp tục công việc như bình thường.

Structured Concurrency bảo đảm lifetime của nhóm task được quản lý cùng nhau; nó không thể biến một tác vụ không hợp tác thành tác vụ có thể dừng ngay lập tức.

## 10. Phân biệt interrupt của owner và interrupt của subtask

`InterruptedException` từ `join()` có nghĩa thread sở hữu scope bị interrupt khi đang chờ. Khi exception này được ném, interrupt status của thread owner đã bị xóa.

Nếu phương thức hiện tại khai báo `throws InterruptedException`, thường nên truyền exception lên caller để caller quyết định dừng thao tác. Nếu chuyển nó thành một exception khác, khôi phục interrupt status:

```java
try {
    scope.join();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(exception);
}
```

Không nhầm `InterruptedException` của owner với exception mà một subtask ném ra. Exception từ subtask được Joiner mặc định đóng gói trong `ExecutionException`; interrupt của owner được `join()` ném trực tiếp.

## 11. Hành vi timeout của custom `Joiner`

`Joiner` quyết định kết quả mà `join()` trả về hoặc exception mà nó ném ra. Với Joiner mặc định của `open(configuration -> ...)`, timeout được biểu diễn bằng `ExecutionException` có cause là `CancelledByTimeoutException`.

Nếu tự triển khai `Joiner`, JDK 27 gọi phương thức `timeout()` khi deadline hết. Phương thức này có thể:

- Trả về một kết quả dự phòng hoặc kết quả tổng hợp từ các subtask đã hoàn tất.
- Ném một exception ứng dụng có cause là `CancelledByTimeoutException`.

Do đó, khi dùng custom Joiner, không được giả định mọi timeout đều trở thành `ExecutionException`. Hợp đồng của Joiner phải mô tả rõ kết quả timeout và cách ứng dụng phân biệt nó với kết quả bình thường. `timeout()` là tên API JDK 27; không dùng callback preview cũ `onTimeout()`.

## 12. Phương án ổn định khi chưa thể dùng Structured Concurrency

Nếu dự án chạy JDK 21–27 nhưng không muốn phụ thuộc preview API, có thể dùng `ExecutorService` và `Future.get(timeout, unit)`. Virtual threads và `Executors.newVirtualThreadPerTaskExecutor()` là API ổn định từ Java 21.

```java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static <T> T runWithTimeout(Callable<T> task, Duration timeout)
        throws InterruptedException, ExecutionException, TimeoutException {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<T> future = executor.submit(task);

        try {
            return future.get(timeout.toNanos(), TimeUnit.NANOSECONDS);
        } catch (TimeoutException | InterruptedException exception) {
            future.cancel(true);
            throw exception;
        }
    }
}
```

Các trường hợp được phân biệt trực tiếp:

- `Future.get(timeout, unit)` ném `TimeoutException` khi chờ quá hạn.
- Nếu task ném exception, `get()` ném `ExecutionException`; đọc `getCause()` để biết lỗi gốc.
- Nếu thread đang chờ bị interrupt, `get()` ném `InterruptedException`.
- Khi timeout hoặc owner bị interrupt, `future.cancel(true)` yêu cầu interrupt thread chạy task.

`ExecutorService.close()` cũng chờ các task kết thúc. Task phải phản hồi interrupt; nếu không, đóng executor vẫn có thể chờ lâu. Khác với Joiner mặc định của Structured Concurrency, ví dụ một `Future` ở trên chỉ quản lý một task; với nhiều task, cần lưu và hủy tất cả future liên quan.

### Dùng `invokeAll` cho một nhóm task

`ExecutorService.invokeAll(tasks, timeout, unit)` là lựa chọn ổn định khi cần chạy một nhóm `Callable` và chờ tất cả hoàn tất hoặc hết thời gian. Những future chưa hoàn tất khi timeout sẽ bị hủy:

```java
List<Future<String>> futures = executor.invokeAll(
    tasks,
    900,
    TimeUnit.MILLISECONDS
);

for (Future<String> future : futures) {
    if (future.isCancelled()) {
        // Task chưa hoàn tất trước khi invokeAll hết thời gian.
        continue;
    }

    try {
        String result = future.get();
        System.out.println(result);
    } catch (ExecutionException exception) {
        System.err.println("Task failed: " + exception.getCause());
    }
}
```

`invokeAll` chờ các task hoàn tất hoặc hết timeout; nó không có chính sách fail-fast giống Joiner mặc định khi một subtask thất bại. Nếu nghiệp vụ cần dừng các task còn lại ngay khi có lỗi đầu tiên, ứng dụng phải quản lý và hủy các future còn lại.

### Cẩn thận với `CompletableFuture.orTimeout(...)`

`orTimeout(...)` làm `CompletableFuture` hoàn tất exceptional khi hết thời gian, nhưng không tự bảo đảm thread đang thực thi công việc nền bị interrupt hoặc dừng. Dùng nó để giới hạn thời gian chờ kết quả ở tầng `CompletableFuture`; nếu cần hủy computation thật sự, phải giữ handle của task và thiết kế cơ chế cancellation riêng.

## 13. Chạy mã Structured Concurrency trên JDK 27

JDK 27 yêu cầu bật preview ở cả bước biên dịch và chạy:

```bash
javac --enable-preview --release 27 -d out src/com/example/DashboardService.java
java --enable-preview -cp out com.example.DashboardService
```

Không thể dùng JDK 25 để biên dịch mã JDK 27 preview. Các preview API không được bảo đảm tương thích giữa các phiên bản; cần biên dịch lại với đúng JDK mục tiêu.

JDK 28 đã tích hợp JEP 543 để hoàn thiện Structured Concurrency với API không đổi so với JDK 27. Khi dùng bản JDK 28 đã có thay đổi này, bỏ `--enable-preview` và biên dịch theo mức release tương ứng. Tuy nhiên, tại thời điểm 2026-11-29, JDK 28 vẫn chưa GA; với bản phát hành chính thức mới nhất là JDK 27, Structured Concurrency vẫn cần preview flags.

## 14. Những API cũ không nên sao chép vào mã mới

- Các ví dụ preview trước Java 25 dùng `ShutdownOnFailure` hoặc `ShutdownOnSuccess` thuộc thiết kế API cũ; JDK 27 dùng `Joiner` và các factory `Joiner.allSuccessfulOrThrow()`, `anySuccessfulOrThrow()` hoặc `awaitAllSuccessfulOrThrow()`.
- API JDK 27 dùng `timeout()` trong custom Joiner; không dùng callback cũ `onTimeout()`.
- Mặc định JDK 27 dùng `ExecutionException` và cause để phân biệt lỗi; không giả định các kiểu exception preview của JDK 25/26 vẫn giữ nguyên.
- `UNAVAILABLE` không phải tên khác của timeout. Nó chỉ cho biết subtask không có kết quả khả dụng sau khi scope dừng.
- Không dùng `Thread.stop()` hoặc cơ chế cưỡng chế dừng thread. Hãy thiết kế task có thể phản hồi interrupt.

## 15. Checklist khi thiết kế timeout và xử lý lỗi

- [ ] Xác định ngân sách cho toàn scope và timeout riêng cho từng HTTP/database request.
- [ ] Nhớ rằng timeout scope bắt đầu ngay khi mở scope.
- [ ] Chỉ đọc `Subtask.get()` sau khi `join()` thành công và trạng thái là `SUCCESS`.
- [ ] Với `ExecutionException`, kiểm tra `getCause()` để phân biệt timeout scope với lỗi subtask.
- [ ] Phân biệt `CancelledByTimeoutException`, timeout riêng của client và `InterruptedException` của owner.
- [ ] Dùng `Subtask.State` để phân biệt `SUCCESS`, `FAILED` và `UNAVAILABLE`.
- [ ] Thiết kế subtask phản hồi interrupt; không nuốt `InterruptedException`.
- [ ] Nhớ `close()` chờ các subtask thực sự kết thúc, kể cả sau timeout.
- [ ] Nếu dùng custom Joiner, định nghĩa rõ kết quả của `timeout()`.
- [ ] Chỉ dùng Structured Concurrency preview trên JDK 27 khi dự án chấp nhận preview; dùng `ExecutorService`/`Future` nếu cần API ổn định trên JDK hiện tại.

## Tài liệu tham khảo

- [JEP 533 – Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): trạng thái preview trong Java 27.
- [JEP 543 – Structured Concurrency](https://openjdk.org/jeps/543): JEP hoàn thiện tính năng trong JDK 28.
- [InfoQ – JEP 543 Finalizes Structured Concurrency in JDK 28](https://www.infoq.com/news/2026/10/jep-543-jdk-28/): xác nhận JEP 543 đã tích hợp, API không đổi so với JDK 27 và JDK 28 dự kiến GA tháng 3/2027.
- [Java SE 27 API – `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `withTimeout`, `join`, `close`, `CancelledByTimeoutException` và quy tắc interruption.
- [Java SE 27 API – `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): Joiner factory, `result()` và `timeout()`.
- [Java SE 27 API – `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): lấy kết quả và exception của subtask.
- [Java SE 27 API – `StructuredTaskScope.Subtask.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html): ý nghĩa `SUCCESS`, `FAILED` và `UNAVAILABLE`.
- [Oracle Java 27 – Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): hướng dẫn scope, timeout, Joiner, cancellation và ví dụ.
- [Inside.java – JEP targeted to JDK 28: 543 Structured Concurrency](https://inside.java/u/RonPressler/): thông tin từ thành viên nhóm phát triển Project Loom về JEP 543.
