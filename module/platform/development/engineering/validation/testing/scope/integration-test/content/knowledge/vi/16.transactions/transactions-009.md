# Transaction event và thời điểm phát hoặc xử lý sự kiện

## 1. Vấn đề: phát một sự kiện không đồng nghĩa giao dịch đã thành công

Trong chương **Giao dịch** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp chứng minh các hành vi ấy trong CI thay vì chỉ kiểm tra rằng một mock đã được gọi.

Giả sử một API tạo đơn hàng thực hiện:

1. Ghi order vào PostgreSQL.
2. Phát sự kiện `OrderCreated` để cập nhật tồn kho, gửi email hoặc đẩy thông điệp Kafka.
3. Kết thúc giao dịch lưu order.

Câu hỏi quan trọng không chỉ là **“sự kiện có được phát không?”** mà còn là:

- Sự kiện được **công bố trong bộ nhớ ứng dụng** lúc nào?
- Listener bắt đầu xử lý **trước commit, sau commit hay khi rollback**?
- Nếu transaction ghi order rollback, hiệu ứng phụ như gửi email/Kafka có còn xảy ra không?
- Nếu transaction commit thành công nhưng ứng dụng dừng trước khi gửi message, hệ thống có mất sự kiện không?
- Consumer xử lý được event rồi ghi DB thất bại, hoặc ghi DB thành công nhưng chưa ack message, cần ứng xử thế nào?

Một integration test xanh ở từng điểm nối chỉ có giá trị khi **thời điểm xử lý** cũng đúng theo hợp đồng. Chẳng hạn, test thấy Kafka message tồn tại nhưng không kiểm tra rollback có thể bỏ sót lỗi “đơn hàng bị hủy nhưng event `OrderCreated` vẫn được gửi”.

> **Nguyên tắc:** Sự kiện được tạo, được công bố, được gửi ra broker, được consumer nhận và được xử lý bền vững là **những mốc khác nhau**. Đừng dùng bằng chứng của mốc trước để kết luận mốc sau đã xảy ra.

## 2. Năm mốc trong dòng thời gian của một giao dịch

Lấy ví dụ service Spring có `@Transactional`, một repository lưu PostgreSQL và `ApplicationEventPublisher` phát sự kiện nội bộ:

```mermaid
sequenceDiagram
    participant A as API
    participant S as OrderService
    participant DB as PostgreSQL
    participant EP as ApplicationEventPublisher
    participant L as Transactional listener
    A->>S: createOrder(command)
    Note over S,DB: Mở transaction T1
    S->>DB: INSERT order (chưa commit)
    S->>EP: publishEvent(OrderCreated)
    EP-->>L: Đăng ký xử lý theo transaction
    Note over L: Với AFTER_COMMIT, chưa chạy ở thời điểm này
    S->>DB: COMMIT T1
    DB-->>S: Commit thành công
    L->>L: AFTER_COMMIT callback
    S-->>A: Kết thúc lời gọi
```

Sơ đồ là **thứ tự logic** khi dùng transaction đồng bộ, listener `@TransactionalEventListener(phase = AFTER_COMMIT)` và transaction commit thành công. Nó không khẳng định callback luôn chạy trên thread riêng hoặc luôn hoàn tất trước mọi loại HTTP response trong mọi cách cấu hình; async listener, exception handling và event multicaster có thể thay đổi hành vi quan sát.

| Mốc | Điều đã xảy ra | Điều **chưa** được suy ra |
| --- | --- | --- |
| **Tạo event object** | Có dữ liệu `OrderCreated` trong JVM | Chưa có listener nào nhận; chưa commit, chưa gửi broker. |
| **Gọi `publishEvent`** | Event được giao cho cơ chế dispatch của Spring | Không tự đồng nghĩa transaction thành công hoặc Kafka đã nhận. |
| **Commit DB** | Thay đổi trong transaction DB đã được xác nhận commit | Không tự bảo đảm các hiệu ứng ngoài DB đã thực hiện. |
| **Publish message ra broker** | Producer có thể đã nhận xác nhận theo ack/configuration | Chưa chứng minh consumer xử lý hay commit tác dụng phụ. |
| **Consumer hoàn tất nghiệp vụ** | Tác dụng phụ ở hệ đích được quan sát | Chưa chứng minh message không thể được giao lại. |

Phải nói rõ “event” đang là **Spring application event trong cùng process**, **outbox record trong database** hay **message ở Kafka/RabbitMQ**. Cả ba đều có thể biểu diễn `OrderCreated` nhưng tính bền vững và thời điểm xử lý khác nhau.

## 3. Phân biệt `@EventListener` với `@TransactionalEventListener`

### 3.1. `@EventListener`: xử lý khi event được dispatch

Ví dụ:

```java
@Component
class OrderAuditListener {
    @EventListener
    void onOrderCreated(OrderCreated event) {
        auditClient.send(event.orderId());
    }
}
```

Với **ApplicationEventMulticaster mặc định xử lý đồng bộ**, listener được gọi khi `publishEvent` dispatch sự kiện, tức có thể **trước khi transaction chứa lệnh lưu order commit**. Nếu `auditClient.send` gọi hệ thống bên ngoài và DB rollback sau đó, không có cơ chế rollback chung tự động thu hồi request HTTP đã gửi.

Nếu multicaster được cấu hình chạy bất đồng bộ, handler có thể chạy trên thread khác; thời điểm, transaction context và thứ tự xử lý càng cần được xác định rõ. Vì vậy **không nên ngầm coi `@EventListener` là callback sau commit**.

### 3.2. `@TransactionalEventListener`: gắn việc xử lý với pha transaction

Spring cho phép đăng ký listener theo pha transaction:

```java
@Component
class OrderNotificationListener {

    private final NotificationGateway gateway;

    OrderNotificationListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void afterOrderCommit(OrderCreated event) {
        gateway.notifyOrderCreated(event.orderId());
    }
}
```

Trong transaction đồng bộ do Spring quản lý, listener trên được kích hoạt ở **pha sau khi commit thành công**, không phải tại thời điểm gọi `publishEvent`. Điều này tránh gửi thông báo thành công cho một transaction đã rollback.

