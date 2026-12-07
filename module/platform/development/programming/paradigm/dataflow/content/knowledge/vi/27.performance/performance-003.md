# Đo riêng chi phí tính toán, xếp hàng và truyền dữ liệu

Một pipeline dataflow có thể chậm vì nhiều nguyên nhân khác nhau. Phép biến đổi có thể tiêu tốn CPU; packet có thể phải chờ trong queue; producer có thể bị chặn vì queue đầy; dữ liệu có thể tốn thời gian serialize, gửi qua network hoặc chờ ACK. Nếu chỉ đo tổng thời gian từ source tới sink, ta biết pipeline chậm nhưng chưa biết phần nào tạo ra độ trễ.

Muốn tối ưu đúng chỗ, cần chia phép đo thành các khoảng có ranh giới rõ ràng: **thời gian tính toán (compute time), thời gian chờ được nhận vào queue (admission/backpressure wait), thời gian packet nằm trong queue (queue residence time) và thời gian truyền dữ liệu (transfer time)**. Các khoảng này có ý nghĩa khác nhau và cần được đo bằng timestamp hoặc metric riêng.

Bài thuộc chương **Hiệu năng** của module **DATAFLOW_PROGRAMMING**. Nội dung giải thích cách xác định mốc đo, dùng đồng hồ monotonic, tách compute khỏi queue và transfer, đo queue wait/backpressure, serialization/network handoff, phân tích latency của graph song song, thiết kế benchmark cô lập từng chi phí và đối chiếu với phép đo end-to-end. Ví dụ Java 17 dùng một connection có buffer hữu hạn để ghi nhận admission wait và queue residence; JMH được dùng riêng để đo phép tính thuần.

## 1. Vì sao phải tách các loại chi phí?

Xét một pipeline:

~~~mermaid
flowchart LR
    S["Source"] --> T["Serialize"]
    T --> Q1[["Input queue"]]
    Q1 --> C["Compute / transform"]
    C --> Q2[["Output queue"]]
    Q2 --> D["Deserialize / transfer"]
    D --> K["Sink"]
~~~

Tổng latency có thể chịu ảnh hưởng của nhiều phần:

| Chi phí | Câu hỏi cần trả lời |
| --- | --- |
| Compute | Component thực sự dùng bao lâu để xử lý packet? |
| Admission/backpressure | Producer phải chờ bao lâu trước khi queue nhận packet? |
| Queue residence | Packet nằm trong queue bao lâu trước khi consumer lấy ra? |
| Transfer | Serialize, truyền qua transport, deserialize hoặc handoff mất bao lâu? |
| Scheduling | Worker mất bao lâu từ lúc có thể chạy tới lúc thực sự được chạy? |
| Downstream wait | Component chờ database, HTTP service, broker hoặc sink bao lâu? |

Nếu gộp tất cả vào một số đo, rất dễ tối ưu nhầm:
- Compute nhanh nhưng queue wait cao: viết lại transformation ít giúp ích.
- Queue wait thấp nhưng transfer cao: cần xem payload, codec hoặc network.
- Producer bị block do buffer đầy: tăng worker có thể không giải quyết được nếu sink là bottleneck.
- Throughput thấp dù compute nhỏ: có thể do scheduler, connection pool hoặc dependency bên ngoài.

### 1.1. Định nghĩa phạm vi trước khi đo

Mỗi metric phải nói rõ:
- Điểm bắt đầu.
- Điểm kết thúc.
- Đơn vị.
- Có bao gồm queueing, retry, serialization hoặc I/O không.
- Đo trên một packet, một batch hay toàn graph.
- Đo wall-clock duration hay CPU time.

Ví dụ, “processing time = 3 ms” không đủ rõ. Cần ghi “thời gian từ lúc worker bắt đầu gọi transformation tới khi transformation trả về, không gồm queue wait và network I/O”.

## 2. Phân biệt compute, queue và transfer

### 2.1. Compute time

Compute time là thời gian component thực thi logic xử lý. Với một transformation thuần, khoảng đo thường là:

\[
T_{compute} = t_{transformEnd} - t_{transformStart}
\]

Ví dụ:
- Validate một order.
- Map schema.
- Tính aggregate.
- Parse cấu trúc đã có sẵn trong memory.
- Tính hash hoặc phân vùng key.

Nếu function thực hiện I/O hoặc chờ lock, wall time của function sẽ bao gồm cả thời gian chờ đó. Khi cần đo CPU thực sự tiêu thụ, dùng CPU profiling hoặc thread CPU time và tách blocking khỏi compute.

### 2.2. Admission wait và backpressure wait

Admission wait là thời gian producer chờ trước khi connection chấp nhận packet. Với bounded queue, thời gian này có thể tăng khi queue đầy và producer phải chờ consumer lấy bớt packet.

