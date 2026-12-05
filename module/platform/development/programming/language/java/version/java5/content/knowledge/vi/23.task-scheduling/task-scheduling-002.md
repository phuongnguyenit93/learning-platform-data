# Lập lịch một lần với Runnable hoặc Callable

## 1. Lập lịch một lần là gì?

Trong ứng dụng Java, có những công việc không cần chạy ngay khi được yêu cầu mà phải bắt đầu sau một khoảng chờ: gửi thông báo sau khi người dùng hoàn tất thao tác, làm mới cache sau khi cập nhật cấu hình, hoặc chạy một bước xử lý sau thời gian trì hoãn.

**Lập lịch một lần (one-shot scheduling)** là đăng ký một tác vụ để nó được thực thi một lần sau một độ trễ xác định. Java cung cấp interface `ScheduledExecutorService` trong `java.util.concurrent` để thực hiện việc này.

Hai dạng tác vụ có thể được lập lịch:

- `Runnable`: thực hiện công việc, không trả kết quả.
- `Callable<V>`: thực hiện công việc và trả về kết quả kiểu `V`, đồng thời có thể ném ngoại lệ checked.

Phương thức `schedule` trả về `ScheduledFuture`, cho phép theo dõi, chờ kết quả hoặc yêu cầu hủy tác vụ.

Ví dụ khái quát:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println("Run after delay");
            }
        },
        2,
        TimeUnit.SECONDS
);

scheduler.shutdown();
```

Đây là API có từ Java 5 và vẫn phù hợp trong Java hiện đại. Bài học tập trung vào **một lần thực thi sau độ trễ**, phân biệt với các API lập lịch lặp lại.

## 2. ScheduledExecutorService và hai overload schedule

`ScheduledExecutorService` mở rộng `ExecutorService` và bổ sung các phương thức lập lịch:

```java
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
```

Ý nghĩa:

| Thành phần | Vai trò |
| --- | --- |
| `Runnable` hoặc `Callable<V>` | Mô tả công việc cần thực hiện |
| `delay` | Khoảng thời gian chờ trước khi task đủ điều kiện bắt đầu |
| `TimeUnit` | Đơn vị của độ trễ |
| `ScheduledFuture` | Handle theo dõi kết quả và trạng thái task |

Ví dụ đơn vị thời gian:

- `TimeUnit.MILLISECONDS`: mili giây.
- `TimeUnit.SECONDS`: giây.
- `TimeUnit.MINUTES`: phút.
- `TimeUnit.HOURS`: giờ.
- `TimeUnit.DAYS`: ngày.

Độ trễ bằng 0 hoặc số âm được xem là yêu cầu thực thi ngay khi có thể. Với độ trễ dương, task chỉ đủ điều kiện chạy sau khoảng thời gian đó.

`schedule` không nhận một thời điểm lịch tuyệt đối như “08:00 sáng ngày mai”. Nó nhận **khoảng thời gian tương đối tính từ lúc gọi phương thức**. Nếu nghiệp vụ cần lịch theo ngày giờ, cần tính độ trễ từ thời điểm đích hoặc dùng một hệ thống lập lịch chuyên dụng có hỗ trợ lịch và múi giờ.

## 3. Lập lịch Runnable: công việc không cần kết quả

Overload nhận `Runnable` phù hợp khi tác vụ chỉ cần thực hiện side effect, chẳng hạn ghi log, gửi thông báo hoặc làm mới cache.

```java
// File: ScheduleRunnableDemo.java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class ScheduleRunnableDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        try {
            Runnable notification = new Runnable() {
                @Override
                public void run() {
                    System.out.println("Send reminder");
                }
            };

            ScheduledFuture<?> future = scheduler.schedule(
                    notification,
                    3,
                    TimeUnit.SECONDS
            );

            System.out.println("Reminder đã được lên lịch");
            System.out.println("Đã hoàn tất? " + future.isDone());
        } finally {
            scheduler.shutdown();
        }
    }
}
```

`schedule` trả về sau khi task được đăng ký; caller không phải đợi ba giây để phương thức lập lịch trả về. Task sẽ được thực thi một lần sau độ trễ yêu cầu khi scheduler có worker sẵn sàng.

Trong ví dụ, `shutdown()` được gọi sau khi task đã được gửi. Với `ScheduledThreadPoolExecutor` mặc định được dùng bởi factory này, các task delayed đã được tiếp nhận vẫn được thực thi sau shutdown theo chính sách mặc định. Nếu ứng dụng thay đổi chính sách shutdown, hành vi có thể khác; phần vòng đời sẽ giải thích thêm.

Nếu muốn chờ task hoàn tất trước khi chương trình tiếp tục, có thể gọi `future.get()`. Nếu chỉ muốn đăng ký task rồi tiếp tục làm việc, không cần gọi `get()` ngay.

## 4. Lập lịch Callable: nhận kết quả sau độ trễ

Khi task cần trả về dữ liệu, dùng overload nhận `Callable<V>`. Kiểu generic của `ScheduledFuture<V>` giữ đúng kiểu kết quả:

```java
// File: ScheduleCallableDemo.java
import java.util.concurrent.*;

