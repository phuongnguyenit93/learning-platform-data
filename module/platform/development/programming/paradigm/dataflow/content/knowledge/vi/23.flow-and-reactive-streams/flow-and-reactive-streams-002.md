# Tín hiệu đăng ký, dữ liệu, lỗi và hoàn thành

## Mục tiêu bài học

Trong **Dataflow Programming**, các operator trao đổi dữ liệu qua những cạnh của graph. Với stream bất đồng bộ, hai phía cần một protocol để thống nhất khi nào consumer sẵn sàng nhận dữ liệu, producer được phép phát bao nhiêu phần tử, lỗi được truyền ra sao và khi nào luồng kết thúc. Java cung cấp `java.util.concurrent.Flow` từ Java 9 với các abstraction tương thích Reactive Streams. Flow chuẩn hóa trong JDK cùng mô hình Publisher/Subscriber/Subscription được dùng bởi Reactive Streams; các thư viện như Reactor hoặc RxJava cung cấp thêm operator và runtime ở tầng cao hơn.

Protocol này xoay quanh bốn tín hiệu từ Publisher tới Subscriber:

- `onSubscribe`: Publisher thông báo Subscription để Subscriber điều khiển luồng.
- `onNext`: Publisher phát một phần tử dữ liệu.
- `onError`: Publisher thông báo luồng kết thúc do lỗi.
- `onComplete`: Publisher thông báo luồng kết thúc bình thường.

Subscriber gửi yêu cầu ngược lại qua `Subscription.request(n)` để thể hiện demand và gọi `Subscription.cancel()` để yêu cầu dừng nhận dữ liệu. Đây là cơ chế điều khiển luồng, không phải message dữ liệu.

Sau bài học, người học có thể:

- Nhận diện Publisher, Subscriber, Subscription và Processor.
- Mô tả thứ tự và ý nghĩa của bốn tín hiệu trong Flow protocol.
- Dùng request(n) để biểu diễn demand và backpressure.
- Phân biệt tín hiệu terminal onError/onComplete với cancellation.
- Hiểu giới hạn số onNext được phép phát theo demand.
- Xử lý exception, timeout và cancellation trong stream.
- Dùng SubmissionPublisher để phát dữ liệu bất đồng bộ.
- Thiết kế Subscriber xử lý dữ liệu và cập nhật demand an toàn.
- Kiểm thử thứ tự tín hiệu, demand, lỗi và hoàn thành.

## 1. Bốn thành phần của Flow API

Java Flow API định nghĩa bốn abstraction chính:

| Thành phần | Vai trò |
|---|---|
| `Flow.Publisher<T>` | Phát các phần tử kiểu T tới Subscriber |
| `Flow.Subscriber<T>` | Nhận subscription, dữ liệu và tín hiệu terminal |
| `Flow.Subscription` | Kết nối một Publisher với một Subscriber; quản lý demand và cancellation |
| `Flow.Processor<T,R>` | Vừa là Subscriber đầu vào kiểu T, vừa là Publisher đầu ra kiểu R |

Mô hình tổng quát:

~~~mermaid
flowchart LR
    P["Publisher<T>"] -->|"onSubscribe / onNext / onError / onComplete"| S["Subscriber<T>"]
    S -->|"request(n) / cancel()"| P
    P2["Upstream Publisher"] --> PR["Processor<T,R>"]
    PR -->|"publish R"| D["Downstream Subscriber<R>"]
~~~

Publisher sở hữu nguồn dữ liệu hoặc logic phát dữ liệu. Subscriber tiêu thụ dữ liệu. Subscription là kênh điều khiển giữa hai phía. Processor có thể nhận dữ liệu, biến đổi rồi phát dữ liệu mới.

### Publisher

Publisher cung cấp phương thức:

~~~java
void subscribe(Flow.Subscriber<? super T> subscriber);
~~~

Khi ứng dụng gọi `subscribe`, Publisher thiết lập một quan hệ subscription. Publisher phải gọi `onSubscribe` cho Subscriber trước khi gửi các tín hiệu khác trên quan hệ đó.

Một Publisher có thể hỗ trợ nhiều Subscriber. Mỗi Subscriber có Subscription và demand riêng; tốc độ tiêu thụ của một Subscriber có thể khác Subscriber khác.

### Subscriber

Subscriber nhận bốn callback:

~~~java
public interface Flow.Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
~~~

