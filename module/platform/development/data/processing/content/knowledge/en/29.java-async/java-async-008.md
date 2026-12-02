# Giới hạn thời gian, hủy và kiểm tra tác vụ còn đang chạy

Trong một pipeline xử lý dữ liệu, tác vụ bất đồng bộ có thể đọc tệp, gọi API làm giàu bản ghi, ghi cơ sở dữ liệu hoặc tổng hợp kết quả. Một số tác vụ hoàn thành trong vài mili giây; một số khác có thể bị treo vì dịch vụ phụ thuộc chậm, tài nguyên bị khóa hoặc dữ liệu đầu vào quá lớn. Vì vậy, ngoài việc chạy tác vụ qua `ExecutorService`, chương trình cần quyết định **chờ tối đa bao lâu, khi nào yêu cầu hủy và cách nhận biết công việc thật sự đã dừng**.

Bài này thuộc chủ đề **Java bất đồng bộ** của mô-đun **DATA_PROCESSING**. Các kỹ thuật giới hạn thời gian và kiểm tra tác vụ áp dụng trực tiếp cho pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp dữ liệu; đặc biệt hữu ích khi xử lý theo lô (batch), nhận dòng sự kiện (streaming), điều tiết tải và bảo đảm kết quả có thể kiểm chứng.

## 1. Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **Timeout khi chờ** | Luồng gọi ngừng chờ kết quả sau một thời hạn. | Không có nghĩa công việc nền đã ngừng chạy. |
| **Yêu cầu hủy** | Hệ thống đề nghị tác vụ không tiếp tục hoặc đánh dấu kết quả của nó đã bị hủy. | Không bảo đảm luồng đang chạy dừng ngay. |
| **Tác vụ hoàn tất** | `Future` đã có kết cục: thành công, thất bại hoặc bị hủy. | Không đồng nghĩa thành công; khi bị hủy, mã tác vụ có thể vẫn chưa thoát. |
| **Executor kết thúc** | Executor đã đóng và toàn bộ tác vụ liên quan đã kết thúc thực thi. | Không đồng nghĩa mọi kết quả nghiệp vụ đã commit thành công. |

Ví dụ: một yêu cầu gọi dịch vụ tra cứu địa chỉ có giới hạn chờ 500 ms. Sau 500 ms, `Future.get(500, MILLISECONDS)` ném `TimeoutException`; yêu cầu HTTP phía dưới **vẫn có thể đang thực thi**. Nếu gửi lại ngay mà không đặt quy tắc idempotency và timeout ở HTTP client, ta có thể tạo thêm các yêu cầu trùng lặp, tăng tải lên hệ thống phụ thuộc.

### Các mốc thời gian trong pipeline

- **Timeout cho một lần chờ:** thời gian tối đa caller chờ `Future.get(...)`.
- **Timeout của chính thao tác I/O:** thời gian kết nối, đọc, truy vấn hoặc request mà thư viện I/O thực thi.
- **Deadline của cả công việc:** thời điểm cuối cùng mà batch hoặc request cần hoàn thành, bao gồm xếp hàng, xử lý và thu kết quả.
- **Grace period khi dừng:** thời gian cho tác vụ đang chạy hoàn tất bình thường trước khi yêu cầu ngắt hoặc ghi nhận công việc chưa xong.

Phân biệt các mốc này giúp tránh trường hợp từng bước đều có timeout riêng nhưng tổng độ trễ của pipeline lớn hơn ngân sách xử lý.

## 2. Các API chính trong `java.util.concurrent`

