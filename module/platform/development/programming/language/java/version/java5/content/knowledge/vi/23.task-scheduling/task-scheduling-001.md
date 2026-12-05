# ScheduledExecutorService và tác vụ chạy sau độ trễ

## 1. Lập lịch tác vụ thay vì tự tạo thread và sleep

Nhiều ứng dụng cần thực hiện một công việc sau một khoảng thời gian: gửi nhắc nhở sau vài giây, thử lại một thao tác sau khi dịch vụ tạm thời lỗi, làm mới dữ liệu định kỳ hoặc kiểm tra trạng thái theo chu kỳ.

Một cách viết dễ gặp là tạo thread rồi gọi `Thread.sleep(...)` trước khi thực hiện công việc. Cách này có thể dùng cho ví dụ nhỏ, nhưng khi có nhiều tác vụ, ứng dụng phải tự quản lý thread, interruption, lịch chạy, trạng thái và việc dừng từng tác vụ.

`ScheduledExecutorService` trong `java.util.concurrent` cung cấp API lập lịch dựa trên executor:

- Chạy một tác vụ sau một độ trễ.
- Chạy một tác vụ định kỳ theo chu kỳ cố định.
- Chạy một tác vụ định kỳ với khoảng nghỉ tính từ khi lần chạy trước kết thúc.
- Nhận `ScheduledFuture` để theo dõi, lấy kết quả hoặc yêu cầu hủy.

API này được giới thiệu từ Java 5 và vẫn là nền tảng chuẩn trong Java hiện đại. Nó phù hợp cho các tác vụ nền có lịch tương đối trong một tiến trình JVM. Nó không phải bộ lập lịch thời gian thực, không tự lưu lịch qua lần khởi động lại JVM và không thay thế hệ thống lập lịch phân tán hoặc lịch theo ngày giờ nghiệp vụ.

Bài thuộc chương **Lập lịch tác vụ** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào `schedule`, `scheduleAtFixedRate`, `scheduleWithFixedDelay`, cách dùng `ScheduledFuture`, xử lý lỗi, hủy tác vụ và quản lý vòng đời scheduler.

## 2. ScheduledExecutorService là gì?

`ScheduledExecutorService` mở rộng `ExecutorService` và bổ sung các phương thức để lên lịch thực thi:

```java
public interface ScheduledExecutorService extends ExecutorService {
    ScheduledFuture<?> schedule(
        Runnable command,
        long delay,
        TimeUnit unit
    );

    <V> ScheduledFuture<V> schedule(
        Callable<V> callable,
        long delay,
        TimeUnit unit
    );

    ScheduledFuture<?> scheduleAtFixedRate(
        Runnable command,
        long initialDelay,
        long period,
        TimeUnit unit
    );

    ScheduledFuture<?> scheduleWithFixedDelay(
        Runnable command,
        long initialDelay,
        long delay,
        TimeUnit unit
    );
}
```

Một số cách tạo scheduler:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);
```

Hoặc khi chỉ cần một worker lập lịch:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
```

Vai trò của các thành phần:

| Thành phần | Vai trò |
| --- | --- |
| `ScheduledExecutorService` | API nhận tác vụ có độ trễ hoặc chạy định kỳ |
| `ScheduledThreadPoolExecutor` | Triển khai chuẩn dựa trên thread pool |
| `TimeUnit` | Đơn vị thời gian như milliseconds, seconds, minutes |
| `ScheduledFuture<V>` | Handle cho tác vụ đã lên lịch, kế thừa `Future<V>` và `Delayed` |
| `Runnable` | Tác vụ không trả kết quả |
| `Callable<V>` | Tác vụ trả kết quả và có thể ném ngoại lệ |

Thông thường, ứng dụng dùng `Executors.newScheduledThreadPool(...)` hoặc `Executors.newSingleThreadScheduledExecutor()` để tạo scheduler mà không cần tự khởi tạo `ScheduledThreadPoolExecutor`.

## 3. Chạy một lần sau độ trễ bằng schedule

`schedule` nhận một tác vụ, độ trễ và đơn vị thời gian. Tác vụ đủ điều kiện chạy sau khi độ trễ trôi qua và khi scheduler có worker sẵn sàng.

### 3.1. Schedule một Runnable

```java
ScheduledFuture<?> reminder = scheduler.schedule(
    new Runnable() {
        @Override
        public void run() {
            System.out.println("Đã đến lúc gửi nhắc nhở");
        }
    },
    5,
    TimeUnit.SECONDS
);
```

