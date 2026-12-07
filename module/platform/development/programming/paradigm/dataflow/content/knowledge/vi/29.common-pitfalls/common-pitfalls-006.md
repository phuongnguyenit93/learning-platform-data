# Xem hàng đợi không giới hạn là cách giải quyết nghẽn tải

Hàng đợi không giới hạn (unbounded queue) thường làm một pipeline trông có vẻ ổn định hơn trong thời gian đầu: producer tiếp tục gửi việc, queue tiếp tục nhận, request không bị từ chối và lỗi “queue full” biến mất. Nhưng queue không làm consumer xử lý nhanh hơn. Nếu tốc độ công việc đi vào lớn hơn tốc độ xử lý trong thời gian dài, backlog sẽ tăng liên tục, thời gian chờ kéo dài và bộ nhớ bị giữ bởi các item chưa xử lý.

Trong JVM, một queue chứa task có thể giữ cả payload, closure, request context, buffer và các object được task tham chiếu. Khi backlog tăng, heap pressure và thời gian GC tăng; cuối cùng hệ thống có thể timeout hàng loạt, reject ở tầng downstream, hoặc hết bộ nhớ. Một hàng đợi vô hạn thường trì hoãn và khuếch đại failure thay vì giải quyết bottleneck.

Trong module **DATAFLOW_PROGRAMMING**, queue là một phần của dataflow graph và phải có contract rõ ràng về capacity, admission, backpressure, ordering, overload và recovery. Bài học này tập trung vào hiểu lầm “cứ tăng queue là hết nghẽn”, cách nhận diện backlog tăng, và cách thiết kế bounded queue cùng overload policy phù hợp.

## 1. Queue chỉ hấp thụ chênh lệch tốc độ trong thời gian ngắn

Một queue tách producer khỏi consumer theo thời gian. Producer có thể gửi item trước, consumer xử lý sau. Điều này hữu ích khi tốc độ đến dao động, nhưng queue không tạo thêm processing capacity.

```mermaid
flowchart LR
    P["Producer"] --> Q["Queue"]
    Q --> C["Consumer"]
    C --> D["Downstream"]
    P -. "arrival rate λ" .-> Q
    Q -. "backlog Q(t)" .-> C
    C -. "service rate μ" .-> D
```

Ba đại lượng cần phân biệt:

- **Arrival rate (λ):** số item đi vào queue mỗi giây.
- **Service rate (μ):** số item consumer hoàn tất mỗi giây.
- **Backlog (Q):** số item đã nhận nhưng chưa được xử lý xong.

Nếu λ thấp hơn μ trong thời gian đủ dài, consumer có thể bắt kịp và queue drain. Nếu λ cao hơn μ liên tục, backlog tăng. Queue chỉ quyết định hệ thống giữ được bao lâu trước khi phải từ chối, pause, drop hoặc lưu dữ liệu ở nơi khác.

Ví dụ producer gửi 8.000 event/s, consumer xử lý 6.000 event/s. Mỗi giây queue tăng xấp xỉ 2.000 event. Queue có một triệu slot không biến consumer thành hệ thống 8.000 event/s; nó chỉ trì hoãn thời điểm queue đầy.

## 2. Tính tốc độ tăng backlog

Trong một khoảng thời gian ngắn, nếu arrival và service rate gần như ổn định:

\[
\Delta Q \approx \max(0, \lambda_{in} - \lambda_{out}) \times T
\]

Trong đó T là thời gian kéo dài của tình trạng lệch tốc độ.

Ví dụ input 8.000 item/s, output 5.000 item/s trong 30 giây:

\[
\Delta Q = (8000 - 5000) \times 30 = 90.000\ items
\]

Nếu queue ban đầu đã có 20.000 item, cuối khoảng đó backlog xấp xỉ 110.000 item.

### Backlog có thể tăng dù traffic trung bình thấp

Một hệ thống có average input 4.000 item/s vẫn có thể nghẽn nếu peak input tăng lên 15.000 item/s trong nhiều phút, downstream giảm tốc do compaction/GC, consumer bị restart, một partition/key nóng nhận phần lớn traffic, hoặc retry làm số attempt lớn hơn số logical event.

