# Theo dõi số thread, trạng thái thread và mức tăng qua thời gian

Số thread của JVM là một chỉ số quan trọng khi quản lý tài nguyên runtime. Một ứng dụng có thể tăng số thread do tải cao, do thread pool mở rộng, do task bị kẹt hoặc do code tạo thread nhưng không dừng chúng. Chỉ nhìn số thread tại một thời điểm không đủ để phân biệt những trường hợp này. Cần theo dõi cả trạng thái, tốc độ tạo thread, mức tăng qua thời gian, workload và giới hạn của hệ điều hành/container.

Một thread count cao chưa chắc là lỗi. Nhiều worker đang WAITING trong pool có thể là trạng thái bình thường. Ngược lại, thread count chỉ tăng vài thread mỗi phút nhưng không giảm sau khi request hoàn tất có thể là dấu hiệu thread leak. Cần quan sát xu hướng qua nhiều chu kỳ tải, so sánh với baseline và xác định nhóm thread nào đang tăng.

Bài học này trình bày cách đo số platform thread và trạng thái thread bằng JVM, theo dõi pool và OS-level metrics, xây dựng chuỗi thời gian, nhận diện thread growth bất thường và điều tra bằng thread dump/JFR. Nội dung đặt trong phạm vi quản lý CPU, heap, native stack, thread, file, socket, connection pool và bộ đệm của ứng dụng runtime.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thread count hiện tại, peak count, tổng số thread đã start và tốc độ thread churn.
- Thu thập trạng thái Java thread và hiểu giới hạn của từng trạng thái.
- Theo dõi số worker, active task, queue và task completion của executor.
- So sánh số platform thread của JVM với số native thread ở hệ điều hành.
- Thiết kế metrics theo thời gian, baseline và ngưỡng cảnh báo phù hợp.
- Phân biệt thread growth bình thường, thread pool mở rộng, thread churn và thread leak.
- Kết hợp thread dump, JFR, ThreadMXBean và OS/container metrics để tìm nguyên nhân.
- Theo dõi riêng virtual thread khi ứng dụng sử dụng mô hình thread này.
- Đánh giá tác động của thread count đến native memory, CPU, context switch và pids limit.

## 1. Những đại lượng cần theo dõi

Không nên gom mọi thông tin thành một chỉ số “số thread”. Có nhiều đại lượng trả lời các câu hỏi khác nhau.

| Đại lượng | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Current thread count | Số thread đang sống tại thời điểm đo | JVM đang có bao nhiêu platform thread? |
| Peak thread count | Số thread sống cao nhất kể từ khi JVM start hoặc reset peak | Mức cao nhất từng đạt là bao nhiêu? |
| Total started thread count | Tổng số thread đã được start kể từ khi JVM start | Thread được tạo mới nhanh hay chậm? |
| Thread state distribution | Số thread theo NEW/RUNNABLE/BLOCKED/WAITING/TIMED_WAITING/TERMINATED ở phạm vi quan sát | Thread đang chạy, chờ lock hay chờ sự kiện? |
| Thread creation rate | Số thread start trong một đơn vị thời gian | Có hiện tượng tạo thread liên tục không? |
| Thread pool size | Số worker của một executor | Pool đang giữ bao nhiêu worker? |
| Active worker count | Số worker đang thực hiện task | Có bao nhiêu worker đang bận? |
| Queue depth | Số task đang chờ worker | Công việc đến có nhanh hơn khả năng xử lý không? |
| OS task/thread count | Số native thread/task hệ điều hành nhìn thấy | JVM có bao nhiêu native thread và giới hạn OS còn bao xa? |
| Thread CPU time | CPU time của thread trong một khoảng đo | Thread nào thực sự tiêu thụ CPU? |

Một số đại lượng là snapshot, một số là counter tích lũy, một số là gauge của pool. Phải phân biệt chúng khi thiết kế metrics và tính tốc độ tăng.

### Current count và peak count

Current count cho biết số thread còn sống tại thời điểm lấy mẫu. Peak count là high-water mark kể từ khi JVM khởi động hoặc lần reset peak gần nhất. Peak không giảm khi thread kết thúc, nên không thể dùng nó để kết luận số thread hiện tại đang cao.

### Total started và thread churn

Total started thread count là counter tích lũy. Lấy chênh lệch giữa hai lần đo để ước lượng số thread mới được start trong khoảng thời gian:

**Thread starts per second = (totalStarted(t2) − totalStarted(t1)) / (t2 − t1)**

Nếu current count ổn định nhưng total started tăng nhanh, ứng dụng có thể đang tạo và kết thúc nhiều thread liên tục. Đây là thread churn. Churn có thể gây overhead tạo native thread, stack allocation, scheduler và GC dù số thread đồng thời không tăng.

