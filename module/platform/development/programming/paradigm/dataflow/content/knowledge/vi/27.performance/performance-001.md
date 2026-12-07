# Thông lượng, độ trễ và độ biến thiên thời gian xử lý

## 1. Đo hiệu năng dataflow bằng những câu hỏi đúng

Một pipeline có thể xử lý hàng chục nghìn record mỗi giây nhưng vẫn không đáp ứng yêu cầu nếu phần lớn record phải chờ lâu trong queue. Ngược lại, một pipeline có latency thấp ở tải nhẹ có thể nhanh chóng mất ổn định khi source phát nhanh hơn một stage phía sau. Vì vậy, hiệu năng dataflow phải được nhìn qua cả tốc độ xử lý, thời gian hoàn tất từng record và mức dao động của thời gian đó.

Ba đại lượng trung tâm là:

- **Throughput (thông lượng):** số lượng record hoặc byte được xử lý trong một đơn vị thời gian.
- **Latency (độ trễ):** thời gian từ một mốc bắt đầu đã xác định đến khi record hoàn tất ở mốc kết thúc.
- **Processing-time variance (độ biến thiên thời gian xử lý):** mức độ thời gian xử lý thay đổi giữa các record hoặc giữa các lần chạy.

Ba đại lượng liên hệ chặt chẽ nhưng không thể thay thế cho nhau. Throughput cao không bảo đảm latency thấp. Latency trung bình thấp không bảo đảm p99 tốt. Một stage có service time trung bình ổn định nhưng thỉnh thoảng bị GC pause hoặc I/O chậm có thể tạo ra tail latency rất lớn.

Bài này thuộc chương **Hiệu năng** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân tích thời gian của từng stage, queueing delay, Little’s Law, phân bố latency, bottleneck và cách thiết kế benchmark có thể lặp lại. Ví dụ tập trung vào pipeline Java, CompletableFuture và Reactive Streams.

Sau bài học, bạn có thể:

1. Định nghĩa throughput, latency, service time, queueing delay và variance.
2. Tính throughput thực tế và ước lượng thời gian đầy queue.
3. Áp dụng Little’s Law trong một hệ thống ổn định.
4. Đọc p50, p95, p99 và nhận diện tail latency.
5. Xác định bottleneck trong graph có nhiều stage và nhiều nhánh.
6. Thiết kế benchmark micro, component và end-to-end.
7. Tránh sai lệch do warm-up, coordinated omission và dữ liệu test thiếu đại diện.
8. Đo hiệu năng bằng JMH, metrics và histogram.
9. Điều chỉnh batch size, concurrency, queue và executor dựa trên số liệu.
10. Xác lập capacity và SLO cho pipeline.

## 2. Phân biệt các đại lượng hiệu năng

| Đại lượng | Định nghĩa | Đơn vị thường dùng |
|---|---|---|
| Throughput | Số record hoàn tất trong một đơn vị thời gian | record/s, events/s |
| Data throughput | Lượng dữ liệu hoàn tất trong một đơn vị thời gian | MB/s, GB/s |
| Latency | Thời gian từ mốc bắt đầu đến mốc kết thúc | ms, µs, s |
| Service time | Thời gian một stage thực sự dùng để xử lý một record | ms, µs |
| Queueing delay | Thời gian record chờ trước khi được xử lý | ms, s |
| In-flight | Số record đã nhận nhưng chưa hoàn tất | record |
| Utilization | Tỷ lệ thời gian tài nguyên bận | % |
| Variance | Độ phân tán bình phương quanh giá trị trung bình | ms², s² |
| Standard deviation | Căn bậc hai của variance | ms, s |
| Tail latency | Độ trễ ở phần đuôi phân bố | p95, p99, p99.9 |

Cần nêu rõ phạm vi đo. Throughput có thể là tốc độ source phát, tốc độ một Processor nhận input, tốc độ sink commit hay tốc độ end-to-end. Các số này không nhất thiết bằng nhau.

Tương tự, latency có thể đo từ lúc source đọc dữ liệu, lúc record vào queue, lúc Processor bắt đầu chạy hoặc lúc sink xác nhận commit. Khi so sánh hai hệ thống, phải dùng cùng điểm bắt đầu, điểm kết thúc và đơn vị dữ liệu.

## 3. Latency của một record gồm những gì?

Trong một pipeline nhiều stage, latency end-to-end thường gồm nhiều thành phần:

\[
L_{e2e} =
T_{source} +
T_{queue} +
T_{service} +
T_{transfer} +
T_{sink}
\]

Trong đó:
- \(T_{source}\): thời gian chờ hoặc đọc dữ liệu từ nguồn.
- \(T_{queue}\): tổng thời gian chờ ở các queue.
- \(T_{service}\): thời gian thực thi logic ở các stage.
- \(T_{transfer}\): serialization, network, copy hoặc handoff giữa stage.
- \(T_{sink}\): thời gian ghi và xác nhận ở đích.

Đây là cách phân rã để điều tra; ranh giới cụ thể phụ thuộc cách instrument. Một số thời gian có thể chồng lấp khi pipeline chạy song song. Không được cộng các duration chồng lấp như thể chúng luôn diễn ra tuần tự.

Ví dụ một record đi qua ba stage:

```text
Source read             3 ms
Queue before validate   2 ms
Validate service        1 ms
Queue before enrich    18 ms
Enrich service          4 ms
Queue before sink      35 ms
Sink commit             7 ms
--------------------------------
End-to-end              70 ms
```

Trong ví dụ này, tổng service time chỉ là 12 ms, nhưng record mất 70 ms end-to-end. Nếu chỉ tối ưu code validate hoặc enrich, phần cải thiện tối đa rất nhỏ vì phần lớn thời gian nằm ở queue.

### 3.1. Service time không phải latency

Service time đo khoảng thời gian stage thực sự làm việc trên record. Latency còn bao gồm thời gian record chờ được cấp worker, chờ queue, chờ connection hoặc chờ tài nguyên bên ngoài.

