# Backpressure từ consumer đến producer trong pipeline

Trong pipeline nhiều tầng, tốc độ của toàn hệ thống bị giới hạn bởi stage có năng lực xử lý thấp nhất. Nếu consumer cuối chậm nhưng producer đầu vẫn tiếp tục phát dữ liệu, các queue ở giữa sẽ tích lũy task, payload và buffer. Backpressure giải quyết tình trạng này bằng cách để phía tiêu thụ báo ngược capacity hoặc demand cho phía tạo dữ liệu, sau đó truyền tín hiệu qua từng stage cho tới nguồn có thể giảm tốc.

Một queue bounded chỉ giới hạn lượng công việc được giữ tại một điểm. Để bảo vệ toàn pipeline, mỗi stage phải biết khi nào nên nhận thêm, khi nào phải pause, và ai chịu trách nhiệm resume. Tín hiệu cần đi xuyên qua các ranh giới đồng bộ, bất đồng bộ, network và broker; nếu một tầng vẫn đọc hết dữ liệu rồi đẩy vào queue không giới hạn, áp lực chưa tới được producer thật sự.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm ở đây là điều phối demand/capacity từ consumer về producer để giới hạn tài nguyên đang được giữ trên toàn pipeline.

## 1. Backpressure là tín hiệu đi ngược chiều dữ liệu

Một pipeline điển hình:

~~~text
Source -> Parse -> Enrich -> Persist -> Consumer
   ^        ^        ^         ^          |
   |        |        |         |          |
   +--------+--------+---------+----------+
              demand / capacity
~~~

Dữ liệu đi xuôi từ source tới consumer. Tín hiệu backpressure đi ngược: consumer cho biết còn bao nhiêu việc có thể nhận; stage trước chỉ phát lượng tương ứng. Mỗi stage phải chuyển tiếp giới hạn đó về upstream và không tự tích lũy một backlog vô hạn.

Ví dụ: consumer ghi database chỉ xử lý được 400 record/giây, trong khi parser tạo 1.000 record/giây. Nếu không có backpressure, queue giữa parser và database tăng 600 record/giây. Khi backlog đạt giới hạn, áp lực phải làm parser giảm demand; parser giảm đọc source; source tạm dừng hoặc giảm tốc.

Backpressure không làm consumer nhanh hơn. Nó giữ lượng công việc đang chờ trong giới hạn và điều chỉnh tốc độ producer theo capacity thực tế của downstream.

## 2. Phân biệt backpressure, rate limit và concurrency limit

Các cơ chế này liên quan nhưng giải quyết những câu hỏi khác nhau:

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| Backpressure | Downstream hiện có thể nhận thêm bao nhiêu? | Consumer yêu cầu thêm 20 item |
| Rate limit | Trong một khoảng thời gian được phép phát bao nhiêu? | Tối đa 500 request/giây |
| Concurrency limit | Cùng lúc được chạy bao nhiêu operation? | Tối đa 40 query đang chạy |
| Queue bound | Được phép giữ tối đa bao nhiêu việc đang chờ? | Tối đa 200 task hoặc 64 MiB |
| Load shedding | Khi không còn capacity thì bỏ/từ chối việc nào? | Trả 503 hoặc drop telemetry |

Rate limit có thể bảo vệ một service khỏi tốc độ request quá cao, nhưng không tự biết consumer hiện tại đang nghẽn hay rảnh. Concurrency limit giới hạn số operation đang chạy, nhưng nếu producer vẫn submit vào queue vô hạn thì memory vẫn tăng. Backpressure kết nối capacity của consumer với tốc độ phát dữ liệu; nó thường cần queue bound, rate/concurrency limit và policy khi hết capacity.

## 3. Capacity phải được truyền qua từng stage

Giả sử pipeline có ba stage:

~~~text
Source -> Decode -> Transform -> Store
           800/s      600/s     300/s
~~~

Store chỉ xử lý được 300 item/giây. Nếu Decode tiếp tục phát 800 item/giây, queue trước Store tăng 500 item/giây. Transform cũng có thể tiếp tục đọc từ Decode và đẩy backlog sang queue tiếp theo.

Một pipeline có backpressure nên hoạt động như sau:

1. Store báo capacity thấp hoặc ngừng cấp demand.
2. Transform ngừng yêu cầu input mới khi output buffer gần đầy.
3. Decode ngừng yêu cầu chunk mới khi Transform không còn slot.
4. Source pause đọc hoặc giảm tốc phát dữ liệu.
5. Khi Store drain queue, demand được cấp lại theo từng stage.

