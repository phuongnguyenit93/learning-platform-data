# Hủy đăng ký và giải phóng tài nguyên

Trong một pipeline bất đồng bộ, subscriber có thể không còn cần dữ liệu trước khi publisher kết thúc tự nhiên. Người dùng đóng màn hình, request hết thời gian, một nhánh downstream thất bại hoặc ứng dụng bắt đầu shutdown đều có thể khiến việc nhận thêm dữ liệu trở nên lãng phí. Khi đó, subscriber cần hủy đăng ký (cancellation) và các thành phần sở hữu tài nguyên phải giải phóng những gì không còn được sử dụng.

Trong Java Flow API, subscriber nhận một đối tượng Subscription qua onSubscribe. Subscription cung cấp hai thao tác chính: request(n) để báo nhu cầu nhận thêm phần tử và cancel() để yêu cầu publisher dừng việc phát dữ liệu tới subscriber đó. Hủy subscription là tín hiệu điều khiển vòng đời. Nó không tự động đóng mọi file, socket, database cursor hay executor trong ứng dụng; việc giải phóng phải tuân theo quyền sở hữu tài nguyên của từng thành phần.

Bài học thuộc chương **Flow và Reactive Streams** của module DATAFLOW_PROGRAMMING. Trọng tâm là vòng đời subscription, thời điểm hủy, truyền cancellation qua các operator, đóng tài nguyên đúng chủ sở hữu, xử lý race giữa cancel và signal, và kiểm thử để tránh rò rỉ tài nguyên.

## 1. Vì sao cần hủy đăng ký?

Một publisher có thể phát dữ liệu liên tục hoặc tạo ra dữ liệu bằng cách đọc từ một resource. Nếu subscriber không còn quan tâm nhưng publisher vẫn tiếp tục làm việc, hệ thống có thể:
- Tiếp tục đọc file hoặc database cursor mà không ai sử dụng.
- Giữ socket, connection hoặc subscription upstream lâu hơn cần thiết.
- Tiếp tục thực hiện request HTTP và tính toán tốn CPU.
- Giữ buffer chứa phần tử mà downstream đã bỏ đi.
- Giữ reference tới subscriber, callback và object graph khiến garbage collector không thu hồi được.
- Gây tải không cần thiết cho service upstream.
- Làm shutdown kéo dài vì tác vụ không nhận được tín hiệu dừng.

Cancellation giúp giới hạn thời gian sống của một luồng dữ liệu theo nhu cầu thực tế. Nó cũng là một phần của flow control: subscriber có thể ngừng nhận khi không còn demand, không còn người dùng hoặc đã đạt giới hạn kết quả.

Ví dụ, giao diện tìm kiếm chỉ hiển thị 20 kết quả đầu tiên. Khi đã nhận đủ 20 phần tử, subscriber có thể cancel để publisher dừng truy vấn hoặc đọc dữ liệu tiếp theo nếu implementation hỗ trợ hủy nguồn.

## 2. Vòng đời cơ bản của Flow

Flow API trong JDK định nghĩa bốn interface chính:
- Publisher phát các phần tử.
- Subscriber nhận signal.
- Subscription nối subscriber với publisher và điều khiển demand/cancellation.
- Processor vừa là Subscriber vừa là Publisher, có thể biến đổi luồng.

Vòng đời cơ bản:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(n)
    P->>S: onNext(item)
    P->>S: onNext(item)
    S->>P: cancel()
    Note over P,S: Publisher dừng phát theo subscription đã hủy
~~~

Trình tự quan trọng:
1. Publisher gọi onSubscribe để cung cấp Subscription.
2. Subscriber giữ Subscription nếu muốn tiếp tục nhận dữ liệu.
3. Subscriber gọi request(n) để phát tín hiệu demand.
4. Publisher phát onNext theo protocol và demand.
5. Subscriber có thể gọi cancel bất kỳ lúc nào sau khi nhận Subscription.
6. Publisher cần dừng phát cho subscription đó và thực hiện cleanup thuộc quyền sở hữu của nó.

Một subscription chỉ đại diện cho mối quan hệ giữa một publisher và một subscriber. Hủy subscription của một subscriber không có nghĩa là đóng publisher cho tất cả subscriber khác.

## 3. request(n) và cancel() có ý nghĩa khác nhau

Hai phương thức trên Subscription không thể thay thế nhau.

| Thao tác | Ý nghĩa | Trạng thái luồng |
|---|---|---|
| request(n) với n lớn hơn 0 | Báo số phần tử subscriber sẵn sàng nhận thêm | Subscription vẫn hoạt động |
| cancel() | Yêu cầu dừng việc phát dữ liệu tới subscriber này | Subscription chuyển sang trạng thái đã hủy |
| Không gọi request | Không tạo thêm demand | Publisher không được phát thêm phần tử vượt demand |
| request sau cancel | Không khôi phục subscription đã hủy | Không nên mong đợi dữ liệu tiếp tục |

