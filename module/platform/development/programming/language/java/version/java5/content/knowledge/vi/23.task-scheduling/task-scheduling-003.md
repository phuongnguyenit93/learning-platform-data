# `scheduleAtFixedRate` và chu kỳ tính từ mốc dự kiến

`ScheduledExecutorService.scheduleAtFixedRate(...)` dùng để chạy một tác vụ định kỳ theo **mốc bắt đầu dự kiến**. Sau lần chạy đầu tiên, các lần chạy tiếp theo được lập lịch theo nhịp cố định: mốc dự kiến lần sau bằng mốc dự kiến lần trước cộng với `period`. Vì vậy, chu kỳ không được tính lại từ thời điểm task vừa kết thúc.

Đặc điểm này phù hợp với công việc cần nhịp thời gian ổn định, chẳng hạn lấy mẫu định kỳ, phát heartbeat, cập nhật số liệu theo chu kỳ hoặc kiểm tra trạng thái theo lịch. Tuy nhiên, fixed-rate không phải hệ thống thời gian thực: nếu một lần chạy lâu hơn chu kỳ, lần kế tiếp bị trễ và có thể bắt đầu ngay sau khi lần trước kết thúc; cùng một periodic task không chạy chồng lấn với chính nó.

Bài thuộc chương **Lập lịch tác vụ** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào hợp đồng API còn dùng trong Java hiện đại, cách tính mốc thời gian, so sánh với fixed-delay, xử lý lỗi và hủy tác vụ định kỳ an toàn.

## 1. `scheduleAtFixedRate` hoạt động như thế nào?

Chữ ký API:

```java
ScheduledFuture<?> scheduleAtFixedRate(
    Runnable command,
    long initialDelay,
    long period,
    TimeUnit unit
);
```

Các tham số:

- `command`: tác vụ sẽ được thực thi lặp lại.
- `initialDelay`: thời gian chờ trước lần chạy đầu tiên.
- `period`: khoảng thời gian giữa các **mốc bắt đầu dự kiến** liên tiếp.
- `unit`: đơn vị của `initialDelay` và `period`.

`period` phải **lớn hơn 0**. Nếu truyền giá trị bằng hoặc nhỏ hơn 0, API ném `IllegalArgumentException`.

Ví dụ:

```java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

ScheduledFuture<?> heartbeat = scheduler.scheduleAtFixedRate(
    () -> System.out.println("heartbeat"),
    2,
    5,
    TimeUnit.SECONDS
);
```

Task bắt đầu sau khoảng 2 giây. Các mốc bắt đầu dự kiến tiếp theo cách nhau 5 giây, tính theo lịch fixed-rate đã thiết lập. `scheduleAtFixedRate` trả về `ScheduledFuture<?>` để caller theo dõi hoặc hủy chu kỳ.

## 2. Chu kỳ được tính từ mốc dự kiến, không phải từ lúc task kết thúc

Giả sử:

- `initialDelay = 2` giây.
- `period = 5` giây.
- Mỗi lần thực thi mất khoảng 2 giây.

Timeline dự kiến:

```text
Thời gian (giây):  0    2    4    7    9    12
                   |    |    |    |    |     |
                   tạo  run1 kết thúc
                        run1      run2 kết thúc
                                  run2       run3

Mốc bắt đầu dự kiến: 2, 7, 12, 17, ...
```

Lần chạy đầu bắt đầu tại mốc dự kiến 2. Lần tiếp theo được lên lịch tại mốc 7, rồi 12, 17... Nếu task kết thúc trước mốc tiếp theo, worker chờ đến mốc đó.

Có thể mô tả bằng công thức:

\[
T_n = T_0 + n \times P
\]

Trong đó:

- `T_0` là mốc bắt đầu dự kiến của lần đầu.
- `P` là chu kỳ `period`.
- `T_n` là mốc bắt đầu dự kiến của lần thứ `n` (với lần đầu tương ứng `n = 0`).

Các mốc này là lịch mục tiêu tương đối do scheduler quản lý. Thời điểm thực thi thực tế còn phụ thuộc thời lượng task, worker sẵn sàng và tải của hệ thống.

## 3. Timeline khi task chạy lâu hơn chu kỳ

