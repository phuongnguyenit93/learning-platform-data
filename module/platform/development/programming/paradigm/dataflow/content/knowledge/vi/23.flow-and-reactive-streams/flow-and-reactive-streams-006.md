# Quản lý tuần tự tín hiệu khi có nhiều luồng thực thi

Trong một dataflow chạy đồng thời, nhiều producer có thể tạo dữ liệu cùng lúc, nhiều operator có thể xử lý các phần dữ liệu trên những worker khác nhau và subscriber có thể yêu cầu thêm dữ liệu trong khi đang nhận callback. Nếu các tín hiệu đi tới cùng một subscriber chồng lấn hoặc sai thứ tự, subscriber có thể cập nhật state không nhất quán, xử lý terminal signal quá sớm hoặc phát sinh race condition.

Reactive Streams đặt ra một hợp đồng quan trọng: **các tín hiệu gửi tới cùng một subscriber phải được tuần tự hóa**. Điều này không có nghĩa toàn bộ hệ thống chỉ được chạy một thread. Nhiều producer và nhiều subscriber vẫn có thể hoạt động song song; publisher phải điều phối sao cho một subscriber không nhận các callback tín hiệu đồng thời. Khi nhiều producer cùng phát dữ liệu, publisher còn phải xác định thứ tự tiếp nhận và bảo toàn thứ tự phát đã cam kết.

Java Flow cung cấp các interface Publisher, Subscriber, Subscription và Processor để mô hình hóa hợp đồng này. Bài thuộc chương **Flow và Reactive Streams** của module DATAFLOW_PROGRAMMING, tập trung vào signal serialization, concurrent producers, demand, cancellation, ordering, SubmissionPublisher, hàng đợi MPSC và cách kiểm thử callback không chồng lấn trong Java 17.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao tín hiệu tới một Subscriber phải được tuần tự hóa.
2. Phân biệt tuần tự hóa callback với việc chạy toàn bộ pipeline trên một thread.
3. Mô tả vòng đời onSubscribe, onNext, onError và onComplete.
4. Phân biệt thứ tự tín hiệu với thứ tự nghiệp vụ giữa các producer đồng thời.
5. Hiểu quan hệ happens-before giữa các callback của cùng subscriber.
6. Giải thích vai trò của request, demand và cancel.
7. Dùng SubmissionPublisher để nhận dữ liệu từ nhiều producer an toàn.
8. Thiết kế serial drain loop cho một publisher hoặc processor tùy chỉnh.
9. Tránh gọi callback khi đang giữ lock và xử lý reentrant request.
10. Kiểm soát buffer, backpressure, overflow và cancellation.
11. Kiểm thử việc không có hai onNext chạy đồng thời.
12. Quan sát queue lag, demand, callback duration và dropped signal trong production.

## 2. Vì sao cần tuần tự hóa tín hiệu?

Giả sử hai thread cùng gọi onNext trên một subscriber. Subscriber đang cập nhật một bộ đếm, ghi dữ liệu vào state hoặc phát một sự kiện terminal. Nếu hai callback chồng lấn, thao tác của chúng có thể xen kẽ và làm sai trạng thái.

Ví dụ, subscriber giữ một biến currentBalance. Hai callback đồng thời cùng đọc 100, một callback cộng 10, callback kia trừ 20. Nếu không có đồng bộ đúng, kết quả có thể mất một cập nhật hoặc phản ánh thứ tự không xác định.

Reactive Streams yêu cầu các tín hiệu gửi tới một subscriber phải được tuần tự hóa: callback trước phải hoàn tất theo quan hệ happens-before trước khi callback tín hiệu tiếp theo được quan sát. Các tín hiệu có thể được gọi trên những thread khác nhau theo thời gian; hợp đồng yêu cầu không chồng lấn và có quan hệ thứ tự bộ nhớ, không bắt buộc mọi callback dùng cùng một thread.

~~~mermaid
flowchart TD
    P1["Producer A"] --> Q["Publisher signal queue"]
    P2["Producer B"] --> Q
    P3["Producer C"] --> Q
    Q --> D["Serialized delivery"]
    D --> S["One Subscriber"]
    S --> N1["onNext event 1"]
    N1 --> N2["onNext event 2"]
    N2 --> N3["onNext event 3"]
    N3 --> T["onComplete / onError"]
~~~

Nhiều producer có thể cùng tạo dữ liệu. Publisher nhận dữ liệu và sắp xếp việc phát tín hiệu. Tại mỗi subscriber, callback được gọi tuần tự theo thứ tự publisher đã xác lập.

### 2.1. Tuần tự hóa không có nghĩa toàn hệ thống tuần tự

Một hệ thống có thể đồng thời:
- Nhận dữ liệu từ nhiều socket.
- Tính toán trên nhiều worker.
- Phát dữ liệu tới nhiều subscriber.
- Ghi output của các nhánh độc lập.

Publisher chỉ cần bảo đảm contract tín hiệu cho từng subscriber. Subscriber A và subscriber B có thể được xử lý đồng thời. Với cùng subscriber A, các callback onNext/onError/onComplete không được chồng lấn.

### 2.2. Tuần tự hóa callback không tự tuần tự hóa công việc được khởi chạy bên trong callback