request điều khiển lượng dữ liệu được phép phát. cancel kết thúc nhu cầu nhận dữ liệu. Nếu subscriber tạm thời chưa sẵn sàng nhưng vẫn muốn nhận sau đó, nó có thể ngừng yêu cầu thêm phần tử và tiếp tục request khi xử lý xong. Nếu subscriber không còn quan tâm tới luồng, nó cần cancel.

Không dùng request(0) hoặc số âm để biểu thị hủy. Theo Reactive Streams protocol, request phải có số dương; request không hợp lệ là lỗi protocol. Dùng cancel để kết thúc subscription.

## 4. Cancellation là yêu cầu bất đồng bộ, không phải lệnh dừng tức thời

Gọi cancel không đồng nghĩa mọi hoạt động đã dừng ngay tại thời điểm phương thức trả về. Publisher có thể đang:
- Đọc một phần tử từ nguồn.
- Chạy callback onNext.
- Đợi một lời gọi I/O không hỗ trợ cancellation.
- Đưa một task vào executor.
- Có một signal đã được xếp hàng hoặc đang trên đường tới subscriber.

Vì vậy cancellation thường là yêu cầu hợp tác. Publisher phải ngừng phát signal trong thời gian phù hợp và giải phóng resource khi có thể, nhưng công việc đang chạy có thể cần một điểm kiểm tra cancellation hoặc API hủy riêng.

Không nên giả định cancel sẽ interrupt thread đang thực thi onNext. Flow.Subscription không hứa rằng thread nào sẽ gọi signal hoặc cancel sẽ interrupt thread đó. Nếu một tác vụ blocking cần dừng, implementation phải kết nối cancellation với cơ chế của resource, chẳng hạn cancel HTTP call, đóng channel hoặc hủy database statement.

## 5. Hủy subscription không nhất thiết gửi onComplete hoặc onError

onComplete và onError là terminal signals do publisher gửi để thông báo luồng kết thúc tự nhiên hoặc kết thúc do lỗi. Subscriber gọi cancel chủ động chấm dứt mối quan hệ nhận dữ liệu. Không cần chờ thêm onComplete để xác nhận cancellation.

Sau cancel, subscriber không nên chờ một terminal signal như acknowledgment. Publisher có trách nhiệm dừng phát cho subscription đã hủy; các signal đã bắt đầu hoặc đang cạnh tranh với cancellation cần được xử lý theo protocol và implementation. Vì thế callback của subscriber vẫn phải an toàn khi có một signal đang chạy đồng thời với thao tác hủy từ thread khác.

Nếu cần xác nhận một resource đã đóng hoàn toàn, hãy cung cấp một completion mechanism riêng như CompletableFuture<Void>, latch hoặc lifecycle callback. Đừng dùng giả định rằng cancel trả về nghĩa là mọi cleanup bất đồng bộ đã xong.

## 6. Ai sở hữu tài nguyên?

Cancellation chỉ an toàn khi mỗi tài nguyên có chủ sở hữu rõ ràng. Một pipeline có thể chứa nhiều loại resource:
- Source sở hữu file, socket, database cursor hoặc broker consumer.
- Publisher sở hữu buffer, task phát dữ liệu và registration của subscriber.
- Operator sở hữu state, timer hoặc queue riêng.
- Subscriber sở hữu resource phục vụ việc xử lý đầu ra, chẳng hạn writer hoặc transaction do subscriber mở.
- Executor hoặc scheduler thường thuộc application/service scope, không thuộc một subscription đơn lẻ.

Quy tắc thực tế: thành phần mở hoặc tạo resource thường chịu trách nhiệm đóng nó, trừ khi ownership được chuyển giao rõ ràng. Subscriber cancel thì publisher cleanup resource upstream mà publisher sở hữu. Subscriber cleanup resource cục bộ của chính nó. Một operator ở giữa phải cleanup state và chuyển cancellation tới upstream theo đúng semantics.

Không đóng một shared resource chỉ vì một subscriber rời đi nếu publisher hoặc subscriber khác vẫn cần nó. Với tài nguyên dùng chung, cần reference counting, lease hoặc một owner cấp cao hơn quản lý vòng đời.

## 7. Subscription.cancel nên idempotent

Cancellation có thể được yêu cầu từ nhiều nơi: người dùng đóng màn hình, timeout kích hoạt, một nhánh lỗi hoặc service bắt đầu shutdown. Các tín hiệu này có thể đến gần như đồng thời.

Một implementation tốt cần coi cancel là thao tác idempotent: gọi nhiều lần không làm hỏng trạng thái và không giải phóng cùng một resource nhiều lần. Cách triển khai phổ biến là dùng AtomicBoolean để chỉ một caller thực hiện cleanup:

~~~java
private final AtomicBoolean cancelled = new AtomicBoolean();

@Override
public void cancel() {
    if (!cancelled.compareAndSet(false, true)) {
        return;
    }

    stopSource();
    closeOwnedResources();
}
~~~

Trong code thực tế, stopSource và closeOwnedResources cần xử lý exception, đồng thời không giữ lock trong lúc gọi callback bên ngoài hoặc chờ I/O. Nếu cleanup bất đồng bộ, hãy lưu lại completion stage để owner có thể chờ khi shutdown.

