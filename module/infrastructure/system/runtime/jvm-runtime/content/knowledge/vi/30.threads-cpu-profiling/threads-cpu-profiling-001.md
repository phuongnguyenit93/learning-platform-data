# Liên kết mức dùng CPU của tiến trình với các luồng đang chạy

## 1. Vì sao phải đi từ CPU của process xuống từng thread?

Khi dashboard cho thấy tiến trình Java dùng CPU cao, con số đó chỉ cho biết tổng thời gian CPU mà tiến trình tiêu thụ. Nó chưa trả lời luồng nào đang chạy, luồng đó thuộc ứng dụng hay JVM, hoặc method nào tạo ra tải.

Một tiến trình JVM có thể chứa nhiều nhóm thread:

- Thread xử lý request, worker và scheduler của ứng dụng.
- Garbage collector threads.
- JIT compiler threads.
- VM thread, reference handler, cleaner, signal dispatcher và các service thread khác.
- Platform thread làm carrier cho virtual thread.

CPU cao có thể đến từ vòng lặp trong code nghiệp vụ, GC hoạt động quá nhiều, JIT compilation, serialization, compression, crypto, native library hoặc một thread nền chạy liên tục. Chỉ nhìn tổng CPU hoặc một thread dump đơn lẻ không đủ để xác định nguyên nhân.

Quy trình điều tra cần nối ba góc nhìn:

1. **Process:** PID nào đang tiêu thụ CPU và mức tiêu thụ thay đổi ra sao theo thời gian?
2. **OS thread:** TID nào trong tiến trình đang dùng CPU?
3. **Java/JVM thread:** TID đó tương ứng với Java thread, JVM internal thread hoặc carrier nào, và stack nào đang chạy?

Sau khi xác định được thread nóng, dùng JFR hoặc profiler phù hợp để tìm call stack và hoạt động gây tiêu thụ CPU.

## 2. Hiểu đúng CPU time và CPU utilization

CPU time là lượng thời gian CPU thực sự chạy code của một tiến trình hoặc thread. Wall-clock time là thời gian thực tế trôi qua. Một thread có thể tồn tại 10 giây nhưng chỉ dùng 100 ms CPU nếu phần lớn thời gian chờ I/O hoặc lock.

CPU utilization thường được tính từ chênh lệch CPU time trong một cửa sổ thời gian:

\[
\text{CPU utilization} = \frac{\Delta\text{CPU time}}{\Delta\text{wall time}} \times 100\%
\]

Ví dụ, một process dùng tổng cộng 2 giây CPU trong 1 giây wall-clock có thể đang chạy trung bình trên khoảng hai logical CPU trong khoảng đó. Công cụ hiển thị có thể chuẩn hóa phần trăm theo một core, tổng số core hoặc giới hạn CPU của container.

### 2.1. Vì sao process có thể hiển thị hơn 100%?

Trên nhiều công cụ Linux, 100% tương đương một logical CPU được sử dụng đầy đủ. Process chạy đồng thời trên bốn logical CPU có thể hiển thị gần 400%. Một số dashboard chuẩn hóa theo tổng năng lực máy và hiển thị tối đa 100%; một số dashboard chuẩn hóa theo quota container.

Trước khi so sánh số liệu, hãy xác định:

- Công cụ đang dùng quy ước phần trăm nào.
- Máy có bao nhiêu logical CPU.
- Container có CPU quota/cpuset giới hạn hay không.
- Khoảng lấy mẫu và cách tính trung bình.

### 2.2. CPU time khác CPU load

CPU load average trên Unix-like systems là chỉ số về số tác vụ đang chạy hoặc chờ chạy trên CPU (và một số trạng thái chờ không ngắt được tùy hệ thống). Nó không phải phần trăm CPU của một process cụ thể. Hãy dùng process/thread CPU metrics để tìm tiến trình gây tải.

## 3. Bước đầu: xác định process và quan sát CPU tổng

Trước khi drill down, xác minh đúng PID bằng `jcmd -l`, `jps -lv` hoặc công cụ hệ điều hành. Đối chiếu command, executable, user, start time và container/PID namespace để tránh nhầm process.

Trên Linux:

