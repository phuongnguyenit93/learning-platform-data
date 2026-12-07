# Xử lý nhiều bên nhận và mức độ độc lập của từng nhánh

Một dataflow thường cần gửi cùng một sự kiện tới nhiều nơi: nhánh ghi audit, nhánh cập nhật metrics, nhánh gửi notification và nhánh cập nhật read model. Các nhánh cùng nhận dữ liệu đầu vào nhưng có mục đích, tốc độ xử lý và yêu cầu độ tin cậy khác nhau. Nếu thiết kế fan-out không rõ ràng, một consumer chậm có thể làm cả pipeline dừng lại; một nhánh lỗi có thể kéo các nhánh khác thất bại; hoặc một record bị xử lý hai lần ngoài dự kiến.

Trong Flow API của Java, mỗi bên nhận đăng ký một `Subscriber` và nhận một `Subscription` riêng. Subscription cho phép bên nhận yêu cầu số phần tử muốn nhận và hủy việc nhận dữ liệu. Tuy vậy, mức độ độc lập thực tế còn phụ thuộc cách `Publisher` phân phối dữ liệu, buffer, executor và chính sách khi một subscriber chậm.

Bài này thuộc chương **Flow và Reactive Streams** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ phân biệt broadcast với competing consumers, tìm hiểu demand riêng của từng subscriber, cách cô lập queue và lỗi, các chính sách xử lý slow consumer, và cách dùng `SubmissionPublisher` để triển khai fan-out trong Java.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt fan-out/broadcast với competing consumers/work sharing.
2. Giải thích một Publisher có thể phục vụ nhiều Subscriber như thế nào và vì sao Flow không tự quy định mọi Publisher phải broadcast.
3. Mô tả demand và cancellation riêng cho từng Subscription.
4. Đánh giá mức độ độc lập về delivery, backpressure, execution, failure, ordering và lifecycle.
5. Chọn chính sách phù hợp khi một subscriber chậm hoặc không còn capacity.
6. Dùng `SubmissionPublisher` để phát cùng một event tới nhiều subscriber.
7. Hiểu trade-off giữa `submit`, `offer`, bounded buffer, drop và durable queue.
8. Thiết kế payload immutable, test slow subscriber và quan sát từng nhánh trong production.

## 1. Vì sao một dataflow cần nhiều bên nhận?

Một sự kiện `OrderPaid` có thể cần được xử lý bởi nhiều consumer:

```mermaid
flowchart LR
    S["OrderPaid source"] --> F["Fan-out publisher"]
    F --> A["Audit subscriber"]
    F --> M["Metrics subscriber"]
    F --> N["Notification subscriber"]
    F --> R["Read-model subscriber"]
```

Mỗi nhánh có một hợp đồng khác nhau:

| Nhánh | Mục tiêu | Đặc tính thường gặp |
| --- | --- | --- |
| Audit | Lưu dấu vết nghiệp vụ | Cần giữ sự kiện, có thể cần durable delivery. |
| Metrics | Cập nhật số liệu | Có thể chấp nhận sampling/coalescing tùy loại metric. |
| Notification | Gửi email/push | Có thể chậm do dịch vụ ngoài; thường cần retry riêng. |
| Read model | Cập nhật dữ liệu phục vụ truy vấn | Cần ordering theo key và khả năng replay. |

Nếu tất cả nhánh dùng chung một đường thực thi đồng bộ, thời gian xử lý của nhánh chậm nhất có thể quyết định throughput của source. Nếu mọi nhánh dùng chung một queue, consumer nhanh và chậm còn cạnh tranh cùng tài nguyên. Fan-out cần làm rõ dữ liệu được nhân bản ra sao và mỗi nhánh có thể tiến triển độc lập tới mức nào.

### Fan-out không giống load balancing

Hai mô hình dễ bị nhầm:

- **Fan-out/broadcast:** một input được gửi tới tất cả subscriber đang tham gia. Mỗi nhánh nhận bản sao logic của cùng sự kiện để làm công việc khác nhau.
- **Competing consumers/work sharing:** mỗi input chỉ được giao cho một consumer trong một nhóm để chia tải. Các consumer cùng thực hiện một loại công việc.

```mermaid
flowchart TB
    subgraph B["Broadcast / fan-out"]
      S1["Event"] --> P1["Publisher"]
      P1 --> A1["Audit"]
      P1 --> M1["Metrics"]
      P1 --> N1["Notify"]
    end
    subgraph W["Competing consumers / work sharing"]
      S2["Task"] --> Q["Work queue"]
      Q --> C1["Worker A"]
      Q --> C2["Worker B"]
      Q --> C3["Worker C"]
    end
```

Với broadcast, một sự kiện có thể tạo nhiều side effect khác nhau. Với competing consumers, hệ thống phân phối nhiều task cho một nhóm worker và mỗi task thường chỉ được một worker xử lý thành công. Nếu cần cả hai, có thể fan-out tới nhiều nhóm; bên trong từng nhóm lại dùng competing consumers để scale.

