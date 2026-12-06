# Sai lệch do GC, JIT, nhiễu hệ điều hành và tải chia sẻ

Một benchmark JVM có thể cho kết quả khác nhau dù code và input không đổi. Nguyên nhân có thể đến từ trạng thái garbage collector (GC), mức tối ưu JIT, lịch chạy của hệ điều hành, tần số CPU, giới hạn container hoặc workload khác đang chia sẻ máy. Nếu không quan sát và kiểm soát các yếu tố này, ta có thể kết luận nhầm rằng một thay đổi code nhanh hơn, trong khi lần đo chỉ tình cờ chạy ở trạng thái máy thuận lợi hơn.

Bài học này giải thích các nguồn sai lệch thường gặp khi đo hiệu năng Java, cách nhận ra dấu vết của chúng và quy trình thiết kế phép đo có thể lặp lại. Trọng tâm là tách biến cần so sánh khỏi trạng thái runtime và môi trường; thu thập đủ dữ liệu để giải thích kết quả; sau đó báo cáo cả độ biến thiên, không chỉ một con số tốt nhất.

## 1. Benchmark đang đo điều gì?

Trước khi chạy, cần xác định đại lượng cần ước lượng (estimand). Ví dụ:

- Throughput: số request hoặc operation hoàn thành trong một đơn vị thời gian.
- Latency: thời gian từ lúc một request được gửi đến lúc kết quả hoàn tất.
- CPU cost: CPU time hoặc CPU cycles cho mỗi operation.
- Allocation: byte được cấp phát trên mỗi operation hoặc mỗi request.
- GC cost: thời gian/count/pause của GC trong một khoảng workload.
- Startup: thời gian từ khi tạo process đến khi service sẵn sàng.
- Memory footprint: heap live set, committed heap, RSS/PSS hoặc peak memory.

Các đại lượng này liên quan nhưng không thể thay thế nhau. Throughput tăng không đảm bảo p99 latency giảm; heap used giảm không đảm bảo RSS giảm; CPU time thấp hơn không nhất thiết giảm wall-clock latency nếu bottleneck là I/O hoặc scheduling.

Một phép đo có ý nghĩa phải nêu rõ:

1. **Đơn vị quan sát:** một method, một request, một process hay cả service.
2. **Khoảng đo:** cold start, warmup, steady state hay một burst ngắn.
3. **Tải:** concurrency, arrival rate, input mix và thời lượng.
4. **Môi trường:** JDK, collector, flags, CPU, OS, container limits và các process khác.
5. **So sánh:** baseline với candidate, hoặc trước/sau một thay đổi cụ thể.

## 2. Mô hình các nguồn sai lệch

Kết quả đo có thể chịu ảnh hưởng của nhiều tầng cùng lúc:

```mermaid
flowchart TD
    A[Code + input + workload] --> B[JVM runtime state]
    B --> C[GC: allocation, pauses, concurrent work]
    B --> D[JIT: profiling, compilation, deoptimization]
    A --> E[Application state: cache, pools, queues]
    C --> F[Observed latency / throughput / CPU / memory]
    D --> F
    E --> F
    G[OS and hardware state] --> F
    H[Shared load / noisy neighbors] --> G
    H --> B
    I[Load generator and measurement tool] --> F
```

Một lần chạy chậm có thể do code chậm, nhưng cũng có thể do GC pause xảy ra đúng lúc, JIT chưa compile method nóng, CPU bị throttling hoặc load generator không gửi request đúng tốc độ. Cần tìm bằng chứng ở đúng tầng thay vì chỉ nhìn tổng thời gian.

## 3. Sai lệch do garbage collector

### 3.1 Heap state trước khi đo

GC hoạt động dựa trên lịch sử allocation, object lifetime, live set và trạng thái các vùng heap. Hai lần chạy cùng code có thể bắt đầu ở trạng thái heap khác nhau:

- Một process vừa warmup có nhiều object cache còn sống.
- Một lần chạy bắt đầu ngay sau Full GC, lần khác bắt đầu với Old generation gần đầy.
- Một lần đo xảy ra ngay trước Young GC, lần khác ngay sau Young GC.
- Humongous regions hoặc survivor occupancy khác nhau.
- Concurrent marking/mixed collection đang chạy ở nền trong một lần đo.

Vì vậy, chỉ ghi `heap used` ở thời điểm bắt đầu là chưa đủ. Cần quan sát xu hướng qua nhiều GC cycle và xác định live set sau collection.

### 3.2 GC pause làm nhiễu latency

Stop-the-world pause có thể làm các application thread ngừng tiến triển. Nếu một pause rơi vào cửa sổ đo, latency của một số request có thể tăng mạnh. Một benchmark ngắn có thể vô tình:

- Không gặp pause nào và báo kết quả quá lạc quan.
- Gặp một pause dài và báo kết quả quá bi quan.
- Chỉ đo một request chịu pause, làm percentile không có ý nghĩa thống kê.

Với service, nên đo đủ lâu để bao phủ các chu kỳ GC đại diện và ghi pause distribution. Không loại bỏ mọi request có GC pause khỏi kết quả nếu mục tiêu là latency production: GC là một phần của runtime behavior thật. Tuy nhiên, khi đo riêng throughput kernel/method, có thể cần phân tích riêng các interval bị pause để hiểu chi phí.

### 3.3 Concurrent GC work cũng tiêu thụ CPU

