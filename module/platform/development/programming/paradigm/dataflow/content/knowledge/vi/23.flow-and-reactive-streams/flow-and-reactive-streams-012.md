# Khi nào dùng thư viện xử lý phản ứng thay vì tự xây giao thức

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt Java Flow API, Reactive Streams protocol và thư viện reactive có operator graph.
- Chọn giữa CompletableFuture, Flow/SubmissionPublisher và thư viện như Reactor, RxJava, Mutiny hoặc Akka Streams theo yêu cầu.
- Nhận diện phần phức tạp của việc tự xây Publisher/Subscriber/Subscription.
- Đánh giá nhu cầu backpressure, buffering, retry, cancellation, scheduling, state và integration.
- Hiểu vì sao một thư viện reactive không tự biến blocking I/O thành non-blocking.
- Thiết kế adapter giữa Flow, Reactive Streams và các API bất đồng bộ khác.
- Giảm rủi ro khi trộn nhiều reactive framework trong cùng một ứng dụng.
- Kiểm thử demand, cancellation, error, time và concurrency bằng công cụ phù hợp.
- Lập kế hoạch migration từ callback hoặc CompletableFuture sang reactive pipeline.
- Chọn mức abstraction vừa đủ, tránh tự triển khai protocol khi một thư viện đã giải quyết bài toán đó.

Trong **Dataflow Programming**, pipeline có thể chỉ gồm vài bước bất đồng bộ hoặc có thể là một graph dài với nhiều nhánh, merge, buffer, retry, window và điều tiết tốc độ. Java cung cấp Flow API để mô tả giao thức Publisher/Subscriber có demand. Các thư viện reactive xây thêm operator, scheduler, error handling, testing và integration trên nền giao thức này hoặc một mô hình tương thích.

Không phải dự án nào cũng cần một reactive framework. Nếu chỉ cần gọi hai dịch vụ bất đồng bộ rồi kết hợp kết quả, CompletableFuture có thể đơn giản và dễ bảo trì hơn. Nếu cần một publisher nội bộ nhỏ hoặc muốn tích hợp với API JDK, Flow có thể đủ. Khi graph có nhiều operator, backpressure xuyên suốt, nhiều async boundary, retry/fallback, thời gian ảo để test và tích hợp framework, một thư viện chuyên dụng thường đáng chọn.

Nguyên tắc quyết định là: **chọn thư viện theo semantics và năng lực vận hành mà ứng dụng thật sự cần**. Tự xây giao thức chỉ hợp lý khi phạm vi rất nhỏ, có ràng buộc đặc biệt hoặc đang viết adapter cho một nguồn dữ liệu riêng; tự viết lại toàn bộ protocol thường làm tăng rủi ro và chi phí dài hạn.

## 1. Các lớp API trong Java

Những công cụ thường được nhắc đến không giải quyết cùng một lớp vấn đề:

| Lớp | Công cụ | Trách nhiệm chính |
| --- | --- | --- |
| One-shot asynchronous result | CompletableFuture / CompletionStage | Biểu diễn một kết quả hoặc lỗi sẽ hoàn tất trong tương lai |
| Reactive Streams protocol trong JDK | java.util.concurrent.Flow | Publisher, Subscriber, Subscription, Processor và demand |
| Publisher cơ bản trong JDK | SubmissionPublisher | Phát item bất đồng bộ với buffer và executor |
| Reactive library | Reactor, RxJava, Mutiny | Operator composition, scheduling, error handling, testing và integration |
| Stream processing runtime | Akka Streams, Apache Pekko Streams và các engine tương tự | Graph execution, materialization, buffering, supervision và runtime lifecycle |
| Durable messaging | Kafka, broker hoặc log-based platform | Lưu và phân phối dữ liệu qua process/restart theo delivery contract |

Không nên nhầm một reactive library với một distributed stream processing engine hoặc message broker. Reactor/RxJava có thể chạy trong một JVM; bản thân chúng không cung cấp durable log hoặc checkpoint phân tán cho mọi pipeline.

### 1.1. CompletableFuture cho một kết quả

CompletableFuture phù hợp khi mỗi operation tạo một kết quả cuối cùng:

```java
CompletableFuture<Customer> customer =
    repository.findCustomerAsync(customerId);

CompletableFuture<OrderView> view =
    customer.thenCombine(
        pricingService.calculateAsync(order),
        OrderView::new
    );
```

API này có composition, error handling và timeout cho one-shot computation. Nó không cung cấp demand protocol cho một luồng item không giới hạn. Nếu ứng dụng chỉ cần vài future độc lập, dùng reactive framework có thể tạo thêm abstraction và learning cost không cần thiết.

### 1.2. Flow là protocol cấp thấp

Flow định nghĩa:

- Publisher phát item.
- Subscriber nhận tín hiệu.
- Subscription cho phép request(n) và cancel().
- Processor kết hợp vai trò subscriber và publisher.

Flow xác định protocol, không cung cấp sẵn một DSL đầy đủ để map, filter, merge, retry, window, scheduler và test mọi tình huống.

### 1.3. SubmissionPublisher là implementation cơ bản