Subscriber thường lưu Subscription trong `onSubscribe`, sau đó gọi `request(n)` để cho phép Publisher phát dữ liệu.

### Subscription

Subscription có hai thao tác:

~~~java
public interface Flow.Subscription {
    void request(long n);
    void cancel();
}
~~~

`request(n)` yêu cầu thêm n phần tử. `cancel()` yêu cầu Publisher ngừng phát cho Subscriber đó. Cancellation là tín hiệu điều khiển từ Subscriber tới Publisher.

### Processor

`Flow.Processor<T,R>` mở rộng cả `Subscriber<T>` và `Publisher<R>`. Processor có thể thực hiện map, filter, buffer hoặc một phép biến đổi stream khác. Khi xây dựng Processor, cần chuyển demand downstream thành nhu cầu upstream, quản lý buffer và truyền tín hiệu terminal đúng protocol.

## 2. Trình tự tín hiệu của một subscription

Một luồng thành công cơ bản:

~~~mermaid
sequenceDiagram
    participant App
    participant P as Publisher
    participant S as Subscriber
    App->>P: subscribe(S)
    P->>S: onSubscribe(subscription)
    S->>P: request(3)
    P->>S: onNext(item 1)
    P->>S: onNext(item 2)
    P->>S: onNext(item 3)
    P->>S: onComplete()
~~~

Thứ tự khái niệm:

1. Ứng dụng gọi `publisher.subscribe(subscriber)`.
2. Publisher gửi `onSubscribe(subscription)`.
3. Subscriber quyết định demand ban đầu bằng `request(n)`.
4. Publisher gửi tối đa số `onNext` đã được yêu cầu.
5. Khi nguồn kết thúc bình thường, Publisher gửi `onComplete`.
6. Nếu có lỗi terminal, Publisher gửi `onError` thay cho `onComplete`.

Publisher có thể phát ít hơn demand hiện tại. Demand là mức tối đa Subscriber cho phép, không phải lời hứa Publisher phải phát đủ số phần tử đó.

### onSubscribe phải đến trước

Subscriber không được nhận `onNext`, `onError` hoặc `onComplete` trước `onSubscribe`. `onSubscribe` cũng chỉ được gửi một lần cho một Subscription.

Subscriber thường gọi `request` ngay trong `onSubscribe`. Nếu không request, Publisher không được phát `onNext` cho Subscriber đó, dù nguồn đã có dữ liệu.

### Tín hiệu được tuần tự hóa

Các lời gọi signal tới cùng một Subscriber phải được tuần tự hóa theo protocol; Publisher không gọi đồng thời `onNext` trên cùng Subscriber. Điều này giúp Subscriber xử lý state nội bộ mà không cần giả định callback cùng subscription chạy song song.

Tuy vậy, nhiều Subscriber khác nhau có thể nhận tín hiệu trên các thread khác nhau. Các callback của Subscriber cũng có thể chạy trên executor do Publisher lựa chọn. Không nên giả định callback luôn chạy trên thread gọi `subscribe` hoặc `request`.

## 3. onSubscribe: thiết lập quyền điều khiển

`onSubscribe` mang theo Subscription. Đây là thời điểm Subscriber:

- Lưu Subscription để sử dụng về sau.
- Đăng ký demand ban đầu.
- Kiểm tra trạng thái ứng dụng trước khi nhận dữ liệu.
- Có thể gọi cancel ngay nếu không còn nhu cầu.

Ví dụ:

~~~java
public final class PrintSubscriber
        implements Flow.Subscriber<String> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        System.out.println(item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override
    public void onComplete() {
        System.out.println("Completed");
    }
}
~~~

Subscriber yêu cầu một phần tử lúc đầu và yêu cầu thêm một phần tử sau khi xử lý xong mỗi phần tử. Cách này tạo demand nhỏ và gắn việc nhận thêm dữ liệu với tiến độ tiêu thụ.

Trong code production, nên xử lý trường hợp Subscriber nhận nhiều lời gọi onSubscribe do lỗi implementation bằng cách cancel subscription dư thừa. Theo protocol chuẩn, Publisher chỉ gọi một lần cho mỗi subscription.

## 4. request(n): demand và backpressure

`request(n)` thể hiện số phần tử Subscriber sẵn sàng nhận thêm. Publisher không được phát số `onNext` vượt quá tổng demand đã được yêu cầu.

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    Note over P: Demand hiện tại bằng 0
    S->>P: request(1)
    P->>S: onNext(C)