| API | Hành vi | Ngoại lệ hoặc kết quả cần xử lý |
| --- | --- | --- |
| `Future.get()` | Chờ đến khi tác vụ hoàn thành. | `InterruptedException`, `ExecutionException`, `CancellationException`. |
| `Future.get(timeout, unit)` | Chờ tối đa một khoảng thời gian tại thời điểm gọi. | Thêm `TimeoutException`; **không tự hủy** tác vụ. |
| `Future.cancel(true)` | Yêu cầu hủy; có thể phát tín hiệu interrupt tới luồng đang chạy. | Trả về `boolean`; `true` không chứng minh tác vụ đã ngừng hoạt động. |
| `Future.cancel(false)` | Yêu cầu hủy nhưng không phát tín hiệu interrupt. | Tác vụ đang chạy có thể tiếp tục làm việc dù `Future` bị đánh dấu đã hủy. |
| `Future.isDone()` | Kiểm tra `Future` đã có kết cục hay chưa. | `true` bao gồm thành công, lỗi và hủy. |
| `Future.isCancelled()` | Kiểm tra `Future` đã bị hủy thành công hay chưa. | Không phản ánh trực tiếp việc luồng đã thoát. |
| `ExecutorService.invokeAll(tasks, timeout, unit)` | Gửi danh sách tác vụ, chờ đến khi xong hoặc hết thời hạn; tác vụ chưa hoàn thành sẽ được yêu cầu hủy. | Trả về danh sách `Future`; có thể ném `InterruptedException`. |
| `ExecutorService.awaitTermination(timeout, unit)` | Chờ **sau khi đã yêu cầu đóng executor**. | Trả về `true` khi executor kết thúc, `false` khi hết hạn chờ. |

`Future.get(timeout)` kiểm soát thời gian chờ của **luồng nhận kết quả**. Nếu cần giới hạn thời gian của tác vụ, hãy kết hợp với `cancel(true)`, cơ chế hợp tác với interrupt và timeout ở tài nguyên đang dùng. Những cơ chế này giải quyết các lớp khác nhau và nên được thiết kế nhất quán.

## 3. Một tác vụ: chờ có giới hạn và yêu cầu hủy

Giả sử một bước làm giàu bản ghi sử dụng executor đã tạo sẵn. Đoạn mã sau phân biệt rõ thành công, timeout, lỗi nghiệp vụ và gián đoạn của luồng điều phối.

```java
Future<String> future = executor.submit(() -> {
    // Mô phỏng lời gọi I/O có khả năng phản hồi interrupt.
    TimeUnit.SECONDS.sleep(3);
    return "ENRICHED";
});

try {
    String result = future.get(500, TimeUnit.MILLISECONDS);
    System.out.println("Kết quả: " + result);
} catch (TimeoutException e) {
    boolean cancelled = future.cancel(true);
    System.err.println("Quá thời hạn, đã yêu cầu hủy: " + cancelled);
} catch (ExecutionException e) {
    System.err.println("Tác vụ lỗi: " + e.getCause());
} catch (CancellationException e) {
    System.err.println("Kết quả đã bị hủy");
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
    System.err.println("Luồng điều phối bị ngắt");
}
```

*Đây là đoạn trích bên trong một phương thức có sẵn biến `executor` kiểu `ExecutorService` và các import tương ứng từ `java.util.concurrent`. Thành phần sở hữu executor có trách nhiệm đóng nó sau khi sử dụng.*

Diễn giải:

1. `submit` nhận tác vụ và trả về `Future<String>` ngay, kể cả lúc tác vụ vẫn đang nằm trong hàng đợi.
2. `get(500, MILLISECONDS)` chờ tối đa khoảng 500 ms **từ lúc gọi `get`**. Nếu không nhận được kết quả đúng hạn, nó ném `TimeoutException`.
3. `cancel(true)` yêu cầu hủy tác vụ. Nếu tác vụ đang ngủ bằng `sleep`, tín hiệu interrupt thường khiến nó ném `InterruptedException` rồi kết thúc.
4. Nếu tác vụ không kiểm tra interrupt hoặc đang chờ một API không thể ngắt, nó có thể tiếp tục chạy dù `cancel(true)` trả về `true`.
5. `ExecutionException.getCause()` cung cấp nguyên nhân lỗi phát sinh bên trong tác vụ. `CancellationException` biểu thị kết quả đã bị hủy, không phải lỗi nghiệp vụ thông thường.

**Điều kiện quan trọng:** Timeout chỉ ngăn caller chờ vô hạn. Nó **không** tự động rollback giao dịch, thu hồi kết nối, xóa bản ghi đã ghi hoặc vô hiệu hóa side effect của tác vụ nền.

