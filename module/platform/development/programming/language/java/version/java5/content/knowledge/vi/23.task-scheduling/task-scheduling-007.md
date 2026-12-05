# ScheduledFuture và điều khiển hủy lịch

## 1. ScheduledFuture giải quyết vấn đề gì?

Ứng dụng Java thường cần thực hiện một công việc sau một khoảng thời gian hoặc lặp lại theo lịch: làm mới cache, kiểm tra trạng thái dịch vụ, gửi báo cáo, dọn dữ liệu hết hạn hay thử lại một thao tác tạm thời thất bại.

Java cung cấp `ScheduledExecutorService` để lập lịch tác vụ. Mỗi lần gửi lịch, API trả về một `ScheduledFuture<V>`, cho phép caller theo dõi trạng thái, chờ kết quả (với tác vụ một lần), đọc thời gian còn lại và **hủy lịch khi không còn cần thiết**.

Ví dụ:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> scheduled = scheduler.schedule(
        () -> refreshCache(),
        5,
        TimeUnit.SECONDS
);

// Khi không cần lịch nữa:
scheduled.cancel(false);
```

`ScheduledFuture` là giao diện quan trọng vì nó kết hợp hai khả năng:

- `Future<V>`: theo dõi hoàn tất, lấy kết quả, kiểm tra trạng thái và hủy.
- `Delayed`: biểu diễn một công việc chỉ đủ điều kiện thực thi sau một thời điểm trễ; có thể truy vấn thời gian còn lại bằng `getDelay`.

Bài này tập trung vào `ScheduledFuture`, hai kiểu lịch lặp, cách hủy tác vụ và các chính sách vòng đời của `ScheduledThreadPoolExecutor`. Đây là API từ Java 5 vẫn được sử dụng trong Java hiện đại; nội dung cũng phân biệt timeout chờ, cancellation và việc tác vụ thực sự dừng.

## 2. Các API lập lịch cơ bản

`ScheduledExecutorService` có ba nhóm phương thức chính:

| Phương thức | Mục đích | Kết quả |
|---|---|---|
| `schedule(Runnable, delay, unit)` | Chạy một lần sau thời gian trễ | `ScheduledFuture<?>` |
| `schedule(Callable<V>, delay, unit)` | Chạy một lần sau thời gian trễ và trả kết quả | `ScheduledFuture<V>` |
| `scheduleAtFixedRate(...)` | Chạy lặp theo nhịp thời gian cố định | `ScheduledFuture<?>` |
| `scheduleWithFixedDelay(...)` | Chạy lặp, đợi một khoảng sau khi lần trước kết thúc | `ScheduledFuture<?>` |

Ví dụ lịch một lần:

```java
ScheduledFuture<String> future = scheduler.schedule(
        () -> "cache refreshed",
        3,
        TimeUnit.SECONDS
);