Sizing chỉ theo average rate sẽ bỏ qua những giai đoạn queue tăng nhanh nhất.

### Khi nào queue có thể drain?

Sau burst, nếu input trở về λnormal và consumer có capacity μ, backlog chỉ giảm khi μ lớn hơn λnormal:

\[
T_{drain} \approx \frac{Q}{\mu - \lambda_{normal}}
\]

Ví dụ backlog 90.000 item, consumer xử lý 8.000 item/s, input bình thường 5.000 item/s:

\[
T_{drain} = \frac{90000}{8000 - 5000} = 30\ seconds
\]

Nếu consumer chỉ xử lý đúng bằng input bình thường, backlog không tự giảm. Nếu input vẫn lớn hơn capacity, backlog tiếp tục tăng dù queue còn nhiều chỗ.

## 3. Queue vô hạn biến overload thành backlog tăng mãi

Queue bounded làm overload lộ ra tại một thời điểm xác định: producer phải chờ, item bị reject hoặc policy khác được kích hoạt. Queue unbounded tiếp tục nhận item và che mất sự mất cân bằng.

“Unbounded” ở đây nghĩa là queue không có capacity hữu hạn được cấu hình cho admission; nó không có nghĩa bộ nhớ máy là vô hạn. Trong ứng dụng Java, giới hạn thực tế thường là heap, giới hạn kích thước collection hoặc tài nguyên process. Khi chạm giới hạn đó, failure xảy ra muộn và thường khó kiểm soát hơn một lần reject có chủ đích.

```mermaid
flowchart TD
    A["Arrival rate > service rate"] --> B["Unbounded queue accepts more work"]
    B --> C["Queue depth and item age grow"]
    C --> D["More memory retained"]
    D --> E["GC / latency / timeout increase"]
    E --> F["Retries and downstream failures"]
    F --> B
```

Đây là một vòng khuếch đại:

1. Consumer chậm hơn producer;
2. Queue nhận thêm item;
3. Item chờ lâu hơn và giữ resource lâu hơn;
4. Request hết deadline trước khi được xử lý;
5. Caller retry hoặc tạo request mới;
6. Arrival rate thực tăng thêm.

Khi queue không có giới hạn, hệ thống có thể tiếp tục nhận công việc mà gần như không còn khả năng hoàn thành trong SLA.

### Queue lớn không đồng nghĩa throughput cao

Throughput bền vững của pipeline vẫn bị giới hạn bởi stage chậm nhất hoặc quota downstream. Queue lớn chỉ cho phép số lượng công việc đang chờ tăng lên.

### Queue không phải nơi lưu trữ bền vững

Queue trong heap thường mất khi process restart. Nếu cần giữ dữ liệu qua outage/restart, dùng durable broker, log hoặc storage với retention, replication và replay semantics phù hợp. Không nên dùng heap như một message store.

## 4. Queue dài làm latency tăng dù không có item nào bị mất

Một hệ thống có thể báo “không drop event” nhưng vẫn không đáp ứng SLA vì event nằm chờ quá lâu.

Little's Law:

\[
L = \lambda \times W
\]

Với queue ổn định:

\[
L_q = \lambda \times W_q
\]

Trong đó Lq là số item trung bình đang chờ, λ là throughput đi qua queue và Wq là thời gian chờ trung bình.

Ví dụ queue giữ trung bình 12.000 item, throughput là 4.000 item/s:

\[
W_q = 12000 / 4000 = 3\ seconds
\]

Ngay cả khi consumer cuối cùng xử lý hết item, latency đã ít nhất khoảng 3 giây do thời gian chờ trung bình của queue.

### Đừng nhầm capacity tối đa với queue depth trung bình

Little's Law dùng số lượng và thời gian trung bình trong một hệ thống ổn định. Không lấy max queue capacity thay cho Lq. Khi backlog tăng liên tục, hệ thống không ở steady state; hãy đo arrival/service rate và tốc độ tăng queue trực tiếp.

