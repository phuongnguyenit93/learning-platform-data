# Phân bổ ngân sách giữa các thành phần trong cùng tiến trình

Một tiến trình ứng dụng thường chứa nhiều thành phần cùng sử dụng một tập tài nguyên runtime: API xử lý request, consumer đọc message, scheduler chạy tác vụ định kỳ, cache, bộ chuyển đổi dữ liệu, client gọi dịch vụ ngoài và các thành phần quan sát hệ thống. Khi tất cả hoạt động trong cùng JVM, chúng chia sẻ CPU quota, heap, vùng nhớ native, garbage collector, thread của tiến trình, file descriptor và nhiều pool kết nối. Một thành phần tăng tải có thể làm thành phần khác chậm đi hoặc khiến toàn bộ tiến trình chạm giới hạn container.

**Phân bổ ngân sách tài nguyên** là việc xác định phần tài nguyên mà mỗi thành phần được phép sử dụng, phần cần dự trữ cho hoạt động chung và cách ứng dụng phản ứng khi một thành phần tiến gần giới hạn. Ngân sách giúp bảo vệ luồng công việc quan trọng, kiểm soát tác vụ nền, hạn chế hiệu ứng dây chuyền và giữ tổng mức tiêu thụ của tiến trình trong khả năng của JVM/container.

Bài học thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: quản lý vòng đời CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; đặt timeout và giới hạn tải; theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Trọng tâm ở đây là cách chia sẻ các tài nguyên đó giữa các thành phần chạy trong cùng tiến trình.

## 1. Ngân sách tài nguyên có những ý nghĩa gì?

Một ngân sách tốt cần phân biệt bốn khái niệm:

- **Mức mục tiêu (target):** lượng tài nguyên một thành phần nên dùng trong điều kiện vận hành bình thường.
- **Giới hạn (limit):** mức tối đa mà thành phần được phép chiếm hoặc tạo thêm, thường được thực thi bằng queue có giới hạn, semaphore, executor hoặc connection pool.
- **Phần dự trữ (reserve):** tài nguyên dành cho GC, framework, telemetry, xử lý lỗi, burst ngắn và các hoạt động chung của tiến trình.
- **Ngưỡng cảnh báo (alert threshold):** mức sử dụng cần điều tra hoặc giảm tải trước khi chạm giới hạn cứng.

Không phải mọi tài nguyên đều có thể chia thành các quota cứng theo thành phần. CPU có thể được điều tiết tương đối tốt bằng giới hạn concurrency và scheduler; số connection có thể chia bằng pool hoặc semaphore; queue và cache có thể đặt dung lượng tối đa. Ngược lại, heap trong một JVM là vùng nhớ dùng chung. JVM không cung cấp quota heap cứng cho từng package, class hoặc service object. Vì vậy, ngân sách heap theo thành phần thường được thực thi gián tiếp thông qua giới hạn số công việc đồng thời, kích thước payload, cache và queue.

Ngân sách cần được đặt ở cả hai cấp:

1. **Cấp tiến trình/container:** tổng CPU, memory, số thread, file descriptor và các giới hạn hệ điều hành.
2. **Cấp thành phần:** mức tiêu thụ mục tiêu, concurrency, queue, cache, pool và quy tắc từ chối hoặc giảm tải.

Tổng ngân sách thành phần phải nằm trong ngân sách tiến trình, đồng thời để lại phần dự trữ cho tài nguyên không thể gán riêng. Nếu chỉ đặt giới hạn ở cấp thành phần mà không theo dõi tổng tiến trình, nhiều thành phần có thể cùng nằm trong giới hạn riêng nhưng tổng cộng vẫn làm container quá tải.

## 2. Lập danh mục thành phần và tài nguyên

Trước khi chia ngân sách, cần liệt kê các thành phần thực sự chạy trong tiến trình và xác định chúng sử dụng tài nguyên nào.

| Thành phần | Hoạt động điển hình | Tài nguyên thường tiêu thụ |
|---|---|---|
| API/request handler | Xử lý request đồng bộ, xác thực, chuyển đổi dữ liệu | CPU, heap, thread, connection, socket, buffer |
| Message consumer | Đọc message, xử lý và xác nhận kết quả | CPU, heap, worker thread, queue, connection |
| Scheduler | Chạy tác vụ định kỳ, tổng hợp hoặc làm mới dữ liệu | CPU, heap, thread, file và connection |
| Cache | Giữ dữ liệu để phục vụ truy vấn nhanh | Heap hoặc off-heap, buffer, CPU cho cập nhật |
| Client tích hợp | Gọi database, HTTP service, object storage | Connection, socket, buffer, thread chờ, CPU |
| Telemetry/logging | Thu thập metric, trace, log và xuất dữ liệu | CPU, heap, queue, socket, file descriptor |
| Runtime/framework | GC, JIT, class loading, thread nội bộ | CPU, heap, native memory, thread và file |

