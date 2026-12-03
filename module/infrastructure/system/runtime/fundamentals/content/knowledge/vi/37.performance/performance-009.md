# Kiểm soát đầu vào, tải nền và chi phí công cụ khi đo

Một phép đo hiệu năng chỉ có ý nghĩa khi ta biết hệ thống đã nhận đầu vào nào, đang chịu những công việc nào khác và công cụ đo đã tiêu tốn bao nhiêu tài nguyên. Nếu ba yếu tố này thay đổi giữa các lần chạy, chênh lệch kết quả có thể đến từ dữ liệu, tải nền hoặc chính cách đo, thay vì thay đổi trong phần mềm đang được đánh giá.

Ví dụ, phiên bản mới có vẻ xử lý nhanh hơn vì lần đo dùng dữ liệu nhỏ hơn, cache đã nóng hơn hoặc ít worker nền chạy hơn. Một profiler có thể giúp tìm điểm nóng nhưng cũng làm tăng CPU và thay đổi lịch chạy thread. Một load generator có thể không tạo đủ request để làm hệ thống đạt tải mục tiêu, khiến benchmark báo throughput thấp hơn năng lực thật hoặc che giấu tail latency.

Bài học thuộc chương **Hiệu năng** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các nguyên tắc áp dụng cho chương trình đơn tiến trình, đa luồng, service, worker, hệ thống phân tán và phần mềm chạy trên nhiều loại thiết bị. Công cụ đo, cách kiểm soát scheduler và tên metric cụ thể phụ thuộc nền tảng.

## 1. Vì sao phải kiểm soát điều kiện đo?

Kết quả đo chịu ảnh hưởng của ít nhất ba nhóm yếu tố:

1. **Input/workload:** dữ liệu, kích thước, hình dạng, phân phối, thứ tự và tốc độ công việc đi vào hệ thống.
2. **Background load:** công việc khác cùng dùng CPU, memory, disk, network, lock, connection hoặc các tài nguyên liên quan.
3. **Measurement overhead:** chi phí do benchmark harness, profiler, logger, tracing agent, collector và thao tác thu thập kết quả tạo ra.

Có thể biểu diễn một phép đo đơn giản:

~~~text
observed_result =
    system_behavior(input, background_load)
    + measurement_effect
    + environmental_noise
~~~

Đây là mô hình tư duy, không phải công thức cộng tuyến tính chính xác. Các yếu tố có thể tương tác với nhau: profiler làm tăng CPU, khiến scheduler đổi cách phân bổ thời gian; input lớn làm cache miss nhiều hơn; background I/O làm thời gian xử lý tăng không đồng đều.

Mục tiêu của thiết kế benchmark là giữ những điều kiện không thuộc biến đang nghiên cứu đủ ổn định, đồng thời mô tả rõ những điều kiện cố ý thay đổi.

## 2. Xác định câu hỏi trước khi chạy benchmark

Trước khi chọn dữ liệu hoặc bật profiler, hãy xác định phép đo cần trả lời câu hỏi nào:

- Một operation đơn lẻ mất bao lâu?
- Throughput tối đa của một thành phần là bao nhiêu?
- Latency thay đổi thế nào khi concurrency tăng?
- Hệ thống xử lý dữ liệu lớn hoặc dữ liệu lệch phân phối ra sao?
- Một phiên bản có cải thiện end-to-end latency không?
- Background job ảnh hưởng request tương tác tới mức nào?
- Chi phí instrumentation có đáng kể không?
- Hệ thống có duy trì hiệu năng trong một khoảng thời gian dài không?

Câu hỏi quyết định phạm vi đo. Nếu muốn đo một thuật toán, cần cô lập phần tạo input và ghi output. Nếu muốn đo trải nghiệm người dùng, phải tính cả parse input, queueing, network, dependency và serialization. Không có một benchmark duy nhất trả lời đúng mọi câu hỏi.

### 2.1. Microbenchmark, component benchmark và end-to-end benchmark

| Loại phép đo | Phạm vi | Cần kiểm soát nổi bật |
| --- | --- | --- |
| Microbenchmark | Một thao tác nhỏ hoặc một đoạn code | Input, timer, compiler/runtime optimization, harness overhead |
| Component benchmark | Một module, worker pool hoặc service | Dependency, cache, queue, concurrency và background work |
| End-to-end benchmark | Luồng hoàn chỉnh từ đầu vào tới kết quả | Load generation, network, external service, data distribution và hệ thống đo |

Microbenchmark có thể giúp so sánh một primitive nhưng không chứng minh toàn hệ thống nhanh hơn. End-to-end benchmark phản ánh đường đi thực tế hơn nhưng khó quy kết nguyên nhân cho một thành phần.

## 3. Input phải đại diện cho công việc thực tế

**Representative input (đầu vào đại diện)** là dữ liệu và workload phản ánh những trường hợp mà hệ thống thực sự cần xử lý.

Một benchmark chỉ dùng một input nhỏ, sạch và lặp lại có thể tạo kết quả rất khác production. Hệ thống thực tế có thể nhận:
 
- Input nhỏ, vừa và rất lớn.
- Dữ liệu có cấu trúc đều hoặc không đều.
- Giá trị phổ biến và giá trị hiếm.
- Dữ liệu nén hoặc không nén.
- Dữ liệu có locality cao hoặc truy cập ngẫu nhiên.
- Batch ngắn hoặc batch lớn.
- Input hợp lệ, biên và không hợp lệ.
- Request đơn giản và request tạo fan-out lớn.

Nếu benchmark chỉ chọn một trường hợp thuận lợi, nó đo khả năng xử lý trường hợp đó chứ không đại diện cho workload tổng thể.

### 3.1. Bắt đầu từ phân phối, không chỉ từ giá trị trung bình

Hãy mô tả phân phối input:
 
