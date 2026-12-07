# Phân biệt luồng nóng, luồng lạnh và khả năng phát lại trong thiết kế

## 1. Vì sao phải phân biệt hot, cold và replay?

Trong **DATAFLOW_PROGRAMMING**, một publisher có thể phát dữ liệu cho nhiều subscriber. Câu hỏi quan trọng là dữ liệu bắt đầu được tạo khi nào, subscriber mới nhìn thấy phần dữ liệu nào và hệ thống có thể phát lại dữ liệu cũ sau khi consumer lỗi hay không.

Ba khái niệm thường được nhắc cùng nhau nhưng mô tả các thuộc tính khác nhau:

- **Cold stream:** mỗi subscriber thường tạo một lần thực thi nguồn riêng và nhận chuỗi dữ liệu bắt đầu từ đầu của lần thực thi đó.
- **Hot stream:** nguồn phát độc lập với từng subscriber; subscriber chỉ nhận dữ liệu trong khoảng thời gian nó đã tham gia, trừ khi có buffer/replay.
- **Replay:** khả năng phát lại dữ liệu đã phát trước đó, cho subscriber đến muộn hoặc cho một lần xử lý lại sau lỗi.

Một cold source có thể chạy lại khi subscribe lần nữa nhưng không nhất thiết tạo cùng dữ liệu nếu database đã thay đổi. Một hot source có thể lưu lịch sử để subscriber mới đọc lại. Một broker có thể phát event live đồng thời cho phép consumer đọc lại theo offset. Vì vậy, hot/cold và replayability không phải hai đầu của cùng một trục.

```mermaid
flowchart TD
    S["Source"] --> C{"Subscription"}
    C -->|Mỗi subscriber tạo nguồn riêng| Cold["Cold execution"]
    C -->|Nguồn phát độc lập| Hot["Hot shared source"]
    Cold --> R1["Subscriber A: sequence from start"]
    Cold --> R2["Subscriber B: separate execution"]
    Hot --> L["Live subscribers"]
    Hot --> H{"Có history buffer / durable log?"}
    H -->|Có| Replay["Late subscriber có thể replay"]
    H -->|Không| Miss["Late subscriber bỏ lỡ dữ liệu trước đó"]
```

Bài học thuộc chương **Flow và Reactive Streams** của module **DATAFLOW_PROGRAMMING**. Module học thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào semantics của subscription, multicast, replay, cache, retention và cách chọn mô hình phù hợp với yêu cầu nghiệp vụ.

Sau bài học, bạn có thể:

- Phân biệt cold, hot và warm/shared stream.
- Phân biệt replay khi subscribe lại với replay cho subscriber đến muộn.
- Hiểu rằng Java Flow API không quy định publisher là hot hay cold.
- Phân tích tác động của nhiều subscriber tới execution, side effect và tài nguyên.
- Chọn multicast, cache, replay buffer hoặc durable log.
- Thiết kế backpressure và chính sách cho subscriber chậm.
- Dùng offset/checkpoint và idempotency để replay an toàn sau lỗi.
- Viết ví dụ Java 17 với Flow.Publisher và SubmissionPublisher.

## 2. Subscription quyết định điều gì?

Reactive Streams mô tả một giao thức giữa Publisher, Subscriber và Subscription. Subscriber nhận onSubscribe, sau đó yêu cầu dữ liệu bằng request(n), nhận item qua onNext và cuối cùng có thể nhận onComplete hoặc onError.

Subscription là ranh giới điều khiển demand/cancellation của một subscriber. Nó không tự trả lời publisher có tạo một nguồn mới cho mỗi subscriber hay nhiều subscriber cùng quan sát một nguồn.

### 2.1. Publisher là abstraction, không phải chính sách hot/cold

Java Flow API cung cấp các interface:

- Flow.Publisher<T>
- Flow.Subscriber<T>
- Flow.Subscription
- Flow.Processor<T,R>

Flow.Publisher chỉ định nghĩa cách đăng ký subscriber và phát tín hiệu theo protocol. API không gắn nhãn hot hoặc cold, không yêu cầu source phải replay và cũng không quy định một subscriber mới phải nhận dữ liệu lịch sử.

Hai publisher cùng implement Flow.Publisher có thể có semantics rất khác nhau:

- một publisher tạo cursor/file reader mới mỗi lần subscribe;
- một publisher dùng chung một socket và phát event mới tới các subscriber hiện tại;
- một publisher đọc log theo offset mà subscriber yêu cầu;
- một publisher giữ buffer gần nhất để subscriber mới nhận lại một phần lịch sử.

### 2.2. Cần đọc contract của implementation

