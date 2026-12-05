# Phát sự kiện sau commit và giới hạn khi tiến trình dừng

## 1. Mở đầu: database đã lưu, nhưng ai biết cache phải đổi?

Trong chương **Giao dịch** của module **DATA_CACHING**, một thao tác ghi thường phải thực hiện hai việc: **thay đổi nguồn chân lý** (ví dụ bảng `products` trong database) và **thông báo cho các cache** rằng bản sao cũ không còn hợp lệ.

Giả sử dịch vụ catalog nhận yêu cầu giảm giá sản phẩm `P123` từ 500.000 VND xuống 450.000 VND:

1. Database commit giá mới.
2. Ứng dụng phát sự kiện `ProductPriceChanged`.
3. Consumer nhận sự kiện và vô hiệu hóa key tại Redis và các Caffeine local cache.
4. Request tiếp theo nạp snapshot mới.

Nếu bước 2 xảy ra **trước commit**, cache có thể bị xóa rồi nạp lại **giá cũ**; database còn có thể rollback. Nếu bước 2 xảy ra **sau commit**, thứ tự hợp lý hơn nhưng một tình huống vẫn tồn tại: **database đã commit, tiến trình ứng dụng dừng trước khi gửi sự kiện**. Khi đó Redis/Caffeine chưa biết có thay đổi, nên vẫn có thể tiếp tục phục vụ dữ liệu cũ.

Mục tiêu bài học:

1. Hiểu **thời điểm phát sự kiện sau commit** và phân biệt nó với một lời gọi chạy sau câu lệnh `save()` hoặc `flush()`.
2. Nhận diện **cửa sổ mất sự kiện khi tiến trình dừng/crash**, kể cả khi dùng Spring `@TransactionalEventListener(AFTER_COMMIT)`.
3. So sánh callback sau commit, **transactional outbox**, CDC và các cách dự phòng.
4. Thiết kế producer, relay và consumer có retry, idempotency, quan sát được trạng thái.
5. Áp dụng vào invalidation của **Caffeine, Redis, Spring Cache** mà không đánh đồng một cache event với một transaction xuyên hệ thống.
6. Kiểm thử có chủ đích các thời điểm dừng tiến trình, truyền thông điệp trùng, trễ hoặc sai thứ tự.

DATA_CACHING nhằm **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Một cache hit nhanh nhưng trả giá cũ do sự kiện bị mất không đạt mục tiêu đó.

## 2. Ba ranh giới cần phân biệt: ghi DB, commit và công bố event

Các mốc liên quan đến một lệnh cập nhật:

| Mốc | Ý nghĩa | Có thể kết luận gì? |
| --- | --- | --- |
| `repository.save(entity)` | Entity được đưa vào cơ chế persistence của ứng dụng/ORM | **Chưa chắc** SQL đã chạy, càng chưa chắc DB đã commit |
| `flush()` | ORM yêu cầu đồng bộ thay đổi đến DB trong transaction | SQL có thể đã chạy, nhưng transaction vẫn có thể rollback |
| **DB COMMIT thành công** | Nguồn chân lý xác nhận thay đổi theo contract transaction | Thay đổi đã bền theo bảo đảm của DB, nhưng broker/cache chưa chắc nhận tin |
| **Broker chấp nhận event** | Hệ thống vận chuyển xác nhận publish theo cấu hình | Consumer chưa chắc xử lý |
| **Consumer xử lý/ACK event** | Một thành phần đã áp dụng hành động theo contract | Các Caffeine khác, CDN và request đã bắt đầu có thể vẫn còn bản cũ |

Không được nói “sau `save()`” như thể “sau commit”. Trong Spring, transaction thường được hoàn tất **bên ngoài body method được annotate** bởi interceptor. Một callback của transaction nhận thông báo sau commit là một điểm kích hoạt khác với một dòng code đặt ở cuối method.

### Một timeline đúng thứ tự nhưng chưa đủ tin cậy

~~~mermaid
sequenceDiagram
    participant U as Client
    participant W as Write service
    participant D as Database
    participant B as Broker
    participant C as Cache consumer
    U->>W: PATCH giá P123
    W->>D: BEGIN + UPDATE
    D-->>W: UPDATE thành công (chưa commit)
    W->>D: COMMIT
    D-->>W: Commit OK
    W->>B: Publish ProductPriceChanged
    B-->>W: Broker ack
    B->>C: Deliver event
    C->>C: Evict Redis/Caffeine theo phạm vi
    C-->>B: Consumer ack
~~~

Sơ đồ trình bày **đường thành công**. Các đường hỏng và độ bền từng chặng phải được thiết kế riêng. Không thể tự động gom cả DB, broker, Redis và các JVM thành một atomic transaction chỉ vì chúng xuất hiện trong cùng một method Java.

## 3. Sai lầm thứ nhất: phát sự kiện trước commit

Giả sử event được gửi từ giữa transaction:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant B as Consumer
    participant R as Redis
    W->>D: UPDATE giá (chưa COMMIT)
    W->>B: ProductPriceChanged (phát quá sớm)
    B->>R: DEL product:P123
    B->>D: Reload P123
    D-->>B: Giá cũ đã commit
    B->>R: SET giá cũ
    W->>D: COMMIT giá mới
    Note over R: Cache vẫn có giá cũ
~~~

Nếu writer rollback, consumer thậm chí nhận tín hiệu về một thay đổi **không xảy ra**. Redis có thể bị xóa không cần thiết, gây cache miss và tăng tải database. Với consumer chủ động nạp lại, rủi ro còn cao hơn vì dữ liệu cũ được đưa trở lại.

Điều cần làm: event thể hiện **thay đổi nghiệp vụ đã commit**, không phải “người dùng đã gửi command” hoặc “SQL update vừa chạy”. Nếu muốn phát event về một yêu cầu chưa được xử lý, đó phải là **loại event khác** với ngữ nghĩa khác, không được coi là xác nhận nguồn đã đổi.

### Vì sao “gọi publish ở cuối @Transactional method” chưa chắc đúng?