~~~

### Demand được cộng dồn

Nếu Subscriber gọi `request(2)` rồi `request(3)` trước khi nhận đủ dữ liệu, tổng demand tăng thêm 5. Demand không phải một giá trị thay thế cho lần request trước.

Publisher phải xử lý cộng dồn an toàn và tránh overflow; theo protocol, demand được bão hòa ở `Long.MAX_VALUE`. Giá trị này thường được dùng như yêu cầu không giới hạn thực tế.

### request phải là số dương

`request(n)` với n nhỏ hơn hoặc bằng 0 là vi phạm protocol. Subscription phải báo lỗi bằng `onError` với `IllegalArgumentException` theo quy tắc Flow/Reactive Streams.

Subscriber không nên gọi request với 0 để “tạm dừng”. Muốn tạm dừng, chỉ cần không request thêm cho tới khi sẵn sàng.

### Demand không phải queue capacity

Demand mô tả số phần tử Subscriber cho phép Publisher gửi. Queue capacity mô tả lượng dữ liệu runtime có thể buffer. Một Publisher có thể cần buffer nội bộ, nhưng vẫn phải tuân thủ demand khi phát `onNext`.

### request(1) hay request theo batch?

| Chiến lược | Ưu điểm | Trade-off |
|---|---|---|
| request(1) sau mỗi onNext | Kiểm soát sát tốc độ consumer | Nhiều lần gọi request |
| request(batchSize) | Giảm overhead điều khiển | Có thể buffer nhiều phần tử hơn |
| request(Long.MAX_VALUE) | Đơn giản, thông lượng cao | Hầu như bỏ qua demand-based throttling ở Subscriber |

Chọn theo chi phí xử lý, latency và giới hạn bộ nhớ. Nếu xử lý mỗi phần tử lâu, request(1) có thể phù hợp; nếu xử lý theo batch, request theo lô có thể hiệu quả hơn.

## 5. onNext: tín hiệu dữ liệu

`onNext(item)` mang một phần tử dữ liệu tới Subscriber. Số lần onNext không được vượt demand đã cấp.

Subscriber cần:

- Xử lý item trong thời gian hợp lý.
- Không giữ reference tới payload lâu hơn cần thiết.
- Cập nhật demand khi sẵn sàng nhận thêm.
- Không ném exception tùy tiện ra khỏi callback.
- Bảo vệ state hoặc chuyển việc nặng sang cơ chế xử lý có kiểm soát.

### Xử lý đồng bộ trong onNext

Nếu xử lý trực tiếp trong callback, Publisher có thể bị chậm vì callback chưa trả về. Điều này có thể tạo backpressure tự nhiên, nhưng một callback block lâu có thể chiếm thread phát dữ liệu.

### Chuyển việc nặng sang worker

Nếu onNext enqueue item vào worker queue rồi request thêm ngay, Subscriber có thể nhận dữ liệu nhanh hơn worker xử lý. Khi đó queue worker phải bounded và Subscriber chỉ request thêm khi còn capacity. Nếu queue không giới hạn, việc request thêm ngay sẽ phá lợi ích backpressure.

### Thứ tự

Với một subscription, Publisher phát các onNext theo thứ tự tín hiệu đã thiết lập. Nhưng nếu Subscriber chuyển từng item sang nhiều worker chạy song song, thứ tự hoàn thành công việc có thể khác thứ tự onNext. Nếu cần giữ thứ tự output, phải xử lý tuần tự hoặc dùng sequence/reorder buffer.

## 6. onError: tín hiệu kết thúc do lỗi

`onError(Throwable)` thông báo Publisher không thể tiếp tục phát dữ liệu theo contract. Đây là terminal signal.

~~~mermaid
flowchart TD
    P["Publisher processing"] --> D{"Outcome"}
    D -->|"Success item"| N["onNext(item)"]
    D -->|"Terminal failure"| E["onError(error)"]
    N --> P
    E --> T["Subscription terminated"]
~~~

Sau onError:

- Không được gửi thêm onNext.
- Không được gửi onComplete.
- Subscription đó đã kết thúc.
- Muốn thử lại, ứng dụng thường tạo một subscription/operation mới theo retry policy.

### onError khác lỗi xử lý trong Subscriber

onError là lỗi do Publisher phát ra. Nếu code bên trong Subscriber.onNext ném exception, đó là lỗi từ phía consumer callback và không nên giả định Publisher sẽ tự chuyển exception đó thành onError.