\[
T_{admission} = t_{accepted} - t_{publishAttempt}
\]

Khoản này thể hiện áp lực ngược từ downstream tới producer. Nó khác với queue residence: packet chưa được nhận vào queue thì chưa bắt đầu nằm trong queue.

### 2.3. Queue residence time

Queue residence là thời gian từ khi packet được nhận vào queue đến khi consumer lấy packet ra:

\[
T_{queue} = t_{dequeued} - t_{accepted}
\]

Khoảng này phản ánh packet chờ trong buffer và một phần ảnh hưởng scheduling của consumer. Nó không phải thời gian xử lý transformation.

Queue residence cao có thể xuất hiện khi:
- Arrival rate lớn hơn service rate trong một khoảng thời gian.
- Consumer có ít worker.
- Consumer bị block trên I/O.
- Một key/partition nóng.
- Queue capacity lớn cho phép backlog tích lũy.
- Scheduler không cấp worker kịp thời.

### 2.4. Transfer time

Transfer time là thời gian đưa dữ liệu qua boundary đã chọn. Tùy hệ thống, có thể đo riêng:
- Encode/serialization.
- Client-side send.
- Broker/network transit.
- Remote receive.
- Decode/deserialization.
- ACK/commit.

Một `BlockingQueue` trong cùng JVM chủ yếu chuyển tham chiếu object giữa thread. Queue residence là thời gian chờ trong buffer, không phải network transfer. Nếu serialize trước khi enqueue, serialization là chi phí compute/encoding riêng; nếu queue giữ byte array, queue vẫn chỉ giữ buffer reference.

Với remote transport, cần xác định `send()` kết thúc ở lúc ghi vào client buffer, lúc socket nhận bytes hay lúc remote ACK. Ba mốc này mang ý nghĩa khác nhau.

## 3. Mô hình latency và critical path

Với một tuyến tuần tự, nếu các khoảng được đo không chồng lấn:

\[
T_{endToEnd} =
T_{transfer} + T_{queue} + T_{compute} + T_{other}
\]

Trong đó `T_other` có thể gồm scheduling, downstream wait, retry và commit.

Không phải mọi graph đều tuần tự. Khi fan-out hai nhánh chạy đồng thời rồi join, latency của request bị chi phối bởi nhánh hoàn tất muộn hơn:

~~~mermaid
flowchart TD
    A["Input accepted"] --> B["Fan-out"]
    B --> C["Branch A: queue + compute + transfer"]
    B --> D["Branch B: queue + compute + transfer"]
    C --> E["Join waits for both"]
    D --> E
    E --> F["Output"]
~~~

Trong trường hợp hai nhánh chạy song song:

\[
T_{join} \approx \max(T_{branchA}, T_{branchB}) + T_{joinStage}
\]

Cộng toàn bộ thời gian của hai nhánh sẽ đếm trùng khoảng thời gian chúng chạy đồng thời. Vì vậy:
- Dùng tổng các stage duration để tính resource consumption.
- Dùng critical path để giải thích end-to-end latency.
- Ghi trace span theo từng branch để thấy nhánh nào kéo chậm join.

### 3.1. Đừng cộng các metric chồng lấn

Ví dụ một component giữ thread trong lúc chờ database:
- Wall time của component bao gồm database wait.
- Database span nằm bên trong wall time component.
- Nếu cộng hai số này, database wait bị tính hai lần.

Hãy biểu diễn span cha/con hoặc các khoảng thời gian không chồng lấn. Khi báo cáo breakdown, nêu rõ metric nào là inclusive duration và metric nào là exclusive duration.

## 4. Chọn clock và timestamp đúng

### 4.1. Dùng System.nanoTime cho duration trong một JVM

`System.nanoTime()` phù hợp để đo khoảng thời gian vì nó là đồng hồ monotonic, không phải thời gian lịch. Giá trị trả về không phải timestamp ngày giờ và không có ý nghĩa khi so sánh giữa hai process hoặc hai máy.

Ví dụ:

~~~java
long started = System.nanoTime();
transform(packet);
long elapsedNanos = System.nanoTime() - started;
~~~

Không dùng `System.currentTimeMillis()` để đo microsecond/millisecond duration ngắn vì độ phân giải và việc điều chỉnh đồng hồ hệ thống có thể làm phép đo kém tin cậy.

### 4.2. Không truyền nanoTime qua máy khác

`nanoTime()` chỉ dùng để trừ hai mốc trong cùng một clock domain/process. Không gửi giá trị đó qua network rồi trừ với `nanoTime()` ở máy nhận.

Với distributed tracing:
- Mỗi process đo duration của span bằng clock monotonic cục bộ.
- Trace context nối các span bằng trace/span ID.
- Timestamp lịch dùng để sắp xếp tương đối giữa máy cần đồng bộ clock và phải tính đến clock skew.
- Không suy ra network transit chính xác chỉ bằng cách trừ hai đồng hồ monotonic thuộc hai host.

