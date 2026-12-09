# Phân biệt mô hình khai báo với cơ chế hướng sự kiện hoặc phản ứng bên dưới

Một chương trình khai báo mô tả kết quả, quy tắc, quan hệ hoặc trạng thái mong muốn. Nó cho biết điều gì cần đúng, dữ liệu nào cần được chọn hoặc hệ thống cần hội tụ về trạng thái nào. Trong khi đó, cơ chế hướng sự kiện (event-driven) và lập trình phản ứng (reactive) mô tả cách hệ thống nhận thay đổi, truyền tín hiệu và kích hoạt công việc theo thời gian.

Hai khái niệm này thường xuất hiện cùng nhau nhưng thuộc hai lớp khác nhau. Một truy vấn SQL là khai báo dù database có thể thực thi nó bằng iterator pull, pipeline push hoặc song song. Một pipeline reactive có thể dùng các toán tử khai báo như filter/map, nhưng việc subscribe, backpressure, scheduler và cancellation quyết định cách dữ liệu thực sự di chuyển. Một controller desired-state có thể chỉ mô tả replicas = 3, còn event từ API server đánh thức controller để reconcile trạng thái.

Hiểu rõ ranh giới này giúp thiết kế hệ thống không nhầm specification với cơ chế kích hoạt và điều phối. Mô hình khai báo xác định ý nghĩa cần giữ; event-driven/reactive runtime quyết định khi nào và bằng cách nào engine đánh giá ý nghĩa đó. Bài này kết nối SQL, Java Stream, logic/constraint, DSL và desired state với event loop, message broker, reactive stream, push/pull, thời gian và consistency.

## 1. Hai câu hỏi khác nhau: điều gì đúng và điều gì kích hoạt xử lý?

Khi đọc một chương trình, hãy tách hai câu hỏi:

1. **Specification:** kết quả hoặc trạng thái nào được yêu cầu? Những điều kiện và quan hệ nào phải được thỏa?
2. **Execution mechanism:** hệ thống nhận dữ liệu hoặc thay đổi bằng cách nào, khi nào đánh giá specification, truyền kết quả ra sao và xử lý áp lực tải thế nào?

Ví dụ:

~~~sql
SELECT id, total
FROM orders
WHERE status = 'PAID'
  AND total > 500000;
~~~

SQL mô tả tập hàng cần trả về. Nó không nói ứng dụng phải mở socket nào, đọc từng page ra sao, chạy thread nào hay dùng index nào. Database optimizer và execution engine quyết định những việc đó.

Một ví dụ khác:

~~~text
desired replicas = 3
~~~

Đây là trạng thái mong muốn. Controller có thể được đánh thức bởi event “pod changed”, bởi timer hoặc bởi một lần polling. Cách kích hoạt không làm thay đổi ý nghĩa của desired state.

## 2. Declarative không đồng nghĩa với event-driven

Đây là hai trục độc lập:

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| Declarative vs imperative | Mô tả kết quả/quy tắc hay liệt kê các bước? | SQL SELECT so với vòng lặp tự lọc từng hàng |
| Event-driven vs request/poll driven | Công việc bắt đầu do event, lời gọi trực tiếp hay chu kỳ kiểm tra? | Message broker, HTTP request, polling |
| Reactive vs blocking | Dữ liệu và tín hiệu được truyền không đồng bộ, có điều tiết demand hay chờ đồng bộ? | Reactive Streams so với blocking call |
| Push vs pull | Bên sản xuất đẩy dữ liệu hay bên tiêu thụ yêu cầu dữ liệu? | Callback push, iterator pull |

Một hệ thống có thể là:

- Khai báo và event-driven: rule engine nhận event rồi đánh giá rule.
- Khai báo và pull-based: database thực thi query khi client gọi và pull row từ operator upstream.
- Imperative và event-driven: callback nhận message rồi chạy chuỗi lệnh cập nhật.
- Imperative và polling: worker định kỳ đọc queue rồi xử lý bằng các bước tuần tự.

Không nên suy ra cách thực thi chỉ từ phong cách viết specification.

## 3. Event, command và state là ba khái niệm riêng

Trong kiến trúc hướng sự kiện, cần phân biệt:

- **Command:** yêu cầu một hành động, ví dụ ReserveInventory hoặc CancelOrder. Command có thể được chấp nhận hoặc từ chối.
- **Event:** sự kiện đã xảy ra, ví dụ InventoryReserved hoặc OrderCancelled. Event thường được xem là một sự thật đã xảy ra và không nên sửa nội dung sau khi phát hành.
- **State:** trạng thái hiện tại được suy ra hoặc lưu lại, ví dụ order.status = CONFIRMED.

Một command có thể tạo ra zero hoặc nhiều event. Event có thể được dùng để cập nhật state hoặc đánh giá specification.

~~~text
Command: ConfirmOrder
       |
       v
Application / domain logic
       |
       +----> State change: order.status = CONFIRMED
       |
       +----> Event: OrderConfirmed
                         |
                         v
                  Subscribers / projections
~~~

Specification có thể mô tả khi nào command hợp lệ hoặc state nào phải được duy trì. Event là tín hiệu về thay đổi; nó không tự định nghĩa toàn bộ quy tắc nghiệp vụ.

## 4. Event-driven architecture: event kích hoạt các thành phần quan tâm

Một hệ thống event-driven thường có producer, event channel/broker và consumer:

~~~text
Producer
   |
   v
Event broker / event log
   |
   +------> Consumer A
   |
   +------> Consumer B
   |
   +------> Consumer C
~~~

Producer phát event mà không cần gọi trực tiếp từng consumer. Consumer đăng ký nhận loại event mình quan tâm rồi thực hiện công việc riêng.

Ví dụ, khi OrderConfirmed được phát:

- Inventory projection cập nhật số đơn đã xác nhận.
- Notification consumer gửi thông báo.
- Analytics consumer cập nhật số liệu.
- Shipping consumer tạo yêu cầu giao hàng.

Event-driven giúp giảm phụ thuộc trực tiếp giữa producer và consumer, nhưng tạo thêm vấn đề về delivery, ordering, duplicate, retry, schema evolution và eventual consistency.

## 5. Reactive programming: mô tả phép biến đổi trên dữ liệu theo thời gian

Reactive programming thường mô hình hóa dữ liệu hoặc sự kiện như một luồng giá trị theo thời gian. Thay vì gọi một hàm và nhận ngay một kết quả đơn lẻ, ứng dụng mô tả cách xử lý các giá trị sẽ đến:

~~~text
Event source
    |
    v
filter(condition)
    |
    v
map(transformation)
    |
    v
window(time interval)
    |
    v
aggregate
    |
    v
Subscriber
~~~

Các toán tử filter, map, window và aggregate mô tả phép biến đổi. Runtime quản lý subscription, phát dữ liệu, scheduler, backpressure, error và cancellation.

Reactive không nhất thiết đồng nghĩa với message broker hoặc distributed system. Một reactive stream có thể chạy trong một process; một event-driven architecture có thể dùng callback blocking và không có Reactive Streams backpressure.

## 6. Phân biệt event-driven với reactive

Hai khái niệm thường giao nhau nhưng không đồng nhất:

| Event-driven | Reactive |
|---|---|
| Tổ chức xử lý quanh event và consumer | Tổ chức xử lý quanh luồng dữ liệu/tín hiệu và phép biến đổi |
| Có thể dùng broker, event bus hoặc callback | Thường có publisher/subscriber và operator pipeline |
| Không tự bảo đảm backpressure | Reactive Streams định nghĩa cơ chế demand/backpressure |
| Có thể xử lý từng event bằng lệnh imperative | Có thể kết hợp operator khai báo để biến đổi stream |
| Thường nhấn mạnh sự tách rời producer/consumer | Thường nhấn mạnh propagation, composition và non-blocking flow |

Một consumer đọc Kafka message rồi gọi service tuần tự là event-driven, nhưng chưa chắc là reactive. Một ứng dụng dùng reactive stream của UI click events trong cùng process là reactive, nhưng không nhất thiết dùng event broker.

