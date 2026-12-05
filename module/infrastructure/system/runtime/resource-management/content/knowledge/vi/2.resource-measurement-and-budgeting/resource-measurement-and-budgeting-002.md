# Đo tài nguyên tiêu thụ cho mỗi request và tác vụ nền

Trong quản lý tài nguyên runtime, số liệu CPU, bộ nhớ, thread hay connection ở cấp tiến trình cho biết ứng dụng đang dùng bao nhiêu tài nguyên, nhưng chưa trả lời được câu hỏi quan trọng hơn: **mỗi đơn vị công việc đang tiêu tốn bao nhiêu tài nguyên và phần tiêu thụ đó phát sinh ở đâu?** Một request có thể dùng CPU để xử lý dữ liệu, cấp phát object trên heap, giữ buffer ngoài heap, chờ connection, mở socket hoặc đưa công việc sang hàng đợi. Một tác vụ nền cũng có thể tiêu thụ các loại tài nguyên tương tự dù không gắn với thời gian phản hồi HTTP.

Đo theo request và tác vụ nền giúp liên kết tải nghiệp vụ với chi phí runtime. Từ đó, đội vận hành có thể so sánh các loại công việc, lập ngân sách tài nguyên, phát hiện điểm nghẽn, đặt giới hạn tải và nhận ra xu hướng rò rỉ. Bài học này thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: quản lý vòng đời CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kết hợp số đo ở JVM với giới hạn của container để kiểm soát ứng dụng khi tải tăng.

## 1. Xác định đơn vị công việc cần đo

Trước khi thêm metric, cần xác định một đơn vị công việc có điểm bắt đầu và kết thúc rõ ràng. Nếu ranh giới không rõ, số liệu rất dễ bị tính thiếu hoặc tính trùng.

- **Request đồng bộ:** bắt đầu khi ứng dụng nhận request và kết thúc khi hoàn tất xử lý tại service. Có thể đo thêm thời gian từ lúc nhận đến lúc gửi xong phản hồi nếu muốn bao gồm serialization và ghi dữ liệu ra mạng.
- **Tác vụ nền:** bắt đầu khi producer tạo hoặc đưa tác vụ vào hàng đợi; tác vụ được xử lý sau đó bởi worker. Nên tách thời gian chờ trong hàng đợi khỏi thời gian worker thực thi.
- **Tác vụ định kỳ:** mỗi lần chạy là một lần thực thi riêng, có mã loại tác vụ và thông tin về lịch chạy. Không gộp nhiều lần chạy thành một phép đo kéo dài nếu cần tìm lần chạy bất thường.
- **Tác vụ theo lô:** ghi nhận cả số phần tử trong lô và chi phí của lần xử lý. Chi phí trên mỗi phần tử có thể tính bằng tổng chi phí chia cho số phần tử thành công, nhưng vẫn phải giữ chi phí cố định của mỗi lần chạy để đánh giá kích thước lô phù hợp.
- **Công việc bất đồng bộ phát sinh từ request:** xem phần xử lý sau khi request trả lời là một tác vụ riêng. Có thể giữ liên kết nhân quả với request gốc bằng trace hoặc correlation ID, nhưng cần tránh cộng cùng một chi phí hai lần.

Một request có thể tạo ra nhiều tác vụ nền; một tác vụ nền cũng có thể gom nhiều sự kiện từ nhiều request. Vì vậy, hãy chọn đúng đơn vị mà hệ thống cần quản lý: request, lần thực thi tác vụ, batch hoặc một bước xử lý cụ thể. Đừng mặc định rằng một request luôn tương ứng với một lần thực thi nền.

## 2. Chọn đại lượng đo phù hợp

Không có một metric duy nhất đại diện cho “chi phí tài nguyên”. Mỗi loại tài nguyên có cách đo và cách diễn giải khác nhau.