### Queue age thường hữu ích hơn depth đơn lẻ

Hai queue cùng có 10.000 item có thể khác nhau: queue A nhận item cách đây 20 ms và consumer đang drain nhanh; queue B có item cũ nhất từ 15 phút trước và consumer không theo kịp. Theo dõi oldest-item age và queue wait distribution để biết backlog có ảnh hưởng SLA không.

## 5. Queue giữ lại memory trong JVM

Một item trong queue không chỉ là payload. Tùy implementation, queue có thể giữ:

- Object payload và object graph được tham chiếu;
- Runnable/Callable closure giữ request context hoặc service object;
- Queue node, reference và synchronization metadata;
- Serialized copy, byte buffer hoặc compression buffer;
- Trace context, MDC và các header;
- Retry metadata, timer và callback.

Ước lượng ban đầu:

\[
M_{retained} \approx Q \times S_{effective}
\]

S_effective phải bao gồm phần memory thực sự còn reachable từ item trong queue, không chỉ số byte payload trên wire.

Ví dụ queue giữ 200.000 task; mỗi task giữ trung bình 6 KB payload và object graph:

\[
M \approx 200000 \times 6\ KB = 1.2\ GB
\]

Con số thực tế phụ thuộc object sharing, compressed references, queue implementation và GC. Nhưng phép tính cho thấy queue depth lớn có thể chiếm phần lớn heap dù payload truyền trên network nhỏ hơn nhiều.

### Vì sao GC không thể giải phóng item đang chờ?

Item còn reachable từ queue nên garbage collector không thể thu hồi. Khi consumer chậm, queue giữ item lâu hơn; object sống lâu có thể được promote sang old generation, làm tăng chi phí collection.

### Phân biệt backlog với memory leak

- **Backlog:** memory tăng vì queue đang giữ công việc hợp lệ chưa xử lý; khi consumer drain, memory có thể giảm.
- **Memory leak:** object không còn cần thiết nhưng vẫn bị giữ bởi reference ngoài ý muốn.

Unbounded queue có thể tạo memory pressure mà không phải leak theo nghĩa kỹ thuật. Cần kiểm tra queue depth, object retention và heap dump để phân biệt.

## 6. Queue vô hạn làm retry và timeout trở nên vô ích

Giả sử request có deadline 2 giây nhưng phải chờ 10 giây trong queue. Khi consumer bắt đầu xử lý, caller có thể đã timeout. Việc xử lý item lúc này tiêu tốn CPU/database mà kết quả không còn được caller chấp nhận.

### Expired work

Một item nên mang deadline hoặc thời gian hết hạn nếu nghiệp vụ cho phép. Trước khi xử lý, consumer có thể bỏ item đã hết hạn theo policy, chuyển sang compensation/reconciliation, ghi nhận expired count và reason, hoặc không gọi downstream nếu không còn đủ time budget.

Không drop tùy tiện các event cần audit hoặc accounting; expired policy phải phù hợp semantics.

### Retry amplification

Khi caller timeout do queue wait rồi retry ngay, attempt cũ vẫn nằm trong queue, attempt mới được enqueue, cả hai có thể được xử lý sau đó, duplicate side effect có thể xảy ra và queue càng tăng.

Retry cần exponential backoff, jitter, retry budget, idempotency key và giới hạn số attempt. Nếu overload là nguyên nhân, retry ngay lập tức thường làm tình trạng nặng hơn.

## 7. Queue trong ThreadPoolExecutor có thể không bounded như bạn nghĩ

Một bẫy phổ biến trong Java là dùng:

```java
ExecutorService executor = Executors.newFixedThreadPool(8);
```

Factory này dùng số worker cố định và một `LinkedBlockingQueue` không giới hạn theo capacity cấu hình cho các task chờ. Nếu submit task nhanh hơn tốc độ 8 worker xử lý, queue tiếp tục tăng.

### maxPoolSize không tự giải quyết queue unbounded

Với `ThreadPoolExecutor`, thứ tự admission thông thường là:

1. Tạo worker tới `corePoolSize`;
2. Khi đủ core worker, thử enqueue task;
3. Chỉ khi queue từ chối task mới xem xét tạo worker tới `maximumPoolSize`;
4. Nếu không enqueue được và đã đạt max worker, gọi rejection handler.

Vì queue không giới hạn luôn có thể nhận task (trong giới hạn tài nguyên thực tế), `maximumPoolSize` thường không làm pool tự tăng vượt core size.

### Hậu quả

- Số worker cố định không thay đổi;
- Queue chờ tăng theo tốc độ submit;
- Latency tăng nhưng submit vẫn thành công;
- Khi heap cạn, lỗi xuất hiện ở mức JVM thay vì admission boundary.

## 8. Dùng bounded queue để làm rõ admission capacity

Bounded queue đặt giới hạn số task được giữ chờ. Khi queue đầy, executor phải từ chối, chạy task ở caller thread hoặc áp dụng policy đã chọn.

```java
int workers = 8;
int queueCapacity = 256;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(() -> process(event));
} catch (RejectedExecutionException rejected) {
    recordRejected(event);
    throw rejected;
}
```

Với cấu hình này, tối đa khoảng 8 task đang chạy và 256 task đang chờ trong executor queue. Đây là giới hạn admission cho executor, không phải giới hạn tổng memory của ứng dụng: caller, upstream buffer, client queue và các stage khác vẫn có thể giữ thêm item.

### Capacity phải dựa trên byte và latency

Chọn 256 chỉ là ví dụ. Cần tính memory trung bình và tail của mỗi task, số task đang chạy và queue slot, queue wait tối đa, burst duration, downstream service rate và headroom cho GC/các queue khác.

Nếu task giữ 1 MB, queue 256 slot có thể rất lớn. Nếu task chỉ giữ một reference nhỏ đến payload ngoài heap, footprint khác; phải đo thực tế.

## 9. Chọn overload policy thay vì chỉ tăng queue

Queue đầy là lúc hệ thống cần quyết định cách bảo vệ tài nguyên và dữ liệu.

| Policy | Hành vi | Phù hợp khi | Rủi ro |
| --- | --- | --- | --- |
| Block producer | Chờ tới khi có slot | Producer có thể block an toàn | Có thể làm nghẽn event loop/request thread |
| Reject | Trả lỗi admission | Caller có thể xử lý hoặc retry có kiểm soát | Caller cần hiểu lỗi overload |
| Drop newest | Bỏ item mới | Sampling/telemetry có thể mất một phần | Mất dữ liệu mới |
| Drop oldest | Bỏ item cũ | Chỉ cần trạng thái mới nhất | Mất lịch sử |
| Coalesce | Gộp update cùng key | Update mới thay thế update cũ | Phải định nghĩa merge semantics |
| Spill to disk | Đưa backlog ra storage | Cần buffer lớn hơn heap | Disk quota, I/O và durability |
| Durable broker | Handoff vào log/broker | Cần replay qua restart | Retention, lag và broker capacity vẫn hữu hạn |

Không có policy đúng cho mọi loại dữ liệu. Audit, payment và order event thường cần durable handoff/reconciliation; telemetry có thể chấp nhận sampling; cache refresh có thể coalesce theo key.

### Block không phải lúc nào cũng an toàn

Nếu producer là event-loop thread, callback thread hoặc thread giữ lock/connection cần thiết cho consumer, block producer có thể gây deadlock hoặc starvation. Chỉ block ở boundary được phép chờ và có timeout.

## 10. Phân biệt put, offer và submit

Với `BlockingQueue`:

- `put(item)` chờ cho tới khi có capacity;
- `offer(item)` trả về ngay true/false;
- `offer(item, timeout, unit)` chờ tối đa thời gian đã định.

Ví dụ:

```java
boolean enqueue(Event event) throws InterruptedException {
    boolean accepted = queue.offer(event, 50, TimeUnit.MILLISECONDS);
    if (!accepted) {
        rejectAsOverloaded(event);
    }
    return accepted;
}
```

