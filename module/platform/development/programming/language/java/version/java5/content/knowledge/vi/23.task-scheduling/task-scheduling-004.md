# scheduleWithFixedDelay và khoảng nghỉ sau khi hoàn tất

## 1. Lập lịch theo khoảng nghỉ sau mỗi lần chạy

Một số công việc nền cần lặp lại định kỳ: đồng bộ trạng thái, kiểm tra dữ liệu, làm mới cache, tổng hợp số liệu hoặc dọn tài nguyên tạm. Với các công việc này, khoảng thời gian mong muốn đôi khi được tính **sau khi lần chạy trước kết thúc**, thay vì tính từ thời điểm bắt đầu lần chạy trước.

Java cung cấp `ScheduledExecutorService.scheduleWithFixedDelay(...)` cho trường hợp đó. API này có từ Java 5 và vẫn được dùng trong Java hiện đại. Nó lập lịch lần chạy đầu tiên sau `initialDelay`; mỗi lần tiếp theo chỉ bắt đầu sau khi lần chạy trước kết thúc và đã chờ đủ `delay`.

Ví dụ, nếu tác vụ mất 3 giây và khoảng nghỉ cấu hình là 5 giây, lần chạy kế tiếp bắt đầu sau khi lần trước hoàn tất 5 giây. Khoảng cách giữa hai thời điểm bắt đầu vì vậy xấp xỉ 8 giây, chưa tính độ trễ lập lịch.

Sau bài học, bạn có thể:

- Giải thích chính xác mốc thời gian mà `scheduleWithFixedDelay` dùng để tính khoảng nghỉ.
- Phân biệt fixed delay với fixed rate.
- Hiểu đặc tính không chồng lấn của các lần thực thi cùng một tác vụ định kỳ.
- Xử lý exception để tác vụ không vô tình ngừng lặp.
- Hủy lịch, chờ scheduler kết thúc và quản lý vòng đời executor.
- Chọn kiểu lập lịch phù hợp với công việc nền trong hệ thống hiện đại.

## 2. API scheduleWithFixedDelay

Phương thức nằm trong `ScheduledExecutorService`:

```java
ScheduledFuture<?> scheduleWithFixedDelay(
        Runnable command,
        long initialDelay,
        long delay,
        TimeUnit unit);
```

Ý nghĩa tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `command` | Công việc được thực hiện định kỳ |
| `initialDelay` | Thời gian chờ trước lần thực thi đầu tiên |
| `delay` | Khoảng nghỉ giữa lúc một lần thực thi kết thúc và lần kế tiếp bắt đầu |
| `unit` | Đơn vị thời gian cho hai tham số thời gian |

`delay` phải lớn hơn 0; nếu không, lời gọi ném `IllegalArgumentException`. `initialDelay` thường được đặt bằng 0 hoặc một giá trị dương tùy thời điểm muốn bắt đầu công việc.

Giá trị trả về là `ScheduledFuture<?>`. Caller dùng nó để hủy chuỗi thực thi, kiểm tra trạng thái và truy vấn thời gian còn lại tới lần chạy kế tiếp khi implementation hỗ trợ.

### 2.1. Timeline của fixed delay

Giả sử:

- `initialDelay = 2 giây`.
- `delay = 5 giây`.
- Lần chạy thứ nhất mất 3 giây.
- Lần chạy thứ hai mất 1 giây.

```text
Thời gian (giây)   0       2       5       10      11      16
                   |-------|-------|-------|-------|-------|
Lần 1                      [--- chạy ---]
                                  <--- nghỉ 5 giây --->
Lần 2                                              [- chạy -]
                                                          <--- nghỉ 5 giây --->
Lần 3                                                              ...

Lần 1 bắt đầu: t = 2
Lần 1 kết thúc: t = 5
Lần 2 bắt đầu: t = 10
Lần 2 kết thúc: t = 11
Lần 3 bắt đầu: t = 16
```

Khoảng nghỉ được tính từ **thời điểm kết thúc**, không phải từ thời điểm bắt đầu. Nếu thời gian chạy thay đổi, khoảng cách giữa các lần bắt đầu cũng thay đổi theo.

Có thể mô tả gần đúng bằng công thức:

`T_start(n+1) = T_finish(n) + delay`