~~~java
@Transactional
public void changePrice(String productId, BigDecimal newPrice) {
    ProductEntity p = repository.findById(productId).orElseThrow();
    p.setPrice(newPrice);
    repository.save(p);
    broker.publish(new ProductPriceChanged(productId));
    // Method body kết thúc, transaction interceptor mới commit.
}
~~~

Đoạn trên có thể publish **trước commit**, bởi transaction do Spring proxy quản lý thường chỉ hoàn tất sau khi body trả về. Transaction commit còn có thể thất bại vì optimistic lock, constraint hoặc lỗi DB. Đừng dựa vào `save()` hoặc `flush()` để kết luận event đã an toàn để phát.

## 4. Giải pháp đầu tiên: đăng ký callback sau commit

Spring cung cấp `@TransactionalEventListener` và `TransactionSynchronization` để gắn logic với các pha transaction.

### 4.1. Spring `@TransactionalEventListener(AFTER_COMMIT)`

~~~java
import java.math.BigDecimal;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductPriceChanged(
    String tenantId, String productId, long revision
) {}

@Service
class ProductCommandService {
    private final ProductRepository products;
    private final ApplicationEventPublisher publisher;

    ProductCommandService(
        ProductRepository products, ApplicationEventPublisher publisher
    ) {
        this.products = products;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, BigDecimal newPrice
    ) {
        ProductEntity p = products.findForUpdate(tenantId, productId)
            .orElseThrow();
        p.changePrice(newPrice);
        products.flush(); // Đảm bảo revision cần phát đã được lấy đúng.

        // Publish một Spring application event trong transaction.
        // Listener AFTER_COMMIT chưa thực hiện tại đây.
        publisher.publishEvent(
            new ProductPriceChanged(tenantId, productId, p.getRevision())
        );
    }
}
~~~

Listener:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class CacheInvalidationEventPublisher {
    private final ExternalEventPublisher broker;

    CacheInvalidationEventPublisher(ExternalEventPublisher broker) {
        this.broker = broker;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductPriceChanged event) {
        broker.publish(event);
    }
}
~~~

`ProductEntity`, `ProductRepository` và `ExternalEventPublisher` là các thành phần minh họa của ứng dụng. `getRevision()` phải trả revision đã được ORM/DB xác nhận phù hợp; với `@Version`, thời điểm revision tăng còn phụ thuộc flush/provider. Tránh tự suy revision từ một timestamp client.

**Hành vi cần hiểu:**

- Khi event được publish **trong transaction đang hoạt động** và transaction đó commit thành công, listener `AFTER_COMMIT` được gọi ở pha tương ứng.
- Nếu transaction rollback, listener chỉ đăng ký `AFTER_COMMIT` **không chạy** cho thay đổi đó.
- Với `@TransactionalEventListener` thông thường, khi **không có transaction**, event không được đưa vào listener trừ khi bật `fallbackExecution = true`; không tùy tiện bật tùy chọn này cho event mang nghĩa “đã commit”.
- Logic publish broker ở listener **không nằm trong cùng atomic transaction với DB**. Commit đã xong trước khi callback publish.
- Đặt `@Async` cho listener có thể giảm thời gian chờ request, nhưng tác vụ chờ trong bộ nhớ executor lại có thể **mất khi process dừng**; nó không giải quyết độ bền sự kiện.

### 4.2. `TransactionSynchronization.afterCommit()`

Nếu không dùng Spring application event:

~~~java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

void registerAfterCommit(Runnable action) {
    if (!TransactionSynchronizationManager.isSynchronizationActive()) {
        throw new IllegalStateException("Transaction synchronization required");
    }

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                action.run();
            }
        }
    );
}
~~~

Đoạn code yêu cầu synchronization đang active; trong ứng dụng cần kiểm soát transaction thực sự đang tồn tại và interceptor đã hoạt động. Đây chỉ là callback **trong process**. Callback có thể được gọi sau commit, nhưng không trở thành một record bền nếu tiến trình dừng.

### 4.3. Lưu ý transaction resource sau commit

Một số tài nguyên transaction có thể còn đang được bind khi callback sau commit chạy, trong khi transaction chính đã hoàn tất. Không nên thực hiện thêm thao tác ghi database tại đây và **giả định nó sẽ được commit** như phần của transaction cũ. Nếu thực sự cần transaction mới cho việc lưu dữ liệu phụ, dùng ranh giới transaction riêng phù hợp (chẳng hạn `REQUIRES_NEW` qua proxy) và kiểm tra semantics; nhưng điều đó vẫn **không làm hai transaction trở thành một atomic unit**.

Trong trường hợp quan trọng, thay vì chèn một transaction thứ hai trong callback, hãy lưu ý định phát event **ngay trong transaction nghiệp vụ** bằng outbox.

## 5. Sai lầm thứ hai: callback chạy sau commit nên không thể mất event

Giả sử code đã dùng `AFTER_COMMIT` đúng:

~~~mermaid
sequenceDiagram
    participant W as Application process
    participant D as Database
    participant B as Message broker
    participant C as Cache
    W->>D: COMMIT Product v11
    D-->>W: Commit OK
    Note over W: Process crash / kill -9 / máy mất nguồn
    Note over W,B: Callback chưa publish event
    Note over B: Không nhận ProductChanged v11
    Note over C: Cache v10 vẫn có thể được dùng
~~~

Khoảng hở `commit DB → publish broker` không được bảo vệ bởi callback. Một process có thể dừng tại đúng điểm đó, hoặc:

- Broker tạm thời không truy cập được sau commit.
- Network timeout khiến producer không biết broker có nhận event hay chưa.
- Callback ném exception khi ghi DB đã được commit, nên không thể rollback thay đổi nghiệp vụ đã hoàn tất.
- Một tác vụ `@Async` chưa được thực thi hoặc đang nằm trong queue bộ nhớ khi service restart.
- Rolling deployment thu hồi pod trong khi callback hoặc publish đang dở.

Vì vậy **“chỉ phát sau commit”** giải quyết điều kiện *không được phát trước khi thay đổi có thật*, **không giải quyết** điều kiện *mọi thay đổi đã commit đều phải có sự kiện được giao đáng tin cậy*.

