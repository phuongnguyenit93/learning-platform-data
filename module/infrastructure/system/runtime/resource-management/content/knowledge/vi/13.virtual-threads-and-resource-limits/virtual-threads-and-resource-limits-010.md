# Quan sát virtual thread bằng công cụ tương thích với JDK

## 1. Vì sao cần cách quan sát riêng cho virtual thread?

Virtual thread giúp ứng dụng Java tạo nhiều thread logic với chi phí thấp hơn platform thread. Một virtual thread thường không gắn cố định với một native thread của hệ điều hành trong suốt vòng đời. Khi chạy, nó được mount lên một platform thread gọi là carrier; khi thực hiện một số thao tác blocking được runtime hỗ trợ, nó có thể unmount để carrier chạy virtual thread khác.

Mô hình này làm thay đổi cách đọc thread dump và metric. Số platform thread không còn đại diện cho số tác vụ đồng thời. Một tiến trình có thể chỉ có vài chục carrier thread nhưng đang xử lý hàng chục nghìn virtual thread. Nếu chỉ dùng công cụ cũ để đếm thread hoặc xem trạng thái platform thread, người vận hành có thể bỏ sót phần lớn công việc đang chờ.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, virtual thread là cách tổ chức concurrency. Nó không tạo thêm CPU, connection database, socket, file descriptor hay memory budget. Quan sát đúng cần kết hợp công cụ nhận biết virtual thread với metric ứng dụng, executor, dependency và giới hạn tài nguyên.

## 2. Virtual thread, carrier và scheduler

Virtual thread là một đối tượng Thread do JVM quản lý. Khi được chạy, nó sử dụng một platform thread làm carrier. Scheduler phân phối virtual thread runnable lên các carrier có sẵn.

~~~mermaid
flowchart TD
    A[Request hoặc task mới] --> B[Tạo virtual thread]
    B --> C[Virtual thread scheduler]
    C --> D[Carrier platform thread]
    D --> E[Chạy code của task]
    E --> F{Gặp thao tác blocking có thể unmount?}
    F -->|Có| G[Virtual thread unmount và chờ]
    G --> C
    F -->|Không hoặc bị pin| H[Carrier tiếp tục bị chiếm]
    H --> I[Task tiếp tục hoặc hoàn tất]
    I --> C
~~~

Một số điểm quan trọng:

- Nhiều virtual thread có thể lần lượt chạy trên cùng một carrier.
- Virtual thread không sở hữu một native thread riêng trong toàn bộ vòng đời.
- Khi virtual thread unmount, carrier có thể chạy virtual thread khác.
- Khi virtual thread bị pin, carrier không thể được giải phóng theo cách thông thường trong khoảng thời gian pin.
- Số virtual thread có thể lớn hơn nhiều so với số carrier, nhưng heap, CPU, dependency và resource limit vẫn hữu hạn.

Trên HotSpot, scheduler virtual thread hiện được triển khai bằng cơ chế work-stealing dựa trên ForkJoinPool. Đây là chi tiết implementation có thể thay đổi theo JDK; không nên coi số carrier hoặc cách scheduler phân phối là một hợp đồng cố định cho mọi JVM.

## 3. Công cụ nào nhìn thấy virtual thread?

Không phải công cụ quản lý thread nào cũng có cùng phạm vi quan sát. Cần biết rõ công cụ đang đếm platform thread, virtual thread hay cả hai.

| Công cụ | Quan sát chính | Giới hạn cần nhớ |
|---|---|---|
| ThreadMXBean | Metric và thông tin về platform thread | Không phải inventory đầy đủ của virtual thread |
| Thread.getAllStackTraces() và công cụ dump truyền thống | Chủ yếu phục vụ quan sát platform thread | Không thay thế dump format mới dành cho virtual thread |
| jcmd Thread.dump_to_file | Dump thread format mới, có thể bao gồm virtual thread | File có thể rất lớn nếu có nhiều virtual thread |
| Java Flight Recorder (JFR) | Event về virtual thread, pinning, CPU, blocking và runtime | Cần chọn event/settings phù hợp; recording có overhead |
| Application metrics | In-flight request, task, semaphore wait và dependency pool | Phải được instrument trong ứng dụng |
| Executor/pool metrics | Worker, queue, active task và rejection của executor | Executor virtual-thread-per-task không phải fixed worker pool |

