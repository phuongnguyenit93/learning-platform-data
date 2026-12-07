# Chọn kích thước lô, bộ đệm và số tác vụ đồng thời

Kích thước lô (batch size), dung lượng bộ đệm (buffer capacity) và số tác vụ đang chạy đồng thời (concurrency) quyết định cách một pipeline dataflow sử dụng CPU, memory, network và các dịch vụ downstream. Ba thông số này liên quan chặt chẽ nhưng không thay thế nhau:

- **Batch size** quyết định số phần tử được gom lại trước khi xử lý hoặc gửi tiếp.
- **Buffer capacity** giới hạn số phần tử đang chờ giữa các stage.
- **Concurrency** giới hạn số tác vụ hoặc operation được phép thực hiện cùng lúc.

Batch lớn có thể giảm overhead mỗi record nhưng làm tăng thời gian chờ gom lô. Buffer lớn hấp thụ burst ngắn nhưng tiêu thụ memory và có thể làm queue wait tăng. Concurrency cao giúp che latency I/O nhưng cũng có thể làm cạn connection pool, tăng contention hoặc đẩy downstream vào trạng thái quá tải.

Không có một bộ giá trị tối ưu cho mọi pipeline. Cách chọn cần bắt đầu từ throughput mục tiêu, latency budget, phân bố payload, tốc độ downstream, memory budget và hành vi khi quá tải. Sau đó dùng công thức để ước lượng ban đầu, benchmark với workload đại diện và điều chỉnh từng thông số có kiểm soát.

Bài học thuộc chương **Hiệu năng** của module **DATAFLOW_PROGRAMMING**. Phạm vi gồm sizing batch, buffer và in-flight concurrency cho pipeline đồng bộ, bất đồng bộ và xử lý phân tán; liên hệ với backpressure, queueing, Little's Law, executor và Reactive Streams.

## 1. Phân biệt ba thông số

| Thông số | Điều khiển | Đơn vị thường dùng | Tác động chính |
| --- | --- | --- | --- |
| Batch size | Số item trong một lần xử lý/gửi | item/batch hoặc byte/batch | Amortize overhead, latency gom lô, memory tạm |
| Buffer capacity | Số item tối đa đang chờ | item hoặc byte | Burst absorption, queue wait, memory |
| Concurrency | Số operation được phép in-flight | task, request hoặc worker | Throughput, resource usage, contention |

Ví dụ một pipeline nhận event, gom 100 event thành batch để ghi database, cho phép tối đa 4 batch đang ghi song song và giữ tối đa 500 event chờ trước stage ghi:

- Batch size = 100 event;
- Write concurrency = 4 batch;
- Waiting buffer = 500 event.

Nếu mỗi batch ghi trung bình 20 ms, lý thuyết stage có thể xử lý khoảng 4 × 100 / 0,02 = 20.000 event/giây khi database đủ nhanh và overhead khác không đáng kể. Buffer 500 event chỉ hấp thụ burst; nó không làm throughput bền vững vượt giới hạn 20.000 event/giây.

### Phân biệt concurrency và parallelism

- **Concurrency** là số công việc có thể tiến triển chồng lấp trong cùng khoảng thời gian. Nhiều request I/O có thể in-flight dù chỉ một vài thread đang hoạt động.
- **Parallelism** là số công việc thực sự chạy đồng thời trên nhiều execution resource, thường là CPU core hoặc worker.

Một service có concurrency 500 nhưng chỉ 8 CPU worker vẫn có thể xử lý 500 request I/O đang chờ response. Điều đó không có nghĩa 500 phép tính CPU đang chạy song song.

## 2. Bắt đầu từ mục tiêu và giới hạn

Trước khi đặt batch size, buffer hay concurrency, ghi rõ:

| Nhóm | Dữ liệu cần biết |
| --- | --- |
| Arrival | Average/peak rate, burst duration, payload size, số partition/key |
| Service | Processing time, downstream latency, batch overhead, variance |
| SLA | Throughput, p95/p99 latency, deadline, thời gian drain backlog |
| Resource | CPU, heap/off-heap, network, connection pool, file descriptor |
| Correctness | Ordering, duplicate, retry, timeout, transaction boundary |
| Overload | Block, reject, drop, pause source, spill to disk hoặc durable handoff |
| Recovery | Restart behavior, replay, checkpoint và backlog sau outage |

### Chuyển SLA thành budget cho từng stage

Nếu end-to-end latency budget là 500 ms, không thể cho một queue chờ 500 ms rồi vẫn kỳ vọng toàn pipeline đáp ứng SLA. Hãy chia budget:

\[
T_{end-to-end} =
T_{queue} + T_{batch} + T_{process} +
T_{network} + T_{sink} + T_{other}
\]

Ví dụ ngân sách minh họa:

| Thành phần | Budget |
| --- | ---: |
| Queue wait | 60 ms |
| Batch formation | 50 ms |
| Transform | 80 ms |
| Network/serialization | 70 ms |
| Sink commit | 160 ms |
| Headroom | 80 ms |
| **Tổng** | **500 ms** |

Đây là phân bổ ban đầu, không phải phép cộng trực tiếp các p99 độc lập để suy ra p99 end-to-end. Đo latency end-to-end thực tế vì tail latency của nhiều stage có thể cộng dồn và tương quan.

### Dùng giới hạn bắt buộc trước khi tối ưu

Một cấu hình bị loại nếu:

- Không đáp ứng latency hoặc deadline;
- Vượt memory/CPU/container limit;
- Tạo nhiều request hơn downstream có thể chấp nhận;
- Làm sai ordering hoặc transaction semantics;
- Khi overload không có hành vi được xác định;
- Không thể drain hoặc recover backlog trong thời gian yêu cầu.

Tối ưu throughput không có ý nghĩa nếu hệ thống vi phạm correctness hoặc SLA.

## 3. Đo throughput, latency và service time

Đừng sizing chỉ từ số liệu trung bình. Tối thiểu cần đo:

- **Arrival rate (λ):** số item đến mỗi giây;
- **Completion throughput:** số item hoàn tất mỗi giây;
- **Service time:** thời gian stage thực sự xử lý một item hoặc batch;
- **Queue wait:** thời gian item chờ trước khi được xử lý;
- **End-to-end latency:** từ lúc nhận item đến lúc kết quả được commit;
- **In-flight:** số operation đã nhận nhưng chưa terminal;
- **Batch fill time:** thời gian gom đủ một batch;
- **Payload size:** byte/item và byte/batch.

### Tách queue wait khỏi processing time

Một stage có processing time 8 ms nhưng queue wait 300 ms vẫn tạo latency lớn. Nếu chỉ đo thời gian callback hoặc database call, sẽ không thấy thời gian chờ trong buffer.

Ghi timestamp tại các boundary:

1. Item được nhận/admit;
2. Item vào buffer;
3. Batch được đóng;
4. Worker bắt đầu xử lý;
5. Request downstream bắt đầu;
6. Response/commit hoàn tất.

Từ đó phân biệt thời gian chờ, thời gian gom lô, thời gian thực thi và thời gian downstream.

### Dùng phân vị thay vì chỉ trung bình

Theo dõi p50, p95 và p99 cho queue wait, batch wait và end-to-end latency. Một cấu hình có throughput trung bình cao nhưng p99 vượt deadline có thể không phù hợp.

Histogram nên dùng bucket phù hợp với SLA. Tránh metric label có cardinality cao như event ID, user ID hoặc request ID; các ID này phù hợp với trace/log.

## 4. Little's Law để ước lượng in-flight và queue

Little's Law:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số item trung bình trong một hệ thống hoặc một vùng chờ được xác định;
- \(\lambda\): throughput trung bình đi qua vùng đó;
- \(W\): thời gian trung bình một item ở trong vùng đó.

Ví dụ, một stage hoàn tất 2.000 request/giây và mỗi request ở trong stage trung bình 40 ms:

\[
L = 2000 \times 0.040 = 80\ requests
\]

Trung bình cần khoảng 80 request in-flight trong stage để duy trì throughput đó, nếu hệ thống ổn định và các đại lượng đo cùng một boundary.

### Áp dụng riêng cho queue

\[
L_q = \lambda \times W_q
\]

Nếu arrival/completion rate qua queue là 2.000 item/giây và queue wait trung bình 25 ms:

\[
L_q = 2000 \times 0.025 = 50\ items
\]

Đây là số item trung bình đang chờ, không phải capacity tối đa cần cấu hình. Capacity phải tính thêm burst, variance, memory budget và mức queue wait tối đa cho phép.

### Điều kiện sử dụng

Little's Law áp dụng cho hệ thống ổn định trong khoảng quan sát đủ dài, với throughput và thời gian ở cùng boundary. Nếu backlog tăng liên tục, hệ thống chưa ổn định; không lấy arrival rate thay completion rate để suy ra một queue size ổn định.

Khi arrival rate lớn hơn completion rate:

\[
\frac{dQ}{dt} \approx \lambda_{in} - \lambda_{out}
\]

Backlog sẽ tăng. Tăng buffer chỉ trì hoãn thời điểm đầy; cần giảm input, tăng capacity xử lý thực, tối ưu bottleneck hoặc lưu bền vững.

## 5. Chọn batch size theo overhead và latency

Batching gom nhiều item vào một lần gọi để giảm chi phí cố định như network round-trip, transaction setup, serialization framing hoặc function dispatch.

Giả sử:

- Mỗi batch có \(B\) item;
- Chi phí cố định cho một batch là \(t_0\);
- Chi phí xử lý biến đổi mỗi item là \(t_i\).

Thời gian batch gần đúng:

\[
T_{batch} = t_0 + B \times t_i
\]

Chi phí cố định phân bổ cho mỗi item:

\[
overhead/item = \frac{t_0}{B}
\]

Batch lớn làm phần overhead/item giảm, nhưng tăng thời gian gom lô, memory tạm và kích thước retry unit.

### Ví dụ amortize network overhead

Một sink cần khoảng 4 ms setup/round-trip cho mỗi batch và thêm 0,05 ms/item. Với batch 1 item, thời gian gần đúng là 4,05 ms/item. Với batch 80 item, thời gian một batch là 8 ms, tương đương khoảng 0,1 ms/item nếu không có contention và pipeline có thể xử lý đều.

Tính toán này chỉ là mô hình đơn giản. Database, broker hoặc API có thể có giới hạn batch, nonlinear cost, lock contention và server-side queueing. Phải benchmark ở tải đại diện.

### Batch wait khi đợi đủ số lượng

Nếu item đến đều với tốc độ \(\lambda\) item/giây và batch chỉ flush khi đủ \(B\) item:

- Thời gian từ item đầu đến khi đủ batch xấp xỉ \((B-1)/\lambda\);
- Với arrivals đều, thời gian chờ trung bình trong batch xấp xỉ \((B-1)/(2\lambda)\).

Ví dụ B = 100 và λ = 1.000 item/giây:

\[
T_{fill,max} \approx 99/1000 = 99\ ms
\]

\[
T_{fill,avg} \approx 99/(2 \times 1000) = 49.5\ ms
\]

Nếu SLA không cho phép chờ gần 100 ms, cần giảm batch size hoặc dùng flush theo thời gian.

### Flush theo số lượng hoặc thời gian

Một batcher thực tế thường flush khi:

- Đủ `maxBatchSize`;
- Hết `maxWait`;
- Người gọi yêu cầu flush;
- Pipeline bắt đầu shutdown/drain.

Điều này giới hạn thời gian giữ item khi traffic thấp, đồng thời vẫn tận dụng batch khi traffic cao.

### Batch size theo byte

Số item không phản ánh chính xác memory/network nếu payload có kích thước biến thiên. Nên giới hạn cả:

- `maxBatchItems`;
- `maxBatchBytes`;
- `maxBatchWait`.

Ví dụ 100 item JSON nhỏ có thể chỉ vài chục KB, nhưng 100 event chứa binary payload có thể hàng chục MB. Một batch byte limit giúp tránh allocation quá lớn và request vượt giới hạn server.

## 6. Chọn batch size theo throughput và service capacity

Batch size không tự quyết định throughput. Cần xét thời gian xử lý một batch, số batch có thể chạy đồng thời và capacity của sink.

Giả sử:

- Batch có B item;
- Một batch hoàn tất trong Tb giây;
- Có Cb batch được xử lý đồng thời.

Throughput lý thuyết gần đúng:

\[
\mu \approx \frac{B \times C_b}{T_b}
\]

Ví dụ B = 100, Cb = 4, Tb = 20 ms:

\[
\mu \approx \frac{100 \times 4}{0.020}
= 20.000\ items/s
\]

Đây là capacity ước lượng nếu batch thực sự chạy song song, sink chịu được bốn batch và không có bottleneck khác. Nếu database chỉ xử lý an toàn hai transaction lớn đồng thời, tăng Cb lên 8 có thể làm throughput giảm do lock, I/O hoặc connection contention.

### Batch size và retry blast radius

Batch lớn làm giảm số lần gọi nhưng tăng số item nằm trong một đơn vị retry:

- Một lỗi transient có thể khiến cả batch được gửi lại;
- Một record poison có thể làm cả batch thất bại nếu sink xử lý atomic;
- Kích thước transaction lớn có thể giữ lock lâu hơn;
- Retry duplicate có thể nhân đôi side effect nếu sink không idempotent.

Nếu batch chứa item độc lập, có thể dùng partial failure hoặc split batch để cô lập record lỗi. Nếu cần atomicity toàn batch, phải kiểm tra transaction size, lock duration và giới hạn sink.

### Quy tắc chọn ban đầu

1. Chọn batch nhỏ đủ để đáp ứng latency khi traffic thấp.
2. Thử tăng batch để đo overhead/item giảm tới đâu.
3. Dừng tăng khi throughput gần bão hòa hoặc p95/p99, memory, retry cost bắt đầu xấu đi.
4. Đặt max item count, max byte và max wait để giới hạn rủi ro khi payload/arrival thay đổi.
5. Kiểm thử partial failure, retry và shutdown flush.

## 7. Chọn buffer capacity theo burst và memory budget

Buffer hấp thụ chênh lệch tốc độ trong thời gian ngắn. Nó không làm tăng sustainable throughput của stage.

### Ước lượng backlog từ burst

Nếu input rate trong burst là λin, output rate là λout, thời gian burst là T, backlog tăng gần đúng:

\[
\Delta Q \approx
\max(0, \lambda_{in} - \lambda_{out}) \times T
\]

Ví dụ input 8.000 item/s, stage xử lý 5.000 item/s trong burst 2 giây:

\[
\Delta Q = (8000 - 5000) \times 2 = 6000\ items
\]

Buffer cần hấp thụ khoảng 6.000 item nếu muốn không block/drop trong burst này, chưa tính backlog có sẵn và headroom. Nếu burst lặp lại trước khi queue drain, cần mô phỏng chuỗi burst chứ không chỉ một burst đơn.

### Drain time sau burst

Sau burst, giả sử input trở lại λnormal và output capacity là μ, backlog Q được drain khi μ lớn hơn λnormal:

\[
T_{drain} \approx
\frac{Q}{\mu - \lambda_{normal}}
\]

Với Q = 6.000, capacity 5.000 item/s và input bình thường 2.000 item/s:

\[
T_{drain} = 6000/(5000-2000) = 2\ seconds
\]

Nếu capacity chỉ bằng input bình thường, backlog không tự giảm. Buffer không thể bù cho thiếu capacity kéo dài.

### Ước lượng memory

Với N item chờ và payload trung bình S byte:

\[
M_{payload} \approx N \times S
\]

Memory thực tế còn có object header, reference, queue node, wrapper, serialized copy, compression buffer và allocator overhead:

\[
M_{total} \approx N \times
(S + O_{object} + O_{queue})
+ M_{copies} + M_{batch}
\]

