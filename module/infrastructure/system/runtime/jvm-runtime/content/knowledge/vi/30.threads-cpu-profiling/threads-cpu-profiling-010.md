# Đặt giả thuyết nguyên nhân rồi kiểm chứng bằng tải và dấu thời gian

## 1. Mục tiêu: biến triệu chứng thành giả thuyết có thể bác bỏ

Khi một dịch vụ Java chậm, CPU tăng hoặc request không hoàn tất, việc xem một thread dump hay một biểu đồ CPU riêng lẻ thường chưa đủ để tìm nguyên nhân. Cùng một triệu chứng p99 tăng có thể xuất phát từ vòng lặp tính toán, lock contention, I/O chậm, thread pool cạn, GC pause, CPU throttling hoặc dependency bên ngoài.

Cách điều tra có hiệu quả là đặt một giả thuyết cụ thể rồi kiểm chứng bằng workload có kiểm soát và các nguồn dữ liệu có timestamp đồng bộ. Mỗi phép thử cần trả lời:

1. Triệu chứng nào đang được giải thích và xuất hiện trong điều kiện tải nào?
2. Cơ chế nào được nghi ngờ: CPU-bound, blocking, contention, starvation, GC hay throttling?
3. Nếu giả thuyết đúng, thread dump, CPU time, JFR hoặc OS metrics sẽ thể hiện điều gì?
4. Nếu giả thuyết sai, bằng chứng nào sẽ mâu thuẫn với dự đoán?
5. Bản sửa có cải thiện latency/throughput mà không làm xấu error rate và tài nguyên khác không?

Mục tiêu không phải thu thập thật nhiều dump. Mục tiêu là thu thập đúng bằng chứng, trong cùng cửa sổ tải, đủ để phân biệt các nguyên nhân cạnh tranh.

## 2. Phân biệt CPU time, wall-clock time và latency

### 2.1. CPU time

CPU time là thời gian CPU thực sự chạy một thread hoặc process. Nếu một thread chạy tính toán liên tục, CPU time của nó tăng nhanh. Nếu thread chờ socket, monitor hoặc semaphore, wall-clock time vẫn trôi nhưng CPU time tăng rất ít.

Trên máy nhiều core, tổng CPU time của process có thể tăng nhanh hơn thời gian thực. Ví dụ, nhiều thread cùng chạy trong một giây có thể tiêu thụ hơn một CPU-second.

### 2.2. Wall-clock time

Wall-clock time là thời gian thực trôi qua giữa hai mốc. Nó bao gồm:
- Thời gian thread được CPU lập lịch.
- Thời gian chờ lock/monitor.
- Thời gian chờ network, disk hoặc database.
- Thời gian sleep/park.
- Thời gian bị scheduler trì hoãn hoặc CPU quota throttling.

Wall-clock profile vì vậy có thể làm nổi bật những đường gọi dành nhiều thời gian chờ, trong khi CPU profile tập trung vào phần đang chạy trên CPU.

### 2.3. Request latency

Latency của request thường bao gồm thời gian xử lý trong ứng dụng và thời gian chờ dependency, queue, scheduler hoặc lock. Một request p99 cao không đồng nghĩa CPU của process cao.

Ví dụ:
- CPU 95%, nhiều thread RUNNABLE và cùng một method xuất hiện dày trong CPU profile: nghi CPU-bound.
- CPU 20%, nhiều thread BLOCKED trên cùng lock: nghi contention.
- CPU thấp, thread chờ socket/database và downstream latency tăng: nghi blocking dependency.
- CPU thấp so với nhu cầu nhưng cgroup throttling cao: nghi CPU quota.

Phải đo latency cùng CPU time và trạng thái thread để tránh chọn nhầm cách sửa.

## 3. Nhận diện trạng thái thread

Java thread dump thường thể hiện các trạng thái sau:

| Trạng thái | Ý nghĩa | Câu hỏi điều tra |
|---|---|---|
| RUNNABLE | Thread có thể chạy hoặc đang thực thi; trạng thái này cũng có thể xuất hiện khi gọi native code | Thread có thực sự tiêu thụ CPU không? |
| BLOCKED | Thread đang chờ monitor intrinsic lock | Ai đang giữ monitor? Có nhiều thread cùng chờ không? |
| WAITING | Thread chờ vô thời hạn một điều kiện hoặc thao tác đồng bộ | Nó chờ queue, future, condition hay join? |
| TIMED_WAITING | Thread chờ có thời hạn, ví dụ sleep, timed wait hoặc park | Đây có phải hành vi bình thường hay timeout/retry? |
| TERMINATED | Thread đã kết thúc; thường không còn xuất hiện trong danh sách live thread | Thread có bị tạo và kết thúc quá thường xuyên không? |

