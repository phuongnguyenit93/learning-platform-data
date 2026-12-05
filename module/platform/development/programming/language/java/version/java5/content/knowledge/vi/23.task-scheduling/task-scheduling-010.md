# Vòng đời ScheduledThreadPoolExecutor khi ứng dụng dừng

## 1. Vì sao shutdown của scheduler cần chính sách riêng?

`ScheduledThreadPoolExecutor` thực thi các tác vụ một lần sau một khoảng trễ hoặc lặp lại theo chu kỳ. Vì task có thể nằm trong hàng đợi và chỉ đến hạn sau vài giây, vài phút hoặc lâu hơn, việc dừng scheduler cần trả lời những câu hỏi mà một thread pool thông thường không có:

- Khi gọi `shutdown()`, một task đã được lên lịch nhưng chưa đến hạn có còn chạy không?
- Một tác vụ định kỳ đang chạy có được chạy tiếp ở chu kỳ sau không?
- `awaitTermination()` có thể phải chờ đến khi một task trễ nhiều giờ hoàn tất không?
- Khi gọi `shutdownNow()`, task đang chạy và task còn chờ được xử lý thế nào?
- Nếu task bị hủy, entry của nó có còn chiếm chỗ trong queue không?
- Khi ứng dụng dừng, thứ tự đóng scheduler, executor downstream và tài nguyên I/O nên ra sao?

Nếu không định nghĩa chính sách rõ, ứng dụng có thể chờ shutdown quá lâu vì task trễ vẫn được giữ lại, hoặc ngược lại bỏ mất những công việc cần hoàn tất. Tác vụ định kỳ cũng có thể tiếp tục chạy ngoài dự kiến nếu chính sách shutdown được cấu hình sai.

`ScheduledThreadPoolExecutor` là API chuẩn thuộc `java.util.concurrent`, có từ Java 5 và vẫn áp dụng trong Java hiện đại. Bài này tập trung vào vòng đời, chính sách shutdown và cách phối hợp scheduler với lifecycle của ứng dụng.

Sau bài học, bạn có thể:

1. Phân biệt task một lần, fixed-rate và fixed-delay.
2. Nắm các chính sách mặc định của `ScheduledThreadPoolExecutor` khi shutdown.
3. Chọn cách xử lý task trễ và task định kỳ đang tồn tại.
4. Dùng `shutdown()`, `awaitTermination()` và `shutdownNow()` đúng mục đích.
5. Hủy `ScheduledFuture` và tránh giữ task đã hủy trong queue quá lâu.
6. Xây dựng quy trình graceful shutdown có thời hạn.
7. Phối hợp scheduler với executor khác, tài nguyên downstream và quá trình dừng ứng dụng.

## 2. ScheduledThreadPoolExecutor quản lý những gì?

`ScheduledThreadPoolExecutor` kế thừa `ThreadPoolExecutor` và thực thi các tác vụ có thời điểm đủ điều kiện chạy. Nó có thể nhận:

- Task chạy một lần sau độ trễ bằng `schedule(Runnable, delay, unit)` hoặc `schedule(Callable, delay, unit)`.
- Task lặp theo mốc thời gian cố định bằng `scheduleAtFixedRate(...)`.
- Task lặp với khoảng nghỉ tính từ lúc lần trước kết thúc bằng `scheduleWithFixedDelay(...)`.

Scheduler sử dụng một hàng đợi trì hoãn nội bộ để giữ các task chưa đến hạn. Hàng đợi này không có giới hạn dung lượng cấu hình theo cách của `ArrayBlockingQueue`. Vì thế, số task được schedule cần được kiểm soát ở tầng ứng dụng nếu tải có thể tăng liên tục.

### 2.1. Ba kiểu task có vòng đời khác nhau

| API | Ngữ nghĩa | Kết quả theo dõi |
| --- | --- | --- |
| `schedule(task, delay, unit)` | Chạy một lần sau khoảng trễ | Future hoàn tất sau khi chạy, bị hủy hoặc lỗi |
| `scheduleAtFixedRate(task, initialDelay, period, unit)` | Lên lịch các lần bắt đầu theo nhịp period | Future đại diện cho chuỗi thực thi định kỳ |
| `scheduleWithFixedDelay(task, initialDelay, delay, unit)` | Chờ một khoảng delay sau khi lần trước kết thúc mới chạy tiếp | Future đại diện cho chuỗi thực thi định kỳ |

