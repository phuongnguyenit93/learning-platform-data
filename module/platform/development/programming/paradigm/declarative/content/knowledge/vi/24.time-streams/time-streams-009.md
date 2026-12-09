# Hủy đăng ký, vòng đời thực thi và giải phóng tài nguyên

Một luồng dữ liệu có thể chạy lâu hơn request đã tạo ra nó. Subscriber có thể không còn cần kết quả, client có thể ngắt kết nối, deadline có thể hết hoặc ứng dụng có thể bắt đầu shutdown trong khi publisher vẫn đang đọc file, giữ cursor, gọi dịch vụ mạng hay chờ một nguồn dữ liệu vô hạn.

Trong những trường hợp đó, hệ thống cần một giao thức hủy (*cancellation*) và một quy tắc vòng đời tài nguyên rõ ràng. Hủy đăng ký phải truyền tới công việc upstream để nó dừng càng sớm càng tốt; tài nguyên do subscription sở hữu phải được giải phóng; thao tác cleanup phải an toàn khi bị gọi lặp hoặc xảy ra đồng thời với tín hiệu cuối; và caller phải biết cancellation có thể hoàn tác được những gì.

Trong lập trình khai báo, pipeline thường được mô tả trước rồi mới subscribe hoặc execute. Vì vậy, cần phân biệt thời điểm dựng pipeline, thời điểm bắt đầu subscription, thời điểm phát tín hiệu và thời điểm kết thúc/cleanup. Một pipeline được tạo nhưng chưa subscribe thường chưa chạy; một pipeline đã subscribe có thể đang giữ tài nguyên ngay cả khi downstream không còn nhận dữ liệu.

## 1. Vì sao cancellation là một phần của hợp đồng stream?

Một publisher có thể đại diện cho:

- File lớn đang được đọc từng dòng.
- Cursor database đang giữ connection và snapshot.
- HTTP response body được truyền dần.
- Message consumer đang nhận sự kiện từ broker.
- Timer hoặc event stream chạy vô hạn.
- Pipeline xử lý ảnh/video hoặc dữ liệu cảm biến.
- Công việc phân tán đang chờ nhiều worker.

Nếu downstream đã tìm được kết quả cần thiết nhưng upstream vẫn tiếp tục đọc hoặc gọi mạng, hệ thống lãng phí CPU, memory, bandwidth và connection. Nếu không giải phóng resource, tải tích lũy có thể gây cạn connection pool, file descriptor hoặc worker.

Cancellation là tín hiệu cho biết một subscriber không còn muốn nhận thêm dữ liệu. Nó cũng là yêu cầu để publisher ngừng công việc liên quan và bắt đầu cleanup theo hợp đồng. Tuy nhiên, cancellation không tự động bảo đảm mọi công việc đã bắt đầu dừng tức thì hoặc mọi side effect đã được hoàn tác.

## 2. Phân biệt completion, error và cancellation

Một subscription có thể kết thúc theo các cách khác nhau:

| Kết cục | Ý nghĩa | Tín hiệu điển hình |
|---|---|---|
| Completion | Publisher đã phát hết dữ liệu bình thường | `onComplete` |
| Error | Publisher không thể tiếp tục do lỗi | `onError(error)` |
| Cancellation | Subscriber chủ động không muốn tiếp tục | `Subscription.cancel()` |

Completion và error là terminal signal từ publisher tới subscriber. Cancellation là tín hiệu điều khiển theo chiều ngược lại, từ subscriber tới publisher. Sau khi subscriber gọi `cancel()`, nó không nên chờ một `onComplete` để xác nhận việc hủy; giao thức không yêu cầu publisher phát completion sau cancellation.

Một số thư viện có hook chung chạy khi kết thúc theo bất kỳ cách nào, nhưng hook đó phải phân biệt nguyên nhân: complete, error hay cancel. Cleanup resource có thể dùng chung, còn metric và nghiệp vụ cần biết kết cục cụ thể.

## 3. Vòng đời subscription

Một vòng đời khái quát:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Subscribed: subscribe
    Subscribed --> Active: request / begin work
    Active --> Active: onNext / more demand
    Active --> Completed: onComplete
    Active --> Failed: onError
    Active --> CancelRequested: cancel
    CancelRequested --> Cleaning: stop work and release
    Completed --> Cleaning: terminal cleanup
    Failed --> Cleaning: terminal cleanup
    Cleaning --> Released
    Released --> [*]