- Kích thước payload: p50, p90, p99 và maximum hợp lệ.
- Số phần tử mỗi batch.
- Độ dài record.
- Tỷ lệ request theo operation type.
- Tỷ lệ cache hit/miss.
- Tỷ lệ dữ liệu mới so với dữ liệu đã truy cập.
- Tần suất lỗi hoặc input bị từ chối.
- Số dependency call trung bình và tail.

Nếu 90% request rất nhỏ nhưng 10% còn lại lớn hơn hàng trăm lần, benchmark chỉ dùng payload trung bình có thể không thể hiện đúng memory pressure và tail latency.

### 3.2. Dữ liệu lệch phân phối và hot key

Nhiều hệ thống không nhận dữ liệu phân bố đều. Một số user, object, partition hoặc key có thể nhận phần lớn request. Đây là hiện tượng skew/hot key.

Skew có thể làm:
 
- Một shard hoặc worker nóng hơn phần còn lại.
- Cache hit rate tăng hoặc giảm theo nhóm key.
- Lock contention tập trung ở một object.
- Queue phân vùng bị mất cân bằng.
- Database index hoặc storage path trở thành bottleneck.

Benchmark nên có ít nhất một workload gần phân phối thật và có thể thêm một workload stress riêng cho skew để hiểu giới hạn.

## 4. Phân loại input theo mục tiêu

Không phải mọi input đều phải giống production. Nên có các nhóm rõ ràng:

| Nhóm input | Mục đích | Ví dụ |
| --- | --- | --- |
| Representative | Ước lượng hành vi thường gặp | Payload và tần suất theo production đã ẩn danh |
| Boundary | Kiểm tra chi phí ở giới hạn | Kích thước tối đa, batch lớn nhất |
| Skewed | Tìm contention và mất cân bằng | Một key nhận phần lớn traffic |
| Adversarial | Kiểm tra trường hợp gây áp lực | Dữ liệu sâu, dài, nhiều phần tử nhỏ |
| Invalid | Đo chi phí validation/rejection | Payload sai định dạng hoặc thiếu field |
| Synthetic | Tạo tải có kiểm soát | Dataset sinh theo seed cố định |

Không dùng workload adversarial làm đại diện cho trung bình production, nhưng cũng không nên bỏ qua nó nếu hệ thống phải chống input gây tiêu tốn tài nguyên bất thường.

### 4.1. Input hợp lệ và input bị từ chối

Validation cũng tiêu tốn CPU và memory. Nếu production có tỷ lệ request không hợp lệ đáng kể, chỉ benchmark input hợp lệ sẽ bỏ qua chi phí kiểm tra và từ chối.

Ngược lại, nếu mục tiêu là đo phần xử lý sau validation, hãy chuẩn bị input đã xác thực trước và đo riêng giai đoạn đó. Ghi rõ phạm vi nào được tính vào latency.

## 5. Dataset size, working set và locality

Kích thước dataset ảnh hưởng tới nhiều tầng memory và storage:
 
- CPU cache.
- Runtime heap hoặc memory pool.
- Operating system page cache.
- Application cache.
- Database buffer pool.
- Remote cache hoặc object store.
 
Một dataset nhỏ có thể nằm trọn trong cache; dataset lớn hơn có thể tạo cache miss, page fault hoặc I/O thật. Hai benchmark dùng cùng thuật toán nhưng working set khác nhau có thể cho kết quả rất khác.

### 5.1. Working set

**Working set** là tập dữ liệu mà workload thường xuyên truy cập trong một khoảng thời gian. Nó có thể nhỏ hơn nhiều so với tổng dataset.

Nên đo với:
 
- Working set nhỏ hơn cache.
- Working set gần kích thước cache.
- Working set lớn hơn cache.
- Truy cập tuần tự.
- Truy cập ngẫu nhiên.
- Truy cập theo nhóm key nóng và lạnh.

Điều này giúp phân biệt hiệu năng khi cache hit cao với hiệu năng khi hệ thống phải đọc dữ liệu từ tầng chậm hơn.

### 5.2. Cold cache và warm cache

- **Cold-cache run:** bắt đầu với cache chưa được làm nóng theo định nghĩa của phép thử.
- **Warm-cache run:** dữ liệu hoặc code đã được truy cập trước đó, cache có thể chứa phần cần dùng.

Hai chế độ trả lời hai câu hỏi khác nhau. Không so sánh cold run của phiên bản A với warm run của phiên bản B.

Không phải lúc nào cũng có thể làm sạch toàn bộ cache một cách an toàn hoặc chính xác. Cần ghi rõ cache nào được reset, cache nào được giữ và cách xác nhận trạng thái.

## 6. Input generation và chi phí chuẩn bị dữ liệu

Nếu benchmark tạo dữ liệu ngay trong vùng được đo, kết quả có thể phản ánh chi phí sinh input thay vì chi phí xử lý input.

Ví dụ:
 
~~~text
start timer
    generate large dataset
    parse dataset
    process dataset
stop timer
~~~

Nếu mục tiêu là đo toàn bộ request từ lúc tạo payload tới kết quả, cách đo này có thể phù hợp. Nếu mục tiêu chỉ là đo process operation, hãy chuẩn bị dataset trước:

~~~text
prepare dataset
warm or reset state as required

start timer
    process prepared dataset
stop timer
~~~

### 6.1. Không vô tình tái sử dụng input đã bị thay đổi

Một operation có thể mutate input. Nếu lần chạy sau dùng lại cùng object hoặc buffer đã biến đổi, workload không còn giống nhau.

Cần:
 
- Tạo bản sao ngoài vùng đo nếu copy không thuộc mục tiêu.
- Reset state giữa các lần chạy.
- Dùng immutable input nếu phù hợp.
- Xác nhận operation không tiêu thụ hoặc làm cạn input stream.
- Kiểm tra output để bảo đảm lần chạy thực hiện cùng công việc.

### 6.2. Kiểm soát random seed