Một Processor có service time 2 ms nhưng queueing delay 500 ms vẫn tạo latency xấp xỉ nửa giây. Tăng tốc code của Processor có thể không giải quyết được nguyên nhân nếu worker pool hoặc downstream đang bão hòa.

### 3.2. Đo đúng ranh giới

Gắn timestamp hoặc span tại các boundary có ý nghĩa:
- Source accepted.
- Record được enqueue.
- Consumer bắt đầu xử lý.
- Stage hoàn tất.
- Sink commit.

Trong cùng JVM, dùng đồng hồ monotonic như System.nanoTime để đo duration. Không dùng System.currentTimeMillis để tính khoảng thời gian ngắn vì đồng hồ wall-clock có thể được điều chỉnh.

Wall-clock timestamp hữu ích cho log và đối chiếu sự kiện. Khi đo duration xuyên nhiều host, cần trace/span instrumentation và đồng bộ đồng hồ; phép trừ hai wall-clock timestamp từ các máy không đồng bộ có thể tạo kết quả sai.

## 4. Throughput: tốc độ hoàn tất thực tế

Throughput end-to-end được tính bằng:

\[
Throughput = \frac{N_{completed}}{\Delta t}
\]

Nếu 120.000 record hoàn tất trong 60 giây thì throughput trung bình là 2.000 record/s.

Phân biệt ba tốc độ:

- **Offered rate:** tốc độ producer cố gắng gửi.
- **Accepted rate:** tốc độ pipeline chấp nhận dữ liệu.
- **Completion rate:** tốc độ dữ liệu hoàn tất ở sink hoặc boundary cuối.

Khi pipeline khỏe và không có drop/reject, ba tốc độ có thể gần nhau trong giai đoạn ổn định. Khi quá tải, offered rate có thể cao hơn accepted rate; queue tăng hoặc backpressure làm producer chậm lại. Nếu có drop, accepted/completion cần được định nghĩa theo contract để không che giấu mất dữ liệu.

### 4.1. Throughput record và throughput byte

Record/s phù hợp khi record có kích thước tương đối đồng đều. Nếu payload thay đổi lớn, hãy đo thêm byte/s. Một pipeline có thể xử lý nhiều record nhỏ nhưng chậm với payload lớn do network, disk hoặc serialization.

### 4.2. Throughput trung bình có thể che giấu khoảng dừng

Đo 1 phút có thể cho trung bình 10.000 record/s dù pipeline bị dừng 10 giây rồi tăng tốc bù lại. Hãy quan sát throughput theo cửa sổ thời gian ngắn, chẳng hạn 1 giây hoặc 10 giây, cùng với latency và queue age.

Không nên chọn cửa sổ quá ngắn đến mức metric bị nhiễu do batch hoặc scheduling.

## 5. Queueing delay và quan hệ giữa arrival rate với service rate

Gọi:
- λ (lambda): arrival rate, số record đến mỗi giây.
- μ (mu): service capacity, số record một worker hoặc stage xử lý mỗi giây.
- c: số worker xử lý song song.
- Q: số record đang chờ trong queue.

Với một worker đơn giản, khi λ nhỏ hơn μ, stage có thể xử lý ổn định nếu workload không có burst kéo dài. Khi λ tiến sát μ, phần capacity dự phòng giảm và thời gian chờ có thể tăng mạnh. Khi λ lớn hơn tổng capacity trong thời gian dài, backlog tăng.

Với c worker có năng lực tương đương, tổng service capacity lý thuyết xấp xỉ c × μ. Đây chỉ là xấp xỉ: contention, lock, connection pool, CPU, I/O và overhead scheduling có thể làm throughput thực tế thấp hơn.

Utilization gần đúng của stage là:

ρ = λ / (c × μ)

Khi ρ gần 1, stage ít còn khoảng trống để hấp thụ burst hoặc thời gian xử lý bất thường. Vì vậy, một hệ thống đạt throughput tối đa trong benchmark ngắn có thể không có đủ headroom cho production.

## 6. Little’s Law: liên hệ số lượng, throughput và thời gian

Little’s Law phát biểu:

L = λ × W

Trong đó:
- L: số item trung bình nằm trong hệ thống hoặc một boundary đã chọn, gồm cả item đang chờ và đang xử lý nếu boundary bao gồm chúng.
- λ: throughput trung bình đi qua boundary trong trạng thái ổn định.
- W: thời gian trung bình một item ở trong boundary đó.

Ví dụ một pipeline hoàn tất trung bình 500 record/s và có trung bình 2.000 record in-flight. Thời gian trung bình một record ở trong boundary là:

W = L / λ = 2.000 / 500 = 4 giây

Nếu mục tiêu latency trung bình là 2 giây ở throughput 500 record/s, số record in-flight trung bình tương ứng theo Little’s Law là khoảng 1.000.

### 6.1. Điều kiện áp dụng

Little’s Law áp dụng cho hệ thống ổn định trong dài hạn với ranh giới đo nhất quán. Không lấy queue depth của một stage rồi chia cho throughput toàn hệ thống nếu hai số thuộc hai boundary khác nhau.

Trong giai đoạn backlog đang tăng liên tục, hệ thống chưa ở trạng thái ổn định; không dùng công thức để khẳng định latency dài hạn sẽ giữ nguyên.

### 6.2. Dùng Little’s Law để phát hiện vấn đề

Nếu throughput gần như không đổi nhưng số in-flight tăng liên tục, thời gian lưu lại trung bình có xu hướng tăng. Nếu queue depth tăng mà completion rate không tăng, có thể stage downstream đã đạt capacity hoặc bị nghẽn bởi dependency.

Little’s Law giúp kiểm tra tính nhất quán giữa metric count, rate và latency. Nó không tự chỉ ra Processor nào là bottleneck; cần đo từng queue và stage.

## 7. Variance: vì sao thời gian xử lý không cố định?

Hai record cùng đi qua một Processor có thể mất thời gian khác nhau vì:
- Payload size khác nhau.
- Cache hit/miss khác nhau.
- Một số record cần gọi API hoặc truy vấn database.
- GC, JIT compilation và CPU scheduling.
- Lock contention hoặc connection pool contention.
- Network jitter và storage latency.
- Key skew làm một partition nhận nhiều dữ liệu hơn.
- Retry, timeout hoặc batch flush.