```

Đây là mô hình khái niệm. Một implementation có thể gộp state, cleanup đồng bộ hoặc bất đồng bộ, hay có thêm trạng thái `PAUSED`, `DISCONNECTED` và `TIMED_OUT`.

Các điểm cần xác định:

1. Resource được tạo khi dựng publisher hay khi có subscriber?
2. Ai sở hữu resource: publisher, từng subscription hay một scope dùng chung?
3. Khi subscriber cancel, công việc upstream nào phải dừng?
4. Nếu completion/error xảy ra đồng thời với cancel, kết cục nào được ghi nhận?
5. Cleanup chạy một lần hay có thể được gọi từ nhiều đường?
6. Khi cleanup thất bại, lỗi được báo ở đâu nếu subscriber đã hủy?

## 4. Java Flow và giao thức Subscription

Java `Flow` được đưa vào JDK 9 và cung cấp các interface `Flow.Publisher`, `Flow.Subscriber` và `Flow.Subscription` trong `java.util.concurrent`. Mô hình này tương thích về ý tưởng với Reactive Streams.

Một `Publisher` gọi `onSubscribe(subscription)` để cấp subscription cho subscriber. Subscriber dùng:

- `request(n)` để yêu cầu tối đa thêm `n` phần tử theo backpressure.
- `cancel()` để hủy subscription và yêu cầu publisher ngừng phát dữ liệu.

`request(n)` phải dùng số dương; giá trị không hợp lệ được xử lý theo hợp đồng của Flow. `cancel()` nên được gọi khi không còn nhu cầu, và implementation cần coi nhiều lần cancel là một thao tác an toàn/idempotent.

### 4.1. Ví dụ subscriber chỉ cần một số phần tử giới hạn

Đoạn mã sau minh họa một subscriber yêu cầu từng phần tử và hủy sau khi đã nhận đủ số lượng. Mã dùng Java 9 trở lên vì `java.util.concurrent.Flow` thuộc JDK 9+.

```java
import java.util.concurrent.Flow;

final class TakeSubscriber<T> implements Flow.Subscriber<T> {
    private final long limit;
    private Flow.Subscription upstream;
    private long received;

    TakeSubscriber(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }
        this.limit = limit;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.upstream = subscription;
        if (limit == 0) {
            subscription.cancel();
        } else {
            subscription.request(1);
        }
    }

    @Override
    public void onNext(T item) {
        // Bỏ qua tín hiệu in-flight nếu đã đạt giới hạn.
        if (received >= limit) {
            upstream.cancel();
            return;
        }

        try {
            consume(item);
        } catch (RuntimeException error) {
            upstream.cancel();
            report(error);
            return;
        }

        received++;

        if (received >= limit) {
            upstream.cancel();
        } else {
            upstream.request(1);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        reportCompletion();
    }

    private void consume(T item) {
        System.out.println(item);
    }

    private void report(Throwable error) {
        error.printStackTrace();
    }

    private void reportCompletion() {
        System.out.println("completed");
    }
}
```

Đây là ví dụ minh họa; `report(error)` chỉ ghi nhận lỗi tại subscriber, không chuyển lỗi thành `onError` cho một subscriber khác. Mã cũng chưa mô hình hóa arbitration giữa nhiều tín hiệu lỗi đồng thời hoặc đồng bộ hóa state cho một publisher tùy biến. Trong implementation thực tế, cần hủy upstream khi xử lý downstream thất bại và bảo vệ state nếu callback có thể đến từ nhiều thread theo contract của nguồn.

### 4.2. Cancel là yêu cầu dừng, không phải terminal callback

Subscriber gọi `cancel()` để ngừng nhận thêm phần tử. Publisher phải hướng tới việc ngừng phát tín hiệu và dừng công việc liên quan, nhưng có thể vẫn tồn tại tín hiệu đã ở trên đường truyền hoặc callback đang chạy khi cancellation được gửi.

Vì vậy, downstream và upstream phải phối hợp để tránh phát sinh tài nguyên mới sau khi đã biết subscription bị hủy, đồng thời chấp nhận một lượng công việc đang in-flight có thể cần hoàn tất hoặc được bỏ an toàn.

## 5. Cancellation propagation qua pipeline

Một pipeline có thể gồm nhiều operator:

```mermaid
flowchart LR
    A[Source publisher] --> B[Decode]
    B --> C[Filter]
    C --> D[Buffer]
    D --> E[Map]
    E --> F[Subscriber]
    F -. cancel .-> E
    E -. cancel upstream .-> D
    D -. cancel upstream .-> C
    C -. cancel upstream .-> B
    B -. cancel upstream .-> A