public class ScheduleCallableDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        try {
            Callable<String> loadStatus = new Callable<String>() {
                @Override
                public String call() {
                    return "READY";
                }
            };

            ScheduledFuture<String> future = scheduler.schedule(
                    loadStatus,
                    500,
                    TimeUnit.MILLISECONDS
            );

            try {
                String status = future.get();
                System.out.println(status); // READY
            } catch (ExecutionException ex) {
                System.err.println("Task lỗi: " + ex.getCause());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.err.println("Luồng chờ bị interrupt");
            }
        } finally {
            scheduler.shutdown();
        }
    }
}
```

Ở đây:

- Task được lập lịch với độ trễ 500 mili giây.
- `call()` trả về một `String`.
- `ScheduledFuture<String>` cho phép lấy kết quả đúng kiểu.
- `get()` chờ đến khi task chạy xong và trả kết quả hoặc báo lỗi.

Nếu task trả về `null`, đó vẫn có thể là một lần hoàn tất bình thường. Không dùng kết quả null để suy ra task chưa chạy; hãy kiểm tra trạng thái Future và hợp đồng kết quả.

## 5. ScheduledFuture là gì?

`ScheduledFuture<V>` kết hợp hai hợp đồng:

- `Future<V>`: theo dõi kết quả, chờ, kiểm tra hoàn tất và yêu cầu hủy.
- `Delayed`: biểu diễn một đối tượng có thời điểm hết hạn trễ; cung cấp `getDelay(TimeUnit)`.

Vì vậy, một `ScheduledFuture` không chỉ cho biết task có kết quả gì mà còn cho phép quan sát độ trễ còn lại theo cách tương đối.

Các thao tác thường dùng:

| Phương thức | Ý nghĩa |
| --- | --- |
| `get()` | Chờ task hoàn tất rồi lấy kết quả |
| `get(timeout, unit)` | Chờ tối đa thời lượng chỉ định |
| `isDone()` | Kiểm tra task đã hoàn tất, thất bại hoặc bị hủy |
| `isCancelled()` | Kiểm tra task đã bị hủy |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy task |
| `getDelay(unit)` | Ước lượng độ trễ còn lại trước thời điểm task đến hạn |

Ví dụ kiểm tra độ trễ:

```java
ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println("Execute");
            }
        },
        10,
        TimeUnit.SECONDS
);

