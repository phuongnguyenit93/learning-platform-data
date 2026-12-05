# AbortPolicy, CallerRunsPolicy và các chính sách loại bỏ

## 1. Rejection xảy ra khi nào?

`ThreadPoolExecutor` quản lý số worker, hàng đợi công việc và vòng đời của thread pool. Khi một task được gửi qua `execute` hoặc `submit` nhưng executor không thể tiếp nhận task đó, nó gọi cơ chế **rejection** (từ chối tác vụ).

Hai nhóm tình huống thường dẫn đến rejection:

- **Executor đã shutdown:** pool không nhận task mới sau khi bắt đầu đóng, kể cả khi queue còn chỗ hoặc worker đã rảnh.
- **Pool đạt giới hạn tiếp nhận:** worker đã đến `maximumPoolSize`, work queue không thể nhận thêm task và executor không thể tạo thêm worker.

Ví dụ, pool có hai worker và queue sức chứa hai task. Khi cả hai worker đều bận và queue đã đầy, task tiếp theo không có nơi để chạy hoặc chờ. Executor gọi `RejectedExecutionHandler` để áp dụng chính sách đã cấu hình.

Rejection không nhất thiết có nghĩa task bị mất. Kết quả phụ thuộc handler:

- Báo lỗi để caller quyết định.
- Chạy task trên chính luồng gửi.
- Bỏ task mới.
- Loại một task đang chờ rồi thử tiếp nhận task mới.
- Chuyển task sang một cơ chế lưu trữ hoặc điều phối khác do ứng dụng tự triển khai.

**Chính sách từ chối là một phần của hợp đồng xử lý tải.** Chọn sai có thể gây mất công việc, tăng độ trễ, treo Future hoặc làm hệ thống tiếp tục nhận tải vượt khả năng.

## 2. RejectedExecutionHandler và bốn policy có sẵn

`ThreadPoolExecutor` nhận một đối tượng triển khai interface `RejectedExecutionHandler`:

```java
public interface RejectedExecutionHandler {
    void rejectedExecution(
            Runnable task,
            ThreadPoolExecutor executor
    );
}
```

Handler nhận hai thông tin:

- `task` là công việc không được executor tiếp nhận theo đường xử lý bình thường.
- `executor` là thread pool đang từ chối task, cho phép handler kiểm tra trạng thái hoặc queue nếu cần.

Java cung cấp bốn policy chuẩn:

| Policy | Hành vi khi bị từ chối | Kết quả chính |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Caller nhận lỗi ngay |
| `CallerRunsPolicy` | Chạy task trên luồng gọi nếu pool chưa shutdown | Caller tự thực thi task, tạo backpressure |
| `DiscardPolicy` | Bỏ task mới, không báo lỗi | Task có thể mất âm thầm |
| `DiscardOldestPolicy` | Bỏ task ở đầu queue rồi thử gửi lại task mới nếu pool chưa shutdown | Thay task đang chờ bằng task mới |

Nếu không truyền handler khác, `ThreadPoolExecutor` sử dụng `AbortPolicy` làm mặc định.

Không có policy nào luôn đúng. Quyết định phụ thuộc task có được phép mất hay không, caller có thể chịu tải xử lý trực tiếp không, và ứng dụng cần phản hồi lỗi theo cách nào.

## 3. Khi nào ThreadPoolExecutor gọi handler?

Thuật toán `execute(command)` phối hợp core size, queue và maximum size. Mô hình khái quát:

```text
Task mới đến
    |
    v
Số worker < corePoolSize?
    | Có
    +------> Tạo worker chạy task
    |
    Không
    v
Thử đưa task vào work queue
    |
    +-- Thành công --> Task chờ worker xử lý
    |
    +-- Thất bại
          |
          v
      Số worker < maximumPoolSize?
          | Có
          +------> Tạo worker chạy task
          |
          Không
          v
      RejectedExecutionHandler
```

Executor còn phải kiểm tra trạng thái shutdown và xử lý race condition giữa việc đưa task vào queue với việc đóng pool. Vì vậy, task có thể bị từ chối dù vừa có vẻ như queue đã nhận nó, nếu pool chuyển sang trạng thái shutdown trong lúc đó.

Ba cấu hình queue dẫn đến thời điểm rejection khác nhau:

| Work queue | Hành vi khi core worker bận | Điều kiện thường dẫn đến rejection |
| --- | --- | --- |
| `LinkedBlockingQueue` không giới hạn | Queue tiếp tục nhận task | Khó đạt ngưỡng queue đầy; có thể backlog tăng rất lớn |
| `ArrayBlockingQueue(capacity)` | Queue nhận đến capacity | Queue đầy và worker đã đạt maximum |
| `SynchronousQueue` | Không lưu task chờ; cần worker nhận trực tiếp hoặc tạo worker | Không thể chuyển giao và đã đạt maximum |

Ngoài quá tải, task gửi sau khi `shutdown()` hoặc `shutdownNow()` cũng bị từ chối. Handler vì thế phải cân nhắc cả tình trạng đóng pool, không chỉ số lượng worker và queue.

## 4. AbortPolicy: báo lỗi ngay cho caller

`AbortPolicy` là handler mặc định. Khi bị từ chối, nó ném `RejectedExecutionException`:

```java
import java.util.concurrent.*;

public class AbortPolicyDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1,
                1,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<Runnable>(1),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    try {
                        Thread.sleep(1000);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Task đang chờ");
                }
            });

            // Worker bận và queue đã đầy; task tiếp theo bị từ chối.
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Task bị từ chối");
                }
            });
        } catch (RejectedExecutionException ex) {
            System.out.println("Không thể nhận task: " + ex.getMessage());
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Ví dụ dùng một worker và queue chứa một task. Trong điều kiện task đầu vẫn đang chạy, task thứ hai nằm trong queue, task thứ ba bị từ chối. Thời gian sleep chỉ giúp minh họa trạng thái bận; khi kiểm thử thực tế nên điều phối bằng latch thay vì phụ thuộc timing.

Ưu điểm:

- Caller biết rõ task không được nhận.
- Không âm thầm mất công việc.
- Caller có thể trả lỗi, retry có giới hạn, ghi nhận sự kiện hoặc chuyển sang một hàng đợi bền vững.
- Dễ phát hiện quá tải qua exception và metric.

Nhược điểm là caller phải xử lý `RejectedExecutionException`. Nếu không bắt hoặc chuyển đổi lỗi đúng tầng, quá tải có thể lan thành lỗi request. Tuy nhiên, với task quan trọng, báo lỗi rõ ràng thường an toàn hơn việc âm thầm bỏ công việc.

### 4.1. Phân biệt rejection với lỗi bên trong task

`RejectedExecutionException` xảy ra tại thời điểm executor không nhận task. Nó khác với exception do `Runnable.run()` hoặc `Callable.call()` ném ra sau khi task đã được tiếp nhận.

Với `submit(Callable)`, exception bên trong task thường được lưu trong `Future` và xuất hiện dưới dạng `ExecutionException` khi gọi `get()`. Còn khi `AbortPolicy` từ chối task, `submit` ném `RejectedExecutionException` ngay tại caller và không trả về Future hợp lệ cho lần gửi đó.

## 5. CallerRunsPolicy: caller tự chạy task

`CallerRunsPolicy` chạy task bị từ chối trực tiếp trên luồng đã gọi `execute` hoặc `submit`, miễn là executor chưa shutdown.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        1,
        1,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(1),
        new ThreadPoolExecutor.CallerRunsPolicy()
);

executor.execute(new Runnable() {
    @Override
    public void run() {
        System.out.println(
                "Task chạy trên: " + Thread.currentThread().getName()
        );
    }
});
```

Đoạn trên chỉ thể hiện cách cấu hình; để quan sát rejection, cần làm worker bận và queue đầy trước khi gửi task tiếp theo.

Khi xảy ra rejection do quá tải, caller phải tự thực hiện task thay vì tiếp tục gửi thật nhanh. Đây là một dạng **backpressure** (áp lực ngược): tốc độ gửi có thể tự giảm vì luồng gửi phải tiêu tốn thời gian xử lý công việc.

Ưu điểm:

- Không bỏ task chỉ vì pool đang đầy.
- Không tạo thêm worker vượt maximum.
- Có thể làm chậm producer, giúp hệ thống điều tiết tải.
- Với task ngắn và caller có thể thực thi an toàn, đây là cách đơn giản để xử lý quá tải.

Nhược điểm:

- Luồng gửi có thể bị block lâu, làm tăng latency của request.
- Task chạy trong ngữ cảnh caller, không còn bảo đảm chỉ chạy trên worker của pool.
- Nếu caller là event loop, UI thread hoặc luồng phục vụ request nhạy độ trễ, chạy task nặng có thể làm nghẽn toàn bộ luồng.
- Task có thể chạy khi caller đang giữ lock hoặc transaction; điều đó có thể gây reentrancy, lock contention hoặc deadlock tùy thiết kế.
- Khi executor đã shutdown, `CallerRunsPolicy` không chạy task; nó bỏ qua task.

### 5.1. CallerRunsPolicy không phải cam kết task luôn chạy

Hành vi của policy có điều kiện: nếu executor chưa shutdown thì gọi `task.run()` trên caller; nếu executor đã shutdown thì không thực hiện task.

Do đó, nếu task được gửi đúng lúc ứng dụng đóng pool, policy này vẫn có thể bỏ task. Không dùng CallerRuns như một bảo đảm bền vững cho công việc quan trọng trong giai đoạn shutdown.

## 6. DiscardPolicy: bỏ task mới

`DiscardPolicy` bỏ task bị từ chối mà không ném exception và không chạy task:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        2,
        0L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(10),
        new ThreadPoolExecutor.DiscardPolicy()
);
```

Khi queue đầy và worker đã đạt maximum, task mới bị bỏ. Khi executor đã shutdown, task gửi thêm cũng bị bỏ.

Chính sách này chỉ phù hợp nếu nghiệp vụ **chấp nhận mất task**. Ví dụ có thể là một số phép đo telemetry tần suất cao mà dữ liệu mới hơn có giá trị hơn và hệ thống đã có metric đếm số bản ghi bỏ.

Không phù hợp với:

- Thanh toán hoặc ghi nhận giao dịch.
- Gửi email/notification bắt buộc.
- Ghi dữ liệu cần kiểm toán.
- Tác vụ cập nhật trạng thái mà bỏ sót sẽ làm sai kết quả nghiệp vụ.
- Công việc mà caller cần xác nhận đã được tiếp nhận.

### 6.1. Rủi ro lớn khi kết hợp DiscardPolicy với submit

`submit` thường bọc task trong một `FutureTask` rồi gửi wrapper đó qua `execute`. Nếu `DiscardPolicy` âm thầm bỏ wrapper, caller có thể đã nhận được một `Future` nhưng Future đó **không bao giờ hoàn tất**.

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() {
        return 42;
    }
});

// Nếu FutureTask bị DiscardPolicy bỏ đi,
// future.get() có thể chờ mãi vì task chưa chạy và Future chưa được complete.
```

Điều này nguy hiểm hơn việc chỉ mất kết quả: mã gọi có thể block vô hạn ở `get()` vì Future vẫn ở trạng thái chưa hoàn tất. Nếu dùng chính sách bỏ task với `submit`, cần một cơ chế bổ sung để hoàn tất Future, báo lỗi hoặc ghi nhận trạng thái bị loại bỏ.

## 7. DiscardOldestPolicy: bỏ phần tử đầu queue rồi thử lại

