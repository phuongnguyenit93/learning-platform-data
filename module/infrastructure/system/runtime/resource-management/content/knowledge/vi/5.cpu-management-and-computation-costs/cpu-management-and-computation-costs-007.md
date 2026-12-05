# Chi phí context switch khi số thread vượt nhu cầu xử lý

Trong ứng dụng đa luồng, nhiều thread có thể cùng sẵn sàng chạy trong khi số CPU mà ứng dụng được cấp lại hữu hạn. Khi số thread đang runnable vượt số CPU có thể chạy chúng tại cùng một thời điểm, bộ lập lịch phải luân phiên cho các thread sử dụng CPU. Mỗi lần chuyển CPU từ một thread sang thread khác có chi phí lưu và khôi phục trạng thái thực thi, chạy logic lập lịch và có thể làm giảm hiệu quả của cache CPU.

Context switch là cần thiết để hệ điều hành chia sẻ CPU giữa nhiều công việc. Vấn đề xuất hiện khi ứng dụng tạo quá nhiều thread cùng tranh CPU: thời gian dành cho lập lịch và chuyển đổi tăng, cache locality giảm, tranh chấp lock nặng hơn và thông lượng có thể không tăng dù số thread tăng. Độ trễ, đặc biệt là p95 và p99, cũng có thể xấu đi.

Bài học này tập trung vào chi phí context switch khi số thread vượt nhu cầu xử lý. Nội dung giúp người học phân biệt số thread với số thread thực sự runnable, hiểu chi phí trực tiếp và gián tiếp, chọn concurrency phù hợp cho tác vụ CPU-bound và I/O-bound, đồng thời đo lường để xác định điểm bão hòa thay vì đoán cấu hình.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích context switch ở cấp hệ điều hành và phân biệt nó với chuyển đổi giữa các tác vụ do runtime quản lý.
- Phân biệt tổng số thread, số thread runnable và số CPU hiệu dụng.
- Mô tả chi phí trực tiếp, chi phí gián tiếp và tác động của oversubscription.
- Ước lượng số worker ban đầu cho tác vụ CPU-bound và I/O-bound.
- Cấu hình thread pool có giới hạn, queue có giới hạn và chính sách từ chối phù hợp.
- Hiểu vì sao virtual thread giúp giảm chi phí quản lý nhiều tác vụ blocking nhưng không làm tăng năng lực CPU.
- Đo context switch, run queue, CPU throttling, throughput và tail latency để tìm cấu hình phù hợp.

## 1. Context switch là gì?

Context switch (chuyển ngữ cảnh) là quá trình CPU ngừng thực thi một thread và chuyển sang thực thi một thread khác. Để thread có thể tiếp tục đúng vị trí sau này, hệ thống phải bảo toàn và khôi phục trạng thái cần thiết của quá trình thực thi.

Trạng thái có thể bao gồm:

- Program counter hoặc instruction pointer, cho biết lệnh tiếp theo cần thực hiện.
- Các thanh ghi CPU và trạng thái bộ xử lý liên quan.
- Stack pointer và trạng thái stack của thread.
- Thông tin lập lịch, trạng thái thread và dữ liệu quản lý của kernel.
- Thông tin không gian địa chỉ khi chuyển giữa các process khác nhau.

Trên hệ điều hành có preemptive scheduling, kernel có thể tạm dừng một thread đang chạy để thread khác được sử dụng CPU. Điều này có thể xảy ra khi hết quantum, khi một thread có mức ưu tiên cao hơn trở nên runnable hoặc khi hệ thống cần cân bằng tải. Thread cũng có thể nhường CPU khi chờ I/O, lock, timer hoặc một sự kiện khác.

Context switch giữa hai thread trong cùng process thường không cần thay đổi toàn bộ không gian địa chỉ như khi chuyển process. Tuy vậy, kernel vẫn phải chuyển trạng thái thực thi và bộ lập lịch vẫn phải chọn thread tiếp theo. Vì thế, chuyển giữa thread cùng process thường nhẹ hơn chuyển process, nhưng không miễn phí.

Cần phân biệt context switch với một lần chuyển từ user mode sang kernel mode. Một system call hoặc interrupt có thể làm CPU vào kernel mode rồi quay lại cùng thread mà không chuyển sang thread khác. Ngược lại, một lần chuyển thread có thể diễn ra trong quá trình xử lý interrupt hoặc kernel scheduling. Không phải mọi lần vào kernel đều là context switch.

## 2. Vì sao context switch xảy ra?

Các nguyên nhân phổ biến gồm:

1. **Preemption:** thread đang chạy bị tạm dừng để scheduler cấp CPU cho thread khác.
2. **Blocking:** thread chờ I/O, lock, condition, semaphore, timer hoặc một sự kiện nên không thể tiếp tục chạy.
3. **Wake-up:** một thread đang chờ trở nên runnable và cạnh tranh CPU với các thread khác.
4. **Yield:** thread chủ động nhường CPU.
5. **Interrupt và kernel scheduling:** hoạt động của kernel có thể dẫn đến quyết định chuyển thread nếu có thread khác cần chạy.

Không phải mọi lần block đều gây chuyển sang một thread khác ngay lập tức; scheduler có thể chọn một thread runnable khác hoặc CPU có thể tạm thời không có việc phù hợp. Tương tự, một lần timer interrupt không nhất thiết làm thay đổi thread đang chạy.

Một thread Java ở trạng thái BLOCKED hoặc WAITING thường không liên tục chiếm CPU để chạy mã ứng dụng. BLOCKED trong Java có nghĩa là đang chờ vào intrinsic monitor; WAITING hoặc TIMED_WAITING có thể là chờ condition, semaphore, future hoặc timer. Blocking I/O có thể vẫn được hiển thị là RUNNABLE trong Java Thread.State dù native thread đang chờ trong kernel. Khi điều kiện chờ được đáp ứng, thread trở lại trạng thái có thể chạy và phải cạnh tranh CPU. Do đó, tổng số thread trong JVM không phải là con số đủ để kết luận có oversubscription.

### Phân biệt tổng số thread và runnable thread

| Khái niệm | Ý nghĩa | Liên hệ với context switch |
|---|---|---|
| Tổng số thread | Tất cả thread đang tồn tại trong process/JVM | Có thể lớn nhưng nhiều thread đang ngủ hoặc chờ |
| Running thread | Thread đang thực thi trên một CPU tại thời điểm quan sát | Số lượng đồng thời bị giới hạn bởi CPU được cấp |
| Runnable thread | Thread sẵn sàng chạy hoặc đang chạy, đang cạnh tranh CPU | Đây là nhóm trực tiếp tạo áp lực lên scheduler |
| Blocked/Waiting thread | Thread đang chờ lock, I/O, condition hoặc sự kiện | Thường không tiêu thụ CPU khi chờ, nhưng có thể tạo burst runnable khi được đánh thức |
| CPU hiệu dụng | Năng lực CPU thực tế mà process/container được sử dụng | Giới hạn số thread có thể chạy đồng thời |

Một server có 500 thread nhưng chỉ 8 thread runnable và phần còn lại đang chờ I/O có thể không bị oversubscription CPU. Ngược lại, một chương trình có 40 thread liên tục tính toán trên container chỉ được cấp 4 CPU sẽ có nhiều runnable thread tranh giành 4 CPU đó.

## 3. CPU hiệu dụng và oversubscription

Oversubscription xảy ra khi số tác vụ muốn chạy đồng thời lớn hơn năng lực CPU có thể cung cấp. Trong ngữ cảnh thread, điều cần quan sát là số thread runnable so với số CPU hiệu dụng, không chỉ số thread được tạo.

Một process có thể bị giới hạn CPU bởi:

- Số logical CPU mà máy chủ có.
- CPU affinity hoặc cpuset được gán cho process/container.
- CPU quota của container hoặc cgroup.
- Giới hạn tài nguyên của môi trường chạy hoặc nền tảng điều phối.
- Các workload khác cùng chia sẻ CPU trên node.

Nếu container có CPU quota tương đương 4 CPU, ứng dụng không nên giả định rằng nó có thể sử dụng toàn bộ CPU vật lý của máy chủ. Một container được gán cpuset rộng nhưng quota thấp vẫn có thể bị throttling khi dùng hết quota trong chu kỳ.

JVM hiện đại thường có khả năng nhận biết giới hạn container và trả về số processor khả dụng qua Runtime.getRuntime().availableProcessors(). Tuy nhiên, cần xác minh phiên bản JDK, cấu hình container và cách nền tảng đặt quota. Với quota phân số hoặc môi trường cấu hình phức tạp, giá trị integer trả về không phải lúc nào cũng diễn tả đầy đủ ngân sách CPU thực tế.

Ví dụ, nếu một container chỉ có ngân sách 4 CPU nhưng ứng dụng tạo 40 thread CPU-bound, nhiều thread sẽ cùng chờ được scheduler cấp CPU. Nếu tăng lên 80 thread, năng lực tính toán tối đa của container vẫn là 4 CPU. Phần tăng thêm chủ yếu làm tăng số tác vụ cạnh tranh và lượng trạng thái cần quản lý.

### Sơ đồ oversubscription