Randomized input giúp tránh benchmark chỉ đo một pattern quá thuận lợi. Nhưng nếu mỗi lần chạy dùng seed khác nhau, độ khó của workload có thể thay đổi.

Có thể dùng:
 
- Seed cố định để tái hiện chính xác.
- Một tập seed định trước để kiểm tra nhiều pattern.
- Seed ngẫu nhiên được ghi lại để replay.
 
Đừng chỉ ghi kết quả mà quên seed và quy tắc sinh dữ liệu.

## 7. Input order và cache warming

Thứ tự input có thể ảnh hưởng tới:
 
- Branch prediction.
- Cache locality.
- Compression dictionary.
- Adaptive optimization.
- Connection reuse.
- Database plan/cache.
- Worker assignment.

Một benchmark lặp cùng một record có thể làm cache nóng bất thường. Một benchmark xáo trộn hoàn toàn có thể khác workload thực tế nếu production có locality.

Nên thiết kế thứ tự theo câu hỏi:
 
- Lặp lại cùng input để đo best-case hoặc warm path.
- Dùng input mới để đo cold path.
- Phát lại trace/workload đã ẩn danh để gần production.
- Xáo trộn có seed để tránh pattern cố định.
- Giữ phân phối nhưng thay thứ tự để kiểm tra độ nhạy.

## 8. Warmup, startup và steady state

Runtime có thể cần thời gian để đạt trạng thái ổn định:
 
- Process khởi động và nạp module.
- Runtime khởi tạo heap hoặc memory pool.
- JIT compile hoặc adaptive optimization nếu có.
- Cache được làm nóng.
- Connection pool được tạo.
- DNS, TLS hoặc network connection được thiết lập.
- Worker pool tăng tới kích thước mục tiêu.
- Background maintenance bắt đầu.

**Warmup** là giai đoạn đưa hệ thống tới trạng thái được định nghĩa trước khi đo. **Steady state** là khoảng hoạt động mà các chỉ số chính tương đối ổn định theo tiêu chí của phép thử.

Không phải hệ thống nào cũng có warmup. Với cold-start service hoặc command chạy một lần, startup time có thể chính là mục tiêu cần đo và không nên loại bỏ.

### 8.1. Tách cold start và steady-state

Nên báo cáo riêng:
 
- Process startup duration.
- Time to readiness.
- First-request latency.
- Warmup duration.
- Steady-state throughput/latency.
- Shutdown hoặc cleanup duration nếu có liên quan.

Gộp tất cả vào một con số có thể che khuất sự đánh đổi: startup chậm hơn nhưng steady state nhanh hơn, hoặc ngược lại.

### 8.2. Không warmup vô hạn

Nếu warmup kéo dài tới khi kết quả đẹp, benchmark có thể bỏ qua phần lớn thời gian mà user thực sự trải nghiệm. Xác định điều kiện dừng warmup trước, ví dụ số vòng chạy, thời lượng hoặc độ ổn định của metric.

## 9. Background load là gì?

**Background load (tải nền)** là công việc diễn ra đồng thời với operation đang được đo nhưng không thuộc phần chính mà benchmark muốn đánh giá.

Nguồn tải nền có thể là:
 
- Thread hoặc worker khác trong cùng process.
- Garbage collection hoặc memory reclamation.
- JIT compilation và code cache maintenance.
- Cache eviction hoặc compaction.
- Timer, scheduler và periodic task.
- Logging, tracing và telemetry exporter.
- Antivirus, indexing, backup hoặc system update.
- Database maintenance, replication hoặc checkpoint.
- Network traffic từ process khác.
- Container hoặc VM khác dùng chung host.
- Health check, autoscaling và service discovery.

Tải nền có thể là nhiễu cần giảm trong microbenchmark, nhưng cũng có thể là một phần workload thật cần giữ trong performance test.

## 10. Phân biệt nhiễu nền với workload thực tế

Cần xác định mục tiêu trước khi loại bỏ background load:

- Nếu đo chi phí của một operation cô lập, hãy giảm công việc không liên quan và ghi nhận môi trường.
- Nếu đo service trong production-like conditions, hãy giữ các background job vốn luôn tồn tại.
- Nếu đo khả năng chịu tải, hãy chủ động tạo background contention theo kịch bản.
- Nếu đo tác động của một thay đổi, giữ tải nền tương đương giữa baseline và candidate.

Loại bỏ mọi background work có thể tạo kết quả đẹp nhưng không phản ánh production. Giữ tải nền không kiểm soát có thể khiến hai lần đo không so sánh được.

### 10.1. Phân loại theo quyền kiểm soát

| Nguồn tải | Có thể kiểm soát? | Cách xử lý |
| --- | --- | --- |
| Benchmark worker khác | Thường có | Giới hạn hoặc ghi nhận concurrency |
| GC/compaction | Tùy runtime | Theo dõi event và pause, không tùy tiện tắt |
| JIT/background compile | Tùy runtime | Tách warmup và steady-state |
| Telemetry exporter | Có thể cấu hình | Đo overhead hoặc giữ policy cố định |
| OS service | Một phần | Dùng host phù hợp, ghi lại trạng thái |
| Shared host/VM neighbor | Hạn chế | Theo dõi contention hoặc dùng môi trường cô lập hơn |
| Database/remote dependency | Một phần | Kiểm soát test environment và workload |
| Production background jobs | Có thể có lịch | Giữ hoặc mô phỏng theo mục tiêu thực tế |

## 11. Nhiễu từ scheduler và các process khác

Operating system scheduler phân chia CPU giữa các thread/process. Khi có nhiều công việc cạnh tranh:
 
- Thread có thể chờ lâu hơn trước khi được chạy.
- Context switch tăng.
- Cache locality giảm.
- Lock contention tăng.
- Runnable queue dài hơn.
- CPU quota hoặc cgroup limit có thể throttling process.

