# Vai trò Reactor hoặc RxJava trong luồng bất đồng bộ

> **Chương:** Công cụ xử lý  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Hiểu vì sao Reactor và RxJava hữu ích khi xây luồng xử lý dữ liệu bất đồng bộ trong Java; phân biệt `Publisher`, `Subscriber`, `Subscription`, demand/backpressure, cold/hot source, Scheduler và các toán tử nối chuỗi. Người học lựa chọn đúng giữa `Flux`/`Mono` của Reactor và `Flowable`/`Observable` của RxJava, kiểm soát concurrency, thứ tự, lỗi, retry và tài nguyên, rồi liên hệ đến batch, streaming, checkpoint và xử lý phân tán.

Một hệ thống nhận thông điệp thanh toán, kiểm tra schema, bổ sung dữ liệu sản phẩm, lọc, nhóm, tính tổng và ghi kết quả. Trong phiên bản tuần tự, mỗi bước hoàn thành rồi mới đến bước tiếp theo. Khi cần gọi API hoặc database với độ trễ không đoán trước, chờ tuần tự có thể lãng phí thời gian. Tuy nhiên, đơn giản tạo nhiều threads rồi gửi yêu cầu đồng thời dễ dẫn tới tăng hàng đợi không giới hạn, ghi lặp khi retry, kết quả đến sai thứ tự và lỗi không được quan sát.

**Reactor** và **RxJava** là hai thư viện lập trình phản ứng (*reactive programming*) giúp mô tả **dòng dữ liệu có thể đến bất đồng bộ** bằng các toán tử khai báo: chuyển đổi, lọc, ghép, giới hạn số tác vụ đồng thời, xử lý lỗi, hủy subscription và kết hợp những nguồn có thời gian hoàn thành khác nhau. Chúng hỗ trợ điều phối luồng **trong ứng dụng Java**, nhưng **không tự thay thế** broker, database, state store, checkpoint hay giao thức công bố kết quả của pipeline DATA_PROCESSING.

Bài học sử dụng các khái niệm có tính nền tảng, không phụ thuộc một bản phát hành library cụ thể. Ví dụ chính dùng Java 17 và Reactor Core; phần so sánh giới thiệu RxJava 3. Với dự án thực tế, chọn phiên bản dependency tương thích theo BOM/build của dự án thay vì sao chép ngẫu nhiên một số phiên bản.

## 1. Vấn đề nào cần một luồng bất đồng bộ?

Giả sử một lô có 1.000 payment events. Đối với mỗi event, service cần tra thông tin catalog qua network, kiểm tra trạng thái và ghi một kết quả phân tích.

~~~text
Nguồn -> Parse -> Validate -> Catalog lookup -> Normalize -> Aggregate -> Sink
                          network latency
~~~

Với cách gọi tuần tự, mỗi lookup phải xong trước khi lookup kế tiếp bắt đầu. Có thể dùng concurrency để che độ trễ I/O, nhưng cần **giới hạn số việc đang xử lý** và **ngăn producer nhanh làm nghẽn consumer chậm**.

### 1.1. Ba khái niệm cần tách biệt

| Khái niệm | Nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| **Asynchronous** | Gửi công việc và nhận kết quả về sau, không nhất thiết chờ trực tiếp | Tự động có nhiều CPU cores |
| **Non-blocking** | Luồng thực thi không phải ngồi chờ I/O theo lối blocking | Mọi đoạn code đều tự động non-blocking |
| **Concurrent** | Nhiều việc có thể tiến hành xen kẽ hoặc đồng thời | Có thứ tự hoàn tất giống thứ tự nguồn |

Một pipeline `flatMap` cho nhiều HTTP requests đồng thời vẫn có thể trả response theo thứ tự hoàn tất; muốn bảo toàn thứ tự đầu ra phải có chủ ý dùng `concatMap`, `flatMapSequential` hay một cơ chế reordering. Nếu gọi một API blocking trong callback trên event-loop mà không chuyển Scheduler phù hợp, việc sử dụng Reactor **không biến lời gọi đó thành non-blocking**.

### 1.2. Khi reactive hữu ích

- Kết hợp nhiều nguồn bất đồng bộ: message broker adapter, HTTP/gRPC client, non-blocking database driver.
- Giữ pipeline dưới dạng **dòng sự kiện**, không phải một vòng lặp callback lồng nhau khó đọc.
- Truyền backpressure/demand khi các thành phần tuân thủ giao thức.
- Giới hạn concurrency và buffering ở các ranh giới I/O.
- Mô tả timeout, retry và cách chuyển lỗi sang một nhánh có quyết định.
- Quản lý cancel/cleanup khi consumer dừng hoặc request bị hủy.
- Xử lý theo từng phần tử thay vì bắt buộc materialize toàn bộ dữ liệu đầu vào.

### 1.3. Khi không cần reactive

Nếu chỉ xử lý một danh sách nhỏ đã có trong RAM bằng chuẩn hóa, `filter`, `groupingBy` và `Collectors`, Java Collections/Stream API thường đơn giản và dễ kiểm chứng hơn. Nếu tác vụ chủ yếu là CPU-bound, thêm một scheduler hoặc non-blocking API không mặc nhiên làm nhanh hơn; có thể tăng context switching và overhead.

**Chọn công cụ theo đặc tính tải và yêu cầu phục hồi**, không dựa vào tên thư viện.

## 2. Reactive Streams: Publisher, Subscriber, Subscription và demand

Reactor và `Flowable` của RxJava 3 hỗ trợ mô hình Reactive Streams. Trọng tâm là một giao thức mà subscriber có thể **yêu cầu số phần tử tối đa sẵn sàng nhận**.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(E01)
    P->>S: onNext(E02)
    S->>P: request(1)
    P->>S: onNext(E03)
    P->>S: onComplete()
~~~

### Các vai trò

- **Publisher:** Nguồn phát 0 đến nhiều phần tử theo subscription, có thể kết thúc hoặc lỗi.
- **Subscriber:** Nhận `onSubscribe`, `onNext`, `onError`, `onComplete`.
- **Subscription:** Liên kết một subscriber với một publisher; cung cấp `request(n)` và `cancel()`.
- **Demand:** Số phần tử downstream đã yêu cầu nhưng chưa nhận; không phải kích thước hàng đợi cố định của mọi hệ.
- **Backpressure:** Cơ chế để consumer không bị buộc nhận phần tử nhanh hơn mức yêu cầu khi producer/operator tuân thủ semantics.

Một subscriber có thể gọi `request(1)` rồi tiếp tục yêu cầu sau khi xử lý phần tử trước. Nhiều toán tử Reactor tự quản lý request và có thể **prefetch** số phần tử nhất định để tăng throughput; đừng kết luận tất cả publishers luôn phát đúng một phần tử theo từng lời gọi ứng dụng.

### 2.1. Giao thức tín hiệu

Đối với một subscription:

~~~text
onSubscribe
  -> onNext* -> onComplete
  HOẶC
  -> onNext* -> onError
  HOẶC
  -> cancel
~~~

Các tín hiệu kết thúc `onError` và `onComplete` là terminal: không có phần tử mới hợp lệ sau đó trên cùng subscription. Một lỗi không được hiểu như “một event hỏng để bỏ qua rồi tiếp tục” nếu chưa có operator xử lý lỗi chủ đích.

### 2.2. Backpressure không phải durability

Một subscriber yêu cầu 2 phần tử rồi nhận E01 và E02 **không chứng minh** đã ghi E01/E02 bền vững vào database. `request(n)` chỉ điều tiết dòng tín hiệu; source offset commit, retry queue, outbox và sink transaction là các trách nhiệm khác.

### 2.3. Nguồn có thể không kiểm soát tốc độ

Một event callback hay giao diện ngoài có thể đẩy dữ liệu không theo demand. Khi adapter phải buffer, drop hoặc error, cần chọn một chính sách rõ ràng và đo lost events. Đừng suy rằng mọi nguồn “đã là Flux” đều truyền backpressure được tới producer ngoài hệ thống.

## 3. Reactor: Flux và Mono

Reactor Core đưa ra hai kiểu quen thuộc:

| Kiểu | Số phần tử có thể phát | Ví dụ |
| --- | --- | --- |
| `Mono<T>` | Tối đa một giá trị, hoặc hoàn thành rỗng/lỗi | Một HTTP response, một DB lookup, commit result |
| `Flux<T>` | Không, một hoặc nhiều giá trị | Events từ một batch, nhiều records, dòng kết quả |

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Integer> numbers = Flux.just(1, 2, 3, 4, 5);

Flux<Integer> doubledEven = numbers
    .filter(n -> n % 2 == 0)
    .map(n -> n * 2);
// Khi subscribe, phát 4 và 8.

Mono<String> one = Mono.just("ready");
Mono<String> empty = Mono.empty();
Mono<String> failure = Mono.error(
    new IllegalStateException("lookup failed")
);
~~~

### 3.1. Lazy composition và subscription

Định nghĩa một pipeline thường chưa thực hiện business work. Với một cold publisher, công việc bắt đầu khi có subscription:

~~~java
Mono<String> lookup = Mono.fromSupplier(() -> {
    System.out.println("lookup evaluated");
    return "SKU-A";
});

// Phần lớn công việc trong supplier chưa chạy.
lookup.subscribe(value -> System.out.println(value));
~~~

Nếu subscribe hai lần vào cold publisher, supplier có thể chạy hai lần. Điều này **quan trọng với side effects**: tự đặt lệnh charge card hoặc insert DB trong source rồi subscribe hai lần có thể nhân tác động nếu không có idempotency.

### 3.2. Cách đọc chuỗi operator

~~~text
source Flux
  -> map:    chuẩn hóa từng phần tử
  -> filter: chọn bản ghi hợp lệ cho nhánh
  -> flatMap: gọi I/O bất đồng bộ, có thể trả sai thứ tự nguồn
  -> collect: tạo snapshot kết quả hữu hạn
  -> subscribe: kích hoạt luồng và nhận terminal signal
~~~

`map` áp một hàm đồng bộ, trả giá trị thường. `flatMap` dùng khi mỗi phần tử cần chuyển thành một Publisher khác, ví dụ `Mono<Response>` từ HTTP client. `collectList()` biến một Flux hữu hạn thành Mono<List<T>>, nên sẽ **đệm toàn bộ phần tử** và không phù hợp nếu dòng không có điểm kết thúc tự nhiên.

### 3.3. Reactor không phải một broker

`Flux` mô tả cách nhận và biến đổi tín hiệu trong một subscription; nó không tự có durable log, partition ownership, event replay policy hoặc checkpoint. Khi nhận từ Kafka, RabbitMQ hay CDC, các thành phần adapter/driver và thiết kế ứng dụng xác định cách ACK, retry, backpressure qua ranh giới ngoài và phục hồi.

## 4. RxJava 3: Flowable, Observable, Single, Maybe và Completable