Subscriber nên tự bắt lỗi xử lý:

1. Ghi nhận error với event ID/correlation ID phù hợp.
2. Cancel subscription nếu không thể tiếp tục an toàn.
3. Route item lỗi sang error handler hoặc DLQ theo contract.
4. Không request thêm nếu worker hoặc error path đã đầy.

### Retry không nằm trong bốn signal

Flow API không định nghĩa retry operator. Retry là policy ở tầng ứng dụng hoặc thư viện stream. Khi retry một Publisher, cần quyết định tạo subscription mới, replay từ đâu, giữ event identity thế nào và tránh lặp side effect ra sao.

Không retry lỗi permanent như schema invalid theo cách vô hạn. Với transient error, dùng max attempts, deadline, backoff và jitter.

## 7. onComplete: tín hiệu kết thúc bình thường

`onComplete()` thông báo Publisher đã kết thúc phát dữ liệu bình thường. Đây cũng là terminal signal.

Sau onComplete:

- Không có thêm onNext.
- Không có onError tiếp theo trên cùng subscription.
- Subscriber có thể flush batch hoặc hoàn tất báo cáo.
- Tài nguyên gắn với subscription nên được giải phóng.

### Completion không phụ thuộc demand

Terminal signals như onComplete và onError không tiêu thụ demand. Publisher có thể gửi terminal signal khi demand bằng 0, miễn là protocol và thứ tự tín hiệu được giữ đúng.

### Empty stream

Một Publisher không có phần tử vẫn phải gọi onSubscribe rồi onComplete. Subscriber không cần request phần tử để nhận tín hiệu hoàn thành.

### Completion khác idle

Không nhận được onNext trong một khoảng thời gian không có nghĩa stream đã hoàn tất. Stream có thể chỉ đang idle hoặc chờ dữ liệu. Chỉ onComplete mới biểu thị kết thúc bình thường của subscription.

## 8. cancel(): yêu cầu hủy subscription

Subscriber gọi `subscription.cancel()` khi không còn muốn nhận dữ liệu:

- Người dùng dừng job.
- Deadline hết.
- Một nhánh khác làm kết quả không còn cần thiết.
- Subscriber không còn capacity hoặc resource.
- Ứng dụng đóng pipeline.

Cancellation là yêu cầu một chiều từ Subscriber tới Publisher. Nó không phải onComplete và không phải onError.

### Cancellation không phải terminal callback

Sau cancel, Subscriber không nên chờ onComplete hoặc onError để xác nhận cancellation. Publisher phải ngừng phát tín hiệu trong thời gian hợp lý theo protocol, nhưng signal đã được xếp lịch hoặc đang in-flight có thể tạo race với lời gọi cancel. Subscriber cần chịu được trường hợp callback đang diễn ra tại thời điểm hủy và không bắt đầu side effect mới sau khi cancellation đã được quan sát.

### Cancellation và side effect

Cancel không rollback side effect đã commit. Nếu Publisher đang gọi database, gửi request hoặc ghi file, client bên dưới phải hỗ trợ hủy hoặc timeout. Nếu kết quả commit chưa rõ, dùng idempotency key và recovery để tránh duplicate.

### Cleanup

Khi cancel, Subscriber/Publisher cần giải phóng:

- Subscription và registration.
- Buffer không còn dùng.
- Timer và scheduled task.
- Network request có hỗ trợ cancellation.
- Resource hoặc state tạm thời.

Cleanup phải an toàn khi được gọi nhiều lần và không chặn thread signal trong thời gian dài.

## 9. Protocol rules và các invariant quan trọng

| Quy tắc | Ý nghĩa |
|---|---|
| onSubscribe trước các signal khác | Subscriber nhận Subscription trước khi có dữ liệu hoặc terminal signal |
| Một onSubscribe cho mỗi subscription | Không thiết lập nhiều lần trên cùng quan hệ |
| onNext không vượt demand | Publisher tuân thủ request(n) |
| onError/onComplete là terminal | Chỉ một terminal outcome cho subscription |
| Không onNext sau terminal | Stream đã kết thúc |
| Signals được tuần tự hóa | Không gọi đồng thời signal trên cùng Subscriber |
| request(n) phải dương | n <= 0 là lỗi protocol |
| cancel là best-effort | Không giả định operation bên dưới dừng tức thì |

### Một terminal signal duy nhất