### 3.1. ThreadMXBean không phải bộ đếm virtual thread

Có thể dùng ThreadMXBean để quan sát platform thread của JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.printf(
    "platform-current=%d platform-peak=%d started=%d%n",
    bean.getThreadCount(),
    bean.getPeakThreadCount(),
    bean.getTotalStartedThreadCount());
~~~

Các giá trị trên hữu ích để theo dõi carrier và các platform thread khác, nhưng không thể dùng để kết luận tổng số virtual thread đang tồn tại. Nếu ứng dụng chuyển từ platform thread sang virtual thread, metric ThreadMXBean có thể không tăng tương ứng với số request đồng thời.

Có thể kiểm tra thread hiện tại bằng API của Thread:

~~~java
if (Thread.currentThread().isVirtual()) {
    // Đang chạy trên virtual thread.
} else {
    // Đang chạy trên platform thread.
}
~~~

Đây là cách phân loại thread tại điểm thực thi, không phải cách đếm toàn bộ virtual thread của tiến trình.

## 4. Thread dump tương thích với virtual thread

Từ JDK 21, có lệnh jcmd tạo thread dump theo định dạng mới để hỗ trợ virtual thread:

~~~text
jcmd <pid> Thread.dump_to_file -format=json /tmp/virtual-threads.json
~~~

Có thể dùng định dạng plain nếu cần đọc trực tiếp:

~~~text
jcmd <pid> Thread.dump_to_file -format=plain /tmp/virtual-threads.txt
~~~

Dump format mới được thiết kế để quan sát virtual thread ở quy mô lớn. Nó hữu ích khi cần biết virtual thread nào đang chạy, chờ hoặc có stack trace liên quan. Traditional thread dump như một số cách dùng jstack hoặc Thread.print không phải inventory đầy đủ cho virtual thread; hãy chọn lệnh theo JDK đang chạy.

### 4.1. Khi nào nên chụp thread dump?

Chụp dump khi có triệu chứng cần điều tra, chẳng hạn:

- Request pending tăng nhưng throughput không tăng.
- Nhiều virtual thread chờ cùng một dependency.
- Carrier thread bị pin hoặc không có carrier runnable.
- Latency tăng trong khi CPU usage thấp.
- Có dấu hiệu deadlock, lock contention hoặc task không hoàn tất.
- Số virtual thread in-flight tăng liên tục và không giảm sau khi tải hạ.

Một dump có thể chứa rất nhiều thread và stack trace. Nếu tiến trình có hàng trăm nghìn hoặc hàng triệu virtual thread, file dump có thể lớn và tốn I/O/CPU để tạo, lưu và phân tích. Không chụp liên tục theo chu kỳ ngắn trong production nếu chưa đánh giá overhead và dung lượng đĩa.

### 4.2. Cách đọc dump

Khi đọc dump, nhóm các virtual thread theo:

- Stack trace và điểm chờ chung.
- Loại tác vụ hoặc prefix tên thread.
- Trạng thái đang chạy, parked hoặc chờ I/O.
- Thời gian chờ nếu công cụ hoặc trace cung cấp.
- Dependency mà stack đang gọi, ví dụ JDBC, HTTP client hoặc file I/O.

Tìm các mẫu lặp lại. Nếu hàng nghìn virtual thread cùng chờ lấy connection, vấn đề có thể nằm ở pool database chứ không phải scheduler. Nếu nhiều thread dừng tại cùng một monitor hoặc native call, kiểm tra lock contention và pinning. Nếu thread chờ queue của ứng dụng, xem tốc độ producer/consumer và admission policy.

Không suy ra nguyên nhân chỉ từ một stack frame. Kết hợp dump với timestamp, request trace, queue depth và metric của dependency trong cùng khoảng thời gian.

## 5. Dùng Java Flight Recorder để quan sát virtual thread

JFR có các event dành cho virtual thread và các event runtime khác. Những event thường hữu ích gồm:

| Event | Thông tin quan sát |
|---|---|
| jdk.VirtualThreadStart | Virtual thread bắt đầu |
| jdk.VirtualThreadEnd | Virtual thread kết thúc |
| jdk.VirtualThreadPinned | Virtual thread bị pin trong lúc chạy trên carrier |
| jdk.VirtualThreadSubmitFailed | Một số tình huống scheduler không thể submit virtual thread |
| jdk.ThreadPark | Thread bị park/chờ theo cơ chế tương ứng |
| jdk.JavaMonitorEnter | Chờ monitor/lock trong các tình huống được ghi nhận |
| jdk.ExecutionSample | Mẫu stack khi thread đang thực thi |

