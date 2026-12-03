# Mục tiêu và giới hạn của tối ưu trước hoặc trong khi chạy

Một chương trình có thể chạy đúng nhưng vẫn dùng quá nhiều thời gian, bộ nhớ, CPU, băng thông hoặc năng lượng. Tối ưu mã và runtime tìm cách giảm chi phí đó hoặc cải thiện khả năng đáp ứng khi tải tăng. Tuy nhiên, “nhanh hơn” không phải mục tiêu duy nhất: một thay đổi có thể giảm thời gian xử lý trung bình nhưng làm tăng độ trễ ở phân vị cao, giảm CPU nhưng tăng bộ nhớ, hoặc cải thiện hiệu năng một máy nhưng làm giảm tính portable trên các nền tảng khác.

Tối ưu có thể được thực hiện **trước khi chạy**, như chọn thuật toán, thay đổi cấu trúc dữ liệu, compiler optimization, link-time optimization hoặc biên dịch AOT; cũng có thể diễn ra **trong khi chạy**, như profiling, JIT compilation, caching, specialization và điều chỉnh tài nguyên theo tải thực tế. Mỗi cách đều có chi phí, giả định và giới hạn riêng. Một tối ưu chỉ có giá trị khi cải thiện mục tiêu đã đo mà vẫn giữ đúng hành vi cần bảo toàn.

Trong module **RUNTIME_FUNDAMENTALS**, bài này xem tối ưu ở cấp chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các kỹ thuật có thể được triển khai bởi compiler, linker, VM, runtime, hệ điều hành hoặc chính ứng dụng; điều quan trọng là hiểu chúng tác động ở giai đoạn nào và bảo đảm nào cần được giữ.

## 1. Tối ưu mã là gì?

### 1.1. Giảm chi phí để đạt cùng mục tiêu

**Code optimization** là quá trình thay đổi cách biểu diễn, tổ chức hoặc thực thi chương trình để đạt một mục tiêu tốt hơn trong những điều kiện đã xác định, đồng thời giữ các hành vi mà hệ thống yêu cầu.

Chi phí có thể gồm:

- Thời gian hoàn thành một thao tác.
- Số request xử lý được trong một đơn vị thời gian.
- CPU time và số instruction.
- Dung lượng RAM hoặc native memory.
- Số lần cấp phát và thu hồi bộ nhớ.
- I/O, network traffic và số lần truy cập storage.
- Thời gian khởi động và thời gian warm-up.
- Năng lượng, nhiệt và chi phí hạ tầng.
- Tài nguyên bị giữ khi tải thấp hoặc khi chờ.

Tối ưu không nhất thiết làm mã nguồn ngắn hơn. Một thay đổi có thể thêm cache, index hoặc metadata để giảm chi phí xử lý về sau.

### 1.2. Tối ưu khác với sửa lỗi

Sửa lỗi nhằm khôi phục hành vi đúng theo yêu cầu. Tối ưu nhằm cải thiện một thuộc tính như latency, throughput hoặc resource usage trong khi vẫn giữ tính đúng đắn.

Hai hoạt động có thể liên quan: sửa một thuật toán lặp thừa vừa loại bỏ lỗi vừa cải thiện hiệu năng. Nhưng một thay đổi chỉ nhanh hơn trong test mà làm sai kết quả không phải là tối ưu hợp lệ.

### 1.3. Tối ưu có thể ở nhiều tầng

| Tầng | Ví dụ |
|---|---|
| Thuật toán | Giảm độ phức tạp từ duyệt lặp nhiều lần sang dùng index |
| Cấu trúc dữ liệu | Chọn hash table, tree, array hoặc cache phù hợp |
| Compiler | Constant folding, dead-code elimination, vectorization |
| Linker/build | Link-time optimization, profile-guided optimization |
| Runtime/VM | JIT, tiered compilation, adaptive specialization |
| Bộ nhớ | Giảm allocation, cải thiện locality, quản lý cache |
| I/O và network | Batching, buffering, connection reuse |
| Hệ thống | Tuning thread pool, scheduler, quota và resource limits |
| Kiến trúc ứng dụng | Giảm round trip, tách workload, dùng asynchronous processing |

Một bottleneck ở tầng cao có thể khiến tối ưu ở tầng thấp gần như không tạo khác biệt. Cần xác định đúng tầng đang giới hạn hệ thống.

### 1.4. Tối ưu cục bộ và tối ưu toàn hệ thống

Một hàm chạy nhanh hơn chưa chắc làm request nhanh hơn nếu request còn phải chờ database, network hoặc queue. Tối ưu cục bộ có thể làm tăng áp lực ở thành phần khác.

Ví dụ, tăng số worker giúp CPU bận hơn nhưng có thể làm database connection pool quá tải. Hiệu năng cần được đánh giá theo đường đi hoàn chỉnh của workload.

## 2. Tối ưu trước khi chạy và trong khi chạy

### 2.1. Tối ưu trước khi chạy

Tối ưu trước khi chạy được thực hiện ở thiết kế, build, link hoặc chuẩn bị artifact:

- Chọn thuật toán và cấu trúc dữ liệu.
- Loại bỏ công việc có thể tính trước.
- Compiler optimization.
- Static linking hoặc link-time optimization.
- Ahead-of-time compilation.
- Profile-guided optimization dựa trên dữ liệu thu thập từ lần chạy trước.
- Sắp xếp dữ liệu hoặc mã để cải thiện locality.

Những thay đổi này có thể làm artifact nhanh hơn trước khi process bắt đầu. Chúng thường dựa vào thông tin đã biết ở thời điểm build.

### 2.2. Tối ưu trong khi chạy

Runtime có thể quan sát hành vi thực tế rồi điều chỉnh:

- JIT compilation cho đoạn mã nóng.
- Tiered compilation từ interpreter hoặc mã đơn giản sang mã tối ưu hơn.
- Specialization theo kiểu dữ liệu hoặc trạng thái thường gặp.
- Inline cache và deoptimization.
- Caching kết quả hoặc dữ liệu đã tính.
- Điều chỉnh kích thước batch, worker pool hoặc concurrency.
- Garbage collection và heap sizing thích nghi.
- Adaptive query plan hoặc scheduling.

Runtime optimization có thể phản ứng với workload thật, nhưng phải trả chi phí quan sát, lưu profile, biên dịch hoặc duy trì cache.

### 2.3. Các giai đoạn có thể kết hợp

