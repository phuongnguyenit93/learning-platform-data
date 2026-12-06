# Giới hạn của đo thời gian thủ công bằng nanoTime()

`System.nanoTime()` là công cụ phù hợp để đo khoảng thời gian đã trôi qua trong một process Java. Nó dùng đồng hồ đơn điệu (monotonic clock), không phải đồng hồ lịch và không trả về timestamp có thể chuyển thành ngày giờ. Tuy nhiên, tên phương thức có chữ *nano* không có nghĩa mỗi lần gọi đều chính xác đến một nanosecond, cũng không có nghĩa một phép đo vài chục nanosecond sẽ phản ánh chính xác chi phí của một method.

Đo thời gian thủ công bằng cách đọc `nanoTime()` trước và sau một đoạn code rất dễ tạo ra kết quả sai lệch. Kết quả có thể bị ảnh hưởng bởi timer resolution, chi phí đọc đồng hồ, JIT warmup và tối ưu hóa, garbage collection, safepoint, OS scheduling, CPU frequency, contention, cache state và chính cách viết vòng lặp đo. Một lần chạy nhanh hoặc một con số trung bình duy nhất không đủ để kết luận implementation nào tốt hơn.

Bài học này giải thích hợp đồng của `nanoTime()`, các nguồn sai số thường gặp, cách thiết kế phép đo thủ công có giới hạn rõ ràng và khi nào cần chuyển sang JMH hoặc load test. Mục tiêu là biết con số đang đo đại diện cho điều gì, hiểu vì sao nó có thể sai và đưa ra kết luận hiệu năng dựa trên dữ liệu có thể lặp lại.

## 1. Hợp đồng của System.nanoTime()

### 1.1 Đồng hồ đơn điệu dùng để đo elapsed time

`System.nanoTime()` trả về giá trị thời gian có độ phân giải cao từ một nguồn thời gian đơn điệu do JVM/hệ điều hành cung cấp. Giá trị có origin tùy ý, thường không liên quan đến Unix epoch hoặc ngày giờ thực tế.

Điều quan trọng là lấy hiệu giữa hai lần đọc:

```java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;

System.out.println("Elapsed: " + elapsedNanos + " ns");
```

Giá trị tuyệt đối của `start` không có ý nghĩa như timestamp. Chỉ khoảng chênh lệch giữa hai lần đọc trong cùng một JVM mới là thông tin cần dùng.

### 1.2 Không dùng nanoTime để lấy giờ hiện tại

Không chuyển trực tiếp kết quả `nanoTime()` thành ngày giờ. Khi cần timestamp để ghi log, lưu sự kiện hoặc hiển thị cho người dùng, dùng `Instant.now()` hoặc `System.currentTimeMillis()`.

| Nhu cầu | API phù hợp |
|---|---|
| Đo thời lượng method hoặc timeout | `System.nanoTime()` |
| Lấy thời điểm hiện tại theo lịch | `Instant.now()` |
| Lấy epoch milliseconds | `System.currentTimeMillis()` |
| Tính deadline/timeout trong cùng process | Lưu mốc `nanoTime()` và so sánh bằng phép trừ |

Wall clock có thể được điều chỉnh bởi đồng bộ thời gian, người quản trị hoặc hệ thống ảo hóa. Monotonic clock được thiết kế cho elapsed time và tránh việc đồng hồ lịch nhảy lùi/tiến làm sai phép đo khoảng thời gian.

### 1.3 Nanosecond là đơn vị, không phải cam kết độ chính xác

API trả giá trị tính theo nanosecond, nhưng độ phân giải thực tế phụ thuộc nền tảng và runtime. Nếu clock chỉ cập nhật theo các bước lớn hơn một nanosecond, nhiều lần gọi gần nhau có thể trả về cùng giá trị hoặc các giá trị cách nhau nhiều nanosecond.

Phân biệt ba khái niệm:

- **Unit:** đơn vị biểu diễn kết quả; với `nanoTime()` là nanosecond.
- **Resolution:** bước nhỏ nhất mà nguồn clock có thể phân biệt trong môi trường hiện tại.
- **Accuracy:** mức gần đúng với thời gian thực đã trôi qua.

Độ phân giải nhỏ không tự động bảo đảm độ chính xác cao. Ngược lại, API có đơn vị nanosecond vẫn có thể dùng được cho timeout dài dù clock không phân biệt được từng nanosecond.

### 1.4 Chỉ so sánh hiệu, không so sánh mốc tuyệt đối

Không viết logic timeout như sau:

```java
long deadline = System.nanoTime() + timeoutNanos;
if (System.nanoTime() >= deadline) {
    // timeout
}
```