Khi dùng thư viện Reactive Streams, hãy kiểm tra:

- source bắt đầu chạy lúc assembly hay lúc subscribe;
- mỗi subscriber có subscription/source execution riêng không;
- nhiều subscriber có chia sẻ một upstream không;
- subscriber đến muộn nhận item nào;
- cache/replay giữ bao nhiêu item hoặc bao lâu;
- subscriber chậm làm producer chờ, buffer, drop hay fail;
- cancel một subscriber có dừng upstream hay chỉ bỏ subscriber đó.

Tên method như publish, share, cache hoặc replay thường gợi ý hành vi, nhưng semantics cụ thể phụ thuộc thư viện và operator.

## 3. Cold stream: mỗi subscription có một lần thực thi riêng

Với cold stream, nguồn thường bắt đầu khi có subscriber. Mỗi subscription tạo một execution độc lập, vì vậy mỗi subscriber có thể nhận chuỗi bắt đầu từ đầu của nguồn đó.

Ví dụ:

```text
Subscriber A subscribes -> read source -> item 1, 2, 3, 4
Subscriber B subscribes -> read source -> item 1, 2, 3, 4
```

Nếu source là một danh sách bất biến, A và B có thể nhận cùng giá trị. Nếu source là truy vấn database, hai lần subscribe có thể đọc hai snapshot khác nhau vì dữ liệu đã thay đổi.

### 3.1. Ví dụ nguồn cold

Một repository adapter có thể tạo cursor mới mỗi lần subscribe:

```java
Flow.Publisher<Order> coldOrders =
        subscriber -> {
            OrderCursor cursor = repository.openCursor();
            subscriber.onSubscribe(
                    new CursorSubscription<>(subscriber, cursor));
        };

// Mỗi lần subscribe, lambda mở cursor mới.
coldOrders.subscribe(subscriberA);
coldOrders.subscribe(subscriberB);
```

CursorSubscription là adapter của ứng dụng, chịu trách nhiệm thực thi demand, cancellation và đóng cursor. Điểm quan trọng của ví dụ là openCursor() nằm bên trong subscribe: mỗi subscriber có cursor riêng. Nếu mở cursor bên ngoài rồi chia sẻ nó, publisher có thể trở thành shared/hot hoặc unicast tùy cách triển khai.

### 3.2. Cold không đồng nghĩa dữ liệu bất biến

Cold chỉ nói về cách tạo execution khi subscribe. Nó không bảo đảm:

- dữ liệu nguồn không thay đổi;
- hai subscriber nhận byte-for-byte cùng kết quả;
- lần subscribe sau luôn thành công;
- source có thể đọc lại nếu retention đã hết;
- side effect của source không bị lặp.

Ví dụ cold publisher gọi API tạo báo cáo mỗi lần subscribe. Hai subscriber có thể làm API được gọi hai lần và tạo hai báo cáo khác nhau. Nếu source thực hiện side effect, cần xác định có chủ đích chạy lại hay cần chia sẻ một execution.

### 3.3. Khi nào cold phù hợp?

- Đọc file hoặc tập dữ liệu có thể mở lại.
- Tính toán thuần từ input có sẵn.
- Query cần execution độc lập cho từng consumer.
- Mỗi subscriber cần demand và cancellation riêng.
- Test cần tạo lại nguồn dữ liệu một cách kiểm soát.

Cold phù hợp khi việc tạo execution mới là mong muốn và chi phí/side effect của việc chạy lại đã được tính đến.

## 4. Hot stream: nguồn phát độc lập với subscriber

Với hot stream, producer có lifecycle riêng. Nó có thể nhận event từ socket, sensor, callback, broker hoặc timer ngay cả khi không có subscriber. Subscriber tham gia tại một thời điểm và thường chỉ thấy event từ thời điểm đó trở đi.

Ví dụ:

```text
Time:       t1       t2       t3       t4       t5
Producer:   A        B        C        D        E
Sub A:               subscribe ---------------->
Sub B:                                  subscribe ->
Sub A sees:            B        C        D        E
Sub B sees:                                  E
```

Subscriber B đến muộn không thấy A, B, C, D nếu publisher không lưu lịch sử. Đây là đặc tính quan trọng khi thiết kế event notification, live telemetry và stream dữ liệu liên tục.

### 4.1. Ví dụ hot với SubmissionPublisher