Cancellation cũng nên là trạng thái đơn điệu: từ active chuyển sang cancelled, không chuyển ngược về active. Muốn nhận lại dữ liệu, subscriber phải tạo một subscription mới theo API của publisher.

## 8. Subscriber chủ động hủy sau một số phần tử

Một trường hợp đơn giản là subscriber chỉ cần một số lượng phần tử giới hạn. Ví dụ nhận tối đa ba kết quả rồi dừng.

~~~java
import java.util.concurrent.Flow;
import java.util.concurrent.atomic.AtomicInteger;

final class FirstThreeSubscriber<T> implements Flow.Subscriber<T> {
    private final int limit;
    private final AtomicInteger received = new AtomicInteger();
    private Flow.Subscription subscription;

    FirstThreeSubscriber(int limit) {
        this.limit = limit;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        System.out.println("received: " + item);

        int count = received.incrementAndGet();
        if (count >= limit) {
            subscription.cancel();
            return;
        }

        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("stream failed: " + error);
    }

    @Override
    public void onComplete() {
        System.out.println("stream completed");
    }
}
~~~

Subscriber yêu cầu một phần tử ban đầu, rồi chỉ request phần tử kế tiếp sau khi xử lý xong phần tử hiện tại. Khi đạt limit, nó cancel và không tạo thêm demand.

Ví dụ minh họa này giả định publisher tuân thủ protocol và gọi onSubscribe đúng một lần. Trong implementation production, cần xử lý subscription trùng lặp hoặc callback hủy đến từ thread khác; cũng cần quản lý resource cục bộ và đảm bảo cleanup khi onError, onComplete hoặc cancel.

## 9. Cleanup khi luồng kết thúc tự nhiên hoặc thất bại

Subscriber có thể kết thúc theo ba đường chính:
- Publisher gọi onComplete sau khi phát hết dữ liệu.
- Publisher gọi onError khi luồng kết thúc do lỗi.
- Subscriber gọi cancel khi không còn muốn nhận dữ liệu.

Nếu subscriber mở resource riêng để xử lý dữ liệu, resource đó cần được đóng ở cả ba đường. Không chỉ cleanup trong onComplete vì lỗi và cancellation có thể khiến onComplete không bao giờ được gọi.

Một mẫu triển khai là gom cleanup vào một hàm idempotent:

~~~java
private final AtomicBoolean closed = new AtomicBoolean();

private void closeLocalResource() {
    if (!closed.compareAndSet(false, true)) {
        return;
    }

    try {
        localWriter.close();
    } catch (IOException error) {
        reportCloseFailure(error);
    }
}

@Override
public void onError(Throwable error) {
    try {
        reportStreamFailure(error);
    } finally {
        closeLocalResource();
    }
}

@Override
public void onComplete() {
    closeLocalResource();
}

private void cancelSubscription() {
    Flow.Subscription current = subscription;
    if (current != null) {
        current.cancel();
    }
    closeLocalResource();
}
~~~

Trong code thật, subscription nên được lưu bằng cơ chế thread-safe nếu cancel có thể đến từ thread khác với callback. Nếu closeLocalResource chạy đồng thời với onNext, cần xác định onNext có thể đang dùng writer hay không. Có thể cần serialize xử lý và cleanup, hoặc đợi in-flight operation kết thúc trước khi đóng.

## 10. Cancellation phải truyền qua operator chain

Trong một pipeline Reactive Streams, subscriber cuối có thể đăng ký với operator B; B lại subscribe vào operator A; A kết nối với source publisher.

~~~mermaid
flowchart LR
    S["Source"] --> A["Operator A"]
    A --> B["Operator B"]
    B --> D["Downstream subscriber"]
    D -. "cancel" .-> B
    B -. "cancel upstream" .-> A
    A -. "cancel upstream" .-> S
~~~

Khi downstream cancel, operator B phải dừng phát output tới downstream, giải phóng buffer/state mà B sở hữu và chuyển cancellation upstream nếu không còn nhu cầu xử lý. Operator A cũng phải làm tương tự cho source.

Nếu operator chỉ ngừng gọi onNext downstream nhưng vẫn request vô hạn từ upstream, source có thể tiếp tục đọc và tạo dữ liệu bị bỏ đi. Điều này gây lãng phí CPU, I/O và memory.

Với operator có nhiều upstream (ví dụ merge hoặc combineLatest), cancellation semantics cần rõ: khi downstream cancel, operator thường phải hủy tất cả upstream subscription mà nó sở hữu. Nếu một upstream được chia sẻ với nhánh khác, việc hủy phải tuân theo ownership và sharing policy của implementation.

## 11. Processor có hai phía cần quản lý

Flow.Processor vừa là Subscriber ở phía upstream, vừa là Publisher ở phía downstream. Nó có thể nhận dữ liệu, biến đổi và phát kết quả.