Năng lực hiệu dụng của pipeline không vượt quá bottleneck. Backpressure giữ các stage trước không tạo dữ liệu vượt quá khả năng tiếp nhận của stage chậm nhất.

## 4. Pull model: consumer chủ động lấy việc

Pull model để consumer gọi lấy item tiếp theo khi sẵn sàng. Vì consumer chỉ gọi lần tiếp theo sau khi xử lý xong item hiện tại, tốc độ producer tự nhiên bị ràng buộc bởi tốc độ tiêu thụ.

~~~java
while (!Thread.currentThread().isInterrupted()) {
    Item item = source.next();
    if (item == null) {
        break;
    }

    process(item);
}
~~~

Đây là mô hình đơn giản cho pipeline đồng bộ. Nếu process mất 20 ms, vòng lặp không yêu cầu item mới cho tới khi bước xử lý kết thúc. Không cần queue giữa các bước nếu việc xử lý tuần tự đáp ứng throughput.

Pull không tự giải quyết mọi vấn đề. Nếu source.next() materialize một payload lớn trước khi trả về, memory vẫn có thể tăng. Nếu process khởi chạy async task rồi return ngay, vòng lặp lại có thể kéo dữ liệu nhanh hơn consumer thật. Khi chuyển sang async, phải giữ lại demand cho tới lúc công việc được xử lý xong.

## 5. Demand-based flow control với Reactive Streams

Reactive Streams biểu diễn demand bằng số lượng item mà subscriber sẵn sàng nhận. Subscriber gọi Subscription.request(n) để yêu cầu publisher phát tối đa n item bổ sung. Subscriber gọi cancel() khi không còn muốn nhận dữ liệu.

Với Java, API java.util.concurrent.Flow cung cấp các interface Publisher, Subscriber và Subscription. Quy tắc quan trọng:

- Subscriber nhận Subscription trong onSubscribe.
- Subscriber chỉ yêu cầu số item mà downstream có capacity xử lý.
- Publisher không được phát nhiều item hơn demand còn lại.
- Subscriber yêu cầu thêm sau khi đã xử lý và giải phóng tài nguyên của item trước.
- Khi lỗi hoặc không còn nhu cầu, subscriber cancel và cleanup item đang sở hữu.

Demand giới hạn số item publisher được giao cho subscriber, nhưng không tự chứng minh mọi adapter/source bên trong publisher đều không prefetch hoặc buffer. Khi ghép nhiều publisher/processor, cần kiểm tra prefetch và queue nội bộ của từng stage; demand phải được truyền tiếp upstream và mọi buffer nội bộ vẫn phải bounded.

### 5.1. Consumer xử lý tuần tự từng item

~~~java
final class OneAtATimeSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            process(item);
            // Chỉ yêu cầu item tiếp theo sau khi xử lý xong.
            subscription.request(1);
        } catch (Exception failure) {
            subscription.cancel();
            reportFailure(failure);
        }
    }

    @Override
    public void onError(Throwable failure) {
        reportFailure(failure);
    }

    @Override
    public void onComplete() {
        finishPipeline();
    }
}
~~~

Đây là ví dụ minh họa subscriber xử lý inline. Trong triển khai thực tế, cần bảo đảm xử lý callback đúng contract của publisher và không để exception thoát khỏi onNext. Nếu process blocking lâu, nó có thể block thread phát tín hiệu; hãy dùng worker riêng có giới hạn và chỉ gọi request(1) sau khi worker hoàn tất.

Một publisher có thể phát onNext đồng bộ ngay trong lời gọi request. Vì vậy, gọi request(1) trực tiếp ở cuối onNext có thể tạo callback lồng nhau với publisher đồng bộ. Nếu publisher có hành vi này, dùng serial/trampoline scheduler hoặc operator đã xử lý reentrancy để tránh đệ quy sâu; không giả định mọi publisher đều dispatch bất đồng bộ.

### 5.2. Offload sang bounded worker pool

Khi xử lý async, có thể cấp một cửa sổ demand bằng tổng số slot đang chạy và slot queue được dành riêng cho stage:

~~~java
interface OwnedItem extends AutoCloseable {
    @Override
    void close(); // Không ném checked exception.
}