SubmissionPublisher của Java 9+ là một publisher hỗ trợ phát dữ liệu tới các subscriber đang đăng ký. Nó không replay các item đã submit trước khi subscriber đăng ký.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
try (SubmissionPublisher<String> events =
             new SubmissionPublisher<>(executor, 64)) {
    events.subscribe(subscriberA);
    events.submit("event-1");
    events.submit("event-2");

    // Subscriber B đăng ký sau hai event đầu.
    events.subscribe(subscriberB);
    events.submit("event-3");
}
```

Subscriber A có thể nhận cả ba event. Subscriber B chỉ được kỳ vọng nhận event phát sau khi nó đăng ký thành công; hai event trước đó không được SubmissionPublisher phát lại. Khi publisher đóng, các subscriber còn hoạt động nhận terminal signal theo lifecycle của publisher.

SubmissionPublisher quản lý buffer cho subscriber và tuân theo demand của từng subscription. Nếu subscriber chậm, buffer của nó có thể đầy; submit có thể phải chờ, còn offer cho phép caller chọn chính sách xử lý khi không thể enqueue. Vì vậy, ví dụ hot multicast vẫn cần capacity và slow-subscriber policy.

### 4.2. Hot không nhất thiết là multicast

Một nguồn hot có thể:

- broadcast cùng item tới mọi subscriber;
- phân phối item giữa các consumer trong một group;
- chỉ cho phép một subscriber;
- gửi theo topic/filter riêng.

Broadcast và competing-consumer là hai semantics khác nhau. Trong broadcast, mỗi subscriber thường cần nhận từng event. Trong competing-consumer, một event thường chỉ được một consumer trong group xử lý. Không nên suy ra semantics chỉ từ việc nguồn là hot.

### 4.3. Không có subscriber thì dữ liệu đi đâu?

Tùy publisher:

- event bị bỏ qua;
- producer vẫn tạo dữ liệu nhưng không lưu;
- dữ liệu được buffer trong memory;
- dữ liệu được ghi vào durable log;
- producer bị backpressure hoặc tạm dừng;
- hệ thống từ chối phát vì không có consumer.

Đây là một phần của data-loss policy và cần được ghi rõ trong contract.

## 5. Warm/shared stream và thời điểm kết nối

Một số thư viện có mô hình trung gian: nguồn được cấu hình như cold nhưng sau khi connect thì chia sẻ một upstream execution cho nhiều subscriber. Các tên thường gặp là connectable, publish, share hoặc refCount.

### 5.1. Connectable source

Connectable source cho phép tách thời điểm tạo pipeline khỏi thời điểm bắt đầu phát:

1. Xây dựng source và các operator.
2. Đăng ký một hoặc nhiều subscriber.
3. Gọi connect để bắt đầu upstream.
4. Các subscriber cùng nhận dữ liệu từ execution được chia sẻ.

Điều này tránh tình huống subscriber đầu tiên khiến nguồn chạy trước khi các subscriber còn lại đăng ký.

### 5.2. Share/refCount

Một operator share/refCount thường kết nối upstream khi subscriber đầu tiên tham gia và có thể disconnect khi subscriber cuối cùng rời đi. Chi tiết về race, reconnect và replay phụ thuộc thư viện.

Nếu subscriber cuối cùng cancel, upstream có thể bị hủy. Subscriber mới tới sau đó có thể khởi động một execution mới, tiếp tục execution cũ hoặc không thể kết nối lại tùy contract.

### 5.3. Warm stream không tự có replay

Chia sẻ một execution chỉ giải quyết câu hỏi “có bao nhiêu upstream đang chạy”. Nó không tự lưu lịch sử. Nếu subscriber đến muộn cần nhận dữ liệu đã phát, cần replay/cache buffer hoặc durable source.

## 6. Replay có hai nghĩa cần tách biệt

Trong thảo luận stream, từ replay thường chỉ hai tình huống khác nhau:

1. **Replay on resubscription:** cùng một consumer đăng ký lại và source chạy lại từ đầu hoặc từ một vị trí được chỉ định.
2. **Replay to late subscriber:** một consumer mới tham gia nguồn đang chạy và nhận lại một phần lịch sử đã phát trước đó.

Cold source thường có khả năng chạy lại khi subscribe lần nữa nếu nguồn có thể đọc lại. Hot source có thể phát lại cho subscriber đến muộn nếu nó giữ buffer hoặc đọc từ log. Hai hành vi không giống nhau.

### 6.1. Replay on resubscription

Ví dụ cold file publisher mở lại file mỗi lần subscribe. Subscriber đầu đọc từ byte đầu; subscriber thứ hai cũng mở file và đọc từ đầu. Đây là một execution mới, không phải publisher giữ lịch sử trong memory.

Với broker, consumer có thể subscribe lại từ offset đã lưu hoặc reset offset về vị trí cũ. Đây là replay có vị trí và retention được quản lý bởi broker.

### 6.2. Replay to late subscriber

Một hot publisher có replay buffer giữ N item gần nhất hoặc giữ dữ liệu trong một khoảng thời gian. Khi subscriber mới tham gia, publisher phát lại phần history còn trong buffer rồi tiếp tục gửi live event.

Ví dụ:

```text
Replay buffer size = 3
History: A, B, C, D, E
Late subscriber joins
Receives: C, D, E, then live F, G, ...
```

Subscriber chỉ nhận được phần lịch sử còn giữ. Nếu cần toàn bộ event từ đầu, buffer giới hạn không đáp ứng được.

### 6.3. Replay không nhất thiết deterministic

Nếu source phụ thuộc vào clock, random, external API, mutable database hoặc side effect, chạy lại có thể tạo kết quả khác. Để replay deterministic, cần lưu input/event, version của logic/schema, ordering và các dữ liệu phụ thuộc cần thiết.

## 7. Cache, replay buffer và durable log

Các cơ chế này có mục tiêu khác nhau:

| Cơ chế | Nơi lưu | Phạm vi lịch sử | Độ bền khi process chết |
|---|---|---|---|
| Không lưu | Không có | Không replay | Không |
| In-memory replay buffer | RAM | Số item hoặc thời gian giới hạn | Thường không |
| Cache/replay operator | RAM hoặc cache backend | Theo policy của thư viện | Phụ thuộc backend |
| File append-only | Local/shared storage | Theo retention và cleanup | Phụ thuộc storage |
| Durable event log/broker | Replicated storage | Theo retention/compaction | Có thể cao nếu cấu hình đúng |
| Database event table | Database | Theo retention/query | Phụ thuộc transaction/backup |

### 7.1. Replay buffer theo kích thước

Giữ N item gần nhất giúp giới hạn memory. Tuy nhiên, nếu payload có kích thước biến động, giới hạn theo item không đảm bảo giới hạn byte. Có thể cần giới hạn cả item count và total bytes.

### 7.2. Replay buffer theo thời gian

Giữ event trong T phút phù hợp với subscriber thường reconnect trong một khoảng thời gian ngắn. Nếu consumer gián đoạn lâu hơn T, nó cần nhận snapshot mới hoặc đọc từ durable source.

### 7.3. Cache và replay khác nhau

Cache thường phục vụ đọc lại kết quả đã tính, có key, TTL và invalidation. Replay buffer giữ một chuỗi event theo thứ tự phát. Một cache chứa “giá trị mới nhất theo key” không thể thay thế event history nếu consumer cần xử lý mọi chuyển đổi trạng thái.

### 7.4. Durable log và offset

Broker log giữ record theo partition và cho consumer đọc từ offset. Consumer group có thể lưu committed offset; khi restart, consumer bắt đầu từ offset đã commit theo semantics của broker. Retention phải đủ dài cho outage, recovery và backfill.

## 8. So sánh hot, cold, shared và replay

| Thuộc tính | Cold | Hot không replay | Shared/warm | Hot có replay |
|---|---|---|---|---|
| Khi nguồn chạy | Thường khi subscribe | Độc lập subscriber | Khi connect hoặc subscriber đầu tiên | Độc lập hoặc khi connect |
| Số upstream execution | Thường một mỗi subscriber | Một nguồn chung | Một nguồn chung trong thời gian share | Một nguồn chung |
| Subscriber đến muộn | Chạy execution mới | Chỉ thấy event mới | Thường chỉ thấy phần live | Nhận history theo policy |
| Chi phí nguồn | Có thể nhân theo subscriber | Chia sẻ | Chia sẻ | Chia sẻ + lưu history |
| Cancel một subscriber | Thường dừng execution của subscriber đó | Không nhất thiết dừng source | Có thể ảnh hưởng refCount | Không nhất thiết dừng source |
| Replay sau process restart | Phải chạy lại source nếu còn | Không có nếu không lưu | Phụ thuộc source | Chỉ bền nếu history durable |
| Ví dụ | Query/file publisher | Live notification | Shared polling | Broker log hoặc replay operator |

Không có hàng nào tự động bảo đảm exactly-once. Replay có thể tạo duplicate; cần offset commit, idempotency hoặc transaction ở sink để quản lý side effect.

## 9. Nhiều subscriber và fan-out

Khi một publisher broadcast tới N subscriber, mỗi event có thể tạo N lần giao nhận:

\\[
DeliveryRate\\approx EventRate\\times N
\\]

Nếu source phát 5.000 event/giây cho 4 subscriber, tổng lượt delivery có thể gần 20.000 item/giây, chưa tính retry hoặc replay.

### 9.1. Cold fan-out

Nếu mỗi subscriber tạo execution riêng, source có thể bị gọi N lần. Với database query hoặc API ngoài, điều này nhân tải và có thể tạo snapshot khác nhau.

### 9.2. Hot multicast

Hot multicast chia sẻ một lần source execution rồi phân phối item tới các subscriber. Nó giảm công việc upstream nhưng mỗi subscriber vẫn có queue/demand riêng hoặc chính sách phân phối riêng.

### 9.3. Một subscriber chậm

Subscriber chậm có thể:

- làm producer bị backpressure nếu nguồn cần bảo đảm mọi subscriber nhận đủ;
- tích queue riêng tới capacity;
- bị drop item;
- chỉ nhận item mới nhất;
- bị ngắt kết nối;
- được chuyển sang durable log để tự bắt kịp.

Không có một chính sách phù hợp cho mọi stream. Telemetry có thể chấp nhận drop hoặc latest-value; ledger/event history thường cần durable retention và replay.

## 10. Backpressure trong cold và hot stream

Backpressure biểu thị demand/capacity và cách producer phản ứng khi consumer không theo kịp. Hot/cold không tự quyết định cơ chế backpressure.

### 10.1. Cold stream

Với cold source, mỗi subscriber có thể có demand riêng. Publisher có thể chỉ đọc nguồn khi có demand, giúp tránh tạo dữ liệu thừa. Tuy nhiên, nếu source là blocking query hoặc file reader, implementation phải phối hợp demand với I/O và cancellation.

### 10.2. Hot stream

Hot producer có thể không thể dừng, ví dụ sensor hoặc callback từ hệ thống ngoài. Khi subscriber chậm, publisher cần buffer, drop, sample, latest, disconnect hoặc ghi vào durable log. Nếu mọi subscriber đều bắt buộc nhận đủ, nguồn phải có khả năng pause hoặc lưu bền dữ liệu.

### 10.3. Multicast với demand không đồng đều

Giả sử subscriber A yêu cầu 100 item nhưng B chỉ yêu cầu 1 item. Publisher multicast cần quyết định:

- chờ B và làm chậm cả nguồn;
- buffer riêng cho B;
- drop cho B khi buffer đầy;
- tách subscriber thành consumer group độc lập trên durable log.

Một shared source không có nghĩa mọi subscriber cùng tiến độ. Hãy xác định slow-consumer policy rõ ràng.

## 11. Ordering và consistency khi replay

Replay phải xác định thứ tự dữ liệu. Với một stream đơn, thứ tự phát có thể được giữ. Với nhiều partition, không nhất thiết tồn tại một total order toàn cục; thường chỉ có ordering trong từng partition/key.

### 11.1. Snapshot rồi stream delta

Một UI hoặc consumer cần trạng thái hiện tại có thể nhận snapshot rồi tiếp tục event mới. Để không mất hoặc áp dụng trùng event giữa hai bước, cần một watermark/version/offset đánh dấu ranh giới snapshot.

Mẫu tổng quát:

1. Chốt snapshot tại version/offset V.
2. Đọc snapshot tương ứng.
3. Subscribe delta từ V+1.
4. Deduplicate hoặc kiểm tra sequence nếu có overlap.

Nếu snapshot và stream không chia sẻ một consistency boundary, có thể có gap hoặc duplicate.

### 11.2. Event time và processing time

Replay có thể chạy nhanh hơn tốc độ ban đầu. Processing time khi replay khác thời điểm event thực sự xảy ra. Nếu logic phụ thuộc event time, hãy dùng timestamp trong event và xử lý watermark/late event nhất quán.

### 11.3. Schema và version logic

Replay dữ liệu cũ qua code mới có thể thay đổi kết quả. Cần schema compatibility, version hóa event và quyết định có migration/reprocessing hay không. Với audit/financial processing, cần lưu version logic hoặc quy tắc tái tính có thể giải thích.

## 12. Replay an toàn và side effect

Replay có thể khiến cùng event đi qua pipeline nhiều lần. Nếu sink tạo side effect không idempotent, một lần replay có thể tạo email, payment hoặc bản ghi trùng.

### 12.1. Identity ổn định

Mỗi event hoặc command cần một identity ổn định, ví dụ eventId, transactionId hoặc source partition + offset. Identity phải giữ nguyên qua retry và replay.

### 12.2. Idempotent sink

Sink có thể:

- upsert theo event/business key;
- lưu inbox/dedup record cùng transaction với business update;
- truyền idempotency key tới API ngoài;
- kiểm tra version/sequence để bỏ event cũ;
- ghi output vào staging rồi commit theo checkpoint.

### 12.3. Exactly-once cần xét toàn pipeline

Broker có thể bảo đảm offset/transaction trong phạm vi của nó, nhưng side effect ở database hoặc HTTP API vẫn có thể lặp nếu không phối hợp. Cần xem source, operator state, checkpoint, sink commit và external side effect như một chuỗi semantics.

### 12.4. Replay có kiểm soát

Trước khi replay:

1. Chọn offset/range và xác nhận retention.
2. Xác định sink có ghi đè, upsert hay tạo side effect mới.
3. Giữ event ID và correlation ID.
4. Chạy thử trên staging hoặc output tách biệt.
5. Giới hạn tốc độ replay để không quá tải dependency.
6. Đối soát số input/output, duplicate và missing record.

## 13. Chọn mô hình theo use case

| Use case | Mô hình thường phù hợp | Lý do |
|---|---|---|
| Đọc file cho từng request độc lập | Cold | Mỗi request có execution riêng |
| Tính toán thuần từ collection | Cold | Có thể chạy lại độc lập |
| Live sensor/notification | Hot | Nguồn phát theo thời gian thực |
| Nhiều dashboard cùng xem một feed | Hot multicast/shared | Chia sẻ source execution |
| Subscriber mới cần vài event gần nhất | Replay buffer | Có history giới hạn |
| Audit/ledger cần đọc lại dài hạn | Durable log/database event history | Retention và offset bền vững |
| API cần kết quả đã tính được cache | Cache | Tránh tính lại, có TTL/invalidation |
| Consumer cần tự bắt kịp sau outage | Durable log + offset | Replay theo vị trí đã lưu |
| Một consumer group chia tải | Competing consumers | Mỗi partition/event được giao theo group semantics |

### 13.1. UI và dashboard

Dashboard thường cần snapshot ban đầu và event live sau đó. Có thể dùng snapshot + delta stream, replay buffer nhỏ hoặc cache latest state. Không nên chỉ dùng hot stream không replay nếu UI mới mở cần trạng thái hiện tại.

### 13.2. Telemetry và metrics

Một số telemetry chấp nhận drop khi subscriber chậm, đặc biệt nếu dữ liệu mới quan trọng hơn lịch sử. Nhưng nếu telemetry dùng cho billing, audit hoặc điều tra sự cố, cần durable retention.

### 13.3. Financial/event processing

Ưu tiên durable log, offset rõ ràng, idempotent sink, checkpoint và reconciliation. Hot in-memory publisher có thể dùng cho notification phụ, nhưng không nên là nơi duy nhất lưu event có yêu cầu không mất.

## 14. Java 17: hot multicast bằng SubmissionPublisher

Ví dụ dưới đây cho thấy một publisher phát event tới subscriber hiện tại. Subscriber đăng ký sau sẽ không nhận lại event đã submit trước đó.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class HotFlowDemo {
    static final class PrintSubscriber
            implements Flow.Subscriber<String> {
        private final String name;

        PrintSubscriber(String name) {
            this.name = name;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE);
        }

        @Override
        public void onNext(String item) {
            System.out.println(name + " received " + item);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println(name + " failed: " + error);
        }

        @Override
        public void onComplete() {
            System.out.println(name + " completed");
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try (SubmissionPublisher<String> publisher =
                     new SubmissionPublisher<>(executor, 32)) {
            publisher.subscribe(new PrintSubscriber("A"));
            publisher.submit("event-1");
            publisher.submit("event-2");

            // B đăng ký sau event-1 và event-2.
            publisher.subscribe(new PrintSubscriber("B"));
            publisher.submit("event-3");
            publisher.close();
        } finally {
            executor.shutdown();
        }
    }
}
```