### 5.1. Ma trận thời điểm tiến trình dừng

| Thời điểm dừng | Trạng thái database | Trạng thái sự kiện | Điều cần có |
| --- | --- | --- | --- |
| Trước DB commit | Transaction rollback hoặc kết quả commit cần xác minh nếu lỗi đúng lúc | Không được công bố event “commit thành công” cho transaction chắc chắn rollback | Transaction đúng, xác minh trạng thái commit khi không rõ |
| DB đã commit, **trước callback** | Thay đổi tồn tại | Callback bị mất trong process | Outbox/CDC hoặc cơ chế phát hiện và bù |
| Callback bắt đầu, broker chưa xác nhận | DB đã commit | Publish có thể thất bại hoặc trạng thái không rõ | Retry có trạng thái bền và event ID |
| Broker đã nhận, producer chưa nhận ACK | DB đã commit | Có thể đã publish; retry có thể gửi trùng | Idempotent consumer và contract retry |
| Broker đã nhận, consumer chưa xử lý | DB đã commit | Event đang chờ; có thể trễ | Durable delivery/offset và giám sát lag |
| Consumer áp dụng cache action, **trước ACK** | DB đã commit | Event có thể bị giao lại | Idempotent handler, thao tác lặp an toàn |
| Consumer ACK trước khi hoàn tất cache action | DB đã commit | Event có nguy cơ bị coi là xử lý xong sai | Chỉ ACK sau khi đã áp dụng theo contract |

Không chỉ lỗi crash: lỗi mạng sau commit cũng gây **outcome không chắc chắn**. Không được giải quyết bằng “nếu timeout thì gửi ngay một sự kiện mới với ID mới”, vì có thể khiến consumer xử lý lặp như hai thay đổi nghiệp vụ độc lập.

## 6. Các mức bảo đảm thường bị nhầm

| Khái niệm | Điều được bảo đảm trong phạm vi hợp đồng | Điều không có nghĩa |
| --- | --- | --- |
| **After-commit callback** | Code được kích hoạt sau commit nếu process/cơ chế callback còn hoạt động | Sự kiện không thể mất khi process crash |
| **Durable outbox** | Ý định phát sự kiện được ghi cùng transaction DB | Broker/consumer đã nhận event ngay thời điểm commit |
| **At-least-once delivery** | Có thể giao lại cho đến khi ghi nhận thành công theo policy | Consumer chỉ xử lý event đúng một lần |
| **Idempotent consumer** | Áp dụng lại cùng event không phá tính đúng đắn | Event tới đúng thứ tự hoặc không đến trễ |
| **Ordered partition** | Thứ tự trong phạm vi partition/stream và điều kiện broker | Thứ tự toàn hệ thống hoặc thứ tự đồng nhất với mọi DB transaction |
| **Atomic conditional cache write** | Một thao tác tại cache kiểm tra điều kiện và ghi cùng nhau | DB + cache + broker được commit nguyên tử |
| **TTL** | Entry không được xem là hợp lệ sau khoảng/hạn policy của tầng | Dữ liệu vẫn đúng trước khi TTL hết |

Một broker có khả năng transaction hoặc “exactly-once processing” trong phạm vi nội bộ của nó **không tự tạo atomic commit giữa RDBMS và broker**. Nếu cùng một service dùng hai hệ lưu trữ riêng, phải chứng minh ranh giới và cơ chế phục hồi, không chỉ dựa vào tên tính năng.

## 7. Transactional outbox: ghi thay đổi và ý định phát sự kiện cùng lúc

**Transactional outbox** là cách phổ biến để thu hẹp khoảng hở mất sự kiện: lưu một bản ghi outbox **trong cùng database transaction** với cập nhật nghiệp vụ. Sau commit, một relay hoặc CDC worker đọc outbox và công bố message đến broker.

### 7.1. Luồng nguyên tử ở nguồn

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database product
    participant O as Outbox table (cùng DB)
    participant R as Outbox relay
    participant B as Broker
    participant C as Cache consumer
    W->>D: BEGIN, UPDATE product -> revision 11
    W->>O: INSERT ProductChanged v11 (cùng transaction)
    W->>D: COMMIT transaction
    D-->>W: Commit OK
    Note over W: Writer có thể crash từ thời điểm này
    R->>O: Đọc bản ghi đã commit, chưa hoàn tất publish
    R->>B: Publish eventId E11
    B-->>R: Ack publish
    R->>O: Ghi nhận publish theo cơ chế relay
    B->>C: Deliver event E11
    C->>C: Invalidate / version check
~~~

Trong DB transaction:

~~~text
COMMIT =
    thay đổi sản phẩm được lưu
    VÀ bản ghi outbox được lưu

ROLLBACK =
    không có thay đổi sản phẩm từ transaction đó
    VÀ không có bản ghi outbox của transaction đó
~~~

Phần này chỉ đúng khi **cả hai bảng** được ghi qua cùng transaction và cùng resource có bảo đảm phù hợp. Nếu outbox đặt ở một database khác nhưng không có giao thức transaction phân tán, ta lại có khoảng hở tương tự.

### 7.2. Event vẫn có thể đến muộn hoặc trùng

Outbox giải quyết tình huống writer crash sau commit vì bản ghi event vẫn tồn tại. Nhưng nếu relay:

1. Gửi event thành công tới broker.
2. Crash trước khi đánh dấu outbox record đã publish.
3. Khởi động lại và gửi cùng record thêm lần nữa.

thì **duplicate delivery** có thể xảy ra. Đây là hành vi phải dự kiến, không phải dấu hiệu outbox “sai”. Consumer cần xử lý idempotent, và relay phải dùng **cùng `eventId`** cho các lần thử gửi cùng một thay đổi.

## 8. Thiết kế bảng outbox và ranh giới transaction trong Spring

### 8.1. DDL minh họa