Một thành phần có thể dùng nhiều pool chung. Ví dụ API và consumer cùng dùng HTTP client hoặc database pool. Khi đó, cần ghi nhận cả người sử dụng lẫn pool sở hữu tài nguyên. Nếu tính toàn bộ connection của pool cho API và lại tính toàn bộ cho consumer, báo cáo sẽ đếm trùng.

Nên vẽ sơ đồ phụ thuộc đơn giản, thể hiện luồng công việc đi qua các executor, queue, cache và pool. Sơ đồ giúp xác định vị trí cần đặt giới hạn: tại đầu vào, trước khi đưa việc vào queue, trước khi lấy connection hay ngay tại thao tác sử dụng buffer.

## 3. Xác định giới hạn tổng của tiến trình

Ngân sách thành phần bắt đầu từ giới hạn mà tiến trình thực sự có thể sử dụng. Cần đọc cả cấu hình JVM lẫn giới hạn container và hệ điều hành.

### 3.1. CPU

CPU quota của container hoặc giới hạn CPU của môi trường triển khai là trần tổng. Mức CPU mục tiêu cần thấp hơn trần để còn chỗ cho burst, GC, JIT, telemetry và các hoạt động nội bộ. Nếu container có quota tương đương 2 core, không nên mặc định mọi thành phần đều có thể dùng 2 core cùng lúc.

Có thể biểu diễn ngân sách CPU bằng core-second trên mỗi giây, tương đương số core trung bình:

\[
\text{CPU demand} =
\text{work rate} \times \text{CPU seconds per work}
\]

Ví dụ, API nhận 100 request/s và mỗi request dùng trung bình 6 ms CPU:

\[
100 \times 0.006 = 0.6\ \text{CPU core}
\]

Nếu consumer xử lý 40 message/s, mỗi message dùng 5 ms CPU, nhu cầu của consumer là 0.2 core. Đây là nhu cầu trung bình theo workload; tải đỉnh, phân bố chi phí và thời gian GC vẫn phải được tính thêm.

### 3.2. Bộ nhớ

Memory limit của container bao gồm nhiều vùng hơn Java heap: heap, metaspace, code cache, thread stack, direct buffer, native allocation, thư viện native, bộ nhớ agent và phần overhead do hệ điều hành tính cho container. Vì vậy, không đặt heap max bằng toàn bộ memory limit.

Một cách lập ngân sách là:

\[
\text{Container memory} =
\text{heap} + \text{non-heap/native} + \text{headroom}
\]

Trong đó, phần non-heap/native cần được đo hoặc ước lượng từ cấu hình thread, direct buffer, metaspace và hoạt động thư viện. Headroom hấp thụ biến động và tránh để tiến trình chạm memory limit khi RSS tăng nhanh.

Giá trị Xmx chỉ là giới hạn heap tối đa của JVM; nó không phải ngân sách riêng cho một thành phần, cũng không đồng nghĩa heap luôn được cấp phát vật lý đến mức đó. Theo dõi đồng thời heap used/committed, live heap sau GC, direct buffer, native memory và RSS/container working set.

### 3.3. Thread, file descriptor và connection

Số thread bị giới hạn bởi tài nguyên hệ điều hành, kích thước stack và bộ nhớ native. Mỗi thread nền tảng có thể tiêu thụ stack memory đáng kể. Cần tính cả thread của framework, GC, JIT, telemetry, client và thư viện ngoài; đừng chỉ cộng số worker do ứng dụng tự tạo.

File descriptor và socket chịu giới hạn của tiến trình hoặc container. Connection pool thường có giới hạn riêng, nhưng nhiều pool cộng lại vẫn có thể vượt khả năng database, dịch vụ đích hoặc giới hạn file descriptor. Cần lập danh mục tổng số connection tối đa của mọi pool.

## 4. Chia ngân sách theo thành phần

Có thể dùng bảng ngân sách làm hợp đồng vận hành giữa các nhóm sở hữu thành phần. Mỗi hàng nên có mức mục tiêu, giới hạn, phần dự trữ và cách điều tiết.

| Thành phần | CPU mục tiêu | Concurrency/queue | Bộ nhớ cần kiểm soát | Tài nguyên dùng chung |
|---|---|---|---|---|
| API | Đủ cho tải request dự kiến và burst ngắn | Giới hạn request đang xử lý; queue ngắn hoặc không queue | Payload đang xử lý, response buffer, cache cục bộ | Database/HTTP pool có giới hạn |
| Consumer | Phần CPU còn lại sau khi bảo vệ API | Số worker và số message chờ có giới hạn | Message đang xử lý và payload trong queue | Pool riêng hoặc quota trên pool chung |
| Scheduler | Ngân sách nhỏ, tránh chạy trùng giờ cao điểm | Giới hạn số job đồng thời; không xếp vô hạn lần chạy | Dữ liệu batch và kết quả trung gian | Pool có timeout và giới hạn |
| Cache | CPU dành cho cập nhật/eviction | Giới hạn tốc độ refresh và số thao tác đồng thời | Maximum weight/size, TTL và chính sách eviction | Không giữ connection lâu trong lúc cập nhật |
| Telemetry | Ngân sách nhỏ, có thể giảm sampling | Queue xuất dữ liệu có giới hạn và chính sách drop | Buffer log/trace/metric giới hạn | Socket/file có vòng đời rõ ràng |