## 2. Flow API và nhiều Subscriber

`Flow.Publisher<T>` định nghĩa `subscribe(Subscriber<? super T>)`. Mỗi subscriber đăng ký sẽ nhận một `Subscription` qua `onSubscribe`. Subscriber dùng `request(n)` để báo demand và `cancel()` để dừng nhận dữ liệu.

```java
public interface Flow.Publisher<T> {
    void subscribe(Flow.Subscriber<? super T> subscriber);
}
```

Flow API cung cấp protocol giữa publisher và subscriber; bản thân interface không bắt buộc mọi publisher phải broadcast. Có publisher chỉ cho một subscriber, publisher tạo một luồng riêng cho từng subscriber, hoặc publisher multicast theo chính sách riêng. Cần đọc hợp đồng của implementation đang dùng.

`SubmissionPublisher<T>` của JDK là một implementation hỗ trợ publish item tới các subscriber đã đăng ký. Mỗi subscriber có buffer riêng và nhận callback bất đồng bộ thông qua executor.

### Mỗi Subscriber có Subscription riêng

Khi hai subscriber đăng ký, publisher gọi `onSubscribe` cho từng subscriber với subscription tương ứng. Demand của subscriber A không tự động trở thành demand của subscriber B:

```text
Subscriber A: request(10)  -> demand A tăng 10
Subscriber B: request(2)   -> demand B tăng 2

Publisher chỉ được phát tới A theo demand A,
và phát tới B theo demand B.
```

Nếu A tiêu thụ nhanh và B tiêu thụ chậm, publisher có thể tiếp tục giao item cho A trong khi buffer của B tăng. Khi buffer B đầy, hành vi tiếp theo phụ thuộc publisher và chính sách overflow/backpressure của nó.

### Protocol cơ bản

Với mỗi subscription, thứ tự lifecycle là:

1. Publisher gọi `subscriber.onSubscribe(subscription)` đúng một lần.
2. Subscriber gọi `subscription.request(n)` với `n > 0` để yêu cầu dữ liệu, hoặc `cancel()` để hủy.
3. Publisher phát `onNext(item)` không vượt demand đã cấp cho subscription đó.
4. Khi kết thúc, publisher gọi `onComplete()`; nếu có lỗi terminal thì gọi `onError(Throwable)`.
5. Sau terminal signal, không phát thêm `onNext` cho subscription đó.

Subscriber cần xử lý `onNext`, `onError` và `onComplete` nhanh, an toàn với concurrency, và không giả định callback của các subscriber khác chạy cùng thread hoặc cùng thời điểm.

## 3. Đánh giá mức độ độc lập của từng nhánh

Có nhiều chiều độc lập khác nhau. Một nhánh có subscription riêng chưa có nghĩa nó được cô lập hoàn toàn khỏi các nhánh khác.

| Chiều độc lập | Câu hỏi cần trả lời | Dấu hiệu độc lập tốt |
| --- | --- | --- |
| **Delivery** | Mỗi nhánh có nhận đủ item của mình không? | Mỗi subscriber có cursor/queue hoặc delivery state riêng. |
| **Demand/backpressure** | Consumer chậm có làm consumer khác ngừng nhận không? | Demand và buffer được quản lý theo subscriber. |
| **Execution** | Nhánh có worker/executor riêng không? | Một nhánh blocking không chiếm hết worker của nhánh khác. |
| **Failure** | Một nhánh lỗi có làm nhánh khác lỗi theo không? | Lỗi được phân loại theo nhánh; terminal signal chỉ áp dụng đúng phạm vi. |
| **Cancellation** | Một subscriber hủy có làm publisher dừng cho tất cả không? | Cancel một subscription không tự hủy các subscription còn lại. |
| **Ordering** | Mỗi nhánh có yêu cầu thứ tự riêng không? | Ordering được bảo đảm trong phạm vi key/partition cần thiết. |
| **Resource** | Một nhánh có thể chiếm hết memory/connection không? | Có quota, bounded buffer và concurrency limit riêng. |
| **Lifecycle** | Một nhánh hoàn tất sớm có ảnh hưởng nhánh khác không? | Completion/close policy được định nghĩa rõ. |

### Mức độ độc lập là một phổ

Có thể hình dung ba mức thiết kế:

1. **Coupled fan-out:** tất cả nhánh được gọi đồng bộ hoặc cùng bị chặn bởi một queue. Đơn giản nhưng nhánh chậm ảnh hưởng trực tiếp source và nhánh khác.
2. **Buffered fan-out:** mỗi subscriber có buffer/demand riêng. Nhánh nhanh có thể tiếp tục trong khi nhánh chậm tích lũy backlog; khi buffer đầy, vẫn cần policy để bảo vệ source.
3. **Isolated/durable fan-out:** mỗi nhánh có queue/broker, offset, retry và resource budget riêng. Nhánh có thể tiến triển hoặc phục hồi độc lập, đổi lại cần quản lý persistence, duplication và consistency.