Lời gọi `schedule` trả về ngay với `ScheduledFuture<?>`; caller không cần chờ đủ năm giây mới nhận handle.

`ScheduledFuture` cho phép:

- Kiểm tra trạng thái bằng `isDone()` và `isCancelled()`.
- Hủy tác vụ bằng `cancel(...)`.
- Chờ tác vụ hoàn tất bằng `get()`.
- Chờ có giới hạn bằng `get(timeout, unit)`.

Với `Runnable`, `get()` trả `null` nếu tác vụ hoàn tất bình thường. Nếu tác vụ ném ngoại lệ, `get()` ném `ExecutionException` với nguyên nhân gốc nằm trong `getCause()`.

### 3.2. Schedule một Callable để lấy kết quả

Nếu cần kết quả, dùng overload nhận `Callable<V>`:

```java
ScheduledFuture<String> future = scheduler.schedule(
    new Callable<String>() {
        @Override
        public String call() {
            return "REPORT_READY";
        }
    },
    2,
    TimeUnit.SECONDS
);

String status = future.get();
```

`future.get()` chờ nếu tác vụ chưa hoàn tất. Nếu không muốn caller chờ vô hạn, có thể dùng overload có timeout.

### 3.3. Độ trễ không phải thời điểm bắt đầu chính xác

Độ trễ là khoảng thời gian tối thiểu trước khi tác vụ đủ điều kiện được thực thi. Nó **không phải cam kết tác vụ bắt đầu đúng tại thời điểm đó**.

Ví dụ, nếu đặt delay 5 giây:

- Scheduler có thể bắt đầu tác vụ sau khoảng 5 giây nếu worker sẵn sàng.
- Nếu tất cả worker đang bận, tác vụ có thể bắt đầu muộn hơn.
- Tác vụ khác có thể chiếm worker lâu, làm tăng độ trễ thực tế.
- Hệ điều hành và JVM không cung cấp bảo đảm thời gian thực cho thời điểm bắt đầu.

Không dùng `schedule` cho yêu cầu điều khiển thiết bị hoặc deadline thời gian thực cứng. Hãy xem nó là bộ lập lịch tác vụ nền theo thời gian tương đối.

### 3.4. Delay bằng 0 hoặc âm

Với các phương thức `schedule` một lần, delay bằng 0 hoặc âm được xem như yêu cầu thực thi ngay. Tuy nhiên, “ngay” vẫn phụ thuộc khả năng worker nhận task và lịch của JVM; nó không đồng nghĩa chạy đồng bộ trong thread gọi.

Đối với `scheduleAtFixedRate` và `scheduleWithFixedDelay`, `period` hoặc `delay` phải là số dương. Giá trị không dương sẽ bị từ chối bằng `IllegalArgumentException`.

## 4. Chạy định kỳ bằng scheduleAtFixedRate

`scheduleAtFixedRate` lên lịch các lần chạy theo **nhịp thời gian cố định** tính từ thời điểm dự kiến của lần đầu:

```java
ScheduledFuture<?> heartbeat = scheduler.scheduleAtFixedRate(
    new Runnable() {
        @Override
        public void run() {
            sendHeartbeat();
        }
    },
    0,
    10,
    TimeUnit.SECONDS
);
```

Tham số:

1. `command`: tác vụ `Runnable` cần chạy lặp lại.
2. `initialDelay`: thời gian chờ trước lần chạy đầu tiên.
3. `period`: khoảng cách giữa các thời điểm chạy theo lịch.
4. `unit`: đơn vị cho hai tham số thời gian.

Giả sử initial delay là 2 giây và period là 10 giây, các thời điểm mục tiêu có dạng:

```text
T0 + 2s
T0 + 12s
T0 + 22s
T0 + 32s
...
```

Lịch được tính theo nhịp cố định, không phải “chờ 10 giây sau khi lần trước kết thúc”.

### 4.1. Nếu một lần chạy lâu hơn period thì sao?

Giả sử period là 5 giây nhưng một lần thực thi mất 8 giây:

- Lần chạy tiếp theo không bắt đầu đồng thời với lần trước.
- Các lần thực thi của **cùng một periodic task** không chồng lấn.
- Lần tiếp theo có thể bắt đầu muộn ngay sau khi lần trước kết thúc và worker có thể chạy nó.
- Scheduler không tạo nhiều bản chạy song song của cùng một periodic task chỉ để bù thời gian trễ.