~~~sql
CREATE TABLE outbox_events (
    event_id             VARCHAR(64) PRIMARY KEY,
    aggregate_type       VARCHAR(80) NOT NULL,
    aggregate_id         VARCHAR(120) NOT NULL,
    tenant_id            VARCHAR(120) NOT NULL,
    aggregate_revision   BIGINT NOT NULL,
    event_type           VARCHAR(120) NOT NULL,
    schema_version       INTEGER NOT NULL,
    payload_json         TEXT NOT NULL,
    created_at           TIMESTAMP NOT NULL,
    publish_status       VARCHAR(24) NOT NULL,
    attempts             INTEGER NOT NULL DEFAULT 0,
    next_attempt_at      TIMESTAMP NULL,
    published_at         TIMESTAMP NULL
);
~~~

DDL chỉ là khung học tập, chưa có index, cơ chế chọn batch, claim/lease, constraint nghiệp vụ, partition, retention và bảo vệ dữ liệu riêng. Trong hệ thật cần hạn chế PII trong payload, dùng loại timestamp có timezone/quy ước UTC rõ ràng và đặt index cho trạng thái/`next_attempt_at` phù hợp.

### 8.2. Spring Boot: update nghiệp vụ và insert outbox cùng transaction

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CatalogCommandService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    CatalogCommandService(
        ProductRepository products, OutboxRepository outbox
    ) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, BigDecimal newPrice
    ) {
        ProductEntity product = products
            .findForUpdate(tenantId, productId)
            .orElseThrow();

        product.changePrice(newPrice);
        products.flush(); // Xác định đúng revision theo ORM/DB.

        String eventId = UUID.randomUUID().toString();
        outbox.save(new OutboxEvent(
            eventId,
            "ProductPriceChanged",
            tenantId,
            productId,
            product.getRevision(),
            1,
            buildPayload(product),
            Instant.now(),
            "PENDING"
        ));

        // Không gửi trực tiếp tới broker từ method này.
        // Commit/rollback áp dụng cho product và outbox cùng nhau.
    }
}
~~~

Đây là skeleton: `ProductEntity`, `ProductRepository`, `OutboxRepository`, `OutboxEvent` và `buildPayload` cần định nghĩa trong ứng dụng; `findForUpdate` phải dùng đúng kiểm soát concurrency theo domain. `flush()` **không phải commit**; nếu commit cuối cùng thất bại, cả thay đổi và outbox record phải rollback.

Nếu có `@Version` trên entity, xác minh thời điểm ORM cập nhật version và cơ chế ghi `aggregateRevision` chính xác. Transaction phải được Spring kích hoạt thực sự (thường qua proxy); self-invocation của method `@Transactional` có thể bỏ qua interceptor trong cấu hình proxy mặc định.

### 8.3. Event contract nên chứa gì?

~~~json
{
  "eventId": "e739117f-b85a-49c4-bd69-b19f87a82a67",
  "eventType": "ProductPriceChanged",
  "schemaVersion": 1,
  "aggregateId": "P123",
  "tenantId": "42",
  "aggregateRevision": 11,
  "committedChange": {
    "priceSegment": "retail",
    "currency": "VND"
  }
}
~~~

Đây là ví dụ payload không chứa giá thật vì consumer chỉ cần biết **key nào bị ảnh hưởng** để invalidation. Nếu chọn cập nhật value trực tiếp từ event, cần schema giá trị mới và kiểm tra thứ tự revision. Các trường `tenantId`, `aggregateId`, `aggregateRevision` cần xuất phát từ nguồn đã xác minh, không mù quáng nhận dữ liệu không đáng tin từ client.

## 9. Outbox relay: phát lại được, nhưng phải xử lý tình huống kết quả không rõ

Relay không nên đọc mọi record và gửi vô hạn không giới hạn. Một luồng hợp lý:

~~~text
loop (được điều phối, có concurrency/rate limit):
    claim batch PENDING/RETRY đã đến hạn
        bằng transaction ngắn, có cơ chế lease/claim timeout
    for event in batch:
        try:
            publish cùng eventId đến broker
            chờ xác nhận publish theo contract
            mark event PUBLISHED (transaction riêng)
        catch error hoặc timeout:
            record attempt/backoff + giữ khả năng retry
    release/expire claim bị bỏ dở để worker khác tiếp tục
~~~

**Không đánh dấu PUBLISHED trước khi broker chấp nhận theo điều kiện cần**, vì nếu relay crash sau khi đánh dấu mà broker chưa nhận, event có thể mất vĩnh viễn.

Ngược lại, nếu broker đã nhận nhưng relay crash trước khi đánh dấu, record sẽ được gửi lại. Vì vậy thiết kế phải ưu tiên **at-least-once + idempotency** hơn giả định “gửi chính xác một lần”.

### 9.1. Nhiều relay cần claim record có phối hợp

Trong PostgreSQL, một worker có thể lấy batch ứng viên bằng `FOR UPDATE SKIP LOCKED` **trong một transaction ngắn**, hoặc dùng một cơ chế claim/lease có trạng thái rõ ràng. Một relay không nên giữ transaction DB mở trong suốt thời gian gọi network tới broker khi thời gian publish có thể dài.

Sau khi claim, cần lưu thông tin owner/lease và cách reclaim record khi process dừng. Việc `SKIP LOCKED` đơn thuần chỉ có hiệu lực trong lúc row lock còn được giữ; **nó không tự là một lease bền** sau transaction commit.

Nếu broker yêu cầu thứ tự event theo từng aggregate, relay phải duy trì/ràng buộc thứ tự publish cho cùng `tenantId + productId` hoặc thiết kế consumer so sánh revision để chống event cũ. Nhiều relay cạnh tranh có thể gửi event v12 trước v11 dù outbox record được commit theo thứ tự.

### 9.2. Backoff, DLQ và retention

Quy định:

- Retry với **exponential backoff + jitter**, deadline, max attempts hoặc chiến lược vận hành rõ.
- Lỗi payload/schema vĩnh viễn phải được **quarantine/DLQ + alert**, không nuốt event và âm thầm đánh dấu thành công.
- Giữ đủ outbox history cho replay/audit trong khoảng cần thiết, có job cleanup an toàn.
- Theo dõi **oldest pending age**, số event chưa publish, retry rate, publish latency và số lease bị thu hồi.
- Có quy trình xử lý khi broker hỏng lâu, kể cả khả năng hệ thống phải giới hạn các cập nhật nghiệp vụ nếu không còn đáp ứng freshness budget.

