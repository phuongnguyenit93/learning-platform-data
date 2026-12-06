# Giới hạn tài nguyên và kiểm soát tốc độ nhận việc

## 1. Vì sao ThreadPoolExecutor cần giới hạn tài nguyên?

Một thread pool giúp tái sử dụng worker và giới hạn số luồng thực thi đồng thời. Tuy nhiên, **giới hạn số worker chưa đồng nghĩa với giới hạn tổng tài nguyên**. Nếu pool có số worker cố định nhưng hàng đợi không giới hạn, ứng dụng vẫn có thể nhận hàng triệu tác vụ chờ, giữ nhiều đối tượng trong heap, tăng độ trễ và cuối cùng cạn bộ nhớ.

Trong hệ thống có tải biến động, tốc độ tác vụ đi vào có thể cao hơn tốc độ worker xử lý. Nếu executor cứ tiếp tục nhận việc, backlog sẽ tăng. Một thiết kế đáng tin cậy cần kiểm soát đồng thời:

- Số worker được phép chạy.
- Số tác vụ được phép chờ.
- Hành vi khi cả worker lẫn hàng đợi đã đầy.
- Tốc độ producer gửi công việc khi consumer không theo kịp.
- Chính sách xử lý tác vụ bị từ chối, timeout hoặc cần retry.

**`ThreadPoolExecutor`** trong `java.util.concurrent` cung cấp các tham số để thực hiện việc đó: `corePoolSize`, `maximumPoolSize`, `keepAliveTime`, `BlockingQueue` và `RejectedExecutionHandler`. API được đưa vào Java 5 và vẫn là công cụ chuẩn trong Java hiện đại khi cần kiểm soát pool và backlog.

Bài thuộc chương **ThreadPoolExecutor** của module **JAVA_VERSION_JAVA5**. Trọng tâm là giới hạn tài nguyên và kiểm soát tốc độ nhận việc, không đi sâu vào những cơ chế đã lỗi thời. Sau bài học, người đọc có thể thiết kế một pool có giới hạn rõ ràng, dự đoán cách executor nhận tác vụ và lựa chọn chính sách khi hệ thống bão hòa.

## 2. Một thread pool có nhiều giới hạn khác nhau

Xét pool có ba worker và hàng đợi chứa tối đa một trăm tác vụ. Tại một thời điểm, pool có thể giữ:

- Tối đa ba tác vụ đang được worker thực thi.
- Tối đa một trăm tác vụ chờ trong queue.
- Những tác vụ tiếp theo chỉ được nhận nếu executor có thể tạo thêm worker trong giới hạn hoặc chính sách nhận việc cho phép.

Vì vậy, **số worker và dung lượng queue là hai giới hạn riêng**.

| Tài nguyên | Tham số/cơ chế | Điều cần kiểm soát |
|---|---|---|
| Worker lõi | `corePoolSize` | Số worker pool duy trì theo chính sách lõi |
| Tổng worker | `maximumPoolSize` | Trần số worker |
| Worker dư | `keepAliveTime` | Thời gian worker vượt core có thể rảnh trước khi bị thu hồi |
| Tác vụ chờ | `BlockingQueue` | Số công việc được giữ lại để xử lý sau |
| Tác vụ bị từ chối | `RejectedExecutionHandler` | Cách phản ứng khi không thể nhận thêm |
| Bộ nhớ mỗi tác vụ | Thiết kế task và payload | Kích thước dữ liệu được giữ trong queue |
| Độ trễ chờ | Queue depth và tốc độ xử lý | Thời gian tác vụ phải đợi trước khi chạy |

Nếu chỉ đặt `maximumPoolSize` mà dùng queue không giới hạn, pool thường không tăng worker vượt core khi queue vẫn nhận được tác vụ. Queue có thể phình ra trước khi `maximumPoolSize` được dùng. Do đó, muốn kiểm soát cả số luồng và backlog, cần thiết kế queue cùng các tham số pool.

## 3. Cách ThreadPoolExecutor nhận một tác vụ

Với cấu hình thông thường, khi gọi `execute(task)`, `ThreadPoolExecutor` xử lý theo thứ tự khái quát sau:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, executor thử tạo worker mới để chạy tác vụ.
2. Nếu đã có đủ worker lõi, executor thử đưa tác vụ vào `workQueue`.
3. Nếu queue không nhận được tác vụ vì đã đầy, executor thử tạo worker mới cho đến `maximumPoolSize`.
4. Nếu không thể thêm worker hoặc executor đã shutdown, tác vụ bị từ chối qua `RejectedExecutionHandler`.

Sơ đồ:

~~~text
                  execute(task)
                       |
                       v
           workers < corePoolSize?
                 /          \
               Có            Không
               |               |
               v               v
        Tạo worker mới     offer vào queue
                               |
                       +-------+-------+
                       |               |
                    Thành công       Queue đầy
                       |               |
                       v               v
                 Chờ worker       workers < max?
                                    /       \
                                  Có         Không
                                  |            |
                                  v            v
                             Tạo worker     RejectedExecutionHandler
                             vượt core