```

Khi downstream hủy, mỗi operator cần truyền cancellation về upstream và giải phóng state riêng của nó: buffer, queue, timer, scheduled task, cursor hoặc subscription phụ.

### 5.1. Mỗi operator có trách nhiệm riêng

- `map` thường không giữ nhiều state, nhưng phải ngừng lập lịch xử lý thêm khi bị hủy.
- `buffer` cần bỏ hoặc giải phóng phần tử đang giữ theo policy.
- `window` cần đóng các window đang mở và hủy nguồn phụ nếu có.
- `merge` cần hủy mọi inner subscription còn hoạt động.
- `flatMap` cần hủy các inner publisher theo semantics concurrency của operator.
- `timeout` cần hủy upstream khi deadline hết.
- `retry` phải dừng việc tạo subscription mới nếu downstream đã hủy.

Không phải mọi operator đều chỉ có một upstream. Operator kết hợp nhiều nguồn cần quản lý tất cả subscription con.

### 5.2. Cancellation phải đi qua boundary bất đồng bộ

Nếu operator chuyển công việc sang executor, scheduler hoặc queue, nó cần giữ handle để hủy task hoặc bỏ item chưa chạy. Chỉ hủy subscription upstream nhưng để hàng nghìn task đã enqueue tiếp tục chạy vẫn có thể tiêu tốn tài nguyên sau khi downstream không còn quan tâm.

## 6. Cancellation thường là cooperative và best-effort

Cancellation không giống việc tắt nguồn điện của mọi worker. Publisher có thể đang:

- Chờ một system call không thể hủy ngay.
- Chạy một callback đồng bộ dài.
- Chờ remote service chưa hỗ trợ cancel.
- Xử lý một batch đã được lấy khỏi queue.
- Ghi dữ liệu mà transaction đã commit.

Do đó, cancellation thường yêu cầu công việc kiểm tra trạng thái hủy tại các điểm an toàn và dừng càng sớm càng tốt. Hợp đồng nên nói rõ latency kỳ vọng, công việc nào có thể dừng, công việc nào không thể dừng và cleanup nào vẫn phải hoàn tất.

### 6.1. In-flight signal và race

Một `onNext` có thể đã được lên lịch trước khi `cancel()` đến. Tùy timing, callback có thể đang chạy hoặc đã được đưa vào queue. Publisher cần ngăn phát thêm tín hiệu mới sau khi đã xử lý cancellation, nhưng không phải mọi công việc đang chạy đều có thể bị thu hồi tức thì.

Subscriber nên thiết kế callback idempotent hoặc kiểm tra trạng thái khi việc xử lý muộn có thể gây tác dụng phụ. Với dữ liệu nhạy cảm, cần tránh để callback đã hủy tiếp tục phát sinh thao tác không còn được phép.

### 6.2. Cancellation không phải rollback

Nếu một phần tử đã làm phát sinh email, payment request hoặc database commit, gọi `cancel()` không tự động hoàn tác những hành động đó. Hủy subscription chỉ dừng công việc còn lại theo khả năng của publisher. Muốn đảo ngược nghiệp vụ đã thực hiện, cần transaction rollback trong phạm vi còn mở hoặc một quy trình compensation riêng.

## 7. Race giữa cancel và terminal signal

Cancellation có thể đến gần cùng lúc với `onComplete` hoặc `onError`. Ví dụ, client ngắt kết nối đúng lúc nguồn phát phần tử cuối cùng.

Một implementation cần định nghĩa:

- State nào thắng khi hai sự kiện cạnh tranh?
- Cleanup có được gọi hai lần không?
- Lỗi cleanup được báo qua kênh nào?
- Có phát `onComplete`/`onError` sau khi cancel đã được chấp nhận không?
- Một callback đã bắt đầu có được phép hoàn tất không?

### 7.1. Terminal state chỉ được chốt một lần

Thường dùng atomic state transition hoặc lock để chỉ một kết cục được ghi nhận. Các đường completion, error và cancel có thể cùng yêu cầu cleanup, nhưng cleanup phải được bảo vệ bằng cơ chế once-only hoặc idempotent.

### 7.2. Cleanup không nên phụ thuộc vào một callback duy nhất

Nếu cleanup chỉ được gọi trong `onComplete`, resource sẽ rò khi subscriber cancel hoặc publisher lỗi. Nếu chỉ cleanup ở `cancel`, resource sẽ rò khi stream hoàn tất tự nhiên. Cần một lifecycle hook bao phủ mọi terminal path và phân biệt nguyên nhân nếu nghiệp vụ cần.

## 8. Ai sở hữu resource và resource sống bao lâu?

Quy tắc quan trọng nhất là xác định owner. Resource có thể thuộc:

- Publisher dùng chung.
- Một subscription cụ thể.
- Một operator trung gian.
- Một request hoặc task scope bên ngoài.
- Một connection pool hoặc application lifecycle.

Ví dụ, một file stream tạo riêng cho mỗi subscriber thường thuộc subscription đó. Khi subscriber hủy hoặc hoàn tất, file handle cần được đóng. Ngược lại, một connection pool dùng chung không được đóng chỉ vì một subscriber rời đi.

### 8.1. Resource per subscription

Nếu mỗi subscriber cần cursor riêng, hãy tạo cursor khi subscribe hoặc khi subscription thực sự bắt đầu, không tạo một cursor duy nhất khi dựng publisher rồi chia sẻ cho mọi subscriber.

Một publisher có thể được subscribe nhiều lần. Nếu publisher giữ một `InputStream` đã mở và tái sử dụng, subscriber thứ hai có thể nhận stream đã tiêu thụ hoặc đã đóng. Factory per subscription tránh lỗi vòng đời này.

### 8.2. Shared/hot source

Một hot publisher có thể phát dữ liệu chung cho nhiều subscriber. Khi một subscriber cancel, không nhất thiết phải dừng source dùng chung. Chỉ khi subscriber cuối cùng rời đi hoặc owner bên ngoài yêu cầu shutdown thì source mới được ngắt, tùy policy như reference counting, `refCount` hoặc explicit dispose.

### 8.3. Ownership transfer

Nếu một operator nhận resource từ upstream, phải rõ operator chỉ mượn hay trở thành owner. Hai owner cùng đóng một resource có thể gây lỗi; không owner nào đóng thì gây leak. Hợp đồng nên quy định nơi tạo, nơi chuyển quyền và nơi cleanup.

## 9. Cleanup phải an toàn khi gọi lặp

Cleanup có thể được yêu cầu bởi cancel, error, completion, timeout hoặc shutdown. Các đường này có thể đua nhau. Vì vậy, thao tác release nên:

- Idempotent: gọi nhiều lần không làm hỏng trạng thái.
- Thread-safe nếu có thể bị gọi từ nhiều thread.
- Có timeout hoặc giới hạn nếu cleanup có thể block.
- Giải phóng mọi resource con dù một bước cleanup thất bại.
- Ghi nhận lỗi cleanup mà không che mất lỗi gốc.

Ví dụ:

```java
final class ResourceHandle implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            releaseUnderlyingResource();
        }
    }

    private void releaseUnderlyingResource() {
        // Close cursor/socket/file exactly once.
    }
}
```

Đây là mẫu đơn giản. Nếu `releaseUnderlyingResource()` có thể thất bại, implementation cần quyết định state sau lỗi: có cho retry không, có lưu lỗi để quan sát không và việc đặt `closed` trước khi release có phù hợp không. Với cleanup có retry, có thể cần state `CLOSING`, `CLOSED` và `FAILED` thay vì một boolean.

## 10. Java Stream: short-circuit và close là hai cơ chế khác nhau

Java `Stream` có intermediate operation lazy và một số terminal operation short-circuit như `findFirst`, `findAny`, `anyMatch` hoặc `limit` trong pipeline. Chúng có thể dừng duyệt phần tử khi đã đủ kết quả.

Tuy nhiên, `java.util.stream.Stream` không cung cấp giao thức `Subscription.cancel()` tương tự `Flow`. Short-circuit dừng việc duyệt pipeline theo semantics của terminal operation; nó không phải một cancellation protocol tổng quát cho mọi nguồn bất đồng bộ.

Ngoài ra, `Stream` có thể triển khai `AutoCloseable`. Gọi terminal operation không tự động gọi `close()` cho stream. Nếu nguồn giữ file hoặc resource khác, hãy đóng bằng try-with-resources:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

Path path = Path.of("orders.txt");

Optional<String> firstPaidOrder;
try (Stream<String> lines = Files.lines(path)) {
    firstPaidOrder = lines
        .filter(line -> line.contains("PAID"))
        .findFirst();
}
```