Không phải mọi GC work đều là pause. Concurrent marking, refinement hoặc relocation-related work (tùy collector) có thể chạy song song với application threads và tranh CPU/memory bandwidth. Một benchmark có thể chậm hơn dù không có pause dài.

Hãy đối chiếu:

- GC log và GC CPU time.
- Application CPU utilization và process CPU time.
- GC worker activity.
- Allocation rate và live set.
- OS run queue, CPU throttling và memory bandwidth nếu có công cụ hỗ trợ.

Nếu GC threads dùng thêm CPU, application có thể nhận ít CPU hơn. Không nên quy mọi chênh lệch throughput cho code path.

### 3.4 Allocation rate và object lifetime

Một phiên bản code có thể tạo nhiều temporary objects hơn, làm Eden đầy nhanh và Young GC xuất hiện dày. Phiên bản khác có allocation ít hơn nhưng giữ object lâu hơn, làm live set/Old occupancy tăng. Hai phiên bản có thể có cùng throughput trong một cửa sổ ngắn nhưng behavior khác khi chạy lâu.

Đo đồng thời:

- Bytes allocated/operation hoặc bytes/request.
- Allocation rate theo thời gian.
- Young/Old collection frequency và pause.
- Heap occupancy trước/sau collection.
- Live set, promotion và humongous regions nếu dùng G1.

Một GC count cao không tự động là lỗi; cần liên hệ với allocation churn, pause, GC CPU và SLO.

### 3.5 Full GC và trạng thái hiếm

Full GC thường hiếm hơn Young GC nhưng có thể làm latency spike rất lớn. Benchmark chạy vài giây có thể bỏ lỡ hoàn toàn. Với workload dài hạn, hãy chạy đủ lâu hoặc thiết kế test stress riêng để quan sát tình huống gần đầy heap, cache growth và promotion.

Không cố tình ép Full GC giữa mọi iteration để “reset” benchmark: việc đó tạo trạng thái không giống production và làm thay đổi profile/runtime behavior. Nếu cần đo cold process, khởi động process mới; nếu cần đo steady state, để runtime đi qua chu kỳ tự nhiên và ghi lại GC events.

### 3.6 Bật GC logging

Với JDK hỗ trợ Unified Logging:

```bash
java \
  -Xms2g -Xmx2g \
  -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar benchmark-service.jar
```

Các flags trên chỉ là ví dụ cho G1/HotSpot. Chọn collector và logging phù hợp với runtime đang khảo sát; không copy `UseG1GC` sang benchmark đang cần đo collector khác. Ghi timestamp, heap sizing và collector trong báo cáo.

Khi phân tích log, xem chuỗi sự kiện thay vì một dòng:

- GC frequency và pause duration.
- Heap before/after collection.
- Eden/Survivor/Old hoặc region occupancy.
- Concurrent marking/mixed cycles.
- Full GC, evacuation failure hoặc humongous allocation nếu có.
- Safepoint time và các safepoint operation khác GC.

## 4. Sai lệch do JIT và runtime warmup

### 4.1 Cùng bytecode nhưng code machine khác nhau

HotSpot có thể bắt đầu bằng interpreter, sau đó compile method qua các tier khi method đủ nóng. Compiler sử dụng profile runtime để tối ưu theo kiểu dữ liệu, nhánh, call site và loop behavior. Do đó, kết quả phụ thuộc vào việc benchmark đã warmup đủ hay chưa.

Hai lần chạy có thể khác nhau vì:

- Method chưa được compile ở một lần chạy.
- Một lần đã có C1, lần khác đã lên C2 hoặc compiler tier khác.
- Compilation queue đang bận với nhiều method khác.
- Class loading/initialization xảy ra trong cửa sổ đo.
- Profile chưa ổn định hoặc workload thay đổi khiến speculative assumptions bị vô hiệu.
- Deoptimization hoặc recompilation xảy ra trong một lần chạy.

### 4.2 Warmup không phải một khoảng thời gian tùy ý

Chạy “warmup 10 giây” không đảm bảo mọi workload đã đạt steady state. Một service có thể cần nhiều request để nạp class, populate cache, hoàn tất JIT compilation và ổn định connection pool. Một microbenchmark có thể cần số iteration khác nhau tùy method và JVM.

Nên xác định warmup bằng bằng chứng:

- Throughput/latency qua từng iteration đã ổn định trong phạm vi hợp lý.
- Compilation activity của hot methods đã giảm hoặc có trạng thái dự kiến.
- Allocation/GC behavior không còn biến động lớn do khởi tạo.
- Cache/pool đã ở trạng thái tương ứng với mục tiêu đo.

Không loại bỏ warmup theo một con số cố định nếu dữ liệu cho thấy runtime chưa ổn định.

### 4.3 Deoptimization và profile pollution

JIT có thể tối ưu dựa trên giả định speculative. Nếu workload trong warmup khác workload đo chính, profile có thể dẫn tới code machine không đại diện. Ví dụ warmup chỉ dùng một implementation của interface, nhưng measurement trộn nhiều implementation. JIT có thể phải deoptimize/recompile hoặc tạo code ít tối ưu hơn.

Warmup nên dùng cùng phân bố kiểu dữ liệu, input size và call patterns như measurement. Nếu production workload đa dạng, benchmark chỉ dùng một input đơn giản có thể tạo profile quá hẹp.

### 4.4 Class loading và class initialization