Hợp đồng của `ScheduledExecutorService` quy định các lần thực thi liên tiếp của một periodic task không chồng lấn; hành động của lần trước xảy ra trước hành động của lần sau. Điều này hữu ích khi tác vụ cập nhật trạng thái dùng chung theo từng chu kỳ.

Tuy nhiên, nếu task thường xuyên chạy lâu hơn period, lịch sẽ không đạt nhịp mong muốn. Cần cân nhắc giảm công việc mỗi lần, tăng period hoặc chọn chiến lược fixed delay.

### 4.2. Fixed rate không phải cơ chế chạy song song cùng một task

Tên “fixed rate” dễ khiến người học nghĩ scheduler sẽ tạo một thread mới ở mỗi mốc thời gian. Không phải vậy. Một periodic task cụ thể không chạy chồng lấn với chính nó, dù các task khác trong scheduler vẫn có thể chạy trên worker khác.

Nếu cần xử lý nhiều sự kiện độc lập song song, hãy tách chúng thành các task riêng và quản lý giới hạn concurrency; không dựa vào việc một periodic task tự nhân bản khi bị chậm.

## 5. Chạy định kỳ bằng scheduleWithFixedDelay

`scheduleWithFixedDelay` tính khoảng nghỉ từ khi **lần chạy trước kết thúc** tới khi lần kế tiếp bắt đầu:

```java
ScheduledFuture<?> cleanup = scheduler.scheduleWithFixedDelay(
    new Runnable() {
        @Override
        public void run() {
            cleanExpiredRecords();
        }
    },
    1,
    15,
    TimeUnit.MINUTES
);
```

Nếu mỗi lần cleanup mất thời gian khác nhau, thời điểm chạy tiếp theo sẽ dịch theo thời điểm kết thúc thực tế.

Ví dụ, delay là 10 giây:

```text
Lần 1: bắt đầu 00s ---- kết thúc 03s
                              |
                              +-- chờ 10s
Lần 2: bắt đầu 13s ---- kết thúc 20s
                              |
                              +-- chờ 10s
Lần 3: bắt đầu 30s ...
```

Khác biệt với fixed rate:

- `scheduleAtFixedRate` cố gắng giữ nhịp theo các mốc định kỳ.
- `scheduleWithFixedDelay` giữ khoảng nghỉ ổn định sau mỗi lần hoàn tất.
- Cả hai đều không chạy chồng lấn các lần thực thi của cùng một periodic task.
- Cả hai yêu cầu period/delay dương.

### 5.1. Chọn fixed rate hay fixed delay?

| Nhu cầu | Phương thức thường phù hợp | Lý do |
| --- | --- | --- |
| Phát heartbeat theo nhịp định kỳ | `scheduleAtFixedRate` | Mốc chạy dựa trên lịch cố định |
| Đọc metric định kỳ, cần nhịp đo tương đối đều | `scheduleAtFixedRate` | Không cộng thời gian chạy task vào khoảng period |
| Dọn dữ liệu, chờ một khoảng sau khi cleanup xong | `scheduleWithFixedDelay` | Mỗi lần chạy cách lần trước một khoảng nghỉ cố định |
| Poll dịch vụ bên ngoài, không muốn request dồn dập sau lần trước chạy lâu | `scheduleWithFixedDelay` | Có khoảng nghỉ sau lần thực thi kết thúc |
| Tác vụ có thời gian chạy biến động và cần nghỉ đủ trước lần tiếp theo | `scheduleWithFixedDelay` | Delay tính từ thời điểm hoàn tất |

Đừng chọn chỉ dựa vào tên. Hãy viết ra mốc bắt đầu/kết thúc mong muốn rồi xác định khoảng thời gian cần đo từ **mốc lịch** hay từ **lúc task hoàn tất**.

## 6. ScheduledFuture và theo dõi tác vụ

`ScheduledFuture<V>` mở rộng `Delayed` và `Future<V>`. Nó đại diện cho một tác vụ đã được lên lịch, có thể một lần hoặc định kỳ.

Các phương thức hữu ích:

| Phương thức | Ý nghĩa |
| --- | --- |
| `get()` | Chờ kết quả hoặc trạng thái cuối |
| `get(timeout, unit)` | Chờ có giới hạn |
| `isDone()` | Kiểm tra tác vụ đã hoàn tất, thất bại hoặc bị hủy |
| `isCancelled()` | Kiểm tra tác vụ đã bị hủy |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy |
| `getDelay(unit)` | Ước lượng độ trễ còn lại trước thời điểm chạy, theo đơn vị chỉ định |
| `compareTo(Delayed)` | So sánh thời điểm trễ theo hợp đồng `Delayed` |