ThreadMXBean không cung cấp một counter tổng số thread đã kết thúc tương ứng. Có thể quan sát thread start/end qua JFR hoặc instrumentation riêng nếu cần số liệu chính xác hơn.

Total started là counter tích lũy theo vòng đời JVM. Khi process restart, counter bắt đầu lại; hệ thống monitoring cần nhận diện reset/counter decrease thay vì tính delta âm như một tốc độ tạo thread hợp lệ. Nếu peak count được reset bằng resetPeakThreadCount(), cần ghi nhận sự kiện reset để không hiểu nhầm đường biểu diễn.

## 2. Các trạng thái Java thread và ý nghĩa vận hành

Java định nghĩa các trạng thái trong Thread.State. Trạng thái này mô tả góc nhìn của JVM về thread, không phải bản đồ một-một với trạng thái kernel.

| Trạng thái | Ý nghĩa | Cách diễn giải khi giám sát |
|---|---|---|
| NEW | Thread object đã tạo nhưng chưa start | Thường không xuất hiện trong danh sách live thread của ThreadMXBean |
| RUNNABLE | Đang chạy hoặc sẵn sàng chạy | Cần xem CPU time và stack; không đồng nghĩa luôn đang dùng CPU |
| BLOCKED | Đang chờ lấy intrinsic monitor | Nhiều thread BLOCKED trên cùng lock có thể cho thấy monitor contention |
| WAITING | Chờ một sự kiện không có timeout | Có thể là worker rảnh, chờ queue, latch hoặc park |
| TIMED_WAITING | Chờ có timeout | Có thể là sleep, timed wait, timed park hoặc chờ có giới hạn |
| TERMINATED | run() đã kết thúc | Không còn là live thread; thread dump thường không liệt kê thread đã kết thúc |

Một thread RUNNABLE có thể đang chạy trên CPU hoặc đã sẵn sàng nhưng đang chờ scheduler. Một thread BLOCKED thường đang chờ intrinsic monitor. ReentrantLock/AQS thường park waiter và có thể hiển thị WAITING hoặc TIMED_WAITING. Một số native I/O có thể vẫn hiển thị RUNNABLE ở Java dù thread đang chờ trong kernel.

Vì vậy, state distribution cần được kết hợp với:

- CPU utilization và thread CPU time.
- Stack trace.
- Lock owner và thời gian chờ.
- Executor active count và queue depth.
- OS-level thread state hoặc scheduling metrics nếu cần.

### WAITING không mặc định là bất thường

Một thread pool có 100 worker nhưng chỉ 5 task đang chạy có thể có 95 worker chờ queue. Đây có thể là trạng thái bình thường. Cần xem pool được cấu hình ra sao và worker có thực sự idle hay bị kẹt ở dependency.

Nếu số thread WAITING tăng cùng với queue depth và thời gian xử lý, có thể hệ thống có nhiều worker đang chờ một lock, semaphore hoặc tài nguyên chung. Stack trace sẽ giúp phân biệt chờ queue bình thường với chờ tài nguyên bị nghẽn.

## 3. Đo thread bằng ThreadMXBean

Java cung cấp ThreadMXBean trong package java.lang.management. Bean này cho phép lấy số platform thread hiện tại, peak count, tổng số thread đã start và thông tin trạng thái của các thread sống.

Ví dụ lấy các bộ đếm chính:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadMetrics {
    private final ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

    public void report() {
        int current = bean.getThreadCount();
        int peak = bean.getPeakThreadCount();
        long totalStarted = bean.getTotalStartedThreadCount();

        System.out.printf(
            "current=%d, peak=%d, totalStarted=%d%n",
            current, peak, totalStarted
        );
    }
}
~~~

Các phương thức có ý nghĩa:

- getThreadCount(): số platform thread đang sống tại thời điểm gọi.
- getPeakThreadCount(): số platform thread sống lớn nhất kể từ khi JVM start hoặc reset peak.
- getTotalStartedThreadCount(): tổng số platform thread đã được start kể từ khi JVM start.
- getAllThreadIds(): ID của các platform thread đang sống tại thời điểm gọi.
- getThreadInfo(...): thông tin trạng thái, stack và lock của thread theo ID.

ThreadMXBean quản lý platform thread. Không dùng getThreadCount() như tổng số virtual thread trong ứng dụng. Nếu ứng dụng sử dụng virtual thread, cần thêm công cụ và instrumentation phù hợp với JDK/runtime, JFR và metrics ở tầng ứng dụng.

### Lấy phân bố trạng thái

Có thể lấy danh sách ID, lấy ThreadInfo và đếm theo Thread.State:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.EnumMap;
import java.util.Map;

public final class ThreadStateSampler {
    private final ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