Không có một mức luôn tốt nhất. Chọn mức đáp ứng yêu cầu mất dữ liệu, latency, độ tin cậy và chi phí vận hành.

### Shared object hay copy dữ liệu?

Trong một publisher nội bộ, cùng một object reference có thể được chuyển tới nhiều subscriber. Nếu object mutable, một subscriber sửa payload có thể làm subscriber khác nhìn thấy dữ liệu đã thay đổi. Vì vậy:

- Ưu tiên event immutable (record/final fields, collection immutable).
- Không để subscriber mutate payload dùng chung.
- Nếu cần nhánh biến đổi riêng, tạo object mới trong nhánh đó.
- Deep copy chỉ khi thật sự cần; copy tốn CPU/memory và cần quy tắc cho nested object.

Immutable payload giúp nhiều nhánh đọc cùng event an toàn hơn, nhưng không tự bảo đảm thứ tự, delivery hay transaction.

## 4. Backpressure khi có nhiều bên nhận

Fan-out làm xuất hiện nhiều tốc độ tiêu thụ. Giả sử source phát 1.000 event/giây, subscriber audit xử lý 1.000 event/giây, nhưng notification chỉ xử lý 100 event/giây. Backlog của notification tăng khoảng 900 event/giây nếu không có giới hạn hoặc chính sách loại bỏ.

Với buffer có capacity hữu hạn `C`, nếu tốc độ đến `λ` lớn hơn tốc độ xử lý `μ`, thời gian lấp đầy xấp xỉ:

\[
t_{full} \approx \frac{C - q_0}{\lambda - \mu}
\]

Trong đó `q₀` là backlog ban đầu. Công thức là ước lượng khi tốc độ tương đối ổn định; burst, batching và scheduling có thể làm thời gian thực khác đi.

### Các chính sách khi một nhánh chậm

| Chính sách | Cách hoạt động | Phù hợp khi | Trade-off |
| --- | --- | --- | --- |
| **Backpressure upstream** | Giảm demand hoặc chặn submit khi buffer đầy | Không được mất event; source có thể điều tiết | Một nhánh chậm có thể làm chậm source hoặc fan-out. |
| **Bounded queue + reject** | Từ chối item mới khi hết capacity | Caller có thể retry hoặc xử lý overload | Cần phản hồi rõ và idempotency. |
| **Drop newest** | Bỏ item mới khi buffer đầy | Dữ liệu best-effort, event mới ít quan trọng | Mất update mới nhất. |
| **Drop oldest** | Bỏ item cũ để giữ dữ liệu mới | Snapshot/gauge, trạng thái mới thay thế trạng thái cũ | Không phù hợp event ledger. |
| **Coalesce/sample** | Gộp nhiều update hoặc lấy mẫu | Metrics, telemetry, UI refresh | Không giữ từng event riêng lẻ. |
| **Spill/durable queue** | Lưu backlog xuống disk/broker | Cần giữ event và nhánh có thể chậm lâu | Tăng I/O, storage và vận hành. |
| **Disconnect/quarantine branch** | Tạm ngừng subscriber lỗi/chậm | Một nhánh không được phép làm hỏng hệ thống chính | Cần replay/recovery để bù dữ liệu bị bỏ lỡ. |

Chính sách phải được chọn theo semantics của dữ liệu. Không được drop event thanh toán/audit nếu hợp đồng yêu cầu lưu đủ; ngược lại, giữ mọi sample metrics trong một queue vô hạn có thể làm hệ thống hết memory.

## 5. SubmissionPublisher: broadcast có buffer riêng cho subscriber
`SubmissionPublisher<T>` là implementation có sẵn trong JDK từ Java 9. Khi gọi `subscribe` nhiều lần, publisher đăng ký nhiều subscriber. Mỗi subscriber có buffer riêng, và publisher gửi từng item tới các subscriber hiện tại theo thứ tự submit.

Chỉ subscriber đã đăng ký tại thời điểm publish mới nhận item đó. Subscriber đăng ký sau không tự nhận lại các item cũ; muốn replay cần một source có lưu lịch sử hoặc một broker/persistent log.

Các đặc điểm cần nhớ:

- Buffer có capacity giới hạn cho từng subscriber; constructor nhận `maxBufferCapacity` làm mức capacity tối đa mong muốn cho mỗi buffer.
- Callback subscriber được thực thi bất đồng bộ qua `Executor` của publisher.
- Mỗi subscriber có demand riêng; buffer của nhánh này không phải queue dùng chung để các nhánh tranh nhau lấy item.
- Subscriber chậm có thể làm buffer riêng của nó đầy và ảnh hưởng tới thao tác publish tùy API được dùng.
- Đây là publisher trong memory; nó không cung cấp durable log, offset lưu bền hoặc replay sau process crash.
- `submit(item)` gửi item tới các subscriber hiện tại. Nếu buffer của bất kỳ subscriber nào không còn chỗ, lời gọi có thể block cho tới khi có capacity. Vì vậy, một nhánh chậm có thể tạo backpressure ngược về thread gọi `submit`, dù các nhánh khác vẫn có thể đang xử lý.