RUNNABLE không đảm bảo thread đang chạy trên CPU tại đúng thời điểm dump. BLOCKED chủ yếu mô tả chờ monitor; thread chờ I/O hoặc synchronizer khác có thể hiện WAITING/TIMED_WAITING hoặc trạng thái native tùy JVM.

Một thread dump là snapshot tại một thời điểm. Muốn biết thread có tiến triển hay không, hãy so sánh nhiều snapshot và ghép với CPU samples.

## 4. Các nhóm nguyên nhân thường gặp

### 4.1. CPU-bound

Ví dụ: vòng lặp tính toán, regex tốn kém, serialize/deserialize lớn, hash/compression, thuật toán có độ phức tạp cao hoặc xử lý cùng dữ liệu lặp lại.

Dấu hiệu:
- Process CPU cao so với quota được cấp.
- Một số thread có CPU time tăng mạnh.
- Nhiều sample trong CPU profile tập trung ở một hoặc vài call path.
- Thread thường ở trạng thái RUNNABLE.
- Throughput không tăng tương ứng khi tăng concurrency; p99 có thể xấu đi do tranh CPU.

### 4.2. Lock contention

Nhiều thread cần cùng monitor, synchronized block hoặc lock. Một thread giữ lock lâu khiến các thread khác chờ.

Dấu hiệu:
- Nhiều thread BLOCKED trên cùng monitor hoặc lock owner.
- Thread dump lặp lại cho thấy cùng nhóm thread chờ.
- JFR ghi nhận monitor contention hoặc thread park kéo dài.
- CPU có thể thấp nếu phần lớn thread đang chờ; cũng có thể cao nếu lock được giữ trong đoạn tính toán.

### 4.3. Blocking I/O và dependency chậm

Thread chờ network, database, filesystem hoặc RPC. CPU có thể thấp trong khi request latency và thread occupancy tăng.

Dấu hiệu:
- Stack trace dừng ở socket read, JDBC, HTTP client hoặc native I/O.
- JFR có socket/file I/O events nếu đã bật và runtime hỗ trợ.
- Downstream latency hoặc connection pool wait tăng cùng thời điểm.
- Thread pool cạn vì worker bị giữ trong các lời gọi blocking.

### 4.4. Thread pool starvation

Worker pool có số thread hữu hạn. Nếu tất cả worker đang chờ một dependency hoặc chờ task khác trong cùng pool, task mới có thể nằm trong queue dù CPU còn rảnh.

Dấu hiệu:
- Queue depth tăng.
- Active worker chạm max pool size.
- Nhiều worker có stack tương tự và không tiến triển.
- Request latency tăng nhưng CPU không nhất thiết cao.

### 4.5. GC, safepoint và CPU throttling

GC có thể dùng CPU đáng kể, gây stop-the-world pause hoặc concurrent work. CPU quota trong container cũng có thể làm JVM bị throttling dù host còn CPU rảnh.

Đối chiếu GC log/JFR với request latency, process CPU và cgroup cpu.stat. Không quy mọi CPU spike cho application code.

## 5. Viết giả thuyết có thể kiểm chứng

Một giả thuyết tốt cần chỉ rõ triệu chứng, cơ chế, dự đoán và cách bác bỏ.

Ví dụ:

~~~text
Triệu chứng:
  p99 tăng khi tải đạt khoảng 800 request/giây, CPU process gần quota.

Giả thuyết:
  Một đường gọi serialize JSON tiêu thụ CPU cao trên worker threads.

Dự đoán nếu đúng:
  CPU profile có tỷ trọng sample lớn tại serializer và các method con.
  Thread dump cho thấy nhiều worker RUNNABLE trong cùng call path.
  CPU time của worker tăng theo số request.
  Giảm chi phí serialize sẽ giảm CPU/request và p99 ở cùng offered load.

Bác bỏ nếu:
  CPU samples phân tán hoặc tập trung ở GC/native code.
  Worker chủ yếu chờ socket/lock.
  CPU throttling hoặc downstream latency giải thích được p99.
~~~

Không viết giả thuyết kiểu “thread có vấn đề” hoặc “CPU bị leak”. Nếu không thể nêu bằng chứng dự kiến, giả thuyết chưa đủ cụ thể để kiểm chứng.

### 5.1. Mỗi lần thử một nguyên nhân chính

Không cùng lúc tăng thread pool, thay collector, đổi timeout và tối ưu serializer. Nếu kết quả cải thiện, sẽ không biết thay đổi nào tạo tác động.