    public Map<Thread.State, Integer> sample() {
        long[] ids = bean.getAllThreadIds();
        ThreadInfo[] infos = bean.getThreadInfo(ids, 0);

        Map<Thread.State, Integer> counts =
            new EnumMap<>(Thread.State.class);

        for (Thread.State state : Thread.State.values()) {
            counts.put(state, 0);
        }

        for (ThreadInfo info : infos) {
            if (info != null) {
                Thread.State state = info.getThreadState();
                counts.merge(state, 1, Integer::sum);
            }
        }
        return counts;
    }
}
~~~

Thread có thể kết thúc giữa lúc lấy ID và lúc lấy ThreadInfo, vì vậy phần tử tương ứng có thể null. Số đếm trạng thái có thể lệch nhẹ so với getThreadCount() do snapshot không diễn ra nguyên tử. Đây là metrics quan sát, không phải một giao dịch snapshot đồng bộ tuyệt đối.

ThreadInfo với maxDepth bằng 0 không lấy stack trace đầy đủ, giúp giảm dữ liệu khi chỉ cần đếm trạng thái. Khi điều tra, có thể lấy stack trace sâu hơn hoặc dùng thread dump riêng.

Không nên export tên hoặc ID của từng thread thành label metrics có cardinality không giới hạn. Dùng phân nhóm ổn định như component, executor name, worker role hoặc thread-name prefix; chi tiết từng thread nên nằm trong diagnostic snapshot hoặc log.

## 4. Đo tốc độ tạo thread và nhận diện thread churn

Current count có thể ổn định trong khi ứng dụng tạo và kết thúc thread liên tục. Để nhận diện, cần theo dõi total started qua thời gian.

Ví dụ:

| Thời điểm | Current | Peak | Total started |
|---|---:|---:|---:|
| T0 | 80 | 100 | 1.200 |
| T1 | 82 | 100 | 1.500 |
| T2 | 81 | 100 | 1.800 |
| T3 | 83 | 100 | 2.100 |

Current count gần như ổn định, nhưng mỗi khoảng đo có thêm 300 thread được start. Điều này gợi ý churn. Cần tìm code tạo thread theo request, executor tạo worker liên tục, task scheduler hoặc thư viện mở thread ngắn hạn.

Tốc độ tạo thread trong khoảng T0 đến T1:

**(1.500 − 1.200) / thời gian khoảng đo**

Nếu khoảng đo là 60 giây, tốc độ là 5 thread/giây. Con số này chỉ là ví dụ. Không có ngưỡng chung cho mọi ứng dụng; cần so với baseline và thiết kế pool.

### Thread growth và thread churn khác nhau

- **Thread growth:** current count tăng qua thời gian và không trở về baseline.
- **Thread churn:** total started tăng nhanh nhưng current count có thể ổn định do thread cũ kết thúc.
- **Thread pool warm-up:** pool tăng worker đến core/max size rồi ổn định.
- **Thread leak:** thread sống vượt quá vòng đời mong muốn, thường do không dừng worker, executor hoặc thread giữ task không kết thúc.

Các mẫu có thể cùng tồn tại. Ví dụ, một ứng dụng vừa tăng thread count do request burst vừa tạo churn do tạo Thread mới theo request.

## 5. Theo dõi thread theo thời gian

Một snapshot chỉ cho biết trạng thái tại một thời điểm. Để thấy xu hướng, cần lấy mẫu định kỳ và gắn timestamp.

Các metrics cơ bản có thể gồm:

- jvm_threads_live_threads: current platform thread count.
- jvm_threads_peak_threads: peak platform thread count.
- jvm_threads_started_total: cumulative platform thread starts.
- Thread state counts: RUNNABLE, BLOCKED, WAITING, TIMED_WAITING.
- Executor pool size, active count, queue size và completed task count.
- Process OS thread count.
- Container pids.current/pids.max nếu dùng Linux cgroup.
- Process CPU, CPU throttling và RSS/native memory.

Tên metric cụ thể phụ thuộc exporter, agent và framework. Hãy kiểm tra mapping thực tế thay vì giả định mọi thư viện dùng đúng tên trên.

### Khoảng lấy mẫu

Chọn chu kỳ đủ nhanh để thấy biến động nhưng không gây overhead lớn. Ví dụ:

- 10–30 giây cho metrics tổng quan trong hệ thống cần phản ứng tương đối nhanh.
- 1–5 phút cho dashboard xu hướng dài hạn.
- Snapshot thread dump/JFR theo sự kiện khi có dấu hiệu bất thường, không nhất thiết lấy liên tục.

Đây chỉ là điểm bắt đầu. Tần suất phù hợp phụ thuộc chi phí instrumentation, số lượng thread, yêu cầu vận hành và khả năng lưu trữ.

### Cùng mốc thời gian

Để phân tích đúng, nên đồng bộ timestamp giữa:

- JVM thread metrics.
- Executor/pool metrics.
- Request rate và latency.
- CPU usage và throttling.
- Container memory và pids.
- GC activity.
- Deployment/restart events.

Nếu thread count tăng cùng thời điểm request rate tăng rồi giảm sau khi tải giảm, đó có thể là phản ứng theo tải. Nếu count tiếp tục tăng trong thời gian idle, cần điều tra lifecycle.

Khi tính start rate hoặc so sánh delta, chỉ lấy mẫu trong cùng một vòng đời JVM. Gắn series với instance/process start time hoặc JVM uptime để phân biệt counter reset do restart với thay đổi thực tế.

## 6. Baseline và ngưỡng cảnh báo

Không có một thread count chuẩn cho mọi JVM. Baseline phụ thuộc:

- JDK và JVM flags.
- Số executor và cấu hình worker.
- Framework, thư viện, GC và JIT.
- CPU/memory quota.
- Số dependency và kết nối.
- Tải nền, scheduled task và background worker.
- Có sử dụng virtual thread hay không.

Nên xây dựng baseline ở trạng thái khởi động ổn định, sau warm-up và sau khi cache/pool đạt mức bình thường.

Một baseline có thể ghi:

| Chỉ số | Giá trị quan sát |
|---|---|
| Current platform threads | 72 |
| Peak platform threads | 96 |
| Total started sau 1 giờ | 310 |
| RUNNABLE | 8 |
| BLOCKED | 1 |
| WAITING | 50 |
| TIMED_WAITING | 13 |
| OS threads | 85 |
| Executor active/max | 6/16 |
| Queue depth | 0 |

Các con số trên là ví dụ. Baseline phải được lấy từ hệ thống thực tế.

### Cảnh báo theo nhiều điều kiện

Không nên cảnh báo chỉ vì current thread count vượt một con số cố định. Có thể kết hợp:

- Current thread count cao hơn baseline trong thời gian liên tục.
- Thread count tăng đều khi request rate không tăng.
- Total started rate cao bất thường.
- OS thread count tiến gần pids limit.
- Native memory/RSS tăng cùng thread count.
- Số BLOCKED tăng và tập trung ở một lock.
- RUNNABLE cao cùng CPU/run queue/throttling.
- Executor active count chạm max và queue tăng.
- Thread count không giảm sau khi workload kết thúc.

Một alert hữu ích cần có thời gian duy trì để tránh cảnh báo do burst ngắn. Ngưỡng nên được hiệu chỉnh theo SLO, headroom và giới hạn thật của container.

## 7. Theo dõi theo executor và thread pool

Tổng thread count của JVM không cho biết pool nào đang tạo ra worker. Với ThreadPoolExecutor, có thể quan sát:

- getPoolSize(): số worker hiện tại trong pool.
- getActiveCount(): số worker đang thực hiện task, là giá trị ước lượng.
- getLargestPoolSize(): số worker lớn nhất pool từng đạt kể từ khi tạo.
- getTaskCount(): tổng số task đã được submit/được pool xử lý theo cách implementation thống kê.
- getCompletedTaskCount(): số task đã hoàn tất.
- getQueue().size(): số task đang chờ trong queue.

Ví dụ:

~~~java
ThreadPoolExecutor executor = ...;

int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int largest = executor.getLargestPoolSize();
long submitted = executor.getTaskCount();
long completed = executor.getCompletedTaskCount();
int queued = executor.getQueue().size();

System.out.printf(
    "pool=%d active=%d largest=%d submitted=%d completed=%d queued=%d%n",
    poolSize, active, largest, submitted, completed, queued
);
~~~

Các giá trị như active count và queue size là snapshot/ước lượng, có thể thay đổi ngay sau khi đọc. Không dùng chúng làm invariant đồng bộ hoặc quyết định nghiệp vụ cần tính nguyên tử.

### Phân tích pool

| Mẫu quan sát | Diễn giải có thể có | Cần kiểm tra |
|---|---|---|
| Pool size tăng rồi ổn định | Pool warm-up hoặc tải tăng | Core/max size và workload |
| Active luôn bằng max, queue tăng | Pool bão hòa | Task duration, dependency latency, rejection |
| Pool size ổn định, completed task tăng | Pool đang tái sử dụng worker bình thường | Throughput và queue wait |
| Pool size tăng liên tục, không giảm | Cấu hình cho phép mở rộng hoặc executor bị tạo lặp | Lifecycle và nơi tạo executor |
| Queue thấp nhưng thread count tăng | Có thể thread ngoài pool hoặc nhiều executor | Thread names, thread dump, registry |
| Active thấp nhưng queue tăng | Có thể worker bị block, pool shutdown hoặc scheduling issue | Stack trace và trạng thái executor |

Nếu dùng nhiều executor, mỗi pool nên có tên và owner rõ ràng. Metrics cần phân biệt pool theo component, nhưng tránh label động theo từng thread hoặc request.