RxJava 3 cũng cung cấp một tập kiểu reactive phong phú:

| RxJava 3 | Ý nghĩa | Điểm cần lưu ý |
| --- | --- | --- |
| `Flowable<T>` | Nhiều phần tử, hỗ trợ Reactive Streams backpressure | Tốt khi cần demand giữa producer/consumer |
| `Observable<T>` | Nhiều phần tử, **không** có Reactive Streams backpressure | Cần chính sách buffering/loss khác nếu producer quá nhanh |
| `Single<T>` | Đúng một giá trị hoặc lỗi | Phù hợp một response bắt buộc |
| `Maybe<T>` | Không hoặc một giá trị, hoặc lỗi | Phù hợp lookup có thể không tìm thấy |
| `Completable` | Chỉ tín hiệu hoàn tất hoặc lỗi | Phù hợp thao tác không trả payload |

Ví dụ:

~~~java
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.core.Single;

Flowable<Integer> values = Flowable.just(1, 2, 3, 4);

Flowable<Integer> selected = values
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10);

Single<Long> count = selected.count();
~~~

`Flowable` và `Observable` **không phải hai tên cho cùng semantics**. Với một nguồn phát quá nhanh, Observable không có `Subscription.request(n)` theo Reactive Streams; muốn giới hạn, cần thiết kế operators/schedulers và buffer/loss/error policy phù hợp. Chọn `Flowable` khi demand/backpressure là một phần của hợp đồng.

### 4.1. Reactor và RxJava khác nhau ở đâu?

| Khía cạnh | Reactor | RxJava 3 |
| --- | --- | --- |
| Kiểu 0..N hỗ trợ backpressure | `Flux` | `Flowable` |
| Kiểu 0..1 | `Mono` | `Maybe` (0..1) hoặc `Single` (chính xác 1) |
| Kiểu 0..N không backpressure | Không phải kiểu chuyên dụng chính | `Observable` |
| Chuyển thread xử lý phía nguồn | `subscribeOn` | `subscribeOn` |
| Chuyển context thực thi phía downstream | `publishOn` | `observeOn` |
| I/O blocking adapter | `boundedElastic` thường thích hợp | `Schedulers.io()` là một lựa chọn, cần giới hạn thêm theo tải |
| Hủy | `Disposable.dispose()`/Subscription cancel | `Disposable.dispose()` hoặc Subscription cancel |
| Hệ sinh thái | Tích hợp mạnh với các thành phần Reactor-based | Dùng rộng trong các ứng dụng RxJava và nhiều loại streams |

Không nên chuyển tên operator giữa hai thư viện mà không kiểm tra **đúng overload, typing, backpressure và error semantics**.

## 5. Cấu trúc operator: map, flatMap, concatMap, flatMapSequential

Khi mỗi event tạo ra một tác vụ bất đồng bộ, chọn operator quyết định **concurrency**, **thứ tự** và **bộ nhớ đệm**.

Giả sử E01, E02, E03 đi vào một API có thời gian đáp ứng 80, 10, 30 ms.

| Reactor operator | Concurrent? | Order của kết quả | Tình huống điển hình |
| --- | --- | --- | --- |
| `map(fn)` | Không tự tạo async inner publisher | Theo order tín hiệu upstream | Biến đổi đồng bộ nhanh |
| `flatMap(fn)` | Có thể subscribe nhiều inner publishers | Theo thứ tự phát của inner (có thể khác input) | Gọi I/O độc lập, không cần giữ order |
| `concatMap(fn)` | Xử lý inner publishers tuần tự theo source order | Giữ encounter order | Bước cần trình tự nghiêm ngặt |
| `flatMapSequential(fn, concurrency)` | Có thể bắt đầu nhiều inner publishers cùng lúc | Phát kết quả theo input order, có thể buffer | I/O song song nhưng đầu ra cần đúng thứ tự |

~~~java
Flux<String> input = Flux.just("E01", "E02", "E03");

Flux<String> concurrent = input.flatMap(
    id -> lookupAsync(id), 3
);

Flux<String> ordered = input.flatMapSequential(
    id -> lookupAsync(id), 3
);

Flux<String> oneAtATime = input.concatMap(
    id -> lookupAsync(id)
);
~~~

Ở đây `lookupAsync` là một hàm trong hệ thống thực, trả `Mono<String>`; đoạn này minh họa operator và **không phải một chương trình độc lập**. Ví dụ tự chứa ở phần sau sẽ có source và kết quả cụ thể.

### 5.1. Giữ thứ tự có chi phí

Nếu E01 rất chậm nhưng E02/E03 xong sớm, `flatMapSequential` có thể cần **giữ kết quả sau E01 trong buffer** để không phát ra sai thứ tự. Tăng concurrency không vô hạn cải thiện thông lượng; latency, bộ nhớ và cancellation phải được đánh giá.

`concatMap` giảm concurrency của inner publishers, thường dễ giữ trạng thái tuần tự nhưng throughput thấp nếu I/O chậm. `flatMap` có thể nhanh hơn cho tác vụ độc lập nhưng downstream không được suy rằng event mới nhất luôn xuất hiện cuối cùng.

### 5.2. Async completion order khác event time và offset

Ngay cả khi `flatMapSequential` bảo toàn encounter order của một Flux, nó không chứng minh input được sắp theo eventTime. Nếu source offsets không phản ánh eventTime tăng, giữ nguyên offset order không giải quyết late events hoặc time windows.

## 6. Scheduler, blocking I/O và giới hạn tài nguyên

Asynchronous không có nghĩa tự tạo thread mới cho mọi phần tử. Reactor và RxJava sử dụng Scheduler để quyết định nơi đăng ký và nơi chạy những đoạn công việc nhất định.

### 6.1. Reactor: subscribeOn và publishOn

~~~java
Mono<String> blockingLookup = Mono
    .fromCallable(() -> legacyClient.fetchProduct("SKU-A"))
    .subscribeOn(Schedulers.boundedElastic());

Flux<String> transformed = Flux.just("A", "B")
    .publishOn(Schedulers.parallel())
    .map(String::toUpperCase);
~~~

Đây là code mẫu tích hợp; `legacyClient` là dependency của ứng dụng thực.

- `subscribeOn` ảnh hưởng việc subscription và upstream source work được lập lịch; không đơn giản là “chuyển mọi operator sau nó”.
- `publishOn` chuyển execution context của tín hiệu downstream từ điểm gọi nó; có thể có buffer/prefetch.
- `Schedulers.boundedElastic()` thích hợp để cô lập **blocking calls** khỏi event-loop trong Reactor; không biến bản thân blocking I/O thành non-blocking.
- `Schedulers.parallel()` phù hợp cho đoạn CPU-bound ngắn, không nên dùng để giữ một thao tác blocking dài.
- Đặt giới hạn `flatMap(..., concurrency)` hoặc bulkhead để bảo vệ downstream service và tài nguyên.

### 6.2. RxJava: subscribeOn và observeOn

~~~java
Single<Product> product = Single
    .fromCallable(() -> blockingCatalog.get("SKU-A"))
    .subscribeOn(Schedulers.io());

Flowable<String> processed = Flowable
    .just("A", "B", "C")
    .observeOn(Schedulers.computation())
    .map(String::toLowerCase);
~~~

Đoạn trên giả sử các biến `Product`/`blockingCatalog` được ứng dụng khai báo. `Schedulers.io()` trong RxJava dành cho I/O nhưng không thể thay một hạn mức kết nối; số request, thread, queue và phía sink vẫn phải được giới hạn theo ngân sách.

### 6.3. Không dùng block() trong event-loop/server handler

~~~java
// Anti-pattern nếu gọi trong reactive request handler:
String result = httpClientCallMono.block();
~~~

Một lời gọi `block()` có thể khóa thread đang phục vụ nhiều requests. Trong ứng dụng reactive, thường **trả Mono/Flux** cho framework để nó tiếp tục điều phối bất đồng bộ. `block()` chỉ hợp lý ở ranh giới **CLI/test/batch đồng bộ có kiểm soát**, với timeout và hiểu rõ thread đang dùng.

### 6.4. Scheduler không giải quyết backpressure hộ backend

Nếu API chỉ cho phép 20 requests đồng thời, nhưng `flatMap` tạo 10.000 tác vụ, việc có Scheduler không sửa chính sách tải. Cần giới hạn concurrency, connection pool, retry budget, timeout và queue; khi downstream overload phải **giảm yêu cầu hoặc chuyển sang xử lý lại bền vững**, không âm thầm drop payment.

## 7. Cold, hot, share và replay: Mỗi subscription thực sự làm gì?

Một quyết định quan trọng của reactive pipeline là nguồn có **phát lại công việc khi subscribe mới** hay không.

### 7.1. Cold source

Với `Flux.fromIterable(list)` hoặc `Mono.fromCallable(...)` chưa được chia sẻ, mỗi subscription thường bắt đầu quá trình từ đầu.

~~~java
Flux<Integer> source = Flux.defer(() -> {
    System.out.println("new subscription");
    return Flux.just(1, 2, 3);
});

source.subscribe(System.out::println);
source.subscribe(System.out::println);
// Hai subscriptions, mỗi lần nhận 1, 2, 3.
~~~

Nếu source chứa thao tác ghi payment hoặc một network request có side effect, subscribe hai lần có thể thực hiện lại. **Subscription không là idempotency key**.

### 7.2. Hot source

Nguồn nóng có thể phát dữ liệu bất kể một subscriber cụ thể đã tham gia từ lúc nào. Subscriber đến muộn có thể không nhận những tín hiệu trước đó, tùy nguồn và replay/buffer policy.

~~~text
Hot source: E01 -- E02 -- E03 -- E04 -- E05
                          ^
                    subscriber joins
Possible view:            E03 -- E04 -- E05
~~~

Không suy rằng `Flux` tự có khả năng đọc lại toàn bộ lịch sử. Broker có durable log/offset khác với một hot publisher chỉ lưu trạng thái trong RAM.

### 7.3. share, cache và replay

- `share()` trong Reactor có thể dùng chung một upstream subscription cho nhiều subscribers đồng thời; không phải durable replay.
- `cache()` có thể lưu/replay tín hiệu tùy cấu hình; phải xét **memory, TTL, terminal signals** và kích thước cache.
- `Sinks` trong Reactor có nhiều biến thể theo khả năng buffer/replay/multicast; cần chọn đúng overload policy.
- Các kiểu publish/refCount/replay trong RxJava cũng có semantics về kết nối và phát lại cho subscribers.

**Không dùng cache vô hạn làm lời hứa “không mất dữ liệu”.** Với dữ liệu nghiệp vụ, cần nguồn lưu bền vững, replay policy và idempotent sink.

### 7.4. Hai subscribe không tạo fan-out nguyên tử

~~~java
Flux<Payment> source = loadPayments();

source.subscribe(this::writeLedger);
source.subscribe(this::updateDashboard);
~~~