`DiscardOldestPolicy` khi executor chưa shutdown sẽ lấy phần tử ở đầu work queue bằng `poll()`, sau đó thử gửi lại task mới:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        1,
        1,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(1),
        new ThreadPoolExecutor.DiscardOldestPolicy()
);
```

Giả sử:

1. Worker đang chạy task A.
2. Queue chứa task B.
3. Task C đến khi queue đã đầy.
4. Policy loại B khỏi đầu queue.
5. Policy thử gửi lại C; C có thể được đưa vào queue.

Kết quả: task mới C được giữ lại, task cũ B đang chờ bị bỏ. Task A vẫn tiếp tục chạy.

Điểm cần phân biệt: policy này **không dừng task đang chạy lâu nhất**. Nó loại phần tử ở đầu work queue, tức một task chưa bắt đầu trong queue theo cách queue định nghĩa head.

### 7.1. “Oldest” phụ thuộc thứ tự của queue

Với queue FIFO như `ArrayBlockingQueue`, head thường là task chờ lâu nhất. Nhưng `ThreadPoolExecutor` chấp nhận nhiều loại `BlockingQueue`; `poll()` luôn lấy **head theo quy tắc của queue**, không có khái niệm timestamp chung do executor quản lý.

Ví dụ nếu dùng queue ưu tiên như `PriorityBlockingQueue`, head có thể là task có độ ưu tiên cao nhất theo comparator, chứ không phải task được gửi sớm nhất. Vì vậy, tên `DiscardOldestPolicy` không bảo đảm loại đúng task cũ nhất theo thời gian trong mọi loại queue.

### 7.2. Rủi ro với queue không có phần tử chờ

Với `SynchronousQueue`, queue không lưu task chờ; `poll()` thường không lấy được phần tử. Nếu pool vẫn từ chối task và policy tiếp tục gọi lại `execute`, có thể xảy ra chuỗi rejection lặp hoặc đệ quy sâu. Không dùng `DiscardOldestPolicy` một cách máy móc với direct-handoff queue; hãy chọn handler phù hợp hoặc tự thiết kế policy có giới hạn thử lại.

### 7.3. Future của task cũ bị bỏ cũng có thể treo

Nếu task B được gửi bằng `submit`, queue có thể đang giữ `FutureTask` của B. Khi `DiscardOldestPolicy` gọi `poll()` và loại wrapper đó, Future của B có thể không được complete hoặc cancel. Caller giữ Future B và gọi `get()` có thể chờ vô hạn.

Vì thế, policy này cần được dùng rất thận trọng nếu task có Future mà caller mong đợi kết quả hoặc trạng thái kết thúc rõ ràng.

## 8. So sánh bốn policy theo ngữ nghĩa ứng dụng

| Tiêu chí | AbortPolicy | CallerRunsPolicy | DiscardPolicy | DiscardOldestPolicy |
| --- | --- | --- | --- | --- |
| Task mới bị từ chối | Báo exception | Caller chạy task | Bỏ task mới | Bỏ head queue rồi thử task mới |
| Caller nhận tín hiệu lỗi rõ ràng | Có | Không khi pool còn hoạt động | Không | Không |
| Tạo backpressure | Qua exception nếu caller điều tiết | Có, bằng việc caller chạy task | Không | Không trực tiếp |
| Có thể làm mất task | Không tự bỏ task | Có thể bỏ khi shutdown | Có | Có, task ở queue bị loại |
| Nguy cơ Future không hoàn tất | Không nếu rejection được báo ra caller | Có thể khi shutdown | Có | Có với task bị loại khỏi queue |
| Phù hợp task quan trọng | Có, nếu caller xử lý rejection | Có điều kiện, cần kiểm soát caller | Không | Thường không |
| Phù hợp task có thể bỏ | Có thể nhưng tạo exception | Có thể nếu caller chạy được | Có | Có điều kiện và hiểu thứ tự queue |

Không nên đánh giá policy chỉ dựa trên việc có ném exception hay không. Cần hỏi thêm:

- Task có được phép mất không?
- Caller có thể chạy task mà không vi phạm latency hoặc thread-affinity không?
- Future có phải luôn đi đến trạng thái hoàn tất không?
- Khi shutdown, task mới và task đang chờ được xử lý ra sao?
- Có cần lưu task bền vững để retry sau khi process khởi động lại không?

## 9. Viết RejectedExecutionHandler tùy chỉnh

Khi bốn policy chuẩn không đáp ứng hợp đồng nghiệp vụ, có thể triển khai `RejectedExecutionHandler` riêng. Ví dụ handler ghi metric rồi báo lỗi:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicLong;

final class CountingAbortPolicy implements RejectedExecutionHandler {
    private final AtomicLong rejectedCount = new AtomicLong();

    @Override
    public void rejectedExecution(
            Runnable task,
            ThreadPoolExecutor executor) {
        rejectedCount.incrementAndGet();

        throw new RejectedExecutionException(
                "Task rejected; poolShutdown=" + executor.isShutdown()
                + ", queueSize=" + executor.getQueue().size()
        );
    }

    public long getRejectedCount() {
        return rejectedCount.get();
    }
}
```

Ví dụ này giữ ngữ nghĩa fail-fast của `AbortPolicy` và bổ sung bộ đếm. Trong production, nên đưa metric vào hệ thống giám sát và tránh tạo log quá nhiều khi pool bị quá tải liên tục.

Một handler tùy chỉnh có thể:

- Tăng counter và phát metric.
- Ghi task vào một hàng đợi bền vững hoặc broker ngoài.
- Trả lỗi nghiệp vụ rõ ràng cho caller.
- Áp dụng retry có giới hạn và backoff.
- Chuyển task sang một executor khác đã được thiết kế để nhận tải dự phòng.

Cần tránh:

- **Retry vô hạn** bằng cách gọi lại `executor.execute(task)` trong handler mà không thay đổi điều kiện tiếp nhận.
- Chặn vô thời hạn bên trong handler, làm luồng submit bị treo.
- Ném exception không phù hợp hoặc nuốt lỗi khiến caller hiểu nhầm task đã được nhận.
- Ghi dữ liệu vào một nơi không bền vững rồi tuyên bố task đã được bảo đảm.
- Gọi handler trên luồng đang giữ lock mà handler lại chờ tài nguyên do luồng khác cần lock đó.

Handler phải có hợp đồng rõ: task đã được chạy, được lưu bền vững, được chuyển giao, hay bị từ chối để caller xử lý.

## 10. submit, Future và chính sách từ chối

Sự khác nhau giữa `execute` và `submit` trở nên đặc biệt quan trọng với policy âm thầm bỏ task.

| Cách gửi | Đối tượng executor nhận | Khi AbortPolicy từ chối | Khi DiscardPolicy bỏ task |
| --- | --- | --- | --- |
| `execute(runnable)` | Runnable gốc | Caller nhận `RejectedExecutionException` | Không có tín hiệu nếu handler không tự báo |
| `submit(runnable)` | FutureTask bọc Runnable | Caller nhận `RejectedExecutionException` ngay khi gửi | Future có thể không hoàn tất |
| `submit(callable)` | FutureTask bọc Callable | Caller nhận `RejectedExecutionException` ngay khi gửi | Future có thể không hoàn tất |

Khi `submit` thành công, Future cho phép quan sát kết quả và lỗi của task. Nhưng một handler trả về bình thường sau khi bỏ task khiến caller không thể suy ra task đã chạy chỉ từ việc `submit` không ném exception.

Điều này tạo ra một nguyên tắc thiết kế quan trọng:

**Nếu dùng Future, mọi đường đi của task phải có trạng thái kết thúc rõ ràng** — thành công, thất bại hoặc bị hủy. Handler không nên âm thầm loại FutureTask mà không complete/cancel nó hoặc thông báo cho caller.

Với `DiscardOldestPolicy`, không chỉ task mới mà Future của task cũ bị loại khỏi queue cũng có thể bị treo. Hãy tránh policy loại bỏ nếu hệ thống cần theo dõi kết quả riêng cho từng lần submit.

## 11. Rejection trong quá trình shutdown

Rejection không chỉ xuất hiện khi pool đầy. Sau khi gọi `shutdown()`, executor không nhận task mới nữa. Các task đã nhận trước đó vẫn được xử lý theo chính sách shutdown thông thường.

Hành vi của policy khi pool shutdown:

| Policy | Hành vi khi executor đã shutdown |
| --- | --- |
| AbortPolicy | Ném `RejectedExecutionException` |
| CallerRunsPolicy | Không chạy task |
| DiscardPolicy | Bỏ task |
| DiscardOldestPolicy | Không loại queue và không gửi lại task |

Vì vậy, CallerRuns không phải fallback cho mọi tình huống. Nếu pool đã đóng, nó không thực hiện task trên caller.

Ngoài ra, `shutdownNow()` yêu cầu dừng và trả về danh sách task đang chờ chưa bắt đầu. Các task được trả về không tự động có kết quả thành công; nếu chúng là FutureTask, bên quản lý có thể cần hủy hoặc đánh dấu trạng thái theo hợp đồng ứng dụng.

Nên xác định rõ trình tự shutdown:

1. Ngừng nhận request hoặc công việc mới ở tầng ứng dụng.
2. Gọi `shutdown()` để executor ngừng nhận task mới.
3. Chờ các task đã nhận hoàn tất trong thời hạn.
4. Nếu quá hạn, gọi `shutdownNow()` theo chính sách dừng.
5. Xử lý task bị từ chối trong giai đoạn đóng và task bị trả về từ queue.

## 12. Chọn policy theo mức độ quan trọng của task

Một hướng dẫn thực tế:

| Loại task | Hướng lựa chọn | Lý do |
| --- | --- | --- |
| Giao dịch hoặc cập nhật dữ liệu không được mất | AbortPolicy + xử lý lỗi/retry bền vững | Caller biết không được tiếp nhận |
| Request có thể chịu thêm latency và task an toàn khi chạy trên caller | CallerRunsPolicy | Tạo backpressure tự nhiên |
| Telemetry có thể mất theo chính sách đã công bố | DiscardPolicy + metric dropped | Tránh làm nghẽn luồng chính |
| Task mới thay thế task cũ đang chờ và có quy tắc ưu tiên rõ | Cân nhắc DiscardOldestPolicy hoặc handler chuyên biệt | Giữ task mới, nhưng cần hiểu head queue |
| Công việc phải được bảo đảm xử lý sau khi process restart | Durable queue/broker hoặc lưu trạng thái trước khi submit | In-memory rejection handler không bảo đảm bền vững |

Một số tình huống cụ thể:

- **Gửi email xác nhận đơn hàng:** không âm thầm bỏ; nên báo lỗi hoặc chuyển vào hàng đợi bền vững có retry.
- **Làm mới cache theo khóa:** có thể bỏ một lần cập nhật cũ nếu task mới hơn thay thế hoàn toàn, nhưng cần coalesce theo khóa thay vì loại tùy ý head queue.
- **Thu thập metric tần suất cao:** có thể chấp nhận drop một phần dữ liệu nếu có counter đo số lần bỏ và không dùng metric đó làm nguồn dữ liệu nghiệp vụ.
- **API server nhận request:** CallerRuns có thể khiến request thread thực hiện công việc nặng, làm tăng latency và giảm khả năng nhận request khác. Phải đo tải và cân nhắc trả lỗi quá tải thay vì chạy task trên caller.

## 13. Backpressure không chỉ là CallerRunsPolicy

Backpressure là cách điều tiết producer khi consumer hoặc worker không xử lý kịp. CallerRuns là một cách đơn giản nhưng không phải cách duy nhất.

Các lựa chọn khác:

- **Bounded queue:** giới hạn số task chờ, làm quá tải lộ ra sớm.
- **Semaphore:** giới hạn số thao tác đồng thời trước khi gửi vào executor.
- **Admission control:** từ chối request ở tầng API trước khi tạo task.
- **Rate limiting:** giới hạn tốc độ gửi theo thời gian.
- **Durable broker:** lưu task để xử lý sau, kết hợp retry và dead-letter policy.
- **Load shedding:** chủ động bỏ loại công việc ít quan trọng khi hệ thống quá tải.