Lần đầu gọi một code path có thể nạp class, verify/link class, chạy static initializer hoặc khởi tạo framework component. Những chi phí này có thể bị tính vào first-request latency nhưng biến mất trong steady state.

Hãy quyết định rõ muốn đo:

- Cold start toàn process.
- First request của process mới.
- First call của một method/class.
- Steady-state execution sau warmup.

Không trộn các mục tiêu này thành một con số duy nhất.

### 4.5 Code cache và compilation pressure

JIT compiler tạo machine code lưu trong code cache. Workload có nhiều generated classes, proxy hoặc method nóng có thể tạo compilation pressure khác nhau. Code cache đầy hoặc compiler queue dài có thể làm behavior thay đổi.

Khi nghi ngờ, thu compiler logs/JFR compilation events và code cache diagnostics của JDK đang dùng. Không dùng heap histogram để kết luận code cache đầy; code cache không phải Java heap.

### 4.6 Tách cold và warm measurements

| Mục tiêu | Cách đo phù hợp |
|---|---|
| Cold start | Process mới cho mỗi lần đo; tính từ launch đến readiness. |
| First request | Process mới, gửi một request xác định và đo riêng. |
| Warm steady state | Có warmup đại diện, sau đó đo qua nhiều iteration/cửa sổ. |
| Compilation cost | Thu compilation events/CPU và theo dõi thời gian compile. |
| Deoptimization behavior | Dùng workload làm thay đổi profile có chủ đích và quan sát runtime events. |

## 5. Nhiễu từ hệ điều hành và phần cứng

### 5.1 CPU scheduler và run queue

OS scheduler quyết định thread nào được chạy trên CPU. Nếu máy có process khác tranh CPU, benchmark thread có thể phải chờ dù code không đổi. Một process có CPU utilization cao cũng chưa chắc đang chạy liên tục trên core: nó có thể bị preempt, throttled hoặc chờ lock/I/O.

Quan sát:

- Process CPU time và wall-clock time.
- Per-thread CPU time khi cần.
- Run queue/load average.
- Context switches và involuntary context switches.
- CPU utilization theo core.
- CPU steal time trong VM/cloud nếu metric có sẵn.

Linux tools thường dùng gồm `pidstat`, `mpstat`, `vmstat`, `sar` và `perf stat`. Tên option/output tùy distro và version; lưu command và tool version.

### 5.2 CPU frequency, turbo và power management

CPU frequency có thể thay đổi theo tải, nhiệt độ, power policy và số core đang hoạt động. Một lần chạy ngắn khi CPU turbo boost cao có thể nhanh hơn lần chạy dài sau khi nhiệt độ tăng. Laptop còn có thể thay đổi power mode theo nguồn điện hoặc pin.

Để giảm nhiễu:

- Giữ power mode và nguồn điện nhất quán.
- Ghi CPU model, core count và frequency policy.
- Tránh so sánh một run lạnh máy với run sau khi CPU đã nóng.
- Đo đủ thời gian để thấy thermal throttling nếu workload dài.
- Không ép tần số hoặc tắt cơ chế bảo vệ nhiệt trên môi trường dùng chung/production chỉ để làm benchmark đẹp.

### 5.3 Thermal throttling

Khi CPU/GPU hoặc hệ thống đạt ngưỡng nhiệt, firmware/OS có thể giảm tần số hoặc giới hạn công suất. Kết quả thường là throughput giảm dần theo thời gian, dù heap/GC/JIT behavior tương tự.

Nếu performance suy giảm theo thời gian, đối chiếu nhiệt độ, frequency và power metrics với throughput. Không nhầm thermal throttling với JIT regression hoặc memory leak.

### 5.4 SMT và core placement

Simultaneous multithreading (SMT/Hyper-Threading) cho phép nhiều logical CPU chia sẻ tài nguyên một physical core. Hai benchmark chạy trên sibling logical CPUs có thể tranh execution units/cache. CPU affinity có thể giúp kiểm soát placement trong một số phép đo, nhưng pin thread không tự đảm bảo core rảnh hoặc frequency cố định.

Ghi rõ số physical cores, logical CPUs, SMT state và affinity/cpuset nếu có. Không so sánh hai máy chỉ dựa trên số logical CPU.

### 5.5 NUMA và memory locality

Trên máy NUMA, memory access latency phụ thuộc node chứa memory và CPU đang chạy thread. Thread có thể bị chạy trên node khác với nơi memory được cấp phát, làm tăng remote memory access. GC worker, application threads và load generator cũng có thể tạo pattern locality khác nhau.

Nếu benchmark nhạy với memory bandwidth/latency, ghi NUMA topology, cpuset/memory policy và placement. Công cụ như `numactl`, `numastat` hoặc OS performance counters có thể hỗ trợ phân tích. Đừng bật pinning/NUMA policy mới giữa baseline và candidate.

### 5.6 Page faults, swapping và memory pressure

Page faults có thể phát sinh khi process chạm vùng memory chưa resident hoặc khi mapping được nạp từ file. Major faults có thể kéo theo I/O; swap activity làm latency tăng rất mạnh. Native Image/JVM startup, class loading và file mapping cũng chịu ảnh hưởng page cache.

Thu `vmstat`, `sar`, `/proc/<pid>/stat`, memory pressure metrics hoặc công cụ tương đương. Ghi nhận swap-in/out, major faults và memory reclaim. Một benchmark bị swap không thể so sánh trực tiếp với run không swap.

### 5.7 Filesystem và page cache