`findFirst()` có thể dừng duyệt khi tìm thấy kết quả. Khối try-with-resources vẫn đảm bảo `close()` được gọi khi ra khỏi scope, kể cả khi xử lý ném exception.

### 10.1. onClose handler

Stream cho phép đăng ký handler qua `onClose`. Handler chạy khi stream được đóng bằng `close()`, không phải chỉ vì terminal operation đã kết thúc. Nếu source cần release, không nên trông chờ short-circuit tự gọi `close()`.

### 10.2. Parallel Stream và công việc đang chạy

Parallel Stream có thể có task đang thực thi khi một short-circuit result đã được tìm thấy. Implementation quản lý việc dừng traversal nội bộ, nhưng không cung cấp handle cancel tùy ý cho từng task hoặc remote operation. Không đặt side effect không thể hoàn tác vào intermediate operation nếu semantics không bảo đảm số lần và thứ tự thực hiện.

## 11. Reactive cleanup hooks và resource-scoped publisher

Các thư viện Reactive thường cung cấp operator để gắn cleanup vào vòng đời subscription.

Trong Reactor, một số API thường dùng:

- `doOnCancel` để quan sát sự kiện cancel.
- `doFinally` để nhận kết cục `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL`.
- `using` để tạo resource cho subscription và cleanup khi sequence kết thúc hoặc bị hủy.
- `usingWhen` để quản lý cleanup bất đồng bộ, có thể tách đường complete, error và cancel.

Ví dụ Reactor minh họa resource riêng cho từng subscription:

```java
Flux<String> lines = Flux.using(
    () -> openCursor(),
    cursor -> readRows(cursor),
    Cursor::close
);
```

`openCursor()` được gọi khi subscription cần resource; `readRows` tạo publisher dùng cursor; `Cursor::close` là cleanup callback. API cụ thể và overload có thể khác theo version Reactor, nhưng nguyên tắc là resource supplier và cleanup cùng thuộc một lifecycle scope.

### 11.1. Cleanup bất đồng bộ

Nếu đóng connection hoặc gửi lệnh release cần I/O, cleanup có thể trả về publisher thay vì block thread đang xử lý signal. Reactor `usingWhen` cho phép định nghĩa cleanup publisher cho complete, error và cancel. Cần đặt timeout và quan sát lỗi cleanup để một remote release không treo vô hạn.