final class BoundedSubscriber implements Flow.Subscriber<OwnedItem> {
    private final Executor workers;
    private final int window;
    private final AtomicInteger inFlight = new AtomicInteger();
    private final AtomicBoolean upstreamDone = new AtomicBoolean();
    private final AtomicBoolean finished = new AtomicBoolean();
    private volatile Flow.Subscription subscription;

    BoundedSubscriber(Executor workers, int window) {
        if (window <= 0) {
            throw new IllegalArgumentException("window must be positive");
        }
        this.workers = workers;
        this.window = window;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(window);
    }

    @Override
    public void onNext(OwnedItem item) {
        Flow.Subscription current = subscription;
        inFlight.incrementAndGet();
        try {
            workers.execute(() -> {
                boolean succeeded = false;
                try (item) {
                    process(item);
                    succeeded = true;
                } catch (Exception failure) {
                    upstreamDone.set(true);
                    current.cancel();
                    reportFailure(failure);
                } finally {
                    inFlight.decrementAndGet();
                    if (succeeded && !upstreamDone.get()) {
                        // Trả một demand sau khi item đã xử lý và close.
                        current.request(1);
                    }
                    finishIfDrained();
                }
            });
        } catch (RejectedExecutionException rejected) {
            try {
                item.close();
            } finally {
                upstreamDone.set(true);
                current.cancel();
                reportFailure(rejected);
                inFlight.decrementAndGet();
                finishIfDrained();
            }
        }
    }

    @Override
    public void onError(Throwable failure) {
        upstreamDone.set(true);
        reportFailure(failure);
        finishIfDrained();
    }

    @Override
    public void onComplete() {
        upstreamDone.set(true);
        finishIfDrained();
    }

    private void finishIfDrained() {
        if (upstreamDone.get() && inFlight.get() == 0
                && finished.compareAndSet(false, true)) {
            finishPipeline();
        }
    }
}
~~~

Ví dụ cần các import AtomicInteger và AtomicBoolean; process, reportFailure và finishPipeline là logic ứng dụng. OwnedItem triển khai AutoCloseable với close không ném checked exception. workers phải là executor có worker count và queue capacity hữu hạn. Chọn window không lớn hơn tổng slot thực sự dành riêng cho stage; nếu executor được chia sẻ với workload khác, cần admission/permit riêng để bảo đảm capacity.

inFlight đếm cả item đang chạy lẫn item đã được nhận vào executor queue. Publisher có thể gọi onComplete ngay sau khi phát hết demand, trước khi worker hoàn tất; finishIfDrained chỉ kết thúc stage khi upstream terminal và mọi item đã được xử lý/cleanup. Nếu executor reject, subscriber close item vừa nhận, cancel subscription và giảm inFlight. Khi task được nhận, worker sở hữu item và đóng nó trong try-with-resources. Demand chỉ được cấp lại sau khi xử lý và cleanup thành công; khi lỗi, stage ngừng cấp demand mới.

Flow tuần tự hóa các tín hiệu gọi vào cùng Subscriber, nhưng worker chạy song song có thể hoàn tất item sai thứ tự. Nếu thứ tự là yêu cầu nghiệp vụ, dùng executor tuần tự, lane có thứ tự theo key hoặc reorder buffer có giới hạn item/byte và deadline. Reorder buffer không giới hạn sẽ tạo lại backlog dù demand upstream đã được kiểm soát.

Window giới hạn số item in-flight, không giới hạn tổng bytes. Nếu item có kích thước biến động, phải reserve byte budget trước khi materialize hoặc nhận payload, và release budget cùng lúc item được close.

## 6. Demand không đồng nghĩa với byte capacity

request(100) chỉ nói subscriber có thể nhận 100 item. Nếu mỗi item có thể là 1 KiB hoặc 50 MiB, cùng một demand có thể tương ứng memory footprint rất khác nhau.

Với payload lớn, cần kết hợp:

- Item demand: số item tối đa đang được gửi tới stage.
- Byte credit: số byte retained mà stage còn có thể giữ.
- Concurrency credit: số operation đang chạy.
- Queue capacity: số item chờ worker.

Ví dụ stage còn 10 item slot nhưng chỉ còn 8 MiB byte budget. Nếu item tiếp theo có kích thước 16 MiB, không được nhận chỉ vì còn item slot. Có thể từ chối, stream theo chunk, ghi tạm xuống disk hoặc yêu cầu producer phát representation nhỏ hơn.