~~~

Điểm quan trọng là **executor ưu tiên đưa tác vụ vào queue sau khi đạt core**, rồi mới tăng worker vượt core khi queue không nhận được tác vụ. Vì vậy, `maximumPoolSize` không có nghĩa pool sẽ lập tức tạo đủ số worker tối đa khi tải tăng.

### Ví dụ suy luận

Giả sử:

- `corePoolSize = 2`
- `maximumPoolSize = 4`
- queue có sức chứa `3`

Khi gửi liên tục các tác vụ chậm, trạng thái có thể diễn tiến như sau:

| Số tác vụ đã gửi thêm | Worker | Queue | Hành vi |
|---:|---:|---:|---|
| 1 | 1 | 0 | Tạo worker đầu tiên |
| 2 | 2 | 0 | Tạo worker thứ hai |
| 3 | 2 | 1 | Đưa vào queue |
| 4 | 2 | 2 | Đưa vào queue |
| 5 | 2 | 3 | Đưa vào queue |
| 6 | 3 | 3 | Queue đầy, tạo worker vượt core |
| 7 | 4 | 3 | Tạo worker thứ tư |
| 8 | 4 | 3 | Từ chối theo rejection policy |

Bảng là ví dụ về một đợt gửi nhanh khi các worker chưa hoàn tất tác vụ; nếu worker hoàn thành trong lúc producer gửi, trạng thái thực tế có thể khác.

## 4. Cấu hình ThreadPoolExecutor với queue có giới hạn

Constructor thường dùng:

~~~java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue
)
~~~

Ví dụ:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,                          // corePoolSize
    4,                          // maximumPoolSize
    30L,                        // keepAliveTime
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100)
);
~~~

Cấu hình này có ý nghĩa:

- Pool dùng hai worker lõi.
- Khi queue còn chỗ, tác vụ mới được xếp vào queue sau khi đã đạt core.
- Khi queue đầy, pool có thể tăng số worker lên tối đa bốn.
- Khi queue đầy và đã đạt bốn worker, tác vụ mới bị từ chối theo `AbortPolicy` mặc định.
- Worker vượt `corePoolSize` có thể được thu hồi sau thời gian rảnh theo `keepAliveTime`.

`100` là dung lượng queue, không phải giới hạn tổng số tác vụ đã từng gửi. Trong cấu hình trên, số tác vụ đang chạy và chờ có thể lên đến khoảng `4 + 100` khi pool bão hòa, tùy trạng thái thực tế. Queue giới hạn số phần tử chờ; nó không giới hạn kích thước payload của từng tác vụ.

### Queue có giới hạn không đồng nghĩa toàn hệ thống đã có giới hạn

Nếu ứng dụng có nhiều pool, mỗi pool có queue riêng, tổng dung lượng chờ là tổng các queue. Nếu producer tạo thêm danh sách task trước khi submit, các danh sách đó cũng giữ bộ nhớ. Nếu tác vụ tham chiếu tới request body lớn hoặc object graph lớn, queue chỉ giới hạn số tham chiếu chứ không giới hạn chính xác số byte.

Vì vậy, giới hạn tài nguyên cần xem xét toàn bộ đường đi:

- Số tác vụ đang chạy.
- Số tác vụ đang chờ trong executor.
- Buffer và queue ở tầng upstream.
- Kích thước dữ liệu được giữ bởi mỗi tác vụ.
- Số executor cùng tồn tại trong ứng dụng.

## 5. Chọn BlockingQueue phù hợp

`ThreadPoolExecutor` nhận một `BlockingQueue<Runnable>` để giữ các tác vụ chưa được worker thực thi. Loại queue ảnh hưởng trực tiếp đến hành vi mở rộng worker và mức backlog.

### ArrayBlockingQueue

`ArrayBlockingQueue` là queue có giới hạn dung lượng cố định:

~~~java
BlockingQueue<Runnable> queue =
    new ArrayBlockingQueue<Runnable>(200);
~~~

Đặc điểm:

- Có sức chứa xác định khi tạo.
- Không tăng dung lượng vượt mức đã khai báo.
- Dễ dự đoán giới hạn số tác vụ chờ.
- Có thể chọn fairness trong constructor nếu cần chính sách chờ công bằng, nhưng fairness có thể ảnh hưởng throughput.

Phù hợp khi cần giới hạn backlog rõ ràng và có thể ước lượng số tác vụ chờ tối đa.

### LinkedBlockingQueue

`LinkedBlockingQueue` có thể được tạo với dung lượng giới hạn:

~~~java
BlockingQueue<Runnable> queue =
    new LinkedBlockingQueue<Runnable>(500);
~~~

Nếu dùng constructor không tham số, queue có dung lượng lý thuyết rất lớn theo giới hạn của implementation, nên trong thực tế thường được xem là **không giới hạn hữu ích**. Với `ThreadPoolExecutor`, hãy truyền capacity rõ ràng khi cần kiểm soát bộ nhớ.