~~~text
Valid:
  onSubscribe
  onNext(A)
  onNext(B)
  onComplete

Valid:
  onSubscribe
  onNext(A)
  onError(exception)

Invalid:
  onSubscribe
  onComplete
  onNext(A)
~~~

Sau terminal signal, Publisher không được phát thêm signal cho subscription đó.

### Subscriber callback không nên ném lỗi ra ngoài

Subscriber nên tự xử lý exception phát sinh trong onNext/onSubscribe. Nếu callback ném exception, đó là vi phạm hành vi mong đợi của Subscriber; không dựa vào việc mọi Publisher đều sẽ xử lý giống nhau. Có thể cancel subscription và chuyển lỗi vào application error channel.

## 10. SubmissionPublisher trong Java 17

`SubmissionPublisher<T>` là một implementation của `Flow.Publisher<T>` trong JDK. Nó phát dữ liệu bất đồng bộ tới các Subscriber bằng một Executor và buffer riêng cho mỗi Subscriber.

Ví dụ khởi tạo:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
SubmissionPublisher<String> publisher =
    new SubmissionPublisher<>(executor, 32);
~~~

Các thao tác thường dùng:

- `subscribe(subscriber)`: đăng ký Subscriber.
- `submit(item)`: phát item tới các Subscriber hiện tại; có thể block khi buffer của Subscriber bị đầy.
- `offer(item, timeout, unit, onDrop)`: thử phát với thời gian chờ và drop handler.
- `close()`: kết thúc bình thường, gửi onComplete sau các item đã submit.
- `closeExceptionally(error)`: kết thúc do lỗi, gửi onError.

SubmissionPublisher không phải message broker bền vững. Item chỉ được phát tới các Subscriber đang đăng ký; nó không lưu lịch sử để Subscriber đến sau replay dữ liệu cũ.

### Buffer và slow subscriber

Mỗi Subscriber có buffer riêng. Nếu một Subscriber tiêu thụ chậm, buffer của nó có thể đầy và ảnh hưởng tới submit/offer theo policy. Với nhiều Subscriber, cần theo dõi lag và quyết định có cho phép drop hay không.

Không dùng `offer` với drop handler để âm thầm bỏ dữ liệu nghiệp vụ quan trọng. Nếu không được phép mất event, cần backpressure hoặc durable source để replay.

### close và closeExceptionally

- `close` biểu thị nguồn kết thúc bình thường.
- `closeExceptionally` biểu thị nguồn kết thúc do lỗi.
- Sau khi Publisher đã đóng, không tiếp tục submit dữ liệu mới.
- Subscriber nhận terminal signal sau khi các item đã được xếp trước đó được xử lý theo semantics của publisher.

Ví dụ kết thúc bằng lỗi:

~~~java
publisher.submit("record-1");
publisher.closeExceptionally(
    new IllegalStateException("upstream source failed")
);
~~~

Subscriber nhận các item đã được submit trước đó theo thứ tự, sau đó nhận onError thay cho onComplete. Nếu nguồn chỉ kết thúc bình thường, gọi close để Subscriber nhận onComplete.

## 11. Java 17: Subscriber yêu cầu từng phần tử