Đây là điểm quan trọng nhất khi chọn fixed-rate. Giả sử `period = 5` giây nhưng mỗi lần task mất 7 giây:

```text
Mốc dự kiến:  0       5       10      15      20
              |-------|-------|-------|-------|

Thực tế:
Run 1:        [----------- 7s -----------]
Run 2:                                  [----------- 7s -----------]
Run 3:                                                                  ...

             bắt đầu 0                 bắt đầu khoảng 7
```

Mốc lần chạy thứ hai (5 giây) đã đến trong khi lần đầu vẫn chạy. Scheduler **không chạy chồng lần thứ hai lên lần thứ nhất**. Khi lần đầu kết thúc, lần tiếp theo có thể bắt đầu ngay vì mốc dự kiến của nó đã trễ.

Nếu task liên tục mất nhiều thời gian hơn `period`, các lần chạy có thể nối tiếp gần như không có thời gian nghỉ. Điều này thường được gọi là hiện tượng chạy bù/catch-up theo lịch fixed-rate. API không tự bỏ qua tất cả các mốc đã trễ để chỉ chạy một lần mới nhất.

Hệ quả:

- Một task định kỳ có thể chiếm worker gần như liên tục.
- Những task khác dùng chung scheduler có thể bị trễ nếu không còn worker rảnh.
- Tăng số worker có thể giúp task độc lập khác có cơ hội chạy, nhưng **không làm cùng một periodic task chạy song song với chính nó**.
- Nếu công việc không cần bám mốc bắt đầu cố định và cần nghỉ đủ một khoảng sau mỗi lần chạy, fixed-delay thường phù hợp hơn.

## 4. Không có overlap giữa hai lần chạy của cùng một periodic task

Theo hợp đồng của `ScheduledExecutorService`, các lần thực thi liên tiếp của cùng một task định kỳ không chồng lấn. Ngoài ra, hiệu ứng của lần thực thi trước happens-before hiệu ứng của lần tiếp theo, kể cả khi scheduler dùng các worker thread khác nhau cho hai lần chạy.

Ví dụ:

```java
AtomicInteger running = new AtomicInteger();
AtomicInteger maxRunning = new AtomicInteger();

Runnable task = () -> {
    int current = running.incrementAndGet();
    maxRunning.accumulateAndGet(current, Math::max);
    try {
        doWork();
    } finally {
        running.decrementAndGet();
    }
};
```

Với một `Runnable` được đăng ký định kỳ đúng một lần, `maxRunning` không vượt quá 1 chỉ vì các lần chạy của chính registration đó. Tuy nhiên, nếu đăng ký cùng logic thành **hai periodic task riêng biệt**, hai registration có thể chạy đồng thời trên các worker khác nhau.

Không nên nhầm bảo đảm này với việc toàn bộ dữ liệu mà task truy cập đều tự động thread-safe. Một periodic task vẫn có thể chia sẻ trạng thái với request thread, task khác hoặc component khác; những truy cập đó cần cơ chế đồng bộ riêng.

## 5. Ví dụ chạy định kỳ và hủy bằng `ScheduledFuture`