Điểm này rất quan trọng: buffer riêng giúp tách demand và backlog trong một khoảng thời gian, nhưng không tạo ra isolation vô hạn. Khi buffer đầy, publisher cần một quyết định rõ ràng.

### offer: đặt thời hạn chờ và xử lý drop

`offer(item, timeout, unit, onDrop)` cho phép chờ capacity trong một khoảng thời gian. Nếu vẫn không thể giao tới subscriber do buffer đầy, callback `onDrop` được gọi cho subscriber bị ảnh hưởng. Callback trả `false` để chấp nhận drop lần giao đó; trả `true` yêu cầu thử giao lại. Cần ghi metric/log cho drop và chỉ dùng khi hợp đồng cho phép mất item.

```java
publisher.offer(event, 100, TimeUnit.MILLISECONDS, (subscriber, dropped) -> {
    metrics.recordDroppedEvent(subscriber, dropped);
    return false; // không retry lần giao này cho subscriber bị đầy buffer
});
```

`offer` không biến publisher thành durable queue. Nếu audit/read model cần nhận đủ event, hãy dùng queue/broker bền vững hoặc một nhánh có khả năng replay; drop chỉ phù hợp với dữ liệu có semantics best-effort.

## 6. Ví dụ Java 17: hai subscriber xử lý độc lập

Ví dụ sau phát cùng `OrderPaid` tới nhánh audit và metrics. Mỗi subscriber yêu cầu một item tại một thời điểm, xử lý xong mới request item tiếp theo. Nếu handler của một nhánh lỗi, subscriber đó cancel subscription của chính nó và báo lỗi; nhánh còn lại vẫn có thể tiếp tục.