Trong thực tế, lần kế tiếp có thể bắt đầu muộn hơn một chút do scheduler, worker thread, tải CPU hoặc các tác vụ khác. `delay` là khoảng nghỉ tối thiểu theo lịch, không phải cam kết thời gian bắt đầu chính xác đến từng mili giây.

## 3. Ví dụ cơ bản với ScheduledExecutorService

Ví dụ sau chạy tác vụ kiểm tra định kỳ. Mỗi lần kiểm tra kết thúc, scheduler chờ 5 giây rồi mới bắt đầu lần tiếp theo:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class FixedDelayDemo {
    public static void main(String[] args) throws InterruptedException {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(1);

        ScheduledFuture<?> handle = scheduler.scheduleWithFixedDelay(
                new Runnable() {
                    @Override
                    public void run() {
                        long startedAt = System.currentTimeMillis();
                        System.out.println("Check started: " + startedAt);

                        performCheck();

                        System.out.println("Check finished: "
                                + System.currentTimeMillis());
                    }
                },
                0,
                5,
                TimeUnit.SECONDS);

        try {
            // Ứng dụng tiếp tục công việc khác trong thời gian scheduler chạy.
            Thread.sleep(20_000);
        } finally {
            handle.cancel(false);
            scheduler.shutdown();
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }

    private static void performCheck() {
        // Đọc trạng thái hoặc thực hiện một lần kiểm tra ngắn.
    }
}
```

Đây là ví dụ độc lập. Trong ứng dụng server, scheduler thường được tạo ở tầng quản lý vòng đời và được đóng khi service dừng; không nên tạo một scheduler mới cho mỗi request.

`Executors.newScheduledThreadPool(1)` tạo scheduler có một worker. Một tác vụ định kỳ không chạy đồng thời với chính lần chạy trước của nó; nếu tác vụ mất nhiều thời gian, lần tiếp theo vẫn chờ đủ `delay` sau khi lần hiện tại kết thúc.

## 4. Khác biệt giữa fixed delay và fixed rate

Java cung cấp hai phương thức định kỳ thường được so sánh:

- `scheduleWithFixedDelay`: tính khoảng nghỉ từ lúc lần chạy trước kết thúc.
- `scheduleAtFixedRate`: lập lịch theo các mốc thời gian cách nhau một chu kỳ cố định tính từ lịch bắt đầu ban đầu.

| Tiêu chí | `scheduleWithFixedDelay` | `scheduleAtFixedRate` |
| --- | --- | --- |
| Mốc tính lần kế tiếp | Kết thúc lần chạy trước | Mốc lịch của chu kỳ |
| Khoảng nghỉ sau khi hoàn tất | Giữ đủ `delay` | Không nhất thiết giữ đủ khoảng nghỉ |
| Khi tác vụ chạy lâu hơn chu kỳ | Lần sau bắt đầu sau khi lần hiện tại kết thúc và chờ thêm delay | Lần sau có thể bắt đầu muộn ngay sau lần trước để tiến gần lịch, không chạy chồng lấn |
| Khoảng cách giữa hai lần bắt đầu | Thời gian chạy thực tế + delay + độ trễ lập lịch | Hướng tới chu kỳ cố định, có thể bị trễ khi task chạy lâu |
| Phù hợp | Polling, kiểm tra trạng thái, công việc cần thời gian nghỉ sau mỗi lần | Đồng bộ theo nhịp, lấy mẫu hoặc tác vụ cần mốc lịch đều |

Ví dụ cùng một công việc mất 4 giây, cấu hình chu kỳ/khoảng nghỉ là 5 giây:

```text
Fixed delay:
Lần 1: [---- 4s ----] <--- nghỉ 5s ---> [---- lần 2 bắt đầu
Khoảng cách start gần 9s

Fixed rate:
Lịch mục tiêu: t=0, t=5, t=10, t=15, ...
Lần 1: [---- 4s ----]
Lần 2:      [---- 4s ----]
Lần 3:           [---- 4s ----]
```

Sơ đồ fixed rate chỉ minh họa khi task chạy ngắn hơn chu kỳ. Nếu task mất 7 giây trong khi chu kỳ là 5 giây, lần chạy kế tiếp không chạy song song với lần hiện tại; nó có thể bắt đầu muộn ngay sau khi lần trước kết thúc vì mốc lịch đã trôi qua.

**Quy tắc chọn:** nếu yêu cầu nghiệp vụ nói “chờ N giây sau khi xử lý xong rồi mới kiểm tra lại”, dùng fixed delay. Nếu yêu cầu nói “cố gắng chạy tại các mốc cách nhau N giây”, cân nhắc fixed rate.

## 5. Các lần chạy của cùng một tác vụ không chồng lấn

Theo hợp đồng `ScheduledExecutorService`, các lần thực thi liên tiếp của cùng một tác vụ định kỳ không chồng lấn. Nếu lần chạy trước chưa kết thúc, lần tiếp theo không bắt đầu đồng thời.

Điều này vẫn đúng khi scheduler có nhiều worker. Một tác vụ định kỳ cụ thể không chạy song song với chính nó, nhưng các tác vụ định kỳ khác nhau có thể chạy đồng thời trên những worker khác nhau.

Ví dụ:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(4);

scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                refreshOneCache();
            }
        },
        0, 10, TimeUnit.SECONDS);

scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                collectMetrics();
            }
        },
        0, 10, TimeUnit.SECONDS);
```

Hai tác vụ `refreshOneCache` và `collectMetrics` có thể chạy đồng thời. Tuy nhiên, hai lần chạy của riêng `refreshOneCache` không chồng lấn nhau; tương tự với `collectMetrics`.

### 5.1. Quan hệ happens-before giữa các lần chạy

Hợp đồng `ScheduledExecutorService` còn quy định các hiệu ứng của một lần thực thi tác vụ định kỳ xảy ra trước (happens-before) các hiệu ứng của lần thực thi tiếp theo. Vì vậy, trạng thái được cập nhật trong lần chạy trước có thể được lần chạy tiếp theo quan sát theo hợp đồng bộ nhớ này.

Không nên suy ra rằng mọi luồng khác trong ứng dụng cũng tự động được đồng bộ. Nếu một luồng ngoài scheduler đọc hoặc sửa cùng trạng thái, cần cơ chế đồng bộ thích hợp cho tương tác đó.

### 5.2. Worker thread có thể thay đổi giữa các lần chạy

Không nên dựa vào giả định một tác vụ định kỳ luôn chạy trên cùng một worker thread. Scheduler có thể chọn worker khác cho lần tiếp theo, đặc biệt khi pool có nhiều worker hoặc worker trước kết thúc bất thường. Hợp đồng không chồng lấn và happens-before mới là cơ sở để lập luận, không phải thread identity.

## 6. Exception có thể làm dừng toàn bộ chuỗi định kỳ

Đây là điểm dễ bỏ sót khi dùng `scheduleWithFixedDelay`: **nếu một lần thực thi ném exception, các lần thực thi tiếp theo bị ngăn lại**. Future đại diện chuỗi tác vụ kết thúc bất thường; nó không tiếp tục lặp như thể lần lỗi chưa xảy ra.

Ví dụ rủi ro:

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                refreshCache(); // RuntimeException thoát ra sẽ dừng các lần sau
            }
        },
        0, 30, TimeUnit.SECONDS);