| Tài nguyên | Đại lượng nên theo dõi | Ý nghĩa khi quy về công việc |
|---|---|---|
| CPU | CPU time, CPU core-seconds, mức sử dụng và throttling | Lượng thời gian CPU thực sự xử lý công việc; khác với thời gian request tồn tại |
| Heap | Số byte cấp phát, tốc độ cấp phát, heap đang dùng sau GC | Áp lực tạo object và lượng dữ liệu còn được giữ lại |
| Off-heap/native | Direct buffer đang dùng, native memory, RSS/working set | Bộ nhớ ngoài heap có thể làm container chạm giới hạn dù heap vẫn còn chỗ |
| Garbage collection | Số lần GC, thời gian dừng, thời gian CPU cho GC, allocation rate | Chi phí thu gom phát sinh từ mẫu cấp phát của workload |
| Thread và executor | Thread đang hoạt động, queue depth, thời gian chờ, blocked/waiting, số lần từ chối | Khả năng xử lý đồng thời và mức bão hòa của worker pool |
| File và socket | Số descriptor đang mở, socket đang dùng, lỗi mở, timeout | Mức tiêu thụ tài nguyên hệ điều hành và nguy cơ cạn giới hạn |
| Connection pool | Active, idle, pending, thời gian lấy connection, timeout | Mức tranh chấp tài nguyên dùng chung giữa các công việc |
| Network và I/O | Byte đọc/ghi, số lần gọi, thời gian chờ I/O | Kích thước dữ liệu và chi phí tương tác với hệ thống bên ngoài |
| Buffer và queue | Dung lượng buffer, số phần tử, tuổi phần tử lâu nhất, thời gian giữ | Bộ nhớ bị giữ lại và độ trễ do công việc chờ xử lý |

Nên kết hợp ba nhóm số đo:

1. **Counter** tăng dần, chẳng hạn tổng request hoàn tất, tổng CPU time, tổng byte cấp phát hoặc số lần timeout. Dùng độ chênh lệch giữa hai thời điểm để tính mức tiêu thụ trong một khoảng.
2. **Gauge** thể hiện trạng thái tại thời điểm quan sát, chẳng hạn heap đang dùng, số connection active, số thread hoặc độ dài hàng đợi. Gauge giúp nhận ra mức bão hòa và lượng tài nguyên đang bị giữ.
3. **Histogram/timer** ghi nhận phân bố của một đại lượng, chẳng hạn thời gian xử lý, thời gian chờ connection hoặc kích thước batch. Phân bố cho thấy các trường hợp chậm ở p95/p99 mà giá trị trung bình có thể che khuất.

Đơn vị phải nhất quán. CPU time nên biểu diễn bằng nanosecond, millisecond hoặc core-second; bộ nhớ bằng byte; thời gian chờ bằng đơn vị thời gian; số lượng connection/thread bằng số nguyên. Tên metric nên thể hiện rõ đơn vị, ví dụ `request_cpu_seconds_total`, `request_allocated_bytes_total` hoặc `worker_queue_wait_seconds`.

## 3. Phân biệt thời gian thực thi, CPU time và bộ nhớ

Ba đại lượng thường bị nhầm lẫn nhất là wall-clock time, CPU time và bộ nhớ cấp phát.

**Wall-clock time** là thời gian trôi qua từ lúc bắt đầu đến lúc kết thúc một công việc. Nó bao gồm thời gian chạy CPU, chờ network, chờ disk, chờ lock, chờ connection và chờ scheduler. Wall time phản ánh trải nghiệm độ trễ, nhưng không cho biết CPU đã làm việc bao lâu.

**CPU time** là thời gian CPU thực sự chạy trên thread hoặc tiến trình. Một request mất 500 ms wall time nhưng chỉ dùng 20 ms CPU có thể chủ yếu đang chờ I/O hoặc tài nguyên dùng chung. Ngược lại, request mất 100 ms và dùng gần 100 ms CPU có thể đang thực hiện tính toán nặng. Khi một công việc chuyển qua nhiều thread, CPU time của thread ban đầu không đại diện cho toàn bộ công việc.

**Allocated bytes** là tổng lượng bộ nhớ được cấp phát trong quá trình xử lý. Một request có thể cấp phát nhiều object rồi giải phóng phần lớn chúng trước khi kết thúc. Vì vậy, số byte cấp phát không đồng nghĩa với lượng heap còn sống tại thời điểm kết thúc.