Output callback có tính bất đồng bộ nên thứ tự dòng log giữa A và B có thể xen kẽ. Về semantics, A được đăng ký trước khi hai event đầu được submit; B đăng ký sau nên không được phát lại hai event đó. Ví dụ tập trung vào subscription timing, không dùng làm benchmark.

## 15. Java 17: thiết kế cold publisher theo subscription

Một cold publisher cần tạo nguồn/cursor mới trong mỗi lần subscribe. Đoạn dưới minh họa ranh giới tạo nguồn; CursorSubscription là adapter do ứng dụng hiện thực theo Flow protocol:

```java
Flow.Publisher<Order> coldOrders =
        subscriber -> {
            OrderCursor cursor;
            try {
                cursor = repository.openCursor();
            } catch (RuntimeException sourceFailure) {
                subscriber.onSubscribe(EmptySubscription.INSTANCE);
                subscriber.onError(sourceFailure);
                return;
            }
            subscriber.onSubscribe(
                    new CursorSubscription<>(subscriber, cursor));
        };

// Hai subscription mở hai cursor độc lập.
coldOrders.subscribe(subscriberA);
coldOrders.subscribe(subscriberB);
```

Một CursorSubscription đúng protocol phải:

- chỉ phát tối đa số item đã được request;
- xử lý request(n) không hợp lệ bằng onError;
- không phát onNext sau onComplete/onError/cancel;
- serialize signal tới một subscriber;
- đóng cursor khi hoàn tất, lỗi hoặc cancel;
- không giữ cursor mở vô hạn khi subscriber không request thêm.

