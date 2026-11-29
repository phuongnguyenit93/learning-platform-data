# Đồng thời có cấu trúc

## Hủy hợp tác, interruption và tác vụ không phản hồi hủy

Structured Concurrency quản lý một nhóm tác vụ con như một đơn vị công việc. Khi một tác vụ thất bại, một `Joiner` quyết định đã có đủ kết quả, timeout xảy ra hoặc scope đóng, các tác vụ chưa hoàn tất có thể bị hủy. **Hủy trong Java là cơ chế hợp tác:** scope gửi tín hiệu interrupt đến thread của tác vụ; mã đang chạy phải nhận biết tín hiệu đó, dọn dẹp tài nguyên và kết thúc. Java không cưỡng bức dừng một thread chỉ vì đã gọi `interrupt()`.

Tại ngày 29-11-2026, JDK 27 là bản GA mới nhất và Structured Concurrency vẫn là preview lần thứ bảy theo [JEP 533](https://openjdk.org/jeps/533). Bài thực hành dùng API Java 27: `StructuredTaskScope<T, R, R_X extends Throwable>`, `open(...)`, `Joiner`, `Subtask`, `isCancelled()` và `Configuration`. Cần bật preview khi biên dịch và chạy trên đúng JDK 27.

**Lộ trình tiếp theo:** [JEP 543](https://openjdk.org/jeps/543) hoàn tất Structured Concurrency trong JDK 28. JDK 28 hiện ở giai đoạn Early Access, chưa phải bản GA. API cuối trong JDK 28 vẫn cần mã tác vụ hợp tác với interruption; điểm khác biệt đáng chú ý là quy tắc `close()` khi `join()` đã có outcome. Phần chính dưới đây mô tả chính xác hành vi JDK 27, sau đó nêu riêng khác biệt của JDK 28.

### Hủy scope thực hiện điều gì?

Trong Java 27, hủy một `StructuredTaskScope` có ba hiệu ứng:

1. Ngăn các thread mới bắt đầu chạy trong scope.
2. Gửi interrupt đến các thread đang chạy những subtask chưa hoàn tất.
3. Đánh thức `join()` để scope owner nhận outcome theo policy đã chọn, nếu việc hủy xuất phát từ policy hoặc timeout.

Hủy scope không đồng nghĩa mọi thread đã kết thúc ngay. `isCancelled()` có thể trả về `true` trong lúc quá trình gửi interrupt vẫn đang diễn ra hoặc khi các thread còn đang dọn dẹp. Scope chỉ đóng hoàn tất khi các thread con đã kết thúc.

Các nguyên nhân phổ biến dẫn đến hủy:

| Nguyên nhân | Hành vi |
|---|---|
| Một subtask thất bại với `open()` mặc định | Scope hủy các subtask chưa xong; `join()` ném `ExecutionException` với lỗi của subtask thất bại làm cause. |
| Policy `Joiner` đã có đủ kết quả | Ví dụ `anySuccessfulOrThrow()` nhận được kết quả thành công đầu tiên thì hủy các subtask còn lại. |
| Predicate của `Joiner.allUntil(...)` trả về `true` | Scope bị hủy khi điều kiện dừng được thỏa mãn. |
| Timeout của scope hết hạn | Scope bị hủy; với Joiner mặc định, `join()` ném `ExecutionException` có `CancelledByTimeoutException` làm cause. |
| Scope đóng khi còn subtask đang chạy | `close()` hủy scope và gửi interrupt đến các subtask chưa hoàn tất. |
| Thread owner bị interrupt trong lúc `join()` | `join()` ném `InterruptedException`; khi exception làm thoát khối try-with-resources, `close()` hủy các subtask còn lại. |

Không nên nhầm việc `join()` bị interrupt với việc scope đã tự động hủy. Trong Java 27, `join()` ném `InterruptedException` và cho phép owner gọi lại `join()` nếu muốn tiếp tục chờ. Nếu owner để exception thoát khỏi khối `try`, `close()` sẽ thực hiện việc hủy. Nếu bắt exception bên trong khối `try` rồi tiếp tục công việc, scope vẫn còn mở cho đến khi owner quyết định đóng nó.

### `close()` là ranh giới bảo đảm các tác vụ con đã kết thúc

Scope nên được mở trong try-with-resources:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(taskA);
    scope.fork(taskB);

    scope.join();
    // Xử lý kết quả sau join.
}
// Chỉ tiếp tục sau khi close() hoàn tất.
```

Với API preview Java 27, `close()` thực hiện theo thứ tự:

1. Hủy scope nếu scope chưa bị hủy.
2. Interrupt các thread đang chạy subtask chưa hoàn tất.
3. Chờ tất cả thread của scope kết thúc.

Do đó, kể cả khi `join()` ném exception, luồng owner cũng không đi tiếp ra ngoài scope trước khi các thread con kết thúc. Đây là bảo đảm quan trọng của structured concurrency: công việc con không âm thầm tiếp tục sau khi tác vụ cha đã rời khỏi phạm vi quản lý.

Các quy tắc sử dụng cần nhớ:

- Chỉ thread đã mở scope (scope owner) mới được gọi `fork`, `join` và `close`.
- Sau khi gọi `join()` có outcome, không được `fork` thêm subtask.
- Sau khi đã fork subtask, owner phải thử gọi `join()` để nhận outcome. Nếu thoát khỏi khối `try` mà chưa gọi `join`, `close()` vẫn đóng và chờ các subtask, sau đó ném `IllegalStateException` để báo sai cách dùng.
- `join()` chỉ được gọi một lần để lấy outcome, trừ trường hợp lần gọi trước ném `InterruptedException`; trường hợp này owner có thể thử gọi lại.
- Không giao việc đóng scope cho một thread quản lý khác. `close()` là thao tác của owner.

Nếu chính owner bị interrupt trong khi `close()` đang chờ các thread con, Java 27 vẫn tiếp tục chờ đến khi chúng kết thúc rồi mới hoàn tất `close()` với interrupt status được đặt lại. `close()` không ném `InterruptedException` để bỏ dở việc chờ.

### Interruption là tín hiệu hợp tác

`Thread.interrupt()` đặt interrupt status trên thread đích. Tác dụng tiếp theo tùy vào việc thread đang làm:

| Trạng thái của thread | Phản ứng thường gặp |
|---|---|
| Đang gọi `Thread.sleep`, `Object.wait` hoặc `Thread.join` | Phương thức ném `InterruptedException` và xóa interrupt status trước khi ném. |
| Đang chờ trên `InterruptibleChannel` | Channel bị đóng và thao tác I/O ném `ClosedByInterruptException`; interrupt status vẫn được đặt. |
| Đang chờ trong `Selector` | Lệnh chọn được đánh thức sớm và interrupt status được đặt. |
| Đang chạy tính toán CPU không gọi API interruptible | Không tự dừng; mã phải kiểm tra `Thread.currentThread().isInterrupted()`. |
| Đang chạy API hoặc thư viện không hỗ trợ interruption | Có thể tiếp tục chặn hoặc chạy cho đến khi API tự hoàn tất. |

`InterruptedException` là một tín hiệu điều khiển luồng. Khi phương thức ném exception này, interrupt status đã bị xóa. Vì vậy:

- Nếu phương thức có thể truyền `InterruptedException` lên trên, hãy dọn dẹp rồi ném lại exception.
- Nếu phải chuyển nó thành một exception khác hoặc không thể truyền lên, hãy gọi `Thread.currentThread().interrupt()` trước khi tiếp tục hoặc ném exception mới.
- Không bắt `InterruptedException` rồi bỏ qua. Cách làm đó thường khiến tác vụ tiếp tục chạy sau khi scope đã yêu cầu dừng.
- `Thread.currentThread().isInterrupted()` chỉ kiểm tra cờ và không xóa cờ. `Thread.interrupted()` vừa kiểm tra vừa xóa cờ; chỉ dùng khi chủ động cần hành vi đó.

### Viết subtask có thể dừng nhanh

Các lời gọi chờ có hỗ trợ interruption thường tự ném `InterruptedException`. Tác vụ nên để exception truyền lên, đồng thời dùng `finally` hoặc try-with-resources để giải phóng tài nguyên:

```java
static String callRemoteService() throws InterruptedException {
    try {
        // Mô phỏng một lời gọi đang chờ và có thể bị interrupt.
        Thread.sleep(30_000);
        return "response";
    } catch (InterruptedException e) {
        System.out.println("Tác vụ nhận yêu cầu dừng");
        // Thực hiện cleanup cần thiết tại đây.
        throw e;
    }
}
```

Nếu tác vụ thực hiện tính toán CPU dài, hãy kiểm tra interrupt định kỳ ở ranh giới an toàn:

```java
static long calculate() throws InterruptedException {
    long result = 0;

    for (long i = 0; i < Long.MAX_VALUE; i++) {
        if ((i & 0x3FFF) == 0
                && Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("calculation cancelled");
        }

        result += i;
    }

    return result;
}
```

Khoảng kiểm tra phụ thuộc chi phí mỗi vòng lặp và độ trễ dừng mà ứng dụng chấp nhận. Kiểm tra quá thưa làm scope chờ lâu; kiểm tra quá thường xuyên có thể làm tăng chi phí vòng lặp.

Nếu tầng hiện tại không thể truyền `InterruptedException` và buộc phải bọc thành exception khác, phải khôi phục interrupt status:

```java
try {
    performInterruptibleOperation();
} catch (InterruptedException e) {
    cleanup();
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Operation interrupted", e);
}
```

Không gọi `Thread.interrupted()` chỉ để kiểm tra trong vòng lặp thông thường, vì nó xóa cờ. Dùng `isInterrupted()` khi muốn giữ nguyên tín hiệu cho tầng xử lý tiếp theo.

### Thực hành: một subtask thất bại làm dừng subtask còn lại

Ví dụ dưới đây tạo hai subtask. Subtask thứ nhất chờ lâu; subtask thứ hai đợi cho subtask thứ nhất bắt đầu rồi ném lỗi. Joiner mặc định hủy scope khi một subtask thất bại và gửi interrupt đến subtask còn lại.

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class CooperativeCancellation {

    static String slowService(CountDownLatch started)
            throws InterruptedException {
        started.countDown();
        try {
            Thread.sleep(60_000);
            return "slow result";
        } catch (InterruptedException e) {
            System.out.println("slowService: nhận interrupt và kết thúc");
            throw e;
        }
    }

    static String failingService(CountDownLatch started)
            throws InterruptedException, IOException {
        started.await();
        throw new IOException("remote service unavailable");
    }

    public static void main(String[] args) {
        CountDownLatch started = new CountDownLatch(1);

        try (var scope = StructuredTaskScope.<String>open()) {
            scope.fork(() -> slowService(started));
            scope.fork(() -> failingService(started));

            scope.join();
        } catch (InterruptedException e) {
            // join() đã xóa interrupt status khi ném exception.
            Thread.currentThread().interrupt();
            System.err.println("Thread xử lý request bị interrupt");
        } catch (ExecutionException e) {
            System.err.println("Subtask thất bại: " + e.getCause());
        }
    }
}
```

Khi `failingService` ném `IOException`, `join()` mặc định ném `ExecutionException`. Scope hủy subtask chưa hoàn tất; `slowService` nhận interrupt từ `Thread.sleep`, in thông báo cleanup rồi ném lại `InterruptedException`. Khi khối `try` thoát, `close()` chờ thread đó kết thúc rồi mới cho `main` tiếp tục.

Thứ tự các dòng log có thể thay đổi vì hai subtask chạy đồng thời. Điều cần quan sát là lỗi gốc được giữ trong `ExecutionException.getCause()`, còn interrupt được dùng để yêu cầu sibling dừng.

### Hủy do timeout

Timeout là một cách giới hạn thời gian của nhóm tác vụ. Timeout bắt đầu khi scope được mở; nếu hết hạn trước hoặc trong khi `join()` chờ, scope bị hủy và các subtask chưa xong nhận interrupt.

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String loadWithTimeout() throws InterruptedException {
    try (var scope = StructuredTaskScope.<String>open(
            config -> config.withTimeout(Duration.ofMillis(300)))) {

        var task = scope.fork(() -> callRemoteService());
        scope.join();
        return task.get();
    } catch (ExecutionException e) {
        if (e.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
            System.err.println("Scope hết thời gian");
            return "timeout";
        }
        throw new IllegalStateException("Subtask failed", e.getCause());
    }
}
```

Ví dụ giả định `callRemoteService()` có thể bị interrupt và trả về đủ nhanh. Timeout của scope không phải cơ chế cưỡng bức kết thúc một API bị treo; `close()` vẫn phải chờ thread con kết thúc. Với I/O mạng hoặc database, cấu hình thêm timeout riêng ở HTTP client, socket, JDBC driver hoặc API tương ứng. Khi thư viện có API cancel riêng, tích hợp nó vào cleanup của subtask.

### Theo dõi scope trong giai đoạn fork

Một scope có thể bị hủy trước khi owner fork xong toàn bộ danh sách tác vụ, ví dụ một subtask hoàn tất rất sớm và Joiner đã có outcome. `isCancelled()` cho phép owner dừng việc tạo thêm công việc:

```java
try (var scope = StructuredTaskScope.<String>open()) {
    for (var request : requests) {
        if (scope.isCancelled()) {
            break;
        }
        scope.fork(() -> call(request));
    }

    // Vẫn phải lấy outcome sau khi đã fork.
    scope.join();
}
```

`isCancelled()` chỉ cho biết scope đã bị hủy hoặc đang trong quá trình hủy. Nó không bảo đảm tất cả thread con đã nhận interrupt hay đã kết thúc. Không dùng nó thay cho `join()` hoặc `close()`.

### Khi tác vụ không phản hồi interruption

Interrupt không thể ép một thread dừng ở bất kỳ lệnh Java nào. Hai dạng lỗi thường gặp:

**Bỏ qua `InterruptedException`:**

```java
static void badTask() {
    while (true) {
        try {
            Thread.sleep(1_000);
        } catch (InterruptedException ignored) {
            // Sai: exception bị nuốt, vòng lặp tiếp tục.
        }
    }
}
```

`Thread.sleep` xóa interrupt status khi ném `InterruptedException`. Vì code bỏ qua exception rồi lặp lại, tín hiệu dừng bị mất và tác vụ tiếp tục chạy. Khi scope đóng, `close()` chờ thread này mãi.

**Bị chặn trong thao tác không hỗ trợ interruption:**

```java
static Result callLegacyLibrary() {
    return legacyClient.waitForResponseWithoutTimeout();
}
```

Nếu thư viện không phản hồi interrupt, không có timeout và không có API cancel/close để đánh thức lời gọi, scope không thể làm cho thread kết thúc. Dù `isCancelled()` trả về `true`, `close()` vẫn có thể chờ vô thời hạn.

Hậu quả thực tế:

- Thread owner bị giữ trong `close()` và không thể trả response hoặc tiếp tục xử lý.
- Các tài nguyên mà subtask giữ, chẳng hạn kết nối hoặc lock, có thể chưa được giải phóng.
- Nếu nhiều request cùng gặp tác vụ không phản hồi, số thread và tài nguyên bị giữ có thể tăng, gây cạn tài nguyên.
- Virtual thread không thay đổi quy tắc này. Virtual thread nhẹ hơn platform thread, nhưng một virtual thread không kết thúc vẫn giữ trạng thái thực thi và tài nguyên liên quan.

Không có API an toàn để cưỡng bức dừng một thread tùy ý. Không dùng `Thread.stop()` hoặc cách thức tương tự để giải quyết tác vụ treo.

### Thiết kế để tác vụ không bị treo khi scope hủy

Với các lời gọi I/O hoặc thư viện bên ngoài, hãy chuẩn bị đường dừng trước khi đưa tác vụ vào scope:

1. **Đặt timeout tại chính API I/O.** Scope timeout giới hạn thời gian của nhóm; timeout của HTTP request, socket read hoặc truy vấn database giới hạn thao tác đang chặn.
2. **Dùng API có hỗ trợ interruption.** Ví dụ `Thread.sleep`, `BlockingQueue.take`, `CountDownLatch.await` và các thao tác trên `InterruptibleChannel` có quy tắc phản hồi interruption được tài liệu hóa.
3. **Đóng tài nguyên trong cleanup.** Dùng try-with-resources và `finally`; nếu thư viện yêu cầu gọi `cancel`, `close` hoặc `abort`, thực hiện khi nhận tín hiệu dừng.
4. **Kiểm tra interrupt trong vòng lặp CPU.** Dừng ở điểm có thể kết thúc an toàn, không đợi đến khi hoàn tất toàn bộ phép tính.
5. **Không nuốt exception.** Truyền `InterruptedException` lên hoặc khôi phục interrupt status nếu chuyển thành exception khác.
6. **Kiểm tra hành vi của driver/thư viện.** Đọc tài liệu của phiên bản đang dùng và thử nghiệm tình huống timeout, network disconnect, shutdown và cancellation. Không giả định mọi phương thức tên `close` hay `cancel` đều ngắt được lời gọi đang chạy.

Ví dụ quản lý một tài nguyên có thể đóng:

Trong ví dụ sau, `Connection` là abstraction của ứng dụng, có `close()` và `readWithTimeout(...)`; đây không phải một lớp JDK cụ thể.

```java
static Response readResponse(Connection connection)
        throws IOException, InterruptedException {
    try (connection) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("response read cancelled");
            }

            // API read cần có timeout hoặc cơ chế unblocking riêng.
            ResponseChunk chunk = connection.readWithTimeout(Duration.ofSeconds(2));
            if (chunk.isLast()) {
                return chunk.toResponse();
            }
            process(chunk);
        }
    }
}
```

Kiểm tra interrupt trong vòng lặp chỉ có tác dụng sau khi `readWithTimeout` trả về. Timeout hoặc API cancel ở tầng I/O vẫn cần thiết để đánh thức một lệnh read đang chặn.

### Phân biệt `join()`, `close()` và interruption của owner

| Sự kiện | Điều xảy ra | Điều cần làm |
|---|---|---|
| Subtask thất bại | Joiner mặc định hủy sibling chưa xong; `join()` ném `ExecutionException`. | Xem `getCause()` để xử lý lỗi gốc; để `close()` chờ cleanup. |
| Owner bị interrupt trong `join()` | `join()` ném `InterruptedException` và xóa interrupt status. | Thường truyền exception lên; try-with-resources đóng scope. Nếu bọc exception, khôi phục status. |
| Owner bị interrupt trong `close()` | Java 27 tiếp tục chờ tất cả thread con; sau khi chờ xong, `close()` đặt lại interrupt status. | Không xem interruption là lý do để bỏ qua việc chờ cleanup. |
| Owner rời khối `try` sau khi fork nhưng chưa gọi `join()` | `close()` hủy và chờ subtask, sau đó ném `IllegalStateException`. | Luôn gọi `join()` để nhận outcome, kể cả khi scope đã bị hủy trong lúc fork. |
| Subtask bỏ qua interrupt | Thread không kết thúc; `close()` có thể chờ vô thời hạn. | Sửa tác vụ, thêm timeout/cancel ở API đang chặn hoặc cô lập công việc ở ranh giới khác. |

### Khác biệt `close()` giữa JDK 27 và JDK 28

Structured Concurrency thay đổi qua nhiều preview. Đặc biệt, không áp dụng quy tắc `close()` của JDK 28 ngược về JDK 27:

| Phiên bản | Quy tắc đóng scope |
|---|---|
| JDK 27 GA — JEP 533, preview lần thứ bảy | `close()` hủy scope nếu chưa bị hủy, interrupt các subtask chưa hoàn tất rồi chờ tất cả thread kết thúc. Quy tắc này áp dụng kể cả khi `join()` đã có outcome. |
| JDK 28 Early Access — JEP 543, API hoàn tất | `close()` chỉ hủy scope nếu `join()` chưa hoàn tất với một outcome; sau đó vẫn chờ tất cả thread kết thúc. Nếu `join()` đã có outcome, `close()` không tự hủy thêm các subtask còn lại. |

Khác biệt này đáng chú ý khi viết `Joiner` tùy biến có thể tạo outcome trong khi một số subtask vẫn đang chạy. Với JDK 27, `close()` sẽ hủy chúng; với API cuối JDK 28, nếu `join()` đã hoàn tất outcome thì owner cần bảo đảm policy đã xử lý các subtask còn lại đúng như ý định. Trong cả hai phiên bản, `close()` vẫn đợi thread kết thúc; một subtask không phản hồi interruption vẫn có thể làm việc đóng scope bị treo.

JDK 27 là bản GA mới nhất tại ngày 29-11-2026. JDK 28 Early Access đã tích hợp JEP 543 nhưng chưa phải bản GA, vì vậy dùng JDK 27 với preview flags cho bài thực hành này; đánh giá API cuối trên JDK 28 EA trong môi trường thử nghiệm và chờ bản GA trước khi chọn làm baseline production.

### Biên dịch và chạy trên JDK 27

Structured Concurrency là preview trong JDK 27, vì vậy cần bật preview ở cả compiler và runtime:

```bash
javac --enable-preview --release 27 -d out CooperativeCancellation.java
java --enable-preview -cp out CooperativeCancellation
```

Dùng `javac` và `java` từ cùng JDK 27. Không dùng `--enable-preview` của JDK 27 để chạy class file preview được biên dịch từ release khác. Nếu dùng JDK 28 EA với API đã hoàn tất, hãy theo đúng tài liệu và cờ của JDK 28; API cuối không còn yêu cầu preview flags.

### Quy trình xử lý cancellation đề xuất

1. Mở scope trong try-with-resources và chỉ thao tác scope từ owner thread.
2. Chọn Joiner phản ánh đúng nhu cầu kết quả: cần tất cả, chỉ cần một kết quả thành công, hoặc dừng khi đạt predicate.
3. Viết mỗi subtask để phản hồi interruption; kiểm tra vòng lặp CPU và để các API interruptible truyền `InterruptedException` lên.
4. Đặt timeout ở cả scope và API I/O; chuẩn bị cách đóng/cancel tài nguyên đang chặn.
5. Gọi `join()` sau khi fork; lấy kết quả sau join và xử lý `ExecutionException.getCause()`.
6. Để `close()` hoàn tất trước khi trả response; theo dõi các scope đóng chậm vì có subtask không phản hồi.
7. Dùng `isCancelled()` để tránh fork thêm công việc khi scope đã bị hủy, nhưng không dùng nó thay cho join/close.
8. Kiểm thử các trường hợp subtask thất bại, owner bị interrupt, timeout, client I/O bị treo và thư viện bỏ qua interruption.

### Tài liệu tham khảo chính thức

- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Structured Concurrency — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [Thread — Java SE 27 API, Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html)
- [InterruptedException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/InterruptedException.html)
- [StructuredTaskScope — Java SE 28 Early Access API](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543)