### 4.3. Đặt mốc timestamp tại đúng boundary

Một packet có thể mang metadata đo:
- `createdAt`: lúc source tạo packet.
- `acceptedAt`: lúc connection chấp nhận packet.
- `dequeuedAt`: lúc consumer lấy packet.
- `computeStartedAt`: lúc transformation bắt đầu.
- `computeFinishedAt`: lúc transformation kết thúc.
- `transferStartedAt` / `transferFinishedAt`: theo boundary transport.

Không phải mọi packet production đều cần giữ tất cả timestamp. Có thể dùng sampling hoặc tracing để hạn chế overhead và kích thước metadata.

## 5. Đo compute độc lập

Mục tiêu là đo transformation mà không đưa queue, serialization hoặc connector vào vùng đo.

Quy trình:
1. Chuẩn bị input trước khi bắt đầu đo.
2. Dùng cùng schema và phân bố dữ liệu giữa các lần chạy.
3. Gọi transformation trực tiếp.
4. Tiêu thụ kết quả để tránh dead-code elimination.
5. Chạy warmup và nhiều measurement iterations.
6. Đo allocation/GC riêng nếu cần.

Ví dụ:

~~~java
long started = System.nanoTime();
OrderSummary summary = summarize(order, priceSnapshot);
long computeNanos = System.nanoTime() - started;
consume(summary);
~~~

Nếu `summarize` tự gọi database hoặc HTTP, phép đo không còn là compute-only. Hãy tải dependency trước và truyền snapshot vào transformation.

### 5.1. Wall time và CPU time

Wall time đo khoảng thời gian trôi qua. CPU time đo thời gian CPU thực sự chạy thread.

Một transformation có wall time 20 ms nhưng CPU time 2 ms có thể đang chờ lock, I/O hoặc scheduler. Với code CPU-bound, hai số thường gần nhau hơn, nhưng vẫn chịu ảnh hưởng của preemption và contention.

Dùng JFR/profiler hoặc `ThreadMXBean` khi cần phân tích CPU time. Không gọi wall time là CPU time.

### 5.2. Đo allocation cùng compute

Một function có thể nhanh nhưng tạo nhiều object. Allocation rate cao làm tăng GC pressure và có thể khiến tail latency tăng dưới tải.

Theo dõi:
- Bytes allocated per operation.
- Objects allocated per packet.
- GC frequency và pause.
- Retained object sau khi queue drain.

JMH GC profiler hoặc JFR có thể hỗ trợ. Không suy ra allocation chỉ từ elapsed time.

## 6. Đo admission wait và queue residence riêng

Một bounded connection có ít nhất hai khoảng khác nhau:
1. Producer chờ một slot trống.
2. Sau khi packet được chấp nhận, packet nằm trong queue tới khi consumer lấy ra.

Nếu chỉ timestamp trước `put()` và đo tới `take()`, kết quả có thể gộp cả hai khoảng. Khi queue đầy, `put()` block trước khi packet thực sự được enqueue; vì vậy timestamp trước `put()` không phải thời điểm accepted chính xác.

### 6.1. Các metric nên ghi

| Metric | Mốc đo | Ý nghĩa |
| --- | --- | --- |
| Admission wait | Bắt đầu publish → có slot và được nhận | Áp lực backpressure |
| Queue residence | Được nhận → consumer dequeue | Thời gian packet chờ trong queue |
| Queue depth | Snapshot theo thời gian | Số packet đang chờ |
| Queue bytes | Tổng kích thước packet đang chờ | Memory pressure |
| Producer blocked time | Tổng thời gian chờ slot | Mức độ producer bị điều tiết |
| Rejection/drop | Lúc connection từ chối/bỏ packet | Overload behavior |
| Dequeue rate | Số packet consumer lấy mỗi giây | Tốc độ rời queue |

### 6.2. Queue depth trung bình và Little's Law

Trong điều kiện ổn định, Little's Law:

\[
L = \lambda W
\]

Với queue:
- \(L\): số packet trung bình nằm trong queue.
- \(\lambda\): dequeue throughput trung bình.
- \(W\): queue residence trung bình.

Nếu queue có trung bình 400 packet và consumer lấy 2.000 packet/giây, queue residence trung bình ước tính khoảng 0,2 giây, với điều kiện đo cùng phạm vi và hệ thống ổn định.

Đây là kiểm tra chéo hữu ích. Nó không thay thế histogram vì average có thể che giấu tail.

### 6.3. Đo queue bytes, không chỉ số packet

Nếu packet có kích thước khác nhau, queue depth không phản ánh chính xác memory. Cần theo dõi cả:
- Số packet.
- Tổng byte được giữ.
- Kích thước packet trung vị và P99.
- Số packet đã dequeue nhưng còn đang xử lý.
- Số buffer đang được giữ bởi retry hoặc downstream callback.