EmptySubscription là một Flow.Subscription no-op do adapter định nghĩa để bảo đảm subscriber nhận onSubscribe trước onError khi không mở được cursor. Đoạn code là wiring minh họa; OrderCursor, CursorSubscription, EmptySubscription và repository là các kiểu của ứng dụng, không thuộc Java chuẩn.

Nếu repository.openCursor tạo snapshot mới mỗi lần gọi, hai subscriber có thể đọc hai snapshot khác nhau. Nếu nghiệp vụ cần cùng một snapshot, phải truyền snapshot/version cố định vào factory.

## 16. Java 17: phân biệt replay bằng offset

Một publisher đọc từ durable log có thể nhận offset bắt đầu cho từng subscriber. Cùng một source có thể phục vụ live tail hoặc replay từ vị trí cũ:

```java
interface EventLog {
    Flow.Publisher<Event> readFrom(long offset);
    long latestOffset();
}

EventLog log = obtainEventLog();

// Consumer mới: chỉ đọc event mới sau offset hiện tại.
long liveStart = log.latestOffset() + 1;
Flow.Publisher<Event> live = log.readFrom(liveStart);

// Consumer phục hồi: đọc lại từ offset đã commit.
long committedOffset = offsetStore.load("billing-consumer");
Flow.Publisher<Event> replay = log.readFrom(committedOffset + 1);
```