Một phép thử có thể thay đổi một nhóm tham số gắn chặt với cùng cơ chế, nhưng phải ghi rõ. Ưu tiên sửa một call path hoặc một giới hạn tài nguyên tại mỗi lượt.

## 6. Chuẩn hóa tải và môi trường

### 6.1. Ghi workload cụ thể

Mỗi lần chạy phải cố định hoặc ghi rõ:
- Request mix và tỷ lệ từng endpoint.
- Payload size và phân bố dữ liệu.
- Offered arrival rate hoặc concurrency.
- Ramp-up, warmup và thời lượng đo.
- Dataset, cache state và trạng thái database.
- Dependency version/latency.
- Số instance, CPU quota và memory limit.
- JDK vendor/version, collector và JVM flags.

Không chỉ ghi “tải cao”. Cần biết tải được tạo theo tốc độ request hay số virtual user, vì hai cách tạo tải có thể cho kết quả khác nhau khi hệ thống bắt đầu chậm.

### 6.2. Offered load và achieved throughput

Offered load là lượng request load generator cố gửi; achieved throughput là lượng ứng dụng thực sự hoàn tất. Khi hệ thống bão hòa, achieved throughput có thể giảm dù offered load không đổi.

Ghi cả hai. Nếu chỉ ghi completed requests, có thể bỏ qua request bị queue hoặc timeout trước khi được xử lý. Với benchmark latency, dùng load generator có khả năng kiểm soát arrival rate và ghi nhận coordinated omission nếu có.

### 6.3. Warmup và measurement window

JIT compilation, class loading, cache population và connection initialization làm giai đoạn đầu khác steady state. Tách warmup khỏi measurement hoặc định nghĩa warmup là một phần của bài kiểm tra startup.

Giữ measurement duration và sampling interval giống nhau giữa baseline và candidate. Chạy nhiều lượt để ước lượng độ biến động.

### 6.4. Kiểm soát nhiễu

Theo dõi CPU throttling, noisy neighbor, host memory pressure, swap, disk I/O và downstream variation. Tránh chạy hai candidate cùng tranh tài nguyên trên một host nếu không có cách cô lập.

Nếu môi trường hoặc workload thay đổi đáng kể giữa hai lượt, kết quả cần được đánh dấu inconclusive hoặc chạy lại.

## 7. Đồng bộ timestamp và xây timeline

### 7.1. Dùng một chuẩn thời gian

Ghi timestamp theo ISO 8601 và timezone, ví dụ:

~~~text
2026-12-05T14:32:10.125Z
2026-12-05T21:32:10.125+07:00
~~~

Đồng bộ host, container, application log, APM và load generator bằng NTP hoặc cơ chế thời gian của môi trường. Ghi cả thời điểm bắt đầu/kết thúc recording và lệnh capture.

JFR có timeline nội bộ; khi đối chiếu với log ngoài process, phải giữ metadata thời gian của recording và biết clock offset của host.

### 7.2. Ghi timeline sự kiện

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Bắt đầu load | Load generator |
| T1 | Offered load đạt mục tiêu | Load generator |
| T2 | p99 bắt đầu tăng | APM |
| T3 | CPU/thread/GC event thay đổi | OS/JVM metrics |
| T4 | Lấy thread dump và bắt đầu JFR | Capture manifest |
| T5 | Dừng load và drain | Load generator |
| T6 | Candidate đạt steady state hoặc tiếp tục suy giảm | APM/JVM/OS |

Tương quan thời gian giúp chọn đoạn profile cần xem. Nó chưa tự chứng minh quan hệ nhân quả; cần kiểm tra stack, event và phép thử thay đổi.

### 7.3. Dùng monotonic duration khi tính thời gian

Để tính thời lượng trong một process, dùng monotonic clock như System.nanoTime() thay vì trừ hai wall-clock timestamp có thể bị điều chỉnh. Wall-clock timestamp vẫn cần để ghép log giữa hệ thống.

## 8. Thu thập process và per-thread CPU trên Linux

### 8.1. Process snapshot

~~~bash
date -Is
ps -p <pid> -o pid,etime,%cpu,%mem,rss,vsz,nlwp,args
pidstat -p <pid> 1 10
~~~

Ghi process CPU, memory và số OS thread. Trên Linux, process CPU có thể vượt 100% nếu công cụ biểu diễn tổng sử dụng trên nhiều core; kiểm tra cách hiển thị của công cụ trước khi so sánh.

### 8.2. Per-thread CPU