Tuy nhiên, `AFTER_COMMIT` **không biến lời gọi gateway thành một phần nguyên tử của transaction DB**. Nếu DB commit xong rồi process crash trước khi callback/gateway hoàn tất, không có bảo đảm message sẽ được gửi lại. Đây là giới hạn quan trọng cần kiểm thử và thiết kế bổ sung.

### 3.3. Bảng so sánh bốn pha transaction

| `TransactionPhase` | Thời điểm callback theo transaction | Ứng dụng phù hợp | Điều cần tránh suy luận |
| --- | --- | --- | --- |
| `BEFORE_COMMIT` | Trước nỗ lực commit, khi transaction còn có thể rollback | Kiểm tra hoặc chuẩn bị trạng thái cần nằm trong transaction; có thể gây lỗi làm commit thất bại | Chạy callback không có nghĩa commit chắc chắn thành công. |
| `AFTER_COMMIT` | Sau khi transaction đã commit thành công | Gửi tín hiệu nội bộ/hậu xử lý chỉ nên xảy ra sau commit | Không bảo đảm message ngoài process được gửi bền vững. |
| `AFTER_ROLLBACK` | Khi transaction đã rollback | Dọn tài nguyên ngoài transaction, phát tín hiệu hủy hoặc metric | Không thể dùng nó để “khôi phục” hiệu ứng ngoài đã gửi trước rollback. |
| `AFTER_COMPLETION` | Sau khi transaction hoàn tất, bất kể commit hay rollback | Cleanup, ghi log/metric theo trạng thái tổng quát | Không phải sự kiện chỉ dành cho commit. |

Nếu không chỉ định `phase`, `@TransactionalEventListener` mặc định dùng **`AFTER_COMMIT`**. Trong code nghiệp vụ quan trọng, ghi tường minh `phase = TransactionPhase.AFTER_COMMIT` thường giúp người đọc nhìn ra hợp đồng thời điểm.

### 3.4. `BEFORE_COMMIT` khác với “đã commit”

Giả sử listener trước commit kiểm tra dữ liệu chuẩn bị ghi. Nếu callback hoàn thành, DB **vẫn có thể** từ chối commit do constraint, deadlock, sự cố kết nối hoặc lỗi khác. Do đó, không sử dụng `BEFORE_COMMIT` để gọi một dịch vụ ngoài không thể rollback, rồi tuyên bố đã có bảo đảm “chỉ gửi khi commit thành công”.

`BEFORE_COMMIT` hữu ích khi công việc thuộc **cùng giao dịch** và một lỗi trong đó phải làm transaction thất bại. Khi yêu cầu là thông báo bên ngoài sau khi dữ liệu đã lưu, ưu tiên phân tích `AFTER_COMMIT` hoặc outbox thay vì chọn pha theo cảm tính.

## 4. Điều kiện tiên quyết: có transaction đang hoạt động hay không?

`@TransactionalEventListener` được thiết kế để gắn xử lý với transaction. Trong mô hình transaction đồng bộ thông thường của Spring:

- Khi event được publish **bên trong một transaction đang hoạt động**, listener đăng ký đồng bộ với vòng đời transaction.
- Khi event được publish **ngoài transaction**, mặc định listener **không xử lý** event vì không có transaction phase để liên kết.
- Nếu đặt `fallbackExecution = true`, listener có thể chạy **ngay theo đường dispatch fallback** khi không có transaction, chứ không tự tạo ra một commit giả.

Ví dụ:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
void onOrderCreated(OrderCreated event) {
    // Ngoài transaction: có thể chạy theo fallback khi event được dispatch.
    // Trong transaction: xử lý theo AFTER_COMMIT.
}
```

**Cảnh báo:** bật fallback để “chữa listener không chạy” có thể làm mất hợp đồng “chỉ xử lý sau commit” nếu service thực tế vô tình gọi `publishEvent` ngoài transaction. Khi cần bảo đảm nhất quán, hãy xác nhận điểm publish nằm trong ranh giới transaction mong muốn thay vì bật fallback vô điều kiện.

### 4.1. Ba lý do hay khiến transaction thực tế không tồn tại

1. **Tự gọi method cùng object:** `this.saveOrder()` gọi một method `@Transactional` trong cùng class, bỏ qua Spring proxy ở mô hình proxy-based thông thường; transaction có thể không được mở.
2. **Chạy trên thread khác:** transaction đồng bộ thường gắn vào thread hiện hành; `@Async` hoặc executor không tự mang transaction context sang thread mới.
3. **Dùng sai transaction manager hoặc phạm vi:** hệ thống có nhiều datasource/transaction manager, event được publish trong bối cảnh khác với transaction dữ liệu mong muốn.

Thêm nữa, event có thể được publish sau khi method transaction đã trả về, khi transaction đã kết thúc; listener không thấy transaction đang hoạt động nữa.

Trong Spring Framework 6.1+, `@TransactionalEventListener` cũng có hỗ trợ trường hợp **reactive transaction** khi ngữ cảnh transaction được cung cấp đúng cách theo cơ chế dành cho reactive event (chẳng hạn `TransactionalEventPublisher`). Không được suy rộng hướng dẫn thread-local của imperative transaction sang mọi reactive pipeline; cần đọc đúng phiên bản/framework và thiết kế test tương ứng.

## 5. Tình huống cơ bản: lưu order rồi phát Spring event

Giả định ứng dụng Spring Boot có PostgreSQL, bảng `tx_demo_orders(id UUID PRIMARY KEY, status VARCHAR(20) NOT NULL)` được tạo bằng migration và một transaction manager quản lý datasource đó. Event chỉ chứa ID và dữ liệu bất biến cần thiết; tránh đưa JPA entity đang được quản lý hoặc object mutable vào event rồi phụ thuộc việc truy cập lazy property sau commit.

```java
import java.util.UUID;