## 4. Ví dụ hoàn chỉnh: timeout cho cả lô với `invokeAll`

Giả sử pipeline chuẩn hóa ba bản ghi song song. Toàn bộ lô có ngân sách 700 ms, tính cả thời gian các tác vụ chờ đến lượt. Dùng `invokeAll` có timeout giúp quản lý đồng bộ một nhóm `Callable` và tự yêu cầu hủy các tác vụ chưa xong khi hết thời gian.

Ví dụ chạy trên **Java 17 trở lên**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class BatchDeadlineDemo {
    record RawRow(String id, String value, long simulatedDelayMs) {}

    // Mô phỏng chuẩn hóa và gọi I/O qua các khoảng chờ ngắn.
    static String normalize(RawRow row) throws InterruptedException {
        long remaining = row.simulatedDelayMs();
        while (remaining > 0) {
            long slice = Math.min(remaining, 100);
            TimeUnit.MILLISECONDS.sleep(slice);
            remaining -= slice;
        }
        return row.id() + " -> "
                + row.value().trim().toUpperCase(Locale.ROOT);
    }

    static void closePool(ExecutorService pool) {
        pool.shutdown();
        try {
            if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = pool.shutdownNow();
                System.err.println("Chưa khởi chạy: " + neverStarted.size());

                if (!pool.awaitTermination(1, TimeUnit.SECONDS)) {
                    System.err.println("Pool chưa kết thúc; cần đối soát tác vụ");
                }
            }
        } catch (InterruptedException e) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        List<RawRow> input = List.of(
                new RawRow("r1", "  ha noi ", 100),
                new RawRow("r2", "  hue ", 300),
                new RawRow("r3", "  da nang ", 2_000)
        );

        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Callable<String>> jobs = new ArrayList<>();
        for (RawRow row : input) {
            jobs.add(() -> normalize(row));
        }

        try {
            // Một ngân sách chung cho toàn bộ danh sách.
            List<Future<String>> results =
                    pool.invokeAll(jobs, 700, TimeUnit.MILLISECONDS);

            // Future trả về theo thứ tự jobs, không phải thứ tự xong.
            for (int i = 0; i < results.size(); i++) {
                Future<String> future = results.get(i);
                if (future.isCancelled()) {
                    System.out.println(input.get(i).id() + " -> CANCELLED");
                    continue;
                }

                try {
                    // Các future không bị hủy đã hoàn tất khi invokeAll trả về.
                    System.out.println(future.get());
                } catch (ExecutionException e) {
                    System.err.println(input.get(i).id()
                            + " -> FAILED: " + e.getCause());
                } catch (CancellationException e) {
                    System.out.println(input.get(i).id() + " -> CANCELLED");
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Luồng điều phối bị gián đoạn");
        } finally {
            closePool(pool);
        }
    }
}
```

Với môi trường thông thường, bản ghi `r1` và `r2` được xử lý xong, trong khi `r3` bị hủy do cần 2 giây, dài hơn ngân sách 700 ms. Kết quả chỉ mang tính minh họa vì thời gian thực tế phụ thuộc lịch chạy và tải hệ thống. Khi phương thức `invokeAll` trả về vì hết thời hạn, nó yêu cầu hủy các tác vụ chưa hoàn thành; nếu tác vụ không đáp ứng interrupt, phần mã của nó có thể vẫn đang chạy.

Trong ví dụ, `sleep` phản hồi với interrupt. Khi làm việc thật với JDBC, HTTP, file hay socket, khả năng hủy phụ thuộc vào API; cần bổ sung timeout truy vấn, kết nối, đọc hoặc cơ chế đóng tài nguyên phù hợp. `invokeAll` **không** tự đóng executor: ví dụ gọi `closePool` trong `finally` để hoàn tất vòng đời.

## 5. Một deadline chung khác với nhiều timeout riêng lẻ

Nếu có năm tác vụ và lần lượt gọi `future.get(1, SECONDS)` cho từng tác vụ, tổng thời gian đợi có thể vượt nhiều giây. Mỗi lần gọi lại có tối đa một giây; chương trình không tự hiểu rằng *cả batch* chỉ được phép chạy một giây.

Khi không dùng `invokeAll`, có thể tính **thời gian còn lại** của deadline tại mỗi lần đợi:

```java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);