~~~mermaid
flowchart TD
    A[40 thread CPU-bound runnable] --> B[Scheduler]
    B --> C[CPU 1]
    B --> D[CPU 2]
    B --> E[CPU 3]
    B --> F[CPU 4]
    B --> G[Các thread còn lại chờ lượt]
    C --> H[Hết quantum hoặc bị preempt]
    D --> H
    E --> H
    F --> H
    H --> B
~~~

Sơ đồ giả định ứng dụng được cấp 4 CPU và có nhiều thread luôn runnable. Các thread lần lượt được scheduler cấp CPU. Số worker lớn hơn không tạo thêm CPU; chúng chỉ làm tăng số đối tượng cạnh tranh quyền chạy.

## 4. Chi phí trực tiếp của context switch

Một context switch có các chi phí trực tiếp sau:

**Lưu và khôi phục trạng thái.** Kernel lưu trạng thái của thread bị tạm dừng và nạp trạng thái của thread tiếp theo. Số lượng thao tác cụ thể phụ thuộc kiến trúc CPU, kernel và loại chuyển đổi.

**Chạy scheduler.** Kernel phải cập nhật trạng thái runnable, chọn thread tiếp theo, xử lý hàng đợi và các thông tin lập lịch. Khi có nhiều thread runnable, việc quản lý và lựa chọn có thể phức tạp hơn.

**Chuyển đổi chế độ thực thi.** Việc chuyển qua lại giữa user mode và kernel mode có thể nằm trong đường đi của scheduling. Đây không phải toàn bộ chi phí context switch, nhưng là một phần hoạt động liên quan.

**Ảnh hưởng đến pipeline CPU.** CPU có thể phải nạp lại instruction và data cho thread mới. Những trạng thái vi kiến trúc như pipeline, branch predictor và các cache có thể không còn thuận lợi cho công việc tiếp theo.

Không có một con số nanosecond cố định áp dụng cho mọi context switch. Chi phí thay đổi theo kiến trúc, kernel, loại chuyển đổi, trạng thái cache, mức tải và các hoạt động đồng thời. Vì vậy, không nên lấy một con số từ máy khác để nhân với số context switch rồi coi đó là thời gian mất chính xác của ứng dụng.

## 5. Chi phí gián tiếp: cache locality và tranh chấp bộ nhớ

Trong nhiều workload, tác động gián tiếp có thể lớn hơn phần lưu/khôi phục thanh ghi.

### 5.1. Cache locality giảm

CPU có các tầng cache để giữ dữ liệu và instruction thường dùng gần lõi xử lý. Một thread thường có locality nhất định: nó lặp lại trên một tập dữ liệu và mã tương đối ổn định.

Khi CPU chuyển sang thread khác, thread mới có thể cần một tập dữ liệu khác. Cache line mà thread trước sử dụng có thể bị thay thế dần. Khi thread cũ chạy lại, nó có thể phải nạp lại dữ liệu từ cache cấp thấp hơn hoặc RAM. Điều này làm tăng memory latency và giảm số lệnh hoàn thành trên mỗi đơn vị thời gian.

Context switch không nhất thiết xóa toàn bộ cache. Nhiều cache được chia sẻ hoặc vẫn giữ lại dữ liệu hữu ích. Tác động thực tế phụ thuộc working set, mức chia sẻ cache, thời gian xen kẽ và kiến trúc CPU.

### 5.2. TLB và không gian địa chỉ

TLB lưu ánh xạ địa chỉ ảo sang địa chỉ vật lý. Khi chuyển giữa process, thay đổi không gian địa chỉ có thể ảnh hưởng đến TLB và cần cơ chế duy trì tính đúng đắn của ánh xạ. Các CPU hiện đại có thể dùng ASID/PCID hoặc cơ chế tương đương để giảm chi phí flush toàn bộ TLB.

Chuyển giữa thread trong cùng process thường giữ cùng không gian địa chỉ, do đó có thể tránh một phần chi phí này. Tuy nhiên, chuyển thread vẫn có thể ảnh hưởng đến cache và các cấu trúc dữ liệu khác.

### 5.3. Cache line contention và false sharing

Nhiều thread có thể cập nhật các biến khác nhau nhưng nằm trên cùng cache line. Cache coherence phải phối hợp quyền sở hữu cache line giữa các core. Hiện tượng false sharing làm các core liên tục trao đổi cache line dù logic ứng dụng không thực sự chia sẻ cùng một biến.

Khi tăng số thread, tần suất tranh chấp có thể tăng. Trong một số workload, thêm thread làm throughput giảm vì thời gian chờ cache line và đồng bộ tăng.

### 5.4. Lock contention và convoy

Nếu nhiều thread cùng cần một lock, chỉ một số ít hoặc một thread được vào vùng critical section tại một thời điểm. Các thread còn lại có thể block, thức dậy rồi lại tranh lock. Điều này tạo context switch và làm tăng độ trễ.

