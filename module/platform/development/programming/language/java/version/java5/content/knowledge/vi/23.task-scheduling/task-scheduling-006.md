# Ảnh hưởng của ngoại lệ đến các lần chạy tiếp theo

## 1. Bối cảnh và mục tiêu

Java 5 đưa `ScheduledExecutorService` vào gói `java.util.concurrent` để lên lịch chạy tác vụ một lần hoặc chạy định kỳ. API này vẫn được dùng trong Java hiện đại để làm mới cache, kiểm tra trạng thái dịch vụ, dọn dữ liệu hết hạn, lấy số liệu và thực hiện các công việc nền theo chu kỳ.

Một quy tắc quan trọng dễ bị bỏ sót: **nếu một lần chạy của tác vụ định kỳ kết thúc bằng exception, các lần chạy tiếp theo của chính tác vụ đó sẽ bị ngăn lại**. Executor không tự bỏ qua lỗi rồi tiếp tục lịch như thể không có chuyện gì xảy ra.

Quy tắc áp dụng cho cả:

- `scheduleAtFixedRate(...)`: lên lịch theo chu kỳ cố định.
- `scheduleWithFixedDelay(...)`: lên lịch với khoảng nghỉ tính từ khi lần chạy trước kết thúc.

Sau bài học, bạn có thể:

- Phân biệt tác động của exception với tác vụ một lần và tác vụ định kỳ.
- Hiểu trạng thái `ScheduledFuture` khi tác vụ định kỳ thất bại.
- Nhận biết vì sao `Future.get()` ném `ExecutionException`.
- Chủ động quyết định tiếp tục, dừng hoặc thử lại khi một lần chạy lỗi.
- Thiết kế retry có giới hạn, ghi log và quản lý vòng đời scheduler đúng cách.

## 2. Scheduler chạy tác vụ một lần và định kỳ

`ScheduledExecutorService` mở rộng `ExecutorService`, cung cấp bốn phương thức lên lịch chính:

| Phương thức | Hành vi |
| --- | --- |
| `schedule(Runnable, delay, unit)` | Chạy một lần sau thời gian trễ chỉ định. |
| `schedule(Callable<V>, delay, unit)` | Chạy một lần sau thời gian trễ và có kết quả kiểu `V`. |
| `scheduleAtFixedRate(Runnable, initialDelay, period, unit)` | Chạy định kỳ theo mốc thời gian bắt đầu dự kiến cách nhau một khoảng `period`. |
| `scheduleWithFixedDelay(Runnable, initialDelay, delay, unit)` | Chạy định kỳ; tính khoảng `delay` từ lúc lần chạy trước kết thúc đến lần tiếp theo bắt đầu. |

Ví dụ tạo scheduler:

~~~java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);
~~~

Pool có hai worker nên có thể chạy hai tác vụ độc lập cùng lúc. Tuy nhiên, **các lần chạy của cùng một tác vụ định kỳ không chồng lấn nhau**. Nếu một lần chạy chưa kết thúc, lần chạy kế tiếp của chính tác vụ đó chưa bắt đầu. Tác vụ định kỳ khác vẫn có thể chạy trên worker còn lại.

## 3. Exception làm dừng các lần chạy định kỳ tiếp theo

Theo hợp đồng của `ScheduledExecutorService`, nếu một lần thực thi của tác vụ được gửi bằng `scheduleAtFixedRate` hoặc `scheduleWithFixedDelay` kết thúc do exception, các lần thực thi tiếp theo của tác vụ đó bị suppressed (không được lên lịch chạy tiếp).

Ví dụ:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                System.out.println("Bắt đầu kiểm tra");
                throw new IllegalStateException("Không đọc được trạng thái");
            }
        },
        0,
        1,
        TimeUnit.SECONDS);
~~~

Lần chạy đầu tiên ném `IllegalStateException`. Scheduler ghi nhận tác vụ định kỳ đã hoàn tất bất thường; lần chạy thứ hai sau một giây sẽ không diễn ra. Pool vẫn tồn tại và có thể nhận các tác vụ khác, nhưng lịch định kỳ này đã kết thúc.

