# Nhận diện giới hạn mở rộng khi tăng số thread hoặc số lõi

Tăng số thread hoặc cấp thêm CPU core không bảo đảm ứng dụng chạy nhanh hơn theo cùng tỷ lệ. Một chương trình chỉ có thể tận dụng nhiều lõi khi công việc có phần đủ độc lập để chạy song song. Ngay cả khi có nhiều việc độc lập, lock, đồng bộ, chuyển ngữ cảnh, cấp phát bộ nhớ, giới hạn băng thông RAM hoặc dịch vụ phụ thuộc vẫn có thể làm throughput dừng tăng. Nếu thêm thread sau khi nút thắt đã bão hòa, ứng dụng có thể tốn CPU và bộ nhớ hơn trong khi p95/p99 latency xấu đi.

Trong quản lý tài nguyên runtime, cần phân biệt ba câu hỏi: công việc có thể song song đến đâu, môi trường thực sự cấp bao nhiêu năng lực CPU và chi phí phối hợp giữa các thread tăng như thế nào. Đo cả throughput, độ trễ và tài nguyên ở nhiều mức concurrency giúp xác định điểm mà việc thêm thread hoặc core còn có ích, cũng như điểm bắt đầu bão hòa.

## 1. Phân biệt concurrency và parallelism

**Concurrency** là khả năng quản lý nhiều công việc có tiến trình thực thi chồng lấp theo thời gian. **Parallelism** là thực hiện nhiều phần công việc thật sự cùng lúc trên các đơn vị xử lý khác nhau.

Một thread pool có 100 worker không có nghĩa 100 tác vụ CPU chạy đồng thời nếu máy chỉ có vài CPU core khả dụng. Scheduler sẽ luân phiên cấp CPU cho các thread. Ngược lại, một ứng dụng có ít thread vẫn có thể khai thác nhiều core nếu mỗi thread thực hiện một phần việc tính toán độc lập.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Thread | Luồng thực thi có trạng thái và stack riêng | Worker xử lý một task |
| Concurrency | Nhiều task cùng đang được quản lý | 500 request đang chờ I/O hoặc xử lý |
| Parallelism | Nhiều task thực sự chạy cùng thời điểm | 8 task tính toán trên 8 core khả dụng |
| CPU core | Đơn vị thực thi phần cứng | Core vật lý trong CPU |
| Logical processor | CPU logic mà hệ điều hành lập lịch | Hardware thread do SMT/Hyper-Threading cung cấp |
| CPU quota | Lượng thời gian CPU mà container được phép dùng trong một chu kỳ | Container được giới hạn tương đương 2 CPU |

Một request I/O-bound có thể dành phần lớn thời gian chờ mạng hoặc database. Tăng số task đồng thời có thể giúp CPU xử lý request khác trong lúc request trước chờ. Một tác vụ CPU-bound liên tục tính toán thì khác: thêm worker thường chỉ chia nhau cùng một lượng CPU khả dụng.

## 2. Vì sao tăng thread không làm throughput tăng mãi?

Khi số worker tăng từ thấp lên, nhiều task có thể được xử lý đồng thời hơn. Nhưng mỗi thread cũng tạo thêm chi phí và tranh chấp. Những giới hạn phổ biến gồm:

- **CPU bão hòa:** tổng nhu cầu CPU vượt năng lực thực tế, khiến thread phải chờ scheduler.
- **Lock contention:** nhiều thread tranh cùng một lock hoặc monitor, nên chỉ một số thread có thể tiến triển.
- **Chi phí đồng bộ:** atomic operation, barrier, queue và cập nhật trạng thái dùng chung tạo thêm công việc.
- **Context switching:** scheduler phải chuyển CPU giữa nhiều thread runnable; cache CPU có thể mất dữ liệu nóng.
- **Memory bandwidth:** các core cùng đọc/ghi RAM và tranh chấp băng thông bộ nhớ.
- **Cache coherence và false sharing:** ghi vào dữ liệu gần nhau có thể khiến cache line bị trao đổi giữa các core.
- **I/O hoặc downstream:** DB, filesystem, API bên ngoài hoặc network đạt giới hạn trước CPU.
- **GC và allocation:** nhiều worker có thể tạo object đồng thời, tăng allocation rate và áp lực garbage collector.
- **Giới hạn container:** CPU quota, cpuset hoặc throttling làm năng lực thấp hơn số core của host.

Khi các chi phí này tăng nhanh hơn phần công việc song song được bổ sung, throughput sẽ tăng chậm, đi ngang hoặc giảm. Latency có thể tăng trước khi throughput giảm vì task phải chờ lock, queue hoặc CPU lâu hơn.

### 2.1. Đường cong mở rộng điển hình

```text
Throughput
  ^
  |                         _________
  |                    ____/
  |                ___/
  |            ___/
  |        ___/
  |    ___/
  |___/________________________________> Số worker hoặc core
      tăng tốt       lợi ích giảm   bão hòa
```

