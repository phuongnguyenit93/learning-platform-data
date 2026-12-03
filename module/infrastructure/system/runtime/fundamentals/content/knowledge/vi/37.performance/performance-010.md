# Kiểm chứng thay đổi bằng số liệu và nhận diện việc chuyển nút thắt

## 1. Vì sao tối ưu phải được kiểm chứng bằng số liệu?

Một thay đổi trông có vẻ nhanh hơn trong code chưa chắc làm hệ thống nhanh hơn khi chạy thật. Bỏ một vòng lặp có thể giảm CPU nhưng làm tăng số lần truy cập database. Thêm cache có thể giảm latency của một endpoint nhưng làm tăng memory pressure và khiến garbage collection hoạt động thường xuyên hơn. Tăng số worker có thể tăng throughput lúc đầu, sau đó làm lock contention, context switching hoặc queueing tăng mạnh.

Tối ưu hiệu năng vì vậy cần được xem như một giả thuyết có thể kiểm chứng: thay đổi nào được kỳ vọng cải thiện chỉ số nào, trong workload nào, với mức đánh đổi nào? Cần đo baseline trước khi thay đổi, đo candidate sau thay đổi trong điều kiện tương đương, rồi kiểm tra xem cải thiện có ổn định và có làm bottleneck chuyển sang nơi khác hay không.

**Bottleneck migration** là hiện tượng nút thắt chi phối hiệu năng thay đổi sau khi một nút thắt cũ được giảm bớt. Một service ban đầu bị giới hạn bởi database; sau khi query được tối ưu, CPU serialization có thể trở thành giới hạn. Khi CPU được tối ưu tiếp, network hoặc lock contention có thể chi phối. Điều này bình thường: tối ưu một hệ thống thường là quá trình liên tục nhận diện và xử lý giới hạn hiện tại.

Bài thuộc chương **Hiệu năng** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các phương pháp áp dụng cho executable native, interpreter, VM, JIT/AOT runtime, service, worker, ứng dụng desktop/mobile và hệ thống phân tán.

Sau bài này, người học có thể:

- Xây dựng giả thuyết tối ưu và chọn metric phù hợp.
- Thiết lập baseline/candidate benchmark có thể lặp lại.
- Chọn workload đại diện và kiểm soát biến gây nhiễu.
- Đọc latency distribution, throughput, resource utilization và saturation.
- Phân biệt bottleneck thực sự với triệu chứng hoặc tương quan.
- Dùng profiler, trace, counter và queue metrics để tìm nguyên nhân.
- Áp dụng Amdahl's Law, Little's Law và tư duy queueing.
- Nhận diện bottleneck migration sau mỗi lần tối ưu.
- Đánh giá trade-off, regression và mức cải thiện có ý nghĩa thực tế.
- Viết báo cáo hiệu năng có số liệu, giới hạn và quyết định rõ ràng.

## 2. Performance optimization là một chu trình thực nghiệm

Một quy trình hiệu năng có thể lặp lại gồm:

1. Xác định mục tiêu sản phẩm hoặc SLO.
2. Chọn workload và điều kiện chạy đại diện.
3. Đo baseline và kiểm tra chất lượng dữ liệu.
4. Đặt giả thuyết về bottleneck.
5. Chọn một thay đổi có thể kiểm chứng.
6. Đo candidate trong cùng điều kiện.
7. So sánh nhiều metric, không chỉ một con số.
8. Xác định bottleneck mới và trade-off.
9. Giữ, điều chỉnh hoặc rollback thay đổi.
10. Lưu kết quả để lần sau có baseline đáng tin.