```java
import java.time.Instant;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

public class FanOutDemo {
    record OrderPaid(String orderId, long amount, Instant paidAt) {}

    static final class RequestOneSubscriber<T> implements Flow.Subscriber<T> {
        private final String branch;
        private final Consumer<? super T> handler;
        private final BiConsumer<String, Throwable> errorHandler;
        private Flow.Subscription subscription;

        RequestOneSubscriber(String branch, Consumer<? super T> handler,
                             BiConsumer<String, Throwable> errorHandler) {
            this.branch = branch;
            this.handler = handler;
            this.errorHandler = errorHandler;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (this.subscription != null) {
                subscription.cancel();
                return;
            }
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            try {
                handler.accept(item);
                subscription.request(1);
            } catch (RuntimeException error) {
                subscription.cancel();
                errorHandler.accept(branch, error);
            }
        }

        @Override
        public void onError(Throwable error) {
            errorHandler.accept(branch, error);
        }

        @Override
        public void onComplete() {
            System.out.println(branch + " completed");
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        SubmissionPublisher<OrderPaid> publisher =
                new SubmissionPublisher<>(executor, 32);

        try {
            publisher.subscribe(new RequestOneSubscriber<>(
                    "audit",
                    event -> System.out.println("AUDIT " + event),
                    (branch, error) -> System.err.println(branch + " failed: " + error)));

            publisher.subscribe(new RequestOneSubscriber<>(
                    "metrics",
                    event -> System.out.println("METRIC order_paid amount=" + event.amount()),
                    (branch, error) -> System.err.println(branch + " failed: " + error)));

            publisher.submit(new OrderPaid("O-100", 250_000, Instant.now()));
            publisher.submit(new OrderPaid("O-101", 175_000, Instant.now()));
        } finally {
            publisher.close();
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Mỗi subscriber nhận cả hai event. `request(1)` tạo demand từng phần tử; sau khi handler hoàn tất mới cấp demand tiếp theo. Đây là ví dụ minh họa flow control cơ bản, không phải giới hạn thời gian xử lý: nếu handler block vô hạn thì subscriber đó ngừng request và buffer riêng sẽ dần đầy.

### Vòng đời và giới hạn của ví dụ

- `System.out` chỉ minh họa sink; production nên dùng sink bất đồng bộ có giới hạn và error handling riêng.
- `publisher.submit` có thể block nếu một subscriber không tiêu thụ và buffer của nó đầy.
- `publisher.close()` gửi completion tới subscriber; cần giữ executor sống đủ lâu để xử lý các callback đã xếp hàng.
- Nếu cần replay sau crash, `SubmissionPublisher` không thay thế được broker hoặc persistent log.

## 7. Cô lập lỗi và cancellation theo nhánh

Cần phân biệt hai phạm vi lỗi:

- **Lỗi cục bộ của subscriber:** ví dụ audit store không ghi được hoặc metrics handler ném exception. Nếu chính sách cho phép, subscriber có thể retry/cách ly/cancel subscription của mình; nhánh khác vẫn tiếp tục.
- **Lỗi terminal của publisher:** ví dụ source không thể tiếp tục phát event vì lỗi toàn cục. Publisher có thể kết thúc exceptional; các subscriber đang đăng ký nhận `onError`.

Không nên gọi `publisher.closeExceptionally(error)` chỉ vì một nhánh downstream bị lỗi. Đây là lỗi ở phạm vi publisher và sẽ phát terminal error tới các subscriber, ảnh hưởng toàn bộ fan-out.

### Cách giữ lỗi trong phạm vi một nhánh

Trong ví dụ trước, `onNext` bắt `RuntimeException`, cancel subscription hiện tại và gửi lỗi cho `errorHandler`. Cách này ngăn exception của handler thoát ra khỏi callback và làm rõ rằng nhánh đó đã dừng nhận dữ liệu. Trong production, error handler cũng phải an toàn; nếu chính error handler ném exception, cần một nơi báo lỗi cuối cùng không phụ thuộc nhánh đang lỗi.

Một nhánh có thể dùng policy riêng:

| Lỗi nhánh | Policy có thể chọn |
| --- | --- |
| Lỗi tạm thời, có thể retry | Retry có giới hạn và backoff bên trong nhánh; không request item mới cho tới khi xử lý xong nếu cần giữ thứ tự. |
| Record độc hại/không hợp lệ | Ghi quarantine/DLQ cho record, sau đó tiếp tục nếu hợp đồng cho phép. |
| Dependency ngừng hoạt động lâu | Tạm dừng demand, mở circuit breaker hoặc disconnect nhánh và replay sau. |
| Lỗi không thể phục hồi | Cancel nhánh và alert; các nhánh khác vẫn chạy nếu độc lập. |

### Cancellation của một subscriber

`subscription.cancel()` hủy việc nhận dữ liệu của subscription đó. Trong publisher multicast như `SubmissionPublisher`, cancellation của một subscriber không tự động cancel các subscriber khác. Tuy nhiên, publisher vẫn có thể bị ảnh hưởng bởi source lifecycle, executor shutdown hoặc resource dùng chung.

Không nên coi cancel là acknowledgement rằng mọi side effect đang chạy đã rollback. Nếu subscriber đang xử lý một item, cần quy định item đó được hoàn tất, rollback hay đưa vào retry/replay.

## 8. Ordering và consistency giữa các nhánh

Trong fan-out, thứ tự callback giữa các nhánh thường không đồng bộ. Với một event, audit có thể xử lý xong trước notification; ở event kế tiếp, thứ tự có thể đảo lại do latency khác nhau.

Cần phân biệt:

- **Per-subscriber ordering:** thứ tự item mà một subscriber nhận được.
- **Cross-subscriber timing:** thời điểm các subscriber xử lý cùng một item; không nên giả định nhánh A hoàn tất trước nhánh B.
- **Business consistency:** điều kiện để hệ thống coi một nghiệp vụ đã hoàn tất khi nhiều nhánh đều có side effect.

`SubmissionPublisher` phát các item theo thứ tự submit tới từng subscriber, nhưng không bảo đảm callback của các subscriber khác nhau hoàn tất cùng thứ tự hoặc cùng thời điểm. Nếu nhánh cần ordering theo key, hãy partition/serialize theo key trong nhánh đó.

### Không dùng callback completion để suy ra transaction toàn cục

Giả sử một `OrderPaid` cần ghi audit và cập nhật read model. Audit hoàn tất không chứng minh read model cũng đã commit. Nếu nghiệp vụ cần biết cả hai nhánh hoàn tất, cần correlation/event ID và một cơ chế tổng hợp acknowledgement riêng. Nếu cần atomicity xuyên nhiều sink, phải dùng transaction/outbox/saga hoặc một protocol phù hợp; Flow broadcast không cung cấp distributed transaction.

## 9. Executor và resource isolation

Ngay cả khi mỗi subscriber có buffer riêng, chúng vẫn có thể dùng chung một executor, CPU, heap, network và connection pool. Nếu một nhánh chạy handler blocking trên executor chung, nó có thể chiếm worker và làm nhánh khác bị trễ.

### Dùng chung hay tách executor?

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Một executor chung | Ít thread, dễ cấu hình, chia sẻ tài nguyên hiệu quả | Nhánh blocking/CPU-heavy có thể chiếm worker của nhánh khác. |
| Executor riêng mỗi nhánh | Cô lập scheduling và giới hạn thread theo nhánh | Nhiều thread, tổng resource cao, cần quản lý lifecycle. |
| Executor theo nhóm workload | Cân bằng giữa isolation và chi phí | Phải phân nhóm workload đúng và theo dõi saturation. |

Không nhất thiết tạo một executor cho từng subscriber. Có thể tách theo loại công việc: I/O blocking, CPU-bound, audit persistence và best-effort metrics. Dùng bounded thread pool/queue và rejection policy rõ ràng; cached thread pool không giới hạn có thể biến overload thành thread explosion.

### Buffer budget toàn hệ thống

Nếu có `N` subscriber và mỗi subscriber có buffer capacity `C`, số slot buffer tối đa về lý thuyết xấp xỉ `N × C`. Với payload trung bình `S` bytes, bộ nhớ payload có thể ở mức `N × C × S`, chưa tính object overhead, queue node, metadata và dữ liệu đang xử lý. Tăng subscriber hoặc buffer capacity làm tăng footprint tương ứng.

Vì vậy, hãy tính resource budget ở cấp publisher/nhánh và cả process. Buffer lớn chỉ trì hoãn overload; nó không làm consumer chậm xử lý nhanh hơn.

### Tách nhánh khi cần isolation mạnh

Nếu nhánh audit cần giữ mọi event nhưng nhánh metrics có thể drop, một `SubmissionPublisher` trong memory có thể chưa đủ. Kiến trúc có thể chuyển sang:

```mermaid
flowchart LR
    S["Domain event"] --> O["Outbox / durable log"]
    O --> A["Audit queue + offset"]
    O --> M["Metrics queue / sampler"]
    O --> N["Notification queue + retry"]
    A --> AC["Audit consumer group"]
    M --> MC["Metrics consumer"]
    N --> NC["Notification workers"]
