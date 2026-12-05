# Phân biệt CPU của tiến trình, của thread và của container

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Khi CPU tăng cao hoặc request chậm, cần xác định chính xác phạm vi đang tiêu thụ CPU: toàn container, một tiến trình hay một thread cụ thể.

Ba phạm vi này liên quan nhưng không thể thay thế cho nhau. CPU của container phản ánh tổng thời gian CPU mà các tác vụ trong cgroup tiêu thụ theo phạm vi cgroup đang đo. CPU của tiến trình là tổng CPU của các thread thuộc tiến trình đó. CPU của thread cho biết một luồng thực thi cụ thể đang tiêu thụ bao nhiêu thời gian CPU. Nhìn nhầm phạm vi có thể dẫn đến kết luận sai, ví dụ cho rằng JVM dùng ít CPU trong khi sidecar đã tiêu thụ hết quota của container, hoặc quy lỗi cho một thread chỉ vì CPU tổng của tiến trình cao.

## 1. Ba phạm vi đo CPU

### CPU của thread

Thread là đơn vị thực thi được scheduler lập lịch. Trong hệ điều hành, mỗi thread có thể được thực thi trên một logical processor tại một thời điểm. CPU time của thread là tổng thời gian thread thực sự chạy trên CPU trong khoảng đo; thời gian thread ngủ, chờ I/O hoặc chờ lock thường không được cộng vào CPU time.

Đo CPU theo thread giúp tìm luồng đang thực hiện nhiều công việc tính toán, ví dụ:

- Thread xử lý request chạy vòng lặp nặng hoặc serialize payload lớn.
- Thread GC hoặc JIT compiler tiêu thụ CPU trong JVM.
- Thread worker xử lý message hoặc job nền.
- Thread scheduler, telemetry hoặc logging thực hiện công việc nền.

Một thread có CPU time thấp nhưng wall-clock time cao thường dành nhiều thời gian chờ. Cần xem trạng thái thread và stack trace để phân biệt chờ I/O, chờ monitor/lock, park, sleep hoặc runnable.

### CPU của tiến trình

Process là một tiến trình đang chạy. Trên Linux, các thread của một tiến trình được biểu diễn dưới dạng task trong cùng thread group. CPU time của process thường là tổng user CPU time và system CPU time của tất cả thread thuộc process đó.

Đối với JVM, process CPU bao gồm nhiều loại thread:

- Thread ứng dụng phục vụ request hoặc job.
- Garbage collector và các thread quản lý bộ nhớ.
- JIT compiler và runtime service thread.
- Thread xử lý network, timer, logging, metrics và framework.

Vì vậy, CPU process của JVM cao không đồng nghĩa một đoạn code nghiệp vụ cụ thể đang nóng. Cần phân rã theo thread hoặc dùng profiler để xác định phần tiêu thụ.

### CPU của container

Container thường được cô lập tài nguyên bằng cgroup. CPU usage của cgroup phản ánh CPU time của các task thuộc phạm vi cgroup theo cách cấu hình kernel/runtime. Nó có thể bao gồm nhiều process trong container, chẳng hạn JVM, process phụ trợ hoặc agent chạy cùng container. Ở cấp Pod, phạm vi cgroup có thể bao gồm nhiều container tùy cấu hình runtime và hệ thống giám sát.

CPU container phải được đọc cùng quota, cpuset và CPU weight:

- **Quota** giới hạn tổng CPU time có thể tiêu thụ trong một chu kỳ.
- **Cpuset** giới hạn tập logical processor mà task được phép chạy.
- **Weight/shares** quyết định trọng số tương đối khi các cgroup cạnh tranh CPU.

Container có thể dùng ít CPU hơn process JVM nếu process không phải workload duy nhất trong phạm vi đo, hoặc metric đang lấy ở một cgroup khác. Cũng có thể CPU container cao hơn JVM vì có sidecar hoặc tiến trình khác trong cùng phạm vi.

## 2. CPU time, wall-clock time và CPU percentage

**CPU time** là thời gian bộ xử lý thực sự thực thi cho task. **Wall-clock time** là thời gian trôi qua theo đồng hồ thực tế. Hai đại lượng này trả lời các câu hỏi khác nhau.