Lock convoy xảy ra khi nhiều thread nối tiếp nhau chờ một lock hoặc tài nguyên tuần tự. Thread pool lớn không làm vùng critical section chạy song song hơn. Nó có thể làm hàng đợi chờ lock dài thêm và tăng số lần đánh thức/chuyển đổi.

## 6. Vì sao quá nhiều thread có thể làm throughput giảm?

Với CPU hữu hạn, throughput của workload CPU-bound cuối cùng bị giới hạn bởi số chu kỳ CPU có thể sử dụng và lượng công việc mỗi request cần thực hiện. Khi số worker đã đủ để giữ CPU bận, tăng thêm worker không tạo thêm năng lực tính toán.

Các thread runnable bổ sung có thể làm tăng:

- Số lần preemption và context switch.
- Thời gian chờ trong run queue.
- Chi phí lập lịch và quản lý thread.
- Cache miss và memory stall.
- Lock contention, wake-up và context switching qua lại.
- Thread stack memory và áp lực bộ nhớ.
- Độ trễ tail khi một request phải chờ nhiều lượt được cấp CPU.

Điều này giải thích một hiện tượng thường thấy: tăng thread pool từ 4 lên 8 có thể tăng throughput, nhưng tăng từ 32 lên 64 lại không cải thiện hoặc còn làm giảm throughput. Điểm bão hòa phụ thuộc workload và môi trường.

### Ví dụ định tính

Giả sử ứng dụng chạy trên container có 8 CPU hiệu dụng và xử lý tác vụ mã hóa thuần CPU:

| Số worker CPU-bound | CPU có thể chạy đồng thời | Tình trạng có thể gặp |
|---:|---:|---|
| 2 | 2 trong 8 | Có thể chưa tận dụng hết CPU |
| 4 | 4 trong 8 | Có thể tăng throughput |
| 8 | 8 trong 8 | Có thể đạt mức sử dụng CPU cao |
| 16 | 8 trong 8 | 8 worker còn lại thường phải chờ lượt |
| 64 | 8 trong 8 | Run queue và chi phí tranh chấp có thể tăng rõ |

Đây là minh họa về quan hệ năng lực, không phải benchmark. Kết quả thật phụ thuộc thời gian tính toán, memory bandwidth, critical section, GC, quota và các workload khác trên máy.

## 7. Chọn số thread theo loại workload

Không có một con số thread tối ưu cho mọi ứng dụng. Cần phân biệt tác vụ CPU-bound và I/O-bound.

### 7.1. CPU-bound

CPU-bound là tác vụ chủ yếu tiêu thụ CPU, ví dụ nén/giải nén, mã hóa, xử lý ảnh, tính toán số hoặc phân tích dữ liệu trong bộ nhớ.

Một baseline thường dùng là số worker gần với số CPU hiệu dụng. Nếu có 8 CPU hiệu dụng, bắt đầu đo với khoảng 8 worker cho một pool xử lý CPU-bound là lựa chọn hợp lý. Sau đó thử các mức thấp hơn hoặc cao hơn để xem ảnh hưởng của GC, memory bandwidth, lock và các tác vụ nền.

Không nên mặc định rằng thêm một thread luôn giúp tận dụng CPU. Khi mọi core đã bận, thread bổ sung chủ yếu cạnh tranh thời gian chạy.

### 7.2. I/O-bound

I/O-bound là tác vụ thường xuyên chờ database, network, file hoặc dịch vụ khác. Trong thời gian một thread chờ I/O, CPU có thể xử lý công việc khác. Vì vậy, số worker có thể lớn hơn số CPU hiệu dụng mà vẫn có ích.

Một heuristic thường dùng để ước lượng số thread cho workload có thời gian chờ là:

**N_threads ≈ N_CPU × U_CPU × (1 + W/C)**

Trong đó:

- N_CPU là số CPU hiệu dụng.
- U_CPU là mức sử dụng CPU mục tiêu, từ 0 đến 1.
- W là thời gian chờ trung bình của một tác vụ.
- C là thời gian CPU trung bình của tác vụ đó.

Ví dụ, nếu có 8 CPU hiệu dụng, mục tiêu sử dụng CPU là 0,8, mỗi tác vụ tiêu tốn 20 ms CPU và chờ I/O 80 ms, ta có:

**N_threads ≈ 8 × 0,8 × (1 + 80/20) = 32**

Đây là ước lượng ban đầu, không phải cấu hình bắt buộc. Thời gian chờ có thể biến động mạnh; dependency có giới hạn kết nối; queue quá lớn có thể làm request hết deadline. Cần kiểm tra bằng tải thực tế và giới hạn pool phía sau.

