# Chính sách submit, offer và xử lý bên nhận chậm

> **Ý chính:** Khi một Publisher gửi dữ liệu nhanh hơn Subscriber có thể xử lý, hệ thống phải quyết định giữ lại, làm chậm producer hay bỏ dữ liệu. Với Java Flow, demand qua Subscription.request(n) cho subscriber quyền nhận một số phần tử. SubmissionPublisher bổ sung buffer riêng cho từng subscriber và hai nhóm chính sách gửi: submit chờ khi buffer không còn chỗ; offer thử gửi ngay và cho phép áp dụng chính sách khi subscriber chậm. Chọn sai chính sách có thể làm nghẽn producer, tăng latency, tiêu tốn bộ nhớ hoặc khiến các subscriber nhận những tập dữ liệu khác nhau.

Bài học thuộc chương **Flow và Reactive Streams** của module **DATAFLOW_PROGRAMMING**. Nội dung giải thích cách thiết kế chính sách gửi trong pipeline bất đồng bộ, cách demand và buffer tương tác, và cách xử lý subscriber chậm trong fan-out. Trọng tâm là phân biệt submit, offer và offer có timeout; hiểu callback onDrop; chọn giữa chờ, drop, retry, coalesce hoặc lưu bền vững; đồng thời theo dõi lag, demand, queue và độ trễ để bảo vệ semantics của dữ liệu.

## 1. Vì sao cần chính sách cho subscriber chậm?

Một Publisher có thể phát sự kiện nhanh hơn tốc độ mà một Subscriber xử lý. Ví dụ hệ thống nhận 20.000 sự kiện đơn hàng mỗi giây nhưng nhánh gửi email chỉ xử lý được 2.000 sự kiện mỗi giây.

Nếu không có giới hạn:
- Buffer tăng liên tục.
- Heap và thời gian garbage collection tăng.
- Latency từ lúc nhận đến lúc xử lý ngày càng lớn.
- Các task chờ giữ request context và payload.
- Khi bộ nhớ cạn, toàn bộ ứng dụng có thể gặp lỗi.

Một buffer hữu hạn chỉ hấp thụ được burst trong một khoảng thời gian. Khi tốc độ đầu vào duy trì cao hơn tốc độ xử lý, cuối cùng hệ thống vẫn phải chờ, từ chối hoặc bỏ dữ liệu.

~~~mermaid
flowchart LR
    P["Publisher<br/>20,000 events/s"] --> B["Subscriber buffer"]
    B --> S["Slow subscriber<br/>2,000 events/s"]
    B -->|buffer full| D{"Send policy"}
    D --> W["Wait / slow producer"]
    D --> X["Drop / report"]
    D --> R["Persist / retry"]
~~~

Chính sách gửi là một phần của hợp đồng xử lý dữ liệu. Nó quyết định điều gì xảy ra khi downstream không theo kịp upstream.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích demand và buffer trong Java Flow.
2. Phân biệt hành vi của SubmissionPublisher.submit và offer.
3. Chọn offer không chờ hoặc offer có timeout.
4. Thiết kế onDrop callback và hiểu ý nghĩa giá trị trả về.
5. Nhận diện tác động của subscriber chậm trong fan-out.
6. Chọn chính sách chờ, drop, coalesce, reject hoặc lưu bền vững.
7. Ước lượng buffer capacity và theo dõi lag.
8. Kiểm thử backpressure, cancellation, lỗi và đóng Publisher.

## 2. Mô hình Flow: demand là hợp đồng nhận dữ liệu

Java Flow có bốn interface chính:

| Interface | Vai trò |
| --- | --- |
| Publisher | Phát các phần tử cho Subscriber |
| Subscriber | Nhận subscription, dữ liệu và tín hiệu kết thúc |
| Subscription | Cho phép request demand và cancel |
| Processor | Vừa là Subscriber vừa là Publisher |

Một Subscriber nhận Subscription trong onSubscribe. Sau đó Subscriber gọi request(n) để thông báo số phần tử mà nó sẵn sàng nhận.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(10)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    P-->>S: ... up to 10 items
    S->>P: request(10)
    P-->>S: next batch
~~~

Publisher không được phát onNext vượt quá demand đã được yêu cầu. Subscriber có thể yêu cầu thêm sau khi xử lý một batch.

### 2.1. request(n) có ý nghĩa gì?

- request(1): subscriber yêu cầu thêm một phần tử.
- request(32): subscriber cho phép tối đa 32 phần tử được phát tiếp trước khi cần thêm demand.
- request(Long.MAX_VALUE): subscriber thể hiện demand thực tế không giới hạn.