Một onNext có thể nhận event rồi khởi chạy tác vụ bất đồng bộ và trả về ngay. Callback tiếp theo có thể được gọi trước khi tác vụ bất đồng bộ của callback trước hoàn tất.

Do đó, cần phân biệt:
- **Signal order:** thứ tự callback subscriber nhận.
- **Processing completion order:** thứ tự công việc bất đồng bộ được khởi chạy từ callback hoàn tất.
- **Business order:** thứ tự nghiệp vụ mà dữ liệu cần tuân theo.

Nếu downstream cần xử lý xong event trước rồi mới xử lý event sau, chỉ tuần tự hóa callback là chưa đủ. Subscriber phải giữ chuỗi CompletionStage, dùng hàng đợi xử lý tuần tự hoặc đánh số sequence và reorder kết quả.

## 3. Hợp đồng tín hiệu của Flow

Java Flow được đưa vào JDK từ Java 9 và tương thích với mô hình Reactive Streams. Các thành phần chính:

| Interface | Vai trò |
| --- | --- |
| Flow.Publisher<T> | Phát các phần tử tới subscriber |
| Flow.Subscriber<T> | Nhận tín hiệu và quyết định demand |
| Flow.Subscription | Kết nối publisher/subscriber, hỗ trợ request và cancel |
| Flow.Processor<T,R> | Vừa là Subscriber<T>, vừa là Publisher<R> |

Vòng đời thông thường:

1. Subscriber nhận onSubscribe(subscription).
2. Subscriber gọi request(n) để yêu cầu dữ liệu.
3. Publisher phát zero hoặc nhiều onNext(item), trong giới hạn demand.
4. Kết thúc bằng tối đa một tín hiệu onError(error) hoặc onComplete().
5. Sau terminal signal, không có tín hiệu tiếp theo.

~~~mermaid
stateDiagram-v2
    [*] --> Subscribed: onSubscribe
    Subscribed --> Active: request(n)
    Active --> Active: onNext(item)
    Active --> Completed: onComplete
    Active --> Failed: onError
    Subscribed --> Completed: onComplete
    Subscribed --> Failed: onError
    Completed --> [*]
    Failed --> [*]
~~~

### 3.1. onSubscribe phải đến trước

Publisher gọi onSubscribe trước mọi tín hiệu khác của subscription đó. Subscriber nhận Subscription và thường gọi request để cấp demand.

Không được gọi onNext trước onSubscribe. Subscriber cũng cần xử lý trường hợp subscription không được chấp nhận hoặc subscriber đã có subscription khác theo contract của ứng dụng.

### 3.2. onNext và terminal signal

onNext mang một phần tử dữ liệu. onError và onComplete là terminal signal:
- onError kết thúc stream bằng lỗi.
- onComplete kết thúc stream bình thường.
- Chỉ một terminal signal được phát cho một subscription.
- Không phát onNext sau terminal signal.

Terminal signal không tiêu thụ demand như onNext. Publisher vẫn phải tuần tự hóa terminal signal với những callback khác và tuân thủ thứ tự dữ liệu đã chấp nhận.

### 3.3. Không phát null

Flow không cho phép null làm item hoặc các tham số tín hiệu. Dùng Optional, một kiểu kết quả có trạng thái hoặc event biểu diễn rõ giá trị vắng mặt thay vì phát null.

## 4. Serial signal và happens-before

Reactive Streams yêu cầu các tín hiệu tới một subscriber được phát tuần tự. Nếu onNext thứ nhất kết thúc trước onNext thứ hai bắt đầu, các thao tác trước đó trong callback đầu có quan hệ happens-before với callback sau theo contract.

Điều này giúp subscriber quan sát state đã cập nhật ở callback trước mà không phải tự khóa mọi field chỉ để bảo đảm thứ tự callback.

Tuy nhiên, không nên hiểu điều này là mọi object được gửi qua stream tự động immutable hoặc an toàn khi producer tiếp tục sửa nó.

Ví dụ không an toàn:

~~~java
MutableOrder order = new MutableOrder("O-1");
publisher.submit(order);
order.setAmount(5000);
~~~

Producer gửi tham chiếu tới object rồi sửa object sau đó. Subscriber có thể đọc giá trị đã thay đổi, tùy thời điểm. Signal serialization không bảo vệ object khỏi mutation từ producer.

Nên:
- Phát immutable record.
- Tạo snapshot/defensive copy trước khi publish.
- Không sửa payload sau khi gửi.
- Nếu payload chứa buffer hoặc resource có ownership, quy định rõ thời điểm chuyển quyền và giải phóng.

### 4.1. Callback có thể đổi thread

Một publisher dùng executor nhiều thread có thể thực hiện các callback liên tiếp trên các worker khác nhau, miễn là chúng không chồng lấn và quan hệ thứ tự được bảo đảm.

Không lưu giả định rằng subscriber luôn chạy trên một thread cụ thể trừ khi executor hoặc API của publisher cam kết điều đó. Nếu cần thread affinity cho một subscriber, dùng executor một thread hoặc scheduler chuyên biệt.

## 5. Nhiều producer cùng phát dữ liệu