long remainingMillis = future.getDelay(TimeUnit.MILLISECONDS);
System.out.println("Còn khoảng " + remainingMillis + " ms");
```

Giá trị `getDelay` là số đo tại thời điểm gọi và có thể thay đổi ngay sau đó. Nó không phải cam kết thời gian task sẽ bắt đầu chính xác.

## 6. Độ trễ không phải thời điểm bắt đầu chính xác

Khi gọi `schedule(task, 5, SECONDS)`, task được phép bắt đầu sau khoảng năm giây. Nhưng điều đó **không bảo đảm task thực sự bắt đầu đúng ở mốc 5.000 ms**.

Task có thể bắt đầu muộn hơn do:

- Worker đang bận chạy một task khác.
- Nhiều task đến hạn cùng lúc.
- Hệ điều hành hoặc JVM đang chịu tải.
- Garbage collection, CPU contention hoặc tài nguyên khác làm chậm worker.
- Task trước đó block lâu trên cùng một scheduler thread.

Đối với `newSingleThreadScheduledExecutor()`, chỉ có một worker; một task chạy lâu sẽ làm các task one-shot khác phải chờ, kể cả khi độ trễ của chúng đã hết.

Ví dụ:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                // Giả sử công việc này mất 5 giây.
                performSlowOperation();
            }
        },
        0,
        TimeUnit.SECONDS
);

scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println("Task thứ hai");
            }
        },
        1,
        TimeUnit.SECONDS
);
```

Task thứ hai đủ điều kiện sau một giây nhưng có thể phải chờ task đầu hoàn tất. Nếu nhiều task có thể chạy lâu hoặc độc lập, hãy cân nhắc scheduler có nhiều worker và kiểm soát tài nguyên phù hợp.

**Không dùng scheduler như hệ thống real-time hard deadline.** API lập lịch thông thường cung cấp khả năng thực thi sau độ trễ, không bảo đảm deadline tuyệt đối.

## 7. Độ trễ tương đối và thời điểm lịch

`schedule` nhận `delay` và `TimeUnit`, nên phù hợp với yêu cầu kiểu:

- Chạy sau 10 giây kể từ khi nhận request.
- Thử lại sau 2 phút.
- Gửi nhắc nhở sau 30 phút kể từ một sự kiện.
- Thực hiện cleanup sau một khoảng idle.

Nó không trực tiếp biểu diễn:

- Chạy lúc 09:00 theo múi giờ Việt Nam.
- Chạy vào ngày đầu mỗi tháng.
- Chạy vào ngày làm việc tiếp theo.
- Chạy theo lịch có quy tắc nghỉ lễ hoặc daylight saving time.

Nếu cần chạy vào một thời điểm lịch, ứng dụng có thể tính độ trễ từ thời điểm đích rồi gọi `schedule`, nhưng cần cân nhắc đồng hồ hệ thống có thể thay đổi giữa lúc tính và lúc chạy. Với lịch dài hạn, nhiều múi giờ, lịch lặp theo ngày hoặc cần tồn tại qua lần restart, nên dùng một thành phần scheduler có quản lý lịch và lưu trạng thái bền vững.

Đối với timeout hoặc thời lượng trôi qua, nên ưu tiên đồng hồ monotonic như `System.nanoTime()` để đo elapsed time; không dùng `System.currentTimeMillis()` như đồng hồ đo thời lượng chính xác vì đồng hồ lịch có thể được điều chỉnh.

## 8. Xử lý kết quả và ngoại lệ của task

Task one-shot có thể hoàn tất theo ba hướng chính:

1. **Thành công:** Runnable kết thúc hoặc Callable trả kết quả.
2. **Thất bại:** task ném exception.
3. **Bị hủy:** Future được hủy trước khi hoàn tất hoặc trong khi chạy.

Với task được gửi qua `schedule`, exception không nhất thiết xuất hiện trực tiếp trên luồng đã gọi schedule. Với `ScheduledThreadPoolExecutor`, task được quản lý qua Future; lỗi có thể được quan sát khi gọi `get()` qua `ExecutionException`.

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<String> future = scheduler.schedule(
        new Callable<String>() {
            @Override
            public String call() throws Exception {
                throw new IllegalStateException("Invalid report state");
            }
        },
        1,
        TimeUnit.SECONDS
);