```

Mỗi nhánh có cursor/offset, retry và retention riêng. Một consumer chậm chỉ làm backlog của nhánh đó tăng tới giới hạn storage; các nhánh khác có thể tiếp tục. Đổi lại, event có thể được giao lại sau crash nên consumer cần idempotency; dữ liệu có thể tạm thời không nhất quán giữa các read model.

### Fan-out bền vững và event identity

Khi replay, cùng event có thể xuất hiện lại. Payload nên có `eventId`, `aggregateId`/key, sequence/version và timestamp cần thiết. Consumer dùng idempotency key hoặc upsert để duplicate không tạo side effect trùng. Nếu cần thứ tự theo aggregate, partition key nên ổn định và consumer kiểm tra sequence/gap.

## 10. Chọn mô hình fan-out theo yêu cầu

| Yêu cầu | Mô hình phù hợp | Điều cần làm rõ |
| --- | --- | --- |
| Mọi nhánh phải thấy mọi event trong process | Multicast publisher như `SubmissionPublisher` | Buffer, slow-subscriber policy và process crash. |
| Mỗi task chỉ cần một worker xử lý | Competing consumers/work queue | Acknowledgement, retry và fairness. |
| Nhánh có SLA/retention khác nhau | Durable topic/queue riêng hoặc consumer group riêng | Offset, replay, idempotency và storage budget. |
| Metrics có thể mất sample | Bounded buffer + sampling/drop/coalesce | Metric drop và sampling ratio. |
| Audit không được mất event | Durable log/outbox với replay | Commit source event và outbox atomically. |
| Một nhánh có thể lỗi độc lập | Error boundary, retry/DLQ riêng | Khi nào disconnect và cách catch up. |

## 11. Kiểm thử fan-out và mức độ độc lập

Test fan-out cần kiểm tra từng subscription, không chỉ kiểm tra tổng số event đã publish.

### Các tình huống cần có

| Tình huống | Điều cần xác minh |
| --- | --- |
| Hai subscriber cùng subscribe | Cả hai nhận cùng tập event theo broadcast contract. |
| Subscriber A request chậm hơn B | Demand/backlog A không làm sai thứ tự hoặc mất item của B khi buffer còn capacity. |
| Một subscriber cancel | Subscriber đó ngừng nhận; subscriber còn lại tiếp tục. |
| Handler của A ném RuntimeException | Policy của A được kích hoạt; B không bị cancel ngoài ý muốn. |
| Publisher đóng bình thường | Subscriber đang hoạt động nhận `onComplete`. |
| Publisher đóng exceptional | Subscriber đang hoạt động nhận terminal `onError`. |
| Buffer của A đầy | `submit`/`offer` phản ứng đúng policy; không có queue tăng vô hạn. |
| Process restart với durable branch | Consumer replay được từ offset và duplicate không tạo effect trùng. |

### Kiểm soát demand trong test

Có thể viết một subscriber test giữ `Subscription` lại và chỉ gọi `request(n)` khi test muốn. Nhờ đó ta tạo được tình huống subscriber chậm có chủ đích mà không dùng `Thread.sleep` làm cơ chế đồng bộ.

Test nên dùng latch/barrier hoặc future để chờ điều kiện cụ thể, có timeout tối đa rộng cho test harness. Tránh assert callback chạy đúng millisecond hoặc dựa vào thứ tự giữa hai subscriber khác nhau.

### Test branch isolation

Một test quan trọng:

1. Subscribe nhánh A và nhánh B.
2. A nhận event đầu rồi cancel hoặc báo lỗi cục bộ.
3. Publish event tiếp theo.
4. Xác minh B vẫn nhận event tiếp theo; A không nhận thêm.
5. Xác minh lỗi A được ghi nhận đúng branch và không gọi `closeExceptionally` cho publisher.

Với durable fan-out, thêm test crash/restart sau khi một nhánh commit nhưng trước khi nhánh khác commit; xác minh mỗi nhánh replay độc lập và sink idempotent.

## 12. Observability cho từng nhánh

Nếu chỉ đo tổng publisher throughput, khó phát hiện một subscriber đang tích lũy backlog. Nên gắn metric theo tên branch có tập giá trị hữu hạn:

| Metric | Ý nghĩa |
| --- | --- |
| `fanout_published_total{publisher}` | Số event được phát vào fan-out. |
| `subscriber_received_total{branch}` | Số event mỗi nhánh nhận. |
| `subscriber_processed_total{branch}` | Số event mỗi nhánh xử lý thành công. |
| `subscriber_failed_total{branch,error_type}` | Số lỗi xử lý theo nhánh/loại lỗi. |
| `subscriber_cancelled_total{branch}` | Số subscription bị hủy. |
| `subscriber_lag{branch}` | Backlog/độ trễ ước lượng của nhánh. |
| `subscriber_processing_seconds{branch}` | Thời gian xử lý event theo nhánh. |
| `subscriber_dropped_total{branch,reason}` | Số event bị drop theo policy. |
| `fanout_submit_block_seconds{publisher}` | Thời gian publisher bị chặn khi publish. |
| `branch_replay_total{branch}` | Số event được replay sau recovery. |

`SubmissionPublisher` có các phương thức estimate như `estimateMaximumLag()` và `estimateMinimumDemand()` để quan sát lag/demand tổng hợp của subscriber hiện tại. Đây là giá trị ước lượng phục vụ giám sát, không phải phép đo chính xác để điều khiển logic nghiệp vụ. Nếu cần số liệu theo từng nhánh, instrument subscriber/queue của từng nhánh.

Không dùng event ID, order ID, customer ID hoặc subscriber instance ID làm metric label vì cardinality có thể tăng không giới hạn. Đưa correlation ID vào log/trace; metric label nên là tên branch, publisher, error class hoặc outcome hữu hạn.

### Alert gợi ý

- Subscriber lag tăng liên tục trong nhiều cửa sổ đo.
- `submit` block time vượt ngân sách.
- Drop rate của branch best-effort vượt ngưỡng.
- Audit/read-model branch không tiến triển hoặc offset age tăng.
- Một branch cancel/fail liên tục sau deploy.

## 13. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm broadcast với competing consumers | Một số nhánh không nhận event hoặc event bị xử lý trùng ngoài ý muốn | Chọn rõ multicast hay work sharing; kiểm tra semantics của Publisher/broker. |
| Nghĩ Flow Publisher nào cũng multicast | Consumer thứ hai có thể bị từ chối hoặc nhận stream riêng | Đọc contract implementation; dùng publisher hỗ trợ fan-out khi cần. |
| Cho rằng subscription riêng đồng nghĩa isolation hoàn toàn | Một nhánh chậm vẫn có thể làm `submit` block hoặc chiếm executor chung | Bounded buffer, policy overflow và resource isolation. |
| Dùng queue không giới hạn | Backlog làm heap tăng tới OOM | Bounded queue, backpressure, drop/coalesce hoặc durable spill. |
| Drop event quan trọng | Audit/ledger/read model mất dữ liệu không thể tái tạo | Durable log/outbox và replay; chỉ drop best-effort data. |
| Gọi `closeExceptionally` khi một subscriber lỗi cục bộ | Mọi subscriber bị terminal error | Giữ error trong branch; chỉ fail publisher khi source/graph thực sự lỗi toàn cục. |
| Một subscriber sửa object mutable dùng chung | Nhánh khác đọc payload đã bị thay đổi | Event immutable hoặc copy có chủ đích. |
| Dùng chung executor cho handler blocking | Nhánh nhanh bị starvation do nhánh chậm | Tách executor theo workload và đặt giới hạn. |
| Cho rằng cancel đã rollback side effect | Item đang xử lý có thể đã commit | Dùng transaction/idempotency và định nghĩa xử lý in-flight item. |
| Giả định callback giữa các nhánh có thứ tự | Race trong aggregate hoặc trạng thái nghiệp vụ | Correlation ID, acknowledgement coordinator hoặc transaction protocol. |

## 14. Checklist thiết kế nhiều nhánh

Trước khi triển khai fan-out, hãy trả lời:

1. **Delivery model:** mỗi event cần tới tất cả nhánh hay chỉ một worker trong nhóm?
2. **Subscriber contract:** publisher implementation có hỗ trợ nhiều subscriber và broadcast không?
3. **Demand:** mỗi subscriber request theo batch, từng item hay demand động?
4. **Buffer:** mỗi nhánh có capacity bao nhiêu; tổng memory budget là bao nhiêu?
5. **Slow consumer:** chặn upstream, reject, drop, coalesce, spill hay disconnect?
6. **Failure:** lỗi nhánh có retry/DLQ riêng không; khi nào mới fail toàn publisher?
7. **Cancellation:** cancel một subscriber có ảnh hưởng subscriber khác không; xử lý in-flight item ra sao?
8. **Ordering:** cần global, per-key, per-partition hay không cần order?
9. **Execution:** executor và connection pool có đủ isolation không?
10. **Durability:** process crash có cần replay event cho từng nhánh không?
11. **Idempotency:** duplicate/replay có tạo side effect trùng không?
12. **Observability:** có lag, processing rate, drop, failure và submit-block metric theo branch không?

## 15. Bài tập tự kiểm tra

**Câu 1.** Một `OrderPaid` cần được gửi tới audit, metrics và notification. Đây là broadcast hay competing consumers?

**Đáp án:** Broadcast/fan-out vì cả ba nhánh đều cần nhận cùng event để thực hiện mục đích riêng.

**Câu 2.** Một nhóm gồm 10 worker xử lý các thumbnail độc lập; mỗi task chỉ cần một worker. Mô hình nào phù hợp?

**Đáp án:** Competing consumers/work sharing qua queue hoặc consumer group; không cần broadcast mỗi task tới cả 10 worker.

**Câu 3.** Trong Flow, subscriber A request 10 item còn B request 2 item. Demand của hai subscriber có dùng chung không?

**Đáp án:** Không. Mỗi subscriber có Subscription và demand riêng; publisher phải tuân thủ demand của từng subscription.

**Câu 4.** Vì sao `SubmissionPublisher` có buffer riêng vẫn có thể làm `submit` block?

**Đáp án:** Nếu buffer của bất kỳ subscriber nào đầy, `submit` có thể chờ capacity. Buffer riêng chỉ tách backlog trong giới hạn, không loại bỏ coupling khi đầy.

**Câu 5.** Một subscriber metrics có thể drop event, nhưng audit không được mất event. Có nên dùng cùng một drop policy cho cả hai không?

**Đáp án:** Không. Policy phụ thuộc semantics của nhánh. Metrics có thể sampling/drop nếu được chấp nhận; audit cần durable delivery/replay.

**Câu 6.** Nếu notification subscriber ném exception, có nên gọi `publisher.closeExceptionally(error)` không?

**Đáp án:** Không nếu đây chỉ là lỗi cục bộ của notification branch. Hãy giữ lỗi trong nhánh, retry/cancel/DLQ theo policy; chỉ fail publisher khi nguồn hoặc graph toàn cục không thể tiếp tục.

**Câu 7.** Vì sao immutable event hữu ích khi broadcast cùng object tới nhiều subscriber?

**Đáp án:** Nó ngăn một subscriber sửa payload làm thay đổi dữ liệu mà nhánh khác đang đọc; giảm race và giúp replay/test dễ hơn.

**Câu 8.** `SubmissionPublisher` có bảo đảm event được lưu bền qua process crash không?

**Đáp án:** Không. Đây là publisher in-memory; cần broker/persistent log/outbox nếu yêu cầu durability và replay.

**Câu 9.** Hai subscriber cùng nhận event nhưng callback nào hoàn tất trước có được bảo đảm không?

**Đáp án:** Không. Thứ tự giữa các nhánh phụ thuộc scheduling và tốc độ xử lý. Nếu cần xác nhận cả hai side effect, dùng correlation ID và acknowledgement coordinator hoặc protocol transaction phù hợp.

**Câu 10.** Vì sao mỗi subscriber có executor riêng vẫn cần resource budget tổng?

**Đáp án:** Các executor vẫn chia sẻ heap, CPU, network và downstream capacity. Tách executor không làm tài nguyên hệ thống trở nên vô hạn.

## Ghi nhớ

- **Fan-out/broadcast** gửi một event tới mọi subscriber; **competing consumers** phân phối mỗi task cho một worker trong nhóm.
- Flow API cung cấp `Publisher`, `Subscriber`, `Subscription` và demand; không phải implementation Publisher nào cũng multicast.
- Mỗi subscriber có subscription/demand riêng; `SubmissionPublisher` cung cấp buffer riêng cho từng subscriber.
- Buffer riêng tạo independence trong giới hạn; buffer đầy vẫn có thể backpressure ngược về `submit`.
- `submit` ưu tiên giữ item và có thể block; `offer` cho phép timeout và policy drop theo subscriber.
- Một nhánh lỗi/cancel không nên tự động làm nhánh khác terminal; phân biệt lỗi cục bộ với publisher-wide failure.
- Subscriber dùng chung payload nên ưu tiên event immutable; execution, executor, heap và connection pool vẫn có thể là tài nguyên chung.
- Nếu cần durability, replay và isolation mạnh, dùng outbox/log/broker với offset, retry và idempotency riêng cho từng nhánh.
- Đo lag, processing rate, failure, drop, cancellation và submit-block time theo branch.

Thiết kế nhiều bên nhận tốt bắt đầu bằng việc xác định **ai cần nhận từng event, nhánh nào được phép chậm hoặc mất dữ liệu, và failure của một nhánh có thể ảnh hưởng tới ai**. Sau đó mới chọn multicast publisher, buffer, executor hoặc durable broker để đạt đúng mức độc lập mà hệ thống cần.