Với streaming, reserve byte credit theo từng chunk trước khi đọc chunk vào memory. Consumer release credit khi chunk không còn được giữ bởi worker, callback hoặc downstream stage.

## 7. Backpressure qua nhiều queue bất đồng bộ

Trong pipeline async, mỗi queue là một ranh giới buffering. Cần xác định:

1. Ai sở hữu item sau khi enqueue thành công?
2. Queue có capacity theo item và byte không?
3. Khi queue gần đầy, stage trước ngừng yêu cầu input như thế nào?
4. Khi consumer xử lý xong, tín hiệu capacity được gửi ngược ra sao?
5. Khi task bị reject/cancel, ai cleanup payload và trả credit?

Một thiết kế có thể dùng high/low watermark:

- Khi queued items hoặc queued bytes đạt high watermark, stage ngừng nhận demand từ upstream.
- Khi queue giảm xuống low watermark, stage yêu cầu thêm item.
- Hysteresis giữa hai ngưỡng tránh pause/resume liên tục quanh một điểm.

Không chỉ pause khi queue đã đầy. Tín hiệu cần được phát đủ sớm để những item đang trên đường tới không vượt capacity còn lại. Nếu có network hoặc async callback delay, hãy dành headroom cho số item đang in-flight trên đường truyền.

## 8. Pause và resume ở nguồn dữ liệu

Backpressure hiệu quả nhất khi có thể dừng hoặc giảm tốc tại source, trước khi payload lớn được materialize.

### 8.1. Message broker

Consumer broker thường có cơ chế prefetch, poll batch, pause/resume hoặc demand theo partition. Cần giới hạn:

- Số message được fetch nhưng chưa xử lý.
- Tổng bytes của message in-flight.
- Số message đang được xử lý đồng thời.
- Số message đã xử lý nhưng chưa ack/commit.
- Retry và dead-letter backlog.

Với Kafka, có thể pause partition khi downstream gần hết capacity và resume khi backlog giảm. Consumer vẫn cần tiếp tục poll theo yêu cầu của client để duy trì group membership và xử lý rebalance; pause không có nghĩa bỏ hẳn vòng poll. Offset chỉ commit theo semantics đảm bảo message đã xử lý tới mức yêu cầu.

Với broker có prefetch, đặt prefetch phù hợp với số worker và byte budget. Prefetch quá cao có thể khiến nhiều message nằm trong client buffer và không còn khả năng phân phối công bằng giữa consumer.

### 8.2. Network source

Server có thể giảm đọc socket, pause channel read hoặc giới hạn số request body đang được consume. Nếu ứng dụng đã đọc hết body vào heap rồi mới enqueue, pause socket ở thời điểm đó đã quá muộn để bảo vệ memory.

Đối với HTTP, có thể dùng request concurrency limit, giới hạn body size, streaming body consumer và phản hồi 429/503 khi không còn capacity. TCP receive window hỗ trợ flow control ở tầng transport, nhưng không biết ứng dụng đã xử lý business message hay chưa.

### 8.3. File và stream source

File reader có thể dừng đọc chunk tiếp theo cho tới khi downstream release buffer. Với stream API, chỉ request chunk tiếp theo sau khi chunk hiện tại đã được xử lý hoặc có byte credit.

Không đọc toàn bộ file vào danh sách object rồi mới đưa vào queue bounded; lúc đó memory đã tăng trước khi queue kiểm soát được producer.

## 9. Backpressure khi một stage tạo nhiều output hơn input

Một stage có thể khuếch đại dữ liệu:

- Một record được tách thành hàng trăm event.
- Một compressed chunk được giải nén thành nhiều MiB.
- Một request fan-out thành nhiều lời gọi service.
- Một batch được transform thành nhiều task nhỏ.

Nếu stage chỉ request một input nhưng tạo ra 100 output, demand theo input không phản ánh capacity output. Stage phải reserve output slots/bytes trước khi mở rộng hoặc phát output theo chunk có giới hạn.

~~~text
1 compressed input
       |
       v
Decompress
       |
       +----> chunk 1
       +----> chunk 2
       +----> ...
       +----> chunk N
                    |
                    v
             bounded output queue
~~~

Giới hạn decompressed size, expansion ratio và số chunk đang chờ. Nếu output queue đầy, decompressor phải pause nếu API hỗ trợ, hoặc chỉ giải nén một chunk sau khi có byte credit. Không cấp phát toàn bộ output trước khi kiểm tra budget.