Method khai báo `throws InterruptedException` để caller quyết định hủy request hoặc khôi phục interrupt status ở boundary phù hợp. Timeout admission cần nằm trong request deadline; không chờ 50 ms nếu caller chỉ còn 10 ms.

### Admission nên xảy ra sớm

Nếu ứng dụng deserialize payload lớn, tạo nhiều object và mở transaction rồi mới kiểm tra queue capacity, nó đã tiêu tốn resource trước khi reject. Đặt admission control ở ingress hoặc trước bước tạo resource đắt tiền, đồng thời bảo vệ các queue downstream.

## 11. Bounded queue không thay thế backpressure

Bounded queue giới hạn số item được giữ tại một edge. Backpressure là cơ chế truyền tín hiệu demand/capacity từ consumer về producer để upstream giảm tốc hoặc ngừng phát.

```mermaid
flowchart LR
    S["Source"] --> Q1["Bounded edge"]
    Q1 --> T["Transform"]
    T --> Q2["Bounded edge"]
    Q2 --> W["Slow sink"]
    W -. "demand / capacity" .-> T
    T -. "pause / reduce demand" .-> S
```

Nếu queue đầy nhưng producer không nhận feedback, nó chỉ bị reject ở edge đó. Các producer khác hoặc upstream queue khác vẫn có thể tiếp tục tăng.

### Backpressure xuyên suốt graph

- Source có thể pause/resume hoặc giảm demand không?
- Adapter có truyền request(n) về source không?
- Queue nào bounded, queue nào còn unbounded?
- Slow subscriber có ảnh hưởng subscriber khác không?
- Khi source không thể pause, dùng durable broker hay reject policy nào?
- Có giới hạn tổng in-flight trên toàn pipeline không?

Một queue bounded ở cuối graph không đủ nếu upstream đã có nhiều queue unbounded.

## 12. Queue trong Reactive Streams và SubmissionPublisher

Reactive Streams định nghĩa demand qua `Subscription.request(n)`. Subscriber chỉ yêu cầu số item mà nó có thể tiếp nhận theo contract. Tuy nhiên, demand protocol không làm mọi adapter hoặc source tự động có buffer bounded.

### Adapter có thể làm mất hiệu quả backpressure

Ví dụ source callback-based phát nhanh, adapter đưa item vào queue nội bộ rồi mới phát tới Publisher. Nếu queue adapter unbounded, downstream demand không ngăn memory tăng ở adapter.

### SubmissionPublisher

Java `SubmissionPublisher` nhận executor và maximum buffer capacity. Capacity này hữu hạn; `submit` có thể block khi subscriber chậm và buffer đạt ngưỡng, còn `offer` cho phép caller xử lý kết quả admission theo policy.

Đừng coi SubmissionPublisher là queue vô hạn. Nhưng cũng cần kiểm tra capacity theo từng subscriber, hành vi khi nhiều subscriber chậm, thread gọi submit/offer, drop handler và retry behavior, executor dispatch có bounded không, close/termination và in-flight callback.

### Demand không đồng nghĩa service capacity

Subscriber có thể request nhiều item hơn mức sink thực tế xử lý được. Demand nên phản ánh capacity thật và số operation in-flight mà subscriber có thể quản lý.

## 13. Broker durable cũng có giới hạn

Chuyển queue từ heap sang broker giúp giữ dữ liệu qua restart và tách producer/consumer. Nhưng broker không phải nơi lưu vô hạn.

Các giới hạn cần biết:

- Retention theo thời gian hoặc dung lượng;
- Disk quota và replication factor;
- Partition count và throughput mỗi partition;
- Consumer lag và tốc độ drain;
- Network bandwidth và request quota;
- Broker-side backpressure/rejection;
- Behavior khi retention xóa segment cũ.

### Consumer lag là backlog ở tầng broker

Producer có thể tiếp tục publish trong khi consumer lag tăng. Điều đó không có nghĩa hệ thống không nghẽn; backlog đã chuyển từ heap queue sang durable log.