for (Future<String> future : futures) {
    long remainingNanos = deadline - System.nanoTime();
    if (remainingNanos <= 0) {
        future.cancel(true);
        continue;
    }

    try {
        String value = future.get(remainingNanos, TimeUnit.NANOSECONDS);
        consume(value);
    } catch (TimeoutException e) {
        future.cancel(true);
    }
}
```

Đoạn trích giả định có `futures`, hàm `consume` và xử lý `InterruptedException`, `ExecutionException`, `CancellationException` ở tầng bao ngoài. Với ứng dụng thực, **đừng chỉ hủy Future đang được duyệt**: khi deadline chung hết hạn, hãy yêu cầu hủy tất cả Future còn tồn đọng, đồng thời ghi nhận công việc cần đối soát.

Sử dụng `System.nanoTime()` để đo khoảng thời gian (elapsed time) vì nó phù hợp hơn đồng hồ ngày giờ có thể bị điều chỉnh. Không so sánh deadline tương đối bằng `System.currentTimeMillis()` khi mục tiêu là ngân sách thời lượng. Với deadline truyền qua nhiều dịch vụ, cần phối hợp thời gian còn lại với timeout ở HTTP client, cơ sở dữ liệu và quy tắc retry.

## 6. Hủy là yêu cầu hợp tác, không phải lệnh dừng tuyệt đối

### Tác vụ phản hồi interrupt

Đối với vòng lặp tính toán dài, kiểm tra cờ interrupt ở những ranh giới xử lý phù hợp. Đối với thao tác chờ như `sleep`, `wait` và nhiều phương thức chặn trong thư viện concurrent, bắt `InterruptedException`, dọn tài nguyên cần thiết rồi kết thúc hoặc truyền ngoại lệ lên trên.

```java
static long calculateChecksum(List<String> records)
        throws InterruptedException {
    long checksum = 0;
    for (String record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Batch đã được yêu cầu hủy");
        }
        checksum += record.hashCode();
    }
    return checksum;
}
```

Với tác vụ dạng `Runnable` không thể khai báo ném `InterruptedException` ra ngoài, có thể phục hồi cờ và thoát:

```java
Runnable poller = () -> {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            TimeUnit.MILLISECONDS.sleep(100);
            // Kiểm tra hoặc nhận một phần dữ liệu.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return;
        }
    }
};
```

Phương thức `Thread.interrupted()` (tĩnh) **đọc rồi xóa** cờ interrupt của luồng hiện tại; `Thread.currentThread().isInterrupted()` kiểm tra mà không xóa. Nếu vô tình xóa cờ, tác vụ có thể bỏ qua yêu cầu dừng từ executor.

### Khi nào `cancel(true)` có thể không ngắt được công việc?

- Tác vụ bỏ qua interrupt, chặn trên mã native hoặc một API I/O không phản hồi với interrupt.
- Tác vụ đã thực hiện side effect (ví dụ gửi HTTP POST, ghi một phần vào DB) trước khi caller yêu cầu hủy.
- `Future` đã được đánh dấu hủy, nhưng phần mã đang chạy vẫn chưa thoát hoặc đang dọn tài nguyên.
- Tác vụ đã hoàn thành ngay trước yêu cầu hủy, khiến `cancel` trả về `false`.

Đặt timeout **tại nơi phát sinh chờ I/O** (connection/read/request/query timeout), đóng tài nguyên khi thích hợp, và thiết kế giao dịch hoặc thao tác idempotent nếu một bản ghi có thể được xử lý lại.

**Không dùng** `Thread.stop()` để cưỡng bức kết thúc luồng: dừng bất ngờ có thể để dữ liệu chia sẻ trong trạng thái không nhất quán.

## 7. Kiểm tra tác vụ còn chạy: `Future`, executor và metric nghiệp vụ

Bốn trạng thái bên dưới không thể suy ra đầy đủ chỉ bằng `Future.isDone()`:

```mermaid
flowchart LR
    A[Đã gửi / chờ hàng đợi] --> B[Đang chạy]
    B --> C[Thành công]
    B --> D[Thất bại]
    A --> E[Đã yêu cầu hủy]
    B --> E
    E -.-> F[Có thể còn mã đang chạy]
    F --> G[Đã thoát thực sự]