Lần chạy đầu có thể đọc class/JAR/config từ storage; lần sau file đã nằm trong page cache. Điều này tạo chênh lệch startup hoặc first-request. Nếu mục tiêu là cold start, cần định nghĩa “cold” chính xác và kiểm soát cache trong môi trường an toàn; không xóa page cache trên máy dùng chung hoặc production.

Nếu mục tiêu là steady state, có thể warm file/cache theo quy trình cố định. Ghi rõ cache state và storage type.

### 5.8 Network và storage latency

Benchmark end-to-end có thể bị chi phối bởi DNS, TLS handshake, network congestion, retransmission, remote database, disk queue hoặc storage burst credits. Khi latency tăng nhưng JVM CPU không tăng, cần kiểm tra I/O path thay vì chỉ điều chỉnh GC/JIT.

Đo cả application span/timing và host/network/storage metrics. Nếu mục tiêu là benchmark JVM computation, loại bỏ dependency bên ngoài hoặc dùng mock/fixture có kiểm soát; nếu mục tiêu là service thật, giữ dependency và đo chúng như một phần workload.

## 6. Nhiễu do container, VM và tải chia sẻ

### 6.1 CPU quota và throttling trong cgroup

Container có thể thấy nhiều logical CPU nhưng bị giới hạn bởi CPU quota. Ví dụ container nhìn thấy 8 CPU nhưng quota chỉ tương đương 2 core; khi dùng hết quota trong một period, task có thể bị throttled đến period tiếp theo.

Trong cgroup v2, kiểm tra:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

Đường dẫn có thể nằm trong cgroup con. `cpu.stat` có thể cung cấp usage và throttling counters như `nr_throttled`/`throttled_usec` tùy kernel. Trong cgroup v1, tên file/cấu trúc khác.

CPU throttling làm wall-clock latency tăng dù process CPU time không tăng tương ứng. Ghi quota, period, cpuset và throttling deltas cho mỗi run.

### 6.2 Memory limit và reclaim

Container memory limit có thể khiến kernel reclaim, throttle hoặc OOM kill process. JVM có thể tự chọn heap ergonomics dựa trên container awareness, nhưng cần xác minh `-Xmx`, `MaxRAMPercentage`, NMT/native memory và thực tế cgroup limit.

Nếu tăng `-Xmx` nhưng container limit không đổi, native memory/sidecar có thể bị đẩy vào OOM. Benchmark phải giữ memory limit và các sidecar/resource reservations tương đương.

### 6.3 Noisy neighbors

Trên shared host hoặc cloud VM, workload khác có thể tranh:

- CPU time và cache capacity.
- Memory bandwidth và LLC cache.
- Memory capacity/page cache.
- Disk IOPS/throughput.
- Network bandwidth và packet processing.
- Interrupt handling và kernel resources.

Noisy neighbor có thể làm biến động ngay cả khi CPU utilization tổng thể không quá cao. Ví dụ một workload memory-intensive làm giảm throughput của benchmark CPU-bound do tranh memory bandwidth/cache.

### 6.4 Virtual machine steal time

VM guest có thể không được hypervisor cấp CPU ngay cả khi guest nghĩ thread runnable. Steal time hoặc hypervisor scheduling delay làm wall-clock tăng. Nếu benchmark chạy trên cloud VM, ghi instance type, vCPU, CPU credit/burst model, host contention metrics nếu provider cung cấp và thời điểm đo.

### 6.5 Sidecars và agent nền

Trong Kubernetes, sidecar proxy, log collector, security agent, metrics exporter và daemonset có thể dùng CPU/memory/I/O. Khi so sánh hai bản deployment, giữ số lượng và cấu hình sidecar giống nhau. Nếu benchmark trên máy developer, antivirus/indexer/backup/sync process cũng có thể gây nhiễu.

## 7. Load generator cũng có thể làm sai kết quả

### 7.1 Generator là bottleneck

Nếu load generator hết CPU, network socket hoặc thread, nó không gửi đủ request như cấu hình. Server có thể trông nhanh hơn vì thực tế nhận ít tải hơn. Theo dõi generator CPU, memory, network, achieved request rate và queue depth.

Tốt nhất đặt generator trên máy riêng hoặc phân bổ CPU rõ ràng. Nếu dùng cùng host để tiện, phải xác minh generator không tranh tài nguyên với JVM được đo.

### 7.2 Closed-loop và open-loop load

Closed-loop generator gửi request mới sau khi request trước hoàn tất. Khi server chậm, generator tự giảm arrival rate; hệ thống có thể che mất overload vì không tiếp tục đưa tải vào với tốc độ dự định.

Open-loop generator phát request theo lịch/arrival rate đã định, bất kể response trước đã hoàn tất hay chưa. Cách này phù hợp để đo latency dưới offered load cố định, nhưng cần kiểm soát queueing và giới hạn request outstanding để không làm generator cạn tài nguyên.

Chọn mô hình theo câu hỏi:

| Mô hình | Phù hợp khi | Rủi ro diễn giải |
|---|---|---|
| Closed-loop | Đo throughput/latency ở concurrency cố định. | Khi server chậm, offered load giảm theo; có thể che saturation. |
| Open-loop | Đo response latency ở arrival rate cố định. | Queue có thể tăng vô hạn nếu offered load vượt capacity; cần ghi dropped/queued requests. |

### 7.3 Coordinated omission