Đây là code minh họa giả sử `Payment` và hai callbacks tồn tại. Với cold source, hai subscriptions có thể tải/đọc lại input độc lập. Với shared source, hai sinks vẫn có thể thành công/thất bại khác nhau.

Cần fan-out contract, retry/outbox/transaction hoặc release manifest nếu báo cáo nhiều đầu ra phải nhất quán. Hai `subscribe` không tự cung cấp atomic multi-sink publication.

## 8. Backpressure, prefetch và chính sách quá tải

Backpressure điều tiết demand giữa các thành phần tuân thủ giao thức, nhưng phải hiểu **ranh giới nơi nó còn hiệu lực**.

### 8.1. Request(n) trong subscriber

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription sub) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("received=" + value);
        request(1);
    }
});
~~~

Đoạn code yêu cầu một phần tử, xử lý callback, rồi yêu cầu tiếp. Nhưng in log không phải durable business commit; `request(1)` điều tiết tín hiệu trong reactive chain, không ACK giao dịch ngoài.

### 8.2. Prefetch và buffering

Một số operators (như `publishOn` và flattening operators) dùng **prefetch** và buffer để tăng throughput:

- Downstream yêu cầu một phần tử không có nghĩa upstream chỉ đã fetch đúng một network message.
- Buffer có thể chứa events chưa được ghi sink bền vững.
- Hủy subscription không tự hoàn tác/ACK một message ở broker.
- Khi cấu hình concurrency cần ước lượng cả payload size, prefetch, memory và connection pool.

### 8.3. Overflow policy phải có hợp đồng nghiệp vụ

| Chính sách | Điều xảy ra | Dùng khi |
| --- | --- | --- |
| Cooperative demand | Producer theo khả năng của downstream | Nguồn/adapter thực sự truyền backpressure |
| Buffer hữu hạn | Giữ bursts trong giới hạn RAM | Có giới hạn/overflow decision |
| Drop | Bỏ một số signals | Chỉ data được phép mất, không phải payments chính |
| Latest | Giữ state mới nhất, có thể bỏ bản giữa | UI update không cần mọi lịch sử |
| Error | Phát failure khi quá tải | Có recovery/replay rõ |
| Durable queue/handoff | Ghi việc chưa xử lý vào nơi bền vững | Dữ liệu có nghĩa vụ xử lý lại |

Không dùng `onBackpressureDrop` để bỏ payment events rồi vẫn khẳng định tổng tiền chính xác. Nếu policy cho phép lost updates (ví dụ refresh UI), mô tả rõ best-effort coverage.

### 8.4. Giới hạn concurrency phải xét độ trễ

Một ước lượng thực dụng từ Little's Law:

\[
L \approx \lambda W,
\]

với L là số requests đang trong hệ, \(\lambda\) throughput và W độ trễ trung bình. Nếu downstream trung bình 200 ms/request và mục tiêu 100 requests/s, concurrency trung bình khoảng 20 trong điều kiện lý tưởng. Cần thêm headroom theo p95/p99 và giới hạn upstream/sink; đây không phải “cấu hình mặc định 20”.

Nếu upstream đẩy 10.000 events/s còn sink chỉ làm được 500/s, buffer hữu hạn rồi cũng đầy; phải điều tiết intake, dùng durable handoff hoặc thay sức chứa. Scheduler không tạo ra capacity vô hạn.

### 8.5. Cancel khác hoàn tất tác động bên ngoài

`cancel()` hoặc `dispose()` báo không cần nhận thêm tín hiệu, nhưng một network request đã gửi có thể vẫn đang xử lý và external side effect có thể đã commit. Không coi canceled `Mono` nghĩa payment chắc chắn chưa được ghi. Dùng idempotency key và reconciliation theo trạng thái authoritative.

## 9. Lỗi, timeout, retry và side effects

Trong reactive flow, `onError` là tín hiệu **kết thúc subscription**, không phải một input row thông thường. Cần chọn rõ lỗi nào retry, lỗi nào quarantined và lỗi nào làm fail cả scope.

### 9.1. Phân loại lỗi

| Tình huống | Loại | Hướng xử lý |
| --- | --- | --- |
| HTTP 503/timeout thoáng qua | Transient | Retry có giới hạn, backoff/jitter |
| DB connection reset | Transient | Retry với idempotency |
| Invalid payment schema | Data invalid | Reject/quarantine với eventId/reason |
| Cùng eventId, amount khác | Identity conflict | Fail hoặc source correction policy |
| Currency không thuộc report USD | Business routing | Route/filter có lý do |
| Worker mất quyền partition | Coordination | Rebalance/fence stale writer |
| Sink commit nhưng mất ACK | Unknown outcome | Reconcile hoặc idempotent retry |

### 9.2. onErrorResume là fallback có điều kiện

~~~java
Mono<Product> lookup = catalogClient.getProduct("SKU-A")
    .timeout(Duration.ofSeconds(2))
    .onErrorResume(TemporaryCatalogException.class,
        error -> fallbackCatalog.lookup("SKU-A"));
~~~

`Product`, `catalogClient` và exception là dependencies của hệ thực, không phải toàn bộ ứng dụng mẫu. Dùng cache stale có thể phù hợp nếu hợp đồng cho phép và ghi referenceVersion. Không viết `onErrorResume(error -> Mono.empty())` chung cho mọi lỗi rồi âm thầm mất payment data.

### 9.3. Retry cần budget và phân loại

~~~java
Mono<Product> lookup = catalogClient.getProduct("SKU-A")
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(error ->
                error instanceof TemporaryCatalogException)
    );
~~~

Trong Reactor, `Retry.backoff(2, ...)` cho tối đa **hai lần retry** sau lần subscribe ban đầu. Đừng retry data conflicts mà không thay source, vì sẽ lặp vô ích; retry network/DB phải có timeout, budget và overload protection.

### 9.4. Vị trí retry quyết định phạm vi phát lại

~~~text
source -> parse -> lookup -> sink -> retry (outer subscription)
~~~

Nếu retry ngoài toàn bộ chain, nó có thể **resubscribe từ source** và xử lý lại mọi phần tử trước lỗi. Nếu retry chỉ nằm trong từng `Mono` lookup, nó chủ yếu phát lại phép lookup đó. Cần xác định nội dung nào đã ghi bền vững và có idempotent effects trước khi bố trí retry.

### 9.5. Timeout không chứng minh server chưa commit

Một HTTP request có thể đã được server xử lý nhưng response bị mất. Gửi lại có nguy cơ nhân tác động. Với thanh toán, dùng operationId, idempotent API, authoritative status query và reconciliation; không thay thế bằng `retryWhen` đơn độc.

### 9.6. Quan sát terminal/cancel

`doOnError`, `doOnComplete` và `doFinally` hữu ích cho monitoring. `doFinally` nhận loại kết thúc như complete/error/cancel. Chỉ dùng hooks để quan sát hoặc cleanup không tạo business effect; mọi retry/subscription có thể kích hoạt hooks tương ứng.

Tránh metric labels có eventId, customer data hoặc raw payload cardinality cao. Chọn reasonCode/outcome/source làm nhãn có giới hạn.

## 10. Fixture: Cùng một lô có replay, lọc và phép gọi bất đồng bộ

Ta cần tính tổng các payment **PAID và LIVE**, theo (ngày, sản phẩm, USD). Snapshot đầu vào `S42` chứa **11 raw messages**, gồm **9 sự kiện logic** và **2 replay giống hệt**. Các bản replay có thể đến muộn hoặc xuất hiện ở những vị trí khác nhau. Ví dụ không có correction nghiệp vụ, vì vậy **cùng eventId nhưng payload khác là conflict**.

### 10.1. Dữ liệu đầu vào

| Raw row | eventId | Product | Status | Channel | Amount USD | Phân loại |
| ---: | --- | --- | --- | --- | ---: | --- |
| 1 | E01 | A | PAID | LIVE | 100.00 | Unique, accepted |
| 2 | E02 | A | PAID | LIVE | 40.00 | Unique, accepted |
| 3 | E03 | B | PAID | LIVE | 50.00 | Unique, accepted |
| 4 | E04 | B | PENDING | LIVE | 90.00 | Unique, filtered |
| 5 | E05 | B | PAID | LIVE | 30.00 | Unique, accepted |
| 6 | E06 | C | PAID | LIVE | 20.00 | Unique, accepted |
| 7 | E07 | A | PAID | TEST | 60.00 | Unique, filtered |
| 8 | E08 | B | PAID | LIVE | 15.00 | Unique, accepted |
| 9 | E09 | C | PAID | LIVE | 5.00 | Unique, accepted |
| 10 | E03 | B | PAID | LIVE | 50.00 | Replay E03 |
| 11 | E05 | B | PAID | LIVE | 30.00 | Replay E05 |

Raw count khác logical event count; không dùng `productId` để dedup payment vì nhiều payment cùng sản phẩm là hợp lệ.

### 10.2. Dự kiến kết quả

| Nhóm ngày, sản phẩm, USD | Accepted count | Sum USD |
| --- | ---: | ---: |
| 2026-11-28 / A | 2 | 140.00 |
| 2026-11-28 / B | 3 | 95.00 |
| 2026-11-28 / C | 2 | 25.00 |
| **Tổng** | **7** | **260.00** |

Bất biến:

\[
N_{\mathrm{raw}}=11,\quad N_{\mathrm{unique}}=9,\quad
N_{\mathrm{replay}}=2,\quad 11=9+2.
\]

\[
N_{\mathrm{accepted}}=7,\quad
N_{\mathrm{filtered}}=2,\quad 9=7+2.
\]

\[
T_A=100+40=140,\quad
T_B=50+30+15=95,\quad
T_C=20+5=25.
\]

\[
T_A+T_B+T_C=260.00\ \mathrm{USD}.
\]

Chỉ kết quả đúng **260,00 USD** mới được dùng làm báo cáo. Một lần tính lặp lại trên cùng snapshot không tạo 260 USD doanh thu mới.

### 10.3. Mục tiêu của pipeline Reactor

~~~mermaid
flowchart LR
    A["Flux from snapshot S42"] --> B["Validate + dedup by eventId"]
    B --> C["Filter PAID and LIVE"]
    C --> D["Async enrichment with max concurrency=3"]
    D --> E["Serialized aggregate"]
    E --> F["Immutable Mono<Report>"]
    F --> G["Validate then publish by revision"]
~~~

Trong ví dụ, `Mono.delay` mô phỏng hoàn thành bất đồng bộ; nó **không phải một HTTP client thực**. `flatMapSequential` chạy tối đa ba nhánh async đang hoạt động đồng thời và phát kết quả theo thứ tự nguồn đã chuẩn hóa; aggregation nhận serialized signals và chỉ dùng một state tạm.

**Tradeoff minh bạch:** Để phát hiện replay trên toàn snapshot, ví dụ dùng Map các eventIds nên giữ toàn bộ unique events trong RAM trước khi async transform. Đây là cách minh họa an toàn trên dữ liệu hữu hạn, **không phải thiết kế state tối ưu cho stream vô hạn**.