SubmissionPublisher trong JDK hỗ trợ publish item đến subscriber bằng executor và buffer. Nó hữu ích cho event distribution nội bộ đơn giản và ví dụ học tập. Nó không phải một reactive framework đầy đủ, không phải durable broker và không tự cung cấp mọi operator cần cho pipeline phức tạp.

### 1.4. Reactive library là lớp composition cao hơn

Thư viện reactive cung cấp các abstraction để nối nhiều stage thành pipeline. Thay vì tự quản lý demand counter, queue drain và terminal signal cho từng operator, người dùng compose bằng operator có semantics đã được thư viện triển khai và kiểm thử.

Tuy vậy, thư viện không quyết định thay nghiệp vụ các câu hỏi như event nào được drop, retry có an toàn không, dữ liệu nào cần durable hoặc cancellation có phải compensation hay không.

## 2. Vì sao tự xây protocol dễ trở nên phức tạp?

Một Publisher tối giản có vẻ chỉ cần giữ danh sách subscriber và gọi onNext. Nhưng một implementation đúng protocol phải xử lý nhiều trường hợp đồng thời:

- onSubscribe phải xảy ra trước các signal khác.
- onNext không được vượt demand.
- request(n) phải cộng dồn an toàn, kể cả khi nhiều thread gọi.
- Cần xử lý overflow khi demand cộng dồn.
- request(0) và request số âm phải được xử lý như invalid demand.
- Tín hiệu của một subscription phải được serialize.
- onError hoặc onComplete chỉ được phát terminal một lần.
- Cancel có thể đua với request và onNext.
- Subscriber có thể request thêm ngay bên trong onNext (reentrant request).
- Producer có thể phát từ nhiều thread.
- Buffer phải có giới hạn hoặc overflow policy.
- Exception từ source, operator và callback cần được chuyển đúng channel.
- Resource, timer và upstream subscription phải được giải phóng.

```mermaid
flowchart TD
    SOURCE["Source events"] --> QUEUE["Bounded queue"]
    QUEUE --> DRAIN["Serialized drain loop"]
    DEMAND["Atomic demand counter"] --> DRAIN
    CANCEL["Cancellation state"] --> DRAIN
    DRAIN --> SIGNAL["onNext / onError / onComplete"]
    SIGNAL --> SUB["Subscriber"]
    SUB --> REQUEST["request(n)"]
    REQUEST --> DEMAND
```

### 2.1. Demand accounting

Implementation phải tránh phát vượt số item đã được yêu cầu. Nhiều request có thể đến đồng thời, nên cập nhật demand phải atomic. Cần saturate khi tổng demand vượt Long.MAX_VALUE và trừ demand đúng một lần cho mỗi onNext.

### 2.2. Serialized signals

Nếu nhiều producer thread cùng phát, implementation cần một cơ chế drain/queue để subscriber không nhận hai onNext chồng lấp. Reentrant request trong onNext cũng không được làm drain loop gọi callback lồng nhau ngoài ý muốn.

### 2.3. Cancellation và terminal race

Cancel có thể xảy ra khi producer đang chuẩn bị phát item hoặc khi terminal signal đang được gửi. Implementation phải xác định signal nào đã được chấp nhận và dọn tài nguyên phù hợp. Không nên phát onNext sau terminal signal hoặc tiếp tục giữ buffer của subscriber đã cancel.

### 2.4. Backpressure xuyên nhiều operator

Khi graph có map, filter, flatMap, buffer và merge, demand phải được truyền ngược qua từng operator. Một operator có thể tạo nhiều output từ một input hoặc làm mất một số input. Việc chuyển đổi demand giữa upstream và downstream không còn là một bộ đếm đơn giản.

### 2.5. Asynchronous boundary

Khi operator chuyển item sang executor khác, cần queue, giới hạn in-flight, xử lý lỗi khi submit task, cancellation và thứ tự. Một queue vô hạn có thể làm backpressure biến mất tại đúng điểm chuyển thread.

### 2.6. Testing và protocol conformance

Một implementation tự viết cần test nhiều race và edge case. Reactive Streams có Technology Compatibility Kit (TCK) dành cho kiểm tra hành vi Publisher/Subscriber theo protocol. TCK không thay thế test nghiệp vụ, nhưng là công cụ quan trọng nếu tự triển khai thành phần tương thích Reactive Streams.

## 3. Khi nào nên dùng từng lựa chọn?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Một request tạo một kết quả bất đồng bộ | CompletableFuture | API nhỏ, composition rõ |
| Ghép vài future, không có stream liên tục | CompletableFuture | Không cần demand protocol |
| Publisher đơn giản trong một process, cần Flow API | Flow/SubmissionPublisher | Có sẵn trong JDK, ít dependency |
| Cần viết adapter cho callback API thành Publisher | Flow hoặc Reactive Streams adapter | Chỉ cần implement boundary hẹp |
| Pipeline nhiều map/filter/merge/flatMap | Reactor hoặc RxJava | Operator graph phong phú |
| Cần demand/backpressure xuyên pipeline | Reactor Flux hoặc RxJava Flowable | Có semantics stream và operator đã triển khai |
| Ứng dụng Spring cần reactive HTTP/database integration | Reactor thường phù hợp | Hệ sinh thái Spring WebFlux dùng Reactor |
| Ứng dụng cần API Uni/Multi và phong cách Mutiny | Mutiny | API hướng sự kiện, hợp với hệ sinh thái Quarkus |
| Cần graph streaming với materialized runtime, buffers và supervision | Akka Streams hoặc Apache Pekko Streams | Abstraction stream graph và runtime |
| Cần lưu dữ liệu qua restart hoặc phân phối nhiều service | Durable broker/stream platform kết hợp consumer library | Reactive library trong JVM không thay thế durable log |