Nếu chỉ lưu mean service time, các lần xử lý rất chậm có thể bị che khuất bởi số lượng lớn record nhanh.

### 7.1. Variance và standard deviation

Với các quan sát x1, x2, ..., xn, mean là tổng các quan sát chia cho n.

Variance của mẫu thường được ước lượng bằng tổng bình phương độ lệch của từng quan sát so với mean, chia cho n − 1:

s² = Σ(xi − mean)² / (n − 1)

Standard deviation là căn bậc hai của variance. Đơn vị của standard deviation giống đơn vị thời gian ban đầu, dễ diễn giải hơn variance.

### 7.2. Coefficient of variation

Khi so sánh stage có mean khác nhau, có thể dùng:

CV = standard deviation / mean

CV lớn cho thấy độ phân tán tương đối cao. CV không thay thế histogram hoặc percentile; nó là một chỉ số tóm tắt và có thể không ổn định khi mean gần 0 hoặc phân bố có đuôi rất dài.

## 8. Percentile và tail latency

Percentile cho biết ngưỡng mà một tỷ lệ quan sát không vượt qua.

- p50: trung vị; một nửa quan sát nhanh hơn hoặc bằng giá trị này.
- p90: 90% quan sát nhanh hơn hoặc bằng giá trị này.
- p95: 95% quan sát nhanh hơn hoặc bằng giá trị này.
- p99: 99% quan sát nhanh hơn hoặc bằng giá trị này.
- p99.9: 99,9% quan sát nhanh hơn hoặc bằng giá trị này.

Ví dụ:

| Chỉ số | Latency |
|---|---:|
| p50 | 12 ms |
| p90 | 24 ms |
| p95 | 40 ms |
| p99 | 280 ms |
| p99.9 | 1.2 s |

Median 12 ms trông rất tốt, nhưng 1% record chậm hơn khoảng 280 ms. Nếu pipeline xử lý hàng triệu event, phần trăm nhỏ này vẫn là một lượng lớn request có latency cao.

### 8.1. Vì sao p95/p99 quan trọng?

Người dùng hoặc downstream thường cảm nhận các lần chậm nhất, đặc biệt với workflow đồng bộ hoặc fan-out cần đợi tất cả nhánh. Trong fan-out, thời gian hoàn tất của một request thường bị chi phối bởi nhánh chậm nhất, nên tail latency của từng nhánh có thể làm tail latency toàn workflow tăng.

### 8.2. Không suy ra percentile của tổng từ percentile từng stage

Nếu stage A có p99 20 ms và stage B có p99 30 ms, không thể kết luận p99 end-to-end bằng 50 ms. Các phân bố, tương quan và thứ tự xử lý ảnh hưởng kết quả. Hãy đo trực tiếp latency end-to-end và từng stage.

### 8.3. Histogram tốt hơn chỉ lưu mean

Histogram giữ phân bố thời gian theo bucket, hỗ trợ tính percentile ở backend và so sánh trước/sau tối ưu. Nếu chỉ lưu mean, không thể khôi phục p95 hoặc p99 từ mean đơn lẻ.
## 9. Variance làm queue và tail latency tăng như thế nào?

Khi consumer có service time ổn định, queue thường dễ dự đoán hơn. Khi service time dao động lớn, một số record chậm chiếm worker lâu hơn, khiến record đến sau phải chờ. Những record chậm có thể tạo thành cụm backlog, làm queueing delay tăng cho cả record vốn xử lý rất nhanh.

Một ví dụ:
- Phần lớn record được xử lý trong 2 ms.
- Một số record cần truy vấn database và mất 200 ms.
- Worker pool chỉ có vài worker.
- Các record chậm giữ worker lâu, làm record bình thường phải xếp hàng.

Do đó, latency của một record không chỉ phụ thuộc service time của chính nó mà còn phụ thuộc workload đang chia sẻ worker và queue.

### 9.1. Utilization cao làm tail nhạy với biến động

Khi utilization tiến gần 100%, worker gần như luôn bận. Một burst nhỏ hoặc một tác vụ chậm có thể khiến nhiều record khác phải đợi. Tăng concurrency có thể tăng capacity, nhưng cũng có thể làm contention và variance tăng.

Không có một utilization target phù hợp cho mọi hệ thống. Hãy đo ở tải mục tiêu, tải burst và tải lỗi; giữ đủ headroom cho biến động thực tế.

### 9.2. Mô hình M/M/1 chỉ là trực giác

Trong mô hình hàng đợi M/M/1 đơn giản, arrival và service time có giả định phân bố mũ, một server và hệ thống ổn định. Thời gian lưu trung bình tăng rất nhanh khi arrival rate tiến gần service rate. Mô hình này hữu ích để hiểu vì sao queueing delay tăng mạnh gần bão hòa, nhưng không thay thế benchmark cho pipeline có batch, nhiều worker, partition hoặc service time có phân bố phức tạp.

## 10. Tìm bottleneck trong đồ thị dataflow

Một graph có thể có nhiều stage nối tiếp, fork thành nhiều nhánh, rồi join ở một điểm tổng hợp. Throughput end-to-end thường bị giới hạn bởi stage có capacity thấp nhất trên đường bắt buộc phải đi qua.

```mermaid
flowchart LR
    S["Source<br/>5,000 rec/s"] --> V["Validate<br/>6,000 rec/s"]
    V --> F["Fork"]
    F --> A["Enrich A<br/>4,000 rec/s"]
    F --> B["Enrich B<br/>900 rec/s"]
    A --> J["Join"]
    B --> J
    J --> W["Sink<br/>2,000 rec/s"]
```

Trong ví dụ minh họa, nhánh B chỉ xử lý khoảng 900 record/s. Nếu mọi record phải qua cả hai nhánh và join đợi đủ kết quả, nhánh B có thể giới hạn throughput của workflow. Sink 2.000 record/s không phải bottleneck trước khi nhánh B được cải thiện.