## 11. Java 17 + Reactor Core: Pipeline có async, giới hạn concurrency và đối soát

Lưu mã dưới đây thành `ReactorAsyncProcessingDemo.java`. Dự án cần dependency `io.projectreactor:reactor-core` do build/BOM quản lý phiên bản tương thích. Phương thức `analyze` trả `Mono<Report>`, không tự subscribe hoặc block; `main` chỉ gọi `block(timeout)` ở ranh giới CLI để trình diễn kết quả. Không dùng thư viện ngoài Reactor Core và JDK 17.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.LocalDate;
import java.util.*;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactorAsyncProcessingDemo {
    enum Status { PAID, PENDING }
    enum Channel { LIVE, TEST }

    record Payment(
        String eventId,
        String productId,
        Status status,
        Channel channel,
        BigDecimal amount
    ) {
        boolean accepted() {
            return status == Status.PAID
                && channel == Channel.LIVE;
        }
    }

    record GroupKey(
        LocalDate day, String productId, String currency
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            if (d != 0) return d;

            int p = productId.compareTo(other.productId);
            if (p != 0) return p;

            return currency.compareTo(other.currency);
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    record Report(
        long raw,
        long unique,
        long replay,
        long accepted,
        long filtered,
        SortedMap<GroupKey, Stats> groups,
        BigDecimal total
    ) {
        Report {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }
    }

    // Snapshot state được tạo mới theo subscription.
    static final class Snapshot {
        private long raw;
        private final Map<String, Payment> unique =
            new LinkedHashMap<>();

        void accept(Payment event) {
            Objects.requireNonNull(event);
            raw = Math.addExact(raw, 1L);

            Payment old = unique.putIfAbsent(
                event.eventId(), event
            );
            if (old != null && !old.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + event.eventId()
                );
            }
        }
    }

    // Chỉ nhận events đã unique và được chọn.
    static final class Aggregate {
        private long accepted;
        private final SortedMap<GroupKey, Stats> groups =
            new TreeMap<>();

        void accept(Payment event) {
            accepted = Math.addExact(accepted, 1L);

            GroupKey key = new GroupKey(
                LocalDate.parse("2026-11-28"),
                event.productId(),
                "USD"
            );
            groups.merge(
                key,
                new Stats(event.amount(), 1L),
                Stats::plus
            );
        }

        Report finish(long raw, long unique) {
            BigDecimal total = groups.values().stream()
                .map(Stats::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );

            return new Report(
                raw,
                unique,
                Math.subtractExact(raw, unique),
                accepted,
                Math.subtractExact(unique, accepted),
                groups,
                total
            );
        }
    }

    static Payment p(
            String id, String product,
            Status status, Channel channel,
            String amount) {
        BigDecimal money = new BigDecimal(amount)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (money.signum() <= 0) {
            throw new IllegalArgumentException(
                "Positive amount required"
            );
        }
        if (id == null || id.isBlank()
                || product == null || product.isBlank()) {
            throw new IllegalArgumentException(
                "Missing business key"
            );
        }

        return new Payment(
            id.trim().toUpperCase(Locale.ROOT),
            product.trim().toUpperCase(Locale.ROOT),
            Objects.requireNonNull(status),
            Objects.requireNonNull(channel),
            money
        );
    }

    static List<Payment> fixture() {
        return List.of(
            p("E01", "A", Status.PAID,
                Channel.LIVE, "100.00"),
            p("E02", "A", Status.PAID,
                Channel.LIVE, "40.00"),
            p("E03", "B", Status.PAID,
                Channel.LIVE, "50.00"),
            p("E04", "B", Status.PENDING,
                Channel.LIVE, "90.00"),
            p("E05", "B", Status.PAID,
                Channel.LIVE, "30.00"),
            p("E06", "C", Status.PAID,
                Channel.LIVE, "20.00"),
            p("E07", "A", Status.PAID,
                Channel.TEST, "60.00"),
            p("E08", "B", Status.PAID,
                Channel.LIVE, "15.00"),
            p("E09", "C", Status.PAID,
                Channel.LIVE, "5.00"),
            p("E03", "B", Status.PAID,
                Channel.LIVE, "50.00"),
            p("E05", "B", Status.PAID,
                Channel.LIVE, "30.00")
        );
    }

    static Mono<Report> analyze(List<Payment> source) {
        return Flux.fromIterable(source)
            // 1. Ghi nhận full input scope, phát hiện
            // replay và conflict trước khi aggregate.
            .collect(
                Snapshot::new,
                Snapshot::accept
            )

            // 2. Chuyển sang Flux các events unique.
            .flatMap(snapshot ->
                Flux.fromIterable(snapshot.unique.values())
                    .filter(Payment::accepted)

                    // 3. Mô phỏng async I/O không blocking.
                    // Tối đa 3 inner Monos đồng thời.
                    // Phát downstream theo encounter order.
                    .flatMapSequential(
                        event -> Mono
                            .delay(Duration.ofMillis(5))
                            .map(tick -> event),
                        3
                    )

                    // 4. Dòng được serialize qua
                    // một subscriber/aggregate state.
                    .collect(
                        Aggregate::new,
                        Aggregate::accept
                    )

                    // 5. Trả report bất biến.
                    .map(aggregate -> aggregate.finish(
                        snapshot.raw,
                        snapshot.unique.size()
                    ))
            );
    }

    static GroupKey g(String product) {
        return new GroupKey(
            LocalDate.parse("2026-11-28"),
            product,
            "USD"
        );
    }

    static void verify(Report r) {
        if (r.raw() != 11L
                || r.unique() != 9L
                || r.replay() != 2L
                || r.accepted() != 7L
                || r.filtered() != 2L
                || r.groups().size() != 3
                || !new Stats(
                    new BigDecimal("140.00"), 2L
                ).equals(r.groups().get(g("A")))
                || !new Stats(
                    new BigDecimal("95.00"), 3L
                ).equals(r.groups().get(g("B")))
                || !new Stats(
                    new BigDecimal("25.00"), 2L
                ).equals(r.groups().get(g("C")))
                || r.total().compareTo(
                    new BigDecimal("260.00")
                ) != 0) {
            throw new AssertionError(
                "Reactive report invariants failed"
            );
        }
    }

    public static void main(String[] args) {
        List<Payment> source = fixture();

        // Chỉ block ở CLI/test boundary;
        // trong reactive service trả Mono<Report>.
        Report result = Objects.requireNonNull(
            analyze(source).block(Duration.ofSeconds(10))
        );
        verify(result);

        // Một subscription khác trên cùng List bất biến
        // cho report tương đương, không có effect ở sink.
        Report rerun = Objects.requireNonNull(
            analyze(source).block(Duration.ofSeconds(10))
        );
        if (!result.equals(rerun)) {
            throw new AssertionError(
                "Rerun changed report"
            );
        }

        List<Payment> bad = new ArrayList<>(source);
        bad.add(
            p("E03", "B", Status.PAID,
                Channel.LIVE, "51.00")
        );

        boolean conflictRejected = false;
        try {
            analyze(bad).block(Duration.ofSeconds(10));
        } catch (IllegalStateException expected) {
            conflictRejected = true;
        }

        boolean immutable = false;
        try {
            result.groups().clear();
        } catch (UnsupportedOperationException expected) {
            immutable = true;
        }

        if (!conflictRejected || !immutable) {
            throw new AssertionError(
                "Missing conflict/immutability guard"
            );
        }

        System.out.println(
            "raw=" + result.raw()
            + " unique=" + result.unique()
            + " replay=" + result.replay()
        );
        System.out.println(
            "accepted=" + result.accepted()
            + " filtered=" + result.filtered()
        );
        result.groups().forEach((group, stats) ->
            System.out.println(
                group.day() + "/" + group.productId()
                + "/" + group.currency()
                + " sum=" + stats.sum()
                + " count=" + stats.count()
            )
        );
        System.out.println(
            "total=" + result.total()
        );
        System.out.println(
            "rerunEqualsBaseline="
            + result.equals(rerun)
        );
        System.out.println("maxConcurrency=3");
        System.out.println(
            "conflictRejected=" + conflictRejected
        );
        System.out.println("immutableReport=" + immutable);
    }
}
~~~

### 11.1. Kết quả dự kiến

~~~text
raw=11 unique=9 replay=2
accepted=7 filtered=2
2026-11-28/A/USD sum=140.00 count=2
2026-11-28/B/USD sum=95.00 count=3
2026-11-28/C/USD sum=25.00 count=2
total=260.00
rerunEqualsBaseline=true
maxConcurrency=3
conflictRejected=true
immutableReport=true
~~~

### 11.2. Giải thích luồng thực thi

1. `Flux.fromIterable(source)` tạo publisher từ một List bất biến, không phải một broker.
2. `collect(Snapshot::new, Snapshot::accept)` có **state mới theo subscription**, đếm mọi raw message, strict dedup theo eventId.
3. `flatMap` phía ngoài biến `Mono<Snapshot>` thành `Mono<Report>` thông qua một `Flux` và `collect`; không phải tự subscribe thủ công.
4. `filter(Payment::accepted)` chỉ giữ PAID/LIVE trên unique events.
5. `flatMapSequential(..., 3)` khởi động tối đa ba simulated async tasks đồng thời nhưng trả events theo encounter order.
6. `collect(Aggregate::new, Aggregate::accept)` tính sum/count khi downstream nhận serialized `onNext`.
7. `map(...finish...)` tạo immutable Report có per-group metrics và raw/unique/replay/filtered.
8. `block(timeout)` chỉ ở CLI; server reactive nên trả `Mono<Report>` cho framework.

### 11.3. Vì sao ví dụ không dùng distinct(eventId)?

~~~java
// Ngắn nhưng không kiểm tra conflict cùng eventId:
Flux<Payment> maybeWrong = Flux.fromIterable(source)
    .distinct(Payment::eventId);
~~~

`distinct` có thể giữ một bản đầu và bỏ những bản cùng khóa phía sau mà **không kiểm tra canonical payload**. Với payments, cùng E03 nhưng amount 50/51 là xung đột cần phát hiện. Bên cạnh đó, distinct theo eventId có thể giữ state tăng cùng số IDs nếu nguồn không hữu hạn; không dùng mặc định cho event streams vô hạn.

### 11.4. Mã không khẳng định đúng một lần ở external sink

Mỗi lần subscribe lại `analyze` trên cùng List đều trả 260.00, nhưng nếu downstream làm `UPDATE report_total = report_total + 260` mỗi lần subscribe, tổng sẽ bị nhân. Công bố report cần output key/revision và idempotent replace/transaction, **không append một snapshot như thanh toán mới**.

### 11.5. Rủi ro bộ nhớ và ngữ nghĩa latency