Thuật ngữ reactive còn được dùng ở cấp kiến trúc hệ thống. Một reactive system theo nghĩa kiến trúc nhấn mạnh khả năng phản hồi (responsive), phục hồi khi lỗi (resilient), co giãn theo tải (elastic) và hướng thông điệp (message-driven). Reactive Streams là một contract kỹ thuật cụ thể về publisher/subscriber và demand. Một ứng dụng dùng Flow không tự động trở thành reactive system có đủ các thuộc tính kiến trúc đó.

## 7. Push và pull mô tả hướng truyền dữ liệu

Trong mô hình **push**, producer chủ động gửi dữ liệu tới consumer khi có giá trị mới:

~~~text
Producer --push(value)--> Consumer
~~~

Trong mô hình **pull**, consumer yêu cầu dữ liệu khi sẵn sàng:

~~~text
Consumer --request/next()--> Producer
Consumer <--value---------- Producer
~~~

Push có độ trễ thấp khi event xuất hiện nhưng producer có thể tạo dữ liệu nhanh hơn consumer xử lý. Pull cho consumer quyền kiểm soát tốc độ lấy dữ liệu nhưng có thể tạo overhead polling hoặc request từng phần.

Reactive Streams kết hợp publisher/subscriber với demand: subscriber báo số phần tử mình sẵn sàng nhận; publisher không được phát vượt quá demand đã được yêu cầu theo contract. Đây là cơ sở của backpressure.

## 8. Backpressure bảo vệ consumer chậm

Giả sử nguồn phát 10.000 event/giây nhưng consumer chỉ xử lý 2.000 event/giây. Nếu producer push không giới hạn, queue có thể tăng liên tục và cuối cùng làm cạn memory.

Backpressure cho phép downstream truyền tín hiệu demand hoặc giới hạn tốc độ:

~~~text
Source: 10,000 events/s
          |
          v
Buffer / operator
          |
          v
Consumer capacity: 2,000 events/s
          |
          +---- demand limits upstream
~~~

Các chiến lược thường gặp:

- Request theo batch nhỏ.
- Bounded buffer và policy khi buffer đầy.
- Drop hoặc sample dữ liệu nếu nghiệp vụ cho phép.
- Latest-value strategy cho trạng thái chỉ cần giá trị mới nhất.
- Throttle/debounce theo thời gian.
- Tăng consumer concurrency trong giới hạn backend.

Không có một policy đúng cho mọi luồng. Với thanh toán hoặc audit event, drop có thể không chấp nhận được. Với vị trí con trỏ chuột, chỉ giữ giá trị mới nhất có thể đủ.

## 9. Declarative operator pipeline không tự nói rõ khi nào chạy

Một pipeline có thể được viết:

~~~java
Stream<Order> paid = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total().compareTo(limit) > 0);
~~~

Đây là Java Stream pipeline khai báo các bước biến đổi dữ liệu. Intermediate operations thường lazy; việc xử lý bắt đầu khi có terminal operation như collect, count hoặc forEach.

Java Stream thường xử lý một nguồn hữu hạn theo một lần tiêu thụ. Nó không tự trở thành event stream liên tục chỉ vì có filter/map. Nếu muốn xử lý dữ liệu đến liên tục, cần một abstraction dành cho event/reactive stream, queue consumer hoặc cơ chế tương ứng.

## 10. Java Flow và Reactive Streams

Java 9 đưa vào java.util.concurrent.Flow với các vai trò Publisher, Subscriber, Subscription và Processor. Reactive Streams là đặc tả giao diện tương ứng được thiết kế để phối hợp asynchronous stream và backpressure; Flow cung cấp các interface trong JDK.

Một subscriber điển hình:

~~~java
import java.util.concurrent.Flow;