~~~bash
top -H -p <pid>
ps -L -p <pid> -o pid,tid,psr,stat,pcpu,comm
pidstat -t -p <pid> 1 10
~~~

Các lệnh này giúp xác định native thread nào đang tiêu thụ CPU. Chụp nhiều interval thay vì chỉ một khoảnh khắc để phân biệt thread liên tục bận với một spike ngắn.

### 8.3. Đối chiếu Linux TID với thread dump

Trong HotSpot trên Linux, thread dump có thể in native thread ID dưới dạng hex trong trường nid. Lệnh top/ps thường hiển thị TID ở dạng thập phân. Có thể đổi TID decimal sang hexadecimal:

~~~bash
printf '%x\n' <tid>
~~~

So sánh giá trị hex với nid trong thread dump. Không nhầm:
- Linux TID: ID native thread của kernel, thường hiển thị decimal trong ps.
- nid trong HotSpot dump: native thread ID, thường hiển thị hexadecimal.
- Java thread ID: ID do JVM/ThreadMXBean cung cấp; không đảm bảo bằng Linux TID.

Cách hiển thị có thể khác giữa JVM vendor và OS. Xác minh định dạng trong dump của runtime đang dùng.

## 9. Lấy và so sánh thread dump

### 9.1. Dùng jcmd

~~~bash
jcmd <pid> Thread.print -l
~~~

Có thể dùng jstack -l nếu phù hợp với JDK và môi trường. Ghi output nguyên bản cùng timestamp, PID và host/container.

Thread dump thường chứa:
- Thread name, Java thread ID và native ID nếu runtime cung cấp.
- State và stack trace.
- Monitor đang giữ hoặc chờ.
- Ownable synchronizer/lock information nếu được hỗ trợ.
- Deadlock report nếu JVM phát hiện được.

### 9.2. Lấy nhiều snapshot

Với nghi ngờ contention, deadlock, starvation hoặc thread bị kẹt, lấy khoảng ba snapshot cách nhau 5–10 giây nếu process chịu được.

So sánh:
- Thread nào giữ nguyên stack qua các snapshot?
- Thread nào chờ cùng monitor/lock?
- Lock owner có thay đổi hoặc tiến triển không?
- Số RUNNABLE/BLOCKED/WAITING thay đổi ra sao?
- Worker pool có đầy và queue tiếp tục tăng không?
- Thread nào có native ID trùng với TID CPU cao?

Không lấy dump liên tục mỗi giây trên process đang quá tải. Một dump đơn lẻ không thể chứng minh deadlock hoặc xác định CPU hotspot.

### 9.3. Đọc trạng thái trong ngữ cảnh

Nhiều thread WAITING có thể là bình thường nếu chúng đang chờ queue. Nhiều thread RUNNABLE có thể gồm thread đang thực thi lẫn thread đang ở native call. Phải kết hợp CPU time/per-thread CPU và nhiều snapshot.

Nếu thread dump cho thấy một thread giữ monitor trong khi nhiều thread khác BLOCKED, xác định code path giữ lock và thời gian giữ. Nếu worker chờ network, kiểm tra timeout, connection pool và downstream trước khi tăng số thread.

## 10. Dùng ThreadMXBean đo CPU time theo Java thread

ThreadMXBean có thể đo CPU time tích lũy cho Java platform thread nếu JVM và OS hỗ trợ, và nếu tính năng được bật. ID truyền vào getThreadCpuTime là Java thread ID do ThreadMXBean cung cấp, không phải Linux TID.

Ví dụ sampler đơn giản đo delta CPU time giữa hai snapshot:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class ThreadCpuSampler {
    private static Map<Long, Long> snapshot(ThreadMXBean bean) {
        Map<Long, Long> values = new HashMap<Long, Long>();
        for (long id : bean.getAllThreadIds()) {
            long cpuNanos = bean.getThreadCpuTime(id);
            if (cpuNanos >= 0) {
                values.put(id, cpuNanos);
            }
        }
        return values;
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isThreadCpuTimeSupported()) {
            System.out.println("Thread CPU time is not supported");
            return;
        }

        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        Map<Long, Long> before = snapshot(bean);
        TimeUnit.SECONDS.sleep(2);
        Map<Long, Long> after = snapshot(bean);

        for (Map.Entry<Long, Long> entry : after.entrySet()) {
            Long oldValue = before.get(entry.getKey());
            if (oldValue == null) {
                continue;
            }

            long deltaNanos = entry.getValue() - oldValue;
            if (deltaNanos <= 0) {
                continue;
            }

            ThreadInfo info = bean.getThreadInfo(entry.getKey());
            String name = info == null ? "thread-ended" : info.getThreadName();

            System.out.printf(
                "javaThreadId=%d name=%s cpuDeltaMs=%.2f%n",
                entry.getKey(), name, deltaNanos / 1_000_000.0
            );
        }
    }
}
~~~