`collect(Snapshot::new, ...)` giữ mọi unique events trước khi chạy async processing, và `collect(Aggregate...)` chỉ hoàn tất khi chuỗi hữu hạn kết thúc. Với input streaming không giới hạn, `analyze` có thể không hoàn tất và Map unique tăng vô hạn. Production nên dùng keyed dedup state theo replay horizon, window/partition boundaries, streaming sinks và checkpoints thay vì giữ toàn bộ lịch sử trên heap.

## 12. RxJava 3: Thiết kế tương đương và những điểm cần chọn rõ

Nếu dự án đang dùng RxJava, không cần chuyển toàn bộ sang Reactor chỉ vì cùng một vấn đề xử lý bất đồng bộ. Quan trọng là chọn **kiểu stream đúng demand** và kết hợp operators với contract nhất quán.

### 12.1. Flowable với công việc async trả Single

Ví dụ tự chứa sau chỉ dùng RxJava 3 và JDK. Nó mô phỏng một lần lookup bất đồng bộ bằng timer, giữ thứ tự nhờ `concatMapSingle`, không gọi API blocking:

~~~java
import java.util.concurrent.TimeUnit;
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.core.Single;
import io.reactivex.rxjava3.subscribers.TestSubscriber;

public class RxJavaFlowableDemo {
    public static void main(String[] args) {
        Flowable<Integer> result = Flowable.range(1, 5)
            .concatMapSingle(value ->
                Single.timer(5, TimeUnit.MILLISECONDS)
                    .map(tick -> value * 2)
            );

        TestSubscriber<Integer> test = result.test();
        test.awaitDone(3, TimeUnit.SECONDS)
            .assertNoErrors()
            .assertComplete()
            .assertValues(2, 4, 6, 8, 10);

        System.out.println("rxjavaFlowable=PASS");
    }
}
~~~

`TestSubscriber` là công cụ test trong RxJava để quan sát kết quả; đây không phải persistence sink. Với RxJava project thực tế cần dependency `io.reactivex.rxjava3:rxjava`. Ví dụ in ra `rxjavaFlowable=PASS` khi tất cả assertions thành công.

### 12.2. Nếu cần concurrency

- `concatMapSingle` xử lý theo chuỗi và giữ thứ tự, phù hợp khi mỗi tác vụ phụ thuộc kết quả trước.
- `flatMapSingle` có thể thực thi nhiều inner Singles, kết quả theo completion order; cần giới hạn concurrent work bằng overload/chính sách thích hợp.
- `Flowable` có Reactive Streams demand, nhưng inner calls đã tạo ra vẫn cần xét I/O capacity, buffer và cancellation.
- `Observable` không hỗ trợ Reactive Streams backpressure; chuyển sang `Flowable` cần chọn chiến lược buffer/drop/error nếu nguồn đẩy nhanh.

Không suy rằng `flatMapSingle` mặc định giữ input order, hoặc cứ dùng Flowable thì toàn bộ external API tự chậm lại theo demand.

### 12.3. subscribeOn và observeOn

~~~java
Flowable<String> pipeline = Flowable
    .just("A", "B", "C")
    .subscribeOn(Schedulers.io())
    .observeOn(Schedulers.computation())
    .map(String::toLowerCase);
~~~

Đoạn minh họa cần import `io.reactivex.rxjava3.schedulers.Schedulers`. `subscribeOn` lập lịch phần upstream subscription, `observeOn` chuyển execution context của downstream signals. Threading và order cần được kiểm chứng theo cả operators xung quanh, không đồng nhất với Java `CompletableFuture` hoặc ExecutorService.

### 12.4. Interoperability không đồng nghĩa tương thích mọi semantics

Reactor `Flux` và RxJava `Flowable` có thể tương tác qua `org.reactivestreams.Publisher` trong trường hợp phù hợp, nhưng chuyển đổi kiểu vẫn cần xét error/cancellation/demand. `Observable` không phải Publisher có backpressure theo chuẩn; chuyển đổi qua bridge có thể yêu cầu explicit overflow policy.

Không xây một chuỗi chuyển thư viện qua lại chỉ để gọi một operator khác tên nếu không có lý do kỹ thuật. Khi kết nối, chọn một ranh giới rõ, test latency, error propagation, cancel, retry và bất biến dữ liệu.

### 12.5. Chọn Reactor hay RxJava?

| Tiêu chí | Reactor | RxJava 3 |
| --- | --- | --- |
| Codebase hiện tại | Phù hợp nếu đang dùng Reactor-centric APIs | Phù hợp nếu đang dùng RxJava APIs |
| 0..N có backpressure | Flux | Flowable |
| 0..1 / exactly 1 | Mono 0..1 | Maybe 0..1, Single exactly 1 |
| Non-backpressured 0..N | Không phải type chuyên biệt chính | Observable |
| I/O blocking legacy | Mono.fromCallable + boundedElastic | Single.fromCallable + I/O scheduler có giới hạn |
| Debug/testing | Reactor Test/StepVerifier | TestSubscriber/TestObserver |
| Sản phẩm hệ sinh thái | Thường xuất hiện trong Reactor-based frameworks | Thường dùng trong các ứng dụng dựa trên RxJava |
| Lựa chọn cốt lõi | Data contract, thread model, vận hành | Data contract, thread model, vận hành |

**Không có thư viện nào tự tạo event-time semantics, durable broker offsets hay exactly-once external effect**. Chọn theo dự án và đặc tính workload thay vì một khẳng định chung rằng cái này luôn “nhanh hơn”.

## 13. Batch: Bất đồng bộ để che I/O, không để bỏ qua completeness

Trong batch, dữ liệu thường có **tập nguồn hữu hạn**: một file snapshot, một range offsets hoặc một tập records chốt theo cutoff. Reactive operators có thể giúp gọi lookup dịch vụ đồng thời cho nhiều records mà không giữ mỗi worker thread chờ I/O.

~~~mermaid
flowchart TD
    A["Immutable input snapshot S42"] --> B["Decode and normalize"]
    B --> C["Dedup business EventKey"]
    C --> D["Async lookup with bounded concurrency"]
    D --> E["Map/Filter/Join/Aggregate"]
    E --> F["Quality gate on full snapshot"]
    F --> G{"All required outputs valid?"}
    G -- "Yes" --> H["Publish versioned report"]
    G -- "No" --> I["Keep previous active result"]
~~~

### 13.1. Các ranh giới cần kiểm soát

1. Pin inputSnapshotId, schema, ruleVersion, referenceVersion và source cutoff.
2. Validate record identity, currency/units và eventTime trước khi chọn group.
3. Giới hạn `flatMap` concurrency theo downstream service thay vì số records đầu vào.
4. Đối soát bản ghi được fetch, parse, filtered, unique, accepted, quarantined và retried.
5. Không commit chunk chỉ vì `Mono` lookup đã emit; sink/write side effects và tiến độ cần durable decision.
6. Khi có một record không hợp lệ, chọn strict fail hoặc side output theo hợp đồng; không chỉ dùng `onErrorContinue` như giải pháp chung vì semantics và phạm vi hỗ trợ theo operator phức tạp.
7. Chỉ publish FULL report sau khi các required chunks và side decisions hoàn tất, có checksum/manifest.

### 13.2. Thời gian hoàn thành không phải thứ tự nguồn

Có thể E03 tra catalog nhanh hơn E02. Nếu output cần thứ tự theo source offset, dùng `flatMapSequential` hoặc một lần sắp với comparator đầy đủ sau khi collect. Nếu chỉ tính sum/count độc lập, giữ order có thể không cần; nhưng thay đổi thứ tự không được ảnh hưởng dedup, source progress hoặc business version selection.

### 13.3. Nếu lookup bị lỗi giữa batch

Giả sử 100 chunks, chunk 30 lỗi HTTP timeout. Không đánh dấu batch COMPLETED chỉ vì chunks 31..100 đã xong. Có thể retry chunk 30, hoặc đưa vào durable quarantine nếu policy cho phép partial, nhưng phải ghi **coverage/quality label** của output và không công bố như FULL khi contract đòi đủ dữ liệu.

### 13.4. Không dùng collectList cho stream vô hạn

`collectList()` phù hợp để tạo kết quả cuối của một batch **hữu hạn**. Nếu publisher không kết thúc, Mono<List<T>> có thể không emit kết quả, trong khi bộ nhớ tăng theo số phần tử. Với batch lớn nên dùng keyed aggregate, windowed batch, bounded chunks, spill hoặc state store.

### 13.5. Retry và source snapshots

Nếu retry ngoài cùng khiến source bị resubscribe, nguồn file có thể đã đổi. Pin snapshot checksum hoặc source range; nếu snapshot khác, phải tạo một run/revision mới thay vì tiếp tục với cursor cũ mà không kiểm chứng.

## 14. Streaming: Window, late data, dedup xuyên thời gian và publication

Một nguồn liên tục từ broker hoặc CDC không có lúc kết thúc tự nhiên. Reactor/RxJava có thể biến đổi từng tín hiệu, nhưng muốn kết quả theo event time thì cần kiến trúc state/window rõ.

### 14.1. Event-time window không giống bufferTimeout

Một operator gom phần tử theo **processing time/đếm** thường dựa trên thời điểm hệ xử lý; nó không tự hiểu eventTime từ payload:

~~~java
Flux<List<Payment>> chunks = source
    .bufferTimeout(100, Duration.ofSeconds(1));
~~~

Nếu source là `Flux<Payment>` và record `Payment` ở đây chỉ là tên model minh họa của ứng dụng, pipeline sẽ gom nhiều nhất 100 phần tử hoặc theo khoảng thời gian của operator, **không phải tự động chia sự kiện theo cửa sổ eventTime [09:00,09:05)**.

Nếu một event có eventTime 09:03 tới lúc processingTime 09:07, nó cần policy late event và watermark, không được mặc nhiên gộp theo giây hiện tại.

### 14.2. Tách các loại thời gian

| Loại thời gian | Nguồn | Dùng cho |
| --- | --- | --- |
| Event time | Timestamp trong sự kiện theo business contract | Window/join/as-of logic |
| Processing time | Đồng hồ khi hệ xử lý event | Timer, latency, timeout |
| Ingestion time | Thời điểm event được ghi nhận vào transport | Diagnostics, ordering approximation |
| Source offset/sequence | Vị trí hoặc phiên bản do nguồn cấp | Replay/checkpoint, đôi khi source ordering |

Một eventTime cũ ở offset mới vẫn hợp lệ theo nhiều workflows. `flatMapSequential` chỉ giữ **encounter order**, không tự biến offset order thành event-time order.

### 14.3. Dedup xuyên micro-batches

~~~text
Micro-batch 1: E01, E02, E03 -> accepted
Micro-batch 2: E03 replay, E04 -> accepted/pending
~~~

Nếu mỗi batch chỉ dùng một `distinct(Event::id)` rồi tính tổng, E03 xuất hiện **một lần ở mỗi batch** và vẫn bị double count khi cộng các reports. Cần dedup state xuyên batches, source identity ổn định hoặc sink áp effect idempotently.