Một process có CPU utilization thấp không nhất thiết đang rảnh; thread có thể đang chờ lock, I/O hoặc CPU quota. Cần xem run queue, blocked time, throttling và latency cùng nhau nếu nền tảng cung cấp.

### 11.1. Shared host và noisy neighbor

Trên máy ảo hoặc container, workload khác có thể dùng chung CPU, memory bandwidth, disk hoặc network. Hiện tượng này thường được gọi là noisy neighbor.

Ghi nhận:
 
- Host/instance identity.
- CPU quota và throttling.
- Memory limit.
- Disk type và I/O limit.
- Network limit.
- Co-tenancy hoặc shared runner nếu biết.
- Các process tiêu thụ tài nguyên đáng kể.

Nếu không kiểm soát được hàng xóm, hãy lặp phép đo, theo dõi variance và tránh kết luận từ một run duy nhất.

## 12. Tải nền do chính runtime tạo ra

Runtime có thể tự thực hiện công việc không nằm trực tiếp trong request:
 
- Garbage collection.
- Memory compaction hoặc defragmentation.
- JIT compilation.
- Code invalidation và deoptimization.
- Timer callback.
- Finalization hoặc cleanup.
- Module initialization/unloading.
- Cache refresh.
- Background I/O.
- Thread pool maintenance.

Những hoạt động này là một phần hành vi runtime. Nếu mục tiêu là đo trải nghiệm thực tế, cần tính cả tác động của chúng. Nếu muốn đo một operation thuần túy, có thể tách riêng hoặc theo dõi các event nền để hiểu run nào bị ảnh hưởng.

### 12.1. Không tùy tiện tắt runtime maintenance

Tắt GC, JIT hoặc cleanup để benchmark có thể tạo trạng thái không giống cách ứng dụng được vận hành. Nếu tắt một cơ chế, hãy ghi rõ đó là thí nghiệm cô lập, không đại diện cho cấu hình production.

## 13. Thiết kế background workload có kiểm soát

Để đo khả năng chịu contention, hãy tạo các kịch bản riêng:
 
- CPU-bound background task.
- Memory allocation/pressure.
- Disk read/write.
- Network transfer.
- Lock contention.
- Database query load.
- Telemetry export.
- Periodic maintenance.
 
Thay đổi từng nhóm tải một để tìm tài nguyên bị ảnh hưởng, sau đó kết hợp các nhóm để kiểm tra tương tác.

### 13.1. Baseline và stress scenario

Có thể xây dựng các chế độ:
 
1. **Idle baseline:** gần như không có workload khác.
2. **Normal background:** tải nền bình thường theo production.
3. **Elevated background:** một nhóm resource cạnh tranh ở mức cao.
4. **Burst background:** tải tăng đột ngột.
5. **Sustained contention:** tải nền kéo dài.
 
Cần mô tả cường độ và thời lượng của mỗi chế độ. Từ "CPU cao" chưa đủ để tái lập một test.

## 14. Load generator cũng là một thành phần cần đo

Trong benchmark service, load generator tạo request hoặc job tới hệ thống được đo. Nó có thể trở thành bottleneck riêng.

Nếu load generator:
 
- Không đủ CPU để tạo request.
- Chờ response rồi mới gửi request tiếp theo.
- Dùng một connection hoặc thread không đủ.
- Bị network limit.
- Tạo input quá chậm.
- Ghi kết quả đồng bộ quá nặng.

thì hệ thống đích có thể không nhận được tải mong muốn.

Cần theo dõi cả:
 
- CPU và memory của generator.
- Request rate thực tế được phát.
- Request rate được service nhận.
- Outstanding/in-flight request.
- Network utilization.
- Generator queue.
- Dropped hoặc failed request.
 
Không được coi cấu hình "muốn gửi 10.000 request/giây" là bằng chứng rằng hệ thống đã nhận đúng tốc độ đó.

## 15. Open-loop và closed-loop load generation

Hai cách tạo tải phổ biến có thể cho kết quả rất khác.

**Closed-loop load** gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm.

**Open-loop load** phát request theo lịch hoặc tốc độ định trước, độc lập với thời gian hoàn tất của request trước. Khi hệ thống chậm, số request đang chờ có thể tăng.

~~~mermaid
flowchart TD
    subgraph Closed["Closed-loop"]
        A["Send request"] --> B["Wait for response"]
        B --> C["Send next request"]
        C --> A
    end
    subgraph Open["Open-loop"]
        D["Arrival schedule"] --> E["Send at target rate"]
        E --> F["Record response independently"]
        D --> E
    end
~~~

Closed-loop phù hợp với mô hình client chờ kết quả rồi mới gửi tiếp, nhưng có thể che khuất overload vì request rate giảm khi latency tăng. Open-loop phù hợp để kiểm tra hệ thống trước một arrival rate xác định, nhưng cần giới hạn queue và có policy khi generator không theo kịp.

### 15.1. Coordinated omission

**Coordinated omission** là sai lệch đo xảy ra khi load generator chỉ tạo request mới sau khi request trước hoàn thành. Trong lúc hệ thống bị stall, generator cũng ngừng gửi; những thời điểm lẽ ra có request tới nhưng không được phát sẽ không xuất hiện trong latency sample.

Kết quả có thể đánh giá thấp tail latency và làm hệ thống trông tốt hơn thực tế.

Cách giảm:
 
- Chọn load model phù hợp với traffic thực tế.
- Ghi nhận planned arrival time và actual send time nếu cần.
- Đo cả queueing delay.
- Theo dõi request không được phát hoặc bị bỏ.
- Dùng công cụ có hỗ trợ correction/measurement semantics rõ ràng.
 
Không có một kiểu load model đúng cho mọi hệ thống. Cần nêu rõ phép đo phản ánh client behavior nào.

## 16. Kiểm soát concurrency và arrival rate

Concurrency và arrival rate là hai biến khác nhau:
 