## 7. Đo chi phí truyền dữ liệu

Transfer có thể gồm nhiều phần. Đo từng phần khi boundary cho phép:

| Khoản | Bắt đầu | Kết thúc |
| --- | --- | --- |
| Serialization | Trước encode | Sau khi có bytes |
| Client send | Trước gọi send/write | Khi API send hoàn tất theo contract |
| Network/remote processing | Theo span ở remote side hoặc ACK | Theo semantics của ACK |
| Deserialization | Trước decode | Sau khi tạo object |
| Batch assembly | Packet đầu tiên vào batch | Batch sẵn sàng gửi |
| Copy/buffer | Trước copy | Sau khi copy xong |

### 7.1. Payload size ảnh hưởng thế nào?

Payload lớn thường làm tăng:
- Thời gian serialize/deserialize.
- Bytes qua network.
- Memory copy và allocation.
- Buffer occupancy.
- Network congestion và queueing.

Đo theo nhiều kích thước payload và phân bố gần production. Chỉ đo một packet nhỏ có thể che giấu bottleneck do payload lớn.

### 7.2. Tách client send khỏi remote ACK

Một API `send()` có thể chỉ đưa bytes vào buffer của client. Nó không nhất thiết có nghĩa broker hoặc remote service đã nhận, xử lý hay commit dữ liệu.

Ghi rõ:
- `send-call duration`.
- `remote-ack latency`.
- `commit latency` nếu có.
- Retry và timeout count.

Không đặt tên metric chung là `network_latency` nếu nó thực tế chỉ đo thời gian gọi client method.

### 7.3. In-process handoff và network transfer

Trong cùng JVM, queue có thể truyền reference tới object; không có serialization/network byte transfer. Nếu runtime copy object hoặc encode thành byte buffer, đo riêng copy/encode đó.

Trong distributed graph, transfer có thể đi qua:
- Serialization.
- Socket/client buffer.
- Network.
- Broker/remote queue.
- Remote deserialization.
- ACK/commit.

Định nghĩa boundary giúp tránh cộng queue residence vào transfer hoặc tính trùng send và ACK.

## 8. Thiết kế benchmark cô lập từng chi phí

Một benchmark có ích cần cô lập một biến trong mỗi lượt đo.

| Benchmark | Có trong phạm vi | Cố ý loại khỏi phạm vi |
| --- | --- | --- |
| Compute-only | Transformation và input đã chuẩn bị | Queue, network, DB |
| Queue-only | Publish/dequeue với consumer no-op | Business computation, serialization |
| Transfer-only | Codec và transport boundary | Logic nghiệp vụ không liên quan |
| Component | Adapter + operator + port handoff | Các stage ngoài component |
| Pipeline | Nhiều stage, queue và scheduler | Dependency production nếu chưa cấu hình |
| End-to-end | Source tới sink theo runtime thật | Không loại chi phí nếu mục tiêu là SLO tổng |

### 8.1. Compute-only

Dùng JMH với input được chuẩn bị trong `@Setup`, output được tiêu thụ và nhiều fork JVM. Tăng dần kích thước input để xem chi phí theo payload/record count.

### 8.2. Queue-only

Dùng producer và consumer với transformation no-op:
- Thử nhiều queue capacity.
- Thử một producer/một consumer và nhiều producer/consumer.
- Đo admission wait và queue residence.
- Đo queue depth và dequeue rate.
- Thử consumer chậm có chủ ý.

Không dùng `Thread.sleep()` trong hot path để giả lập mọi dạng tải nếu mục tiêu là đo chính xác; sleep có scheduler granularity và overhead riêng. Có thể dùng workload có kiểm soát hoặc delay ở sink như một kịch bản stress riêng.

### 8.3. Transfer-only

Dùng payload cố định và codec/transport thực tế trong phạm vi cần đo:
- Encode/decode local.
- Loopback network.
- Broker round trip.
- Remote service ACK.

Giữ payload size và compression setting cố định khi so sánh A/B. Nếu thay codec đồng thời với batch size và connection pool, sẽ khó biết yếu tố nào tạo thay đổi.

### 8.4. End-to-end

Chạy graph với workload đại diện và đối chiếu:
- End-to-end latency.
- Tổng compute duration theo stage.
- Admission wait và queue residence theo connection.
- Transfer spans.
- Throughput, errors và resource usage.

Không kỳ vọng tổng các stage duration luôn bằng end-to-end latency; các branch có thể chạy song song và span có thể lồng nhau.

## 9. Kiểm soát biến số và xây ma trận thí nghiệm

Khi so sánh cấu hình, giữ các yếu tố không liên quan ổn định:
- Cùng build/commit và JDK.
- Cùng máy, CPU quota và memory limit.
- Cùng payload distribution và key skew.
- Cùng arrival rate/load model.
- Cùng số worker và connection pool, trừ khi đó là biến đang thử.
- Cùng warmup, measurement và drain duration.

