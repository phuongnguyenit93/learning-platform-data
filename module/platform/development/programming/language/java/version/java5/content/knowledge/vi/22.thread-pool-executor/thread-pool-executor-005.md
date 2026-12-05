# `keepAliveTime` và vòng đời luồng nhàn rỗi trong `ThreadPoolExecutor`

`ThreadPoolExecutor` quản lý một nhóm worker thread để thực thi các task được gửi vào. Khi không có task để xử lý, worker có thể chờ task mới trong một khoảng thời gian. Tham số **`keepAliveTime`** quy định khoảng chờ nhàn rỗi trước khi một worker đủ điều kiện bị kết thúc và loại khỏi pool.

Theo mặc định, `keepAliveTime` áp dụng cho số worker vượt quá `corePoolSize`; các core worker được giữ lại ngay cả khi đang nhàn rỗi. Có thể thay đổi hành vi này bằng `allowCoreThreadTimeOut(true)` để core worker cũng được phép kết thúc sau thời gian nhàn rỗi. Cần hiểu mối liên hệ giữa `keepAliveTime`, `corePoolSize`, `maximumPoolSize` và work queue để cấu hình pool đúng với tải thực tế.

Bài thuộc chương **ThreadPoolExecutor** của module `JAVA_VERSION_JAVA5`. Các API này vẫn được dùng trong Java hiện đại. Nội dung tập trung vào vòng đời worker, cách cấu hình và quan sát pool, cùng các lưu ý khi điều chỉnh chính sách theo tải.

## 1. `keepAliveTime` là gì?

`keepAliveTime` là khoảng thời gian một worker **chờ task mới khi đang nhàn rỗi** trước khi có thể bị loại khỏi pool. Nó được truyền cùng `TimeUnit` khi tạo `ThreadPoolExecutor`, hoặc thay đổi sau khi tạo bằng `setKeepAliveTime(...)`.

Ví dụ cấu hình:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,                         // corePoolSize
    8,                         // maximumPoolSize
    45,                        // keepAliveTime
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(100)
);
```

Pool có:

- `corePoolSize = 2`: mức worker cơ sở được giữ lại theo chính sách mặc định.
- `maximumPoolSize = 8`: số worker tối đa có thể tồn tại.
- `keepAliveTime = 45 seconds`: worker vượt quá mức core, khi không có task để lấy, có thể kết thúc sau khoảng chờ nhàn rỗi này.
- `ArrayBlockingQueue<>(100)`: hàng đợi task có sức chứa tối đa 100 phần tử.

**`keepAliveTime` không phải thời hạn chạy của task.** Một task đang thực thi 10 phút không bị kết thúc chỉ vì `keepAliveTime` là 45 giây. Thời gian này điều khiển worker chờ việc mới, không điều khiển thời lượng xử lý công việc hiện tại.

## 2. Core worker và worker vượt quá core

`ThreadPoolExecutor` phân biệt số lượng worker theo ngưỡng `corePoolSize`:

| Nhóm theo chính sách pool | Hành vi mặc định khi nhàn rỗi |
| --- | --- |
| Worker trong mức `corePoolSize` | Được giữ lại, không hết hạn theo `keepAliveTime` |
| Worker làm số lượng vượt `corePoolSize` | Có thể bị kết thúc khi chờ task quá `keepAliveTime` |

Ví dụ `corePoolSize = 2`, `maximumPoolSize = 6`:

```text
Số worker hiện có: 5

2 worker trong mức core
3 worker vượt mức core

Khi không còn task:
  - 2 worker core được giữ lại theo mặc định
  - 3 worker vượt core chờ theo keepAliveTime
  - worker vượt core có thể kết thúc khi hết thời gian chờ