### 11.2. Không dùng doOnCancel thay cho resource ownership

`doOnCancel` hữu ích để log hoặc tăng metric, nhưng nếu resource cũng phải được giải phóng khi complete/error thì chỉ dùng hook cancel là chưa đủ. Dùng abstraction quản lý resource theo toàn bộ lifecycle.

### 11.3. Cleanup hook không nên phát sinh signal mới tùy tiện

Hook cuối vòng đời thường dùng để cleanup/observe. Nếu cần chạy công việc bất đồng bộ có kết quả hoặc lỗi riêng, hãy dùng operator quản lý resource/termination phù hợp thay vì khởi chạy fire-and-forget không được theo dõi.

## 12. Cancel propagation trong flatMap, merge và các nguồn con

Operator kết hợp nhiều publisher có thể giữ nhiều subscription đồng thời.

Ví dụ `flatMap` ánh xạ mỗi phần tử sang một publisher con. Khi downstream cancel, operator thường cần hủy subscription nguồn chính và các inner subscription đang hoạt động, đồng thời dọn queue chứa kết quả đã phát sinh.

Những câu hỏi cần kiểm tra:

- Có bao nhiêu inner subscription có thể hoạt động đồng thời?
- Cancel có truyền đến tất cả inner source không?
- Kết quả đã nằm trong queue được bỏ hay được drain?
- Resource của inner publisher được cleanup ở đâu?
- Nếu một inner source đã complete nhưng source khác còn chạy, operator giữ state nào?

Với `merge`, một lỗi ở một nguồn có thể hủy các nguồn còn lại tùy operator variant và error mode. Với delayed-error merge, operator có thể tiếp tục các nguồn khác rồi mới phát lỗi tổng hợp. Cancellation và error policy cần được hiểu riêng.

## 13. Backpressure và cancellation bổ trợ nhau

Backpressure điều tiết lượng dữ liệu downstream sẵn sàng nhận; cancellation nói rằng downstream không muốn tiếp tục nữa.

- `request(n)` giới hạn demand.
- `cancel()` kết thúc nhu cầu.
- Buffer giữ phần tử đã được upstream phát nhưng downstream chưa tiêu thụ.
- Overflow policy quyết định xử lý khi buffer đầy.

Khi cancel, operator cần dừng yêu cầu demand mới, hủy upstream và xử lý phần tử đang buffer theo hợp đồng. Chỉ ngừng gọi `request` mà không cancel có thể làm upstream giữ resource hoặc tiếp tục công việc tùy nguồn.

### 13.1. Buffer và queue cleanup

Queue có thể giữ object lớn, direct buffer hoặc reference đến resource. Khi subscription bị hủy, phải giải phóng/clear state nếu không còn owner khác. Nếu queue dùng pooled buffer, cần trả buffer về pool đúng một lần.

### 13.2. Prefetch

Operator có thể yêu cầu trước nhiều phần tử để tăng throughput. Khi cancel, một phần dữ liệu đã prefetch có thể chưa được downstream xử lý. Cần bảo đảm chúng không bị xử lý side effect sau cancellation ngoài hợp đồng.

## 14. Timeout, deadline và cancellation

Timeout là điều kiện thời gian; cancellation là hành động dừng công việc. Timeout operator thường phát lỗi timeout xuống downstream và đồng thời cancel upstream. Nhưng timeout không phải lúc nào cũng đồng nghĩa caller chủ động cancel.

Phân biệt:

- **Per-item timeout:** một khoảng thời gian tối đa chờ phần tử kế tiếp.
- **Overall deadline:** tổng thời gian tối đa cho toàn subscription/request.
- **Idle timeout:** hủy khi không có hoạt động trong một khoảng thời gian.
- **External cancellation:** client hoặc caller chủ động hủy.
- **Shutdown cancellation:** application scope yêu cầu dừng.

### 14.1. Truyền deadline xuống upstream

Nếu chỉ đặt timeout ở client mà remote service vẫn tiếp tục xử lý, tài nguyên vẫn bị tiêu thụ. Khi có thể, truyền deadline hoặc cancellation token qua các service boundary để upstream dừng phần công việc không còn cần thiết.

### 14.2. Dùng deadline chung thay vì cộng timeout độc lập

Nếu request gọi nhiều service tuần tự, mỗi service có timeout 5 giây có thể làm tổng request kéo dài hơn 5 giây. Một deadline tuyệt đối cho toàn request giúp mỗi bước biết thời gian còn lại và tránh tiếp tục công việc sau khi caller đã hết thời gian chờ.

### 14.3. Timeout không thay thế cleanup

Timeout chỉ kích hoạt một đường kết thúc. Resource vẫn cần được đóng trong cleanup path. Test timeout phải xác minh không chỉ có lỗi timeout mà cả cursor, socket, timer và task đã được release hoặc đánh dấu cleanup pending đúng cách.

## 15. Java Future, interruption và cancellation token