n phải lớn hơn 0. Theo Flow contract, request với giá trị không hợp lệ phải dẫn đến tín hiệu onError với IllegalArgumentException.

Demand là quyền phát dữ liệu, không phải số phần tử đã xử lý xong. Nếu Subscriber gọi request(Long.MAX_VALUE) rồi xử lý chậm, nó vẫn có thể nhận dữ liệu nhanh hơn tốc độ xử lý của chính callback.

### 2.2. Demand và buffer là hai cơ chế khác nhau

Demand nói Subscriber cho phép Publisher phát bao nhiêu phần tử. Buffer giữ những phần tử đã được submit nhưng chưa thể chuyển cho Subscriber hoặc chưa được Subscriber tiêu thụ.

Trong SubmissionPublisher, mỗi Subscriber có buffer riêng. Vì thế:
- Subscriber có demand thấp có thể tích lũy nhiều phần tử đang chờ.
- Subscriber xử lý nhanh có thể tiêu thụ đều đặn.
- Một Subscriber chậm không nhất thiết làm buffer của Subscriber khác tăng giống hệt.
- Chính sách gửi quyết định producer phản ứng thế nào khi buffer của một Subscriber đầy.

## 3. SubmissionPublisher trong JDK

SubmissionPublisher là một implementation của Flow.Publisher và AutoCloseable. Nó phát dữ liệu bất đồng bộ qua Executor và quản lý buffer riêng cho mỗi Subscriber.

Có thể tạo Publisher với executor và giới hạn buffer:

~~~java
ExecutorService deliveryExecutor =
    Executors.newFixedThreadPool(4);

SubmissionPublisher<OrderEvent> publisher =
    new SubmissionPublisher<>(deliveryExecutor, 256);
~~~

Tham số 256 là maximum buffer capacity được yêu cầu cho mỗi subscriber; implementation có thể điều chỉnh capacity theo quy tắc của nó. Buffer hữu hạn giúp giới hạn lượng dữ liệu chờ tại từng subscriber.

Constructor mặc định sử dụng common pool và capacity mặc định. Trong ứng dụng server, nên chọn executor rõ ràng nếu cần cô lập callback của subscriber với những tác vụ khác.

### 3.1. Buffer theo từng subscriber

Giả sử có ba subscriber:
- Inventory xử lý nhanh.
- Analytics xử lý trung bình.
- Notification xử lý chậm.

Mỗi subscriber có buffer riêng. Publisher cần áp dụng chính sách cho từng subscriber đang lag. Một item có thể được chuyển đến Inventory và Analytics nhưng bị drop cho Notification nếu dùng offer với callback cho phép drop.

Điều này tạo ra khả năng fan-out không đồng đều. Hãy xác định rõ mỗi subscriber có được phép bỏ lỡ event hay không.

## 4. submit: chờ cho tới khi có capacity

SubmissionPublisher.submit(item) phát item tới các subscriber hiện tại. Nếu tài nguyên buffer không đủ cho một subscriber, lời gọi có thể block cho tới khi có capacity.

~~~java
int estimatedLag = publisher.submit(event);
~~~

Đặc điểm:
- Chính sách ưu tiên giao item tới các subscriber hiện tại.
- Producer có thể bị chậm lại bởi subscriber không theo kịp.
- Lời gọi trả về ước lượng maximum lag sau khi submit.
- Nếu Publisher đã đóng, thao tác submit không còn hợp lệ.
- Việc chờ trong submit là uninterruptible theo contract của API; không nên xem nó như một thao tác chờ có thể hủy bằng interrupt thông thường.

submit hữu ích khi không được phép drop và producer có thể chịu backpressure bằng cách chờ. Nhưng không nên gọi nó trên event-loop thread, UI thread hoặc thread phục vụ request quan trọng nếu việc block làm nghẽn các công việc khác.

### 4.1. Khi submit là lựa chọn phù hợp

- Producer có thể tạm dừng đọc source.
- Không được phép mất event trong phạm vi ứng dụng.
- Subscriber chậm chỉ chậm theo burst ngắn.
- Caller có thể block an toàn.
- Hệ thống có deadline và capacity được kiểm soát.

submit không tạo durability. Nếu process crash, buffer trong memory không thay thế được log hoặc broker bền vững.

## 5. offer: thử gửi ngay và áp dụng chính sách khi buffer đầy

SubmissionPublisher.offer(item, onDrop) thử gửi item mà không chờ buffer có chỗ. Khi subscriber bị lag và không thể nhận item vào buffer, callback onDrop được gọi.