Ví dụ hoàn chỉnh:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class FixedRateDemo {
    public static void main(String[] args) throws InterruptedException {
        ScheduledExecutorService scheduler =
            Executors.newScheduledThreadPool(1);

        AtomicInteger sequence = new AtomicInteger();

        ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
            () -> {
                int number = sequence.incrementAndGet();
                System.out.println(
                    "Run " + number + " at " + System.nanoTime()
                );
            },
            1,
            3,
            TimeUnit.SECONDS
        );

        try {
            // Phần ứng dụng khác tiếp tục hoạt động.
            Thread.sleep(10_000);
        } finally {
            periodic.cancel(false);
            scheduler.shutdown();
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
```

Ví dụ dùng `nanoTime()` để quan sát thời gian trôi qua trong cùng một lần chạy. Giá trị trả về không phải ngày giờ lịch và không nên hiển thị như timestamp tuyệt đối.

`periodic.cancel(false)` ngăn các lần chạy tương lai. Nếu một lần chạy đang thực thi, `false` có nghĩa không yêu cầu interrupt lần chạy đó; nó có thể hoàn tất bình thường. Sau đó scheduler được shutdown và chờ kết thúc có giới hạn.

Nếu cần yêu cầu interrupt lần đang chạy, có thể dùng `cancel(true)`. Task vẫn phải hợp tác với interrupt và giải phóng tài nguyên đúng cách.

## 6. So sánh fixed-rate với fixed-delay

Java cung cấp hai cách lập lịch lặp lại thường dùng:

- `scheduleAtFixedRate`: chu kỳ tính theo mốc bắt đầu dự kiến.
- `scheduleWithFixedDelay`: khoảng delay được tính từ lúc một lần thực thi kết thúc đến lúc lần tiếp theo bắt đầu.

| Tiêu chí | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Mốc tính chu kỳ | Mốc bắt đầu dự kiến theo lịch cố định | Thời điểm kết thúc lần trước |
| Khi task mất ít thời gian hơn chu kỳ | Chờ đến mốc bắt đầu kế tiếp | Chờ đủ delay sau khi task kết thúc |
| Khi task mất lâu hơn khoảng thời gian | Các mốc có thể bị trễ; lần sau có thể chạy ngay sau khi lần trước kết thúc | Luôn chờ đủ delay sau khi lần trước kết thúc |
| Nhịp chạy thực tế | Cố bám nhịp cố định | Chu kỳ thực tế = thời lượng task + delay |
| Dùng khi | Nhịp lấy mẫu/heartbeat cần bám lịch | Polling hoặc công việc cần nghỉ sau mỗi lần chạy |

Ví dụ cùng task mất 2 giây:

```text
Fixed-rate, period = 5s:
Start: 0, 5, 10, 15, 20, ...

Fixed-delay, delay = 5s:
Start: 0, 7, 14, 21, 28, ...
       |--2s--|--5s delay--|
```

Nếu thời lượng task thay đổi, fixed-delay giữ khoảng nghỉ sau mỗi lần hoàn tất. Fixed-rate giữ nhịp mục tiêu; thời gian nghỉ thực tế thay đổi theo thời lượng task và độ trễ.

Không chọn fixed-rate chỉ vì muốn “chạy mỗi 5 giây”. Hãy xác định yêu cầu là **mỗi 5 giây tính từ mốc lịch** hay **nghỉ 5 giây sau khi xử lý xong**.

## 7. Ngoại lệ không được xử lý sẽ dừng các lần chạy tiếp theo

Nếu một lần thực thi của periodic task kết thúc bằng exception, các lần chạy tiếp theo của registration đó bị suppress (không tiếp tục chạy). Đây là nguyên nhân phổ biến khiến job định kỳ chạy một lần rồi im lặng.

Ví dụ:

```java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
    () -> {
        refreshCache(); // Nếu ném RuntimeException, chu kỳ bị dừng.
    },
    0,
    1,
    TimeUnit.MINUTES
);
```

Nếu `refreshCache()` ném exception không được xử lý, periodic future hoàn tất bất thường. Có thể quan sát bằng:

```java
if (future.isDone()) {
    try {
        future.get();
    } catch (ExecutionException e) {
        logger.error("Periodic task đã dừng do lỗi", e.getCause());
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    } catch (CancellationException e) {
        logger.info("Periodic task đã bị hủy");
    }
}
```

`isDone()` sẽ là `true` khi periodic computation bị hủy hoặc kết thúc bất thường. Khi chu kỳ còn hoạt động bình thường, `Future.get()` không trả về kết quả bình thường vì task định kỳ chưa hoàn tất.

Nếu muốn scheduler tiếp tục ở chu kỳ sau khi gặp lỗi có thể phục hồi, hãy xử lý lỗi **bên trong task**:

```java
Runnable safeRefresh = () -> {
    try {
        refreshCache();
    } catch (RecoverableRefreshException e) {
        logger.warn("Lần refresh này thất bại, sẽ thử ở chu kỳ tiếp theo", e);
    }
};
```

Chỉ bắt những lỗi mà ứng dụng thực sự biết cách xử lý. Không nên bắt mọi `Throwable` rồi bỏ qua, vì có thể che giấu lỗi nghiêm trọng hoặc trạng thái process không còn an toàn.

## 8. `ScheduledFuture` và trạng thái của periodic task

`scheduleAtFixedRate` trả `ScheduledFuture<?>`. Nó mở rộng `Future` và cung cấp thêm thông tin về độ trễ:

| Phương thức | Ý nghĩa |
| --- | --- |
| `cancel(false)` | Hủy và ngăn lần chạy tương lai; không yêu cầu interrupt lần đang chạy |
| `cancel(true)` | Hủy và yêu cầu interrupt nếu lần chạy đang thực thi |
| `isCancelled()` | Kiểm tra future đã bị hủy hay chưa |
| `isDone()` | Kiểm tra computation đã kết thúc; periodic future thường chỉ done khi bị hủy hoặc lỗi |
| `get()` | Chờ future kết thúc; với periodic task đang hoạt động, lời gọi thường chờ cho đến khi bị hủy hoặc lỗi |
| `getDelay(unit)` | Ước lượng thời gian còn lại đến lần chạy kế tiếp |

Không gọi `get()` trên periodic future đang hoạt động từ chính worker cần tiếp tục xử lý các lần chạy khác; thao tác này chờ cho đến khi future kết thúc và có thể làm luồng gọi bị chặn vô hạn.

Để theo dõi job, thường dùng `isDone()`, `isCancelled()`, `getDelay(...)` và metrics của scheduler. Chỉ gọi `get()` khi có lý do chờ kết thúc hoặc thu nhận lỗi sau khi future đã hoàn tất.

## 9. Thời gian tương đối và đồng hồ hệ thống

Các phương thức của `ScheduledExecutorService` nhận **độ trễ tương đối**, không nhận timestamp ngày giờ tuyệt đối. Việc lập lịch dựa trên thời gian trôi qua, không phải cam kết chạy đúng tại một giờ trên đồng hồ lịch.

Ví dụ:

```java
scheduler.scheduleAtFixedRate(
    task,
    0,
    24,
    TimeUnit.HOURS
);
```

Đoạn trên lập lịch theo khoảng 24 giờ giữa các mốc dự kiến. Nó **không đồng nghĩa** với “chạy lúc 09:00 mỗi ngày theo múi giờ địa phương”. Ngày lịch có thể dài/ngắn khác 24 giờ khi quy tắc múi giờ hoặc daylight saving time thay đổi.

Nếu yêu cầu là chạy lúc một giờ địa phương cụ thể mỗi ngày:

1. Dùng `ZonedDateTime`/`ZoneId` để tính thời điểm lịch kế tiếp.
2. Tính độ trễ tương đối đến thời điểm đó.
3. Dùng `schedule(...)` cho lần chạy kế tiếp.
4. Sau khi xử lý, tính lại mốc lịch tiếp theo thay vì cộng cứng 24 giờ.

Không dùng `System.currentTimeMillis()` như một bộ đếm thời gian đơn điệu cho chu kỳ. Đồng hồ hệ thống có thể được điều chỉnh; khi cần đo thời lượng trôi qua trong một process, `System.nanoTime()` phù hợp hơn. `ScheduledExecutorService` quản lý delay tương đối theo hợp đồng API.

## 10. Tác vụ định kỳ và tài nguyên dùng chung

Các lần chạy của cùng periodic task không overlap, nhưng task vẫn có thể chia sẻ dữ liệu với luồng khác:

```java
private final AtomicLong lastSuccessfulRun = new AtomicLong();

Runnable refresh = () -> {
    refreshExternalData();
    lastSuccessfulRun.set(System.nanoTime());
};
```

Ở đây `AtomicLong` giúp công bố giá trị thời gian gần nhất giữa các luồng. Nếu task cập nhật nhiều trường phải nhất quán cùng nhau, một atomic cho từng trường không đủ; cần snapshot bất biến hoặc khóa bảo vệ chung.

Một lưu ý khác: không nên để một periodic task giữ khóa lâu trong khi request thread cũng cần khóa đó. Task chạy lâu có thể gây nghẽn các luồng khác dù scheduler không chạy chồng chính nó.

Nếu cần ngăn nhiều instance ứng dụng cùng thực hiện một công việc định kỳ, bảo đảm không overlap của một registration trong một JVM là chưa đủ. Cần cơ chế phối hợp ở cấp hệ thống như distributed lock, lease hoặc scheduler tập trung có lưu trạng thái.

## 11. Chọn số worker cho `ScheduledThreadPoolExecutor`

`Executors.newScheduledThreadPool(n)` tạo scheduler với số core worker xác định. Một worker đang chạy periodic task dài sẽ không thể xử lý task khác trong thời gian đó. Nếu có nhiều công việc định kỳ độc lập, cần chọn số worker dựa trên số tác vụ có thể chạy đồng thời và thời lượng xử lý.

Một số lưu ý:

- Một periodic registration không overlap với chính nó.
- Các periodic registration khác nhau có thể chạy đồng thời nếu scheduler có đủ worker.
- Với một worker, task dài có thể trì hoãn các task khác đến hạn.
- Tăng số worker không sửa được một task riêng lẻ luôn chạy lâu hơn period; nó chỉ tạo thêm năng lực cho task khác.
- `ScheduledThreadPoolExecutor` hoạt động với core worker và delayed task queue riêng; không nên áp dụng máy móc giả định về `maximumPoolSize` của `ThreadPoolExecutor` thông thường.

Tài liệu API khuyến nghị tránh đặt `corePoolSize` bằng 0 hoặc bật `allowCoreThreadTimeOut` cho `ScheduledThreadPoolExecutor`, vì có thể khiến không còn worker để xử lý task khi chúng đến hạn.

## 12. Hủy và đóng scheduler

Hủy periodic future ngăn các lần chạy tương lai, còn shutdown executor kết thúc vòng đời của scheduler. Hai thao tác này có phạm vi khác nhau:

```java
ScheduledFuture<?> job =
    scheduler.scheduleAtFixedRate(task, 0, 10, TimeUnit.SECONDS);

// Chỉ dừng một job:
job.cancel(false);

// Khi component sở hữu scheduler kết thúc:
scheduler.shutdown();
if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
    scheduler.shutdownNow();
}
```

Nếu scheduler được dùng chung bởi nhiều component, component chỉ sở hữu job nên hủy future của mình, không shutdown scheduler dùng chung. Thành phần sở hữu scheduler chịu trách nhiệm đóng toàn bộ executor.

Khi task đang chạy, `cancel(true)` có thể gửi interrupt. Task cần kiểm tra interrupt hoặc dùng thao tác blocking có hỗ trợ interrupt, sau đó giải phóng tài nguyên. `cancel(false)` không ngắt lần chạy hiện tại nhưng vẫn ngăn những lần tiếp theo theo hợp đồng future.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nghĩ period tính từ lúc task kết thúc | Nhầm fixed-rate với fixed-delay | Dùng `scheduleWithFixedDelay` nếu cần nghỉ sau mỗi lần chạy |
| Task chạy lâu hơn period rồi kỳ vọng lần sau bị bỏ qua | Fixed-rate giữ các mốc dự kiến; lần sau có thể chạy ngay khi worker rảnh | Đánh giá thời lượng task, tăng period hoặc đổi fixed-delay |
| Cho rằng cùng một periodic task sẽ chạy song song để bù mốc | Scheduler không overlap các lần chạy liên tiếp của cùng registration | Tách công việc thành các task độc lập nếu thật sự cần song song |
| Periodic job chỉ chạy một lần | Một lần thực thi ném exception và các lần sau bị suppress | Xử lý lỗi phục hồi bên trong task và quan sát future |
| Gọi `Future.get()` rồi nghĩ nó trả sau một chu kỳ | Future định kỳ chưa hoàn tất khi vẫn hoạt động | Theo dõi trạng thái hoặc hủy future trước khi chờ kết thúc |
| Dùng `24 HOURS` cho lịch 9 giờ sáng hằng ngày | Khoảng 24 giờ khác ngày lịch theo múi giờ | Tính lần chạy kế tiếp bằng `ZonedDateTime` và reschedule |
| Dùng `cancel(false)` nhưng mong task đang chạy dừng ngay | `false` không yêu cầu interrupt lần hiện tại | Dùng `cancel(true)` khi phù hợp và task phải hợp tác |
| Một job làm chậm các job khác | Scheduler có quá ít worker hoặc job giữ tài nguyên lâu | Đánh giá pool size, thời lượng và tách workload |
| Mỗi JVM đều chạy cùng job trong môi trường nhiều instance | Bảo đảm non-overlap chỉ trong một registration | Dùng distributed coordination hoặc scheduler tập trung |

## 14. Bài thực hành

### Bài 1: Tính mốc dự kiến

Một periodic task có `initialDelay = 4` giây và `period = 6` giây.

**Câu hỏi:** Các mốc bắt đầu dự kiến đầu tiên là gì?

**Đáp án:** 4, 10, 16, 22, 28 giây tính từ lúc đăng ký, giả sử không có độ trễ thực thi.

### Bài 2: Task chạy lâu hơn period

Một task chạy mất 9 giây nhưng được lập lịch fixed-rate mỗi 5 giây.

**Câu hỏi:** Scheduler có chạy lần thứ hai song song với lần thứ nhất tại giây thứ 5 không?

**Đáp án:** Không. Cùng một periodic registration không overlap. Khi lần đầu kết thúc khoảng giây thứ 9, lần kế tiếp đã trễ nên có thể bắt đầu ngay sau đó.

### Bài 3: Chọn fixed-rate hay fixed-delay

Một job gọi dịch vụ ngoài, cần nghỉ ít nhất 10 giây sau khi mỗi lần gọi hoàn tất để tránh tạo tải liên tục.

**Đáp án:** `scheduleWithFixedDelay` phù hợp hơn vì khoảng nghỉ được tính từ khi lần chạy trước kết thúc.

### Bài 4: Job dừng sau lần đầu

Một task định kỳ gọi phương thức có thể ném `RuntimeException`. Nó chạy một lần rồi không chạy tiếp.

**Đáp án:** Exception thoát khỏi lần chạy làm các lần thực thi tiếp theo bị suppress. Xử lý lỗi có thể phục hồi bên trong task, đồng thời log và giám sát lỗi.

### Bài 5: Lịch theo giờ địa phương

Một hệ thống cần chạy lúc 08:30 mỗi ngày theo `Asia/Ho_Chi_Minh`.

**Gợi ý:** tính thời điểm kế tiếp bằng `ZonedDateTime` với `ZoneId.of("Asia/Ho_Chi_Minh")`, chuyển thành delay tương đối và lên lịch một lần; sau mỗi lần chạy tính lại ngày lịch kế tiếp. Không giả định mỗi ngày luôn đúng 24 giờ.

## 15. Quy tắc áp dụng trong Java hiện đại

1. Dùng `scheduleAtFixedRate` khi cần bám **mốc bắt đầu dự kiến theo chu kỳ cố định**; dùng `scheduleWithFixedDelay` khi cần nghỉ đủ một khoảng sau mỗi lần kết thúc.
2. `period` phải lớn hơn 0; `initialDelay` là thời gian tương đối trước lần đầu.
3. Nếu task lâu hơn period, các mốc sau bị trễ; lần chạy tiếp theo có thể bắt đầu ngay khi lần hiện tại kết thúc, nhưng cùng registration không overlap.
4. Một exception thoát khỏi periodic task sẽ suppress các lần chạy tiếp theo; xử lý lỗi phục hồi bên trong task và quan sát `ScheduledFuture`.
5. Dùng `cancel` để dừng một registration; chỉ shutdown scheduler khi thành phần sở hữu executor kết thúc.
6. Không chờ `get()` trên periodic future đang hoạt động; dùng trạng thái, delay hoặc quan sát lỗi sau khi future hoàn tất.
7. Xem period là thời gian tương đối, không phải lịch ngày giờ địa phương; dùng `ZonedDateTime` và reschedule nếu cần chạy theo giờ lịch.
8. Chọn số worker theo số job độc lập và thời lượng xử lý; một job dài có thể trì hoãn các job khác trên scheduler nhỏ.
9. Nếu cùng job chạy trên nhiều instance ứng dụng, bổ sung cơ chế phối hợp phân tán; non-overlap của scheduler chỉ áp dụng trong một registration.

`scheduleAtFixedRate` hữu ích khi công việc cần một nhịp mục tiêu ổn định. Hiểu mốc dự kiến, hành vi khi task chạy lâu, quy tắc không overlap và việc exception làm dừng chu kỳ sẽ giúp thiết kế scheduler có thể dự đoán, giám sát và vận hành an toàn.
