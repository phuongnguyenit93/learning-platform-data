# Lấy nhiều thread dump để nhận diện thread tiêu thụ CPU

## 1. Vì sao cần nhiều thread dump?

Khi CPU của một tiến trình JVM tăng cao, việc biết ứng dụng đang có bao nhiêu thread hoặc chỉ chụp một thread dump thường chưa đủ để tìm nguyên nhân. Thread dump là ảnh chụp trạng thái các thread tại một thời điểm. Nó cho biết thread đang ở trạng thái nào và đang đi qua những stack frame nào, nhưng một ảnh chụp đơn lẻ không cho biết thread đã tiêu thụ bao nhiêu CPU trong một khoảng thời gian.

Một thread ở trạng thái `RUNNABLE` có thể đang chạy trên CPU, đang sẵn sàng được scheduler cấp CPU hoặc đang thực thi một lời gọi native. Một thread `WAITING` thường đang chờ sự kiện, lock hoặc công việc khác. Vì vậy, không thể kết luận thread tiêu thụ CPU chỉ bằng cách đếm trạng thái `RUNNABLE`.

Muốn tìm thread thực sự tiêu thụ CPU, hãy kết hợp hai loại bằng chứng:

- **CPU theo thread từ hệ điều hành hoặc JMX:** cho biết thread nào đã dùng CPU trong một khoảng đo.
- **Nhiều thread dump có timestamp:** cho biết thread đó đang thực hiện đoạn code nào và stack có lặp lại hay thay đổi theo thời gian.

Khi cùng một thread có CPU usage cao trong nhiều khoảng đo và xuất hiện ở các stack tương tự trong nhiều dump, ta có cơ sở tốt để điều tra đoạn code tương ứng. Cách làm này giúp thu hẹp phạm vi từ “tiến trình JVM đang dùng CPU cao” xuống thread và đường thực thi cụ thể.

## 2. Quy trình chẩn đoán tổng thể

Một quy trình thực tế gồm các bước sau:

1. Xác định PID của JVM đang có CPU cao và ghi lại thời điểm, mức CPU, số core khả dụng cùng giới hạn CPU của container nếu có.
2. Đo CPU theo từng OS thread trong một khoảng thời gian đủ dài để thấy các thread nổi bật.
3. Chụp nhiều thread dump của cùng PID, cách nhau vài giây và ghi timestamp cho từng dump.
4. Ánh xạ OS thread ID sang `nid` trong thread dump.
5. So sánh CPU của từng thread với tên thread, trạng thái và stack trace qua các lần chụp.
6. Phân loại nguyên nhân: vòng lặp CPU-bound, tranh chấp lock, chờ I/O, GC, JIT hoặc native code.
7. Dùng profiler hoặc JFR để xác nhận hàm tiêu thụ CPU trước khi sửa code hay thay đổi cấu hình.

```mermaid
flowchart TD
    A[CPU tiến trình JVM tăng cao] --> B[Đo CPU theo OS thread]
    B --> C[Chụp nhiều thread dump cùng PID]
    C --> D[Ánh xạ TID với nid]
    D --> E[Đối chiếu CPU, state và stack]
    E --> F{Mẫu hình nào nổi bật?}
    F -->|Stack lặp lại, CPU cao| G[Điều tra vòng lặp hoặc hàm tốn CPU]
    F -->|Nhiều thread chờ cùng lock| H[Điều tra lock owner và contention]
    F -->|GC/JIT/native nổi bật| I[Đối chiếu JFR, GC log, native profiler]
    G --> J[Xác nhận bằng profiling]
    H --> J
    I --> J
    J --> K[Khắc phục và đo lại]
```

## 3. Đo CPU theo từng thread ở hệ điều hành

### 3.1. Linux: xác định thread đang dùng CPU

Trên Linux, `top -H` hiển thị từng thread của một tiến trình. Ví dụ:

```bash
top -H -p 24680
```

Thay `24680` bằng PID JVM thực tế. Cột `PID` trong chế độ thread thường hiển thị thread ID của hệ điều hành (TID). Có thể dùng `ps` để lấy snapshot dạng văn bản:

```bash
ps -L -p 24680 -o pid,tid,pcpu,stat,comm
```

Để lấy CPU theo thread trong một khoảng thời gian, có thể dùng `pidstat` nếu hệ thống đã cài `sysstat`:

```bash
pidstat -t -p 24680 1 10
```

Lệnh trên lấy mẫu mỗi giây trong 10 lần. Hãy ghi lại TID có CPU cao và quan sát xem nó có tiếp tục cao ở các mẫu kế tiếp hay chỉ tăng trong một khoảng ngắn.

CPU phần trăm của một thread trên Linux thường được biểu diễn theo một logical CPU: một thread bận toàn thời gian có thể hiển thị gần 100%. Tổng CPU của tiến trình có thể vượt 100% khi nhiều thread chạy đồng thời trên nhiều core. Cần đọc đúng quy ước của công cụ đang dùng và so sánh với số core hoặc CPU quota mà tiến trình thực sự được cấp.

### 3.2. Container và CPU quota

Trong container, tiến trình có thể nhìn thấy nhiều logical CPU của host nhưng bị giới hạn bởi CPU quota hoặc cpuset. Ví dụ, tiến trình có thể chạy trên máy 16 core nhưng chỉ được cấp quota tương đương 2 core. Khi đó, tổng CPU usage và thời gian throttling phải được đọc cùng nhau.

Nếu CPU của container chạm quota, thread có thể có ít thời gian chạy hơn dù nhiều thread đang `RUNNABLE`. Hãy kiểm tra CPU throttling, CPU quota và cpuset của container trước khi kết luận ứng dụng cần thêm thread hoặc thêm CPU. Tăng số thread trong khi quota không đổi có thể làm tăng tranh chấp và context switching.

### 3.3. Công cụ trên các hệ điều hành khác

Trên Windows, có thể dùng Process Explorer để xem thread của tiến trình Java, TID và mức CPU theo thread. Trên các hệ điều hành khác, chọn công cụ tương đương có thể liệt kê native thread ID và CPU time. Nguyên tắc vẫn giống nhau: lấy TID của thread có CPU cao, rồi đối chiếu với native ID trong thread dump của JVM.

## 4. Chụp nhiều thread dump của cùng JVM

### 4.1. Ưu tiên `jcmd`

Với HotSpot/OpenJDK, `jcmd` thường là lựa chọn thuận tiện để lấy thread dump:

```bash
jcmd 24680 Thread.print -l > thread-1.txt
```

Chờ một khoảng ngắn rồi chụp tiếp cùng PID:

```bash
jcmd 24680 Thread.print -l > thread-2.txt
```

```bash
jcmd 24680 Thread.print -l > thread-3.txt
```

Có thể lấy 3 đến 5 dump cách nhau khoảng 5 đến 10 giây trong một lần điều tra ban đầu. Khoảng cách này chỉ là gợi ý; chọn theo thời gian tồn tại của CPU spike và chi phí chụp dump. Nếu vấn đề chỉ kéo dài vài trăm mili giây, cần công cụ profiling có lấy mẫu liên tục thay vì trông đợi vài dump rời rạc.

`Thread.print -l` yêu cầu JVM in thông tin thread và thông tin lock có liên quan. Có thể dùng `jstack -l <pid>` nếu môi trường có công cụ này, nhưng nên thống nhất một cách chụp và cùng một JVM PID trong toàn bộ chuỗi quan sát.

Ghi timestamp bên ngoài mỗi lần chụp, ví dụ:

```bash
date -Ins
jcmd 24680 Thread.print -l > thread-1.txt
date -Ins
```

Lưu các dump vào nơi có dung lượng phù hợp và bảo vệ chúng theo chính sách dữ liệu vận hành. Thread dump có thể chứa tên class, tên thread, SQL, URL, đường dẫn hoặc dữ liệu nhạy cảm xuất hiện trong stack và thông tin ứng dụng.

### 4.2. Chụp dump an toàn trong production

Thread dump thường nhẹ hơn heap dump, nhưng vẫn có thể tạo áp lực lên JVM, đặc biệt khi có hàng chục nghìn platform thread. Với virtual thread, cách lấy dump và số lượng thread được hiển thị phụ thuộc phiên bản JDK cùng lệnh sử dụng. Không chụp liên tục với tần suất quá cao nếu chưa đánh giá chi phí. Bắt đầu bằng một số ít snapshot, kiểm tra dung lượng file và ảnh hưởng tới latency.

Hãy bảo đảm mọi dump thuộc cùng một PID và cùng một tiến trình chưa bị restart. Nếu JVM restart giữa hai lần chụp, TID có thể được tái sử dụng và các stack không còn thuộc cùng một phiên quan sát.