So sánh mốc tuyệt đối có thể gặp vấn đề khi giá trị `long` tràn vòng. Mẫu an toàn hơn là so sánh hiệu giữa thời điểm hiện tại và mốc bắt đầu:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

long start = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(3);

while (!condition()) {
    if (System.nanoTime() - start >= timeoutNanos) {
        throw new TimeoutException("Operation timed out");
    }
}
```

Phép trừ vẫn hoạt động qua overflow của bộ đếm nếu khoảng thời gian được đo nhỏ hơn khoảng nửa miền `long` (xấp xỉ 292 năm khi tính theo nanosecond). Với timeout ứng dụng thông thường, điều kiện này được đáp ứng.

### 1.5 Đổi đơn vị đúng cách

Tránh tự nhân số lớn mà không xét overflow:

```java
import java.util.concurrent.TimeUnit;

long start = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(5);
long elapsedNanos = System.nanoTime() - start;
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
```

`TimeUnit` giúp biểu đạt đơn vị rõ ràng và giảm lỗi nhầm millisecond với nanosecond. Nếu tự nhân `seconds * 1_000_000_000L`, cần bảo đảm phép nhân không overflow.

## 2. Một phép đo thủ công thực sự đo điều gì?

### 2.1 Khoảng bao quanh đoạn code

Mẫu cơ bản:

```java
long start = System.nanoTime();
long result = calculate(input);
long elapsed = System.nanoTime() - start;
```

Con số này bao gồm mọi thứ xảy ra giữa hai lần đọc clock trong thread đo, chẳng hạn:

- Thời gian thực thi code được gọi.
- Chi phí gọi method và truy cập dữ liệu.
- Cache miss, memory stall và branch misprediction.
- Thread bị OS scheduler tạm ngưng rồi chạy tiếp.
- Safepoint hoặc GC pause xảy ra trong khoảng đo.
- Lock contention hoặc chờ tài nguyên đồng bộ.
- Một phần chi phí của instrumentation và timer.

Vì vậy, `elapsed` là thời gian đồng hồ đơn điệu đã trôi qua giữa hai mốc, không nhất thiết là CPU time của method. Nếu thread bị deschedule 5 ms giữa phép đo, elapsed time vẫn tính khoảng đó dù thread không sử dụng CPU trong 5 ms ấy.

### 2.2 Wall elapsed time khác CPU time

Nếu cần biết thread/process tiêu thụ CPU bao lâu, cần dùng công cụ đo CPU time phù hợp, ví dụ `ThreadMXBean` cho CPU time của platform thread khi được hỗ trợ hoặc profiler hệ điều hành/JFR. `nanoTime()` không tự phân biệt thời gian chạy CPU với thời gian chờ hoặc bị scheduler trì hoãn.

| Đại lượng | Bao gồm thời gian bị deschedule/chờ? | Dùng để trả lời |
|---|---|---|
| Elapsed time từ `nanoTime()` | Có | Người gọi đã chờ bao lâu? |
| Thread CPU time | Không tính thời gian thread không chạy trên CPU | Thread thực sự tiêu thụ CPU bao lâu? |
| Process CPU time | Tổng CPU time của các thread/process | Process đã dùng bao nhiêu CPU? |
| Throughput | Số operation hoàn thành trên đơn vị thời gian | Hệ thống xử lý được bao nhiêu công việc? |

Đừng so sánh elapsed time của một đoạn code với CPU time rồi coi chúng là cùng đại lượng.

### 2.3 Đo một operation hay cả hệ thống?

Đo một method trong một thread không đại diện cho latency request end-to-end, throughput nhiều thread hoặc hiệu năng toàn hệ thống. Request thực tế có thể đi qua queue, network, connection pool, database, serialization, lock và retry.

Trước khi đo, xác định câu hỏi:

- Một thao tác CPU-bound mất bao lâu?
- Một request end-to-end có latency phân phối ra sao?
- Một service xử lý được bao nhiêu request/giây?
- Một thread tiêu thụ bao nhiêu CPU?
- Một thay đổi làm tăng allocation hoặc GC thế nào?

Mỗi câu hỏi cần cách đo và công cụ khác nhau.

## 3. Chi phí và giới hạn của chính timer

### 3.1 Đọc clock cũng tốn thời gian

Mỗi lời gọi `System.nanoTime()` có chi phí. Chi phí này phụ thuộc CPU, OS, JVM và cách runtime đọc clock. Khi đoạn code cần đo chỉ mất vài chục nanosecond, chi phí hai lần đọc clock có thể chiếm tỷ lệ lớn so với công việc.

Ví dụ, nếu operation mất 20 ns nhưng timer calls và các lệnh đo có chi phí tương đương, kết quả không thể được hiểu đơn giản là “method tốn 20 ns”. Phép đo có thể chủ yếu phản ánh harness.

### 3.2 Không nên trừ một hằng số timer overhead một cách máy móc

Một cách làm thường gặp là đo một đoạn rỗng, lấy trung bình rồi trừ khỏi mọi kết quả. Cách này không đáng tin vì:

- Chi phí timer thay đổi theo trạng thái CPU/cache và runtime.
- JIT có thể tối ưu đoạn code rỗng khác với code thật.
- Hai lần đọc clock không nhất thiết có chi phí cố định.
- Scheduler, interrupts và safepoint có thể tác động khác nhau giữa các lượt.
- Phép trừ có thể làm nhiễu trở nên lớn hơn tín hiệu cần đo.

Thay vì cố hiệu chỉnh một hằng số, hãy tăng thời lượng mỗi phép đo lên mức đủ lớn, dùng nhiều iteration có kiểm soát và sử dụng benchmark harness như JMH.

### 3.3 Đo đoạn quá ngắn

Nếu elapsed time chỉ bằng một hoặc vài bước clock, kết quả có thể bằng 0 hoặc dao động theo quantization. Khi đó, tính `elapsed / iterations` không tạo ra độ chính xác mới; nó chỉ chia sai số tổng cho số iteration.

Đo một batch lớn hơn có thể giảm tỷ lệ timer overhead, nhưng không tự khắc phục JIT optimization, loop overhead hoặc thay đổi hành vi do batching. JMH được thiết kế để quản lý nhiều vấn đề này tốt hơn.

## 4. JIT compilation và warmup

### 4.1 Java code không chạy ở một trạng thái cố định

Trong HotSpot, method có thể được diễn giải hoặc biên dịch qua nhiều tier. Khi method trở nên nóng, runtime thu thập profile rồi JIT biên dịch code tối ưu hơn. Một lần đo ngay sau startup có thể đo interpreter hoặc compiled code cấp thấp, trong khi lần đo sau lại chạy code đã tối ưu.

Các yếu tố làm kết quả thay đổi:

- Class loading và class initialization.
- Interpreter execution trước khi method đủ nóng.
- Tiered compilation và OSR (On-Stack Replacement).
- JIT compilation diễn ra đồng thời với benchmark.
- Deoptimization khi speculative assumption không còn đúng.
- Code cache pressure hoặc compilation queue.

Vì thế, không nên chạy một lần method rồi dùng kết quả làm baseline hiệu năng ổn định.

### 4.2 Warmup không chỉ là gọi method vài lần

Warmup cần đưa code và dữ liệu đến trạng thái đại diện cho workload cần đo. Một method có thể chưa đạt tier compilation cao sau vài lần gọi; hoặc warmup với input đơn hình có thể tạo profile khác production nơi receiver/type/data đa dạng.

Warmup không kiểm soát có thể gây hai loại sai lệch:

- Đo quá sớm: code chưa được biên dịch/tối ưu.
- Warmup sai workload: code được tối ưu cho kiểu dữ liệu hoặc nhánh khác với workload thật.

JMH cung cấp các iteration warmup riêng và chạy benchmark trong nhiều fork để giảm ảnh hưởng profile/JVM state từ phép đo trước.

### 4.3 Dead-code elimination

Nếu kết quả tính toán không được sử dụng, JIT có thể loại bỏ phép tính:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    compute(i); // Kết quả bị bỏ đi.
}
long elapsed = System.nanoTime() - start;
```