Lưu ý:
- Quyền bật CPU time monitoring có thể bị hạn chế bởi Security Manager hoặc policy/runtime.
- Giá trị -1 nghĩa là không có số liệu cho thread đó.
- Thread có thể kết thúc giữa hai snapshot; ID có thể không còn hợp lệ.
- ThreadMXBean chủ yếu quan sát platform thread; không dùng nó để suy ra CPU time của từng virtual thread.
- Sampling quá thường xuyên tạo thêm overhead. Dùng interval đủ dài cho mục tiêu điều tra.

Sampler này giúp xếp hạng Java thread theo CPU time delta. Nó không thay thế profiler stack sampling vì không cho biết method nào trong thread tiêu thụ CPU.

## 11. Java Flight Recorder cho CPU và thread activity

### 11.1. JFR cung cấp loại bằng chứng nào?

Tùy JDK, recording settings và event configuration, JFR có thể ghi:
- Execution samples để quan sát stack đang chạy.
- Native method samples nếu runtime hỗ trợ.
- Thread CPU/load events.
- Monitor contention và thread park.
- Thread start/end.
- Garbage collection và safepoint.
- Allocation samples.
- Socket/file I/O events.

Kiểm tra event có trong JDK mục tiêu và recording settings thực tế. Không giả định mọi event đều được bật trong mọi profile.

### 11.2. Ghi recording có thời lượng giới hạn

Với JDK hỗ trợ JFR qua jcmd:

~~~bash
jcmd <pid> JFR.start name=thread-cpu settings=profile duration=60s filename=thread-cpu.jfr
~~~

Sau khi recording hoàn tất:

~~~bash
jfr summary thread-cpu.jfr
jfr print --events jdk.ExecutionSample,jdk.NativeMethodSample thread-cpu.jfr
~~~

Event list và lệnh jfr print phụ thuộc JDK. Nếu NativeMethodSample không có trong runtime hoặc recording, bỏ event đó và kiểm tra danh sách event có sẵn.

Dùng cùng JDK, settings, duration và load window khi so sánh baseline/candidate. Profile settings có overhead; bắt đầu bằng recording ngắn và đánh giá ảnh hưởng.

### 11.3. Phân tích JFR theo giả thuyết

- CPU-bound: xem ExecutionSample, stack và method xuất hiện thường xuyên.
- Lock contention: xem monitor contention, thread park và lock duration nếu event được ghi.
- Blocking I/O: xem socket/file I/O và thời gian thread chờ.
- GC: ghép GC events và safepoint với latency/CPU.
- Thread lifecycle: xem thread start/end tăng bất thường.

JFR event là bằng chứng theo sampling hoặc event threshold; không phải mọi method invocation đều được ghi. Đọc event count, duration, stack trace và recording configuration trước khi kết luận.

## 12. CPU profiler, wall-clock profiler và lock profiler

### 12.1. CPU profiling

CPU profiler lấy mẫu stack của thread khi đang chạy trên CPU. Nó giúp tìm method/call path tiêu thụ phần lớn CPU samples.

Ví dụ với async-profiler nếu đã cài và tương thích:

~~~bash
asprof -e cpu -d 30 -f cpu.html <pid>
~~~

Lệnh, tên executable và event hỗ trợ tùy phiên bản async-profiler. Xác nhận quyền attach, JDK/OS compatibility và hướng dẫn của phiên bản đang dùng.

### 12.2. Wall-clock profiling

Wall-clock profiler lấy mẫu thread trong cả thời gian chạy và chờ. Nó có thể làm nổi bật call path dành nhiều thời gian blocked, sleeping, parked hoặc chờ dependency.

Ví dụ:

~~~bash
asprof -e wall -d 30 -f wall.html <pid>
~~~

Wall-clock profile không phải CPU profile. Một stack rộng trong wall profile có thể phản ánh thời gian chờ nhiều chứ không phải CPU tiêu thụ cao.

### 12.3. Lock profiling

Lock profiler hoặc JFR monitor contention events giúp tìm lock gây chờ. Một số bản async-profiler hỗ trợ event lock với semantics phụ thuộc phiên bản.

~~~bash
asprof -e lock -d 30 -f lock.html <pid>
~~~

Kiểm tra event list của phiên bản cụ thể trước khi dùng. Không bật CPU, wall, lock, allocation và mọi profiler đồng thời nếu chưa đo overhead.