```

### Đọc trạng thái `Future`

| `isDone()` | `isCancelled()` | Có thể kết luận |
| --- | --- | --- |
| `false` | `false` | Chưa có kết cục; có thể đang chờ hàng đợi **hoặc** đang thực thi. |
| `true` | `false` | Có kết cục: thành công hoặc thất bại; dùng `get()` để phân biệt. |
| `true` | `true` | Tương lai đã bị hủy; `get()` ném `CancellationException`. |
| `false` | `true` | Không phải tổ hợp trạng thái hợp lệ theo hợp đồng `Future`. |

`isDone() == true` không chứng minh dữ liệu đã ghi xuống hệ thống đích. Nếu tác vụ thất bại, `get()` ném `ExecutionException`; nếu bị hủy, ném `CancellationException`. Khi bị hủy, không thể kết luận luồng vật lý đã dừng chỉ dựa vào hai phương thức kiểm tra trên.

### Nhìn vào pool thực thi

Với `ThreadPoolExecutor`, có thể lấy các số liệu gần đúng:

```java
// Giả sử pool là một ThreadPoolExecutor đã được khởi tạo.
int running = pool.getActiveCount();
int queued = pool.getQueue().size();
long completed = pool.getCompletedTaskCount();
boolean stopping = pool.isShutdown();
boolean stopped = pool.isTerminated();
```

Đây là mã minh họa truy xuất số liệu, không phải chương trình độc lập. Các giá trị `getActiveCount()`, `getQueue().size()` và `getCompletedTaskCount()` là **ảnh chụp gần đúng**, có thể thay đổi ngay sau khi đọc. Không xây dựng điều kiện chính xác kiểu “`running == 0` nên toàn bộ batch đã được commit” dựa trên các bộ đếm này.

Nếu cần biết **bản ghi nào thực sự đang xử lý**, hãy theo dõi ID tác vụ, trạng thái, thời điểm bắt đầu và thời điểm kết thúc ở tầng ứng dụng. Một bộ đếm bao quanh phần thực thi trong `try/finally` phản ánh số đoạn mã đang chạy chính xác hơn `Future.isCancelled()`:

```java
AtomicInteger inProgress = new AtomicInteger();

Future<?> monitored = pool.submit(() -> {
    inProgress.incrementAndGet();
    try {
        processOneBatch();
    } finally {
        inProgress.decrementAndGet();
    }
});
```

Đoạn trích này cần import `java.util.concurrent.atomic.AtomicInteger` và giả định có `pool` cùng hàm `processOneBatch()`. Bộ đếm chỉ tăng khi tác vụ bắt đầu chạy, không đếm tác vụ đang xếp hàng; nên bổ sung metric số tác vụ đã nhận/chưa bắt đầu nếu cần quan sát toàn bộ backlog. Nếu xảy ra hủy trong lúc tác vụ vẫn đang chạy, `monitored.isCancelled()` có thể là `true` trong khi `inProgress.get()` vẫn dương.

Trong luồng dữ liệu liên tục, nên theo dõi thêm thời gian xếp hàng, timeout rate, cancellation rate, lỗi theo nguồn dữ liệu, độ trễ đầu ra và số batch chưa checkpoint. Những số liệu này có giá trị vận hành hơn việc chỉ biết executor còn bao nhiêu thread.

## 8. `CompletableFuture` và giới hạn thời gian

Khi ghép nhiều bước bất đồng bộ, `CompletableFuture` có hai phương thức hữu ích từ Java 9:

```java
CompletableFuture<String> timed =
        CompletableFuture.supplyAsync(() -> slowLookup(id), executor)
                .orTimeout(500, TimeUnit.MILLISECONDS);

