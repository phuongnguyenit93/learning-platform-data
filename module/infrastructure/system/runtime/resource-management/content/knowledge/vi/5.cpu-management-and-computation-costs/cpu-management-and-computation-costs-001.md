# Nhân CPU, logical processor và khả năng xử lý thực tế

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Để đặt concurrency, sizing thread pool và đánh giá năng lực runtime đúng cách, cần hiểu máy có bao nhiêu nhân CPU, bao nhiêu logical processor và ứng dụng thực sự được phép sử dụng bao nhiêu năng lực tính toán.

Thông số “8 core, 16 thread” thường xuất hiện trong cấu hình máy chủ hoặc máy phát triển, nhưng không có nghĩa ứng dụng luôn có năng lực tương đương 16 CPU độc lập. Logical processor là đơn vị lập lịch mà hệ điều hành nhìn thấy; nhiều logical processor có thể chia sẻ tài nguyên thực thi của cùng một nhân vật lý. Trong container hoặc máy ảo, số CPU nhìn thấy còn có thể khác số CPU được cấp theo quota, affinity hoặc chính sách của nền tảng. Năng lực xử lý cuối cùng phải được đo bằng workload thực tế.

## 1. Phân biệt socket, physical core và logical processor

Topology CPU có thể được nhìn theo nhiều cấp:

- **CPU package/socket:** chip CPU vật lý được lắp trên bo mạch chủ. Máy chủ có thể có một hoặc nhiều package.
- **Physical core (nhân vật lý):** đơn vị phần cứng bên trong package có các thành phần thực thi lệnh. Một package chứa nhiều physical core.
- **Logical processor (bộ xử lý logic):** một hardware thread mà hệ điều hành có thể lập lịch. Một physical core hỗ trợ SMT có thể hiển thị nhiều logical processor.
- **vCPU:** CPU ảo mà hypervisor trình bày cho máy ảo. vCPU là đơn vị lập lịch ở tầng máy ảo; năng lực thực tế còn phụ thuộc CPU vật lý và mức tranh chấp trên host.

Ví dụ, một máy có 1 package, 8 physical core và SMT 2-way có thể hiển thị 16 logical processor. Hệ điều hành có thể lập lịch tối đa 16 luồng phần mềm trên 16 logical processor tại cùng thời điểm, nhưng 16 luồng đó không có 16 bộ nhân vật lý độc lập.

| Khái niệm | Hệ điều hành nhìn thấy | Tài nguyên phần cứng | Ý nghĩa khi sizing |
|---|---|---|---|
| Package/socket | Một package CPU hoặc node CPU | Chip CPU vật lý | Quan trọng với topology, NUMA và băng thông kết nối |
| Physical core | Một hoặc nhiều logical processor tùy SMT | Nhân thực thi vật lý | Gần với số đơn vị tính toán độc lập hơn logical processor |
| Logical processor | Một CPU lập lịch | Một hardware thread trên core | Là số CPU scheduler có thể phân luồng công việc; không đồng nghĩa một core đầy đủ |
| vCPU | CPU logic được hypervisor trình bày | Thời gian chạy được host cấp phát | Có thể bị chia sẻ hoặc overcommit ở host |

Các công cụ hệ điều hành đôi khi dùng từ “CPU” để chỉ logical processor. Vì vậy, khi đọc dashboard hoặc cấu hình, hãy kiểm tra định nghĩa của chỉ số thay vì suy luận từ tên hiển thị.

## 2. SMT/Hyper-Threading và giới hạn của logical processor

**Simultaneous multithreading (SMT)** cho phép một physical core duy trì trạng thái của nhiều hardware thread. Trên một số bộ xử lý Intel, công nghệ này thường được gọi là Hyper-Threading. Hệ điều hành nhìn thấy các hardware thread như những logical processor riêng.