Trong Java concurrency, `Future.cancel(mayInterruptIfRunning)` yêu cầu hủy task; nếu task đang chạy và tham số là `true`, implementation có thể interrupt thread thực hiện. Interrupt là tín hiệu cooperative: code cần kiểm tra interrupt hoặc xử lý `InterruptedException` để dừng.

Không nên nuốt `InterruptedException` rồi tiếp tục chạy như không có gì. Nếu không thể truyền exception lên, thường cần khôi phục trạng thái interrupt bằng `Thread.currentThread().interrupt()` trước khi kết thúc hoặc chuyển quyền xử lý.

`CompletableFuture.cancel(true)` làm future chuyển sang trạng thái bị hủy, nhưng không bảo đảm công việc nền hoặc I/O bên dưới bị dừng/interrupt. Cần kiểm tra API thực thi thực tế và truyền cancellation token tới dependency nếu muốn dừng công việc nguồn.

### 15.1. Cancellation token

Một token có thể được truyền qua nhiều tầng:

```java
interface CancellationToken {
    boolean isCancelled();
    void throwIfCancelled();
}
```

Worker kiểm tra token tại các điểm an toàn: trước batch mới, trước remote call hoặc giữa các bước xử lý. Token không tự dừng code; nó là giao ước để các thành phần hợp tác.

### 15.2. Structured cancellation

Trong một task scope, các công việc con nên có lifecycle gắn với công việc cha. Khi cha bị hủy hoặc thất bại, các task con liên quan được yêu cầu dừng và scope chờ cleanup theo policy. Điều này tránh task con tiếp tục chạy vô chủ sau khi request gốc đã kết thúc.

## 16. Cancellation không hoàn tác side effect

Giả sử một stream đọc danh sách đơn hàng rồi gửi yêu cầu thanh toán từng đơn. Subscriber cancel sau đơn thứ ba.

Cancellation có thể ngăn các đơn tiếp theo được xử lý, nhưng không tự đảo ngược ba yêu cầu đã gửi. Một request có thể đã được remote service nhận dù caller chưa nhận response; trạng thái kết quả có thể không rõ.

Đối với side effect:

- Dùng idempotency key để retry an toàn.
- Ghi trạng thái từng item để biết bước nào đã commit.
- Phân biệt `CANCEL_REQUESTED` với `CANCELLED` hoàn tất.
- Dùng compensation nếu nghiệp vụ hỗ trợ hoàn tác.
- Không báo “đã hủy toàn bộ” nếu một số side effect đã commit.
- Thiết kế checkpoint/resume nếu batch có thể tiếp tục sau đó.

### 16.1. Transaction boundary

Nếu mỗi item được xử lý trong transaction riêng, cancel giữa batch không rollback các transaction đã commit. Nếu cả batch nằm trong một transaction còn mở, cancellation có thể khiến transaction rollback khi transaction manager được cấu hình như vậy. Đây là semantics của transaction boundary, không phải bảo đảm chung của subscription cancellation.

### 16.2. Saga và compensation

Với workflow nhiều bước, một bước đã hoàn tất có thể cần bước bù như refund, release reservation hoặc revoke allocation. Compensation là hành động nghiệp vụ mới, có thể thất bại và cần retry/đối soát. Nó không giống rollback nguyên tử.

## 17. Resource lồng nhau: file, cursor, connection và transaction

Một subscription có thể sở hữu nhiều resource theo thứ tự phụ thuộc:

```text
request scope
  -> database connection
      -> transaction
          -> cursor
              -> row buffer
```

Cleanup thường cần giải phóng resource con trước resource cha: đóng cursor, kết thúc transaction theo commit/rollback policy, rồi trả connection về pool. Nếu đóng connection trước cursor, driver có thể không giải phóng cursor đúng cách hoặc cleanup lỗi khó chẩn đoán.

### 17.1. Close order và exception suppression

Try-with-resources của Java đóng resource theo thứ tự ngược với thứ tự khai báo. Nếu thân khối ném exception và `close()` cũng ném exception, exception khi close có thể được giữ dưới dạng suppressed exception. Đây là một lý do nên dùng try-with-resources cho resource đồng bộ có `AutoCloseable`.

### 17.2. Async cleanup

Resource như remote lease hoặc subscription broker có thể cần một lệnh release bất đồng bộ. Đừng block event-loop thread để chờ cleanup nếu framework yêu cầu non-blocking. Dùng API async cleanup và quan sát thời gian/ lỗi release.

### 17.3. Cleanup timeout và leak policy

Nếu cleanup treo, scope có thể cần deadline riêng. Sau timeout, hệ thống nên ghi nhận resource chưa được release và có cơ chế phục hồi như lease expiration hoặc connection eviction. Không nên giả vờ cleanup đã thành công chỉ vì caller đã ngừng chờ.

## 18. Shared subscription và reference counting

Khi nhiều subscriber chia sẻ một upstream, cancellation của một subscriber không nhất thiết dừng nguồn chung.

Một policy reference-count có thể:

1. Tăng số subscriber khi subscribe.
2. Giảm khi subscriber complete, error hoặc cancel.
3. Khi số lượng về 0, hủy kết nối upstream và release resource nếu policy yêu cầu.