Đây là định hướng, không phải luật cứng. Kiểm tra phiên bản Java, framework, thư viện đã có trong ứng dụng, license, support lifecycle và khả năng vận hành trước khi quyết định.

## 4. Các thư viện phổ biến và điểm mạnh

### 4.1. Project Reactor

Reactor cung cấp hai abstraction thường dùng:

- Mono<T>: tối đa một item hoặc empty/error.
- Flux<T>: một luồng có thể có zero đến nhiều item.

Reactor có operator cho map, filter, flatMap, concat, merge, zip, retry, timeout, buffer, window và nhiều thao tác khác. Nó tích hợp tự nhiên với Spring WebFlux và nhiều thành phần trong hệ sinh thái Spring reactive.

Ví dụ:

```java
Flux<OrderView> views =
    orderSource
        .filter(Order::isValid)
        .flatMap(
            order -> customerClient.find(order.customerId())
                .map(customer -> toView(order, customer)),
            16
        )
        .onErrorResume(this::fallbackViews);
```

Tham số concurrency giới hạn số inner publisher mà flatMap subscribe đồng thời theo semantics của Reactor. Nó không tự giới hạn mọi resource khác như connection pool hoặc rate quota.

Chọn Reactor khi ứng dụng cần operator graph và đang dùng Spring reactive ecosystem, hoặc team đã có kinh nghiệm với Mono/Flux, scheduler và Reactor Context.

### 4.2. RxJava

RxJava cung cấp nhiều kiểu nguồn:

- Flowable<T>: stream có backpressure.
- Observable<T>: stream không dùng Reactive Streams backpressure protocol.
- Single<T>: một kết quả thành công hoặc lỗi.
- Maybe<T>: có thể có một kết quả hoặc empty.
- Completable: chỉ biểu diễn hoàn tất hoặc lỗi, không phát giá trị.

Phân biệt Flowable và Observable rất quan trọng. Nếu nguồn phát nhanh hơn consumer và cần demand protocol, Flowable thường là abstraction cần xem xét; Observable cần một chiến lược buffering/overflow khác.

RxJava phù hợp với ứng dụng Java/Android hoặc codebase đã dùng RxJava và cần các kiểu stream/operator tương ứng. Cần kiểm soát Scheduler và không chuyển blocking call vào computation scheduler một cách tùy tiện.

### 4.3. Mutiny

Mutiny dùng Uni<T> cho một kết quả bất đồng bộ và Multi<T> cho stream nhiều item. API tập trung vào cách diễn đạt pipeline theo hướng event-driven và có các thao tác cho item, failure, completion và subscription.

Mutiny thường là lựa chọn tự nhiên khi ứng dụng dùng Quarkus và các extension reactive tương ứng. Khi chọn, cần xem các adapter và semantics của phiên bản đang dùng thay vì giả định mọi API giống Reactor hoặc RxJava.

### 4.4. Akka Streams và Apache Pekko Streams

Các stream graph runtime như Akka Streams hoặc Apache Pekko Streams cung cấp DSL để mô tả graph, materialize graph thành runtime flow, cấu hình async boundary, buffer, supervision và lifecycle.

Chúng phù hợp khi bài toán cần graph streaming có nhiều stage, backpressure và cơ chế vận hành rõ ràng. Cần đánh giá framework ecosystem, deployment model, license/support policy và compatibility của phiên bản trước khi chọn.

### 4.5. JDK Flow và SubmissionPublisher

Flow hữu ích khi muốn dùng protocol có sẵn trong JDK hoặc viết adapter gọn. SubmissionPublisher phù hợp cho publisher đơn giản trong một JVM.

Nếu bắt đầu thêm nhiều operator tự viết như retry, merge, window, timeout, scheduling, replay, metrics và test scheduler, nên dừng lại đánh giá thư viện đã có. Khi đó chi phí duy trì implementation riêng có thể lớn hơn dependency của thư viện.

## 5. Những tiêu chí quyết định

Không nên chọn thư viện chỉ dựa trên số lượng operator hoặc benchmark đơn lẻ. Hãy đánh giá theo nhu cầu của graph và khả năng của đội ngũ.

### 5.1. Backpressure có thực sự cần không?

Backpressure đặc biệt hữu ích khi:

- Source có thể phát liên tục hoặc burst lớn.
- Downstream có tốc độ xử lý thay đổi.
- Item có kích thước đáng kể.
- Có nhiều async boundary.
- Cần giới hạn in-flight work.