Khi nhiều producer cùng gọi submit hoặc gửi item vào một fan-in stage, có hai câu hỏi riêng:

1. Publisher có thread-safe khi nhận các lời gọi đồng thời không?
2. Thứ tự các item được xác định theo quy tắc nào?

Một publisher thread-safe có thể chấp nhận lời gọi từ nhiều thread mà không làm hỏng nội bộ. Nhưng thứ tự giữa hai lời gọi xảy ra đồng thời không tự động là thứ tự nghiệp vụ mà ứng dụng mong muốn.

Ví dụ:
- Producer A tạo event sequence 10.
- Producer B tạo event sequence 11.
- B có thể submit trước A do lịch CPU hoặc network.
- Subscriber nhận thứ tự tiếp nhận của publisher, không nhất thiết nhận sequence tăng dần.

### 5.1. Thứ tự tiếp nhận và thứ tự nghiệp vụ

Nếu thứ tự không quan trọng, publisher có thể chọn thứ tự tiếp nhận nhất quán và subscriber xử lý theo thứ tự đó.

Nếu cần thứ tự theo key hoặc sequence:
- Gắn sequence number vào event.
- Partition theo key để một key có một luồng thứ tự.
- Dùng sequencer hoặc reorder buffer.
- Chỉ phát event kế tiếp khi sequence cần thiết đã có.
- Đặt timeout/gap policy nếu event bị thiếu.

Không thể suy ra thứ tự toàn cục từ timestamp của các producer nếu đồng hồ không đồng bộ hoặc event có thể đến trễ.

### 5.2. Fan-in phải có chủ sở hữu thứ tự

Nếu nhiều nguồn cần hợp thành một stream, hãy dùng merge operator hoặc một publisher chịu trách nhiệm fan-in. Thành phần này phải quy định:
- Thứ tự tiếp nhận.
- Chính sách buffer.
- Backpressure tới từng upstream.
- Xử lý lỗi của một upstream.
- Hành vi khi tất cả upstream hoàn tất.
- Cancellation lan truyền tới các nguồn.

Không nối nhiều producer vào một Subscriber tùy tiện rồi hy vọng callback tự tuần tự hóa. Chính Publisher/Processor hoặc merge stage phải thực hiện contract đó.

## 6. Flow.Subscription và demand

Backpressure trong Flow được biểu diễn qua request(n). Subscriber báo cho publisher biết nó sẵn sàng nhận thêm bao nhiêu item.

- request(1): yêu cầu thêm một item.
- request(64): yêu cầu tối đa 64 item chưa được giao.
- request(Long.MAX_VALUE): thường được hiểu là demand không giới hạn thực tế.
- request(0) hoặc số âm: vi phạm contract; publisher phải kết thúc subscription bằng onError với IllegalArgumentException.

Publisher không được phát onNext vượt quá demand đã được cấp.

### 6.1. Demand cộng dồn

Nhiều lần request được cộng dồn. Bộ đếm demand cần tránh overflow; nếu tổng vượt Long.MAX_VALUE, cách biểu diễn phổ biến là bão hòa ở Long.MAX_VALUE để biểu thị unbounded demand.

Một publisher tùy chỉnh phải xử lý request đồng thời từ nhiều thread bằng atomic counter hoặc cơ chế đồng bộ tương đương.

### 6.2. request có thể được gọi trong onNext

Subscriber thường yêu cầu thêm item sau khi xử lý item hiện tại:

~~~java
@Override
public void onNext(Event event) {
    process(event);
    subscription.request(1);
}
~~~

Publisher phải chịu được request được gọi từ bên trong callback. Nếu implementation phát onNext đệ quy ngay trong request, stack có thể tăng không giới hạn hoặc callback bị lồng nhau. Một drain loop tuần tự giúp tránh kiểu reentrancy đó.

### 6.3. Demand không phải giới hạn bộ nhớ duy nhất

Publisher có thể nhận item từ producer trước khi subscriber yêu cầu. Nếu giữ chúng trong buffer, buffer phải có giới hạn. Demand kiểm soát phát dữ liệu tới subscriber; queue/buffer policy kiểm soát lượng dữ liệu đang chờ bên trong publisher.

Cần kết hợp demand, bounded buffer, admission control và chính sách overflow.

## 7. Cancellation và terminal signal

Subscriber gọi Subscription.cancel() khi không còn muốn nhận dữ liệu.

Cancellation:
- Là yêu cầu dừng subscription.
- Nên idempotent; gọi nhiều lần không tạo hiệu ứng phụ.
- Không tiêu thụ demand.
- Phải khiến publisher ngừng phát tín hiệu trong thời gian hợp lý.
- Không nhất thiết dừng ngay một callback đang thực thi hoặc một I/O bên ngoài.

Nếu publisher đang phát onNext khi cancel được gọi từ thread khác, có thể có race với tín hiệu đang bay. Subscriber không nên dựa vào cancel như một hàng rào đồng bộ để kết luận mọi callback và cleanup đã hoàn tất. Nếu cần xác nhận dừng, hãy dùng lifecycle completion riêng.

### 7.1. Cancel khác onComplete

- onComplete: publisher báo nguồn kết thúc bình thường.
- cancel: subscriber yêu cầu ngừng nhận dữ liệu.
- onError: publisher báo stream kết thúc do lỗi.

