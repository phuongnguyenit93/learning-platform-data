# Đồng nhất hết dữ liệu tạm thời với kết thúc nguồn

Một source dataflow có thể tạm thời không có packet mới mà vẫn tiếp tục hoạt động. Poll timeout, queue rỗng, một partition chưa phát event, socket im lặng hoặc một khoảng thời gian không nhận dữ liệu đều chỉ cho biết **hiện tại chưa có dữ liệu để đọc**. Chúng không tự chứng minh rằng source đã kết thúc.

Khi nhầm trạng thái rỗng tạm thời với end-of-source, runtime có thể đóng graph quá sớm, bỏ lỡ event đến muộn, kết thúc window sai, giải phóng consumer trong khi producer vẫn hoạt động hoặc đánh dấu pipeline hoàn tất khi một nhánh vẫn còn dữ liệu. Lỗi này thường khó tái hiện vì test với file hữu hạn chạy đúng, nhưng hệ thống streaming hoặc nguồn có độ trễ lại bị dừng ngẫu nhiên.

Bài thuộc chương **Lỗi thường gặp** của module **DATAFLOW_PROGRAMMING**. Nội dung phân biệt no-data, idle, timeout, EOF và completion; giải thích semantics của polling và push source; làm rõ queue-empty, partition completion, watermark và graph drain; hướng dẫn thiết kế source API với trạng thái tường minh; phân tích Reactive Streams, CompletableFuture, reconnect và shutdown; cuối cùng là cách kiểm thử các chuyển tiếp trạng thái. Ví dụ Java 17 dùng kiểu kết quả poll riêng để tránh dùng null hoặc Optional.empty() cho nhiều ý nghĩa khác nhau.

## 1. Phân biệt “chưa có dữ liệu” và “nguồn đã kết thúc”

Một source cần biểu diễn ít nhất ba tình huống khác nhau:

| Trạng thái | Ý nghĩa | Hành động thường phù hợp |
| --- | --- | --- |
| Có dữ liệu (data available) | Đọc được một packet hoặc batch | Xử lý rồi tiếp tục đọc |
| Chưa có dữ liệu (temporarily empty/idle) | Hiện không có packet; source vẫn có thể phát tiếp | Chờ, poll lại hoặc giữ subscription |
| Kết thúc nguồn (end-of-source) | Source xác nhận sẽ không phát thêm dữ liệu trong scope đã định nghĩa | Phát completion và bắt đầu drain downstream |

Còn có hai tình huống cần phân biệt riêng:
- **Failure:** source không thể tiếp tục vì lỗi; đây không phải completion bình thường.
- **Cancellation/stop request:** runtime hoặc người vận hành yêu cầu dừng; đây là quyết định lifecycle, không phải bằng chứng rằng source tự nhiên đã hết dữ liệu.

Một nguồn đang idle có thể tiếp tục hoạt động sau vài mili giây, vài phút hoặc lâu hơn. Một nguồn đã kết thúc phải phát tín hiệu terminal theo contract.

### 1.1. Ví dụ dễ nhầm

Giả sử một consumer gọi poll mỗi 500 ms:
- Lần poll thứ nhất trả về 3 packet.
- Lần thứ hai không có packet.
- Lần thứ ba tiếp tục không có packet.
- Sau 20 giây, source nhận được packet mới.

Nếu runtime kết luận “hai lần poll rỗng nghĩa là EOF”, packet đến sau 20 giây sẽ bị mất hoặc source phải khởi tạo lại. Số lần poll rỗng chỉ là thông tin về hoạt động hiện tại, không phải completion protocol.

### 1.2. Cần định nghĩa scope của completion

“Source kết thúc” có thể mang nhiều scope:
- Một file đã đọc hết.
- Một batch hoặc snapshot đã hoàn thành.
- Một partition đã tới end offset đã xác định.
- Một publisher đã gửi terminal signal.
- Toàn bộ source hữu hạn đã hoàn tất.
- Một graph đã nhận completion từ tất cả upstream và drain hết dữ liệu.

Không dùng một cờ boolean chung nếu các scope này khác nhau. Ví dụ một partition kết thúc không có nghĩa mọi partition của topic đều kết thúc.

## 2. Vì sao timeout không phải EOF?

Timeout là giới hạn thời gian chờ của một thao tác. Khi hết thời gian mà không có dữ liệu, thao tác có thể trả kết quả “no data” hoặc ném timeout exception. Nó không chứng minh nguồn không còn dữ liệu trong tương lai.