- **Arrival rate:** số công việc đến trong một đơn vị thời gian.
- **Concurrency:** số công việc đang chờ hoặc đang thực thi đồng thời.

Khi latency tăng, cùng một arrival rate có thể tạo nhiều công việc in-flight hơn. Nếu concurrency bị giới hạn, request có thể bị queue hoặc reject.

Có thể dùng các thí nghiệm:
 
- Giữ arrival rate cố định, tăng background load.
- Giữ concurrency cố định, thay đổi request size.
- Tăng concurrency từng bậc để tìm điểm saturation.
- Giữ workload nhưng thay queue capacity.
- So sánh open-loop và closed-loop.

Không nên thay đồng thời arrival rate, payload size và concurrency nếu mục tiêu là xác định nguyên nhân của thay đổi.

## 17. Công cụ đo cũng tiêu thụ tài nguyên

**Measurement overhead (chi phí đo)** là thời gian, CPU, memory, I/O và synchronization mà công cụ đo hoặc instrumentation thêm vào quá trình thực thi.

Ví dụ:
 
- Đọc clock hoặc timer.
- Ghi timestamp cho mỗi operation.
- Tạo span và serialize attributes.
- Ghi log hoặc flush file.
- Thu thập stack sample.
- Instrument allocation.
- Theo dõi system call.
- Gửi metric tới collector.
- Lưu kết quả benchmark.
 
Nếu operation chỉ mất vài microsecond nhưng mỗi lần đo tạo object, lock và ghi log, chi phí đo có thể ngang hoặc lớn hơn công việc đang đo.

### 17.1. Observer effect

**Observer effect (hiệu ứng do quan sát)** là hiện tượng việc đo làm thay đổi hệ thống được đo. Trong performance engineering, công cụ có thể làm:
 
- Tăng CPU usage.
- Tăng allocation và memory pressure.
- Thêm lock contention.
- Thay đổi scheduling.
- Làm cache nóng hoặc lạnh.
- Tạo I/O và network traffic.
- Thay đổi timing của race condition.
 
Kết quả có thể không còn đại diện cho trạng thái không có công cụ đo.

## 18. Chi phí của từng loại công cụ

| Công cụ/cơ chế | Giá trị | Chi phí hoặc rủi ro |
| --- | --- | --- |
| Timer quanh operation | Đo duration | Độ phân giải, call overhead và cách đặt ranh giới |
| Counter/gauge | Throughput và trạng thái | Atomic update, aggregation và label overhead |
| Structured logging | Chi tiết sự kiện | Format, allocation, lock, I/O và storage |
| Distributed tracing | Phân rã request | Span creation, context propagation, export và sampling |
| Sampling profiler | Tìm code path tiêu tốn CPU | Sample interrupt/stack collection và symbolization |
| Allocation profiler | Tìm allocation hot spot | Theo dõi allocation có thể tăng overhead |
| System call tracing | Quan sát I/O và syscall | Có thể tạo lượng event lớn và làm chậm process |
| Heap/thread dump | Snapshot để điều tra | Pause, memory, storage và dữ liệu nhạy cảm |
| External load generator | Tạo tải | Có thể trở thành bottleneck hoặc tạo network contention |

Cần chọn công cụ theo câu hỏi. Không bật mọi công cụ ở mức chi tiết tối đa trong mọi lần chạy.

## 19. Đo overhead của công cụ

Có thể thiết kế các lần chạy đối chứng:

1. **No-instrumentation baseline:** chạy với instrumentation tối thiểu.
2. **Light instrumentation:** chỉ bật timer hoặc counter cần thiết.
3. **Detailed instrumentation:** bật profiler, trace hoặc log chi tiết.
4. **Collector enabled/disabled:** so sánh khi có và không có export, nếu an toàn và phù hợp.

So sánh:
 
- Wall-clock duration.
- CPU time.
- Memory allocation/peak.
- Throughput.
- Latency distribution.
- Queue wait.
- Số thread và context switch.
- Số record telemetry được tạo và gửi.

~~~mermaid
flowchart TD
    A["Cùng input và cùng điều kiện"] --> B["Run A: instrumentation tối thiểu"]
    A --> C["Run B: instrumentation cần đánh giá"]
    B --> D["So sánh latency / CPU / memory"]
    C --> D
    D --> E["Ước lượng overhead và tác động"]
~~~

### 19.1. Không phải lúc nào cũng trừ overhead bằng một con số

Nếu profiler làm CPU tăng 5%, không thể mặc định mọi kết quả đều chậm thêm đúng 5%. Overhead có thể tương tác với lock, cache, scheduler hoặc queue.

So sánh run đối chứng giúp hiểu tác động, nhưng không bảo đảm có thể trừ một hằng số để khôi phục kết quả "thật". Khi overhead lớn hoặc phi tuyến, cần giảm độ chi tiết, đổi công cụ hoặc diễn giải kết quả như một phép đo có instrumentation.

### 19.2. Hiệu chuẩn timer

Timer có:
 
- Độ phân giải.
- Chi phí đọc.
- Độ ổn định.
- Clock domain.
- Hành vi khi CPU thay đổi trạng thái.
 
Đo một operation rất ngắn bằng một lần đọc timer có thể không đáng tin. Có thể batch nhiều lần thực hiện, đo tổng thời gian rồi tính trung bình/ phân phối, đồng thời kiểm tra harness overhead bằng một workload rỗng hoặc rất nhỏ.

Không nên giả định timer độ phân giải cao luôn chính xác hơn trong mọi điều kiện. Cần hiểu clock monotonic, timestamp source và semantics của công cụ trên nền tảng mục tiêu.

## 20. Sampling và instrumentation frequency

Thu thập dữ liệu mỗi lần operation cho độ chi tiết cao nhưng tăng overhead. Sampling giảm chi phí bằng cách chỉ quan sát một phần sự kiện hoặc thời điểm.

Ví dụ:
 