## 8. Đối chiếu JVM thread count với OS thread count

Platform thread trên JVM phổ biến thường ánh xạ một-một với native OS thread. Tuy nhiên, OS thread count của process thường cao hơn số thread nghiệp vụ vì còn có thread GC, JIT compiler, signal handling, runtime, framework và native library.

Trên Linux, có thể kiểm tra:

~~~bash
grep '^Threads:' /proc/<PID>/status
~~~

Liệt kê các task:

~~~bash
ls /proc/<PID>/task
~~~

Xem trạng thái thread:

~~~bash
ps -L -p <PID> -o pid,tid,psr,stat,comm
~~~

Theo dõi context switch theo thread:

~~~bash
pidstat -w -t -p <PID> 1
~~~

Các công cụ và đường dẫn này dành cho Linux. Container có thể mount procfs/cgroup theo cách khác; quyền truy cập cũng phụ thuộc môi trường.

Chênh lệch giữa JVM ThreadMXBean và OS task count không tự động là lỗi. Hãy xem runtime version, thread nội bộ, native libraries và cách công cụ đếm.

### Cgroup pids limit

Trong Linux cgroup, pids controller giới hạn số task được tạo trong cgroup. Với cgroup v2, pids.current cho biết số task hiện tại và pids.max là giới hạn. Đường dẫn thực tế phụ thuộc cgroup hierarchy và mount của container.

Có thể kiểm tra thông tin cgroup của process:

~~~bash
cat /proc/<PID>/cgroup
~~~

Sau đó đọc pids.current và pids.max ở đúng cgroup tương ứng. Không nên giả định hai file luôn nằm ngay dưới /sys/fs/cgroup/ ở mọi môi trường.

Nếu pids.current tiến gần pids.max, ứng dụng có thể không tạo thêm platform thread hoặc process con dù heap còn trống. Cần tính cả task khác trong cùng cgroup theo cách kernel áp dụng.

## 9. Thread dump để hiểu nhóm thread đang tăng

Khi metrics cho thấy thread count hoặc một trạng thái tăng bất thường, lấy thread dump:

~~~bash
jcmd <PID> Thread.print -l
~~~

Thread dump cung cấp:

- Thread name.
- Java Thread.State.
- Stack trace.
- Thông tin monitor/lock trong một số trường hợp.
- Thread group, priority và daemon flag tùy output/JDK.

Nên lấy nhiều dump cách nhau vài giây. So sánh tên, state và stack trace để xem:

- Thread có cùng stack xuất hiện lặp lại không?
- Worker có đang chờ queue bình thường hay chờ dependency?
- Nhiều thread có BLOCKED trên cùng monitor?
- Có thread đang lặp trong cùng method hoặc retry loop?
- Thread nào giữ socket, connection hoặc buffer lâu?
- Thread được tạo từ component nào?

Một dump duy nhất có thể khiến một thread đang xử lý chậm bị hiểu nhầm là thread leak. Nhiều dump cho biết thread có tiến triển hay đứng yên.

### Gom nhóm theo tên thread

Đặt tên thread có quy ước:

~~~java
ThreadFactory factory = runnable -> {
    Thread thread = new Thread(runnable);
    thread.setName("orders-worker-" + sequence.incrementAndGet());
    return thread;
};
~~~

Tên theo prefix giúp lọc thread thuộc component. Có thể nhóm theo:

- orders-worker-*
- http-client-*
- scheduler-*
- database-pool-*
- ForkJoinPool-*

Không nên tạo tên thread chứa request ID hoặc user ID nếu chúng làm tăng cardinality và gây khó quan sát. Định danh chi tiết của request nên nằm trong trace/log.

## 10. JFR và thread start/end events

Java Flight Recorder (JFR) giúp theo dõi hoạt động thread theo thời gian. Tùy phiên bản JDK và cấu hình recording, các sự kiện hữu ích có thể gồm:

- jdk.ThreadStart: thread bắt đầu.
- jdk.ThreadEnd: thread kết thúc.
- jdk.ThreadPark: thread park/chờ.
- jdk.JavaMonitorEnter: chờ lấy intrinsic monitor.
- jdk.JavaMonitorWait: hoạt động Object.wait.
- jdk.ExecutionSample: mẫu stack trace của thread đang thực thi.

Tên, threshold và event settings phụ thuộc JDK. Nếu event bị tắt hoặc threshold không phù hợp, một số hoạt động ngắn có thể không xuất hiện.

Có thể bắt đầu recording có thời hạn:

~~~bash
jcmd <PID> JFR.start name=thread-observation settings=profile duration=120s filename=threads.jfr
~~~

Sau khi recording hoàn tất, mở file trong Java Mission Control để phân tích thread start/end, park, monitor contention và execution samples.