| Nguồn | Tình huống tạm thời | Dấu hiệu kết thúc thực sự |
| --- | --- | --- |
| Message broker | Poll hết thời gian, batch rỗng | Contract của nguồn xác nhận partition/snapshot đã hoàn tất |
| Socket | Read timeout, không có bytes trong khoảng chờ | EOF/close theo protocol hoặc peer đóng stream |
| File hữu hạn | Chưa đọc xong buffer | Read trả EOF theo API |
| HTTP streaming | Chưa có chunk mới | Stream body kết thúc theo protocol |
| WebSocket | Không có message mới | Close frame/close handshake theo protocol |
| Database change stream | Không có change trong khoảng poll | Cursor/snapshot/stream được đóng theo contract |
| Reactive Publisher | Chưa gọi onNext | onComplete hoặc onError terminal signal |

### 2.1. Socket read timeout và EOF

Trong Java, socket read timeout thường tạo SocketTimeoutException. Đây là tín hiệu thao tác đọc đã chờ quá thời hạn. InputStream.read() trả -1 mới là dấu hiệu EOF của stream byte đó.

~~~java
try {
    int value = input.read();

    if (value == -1) {
        // EOF: byte stream đã kết thúc.
        closeSource();
    } else {
        consume(value);
    }
} catch (SocketTimeoutException timeout) {
    // Chưa có bytes trong thời hạn chờ.
    // Giữ source mở và quyết định poll/await tiếp theo.
}
~~~

Không bắt mọi IOException rồi chuyển thành EOF. Connection reset, authentication failure, protocol violation và timeout có semantics khác nhau; cần phân loại lỗi và áp dụng retry/recovery policy tương ứng.

### 2.2. Empty batch từ broker

Nhiều API broker trả batch rỗng khi trong khoảng poll không có record. Điều đó thường có nghĩa consumer hiện chưa có record để xử lý. Với topic/partition liên tục có producer, consumer cần tiếp tục poll.

Nếu cần đọc một snapshot hữu hạn, phải có boundary riêng như end offset đã chụp, manifest hoàn tất hoặc tín hiệu điều phối. “Không có record trong poll này” không thay thế được boundary đó.

### 2.3. Không dùng số lần rỗng làm completion protocol

Quy tắc như:
- Ba lần poll rỗng thì kết thúc.
- Không có packet trong 30 giây thì đóng source.
- Queue rỗng hai lần liên tiếp thì graph hoàn tất.

chỉ có thể là idle policy hoặc heuristic vận hành. Chúng không phải bằng chứng end-of-source trừ khi protocol của nguồn định nghĩa chính xác như vậy.

Idle timeout có thể kích hoạt cảnh báo, scale-down hoặc checkpoint. Nếu muốn kết thúc do idle, đó phải là một policy nghiệp vụ được cấu hình rõ và chấp nhận rằng event đến sau thời điểm đó sẽ được xử lý theo cơ chế restart/reopen/replay.

## 3. Mô hình trạng thái của source

Một source nên có state machine rõ ràng.

~~~mermaid
stateDiagram-v2
    [*] --> OPENING
    OPENING --> ACTIVE: connected / started
    OPENING --> FAILED: open error
    ACTIVE --> IDLE: no data / poll timeout
    IDLE --> ACTIVE: data arrives
    ACTIVE --> COMPLETED: explicit end signal
    IDLE --> COMPLETED: explicit end signal
    ACTIVE --> FAILED: unrecoverable error
    IDLE --> FAILED: unrecoverable error
    FAILED --> RECOVERING: retry allowed
    RECOVERING --> ACTIVE: reconnect succeeds
    RECOVERING --> FAILED: retry exhausted
    COMPLETED --> [*]
~~~

State IDLE không phải terminal. Nó có thể quay lại ACTIVE. COMPLETED là terminal đối với source instance đó; nếu cần đọc tiếp, runtime phải tạo một source instance/generation mới theo lifecycle contract.

### 3.1. Các trạng thái nên tách

- OPENING: đang thiết lập source.
- ACTIVE: source đang hoạt động và có thể phát dữ liệu.
- IDLE: hiện chưa có dữ liệu.
- COMPLETED: nhận terminal signal hợp lệ.
- FAILED: source gặp lỗi.
- RECOVERING: đang reconnect hoặc khôi phục vị trí đọc.
- CANCELLED: runtime chủ động hủy source.

Không nhất thiết mọi framework phải dùng đúng tên này. Điều quan trọng là không gộp IDLE, FAILED, CANCELLED và COMPLETED thành một trạng thái “empty”.

### 3.2. Transition phải hợp lệ