public final class OrderSubscriber
        implements Flow.Subscriber<OrderEvent> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(OrderEvent event) {
        process(event);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
~~~

Đây là ví dụ tối giản minh họa demand từng phần tử; OrderEvent, process, report và finish là kiểu/hàm của ứng dụng. process cần hoàn tất nhanh hoặc chuyển công việc sang executor có giới hạn; không nên block signal thread trong thời gian dài. Ứng dụng thật cần xử lý thread-safety, cancellation, lỗi trong process và request theo batch phù hợp. Publisher phải tuân thủ contract của Flow; không thể tùy ý gọi onNext trước khi subscriber đăng ký hoặc vượt quá số phần tử đã request.

Các thư viện như Project Reactor và RxJava cung cấp operator phong phú hơn, scheduler và cách tích hợp với framework. Chúng vẫn cần được hiểu theo contract subscription, error, demand và cancellation.

## 11. Assembly time, subscription time và execution time

Một reactive pipeline thường có nhiều thời điểm:

1. **Assembly time:** tạo publisher và nối các operator.
2. **Subscription time:** subscriber đăng ký và bắt đầu yêu cầu dữ liệu.
3. **Signal time:** onNext/onError/onComplete được phát.
4. **Side-effect time:** một hành động bên ngoài được thực hiện khi signal đi qua operator tương ứng.

Ví dụ Reactor:

~~~java
import java.time.Instant;
import reactor.core.publisher.Mono;

Mono<Instant> captured = Mono.just(Instant.now());

Mono<Instant> evaluatedOnSubscribe =
    Mono.defer(() -> Mono.just(Instant.now()));
~~~

Mono.just nhận giá trị đã được tính ngay khi biểu thức được tạo; Mono.defer trì hoãn việc tạo publisher con đến lúc subscribe. Vì vậy, hai pipeline có thể trả thời điểm khác nhau dù nhìn gần giống nhau.

Mono và Flux trong các ví dụ là các kiểu của Project Reactor, không thuộc Java Stream API hay JDK Flow.

Một pipeline có thể được subscribe nhiều lần. Với cold publisher, mỗi subscription thường khởi động một lần thực thi nguồn mới. Với hot publisher, nguồn có thể phát độc lập với subscriber và nhiều subscriber có thể quan sát cùng luồng đang chạy. Cần đọc contract cụ thể của publisher/operator.

## 12. Cold stream và hot stream

**Cold stream** thường bắt đầu công việc khi có subscriber. Mỗi subscriber có thể nhận một lần thực thi độc lập:

~~~text
Subscriber A ---> subscribe ---> Source execution A
Subscriber B ---> subscribe ---> Source execution B
~~~

Ví dụ, một publisher cold có thể gọi HTTP service mới cho mỗi subscription.

**Hot stream** có thể phát event dù hiện tại không có subscriber. Subscriber mới thường chỉ nhận event từ thời điểm tham gia, trừ khi nguồn có replay/cache:

~~~text
Shared event source: e1 -- e2 -- e3 -- e4 -- e5
                         |              |
                     Subscriber A   Subscriber B joins
~~~

Hot/cold ảnh hưởng đến số lần side effect, khả năng bỏ lỡ event, replay và lifecycle. Không nên giả định gọi subscribe lần thứ hai chỉ là đọc lại cùng kết quả.

## 13. SQL declarative và pull-based execution

SQL mô tả quan hệ kết quả:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Database có thể thực thi bằng volcano/iterator model: mỗi operator cung cấp next() để operator phía trên yêu cầu tuple tiếp theo. Đây là pull-based execution ở tầng operator, dù client gửi query bằng một request.

Một số engine cũng dùng vectorized execution, pipeline push, parallel exchange hoặc hybrid model. Optimizer chọn physical plan; người viết SQL không cần mô tả thứ tự từng bước đọc bảng, join và aggregate.

Vì vậy, SQL là declarative ở lớp specification nhưng execution engine có thể dùng pull, push hoặc mô hình kết hợp. Không nên gọi một query là event-driven chỉ vì database có cơ chế internal callback hoặc background worker.

## 14. Java Stream và reactive stream khác nhau ở nguồn dữ liệu và lifecycle

| Đặc điểm | Java Stream | Reactive stream |
|---|---|---|
| Nguồn thường gặp | Collection, array, I/O source hữu hạn | Event source, async API, queue, network |
| Lifecycle | Một lần terminal consumption | Subscription và signal lifecycle |
| Cardinality | Thường hữu hạn hoặc kết thúc theo source | Có thể hữu hạn hoặc vô hạn |
| Backpressure | Không có demand protocol chuẩn của Reactive Streams | Có demand/backpressure theo contract |
| Async | Stream API không tự cung cấp asynchronous non-blocking pipeline | Thường hỗ trợ asynchronous/non-blocking |
| Error | Exception trong terminal execution | Error signal hoặc framework-specific channel |
| Cancellation | Không có protocol cancellation tổng quát cho mọi pipeline | Subscription có cancel |

Java Stream phù hợp với transform/reduce dữ liệu đã có. Reactive stream phù hợp khi dữ liệu đến theo thời gian, có I/O bất đồng bộ hoặc cần điều tiết tốc độ giữa producer và consumer.

Không phải cứ dùng reactive là nhanh hơn. Nếu workload là một list nhỏ trong bộ nhớ, Java Stream hoặc vòng lặp thường đơn giản hơn. Reactive abstraction hữu ích khi lifecycle, concurrency, I/O và backpressure là vấn đề thực tế.

## 15. Desired state có thể được kích hoạt bởi event hoặc polling

Một controller có thể khai báo:

~~~yaml
spec:
  replicas: 3
  image: app:v2
~~~

Controller so sánh desired state với observed state rồi tạo hành động để giảm chênh lệch:

~~~text
Desired state
     |
     v
Compare with observed state
     |
     v
Compute difference
     |
     v
Apply corrective action
     |
     v
Observe again
~~~

Controller có thể được đánh thức khi API server phát event, theo timer hoặc bằng polling. Dù trigger nào được dùng, specification vẫn nói replicas = 3 và image = app:v2.

Đây là ví dụ điển hình cho sự tách biệt: desired-state model mô tả trạng thái cuối; reconciliation loop là cơ chế phản ứng và hội tụ.

## 16. Reconciliation loop là một dạng reactive controller

Một reconciliation loop thường:

1. Nhận tín hiệu có resource thay đổi.
2. Đọc desired state và observed state mới nhất.
3. Tính diff.
4. Thực hiện một hoặc vài action.
5. Chờ event tiếp theo hoặc lên lịch reconcile lại.

Controller nên idempotent: nếu trạng thái đã đạt mục tiêu, chạy lại không tạo thay đổi dư thừa. Event có thể bị duplicate hoặc coalesce; controller vẫn phải đọc trạng thái mới nhất thay vì giả định mỗi event tương ứng đúng một lần thay đổi.

Event chỉ là tín hiệu “có thể cần kiểm tra”. State hiện tại và specification mới là căn cứ quyết định action nào cần làm.

## 17. Change Data Capture kết nối database với event stream

Change Data Capture (CDC) ghi nhận thay đổi ở database và chuyển chúng thành event hoặc change record:

~~~text
Database transaction log
          |
          v
       CDC reader
          |
          v
   Change event stream
          |
          +----> Search index
          +----> Analytics view
          +----> Cache projection
~~~

CDC cho phép consumer cập nhật projection hoặc materialized view khi dữ liệu nguồn thay đổi. Một query khai báo có thể mô tả projection cần duy trì; CDC là cơ chế cung cấp delta.

Phải xác định event biểu diễn row-level change hay business event. Một row update có thể chỉ là thay đổi kỹ thuật; event OrderConfirmed có ý nghĩa nghiệp vụ rõ hơn. Không nên tự suy ra mọi row update đều tương đương một domain event.

## 18. Event sourcing khác với reactive execution

Event sourcing lưu các event như nguồn sự thật để dựng lại state:

~~~text
OrderCreated
OrderItemAdded
PaymentAuthorized
OrderConfirmed
       |
       v
Fold / reduce events
       |
       v
Current order state
~~~

Reducer có thể là một phép tính thuần: nhận state trước và event kế tiếp để tạo state mới. Đây là cách xây dựng state từ chuỗi sự kiện; việc phát event, lưu event log và consumer phản ứng là các cơ chế runtime xung quanh.

Event sourcing không tự động là reactive programming. Có thể replay event log tuần tự bằng một batch process. Ngược lại, reactive stream có thể xử lý giá trị mà không lưu event log lâu dài.

## 19. Event time và processing time

Trong hệ thống stream, cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo timestamp của nguồn.
- **Processing time:** thời điểm hệ thống nhận hoặc xử lý sự kiện.
- **Ingestion time:** thời điểm event được ghi nhận vào pipeline/broker.

Ví dụ, một giao dịch xảy ra lúc 10:00 nhưng thiết bị offline và gửi lên lúc 10:05. Event time là 10:00; processing time có thể là 10:05.

Nếu tính doanh thu theo processing time, giao dịch sẽ được tính vào cửa sổ 10:05. Nếu tính theo event time, nó thuộc cửa sổ 10:00. Hai kết quả có thể khác nhau.

DSL hoặc query specification cho stream cần nói rõ timestamp nào điều khiển window, watermark và late-event policy.

## 20. Windowing biến luồng vô hạn thành các tập hữu hạn

Một stream có thể được chia thành cửa sổ:

- Tumbling window: các khoảng cố định, không chồng lấn.
- Sliding window: cửa sổ trượt, có thể chồng lấn.
- Session window: gom event theo khoảng im lặng giữa các hoạt động.

Ví dụ tumbling window 1 phút:

~~~text
10:00:00 - 10:00:59 -> Window A
10:01:00 - 10:01:59 -> Window B
10:02:00 - 10:02:59 -> Window C
~~~

Một specification có thể nói “đếm số đơn đã thanh toán trong mỗi phút”. Runtime phải xác định timestamp, watermark, late arrival, trigger phát kết quả và việc cập nhật cửa sổ đã phát.

## 21. Late events và watermark

Event có thể đến muộn hoặc sai thứ tự. Watermark là một ước lượng tiến độ event time mà engine dùng để quyết định khi nào một cửa sổ có thể được xem là gần hoàn tất theo policy.

Nếu event có event time 10:00:30 đến sau khi watermark đã vượt 10:01:00, engine cần một chính sách:

- Drop event quá muộn.
- Ghi vào side output để xử lý riêng.
- Cho phép cập nhật kết quả cửa sổ đã phát.
- Mở cửa sổ correction trong một khoảng grace period.

Watermark không chứng minh tuyệt đối rằng sẽ không còn event cũ hơn; nó là một phần của contract vận hành dựa trên giả định về độ trễ và policy.

## 22. Ordering và partitioning

Event stream thường chỉ bảo đảm thứ tự trong một phạm vi nhất định, chẳng hạn trong một partition hoặc theo key. Không nên mặc định toàn bộ event từ nhiều producer có một thứ tự toàn cục.

Nếu cần thứ tự theo orderId, có thể partition theo orderId để event của cùng order được xử lý tuần tự trong partition tương ứng. Nếu consumer xử lý song song trong partition, vẫn phải giữ sequencing theo key khi nghiệp vụ yêu cầu.

Timestamp không luôn đủ để xác định thứ tự nhân quả. Hai event có thể cùng timestamp; đồng hồ giữa các máy có thể lệch. Có thể cần sequence number, aggregate version hoặc causal metadata.

## 23. Consistency: immediate, eventual và read-your-writes

Event-driven systems thường cập nhật projection bất đồng bộ. Sau khi command commit, event có thể cần thời gian mới đến consumer:

~~~text
Command accepted
      |
      v
Write model committed
      |
      v
Event published
      |
      v
Read projection updated later
~~~

Trong khoảng trễ, write model đã có dữ liệu mới nhưng read projection vẫn cũ. Đây là eventual consistency.

API cần định nghĩa điều client có thể quan sát:

- Strong/transactional read từ nguồn chính.
- Eventual read có thể trễ.
- Read-your-writes bằng cách chờ projection version đạt mức cần thiết.
- Trả projection version/offset để client biết dữ liệu đến đâu.

Không nên hiển thị projection cũ như thể nó phản ánh ngay command vừa thực hiện.

## 24. Exactly-once không phải bảo đảm mặc định của event pipeline

Consumer có thể xử lý một event, commit side effect rồi crash trước khi xác nhận offset. Khi khởi động lại, event được gửi lại.

Các hệ thống thường phải xử lý at-least-once delivery bằng:

- Event ID ổn định.
- Deduplication.
- Idempotent handler.
- Transactional offset/state update khi broker và storage hỗ trợ.
- Outbox/inbox pattern.

“Exactly once” thường chỉ đúng trong phạm vi và điều kiện cụ thể của một nền tảng hoặc transaction boundary. Không nên suy ra một lần giao event đồng nghĩa side effect bên ngoài chỉ xảy ra đúng một lần.

## 25. Side effect trong reactive pipeline

Operator filter/map nên mô tả phép biến đổi thuần khi có thể. Nếu đặt gửi email hoặc ghi database trong một operator được đánh giá lại, retry hoặc subscribe nhiều lần, side effect có thể lặp.

Ví dụ ý tưởng:

~~~java
import reactor.core.publisher.Flux;

Flux<Order> confirmedOrders = orderEvents
    .filter(event -> event.type() == ORDER_CONFIRMED)
    .map(OrderEvent::toOrder);
~~~

Đây là pipeline mô tả cách lọc và chuyển đổi. Việc subscribe và các operator side-effect mới kích hoạt xử lý theo lifecycle của publisher. Nếu cần ghi database hoặc publish message, hãy xác định rõ retry boundary, transaction, idempotency key và xử lý lỗi.

Không dùng logging hoặc metric trong callback như bằng chứng rằng mỗi event chỉ được xử lý một lần. Retry, replay, resubscription hoặc broker redelivery có thể gọi lại handler.

## 26. Cancellation không luôn thu hồi side effect đã xảy ra

Khi subscriber cancel:

- Publisher có thể dừng phát thêm item.
- Một task đang chạy có thể nhận cancellation signal.
- HTTP request có thể được hủy nếu client/server hỗ trợ.
- Database statement có thể được cancel theo driver/server.

Nhưng cancellation không thể tự thu hồi một email đã gửi, payment đã capture hoặc transaction đã commit. Hệ thống cần phân biệt “ngừng chờ kết quả” với “đã hủy chắc chắn hành động bên ngoài”.

Nếu operation có thể đã hoàn tất nhưng caller không nhận được response, trạng thái là unknown outcome. Cần query trạng thái, idempotency key hoặc reconciliation để xác định kết quả.

## 27. Error channel và retry policy

Reactive pipeline thường có terminal error signal. Một lỗi có thể:

- Kết thúc subscription.
- Được chuyển thành fallback value.
- Được retry theo policy.
- Được gửi sang dead-letter/side channel.
- Được ghi nhận và bỏ qua nếu nghiệp vụ cho phép.

Không nên dùng fallback mặc định để biến mọi lỗi thành empty stream. Nếu database timeout bị đổi thành Flux.empty(), người dùng có thể hiểu nhầm là “không có bản ghi”.

Retry chỉ phù hợp với lỗi tạm thời và operation có thể lặp an toàn. Cần giới hạn attempts, backoff, jitter, deadline tổng và idempotency. Syntax/type errors hoặc permission errors không nên retry.

## 28. Observability cho declarative/reactive systems

Để hiểu một specification được kích hoạt và thực thi ra sao, cần quan sát:

- Specification/query/rule version.
- Trigger event, request hoặc polling cycle.
- Subscription ID và consumer group/partition nếu có.
- Event time, processing time và lag.
- Demand, queue depth, buffer size và dropped item count.
- Scheduler/thread pool utilization.
- Execution latency theo stage.
- Retry, duplicate, cancellation và terminal error.
- Projection/version hoặc reconciliation generation.

Trace nên nối được từ event producer tới consumer và side effect. Không đưa payload nhạy cảm hoặc user identifier có cardinality cao vào metric labels.

## 29. Kiểm thử specification độc lập với cơ chế kích hoạt

Có thể tách test thành nhiều lớp:

1. **Specification tests:** predicate, rule, query hoặc desired state cho kết quả đúng với input cố định.
2. **Operator tests:** filter/map/window/aggregate giữ semantics mong đợi.
3. **Runtime tests:** subscription, demand, cancellation, scheduler và lifecycle.
4. **Event contract tests:** schema, event ID, ordering và version.
5. **Integration tests:** broker/database/CDC và transaction boundary.
6. **Failure tests:** duplicate, retry, timeout, late event, consumer restart.
7. **Consistency tests:** projection lag, read-your-writes và replay.

Nếu specification đúng nhưng runtime giao event trùng, đó là lỗi delivery/handler. Nếu runtime đúng nhưng predicate sai, đó là lỗi specification. Tách test giúp xác định đúng lớp chịu trách nhiệm.

## 30. Ví dụ tổng hợp: cảnh báo đơn hàng giá trị cao

Yêu cầu nghiệp vụ: khi một đơn hàng được xác nhận, nếu tổng tiền lớn hơn ngưỡng cấu hình thì tạo cảnh báo.

Specification:

~~~text
OrderConfirmed
AND order.total > configuredThreshold
=> HighValueOrderAlert
~~~

Runtime event-driven:

~~~text
Order service
    |
    v
Publish OrderConfirmed
    |
    v
Event broker
    |
    v
Alert consumer
    |
    v
Evaluate declarative rule
    |
    +---- false ---> acknowledge
    |
    +---- true ----> write alert/outbox
                         |
                         v
                   Notification publisher
~~~

Rule mô tả điều kiện cần thỏa. Broker, consumer, offset, retry và outbox là cơ chế thực thi. Nếu consumer nhận lại event, event ID và idempotency key ngăn tạo cảnh báo trùng. Nếu threshold đổi, cần quyết định rule mới áp dụng cho event mới hay replay lịch sử; version của rule phải được ghi nhận nếu kết quả audit cần tái lập.

## 31. Những lỗi thiết kế thường gặp

- Coi declarative và event-driven là cùng một khái niệm.
- Giả định Java Stream là event stream vô hạn.
- Coi mọi reactive pipeline là distributed event architecture.
- Không phân biệt command, event và state.
- Dùng push không giới hạn khiến buffer tăng vô hạn.
- Không xác định hot/cold và số lần subscription.
- Đặt side effect vào derived computation có thể chạy lại.
- Dựa vào timestamp để suy ra thứ tự nhân quả toàn cục.
- Không định nghĩa event time, processing time và late-event policy.
- Coi broker delivery là exactly-once cho mọi side effect.
- Không công bố eventual consistency hoặc projection lag.
- Coi cancellation là rollback.
- Retry lỗi không phục hồi hoặc operation không idempotent.
- Để reactive fallback biến lỗi hệ thống thành kết quả rỗng.
- Không test riêng semantics của specification và lifecycle của runtime.

## 32. Checklist thiết kế mô hình khai báo chạy trên runtime phản ứng

Trước khi triển khai, hãy xác nhận:

1. Specification mô tả chính xác kết quả, rule hoặc desired state nào?
2. Trigger là request, event, timer, polling hay subscription?
3. Event, command và state được phân biệt ra sao?
4. Runtime dùng push, pull hay mô hình kết hợp?
5. Nếu là stream, nguồn là hot hay cold và ai sở hữu subscription?
6. Backpressure, bounded buffer và overload policy là gì?
7. Event time, processing time, window và late-event policy được xác định chưa?
8. Ordering chỉ được bảo đảm trong phạm vi nào?
9. Consistency model và projection lag được công bố chưa?
10. Retry, duplicate, idempotency và unknown outcome được xử lý thế nào?
11. Cancellation có truyền tới backend và cleanup tài nguyên không?
12. Side effect có được tách khỏi predicate/derived computation không?
13. Event/schema/rule version có được quản lý không?
14. Có metrics và trace xuyên producer-consumer không?
15. Specification và runtime lifecycle có test riêng không?

Mô hình khai báo và cơ chế hướng sự kiện hoặc phản ứng giải quyết hai vấn đề khác nhau. Specification xác định điều gì cần đúng; event-driven/reactive runtime xác định khi nào và bằng cách nào dữ liệu, tín hiệu và công việc di chuyển. SQL vẫn là khai báo dù engine có thể pull row; Java Stream vẫn là pipeline hữu hạn dù có filter/map; desired state vẫn giữ nguyên ý nghĩa dù controller được đánh thức bằng event hay polling. Khi tách hai lớp, ta có thể thay đổi runtime, tối ưu backpressure hoặc chuyển từ polling sang event trigger mà không làm thay đổi hợp đồng nghiệp vụ của specification.