Đường cong thực tế có thể đạt đỉnh rồi đi xuống nếu overhead, contention hoặc throttling trở nên nghiêm trọng. Không nên chỉ nhìn CPU utilization: CPU cao có thể là dấu hiệu đang tận dụng tốt năng lực, còn CPU thấp vẫn có thể đi cùng throughput thấp nếu thread bị block trên lock hoặc chờ downstream.

## 3. Giới hạn lý thuyết: định luật Amdahl

Định luật Amdahl mô tả giới hạn tăng tốc khi một phần chương trình không thể song song hóa. Gọi `s` là tỷ lệ công việc bắt buộc chạy tuần tự và `p` là số đơn vị xử lý song song:

\[
Speedup(p) = \frac{1}{s + \frac{1-s}{p}}
\]

Khi số core tăng rất lớn, phần tuần tự vẫn còn:

\[
Speedup_{max} = \frac{1}{s}
\]

Ví dụ, nếu 20% thời gian của một tác vụ là tuần tự (`s = 0.2`), tăng số core vô hạn cũng chỉ có thể đạt speedup tối đa 5 lần. Với 8 core lý tưởng:

\[
Speedup(8) = \frac{1}{0.2 + \frac{0.8}{8}} \approx 3.33
\]

Hiệu suất sử dụng song song tại `p` core là:

\[
Efficiency(p) = \frac{Speedup(p)}{p}
\]

Trong ví dụ trên, 8 core cho speedup khoảng 3,33 lần, tương ứng hiệu suất song song khoảng 41,7%. Đây là giới hạn lý thuyết chưa tính lock, scheduling, communication và memory contention; kết quả thực tế thường thấp hơn.

| Số core | Speedup lý thuyết khi 20% công việc tuần tự | Hiệu suất song song |
| ---: | ---: | ---: |
| 1 | 1,00x | 100% |
| 2 | 1,67x | 83,3% |
| 4 | 2,50x | 62,5% |
| 8 | 3,33x | 41,7% |
| 16 | 4,00x | 25,0% |

Kết quả cho thấy mỗi lần tăng gấp đôi core không tạo ra gấp đôi tốc độ. Khi phần tuần tự lớn, cần giảm phần tuần tự hoặc thay đổi thuật toán trước khi đầu tư thêm core.

### 3.1. Định luật Gustafson và kích thước bài toán

Định luật Amdahl thường xét một bài toán có kích thước cố định. Trong một số hệ thống, khi có thêm core, ta có thể xử lý bài toán lớn hơn trong thời gian tương tự. Cách nhìn này được mô tả bởi định luật Gustafson:

\[
ScaledSpeedup(p) = p - s(p-1)
\]

Mô hình này hữu ích cho batch processing, phân tích dữ liệu hoặc render khi khối lượng công việc có thể tăng cùng năng lực. Tuy vậy, nó không có nghĩa throughput dịch vụ luôn tăng tuyến tính. Hệ thống vẫn chịu giới hạn của I/O, memory, đồng bộ, downstream và SLO.

## 4. Xác định loại công việc trước khi tăng thread

### 4.1. CPU-bound

Task CPU-bound dành phần lớn thời gian thực hiện phép tính và ít chờ I/O. Ví dụ: mã hóa/giải mã, nén, xử lý ảnh, tính toán số, parsing nặng hoặc xử lý dữ liệu trong bộ nhớ.

Với nhóm này, số worker runnable thường nên bắt đầu gần số CPU core thực sự có thể sử dụng. Tăng worker vượt mức đó không tự tạo thêm năng lực tính toán. Nó có thể làm tăng context switch, run queue, stack memory và tranh chấp cache.

Nếu một task CPU-bound giữ lock trong lúc tính toán, việc tăng worker có thể làm nhiều thread cùng chờ lock. Khi đó cần giảm vùng critical section, phân vùng dữ liệu hoặc dùng cấu trúc dữ liệu phù hợp với truy cập đồng thời.

### 4.2. I/O-bound

Task I/O-bound thường chờ network, disk, database hoặc dịch vụ khác. Trong lúc một task chờ I/O, worker có thể xử lý task khác. Vì vậy, concurrency có thể lớn hơn số core.

Tuy nhiên, tăng thread chỉ giúp đến khi một giới hạn khác xuất hiện: connection pool đầy, DB đạt giới hạn query, socket tăng quá nhiều, memory giữ theo request tăng hoặc downstream bị quá tải. Cần đo thời gian chờ I/O và năng lực của dependency trước khi nâng concurrency.

### 4.3. Công việc hỗn hợp

Nhiều request có cả phần CPU và I/O. Ví dụ, một request nhận payload, gọi DB, gọi API khác rồi serialize kết quả. Một executor duy nhất cho tất cả bước có thể khiến task chờ I/O chiếm worker cần cho CPU, hoặc task CPU nặng làm chậm task nhẹ.