Các vấn đề cần quyết định:

- Có khoảng grace period trước khi disconnect để subscriber mới có thể tham gia không?
- Subscriber mới có nhận dữ liệu từ đầu hay chỉ nhận phần tiếp theo?
- Khi source reconnect, có tạo resource mới không?
- Một subscriber chậm có làm chậm tất cả subscriber khác không?
- Ai sở hữu lifecycle của hot source: application hay nhóm subscriber?

Không dùng reference counting cho mọi nguồn. Một message consumer có thể cần sống theo application lifecycle dù tạm thời không có subscriber; một file cursor riêng thường nên đóng ngay khi subscription duy nhất kết thúc.

## 19. Cancellation qua network và service boundary

Khi HTTP client đóng response hoặc gửi cancel, server có thể nhận disconnect notification, nhưng không phải mọi framework hay remote protocol đều chuyển nó thành cancellation cho mọi tác vụ downstream.

Một request server có thể đã:

- Gửi query database.
- Gửi message vào broker.
- Gọi service thanh toán.
- Đưa công việc vào background queue.

Ngắt kết nối client không tự động thu hồi các side effect đó. Hệ thống cần correlation ID, cancellation endpoint/token hoặc deadline được truyền xuống các dependency khi phù hợp.

### 19.1. Cancel remote call

Nếu client library hỗ trợ cancel request, hãy xác định nó chỉ đóng socket, gửi protocol cancel hay yêu cầu server dừng computation. Các hành vi này khác nhau. Server có thể tiếp tục xử lý nếu đã nhận request và không hỗ trợ cooperative cancellation.

### 19.2. Background job khác request subscription

Nếu công việc đã được chấp nhận như một job bền vững, việc client ngắt kết nối thường không nên tự động hủy job. Cần một API/job state riêng để người dùng yêu cầu cancel; job worker xử lý cancellation theo checkpoint và side-effect policy.

## 20. Graceful shutdown và vòng đời ứng dụng

Khi ứng dụng shutdown, cần dừng nhận subscription mới, yêu cầu subscription đang chạy kết thúc theo deadline, rồi giải phóng resource dùng chung.

Một trình tự thường gặp:

1. Ngừng nhận request hoặc subscription mới.
2. Ngừng phát demand hoặc nhận message mới từ nguồn.
3. Cho công việc đang chạy một khoảng thời gian hoàn tất (*grace period*).
4. Hủy các subscription/task còn lại khi hết deadline.
5. Chờ cleanup bất đồng bộ trong giới hạn.
6. Đóng pool, scheduler, connection và executor dùng chung.
7. Ghi nhận resource không thể release trước khi process thoát.

Không đóng connection pool trước khi subscription còn đang dùng connection đã được hủy/cleanup. Ngược lại, không chờ vô hạn một stream không bao giờ complete.

### 20.1. Graceful completion khác force cancellation

Graceful shutdown có thể ngừng nhận việc mới nhưng để việc đang chạy hoàn tất. Force cancellation được dùng khi deadline kết thúc hoặc hệ thống cần dừng ngay. Hai mode nên có metric và log riêng.

## 21. Observability: biết subscription đang sống và cleanup ra sao

Một hệ thống stream cần theo dõi lifecycle, không chỉ throughput.

Metric hữu ích:

- Số subscription active theo source/operator.
- Số subscription complete, error, cancel.
- Cancellation latency từ lúc yêu cầu tới lúc upstream ngừng phát.
- Số phần tử hoặc task còn in-flight sau cancel.
- Cleanup duration và cleanup failure count.
- Số resource đang mở: cursor, socket, file handle, lease.
- Buffer size và số item bị bỏ khi cancel.
- Timeout, client disconnect và shutdown cancellation count.
- Task tiếp tục chạy sau khi scope cha đã kết thúc.

Log/trace có thể gắn:

- Subscription ID và correlation/trace ID.
- Cancellation reason: user, timeout, downstream short-circuit, shutdown.
- Operator/source bị hủy.
- Resource owner và cleanup outcome.
- Số item đã xử lý và số item chưa xử lý.

Không đưa ID người dùng hoặc payload nhạy cảm vào metric label có cardinality cao. Dùng nhóm nguồn/operator và gắn chi tiết cần thiết vào trace/log có kiểm soát quyền.

## 22. Kiểm thử cancellation và cleanup

Test không nên chỉ xác minh rằng `cancel()` được gọi. Cần xác minh upstream thực sự ngừng công việc và resource được release.