```bash
ps -p 18420 -o pid,ppid,user,etime,%cpu,%mem,comm,args
top -p 18420
```

Trong `top`, nhấn `1` để xem từng CPU nếu cần. Theo dõi process trong vài cửa sổ thời gian thay vì kết luận từ một lần refresh.

Để đo CPU theo khoảng thời gian:

```bash
pidstat -u -p 18420 1 10
```

Lệnh này lấy mẫu CPU của PID mỗi giây trong 10 lần. `pidstat` thuộc gói `sysstat` trên nhiều bản Linux; nếu chưa có, dùng công cụ tương đương.

Trên Windows, có thể dùng Task Manager, Resource Monitor hoặc Process Explorer để xem CPU theo process. Trên macOS, `top -pid 18420` hoặc Activity Monitor cung cấp góc nhìn tương tự.

## 4. Xem CPU theo từng OS thread trên Linux

### 4.1. Dùng `top -H`

Tùy chọn `-H` hiển thị thread thay vì chỉ hiển thị process:

```bash
top -H -p 18420
```

Các cột hữu ích:

- `PID` trong chế độ thread thường là thread ID/TID của từng task.
- `%CPU` cho biết mức CPU của từng thread theo quy ước của `top`.
- `TIME+` là tổng CPU time tích lũy.
- `S` là trạng thái scheduler, ví dụ running/sleeping.
- `COMMAND` thường hiển thị tên thread nếu kernel được cấu hình cung cấp.

Sắp xếp theo `%CPU` để tìm TID nóng nhất. Ghi lại nhiều TID nếu CPU được chia cho nhiều thread; chỉ lấy thread đứng đầu có thể bỏ sót một nhóm worker cùng gây tải.

### 4.2. Dùng `ps -L`

```bash
ps -L -p 18420 -o pid,tid,psr,stat,pcpu,time,comm
```

Các trường:

- `pid`: process ID.
- `tid`: thread ID của kernel.
- `psr`: CPU mà thread gần đây được chạy trên đó.
- `stat`: trạng thái task.
- `pcpu`: CPU utilization theo cách tính của `ps`.
- `time`: CPU time tích lũy.
- `comm`: tên task/thread ở góc nhìn kernel.

### 4.3. Dùng `pidstat -t`

```bash
pidstat -t -u -p 18420 1 10
```

`-t` hiển thị thống kê theo thread. Đây là cách thuận tiện để theo dõi CPU của từng TID qua nhiều mẫu, tránh dựa vào một snapshot.

### 4.4. Đọc dữ liệu từ `/proc`

Linux cung cấp thông tin thread dưới:

```text
/proc/<PID>/task/<TID>/
```

Ví dụ:

```bash
cat /proc/18420/task/18507/comm
cat /proc/18420/task/18507/stat
```

`comm` thường chứa tên thread/task. `stat` có các trường CPU time tích lũy và trạng thái theo định dạng procfs. Khi tự phân tích `stat`, cần tuân theo tài liệu procfs vì trường `comm` nằm trong ngoặc và có thể chứa dấu cách.

## 5. Liên kết TID của Linux với `nid` trong thread dump HotSpot

Trên Linux/HotSpot, thread dump thường có dòng tiêu đề dạng:

```text
"http-worker-7" #42 prio=5 os_prio=0 cpu=1834.21ms elapsed=912.45s tid=0x00007f... nid=0x48fb runnable
```

Các trường đáng chú ý:

- `http-worker-7`: tên Java thread.
- `#42`: số thứ tự/định danh Java thread trong định dạng dump, tùy phiên bản.
- `cpu=...`: CPU time mà HotSpot báo cáo cho thread, nếu có.
- `tid=0x...`: địa chỉ/cấu trúc thread nội bộ của HotSpot, không phải Linux TID.
- `nid=0x48fb`: native thread ID mà HotSpot gắn với OS thread.
- `runnable`: trạng thái Java/JVM tại thời điểm dump.

Trên Linux, `nid` thường được hiển thị ở dạng hexadecimal, trong khi `top -H` và `ps -L` thường hiển thị TID ở dạng decimal. Cần chuyển đổi trước khi đối chiếu.