Ví dụ, một thread chạy 200 ms CPU trong khoảng wall-clock 1 giây thì thread đã tiêu thụ 0,2 CPU-second trong cửa sổ đó. Nếu thread chạy liên tục trên một logical processor suốt 1 giây, nó tiêu thụ xấp xỉ 1 CPU-second.

CPU percentage thường được tính từ chênh lệch CPU time giữa hai lần lấy mẫu:

\[
CPU\% = \frac{\Delta CPU\ time}{\Delta wall\ time} \times 100
\]

Theo quy ước một logical processor bận hoàn toàn tương đương 100%, process chạy đồng thời trên hai logical processor có thể hiển thị khoảng 200%. Đây là cách hiển thị phổ biến của nhiều công cụ Linux như `top`, nhưng dashboard khác có thể chuẩn hóa theo tổng CPU host hoặc theo quota container.

Ví dụ trong 10 giây, một process tích lũy 15 CPU-second:

\[
CPU\% = \frac{15}{10} \times 100 = 150\%
\]

Process đã tiêu thụ trung bình tương đương 1,5 logical processor trong cửa sổ đo. Nếu container có quota 2 CPU, mức tiêu thụ đó tương đương 75% quota. Nếu dashboard chuẩn hóa theo 16 logical processor của host, giá trị có thể chỉ khoảng 9,4%. Ba con số có thể cùng mô tả một lượng CPU time nhưng dùng mẫu số khác nhau.

Khi đọc CPU percentage, luôn xác định mẫu số:

| Cách chuẩn hóa | Mẫu số | Cách diễn giải |
|---|---|---|
| Theo một logical processor | 1 CPU-second mỗi giây | 100% tương đương một logical processor bận hoàn toàn; process nhiều thread có thể vượt 100% |
| Theo toàn host | Tổng CPU capacity của host | 100% tương đương toàn bộ logical processor trên host bận theo quy ước metric |
| Theo CPU quota container | CPU time tối đa theo quota | 100% tương đương container dùng hết quota trung bình trong cửa sổ đo |
| Core-equivalent | Số CPU trung bình đang dùng | Ví dụ 1,5 CPU nghĩa là trung bình tiêu thụ tương đương 1,5 CPU-second mỗi giây |

Không so sánh hai biểu đồ phần trăm nếu chưa xác nhận chúng dùng cùng mẫu số, cùng cửa sổ và cùng cách tổng hợp.

## 3. CPU của process và thread trên Linux

### Xem CPU của process

Một số lệnh hữu ích:

```bash
# Xem process và mức CPU/memory theo thời gian
top -p <PID>

# Snapshot CPU, thời gian CPU tích lũy và command
ps -p <PID> -o pid,ppid,pcpu,etime,time,stat,comm

# Lấy mẫu CPU process mỗi giây
pidstat -u -p <PID> 1
```

`top` hiển thị mức sử dụng theo cửa sổ cập nhật và có thể biểu diễn process nhiều thread vượt 100%. `ps %CPU` thường là mức trung bình kể từ khi process bắt đầu, không phải phép đo tức thời; cần chú ý khi so sánh với dashboard lấy mẫu theo giây.

### Xem CPU từng thread

Có thể xem thread bằng `top -H`, `pidstat -t` hoặc `ps -L`:

```bash
# Hiển thị thread của process trong top
top -H -p <PID>

# CPU theo từng thread, lấy mẫu mỗi giây
pidstat -t -u -p <PID> 1

# Liệt kê thread ID, CPU, trạng thái và tên
ps -L -p <PID> -o pid,tid,psr,pcpu,stat,comm
```

Trên Linux, thread ID (TID) là task ID của luồng. `psr` thường cho biết CPU logic mà thread được quan sát chạy gần nhất hoặc đang chạy tại thời điểm lấy mẫu; nó không chứng minh thread luôn bị pin vào CPU đó.