Sau cancel, không cần đợi onComplete để xem subscription đã kết thúc. Khi cần xác nhận resource được giải phóng, API cần một tín hiệu cleanup riêng.

### 7.2. Lỗi của một item khác lỗi của stream

Nếu một record không hợp lệ nhưng stream vẫn tiếp tục, có thể biểu diễn lỗi đó thành dữ liệu:

~~~java
record ProcessingResult<T>(T value, String error) {}
~~~

Chỉ gọi onError khi subscription không thể tiếp tục theo contract. Nếu mọi lỗi record đều biến thành terminal signal, một event xấu có thể làm dừng toàn bộ pipeline.

## 8. SubmissionPublisher: publisher hỗ trợ nhiều producer

SubmissionPublisher là implementation có sẵn trong JDK, triển khai Flow.Publisher và AutoCloseable. Nó hỗ trợ:
- Nhiều thread submit item.
- Buffer riêng cho subscriber.
- Phát callback bất đồng bộ qua Executor.
- Backpressure khi subscriber xử lý chậm.
- Đóng publisher bình thường hoặc exceptional.

Nó không phải Flow.Processor; nếu cần biến đổi dữ liệu và vừa nhận vừa phát, có thể đặt một operator/processor phía sau SubmissionPublisher.

### 8.1. submit và offer

| Method | Hành vi |
| --- | --- |
| submit(item) | Gửi item; có thể block producer khi buffer subscriber đầy |
| offer(item, handler) | Thử gửi mà không chờ vô hạn; handler quyết định cách xử lý khi item bị drop |

submit hữu ích khi producer có thể chờ và muốn publisher áp dụng backpressure bằng cách làm chậm producer. Không gọi submit trên event loop hoặc thread có SLA latency nghiêm ngặt nếu subscriber có thể chậm.

offer phù hợp khi producer cần giới hạn thời gian chờ, nhưng drop policy phải được định nghĩa. Không được âm thầm bỏ item nghiệp vụ quan trọng.

### 8.2. Executor điều khiển nơi subscriber callback được thực thi

SubmissionPublisher nhận Executor trong constructor. Executor một thread giúp callback của subscriber chạy trên một worker chuyên dụng. Executor nhiều thread vẫn có thể được dùng; SubmissionPublisher phải bảo đảm callback tín hiệu của từng subscriber không chồng lấn.

Các subscriber khác nhau có thể được xử lý đồng thời. Nếu cần thứ tự callback và thread affinity riêng cho từng subscriber, hãy cấu hình executor và kiến trúc subscription tương ứng.

### 8.3. close và closeExceptionally

- close() báo publisher kết thúc bình thường; subscriber nhận onComplete sau khi các item đã được chấp nhận và xử lý theo contract.
- closeExceptionally(error) kết thúc publisher bằng lỗi; subscriber nhận onError.
- Sau khi đóng, không được tiếp tục submit item mới.
- Cần đợi producer hoàn tất trước khi close nếu muốn bảo đảm tất cả item của producer đã được submit.

## 9. Java 17: nhiều producer, một subscriber nhận tín hiệu tuần tự

Ví dụ dùng bốn producer gửi item đồng thời vào SubmissionPublisher. Subscriber yêu cầu từng item một. Executor giao nhận có nhiều worker để minh họa rằng callback vẫn không chồng lấn dù publisher có thể dùng nhiều thread thực thi.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class SerializedFlowSignals {
    static final class StepSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch terminal = new CountDownLatch(1);
        private final AtomicInteger activeCallbacks = new AtomicInteger();
        private final AtomicInteger maxConcurrentCallbacks =
            new AtomicInteger();
        private final AtomicInteger received = new AtomicInteger();

        private volatile Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription incoming) {
            if (subscription != null) {
                incoming.cancel();
                return;
            }

            subscription = incoming;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            int active = activeCallbacks.incrementAndGet();
            maxConcurrentCallbacks.accumulateAndGet(active, Math::max);

            try {
                received.incrementAndGet();
                System.out.printf(
                    "%s received %d%n",
                    Thread.currentThread().getName(),
                    item
                );
            } finally {
                activeCallbacks.decrementAndGet();

                Flow.Subscription current = subscription;
                if (current != null) {
                    current.request(1);
                }
            }
        }

        @Override
        public void onError(Throwable error) {
            error.printStackTrace();
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }

        void awaitTerminal() throws InterruptedException {
            if (!terminal.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Subscriber did not receive a terminal signal"
                );
            }
        }

        int receivedCount() {
            return received.get();
        }

        int maxConcurrentCallbacks() {
            return maxConcurrentCallbacks.get();
        }
    }

    static void shutdown(ExecutorService executor)
            throws InterruptedException {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService deliveryExecutor =
            Executors.newFixedThreadPool(4);
        ExecutorService producerExecutor =
            Executors.newFixedThreadPool(4);

        StepSubscriber subscriber = new StepSubscriber();

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(deliveryExecutor, 32)) {

            publisher.subscribe(subscriber);

            List<CompletableFuture<Void>> producers =
                IntStream.range(0, 4)
                    .mapToObj(producerId ->
                        CompletableFuture.runAsync(() -> {
                            for (int i = 0; i < 25; i++) {
                                int eventId = producerId * 1000 + i;
                                publisher.submit(eventId);
                            }
                        }, producerExecutor)
                    )
                    .toList();

            CompletableFuture.allOf(
                producers.toArray(CompletableFuture[]::new)
            ).join();

            publisher.close();
            subscriber.awaitTerminal();

            if (subscriber.receivedCount() != 100) {
                throw new AssertionError("Unexpected item count");
            }

            if (subscriber.maxConcurrentCallbacks() != 1) {
                throw new AssertionError(
                    "Subscriber callbacks overlapped"
                );
            }

            System.out.println(
                "received=" + subscriber.receivedCount()
                    + ", maxConcurrentOnNext="
                    + subscriber.maxConcurrentCallbacks()
            );
        } finally {
            try {
                shutdown(producerExecutor);
            } finally {
                shutdown(deliveryExecutor);
            }
        }
    }
}
~~~