Vì có hai phía, processor cần xử lý:
- Downstream cancel: dừng hoặc giảm việc nhận từ upstream, cleanup buffer và state.
- Upstream onComplete: hoàn tất downstream đúng một lần rồi cleanup.
- Upstream onError: chuyển lỗi downstream theo policy rồi cleanup.
- Downstream request: chỉ phát theo demand đã nhận.
- Cancel trước khi upstream onSubscribe: ghi nhận trạng thái để cancel subscription ngay khi nhận được.
- Nhiều downstream subscriber: định nghĩa rõ broadcast, multicast hoặc single-subscriber semantics.

Processor không được giả định cancellation từ downstream luôn đến sau khi upstream đã subscribe. Các callback bất đồng bộ có thể tạo race; trạng thái cần được lưu để xử lý khi hai phía thiết lập kết nối theo thứ tự khác nhau.

## 12. Hủy khi onNext đang chạy

Một subscriber có thể nhận cancel từ thread UI hoặc request timeout trong khi thread khác đang chạy onNext. Vì vậy resource có thể bị đóng đúng lúc callback còn đang sử dụng.

Có ba chiến lược thường gặp:
1. **Serialized callback và cleanup:** dùng một executor/serial queue để onNext và close chạy lần lượt.
2. **Cooperative cancellation:** onNext kiểm tra cờ cancelled tại các điểm an toàn và dừng xử lý.
3. **In-flight tracking:** đếm callback đang chạy; cancel ngăn callback mới và chờ callback hiện tại kết thúc trước khi close resource.

Không có một chiến lược phù hợp cho mọi resource. Nếu close một socket có tác dụng đánh thức blocking read, có thể chủ động đóng ngay. Nếu close writer trong lúc đang ghi, có thể cần drain hoặc chờ thao tác ghi hoàn tất.

Không giữ synchronized lock trong khi gọi user callback hoặc thực hiện I/O blocking. Điều đó có thể tạo deadlock nếu callback gọi ngược vào subscription hoặc cleanup.

## 13. Resource lifecycle theo từng loại nguồn

Cancellation chỉ là tín hiệu. Cách giải phóng phụ thuộc resource mà publisher hoặc operator đang sử dụng.

| Resource | Cách cleanup thường gặp | Điểm cần chú ý |
|---|---|---|
| File/channel | Đóng stream, reader hoặc channel | Không đóng trước khi callback đang đọc kết thúc nếu thao tác không an toàn |
| Database cursor | Đóng ResultSet/cursor và statement | Có thể cần cancel query trước khi close cursor |
| HTTP request | Gọi cancel trên request handle hoặc reactive client | CompletableFuture bị cancel không bảo đảm socket/request bị dừng |
| Message broker consumer | Pause/close consumer hoặc unsubscribe | Commit/ack offset phải theo policy riêng |
| Timer/scheduled task | Hủy ScheduledFuture hoặc timer handle | Callback có thể đã bắt đầu chạy |
| Queue/buffer | Ngừng producer, drain hoặc discard theo policy | Phải giới hạn memory và quyết định xử lý phần tử còn lại |
| Executor | Ngừng submit, shutdown hoặc hủy task do owner quản lý | Không shutdown pool dùng chung từ một subscription |
| Temporary file | Đóng handle và xóa file khi không còn consumer | Chú ý file có thể được consumer khác tham chiếu |

Một subscriber không nên cố đóng tất cả resource mà nó nhìn thấy. Hãy xác định resource owner và contract chuyển giao quyền sở hữu. Ví dụ publisher đọc file sở hữu file stream; subscriber chỉ sở hữu writer mà nó tự mở để ghi kết quả.

## 14. Đóng resource đồng bộ bằng try-with-resources

Với một pipeline đồng bộ đọc file, try-with-resources là cách đơn giản để đóng resource khi traversal hoàn tất hoặc ném exception:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    lines.filter(line -> line.contains("WARN"))
            .forEach(this::process);
}
~~~

Đây là mô hình pull đồng bộ: thread gọi duyệt dữ liệu và khối try kết thúc sau khi traversal kết thúc. Khi chuyển sang Publisher bất đồng bộ, scope của try-with-resources thường kết thúc trước khi publisher đọc xong nếu tác vụ phát dữ liệu vẫn chạy ở executor khác.

Không viết kiểu sau:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    publisher.submit(reader.readLine());
}
~~~

Resource phải sống đủ lâu cho toàn bộ computation dùng nó. Với publisher bất đồng bộ, owner cần đóng resource khi source complete, error hoặc subscription cuối cùng cancel; có thể dùng một completion stage để biểu diễn thời điểm cleanup thực sự hoàn tất.

## 15. Đóng publisher khác với hủy một subscription

Đây là hai hành động có phạm vi khác nhau:

- **Subscription.cancel():** dừng việc phát tới một subscriber cụ thể.
- **Publisher.close():** với publisher hỗ trợ AutoCloseable như SubmissionPublisher, kết thúc publisher và thông báo hoàn tất cho các subscriber còn hoạt động theo contract của nó.
- **Publisher.closeExceptionally(error):** kết thúc publisher do lỗi và truyền terminal error tới các subscriber còn hoạt động.