~~~text
Thiết kế / Source
       │
       ▼
Build-time optimization
       │
       ▼
Link / AOT / PGO
       │
       ▼
Artifact được triển khai
       │
       ▼
Startup / Load
       │
       ▼
Interpreter hoặc mã khởi đầu
       │
       ▼
Runtime profiling
       │
       ▼
JIT / specialization / cache
       │
       ▼
Steady-state execution
~~~

Một chương trình có thể dùng nhiều giai đoạn cùng lúc. Ví dụ, AOT biên dịch phần khởi động, interpreter xử lý code ít dùng và JIT tối ưu các hot path.

### 2.4. Không phải mọi runtime đều có JIT

Runtime có thể chỉ thực thi native code đã build, hoặc dùng interpreter, hoặc kết hợp nhiều cơ chế. Tối ưu trong khi chạy không đồng nghĩa phải biên dịch mã động; cache, batching, scheduling và resource adaptation cũng là runtime optimization.

## 3. Xác định mục tiêu tối ưu

### 3.1. Latency

**Latency** là thời gian từ khi một thao tác bắt đầu đến khi có kết quả theo mốc đo đã định nghĩa. Ví dụ:

- Thời gian phản hồi một request.
- Thời gian mở một ứng dụng.
- Thời gian hoàn thành một job.
- Thời gian từ khi nhận event đến khi xử lý xong.

Cần nói rõ latency đo ở đâu: client end-to-end, server handler, queue wait hay một hàm riêng. Các con số này không thể thay thế nhau.

### 3.2. Throughput

**Throughput** là lượng công việc hoàn thành trong một đơn vị thời gian, ví dụ request/giây, message/giây hoặc bản ghi/giây.

Tăng throughput có thể cần batching, concurrency hoặc giảm overhead trên mỗi thao tác. Nhưng tăng concurrency quá mức có thể làm queue, lock hoặc dependency bão hòa và khiến latency tăng.

### 3.3. Resource efficiency

Hiệu quả tài nguyên xem hệ thống dùng bao nhiêu CPU, memory, storage, network hoặc năng lượng để hoàn thành một lượng công việc.

Ví dụ, hai phiên bản cùng xử lý 10.000 request có thể có throughput tương đương nhưng một phiên bản dùng ít CPU hơn hoặc giữ ít memory hơn.

### 3.4. Startup và time-to-ready

Một ứng dụng có thể cần tối ưu:

- Thời gian từ process start đến khi mở listener.
- Thời gian đến khi readiness thành true.
- Thời gian load dependency.
- Thời gian parse và verify artifact.
- Thời gian JIT warm-up.

Đối với công cụ chạy ngắn hoặc serverless workload, startup có thể quan trọng hơn steady-state throughput.

### 3.5. Tail latency

Latency trung bình có thể che giấu một nhóm request rất chậm. Phân vị như P50, P95 và P99 giúp hiểu phần đuôi phân phối:

- P50: một nửa request có latency không vượt quá giá trị này.
- P95: 95% request có latency không vượt quá giá trị này.
- P99: 99% request có latency không vượt quá giá trị này.

Một tối ưu giảm P50 nhưng làm P99 tăng có thể gây trải nghiệm tệ hơn cho nhóm người dùng chịu độ trễ cao.

### 3.6. Mục tiêu có thể xung đột

| Mục tiêu | Có thể đánh đổi với |
|---|---|
| Latency thấp | CPU/memory cao hơn để giữ cache hoặc tăng concurrency |
| Throughput cao | Tail latency và fairness |
| Startup nhanh | Warm-up và steady-state performance |
| Memory thấp | CPU cao hơn do tính lại hoặc đọc lại dữ liệu |
| CPU thấp | I/O hoặc memory usage cao hơn |
| Tính portable | Tối ưu đặc thù cho một kiến trúc |
| Năng lượng thấp | Thời gian hoàn thành dài hơn |
| Chi phí thấp | Headroom và khả năng chịu burst |

Trước khi tối ưu, cần chọn mục tiêu chính, các ràng buộc không được vi phạm và cách đo thành công.

## 4. Giới hạn và ràng buộc của tối ưu

### 4.1. Giữ đúng hành vi quan sát được

Tối ưu phải bảo toàn những hành vi mà contract yêu cầu:

- Giá trị và trạng thái kết quả.
- Thứ tự side effect có ý nghĩa.
- Quy tắc đồng bộ và visibility.
- Quyền truy cập và kiểm tra bảo mật.
- Error handling và cancellation semantics.
- Durability hoặc atomicity đã cam kết.
- Hành vi giao thức và tương thích dữ liệu.

Một phép biến đổi chỉ hợp lệ khi không phá những bảo đảm này trong điều kiện chương trình được phép chạy.

### 4.2. Correctness là ràng buộc cứng

Không nên đánh đổi tính đúng đắn để lấy một con số benchmark đẹp hơn. Nếu tối ưu làm thay đổi độ chính xác số học, thứ tự cập nhật, tính công bằng hoặc thời điểm side effect, phải xác định thay đổi đó có được nghiệp vụ và contract chấp nhận không.

### 4.3. Không phải mọi hành vi tình cờ đều cần được giữ

Một chương trình có thể vô tình phụ thuộc vào thứ tự scheduler hoặc layout nội bộ không được bảo đảm. Tối ưu có thể làm hành vi tình cờ đó thay đổi. Điều cần giữ là contract và yêu cầu hợp lệ, không phải mọi biểu hiện ngẫu nhiên của một build cụ thể.

Tuy nhiên, trước khi thay đổi một hành vi đang được người dùng hoặc thành phần khác dựa vào, cần xác minh xem nó có thực sự nằm ngoài contract hay đã trở thành một cam kết thực tế của hệ thống.

### 4.4. Giới hạn tài nguyên

Một tối ưu dùng cache lớn có thể giảm CPU nhưng vượt memory limit. JIT có thể tăng code cache và native memory. Batching có thể tăng buffer và thời gian giữ dữ liệu.

Tối ưu phải hoạt động trong resource budget của môi trường triển khai, kể cả khi tải tăng hoặc nhiều instance chạy cùng lúc.

### 4.5. Maintainability và complexity

Một kỹ thuật tăng hiệu năng nhưng làm code khó hiểu, khó debug và dễ sai có thể tạo chi phí bảo trì lớn. Cần cân nhắc mức cải thiện thực tế so với độ phức tạp và rủi ro mới.