Số worker còn lại theo mặc định: 2
```

Đây là cách giải thích theo chính sách của pool; không nên gắn một thread cụ thể vĩnh viễn với nhãn “core” hoặc “non-core”. `ThreadPoolExecutor` quyết định worker nào cần chờ có timeout dựa trên số worker hiện tại và cấu hình tại thời điểm lấy task.

Nếu `corePoolSize` bằng `maximumPoolSize`, không có phần worker vượt ngưỡng core. Khi đó `keepAliveTime` không làm các core worker hết hạn theo mặc định.

## 3. Vì sao pool cần giữ worker nhàn rỗi?

Việc giữ lại một số worker giúp task đến tiếp theo được xử lý mà không cần tạo thread mới. Đổi lại, mỗi worker nhàn rỗi vẫn tiêu thụ tài nguyên như stack, đối tượng thread và một phần chi phí quản lý.

`keepAliveTime` tạo điểm cân bằng:

- **Thời gian ngắn:** pool thu hẹp nhanh khi tải giảm, giảm số worker nhàn rỗi; tải tăng trở lại có thể cần tạo worker mới thường xuyên hơn.
- **Thời gian dài:** pool giữ worker lâu hơn, có thể giảm chi phí tạo thread khi tải dao động; đổi lại nhiều worker có thể nằm chờ dù không cần thiết.
- **Core timeout bật:** pool có thể co xuống dưới `corePoolSize`, thậm chí về 0 worker nếu không còn task.

Không có một giá trị `keepAliveTime` phù hợp cho mọi ứng dụng. Hãy chọn dựa trên độ dao động của tải, chi phí tạo worker, giới hạn tài nguyên và yêu cầu độ trễ khi task mới đến.

## 4. `keepAliveTime` tương tác với cách `execute()` nhận task

Muốn hiểu tại sao một pool tạo thêm worker, cần hiểu thứ tự xử lý cơ bản của `ThreadPoolExecutor.execute(task)`:

1. Nếu số worker đang chạy nhỏ hơn `corePoolSize`, pool cố gắng tạo worker mới để chạy task.
2. Nếu đã đạt core, pool thử đưa task vào work queue.
3. Nếu queue nhận task, task chờ worker xử lý.
4. Nếu queue không nhận được task (ví dụ queue đã đầy), pool có thể tạo worker vượt core cho đến `maximumPoolSize`.
5. Nếu không thể thêm worker hoặc queue không nhận task, task bị từ chối theo `RejectedExecutionHandler`.

```text
Task mới
   |
   v
workerCount < corePoolSize?
   | Có                         | Không
   v                            v
Tạo core worker             Thử đưa vào queue
                                  |
                         Queue nhận được?
                           | Có       | Không
                           v          v
                       Chờ xử lý   workerCount < max?
                                      | Có       | Không
                                      v          v
                                  Tạo worker  RejectedExecutionHandler
```

Hệ quả đối với `keepAliveTime`:

- Queue không giới hạn thường tiếp nhận task trước khi pool cần tạo worker vượt core; `maximumPoolSize` vì thế có thể không phát huy tác dụng như mong đợi.
- Queue có giới hạn có thể đầy, khiến pool tạo thêm worker vượt core; những worker bổ sung này sẽ là nhóm chịu ảnh hưởng của `keepAliveTime` theo mặc định.
- `SynchronousQueue` không lưu task để chờ; nó chuyển giao trực tiếp cho worker. Khi không có worker nhận ngay, pool có thể tạo thêm worker đến giới hạn.

`keepAliveTime` chỉ quyết định worker chờ việc mới tồn tại bao lâu; nó không quyết định trực tiếp queue có đầy hay không.

## 5. Cấu hình queue làm thay đổi ý nghĩa thực tế của keep-alive

Các loại queue thường gặp:

| Queue | Đặc điểm | Ảnh hưởng tới số worker |
| --- | --- | --- |
| `LinkedBlockingQueue` không chỉ định capacity | Dung lượng thực tế rất lớn theo giới hạn triển khai | Thường queue nhận task sau khi đạt core; pool ít khi mở rộng vượt core |
| `ArrayBlockingQueue<>(capacity)` | Dung lượng cố định | Khi queue đầy, pool có thể mở rộng worker đến maximum |
| `SynchronousQueue` | Không lưu phần tử; cần có worker nhận trực tiếp | Có thể tạo worker vượt core nhanh hơn khi tải đồng thời tăng |

Ví dụ, một fixed pool thường được tạo với `corePoolSize` bằng `maximumPoolSize`. Nếu dùng queue không giới hạn, pool có thể xếp thêm nhiều task thay vì tạo worker vượt core. Trong trường hợp này, thay đổi `maximumPoolSize` hoặc `keepAliveTime` có thể không tạo hiệu ứng mà người cấu hình mong đợi.

Khi cần kiểm soát đồng thời số worker và lượng task chờ, hãy chọn queue có giới hạn phù hợp và xác định chính sách từ chối/backpressure. Không nên chỉ tăng `maximumPoolSize` mà bỏ qua kích thước queue.

## 6. Cho phép core worker hết hạn bằng `allowCoreThreadTimeOut`

Mặc định, core worker không hết hạn chỉ vì nhàn rỗi. Có thể cho phép core worker kết thúc sau thời gian chờ bằng:

```java
executor.allowCoreThreadTimeOut(true);
```

Khi bật:

- Cả worker trong mức core và worker vượt core đều có thể hết hạn sau `keepAliveTime` nhàn rỗi.
- Pool có thể giảm số worker xuống dưới `corePoolSize`.
- Khi task mới đến, executor sẽ tạo worker nếu cần để thực thi task.
- `keepAliveTime` phải **lớn hơn 0** khi bật core thread timeout.

Ví dụ:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    8,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(100)
);

executor.allowCoreThreadTimeOut(true);
```