Với tác vụ một lần, `get()` trả kết quả khi hoàn tất bình thường. Với tác vụ định kỳ, `get()` thường không trả bình thường khi lịch vẫn tiếp tục chạy; nó chờ cho tới khi tác vụ bị hủy hoặc kết thúc bất thường. Vì thế, không gọi `get()` trên periodic future ở luồng điều khiển nếu mục đích là chỉ chờ lần chạy kế tiếp.

`isDone()` của periodic future thường vẫn là `false` khi các lần chạy tiếp tục bình thường. Nó chuyển thành `true` khi tác vụ bị hủy hoặc kết thúc do lỗi.

### 6.1. Hủy một tác vụ đã lên lịch

```java
ScheduledFuture<?> reminder = scheduler.schedule(
    task,
    1,
    TimeUnit.HOURS
);

// Khi người dùng hủy nhắc nhở:
boolean cancelled = reminder.cancel(false);
```

`cancel(false)` yêu cầu hủy mà không yêu cầu interrupt tác vụ đang chạy. Nếu task đã bắt đầu, nó có thể tiếp tục chạy.

`cancel(true)` yêu cầu interrupt thread đang chạy nếu implementation có thể xác định thread đó. Đây vẫn là yêu cầu hợp tác; tác vụ phải phản ứng với interrupt. Không được giả định cancellation cưỡng bức chấm dứt mã hoặc rollback side effect.

Với periodic task, hủy future ngăn các lần chạy tiếp theo. Nếu một lần đang chạy, lựa chọn tham số interrupt quyết định có yêu cầu ngắt lần chạy đó hay không.

### 6.2. Xử lý interruption trong tác vụ

Một tác vụ nền nên dọn dẹp tài nguyên và tôn trọng yêu cầu ngắt:

```java
Runnable task = new Runnable() {
    @Override
    public void run() {
        try {
            performWork();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return;
        } finally {
            releaseResources();
        }
    }
};
```

Nếu API mà task gọi ném `InterruptedException`, không nên bắt rồi bỏ qua. Nếu không thể truyền ngoại lệ ra ngoài, khôi phục cờ interrupt và kết thúc hoặc chuyển trạng thái theo hợp đồng của task.

## 7. Ngoại lệ trong periodic task có thể dừng lịch lặp

Đây là một điểm vận hành rất quan trọng.

Nếu một lần chạy của task được lên lịch bằng `scheduleAtFixedRate` hoặc `scheduleWithFixedDelay` kết thúc do ném ngoại lệ, các lần chạy tiếp theo của periodic task đó sẽ bị suppress (không tiếp tục được lập lịch).

Ví dụ:

```java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
    new Runnable() {
        @Override
        public void run() {
            refreshCache(); // Nếu ném RuntimeException, lịch có thể dừng.
        }
    },
    0,
    1,
    TimeUnit.MINUTES
);
```

Scheduler không tự động chạy lại periodic task sau khi lần thực thi trước ném ngoại lệ. Future chuyển sang trạng thái hoàn tất bất thường; caller có thể quan sát lỗi bằng `get()` và nhận `ExecutionException`.

Nếu muốn lịch tiếp tục sau một lỗi nghiệp vụ có thể phục hồi, cần xử lý ngoại lệ bên trong task một cách có chủ đích:

```java
Runnable resilientTask = new Runnable() {
    @Override
    public void run() {
        try {
            refreshCache();
        } catch (RecoverableException ex) {
            logFailure(ex);
            // Quyết định bỏ qua lần này để chu kỳ sau thử lại.
        }
    }
};
```

Không nên bắt `Throwable` rồi bỏ qua tất cả lỗi. Một số lỗi như `OutOfMemoryError` hoặc lỗi nghiêm trọng của JVM không nên bị che giấu để tiếp tục chạy như bình thường. Chỉ bắt những loại lỗi mà ứng dụng có chính sách phục hồi rõ ràng, ghi nhận đầy đủ và giữ trạng thái nhất quán.

### 7.1. Quan sát lỗi của one-shot task

Với `schedule(Runnable)`, lỗi từ `run()` được lưu trong `ScheduledFuture`. Nếu caller bỏ future và không có cơ chế logging khác, lỗi có thể khó được quan sát.

Có thể bọc task để ghi nhận lỗi:

```java
Runnable monitored = new Runnable() {
    @Override
    public void run() {
        try {
            sendReminder();
        } catch (RuntimeException ex) {
            logFailure(ex);
            throw ex; // Vẫn giữ trạng thái thất bại của Future.
        }
    }
};
```

Nếu ném lại exception, future phản ánh task thất bại. Nếu chỉ ghi log và không ném lại, future có thể hoàn tất bình thường; chỉ làm vậy khi chính sách nghiệp vụ cho phép coi lỗi đã được xử lý.

## 8. Một scheduler có thể chạy nhiều task

`ScheduledThreadPoolExecutor` dùng một số worker được cấu hình bởi `corePoolSize`. Các task khác nhau có thể thực thi đồng thời nếu còn worker rảnh. Với scheduler một thread, một task chạy lâu có thể làm các task khác bị trễ.

Ví dụ tạo pool hai worker:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);
```

Điều này cho phép hai tác vụ độc lập chạy đồng thời, nhưng không có nghĩa một periodic task cụ thể tự chồng lấn với lần chạy trước của chính nó.

### 8.1. MaximumPoolSize không phải cách tăng năng lực cho ScheduledThreadPoolExecutor

`ScheduledThreadPoolExecutor` sử dụng một delayed work queue không giới hạn. Vì vậy, cấu hình `maximumPoolSize` lớn hơn `corePoolSize` không phải cơ chế hữu ích để mở rộng scheduler theo kiểu queue đầy rồi tăng worker như `ThreadPoolExecutor` dùng bounded queue.

Nên chọn `corePoolSize` dựa trên số tác vụ có thể block hoặc chạy lâu đồng thời, tránh để một tác vụ chậm làm trễ mọi lịch khác. Không dùng scheduler làm nơi chạy vô hạn các công việc nặng hoặc block không kiểm soát.

Nếu task định kỳ cần khởi chạy công việc nặng, có thể để scheduler chỉ phát tín hiệu rồi giao công việc sang một executor chuyên trách. Cần có giới hạn số tác vụ outstanding để tránh mỗi tick tạo thêm một backlog mới.

### 8.2. Không để một tick tạo vô hạn tác vụ con

Ví dụ scheduler chạy mỗi giây, nhưng mỗi lần lại submit một tác vụ mất 30 giây vào executor khác. Nếu không giới hạn, số tác vụ đang chờ sẽ tăng liên tục.

Thiết kế tốt cần một trong các quy tắc:

- Bỏ qua tick mới nếu lần trước vẫn đang xử lý.
- Gộp nhiều lần kích hoạt thành một yêu cầu refresh.
- Giới hạn số tác vụ đang hoạt động và áp dụng backpressure.
- Chọn fixed delay nếu muốn chỉ bắt đầu lần kế tiếp sau khi công việc hoàn tất.

Không coi scheduler là một cơ chế tự điều tiết tải.

## 9. Shutdown và chính sách khi scheduler dừng

`ScheduledExecutorService` là `ExecutorService`, nên cần quản lý vòng đời:

```java
scheduler.shutdown();

if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
    scheduler.shutdownNow();
}
```

`shutdown()` ngừng nhận tác vụ mới, nhưng hành vi với các task đã lên lịch còn phụ thuộc chính sách của `ScheduledThreadPoolExecutor`.

Hai chính sách quan trọng:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(boolean)`: quyết định các one-shot task đã lên lịch với delay có tiếp tục chạy sau shutdown hay không.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(boolean)`: quyết định periodic task đã lên lịch có tiếp tục sau shutdown hay không.

Mặc định của `ScheduledThreadPoolExecutor`:

| Chính sách | Mặc định |
| --- | --- |
| Existing delayed one-shot tasks sau shutdown | `true` |
| Existing periodic tasks sau shutdown | `false` |
| Xóa task đã cancel khỏi queue ngay lập tức | `false` |

Vì vậy, sau `shutdown()`, các one-shot task đã lên lịch có thể vẫn chờ tới thời điểm của chúng rồi chạy; periodic task hiện có không tiếp tục theo mặc định.

Nếu ứng dụng muốn hủy các delayed task còn chờ khi shutdown, có thể cấu hình policy tương ứng trước khi shutdown.

### 9.1. Hủy task và loại bỏ khỏi delayed queue

Với `ScheduledThreadPoolExecutor`, mặc định task đã cancel có thể còn nằm trong delayed queue cho tới khi delay ban đầu trôi qua. Nếu ứng dụng thường xuyên tạo rồi hủy nhiều tác vụ có delay dài, queue có thể giữ các entry đã hủy lâu hơn cần thiết.

Có thể bật:

```java
ScheduledThreadPoolExecutor executor =
        new ScheduledThreadPoolExecutor(2);