### 14.4. Kết quả cửa sổ có thể thay đổi

Một window có thể xuất provisional sum 100.00 rồi sau khi late event được chấp nhận thành 120.00. Đầu ra cần:

- Window key: start/end, timezone, group key và currency.
- Rule/algorithmVersion, input/reference snapshot hoặc cutoff.
- Revision, changelog/upsert/retraction/replace semantics.
- Allowed lateness, finality/correction policy.
- Idempotent output write theo (windowKey,revision/operationId).

Không append cả 100.00 lẫn 120.00 rồi tổng 220.00 như hai khoản thanh toán. Reactor/RxJava chỉ giúp nối biến đổi/async state access; correctness do hợp đồng output quyết định.

### 14.5. Hot sources và người tiêu thụ chậm

Nếu broker hoặc hot source vượt tốc độ sink, cần backpressure qua adapter nếu hỗ trợ, durable queue/handoff, bounded buffering và phản hồi overload. Nếu nhánh alert/drop được phép mất dữ liệu còn nhánh ledger không được, hãy **tách rõ hai hợp đồng**, không dùng cùng một `onBackpressureDrop` ở upstream làm mất payment fact cho cả hai.

## 15. Xử lý phân tán: Một Publisher không tạo global ordering hay state bền vững

Trong hệ nhiều workers, dữ liệu có thể được phân theo topic partition, tenantId, productId hoặc eventId. Reactive operators chạy trên mỗi worker, nhưng vẫn cần điều phối ownership.

~~~mermaid
flowchart TD
    SRC["Source partitions P0/P1/P2"] --> W0["Worker 0: Flux + local state"]
    SRC --> W1["Worker 1: Flux + local state"]
    SRC --> W2["Worker 2: Flux + local state"]
    W0 --> ST["Durable keyed state and checkpoints"]
    W1 --> ST
    W2 --> ST
    ST --> SH["Shuffle / join / reduce by business key"]
    SH --> PUB["Validate -> atomic publication"]
~~~

### 15.1. Không có offset toàn cục từ subscribe order

Các offsets chỉ có thứ tự trong partition của chúng. Subscription của worker P0 có thể emit offset 110 trước worker P1 emit offset 108; hai offsets không có một thứ tự business toàn cục nếu thuộc partitions khác nhau.

Dùng `flatMapSequential` trong một worker không đủ tạo total ordering giữa các nodes. Nếu báo cáo cần order toàn cục, cần sequencer, comparator sau khi chốt snapshot hoặc thiết kế key/window theo semantics đủ chặt.

### 15.2. Fencing chống worker cũ

Khi worker A mất lease nhưng vẫn đang xử lý request, worker B có thể nhận quyền xử lý partition và publish output mới. A có thể gửi late write sau B. Dùng epoch/fencing token và conditional sink write, không dựa vào việc A đã `dispose()` subscription.

### 15.3. Task attempt khác logical contribution

Một task xử lý shard có thể chạy lại do timeout. Hai attempts cùng tạo partial report 100.00 không phải 200.00 business data. Cần stable logical taskKey, run/revision, checksum và coordinator chỉ chấp nhận một output hợp lệ cho mỗi logical task; nếu các shards vẫn chồng eventId, phải global dedup trước sum.

### 15.4. Backpressure tại mỗi ranh giới

Ranh giới web client, database driver, network shuffle, file sink và broker adapter có tài nguyên khác nhau. Backpressure có thể dừng ở một adapter; nếu downstream service không hỗ trợ demand, cần bulkhead/circuit breaker, bounded queue hoặc durable handoff.

Không có một `Flux` duy nhất “truyền ngược” yêu cầu tới mọi API ngoài hệ một cách thần kỳ. Kiểm tra thực tế từng adapter có dùng demand, buffering hay drop.

### 15.5. Streaming state và event-time processing phân tán

Nếu một window phân tán cần join hai streams và allowed lateness, cần state theo key, watermark coordination, checkpoint/restore, recovery và output revision. Reactor/RxJava không cung cấp trọn một distributed streaming engine chỉ từ `groupBy`; nhóm theo key trong một `Flux` không thay thế state bền vững, time windows và hot-key handling của hệ phân tán.

## 16. Ranh giới lỗi và phục hồi: Đừng nhầm onComplete với đã ghi bền vững

Reactive chain có thể phát `onComplete` trong khi một số trách nhiệm bên ngoài chưa được xác nhận, nếu code thiết kế sai. Phân biệt:

1. **Đã fetch:** Nguồn đã đưa message tới ứng dụng.
2. **Đã validate:** Schema, business identity và dữ liệu hợp lệ hoặc có quyết định loại.
3. **Đã transform:** Kết quả được tính trong RAM.
4. **Đã ghi sink:** External system xác nhận một effect hoặc output revision.
5. **Đã checkpoint/ACK:** Tiến độ nguồn và state tương ứng được công bố an toàn.
6. **Đã publish report:** Consumer có thể đọc một revision đầy đủ.

Chỉ một `Flux.subscribe` thành công **không đại diện** sáu trạng thái này.

### 16.1. Ma trận failure points

| Thời điểm lỗi | Trạng thái có thể còn | Phục hồi phù hợp |
| --- | --- | --- |
| Trước subscription | Không có business work | Subscribe theo run plan |
| Đang parse event | Một record invalid | Quarantine/fail có reason và source ID |
| Sau async lookup, trước sink | Output chỉ trong RAM | Rerun từ safe source position |
| Sink commit, response/ACK mất | Outcome không chắc chắn | Query/reconcile hoặc idempotent retry |
| Sau sink, trước source checkpoint | Message có thể redeliver | Stable eventId/operationId ngăn double effect |
| Sau source ACK, state chưa durable | Nguy cơ mất event | Thiết kế atomic/handoff/checkpoint phù hợp |
| Downstream quá tải | Buffer/queue tăng | Bounded concurrency/backpressure/durable handoff |
| Worker mất lease | Worker cũ vẫn có inflight work | Fencing ở sink và source coordinator |
| Timeout trên payment API | Server có thể đã commit | Không “retry là chắc chắn an toàn” |
| Window đã final, late event tới | Cần correction hoặc late policy | Revision/tombstone/retraction, lineage |
| Report đã publish, cache chậm | Consumer có thể stale | Monitor convergence, pin revision per query |

### 16.2. Safe next offset theo partition

~~~text
P0:
  offset 100 -> COMMITTED, durable
  offset 101 -> COMMITTED, durable
  offset 102 -> RETRY_DEFERRED, not durable
  offset 103 -> COMMITTED, durable

safeNextOffset(P0) = 102
~~~

Dù một `flatMap` hoàn thành offset 103 trước offset 102, cursor không được nhảy qua 102 khi chưa có quyết định hoặc durable handoff. Concurrency có thể khiến kết quả hoàn thành sai thứ tự; cần **contiguous frontier** cho từng partition.

Nếu offset 102 đã được chuyển trách nhiệm sang durable retry queue theo transaction/handoff thích hợp, source có thể tiến theo contract, nhưng không được gọi business effect ở 102 là thành công nếu chưa có bằng chứng.

### 16.3. Retry ngoài chain có thể replay cả nguồn

Ví dụ:

~~~java
source
    .flatMap(event -> writeSink(event))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(200)));
~~~

`source` và `writeSink` ở đây là các thành phần ứng dụng minh họa. Khi sink lỗi, retry operator phía ngoài có thể resubscribe toàn chuỗi, nên những events đã commit trước lỗi có thể được gửi lại. Nếu `writeSink` ghi dạng `total = total + event.amount` mà không kiểm tra eventId, tổng sẽ bị nhân.

Thiết kế tốt hơn cho dữ liệu tài chính thường dùng:

- Event identity và source sequence ổn định.
- Inbox/dedup state hoặc unique constraint tại sink.
- Transactional outbox/conditional update tùy hệ.
- Bounded retries chỉ cho transient errors.
- Dead-letter/quarantine với reason và manual correction policy cho data conflicts.
- Monitoring unknown outcomes và reconciliation.

### 16.4. Cẩn thận với onErrorContinue

`onErrorContinue` trong Reactor có phạm vi hỗ trợ phụ thuộc operators; nó không phải một cơ chế quarantine tổng quát, dễ tạo hành vi không ngờ và mất dữ liệu nếu dùng để che mọi exception.

Nếu muốn mỗi event lỗi không làm hỏng toàn bộ pipeline, nên biến một bước thành một `Publisher<ResultOrError>` hoặc dùng `onErrorResume` **ngay ở inner publisher tương ứng**, ghi rõ event identity và bảo đảm side output được lưu bền vững trước khi ACK nguồn.

Ví dụ về mặt ý tưởng:

~~~java
Flux<Decision> decisions = events.flatMap(event ->
    process(event)
        .map(value -> Decision.accepted(event.id(), value))
        .onErrorResume(
            DataValidationException.class,
            error -> Mono.just(
                Decision.invalid(event.id(), error.code())
            )
        )
);
~~~

Các kiểu `Decision`, `DataValidationException` và hàm `process` là model/logic của ứng dụng. **Lưu thành công một Decision trong RAM không đủ** để coi source progress đã commit.

### 16.5. Không tạo business side effects trong doOnNext

~~~java
// Anti-pattern khi có replay/retry:
pipeline.doOnNext(event -> paymentGateway.charge(event));
~~~

`doOnNext` phù hợp cho quan sát ở một số trường hợp, nhưng không tự có exactly-once commit; callback có thể được gọi lại khi resubscribe/retry. Business side effect phải có một integration boundary với operationId, timeout, idempotency và reconciliation.

## 17. Quan sát, capacity planning và vận hành reactive pipeline

Khi reactive pipeline gặp nghẽn, một chỉ số CPU thấp không chứng minh hệ đang ổn: có thể nhiều requests đang chờ network, retry lặp lại hoặc queue giữ dữ liệu trong RAM.

### 17.1. Metrics đề xuất