Có thể tách executor hoặc giới hạn concurrency theo loại công việc. Mỗi pool phải có giới hạn và ngân sách riêng; tổng worker, queue, connection và buffer vẫn phải nằm trong ngân sách tiến trình và downstream.

| Loại task | Cách bắt đầu chọn concurrency | Rủi ro khi tăng quá mức |
| --- | --- | --- |
| CPU-bound | Gần số CPU khả dụng, rồi benchmark | Context switch, cache contention, run queue |
| I/O-bound | Theo số thao tác chờ và giới hạn I/O/dependency | Thread, stack, connection và request memory tăng |
| Mixed | Tách giai đoạn CPU và I/O hoặc dùng pool riêng | Pool này làm nghẽn pool kia, queue và backpressure phức tạp |
| Batch lớn | Chia thành task có kích thước hợp lý, giới hạn song song | Memory pressure, GC, disk/network saturation |

## 5. Số core nhìn thấy không luôn bằng năng lực CPU có thể dùng

Ứng dụng Java có thể chạy trên máy vật lý, VM hoặc container. Số CPU mà host có, số logical processor và quota mà container được cấp có thể khác nhau.

### 5.1. Core vật lý và logical processor

SMT (Simultaneous Multithreading), còn được biết đến với tên Hyper-Threading trên một số CPU, cho phép một core vật lý cung cấp nhiều logical processor. Các logical processor chia sẻ một phần tài nguyên thực thi của core. Vì vậy, 2 logical processor trên cùng một core không tương đương 2 core vật lý độc lập.

SMT có thể cải thiện throughput khi một hardware thread thường xuyên bị stall và core còn tài nguyên thực thi có thể tận dụng. Mức cải thiện phụ thuộc loại workload. Với workload đã bão hòa execution unit hoặc memory bandwidth, SMT có thể mang lại ít lợi ích hoặc làm các luồng cạnh tranh nhiều hơn.

### 5.2. CPU quota và cpuset của container

Container có thể bị giới hạn CPU bằng quota hoặc bị giới hạn tập CPU được phép chạy qua cpuset. Ví dụ, host có 32 logical processor nhưng container chỉ được cấp quota tương đương 2 CPU. Tạo 16 worker CPU-bound không làm container có 16 CPU; các worker sẽ cạnh tranh trong quota nhỏ đó.

CPU quota thường được áp dụng theo chu kỳ. Khi container dùng hết quota trước khi chu kỳ kết thúc, các thread có thể bị throttled và phải chờ chu kỳ sau. Hiện tượng này làm latency tăng theo nhịp dù CPU utilization nhìn trên host không cao.

Khi benchmark trong container, cần ghi lại:

- CPU request và CPU limit của container.
- Cpuset hoặc danh sách CPU được phép chạy.
- CPU usage và throttled time/periods.
- Số processor mà JVM nhìn thấy.
- Mức cạnh tranh CPU trên node.

Trong Java, `Runtime.getRuntime().availableProcessors()` trả về số processor mà JVM xem là khả dụng. Giá trị này hữu ích làm điểm khởi đầu, nhưng cần xác minh với cấu hình container và phiên bản JVM đang chạy. Nó không thay thế việc đo throughput hoặc quan sát CPU throttling.

### 5.3. Không nhầm CPU request với CPU limit

Trong Kubernetes, CPU request được dùng khi lập lịch Pod và góp phần xác định trọng số tương đối khi các container tranh chấp CPU; nó không có nghĩa một lượng core luôn được dành riêng. CPU limit đặt trần sử dụng theo cấu hình runtime. Một container có request thấp nhưng limit cao có thể tận dụng CPU dư khi node rảnh, nhưng hiệu năng có thể biến động khi node đông. Với nền tảng khác, cần kiểm tra semantics của request và limit tương ứng.

## 6. Chi phí tạo và quản lý thread

Mỗi platform thread thường có stack riêng và trạng thái được JVM cùng hệ điều hành quản lý. Số thread lớn làm tăng bộ nhớ, chi phí lập lịch và khả năng tranh chấp. Việc tạo thread theo từng request có thể làm thread count tăng theo tải và gây áp lực lên memory limit.

Thread pool giảm chi phí tạo/hủy thread lặp lại, nhưng không loại bỏ giới hạn CPU. Một pool quá lớn có thể tạo nhiều worker runnable cùng cạnh tranh một lượng CPU nhỏ. Một pool có queue không giới hạn có thể giữ request và object trong heap lâu hơn khi tốc độ đến vượt tốc độ xử lý.

Khi quản lý executor, cần kiểm soát đồng thời:

- Core/max worker count.
- Queue capacity và chính sách khi queue đầy.
- Thời gian chờ và deadline của task.
- Số task active, queued, rejected và completed.
- Thời gian task chờ worker và thời gian thực thi.
- Thread count toàn tiến trình, không chỉ một executor.
- Vòng đời shutdown của executor.

### 6.1. Pool cho CPU-bound có giới hạn