public record OrderCreated(UUID orderId) {
}
```

Service:

```java
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void create(UUID id) {
        jdbc.update(
                "insert into tx_demo_orders(id, status) values (?, ?)",
                id, "PENDING"
        );
        events.publishEvent(new OrderCreated(id));
    }

    @Transactional
    public void createThenFail(UUID id) {
        jdbc.update(
                "insert into tx_demo_orders(id, status) values (?, ?)",
                id, "PENDING"
        );
        events.publishEvent(new OrderCreated(id));
        throw new IllegalStateException("Simulated failure before commit");
    }
}
```

Đoạn code giả định Spring tạo `OrderApplicationService` như bean và lời gọi đến method `@Transactional` **đi qua Spring proxy** từ bean khác, không phải self-invocation. `IllegalStateException` là unchecked exception, nên với quy tắc rollback mặc định của Spring, `createThenFail` đánh dấu transaction rollback. Nếu ứng dụng tùy biến `rollbackFor`/`noRollbackFor` hoặc quản lý transaction khác, kết quả phải được kiểm tra theo cấu hình đó.

Các khả năng:

| Hành động | PostgreSQL | Listener `@EventListener` đồng bộ | Listener `AFTER_COMMIT` | Listener `AFTER_ROLLBACK` |
| --- | --- | --- | --- | --- |
| `create(id)` hoàn tất, commit thành công | Có order | Đã có thể chạy lúc publish | Chạy sau commit | Không chạy |
| `createThenFail(id)` ném exception và rollback | Không có order mới | Đã có thể chạy trước rollback | Không chạy | Chạy sau rollback |
| `publishEvent` ngoài transaction | Không xác định bằng event | Có thể chạy khi dispatch | Mặc định không chạy | Mặc định không chạy |

“Có thể chạy” với `@EventListener` vì việc dispatch có thể được cấu hình bất đồng bộ; “chạy” với transactional listener còn phụ thuộc listener được đăng ký đúng, context/transaction phù hợp và các điều kiện thực thi. Bảng diễn tả hợp đồng pha **trong cấu hình Spring thông thường** chứ không bảo đảm external call nào cũng thành công.

### 5.1. Vì sao không nhất thiết nên đưa cả object entity vào event?

`OrderCreated(id)` là thông tin tối thiểu, ổn định. Nếu listener sau commit nhận một JPA entity có lazy association, persistence context có thể đang trong quá trình đóng hoặc tài nguyên transaction không còn bảo đảm cho những truy cập mới. DTO/event có ID, version và các field đã xác định giúp listener có hợp đồng rõ, đồng thời giảm coupling với lifecycle của JPA.

Nếu listener cần đọc dữ liệu sau commit, cân nhắc load lại từ repository trong **transaction đọc mới** hoặc gọi use case truy vấn thích hợp. Đừng dựa vào trạng thái entity được giữ bởi persistence context trong cùng request làm bằng chứng dữ liệu đã lưu bền vững.

## 6. Bẫy sau commit: còn truy cập được tài nguyên không đồng nghĩa ghi sẽ được commit

Tài liệu Spring lưu ý rằng trong các pha `AFTER_COMMIT`, `AFTER_ROLLBACK` và `AFTER_COMPLETION`, transaction đã hoàn tất nhưng một số tài nguyên giao dịch có thể **vẫn được gắn vào thread và còn truy cập được**. Một lời gọi database ở callback có thể vẫn tham gia vào ngữ cảnh tài nguyên vừa kết thúc, và việc ghi mới **không nhất thiết được commit** như người viết mong đợi.

Ví dụ nguy hiểm:

```java
@Component
class OrderAuditListener {

    private final OrderAuditRepository auditRepository;

    OrderAuditListener(OrderAuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void audit(OrderCreated event) {
        // ĐỪNG mặc định rằng save() sẽ mở và commit giao dịch mới.
        auditRepository.save(new OrderAudit(event.orderId()));
    }
}
```

Nếu nghiệp vụ thật sự cần ghi một bản audit **sau khi** transaction order đã commit, sử dụng một transaction mới một cách tường minh ở **bean khác**:

```java
@Service
class AuditWriter {

    private final OrderAuditRepository repository;

    AuditWriter(OrderAuditRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveCommittedOrderAudit(UUID orderId) {
        repository.save(new OrderAudit(orderId));
    }
}

@Component
class CommittedOrderAuditListener {

    private final AuditWriter writer;

    CommittedOrderAuditListener(AuditWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void onCommitted(OrderCreated event) {
        writer.saveCommittedOrderAudit(event.orderId());
    }
}
```

Các class `OrderAuditRepository`, `OrderAudit` và imports của `Propagation` được giả định có sẵn. `REQUIRES_NEW` mở một transaction khác khi được gọi **qua proxy Spring**; đặt method này trong cùng listener rồi gọi `this.saveCommittedOrderAudit(...)` có thể bỏ qua AOP proxy và không có tác dụng mong muốn.

**Nhưng đây vẫn không phải atomicity với order:** order đã commit, còn transaction ghi audit có thể thất bại. Nếu hai record **bắt buộc cùng tồn tại hoặc cùng rollback trong một database**, hãy ghi chúng trong **cùng transaction ban đầu** trước commit, thay vì dùng `AFTER_COMMIT + REQUIRES_NEW`.

## 7. Test tích hợp JUnit/Spring TestContext với PostgreSQL thật

Khi kiểm tra pha transaction, assertion trên mock interaction là chưa đủ cho trạng thái DB. Một ví dụ nên xác minh **cả dữ liệu đã commit/rollback và thời điểm listener được gọi**.

Giả định:

- Ứng dụng Spring Boot có `OrderApplicationService` ở phần trên, `OrderCreated` và migration tạo bảng `tx_demo_orders`.
- Module test gồm JUnit Jupiter, Spring Boot test/JDBC, PostgreSQL JDBC driver, Testcontainers JUnit/PostgreSQL và AssertJ.
- Docker có thể khởi động image PostgreSQL đã chọn; image `postgres:16-alpine` chỉ là baseline minh họa, dự án thật cần quản lý version/digest phù hợp.
- Test không sử dụng `@Transactional` ở method test; transaction cần kiểm tra là transaction của service.

Để quan sát callback mà **không gọi hệ thống ngoài**, tạo một bean probe nhận event theo hai pha:

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderTransactionEventProbe {

    private final Set<UUID> committed = ConcurrentHashMap.newKeySet();
    private final Set<UUID> rolledBack = ConcurrentHashMap.newKeySet();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCommitted(OrderCreated event) {
        committed.add(event.orderId());
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void onRolledBack(OrderCreated event) {
        rolledBack.add(event.orderId());
    }

    public boolean sawCommit(UUID id) {
        return committed.contains(id);
    }

    public boolean sawRollback(UUID id) {
        return rolledBack.contains(id);
    }

    public void forget(UUID id) {
        committed.remove(id);
        rolledBack.remove(id);
    }
}
```

Probe là công cụ quan sát **trong process** phục vụ ví dụ, không phải publisher Kafka hoặc bằng chứng giao nhận message bền vững. Đối với production, có thể đưa probe vào test configuration thay vì quét như bean thường; ở đây class được tách ra để dễ đọc. Dùng ID duy nhất cho mỗi test nên việc giữ một tập nhỏ các marker không làm test phụ thuộc thứ tự; phương thức `forget` giúp cleanup sau mỗi case.

Test:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@Testcontainers
class TransactionEventIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderApplicationService orders;
    @Autowired OrderTransactionEventProbe probe;
    @Autowired JdbcTemplate jdbc;