Ví dụ, nếu `top -H` cho TID `18683`, chuyển sang hexadecimal:

```bash
printf '0x%x\n' 18683
```

Kết quả `0x48fb` khớp với `nid=0x48fb` trong thread dump. Như vậy có thể liên kết thread nóng ở OS với tên Java thread `http-worker-7`.

Đây là quy ước thường gặp của HotSpot trên Linux. Cách biểu diễn native thread ID và thread dump có thể khác trên Windows, macOS, JVM vendor khác hoặc phiên bản khác. Không dùng `tid=0x...` của HotSpot thay cho OS TID.

### 5.1. Lấy thread dump bằng `jcmd`

```bash
jcmd 18420 Thread.print -l > /tmp/threads.txt
```

Hoặc:

```bash
jstack -l 18420 > /tmp/threads.txt
```

`Thread.print -l` thường cung cấp stack trace và thông tin lock. Tùy JDK, format có thể bao gồm CPU time, elapsed time, `nid` và trạng thái. Hãy kiểm tra định dạng của đúng runtime.

Nên lấy một vài thread dump cách nhau một khoảng ngắn, chẳng hạn 5–10 giây. Nếu cùng một thread tiếp tục xuất hiện ở cùng stack nóng trong nhiều snapshot, đó là manh mối mạnh hơn một snapshot đơn lẻ. Tuy nhiên, cần đối chiếu với CPU sample; thread `RUNNABLE` không nhất thiết đang tiêu thụ CPU liên tục.

## 6. Phân biệt Java thread state với việc thực sự dùng CPU

`Thread.State.RUNNABLE` có nghĩa thread có thể đang chạy hoặc sẵn sàng chạy theo mô hình Java. Nó không chứng minh thread đang sử dụng CPU đúng tại thời điểm dump.

Một thread `RUNNABLE` có thể:

- Đang thực thi Java bytecode trên CPU.
- Đang thực thi native code.
- Chờ một thao tác I/O trong native/runtime path mà trạng thái Java vẫn hiển thị runnable.
- Sẵn sàng chạy nhưng đang chờ scheduler cấp CPU.

Các trạng thái khác:

- `BLOCKED`: chờ lấy intrinsic monitor.
- `WAITING`: chờ vô thời hạn một điều kiện.
- `TIMED_WAITING`: chờ có timeout, ví dụ sleep hoặc timed wait.
- `TERMINATED`: thread đã kết thúc.

Thread ở trạng thái chờ thường không dùng CPU đáng kể trong khoảng chờ, nhưng có thể tiêu thụ CPU trước/sau đó hoặc thức dậy liên tục. Hãy kết hợp TID CPU time và stack sample để phân biệt.

## 7. Không phải thread CPU cao nào cũng là thread nghiệp vụ

JVM có nhiều thread nội bộ. Một số ví dụ:

| Nhóm thread | Vai trò | Khi có thể dùng CPU cao |
|---|---|---|
| Application worker | Xử lý request/task | Vòng lặp, tính toán, serialization, regex, crypto |
| GC worker | Thu gom và quản lý heap | Allocation pressure, live set lớn, collector workload |
| JIT compiler | Biên dịch bytecode | Warm-up, nhiều method nóng hoặc compilation queue |
| VM thread | Điều phối một số VM operation | Runtime operation cần xử lý |
| Reference handler | Xử lý reference queue | Nhiều reference cần xử lý hoặc cleanup backlog |
| Cleaner/finalizer-related | Cleanup theo cơ chế tương ứng | Nhiều cleanup task hoặc callback chậm/nặng |
| Signal/attach/service thread | Hỗ trợ JVM và tooling | Sự kiện hệ thống, attach hoặc service activity |

Tên thread thay đổi theo JDK và collector. Hãy đọc stack trace và JFR event để xác định chức năng thay vì kết luận chỉ dựa trên tên.

Nếu GC worker nóng, cần xem GC log, allocation rate và live set. Nếu compiler thread nóng trong giai đoạn warm-up, có thể là JIT compilation bình thường. Nếu một application worker nóng liên tục, hãy tìm method và dữ liệu đầu vào gây tính toán.

## 8. Dùng Java Flight Recorder để tìm stack tiêu thụ CPU