try {
    System.out.println(future.get());
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Lỗi từ task: " + cause);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} finally {
    scheduler.shutdown();
}
```

Nếu task là Runnable và không cần kết quả, vẫn nên giữ `ScheduledFuture<?>` nếu cần theo dõi lỗi hoặc trạng thái hoàn tất. Nếu bỏ Future, ứng dụng cần một kênh xử lý lỗi khác như logging, metric hoặc callback.

Không để exception quan trọng bị bỏ qua chỉ vì task được chạy nền.

## 9. Timeout khi chờ ScheduledFuture

`ScheduledFuture.get(timeout, unit)` giới hạn thời gian caller chờ kết quả. Nó không thay đổi thời điểm đã lên lịch và không tự hủy task khi timeout.

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

try {
    ScheduledFuture<String> future = scheduler.schedule(
            new Callable<String>() {
                @Override
                public String call() throws Exception {
                    Thread.sleep(500);
                    return "done";
                }
            },
            300,
            TimeUnit.MILLISECONDS
    );

    try {
        System.out.println(future.get(100, TimeUnit.MILLISECONDS));
    } catch (TimeoutException ex) {
        System.out.println("Chưa có kết quả trong thời gian chờ");
        // Task có thể vẫn đang chờ đến hạn hoặc đang chạy.
    } catch (ExecutionException ex) {
        System.err.println(ex.getCause());
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
} finally {
    scheduler.shutdown();
}
```

Có hai khoảng thời gian riêng:

- **Delay trước khi task đủ điều kiện chạy:** được cấu hình bằng `schedule`.
- **Timeout của caller khi chờ kết quả:** được cấu hình bằng `future.get(timeout, unit)`.

Ví dụ delay 300 ms và timeout chờ 100 ms: caller có thể hết thời gian chờ trước khi task đến hạn. Task vẫn được scheduler giữ để chạy sau đó nếu không bị hủy.

Nếu task đã đến hạn nhưng worker bận, caller cũng có thể timeout trong lúc task vẫn đang chờ worker.

## 10. Hủy một tác vụ đã lập lịch

`ScheduledFuture` kế thừa `Future`, vì vậy có thể gọi `cancel`:

```java
ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                sendReminder();
            }
        },
        1,
        TimeUnit.HOURS
);

// Người dùng hủy yêu cầu trước khi task đến hạn.
boolean cancelled = future.cancel(false);
System.out.println("Đã yêu cầu hủy: " + cancelled);
```

Ý nghĩa tham số:

- `cancel(false)`: yêu cầu hủy mà không interrupt task nếu task đã bắt đầu. Nếu task chưa chạy và hủy thành công, nó sẽ không được thực thi.
- `cancel(true)`: nếu task đang chạy, cho phép gửi interrupt đến worker. Task phải phản hồi interrupt để dừng hợp tác.

Các lưu ý:

- `cancel` trả về boolean cho biết yêu cầu hủy có thành công hay không.
- Nếu task đã hoàn tất, hủy thường không thành công.
- Nếu task đang chạy, hủy không đồng nghĩa thread bị cưỡng bức dừng ngay.
- Sau khi Future bị hủy, gọi `get()` sẽ ném `CancellationException`.
- Có race giữa thời điểm task bắt đầu và thời điểm caller gọi `cancel`; cần thiết kế tác vụ có thể chịu được trường hợp task đã bắt đầu.

### 10.1. Xóa task đã hủy khỏi hàng đợi

Với `ScheduledThreadPoolExecutor`, task bị hủy trước khi đến hạn có thể vẫn còn trong delayed queue cho đến khi thời điểm delay ban đầu qua đi. Nếu ứng dụng tạo rất nhiều task có delay dài rồi hủy thường xuyên, queue có thể giữ các phần tử đã hủy trong một khoảng thời gian.