Đây là mô hình để lập ngân sách; phải đo heap/off-heap thực tế bằng profiler hoặc load test. Nếu payload size có phân bố lệch, dùng p95/p99 hoặc worst-case hợp lý thay vì chỉ average.

### Ví dụ memory budget

Giả sử cần giữ 4.000 event, mỗi event có payload trung bình 3 KB, object/queue overhead 1 KB:

\[
M \approx 4000 \times (3 + 1)\ KB
= 16\ MB
\]

Nếu mỗi event còn được copy thêm một lần khi serialize và batch buffer giữ thêm 8 MB, footprint có thể vượt 24 MB. Con số này chưa gồm GC headroom và dữ liệu ở các queue khác.

### Giới hạn cả item count và bytes

Một bounded queue theo item count vẫn có thể vượt memory budget khi item lớn. Với payload biến thiên, cân nhắc:

- Queue item capacity;
- Byte budget/semaphore theo trọng lượng payload;
- Max payload size;
- Max batch bytes;
- Max in-flight bytes ở network/client.

Nếu byte permit được lấy khi enqueue, phải release ở mọi đường success, failure, rejection và cancellation. Leak permit sẽ làm pipeline ngừng nhận dữ liệu dù queue đã trống.

## 8. Bounded buffer, queue policy và overload

Một queue hữu hạn biến overload thành một sự kiện có thể quan sát và xử lý. Queue vô hạn thường chỉ trì hoãn failure cho tới khi memory cạn.

### Các policy phổ biến

| Policy | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Block/backpressure | Producer chờ capacity | Producer có thể chờ và không phải event loop |
| Reject | Từ chối item/task mới | Caller có thể retry/fail rõ ràng |
| Drop newest | Bỏ item mới | Dữ liệu mới ít quan trọng hơn hoặc có thể lấy mẫu |
| Drop oldest | Bỏ item cũ | Ưu tiên trạng thái mới nhất, ví dụ dashboard |
| Coalesce | Gộp nhiều update thành một | Update cùng key có thể thay thế nhau |
| Spill to disk | Chuyển backlog sang storage | Cần hấp thụ outage dài hơn memory budget |
| Durable handoff | Ghi vào broker/log | Cần replay và delivery sau restart |

Policy phải phù hợp semantics nghiệp vụ. Không dùng drop cho audit/payment/order event nếu không có durable recovery hoặc reconciliation.

### Chọn queue capacity theo latency budget

Queue lớn thường làm queue wait tăng khi consumer gần bão hòa. Nếu stage xử lý trung bình μ item/s và queue có N item, thời gian drain lý tưởng khi không có input mới xấp xỉ:

\[
W_{drain} \approx N/\mu
\]

Queue 10.000 item với capacity 2.000 item/s tương ứng khoảng 5 giây backlog. Nếu deadline chỉ 500 ms, queue này quá lớn cho workload đó dù memory vẫn đủ.

### Queue wait và overload feedback

Khi queue wait vượt budget:

- Giảm admission rate hoặc pause source nếu có thể;
- Giảm batch wait hoặc bỏ các bước không bắt buộc;
- Scale consumer nếu bottleneck có thể parallelize;
- Reject/drop theo policy;
- Chuyển dữ liệu sang durable buffer;
- Alert trước khi queue đầy hoàn toàn.

Không chỉ cảnh báo khi queue đạt 100%. Queue wait tăng nhanh thường là tín hiệu sớm hơn.

## 9. Chọn concurrency cho CPU-bound stage

Với CPU-bound work, số worker hữu ích thường gần số CPU core có thể cấp cho process, nhưng còn phụ thuộc thời gian GC, contention, native call và các workload khác trên host.

### Điểm bắt đầu

- Bắt đầu bằng số worker gần số core CPU được cấp;
- Đo CPU utilization, throughput, context switch, GC và p99;
- Tăng worker từng bước nhỏ;
- Dừng khi throughput không tăng tương ứng hoặc latency/contention xấu đi.

Nếu container được giới hạn 4 CPU, cấu hình 32 CPU worker không làm có 32 core. Nó có thể tăng context switching và queueing.

### Không dùng một pool cho mọi loại công việc

CPU transformation và blocking I/O có đặc tính khác nhau:

| Workload | Tài nguyên bị giữ | Cách chọn concurrency |
| --- | --- | --- |
| CPU-bound | CPU core | Gần số core được cấp, tune theo benchmark |
| Blocking I/O | Thread chờ network/disk | Có thể lớn hơn core nhưng phải giới hạn downstream |
| Async I/O | In-flight request, không nhất thiết giữ thread | Dựa trên latency, connection và service quota |
| Mixed | CPU + I/O | Tách stage/pool hoặc dùng scheduler phù hợp |

Không tăng CPU pool chỉ vì HTTP response chậm. Nếu worker bị block I/O, hãy xem xét async client hoặc dedicated I/O executor với bounded admission.

## 10. Chọn concurrency cho I/O-bound stage

Với I/O-bound stage, Little's Law giúp ước lượng số request in-flight:

\[
C \approx \lambda \times W
\]

Nếu cần 600 request/s và response time trung bình 120 ms:

\[
C \approx 600 \times 0.120 = 72
\]

Khoảng 72 request in-flight là ước lượng để duy trì throughput đó nếu downstream có thể phục vụ. Không có nghĩa phải tạo 72 thread.

### Áp dụng giới hạn downstream

Concurrency cuối cùng không thể vượt các giới hạn như:

- HTTP connection pool hoặc max concurrent stream;
- Database connection pool và transaction capacity;
- Broker partition/consumer quota;
- API rate limit;
- Server-side request concurrency;
- CPU/memory budget của downstream.

Nếu downstream chỉ cho 40 request đồng thời, cấu hình concurrency 100 ở client có thể tạo queue chờ 60 request và tăng latency mà không tăng throughput.

### Bulkhead và semaphore

Semaphore có thể giới hạn số operation in-flight:

```java
Semaphore permits = new Semaphore(40);

boolean acquired = permits.tryAcquire(100, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new RejectedExecutionException("downstream capacity exhausted");
}

try {
    callDownstream();
} finally {
    permits.release();
}
```

Đây là ví dụ cho blocking call. Với async operation, không release permit ngay sau khi tạo future; release khi future terminal:

```java
if (!permits.tryAcquire()) {
    return CompletableFuture.failedFuture(
        new RejectedExecutionException("too many in-flight requests")
    );
}

try {
    return client.callAsync()
        .whenComplete((value, error) -> permits.release());
} catch (RuntimeException error) {
    permits.release();
    throw error;
}
```

Test cả synchronous throw khi tạo request, future success, future failure và cancellation. Mỗi admission phải release đúng một permit. Nếu cancellation của future không dừng network request, permit release cần phản ánh khi request thực sự không còn tiêu thụ capacity theo contract của client.

Đoạn async minh họa giả định future terminal đồng nghĩa request đã ngừng chiếm capacity. Nếu cancel chỉ hủy future view còn request HTTP vẫn chạy, cần giữ request handle của client và release permit khi request thực sự kết thúc hoặc được hủy ở transport layer.

## 11. Phối hợp batch size, buffer và concurrency

Ba thông số phải được sizing cùng nhau vì chúng quyết định số item đang chờ, số item đang xử lý và lượng dữ liệu có thể bị giữ trong memory.

Giả sử:

- B: số item trong một batch;
- C: số batch in-flight;
- Q: số item tối đa đang chờ trước stage;
- S: payload/overhead trung bình mỗi item.

Ước lượng lượng item được giữ ở stage:

\[
N_{stage} \approx Q + B \times C + B_{forming}
\]

Trong đó Bforming là item đang được gom thành batch nhưng chưa được submit. Nếu batcher có nhiều partition/key, có thể có nhiều batch đang mở cùng lúc; khi đó phải cộng số batch forming trên tất cả key.

Memory ước lượng:

\[
M_{stage} \approx N_{stage} \times S_{effective}
+ M_{copies} + M_{client}
\]

Đây là mô hình capacity, không thay cho heap/off-heap measurement.

### Ví dụ phối hợp

Giả sử:

- Batch size 100 item;
- Tối đa 4 batch đang ghi;
- Buffer chờ 500 item;
- Batch đang hình thành có thể giữ thêm 100 item;
- Payload cùng overhead 4 KB/item.

Số item có thể nằm trong stage gần đúng:

\[
N = 500 + (100 \times 4) + 100 = 1000
\]

Memory payload/overhead gần đúng là 1000 × 4 KB = 4 MB, chưa tính client buffers, serialization copies, queue metadata và downstream.

### Chọn thứ tự điều chỉnh

Khi throughput chưa đạt:

1. Xác định bottleneck: CPU, network, sink, queue hoặc lock.
2. Nếu overhead mỗi request cao, thử tăng batch size trong latency budget.
3. Nếu stage I/O chờ response và downstream còn capacity, thử tăng concurrency.
4. Nếu input burst ngắn và stage có thể drain, chọn buffer đủ hấp thụ burst trong memory budget.
5. Nếu queue tăng liên tục, sửa capacity/admission hoặc bottleneck; không tiếp tục tăng buffer.

Không tăng cả ba cùng lúc. Nếu thay nhiều biến, khó biết thay đổi nào tạo lợi ích hoặc regression.

## 12. Backpressure phải xuyên suốt pipeline

Một graph có nhiều edge và mỗi edge có buffer riêng. Nếu upstream tiếp tục phát khi downstream chậm, backlog chỉ chuyển từ queue này sang queue khác.

```mermaid
flowchart LR
    S["Source"] --> Q1["Buffer A"]
    Q1 --> A["Transform"]
    A --> Q2["Buffer B"]
    Q2 --> B["Batch writer"]
    B --> DB["Database"]
    DB -. "capacity feedback" .-> B
    B -. "backpressure" .-> A
    A -. "backpressure" .-> S
```

### Các cơ chế feedback

- Pull-based source chỉ đọc khi downstream demand cho phép;
- Reactive Streams request(n) giới hạn số item được phát;
- Bounded queue từ chối hoặc block producer;
- Semaphore giới hạn in-flight operation;
- Rate limiter giới hạn số request theo thời gian;
- Broker consumer pause/resume theo partition;
- Durable queue giữ dữ liệu khi consumer tạm thời không theo kịp.

### Buffer ở từng edge

Với graph nhiều stage, đặt capacity riêng cho từng edge theo:

- Payload size và memory budget;
- Processing rate của consumer;
- Burst duration;
- Latency budget còn lại;
- Khả năng pause/retry của producer;
- Mức độ quan trọng của dữ liệu.

Không cộng đơn giản mọi queue capacity rồi coi đó là một buffer duy nhất. Item có thể được copy hoặc đồng thời tồn tại ở nhiều stage; cần xem ownership và data lifetime.