Nếu `compute()` không tạo side effect quan sát được và kết quả không được dùng, JIT có thể loại bỏ một phần hoặc toàn bộ công việc. Khi đó benchmark đo một chương trình đã bị tối ưu khác với ý định của người viết.

Một kết quả được trả về và sử dụng đúng cách, hoặc JMH `Blackhole`, giúp làm cho kết quả trở nên observable đối với harness. Tuy nhiên, không nên thêm side effect nặng vào mỗi iteration vì chính side effect đó lại thay đổi workload.

### 4.4 Constant folding và dữ liệu cố định

Nếu benchmark luôn truyền một hằng số, compiler có thể tính trước kết quả hoặc tối ưu nhánh dựa trên dữ liệu đó. Ví dụ:

```java
int result = multiply(7, 9);
```

Nếu toàn bộ input được biết tại compile time, phép tính có thể được constant-fold. Dùng state/input thay đổi theo cách đại diện, nhưng không tạo random number hoặc đọc file trong mỗi iteration nếu những việc đó không thuộc câu hỏi benchmark.

### 4.5 Inlining, escape analysis và các tối ưu khác

JIT có thể:

- Inline method nhỏ vào caller.
- Loại bỏ allocation thông qua escape analysis/scalar replacement.
- Hoist loop invariant ra khỏi loop.
- Unroll loop hoặc vectorize phép tính.
- Loại bỏ branch hoặc code path không thể xảy ra theo profile.
- Eliminate lock trong một số trường hợp.