```

Nếu `refreshCache()` có thể ném exception tạm thời, tác vụ sẽ không tự chạy lại ở chu kỳ kế tiếp sau khi exception thoát khỏi `run()`.

### 6.1. Xử lý lỗi có chủ đích trong Runnable

Nếu nghiệp vụ cho phép tiếp tục thử ở lần sau, hãy bắt và xử lý những exception dự kiến ngay trong tác vụ:

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                try {
                    refreshCache();
                } catch (TransientServiceException ex) {
                    logger.warn("Cache refresh failed; will retry next cycle", ex);
                }
            }
        },
        0, 30, TimeUnit.SECONDS);
```

`TransientServiceException` và `logger` là kiểu/lời gọi minh họa của ứng dụng. Chỉ bắt các loại lỗi mà ứng dụng có chính sách phục hồi rõ ràng. Không nên bắt `Throwable` rồi bỏ qua mọi lỗi, vì điều đó có thể che giấu lỗi nghiêm trọng như `OutOfMemoryError` hoặc lỗi bất biến của chương trình.

Nếu lỗi không thể phục hồi, có thể để exception thoát ra để chuỗi định kỳ kết thúc, đồng thời theo dõi trạng thái Future và phát cảnh báo cho hệ thống giám sát.

### 6.2. Quan sát lỗi qua ScheduledFuture