Coordinated omission xảy ra khi load generator không ghi nhận khoảng thời gian mà nó lẽ ra phải gửi request nhưng đang chờ response chậm trước đó. Histogram latency có thể bỏ sót những khoảng trễ dài do server bị stall, khiến tail latency trông tốt hơn thực tế.

Dùng generator có khả năng schedule arrival độc lập và histogram/correction phù hợp. Ghi offered load, achieved load, queued/dropped requests và cách tính percentile. Không chỉ báo latency của các request đã hoàn tất nếu có request bị bỏ hoặc queue tăng mà không nói rõ.

### 7.4 Connection reuse, TLS và DNS

Một benchmark dùng keep-alive connection và connection pool đã warm sẽ khác với workload tạo TLS connection mới mỗi request. DNS cache, TLS session resumption, connection pool warmup và server-side connection limits đều ảnh hưởng latency.

Nêu rõ test đo:

- Connection reuse hay connection-per-request.
- TLS handshake có nằm trong cửa sổ đo không.
- DNS lookup có được cache không.
- Pool được warm trước hay khởi tạo trong measurement.
- HTTP/1.1, HTTP/2 hoặc giao thức khác.

## 8. Thiết kế phép đo có thể lặp lại

### 8.1 Viết giả thuyết trước

Ví dụ: “Thay đổi X giảm allocation trên mỗi request ít nhất 15% mà không làm p99 latency tăng quá 3% ở concurrency 64.”

Giả thuyết tốt chỉ rõ:

- Thay đổi được thử.
- Đại lượng chính và đơn vị.
- Workload/concurrency.
- Mức cải thiện tối thiểu có ý nghĩa.
- Guardrail như p99, error rate, CPU hoặc memory.

Điều này ngăn việc chọn metric có vẻ tốt sau khi đã nhìn kết quả.

### 8.2 Giữ các biến kiểm soát ổn định

Giữ nhất quán:

- JDK vendor/version/build và JVM flags.
- Collector, heap size và container limits.
- CPU architecture, core allocation, affinity/cpuset và power policy.
- Input data, payload distribution, request mix và concurrency.
- Dependency versions, database state, network path và storage.
- Logging/metrics/profiling settings.
- Warmup duration/criteria và measurement duration.

Nếu một biến phải thay đổi, ghi rõ và không quy kết toàn bộ chênh lệch cho code change.

### 8.3 Dùng process fork độc lập

Với microbenchmark JVM, nhiều iteration trong cùng process có thể chia sẻ JIT profile, heap state, code cache và static state. Framework như JMH hỗ trợ fork JVM mới để giảm ảnh hưởng chéo giữa benchmark cases.

Fork độc lập không xóa mọi biến môi trường: OS cache, CPU temperature, host contention và shared dependencies vẫn có thể tồn tại. Vì vậy, cần nhiều fork và thứ tự chạy có kiểm soát.

### 8.4 Warmup và measurement iterations

Warmup nhằm đưa runtime/application đến trạng thái tương ứng mục tiêu. Measurement iterations thu dữ liệu sau warmup. Cần đủ iterations để ước lượng biến thiên, nhưng không được coi nhiều iteration liên tiếp trong một process là các sample độc lập hoàn toàn.

Đối với service dài hạn, có thể warm service đến steady state, sau đó chạy nhiều cửa sổ load và lặp lại toàn bộ run trên các process/instance độc lập.

### 8.5 Randomize hoặc alternate thứ tự A/B

Nếu luôn chạy baseline trước rồi candidate sau, candidate có thể hưởng lợi từ CPU cache/page cache hoặc chịu bất lợi do thermal throttling. Dùng thứ tự xen kẽ hoặc random hóa theo block, ví dụ:

```text
Block 1: A -> B
Block 2: B -> A
Block 3: A -> B
Block 4: B -> A
```

Nếu có nhiều máy/instance, phân bổ A/B ngẫu nhiên trong cùng thời gian để giảm bias theo host/time. Không để một biến thể luôn chạy ở khung giờ tải thấp hơn.

### 8.6 Lặp lại và báo độ biến thiên

Một run đơn không đủ để kết luận. Lặp lại các run độc lập và báo:

- Số lần chạy/fork.
- Median và percentile phù hợp.
- Mean/stddev khi metric có phân bố và mục tiêu phù hợp.
- Confidence interval hoặc bootstrap interval nếu cần ước lượng uncertainty.
- Min/max chỉ như thông tin bổ sung, không dùng min làm đại diện hiệu năng.
- Outlier được giữ hay loại và lý do loại được định trước.

Nếu phân bố lệch hoặc có long tail, median và percentile có thể hữu ích hơn mean. Tuy nhiên, percentile từ một sample nhỏ không ổn định; cần đủ request và báo số lượng quan sát.

## 9. Microbenchmark với JMH

### 9.1 Vì sao không đo bằng `System.nanoTime()` quanh một vòng lặp đơn giản?

Một microbenchmark tự viết dễ bị ảnh hưởng bởi:

- Dead-code elimination nếu kết quả không được sử dụng.
- Constant folding nếu input/result quá dễ dự đoán.
- Loop unrolling hoặc vectorization làm phép đo không còn tương đương operation mong muốn.
- JIT warmup/compilation không được kiểm soát.
- Timer overhead lớn so với operation rất ngắn.
- Escape analysis loại bỏ allocation mà người viết nghĩ đang đo.
- Process/fork state và GC history khác nhau.