String result = future.get();
```

`Callable` trả về giá trị nên `get()` nhận được kết quả. Với `Runnable`, `get()` trả `null` nếu tác vụ hoàn tất bình thường.

Ví dụ lịch lặp:

```java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
        () -> collectMetrics(),
        0,
        10,
        TimeUnit.SECONDS
);
```

Lịch lặp không trả về một kết quả mới sau mỗi lần chạy. `ScheduledFuture<?>` đại diện cho **toàn bộ lịch định kỳ**, giúp kiểm tra trạng thái và hủy các lần chạy tiếp theo.

### 2.1. Quy tắc về delay, period và delay giữa các lần chạy

- Với lịch một lần và initial delay của lịch định kỳ, delay bằng 0 hoặc âm được xem như yêu cầu thực thi ngay khi có thể.
- Period của fixed-rate và delay giữa các lần chạy của fixed-delay phải lớn hơn 0.
- Period hoặc delay định kỳ không dương sẽ gây IllegalArgumentException.
- Thời điểm hết delay chỉ có nghĩa task đã đủ điều kiện chạy; nó vẫn có thể phải chờ worker.

Vì vậy, đừng truyền một period bằng 0 để yêu cầu chạy liên tục. Nếu cần chạy lại ngay sau khi hoàn tất, hãy thiết kế vòng lặp hoặc cơ chế reschedule có giới hạn và cancellation rõ ràng.

## 3. ScheduledFuture kế thừa Future và Delayed

Giao diện `ScheduledFuture<V>` mở rộng:

```java
public interface ScheduledFuture<V>
        extends Delayed, Future<V> {
}
```

Đây là chữ ký rút gọn để minh họa quan hệ kế thừa.

Từ `Future<V>`, ta có:

- `get()`: chờ kết quả.
- `get(timeout, unit)`: chờ tối đa thời lượng chỉ định.
- `cancel(mayInterruptIfRunning)`: yêu cầu hủy.
- `isCancelled()`: kiểm tra đã bị hủy.
- `isDone()`: kiểm tra đã kết thúc theo hợp đồng Future.

Từ `Delayed`, ta có:

- `getDelay(unit)`: thời gian còn lại đến lúc tác vụ đủ điều kiện chạy.
- `compareTo(Delayed)`: so sánh thời gian trễ để hỗ trợ cấu trúc hàng đợi delayed.

Ví dụ:

```java
long remainingMs = scheduled.getDelay(TimeUnit.MILLISECONDS);
System.out.println("Còn khoảng " + remainingMs + " ms");
```

`getDelay` là thời gian còn lại được quan sát tại lúc gọi, không phải cam kết tác vụ sẽ bắt đầu chính xác khi bộ đếm về 0. Scheduler còn phụ thuộc worker khả dụng, lịch hệ điều hành, thời gian chạy của task khác và tải máy.

## 4. Phân biệt lịch một lần và lịch định kỳ

Lịch một lần:

```java
ScheduledFuture<?> once = scheduler.schedule(
        () -> sendReminder(),
        30,
        TimeUnit.SECONDS
);
```

Tác vụ được lên lịch một lần sau khoảng trễ. Khi hoàn tất, Future kết thúc; nếu lỗi, Future hoàn tất bất thường.

Lịch định kỳ:

```java
ScheduledFuture<?> repeated = scheduler.scheduleWithFixedDelay(
        () -> refreshSnapshot(),
        0,
        1,
        TimeUnit.MINUTES
);
```

Tác vụ được chạy nhiều lần cho tới khi bị hủy, executor ngừng tiếp tục lịch theo chính sách shutdown, hoặc một lần chạy kết thúc bất thường. Với periodic task, exception không được xử lý sẽ ngăn các lần chạy tiếp theo.

Không dùng cùng một cách diễn giải trạng thái cho hai loại:

- Future của tác vụ một lần có thể hoàn tất bình thường và trả kết quả.
- Future của tác vụ định kỳ thường vẫn chưa hoàn tất trong khi lịch tiếp tục hoạt động; nó kết thúc khi bị hủy hoặc một lần thực thi thất bại.

## 5. scheduleAtFixedRate: giữ nhịp theo thời điểm dự kiến

`scheduleAtFixedRate(command, initialDelay, period, unit)` lập lịch các lần chạy theo nhịp cố định. Thời điểm dự kiến có dạng:

```text
t0 = thời điểm bắt đầu + initialDelay
t1 = t0 + period
t2 = t1 + period
t3 = t2 + period
...
```

Ví dụ:

```java
ScheduledFuture<?> metrics = scheduler.scheduleAtFixedRate(
        () -> collectMetrics(),
        0,
        10,
        TimeUnit.SECONDS
);
```

Mục tiêu là duy trì nhịp 10 giây giữa các **thời điểm bắt đầu dự kiến**, không phải chờ 10 giây sau khi lần chạy trước kết thúc.

Nếu một lần chạy mất 3 giây và period là 10 giây, lần sau có thể bắt đầu gần thời điểm dự kiến tiếp theo. Nếu một lần chạy mất 13 giây, lần kế tiếp bị trễ; scheduler không chạy chồng hai lần của cùng periodic task. Sau khi lần hiện tại kết thúc, lần tiếp theo có thể bắt đầu sớm để bắt kịp lịch, thay vì luôn chờ thêm trọn 10 giây.

Sơ đồ minh họa:

```text
Period = 10 giây, task mất 3 giây:

Thời điểm: 0        10       20       30
          |---------|--------|--------|