Với tác vụ định kỳ, `ScheduledFuture.get()` thường không trả về sau một lần chạy thành công; nó chờ cho đến khi chuỗi định kỳ bị hủy hoặc kết thúc bất thường. Nếu một lần chạy ném exception, gọi `get()` sau đó sẽ ném `ExecutionException` chứa nguyên nhân.

Ví dụ kiểm tra sau khi Future đã hoàn tất:

```java
if (future.isDone() && !future.isCancelled()) {
    try {
        future.get();
    } catch (ExecutionException ex) {
        logger.error("Periodic task stopped", ex.getCause());
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
}
```

Đây là cách minh họa quan sát một Future đã kết thúc. Không gọi `get()` trên một tác vụ định kỳ đang hoạt động ở luồng điều phối nếu luồng đó còn cần tiếp tục; lời gọi có thể chặn vô thời hạn vì chuỗi chưa kết thúc.

## 7. Hủy lịch định kỳ

`scheduleWithFixedDelay` trả về `ScheduledFuture<?>`. Dùng `cancel(...)` khi không còn cần tác vụ:

- `cancel(false)` ngăn các lần chạy tương lai; nếu một lần đang chạy, nó được phép hoàn tất.
- `cancel(true)` yêu cầu interrupt nếu lần chạy hiện tại đang thực thi trên một worker mà implementation có thể interrupt.
- `isCancelled()` cho biết Future đã bị hủy.
- `isDone()` trả về true khi Future đã kết thúc, kể cả do hủy hoặc do exception.

Ví dụ:

```java
ScheduledFuture<?> refreshHandle =
        scheduler.scheduleWithFixedDelay(
                new Runnable() {
                    @Override
                    public void run() {
                        refreshCache();
                    }
                },
                0, 1, TimeUnit.MINUTES);

// Khi service dừng:
boolean cancelled = refreshHandle.cancel(false);
System.out.println("Cancellation accepted: " + cancelled);
```

Nếu tác vụ có thể chạy lâu và cần phản hồi `cancel(true)`, code bên trong phải hợp tác với interrupt. Không dùng interrupt như một cơ chế rollback các thao tác đã thực hiện.

### 7.1. Hủy không đồng nghĩa tác vụ đã dừng hoàn toàn

`cancel(false)` có thể đánh dấu Future bị hủy trong khi lần chạy hiện tại vẫn tiếp tục. `cancel(true)` gửi yêu cầu interrupt nhưng task có thể không phản hồi. Nếu cần chắc chắn tài nguyên đã được giải phóng, ứng dụng phải chờ task/executor kết thúc theo quy trình lifecycle và thiết kế tác vụ có khả năng dừng hợp tác.

## 8. Dừng ScheduledExecutorService đúng cách

Scheduler là một `ExecutorService`, vì vậy cần quản lý vòng đời giống các executor khác:

1. Hủy từng lịch định kỳ nếu ứng dụng quản lý handle riêng.
2. Gọi `shutdown()` để ngừng nhận lịch mới và bắt đầu orderly shutdown.
3. Chờ `awaitTermination()` trong thời hạn.
4. Nếu quá thời hạn, gọi `shutdownNow()` để yêu cầu dừng sớm.
5. Xử lý interrupt đúng cách ở luồng điều phối.

Ví dụ:

```java
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public final class SchedulerLifecycle {
    private SchedulerLifecycle() {
    }

    public static void stop(ScheduledExecutorService scheduler) {
        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
                if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Scheduler did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Với `ScheduledThreadPoolExecutor`, mặc định các tác vụ định kỳ đang tồn tại không tiếp tục chạy sau `shutdown()`, trong khi các tác vụ delayed một lần có chính sách mặc định khác. Có thể cấu hình các policy như `setContinueExistingPeriodicTasksAfterShutdownPolicy(...)` và `setExecuteExistingDelayedTasksAfterShutdownPolicy(...)` nếu ứng dụng thật sự cần thay đổi hành vi. Hãy cấu hình policy trước khi bắt đầu shutdown và đọc rõ tác động tới thời gian kết thúc của executor.

Không gọi `shutdown()` trên scheduler được chia sẻ hoặc được inject từ bên ngoài nếu thành phần hiện tại không sở hữu vòng đời của nó.

## 9. Chọn delay phù hợp với công việc

Fixed delay phù hợp khi công việc cần một khoảng nghỉ sau mỗi lần hoàn thành:

- Poll một hệ thống bên ngoài, không muốn gọi lại ngay sau khi request trước vừa kết thúc.
- Kiểm tra tình trạng dịch vụ theo nhịp “xử lý xong, nghỉ, rồi kiểm tra tiếp”.
- Làm mới cache sau khi hoàn tất một lượt refresh.
- Dọn dữ liệu tạm, trong đó thời gian xử lý phụ thuộc lượng dữ liệu mỗi lần.

Fixed delay không tự bảo đảm thời điểm chạy chính xác. Nếu yêu cầu là chạy vào 00:00, 00:05, 00:10 theo đồng hồ thực, nên dùng cơ chế lập lịch theo thời gian thực hoặc scheduler chuyên dụng có hiểu biết về timezone, lịch ngày nghỉ và thay đổi đồng hồ. Không biến fixed delay thành cron bằng cách giả định chu kỳ bắt đầu sẽ khớp đồng hồ.

### 9.1. Chọn delay theo tải và giới hạn dịch vụ

Khoảng nghỉ quá ngắn có thể làm hệ thống bên ngoài bị gọi liên tục; quá dài có thể làm trạng thái cập nhật chậm. Khi chọn delay, cân nhắc:

- Thời gian xử lý trung bình và trường hợp xấu nhất.
- Rate limit và quota của dịch vụ phụ thuộc.
- Số instance ứng dụng cùng chạy lịch.
- Backoff khi lỗi tạm thời.
- Tính idempotent của công việc nếu một instance khởi động lại.

Nếu nhiều instance cùng chạy một lịch, mỗi instance có scheduler riêng và có thể cùng thực hiện công việc. `scheduleWithFixedDelay` chỉ quản lý lịch bên trong executor đó; nó không phải distributed lock hay cơ chế leader election. Công việc cần chạy đúng một lần trên toàn cụm phải dùng điều phối phân tán hoặc một hệ thống scheduler có bảo đảm tương ứng.

## 10. Ví dụ tổng hợp: refresh định kỳ có xử lý lỗi và hủy

Ví dụ sau tạo một scheduler, refresh cache theo fixed delay, ghi nhận lỗi dự kiến để lần sau tiếp tục và đóng scheduler khi ứng dụng kết thúc:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class CacheRefreshService {
    private final ScheduledExecutorService scheduler =
            Executors.newScheduledThreadPool(1);

    private ScheduledFuture<?> refreshHandle;

    public void start() {
        refreshHandle = scheduler.scheduleWithFixedDelay(
                new Runnable() {
                    @Override
                    public void run() {
                        try {
                            refresh();
                        } catch (TemporaryRefreshException ex) {
                            logFailure(ex);
                            // Lỗi tạm thời đã được xử lý; lịch tiếp tục.
                        }
                    }
                },
                0,
                30,
                TimeUnit.SECONDS);
    }

    public void stop() {
        if (refreshHandle != null) {
            refreshHandle.cancel(false);
        }

        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
                if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Scheduler did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void refresh() throws TemporaryRefreshException {
        // Đọc nguồn dữ liệu và tạo snapshot cache mới.
    }

    private void logFailure(Exception ex) {
        System.err.println("Refresh failed: " + ex.getMessage());
    }

    private static final class TemporaryRefreshException extends Exception {
        private static final long serialVersionUID = 1L;
    }
}
```

Đây là cấu trúc minh họa; phương thức `start()` trong ứng dụng thật nên được bảo vệ để không vô tình lập lịch cùng công việc nhiều lần. Nếu service có thể start/stop lặp lại, cần quy định rõ trạng thái lifecycle và cách tạo lại scheduler sau khi executor đã shutdown.