Ví dụ sau phát 10 số nguyên bằng SubmissionPublisher. Subscriber request một phần tử ban đầu, rồi request thêm một phần tử sau mỗi onNext. CompletableFuture báo cho main thread khi Subscriber nhận onComplete hoặc onError.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowSignalsDemo {
    static final class OneByOneSubscriber
            implements Flow.Subscriber<Integer> {

        private final CompletableFuture<Void> completion;
        private Flow.Subscription subscription;

        OneByOneSubscriber(CompletableFuture<Void> completion) {
            this.completion = completion;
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
        public void onNext(Integer item) {
            try {
                System.out.println("onNext: " + item);
                // Chỉ yêu cầu phần tử tiếp theo sau khi xử lý xong item này.
                subscription.request(1);
            } catch (RuntimeException error) {
                subscription.cancel();
                completion.completeExceptionally(error);
            }
        }

        @Override
        public void onError(Throwable error) {
            completion.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            System.out.println("onComplete");
            completion.complete(null);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CompletableFuture<Void> completion = new CompletableFuture<>();

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(executor, 8)) {

            publisher.subscribe(new OneByOneSubscriber(completion));

            for (int value = 1; value <= 10; value++) {
                publisher.submit(value);
            }

            publisher.close();
            completion.get(5, TimeUnit.SECONDS);
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

### Trình tự quan sát

1. Ứng dụng subscribe Subscriber.
2. SubmissionPublisher gọi onSubscribe bất đồng bộ qua executor.
3. Subscriber request(1).
4. Publisher gửi onNext(1).
5. Subscriber xử lý xong và request(1) tiếp.
6. Các phần tử tiếp theo được phát theo demand.
7. Ứng dụng close Publisher sau khi submit đủ 10 phần tử.
8. Sau khi các phần tử đã submit được xử lý, Subscriber nhận onComplete.

Thứ tự log onNext của một Subscriber tuân theo thứ tự phát của subscription. Thời điểm callback chạy là bất đồng bộ, nên không nên giả định nó chạy trên main thread.

### Vì sao dùng CompletableFuture completion?

SubmissionPublisher phát signal trên executor. Nếu main kết thúc ngay sau close, ứng dụng có thể thoát trước khi quan sát callback. Completion future trong ví dụ cho phép main chờ terminal signal với timeout hữu hạn.

### Giới hạn của ví dụ

- Dữ liệu nằm trong memory; process crash có thể làm mất item chưa được xử lý.
- Ví dụ không có source offset hoặc checkpoint.
- Subscriber xử lý đơn giản và request từng phần tử; workload thật cần chọn batch size phù hợp.
- Nếu xử lý onNext cần I/O, callback có thể giữ worker executor; nên chuyển công việc sang worker queue bounded hoặc dùng publisher/processor phù hợp.
- cancel không tự bảo đảm dừng mọi operation bên dưới.

## 12. Xây dựng Processor và truyền demand

Processor nằm giữa upstream và downstream:

~~~mermaid
flowchart LR
    U["Upstream Publisher<T>"] --> P["Processor<T,R>"]
    P --> D["Downstream Subscriber<R>"]
    D -->|"request(n)"| P
    P -->|"request upstream"| U
~~~

Ví dụ Processor có thể nhận Order, lọc order hợp lệ rồi phát ValidOrder. Khi downstream request 10 phần tử, Processor cần đảm bảo có đủ capacity và chỉ yêu cầu upstream lượng dữ liệu phù hợp.

### Processor phải phối hợp hai phía

- Lưu Subscription upstream trong onSubscribe.
- Cung cấp Subscription downstream khi downstream subscribe.
- Nhận demand downstream.
- Không phát vượt demand downstream.
- Yêu cầu upstream vừa đủ để lấp buffer và đáp ứng demand.
- Chuyển onError/onComplete từ upstream sang downstream đúng một lần.
- Xử lý cancel downstream bằng cách dừng yêu cầu upstream và cleanup.

### Vì sao Processor khó hơn một map function?

Processor có thể cần buffer khi upstream nhanh hơn downstream, cần quản lý nhiều Subscriber, và cần xử lý race giữa request, cancel, error và completion. Một implementation tự viết phải tuân thủ đầy đủ protocol; trong ứng dụng production thường nên dùng implementation đã được kiểm thử từ thư viện stream.

## 13. Kiểm thử signal protocol

Không chỉ kiểm tra giá trị onNext. Cần kiểm tra cả thứ tự signal và demand.

### Test cases

1. Publisher gọi onSubscribe đúng một lần trước mọi signal khác.
2. Subscriber chưa request thì không nhận onNext.
3. request(3) cho phép tối đa ba onNext trước khi có demand mới.
4. request(0) hoặc request số âm dẫn tới onError IllegalArgumentException.
5. onComplete chỉ xảy ra một lần và không có onNext sau đó.
6. onError chỉ xảy ra một lần và không có onComplete sau đó.
7. Empty publisher vẫn gửi onSubscribe rồi onComplete.
8. cancel ngăn việc tiếp tục phát theo khả năng protocol.
9. Một Subscriber chậm không được làm vượt demand của Subscriber khác.
10. SubmissionPublisher.close gửi onComplete sau các item đã submit.
11. closeExceptionally kết thúc bằng onError.
12. Callback lỗi được xử lý bởi Subscriber policy và không làm mất record âm thầm.

### Invariant

- onSubscribe luôn đứng trước onNext/onError/onComplete.
- Số onNext không vượt demand tích lũy.
- onError và onComplete loại trừ lẫn nhau.
- Không có onNext sau terminal signal.
- Subscriber chỉ request thêm khi có capacity xử lý.
- Cancellation không được nhầm thành completion.
- Buffer có giới hạn hoặc có overflow policy rõ ràng.
- Error path có thể quan sát và phục hồi theo contract.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không gọi request | Subscriber không nhận onNext | Request trong onSubscribe |
| Request Long.MAX_VALUE mặc định | Mất kiểm soát demand | Request theo batch/capacity |
| Nghĩ request(n) là queue capacity | Sizing buffer sai | Phân biệt demand và buffer |
| Request 0 để pause | Vi phạm protocol | Ngừng request thêm |
| Gọi onNext vượt demand | Publisher vi phạm protocol | Theo dõi demand chính xác |
| Gửi onComplete rồi onNext | Terminal protocol bị phá | Không phát sau terminal |
| Xem cancel là onComplete | Cleanup và completion bị nhầm | Quản lý cancellation riêng |
| Nghĩ cancel dừng I/O tức thì | Request vẫn chạy hoặc commit | Client cancellation và timeout |
| Ném exception từ onNext | Subscriber xử lý không kiểm soát | Catch, cancel và route error |
| Dùng offer rồi bỏ item không ghi nhận | Mất dữ liệu | Drop handler có metric hoặc durable replay |
| Dùng SubmissionPublisher như broker | Mất backlog khi process crash | Durable log/broker |
| Processor không truyền demand | Buffer tăng hoặc stream bị dừng | Demand propagation và bounded buffer |

## 15. Bài tập vận dụng

### Bài 1 — Đọc protocol

Viết trình tự signal hợp lệ cho một Publisher phát hai phần tử rồi hoàn tất. Giải thích vì sao onSubscribe phải xuất hiện đầu tiên.

### Bài 2 — Demand tích lũy

Subscriber gọi request(3), nhận hai onNext, rồi request(4). Publisher còn được phép phát tối đa bao nhiêu onNext trước khi cần demand mới?

### Bài 3 — Terminal signal

Một Publisher gửi onError rồi onComplete. Đây có phải protocol hợp lệ không? Mô tả terminal state đúng.

### Bài 4 — Backpressure

Consumer xử lý 100 phần tử/giây, Publisher có thể phát 1.000 phần tử/giây. Thiết kế request batch và buffer capacity để tránh backlog vô hạn.

### Bài 5 — Subscriber chậm

SubmissionPublisher có ba Subscriber, một Subscriber xử lý chậm hơn hai Subscriber còn lại. Phân tích ảnh hưởng của buffer riêng, submit và offer/drop handler.

### Bài 6 — Cancellation

Subscriber cancel khi Publisher đang thực hiện I/O. Vì sao cancel không bảo đảm I/O đã dừng? Thiết kế timeout và cancellation token.

### Bài 7 — Processor

Thiết kế Processor nhận OrderEvent và phát ValidOrder. Mô tả cách truyền demand downstream về upstream và cách route validation failure.

### Bài 8 — Kiểm thử

Thiết kế test cho onSubscribe, request(0), demand overflow, onError, onComplete, cancel và callback xử lý exception.

### Checklist trước khi triển khai Flow Subscriber

- Subscriber nhận onSubscribe trước mọi signal khác chưa?
- Subscription được lưu và cancel đúng lifecycle chưa?
- Demand ban đầu có phù hợp capacity xử lý không?
- Mỗi onNext có cập nhật demand theo tiến độ thực tế không?
- Publisher có tuân thủ demand và không phát sau terminal không?
- onError và onComplete có được xem là terminal loại trừ nhau không?
- Cancellation có policy riêng và không bị hiểu là completion không?
- Callback có tránh block lâu hoặc ném exception không kiểm soát không?
- Buffer, executor và concurrency có giới hạn không?
- Error, retry và replay có event identity và durable source không?
- Processor có truyền demand và terminal signals đúng cả hai phía không?
- Metrics có theo dõi demand, lag, buffer, error và cancellation không?

Flow API biến giao tiếp giữa Publisher và Subscriber thành một protocol tường minh. onSubscribe thiết lập quan hệ, request biểu diễn demand, onNext chuyển dữ liệu, onError/onComplete kết thúc stream và cancel yêu cầu dừng. Khi Subscriber chỉ request theo capacity thực tế, Publisher tuân thủ demand và các terminal signal được xử lý đúng, graph bất đồng bộ có thể điều tiết tải mà không làm mất ranh giới lỗi và vòng đời của stream.