Nếu một SubmissionPublisher có nhiều subscriber, một subscriber cancel không nên đóng publisher vì subscriber khác vẫn có thể cần dữ liệu. Ngược lại, application shutdown có thể đóng publisher sau khi source không còn nhận dữ liệu mới.

Không phải mọi Flow.Publisher đều có close(). Flow.Publisher chỉ định nghĩa subscribe; lifecycle của source và phương thức đóng phụ thuộc implementation.

## 16. SubmissionPublisher và cancellation

SubmissionPublisher là implementation publisher bất đồng bộ có trong JDK. Nó quản lý subscriber registrations, buffer cho subscriber và dùng Executor để phân phối signal.

Một subscriber có thể cancel subscription nhận trong onSubscribe. Việc này dừng delivery cho subscriber đó. Publisher vẫn tồn tại và có thể tiếp tục phục vụ subscriber khác.

Application có thể gọi close khi không còn phát dữ liệu mới. close không thay thế cleanup của resource bên ngoài mà ứng dụng dùng để tạo phần tử. Nếu publisher lấy dữ liệu từ database cursor, application vẫn phải đảm bảo cursor được đóng khi source hoàn tất hoặc bị hủy.

SubmissionPublisher có buffer hữu hạn theo subscriber. submit có thể chờ khi buffer đầy; offer cho phép chọn cách xử lý khi không thể enqueue ngay. Đây là cơ chế buffer/demand của implementation, không phải durable queue. Dữ liệu đang buffer không được bảo đảm tồn tại qua process restart.

## 17. Phối hợp cancellation với CompletableFuture

Một publisher có thể dùng CompletableFuture để thực hiện một request bất đồng bộ cho mỗi phần tử. Khi subscription cancel, publisher nên ngăn tạo request mới và cố gắng hủy các request đang chạy nếu client hỗ trợ.

Nhưng gọi cancel trên CompletableFuture không đồng nghĩa chắc chắn dừng công việc bên dưới. CompletableFuture.cancel(true) không có bảo đảm chung rằng tác vụ tính toán hoặc I/O thực tế sẽ bị interrupt. Hành vi phụ thuộc cách future được tạo và API resource được gọi.

Một mẫu quản lý:
- Giữ handle cancellation thực của HTTP/database client.
- Gắn handle đó với lifecycle của subscription.
- Khi cancel, ngăn phát sinh request mới.
- Gọi cancel trên các handle in-flight.
- Cleanup buffer và callback registration.
- Theo dõi completion để xác nhận resource đã đóng.

Nếu dùng một future chung cho nhiều subscriber, không cancel future đó khi một subscriber rời đi nếu subscriber khác vẫn cần kết quả. Có thể cần reference count hoặc tách request theo subscriber.

## 18. Cancellation trong operator có nhiều upstream

Một operator merge có thể subscribe vào nhiều publisher. Khi downstream cancel, operator thường phải hủy tất cả subscription upstream mà nó sở hữu và cleanup các queue đang giữ phần tử.

Một operator combineLatest có thể giữ giá trị mới nhất từ từng upstream. Khi cancel, nó cần xóa các reference này để object graph được thu hồi. Nếu một upstream hoàn tất bình thường, operator có thể vẫn cần upstream còn lại tùy semantics; nhưng khi downstream cancel thì toàn operator không còn consumer.

Một operator zip có thể giữ một phần tử của upstream A trong lúc đợi upstream B. Khi cancel, phần tử đang buffer phải được giải phóng. Nếu phần tử giữ resource handle, cần đóng theo ownership contract.

Không nên propagate cancel một cách mù quáng qua shared publisher. Nếu một operator subscribe vào source dùng chung với nhiều nhánh, source cần biết còn subscriber nào cần dữ liệu. Một subscription bị hủy chỉ nên giải phóng phần resource riêng của nó; shared source chỉ dừng khi policy owner quyết định.

## 19. Shutdown mềm và shutdown cưỡng bức

Application shutdown thường cần hai giai đoạn.

**Graceful shutdown**
1. Ngừng nhận request hoặc event mới.
2. Ngừng tạo subscription mới.
3. Cho phép in-flight work hoàn tất trong deadline.
4. Đóng publisher/source để gửi terminal signal nếu phù hợp.
5. Cancel subscription còn hoạt động khi deadline hết.
6. Đóng resource và executor do service sở hữu.

**Forced shutdown**
1. Đánh dấu service đang dừng.
2. Cancel các subscription còn lại.
3. Hủy request/timer/task có handle cancellation.
4. Đóng resource để đánh thức thao tác blocking nếu cần.
5. Ghi nhận phần công việc chưa hoàn tất để retry/replay theo policy.
6. Chờ cleanup trong giới hạn thời gian cuối cùng.

Không nên gọi shutdownNow trên executor dùng chung của toàn ứng dụng chỉ vì một subscriber bị cancel. Executor là resource cấp application hoặc service, không phải resource riêng của một subscription trừ khi được tạo riêng cho subscription đó.

## 20. Cancellation và message acknowledgment