- Đếm mọi request nhưng chỉ tạo trace cho một tỷ lệ.
- Lấy stack sample theo chu kỳ.
- Thu thập allocation sample thay vì mọi allocation.
- Chỉ ghi debug detail khi phát hiện anomaly.
- Aggregate metric trong process rồi export định kỳ.

Sampling có thể tạo bias nếu cách chọn mẫu liên quan tới workload. Cần biết sample được chọn theo thời gian, request, thread, probability hay điều kiện lỗi.

### 20.1. Sampling không phù hợp với mọi câu hỏi

Nếu cần biết chính xác số lần một thao tác xảy ra, sampled trace không thay thế counter chính xác. Nếu cần biết nguyên nhân của một crash hiếm, sampling quá thấp có thể không giữ được trace liên quan. Chọn cơ chế theo câu hỏi và mức sai số chấp nhận được.

## 21. Logging và tracing trong benchmark

Logging và tracing hữu ích khi điều tra, nhưng chúng có thể làm thay đổi kết quả:
 
- String formatting có thể allocate.
- Structured serialization tiêu tốn CPU.
- Synchronous file write thêm I/O.
- Lock trong logger tạo contention.
- Span propagation thêm context work.
- Export queue có thể cạnh tranh memory và CPU.

Đối với benchmark latency thấp:
 
- Tránh log từng iteration.
- Dùng counter hoặc histogram nhẹ nếu phù hợp.
- Tắt debug detail trong run đo chính.
- Giữ cấu hình telemetry giống nhau giữa baseline và candidate.
- Chạy một lượt diagnostic riêng khi cần phân tích nguyên nhân.
 
Nếu production luôn bật tracing, nên có thêm một phép đo production-like với sampling/config thực tế để hiểu hiệu năng khi vận hành.

## 22. Chi phí của load generator và kết quả ghi nhận

Load generator không chỉ tạo tải mà còn đo latency và lưu kết quả. Việc này có thể cạnh tranh với chính công việc phát request.

Cần kiểm tra:
 
- Generator có đủ CPU để phát đúng arrival schedule không?
- Clock giữa generator và target có được đồng bộ đủ cho cách đo không?
- Response body có được đọc đầy đủ hay chỉ header?
- Kết quả có được ghi đồng bộ vào disk không?
- Generator có queue nội bộ không giới hạn không?
- Có dropped sample khi collector hoặc result writer chậm không?
 
Nếu generator và target chạy trên cùng host, chúng có thể tranh CPU và memory. Tách host có thể giảm contention nhưng thêm network path; cần chọn theo mục tiêu benchmark.

## 23. Đo nhiều lần và xử lý biến động

Một lần chạy không đủ để kết luận nếu môi trường có noise. Nên lặp lại theo quy trình có kiểm soát.

Một thiết kế cơ bản:
 
1. Chuẩn bị input và môi trường.
2. Chạy warmup theo policy.
3. Đo trong khoảng thời gian định trước.
4. Nghỉ hoặc reset state theo cùng quy tắc.
5. Lặp nhiều run.
6. So sánh phân phối và độ biến động.
7. Ghi cả kết quả bất thường, không chỉ chọn run đẹp nhất.

Có thể báo cáo:
 
- Median.
- Mean và standard deviation khi phù hợp.
- p50/p90/p95/p99.
- Minimum/maximum với ngữ cảnh.
- Confidence interval nếu thiết kế thống kê hỗ trợ.
- Run count và thời lượng mỗi run.

### 23.1. Median không thay thế percentile

Median mô tả trung tâm phân phối và ít nhạy với outlier hơn mean. Nhưng nếu người dùng quan tâm request chậm, cần xem p95/p99 hoặc tail distribution. Không chọn một statistic duy nhất rồi bỏ qua phần còn lại.

### 23.2. Randomize thứ tự so sánh

Nếu luôn đo phiên bản A vào buổi sáng và B sau khi host nóng lên, kết quả có thể bị ảnh hưởng bởi thermal state hoặc tải nền theo thời gian.

Có thể xen kẽ hoặc randomize thứ tự A/B, giữ cùng input và điều kiện, để giảm bias do thứ tự. Với hệ thống có state tích lũy, cần reset hoặc dùng môi trường mới theo protocol.

## 24. Baseline, control và reproducibility

Một benchmark đáng tin cần mô tả đủ để người khác tái lập:
 
- Binary/build version và configuration.
- Hardware/VM/container resource limits.
- OS/runtime version.
- Input dataset, seed và distribution.
- Cache state.
- Warmup và cooldown policy.
- Background load profile.
- Concurrency và arrival rate.
- Measurement tools và sampling settings.
- Run duration và repetition count.
- Metric definitions và units.
 
Lưu metadata cùng kết quả. Một con số latency không có input, environment và measurement settings thường khó dùng để so sánh sau này.

### 24.1. Baseline phải được đo lại

Baseline cũ có thể được tạo trên host, runtime hoặc tool version khác. Khi điều kiện môi trường thay đổi, cần chạy lại baseline gần thời điểm đo candidate. Nếu không thể, hãy ghi rõ sự khác biệt và mức độ không chắc chắn.

### 24.2. Reproducibility không đồng nghĩa identical environment

Không phải lúc nào cũng có thể tái tạo hoàn toàn một máy hoặc workload production. Mục tiêu là ghi lại đủ điều kiện quan trọng, dùng input và protocol có thể replay, rồi nêu rõ giới hạn không kiểm soát được.

## 25. Tránh thay đổi nhiều biến cùng lúc

Nếu cùng lúc thay input size, concurrency, background job và profiler configuration, kết quả thay đổi không thể quy về một nguyên nhân rõ ràng.

Có thể dùng ma trận thí nghiệm:
 