Kết quả kiểm tra cuối:

~~~text
received=100, maxConcurrentOnNext=1
~~~

Các dòng received có thể xuất hiện theo thứ tự khác nhau giữa các lần chạy vì bốn producer submit đồng thời. Điều được xác minh là subscriber không có hai onNext chạy chồng lấn. Nếu cần thứ tự event theo sequence, phải bổ sung sequencer/reorder policy trước khi xử lý nghiệp vụ.

### 9.1. Vì sao ví dụ không cần synchronized trong onNext?

SubmissionPublisher chịu trách nhiệm tuần tự hóa callback của cùng subscriber. AtomicInteger chỉ đo số callback đang hoạt động để kiểm tra contract trong ví dụ. Nó không phải giải pháp thay thế signal serialization của publisher.

Subscriber vẫn dùng volatile cho subscription để thể hiện rõ việc công bố handle tới callback. Trong một implementation khác, cần dựa vào contract happens-before của publisher và quản lý state subscription đúng cách.

## 10. Mẫu thiết kế cho publisher hoặc processor tùy chỉnh

Nếu tự viết publisher, không nên gọi subscriber.onNext trực tiếp từ mọi producer thread. Cách phổ biến là dùng một hàng đợi nhiều producer, một drain loop tuần tự cho mỗi subscriber.

### 10.1. MPSC queue và work-in-progress counter

MPSC là viết tắt của Multiple Producer, Single Consumer:
- Nhiều producer có thể enqueue signal.
- Một drain worker duy nhất lấy signal ra và gọi callback.
- Atomic work-in-progress counter bảo đảm chỉ một drain loop hoạt động tại một thời điểm.
- Nếu producer enqueue trong lúc drain đang chạy, counter báo cho drain tiếp tục vòng lặp thay vì khởi chạy một callback song song.

~~~mermaid
flowchart TD
    A["Producer A"] --> Q["Concurrent signal queue"]
    B["Producer B"] --> Q
    C["Producer C"] --> Q
    Q --> W["WIP / drain scheduler"]
    W --> D["Single drain loop"]
    D --> N["Check demand and lifecycle"]
    N --> S["Subscriber callback"]
    S --> D
~~~

Một drain loop khái quát:

~~~text
enqueue(signal):
    queue.offer(signal)
    if workInProgress.getAndIncrement() == 0:
        executor.execute(drain)

drain():
    missed = 1
    repeat:
        if cancelled:
            clear queued data
            release owned resources
        else:
            emit queued onNext only while demand is positive
            serialize terminal delivery with prior signals

        missed = workInProgress.addAndGet(-missed)
    until missed == 0
~~~

Đây là pseudocode mô tả thuật toán, không phải implementation hoàn chỉnh. Code production còn phải xử lý overflow, executor rejection, lỗi callback, request đồng thời, terminal race, cleanup và memory visibility.

### 10.2. Demand counter

Publisher phải cập nhật demand an toàn khi nhiều thread gọi request. Với demand hữu hạn:
- Cộng demand bằng atomic update.
- Saturate ở Long.MAX_VALUE khi cộng bị overflow.
- Chỉ phát onNext khi demand lớn hơn zero.
- Trừ demand trước hoặc tại thời điểm phát theo một quy tắc không cho phép phát vượt số lượng đã yêu cầu.

Terminal signal không tiêu thụ demand, nhưng phải được tuần tự hóa và không được vượt qua các callback dữ liệu đã phát.

### 10.3. Gọi callback bên ngoài lock

Không giữ synchronized lock trong lúc gọi subscriber.onNext:
- Subscriber có thể gọi request hoặc cancel ngay trong callback.
- Callback có thể gọi code bên ngoài và tái nhập publisher.
- Một callback chậm sẽ giữ lock và chặn producer/request khác.
- Lock lồng nhau giữa subscriber và publisher có thể tạo deadlock.

Hãy lấy signal/state cần thiết trong vùng đồng bộ ngắn, sau đó gọi callback bên ngoài lock. Drain loop bảo đảm chỉ một thread thực hiện callback tại một thời điểm.

### 10.4. Reentrant request