## 10. Fan-out: nhiều consumer với tốc độ khác nhau

Khi một producer phát dữ liệu tới nhiều nhánh, một nhánh chậm có thể làm toàn bộ pipeline bị chặn. Có ba chiến lược chính:

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Min-demand | Chỉ phát khi tất cả nhánh có capacity | Mọi nhánh đều cần nhận đủ mọi item |
| Independent bounded branch | Mỗi nhánh có queue/credit riêng | Chấp nhận độ trễ khác nhau nhưng cần giới hạn memory |
| Lossy/coalescing branch | Nhánh chậm drop, sample hoặc gộp item | Telemetry, snapshot hoặc state update có thể mất bản cũ |

Min-demand giữ semantics lossless nhưng throughput bị giới hạn bởi nhánh chậm nhất. Independent queue cô lập tốc độ nhưng vẫn cần giới hạn từng nhánh và tổng bytes. Lossy branch tránh để telemetry hoặc state update cũ chiếm memory khi dữ liệu mới hơn đã thay thế.

Nếu một nhánh bắt buộc nhận đủ dữ liệu, không được âm thầm drop chỉ để các nhánh khác tiếp tục. Hãy xác định semantics và durability trước khi chọn policy.

### 10.1. Credit cho từng nhánh

Trong fan-out, mỗi nhánh có credit riêng. Producer chỉ phát item khi có capacity theo policy đã chọn. Nếu phải chờ mọi nhánh, cần theo dõi nhánh nào đang giữ backpressure lâu nhất. Nếu dùng queue riêng, cần một global cap để tổng memory của tất cả nhánh không vượt process budget.

Với reference-counted buffer, mỗi nhánh cần ownership reference riêng. Một nhánh release không có nghĩa backing storage được thu hồi nếu nhánh khác vẫn đang dùng. Credit/byte accounting phải tính backing allocation vật lý một lần, nhưng lifetime phải chờ tất cả owner release.

## 11. Backpressure và fairness giữa nhiều producer

Một producer nóng có thể chiếm hết capacity khiến producer khác không còn slot. Backpressure chỉ theo global queue depth không đảm bảo công bằng.

Có thể dùng:

- Per-producer hoặc per-tenant concurrency quota.
- Byte budget riêng cho từng workload class.
- Weighted fair queueing.
- Round-robin giữa các nguồn.
- Giới hạn số item liên tiếp từ một producer.
- Global hard cap để bảo vệ tổng memory.

Không tạo một queue vô hạn cho mỗi tenant. Tổng capacity của các queue riêng phải được cộng vào memory budget process. Với tenant có traffic burst, quota nên giới hạn cả in-flight loads lẫn resident/pending bytes.

## 12. Lossless, lossy và spill-to-disk

Khi downstream không còn capacity, hệ thống cần quyết định điều gì xảy ra với dữ liệu:

| Policy | Tác động | Ràng buộc |
|---|---|---|
| Pause source | Giữ dữ liệu tại nguồn | Source phải hỗ trợ pause và retention |
| Block producer | Producer chờ consumer | Không block event loop hoặc thread cần thiết để drain |
| Reject | Từ chối item mới | Caller/source cần retry hoặc xử lý lỗi |
| Drop newest | Bỏ item mới | Chỉ dùng khi semantics cho phép |
| Drop oldest | Bỏ item cũ | Phù hợp latest-state hơn event history |
| Coalesce | Gộp nhiều item thành trạng thái mới | Phải có quy tắc merge đúng |
| Spill-to-disk | Chuyển backlog sang disk/broker | Cần giới hạn disk, retention và tốc độ drain |

Spill-to-disk chuyển nơi giữ backlog, không loại bỏ giới hạn. Disk đầy hoặc broker chậm vẫn cần backpressure. Durable queue cần giới hạn retention, consumer lag, retry và dead-letter storage.

## 13. Retry có thể phá vỡ backpressure

Nếu consumer gặp lỗi và retry liên tục, một item có thể chiếm slot lâu hơn dự kiến hoặc tạo thêm nhiều task. Retry queue là một stage riêng và phải có capacity:

- Giới hạn số attempt và thời gian retry.
- Dùng exponential backoff cùng jitter.
- Không retry lỗi không thể hồi phục.
- Giữ byte credit khi payload còn được giữ cho retry.
- Dùng idempotency cho side effect.
- Không tạo attempt mới khi attempt cũ còn chạy nếu không có policy overlap rõ ràng.
- Dùng circuit breaker/load shedding khi downstream đang quá tải.