Nếu pipeline chỉ xử lý một kết quả cho mỗi request, CompletableFuture có thể đủ. Nếu cần stream không giới hạn hoặc producer/consumer có tốc độ khác nhau, cần protocol demand hoặc một cơ chế flow control tương đương.

### 5.2. Độ phức tạp của operator graph

Hãy đếm và mô tả các thao tác thực sự cần:

- map/filter và validation.
- Fan-out, merge và zip.
- FlatMap với giới hạn concurrency.
- Buffer, batch, window và time-based operation.
- Retry, timeout, fallback và cancellation.
- Hot/cold source, multicast và replay.
- Context, tracing và transaction propagation.

Nếu graph chỉ có vài stage tuyến tính, tự thêm reactive framework có thể không đáng. Nếu các operator xuất hiện dày đặc và phải phối hợp demand/error/threading, thư viện chuyên dụng giảm lượng code tự quản lý.

### 5.3. I/O có non-blocking thật không?

Reactive library không tự biến JDBC blocking call, file read hoặc HTTP client blocking thành non-blocking. Nếu gọi một hàm blocking trong map hoặc callback trên event-loop, thread đó vẫn bị giữ cho đến khi I/O hoàn tất.

Muốn tận dụng non-blocking:

- Dùng client/database driver có API asynchronous/reactive phù hợp.
- Nếu phải gọi blocking API, chuyển sang bounded worker pool chuyên dụng.
- Giới hạn concurrency và queue.
- Đặt timeout/deadline.
- Đo thời gian thread bị block.

### 5.4. Error và retry semantics

Xem thư viện hỗ trợ ra sao cho:

- Lỗi terminal so với lỗi được recover.
- Retry có backoff/jitter và retry budget.
- Timeout tổng so với timeout từng request.
- Cancellation và cleanup.
- Fallback theo loại lỗi.
- Unknown outcome cho write effect.

Không chọn thư viện với kỳ vọng retry tự làm side effect exactly-once. Effect ghi dữ liệu vẫn cần idempotency, transaction hoặc deduplication.

### 5.5. Scheduler và async boundary

Đánh giá:

- Có scheduler/executor riêng cho CPU và blocking I/O không?
- Có thể giới hạn concurrency tại từng stage không?
- Có queue capacity rõ ràng không?
- Có thể chuyển execution context có chủ đích không?
- Context/correlation ID có được truyền qua thread boundary không?

### 5.6. Testing và observability

Một thư viện tốt cho dự án phải cho phép test:

- Demand và backpressure.
- Error, retry và fallback.
- Cancellation.
- Ordering và concurrency.
- Virtual time cho timeout/window/retry.
- Resource cleanup và subscription lifecycle.

Đồng thời cần tích hợp metrics, tracing, logging và health checks theo chuẩn vận hành của hệ thống.

### 5.7. Ecosystem và năng lực đội ngũ

Xem xét:

- Framework hiện có đã dùng thư viện nào?
- Team có thể debug operator chain và thread dump không?
- Có tài liệu, cộng đồng và hỗ trợ production không?
- Dependency tree và kích thước runtime tăng bao nhiêu?
- License và support policy có phù hợp?
- Có cần duy trì hai reactive abstraction trong cùng ứng dụng không?

Chi phí onboarding và vận hành đôi khi lớn hơn chi phí code ban đầu.

## 6. Khi nào không nên dùng reactive library?

Reactive abstraction không phải lựa chọn tốt nhất cho mọi chương trình.

### 6.1. Một vài future đơn giản

Nếu một endpoint gọi hai service, kết hợp kết quả và trả response, CompletableFuture có thể diễn đạt trực tiếp. Không cần chuyển toàn bộ codebase sang Flux hoặc Flowable chỉ vì có async.

### 6.2. Batch hữu hạn, tuần tự và đơn giản

Nếu dữ liệu nhỏ, xử lý đồng bộ, không có producer/consumer tốc độ khác nhau và không cần stream liên tục, Stream API hoặc vòng lặp thường dễ đọc hơn.

### 6.3. Team chưa có khả năng vận hành

Reactive pipeline có thể khó debug khi stack trace đi qua nhiều callback, scheduler và async boundary. Nếu team chưa có logging, tracing, metrics và kỹ năng đọc thread dump, thêm framework có thể làm sự cố production khó xử lý hơn.

### 6.4. Blocking dependency chiếm phần lớn công việc

Nếu hầu hết thời gian nằm trong blocking driver không thể chuyển sang bounded pool, reactive chain không tự tạo lợi ích non-blocking. Hãy đánh giá driver và workload trước.

### 6.5. Không cần stream protocol

Nếu chỉ cần callback hoặc one-shot result, một abstraction đơn giản hơn có thể làm rõ intent hơn một Publisher với demand/cancel lifecycle.

## 7. Khi nào tự xây một phần là hợp lý?

Có một số trường hợp tự viết code quanh protocol là hợp lý:

- Chuyển callback API riêng thành Flow.Publisher.
- Chuyển dữ liệu từ hardware/legacy API thành stream có bounded buffer.
- Viết adapter giữa Flow và thư viện reactive hiện có.
- Tạo một Processor nhỏ có logic domain đặc thù.
- Học protocol hoặc thử nghiệm trong phạm vi không production.