### Backpressure không phải rate limiting

- Backpressure truyền tín hiệu capacity từ consumer về producer.
- Rate limiting giới hạn tốc độ theo thời gian, có thể độc lập với queue depth.
- Concurrency limiting giới hạn số operation in-flight.

Một pipeline có thể cần cả ba. Ví dụ API downstream giới hạn 100 request/s và tối đa 20 request đồng thời; source cũng phải pause khi queue đạt ngưỡng.

## 13. Sizing cho pipeline nhiều stage và fan-out

Một stage không tồn tại độc lập. Throughput của graph bị giới hạn bởi stage có sustainable capacity thấp nhất, nếu không có buffer/durable handoff và scale phù hợp.

\[
\mu_{pipeline} \leq \min(\mu_1, \mu_2, \ldots, \mu_n)
\]

Với fan-out, một event có thể tạo nhiều output. Nếu một input tạo trung bình F downstream item, tốc độ output nhánh đó xấp xỉ:

\[
\lambda_{branch} = \lambda_{input} \times F
\]

Ví dụ source 2.000 event/s, mỗi event tạo 3 record cho analytics và 1 record cho audit. Nhánh analytics nhận khoảng 6.000 record/s, nhánh audit nhận 2.000 record/s. Cần sizing buffer và concurrency theo rate của từng nhánh.

### Join và skew

Join chờ nhiều input có thể giữ state và buffer cho tới khi đủ dữ liệu. Nếu một nhánh chậm hoặc key phân bố lệch:

- Buffer phía nhánh nhanh có thể tăng;
- In-flight state của join tăng;
- Latency end-to-end bị chi phối bởi nhánh chậm;
- Một hot key có thể tạo backlog riêng.

Không chỉ dùng throughput tổng. Đo lag, queue và service time theo partition/key group hoặc operator.

### Fan-out có thể nhân memory

Nếu cùng một payload được giữ ở 4 subscriber buffer, footprint có thể gần 4 lần payload references/metadata; nếu implementation copy payload, có thể tăng hơn. Xác minh semantics chia sẻ immutable object hay copy buffer.

## 14. Ví dụ sizing: ghi batch vào database

Yêu cầu giả định:

- Input trung bình 5.000 event/s, peak 8.000 event/s trong 2 giây;
- Sink ghi batch 100 event;
- Một batch mất trung bình 25 ms;
- Database chấp nhận tối đa 6 transaction đồng thời;
- Queue wait budget 100 ms;
- Payload cùng overhead 2 KB/event.

### Bước 1: ước lượng capacity với concurrency 6

\[
\mu \approx \frac{100 \times 6}{0.025}
= 24.000\ events/s
\]

Đây là ước lượng lý thuyết. Cần đo thực tế vì database có thể giảm tốc khi sáu transaction cùng ghi.

### Bước 2: tính backlog burst

Nếu stage thực tế chỉ xử lý 6.000 event/s trong peak:

\[
\Delta Q = (8000 - 6000) \times 2
= 4000\ events
\]

Con số 6.000 event/s ở bước này là capacity sustained đo được trong điều kiện peak giả định; nó có thể thấp hơn ước lượng lý thuyết ở bước 1 do contention, batch latency tăng hoặc bottleneck khác. Khi sizing production, dùng capacity đo được thay vì lấy công thức lý thuyết làm cam kết.

Queue capacity 4.000 item chỉ đủ cho burst lý tưởng này nếu queue trống từ đầu. Thực tế cần headroom và tính thêm backlog trước burst.

### Bước 3: kiểm tra queue wait

Với throughput consumer 6.000 event/s, 4.000 item backlog tương đương:

\[
W_{drain} \approx 4000/6000 = 0.667\ s
\]

Queue này vượt queue wait budget 100 ms. Do đó không nên giữ đủ 4.000 item trong memory nếu SLA bắt buộc latency 100 ms. Cần pause/reject source, durable handoff, hoặc tăng capacity sink nếu database cho phép.

### Bước 4: kiểm tra memory

4.000 event × 2 KB ≈ 8 MB payload/overhead, chưa tính batch buffers, serialized copies, queue metadata và headroom. Memory có thể chấp nhận nhưng latency vẫn không đạt; memory budget không phải tiêu chí duy nhất.

### Bước 5: quyết định

Giải pháp có thể là:

- Batch 100, max wait 20 ms;
- Concurrency tối đa 6 theo giới hạn database;
- Queue ngắn theo latency budget;
- Pause source hoặc durable handoff khi peak vượt capacity;
- Alert theo queue wait và database latency.

Không tăng concurrency vượt connection/transaction capacity chỉ để hấp thụ burst.

## 15. Ví dụ sizing: gọi HTTP API bất đồng bộ

Yêu cầu giả định: cần 500 response/s; thời gian response trung bình 100 ms; downstream cho phép tối đa 80 request đồng thời và rate limit 600 request/s.

Theo Little's Law:

\[
C \approx 500 \times 0.1 = 50
\]

Khoảng 50 request in-flight là điểm bắt đầu. Giới hạn downstream là 80, nên có thể thử concurrency 50–60, sau đó đo p95/p99 và tỷ lệ lỗi. Không cần 500 thread nếu HTTP client là asynchronous.

Nếu response time tăng lên 300 ms khi tải cao:

\[
C \approx 500 \times 0.3 = 150
\]