**Retained/live memory** là lượng bộ nhớ vẫn còn được tham chiếu và chưa thể thu hồi. Đại lượng này chịu ảnh hưởng của cache, object dùng chung, request đang chạy đồng thời và thời điểm GC. Đo heap trước và sau một request riêng lẻ thường không thể quy kết chính xác bộ nhớ cho request đó.

Trong JVM, có thể dùng các nguồn số liệu sau:

- `ThreadMXBean` cung cấp CPU time của thread khi JVM và môi trường cho phép đo. Đây là cách hữu ích cho đoạn xử lý đồng bộ chạy trên một thread.
- Java Flight Recorder (JFR) và profiler phù hợp để khảo sát allocation, CPU hotspot, lock contention, GC và hoạt động thread. Cần chọn cấu hình ghi phù hợp với chi phí quan sát.
- `MemoryPoolMXBean` cho biết trạng thái các memory pool của JVM; `BufferPoolMXBean` cung cấp thông tin về direct buffer pool.
- JVM metrics và native memory tracking giúp quan sát heap, metaspace, direct memory và một phần bộ nhớ native. RSS/working set và metric container bổ sung góc nhìn bộ nhớ thực tế mà hệ điều hành ghi nhận.
- Metric của executor, queue và connection pool cho biết tài nguyên đang được giữ hoặc chờ ở các thành phần dùng chung.

Các nguồn này bổ sung cho nhau. Không nên dùng một snapshot heap để kết luận một request đã cấp phát bao nhiêu byte, hoặc dùng wall time để suy ra CPU time.

## 4. Đo chi phí của request

### 4.1. Đặt điểm đo ở ranh giới ổn định

Đặt bộ đếm request và timer tại middleware hoặc lớp xử lý chung để mọi đường đi đều được ghi nhận, kể cả trường hợp lỗi hoặc timeout. Nếu cần phân tích sâu, thêm span ở các bước có ý nghĩa như truy vấn database, gọi dịch vụ ngoài, chuyển đổi dữ liệu hoặc serialize response.

Với mỗi request, nên ghi nhận tối thiểu:

- Loại operation hoặc route template, method và kết quả ở nhóm trạng thái có giới hạn.
- Thời gian tổng, thời gian ở các bước chính và số lần gọi phụ thuộc.
- CPU time và allocation nếu runtime hỗ trợ đo đủ tin cậy.
- Kích thước đầu vào/đầu ra hoặc số bản ghi xử lý khi đây là yếu tố ảnh hưởng đáng kể đến chi phí.
- Số lần retry, timeout, lỗi và việc request có tạo tác vụ nền hay không.

Dùng route template như `/orders/{id}` thay vì URL chứa ID thực. Không đưa user ID, request ID, email, token hay giá trị tự do vào nhãn metric. Những giá trị có số lượng biến thể lớn làm tăng cardinality, khiến hệ thống metric tốn bộ nhớ và khó truy vấn. ID chi tiết nên nằm trong trace hoặc log có kiểm soát.

### 4.2. Tính chi phí trung bình từ số liệu tổng

Khi đo ở cấp tiến trình, có thể tính chi phí trung bình cho mỗi request trong một cửa sổ ổn định:

\[
\text{CPU seconds/request} =
\frac{\Delta\text{process CPU seconds}}{\text{completed requests}}
\]

\[
\text{allocated bytes/request} =
\frac{\Delta\text{allocated bytes}}{\text{completed requests}}
\]

\[
\text{network bytes/request} =
\frac{\Delta\text{network bytes attributable to requests}}{\text{completed requests}}
\]

Đây là **chi phí trung bình theo workload trong cửa sổ đo**, không phải phép đo chính xác cho từng request riêng lẻ. Công thức chỉ có ý nghĩa khi số request và số tài nguyên được đo trên cùng phạm vi, cùng khoảng thời gian, cùng instance hoặc cùng nhóm instance. Nếu tiến trình còn chạy scheduler, consumer nền hoặc tác vụ bảo trì, CPU và allocation ở cấp tiến trình sẽ bao gồm cả các hoạt động đó. Cần tách workload, đo riêng hoặc ghi rõ phần overhead chưa quy kết được.