### 4.6. Portability và compatibility

Tối ưu đặc thù CPU, instruction extension, filesystem hoặc scheduler có thể không chạy hoặc không hiệu quả trên nền tảng khác. Cần có kiểm tra capability, fallback hoặc artifact riêng cho target phù hợp.

### 4.7. Security

Tối ưu không được bỏ qua validation, authorization, bounds check hoặc isolation chỉ để giảm vài phép kiểm tra. Một số workload nhạy cảm còn cần constant-time behavior để tránh rò rỉ thông tin qua timing.

## 5. Hiểu bottleneck trước khi tối ưu

### 5.1. Bottleneck là gì?

**Bottleneck** là thành phần hoặc tài nguyên đang giới hạn hiệu năng của đường xử lý. Nó có thể là:

- CPU execution.
- Memory bandwidth hoặc cache miss.
- Disk/network I/O.
- Database hoặc service ngoài.
- Lock contention.
- Queueing và scheduler.
- Garbage collection hoặc allocation pressure.
- Rate limit hoặc quota.

Nếu bottleneck là database, tối ưu một vòng lặp CPU nhỏ trong client thường không cải thiện end-to-end latency đáng kể.

### 5.2. Tổng thời gian gồm nhiều thành phần

Một request có thể mất thời gian ở nhiều giai đoạn:

~~~text
Total latency
  = queue wait
  + application processing
  + dependency calls
  + serialization
  + network transfer
  + response handling
~~~

Đây là mô hình phân rã khái niệm; một số giai đoạn có thể chồng lấp khi thực thi bất đồng bộ. Không nên cộng các span chồng lấp như thể chúng luôn nối tiếp.

### 5.3. CPU-bound và I/O-bound

- **CPU-bound:** thời gian chủ yếu tiêu tốn cho tính toán.
- **I/O-bound:** thời gian chủ yếu chờ disk, network, database hoặc thiết bị.

Tăng worker có thể giúp CPU-bound workload đến một giới hạn, nhưng với I/O-bound workload có thể chỉ tăng số thao tác chờ và làm dependency quá tải.

### 5.4. Amdahl's Law

Amdahl's Law mô tả giới hạn tăng tốc khi chỉ một phần công việc được cải thiện hoặc song song hóa.

\[
Speedup = \frac{1}{(1-p) + \frac{p}{s}}
\]

Trong đó:

- \(p\) là phần thời gian có thể được cải thiện.
- \(s\) là mức tăng tốc của phần đó.
- \(1-p\) là phần không thay đổi.

Nếu chỉ tối ưu một đoạn chiếm tỷ lệ nhỏ tổng thời gian, mức tăng tốc toàn hệ thống sẽ bị giới hạn dù đoạn đó nhanh lên rất nhiều.

### 5.5. Queueing và concurrency

Khi arrival rate tiến gần khả năng phục vụ tối đa, thời gian chờ có thể tăng nhanh. Tăng concurrency không luôn làm throughput tăng nếu thành phần phía sau đã bão hòa.

Một mô hình đơn giản là Little's Law:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc trung bình trong hệ thống, \(\lambda\) là throughput/arrival rate ổn định và \(W\) là thời gian trung bình trong hệ thống. Nếu throughput giữ nguyên mà latency tăng, số công việc đang chờ hoặc đang xử lý có thể tăng.

### 5.6. Profile trước khi thay đổi

Profiler, tracing, metrics và sampling giúp xác định:

- Hàm hoặc đoạn mã tốn CPU.
- Allocation hotspot.
- Lock contention.
- Queue wait.
- I/O wait.
- Cache miss hoặc memory bandwidth pressure.
- Dependency call chiếm nhiều thời gian.

Profiler cũng có overhead và có thể thay đổi timing. Cần hiểu loại profiling đang dùng và đối chiếu bằng nhiều lần đo.

## 6. Đo lường hiệu năng có kiểm soát

### 6.1. Thiết lập baseline

Trước khi tối ưu, ghi lại baseline:

- Phiên bản binary/runtime.
- Cấu hình và feature flags.
- Hardware, OS và resource limits.
- Workload và dữ liệu đầu vào.
- Latency distribution.
- Throughput.
- CPU, memory, I/O và network usage.
- Error rate và kết quả nghiệp vụ.

Không có baseline thì khó xác định thay đổi thực sự cải thiện hay chỉ làm số liệu dao động.

### 6.2. Benchmark phải đại diện workload

Microbenchmark đo một thao tác nhỏ có thể hữu ích để so sánh implementation, nhưng không đại diện cho toàn hệ thống nếu production có queue, network, lock hoặc dependency.

Nên có:

- Microbenchmark cho đoạn mã nghi vấn.
- Component benchmark cho một service hoặc module.
- End-to-end benchmark cho đường đi người dùng.
- Load/stress test cho tải và giới hạn.

### 6.3. Cold, warm-up và steady state

Với runtime có cache hoặc JIT, cần phân biệt:

- Cold start: cache và profile chưa có.
- First-use: lần đầu load hoặc gọi tính năng.
- Warm-up: runtime thu thập profile, compile hoặc lấp cache.
- Steady state: workload và runtime behavior tương đối ổn định.

Đo một lần duy nhất có thể trộn lẫn các giai đoạn này và dẫn đến kết luận sai.

### 6.4. Lặp lại và kiểm soát nhiễu

Kết quả benchmark có thể bị ảnh hưởng bởi:

- CPU frequency scaling và thermal throttling.
- Tiến trình khác trên máy.
- OS page cache.
- Network variability.
- GC/JIT timing.
- Background maintenance.
- Data set và cache state.

Nên chạy nhiều lần, ghi nhận phân phối và tránh chỉ báo một con số tốt nhất.

### 6.5. Đo cùng một workload

Khi so sánh hai phiên bản, cần giữ đầu vào, concurrency, cache state, thời gian chạy và điều kiện môi trường đủ tương đương. Nếu thay đổi workload, không thể quy toàn bộ chênh lệch cho tối ưu mã.

### 6.6. Theo dõi correctness song song với performance

Benchmark phải xác minh output, invariant, side effect và error behavior. Một phiên bản nhanh hơn vì bỏ qua một phần công việc hoặc trả kết quả thiếu là kết quả không hợp lệ.

## 7. Tối ưu trước khi chạy: thuật toán và cấu trúc dữ liệu

### 7.1. Chọn thuật toán trước khi tinh chỉnh instruction