Chạy:     [###]     [###]    [###]    [###]

Task mất 13 giây:

Thời điểm dự kiến: 0        10       20       30
                   |---------|--------|--------|
Chạy thực tế:      [#############][#############]
                                   ^
                         Không chạy chồng; lần kế
                         tiếp bắt đầu khi lần trước xong
```

`scheduleAtFixedRate` phù hợp với công việc cần nhịp lấy mẫu hoặc kiểm tra định kỳ. Tuy nhiên, nếu task thường xuyên chạy lâu hơn period, nó có thể gần như chạy liên tục và không có khoảng nghỉ đáng kể.

## 6. scheduleWithFixedDelay: đợi sau khi lần trước kết thúc

`scheduleWithFixedDelay(command, initialDelay, delay, unit)` tính khoảng chờ **từ lúc lần chạy trước kết thúc** đến lần bắt đầu kế tiếp.

Nếu thời gian thực thi là `E` và delay là `D`, khoảng cách giữa hai lần bắt đầu xấp xỉ:

```text
Start-to-start interval = E + D
```

Ví dụ:

```java
ScheduledFuture<?> cleanup = scheduler.scheduleWithFixedDelay(
        () -> cleanExpiredRecords(),
        0,
        5,
        TimeUnit.MINUTES
);
```

Nếu dọn dữ liệu mất 40 giây và delay là 5 phút, lần tiếp theo bắt đầu khoảng 5 phút sau khi lần dọn trước kết thúc. Nếu thời gian chạy tăng lên 2 phút, khoảng cách giữa hai lần bắt đầu cũng tăng lên tương ứng.

So sánh:

| Tiêu chí | Fixed rate | Fixed delay |
|---|---|---|
| Mốc tính | Thời điểm bắt đầu dự kiến | Thời điểm lần trước kết thúc |
| Nhịp | Cố giữ nhịp lịch | Giữ khoảng nghỉ sau mỗi lần chạy |
| Khi task chạy lâu | Có thể bắt đầu lần kế tiếp ngay sau khi lần hiện tại kết thúc nếu đã trễ lịch | Vẫn đợi đủ delay sau khi kết thúc |
| Phù hợp | Lấy mẫu, nhịp định kỳ, đồng bộ theo chu kỳ | Cleanup, polling cần khoảng nghỉ, công việc tránh chạy dồn |

Cả hai đều không cho phép các lần thực thi của **cùng một periodic task** chồng lấn trong `ScheduledThreadPoolExecutor`. Chọn kiểu nào theo yêu cầu nghiệp vụ, không chỉ theo tên phương thức.

## 7. Hai lần chạy định kỳ không chồng lấn và có quan hệ bộ nhớ

Theo hợp đồng `ScheduledExecutorService`, các lần chạy liên tiếp của cùng periodic task không chồng lấn. Hiệu ứng của lần chạy trước happens-before hiệu ứng của lần chạy sau, kể cả khi các lần chạy được thực hiện bởi các thread khác nhau.

Điều này hữu ích khi task duy trì trạng thái nội bộ chỉ được một lần chạy cập nhật:

```java
final class MetricsCollector implements Runnable {
    private long samples;

    @Override
    public void run() {
        samples++;
        publish(samples);
    }

    private void publish(long count) {
        System.out.println("samples = " + count);
    }
}
```

Nếu cùng một instance `MetricsCollector` được đăng ký như một periodic task, hai lần gọi `run()` của lịch đó không chạy đồng thời. Quan hệ bộ nhớ giữa các lần thực thi cũng giúp lần sau nhìn thấy cập nhật của lần trước.

Tuy nhiên, nếu object này còn bị thread khác đọc/ghi đồng thời, vẫn cần đồng bộ riêng. Quy tắc không chồng lấn chỉ áp dụng cho các lần thực thi của **một periodic task**, không tự khóa mọi truy cập tới object từ toàn ứng dụng.

## 8. Hủy lịch bằng ScheduledFuture.cancel()

`cancel(boolean mayInterruptIfRunning)` yêu cầu hủy Future:

```java
boolean cancelled = scheduled.cancel(false);

if (cancelled) {
    System.out.println("Đã chấp nhận yêu cầu hủy");
}
```

Ý nghĩa:

- Nếu task chưa bắt đầu, hủy thành công sẽ ngăn task chạy.
- Nếu task đang chạy và tham số là `false`, không gửi interrupt; phần chạy hiện tại có thể tiếp tục.
- Nếu tham số là `true`, implementation có thể gửi interrupt tới thread thực thi task.
- Với periodic task, cancellation ngăn các lần chạy tiếp theo; nếu đang chạy, tác động lên lần hiện tại phụ thuộc tham số interrupt.
- Nếu Future đã hoàn tất hoặc đã bị hủy, `cancel` có thể trả `false`.

`cancel` không phải lệnh cưỡng bức kết thúc thread. Nó thay đổi trạng thái Future và, khi được yêu cầu, gửi tín hiệu interrupt. Task phải hợp tác với interrupt nếu cần dừng phần thực thi đang chạy.

## 9. cancel(false) và cancel(true)

| Cách gọi | Nếu task chưa chạy | Nếu task đang chạy |
|---|---|---|
| `cancel(false)` | Ngăn không cho bắt đầu nếu hủy thành công | Không yêu cầu interrupt; task có thể tiếp tục |
| `cancel(true)` | Ngăn không cho bắt đầu nếu hủy thành công | Có thể gửi interrupt tới worker |

Ví dụ task có thể phản ứng với interrupt:

```java
Runnable polling = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            pollRemoteStatus();
            Thread.sleep(1_000);
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    } finally {
        releasePollingResources();
    }
};

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        polling, 0, 5, TimeUnit.SECONDS);