JMH cung cấp harness cho warmup, measurement, fork, state và result consumption. Nó không tự làm môi trường OS hết nhiễu; vẫn cần chạy trên máy/CPU/container được kiểm soát.

### 9.2 Ví dụ JMH

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class TransformBenchmark {
    private int input = 1234567;

    @Benchmark
    public int transform() {
        int mixed = input * 31 + 17;
        return Integer.rotateLeft(mixed, 7) ^ (mixed >>> 3);
    }
}
```

JMH sẽ consume return value để giảm nguy cơ dead-code elimination. Với benchmark phức tạp, cần dùng `@State`, `@Setup`, `@TearDown`, `Blackhole` và mode phù hợp. Không tạo state/mutable data theo cách khiến workload khác mục tiêu.

### 9.3 Cấu hình chạy minh họa

Một lệnh JMH CLI có thể dùng:

```bash
java -jar target/benchmarks.jar TransformBenchmark \
  -wi 5 -i 10 -f 3 -t 1 \
  -rf json -rff results.json
```

Ý nghĩa:

- `-wi 5`: năm warmup iterations.
- `-i 10`: mười measurement iterations.
- `-f 3`: ba fork JVM độc lập.
- `-t 1`: một benchmark thread.
- `-rf json`: ghi kết quả JSON.

Các giá trị chỉ là điểm bắt đầu; cần điều chỉnh theo benchmark duration, runtime behavior và tài nguyên. Với workload concurrent, chọn thread count tương ứng mục tiêu và đo scaling riêng.

### 9.4 Benchmark allocation

Nếu đo allocation, dùng JMH profiler phù hợp hoặc JFR/async-profiler allocation mode. Phải xác định allocation bytes/op hay allocation rate. Đảm bảo kết quả object không bị tối ưu loại bỏ nếu mục tiêu là đo allocation thực sự; đồng thời không giữ object vào collection vô hạn làm benchmark chuyển thành memory leak.

## 10. Công cụ quan sát các nguồn sai lệch

### 10.1 JVM tools

| Công cụ | Câu hỏi chính |
|---|---|
| GC Unified Logging | GC xảy ra khi nào, pause/heap/region thay đổi ra sao? |
| JFR | Allocation, compilation, deoptimization, GC và runtime events diễn ra lúc nào? |
| `jcmd VM.flags` | JVM thực sự chạy với flags nào? |
| `jcmd GC.heap_info` | Heap state hiện tại ra sao? |
| `jcmd Compiler.queue` | Compilation queue có backlog không, nếu runtime hỗ trợ? |
| `jcmd Compiler.codecache` | Code cache state ra sao, nếu runtime hỗ trợ? |
| Thread dump | Thread state, lock contention và thread count thế nào? |
| JMH | Microbenchmark có warmup/fork/measurement harness. |

Không phải mọi `jcmd` command hoặc JFR event đều có trên mọi vendor/JDK. Dùng `jcmd <pid> help` và `jfr metadata` để xác nhận.

### 10.2 OS và container tools

Trên Linux, các công cụ thường hữu ích:

```bash
pidstat -p <pid> 1
mpstat -P ALL 1
vmstat 1
sar -u -r -q 1
perf stat -p <pid> -- sleep 30
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

Đường cgroup có thể là cgroup con hoặc dùng hierarchy khác. Trên cgroup v1, file names khác. `perf` cần quyền kernel phù hợp và có overhead; `pidstat`/`sar` cũng cần package sysstat trên một số distro.

Trên Windows, dùng Performance Monitor/ETW hoặc công cụ profiler được hỗ trợ để theo dõi process CPU, thread, context switches, memory, page faults, disk và network. Ghi tool version và counter names.

### 10.3 JFR để nối runtime events với latency

Có thể bắt đầu recording profile:

```bash
jcmd <pid> JFR.start name=benchmark settings=profile disk=true
```

Dump sau measurement:

```bash
jcmd <pid> JFR.dump name=benchmark filename=benchmark.jfr
jfr summary benchmark.jfr
```

Trong JMC hoặc `jfr print`, đối chiếu GC events, allocation samples, compilation events, thread CPU/load và monitor contention nếu recording có các event đó. JFR là recording có sampling/threshold tùy settings; event không xuất hiện không chứng minh sự kiện chưa từng xảy ra.

## 11. Phân biệt CPU time, wall-clock time và throughput

CPU time là thời gian CPU thực thi cho thread/process; wall-clock time là thời gian trôi qua. Nếu một thread cần 100 ms CPU nhưng bị preempt hoặc chờ I/O thêm 200 ms, wall-clock có thể khoảng 300 ms trong khi CPU time chỉ khoảng 100 ms.

Các tỷ lệ có thể gợi ý:

- Wall time tăng, CPU time gần như không đổi: xem scheduling, blocking, I/O, throttling hoặc contention.
- CPU time tăng cho cùng số operation: code path, GC CPU, compiler hoặc contention có thể tăng.
- Throughput giảm và CPU utilization thấp: có thể đang chờ I/O, lock, network hoặc bị quota/throttling.
- Throughput giảm và CPU utilization cao: xem CPU-bound work, GC competition, frequency và noisy neighbor.

Không dùng một metric đơn lẻ để khẳng định nguyên nhân. Ghép thread-level/process-level metrics với JFR/GC/OS timeline.

## 12. Đọc một tập kết quả có nhiễu

Giả sử benchmark A và B đo cùng operation, cùng input. Bảng dưới đây là **số liệu minh họa**, không phải kết quả benchmark thực:

| Run | Biến thể | Throughput (ops/s) | p99 (ms) | GC pause (ms/run) | CPU throttled time (ms) |
|---:|---|---:|---:|---:|---:|
| 1 | A | 98,500 | 12.4 | 180 | 0 |
| 2 | A | 97,900 | 12.8 | 195 | 0 |
| 3 | A | 82,100 | 19.6 | 210 | 1,850 |
| 4 | B | 103,000 | 11.9 | 170 | 0 |
| 5 | B | 102,400 | 12.1 | 175 | 0 |
| 6 | B | 84,000 | 18.8 | 190 | 1,720 |

Run 3 và 6 có throttled time cao và throughput giảm ở cả A lẫn B. Nếu gộp tất cả run rồi so sánh mean, ta có thể đánh giá sai hiệu quả của B. Cần xác minh CPU quota/host contention và chạy lại theo block/randomized order. Không được tự động loại run 3/6 chỉ vì kết quả xấu; phải có tiêu chí loại đã định trước và lưu bằng chứng môi trường bất thường.

Một phân tích tốt có thể báo hai kết quả:

- Kết quả trên các run đạt điều kiện môi trường đã định nghĩa.
- Phân tích độ nhạy khi giữ cả các run bị throttling.

Điều này cho thấy kết luận có phụ thuộc vào điều kiện môi trường hay không.

## 13. Các sai lầm trong thiết kế benchmark

| Sai lầm | Hậu quả | Cách giảm sai lệch |
|---|---|---|
| Chỉ chạy một lần | Không ước lượng được biến thiên. | Nhiều run/fork độc lập. |
| Đo ngay sau process start nhưng gọi là steady state | JIT/class loading/cache warmup chi phối. | Tách cold-start và steady-state. |
| Warmup với input khác measurement | JIT profile không đại diện. | Dùng cùng phân bố input/call patterns. |
| Baseline luôn chạy trước candidate | Cache/thermal/time bias. | Randomize hoặc alternate theo block. |
| Chỉ báo best run | Che nhiễu và outlier. | Báo median/interval/distribution và số run. |
| Bỏ run chậm không có lý do định trước | Cherry-picking. | Quy tắc exclusion trước; lưu toàn bộ raw data. |
| Chỉ xem heap used | Bỏ qua GC history/native memory. | Ghép GC log, JFR, RSS/cgroup và live set. |
| Load generator chạy cùng CPU với server | Hai bên tranh CPU. | Generator riêng hoặc CPU allocation tách biệt. |
| Closed-loop dùng để kết luận overload ở offered load cố định | Generator giảm tải khi server chậm. | Open-loop hoặc báo achieved/offered rate. |
| Histogram bị coordinated omission | Tail latency trông thấp giả tạo. | Arrival schedule độc lập và correction phù hợp. |
| Bỏ qua CPU throttling | Gán chậm cho code/GC. | Thu cgroup `cpu.stat` và quota. |
| Bỏ qua power/thermal state | Run dài bị throttling khác run ngắn. | Giữ power mode và ghi frequency/temperature. |
| So sánh hai JDK/flags khác nhau mà không nêu | Không biết biến nào tạo chênh lệch. | Ghi đầy đủ runtime/environment matrix. |
| Bật profiler chỉ cho một biến thể | Overhead không đối xứng. | Cùng instrumentation hoặc đo overhead riêng. |

## 14. Quy trình benchmark thực tế

### Bước 1: xác định câu hỏi

Viết giả thuyết, metric chính, guardrails và workload. Xác định đo cold, warm, microbenchmark hay end-to-end service.

### Bước 2: cố định môi trường

Ghi OS/kernel, CPU model, physical/logical cores, memory, JDK build, collector, heap flags, container CPU/memory limits, cpuset, power policy và dependency versions.

### Bước 3: kiểm tra máy sạch và generator

Kiểm tra process nền, CPU run queue, memory pressure, disk/network, container throttling và generator capacity. Chạy generator riêng nếu có thể.

### Bước 4: bật quan sát cân bằng

Bật GC log/JFR hoặc profiler với cấu hình tương đương cho cả A và B. Ghi rõ instrumentation overhead; nếu profiler ảnh hưởng lớn, chạy thêm một phép đo latency/throughput không profiler và một phép đo chẩn đoán riêng.

### Bước 5: warmup theo mục tiêu

Dùng input/call pattern đại diện. Quan sát throughput, JIT compilation, class loading, cache và GC cho đến khi trạng thái phù hợp. Ghi tiêu chí warmup.

### Bước 6: chạy nhiều fork/iteration

Dùng JMH cho microbenchmark; dùng load test harness phù hợp cho service. Lặp process độc lập, alternate/randomize A/B và giữ tải giống nhau.

### Bước 7: thu cả server và generator metrics

Lưu latency histogram, offered/achieved rate, errors/drops, CPU time, RSS, GC events, JFR, cgroup throttling và OS metrics. Đồng bộ timestamp.

### Bước 8: phân tích run bất thường

Tìm GC pause, compilation/deoptimization, CPU steal/throttle, thermal drop, page faults, I/O queue hoặc generator saturation. Chỉ loại run theo rule đã định trước và lưu lý do.

### Bước 9: tổng hợp uncertainty

Báo số run, median/mean phù hợp, percentile, interval và độ phân tán. Nếu chênh lệch nhỏ hơn noise floor, kết luận chưa đủ bằng chứng thay vì khẳng định có cải thiện.