Ví dụ cấu hình một executor có số worker cố định và queue hữu hạn:

```java
int workers = Math.max(
        1,
        Runtime.getRuntime().availableProcessors());

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

Đây là cấu hình khởi đầu để benchmark cho workload CPU-bound, không phải con số tối ưu mặc định. Cần điều chỉnh theo CPU thực sự khả dụng, thời gian task, các executor khác trong tiến trình và tải của runtime. Queue 200 chỉ là ví dụ; chọn dung lượng theo thời gian chờ cho phép và memory mỗi task. Khi queue đầy, `AbortPolicy` báo từ chối để tầng gọi có thể áp dụng backpressure hoặc phản hồi phù hợp.

Không dùng `Executors.newFixedThreadPool()` nếu cần giới hạn backlog mà không kiểm tra queue của nó: factory này sử dụng hàng đợi không giới hạn. Với dịch vụ chịu tải biến động, queue cần có giới hạn rõ.

### 6.2. Virtual thread không làm tăng số core

Virtual thread trong Java 21+ giúp biểu diễn nhiều tác vụ blocking với chi phí thread thấp hơn so với việc tạo một platform thread cho mỗi tác vụ. JVM có thể tạm dừng virtual thread khi nó chờ ở các thao tác blocking được hỗ trợ và dùng carrier thread để tiếp tục thực thi.

Virtual thread có thể giúp I/O-bound service quản lý concurrency cao hơn, giảm nhu cầu duy trì pool platform thread lớn. Chúng không làm phép tính CPU-bound chạy nhanh hơn số core hiện có. Nếu tạo rất nhiều virtual thread thực hiện tính toán liên tục, các thread vẫn cạnh tranh cùng CPU.

Với virtual thread, vẫn cần giới hạn tài nguyên downstream như connection pool, số request đồng thời, queue và memory. Không nên dùng pool thread để giới hạn mọi virtual thread theo cách cũ; hãy dùng semaphore hoặc admission control quanh tài nguyên thực sự cần giới hạn.

Hành vi pinning và tương tác với synchronized/native call phụ thuộc phiên bản JDK. Khi dùng virtual thread, kiểm tra tài liệu và công cụ chẩn đoán của đúng JDK đang triển khai, đặc biệt nếu workload có đoạn blocking trong vùng synchronized hoặc native method.

## 7. Các nút thắt khiến tăng core không hiệu quả

### 7.1. Phần tuần tự và lock contention

Một critical section được bảo vệ bằng lock chỉ cho phép một thread vào tại một thời điểm. Khi số worker tăng, hàng đợi chờ lock có thể dài hơn. Nếu lock được giữ trong thời gian dài hoặc bao quanh I/O, throughput có thể bị giới hạn bởi phần tuần tự.

Các hướng xử lý thường gồm:

- Giảm kích thước critical section.
- Không giữ lock khi thực hiện I/O hoặc công việc dài nếu không cần thiết.
- Chia dữ liệu thành partition để giảm số thread tranh cùng lock.
- Dùng immutable data hoặc copy-on-write khi phù hợp.
- Dùng cấu trúc dữ liệu concurrent có semantics phù hợp với truy cập thực tế.
- Đo thời gian chờ lock và số lần contention trước khi thay thuật toán.

Không thay `synchronized` bằng lock-free một cách máy móc. Cấu trúc lock-free vẫn có thể gây retry, cache-line bouncing và starvation; nó chỉ có lợi khi mô hình truy cập phù hợp.

### 7.2. Memory bandwidth và cache miss

Khi nhiều core cùng xử lý dữ liệu lớn, giới hạn có thể chuyển từ CPU sang băng thông RAM. Thêm core không giúp nếu memory controller đã bão hòa. Workload quét mảng lớn, join dữ liệu, nén hoặc xử lý ảnh có thể nhạy với cache locality và memory bandwidth.

Các cách cải thiện gồm tăng locality, xử lý theo block vừa cache, giảm số lần đọc/ghi dữ liệu, tái sử dụng dữ liệu trong cache và tránh tạo object trung gian không cần thiết. Cần profiling trên phần cứng mục tiêu vì hành vi cache và bandwidth phụ thuộc kiến trúc CPU.

### 7.3. False sharing và cache coherence

False sharing xảy ra khi nhiều thread ghi vào các biến khác nhau nhưng các biến nằm trên cùng cache line. Cache coherence khiến cache line liên tục được chuyển quyền sở hữu giữa các core, làm hiệu năng giảm dù các thread không chia sẻ cùng biến logic.

Triệu chứng có thể là CPU cao, throughput mở rộng kém và contention không thể hiện rõ ở Java monitor. Cần dùng profiler hoặc hardware performance counter phù hợp để xác định cache miss/coherence. Chỉ tối ưu padding hoặc layout sau khi có bằng chứng; thay đổi bố trí dữ liệu có thể làm tăng memory footprint.

### 7.4. Garbage collection và allocation

Tăng số worker thường làm tăng số task chạy đồng thời. Nếu mỗi task tạo nhiều object, allocation rate có thể tăng theo concurrency. GC phải xử lý lượng object lớn hơn; các object được giữ bởi queue hoặc request lâu hơn cũng làm live set tăng.

Khi throughput dừng tăng, cần kiểm tra allocation bytes/request, allocation rate, GC CPU, pause time, promotion và live set sau GC. Tối ưu allocation hot spot hoặc giới hạn số task đồng thời có thể đem lại lợi ích lớn hơn việc thêm core.

### 7.5. I/O và dependency bên ngoài

Một ứng dụng có thể có CPU còn trống nhưng throughput bị giới hạn bởi database hoặc API bên ngoài. Tăng thread trong trường hợp này có thể làm số kết nối và request đồng thời tới dependency tăng, khiến downstream quá tải.

Theo dõi connection pool active/idle/pending, acquisition latency, query latency, network RTT, timeout và error rate. Nếu dependency đã bão hòa, tăng concurrency ở phía gọi thường làm queue và retry tăng thêm.

## 8. Xác định điểm bão hòa bằng phép đo

Không nên chọn số thread chỉ dựa vào số core hoặc một công thức chung. Cần benchmark trên cấu hình gần production, tăng concurrency từng bước và tìm vùng mà throughput không còn tăng tương xứng hoặc SLO bắt đầu suy giảm.

### 8.1. Chuẩn bị phép đo

Trước khi chạy, ghi lại:

- Model CPU, số core vật lý, logical processor và memory.
- VM/container, CPU request/limit, cpuset và phiên bản JVM.
- Heap, GC, thread stack size và các executor đang hoạt động.
- Phiên bản ứng dụng, cấu hình và dữ liệu đầu vào.
- Tỷ lệ CPU-bound/I/O-bound, kích thước payload và phân bố task.
- Tình trạng DB, cache, network và các dependency.
- SLO, throughput mục tiêu và giới hạn error/rejection.

Giữ workload, dữ liệu và cấu hình nhất quán khi so sánh số worker. Nếu thay đồng thời số core, heap, GC và số thread, sẽ khó xác định yếu tố nào tạo ra khác biệt.

### 8.2. Tăng worker theo từng bước

Với workload CPU-bound, có thể thử các mức 1, 2, 4, 8 worker rồi tăng tiếp trong phạm vi tài nguyên được cấp. Với container giới hạn 2 CPU, các mức lớn hơn 2 vẫn có thể hữu ích nếu workload có blocking, nhưng cần tách phần CPU và thời gian chờ để diễn giải kết quả.

Ở mỗi mức, chạy đủ warm-up để JIT và cache ổn định, sau đó đo nhiều lần. Không lấy một lần chạy ngắn làm kết luận. Nếu kết quả dao động, tìm nguyên nhân như CPU steal, throttling, GC, background process hoặc cache state.

### 8.3. Chỉ số cần quan sát

| Nhóm | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Hiệu năng | Throughput, p50/p95/p99 latency | Xác định tốc độ xử lý và tác động lên người dùng |
| CPU | Utilization, run queue, throttled time | Phân biệt CPU bão hòa và CPU quota bị giới hạn |
| Thread | Runnable/blocked/waiting count, context switch | Nhận biết oversubscription và chờ lock/I/O |
| Đồng bộ | Lock wait, monitor contention, park time | Tìm phần tuần tự hoặc lock nóng |
| Bộ nhớ | Heap live set, allocation rate, RSS, stack | Phát hiện chi phí tăng theo concurrency |
| GC | GC CPU, pause, promotion, collection rate | Xác định áp lực do allocation hoặc live set |
| I/O | Disk/network latency, DB pool wait, downstream latency | Xác định dependency là nút thắt |
| Queue | Queue depth, wait time, rejected tasks | Phát hiện backlog tăng và thiếu backpressure |

CPU utilization cao không tự động là xấu nếu throughput và latency vẫn đáp ứng SLO, còn headroom phù hợp. CPU utilization thấp cũng không chứng minh ứng dụng còn năng lực nếu thread bị block hoặc chờ lock.

### 8.4. Phân biệt throughput plateau và latency collapse

Throughput plateau là thời điểm tăng concurrency nhưng số công việc hoàn tất mỗi giây gần như không tăng. Latency collapse là khi queue hoặc thời gian chờ tăng nhanh, p95/p99 vượt SLO và error/rejection tăng.

Nếu throughput plateau nhưng latency còn ổn định, có thể đã đạt năng lực hữu ích. Nếu latency tăng mạnh sau khi plateau, hệ thống đang nhận nhiều công việc hơn khả năng hoàn tất; cần giới hạn concurrency hoặc queue.

## 9. Cách đọc kết quả benchmark

Ví dụ giả định workload CPU-bound có kết quả sau:

| Worker | Throughput (task/s) | p95 latency (ms) | CPU usage |
| ---: | ---: | ---: | ---: |
| 1 | 100 | 10 | 18% |
| 2 | 190 | 11 | 36% |
| 4 | 350 | 13 | 70% |
| 8 | 390 | 24 | 96% |
| 12 | 385 | 41 | 98% |
| 16 | 360 | 58 | 99% |

Đây là số liệu minh họa. Throughput tăng tốt từ 1 đến 4 worker, chỉ tăng nhẹ ở 8, rồi giảm khi số worker tiếp tục tăng. p95 latency tăng mạnh từ 8 worker trở đi. Điểm vận hành hợp lý có thể nằm gần 4 hoặc 8 worker tùy SLO và headroom; 16 worker không có lợi dù số task đồng thời lớn hơn.

Khi chọn điểm vận hành, không chỉ chọn mức throughput cao nhất. Cần xét:

- p95/p99 có nằm trong SLO không?
- Có còn CPU headroom cho GC, logging, health check và công việc nền không?
- Thời gian xử lý có ổn định khi tải biến động không?
- Queue có tăng liên tục hay được giải phóng sau spike?
- Downstream có chịu được concurrency này không?
- Khi mất một replica, số worker còn lại có đáp ứng tải thiết kế không?

### 9.1. Tính speedup và efficiency từ kết quả

Nếu throughput ở một worker là `T1` và throughput ở `p` worker là `Tp`, speedup đo được là:

\[
Speedup(p) = \frac{T_p}{T_1}
\]

Hiệu suất mở rộng là:

\[
Efficiency(p) = \frac{T_p}{p \times T_1}
\]

Nếu throughput ở 1 worker là 100 task/s và ở 8 worker là 390 task/s, speedup là 3,9 lần và efficiency là khoảng 48,75%. Efficiency giảm không tự động nghĩa là cần sửa; cần xem giá trị throughput tuyệt đối, chi phí tài nguyên và mục tiêu SLO.

## 10. Phương pháp benchmark phù hợp

### 10.1. Microbenchmark và benchmark hệ thống

JMH phù hợp để đo một đoạn tính toán Java nhỏ trong điều kiện JVM được warm-up và tối ưu hóa phù hợp. Không nên dùng một vòng lặp `System.nanoTime()` đơn giản để kết luận hiệu năng vì JIT, dead-code elimination, constant folding, GC và scheduling có thể làm kết quả sai lệch.

Benchmark hệ thống cần chạy ứng dụng cùng network, storage, database, container limit và workload đại diện. Một microbenchmark tốt không chứng minh service có thể đạt throughput tương tự khi chạy production.

### 10.2. Warm-up, lặp lại và độ ổn định

- Tách warm-up khỏi thời gian đo.
- Chạy nhiều iteration và báo cáo phân bố, không chỉ một giá trị trung bình.
- Giữ JDK, GC, heap và cờ JVM giống nhau giữa các lần so sánh.
- Đảm bảo máy benchmark không chạy công việc nền bất thường.
- Ghi lại GC, compilation và CPU throttling trong thời gian đo.
- Dùng dữ liệu đủ lớn và đủ đa dạng để tránh chỉ đo cache nóng hoặc dữ liệu tối ưu bất thường.

### 10.3. Closed-loop và open-loop load

Closed-loop load generator gửi request mới sau khi request trước hoàn tất. Khi server chậm, tốc độ gửi tự giảm; cách này có thể che giấu tình trạng quá tải và coordinated omission.

Open-loop generator duy trì tốc độ đến độc lập với thời gian phản hồi. Nó hữu ích để quan sát queue và latency khi tải đến không giảm theo tốc độ xử lý. Cần chọn mô hình phù hợp với hành vi production và bảo đảm load generator không trở thành nút thắt.

### 10.4. Thử cả tải bình thường và tải suy giảm

Ngoài benchmark trên hệ thống khỏe, cần thử khi một dependency chậm, cache miss tăng, một replica mất hoặc CPU quota bị giảm. Một cấu hình worker tối ưu trong điều kiện lý tưởng có thể làm hệ thống sụp nhanh hơn khi downstream chậm vì giữ quá nhiều request và connection cùng lúc.

## 11. Chọn chiến lược concurrency trong Java

### 11.1. Dùng executor riêng cho loại công việc khác nhau

CPU-bound task và blocking I/O task có đặc tính khác nhau. Dùng một pool chung có thể khiến task blocking chiếm hết worker, hoặc task CPU nặng làm các thao tác nhẹ phải chờ. Tách executor giúp kiểm soát giới hạn, nhưng cần tránh tạo quá nhiều pool với tổng số worker vượt ngân sách.

### 11.2. ForkJoinPool và work stealing

`ForkJoinPool` phù hợp với công việc có thể chia thành các task nhỏ, độc lập và thường không block lâu. Work stealing cho phép worker rảnh lấy task từ queue của worker khác, giúp cân bằng tải khi kích thước task không đồng đều.

Nếu task blocking lâu, worker có thể bị chiếm và giảm parallelism hữu ích. Cần dùng cơ chế phù hợp cho blocking task hoặc tách chúng sang executor khác. Parallel stream thường dùng common ForkJoinPool; việc tăng parallelism toàn cục có thể ảnh hưởng các phần khác của ứng dụng.

### 11.3. Semaphore để giới hạn tài nguyên downstream

Khi có nhiều task nhưng một dependency chỉ chịu được số request đồng thời giới hạn, semaphore có thể giới hạn số task đi vào vùng sử dụng dependency.

```java
Semaphore dbPermits = new Semaphore(20);