Subscriber có thể gọi request(1) ngay trong onNext. Nếu publisher phát item tiếp theo trực tiếp trong request, callback mới có thể lồng vào callback hiện tại.

Drain loop tránh việc này: request chỉ cập nhật demand và đánh thức drain. Drain tiếp tục phát item tiếp theo sau khi callback hiện tại đã trả về.

## 11. Processor và nhiều upstream

Flow.Processor vừa nhận tín hiệu từ upstream vừa phát tín hiệu downstream. Nó phải tuân thủ hợp đồng cả hai phía.

Khi có nhiều nguồn đầu vào, cần một fan-in stage:
- Quản lý subscription của từng upstream.
- Cấp demand cho từng upstream.
- Đưa item vào hàng đợi chung hoặc partition queue.
- Xác định thứ tự merge.
- Tuần tự hóa tín hiệu phát tới mỗi downstream subscriber.
- Xử lý lỗi và cancellation của từng nguồn theo policy.

Không nên cho nhiều producer gọi trực tiếp processor.onNext đồng thời nếu processor không có cơ chế serialization. Một processor tùy chỉnh có thể nhận từ một upstream theo Flow contract, rồi tự dùng worker nội bộ để xử lý song song và phát output tuần tự.

### 11.1. Một downstream có thể nhận output từ nhiều worker

Operator có thể phân chia item sang nhiều worker để tính toán song song. Khi kết quả quay về:
- Nếu không cần thứ tự, có thể phát theo thứ tự hoàn tất nhưng vẫn phải serialize callback.
- Nếu cần thứ tự đầu vào, gắn sequence number và reorder kết quả.
- Nếu cần thứ tự theo key, partition theo key và serialize trong từng partition.
- Nếu một worker lỗi, xác định lỗi đó làm fail toàn processor hay chỉ nhánh tương ứng.

Signal serialization chỉ bảo vệ cách gọi callback; nó không quyết định semantics reorder của ứng dụng.

## 12. Backpressure khi subscriber chậm

Một subscriber chậm có thể làm buffer tăng. Nếu publisher không giới hạn buffer, hệ thống có thể dùng hết heap.

Các chính sách phổ biến:

| Chính sách | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| Bounded buffer + block | Producer chờ khi buffer đầy | Có thể làm chậm producer |
| Bounded buffer + reject | Từ chối item mới | Caller có thể retry hoặc báo overload |
| Drop newest | Bỏ item mới khi đầy | Dữ liệu mới ít quan trọng hơn |
| Drop oldest | Bỏ item cũ để giữ dữ liệu mới | Dashboard/telemetry chỉ cần trạng thái gần nhất |
| Latest-value | Giữ giá trị mới nhất theo key | State snapshot hoặc UI |
| Spill to disk | Đưa dữ liệu chờ ra storage bền | Cần chịu tải lớn và có replay |

Không có policy đúng cho mọi stream. Với giao dịch tài chính, drop có thể không chấp nhận được. Với telemetry, drop một số mẫu có thể hợp lý nếu có metric đếm số mẫu bị bỏ.

### 12.1. submit có thể block producer

SubmissionPublisher.submit có thể chờ khi subscriber buffer đầy. Vì vậy, gọi submit từ event loop có thể làm event loop bị chặn. Cần xem xét thread gọi submit và thời gian chờ tối đa.

### 12.2. offer cần drop policy rõ ràng

SubmissionPublisher.offer cho phép thử gửi và nhận callback xử lý khi item bị drop. Ghi metric cho drop và xác định caller có retry hay không. Không dùng drop handler chỉ để che giấu overload.

### 12.3. Buffer capacity không thay thế demand

Buffer lớn hơn chỉ trì hoãn thời điểm đầy. Nếu tốc độ producer lâu dài cao hơn tốc độ consumer, queue vẫn tăng cho tới khi chạm giới hạn. Cần giải quyết chênh lệch throughput bằng backpressure, scale, batching, drop policy hoặc durable storage.

## 13. Ordering và sequence number

Khi nhiều producer phát event đồng thời, publisher có thể tuần tự hóa theo thứ tự nhận được. Điều này không tự tạo ra thứ tự nghiệp vụ.

Nếu yêu cầu event theo sequence:
- Mỗi partition hoặc producer có sequence riêng.
- Subscriber giữ expectedSequence.
- Event đến sớm hơn expectedSequence được buffer.
- Khi event đúng sequence xuất hiện, phát event đó và các event tiếp theo đã có.
- Nếu thiếu sequence quá lâu, áp dụng timeout, retry hoặc dead-letter policy.

Không nên tạo một sequence toàn cục bằng AtomicLong nếu sequence đó trở thành bottleneck không cần thiết. Có thể dùng sequence theo partition/key nếu nghiệp vụ chỉ yêu cầu thứ tự trong phạm vi đó.

### 13.1. Timestamp không luôn là thứ tự

Hai producer có thể lệch clock; event đến trễ; timestamp có thể được tạo trước khi event được publish. Nếu thứ tự cần dựa trên event time, dùng watermark và policy late event phù hợp. Nếu thứ tự cần dựa trên thứ tự ghi nhận, sequencer phải là nguồn thẩm quyền.

## 14. Error handling và terminal race