Tên event và khả năng có thể khác theo JDK/vendor. Kiểm tra event metadata và cấu hình recording trên runtime đang dùng. Start/end event có thể tạo lượng dữ liệu lớn ở workload có tần suất tạo virtual thread cao; chỉ bật ở mức cần thiết và trong khoảng thời gian phù hợp.

### 5.1. Bắt đầu recording

Có thể bắt đầu một recording ngắn bằng jcmd:

~~~text
jcmd <pid> JFR.start name=virtual-thread-observation settings=profile duration=60s filename=/tmp/virtual-thread-observation.jfr
~~~

Sau khi recording kết thúc, xem các event liên quan:

~~~text
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned /tmp/virtual-thread-observation.jfr
~~~

Nếu cần recording liên tục, có thể start recording rồi dump/stop theo quy trình vận hành. Cấu hình profile có thể thu thập nhiều event hơn mức cần cho một câu hỏi cụ thể; hãy kiểm tra settings và giới hạn dung lượng recording.

### 5.2. Quan sát pinning

Event jdk.VirtualThreadPinned giúp phát hiện virtual thread không thể unmount khỏi carrier trong một đoạn thực thi. Event thường có duration và stack trace để tìm vị trí code liên quan.

Trong JDK 21–23, một số thao tác blocking trong synchronized method/block có thể pin virtual thread trên carrier. Từ JDK 24, thay đổi theo JEP 491 loại bỏ việc pin do synchronized monitor trong phần lớn trường hợp. Tuy vậy, gọi native method hoặc foreign function có thể vẫn pin trong một số tình huống. Luôn kiểm tra JDK version và stack trace thực tế trước khi kết luận.

Không phải mọi virtual thread bị block đều là pinning. Blocking I/O được runtime hỗ trợ thường cho phép unmount; một virtual thread đang chờ không nhất thiết giữ carrier. Cần phân biệt chờ bình thường, monitor contention và pinning.

## 6. Phân biệt virtual thread đang chờ với carrier bị bão hòa

Một lợi ích của virtual thread là có thể giữ nhiều tác vụ đang chờ I/O mà không cần một platform thread riêng cho mỗi tác vụ. Nhưng nếu carrier bị pin hoặc toàn bộ carrier đang chạy CPU-bound code, khả năng tiến triển của virtual thread runnable có thể giảm.

Một số dấu hiệu cần so sánh:

| Quan sát | Có thể chỉ ra | Metric cần đối chiếu |
|---|---|---|
| Nhiều virtual thread parked chờ socket | I/O hoặc downstream chậm | Socket latency, request latency, active connection |
| Nhiều virtual thread chờ semaphore | Resource limit đang được áp dụng | Permit available, acquire wait, timeout |
| Carrier bận lâu và pinned event tăng | Pinning hoặc native blocking | JFR VirtualThreadPinned và stack trace |
| CPU gần quota, carrier runnable nhiều | CPU-bound workload hoặc scheduler contention | CPU usage, throttling, execution sample |
| Virtual thread count tăng liên tục | Admission không giới hạn hoặc tác vụ không hoàn tất | In-flight tasks, task age, queue/backlog |
| DB pending tăng, carrier vẫn còn | Database pool là bottleneck | Active/idle/pending connection, acquire latency |

Không tăng scheduler parallelism ngay khi thấy request chậm. Trước tiên xác định carrier có bị pin, CPU có bão hòa, dependency có giới hạn hay task đang chờ resource permit. Tăng carrier chỉ hữu ích trong một số trường hợp và có thể làm CPU contention tăng.

## 7. Quan sát bằng application metrics

Công cụ JVM cung cấp góc nhìn runtime, nhưng ứng dụng biết chính xác task nào đang làm việc gì. Nên instrument các chỉ số theo service/component và loại công việc, không theo từng thread ID.

Metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| virtual_tasks_started_total | Tổng tác vụ/virtual thread đã bắt đầu |
| virtual_tasks_completed_total | Tổng tác vụ hoàn tất |
| virtual_tasks_in_flight | Số tác vụ đang tồn tại trong phạm vi nghiệp vụ |
| virtual_task_duration | Thời gian thực hiện task |
| virtual_task_age | Tuổi của tác vụ đang tồn tại |
| resource_acquire_wait | Thời gian chờ lấy connection/permit/socket |
| resource_in_use | Số tài nguyên đang được sử dụng |
| resource_rejections_total | Số yêu cầu bị từ chối do đạt giới hạn |
| request_timeout_total | Số request timeout |
| downstream_latency | Latency của database, HTTP hoặc storage |

Không nhất thiết phải đếm trực tiếp mọi virtual thread trong JVM. Có thể đếm task khi submit và giảm counter trong finally khi task kết thúc. Cách này phản ánh công việc nghiệp vụ đang tồn tại và dễ gắn với owner hơn.

### 7.1. Tránh metric cardinality cao

Không dùng thread name, thread ID, request ID hoặc user ID làm label metric. Virtual thread có thể được tạo với số lượng rất lớn; một time series cho mỗi thread sẽ làm hệ thống monitoring tốn memory và CPU.

Dùng label bounded như service, component, operation hoặc dependency. Nếu cần điều tra một request cụ thể, dùng trace/log có sampling hoặc correlation ID thay vì metric label.

### 7.2. Ghi nhận lỗi task

Virtual thread-per-task executor thường trả về Future khi submit. Exception của task có thể được giữ trong Future và không xuất hiện như uncaught exception của carrier. Caller cần đọc Future hoặc dùng wrapper ghi nhận lỗi ở ranh giới task.

Ví dụ wrapper metric và exception:

~~~java
Runnable observed(Runnable task, TaskMetrics metrics) {
    return () -> {
        metrics.started();
        long start = System.nanoTime();
        try {
            task.run();
            metrics.completed();
        } catch (RuntimeException | Error failure) {
            metrics.failed(failure);
            throw failure;
        } finally {
            metrics.duration(System.nanoTime() - start);
            metrics.finished();
        }
    };
}
~~~

TaskMetrics là abstraction do ứng dụng cung cấp. Nếu dùng wrapper cho nhiều loại task, cần tránh ghi label không giới hạn và bảo đảm metric finished luôn được cập nhật dù task thành công, thất bại hay bị interrupt.

## 8. Virtual thread không thay thế giới hạn tài nguyên

Virtual thread giảm chi phí tổ chức concurrency cho nhiều tác vụ blocking, nhưng không làm tăng khả năng phục vụ của dependency. Ví dụ, ứng dụng có thể tạo hàng chục nghìn virtual thread nhưng database chỉ cho phép một số lượng connection nhỏ.

Nếu mọi virtual thread cùng gọi database, chúng có thể dồn vào hàng chờ lấy connection, giữ request context và payload trên heap, tăng latency và memory pressure. Giải pháp là đặt giới hạn tại resource boundary.

### 8.1. Dùng Semaphore để giới hạn concurrency downstream

Ví dụ giới hạn tối đa 32 thao tác đồng thời tới database:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DatabaseGate {
    private final Semaphore permits = new Semaphore(32);

    String query() throws InterruptedException {
        boolean acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new IllegalStateException("Database capacity exhausted");
        }

        try {
            return executeQuery();
        } finally {
            permits.release();
        }
    }

    private String executeQuery() {
        // Gọi database qua client/connection pool.
        return "result";
    }
}
~~~

Semaphore giới hạn số tác vụ đồng thời đi vào vùng truy cập database. Thời gian chờ permit có giới hạn; nếu hết thời gian, ứng dụng có thể trả lỗi quá tải hoặc áp dụng chính sách retry có kiểm soát.

Trong code production, số permit phải được đồng bộ với connection pool, giới hạn database và các thành phần khác dùng chung pool. Nếu pool chỉ có 20 connection dành cho service này, đặt 32 permit có thể vẫn tạo queue phía connection pool. Cần xác định một điểm admission rõ ràng và đo acquire wait.

### 8.2. Các giới hạn vẫn cần thiết

Ngay cả khi dùng virtual thread, vẫn cần kiểm soát:

- Connection pool size và thời gian giữ connection.
- Socket/file descriptor và số kết nối đồng thời.
- Rate limit của API bên ngoài.
- Queue/backlog và số request in-flight.
- Heap dùng cho task context, payload và object đang chờ.
- CPU concurrency cho tác vụ tính toán.
- Timeout, cancellation và deadline tổng của request.