## 5. Ánh xạ OS thread ID với `nid` trong thread dump

Thread dump HotSpot thường có header tương tự:

```text
"http-worker-17" #142 prio=5 os_prio=0 cpu=18432.50ms elapsed=220.31s tid=0x00007f... nid=0x1a2b runnable
   java.lang.Thread.State: RUNNABLE
        at com.example.parser.Tokenizer.scan(Tokenizer.java:184)
        at com.example.parser.RequestParser.parse(RequestParser.java:92)
        at com.example.http.RequestHandler.handle(RequestHandler.java:61)
```

Trong đó:

- Tên trong dấu ngoặc kép thường là tên thread do ứng dụng hoặc framework đặt.
- `tid` là định danh nội bộ của Java thread trong JVM.
- `nid` là native thread ID mà JVM báo cáo cho hệ điều hành, thường được hiển thị ở dạng hexadecimal trên HotSpot.
- `cpu` và `elapsed` có thể xuất hiện trong header tùy phiên bản và cách tạo dump; hãy kiểm tra định dạng của JVM đang dùng, không phụ thuộc duy nhất vào các trường này.
- Stack trace cho biết các method đang nằm trên đường thực thi tại thời điểm chụp.

Trên Linux, TID do `top -H` hoặc `ps -L` thường ở dạng số thập phân, còn `nid` trong HotSpot dump thường ở dạng hex. Cần đổi TID sang hexadecimal để so khớp. Ví dụ, nếu OS TID là `6699`, chuyển sang hex sẽ là `1a2b`, tương ứng `nid=0x1a2b`.

Có thể đổi bằng shell:

```bash
printf '%x\n' 6699
```

Đừng nhầm `tid` với `nid`. `tid` là ID Java thread; TID của hệ điều hành cần được đối chiếu với `nid`. Cách biểu diễn và khả năng ánh xạ có thể khác theo JVM hoặc hệ điều hành, vì vậy hãy kiểm tra header thread dump của đúng runtime.

Một OS thread có thể kết thúc và ID của nó được tái sử dụng. Khi so sánh nhiều snapshot, hãy kiểm tra thêm tên thread, thời gian sống, stack và thời điểm chụp thay vì chỉ dựa vào một con số ID.

## 6. Đọc nhiều dump để tìm mẫu hình CPU

Một thread tiêu thụ CPU liên tục thường có một số đặc điểm:

- OS CPU sampling cho thấy TID đó dùng CPU cao qua nhiều khoảng đo.
- Cùng `nid` xuất hiện trong nhiều thread dump của cùng JVM.
- Thread thường ở trạng thái `RUNNABLE` trong các snapshot khi nó đang chạy hoặc sẵn sàng chạy.
- Một hoặc nhiều stack frame lặp lại, thường tập trung quanh một đoạn tính toán hoặc vòng lặp.

Ví dụ giả định:

| Quan sát | Dump 1 | Dump 2 | Dump 3 |
|---|---|---|---|
| OS TID / `nid` | 6699 / `0x1a2b` | 6699 / `0x1a2b` | 6699 / `0x1a2b` |
| CPU trong khoảng lấy mẫu | 91% | 96% | 94% |
| Tên thread | `http-worker-17` | `http-worker-17` | `http-worker-17` |
| Trạng thái | `RUNNABLE` | `RUNNABLE` | `RUNNABLE` |
| Stack nổi bật | `Tokenizer.scan` | `Tokenizer.scan` | `Tokenizer.scan` |

Mẫu hình này cho thấy `http-worker-17` là ứng viên rõ ràng để profiling. Có thể đoạn parser đang quét dữ liệu quá nhiều lần, xử lý input bất thường hoặc lặp lại một phép tính đắt đỏ. Thread dump chỉ định vị đường thực thi; profiler mới giúp xác định method và dòng code chiếm bao nhiêu CPU trong toàn bộ khoảng đo.

### 6.1. Stack giống nhau và stack thay đổi

Nếu stack giống nhau trong nhiều dump và thread có CPU cao, thread có thể đang lặp trong cùng method hoặc cùng một đoạn code. Hãy kiểm tra vòng lặp, regex, serialization, parsing, nén/giải nén, tính toán mã hóa, chuyển đổi dữ liệu hoặc xử lý collection lớn.