    @Test
    void afterCommitListenerRunsOnlyForCommittedOrder() {
        UUID id = UUID.randomUUID();
        try {
            // Khi create() trả về bình thường, transaction service đã kết thúc.
            orders.create(id);

            Long count = jdbc.queryForObject(
                    "select count(*) from tx_demo_orders where id = ?",
                    Long.class,
                    id
            );
            assertThat(count).isEqualTo(1L);
            assertThat(probe.sawCommit(id)).isTrue();
            assertThat(probe.sawRollback(id)).isFalse();
        } finally {
            jdbc.update("delete from tx_demo_orders where id = ?", id);
            probe.forget(id);
        }
    }

    @Test
    void rollbackDiscardsOrderAndSuppressesAfterCommit() {
        UUID id = UUID.randomUUID();
        try {
            assertThatThrownBy(() -> orders.createThenFail(id))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessageContaining("Simulated failure");

            Long count = jdbc.queryForObject(
                    "select count(*) from tx_demo_orders where id = ?",
                    Long.class,
                    id
            );
            assertThat(count).isZero();
            assertThat(probe.sawCommit(id)).isFalse();
            assertThat(probe.sawRollback(id)).isTrue();
        } finally {
            jdbc.update("delete from tx_demo_orders where id = ?", id);
            probe.forget(id);
        }
    }
}
```

### 7.1. Bài test thực sự chứng minh điều gì?

Với giả định transaction manager và datasource đã nối đúng, test đầu chứng minh `create(id)` kết thúc bằng dữ liệu có thể đọc từ PostgreSQL sau transaction, đồng thời listener `AFTER_COMMIT` đã quan sát event tương ứng. Test thứ hai chứng minh exception dẫn đến rollback, không còn hàng order và callback `AFTER_COMMIT` không được gọi cho ID đó, trong khi `AFTER_ROLLBACK` được gọi.

Điểm có thể gây nhầm:

- Probe chạy đồng bộ theo transaction lifecycle thông thường. Nếu dùng `@Async` trên listener hoặc gửi message qua broker, thời điểm assertion phải được thiết kế lại với chờ theo điều kiện/timeout hữu hạn.
- Kiểm tra `sawCommit` **không** chứng minh Kafka đã nhận message; nó chỉ chứng minh một listener Spring trong process được kích hoạt ở pha tương ứng.
- `@SpringBootTest` nạp application context nên nếu ứng dụng có dependency Kafka/Redis/HTTP bắt buộc, phải cấp chúng hoặc tách slice/harness phù hợp; chỉ khai báo PostgreSQL container chưa đủ cho mọi ứng dụng.
- Trong dự án thực tế, không nên đưa probe production vào bean graph chỉ để test. Có thể dùng `@TestConfiguration`/`@Import` hoặc một adapter quan sát riêng trong test source set, miễn test vẫn giữ những bean thật ở ranh giới cần kiểm chứng.

### 7.2. Tại sao không gắn `@Transactional` cho các method test?

Spring TestContext thường mở một **test-managed transaction** khi test method được gắn `@Transactional` và rollback nó sau test. Nếu service dùng propagation mặc định `REQUIRED`, transaction service sẽ tham gia transaction của test; khi service trả về, **chưa hề có commit thật**.

Vì thế, test kiểu sau có thể đưa ra kết luận sai:

```java
@Test
@Transactional
void wrongAfterCommitAssertion() {
    orders.create(UUID.randomUUID());
    // Transaction của test chưa commit. AFTER_COMMIT chưa phải chạy.
}
```

Để thực sự kiểm tra commit, các lựa chọn gồm:

1. **Không dùng `@Transactional` ở test method**; gọi service qua Spring proxy để service tự mở/commit transaction, sau đó query DB.
2. Nếu bắt buộc dùng test-managed transaction, điều khiển ranh giới bằng `TestTransaction.flagForCommit()` và `TestTransaction.end()` sau khi đã bảo đảm test có transaction hoạt động. Khi đó cần quản lý fixture/setup/cleanup tương ứng.
3. Với HTTP integration test dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)`, server xử lý request trên thread khác; transaction của test method không tự rollback thao tác phía server. Phải kiểm tra DB sau response và chủ động cleanup dữ liệu.

`@Commit` hoặc `@Rollback(false)` cũng có thể thay mặc định rollback của test-managed transaction, nhưng dễ để lại dữ liệu nếu không có chiến lược cleanup. Không bật chúng hàng loạt chỉ để listener `AFTER_COMMIT` được gọi.

## 8. Bất đồng bộ không thay đổi hợp đồng commit theo phép màu

Nếu listener dùng `@Async`:

```java
@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void notifyAsync(OrderCreated event) {
    notificationGateway.send(event.orderId());
}
```

Với cấu hình hỗ trợ xử lý async, callback được **kích hoạt theo pha** rồi công việc có thể được thực thi trên executor khác. Điều này tạo các đặc điểm:

- Transaction context của thread gốc không được tự động mang sang thread chạy async.
- Test không thể giả định listener hoàn tất ngay khi method service trả về; dùng Awaitility hoặc cơ chế đồng bộ có kiểm soát và ID riêng.
- Nếu công việc async lỗi sau commit, transaction DB **không thể rollback lại** để thu hồi order đã lưu.
- Nếu process dừng trước khi async task được lưu/chạy, event nội bộ có nguy cơ bị mất.

Đặt `@Async` để API trả nhanh không tương đương có **delivery guarantee**. Cần lựa chọn cơ chế bền vững như outbox khi nghiệp vụ yêu cầu event không được mất sau commit.

### 8.1. Test bất đồng bộ bằng điều kiện, không ngủ cố định

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        assertThat(consumerProjectionRepository.existsByOrderId(id))
                .isTrue();
    });