Sau một khoảng không có task, các core worker cũng có thể kết thúc. Nếu một task mới được gửi sau đó, pool tạo worker mới theo thuật toán tiếp nhận task.

Đây là lựa chọn hữu ích cho component có thời gian nhàn rỗi dài hoặc pool không cần giữ worker thường trực. Tuy nhiên, nếu task đến thưa nhưng yêu cầu độ trễ thấp, việc liên tục tạo worker có thể làm tăng latency ở lần tải trở lại.

## 7. Vì sao core timeout yêu cầu keep-alive dương?

Khi core timeout được bật, `ThreadPoolExecutor` cần một khoảng chờ dương để quyết định lúc nào core worker nhàn rỗi được phép kết thúc. Nếu `keepAliveTime` bằng 0 hoặc âm, không còn khoảng thời gian chờ hợp lệ cho chính sách này.

Các quy tắc cần nhớ:

- Constructor cho phép `keepAliveTime` bằng 0 trong cấu hình thông thường.
- `allowCoreThreadTimeOut(true)` yêu cầu `keepAliveTime > 0`.
- Nếu core timeout đang bật, việc đặt keep-alive về 0 hoặc giá trị âm không hợp lệ.
- `setKeepAliveTime(...)` nhận thời gian không âm; giá trị 0 có nghĩa worker vượt core có thể kết thúc ngay sau khi trở nên nhàn rỗi.

Ví dụ:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2, 4, 10, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(20)
);

executor.allowCoreThreadTimeOut(true);

// Không hợp lệ khi core timeout đang bật:
// executor.setKeepAliveTime(0, TimeUnit.SECONDS);
```

Nếu cấu hình không hợp lệ, API ném `IllegalArgumentException`. Nên kiểm tra và quản lý cấu hình ngay khi khởi tạo pool thay vì đợi đến lúc tải thay đổi mới phát hiện.

## 8. Thay đổi keep-alive sau khi pool đã chạy

Có thể đọc và thay đổi giá trị:

```java
long current = executor.getKeepAliveTime(TimeUnit.SECONDS);

executor.setKeepAliveTime(60, TimeUnit.SECONDS);
```

`setKeepAliveTime(value, unit)` thay đổi thời gian nhàn rỗi được dùng trong chính sách chờ của worker. Khi giảm thời gian, triển khai có thể đánh thức worker đang chờ để chúng đánh giá lại điều kiện timeout sớm hơn. Không nên dùng API này như một cách kết thúc ngay một worker đang thực thi task.

Lưu ý:

- Giá trị chỉ tác động đến thời gian worker chờ task; task đang chạy không bị ngắt vì keep-alive thay đổi.
- Nếu core timeout bật, giá trị mới vẫn phải dương.
- Đơn vị thời gian được chuyển sang đơn vị nội bộ; nên dùng `TimeUnit` thay vì tự nhân/chia số để tránh nhầm đơn vị.
- Việc thay đổi cấu hình trong lúc tải cao cần được quan sát qua metrics để xác nhận hiệu ứng thực tế.

Ví dụ thay đổi theo chế độ tải:

```java
void useLowTrafficPolicy(ThreadPoolExecutor executor) {
    executor.setKeepAliveTime(20, TimeUnit.SECONDS);
    executor.allowCoreThreadTimeOut(true);
}