- ACTIVE → IDLE: hợp lệ khi poll timeout hoặc không có item.
- IDLE → ACTIVE: hợp lệ khi item mới tới.
- ACTIVE → COMPLETED: chỉ khi có terminal signal.
- COMPLETED → ACTIVE: không hợp lệ cho cùng một source generation.
- FAILED → RECOVERING: chỉ khi lỗi có thể retry và policy cho phép.
- CANCELLED → ACTIVE: không hợp lệ nếu source đã đóng; cần tạo generation mới.

State transition rõ giúp tránh consumer tự suy luận lifecycle từ việc nhận được một collection rỗng.

## 4. Polling source: dùng kết quả có trạng thái tường minh

Một API như Optional<Packet> poll() thường không đủ nếu Optional.empty() có thể có nghĩa “chưa có packet” hoặc “đã hết nguồn”. Caller không thể phân biệt hai tình huống nếu API không cung cấp thêm thông tin.

Nên dùng result type có các trạng thái riêng:
- ITEM: có packet.
- NO_DATA: poll hiện tại không có packet.
- END_OF_INPUT: nguồn xác nhận đã kết thúc.

Failure nên được biểu diễn bằng exception có kiểu hoặc một trạng thái lỗi riêng, không chuyển thành END_OF_INPUT.

### 4.1. Java 17: PollResult

~~~java
import java.time.Duration;
import java.util.Objects;

public record PollResult<T>(Kind kind, T value) {
    public enum Kind {
        ITEM,
        NO_DATA,
        END_OF_INPUT
    }

    public PollResult {
        Objects.requireNonNull(kind, "kind is required");

        if (kind == Kind.ITEM) {
            Objects.requireNonNull(value, "item value is required");
        } else if (value != null) {
            throw new IllegalArgumentException(
                "Only ITEM may contain a value"
            );
        }
    }

    public static <T> PollResult<T> item(T value) {
        return new PollResult<>(Kind.ITEM, value);
    }

    public static <T> PollResult<T> noData() {
        return new PollResult<>(Kind.NO_DATA, null);
    }

    public static <T> PollResult<T> endOfInput() {
        return new PollResult<>(Kind.END_OF_INPUT, null);
    }
}

interface PollingSource<T> extends AutoCloseable {
    PollResult<T> poll(Duration timeout) throws Exception;

    @Override
    void close() throws Exception;
}
~~~

Contract của poll(timeout):
- Trả ITEM khi có một packet.
- Trả NO_DATA khi hết timeout mà không có packet.
- Trả END_OF_INPUT chỉ khi source xác nhận completion.
- Ném exception khi có lỗi cần xử lý theo failure policy.
- Trả về trong thời gian timeout đã quy định, ngoại trừ phần overhead được API mô tả.

### 4.2. Consumer loop không đóng source khi poll rỗng

~~~java
import java.time.Duration;

public final class SourceRunner<T> {
    private final PollingSource<T> source;
    private final PacketHandler<T> handler;

    public SourceRunner(
            PollingSource<T> source,
            PacketHandler<T> handler) {
        this.source = source;
        this.handler = handler;
    }

    public void run() throws Exception {
        boolean completed = false;

        try {
            while (!Thread.currentThread().isInterrupted() && !completed) {
                PollResult<T> result =
                    source.poll(Duration.ofMillis(250));

                switch (result.kind()) {
                    case ITEM -> handler.accept(result.value());
                    case NO_DATA -> recordIdlePoll();
                    case END_OF_INPUT -> completed = true;
                }
            }
        } finally {
            source.close();
        }

        if (completed) {
            handler.complete();
        }
    }

    private void recordIdlePoll() {
        // Increment an idle-poll metric or update last-data time.
        // Do not mark the source as completed here.
    }
}

interface PacketHandler<T> {
    void accept(T packet) throws Exception;

    void complete() throws Exception;
}
~~~

Ví dụ minh họa semantics; production runner cần quy định rõ khác biệt giữa interruption/cancellation, exception, graceful close và completion callback. Khi bị interrupt, không được tự gọi complete() vì source có thể chưa hết dữ liệu. Runtime có thể drain hoặc cancel downstream theo shutdown policy riêng.

### 4.3. Nếu API hiện tại chỉ trả Optional

Nếu không thể thay đổi API ngay:
- Giữ trạng thái EOF riêng từ transport/client.
- Trả thêm enum/status cùng Optional.
- Tạo adapter chuyển API cũ thành result type rõ ràng.
- Không diễn giải Optional.empty() là completion nếu contract không nói vậy.