Với một periodic task, các lần thực thi liên tiếp của chính task đó **không chồng lấn**. Nếu một lần chạy mất nhiều thời gian hơn chu kỳ fixed-rate, lần tiếp theo có thể bắt đầu muộn, nhưng không chạy đồng thời với lần trước. Với fixed-delay, khoảng nghỉ được tính từ lúc lần thực thi trước kết thúc.

Một ngoại lệ không được xử lý thoát khỏi một lần thực thi định kỳ sẽ làm các lần chạy tiếp theo bị ngăn lại. Future của task định kỳ sau đó hoàn tất bất thường; cần quan sát lỗi thay vì cho rằng scheduler tự retry.

### 2.2. Không phải bộ lập lịch thời gian thực

Độ trễ của `schedule` là khoảng thời gian tương đối trước khi task đủ điều kiện chạy. Nó không bảo đảm task bắt đầu chính xác tại một thời điểm wall-clock. Worker có thể đang bận, JVM có thể chịu tải hoặc hệ điều hành có thể trì hoãn việc chạy thread.

`scheduleAtFixedRate` cũng không bảo đảm mọi lần bắt đầu cách nhau chính xác theo đồng hồ thực. Hãy dùng scheduler cho tác vụ nền có độ trễ phù hợp, không dùng nó làm cơ chế hard real-time.

## 3. Ba chính sách shutdown quan trọng

`ScheduledThreadPoolExecutor` cung cấp các thuộc tính điều khiển task đã được lên lịch khi executor nhận `shutdown()`.

| Chính sách | API | Mặc định | Ý nghĩa khi shutdown |
| --- | --- | --- | --- |
| Chạy delayed task đã tồn tại | `setExecuteExistingDelayedTasksAfterShutdownPolicy(boolean)` | `true` | Nếu true, delayed one-shot task đã được nhận vẫn có thể chạy sau shutdown khi đến hạn; false thì hủy chúng |
| Tiếp tục periodic task đã tồn tại | `setContinueExistingPeriodicTasksAfterShutdownPolicy(boolean)` | `false` | Nếu true, periodic task đã tồn tại tiếp tục chạy sau shutdown; false thì hủy chúng |
| Xóa task đã hủy khỏi queue ngay | `setRemoveOnCancelPolicy(boolean)` | `false` | Nếu true, task bị hủy được gỡ khỏi queue ngay; false thì có thể còn nằm trong queue đến khi delay hết hoặc được purge |

Đây là ba chính sách khác nhau:

- Delayed one-shot task trả lời câu hỏi **có chạy công việc đã lên lịch nhưng chưa đến hạn không**.
- Periodic task trả lời câu hỏi **có tiếp tục chuỗi thực thi định kỳ sau shutdown không**.
- Remove-on-cancel trả lời câu hỏi **entry đã hủy có được giải phóng khỏi queue ngay không**.

### 3.1. Hành vi mặc định cần hiểu rõ

Khi dùng chính sách mặc định rồi gọi `shutdown()`:

- Task một lần đã được schedule nhưng còn delay vẫn được giữ lại và có thể chạy khi đến hạn.
- Task định kỳ đã tồn tại sẽ không tiếp tục chạy sau shutdown; các lần chạy định kỳ bị hủy theo chính sách mặc định.
- Executor chỉ terminated sau khi các task được phép chạy đã hoàn tất và các điều kiện lifecycle khác được thỏa mãn.

Do đó, một task một lần có delay 30 phút có thể khiến `awaitTermination()` phải chờ lâu nếu ứng dụng gọi `shutdown()` mà vẫn giữ mặc định delayed-task policy.

Nếu ứng dụng cần kết thúc nhanh và không còn muốn chạy các task trễ, hãy đặt `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)` trước khi shutdown.

### 3.2. Periodic task mặc định dừng khi shutdown

`setContinueExistingPeriodicTasksAfterShutdownPolicy(false)` là mặc định. Điều này phù hợp với phần lớn ứng dụng: khi bắt đầu dừng, scheduler không tiếp tục kích hoạt chu kỳ mới.

Nếu đặt thành `true`, periodic task tiếp tục được lên lịch sau `shutdown()`. Khi đó scheduler có thể không terminated cho đến khi từng periodic task được hủy hoặc một chính sách dừng mạnh hơn được áp dụng. Chỉ chọn true khi hệ thống thực sự muốn scheduler tiếp tục chạy sau khi ngừng nhận task mới.

## 4. Cấu hình chính sách trước khi bắt đầu shutdown

Các chính sách nên được quyết định từ lúc khởi tạo scheduler, dựa trên yêu cầu của ứng dụng.

Ví dụ cấu hình phổ biến cho service cần dừng gọn:

```java
import java.util.concurrent.ScheduledThreadPoolExecutor;

ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
scheduler.setRemoveOnCancelPolicy(true);
```

Ý nghĩa:

- Task một lần còn delay sẽ bị hủy khi scheduler shutdown.
- Task định kỳ không tiếp tục chạy sau shutdown.
- Task bị hủy được loại khỏi queue ngay để giảm giữ tham chiếu.
- Các task đang thực thi vẫn cần kết thúc hoặc phản hồi interrupt theo lifecycle tương ứng.

Nếu nghiệp vụ yêu cầu hoàn tất các task một lần đã nhận, có thể giữ delayed policy mặc định true và đặt timeout shutdown đủ phù hợp. Không có một cấu hình chung cho mọi hệ thống; chính sách phải khớp với ý nghĩa nghiệp vụ của từng task.

### 4.1. Đặt policy trước khi gọi shutdown

Đừng đợi đến lúc ứng dụng đã bắt đầu shutdown mới tùy tiện đổi policy. Hãy cấu hình trong giai đoạn khởi tạo để hành vi nhất quán và dễ kiểm thử.

Đặc biệt, nếu đặt periodic policy thành true rồi quên hủy periodic future, scheduler có thể tiếp tục hoạt động và không kết thúc. Chính sách shutdown cần được xem cùng danh sách các tác vụ định kỳ đang tồn tại.

## 5. shutdown(): ngừng nhận task mới và hoàn tất task được phép chạy

`shutdown()` là cách bắt đầu **orderly shutdown**:

- Scheduler ngừng nhận các task mới.
- Task đã được nhận trước đó được xử lý theo shutdown policies.
- Task đang chạy được phép tiếp tục; `shutdown()` không gửi interrupt để cưỡng bức dừng chúng.
- Phương thức trả về ngay, không chờ toàn bộ task kết thúc.

Ví dụ:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

ScheduledFuture<?> delayed = scheduler.schedule(
        () -> sendDailySummary(),
        5,
        TimeUnit.MINUTES);

scheduler.shutdown();
```

Với delayed-task policy mặc định true, `delayed` vẫn có thể chạy sau 5 phút dù scheduler đã shutdown. Nếu chính sách được đặt false, task trễ này bị hủy khi shutdown.

Task mới gửi sau shutdown sẽ bị từ chối, thông thường bằng `RejectedExecutionException` theo rejection handler mặc định.

### 5.1. shutdown() không có nghĩa mọi task đã dừng

Sau khi gọi `shutdown()`, worker có thể vẫn đang:

- Thực thi một task một lần.
- Hoàn tất một lần chạy periodic task hiện tại.
- Chờ đến hạn để chạy delayed task được phép giữ lại.
- Thực hiện cleanup hoặc xử lý lỗi trước khi kết thúc.

Muốn chờ trạng thái kết thúc, gọi `awaitTermination(timeout, unit)`.

## 6. awaitTermination(): chờ scheduler thực sự kết thúc

`awaitTermination` chặn thread gọi cho đến khi:

- Executor đã terminated.
- Thời hạn chờ hết.
- Thread đang chờ bị interrupt.

Phương thức trả `true` nếu executor đã terminated, `false` nếu timeout xảy ra trước khi terminated. Nó có thể ném `InterruptedException`.

Ví dụ:

```java
scheduler.shutdown();