Trong `top -H`, một thread có CPU cao giúp khoanh vùng TID cần điều tra. Tuy nhiên, thread có thể kết thúc hoặc đổi TID trong khi đang lấy mẫu; cần đối chiếu thời điểm và stack trace. Tên thread trong JVM thường có ích hơn TID đơn lẻ khi nối dữ liệu hệ điều hành với JFR hoặc thread dump.

### Đọc dữ liệu từ procfs

Linux cung cấp dữ liệu CPU trong `/proc`:

```bash
# Thông tin CPU tích lũy của process
cat /proc/<PID>/stat

# Thông tin CPU của một thread
cat /proc/<PID>/task/<TID>/stat

# Tên và trạng thái của các thread
for f in /proc/<PID>/task/*/comm; do cat "$f"; done
```

Trong `/proc/<PID>/stat`, các trường `utime` và `stime` lần lượt là CPU time ở user mode và system mode, được biểu diễn bằng clock ticks. Cần đọc đúng thứ tự field vì field `comm` nằm trong ngoặc và có thể chứa dấu cách. Để tự tính CPU%, lấy chênh lệch `utime + stime` giữa hai lần đọc, đổi clock ticks sang giây bằng `_SC_CLK_TCK` (ví dụ qua `getconf CLK_TCK`) rồi chia cho wall-clock elapsed tương ứng.

`/proc/<PID>/task/<TID>/stat` cung cấp thông tin tương tự ở cấp thread. Tổng CPU time của các thread đang tồn tại sẽ xấp xỉ CPU time process; chênh lệch có thể xuất hiện do thread đã kết thúc, thời điểm lấy mẫu không trùng nhau hoặc cách công cụ tổng hợp.

## 4. CPU của container qua cgroup

### Xác định cgroup của process

Trên Linux, có thể xem process thuộc cgroup nào bằng:

```bash
cat /proc/<PID>/cgroup
```

Với cgroup v2, dòng thường có dạng `0::/path/to/cgroup`. Đường dẫn thực tế trong container có thể bị ảnh hưởng bởi cgroup namespace và mount point; không nên mặc định file luôn nằm trực tiếp ở `/sys/fs/cgroup` mà không kiểm tra mount.

### CPU usage trong cgroup v2

Trong cgroup v2, `cpu.stat` thường có các bộ đếm:

```bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
```

Các trường phổ biến:

- `usage_usec`: tổng CPU time đã tiêu thụ, tính bằng microsecond.
- `user_usec`: CPU time ở user mode.
- `system_usec`: CPU time ở kernel mode.
- `nr_periods`: số chu kỳ quota đã diễn ra.
- `nr_throttled`: số chu kỳ bị throttling.
- `throttled_usec`: thời gian throttling được kernel ghi nhận.

Các trường có thể khác theo phiên bản kernel/controller. `usage_usec` là bộ đếm tích lũy; cần lấy hai mẫu để tính tốc độ tiêu thụ:

\[
CPU_{cores} = \frac{\Delta usage\_usec}{\Delta wall\_usec}
\]

Ví dụ `usage_usec` tăng 1.200.000 microsecond trong một cửa sổ wall-clock 1.000.000 microsecond:

\[
CPU_{cores} = \frac{1.200.000}{1.000.000} = 1,2
\]

Container đã dùng trung bình tương đương 1,2 CPU trong cửa sổ đó.

### Đọc quota và tính phần trăm container

Trong cgroup v2, `cpu.max` có dạng `quota period` tính bằng microsecond. Ví dụ:

```text
150000 100000
```

Năng lực quota tương đương:

\[
CPU_{quota} = \frac{150000}{100000} = 1,5\ CPU
\]

Nếu container tiêu thụ trung bình 1,2 CPU, mức sử dụng so với quota là:

\[
CPU\%_{quota} = \frac{1,2}{1,5} \times 100 = 80\%
\]

Nếu `cpu.max` trả về `max 100000`, không có hard quota ở controller này. Khi đó không thể tính phần trăm theo quota hữu hạn; hãy xem cpuset, CPU weight và năng lực host.

### Cgroup v1