Không dùng null làm sentinel vừa cho “no data”, vừa cho “EOF”, vừa cho “packet hợp lệ có payload null”.

## 5. Push source: completion là terminal signal

Với push source, runtime không poll để tìm dữ liệu. Source gọi callback khi có packet và phát terminal signal khi kết thúc.

Reactive Streams định nghĩa các tín hiệu:
- onNext(item): phát một item.
- onError(error): kết thúc bằng lỗi.
- onComplete(): kết thúc bình thường.

Không gọi onNext trong một khoảng thời gian không có nghĩa publisher đã gọi onComplete. Subscriber phải giữ subscription đang hoạt động cho tới khi nhận terminal signal hoặc chủ động cancel.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    P->>S: onNext(item-1)
    Note over P,S: Khoảng im lặng / không có item
    P->>S: onNext(item-2)
    P->>S: onComplete()
    Note over P,S: Terminal signal
~~~

### 5.1. Reactive Streams

Một subscriber cần xử lý onComplete và onError riêng:

~~~java
import java.util.concurrent.Flow;

public final class PacketSubscriber<T>
        implements Flow.Subscriber<T> {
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
            subscription.request(1);
        } catch (RuntimeException error) {
            subscription.cancel();
            onProcessingFailure(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        onSourceFailure(error);
    }

    @Override
    public void onComplete() {
        drainDownstream();
    }

    private void process(T item) {
        // Transform or forward one item.
    }

    private void onProcessingFailure(Throwable error) {
        // Apply the processing failure policy.
    }

    private void onSourceFailure(Throwable error) {
        // Record and recover or fail the graph.
    }

    private void drainDownstream() {
        // Propagate completion after all previously accepted work is handled.
    }
}
~~~

Ví dụ trên đơn giản hóa backpressure bằng cách request một item sau khi xử lý xong item trước. Trong production, callback có thể chạy trên thread publisher; không thực hiện blocking work trong callback nếu publisher yêu cầu non-blocking behavior. Nếu dispatch sang worker riêng, phải quản lý in-flight count và chỉ phát completion downstream sau khi các item đã nhận được xử lý hoặc được chuyển giao an toàn.

### 5.2. onComplete không có nghĩa mọi side effect đã durable

onComplete nói rằng publisher không phát thêm item. Subscriber vẫn cần hoàn tất công việc đã nhận:
- Xử lý item còn in-flight.
- Flush batch.
- Commit transaction/offset theo semantics.
- Drain queue downstream.
- Hoàn tất checkpoint hoặc sink flush nếu contract yêu cầu.

Completion signal phải đi cùng quy tắc drain để không mất dữ liệu đã được chấp nhận.

## 6. CompletableFuture: hoàn tất một tác vụ không đồng nghĩa source stream kết thúc

CompletableFuture biểu diễn kết quả của một computation bất đồng bộ. Khi future complete, computation đó đã có kết quả, lỗi hoặc bị cancel theo semantics của future. Nó không tự định nghĩa lifecycle của một stream dài hạn.

Phân biệt:
- Future trả về một packet: một tác vụ lấy packet đã hoàn tất.
- Future trả về null: computation hoàn tất với kết quả null nếu API cho phép; không tự động là EOF.
- Future hoàn tất với exception: computation thất bại.
- Future bị cancel: caller yêu cầu hủy computation; không phải source tự nhiên hết dữ liệu.
- Cancel một CompletableFuture không bảo đảm operation I/O bên dưới đã dừng; source adapter cần định nghĩa cancellation và đóng resource.
- Future hoàn tất với một collection rỗng: tác vụ trả về collection rỗng; có thể là batch rỗng, không nhất thiết là stream completion.

### 6.1. Dùng kiểu kết quả rõ ràng

Nếu một async poll dùng CompletableFuture, future nên trả PollResult<T>:

~~~java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

interface AsyncPollingSource<T> {
    CompletableFuture<PollResult<T>> pollAsync(Duration timeout);
}

void pollOnce(AsyncPollingSource<Packet> source) {
    source.pollAsync(Duration.ofMillis(250))
        .whenComplete((result, error) -> {
            if (error != null) {
                handleSourceFailure(error);
                return;
            }
            if (result == null) {
                handleSourceFailure(
                    new IllegalStateException("poll result must not be null")
                );
                return;
            }

            switch (result.kind()) {
                case ITEM -> {
                    process(result.value());
                    scheduleNextPoll();
                }
                case NO_DATA -> scheduleNextPoll();
                case END_OF_INPUT -> completeSource();
            }
        });
}
~~~

