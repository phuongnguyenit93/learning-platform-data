# JMH: khởi động, làm nóng, nhiều lượt đo và nhiều tiến trình

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **thời gian khởi động JVM**, **làm nóng (warmup)**, **đo trạng thái đã ổn định tương đối (steady-state)** và **đo đầu-cuối của ứng dụng**.
- Giải thích vai trò của **interpreter, tiered compilation, JIT, class loading, garbage collector (GC)** và hệ thống cache đối với kết quả benchmark Java.
- Đọc và cấu hình **JMH (Java Microbenchmark Harness)** bằng các thành phần **@Benchmark, @Warmup, @Measurement, @Fork, @State, @Setup** và các chế độ đo.
- Hiểu vì sao **nhiều measurement iterations** không đồng nghĩa **nhiều tiến trình JVM độc lập**, và vì sao fork khác với thread.
- Viết một benchmark **Java 17** so sánh cách duyệt dữ liệu primitive, bản ghi theo hàng và wrapper, có kiểm tra kết quả, dữ liệu đầu vào và đơn vị đo nhất quán.
- Phát hiện những phép đo dễ sai vì **dead-code elimination, constant folding, compiler optimization, quá ít warmup, allocation ở sai pha, GC, cache, CPU scaling hoặc I/O**.
- Diễn giải **Score, Error, Units, forks, threads, số lần đo** và sự khác biệt giữa throughput với thời gian mỗi operation.
- Lập phép thử công bằng cho các quyết định trong **DATA_ORIENTED_PROGRAMMING** như AoS/SoA, batching, tính cục bộ, ECS và SIMD, đồng thời biết lúc nào phải đo toàn hệ thống thay vì chỉ microbenchmark.

Bài thuộc chương **Đo hiệu năng** của module **DATA_ORIENTED_PROGRAMMING**. Module tập trung vào dữ liệu và hợp đồng xử lý: giảm trạng thái biến đổi khó kiểm soát, tách tính toán khỏi mô hình, đồng thời cân nhắc layout bộ nhớ, cache locality, ECS, batch và SIMD. JMH giúp kiểm tra một số giả thuyết về đường xử lý Java/JVM, nhưng **benchmark đúng không đồng nghĩa cứ chọn đoạn code có số nanosecond thấp nhất**. Kết quả chỉ hữu ích khi phương án giữ nguyên ngữ nghĩa, điều kiện đo phù hợp và kết luận không vượt quá phạm vi thí nghiệm.

## 1. Bài toán: một vòng lặp nhanh trên máy phát triển, chậm trên production

Một nhóm viết hai phương án tính tổng tiến độ học viên:

~~~java
long sumPrimitive(int[] progress) {
    long sum = 0L;
    for (int value : progress) {
        sum += value;
    }
    return sum;
}
~~~

~~~java
long sumWrapped(java.util.List<Integer> progress) {
    long sum = 0L;
    for (Integer value : progress) {
        sum += value;
    }
    return sum;
}
~~~

Một lập trình viên chạy mỗi hàm một lần bằng **System.nanoTime()**, thấy phương án thứ hai nhanh hơn và kết luận **List<Integer> hiệu quả hơn int[]**.

Kết luận ấy có thể sai vì:

- Hàm được chạy trước có thể chịu chi phí nạp class, biên dịch hoặc khởi tạo.
- Phương án được chạy sau có thể hưởng lợi từ JIT đã tối ưu một số code.
- Một mẫu quá nhỏ nằm gọn trong cache, không đại diện workload thực.
- JVM có thể loại bỏ một số phép tính nếu kết quả không được dùng.
- Garbage collection, OS scheduler hoặc thread khác có thể làm chậm một phép đo.
- Hai bộ dữ liệu có thể không tương đương về giá trị, số phần tử hoặc cách được tạo.
- Tính tổng trong RAM chưa phản ánh chi phí **đọc database, parse, nạp SoA, ghi kết quả** của hệ thống.

**JMH** được thiết kế để giảm nhiều sai lầm phổ biến của microbenchmark trên JVM. Nó cung cấp vòng warmup, vòng measurement, nhiều fork, nhiều chế độ đo, khả năng thu thập kết quả và cơ chế hạn chế tối ưu hóa làm mất việc cần đo.

Tuy nhiên, JMH không thể tự sửa một giả thuyết sai hoặc một mô hình dữ liệu không tương đương. Người thiết kế benchmark vẫn phải xác định đúng operation và điều kiện thử.

## 2. Microbenchmark, benchmark thành phần và phép đo đầu-cuối

Không phải mọi phép đo có tên benchmark đều trả lời cùng một câu hỏi.

| Cấp độ | Câu hỏi điển hình | Ví dụ | Hạn chế |
|---|---|---|---|
| **Microbenchmark** | Một hàm/operation có chi phí thế nào? | Duyệt **int[]** so với **List<Integer>** | Không phản ánh toàn bộ pipeline |
| **Benchmark thành phần** | Một thành phần xử lý một batch với dữ liệu đầu vào thực mất bao lâu? | Decode 65.536 row rồi tổng hợp | Có thể bỏ qua DB/network |
| **Benchmark đầu-cuối** | Một request/job hoàn thành mất bao lâu trong hệ thống? | Đọc SQL → convert → xử lý → ghi | Nhiều nguồn nhiễu hơn |
| **Load test** | Hệ thống ứng xử ra sao với nhiều request/luồng đồng thời? | p95 latency tại 2.000 request/s | Không cô lập một phép toán nhỏ |
| **Startup benchmark** | Từ khởi chạy tiến trình đến lúc sẵn sàng bao lâu? | JVM startup → ứng dụng ready | Không tương đương warm steady-state |

Microbenchmark có thể chứng minh **một kernel đã được nạp dữ liệu sẵn vào RAM** hoạt động khác nhau trên hai layout. Nó không đủ để nói toàn bộ ứng dụng xử lý truy vấn nhanh hơn nếu mỗi lần còn phải chuyển dữ liệu từ entity ORM sang mảng.

Trong DOP, thường nên tách:

~~~text
Nguồn dữ liệu
    |
    v
Load / deserialize / validate
    |
    v
Build data layout (AoS hoặc SoA)
    |
    v
Hot kernel [JMH có thể đo riêng]
    |
    v
Publish / serialize / write
~~~

Sau khi đo riêng từng bước, cần đo **tổng đường đi thực tế** để biết tối ưu có đáng giữ.

## 3. Vì sao JVM không có cùng hiệu năng ở mọi thời điểm?

Java source được biên dịch thành bytecode; ở runtime, JVM có nhiều cơ chế quyết định cách thực thi. Một phương thức vừa được gọi lần đầu có thể khác rất nhiều với phương thức đã được thực thi hàng triệu lần.

### 3.1. Khởi động (startup)

Khi chạy một tiến trình Java mới, JVM và ứng dụng có thể cần:

- Khởi tạo runtime và nạp các class.
- Liên kết/khởi tạo class và static data khi cần.
- Khởi tạo thư viện, logger, dependency injection hoặc connection pool.
- Cấp phát các object đầu tiên, tạo thread và cấu hình GC.
- Thực thi bytecode trước khi có tối ưu theo profile.

Các chi phí ấy có thể rất quan trọng với **CLI chạy một lần**, **serverless function**, **ứng dụng khởi động nhiều lần** hoặc yêu cầu **cold-start latency**.

Nhưng nếu mục tiêu là đo throughput của một service chạy liên tục, trộn startup vào một phép đo hot kernel có thể làm sai câu trả lời.

### 3.2. Interpreter và JIT

Một JVM phổ biến như HotSpot có thể bắt đầu thực thi bytecode và thu thập profile, sau đó dùng **Just-In-Time compilation (JIT)** để tạo mã máy tối ưu hơn ở những phương thức được gọi đủ nhiều.

Một số tối ưu có thể gồm:

- **Inlining:** ghép lời gọi phương thức vào caller khi phù hợp.
- **Loop optimizations:** loại bỏ tính toán lặp lại hoặc tối ưu truy cập.
- **Escape analysis / scalar replacement:** giảm một số cấp phát object không thoát khỏi phạm vi.
- **Bounds-check elimination:** bỏ những kiểm tra mảng được chứng minh không cần lặp.
- **Auto-vectorization:** dùng thao tác vector/SIMD ở một số vòng lặp phù hợp.
- **Deoptimization:** quay lại đường thực thi khác khi giả định tối ưu không còn đúng.

Không có bảo đảm rằng mọi JVM, mọi JDK hoặc mọi bộ dữ liệu đều áp dụng đủ những tối ưu này.

### 3.3. Tiered compilation

Một số JVM, gồm các cấu hình HotSpot thông dụng, sử dụng nhiều tầng thực thi/biên dịch. Phương thức có thể được biên dịch lại khi runtime có thêm thông tin profile.

Điều đó khiến thời gian:

~~~text
Lần gọi 1
    khác
Lần gọi 1.000
    có thể khác
Lần gọi 1.000.000
~~~

Không nên rút ra kết luận từ một vòng chạy đơn lẻ vừa sau khi JVM khởi động.

### 3.4. GC và hệ thống bộ nhớ

Trong thời gian đo:

- GC có thể chạy và làm gián đoạn hoặc thay đổi tài nguyên CPU.
- Allocation/heap layout có thể đổi giữa các iteration.
- CPU cache và TLB có thể còn dữ liệu của vòng trước.
- OS có thể chuyển thread giữa các core.
- CPU frequency/thermal state có thể thay đổi.

Không phải tất cả tác động này đều được JMH loại bỏ. JMH tạo quy trình đo có kỷ luật hơn, còn việc ổn định môi trường và diễn giải nhiễu vẫn là trách nhiệm người đo.

## 4. JMH đo những đơn vị gì?

Để hiểu cấu hình JMH, cần phân biệt các mức:

~~~text
Benchmark suite
    |
    +--> Benchmark method A, parameter set X
    |      |
    |      +--> Fork 1: JVM process mới
    |      |      +--> Trial setup
    |      |      +--> Warmup iteration 1 ... W
    |      |      +--> Measurement iteration 1 ... M
    |      |      +--> Trial teardown
    |      |
    |      +--> Fork 2: JVM process mới
    |      |      +--> Warmup + Measurement ...
    |      |
    |      +--> Fork 3: JVM process mới
    |
    +--> Benchmark method B, parameter set X
    +--> Benchmark method A, parameter set Y
~~~

Đây là sơ đồ khái niệm. Chi tiết scheduling, setup/teardown và warmup mode có thể thay đổi theo runner/annotation/configuration.

### 4.1. Benchmark method

Phương thức có annotation **@Benchmark** định nghĩa một operation được JMH gọi lặp lại để đo.