| Metric | Ý nghĩa | Gợi ý sử dụng |
| --- | --- | --- |
| source_messages_received_total | Số deliveries nhận được | Khác unique events |
| unique_events_total | Logical eventIds đã dedup | Theo scope/replay horizon |
| duplicate_replay_total | Messages trùng cùng payload | Theo nguồn và period |
| conflicting_event_id_total | Cùng ID, canonical payload khác | Alert data integrity |
| events_accepted_total | Events thỏa business filter | So với sink effects |
| events_filtered_total{reason} | PENDING/TEST/unsupported | Có reason hữu hạn |
| inflight_async_requests | Số requests đang chạy | So với concurrency budget |
| downstream_request_latency | Độ trễ client/API | p50/p95/p99, timeout |
| subscriber_cancel_total | Số cancellation | Không tự coi là thất bại nghiệp vụ |
| reactive_terminal_error_total{type} | Error signals theo loại | Phân biệt transient/data |
| retry_attempts_total | Số retries | Không bằng events mới |
| retry_exhausted_total | Hết retry budget | Có xử lý tiếp |
| backpressure_buffer_items/bytes | Sức chứa đang sử dụng | Phát hiện memory pressure |
| overflow_drop_total | Messages bị drop nếu policy cho phép | Cảnh báo tài chính nếu khác 0 |
| event_loop_blocking_duration | Blocking ở thread nhạy cảm | Tìm legacy I/O sai Scheduler |
| scheduler_queue_depth | Hàng đợi công việc | Theo giới hạn của Scheduler |
| broker_partition_lag | Tiến độ nguồn so với latest | Per partition, không chỉ tổng |
| source_safe_next_offset | Cursor an toàn của partition | Không dùng last fetched |
| checkpoint_success/failure | Trạng thái durable state | Phân biệt với collect completion |
| output_revision_active | Revision đang được phục vụ | Audit/rollback |
| consumer_convergence_lag | Độ trễ downstream thấy revision mới | Khi đo được |

Không gắn userId/eventId/paymentId làm metric labels nếu cardinality lớn hoặc chứa dữ liệu nhạy cảm. Có thể lưu correlationId trong trace/log có kiểm soát và masking.

### 17.2. Trace context không là business identity

Reactor có `Context` để truyền metadata theo subscription mà không cần dùng `ThreadLocal` như trong code blocking truyền thống. Một traceId giúp liên kết logs, nhưng:

- TraceId có thể đổi khi retry hoặc request đi qua hệ khác.
- TraceId không phải logical payment eventId, cũng không phải idempotency key.
- Propagation qua các thư viện/bridge cần instrumentation phù hợp.
- Không lưu secrets/PII không cần thiết trong context hoặc logs.

Một ví dụ đơn giản:

~~~java
Mono<String> trace = Mono.deferContextual(ctx ->
    Mono.just(ctx.getOrDefault("traceId", "missing"))
).contextWrite(context ->
    context.put("traceId", "trace-demo-42"));
~~~

Đây là context trong một subscription; không chứng minh broker hay database tự giữ trace metadata.

### 17.3. Alert theo nguyên nhân thay vì chỉ “onError tăng”

Một pipeline có thể lỗi do:

- Upstream source unavailable.
- Downstream overload, nhiều timeouts.
- Data conflict cùng eventId.
- Memory pressure do buffer quá lớn.
- Retry storm sau một outage.
- Lease/fencing conflict do rebalance.
- Late event vượt SLA, cần correction.

Các tình huống cần runbook khác nhau. Retry data conflict không giúp; drop payment để giải phóng buffer cũng không được nếu contract yêu cầu không mất dữ liệu.

### 17.4. Khi nào phải giảm concurrency?

Các tín hiệu: p95 latency tăng mạnh, retry rate tăng, queue/scheduler backlog, connection pool exhausted, GC spike hoặc sink rate limit. Giảm `flatMap` concurrency, dùng bulkhead/circuit breaker và bảo đảm source có thể chậm lại hoặc dữ liệu được ghi vào durable queue.

### 17.5. Benchmark công bằng

So sánh synchronous, `CompletableFuture`, Reactor/RxJava bằng cùng fixture, cùng concurrency budget, cùng simulated I/O distribution, cùng output correctness. Ghi:

1. Throughput ổn định.
2. p50/p95/p99 end-to-end latency.
3. CPU, heap/GC và số threads.
4. Buffer occupancy và số messages dropped.
5. Recovery time khi downstream lỗi.
6. Tính nhất quán khi retry, cancel và resubscribe.

**Đừng chọn phiên bản “nhanh nhất” nếu nó bỏ qua error decisions hoặc tính thiếu payment**.

## 18. Kiểm thử reactive flow: Giá trị, timing, thứ tự và lỗi

Một pipeline trả đúng 260.00 USD trên lần chạy đầu vẫn có thể sai khi source được resubscribe, inner tasks trả kết quả sai thứ tự, producer quá tải hoặc client hủy giữa chừng. Cần kiểm tra cả **business data** và **Reactive Streams signals**.

### 18.1. Reactor StepVerifier

`reactor-test` cung cấp `StepVerifier` để kiểm tra các tín hiệu. Với chương trình `ReactorAsyncProcessingDemo` ở phần 11, một test cùng package có thể viết:

~~~java
import reactor.test.StepVerifier;

StepVerifier
    .create(
        ReactorAsyncProcessingDemo.analyze(
            ReactorAsyncProcessingDemo.fixture()
        )
    )
    .assertNext(ReactorAsyncProcessingDemo::verify)
    .verifyComplete();
~~~

Bộ test phải khai báo dependency `reactor-test` tương thích Reactor Core. `verifyComplete()` xác nhận luồng có một Report đạt assertions và hoàn tất, không phát error. Logging bằng `subscribe(System.out::println)` không thể thay thế một assertion có verdict rõ.

### 18.2. Kiểm thử timer bằng virtual time

Không để test timeout/retry/backoff ngủ vài phút chỉ để mô phỏng đồng hồ:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofHours(1))
    )
    .expectSubscription()
    .thenAwait(Duration.ofHours(1))
    .expectNext(0L)
    .verifyComplete();
~~~

Publisher được tạo bên trong Supplier để operator dùng virtual Scheduler phù hợp. Virtual time kiểm tra **timer semantics**, không tự mô phỏng network, database commit, lease hay durability.

### 18.3. Bất biến bộ dữ liệu mẫu

Với source 11 messages:

\[
N_{\mathrm{raw}}=11,\quad N_{\mathrm{unique}}=9,\quad
N_{\mathrm{replay}}=2,\quad 11=9+2.
\]

\[
N_{\mathrm{accepted}}=7,\quad N_{\mathrm{filtered}}=2,\quad
9=7+2.
\]

\[
N_A+N_B+N_C=2+3+2=7,
\]

\[
T_A+T_B+T_C=140.00+95.00+25.00
=260.00\ \mathrm{USD}.
\]

Không chỉ so grand total: nếu nhóm A tăng sai 10 và B giảm sai 10, tổng có thể vẫn là 260. Phải so **group keys, count, sum, currency và từng logical event ID**.

### 18.4. Ma trận kiểm thử

| Test case | Input/tình huống | Kết quả đúng |
| --- | --- | --- |
| Empty source | `Flux.empty()` | Zero Report theo contract |
| Một event | E01 | Một unique, accepted=1 |
| Hai payments cùng product | E01/E02 | Cả hai contributions được cộng |
| Exact replay | E03 được giao hai lần | Một unique, một replay |
| Conflict eventId | E03 50.00/51.00 | Reject, không first-wins |
| Cùng ID khác status | E03 PAID/PENDING | Conflict/version policy |
| PENDING | E04 | Filter theo status, không poison |
| TEST channel | E07 | Filter, không cộng vào LIVE report |
| Amount 10.005 | Scale 2 UNNECESSARY | Invalid, không làm tròn ngầm |
| Canonical eventId khác case | e03/E03 | Dedup theo contract |
| Cold source hai subscriptions | Cùng Publisher | Có thể thực thi upstream hai lần |
| Hot source subscriber muộn | E01 đã được phát | Replay policy rõ |
| Cache không giới hạn | Source rất dài | Memory pressure được phát hiện |
| flatMap | Ba async tasks độ trễ khác | Completion order có thể đảo |
| flatMapSequential | Ba async tasks | Output theo source order |
| concatMap | Ba async tasks | Inner subscriptions theo trình tự |
| Concurrency limit=3 | Nhiều events | Giới hạn inner tasks |
| Reactor publishOn | Đổi execution context | Không block event-loop |
| RxJava observeOn | Đổi downstream Scheduler | Signal order phù hợp contract |
| Flowable demand | Subscriber request(1) | Không vượt demand chuẩn |
| Observable fast producer | Không backpressure | Overflow/queue policy rõ |
| Buffer overflow | Sink chậm | Không silently drop payment |
| cancel | Đang có inflight I/O | Cleanup và idempotency |
| Timeout sau sink commit | Response mất | Không charge/gửi lại effect thứ hai |
| Retry outer chain | Resubscribe source | Sink idempotent |
| Retry data conflict | Same ID khác payload | Không retry vô ích |
| Broad onErrorResume | Swallow errors | Test phát hiện mất dữ liệu |
| onErrorContinue | Invalid event | Không coi là quarantine mặc định |
| Micro-batch replay | E03 lặp ở batch sau | Dedup xuyên batch |
| bufferTimeout | Theo processing time | Không gọi event-time window |
| Late event | EventTime cũ ở offset mới | Correction/side output |
| Two partitions | P0/P1 offsets khác scope | Không tạo global cursor giả |
| Offset 102 chưa durable | P0/103 đã xong | Safe frontier vẫn 102 |
| Stale worker | Lease hết hạn vẫn ghi | Fencing sink |
| Retry same logical task | Hai attempts một partial | Một logical effect |
| Publish report lần hai | Cùng scope/revision | Không append 260 USD |
| Publisher error | Unhandled exception | Terminal onError |
| Publisher completion | Hết finite source | Terminal onComplete |

### 18.5. Randomized và fault-injection tests

Tạo nhiều snapshots với seed ổn định, cố tình thêm replay, data conflict, latency khác nhau, hủy subscription, retry/timeout và thay concurrency 1→2→3→8. So baseline report theo **business identity**, không theo completion order của threads.

Thực hiện lỗi ở các ranh giới:

1. Sau fetch, trước validate.
2. Sau validate, trước async request.
3. Sau async response, trước sink.
4. Sau sink commit, trước source ACK.
5. Khi retry một Mono inner khác với retry toàn chain.
6. Khi consumer rebalance trong lúc có inflight events.
7. Khi buffer đầy và upstream chưa chậm lại.
8. Khi event-time window đã final nhưng event trễ đến.
9. Khi one shard còn pending và các shards sau đã hoàn tất.
10. Khi output revision đã commit nhưng notification/cache chưa hội tụ.

**PASS** đòi đúng dữ liệu theo cùng input snapshot/ruleVersion, không có duplicate business effects, có progress an toàn và đúng policy quá tải. Một test chỉ chứng minh các `onNext` đúng vẫn chưa đủ cho recovery end-to-end.

## 19. Bài thực hành: Từ Flux cơ bản tới pipeline phục hồi được

### Bài 1 — Reactive source và lazy execution

Tạo `Flux.just(1,2,3,4,5)` rồi dùng `filter`/`map` chọn số chẵn và nhân đôi. Thêm logging trong `Flux.defer` để thấy thời điểm subscription.

**Đạt khi:** Kết quả [4,8]; hiểu phần lớn công việc của cold publisher bắt đầu khi subscribe, không phải khi khai báo biến.

### Bài 2 — Mono, Flux và các kiểu RxJava