### Bước 10: lưu artifact để tái lập

Lưu source commit, binary hash, command line, JVM flags, workload config, raw results, GC logs, JFR, OS metrics và thời gian chạy. Người khác phải có thể tái tạo cùng điều kiện chính.

## 15. Mẫu báo cáo benchmark

```text
Benchmark name:
Question / hypothesis:
Primary metric and unit:
Guardrail metrics:

Code variants:
- Baseline commit/artifact:
- Candidate commit/artifact:

Runtime:
- JDK vendor/version/build:
- GC collector:
- JVM flags:
- Heap sizing:

Host / container:
- OS/kernel:
- CPU model / physical cores / logical CPUs:
- Memory:
- VM/cloud instance type:
- CPU quota / cpuset / throttling:
- Memory limit:
- Power/thermal policy:

Workload:
- Input distribution:
- Arrival model (open/closed loop):
- Offered / achieved rate:
- Concurrency:
- Duration:
- Warmup criteria:
- Measurement iterations / forks:
- Generator placement and utilization:

Instrumentation:
- GC log:
- JFR settings:
- OS metrics:
- Profiler and overhead notes:

Results:
- Run count:
- Median / mean as appropriate:
- p50 / p95 / p99:
- Confidence interval / variability:
- Allocation per operation:
- GC count / pause / CPU:
- RSS / heap / native memory:
- Errors / dropped / queued requests:

Excluded runs and pre-defined reason:
Observed confounders:
Interpretation:
Limitations:
Artifacts and reproduction command:
```

## 16. Checklist trước khi tin một kết quả

### JVM state

- [ ] Cold start, first request hay steady state đã được xác định?
- [ ] Warmup dùng workload đại diện?
- [ ] JIT compilation/deoptimization có nằm trong measurement không?
- [ ] GC state/live set và pause đã được quan sát?
- [ ] Heap/collector/flags giống nhau giữa các biến thể?

### OS/hardware

- [ ] CPU model, core allocation, SMT và NUMA được ghi lại?
- [ ] Power/frequency/thermal state tương đương?
- [ ] Run queue, context switches, steal time và throttling được kiểm tra?
- [ ] Swap/page faults và memory pressure không bất thường?
- [ ] Storage/network/cache state phù hợp mục tiêu đo?

### Shared load/container

- [ ] Có noisy neighbors, sidecars hoặc background agents?
- [ ] Cgroup CPU quota/cpuset và throttling counters được lưu?
- [ ] Memory limit và process memory budget tương đương?
- [ ] Load generator không phải bottleneck?
- [ ] Offered load, achieved load và dropped/queued requests được ghi?

### Phương pháp và thống kê

- [ ] Có giả thuyết và metric chính định trước?
- [ ] Có nhiều fork/run độc lập?
- [ ] Thứ tự A/B được randomize hoặc alternate?
- [ ] Exclusion rules được xác định trước?
- [ ] Báo độ biến thiên/interval, không chỉ best run?
- [ ] Có đủ dữ liệu để tái lập?

## 17. Những điểm cần ghi nhớ

- GC state và object lifetime có thể làm thay đổi pause, CPU và live set giữa hai lần chạy.
- JIT warmup, compilation queue, class loading và deoptimization làm cold/warm performance khác nhau.
- Warmup phải dùng workload đại diện và được xác nhận bằng dữ liệu, không chỉ bằng một khoảng thời gian cố định.
- OS scheduling, CPU frequency, thermal throttling, SMT, NUMA, page faults và I/O tạo biến thiên ngoài code.
- Container CPU quota có thể throttle process dù container thấy nhiều logical CPUs; phải đọc cgroup quota/counters.
- Noisy neighbors và sidecars có thể tranh CPU, cache, memory bandwidth, disk và network.
- Load generator có thể bão hòa hoặc tự giảm offered load; cần báo cả offered và achieved rate.
- Coordinated omission có thể che tail latency khi generator chờ response trước khi gửi request tiếp theo.
- JMH hỗ trợ warmup, measurement và fork cho microbenchmark; nó không loại bỏ nhiễu OS/hardware.
- Nhiều run, thứ tự A/B được kiểm soát và thống kê uncertainty giúp tránh kết luận từ một lần đo may rủi.
- GC log, JFR, jcmd, OS tools và cgroup metrics cần được ghép trên một timeline.
- Nếu chênh lệch nhỏ hơn noise floor hoặc các run không cùng điều kiện, kết luận đúng là chưa đủ bằng chứng.

Một benchmark đáng tin cậy không chỉ đo nhanh hay chậm; nó giải thích được runtime và môi trường ở trạng thái nào khi kết quả được tạo ra. Hãy tách cold start khỏi steady state, theo dõi GC/JIT, kiểm tra OS/container throttling, xác minh load generator và lặp lại A/B trong thứ tự có kiểm soát. Khi biến thiên lớn hơn hiệu ứng đang tìm, cải thiện thiết kế phép đo trước khi tối ưu code.

## 18. Tài liệu tham khảo

- [OpenJDK JMH](https://github.com/openjdk/jmh) — harness cho microbenchmark Java.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — runtime event recording và phân tích.
- [jcmd documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — diagnostic commands của JVM.
- [HotSpot VM Options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — JVM flags và Unified Logging.
- [Linux perf documentation](https://perf.wiki.kernel.org/index.php/Main_Page) — profiling và hardware/software counters.