Không tạo một virtual thread cho mỗi item của một backlog không giới hạn. Có thể dùng bounded queue, admission control, semaphore hoặc giới hạn batch để ngăn task tích tụ.

## 9. CPU-bound workload và virtual thread

Virtual thread không làm tăng số core. Một tác vụ tính toán CPU-bound khi chạy vẫn cần CPU time; nếu tạo rất nhiều virtual thread CPU-bound, chúng sẽ cạnh tranh trên số carrier/core hữu hạn.

Với CPU-bound workload:

- Giới hạn số tác vụ runnable theo CPU capacity.
- Dùng executor có parallelism phù hợp hoặc một cơ chế admission rõ ràng.
- Đo throughput, CPU time/op, context switching và throttling.
- Không giả định thêm virtual thread sẽ tăng throughput.

Với I/O-bound workload, virtual thread có thể giúp giữ nhiều tác vụ chờ đồng thời mà không cần tăng platform thread tương ứng. Nhưng cần đo latency dependency, số socket/connection, heap của tác vụ chờ và resource acquire wait.

## 10. Context, ThreadLocal và observability

Virtual thread có ThreadLocal riêng như các thread khác. Tuy nhiên, tạo một virtual thread cho mỗi task có thể làm số bản sao context tăng theo số task đang tồn tại.

Cần xem xét:

- Chỉ lưu context tối thiểu cần thiết.
- Không giữ payload lớn trong ThreadLocal lâu hơn request.
- Dọn ThreadLocal nếu code có thể tái sử dụng thread hoặc chạy qua wrapper/context scope.
- Không dùng InheritableThreadLocal để truyền dữ liệu lớn một cách vô thức.
- Dùng tracing context propagation theo task boundary.
- Tránh gắn request-specific data vào thread name hoặc metric label.

Một virtual thread đang chờ I/O vẫn có thể giữ local variable, stack frame, request context và payload trên heap. Vì vậy, số virtual thread lớn có thể làm heap tăng dù platform thread count gần như không đổi.

## 11. JDK version và công cụ tương thích

Các tính năng virtual thread và công cụ quan sát thay đổi theo JDK. Cần ghi rõ vendor/version trong báo cáo chẩn đoán.

| JDK | Khả năng cần chú ý |
|---|---|
| JDK 19–20 | Virtual thread ở giai đoạn preview; không dùng làm giả định cho API production hiện đại nếu chưa kiểm tra flags |
| JDK 21–23 | Virtual thread được chuẩn hóa; có dump format mới và JFR virtual-thread events; một số synchronized/native blocking có thể pin carrier |
| JDK 24 trở lên | JEP 491 thay đổi xử lý synchronized để tránh pin do monitor; native/foreign calls vẫn cần được xem xét |
| JDK mới hơn | Kiểm tra release notes và event metadata vì công cụ, event và hành vi runtime có thể tiếp tục thay đổi |

Không suy ra mọi JDK 21+ có cùng khả năng quan sát. JFR event, lệnh jcmd, định dạng dump và semantics của pinning cần đối chiếu đúng phiên bản đang chạy.

## 12. Ví dụ điều tra: request chậm nhưng platform thread count thấp

Một dịch vụ chuyển sang virtual thread-per-task executor. Sau deploy, ThreadMXBean vẫn báo khoảng 40 platform thread, nhưng request in-flight tăng lên 15.000 và p99 latency tăng từ 300 ms lên 2 giây.

Không thể kết luận hệ thống chỉ có 40 tác vụ. ThreadMXBean chủ yếu cho biết platform thread. Quy trình điều tra:

1. Thu thập application metric cho virtual task in-flight, completed, age và timeout.
2. Chụp dump bằng jcmd Thread.dump_to_file ở định dạng JSON trên JDK hỗ trợ.
3. Dùng JFR quan sát VirtualThreadPinned, thread park, execution sample và CPU.
4. Kiểm tra active/pending/idle của connection pool và thời gian acquire connection.
5. Kiểm tra semaphore permit, queue depth và resource rejection.
6. Đối chiếu request trace để biết thời gian nằm ở database, HTTP dependency, lock hay CPU.
7. Kiểm tra container CPU throttling và memory working set.
8. Sửa admission/concurrency limit tại dependency đang bão hòa, rồi chạy lại tải đại diện.