Ví dụ ma trận:

| Lần chạy | Thay đổi chính | Câu hỏi |
| --- | --- | --- |
| A | Queue capacity 64 | Baseline |
| B | Queue capacity 256 | Queue residence có giảm hay chỉ backlog tăng? |
| C | Consumer worker 2 → 4 | Dequeue rate có tăng? |
| D | Payload 1 KB → 32 KB | Transfer/serialization tăng bao nhiêu? |
| E | Transform no-op | Phần chi phí ngoài compute là bao nhiêu? |
| F | Transform CPU-heavy | Compute trở thành bottleneck ở tải nào? |
| G | Sink chậm | Admission wait và queue residence thay đổi ra sao? |

Chỉ thay một yếu tố chính trong mỗi cặp A/B. Sau đó có thể thử kết hợp những thay đổi có ý nghĩa để kiểm tra tương tác.

### 9.1. Không suy ra chi phí bằng phép trừ thiếu kiểm soát

Ví dụ lấy end-to-end latency trừ compute benchmark để gọi phần còn lại là queue cost là không chính xác nếu:
- Compute benchmark dùng input khác.
- Pipeline có concurrency và branch.
- Cache/GC contention thay đổi.
- Queue wait và transfer chồng lấn.
- Có retry hoặc downstream I/O.

Hãy đo trực tiếp các span khi có thể; dùng phép trừ chỉ như ước lượng có giả định rõ.

## 10. Histogram, percentiles và sampling

Average duration không đủ để đánh giá queue và transfer. Ghi histogram cho:
- Compute duration.
- Admission wait.
- Queue residence.
- Serialization duration.
- Send/ACK duration.
- End-to-end latency.

Báo P50/P90/P95/P99 và max khi phù hợp. Queue có thể có median thấp nhưng P99 rất cao khi burst hoặc hot key xuất hiện.

### 10.1. Sampling

Ghi mọi packet có thể tạo overhead và dữ liệu quan sát lớn. Có thể:
- Ghi histogram aggregation cho toàn bộ operation.
- Sample trace cho một tỷ lệ packet.
- Luôn trace lỗi hoặc latency vượt ngưỡng.
- Dùng sampling nhất quán theo trace ID để các span cùng request được giữ cùng nhau.

Không dùng random sampling độc lập ở từng stage nếu cần dựng lại critical path của một request.

### 10.2. Cardinality của metric

Không dùng `orderId`, `eventId` hoặc packet ID làm metric label. Những label có giá trị gần như duy nhất làm số time series tăng rất nhanh.

Dùng metric theo component, port, queue, dependency và outcome có tập giá trị hữu hạn. Dùng trace/log để tìm một packet cụ thể.

## 11. Java 17: đo admission wait và queue residence

Ví dụ dưới đây tạo một bounded connection. Semaphore cấp trước một slot cho producer, nên `queue.add()` chỉ chạy khi đã có capacity. Timestamp được ghi ngay trước khi packet được thêm vào queue; consumer đo queue residence khi lấy packet ra.