~~~java
int lag = publisher.offer(
    event,
    (subscriber, droppedItem) -> {
        droppedCounter.increment();
        return false;
    }
);
~~~

Nếu callback trả về false, item bị bỏ cho subscriber đang không có capacity. Subscriber khác vẫn có thể nhận item đó.

Đặc điểm:
- Producer không phải chờ subscriber chậm giải phóng buffer.
- Callback cho phép ghi nhận subscriber và item bị drop.
- Nếu có ít nhất một subscriber bị drop, giá trị trả về là số âm.
- Nếu không drop, giá trị trả về là ước lượng maximum lag không âm.
- onDrop callback nên ngắn, không blocking và an toàn khi được gọi đồng thời.

Giá trị trả về âm cho biết đã xảy ra drop trong lần offer. Đừng dùng độ lớn của giá trị âm như số item bị mất; hãy đếm drop trực tiếp trong callback và gắn metric theo subscriber.

### 5.1. Callback trả về true có nghĩa gì?

Callback có thể trả về true để yêu cầu thử gửi lại item một lần cho subscriber đang lag. Đây chỉ là một lần retry tức thời, không phải hàng đợi retry bền vững.

Nếu lần thử lại vẫn không thành công, item vẫn có thể bị drop. Callback không nên lặp vô hạn, chờ lâu hoặc thực hiện một thao tác I/O đồng bộ.

~~~java
int lag = publisher.offer(event, (subscriber, droppedItem) -> {
    retryAttemptCounter.increment();
    return true; // yêu cầu thử lại một lần
});
~~~

Chỉ trả về true nếu có lý do hợp lý để buffer có thể vừa giải phóng capacity. Nếu subscriber vẫn không tiêu thụ dữ liệu, retry tức thời thường không giúp ích.

## 6. offer có timeout: chờ trong giới hạn rồi quyết định

SubmissionPublisher cũng cung cấp overload offer với timeout:

~~~java
int lag = publisher.offer(
    event,
    100,
    TimeUnit.MILLISECONDS,
    (subscriber, droppedItem) -> {
        droppedCounter.increment();
        return false;
    }
);
~~~

API này cho phép chờ tối đa khoảng thời gian chỉ định để subscriber chậm giải phóng buffer trước khi áp dụng callback onDrop.

Dùng timed offer khi:
- Có thể chờ một khoảng ngắn để hấp thụ burst.
- Producer có deadline rõ.
- Không muốn block vô thời hạn như submit.
- Sau timeout, ứng dụng có chính sách drop hoặc xử lý khác.

Timeout không biến offer thành giao thức retry bền vững. Nó chỉ giới hạn thời gian chờ capacity trong lần publish đó.

### 6.1. Chọn timeout theo ngân sách latency

Nếu request tổng có deadline 300 ms, không nên để một lần offer chờ 500 ms. Thời gian chờ phải lấy từ deadline còn lại, và phải tính cả thời gian xử lý ở các stage phía sau.

Đặt timeout quá ngắn làm drop nhiều trong burst nhỏ. Đặt quá dài có thể làm producer giữ request và resource lâu hơn cần thiết.

## 7. So sánh submit, offer và timed offer

| Chính sách | Khi buffer đầy | Producer có thể block? | Nguy cơ mất item |
| --- | --- | --- | --- |
| submit(item) | Chờ capacity | Có, có thể chờ không giới hạn | Không drop theo chính sách buffer của lời gọi |
| offer(item, onDrop) | Gọi callback ngay | Không chờ capacity; callback vẫn phải nhanh | Có, theo subscriber |
| offer(item, timeout, unit, onDrop) | Chờ tới timeout rồi gọi callback | Có, nhưng có giới hạn thời gian | Có, theo subscriber |

Chọn theo semantics của event:
- Event tài chính hoặc trạng thái đơn hàng thường cần lưu bền vững và không được drop.
- Metric có tần suất cao có thể chấp nhận sample/drop.
- Trạng thái hiển thị mới nhất có thể coalesce nhiều update thành một giá trị.
- Notification có thể được đưa vào durable queue để retry độc lập.

## 8. Subscriber chậm ảnh hưởng fan-out như thế nào?

Giả sử một Publisher phát cùng event tới ba Subscriber. Mỗi Subscriber có buffer riêng:

~~~mermaid
flowchart TD
    P["SubmissionPublisher"] --> A["Buffer A<br/>fast subscriber"]
    P --> B["Buffer B<br/>medium subscriber"]
    P --> C["Buffer C<br/>slow subscriber"]
    A --> SA["Inventory"]
    B --> SB["Analytics"]
    C --> SC["Notification"]