EventLog là abstraction của ứng dụng, không phải interface chuẩn của Java Flow. Implementation cần bảo đảm retention, ordering theo partition, quyền truy cập và semantics khi offset đã hết hạn.

### 16.1. Commit offset sau khi sink xử lý

Nếu commit offset trước khi sink ghi thành công, crash có thể làm mất event khi restart. Nếu sink ghi thành công nhưng offset chưa commit, event có thể được replay và cần idempotency. Muốn bảo đảm mạnh hơn, cần transaction phối hợp source offset với sink hoặc inbox/outbox theo hệ thống.

## 17. Kiểm thử và quan sát semantics

Không chỉ kiểm tra item values. Cần kiểm tra số lần source chạy, thời điểm subscription, history nhận được, demand và hành vi khi subscriber chậm.

| Kiểm thử | Điều cần xác minh |
|---|---|
| Hai subscriber cold | Source factory chạy hai lần |
| Hai subscriber hot | Source chỉ chạy một lần, cả hai nhận event live |
| Late subscriber hot | Không nhận event trước subscription nếu không replay |
| Late subscriber replay | Nhận đúng số item/time window được giữ |
| Resubscribe cold | Tạo execution/cursor mới |
| Resubscribe durable log | Bắt đầu từ offset đã chọn |
| Cancel một subscriber | Xác minh có/không ảnh hưởng subscriber khác |
| Slow subscriber | Buffer, drop, pause hoặc disconnect đúng policy |
| Source failure | Terminal error và cleanup đúng |
| Process restart | Chỉ replay được dữ liệu còn retained |
| Duplicate replay | Sink không tạo side effect trùng |
| Snapshot + delta | Không gap hoặc duplicate ngoài policy |