| Thí nghiệm | Input | Background load | Measurement |
| --- | --- | --- | --- |
| A: baseline | Cố định | Idle/controlled | Minimal |
| B: input variation | Kích thước/phân phối thay đổi | Giữ như A | Giữ như A |
| C: background variation | Giữ như A | Normal/elevated | Giữ như A |
| D: tool overhead | Giữ như A | Giữ như A | Detailed |
| E: production-like | Representative mix | Production-like | Production telemetry policy |

Thay đổi từng yếu tố trước để hiểu tác động riêng; sau đó mới kết hợp các yếu tố để đánh giá tương tác.

## 26. Đo latency, throughput và tài nguyên cùng nhau

Không nên chỉ nhìn một con số:
 
- **Latency:** thời gian hoàn tất một operation.
- **Throughput:** số operation hoàn thành trong một đơn vị thời gian.
- **Concurrency:** số operation đang hoạt động.
- **Queue wait:** thời gian chờ trước khi xử lý.
- **CPU time:** thời gian CPU thực sự dùng.
- **Memory:** mức dùng và allocation.
- **I/O:** bytes, operation và wait time.
- **Error/rejection:** công việc thất bại hoặc bị từ chối.

Một thay đổi có thể tăng throughput nhưng làm p99 latency xấu hơn. Một hệ thống có latency thấp ở tải thấp có thể sụp khi queue tăng. Cần đọc các metric cùng nhau.

### 26.1. Resource cost per operation

Ngoài thời gian, có thể tính:
 
- CPU milliseconds per request.
- Allocated bytes per operation.
- Disk bytes per job.
- External calls per request.
- Network bytes per response.
 
Các chỉ số này giúp hiểu một phiên bản nhanh hơn nhờ giảm công việc thật hay chỉ nhờ thay đổi điều kiện đo.

## 27. Performance test dưới tải nền thực tế

Một test production-like nên mô phỏng:
 
- Tỷ lệ request theo operation type.
- Burst và idle period.
- Background jobs.
- Cache hit ratio.
- Dependency latency.
- Retry behavior.
- Autoscaling/worker lifecycle nếu có.
- Logging/tracing policy thực tế.
 
Không cần mô phỏng mọi chi tiết ngay từ đầu. Bắt đầu từ các yếu tố có tác động lớn tới resource usage và latency, rồi bổ sung khi có bằng chứng.

### 27.1. So sánh với production telemetry

Đối chiếu benchmark với dữ liệu vận hành:
 
- Request size distribution.
- Arrival rate.
- Concurrency.
- Latency percentiles.
- Error rate.
- Resource utilization/saturation.
- Cache behavior.
- Dependency latency.

Nếu benchmark và production khác xa, hãy giải thích khác biệt trước khi dùng benchmark để dự báo capacity.

## 28. Kiểm soát rủi ro khi tạo tải

Load test có thể làm ảnh hưởng service thật hoặc dependency dùng chung. Cần:
 
- Dùng môi trường được phép và có giới hạn.
- Đặt maximum arrival rate và concurrency.
- Bảo vệ database, queue và external API.
- Dùng dữ liệu test tách biệt.
- Có stop condition khi error hoặc latency vượt ngưỡng.
- Theo dõi cả target lẫn load generator.
- Có kế hoạch dừng và dọn test data.
 
Không chạy stress test vào production hoặc dịch vụ bên ngoài nếu chưa có quyền và kế hoạch vận hành phù hợp.

## 29. Troubleshooting khi kết quả đo không đáng tin

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Run-to-run variance lớn | Background load, thermal state, input không cố định | Ghi resource pressure, seed và thứ tự chạy |
| Kết quả nhanh bất thường | Cache nóng, workload quá nhỏ hoặc input bị bỏ qua | Kiểm tra working set, output và số operation thực |
| Throughput không đạt target | Load generator hoặc network bị nghẽn | Đo generator CPU, send rate và dropped request |
| Latency tail thấp hơn production | Closed-loop load/coordinated omission | Kiểm tra arrival schedule và queueing delay |
| Profiler làm app chậm rõ rệt | Instrumentation overhead | So sánh minimal và instrumented run |
| CPU thấp nhưng latency cao | Lock, I/O hoặc dependency wait | Xem trace, blocked thread và queue |
| Một worker nóng hơn nhiều | Skew/hot key hoặc partition imbalance | Kiểm tra input distribution và per-worker metrics |
| Cold run rất chậm | Startup, cache miss, JIT hoặc connection setup | Tách startup/warmup/steady-state |
| Benchmark cải thiện nhưng production không đổi | Input hoặc background profile không đại diện | So sánh workload distribution và telemetry |
| Memory tăng giữa các run | Dataset/input không được reset hoặc resource leak | Kiểm tra lifecycle và baseline memory |
| Logging làm throughput giảm | Synchronous export, formatting hoặc lock | Giảm detail, dùng bounded async export |
| Kết quả profiler không khớp timer | Sampling bias hoặc clock/measurement boundary khác | Kiểm tra sampling, clock và scope đo |

## 30. Quy trình thực hiện một phép đo có kiểm soát

Một checklist tuần tự:

1. Viết rõ câu hỏi và phạm vi đo.
2. Chọn workload đại diện và các trường hợp biên cần thiết.
3. Cố định dataset, seed, input order và reset policy.
4. Xác định cold/warm state và warmup duration.
5. Liệt kê background load cần giữ, loại bỏ hoặc mô phỏng.
6. Kiểm tra load generator có thể tạo tải mục tiêu.
7. Chọn measurement tool tối thiểu đủ trả lời câu hỏi.
8. Đo overhead của công cụ bằng run đối chứng.
9. Chạy baseline và candidate dưới điều kiện tương đương.
10. Lặp lại, randomize thứ tự nếu phù hợp và lưu mọi run.
11. Phân tích latency distribution, throughput và resource cost.
12. Đối chiếu với production-like telemetry.
13. Ghi rõ giới hạn và điều kiện không kiểm soát được.