Một benchmark viết vòng lặp lớn quanh method có thể làm JIT tối ưu toàn bộ vòng lặp theo cách không xảy ra khi method được gọi từ application code. Ngược lại, benchmark gọi method qua interface đơn hình có thể tạo call-site khác production đa hình.

### 4.6 Deoptimization và profile contamination

Nếu một giả định speculative bị phá vỡ, JVM có thể deoptimize và quay lại đường thực thi ít tối ưu hơn trước khi biên dịch lại. Benchmark có thể có outlier hoặc thay đổi rõ rệt khi input/type profile thay đổi.

Chạy nhiều implementation trong cùng JVM có thể khiến profile, class loading, code cache và GC state ảnh hưởng lẫn nhau. JMH dùng fork process riêng để giảm contamination giữa các benchmark.

## 5. Garbage collection và allocation

### 5.1 GC có thể lọt vào khoảng đo

Nếu đoạn code cấp phát object, GC có thể xảy ra trong lúc đo. Elapsed time khi đó bao gồm cả thời gian ứng dụng bị dừng hoặc thời gian chờ allocation/GC work. Một lần chạy có GC và một lần không có GC có thể cho kết quả rất khác.

Ví dụ:

```java
long start = System.nanoTime();
for (int i = 0; i < 100_000; i++) {
    byte[] bytes = new byte[1024];
}
long elapsed = System.nanoTime() - start;
```

Nếu object không escape và không được dùng, JIT có thể loại bỏ allocation. Nếu allocation thực sự xảy ra, GC behavior lại phụ thuộc heap state và lịch sử chạy trước đó.

### 5.2 Không xóa GC khỏi benchmark nếu production có GC

Gọi `System.gc()` trước mỗi lượt hoặc tăng heap thật lớn để tránh GC có thể làm benchmark không còn đại diện cho production. Nếu production workload tạo allocation và chịu GC, benchmark cần đo allocation rate, bytes/op và GC cost như một phần của hệ thống.

Nếu câu hỏi chỉ là chi phí CPU của một phép tính thuần, có thể thiết kế benchmark tránh allocation ngoài ý muốn. Nhưng phải nêu rõ đó là microbenchmark computation, không phải đo request path thực tế.

### 5.3 Heap state và thứ tự chạy

Benchmark A chạy trước có thể để lại heap occupancy, object graph hoặc compiled code ảnh hưởng benchmark B. Chạy lại theo thứ tự đảo hoặc dùng fork riêng giúp phát hiện thứ tự phụ thuộc. JMH forks giúp cách ly process; warmup và measurement iteration giúp ổn định state trong mỗi fork.

## 6. Nhiễu từ hệ điều hành và phần cứng

### 6.1 OS scheduling và context switch

Thread đo có thể bị scheduler tạm dừng vì thread khác, interrupt hoặc hoạt động kernel. `nanoTime()` vẫn tính khoảng thời gian này. Trên máy dùng chung, một process khác có thể chiếm CPU đúng lúc benchmark chạy.

### 6.2 CPU frequency và thermal behavior

CPU hiện đại điều chỉnh tần số theo tải, nhiệt độ, power budget và chính sách hệ thống. Một benchmark chạy lúc CPU turbo có thể nhanh hơn lần chạy sau khi CPU nóng hoặc bị giới hạn công suất.

Không nên suy luận hiệu năng cố định từ một lần đo ngắn. Cần theo dõi CPU frequency, nhiệt độ/throttling nếu nền tảng cung cấp và giữ môi trường benchmark ổn định.

### 6.3 Cache, TLB, NUMA và memory locality

Lượt chạy đầu có thể cold-cache; lượt sau có thể hưởng dữ liệu nằm trong L1/L2/L3. Memory allocation và thread migration cũng ảnh hưởng NUMA locality, TLB và cache coherence.

Nếu production xử lý dataset lớn hơn cache, benchmark một mảng nhỏ vừa cache sẽ tạo kết quả lạc quan. Chọn kích thước dữ liệu, locality và concurrency phù hợp câu hỏi cần trả lời.

### 6.4 Container CPU throttling

Trong container, CPU quota có thể làm thread bị throttled dù host còn CPU ở nơi khác. `nanoTime()` ghi nhận thời gian chờ do throttling như elapsed time bình thường. Một phép đo trên laptop không quota và một phép đo trong container có quota không thể so sánh trực tiếp nếu không tính khác biệt môi trường.