Trong cgroup v1, CPU accounting thường được cung cấp qua controller `cpuacct`, ví dụ `cpuacct.usage` tính bằng nanosecond. Quota CPU có thể nằm trong `cpu.cfs_quota_us` và `cpu.cfs_period_us`; cpuset nằm trong controller `cpuset`. Đường dẫn mount và tên controller phụ thuộc cấu hình hệ thống.

Không trộn đơn vị giữa cgroup v1 và v2. Khi tính CPU cores, cả tử số và mẫu số phải cùng đơn vị thời gian; khi tính phần trăm quota, cần dùng đúng quota/period của cùng cgroup.

### Phạm vi cgroup cần xác nhận

Một Pod có thể có cgroup cha chứa nhiều container hoặc cgroup con. Một metric container có thể đọc cgroup riêng của container, trong khi metric Pod đọc cgroup cha. Khi đối chiếu CPU của JVM với container/Pod, hãy xác nhận đúng đường dẫn cgroup và liệu metric có bao gồm process phụ trợ hoặc descendant cgroup hay không. Không so sánh một process JVM với cgroup của toàn Pod mà kỳ vọng hai giá trị bằng nhau.

## 5. Vì sao CPU process và CPU container không bằng nhau?

Một số nguyên nhân thường gặp:

1. **Nhiều process trong container:** process phụ trợ, log agent hoặc sidecar cùng tiêu thụ CPU trong phạm vi cgroup được đo.
2. **Đo sai phạm vi:** process JVM được so với cgroup Pod hoặc một cgroup cha rộng hơn.
3. **Khác cửa sổ lấy mẫu:** process và container được scrape ở thời điểm hoặc interval khác nhau.
4. **Khác cách chuẩn hóa:** một metric hiển thị core-equivalent, metric kia hiển thị phần trăm host hoặc phần trăm quota.
5. **Thread kết thúc hoặc process thay đổi:** thread CPU tổng hợp và process counters có thể lệch nhẹ giữa các lần đọc.
6. **CPU accounting khác nhau:** một công cụ lấy từ procfs, công cụ khác lấy từ cgroup hoặc runtime metrics.
7. **Process không thuộc container đang quan sát:** PID namespace và cgroup namespace có thể làm nhầm PID hoặc đường dẫn.

Ví dụ, JVM tiêu thụ 0,9 CPU, một agent telemetry tiêu thụ 0,2 CPU và process phụ trợ tiêu thụ 0,1 CPU. Container tổng cộng dùng khoảng 1,2 CPU. Nếu chỉ nhìn process JVM, người vận hành sẽ thấy 0,9 CPU và có thể bỏ sót phần còn lại đang cùng tiêu thụ quota.

## 6. CPU cao không đồng nghĩa thread đang bận tính toán

CPU accounting cho biết thời gian CPU đã tiêu thụ, nhưng không giải thích thread đang thực hiện công việc gì. Để chẩn đoán cần phân biệt các trạng thái:

| Trạng thái thread | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| RUNNABLE | Thread sẵn sàng chạy hoặc đang chạy trên CPU; trong JVM trạng thái này không khẳng định thread luôn đang được CPU thực thi | Đối chiếu thread CPU time, OS TID, stack trace và profiler |
| BLOCKED | Thread chờ monitor lock trong JVM | Xem thread giữ lock, lock contention và thời gian chờ |
| WAITING | Thread chờ vô thời hạn một điều kiện hoặc tín hiệu | Xem stack trace, monitor, condition, future hoặc queue |
| TIMED_WAITING | Thread chờ có thời hạn, sleep hoặc park | Xem timeout, scheduler và logic retry/polling |
| I/O wait ở mức OS | Thread/process chờ I/O; đây không phải trạng thái Java tương đương trực tiếp trong mọi trường hợp | Kiểm tra syscall, network/disk latency và tracing |

Một thread `RUNNABLE` có thể đang chờ được scheduler cấp CPU; thread `WAITING` có thể không tiêu thụ CPU nhưng vẫn giữ tài nguyên. Một vòng lặp polling hoặc spin-wait có thể giữ trạng thái runnable và tiêu thụ CPU dù không hoàn thành công việc hữu ích.

## 7. Đo CPU từng thread trong JVM