Nếu I/O dùng API bất đồng bộ hoặc non-blocking, không cần giữ một platform thread cho mỗi thao tác chờ. Mô hình này có thể xử lý nhiều tác vụ đồng thời với số thread ít hơn, nhưng vẫn cần giới hạn tải và bộ đệm.

### 7.3. So sánh cách chọn concurrency

| Đặc tính | CPU-bound | I/O-bound |
|---|---|---|
| Thời gian CPU | Chiếm phần lớn thời gian | Chỉ chiếm một phần, thường xen kẽ thời gian chờ |
| Baseline worker | Gần số CPU hiệu dụng | Có thể lớn hơn số CPU |
| Rủi ro khi tăng thread | Oversubscription, context switch, cache/lock contention | Cạn connection, queue tăng, downstream quá tải |
| Chỉ số cần xem | CPU utilization, run queue, context switch, throughput | Pool wait, I/O latency, pending request, timeout |
| Hướng tối ưu | Giảm công việc CPU, tăng hiệu quả song song, tránh tranh chấp | Giảm thời gian chờ, dùng async khi phù hợp, giới hạn concurrency |

## 8. Thread pool và hàng đợi có giới hạn

Tạo một thread mới cho mỗi request có thể làm số thread tăng theo lưu lượng và khiến ứng dụng khó kiểm soát. Thread pool tái sử dụng worker, giới hạn số tác vụ chạy đồng thời và cho phép áp dụng chính sách khi hệ thống quá tải.

Với tác vụ CPU-bound, có thể bắt đầu bằng pool có số worker bằng số CPU hiệu dụng và hàng đợi hữu hạn:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    cpuCount,
    cpuCount,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Ví dụ này giả định JDK/runtime nhận biết đúng giới hạn processor của môi trường. Trong container, hãy kiểm tra quota và CPU affinity để xác nhận baseline. Queue 256 chỉ là giá trị minh họa; cần chọn theo tốc độ đến, thời gian xử lý và deadline nghiệp vụ.

Khi pool và queue đầy, AbortPolicy ném RejectedExecutionException. Ứng dụng cần xử lý tình huống từ chối: trả lỗi quá tải, giảm tốc độ nhận request hoặc chuyển sang cơ chế backpressure phù hợp. Không nên bỏ qua exception rồi coi task đã được xử lý.

Shutdown executor có kiểm soát:

~~~java
cpuExecutor.shutdown();

try {
    if (!cpuExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
        cpuExecutor.shutdownNow();
    }
} catch (InterruptedException exception) {
    cpuExecutor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Executor cần thuộc về một component có ownership rõ ràng. Không gọi shutdown từ một request hoặc task chỉ vì công việc của nó đã hoàn thành. Lifecycle manager của ứng dụng hoặc service chịu trách nhiệm dừng nhận task, chờ worker và kết thúc pool.

### Queue không thay thế năng lực xử lý

Một queue hữu hạn hấp thụ dao động ngắn hạn, nhưng không thể sửa tình trạng tốc độ đến liên tục cao hơn tốc độ xử lý. Nếu queue quá lớn, request chờ lâu và có thể hết deadline trước khi được chạy. Nếu queue quá nhỏ, hệ thống từ chối sớm hơn nhưng giữ latency và bộ nhớ dễ kiểm soát hơn.

Cần quan sát queue depth, thời gian chờ, rejected task và deadline. Backpressure hoặc admission control giúp điều chỉnh tốc độ nhận việc theo năng lực xử lý hiện tại.

## 9. Java virtual thread và giới hạn CPU

Virtual thread (được hỗ trợ chính thức từ JDK 21) giúp biểu diễn nhiều tác vụ blocking mà không cần tạo một platform thread cho mỗi tác vụ. JVM scheduler ánh xạ nhiều virtual thread lên một số carrier platform thread. Khi virtual thread thực hiện một thao tác blocking được runtime hỗ trợ, nó có thể tạm nhường carrier để một virtual thread khác chạy.

Điều này giảm chi phí duy trì số lượng lớn thread cho workload I/O-bound. Tuy nhiên:

- Số CPU vật lý hoặc CPU quota không tăng.
- Một tác vụ CPU-bound vẫn cần thời gian chạy trên carrier và cạnh tranh CPU với các tác vụ khác.
- Tạo hàng triệu virtual thread đang runnable cho tác vụ tính toán không làm tăng throughput CPU.
- Tài nguyên downstream như database connection, socket, file descriptor và memory vẫn có giới hạn.
- Cần giới hạn concurrency cho các dependency khan hiếm bằng semaphore hoặc pool thích hợp.

Ví dụ dùng virtual thread cho nhiều tác vụ I/O:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<Response>> futures = new ArrayList<>();

    for (URI uri : uris) {
        futures.add(executor.submit(() -> fetch(uri)));
    }

    for (Future<Response> future : futures) {
        consume(future.get());
    }
}
~~~