Trong hệ thống event-driven, cancel subscription và acknowledge message là hai khái niệm khác nhau.

Cancel nghĩa là subscriber không muốn nhận thêm dữ liệu trên subscription. Acknowledgment nghĩa là một message đã được xử lý hoặc được broker xác nhận theo protocol. Hủy subscription không tự động commit offset hoặc ACK các message đang xử lý.

Cần xác định:
- Message đã nhận nhưng chưa xử lý xong có được redeliver không?
- Offset được commit theo từng message hay theo batch?
- Khi cancel, buffer đã nhận nhưng chưa xử lý được giữ, bỏ hay trả lại?
- Retry có thể làm side effect lặp không?
- Consumer group rebalance có thể xảy ra trong lúc callback đang chạy không?

Với durable broker, cancellation thường phải phối hợp với close consumer, commit/seek offset và xử lý in-flight message. Reactive Streams demand không thay thế durability hoặc acknowledgment protocol của broker.

## 21. Ví dụ Java 17: subscriber hủy sau ba phần tử

Chương trình sau dùng SubmissionPublisher để phát số nguyên. Subscriber chỉ yêu cầu một phần tử tại một thời điểm và tự cancel sau khi nhận ba phần tử. ResourceHandle đại diện cho resource cục bộ do subscriber sở hữu; nó được đóng khi cancel, onError hoặc onComplete và chỉ đóng một lần.

~~~mermaid
flowchart LR
    P["SubmissionPublisher"] --> S["LimitSubscriber"]
    S -->|request 1| P
    S -->|cancel after 3| P
    S --> R["Close local resource"]
~~~