## 10. CDC: thay relay polling bằng luồng thay đổi đã commit

**Change Data Capture (CDC)** có thể theo dõi transaction log và phát những thay đổi đã commit, ví dụ các insert vào bảng outbox.

~~~text
Writer -> DB transaction:
    UPDATE products
    INSERT outbox_events
    COMMIT

CDC connector -> đọc commit log
             -> phát outbox event
             -> broker
             -> cache consumer
~~~

Lợi ích:

- Không phải tự polling các row liên tục.
- Có khả năng phát hiện commit và replay từ log theo năng lực CDC/retention.
- Vẫn giữ lợi ích “DB update và outbox record cùng transaction”.

Giới hạn:

- CDC connector, offset, replication slot/binlog, log retention và hạ tầng broker phải được vận hành đúng.
- Có thể có snapshot ban đầu, retry, duplicate và lag; consumer vẫn cần idempotency.
- Một thay đổi ở nhiều bảng không tự trở thành **sự kiện nghiệp vụ có ý nghĩa** nếu không có mô hình outbox hoặc transformation rõ.
- Khi connector offline lâu hơn retention, cần recovery/reconciliation; CDC cũng không bảo đảm consumer đã evict mọi tầng trước khi request tiếp theo xảy ra.

Chọn polling relay hay CDC dựa trên khả năng vận hành, throughput, yêu cầu ordering và độ trễ, không chỉ nhãn “real time”.

## 11. Consumer idempotent: nhận lặp không được làm sai dữ liệu

Một outbox/broker đáng tin thường chọn giao **ít nhất một lần**. Consumer phải coi duplicate, event tới muộn và event sai thứ tự là điều bình thường.

### 11.1. Evict có thể idempotent, nhưng chưa đủ về hiệu năng

~~~text
Event E11 tới lần 1 -> DEL product:P123
Event E11 tới lần 2 -> DEL product:P123
~~~

Xóa cùng key hai lần thường không làm nội dung trở nên sai hơn, nhưng có thể khiến một snapshot mới vừa nạp bị xóa thêm lần nữa; một hot key bị miss lặp lại có thể tạo tải database. Nếu consumer xử lý một event sau khi đã áp dụng thành công, có thể dedup theo `eventId` để tránh việc vô ích. Tuy nhiên, không nên ghi nhận “đã xử lý” **trước khi** mọi hành động bắt buộc hoàn tất.

### 11.2. Cập nhật cache từ event phải có revision

~~~text
DB commit order:  Product v11 -> Product v12
Consume order:    Event v12 -> Event v11 -> Event v11 (retry)
~~~

Nếu event mang payload và consumer `SET` vô điều kiện, version 11 có thể đè version 12. Nếu **chỉ evict**, thông điệp cũ đến muộn gây miss không cần thiết, nhưng đọc từ nguồn đúng có thể tái nạp version mới. Cần chọn giữa:

1. **Evict + lazy load**, có bảo vệ đường nạp đối với read–invalidate–put race khi ràng buộc yêu cầu.
2. **Publish có so sánh revision nguyên tử**, từ chối ghi version thấp hơn.
3. **Versioned key/epoch** và một nguồn current revision đáng tin.
4. **Reconciliation** nếu event lag hoặc bản sao có revision không còn hợp lệ.

### 11.3. Dấu vết xử lý không đồng nghĩa revision

- `eventId`: nhận biết một message/thay đổi để dedup và trace.
- `aggregateRevision`: thứ tự các trạng thái hợp lệ **của cùng aggregate**.
- `publishedAt`: thời điểm relay publish, dùng cho metrics; không thay cho thứ tự DB commit.
- `consumerOffset`: vị trí trong stream/partition, không mặc nhiên là version ứng dụng.

Để cập nhật cache nhiều tầng, consumer cần xác minh sự kiện đã được áp dụng tới **đúng phạm vi**, chứ không chỉ ACK broker.

## 12. Caffeine L1, Redis L2: sự kiện đến một nơi chưa xóa mọi bản sao

Hệ thống đọc:

~~~mermaid
flowchart TD
    W["DB COMMIT + outbox"] --> R["Relay / CDC"]
    R --> B["Broker"]
    B --> S["Invalidator Redis L2"]
    B --> F["Fanout đến L1"]
    S --> Redis["Redis shared cache"]
    F --> A["Caffeine pod A"]
    F --> C["Caffeine pod B"]
    F --> D["Caffeine pod C"]
~~~

**Redis** là cache chia sẻ; **Caffeine** giữ object trong bộ nhớ **từng JVM**. Nếu một consumer xóa Redis và Caffeine **trên pod của nó**, các pod khác không tự được xóa.

### 12.1. Consumer group không phải broadcast

Với broker chia event cho các consumer trong cùng group, một event thường đến **một thành viên của group**, không tới mọi API instance. Nếu cần mỗi L1 xóa key:

- Dùng một kênh broadcast/subscription per-node phù hợp, hoặc
- Dùng revision/epoch validation tại đường đọc, hoặc
- Dùng TTL L1 ngắn như cơ chế dự phòng khi nghiệp vụ cho phép stale trong khoảng đó.

Một kênh pub/sub không bền có thể mất event khi node offline. Đừng kết luận “đã phát invalidation” là “mọi Caffeine cache đã sạch”; cần thiết kế reconnect, replay, version hoặc TTL.

### 12.2. Spring Cache abstraction không lo toàn bộ giao dịch

`@Cacheable`, `@CachePut`, `@CacheEvict` cung cấp API thao tác cache, nhưng:

- Chúng không tự tạo outbox khi database commit.
- Chúng không tự bảo đảm **đúng thứ tự DB commit** và các cache writes khi hai request cùng key.
- Chúng không tự phát invalidation đến mọi JVM nếu provider là Caffeine local.
- Nếu application có nhiều CacheManager, phải xác minh key generation, namespace/prefix và provider cụ thể.
- Self-invocation của method dùng proxy annotation có thể bỏ qua interception.