~~~java
@Benchmark
public long sumArray() {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
~~~

Nếu method tính tổng **cả một mảng**, một **operation** của benchmark mặc định là **một lần gọi phương thức**, không phải một phần tử của mảng.

Vì thế **ns/op** với phương thức trên thường nên hiểu là nanosecond trên **một lần quét mảng**, không tự suy ra nanosecond trên một phần tử.

### 4.2. Trial

Trial trong JMH là một phiên chạy benchmark với bộ tham số và cấu hình cụ thể theo runner. **@Setup(Level.Trial)** thường xây dữ liệu dùng trong cả phiên đó.

Một trial có thể bao gồm nhiều warmup/measurement iterations. Không nên gọi mọi operation là một trial.

### 4.3. Iteration

JMH thường chạy benchmark method rất nhiều lần **trong một iteration theo thời lượng cấu hình**, rồi tổng hợp kết quả cho iteration ấy.

Nếu cấu hình:

~~~text
@Measurement(iterations = 5, time = 1s)
~~~

thì có **năm khoảng đo**, mỗi khoảng được yêu cầu kéo dài khoảng một giây; **không phải chỉ gọi method đúng năm lần**.

### 4.4. Invocation và operation

**Invocation** là một lần JMH gọi benchmark method. Method ấy có thể xử lý nhiều phần tử, nhiều record hoặc nhiều byte.

**Operation** là đơn vị mà JMH dùng để báo score; thông thường là một lần invocation, trừ khi benchmark có cấu hình rõ về số logical operations mỗi invocation.

Không báo kết quả **ns/element** từ một số **ns/op** khi chưa chia đúng kích thước dữ liệu và chưa định nghĩa đơn vị logic.

### 4.5. Thread

Một hoặc nhiều thread trong **cùng một JVM fork** có thể cùng chạy benchmark để kiểm tra hiệu năng đồng thời.

**@Threads(1)** là một hướng cấu hình benchmark đơn luồng. Nếu tăng threads, throughput và contention có thể đổi, nhưng **tăng threads không tạo thêm tiến trình JVM độc lập**.

## 5. Warmup: làm nóng trước khi đo

**Warmup** là những iteration chạy benchmark để runtime đạt trạng thái phù hợp hơn với mục tiêu đo. Kết quả của các warmup iterations **không được dùng làm score đo chính**.

Ví dụ:

~~~java
@Warmup(
    iterations = 5,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

Nghĩa là JMH yêu cầu năm warmup iterations, mỗi iteration có thời lượng khoảng một giây cho benchmark theo cấu hình.

### 5.1. Warmup giúp gì?

Warmup có thể tạo cơ hội:

- Nạp những class được benchmark dùng thường xuyên.
- JIT tối ưu các hot methods và call paths.
- Ổn định tương đối profile nhánh/truy cập của dữ liệu thử.
- Thiết lập cache và các state runtime phù hợp workload.
- Tránh trộn một phần chi phí startup vào phép đo steady-state.

### 5.2. Warmup không phải bảo đảm trạng thái ổn định

Năm iteration warmup **không tự chứng minh** JIT đã tối ưu xong hoặc hệ thống không còn nhiễu. Với workload phức tạp, benchmark có thể tiếp tục thay đổi sau nhiều vòng do compilation, GC, cache hoặc nhiệt độ CPU.

Nếu score có xu hướng giảm/tăng rõ rệt qua các measurement iterations, cần:

1. Xem lại độ dài warmup và measurement.
2. Xem hiệu ứng GC/allocation.
3. Kiểm tra data-state có bị thay đổi dần hay không.
4. Xem CPU throttling hoặc workload ngoài.
5. Lặp trên các fork độc lập.

Không chỉ tăng warmup vô hạn để ép kết quả theo mong muốn.

### 5.3. Warmup khác preload dữ liệu

Có thể cần đọc dữ liệu từ file/database trước khi đo kernel. Việc đó là **chuẩn bị input** và thường thuộc **@Setup(Level.Trial)** nếu mục tiêu đo chỉ là kernel.

Warmup sẽ **gọi benchmark kernel** nhiều lần trên dữ liệu đã chuẩn bị. Không dùng warmup để âm thầm thay thế một bước ETL mà pipeline thực tế vẫn phải trả chi phí.

### 5.4. Warmup làm thay đổi cache

Một vòng quét mảng lặp lại liên tục trong JMH có thể đo dữ liệu đã ở CPU cache nhiều lần, khác với ứng dụng thực quét những chunk mới từ file hoặc database.

Điều này đặc biệt quan trọng với DOP: **AoS/SoA có thể biểu hiện khác nhau khi working set nằm trong L1/L2/L3 hoặc vượt cache ra RAM**.

Thiết kế dữ liệu và chuỗi truy cập phải phản ánh trường hợp muốn kiểm tra. Không chỉ nhìn “warmup đủ năm vòng” rồi tự coi đã đại diện cho bộ nhớ thực tế.

## 6. Measurement: nhiều lượt đo để thấy phân bố và biến thiên

**Measurement iterations** là các khoảng thời gian JMH thu thập số liệu để tính score và độ biến thiên.

~~~java
@Measurement(
    iterations = 10,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

Ở ví dụ này, runner có mười measurement iterations trong mỗi fork theo cấu hình tương ứng.

### 6.1. Vì sao nhiều lượt?

Một lần đo rất ngắn có thể trùng:

- Một đợt GC.
- JIT compilation.
- Context switch.
- Page fault.
- Biến động CPU frequency.
- Một tiến trình nền dùng tài nguyên.

Nhiều lượt cung cấp góc nhìn về **mức độ ổn định của số đo** thay vì một số đơn lẻ.

### 6.2. Measurement dài hay ngắn?

Iteration quá ngắn có thể bị nhiễu đáng kể so với lượng công việc hữu ích. Iteration quá dài có thể làm thử nghiệm tốn tài nguyên và làm tăng ảnh hưởng nhiệt độ, GC hoặc trạng thái thay đổi dần.

Không có một cặp **iterations/time** tối ưu cho mọi bài. Có thể bắt đầu với vài lượt warmup, vài lượt measurement, thời lượng đủ lâu để operation chạy nhiều lần rồi quan sát độ ổn định. Các ví dụ dưới đây dùng giá trị minh họa cần điều chỉnh theo workload.

### 6.3. Iterations không độc lập tuyệt đối

Nhiều iterations trong **cùng một JVM** chia sẻ JIT profile, heap, code cache, cache dữ liệu và nhiều trạng thái runtime. Các số đo có thể tương quan.

**10 measurement iterations trong một fork không tương đương 10 tiến trình JVM độc lập.** Đây là lý do **forks** có vai trò riêng.

### 6.4. Không chọn iteration tốt nhất

Nếu các lượt có score:

~~~text
152, 147, 149, 210, 151 ns/op
~~~

đừng chỉ lấy **147 ns/op** rồi báo “hàm nhanh nhất 147 ns”. Một số 210 có thể là outlier do nhiễu hoặc biểu hiện của GC/độ trễ không ổn định. Cần xem toàn bộ phân bố, nguyên nhân và nhu cầu thực.

Không tự động xóa mọi kết quả chậm chỉ để có báo cáo đẹp.

### 6.5. Khi nào đo tail latency?

**Mode.AverageTime** ước lượng thời gian trung bình mỗi operation trong môi trường benchmark. Nếu mục tiêu là p99 latency, có thể xem chế độ sampling của JMH hoặc một load test ở mức ứng dụng.

Phân bố thời gian một method trong JMH **không tự tương đương p99 request ngoài production**, vì production còn queue, I/O, network, lock và các tầng khác.

## 7. Fork: mỗi lần đo trên một JVM mới

**@Fork(n)** yêu cầu JMH chạy benchmark trong **n tiến trình JVM riêng** theo phương thức chạy fork của harness.

~~~java
@Fork(3)
~~~

Mỗi fork có thể có:

- JVM startup riêng.
- JIT/compiler state riêng.
- Java heap và garbage collector riêng.
- Class loading và profile riêng.
- Các warmup/measurement iterations của benchmark trong fork ấy.

### 7.1. Vì sao cần nhiều fork?

Nếu chỉ dùng một JVM, kết quả có thể bị ảnh hưởng bởi một trạng thái runtime tình cờ:

- Một phương thức được JIT theo profile trước đó.
- Heap/GC state đặc biệt.
- Thứ tự benchmark trước làm nóng các shared code paths.
- Một sự kiện OS hoặc thermal tình cờ ở fork duy nhất.

Nhiều fork giúp quan sát **biến thiên giữa các JVM runs** và giảm phụ thuộc vào một trạng thái runtime cụ thể.

### 7.2. Fork không đồng nghĩa chạy cùng lúc

Fork là **đơn vị cô lập tiến trình**, không phải công tắc tăng số CPU worker hay cơ chế speedup song song. Các fork benchmark thường được harness thực thi theo lịch của nó; mục đích là **lặp thử trên những JVM riêng**.

Không được nói “@Fork(3) làm thuật toán chạy trên ba core để nhanh gấp ba”.

### 7.3. Fork khác threads

| Thông số | Điều khiển | Mục đích |
|---|---|---|
| **@Fork(3)** hoặc **-f 3** | Số tiến trình JVM fork | Lặp benchmark với runtime state riêng |
| **@Threads(4)** hoặc **-t 4** | Số worker threads trong benchmark | Đo throughput/contension khi nhiều luồng cùng thao tác |
| **@Warmup(iterations=...)** | Số lượt làm nóng | Chuẩn bị runtime trước đo |
| **@Measurement(iterations=...)** | Số lượt thu score | Thu các kết quả lặp lại |

Một fork có bốn threads vẫn chỉ là **một tiến trình JVM**.

### 7.4. Khi nào dùng -f 0?

JMH có thể cho chạy không fork trong một số tình huống, nhưng khi đó benchmark chia sẻ tiến trình với runner và mất nhiều lợi ích cô lập. Cách này có thể hữu ích để **debug nhanh**, nhưng không phải cấu hình đáng ưu tiên khi công bố kết luận hiệu năng.

### 7.5. Fork vẫn chia sẻ tài nguyên bên ngoài JVM

Các fork dùng chung CPU vật lý, bộ nhớ, OS page cache và có thể cùng một database/service ngoài. Vì thế nhiều fork không xóa được nhiễu môi trường hay side effect ở hệ thống ngoài JVM.

Nếu benchmark gửi bản ghi vào một database thật trong warmup, chạy nhiều fork có thể làm **dữ liệu nguồn thay đổi**, khiến các phép thử không còn tương đương. Phải reset hoặc dùng dữ liệu thử bất biến/idempotent theo từng fork.

## 8. Chế độ đo và đơn vị trong JMH

JMH hỗ trợ nhiều benchmark modes, thường gặp:

| Chế độ | Câu hỏi | Score thường hiểu là |
|---|---|---|
| **Mode.Throughput** | Một đơn vị thời gian thực hiện bao nhiêu operation? | ops/s hoặc ops theo đơn vị đã cấu hình |
| **Mode.AverageTime** | Trung bình một operation mất bao lâu? | ns/op, us/op, ms/op |
| **Mode.SampleTime** | Phân bố thời gian lấy mẫu của operation thế nào? | Các thống kê mẫu, percentiles |
| **Mode.SingleShotTime** | Thời gian một operation/lần gọi đơn lẻ? | Thời gian per invocation/operation theo thiết lập |
| **Mode.All** | Yêu cầu nhiều mode | Phát sinh thêm phép đo/chi phí |

### 8.1. AverageTime

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
~~~

Ví dụ report **150 ns/op** có thể hiểu một lần gọi phương thức benchmark được ước lượng mất 150 ns theo điều kiện thử. Nếu phương thức quét 1.024 phần tử, không được tự ghi **150 ns/element**.

### 8.2. Throughput

Ở **Mode.Throughput**, score cao hơn thường tốt hơn khi ngữ nghĩa và điều kiện tương đương:

~~~text
7.000.000 ops/s
~~~

Ở **Mode.AverageTime**, score thấp hơn thường tốt hơn.

Không so trực tiếp hai con số có đơn vị **ops/s** và **ns/op** mà không quy đổi đúng định nghĩa operation, số thread và môi trường đo.

### 8.3. Mode.SampleTime

Sampling có thể cung cấp percentiles. Nhưng:

- Cần đủ số mẫu để đọc p99/p99.9 có ý nghĩa.
- Sampling policy và hệ thống nhiễu ảnh hưởng kết quả.
- p99 của một primitive operation không tương đương p99 của API HTTP thực.

### 8.4. SingleShotTime không tự đo startup JVM

**Mode.SingleShotTime** có thể hữu ích với operation khó lặp lại hoặc phép xử lý lớn, nhưng JMH runner vẫn phải khởi động JVM/harness và có các pha setup. Nếu câu hỏi là **process launch → ready**, hãy đo thời gian đó bằng một harness khởi chạy tiến trình từ bên ngoài.

Đừng gọi SingleShotTime là “đo cold startup JVM” mà không thực sự bao gồm toàn bộ startup trong ranh giới đo.

### 8.5. Đơn vị phải khớp operation

Giả sử benchmark tính tổng N số trong một invocation, báo:

\[
T_{\mathrm{invocation}}=200\,000\ \text{ns},\qquad N=10\,000.
\]

Nếu muốn một chỉ số đã chuẩn hóa để so các kích thước mảng:

\[
T_{\mathrm{element}}=\frac{200\,000}{10\,000}=20\ \text{ns/element}.
\]

Đây là **giá trị quy đổi mô tả trung bình trên phần tử của cả vòng quét**, không có nghĩa mỗi truy cập thực tế đúng 20 ns hay đo riêng được một phép đọc CPU.

Với kích thước N khác, chi phí cố định và hiệu ứng cache thay đổi; hai chỉ số per-element không tự tách được hoàn toàn những chi phí ấy.

## 9. Hợp đồng đo: cái gì nằm trong operation và cái gì nằm ngoài?

Trước khi viết benchmark cần điền bảng:

| Phần việc | Có tính trong score không? | Ví dụ |
|---|---|---|
| Tạo dữ liệu nguồn | Không, nếu đo riêng hot kernel | Sinh 65.536 số trong **@Setup(Level.Trial)** |
| Chuyển List → SoA | Có hoặc không tùy giả thuyết | Nếu mỗi request phải chuyển, đo end-to-end |
| Quét/tổng hợp | Có | Vòng for trong **@Benchmark** |
| Ghi kết quả ra DB/file | Không với pure kernel; có với pipeline test | Sink, transaction và serialization |
| JMH warmup | Không tính vào measurement score | Các lượt làm nóng |
| JVM startup | Thường không tính vào steady-state score | Đo startup riêng nếu cần |
| GC xuất hiện trong measurement | Có thể ảnh hưởng score | Không thể giả định GC luôn vắng mặt |

### 9.1. Không trộn chi phí khi đặt câu hỏi về layout

Nếu muốn biết **duyệt int[] hay List<Integer> nhanh hơn khi dữ liệu đã nằm trong RAM**, tạo cả hai trong setup rồi benchmark phép quét.

Nếu muốn biết **tổng chi phí nạp một triệu row từ ORM rồi tính tổng**, phải đo cả nạp và chuyển đổi. Không dùng kết quả hot-kernel-only để thay cho câu hỏi ấy.

### 9.2. Kết quả phải có thể quan sát

JIT có thể loại bỏ một phép tính mà kết quả không ảnh hưởng điều gì có thể quan sát. JMH có cơ chế hỗ trợ tiêu thụ kết quả, nhưng code benchmark vẫn phải dùng đúng.

Một cách an toàn là **return kết quả** của method **@Benchmark**:

~~~java
@Benchmark
public long sum() {
    long result = 0L;
    for (int value : values) {
        result += value;
    }
    return result;
}
~~~

JMH sẽ tiêu thụ kết quả của benchmark theo harness, giúp giảm nguy cơ kết quả bị loại bỏ hoàn toàn.

### 9.3. Blackhole khi có nhiều kết quả

~~~java
@Benchmark
public void transform(Blackhole blackhole) {
    int a = computeA();
    int b = computeB();
    blackhole.consume(a);
    blackhole.consume(b);
}
~~~

**Blackhole** là công cụ của JMH để tiêu thụ giá trị khi cần, **không phải** cách làm chương trình miễn nhiễm hoàn toàn với mọi tối ưu sai mục đích. Không gọi Blackhole vô ích trong từng phần tử nếu chi phí consume làm thay đổi operation bạn muốn đo.

### 9.4. Đừng đưa in/log vào hot loop

~~~java
for (int value : values) {
    System.out.println(value);  // Đo I/O/console, không còn là kernel số.
}
~~~

Logging/println có chi phí và side effect lớn hơn phép cộng đơn giản. Nếu cần kiểm tra tính đúng, kiểm tra trong setup/test riêng; không in một dòng cho mỗi operation benchmark.

### 9.5. Dữ liệu đầu vào phải đại diện

Một vòng lặp chỉ cộng 0 có thể được tối ưu khác với dữ liệu thay đổi; một branch luôn true có thể khác branch true 50% theo phân phối thực.

Với DOP, đo các kích thước và phân phối mà hệ thống thực sự gặp: sparse/dense, số row, số component, kích thước record, độ chọn lọc, lượng data vượt cache.

## 10. Ví dụ Java 17: cùng dữ liệu, ba biểu diễn, một phép tính

Ta sẽ so sánh ba cách lưu **một dãy progress số nguyên**:

1. **SoA primitive:** một **int[]** liên tục.
2. **AoS/object records:** một **ProgressRecord[]** chứa tham chiếu tới các record có progress và courseId.
3. **Boxed list:** một **ArrayList<Integer>** chứa tham chiếu tới các Integer.

Tất cả dùng **cùng số phần tử, cùng dãy progress, cùng phép cộng long**. Dữ liệu được tạo **ngoài phần đo**; mục tiêu cụ thể là **thời gian quét**, không phải chi phí cấp phát lúc dựng cấu trúc.

### 10.1. Cấu trúc thư mục Maven

~~~text
jmh-training/
  pom.xml
  src/
    main/
      java/
        example/
          jmh/
            ProgressScanBenchmark.java
~~~

Đặt benchmark trong một **package có tên**, không dùng default package. Các project JMH thường dùng annotation processing để tạo metadata và harness cho benchmark.

### 10.2. Mã nguồn đầy đủ

Tệp **src/main/java/example/jmh/ProgressScanBenchmark.java**:

~~~java
package example.jmh;

import java.util.ArrayList;
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Threads;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
@Threads(1)
public class ProgressScanBenchmark {

    public record ProgressRecord(int courseId, int progress) {}

    @Param({"1024", "65536"})
    public int size;

    private int[] soaProgress;
    private ProgressRecord[] aosRows;
    private ArrayList<Integer> boxedValues;
    private long expectedSum;

    @Setup(Level.Trial)
    public void prepare() {
        soaProgress = new int[size];
        aosRows = new ProgressRecord[size];
        boxedValues = new ArrayList<>(size);
        expectedSum = 0L;

        // Mỗi fork dùng cùng seed nên nhận cùng dãy giá trị.
        SplittableRandom random = new SplittableRandom(12345L);

        for (int i = 0; i < size; i++) {
            int progress = 1000 + random.nextInt(10_000);
            soaProgress[i] = progress;
            aosRows[i] = new ProgressRecord(i % 16, progress);
            boxedValues.add(progress);
            expectedSum += progress;
        }

        // Xác nhận cả ba biểu diễn có cùng dữ liệu logic.
        long soaCheck = 0L;
        long aosCheck = 0L;
        long boxedCheck = 0L;
        for (int i = 0; i < size; i++) {
            soaCheck += soaProgress[i];
            aosCheck += aosRows[i].progress();
            boxedCheck += boxedValues.get(i).intValue();
        }
        if (soaCheck != expectedSum
                || aosCheck != expectedSum
                || boxedCheck != expectedSum) {
            throw new AssertionError("Dữ liệu đầu vào không đồng nhất");
        }
    }

    @Benchmark
    public long sumSoaPrimitive() {
        long sum = 0L;
        for (int i = 0; i < soaProgress.length; i++) {
            sum += soaProgress[i];
        }
        return sum;
    }

    @Benchmark
    public long sumAosRecord() {
        long sum = 0L;
        for (int i = 0; i < aosRows.length; i++) {
            sum += aosRows[i].progress();
        }
        return sum;
    }

    @Benchmark
    public long sumBoxedList() {
        long sum = 0L;
        for (int i = 0; i < boxedValues.size(); i++) {
            sum += boxedValues.get(i).intValue();
        }
        return sum;
    }
}
~~~

### 10.3. Giải thích từng phần

**@State(Scope.Thread)**: mỗi worker benchmark thread được cấp state tương ứng; ba cấu trúc dữ liệu được dùng trong cùng state của phép thử. Nó không phải chính sách bảo đảm nhiều fork chia sẻ mảng — mỗi fork là một tiến trình JVM riêng.

**@Param({"1024","65536"})**: runner thử hai kích thước, giúp so trường hợp nhỏ và lớn hơn. Hai con số chỉ là **ví dụ**, không thay cho dữ liệu đại diện của hệ thống thật.

**@Setup(Level.Trial)**: tạo dữ liệu trước pha benchmark được đo. Chi phí tạo record, ArrayList và Integer không thuộc score quét trong ví dụ này.

**SplittableRandom với seed cố định**: giúp các biểu diễn dùng cùng tập giá trị trong mỗi lần chuẩn bị, giảm một nguồn biến thiên. Nó **không biến kết quả thời gian thành deterministic**.

**ProgressRecord[]**: mỗi phần tử là tham chiếu tới một record object trong Java 17; không phải mảng C struct inline. Đây là so sánh giữa **SoA primitive** và **một object graph đơn giản**, không chứng minh mọi AoS của C/C++ đều có cùng chi phí.

**ArrayList<Integer>**: giữ wrapper references; các giá trị nằm ngoài khoảng cache Integer nhỏ được bảo đảm để tình huống biểu diễn wrapper rõ hơn. Cache/JIT vẫn có thể ảnh hưởng thực thi theo JVM.

**long sum**: tránh tràn int khi cộng nhiều giá trị; các nhánh đều dùng cùng kiểu tổng.

**return sum**: JMH tiêu thụ kết quả; vòng lặp không chỉ tạo ra một biến local bị bỏ đi.

### 10.4. Điều gì được đo và không được đo?

Được đo: **mỗi lần quét toàn bộ n giá trị và tính tổng** từ cấu trúc đã tồn tại trong RAM.

Không được đo trực tiếp:

- Thời gian tạo ArrayList, record hoặc primitive arrays.
- Chi phí đọc dữ liệu từ ORM, JDBC, CSV hoặc Parquet.
- Chi phí chuyển AoS → SoA.
- GC phát sinh trong quá trình chuẩn bị trước measurement.
- Thời gian response HTTP hoặc network.

**Điều này không làm benchmark vô dụng.** Nó chỉ giới hạn điều được phép kết luận: kernel nào nhanh hơn trong hoàn cảnh đã chuẩn bị dữ liệu như vậy.

## 11. Cấu hình Maven để chạy JMH

Một ví dụ **pom.xml** tối giản cho Java 17 và JMH:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>jmh-training</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.openjdk.jmh</groupId>
            <artifactId>jmh-core</artifactId>
            <version>1.37</version>
        </dependency>
        <dependency>
            <groupId>org.openjdk.jmh</groupId>
            <artifactId>jmh-generator-annprocess</artifactId>
            <version>1.37</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.5.2</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals><goal>shade</goal></goals>
                        <configuration>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>org.openjdk.jmh.Main</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Lưu ý phiên bản:** JMH **1.37**, Maven Compiler Plugin **3.13.0** và Maven Shade Plugin **3.5.2** ở đây là **các phiên bản ví dụ cho cấu hình minh họa**, không phải khẳng định chúng là bản mới nhất tại thời điểm bạn đọc. Dự án thật cần kiểm tra tương thích thư viện, dependency và chính sách version đang áp dụng.

**Annotation processor** sinh ra metadata và mã phụ trợ cho JMH, vì vậy không chỉ thêm annotation rồi dùng **java ProgressScanBenchmark** như một chương trình bình thường. Benchmark được chạy bằng JMH runner.

### 11.1. Lệnh biên dịch và chạy minh họa

Với JDK 17, Maven và các dependency thích hợp được cài:

~~~text
mvn -q -DskipTests package
java -jar target/jmh-training-1.0-SNAPSHOT.jar
~~~

JMH liệt kê/chạy các benchmark đã được compile và generated đúng cách. Không chạy các lệnh này trong quá trình tác giả viết bài; đây là hướng dẫn để người học tự thực hành trên môi trường phù hợp.

### 11.2. Chạy benchmark chỉ định với tham số rõ

Ví dụ lệnh viết trên một dòng để tương thích nhiều shell:

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.*" -bm avgt -tu ns -wi 5 -w 1s -i 8 -r 1s -f 3 -t 1 -rf json -rff target/jmh-results.json
~~~

| Tùy chọn | Ý nghĩa |
|---|---|
| **-bm avgt** | Benchmark mode AverageTime |
| **-tu ns** | Đơn vị thời gian nanoseconds |
| **-wi 5** | Số warmup iterations |
| **-w 1s** | Thời lượng mỗi warmup iteration |
| **-i 8** | Số measurement iterations |
| **-r 1s** | Thời lượng mỗi measurement iteration |
| **-f 3** | Ba fork JVM riêng |
| **-t 1** | Một worker benchmark thread |
| **-rf json** | Định dạng report JSON |
| **-rff ...** | Đường dẫn file report |

CLI options thường **ghi đè cấu hình annotation tương ứng**. Cách này tiện cho việc thực nghiệm nhiều cấu hình mà không sửa mã source mỗi lần.

### 11.3. Chọn benchmark bằng tên

JMH dùng biểu thức chọn benchmark phù hợp với runner. Có thể chỉ chạy một nhánh:

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.sumSoaPrimitive" -f 3
~~~

Nếu muốn so sánh ba nhánh cùng nhau, chọn đủ ba benchmark bằng mẫu phù hợp và xác nhận tên method/parameter in ra trong report.

### 11.4. Chạy một tham số riêng

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.*" -p size=65536 -f 3
~~~

**-p size=65536** chọn một giá trị của @Param. Nếu không chỉ định, runner thử toàn bộ giá trị được khai báo.

### 11.5. Ghi môi trường cùng kết quả

Report JSON rất hữu ích để lưu score/metadata, nhưng nên kèm:

~~~text
Java: vendor + JDK version + JVM flags
JMH version:
CPU model, cores, clock policy:
OS/kernel:
RAM / container limit:
Benchmark commit/revision:
Dataset size + distribution:
Forks / warmup / measurements / threads:
GC configuration:
Timestamp and background load conditions:
~~~

Hai file report có score khác nhau không thể so công bằng nếu đồng thời đổi JDK, CPU, input size hoặc quy tắc measurement mà không ghi lại.

## 12. Đọc kết quả JMH đúng cách

Một report JMH thường hiển thị những cột có dạng:

~~~text
Benchmark                      (size)  Mode  Cnt   Score    Error  Units
ProgressScanBenchmark.sum...      1024  avgt   ..   ...      ...   ns/op
ProgressScanBenchmark.sum...     65536  avgt   ..   ...      ...   ns/op
~~~

Đây chỉ là **sơ đồ cột**, không phải kết quả benchmark thực; các dấu ba chấm biểu thị số cần thu khi tự chạy.

### 12.1. Benchmark và tham số

Tên method cho biết đường xử lý được đo. Giá trị **size** cho biết số phần tử trong mỗi invocation. Cần xem cả hai trước khi so score.

### 12.2. Mode và Units

**Mode = avgt**, **Units = ns/op** nghĩa là thời gian trung bình trên operation theo cấu hình. Với method tính tổng cả mảng, operation là một lần quét mảng.

Đừng so ns/op ở size 1024 với ns/op ở size 65536 rồi kết luận kích thước nhỏ “có thuật toán tốt hơn”. Chúng xử lý lượng công việc khác nhau.

### 12.3. Score

**Score** là ước lượng theo mode:

- AverageTime: thấp hơn thường tốt hơn cho cùng operation.
- Throughput: cao hơn thường tốt hơn cho cùng operation.
- SingleShot/Sample: phải đọc đúng mode và thống kê.

Không có nghĩa score sẽ luôn trùng đúng khi chạy lại.

### 12.4. Error

JMH có thể hiển thị một phạm vi sai số/độ bất định thống kê dựa trên các kết quả quan sát và cách harness tính. **Error không phải độ lệch chính xác khỏi “giá trị thật”**, càng không phải bảo đảm kết quả sẽ nằm trong khoảng ấy trên mọi phần cứng.

Nếu hai phương án có score rất gần nhau và biến thiên lớn, không nên tuyên bố chiến thắng chắc chắn chỉ dựa trên thứ tự số trung bình.

### 12.5. Cnt

Trường **Cnt** thường liên quan số lượng kết quả iteration/sample mà JMH dùng tổng hợp theo mode. **Không nên mặc định Cnt = số phần tử hoặc số lần gọi benchmark method**.

Vì mỗi measurement iteration có thể lặp method rất nhiều lần, số invocation thực tế có thể lớn hơn rất nhiều số iteration.

### 12.6. Dữ liệu minh họa về phần trăm cải thiện

Giả sử trong một ví dụ **hoàn toàn giả định**, không phải kết quả đo:

~~~text
Kernel A: 200 ns/op
Kernel B: 160 ns/op
~~~

Nếu ngữ nghĩa và điều kiện tương đương, mức giảm **thời gian trên operation**:

\[
\frac{200-160}{200}\times100\%=20\%.
\]

Với cùng định nghĩa operation, throughput lý tưởng tương ứng có thể tăng theo tỉ số:

\[
\frac{200}{160}=1{,}25,
\]

tức **25% tăng số operation trên một đơn vị thời gian** trong phép quy đổi đơn giản. Vì vậy câu “nhanh hơn 20%” có thể mơ hồ: đang nói **giảm thời gian** hay **tăng throughput**?

Phải báo **đại lượng, đơn vị, baseline** và phương pháp đo.

### 12.7. Kết luận khi sai số lớn

Nếu kết quả cho thấy:

~~~text
A: 200 ± 30 ns/op
B: 195 ± 28 ns/op
~~~

thì không nên tuyên bố **B nhanh hơn 2,5% chắc chắn**. Những con số giả định này cho thấy chênh lệch nhỏ hơn đáng kể so với biến thiên được báo; nên tăng độ tin cậy thí nghiệm, xem từng fork và đo end-to-end.

Không được hiểu hai khoảng sai số chồng lấn như một kiểm định thống kê hoàn chỉnh; cần chọn phương pháp so sánh phù hợp nếu muốn kết luận định lượng chặt chẽ.

## 13. Những lỗi benchmark phổ biến do JIT và dữ liệu thử

### 13.1. Dead-code elimination

~~~java
@Benchmark
public void wrong() {
    int x = 5 * 9;
    // Không trả về hoặc tiêu thụ x.
}
~~~

JIT có thể loại bỏ công việc vì không tạo hiệu ứng có thể quan sát. Thay bằng method trả giá trị hoặc dùng Blackhole theo nhu cầu.

### 13.2. Constant folding

~~~java
@Benchmark
public int trivialConstant() {
    return 123 * 456;
}
~~~

Đây là phép toán constant và có thể được tính sẵn, không đo độ khó của phép nhân trên dữ liệu thay đổi.

**@Param** và **@Setup** giúp biến input thành state runtime, nhưng vẫn cần kiểm tra phép tính có đại diện cho workload không. JIT có nhiều tối ưu khác; một benchmark không miễn nhiễm chỉ vì có annotation.

### 13.3. Hoisting và optimization qua vòng lặp

Nếu cùng một giá trị được tính nhiều lần nhưng kết quả không đổi, JIT có thể đưa phép tính ra ngoài vòng.

Không dùng lệnh volatile vô tội vạ để “ngăn JIT”, vì volatile có chi phí bộ nhớ khác và sẽ thay đổi thuật toán đang đo.

### 13.4. Kết quả sai vì hai phương án xử lý khác nhau

~~~text
A: cộng mọi giá trị progress.
B: lọc progress >= 40 rồi mới cộng.
~~~

Ngay cả khi B nhanh hơn, hai phép toán không tương đương. Benchmark hiệu năng chỉ có ý nghĩa sau khi kiểm tra **cùng hợp đồng kết quả**.

### 13.5. Boxing và allocation

Một benchmark:

~~~java
@Benchmark
public Integer boxValue() {
    return Integer.valueOf(value);
}
~~~

không thể được diễn giải đơn giản thành “mỗi operation tạo một Integer mới”. **Integer.valueOf** có cache ở một số giá trị, và JIT có thể tối ưu cấp phát nếu phù hợp.

Để nghiên cứu allocation, cần dùng giá trị/đường dữ liệu phù hợp, xem **-prof gc** hoặc profiler, rồi đọc **B/op** và live allocations với các giới hạn tương ứng.

### 13.6. Bench một mảng rất nhỏ nhiều lần

Nếu size 16, mảng có thể luôn nằm trong cache; hiệu năng có thể bị chi phối bởi overhead loop hơn là memory bandwidth. Một hệ thống quét 20 triệu record từ RAM sẽ có đặc tính khác.

Đo nhiều kích thước và xem điểm chuyển khi working set vượt các mức cache.

### 13.7. Bench dữ liệu bất biến thay vì dữ liệu cập nhật

Một hệ thống thực tế có thể ghi batch, rebuild index hoặc chuyển entity giữa ECS archetypes; nếu benchmark chỉ đọc cùng một mảng bất biến, nó không kiểm tra chi phí write amplification, cache invalidation, GC hay ownership.

Chọn phép đo tương ứng với **thao tác thực**, không chọn một phép quét dễ tạo để chứng minh lựa chọn mình thích.

### 13.8. Benchmark tích lũy trạng thái

~~~java
@Benchmark
public void wrongMutating() {
    values.add(42);  // List lớn dần qua mỗi invocation.
}
~~~

Độ dài input tăng qua các invocation, khiến chi phí, heap, GC và điều kiện thử thay đổi dần. Nếu benchmark thực sự đo append, cần thiết kế state/reset/target capacity sao cho có thể diễn giải số liệu, hoặc đo riêng việc tăng kích thước và mô tả rõ.

### 13.9. @Setup(Level.Invocation) không phải lựa chọn miễn phí

JMH có các mức setup thường gặp:

- **Level.Trial:** chuẩn bị một lần cho phiên benchmark.
- **Level.Iteration:** chuẩn bị theo mỗi iteration.
- **Level.Invocation:** chuẩn bị trước từng invocation.

Setup ở Level.Invocation có thể có overhead và ảnh hưởng đến đường đo, đặc biệt với operation rất ngắn. Không nên dùng nó làm cơ chế reset đắt đỏ mà không phân tích hiệu ứng.

Nếu operation thay đổi dữ liệu, hãy nghĩ tới cách chia thành nhiều state phù hợp hoặc đưa mutation thành **phần operation cần đo**, thay vì âm thầm ẩn mọi chi phí reset.

### 13.10. Đo một hàm được inline khác đường gọi production

Trong benchmark, JIT có thể inline một helper trong bối cảnh đơn giản. Ở production, helper ấy có thể được gọi qua interface, polymorphism hoặc lớp framework với profile khác.

Không thể suy tốc độ tuyệt đối của toàn ứng dụng chỉ từ một phép gọi lý tưởng. Dùng microbenchmark để tìm cơ chế, và benchmark thành phần/đầu-cuối để xác minh.

### 13.11. Dùng dữ liệu có phân phối không phù hợp

Một filter dựa vào nhánh:

~~~java
if (progress < 40) {
    behind++;
}
~~~

có thể biểu hiện khác nếu **99% progress < 40** so với **50%**. Nếu mọi giá trị đã được sắp xếp, bộ dự đoán nhánh và locality có thể khác phân phối ngẫu nhiên.

Đừng chỉ đổi một dãy toàn số 0 sang dãy ngẫu nhiên rồi coi hai cách đo cùng workload.

### 13.12. Benchmark sai đơn vị

Hai method:

~~~text
Method A: xử lý một học viên mỗi invocation.
Method B: xử lý một batch 1.024 học viên mỗi invocation.
~~~

không thể so trực tiếp **ns/op** khi operation có nội dung khác nhau. Có thể báo cả **ns/invocation** và **ns/row** đã chuẩn hóa, cùng chi phí fixed overhead và giới hạn batch.

## 14. Đo allocation và GC cùng JMH

Đối với DOP, giảm allocation, wrapper và object graph thường là một giả thuyết hiệu năng đáng quan tâm. JMH có thể kết hợp profiler hỗ trợ.

### 14.1. Ví dụ -prof gc

~~~text
java -jar target/jmh-training-1.0-SNAPSHOT.jar ".*ProgressScanBenchmark.*" -f 3 -wi 5 -i 8 -prof gc
~~~

Tùy JVM và phiên bản JMH, GC profiler có thể báo các chỉ số như:

- **gc.alloc.rate.norm**: byte cấp phát được chuẩn hóa trên operation.
- **gc.alloc.rate**: tốc độ cấp phát trong thời gian.
- **gc.count** hoặc chỉ số tương tự: số lần GC được quan sát.

Tên/chỉ số hiện có phụ thuộc runtime. Nếu profiler không hỗ trợ một metric, không tự gán kết quả 0.

### 14.2. Setup allocation không thuộc kernel đo

Trong benchmark phần 10, các mảng/record/wrapper được tạo ở **@Setup(Level.Trial)**. Vì thế có thể:

- Đường quét **List<Integer>** có nhiều object đang sống hơn.
- Nhưng **B/op trong phép quét** có thể rất thấp nếu không cấp phát wrapper mới trong mỗi invocation.

Không được kết luận “List<Integer> không tạo object” chỉ vì **gc.alloc.rate.norm ~ 0 B/op** của benchmark chỉ quét. Phải đo **bước xây cấu trúc** riêng nếu giả thuyết liên quan heap footprint hoặc allocation ban đầu.

### 14.3. Allocation rate khác live heap

Hai chương trình có thể tạo cùng lượng byte/giây nhưng khác nhau về **tuổi thọ object**. Object giữ lâu có thể ảnh hưởng GC và heap pressure khác object ngắn hạn.

Các chỉ số cần tách:

~~~text
Allocated bytes/op
Allocated bytes/second
Live heap after GC
GC pause time/count
Peak RSS
CPU/memory-bandwidth cost
~~~

Không đồng nhất **giảm allocation** với **giảm độ trễ đầu-cuối** nếu những chi phí khác tăng.

### 14.4. Profiler có thể làm thay đổi phép đo

Một profiler có thể thêm overhead hoặc thay đổi timing. Nếu cần score thời gian nghiêm ngặt:

1. Đo baseline không profiler.
2. Chạy riêng với profiler để tìm nguyên nhân.
3. Không trộn kết quả time của hai chế độ khác nhau thành một phép so sánh tuyệt đối.

Một số profiler như **perfasm**, JFR hoặc async-profiler còn cần quyền hệ điều hành, cấu hình JVM hay plugin phụ trợ. Không giả định chúng luôn có sẵn.

### 14.5. Không diễn giải số lần GC bằng 0 là không có chi phí quản lý

Nếu dữ liệu được tạo trong setup rồi không cấp phát gì mới, measurement có thể ít GC. Nhưng điều đó không nói gì về chi phí dựng dữ liệu hoặc việc giữ các object sống.

Nếu mục tiêu là **độ trễ của batch thực tế có allocation liên tục**, phải có phép đo khác đặt allocation trong operation hoặc bao gồm đường xử lý end-to-end.

## 15. Đo đúng tác động của @Fork và @Warmup

Để học về JMH, có thể chạy cùng benchmark với các cấu hình đối chứng.

| Cấu hình | Warmup | Measurement | Forks | Mục đích |
|---|---|---|---|---|
| A: thử nhanh | 0–1 lượt | Vài lượt ngắn | 1 | Xem hành vi chưa ổn định; **không dùng kết luận cuối** |
| B: baseline có warmup | 5 lượt | 8 lượt | 1 | Quan sát steady-state trong một JVM |
| C: nhiều fork | 5 lượt | 8 lượt | 3 | Quan sát thêm biến thiên giữa JVM processes |
| D: warmup dài hơn | 10 lượt | 8 lượt | 3 | Kiểm tra score có còn trôi theo warmup không |

Các số này là **kịch bản thí nghiệm**, không phải chuẩn mặc định bắt buộc.

### 15.1. Cách diễn giải

Giả sử lần A khác xa B: có thể warmup/JIT ảnh hưởng. Nhưng có thể còn nhiều biến như CPU cache, GC và môi trường.

Nếu B và C có mức trung bình gần nhau nhưng độ biến thiên giữa các fork lớn, không nên bỏ qua sự bất ổn chỉ vì một fork có score đẹp.

Nếu C và D gần nhau với độ biến thiên nhỏ, đó là một **tín hiệu hỗ trợ** việc warmup đủ cho workload này, không phải chứng minh tuyệt đối rằng mọi trạng thái runtime đã ổn định.

### 15.2. Không thay đổi quá nhiều biến cùng lúc

Một thử nghiệm đổi cùng lúc:

~~~text
JDK 17 -> JDK 22
G1 GC -> một GC khác
@Fork(1) -> @Fork(5)
size 1.024 -> 65.536
List<Integer> -> int[]
~~~

không thể quy toàn bộ chênh lệch cho layout dữ liệu. Cần cố định điều kiện hoặc thiết kế phép thử factorial có chủ ý để phân biệt tác động.

### 15.3. Nhiều fork có thể làm lộ sự không ổn định

Một fork có score thấp bất thường có thể do JIT profile, GC hoặc OS scheduler. Cần xem fork-by-fork khi có thông tin, và xem có hiệu ứng hệ thống theo thời gian.

Không được bỏ “fork xấu” chỉ vì nó phá hỏng kết luận đang muốn có. Nếu nó bị nhiễu bởi một sự cố rõ ràng, hãy ghi lại và chạy lại theo quy tắc thống nhất cho cả hai phương án.

### 15.4. Warmup cho từng benchmark, không cho cả suite một lần

Đừng giả định chạy Benchmark A làm nóng xong thì Benchmark B ở cùng trạng thái tối ưu, vì mỗi method, dữ liệu và profile nhánh khác nhau.

JMH thiết kế warmup theo các benchmark/trial/fork và runner config. Nếu tùy chỉnh warmup mode hoặc dùng shared state, cần đọc đúng cấu hình đang dùng.

## 16. Ảnh hưởng của môi trường ngoài JMH

JMH đo trên một tiến trình thật chạy trên phần cứng thật. Những yếu tố sau vẫn có thể làm sai chệch:

### 16.1. CPU governor, turbo và nhiệt độ

CPU có thể tăng/giảm xung theo tải và nhiệt độ. Một benchmark chạy sau khi CPU nóng hoặc có throttling có thể chậm hơn.

Cần ghi máy và điều kiện đo, hạn chế background load; khi yêu cầu chính xác cao có thể cân nhắc CPU affinity/frequency policy nếu môi trường cho phép và người đo hiểu hệ quả.

### 16.2. Chạy trong máy ảo/container

VM/container có thể chia sẻ CPU, có quota, giới hạn RAM hoặc nhiều tác vụ lân cận. Forks độc lập vẫn chia sẻ những giới hạn đó.

Số core được JVM nhìn thấy có thể khác số core vật lý hoặc quota thực tế. Đây là một lý do phải ghi **container resources** trong report.

### 16.3. JDK và JVM flags

Những khác biệt có thể ảnh hưởng kết quả:

- Vendor/version/build của JDK.
- Flags về heap, GC, tiered compilation hoặc vectorization.
- Compressed references/object layout.
- Thread count và mức contention.
- Hệ thống native libraries và CPU architecture.

Một microbenchmark trên JDK 17 không đủ để kết luận tốc độ tuyệt đối trên mọi phiên bản JDK.

### 16.4. OS page cache và dữ liệu nhập

Một benchmark đọc file trong warmup có thể khiến các lần đo sau chủ yếu đo OS page cache, không còn đo truy cập cold disk.

Nếu muốn đánh giá I/O, phải định nghĩa rõ **cold/warm cache**, độ lớn file, filesystem, số lần chạy và phạm vi làm sạch cache. Không tự chạy thủ thuật xóa cache hệ thống sản xuất.

### 16.5. Noise và lặp lại theo phiên

Nhiều forks là cần thiết nhưng chưa chắc đủ. Nếu một thay đổi rất nhỏ, có thể cần chạy trên nhiều lần thử độc lập, đảo thứ tự A/B và xem sự ổn định của hiệu ứng.

Đừng chỉ chọn một lần benchmark cho kết quả hợp ý trong nhiều chục lần chạy rồi báo như một sự thật.

### 16.6. Hyper-threading và mức đồng thời

Một máy có 16 logical CPUs không nhất thiết có 16 core vật lý độc lập. Nếu benchmark dùng 16 threads, tài nguyên cache, execution units và băng thông có thể bị chia sẻ.

Khi báo scaling, ghi **threads, physical/logical cores, quota CPU** và throughput tổng của hệ thống; không suy rằng gấp đôi threads đồng nghĩa gấp đôi năng lực xử lý.

## 17. Thiết kế benchmark cho Data-Oriented Programming

JMH có ích khi giả thuyết đủ hẹp để xác định rõ dữ liệu và phép toán. Những câu hỏi về DOP rất phù hợp với cách tiếp cận này.

### 17.1. AoS so với SoA

Giả thuyết:

> Với kernel chỉ đọc và cộng trường progress, một mảng int liên tục có thể giảm truy cập tham chiếu và byte không cần dùng so với danh sách object record.

Để đo:

- Tạo cùng N giá trị progress ở cả hai layout.
- Không đưa thời gian tạo dataset vào phép quét.
- Dùng cùng phép cộng long và cùng số phần tử.
- Đo nhiều N từ nhỏ tới vượt cache.
- Ghi allocation/live heap riêng nếu muốn đánh giá footprint.

**Giới hạn:** kết quả Java Record[] không đại diện mọi AoS trong C++ hoặc mọi database row store.

### 17.2. Batching

Giả thuyết:

> Xử lý 512 record mỗi batch có thể giảm overhead lập lịch hoặc gọi API so với 1 record mỗi lần, nhưng batch quá lớn có thể tăng latency và memory pressure.

Để đo công bằng:

- **Cùng tổng số record** trên một operation đã xác định.
- Đo setup/lập lịch nếu đó là chi phí muốn giảm.
- Đo batch size ở nhiều mức và ghi byte/batch.
- Không so ns/op của một record với ns/op của một batch 512 record rồi kết luận trực tiếp.
- Nếu gọi database hoặc network, cần cả benchmark thành phần/đầu-cuối.

### 17.3. ECS và chunk

Giả thuyết:

> System đọc Position+Velocity theo chunk có thể tiết kiệm nhiều lần tra cứu entity/component riêng lẻ.

Phải giữ:

- Cùng entity IDs hợp lệ.
- Cùng tập component được chọn.
- Cùng kết quả update vị trí và quy tắc overflow/precision.
- Không tính sai những entity thiếu component.
- Cùng lịch cập nhật và quyền ghi khi so single-thread hoặc multi-thread.

Nếu chunked version bỏ qua hệ thống ID mapping mà production phải dùng, benchmark chỉ chứng minh **đường kernel sau chọn chunk**, không chứng minh cả ECS nhanh hơn.

### 17.4. SIMD và vectorization

Giả thuyết:

> Vòng lặp số học trên float[]/int[] có thể được JIT tự vector hóa, hoặc một implementation dùng Vector API có thể xử lý nhiều lane nếu dữ liệu phù hợp.

Những biến cần kiểm soát:

- Kiểu dữ liệu float/double/int và kết quả được phép sai số thế nào.
- Bộ dữ liệu có kích thước chia hết vector width không; xử lý tail thế nào?
- Alignment, bounds, mask, branch và truy cập ngẫu nhiên.
- JDK/CPU có hỗ trợ API hoặc intrinsic tương ứng không?
- Băng thông RAM đã bão hòa chưa?

Không khẳng định cứ dùng primitive array hoặc Vector API thì luôn nhanh hơn vòng for; **JIT có thể tự vector hóa một số vòng**, và overhead mask/tail có thể làm vector version chậm trên input nhỏ.

### 17.5. Tính toán bị giới hạn bởi CPU hay bộ nhớ?

Một kernel có ít phép tính trên mỗi byte, ví dụ cộng mọi phần tử mảng lớn, có thể bị giới hạn bởi **memory bandwidth** hơn là ALU.

Khi đó, cải thiện từ SIMD hay tăng threads có thể nhỏ nếu băng thông đã đạt giới hạn.

Đo nhiều kích thước tập, bytes/operation và sử dụng CPU/cache/memory profiler nếu có; không suy từ một số ns/op đơn lẻ.

### 17.6. Read-only khác write-heavy workload

Một SoA quét chỉ đọc có thể rất tốt, nhưng một hệ thống thực phải thêm/xóa entity, đổi archetype hoặc bảo trì index sẽ có chi phí khác.

Khi quyết định kiến trúc, ngoài microbenchmark quét còn cần đo:

- Tạo và giải phóng dữ liệu.
- Update/move entity.
- Snapshot/visibility và đồng bộ.
- Rebuild chỉ mục.
- Thời gian GC và peak memory.

### 17.7. Hot data và cold data

Nếu kernel chỉ dùng **progressPercent**, việc đặt **displayName**, **notes**, **metadata** trong cùng object có thể tăng working set.

Có thể so:

~~~text
Record objects -> đọc record.progress
Primitive SoA  -> đọc progress[]
~~~

Nhưng nếu ứng dụng thường xuyên cần tất cả trường của một record, AoS có thể phù hợp hơn. Benchmark phải thể hiện **những cột thực sự được truy cập cùng nhau**.

## 18. Benchmark đồng thời và sự khác biệt với nhiều fork

Đo concurrency khác đo JVM fork:

~~~text
Fork 1: JVM A
  thread 1 -> thao tác
  thread 2 -> thao tác
  thread 3 -> thao tác
  thread 4 -> thao tác

Fork 2: JVM B
  thread 1 ... thread 4
~~~

Trong một fork, nhiều threads có thể chia sẻ state, CPU cache, memory bandwidth và lock. Chúng chịu ảnh hưởng của concurrency; giữa các forks là **lặp thí nghiệm trên runtime riêng**.

### 18.1. Scope.Thread và Scope.Benchmark

**Scope.Thread**: một state riêng theo benchmark thread, thích hợp để đo kernel độc lập hoặc giảm shared mutable state không chủ ý.

**Scope.Benchmark**: state chung ở mức benchmark theo phạm vi runner; có thể dùng khi mục tiêu là đo chia sẻ/contension thật.

**Scope.Group** cũng có thể hữu ích để xây các bài đo nhóm reader/writer, nhưng thiết kế phải xét số thread mỗi nhóm và quy tắc chia state.

### 18.2. Không đo “tăng luồng” bằng cách chỉ tăng fork

~~~text
-f 4 -t 1
~~~

không phải phép đo throughput của bốn threads trong một JVM. Nếu muốn khảo sát scaling đơn JVM:

~~~text
-f 3 -t 1
-f 3 -t 2
-f 3 -t 4
~~~

Chạy các cấu hình ấy thành các thí nghiệm riêng, giữ dữ liệu và operation tương đương. Trong các cấu hình có nhiều threads, cần phân biệt **throughput tổng** với **thời gian trên invocation**.

### 18.3. False sharing

Hai worker cập nhật hai biến riêng nhưng nằm cùng cache line có thể gây **false sharing**, làm tăng cache coherence traffic.

Nếu mục tiêu là đo false sharing, state layout, padding, thread affinity, số threads và cách compiler tối ưu phải được kiểm soát. Không thêm padding vào mọi cấu trúc chỉ vì một microbenchmark quá đơn giản trông đẹp hơn.

### 18.4. Data race không phải tối ưu hợp lệ

Một implementation tăng **int counter++** trên state chia sẻ mà không đồng bộ có thể nhanh hơn atomic counter, nhưng kết quả **không đúng** khi mất cập nhật.

Benchmark “nhanh hơn” nhưng không giữ cùng hợp đồng đếm là vô nghĩa. Phải kiểm tra correctness dưới concurrency trước.

### 18.5. Phân vùng dữ liệu

Để so worker độc lập:

- Mỗi worker ghi một vùng riêng của mảng hoặc chunk.
- Nhiều reader chỉ đọc dữ liệu ổn định trong pha.
- Sau completion, tổng hợp local results theo quy tắc rõ.
- Nếu có reader đọc snapshot, cần barrier/publication thích hợp.

**Nhiều thread chỉ có lợi khi công việc đủ độc lập và tài nguyên còn khả năng đáp ứng.** JMH giúp đo một phần hiệu ứng, không thay thiết kế concurrency.

## 19. Đọc điểm bất thường và xác định giả thuyết mới

Một benchmark có thể cho kết quả bất ngờ. Quy trình tốt không phải bác bỏ nó ngay, mà kiểm tra khả năng giải thích.

### 19.1. Khi SoA không nhanh hơn

Các giả thuyết:

- N quá nhỏ; tất cả dữ liệu nằm trong cache.
- JIT đã tối ưu rất tốt đường AoS.
- Benchmark có overhead không phải truy cập memory.
- Code SoA dùng phép kiểm tra hoặc copy thừa.
- Input không phản ánh trường nóng thực tế.
- Nhiễu lớn hơn chênh lệch.

Kiểm tra nhiều N, profile CPU/cache và nội dung operation, rồi so end-to-end.

### 19.2. Khi giảm allocation không giảm latency

Có thể:

- GC không phải nút thắt.
- Giảm allocation nhưng tăng số byte đọc/ghi.
- Thêm synchronization hoặc chuyển layout.
- Database/network/sink chiếm phần lớn thời gian.

Quan sát allocation không đủ; cần đo **latency, throughput, heap, GC và I/O** theo từng tầng.

### 19.3. Khi benchmark nhanh hơn production rất nhiều

Có thể benchmark đã loại khỏi đường đo:

- Chuyển đổi dữ liệu, nạp ORM, parse hoặc serialization.
- Lock, async queue và scheduler.
- Băng thông RAM dùng chung với service khác.
- Branch distribution và cache miss của dữ liệu thật.
- Startup hoặc cold-cache requests.

Không điều chỉnh kết quả microbenchmark bằng một hệ số tùy đoán rồi coi là dự báo production.

### 19.4. Khi một fork chậm hơn phần còn lại

Kiểm tra:

- Thời gian chạy và tải nền.
- GC/JIT events.
- CPU throttling.
- Dữ liệu khởi tạo có thực sự giống nhau không.
- Cấu hình JVM có bị thay đổi không.

Nếu cần chạy lại, áp dụng cùng quy trình cho các phương án đối chứng, và ghi lại lần đo bị loại cùng lý do rõ ràng nếu có.

## 20. Quy trình benchmark có thể tái lập

Đây là một workflow phù hợp cho một thí nghiệm JMH trong dự án thực tế.

### Bước 1. Đặt một giả thuyết hẹp

Ví dụ:

> Khi dữ liệu đã được nạp vào RAM và kernel chỉ tính tổng progress, SoA primitive có thời gian quét thấp hơn List<Integer> với N từ 65.536 trở lên.

Không dùng giả thuyết quá rộng như “DOP nhanh gấp mười lần OOP”.

### Bước 2. Định nghĩa operation và hợp đồng

Ghi:

- Input N và phân phối giá trị.
- Kiểu số học và chính sách overflow.
- Trạng thái mutable hay read-only.
- Các cột cần truy cập.
- Kết quả mong đợi và tolerance nếu là floating point.
- Một operation là quét cả mảng hay xử lý một phần tử.

### Bước 3. Kiểm tra correctness trước

Viết một test hoặc check trong setup để bảo đảm mọi phương án nhận cùng input và cho cùng output.

Nếu hai phép cộng dùng kiểu int/long khác nhau hoặc một đường bỏ null, không thể kết luận hiệu năng trực tiếp.

### Bước 4. Cô lập phần việc muốn đo

Tạo dữ liệu ở **@Setup(Level.Trial)** nếu chỉ muốn đo kernel. Nếu muốn đo chuyển layout, tạo một benchmark khác bao gồm chuyển layout; không thay đổi ranh giới giữa hai phương án một cách vô thức.

### Bước 5. Cấu hình JMH có warmup, measurement và forks

Ví dụ khởi đầu:

~~~text
Warmup:      5 iterations, 1s mỗi iteration
Measurement: 8 iterations, 1s mỗi iteration
Forks:       3 JVM processes
Threads:     1 cho kernel đơn luồng
~~~

Đây **không phải quy định chuẩn cho mọi workload**. Điều chỉnh nếu dữ liệu cho thấy chưa ổn định hoặc thí nghiệm cần độ tin cậy cao hơn.

### Bước 6. Ổn định môi trường

Ghi máy, OS, JDK, JVM flags, heap/GC, CPU quota, số threads và workload nền. Không so một thí nghiệm laptop chạy pin yếu với server production rồi đưa ra hệ số tốc độ tuyệt đối.

### Bước 7. Chạy nhiều kích thước dữ liệu

Kiểm tra cả working set nhỏ và lớn. Với SoA, thay đổi kích thước có thể cho biết điểm chuyển khi cache không còn chứa được dữ liệu.

### Bước 8. Lưu kết quả của tất cả phương án

Giữ score, error, units, JMH configuration và kết quả từng fork khi có. Không chọn “best run” làm số liệu chính.

### Bước 9. Profile nguyên nhân

Nếu thấy chênh lệch có ý nghĩa, kiểm tra allocation, CPU hotspot, GC hoặc cache behavior bằng công cụ phù hợp. Đừng suy nguyên nhân chỉ từ chênh lệch score.

### Bước 10. Đo phần pipeline thực tế

Ví dụ:

~~~text
JDBC result rows
       |
       v
Build SoA / record data
       |
       v
Run kernel
       |
       v
Write report
~~~

Một SoA kernel có thể rất nhanh nhưng conversion làm tổng thời gian tăng. Benchmark pipeline sẽ cho biết chi phí chuyển layout có được khấu hao qua nhiều lần dùng không.

### Bước 11. Đưa ra quyết định có điều kiện

Chỉ kết luận:

> Trong JDK/CPU/configuration X, với N và phân phối Y, benchmark hot-kernel Z cho thấy phương án A có score thấp hơn phương án B ở mode avgt; cần xác minh hiệu quả trên pipeline thực tế.

Nếu chưa có bằng chứng, kết luận nên là **chưa đủ cơ sở** chứ không phải “hai cách hoàn toàn giống nhau”.

### Bước 12. Giữ benchmark như một phép kiểm tra có thể lặp lại

Khi đổi JDK, thuật toán, compiler flags, object layout hoặc dataset, benchmark có thể cần chạy lại. Tài liệu quyết định nên ghi giả định và tiêu chí tối ưu nào được coi là đáng kể.

## 21. Bản ghi thí nghiệm và quy tắc ra quyết định

Một benchmark có thể chạy xong và tạo score nhưng vẫn chưa đủ để quyết định thay đổi thiết kế. Hãy lập một bản ghi có thể kiểm chứng.

### 21.1. Mẫu báo cáo

| Thành phần | Nội dung cần ghi |
|---|---|
| **Giả thuyết** | Vòng SoA quét tiến độ nhanh hơn vòng record references ở N lớn |
| **Benchmark source** | Commit/revision của lớp JMH |
| **Ngữ nghĩa** | Cùng dãy số, cùng số row, cùng tổng long, không mutation |
| **Input** | Seed, phân phối, kích thước, null policy, byte footprint |
| **JVM/OS/CPU** | JDK/vendor, JVM flags, GC, CPU, cores/quota, OS |
| **JMH** | Version, mode, unit, threads, warmup, measurement, forks |
| **Kết quả** | Score/error theo method và N, quan sát từng fork |
| **Bổ sung** | GC allocation, live heap, cache/CPU nếu đo được |
| **Giới hạn** | Không bao gồm conversion/DB/network hoặc write path |
| **Kết luận** | Chỉ áp dụng trong phạm vi workload đã kiểm chứng |
| **Bước tiếp theo** | Đo pipeline hay quyết định giữ thiết kế hiện tại |

### 21.2. Mức cải thiện có đáng chi phí thiết kế?

Ví dụ một SoA buffer tự quản lý có thể tăng tốc một microkernel vài phần trăm nhưng làm hệ thống:

- Cần giữ đồng bộ nhiều cột.
- Phải dùng ID mapping và validity flags.
- Tăng chi phí chuyển layout ở ranh giới API.
- Phức tạp hơn khi thêm/xóa entity.
- Cần thêm kiểm thử thread safety và ownership.

Nếu hot kernel chỉ chiếm 2% thời gian toàn hệ thống, tối ưu 20% riêng kernel có thể chỉ cải thiện rất ít thời gian đầu-cuối.

### 21.3. Suy luận theo Amdahl

Giả sử một phần công việc chiếm tỉ lệ **p** thời gian ban đầu và được tăng tốc **s** lần. Giới hạn tăng tốc toàn bộ theo mô hình Amdahl:

\[
S_{\mathrm{total}}=
\frac{1}{(1-p)+\frac{p}{s}}.
\]

Ví dụ chỉ 20% thời gian hệ thống thuộc kernel, và kernel được tăng tốc 2 lần:

\[
S_{\mathrm{total}}=
\frac{1}{0{,}8+\frac{0{,}2}{2}}
=\frac{1}{0{,}9}\approx1{,}11.
\]

Trong mô hình đơn giản, toàn hệ thống chỉ nhanh hơn khoảng **1,11 lần**, không phải 2 lần. Hơn nữa, overhead chuyển layout hoặc tăng tài nguyên khác có thể làm lợi ích nhỏ hơn.

Amdahl chỉ là một mô hình với giả định phần việc còn lại không đổi; hệ thống thực có thể thay đổi tương tác, cache, I/O và concurrency.

### 21.4. Không phát biểu kết luận vượt điều đã đo

Những câu trả lời tương đối đúng phạm vi:

> Trong JMH Java 17 với input n = 65.536 đã ở RAM, việc quét int[] cho kết quả đo thời gian per invocation thấp hơn đường List<Integer> trong cấu hình đã ghi.

Những câu khẳng định không được phép suy từ thí nghiệm đó:

> DOP luôn nhanh hơn OOP, JVM nào cũng vậy, mọi hệ thống giảm 50% latency khi dùng SoA.

Benchmark là **bằng chứng cho một trường hợp**, không phải định luật phổ quát.

## 22. Checklist trước khi tin một kết quả JMH

1. Đã xác định rõ **một operation là gì** chưa?
2. Các phương án có cùng dữ liệu, output và quy tắc null/overflow không?
3. Kết quả có được JMH tiêu thụ qua return hoặc Blackhole phù hợp không?
4. Input có khiến benchmark chỉ đo constant folding hoặc dead-code elimination không?
5. State có bị thay đổi dần theo số invocation không?
6. Chi phí setup được đặt đúng bên trong hoặc bên ngoài ranh giới đo chưa?
7. **@Warmup** có đủ để score không còn drift rõ rệt không?
8. Có **nhiều measurement iterations** với thời lượng đủ để giảm nhiễu không?
9. Có **nhiều forks JVM riêng** khi đưa ra kết luận hiệu năng không?
10. Forks có được phân biệt với số benchmark threads không?
11. Có ghi mode, score, error và units đầy đủ không?
12. Với vòng xử lý N phần tử, đã phân biệt **ns/op** và **ns/element** chưa?
13. Có thử các kích thước vượt/không vượt cache không?
14. Input có phản ánh phân phối, nhánh và số field được truy cập thực tế không?
15. Có ghi JDK, CPU, JVM flags, GC, OS và tài nguyên container không?
16. Nhiễu từ CPU scaling, background load và thermal có được quan sát không?
17. Có tách kết quả đo thời gian và kết quả chạy kèm profiler không?
18. Có hiểu **B/op** không bao gồm việc tạo dữ liệu ở Setup nếu chỉ đo kernel không?
19. Nếu so hai phương án concurrent, đã kiểm tra data race và ownership chưa?
20. Có xem chi phí chuyển layout, nạp dữ liệu và sink trong benchmark đầu-cuối chưa?
21. Có xem thêm GC, RSS, bytes đọc/ghi và độ trễ p95/p99 khi phù hợp không?
22. Có giữ tất cả kết quả fork hoặc lý do loại bỏ thí nghiệm nhiễu không?
23. Có tránh chọn run tốt nhất làm kết luận chính không?
24. Có định nghĩa mức cải thiện đáng để đánh đổi tính dễ hiểu/bảo trì không?
25. Có ghi rõ **không đủ bằng chứng** khi kết quả gần nhau và độ biến thiên lớn không?

## 23. Bài tập vận dụng

### Bài 1. Khởi động khác warmup thế nào?

Một chương trình Java mới chạy lần đầu mất 400 ms, các lần gọi hàm sau chỉ vài microsecond.

**Câu hỏi:** Vì sao không thể coi 400 ms là thời gian một lần gọi hot kernel?

**Gợi ý:** 400 ms có thể gồm JVM/application startup, class loading và khởi tạo. Warmup JMH chuẩn bị phương thức được đo; steady-state kernel là câu hỏi khác.

### Bài 2. Warmup iteration có phải measurement sample?

Một benchmark đặt:

~~~java
@Warmup(iterations = 5)
@Measurement(iterations = 8)
~~~

**Câu hỏi:** Có tổng cộng 13 measurement iterations không?

**Đáp án:** Không. Có năm warmup iterations dùng chuẩn bị trước đo và tám measurement iterations theo các cấu hình thời lượng tương ứng.

### Bài 3. Fork và thread

~~~text
@Fork(3)
@Threads(4)
~~~

**Câu hỏi:** Có phải một JVM với 12 benchmark threads không?

**Đáp án:** Không. Về khái niệm, mỗi fork là một JVM riêng; trong mỗi fork có bốn benchmark worker threads theo cấu hình.

### Bài 4. Vì sao một fork chưa đủ?

Một benchmark chỉ dùng một JVM và cho score rất ổn định ở năm measurement iterations.

**Câu hỏi:** Có thể khẳng định không có ảnh hưởng JIT state/GC giữa các JVM runs không?

**Gợi ý:** Không. Các iterations cùng chia sẻ trạng thái JVM. Chạy nhiều fork giúp quan sát biến thiên giữa runtime states riêng.

### Bài 5. Thời lượng iteration

Cấu hình:

~~~text
-wi 5 -w 1s -i 8 -r 1s -f 3
~~~

**Câu hỏi:** Trong một fork có mấy warmup/measurement iterations, và có phải benchmark method chỉ chạy 13 lần không?

**Đáp án:** Có 5 warmup và 8 measurement iterations cho cấu hình được chọn; method có thể được gọi rất nhiều lần trong mỗi iteration, không chỉ 13 lần.

### Bài 6. Đọc đơn vị

JMH báo:

~~~text
Mode = avgt
Score = 120
Units = ns/op
~~~

Một operation quét 1.000 phần tử.

**Câu hỏi:** 120 ns là trên một phần tử hay một lần quét?

**Đáp án:** Theo định nghĩa operation của benchmark, thường là một lần gọi phương thức quét toàn mảng. Quy đổi trung bình là 0,12 ns/element trong phép chia toán học, không phải thời gian độc lập đo được cho mỗi lần đọc bộ nhớ.

### Bài 7. Throughput và AverageTime

Phương án A có **2 triệu ops/s**; phương án B có **400 ns/op**.

**Câu hỏi:** Có thể so hai số mà không làm gì thêm không?

**Gợi ý:** Phải kiểm tra cùng định nghĩa operation, threads và điều kiện; quy đổi đơn vị đúng nếu các giả định phù hợp. Chỉ số ops/s và ns/op không cùng chiều tốt/xấu.

### Bài 8. Giảm thời gian và tăng throughput

Thời gian per invocation giảm từ 100 ns xuống 80 ns trong một ví dụ lý tưởng.

**Câu hỏi:** Tính phần trăm giảm thời gian và hệ số throughput.

**Đáp án:** Giảm thời gian 20%; throughput lý tưởng tăng theo hệ số 100/80 = 1,25, tương đương 25% nếu mọi điều kiện khác không đổi.

### Bài 9. Dead-code elimination

~~~java
@Benchmark
public void calculate() {
    long total = 0;
    for (int x : values) {
        total += x;
    }
}
~~~

**Câu hỏi:** Vì sao nguy hiểm?

**Gợi ý:** Kết quả total không có hiệu ứng quan sát; JIT có thể loại bỏ công việc. Trả total hoặc dùng Blackhole.

### Bài 10. Constant folding

~~~java
@Benchmark
public int multiply() {
    return 16 * 32;
}
~~~

**Câu hỏi:** Điều gì có thể xảy ra?

**Đáp án:** JIT có thể tính trước hằng số 512. Benchmark không đo phép nhân trên dữ liệu runtime thay đổi.

### Bài 11. @Setup khác đo allocation

Một benchmark tạo 100.000 Integer trong **@Setup(Level.Trial)** rồi chỉ đọc các giá trị trong **@Benchmark**.

**Câu hỏi:** Nếu -prof gc báo khoảng 0 B/op trong measurement, có phải List<Integer> không chiếm RAM không?

**Đáp án:** Không. Object có thể được tạo và giữ sống từ setup; số B/op chỉ phản ánh phạm vi allocation được chuẩn hóa theo operation đang đo.

### Bài 12. @Setup(Level.Invocation)

Một benchmark chỉ cộng hai int nhưng trước mỗi invocation lại gọi một hàm reset mảng rất lớn.

**Câu hỏi:** Rủi ro gì khi dùng setup theo invocation?

**Gợi ý:** Setup có overhead và ảnh hưởng tới cache/state được đo; phạm vi benchmark không còn hiển nhiên. Cần thiết kế lại state hoặc định nghĩa operation bao gồm mutation nếu đó là công việc thực.

### Bài 13. Mutable benchmark state

Mỗi invocation thêm một phần tử vào ArrayList được dùng chung.

**Câu hỏi:** Vì sao các iteration có thể không so sánh được?

**Gợi ý:** Kích thước dữ liệu, allocation, GC và độ phức tạp thao tác thay đổi dần theo thời gian.

### Bài 14. Chỉ đo mảng nhỏ

JMH đo AoS/SoA với N = 16 rồi kết luận layout ấy tối ưu cho 20 triệu phần tử.

**Câu hỏi:** Thiếu yếu tố gì?

**Gợi ý:** Cache hierarchy, working set, memory bandwidth và phân phối truy cập; cần nhiều N đại diện.

### Bài 15. Kết quả không tương đương

Kernel A tổng hợp tất cả enrollment, Kernel B bỏ qua enrollment có progress = 0.

**Câu hỏi:** Có thể kết luận B nhanh hơn A không?

**Đáp án:** Không với cùng nghiệp vụ, vì hai thuật toán không tính cùng dữ liệu. Phải định nghĩa cùng hợp đồng rồi đo lại.

### Bài 16. So sánh AoS và SoA

Một phép tính chỉ đọc **progressPercent**, nhưng AoS còn chứa studentId, displayName và metadata.

**Câu hỏi:** Giả thuyết hiệu năng hợp lý là gì?

**Gợi ý:** SoA primitive có thể giảm byte thừa/indirection; cần đo cùng N, giá trị, kết quả và nhiều working-set sizes.

### Bài 17. Chi phí chuyển layout

Kernel SoA nhanh hơn 2 lần, nhưng mỗi request phải chuyển List<Enrollment> thành SoA rồi chuyển kết quả về List.

**Câu hỏi:** Có thể nói response latency giảm 2 lần không?

**Đáp án:** Không. Cần đo conversion + kernel + output end-to-end; lợi ích kernel có thể bị chi phí chuyển layout triệt tiêu.

### Bài 18. Thao tác batch và đơn vị đo

Method A xử lý 1 row mỗi invocation; method B xử lý 512 row mỗi invocation.

**Câu hỏi:** Có thể lấy ns/op của hai method để so trực tiếp không?

**Gợi ý:** Không khi lượng công việc/operation khác nhau. Cần cùng tổng dữ liệu và báo ns/row, ns/batch hoặc throughput đúng nghĩa.

### Bài 19. Nhiều worker và shared counter

Hai threads tăng một **int counter** chung mà không đồng bộ. Method này nhanh hơn AtomicLong.

**Câu hỏi:** Đây có phải tối ưu hợp lệ?

**Đáp án:** Không nếu mục tiêu là đếm chính xác. Data race/lost updates phá vỡ hợp đồng; cần đo các cách đúng đắn.

### Bài 20. Fork không cô lập database

JMH chạy ba fork, mỗi fork cập nhật cùng một bảng production.

**Câu hỏi:** Điều gì có thể sai?

**Gợi ý:** Workload và dữ liệu nguồn biến đổi qua forks; side effect và lock ảnh hưởng kết quả. Dùng nguồn thử được cô lập/khôi phục hoặc dữ liệu đọc bất biến.

### Bài 21. Error lớn

Kết quả minh họa:

~~~text
A = 100 ± 20 ns/op
B = 98 ± 19 ns/op
~~~

**Câu hỏi:** Có thể khẳng định B chắc chắn nhanh hơn không?

**Gợi ý:** Chưa có bằng chứng mạnh. Cần xem biến thiên, nhiều forks, môi trường và phép đo chính xác hơn; không tự chọn run tốt nhất.

### Bài 22. Warmup không hoàn toàn ổn định

Measurement scores liên tục giảm: 200, 190, 180, 170, 160 ns/op.

**Câu hỏi:** Điều gì đáng kiểm tra?

**Gợi ý:** Warmup chưa đủ, JIT vẫn biến đổi, dữ liệu/caches thay đổi hoặc noise/thermal. Không chỉ lấy score cuối làm kết quả chính.

### Bài 23. Đo GC riêng

Một đội bật profiler nặng và thu được time score chậm hơn benchmark không profiler.

**Câu hỏi:** Có nên lấy một score có profiler và một score không profiler để so A/B không?

**Gợi ý:** Không công bằng. Đo baseline trong cùng chế độ, chạy profile riêng để giải thích nguyên nhân.

### Bài 24. SIMD không tự tăng tốc

Một phép vector hóa chạy chậm hơn vòng for khi input có 12 phần tử.

**Câu hỏi:** Những nguyên nhân nào đáng nghĩ tới?

**Gợi ý:** Setup, mask/tail, branch, invocation overhead và khả năng JIT đã tối ưu vòng scalar; thử N lớn hơn và profile đường thực thi.

### Bài 25. Amdahl

Một kernel chiếm 20% thời gian ứng dụng, được tăng tốc hai lần.

**Câu hỏi:** Theo Amdahl, tốc độ tổng thể tăng bao nhiêu?

**Đáp án:** \(1/(0{,}8+0{,}2/2)=1/0{,}9\approx1{,}11\) lần, giả sử phần còn lại không đổi.

### Bài 26. Cold startup thật

Một CLI chạy một lần để biến đổi file nhỏ, nhưng nhóm chỉ đo **Mode.AverageTime** với warmup dài.

**Câu hỏi:** Đã đo đúng trải nghiệm người dùng chưa?

**Gợi ý:** Có thể chưa. Với CLI ngắn hạn, cần benchmark khởi chạy tiến trình và hoàn tất toàn công việc, gồm load class/setup/I/O; steady-state chỉ là một phần.

### Bài 27. CPU scaling

Benchmark trên laptop lần A cắm sạc, lần B đang chạy pin và CPU bị giới hạn xung.

**Câu hỏi:** Có thể quy khác biệt cho code thay đổi không?

**Đáp án:** Không nếu môi trường không được kiểm soát. Ghi CPU/OS/power policy và thử lại.

### Bài 28. Quy trình công bố kết luận

Hãy thiết kế một báo cáo cho phương án chuyển từ List<Integer> sang int[] trong một hệ thống xử lý theo lô.

**Gợi ý:** Nêu giả thuyết, hợp đồng tương đương, nhiều N, JMH warmup/measurement/forks, score/error/units, GC/live heap, thời gian chuyển layout, end-to-end result, rủi ro bảo trì và quyết định có điều kiện.

## 24. Bài thực hành tổng hợp: xây ma trận thí nghiệm

Giả sử module xử lý tiến độ cần chọn giữa:

- **A:** List<Integer> tạo một lần và đọc 10.000 lần.
- **B:** int[] tạo một lần và đọc 10.000 lần.
- **C:** dữ liệu vẫn lưu trong List<Integer>, mỗi request chuyển sang int[] rồi chỉ đọc một lần.

### 24.1. Dữ liệu đầu vào

Chọn ba kích thước:

~~~text
N1 = 1.024
N2 = 65.536
N3 = 1.048.576
~~~

Với mỗi N, sinh cùng các giá trị nguyên phù hợp hợp đồng. Ghi seed, range, phân phối và số byte mỗi biểu diễn nếu đo footprint.

### 24.2. Tách các thí nghiệm

| Thí nghiệm | Đường đo | Câu hỏi trả lời |
|---|---|---|
| K1 | Quét List<Integer> đã xây | Chi phí kernel trên boxed data |
| K2 | Quét int[] đã xây | Chi phí kernel trên primitive data |
| C1 | Tạo List<Integer> từ source | Chi phí dựng boxed representation |
| C2 | Tạo int[] từ List<Integer> | Chi phí chuyển layout |
| E1 | Tạo hoặc chuyển → quét 10.000 lần | Lợi ích sau nhiều lượt tái sử dụng |
| E2 | Chuyển → quét một lần | Lợi ích khi chỉ dùng một lượt |

**K1 và K2** phù hợp với benchmark phần 10. **C1/C2/E1/E2** cần những benchmark khác, đặt ranh giới đo riêng và kiểm tra dữ liệu/GC đúng.

### 24.3. Giả thuyết và tiêu chí

Giả thuyết có thể là:

> Nếu int[] được sử dụng nhiều lần, chi phí chuyển layout có thể được khấu hao; nếu chỉ dùng một lần, chi phí chuyển đổi có thể lớn hơn lợi ích quét.

Chạy nhiều forks, warmup đủ, ghi score/error và kiểm tra memory budget. Sau đó đánh giá nhu cầu thật của hệ thống:

- Chuyển một lần, quét 10.000 lần?
- Hay mỗi request chỉ quét một lần?
- Cần giữ nullable values hoặc API generic không?
- Ai sở hữu và khi nào giải phóng các mảng?

### 24.4. Đầu ra cần nộp

1. Source JMH và mô tả operation.
2. Bảng kết quả theo N và từng phương án.
3. JVM/CPU/configuration và cả số fork/iterations.
4. Bộ kiểm tra correctness với cùng dãy dữ liệu.
5. Một phép đo tổng chi phí conversion + kernel.
6. Kết luận có điều kiện và những trường hợp không nên đổi sang int[].

Không tự điền các con số “nhanh hơn X%” nếu chưa chạy benchmark trên môi trường thực.

## Tổng kết

**JMH giúp đo microbenchmark Java có kỷ luật** bằng cách tách các pha **khởi động runtime, làm nóng và measurement**, rồi lặp phép thử trong **nhiều JVM forks**. **Warmup iterations** giúp giảm ảnh hưởng khởi động/JIT đối với steady-state, nhưng không bảo đảm mọi nhiễu đã biến mất. **Measurement iterations** cho các kết quả lặp lại trong cùng runtime; **forks** tạo những tiến trình JVM mới để quan sát thêm biến thiên giữa các lần chạy. **Threads** là trục đo concurrency khác với forks.

Để benchmark có ý nghĩa, phải định nghĩa rõ một **operation**, dùng kết quả để tránh dead-code elimination, chuẩn bị input phù hợp, giữ tính đúng đắn và so trong cùng mode/units. Một score **ns/op** của method quét cả mảng không phải ns/element. **@Setup**, allocation, GC, cache, CPU scaling, profiler và input distribution đều có thể đổi kết quả; những khác biệt nhỏ hơn mức nhiễu không đủ để tuyên bố chiến thắng chắc chắn.

Trong **DATA_ORIENTED_PROGRAMMING**, JMH rất hữu ích để kiểm tra những giả thuyết hẹp về **AoS/SoA, wrapper vs primitive, chunk size, ECS hoặc SIMD**. Nhưng chuyển layout, parse, ORM/JDBC, I/O, synchronization và publication có thể chiếm phần lớn chi phí đầu-cuối. **Đo đúng công việc, làm nóng đủ, lặp nhiều lượt và nhiều JVM forks; lưu điều kiện thử, diễn giải bất định và chỉ áp dụng tối ưu khi toàn pipeline vẫn đúng và thực sự được cải thiện.**