Nhưng downstream chỉ cho 80 request đồng thời. Đây là dấu hiệu capacity không đủ để giữ 500 response/s ở latency đó. Tăng concurrency lên 150 sẽ vi phạm quota và có thể làm latency tăng thêm. Cần giảm arrival, tối ưu API, cache hoặc thay đổi SLA.

### Kết hợp rate và concurrency limit

- Rate limiter: không vượt 600 request/s;
- Semaphore/bulkhead: không quá 80 request in-flight;
- Bounded pending queue: giới hạn request chờ admission;
- Deadline: không gửi request khi remaining budget không đủ;
- Retry: chỉ retry lỗi phù hợp, có backoff và retry budget.

## 16. Java: bounded executor và giới hạn in-flight

Ví dụ sau minh họa executor có queue hữu hạn và semaphore giới hạn số operation được nhận. Method submit nằm trong một class có process và kiểu Request do ứng dụng định nghĩa. AbortPolicy làm admission thất bại rõ ràng khi queue đầy:

```java
int workers = 8;
int queueCapacity = 32;
int maxInFlight = 40;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);

Semaphore inFlight = new Semaphore(maxInFlight);

void submit(Request request) {
    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException("in-flight limit reached");
    }

    try {
        executor.execute(() -> {
            try {
                process(request);
            } finally {
                inFlight.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        inFlight.release();
        throw rejected;
    }
}
```

Ở ví dụ này, permit được lấy trước khi submit và release nếu executor reject hoặc task hoàn tất. Nếu task có thể bị hủy trước khi bắt đầu, wrapper cần bảo đảm permit cũng được release đúng một lần cho task bị loại khỏi queue. Cách đơn giản là dùng một task wrapper có trạng thái atomic để bảo vệ release khi run/cancel/reject.

### Vì sao không dùng CallerRunsPolicy mặc định?

CallerRunsPolicy có thể làm thread submit thực thi task khi pool đầy, tạo feedback nhưng cũng có thể khiến event loop hoặc request thread chạy công việc blocking. Chỉ dùng khi caller thread được phép xử lý task và latency behavior đã được đo.

### Graceful shutdown

```java
executor.shutdown();
if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    List<Runnable> neverStarted = executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        logger.warn("Executor did not terminate");
    }
}
```

Trong ứng dụng thực tế, dừng admission trước, chờ in-flight drain, sau đó shutdown executor. Nếu có task bị loại khỏi queue bởi shutdownNow, cần xử lý permit/resource tương ứng; không giả định task chưa chạy tự động cleanup.

## 17. Quy trình benchmark và tuning

Mỗi vòng tuning chỉ thay một nhóm thông số để biết nguyên nhân của kết quả.

### Chuẩn bị benchmark

1. Dùng dataset và payload distribution gần production.
2. Đặt source rate có kiểm soát, gồm steady load và burst.
3. Cố định CPU/memory/network quota.
4. Đo baseline với batch nhỏ, buffer bounded và concurrency bảo thủ.
5. Ghi throughput, p50/p95/p99, queue wait, in-flight, memory, CPU, GC và downstream errors.
6. Chạy đủ lâu để qua warm-up và thấy steady state.
7. Lặp lại để xác định variance.

### Ma trận tuning

| Thử nghiệm | Thay đổi | Theo dõi |
| --- | --- | --- |
| Batch | Tăng B từng bước | Throughput, batch wait, p99, retry cost |
| Buffer | Tăng/giảm Q | Queue wait, memory, burst drain, drop/reject |
| Concurrency | Tăng C từng bước | Throughput, downstream latency, pool wait, errors |
| Flush timer | Giảm/tăng maxWait | Low-volume latency và batch fill ratio |
| Payload | Dùng p95/p99 size | Byte budget, GC, serialization, network |
| Overload | Đẩy input vượt capacity | Admission, backpressure, bounded memory |

### Tiêu chí dừng

Dừng tăng thông số khi:

- Throughput không còn tăng đáng kể;
- p95/p99 vượt SLA;
- Queue wait hoặc backlog tăng liên tục;
- CPU/GC/context switching tăng nhưng throughput không tăng;
- Downstream error, timeout hoặc connection wait tăng;
- Memory/GC pressure vượt budget;
- Retry làm tải khuếch đại.

### Tối ưu theo bottleneck

| Dấu hiệu | Hướng xử lý |
| --- | --- |
| CPU gần bão hòa, queue CPU tăng | Tối ưu transform, giảm allocation, tune CPU parallelism |
| CPU thấp, I/O pending cao | Async I/O hoặc tăng concurrency trong quota |
| Sink latency tăng theo concurrency | Giảm concurrency, batch hợp lý, tối ưu sink |
| Queue wait tăng nhưng service time ổn định | Admission/backpressure hoặc tăng consumer capacity |
| GC pause và allocation tăng | Giảm batch/buffer/copy, tối ưu object lifetime |
| Một partition lag cao | Xử lý skew/hot key, repartition hoặc isolate key |
| Retry rate tăng khi tải tăng | Giảm admission, exponential backoff, retry budget |