SMT giúp tận dụng các đơn vị thực thi đang rỗi khi một thread bị chờ dữ liệu, phụ thuộc lệnh hoặc không sử dụng hết tài nguyên của core. Khi hai hardware thread trên cùng core có thể dùng các phần tài nguyên khác nhau tại cùng thời điểm, tổng throughput có thể tăng.

Tuy nhiên, các hardware thread cùng core chia sẻ một phần tài nguyên như execution units, cache và băng thông nội bộ. Nếu hai thread cùng cần một tài nguyên đang tranh chấp, hiệu năng mỗi thread có thể giảm. Vì vậy:

- 2 logical processor trên cùng một core không tương đương 2 physical core.
- SMT có thể cải thiện throughput tổng thể nhưng mức cải thiện phụ thuộc workload và kiến trúc CPU.
- Một workload compute-bound dùng nhiều phép toán cùng loại có thể hưởng lợi ít hơn workload có nhiều khoảng chờ.
- Benchmark cần được chạy với SMT đang bật/tắt hoặc với affinity phù hợp nếu quyết định vận hành phụ thuộc vào lợi ích SMT.

Không có hệ số cố định như “mỗi logical processor bằng 0,5 core” áp dụng cho mọi CPU. Mức năng lực của sibling thread phụ thuộc vi kiến trúc, xung nhịp, instruction mix, cache và mức tranh chấp.

Một số CPU hiện đại còn có các loại core khác nhau, chẳng hạn performance core và efficiency core. Hai logical processor cùng được hệ điều hành đếm là một CPU logic nhưng không nhất thiết có throughput đơn nhân giống nhau. Vì thế, số lượng logical processor là thông tin topology quan trọng, còn benchmark mới cho biết năng lực trên workload cụ thể.

## 3. Số core không quyết định toàn bộ năng lực tính toán

Hai máy cùng có 8 physical core vẫn có thể xử lý workload khác nhau rất nhiều. Khả năng xử lý phụ thuộc ít nhất các yếu tố sau:

### Vi kiến trúc và xung nhịp

CPU khác thế hệ có thể thực hiện số lệnh hữu ích khác nhau trong mỗi chu kỳ. Xung nhịp cao hơn không tự động đồng nghĩa throughput cao hơn vì mỗi lệnh có chi phí, độ trễ và mức song song khác nhau. Turbo/boost có thể tăng xung khi nhiệt độ và công suất cho phép, nhưng khi tất cả core hoạt động lâu, xung duy trì có thể thấp hơn mức boost ngắn hạn.

### Loại phép tính và instruction mix

Tác vụ số học nguyên, floating point, vector/SIMD, mã hóa, nén, hashing và branch-heavy có đặc tính khác nhau. CPU có thể có vector instruction mạnh nhưng ứng dụng không tận dụng được nếu thư viện, compiler hoặc dữ liệu không phù hợp.

### Cache và bộ nhớ

Một workload có thể bị giới hạn bởi cache miss hoặc băng thông RAM thay vì số phép tính. Khi nhiều core truy cập dữ liệu lớn, băng thông bộ nhớ hoặc độ trễ truy cập có thể trở thành nút thắt. Thêm thread khi đã bão hòa memory bandwidth thường không làm throughput tăng tương ứng.

### Branch, lock và đồng bộ

Branch misprediction, lock contention, atomic operation và false sharing có thể khiến CPU tiêu tốn chu kỳ mà không tạo thêm công việc hữu ích. Nếu nhiều thread tranh cùng một lock, tăng logical processor có thể chỉ làm tăng thời gian chờ và chi phí chuyển ngữ cảnh.

### I/O, scheduler và runtime overhead

Thread chờ disk, network, database hoặc lock không sử dụng CPU liên tục. Garbage collection, JIT compilation, safepoint, context switch và tác vụ nền cũng tiêu thụ CPU. Do đó, CPU usage cao không phải lúc nào cũng là công việc nghiệp vụ; CPU usage thấp cũng không chứng minh ứng dụng còn khả năng phục vụ thêm nếu request đang chờ I/O hoặc một pool.