| Kịch bản | Điều cần xác minh |
|---|---|
| Cancel trước phần tử đầu | Không bắt đầu hoặc dừng nguồn theo contract; resource được đóng |
| Cancel sau vài phần tử | Không xử lý thêm phần tử mới ngoài phần in-flight cho phép |
| Cancel khi buffer đầy | Queue/buffer được xử lý và memory được giải phóng |
| Cancel inner publisher | Mọi inner subscription liên quan được hủy |
| Complete bình thường | Cleanup chạy đúng một lần |
| Error từ upstream | Cleanup chạy; lỗi gốc vẫn được giữ |
| Cleanup tự lỗi | Lỗi được quan sát mà không che mất lỗi chính |
| Cancel và complete đua nhau | Terminal state chỉ được chốt một lần; cleanup không double-release |
| Timeout | Upstream được cancel và resource được release |
| Client disconnect | Cancellation/deadline được truyền xuống dependency theo thiết kế |
| Shared source | Một subscriber cancel không làm hỏng subscriber khác |
| Last subscriber leaves | Shared resource disconnect theo policy |
| Application shutdown | Subscription dừng trong grace period/deadline |
| Repeated cancel | Không double-close hoặc làm hỏng state |
| Slow cleanup | Timeout/metric và recovery policy hoạt động |

### 22.1. Dùng latch thay vì sleep tùy ý

Để kiểm thử race, dùng `CountDownLatch`, barrier hoặc test scheduler để điều khiển thời điểm publisher phát signal, subscriber cancel và cleanup bắt đầu. `Thread.sleep` thường làm test chậm và không ổn định.

### 22.2. Test cleanup đúng một lần

Dùng counter hoặc fake resource để xác minh close count bằng một sau các đường complete, error, cancel và race. Đồng thời test nhiều lần gọi cancel và callback cleanup lặp.

### 22.3. Virtual time cho timeout

Với reactive library có virtual scheduler, tăng thời gian giả để kích hoạt timeout mà không phải chờ thời gian thực. Sau timeout, xác minh upstream subscription bị cancel và resource đã release.

### 22.4. Leak test

Sau nhiều lần subscribe/cancel, kiểm tra số cursor/socket/task active quay về mức nền. Một lần test đơn lẻ có thể không phát hiện leak tích lũy; chạy lặp nhiều subscription giúp phát hiện resource không được thu hồi.

## 23. Những anti-pattern thường gặp

- Chỉ cleanup trong `onComplete`, quên error và cancel.
- Tạo file/socket/cursor ngay khi dựng publisher rồi không có owner rõ.
- Chia sẻ một single-use resource cho nhiều subscriber.
- Coi `cancel()` là rollback của database hoặc remote service.
- Dùng `doOnCancel` làm hook duy nhất dù stream có thể complete/error.
- Cleanup blocking trên event-loop thread.
- Nuốt interrupt rồi tiếp tục xử lý.
- Cancel subscriber này làm dừng nhầm hot source dùng chung.
- Để retry tạo subscription mới sau khi downstream đã cancel.
- Không clear buffer/queue hoặc hủy task đã enqueue.
- Ghi log “cancelled” ngay khi nhận yêu cầu dù cleanup chưa hoàn tất.
- Không có timeout cho asynchronous cleanup.

## 24. Checklist thiết kế cancellation và resource lifecycle

1. Ai sở hữu từng resource: publisher, subscription, operator hay application scope?
2. Resource được tạo khi build, subscribe hay khi demand xuất hiện?
3. Publisher có thể được subscribe nhiều lần không; mỗi subscription có resource riêng không?
4. Cancel có truyền qua mọi operator, inner publisher, scheduler và remote boundary không?
5. Công việc in-flight có thể kéo dài bao lâu sau cancel?
6. `cancel()` có idempotent và thread-safe không?
7. Completion, error, cancel và shutdown đều đi qua cleanup path nào?
8. Cleanup có thể được gọi đồng thời hoặc nhiều lần không?
9. Cleanup có blocking hoặc bất đồng bộ; có timeout và error reporting không?
10. Buffer, queue, timer, task và pooled object được giải phóng thế nào?
11. Shared source chỉ disconnect khi nào: một subscriber hay subscriber cuối cùng?
12. Java Stream có được đóng bằng try-with-resources khi source giữ resource không?
13. Timeout và deadline có được truyền xuống upstream không?
14. Interruption/cancellation token có được các worker hợp tác kiểm tra không?
15. Side effect đã commit được ghi nhận, idempotent hoặc compensation ra sao?
16. Graceful shutdown có grace period và force-cancel deadline không?
17. Metric có phân biệt complete, error, cancel và cleanup failure không?
18. Test có bao phủ cancel sớm, race, nested publisher, shared source và resource leak không?

Hủy đăng ký là một phần của semantics và vận hành stream. Subscription xác định nhu cầu nhận dữ liệu; cancellation yêu cầu upstream dừng; mỗi operator phải truyền tín hiệu và giải phóng state; resource cần owner và cleanup path bao phủ completion, error, cancel và shutdown. Vì cancellation thường cooperative và có thể đua với công việc đang chạy, hệ thống phải phân biệt yêu cầu hủy với hủy hoàn tất, đồng thời xử lý side effect đã commit bằng transaction hoặc compensation riêng. Khi lifecycle được mô tả rõ, pipeline khai báo có thể dừng đúng lúc, tránh rò rỉ tài nguyên và giữ được tính đúng đắn ngay cả khi request kết thúc bất ngờ.