Đặc điểm:

- Có thể chọn dung lượng hữu hạn.
- Dựa trên các node liên kết nên có overhead bộ nhớ cho mỗi phần tử.
- Có thể phù hợp khi cần queue lớn hơn hoặc hành vi enqueue/dequeue phù hợp với workload.
- Không nên chọn constructor mặc định chỉ vì muốn tránh rejection; backlog vẫn có thể tích tụ đến khi bộ nhớ cạn.

### SynchronousQueue

`SynchronousQueue` không lưu phần tử để chờ theo cách queue thông thường. Một lần đưa phần tử vào cần có worker nhận trực tiếp hoặc một worker có thể được tạo để nhận:

~~~java
BlockingQueue<Runnable> handoff =
    new SynchronousQueue<Runnable>();
~~~

Đặc điểm:

- Không có dung lượng backlog lưu trữ.
- Tạo cơ chế handoff trực tiếp giữa producer và consumer.
- Nếu không có worker nhận và pool đã đạt `maximumPoolSize`, tác vụ có thể bị từ chối.
- Có thể khiến pool tăng worker nhanh hơn so với cấu hình queue có buffer.

Nó phù hợp với mô hình muốn chuyển việc trực tiếp sang worker và không muốn giữ backlog trong queue, nhưng phải đặt giới hạn worker hợp lý để tránh tạo quá nhiều luồng.

### So sánh lựa chọn

| Queue | Dung lượng | Hành vi khi worker bận | Khi phù hợp |
|---|---|---|---|
| `ArrayBlockingQueue(capacity)` | Hữu hạn, cố định | Giữ tối đa số task đã cấu hình rồi báo queue đầy | Cần giới hạn backlog rõ |
| `LinkedBlockingQueue(capacity)` | Hữu hạn nếu truyền capacity | Giữ task đến capacity rồi đầy | Cần queue liên kết có giới hạn |
| `LinkedBlockingQueue()` | Rất lớn về thực tế | Có thể tiếp tục nhận trong thời gian dài | Tránh dùng nếu cần giới hạn bộ nhớ |
| `SynchronousQueue` | Không lưu task chờ | Cần worker nhận trực tiếp hoặc tạo worker mới | Handoff trực tiếp, không muốn backlog |
| `PriorityBlockingQueue` | Không có giới hạn hữu ích mặc định | Giữ task theo thứ tự ưu tiên | Chỉ dùng khi ưu tiên quan trọng và có cơ chế giới hạn tải ở nơi khác |

Không có một queue tốt nhất cho mọi hệ thống. Hãy chọn theo mức backlog chấp nhận được, yêu cầu ưu tiên, độ trễ, bộ nhớ và chính sách khi bão hòa.

## 6. Vì sao queue không giới hạn nguy hiểm?

Giả sử mỗi tác vụ giữ một request, dữ liệu đã parse, một số object nghiệp vụ và callback. Nếu producer gửi nhanh hơn tốc độ xử lý trong thời gian dài, queue không giới hạn sẽ giữ ngày càng nhiều tham chiếu.

Hậu quả có thể gồm:

- Heap tăng dần và GC phải làm việc nhiều hơn.
- Thời gian chờ của tác vụ tăng dù số worker không đổi.
- Request cũ nằm chờ quá lâu, kết quả không còn hữu ích.
- Khi bộ nhớ gần cạn, hệ thống có thể ném `OutOfMemoryError`.
- Các thành phần upstream tiếp tục gửi việc và làm tình trạng nghiêm trọng hơn.

Ví dụ:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
~~~

Factory này tạo pool có bốn worker nhưng dùng queue không giới hạn. Nó giới hạn số luồng thực thi, **không giới hạn số tác vụ chờ**.

Nếu dịch vụ cần giới hạn backlog, hãy cấu hình `ThreadPoolExecutor` trực tiếp với queue có dung lượng cụ thể và rejection policy phù hợp.

### Tác vụ chờ lâu có thể đã hết hạn

Một tác vụ có deadline hai giây nhưng nằm trong queue mười giây rồi mới chạy có thể không còn giá trị. Queue lớn không làm hệ thống khỏe hơn nếu nó chỉ giữ công việc đã quá hạn.

Hãy xác định:

- Thời hạn tối đa một task được phép chờ.
- Có thể bỏ hoặc từ chối tác vụ hết hạn không.
- Producer có thể retry ở tầng khác không.
- Retry có tạo thêm tải khi hệ thống đang bão hòa không.

Không retry ngay lập tức trong vòng lặp không giới hạn khi nhận rejection; hành vi đó có thể biến backpressure thành một đợt gửi tải lớn hơn.

## 7. RejectedExecutionHandler: chính sách khi pool bão hòa

Khi executor không thể nhận tác vụ mới, `RejectedExecutionHandler` quyết định cách phản hồi. Bốn chính sách chuẩn thường gặp:

| Chính sách | Hành vi | Rủi ro/cách dùng |
|---|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` | Mặc định; caller nhận biết rõ việc không được nhận |
| `CallerRunsPolicy` | Chạy task trong thread gọi nếu executor chưa shutdown | Làm chậm producer, tạo backpressure; có thể ảnh hưởng thread phục vụ request |
| `DiscardPolicy` | Bỏ task bị từ chối | Mất việc im lặng; chỉ dùng nếu task có thể bỏ |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit task mới | Mất task cũ; chỉ dùng nếu chính sách ưu tiên task mới đã được chấp thuận |

### AbortPolicy: từ chối rõ ràng

Đây là lựa chọn mặc định của constructor thông thường:

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Caller có thể bắt ngoại lệ:

~~~java
try {
    pool.execute(task);
} catch (RejectedExecutionException e) {
    recordRejectedTask(task);
}
~~~

`recordRejectedTask` là logic nghiệp vụ: có thể ghi metric, trả lỗi cho caller, lưu vào hệ thống bền vững hoặc chuyển sang retry có kiểm soát. Không nên chỉ log rồi coi tác vụ đã được xử lý.

### CallerRunsPolicy: tạo backpressure tại producer

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

Khi bão hòa, thread gọi `execute` có thể tự chạy tác vụ. Vì producer phải dành thời gian thực hiện công việc, tốc độ gửi việc mới tự giảm.

Cơ chế này có thể hữu ích trong pipeline producer-consumer đơn giản, nhưng phải cân nhắc:

- Nếu producer là thread xử lý HTTP request, request đó sẽ bị giữ lâu hơn.
- Nếu producer đang giữ lock, task chạy trong caller có thể gọi lại code cần lock đó và gây deadlock.
- Nếu caller là event loop hoặc thread có nhiệm vụ duy nhất, chạy task nặng trong caller có thể làm nghẽn cả event loop.
- Khi executor đã shutdown, `CallerRunsPolicy` không chạy task; tác vụ bị bỏ theo hành vi của handler.

Không dùng CallerRunsPolicy như một giải pháp backpressure vô điều kiện. Nó chuyển tải công việc sang thread gửi, nên cần hiểu thread nào sẽ chịu chi phí đó.

### DiscardPolicy và DiscardOldestPolicy

Hai policy này có thể làm mất công việc. Chúng chỉ phù hợp khi:

- Tác vụ là cập nhật tạm thời có thể bị thay thế.
- Tác vụ cũ hết hạn và task mới có giá trị cao hơn.
- Hệ thống đã có metric và cơ chế quan sát việc bỏ task.
- Nghiệp vụ chấp nhận rõ ràng khả năng mất dữ liệu.

Với thanh toán, ghi nhận giao dịch, gửi thông báo bắt buộc hoặc cập nhật dữ liệu quan trọng, không được bỏ task mà không có cơ chế lưu bền vững và khôi phục.

## 8. Viết RejectedExecutionHandler theo nghiệp vụ

Có thể cung cấp handler riêng khi cần ghi nhận hoặc chuyển tác vụ sang một cơ chế xử lý khác:

~~~java
RejectedExecutionHandler handler =
    new RejectedExecutionHandler() {
        public void rejectedExecution(
                Runnable task,
                ThreadPoolExecutor executor) {

            if (executor.isShutdown()) {
                throw new RejectedExecutionException(
                    "Executor đã đóng"
                );
            }

            recordRejectedTask(task);
        }
    };
~~~

Ví dụ chỉ minh họa điểm mở rộng; `recordRejectedTask` phải được triển khai theo hệ thống thực tế. Handler không nên chặn vô hạn hoặc tự submit lại vào chính executor đang bão hòa.

Một handler tốt cần xác định:

1. Task có được retry không?
2. Retry ở đâu và có giới hạn số lần không?
3. Có deadline hoặc thời gian hết hạn không?
4. Có cần trả lỗi cho producer ngay không?
5. Task đã được ghi bền vững trước khi xác nhận nhận việc chưa?
6. Khi executor shutdown, task được xử lý như thế nào?

**Từ chối là một kết quả nghiệp vụ cần được quan sát**, không chỉ là chi tiết nội bộ của thread pool.

## 9. Backpressure: làm chậm nguồn gửi khi hệ thống không theo kịp

**Backpressure** là cách điều tiết nguồn phát công việc dựa trên khả năng tiếp nhận hoặc xử lý của tầng phía sau. Mục tiêu là tránh để backlog tăng vô hạn.

Các cách thường dùng:

- **Caller runs:** producer tự xử lý task khi pool đầy, nếu thread caller có thể làm việc đó an toàn.
- **Reject nhanh:** trả lỗi hoặc tín hiệu quá tải để upstream giảm tốc độ.
- **Giới hạn concurrency ở upstream:** chỉ cho phép một số request/tác vụ đồng thời đi vào.
- **Semaphore:** giới hạn số tác vụ đang chạy và chờ trong một vùng xử lý; producer phải acquire permit trước khi nhận việc và release khi hoàn tất.
- **Queue bền vững:** lưu công việc vào broker hoặc storage có giới hạn/chính sách retention khi cần tách tải khỏi tiến trình.
- **Điều tiết theo tốc độ:** giới hạn số tác vụ được phát trong một đơn vị thời gian nếu hệ thống đích có quota.

Không phải mọi backpressure đều nằm trong `ThreadPoolExecutor`. Queue có giới hạn và rejection policy là điểm kiểm soát tại pool; ứng dụng thường cần truyền tín hiệu quá tải ngược lên tầng tiếp nhận request.

### Ví dụ giới hạn số công việc đang chạy và chờ bằng Semaphore

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.ExecutorService;

final class BoundedSubmitter {
    private final ExecutorService executor;
    private final Semaphore permits;

    BoundedSubmitter(ExecutorService executor, int maxOutstanding) {
        this.executor = executor;
        this.permits = new Semaphore(maxOutstanding);
    }

    void submit(final Runnable task) throws InterruptedException {
        permits.acquire();

        try {
            executor.execute(new Runnable() {
                public void run() {
                    try {
                        task.run();
                    } finally {
                        permits.release();
                    }
                }
            });
        } catch (RuntimeException e) {
            permits.release();
            throw e;
        }
    }
}
~~~

Semaphore giới hạn tổng số tác vụ đã được nhận qua `BoundedSubmitter` nhưng chưa hoàn tất, gồm cả tác vụ đang chạy và đang chờ. Ví dụ giả định mọi task đã được bọc và việc submit có thể thất bại đồng bộ; permit phải được trả lại khi không thể chuyển giao task cho executor.

Lưu ý:

- `submit()` có thể chờ tại `acquire()`, do đó caller cần chọn timeout hoặc chính sách từ chối nếu không thể chờ vô hạn.
- Khi executor bị shutdown, `execute()` có thể ném `RejectedExecutionException`; catch `RuntimeException` trong ví dụ trả permit lại trước khi truyền lỗi.
- Nếu task tự ném exception, khối `finally` vẫn trả permit.
- Không gọi `permits.release()` hai lần cho cùng một lần acquire.
- Vòng đời của `BoundedSubmitter` và executor cần được quản lý nhất quán.

Với hệ thống lớn, có thể dùng queue bounded trực tiếp trong `ThreadPoolExecutor`; semaphore hữu ích khi muốn giới hạn số công việc outstanding xuyên qua nhiều bước hoặc nhiều executor.

## 10. Chọn kích thước pool theo loại công việc

Không có một con số worker phù hợp cho mọi tải. Cần xem xét bản chất tác vụ:

### CPU-bound

Tác vụ chủ yếu dùng CPU, ít chờ I/O. Tạo quá nhiều worker có thể làm tăng context switching và tranh chấp CPU mà throughput không tăng tương ứng.

Một điểm bắt đầu thường là số worker gần số CPU khả dụng, sau đó đo và điều chỉnh:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();
~~~

Không coi số này là giới hạn bắt buộc. Container, quota CPU, GC và các tác vụ khác trong tiến trình cũng ảnh hưởng tài nguyên thực tế.

### I/O-bound

Tác vụ thường chờ network, database hoặc file. Trong lúc một worker chờ I/O, CPU có thể xử lý tác vụ khác; do đó số worker có thể lớn hơn số CPU. Nhưng tăng worker quá mức có thể gây:

- Quá nhiều kết nối đồng thời đến database.
- Vượt connection pool hoặc quota của dịch vụ ngoài.
- Tăng memory stack và chi phí chuyển ngữ cảnh.
- Tạo áp lực lớn lên hệ thống downstream.

Hãy giới hạn concurrency theo năng lực của dependency, không chỉ theo CPU.

### Công thức ước lượng ban đầu

Một công thức kinh nghiệm thường dùng để hình dung mức worker:

\[
N_{\text{threads}} \approx N_{\text{cpu}} \times U_{\text{target}} \times \left(1 + \frac{W}{C}\right)
\]

Trong đó:

- `N_cpu`: số CPU khả dụng.
- `U_target`: mức sử dụng CPU mục tiêu, từ 0 đến 1.
- `W`: thời gian chờ trung bình của một tác vụ.
- `C`: thời gian CPU thực sự xử lý một tác vụ.

Đây chỉ là **ước lượng ban đầu**, không phải công thức bảo đảm throughput hay latency. Thời gian chờ có thể thay đổi theo tải; dependency có giới hạn riêng; tác vụ có phân phối thời gian xử lý khác nhau. Luôn đo dưới tải đại diện rồi điều chỉnh.

## 11. Chọn dung lượng queue theo độ trễ và bộ nhớ

Queue capacity không nên được chọn chỉ vì một con số tròn đẹp. Hãy đặt câu hỏi:

- Tác vụ được phép chờ tối đa bao lâu?
- Mỗi tác vụ giữ bao nhiêu dữ liệu?
- Worker xử lý trung bình bao lâu?
- Tốc độ task đến trong giờ cao điểm là bao nhiêu?
- Hệ thống downstream chịu được bao nhiêu request đồng thời?
- Khi queue đầy, có thể từ chối hoặc lưu việc ở nơi khác không?

### Little's Law để suy nghĩ về backlog

Trong một hệ thống ổn định, định luật Little biểu diễn:

\[
L = \lambda \times W
\]

Trong đó:

- `L` là số công việc trung bình đang nằm trong hệ thống.
- `λ` là tốc độ hoàn tất trung bình (công việc/giây).
- `W` là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống hoàn tất trung bình 40 tác vụ/giây và một tác vụ ở trong hệ thống trung bình 0,5 giây, số công việc trung bình trong hệ thống là khoảng 20.

Công thức này giúp liên hệ throughput, số việc đang tồn tại và thời gian chờ. Nó không cho phép suy ra một queue capacity tối ưu duy nhất khi hệ thống có burst, task duration biến động hoặc tải không ổn định.

### Ước lượng queue wait

Nếu có `N` worker và mỗi worker hoàn tất trung bình `μ` task/giây trong điều kiện tải đại diện, throughput tổng gần đúng khi pool luôn bận là `N × μ`. Queue chứa `Q` task có thể tạo ra thời gian chờ cỡ:

\[
W_{\text{queue}} \approx \frac{Q}{N \times \mu}
\]

Đây là phép ước lượng thô để kiểm tra mức backlog có phù hợp với deadline không. Nó không tính đầy đủ phân phối service time, tác vụ ưu tiên, worker không đồng đều, GC pause hoặc các dependency bị nghẽn.

**Queue lớn không làm tăng năng lực xử lý.** Khi worker đã bão hòa, queue lớn chủ yếu giữ thêm công việc và tăng thời gian chờ.

## 12. Đo lường tình trạng pool

`ThreadPoolExecutor` cung cấp một số số liệu hữu ích:

| Phương thức | Ý nghĩa | Cách diễn giải |
|---|---|---|
| `getPoolSize()` | Số worker hiện có | Ảnh chụp gần đúng tại thời điểm đọc |
| `getActiveCount()` | Ước lượng số worker đang thực thi task | Không phải metric chính xác tuyệt đối |
| `getCorePoolSize()` | Số worker lõi đã cấu hình | Tham số cấu hình |
| `getMaximumPoolSize()` | Giới hạn worker tối đa | Tham số cấu hình |
| `getLargestPoolSize()` | Số worker lớn nhất từng đạt | Hữu ích xem pool có từng scale lên |
| `getTaskCount()` | Ước lượng tổng task đã được lên lịch thực thi | Số liệu ước lượng |
| `getCompletedTaskCount()` | Ước lượng task đã hoàn tất | Dùng theo dõi xu hướng |
| `getQueue().size()` | Số task hiện đang chờ | Độ sâu queue tại thời điểm đọc |

Có thể ghi nhận metric định kỳ:

~~~java
int active = pool.getActiveCount();
int poolSize = pool.getPoolSize();
int queueSize = pool.getQueue().size();
long completed = pool.getCompletedTaskCount();

recordPoolMetrics(active, poolSize, queueSize, completed);
~~~

Các giá trị trên không phải snapshot nguyên tử của toàn pool; trạng thái có thể thay đổi ngay sau khi đọc. Dùng chúng để theo dõi xu hướng và cảnh báo, không dùng để xây dựng quyết định đúng-sai cần đồng bộ chặt chẽ.

### Metric nên theo dõi ngoài số lượng

Một hệ thống vận hành tốt nên theo dõi:

- Số task được submit và số task bị reject.
- Queue depth và thời gian task nằm trong queue.
- Thời gian thực thi task và phân vị latency.
- Số worker active so với maximum.
- Số lần timeout, cancellation và lỗi task.
- Bộ nhớ heap, GC pause và số kết nối downstream.
- Tỷ lệ retry và số lần retry trên mỗi task.

Nếu queue thường xuyên gần đầy, đó là dấu hiệu cần xem xét throughput, dependency, kích thước pool, giới hạn producer hoặc chính sách quá tải. Tăng queue chỉ nên là quyết định có bằng chứng về deadline và memory.

## 13. Ví dụ hoàn chỉnh: pool có giới hạn và từ chối rõ ràng

Ví dụ sau tạo pool với hai worker lõi, tối đa ba worker và queue chứa tối đa bốn tác vụ. Khi toàn bộ sức chứa đã dùng hết, `AbortPolicy` từ chối tác vụ và caller ghi nhận kết quả.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedThreadPoolDemo {

    public static void main(String[] args) {
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
            2,
            3,
            30L,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<Runnable>(4),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 1; i <= 20; i++) {
                final int taskId = i;

                try {
                    pool.execute(new Runnable() {
                        public void run() {
                            try {
                                System.out.println(
                                    "Start task " + taskId
                                );
                                Thread.sleep(200);
                                System.out.println(
                                    "Done task " + taskId
                                );
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                            }
                        }
                    });
                } catch (RejectedExecutionException e) {
                    System.out.println(
                        "Rejected task " + taskId
                    );
                }
            }
        } finally {
            pool.shutdown();

            try {
                if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                    pool.shutdownNow();

                    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                        System.err.println("Pool chưa kết thúc");
                    }
                }
            } catch (InterruptedException e) {
                pool.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
~~~

Do worker có thể hoàn thành trong lúc vòng lặp gửi việc chạy, số task bị từ chối và thứ tự log không cố định. Điều được bảo đảm bởi cấu hình là pool không nhận vô hạn backlog: số worker bị giới hạn ở ba, queue có tối đa bốn phần tử chờ, và khi không thể nhận thêm thì `AbortPolicy` ném `RejectedExecutionException`.

Trong ứng dụng thực tế, thay vì chỉ in log, hãy trả tín hiệu quá tải cho caller hoặc lưu task vào một cơ chế retry có giới hạn, deadline và idempotency phù hợp.

## 14. Tránh các cách dùng làm mất tác dụng của giới hạn

| Cách làm | Vấn đề | Hướng xử lý |
|---|---|---|
| Dùng fixed pool với queue mặc định không giới hạn | Worker có giới hạn nhưng backlog không có giới hạn hữu ích | Dùng `ThreadPoolExecutor` với bounded queue |
| Đặt `maximumPoolSize` rất lớn | Có thể tạo quá nhiều worker khi queue đầy | Đặt trần theo CPU, I/O và dependency |
| Tăng queue để hết rejection | Tăng thời gian chờ và memory, không tăng throughput | Xác định deadline và capacity dựa trên số liệu |
| Dùng `DiscardPolicy` cho tác vụ quan trọng | Mất việc mà caller có thể không biết | Dùng `AbortPolicy` hoặc lưu bền vững |
| Retry ngay lập tức khi bị reject | Tạo vòng lặp tải và làm pool càng bão hòa | Backoff, giới hạn retry, trả lỗi upstream |
| Chạy CallerRuns trên event loop | Làm nghẽn thread điều phối | Chọn policy phù hợp vai trò caller |
| Đo queue size một lần rồi kết luận | Metric có thể thay đổi ngay sau khi đọc | Theo dõi xu hướng và thời gian queue wait |
| Giữ payload lớn trong Runnable | Queue nhỏ vẫn có thể giữ nhiều byte | Giảm payload, tham chiếu ID hoặc lưu dữ liệu ngoài heap |
| Tạo nhiều pool không giới hạn | Tổng worker và queue vượt ngân sách tiến trình | Quản lý ngân sách concurrency toàn ứng dụng |

### Không sửa queue nội bộ để ép tác vụ theo ý muốn

`ThreadPoolExecutor.getQueue()` cho phép quan sát queue và một số thao tác quản trị được tài liệu API mô tả, nhưng việc tùy tiện thêm, xóa hoặc sắp xếp lại phần tử queue có thể phá vỡ giả định về trạng thái task và vòng đời Future. Hãy gửi tác vụ qua `execute`/`submit`, thay đổi cấu hình bằng API được hỗ trợ và dùng rejection handler cho chính sách nhận việc.

## 15. Các tình huống cần quyết định chính sách

### Tác vụ có thể bỏ

Ví dụ cập nhật trạng thái giao diện mới thay thế trạng thái cũ. Có thể chấp nhận bỏ một số cập nhật trung gian nếu hệ thống đảm bảo trạng thái mới nhất sẽ được gửi. Chính sách bỏ phải gắn với ngữ nghĩa dữ liệu, không áp dụng chung cho mọi task.

### Tác vụ không được mất

Ví dụ ghi nhận thanh toán hoặc phát lệnh nghiệp vụ. Khi pool đầy, cần từ chối rõ ràng để tầng gọi biết chưa được nhận, hoặc lưu task vào một hệ thống bền vững trước khi xác nhận. Retry cần idempotency để tránh xử lý trùng.

### Tác vụ hết hạn

Ví dụ làm mới cache hoặc truy vấn phục vụ một request đã timeout. Nếu task hết hạn trước khi worker chạy, tiếp tục xử lý có thể lãng phí tài nguyên. Nên mang deadline hoặc thời điểm hết hạn trong task và kiểm tra trước khi tạo side effect.

### Tác vụ phụ thuộc dịch vụ ngoài

Nếu database chỉ chịu được 20 truy vấn đồng thời, không nên tăng worker lên 100 chỉ vì máy chủ có nhiều CPU. Cần giới hạn concurrency theo dependency, có timeout, circuit breaking hoặc cơ chế điều tiết phù hợp ở tầng tích hợp.

## 16. Bài tập tự kiểm tra

### Bài 1 — Tính sức chứa

Pool có `corePoolSize = 2`, `maximumPoolSize = 5`, queue capacity bằng 10. Khi tất cả worker đều bận và queue đầy, pool có thể giữ thêm bao nhiêu tác vụ đang chạy hoặc chờ trước khi từ chối?

**Đáp án:** tối đa năm tác vụ đang chạy và mười tác vụ chờ, tổng cộng mười lăm tác vụ trong trạng thái bão hòa theo cấu hình này. Các worker phải thực sự đang bận để trạng thái đó tồn tại.

### Bài 2 — Vì sao maximumPoolSize không tăng ngay?

Pool có core bằng 4, max bằng 8 và dùng queue không giới hạn. Khi gửi thêm 100 task, tại sao pool có thể vẫn chỉ dùng bốn worker?

**Đáp án:** sau khi đạt core, executor ưu tiên đưa task vào queue. Queue không giới hạn vẫn nhận được, nên điều kiện tạo worker vượt core không xuất hiện. Vì vậy max bằng 8 không tự làm pool tăng lên tám worker.

### Bài 3 — Chọn queue

Một dịch vụ cần giới hạn rõ ràng số task chờ ở 200. Queue nào có thể biểu đạt yêu cầu trực tiếp?

**Đáp án:** `new ArrayBlockingQueue<Runnable>(200)` hoặc `new LinkedBlockingQueue<Runnable>(200)`. Không dùng constructor không tham số của `LinkedBlockingQueue` nếu cần capacity hữu hạn.

### Bài 4 — Khi nào SynchronousQueue hữu ích?

Pool dùng `SynchronousQueue` và không có worker rảnh. Điều gì xảy ra khi gửi task mới?

**Đáp án:** queue không lưu task để chờ. Executor có thể tạo worker mới nếu chưa đạt maximum; nếu đã đạt maximum hoặc không thể tạo worker, task bị từ chối theo handler.

### Bài 5 — Chọn rejection policy

Một API xử lý request không được phép âm thầm bỏ tác vụ. Chính sách nào là điểm bắt đầu dễ quan sát?

**Đáp án:** `AbortPolicy`, vì nó ném `RejectedExecutionException` để tầng gọi phản hồi quá tải. Hệ thống có thể bổ sung lưu bền vững hoặc retry có giới hạn tùy nghiệp vụ.

### Bài 6 — CallerRunsPolicy có thể gây vấn đề gì?

Một event-loop thread gọi `execute()` và khi pool đầy phải tự chạy task nặng. Hậu quả là gì?

**Đáp án:** event loop bị chặn bởi công việc nặng, làm chậm hoặc ngừng xử lý các sự kiện khác. Chỉ dùng CallerRunsPolicy nếu thread gửi có thể an toàn thực thi task và chấp nhận độ trễ đó.

### Bài 7 — Queue lớn có làm tăng throughput?

Pool đã dùng hết worker và dependency downstream đang bão hòa. Tăng queue từ 100 lên 10.000 có làm hệ thống xử lý nhanh hơn không?

**Đáp án:** không làm tăng năng lực xử lý của worker hay dependency. Nó chủ yếu giữ thêm backlog, tăng bộ nhớ và thời gian chờ. Chỉ tăng queue nếu có bằng chứng rằng burst ngắn cần được hấp thụ và deadline vẫn được đáp ứng.

### Bài 8 — Semaphore giới hạn điều gì?

Một wrapper dùng `Semaphore(50)` acquire trước khi submit và release khi task hoàn tất. Con số 50 giới hạn điều gì?

**Đáp án:** số task outstanding được gửi qua wrapper, gồm task đang chạy và task đang chờ, miễn là mọi đường submit đều đi qua wrapper và permit được trả đúng một lần. Nó không tự giới hạn những task được gửi trực tiếp vào executor khác.

## 17. Ghi nhớ khi áp dụng trong Java hiện đại

**Muốn giới hạn tài nguyên của thread pool, phải kiểm soát cả worker lẫn hàng đợi.** `corePoolSize` xác định ngưỡng worker lõi, `maximumPoolSize` đặt trần worker, queue quyết định lượng backlog được giữ và `RejectedExecutionHandler` xác định phản ứng khi pool bão hòa. `ArrayBlockingQueue` và `LinkedBlockingQueue(capacity)` cho giới hạn chờ rõ ràng; `SynchronousQueue` chuyển việc trực tiếp mà không lưu backlog.

Backpressure cần được thiết kế xuyên suốt từ producer đến dependency phía sau. Có thể từ chối nhanh, dùng CallerRunsPolicy khi thread caller phù hợp, giới hạn số tác vụ outstanding bằng semaphore hoặc chuyển công việc quan trọng sang lưu trữ bền vững. Hãy theo dõi queue depth, thời gian chờ, số task bị reject, worker active, latency và bộ nhớ; chọn kích thước pool/queue từ tải đo được và deadline. Một queue lớn không tạo thêm năng lực xử lý, còn một pool có giới hạn rõ ràng giúp hệ thống phản ứng có kiểm soát khi nhu cầu vượt khả năng.