void useSteadyTrafficPolicy(ThreadPoolExecutor executor) {
    executor.setKeepAliveTime(60, TimeUnit.SECONDS);
    executor.allowCoreThreadTimeOut(false);
}
```

Đây chỉ là minh họa cách đóng gói chính sách; hệ thống thực tế cần tránh nhiều thành phần cùng thay đổi cấu hình pool mà không có quy ước sở hữu rõ ràng.

## 9. Khởi động core worker trước khi có task

Thông thường, `ThreadPoolExecutor` tạo worker khi có task cần chạy. Nếu muốn khởi động trước một số hoặc toàn bộ core worker, có thể dùng:

```java
int started = executor.prestartAllCoreThreads();
```

Hoặc:

```java
boolean started = executor.prestartCoreThread();
```

Các phương thức này hữu ích khi muốn chuẩn bị worker trước thời điểm tải dự kiến tăng. Chúng không làm core worker trở thành luồng tồn tại vĩnh viễn: nếu bật `allowCoreThreadTimeOut(true)`, worker đã prestart vẫn có thể kết thúc sau thời gian nhàn rỗi.

Prestart có thể giảm chi phí tạo worker ở thời điểm nhận task đầu tiên, nhưng cũng làm pool sử dụng tài nguyên sớm hơn. Chỉ nên dùng khi yêu cầu latency hoặc mô hình tải có cơ sở rõ ràng.

## 10. Ví dụ cấu hình pool và quan sát hành vi

Ví dụ dưới đây tạo pool có hai core worker, tối đa sáu worker, queue giới hạn 50 task và keep-alive 20 giây:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class KeepAliveDemo {
    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            2,
            6,
            20,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(50),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 0; i < 10; i++) {
                final int taskId = i;
                executor.execute(() -> {
                    System.out.println(
                        Thread.currentThread().getName()
                            + " xử lý task " + taskId
                    );
                    try {
                        Thread.sleep(500);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                });
            }

            System.out.println("Pool size: " + executor.getPoolSize());
            System.out.println("Active: " + executor.getActiveCount());
            System.out.println("Queue size: " + executor.getQueue().size());
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Với ví dụ này, các task có thể được xử lý bởi core worker; nếu queue đầy trong khi tải tiếp tục đến, pool mới cần mở rộng vượt core. Vì queue có sức chứa 50 và ví dụ chỉ gửi 10 task, không thể mặc định rằng pool sẽ tạo đủ sáu worker. Đây là lý do phải hiểu tương tác giữa queue và pool size khi đánh giá keep-alive.

Không nên viết kiểm thử dựa trên giả định rằng thread sẽ kết thúc chính xác tại mili giây thứ 20. Scheduling của hệ điều hành, thời gian thức dậy của worker và tải máy làm thời điểm quan sát có thể dao động. Hãy kiểm tra xu hướng và trạng thái bằng metrics với khoảng chờ đủ rộng.

## 11. Theo dõi vòng đời worker bằng metrics

`ThreadPoolExecutor` cung cấp các phương thức quan sát hữu ích:

| API | Ý nghĩa |
| --- | --- |
| `getPoolSize()` | Số worker hiện tại, là giá trị quan sát tại thời điểm gọi |
| `getActiveCount()` | Ước lượng số worker đang thực thi task |
| `getLargestPoolSize()` | Số worker lớn nhất pool từng đạt |
| `getTaskCount()` | Ước lượng tổng số task đã được lên lịch thực thi |
| `getCompletedTaskCount()` | Ước lượng số task đã hoàn tất |
| `getQueue().size()` | Số task đang chờ trong queue tại thời điểm quan sát |
| `isShutdown()` | Pool đã bắt đầu shutdown hay chưa |
| `isTerminated()` | Pool đã kết thúc hoàn toàn hay chưa |

Metrics này chủ yếu là thông tin quan sát; một số giá trị là ước lượng và có thể thay đổi ngay sau khi đọc. Không dùng một snapshot riêng lẻ để kết luận chính xác toàn bộ lịch sử thực thi.

Để đánh giá `keepAliveTime`, theo dõi theo thời gian:

- Pool size sau khi tải giảm.
- Active count và queue size trong giai đoạn nhàn rỗi.
- Tần suất tạo worker mới khi tải quay lại.
- Task latency ở thời điểm bắt đầu tải.
- Số lần task bị từ chối.

Nếu pool co xuống nhanh nhưng latency tăng khi tải quay lại, có thể keep-alive quá ngắn hoặc core timeout không phù hợp. Nếu pool giữ nhiều worker lâu trong khi tải thấp, có thể cân nhắc giảm keep-alive hoặc bật core timeout.

## 12. Phân biệt keep-alive với các giới hạn thời gian khác

| Khái niệm | Điều khiển điều gì? |
| --- | --- |
| `ThreadPoolExecutor.keepAliveTime` | Thời gian worker nhàn rỗi chờ task mới trước khi có thể bị loại |
| `Future.get(timeout, unit)` | Thời gian luồng gọi chờ kết quả future |
| HTTP/socket timeout | Thời gian chờ thao tác mạng |
| Task deadline | Thời hạn nghiệp vụ mà task cần đáp ứng |
| Scheduled task delay | Thời điểm một task được phép bắt đầu chạy |

Các khái niệm này không thay thế cho nhau. Ví dụ, một task đang chờ phản hồi HTTP vẫn là task đang chạy đối với worker; `keepAliveTime` không kết thúc nó. Muốn giới hạn thời gian I/O, phải cấu hình timeout ở HTTP client hoặc API mạng.

Tương tự, `Future.get(5, TimeUnit.SECONDS)` hết hạn chỉ có nghĩa caller ngừng chờ sau năm giây; nó không tự động thay đổi keep-alive hay dừng worker đang chạy task.

## 13. Quan hệ với các loại executor khác

`keepAliveTime` là cấu hình của `ThreadPoolExecutor`, nhưng không nên áp dụng cùng một cách suy luận cho mọi executor:

- `Executors.newFixedThreadPool(n)` sử dụng số core và maximum bằng nhau; theo mặc định core worker được giữ lại khi nhàn rỗi, nên keep-alive không làm pool co xuống.
- `Executors.newCachedThreadPool()` dùng chính sách pool có thể mở rộng và worker nhàn rỗi có thời gian sống giới hạn; phù hợp với task ngắn, tải biến động nhưng cần cân nhắc số thread có thể tăng.
- `ScheduledThreadPoolExecutor` có mô hình core worker và delayed task queue riêng. Không nên coi `keepAliveTime` như thời gian hết hạn của scheduled task; thời điểm chạy task được quyết định bởi delay/period và chính sách scheduler. Tài liệu API cũng khuyến nghị tránh đặt `corePoolSize` bằng 0 hoặc bật `allowCoreThreadTimeOut` cho loại executor này, vì pool có thể không còn worker để xử lý task khi chúng đến hạn chạy.
- Executor dùng virtual thread trên JDK hỗ trợ virtual threads có mô hình quản lý khác với pool platform thread truyền thống; không nên mang nguyên giả định giữ worker platform thread sang mô hình đó.

Khi dùng factory method của `Executors`, cần hiểu chính sách queue và kích thước pool mà factory tạo ra. Nếu cần kiểm soát chi tiết `keepAliveTime`, core timeout, queue và rejection policy, cấu hình `ThreadPoolExecutor` trực tiếp thường rõ ràng hơn.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nghĩ `keepAliveTime` giới hạn thời gian chạy task | Nhầm thời gian worker chờ với task runtime | Đặt timeout tại thao tác I/O hoặc deadline của task |
| Nghĩ core worker tự hết hạn theo keep-alive | Core timeout mặc định tắt | Gọi `allowCoreThreadTimeOut(true)` nếu thực sự cần |
| Bật core timeout với keep-alive bằng 0 | Core timeout yêu cầu thời gian dương | Cấu hình keep-alive dương trước khi bật |
| Tăng `maximumPoolSize` nhưng pool không tăng worker | Queue không giới hạn tiếp nhận task trước | Chọn queue có giới hạn phù hợp và thiết kế backpressure |
| Đặt keep-alive rất dài cho tải thưa | Worker nhàn rỗi giữ tài nguyên lâu | Đo tải và cân nhắc giảm thời gian hoặc bật core timeout |
| Đặt keep-alive quá ngắn | Worker bị tạo/hủy thường xuyên khi tải dao động | Quan sát task arrival và latency để chọn thời gian hợp lý |
| Nghĩ prestart giữ worker mãi mãi | Core worker vẫn có thể hết hạn nếu core timeout bật | Xem prestart là khởi động sớm, không phải cam kết tồn tại |
| Chờ worker kết thúc đúng một thời điểm chính xác | Lịch chạy thread và tải máy không xác định chính xác | Kiểm tra xu hướng bằng metrics và timeout đủ rộng |
| Dùng keep-alive để xử lý task bị treo | Worker đang thực thi không phải worker nhàn rỗi | Đặt timeout/cancellation trong task và thao tác I/O |

## 15. Bài thực hành

### Bài 1: Dự đoán vòng đời worker

Một pool có `corePoolSize = 3`, `maximumPoolSize = 7`, `keepAliveTime = 15 seconds`, core timeout tắt. Sau một đợt tải, pool đã tạo bảy worker và sau đó không còn task.

**Câu hỏi:** Theo chính sách mặc định, nhóm worker nào có thể kết thúc sau thời gian nhàn rỗi?

**Đáp án:** Bốn worker vượt mức core có thể kết thúc sau khi chờ quá keep-alive; ba worker trong mức core được giữ lại theo mặc định.

### Bài 2: Bật core timeout

Giữ cấu hình trên và gọi `allowCoreThreadTimeOut(true)`.

**Câu hỏi:** Sau khi không còn task, pool có thể còn bao nhiêu worker?

**Đáp án:** Các worker core cũng có thể hết hạn. Khi không còn task, pool có thể giảm về 0 worker. Task mới đến sẽ khiến executor tạo worker để xử lý.

### Bài 3: Vì sao maximumPoolSize không có tác dụng?

Pool có `corePoolSize = 4`, `maximumPoolSize = 20` và queue không giới hạn. Tải tăng làm bốn worker bận, nhiều task tiếp tục được gửi.

**Câu hỏi:** Vì sao pool thường không tăng đến 20 worker?

**Đáp án:** Sau khi đạt core, queue không giới hạn vẫn nhận task nên thuật toán `execute()` không cần tạo worker vượt core. Queue có giới hạn hoặc cơ chế handoff thay đổi hành vi mở rộng.

### Bài 4: Chọn chính sách

Một service chỉ có tải theo từng đợt, đôi lúc nhàn rỗi nhiều phút. Mỗi task ngắn và yêu cầu giảm số platform thread khi không có tải.

**Gợi ý:** cân nhắc `allowCoreThreadTimeOut(true)` với `keepAliveTime` dương; đo latency khi tải quay lại và tài nguyên tiết kiệm được. Nếu task đến liên tục hoặc yêu cầu độ trễ rất thấp, giữ core worker có thể phù hợp hơn.

## 16. Quy tắc áp dụng trong Java hiện đại

1. Hiểu `keepAliveTime` là thời gian worker **nhàn rỗi chờ task**, không phải timeout của task.
2. Theo mặc định, keep-alive áp dụng cho worker vượt `corePoolSize`; core worker được giữ lại.
3. Chỉ bật `allowCoreThreadTimeOut(true)` khi muốn core worker cũng có thể kết thúc; khi bật, `keepAliveTime` phải lớn hơn 0.
4. Xem xét queue cùng `corePoolSize` và `maximumPoolSize`: queue không giới hạn có thể khiến pool không mở rộng vượt core.
5. Dùng `setKeepAliveTime` và `setAllowCoreThreadTimeOut` để thay đổi chính sách khi cần, nhưng không coi chúng là cơ chế dừng task đang chạy.
6. Dùng prestart khi cần chuẩn bị worker trước tải; nhớ rằng core timeout vẫn có thể làm worker prestart kết thúc.
7. Theo dõi pool size, active count, queue size, task latency và rejection để đánh giá cấu hình theo tải thật.
8. Phân biệt keep-alive với timeout I/O, timeout chờ Future và deadline nghiệp vụ.
9. Hiểu chính sách của từng loại executor; không áp dụng máy móc giả định của `ThreadPoolExecutor` cho scheduled executor hoặc virtual-thread executor.

`keepAliveTime` là một phần của chính sách co giãn worker trong `ThreadPoolExecutor`. Cấu hình đúng đòi hỏi nhìn đồng thời vào **core size, maximum size, queue và đặc điểm tải**. Khi các yếu tố này được thiết kế cùng nhau, pool có thể giảm tài nguyên lúc nhàn rỗi mà vẫn đáp ứng được nhu cầu xử lý khi công việc quay trở lại.