Một publisher tùy chỉnh có thể nhận đồng thời:
- Một yêu cầu close bình thường.
- Một lỗi upstream.
- Một cancellation.
- Một item mới từ producer.

Cần có state machine lifecycle và quy tắc thắng rõ ràng. Ví dụ:
- Chỉ một terminal signal được chấp nhận.
- Sau khi terminal state được chốt, không nhận item mới.
- Item đã được chấp nhận trước terminal có được drain hay discard phải theo policy.
- onError hoặc onComplete phải được phát đúng một lần.
- Callback subscriber ném exception phải khiến subscription bị hủy theo contract; không tiếp tục gọi callback như không có lỗi.

### 14.1. Lỗi item và lỗi stream

Nếu một item không thể xử lý nhưng stream vẫn tiếp tục, có thể phát kết quả lỗi dạng dữ liệu. Nếu publisher không thể tiếp tục cung cấp stream, phát onError.

Đừng gửi onError từ một producer thread tùy ý trong khi một thread khác vẫn đang phát onNext. Terminal signal phải đi qua cùng serialization path.

### 14.2. close phải đồng bộ với producer

Nếu close chạy đồng thời với submit, một số item có thể bị reject vì publisher đã đóng. Nếu muốn drain đầy đủ:
1. Ngừng nhận công việc mới.
2. Đợi producer hoàn tất hoặc hủy producer theo policy.
3. Chốt publisher state.
4. Drain item đã được chấp nhận.
5. Gửi terminal signal.
6. Giải phóng executor và resource.

## 15. Kiểm thử signal serialization

Một test tốt cần xác minh contract thay vì chỉ kiểm tra tổng số item.

| Kiểm thử | Điều cần xác minh |
| --- | --- |
| Nhiều producer submit đồng thời | Không có callback subscriber chồng lấn |
| request từng item | Publisher không phát vượt demand |
| request(0) hoặc số âm | Subscription kết thúc bằng IllegalArgumentException |
| request từ trong onNext | Không tạo callback lồng nhau |
| close sau khi producer xong | onComplete đến sau item đã được chấp nhận |
| closeExceptionally | onError đúng một lần |
| cancel trong khi đang nhận | Publisher dừng phát và giải phóng resource |
| subscriber xử lý chậm | Buffer giữ trong giới hạn |
| buffer đầy | Block/reject/drop đúng policy |
| sequence từ nhiều producer | Thứ tự nghiệp vụ được khôi phục nếu yêu cầu |
| callback ném exception | Subscription không nhận thêm tín hiệu sai contract |
| payload mutable bị sửa sau submit | Test phát hiện ownership violation |

### 15.1. Đo callback overlap

Có thể dùng AtomicInteger trong test:
- Tăng counter khi vào onNext.
- Ghi lại giá trị lớn nhất.
- Giảm counter khi callback kết thúc.
- Sau terminal signal, xác nhận maxConcurrentCallbacks bằng 1.

Cách này kiểm tra trực tiếp việc không có hai onNext đồng thời. Không dùng sleep để tạo race; dùng CountDownLatch hoặc barrier để đồng bộ các producer bắt đầu cùng lúc.

### 15.2. Kiểm thử demand

Subscriber chỉ request từng batch nhỏ, ví dụ request(1), rồi xác nhận publisher không gửi item thứ hai trước khi có request tiếp theo. Sau đó request thêm và xác nhận stream tiếp tục.

Terminal signal không cần demand, nhưng publisher không được phát thêm onNext vượt số lượng đã yêu cầu.

## 16. Quan sát và metric

Trong production, cần theo dõi:
- Số item được submit và số item được giao.
- Buffer lag theo subscriber.
- Số lần submit bị block và thời gian block.
- Số item bị drop/reject.
- Demand hiện tại hoặc batch demand.
- Thời gian xử lý onNext.
- Số callback đang hoạt động trên mỗi subscriber.
- Số cancellation và terminal signal.
- Số upstream còn hoạt động.
- Độ trễ từ enqueue tới delivery.

Log nên có streamId, subscriberId, producerId, sequence, event type và terminal reason. Không log toàn bộ payload nhạy cảm.

Nếu queue lag tăng liên tục nhưng callback overlap vẫn bằng 1, signal serialization có thể đang hoạt động đúng nhưng subscriber không đủ throughput. Cần scale consumer, giảm chi phí xử lý, batching hoặc điều chỉnh backpressure.