OS tools chỉ cho biết TID nào đang dùng CPU. JFR giúp nối hoạt động đó với Java stack và các sự kiện runtime.

Bắt recording ngắn:

```bash
jcmd 18420 JFR.start name=cpu-investigation settings=profile duration=90s filename=/tmp/cpu-investigation.jfr
```

Xem summary:

```bash
jfr summary /tmp/cpu-investigation.jfr
```

In execution samples:

```bash
jfr print --events jdk.ExecutionSample /tmp/cpu-investigation.jfr
```

Trong Java Mission Control, xem Method Profiling/Threads để nhóm execution samples theo thread và stack trace. Tìm các method có nhiều sample trong cửa sổ CPU cao.

### 8.1. Hiểu đúng execution sampling

`jdk.ExecutionSample` lấy mẫu stack của thread đang thực thi theo cấu hình recording. Đây là dữ liệu thống kê:

- Method có nhiều sample thường chiếm nhiều thời gian CPU trong khoảng ghi.
- Sampling không đếm chính xác mọi lần gọi method.
- Method ngắn có thể không xuất hiện trong sample.
- Kết quả phụ thuộc tần suất sample, workload và recording settings.
- Event availability và chi tiết phụ thuộc JDK.

Đừng kết luận một method không chạy chỉ vì không thấy sample. Hãy kiểm tra event có được bật, recording có bao phủ đúng thời điểm và có đủ sample hay không.

### 8.2. Liên kết sample với thread nóng

Một quy trình hữu ích:

1. Dùng `top -H` hoặc `pidstat -t` xác định TID nóng trong cửa sổ thời gian.
2. Chuyển TID sang hex và tìm `nid` tương ứng trong thread dump nếu HotSpot/Linux.
3. Ghi tên Java thread và stack tại thời điểm snapshot.
4. Mở JFR cùng khoảng thời gian và lọc execution samples theo thread.
5. Kiểm tra method stack có trùng với thread nóng và lặp lại qua nhiều sample không.
6. Nếu thread là GC/JIT/native, đối chiếu event và công cụ chuyên biệt tương ứng.

JFR có thể ghi Java thread identity và thread name; OS TID mapping phụ thuộc runtime/platform. Không giả định mọi recording đều có native TID ở dạng giống `nid` trong thread dump.

## 9. Đo CPU time theo Java thread bằng `ThreadMXBean`

`ThreadMXBean` cung cấp CPU time của các thread mà JVM quản lý, nếu implementation hỗ trợ và tính năng được bật.

Ví dụ lấy chênh lệch CPU time giữa hai lần đo:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;

public class ThreadCpuSnapshot {
    public static void main(String[] args) throws InterruptedException {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isThreadCpuTimeSupported()) {
            System.out.println("Thread CPU time is not supported");
            return;
        }

        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        Map<Long, Long> before = snapshot(bean);
        Thread.sleep(1_000);
        Map<Long, Long> after = snapshot(bean);

        for (long id : after.keySet()) {
            Long start = before.get(id);
            if (start == null) continue;

            long deltaNanos = after.get(id) - start;
            if (deltaNanos > 0) {
                System.out.printf("threadId=%d cpuMs=%.3f%n",
                        id, deltaNanos / 1_000_000.0);
            }
        }
    }

    static Map<Long, Long> snapshot(ThreadMXBean bean) {
        Map<Long, Long> result = new HashMap<>();
        for (long id : bean.getAllThreadIds()) {
            long cpu = bean.getThreadCpuTime(id);
            if (cpu >= 0) result.put(id, cpu);
        }
        return result;
    }
}
```

Đây là ví dụ đo chênh lệch CPU time tích lũy, không phải profiler đầy đủ. Trong ứng dụng thật, cần lưu cả tên thread và thời điểm snapshot; thread có thể kết thúc giữa hai lần đo, ID có thể không còn hợp lệ và CPU time có thể trả về giá trị âm nếu không hỗ trợ/không khả dụng.

### 9.1. Lưu ý khi dùng `ThreadMXBean`

- Kiểm tra `isThreadCpuTimeSupported()` trước khi đọc.
- Kiểm tra `isThreadCpuTimeEnabled()`; bật tính năng có thể cần quyền phù hợp và có overhead.
- CPU time là thời gian CPU tích lũy, không phải wall-clock duration.
- Thread mới tạo sau snapshot đầu tiên không có baseline để tính delta.
- Thread đã kết thúc có thể biến mất khỏi danh sách.
- `ThreadMXBean` truyền thống không phải công cụ profiling per-virtual-thread đáng tin cậy; hỗ trợ và hành vi với virtual thread phụ thuộc JDK. Dùng JFR và quan sát carrier khi cần phân tích virtual-thread workload.

Java thread ID không đồng nghĩa với OS TID. `Thread.threadId()` (trên JDK có API này) là định danh Java thread; nó không phải `nid` hoặc TID của kernel.

## 10. Đo CPU process bằng `OperatingSystemMXBean`

Một số JDK cung cấp extension `com.sun.management.OperatingSystemMXBean` để đọc CPU time/load của process:

```java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;