## 18. Các anti-pattern khi chọn batch, buffer và concurrency

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Queue vô hạn | Memory tăng đến OOM | Bounded queue và overload policy |
| Buffer lớn để che throughput thiếu | Queue wait và stale data tăng | Tăng capacity thực hoặc giảm admission |
| Batch cực lớn | Latency gom lô, memory và retry blast radius tăng | Max items + max bytes + max wait |
| Batch quá nhỏ | Nhiều round-trip và overhead | Tăng batch tới điểm throughput bão hòa |
| Concurrency bằng số thread tùy ý | Pool contention hoặc downstream overload | Sizing theo service time, quota và benchmark |
| Dùng CPU pool cho blocking I/O | Worker bị chiếm khi chờ | Tách pool hoặc async I/O |
| Semaphore release thiếu ở failure | Permit leak, pipeline ngừng admission | Release đúng một lần trên mọi terminal path |
| Chỉ giới hạn item count | Payload lớn làm vượt memory | Byte budget và max payload |
| Retry ngay khi reject | Retry storm và queue càng đầy | Backoff, jitter và retry budget |
| Chỉ đo average | Tail latency bị che khuất | Histogram p95/p99 và queue wait |
| Tăng batch, buffer, concurrency cùng lúc | Không biết biến nào gây thay đổi | Tuning từng nhóm và lưu baseline |
| Không flush khi shutdown | Mất batch đang hình thành | Stop admission, drain và flush theo deadline |

## 19. Checklist chọn thông số

### Batch

- [ ] Đã đo fixed overhead và per-item cost.
- [ ] Batch size đáp ứng latency budget.
- [ ] Có max item count, max bytes và max wait.
- [ ] Đã kiểm tra transaction size, retry và poison record.
- [ ] Có flush/drain behavior khi shutdown.

### Buffer

- [ ] Queue có capacity hữu hạn.
- [ ] Capacity được tính theo burst và drain time.
- [ ] Memory budget tính payload, object overhead và copies.
- [ ] Queue wait không vượt deadline/SLA.
- [ ] Có block/reject/drop/spill/durable policy phù hợp.

### Concurrency

- [ ] Phân biệt CPU-bound, blocking I/O và async I/O.
- [ ] In-flight được tính theo latency và throughput mục tiêu.
- [ ] Không vượt connection pool, API quota hoặc sink capacity.
- [ ] Permit được release trên success, failure, reject và cancel.
- [ ] Có timeout, deadline và retry budget.

### Benchmark và vận hành

- [ ] Có steady load, burst, slow consumer và overload test.
- [ ] Đo throughput, p95/p99, queue wait, memory, CPU và downstream latency.
- [ ] Có metric cho queue depth, in-flight, reject/drop và backlog drain.
- [ ] Tuning có baseline, mỗi vòng thay đổi có kiểm soát.
- [ ] Có headroom và kế hoạch scale/pause khi vượt capacity.

## 20. Bài tập tự kiểm tra

**Câu 1.** Batch size, buffer capacity và concurrency khác nhau thế nào?

*Đáp án:* Batch size là số item gom cho một lần xử lý; buffer capacity là số item có thể chờ; concurrency là số operation được thực hiện cùng lúc.

**Câu 2.** Stage hoàn tất 2.000 request/s với thời gian ở stage trung bình 40 ms. Cần bao nhiêu request in-flight theo Little's Law?

*Đáp án:* \(L = 2000 \times 0.040 = 80\) request.

**Câu 3.** Producer tạo 8.000 item/s, consumer xử lý 5.000 item/s trong 2 giây. Backlog tăng bao nhiêu?

*Đáp án:* \((8000 - 5000) \times 2 = 6.000\) item, giả sử queue ban đầu không có backlog và tốc độ không đổi.

**Câu 4.** Vì sao buffer đủ memory nhưng vẫn có thể không đạt SLA?

*Đáp án:* Queue wait/drain time có thể vượt deadline. Memory capacity không đồng nghĩa latency capacity.

**Câu 5.** Một HTTP API cần 500 response/s với latency 100 ms. Ước lượng concurrency và các giới hạn cần kiểm tra?

*Đáp án:* Khoảng \(500 \times 0.1 = 50\) request in-flight; cần kiểm tra connection pool, API quota, server concurrency, error rate và p95/p99.

**Câu 6.** Vì sao tăng concurrency có thể làm throughput giảm?

*Đáp án:* Contention, connection exhaustion, lock, server queueing, context switching và GC có thể làm service time tăng.

**Câu 7.** Khi nào nên giới hạn batch theo byte thay vì chỉ theo item?

*Đáp án:* Khi payload size biến thiên lớn hoặc có giới hạn request/network/memory theo byte.

**Câu 8.** Queue backlog tăng liên tục dù buffer chưa đầy. Nên làm gì?

*Đáp án:* Tìm bottleneck và xử lý sustainable capacity/admission. Tăng buffer chỉ trì hoãn thời điểm đầy.

## Ghi nhớ

Batch size tối ưu overhead nhưng phải nằm trong latency, memory và retry budget. Buffer hấp thụ burst ngắn nhưng không sửa được thiếu throughput kéo dài; hãy tính cả byte footprint và thời gian drain. Concurrency cần được ước lượng từ throughput × latency rồi giới hạn bởi CPU, connection pool, API quota và khả năng thật của downstream.

Dùng Little's Law để tạo điểm bắt đầu, bounded queues và backpressure để giữ hệ thống ổn định, batch có max size/max bytes/max wait để cân bằng throughput với latency. Benchmark bằng workload đại diện, đo p95/p99 và queue wait, điều chỉnh từng thông số một và dừng khi throughput bão hòa hoặc downstream bắt đầu suy giảm.