Đoạn mã minh họa contract; các hàm xử lý và scheduler do runtime cung cấp. Khi future complete bình thường với NO_DATA, tác vụ poll đã hoàn tất nhưng source vẫn còn hoạt động. Future complete và source complete là hai khái niệm khác nhau. Nhánh exception phải đi vào failure/recovery policy, không gọi completeSource().

### 6.2. Không dùng chuỗi future vô hạn thiếu lifecycle

Một vòng thenCompose tự gọi lại có thể tiếp tục poll, nhưng cần:
- Cờ cancellation.
- Giới hạn concurrency để không tạo nhiều poll chồng nhau.
- Xử lý exception.
- Backoff khi reconnect.
- Terminal condition tường minh.
- Cơ chế đóng source và hoàn tất downstream.

Không tạo future mới vô hạn sau khi source đã complete hoặc runtime đã cancel.

## 7. Queue rỗng không có nghĩa graph đã drain

Queue rỗng chỉ cho biết tại thời điểm quan sát queue không chứa packet đang chờ. Có thể vẫn còn:
- Producer đang chạy và sẽ gửi packet tiếp.
- Worker đã dequeue packet nhưng chưa xử lý xong.
- Async callback đang chờ database/HTTP.
- Packet đang ở network/client buffer.
- Một branch khác chưa complete.
- Retry hoặc delayed task chưa được phát lại.
- Batch đang được giữ trong memory trước khi flush.

### 7.1. Phân biệt queue empty, source complete và graph drained

| Điều kiện | Ý nghĩa |
| --- | --- |
| Queue empty | Không có packet đang chờ trong queue ở thời điểm snapshot |
| Source idle | Chưa nhận packet mới trong một khoảng thời gian |
| Source complete | Source phát terminal signal theo contract |
| In-flight = 0 | Không còn packet đang xử lý trong scope được đo |
| Graph drained | Tất cả source/branch đã hoàn tất theo policy và mọi accepted work đã được xử lý/commit |
| Graph terminated | Runtime đã đóng resource và kết thúc lifecycle |

Một graph hữu hạn thường chỉ có thể kết luận drained khi:
1. Tất cả source thuộc scope đã complete hoặc được stop theo policy.
2. Không còn packet đang chờ ở connection/queue.
3. Không còn work in-flight hoặc callback đang chờ.
4. Batch/transaction/checkpoint cần flush đã hoàn tất.
5. Sink xác nhận kết quả theo durability contract.

### 7.2. Fan-in cần completion barrier

Với hai source A và B nối vào một merge:
- A complete nhưng B vẫn active: merge vẫn phải nhận B.
- B idle nhưng chưa complete: merge vẫn chưa được complete.
- A và B đều complete: merge có thể phát completion sau khi xử lý hết packet đã nhận.

Một merge có thể có policy khác như “complete khi bất kỳ input nào complete” cho một số operator đặc thù, nhưng semantics đó phải được định nghĩa rõ. Mặc định không được tự coi một upstream idle là upstream complete.

### 7.3. In-flight counter

Có thể theo dõi số packet đã accepted nhưng chưa hoàn tất:
- Tăng khi runtime nhận trách nhiệm xử lý packet.
- Giảm khi packet được xử lý xong hoặc được chuyển giao an toàn theo contract.
- Dùng counter theo stage/connection/graph.
- Không giảm counter chỉ vì queue đã dequeue packet.

In-flight counter hỗ trợ drain, nhưng cần bảo vệ cập nhật atomic và xử lý đúng retry/branch fan-out để tránh giảm thiếu hoặc giảm hai lần.

## 8. Partition idle và watermark trong event-time processing

Một source có thể gồm nhiều partition. Một partition im lặng không đồng nghĩa toàn source kết thúc.

### 8.1. Idle partition

Partition idle có thể:
- Không nhận record vì producer chưa gửi vào partition đó.
- Bị chậm hơn các partition khác.
- Tạm mất kết nối.
- Có dữ liệu đến theo burst.
- Vẫn tiếp tục phát event sau khi idle.

Runtime có thể đánh dấu partition idle để tránh nó giữ watermark toàn cục ở giá trị cũ. Khi partition hoạt động trở lại, cần có policy cho event đến muộn, watermark regression và state/window đã đóng.

Idle detection là cơ chế quản lý tiến độ event-time, không phải completion signal.

### 8.2. Watermark không đồng nghĩa source complete

Watermark biểu thị tiến độ event-time theo guarantee của hệ thống. Khi watermark vượt qua window end cộng allowed lateness, operator có thể phát kết quả window theo policy.