### Nhiệt độ, công suất và chia sẻ host

Thermal throttling, power limit, firmware, hypervisor scheduling và các workload khác trên cùng host có thể làm năng lực thực tế giảm so với lúc benchmark trên máy nhàn rỗi.

## 4. CPU affinity, cpuset và NUMA

### CPU affinity

CPU affinity giới hạn một tiến trình hoặc thread được phép chạy trên tập logical processor nào. Affinity có thể giúp giữ thread gần dữ liệu/cache hoặc tránh một số core, nhưng cũng có thể làm giảm khả năng scheduler phân phối tải nếu tập CPU quá hẹp.

Trên Linux, `taskset` có thể xem hoặc đặt affinity:

```bash
# Xem affinity của tiến trình
taskset -pc <PID>

# Chạy một lệnh trên CPU logic 0-3
taskset -c 0-3 java -jar service.jar
```

Affinity là tập CPU được phép chạy; nó không cấp thêm CPU time. Nếu tiến trình bị quota 1 CPU nhưng được phép chạy trên 8 logical processor, tổng CPU time vẫn bị giới hạn theo quota.

### cpuset trong container

`cpuset` giới hạn container hoặc tiến trình vào một tập CPU cụ thể. Ví dụ, container có thể chỉ được phép chạy trên CPU logic 2-5. Điều này khác với quota: cpuset quyết định **chạy ở đâu**, còn quota quyết định **được tiêu thụ bao nhiêu CPU time trong một khoảng thời gian**.

### NUMA

Máy chủ nhiều socket hoặc nhiều node bộ nhớ có thể dùng kiến trúc **Non-Uniform Memory Access (NUMA)**. Mỗi NUMA node có một nhóm CPU và bộ nhớ cục bộ; truy cập bộ nhớ ở node khác thường có độ trễ hoặc chi phí liên kết cao hơn truy cập local memory.

Một ứng dụng có nhiều thread nhưng dữ liệu nằm chủ yếu ở NUMA node khác có thể mất năng lực do remote memory access. CPU affinity, memory policy và cách bố trí heap/worker có thể ảnh hưởng hiệu năng. Không nên pin thread hoặc memory một cách máy móc; hãy đo trên topology thật.

Trên Linux có thể quan sát topology:

```bash
lscpu
numactl --hardware
```

`lscpu` thường hiển thị socket, core, thread và NUMA node. Trong container, kết quả có thể phản ánh topology host hoặc phần topology được trình bày; cần đối chiếu cpuset và quota thực tế.

## 5. CPU trong máy ảo và container

Ứng dụng không nhất thiết được dùng tất cả CPU mà hệ điều hành host nhìn thấy. Cần phân biệt ba giới hạn thường gặp:

1. **CPU quota:** giới hạn tổng CPU time mà cgroup có thể tiêu thụ trong một chu kỳ.
2. **CPU weight/shares:** trọng số tương đối khi nhiều cgroup cạnh tranh CPU; đây thường là cơ chế chia sẻ công bằng, không phải hard cap độc lập.
3. **CPU set/affinity:** tập logical processor mà tiến trình/container được phép chạy.

Trong cgroup v2 trên Linux, file `cpu.max` có dạng `quota period` tính bằng microsecond. Nếu quota là `150000` và period là `100000`, năng lực CPU trung bình tối đa tương ứng:

\[
CPU_{quota} = \frac{150000}{100000} = 1,5\ \text{CPU}
\]

Giá trị `max 100000` biểu thị không đặt quota cứng ở tầng này. Ví dụ 1,5 CPU có nghĩa cgroup được tiêu thụ tổng cộng khoảng 1,5 CPU-second trong mỗi giây theo cơ chế quota. Đây là năng lực tính theo thời gian CPU, không phải một nhân vật lý cố định được dành riêng.