~~~

Với submit, Publisher phải chờ khi một subscriber không có capacity để nhận item. Vì vậy một subscriber chậm có thể làm producer chậm dù các subscriber khác vẫn xử lý tốt.

Với offer, item có thể được giao cho subscriber nhanh và drop cho subscriber chậm. Đây là chính sách có tính chọn lọc theo subscriber, nhưng làm dữ liệu giữa các nhánh không còn đồng nhất.

### 8.1. Subscriber chậm không nhất thiết là lỗi

Một subscriber có thể chậm vì:
- Xử lý CPU nặng.
- Gọi database hoặc API bên ngoài.
- Chờ lock.
- Yêu cầu demand theo batch nhỏ.
- Callback onNext thực hiện đồng bộ quá lâu.
- Executor phục vụ subscriber thiếu worker.

Trước khi tăng buffer, hãy xác định bottleneck nằm ở xử lý, demand, executor hay dependency ngoài.

## 9. Viết Subscriber có demand theo batch

Ví dụ sau yêu cầu 32 phần tử ban đầu, xử lý từng item, rồi yêu cầu batch tiếp theo sau khi batch hiện tại hoàn tất.

~~~java
final class BatchSubscriber implements Flow.Subscriber<OrderEvent> {
    private static final int BATCH_SIZE = 32;

    private Flow.Subscription subscription;
    private int remaining = BATCH_SIZE;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onNext(OrderEvent event) {
        try {
            process(event);
        } catch (RuntimeException error) {
            subscription.cancel();
            reportProcessingFailure(event, error);
            return;
        }

        remaining--;
        if (remaining == 0) {
            remaining = BATCH_SIZE;
            subscription.request(BATCH_SIZE);
        }
    }

    @Override
    public void onError(Throwable error) {
        reportPublisherFailure(error);
    }

    @Override
    public void onComplete() {
        finishSubscriber();
    }
}
~~~

Cách này tạo demand theo batch thay vì yêu cầu vô hạn ngay từ đầu. Subscriber chỉ yêu cầu thêm sau khi xử lý xong các item đã nhận.

Ví dụ giả định callback onNext xử lý đồng bộ và không ném lỗi ra ngoài. Nếu process(event) chỉ khởi chạy tác vụ bất đồng bộ rồi trả về ngay, Subscriber sẽ yêu cầu batch tiếp theo trước khi công việc thực tế hoàn tất. Khi đó cần quản lý số task in-flight và chỉ tăng demand khi có capacity.

### 9.1. Vì sao không request(Long.MAX_VALUE) ngay?

Yêu cầu demand không giới hạn làm Publisher không cần chờ Subscriber phát thêm demand. Nếu callback xử lý chậm, buffer vẫn có thể đầy và submit vẫn bị ảnh hưởng.

Với workload cần kiểm soát tải, batch demand giúp gắn tốc độ phát dữ liệu với khả năng xử lý thực tế. Tuy nhiên, demand lớn hay nhỏ cần được chọn theo latency, throughput và kích thước mỗi item.

## 10. Ví dụ Publisher với hai chính sách gửi

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<OrderEvent> publisher =
    new SubmissionPublisher<>(executor, 128);

publisher.subscribe(inventorySubscriber);
publisher.subscribe(analyticsSubscriber);
publisher.subscribe(notificationSubscriber);

// Chính sách chờ capacity
int submitLag = publisher.submit(orderEvent);

// Chính sách không chờ và ghi nhận drop
int offerLag = publisher.offer(
    orderEvent,
    (subscriber, dropped) -> {
        recordDrop(subscriber, dropped);
        return false;
    }
);

if (offerLag < 0) {
    recordAtLeastOneSubscriberDropped(orderEvent);
}
~~~

Không nên gửi cùng một business event hai lần bằng cả submit và offer như ví dụ minh họa trên. Trong ứng dụng thật, hãy chọn đúng một chính sách cho mỗi lần publish. Đoạn code cho thấy hai API có thể được gọi như thế nào; không phải một chuỗi gửi kép.

Khi kết thúc:
~~~java
publisher.close();
executor.shutdown();
~~~

Trong ứng dụng thực tế, cần chờ executor kết thúc theo lifecycle của ứng dụng và xử lý shutdown timeout. Không đóng executor quá sớm nếu subscriber vẫn cần nó để tiêu thụ các item đã được gửi.

## 11. Chính sách drop phải được thiết kế theo nghiệp vụ

Offer cho phép bỏ item mới đối với subscriber không có capacity. Điều này gần với chính sách drop-newest cho subscriber đó.