Thay đổi thuật toán thường đem lại cải thiện lớn hơn micro-optimization.

Ví dụ, nếu chương trình tìm một phần tử bằng cách duyệt toàn bộ danh sách nhiều lần, tạo index phù hợp có thể giảm số lần tìm kiếm. Đổi lại, index cần memory và chi phí cập nhật khi dữ liệu thay đổi.

### 7.2. Độ phức tạp không phải toàn bộ hiệu năng

Big-O mô tả xu hướng tăng chi phí theo kích thước input, nhưng không phản ánh đầy đủ:

- Constant factor.
- Memory locality.
- Allocation.
- Branch behavior.
- I/O.
- Phân phối dữ liệu thực tế.

Một thuật toán có độ phức tạp tốt hơn vẫn có thể chậm hơn với input nhỏ hoặc workload đặc thù.

### 7.3. Data layout

Layout dữ liệu ảnh hưởng locality và lượng dữ liệu CPU phải tải. Cấu trúc dữ liệu liên tục trong memory có thể tận dụng cache tốt hơn cấu trúc nhiều pointer rời rạc, nhưng lựa chọn phù hợp phụ thuộc kiểu truy cập và thao tác cập nhật.

### 7.4. Precomputation

Nếu một giá trị không đổi theo lần chạy hoặc chỉ thay đổi hiếm, có thể tính trước khi chương trình chạy:

- Bảng tra cứu.
- Regex hoặc query plan đã chuẩn bị.
- Metadata được sinh trong build.
- Resource được nén hoặc chuyển đổi trước.
- Lookup table cho một tập giá trị hữu hạn.

Precomputation giảm chi phí runtime nhưng có thể tăng artifact size, thời gian build hoặc yêu cầu đồng bộ khi dữ liệu gốc thay đổi.

### 7.5. Trade-off của cấu trúc dữ liệu

| Cấu trúc/chiến lược | Có thể cải thiện | Chi phí hoặc giới hạn |
|---|---|---|
| Hash index | Lookup trung bình nhanh | Memory, hash cost, resize và collision |
| Sorted array | Search tốt, locality tốt | Insert/delete có thể tốn kém |
| Tree index | Lookup/update có thứ tự | Pointer overhead và allocation |
| Cache | Tránh tính lại hoặc truy cập lại | Invalidation, memory và stale data |
| Precomputed table | Tra cứu nhanh | Build/storage size và cập nhật |
| Compact representation | Giảm memory/bandwidth | Decode hoặc truy cập phức tạp hơn |

## 8. Compiler optimization trước khi chạy

### 8.1. Compiler tối ưu dựa trên semantics

Compiler có thể biến đổi mã để giảm công việc, tận dụng instruction hoặc cải thiện register usage. Các biến đổi hợp lệ phải tuân theo semantics và các quy tắc của target/runtime.

Compiler không thể tùy ý thay đổi mọi hành vi quan sát được. Những giới hạn như I/O, synchronization, exception, memory visibility và side effect ảnh hưởng phép biến đổi được phép.

### 8.2. Constant folding

**Constant folding** tính trước biểu thức có giá trị không đổi:

~~~text
Trước:
  result = (12 * 8) + 4

Sau:
  result = 100
~~~

Điều này loại bỏ phép tính runtime nếu kết quả và semantics được bảo toàn.

### 8.3. Dead-code elimination

**Dead-code elimination** loại bỏ phép tính hoặc đoạn mã không ảnh hưởng đến kết quả quan sát được theo contract.

Một thao tác có side effect, có thể ném lỗi hoặc ảnh hưởng synchronization không thể bị loại bỏ chỉ vì giá trị trả về không được dùng.

### 8.4. Inlining

Inlining thay lời gọi hàm bằng phần thân hàm tại vị trí gọi. Nó có thể giảm call overhead và giúp compiler tối ưu xuyên qua ranh giới hàm.

Nhưng inlining có thể:

- Tăng kích thước mã.
- Làm instruction cache kém hiệu quả.
- Tăng thời gian compile.
- Tạo code bloat nếu áp dụng quá rộng.

### 8.5. Loop optimization

Compiler có thể thực hiện loop unrolling, loop invariant code motion, vectorization hoặc biến đổi khác khi semantics cho phép.

Loop unrolling giảm overhead điều khiển nhưng tăng code size. Vectorization xử lý nhiều phần tử cùng lúc nhưng phụ thuộc dữ liệu, alignment và instruction support.

### 8.6. Register allocation

Compiler phân bổ giá trị vào CPU registers để giảm truy cập memory. Khi thiếu register, giá trị có thể bị spill ra stack hoặc memory.

Register allocation ảnh hưởng hiệu năng nhưng cũng phải tuân theo calling convention và ABI tại các boundary.

### 8.7. Link-time optimization

**Link-time optimization (LTO)** cho phép compiler/linker tối ưu qua nhiều đơn vị biên dịch khi có đủ thông tin. Nó có thể hỗ trợ inlining xuyên module, loại bỏ mã không cần hoặc cải thiện phân tích dependency.

LTO có thể tăng thời gian build và yêu cầu artifact/intermediate metadata tương thích giữa các bước build.

### 8.8. Profile-guided optimization

**Profile-guided optimization (PGO)** dùng profile từ workload đại diện để hướng dẫn compiler:

- Nhánh nào thường được chọn.
- Hàm nào được gọi thường xuyên.
- Call target nào phổ biến.
- Code nào có thể được đặt gần nhau.

Profile không đại diện hoặc đã cũ có thể khiến tối ưu lệch khỏi workload hiện tại. PGO cần quy trình thu thập, versioning và cập nhật profile.

## 9. AOT và tối ưu trong giai đoạn build

### 9.1. Ahead-of-time compilation

AOT biên dịch mã trước khi chương trình chạy. Nó có thể giảm chi phí JIT lúc startup và tạo artifact phù hợp target cụ thể.

### 9.2. Target-specific optimization

Compiler có thể tạo mã dùng instruction extension hoặc đặc tính của một CPU target. Điều này có thể tăng tốc nhưng làm binary không chạy trên CPU thiếu capability đó.

Cần khai báo target baseline, kiểm tra capability hoặc phát hành nhiều artifact cho các nhóm phần cứng khác nhau.

### 9.3. Build configuration

Build có thể tạo các artifact khác nhau:

- Debug với metadata và kiểm tra bổ sung.
- Release với tối ưu hóa.
- Instrumented build để profiling.
- Sanitizer build để phát hiện một số lỗi.
- AOT artifact cho platform cụ thể.

Không nên so sánh debug và release rồi quy toàn bộ khác biệt cho một thay đổi code nếu build configuration cũng khác.

### 9.4. Reproducibility

Để tái tạo hiệu năng và hành vi, cần kiểm soát compiler version, flags, dependency, target, profile và build environment. Artifact không tái tạo được khiến việc so sánh hoặc rollback khó tin cậy.

## 10. Tối ưu trong khi chạy: profiling và adaptive execution

### 10.1. Runtime profiling

Runtime có thể đếm số lần gọi, đo thời gian, lấy mẫu stack hoặc theo dõi branch/type để hiểu workload thực tế.

Profile giúp xác định hot path và đưa ra quyết định tối ưu, nhưng việc thu thập profile có overhead. Một số runtime dùng sampling để giảm chi phí.

### 10.2. Tiered execution

Runtime có thể bắt đầu bằng cách thực thi rẻ để giảm startup, sau đó chuyển code nóng sang phiên bản tối ưu hơn:

~~~text
First execution
      │
      ▼
Interpreter / baseline code
      │
      ▼
Collect profile
      │
      ▼
Hotness threshold reached
      │
      ▼
Optimizing compiler
      │
      ▼
Optimized code
~~~

Tiering cân bằng thời gian khởi động và steady-state performance. Ngưỡng chuyển tier quá thấp có thể compile code ít dùng; quá cao có thể bỏ lỡ lợi ích tối ưu.

### 10.3. Specialization

Runtime có thể tối ưu một đường chạy dựa trên dữ liệu quan sát, ví dụ một call site thường nhận cùng một loại object hoặc một cấu hình thường có cùng giá trị.

Specialization cần guard để kiểm tra giả định còn đúng. Nếu không, code tối ưu có thể xử lý sai khi dữ liệu thay đổi.

### 10.4. Deoptimization

Khi giả định của code tối ưu không còn đúng, runtime có thể chuyển về đường thực thi tổng quát hơn hoặc tái biên dịch. Quá trình này gọi là **deoptimization** trong các VM có cơ chế đó.

Deoptimization cần khôi phục trạng thái chương trình tương đương tại điểm chuyển, kể cả local value, stack/frame và exception state theo contract.

### 10.5. Adaptive tuning

Runtime hoặc ứng dụng có thể điều chỉnh:

- Kích thước batch.
- Số worker.
- Cache size.
- Prefetch depth.
- GC threshold.
- Connection pool.
- Mức concurrency.

Điều chỉnh cần giới hạn và có hysteresis hoặc smoothing phù hợp để tránh thay đổi liên tục khi metric dao động.

## 11. Caching và memoization

### 11.1. Caching

Cache giữ dữ liệu hoặc kết quả đã tính để tránh thực hiện lại công việc tốn kém. Cache có thể nằm trong RAM, disk, process-local hoặc dịch vụ riêng.

### 11.2. Cache hit và miss

- **Hit:** dữ liệu cần dùng đã có trong cache.
- **Miss:** phải lấy hoặc tính lại từ nguồn.

Cache hiệu quả khi hit rate đủ cao và chi phí lookup thấp hơn chi phí tính lại/lấy từ nguồn.

### 11.3. Invalidation

Cache có thể trở nên stale khi dữ liệu nguồn thay đổi. Cần quy tắc:

- TTL.
- Version hoặc generation.
- Explicit invalidation.
- Write-through hoặc write-behind.
- Revalidation.
- Cache key gắn với mọi input ảnh hưởng kết quả.

Cache invalidation sai có thể tạo lỗi correctness, không chỉ lỗi hiệu năng.

### 11.4. Memoization

Memoization lưu kết quả của phép tính theo input để dùng lại. Nó phù hợp khi phép tính lặp lại cùng input và kết quả không phụ thuộc trạng thái ẩn thay đổi.

Nếu kết quả phụ thuộc thời gian, quyền, locale, dữ liệu bên ngoài hoặc side effect, cache key và validity cần phản ánh các yếu tố đó.

### 11.5. Cache stampede

Khi một cache entry hết hạn, nhiều request có thể cùng tính lại một giá trị đắt tiền. Có thể dùng single-flight, refresh trước hạn, jitter TTL hoặc giới hạn concurrency để tránh stampede.

### 11.6. Cache có chi phí

Cache dùng memory, tăng độ phức tạp, cần eviction và có thể gây áp lực GC. Cache lớn có thể làm giảm memory locality hoặc vượt resource limit. Không phải dữ liệu nào cũng đáng cache.

## 12. Tối ưu memory

### 12.1. Giảm allocation

Allocation thường xuyên có thể tạo overhead cấp phát, tăng GC pressure hoặc phân mảnh memory. Có thể giảm bằng cách:

- Tái sử dụng buffer khi lifetime và ownership rõ.
- Dùng object pooling có giới hạn.
- Tránh tạo object trung gian không cần thiết.
- Dùng representation gọn hơn.
- Batch xử lý thay vì tạo nhiều object nhỏ.

Pooling không luôn nhanh hơn: nó có thể giữ memory lâu, tăng contention và làm object cũ sống lâu hơn.

### 12.2. Locality

CPU cache hoạt động hiệu quả hơn khi dữ liệu được truy cập có locality. Data layout và access pattern có thể ảnh hưởng cache miss, memory bandwidth và latency.

### 12.3. Memory footprint và working set

Working set là tập dữ liệu đang được dùng tích cực. Nếu working set vượt xa cache hoặc RAM khả dụng, hệ thống có thể tăng cache miss, paging hoặc swap.

Giảm memory footprint có thể cải thiện hiệu năng dù số instruction không đổi.

### 12.4. Garbage collection

Runtime có GC có thể điều chỉnh heap và collection policy. Giảm allocation hoặc object lifetime có thể giảm collection pressure. Nhưng ép GC quá thường xuyên hoặc đặt heap quá nhỏ có thể làm pause và CPU tăng.

Không nên chỉ nhìn heap size; native memory, code cache, thread stack và memory mapping cũng cần được tính.

### 12.5. Memory pooling và lifetime

Pool hoặc arena có thể giảm chi phí allocation nếu nhiều object có lifetime tương tự. Tuy nhiên, cần đảm bảo không dùng object sau khi trả về pool, không chia sẻ buffer đồng thời ngoài contract và không giữ dữ liệu nhạy cảm lâu hơn cần thiết.