```

Đây là đoạn minh họa giả định sử dụng Awaitility, repository của projection và kịch bản consumer cập nhật một trạng thái có thể quan sát. Điều kiện chờ chứng minh **tác dụng phụ** xuất hiện trong khoảng thời gian cho phép; nó không tự chứng minh không có message duplicate hay mọi tình huống mạng đều thành công.

## 9. Gửi Kafka sau commit: đúng thứ tự nhưng vẫn có “khoảng mất sự kiện”

Mẫu đơn giản thường thấy:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void publishToKafka(OrderCreated event) {
    kafkaTemplate.send(
        "orders.created",
        event.orderId().toString(),
        serialize(event)
    );
}
```

Tình huống bình thường có vẻ hợp lý: DB commit xong mới gửi message. Nhưng phân tích failure timeline cho thấy:

```mermaid
sequenceDiagram
    participant DB as PostgreSQL
    participant S as Order Service
    participant K as Kafka
    S->>DB: Commit order
    DB-->>S: Commit OK
    Note over S: Process có thể crash tại đây
    S->>K: send(OrderCreated)
    K-->>S: Ack theo cấu hình
```

Nếu process crash ở khoảng giữa commit DB và send thành công, **order đã tồn tại nhưng event có thể không được Kafka nhận**. Nếu producer `send` bất đồng bộ, việc method trả về future chỉ chứng minh yêu cầu được đưa vào client, không chứng minh broker đã ack; muốn kiểm tra kết quả send, cần await completion hoặc quan sát broker theo hợp đồng.

Ngay cả khi cấu hình Kafka producer transactions hoặc Spring transaction synchronization, transaction Kafka và transaction PostgreSQL **không mặc nhiên là một distributed atomic transaction**. Có thể xảy ra commit của bên này thành công và bên còn lại thất bại. Muốn đảm bảo atomicity qua hai tài nguyên phải có thiết kế/protocol thực sự hỗ trợ, hoặc dùng một chiến lược thay thế như transactional outbox và chấp nhận cơ chế giao lại.

### 9.1. Vì sao không gửi Kafka trước khi commit?

Nếu gửi trước commit, một consumer có thể nhận event và query order khi order **chưa commit**, hoặc DB có thể rollback sau khi broker đã chấp nhận event. Message đã ra ngoài không tự bị thu hồi khi transaction DB rollback.

| Cách thực hiện | Ưu điểm | Rủi ro chính |
| --- | --- | --- |
| Send ngay trong method `@Transactional` | Code đơn giản, phản hồi sớm của producer | Message có thể ra ngoài trước commit; rollback không thu hồi message. |
| `@TransactionalEventListener(AFTER_COMMIT)` gửi Kafka | Tránh phát message cho transaction rollback theo đường thông thường | Có cửa sổ mất event khi process crash/lỗi send sau commit. |
| Transactional outbox | Order và bản ghi ý định gửi được commit/rollback **cùng một DB transaction** | Publisher có thể gửi lặp; phải retry và consumer idempotent. |

Chọn theo yêu cầu nghiệp vụ thay vì chỉ theo độ ngắn của code.

## 10. Transactional outbox: ghi “ý định phát” cùng giao dịch nghiệp vụ

Khi cần đảm bảo rằng **mỗi order đã commit đều có một event chờ được gửi**, mô hình phổ biến là transactional outbox:

```mermaid
flowchart LR
    API["API request"] --> S["OrderService @Transactional"]
    S --> O[("orders")]
    S --> X[("outbox_events")]
    O --- T["Cùng transaction DB"]
    X --- T
    X --> W["Outbox publisher / worker"]
    W --> K[("Kafka")]
    K --> C["Consumer"]
    C --> P[("Consumer database / projection")]
```

Trong transaction tạo order:

```java
@Transactional
public UUID createOrder(CreateOrderCommand command) {
    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    orderRepository.insert(orderId, command.productId(), "PENDING");

    outboxRepository.insert(
        eventId,
        "OrderCreated",
        orderId.toString(),
        toJson(new OrderCreatedPayload(
                eventId, orderId, command.productId()
        )),
        "PENDING"
    );

    return orderId;
}
```

Đoạn trích là **pseudocode Java theo interface giả định**: `CreateOrderCommand`, các repository, `OrderCreatedPayload` và `toJson` phải được hiện thực; không phải đoạn code hoàn chỉnh có thể biên dịch độc lập. Điều cốt lõi là cả hai insert cùng **một transaction manager và datasource**, không tự mở transaction tách biệt ở repository outbox.

Nếu transaction rollback, cả order lẫn outbox row bị rollback. Nếu commit thành công, outbox row vẫn còn để publisher tiếp tục xử lý, kể cả khi process ứng dụng dừng sau commit.

### 10.1. Publisher không nằm trong giao dịch tạo order

Một worker riêng thực hiện:

1. Đọc/claim một nhóm outbox `PENDING` theo cơ chế khóa/lease phù hợp khi chạy nhiều worker.
2. Gửi message chứa **event ID ổn định** đến broker.
3. Chỉ đánh dấu `SENT` sau khi có bằng chứng gửi thành công theo acknowledgment đã định.
4. Nếu lỗi tạm thời, giữ sự kiện để retry với backoff và giới hạn phù hợp.
5. Khi quá nhiều lần lỗi, tạo cảnh báo, phân loại lỗi vĩnh viễn/đầu độc; không âm thầm bỏ event.

Ví dụ timeline lỗi:

```text
T1: order + outbox event E42 commit trong PostgreSQL.
T2: worker đọc E42 và gửi Kafka thành công.
T3: worker crash trước khi cập nhật trạng thái SENT trong DB.
T4: worker khởi động lại, đọc E42 còn PENDING và gửi lần nữa.
Kết quả: Kafka có thể có hai message mang cùng eventId = E42.
```

Outbox thường cung cấp **at-least-once publication** khi cơ chế retry/liveness hoạt động đúng; **không tự cung cấp exactly-once end-to-end**. Vì vậy cần event ID và consumer idempotent.

### 10.2. Consumer xử lý idempotent trong cùng transaction

Một cách triển khai phổ biến ở consumer:

```text
Given: Kafka message có eventId = E42.
Begin DB transaction:
  INSERT processed_events(event_id=E42) với unique constraint.
  Nếu đã tồn tại -> không thực thi tác dụng phụ lần nữa.
  Nếu insert thành công -> cập nhật projection/tồn kho.
Commit DB transaction.
Sau khi xử lý DB thành công -> commit offset/ack theo cơ chế consumer.
```

Nếu xử lý xong DB nhưng crash trước khi ack Kafka, broker có thể giao lại event; unique constraint trên `event_id` ngăn thực thi trùng tác dụng phụ trong DB **nếu cả việc đánh dấu processed và tác dụng nghiệp vụ được commit cùng transaction**. Khi tác dụng phụ nằm ở dịch vụ HTTP khác, cần idempotency key/hợp đồng riêng với hệ đích.

Không nên viết logic dạng “`if (!exists(eventId)) { doWork(); markProcessed(); }`” mà không tính đến race giữa hai consumer. Unique constraint và transaction phải thật sự bảo vệ việc ghi đồng thời; test cạnh tranh cần được thiết kế riêng.

## 11. Thiết kế test theo từng ranh giới bằng chứng

Một chiến lược tích hợp vững không gom mọi thứ vào một mega-test. Chọn test hẹp cho từng loại tính đúng, rồi có một số component-flow test xuyên qua những điểm nối quan trọng.

| Mục tiêu | Điểm vào và phụ thuộc thật | Assertion thiết yếu |
| --- | --- | --- |
| **Event chỉ xử lý sau commit** | Spring service transaction + PostgreSQL + transaction listener | Commit: DB có order và `AFTER_COMMIT` được gọi; rollback: DB không có order và listener không được gọi. |
| **Rollback kích hoạt callback phù hợp** | Spring transaction manager + PostgreSQL + listener `AFTER_ROLLBACK` | Event đúng ID được callback rollback quan sát, không phải callback commit. |
| **Outbox atomicity** | Service + PostgreSQL thật, schema migration thật | Commit: một order và một outbox row; rollback: không có cả hai. |
| **Outbox publisher** | Outbox DB + Kafka Testcontainers | Message đúng event ID/key/payload được broker nhận; trạng thái xử lý được cập nhật. |
| **Retry sau crash** | Publisher có điểm lỗi được tiêm có kiểm soát | Row chưa đánh dấu `SENT` được thử lại; có thể duplicate cùng event ID. |
| **Consumer idempotency** | Kafka + consumer + DB thật | Gửi event ID hai lần nhưng chỉ có một tác dụng phụ DB. |
| **HTTP component flow** | HTTP → controller → service → DB/outbox | Request hợp lệ trả response theo contract, bản ghi DB/outbox xuất hiện sau request. |

Đừng chỉ kiểm tra `verify(kafkaTemplate).send(...)` rồi kết luận broker đã nhận event. Tương tự, đừng chỉ query outbox row rồi kết luận consumer đã xử lý.

### 11.1. Kiểm tra outbox commit và rollback

Một bài test với PostgreSQL Testcontainers có thể thực hiện:

```text
Test 1: commit thành công
  Given requestId và eventId duy nhất.
  When gọi createOrder() qua bean Spring @Transactional.
  Then từ connection ngoài transaction:
       - orders có đúng một bản ghi của orderId;
       - outbox_events có đúng một row với eventId và aggregateId;
       - cả hai dữ liệu đã đọc được sau service return.

Test 2: rollback trước commit
  Given request/event ID mới và một cơ chế gây lỗi có kiểm soát
        sau cả hai insert nhưng trước commit.
  When gọi use case và bắt exception theo hợp đồng.
  Then orders không có orderId;
       outbox_events không có eventId.
```

Đặc biệt, phải đảm bảo **không có `@Transactional` bao toàn bộ test method và rollback test ở cuối** nếu muốn chứng minh commit của service. Không dùng cùng connection/persistence context để đọc trạng thái trước khi giao dịch kết thúc rồi khẳng định dữ liệu đã bền vững.

### 11.2. Kiểm thử Kafka với container thật

Đối với publisher outbox:

- Khởi chạy PostgreSQL và Kafka theo version/image được quản lý trong CI, cấp JDBC URL/bootstrap servers bằng `@DynamicPropertySource` hoặc cơ chế Spring Boot hỗ trợ tương ứng.
- Chuẩn bị outbox row theo fixture hợp lệ; kích hoạt publisher/worker với timeout hữu hạn.
- Dùng consumer test với group ID riêng, subscribe đúng topic và nhận message theo event ID/key được thử.
- Assert payload/schema version, headers và số event theo yêu cầu; quan sát trạng thái outbox sau ack.
- Kiểm tra case lỗi send và retry, không phụ thuộc thứ tự hoặc message tồn tại từ test khác.