## 11. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm fixed delay là thời gian giữa hai lần bắt đầu | Chu kỳ thực tế dài hơn dự kiến vì còn thời gian chạy | Tính từ lúc lần trước kết thúc |
| Dùng fixed delay cho lịch theo giờ cố định | Thời điểm chạy trôi theo thời gian xử lý | Chọn fixed rate hoặc scheduler theo lịch thời gian phù hợp |
| Cho rằng nhiều worker làm cùng một periodic task chạy chồng lấn | Hiểu sai hợp đồng định kỳ | Cùng một task không overlap; các task khác nhau vẫn có thể song song |
| Để RuntimeException thoát khỏi run() | Các lần chạy sau bị suppressed | Xử lý lỗi dự kiến trong task, giám sát lỗi không phục hồi |
| Gọi Future.get() trên periodic task đang chạy | Luồng gọi có thể bị chặn đến khi chuỗi kết thúc | Chỉ get khi cần chờ chuỗi kết thúc hoặc quan sát lỗi sau khi done |
| Hủy Future rồi giả định worker đã dừng | Lần chạy hiện tại có thể vẫn tiếp tục | Dùng interrupt hợp tác và chờ lifecycle khi cần |
| Nghĩ shutdown() luôn tiếp tục lịch định kỳ | Policy mặc định của ScheduledThreadPoolExecutor không tiếp tục periodic task sau shutdown | Kiểm tra/cấu hình shutdown policy rõ ràng |
| Mỗi instance ứng dụng cùng chạy một lịch và nghĩ chỉ có một lần toàn cụm | Công việc có thể chạy trùng giữa các instance | Dùng distributed coordination nếu cần single execution |

## 12. Bài tập tự kiểm tra

1. Một tác vụ mất 4 giây và dùng `scheduleWithFixedDelay` với `delay = 6 giây`. Ước lượng khoảng cách giữa hai lần bắt đầu khi không có độ trễ lập lịch.
2. Đổi cùng ví dụ sang `scheduleAtFixedRate`. Nếu lần chạy mất 8 giây trong khi chu kỳ là 6 giây, giải thích cách các lần chạy tiếp theo được xử lý mà không chồng lấn.
3. Viết một `Runnable` có thể ném exception. Quan sát điều gì xảy ra với các lần định kỳ tiếp theo khi exception thoát khỏi `run()`.
4. Bổ sung xử lý exception dự kiến để lịch tiếp tục, đồng thời không bắt `Throwable` một cách tổng quát.
5. Giữ `ScheduledFuture<?>`, gọi `cancel(false)` trong lúc task đang chạy. Phân biệt việc ngăn lần tiếp theo với việc lần hiện tại hoàn tất.
6. Dùng scheduler có hai worker và đăng ký hai tác vụ định kỳ. Giải thích tác vụ nào có thể chạy song song và tác vụ nào không overlap với chính nó.
7. Một ứng dụng chạy ba replica. Vì sao mỗi replica dùng `scheduleWithFixedDelay` vẫn có thể thực hiện cùng công việc ba lần?
8. Thiết kế lifecycle start/stop cho một service có scheduler, bảo đảm không đăng ký lịch trùng và không shutdown executor do thành phần khác sở hữu.

## 13. Nguyên tắc áp dụng trong Java hiện đại

- Chọn `scheduleWithFixedDelay` khi khoảng nghỉ phải bắt đầu **sau khi công việc hoàn tất**.
- Dùng `scheduleAtFixedRate` khi cần bám theo nhịp thời gian cố định và chấp nhận xử lý độ trễ lịch.
- Không giả định các lần chạy cùng một task chồng lấn; nhưng vẫn đồng bộ trạng thái nếu luồng bên ngoài cùng truy cập.
- Xử lý exception dự kiến bên trong `Runnable`, vì exception thoát ra sẽ ngăn các lần chạy tiếp theo.
- Giữ `ScheduledFuture` để hủy lịch và quan sát trạng thái.
- Dừng scheduler theo đúng quyền sở hữu, chờ có giới hạn và có chính sách fallback.
- Nếu cần lịch duy nhất trên nhiều instance hoặc lịch theo giờ/ngày cụ thể, dùng cơ chế điều phối phù hợp thay vì dựa riêng vào fixed delay.

## Tài liệu tham khảo

- [Java SE 25 API – ScheduledExecutorService.scheduleWithFixedDelay](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html#scheduleWithFixedDelay(java.lang.Runnable,long,long,java.util.concurrent.TimeUnit)) — định nghĩa khoảng nghỉ từ lúc kết thúc lần chạy trước tới khi bắt đầu lần tiếp theo.
- [Java SE 25 API – ScheduledExecutorService.scheduleAtFixedRate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html#scheduleAtFixedRate(java.lang.Runnable,long,long,java.util.concurrent.TimeUnit)) — lịch theo chu kỳ cố định.
- [Java SE 25 API – ScheduledFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html) — Future cho tác vụ được lập lịch.
- [Java SE 25 API – ScheduledThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html) — thực thi tác vụ định kỳ, xử lý exception và shutdown policies.
- [Java SE 25 API – ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — quản lý vòng đời và chờ executor kết thúc.