Connection ghi riêng:
- Tổng thời gian producer chờ slot (admission wait).
- Tổng thời gian packet nằm trong queue (queue residence).
- Số packet đã publish/dequeue.
- Queue depth tại thời điểm snapshot.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public final class MeasuredConnection<T> {
    private record Envelope<T>(T value, long enqueuedAtNanos) {}

    public record Snapshot(
        long published,
        long consumed,
        long admissionWaitTotalNanos,
        long queueResidenceTotalNanos,
        long maxQueueResidenceNanos,
        int queueDepth
    ) {}

    private final ArrayBlockingQueue<Envelope<T>> queue;
    private final Semaphore availableSlots;

    private final LongAdder published = new LongAdder();
    private final LongAdder consumed = new LongAdder();
    private final LongAdder admissionWaitTotal = new LongAdder();
    private final LongAdder queueResidenceTotal = new LongAdder();
    private final LongAccumulator maxQueueResidence =
        new LongAccumulator(Long::max, 0);

    public MeasuredConnection(int capacity) {
        if (capacity < 1) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        this.queue = new ArrayBlockingQueue<>(capacity);
        this.availableSlots = new Semaphore(capacity);
    }

    public void publish(T value) throws InterruptedException {
        long waitStarted = System.nanoTime();
        availableSlots.acquire();
        long admissionWait = System.nanoTime() - waitStarted;

        boolean inserted = false;
        try {
            long acceptedAt = System.nanoTime();

            // The semaphore reserves one queue slot before this add.
            // All queue access must go through this class.
            queue.add(new Envelope<>(value, acceptedAt));
            inserted = true;

            published.increment();
            admissionWaitTotal.add(admissionWait);
        } finally {
            if (!inserted) {
                availableSlots.release();
            }
        }
    }

    public T receive() throws InterruptedException {
        Envelope<T> envelope = queue.take();
        long dequeuedAt = System.nanoTime();

        availableSlots.release();

        long residence = dequeuedAt - envelope.enqueuedAtNanos();
        queueResidenceTotal.add(residence);
        maxQueueResidence.accumulate(residence);
        consumed.increment();

        return envelope.value();
    }

    public Snapshot snapshot() {
        return new Snapshot(
            published.sum(),
            consumed.sum(),
            admissionWaitTotal.sum(),
            queueResidenceTotal.sum(),
            maxQueueResidence.get(),
            queue.size()
        );
    }

    public static void main(String[] args) throws Exception {
        MeasuredConnection<Integer> connection =
            new MeasuredConnection<>(8);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 0; i < 100; i++) {
                    connection.publish(i);
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                for (int i = 0; i < 100; i++) {
                    connection.receive();
                    // Simulate work outside the queue measurement.
                    TimeUnit.MILLISECONDS.sleep(2);
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();

        System.out.println(connection.snapshot());
    }
}
~~~

### 11.1. Vì sao cần Semaphore trước queue.add?

Nếu chỉ ghi timestamp trước `queue.put()`, khi queue đầy producer có thể block trước khi packet được nhận. Thời gian từ timestamp đó tới `take()` sẽ trộn admission wait với queue residence.

Trong ví dụ, producer phải lấy permit trước. Permit đại diện cho một slot trống; sau khi lấy được permit, producer thêm packet vào queue. Consumer trả permit ngay khi dequeue. Nhờ đó:
- Thời gian chờ `availableSlots.acquire()` là admission/backpressure wait.
- Thời gian từ `acceptedAt` đến `dequeuedAt` là queue residence.

Invariant này chỉ đúng khi mọi producer/consumer đều truy cập queue qua `MeasuredConnection`; không expose queue để code bên ngoài gọi `put`, `take` hoặc `add`.

### 11.2. Giới hạn của số đo trong ví dụ

- `LongAdder` và `LongAccumulator` cung cấp tổng và max, chưa cung cấp P95/P99. Production nên dùng histogram như Micrometer Timer hoặc HDR Histogram.
- `queue.size()` là snapshot tức thời; nó không thay thế histogram queue depth theo thời gian.
- Semaphore và wrapper thêm overhead. Cần đo overhead instrumentation bằng cách so sánh với queue không instrument hoặc sampling.
- Queue residence kết thúc ở lúc dequeue; thời gian xử lý sau dequeue thuộc compute/downstream wait.
- `main` dùng sleep chỉ để tạo consumer chậm cho minh họa, không phải benchmark chính thức.
- Ví dụ là một queue trong một JVM, không đo serialization hoặc network transfer.

## 12. JMH: đo riêng chi phí tính toán

JMH phù hợp với compute-only benchmark vì có warmup, measurement, fork và cách tiêu thụ kết quả. Input được tạo ngoài vùng đo để benchmark tập trung vào transformation.

~~~java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Measurement;

@State(Scope.Thread)
@BenchmarkMode({Mode.AverageTime, Mode.SampleTime})
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ComputeOnlyBenchmark {
    @Param({"128", "4096"})
    public int itemCount;

    private long[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new long[itemCount];

        for (int i = 0; i < itemCount; i++) {
            values[i] = (i * 31L) ^ (i % 17);
        }
    }

    @Benchmark
    public long calculateChecksum() {
        long result = 0;

        for (long value : values) {
            result = Long.rotateLeft(result, 1) ^ (value * 31L);
        }

        return result;
    }
}
~~~

JMH đo thời gian của `calculateChecksum()` với mảng đã chuẩn bị. Nó không đo queue, serialization, network hay scheduler. `Mode.SampleTime` cho phép xem phân bố sample latency của operation; vẫn cần nhiều fork và đọc kết quả trong bối cảnh môi trường benchmark.

### 12.1. Giữ đúng phạm vi compute-only

Không thêm vào benchmark:
- `queue.put()` hoặc `queue.take()`.
- `Thread.sleep()`.
- HTTP/database call.
- Serialization nếu mục tiêu là chỉ đo transformation.
- Fixture construction nếu mục tiêu không bao gồm allocation đó.

Nếu muốn đo serialization, tạo một benchmark riêng cho codec. Nếu muốn đo queue, dùng producer/consumer benchmark riêng. Sau đó đo lại pipeline tích hợp để kiểm tra tương tác giữa các phần.

## 13. Đo transfer và serialization

Ví dụ instrumentation cho codec:

~~~java
long encodeStarted = System.nanoTime();
byte[] bytes = codec.encode(packet);
long encodeNanos = System.nanoTime() - encodeStarted;

long sendStarted = System.nanoTime();
transport.send(bytes);
long sendCallNanos = System.nanoTime() - sendStarted;

long decodeStarted = System.nanoTime();
Packet decoded = codec.decode(receivedBytes);
long decodeNanos = System.nanoTime() - decodeStarted;
~~~

Tên metric nên phản ánh đúng contract:
- `encode_duration`.
- `transport_send_call_duration`.
- `remote_ack_duration`.
- `decode_duration`.
- `payload_bytes`.

Nếu `transport.send()` chỉ enqueue vào client buffer, không gọi số đo đó là remote delivery latency. Nếu cần xác nhận remote nhận dữ liệu, đo ACK hoặc span tương ứng ở phía nhận.

### 13.1. Đo network round trip

Một round trip có thể gồm client send, remote queue, remote compute, response và client receive. Nó không phải network transit thuần.

Dùng distributed tracing để tách span client, broker, remote service và response. Đồng bộ clock giúp đọc timeline giữa host; duration của từng span vẫn nên được tính bằng monotonic clock tại host đó.

## 14. Đọc kết quả và tìm bottleneck

| Quan sát | Diễn giải có thể | Bước kiểm tra |
| --- | --- | --- |
| Compute cao, queue thấp | Transformation/CPU là bottleneck | JMH, JFR, allocation profile |
| Admission wait cao, queue residence cao | Consumer không giải phóng capacity đủ nhanh | Dequeue rate, consumer worker, sink wait |
| Admission wait cao, queue residence thấp | Burst ngắn hoặc producer tranh slot; consumer lấy nhanh nhưng capacity bị chạm ngưỡng | Arrival burst, queue capacity, producer concurrency |
| Queue residence cao, compute thấp | Packet chờ worker/scheduler hoặc consumer bị nghẽn trước khi transform | Active threads, executor queue, blocked time |
| Transfer cao, compute thấp | Codec, payload hoặc network là bottleneck | Encode/decode, bytes, send/ACK spans |
| Queue thấp nhưng end-to-end cao | Chậm ở compute, transfer, downstream hoặc retry | Trace critical path |
| P99 cao, P50 thấp | Burst, key skew, GC, lock hoặc downstream tail | Histogram theo stage và partition |
| CPU thấp, admission wait cao | Consumer có thể đang chờ I/O hoặc pool | Connection pending, blocked thread, downstream latency |
| Queue bytes tăng nhưng packet count ổn | Payload size tăng hoặc packet lớn bị giữ lâu | Size distribution và retained bytes |

Không kết luận nguyên nhân chỉ từ một metric. Hãy đối chiếu queue depth, throughput, latency histogram, resource usage và trace cùng thời điểm.

### 14.1. Một queue đầy không luôn có nghĩa cần tăng capacity

Tăng capacity có thể:
- Hấp thụ burst ngắn.
- Giảm producer blocking trong một khoảng ngắn.
- Tăng memory và queue residence.
- Làm overload downstream bị che giấu lâu hơn.

Nếu completed rate thấp hơn offered rate lâu dài, tăng buffer chỉ trì hoãn thời điểm quá tải. Cần cải thiện consumer capacity, giảm fan-out, throttle source hoặc điều chỉnh admission policy.

### 14.2. Tối ưu theo critical path

Với graph song song, tìm nhánh quyết định thời gian join. Một branch có compute nhanh nhưng queue residence dài vẫn có thể là critical branch. Không tối ưu nhánh đã hoàn thành sớm nếu nhánh khác mới là phần kéo latency.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi toàn bộ source-to-sink duration là compute | Chẩn đoán sai CPU cost | Đo span transformation riêng |
| Timestamp trước `put()` rồi gọi đó là queue residence | Gộp admission wait vào queue wait | Ghi accepted time sau khi có slot |
| Gọi `send()` duration là network latency | Không phản ánh remote receive/ACK | Định nghĩa send completion và đo ACK riêng |
| Dùng `currentTimeMillis()` cho duration ngắn | Độ phân giải và clock adjustment gây nhiễu | Dùng `nanoTime()` trong một process |
| Trừ nanoTime giữa hai host | Hai clock domain không tương thích | Đo span cục bộ và dùng distributed tracing |
| Chỉ báo average | Che giấu tail latency | Dùng histogram và P95/P99 |
| Queue depth chỉ đếm packet | Không thấy memory do payload lớn | Đo queue bytes và size distribution |
| Cộng duration của hai branch song song | Đếm trùng thời gian | Phân tích critical path bằng trace |
| Đo compute với fixture được tạo trong benchmark | Đo thêm setup/allocation ngoài ý muốn | Chuẩn bị input trong setup |
| Instrument mọi packet mà không đo overhead | Metric làm thay đổi workload | Sampling và overhead comparison |
| Tăng buffer để xử lý backlog vô hạn | Memory và latency tiếp tục tăng | Cân bằng arrival/completion, admission control |
| Dùng queue no-op rồi suy ra end-to-end | Bỏ qua serialization, I/O và sink | Chạy pipeline benchmark riêng |

## 16. Checklist cho một phép đo có thể tin cậy

**Định nghĩa và ranh giới**
1. Compute start/end có rõ không?
2. Admission wait có tách khỏi queue residence không?
3. Queue accepted timestamp có được ghi sau khi capacity được cấp không?
4. Transfer có nêu rõ encode, send, ACK và decode không?
5. Có phân biệt wall time và CPU time không?
6. Có xác định inclusive/exclusive spans và critical path không?

**Thiết kế benchmark**
7. Compute-only có loại queue/I/O khỏi vùng đo không?
8. Queue-only có consumer no-op và đo admission/residence riêng không?
9. Transfer-only có payload size cố định và boundary rõ không?
10. End-to-end workload có đại diện cho production không?
11. Có warmup, measurement, fork và cấu hình môi trường?
12. Có đo overhead do instrumentation?

**Số liệu**
13. Có throughput và offered rate?
14. Có P50/P95/P99 cho từng loại duration?
15. Có queue depth, queue bytes và producer blocked time?
16. Có payload bytes, encode/decode và ACK?
17. Có CPU, allocation, GC, thread và connection metrics?
18. Có trace để xác định critical path của graph song song?

## 17. Bài tập tự luyện

**Bài 1 — Phân biệt queue wait.**

Producer gọi `put()` lúc 10 ms, queue đầy nên phải chờ tới 30 ms mới enqueue; consumer dequeue lúc 45 ms. Admission wait và queue residence xấp xỉ bao nhiêu?

*Gợi ý:* Admission wait khoảng 20 ms; queue residence khoảng 15 ms. Timestamp trước `put()` tới `take()` sẽ gộp thành khoảng 35 ms.

**Bài 2 — Compute-only.**

Một transformation gọi HTTP để lấy giá rồi tính tổng. Muốn đo riêng phần tính tổng cần thay đổi gì?

*Gợi ý:* Tải giá trước benchmark và truyền snapshot vào function tính tổng; đo HTTP riêng.

**Bài 3 — Transfer boundary.**

`send()` trả về sau khi bytes được ghi vào client buffer. Có thể gọi duration đó là remote delivery latency không?

*Gợi ý:* Không. Đo ACK hoặc remote receive span theo semantics của transport.

**Bài 4 — Queue capacity.**

Queue depth tăng liên tục, completed throughput thấp hơn offered rate. Tăng queue capacity có giải quyết được vấn đề lâu dài không?

*Gợi ý:* Không. Nó chỉ trì hoãn overload; cần cân bằng tốc độ source và consumer hoặc tăng capacity xử lý thực tế.

**Bài 5 — Parallel branches.**

Branch A mất 20 ms, branch B mất 80 ms rồi join. Latency của join gần với tổng 100 ms hay nhánh chậm nhất?

*Gợi ý:* Gần 80 ms cộng chi phí join và các phần chung, nếu hai branch thực sự chạy song song.

**Bài 6 — Clock.**

Có thể lấy `nanoTime()` ở source host trừ `nanoTime()` ở sink host để tính network latency không?

*Gợi ý:* Không. Mỗi host có monotonic clock domain riêng; dùng distributed tracing và đo duration tại từng host.

**Bài 7 — Percentile.**

Compute P50 thấp nhưng P99 queue residence rất cao. Cần điều tra đâu trước?

*Gợi ý:* Arrival burst, consumer scheduling, worker capacity, downstream blocking và key skew.

**Bài 8 — Instrumentation overhead.**

Sau khi thêm timestamp cho mọi packet, throughput giảm 10%. Kết quả cũ và mới có thể so sánh trực tiếp không?

*Gợi ý:* Không. Đo overhead instrumentation, dùng sampling hoặc histogram aggregation và ghi rõ cấu hình quan sát.

## Kết luận

Muốn biết pipeline dataflow chậm ở đâu, hãy đo riêng compute, admission/backpressure wait, queue residence và transfer. Ghi timestamp tại đúng boundary; dùng `System.nanoTime()` cho duration trong cùng process; xác định rõ `send()` kết thúc ở local buffer, remote receive hay ACK.

Compute-only benchmark giúp đo transformation, queue-only benchmark giúp đo admission và residence, transfer-only benchmark giúp đo codec/transport; end-to-end test xác nhận cách các chi phí tương tác trong graph thật. Với fan-out và join, dùng critical path thay vì cộng duration của các nhánh chạy song song. Kết hợp histogram, queue depth/bytes, throughput, resource metrics và trace để tối ưu đúng bottleneck mà không nhầm chi phí của một tầng với tầng khác.