try {
    boolean stopped = scheduler.awaitTermination(
            10, TimeUnit.SECONDS);

    if (!stopped) {
        System.out.println("Scheduler is still terminating");
    }
} catch (InterruptedException interrupted) {
    scheduler.shutdownNow();
    Thread.currentThread().interrupt();
}
```

Nếu delayed-task policy vẫn là true và có task còn delay dài hơn timeout, `awaitTermination` có thể trả false. Đây không nhất thiết là deadlock; scheduler đang giữ task được phép chạy sau shutdown.

### 6.1. Không dùng awaitTermination trước shutdown

`awaitTermination` không phải lệnh bắt đầu dừng. Nếu executor vẫn đang chạy bình thường và chưa có điều kiện terminated, chờ có thể kéo dài đến timeout mà không tạo ra thay đổi lifecycle nào.

Trình tự đúng thông thường là:

```text
1. Ngừng nguồn gửi task mới.
2. Cấu hình/hủy các task theo chính sách.
3. Gọi shutdown().
4. Gọi awaitTermination(timeout, unit).
5. Nếu hết hạn, cân nhắc shutdownNow().
```

## 7. shutdownNow(): nỗ lực dừng mạnh hơn

`shutdownNow()` là yêu cầu dừng mạnh hơn:

- Chuyển executor sang trạng thái không tiếp tục nhận/chạy task mới.
- Nỗ lực interrupt worker đang thực thi.
- Gỡ các task chưa bắt đầu khỏi hàng đợi và trả danh sách task đang chờ thực thi.
- Không bảo đảm task đang chạy sẽ kết thúc; task phải hợp tác với interrupt.

Với task đang thực thi, nếu mã không kiểm tra interrupt, đang ở API không hỗ trợ interrupt hoặc bỏ qua `InterruptedException`, nó có thể tiếp tục chạy.

Danh sách trả về từ `shutdownNow()` là các đối tượng task chưa bắt đầu theo hợp đồng executor. Đừng giả định chúng đã được lưu bền vững, tự retry hoặc đã hoàn tất. Nếu cần phục hồi sau shutdown, ứng dụng phải lưu định danh và payload nghiệp vụ riêng.

### 7.1. shutdownNow() không thay thế cancellation và cleanup

Một task đang gửi request, ghi database hoặc giữ tài nguyên có thể nhận interrupt giữa quá trình. Interrupt không tự rollback side effect. Task cần có điểm dừng an toàn, timeout và cleanup; chủ sở hữu cần theo dõi trạng thái cuối.

Đối với một ScheduledFuture cụ thể, có thể gọi `cancel(true)` nếu muốn yêu cầu interrupt lần chạy đang hoạt động. Nhưng `cancel(true)` cũng là yêu cầu hợp tác, không phải cưỡng bức kết thúc thread.

## 8. Hủy một ScheduledFuture cụ thể

Không phải lúc nào cũng cần dừng toàn bộ scheduler. Có thể hủy một task:

```java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        this::refreshCache,
        0,
        1,
        TimeUnit.MINUTES);

// Khi không còn cần lịch refresh:
boolean cancelled = future.cancel(false);
```

Ý nghĩa:

- `cancel(false)` ngăn các lần thực thi tiếp theo; nếu task đang chạy, không yêu cầu interrupt nó.
- `cancel(true)` cũng cho phép thử interrupt thread đang chạy task.
- `isCancelled()` cho biết Future đã bị hủy theo trạng thái API.
- `isDone()` cho biết Future đã hoàn tất, bị hủy hoặc kết thúc bất thường.

Với periodic future, `get()` không trả kết quả bình thường sau mỗi lần chạy; nó đại diện cho toàn bộ chuỗi định kỳ và thường chỉ kết thúc khi bị hủy hoặc một lần chạy ném exception. Nếu bị hủy, `get()` ném `CancellationException`; nếu lần chạy kết thúc bất thường, `get()` ném `ExecutionException`.

### 8.1. cancel(false) không đợi lần chạy hiện tại kết thúc

Nếu một periodic task đang chạy, `cancel(false)` không interrupt nó. Lần chạy hiện tại có thể hoàn tất; các lần chạy tiếp theo không được thực hiện.

Nếu cần xác nhận task đã cleanup xong, cần một tín hiệu hoàn tất riêng hoặc đợi executor termination. Trạng thái Future cancelled không tự chứng minh mọi side effect và cleanup đã kết thúc.

## 9. remove-on-cancel: tránh giữ task đã hủy trong queue

Theo mặc định, task bị hủy có thể vẫn nằm trong delayed work queue cho đến khi delay hết hoặc queue được purge. Với task có delay rất dài và ứng dụng thường xuyên hủy lịch, queue có thể giữ tham chiếu tới nhiều task không còn cần thiết.

Bật:

```java
scheduler.setRemoveOnCancelPolicy(true);
```

Khi đó, task bị hủy được loại khỏi queue ngay. Đây là lựa chọn hữu ích cho scheduler có nhiều lịch timeout, lịch nhắc hoặc task bị thay thế thường xuyên.

Nếu không bật policy, có thể dùng `purge()` để loại các Future đã hủy khỏi queue tại thời điểm phù hợp:

```java
future.cancel(false);
scheduler.purge();
```

`purge()` có thể cần duyệt queue, vì vậy không nên gọi quá thường xuyên trong đường xử lý nóng. Với ứng dụng có cancellation thường xuyên, `setRemoveOnCancelPolicy(true)` thường đơn giản hơn.

**Lưu ý:** remove-on-cancel chỉ quản lý entry đã hủy trong queue. Nó không giới hạn tổng số task mới được nhận và không thay thế admission control.

## 10. Periodic task và shutdown

Hai API periodic có ngữ nghĩa thời gian khác nhau nhưng chịu chính sách shutdown periodic giống nhau.

### 10.1. Fixed-rate

```java
ScheduledFuture<?> fixedRate = scheduler.scheduleAtFixedRate(
        this::refreshMetrics,
        0,
        10,
        TimeUnit.SECONDS);