Giả sử dump cho thấy phần lớn virtual thread đang chờ lấy database connection và pool chỉ có 30 connection. Khi đó, tăng carrier hoặc tạo thêm virtual thread không tăng throughput database. Cần giới hạn số tác vụ đi vào database, giảm connection hold time hoặc tối ưu query; các request còn lại phải được chờ có giới hạn hoặc từ chối sớm.

## 13. Những sai lầm thường gặp

- **Dùng ThreadMXBean để đếm toàn bộ virtual thread:** metric này không phải inventory đầy đủ của virtual thread.
- **Chỉ dùng jstack/Thread.print truyền thống:** có thể bỏ qua phần lớn virtual thread; dùng dump format mới tương thích JDK.
- **Coi mọi virtual thread đang chờ là carrier bị kẹt:** blocking có thể unmount và nhường carrier.
- **Coi mọi blocking operation đều unmount:** native/foreign calls và một số trường hợp pinning cần được điều tra.
- **Cho rằng synchronized luôn pin trên mọi JDK:** hành vi thay đổi từ JDK 24 theo JEP 491.
- **Tăng scheduler parallelism ngay khi latency tăng:** có thể làm CPU contention nặng hơn mà không sửa bottleneck.
- **Tạo virtual thread không giới hạn:** heap, request context, connection và downstream vẫn có giới hạn.
- **Dùng metric label theo thread ID:** tạo cardinality rất lớn.
- **Không đo task age và in-flight count:** khó nhận ra tác vụ đang tích tụ.
- **Bỏ qua Future exception:** lỗi task có thể được lưu trong Future thay vì đi qua uncaught handler của carrier.
- **Dùng virtual thread thay cho semaphore/connection pool limit:** dependency vẫn có năng lực hữu hạn.
- **Chỉ nhìn carrier count:** không thấy số task logic đang tồn tại và chờ.

## 14. Checklist quan sát virtual thread

- [ ] Ghi rõ JDK vendor và version khi chẩn đoán.
- [ ] Dùng jcmd Thread.dump_to_file ở format JSON/plain trên JDK hỗ trợ.
- [ ] Không xem ThreadMXBean là bộ đếm toàn bộ virtual thread.
- [ ] Dùng JFR để kiểm tra start/end, pinned và các event runtime phù hợp.
- [ ] Kiểm tra cấu hình event và overhead trước khi ghi dài hạn.
- [ ] Đối chiếu virtual task in-flight, task age và completed rate.
- [ ] Theo dõi carrier/platform thread, CPU và throttling.
- [ ] Theo dõi connection pool, semaphore, socket, file descriptor và queue.
- [ ] Kiểm tra pinning theo JDK version và stack trace thực tế.
- [ ] Không dùng per-thread ID/name làm metric label.
- [ ] Giới hạn tài nguyên downstream và admission ngay cả khi dùng virtual thread.
- [ ] Kiểm tra heap/context khi có số lượng virtual thread lớn.
- [ ] Dùng dump/JFR có chọn lọc để tránh tạo file quá lớn hoặc overhead không cần thiết.

## 15. Nguyên tắc áp dụng

- Virtual thread là thread logic do JVM quản lý; carrier platform thread thực thi nó trong từng khoảng thời gian.
- Số platform thread không phản ánh số virtual thread hoặc số request đang tồn tại.
- Dùng thread dump format mới và JFR event tương thích với JDK để điều tra virtual thread.
- ThreadMXBean vẫn hữu ích cho platform thread nhưng không thay thế application metrics.
- Phân biệt blocking có thể unmount với pinning và CPU-bound execution.
- Diễn giải pinning theo JDK version; JDK 24 thay đổi hành vi synchronized theo JEP 491.
- Quan sát task in-flight, age, queue, semaphore wait, dependency latency và resource pool.
- Virtual thread không tăng CPU, connection, socket, file descriptor hoặc memory budget.
- Dùng admission control, semaphore, timeout và bounded backlog để bảo vệ dependency.
- Ghi rõ JDK, workload và công cụ trong báo cáo để kết quả có thể lặp lại.

Quan sát virtual thread cần kết hợp công cụ JVM mới với metric ở tầng ứng dụng và dependency. Khi phân biệt đúng virtual thread, carrier, pinning và resource wait, người vận hành có thể tìm được điểm nghẽn thật sự và tận dụng concurrency mà không vượt ngân sách CPU, heap, connection hoặc tài nguyên hệ điều hành.