Không nên giả định SubmissionPublisher.offer cung cấp sẵn drop-oldest. Nếu cần bỏ phần tử cũ nhất, coalesce theo key hoặc giữ latest-value, cần một cấu trúc buffer/operator riêng với semantics rõ.

| Chính sách | Hành vi | Dùng khi |
| --- | --- | --- |
| Wait/block | Producer chờ capacity | Không được drop và producer có thể chờ |
| Drop newest | Bỏ item mới khi subscriber đầy | Telemetry hoặc update có thể mất |
| Drop oldest | Loại item cũ để ưu tiên item mới | Chỉ khi dữ liệu cũ đã mất giá trị |
| Coalesce/latest | Gộp nhiều update thành trạng thái mới nhất | Dashboard, presence, giá trị thay thế |
| Reject | Từ chối publish và báo overload | Caller có thể retry hoặc trả lỗi |
| Durable backlog | Ghi vào log/queue bền vững | Event nghiệp vụ cần replay |

Drop-oldest và coalesce cần cài đặt riêng; không nên cố thực hiện chúng bằng cách block lâu trong onDrop callback.

### 11.1. Chọn drop theo loại dữ liệu

- Clickstream hoặc metric có thể sample nếu mục tiêu là xu hướng.
- Giá trị nhiệt độ mới có thể thay thế giá trị cũ nếu chỉ cần trạng thái hiện tại.
- Payment captured, inventory movement và order transition thường cần giữ từng event.
- Audit event cần lưu bền vững và truy vết được.
- Notification có thể retry từ durable queue thay vì giữ trong buffer memory.

Không có chính sách drop chung cho mọi stream.

## 12. Vì sao offer có thể làm các subscriber nhận dữ liệu khác nhau?

SubmissionPublisher phát từng item tới từng subscriber. Khi offer gặp subscriber chậm, callback có thể quyết định drop cho subscriber đó trong khi các subscriber khác vẫn nhận item.

Ví dụ:
- Inventory nhận event E.
- Analytics nhận event E.
- Notification bỏ event E do buffer đầy.

Kết quả là các nhánh không còn cùng một lịch sử event. Điều này có thể chấp nhận với nhánh best-effort, nhưng nguy hiểm nếu downstream cần cùng một tập sự kiện để duy trì invariant.

Nếu mọi consumer cần replay độc lập, offset riêng và không mất message, hãy dùng durable event log hoặc message broker phù hợp. SubmissionPublisher là publisher trong memory, không phải hệ thống lưu trữ event.

## 13. Tính buffer capacity

Buffer nên đủ lớn để hấp thụ burst dự kiến, nhưng không quá lớn khiến latency và memory tăng không kiểm soát.

Một ước lượng đơn giản cho burst:

\[
B \geq \max(0, \lambda - \mu) \times T
\]

Trong đó:
- B là số item backlog cần hấp thụ.
- lambda là tốc độ đến trung bình trong burst.
- mu là tốc độ xử lý của subscriber.
- T là thời gian burst kéo dài.

Ví dụ producer phát 5.000 item/s, subscriber xử lý 3.000 item/s trong burst kéo dài 2 giây:

\[
B \geq (5000 - 3000) \times 2 = 4000
\]

Cần thêm headroom cho jitter, item size khác nhau và thời gian scheduler. Công thức chỉ là ước lượng; buffer thực tế có thể được chia theo subscriber và bị ảnh hưởng bởi demand.

### 13.1. Buffer không giải quyết overload kéo dài

Nếu tốc độ đến trung bình lớn hơn tốc độ xử lý trung bình trong thời gian dài, backlog tiếp tục tăng. Không có buffer hữu hạn nào giải quyết được chênh lệch bền vững đó.

Cần:
- Tăng năng lực subscriber.
- Giảm tốc độ producer.
- Giảm lượng dữ liệu hoặc chi phí xử lý.
- Thêm partition/consumer khi semantics cho phép.
- Drop/sample/coalesce theo hợp đồng.
- Ghi backlog vào storage bền vững.

### 13.2. Capacity không phải số item chắc chắn đang chờ

SubmissionPublisher có thể điều chỉnh capacity theo cách implementation hỗ trợ. Lag và demand là các ước lượng, không phải phép đo chính xác để đồng bộ thuật toán admission ở mọi thời điểm.

Dùng chúng cho monitoring và tuning. Với quyết định cấp phép chính xác, hãy dùng semaphore, bounded queue hoặc admission controller do ứng dụng sở hữu.

## 14. Xử lý onDrop callback an toàn