Trong những trường hợp này, nên tự xây **adapter hẹp**, không tự xây toàn bộ operator library.

### 7.1. Ranh giới của custom publisher

Custom publisher nên tập trung vào:

- Nhận callback từ source.
- Đưa item vào bounded queue.
- Quản lý demand/cancel theo Flow contract.
- Serialize signal.
- Chuyển terminal/error signal.
- Giải phóng resource.

Các thao tác map/filter/merge/retry/scheduler phía sau nên giao cho thư viện reactive đã được chọn.

### 7.2. Khi nào tự xây cả protocol?

Chỉ cân nhắc khi:

- Có ràng buộc runtime rất đặc biệt.
- Không thể dùng dependency bên ngoài.
- Protocol cần thiết nhỏ và được đặc tả rõ.
- Có người chịu trách nhiệm lâu dài.
- Có test conformance, race test, load test và tài liệu vận hành.

Nếu component cần hỗ trợ nhiều operator, nhiều scheduler và nhiều loại source/sink, chi phí duy trì sẽ tăng nhanh.

### 7.3. Dùng TCK và kiểm thử race

Nếu custom implementation tuyên bố tương thích Reactive Streams, chạy Reactive Streams TCK tương ứng. Bổ sung test cho:

- request đồng thời và demand overflow.
- request trong onNext.
- cancel cạnh tranh với phát item.
- source error và terminal race.
- buffer full/overflow.
- subscriber chậm.
- source phát từ nhiều thread.

Không chỉ kiểm thử happy path với một subscriber và một item.

## 8. Interoperability giữa Flow và Reactive Streams

Java Flow và Reactive Streams có protocol tương ứng về Publisher, Subscriber, Subscription và Processor. Tuy nhiên, interface trong JDK và interface trong package org.reactivestreams là các kiểu Java khác nhau. Không thể truyền một object của kiểu này vào API yêu cầu kiểu kia nếu không có adapter.

### 8.1. Chọn một abstraction ở boundary

Một ứng dụng có thể dùng:

- Flow ở adapter sát JDK hoặc thư viện JDK.
- Reactor/RxJava/Mutiny ở phần pipeline.
- CompletableFuture ở API one-shot.

Nhưng nên xác định rõ boundary chuyển đổi và kiểu được dùng trong từng layer.

### 8.2. Tránh chuyển đổi qua lại nhiều lần

Chuyển đổi liên tục giữa Flow, Publisher Reactive Streams, Flux, Flowable và CompletableFuture có thể làm khó hiểu:

- Demand được chuyển đổi như thế nào?
- Cancellation có lan truyền không?
- Error có giữ nguyên cause không?
- Context/trace metadata có được truyền không?
- Scheduler nào đang sở hữu callback?
- Subscription lifecycle do ai quản lý?

Mỗi bridge nên được đặt tại một boundary có test và contract rõ ràng.

### 8.3. One-shot bridge

Một stream chỉ cần một giá trị đầu tiên có thể được chuyển thành future/mono/single tùy thư viện. Nhưng cần xác định ai cancel subscription sau khi lấy giá trị đầu tiên và source có thể tiếp tục tạo effect hay không.

### 8.4. Không giả định mọi API có cùng semantics

Observable của RxJava không có cùng backpressure protocol như Flowable. Mono/Flux, Uni/Multi và CompletableFuture cũng không có cùng lifecycle. Adapter phải ánh xạ semantics chứ không chỉ đổi kiểu dữ liệu.

## 9. Ví dụ chọn thư viện cho một pipeline

Giả sử hệ thống nhận order liên tục, đọc customer profile, tính điểm rủi ro, gọi payment và publish kết quả.

```mermaid
flowchart TD
    SRC["Order source"] --> VALID["Validate"]
    VALID --> CUSTOMER["Load customer"]
    CUSTOMER --> RISK["Calculate risk"]
    RISK --> DECIDE{"Risk policy"}
    DECIDE -->|Accept| PAY["Authorize payment"]
    DECIDE -->|Reject| REJECT["Reject branch"]
    PAY --> OUTBOX["Persist result and outbox"]
    REJECT --> OUTBOX
    OUTBOX --> PUB["Publish event"]
```

### 9.1. Nếu chỉ xử lý một order

Một request đến, hệ thống gọi repository và payment rồi trả một kết quả. CompletableFuture có thể đủ:

```java
CompletableFuture<OrderResult> result =
    customerRepository.findAsync(order.customerId())
        .thenCompose(customer ->
            riskService.scoreAsync(order, customer)
        )
        .thenCompose(score ->
            paymentService.authorizeAsync(order, score)
        );
```

Đoạn code cần bổ sung error policy, timeout và idempotency cho payment, nhưng không nhất thiết cần stream library.

### 9.2. Nếu xử lý event liên tục có demand

Khi source phát nhiều event, downstream có capacity hữu hạn và cần điều tiết tốc độ, Flow protocol hoặc reactive library phù hợp hơn. Nếu graph có nhiều operator và async I/O, Reactor/RxJava/Mutiny có thể giảm code điều phối.