Để so sánh các route, hãy phân nhóm theo route template hoặc loại operation. Chỉ chia CPU tổng của toàn tiến trình cho request tổng khi tỷ lệ request và tác vụ nền tương đối ổn định; nếu mix tải thay đổi, con số trung bình có thể thay đổi dù code của từng route không đổi.

### 4.3. Đo CPU time trên thread cho đoạn đồng bộ

Ví dụ dưới đây minh họa cách đo wall time và CPU time cho một đoạn xử lý chạy trên cùng thread. `recordDuration` đại diện cho adapter gửi dữ liệu vào thư viện metric của ứng dụng.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.function.Supplier;

final class RequestMeasurement {
    private static final ThreadMXBean THREADS =
            ManagementFactory.getThreadMXBean();

    static <T> T measure(String routeTemplate, Supplier<T> handler) {
        long wallStart = System.nanoTime();
        long cpuStart = currentThreadCpuTime();

        try {
            return handler.get();
        } finally {
            long wallNanos = System.nanoTime() - wallStart;
            long cpuEnd = currentThreadCpuTime();

            recordDuration("request.wall", wallNanos, routeTemplate);
            if (cpuStart >= 0 && cpuEnd >= cpuStart) {
                recordDuration("request.cpu", cpuEnd - cpuStart,
                        routeTemplate);
            }
        }
    }

    private static long currentThreadCpuTime() {
        if (!THREADS.isCurrentThreadCpuTimeSupported()
                || !THREADS.isThreadCpuTimeEnabled()) {
            return -1L;
        }
        return THREADS.getCurrentThreadCpuTime();
    }