onDrop callback chạy trong đường publish và có thể được gọi khi từng subscriber bị lag. Vì vậy callback nên:
- Thực hiện nhanh.
- Không block chờ database/network.
- Không gọi lại submit/offer trên cùng Publisher theo cách gây reentrancy.
- Không giữ lock lâu.
- Ghi metric theo subscriber hoặc loại stream.
- Không log payload nhạy cảm.
- Không giả định callback chỉ được gọi một lần cho toàn bộ lần publish.

Nếu cần đưa item bị drop sang DLQ, callback không nên đồng bộ ghi DLQ qua network. Có thể enqueue vào một queue bounded riêng; nếu queue DLQ cũng đầy, phải có chính sách rõ như reject upstream hoặc lưu vào durable log.

## 15. Lỗi xử lý trong Subscriber

Có hai loại lỗi cần phân biệt:

1. **Publisher terminal error:** Publisher gọi onError để thông báo stream kết thúc do lỗi.
2. **Lỗi xử lý một item:** code trong onNext không xử lý được event cụ thể.

Không nên gọi closeExceptionally chỉ vì một record sai schema nếu các record khác vẫn có thể xử lý. Có thể:
- Chuyển record lỗi sang error stream/DLQ.
- Ghi nhận lỗi và tiếp tục nếu policy cho phép.
- Cancel subscriber nếu lỗi khiến subscriber không còn an toàn.
- Dùng error envelope chứa event ID, nguyên nhân và metadata cần thiết.

onError là tín hiệu terminal cho Subscriber; sau đó không có onNext tiếp theo cho subscription đó.

## 16. Cancel subscription và đóng Publisher

Subscriber có thể gọi Subscription.cancel() khi không còn muốn nhận dữ liệu. Việc cancel một subscription không có nghĩa là cancel tất cả subscriber khác.

Publisher có thể:
- close(): ngừng nhận item mới và phát onComplete theo lifecycle của các item đã được publish.
- closeExceptionally(error): kết thúc stream bằng lỗi.
- subscribe subscriber mới khi publisher đã đóng: subscriber mới nhận tín hiệu terminal theo contract, không nhận lại các item đã publish trước đó.

Cancellation và close là hai thao tác khác nhau:
- cancel thuộc một subscriber.
- close thuộc vòng đời publisher.
- closeExceptionally kết thúc publisher do lỗi.

Không dùng closeExceptionally như cơ chế drop một item.

## 17. Quan sát lag, demand và subscriber chậm

SubmissionPublisher cung cấp các phương thức quan sát như:
- getNumberOfSubscribers(): số subscriber hiện tại.
- hasSubscribers(): có subscriber hay không.
- getMaxBufferCapacity(): capacity tối đa được cấu hình.
- estimateMaximumLag(): ước lượng lag lớn nhất.
- estimateMinimumDemand(): ước lượng demand nhỏ nhất.

Các giá trị estimate là snapshot/ước lượng, có thể thay đổi ngay sau khi đọc. Không dùng chúng như một khóa đồng bộ hoặc cam kết rằng lần submit kế tiếp sẽ thành công.

Metric ứng dụng nên theo dõi thêm:
- Publish rate và consume rate theo subscriber.
- Số lần submit phải chờ và thời gian chờ.
- Offer drop count theo subscriber.
- Số lần onDrop yêu cầu retry.
- Buffer/lag estimate và minimum demand.
- Thời gian xử lý onNext.
- Queue wait và executor saturation.
- Số subscriber bị cancel hoặc kết thúc lỗi.
- Event age khi subscriber xử lý.
- Số item đi vào DLQ hoặc durable backlog.

## 18. Executor và callback chậm

SubmissionPublisher dùng Executor để chạy tác vụ phân phối và callback. Nếu executor có quá ít worker hoặc subscriber callback giữ worker quá lâu, delivery có thể chậm dù downstream có khả năng xử lý.

Nên:
- Tách executor cho callback có workload khác nhau nếu cần isolation.
- Tránh blocking I/O dài trong onNext nếu callback executor dùng chung.
- Nếu chuyển xử lý sang executor khác, phải giới hạn số task in-flight.
- Chỉ request thêm demand khi có capacity cho công việc đã nhận.
- Đo callback duration và executor queue wait.

Không nên tạo thread mới cho mỗi onNext mà không có giới hạn. Điều đó chỉ chuyển backlog từ buffer của Publisher sang hàng đợi task của executor.

## 19. Kiểm thử chính sách với subscriber chậm