Đây là capacity minh họa, không phải số liệu benchmark. Trong thực tế cần đo:
- Input/output rate của mỗi Processor.
- Service time và p95/p99 của từng stage.
- Queue depth, queue bytes và oldest item age.
- Số task active và số task đang chờ.
- Retry, rejection và error rate.
- Throughput ở sink sau commit.

### 10.1. Queue tăng là dấu hiệu, không phải chẩn đoán cuối cùng

Queue tăng cho thấy arrival rate đang lớn hơn departure rate trong khoảng quan sát. Nó chưa cho biết nguyên nhân là CPU, database, network, lock, batch flush hay worker pool.

Đo service time và resource utilization của stage downstream. Nếu service time tăng cùng database latency, cần điều tra dependency. Nếu service time ổn định nhưng queue wait tăng, có thể thiếu worker hoặc có scheduling bottleneck.

### 10.2. Fork và join làm thay đổi latency

Ở nhánh song song, latency đến điểm join thường bị chi phối bởi nhánh hoàn tất cuối cùng. Tăng tốc nhánh vốn đã nhanh có thể không làm workflow nhanh hơn nếu nhánh khác vẫn chậm.

Nếu nghiệp vụ cho phép, có thể tách nhánh bắt buộc và nhánh best-effort, trả kết quả chính trước rồi xử lý analytics sau. Thay đổi semantics này cần được chấp thuận ở mức sản phẩm/nghiệp vụ; nó không chỉ là một tối ưu kỹ thuật.
## 11. Concurrency, parallelism và capacity

Concurrency là số tác vụ có thể tiến triển đồng thời; parallelism là số tác vụ thực sự chạy cùng lúc trên nhiều core hoặc worker. Tăng concurrency không bảo đảm tăng throughput.

Với một stage, có thể ước lượng capacity lý thuyết:

Capacity ≈ worker_count / mean_service_time

Ví dụ 8 worker, mỗi record cần trung bình 4 ms service time, capacity lý thuyết là khoảng 2.000 record/s. Số thực tế thấp hơn nếu có overhead, contention, I/O hoặc thời gian worker không bận liên tục.

### 11.1. Khi tăng worker không còn hiệu quả

- CPU đã bão hòa.
- Connection pool không đủ connection.
- Database đã đạt giới hạn.
- Lock contention tăng.
- Network hoặc disk là bottleneck.
- Queue phía downstream đã đầy.
- Scheduler và context switching tăng overhead.

Đo throughput và latency sau từng mức concurrency. Dừng tăng khi throughput không tăng đáng kể hoặc tail latency, error rate và resource usage xấu đi.

### 11.2. Executor trong CompletableFuture

Với CompletableFuture, cần đo cả thời gian task nằm trong executor queue và thời gian task thực thi. Dùng common ForkJoinPool cho mọi loại tác vụ có thể trộn CPU-bound với blocking I/O, khiến một nhóm tác vụ ảnh hưởng nhóm còn lại.

Tách executor theo loại workload khi cần:
- CPU-bound: pool có kích thước phù hợp số core và chi phí tính toán.
- Blocking I/O: pool có capacity dựa trên giới hạn connection và downstream.
- Scheduled/retry: executor riêng để timer không bị task dài chặn.

Đặt giới hạn queue và rejection policy. Queue executor không giới hạn có thể che overload bằng cách biến nó thành latency và memory tăng dần.

### 11.3. Reactive Streams không tự tăng capacity

Backpressure điều tiết lượng dữ liệu in-flight theo demand. Nó giúp tránh đẩy quá nhiều dữ liệu vào consumer, nhưng không làm một Processor chậm xử lý nhanh hơn. Nếu demand luôn thấp vì downstream chậm, cần tối ưu stage, tăng capacity có kiểm soát hoặc thay đổi kiến trúc.
## 12. Thiết kế benchmark theo đúng tầng

Không có một benchmark duy nhất trả lời mọi câu hỏi. Nên tách ít nhất ba tầng:

| Tầng benchmark | Phạm vi | Câu hỏi |
|---|---|---|
| Microbenchmark | Một hàm hoặc operator nhỏ | Phép biến đổi này tốn bao nhiêu CPU/thời gian? |
| Component benchmark | Một Processor, executor hoặc adapter | Stage xử lý bao nhiêu record/s và p95 bao nhiêu? |
| End-to-end benchmark | Toàn graph từ source đến sink | Throughput và latency thực tế của pipeline là bao nhiêu? |

Microbenchmark giúp so sánh implementation nhưng không đại diện toàn hệ thống. Component benchmark cho biết stage nào chậm. End-to-end benchmark cho thấy queue, network, sink và tương tác giữa các stage.

### 12.1. Microbenchmark

Dùng microbenchmark để so sánh hai cách parse, transform, serialize hoặc tính toán trên cùng dữ liệu. Tránh benchmark một biểu thức quá nhỏ mà chi phí harness lớn hơn công việc đo.

### 12.2. Component benchmark

Cô lập một stage nhưng vẫn giữ các yếu tố quan trọng như payload size, executor, connection pool và concurrency. Nếu bỏ hết queue và network, kết quả chỉ đại diện phần logic được cô lập.

### 12.3. End-to-end benchmark

Dùng topology gần production, bao gồm source, queue, fork/join, retry policy và sink. Đo accepted rate, completion rate, end-to-end latency, queue age và tài nguyên của toàn tuyến.

## 13. Quy trình benchmark có thể lặp lại

Một benchmark đáng tin cậy cần kiểm soát các yếu tố làm kết quả dao động:

1. **Workload:** dùng payload size, record distribution, key skew và tỷ lệ lỗi gần dữ liệu thật.
2. **Warm-up:** cho JVM chạy đủ lâu để JIT, class loading và cache ổn định trước khi lấy số liệu.
3. **Steady state:** chỉ so sánh các khoảng đo khi pipeline đã đạt trạng thái ổn định.
4. **Repeated runs:** chạy nhiều fork/lần đo, báo cáo phân bố kết quả chứ không chỉ một lần tốt nhất.
5. **Environment:** ghi CPU, RAM, JVM, GC, kernel/container limit và phiên bản dependency.
6. **Isolation:** hạn chế tác vụ nền và benchmark cạnh tranh tài nguyên.
7. **Measurement overhead:** không log từng record hoặc cấp phát object đo lường quá nhiều trong hot path.
8. **Correctness:** xác minh output trước khi tin vào số throughput.
9. **Baseline:** lưu số liệu trước khi thay đổi để so sánh cùng điều kiện.
10. **Stop condition:** đặt giới hạn tải, thời gian và tài nguyên cho stress test.

### 13.1. Warm-up và JIT

JVM có thể thay đổi cách thực thi sau khi method đủ nóng. Đo ngay từ lần gọi đầu có thể tính cả class loading, JIT compilation và initialization. Dùng warm-up iterations và nhiều fork để kết quả bớt phụ thuộc trạng thái JVM ban đầu.

### 13.2. Cache và dữ liệu

Benchmark chỉ dùng một record lặp lại có thể đo cache hit thay vì workload thực tế. Dùng tập dữ liệu đủ đa dạng và kiểm soát cache state theo câu hỏi cần trả lời.

### 13.3. Đừng chọn kết quả tốt nhất

Chọn lần chạy nhanh nhất làm kết quả chính thường che giấu noise và tail. Báo cáo mean/median của các lần chạy, độ phân tán, cấu hình và các percentile phù hợp.
## 14. Dùng JMH cho microbenchmark Java

JMH là harness chuyên dụng để benchmark code Java/JVM. Nó quản lý warm-up, measurement iterations, forks và một số vấn đề tối ưu hóa của JVM.

Ví dụ dưới đây đo một phép biến đổi trên danh sách giá trị. Hai benchmark method dùng mode khác nhau: Throughput để đo số lần gọi mỗi giây và SampleTime để quan sát phân bố thời gian mỗi lần gọi.

```java
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
public class TransformBenchmark {

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = IntStream.range(0, 1024).boxed().toList();
    }

    @Benchmark
    @BenchmarkMode(Mode.Throughput)
    @OutputTimeUnit(TimeUnit.SECONDS)
    public long transformThroughput() {
        return sumTransformedValues();
    }

    @Benchmark
    @BenchmarkMode(Mode.SampleTime)
    @OutputTimeUnit(TimeUnit.MICROSECONDS)
    public long transformSampleTime() {
        return sumTransformedValues();
    }

    private long sumTransformedValues() {
        long total = 0;
        for (int value : values) {
            total += Integer.rotateLeft(value * 31, 7);
        }
        return total;
    }
}
```

Giá trị trả về được dùng để giữ kết quả tính toán quan sát được, giảm nguy cơ compiler loại bỏ công việc không có side effect. Trong benchmark phức tạp hơn, có thể dùng Blackhole của JMH để tiêu thụ kết quả.

Cần khai báo dependency JMH và cấu hình benchmark project theo hướng dẫn JMH. Không chạy method benchmark như một chương trình Java thông thường rồi dùng một lần đo nanoTime để thay thế harness.

JMH phù hợp cho microbenchmark. Nó không tự mô phỏng source nhanh, queue đầy, network, backpressure hoặc sink của một pipeline phân tán; các tình huống đó cần component/end-to-end load test.
## 15. Instrument stage bằng metrics và histogram

Benchmark giúp trả lời câu hỏi trong môi trường kiểm thử. Metrics cho biết pipeline đang hoạt động thế nào khi chạy thật.

Mỗi stage nên có tối thiểu:
- Input record rate.
- Output/completion record rate.
- Service-time histogram.
- Error và retry count.
- Active task và queue depth.
- Queue bytes và oldest item age.
- In-flight count.
- Backpressure/rejection state.

Với Micrometer, có thể ghi service duration và số record hoàn tất như sau:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

final class StageMetrics {
    private final Timer duration;
    private final Counter completed;

    StageMetrics(MeterRegistry registry, String stageName) {
        this.duration = Timer.builder("dataflow.stage.duration")
            .description("Time spent processing one record")
            .tag("stage", stageName)
            .publishPercentileHistogram()
            .register(registry);

        this.completed = Counter.builder("dataflow.records.completed")
            .tag("stage", stageName)
            .register(registry);
    }