Nếu retry được đưa vào cùng queue ưu tiên với task mới, retry storm có thể chiếm hết capacity và làm task mới bị starvation. Có thể tách retry lane hoặc đặt quota cho retry.

## 14. Cancellation và ownership khi backpressure kích hoạt

Khi source pause hoặc subscription cancel, có thể vẫn còn item đang in-flight ở callback, queue hoặc worker. Cần xác định owner cho từng item:

- Item chưa được source phát: source vẫn sở hữu.
- Item đã phát nhưng chưa enqueue: callback/stage hiện tại sở hữu.
- Enqueue thành công: queue/worker nhận ownership theo contract.
- Worker đang xử lý: worker giữ ownership tới completion.
- Task bị reject: submitter cleanup item vì queue không nhận.
- Subscription cancel: cleanup item pending theo contract publisher; worker đang chạy phải tự kết thúc.

Không release buffer hoặc semaphore permit chỉ vì đã gọi cancel. Phải biết item đã được phát tới đâu và operation có còn sử dụng nó không. Cleanup phải idempotent khi cancellation, error và completion callback đến gần như đồng thời.

## 15. Sizing demand window và queue

Demand window quá nhỏ có thể làm throughput thấp dù consumer có capacity; quá lớn sẽ giữ nhiều item và làm tăng latency/memory. Chọn window dựa trên:

1. Số worker thực sự xử lý song song.
2. Queue slots dành riêng cho stage.
3. Payload retained size trung bình và p95/p99.
4. Service time và thời gian callback/ack.
5. Deadline tối đa của item.
6. Headroom cho item đang trên đường từ upstream.

Với stage có N worker và queue Q slot, một cửa sổ item ban đầu có thể không vượt N+Q, nếu tất cả slot được dành riêng cho stage. Với byte budget B, cửa sổ phải giảm thêm khi tổng retained bytes gần B.

Không lấy số worker làm demand nếu executor còn queue không giới hạn. Demand window chỉ có ý nghĩa khi mọi buffer sau subscriber đều bounded.

## 16. Observability: đo backpressure từ đầu đến cuối

Theo dõi từng stage:

| Nhóm | Metric |
|---|---|
| Demand | Requested, delivered, outstanding demand |
| Queue | Depth, queued bytes, oldest item age |
| Capacity | Free item slots, free byte credits |
| Throughput | Input/output items và bytes mỗi giây |
| Latency | Queue wait, processing time, end-to-end latency |
| Pressure | Pause/resume count, paused duration, high-watermark duration |
| Overload | Rejection, drop, coalesce, spill count |
| Resource | Heap/direct memory, buffer in-use, active workers |
| Broker/network | Consumer lag, prefetch/in-flight messages, socket read pause |
| Failure | Retry count, cancellation, timeout và dead-letter count |

Đo thời gian mỗi stage bị pause và stage nào gây pause. Nếu chỉ nhìn queue tổng, khó biết bottleneck nằm ở parser, database hay network. Trace nên mang stage name và item correlation ID; tránh dùng raw payload/key có cardinality cao làm metric label.

### 16.1. Diễn giải tín hiệu

- Queue trước Store tăng, Store active workers đều bận: Store là bottleneck hoặc downstream của nó chậm.
- Queue thấp nhưng source pause lâu: demand window có thể quá nhỏ hoặc một stage đang giữ credit.
- Outstanding demand cao nhưng không có item: source chậm hoặc bị block.
- Queue depth ổn định nhưng queued bytes tăng: payload size đang tăng.
- Một nhánh fan-out pause lâu: nhánh đó có thể giới hạn toàn bộ publisher.
- Pause/resume dao động liên tục: high/low watermark quá gần nhau hoặc capacity không ổn định.

## 17. Quy trình thiết kế backpressure cho pipeline mới

1. Vẽ toàn bộ stage và ranh giới async/buffer.
2. Đo arrival rate, service rate, payload size và service time của từng stage.
3. Xác định bottleneck và SLA/deadline của item.
4. Đặt item, byte, concurrency và queue budget cho từng stage.
5. Chọn pull, demand-based request hoặc pause/resume phù hợp với source.
6. Truyền capacity từ consumer ngược qua mọi stage.
7. Đặt high/low watermark và headroom cho item in-flight.
8. Chọn lossless, reject, drop, coalesce hoặc durable spill theo semantics.
9. Xác định ownership và cleanup khi reject, cancel, error hoặc shutdown.
10. Thêm fairness/quota nếu có nhiều producer hoặc tenant.
11. Instrument demand, queue bytes, pause duration và stage latency.
12. Load test sustained overload, burst, slow consumer và recovery.