### Ví dụ quan sát bằng `Future`

`scheduleAtFixedRate` và `scheduleWithFixedDelay` trả về `ScheduledFuture<?>`. Có thể gọi `get()` để quan sát lỗi sau khi tác vụ đã kết thúc bất thường:

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PeriodicFailureDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();
        final AtomicInteger runs = new AtomicInteger();

        ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
                new Runnable() {
                    public void run() {
                        int current = runs.incrementAndGet();
                        System.out.println("Lần chạy " + current);
                        if (current == 2) {
                            throw new IllegalStateException("Lỗi ở lần chạy 2");
                        }
                    }
                },
                0,
                100,
                TimeUnit.MILLISECONDS);

        try {
            future.get();
        } catch (ExecutionException e) {
            System.out.println("Tác vụ định kỳ đã dừng: " + e.getCause());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            System.out.println("isDone = " + future.isDone());       // true
            System.out.println("isCancelled = " + future.isCancelled()); // false
            scheduler.shutdownNow();
        }
    }
}
~~~

Trong ví dụ, lần chạy đầu thành công, lần thứ hai ném exception. `future.get()` chờ đến khi tác vụ định kỳ kết thúc bất thường rồi ném `ExecutionException`; nguyên nhân gốc nằm trong `getCause()`.

Trạng thái cần phân biệt:

- `isDone()` là `true` vì tác vụ định kỳ đã kết thúc, dù kết thúc do exception.
- `isCancelled()` là `false` vì tác vụ không bị hủy bằng thao tác cancel; nó thất bại.
- `get()` ném `ExecutionException` vì lần chạy định kỳ kết thúc bất thường.

Đừng gọi `get()` ngay sau khi đăng ký một tác vụ định kỳ bình thường rồi kỳ vọng nhận kết quả của một lần chạy. Khi tác vụ vẫn tiếp tục chạy định kỳ, `get()` thường chờ cho đến khi tác vụ bị hủy hoặc kết thúc bất thường.

## 4. Phân biệt tác vụ một lần và tác vụ định kỳ

Exception của một tác vụ một lần cũng được lưu trong `ScheduledFuture`, nhưng nó không có “lần chạy kế tiếp” để bị ngăn.

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> oneShot = scheduler.schedule(
        new Runnable() {
            public void run() {
                throw new IllegalArgumentException("Dữ liệu không hợp lệ");
            }
        },
        0,
        TimeUnit.MILLISECONDS);

try {
    oneShot.get();
} catch (ExecutionException e) {
    System.out.println("Tác vụ một lần thất bại: " + e.getCause());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}

// Scheduler vẫn có thể thực thi một tác vụ khác.
scheduler.schedule(
        new Runnable() {
            public void run() {
                System.out.println("Tác vụ tiếp theo vẫn chạy");
            }
        },
        0,
        TimeUnit.MILLISECONDS);
~~~

Tác vụ một lần thất bại không tự động shutdown scheduler. Những tác vụ đã lên lịch khác vẫn có thể chạy. Với tác vụ định kỳ, exception ngăn **các lần chạy tiếp theo của chính lịch đó**, không đồng nghĩa toàn bộ executor dừng hoạt động.

| Tình huống | Trạng thái sau exception |
| --- | --- |
| `schedule(Runnable, ...)` | Tác vụ một lần hoàn tất bất thường; không có lần chạy tiếp theo. |
| `schedule(Callable, ...)` | `ScheduledFuture` hoàn tất bất thường; `get()` ném `ExecutionException`. |
| `scheduleAtFixedRate(...)` | Lịch định kỳ bị chấm dứt; lần chạy tiếp theo bị suppressed. |
| `scheduleWithFixedDelay(...)` | Lịch định kỳ bị chấm dứt; lần chạy tiếp theo bị suppressed. |
| Một tác vụ khác trong cùng scheduler | Vẫn có thể chạy nếu executor chưa shutdown và còn worker. |

## 5. Vì sao exception không tự được bỏ qua?