CompletableFuture<String> fallback =
        CompletableFuture.supplyAsync(() -> slowLookup(id), executor)
                .completeOnTimeout("UNKNOWN", 500, TimeUnit.MILLISECONDS);
```

- `orTimeout` hoàn tất chính `CompletableFuture` bằng lỗi `TimeoutException` nếu chưa có kết quả đúng thời hạn. Khi gọi `join()`, lỗi thường được bọc trong `CompletionException`.
- `completeOnTimeout` hoàn tất `CompletableFuture` bằng giá trị dự phòng nếu quá hạn; nó phù hợp khi chính sách nghiệp vụ cho phép thiếu dữ liệu, ví dụ đánh dấu `UNKNOWN` để làm giàu sau.
- Cả hai cách **không đảm bảo tác vụ bên dưới được dừng**. Thêm nữa, `CompletableFuture.cancel(true)` không dùng tham số `mayInterruptIfRunning` để điều khiển interrupt tác vụ đang chạy. Đừng áp dụng máy móc kỳ vọng ngắt luồng từ `FutureTask` sang `CompletableFuture`.
- Hai lời gọi `supplyAsync` ở ví dụ trên tạo **hai tác vụ độc lập**; trong hệ thống thực, chọn một chiến lược phù hợp với một tác vụ cụ thể, thay vì gửi yêu cầu làm giàu trùng lặp.

Cần đặt timeout trên thư viện I/O thực thi `slowLookup` và giới hạn số tác vụ đồng thời. Nếu dùng `CompletableFuture` cho pipeline nhiều nhánh, còn phải quyết định cách lan truyền lỗi, hủy công việc còn dư và kiểm tra tất cả kết quả trước khi commit.

## 9. Hệ quả với batch, streaming và xử lý phân tán

| Bối cảnh | Cách áp dụng timeout/hủy | Việc phải đối soát |
| --- | --- | --- |
| **Batch ETL** | Một deadline cho lô; hủy công việc quá hạn; lưu checkpoint. | Bản ghi nào đã ghi thành công, thất bại hoặc cần chạy lại. |
| **Streaming** | Timeout cho mỗi sự kiện hoặc cửa sổ; giới hạn số tác vụ tồn đọng và backpressure. | Offset, watermark, trạng thái cửa sổ và chính sách xử lý sự kiện đến muộn. |
| **Join/làm giàu qua API** | Timeout request và fallback/retry có giới hạn; dừng yêu cầu không còn cần thiết. | Bản ghi thiếu enrichment, kết quả trả về muộn và lỗi phía nguồn ngoài. |
| **Xử lý phân tán** | Deadline xuyên các bước; cơ chế lease/heartbeat và hủy ở phía worker hoặc broker. | Công việc còn tồn tại trên node khác, retry và nguy cơ xử lý trùng. |

`Future.cancel(true)` trong một JVM không thể tự hủy tác vụ đã gửi tới tiến trình hoặc máy khác. Khi có message broker hay worker phân tán, cần giao thức riêng về hủy, lease, retry, dead-letter queue hoặc giám sát tác vụ mất kết nối. Giới hạn thời gian của caller không bảo đảm công việc ở node khác biến mất.

Đặc biệt với tác vụ ghi dữ liệu, “timeout” là một kết quả **chưa chắc đã biết thành công hay thất bại**: cơ sở dữ liệu có thể đã commit ngay trước khi mạng bị ngắt. Chính sách retry cần khóa idempotency hoặc khóa định danh bản ghi, transaction thích hợp và bước đối soát để tránh nhân đôi dữ liệu.

## 10. Quy trình xử lý khi tác vụ quá hạn

1. **Xác định ngân sách:** deadline của cả batch/request và timeout cho từng lần gọi I/O, bao gồm thời gian chờ hàng đợi.
2. **Ghi nhận timeout:** log ID lô/tác vụ, thời gian thực thi, loại nguồn dữ liệu và số lần retry; không đánh dấu thành công khi chưa xác minh kết quả.
3. **Yêu cầu hủy:** `cancel(true)` hoặc hủy ở tầng client phù hợp; tác vụ phải phản hồi interrupt và giải phóng tài nguyên.
4. **Kiểm tra phần còn chạy:** quan sát trạng thái `Future` cùng metric active task, hàng đợi và checkpoint; không lấy riêng `isCancelled()` để khẳng định đã dừng.
5. **Đối soát dữ liệu:** phân loại bản ghi đã commit, cần thử lại và chưa biết kết quả; áp dụng idempotency trước khi retry.
6. **Đóng có kiểm soát:** ngừng producer, `shutdown()` executor, `awaitTermination()` có hạn, rồi mới cân nhắc `shutdownNow()`. Xác minh `isTerminated()` khi cần chắc chắn luồng đã thoát.

### Các lỗi thường gặp

| Sai lầm | Nguyên nhân/hậu quả | Cách sửa |
| --- | --- | --- |
| Bắt `TimeoutException` rồi cho rằng tác vụ đã dừng | `get(timeout)` chỉ giới hạn chờ. | Yêu cầu hủy và timeout tại điểm I/O. |
| Xem `isDone()` là “thành công” | `isDone` cũng đúng khi lỗi/hủy. | Kiểm tra `isCancelled`, gọi `get` và xử lý ngoại lệ. |
| Dùng `cancel(true)` để cưỡng bức dừng | Interrupt phụ thuộc tác vụ hợp tác. | Viết điểm kiểm tra interrupt, timeout và cleanup. |
| Gọi nhiều `get(1, SECONDS)` trong một batch | Tổng độ trễ vượt deadline. | Dùng `invokeAll` có timeout hoặc tính ngân sách còn lại. |
| Hủy rồi retry ngay mọi tác vụ ghi dữ liệu | Side effect của lần trước có thể đã hoàn tất. | Đối soát/checkpoint và dùng idempotency. |
| Chỉ theo dõi `Future` mà bỏ qua hàng đợi | Không biết tác vụ chưa chạy hay đang chạy. | Thêm metric queue, active task và tracking theo ID. |
| Đóng executor trước khi worker xong việc | Công việc mới bị từ chối; các bước ghi kết quả còn dở. | Dừng producer và đóng theo trình tự có thời hạn. |

## 11. Tự kiểm tra bằng tình huống thực tế

**Tình huống A.** Hai tác vụ được gửi vào pool có một luồng. Tác vụ thứ nhất mất 3 giây, tác vụ thứ hai mất 100 ms. Caller gọi `get(500, MILLISECONDS)` trên Future thứ hai. Có thể timeout dù tác vụ thứ hai rất nhanh không?

**Có.** Nó có thể đang chờ trong hàng đợi, nên thời gian chờ bao gồm thời gian chưa được cấp luồng. Muốn kiểm soát độ trễ cuối cùng phải tính cả thời gian queue.

**Tình huống B.** `future.cancel(true)` trả về `true` và `future.isDone()` cũng `true`. Có được đóng kết nối đang được worker dùng và coi batch đã sạch tài nguyên chưa?

**Chưa đủ căn cứ.** Kết quả tương lai đã bị hủy, nhưng mã worker có thể vẫn đang hoạt động hoặc dọn dẹp. Cần xác minh việc thoát bằng cơ chế thích hợp như `awaitTermination` sau khi shutdown executor, theo dõi task đang chạy và kiểm soát sở hữu kết nối.

**Tình huống C.** Một lời gọi cập nhật dữ liệu trả về timeout từ server. Thử lại ngay có an toàn không?

**Không thể kết luận từ timeout.** Server có thể đã commit. Cần kiểm tra trạng thái thực tế hoặc dùng khóa idempotency, transaction và chính sách retry có giới hạn.

**Ghi nhớ:** Giới hạn thời gian kiểm soát **thời lượng chờ**, yêu cầu hủy kiểm soát **mong muốn dừng**, còn trạng thái `Future` và metric vận hành giúp kiểm tra **điều đã thực sự xảy ra**. Pipeline dữ liệu đáng tin cậy kết hợp cả ba với timeout I/O, điều tiết tải, checkpoint và đối soát kết quả.