Có thể tạo Subscriber cố ý trì hoãn xử lý để kiểm tra:
- submit có chờ khi buffer đầy không.
- offer có gọi onDrop không.
- timed offer có giới hạn thời gian chờ không.
- callback trả true có thử lại một lần không.
- subscriber nhanh có tiếp tục nhận item khi subscriber khác bị drop không.
- cancellation có ngăn nhận item tiếp theo không.
- close có phát onComplete sau các item đã gửi theo contract không.

Dùng CountDownLatch, Phaser hoặc barrier để điều khiển thời điểm subscriber nhận và xử lý item. Tránh dùng sleep dài để giả định buffer đã đầy vì test dễ flaky.

### 19.1. Kịch bản kiểm thử gợi ý

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| Subscriber request(1) rồi dừng | Demand không tăng thêm; buffer dần đầy |
| Subscriber xử lý nhanh | Lag duy trì thấp |
| submit khi buffer đầy | Producer chờ capacity |
| offer khi buffer đầy | onDrop được gọi cho subscriber chậm |
| timed offer | Thời gian chờ không vượt ngân sách đáng kể |
| onDrop trả true | Có tối đa một lần retry theo contract |
| Một subscriber drop | Subscriber nhanh khác vẫn có thể nhận item |
| Subscriber cancel | Subscriber đó ngừng nhận; subscriber khác tiếp tục |
| Publisher close | Subscriber nhận terminal signal |
| Executor quá tải | Queue wait/lag tăng và metric phản ánh được |

## 20. Quy trình chọn chính sách publish

1. **Xác định semantics:** item có được phép mất không?
2. **Xác định subscriber:** mọi subscriber có cùng mức độ quan trọng không?
3. **Đo tốc độ:** producer rate, consumer rate và burst duration.
4. **Chọn capacity:** ước lượng backlog và giới hạn memory.
5. **Chọn API:** submit, offer hoặc timed offer.
6. **Thiết kế onDrop:** drop, retry một lần, metric hoặc enqueue DLQ bounded.
7. **Định nghĩa fan-out:** drop cho một subscriber có chấp nhận được không?
8. **Đặt admission control:** giới hạn producer và task đang bay.
9. **Định nghĩa shutdown:** close, cancel và chờ executor theo lifecycle.
10. **Quan sát:** lag, demand, drop, latency, queue và event age.
11. **Kiểm thử overload:** subscriber chậm, burst, lỗi và restart.
12. **Đánh giá lại:** tăng capacity chỉ khi bottleneck là burst ngắn và memory còn đủ.

Một policy tốt phải nói rõ khi capacity đầy: producer chờ, event bị drop, request bị reject hay dữ liệu được lưu vào durable backlog.

## 21. Ví dụ thực tế: ba nhánh xử lý đơn hàng

Một Order Publisher gửi event tới:
- Inventory: bắt buộc nhận mọi transition.
- Analytics: có thể chấp nhận sampling trong giờ cao điểm.
- Dashboard: chỉ cần trạng thái mới nhất.

Có thể chọn:
- Inventory dùng durable log hoặc luồng không drop; không phụ thuộc vào offer best-effort.
- Analytics có thể dùng offer với callback drop và metric, nếu nghiệp vụ chấp nhận mất mẫu.
- Dashboard có thể dùng một state store/latest-value channel để coalesce update theo order ID.

Không nên gửi tất cả ba nhánh qua cùng một policy nếu yêu cầu dữ liệu khác nhau. Khi cần độc lập về durability, replay và offset, nên tách nguồn hoặc dùng broker hỗ trợ consumer group/subscription riêng.

## 22. Bài thực hành: xử lý subscriber chậm

Một Publisher phát OrderEvent tới ba Subscriber:
- Inventory xử lý 5.000 event/s.
- Analytics xử lý 3.000 event/s.
- Notification xử lý 500 event/s.
- Burst đầu vào đạt 6.000 event/s trong 3 giây.
- Mỗi buffer được cấu hình capacity 1.024 item.

Hãy trả lời:

1. Với submit, subscriber nào có thể làm producer chờ?
2. Với offer và onDrop trả false, subscriber nào có thể bị drop trước?
3. Inventory và Analytics có tiếp tục nhận event mà Notification bị drop không?
4. Buffer 1.024 có đủ hấp thụ burst không? Hãy ước lượng backlog cho từng subscriber.
5. Có nên tăng buffer lên 100.000 không? Phân tích memory và latency.
6. Notification có thể chuyển sang durable queue như thế nào?
7. Dashboard nếu chỉ cần trạng thái mới nhất nên dùng coalesce ra sao?
8. Metric nào chứng minh subscriber đã phục hồi sau burst?