Thiết kế API trả một product lookup, một tập order lines và một tác vụ không cần result. So sánh `Mono`/`Flux` với `Single`/`Maybe`/`Flowable`/`Completable`.

**Đạt khi:** Phân biệt 0..1, đúng 1, 0..N, complete-only và khi nào cần backpressure.

### Bài 3 — Giữ thứ tự trong async map

Tạo E01/E02/E03 với độ trễ lần lượt 80/10/30 ms. So kết quả của `flatMap`, `flatMapSequential` và `concatMap`.

**Đạt khi:** Biết operator nào có thể đảo completion order, cái nào trả theo encounter order và tradeoff latency/buffering.

### Bài 4 — Adapter cho blocking I/O

Một legacy lookup dùng `Thread.sleep(100)`. Bọc bằng `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`, giới hạn concurrency rồi so với gọi thẳng trên event-loop.

**Đạt khi:** Không blocking event-loop và không tạo hàng nghìn concurrent requests không giới hạn.

### Bài 5 — Chạy Java 17 Reactor fixture

Chạy `ReactorAsyncProcessingDemo` trên 11 thông điệp. Kiểm chứng raw=11, unique=9, replay=2, accepted=7, filtered=2.

**Đạt khi:** Tổng A=140, B=95, C=25, grandTotal=260.00 USD và report không sửa được sau khi hoàn tất.

### Bài 6 — Phát hiện xung đột ID

Thêm E03 có amount=51.00. Thử `distinct(Payment::eventId)` rồi so với strict dedup dùng canonical payload.

**Đạt khi:** Giải thích vì sao distinct có thể che lỗi dữ liệu, còn strict pipeline phải ném lỗi hoặc theo correction policy.

### Bài 7 — Cold, hot và chia sẻ nguồn

Subscribe hai lần vào `Flux.defer` có counter log, rồi chuyển sang một shared/hot source và nghiên cứu người nghe đến muộn.

**Đạt khi:** Biết số lần upstream có thể được thực thi và không coi cache hot là durable event log.

### Bài 8 — Điều tiết demand

Dùng `BaseSubscriber` yêu cầu từng phần tử từ `Flux.range(1,10)`, sau đó mô phỏng downstream chậm hơn upstream.

**Đạt khi:** Chọn bounded buffer/backpressure/durable queue hợp lý, không drop payments chỉ để tránh đầy RAM.

### Bài 9 — RxJava 3 Flowable

Chạy `RxJavaFlowableDemo`, thay `concatMapSingle` bằng một operator cho concurrency nếu thích hợp, kiểm tra output và behavior.

**Đạt khi:** Hiểu Flowable hỗ trợ demand, Observable không; không mặc định async completion order là source order.

### Bài 10 — Timeout và retry

Một HTTP lookup trả 503 hai lần rồi thành công. Dùng retry có budget và virtual time để kiểm tra backoff.

**Đạt khi:** Không retry data conflict, không retry vô hạn và biết timeout có thể đi kèm unknown commit outcome.

### Bài 11 — Retry sau khi sink đã commit

Sink ghi event E01 thành công nhưng response bị mất, khiến source retry. Thiết kế idempotent upsert theo `eventId`/`operationId` và reconciliation.

**Đạt khi:** E01 chỉ tạo một business effect dù source delivery là hai.

### Bài 12 — Lỗi riêng từng event

Một event thiếu productId. Tạo kiểu `Decision` gồm ACCEPTED/INVALID/RETRY_DEFERRED; ghi side output bền vững trước khi ACK nguồn.

**Đạt khi:** Không dùng `onErrorContinue` chung để giấu lỗi; biết khi nào strict batch phải fail toàn bộ.

### Bài 13 — Event-time vs processing-time

Một micro-batch nhận eventTime=09:03 ở processingTime=09:07. So `bufferTimeout` với event-time window [09:00,09:05), đề xuất late policy.

**Đạt khi:** Phân biệt thời gian, biết watermark/allowed lateness và output revision/correction.

### Bài 14 — Hai partitions và progress

P0 có offset102 chưa bền vững nhưng offset103 hoàn tất; P1 đã xử lý đến 110. Thiết kế hai cursors và xử lý reorder từ `flatMap`.

**Đạt khi:** SafeNextOffset(P0)=102 cho đến khi có durable decision/handoff; không lấy max completion offset toàn topic.

### Bài 15 — Phục hồi worker cũ

Worker A epoch7 mất lease, B epoch8 nhận task, A tiếp tục gửi late sink write. Thiết kế source coordinator, fencing và stable logical task identity.

**Đạt khi:** Không chấp nhận effect của A sau revoke, không nhân partial report khi task được retry.

### Bài 16 — So sánh công cụ

Xét ba yêu cầu: (a) CSV nhỏ trong RAM; (b) 10.000 HTTP lookups có I/O latency; (c) broker streaming có window/late events/checkpoint. So Java Collections/Stream, `CompletableFuture`, Reactor/RxJava và một distributed processing engine.

**Đạt khi:** Chọn dựa vào state, I/O, backpressure, durable progress và vận hành; không nhầm Reactor/RxJava là full stream engine.

### Bài 17 — Benchmark cùng quality gate

Chạy fixture lớn bằng concurrency 1,2,4,8; đo throughput, p95/p99 latency, memory, queue length, retries và correct group totals.

**Đạt khi:** Không kết luận “nhanh” khi đã mất events, double count hoặc che conflicts.

## 20. Checklist ứng dụng Reactor hoặc RxJava vào DATA_PROCESSING

- [ ] Xác định nhu cầu thật: async I/O, reactive composition, batch hay distributed streaming state.
- [ ] Không đổi Collections/Stream API đơn giản thành reactive pipeline không cần thiết.
- [ ] Phân biệt asynchronous, non-blocking, concurrency và CPU parallelism.
- [ ] Reactor `Flux` là 0..N; `Mono` là 0..1.
- [ ] RxJava `Flowable` có backpressure; `Observable` không có Reactive Streams demand.
- [ ] Chọn `Single`, `Maybe` và `Completable` theo cardinality và terminal semantics.
- [ ] Hiểu Publisher, Subscriber, Subscription, `request(n)`, `cancel()`.
- [ ] Không xem demand/backpressure là source ACK hay durable checkpoint.
- [ ] Phân biệt cold/hot publisher, subscriptions mới, share, cache và replay.
- [ ] Không subscribe lại một luồng có side effect mà thiếu idempotency.
- [ ] Không dùng cache trong RAM thay nguồn lưu trữ bền vững.
- [ ] Dùng `map` cho synchronous transformation, `flatMap` cho inner Publisher async.
- [ ] Nếu source order quan trọng, dùng `concatMap` hoặc `flatMapSequential` với giới hạn phù hợp.
- [ ] Không suy completion order là event time hay offset order.
- [ ] Giới hạn concurrency theo API connection pool, rate limit và tài nguyên sink.
- [ ] Ước lượng prefetch, buffer bytes, queue depth và payload size.
- [ ] Không gọi blocking I/O trên event-loop, dùng Scheduler/driver phù hợp.
- [ ] Không dùng `block()` trong reactive server handler; chỉ ở boundary có chủ ý.
- [ ] Chọn overflow policy theo ý nghĩa dữ liệu; không drop payment facts bắt buộc xử lý.
- [ ] Khi buffer đầy, có backpressure/cooperative intake hoặc durable handoff.
- [ ] Retry/backoff có budget, timeout và classification transient errors.
- [ ] Không retry identity conflict khi chưa có correction/version policy.
- [ ] Timeout không chứng minh server chưa commit external effect.
- [ ] Dùng operationId/idempotency key và reconciliation khi sink ACK bị mất.
- [ ] Hiểu retry toàn chain có thể resubscribe từ source và phát lại events đã xử lý.
- [ ] Không dùng `onErrorResume` quá rộng để nuốt business errors.
- [ ] Không coi `onErrorContinue` là nơi cách ly mọi lỗi dữ liệu.
- [ ] Không ghi charge/payment/commit ACK trong `doOnNext` hoặc `doFinally`.
- [ ] Ghi trace/metrics ở mức an toàn, không tạo side effect ngoài ý muốn.
- [ ] Không dùng productId thay eventId để dedup thanh toán.
- [ ] Cùng eventId khác canonical payload phải conflict hoặc correction có version.
- [ ] Không dùng `distinct(eventId)` khi contract yêu cầu kiểm tra payload conflict.
- [ ] Đối soát raw, unique, replay, accepted, filtered và invalid riêng.
- [ ] Với số tiền, dùng BigDecimal/minor units, không cộng khác currency.
- [ ] Kiểm tra từng group count/sum, output keyset và grandTotal.
- [ ] Không dùng `collectList()/collectMap()` không giới hạn trên stream vô hạn.
- [ ] Chọn keyed/windowed state và retention phù hợp replay horizon.
- [ ] Phân biệt processing-time buffer và event-time window.
- [ ] Late events có allowed lateness, watermark, correction/side output policy.
- [ ] Dedup state phải tồn tại xuyên micro-batches nếu source có thể replay.
- [ ] Với nhiều partitions, giữ source cursor riêng; không dùng max completed offset.
- [ ] Không ACK vượt một khoảng chưa có durable decision hoặc handoff an toàn.
- [ ] Có checkpoint/state restoration tương ứng source progress.
- [ ] Có stable logical taskKey và fencing/epoch chống stale worker.
- [ ] Cần output revision/idempotent replace cho báo cáo tính lại.
- [ ] Không publish FULL report khi required shards còn thiếu hoặc chưa validate.
- [ ] Theo dõi inflight requests, latency, buffer, retry, terminal errors và lag.
- [ ] Không đưa eventId, token, PII vào metric labels cardinality cao.
- [ ] Test cancel, resubscribe, completion reorder, retry và unknown outcome.
- [ ] Dùng StepVerifier/virtual time hoặc RxJava TestSubscriber để test signals/timing.
- [ ] Fault injection ở ranh giới fetch, async I/O, sink commit, ACK, checkpoint và publish.
- [ ] Benchmark cùng quality gate và concurrency budget, không chỉ đo thời gian.
- [ ] Nhận diện khi cần distributed processing engine thay vì chỉ Reactor/RxJava.

**Điểm cốt lõi:** Reactor và RxJava giúp Java xử lý **dòng dữ liệu bất đồng bộ** bằng composition, scheduling, error/cancel handling và demand/backpressure theo loại Publisher. Chúng rất hữu ích khi kết nối các bước chuẩn hóa, lọc, join/enrichment và tổng hợp với nhiều I/O không thể chờ tuần tự. Tuy nhiên, pipeline DATA_PROCESSING đáng tin cậy vẫn cần **event identity, dedup, giới hạn tải, event-time semantics, checkpoint, idempotent sink, fencing và đối soát**. Phải phân biệt “reactive operator chạy thành công” với “business effect đã được xử lý và công bố an toàn sau retry, replay và sự cố”.