Nhưng watermark không nhất thiết có nghĩa source đã ngừng phát mọi event. Một nguồn vô hạn có thể tiếp tục phát event với timestamp lớn hơn watermark.

Một số hệ thống dùng final/max watermark khi source hữu hạn kết thúc để đóng các window còn lại. Final watermark cần đến từ completion protocol hoặc source contract, không suy ra từ một khoảng idle.

### 8.3. Snapshot và bounded source

Với snapshot hữu hạn, nên xác định end boundary:
- End offset cho mỗi partition.
- Snapshot ID/version.
- Manifest liệt kê file và checksum.
- Expected record count hoặc completion marker.
- Coordinator xác nhận tất cả partition đã hoàn tất.

Khi đọc xong một partition tới end offset của snapshot, chỉ đánh dấu partition đó complete trong snapshot generation tương ứng. Source liên tục có thể tiếp tục nhận dữ liệu mới ngoài snapshot.

## 9. Reconnect và recovery mà không biến idle thành EOF

Khi source mất kết nối, cần phân loại:
- Timeout tạm thời.
- Network interruption có thể reconnect.
- Authentication/authorization failure.
- Protocol/schema error.
- Explicit remote close/EOF.
- Cancellation từ runtime.

Không chuyển mọi lỗi thành completion. Với lỗi có thể phục hồi:
1. Đánh dấu source FAILED hoặc RECOVERING.
2. Giữ checkpoint/offset đã commit.
3. Reconnect với exponential backoff và jitter.
4. Resume từ vị trí an toàn.
5. Áp dụng deduplication/idempotency nếu có thể replay.
6. Chỉ tiếp tục graph khi source generation hợp lệ.
7. Phát failure terminal nếu retry policy hết hạn.

### 9.1. Source generation

Sau reconnect, dùng generation/epoch ID để phân biệt callback cũ và mới. Một callback onComplete muộn từ connection cũ không được đóng source generation mới nếu connection đã được thay thế.

Tương tự, completion của một partition ở snapshot cũ không được áp dụng nhầm vào snapshot mới.

### 9.2. Exactly-once và replay

Nếu source reconnect từ offset đã commit:
- Có thể nhận lại packet đã xử lý nhưng chưa commit.
- Sink cần idempotency hoặc transaction/checkpoint coordination.
- Completion signal không thay thế offset commit.
- Reconnect không nên xóa state hoặc coi dữ liệu đã accepted là đã durable.

Định nghĩa rõ at-most-once, at-least-once hoặc exactly-once semantics ở boundary của source và sink.

## 10. Shutdown: dừng source và drain graph theo thứ tự

Graceful shutdown thường có các bước:
1. Ngừng nhận công việc mới từ source theo policy.
2. Phát completion/stop signal tới downstream khi source scope đã kết thúc.
3. Cho packet đã accepted tiếp tục chạy.
4. Drain connection và in-flight work.
5. Flush batch, checkpoint và sink.
6. Đóng connector, executor và resource.
7. Đánh dấu graph terminated.

Nếu runtime đóng queue ngay khi source poll rỗng, packet đang in-flight hoặc event đến sau idle gap có thể bị mất.

### 10.1. Shutdown timeout

Graceful shutdown cần deadline. Nếu drain quá thời hạn:
- Ghi số packet còn pending.
- Lưu checkpoint nếu có thể.
- Cancel task theo policy.
- Đóng resource còn lại.
- Ghi trạng thái shutdown không hoàn chỉnh.

Không báo shutdown thành công nếu dữ liệu đã accepted nhưng chưa được xử lý/commit mà contract yêu cầu durability.

### 10.2. Stop request khác natural EOF

Stop request từ operator có thể yêu cầu:
- Stop immediately: cancel và bỏ phần work chưa hoàn tất theo policy.
- Graceful stop: ngừng nhận mới, drain accepted work.
- Stop after checkpoint: checkpoint rồi dừng.
- Stop after bounded snapshot: đọc hết snapshot đã xác định.

Không ghi nhận các trường hợp này là natural source EOF nếu chúng có semantics vận hành khác nhau.

## 11. Java 17: mô phỏng source idle rồi tiếp tục phát dữ liệu

Ví dụ sau tạo một polling source có sequence:
1. Phát packet đầu tiên.
2. Trả NO_DATA trong vài lần poll.
3. Phát packet tiếp theo.
4. Chỉ sau đó mới trả END_OF_INPUT.

Runner tiếp tục poll khi nhận NO_DATA; nó chỉ gọi completion khi nhận END_OF_INPUT.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