Nếu cpuset cho phép chạy trên 4 logical processor nhưng quota là 1,5 CPU, các thread có thể chạy song song trên nhiều CPU trong một phần chu kỳ rồi bị throttled khi đã tiêu hết ngân sách CPU time. Nếu cpuset chỉ cho phép 1 CPU, quota 1,5 CPU không tạo ra khả năng chạy đồng thời trên 1,5 core; cpuset vẫn giới hạn vị trí thực thi.

### Đọc giới hạn cgroup v2

Trong môi trường cgroup v2, có thể kiểm tra:

```bash
# Quota và period
cat /sys/fs/cgroup/cpu.max

# CPU được phép sử dụng
cat /sys/fs/cgroup/cpuset.cpus.effective

# CPU time và số lần bị throttling
cat /sys/fs/cgroup/cpu.stat
```

Các đường dẫn có thể khác nếu container dùng cgroup namespace hoặc mount layout khác. Trên cgroup v1, quota, period và cpuset nằm trong các file thuộc controller tương ứng, ví dụ `cpu.cfs_quota_us`, `cpu.cfs_period_us` và `cpuset.cpus`.

Trong `cpu.stat`, các trường thường gặp ở cgroup v2 gồm:

- `usage_usec`: tổng CPU time đã tiêu thụ.
- `nr_periods`: số chu kỳ quota đã diễn ra.
- `nr_throttled`: số chu kỳ có throttling.
- `throttled_usec`: tổng thời gian bị throttling theo bộ đếm của cgroup.

Nếu `nr_throttled` và `throttled_usec` tăng liên tục trong lúc độ trễ tăng, ứng dụng có thể đang chạm CPU quota. Cần đọc metric theo tốc độ tăng trong một cửa sổ thời gian, không chỉ nhìn giá trị bộ đếm tích lũy.

### Ví dụ cấu hình container

Một container được cấu hình `--cpus=1.5` có giới hạn CPU time tương đương khoảng 1,5 CPU. Nếu chỉ đặt `--cpuset-cpus="2-5"`, container bị giới hạn vị trí chạy vào bốn CPU logic đó nhưng chưa chắc bị giới hạn ở mức 1,5 CPU time. Nếu đặt cả hai, ứng dụng phải tuân theo cả quota và cpuset.

Trong Kubernetes, `resources.limits.cpu` thường được chuyển thành quota CPU; `resources.requests.cpu` được dùng trong scheduling và có thể liên quan đến CPU weight/shares ở runtime. Request CPU không phải lúc nào cũng là hard cap. Cần phân biệt request, limit và cpuset do policy của node/runtime thiết lập.

## 6. Logical processor mà JVM nhìn thấy