Không cần chia đều. Thành phần phục vụ request tương tác thường cần ưu tiên độ trễ và khả năng phản hồi. Consumer có thể giảm tốc khi backlog tăng hoặc khi API cần CPU. Tác vụ định kỳ ít quan trọng có thể hoãn, bỏ qua một chu kỳ hoặc chạy ở mức concurrency thấp.

Phân bổ cần tính theo tải đồng thời. Một scheduler chạy batch lớn đúng giờ cao điểm có thể chiếm CPU và heap dù tổng mức sử dụng trung bình trong ngày thấp. Hãy xem xét thời điểm các thành phần hoạt động cùng nhau, không chỉ xem từng thành phần riêng rẽ.

## 5. Phân bổ ngân sách CPU

CPU là tài nguyên cạnh tranh trực tiếp giữa các thread. Nếu consumer tạo quá nhiều worker, các thread có thể tranh CPU với request handler, làm tăng context switching và khiến latency tăng. Tăng số thread không làm tăng năng lực CPU khi quota đã bão hòa.

### 5.1. Ước lượng nhu cầu

Với mỗi thành phần, đo hoặc ước lượng:

- Tốc độ công việc (request/s, message/s, batch/s).
- CPU time trung bình và phân vị cao cho mỗi đơn vị công việc.
- Số lần retry, xử lý lại và overhead phụ trợ.
- Tỷ lệ CPU phát sinh trong giờ cao điểm.

Nhu cầu CPU trung bình có thể ước lượng bằng tốc độ công việc nhân với CPU time mỗi đơn vị. Khi lập ngân sách, dùng cả số trung bình và kịch bản tải cao; không lấy p99 CPU time nhân trực tiếp với mọi request rồi coi đó là mức sử dụng trung bình.

### 5.2. Điều tiết bằng concurrency

Trong một JVM, cách phổ biến để chia CPU là giới hạn số công việc đồng thời trên executor, semaphore hoặc rate limiter. Mỗi thành phần có worker pool riêng giúp kiểm soát mức cạnh tranh và tránh consumer chiếm hết worker của API.