final class DemoPollingSource implements PollingSource<String> {
    private final AtomicInteger pollCount = new AtomicInteger();

    @Override
    public PollResult<String> poll(Duration timeout) {
        int call = pollCount.incrementAndGet();

        return switch (call) {
            case 1 -> PollResult.item("event-1");
            case 2, 3, 4 -> PollResult.noData();
            case 5 -> PollResult.item("event-2");
            default -> PollResult.endOfInput();
        };
    }

    @Override
    public void close() {
        // Release source resources.
    }
}

final class Demo {
    public static void main(String[] args) throws Exception {
        PollingSource<String> source = new DemoPollingSource();

        PacketHandler<String> handler = new PacketHandler<>() {
            @Override
            public void accept(String packet) {
                System.out.println("DATA: " + packet);
            }

            @Override
            public void complete() {
                System.out.println("SOURCE COMPLETED");
            }
        };

        new SourceRunner<>(source, handler).run();
    }
}
~~~

Kết quả logic:
- event-1 được xử lý.
- Ba lần NO_DATA chỉ cập nhật idle metric.
- event-2 vẫn được nhận và xử lý.
- SOURCE COMPLETED chỉ xuất hiện sau END_OF_INPUT.

Ví dụ tập trung vào semantics; production code cần thêm cancellation, exception policy, retry và drain coordination như các phần trước.

## 12. Kiểm thử để ngăn lỗi kết thúc nguồn quá sớm

Unit test nên mô phỏng các chuỗi trạng thái, không chỉ kiểm tra một poll đơn lẻ.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Item → NO_DATA → Item | Xử lý cả hai item, source vẫn mở qua idle gap |
| NO_DATA lặp lại | Source vẫn active/idle, không phát completion |
| Item → END_OF_INPUT | Xử lý item rồi complete |
| Timeout exception → reconnect → Item | Recovery tiếp tục từ vị trí an toàn |
| EOF thực sự | Complete đúng một lần |
| Source error | Đi vào failure policy, không giả thành EOF |
| Cancel khi idle | Dừng theo cancellation policy, không ghi natural EOF |
| Một partition complete, partition khác idle | Toàn source chưa complete nếu còn partition active |
| Queue empty nhưng in-flight > 0 | Graph chưa drained |
| Tất cả source complete, queue empty, in-flight = 0 | Có thể drain và complete sink theo contract |

### 12.1. Test transition, không chỉ test output

Kiểm tra:
- Source state sau NO_DATA.
- Số lần gọi close().
- Completion callback chỉ được gọi một lần.
- Không nhận packet sau terminal signal của cùng generation.
- Reconnect không dùng callback cũ để complete generation mới.
- Queue và in-flight counter về 0 sau drain.
- Failure không bị chuyển thành success.

### 12.2. Fake clock và deterministic source

Nếu idle timeout là policy, inject Clock hoặc abstraction thời gian để test không cần chờ thật. Dùng fake source có sequence xác định để tạo:
- Item.
- No-data.
- Timeout.
- Failure.
- EOF.
- Reconnect.

Không dùng Thread.sleep() dài trong unit test để chờ idle. Test nên điều khiển thời gian và event theo cách xác định.

### 12.3. Integration test với transport thật

Unit test không chứng minh semantics của broker/socket/client. Integration test cần xác nhận:
- Empty poll có đúng là no-data theo client API?
- EOF/close được phát thế nào?
- Timeout exception được phân loại ra sao?
- Reconnect giữ offset/checkpoint không?
- Terminal callback có đến sau tất cả accepted item không?
- Shutdown có drain đúng không?

## 13. Các lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Optional.empty() được coi là EOF | Dừng khi source chỉ tạm rỗng | Dùng result type phân biệt NO_DATA và END_OF_INPUT |
| Một số lần poll rỗng thì đóng source | Bỏ lỡ event đến muộn | Chỉ complete bằng terminal signal hoặc bounded-source contract |
| Poll timeout bị coi là EOF | Stream bị đóng trong khoảng im lặng | Phân loại timeout là no-data/idle |
| Socket timeout bị coi như read() == -1 | Mất connection đang còn khả năng tiếp tục | Phân biệt timeout với EOF |
| Queue rỗng thì đóng graph | Mất packet đang in-flight hoặc packet sắp tới | Kiểm tra source completion, queue và in-flight |
| Một partition idle bị coi là complete | Watermark/window sai hoặc mất dữ liệu | Dùng partition idle riêng với partition completion |
| Một upstream complete làm merge complete ngay | Nhánh còn lại bị bỏ | Dùng completion barrier theo operator semantics |
| CompletableFuture complete bị coi là stream complete | Kết thúc sau một lần poll | Future completion chỉ kết thúc một operation |
| Cancel bị ghi thành natural EOF | Audit và recovery sai semantics | Ghi cancellation riêng |
| Mọi exception được chuyển thành complete | Nuốt lỗi và mất dữ liệu | Phân loại failure/retry/terminal signal |
| Reconnect nhận callback cũ | Đóng nhầm source generation mới | Dùng generation/epoch ID |
| Shutdown đóng sink trước khi drain | Packet accepted chưa được commit | Stop source, drain, flush rồi đóng sink |