Ví dụ consumer qua Spring `CacheManager`:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;

@Component
class ProductCacheInvalidator {
    private final CacheManager sharedRedisCacheManager;

    ProductCacheInvalidator(CacheManager sharedRedisCacheManager) {
        this.sharedRedisCacheManager = sharedRedisCacheManager;
    }

    void on(ProductPriceChanged event) {
        String logicalKey = "v4:tenant:" + event.tenantId()
            + ":product:" + event.productId();

        Cache cache = sharedRedisCacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Cache not configured");
        }
        cache.evict(logicalKey);
        // L1 trên từng JVM cần fanout hoặc version validation riêng.
    }
}
~~~

Đây là skeleton, không chứa subscription, transaction/outbox relay, retry hay idempotency. `ProductPriceChanged` cần đúng event contract của ứng dụng. Logical key phải **khớp chính xác** key dùng bởi `@Cacheable`. Với Spring Data Redis, physical key có thể được prefix theo cache name; tránh tự ghép một lệnh raw `DEL` trên key đoán mò.

### 12.3. Thứ tự invalidation theo tầng

Nếu Redis đã evict nhưng Caffeine chưa evict, request vẫn có thể hit L1 cũ. Nếu Caffeine đã evict trước nhưng Redis còn cũ, miss L1 có thể nạp lại bản cũ từ Redis. Để đạt độ mới chặt hơn, cần cơ chế version/freshness check, coordination hoặc chấp nhận khoảng stale được định nghĩa rõ; không chỉ tranh luận “nên evict L1 trước hay L2 trước” như thể một thứ tự đơn giản là đủ.

## 13. Race vẫn tồn tại dù event được phát hoàn hảo sau commit

Giả sử:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant D as Database
    participant W as Writer
    participant C as Cache
    A->>C: GET K -> miss
    A->>D: Read product
    D-->>A: Snapshot v10 (trước commit)
    W->>D: COMMIT v11
    W->>C: Invalidate K sau commit
    A->>C: PUT snapshot v10
    Note over C: Bản cũ được điền lại sau khi xóa
~~~

Đây là **read–invalidate–put race**: event delivery hoàn toàn đúng nhưng loader của request trước đó vẫn có thể điền lại snapshot cũ. Lệnh `DEL` không làm dừng mọi loader đang chạy.

Các mức giải pháp:

| Cơ chế | Điều giải quyết | Giới hạn |
| --- | --- | --- |
| TTL ngắn | Giảm thời gian giữ bản cũ trong một số điều kiện | Không chặn stale publish |
| Single-flight cho hot key | Giảm load trùng khi nhiều request miss | Không xác thực snapshot đã mới |
| Revision compare khi ghi cache | Không cho v10 đè v11 nếu v11 vẫn đang tồn tại | Sau `DEL`, key trống nên không còn v11 để so sánh |
| Durable revision watermark/fencing | Chặn publish version thấp hơn revision tối thiểu hợp lệ | Phải kiểm tra và ghi nguyên tử, watermark phải được duy trì đáng tin |
| Versioned key | Loader v10 không ghi vào key v11 | Đường đọc phải biết **current revision** đúng và đủ mới |
| Bypass/revalidate tại điểm quyết định | Tránh phụ thuộc độ trễ event cho invariant quan trọng | Tăng tải nguồn, cần transaction phù hợp |

**Transactional outbox giải quyết ý định phát sự kiện bị mất sau DB commit**, không tự giải quyết read–invalidate–put, replica lag, stale L1, hoặc một consumer ghi version cũ sau version mới. Hãy tách các bất biến này khi thiết kế và kiểm thử.

### DB replica lag

Ngay cả khi consumer nhận event sau commit, nó có thể đọc từ replica chưa áp dụng transaction mới. Nếu chủ động refresh cache từ replica, bản cũ có thể được nạp lại với TTL mới. Cần biết read consistency của đường nạp, so sánh revision tối thiểu hoặc đọc từ primary theo policy khi phải thấy phiên bản vừa commit.

## 14. Các cơ chế dự phòng khi sự kiện chậm hoặc mất

Outbox tăng độ bền ý định phát, nhưng **độ mới tối đa** của hệ thống còn phụ thuộc broker, consumer và các tầng cache.

| Cơ chế | Tác dụng | Đổi lại |
| --- | --- | --- |
| **TTL hữu hạn** | Bản sao không thể được dùng mãi ở tầng đó khi event trễ | Có thể vẫn stale trước TTL; mỗi tầng có thể gia hạn tuổi dữ liệu |
| **Absolute freshness deadline** | Không cấp lại TTL dài cho snapshot đã cũ khi qua Redis → Caffeine | Cần metadata `freshUntil`/`sourceReadAt` đáng tin |
| **Event replay** | Consumer offline có thể bắt kịp thay đổi nếu log còn dữ liệu | Cần durable stream, offset/retention, idempotency |
| **Reconciliation job** | So sánh revision nguồn và cache, tìm sự kiện lỡ | Tốn I/O; cần rate limit và định nghĩa phạm vi |
| **Versioned cache key** | Ngừng dùng namespace phiên bản cũ khi nguồn version mới được biết | Key cũ vẫn tồn tại đến TTL/cleanup và version metadata phải đủ mới |
| **Source check trên request quan trọng** | Đảm bảo một số quyết định không dựa dữ liệu có thể stale | Tăng latency/tải nguồn, cần phương án chịu lỗi |
| **Backpressure/giới hạn nhận ghi** | Tránh tạo thêm thay đổi không thể phản ánh kịp theo hợp đồng | Có thể giảm availability của đường ghi khi hạ tầng event lỗi |

Nếu nghiệp vụ **không cho phép bất kỳ cửa sổ stale nào** sau khi thu hồi quyền, chốt giá, số dư hoặc tồn kho tại điểm quyết định, một luồng invalidation bất đồng bộ thông thường **không đủ**. Cache vẫn có thể phục vụ hiển thị hoặc dữ liệu tham khảo, nhưng quyết định cần cơ chế nhất quán phù hợp tại nguồn chân lý.