~~~mermaid
flowchart TD
    A["Câu hỏi hiệu năng"] --> B["Thiết kế input/workload"]
    B --> C["Kiểm soát background load"]
    C --> D["Chọn và hiệu chuẩn công cụ đo"]
    D --> E["Chạy baseline / candidate"]
    E --> F["Lặp và thu thập phân phối"]
    F --> G["Phân tích latency / throughput / resources"]
    G --> H["Đối chiếu điều kiện và kết luận"]
~~~

## 31. Những ngộ nhận thường gặp

**“Chỉ cần dùng cùng một đoạn code là benchmark công bằng.”** Không. Input, cache, background load và measurement settings cũng phải tương đương.

**“Dataset càng nhỏ thì benchmark càng chính xác.”** Không. Dataset nhỏ có thể chỉ đo cache hit path và không đại diện cho working set thực tế.

**“Một input trung bình đại diện cho mọi request.”** Không. Phân phối, skew và tail input có thể quyết định memory pressure, queueing và latency.

**“Có thể bỏ mọi background task để kết quả sạch.”** Không. Nếu mục tiêu là production-like performance, background work là một phần môi trường cần được mô phỏng hoặc giữ lại.

**“CPU thấp chứng minh hệ thống còn dư capacity.”** Không. Operation có thể đang chờ lock, I/O, connection hoặc dependency.

**“Load generator gửi theo tốc độ cấu hình thì target đã nhận đủ tải.”** Không. Generator, network hoặc result writer có thể là bottleneck.

**“Closed-loop luôn phản ánh overload chính xác.”** Không. Khi hệ thống chậm, generator giảm tốc độ gửi và có thể gây coordinated omission.

**“Profiler chỉ quan sát, không ảnh hưởng kết quả.”** Không. Profiling có thể tăng CPU, memory, synchronization và thay đổi scheduling.

**“Có thể trừ một phần trăm overhead cố định khỏi kết quả.”** Không. Tác động công cụ có thể phi tuyến và tương tác với workload.

**“Một lần chạy nhanh nhất là kết quả tốt nhất.”** Không. Cần lặp lại và xem phân phối, variance cùng điều kiện chạy.

**“Warmup luôn phải bị loại khỏi benchmark.”** Không. Nếu cold start là mục tiêu, startup và first-request latency phải được đo riêng.

**“Metric càng chi tiết càng tốt.”** Không. Sampling, logging và labels quá nhiều có thể làm công cụ đo tạo ra vấn đề hiệu năng mới.

## 32. Câu hỏi tự kiểm tra

**Tình huống 1.** Phiên bản A được đo bằng dataset 10 MB, phiên bản B bằng dataset 100 MB. B chậm hơn. Có thể kết luận code B kém hơn không?

Chưa thể. Input size và working set khác nhau nên điều kiện không tương đương. Cần chạy lại với cùng dataset và cùng trạng thái cache.

**Tình huống 2.** Benchmark lặp đi lặp lại một key duy nhất và cho throughput rất cao. Production dùng hàng triệu key. Rủi ro là gì?

Benchmark có thể đo hot-cache path và bỏ qua skew, cache miss, partition lookup hoặc contention thực tế. Cần thêm workload có phân phối key đại diện.

**Tình huống 3.** Khi bật profiler, latency tăng 20%. Có nên kết luận ứng dụng thực tế chậm hơn 20% không?

Không. Đó là kết quả khi có profiler. Cần so sánh đối chứng, đánh giá overhead và xem công cụ tương tác với scheduler, allocation hoặc lock ra sao.

**Tình huống 4.** Load generator gửi request tiếp theo sau khi nhận response. Khi target bị stall, latency report vẫn không quá cao. Có thể thiếu gì?

Có thể có coordinated omission. Cần kiểm tra arrival model, planned arrival time và các request lẽ ra được gửi trong thời gian stall.

**Tình huống 5.** Một benchmark micro-operation chạy rất nhanh nhưng timer và logging mỗi lần chiếm phần lớn thời gian. Nên thay đổi gì?

Batch nhiều operation trong một vùng đo, giảm instrumentation trong hot path, đo harness overhead và dùng profiler riêng khi cần chẩn đoán.

**Tình huống 6.** Benchmark chạy trên host shared, kết quả mỗi lần khác nhau dù input cố định. Cần kiểm tra gì?

Background process, CPU throttling, memory pressure, disk/network contention, thermal/power state và noisy neighbor. Lặp lại và ghi điều kiện môi trường.

**Tình huống 7.** Production có GC và periodic compaction nhưng benchmark tắt chúng. Kết quả có đại diện production không?

Không đầy đủ. Nếu các hoạt động đó xảy ra trong vận hành thật, cần đo production-like run có chúng hoặc báo cáo riêng phép đo cô lập.

**Tình huống 8.** Baseline và candidate đều có throughput giống nhau nhưng p99 latency khác đáng kể. Nên xem gì?

Xem latency distribution, queue wait, background pause, contention, input skew và resource saturation. Throughput trung bình không phản ánh tail latency.

## Tổng kết

Đo hiệu năng đáng tin cậy bắt đầu từ một câu hỏi rõ và một workload được mô tả cụ thể. Input cần đại diện cho phân phối, kích thước, locality và trạng thái cache thực tế; background load cần được kiểm soát hoặc mô phỏng theo mục tiêu; công cụ đo cần đủ nhẹ và phải được đánh giá overhead. Load generator cũng phải được theo dõi để bảo đảm target thực sự nhận tải đã định.

Hãy giữ điều kiện so sánh tương đương, tách cold start khỏi steady state, đo nhiều lần và phân tích latency distribution cùng throughput và resource cost. Khi cần chẩn đoán sâu, có thể bật profiler, tracing hoặc logging trong một lượt riêng và diễn giải kết quả cùng chi phí quan sát. **Một con số hiệu năng chỉ có giá trị khi ta biết input nào tạo ra nó, tải nền nào cùng tồn tại và công cụ đo đã tác động tới hệ thống ra sao.**