    private static void recordDuration(String metric, long nanos,
                                       String routeTemplate) {
        // Gửi nanos vào histogram/timer với nhãn routeTemplate đã chuẩn hóa.
    }
}
```

Đo CPU time có thể chưa được bật hoặc không được runtime hỗ trợ; cần kiểm tra khả năng đo và quyền bật tại lúc khởi động. Đoạn ví dụ cũng chỉ bao phủ công việc trên thread hiện tại. Nếu request chuyển sang executor, callback hoặc virtual thread khác, phải truyền context và đo ở các bước thực thi tương ứng, hoặc dùng tracing/profiler để tổng hợp. Không cộng wall time của các span song song như thể chúng là các khoảng tuần tự.

### 4.4. Đo bộ nhớ và tài nguyên dùng chung

Để biết áp lực cấp phát, dùng profiler hoặc allocation counter phù hợp với JVM và cách thực thi. Nếu chỉ có allocation rate ở cấp tiến trình, chia tổng byte cấp phát trong cửa sổ cho số request hoàn tất để có mức trung bình tham khảo. Với request xử lý nhiều bản ghi, nên ghi nhận cả số bản ghi để tính thêm byte trên mỗi bản ghi.

Đối với bộ nhớ còn sống, hãy quan sát xu hướng heap sau GC qua nhiều chu kỳ tải tương đương. Một mức heap tăng trong lúc tải tăng có thể là bình thường; mức live heap tiếp tục tăng sau khi workload trở lại ổn định mới là dấu hiệu cần điều tra. Với direct buffer và native memory, theo dõi pool tương ứng và RSS của container vì các vùng này không được phản ánh đầy đủ trong heap.

Một request thường sử dụng connection, cache, thread pool hoặc buffer dùng chung. Không nên gán toàn bộ dung lượng pool cho request đang chạy. Hãy đo active/idle/pending, thời gian lấy tài nguyên, thời gian giữ và số lần timeout ở cấp pool; nếu cần phân bổ chi phí, dùng quy tắc nhất quán dựa trên thời gian sử dụng hoặc số thao tác và ghi rõ đó là ước tính.

## 5. Đo chi phí của tác vụ nền

Đo tác vụ nền cần tách ba giai đoạn: **đưa vào hàng đợi, chờ được lấy ra và thực thi**. Chỉ đo thời gian worker chạy sẽ bỏ qua tình trạng queue bị dồn, trong khi queue backlog có thể giữ payload trong heap và làm tăng độ trễ xử lý.

Với mỗi loại tác vụ, nên theo dõi:

| Giai đoạn | Metric gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Tiếp nhận | Số tác vụ được enqueue, số bị từ chối, kích thước payload | Producer có tạo tải nhanh hơn khả năng tiếp nhận không? |
| Chờ | Queue depth, tuổi tác vụ lâu nhất, queue wait time | Tác vụ phải chờ bao lâu và backlog có tiếp tục tăng không? |
| Thực thi | Execution duration, CPU time, allocation, số phần tử xử lý | Một lần chạy hoặc một phần tử tiêu tốn bao nhiêu tài nguyên? |
| Hoàn tất | Success/failure, retry, timeout, số lần chạy lại | Lỗi có khiến cùng một công việc tiêu thụ tài nguyên nhiều lần không? |
| Tài nguyên dùng chung | Worker active, pool pending, connection wait, thread rejection | Worker đang bão hòa ở CPU, thread hay tài nguyên bên ngoài? |

Đặt nhãn theo loại tác vụ ổn định, ví dụ `email_delivery`, `invoice_reconciliation` hoặc `cache_refresh`. Có thể thêm nhóm kết quả như `success`, `retry` và `failure`; tránh dùng exception message hoặc task ID làm nhãn metric. Task ID và correlation ID phù hợp hơn với trace/log.

Chi phí trung bình cho một lần thực thi có thể tính như sau:

\[
\text{CPU seconds/task} =
\frac{\Delta\text{worker CPU seconds}}{\text{completed tasks}}
\]

\[
\text{allocated bytes/task} =
\frac{\Delta\text{worker allocated bytes}}{\text{completed tasks}}
\]

Với batch, bổ sung:

\[
\text{CPU seconds/item} =
\frac{\text{CPU seconds for completed batches}}{\text{items processed}}
\]

Không dùng số task được enqueue làm mẫu số nếu mục tiêu là chi phí cho task đã xử lý xong; task đang chờ hoặc bị loại bỏ không có cùng phạm vi thực thi. Nếu retry, quyết định rõ muốn đo chi phí cho mỗi lần thử hay cho mỗi công việc nghiệp vụ cuối cùng. Hai đại lượng trả lời hai câu hỏi khác nhau.

Khi một request tạo tác vụ nền, truyền trace context hoặc correlation ID qua message/queue nếu nền tảng hỗ trợ. Trace của request có thể kết thúc trước khi task chạy; consumer cần tạo span mới và liên kết với context gốc. Việc này giúp truy nguyên công việc phát sinh từ request mà không làm sai số đo độ trễ phản hồi. Nếu nhiều request được gộp vào một batch, lưu quan hệ nhiều nguồn ở trace hoặc log; không nhân bản toàn bộ chi phí batch vào từng request.

## 6. Quy đổi số đo thành ngân sách tài nguyên

Sau khi có chi phí trung bình, có thể ước lượng nhu cầu tài nguyên theo tải dự kiến. Đây là bước chuyển từ quan sát sang thiết kế giới hạn và capacity planning.

### 6.1. Ngân sách CPU

Nếu một request tiêu thụ trung bình 8 ms CPU và hệ thống nhận 120 request mỗi giây:

\[
120\ \text{request/s} \times 0.008\ \text{CPU-s/request}
= 0.96\ \text{CPU core}
\]

Con số 0.96 core là phần CPU trung bình ước tính cho request theo workload đo. Cần cộng CPU của tác vụ nền, GC, framework, telemetry và overhead khác; đồng thời dành headroom cho burst, độ lệch giữa các request và giới hạn CPU thực tế của container. Không đặt giới hạn đúng bằng mức trung bình vì khi tải tăng, ứng dụng có thể bị throttling và độ trễ tăng nhanh.

Tính riêng CPU cho các nhóm tác vụ nền:

\[
\text{CPU cores for tasks} \approx
\text{task rate} \times \text{CPU seconds/task}
\]

Nếu worker có tải theo lịch hoặc batch lớn, phải tính theo đỉnh tải và thời điểm chạy trùng với request. Tổng CPU cần thiết là tổng nhu cầu của các nhóm công việc cùng hoạt động, sau khi tính đến mức song song và khả năng phân tán.

### 6.2. Ngân sách bộ nhớ cho công việc đang chạy

Theo định luật Little, số công việc đang tồn tại trung bình có thể ước lượng bằng:

\[
\text{in-flight work} \approx
\text{arrival rate} \times \text{average wall time}
\]

Nếu hệ thống nhận 100 request/s và thời gian xử lý trung bình là 0.4 s, số request đang xử lý trung bình xấp xỉ 40. Nếu mỗi request giữ thêm khoảng 2 MB dữ liệu riêng trong lúc xử lý, phần bộ nhớ cho các request đang chạy có thể xấp xỉ 80 MB.

Đây chỉ là ước lượng. Bộ nhớ có thể dùng chung, phân bố kích thước request có thể lệch mạnh, và số request đồng thời ở p95/p99 có thể cao hơn nhiều so với trung bình. Cần đo đỉnh in-flight, kích thước payload và retained memory trong tải thử. Với queue, tính thêm bộ nhớ mà các phần tử đang chờ giữ lại; giới hạn số phần tử và kích thước message thường quan trọng không kém giới hạn worker.

### 6.3. Ngân sách thread, connection và file descriptor

Mỗi request không nên tự tạo thread hoặc connection không giới hạn. Hãy đặt giới hạn cho executor, queue và connection pool; đo số worker active, số phần tử chờ, thời gian lấy connection và tỷ lệ từ chối. Khi pool đạt giới hạn, queue wait hoặc timeout thường tăng trước khi tiến trình thể hiện lỗi rõ rệt.

Với socket và file descriptor, theo dõi số lượng đang mở so với giới hạn của tiến trình/container. Nếu số lượng tăng liên tục sau khi tải giảm, điều tra vòng đời đóng socket/file, response body, stream và client. Với connection pool, kiểm tra cả thời gian giữ connection và thời gian chờ lấy connection; tăng kích thước pool không phải lúc nào cũng giải quyết được nghẽn ở database hoặc dịch vụ đích.

## 7. Quy trình đo có thể lặp lại

Một phép đo hữu ích cần có workload, phạm vi và điều kiện so sánh rõ ràng. Có thể thực hiện theo quy trình sau:

1. **Phân loại công việc:** liệt kê route, operation, consumer, scheduler và batch quan trọng; xác định điểm bắt đầu/kết thúc của từng đơn vị.
2. **Chọn metric:** quyết định đại lượng cần đo cho từng loại tài nguyên và nguồn số liệu tương ứng ở JVM, thư viện pool hoặc container.
3. **Thiết lập baseline:** chạy workload đại diện sau giai đoạn warm-up; ghi nhận throughput, latency, CPU, allocation, live heap, queue và pool ở điều kiện ổn định.
4. **Tăng tải có kiểm soát:** thay đổi request rate, concurrency, kích thước payload hoặc tốc độ enqueue từng bước. Ghi lại thời điểm hệ thống bắt đầu tăng latency, backlog, throttling hoặc lỗi.
5. **Tách nguyên nhân:** so sánh CPU time với wall time; allocation với live heap; queue wait với execution time; connection wait với thời gian truy vấn. Các cặp này giúp phân biệt tính toán nặng, chờ tài nguyên và giữ bộ nhớ.
6. **Tính chi phí đơn vị:** dùng cùng cửa sổ đo và mẫu số phù hợp; tách request, task và batch; ghi rõ phần overhead dùng chung chưa quy kết được.
7. **Đặt ngân sách và kiểm chứng:** thử lại ở tải mục tiêu và tải đỉnh, xác nhận giới hạn pool/queue, timeout, headroom và hành vi khi quá tải.
8. **Theo dõi theo thời gian:** so sánh metric sau mỗi thay đổi lớn về code, cấu hình, JVM, giới hạn container hoặc mix workload.

Trong load test, nên có warm-up để JIT, cache và connection pool đi vào trạng thái ổn định. Dùng cùng dữ liệu và cùng tỷ lệ request khi so sánh hai phiên bản. Ghi rõ cấu hình CPU/memory limit của container, số replica, JVM flags, phiên bản runtime và trạng thái hệ thống phụ thuộc; nếu các yếu tố này khác nhau, kết quả có thể không so sánh trực tiếp được.

## 8. Đọc tín hiệu để tìm điểm nghẽn và rò rỉ

Các metric cần được đọc theo quan hệ với nhau, không nên xem từng con số riêng lẻ.

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Wall time tăng nhưng CPU time/request ổn định | Chờ network, database, lock, connection pool hoặc scheduler |
| CPU time/request tăng cùng allocation/request | Thuật toán hoặc cấu trúc dữ liệu tạo nhiều object; serialization hoặc mapping tốn kém |
| CPU usage cao, CPU throttling tăng và latency tăng | Container chạm quota hoặc thiếu headroom CPU |
| Allocation rate cao, GC thường xuyên nhưng live heap sau GC ổn định | Áp lực cấp phát và chi phí GC; chưa đủ bằng chứng để kết luận memory leak |
| Live heap sau GC tăng qua nhiều chu kỳ tải tương đương | Object bị giữ lại, cache không giới hạn, listener/reference hoặc queue tích tụ |
| Heap ổn định nhưng RSS tăng | Direct buffer, metaspace, native allocation, thread stack hoặc thư viện native |
| Queue depth và tuổi task tăng trong khi worker bận | Tốc độ tạo việc vượt tốc độ xử lý; cần xem CPU, pool hoặc dependency bị nghẽn |
| Connection pending tăng và thời gian acquire tăng | Pool cạn, connection bị giữ quá lâu hoặc hệ thống đích xử lý chậm |
| Thread count tăng liên tục hoặc nhiều thread blocked | Tạo thread không kiểm soát, deadlock, lock contention hoặc tác vụ chờ kéo dài |
| File descriptor/socket tăng sau khi tải giảm | Có thể thiếu đóng tài nguyên hoặc connection được giữ lâu hơn dự kiến |

Muốn xác nhận leak, cần quan sát qua nhiều chu kỳ với workload tương đương và trạng thái hệ thống tương đương. Một lần heap tăng trong giờ cao điểm không đủ để kết luận rò rỉ. Tương tự, pool đầy trong một khoảng ngắn có thể là hành vi bình thường nếu queue và latency vẫn nằm trong ngân sách.

## 9. Dashboard và cảnh báo

Dashboard nên cho phép chuyển từ tổng quan runtime xuống từng nhóm công việc. Một bố cục thực dụng gồm:

- **Tải và chất lượng dịch vụ:** request/s, task/s, batch size, success/failure, latency p50/p95/p99 và timeout.
- **Chi phí đơn vị:** CPU seconds/request, allocation bytes/request, CPU seconds/task, allocation bytes/task và byte/item.
- **Mức sử dụng runtime:** CPU usage/throttling, heap và live heap sau GC, allocation rate, GC pause, direct buffer, RSS, thread count.
- **Mức bão hòa:** executor active/queue/rejected, connection active/idle/pending/acquire wait, queue depth và tuổi task lâu nhất, file descriptor/socket.
- **Phân nhóm:** route template, task type, batch type và kết quả với tập nhãn có cardinality giới hạn.

Đặt cảnh báo theo triệu chứng và ngân sách: latency vượt ngưỡng, queue age tăng liên tục, pool pending kéo dài, tỷ lệ timeout/rejection tăng, CPU throttling cao hoặc bộ nhớ tiến sát giới hạn container. Không cảnh báo chỉ vì heap usage vượt một tỷ lệ cố định nếu GC vẫn thu hồi tốt và live heap ổn định. Ngược lại, một queue nhỏ nhưng có tuổi phần tử tăng liên tục vẫn có thể là dấu hiệu nghiêm trọng.

Nên dùng cửa sổ đủ dài để tránh nhiễu ngắn hạn, nhưng đủ ngắn để phát hiện backlog và saturation trước khi hết tài nguyên. Với cảnh báo dựa trên p95/p99, cần đủ số mẫu; khi lưu lượng thấp, kết hợp thêm timeout, queue age hoặc lỗi để tránh diễn giải percentile từ quá ít request.

## 10. Những sai lầm thường gặp

1. **Chia CPU tổng cho request mà quên tác vụ nền:** kết quả bị gán quá nhiều chi phí cho request. Tách consumer/scheduler hoặc công bố rõ đây là chi phí trung bình toàn tiến trình.
2. **Dùng wall time làm CPU time:** thời gian chờ I/O có thể chiếm phần lớn request; cần đo riêng CPU và các khoảng chờ.
3. **Coi heap delta trước/sau request là allocation:** GC và object dùng chung khiến phép trừ snapshot không phản ánh lượng cấp phát của request.
4. **Chỉ xem trung bình:** một nhóm request lớn hoặc chậm có thể bị che khuất. Dùng histogram, p95/p99 và phân nhóm theo loại công việc.
5. **Đếm task enqueue thay cho task hoàn tất:** mẫu số không cùng phạm vi với CPU/allocation của worker; phải xác định rõ đang đo chi phí mỗi lần thử hay mỗi công việc hoàn tất.
6. **Tính trùng công việc bất đồng bộ:** request và consumer cùng ghi nhận một chi phí ở hai cấp khác nhau. Giữ quan hệ trace nhưng chỉ cộng chi phí mỗi giai đoạn một lần.
7. **Dùng nhãn có cardinality cao:** ID người dùng, URL đầy đủ hoặc task ID làm metric tăng nhanh và gây áp lực lên hệ thống giám sát.
8. **Bỏ qua giới hạn container:** JVM có thể còn heap nhưng container đã gần chạm memory limit; CPU quota cũng có thể làm giảm năng lực thực thi dù host còn CPU.
9. **Bỏ qua chi phí của phép đo:** profiler, tracing và metric quá chi tiết có thể làm tăng CPU, allocation hoặc dung lượng telemetry. Cần kiểm tra overhead và dùng sampling phù hợp.
10. **Tăng pool để xử lý mọi dạng nghẽn:** pool lớn hơn có thể làm tăng thread, socket và tải lên hệ thống đích. Trước khi tăng giới hạn, xác định tài nguyên nào đang thực sự bão hòa.

## 11. Tiêu chí hoàn thành một bộ đo

Một bộ đo có thể dùng để lập ngân sách khi đáp ứng các điều kiện sau:

- Mỗi request và task type quan trọng có ranh giới đo và bộ đếm số lượng rõ ràng.
- Có latency distribution, CPU time hoặc CPU cost ước lượng, và allocation/memory metric phù hợp với loại công việc.
- Request đồng bộ, task nền, retry và batch có mẫu số riêng; overhead dùng chung được ghi nhận minh bạch.
- Queue, executor, connection pool, buffer, socket/file và container đều có metric bão hòa cần thiết.
- Nhãn metric có cardinality giới hạn; dữ liệu chi tiết được tra cứu qua trace/log.
- Baseline được đo trong workload đại diện, có warm-up và cấu hình runtime/container được ghi lại.
- Ngân sách được kiểm chứng ở tải mục tiêu và tải đỉnh, có headroom và hành vi quá tải rõ ràng.
- Dashboard/cảnh báo giúp nhận ra latency, saturation, backlog và xu hướng bộ nhớ tăng trước khi xảy ra sự cố.

Đo tài nguyên theo request và tác vụ nền tạo ra mối liên hệ định lượng giữa hành vi ứng dụng và năng lực runtime. Khi ranh giới công việc rõ, metric có đơn vị nhất quán và phần tài nguyên dùng chung được xử lý minh bạch, nhóm phát triển có thể xác định route hoặc worker nào đang tốn kém, dự báo nhu cầu CPU/bộ nhớ, giới hạn queue và pool hợp lý, đồng thời phát hiện nghẽn hoặc rò rỉ sớm hơn.