~~~mermaid
flowchart TD
    A["Goal and SLO"]
    B["Representative workload"]
    C["Measure baseline"]
    D["Form bottleneck hypothesis"]
    E["Make one controlled change"]
    F["Measure candidate"]
    G["Compare and validate"]
    H{"Improvement and no unacceptable regression?"}
    I["Keep change and update baseline"]
    J["Adjust or rollback"]
    K["Find next bottleneck"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|"Yes"| I --> K
    H -->|"No"| J --> D
    K --> D
~~~

Nếu không có baseline, ta không biết thay đổi đã cải thiện hay làm xấu hệ thống. Nếu workload thay đổi giữa hai lần đo, chênh lệch quan sát được có thể do workload chứ không phải code.

## 3. Bắt đầu từ mục tiêu, không bắt đầu từ một con số

Hiệu năng có nhiều chiều:

- Người dùng cần phản hồi nhanh hơn.
- Hệ thống cần xử lý nhiều request hơn.
- Service cần giảm CPU hoặc memory để giảm chi phí.
- Worker cần hoàn tất batch trong một khoảng thời gian.
- Thiết bị cần tiêu thụ ít năng lượng hơn.
- Runtime cần giảm startup time hoặc pause.

Một thay đổi có thể cải thiện một chiều nhưng làm xấu chiều khác. Ví dụ, precompute và cache có thể giảm latency nhưng tăng memory footprint; tăng concurrency có thể tăng throughput nhưng làm p99 xấu hơn.

Trước khi đo, hãy xác định metric chính và các guardrail không được vi phạm. Ví dụ: giảm p95 latency trong khi giữ error rate, memory và chi phí CPU trong giới hạn.

## 4. Chuyển mục tiêu thành giả thuyết có thể bác bỏ

Một giả thuyết tốt nêu rõ:

- **Nguyên nhân nghi ngờ:** thao tác hoặc tài nguyên nào đang giới hạn.
- **Thay đổi:** điều gì sẽ được sửa.
- **Tác động dự kiến:** metric nào thay đổi và theo hướng nào.
- **Phạm vi:** endpoint, workload, runtime mode hoặc cấu hình nào bị ảnh hưởng.
- **Rủi ro:** metric nào có thể xấu đi.

Ví dụ:

> Giả thuyết: p95 của endpoint tìm kiếm cao vì mỗi request thực hiện nhiều query tuần tự. Nếu gộp các query độc lập thành một batch, p95 sẽ giảm trong workload có nhiều kết quả, trong khi database CPU và memory không vượt budget.

Giả thuyết này có thể được bác bỏ nếu query time không chiếm phần lớn latency, hoặc batching làm tăng lock/connection contention.

## 5. Chọn workload đại diện

Benchmark chỉ có ý nghĩa khi workload gần với điều hệ thống thực sự phải xử lý. Cần mô tả:

- Tỷ lệ loại request/operation.
- Kích thước input và output.
- Phân phối dữ liệu, cache hit/miss và locality.
- Concurrency và arrival rate.
- Tỷ lệ lỗi, timeout và retry.
- Thời lượng chạy và burst pattern.
- Trạng thái hệ thống trước khi bắt đầu.

Một benchmark chỉ dùng input nhỏ, cache nóng và một thread có thể không đại diện cho production với payload lớn, cache miss và nhiều request đồng thời.

## 6. Workload profile và workload mix

Một hệ thống thường có nhiều loại operation với chi phí khác nhau. Workload mix mô tả tỷ lệ giữa chúng.

Ví dụ:

| Operation | Tỷ lệ giả định | Đặc điểm |
| --- | ---: | --- |
| Read/cache hit | 70% | Ít I/O, nhiều thao tác memory. |
| Read/cache miss | 20% | Truy cập database hoặc storage. |
| Write/update | 8% | Có validation và transaction. |
| Report/export | 2% | CPU và I/O cao, payload lớn. |

Các tỷ lệ chỉ là ví dụ. Nếu benchmark tăng tỷ lệ report từ 2% lên 30%, kết quả throughput và latency có thể thay đổi dù code không đổi. Hãy giữ workload mix cố định khi so sánh và ghi rõ mọi thay đổi.

## 7. Baseline phải mô tả cả code lẫn môi trường

Baseline là kết quả tham chiếu của một phiên bản/cấu hình đã xác định. Cần ghi:

- Source revision hoặc binary build ID.
- Runtime version và execution mode.
- Compiler/JIT options.
- OS/kernel và CPU architecture.
- CPU/memory quota, container/VM và power mode.
- Dependency version và service configuration.
- Dataset, seed và workload generator.
- Warm-up policy và cache state.
- Số lần lặp, thời lượng và thời điểm chạy.

Một con số latency không có metadata sẽ khó tái lập và dễ bị diễn giải sai.

## 8. Đo baseline và candidate công bằng

Để so sánh:

1. Dùng cùng workload, input và dataset.
2. Dùng cùng phần cứng hoặc môi trường tương đương.
3. Giữ nguyên runtime, dependency và cấu hình ngoài thay đổi đang thử.
4. Áp dụng cùng warm-up và cache policy.
5. Chạy đủ lâu để loại bỏ startup transient nếu mục tiêu là steady state.
6. Lặp lại nhiều lần.
7. Nếu có thể, xen kẽ hoặc ngẫu nhiên thứ tự baseline/candidate để giảm bias do nhiệt độ, tải nền hoặc thay đổi môi trường.

Không nên chạy baseline vào giờ thấp tải và candidate vào giờ cao tải rồi so trực tiếp. Nếu môi trường dùng chung, hãy ghi nhận noisy neighbor và tải nền.

## 9. Chỉ thay đổi một yếu tố có thể diễn giải

Nếu một lần release đồng thời đổi algorithm, runtime version, database index, worker count và cache policy, kết quả tốt hơn không cho biết yếu tố nào tạo ra cải thiện.

Khi có thể, thay đổi từng yếu tố độc lập. Với các thay đổi tương tác, dùng thí nghiệm có thiết kế rõ như factorial experiment hoặc so sánh từng tổ hợp. Ghi lại commit/config cho từng candidate.

Không phải lúc nào cũng có thể thay đổi một yếu tố duy nhất; nhưng phải biết những yếu tố nào thay đổi cùng lúc để tránh kết luận nhân quả quá mức.

## 10. Latency: đo phân phối thay vì chỉ đo trung bình

Latency là thời gian một operation hoàn tất. Phân phối latency thường quan trọng hơn một giá trị trung bình:

- **Mean:** trung bình số học.
- **Median/p50:** một nửa quan sát không vượt quá giá trị này.
- **p90/p95/p99:** các percentile thể hiện phần đuôi của phân phối.
- **Max:** quan sát lớn nhất, rất nhạy với outlier và thời lượng đo.

Mean có thể giảm trong khi p99 tăng. Điều đó có thể xảy ra khi phần lớn request nhanh hơn nhưng một nhóm nhỏ bị queueing, GC pause hoặc dependency chậm.

Hãy chọn percentile gắn với mục tiêu sản phẩm/SLO và luôn ghi số lượng mẫu. p99 từ vài chục request không có độ ổn định như p99 từ hàng triệu request.

## 11. Throughput và goodput

**Throughput** là số operation hoàn thành trên một đơn vị thời gian, ví dụ requests/second hoặc jobs/minute.

**Goodput** là phần công việc hữu ích hoàn tất thành công, loại trừ lỗi, retry hoặc dữ liệu không hợp lệ theo định nghĩa hệ thống.

Throughput cao không nhất thiết tốt nếu error rate tăng hoặc hệ thống trả kết quả sai. Khi benchmark, hãy ghi cả request attempted, completed, successful, failed và retried.

Nếu hệ thống nhận 10.000 request/giây nhưng chỉ hoàn tất thành công 7.000, chỉ nhìn ingress rate sẽ đánh giá sai năng lực thực tế.

## 12. Resource utilization và saturation

Các metric tài nguyên thường dùng:

- CPU utilization và CPU time.
- Memory working set, RSS, heap và allocation rate.
- GC frequency/pause hoặc allocator activity.
- Disk IOPS, throughput và queue depth.
- Network throughput, retransmission và connection count.
- Lock contention, context switch và thread scheduling.
- Queue depth, worker utilization và connection pool occupancy.

Utilization cho biết tài nguyên đang được dùng; saturation cho biết nhu cầu có vượt khả năng phục vụ hay không, thường biểu hiện qua queue, wait time hoặc throttling.

CPU 90% có thể là workload đang sử dụng CPU hiệu quả; CPU 30% vẫn có thể đi cùng latency cao nếu request chờ một database connection hoặc lock độc quyền.

## 13. Đừng nhầm tương quan với bottleneck

Một metric tăng cùng lúc với latency không chứng minh nó gây ra latency. Ví dụ:

- Memory tăng có thể do traffic tăng, không phải leak.
- CPU tăng có thể là hệ quả của retry storm do dependency chậm.
- Queue depth tăng có thể do producer burst, không nhất thiết consumer chậm hơn.
- GC pause có thể trùng với latency spike nhưng không phải nguyên nhân duy nhất.

Hãy tìm bằng chứng trên đường đi của request: trace/span duration, profile, queue wait, lock owner, I/O wait hoặc controlled experiment. Một bottleneck đáng tin cần có cơ chế giải thích được và thay đổi đo được khi can thiệp đúng vào nó.

## 14. Dùng profiler để xác định nơi tiêu tốn tài nguyên

Profiler có thể giúp xác định:

- CPU hot spots.
- Allocation hot spots.
- Heap retention.
- Lock contention.
- Blocking và I/O wait.
- Native versus managed execution.
- Call frequency và cost per call.

CPU profiler không tự giải thích mọi latency. Nếu request chủ yếu chờ network, CPU profile có thể cho thấy rất ít hoạt động. Kết hợp CPU profile với trace, scheduler data và resource metrics.

Profiler cũng có overhead; dùng cùng cấu hình giữa baseline và candidate, hoặc định lượng observer effect trước khi so sánh.

## 15. CPU-bound, I/O-bound và wait-bound

Một workload có thể bị giới hạn bởi:

- **CPU-bound:** cần nhiều instruction hơn khả năng CPU cung cấp.
- **I/O-bound:** chờ disk, network hoặc storage.
- **Wait/coordination-bound:** chờ lock, semaphore, queue, worker hoặc service khác.
- **Memory-bound:** giới hạn bởi bandwidth, latency, cache miss hoặc memory capacity.

Tối ưu CPU loop không giúp nhiều nếu request chủ yếu chờ database. Tăng thread count không giúp nếu storage đã bão hòa; có thể làm contention và queueing tệ hơn.

Hãy xác định thời gian operation được tiêu thụ ở đâu trước khi chọn kỹ thuật tối ưu.

## 16. Amdahl's Law và giới hạn cải thiện tổng thể

Amdahl's Law mô tả giới hạn speedup khi chỉ một phần workload được cải thiện. Nếu phần được tối ưu chiếm tỷ lệ \(P\) thời gian và được tăng tốc \(S\) lần, speedup tổng thể lý tưởng là:

\[
Speedup = \frac{1}{(1-P)+\frac{P}{S}}
\]

Ví dụ, nếu một bước chiếm 40% thời gian và được làm nhanh gấp 4 lần:

\[
Speedup = \frac{1}{0.6+\frac{0.4}{4}} \approx 1.43
\]

Toàn bộ chương trình chỉ nhanh hơn khoảng 1,43 lần trong mô hình lý tưởng. Phần 60% còn lại trở thành tỷ trọng lớn hơn sau tối ưu.

Đây là lý do một bottleneck được xử lý có thể làm bottleneck khác trở nên nổi bật. Thực tế có thêm queueing, parallelism, contention và chi phí phụ nên kết quả có thể khác công thức đơn giản.

## 17. Little's Law và mối liên hệ giữa concurrency, throughput, latency

Trong một hệ thống ổn định, Little's Law mô tả:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số lượng công việc trung bình đang ở trong hệ thống.
- \(\lambda\): throughput/arrival rate trung bình trong cùng phạm vi.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Nếu throughput giữ nguyên nhưng latency tăng, số công việc đang tồn tại trong hệ thống thường tăng. Queue và in-flight request có thể tích tụ, tiêu thụ memory và làm timeout tăng.

Little's Law không nói rằng tăng concurrency luôn tăng throughput. Khi tài nguyên bão hòa, tăng số request đồng thời có thể chỉ làm queue dài hơn và latency cao hơn.

## 18. Queueing và saturation

Khi arrival rate tiến gần service capacity, queueing delay có thể tăng nhanh. Một service có thể xử lý tốt ở tải vừa phải nhưng p99 tăng mạnh khi gần bão hòa.

~~~mermaid
flowchart LR
    A["Incoming work"]
    B["Queue"]
    C["Workers / service capacity"]
    D["Completed work"]
    E["Queue grows when arrival exceeds service"]
    A --> B --> C --> D
    B -.-> E
~~~

Để chẩn đoán, đo riêng:

- Queue wait time.
- Service/processing time.
- End-to-end latency.
- Arrival rate và completion rate.
- Active worker và queued work.

Nếu service time ổn định nhưng end-to-end latency tăng, queueing hoặc upstream wait có thể là nguyên nhân. Nếu service time tăng, cần xem tài nguyên và dependency bên trong.

## 19. Vì sao bottleneck dịch chuyển?

Một request đi qua nhiều phase. Tổng thời gian có thể gồm parsing, computation, lock wait, database, network, serialization và response write.

Ban đầu, database có thể chiếm 70% latency. Sau khi query được cache hoặc tối ưu, phần database giảm còn 15%; CPU serialization vốn chiếm 10% nay trở thành phần lớn hơn. Nếu tối ưu serialization, network hoặc queueing có thể trở thành giới hạn tiếp theo.

~~~mermaid
flowchart TD
    A["Initial system"]
    B["Database dominates"]
    C["Optimize database"]
    D["CPU / serialization becomes visible"]
    E["Optimize CPU path"]
    F["Network / queue / lock becomes limiting"]
    A --> B --> C --> D --> E --> F
~~~

Bottleneck migration không nhất thiết có nghĩa hệ thống bị chậm đi. Nó thường cho thấy một giới hạn cũ đã được giảm và giới hạn kế tiếp đang chi phối tổng hiệu năng.

## 20. Ví dụ định lượng về bottleneck migration

Giả sử latency ban đầu của một request:

| Phase | Trước tối ưu | Sau tối ưu database |
| --- | ---: | ---: |
| Database | 70 ms | 15 ms |
| CPU/serialization | 10 ms | 10 ms |
| Network/other | 20 ms | 20 ms |
| Tổng | 100 ms | 45 ms |

Database không còn chiếm phần lớn thời gian. CPU/serialization hiện chiếm khoảng 22% tổng latency, tăng tỷ trọng dù thời gian tuyệt đối chưa đổi. Network/other cũng chiếm tỷ trọng lớn hơn.

Không nên tiếp tục tối ưu database chỉ vì trước đó nó là bottleneck. Cần đo lại profile và trace trên candidate để chọn mục tiêu tiếp theo.

## 21. Bottleneck có thể chuyển giữa tài nguyên

Một số chuỗi chuyển dịch thường gặp:

- CPU optimization làm tăng memory allocation hoặc cache footprint.
- Cache làm giảm I/O nhưng tăng memory pressure và GC.
- Tăng concurrency làm tăng throughput tới một điểm, sau đó lock contention tăng.
- Batch làm giảm số lần gọi network nhưng tăng payload, memory và tail latency.
- Compression giảm network bytes nhưng tăng CPU.
- Async I/O giảm thread blocking nhưng tăng queue, callback và state management.
- Connection pooling giảm handshake nhưng có thể tạo pool contention hoặc giữ connection quá lâu.

Mỗi kỹ thuật đều thay đổi cấu trúc chi phí. Hãy đo cả tài nguyên được tiết kiệm lẫn tài nguyên có thể tăng.

## 22. Cache optimization và bottleneck mới

Cache có thể giảm latency khi hit, nhưng cần xem:

- Hit ratio và miss ratio.
- Cache lookup cost.
- Memory footprint và eviction.
- Warm-up time.
- Invalidation và stale data.
- Lock contention trong cache.
- Network cost nếu cache phân tán.

Nếu hit ratio cao, database giảm tải nhưng CPU có thể tăng vì serialization/deserialization hoặc cache key computation. Nếu cache dùng một lock toàn cục, nhiều thread có thể tranh chấp. Cache không loại bỏ chi phí; nó chuyển chi phí sang nơi khác.

## 23. Parallelism và concurrency có giới hạn

Tăng số worker có thể giúp tận dụng CPU hoặc che latency I/O, nhưng cũng làm tăng:

- Context switching.
- Lock contention.
- Memory per worker.
- Queue và in-flight request.
- Connection pool demand.
- Cache-line bouncing.
- Scheduling overhead.

Tối ưu cần tìm mức concurrency phù hợp với tài nguyên và workload. Mức tối ưu cho CPU-bound workload có thể khác I/O-bound workload.

Không nên mặc định số worker bằng số core hoặc tăng thread count cho tới khi throughput không tăng. Cần đo saturation và tail latency.

## 24. CPU optimization có thể làm lộ memory bottleneck

Sau khi giảm instruction count, chương trình có thể xử lý nhanh hơn và tạo nhiều request đồng thời hơn. Memory bandwidth, cache miss hoặc allocator có thể trở thành giới hạn.

Các dấu hiệu:

- CPU utilization cao nhưng IPC thấp.
- Cache miss tăng.
- Memory bandwidth gần giới hạn.
- Allocation rate và GC tăng.
- Working set lớn hơn LLC/cache capacity.

Một thuật toán có ít phép tính hơn nhưng truy cập dữ liệu rời rạc có thể chậm hơn do cache locality kém. Hãy xem profile và hardware counter khi có thể, thay vì chỉ đếm số dòng code hoặc operation.

## 25. I/O optimization có thể làm lộ CPU hoặc network bottleneck

Batching, compression, buffering và asynchronous I/O có thể giảm số lần syscall hoặc disk access. Khi I/O wait giảm, CPU có thể trở thành bottleneck mới.

Ví dụ:

- Nén response giảm bytes gửi nhưng tăng CPU.
- Batch ghi file giảm syscall nhưng tăng memory buffer.
- Prefetch giảm chờ disk nhưng tăng cache pressure.
- Async I/O tăng concurrency nhưng có thể làm remote service quá tải.

Sau khi tối ưu I/O, hãy đo lại CPU, memory, queue và end-to-end latency.

## 26. Database và remote dependency bottleneck

Một service có thể bị giới hạn bởi:

- Query plan hoặc index.
- Connection pool.
- Lock/transaction contention.
- Network RTT.
- Remote service capacity.
- Rate limit hoặc retry.
- Serialization và protocol overhead.

Đừng chỉ nhìn tổng database duration. Tách connection wait, query execution, lock wait, result transfer và client-side decoding nếu instrumentation hỗ trợ.

Nếu dependency ngoài là bottleneck, tối ưu code caller có thể không cải thiện nhiều. Có thể cần cache, batching, concurrency limit, protocol change hoặc phối hợp thay đổi ở dependency.

## 27. Tail latency và bottleneck hiếm

p50 tốt không bảo đảm p99 tốt. Tail latency có thể bị chi phối bởi:

- GC pause hoặc allocator slow path.
- Lock convoy.
- Queue burst.
- Page fault hoặc disk flush.
- Network retransmission.
- Retry hoặc timeout.
- Cold cache và lazy initialization.
- Noisy neighbor trong container/VM.

Một tối ưu có thể giảm mean nhưng làm p99 xấu hơn nếu tạo burst hoặc tăng contention. Hãy xem latency theo percentile và cohort, không chỉ một số tổng.

## 28. Warm-up và trạng thái hệ thống

Runtime có thể cần warm-up do JIT compilation, class/module loading, cache population, connection establishment hoặc lazy initialization.

Benchmark steady-state cần xác định rõ warm-up policy. Benchmark startup hoặc first-request cần giữ lại chi phí cold start. Không được loại bỏ warm-up nếu sản phẩm thực tế thường xuyên restart hoặc chạy job ngắn.

Khi so sánh candidate, phải dùng cùng warm-up duration/criterion và cùng cache state. Nếu candidate có warm-up dài hơn, cần đo riêng startup và steady-state để tránh che khuất trade-off.

## 29. Noise và biến thiên trong benchmark

Kết quả có thể dao động do:

- CPU frequency scaling và thermal throttling.
- Background process.
- VM/container noisy neighbor.
- Network variability.
- Disk cache và page cache.
- GC timing và JIT compilation.
- Randomized workload/data.
- Scheduler và interrupt activity.

Một lần chạy không đủ để kết luận. Hãy lặp lại, xem phân phối giữa các lần chạy và ghi nhận điều kiện môi trường. Nếu variance lớn hơn mức cải thiện, kết quả chưa đủ mạnh để quyết định.

## 30. Sample size, confidence và effect size

Số mẫu cần đủ để ước lượng metric với độ bất định chấp nhận được. p99 cần nhiều quan sát hơn p50 vì nó mô tả vùng đuôi.

Khi so sánh:

- Báo số lần chạy và số request/operation.
- Báo median hoặc trung bình giữa các lần chạy theo cách nhất quán.
- Dùng confidence interval hoặc bootstrap phù hợp nếu cần.
- Báo effect size tuyệt đối và tương đối.
- Phân biệt cải thiện có ý nghĩa thống kê với cải thiện có ý nghĩa vận hành.

Một thay đổi giảm p50 từ 10,0 ms xuống 9,9 ms có thể không đáng kể nếu SLO là 200 ms và variance cao. Ngược lại, giảm p99 từ 1.000 ms xuống 700 ms có thể rất quan trọng dù mean chỉ đổi ít.

## 31. Phần trăm cải thiện và cách trình bày

Nếu metric càng thấp càng tốt:

\[
Improvement(\%) = \frac{Baseline-Candidate}{Baseline}\times100
\]

Nếu metric càng cao càng tốt:

\[
Improvement(\%) = \frac{Candidate-Baseline}{Baseline}\times100
\]

Ví dụ latency giảm từ 120 ms xuống 90 ms:

\[
\frac{120-90}{120}\times100 = 25\%
\]

Luôn ghi đơn vị, phạm vi workload và metric. Không trộn “speedup 1,25x”, “latency giảm 25%” và “throughput tăng 25%” như thể chúng là cùng một đại lượng.

## 32. Benchmark closed-loop và open-loop

Closed-loop generator gửi request tiếp theo sau khi request trước hoàn tất. Khi server chậm, generator tự giảm tốc độ gửi; điều này có thể che khuất queueing và tail latency dưới overload.

Open-loop generator tạo request theo arrival rate được định trước, độc lập với thời gian response. Nó giúp quan sát hệ thống khi tải đến không đổi, nhưng cần kiểm soát coordinated omission và giới hạn queue của generator.

Chọn load model phù hợp với hành vi production. Nếu user thực tế gửi request theo tương tác, closed-loop có thể hữu ích; nếu hệ thống nhận event stream hoặc traffic arrival độc lập, open-loop thường cần thiết.

## 33. Coordinated omission và kết quả latency bị thiếu

Nếu benchmark chỉ gửi request mới sau khi request trước xong, trong lúc server bị stall thì generator cũng ngừng gửi. Các request đáng lẽ đến trong thời gian stall không được đo, khiến latency tail có vẻ tốt hơn thực tế.

Đây là coordinated omission. Có thể giảm bằng open-loop arrival schedule và cách ghi nhận latency có tính đến request bị trễ hoặc chưa được gửi đúng thời điểm dự kiến.

Không nên so sánh kết quả từ hai load model khác nhau mà không nêu rõ. Một benchmark có thể báo p99 thấp hơn chỉ vì generator không tạo đủ request trong thời gian hệ thống bị nghẽn.

## 34. Warm-up, cold-start và steady-state phải tách riêng

Ba mục tiêu đo khác nhau:

- **Cold-start:** thời gian từ lúc bắt đầu process/runtime tới readiness hoặc kết quả đầu tiên.
- **First-use:** chi phí lần đầu dùng module, connection, cache hoặc code path.
- **Steady-state:** hiệu năng sau khi hệ thống đã đạt trạng thái hoạt động ổn định.

Không nên gộp chúng thành một benchmark duy nhất. Một thay đổi có thể làm cold-start chậm hơn nhưng steady-state nhanh hơn; quyết định phụ thuộc mục tiêu sản phẩm.

## 35. Controlled experiment và thứ tự chạy

Khi môi trường có drift, có thể chạy baseline và candidate xen kẽ:

~~~text
baseline -> candidate -> candidate -> baseline
baseline -> candidate -> baseline -> candidate
~~~

Hoặc randomize thứ tự theo block để giảm ảnh hưởng của nhiệt độ, tải nền và cache. Với benchmark tốn thời gian, hãy giữ cùng seed và workload, đồng thời ghi rõ các lần chạy bị loại cùng lý do.

Không nên loại outlier chỉ vì nó làm kết quả xấu. Chỉ loại khi có nguyên nhân ngoài thí nghiệm được xác định rõ, ví dụ máy bị update hoặc benchmark generator gặp lỗi.

## 36. Kiểm tra bottleneck bằng nhiều lớp bằng chứng

Một kết luận bottleneck nên có ít nhất một cơ chế và một phép kiểm chứng:

1. Metric cho thấy tài nguyên hoặc phase đang chiếm chi phí.
2. Profile/trace chỉ ra call path hoặc wait state liên quan.
3. Controlled change tác động đúng vào cơ chế đó.
4. Metric dự kiến thay đổi theo hướng dự đoán.
5. Guardrail không xấu đi quá giới hạn.

Ví dụ: queue wait cao, worker utilization đạt trần và service time ổn định. Tăng worker có kiểm soát làm queue wait giảm nhưng CPU chưa bão hòa. Đây là bằng chứng worker capacity là bottleneck tại tải đó. Nếu tăng worker làm CPU saturation và p99 xấu đi, điểm tối ưu đã bị vượt qua.

## 37. Không tối ưu chỉ số cục bộ bằng cách đẩy chi phí ra ngoài

Một endpoint có thể nhanh hơn nhưng:

- Tạo nhiều request hơn tới downstream.
- Giữ cache lớn hơn trong memory.
- Chuyển xử lý sang background queue làm tăng thời gian hoàn tất thực.
- Trả response sớm nhưng để công việc nền tiếp tục.
- Giảm latency bằng cách giảm validation hoặc durability.

Đánh giá phải theo user-visible completion và toàn hệ thống. Nếu API trả nhanh nhưng job chưa hoàn tất, cần phân biệt response latency với end-to-end task latency.

## 38. Performance budget và guardrail

Đặt budget theo loại hệ thống:

- p50/p95/p99 latency.
- Throughput/goodput.
- Error/timeout rate.
- CPU và memory per request.
- Allocation hoặc GC pause.
- Queue depth và wait time.
- Startup/readiness time.
- Storage/network cost.

Guardrail giúp phát hiện một candidate cải thiện metric chính nhưng làm xấu metric quan trọng khác. Ví dụ, không chấp nhận giảm p95 5% nếu memory tăng gấp đôi hoặc error rate vượt ngưỡng.

Budget nên gắn với SLO, chi phí và trải nghiệm thực tế; không chọn con số chỉ vì dễ đo.

## 39. Regression testing cho hiệu năng

Performance regression test có thể chạy trong CI hoặc môi trường benchmark riêng. Để tránh false positive:

- Dùng runner ổn định hoặc theo dõi đặc tính runner.
- Có warm-up và lặp lại nhất quán.
- So sánh với baseline cùng môi trường.
- Dùng threshold có khoảng dung sai phù hợp variance.
- Theo dõi nhiều metric và guardrail.
- Lưu raw result để phân tích.
- Không fail build chỉ vì một outlier đơn lẻ nếu measurement noise chưa được xử lý.

Microbenchmark tốt cho một operation nhỏ nhưng không thay thế load/integration benchmark của toàn hệ thống. Cần cả hai mức nếu thay đổi có ảnh hưởng rộng.

## 40. Benchmark micro, component và end-to-end

| Mức | Phạm vi | Phát hiện tốt | Điểm mù |
| --- | --- | --- | --- |
| Microbenchmark | Một function/operation nhỏ | Chi phí instruction, allocation hoặc algorithm. | Không có queue/dependency thực. |
| Component benchmark | Một runtime/service/module | Tương tác nội bộ, pool, cache và I/O. | Có thể thiếu network/system integration. |
| End-to-end benchmark | Luồng hoàn chỉnh | User-visible latency và throughput. | Khó cô lập nguyên nhân và dễ nhiễu. |

Không nên chọn một mức duy nhất. Microbenchmark giúp hiểu cơ chế; component benchmark xác nhận tương tác; end-to-end xác nhận lợi ích thực tế.

## 41. Chi phí và hiệu quả của tối ưu

Một tối ưu có thể giảm CPU nhưng tăng:

- Memory footprint.
- Complexity và maintenance cost.
- Startup time.
- Build/package size.
- Operational risk.
- Dependency hoặc consistency burden.

Đánh giá hiệu quả cần tính cả lợi ích và chi phí. Một cải thiện 2% ở một đường hiếm có thể không đáng với độ phức tạp tăng lớn; một cải thiện nhỏ trên hot path chạy hàng tỷ lần có thể đáng giá.

## 42. Bottleneck ở runtime và execution mode

Runtime mode có thể ảnh hưởng profile:

- Interpreter có thể tiêu tốn CPU ở dispatch và type handling.
- JIT có thể có warm-up và compilation overhead.
- AOT có thể giảm startup nhưng phụ thuộc target native.
- GC có thể tạo pause hoặc background CPU.
- Runtime scheduler có thể giới hạn concurrency.
- FFI/native boundary có thể thêm marshalling và transition cost.

Khi so sánh runtime hoặc execution mode, phải tách startup, warm-up và steady-state; giữ cùng workload và dependency. Không nên kết luận JIT/AOT nhanh hơn chỉ từ một benchmark ngắn không kiểm soát compilation state.

## 43. Ví dụ: tối ưu một API service qua ba vòng

Giả sử API có latency p95 ban đầu 240 ms:

**Vòng 1 — Database.** Trace cho thấy database chiếm 150 ms. Thêm index và gộp query giảm database time xuống 45 ms; p95 tổng giảm còn 130 ms.

**Vòng 2 — Serialization.** Sau khi database giảm, CPU profile cho thấy JSON serialization và object allocation nổi bật. Dùng projection và tránh tạo object trung gian giảm p95 xuống 105 ms, nhưng memory allocation cũng cần được theo dõi.

**Vòng 3 — Queueing.** Khi tải tăng, p95 lại lên 180 ms dù service time khoảng 100 ms. Queue wait tăng và worker pool bão hòa. Tối ưu tiếp database không giúp; cần điều chỉnh concurrency, backpressure hoặc capacity.

Các con số chỉ minh họa. Điều quan trọng là mỗi vòng dùng bằng chứng mới để chọn bottleneck hiện tại.

## 44. Cách đọc kết quả khi metric mâu thuẫn

| Kết quả | Cách diễn giải có thể |
| --- | --- |
| p50 giảm, p99 tăng | Phần lớn request nhanh hơn nhưng tail cohort xấu đi. |
| Throughput tăng, error rate tăng | Hệ thống nhận nhiều hơn nhưng goodput có thể không tăng. |
| CPU giảm, latency không đổi | CPU không phải bottleneck hoặc queue/dependency chi phối. |
| Memory giảm, CPU tăng | Có thể đổi cache/buffer strategy hoặc tăng recomputation. |
| Mean giảm, max tăng | Một số outlier lớn hơn; xem tail distribution và sample count. |
| Service time giảm, end-to-end không đổi | Queue/upstream/downstream wait chi phối. |
| Worker count tăng, throughput đứng yên | Tài nguyên khác đã bão hòa hoặc contention tăng. |

Không nên ép mọi metric phải cải thiện cùng lúc. Hãy quay lại mục tiêu và guardrail để quyết định trade-off có chấp nhận được không.

## 45. Báo cáo performance experiment

Một báo cáo đủ để người khác đánh giá cần có:

| Trường | Nội dung |
| --- | --- |
| Objective | Mục tiêu và SLO liên quan. |
| Hypothesis | Bottleneck nghi ngờ và thay đổi dự kiến. |
| Baseline/candidate | Commit, build, runtime và config. |
| Workload | Mix, input, arrival rate, concurrency và duration. |
| Environment | CPU, memory, OS, container/VM, dependencies. |
| Method | Warm-up, repetitions, load model và sampling. |
| Results | Latency percentiles, throughput, error, resource metrics. |
| Uncertainty | Variance, sample size, confidence interval và outlier policy. |
| Trade-offs | Metric cải thiện và metric xấu đi. |
| Bottleneck migration | Giới hạn cũ và giới hạn mới. |
| Decision | Keep, adjust, rollback hoặc cần đo thêm. |

Đính kèm raw data hoặc đường dẫn artifact có quyền truy cập phù hợp. Không chỉ lưu screenshot dashboard vì khó tái phân tích.

## 46. Những nhầm lẫn thường gặp

**“Code ít dòng hơn thì nhanh hơn.”** Không. Hiệu năng phụ thuộc instruction, memory access, allocation, I/O và runtime behavior.

**“CPU utilization cao luôn là bottleneck.”** Không. Có thể CPU đang được sử dụng hiệu quả; cần xem saturation, queue và latency.

**“Throughput tăng nghĩa là hệ thống tốt hơn.”** Không nếu error rate, tail latency hoặc goodput xấu đi.

**“Mean latency đủ để so sánh.”** Không. Phải xem phân phối và tail.

**“Một lần benchmark đủ kết luận.”** Không. Noise và environmental drift có thể lớn hơn effect.

**“Tối ưu database xong là hệ thống đã tối ưu.”** Không. CPU, serialization, network, queue hoặc lock có thể trở thành bottleneck mới.

**“Tăng worker luôn tăng throughput.”** Không. Khi tài nguyên bão hòa, concurrency tăng có thể chỉ làm queue và contention tăng.

**“Cache loại bỏ chi phí.”** Không. Cache chuyển chi phí sang memory, lookup, invalidation và GC.

**“Profiler chỉ ra nguyên nhân gốc.”** Không. Profiler chỉ cung cấp bằng chứng; cần kiểm chứng bằng experiment.

**“Candidate p95 tốt hơn thì có thể release.”** Chưa đủ nếu error, memory, cost hoặc p99 vượt guardrail.

**“Benchmark closed-loop luôn phản ánh overload.”** Không. Generator có thể tự chậm lại và che coordinated omission.

**“Bottleneck migration nghĩa là tối ưu thất bại.”** Không. Nó thường cho thấy giới hạn trước đã được giảm và giới hạn tiếp theo đang chi phối.

## 47. Tình huống tự kiểm tra

**Tình huống A — Không có baseline.** Một bản build mới được báo là nhanh hơn 20% dựa trên cảm nhận. Có thể kết luận không? **Không.** Cần baseline/candidate với workload và môi trường tương đương.

**Tình huống B — p50 và p99.** p50 giảm 10% nhưng p99 tăng 30%. Cần xem gì? **Phân phối theo cohort, queue, lock, GC, retry và dependency tail; không thể chỉ kết luận cải thiện.**

**Tình huống C — CPU thấp.** Service có CPU 25% nhưng latency cao. Có thể đang bottleneck ở đâu? **Database/network wait, lock, queue, connection pool hoặc worker scheduling.**

**Tình huống D — Database tối ưu.** Database time giảm mạnh nhưng tổng latency chỉ giảm ít. Điều gì có thể giải thích? **Các phase khác như serialization, queueing hoặc network hiện chiếm phần lớn hơn.**

**Tình huống E — Tăng worker.** Throughput tăng ở 8 worker nhưng đứng yên ở 32, p99 tăng. Cần kiểm tra gì? **CPU/memory saturation, lock contention, context switch, connection pool và queue.**

**Tình huống F — Cache.** Cache hit ratio tăng nhưng memory và GC pause tăng. Có thể xem cache là thành công không? **Chưa đủ.** Cần đánh giá latency/goodput cùng memory budget, eviction và GC.

**Tình huống G — Benchmark variance.** Candidate nhanh hơn 2%, trong khi các lần chạy dao động 5%. Có đủ bằng chứng không? **Chưa.** Cần giảm noise, tăng mẫu hoặc cải thiện measurement design.

**Tình huống H — Amdahl.** Một phase chiếm 20% tổng thời gian được làm nhanh gấp 10 lần. Speedup tổng thể tối đa trong mô hình lý tưởng là bao nhiêu? **Khoảng 1,22 lần**, vì 80% thời gian còn lại không đổi.

**Tình huống I — Little's Law.** Throughput ổn định nhưng latency trung bình tăng. Số in-flight work có xu hướng thế nào? **Tăng**, nếu đo cùng một phạm vi hệ thống và trạng thái ổn định.

**Tình huống J — Closed-loop.** Server stall 5 giây, generator chờ response mới gửi request tiếp. Vì sao p99 có thể bị đánh giá thấp? **Request đáng lẽ đến trong thời gian stall không được gửi/đo; đây là coordinated omission.**

**Tình huống K — CPU optimization.** Sau khi giảm CPU time, memory bandwidth và cache miss trở thành giới hạn. Đây có phải kết quả bất thường không? **Không.** Bottleneck đã dịch chuyển sang memory subsystem.

**Tình huống L — Quyết định release.** Candidate giảm p95 8% nhưng error rate tăng gấp đôi và memory vượt budget. Có nên giữ không? **Không theo guardrail hiện tại; cần tìm nguyên nhân hoặc điều chỉnh trước khi chấp nhận.**

## 48. Ghi nhớ

Tối ưu hiệu năng là một chu trình thực nghiệm: xác định mục tiêu, chọn workload đại diện, đo baseline, đặt giả thuyết, thay đổi có kiểm soát, đo candidate và kiểm tra cả lợi ích lẫn trade-off. Latency cần được xem như phân phối; throughput cần đi cùng goodput và error rate; utilization cần được đọc cùng saturation, queue và wait time. Một metric đơn lẻ không đủ chứng minh bottleneck.

Khi một bottleneck được giảm, tỷ trọng hoặc mức ảnh hưởng của bottleneck khác tăng lên. Amdahl's Law giải thích giới hạn cải thiện tổng thể; Little's Law và queueing giúp liên hệ throughput, latency và concurrency. Cache, batching, parallelism và async I/O đều có thể chuyển chi phí giữa CPU, memory, network, lock và queue. Hãy đo lại sau mỗi thay đổi, xác nhận bằng profile/trace và controlled experiment, giữ performance budget/guardrail, đồng thời báo cáo sample size, variance, môi trường và bottleneck mới. Một tối ưu chỉ đáng tin khi số liệu có thể tái lập và cải thiện đó có ý nghĩa với workload thực tế.