## 13. Tối ưu CPU và concurrency

### 13.1. Giảm công việc trước khi tăng thread

Tăng số worker không sửa được thuật toán lặp thừa hoặc công việc không cần thiết. Trước hết cần giảm lượng công việc thực sự phải làm.

### 13.2. Parallelism

Một tác vụ có thể được chia thành phần độc lập để chạy song song. Lợi ích bị giới hạn bởi:

- Phần tuần tự.
- Chi phí chia và gom việc.
- Synchronization.
- Memory bandwidth.
- Resource contention.
- Load imbalance.

### 13.3. Lock contention

Nếu nhiều thread tranh cùng một lock, tăng thread có thể làm throughput giảm. Có thể cân nhắc:

- Giảm critical section.
- Tách lock theo dữ liệu.
- Dùng immutable snapshot.
- Gom cập nhật theo batch.
- Dùng queue/actor ownership.

Không nên thay lock bằng atomic một cách máy móc nếu invariant cần nhiều thao tác được cập nhật nguyên tử cùng nhau.

### 13.4. False sharing

Trong một số kiến trúc cache-coherent, các biến độc lập nhưng nằm cùng cache line có thể gây cache line ping-pong khi nhiều core ghi đồng thời. Đây là false sharing.

Padding hoặc thay đổi layout có thể giảm hiện tượng, nhưng làm tăng memory footprint và phụ thuộc kiến trúc. Cần profiler hoặc hardware counter xác nhận trước khi thay đổi.

### 13.5. Vectorization

Vectorization xử lý nhiều phần tử trong một instruction vector hoặc một nhóm operation. Nó hiệu quả với workload dữ liệu độc lập, nhưng có thể bị giới hạn bởi alignment, branch, data dependency hoặc memory bandwidth.

### 13.6. Fairness và tail latency

Ưu tiên throughput có thể làm một số task chờ quá lâu. Scheduling, batching hoặc worker allocation cần cân bằng fairness, deadline và tail latency.

## 14. Tối ưu I/O và network

### 14.1. Buffering

Buffering gom nhiều thao tác nhỏ thành thao tác lớn hơn, giảm số lần gọi system API hoặc round trip. Đổi lại, dữ liệu có thể được giữ trong memory và chưa được chuyển ngay đến đích.

### 14.2. Batching

Batching giảm overhead trên mỗi item nhưng có thể tăng thời gian chờ để batch đủ lớn. Cần giới hạn theo cả kích thước batch và thời gian chờ.

### 14.3. Connection reuse

Giữ kết nối dùng lại có thể tránh chi phí handshake, setup và authentication. Nhưng connection pool cần giới hạn để không làm quá tải server hoặc giữ kết nối chết quá lâu.

### 14.4. Compression

Nén giảm bytes truyền hoặc lưu trữ nhưng tốn CPU và memory. Nếu bottleneck là network, compression có thể có ích; nếu bottleneck là CPU, nó có thể làm hệ thống chậm hơn.

### 14.5. Asynchronous I/O

Asynchronous I/O giúp thread không phải chờ blocking operation trong một số mô hình. Nó có thể tăng concurrency và giảm số thread, nhưng thêm overhead quản lý callback/task, cancellation và backpressure.

### 14.6. Không tối ưu bằng cách bỏ kiểm tra cần thiết

Giảm validation, checksum, authorization hoặc durability để tăng tốc có thể phá correctness và security. Chỉ được giảm bước khi contract và yêu cầu nghiệp vụ cho phép rõ ràng.

## 15. Startup, warm-up và steady-state

### 15.1. Startup optimization

Các cách giảm startup:

- Lazy initialization cho dependency không bắt buộc.
- Precompute hoặc cache metadata.
- Giảm dependency graph.
- Tránh công việc đồng bộ không cần thiết.
- Dùng AOT hoặc baseline code.
- Khởi tạo song song những thành phần độc lập.

Lazy initialization có thể chuyển lỗi sang request đầu tiên; cần xác định readiness và error handling phù hợp.

### 15.2. Warm-up

JIT, cache, connection pool và runtime profile có thể cần thời gian để ổn định. Warm-up giúp đưa hệ thống đến trạng thái gần steady-state trước khi đo hoặc nhận tải đầy đủ.

Warm-up phải đại diện workload. Nếu warm-up bằng dữ liệu khác production, profile và cache có thể không hữu ích hoặc thậm chí gây lệch.

### 15.3. Cold start và serverless

Với workload ngắn hoặc instance thường xuyên bị tạo mới, cold start chiếm tỷ lệ lớn tổng thời gian. Một tối ưu tăng steady-state throughput nhưng tăng startup đáng kể có thể không phù hợp.

### 15.4. Readiness và rollout

Instance mới không nên nhận traffic trước khi các dependency bắt buộc và phần warm-up cần thiết đạt trạng thái sẵn sàng. Nhưng chờ warm-up quá lâu có thể làm rollout chậm. Cần cân bằng readiness, capacity và thời gian triển khai.

## 16. Runtime optimization như một vòng phản hồi

### 16.1. Quan sát, quyết định và điều chỉnh

Một runtime thích nghi có thể hoạt động như vòng phản hồi:

~~~text
Workload
   │
   ▼
Collect profile / metrics
   │
   ▼
Evaluate threshold / policy
   │
   ▼
Choose optimization
   │
   ▼
Apply JIT / cache / resource tuning
   │
   ▼
Measure new behavior
   │
   └──────────────► feedback
~~~

### 16.2. Feedback có độ trễ

Profile có thể phản ánh workload cũ. Khi workload đổi nhanh, runtime có thể tối ưu theo dữ liệu đã lỗi thời. Một ngưỡng compile hoặc cache update có thể đến sau khi hot path đã biến mất.

### 16.3. Oscillation

Nếu runtime tăng concurrency khi queue tăng rồi giảm ngay khi queue giảm, hệ thống có thể dao động liên tục. Smoothing, hysteresis, cooldown và giới hạn tốc độ thay đổi giúp tránh oscillation.

### 16.4. Optimization overhead

Thu thập profile, JIT compile, cache refresh và rebalance đều tiêu thụ tài nguyên. Cần tính chi phí này vào tổng performance, đặc biệt khi workload ngắn hoặc tải đã cao.