JFR hữu ích để phân biệt:

- Thread được tạo nhiều trong một khoảng thời gian.
- Thread sống lâu bất thường.
- Worker liên tục park/chờ.
- Thread tiêu thụ CPU.
- Monitor contention hoặc task bị block.

Recording có thể có overhead và tạo file chứa stack trace, tên class hoặc dữ liệu nhạy cảm. Chọn cấu hình và thời gian đủ để trả lời câu hỏi điều tra; không bật mọi event ở mức chi tiết cao vô thời hạn nếu chưa đánh giá chi phí.

## 11. Virtual thread và giới hạn của ThreadMXBean

Từ JDK 21, virtual thread là một lựa chọn chính thức để biểu diễn nhiều tác vụ đồng thời. Một JVM có thể có số virtual thread rất lớn trong khi số platform thread/carrier nhỏ hơn nhiều.

ThreadMXBean và các metrics truyền thống của platform thread không phải là bộ đếm tổng cho mọi virtual thread. Vì vậy, khi ứng dụng dùng virtual thread, cần phân biệt:

- Số platform thread/carrier.
- Số virtual thread đang sống hoặc đang hoạt động.
- Số virtual thread đang runnable, parked hoặc chờ I/O.
- Số tác vụ nghiệp vụ đang in-flight.
- Số kết nối và tài nguyên downstream đang được giữ.

Cách quan sát virtual thread phụ thuộc JDK và công cụ. JFR, thread dump hỗ trợ virtual thread, runtime diagnostics và instrumentation ở tầng ứng dụng có thể cung cấp thêm thông tin. Kiểm tra khả năng cụ thể của JDK đang triển khai.

Không nên tạo metric label riêng cho mỗi virtual thread. Hãy đếm theo workload, endpoint, executor/operation type và trạng thái tổng hợp.

Virtual thread giảm chi phí tạo nhiều tác vụ blocking nhưng không tăng năng lực CPU hoặc giới hạn database connection. Một triệu virtual thread có thể vẫn tạo quá nhiều request đồng thời cho dependency nếu không có semaphore, rate limit hoặc admission control.

## 12. Nhận diện các mẫu tăng bất thường

| Mẫu thời gian | Dấu hiệu | Khả năng |
|---|---|---|
| Tăng lúc startup rồi plateau | Current count tăng trong warm-up rồi ổn định | JVM/framework khởi tạo worker nền |
| Tăng theo tải rồi giảm sau tải | Current count biến động cùng request rate | Pool scale theo tải hoặc task ngắn hạn |
| Current count ổn định, total started tăng nhanh | Thread churn | Tạo Thread mới quá thường xuyên |
| Current count tăng đều cả khi idle | Thread growth bất thường | Thread leak, scheduler/task lặp hoặc executor tạo liên tục |
| WAITING tăng nhưng queue rỗng | Worker chờ dependency/condition hoặc task bị kẹt | Cần stack trace |
| BLOCKED tăng trên cùng monitor | Monitor contention | Critical section dài hoặc lock dùng chung |
| RUNNABLE tăng cùng CPU/run queue | Nhiều công việc cạnh tranh CPU | Oversubscription, spin hoặc CPU-bound backlog |
| OS thread count tăng nhưng ThreadMXBean không tăng tương ứng | Thread native ngoài platform thread hoặc runtime/library thread | Kiểm tra JNI/native library và JVM internals |
| Thread count ổn định nhưng pids.current tăng | Task khác trong cgroup hoặc process con tăng | Kiểm tra toàn cgroup |

Một dấu hiệu quan trọng của thread leak là số thread sau mỗi chu kỳ workload không trở lại baseline hoặc plateau được thiết kế. Tuy nhiên, phải xác định worker được giữ lại có chủ đích hay không. Một scheduler hoặc pool có core threads tồn tại lâu dài là bình thường nếu có owner và giới hạn.

## 13. Liên hệ thread count với CPU và memory budget

Thread count không chỉ là một chỉ số concurrency. Mỗi platform thread có thể tiêu thụ native stack và kernel resource; runnable thread còn cạnh tranh CPU.

### Native memory

Ước lượng danh nghĩa cho stack:

**Stack budget ≈ platform thread count × configured stack size**

Đây chỉ là ước lượng reserve/budget, không phải RSS chính xác. Stack có thể chưa được commit hoặc resident toàn bộ. Ngoài stack còn có kernel metadata và runtime overhead.

Nếu thread count tăng 500 lên 1.500, phần native stack budget có thể tăng đáng kể dù heap không thay đổi. Cần theo dõi RSS, NMT và container memory cùng thread count.

### CPU và scheduling

Nếu số thread runnable vượt CPU hiệu dụng, run queue, context switch và latency có thể tăng. Nhưng tổng thread count lớn chưa đủ kết luận oversubscription; nhiều thread có thể đang WAITING hoặc TIMED_WAITING.