Ví dụ minh họa cách tạo một tác vụ virtual thread cho mỗi URI. Trong ứng dụng thực tế, danh sách công việc cần được giới hạn hoặc streaming theo lô; nếu gửi số lượng không giới hạn, ứng dụng vẫn có thể tạo quá nhiều request đồng thời và làm quá tải dependency. Executor này cũng có lifecycle cần được đóng.

Nếu một workload CPU-bound cần xử lý song song, hãy giới hạn số tác vụ tính toán đang chạy gần số CPU hiệu dụng, bất kể chúng dùng platform thread hay virtual thread. Virtual thread thay đổi chi phí quản lý concurrency, không thay đổi ngân sách CPU.

## 10. Dấu hiệu nhận biết oversubscription

Một số dấu hiệu thường gặp:

| Dấu hiệu | Diễn giải có thể có | Cần kiểm tra thêm |
|---|---|---|
| CPU cao, throughput không tăng | CPU đã bão hòa hoặc tác vụ không mở rộng được | Run queue, lock contention, CPU profile |
| Số thread lớn và nhiều thread RUNNABLE | Có thể có nhiều công việc tranh CPU | Phân biệt running/runnable và trạng thái thực tế của OS |
| Context switch tăng cùng với latency | Scheduler hoạt động nhiều hơn hoặc workload có nhiều block/wakeup | Voluntary/involuntary switch, I/O wait, run queue |
| CPU thấp nhưng latency cao | Thread có thể chờ lock, I/O hoặc pool | Thread dump, pool pending, dependency latency |
| CPU throttling tăng | Container dùng hết quota trong chu kỳ | Cgroup CPU stats, quota và period |
| p95/p99 tăng mạnh khi tăng worker | Hàng đợi, tranh chấp hoặc tail latency tăng | Queue wait, lock, GC và dependency |
| GC hoặc memory pressure tăng | Nhiều thread/task tạo thêm object, stack hoặc queue | Heap, allocation rate, native memory, thread count |

Context switch cao không tự động chứng minh oversubscription. Một server I/O-bound có nhiều lần chuyển trạng thái do thread block và wake-up. Cần kết hợp context switch với số runnable thread, run queue, CPU utilization, CPU throttling và latency.

Thread dump của JVM cũng cần được đọc đúng. Trạng thái RUNNABLE trong Thread dump Java không đảm bảo thread đang tiêu thụ CPU tại đúng thời điểm chụp; nó có thể đang runnable hoặc đang chạy, và một số native I/O có cách hiển thị khác. Đối chiếu với OS-level thread metrics hoặc JFR sẽ giúp xác định rõ hơn.

## 11. Đo lường context switch và hiệu năng

Để đánh giá thread pool, cần đo cả hệ điều hành, JVM và ứng dụng.

### 11.1. Chỉ số ở cấp hệ điều hành/container

- Context switches theo thời gian, nếu công cụ cung cấp phân loại voluntary và involuntary.
- Run queue hoặc số task đang chờ CPU.
- CPU utilization theo core và theo process.
- CPU throttling của cgroup/container.
- CPU migrations và cache-related counters nếu cần profiling sâu.
- Số thread/kernel task của process.

Trên Linux, có thể dùng một số công cụ sau nếu chúng đã được cài đặt và được phép chạy:

~~~bash
vmstat 1
pidstat -w -p <PID> 1
pidstat -u -t -p <PID> 1
perf stat -e context-switches,cpu-migrations -p <PID>
~~~

- vmstat hiển thị thông tin hệ thống theo chu kỳ, trong đó có số lần context switch và run queue.
- pidstat -w theo dõi hoạt động chuyển ngữ cảnh của process/thread.
- pidstat -u -t cho biết mức sử dụng CPU theo thread.
- perf stat có thể đếm một số sự kiện phần cứng/kernel nếu quyền hệ thống cho phép; dừng phép đo bằng Ctrl+C sau khoảng thời gian quan sát.

Tên cột và khả năng đo phụ thuộc phiên bản công cụ, kernel, quyền truy cập và môi trường container. Số đếm tuyệt đối cần được chuẩn hóa theo thời gian hoặc số request để so sánh giữa các lần chạy.

### 11.2. Chỉ số JVM