```

Các lần bắt đầu được lên lịch theo nhịp 10 giây. Nếu một lần chạy kéo dài hơn 10 giây, lần tiếp theo có thể bắt đầu muộn sau khi lần trước kết thúc; chúng không chạy chồng lấn.

Khi shutdown:

- Mặc định `continueExistingPeriodicTasksAfterShutdownPolicy` là false, chuỗi định kỳ bị dừng.
- Nếu đặt true, các lần chạy tiếp tục sau shutdown cho đến khi bị hủy hoặc executor dừng theo cách khác.
- Nếu một lần chạy ném exception không được xử lý, các lần tiếp theo bị suppressed dù policy shutdown cho phép tiếp tục.

### 10.2. Fixed-delay

```java
ScheduledFuture<?> fixedDelay = scheduler.scheduleWithFixedDelay(
        this::pollRemoteStatus,
        0,
        10,
        TimeUnit.SECONDS);
```

Khoảng 10 giây được tính từ khi lần chạy trước kết thúc đến khi lần tiếp theo bắt đầu.

Khi shutdown, policy periodic vẫn áp dụng: mặc định các lần chạy tiếp theo không tiếp tục. Nếu lần hiện tại đang chạy khi gọi `shutdown()`, nó có thể hoàn tất bình thường; `shutdownNow()` mới nỗ lực interrupt worker.

### 10.3. Không để exception làm lịch biến mất âm thầm

Một periodic task ném unchecked exception có thể khiến các lần chạy sau không được thực hiện. Có thể bọc phần nghiệp vụ để ghi nhận lỗi và quyết định có tiếp tục:

```java
Runnable guardedRefresh = () -> {
    try {
        refreshCache();
    } catch (RuntimeException failure) {
        logger.error("Scheduled refresh failed", failure);
        // Chính sách ứng dụng: tiếp tục chu kỳ sau nếu lỗi có thể phục hồi.
    }
};
```

Không bắt mọi `Throwable` rồi bỏ qua. Các lỗi nghiêm trọng của JVM không nên bị che giấu. Nếu task cần retry, hãy định nghĩa retry/backoff rõ ràng thay vì vô tình tạo vòng lặp lỗi không giới hạn.

## 11. Graceful shutdown cho một ứng dụng thực tế

Một quy trình dừng service thường có các bước:

1. **Ngừng ingress:** không nhận request hoặc event mới có thể tạo thêm công việc.
2. **Ngừng nguồn phát lịch:** quyết định dừng periodic task và các trigger tạo job mới.
3. **Chọn delayed policy:** hoàn tất các task một lần còn chờ hay hủy task chưa đến hạn.
4. **Gọi shutdown:** yêu cầu executor dừng có trật tự.
5. **Chờ có thời hạn:** dùng `awaitTermination`.
6. **Escalate:** nếu quá hạn, gọi `shutdownNow()` và xử lý task chưa bắt đầu.
7. **Chờ/quan sát lần cuối:** xác nhận worker kết thúc, ghi nhận task chưa hoàn thành.
8. **Đóng tài nguyên phụ thuộc:** database client, HTTP client, connection pool và các dịch vụ được task sử dụng.

Thứ tự cụ thể phụ thuộc kiến trúc. Nếu scheduler chỉ kích hoạt task trên một executor khác, cần dừng scheduler trước để không phát thêm task, sau đó mới shutdown executor xử lý. Nếu task scheduled đang dùng tài nguyên downstream, chỉ đóng tài nguyên sau khi các task đang chạy đã kết thúc hoặc đã được xử lý theo chính sách timeout.

### 11.1. Ví dụ helper graceful shutdown

```java
import java.util.List;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