Đối chiếu:

- Runnable/CPU time.
- CPU utilization theo process/container.
- Run queue.
- Context switches.
- CPU throttling.
- Throughput và p95/p99 latency.

### Pids và process limit

Container có thể chạm pids limit trước memory limit. Ngược lại, native stack có thể làm memory cạn trước pids limit. Cần theo dõi cả pids.current/pids.max và memory current/limit.

## 14. Quy trình điều tra thread growth

Khi dashboard cho thấy thread count tăng bất thường, thực hiện theo trình tự:

1. **Xác nhận phạm vi:** đúng JVM, PID, container, pod và thời điểm.
2. **So với baseline:** current, peak, total started và tốc độ tăng.
3. **Đối chiếu tải:** request rate, in-flight request, queue depth, deployment và scheduled jobs.
4. **Phân nhóm thread:** theo name prefix, executor, daemon flag và stack trace.
5. **Lấy state distribution:** RUNNABLE, BLOCKED, WAITING và TIMED_WAITING.
6. **Lấy nhiều thread dump:** xem nhóm thread nào lặp lại và chúng đang chờ gì.
7. **Đo OS/container:** native thread count, pids.current/max, CPU, RSS và throttling.
8. **Ghi JFR khi cần:** thread start/end, park, monitor contention và execution sample.
9. **Xác định owner:** component nào tạo thread, ai phải dừng và điều kiện kết thúc là gì.
10. **Sửa và xác minh:** chạy lại workload, quan sát thread count trở về plateau và total started rate phù hợp.

Nếu thread count tăng cùng queue depth, có thể vấn đề là backlog hoặc pool scale. Nếu thread count tăng cả khi idle, tìm task scheduler hoặc code tạo worker không được shutdown. Nếu thread count ổn định nhưng total started tăng nhanh, điều tra churn.

## 15. Ví dụ phân tích một chuỗi thời gian

Giả sử một service xử lý request bằng ba executor. Dashboard ghi nhận:

| Thời điểm | JVM platform threads | Orders active/max | Orders queue | Total started |
|---|---:|---:|---:|---:|
| 09:00 | 90 | 4/16 | 0 | 2.000 |
| 09:05 | 104 | 16/16 | 300 | 2.020 |
| 09:10 | 105 | 16/16 | 850 | 2.040 |
| 09:15 | 105 | 15/16 | 200 | 2.060 |
| 09:30 | 105 | 3/16 | 0 | 2.080 |

Trong ví dụ này, thread count tăng từ 90 lên 105 rồi ổn định. Orders pool đạt max và queue tăng mạnh trong lúc tải cao, sau đó queue giảm khi tải kết thúc. Đây có thể là pool warm-up hoặc pool mở rộng đến max, chưa phải thread leak.

Nếu sau 09:30 current count tiếp tục tăng 105 → 120 → 135 dù request rate và queue bằng 0, cần điều tra các thread mới. Nếu current vẫn 105 nhưng total started tăng 2.080 → 5.000 trong thời gian ngắn, có thể có churn.

Bước tiếp theo là lấy thread dump và nhóm theo thread name. Nếu các thread mới thuộc retry-worker-* hoặc tên tạo theo request, tìm code khởi tạo. Nếu là worker pool đã được cấu hình giữ lâu dài, xác minh pool owner và lifecycle.

## 16. Thiết kế metrics và dashboard

Một dashboard theo dõi thread nên có ít nhất bốn nhóm:

### JVM thread

- Current platform thread count.
- Peak platform thread count.
- Total started thread count.
- Start rate theo phút.
- State distribution.
- Thread CPU time nếu cần.

### Executor/pool

- Pool size và max size.
- Active worker count.
- Queue depth và queue wait time.
- Completed task rate.
- Rejected task count.
- Task duration và shutdown state.

### OS/container

- OS thread count.
- pids.current và pids.max.
- Process RSS/native memory.
- CPU utilization, run queue, context switch.
- CPU throttling.
- Container memory current/limit.

### Ứng dụng

- Request rate và in-flight request.
- p50/p95/p99 latency.
- Timeout/error rate.
- Dependency latency và connection pool pending.
- Deployment/restart event.

Không nên dùng thread ID, request ID hoặc tên thread có sequence làm label metrics. Các nhãn có cardinality cao làm tăng bộ nhớ và tải cho hệ thống monitoring. Dùng label ổn định theo service, pool, component và state; lưu chi tiết thread trong dump hoặc log.

## 17. Alert và ngưỡng cảnh báo

Một alert tốt cần dựa trên xu hướng và headroom, không chỉ một giá trị tức thời.

Có thể thiết kế các điều kiện:

- Current thread count cao hơn baseline trong nhiều chu kỳ.
- Thread count tăng liên tục trong khi request rate không tăng.
- Total started rate vượt baseline trong khoảng thời gian kéo dài.
- pids.current đạt tỷ lệ cao so với pids.max.
- Native memory/RSS tăng cùng thread count.
- Pool active chạm max và queue tăng liên tục.
- Số BLOCKED tăng cùng latency hoặc lock wait.
- Thread count không giảm sau khi tải kết thúc.
- Shutdown duration tăng hoặc worker không kết thúc đúng deadline.

Ví dụ logic cảnh báo:

~~~text
IF live_platform_threads > baseline_threads * 1.5
AND condition persists for 10 minutes
THEN warn

IF pids_current / pids_max > 0.85
AND live_platform_threads is increasing
THEN critical

IF total_started_rate > baseline_start_rate * 3
AND live_thread_count is stable
THEN investigate thread churn
~~~

Các hệ số trong ví dụ chỉ minh họa. Cần hiệu chỉnh theo baseline, giới hạn container, mức tăng tải bình thường và SLO. Không cảnh báo critical chỉ vì peak count từng cao trong quá khứ; peak là high-water mark và có thể không phản ánh trạng thái hiện tại.

## 18. Những lỗi thường gặp khi đo thread

| Lỗi đo lường | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng peak count như current count | Peak không giảm khi thread kết thúc | Theo dõi current riêng |
| Coi total started là thread đang sống | Đây là counter tích lũy | Lấy delta theo thời gian |
| Coi RUNNABLE là đang chạy CPU | RUNNABLE gồm cả runnable và running | Kết hợp CPU time và OS metrics |
| Coi WAITING là leak | Worker rảnh thường chờ queue | So với pool size, queue và stack |
| So JVM thread count với OS task count như phải bằng nhau | OS còn có runtime/native threads | Hiểu phạm vi từng nguồn |
| Chỉ chụp một thread dump | Không biết thread có tiến triển không | Lấy nhiều dump theo thời gian |
| Không phân nhóm thread | Không biết component tạo ra thread | Đặt tên và nhóm theo pool/component |
| Gắn thread ID làm metric label | Cardinality không giới hạn | Dùng aggregate metrics |
| Không theo dõi pids limit | Có thể hết task trước khi hết heap | Theo dõi cgroup pids và OS limits |
| Bỏ qua virtual thread | ThreadMXBean không phải tổng virtual thread | Dùng JFR/runtime/app metrics phù hợp |

## 19. Checklist vận hành

- [ ] Có current, peak và total started thread metrics.
- [ ] Có tốc độ thread start theo thời gian.
- [ ] Có phân bố Java Thread.State.
- [ ] Đã hiểu RUNNABLE không đồng nghĩa đang dùng CPU.
- [ ] Có metrics riêng cho từng executor/pool.
- [ ] Queue depth, active worker và rejected task được theo dõi.
- [ ] Thread name có prefix ổn định theo component.
- [ ] Có thread dump/JFR khi thread count tăng bất thường.
- [ ] Đã đối chiếu JVM count với OS thread count.
- [ ] Có pids.current/pids.max và process/container memory.
- [ ] Có CPU, run queue, context switch và throttling khi cần.
- [ ] Có baseline sau warm-up và ngưỡng theo xu hướng.
- [ ] Không gắn ID động vào metric labels.
- [ ] Virtual thread được theo dõi riêng nếu ứng dụng sử dụng.
- [ ] Có kiểm tra thread count sau khi tải giảm và sau shutdown.
- [ ] Mỗi thread/executor có owner và quy trình kết thúc rõ ràng.

## Kết luận

Theo dõi thread hiệu quả cần kết hợp current count, peak count, total started, state distribution và metrics của executor. Current count cho biết số thread đang sống; total started giúp phát hiện churn; state distribution và thread dump cho biết thread đang làm gì; OS/container metrics cho biết còn bao nhiêu native thread và pids budget.

Một thread count cao có thể bình thường nếu pool được giới hạn và worker đang chờ. Dấu hiệu đáng điều tra là số thread tăng không trở về plateau sau workload, tốc độ tạo thread bất thường, native memory hoặc pids tiến gần giới hạn, hay một nhóm thread cùng chờ lock/dependency. Kết hợp ThreadMXBean, JFR, thread dump và metrics theo thời gian giúp xác định component tạo thread và vòng đời nào chưa được quản lý đúng.

Khi ứng dụng dùng virtual thread, phải tách số platform/carrier thread khỏi số virtual thread và số tác vụ in-flight. Dù dùng loại thread nào, CPU, memory, socket, connection pool và năng lực downstream vẫn hữu hạn. Baseline tốt, metrics có cardinality thấp, queue/concurrency có giới hạn và shutdown có kiểm soát giúp thread budget ổn định trong production.