JVM cần biết số CPU khả dụng để lựa chọn một số cấu hình mặc định và tối ưu runtime. Trong Java có thể truy vấn:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + processors);
```

`availableProcessors()` trả về số bộ xử lý mà JVM xem là khả dụng. Nó hữu ích để tham khảo khi sizing, nhưng không phải phép đo năng lực xử lý và không bảo đảm mỗi processor là một physical core độc lập.

Các JVM hiện đại có nhận biết môi trường container, nhưng kết quả còn phụ thuộc phiên bản JDK, tùy chọn JVM, cgroup version, quota/cpuset và cấu hình triển khai. Một số phiên bản hoặc cấu hình cũ có thể nhìn thấy CPU host thay vì giới hạn thực tế của container. Cần kiểm tra bằng cách so sánh:

- `Runtime.getRuntime().availableProcessors()` trong chính tiến trình ứng dụng.
- CPU quota và cpuset thực tế của container.
- Topology host/VM và số logical processor.
- CPU usage, throttling và throughput trong tải thử nghiệm.

Một số JDK hỗ trợ tùy chọn `-XX:ActiveProcessorCount=N` để override số processor JVM sử dụng cho việc sizing nội bộ. Đây là cấu hình chủ động; chỉ dùng khi đã hiểu cách JVM đang nhận diện CPU và đã đo ảnh hưởng đến GC, JIT, ForkJoinPool hoặc framework. Override số processor không làm tăng CPU quota hay tạo thêm năng lực phần cứng.

Đừng dùng `availableProcessors()` như kết luận rằng ứng dụng có thể xử lý đúng từng ấy request song song. Request có thể chờ I/O, giữ connection hoặc dùng CPU trong một phần nhỏ của vòng đời. Sizing phải dựa trên đặc tính công việc và số liệu vận hành.

## 7. CPU-bound và I/O-bound: cùng số thread nhưng nhu cầu CPU khác nhau

### CPU-bound workload

Tác vụ **CPU-bound** dành phần lớn thời gian thực thi lệnh trên CPU, ví dụ nén dữ liệu, mã hóa, xử lý ảnh, tính toán số học hoặc parsing nặng. Khi đã có đủ worker để giữ CPU bận, thêm thread thường không làm throughput tăng tương ứng; nó có thể tăng context switch, tranh chấp cache và chi phí đồng bộ.

Điểm bắt đầu hợp lý cho một worker pool CPU-bound thường gần số CPU hiệu dụng mà process/container được cấp, sau đó benchmark để điều chỉnh. Nếu SMT đem lại lợi ích, số worker tối ưu có thể cao hơn số physical core; nếu workload tranh chấp cache hoặc execution unit, số worker tối ưu có thể thấp hơn số logical processor.

### I/O-bound workload

Tác vụ **I/O-bound** thường dành nhiều thời gian chờ database, network, file hoặc dịch vụ ngoài. Trong lúc chờ, thread có thể không tiêu thụ CPU. Do đó số thread đồng thời có thể lớn hơn số CPU hiệu dụng mà vẫn có ích, nhưng chỉ trong giới hạn của connection pool, bộ nhớ, downstream và latency.

Tăng thread vô hạn vẫn nguy hiểm: mỗi platform thread thường cần stack và metadata; nhiều thread làm tăng scheduler overhead, contention và số request đồng thời giữ tài nguyên. Với workload nhiều I/O, có thể cân nhắc asynchronous I/O, reactive pipeline hoặc virtual threads, nhưng các mô hình này không làm tăng năng lực CPU hay database. Cần giới hạn concurrency tại các tài nguyên hữu hạn.

### Phân tách pool theo loại công việc

Một thiết kế thường gặp là tách pool CPU-bound khỏi pool thực hiện blocking I/O. Khi một tác vụ I/O bị chậm, nó không chiếm hết worker dành cho tính toán. Pool riêng cần giới hạn queue và concurrency để backpressure có hiệu lực.

Ví dụ cấu hình executor CPU-bound trong Java:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int cpuWorkers = Runtime.getRuntime().availableProcessors();
int queueCapacity = 500;
ExecutorService cpuPool = new ThreadPoolExecutor(
    cpuWorkers,
    cpuWorkers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Đây chỉ là điểm khởi đầu minh họa. Queue có giới hạn giúp hệ thống từ chối hoặc điều tiết khi producer nhanh hơn worker; cần xử lý `RejectedExecutionException` theo chính sách tải của ứng dụng. Trong production cần cân nhắc CPU quota, số worker của các pool khác, GC/JIT, workload nền, queue capacity và cơ chế shutdown. `availableProcessors()` có thể là logical processor count, không phải số physical core hoặc năng lực benchmarked.

## 8. Đo CPU demand và ước lượng throughput

Một cách thực tế để nối CPU với năng lực dịch vụ là đo **CPU time trên mỗi đơn vị công việc hoàn thành**.

Gọi:

- \(C\) là CPU time tiêu thụ trong khoảng đo, tính bằng CPU-second.
- \(N\) là số công việc hoàn thành thành công trong cùng khoảng đo.
- \(D = C/N\) là CPU demand trung bình trên mỗi công việc, tính bằng CPU-second/công việc.
- \(K\) là năng lực CPU hiệu dụng có thể cấp cho ứng dụng, tính bằng CPU tương đương.

Khi workload ổn định và CPU là giới hạn chính, throughput lý thuyết có thể ước lượng:

\[
X_{max} \approx \frac{K}{D}
\]

Ví dụ, nếu một request tiêu thụ trung bình 3 ms CPU time và container có năng lực quota 1,5 CPU:

\[
X_{max} \approx \frac{1,5\ \text{CPU-second/second}}
{0,003\ \text{CPU-second/request}} = 500\ \text{request/second}
\]

Đây là giới hạn lý thuyết khi toàn bộ CPU time có thể dành cho request đó và không có overhead hoặc tranh chấp khác. Năng lực production cần thấp hơn để giữ headroom cho GC, JIT, tác vụ nền, burst và biến động CPU demand. Nếu request còn phụ thuộc database hoặc network, throughput thực tế có thể thấp hơn nhiều.

Đo CPU demand phải dùng cùng phạm vi và cùng loại workload. Không chia tổng CPU time của host cho số request của một service nếu host chạy nhiều workload không liên quan. Cần đo CPU time ở process/container hoặc dùng profiler/trace phù hợp.

## 9. Hiệu quả song song và định luật Amdahl

Thêm core chỉ tăng tốc phần công việc có thể chạy song song. Nếu một phần công việc bắt buộc tuần tự, phần đó giới hạn mức tăng tốc tổng thể.

Định luật Amdahl mô tả speedup lý tưởng:

\[
S(N) = \frac{1}{(1-P) + \frac{P}{N}}
\]

Trong đó \(P\) là tỷ lệ công việc có thể song song hóa và \(N\) là số bộ xử lý thực thi tương đương trong mô hình lý tưởng.

Nếu 80% công việc có thể chạy song song và 20% phải tuần tự, khi tăng từ 1 lên 8 processor:

\[
S(8) = \frac{1}{0,2 + \frac{0,8}{8}} \approx 3,33
\]

Tăng processor lên 8 lần chỉ tạo speedup lý tưởng khoảng 3,33 lần. Thực tế thường thấp hơn vì đồng bộ, giao tiếp giữa thread, memory bandwidth, cache coherence, scheduling và phần overhead tăng theo số worker.

Vì vậy, khi throughput không tăng dù tăng thread, hãy tìm phần tuần tự, lock contention, queue, memory stall hoặc dependency bị giới hạn trước khi tiếp tục tăng số worker.

## 10. Đo năng lực CPU trong môi trường runtime

Không nên dùng một chỉ số duy nhất. Kết hợp topology, CPU time, utilization, throttling, throughput, latency và profiler để xác định năng lực hữu hiệu.

### Công cụ quan sát topology và tải

Trên Linux:

```bash
# Topology CPU: socket, core, thread, NUMA
lscpu