Nếu stack thay đổi giữa các dump nhưng CPU vẫn cao, thread có thể đang làm nhiều công việc CPU-bound khác nhau. Dùng profiler lấy mẫu để xác định tổng thời gian theo method, call tree và call path.

Nếu cùng một thread xuất hiện nhưng stack chuyển sang `WAITING`, `TIMED_WAITING` hoặc `BLOCKED`, CPU có thể chỉ tăng theo từng đợt. So sánh với CPU time theo khoảng, không gán toàn bộ mức CPU của tiến trình cho thread đó.

### 6.2. `RUNNABLE` không đồng nghĩa đang tiêu thụ CPU

Trong Java, `RUNNABLE` bao gồm thread đang chạy trên CPU và thread có thể chạy nhưng đang chờ scheduler. Một số thao tác native hoặc I/O cũng có thể được thể hiện khác nhau tùy runtime. Vì vậy:

- `RUNNABLE` cộng với CPU usage cao là dấu hiệu đáng điều tra.
- `RUNNABLE` nhưng CPU usage thấp có thể chỉ là thread đang chờ được scheduler cấp CPU hoặc đang ở native call.
- `BLOCKED` thường cho biết thread đang chờ monitor lock.
- `WAITING` và `TIMED_WAITING` thường là chờ điều kiện, queue, future, sleep hoặc cơ chế đồng bộ khác.

Hãy đọc stack và thông tin lock cùng trạng thái. Không kết luận CPU hotspot chỉ từ số thread `RUNNABLE`.

## 7. Đo CPU time theo Java thread bằng ThreadMXBean

`ThreadMXBean` trong `java.lang.management` có thể đọc CPU time tích lũy của Java thread nếu JVM và nền tảng hỗ trợ. Thay vì chỉ nhìn giá trị CPU tích lũy, hãy lấy hai mẫu và tính delta trong cùng một khoảng thời gian.

Ví dụ minh họa:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;

public class ThreadCpuSampler {
    static final class Sample {
        final String name;
        final long cpuNanos;
        final Thread.State state;

        Sample(String name, long cpuNanos, Thread.State state) {
            this.name = name;
            this.cpuNanos = cpuNanos;
            this.state = state;
        }
    }

    static Map<Long, Sample> snapshot(ThreadMXBean bean) {
        Map<Long, Sample> samples = new HashMap<>();

        for (long id : bean.getAllThreadIds()) {
            long cpu = bean.getThreadCpuTime(id);
            ThreadInfo info = bean.getThreadInfo(id, 32);
            if (cpu >= 0 && info != null) {
                samples.put(id, new Sample(
                        info.getThreadName(), cpu, info.getThreadState()));
            }
        }
        return samples;
    }