Khi benchmark trong container, ghi lại CPU quota, cpuset, memory limit, throttling counters và số process cạnh tranh cùng cgroup.

### 6.5 Virtualization và shared host

VM/cloud host có thể chia sẻ CPU, memory bandwidth và storage với workload khác. Hypervisor scheduling hoặc noisy neighbor làm thời gian chạy dao động. Cố định JDK và code không loại bỏ được biến động ở lớp hạ tầng.

## 7. Concurrency và lock contention

### 7.1 Một thread không đại diện cho nhiều thread

Đo method trong một thread không cho biết throughput khi 16 hoặc 64 thread cùng gọi. Khi concurrency tăng, cache coherence, lock contention, false sharing, queueing và CPU saturation có thể chi phối chi phí.

### 7.2 Không đo từng call nếu mục tiêu là throughput

Gọi `nanoTime()` trước/sau mỗi operation trong một workload concurrency cao làm tăng overhead và có thể tạo thêm contention trên timer hoặc dữ liệu ghi kết quả. Với throughput, thường đo số operation hoàn thành trong một khoảng đủ dài và dùng benchmark harness hỗ trợ nhiều thread.

### 7.3 Lock contention và thời gian chờ

Elapsed time của một thread có thể bao gồm thời gian chờ monitor/lock. Nếu muốn biết method chậm vì CPU hay lock, kết hợp JFR monitor contention events, thread dump và CPU profile. `nanoTime()` một mình không phân loại nguyên nhân.

### 7.4 False sharing và benchmark state

Hai thread cập nhật các biến độc lập nhưng nằm trên cùng cache line có thể làm cache line ping-pong giữa core. Benchmark state không được thiết kế phù hợp có thể đo false sharing thay vì thuật toán mong muốn. JMH cung cấp các annotation như `@State` và `@Group` để tổ chức state/thread; `@Contended` có điều kiện sử dụng và phụ thuộc JDK.

## 8. Sai lệch do cách viết phép đo

### 8.1 Đo một lần

Một sample đơn có thể rơi vào lúc thread bị deschedule, GC chạy hoặc CPU frequency thay đổi. Không dùng một lần chạy làm kết luận.

### 8.2 Tự tạo vòng lặp lớn

Vòng lặp lớn có thể làm compiler unroll/vectorize, hoist invariant hoặc tối ưu method theo một call-site không đại diện. Nếu chia tổng elapsed cho iteration count, overhead của loop và harness cũng bị chia vào kết quả.

### 8.3 Ghi kết quả bên trong vòng đo

`System.out.println`, logging, file I/O hoặc cập nhật một counter dùng chung trong vùng đo có thể tốn nhiều hơn operation cần đo. Hãy lưu kết quả vào local state và in/ghi sau khi phép đo hoàn tất.

### 8.4 Tạo input trong vùng đo

Nếu mục tiêu là đo thuật toán nhưng mỗi iteration lại tạo input, random number, parse string hoặc đọc file, kết quả là tổng của tất cả các công việc đó. Chỉ đưa setup vào measurement nếu setup thuộc workload thật.

### 8.5 Thay đổi thứ tự A/B

Luôn chạy A rồi B có thể khiến B hưởng warm cache hoặc chịu nhiệt/CPU state khác A. Chạy nhiều fork, đổi thứ tự hoặc xen kẽ A/B giúp nhận biết order effect. Khi thay đổi code production, cần đo trong cùng điều kiện và traffic profile.

## 9. Thống kê: một con số trung bình không đủ

### 9.1 Phân phối thời gian

Latency thường có phân phối lệch phải: phần lớn request nhanh, một số ít request chậm do GC, queue, lock, I/O hoặc scheduler. Mean có thể che khuất tail.

Nên xem ít nhất:

- Sample count và thời lượng đo.
- Median (p50).
- p90/p95/p99 hoặc p99.9 nếu đủ mẫu.
- Minimum/maximum như thông tin phụ, không phải kết luận chính.
- Mean và standard deviation khi phân phối phù hợp.
- Confidence interval hoặc mức biến thiên giữa các fork/run.

### 9.2 Outlier

Không tự động loại mọi outlier. Một outlier có thể là nhiễu môi trường, nhưng cũng có thể phản ánh GC pause hoặc tail latency thật của production. Hãy tìm nguyên nhân và nêu rõ quy tắc lọc nếu loại sample.

### 9.3 So sánh có ý nghĩa

Nếu implementation A có median 100 ns và B có 98 ns nhưng độ dao động giữa các fork là 10 ns, chưa đủ bằng chứng B nhanh hơn. Chênh lệch cần lớn hơn mức nhiễu và lặp lại được trong nhiều run.