### 16.5. Profile không đại diện

Một profile từ môi trường staging có thể không đại diện production. Dữ liệu, phân phối request, hardware và concurrency khác nhau có thể dẫn đến quyết định tối ưu không phù hợp.

## 17. Security, privacy và tính ổn định

### 17.1. Constant-time behavior

Với thao tác xử lý secret, thời gian thực thi có thể tiết lộ thông tin nếu phụ thuộc dữ liệu nhạy cảm. Một số hệ thống cần thuật toán constant-time hoặc kiểm soát side channel.

Tối ưu thông thường có thể làm thay đổi branch, memory access hoặc timing. Với code nhạy cảm, cần dùng implementation đã được thiết kế và kiểm tra cho mục tiêu bảo mật.

### 17.2. JIT và executable memory

JIT cần tạo hoặc sửa native code. Điều này có thể liên quan đến quyền memory, code signing, W^X policy và bảo vệ chống code injection. Một môi trường hạn chế dynamic code có thể cần AOT hoặc cơ chế được hệ điều hành cho phép.

### 17.3. Cache dữ liệu nhạy cảm

Cache có thể kéo dài thời gian tồn tại của dữ liệu nhạy cảm. Cần giới hạn quyền truy cập, retention, invalidation và xử lý khi logout hoặc revoke credential.

### 17.4. Optimization không được bỏ qua audit

Gộp hoặc bỏ qua thao tác có thể làm mất audit event hoặc dấu vết cần thiết. Nếu log/audit là một phần contract, tối ưu phải giữ semantics đó.

### 17.5. Determinism

Một số hệ thống cần kết quả tái lập, ví dụ kiểm toán, mô phỏng hoặc xử lý phân tán có kiểm soát. Tối ưu song song, randomization hoặc floating-point transformation có thể thay đổi thứ tự tính và kết quả số học. Cần xác định mức determinism mà hệ thống yêu cầu.

## 18. Các lỗi tối ưu thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Tối ưu trước khi đo | Tăng complexity mà không cải thiện bottleneck | Thiết lập baseline và profile |
| Chỉ đo một microbenchmark | Kết quả không đại diện end-to-end | Đo component và workload thật |
| Chỉ nhìn latency trung bình | Bỏ qua tail latency | Theo dõi P50/P95/P99 |
| Tăng thread để chữa mọi bottleneck | Contention và dependency overload | Xác định CPU/I/O/lock bottleneck |
| Cache không có invalidation | Trả dữ liệu stale | Version, TTL hoặc explicit invalidation |
| Pool mọi object | Giữ memory lâu và tăng contention | Chỉ pool khi đo được lợi ích |
| JIT quá sớm | Compile overhead và code bloat | Tiering và hotness threshold |
| JIT quá muộn | Bỏ lỡ steady-state benefit | Đo warm-up và điều chỉnh threshold |
| PGO dùng profile cũ | Tối ưu lệch workload | Thu thập profile đại diện và versioning |
| AOT cho target không phù hợp | Binary không chạy trên máy đích | Khai báo target/capability và fallback |
| Tăng batch không giới hạn | Queueing và tail latency tăng | Giới hạn batch size và wait time |
| Bỏ validation để tăng tốc | Security/correctness regression | Tối ưu cách kiểm tra, không bỏ contract |
| Thay lock bằng atomic thiếu phân tích | Race hoặc invariant bị phá | Xác định memory model và invariant |
| Tối ưu một service làm quá tải dependency | Failure lan rộng | Đo toàn đường đi và giới hạn concurrency |
| Không tính startup/warm-up | Trải nghiệm cold start xấu | Đo cold, warm và steady state riêng |
| Không kiểm tra correctness sau tối ưu | Benchmark nhanh nhưng kết quả sai | Test invariant và side effect |

## 19. Quy trình tối ưu có kiểm soát

1. **Định nghĩa mục tiêu.** Latency, throughput, resource, startup, energy hay cost?
2. **Đặt ràng buộc.** Correctness, security, compatibility, fairness và resource budget.
3. **Chọn workload đại diện.** Dữ liệu, concurrency và phân phối request gần thực tế.
4. **Đo baseline.** Ghi cả latency distribution, throughput, CPU, memory, I/O và error rate.
5. **Tìm bottleneck.** Dùng profiler, trace, metric và phân rã thời gian.
6. **Ước lượng tiềm năng.** Xem phần thời gian có thể cải thiện và giới hạn như Amdahl's Law.
7. **Chọn thay đổi nhỏ.** Ưu tiên giải quyết bottleneck có bằng chứng.
8. **Giữ semantics.** Kiểm tra output, side effect, ordering, concurrency và durability.
9. **Đo lại trong cùng điều kiện.** Lặp đủ lần và so sánh phân phối.
10. **Đánh giá trade-off.** Kiểm tra memory, startup, tail latency, energy và complexity.
11. **Triển khai có kiểm soát.** Canary, feature flag hoặc rollout theo nhóm nếu phù hợp.
12. **Theo dõi sau triển khai.** So sánh production metrics và có rollback khi regression.
13. **Ghi lại kết quả.** Lưu giả thuyết, thay đổi, môi trường, số liệu và giới hạn.

## 20. Ví dụ tổng hợp: tối ưu một dịch vụ xử lý request

Một dịch vụ nhận request, phân tích dữ liệu, truy vấn database và trả response. Khi tải tăng, latency P95 cao và CPU cũng tăng.

### 20.1. Baseline

Nhóm vận hành đo:

- Queue wait.
- CPU time trong parsing và transformation.
- Database latency.
- Serialization time.
- P50/P95/P99.
- Throughput và error rate.

Kết quả giả định cho thấy parsing lặp lại và serialization chiếm phần CPU đáng kể; database latency tương đối ổn định.

### 20.2. Tối ưu trước khi chạy

Nhóm thay cấu trúc dữ liệu để giảm lookup lặp, precompute metadata không đổi và bật compiler optimization phù hợp release build. Các thay đổi được kiểm tra bằng test correctness và benchmark cùng workload.

### 20.3. Tối ưu trong khi chạy

Runtime có JIT nên thu thập profile cho hot path và compile các function nóng. Ứng dụng thêm cache cho metadata có version rõ ràng, giới hạn memory và invalidation khi cấu hình thay đổi.

### 20.4. Kiểm tra trade-off

Sau thay đổi, nhóm kiểm tra:

- CPU/request có giảm không?
- Throughput có tăng không?
- P95/P99 có cải thiện không?
- Memory/cache có vượt budget không?
- Startup và warm-up có tăng không?
- Cache có trả dữ liệu stale không?
- Kết quả và side effect có giữ nguyên không?

### 20.5. Rollout

Thay đổi được bật cho một phần traffic trước. Nếu latency hoặc error rate xấu đi, có thể tắt feature flag hoặc rollback artifact. Sau khi đủ dữ liệu, nhóm mới mở rộng rollout.

Ví dụ cho thấy tối ưu hiệu quả là chu trình đo, thay đổi, xác minh và quan sát; không phải chỉ bật một compiler flag rồi giả định toàn hệ thống nhanh hơn.

## 21. Checklist đánh giá một đề xuất tối ưu

Trước khi triển khai, hãy hỏi:

- Mục tiêu chính được đo bằng metric nào?
- Bottleneck đã được xác nhận bằng profiler/trace chưa?
- Workload benchmark có đại diện không?
- Tối ưu xảy ra ở build time, load time hay runtime?
- Có chi phí startup, warm-up, compile hoặc cache không?
- Có thay đổi output, ordering hoặc side effect không?
- Có ảnh hưởng concurrency, memory visibility hoặc synchronization không?
- Memory/native resource có nằm trong budget không?
- Tail latency và fairness có bị ảnh hưởng không?
- Có ảnh hưởng security, privacy hoặc audit không?
- Có tương thích target OS/CPU/runtime không?
- Có fallback khi capability không có không?
- Có test correctness và test tải không?
- Có cách rollout, quan sát và rollback không?

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Tối ưu mã là gì?

**Trả lời:** Là thay đổi cách tổ chức hoặc thực thi chương trình để cải thiện một mục tiêu hiệu năng/tài nguyên trong khi giữ các hành vi và contract cần thiết.

**Câu 2.** Tối ưu trước khi chạy khác tối ưu trong khi chạy thế nào?

**Trả lời:** Tối ưu trước khi chạy diễn ra ở thiết kế, build, link hoặc AOT; tối ưu runtime dùng thông tin khi chương trình đang hoạt động để JIT, cache, specialize hoặc điều chỉnh tài nguyên.

**Câu 3.** Vì sao cần xác định mục tiêu trước khi tối ưu?

**Trả lời:** Latency, throughput, memory, startup, energy và cost có thể xung đột; không có một thay đổi tốt nhất cho mọi mục tiêu.

**Câu 4.** Vì sao latency trung bình chưa đủ?

**Trả lời:** Nó có thể che giấu các request rất chậm; cần xem phân vị như P95 và P99 để hiểu tail latency.

**Câu 5.** Amdahl's Law cho biết điều gì?

**Trả lời:** Tăng tốc toàn hệ thống bị giới hạn bởi phần công việc không được cải thiện; tối ưu một đoạn nhỏ không thể làm toàn bộ chương trình nhanh lên tùy ý.

**Câu 6.** Vì sao phải profile trước khi tối ưu?

**Trả lời:** Để xác định bottleneck thực tế và tránh tăng complexity ở một đoạn không giới hạn hiệu năng.

**Câu 7.** PGO phụ thuộc điều gì?

**Trả lời:** Nó phụ thuộc profile có đại diện cho workload triển khai hay không; profile cũ hoặc lệch có thể hướng compiler tối ưu sai đường chạy.

**Câu 8.** JIT có chi phí nào?

**Trả lời:** Thu thập profile, biên dịch, code cache và warm-up có thể tăng startup, CPU hoặc memory trước khi steady-state được cải thiện.

**Câu 9.** Vì sao specialization cần guard và deoptimization?

**Trả lời:** Giả định dựa trên dữ liệu quan sát có thể thay đổi; guard phát hiện khi giả định không còn đúng và runtime chuyển về đường thực thi tổng quát an toàn.

**Câu 10.** Cache có thể gây lỗi correctness như thế nào?

**Trả lời:** Cache invalidation hoặc cache key sai có thể trả dữ liệu stale hoặc kết quả của input khác.

**Câu 11.** Vì sao tăng concurrency không luôn tăng throughput?

**Trả lời:** Worker có thể tranh lock, memory bandwidth hoặc dependency; khi tài nguyên bão hòa, queue và latency tăng mà throughput không tăng.

**Câu 12.** Vì sao cần đo cold start và steady state riêng?

**Trả lời:** Load, JIT, cache và warm-up có chi phí khác nhau; một con số tổng hợp có thể che giấu giai đoạn ảnh hưởng đến người dùng.

**Câu 13.** Vì sao một tối ưu không được bỏ qua validation hoặc authorization?

**Trả lời:** Những kiểm tra này có thể là một phần của correctness và security contract; bỏ chúng có thể tạo lỗ hổng hoặc kết quả không hợp lệ.

**Câu 14.** Điều gì cần làm sau khi tối ưu đã pass benchmark?

**Trả lời:** Kiểm tra correctness, đánh giá trade-off, rollout có kiểm soát, theo dõi production metrics và giữ khả năng rollback.

## 23. Tóm lược tư duy

Tối ưu có thể diễn ra trước khi chạy thông qua thuật toán, cấu trúc dữ liệu, compiler, linker, PGO hoặc AOT; cũng có thể diễn ra trong khi chạy thông qua profiling, JIT, specialization, cache và adaptive tuning. Mỗi giai đoạn có thông tin, chi phí và giới hạn riêng.

Không có một mục tiêu tối ưu duy nhất. Latency, throughput, startup, memory, CPU, energy, cost, fairness và tail latency có thể xung đột. Correctness, security, compatibility và resource budget là các ràng buộc phải được giữ. Amdahl's Law nhắc rằng lợi ích toàn hệ thống bị giới hạn bởi phần công việc thực sự được cải thiện.

Một quy trình đáng tin bắt đầu bằng mục tiêu và baseline, xác định bottleneck bằng đo lường, thực hiện thay đổi có giả thuyết, xác minh correctness, đo lại trong điều kiện tương đương và rollout có khả năng rollback. Tối ưu tốt không chỉ làm một đoạn mã chạy nhanh hơn; nó cải thiện hành vi tổng thể trong workload và giới hạn vận hành đã xác định. Đây là nền tảng để hiểu mục tiêu và giới hạn của tối ưu trước hoặc trong khi chạy trong runtime của chương trình và phần mềm nói chung.