Ví dụ dùng Semaphore để giới hạn số công việc đang được chấp nhận:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class LimitedSubmitter {
    private final Executor executor;
    private final Semaphore permits;

    LimitedSubmitter(Executor executor, int maxInFlight) {
        this.executor = executor;
        this.permits = new Semaphore(maxInFlight);
    }

    public void submit(final Runnable task) {
        if (!permits.tryAcquire()) {
            throw new RejectedExecutionException("Too many in-flight tasks");
        }

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    try {
                        task.run();
                    } finally {
                        permits.release();
                    }
                }
            });
        } catch (RuntimeException ex) {
            permits.release();
            throw ex;
        }
    }
}
```

Đây là ví dụ tối giản cho task gửi bằng `execute`. Nó nhả permit khi task kết thúc hoặc khi executor ném lỗi đồng bộ lúc gửi. Nếu mở rộng sang `submit`, phải thiết kế cả trạng thái Future, hủy task và các đường task bị loại bỏ để không giữ permit hoặc Future mãi mãi.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng DiscardPolicy cho task quan trọng | Task mất mà caller không biết | Dùng AbortPolicy hoặc cơ chế lưu bền vững |
| Dùng CallerRuns trên event loop | Event loop bị block bởi task nặng | Từ chối request hoặc điều tiết ở tầng admission |
| Nghĩ CallerRuns luôn chạy task | Khi executor shutdown, task không chạy | Xử lý shutdown/rejection riêng |
| Nghĩ DiscardOldest bỏ task chạy lâu nhất | Nó bỏ head queue, không can thiệp worker đang chạy | Hiểu thứ tự của BlockingQueue |
| Dùng DiscardOldest với priority queue và nghĩ loại task cũ nhất | Head có thể là phần tử ưu tiên cao nhất | Dùng queue FIFO hoặc handler theo đúng nghiệp vụ |
| Dùng DiscardOldest với SynchronousQueue | Có thể retry rejection lặp/đệ quy | Chọn policy khác hoặc handler có giới hạn |
| Bỏ FutureTask nhưng vẫn chờ Future.get | Future có thể không bao giờ hoàn tất | Không dùng silent discard với Future nếu không hoàn tất/cancel rõ |
| Chỉ đo số exception mà không đo task bị bỏ | Không thấy mất dữ liệu khi dùng DiscardPolicy | Metric riêng cho dropped task và rejection |
| Retry ngay vô hạn trong handler | Tạo vòng lặp rejection, tăng tải và có thể đệ quy | Retry có giới hạn, backoff và thay đổi điều kiện |
| Không phân biệt rejection do quá tải và shutdown | Xử lý sai vòng đời task | Kiểm tra trạng thái executor và chính sách đóng |
| Dùng CallerRuns để thay cho capacity planning | Caller có thể bị quá tải, latency tăng đột biến | Kết hợp queue giới hạn, metrics và admission control |

## 15. Bài tập thực hành

**Bài tập 1 — Quan sát AbortPolicy.** Tạo pool một worker, queue capacity một. Dùng latch để giữ worker bận, gửi thêm một task vào queue rồi gửi task thứ ba. Bắt `RejectedExecutionException` và ghi nhận task nào chạy, task nào chờ, task nào bị từ chối.

**Bài tập 2 — CallerRuns.** Giữ pool ở trạng thái đầy và gửi task tiếp theo bằng `CallerRunsPolicy`. In tên thread trong task để xác nhận nó chạy trên luồng caller. Sau đó shutdown pool rồi gửi task mới; quan sát task không được chạy.

**Bài tập 3 — Future bị bỏ.** Gửi Callable bằng `submit` vào executor dùng `DiscardPolicy` trong trạng thái đầy. Quan sát Future không hoàn tất. Giải thích vì sao `get()` có thể chờ vô hạn và đề xuất cách tránh.

**Bài tập 4 — DiscardOldest.** Dùng queue FIFO capacity nhỏ. Giữ worker bận, đưa hai task vào queue, sau đó gửi task thứ ba. Đánh dấu thứ tự task để xác định task ở head queue bị bỏ. Lặp lại với queue ưu tiên và giải thích khác biệt.

**Bài tập 5 — Custom handler.** Viết handler tăng `AtomicLong` counter, ghi metric và ném `RejectedExecutionException`. Kiểm tra counter tăng đúng khi pool đầy và khi executor đã shutdown.

**Bài tập 6 — Chọn policy.** Với ba công việc: ghi nhận giao dịch, gửi metric không quan trọng và làm mới cache có thể thay thế, chọn policy hoặc kiến trúc admission phù hợp. Giải thích cách bảo đảm không mất dữ liệu ở tác vụ quan trọng.

## 16. Ghi nhớ

- `RejectedExecutionHandler` được gọi khi `ThreadPoolExecutor` không thể nhận task, thường do pool shutdown hoặc đạt giới hạn worker và queue.
- `AbortPolicy` báo lỗi bằng `RejectedExecutionException`; đây là policy mặc định và giúp caller biết task chưa được tiếp nhận.
- `CallerRunsPolicy` chạy task trên caller khi pool chưa shutdown, tạo backpressure nhưng có thể làm tăng latency hoặc block event loop; khi shutdown, nó bỏ qua task.
- `DiscardPolicy` âm thầm bỏ task mới; `DiscardOldestPolicy` bỏ head queue rồi thử gửi task mới, không nhất thiết là task cũ nhất theo thời gian với mọi loại queue.
- Silent discard có thể khiến FutureTask bị bỏ không bao giờ hoàn tất; `Future.get()` có thể chờ vô hạn nếu không có cơ chế complete/cancel riêng.
- Chọn policy theo mức độ quan trọng của task, khả năng chạy trên caller, queue ordering, shutdown behavior và yêu cầu quan sát lỗi.
- Backpressure cần được thiết kế ở cả queue, admission control, semaphore, rate limit và durable queue; rejection handler không thay thế capacity planning.