<details>
<summary>Gợi ý lời giải</summary>

Notification là subscriber chậm nhất nên buffer của nó có nguy cơ đầy trước. Với submit, producer có thể bị chặn bởi subscriber này dù Inventory và Analytics xử lý nhanh hơn. Với offer, event có thể được gửi tới Inventory và Analytics nhưng drop cho Notification, tạo fan-out không đồng đều.

Backlog lý thuyết trong 3 giây:
- Inventory: max(0, 6.000 - 5.000) × 3 = 3.000 item.
- Analytics: max(0, 6.000 - 3.000) × 3 = 9.000 item.
- Notification: max(0, 6.000 - 500) × 3 = 16.500 item.

Các con số giả định tốc độ ổn định và không có demand/buffer khác; chúng cho thấy 1.024 item không đủ hấp thụ toàn bộ burst nếu không có cơ chế khác. Tăng buffer lớn có thể giữ nhiều payload và tăng event age; cần kiểm tra memory budget và latency. Notification quan trọng nên được ghi vào durable queue/outbox với retry và idempotency. Dashboard có thể coalesce theo order ID để giữ trạng thái mới nhất. Theo dõi lag, drop, consume rate, event age, queue wait và thời gian trở về mức lag bình thường.

</details>

### Câu hỏi tự kiểm tra

1. **Demand được gửi bằng API nào?** Subscription.request(n).
2. **submit xử lý buffer đầy ra sao?** Chờ capacity và có thể block producer.
3. **offer xử lý subscriber chậm ra sao?** Gọi onDrop và có thể drop item cho subscriber đó.
4. **Callback onDrop trả true có ý nghĩa gì?** Yêu cầu thử gửi lại item một lần.
5. **offer có timeout khác offer thường thế nào?** Có thể chờ capacity trong giới hạn thời gian trước khi áp dụng onDrop.
6. **Một subscriber bị drop có nghĩa subscriber khác cũng mất item không?** Không; mỗi subscriber có buffer và kết quả riêng.
7. **SubmissionPublisher có lưu event bền vững không?** Không; buffer nằm trong memory.
8. **Vì sao không nên block trong onDrop?** Callback nằm trên đường publish và có thể làm nghẽn producer.
9. **Buffer lớn có giải quyết overload kéo dài không?** Không; chỉ trì hoãn lúc đầy và tăng memory/latency.
10. **Khi nào cần durable broker?** Khi từng consumer cần delivery bền vững, replay và xử lý độc lập.

## 23. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Demand** | Số phần tử Subscriber yêu cầu Publisher phát |
| **Subscription** | Hợp đồng request và cancel giữa Publisher/Subscriber |
| **Subscriber lag** | Số item ước lượng đã gửi nhưng chưa được tiêu thụ |
| **SubmissionPublisher** | Publisher bất đồng bộ có buffer riêng cho mỗi subscriber |
| **submit** | Publish và chờ khi thiếu buffer capacity |
| **offer** | Thử publish không chờ và áp dụng onDrop khi subscriber lag |
| **Timed offer** | Offer có giới hạn thời gian chờ |
| **onDrop** | Callback quyết định có thử lại một lần khi subscriber không có capacity |
| **Backpressure** | Điều tiết upstream theo khả năng downstream |
| **Drop newest** | Bỏ item mới khi không thể nhận |
| **Coalescing** | Gộp nhiều update thành trạng thái mới nhất |
| **Admission control** | Giới hạn việc nhận thêm công việc |
| **Durable backlog** | Hàng đợi/log lưu bền vững để retry và replay |
| **Fan-out** | Phát một item tới nhiều subscriber |
| **Event age** | Thời gian từ lúc tạo event đến lúc được xử lý |

## 24. Kết luận

Flow định nghĩa demand thông qua Subscription.request(n), còn SubmissionPublisher cung cấp buffer riêng cho từng subscriber và các chính sách publish phù hợp với tình trạng downstream. submit ưu tiên chờ capacity để tiếp tục giao item; offer cho phép producer tiếp tục và áp dụng callback khi subscriber chậm; timed offer giới hạn thời gian chờ trước khi xử lý tình huống không có capacity.

Không có chính sách nào phù hợp cho mọi loại event. Chọn dựa trên semantics: dữ liệu có thể drop, coalesce, reject hay phải lưu bền vững. Theo dõi lag, demand, drop, callback duration, event age và executor saturation; kiểm thử với subscriber chậm và burst thực tế. Khi buffer đầy, hệ thống phải có quyết định rõ ràng để bảo toàn dữ liệu cần thiết và giữ tải trong giới hạn vận hành.