# Số CPU logic có thể dùng theo môi trường hiện tại (phụ thuộc phiên bản công cụ)
nproc

# Tiến trình đang sử dụng CPU và các thread
top -H -p <PID>

# Thống kê CPU theo thời gian
mpstat -P ALL 1

# Affinity của tiến trình
taskset -pc <PID>
```

`lscpu` thường mô tả topology mà kernel công bố; trong container, không nên mặc định đó là số CPU time được quota. `nproc` là chỉ báo nhanh, nhưng cách xử lý cgroup/affinity phụ thuộc phiên bản coreutils. Hãy đọc trực tiếp `cpu.max`, `cpuset.cpus.effective` và `cpu.stat` khi cần xác nhận giới hạn container.

### CPU utilization và CPU time

CPU utilization là tỷ lệ CPU đang bận trong một cửa sổ đo. Một process có thể dùng hơn 100% theo cách hiển thị của một số công cụ vì nó chạy đồng thời trên nhiều logical processor. Một dashboard khác có thể chuẩn hóa 100% theo tổng quota container. Luôn kiểm tra mẫu số:

- Phần trăm trên một logical processor.
- Phần trăm trên toàn host.
- Số CPU core-equivalent đang dùng.
- Phần trăm so với CPU limit của container.

CPU time là lượng thời gian CPU thực sự tiêu thụ. Nếu một process dùng tương đương 1 CPU trong 10 giây, nó tiêu thụ khoảng 10 CPU-second. Với container quota 2 CPU, tiêu thụ trung bình 1 CPU trong cùng thời gian tương ứng khoảng 50% quota.

### Nhận biết CPU throttling

Nếu container bị giới hạn quota, scheduler có thể tạm ngừng cgroup khi đã dùng hết ngân sách trong chu kỳ. Dấu hiệu gồm `nr_throttled` và `throttled_usec` tăng, throughput không tăng theo số thread, latency tăng ở giờ cao điểm hoặc khi burst.

CPU utilization có thể không luôn đứng ở 100% theo cách dashboard hiển thị dù throttling xảy ra; cửa sổ tổng hợp và cách chuẩn hóa metric có thể làm tín hiệu khó đọc. Hãy so sánh CPU usage với quota, throttling counters và latency cùng thời điểm.

### Profiling và xác định CPU hotspot

Khi CPU cao, profiler giúp xác định phần code đang tiêu tốn CPU. Java Flight Recorder (JFR), async-profiler và các công cụ profiling tương đương có thể cho biết method nóng, allocation, lock contention và call path. Dùng sampling profiler trong thời gian đại diện thường ít gây ảnh hưởng hơn instrument từng method ở production.

Một flame graph có thể chỉ ra CPU tập trung ở serialization, regex, JSON parsing, cryptography, GC hoặc một vòng lặp cụ thể. Cần phân biệt CPU time với wall-clock time: method có wall-clock cao có thể đang chờ I/O, trong khi CPU sample tập trung ở một method khác.

## 11. Quy trình benchmark để biết năng lực thực tế

Benchmark CPU cần phản ánh workload thực tế và được chạy trong môi trường có cấu hình tương đương production.

1. **Xác định loại công việc:** CPU-bound hay I/O-bound; tỷ lệ đọc/ghi; kích thước payload; dữ liệu nóng/lạnh; mức cache hit; số dependency.
2. **Ghi nhận môi trường:** model CPU, physical core, logical processor, SMT, NUMA, RAM, JDK, container CPU request/limit, quota, cpuset và cấu hình JVM.
3. **Warm-up JVM:** chạy đủ lâu để JIT biên dịch các đường code thường dùng và cache ổn định; không lấy kết quả vài giây đầu làm baseline duy nhất.
4. **Tăng tải theo nấc:** thay đổi concurrency hoặc tốc độ đến có kiểm soát, giữ mỗi nấc đủ lâu để quan sát throughput, p95/p99, CPU usage và throttling.
5. **Tách chi phí:** đo CPU time/request, wall-clock latency, GC/JIT, lock và dependency; xác định CPU có thật sự là bottleneck hay không.
6. **Lặp lại:** chạy nhiều lần trong điều kiện tương đương, tránh tiến trình nền hoặc host contention bất thường; báo cáo median và độ phân tán.
7. **Kiểm tra tải kéo dài:** soak test để thấy thermal throttling, power limit, memory pressure và hiệu năng suy giảm theo thời gian.

Khi so sánh hai cấu hình, giữ workload, dữ liệu, JDK, giới hạn container và cách đo giống nhau. Không so sánh kết quả chạy trên host nhàn rỗi với kết quả trong container đang bị quota hoặc tranh chấp host mà không nêu rõ điều kiện.

## 12. Tình huống thực tế: 16 logical processor nhưng container chỉ có 2 CPU

Một máy chủ có 8 physical core và SMT 2-way nên hệ điều hành host hiển thị 16 logical processor. Ứng dụng Java chạy trong container được cấp quota 2 CPU và cpuset cho phép dùng 4 logical processor. `Runtime.getRuntime().availableProcessors()` có thể trả về số khác nhau tùy JDK và cấu hình container awareness; nhóm vận hành cần kiểm tra giá trị trong process thực tế.

Khi tải tăng, nhóm quan sát thấy:

- CPU time của container gần 2 CPU-second mỗi giây.
- `nr_throttled` tăng đều trong `cpu.stat`.
- Throughput gần như đi ngang dù tăng worker pool từ 2 lên 8.
- p99 latency tăng và queue tác vụ tích lũy.
- CPU host vẫn còn nhiều logical processor rảnh.

Các dấu hiệu cho thấy container đang chạm quota 2 CPU. Host còn CPU rảnh không tự động cho phép container sử dụng thêm vì quota là giới hạn riêng. Tăng worker chỉ làm nhiều thread cạnh tranh ngân sách CPU và có thể tăng queue, context switch hoặc lock contention.

Các bước điều tra hợp lý:

1. Xác nhận `cpu.max`, `cpuset.cpus.effective` và giá trị `availableProcessors()` trong JVM.
2. Xác định CPU demand/request bằng CPU time và số request hoàn thành thành công.
3. Dùng JFR hoặc profiler tìm method nóng, allocation và lock contention.
4. Kiểm tra GC, JIT, tác vụ nền và các pool khác cùng tiêu thụ quota.
5. Chạy benchmark với concurrency khác nhau để tìm điểm throughput tối ưu và mức p99 đáp ứng SLO.
6. Nếu workload cần thêm năng lực, cân nhắc tăng CPU limit hoặc replica sau khi xác nhận dependency phía sau còn headroom.

Nếu profiling cho thấy phần lớn CPU dành cho JSON serialization, có thể giảm bản sao dữ liệu, tối ưu serializer hoặc thay đổi định dạng payload. Nếu CPU chủ yếu dành cho GC do allocation quá nhiều, tối ưu allocation và object lifetime có thể tăng throughput mà không cần tăng quota ngay lập tức.

## 13. Những điểm cần ghi nhớ

- Physical core là nhân thực thi phần cứng; logical processor là hardware thread mà hệ điều hành lập lịch.
- SMT làm tăng số logical processor trên một core nhưng không tạo thêm một physical core đầy đủ; lợi ích phụ thuộc workload.
- Năng lực thực tế còn phụ thuộc vi kiến trúc, xung nhịp duy trì, instruction mix, cache, memory bandwidth, lock, NUMA, nhiệt độ và host contention.
- Container chịu giới hạn quota, CPU weight và cpuset/affinity; quota giới hạn CPU time, cpuset giới hạn nơi được chạy.
- `Runtime.availableProcessors()` là thông tin JVM dùng để sizing, không phải benchmark và không bảo đảm năng lực xử lý tương đương số core.
- CPU-bound pool thường bắt đầu gần số CPU hiệu dụng rồi benchmark; I/O-bound workload có thể cần concurrency lớn hơn nhưng phải giới hạn theo downstream và bộ nhớ.
- Đo CPU time trên mỗi công việc giúp ước lượng throughput lý thuyết; cần dành headroom cho GC, JIT, tác vụ nền và biến động tải.
- Dùng topology, quota, throttling, utilization, latency, throughput và profiling cùng nhau để xác định bottleneck.

Hiểu đúng nhân CPU và logical processor giúp đặt giới hạn concurrency sát với năng lực runtime. Kết hợp giới hạn CPU thực tế trong container với benchmark và profiling sẽ giúp tránh sizing theo con số CPU danh nghĩa, giảm tranh chấp và dự đoán throughput đáng tin cậy hơn.