static void stopScheduler(ScheduledThreadPoolExecutor scheduler) {
    // Ví dụ service này bỏ qua các delayed one-shot chưa đến hạn.
    scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);

    // Không tiếp tục periodic task sau khi service bắt đầu dừng.
    scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);

    // Giải phóng entry của task bị hủy khỏi queue ngay.
    scheduler.setRemoveOnCancelPolicy(true);

    scheduler.shutdown();

    try {
        if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
            List<Runnable> notStarted = scheduler.shutdownNow();

            // Ứng dụng thật cần ghi nhận/recover các task nghiệp vụ này.
            System.err.println("Tasks not started: " + notStarted.size());

            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Scheduler did not terminate in time");
            }
        }
    } catch (InterruptedException interrupted) {
        List<Runnable> notStarted = scheduler.shutdownNow();
        System.err.println("Shutdown interrupted; pending: " + notStarted.size());
        Thread.currentThread().interrupt();
    }
}
```

Helper minh họa một chính sách dừng service: bỏ các task trễ chưa đến hạn và dừng chu kỳ định kỳ. Nếu nghiệp vụ yêu cầu hoàn tất delayed task đã nhận, không đặt delayed policy thành false; thay vào đó, thiết kế timeout phù hợp với thời gian trễ còn lại và SLA dừng ứng dụng.

Khi thread gọi helper bị interrupt, helper gọi `shutdownNow()` rồi khôi phục interrupt status. Nếu ứng dụng cần tiếp tục chờ sau khi bị interrupt, phải có một chính sách riêng; không nên âm thầm xóa tín hiệu.

## 12. Scheduled task gọi executor khác: hai lifecycle riêng

Một scheduler thường chỉ làm nhiệm vụ kích hoạt, còn công việc nặng được gửi sang executor khác:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(1);

ExecutorService workerPool = Executors.newFixedThreadPool(4);

scheduler.scheduleWithFixedDelay(
        () -> workerPool.execute(this::performBatch),
        0,
        1,
        TimeUnit.MINUTES);
```

Trong mẫu này, task scheduled kết thúc ngay sau khi gọi `workerPool.execute`. Vì vậy:

- Scheduler termination chỉ chứng minh các trigger của scheduler đã kết thúc.
- Nó không chứng minh mọi batch đã gửi sang `workerPool` hoàn tất.
- Shutdown scheduler trước để ngừng phát batch mới.
- Sau đó shutdown worker pool và chờ worker hoàn tất.
- Nếu worker pool bị shutdown trước khi scheduler dừng, một trigger có thể cố submit task và nhận rejection.

Quy trình:

```text
1. Ngừng nguồn tạo yêu cầu mới.
2. Shutdown scheduler để dừng trigger.
3. Await scheduler termination.
4. Shutdown worker pool để hoàn tất batch đã nhận.
5. Nếu quá hạn, shutdownNow và xử lý batch chưa bắt đầu.
6. Đóng tài nguyên mà batch sử dụng.
```

Nếu task scheduled cần biết batch đã xong trước khi lên lịch lần tiếp theo, hãy dùng một cơ chế điều phối phù hợp; đừng giả định việc submit thành công đồng nghĩa batch đã hoàn tất.

## 13. Cấu hình core thread và queue trong scheduler

`ScheduledThreadPoolExecutor` có `corePoolSize` là số worker lõi. Hàng đợi trì hoãn nội bộ không giới hạn theo capacity cấu hình.

Các điểm cần nhớ:

- `maximumPoolSize` thường không có tác dụng hữu ích vì scheduler sử dụng delayed queue không giới hạn.
- Tăng `maximumPoolSize` không phải cách thông thường để tăng năng lực scheduler; hãy cân nhắc core pool size và thời gian task.
- Đặt core size bằng 0 hoặc bật `allowCoreThreadTimeOut(true)` thường không được khuyến nghị, vì có thể khiến không còn thread xử lý task khi task đến hạn.
- Một periodic task chạy lâu có thể chiếm worker; các task khác cần worker còn lại hoặc phải chờ.
- Tăng worker không sửa được dependency deadlock, tài nguyên downstream bị cạn hoặc task chạy vô hạn.

Nếu task scheduled chỉ làm trigger nhanh rồi giao việc sang executor khác, scheduler thường nên có số worker nhỏ phù hợp. Nếu task trực tiếp làm việc blocking lâu, phải sizing dựa trên số task đồng thời, latency và tài nguyên được giữ.

### 13.1. Queue lớn không phải backpressure

Delayed queue không cung cấp capacity giới hạn để tự từ chối lịch mới theo số lượng. Nếu API liên tục schedule hàng triệu timeout hoặc lịch một lần trong tương lai, queue có thể giữ nhiều đối tượng và gây áp lực heap.

Ứng dụng nên:

- Giới hạn số lịch đang hoạt động theo tenant hoặc loại tác vụ.
- Hủy lịch cũ khi được thay thế.
- Bật remove-on-cancel nếu có cancellation thường xuyên.
- Theo dõi số task chờ và tuổi của task.
- Lưu lịch dài hạn ở hệ thống bền vững nếu số lượng hoặc thời gian vượt phạm vi một scheduler trong bộ nhớ.

## 14. Theo dõi lỗi và trạng thái task