~~~java
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class CancellationDemo {
    static final class ResourceHandle implements AutoCloseable {
        private final AtomicBoolean closed = new AtomicBoolean();

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                System.out.println("subscriber resource closed");
            }
        }
    }

    static final class LimitSubscriber
            implements Flow.Subscriber<Integer> {
        private final int limit;
        private final AtomicInteger received = new AtomicInteger();
        private final AtomicBoolean stopped = new AtomicBoolean();
        private final AtomicReference<Flow.Subscription> subscription =
                new AtomicReference<>();
        private final ResourceHandle resource = new ResourceHandle();

        LimitSubscriber(int limit) {
            if (limit <= 0) {
                throw new IllegalArgumentException("limit must be positive");
            }
            this.limit = limit;
        }

        @Override
        public void onSubscribe(Flow.Subscription incoming) {
            if (!subscription.compareAndSet(null, incoming)) {
                incoming.cancel();
                return;
            }

            if (stopped.get()) {
                incoming.cancel();
                closeResource();
                return;
            }

            incoming.request(1);
        }

        @Override
        public void onNext(Integer item) {
            if (stopped.get()) {
                return;
            }

            System.out.println("received " + item);
            int count = received.incrementAndGet();

            if (count >= limit) {
                cancel();
                return;
            }

            Flow.Subscription current = subscription.get();
            if (current != null && !stopped.get()) {
                current.request(1);
            }
        }

        @Override
        public void onError(Throwable error) {
            if (stopped.compareAndSet(false, true)) {
                System.err.println("publisher failed: " + error);
                subscription.set(null);
                closeResource();
            }
        }

        @Override
        public void onComplete() {
            if (stopped.compareAndSet(false, true)) {
                System.out.println("publisher completed");
                subscription.set(null);
                closeResource();
            }
        }

        void cancel() {
            if (!stopped.compareAndSet(false, true)) {
                return;
            }

            Flow.Subscription current = subscription.getAndSet(null);
            if (current != null) {
                current.cancel();
            }
            closeResource();
        }

        private void closeResource() {
            resource.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>()) {
            LimitSubscriber subscriber = new LimitSubscriber(3);
            publisher.subscribe(subscriber);

            for (int value = 1; value <= 10; value++) {
                publisher.submit(value);
            }

            publisher.close();
            publisher.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
~~~

Lưu thành **CancellationDemo.java**, biên dịch bằng **javac CancellationDemo.java** và chạy bằng **java CancellationDemo** với Java 17 trở lên.

Output điển hình:

~~~text
received 1
received 2
received 3
subscriber resource closed
~~~

Thứ tự signal được publisher tuần tự hóa cho một subscriber; chương trình không cần request phần tử thứ tư sau khi đã đạt limit. Publisher được đóng trong try-with-resources ở main, còn resource cục bộ của subscriber được đóng trong cancel. Hai lifecycle này độc lập.

## 22. Vì sao cleanup phải idempotent?

Trong ví dụ, cancel dùng AtomicBoolean để chỉ một caller thực hiện cleanup. onError và onComplete cũng chuyển subscriber sang trạng thái stopped và gọi cùng closeResource.

Có thể xảy ra các race:
- Người dùng cancel cùng lúc publisher gọi onError.
- Shutdown cancel subscription trong lúc onComplete đang chạy.
- Hai thành phần gọi cancel gần như đồng thời.
- onSubscribe tới sau khi ứng dụng đã yêu cầu dừng.

Idempotent cleanup giúp các đường kết thúc có thể hội tụ về một hàm đóng resource mà không double-close. Tuy vậy, idempotency không giải quyết việc resource đang được sử dụng đồng thời. Cần thêm serialization, lock ngắn hoặc in-flight counter tùy resource.

## 23. Ví dụ publisher sở hữu source resource

Một publisher đọc file hoặc cursor phải gắn việc đóng source với lifecycle của subscription. Mẫu khái niệm:

~~~text
onSubscribe:
    create subscription and transfer source ownership to it

request(n):
    if cancelled or terminated:
        return
    read and emit no more than current demand
    if source reaches end:
        signal onComplete
        close source

cancel:
    atomically mark cancelled
    stop scheduling new reads
    cancel in-flight read if supported
    close source when no callback is using it

onError(error):
    atomically mark terminated
    signal onError once
    close source
~~~

Đây là pseudocode về trách nhiệm, không phải một implementation đầy đủ của Reactive Streams. Một Publisher thật còn phải tuân thủ quy tắc demand, serialization của signal, xử lý request không hợp lệ, tránh recursive synchronous emission gây stack growth và đảm bảo cancel/onNext race an toàn.

Không nên đóng source ngay từ subscriber nếu publisher là owner của source. Subscriber chỉ gọi cancel; publisher hoặc subscription implementation chịu trách nhiệm dừng việc đọc và đóng file/cursor mà nó đã mở.

## 24. Kiểm thử cancellation

Cancellation thường có race và khó kiểm tra bằng test chỉ dùng Thread.sleep. Nên dùng Publisher/Subscription giả lập có thể điều khiển signal và xác minh những hành động quan trọng.

Các trường hợp cần kiểm thử:
1. Subscriber cancel ngay sau onSubscribe.
2. Subscriber cancel sau khi nhận một phần tử.
3. Cancel được gọi nhiều lần nhưng cleanup chỉ chạy một lần.
4. onError và cancel xảy ra gần như đồng thời.
5. onComplete và cancel xảy ra gần như đồng thời.
6. Cancel đến trước onSubscribe.
7. Publisher không phát thêm phần tử sau khi cancellation đã được xử lý.
8. In-flight callback kết thúc trước khi resource đóng nếu policy yêu cầu.
9. Operator truyền cancel upstream.
10. Cancel một subscriber không làm dừng subscriber khác trên shared publisher.
11. Resource đóng khi source hoàn tất tự nhiên.
12. Resource đóng khi source lỗi.

Ví dụ kiểm tra Subscription nhận cancel:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();
AtomicInteger closeCount = new AtomicInteger();

Flow.Subscription fakeSubscription = new Flow.Subscription() {
    @Override
    public void request(long n) {
        // Test không cần phát dữ liệu.
    }

    @Override
    public void cancel() {
        cancelled.set(true);
    }
};

fakeSubscription.cancel();
fakeSubscription.cancel();

assert cancelled.get();
~~~

Test production nên dùng fake Subscription có đếm số lần cancel, fake resource có đếm số lần close và latch để đồng bộ các thread. Kiểm tra invariant thay vì dựa vào thời gian ngủ.

## 25. Metrics để phát hiện resource leak

Một hệ thống có cancellation tốt vẫn có thể rò rỉ resource nếu một nhánh quên truyền cancel hoặc cleanup bị mắc kẹt.

Theo dõi:
- Số subscription active theo publisher/operator.
- Số subscription đã cancel.
- Thời gian từ cancel request tới cleanup completion.
- Số file descriptor, socket và database connection đang mở.
- Số in-flight request sau khi subscriber cancel.
- Buffer occupancy và số phần tử bị discard.
- Số task/timer còn sống sau shutdown.
- Số cleanup failure.
- Số subscriber không phát signal trong thời gian dài nhưng vẫn giữ resource.

Một metric hữu ích là cancellation cleanup latency: khoảng thời gian từ lúc cancel được yêu cầu đến khi resource thực sự được đóng. Nếu latency tăng, có thể source đang bị blocking, callback không hợp tác hoặc cancellation không được truyền tới upstream.

## 26. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ cleanup trong onComplete | Resource rò rỉ khi cancel hoặc onError | Cleanup ở mọi terminal path |
| Nghĩ cancel đóng mọi resource | File/socket/database vẫn mở | Resource owner phải thực hiện cleanup |
| Đóng publisher khi một subscriber cancel | Subscriber khác mất dữ liệu | Cancel đúng subscription |
| Nghĩ cancel interrupt thread onNext | Callback blocking tiếp tục chạy | Tạo cancellation hook cho I/O thực tế |
| Gọi close nhiều lần không kiểm soát | Double-close hoặc lỗi state | Cleanup idempotent |
| Đóng resource khi callback còn dùng | Race, lỗi ghi/đọc | Serialize hoặc đợi in-flight callback |
| Operator không propagate cancel | Upstream tiếp tục tạo dữ liệu bị bỏ | Chuyển cancellation qua upstream |
| Cancel shared future khi một consumer rời | Consumer khác bị ảnh hưởng | Quản lý ownership/reference count |
| Shutdown executor dùng chung | Làm hỏng service khác | Chỉ owner cấp application/service mới shutdown |
| Xem cancel là ACK message | Mất hoặc xử lý lặp message | Quản lý offset/ACK theo broker protocol |
| Dùng Thread.sleep để test race | Test flaky | Dùng latch, barrier và fake subscription |
| Không đo cleanup completion | Leak kéo dài khó phát hiện | Theo dõi active resource và cleanup latency |

## 27. Quy trình thiết kế cancellation

Khi xây một publisher, operator hoặc subscriber, hãy xác định:

1. Ai mở source và ai sở hữu resource?
2. Subscription nào có quyền đóng resource đó?
3. Subscriber có thể cancel từ thread nào?
4. onNext có thể chạy đồng thời với cancel không?
5. Cancellation có cần interrupt hoặc cancel I/O request không?
6. Có task/timer/queue nào cần dừng hoặc drain không?
7. Operator có bao nhiêu upstream subscription cần cancel?
8. Source có được chia sẻ với subscriber khác không?
9. Khi complete/error, resource được đóng ở đâu?
10. Cleanup có idempotent và có completion signal không?
11. Deadline shutdown là bao lâu?
12. In-flight message có cần ACK, retry hoặc replay không?

Một lifecycle rõ ràng thường có các trạng thái: ACTIVE, CANCELLING, TERMINATED. ACTIVE cho phép nhận demand và phát dữ liệu. CANCELLING ngăn công việc mới, hủy upstream và chờ cleanup cần thiết. TERMINATED xác nhận resource thuộc subscription đã được giải phóng hoặc cleanup failure đã được ghi nhận.

Không nhất thiết phải dùng đúng ba enum này trong code. Điều quan trọng là state transition phải đơn điệu, thread-safe và có một owner chịu trách nhiệm hoàn tất cleanup.


## 28. Bài tập vận dụng

Một dịch vụ đọc event từ broker và phát qua Publisher tới hai subscriber:
- Subscriber A cập nhật dashboard.
- Subscriber B ghi dữ liệu vào kho phân tích.
- Dashboard có thể đóng bất kỳ lúc nào.
- Broker consumer và connection được publisher quản lý.
- Mỗi subscriber có buffer riêng.
- Khi application shutdown, hệ thống phải dừng nhận event mới và giải phóng tài nguyên.

**Câu hỏi:**

1. Khi dashboard đóng, subscriber A nên gọi phương thức nào?
2. Việc A cancel có nên đóng broker consumer không? Vì sao?
3. Khi subscriber B vẫn active, publisher có tiếp tục đọc event không?
4. Khi cả hai subscriber cancel, owner có thể làm gì với broker consumer?
5. Nếu onNext của B đang ghi batch khi shutdown xảy ra, cần phối hợp thế nào?
6. Nếu broker đã giao message nhưng B chưa commit offset, cancellation có tự commit không?
7. onComplete, onError và cancel cần cùng gọi cleanup nào?
8. Làm sao bảo đảm connection không bị đóng hai lần?
9. Metric nào giúp phát hiện consumer vẫn còn hoạt động sau shutdown?
10. Nếu B dùng shared executor của application, ai có quyền shutdown executor đó?

**Đáp án gợi ý:**

1. A gọi cancel trên Subscription mà nó nhận trong onSubscribe.
2. Không. Publisher còn subscriber B; broker consumer là resource dùng chung do publisher sở hữu.
3. Có thể, nếu B còn cần dữ liệu và policy của publisher tiếp tục source khi còn ít nhất một subscriber.
4. Publisher owner có thể ngừng source, cancel broker subscription, đóng consumer và connection sau khi xử lý in-flight message theo policy.
5. Dừng nhận batch mới, đợi hoặc hủy batch hiện tại theo deadline, rồi đóng resource sau khi callback kết thúc.
6. Không. Commit/ACK là protocol riêng của broker.
7. Cleanup resource thuộc subscriber/operator/publisher theo ownership, nhưng mỗi owner chỉ đóng resource của mình.
8. Dùng trạng thái atomic/idempotent close và một owner duy nhất.
9. Theo dõi active subscription, in-flight callback, open connection và cleanup latency sau shutdown.
10. Application/service owner quản lý shared executor, không phải subscriber B.

### Ghi nhớ

**Subscription.cancel() kết thúc nhu cầu nhận dữ liệu của một subscriber; nó không tự đóng toàn bộ publisher hay mọi resource trong ứng dụng.** Publisher/operator phải truyền cancellation tới upstream và đóng source, buffer, timer hoặc request mà chúng sở hữu. Subscriber phải cleanup resource cục bộ khi cancel, onError hoặc onComplete. Thiết kế cancellation cần idempotent, an toàn với race và phân biệt rõ cancellation với demand, terminal signal, ACK và application shutdown. Hãy kiểm thử cleanup trên mọi đường kết thúc và đo thời gian từ cancel tới lúc resource thực sự được giải phóng.