Result queryWithLimit(Query query)
        throws InterruptedException, SQLException {
    dbPermits.acquire();
    try {
        return database.query(query);
    } finally {
        dbPermits.release();
    }
}
```

Trong ứng dụng thực tế, cần dùng `tryAcquire(timeout, unit)` hoặc deadline nếu không thể chờ vô hạn, và xử lý interruption đúng cách. Số permit cần dựa trên ngân sách DB và tổng concurrency từ mọi replica, không chỉ một JVM.

### 11.4. Tránh dùng số thread làm cơ chế giới hạn duy nhất

Thread count không phải lúc nào cũng đại diện số công việc đang giữ tài nguyên. Virtual thread có thể có số lượng rất lớn trong khi carrier thread ít hơn; async pipeline có thể có nhiều task không gắn với thread cố định. Hãy giới hạn tài nguyên cụ thể bằng semaphore, bounded queue, rate limiter hoặc connection pool thay vì chỉ giảm số thread.

## 12. Khi nào nên thêm core, thêm thread hoặc tối ưu thuật toán?

| Dấu hiệu quan sát | Hướng ưu tiên |
| --- | --- |
| CPU thấp, worker ít, queue task tăng, workload có thể song song | Tăng concurrency có kiểm soát và đo lại |
| CPU đã bão hòa, throughput plateau, context switch tăng | Không tiếp tục tăng thread; tối ưu thuật toán hoặc cấp thêm CPU nếu có headroom theo SLO |
| Lock wait cao hoặc một critical section nóng | Giảm contention, phân vùng dữ liệu, rút ngắn vùng khóa |
| Memory bandwidth/cache miss cao | Cải thiện locality, giảm lượng dữ liệu đọc/ghi và allocation |
| CPU throttling cao trong container | Xem lại quota/cpuset và kế hoạch cấp CPU |
| DB pool wait hoặc downstream latency cao | Giới hạn concurrency, tối ưu dependency và kiểm tra tổng pool |
| GC CPU/pause tăng cùng allocation rate | Giảm allocation, live set hoặc concurrency giữ object |
| Một phần tuần tự lớn | Giảm phần tuần tự hoặc thay đổi cấu trúc thuật toán |
| CPU thấp nhưng thread blocked nhiều | Điều tra lock, I/O, queue và dependency trước khi thêm core |

Thêm core phù hợp khi workload có phần song song đáng kể, CPU là nút thắt và hệ thống có thể dùng thêm năng lực đó. Thêm thread phù hợp khi có đủ công việc độc lập và worker hiện tại thường xuyên không runnable vì chờ I/O. Tối ưu thuật toán phù hợp khi phần tuần tự, contention hoặc memory traffic chi phối.

## 13. Quy trình xác định giới hạn mở rộng

Có thể áp dụng quy trình sau cho một service hoặc batch worker:

1. **Xác định loại workload:** tỷ lệ CPU-bound, I/O-bound, blocking và thời gian giữ tài nguyên.
2. **Xác định năng lực CPU thực tế:** core vật lý/logical, container quota, cpuset và processor JVM nhìn thấy.
3. **Đo baseline:** throughput, p95/p99, CPU, run queue, thread state, lock wait, GC và dependency latency.
4. **Tăng worker theo từng bước:** giữ workload và cấu hình khác ổn định; warm-up và lặp lại phép đo.
5. **Tìm plateau và suy giảm:** xác định lúc throughput tăng ít, latency tăng nhanh hoặc error/rejection xuất hiện.
6. **Tìm tài nguyên đầu tiên bão hòa:** CPU, lock, memory bandwidth, GC, connection pool, network hoặc queue.
7. **Chọn concurrency có headroom:** đáp ứng SLO và chịu được biến động tải hoặc mất một phần năng lực.
8. **Kiểm chứng trong container và tình huống suy giảm:** đo lại với quota, node contention và dependency latency gần production.

Sơ đồ chẩn đoán:

```mermaid
flowchart TD
    A[Throughput không tăng khi thêm worker] --> B{CPU bão hòa?}
    B -->|Có| C{Throttling hoặc run queue cao?}
    C -->|Có| D[Kiểm tra quota, cpuset và oversubscription]
    C -->|Không| E[Kiểm tra phần tuần tự, lock và memory bandwidth]
    B -->|Không| F{Thread chờ lock hoặc I/O?}
    F -->|Lock| G[Giảm contention và vùng critical section]
    F -->|I/O| H[Kiểm tra pool và downstream]
    F -->|Không| I[Kiểm tra GC, queue và benchmark]
    D --> J[Điều chỉnh rồi benchmark lại]
    E --> J
    G --> J
    H --> J
    I --> J