`ScheduledFuture` cho phép quan sát một task cụ thể:

```java
if (future.isCancelled()) {
    // Task đã bị hủy.
} else if (future.isDone()) {
    // Task hoàn tất hoặc kết thúc bất thường.
}
```

Với task một lần, gọi `get()` sau khi hoàn tất để lấy kết quả hoặc nhận `ExecutionException`. Với periodic task, `get()` thường chờ cho đến khi chuỗi bị hủy hoặc kết thúc bất thường.

Một điểm dễ bỏ sót: `ScheduledThreadPoolExecutor` bọc task trong Future. Exception của task thường được lưu trong Future thay vì thoát trực tiếp khỏi `run()` của worker. Vì vậy, `afterExecute(Runnable, Throwable)` có thể nhận `Throwable == null` dù scheduled task thất bại. Nếu cần observability, hãy giữ ScheduledFuture, kiểm tra trạng thái và đọc nguyên nhân qua `get()` khi đã hoàn tất.

Các metric nên theo dõi:

- Số task scheduled đang chờ và số periodic task đang hoạt động.
- Số task bị hủy và tỷ lệ hủy.
- Độ trễ từ lúc task đủ điều kiện đến lúc bắt đầu thực thi.
- Thời gian chạy của mỗi task và số lần lỗi.
- Thời gian graceful shutdown và số task chưa bắt đầu sau shutdownNow.
- Số lần trigger gửi task sang executor downstream bị rejection.

Đừng dùng một giá trị queue size đơn lẻ làm bằng chứng task đã hoàn tất; cần phân biệt task đang chờ, đang chạy, bị hủy và đã hoàn thành.

## 15. Các lỗi thường gặp khi dừng scheduler

| Ngộ nhận/cách làm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `shutdown()` nghĩa là mọi task dừng ngay | Delayed task mặc định vẫn có thể chạy; task đang chạy tiếp tục | Chọn shutdown policies và chờ termination |
| Quên delayed-task policy mặc định true | Task trễ dài có thể kéo dài thời gian shutdown | Đặt false nếu nghiệp vụ cho phép bỏ task chưa đến hạn |
| Đặt periodic policy true nhưng không hủy future | Scheduler có thể không terminated | Giữ false hoặc quản lý hủy periodic task rõ ràng |
| Gọi `awaitTermination()` mà chưa shutdown | Chỉ chờ; không khởi động quá trình dừng | Gọi shutdown trước |
| Nghĩ `shutdownNow()` cưỡng bức dừng task | Task không phản hồi interrupt vẫn chạy | Cooperative cancellation và timeout |
| Nghĩ Future cancelled nghĩa là cleanup xong | Task có thể còn đang unwind/cleanup | Dùng tín hiệu hoàn tất riêng nếu cần |
| Hủy task nhưng không bật remove-on-cancel | Task trễ dài có thể còn giữ trong queue | Bật `setRemoveOnCancelPolicy(true)` hoặc purge |
| Shutdown worker pool trước scheduler | Trigger còn chạy có thể submit vào executor đã dừng | Dừng nguồn phát trước, rồi dừng executor xử lý |
| Scheduler terminated nghĩa là batch downstream đã xong | Trigger chỉ submit task rồi kết thúc | Chờ lifecycle của downstream executor riêng |
| Periodic task ném exception nhưng không theo dõi | Các lần chạy tiếp theo bị suppressed | Giữ Future, log và định nghĩa retry |
| Dùng maximumPoolSize để mở rộng scheduler | Queue trì hoãn không giới hạn khiến max thường không hữu ích | Điều chỉnh core size và tách workload |
| Xem scheduler là hệ thống lịch bền vững | Task trong bộ nhớ mất khi tiến trình dừng/crash | Lưu lịch nghiệp vụ bền vững ở hệ thống phù hợp |

## 16. Bài tập tự đánh giá

### Bài 1. Delayed one-shot mặc định

Một task được schedule với delay 20 phút. Ứng dụng gọi `shutdown()` ngay sau đó và giữ chính sách mặc định. Task có thể chạy không? `awaitTermination(5, MINUTES)` có thể trả false không?

**Đáp án:** Có, task đã được nhận có thể chạy sau khi đến hạn vì delayed-task policy mặc định true. Nếu còn 15 phút trước khi task đến hạn, await 5 phút có thể timeout và trả false.

### Bài 2. Periodic task mặc định

Một `scheduleAtFixedRate` đang chạy. Ứng dụng gọi `shutdown()`. Các lần chạy tiếp theo có tiếp tục không?