## 18. Load test và fault test

Kiểm thử tối thiểu:

1. Consumer chậm hơn producer trong thời gian dài.
2. Burst ngắn rồi consumer drain backlog.
3. Một stage dừng tạm thời trong khi các stage khác vẫn hoạt động.
4. Payload có kích thước biến động mạnh.
5. Transform tạo nhiều output hơn input.
6. Fan-out có một nhánh rất chậm.
7. Executor queue đầy hoặc worker reject task.
8. Broker pause/resume và rebalance.
9. Source cancel khi còn item in-flight.
10. Retry storm và downstream recovery.
11. Shutdown khi queue còn item và buffer đang được worker dùng.
12. Nhiều tenant cạnh tranh capacity.

Đo peak heap/direct memory, queued bytes, in-flight item count, throughput, end-to-end latency, pause duration, rejection và recovery time. Sau test, xác nhận queue drain, demand được cấp lại, mọi item được xử lý hoặc xử lý theo drop policy, và không còn resource lease bị giữ.

## 19. Những sai lầm thường gặp

1. **Chỉ bounded queue ở cuối:** queue giữa các stage vẫn có thể tăng vô hạn.
2. **Pause quá muộn:** source đã materialize payload lớn trước khi nhận tín hiệu.
3. **Cấp demand theo worker count nhưng executor queue không bounded:** task vẫn tích lũy.
4. **Chỉ đếm item, không đếm bytes:** vài payload lớn có thể vượt memory budget.
5. **Yêu cầu thêm item trước khi xử lý xong item cũ:** demand tăng nhanh hơn consumer capacity.
6. **Cancel subscription rồi release mọi buffer:** callback/worker vẫn có thể đang dùng item.
7. **Không resume source:** pipeline bị dừng dù downstream đã phục hồi.
8. **Fan-out không có policy:** một nhánh chậm làm nghẽn hoặc chiếm memory toàn hệ thống.
9. **Drop dữ liệu nghiệp vụ:** vi phạm semantics chỉ để giữ throughput.
10. **Retry không có quota:** retry storm chiếm hết demand và queue.
11. **Spill-to-disk không giới hạn:** chuyển memory exhaustion thành disk exhaustion.
12. **Không dành headroom cho item đang trên đường:** queue có thể vượt capacity khi tín hiệu pause trễ.
13. **Không đo pause duration:** không biết stage nào đang tạo backpressure.
14. **Không cleanup item bị reject:** payload và resource lease bị leak.
15. **Dùng chung executor cho nhiều stage không có quota:** một stage có thể chiếm worker của stage khác.

## 20. Checklist backpressure từ consumer đến producer

- Mọi stage và ranh giới buffering đã được xác định.
- Consumer cấp demand theo capacity thực tế.
- Demand chỉ được bổ sung sau khi item hoàn tất và resource được release.
- Async executor và queue có giới hạn rõ.
- Có cả item budget, byte budget và concurrency budget.
- Backpressure truyền tới source trước khi payload được materialize quá nhiều.
- Có high/low watermark và headroom cho in-flight items.
- Broker/network/file source có pause/resume hoặc admission phù hợp.
- Fan-out có policy min-demand, branch isolation hoặc lossy/coalescing rõ ràng.
- Retry, dead-letter và spill có quota/retention.
- Cancellation/rejection/shutdown cleanup theo ownership contract.
- Fairness bảo vệ producer/tenant khác nhau.
- Metrics theo dõi demand, queue bytes, pause duration và stage latency.
- Load test gồm sustained overload, burst, slow branch và recovery.
- Sau khi downstream phục hồi, pipeline resume và drain backlog về baseline.

Backpressure hoạt động khi consumer điều khiển lượng dữ liệu được phát tiếp và từng stage truyền giới hạn đó về upstream. Kết hợp demand window với bounded queue, byte credit, pause/resume, ownership rõ và policy khi hết capacity giúp pipeline giữ backlog trong ngân sách, bảo vệ heap/off-heap và tránh để một consumer chậm làm toàn hệ thống cạn tài nguyên.