### 12.4. Linux perf

Nếu kernel và quyền cho phép, perf có thể lấy CPU call stack:

~~~bash
perf record -F 99 -g -p <pid> -- sleep 30
perf report
~~~

Kết quả phụ thuộc kernel symbols, frame pointers, JIT symbol integration và quyền perf_event. Với Java, cần công cụ/hỗ trợ phù hợp để ánh xạ JIT code thành method name; nếu không, một phần stack có thể hiện dưới dạng địa chỉ hoặc symbol không rõ.

## 13. Đọc flame graph đúng cách

Flame graph tổng hợp stack samples:
- Chiều rộng biểu diễn tỷ trọng sample của stack/frame trong tập mẫu.
- Chiều cao biểu diễn độ sâu call stack.
- Frame rộng cho biết nhiều sample đi qua frame đó.
- Frame trên cùng thường là leaf/hot method trong stack đã lấy mẫu.
- Flame graph không phải biểu đồ timeline; trục ngang không biểu diễn thời gian trôi qua.

Khi đọc:
1. Xem loại profile là CPU, wall hay lock.
2. Xác nhận khoảng tải và thời lượng recording.
3. Tìm frame rộng, sau đó mở rộng caller/callee để hiểu call path.
4. Phân biệt self time và inclusive time theo công cụ.
5. Xác định method thuộc application, framework, JDK, GC hay native library.
6. Kiểm chứng bằng một thay đổi nhỏ và profile lại cùng workload.

Không tối ưu method chỉ vì nó xuất hiện trong flame graph. Nếu nó là nơi tập trung sample nhưng không thuộc code có thể thay đổi, hãy tìm caller hoặc cấu hình tạo ra lượng công việc đó.

## 14. Ma trận giả thuyết và bằng chứng

| Giả thuyết | Dự đoán | Bằng chứng cần tìm | Phép thử kiểm chứng |
|---|---|---|---|
| Hot method CPU-bound | CPU cao, stack lặp lại trong CPU profile | ExecutionSample, per-thread CPU, RUNNABLE | Tối ưu call path và chạy cùng offered load |
| Lock contention | Nhiều thread chờ cùng lock | Thread dump lặp lại, monitor contention | Thu hẹp critical section hoặc giảm chia sẻ lock |
| Blocking dependency | CPU thấp, worker chờ I/O | Stack I/O, JFR socket event, downstream latency | Stub/benchmark dependency hoặc điều chỉnh timeout/pool |
| Thread pool starvation | Queue tăng, worker không rảnh | Active=max, queue depth, thread dump | Tách pool hoặc loại bỏ chờ đồng bộ trong worker |
| Thread creation leak | Thread count tăng qua chu kỳ | ThreadMXBean, OS TID count, thread start events | Sửa executor lifecycle và chạy lặp |
| GC CPU/pause | Spike trùng GC/safepoint | GC log, JFR GC events, GC worker stacks | Kiểm tra allocation/live set và workload |
| CPU quota throttling | Throttled time tăng khi p99 xấu | cgroup cpu.stat, cpu.max, process CPU | Thử quota phù hợp hoặc giảm CPU/request |
| Busy spin/retry | CPU cao dù throughput thấp | CPU samples ở spin/retry path, nhiều RUNNABLE | Giới hạn retry/backoff và đo lại |

Một giả thuyết có thể bị bác bỏ. Nếu bằng chứng không khớp dự đoán, ghi rõ điều gì không khớp và chuyển sang giả thuyết tiếp theo.

## 15. Ví dụ thực hành: p99 tăng khi tải tăng

Một API có p99 tăng mạnh khi offered load vượt một ngưỡng. Process CPU cũng tăng nhưng chưa rõ do serializer, lock hay GC.

### 15.1. Đặt giả thuyết ban đầu

Giả thuyết A: serializer là CPU hotspot. Dự đoán CPU profile có một call path rộng liên quan serializer; nhiều worker RUNNABLE; CPU/request tăng theo payload size.

Giả thuyết B: lock contention trong cache. Dự đoán nhiều worker BLOCKED hoặc parked trên lock tương tự; monitor contention tăng; wall-clock profile rộng ở critical section.

Giả thuyết C: downstream chậm làm cạn worker pool. Dự đoán CPU thấp hơn mức quota; nhiều worker chờ socket; queue depth và connection wait tăng; downstream latency tương quan với p99.

### 15.2. Thu thập baseline