Nếu publisher chạy theo lịch, cần có điểm kích hoạt deterministic hoặc chờ điều kiện với Awaitility; `Thread.sleep(5000)` vừa tốn thời gian vừa dễ flaky. Việc một consumer test nhìn thấy message chứng minh broker đã giao được message trong lần thử, **không** chứng minh không bao giờ mất hoặc trùng message trong mọi lỗi mạng.

## 12. Lỗi thời điểm xử lý thường xuất hiện ở đâu?

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Listener `AFTER_COMMIT` không chạy | Publish ngoài transaction, self-invocation `@Transactional`, listener không được scan, wrong manager, test tự rollback | Xem transaction thực tế, Spring bean wiring, `fallbackExecution` và boundary của test. |
| Email/event được gửi dù DB rollback | Sử dụng `@EventListener` đồng bộ hoặc gửi Kafka trước commit | Đặt lại boundary; thêm test rollback với adapter quan sát được. |
| Listener `AFTER_COMMIT` chạy nhưng bản ghi audit không xuất hiện | Ghi DB sau completion không mở transaction mới | Dùng `REQUIRES_NEW` qua bean proxy, hoặc chuyển ghi vào transaction ban đầu nếu cần atomicity. |
| Order commit nhưng Kafka không có message | Crash hoặc send failure sau commit, không có durable outbox | Thu timeline/producer logs, xem outbox và chính sách retry. |
| Kafka có hai event cùng ID | Retry sau timeout/crash trước `SENT`/ack | Consumer idempotency theo event ID; không dựa vào giả định exactly-once. |
| Consumer xử lý trùng tồn kho | Không lưu processed ID nguyên tử với business change | Unique constraint + cùng DB transaction; test redelivery/cạnh tranh. |
| Test listener commit chỉ fail khi bật `@Transactional` | Test-managed rollback sau test làm `AFTER_COMMIT` không xảy ra | Bỏ transaction trên test hoặc commit có kiểm soát với `TestTransaction`. |
| Listener async chưa hoàn thành khi assertion chạy | Thread/executor khác, eventual processing | Await điều kiện có timeout và correlation ID. |
| DB thành công, downstream API báo lỗi | Hai hệ không chung transaction | Retry/compensation/outbox; mô tả trạng thái partial failure. |
| Sự kiện được nhận nhưng entity không tìm thấy | Message đến trước commit hoặc consumer query khác datasource/replica | Kiểm tra thứ tự publish, DB visibility, replica lag và correlation ID. |

### 12.1. Logging và bằng chứng CI nên giữ gì?

Với một test event/transaction thất bại, cần thông tin:

- `orderId`, `eventId`/correlation ID riêng cho mỗi test.
- Tên test, application commit, transaction manager/profile và database/broker version.
- Timestamps: bắt đầu transaction, gọi `publishEvent`, commit/rollback, gửi broker/ack, consumer nhận và commit.
- Trạng thái DB/outbox đọc **sau** ranh giới transaction, event headers/key có liên quan.
- Exception chain, PostgreSQL/Kafka container logs khi dependency thật gặp lỗi.
- Có thay thế bean nào bằng mock/stub trong test hay không.

Không log JWT, password, khóa API hoặc payload chứa dữ liệu cá nhân. Lưu log/artifact CI có quyền truy cập phù hợp, retention hữu hạn và redaction. Một báo cáo “event timeout” không có event ID/topic/consumer group sẽ khó tái hiện và dễ gây nhầm lỗi startup với lỗi xử lý message.

## 13. Những anti-pattern cần tránh

1. **Đồng nhất `publishEvent` với message durable.** Spring event trong process không phải broker message có retry/persistence.
2. **Gửi hiệu ứng ngoài không thể rollback trong `@EventListener` khi DB chưa commit.** Một transaction thất bại có thể để lại email/payment/event sai.
3. **Cho rằng `AFTER_COMMIT` loại trừ mọi khả năng mất message.** Crash sau commit và trước gửi vẫn tạo khoảng mất nếu không có outbox.
4. **Ghi DB sau `AFTER_COMMIT` mà không có transaction mới.** Tài nguyên cũ có thể còn gắn vào thread nhưng thay đổi mới không được commit.
5. **Bật `fallbackExecution = true` chỉ vì listener không chạy.** Có thể biến điều kiện “sau commit” thành dispatch ngay khi không có transaction.
6. **Test với `@Transactional` + rollback rồi chờ `AFTER_COMMIT`.** Test đang vô tình kiểm tra một transaction không commit.
7. **Gắn `@Async` rồi mặc định transaction context theo sang thread mới.** Thread boundary cần xử lý riêng; side effect lỗi không thể rollback DB đã commit.
8. **Đặt listener chỉ để che lỗi wiring.** Test phải verify bean thật/proxy/transaction manager đúng, không phải mock mọi adapter cho context tải thành công.
9. **Gọi “exactly once” khi chưa test redelivery/race.** Gửi lại message, unique constraint và idempotent business effect là yêu cầu riêng.
10. **Dùng `Thread.sleep` để chứng minh xử lý event.** Chờ theo điều kiện nghiệp vụ, timeout hữu hạn và ID riêng.
11. **Tạo fixture/chung topic không cô lập khi chạy CI song song.** Dùng unique ID, consumer group riêng hoặc isolation phù hợp.
12. **Chỉ assert số method call mock.** Khi cần xác minh transaction, phải quan sát DB đã commit/rollback và broker/consumer thật theo ranh giới đã định.

## 14. Bài tập tình huống

### Tình huống A — Thông báo đơn hàng ma

Một service:

```java
@Transactional
public void createOrder(Command cmd) {
    orderRepository.save(...);
    events.publishEvent(new OrderCreated(...));
    inventoryRepository.reserve(...); // Ném unchecked exception.
}

@EventListener
public void sendEmail(OrderCreated event) {
    mailClient.send(...);
}
```

**Câu hỏi:** vì sao khách nhận email dù database không có order?