Đừng báo phần trăm cải thiện với nhiều chữ số thập phân khi measurement uncertainty lớn hơn chênh lệch quan sát.

### 9.4 Coordinated omission trong load test

Một load generator chỉ gửi request tiếp theo sau khi request trước hoàn tất có thể ngừng tạo tải trong lúc hệ thống bị chậm. Histogram khi đó bỏ qua một phần thời gian mà request đáng lẽ đã được gửi; hiện tượng này gọi là coordinated omission.

Đây là vấn đề của cách tạo tải/đo latency ở cấp hệ thống, không phải lỗi riêng của `nanoTime()`. Dùng load generator có lịch phát request phù hợp với mô hình tải và công cụ đo có xử lý coordinated omission khi cần.

## 10. Mẫu đo thủ công phù hợp cho elapsed time

### 10.1 Đo một thao tác đủ dài hoặc một nhóm thao tác

```java
import java.util.concurrent.TimeUnit;

public final class ElapsedTimeExample {
    public static void main(String[] args) {
        long start = System.nanoTime();
        long result = performUsefulWork();
        long elapsed = System.nanoTime() - start;

        System.out.printf(
                "result=%d elapsed=%d ms%n",
                result,
                TimeUnit.NANOSECONDS.toMillis(elapsed));
    }

    private static long performUsefulWork() {
        long value = 0;
        for (int i = 1; i <= 1_000_000; i++) {
            value += (long) i * 31;
        }
        return value;
    }
}
```

Mẫu này hữu ích để đo thời lượng một tác vụ ở cấp coarse-grained hoặc ghi thời gian của một giai đoạn. Nó chưa phải microbenchmark đáng tin cậy: JIT warmup, process startup, CPU state và GC vẫn có thể làm thay đổi kết quả.

### 10.2 Dùng nhiều lượt và ghi riêng từng sample

```java
long[] samples = new long[20];
long checksum = 0;

for (int i = 0; i < samples.length; i++) {
    long start = System.nanoTime();
    long result = performUsefulWork();
    samples[i] = System.nanoTime() - start;
    checksum += result;
}

// Ghi kết quả sau vòng đo, không ghi log trong vùng đo.
System.out.println(checksum);
```

Đây vẫn là phép đo đơn giản. Cần warmup riêng, tránh log trong vùng đo, dùng input đại diện và hiểu rằng các sample trong cùng một process không độc lập hoàn toàn vì chúng chia sẻ JIT profile, heap, cache và môi trường.

### 10.3 Không tính deadline bằng wall clock

```java
import java.util.concurrent.TimeUnit;

long startedAt = System.nanoTime();
long timeout = TimeUnit.MILLISECONDS.toNanos(500);

while (!isReady()) {
    if (System.nanoTime() - startedAt >= timeout) {
        return false;
    }
    Thread.onSpinWait(); // Chỉ phù hợp với một số vòng polling ngắn.
}
return true;
```

Ví dụ minh họa phép đo timeout bằng monotonic clock. `Thread.onSpinWait()` không phải cách chờ mặc định cho mọi tình huống; vòng spin có thể tiêu thụ CPU và gây contention. Với chờ dài, nên dùng blocking/synchronization primitive thích hợp.

## 11. Khi nào dùng JMH?

### 11.1 JMH là gì?

Java Microbenchmark Harness (JMH) là framework dành cho microbenchmark JVM. Nó quản lý warmup, measurement iterations, forks, thread count, result consumption và nhiều chi tiết harness mà phép đo thủ công thường bỏ sót.

JMH không biến mọi benchmark thành mô hình production hoàn hảo. Người viết vẫn phải chọn state, input, benchmark scope và workload đúng câu hỏi. Nhưng với câu hỏi chi phí của một method/operation Java, JMH thường đáng tin cậy hơn việc tự bọc `nanoTime()` quanh một vòng lặp.

### 11.2 Ví dụ JMH tối thiểu

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class ArithmeticBenchmark {
    private long input = 123_456L;

    @Benchmark
    public long multiplyAndAdd() {
        return input * 31 + 7;
    }
}
```

JMH nhận giá trị trả về của benchmark method để tiêu thụ kết quả, giúp giảm nguy cơ dead-code elimination. Với benchmark phức tạp, có thể dùng `Blackhole` để tiêu thụ nhiều kết quả mà không tạo side effect không cần thiết.

### 11.3 Warmup, measurement và fork

Ví dụ chạy JMH:

```bash
java -jar target/benchmarks.jar ArithmeticBenchmark \
  -wi 5 -i 8 -f 3 -t 1