// Khi không cần polling nữa:
future.cancel(true);
```

Khi `cancel(true)` interrupt thread đang ở `Thread.sleep`, `sleep` ném `InterruptedException`. Task khôi phục trạng thái interrupt và thoát; khối `finally` giải phóng tài nguyên.

Nếu `pollRemoteStatus()` không interruptible và mất nhiều thời gian, task có thể tiếp tục đến khi nó trả về và kiểm tra tín hiệu dừng. Vì thế, cancellation cần được thiết kế trong logic tác vụ, không chỉ gọi `cancel(true)` từ bên ngoài.

## 10. Future bị cancelled không chứng minh worker đã dừng vật lý

Có hai trạng thái cần phân biệt:

1. **Trạng thái Future:** caller đã hủy thành công; `isCancelled()` và `isDone()` có thể trả `true`.
2. **Trạng thái thực thi:** thread đang chạy có thể vẫn chưa thoát nếu task bỏ qua interrupt hoặc đang trong thao tác không thể ngắt.

Ví dụ:

```java
Runnable ignoresInterrupt = () -> {
    while (true) {
        doCpuWork();
        // Cố tình không kiểm tra interrupt.
    }
};

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        ignoresInterrupt, 0, 1, TimeUnit.SECONDS);

future.cancel(true);
System.out.println(future.isCancelled()); // true nếu hủy thành công
```

Future có thể được đánh dấu cancelled, nhưng vòng lặp CPU không hợp tác vẫn chạy. Ví dụ này cố tình minh họa hành vi không nên triển khai; một tác vụ thực tế phải có cancellation point và đường thoát rõ ràng.

**Không dùng `isDone()` hoặc `isCancelled()` như bằng chứng duy nhất rằng tài nguyên đã được giải phóng.** Nếu cần xác nhận cleanup hoàn tất, hãy thiết kế tín hiệu hoàn tất riêng hoặc chờ worker/tác vụ kết thúc bằng một giao thức phù hợp.

## 11. Timeout chờ khác với hủy lịch

`get(timeout, unit)` giới hạn thời gian caller chờ kết quả. Nếu hết thời gian, nó ném `TimeoutException` nhưng không tự động gọi `cancel`.

```java
try {
    String result = oneShot.get(500, TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (TimeoutException ex) {
    // Caller ngừng chờ; task có thể vẫn đang chạy.
}
```

Nếu muốn hủy sau timeout:

```java
try {
    String result = oneShot.get(500, TimeUnit.MILLISECONDS);
    use(result);
} catch (TimeoutException ex) {
    oneShot.cancel(true); // Hành động hủy riêng biệt.
}
```

Đừng nhầm ba khái niệm:

- **Delay:** thời gian trước khi task đủ điều kiện chạy.
- **Timeout:** thời gian tối đa caller chờ một thao tác.
- **Cancellation:** yêu cầu kết thúc Future và ngăn các lần chạy tương lai.

Một lịch có delay 10 phút không phải timeout 10 phút; nó là thời điểm sớm nhất task được kích hoạt. Nếu caller chờ Future với timeout 1 giây, task vẫn có thể chờ trong lịch sau khi caller nhận `TimeoutException`.

## 12. Trạng thái của ScheduledFuture

Các phương thức trạng thái:

```java
boolean done = future.isDone();
boolean cancelled = future.isCancelled();
```

Cách hiểu:

| Trạng thái | `isDone()` | `isCancelled()` |
|---|---:|---:|
| One-shot đang chờ delay hoặc đang chạy | false | false |
| One-shot hoàn tất bình thường | true | false |
| One-shot kết thúc bằng exception | true | false |
| One-shot bị hủy | true | true |
| Periodic task đang tiếp tục lịch | false | false |
| Periodic task bị hủy | true | true |
| Periodic task gặp exception và ngừng lặp | true | false |

Với periodic task đang hoạt động, gọi `get()` thường chờ vô thời hạn vì lịch chưa có kết quả hoàn tất bình thường. Nó chỉ kết thúc bằng cancellation hoặc exception. Nếu dùng `get(timeout)`, caller có thể nhận `TimeoutException` trong khi lịch vẫn tiếp tục.

Nếu cần quan sát periodic task, dùng `isDone()`, `isCancelled()`, metric của scheduler và trạng thái nghiệp vụ; đừng gọi `get()` không giới hạn trên một lịch vẫn đang chạy.

## 13. Exception trong periodic task sẽ ngăn các lần chạy tiếp theo

Đối với lịch định kỳ, nếu một lần thực thi ném exception không được xử lý, các lần chạy tiếp theo sẽ bị suppress (không tiếp tục). Future kết thúc bất thường; `get()` sẽ ném `ExecutionException` nếu caller lấy kết quả sau đó.

Ví dụ có rủi ro:

```java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        () -> refreshCache(),
        0,
        30,
        TimeUnit.SECONDS
);
```

Nếu `refreshCache()` ném unchecked exception, lịch định kỳ có thể dừng sau lần lỗi đầu tiên. Không nên giả định scheduler tự bỏ qua exception và chạy lại ở chu kỳ sau.

Nếu nghiệp vụ yêu cầu tiếp tục sau lỗi có thể phục hồi, hãy bắt đúng loại exception trong task, ghi nhận metric và áp dụng chính sách retry/backoff rõ ràng:

```java
Runnable safeRefresh = () -> {
    try {
        refreshCache();
    } catch (RecoverableRefreshException ex) {
        recordFailure(ex);
        // Chính sách tiếp tục được quyết định rõ tại đây.
    }
};
```

Không nên bắt `Throwable` rồi nuốt tất cả lỗi. Những lỗi nghiêm trọng như `OutOfMemoryError` hoặc lỗi VM không nên bị che giấu bởi một wrapper “luôn tiếp tục”.

## 14. Lấy trạng thái lỗi của ScheduledFuture

Với one-shot task, có thể gọi `get()` để nhận kết quả hoặc exception:

```java
try {
    Result result = oneShot.get();
    process(result);
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    reportTaskFailure(cause);
} catch (CancellationException ex) {
    recordCancellation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

Với periodic task, `get()` không trả sau mỗi lần chạy. Nếu task vẫn hoạt động, nó tiếp tục chờ; nếu một lần chạy thất bại và Future hoàn tất bất thường, `get()` ném `ExecutionException`. Nếu lịch bị hủy, `get()` ném `CancellationException`.

Do đó, để giám sát lỗi periodic task:

- Lưu `ScheduledFuture<?>` khi đăng ký lịch.
- Kiểm tra `isDone()` để phát hiện lịch đã kết thúc ngoài dự kiến.
- Khi `isDone()` true và không phải cancellation do chủ động, gọi `get()` để nhận exception.
- Ghi nhận trạng thái lịch trong metric hoặc hệ thống health check.
- Tạo lịch mới có kiểm soát nếu nghiệp vụ cho phép khởi động lại.

Không gọi `get()` trực tiếp từ thread scheduler đang thực thi chính task đó; có thể tự chặn worker và làm chậm các lịch khác.

## 15. ScheduledThreadPoolExecutor và remove-on-cancel

`Executors.newScheduledThreadPool(n)` tạo scheduler có số worker core được cấu hình. Implementation chuẩn là `ScheduledThreadPoolExecutor`.

```java
ScheduledThreadPoolExecutor scheduler =
        (ScheduledThreadPoolExecutor)
                Executors.newScheduledThreadPool(4);
```

Một chính sách quan trọng:

```java
scheduler.setRemoveOnCancelPolicy(true);
```

Mặc định, một delayed task đã bị hủy có thể vẫn nằm trong delayed work queue cho đến khi delay của nó hết hạn. Với ứng dụng tạo/hủy rất nhiều lịch có delay dài, các task cancelled có thể giữ tham chiếu tới object và gây giữ bộ nhớ không cần thiết.

Khi bật `setRemoveOnCancelPolicy(true)`, task bị hủy được loại khỏi queue ngay lập tức. Nếu không bật chính sách này, có thể gọi `purge()` định kỳ để loại các task cancelled khỏi queue.

Ví dụ:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);

ScheduledFuture<?> future = scheduler.schedule(
        () -> expireSession(),
        1,
        TimeUnit.HOURS
);

future.cancel(false);
```

Chính sách này đặc biệt hữu ích khi ứng dụng thường xuyên tạo lịch timeout cho session/request rồi hủy lịch khi request hoàn tất sớm.

## 16. Chính sách shutdown của ScheduledThreadPoolExecutor

Khi executor shutdown, cần quyết định lịch đã được nhận có tiếp tục không.

Hai chính sách quan trọng:

```java
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
```

| Chính sách | Giá trị mặc định | Ý nghĩa |
|---|---:|---|
| `executeExistingDelayedTasksAfterShutdownPolicy` | true | Delayed one-shot task đã lên lịch có thể tiếp tục chạy sau `shutdown()` |
| `continueExistingPeriodicTasksAfterShutdownPolicy` | false | Periodic task không tiếp tục chạy sau `shutdown()` |

Nếu giữ mặc định execute-delayed là true, một task one-shot có delay dài đã được lên lịch trước khi shutdown có thể khiến executor chưa termination cho đến khi task được chạy hoặc chính sách thay đổi.

Nếu muốn bỏ các delayed one-shot task chưa đến hạn khi shutdown, đặt policy thành false. Nếu bật continue-periodic thành true, các lịch lặp có thể tiếp tục sau shutdown và làm executor không kết thúc cho đến khi chúng bị hủy hoặc policy được thay đổi.

`shutdownNow()` cố gắng interrupt worker đang chạy và trả về các task chưa bắt đầu. Nó không bảo đảm task đang chạy sẽ dừng ngay; task phải hợp tác với interrupt.

### 16.1. Ví dụ lifecycle rõ ràng

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);

ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
        () -> collectMetrics(),
        0,
        10,
        TimeUnit.SECONDS
);

// Khi ứng dụng đóng:
periodic.cancel(false);
scheduler.shutdown();

try {
    if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
        scheduler.shutdownNow();
    }
} catch (InterruptedException ex) {
    scheduler.shutdownNow();
    Thread.currentThread().interrupt();
}
```

Trong ứng dụng thật, đặt đoạn shutdown vào lifecycle hook của ứng dụng và xử lý `InterruptedException` bằng cách khôi phục interrupt status. Không tạo scheduler mới cho mỗi request rồi bỏ quên nó; scheduler nên được quản lý theo vòng đời component/service.

## 17. Core pool size của ScheduledThreadPoolExecutor

`ScheduledThreadPoolExecutor` được xây dựng dựa trên worker core và một delayed queue không giới hạn. Vì queue này không từ chối task theo capacity thông thường, `maximumPoolSize` không phải công cụ hữu ích để mở rộng scheduler như `ThreadPoolExecutor` dùng bounded queue.

Điểm cần nhớ:

- `corePoolSize` quyết định số worker scheduler thường dùng.
- `maximumPoolSize` không có tác dụng thực tế đáng kể với delayed queue không giới hạn.
- Dùng `setCorePoolSize` nếu cần điều chỉnh số worker.
- Không nên đặt core pool size bằng 0 hoặc bật `allowCoreThreadTimeOut(true)` một cách tùy tiện; scheduler có thể không còn worker để chạy task khi chúng đến hạn.
- Một task chạy lâu có thể chiếm worker và làm các task đến hạn khác phải chờ.

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(3);

// Điều chỉnh số worker scheduler.
scheduler.setCorePoolSize(5);
```

Nếu một lịch định kỳ có xử lý nặng, nó có thể làm chậm các lịch khác trong scheduler nhỏ. Có thể tách phần xử lý nặng sang executor chuyên dụng, nhưng phải hiểu rằng nếu periodic Runnable chỉ submit công việc rồi kết thúc ngay, các công việc được submit có thể chồng lấn ở executor thứ hai. Quy tắc không chồng lấn của scheduler chỉ bao phủ phần thân Runnable được lập lịch, không tự bao phủ tác vụ được ủy quyền chạy nơi khác.

## 18. Thứ tự các task có cùng thời điểm đến hạn

`ScheduledThreadPoolExecutor` dùng delayed queue để chọn task đến hạn. Các task có thời điểm kích hoạt giống hệt nhau được enable theo thứ tự FIFO dựa trên thứ tự submit. Điều này hữu ích để hiểu hành vi khi nhiều task được lên lịch cùng delay.

Tuy nhiên:

- Không có bảo đảm real-time rằng task bắt đầu đúng từng nano giây đã đặt.
- Một worker có thể đang bận với task khác.
- Các task cùng thời điểm có thể phải chờ worker.
- Thời gian chạy của task trước ảnh hưởng thời điểm task sau thực sự bắt đầu.
- Scheduler không bảo đảm công bằng tuyệt đối giữa mọi nhóm task ngoài các quy tắc ordering được API công bố.

Nếu thứ tự nghiệp vụ quan trọng, hãy biểu diễn thứ tự đó rõ trong dữ liệu hoặc chuỗi xử lý; không dựa vào thời gian hệ thống có độ phân giải nhỏ để phân biệt hai task.

## 19. Độ trễ không phải hệ thống real-time

`ScheduledExecutorService` bảo đảm task không được thực thi trước khi thời gian delay đã trôi qua theo hợp đồng, nhưng không bảo đảm task bắt đầu chính xác tại thời điểm dự kiến.

Độ trễ thực tế chịu ảnh hưởng của:

- Worker đang bận.
- Task khác chạy lâu.
- CPU và lịch thread của hệ điều hành.
- GC pause.
- Tải của JVM và downstream.
- Thời gian thực thi của chính task.

Vì thế, dùng scheduler cho polling, refresh, cleanup và background maintenance là phù hợp; không dùng nó như một bộ điều khiển real-time cứng cho hệ thống có deadline chính xác ở mức microsecond/millisecond.

Nếu task phải gọi dịch vụ ngoài, hãy cấu hình timeout cho HTTP/database riêng. Hủy `ScheduledFuture` không nhất thiết hủy được request I/O đã được gửi xuống thư viện bên dưới.

## 20. Các lỗi thường gặp khi điều khiển lịch

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ `get(timeout)` tự hủy lịch | Task vẫn có thể tiếp tục | Gọi `cancel` nếu chính sách yêu cầu hủy |
| Gọi `cancel(true)` và nghĩ worker chắc chắn dừng | Task có thể bỏ qua interrupt | Thiết kế cooperative cancellation |
| Dùng `get()` trên periodic Future đang chạy | Caller chờ vô thời hạn | Dùng isDone/metric hoặc timed get |
| Task periodic ném exception | Các lần chạy sau bị suppress | Xử lý lỗi phục hồi bên trong task |
| Hủy rất nhiều lịch delay dài nhưng không remove-on-cancel | Task cancelled có thể giữ trong queue | Bật remove-on-cancel hoặc purge |
| Dùng fixed rate cho task lâu hơn period | Task có thể chạy gần liên tục | Dùng fixed delay nếu cần khoảng nghỉ |
| Dùng fixed delay khi cần nhịp lịch | Chu kỳ bị trôi theo thời gian chạy | Dùng fixed rate nếu yêu cầu nhịp cố định |
| Gọi shutdown và mặc định mọi lịch đều bị bỏ | Delayed one-shot mặc định có thể vẫn chạy | Đặt shutdown policy rõ ràng |
| Bật periodic-after-shutdown rồi quên cancel | Executor có thể không termination | Quản lý lịch và lifecycle tường minh |
| Dùng scheduler nhỏ cho task nặng | Lịch khác bị trễ | Tách scheduler và executor xử lý nặng |
| Nghĩ cancel Future đồng nghĩa hủy I/O bên dưới | Request/connection có thể tiếp tục | Nối cancellation tới API I/O cụ thể |

## 21. Bài thực hành

**Bối cảnh:** Một dịch vụ cần làm mới cache định kỳ và tạo lịch hết hạn cho từng session. Session có thể được gia hạn trước khi hết hạn, nên lịch cũ cần được hủy.

### Bài A — Lịch một lần và hủy trước hạn

1. Tạo `ScheduledThreadPoolExecutor`.
2. Lên lịch xóa session sau 30 giây.
3. Gia hạn session sau 10 giây và gọi `cancel(false)` cho lịch cũ.
4. Tạo lịch mới với thời gian hết hạn mới.
5. Bật `setRemoveOnCancelPolicy(true)` và quan sát queue sau cancellation.

### Bài B — Fixed rate và fixed delay

1. Tạo task mất 3 giây.
2. Chạy bằng `scheduleAtFixedRate` với period 2 giây.
3. Chạy lại bằng `scheduleWithFixedDelay` với delay 2 giây.
4. Ghi thời điểm bắt đầu/kết thúc mỗi lần.
5. Giải thích vì sao fixed rate có thể chạy lần kế tiếp ngay sau lần trước khi bị trễ lịch, còn fixed delay luôn đợi khoảng nghỉ sau khi kết thúc.

### Bài C — Cancellation và interrupt

1. Tạo periodic task có vòng lặp kiểm tra interrupt.
2. Gọi `cancel(true)` từ thread khác.
3. Ghi log khi task nhận interrupt và trong `finally`.
4. Thay task bằng một đoạn CPU loop bỏ qua interrupt để quan sát khác biệt.
5. Giải thích vì sao `isCancelled()` không chứng minh thread đã dừng.

### Bài D — Exception trong periodic task

1. Tạo task ném exception ở lần chạy thứ hai.
2. Kiểm tra các lần chạy tiếp theo có diễn ra không.
3. Gọi `get()` sau khi `isDone()` true và kiểm tra `ExecutionException`.
4. Bọc lỗi phục hồi có chủ đích và so sánh với việc để exception thoát khỏi Runnable.

### Bài E — Shutdown policy

1. Tạo delayed one-shot task với delay dài và periodic task.
2. Gọi `shutdown()` theo cấu hình mặc định.
3. Thử `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`.
4. Thử `setContinueExistingPeriodicTasksAfterShutdownPolicy(true)` rồi hủy periodic task.
5. Giải thích tác động đến `awaitTermination` và vòng đời ứng dụng.

**Tiêu chí hoàn thành:** phân biệt đúng fixed rate/fixed delay, biết Future định kỳ không trả kết quả bình thường khi còn hoạt động, hiểu cancel và interrupt, xử lý exception periodic task, và cấu hình shutdown/remove-on-cancel theo lifecycle.

## 22. Ghi nhớ trọng tâm

- `ScheduledFuture<V>` kết hợp `Future<V>` và `Delayed`: theo dõi kết quả/trạng thái, hủy lịch và đọc thời gian còn lại.
- `schedule` chạy một lần; `scheduleAtFixedRate` giữ nhịp theo thời điểm dự kiến; `scheduleWithFixedDelay` đợi một khoảng sau khi lần trước kết thúc.
- Các lần chạy liên tiếp của cùng periodic task không chồng lấn; hiệu ứng lần trước happens-before lần sau.
- `cancel(false)` không interrupt lần chạy đang hoạt động; `cancel(true)` có thể gửi interrupt nhưng task phải hợp tác.
- `get(timeout)` chỉ giới hạn thời gian caller chờ; `TimeoutException` không tự hủy lịch.
- Periodic task ném exception không được xử lý sẽ ngăn các lần chạy tiếp theo; Future hoàn tất bất thường.
- `get()` trên periodic Future đang hoạt động thường chờ vô hạn; dùng trạng thái và metric để giám sát.
- `setRemoveOnCancelPolicy(true)` giúp loại task cancelled khỏi delayed queue ngay, tránh giữ tham chiếu không cần thiết.
- Hiểu rõ hai shutdown policy cho delayed one-shot và periodic task; mặc định delayed task có thể tiếp tục, periodic task không tiếp tục sau shutdown.
- `ScheduledThreadPoolExecutor` dùng delayed queue không giới hạn; core size quyết định worker, maximumPoolSize không phải công cụ mở rộng hữu ích.
- Scheduler không phải real-time system; task có thể bắt đầu muộn do worker, JVM và hệ điều hành.
- Quản lý scheduler theo lifecycle ứng dụng; không tạo scheduler cho từng request rồi bỏ quên.

### Tài liệu tham khảo chuẩn

- [Java SE API — ScheduledFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html)
- [Java SE API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html)
- [Java SE API — ScheduledThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html)
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE API — Delayed](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Delayed.html)
- [Java SE API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java Language Specification — mục 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