### 17.1. Metric cần theo dõi

- active subscriber count;
- subscription start/cancel/terminal count;
- source execution count;
- item/byte rate vào và ra;
- per-subscriber lag hoặc queue depth;
- replay buffer size/oldest item age;
- dropped item count;
- broker offset lag và retention headroom;
- replay duration và replay throughput;
- duplicate/dedup count;
- source open/close và resource leak.

### 17.2. Cảnh báo

Alert khi subscriber lag tăng liên tục, replay buffer sắp đầy, drop rate vượt ngưỡng, offset lag vượt SLA hoặc retention không đủ cho outage dự kiến. Với in-memory replay, cần cảnh báo rõ rằng process restart có thể xóa lịch sử.

## 18. Bài tập tự thực hành

**Bài 1 — Cold execution.** Một Flow.Publisher mở file mới bên trong mỗi lần subscribe. Hai subscriber đăng ký cùng publisher. Có bao nhiêu file cursor được mở? Khi file thay đổi giữa hai lần đăng ký, hai subscriber có chắc nhận cùng nội dung không?

**Bài 2 — Hot late subscriber.** SubmissionPublisher đã submit A, B, C rồi subscriber mới đăng ký. Sau đó publisher submit D. Subscriber mới được kỳ vọng nhận item nào?