### 9.3. Nếu cần durable replay qua restart

Reactive library chỉ điều phối pipeline trong process. Nếu cần lưu event, replay sau restart, partition và consumer offset, dùng broker/stream processing platform phù hợp. Reactive library có thể làm client/adapter trong mỗi worker.

### 9.4. Quyết định theo ranh giới

Một kiến trúc có thể dùng CompletableFuture cho một số RPC, Reactor cho stream trong service và Kafka cho durable event log. Điều quan trọng là ranh giới chuyển đổi rõ và không để nhiều framework cùng điều khiển một lifecycle.

## 10. Java 17: ví dụ Reactor và JDK Flow

### 10.1. Reactor pipeline minh họa

Ví dụ sau minh họa cách một thư viện operator giảm code điều phối thủ công. Các port được giả định trả về Mono; đây là code minh họa API Reactor, cần dependency Reactor Core trong project:

```java
Flux<OrderView> views =
    orderPublisher
        .filter(Order::isValid)
        .flatMap(
            order -> customerRepository.findById(order.customerId())
                .map(customer -> toOrderView(order, customer)),
            16
        )
        .onErrorResume(
            RecoverableReadException.class,
            error -> fallbackOrderViews()
        );
```

Điểm cần chú ý:

- filter/map mô tả transformation.
- flatMap cho phép một số inner publisher chạy đồng thời; giới hạn 16 là concurrency cap của operator này.
- onErrorResume xử lý lỗi theo loại được chỉ định.
- Pipeline chưa tự bảo đảm payment idempotent, transaction hoặc durable delivery.
- Nếu repository thực hiện blocking I/O, cần adapter/scheduler phù hợp; reactive type không làm blocking call tự biến mất.

### 10.2. Flow Publisher đơn giản với SubmissionPublisher

Nếu chỉ cần phát một tập item trong process và subscriber tự request, JDK có thể đủ:

```java
import java.util.concurrent.Flow;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.SubmissionPublisher;

public class SimpleFlowExample {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);
        try (SubmissionPublisher<String> publisher =
                 new SubmissionPublisher<>()) {
            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    this.subscription = subscription;
                    subscription.request(2);
                }

                @Override
                public void onNext(String item) {
                    System.out.println("Received: " + item);
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Completed");
                    completed.countDown();
                }
            });

            publisher.submit("A");
            publisher.submit("B");
            publisher.submit("C");
            publisher.close();

            completed.await();
        }
    }
}
```

Đây là ví dụ ngắn để minh họa Flow API; CountDownLatch giữ main thread cho đến khi subscriber nhận terminal signal. SubmissionPublisher cũng có executor và buffer capacity cấu hình được.

### 10.3. Chọn cách triển khai

| Yêu cầu của ví dụ | Flow/SubmissionPublisher | Reactor hoặc thư viện tương đương |
| --- | --- | --- |
| Phát item nội bộ đơn giản | Đủ | Có thể dư abstraction |
| map/filter/merge nhiều tầng | Tự nối operator | Có DSL sẵn |
| Retry/backoff/timeout | Tự phối hợp | Có operator, vẫn cần policy |
| Backpressure qua graph dài | Tự quản lý processor/adapter | Có operator semantics tích hợp |
| Test virtual time | Tự xây công cụ | Có test utility theo thư viện |
| Integration với Spring reactive | Cần bridge | Reactor phù hợp tự nhiên |

## 11. Kiểm thử và vận hành thư viện reactive

### 11.1. Kiểm thử protocol

Nếu tự viết Publisher/Processor, kiểm tra demand, signal serialization, invalid request, cancellation và terminal behavior. Dùng Reactive Streams TCK khi component tuyên bố tương thích protocol.

### 11.2. Kiểm thử operator pipeline

Với thư viện reactive, dùng công cụ test tương ứng để kiểm tra:

- Item được phát đúng thứ tự hoặc đúng semantics concurrency.
- Error branch và fallback.
- Retry count và backoff.
- Cancellation và resource cleanup.
- Demand và backpressure.
- Timeout/window bằng virtual time nếu thư viện hỗ trợ.

Ví dụ Reactor thường dùng StepVerifier và virtual-time support; RxJava có TestSubscriber/TestObserver và scheduler test; Mutiny có test utilities phù hợp phiên bản. API cụ thể cần theo dependency đang dùng.

### 11.3. Không test bằng sleep nếu có thể điều khiển thời gian

Test dựa vào Thread.sleep thường chậm và flaky. Dùng latch, future completion, test scheduler hoặc virtual time để kiểm soát thứ tự và deadline.

### 11.4. Quan sát production

Theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| active_subscriptions | Số subscription đang hoạt động |
| requested_total | Tổng demand được yêu cầu |
| emitted_total | Số item phát ra |
| buffer_depth / buffer_bytes | Backlog và dung lượng buffer |
| downstream_lag | Độ trễ consumer |
| operator_duration | Thời gian từng operator |
| scheduler_queue_depth | Task đang chờ scheduler |
| blocked_thread_time | Thời gian thread bị block |
| retry_total | Số lần retry |
| cancellation_total | Số subscription bị hủy |
| dropped_or_rejected_total | Item bị drop/reject |
| terminal_error_total | Lỗi kết thúc stream |