Java cung cấp `ThreadMXBean` để truy vấn CPU time của platform thread khi JVM và hệ điều hành hỗ trợ:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean.isThreadCpuTimeSupported()) {
    if (!bean.isThreadCpuTimeEnabled()) {
        bean.setThreadCpuTimeEnabled(true);
    }

    for (long threadId : bean.getAllThreadIds()) {
        long cpuNanos = bean.getThreadCpuTime(threadId);
        long userNanos = bean.getThreadUserTime(threadId);
        if (cpuNanos >= 0) {
            System.out.printf(
                "threadId=%d cpuMs=%.3f userMs=%.3f%n",
                threadId,
                cpuNanos / 1_000_000.0,
                userNanos / 1_000_000.0
            );
        }
    }
}
```

`getThreadCpuTime()` trả về thời gian CPU tích lũy của thread theo nanosecond; giá trị âm có thể cho biết không hỗ trợ, không bật hoặc thread không còn tồn tại tùy tình huống. Để tính CPU% theo thread, lấy hai mẫu cho cùng thread ID rồi chia chênh lệch CPU time cho wall-clock interval.

Việc bật thread CPU time có thể có overhead tùy JVM và nền tảng. Không nên truy vấn toàn bộ thread quá thường xuyên nếu ứng dụng có số lượng thread lớn; hãy đo overhead và dùng chu kỳ lấy mẫu phù hợp.

### Platform thread và virtual thread

`ThreadMXBean` và các công cụ OS thường gắn CPU time với platform/native thread. Virtual thread được scheduler chạy trên carrier platform thread; CPU thực tế được tiêu thụ khi virtual thread đang chạy trên carrier. Vì vậy, đo CPU theo OS TID hoặc `ThreadMXBean` không tự động cho biết chính xác CPU time của từng virtual thread như một platform thread riêng.

Với ứng dụng dùng nhiều virtual thread, dùng JFR, profiler hỗ trợ virtual thread hoặc trace theo task để nối hoạt động của virtual thread với carrier thread và call path. Đồng thời theo dõi CPU của process/container để biết tổng năng lực tiêu thụ.

## 8. JFR và profiler để nối CPU với code

Sau khi xác định process hoặc thread nóng, cần tìm method và call path tiêu thụ CPU. Một số công cụ phù hợp:

- **Java Flight Recorder (JFR):** ghi nhận CPU load, execution samples, thread, lock, allocation, GC và các sự kiện JVM. Dùng profile ngắn trong thời điểm có tải đại diện để xác định call path.
- **async-profiler:** sampling profiler có thể tạo CPU flame graph và hỗ trợ phân tích Java/native stack tùy môi trường.
- **`perf` trên Linux:** quan sát CPU cycles, instructions, context switches và call stack ở cấp hệ điều hành; cần quyền và cấu hình kernel phù hợp.
- **Thread dump:** cho biết stack trace và trạng thái thread tại thời điểm chụp; hữu ích để tìm vòng lặp, lock hoặc chờ, nhưng một dump đơn lẻ không đo CPU time.

Ví dụ khởi chạy ứng dụng với JFR ghi profile:

```bash
java -XX:StartFlightRecording=filename=cpu-diagnostic.jfr,settings=profile,dumponexit=true -jar service.jar
```

Hoặc ghi JFR vào tiến trình đang chạy bằng `jcmd` nếu JDK và quyền attach cho phép:

```bash
jcmd <PID> JFR.start name=cpu-diagnostic settings=profile duration=60s filename=cpu-diagnostic.jfr
```

Trong bản triển khai thực tế, giữ thời gian ghi vừa đủ, bảo vệ file recording vì có thể chứa tên class, method và dữ liệu vận hành, đồng thời đánh giá overhead trước khi bật kéo dài trên production.

## 9. Nhận biết CPU contention và throttling

CPU contention xảy ra khi có nhiều task runnable hơn năng lực CPU hiện có hoặc khi các task cạnh tranh tài nguyên thực thi. Dấu hiệu thường gặp:

- CPU usage gần năng lực được cấp trong thời gian dài.
- Run queue tăng hoặc nhiều thread runnable phải chờ scheduler.
- Throughput đi ngang dù tăng concurrency.
- p95/p99 latency tăng cùng với CPU usage hoặc throttling.
- Cgroup `nr_throttled` và `throttled_usec` tăng nhanh.
- Context switch cao, lock contention hoặc cache/memory stall tăng.

**CPU throttling** là việc cgroup bị giới hạn chạy sau khi dùng hết CPU quota trong chu kỳ. Đây là dấu hiệu quota đang có tác động, nhưng cần xem cùng usage và latency. `nr_throttled` tăng một ít trong tải burst không nhất thiết là sự cố; mức tăng kéo dài đi kèm SLO xấu đi đáng điều tra.

Linux Pressure Stall Information (PSI) cung cấp tín hiệu thời gian task bị chậm vì thiếu tài nguyên. `cpu.pressure` có thể cho biết một phần workload runnable bị trì hoãn chờ CPU. PSI bổ sung cho utilization và throttling: một container có utilization cao nhưng ít pressure có thể đang sử dụng CPU hiệu quả; pressure tăng cho thấy có task muốn chạy nhưng phải chờ. Các trường có sẵn và cách diễn giải phụ thuộc kernel.

```bash
cat /proc/pressure/cpu
cat /sys/fs/cgroup/cpu.pressure
```

Đường dẫn cgroup PSI có thể không được mount hoặc bật trong mọi môi trường. Không suy luận rằng PSI bằng 0 nếu hệ thống không cung cấp file hoặc metric.

## 10. Quy trình chẩn đoán từ container đến thread

Khi dashboard báo CPU container cao, đi từ phạm vi rộng đến hẹp:

1. **Xác nhận phạm vi:** metric là container, Pod, process hay host; xác định cgroup path, PID namespace, quota, cpuset và cách chuẩn hóa CPU%.
2. **Kiểm tra tổng CPU container:** lấy hai mẫu `usage_usec` hoặc `cpuacct.usage`, tính CPU cores và so với quota/limit. Xem `nr_throttled`, `throttled_usec` và CPU pressure.
3. **Liệt kê process trong cgroup:** xác định JVM có phải process tiêu thụ chính hay còn sidecar/agent/process phụ trợ.
4. **Đo CPU JVM process:** dùng `pidstat`, `top` hoặc procfs với cùng cửa sổ thời gian; so sánh process CPU với cgroup CPU.
5. **Tìm thread nóng:** dùng `top -H`, `pidstat -t` hoặc `ps -L`; ghi lại TID, tên thread, CPU% và trạng thái.
6. **Nối TID với Java thread:** dùng `jcmd <PID> Thread.print`, JFR hoặc công cụ profiler để tìm thread name và stack trace. Với công cụ hiển thị native TID dạng hexadecimal, chuyển đổi đúng cơ số trước khi đối chiếu với TID thập phân của Linux.
7. **Xác định call path:** dùng JFR, async-profiler hoặc `perf` để tìm method nóng, GC/JIT, spin loop, lock contention hoặc native code.
8. **Kiểm chứng giả thuyết:** thay đổi một yếu tố như thuật toán, concurrency, quota hoặc cấu hình pool; chạy lại cùng workload và so sánh CPU time/request, throughput, p95/p99 và lỗi.

Không bắt đầu bằng việc tăng thread pool khi chưa biết CPU đang được process nào hoặc thread nào tiêu thụ. Tăng concurrency trong lúc container đã bị throttling có thể làm số task chờ tăng mà throughput không cải thiện.

## 11. Ví dụ: JVM dùng 1,1 CPU nhưng container dùng 1,8 CPU

Một container có quota 2 CPU. Trong cửa sổ 10 giây, metric cgroup tăng 18 CPU-second, tương đương 1,8 CPU trung bình. Process JVM trong cùng cửa sổ tăng 11 CPU-second, tương đương 1,1 CPU. Như vậy còn khoảng 0,7 CPU đang được tiêu thụ bởi các task khác trong phạm vi cgroup hoặc do phạm vi/cách đo chưa đồng nhất.

Nhóm vận hành liệt kê process và phát hiện một agent telemetry dùng khoảng 0,5 CPU; một process phụ trợ dùng khoảng 0,2 CPU. Tổng cộng khớp với mức cgroup gần 1,8 CPU. Nếu chỉ nhìn JVM, dashboard có thể tạo cảm giác container còn nhiều headroom hơn thực tế.

Tiếp theo, `top -H -p <PID>` cho thấy một worker JVM chiếm phần lớn CPU process. Thread dump cho thấy worker đang xử lý JSON lớn; JFR xác nhận thời gian CPU tập trung ở serialization và copy buffer. Nhóm tối ưu cách serialize và giảm bản sao payload, sau đó chạy lại cùng tải.

Một kết quả tốt cần cho thấy CPU time/request giảm, throughput thành công tăng hoặc giữ ổn định ở cùng tải, p95/p99 cải thiện, tỷ lệ lỗi không tăng và CPU container có headroom. Nếu chỉ giảm CPU JVM nhưng agent telemetry tiếp tục tăng, quota container vẫn có thể bị bão hòa.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Coi 100% CPU process là toàn bộ container đã hết CPU | 100% có thể chỉ tương đương một logical processor; container có thể có quota nhiều CPU | Xác định mẫu số và đọc cgroup usage/quota |
| Coi CPU process phải bằng CPU container | Cgroup có thể chứa nhiều process hoặc phạm vi đo khác nhau | Liệt kê process và xác nhận đúng cgroup |
| Coi thread `RUNNABLE` chắc chắn đang chạy trên CPU | JVM RUNNABLE có thể đang chờ scheduler | Đối chiếu thread CPU time và OS sampling |
| Dùng `ps %CPU` như số tức thời | Giá trị thường trung bình từ lúc process khởi động | Dùng `top`, `pidstat` hoặc delta CPU time |
| Chỉ xem CPU usage mà bỏ qua throttling | Usage có thể bị giới hạn bởi quota và cách chuẩn hóa | Đọc `cpu.stat`, quota và CPU pressure |
| Coi `availableProcessors()` là số core vật lý | JVM trả số processor khả dụng theo runtime, có thể là logical processor hoặc số đã bị giới hạn | So sánh với topology, cgroup và benchmark |
| Tăng thread pool để xử lý CPU cao | Thêm thread có thể tăng contention và throttling | Profile hotspot, tính CPU demand và benchmark concurrency |
| Dùng thread dump đơn lẻ để kết luận thread nóng | Thread dump chỉ là snapshot trạng thái/stack | Kết hợp nhiều dump, CPU time và profiler |

## 13. Những điểm cần ghi nhớ

- CPU thread đo thời gian thực thi của một luồng; CPU process là tổng CPU của các thread thuộc process; CPU container là CPU time của các task trong phạm vi cgroup.
- CPU time khác wall-clock time; một process nhiều thread có thể dùng hơn 100% khi quy ước một logical processor bằng 100%.
- CPU percentage phụ thuộc mẫu số: một CPU logic, toàn host hay quota container.
- Trên Linux, `top -H`, `pidstat -t`, `ps -L` và `/proc/<PID>/task/<TID>/stat` giúp tìm thread tiêu thụ CPU.
- Cgroup `cpu.stat`, `cpu.max`, `cpuset.cpus.effective` và PSI giúp đọc CPU container, quota và contention.
- JVM `ThreadMXBean` hỗ trợ CPU time của platform thread; với virtual thread cần dùng JFR/profiler để nối task với carrier thread.
- JFR, async-profiler và `perf` giúp tìm method/call path; thread dump chỉ cung cấp snapshot trạng thái và stack.
- Chẩn đoán nên đi từ cgroup đến process, từ process đến thread, rồi đến method; sau tối ưu cần benchmark lại cùng workload.

Phân biệt đúng CPU của container, process và thread giúp xác định ai đang tiêu thụ năng lực tính toán, phát hiện throttling và tìm đúng call path gây nóng. Khi kết hợp CPU accounting với profiler, latency và throughput, nhóm vận hành có thể chọn biện pháp xử lý phù hợp thay vì điều chỉnh concurrency dựa trên một con số CPU chưa rõ phạm vi.