executor.setRemoveOnCancelPolicy(true);
```

Khi policy được bật, task bị cancel sẽ được loại khỏi queue ngay lập tức. Đây là lựa chọn hữu ích khi có nhiều lịch nhắc nhở hoặc timeout được tạo và hủy thường xuyên.

Chỉ cần cấu hình trên implementation `ScheduledThreadPoolExecutor`; interface `ScheduledExecutorService` không khai báo setter này.

## 10. Thời gian tương đối, đồng hồ hệ thống và lịch theo ngày giờ

`ScheduledExecutorService` nhận delay/period tương đối, không nhận trực tiếp “chạy lúc 09:00 ngày mai” hoặc quy tắc lịch theo múi giờ.

Độ trễ được triển khai dựa trên thời gian trôi qua (elapsed time), không nên hiểu là phép so sánh trực tiếp với giờ hiển thị của đồng hồ hệ thống. Điều này quan trọng vì đồng hồ hệ thống có thể được điều chỉnh bởi đồng bộ thời gian, người dùng hoặc môi trường vận hành.

Nếu cần chạy sau một khoảng tương đối như “sau 15 phút”, scheduler là lựa chọn phù hợp. Nếu cần lịch theo ngày giờ nghiệp vụ, phải chuyển thời điểm mong muốn thành delay ban đầu và xem xét:

- Múi giờ và thay đổi giờ mùa hè ở môi trường có áp dụng.
- Đồng hồ hệ thống được điều chỉnh sau khi đã tính delay.
- JVM restart: các lịch trong bộ nhớ không tự khôi phục.
- Yêu cầu chạy bền vững, chạy trên nhiều node hoặc tránh thực thi trùng.

Trong Java hiện đại, `java.time` cung cấp các kiểu thời gian và múi giờ rõ nghĩa hơn cho việc tính lịch theo ngày giờ. Nhưng `ScheduledExecutorService` vẫn là bộ lập lịch tương đối trong một JVM; với lịch bền vững hoặc phân tán, dùng một scheduler chuyên dụng hoặc hệ thống điều phối phù hợp.

## 11. Ví dụ hoàn chỉnh: chạy một lần sau delay và lấy kết quả

Ví dụ sau dùng cú pháp tương thích Java 5 cho API cốt lõi. Tạo tệp `DelayedTaskDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class DelayedTaskDemo {

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(1);

        try {
            ScheduledFuture<String> future = scheduler.schedule(
                new Callable<String>() {
                    @Override
                    public String call() {
                        return "REMINDER_SENT";
                    }
                },
                2,
                TimeUnit.SECONDS
            );

            System.out.println("scheduled=" + !future.isDone());

            try {
                String result = future.get(5, TimeUnit.SECONDS);
                System.out.println("result=" + result);
            } catch (TimeoutException ex) {
                future.cancel(true);
                System.out.println("task did not finish in time");
            }
        } finally {
            scheduler.shutdown();

            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
```

Biên dịch và chạy:

```bash
javac DelayedTaskDemo.java
java DelayedTaskDemo
```

Kết quả dự kiến:

```text
scheduled=true
result=REMINDER_SENT
```

Dòng `scheduled=true` không phải bảo đảm chung rằng task luôn chưa bắt đầu tại thời điểm in; nó phản ánh trạng thái ở đúng thời điểm đọc và task có thể chạy rất nhanh trong môi trường khác. Kết quả `result` xuất hiện sau khi Future hoàn tất thành công.

## 12. Ví dụ periodic: so sánh fixed rate và fixed delay

Để quan sát khác biệt, có thể ghi lại thời điểm bắt đầu và kết thúc mỗi lần chạy. Ví dụ dưới đây minh họa cách đo elapsed time bằng `System.nanoTime()`:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PeriodicScheduleDemo {

    private static Runnable createTask(
            final String name,
            final long startNanos,
            final AtomicInteger count,
            final int maxRuns) {

        return new Runnable() {
            @Override
            public void run() {
                int runNumber = count.get() + 1;
                long elapsedMillis =
                        TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - startNanos
                        );

                System.out.println(
                    name + " run=" + runNumber
                    + " elapsedMs=" + elapsedMillis
                );

                try {
                    Thread.sleep(1200);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }

                if (runNumber >= maxRuns) {
                    System.out.println(name + " reached demonstration count");
                }
                // Chỉ báo hoàn tất sau khi phần công việc của lần chạy xong.
                count.incrementAndGet();
            }
        };
    }

    public static void main(String[] args) throws InterruptedException {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(2);

        long start = System.nanoTime();
        AtomicInteger fixedRateCount = new AtomicInteger();
        AtomicInteger fixedDelayCount = new AtomicInteger();

        ScheduledFuture<?> fixedRate = scheduler.scheduleAtFixedRate(
            createTask("fixedRate", start, fixedRateCount, 3),
            0,
            1,
            TimeUnit.SECONDS
        );

        ScheduledFuture<?> fixedDelay = scheduler.scheduleWithFixedDelay(
            createTask("fixedDelay", start, fixedDelayCount, 3),
            0,
            1,
            TimeUnit.SECONDS
        );

        try {
            while (fixedRateCount.get() < 3 || fixedDelayCount.get() < 3) {
                Thread.sleep(100);
            }
        } finally {
            fixedRate.cancel(true);
            fixedDelay.cancel(true);
            scheduler.shutdown();

            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
```

Biên dịch và chạy:

```bash
javac PeriodicScheduleDemo.java
java PeriodicScheduleDemo
```

Ví dụ này dùng thời gian chạy mỗi lần khoảng 1,2 giây và period/delay là 1 giây. Quan sát tổng quát:

- Với fixed rate, mốc mục tiêu dựa trên nhịp 1 giây; khi lần chạy mất lâu hơn period, lần sau không chồng lấn và sẽ chạy muộn sau khi lần trước kết thúc.
- Với fixed delay, sau khi lần chạy kết thúc, scheduler đợi thêm 1 giây mới bắt đầu lần tiếp theo.
- Hai periodic task độc lập có thể chạy đồng thời vì scheduler có hai worker; thứ tự log giữa chúng không cố định.

Đây là ví dụ minh họa thời gian, không phải benchmark hay phép đo thời gian thực. Không dùng giá trị mili giây in ra để suy ra scheduler có độ chính xác cố định trên mọi hệ thống.

## 13. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `Thread.sleep` trong thread riêng cho mọi lịch | Tự quản lý nhiều thread và lifecycle | Dùng `ScheduledExecutorService` |
| Nghĩ delay 5 giây bảo đảm bắt đầu đúng giây thứ 5 | Worker bận hoặc JVM bị tải có thể làm task chạy muộn | Xem delay là thời điểm đủ điều kiện chạy |
| Nhầm fixed rate với fixed delay | Lịch chạy lệch so với mục tiêu | Xác định mốc đo là lịch cố định hay thời điểm kết thúc |
| Cho rằng cùng periodic task chạy chồng lấn | Dự đoán sai concurrency | Các lần chạy liên tiếp của cùng periodic task không overlap |
| Để exception thoát khỏi periodic task | Các lần chạy tiếp theo bị suppress | Xử lý lỗi phục hồi bên trong task có chủ đích |
| Gọi `get` trên periodic Future ở luồng điều khiển | Có thể chờ vô hạn trong khi lịch tiếp tục | Dùng handle để cancel/kiểm tra trạng thái; không chờ kết quả định kỳ như task một lần |
| Gọi `get(timeout)` rồi nghĩ task tự dừng | Worker có thể vẫn chạy | Quyết định cancel và thiết kế task hợp tác interrupt |
| Dùng scheduler một worker cho task block lâu | Các lịch khác bị trễ | Tăng worker phù hợp hoặc tách công việc nặng sang executor khác |
| Tạo task con ở mỗi tick không giới hạn | Backlog tăng liên tục | Giới hạn outstanding, bỏ/gộp tick hoặc dùng fixed delay |
| Nghĩ maximumPoolSize làm scheduler tự mở rộng khi queue đầy | Delayed queue không giới hạn, max không phải cơ chế mở rộng hữu ích | Chọn corePoolSize và thiết kế tải phù hợp |
| Không shutdown scheduler | Worker có thể giữ JVM hoạt động | Quản lý shutdown/awaitTermination |
| Hủy nhiều lịch delay dài nhưng queue vẫn giữ entry | Queue có thể giữ task đã cancel tới khi hết delay | Cân nhắc remove-on-cancel policy |
| Dùng scheduler trong JVM cho lịch bền vững qua restart | Lịch trong bộ nhớ mất khi process dừng | Dùng hệ thống lập lịch bền vững/phân tán |

## 14. Bài tập tự kiểm tra

Hãy chọn API phù hợp và giải thích:

1. Gửi một nhắc nhở một lần sau 30 giây, cần hủy nếu người dùng rời màn hình.
2. Gửi heartbeat theo nhịp mục tiêu mỗi 10 giây, không muốn cộng thời gian chạy heartbeat vào period.
3. Dọn dữ liệu, mỗi lần cần chạy xong rồi nghỉ 5 phút trước khi bắt đầu lần kế tiếp.
4. Một tác vụ định kỳ ném `RuntimeException` ở lần thứ hai. Các lần tiếp theo có tiếp tục tự động không?
5. Một task được schedule sau 1 phút, nhưng caller gọi `get(5, SECONDS)`. Điều gì xảy ra sau 5 giây nếu task chưa chạy?
6. `cancel(true)` có bảo đảm task đang chạy dừng ngay không?
7. Một periodic future vẫn đang chạy bình thường. `get()` có trả về sau mỗi lần chạy không?
8. Scheduler có một worker và task A block 20 giây. Task B được schedule để chạy sau 1 giây. B có chắc bắt đầu đúng sau 1 giây không?
9. Vì sao tăng `maximumPoolSize` không phải cách đúng để xử lý backlog của `ScheduledThreadPoolExecutor`?
10. Khi shutdown, one-shot delayed task và periodic task hiện có có cùng chính sách mặc định không?
11. Nếu cần lịch “mỗi ngày lúc 09:00 theo múi giờ Asia/Ho_Chi_Minh” và phải tồn tại qua restart, `ScheduledExecutorService` một mình có đủ không?
12. Nếu scheduler gửi task con vào executor khác mỗi tick nhưng task con chạy lâu hơn chu kỳ, rủi ro gì phát sinh?

**Gợi ý đáp án:**

1. Dùng `schedule(Runnable, 30, SECONDS)`, giữ `ScheduledFuture` và gọi `cancel` khi không còn cần.
2. Dùng `scheduleAtFixedRate`.
3. Dùng `scheduleWithFixedDelay` với delay 5 phút.
4. Không. Exception làm một lần periodic execution kết thúc bất thường sẽ suppress các lần tiếp theo.
5. `get(timeout)` ném `TimeoutException`; task không tự bị hủy.
6. Không. Nó yêu cầu interrupt; task cần hợp tác với interruption.
7. Không. Future định kỳ thường chỉ có trạng thái cuối khi bị hủy hoặc thất bại; `get()` chờ trạng thái cuối.
8. Không. Worker đang bận nên B có thể chạy muộn.
9. Scheduler dùng delayed queue không giới hạn; `maximumPoolSize` không vận hành như bounded work queue của ThreadPoolExecutor thông thường.
10. Không. Mặc định delayed one-shot task đã lên lịch có thể tiếp tục sau shutdown; periodic task hiện có không tiếp tục.
11. Không. Cần tính lịch theo thời gian/múi giờ và cơ chế lưu lịch bền vững hoặc scheduler chuyên dụng.
12. Số task outstanding và backlog tăng không giới hạn nếu không có admission control hoặc chính sách bỏ/gộp tick.

## 15. Tài liệu tham khảo

- [Java SE API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): hợp đồng schedule một lần và hai kiểu periodic scheduling.
- [Java SE API — ScheduledThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): implementation, worker pool, shutdown policies và remove-on-cancel.
- [Java SE API — ScheduledFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html): handle của tác vụ đã lên lịch.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): kết quả, timeout, cancellation và memory consistency.
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): đơn vị thời gian và chuyển đổi khoảng thời gian.

**Ghi nhớ:** `schedule` chạy một lần sau độ trễ; `scheduleAtFixedRate` giữ nhịp theo mốc lịch; `scheduleWithFixedDelay` nghỉ một khoảng sau khi lần trước kết thúc. `ScheduledFuture` cho phép theo dõi và hủy, nhưng timeout không tự dừng task, interrupt cần được hợp tác và exception trong periodic task sẽ ngăn các lần chạy tiếp theo. Chọn scheduler theo thời gian tương đối, quản lý số worker và backlog, cấu hình shutdown rõ ràng; với lịch theo ngày giờ hoặc cần tồn tại qua restart, dùng cơ chế lập lịch có lifecycle phù hợp hơn.