Không đưa user ID, order ID hoặc event ID có cardinality cao vào metric label. Dùng trace/correlation ID để điều tra một pipeline cụ thể.

### 11.5. Thread dump và scheduler

Khi latency tăng, kiểm tra:

- Có blocking I/O trên event-loop không?
- Scheduler queue có tăng liên tục không?
- Có thread pool starvation không?
- Có callback thực hiện CPU work quá nặng không?
- Có retry storm làm downstream quá tải không?
- Có subscription không được cancel/cleanup không?

Reactive code vẫn chạy trên thread thật; cần hiểu thread model của implementation.

## 12. Migration từ tự xây sang thư viện

Nếu ứng dụng đã có custom publisher hoặc callback pipeline, migration nên theo từng boundary:

1. Ghi lại contract hiện tại: ordering, error, cancellation, buffering và delivery.
2. Viết test characterization cho behavior hiện có.
3. Chọn một thư viện phù hợp với framework/runtime.
4. Tạo adapter ở source hoặc sink thay vì đổi toàn bộ graph một lần.
5. Thay từng nhóm operator bằng operator tương đương.
6. Giữ semantics demand/overflow và cancellation.
7. So sánh output, throughput, p95/p99 latency và memory.
8. Bỏ implementation cũ khi adapter mới được xác minh.

### 12.1. Không đổi API mà bỏ quên semantics

Chuyển callback sang Flux hoặc Flowable không tự bảo đảm:

- Không mất item.
- Không có duplicate.
- Cùng ordering.
- Retry an toàn.
- Cancellation dừng side effect.
- Context được truyền đúng.

Các thuộc tính này phải được giữ qua adapter và kiểm thử.

### 12.2. Giữ boundary nhỏ

Một service có thể tiếp tục dùng CompletableFuture ở API one-shot và dùng reactive library ở stream boundary. Không cần chuyển tất cả method sang cùng một abstraction nếu không có lợi ích rõ.

## 13. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tự viết Publisher đầy đủ chỉ để map/filter | Tự gánh protocol và concurrency | Dùng thư viện reactive hoặc Flow adapter tối thiểu |
| Chọn framework chỉ vì phổ biến | Dependency và learning cost không cần thiết | So sánh với nhu cầu graph cụ thể |
| Nghĩ reactive đồng nghĩa non-blocking | Event-loop bị block | Dùng async driver hoặc bounded blocking pool |
| Dùng Observable khi cần demand | Không có Reactive Streams backpressure contract | Xem xét Flowable hoặc API có demand |
| Dùng SubmissionPublisher như durable broker | Mất dữ liệu khi process restart | Dùng durable messaging/stream platform |
| Trộn nhiều reactive framework | Khó hiểu lifecycle, context và cancellation | Chọn abstraction chính, bridge tại boundary |
| Chuyển đổi type liên tục | Mất semantics hoặc tăng overhead | Giảm số bridge, test adapter |
| Retry effect không idempotent | Duplicate payment/write | Idempotency, transaction, outbox/inbox |
| Dùng queue vô hạn | Memory tăng không giới hạn | Bounded buffer và overflow policy |
| Không kiểm tra cancellation | Rò rỉ request/resource | Quản lý lifecycle và cleanup |
| Test bằng sleep | Test flaky và chậm | Latch, future, test scheduler hoặc virtual time |
| Không đo scheduler queue | Không phát hiện starvation | Metrics, trace và thread dump |
| Chỉ benchmark happy path | Bỏ qua overload và failure | Test burst, slow consumer, error và cancellation |

## 14. Quy trình ra quyết định

1. **Xác định dạng công việc:** one-shot result, finite collection hay continuous stream.
2. **Xác định flow control:** có cần demand/backpressure không?
3. **Liệt kê operator:** map/filter, merge, window, retry, timeout, fan-out, state.
4. **Xác định I/O model:** non-blocking driver hay blocking adapter?
5. **Kiểm tra framework sẵn có:** Spring, Quarkus, Android hoặc runtime khác.
6. **Chọn abstraction tối thiểu:** CompletableFuture, Flow, reactive library hoặc stream runtime.
7. **Đánh giá protocol cost:** nếu tự implement, có đủ test/TCK và người bảo trì không?
8. **Xác định semantics:** ordering, error, retry, cancellation, durability và delivery.
9. **Kiểm tra integration:** bridge, context, tracing, metrics và scheduler.
10. **Benchmark workload thật:** throughput, tail latency, memory, queue và CPU.
11. **Kiểm thử overload/failure:** slow consumer, burst, timeout, cancel và duplicate.
12. **Ghi lại quyết định:** lý do chọn, giới hạn, owner và cách vận hành.

## 15. Bài tập thực hành

### Bài 1: chọn abstraction

Một HTTP endpoint gọi hai service độc lập, kết hợp hai kết quả rồi trả một response.

1. Có cần Reactive Streams không?
2. Công cụ Java nào có thể đủ?
3. Khi nào lựa chọn thay đổi?