```

- `-wi 5`: 5 warmup iterations.
- `-i 8`: 8 measurement iterations.
- `-f 3`: 3 forked JVM processes.
- `-t 1`: một benchmark thread.

Các con số chỉ là ví dụ. Cần điều chỉnh iteration duration/count và fork theo độ ổn định, thời gian chạy và workload. Fork process mới giúp tách JIT profile, heap và runtime state giữa các lần benchmark.

### 11.4 Chọn benchmark mode

| Mode | Ý nghĩa |
|---|---|
| `AverageTime` | Thời gian trung bình cho một operation trong điều kiện benchmark. |
| `Throughput` | Số operation trên một đơn vị thời gian. |
| `SampleTime` | Lấy mẫu thời gian operation để xem phân phối. |
| `SingleShotTime` | Đo một lần thực thi theo iteration; hữu ích cho một số bài toán cold/startup nhưng cần thiết kế cẩn thận. |

Chọn mode theo câu hỏi. Average time không thay thế tail latency end-to-end; throughput của microbenchmark không đại diện throughput của service có network/database.

### 11.5 State scope và concurrency

- `Scope.Thread`: mỗi benchmark thread có state riêng.
- `Scope.Benchmark`: các thread chia sẻ một state.
- `Scope.Group`: state được chia sẻ trong nhóm benchmark thread.

State scope ảnh hưởng contention và cache behavior. Nếu mục tiêu là đo cấu trúc dữ liệu concurrent, cần thiết kế số thread và shared state giống câu hỏi thực tế. Nếu state vô tình dùng chung, benchmark có thể đo lock contention không chủ đích.

### 11.6 Blackhole và tránh benchmark bị tối ưu mất

Khi benchmark nhiều kết quả hoặc một operation không có return value hữu ích:

```java
@Benchmark
public void consumeResult(org.openjdk.jmh.infra.Blackhole blackhole) {
    blackhole.consume(computeValue());
}
```

`Blackhole` giúp kết quả trở nên observable đối với harness. Không dùng `System.out.println()` để giữ kết quả trong benchmark vì I/O sẽ áp đảo operation.

## 12. JMH không thay thế load test và production profiling

### 12.1 Microbenchmark trả lời câu hỏi hẹp

JMH phù hợp để so sánh một thuật toán, collection, parser, phép tính hoặc đoạn code trong JVM. Nó không tự mô phỏng network, database, queue, load balancing, retry, TLS hay resource limit của production.

### 12.2 Load test trả lời câu hỏi hệ thống

Khi cần latency và throughput end-to-end, dùng load test với:

- Request mix và payload đại diện.
- Concurrency/rate được xác định rõ.
- Warmup và steady-state duration.
- Phân phối latency p50/p95/p99/p99.9.
- Error rate, timeout, queue depth và downstream saturation.
- Cách phát tải tránh coordinated omission.

### 12.3 JFR và profiler trả lời câu hỏi nguyên nhân

Khi biết một operation chậm nhưng chưa rõ vì sao, dùng JFR/CPU profiler/async-profiler hoặc công cụ phù hợp để xác định CPU hot spots, allocation, GC, lock contention, thread state và I/O. Timer cho biết “bao lâu”; profiler giúp tìm “thời gian đi đâu”.

## 13. Quy trình thiết kế một phép đo đáng tin cậy

1. Viết rõ giả thuyết và đại lượng cần đo: elapsed time, CPU time, throughput hay end-to-end latency.
2. Chọn phạm vi code và xác định setup nào thuộc workload, setup nào phải nằm ngoài vùng đo.
3. Dùng input/dataset đại diện; tránh hằng số khiến JIT constant-fold hoặc profile quá đơn hình.
4. Bảo đảm kết quả có thể quan sát; tránh dead-code elimination và tránh side effect đo lường áp đảo operation.
5. Warmup đủ để đạt trạng thái JIT/runtime phù hợp; dùng fork riêng khi so sánh implementation.
6. Chạy đủ sample/fork; lưu raw data và báo phân phối thay vì chỉ một mean.
7. Ghi lại JDK vendor/version, JVM flags, OS, CPU, memory, container quota và benchmark version.
8. Theo dõi GC, allocation, safepoint, CPU frequency/throttling và background load.
9. Chạy A/B trong điều kiện tương đương, đổi thứ tự nếu cần để phát hiện order effect.
10. Dùng JMH cho microbenchmark, load test cho hệ thống và JFR/profiler để tìm nguyên nhân.
11. Lặp lại phép đo và kiểm tra mức biến thiên; không báo cải thiện nhỏ hơn noise như một kết luận chắc chắn.
12. Lưu benchmark code, raw output và môi trường để có thể tái lập sau khi đổi JDK hoặc phần cứng.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| `nanoTime()` có độ chính xác đúng một nanosecond. | Đơn vị là nanosecond; resolution/accuracy phụ thuộc nền tảng. |
| Giá trị `nanoTime()` là timestamp từ epoch. | Origin tùy ý; chỉ dùng hiệu giữa hai lần đọc. |
| `nanoTime()` đo CPU time của method. | Nó đo elapsed time, bao gồm thời gian bị deschedule hoặc chờ. |
| Đo một lần là đủ. | Một sample có thể bị ảnh hưởng bởi JIT, GC, scheduler và CPU state. |
| Warmup vài lần luôn đủ. | Warmup phải đưa code/profile đến trạng thái đại diện; dùng JMH warmup/forks. |
| Kết quả không dùng vẫn được benchmark đúng. | JIT có thể loại bỏ computation không observable. |
| Trừ timer overhead cố định sẽ cho số chính xác. | Timer cost và runtime noise không cố định; phép trừ có thể tăng sai số. |
| Chia elapsed của loop cho số iteration cho ra chi phí method. | Loop, JIT optimization, setup và harness có thể làm thay đổi phép đo. |
| Không có GC trong benchmark là tốt hơn. | Nếu production có allocation/GC, bỏ GC làm benchmark kém đại diện. |
| Mean là đủ để mô tả latency. | Phân phối và tail percentiles có thể quan trọng hơn mean. |
| JMH thay thế load test. | JMH đo microbenchmark; load test đo hành vi hệ thống end-to-end. |
| Không thấy GC pause nghĩa là code nhanh. | CPU contention, lock, I/O, scheduler và downstream vẫn có thể chi phối latency. |

## 15. Checklist trước khi tin một con số nanoTime

| Câu hỏi | Nếu chưa rõ |
|---|---|
| Đang đo elapsed time hay CPU time? | Chọn lại metric và công cụ. |
| Khoảng đo đủ dài so với timer resolution/overhead? | Đo batch hoặc dùng JMH. |
| Code đã warmup và JIT ổn định chưa? | Tách warmup/measurement, dùng fork. |
| Kết quả có được tiêu thụ không? | Tránh dead-code elimination bằng return/Blackhole. |
| Input có đại diện không? | Tránh constant folding và profile sai. |
| Có GC/safepoint/lock contention không? | Thu GC log, JFR và thread data. |
| CPU/container có bị throttling hoặc noisy neighbor? | Ghi quota, cpuset, CPU load và môi trường. |
| Có đủ sample và nhiều lần chạy? | Báo distribution và variation. |
| Kết quả có thể tái lập? | Lưu JDK, flags, code, raw data và môi trường. |
| Câu hỏi là microbenchmark hay service latency? | Chọn JMH hoặc load test đúng phạm vi. |

## 16. Những điểm cần ghi nhớ

- `System.nanoTime()` dùng để đo elapsed time bằng đồng hồ đơn điệu; origin tùy ý và không phải timestamp lịch.
- Đơn vị nanosecond không bảo đảm timer resolution hoặc accuracy đúng một nanosecond.
- Dùng phép trừ `System.nanoTime() - start` để đo elapsed/timeout; tránh so sánh trực tiếp hai mốc tuyệt đối.
- Elapsed time bao gồm thời gian thread bị scheduler trì hoãn, chờ lock, safepoint hoặc GC; nó không phải CPU time.
- Timer calls có chi phí; đo đoạn quá ngắn khiến overhead và clock resolution chi phối kết quả.
- JIT warmup, tiered compilation, OSR, inlining, constant folding, dead-code elimination, escape analysis và deoptimization làm kết quả thay đổi.
- GC, allocation, heap state, cache, CPU frequency, thermal behavior, cgroup throttling và background load tạo nhiễu.
- Một lần đo hoặc một mean duy nhất không đủ; cần nhiều sample/fork và xem phân phối, tail, variation.
- JMH quản lý warmup, measurement, fork, state và result consumption cho microbenchmark; người viết vẫn phải chọn workload đúng.
- Load test đo latency/throughput end-to-end; JFR/profiler giúp tìm nguyên nhân chi phí.
- Không loại GC hoặc thêm side effect đo lường nếu điều đó làm benchmark khác workload production.
- Ghi lại JDK, flags, phần cứng, container limits, input và raw results để phép đo có thể tái lập.

Khi thấy một con số từ `nanoTime()`, hãy hỏi nó đo khoảng nào, trong trạng thái JIT nào, trên môi trường nào và bao gồm những khoảng chờ nào. Dùng phép đo thủ công cho elapsed time của tác vụ đủ dài và timeout; dùng JMH cho microbenchmark; dùng load test cùng JFR/profiler cho hành vi production. Sự phân biệt này giúp tránh biến một con số nanosecond đẹp mắt thành kết luận hiệu năng sai.