OperatingSystemMXBean os =
        ManagementFactory.getPlatformMXBean(OperatingSystemMXBean.class);

long cpuNanosBefore = os.getProcessCpuTime();
long wallBefore = System.nanoTime();

Thread.sleep(1_000);

long cpuNanosAfter = os.getProcessCpuTime();
long wallAfter = System.nanoTime();

double coresUsed = (double) (cpuNanosAfter - cpuNanosBefore)
        / (wallAfter - wallBefore);
System.out.println("average cores used=" + coresUsed);
```

`coresUsed` xấp xỉ số logical CPU trung bình mà process sử dụng trong khoảng đo, nếu implementation cung cấp số liệu theo nanosecond như hợp đồng API. Để biểu diễn phần trăm trên một core, nhân với 100. Để chuẩn hóa theo tổng CPU capacity, chia tiếp cho số processor phù hợp với môi trường đo.

Các method extension như `getProcessCpuLoad()` có thể trả về giá trị không hợp lệ/âm khi chưa có dữ liệu hoặc không hỗ trợ. Kiểm tra API của JDK vendor/version trước khi dùng làm alert production.

## 11. CPU trong container: quota và throttling

Trong container, JVM có thể nhìn thấy số CPU ít hơn host. Process CPU percentage cần được diễn giải theo CPU quota và cpuset.

Với cgroup v2, có thể kiểm tra:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

`cpu.max` mô tả quota và period. Ví dụ `150000 100000` tương đương quota trung bình khoảng 1.5 CPU trong mỗi period 100 ms. `cpu.stat` có thể cho biết usage và số lần/thời gian bị throttling.

Với cgroup v1, các file thường gặp gồm `cpu.cfs_quota_us`, `cpu.cfs_period_us` và `cpu.stat`. Đường dẫn thực tế phụ thuộc container namespace/mount.

Một process có thể hiển thị 150% trên thang một core nhưng đã dùng hết quota 1.5 CPU. Nếu host có 32 core, dashboard chuẩn hóa theo host có thể chỉ hiển thị tỷ lệ nhỏ. Hãy so sánh cùng mẫu số và xem throttling trước khi kết luận ứng dụng còn CPU headroom.

## 12. Virtual thread và carrier: ánh xạ CPU có điểm khác biệt

Virtual thread không gắn cố định với một OS thread. Nhiều virtual thread được scheduler mount lần lượt lên một nhóm carrier platform thread. Vì vậy:

- OS profiler đo CPU trên carrier/native thread.
- Thread dump hoặc JFR có thể thể hiện virtual thread logic và stack của tác vụ.
- Một virtual thread có thể chạy trên carrier này rồi tiếp tục trên carrier khác.
- Một carrier có thể chạy nhiều virtual thread ở các thời điểm khác nhau.
- Java thread ID của virtual thread không phải OS TID của carrier.

Khi CPU cao trong ứng dụng dùng virtual thread, hãy kết hợp JFR execution samples, thông tin virtual-thread/carrier theo JDK, và OS per-thread CPU. Không cố ánh xạ một virtual thread sang một TID cố định.

Nếu carrier nóng, JFR stack sample có thể cho biết virtual thread hoặc code đang chạy tại thời điểm sample. Nếu một native call giữ carrier, stack có thể đi vào JNI/foreign function. Nếu virtual thread CPU-bound, nó có thể tiếp tục chiếm carrier trong khi tính toán; scheduler không cưỡng bức time-slicing mọi virtual thread.

## 13. Dùng Linux `perf` khi cần phân tích sâu

JFR thường là điểm bắt đầu thuận tiện cho Java stack. Linux `perf` có thể bổ sung góc nhìn CPU samples, kernel/native frames và hardware performance counters nếu hệ thống cho phép.

Ghi profile cho process:

```bash
perf record -F 99 -g -p 18420 -- sleep 30
perf report
```

Lệnh ghi mẫu trong 30 giây và tạo call graph theo khả năng hệ thống. Quyền truy cập phụ thuộc `perf_event_paranoid`, capabilities, kernel và chính sách bảo mật.

Để tập trung vào một TID, `perf` hỗ trợ lựa chọn thread bằng tùy chọn `-t` trong các phiên bản phù hợp. Kiểm tra `perf record --help` trên máy trước khi dùng. Symbol resolution của JIT code có thể cần perf map hoặc tích hợp profiler/JVM phù hợp; nếu không, call stack có thể thiếu tên Java method.

`perf` và JFR đo theo cơ chế khác nhau. Dùng chúng bổ sung cho nhau khi cần phân biệt Java code, native library, kernel work hoặc CPU stall.

## 14. Quy trình điều tra từ process CPU cao đến method nóng

1. **Xác minh process:** PID, command, executable, user, start time, container và JVM version.
2. **Xác định cửa sổ:** ghi timestamp khi CPU tăng và giữ cùng cửa sổ cho process/thread/JFR metrics.
3. **Đo process CPU:** dùng `pidstat`, `top`, OS monitoring hoặc process CPU time.
4. **Tìm TID nóng:** dùng `top -H`, `ps -L` hoặc `pidstat -t`; ghi nhiều TID và CPU time delta.
5. **Lấy thread dump:** dùng `jcmd PID Thread.print -l`; trên Linux/HotSpot, đổi TID sang hex để đối chiếu `nid`.
6. **Phân loại thread:** application worker, GC, JIT, VM, native hoặc carrier.
7. **Ghi JFR:** chọn `profile` trong cửa sổ có CPU cao; giữ recording duration vừa đủ.
8. **Phân tích stack:** lọc `jdk.ExecutionSample`, xem thread và method có nhiều sample.
9. **Đối chiếu runtime:** nếu GC thread nóng, xem GC log; nếu compiler thread nóng, xem compilation/warm-up; nếu native thread nóng, cân nhắc `perf` hoặc profiler native.
10. **Kiểm tra container:** đối chiếu quota, cpuset và throttling.
11. **Tái hiện:** chạy workload tương đương, thu lại dữ liệu và xác minh stack nóng có lặp lại.
12. **Sửa và đo lại:** thay đổi thuật toán, batch, lock, allocation hoặc cấu hình phù hợp rồi so sánh CPU, latency và throughput.

```mermaid
flowchart TD
    A[Process CPU cao] --> B[Xac minh PID va JVM]
    B --> C[Do CPU theo TID]
    C --> D[Map TID voi nid / Java thread]
    D --> E[Phan loai application, GC, JIT, native, carrier]
    E --> F[JFR execution samples / perf]
    F --> G[Tim method hoac native stack nong]
    G --> H[Doi chieu quota, GC log va workload]
    H --> I[Thay doi va do lai]