**Gợi ý:** listener xử lý ngay tại thời điểm event dispatch (trong cấu hình đồng bộ), trước khi transaction rollback vì reserve lỗi. Đổi sang xử lý sau commit có thể tránh thông báo cho transaction rollback, nhưng nếu email **bắt buộc** phải gửi bền vững sau commit, cần thiết kế outbox/retry thay vì chỉ đổi annotation.

### Tình huống B — Test xanh với rollback nhưng listener không chạy

```java
@Test
@Transactional
void publishesAfterCommit() {
    service.createOrder(...);
    assertThat(probe.sawCommit(id)).isTrue();
}
```

**Câu hỏi:** vì sao assertion có thể fail dù code service đúng?

**Gợi ý:** service có thể tham gia test-managed transaction chưa commit. Mặc định Spring test rollback khi test kết thúc, nên `AFTER_COMMIT` không được kích hoạt. Gọi service trong test **không có transaction của test**, rồi kiểm tra trạng thái DB sau khi service method trả về.

### Tình huống C — Audit row mất sau commit

Listener `AFTER_COMMIT` gọi `auditRepository.save(...)`, log cho thấy không ném exception, nhưng query ngoài transaction không thấy audit row.

**Câu hỏi:** cần xem xét điều gì?

**Gợi ý:** transaction đã kết thúc, tài nguyên cũ có thể còn gắn với thread. Nếu audit là dữ liệu phụ thuộc bắt buộc atomic cùng order, ghi nó trong transaction gốc; nếu là hậu xử lý độc lập, mở transaction mới bằng `REQUIRES_NEW` qua bean/proxy phù hợp và chấp nhận khả năng audit failure riêng.

### Tình huống D — Kafka event mất dù có `AFTER_COMMIT`

Order đã có trong PostgreSQL; listener sau commit chuẩn bị gọi Kafka nhưng container ứng dụng dừng đột ngột. Khi service khởi động lại, không có record nào nói event còn cần gửi.

**Câu hỏi:** sửa bằng cách tăng timeout hay retry listener trong process đã đủ chưa?

**Gợi ý:** chưa. Không có durable intent cho event sau crash. Ghi outbox row cùng DB transaction với order, rồi cho publisher riêng đọc/retry; consumer phải idempotent vì có thể gửi trùng.

### Tình huống E — Consumer nhận cùng event hai lần

Kafka consumer đã cập nhật tồn kho và commit DB, nhưng process crash trước khi ack offset. Sau restart, event được giao lại.

**Gợi ý:** lưu `eventId` vào `processed_events` với unique constraint cùng transaction cập nhật tồn kho; khi message lặp, không cập nhật lần nữa và xử lý ack theo cơ chế consumer. Viết test cố tình gửi hai lần để chứng minh tác dụng phụ nghiệp vụ chỉ xảy ra một lần.

### Bài tập tổng hợp

Thiết kế ba test riêng cho một luồng tạo order có outbox:

1. **Committed order:** tạo order hợp lệ, sau khi transaction kết thúc query thấy đúng một order và một outbox row với `eventId` duy nhất.
2. **Rolled-back order:** gây lỗi có kiểm soát sau hai insert, query từ connection ngoài transaction không thấy order/outbox.
3. **Published and consumed:** bật PostgreSQL + Kafka Testcontainers, cho worker gửi outbox, nhận message, khẳng định key/payload/ID rồi kích hoạt redelivery; assert consumer không tạo tác dụng phụ lần hai.

Ở từng test, ghi rõ **điểm vào**, **transaction manager**, **phụ thuộc thật**, **mốc được quan sát** và **điều chưa được chứng minh**. Không gộp cả ba thành một test dài phụ thuộc thứ tự.

## 15. Checklist trước khi kết luận event flow đúng

- [ ] Đã phân biệt Spring application event, outbox record và broker message.
- [ ] Đã xác định chính xác ranh giới transaction ở service và điểm gọi `publishEvent`.
- [ ] Đã chọn pha `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK` hoặc `AFTER_COMPLETION` theo yêu cầu thực.
- [ ] Đã kiểm tra hành vi publish event khi **không có transaction**; không bật fallback ngoài ý muốn.
- [ ] Đã xử lý self-invocation, thread/async boundary và nhiều transaction manager nếu có.
- [ ] Đã hiểu giới hạn ghi DB sau commit, dùng transaction mới hoặc ghi trong transaction gốc khi phù hợp.
- [ ] Đã có test **commit thành công** và **rollback** với database thật, fixture độc lập.
- [ ] Test không vô tình rollback toàn bộ transaction trước khi listener `AFTER_COMMIT` có cơ hội chạy.
- [ ] Nếu message phải bền vững, đã phân tích crash window và cân nhắc transactional outbox.
- [ ] Nếu dùng Kafka, đã phân biệt producer send, broker ack, consumer processing và offset ack.
- [ ] Nếu có retry/redelivery, consumer bảo vệ idempotency bằng event ID và ràng buộc DB thích hợp.
- [ ] CI có logs/correlation ID, timeout hữu hạn, container/fixture isolation và không lộ secrets.
- [ ] Mọi kết luận chỉ dựa vào các mốc **đã được assertion quan sát thực sự**.

## Kết luận

Trong hệ thống giao dịch, **thời điểm phát và xử lý sự kiện** quyết định tính nhất quán của nghiệp vụ. `publishEvent` chỉ bắt đầu cơ chế dispatch; `@TransactionalEventListener` cho phép chọn pha commit/rollback phù hợp nhưng không tự cung cấp độ bền của message ngoài process. Kiểm thử tích hợp cần xác minh trên PostgreSQL thật rằng dữ liệu được commit hoặc rollback đúng, và listener chỉ chạy ở pha được yêu cầu. Với Kafka hay các hệ ngoài transaction DB, phải xét khoảng mất sự kiện sau commit, retry, outbox và consumer idempotency; không suy ra exactly-once từ một lần test xanh. Khi thiết kế ranh giới test và bằng chứng theo từng mốc, JUnit, Spring TestContext và Testcontainers sẽ giúp bộ test ổn định trong CI và phát hiện các lỗi nhất quán khó thấy ở unit test.