## 17. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Hai onNext cập nhật state cùng lúc | Gọi subscriber từ nhiều producer thread | Dùng serialized drain loop hoặc publisher có contract |
| Callback tuần tự nhưng kết quả nghiệp vụ đảo thứ tự | Công việc bất đồng bộ trong onNext hoàn tất lệch thứ tự | Sequence number và reorder buffer |
| Subscriber không nhận dữ liệu | Chưa request hoặc demand bằng 0 | Cấp demand đúng lifecycle |
| Producer block lâu | submit chờ buffer subscriber đầy | Điều chỉnh capacity, demand hoặc dùng offer có policy |
| Heap tăng liên tục | Buffer không giới hạn hoặc consumer chậm | Bounded buffer, backpressure, spill |
| Item bị mất không rõ lý do | Drop policy không có metric | Đếm drop và công bố policy |
| onComplete đến quá sớm | Close trước khi producer hoàn tất | Stop intake, join producer rồi close |
| onError và onNext chạy đồng thời | Terminal signal bypass queue serialization | Đưa mọi signal qua cùng drain loop |
| Stack tăng do callback lồng nhau | request gọi phát onNext đệ quy | Dùng drain loop và WIP counter |
| Deadlock khi request/cancel | Gọi callback bên trong synchronized lock | Gọi callback ngoài lock |
| Thứ tự event thay đổi giữa lần chạy | Nhiều producer không có sequencer | Định nghĩa thứ tự theo key/sequence |
| Payload bị thay đổi sau khi gửi | Producer tiếp tục mutate object | Immutable event hoặc defensive copy |
| Cancel nhưng tài nguyên chưa dừng | Xem cancel là cleanup hoàn tất | Cancellation scope và lifecycle completion |

## 18. Bài tập thực hành

Một hệ thống telemetry có ba producer:
- Producer A đọc CPU metric.
- Producer B đọc memory metric.
- Producer C đọc request latency.

Cả ba producer gửi event vào một stream chung. Subscriber tổng hợp metric theo phút và phát snapshot tới dashboard. Dashboard có thể chậm hoặc tạm thời ngừng nhận dữ liệu.

Yêu cầu:

1. Vẽ graph fan-in từ ba producer tới publisher và subscriber.
2. Giải thích vì sao các callback onNext của cùng subscriber phải được tuần tự hóa.
3. Phân biệt thứ tự submit và thứ tự timestamp của ba producer.
4. Thiết kế event immutable có sequence hoặc eventTime.
5. Dùng SubmissionPublisher với executor phù hợp để phát dữ liệu.
6. Chọn submit hay offer khi dashboard chậm; xác định drop policy.
7. Thiết kế Subscriber request theo batch thay vì unbounded demand.
8. Nếu subscriber xử lý mỗi event bằng một tác vụ async, làm sao giữ thứ tự snapshot theo phút?
9. Nếu một producer lỗi, quyết định tiếp tục stream hay phát onError.
10. Khi dashboard hủy subscription, resource nào cần được giải phóng?
11. Viết test xác nhận maxConcurrentOnNext bằng 1 khi ba producer cùng submit.
12. Đề xuất metric để phân biệt producer chậm, subscriber chậm và buffer quá tải.

### Gợi ý đối chiếu

- Fan-in cần một publisher hoặc merge stage sở hữu thứ tự và backpressure.
- Serial signal chỉ bảo đảm callback không chồng lấn; nó không bảo đảm timestamp toàn cục.
- Event nên bất biến và có producerId, sequence hoặc eventTime.
- Dashboard có thể dùng latest-value/drop-oldest nếu chỉ cần snapshot mới nhất; dữ liệu audit cần policy không mất.
- Request theo batch giúp giới hạn số event đang được phép giao.
- Nếu xử lý async, gắn sequence/window key và chỉ phát snapshot khi các kết quả cần thiết đã sẵn sàng.
- Producer lỗi có thể được cô lập nếu metric độc lập; nếu stream contract không thể tiếp tục thì phát onError.
- Cancel cần dừng subscription, hủy timer/task liên quan và giải phóng buffer.
- Dùng AtomicInteger đo callback overlap, CountDownLatch đồng bộ producer và kiểm tra sau terminal.
- Theo dõi submit latency, lag, demand, drop count, callback duration và producer error.

## 19. Ghi nhớ

- Flow yêu cầu tín hiệu tới cùng một subscriber được tuần tự hóa và có quan hệ happens-before.
- Tuần tự hóa callback không có nghĩa toàn graph chỉ chạy trên một thread.
- onSubscribe phải đến trước; onNext có thể lặp; onError hoặc onComplete là terminal signal.
- Publisher không được phát onNext vượt demand; request không dương là lỗi.
- Concurrent producer không tự tạo thứ tự nghiệp vụ; cần sequence/sequencer nếu thứ tự có ý nghĩa.
- SubmissionPublisher hỗ trợ nhiều producer và tuần tự hóa callback cho từng subscriber.
- submit có thể block khi buffer đầy; offer cần drop policy rõ ràng.
- Publisher tùy chỉnh nên dùng MPSC queue và drain loop/WIP counter để serialize signal.
- Gọi subscriber callback bên ngoài lock; xử lý reentrant request qua drain loop.
- Cancellation là yêu cầu dừng subscription, không phải xác nhận cleanup hoàn tất.
- Signal serialization không bảo đảm công việc async được khởi chạy trong onNext hoàn tất theo cùng thứ tự.
- Immutable payload, bounded buffer, demand, metric và test callback overlap là phần thiết yếu của thiết kế.

Khi nhiều luồng cùng phát dữ liệu, hãy xác định **ai sở hữu thứ tự tiếp nhận, thành phần nào tuần tự hóa callback cho từng subscriber, demand giới hạn việc phát ra sao và thứ tự nghiệp vụ có cần được khôi phục sau xử lý song song hay không**. Các quy tắc đó giúp hệ thống tận dụng concurrency mà vẫn giữ contract tín hiệu nhất quán.