**Đáp án:** Không theo chính sách mặc định, vì continue-existing-periodic policy mặc định false. Lần thực thi hiện tại có thể hoàn tất; chuỗi periodic bị dừng.

### Bài 3. Bật periodic continuation

Nếu đặt `setContinueExistingPeriodicTasksAfterShutdownPolicy(true)` rồi gọi `shutdown()`, điều gì có thể xảy ra với termination?

**Đáp án:** Periodic task đã tồn tại tiếp tục chạy sau shutdown. Nếu không hủy chúng, scheduler có thể không terminated và `awaitTermination` có thể chờ đến timeout.

### Bài 4. cancel(false)

Periodic task đang chạy và nhận `cancel(false)`. Nó có bị interrupt ngay không?

**Đáp án:** Không. Lần chạy hiện tại có thể tiếp tục đến hết; các lần chạy tiếp theo bị ngăn. Dùng cancel(true) nếu muốn thử interrupt lần đang chạy, nhưng task vẫn phải hợp tác.

### Bài 5. remove-on-cancel

Một ứng dụng tạo hàng chục nghìn timeout có delay một giờ; nhiều timeout bị hủy sau vài giây. Vì sao nên cân nhắc bật remove-on-cancel?

**Đáp án:** Nếu không bật, task bị hủy có thể còn nằm trong queue đến khi delay hết hoặc purge, tiếp tục giữ tham chiếu. Bật policy để gỡ ngay và giảm retention trong heap.

### Bài 6. Hai executor

Scheduler mỗi phút submit một batch vào worker pool rồi kết thúc trigger. Sau khi scheduler terminated, có thể kết luận mọi batch đã hoàn tất không?

**Đáp án:** Không. Scheduler chỉ quản lý trigger. Cần shutdown và await worker pool riêng để biết batch đã kết thúc.

### Bài 7. shutdownNow

Sau `shutdownNow()`, một task đang chạy bỏ qua interrupt. Có thể khẳng định worker đã kết thúc không?

**Đáp án:** Không. shutdownNow chỉ nỗ lực interrupt. Task phải phản hồi interrupt hoặc kết thúc tự nhiên; cần chờ termination và có chính sách xử lý task không dừng.

## 17. Checklist lifecycle trước khi phát hành

1. Đã phân loại task một lần, fixed-rate và fixed-delay chưa?
2. Delayed task nào cần được chạy sau khi ứng dụng ngừng nhận việc?
3. Periodic task có dừng theo mặc định hay có yêu cầu tiếp tục đặc biệt?
4. Đã đặt rõ delayed/periodic shutdown policies chưa?
5. Task bị hủy có cần remove-on-cancel để giải phóng queue không?
6. Có giữ ScheduledFuture để hủy và quan sát task không?
7. Có xử lý exception làm periodic task bị suppressed không?
8. Graceful shutdown có gọi shutdown rồi awaitTermination với timeout không?
9. Khi timeout, shutdownNow và interrupt có được xử lý đúng không?
10. Có lưu/recover task nghiệp vụ chưa bắt đầu nếu cần độ bền không?
11. Nếu scheduler submit sang executor khác, đã dừng scheduler trước worker pool chưa?
12. Đã chờ các task downstream và đóng tài nguyên theo đúng thứ tự chưa?
13. Có giám sát queue, delay, execution time, rejection và shutdown duration không?
14. Đã kiểm thử shutdown khi có delayed task dài, periodic task đang chạy, task bị hủy và task không phản hồi interrupt chưa?

## 18. Tài liệu tham khảo

- [Java SE 25 API — `ScheduledThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): scheduling semantics, shutdown policies, remove-on-cancel và lifecycle.
- [Java SE 25 API — `ScheduledExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): `schedule`, `scheduleAtFixedRate` và `scheduleWithFixedDelay`.
- [Java SE 25 API — `ScheduledFuture`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html): Future của tác vụ được lên lịch.
- [Java SE 25 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow` và `awaitTermination`.
- [Java SE 25 API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker lifecycle, queue, shutdown và rejection.

**Ghi nhớ:** Vòng đời scheduler phụ thuộc vào loại task và ba chính sách: delayed task có chạy sau shutdown không, periodic task có tiếp tục không và task đã hủy có được gỡ khỏi queue ngay không. Hãy ngừng nguồn phát việc, chọn policy theo nghiệp vụ, gọi `shutdown()` rồi chờ có thời hạn; chỉ dùng `shutdownNow()` như nỗ lực interrupt. Nếu scheduler kích hoạt executor khác, phải quản lý và chờ cả hai lifecycle riêng.