- Số thread hiện tại, số thread peak và trạng thái thread.
- CPU time theo thread khi công cụ hỗ trợ.
- Thread contention và thời gian chờ monitor/lock.
- Allocation rate, GC pause và thời gian GC.
- Queue depth, active worker và rejected task của executor.
- Số tác vụ đang chạy và thời gian chờ trước khi được worker xử lý.

Java Flight Recorder (JFR) có thể cung cấp sự kiện liên quan đến thread park, monitor contention, thread scheduling tùy phiên bản và cấu hình recording. Thread dump qua jcmd hoặc công cụ tương đương giúp xem thread đang chờ gì tại một thời điểm. JFR và thread dump bổ sung cho nhau: JFR cho xu hướng theo thời gian, thread dump là ảnh chụp trạng thái.

### 11.3. Chỉ số ở cấp ứng dụng

- Throughput: request hoặc task hoàn thành mỗi giây.
- Latency: p50, p95 và p99.
- Queue wait time: thời gian task chờ worker.
- Service time: thời gian thực hiện công việc sau khi bắt đầu.
- Rejection rate: tỷ lệ task bị từ chối.
- Error rate và timeout.
- Tỷ lệ CPU sử dụng so với CPU quota được cấp.

Không chỉ xem CPU utilization. Một cấu hình có thể dùng CPU gần 100% nhưng throughput thấp vì lock contention hoặc cache miss. Một cấu hình khác có CPU thấp hơn nhưng tail latency tốt hơn và đáp ứng SLA tốt hơn.

## 12. Quy trình tìm số worker phù hợp

Một quy trình benchmark có thể thực hiện như sau:

1. Xác định workload là CPU-bound, I/O-bound hay hỗn hợp.
2. Xác định số CPU hiệu dụng, quota và CPU affinity của đúng môi trường triển khai.
3. Chọn baseline: gần số CPU hiệu dụng cho CPU-bound; dùng tỷ lệ wait/compute để ước lượng ban đầu cho I/O-bound.
4. Giữ nguyên dữ liệu, tải đầu vào, JVM options, CPU/memory limit và dependency khi so sánh.
5. Chạy warm-up đủ để JVM JIT, cache và connection pool đạt trạng thái ổn định.
6. Thử một dải worker có kiểm soát, ví dụ 1, 2, 4, 8, 12, 16, 24, 32 nếu phù hợp với ngân sách.
7. Ghi throughput, p50/p95/p99, CPU, run queue, context switch, throttling, queue wait, rejection, GC và dependency latency.
8. Lặp lại mỗi cấu hình đủ lâu và nhiều lần để tránh kết luận từ một lần đo nhiễu.
9. Chọn vùng cấu hình có throughput đáp ứng nhu cầu, tail latency đạt mục tiêu và tài nguyên còn khoảng dự phòng.
10. Kiểm tra lại trong điều kiện tải đỉnh, dependency chậm và shutdown.

Benchmark cần tránh thay đổi đồng thời nhiều biến. Nếu vừa tăng thread, vừa tăng queue, vừa thay đổi CPU limit, không thể biết thay đổi nào tạo ra kết quả.

### Đọc kết quả benchmark

| Kết quả khi tăng worker | Diễn giải | Hành động |
|---|---|---|
| Throughput tăng, latency ổn định, CPU còn dư | Chưa khai thác hết khả năng song song | Có thể thử tăng thêm có kiểm soát |
| Throughput gần như không đổi, context switch/run queue tăng | Đã gần hoặc vượt điểm bão hòa | Giảm worker hoặc giảm công việc tranh CPU |
| Throughput giảm, p95/p99 tăng | Oversubscription hoặc contention có thể đang chi phối | Kiểm tra runnable thread, lock, cache và queue |
| CPU thấp, worker chờ nhiều | Có thể đang bị giới hạn bởi I/O hoặc dependency | Kiểm tra pool, timeout, network và database |
| CPU throttling tăng | Nhu cầu CPU vượt quota | Điều chỉnh concurrency hoặc ngân sách CPU theo mục tiêu vận hành |

## 13. Các cách giảm chi phí do quá nhiều thread

**Giới hạn số worker.** Dùng thread pool hoặc executor có concurrency phù hợp với loại workload. Tránh tạo platform thread mới cho mỗi tác vụ CPU-bound.

**Giới hạn queue.** Queue hữu hạn ngăn ứng dụng giữ vô hạn công việc đang chờ. Chọn chính sách từ chối, backpressure hoặc fallback rõ ràng.

**Giảm thời gian CPU mỗi task.** Tối ưu thuật toán, giảm allocation, tránh tính toán lặp và xử lý theo batch khi phù hợp. Giảm công việc thường hiệu quả hơn tăng số worker.