    public static void main(String[] args) throws InterruptedException {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        if (!bean.isThreadCpuTimeSupported()) {
            throw new IllegalStateException("Thread CPU time is not supported");
        }
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long start = System.nanoTime();
        Map<Long, Sample> before = snapshot(bean);
        Thread.sleep(1_000);
        Map<Long, Sample> after = snapshot(bean);
        long elapsed = System.nanoTime() - start;

        after.forEach((id, current) -> {
            Sample previous = before.get(id);
            if (previous == null || !previous.name.equals(current.name)) {
                return;
            }

            long deltaCpu = current.cpuNanos - previous.cpuNanos;
            if (deltaCpu <= 0) {
                return;
            }

            double oneCorePercent = 100.0 * deltaCpu / elapsed;
            System.out.printf(
                    "id=%d name=%s state=%s cpu=%.1f%% of one core%n",
                    id, current.name, current.state, oneCorePercent);
        });
    }
}
```

Đoạn mã dùng Java thread ID từ `ThreadMXBean`, không phải OS TID và cũng không phải `nid`. Nó hữu ích để tìm Java thread tiêu thụ CPU trong một tiến trình, nhưng không tự ánh xạ được sang dòng `nid` nếu không có thêm thông tin từ JVM hoặc công cụ hệ điều hành.

`getThreadCpuTime()` trả về nanosecond CPU time tích lũy; giá trị âm có nghĩa không lấy được CPU time cho thread đó. `ThreadInfo` có thể là `null` nếu thread đã kết thúc giữa lúc lấy danh sách ID và đọc thông tin. CPU time có thể không được hỗ trợ hoặc bị tắt tùy JVM. Việc bật CPU time có thể cần quyền quản trị phù hợp trong một số môi trường.

Phần trăm trong ví dụ là phần trăm của một logical core. Một thread dùng trọn một core trong toàn bộ khoảng đo sẽ xấp xỉ 100%. Khi cộng nhiều thread, tổng có thể vượt 100%. `ThreadMXBean` thường theo dõi platform thread; với virtual thread, khả năng quan sát và cách quy chiếu CPU phụ thuộc phiên bản JDK và công cụ. Virtual thread được mount lên carrier thread khi chạy, nên cần dùng công cụ hỗ trợ virtual thread hoặc JFR để phân tích đầy đủ.

## 8. Phân biệt CPU-bound, lock contention và chờ I/O

CPU cao không phải lúc nào cũng do một vòng lặp trong code nghiệp vụ. Hãy đối chiếu CPU theo thread với stack và state:

| Dấu hiệu | Stack/state thường gặp | Hướng điều tra |
|---|---|---|
| Vòng lặp CPU-bound | `RUNNABLE`, cùng stack lặp lại, OS CPU cao | Thuật toán, vòng lặp không dừng, regex, parsing, serialization hoặc xử lý dữ liệu quá lớn |
| Lock contention | Nhiều thread `BLOCKED` trên cùng monitor; một thread giữ lock | Tìm lock owner, đoạn code giữ lock lâu và công việc trong critical section |
| Chờ I/O | Stack ở socket, file, driver hoặc native call; CPU thread thấp | Timeout, latency dependency, connection pool và hành vi blocking I/O |
| Thread chờ queue/future | `WAITING` hoặc `TIMED_WAITING` ở queue, park hoặc future | Producer chậm, queue thiếu công việc, dependency chưa hoàn tất hoặc timeout |
| GC tiêu thụ CPU | Thread GC/collector có CPU cao, đi cùng allocation/GC activity | Allocation rate, heap pressure, object churn, cấu hình heap và GC log |
| JIT/compiler tiêu thụ CPU | Thread compiler hoặc compiler worker nổi bật | Warm-up, compile queue, code cache và workload mới |
| Native code tiêu thụ CPU | OS thread có CPU cao nhưng stack Java ít hoặc dừng ở native frame | Native profiler, thư viện JNI, compression, crypto hoặc driver |

Lock contention có thể làm CPU tổng cao nếu thread giữ lock cũng đang tính toán, hoặc nếu có spinning/park-unpark dày. Nhưng các thread đang `BLOCKED` thường không phải thread trực tiếp tiêu thụ nhiều CPU. Hãy tìm thread giữ lock và đo CPU của nó.

Thread dump có thể hiển thị `- waiting to lock` hoặc `- locked` cùng monitor address. Dùng thông tin này để xác định lock owner và các thread phụ thuộc. Đừng chỉ tăng số thread: thêm worker trong khi lock là nút thắt có thể làm số thread chờ tăng mà throughput không cải thiện.

## 9. Đọc stack để tìm nguyên nhân gốc

Sau khi xác định thread CPU cao, bắt đầu từ các frame gần đầu stack và lần ngược qua caller:

1. Tìm method ứng dụng đầu tiên trong stack, bỏ qua các frame runtime/framework không liên quan.
2. Xác định method đó xử lý dữ liệu nào và có thể chạy bao nhiêu lần trong một request.
3. Kiểm tra vòng lặp, đệ quy, regex, sort, hash, serialization, parsing và phép chuyển đổi dữ liệu.
4. Đối chiếu kích thước input, số phần tử, tỷ lệ cache miss, retry và số lần gọi downstream.
5. Kiểm tra xem nhiều request có cùng đi vào một method tốn CPU hay không.
6. Dùng profiler để xem self time và total time, sau đó xác định call path gây tải.

Một method có mặt trong nhiều stack chưa chắc là nguyên nhân gốc. Nó có thể chỉ là caller phổ biến của một hàm tốn CPU sâu hơn. Self time giúp tìm thời gian CPU trực tiếp trong method; total time bao gồm cả các method con. Cần phân biệt hai loại số liệu khi chọn nơi tối ưu.

## 10. Khi thread dump chưa đủ

Thread dump là snapshot rời rạc. Nó có thể bỏ lỡ một hotspot ngắn, không đo chính xác tỷ lệ CPU theo method và không luôn giải thích được native code. Khi các bằng chứng không nhất quán, hãy bổ sung:

- **Java Flight Recorder (JFR):** ghi nhận sự kiện CPU load, execution sample, thread scheduling, allocation, GC và lock contention tùy cấu hình recording.
- **Java Mission Control (JMC):** phân tích recording JFR, call tree, hot method và thời gian theo thread.
- **Async-profiler hoặc profiler tương đương:** lấy mẫu CPU và có thể hỗ trợ phân tích native stack tùy nền tảng.
- **GC log:** xác định CPU tăng có đi cùng chu kỳ GC, allocation pressure hoặc thay đổi collector không.
- **OS profiler:** `perf` trên Linux hoặc công cụ tương đương để kiểm tra native frame, kernel time và scheduler.

Không bật recording hoặc profiler với cấu hình nặng trên production mà chưa đánh giá overhead, dung lượng file và chính sách dữ liệu. Bắt đầu bằng cấu hình sampling phù hợp, thời gian ngắn và kiểm tra tác động lên latency.

## 11. Những sai lầm thường gặp

- **Chụp một dump rồi kết luận:** một snapshot chỉ phản ánh một thời điểm. Chụp nhiều dump và đối chiếu CPU theo khoảng.
- **Đếm `RUNNABLE` để tìm CPU hotspot:** trạng thái này không chứng minh thread đang dùng CPU. Đối chiếu OS CPU hoặc CPU time.
- **Nhầm `tid` với `nid`:** hai ID thuộc hai lớp khác nhau. Dùng OS TID để tìm `nid` theo định dạng của JVM.
- **So sánh dump của hai PID khác nhau:** JVM có thể đã restart. Xác minh PID, thời điểm và process uptime.
- **Dùng CPU tích lũy thay cho delta:** thread chạy lâu tự nhiên có CPU time lớn. Tính chênh lệch trong cùng khoảng đo.
- **Nhầm phần trăm một core với phần trăm toàn máy:** tổng CPU nhiều thread có thể vượt 100%. Ghi rõ mẫu số và số core/quota.
- **Tăng thread pool khi CPU đã bão hòa:** thêm thread có thể tăng tranh chấp CPU và context switching. Tối ưu work per request hoặc tăng năng lực có kiểm soát.
- **Bỏ qua GC/JIT/native thread:** CPU của tiến trình không chỉ đến từ thread nghiệp vụ. Phân loại theo tên thread, stack, JFR và GC log.
- **Dùng thread dump để khẳng định một method là nguyên nhân:** stack chỉ cho biết vị trí tại snapshot. Dùng profiler để xác nhận self time và call tree.

## 12. Checklist điều tra CPU

- Đã xác định đúng PID, process uptime, container và CPU quota chưa?
- Đã đo CPU theo OS thread trong nhiều khoảng liên tiếp chưa?
- Đã chụp 3–5 thread dump cùng PID với timestamp chưa?
- Đã ánh xạ TID hệ điều hành sang `nid` đúng định dạng chưa?
- Đã so sánh tên thread, state và stack qua các dump chưa?
- Đã phân biệt CPU time với wall-clock time và CPU một core với toàn máy chưa?
- Đã xem thread giữ lock nếu có nhiều thread `BLOCKED` chưa?
- Đã kiểm tra GC, JIT và native thread chưa?
- Đã dùng JFR/profiler để xác nhận hotspot trước khi sửa chưa?
- Sau thay đổi, đã đo lại CPU, throughput, latency và queue depth dưới cùng loại tải chưa?

## 13. Kết luận

Nhiều thread dump giúp nhìn thấy mẫu hình thực thi theo thời gian, nhưng chỉ có giá trị chẩn đoán CPU khi được đối chiếu với CPU time theo từng OS thread hoặc Java thread. Hãy xác định thread dùng CPU cao, ánh xạ TID sang `nid`, so sánh stack và trạng thái qua nhiều snapshot, rồi dùng profiler hoặc JFR để xác nhận method gây tải.

Khi phân biệt rõ CPU-bound, lock contention, chờ I/O, GC, JIT và native code, việc xử lý sẽ tập trung vào đúng nút thắt. Sau khi sửa, đo lại trong cùng điều kiện tải để xác nhận CPU giảm mà throughput, latency và độ ổn định của runtime vẫn đáp ứng yêu cầu.