### Bài 2: pipeline liên tục

Một broker phát event liên tục, consumer có throughput thấp hơn producer và cần backpressure.

1. Vì sao CompletableFuture cho từng record có thể tạo quá nhiều pending task?
2. Nên dùng protocol/library nào?
3. Cần xác định thêm semantics nào ngoài backpressure?

### Bài 3: custom Publisher

Team viết Publisher từ callback API và chỉ có test happy path.

1. Nêu năm protocol edge case cần test.
2. Công cụ nào giúp kiểm tra Reactive Streams conformance?
3. Vì sao adapter hẹp tốt hơn tự xây operator framework?

### Bài 4: Reactor và blocking I/O

Một Flux gọi JDBC blocking trong map.

1. Reactive type có làm JDBC non-blocking không?
2. Điều gì có thể xảy ra với event-loop/scheduler?
3. Đề xuất cách xử lý.

### Bài 5: RxJava types

Một nguồn có thể phát nhiều item và cần demand; một API khác chỉ trả một kết quả.

1. Chọn Flowable hay Observable cho nguồn stream có demand?
2. Chọn kiểu nào cho one-shot result trong RxJava?
3. Vì sao cần đọc semantics từng type?

### Bài 6: durable stream

Một ứng dụng dùng SubmissionPublisher và yêu cầu replay event sau khi process restart.

1. SubmissionPublisher có đáp ứng durability không?
2. Nên đặt durable log ở đâu?
3. Reactive library còn vai trò gì sau khi có broker?

### Bài 7: interoperability

Một adapter trả Flow.Publisher nhưng phần pipeline dùng thư viện yêu cầu org.reactivestreams.Publisher.

1. Có thể truyền trực tiếp hai type không?
2. Cần gì ở boundary?
3. Những semantics nào phải kiểm tra khi bridge?

### Bài 8: migration

Một custom pipeline có retry, buffer, cancellation và metric riêng.

1. Cần ghi nhận những contract nào trước migration?
2. Vì sao nên thay từng boundary/operator?
3. Dùng metric nào để so sánh trước và sau?

### Đáp án tham khảo

- **Bài 1:** Không nhất thiết cần Reactive Streams vì đây là hai one-shot result. CompletableFuture với thenCombine có thể đủ. Nếu endpoint trở thành stream liên tục hoặc cần demand/backpressure, lựa chọn có thể đổi.
- **Bài 2:** Future cho từng record có thể tạo nhiều task pending và không có demand protocol chung. Dùng Flow hoặc thư viện hỗ trợ Reactive Streams như Reactor/Flowable. Cần xác định ordering, ack/commit, retry, duplicate, durability và overflow.
- **Bài 3:** Test request(0)/âm, demand overflow, request đồng thời/reentrant, cancel race, serialized signals, terminal signal và buffer full. Dùng Reactive Streams TCK. Adapter hẹp chỉ chuyển source protocol; operator graph giao cho thư viện đã được kiểm thử.
- **Bài 4:** Không. JDBC vẫn blocking. Event-loop có thể bị giữ, làm scheduler starvation và latency tăng. Dùng reactive database driver hoặc chuyển blocking call sang bounded worker pool với concurrency limit.
- **Bài 5:** Flowable có backpressure protocol; Observable không có cùng protocol. Single phù hợp one-shot result, hoặc Maybe/Completable tùy có thể empty và có giá trị hay không. Mỗi type có lifecycle và error semantics riêng.
- **Bài 6:** Không. SubmissionPublisher là publisher in-process, không phải durable log. Dùng broker/stream platform để lưu event và offset; reactive library vẫn có thể điều phối consumer processing trong từng process.
- **Bài 7:** Không, đây là hai interface type khác nhau. Cần adapter/bridge. Kiểm tra demand, cancellation, signal serialization, error propagation, context và thread dispatch.
- **Bài 8:** Ghi contract ordering, retry/backoff, buffer/overflow, cancellation, terminal/error và metrics. Thay từng boundary giúp cô lập khác biệt và rollback dễ hơn. So sánh throughput, p95/p99 latency, memory, queue depth, retry, drop/reject, cancellation và error rate.

## Tổng kết

Chọn thư viện reactive khi graph cần operator composition, demand/backpressure, async boundary, retry/error handling, scheduler, testing và integration vượt quá nhu cầu của Flow protocol cấp thấp. CompletableFuture phù hợp với one-shot result; Flow/SubmissionPublisher phù hợp với publisher nội bộ đơn giản hoặc adapter JDK; Reactor, RxJava và Mutiny cung cấp operator model khác nhau; Akka Streams/Pekko Streams hướng đến stream graph runtime. Tự xây một adapter cho source riêng có thể hợp lý, nhưng tự xây toàn bộ protocol đòi hỏi xử lý demand, signal serialization, cancellation race, buffering, error và conformance test. Reactive library cũng không tự làm blocking I/O thành non-blocking, không bảo đảm durable delivery và không làm side effect exactly-once. Hãy chọn theo graph, framework hiện có, năng lực vận hành và semantics cần giữ; sau đó đo workload thật và kiểm thử overload/failure trước khi đưa vào production.