Scheduler không thể tự quyết định exception nào có thể bỏ qua và exception nào cho thấy trạng thái hệ thống đã không còn đáng tin cậy.

Ví dụ:

- Lỗi kết nối tạm thời có thể được xử lý bằng retry.
- Dữ liệu đầu vào sai có thể cần ghi nhận và bỏ qua bản ghi đó.
- Lỗi cấu hình có thể cần dừng tác vụ để người vận hành sửa.
- Lỗi bất biến dữ liệu có thể yêu cầu dừng và cảnh báo ngay.

Nếu scheduler tự động bỏ qua mọi exception, ứng dụng có thể âm thầm chạy sai trong thời gian dài. Vì vậy, hợp đồng chọn cách an toàn: khi lần chạy định kỳ kết thúc bất thường, nó không tự chạy lại.

`Runnable.run()` không khai báo checked exception. Nếu công việc gọi API có thể ném checked exception như `IOException`, mã phải bắt hoặc chuyển thành exception unchecked. Nếu không xử lý lỗi trong thân `run()`, exception thoát ra sẽ làm dừng lịch định kỳ.

## 6. Muốn lịch tiếp tục: xử lý exception bên trong `run()`

Nếu nghiệp vụ cho phép tiếp tục sau lỗi tạm thời, hãy bắt exception **bên trong tác vụ định kỳ** và để phương thức `run()` kết thúc bình thường:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> refreshTask = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                try {
                    refreshCache();
                    System.out.println("Làm mới cache thành công");
                } catch (IOException e) {
                    System.err.println("Không làm mới được cache: " + e);
                    // Đã xử lý lỗi; run() kết thúc bình thường.
                    // Scheduler sẽ lên lịch lần tiếp theo.
                }
            }
        },
        0,
        30,
        TimeUnit.SECONDS);
~~~

Trong ví dụ, `refreshCache()` là phương thức nghiệp vụ có thể ném `IOException`. Khi lỗi được bắt và không ném tiếp, scheduler xem lần chạy đó đã kết thúc bình thường và tiếp tục lịch sau 30 giây kể từ khi lần chạy hiện tại kết thúc.

Điều này phải là một **quyết định nghiệp vụ có chủ đích**:

- Ghi log hoặc metric để lỗi không bị che giấu.
- Phân loại lỗi có thể phục hồi và lỗi không thể phục hồi.
- Không tiếp tục nếu trạng thái sau lỗi không còn an toàn.
- Có giới hạn số lần lỗi liên tiếp hoặc cơ chế cảnh báo nếu tác vụ thất bại kéo dài.

Không viết `catch (Exception e) {}` rồi bỏ qua. Cách đó khiến lịch vẫn chạy nhưng lỗi biến mất khỏi khả năng quan sát và có thể làm hệ thống âm thầm sai trạng thái.

### Bắt exception rồi ném lại vẫn làm lịch dừng

~~~java
public void run() {
    try {
        refreshCache();
    } catch (IOException e) {
        logFailure(e);
        throw new RuntimeException(e);
    }
}
~~~

Đoạn mã trên ghi log rồi ném exception unchecked. Vì exception vẫn thoát khỏi `run()`, lịch định kỳ sẽ bị chấm dứt. Nếu muốn tiếp tục, xử lý lỗi phải kết thúc bình thường; nếu muốn dừng, có thể ghi nhận lỗi rồi chủ động hủy tác vụ hoặc để exception thoát ra.

## 7. `scheduleAtFixedRate` và `scheduleWithFixedDelay` khi tác vụ lỗi

Hai phương thức có cách tính thời gian khác nhau, nhưng cùng quy tắc về exception: một lần chạy kết thúc bất thường sẽ ngăn các lần chạy tiếp theo.