## 15. Quan sát được một lần commit đã đi tới đâu?

Không chỉ log “DB OK” hoặc “đã gọi publish” là đủ. Một bản ghi outbox và một event ID cho phép liên kết các mốc quan trọng:

~~~text
t0  DB COMMIT chứa business update + outbox event
t1  Relay thấy/claim event
t2  Broker xác nhận publish
t3  Consumer bắt đầu xử lý
t4  Redis L2 áp dụng invalidation/version
t5  Các L1 liên quan hết phục vụ revision cũ theo policy
t6  Request quan sát bản mới theo phương pháp kiểm chứng
~~~

Các chỉ số:

| Metric | Câu hỏi nó giúp trả lời |
| --- | --- |
| `outbox_pending_total`, `oldest_pending_age` | Có transaction đã commit nhưng event chưa được gửi lâu bất thường? |
| Relay attempt/retry/failure | Broker không sẵn sàng, timeout hay payload sai? |
| `commit_to_publish_latency` p95/p99 | Khoảng từ DB commit đến broker nhận message dài bao lâu? |
| Consumer lag, pending/ack time | Event đã publish nhưng có kẹt xử lý? |
| Duplicate/out-of-order count | Retry và ordering có gây thừa hoặc nguy cơ lùi revision? |
| `invalidation_apply_latency` theo Redis/L1 | Tầng nào cập nhật chậm hoặc bị ngắt kết nối? |
| Cache hit/miss, stampede, DB QPS | Evict sau update có tạo bão miss gây áp lực nguồn không? |
| Stale read/revision mismatch | Request còn nhận bản cũ bao lâu sau commit? |
| Redis memory/eviction, JVM heap/GC | Nạp lại và versioned keys có chiếm dung lượng bất thường? |
| DLQ/replay/reconciliation drift | Có sự kiện không xử lý được hoặc đã mất khỏi retention? |

Không dùng `productId`, email hoặc `eventId` làm label Prometheus có cardinality vô hạn. Đưa ID vào trace/log được bảo vệ và giới hạn truy cập; metrics nên phân nhóm cache name, event type, service, shard, tier hoặc tenant tier.

**Thận trọng với timestamp:** đồng hồ các máy có thể lệch; nên sử dụng cùng mốc thời gian đáng tin và đo thời lượng monotonic tại chặng có thể. Tình trạng mọi L1 đã hết bản cũ không thể suy từ một ACK Redis duy nhất.

## 16. Kiểm thử lỗi dừng tiến trình có chủ đích

Một bài test bình thường “update giá → consumer xóa key” chỉ chứng minh đường thành công. Cần kiểm thử **thời điểm chết tiến trình**:

| Điểm dừng có kiểm soát | Kỳ vọng với callback `AFTER_COMMIT` đơn thuần | Kỳ vọng với outbox đúng |
| --- | --- | --- |
| Trước COMMIT | Không được gửi event xác nhận commit | Update và outbox đều rollback |
| Ngay sau COMMIT, trước listener | **Có thể mất event** | Outbox record vẫn tồn tại để relay tiếp |
| Giữa khi listener publish broker | Có thể không biết broker nhận hay chưa | Relay retry cùng `eventId`; consumer chịu duplicate |
| Relay đã publish nhưng chưa mark PUBLISHED | Không áp dụng cho callback đơn thuần | Sau restart có thể publish lại; idempotency bảo vệ |
| Consumer đã evict nhưng chưa ACK | Tùy broker mà message có thể giao lại | Evict lặp an toàn; không lùi revision |
| Một pod Caffeine offline khi event đến | Pod có thể bỏ lỡ broadcast | Replay/version/TTL xử lý theo hợp đồng |
| DB replica chưa bắt kịp khi consumer refresh | Có thể nạp snapshot cũ | Version check/source policy chặn publish bản lỗi thời |
| Reader đã giữ v10 trước commit v11 | Có thể put v10 sau evict | Vẫn cần watermark/versioned key nếu cấm stale |

### 16.1. Test A: chứng minh callback không durable

~~~text
1. Tạo sản phẩm P123 ở revision 10 và warm cache.
2. Writer commit revision 11.
3. Dùng fault injection dừng process ngay sau COMMIT,
   trước listener AFTER_COMMIT gửi broker.
4. Khởi động lại process.
5. Xác minh không có record bền nào để tự khôi phục event
   nếu hệ thống chỉ dùng callback in-memory.
6. Kiểm tra cache v10 tồn tại tới TTL/reconciliation nếu thiếu cơ chế khác.
~~~

**Mục đích:** test này được kỳ vọng thể hiện một giới hạn thiết kế, không phải một lỗi tình cờ. Nếu không thể tạo hook đúng khoảng hở trong kiểm thử, dùng adapter có điểm fault injection xác định thay cho sleep ngẫu nhiên.

### 16.2. Test B: chứng minh outbox không mất ý định phát

~~~text
1. Begin transaction: update P123 thành v11 + insert outbox E11.
2. Commit.
3. Kill writer trước khi broker.publish được gọi.
4. Khởi động relay độc lập.
5. Assert: E11 vẫn trong DB; relay publish được E11.
6. Assert: consumer xử lý E11; cache được invalidation.
7. Đối chiếu source revision v11 với bản mới khi request đọc lại.
~~~

Lưu ý test phải phân biệt DB commit **thực sự thành công** với trường hợp ứng dụng mất kết nối đúng lúc commit khiến outcome không rõ. Nếu DB đã rollback, không được tự phát event “đã commit”.

### 16.3. Test C: broker nhận rồi relay crash

~~~text
1. Relay gửi E11, broker ACK.
2. Kill relay trước khi mark E11 PUBLISHED.
3. Khởi động relay: E11 được phát lại.
4. Assert: consumer không làm dữ liệu lùi,
   không xử lý side effect nghiệp vụ hai lần.
5. Kiểm tra duplicate metric và trạng thái outbox cuối.
~~~