**Bài 3 — Replay terminology.** Giải thích sự khác nhau giữa một cold source chạy lại từ đầu khi resubscribe và một hot source phát lại buffer cho subscriber đến muộn.

**Bài 4 — Shared side effect.** Mỗi lần subscribe gọi API tạo báo cáo. Ba subscriber cùng đăng ký. Rủi ro gì xảy ra nếu source là cold? Khi nào nên share một execution?

**Bài 5 — Slow subscriber.** Hot publisher broadcast cho ba subscriber; hai subscriber nhanh, một subscriber chậm. Nêu bốn chính sách có thể dùng và đánh đổi.

**Bài 6 — Replay retention.** Broker giữ event 48 giờ nhưng consumer outage 60 giờ. Consumer có thể replay đầy đủ không? Cần xử lý ra sao?

**Bài 7 — Offset và side effect.** Consumer ghi database thành công rồi crash trước khi commit offset. Điều gì xảy ra khi restart? Cần cơ chế gì để tránh ghi trùng?

**Bài 8 — Snapshot + delta.** Một dashboard đọc snapshot rồi subscribe live event. Vì sao cần version/offset chung cho snapshot và stream?

**Bài 9 — Chọn mô hình.** Chọn mô hình cho telemetry live, audit ledger và dashboard cần trạng thái hiện tại cùng cập nhật liên tục. Giải thích lựa chọn.

### Gợi ý đáp án

- **Bài 1:** Hai cursor được mở vì factory chạy trong mỗi subscribe. Nếu file thay đổi giữa hai lần mở, hai subscriber có thể đọc nội dung khác nhau.
- **Bài 2:** Subscriber mới chỉ được kỳ vọng nhận D; SubmissionPublisher không replay A, B, C đã submit trước khi subscriber đăng ký.
- **Bài 3:** Cold resubscribe tạo execution nguồn mới; hot late-subscriber replay đọc lại history đã được publisher giữ, rồi tiếp tục nhận live event.
- **Bài 4:** API có thể bị gọi ba lần, tạo ba báo cáo và tăng tải. Share một execution khi các subscriber cần cùng một kết quả/side effect và lifecycle có thể dùng chung.
- **Bài 5:** Backpressure toàn nguồn, buffer riêng, drop/sample/latest, hoặc disconnect/chuyển sang durable log. Chọn theo việc có được phép mất item và khả năng pause nguồn.
- **Bài 6:** Không thể replay đầy đủ từ broker nếu event cũ đã hết retention. Cần backup/archive, snapshot mới hoặc quy trình reconciliation/backfill.
- **Bài 7:** Event có thể được giao lại vì offset chưa commit. Dùng idempotent upsert, inbox/dedup cùng transaction với database update hoặc transaction phối hợp offset và sink.
- **Bài 8:** Version/offset tạo consistent boundary để xác định event nào đã nằm trong snapshot và event nào phải áp dụng sau snapshot, tránh gap/duplicate.
- **Bài 9:** Telemetry live có thể dùng hot stream với drop/latest nếu chấp nhận mất dữ liệu; audit ledger cần durable log và replay theo offset; dashboard cần snapshot + delta hoặc replay buffer/cache có version.

## 19. Tổng kết

Cold, hot, shared và replay mô tả những khía cạnh khác nhau của lifecycle và khả năng đọc lại dữ liệu. Cold thường tạo execution mới cho mỗi subscriber; hot phát độc lập và subscriber đến muộn thường bỏ lỡ lịch sử nếu không có replay; shared/warm chia sẻ upstream execution; replay có thể là chạy lại nguồn khi resubscribe hoặc phát history cho subscriber đến muộn.

Trong **DATAFLOW_PROGRAMMING**, Java Flow API chỉ định nghĩa protocol Publisher/Subscriber/Subscription, không quyết định hot/cold. Hãy đọc contract của publisher và thư viện, xác định multicast hay competing-consumer, buffer/retention, backpressure, cancellation và offset. Với dữ liệu cần phục hồi, dùng durable log/checkpoint và idempotent sink; với live notification hoặc telemetry, chọn drop/buffer/latest theo semantics. Replay phải có identity, ordering, retention và consistency boundary rõ ràng để xử lý lại dữ liệu mà không tạo sai lệch nghiệp vụ.