    void recordProcessed(Runnable operation) {
        duration.record(() -> {
            operation.run();
            completed.increment();
        });
    }
}
```

Timer ghi nhận count và duration; percentile histogram cho phép backend tính quantile từ các bucket đã xuất. Với thao tác bất đồng bộ, không đóng timer ngay sau khi tạo CompletableFuture. Hãy kết thúc phép đo trong completion callback khi stage thực sự hoàn tất, và bảo đảm callback chạy đúng một lần cho cả success lẫn failure.

Ví dụ PromQL cho histogram metric đã được export theo convention Prometheus:

```promql
histogram_quantile(
  0.99,
  sum by (le, stage) (
    rate(dataflow_stage_duration_seconds_bucket[5m])
  )
)
```

Throughput hoàn tất theo stage có thể quan sát bằng:

```promql
sum by (stage) (rate(dataflow_records_completed_total[1m]))
```

Tên metric thực tế có thể được chuẩn hóa theo registry/exporter. Xác minh metric name và bucket đã được export trong môi trường chạy.

### 15.1. Đo end-to-end latency

Đo thời gian từ source accepted đến sink commit. Với pipeline bất đồng bộ, mang correlation ID hoặc trace context qua các stage để nối span. Không dùng wall-clock timestamp giữa các host chưa đồng bộ để tính duration.

### 15.2. Cardinality của metric

Không đặt record ID, customer ID hoặc giá trị không giới hạn làm metric tag. Cardinality cao làm tăng memory và chi phí lưu trữ của monitoring system. Dùng tag có tập giá trị nhỏ như stage, outcome hoặc region; dùng trace/log cho định danh từng record.

### 15.3. Histogram và bucket

Chọn bucket tập trung quanh ngưỡng SLA và các vùng tail cần quan sát. Nếu bucket quá thưa, p99 ước lượng có thể thiếu chính xác. Nếu bucket quá dày và có nhiều label, chi phí metrics tăng.

## 16. Open-loop và closed-loop load testing

Cách phát tải ảnh hưởng đến latency được quan sát.

**Closed-loop load:** một virtual user gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm. Cách này dễ mô phỏng client chờ response nhưng có thể che overload vì offered rate giảm theo latency.

**Open-loop load:** generator phát request theo lịch hoặc tốc độ mục tiêu, độc lập với thời gian hoàn tất của request trước. Cách này phù hợp để kiểm tra hệ thống khi source rate cố định và có thể nhanh hơn capacity.

Cả hai mô hình đều hữu ích. Hãy chọn theo hành vi producer thực tế và ghi rõ offered rate.

### 16.1. Coordinated omission

Nếu load generator chỉ phát request mới sau khi request cũ hoàn tất, các khoảng hệ thống bị treo có thể làm generator ngừng gửi. Latency histogram khi đó thiếu các request lẽ ra đã được gửi trong thời gian hệ thống chậm. Hiện tượng này được gọi là coordinated omission.

Để tránh đánh giá thấp tail latency:
- Dùng open-loop hoặc scheduled arrival khi workload thực tế phát theo tốc độ cố định.
- Ghi nhận độ trễ so với thời điểm request dự kiến được phát, không chỉ thời điểm generator cuối cùng gửi được.
- Chọn công cụ load test có hỗ trợ correction phù hợp.
- Báo cáo offered, accepted và completed rate cùng nhau.

Không áp dụng correction một cách máy móc cho workload closed-loop thực sự; mô hình load cần phản ánh cách client production tạo request.
## 17. Tối ưu throughput và latency theo giả thuyết

Tối ưu hiệu năng nên bắt đầu từ số đo và một giả thuyết cụ thể. Ví dụ: queue trước enrich tăng vì chỉ có hai worker, hoặc p99 tăng do database connection pool cạn. Sau đó thay đổi một nhóm biến có kiểm soát và đo lại cùng workload.

Quy trình:
1. Lưu baseline gồm throughput, p50/p95/p99, queue depth/age, CPU, heap, GC, network và error rate.
2. Xác định stage hoặc tài nguyên có bằng chứng bottleneck.
3. Viết giả thuyết về nguyên nhân và chỉ số dự kiến thay đổi.
4. Thay đổi một tham số hoặc một nhóm thay đổi có liên quan.
5. Chạy lại cùng workload, cùng thời lượng warm-up và measurement.
6. So sánh cả throughput, tail latency, lỗi và correctness.
7. Giữ thay đổi chỉ khi cải thiện có ý nghĩa và không vi phạm SLO khác.

Không tối ưu một metric đơn lẻ. Tăng throughput bằng cách drop record hoặc bỏ validation không phải tối ưu hợp lệ nếu contract yêu cầu đầy đủ dữ liệu và kiểm tra đúng.

### 17.1. Batch size

Batching gom nhiều record thành một lần I/O hoặc một lần gọi downstream, giúp giảm overhead per-record. Nhưng batch lớn hơn có thể:
- Tăng thời gian chờ để gom đủ batch.
- Tăng memory in-flight.
- Tăng thời gian retry nếu một batch thất bại.
- Tăng tail latency cho record đầu tiên trong batch.
- Làm một partition hoặc key nóng chiếm tài nguyên lâu hơn.

Đo nhiều batch size cùng flush interval. Quan sát throughput, p95/p99, batch fill ratio và memory.

### 17.2. Queue capacity

Queue lớn hấp thụ burst lâu hơn nhưng có thể giữ nhiều dữ liệu và kéo dài queueing delay. Queue nhỏ phát hiện overload sớm và tạo backpressure/rejection sớm hơn.

Không tăng queue capacity chỉ để làm queue depth ít chạm ngưỡng. Nếu arrival rate dài hạn cao hơn service capacity, queue lớn chỉ trì hoãn thời điểm đầy và có thể làm latency tệ hơn.

### 17.3. Serialization, payload và copy

Nếu profiling cho thấy CPU tốn nhiều ở parse/serialize hoặc memory bandwidth, xem xét format, schema, compression và số lần copy payload. Compression có thể giảm network/disk bytes nhưng tiêu tốn CPU. Lợi ích phụ thuộc payload, CPU headroom và bottleneck hiện tại.

### 17.4. Cache và locality

Cache có thể giảm latency cho dữ liệu được truy cập lặp lại. Benchmark cần dùng tỷ lệ cache hit/miss gần production. Nếu key phân bố lệch, một partition có thể nóng hơn các partition khác dù tổng throughput trung bình trông ổn.
## 18. Ví dụ phân tích một pipeline bị chậm

Giả sử một pipeline nhận 4.000 event/s. Graph có ba stage chính: validate, enrich và write. Sau khi chạy steady-state load test, ta thu được số liệu minh họa:

| Stage | Input rate | Completion rate | Mean service time | p99 service time | Queue age p95 |
|---|---:|---:|---:|---:|---:|
| Validate | 4.000/s | 4.000/s | 0,4 ms | 1,2 ms | 3 ms |
| Enrich | 4.000/s | 2.600/s | 2,8 ms | 90 ms | 1,8 s |
| Write | 2.600/s | 2.600/s | 1,1 ms | 4 ms | 20 ms |

Nhận xét:
- Validate theo kịp source; queue nhỏ.
- Enrich chỉ hoàn tất 2.600 event/s trong khi nhận 4.000 event/s.
- Queue age trước hoặc trong enrich tăng cao.
- Write xử lý được tốc độ enrich cung cấp, nên chưa phải bottleneck chính.

Các giả thuyết cần kiểm tra:
- Enrich gọi API bên ngoài có tail latency cao.
- Connection pool của enrich thiếu capacity.
- Một số key hoặc record lớn tạo skew.
- Worker bị block trên I/O hoặc dùng executor không phù hợp.
- Retry làm một số record được xử lý nhiều lần.

Không nên lập tức tăng worker. Trước hết đo thời gian chờ connection, API latency, retry count và active task. Nếu API là giới hạn, tăng worker có thể chỉ làm số request đồng thời và tỷ lệ timeout tăng.

Một thử nghiệm tiếp theo có thể dùng cache cho dữ liệu enrich có thể cache, hoặc batch API nếu endpoint hỗ trợ. Sau mỗi thay đổi, đo lại throughput, p99, error rate và queue age để xác nhận bottleneck có thực sự được giảm.

## 19. Capacity planning và headroom

Capacity planning ước lượng tải mà pipeline có thể xử lý trong điều kiện bình thường và khi có biến động.

Với mỗi stage, ghi:
- Service capacity ở concurrency đã chọn.
- Throughput mục tiêu.
- Utilization tại tải mục tiêu.
- Queue capacity theo record và byte.
- Burst size và burst duration.
- p95/p99 latency.
- Giới hạn downstream như API quota, database connections và disk bandwidth.

Headroom là khoảng capacity dự phòng giữa tải mục tiêu và capacity đã đo. Không nên thiết kế để workload bình thường luôn chạy sát 100% utilization vì burst, variance và lỗi dependency sẽ nhanh chóng làm queue tăng.

### 19.1. Capacity của pipeline nhiều stage

Nếu tất cả record phải qua các stage nối tiếp và không có buffering/drop làm thay đổi semantics, throughput tối đa bị giới hạn bởi stage có capacity thấp nhất. Với các nhánh bắt buộc chạy song song, capacity của nhánh chậm nhất có thể giới hạn điểm join.

Nếu có partition, phải xem cả capacity tổng và capacity từng partition. Một partition nóng có thể nghẽn trong khi các partition khác còn rảnh.

### 19.2. Burst capacity

Tính thời gian queue có thể hấp thụ burst dựa trên số slot trống và chênh lệch giữa arrival rate với departure rate. Đồng thời xác định nơi source sẽ giữ dữ liệu khi backpressure kéo dài: client retry, broker, durable log hay upstream queue.

### 19.3. SLO phải gắn với boundary

Ví dụ SLO có thể gồm:
- Completion throughput tối thiểu ở tải xác định.
- p95/p99 end-to-end latency.
- Tỷ lệ lỗi hoặc reject tối đa.
- Thời gian drain backlog sau burst.
- Không mất record đã được xác nhận accepted.

SLO cần nêu workload, thời gian đo và boundary. Cụm từ “latency dưới 100 ms” không đủ rõ nếu không biết đo từ source accepted đến sink commit hay chỉ đo service time của một Processor.
## 20. Đọc hiệu năng trong CompletableFuture và Reactive Streams

Hai abstraction này có cách biểu diễn công việc khác nhau, vì vậy điểm đo cũng cần khác nhau.

### 20.1. CompletableFuture

Một chuỗi CompletableFuture có thể tạo nhiều continuation và submit task vào executor. Khi latency tăng, cần phân biệt:
- Thời gian task chờ trong executor queue.
- Thời gian task thực thi.
- Thời gian chờ I/O bên ngoài.
- Thời gian continuation chờ dependency trước đó hoàn tất.
- Thời gian caller chờ future cuối cùng.

Đừng đo toàn bộ chuỗi rồi kết luận stage nào chậm. Gắn timer tại từng stage và đo queue/executor metrics riêng. Nếu một continuation dùng thenApplyAsync với executor cụ thể, ghi nhận executor đó để phân tích queue wait.

Các thao tác blocking như join hoặc get bên trong worker có thể giữ thread trong lúc chờ một future khác. Nếu tất cả worker đều bị block chờ task cần chạy trên cùng pool, throughput có thể sụp do thread starvation. Dùng thenCompose để nối dependency bất đồng bộ khi phù hợp, và tránh đưa blocking I/O vào pool dành cho CPU-bound work.

### 20.2. Reactive Streams

Với Reactive Streams, quan sát demand, prefetch, buffer và số phần tử in-flight giữa các operator. Prefetch lớn có thể tăng throughput trong một số workload nhưng cũng tăng memory và thời gian chờ trong buffer.

Đo:
- Số phần tử được request.
- Số phần tử thực tế được phát và consume.
- Queue/buffer occupancy.
- Thời gian xử lý mỗi operator.
- Số lần downstream yêu cầu thêm demand.
- Cancel, error và retry.

Backpressure giữ cho producer tôn trọng demand; nó không thay thế việc đo latency và capacity của operator. Một operator chậm vẫn có thể là bottleneck dù buffer được giới hạn tốt.

### 20.3. Garbage collection và allocation

Allocation cao có thể làm GC chạy thường xuyên hoặc tạo pause dài. Khi p99 tăng theo chu kỳ, so sánh latency histogram với GC pause, allocation rate và heap occupancy. Không kết luận GC là nguyên nhân chỉ từ việc thấy một pause cùng thời điểm; cần trace hoặc profiling để liên kết sự kiện với stage bị ảnh hưởng.

### 20.4. CPU, I/O và lock

Dùng profiler để phân biệt CPU hot path với thời gian thread bị block. CPU thấp nhưng latency cao có thể chỉ ra I/O wait, lock contention, queue wait hoặc thread starvation. CPU cao không nhất thiết là xấu nếu throughput tăng tương ứng và tail vẫn trong SLO.


## 21. Những sai lầm thường gặp khi đo hiệu năng

**Chỉ đo throughput source.** Source phát nhanh không có nghĩa sink hoàn tất nhanh. Luôn đo completion rate ở boundary cuối.

**Chỉ báo cáo latency trung bình.** Mean có thể che p95/p99 và các lần chậm bất thường. Dùng histogram và percentile.

**Trộn queueing delay với service time.** Tối ưu code stage không giải quyết queue backlog nếu worker hoặc downstream là bottleneck.

**Benchmark ngay khi JVM vừa khởi động.** Kết quả bị ảnh hưởng bởi class loading, JIT và initialization. Có warm-up riêng.

**Dùng một lần chạy duy nhất.** Noise của CPU, GC và hệ điều hành có thể làm kết quả sai lệch. Lặp lại và báo cáo độ phân tán.

**Dùng dữ liệu quá nhỏ hoặc quá đồng nhất.** Cache hit và payload nhỏ có thể làm benchmark khác xa production.

**Dùng closed-loop để mô phỏng source cố định.** Generator tự giảm tốc khi hệ thống chậm và có thể che tail latency. Chọn load model theo hành vi source thật.

**Tăng worker mà không đo dependency.** Có thể làm database/API quá tải, tăng timeout và contention.

**Tăng queue để che overload.** Backlog và latency chỉ bị trì hoãn; capacity dài hạn không tăng.

**Bỏ qua correctness khi tối ưu.** Drop record, bỏ validation hoặc thay đổi ordering có thể làm throughput đẹp hơn nhưng phá contract.

**Dùng metric tag có cardinality không giới hạn.** Record ID hoặc customer ID làm hệ thống metrics tốn memory và storage.

**Cộng p99 của từng stage để suy ra p99 end-to-end.** Percentile của tổng phải được đo trực tiếp trên cùng một request/trace.
## 22. Bài thực hành: tìm bottleneck của pipeline ba stage

### Bối cảnh

Một pipeline nhận event từ source, validate record, enrich bằng API và ghi vào sink. Source có thể phát 3.000 event/s. Queue trước mỗi stage có capacity giới hạn. Enrich gọi một service có latency biến động.

### Nhiệm vụ

1. Vẽ graph source → validate → enrich → sink.
2. Gắn metric input rate, completion rate và service-time histogram cho từng stage.
3. Ghi queue depth, queue bytes, oldest item age và in-flight count.
4. Chạy baseline ở 500 event/s, sau đó tăng dần lên 1.000, 2.000 và 3.000 event/s.
5. Mỗi mức tải chạy warm-up rồi đo steady state trong một khoảng thời gian cố định.
6. Ghi p50, p95, p99, completion throughput, error rate và resource utilization.
7. Làm tăng latency của enrich trong môi trường test để quan sát queue và tail latency.
8. Kiểm tra liệu source bị backpressure, reject hay queue tiếp tục tăng.
9. Tăng concurrency enrich một mức và đo lại.
10. Thử batch API hoặc cache nếu dependency hỗ trợ, rồi đo lại cùng workload.
11. So sánh correctness, throughput, p99 và thời gian drain backlog trước/sau tối ưu.

### Bảng kết quả cần điền

| Offered rate | Completion rate | p50 | p95 | p99 | Queue age p95 | Error rate |
|---:|---:|---:|---:|---:|---:|---:|
| 500/s |  |  |  |  |  |  |
| 1.000/s |  |  |  |  |  |  |
| 2.000/s |  |  |  |  |  |  |
| 3.000/s |  |  |  |  |  |  |

### Câu hỏi phân tích

- Ở mức tải nào completion rate bắt đầu thấp hơn offered rate?
- Queue nào tăng nhanh nhất?
- p99 tăng trước hay sau khi queue age tăng?
- Enrich bị giới hạn bởi service time, API quota hay connection pool?
- Tăng concurrency có tăng throughput không, và p99 thay đổi thế nào?
- Có đủ headroom để hấp thụ burst không?
- Sau khi giảm tải, backlog mất bao lâu để drain?
- Tối ưu có làm thay đổi loss, duplicate, ordering hoặc error rate không?

Không điền số liệu giả định vào bảng như kết quả thực nghiệm. Ghi rõ cấu hình, workload seed và thời điểm chạy để có thể tái tạo.
## 23. Checklist đánh giá hiệu năng pipeline

1. **Boundary:** throughput và latency được đo từ điểm bắt đầu đến điểm kết thúc nào?
2. **Throughput:** có phân biệt offered, accepted và completed rate?
3. **Latency:** có đo end-to-end và từng stage?
4. **Service time:** đã tách khỏi queueing delay?
5. **Variance:** có histogram, standard deviation hoặc CV?
6. **Tail:** có p95/p99 và p99.9 khi phù hợp?
7. **Little’s Law:** count, throughput và thời gian có cùng boundary?
8. **Queue:** depth, bytes và oldest age có được theo dõi?
9. **Bottleneck:** stage giới hạn capacity đã được xác định bằng số đo?
10. **Concurrency:** tăng worker có cải thiện throughput mà không làm tail xấu?
11. **Executor:** queue wait và service time có được đo riêng?
12. **Reactive demand:** prefetch và in-flight buffer có nằm trong budget?
13. **JVM:** warm-up, JIT, allocation và GC đã được xem xét?
14. **Benchmark:** workload, payload và key distribution có đại diện?
15. **Load model:** open-loop hay closed-loop có phù hợp producer thật?
16. **Coordinated omission:** load generator có thể che tail latency?
17. **Repeatability:** có warm-up, nhiều lần chạy và baseline?
18. **Correctness:** output, loss, duplicate và ordering vẫn đúng?
19. **Capacity:** stage có đủ headroom cho burst và variance?
20. **SLO:** throughput, latency, error rate và recovery có boundary rõ?
21. **Optimization:** mỗi thay đổi có giả thuyết và số đo trước/sau?
22. **Observability:** metric cardinality và histogram bucket có được kiểm soát?

Throughput cho biết pipeline hoàn tất được bao nhiêu dữ liệu trong một đơn vị thời gian; latency cho biết một record phải chờ bao lâu; variance cho biết độ ổn định của thời gian đó. Khi queue gần bão hòa, biến động service time có thể khuếch đại queueing delay và tail latency. Đo đúng boundary, dùng Little’s Law để kiểm tra count/rate/time, quan sát histogram và từng stage, rồi benchmark bằng workload đại diện sẽ giúp tìm bottleneck có bằng chứng. Tối ưu chỉ có ý nghĩa khi throughput, p95/p99, resource usage và correctness cùng đáp ứng mục tiêu của pipeline.