```

## 14. Ví dụ: chọn số worker cho dịch vụ Java trong container

Giả sử một service chạy trong container có quota tương đương 4 CPU. Workload có bước tính toán CPU-bound sau khi nhận dữ liệu, rồi ghi kết quả ra database. Thử nghiệm ban đầu cho thấy:

- 1 worker: CPU thấp, throughput tăng rõ khi thêm worker.
- 4 worker: CPU gần mức sử dụng tối đa, throughput vẫn tăng.
- 8 worker: throughput chỉ tăng nhẹ, p99 latency tăng và run queue dài hơn.
- 16 worker: throughput giảm, context switch và số task chờ tăng.

Kết quả gợi ý vùng 4 worker là điểm khởi đầu tốt cho phần tính toán, nhưng không nhất thiết là số worker tối ưu cho toàn bộ request. Có thể tách phần CPU sang executor có giới hạn và phần I/O sang cơ chế async hoặc executor riêng. DB connection pool cần giới hạn độc lập để tổng connection từ mọi replica không vượt ngân sách DB.

Nếu sau khi tách pool, CPU executor 4 worker có queue tăng liên tục trong khi CPU vẫn bão hòa, cần xem lại chi phí tính toán trên mỗi request hoặc thêm CPU capacity. Nếu CPU còn thấp nhưng DB pool pending tăng, tăng CPU worker không giải quyết nút thắt; cần điều tra query latency, connection hold time và giới hạn DB.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| Càng nhiều thread càng nhanh | Thread tăng overhead và contention; throughput có thể plateau hoặc giảm |
| Một logical processor tương đương một core vật lý | SMT chia sẻ tài nguyên core, mức tăng phụ thuộc workload |
| Container thấy host có 32 CPU nên có thể dùng 32 CPU | Quota và cpuset có thể giới hạn năng lực thấp hơn |
| CPU utilization 100% luôn là lỗi | Có thể là tận dụng tốt nếu throughput, latency và headroom đáp ứng mục tiêu |
| CPU utilization thấp nghĩa là thiếu core | Thread có thể đang chờ lock, I/O, queue hoặc dependency |
| Virtual thread làm CPU-bound nhanh hơn | Virtual thread giảm chi phí quản lý concurrency, không tạo thêm năng lực CPU |
| Tăng connection pool sẽ giảm latency | Pool lớn có thể làm downstream quá tải và tăng tổng connection |
| Benchmark một lần là đủ | JIT, GC, cache và nhiễu môi trường khiến kết quả cần lặp lại |
| Throughput cao nhất luôn là cấu hình tốt nhất | Cần xét p95/p99, error, chi phí tài nguyên và khả năng chịu lỗi |

## 16. Nguyên tắc thực hành

- Phân biệt concurrency với parallelism và phân loại workload trước khi chọn số worker.
- Với CPU-bound task, bắt đầu gần số CPU khả dụng rồi benchmark; không xem đó là quy tắc cứng.
- Với I/O-bound task, tăng concurrency theo thời gian chờ nhưng giới hạn pool và dependency.
- Tính phần tuần tự bằng tư duy Amdahl trước khi kỳ vọng tăng tốc tuyến tính.
- Kiểm tra core vật lý, logical processor, CPU quota, cpuset và CPU throttling.
- Theo dõi run queue, context switch, lock wait, memory bandwidth, allocation và GC.
- Dùng bounded queue và backpressure để không giữ vô hạn task trong heap.
- Tách executor theo loại công việc khi có lý do đo được; tính tổng worker và tài nguyên trên toàn tiến trình.
- Dùng virtual thread để quản lý nhiều tác vụ blocking khi phù hợp, nhưng vẫn giới hạn tài nguyên downstream.
- Benchmark với warm-up, nhiều lần lặp và workload đại diện; so sánh cả throughput lẫn p95/p99 latency.
- Chọn điểm vận hành có headroom, không chỉ điểm có throughput cực đại trong điều kiện lý tưởng.

Giới hạn mở rộng xuất hiện khi phần công việc có thể song song không còn đủ bù chi phí phối hợp và tranh chấp tài nguyên. Tăng thread chỉ hữu ích khi có task độc lập cần chạy hoặc có thời gian chờ có thể chồng lấp; tăng core chỉ hữu ích khi CPU thực sự là nút thắt và workload có thể tận dụng thêm năng lực. Đo đúng trong môi trường triển khai, tìm tài nguyên bão hòa đầu tiên và chọn concurrency theo SLO giúp hệ thống đạt throughput ổn định mà không tiêu tốn thread và CPU vượt nhu cầu.