Đo lag theo partition, oldest unprocessed timestamp, input/output rate và thời gian dự kiến drain. Nếu lag tiến gần retention window, dữ liệu cũ có nguy cơ không còn đọc lại được.

### Durable queue và memory queue có mục tiêu khác nhau

Memory queue tối ưu handoff ngắn trong process. Durable broker phục vụ retention/replay và tách lifecycle process. Cả hai vẫn cần quota, monitoring, overload policy và capacity planning.

## 14. Retry có thể tạo thêm backlog

Retry là một nguồn arrival bổ sung. Khi downstream chậm, retry ngay có thể tạo nhiều attempt cho cùng một logical item.

Giả sử 5.000 logical event/s; mỗi event trung bình có thêm 2 retry attempt do timeout. Downstream có thể nhận tới 15.000 attempt/s trong khi chỉ có 6.000 capacity/s. Backlog sẽ tăng nhanh hơn mức input gốc.

### Giới hạn retry

- Exponential backoff;
- Jitter để phân tán retry;
- Retry budget theo tỷ lệ hoặc thời gian;
- Max attempts và deadline;
- Idempotency key;
- Circuit breaker khi dependency không khỏe;
- Dead-letter/quarantine cho item không thể xử lý;
- Không retry lỗi validation hoặc lỗi vĩnh viễn.

Đừng đưa tất cả retry trở lại queue chính ngay lập tức. Có thể dùng delayed retry queue hoặc scheduler có bounded capacity, nhưng phải tính retry queue vào memory/storage budget và quan sát oldest retry age.

## 15. Queue priority và head-of-line blocking

Một queue FIFO đơn giản có thể làm item ưu tiên cao phải chờ sau lượng lớn item ưu tiên thấp. Đây là head-of-line blocking.

### Khi cần phân luồng

- Tách queue theo workload/tenant/priority;
- Dùng weighted fair scheduling để tránh starvation;
- Giới hạn quota mỗi tenant;
- Dành capacity cho control/health traffic;
- Tách bulk processing khỏi latency-sensitive request.

Không tạo một queue riêng cho mỗi key vô hạn vì số queue cũng có thể tăng không kiểm soát. Cần giới hạn số partition/tenant và chính sách idle cleanup.

## 16. Quan sát queue trước khi hệ thống cạn tài nguyên

Queue depth là cần thiết nhưng chưa đủ. Một bộ metric nên có:

| Metric | Ý nghĩa |
| --- | --- |
| Queue depth | Số item đang chờ |
| Queue capacity/utilization | Đã dùng bao nhiêu phần capacity |
| Oldest item age | Item cũ nhất đã chờ bao lâu |
| Queue wait histogram | Phân bố thời gian chờ |
| Enqueue/dequeue rate | Arrival và service rate |
| Rejected/dropped count | Overload policy đã kích hoạt bao nhiêu |
| Queued bytes/retained bytes | Memory hoặc storage bị backlog giữ |
| In-flight count | Số operation đang xử lý |
| Consumer lag | Backlog trong broker |
| Retry rate/attempt count | Tải bổ sung do retry |
| GC pause/heap occupancy | Ảnh hưởng lên JVM |

### Alert theo xu hướng và SLA

Alert khi oldest item age vượt deadline, queue depth tăng liên tục, enqueue rate cao hơn dequeue rate, queue utilization cao kéo dài, rejection/drop tăng, broker lag tiến gần retention, hoặc heap occupancy/GC pause tăng cùng queue depth.

Không chỉ alert khi queue đạt 100%. Lúc đó hệ thống có thể đã vi phạm SLA từ lâu.

### Tránh cardinality cao

Không gắn event ID, request ID hoặc user ID vào metric label. Dùng trace/log để điều tra item cụ thể; metric dùng label có tập giá trị hữu hạn như stage, partition group, queue name hoặc tenant tier.

## 17. Load test phải có sustained overload

Benchmark chỉ chạy ở tải thấp hơn capacity sẽ không phát hiện queue unbounded.

Các kịch bản nên có:

1. **Steady state:** input thấp hơn capacity để đo baseline.
2. **Burst:** input cao hơn capacity trong thời gian ngắn rồi trở về bình thường.
3. **Sustained overload:** input cao hơn capacity đủ lâu để thấy queue growth.
4. **Slow consumer:** cố ý làm sink chậm hoặc tăng latency.
5. **Consumer outage:** dừng consumer rồi khởi động lại.
6. **Retry storm:** tạo timeout và lỗi transient có kiểm soát.
7. **Large payload:** kiểm tra byte retention và heap pressure.
8. **Hot partition/tenant:** dồn traffic vào một nhánh.
9. **Recovery/drain:** đo thời gian xử lý backlog sau khi capacity phục hồi.

### Kết quả cần chứng minh

- Memory vẫn trong budget;
- Queue không tăng vô hạn;
- Admission/reject/backpressure hoạt động đúng;
- p95/p99 và oldest age có giới hạn;
- Không mất dữ liệu ngoài policy;
- Consumer phục hồi và drain trong thời gian chấp nhận được;
- Retry không làm tải khuếch đại mất kiểm soát.

## 18. Cách xử lý khi queue đang tăng trong production

Khi thấy backlog tăng, xử lý theo thứ tự:

1. Xác định queue nào tăng và stage nào là consumer của queue đó.
2. So sánh enqueue/dequeue rate và oldest item age.
3. Kiểm tra CPU, GC, network, connection pool và downstream latency.
4. Xác định bottleneck là capacity thật hay một incident tạm thời.
5. Giảm admission/pause source nếu có thể.
6. Giảm retry và bật circuit breaker theo policy.
7. Scale consumer chỉ khi workload có thể parallelize và downstream còn capacity.
8. Chuyển sang durable handoff nếu cần giữ dữ liệu trong outage dài.
9. Theo dõi drain rate và thời gian phục hồi.
10. Sau incident, điều chỉnh queue limit và overload policy bằng dữ liệu đo được.

### Không scale mù quáng

Thêm consumer có thể không giúp nếu database đã bão hòa, một partition/key là bottleneck, external API có quota cố định, tăng consumer làm contention/lock tăng, hoặc worker mới cùng tranh một connection pool nhỏ.

Scale chỉ hiệu quả khi bottleneck có thể phân chia và downstream có capacity tương ứng.

## 19. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Dùng unbounded queue để tránh reject | Backlog và memory tăng không giới hạn | Bounded admission và overload policy |
| Chỉ tăng heap | Chỉ kéo dài thời gian trước khi cạn memory | Giới hạn queue, giảm input hoặc tăng capacity |
| Chỉ nhìn queue depth | Không biết item chờ bao lâu | Đo oldest age và queue wait |
| Dùng fixed thread pool mặc định cho workload burst | Unbounded task queue | ThreadPoolExecutor với bounded queue |
| Cho rằng maxPoolSize sẽ tự scale khi queue unbounded | Pool có thể chỉ chạy core workers | Hiểu admission order của ThreadPoolExecutor |
| Block event loop khi queue đầy | Starvation/deadlock | Non-blocking admission hoặc dedicated producer thread |
| CallerRunsPolicy ở thread không phù hợp | Event loop/request thread bị block | Chọn rejection policy theo caller context |
| Retry ngay khi reject/timeout | Retry storm | Backoff, jitter, budget và idempotency |
| Chuyển backlog sang broker rồi bỏ qua lag | Chạm retention/disk quota | Theo dõi lag, retention và drain time |
| Scale consumer vượt sink capacity | Contention và latency tăng | Tune theo bottleneck/downstream quota |
| Không có expired-item policy | Xử lý công việc đã hết deadline | Deadline-aware admission/consumer |

## 20. Checklist thiết kế queue an toàn

### Capacity và memory

- [ ] Mỗi queue có giới hạn item count hoặc byte capacity.
- [ ] Đã ước lượng retained memory của item/task.
- [ ] Đã tính cả queue ở upstream, executor, client và broker.
- [ ] Có headroom cho payload lớn, GC và burst.
- [ ] Có giới hạn oldest item age/queue wait.

### Admission và overload