Từ Java 7, `ScheduledThreadPoolExecutor` có `setRemoveOnCancelPolicy(true)` để yêu cầu loại task bị hủy khỏi queue ngay khi hủy:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
```

API này đặc biệt hữu ích với hệ thống có nhiều lịch one-shot bị hủy. Nếu dùng factory `Executors.newScheduledThreadPool`, kiểu trả về là `ScheduledExecutorService`; muốn cấu hình policy cụ thể, cần sở hữu trực tiếp `ScheduledThreadPoolExecutor` hoặc quản lý instance phù hợp.

## 11. Quản lý vòng đời scheduler

`ScheduledExecutorService` là một `ExecutorService`, nên cần quản lý vòng đời rõ ràng:

- `shutdown()`: ngừng nhận task mới, cho các task đã được tiếp nhận tiếp tục theo chính sách shutdown.
- `shutdownNow()`: yêu cầu dừng, thường interrupt task đang chạy và trả về task đang chờ chưa bắt đầu.
- `awaitTermination(timeout, unit)`: chờ executor kết thúc trong một thời hạn.

Với `ScheduledThreadPoolExecutor`, hai chính sách shutdown liên quan đến delayed và periodic task có thể cấu hình:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(boolean)`: quyết định delayed task đã được lên lịch có tiếp tục chạy sau `shutdown()` hay không.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(boolean)`: quyết định periodic task có tiếp tục sau shutdown hay không.

Bài này tập trung one-shot; chính sách periodic được nhắc để phân biệt vòng đời. Mặc định của `ScheduledThreadPoolExecutor` là tiếp tục thực thi các delayed task đã được tiếp nhận sau `shutdown()`, còn periodic task không tiếp tục. Có thể thay đổi policy tùy yêu cầu ứng dụng.

Mẫu đóng scheduler có chờ:

```java
static void stopScheduler(
        ScheduledExecutorService scheduler
) {
    scheduler.shutdown();

    try {
        if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
            scheduler.shutdownNow();

            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Scheduler chưa dừng hoàn toàn");
            }
        }
    } catch (InterruptedException ex) {
        scheduler.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

Thành phần tạo scheduler thường là bên sở hữu vòng đời và chịu trách nhiệm đóng nó. Một dịch vụ chỉ nhận scheduler được chia sẻ không nên tự ý shutdown executor của toàn ứng dụng.

## 12. Chọn số worker và tránh làm nghẽn scheduler

`Executors.newSingleThreadScheduledExecutor()` tạo scheduler một worker. Nó đơn giản và phù hợp khi task ngắn, ít hoặc cần thực thi tuần tự.

`Executors.newScheduledThreadPool(n)` tạo scheduler có số worker lõi `n`, cho phép nhiều task đến hạn chạy đồng thời nếu có worker sẵn sàng.

| Tình huống | Gợi ý |
| --- | --- |
| Một vài task ngắn, không cần song song | Single-thread scheduled executor |
| Nhiều task độc lập có thể chạy đồng thời | Scheduled thread pool với số worker phù hợp |
| Task có thể block I/O lâu | Tách phần xử lý nặng sang executor khác sau khi task đến hạn |
| Task có tài nguyên downstream giới hạn | Dùng semaphore hoặc pool kết nối để giới hạn tải |
| Task cần deadline nghiêm ngặt | Không dựa vào scheduler thông thường như hard real-time scheduler |

Một mẫu hữu ích là dùng scheduler chỉ để kích hoạt công việc, rồi gửi phần xử lý nặng sang executor khác:

```java
scheduler.schedule(new Runnable() {
    @Override
    public void run() {
        workerExecutor.execute(new Runnable() {
            @Override
            public void run() {
                performHeavyWork();
            }
        });
    }
}, 5, TimeUnit.SECONDS);
```

Cách này giúp worker scheduler nhanh chóng quay lại nhận các task đến hạn khác. Tuy nhiên, cần quản lý cả hai executor và xử lý rejection của `workerExecutor`; nếu executor đích quá tải, công việc có thể bị từ chối sau khi delay đã hết.

Không tạo một scheduler mới cho mỗi task nếu có thể dùng một scheduler được quản lý chung. Việc tạo nhiều pool nhỏ làm tăng số thread, khó quản lý vòng đời và khó quan sát tải toàn hệ thống.

## 13. Lập lịch một lần cho tác vụ nghiệp vụ

Ví dụ dưới đây mô phỏng dịch vụ gửi nhắc nhở sau khi người dùng tạo yêu cầu:

```java
// File: ReminderServiceDemo.java
import java.util.concurrent.*;

final class ReminderService {
    private final ScheduledExecutorService scheduler;

    ReminderService(ScheduledExecutorService scheduler) {
        this.scheduler = scheduler;
    }

    public ScheduledFuture<?> remindAfter(
            final String userId,
            long delay,
            TimeUnit unit
    ) {
        return scheduler.schedule(new Runnable() {
            @Override
            public void run() {
                sendReminder(userId);
            }
        }, delay, unit);
    }

    private void sendReminder(String userId) {
        System.out.println("Reminder for " + userId);
    }
}

public class ReminderServiceDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(2);

        try {
            ReminderService service = new ReminderService(scheduler);

            ScheduledFuture<?> reminder = service.remindAfter(
                    "user-100",
                    30,
                    TimeUnit.SECONDS
            );

            // Nếu người dùng hủy yêu cầu trước thời điểm nhắc:
            // reminder.cancel(false);
        } finally {
            // Trong ứng dụng thật, scheduler thường do application
            // lifecycle quản lý; không đóng ngay nếu reminder còn cần chạy.
            scheduler.shutdown();
        }
    }
}
```

Ví dụ minh họa cách trả về `ScheduledFuture<?>` để caller có thể hủy reminder. Trong ứng dụng thật, không nên đóng scheduler ngay khi phương thức đăng ký hoàn tất nếu task vẫn cần được chạy; vòng đời scheduler phải dài hơn vòng đời các task mà nó quản lý.

Nếu task cần trả về kết quả, có thể đổi sang `Callable<V>` và trả `ScheduledFuture<V>`. Nếu task cần được lưu qua lần restart của ứng dụng, scheduler trong bộ nhớ không đủ; cần lưu lịch vào database hoặc durable job system.

## 14. Memory consistency khi schedule task

Các API Executor có quy tắc memory consistency. Các hành động trong luồng trước khi gửi task đến executor happen-before các hành động của task; với `ExecutorService`, các hành động trong task happen-before việc lấy kết quả thành công qua `Future.get()`.

Điều này có ý nghĩa khi chuẩn bị dữ liệu trước khi lập lịch:

```java
final class Reminder {
    final String userId;
    final String message;

    Reminder(String userId, String message) {
        this.userId = userId;
        this.message = message;
    }
}

Reminder reminder = new Reminder("user-100", "Renew subscription");

ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println(
                        reminder.userId + ": " + reminder.message
                );
            }
        },
        5,
        TimeUnit.SECONDS
);
```

Đối tượng `reminder` được tạo trước khi gửi task; executor cung cấp quan hệ công bố dữ liệu cho tác vụ.

Tuy nhiên, nếu caller sửa trạng thái mutable của đối tượng sau khi schedule trong khi task đọc nó, việc lập lịch không tự đồng bộ các lần sửa đó. Nên dùng đối tượng bất biến, snapshot hoặc cơ chế đồng bộ riêng.

Nếu dùng `ScheduledFuture` và lấy kết quả thành công qua `get()`, các hành động trong computation trước khi hoàn tất được công bố cho luồng nhận kết quả theo hợp đồng Future.

## 15. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `schedule` chạy task ngay trên caller | Task được scheduler thực thi theo chính sách của implementation | Tách rõ đăng ký task và thực thi task |
| Nghĩ delay là thời điểm bắt đầu chính xác | Worker bận hoặc hệ thống tải cao có thể làm task chạy muộn | Xem delay là thời điểm sớm nhất đủ điều kiện chạy |
| Dùng `get()` ngay sau schedule trên luồng nhạy độ trễ | Caller bị block cho đến khi delay và task hoàn tất | Chỉ chờ khi cần; dùng timeout hoặc completion khác |
| Nghĩ timed get hủy task khi timeout | Task có thể vẫn đang chờ hoặc đang chạy | Gọi `cancel` riêng theo chính sách |
| Bắt exception trong task nhưng không quan sát Future | Lỗi có thể bị bỏ qua | Giữ Future hoặc có logging/monitoring rõ ràng |
| Dùng single-thread scheduler cho task block lâu | Các task đến hạn khác bị trì hoãn | Tăng worker hoặc chuyển xử lý nặng sang executor khác |
| Dùng schedule cho thời điểm lịch dài hạn mà không lưu trạng thái | Task mất khi process restart | Dùng durable scheduler hoặc lưu lịch bền vững |
| Đóng scheduler ngay sau khi đăng ký task | Task delayed có thể bị ảnh hưởng bởi shutdown policy | Quản lý scheduler theo vòng đời ứng dụng |
| Dùng `cancel(true)` như lệnh dừng cưỡng bức | Task có thể không phản hồi interrupt | Viết task dừng hợp tác và xử lý interrupt |
| Tạo scheduler mới cho mỗi task | Nhiều thread pool, khó quản lý tài nguyên | Tái sử dụng scheduler do ứng dụng sở hữu |

## 16. Bài tập thực hành

**Bài tập 1 — Runnable one-shot.** Tạo một `ScheduledExecutorService`, lập lịch Runnable sau 2 giây và in thời điểm bắt đầu thực thi. Ghi nhận thời gian thực tế có thể lớn hơn độ trễ yêu cầu.

**Bài tập 2 — Callable one-shot.** Lập lịch `Callable<Integer>` trả về một giá trị sau 500 ms. Lấy `ScheduledFuture<Integer>`, gọi `get()` và xử lý `ExecutionException`, `InterruptedException`.

**Bài tập 3 — Timeout không hủy.** Lập lịch task sau 1 giây, gọi `get(100, MILLISECONDS)`. Bắt `TimeoutException`, sau đó chờ lại cùng Future. Giải thích vì sao task vẫn có thể chạy và trả kết quả.

**Bài tập 4 — Hủy trước thời hạn.** Lập lịch task sau 30 giây rồi gọi `cancel(false)` sau 1 giây. Kiểm tra `isCancelled()` và giải thích vì sao task không còn được thực thi nếu hủy thành công trước khi bắt đầu.

**Bài tập 5 — Scheduler một worker và nhiều worker.** Tạo hai task: task thứ nhất chạy lâu, task thứ hai có delay ngắn hơn. Thử single-thread scheduler và pool hai worker. So sánh thời điểm bắt đầu thực tế.

**Bài tập 6 — Quản lý vòng đời.** Tạo task delayed, gọi `shutdown()` và quan sát hành vi theo policy mặc định của `ScheduledThreadPoolExecutor`. Sau đó thử `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`. Giải thích khác biệt và chọn policy phù hợp cho ứng dụng.

## 17. Ghi nhớ

- **`ScheduledExecutorService.schedule(Runnable, delay, unit)`** lập lịch một công việc không trả kết quả; **overload Callable** trả `ScheduledFuture<V>` để nhận kết quả.
- `schedule` dùng **độ trễ tương đối**, không phải thời điểm lịch tuyệt đối; delay là lúc task đủ điều kiện chạy, không bảo đảm thời điểm bắt đầu chính xác.
- `ScheduledFuture` kết hợp `Future` và `Delayed`, cho phép `get`, timed get, kiểm tra trạng thái, hủy và xem độ trễ còn lại.
- `TimeoutException` từ timed get chỉ kết thúc lần chờ của caller; task vẫn có thể đang chờ hoặc chạy. Muốn hủy phải gọi `cancel` riêng.
- Exception trong task được quan sát qua Future, thường bằng `ExecutionException.getCause()`; giữ Future hoặc thiết kế kênh log/monitoring phù hợp.
- Chọn số worker theo thời gian xử lý và mức độ song song; task block lâu trên single-thread scheduler có thể làm chậm mọi task đến hạn khác.
- Quản lý scheduler theo vòng đời ứng dụng, hiểu shutdown policy và dùng durable scheduling nếu lịch cần tồn tại qua lần restart.