```

## 15. Ví dụ diễn giải một tình huống

Giả sử service có process CPU gần 300% trên Linux. `top -H -p 18420` cho thấy:

| TID | CPU | Nhận xét ban đầu |
|---:|---:|---|
| 18683 | 98% | Thread nóng nhất |
| 18691 | 96% | Thread nóng thứ hai |
| 18702 | 92% | Thread nóng thứ ba |

Thread dump cho thấy các TID sau khi đổi sang hexadecimal tương ứng với `nid` của ba thread `http-worker-*`. JFR execution samples cho thấy cả ba stack tập trung ở cùng một hàm parse và validate payload.

Kết luận có cơ sở hơn là code parse/validate đang tiêu thụ CPU trên nhiều worker, thay vì nói chung chung “JVM dùng CPU cao”. Bước tiếp theo là kiểm tra kích thước payload, regex/JSON parsing, thuật toán và allocation trong method đó, sau đó benchmark lại.

Nếu thay vào đó TID nóng tương ứng với GC worker, cần xem allocation rate, heap live set và GC phases. Nếu JIT compiler thread nóng ngay sau deploy, cần xác định warm-up có bình thường hay compilation bị kích hoạt quá mức.

Các con số trên chỉ là ví dụ giả định để minh họa cách nối process, TID, `nid` và stack.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Process CPU 300% là số liệu sai | Trên công cụ tính 100% cho một core, process có thể vượt 100% khi chạy nhiều core |
| CPU load average là CPU utilization của process | Load average mô tả tải hệ thống, không xác định CPU của PID cụ thể |
| Java thread ID bằng Linux TID | Java ID và native OS TID là định danh khác nhau |
| `tid=0x...` trong HotSpot dump là Linux TID | `nid=0x...` mới thường là native thread ID; `tid` là cấu trúc nội bộ HotSpot |
| TID decimal khớp trực tiếp `nid` hexadecimal | Trên Linux/HotSpot cần chuyển decimal TID sang hex trước khi so sánh |
| `RUNNABLE` chứng minh thread đang dùng CPU | RUNNABLE có thể là chạy, sẵn sàng chạy hoặc ở native path; cần CPU time/sample |
| Thread dump cho biết method tốn CPU chính xác | Thread dump là snapshot; JFR/perf sampling và CPU time cho xu hướng theo thời gian |
| Thread nóng luôn là application worker | GC, JIT, VM và native threads cũng có thể tiêu thụ CPU |
| JFR execution sample đếm mọi method invocation | Đây là sampling thống kê, không phải invocation counter |
| Virtual thread có một OS TID cố định | Virtual thread mount/unmount trên carrier; mapping thay đổi theo thời gian |
| Host CPU percentage phản ánh container headroom | Cần xét quota/cpuset và throttling của container |

## 17. Tự kiểm tra kiến thức

1. Phân biệt process CPU time, thread CPU time và wall-clock time.
2. Vì sao process có thể hiển thị CPU utilization lớn hơn 100%?
3. Dùng `top -H`, `ps -L` và `pidstat -t` để tìm TID nóng như thế nào?
4. Trên Linux/HotSpot, `nid` và `tid` trong thread dump khác nhau ra sao?
5. Vì sao cần đổi TID decimal sang hexadecimal khi đối chiếu `nid`?
6. `RUNNABLE` có đủ chứng minh thread đang tiêu thụ CPU không?
7. Những JVM internal thread nào có thể dùng CPU đáng kể?
8. JFR `jdk.ExecutionSample` giúp tìm method nóng như thế nào và có giới hạn gì?
9. `ThreadMXBean` cung cấp CPU time ra sao? Cần kiểm tra điều kiện nào?
10. Vì sao `ThreadMXBean` không phải lựa chọn profiling per-virtual-thread đáng tin cậy?
11. CPU quota và throttling làm thay đổi cách diễn giải process CPU trong container như thế nào?
12. Xây dựng quy trình từ process CPU cao đến method hoặc native stack nóng.

## 18. Ghi nhớ

Process CPU là tổng thời gian CPU của nhiều thread trong JVM. Hãy xác minh đúng PID, đo CPU theo từng TID bằng OS tools, rồi liên kết native TID với `nid` trong HotSpot thread dump trên nền tảng phù hợp. Thread dump cung cấp snapshot và trạng thái; `RUNNABLE` không tự chứng minh thread đang dùng CPU. JFR execution samples nối thread với Java stack, còn `ThreadMXBean` có thể cung cấp CPU time cho các thread được hỗ trợ. Phải xét GC/JIT/internal threads, native code, container quota và virtual-thread carrier mapping. Chỉ kết luận method nóng sau khi đối chiếu process metrics, per-thread CPU, stack samples và workload trong cùng cửa sổ thời gian.