- [ ] Producer biết queue đầy sẽ block, reject, drop, coalesce hay spill.
- [ ] Blocking chỉ xảy ra trên thread được phép chờ.
- [ ] Admission được kiểm tra trước khi tạo resource đắt tiền.
- [ ] Caller có deadline và overload response rõ ràng.
- [ ] Backpressure được truyền ngược nếu source hỗ trợ.

### Retry và recovery

- [ ] Retry có backoff, jitter, max attempts và retry budget.
- [ ] Side effect có idempotency/deduplication phù hợp.
- [ ] Durable handoff có retention, quota và replay policy.
- [ ] Có cách xử lý item hết hạn và poison record.
- [ ] Có kế hoạch drain backlog sau outage.

### Observability và vận hành

- [ ] Có queue depth, oldest age, enqueue/dequeue rate và rejection.
- [ ] Có queue wait histogram, bytes và consumer lag.
- [ ] Có alert trước khi queue đầy hoặc retention hết hạn.
- [ ] Load test có sustained overload và slow consumer.
- [ ] Có runbook giảm admission, pause source và scale an toàn.

## 21. Bài tập tự kiểm tra

**Câu 1.** Producer gửi 8.000 item/s, consumer xử lý 6.000 item/s trong 30 giây. Backlog tăng khoảng bao nhiêu?

*Đáp án:* \((8000 - 6000) \times 30 = 60.000\) item, giả sử rate ổn định và không có backlog ban đầu trong phần tăng thêm.

**Câu 2.** Vì sao queue vô hạn có thể làm latency tăng dù không drop item?

*Đáp án:* Item chờ lâu hơn trước khi consumer xử lý. Little's Law liên hệ số item trung bình trong queue với throughput và thời gian chờ.

**Câu 3.** `Executors.newFixedThreadPool(8)` có queue bounded không?

*Đáp án:* Không. Factory này dùng queue task không giới hạn; nếu submit nhanh hơn consumer, backlog có thể tăng trong heap.

**Câu 4.** Vì sao tăng heap không giải quyết gốc rễ overload?

*Đáp án:* Heap lớn chỉ cho phép giữ nhiều item hơn và trì hoãn OOM. Nếu arrival rate tiếp tục vượt service rate, backlog vẫn tăng.

**Câu 5.** Khi nào block producer là policy nguy hiểm?

*Đáp án:* Khi producer chạy trên event loop, thread giữ lock/resource cần cho consumer hoặc thread có nhiệm vụ dispatch callback.

**Câu 6.** Bounded queue có đồng nghĩa pipeline đã có backpressure không?

*Đáp án:* Không. Queue chỉ giới hạn buffer; cần cơ chế truyền feedback hoặc demand về upstream. Nếu không, producer chỉ nhận reject tại queue.

**Câu 7.** Vì sao chuyển queue sang broker không loại bỏ bài toán backlog?

*Đáp án:* Consumer lag vẫn tăng; broker có disk quota, retention, partition và network limits. Backlog chuyển tầng chứ không biến mất.

**Câu 8.** Khi queue tăng, có nên tăng consumer ngay không?

*Đáp án:* Chỉ khi stage có thể parallelize và downstream còn capacity. Nếu sink đã bão hòa, thêm consumer có thể làm tình trạng tệ hơn.

## Ghi nhớ

Queue là vùng đệm để hấp thụ dao động ngắn, không phải capacity xử lý. Khi arrival rate vượt service rate kéo dài, backlog, queue age, latency và memory đều tăng. Trong JVM, item đang chờ giữ lại payload và object graph nên unbounded queue có thể dẫn tới GC pressure và OOM; timeout rồi retry còn có thể khuếch đại tải.

Hãy đặt bounded capacity cho từng edge, tính cả byte footprint và latency budget, chọn overload policy theo semantics dữ liệu, và truyền backpressure về source khi có thể. Theo dõi enqueue/dequeue rate, oldest item age, queue wait, rejection, retained bytes và consumer lag. Kiểm thử sustained overload và recovery, thay vì chỉ benchmark lúc hệ thống còn dư capacity.