### 16.4. Test D: fanout và rollback

- Cho ba pod API cùng có `ProductSnapshot v10` ở Caffeine.
- Commit v11 và publish event từ outbox.
- Kiểm tra Redis L2 và cả ba L1 ngừng phục vụ v10 trong giới hạn đã cam kết.
- Cho một pod offline trong lúc broadcast, rồi quay lại: kiểm tra replay, revision hoặc TTL L1.
- Tạo một transaction thay đổi v12 nhưng **rollback**: đảm bảo không có outbox v12 đã commit; consumer không xử lý event “v12 đã có thật”.

Không dùng mock đơn giản thay cho toàn bộ luồng khi cần xác minh thời điểm commit, broker ACK, Redis prefix, Spring proxy, transaction và local cache của nhiều JVM. Test tích hợp bằng các thành phần thực hoặc môi trường mô phỏng đúng semantics cần thiết.

## 17. Bài thực hành: thay callback bằng outbox cho cập nhật giá

Bạn có một dịch vụ thương mại điện tử:

- PostgreSQL lưu giá và `version`; **Caffeine L1** trên sáu instance Spring Boot; **Redis L2** chia sẻ.
- Redis TTL 180 giây; Caffeine TTL 20 giây.
- Giá **hiển thị** được phép cũ tối đa 30 giây theo hợp đồng; **giá chốt đơn** phải xác minh tại nguồn chân lý.
- Code hiện tại gọi `publisher.publishEvent(...)` trong `@Transactional` và dùng `@TransactionalEventListener(AFTER_COMMIT)` để gửi `ProductPriceChanged` sang broker.
- Một lần pod restart sau commit làm giá cũ còn ở cache. Bạn được giao xử lý nguyên nhân gốc, không chỉ hạ TTL xuống vài giây.

### Nhiệm vụ 1: phân tích các khoảng hở

Hãy vẽ timeline gồm `save/flush/commit → callback → publish → broker ack → consumer → Redis/L1 evict`. Đánh dấu những vị trí process dừng có thể làm mất event, làm event gửi trùng, hoặc khiến người dùng vẫn nhận dữ liệu cũ.

### Nhiệm vụ 2: thiết kế transaction và outbox

1. Thêm bảng outbox có `eventId`, `aggregateRevision`, `tenantId`, type, schema, payload và trạng thái gửi.
2. Đảm bảo thay đổi giá **và** insert outbox nằm trong cùng transaction DB, cùng quy tắc rollback.
3. Viết relay chọn batch có giới hạn, có claim/lease, retry/backoff và chỉ đánh dấu publish sau xác nhận broker.
4. Không sinh `eventId` mới mỗi lần relay retry cùng một event.
5. Định nghĩa cách replay/DLQ, retention và dashboard phát hiện event bị kẹt.

### Nhiệm vụ 3: bảo vệ consumer/cache

1. Tính đúng logical key theo tenant, product, nhóm giá, currency và schema version nếu ảnh hưởng value.
2. Xóa Redis L2 qua đúng CacheManager/serializer/prefix; phát fanout hoặc dùng revision validation cho mọi Caffeine L1.
3. Thử event v12 đến trước v11 và event E11 được gửi lặp; không được để giá cache lùi.
4. Thử reader nạp snapshot v10 trước khi writer commit v11 nhưng put sau evict. Đánh giá watermark/versioned key hoặc giới hạn stale.
5. Khi database replica chưa có v11, không publish v10 như một bản mới hợp lệ.

### Nhiệm vụ 4: đánh giá tính đúng đắn và tải hệ thống

Đo các chỉ số trước/sau thay đổi:

| Kết quả cần đo | Đầu ra kỳ vọng |
| --- | --- |
| Process dừng sau commit | Outbox giúp event vẫn phát được sau restart; callback đơn thuần có thể mất |
| Commit → broker publish p95/p99 | Có ngưỡng cảnh báo backlog/relay error |
| Event duplicate/out-of-order | Consumer xử lý idempotent, không regression |
| Commit → L1/L2 hết bản cũ | Phù hợp freshness budget hoặc biết rõ giới hạn còn tồn tại |
| API p95/p99, cache hit ratio, DB QPS | Không tạo stampede quá khả năng nguồn |
| Redis memory, JVM heap/GC | Dung lượng vẫn trong budget và TTL/eviction hợp lệ |
| Giá chốt đơn | Luôn được xác nhận bằng logic giao dịch nguồn, không chỉ cache |

### Câu hỏi tự kiểm tra

1. Vì sao `publishEvent()` bên trong method `@Transactional` không đồng nghĩa phát event sau commit?
2. `@TransactionalEventListener(AFTER_COMMIT)` giải quyết lỗi nào, và **không** giải quyết khoảng hở nào?
3. Nếu process crash sau DB commit trước callback, dữ liệu nào còn lại để worker khác phát event?
4. Vì sao relay có thể gửi trùng cùng `eventId` dù sử dụng outbox đúng?
5. Vì sao `FOR UPDATE SKIP LOCKED` trong một transaction ngắn chưa tự tạo lease bền sau commit?
6. Nếu Redis đã xóa key nhưng một pod Caffeine chưa nhận event, request qua pod đó có thể thấy gì?
7. Vì sao retry event và TTL vẫn không tự loại read–invalidate–put race?
8. Trong nghiệp vụ chốt giá hoặc thu hồi quyền, khi nào phải đọc/kiểm tra nguồn chân lý thay vì trông cậy invalidation?

**Tiêu chí hoàn thành:** bạn phân biệt được **phát sau commit** với **phát bền sau commit**, chỉ ra chính xác cửa sổ process crash giữa DB và broker, tổ chức outbox/relay/retry/idempotency theo một contract kiểm chứng được, rồi đo sự kiện có thật sự làm mất hiệu lực bản cũ ở Redis, Caffeine và các tầng liên quan không. Đó là cách đưa giao dịch và event-driven invalidation vào **DATA_CACHING** mà vẫn cân bằng độ trễ, tải nguồn, tính đúng đắn, độ mới và dung lượng.