| Đặc điểm | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Mốc thời gian | Các thời điểm bắt đầu dự kiến theo chu kỳ cố định. | Khoảng nghỉ tính từ khi lần trước kết thúc. |
| Khi tác vụ chạy lâu hơn chu kỳ/khoảng delay | Lần tiếp theo không chồng lấn; có thể bắt đầu muộn ngay khi worker sẵn sàng. | Chờ đủ delay sau khi lần trước hoàn tất. |
| Có chồng lấn cùng một tác vụ? | Không. | Không. |
| Khi một lần chạy ném exception | Lịch dừng; các lần tiếp theo bị suppressed. | Lịch dừng; các lần tiếp theo bị suppressed. |
| Khi exception được bắt bên trong `run()` | Lịch tiếp tục nếu `run()` kết thúc bình thường. | Lịch tiếp tục nếu `run()` kết thúc bình thường. |

Sơ đồ:

~~~text
scheduleAtFixedRate:
Start 1 -------- Start 2 -------- Start 3 -------- Start 4
  |                 |                |
  +-- run OK        +-- exception    +-- không chạy

scheduleWithFixedDelay:
Start 1 -- run OK -- delay -- Start 2 -- exception
                                      |
                                      +-- không có Start 3
~~~

Nếu thời điểm chạy phải cách nhau một khoảng tính từ lúc tác vụ hoàn thành, thường chọn `scheduleWithFixedDelay`. Nếu cần nhịp chạy theo lịch cố định, cân nhắc `scheduleAtFixedRate`. Việc chọn loại nào không thay đổi chính sách exception.

## 8. Thiết kế retry và backoff có kiểm soát

Bắt lỗi để lịch tiếp tục không có nghĩa lúc nào cũng nên thử lại theo chu kỳ cũ. Nếu một dịch vụ phụ thuộc đang ngừng hoạt động, thử lại quá thường xuyên có thể tăng tải và khiến dịch vụ khó phục hồi.

Một chính sách retry tốt nên xác định:

1. Loại lỗi nào được phép thử lại.
2. Số lần thử tối đa hoặc thời hạn retry tổng thể.
3. Khoảng chờ tăng dần (backoff), có thể thêm jitter để tránh nhiều client cùng retry một lúc.
4. Cách ghi nhận lỗi liên tiếp và phát cảnh báo.
5. Thời điểm đưa tác vụ trở lại trạng thái hoạt động bình thường.

Với một tác vụ định kỳ đơn giản, có thể bắt exception và tiếp tục lần chạy tiếp theo theo chu kỳ. Khi cần backoff thay đổi sau từng lỗi, có thể dùng tác vụ một lần `schedule(...)` để lên lịch lần thử kế tiếp với độ trễ được tính theo trạng thái hiện tại. Khi đó cần tự quản lý việc lên lịch lại, giới hạn retry và hủy lịch khi ứng dụng shutdown.

Không nên tạo vòng lặp retry không giới hạn ngay bên trong `run()`: nó chiếm worker và có thể ngăn các tác vụ khác sử dụng scheduler. Cũng không nên gửi vô hạn tác vụ retry vào cùng scheduler mà không kiểm soát backlog.

### Ví dụ quyết định tiếp tục hay dừng

~~~java
public void run() {
    try {
        checkService();
        consecutiveFailures.set(0);
    } catch (TransientServiceException e) {
        int failures = consecutiveFailures.incrementAndGet();
        logRetryableFailure(e, failures);

        if (failures >= MAX_FAILURES) {
            alertOperator(e);
            // Chủ động kết thúc lịch hoặc chuyển trạng thái hệ thống.
            throw new IllegalStateException("Vượt ngưỡng lỗi", e);
        }
    } catch (PermanentConfigurationException e) {
        alertOperator(e);
        throw new IllegalStateException("Cấu hình không hợp lệ", e);
    }
}
~~~

Ví dụ minh họa chính sách: lỗi tạm thời được ghi nhận và cho phép thử lại ở chu kỳ sau; khi vượt ngưỡng hoặc gặp lỗi cấu hình không thể phục hồi, exception thoát ra để chấm dứt lịch. `consecutiveFailures`, `MAX_FAILURES`, `alertOperator` và các kiểu exception là thành phần nghiệp vụ cần định nghĩa trong ứng dụng.

## 9. Quan sát lỗi qua `ScheduledFuture`