1. Ghi JDK, flags, image digest, CPU quota và số instance.
2. Cố định request mix, payload, offered rate và warmup.
3. Chụp process/per-thread CPU và cgroup cpu.stat.
4. Lấy ba thread dump cách nhau 5–10 giây trong đoạn p99 cao.
5. Ghi JFR profile 60 giây trong cùng cửa sổ tải.
6. Lưu APM p50/p95/p99, throughput, error rate, queue depth và dependency latency.

### 15.3. Phân tích và chọn phép thử

Nếu CPU profile tập trung ở serializer và thread RUNNABLE, tạo candidate tối ưu serialization hoặc giảm payload work. Nếu dump cho thấy contention, thử thu hẹp critical section. Nếu stack chờ socket và downstream latency tăng, xử lý dependency/pool thay vì tăng CPU.

Mỗi candidate chỉ thay đổi một cơ chế chính. Chạy lại cùng offered load, warmup, duration và measurement interval.

### 15.4. Tiêu chí xác nhận

Bản sửa chỉ được xem là có bằng chứng hỗ trợ khi:
- p99 cải thiện ở cùng offered load.
- Throughput hoàn tất tăng hoặc giữ mục tiêu.
- Error/timeout rate không tăng.
- CPU/request hoặc wait time của cơ chế nghi ngờ giảm.
- Không chuyển bottleneck sang GC, queue hoặc downstream.
- Kết quả lặp lại qua nhiều lượt.

## 16. Đánh giá kết quả và ngưỡng dừng

### 16.1. Bảng so sánh baseline/candidate

| Metric | Baseline | Candidate | Tiêu chí |
|---|---:|---:|---|
| Offered load | Giá trị đo | Giá trị đo | Cùng mức |
| Achieved throughput | Giá trị đo | Giá trị đo | Không giảm ngoài ngưỡng |
| p95/p99 latency | Giá trị đo | Giá trị đo | Cải thiện mục tiêu |
| Error/timeout rate | Giá trị đo | Giá trị đo | Không tăng |
| Process CPU / CPU per request | Giá trị đo | Giá trị đo | Phù hợp giả thuyết |
| CPU throttling | Giá trị đo | Giá trị đo | Không tăng bất thường |
| Thread count/queue depth | Giá trị đo | Giá trị đo | Không tích lũy hoặc cạn pool |
| Lock wait / I/O wait | Giá trị đo | Giá trị đo | Giảm đúng cơ chế |
| GC pause/CPU | Giá trị đo | Giá trị đo | Không chuyển regression sang GC |

Không điền số dự đoán vào cột kết quả. Lưu raw profile, dump, logs và dashboard query đi kèm.

### 16.2. Điều kiện dừng

Dừng phép thử khi error rate hoặc p99 vượt ngưỡng an toàn, queue tăng không kiểm soát, dependency bị quá tải, CPU/memory quota bị chạm kéo dài, process restart/OOM hoặc profiler tạo overhead làm thay đổi đáng kể workload.

Ghi thời điểm dừng và trạng thái cuối. Không kéo dài test chỉ để có thêm dữ liệu khi hệ thống đã vượt ngưỡng dừng.

### 16.3. Kết quả inconclusive

Ghi INCONCLUSIVE nếu offered load khác nhau, environment noisy, recording thiếu đúng cửa sổ triệu chứng, profiler overhead quá lớn, thread ID mapping không chắc chắn hoặc hai giả thuyết cho kết quả tương tự.

Không chọn một nguyên nhân chỉ vì nó có vẻ hợp lý. Thiết kế phép thử nhỏ hơn để tách các yếu tố.

## 17. Mẫu phiếu giả thuyết và capture

~~~text
Incident / experiment ID:
Application build / revision:
JDK vendor/version/build:
OS/kernel:
Container CPU quota / memory limit:
JVM flags / collector:

Symptom:
Affected endpoint/job:
Start time / end time / timezone:
SLO impact:
Offered load / achieved throughput:
Request mix / payload / concurrency:

Hypothesis:
Expected thread state:
Expected CPU/JFR/profile evidence:
Expected timestamp correlation:
Evidence that would disprove the hypothesis:

Baseline:
  Process CPU:
  Per-thread CPU:
  Thread dump timestamps:
  JFR recording/settings:
  CPU/wall/lock profile:
  GC log:
  Queue and dependency metrics:
  cgroup throttling:

Candidate change:
Measurement window:
Sampling interval:
Repeated runs:

Results:
  p95/p99:
  Throughput:
  Errors:
  CPU/request:
  Thread/queue:
  Lock/I/O wait:
  GC:
  CPU throttling:

Decision: CONFIRMED / REJECTED / INCONCLUSIVE
Rollback:
Next hypothesis:
Artifact paths and checksums:
~~~

Giữ command line, timestamp, recording settings và raw output. Nếu đã redacted dữ liệu nhạy cảm, ghi lại artifact gốc được lưu ở đâu và ai có quyền truy cập.

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| Kết luận CPU-bound chỉ từ p99 | Latency có thể do chờ lock/I/O | Ghép CPU time, thread state và profile |
| Coi RUNNABLE luôn là đang chạy CPU | Có thể đang ở native call hoặc chờ scheduler | Đối chiếu per-thread CPU |
| Dùng Java thread ID làm Linux TID | Hai ID không đồng nhất | Dùng nid/native ID và đổi decimal/hex khi cần |
| Chỉ lấy một thread dump | Snapshot không cho biết tiến triển | Lấy vài snapshot có khoảng cách |
| Dùng CPU profile để tìm blocking | CPU profile bỏ phần lớn thời gian chờ | Dùng wall/lock profile và JFR events |
| Coi flame graph là timeline | Chiều ngang là tỷ trọng samples, không phải thời gian | Đọc như cấu trúc stack aggregation |
| Chạy profiler ở baseline nhưng không ở candidate | Overhead và coverage khác nhau | Giữ settings/duration tương đương |
| Tăng thread pool ngay khi queue tăng | Có thể tăng contention và memory | Xác định worker đang CPU, lock hay I/O wait |
| Bỏ qua CPU quota | Host còn CPU nhưng container vẫn bị throttling | Đọc cgroup cpu.max/cpu.stat |
| So sánh offered load khác nhau | Latency/CPU không còn tương đương | Cố định workload và ghi achieved throughput |
| Thay nhiều yếu tố cùng lúc | Không xác định được nguyên nhân | Một giả thuyết chính mỗi lượt |
| Không lưu timestamp | Không ghép được log/profile/metrics | Đồng bộ clock và tạo timeline |

## 19. Checklist kiểm chứng bằng tải và timestamp

- [ ] Mô tả triệu chứng bằng p95/p99, throughput, error rate và thời điểm.
- [ ] Ghi JDK, JVM flags, build, OS và container quota.
- [ ] Viết một giả thuyết có dự đoán và điều kiện bác bỏ.
- [ ] Cố định request mix, payload, offered load, concurrency và warmup.
- [ ] Đồng bộ timestamp giữa load generator, APM, JVM và OS.
- [ ] Lấy process/per-thread CPU và cgroup throttling.
- [ ] Lấy nhiều thread dump trong cùng cửa sổ triệu chứng.
- [ ] Dùng JFR hoặc profiler phù hợp với giả thuyết.
- [ ] Phân biệt CPU, wall-clock, lock wait và I/O wait.
- [ ] Đối chiếu native thread ID đúng định dạng.
- [ ] Lưu raw artifacts, command, settings và checksum.
- [ ] Thay đổi một cơ chế chính rồi chạy lại cùng workload.
- [ ] So sánh latency, throughput, errors, CPU/request và guardrails.
- [ ] Ghi CONFIRMED, REJECTED hoặc INCONCLUSIVE.
- [ ] Có điều kiện dừng và rollback trước khi thử.

## 20. Ghi nhớ

Điều tra thread và CPU bắt đầu từ một giả thuyết có thể bác bỏ. Phân biệt CPU time với wall-clock time và request latency; phân biệt CPU-bound với lock contention, blocking I/O, thread pool starvation, GC và CPU throttling.

Dùng cùng workload, cùng môi trường và cùng measurement window. Đồng bộ timestamp giữa load generator, APM, GC log, thread dump, JFR và OS metrics. Nhiều thread dump cho thấy trạng thái thay đổi; per-thread CPU xác định thread bận; CPU/wall/lock profile và flame graph giúp tìm call path phù hợp với loại thời gian đang đo.

Java thread ID, native thread ID và Linux TID là các định danh khác nhau. Flame graph biểu diễn tỷ trọng stack samples, không phải timeline. JFR/profiler có overhead và coverage phụ thuộc JDK/settings. Vì vậy hãy ghi lại cấu hình capture, lưu raw evidence và kiểm chứng bằng một thay đổi chính trên cùng offered load.

Chỉ xác nhận nguyên nhân khi các dự đoán được hỗ trợ bởi nhiều nguồn bằng chứng và phép thử lặp lại cho kết quả phù hợp. Nếu profile không khớp giả thuyết hoặc môi trường không tương đương, bác bỏ hoặc ghi inconclusive rồi tiếp tục điều tra.