**Giảm lock contention.** Rút ngắn critical section, giảm chia sẻ mutable state, cân nhắc cấu trúc dữ liệu concurrent hoặc partition theo key. Không dùng lock-free nếu chưa chứng minh được lợi ích và tính đúng đắn.

**Tránh nested parallelism không kiểm soát.** Nếu request đã chạy trên pool riêng rồi gọi parallel stream hoặc một executor khác, tổng số tác vụ runnable có thể tăng vượt dự kiến. Cần thống nhất ngân sách concurrency giữa các tầng.

**Tách workload.** Tác vụ CPU-bound, I/O-bound và tác vụ nền có thể cần executor hoặc quota riêng. Điều này giúp một nhóm không chiếm toàn bộ năng lực của nhóm khác.

**Dùng async hoặc virtual thread đúng chỗ.** Với I/O-bound, mô hình non-blocking hoặc virtual thread có thể giảm số platform thread phải chờ. Với CPU-bound, vẫn cần giới hạn số công việc thực thi song song.

**Tôn trọng CPU quota.** Cấu hình dựa trên năng lực thực tế của container, không dựa trên số core vật lý của host nếu ứng dụng không được cấp toàn bộ.

## 14. Ví dụ tổng hợp: API xử lý ảnh

Giả sử một API nhận ảnh, giải mã, thay đổi kích thước và lưu kết quả. Các bước giải mã và biến đổi ảnh chủ yếu CPU-bound, trong khi đọc request và ghi object storage có thể chờ I/O.

Một thiết kế có thể:

1. Dùng admission control để giới hạn số ảnh được xử lý đồng thời.
2. Dùng CPU executor với worker gần số CPU hiệu dụng để giải mã và biến đổi ảnh.
3. Dùng queue hữu hạn để hấp thụ burst ngắn; từ chối sớm khi queue đầy.
4. Dùng I/O executor hoặc API async cho thao tác lưu trữ nếu phù hợp.
5. Giới hạn số kết nối đến object storage và thời gian chờ.
6. Theo dõi CPU time, queue wait, context switch, p95/p99 và thời gian lưu trữ.
7. Đặt giới hạn kích thước ảnh và bộ nhớ buffer để tránh một request tiêu thụ tài nguyên bất thường.

Nếu tăng CPU worker từ 8 lên 64 trên container 8 CPU, 56 worker bổ sung không làm ảnh được xử lý song song trên 56 CPU mới. Chúng có thể làm run queue dài hơn, tăng context switch và làm thao tác I/O hoặc request khác chờ lâu hơn. Nếu CPU worker chỉ có 4 trong khi 8 CPU còn dư, tăng lên gần 8 có thể cải thiện throughput. Kết quả cần được xác nhận bằng benchmark cùng quota và cùng tải.

## 15. Checklist rà soát cấu hình thread

- [ ] Đã xác định workload CPU-bound, I/O-bound hay hỗn hợp.
- [ ] Số CPU hiệu dụng được lấy từ đúng môi trường triển khai và đã đối chiếu quota/cpuset.
- [ ] Đã phân biệt tổng thread với số thread runnable.
- [ ] CPU executor có số worker hữu hạn.
- [ ] Queue có giới hạn và chính sách từ chối được xử lý.
- [ ] Không có nested parallelism làm tổng concurrency vượt ngân sách.
- [ ] Virtual thread được dùng cho workload phù hợp và vẫn có giới hạn downstream.
- [ ] Metrics có context switch, run queue, CPU throttling, thread state và queue wait.
- [ ] Throughput và p95/p99 được đo cùng với CPU utilization.
- [ ] Benchmark được chạy với cùng workload và cùng giới hạn tài nguyên.
- [ ] Cấu hình vẫn ổn định khi tải đỉnh, dependency chậm và shutdown.

## Kết luận

Context switch là cơ chế cần thiết để hệ điều hành chia sẻ CPU giữa các thread. Khi số thread runnable vượt năng lực CPU hiệu dụng, ứng dụng có thể chịu thêm chi phí lưu/khôi phục trạng thái, lập lịch, cache locality, lock contention và thời gian chờ run queue. Tổng số thread lớn chưa đủ để kết luận oversubscription; cần quan sát số thread runnable và CPU thực tế được cấp.

Với tác vụ CPU-bound, số worker gần số CPU hiệu dụng là baseline hợp lý để benchmark. Với tác vụ I/O-bound, có thể cần concurrency cao hơn vì thread thường chờ, nhưng phải tính đến giới hạn pool và dịch vụ phụ thuộc. Thread pool hữu hạn, queue có giới hạn, backpressure và đo lường throughput cùng tail latency giúp tìm điểm cân bằng. Virtual thread giảm chi phí quản lý nhiều tác vụ blocking, nhưng không tạo thêm năng lực CPU.