Với tác vụ định kỳ, `ScheduledFuture` là nơi quan sát trạng thái hoàn tất:

| Phương thức | Ý nghĩa |
| --- | --- |
| `isDone()` | `true` nếu tác vụ đã kết thúc, bị hủy hoặc hoàn tất bất thường. |
| `isCancelled()` | `true` nếu tác vụ bị hủy bằng cơ chế cancellation. Exception không tự làm cờ này thành `true`. |
| `get()` | Chờ đến khi tác vụ kết thúc; ném `ExecutionException` nếu kết thúc do exception, `CancellationException` nếu bị hủy. |
| `cancel(true)` | Yêu cầu hủy và có thể interrupt luồng đang chạy. |

Với periodic future đang chạy bình thường, `get()` chưa có kết quả cuối nên caller có thể bị chặn vô thời hạn. Không dùng `get()` như một cách “đọc kết quả từng chu kỳ”. Nếu cần kết quả mỗi lần chạy, hãy tự công bố metric/trạng thái qua cấu trúc đồng bộ phù hợp hoặc thiết kế từng lần chạy thành tác vụ một lần.

### Exception trong `afterExecute` của `ScheduledThreadPoolExecutor`

Nếu kế thừa `ScheduledThreadPoolExecutor` để override `afterExecute(Runnable, Throwable)`, đừng giả định tham số `Throwable` luôn chứa lỗi của tác vụ định kỳ. Các tác vụ được scheduler quản lý qua wrapper kiểu `Future`, wrapper lưu exception vào trạng thái future; vì vậy tham số `Throwable` có thể là `null`.

Muốn quan sát lỗi, kiểm tra `r instanceof Future<?>`, xác nhận `isDone()` rồi gọi `get()` để đọc `ExecutionException` hoặc `CancellationException`. Không gọi `get()` trên periodic future vẫn đang chạy vì nó sẽ chờ tác vụ kết thúc.

## 10. Hủy tác vụ và đóng scheduler

Nếu một lịch định kỳ không còn cần thiết, hủy qua `ScheduledFuture.cancel(...)`:

~~~java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        task,
        0,
        10,
        TimeUnit.SECONDS);

// Khi thành phần không còn cần lịch:
future.cancel(false);
~~~

`cancel(false)` không yêu cầu interrupt lần chạy đang hoạt động; nó ngăn các lần chạy tiếp theo nếu việc hủy thành công. `cancel(true)` còn yêu cầu interrupt worker nếu task đang chạy. Tác vụ phải hợp tác với interrupt; không thể đảm bảo một lời gọi I/O hoặc code bỏ qua interrupt sẽ dừng tức thời.

Khi ứng dụng đóng:

~~~java
scheduler.shutdown();
try {
    if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
        scheduler.shutdownNow();
    }
} catch (InterruptedException e) {
    scheduler.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

`shutdown()` ngừng nhận tác vụ mới và bắt đầu kết thúc các tác vụ đã được nhận theo chính sách shutdown của scheduler. `shutdownNow()` cố gắng interrupt tác vụ đang chạy và trả về các tác vụ chưa bắt đầu; nó không bảo đảm mọi tác vụ dừng ngay.

Không để executor do ứng dụng tạo sống mãi mà không có chủ sở hữu vòng đời rõ ràng. Nếu một thành phần dùng scheduler chung, thành phần đó không nên tự ý shutdown scheduler do thành phần khác quản lý.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Exception trong periodic task chỉ làm hỏng một lần chạy, lịch tự chạy tiếp. | Lần chạy định kỳ tiếp theo bị suppressed nếu exception thoát khỏi `run()`. |
| Scheduler tự shutdown khi một periodic task lỗi. | Chỉ lịch đó kết thúc bất thường; executor vẫn có thể chạy tác vụ khác. |
| `isCancelled()` là `true` khi task ném exception. | Exception làm future hoàn tất bất thường; `isDone()` là `true`, còn `isCancelled()` thường là `false`. |
| `scheduleAtFixedRate` và `scheduleWithFixedDelay` có chính sách lỗi khác nhau. | Cả hai đều suppress các lần chạy tiếp theo khi một lần thực thi kết thúc do exception. |
| Bắt exception rồi ném lại vẫn cho lịch chạy tiếp. | Exception thoát khỏi `run()` vẫn chấm dứt lịch. |
| `Future.get()` trả kết quả sau mỗi lần chạy định kỳ. | Future định kỳ chưa hoàn tất trong khi lịch vẫn hoạt động; `get()` tiếp tục chờ. |
| `afterExecute` luôn nhận exception trong tham số `Throwable`. | Exception có thể được lưu trong `Future` wrapper; cần kiểm tra future. |
| `cancel(true)` chắc chắn dừng code đang chạy. | Đây là yêu cầu interrupt; tác vụ phải hợp tác. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Một tác vụ gửi bằng `scheduleAtFixedRate` ném `IllegalStateException` ở lần chạy thứ ba. Lần thứ tư có chạy không?

**Đáp án:** Không. Exception thoát khỏi lần chạy thứ ba làm các lần chạy tiếp theo của tác vụ đó bị suppressed.

**Câu 2.** Tác vụ định kỳ bắt `IOException` bên trong `run()` và kết thúc bình thường. Scheduler có tiếp tục lên lịch không?

**Đáp án:** Có. Vì exception đã được xử lý bên trong `run()` và không thoát ra, lần chạy được xem là hoàn tất bình thường.

**Câu 3.** Một periodic future kết thúc do exception. `isDone()` và `isCancelled()` có giá trị gì?

**Đáp án:** `isDone()` là `true`; `isCancelled()` là `false` nếu không có thao tác hủy.

**Câu 4.** Khi periodic future đang chạy bình thường, gọi `get()` có trả kết quả của lần chạy gần nhất không?

**Đáp án:** Không. `get()` chờ tác vụ định kỳ kết thúc hoặc bị hủy; nó không phải API truy vấn kết quả từng chu kỳ.

**Câu 5.** `scheduleWithFixedDelay` có tự tiếp tục sau exception giống `scheduleAtFixedRate` không?

**Đáp án:** Không. Cả hai đều suppress các lần chạy tiếp theo khi một lần chạy kết thúc bất thường.

**Câu 6.** Một periodic task lỗi có làm các task khác trong cùng scheduler dừng không?

**Đáp án:** Không. Lịch của task bị lỗi kết thúc, nhưng executor vẫn có thể chạy các tác vụ khác nếu chưa shutdown.

**Câu 7.** Vì sao không nên nuốt mọi exception trong periodic task?

**Đáp án:** Lỗi có thể bị che giấu, hệ thống tiếp tục với trạng thái sai và không phát cảnh báo. Cần phân loại lỗi, ghi nhận và quyết định tiếp tục hay dừng.

## Ghi nhớ

Với `ScheduledExecutorService`, một lần chạy định kỳ kết thúc do exception sẽ **ngăn mọi lần chạy tiếp theo của chính tác vụ đó**. Quy tắc này áp dụng cho cả `scheduleAtFixedRate` và `scheduleWithFixedDelay`; executor vẫn có thể tiếp tục chạy các task khác. Muốn lịch tiếp tục sau lỗi có thể phục hồi, hãy bắt và xử lý lỗi bên trong `run()` rồi kết thúc bình thường, đồng thời ghi log/metric và giới hạn retry. Dùng `ScheduledFuture` để quan sát lỗi qua `get()`/`ExecutionException`, phân biệt `isDone()` với `isCancelled()`, và quản lý cancel/shutdown có thời hạn.

### Tài liệu tham khảo

- [Java SE API — `ScheduledExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): hợp đồng của schedule, scheduleAtFixedRate và scheduleWithFixedDelay; quy tắc suppress lần chạy tiếp theo khi có exception.
- [Java SE API — `ScheduledFuture`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html): future của tác vụ được lên lịch.
- [Java SE API — `ScheduledThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): thực thi tác vụ định kỳ, quản lý worker và hook sau thực thi.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): trạng thái hoàn tất, hủy và nhận exception.