## 14. Checklist thiết kế source và graph lifecycle

**Source contract**
1. API phân biệt item, no-data và end-of-input?
2. Timeout có semantics riêng?
3. Failure và cancellation có tách khỏi completion?
4. Completion scope là file, batch, partition, snapshot hay toàn source?
5. Source generation/epoch có được nhận diện?

**Graph execution**
6. Queue empty có được phân biệt với graph drained?
7. In-flight work và async callback có được theo dõi?
8. Fan-in có completion barrier đúng semantics?
9. Idle partition có tách khỏi partition complete?
10. Watermark có được phân biệt với source completion?
11. Sink flush/commit có hoàn tất trước terminated?

**Recovery và testing**
12. Reconnect có resume từ checkpoint/offset an toàn?
13. Callback cũ có thể complete nhầm generation mới?
14. Completion callback có idempotent và chỉ chạy một lần?
15. Có test item → idle → item?
16. Có test timeout, EOF, failure, cancel và reconnect riêng?
17. Có integration test cho semantics của transport thật?

## 15. Bài tập tự luyện

**Bài 1 — Empty poll.**

Một broker poll trả batch rỗng sau 500 ms. Consumer nên làm gì?

*Gợi ý:* Xem đó là no-data/idle, cập nhật metric và tiếp tục poll theo policy.

**Bài 2 — EOF của socket.**

read() ném SocketTimeoutException. Có thể đóng source như đã đọc hết không?

*Gợi ý:* Không. Timeout chỉ cho biết chưa có bytes trong thời hạn chờ; EOF được biểu diễn riêng bởi read() == -1 theo stream contract.

**Bài 3 — Optional.**

Một API trả Optional.empty() khi không có packet trong poll. Vì sao không đủ để biểu diễn end-of-source?

*Gợi ý:* Optional chỉ biểu diễn có/không có value; cần thêm trạng thái terminal riêng.

**Bài 4 — Reactive Streams.**

Publisher im lặng 60 giây nhưng chưa gọi onComplete. Subscriber nên làm gì?

*Gợi ý:* Giữ subscription nếu không có idle policy khác; không tự suy ra completion từ khoảng im lặng.

**Bài 5 — CompletableFuture.**

Future của một lần poll complete với kết quả NO_DATA. Điều gì đã hoàn tất?

*Gợi ý:* Operation poll đã hoàn tất; source stream vẫn có thể phát dữ liệu sau.

**Bài 6 — Fan-in.**

Source A complete, source B đang idle. Merge có được complete không?

*Gợi ý:* Không theo semantics all-inputs-complete; B chưa phát terminal signal.

**Bài 7 — Queue drain.**

Queue size bằng 0 nhưng một worker đang xử lý packet và chờ HTTP. Graph đã drained chưa?

*Gợi ý:* Chưa. In-flight work vẫn tồn tại và phải hoàn tất/cancel theo policy.

**Bài 8 — Watermark.**

Partition được đánh dấu idle để watermark tiến lên. Điều đó có nghĩa partition đã kết thúc không?

*Gợi ý:* Không. Partition có thể hoạt động trở lại; idle detection và completion là hai state khác nhau.

## Kết luận

Không có packet trong một lần poll, một khoảng timeout hoặc một queue rỗng chỉ cho biết hiện tại chưa có dữ liệu đang chờ. End-of-source phải đến từ tín hiệu terminal hoặc boundary hữu hạn được xác định trong contract. Hãy biểu diễn riêng NO_DATA, END_OF_INPUT, FAILURE và CANCELLED; với push source, chỉ onComplete mới là completion bình thường của publisher.

Graph chỉ được xem là drained khi mọi upstream trong scope đã hoàn tất và toàn bộ accepted work, in-flight callback, batch, checkpoint và sink commit đã được xử lý theo contract. Tách idle partition khỏi completion, dùng generation khi reconnect và kiểm thử chuỗi item → idle → item để tránh đóng source quá sớm và mất dữ liệu đến muộn.