Ví dụ executor có số worker và queue hữu hạn:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor reportExecutor = new ThreadPoolExecutor(
        2,                          // core workers
        2,                          // maximum workers
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(40),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

Queue hữu hạn ngăn tác vụ tích tụ vô hạn trong heap. Khi queue đầy, ứng dụng phải có hành vi rõ ràng: từ chối, trả lỗi có thể retry, giảm tốc producer hoặc chuyển sang một cơ chế lưu trữ bền vững. Không dùng queue vô hạn như một cách che giấu việc consumer xử lý chậm.

Ví dụ trên chỉ minh họa giới hạn worker và queue. Cấu hình thực tế phải chọn số worker theo CPU quota, loại công việc CPU-bound hay I/O-bound, thời gian chờ phụ thuộc và mục tiêu độ trễ. Với công việc I/O-bound, số thread có thể lớn hơn số core nhưng vẫn phải có giới hạn để tránh giữ quá nhiều stack và request đang chờ.

### 5.3. Ưu tiên và giảm tải

Khi CPU tiến gần ngân sách:

1. Giữ capacity cho request quan trọng và các thao tác cần thiết để hệ thống phục hồi.
2. Giảm tốc consumer hoặc tác vụ nền ít ưu tiên.
3. Hoãn tác vụ định kỳ có thể chạy muộn.
4. Từ chối sớm công việc vượt khả năng thay vì nhận vào rồi giữ thread/heap quá lâu.

Nếu dùng chung executor cho mọi loại công việc, tác vụ chậm hoặc số lượng lớn có thể chiếm hết worker. Bulkhead bằng executor riêng hoặc semaphore theo loại công việc giúp cô lập mức độ ảnh hưởng. Tuy nhiên, quá nhiều pool riêng cũng làm tăng thread và overhead; chỉ tách những luồng có yêu cầu tải hoặc mức ưu tiên khác biệt.

## 6. Phân bổ ngân sách heap và off-heap

Heap của JVM được garbage collector quản lý như một vùng dùng chung. Việc gán “200 MB heap cho service A” trong tài liệu không tạo ra giới hạn cứng. Muốn thực thi ngân sách theo thành phần, cần giới hạn các cấu trúc mà thành phần kiểm soát.

### 6.1. Bộ nhớ đang được công việc giữ

Ước lượng bộ nhớ cho công việc đang chạy bằng số lượng công việc đồng thời nhân với kích thước dữ liệu giữ lại trung bình hoặc phân vị phù hợp:

\[
\text{In-flight memory} \approx
\text{concurrency} \times \text{bytes retained per work}
\]

Ví dụ, một API cho phép tối đa 30 request đồng thời và mỗi request giữ khoảng 3 MiB dữ liệu riêng trong giai đoạn xử lý. Ngân sách tham khảo cho phần dữ liệu này là khoảng 90 MiB. Cần đo bằng heap profiler hoặc workload thực tế vì object header, cấu trúc collection, buffer và dữ liệu dùng chung có thể làm chênh lệch đáng kể.

Với queue, bộ nhớ giữ lại xấp xỉ số phần tử chờ nhân với kích thước payload được giữ. Queue dài có thể tiêu thụ heap lớn dù worker không hoạt động. Hãy giới hạn cả số phần tử lẫn kích thước message; nếu payload lớn, cân nhắc chỉ giữ tham chiếu hoặc metadata và tải phần nội dung khi cần.

### 6.2. Cache và cấu trúc dữ liệu dài hạn

Mỗi cache cần có:

- Giới hạn số phần tử hoặc tổng trọng số (maximum size/weight).
- TTL hoặc chính sách eviction phù hợp với dữ liệu.
- Giới hạn kích thước một entry nếu entry có thể tăng bất thường.
- Metric hit/miss, eviction, current weight và tốc độ cập nhật.

Không nên chỉ dựa vào TTL nếu dữ liệu có thể được tạo nhanh hơn tốc độ hết hạn. Cache có TTL dài nhưng không giới hạn số phần tử vẫn có thể tăng đến khi làm đầy heap. Ngược lại, giới hạn quá thấp có thể làm giảm hit rate và tăng CPU hoặc tải database; cần đo cả chi phí bộ nhớ lẫn chi phí tái tạo dữ liệu.

### 6.3. Direct buffer và native memory

Direct buffer thường nằm ngoài heap nhưng vẫn tiêu thụ memory của tiến trình/container. Nếu nhiều thành phần dùng NIO hoặc thư viện networking, cần theo dõi số buffer, dung lượng đang dùng và thời gian giữ buffer. Dùng pool có giới hạn nếu thư viện hỗ trợ; trả buffer về pool hoặc giải phóng theo đúng vòng đời API.

Theo dõi BufferPoolMXBean, native memory tracking khi phù hợp và RSS/container memory. Không kết luận bộ nhớ an toàn chỉ vì heap còn thấp. Native allocation, thread stack, metaspace hoặc direct buffer có thể làm tiến trình bị OOMKilled dù heap chưa chạm Xmx.

### 6.4. Giới hạn thực tế của việc chia heap

Trong một JVM, không có cơ chế chung để đặt quota heap cứng theo từng thành phần ứng dụng. Ngân sách của từng thành phần vì vậy thường dựa trên:

- Số request/task đang chạy tối đa.
- Giới hạn queue và payload.
- Maximum weight/size của cache.
- Giới hạn buffer pool và thời gian giữ tài nguyên.
- Cảnh báo khi allocation rate hoặc retained memory vượt baseline.

Nếu cần cô lập bộ nhớ cứng giữa các workload có mức độ quan trọng hoặc độ tin cậy khác nhau, hãy cân nhắc tách chúng thành tiến trình/container riêng. Ranh giới tiến trình cho phép đặt memory limit độc lập, đổi lại cần xử lý giao tiếp, serialization, triển khai và vận hành giữa các tiến trình.

## 7. Phân bổ thread, connection, socket và file

### 7.1. Thread và executor

Lập tổng ngân sách thread từ worker của ứng dụng và thread nội bộ JVM/framework. Với mỗi executor, ghi rõ số worker tối đa, queue capacity, thời gian chờ, chính sách từ chối và cách shutdown. Tránh tạo thread mới theo từng request hoặc message.

Số worker không chỉ phụ thuộc CPU. Với công việc chờ I/O, nhiều worker có thể hữu ích nhưng mỗi worker vẫn giữ stack, context và có thể giữ request/payload. Khi dependency chậm, số thread chờ tăng có thể kéo theo heap tăng. Vì vậy, giới hạn concurrency phải đi cùng timeout và giới hạn queue.

### 7.2. Connection pool

Tổng số connection tối đa của các pool phải phù hợp với giới hạn của database và dịch vụ đích. Nếu API và consumer dùng chung một pool, consumer có thể chiếm hết connection khiến request tương tác phải chờ.

Có hai cách thường dùng:

- **Pool riêng theo thành phần:** dễ đặt giới hạn và theo dõi, nhưng tổng số connection là tổng tất cả pool và có thể tăng số kết nối nhàn rỗi.
- **Pool dùng chung với quota theo thành phần:** tiết kiệm connection, nhưng cần semaphore hoặc admission control để mỗi thành phần có phần sử dụng tối đa; tránh để một nhóm chiếm toàn bộ pool.

Ví dụ, pool có 40 connection. Có thể dành tối đa 28 slot cho API và 8 slot cho consumer, để lại 4 slot cho tác vụ bảo trì hoặc nhu cầu dự phòng. Các con số cần được kiểm chứng với tải và năng lực database; phần slot dự trữ không tự động có nghĩa là luôn phải mở connection.

Đặt connect timeout, acquire timeout, read timeout và giới hạn thời gian giữ connection. Không giữ connection trong khi thực hiện tính toán dài hoặc chờ một dịch vụ không liên quan.

### 7.3. Socket và file descriptor

Socket thường đi cùng connection, nhưng số file descriptor còn bao gồm file log, file cấu hình, pipe và tài nguyên hệ điều hành khác. Theo dõi tổng số descriptor đang mở, giới hạn tiến trình và xu hướng sau khi tải giảm. Mỗi thành phần cần đóng stream, response body, file và socket đúng vòng đời, kể cả khi xảy ra exception hoặc timeout.

Không thể luôn đặt quota file descriptor độc lập cho từng thành phần trong cùng tiến trình. Có thể theo dõi số lượng theo client/pool ở tầng ứng dụng, giới hạn số connection và đặt cảnh báo theo tổng descriptor. Nếu cần ranh giới cứng ở cấp hệ điều hành, cân nhắc tách thành tiến trình.

### 7.4. Buffer và hàng đợi

Mỗi queue/buffer cần giới hạn dung lượng và chính sách khi đầy. Dung lượng có thể tính theo số phần tử, byte hoặc cả hai. Giới hạn chỉ theo số phần tử không đủ nếu payload có kích thước biến động lớn.

Khi queue đầy, chọn một hành vi phù hợp:

- Từ chối và trả lỗi để caller retry có backoff.
- Áp dụng backpressure để producer giảm tốc.
- Ghi vào hàng đợi bền vững nếu nghiệp vụ yêu cầu không mất công việc.
- Bỏ dữ liệu ít quan trọng nếu chính sách nghiệp vụ cho phép, đồng thời ghi metric số lượng bị bỏ.

Không âm thầm bỏ message quan trọng và không retry liên tục không có backoff; cả hai đều có thể làm sự cố nặng hơn.

## 8. Quản lý tài nguyên dùng chung

Nhiều thành phần cùng gọi một database, HTTP service, cache hoặc broker. Ngân sách phải tính cả giới hạn toàn cục lẫn phần sử dụng của từng caller.

Ví dụ một database pool có 50 connection. Nếu API có thể chiếm 50, consumer có thể chiếm 50 và scheduler cũng có thể chiếm 50 theo các cấu hình độc lập, tổng tải thực tế có thể vượt xa dự kiến. Cần một pool chung có giới hạn 50, hoặc các pool riêng mà tổng giới hạn không vượt khả năng database. Nếu dùng pool chung, semaphore theo thành phần có thể giới hạn mức sử dụng tối đa của từng nhóm.

Một mẫu điều tiết đơn giản là dùng semaphore trước khi gọi dependency:

~~~java
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DependencyBulkhead {
    private final Semaphore permits = new Semaphore(12);

    <T> T call(Duration acquireTimeout, java.util.concurrent.Callable<T> action)
            throws Exception {
        boolean acquired = permits.tryAcquire(
                acquireTimeout.toMillis(), TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new IllegalStateException("Dependency capacity exhausted");
        }
        try {
            return action.call();
        } finally {
            permits.release();
        }
    }
}
~~~

Semaphore giới hạn số lời gọi đồng thời đi qua thành phần sở hữu nó. Timeout lấy permit ngăn thread chờ vô hạn. Trong ứng dụng thực tế, cần dùng loại exception và phản hồi phù hợp với nghiệp vụ, đồng thời đo số lần acquire timeout, thời gian giữ permit và số permit đang sử dụng. Nếu action có thể chạy bất đồng bộ, permit phải được giữ đến khi thao tác thực sự hoàn tất, không được giải phóng ngay sau khi khởi tạo callback.

Với tài nguyên dùng chung, xác định rõ nơi sở hữu giới hạn. Tránh đặt nhiều lớp semaphore/pool trùng nhau mà không có lý do, vì chúng có thể tạo queue chồng queue và làm latency khó giải thích.

## 9. Ví dụ một bảng ngân sách trong cùng tiến trình

Giả sử một dịch vụ chạy trong container có quota 2 CPU core và memory limit 2 GiB. Bảng sau chỉ là ví dụ minh họa cách lập ngân sách; con số thực tế phải dựa trên profiling, load test và giới hạn của hệ thống phụ thuộc.

### 9.1. Ngân sách CPU

Chọn mức sử dụng vận hành mục tiêu 1.6 core, để lại khoảng 0.4 core headroom so với quota:

| Nhóm sử dụng | Ngân sách CPU mục tiêu |
|---|---:|
| API/request handler | 0.90 core |
| Message consumer | 0.35 core |
| Scheduler/batch | 0.10 core |
| GC, JIT, telemetry và overhead chung | 0.25 core |
| **Tổng mục tiêu** | **1.60 core** |
| Headroom so với quota 2 core | 0.40 core |

Khi API tăng tải, consumer có thể giảm concurrency để giữ ngân sách cho request. Scheduler có thể hoãn batch nếu CPU throttling hoặc request latency vượt ngưỡng. Đây là chính sách vận hành cần được triển khai bằng giới hạn worker, queue và điều kiện admission; bảng số liệu tự nó không điều tiết CPU.

### 9.2. Ngân sách bộ nhớ

Với memory limit 2 GiB, giả sử sau khi đo và thử tải, đội vận hành đặt heap max 1.3 GiB và dành phần còn lại cho native/non-heap cùng headroom. Phần heap mục tiêu bên dưới là cách phân bổ trách nhiệm quản lý dữ liệu, không phải quota JVM cứng:

| Nhóm dữ liệu | Mức mục tiêu tham khảo |
|---|---:|
| API: dữ liệu request đang xử lý | 300 MiB |
| Consumer: message đang xử lý | 180 MiB |
| Cache có giới hạn | 350 MiB |
| Queue và payload đang chờ | 150 MiB |
| Scheduler/batch trung gian | 120 MiB |
| Đối tượng dùng chung và phần dự phòng trong heap | 200 MiB |
| **Tổng mục tiêu trong heap** | **1,300 MiB** |

Phần non-heap/native cần được lập riêng cho metaspace, code cache, thread stack, direct buffer, native allocation và các thư viện. Phải xác minh RSS/container memory trong tải đỉnh để bảo đảm còn headroom. Nếu live heap hoặc RSS tăng vượt dự kiến, cần tìm nguồn giữ bộ nhớ trước khi tăng Xmx.

### 9.3. Ngân sách concurrency và connection

Một cấu hình minh họa khác:

| Thành phần | Worker/request tối đa | Queue tối đa | Connection tối đa hoặc quota |
|---|---:|---:|---:|
| API | 40 request đang xử lý | 20 request chờ tại lớp admission | 28 slot |
| Consumer | 8 worker | 100 message, có giới hạn byte | 8 slot |
| Scheduler | 2 job | 2 job chờ hoặc bỏ lần chạy trùng | 4 slot |
| Dự phòng/chung | Theo nhu cầu runtime | Theo chính sách từng queue | 4 slot |
| **Tổng connection quota** |  |  | **44 slot** |

Nếu pool thực tế có 44 connection, tổng quota phải được thực thi ở đúng pool đó hoặc bằng các pool riêng có tổng maximum tương đương. Không cộng quota của bảng vào một pool khác mà không kiểm tra tổng connection đang mở.

## 10. Theo dõi và quy kết mức sử dụng

Một ngân sách chỉ hữu ích khi có thể đo được. Cần theo dõi metric ở cả cấp tiến trình và cấp thành phần.

| Nhóm | Metric cấp tiến trình | Metric cấp thành phần |
|---|---|---|
| CPU | Process CPU, container CPU, throttling | CPU time theo operation/worker khi có thể đo tin cậy, số tác vụ hoàn tất |
| Heap | Heap used/committed, live heap sau GC, allocation rate | Concurrency, payload bytes, cache weight, queue bytes |
| Off-heap | Direct buffer pool, native memory, RSS | Buffer đang mượn, dung lượng và thời gian giữ theo client |
| Thread | Tổng thread, trạng thái thread, stack/limit | Worker active, queue depth, rejected task |
| Connection | Tổng socket/connection và descriptor | Active/idle/pending, acquire wait, timeout theo pool/caller |
| Buffer/queue | Tổng backlog nếu có thể tổng hợp | Số phần tử, tổng byte, tuổi phần tử lâu nhất theo queue |

CPU time của thread có thể giúp đo công việc đồng bộ trên một thread, nhưng không tự động quy kết toàn bộ CPU cho một request bất đồng bộ đi qua nhiều thread. Dùng trace/span, profiler hoặc JFR để khảo sát luồng thực thi; giữ nhãn metric có cardinality thấp như tên operation hoặc worker pool. ID request/task nên nằm trong trace hoặc log.

Heap là vùng dùng chung, do đó không nên lấy chênh lệch heap trước/sau một request để gán số byte chính xác cho request đó. Dùng allocation profiling để phân tích nơi cấp phát, theo dõi cache/queue/payload do từng thành phần sở hữu và so sánh xu hướng dưới workload tương đương.

Tránh đếm trùng tài nguyên dùng chung. Nếu một pool có 30 connection active, metric ở cấp pool là 30. Metric theo caller có thể cho biết API dùng 20 và consumer dùng 10, nhưng tổng theo caller phải đối chiếu với pool; không cộng thêm 30 lần nữa vào tổng tiến trình.

## 11. Điều chỉnh ngân sách khi tải thay đổi

Ngân sách tĩnh dễ hiểu và dễ kiểm chứng, nhưng có thể để lãng phí tài nguyên khi một thành phần nhàn rỗi. Có thể dùng ngân sách động nếu có cơ chế điều khiển rõ ràng.

Một chính sách động thường có:

- **Mức tối thiểu:** phần capacity được bảo vệ cho thành phần quan trọng.
- **Mức tối đa:** trần không được vượt, kể cả khi thành phần khác đang nhàn rỗi.
- **Capacity mượn tạm:** phần tài nguyên có thể cho mượn khi thành phần sở hữu chưa cần dùng.
- **Điều kiện thu hồi:** khi tải ưu tiên tăng, thành phần đang mượn phải giảm concurrency hoặc ngừng nhận việc mới.
- **Hysteresis:** ngưỡng tăng và giảm khác nhau, tránh thay đổi liên tục khi metric dao động quanh một điểm.

Ví dụ, consumer có thể mượn thêm worker khi API ở mức tải thấp. Khi API latency hoặc CPU throttling tăng, consumer dừng nhận message mới và giảm worker đang hoạt động theo cách an toàn. Không nên hủy đột ngột công việc không idempotent hoặc giải phóng tài nguyên khi thao tác vẫn đang chạy.

Điều chỉnh động cần có giới hạn tốc độ thay đổi, khoảng quan sát đủ dài và metric phản hồi. Không thay đổi concurrency chỉ dựa trên một mẫu CPU tức thời; cần xét queue age, latency, lỗi và tải phụ thuộc.

## 12. Quy trình xây dựng và kiểm chứng ngân sách

Có thể triển khai theo các bước sau:

1. **Lập danh mục:** liệt kê API, consumer, scheduler, cache, client, telemetry và các pool; ghi nhận quan hệ phụ thuộc.
2. **Đo baseline:** chạy từng nhóm workload và tải kết hợp; đo CPU, allocation, live heap, RSS, thread, queue, connection và file descriptor.
3. **Xác định giới hạn tổng:** đọc CPU/memory quota, Xmx, native memory, thread stack, file descriptor và giới hạn của database/dịch vụ đích.
4. **Chọn mức dự trữ:** dành headroom cho GC, JIT, telemetry, native memory, burst và hoạt động vận hành.
5. **Phân bổ theo mức quan trọng:** ưu tiên request quan trọng; đặt mục tiêu và giới hạn cho consumer, scheduler, cache và telemetry.
6. **Thực thi giới hạn:** dùng bounded executor/queue, semaphore, connection pool, cache maximum weight, timeout và backpressure.
7. **Kiểm tra tải kết hợp:** chạy API, consumer và scheduler cùng lúc, đặc biệt ở thời điểm batch hoặc lịch định kỳ trùng giờ cao điểm.
8. **Kiểm tra quá tải:** làm đầy queue, làm chậm dependency, tăng payload và giảm CPU quota trong môi trường thử nghiệm; xác minh hệ thống từ chối hoặc giảm tải có kiểm soát.
9. **Hiệu chỉnh:** so sánh ngân sách với latency, throughput, error rate, GC, throttling và backlog; cập nhật cấu hình theo bằng chứng.
10. **Theo dõi sau thay đổi:** đánh giá lại khi thay đổi code, JVM, container limit, số replica, traffic mix hoặc hệ thống phụ thuộc.

Khi kiểm thử, hãy quan sát cả trường hợp thành phần ít ưu tiên bị bão hòa và trường hợp thành phần quan trọng tăng tải. Một ngân sách tốt phải bảo vệ được luồng ưu tiên nhưng vẫn cho phép các thành phần khác tiến triển khi còn capacity.

## 13. Tín hiệu cho thấy ngân sách đang phân bổ chưa hợp lý

| Dấu hiệu | Diễn giải có thể có | Hướng điều tra |
|---|---|---|
| API latency tăng khi consumer backlog tăng | Consumer cạnh tranh CPU, thread hoặc connection với API | Giảm consumer concurrency, tách quota/pool và kiểm tra CPU time |
| Queue của một thành phần tăng liên tục | Capacity được cấp thấp hơn tốc độ công việc đến hoặc dependency chậm | Đo arrival rate, service rate, queue age và giới hạn dependency |
| Heap/RSS tăng khi queue tăng | Payload đang chờ giữ nhiều bộ nhớ | Giới hạn queue theo byte và concurrency; kiểm tra kích thước payload |
| GC tăng sau khi scheduler chạy | Batch tạo allocation lớn hoặc giữ object lâu | Giới hạn batch size, xử lý theo trang và giảm dữ liệu trung gian |
| Pool pending tăng nhưng pool khác còn nhàn rỗi | Ngân sách connection bị phân chia cứng hoặc đặt sai dependency | Xem xét pool chung có quota, nhưng vẫn giữ giới hạn toàn cục |
| Nhiều thread chờ cùng một dependency | Concurrency quá cao hoặc timeout quá dài | Đặt bulkhead, acquire timeout và giới hạn worker |
| Container OOMKilled dù heap chưa chạm Xmx | Native/direct memory, stack hoặc RSS vượt phần còn lại | Kiểm tra native memory, direct buffer, thread count và container memory |
| File descriptor tăng theo thời gian | Socket/file chưa được đóng hoặc pool giữ quá nhiều kết nối | Theo dõi theo client, kiểm tra vòng đời và giới hạn connection |
| CPU usage thấp nhưng latency cao | Thành phần có thể đang chờ I/O, lock hoặc pool | Xem wall time, queue wait, acquire wait và thread state |

Không nên phản ứng bằng cách tăng mọi pool hoặc mọi giới hạn cùng lúc. Mỗi thay đổi có thể làm tăng một loại tài nguyên khác: thêm worker làm tăng thread và stack; tăng queue làm tăng heap; tăng connection làm tăng socket và tải database. Điều chỉnh từng giới hạn có chủ đích, sau đó chạy lại tải kết hợp.

## 14. Những sai lầm cần tránh

1. **Chia đều cho mọi thành phần:** bỏ qua mức độ quan trọng, kiểu workload và thời điểm tải cao điểm.
2. **Coi ngân sách heap là quota cứng:** JVM quản lý heap chung; cần giới hạn queue, cache, payload và concurrency để thực thi ngân sách gián tiếp.
3. **Chỉ đo CPU tổng:** không biết thành phần nào cạnh tranh CPU và có thể nhầm thời gian chờ với thời gian xử lý.
4. **Đặt queue vô hạn:** backlog biến thành bộ nhớ bị giữ và làm sự cố lan rộng.
5. **Tạo quá nhiều pool riêng:** tăng thread, connection nhàn rỗi và độ phức tạp; tổng giới hạn có thể vượt capacity của hệ thống đích.
6. **Không dự trữ tài nguyên chung:** GC, JIT, native memory, telemetry và burst không có phần capacity để hoạt động an toàn.
7. **Đếm trùng tài nguyên dùng chung:** tổng ngân sách bị phóng đại hoặc báo cáo theo thành phần không khớp với pool thực tế.
8. **Chỉ kiểm tra từng thành phần riêng:** bỏ lỡ cạnh tranh khi API, consumer và scheduler chạy cùng lúc.
9. **Giảm tải bằng cách hủy công việc tùy tiện:** có thể làm mất tính nhất quán hoặc gây xử lý lặp; cần backpressure, retry có backoff và cơ chế idempotency phù hợp.
10. **Không kiểm tra giới hạn container:** Xmx và pool nội bộ không phản ánh toàn bộ memory/CPU mà tiến trình tiêu thụ.

## 15. Tiêu chí hoàn thành một ngân sách thành phần

Ngân sách có thể đưa vào vận hành khi đáp ứng các điều kiện sau:

- Có danh mục thành phần, chủ sở hữu và sơ đồ các pool/tài nguyên dùng chung.
- Có giới hạn tổng CPU, memory, thread, connection và file descriptor của tiến trình/container.
- Mỗi thành phần quan trọng có mục tiêu, giới hạn, phần dự trữ hoặc chính sách mượn capacity được xác định.
- Executor, queue, cache, buffer và connection pool có giới hạn cụ thể; queue có chính sách khi đầy.
- Có timeout, backpressure, rejection hoặc cơ chế giảm tải phù hợp cho từng luồng công việc.
- Metric cấp tiến trình và cấp thành phần đủ để phát hiện cạnh tranh, backlog, saturation và xu hướng memory tăng.
- Tổng các pool và quota không vượt khả năng của database, broker, dịch vụ ngoài hoặc hệ điều hành.
- Load test kết hợp xác nhận luồng ưu tiên vẫn đáp ứng mục tiêu khi thành phần ít ưu tiên tăng tải.
- Headroom cho GC, JIT, native memory, telemetry và burst được kiểm chứng bằng số liệu thực tế.

Phân bổ ngân sách giữa các thành phần giúp một tiến trình sử dụng tài nguyên có trật tự khi nhiều loại công việc chạy đồng thời. Khi giới hạn được đặt đúng nơi, tài nguyên dùng chung được tính một lần, và chính sách quá tải được kiểm chứng bằng tải kết hợp, ứng dụng có thể bảo vệ request quan trọng, kiểm soát backlog của tác vụ nền và tránh để một thành phần kéo toàn bộ JVM/container vào trạng thái nghẽn.
