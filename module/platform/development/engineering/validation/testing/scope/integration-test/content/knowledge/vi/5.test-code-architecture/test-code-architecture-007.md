# Đặt tên để thể hiện điều kiện, tương tác và hành vi mong đợi

## 1. Mục tiêu của bài học

Trong kiểm thử tích hợp, tên test phải trả lời một câu hỏi thực tế: **“Hệ thống ở điều kiện nào, đi qua ranh giới nào và phải cho ra hành vi gì?”** Một tên như `testCreateOrder()` có thể đúng về mặt cú pháp nhưng không cho biết bài test gọi service trực tiếp hay đi qua HTTP, ghi xuống PostgreSQL thật hay mock repository, và kết quả cần kiểm chứng là response, transaction hay một sự kiện Kafka.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài**. Công cụ thực hành gồm **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu** để xây dựng bộ test ổn định trong CI. Đối với chương **Kiến trúc mã kiểm thử**, cách đặt tên là một phần của thiết kế: tên tốt giúp đọc test như một đặc tả, chọn đúng phạm vi khi chạy, phân tích lỗi trong báo cáo và tránh nhầm một bài mock-based test với bài tích hợp thực.

Sau bài học, bạn có thể:

- Chọn tên class, method, `@DisplayName`, fixture và helper theo trách nhiệm rõ ràng.
- Mô tả **điều kiện ban đầu**, **hành động hoặc tương tác tại ranh giới**, **hành vi mong đợi** trong tên.
- Phân biệt tên của test repository, service–transaction, HTTP, Kafka, HTTP dependency và luồng nhiều thành phần.
- Viết tên có nghĩa cho negative case, timeout, retry, idempotency và tình huống bất đồng bộ.
- Áp dụng `@Nested`, `@ParameterizedTest` và tên ca dữ liệu của JUnit Jupiter mà vẫn giữ báo cáo CI dễ đọc.
- Cải thiện tên test cũ mà không làm thay đổi hợp đồng nghiệp vụ hoặc che giấu phạm vi được kiểm chứng.

**Nguyên tắc cốt lõi:** tên là **lời hứa về điều được chứng minh**. Assertions và cấu hình test phải thực sự thực hiện lời hứa đó.

## 2. Vì sao tên test tích hợp cần nhiều thông tin hơn?

Trong unit test, tên `calculateTotal_withDiscount_returnsReducedTotal` thường đã đủ rõ vì ranh giới kiểm tra là một method hoặc class đơn lẻ. Trong integration test, cùng một nghiệp vụ “tạo đơn” có thể có các mục đích hoàn toàn khác nhau:

| Bài test | Điều thực sự được kiểm chứng |
| --- | --- |
| Repository → PostgreSQL | Mapping JPA, SQL, unique constraint |
| Service → transaction → DB/outbox | Hai thao tác ghi cùng commit hoặc rollback |
| HTTP → controller → DB | Routing, JSON validation, response code và dữ liệu đã lưu |
| Outbox → Kafka | Serialization, topic, key, khả năng publish thật |
| Kafka → consumer → DB | Deserialization, listener, xử lý lại event, kết quả được commit |
| Consumer → Inventory HTTP | Method/path/body/header, timeout, lỗi provider, retry policy |
| Full flow | HTTP request dẫn đến trạng thái nghiệp vụ cuối qua nhiều thành phần |

Nếu cả bảy bài đều có tên `shouldCreateOrder()`, báo cáo CI chỉ cho biết chúng thất bại mà không chỉ ra **ranh giới nào** cần điều tra. Ngược lại, `givenOutboxInsertFails_whenCreatingOrder_thenOrderIsRolledBack()` thông báo rõ hoàn cảnh và bất biến quan trọng.

Sơ đồ biểu diễn một tên test giàu ý nghĩa:

```mermaid
flowchart LR
    A["Given: điều kiện và dữ liệu"] --> B["When: hành động / tương tác thật"]
    B --> C["Then: kết quả quan sát được"]
    C --> D["Bằng chứng: DB / HTTP / Kafka / log"]
```

Không cần nhồi mọi công cụ, bảng SQL, tên broker và mọi assertion vào method name. Những chi tiết ổn định của lớp đã được thể hiện ở tên class/nhóm test; method name nên tập trung vào **điều kiện phân biệt ca đó với ca bên cạnh**.

## 3. Công thức đặt tên: điều kiện → tương tác → hành vi

Một quy ước dễ áp dụng trong Java là:

```text
given<Condition>_when<Interaction>_then<ExpectedBehavior>
```

Ví dụ:

```java
@Test
void givenDuplicateExternalId_whenSavingOrder_thenUniqueConstraintRejectsInsert() {
    // Arrange → Act → Assert
}

@Test
void givenOutboxWriteFails_whenCreatingOrder_thenTransactionRollsBack() {
    // Arrange → Act → Assert
}

@Test
void givenInventoryReturns503_whenHandlingOrderCreated_thenRetryIsScheduled() {
    // Arrange → Act → Assert
}
```

Trong tên:

- **Condition** nói rõ trạng thái, điều kiện gây lỗi, dữ liệu biên hoặc phiên bản hợp đồng: `DuplicateExternalId`, `InventoryReturns503`, `LegacyEventWithoutMode`.
- **Interaction** là hành động thực đi qua ranh giới cần kiểm tra: `SavingOrder`, `PostingOrder`, `ConsumingOrderCreated`, `CallingInventory`.
- **ExpectedBehavior** là trạng thái hoặc bất biến có thể đo: `UniqueConstraintRejectsInsert`, `TransactionRollsBack`, `OrderRemainsPending`, `RetryIsScheduled`.

Tên không bắt buộc lúc nào cũng có đủ ba cụm chữ. Khi `@Nested` đã thể hiện điều kiện, method có thể ngắn hơn:

```java
@Nested
@DisplayName("Khi Inventory trả 503")
class InventoryUnavailable {

    @Test
    @DisplayName("lên lịch retry và giữ nguyên idempotency key")
    void schedulesRetryWithOriginalKey() {
        // ...
    }
}
```

Trong báo cáo, kết hợp tên lớp cha và tên method sẽ tạo câu đầy đủ. Quy ước quan trọng hơn là **mỗi cấp phải thêm thông tin mới**, tránh lặp lại cùng một bối cảnh ba lần.

### 3.1. Chọn động từ mô tả kết quả có thể quan sát

Ưu tiên những động từ gắn với bằng chứng kiểm thử:

| Mơ hồ | Rõ hơn | Điều cần assert |
| --- | --- | --- |
| `works` | `persistsPendingOrder` | Có hàng đúng trạng thái trong database |
| `handlesError` | `returns400WithoutPersistingOrder` | HTTP 400 và không có bản ghi ngoài ý muốn |
| `sendsMessage` | `publishesOrderCreatedWithOrderIdAsKey` | Topic, payload và Kafka key |
| `usesTransaction` | `rollsBackOrderWhenOutboxWriteFails` | Không có order/outbox đã commit |
| `retries` | `retries503WithinBudgetAndConfirmsOrder` | Số lần thử trong budget, kết quả cuối |
| `doesNotDuplicate` | `keepsOneReservationEffectOnRedelivery` | Một hiệu ứng giữ hàng cho cùng operation key |
| `isValid` | `rejectsMissingSkuWith400` | HTTP response đúng hợp đồng |

`Should` và `Then` đều là lựa chọn diễn đạt hợp lệ; dự án nên thống nhất một kiểu thay vì tranh luận rằng từ khóa nào duy nhất đúng. Phần quan trọng là kết quả **cụ thể, kiểm chứng được**.

### 3.2. Không đặt tên theo chi tiết implementation không phải contract

Ví dụ `callsRepositorySaveThreeTimes()` thường dễ vỡ khi service được refactor: nghiệp vụ có thể vẫn đúng dù repository call thay đổi. Nếu mục đích là kiểm chứng transaction, tên `persistsOrderAndOutboxAtomically()` bền hơn. Tuy nhiên nếu số lần gọi là một phần hợp đồng đặc thù (ví dụ giới hạn ba lần thử với provider), tên liên quan đến số lần là phù hợp.

Chỉ ghi `WithPostgres`, `WithKafka` vào method name khi cần **phân biệt các phương án thực thi**; thông thường cơ sở hạ tầng nên thể hiện ở tên class hoặc cấu hình suite. Đừng đánh lừa người đọc bằng tên `publishesEventToKafka` trong khi test chỉ `verify(mockPublisher).publish(...)`.

## 4. Chia trách nhiệm đặt tên theo nhiều cấp

Tên không chỉ nằm ở method. Một cấu trúc nhất quán tạo đường dẫn tìm lỗi:

```text
src/test/java/com/example/orders/
  persistence/
    OrderRepositoryIT.java
  service/
    OrderCreationTransactionIT.java
  api/
    CreateOrderHttpIT.java
  messaging/
    OrderCreatedPublisherIT.java
    OrderCreatedConsumerIT.java
  external/
    InventoryHttpClientIT.java
  flow/
    CreateOrderReservationFlowIT.java
  support/
    OrderFixtures.java
    TestInfrastructure.java
    DatabaseAssertions.java
```

| Cấp | Nhiệm vụ của tên | Ví dụ |
| --- | --- | --- |
| **Package** | Phân loại ranh giới hoặc nhiệm vụ | `persistence`, `api`, `messaging`, `external`, `flow` |
| **Class** | Nêu thành phần/chặng chính đang kiểm chứng | `OrderCreationTransactionIT` |
| **`@Nested`** | Nhóm các điều kiện chung | `WhenInventoryUnavailable` |
| **Method** | Nêu điều kiện phân biệt, hành động và outcome | `givenOutboxInsertFails_whenCreatingOrder_thenRollsBackBothWrites` |
| **`@DisplayName`** | Hiển thị câu dễ hiểu trong báo cáo | “Khi ghi outbox thất bại, transaction không lưu đơn” |
| **Fixture/builder** | Nêu dữ liệu nghiệp vụ và biến thể | `pendingOrderWithExternalId(...)` |
| **Helper** | Nêu thao tác hoặc bằng chứng cụ thể | `loadCommittedOrderStatus(...)` |

Hậu tố `IT` chỉ là một **quy ước đặt tên**, chưa tự bảo đảm test được chạy. Maven Surefire/Failsafe, Gradle test task và CI cần được cấu hình khớp với quy ước thực tế. Chẳng hạn, nhiều cấu hình Maven Failsafe nhận `*IT` trong pha integration test, nhưng một Gradle project chưa tạo task riêng sẽ không tự tách integration test chỉ nhờ đổi tên class.

Không nên phân loại theo hạ tầng một cách máy móc. Ví dụ một lớp `OrderCreatedConsumerIT` có thể dùng cả Kafka và PostgreSQL; tên lớp vẫn hướng vào **hành vi chính đang kiểm tra**. Tên `KafkaPostgresWiremockSpringTest.java` liệt kê công cụ nhưng không chỉ ra mục tiêu.

## 5. Ví dụ xuyên suốt: Order → outbox → Kafka → Inventory

Giả sử ứng dụng có luồng sau:

1. `POST /orders` tạo đơn với `externalOrderId`.
2. `OrderService` ghi `orders` và `outbox_events` trong cùng transaction PostgreSQL.
3. Outbox publisher gửi `order.created` lên Kafka.
4. `ReservationConsumer` nhận event, gọi `POST /reservations` đến Inventory.
5. Với kết quả hợp lệ, đơn chuyển sang `CONFIRMED`. Với lỗi tạm thời, workflow có thể retry; với lỗi nghiệp vụ, đơn chuyển `REJECTED`.

```mermaid
flowchart LR
    C[HTTP Client] --> A[Order API]
    A --> S[Order Service]
    S -->|transaction| D[(PostgreSQL orders/outbox)]
    D --> P[Outbox Publisher]
    P --> K[(Kafka)]
    K --> R[Reservation Consumer]
    R --> I[Inventory HTTP]
    R --> D
```

Đây là **domain minh họa**. Tên table, event, trạng thái, endpoint, retry policy và khả năng idempotency cần điều chỉnh theo hệ thống đang phát triển. Tất cả tên dưới đây bám sát cùng domain để người học thấy sự khác nhau giữa các ranh giới.

### 5.1. Repository và ràng buộc database

| Tên thiếu thông tin | Tên thể hiện điều kiện/tương tác/kết quả |
| --- | --- |
| `testSave()` | `givenValidOrder_whenPersistingAndReloading_thenFieldsArePreserved()` |
| `testDuplicate()` | `givenExistingExternalOrderId_whenInsertingAnotherOrder_thenUniqueConstraintRejectsIt()` |
| `testMapping()` | `givenNullOptionalField_whenReloadingEntity_thenDefaultIsAppliedByDomainMapper()` |

Nếu kiểm tra unique constraint của PostgreSQL thật, nên gọi nó là `UniqueConstraint`, không chỉ `ValidationError`. Cần chắc chắn test thực sự flush SQL xuống DB để ràng buộc được đánh giá. Nếu test chỉ kiểm tra validation trước khi gọi repository, tên không được tuyên bố đã kiểm chứng constraint ở database.

Ví dụ JUnit 5 với Spring Data JPA và Testcontainers:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Autowired
    EntityManager entityManager;

    @Test
    @DisplayName("Lưu rồi đọc lại đơn trên PostgreSQL giữ nguyên dữ liệu")
    void givenValidOrder_whenPersistingAndReloading_thenFieldsArePreserved() {
        String externalId = "it-" + UUID.randomUUID();
        Order order = OrderFixtures.pendingOrder(externalId, "BOOK-1", 2);

        orders.saveAndFlush(order);
        entityManager.clear();
        Order reloaded = orders.findByExternalOrderId(externalId)
            .orElseThrow();

        assertThat(reloaded.getSku()).isEqualTo("BOOK-1");
        assertThat(reloaded.getQuantity()).isEqualTo(2);
        assertThat(reloaded.getStatus())
            .isEqualTo(OrderStatus.PENDING_RESERVATION);
    }
}
```

Các import, entity, repository, fixture và schema được lược bỏ vì phụ thuộc dự án. `@DataJpaTest` thường rollback transaction của test sau khi kết thúc; `saveAndFlush()` **không tự chứng minh commit**. Vì thế tên chỉ hứa “lưu và đọc lại mapping”, không hứa “đã commit thành công sau khi response HTTP trả về”.

### 5.2. Service, transaction và outbox

```java
@Test
@DisplayName("Ghi outbox thất bại thì cả order và outbox đều rollback")
void givenOutboxWriteFails_whenCreatingOrder_thenBothWritesRollBack() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeOutboxInsertFailureFor(externalId);

    assertThatThrownBy(() -> orderService.createOrder(
        new CreateOrderCommand(externalId, "BOOK-1", 2)
    )).isInstanceOf(OutboxWriteException.class);

    assertThat(countCommittedOrders(externalId)).isZero();
    assertThat(countCommittedOutboxEvents(externalId)).isZero();
}
```

Đây là test minh họa: `arrangeOutboxInsertFailureFor`, các helper `countCommitted...` và exception cần được hiện thực theo ứng dụng. Nếu test đang mở transaction bao ngoài, hãy tránh dùng rollback do JUnit quản lý làm bằng chứng rollback của service. Khi mục đích là xác minh atomicity của service, bảo đảm service sở hữu transaction và assertions đọc kết quả **sau khi transaction đã hoàn tất** từ kết nối độc lập.

Tên mô tả **bất biến được kiểm chứng**, không chỉ nói “throws exception”. Một test có tên `whenOutboxFails_thenThrowsException` nhưng không kiểm tra dữ liệu còn sót chưa chứng minh được transaction integrity.

### 5.3. HTTP API và JSON validation

```java
@Test
@DisplayName("POST /orders thiếu sku trả 400 và không tạo bản ghi")
void givenMissingSku_whenPostingOrder_thenReturns400WithoutPersistence() {
    String externalId = "it-" + UUID.randomUUID();

    ResponseEntity<String> response = restClient.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .body(Map.of(
            "externalOrderId", externalId,
            "quantity", 2
        ))
        .retrieve()
        .onStatus(
            status -> status.value() == 400,
            (request, result) -> { /* cho phép kiểm tra body lỗi */ }
        )
        .toEntity(String.class);

    assertThat(response.getStatusCode().value()).isEqualTo(400);
    assertThat(countCommittedOrders(externalId)).isZero();
}
```

Đoạn mã là khung minh họa cho `RestClient`: `restClient` phải trỏ tới server thật của `@SpringBootTest(webEnvironment = RANDOM_PORT)`, được cấu hình đúng cách xử lý status lỗi. Một lựa chọn khác là `TestRestTemplate` với phương thức `exchange`. Tên **“POST”** đúng nếu request thực đi qua HTTP server; gọi trực tiếp method controller chỉ kiểm chứng một ranh giới hẹp hơn.

Đặt tên `Returns400WithoutPersistence` chỉ khi test kiểm tra **cả hai phần**. Nếu chỉ assert status code, tên hợp lý hơn là `givenMissingSku_whenPostingOrder_thenReturns400()`.

### 5.4. Kafka, consumer và kết quả bất đồng bộ

| Phạm vi | Tên test phù hợp | Bằng chứng |
| --- | --- | --- |
| Producer → broker | `givenCommittedOutboxEvent_whenPublishing_thenKafkaMessageContainsOrderId()` | Consumer test đọc payload thực từ broker |
| Consumer → database | `givenLegacyOrderEvent_whenConsuming_thenOrderStatusIsUpdated()` | DB cuối cùng có trạng thái theo hợp đồng |
| Xử lý lặp | `givenSameEventTwice_whenConsuming_thenReservationEffectIsNotDuplicated()` | Có bằng chứng idempotency từ provider/effect ledger |
| Retry | `givenInventory503Then200_whenConsuming_thenOrderEventuallyConfirms()` | Trạng thái cuối, retry count/key phù hợp |

Với luồng bất đồng bộ, dùng Awaitility để chờ một điều kiện có thể quan sát:

```java
@Test
@DisplayName("Inventory hồi phục sau 503: đơn cuối cùng được CONFIRMED")
void givenInventory503Then200_whenConsuming_thenOrderEventuallyConfirms() {
    String key = "it-" + UUID.randomUUID();
    UUID orderId = createPendingOrder(key);
    arrangeInventoryResponds503Then200();

    publishOrderCreatedEvent(orderId);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            assertThat(loadCommittedOrderStatus(orderId))
                .isEqualTo(OrderStatus.CONFIRMED)
        );
}
```

Code minh họa cần helper và consumer/broker test thật; timeout tùy CI. **Không đặt tên `ExactlyOnce` chỉ vì một test nhận được event một lần.** Kafka có thể redeliver và API bên ngoài có thể thực hiện side effect trước khi client nhận response. Nếu tên hứa `ReservationEffectIsNotDuplicated`, test phải kiểm tra **hiệu ứng nghiệp vụ**, không chỉ đếm request HTTP.

## 6. Một bảng quy tắc tên theo ranh giới

Những ví dụ sau thể hiện cùng công thức ở nhiều mức:

| Ranh giới | Given | When | Then | Tên gợi ý |
| --- | --- | --- | --- | --- |
| JPA → DB | Đã có external ID | Ghi order trùng | Unique constraint từ chối | `givenExistingExternalId_whenSavingDuplicateOrder_thenDatabaseRejectsInsert` |
| Service → DB/outbox | Ghi outbox lỗi | Tạo order | Toàn transaction rollback | `givenOutboxFailure_whenCreatingOrder_thenTransactionRollsBack` |
| API → DB | Thiếu SKU | POST order | Trả 400, không lưu | `givenMissingSku_whenPostingOrder_thenReturns400WithoutSaving` |
| Kafka producer | Outbox đã commit | Publish event | Topic/key đúng | `givenCommittedOutbox_whenPublishing_thenMessageUsesOrderIdKey` |
| Kafka consumer | Event legacy | Consume event | Áp default đúng | `givenLegacyEvent_whenConsuming_thenAppliesDefaultMode` |
| HTTP client | Inventory 503 | Reserve inventory | Lên lịch retry | `givenInventory503_whenReserving_thenSchedulesRetry` |
| HTTP client | 200 + body sai | Parse reservation | Không ghi thành công | `givenMalformedSuccessBody_whenReserving_thenDoesNotConfirmOrder` |
| Full flow | Inventory trả reserved | POST order | Order cuối cùng confirmed | `givenInventoryAcceptsReservation_whenPostingOrder_thenEventuallyConfirmsOrder` |

Sự khác nhau quan trọng nằm ở **điểm quan sát**. Một test `OrderRepositoryIT` chỉ thấy bảng `orders`; nó không nên mang tên “`EventIsPublishedToKafka`” nếu không hề khởi tạo broker. Ngược lại, test toàn luồng có thể đặt outcome lớn như `EventuallyConfirmsOrder` nếu thực sự đi qua các thành phần liên quan.

## 7. Dùng JUnit 5 để tên hiển thị dễ đọc mà code vẫn dễ bảo trì

### 7.1. `@DisplayName`: tiếng Việt trong báo cáo, tên Java thống nhất

Tên method Java là định danh cho lập trình viên, IDE và công cụ chọn test; `@DisplayName` là nhãn hiển thị trong JUnit test tree và báo cáo tương thích.

```java
@Test
@DisplayName("Khi event bị phát lại, không tạo thêm giữ hàng")
void givenDuplicateOrderCreated_whenConsuming_thenReservationIsIdempotent() {
    // ...
}
```

Phương án phù hợp cho dự án nhiều ngôn ngữ: giữ tên Java dùng tiếng Anh theo `lowerCamelCase`, phần `@DisplayName` bằng tiếng Việt để người học và người đọc CI hiểu dễ hơn. Nếu đội đã thống nhất chỉ dùng tiếng Anh, có thể áp dụng toàn bộ bằng tiếng Anh. Tính nhất quán và khả năng tìm kiếm quan trọng hơn lựa chọn ngôn ngữ.

Đừng để `@DisplayName("should work")` trong khi tên method rất cụ thể. Hai nhãn nên cùng mô tả một hành vi, không tạo hai đặc tả mâu thuẫn.

### 7.2. `@Nested`: nhóm theo điều kiện, giảm lặp

```java
@DisplayName("ReservationConsumer với Inventory HTTP")
class ReservationConsumerIT {

    @Nested
    @DisplayName("Khi Inventory phản hồi thành công")
    class InventorySuccess {

        @Test
        @DisplayName("ghi trạng thái CONFIRMED sau khi response hợp lệ")
        void confirmsOrderAfterValidResponse() {
            // ...
        }
    }

    @Nested
    @DisplayName("Khi Inventory tạm thời không sẵn sàng")
    class InventoryUnavailable {

        @Test
        @DisplayName("lên lịch retry sau HTTP 503")
        void schedulesRetryAfter503() {
            // ...
        }

        @Test
        @DisplayName("giữ nguyên idempotency key khi gọi lại")
        void preservesIdempotencyKeyAcrossAttempts() {
            // ...
        }
    }
}
```

Khi dùng `@Nested`, các lớp bên trong phải là loại JUnit Jupiter hỗ trợ (thông dụng là non-static inner class). Trong ví dụ, **hai test retry khác nhau** kiểm tra hai hành vi khác nhau. Nếu chúng bắt buộc dùng cùng một setup phức tạp, có thể trích helper `arrangeInventoryUnavailable()`, nhưng tránh tạo một khối fixture global với nhiều side effect không rõ.

Các annotation kiểm thử Spring/Testcontainers nên đặt tại cấp phù hợp với vòng đời context và container của dự án. Ví dụ `@Nested` trên chỉ minh họa tổ chức tên, chưa có đầy đủ infrastructure để chạy.

### 7.3. `@ParameterizedTest`: tên phải chứa dữ liệu ca

```java
@ParameterizedTest(
    name = "[{index}] quantity={0} -> HTTP {1}, không lưu order"
)
@CsvSource({
    "0, 400",
    "-1, 400",
    "-100, 400"
})
void givenNonPositiveQuantity_whenPostingOrder_thenRejectsWithoutPersistence(
    int quantity,
    int expectedStatus
) {
    String key = "it-" + UUID.randomUUID();
    ResponseEntity<String> response = postOrder(key, "BOOK-1", quantity);

    assertThat(response.getStatusCode().value())
        .isEqualTo(expectedStatus);
    assertThat(countCommittedOrders(key)).isZero();
}
```

Tên method nêu **quy tắc chung**; `name` trong `@ParameterizedTest` đưa giá trị `quantity` của từng ca vào báo cáo. Khi dùng `@MethodSource` với object phức tạp, có thể đưa một trường `caseName` hoặc `Named.of(...)`/argument set theo phiên bản JUnit đang dùng để báo cáo không chỉ hiện `Payload@3f05`. Không nên gộp các case có kỳ vọng khác hẳn nhau vào cùng một parameterized test chỉ để giảm số method.

Thí dụ với nhiều status:

```java
@ParameterizedTest(name = "[{index}] {0}: kỳ vọng {2}")
@MethodSource("inventoryErrorCases")
void givenInventoryError_whenHandlingEvent_thenAppliesPolicy(
    String caseName,
    int httpStatus,
    String expectedPolicy
) {
    // Chỉ gộp ca khi cùng cấu trúc setup và assertion.
}

static Stream<Arguments> inventoryErrorCases() {
    return Stream.of(
        Arguments.of("Inventory 503", 503, "RETRY_SCHEDULED"),
        Arguments.of("Inventory 409 hết hàng", 409, "REJECTED")
    );
}
```

Đoạn thứ hai mang tính **cấu trúc**: nếu chỉ truyền `caseName` mà không dùng `httpStatus` để stub và `expectedPolicy` để assert thì chưa phải test hoàn chỉnh. Không để một parameterized test trở thành nơi chứa nhiều nhánh `if(status == ...)` khó đọc.

### 7.4. `@DisplayNameGeneration` chỉ là trợ giúp trình bày

JUnit Jupiter có các bộ sinh tên như `DisplayNameGenerator.ReplaceUnderscores`. Ví dụ method `given_inventory_503_when_reserving_then_retries` có thể hiển thị khoảng trắng thay dấu gạch dưới. Đây chỉ là lựa chọn hiển thị; nó **không thay thế việc viết tên rõ hành vi** và không tự thêm điều kiện hay expected result còn thiếu.

## 8. Đặt tên cho lỗi, retry và trạng thái chưa chắc chắn

Kiểm thử tích hợp thường dễ thất bại ở nhánh lỗi. Vì vậy tên phải tách riêng **lỗi đầu vào**, **hành vi phục hồi** và **bằng chứng**.

| Điều kiện | Tên nên chọn | Vì sao |
| --- | --- | --- |
| Inventory 503 rồi 200 | `given503Then200_whenReserving_thenEventuallyConfirmsOrder` | Diễn tả trạng thái cuối sau retry |
| 503 liên tục vượt budget | `givenPersistent503_whenReserving_thenStopsRetryingAtConfiguredLimit` | Bảo đảm không retry vô hạn |
| Timeout sau side effect | `givenResponseLostAfterReservation_whenRetrying_thenReusesIdempotencyKey` | Chỉ hứa kiểm chứng key; không khẳng định exactly-once nếu không đo effect |
| JSON body sai | `givenMalformedInventoryBody_whenParsing_thenRejectsResponseWithoutConfirmingOrder` | Kết quả protocol và bất biến trạng thái |
| Duplicate Kafka event | `givenDuplicateEvent_whenConsuming_thenKeepsSingleReservationEffect` | Kiểm chứng idempotency nghiệp vụ |
| Event không tương thích | `givenUnknownEventVersion_whenConsuming_thenRoutesToDeadLetter` | Chỉ đúng nếu contract quy định DLQ |
| DB outbox insert lỗi | `givenOutboxConstraintViolation_whenCreatingOrder_thenRollsBackOrder` | Chứng minh atomicity |
| Consumer lag | `givenConsumerPaused_whenPublishing_thenOrderRemainsPendingUntilConsumed` | Không giả định message đã xử lý ngay |

**Đặc biệt với timeout:** khi client hết thời gian chờ, provider có thể đã thực hiện xong thao tác. Tên `givenTimeout_whenReserving_thenNoReservationExists` có thể **sai về mặt hợp đồng**. Nếu chưa có giao thức query status/idempotency, chỉ có thể hứa điều ứng dụng thật sự quan sát được: trạng thái pending/retry, key nhất quán, không xác nhận thành công sai.

**Đặc biệt với Kafka:** consumer test có thể thấy event nhiều lần, và thứ tự chỉ được bảo đảm trong một số điều kiện như cùng partition. Tên `messagesAreProcessedInGlobalOrder` không phù hợp nếu không có một cơ chế thứ tự toàn cục được thiết kế và kiểm chứng. Cần viết rõ điều kiện `sameAggregateKey`, partition và tiêu chí nếu thứ tự là một hợp đồng.

## 9. Tên test phải khớp fixture, action và assertion

Đặt tên đúng là một phép kiểm tra thiết kế **Arrange–Act–Assert**:

```java
@Test
void givenInventoryReturns503_whenConsuming_thenRetryIsScheduled() {
    // Arrange: phải stub 503 và tạo event/order độc lập.
    // Act: phải đi qua đường consume thực thuộc phạm vi test.
    // Assert: phải có bằng chứng retry được lên lịch/commit.
}
```

Nếu `Arrange` dùng `new InventoryClientMock()`, thì test có thể phù hợp cho unit test retry policy nhưng **không tự chứng minh** HTTP client thực xử lý 503. Nếu `Act` chỉ gọi repository trực tiếp, test không chứng minh consumer đã đọc message Kafka. Nếu `Assert` chỉ xác nhận mock được gọi, tên `RetryIsScheduled` chưa được chứng minh.

Cách rà soát tên theo một checklist ngắn:

1. **Given:** dữ liệu và lỗi có được dựng rõ trong fixture/stub không?
2. **When:** test thực sự kích hoạt đúng boundary được nêu trong tên không?
3. **Then:** có assertion kiểm tra kết quả được nêu không, từ nguồn quan sát phù hợp không?
4. **Scope:** nếu tên nói database/Kafka/HTTP thật thì test có chạy đúng hạ tầng đó không?
5. **Timing:** với bất đồng bộ, test chờ điều kiện rồi mới assert hay dựa vào sleep?

Một test có nhiều assertions vẫn có thể hợp lý khi chúng cùng chứng minh **một bất biến nghiệp vụ**. Ví dụ “tạo đơn thành công ghi cả order và outbox” cần kiểm tra hai bảng. Nhưng nếu test vừa kiểm tra HTTP validation, vừa kiểm tra schema migration, vừa kiểm tra consumer retry, nên cân nhắc tách thành các test có mục tiêu rõ hơn.

## 10. Đặt tên fixture và helper sao cho không che giấu điều kiện

Code test dễ khó hiểu nếu fixture có tên `createDefaultData()`, `setupEverything()` hoặc `validRequest()` nhưng bên trong tạo nhiều bản ghi và gửi nhiều event.

Ví dụ tốt hơn:

```java
Order pendingOrderWithExternalId(String externalId);
CreateOrderRequest validCreateOrderRequest(String externalId);
OrderCreatedEvent legacyOrderCreatedEvent(UUID orderId);
OrderCreatedEvent orderCreatedEventWithMode(UUID orderId, String mode);
void inventoryResponds503Then200For(String orderKey);
void publishOrderCreatedAndAwaitConsumerReady(UUID orderId);
OrderStatus loadCommittedOrderStatus(UUID orderId);
long countOutboxEventsForOrder(UUID orderId);
```

Các hàm trên là **ví dụ về tên**, không phải chữ ký chuẩn của thư viện. Cách đặt tên có ích vì:

- `pendingOrderWithExternalId` mô tả trạng thái và dữ liệu đặc trưng, thay vì “valid data” mơ hồ.
- `inventoryResponds503Then200For` thể hiện logic stub theo từng lần thử.
- `loadCommittedOrderStatus` nhắc người đọc rằng test không chỉ đọc entity cache trong transaction hiện tại.
- `legacyOrderCreatedEvent` phân biệt payload cũ với payload hiện tại khi test backward compatibility.

Ưu tiên fixture **tạo dữ liệu**, helper **hành động** và assertion helper **quan sát**. Tránh helper `createAndVerifyOrder()` vừa chuẩn bị, vừa thực thi, vừa assert vì nó làm lu mờ ba phần Given–When–Then, khiến tên test không còn đáng tin.

### 10.1. Tên dữ liệu riêng cho mỗi lần chạy

Trong integration test chạy song song, nên sinh external ID riêng:

```java
String externalOrderId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + externalOrderId;
```

Phân biệt rõ:

- **Test case name**: nhãn logic cố định, ví dụ `givenInventory503Then200...`.
- **Business key**: định danh dữ liệu riêng cho lần chạy, ví dụ `it-order-...`.
- **Correlation ID/event ID**: khóa dùng để truy vết request, outbox, Kafka, retry.

Không tạo một class/method name mới bằng UUID sau mỗi lần chạy: IDE, CI và lịch sử flaky sẽ khó nhóm ca cùng mục tiêu. Ngược lại, không dùng `order-1` cố định làm khóa dữ liệu nếu các bài có khả năng chạy đồng thời trên cùng DB/broker.

## 11. Đặt tên để CI báo lỗi có thể hành động

Một báo cáo như sau gần như không có ích:

```text
FAILED: OrderTest.test1
FAILED: OrderTest.test2
```

Một báo cáo tốt hơn:

```text
FAILED: OrderCreationTransactionIT
  Ghi outbox thất bại thì cả order và outbox đều rollback

FAILED: ReservationConsumerIT
  Khi Inventory trả 503 > lên lịch retry và giữ nguyên idempotency key
```

Chỉ từ tên, người trực CI đã biết kiểm tra database transaction hay retry tại consumer. Tuy nhiên tên không thay thế thông tin lỗi cụ thể. Khi test fail nên đính kèm:

- `externalOrderId`, `eventId` và `orderId` cần thiết cho việc truy vết.
- Đường đi bị lỗi: HTTP status/body đã được sanitize, topic, partition/offset nếu có.
- Trạng thái DB đã commit, retry count, next retry time và kết quả cuối.
- Tên profile/config dùng trong integration test, thời gian chờ đã cấu hình.

Không in secrets, authorization header, password database hoặc dữ liệu khách hàng thật vào report. Tên test nên ổn định, còn dữ liệu runtime thuộc message assertion, log chẩn đoán và test artifacts.

### 11.1. Tên và nhãn phải phản ánh cách lọc chạy test

Ví dụ:

```java
@Tag("integration")
@Tag("messaging")
class OrderCreatedConsumerIT {
    // ...
}
```

`@Tag` giúp build/CI lọc nhóm test, nhưng chỉ khi runner thực sự cấu hình filter. Tên `*IT` và tag `integration` là những quy ước bổ trợ nhau. **Không lạm dụng tag trong tên method**: `testIntegrationKafkaRetry503Slow` ít rõ nghĩa hơn `givenInventory503_whenConsuming_thenSchedulesRetry`.

Một test chậm nên có **lý do chậm** được thể hiện trong phạm vi hoặc báo cáo nếu cần, nhưng không đặt tên dựa vào số giây CI thường mất. Timing là đặc tính thay đổi theo môi trường; outcome nghiệp vụ mới là phần bền vững.

## 12. Đặt tên cho kiểm thử tham số và dữ liệu biên

Khi chỉ thay đổi một thuộc tính đầu vào nhưng hành vi giống nhau, parameterized test hữu ích:

| Nhóm | Tên method | Tên ca dữ liệu |
| --- | --- | --- |
| Quantity không hợp lệ | `givenNonPositiveQuantity_whenPostingOrder_thenReturns400` | `quantity=0`, `quantity=-1` |
| Event cũ/new | `givenSupportedEventVersion_whenConsuming_thenDeserializesSuccessfully` | `version=v1`, `version=v2` |
| Lỗi HTTP tạm thời | `givenRetryableStatus_whenReserving_thenSchedulesRetry` | `502`, `503`, `504` (nếu cùng policy) |
| JSON sai | `givenInvalidInventoryResponse_whenParsing_thenRejectsPayload` | `empty body`, `missing reservationId`, `invalid enum` |

Nếu kết quả khác nhau, ví dụ 409 → `REJECTED` và 503 → `RETRY_SCHEDULED`, có thể dùng parameterized test chỉ khi tên ca và assertion cho từng policy vẫn rõ; nếu không, tách hai method để tránh tên chung quá mơ hồ.

### Lỗi thường gặp ở parameterized test

```text
Sai hoặc khó đọc:
  testErrors(0)
  testErrors(1)
  testErrors(2)

Rõ hơn:
  quantity=0 -> HTTP 400, không lưu order
  quantity=-1 -> HTTP 400, không lưu order
  quantity=-100 -> HTTP 400, không lưu order
```

Đừng để vị trí `index=2` là manh mối duy nhất để biết case nào hỏng. Giá trị tham số có ý nghĩa nên xuất hiện trong `@ParameterizedTest(name = ...)` hoặc `Arguments` được đặt tên.

## 13. Tránh những kiểu đặt tên làm người đọc hiểu sai

| Tên ban đầu | Vấn đề | Cải tiến có thể dùng |
| --- | --- | --- |
| `test1`, `test2` | Không mô tả hành vi | Dùng Given–When–Then |
| `shouldWork` | Không xác định thành công là gì | `thenOrderIsPersistedAndOutboxIsWritten` |
| `integrationTest` | Không nói boundary | `CreateOrderHttpIT` + outcome cụ thể |
| `testRepository` | Không nói constraint/mapping nào | `givenDuplicateKey_whenSaving_thenConstraintRejects` |
| `testApiSuccess` | Bỏ qua điều kiện | `givenValidPayload_whenPostingOrder_thenReturns202` |
| `testErrorHandling` | Không xác định loại lỗi/hành vi | `givenInventory503_whenReserving_thenSchedulesRetry` |
| `thenEverythingIsCorrect` | Không thể kiểm chứng | Tách các bất biến cụ thể |
| `whenPostingOrder_thenKafkaConsumedExactlyOnce` | Hứa quá mức nếu không chứng minh delivery/side effect | `thenOrderEventuallyConfirms` hoặc một test idempotency riêng |
| `givenMockKafka_whenPublishing_thenKafkaWorks` | Mock không chứng minh broker hoạt động | Đặt lại scope hoặc chạy Kafka thật |
| `shouldNotThrow` | Không bảo đảm outcome | `thenPersistsReservationAndAcknowledgesEvent` nếu có assertions |

**Bẫy “tên đúng nhưng test sai”:** không nên chỉ đổi `test1()` thành `givenOutboxFails_whenSaving_thenRollsBack()` nếu test vẫn chỉ gọi mock repository. Tên mới đã thay đổi lời hứa mà test chưa chứng minh. Cần sửa setup/Act/Assert phù hợp hoặc đặt tên theo phạm vi đang có.

**Bẫy “tên rất dài nhưng ít thông tin”:** `givenSpringContextStartedAndPostgresContainerIsRunningAndKafkaIsReady_when... ` thường lặp những thứ là điều kiện hạ tầng cho cả suite. Hãy giữ ở class/setup và chọn method name phản ánh **biến số nghiệp vụ** của ca test.

**Bẫy “tên chứa giải pháp”:** `callsRetryServiceMethodAndSetsFlag` có thể phụ thuộc chi tiết cài đặt. Nếu mục tiêu là hành vi bên ngoài, chọn `schedulesRetryWithinBudget`.

## 14. Quy trình cải thiện một bộ test cũ

Giả sử repository hiện có:

```java
class OrderIT {
    @Test void testA() { /* ... */ }
    @Test void testB() { /* ... */ }
    @Test void testC() { /* ... */ }
}
```

Thay vì đổi tên theo suy đoán, hãy xử lý có hệ thống:

1. **Đọc setup và assertions:** điều kiện nào được tạo? Tương tác thật nào xảy ra? Kết quả nào được assert? Có thành phần nào bị mock?
2. **Xác định boundary:** JPA/PostgreSQL, service/transaction, HTTP/API, Kafka/consumer hay HTTP provider.
3. **Viết lại một câu Given–When–Then** bám sát nội dung hiện tại. Nếu câu này chưa chắc chắn, cần đọc helper/fixture bên dưới.
4. **Chọn class name theo phạm vi** và method name theo hành vi phân biệt. Dùng `@Nested` khi có nhóm điều kiện chung.
5. **Đối chiếu lời hứa với assertions:** nếu muốn tên nói “rollback” hoặc “idempotent” mà test chưa chứng minh, phải bổ sung bằng chứng phù hợp hoặc giới hạn lại tên.
6. **Chạy các test ảnh hưởng** và kiểm tra báo cáo JUnit hiện các nhãn đủ phân biệt. Nếu chỉ đổi tên, behavior phải giữ nguyên.

Ví dụ phép chuyển:

```text
Trước:
  OrderIT.testB

Sau khi đọc test:
  Điều kiện: tồn tại externalOrderId trong PostgreSQL
  Tương tác: insert một order thứ hai với cùng externalOrderId
  Kết quả: unique constraint từ chối insert

Tên:
  OrderRepositoryIT
    givenExistingExternalId_whenSavingDuplicateOrder_thenConstraintRejectsInsert
```

Việc tách class/file có thể cần điều chỉnh lifecycle của Spring context, Testcontainers và cleanup để tránh thay đổi hành vi ngầm. Không nên refactor hạ tầng chỉ nhằm đổi một tên method nếu chưa cần.

## 15. Bài tập thực hành: đặt tên cho một bộ test tích hợp

**Bối cảnh:** hệ thống tạo đơn đi qua API → service → PostgreSQL/outbox → Kafka → Inventory HTTP. Hãy đặt tên class và method cho từng ca trước khi viết mã.

| Yêu cầu kiểm thử | Tên class gợi ý | Tên method gợi ý |
| --- | --- | --- |
| POST thiếu SKU trả 400 và không ghi DB | `CreateOrderHttpIT` | `givenMissingSku_whenPostingOrder_thenReturns400WithoutSaving` |
| Duplicate external ID bị DB chặn | `OrderRepositoryIT` | `givenExistingExternalId_whenSavingOrder_thenConstraintRejectsDuplicate` |
| Outbox write lỗi làm rollback cả order | `OrderCreationTransactionIT` | `givenOutboxWriteFailure_whenCreatingOrder_thenRollsBackBothWrites` |
| Publisher gửi event có key đúng | `OrderCreatedPublisherIT` | `givenCommittedOutbox_whenPublishing_thenUsesOrderIdAsKafkaKey` |
| Consumer đọc event version cũ | `OrderCreatedConsumerIT` | `givenLegacyEvent_whenConsuming_thenAppliesStandardMode` |
| Inventory 503 rồi 200, order confirmed | `ReservationConsumerIT` | `given503Then200_whenReserving_thenEventuallyConfirmsOrder` |
| Inventory trả 200 với JSON thiếu ID | `InventoryHttpClientIT` | `givenMissingReservationId_whenParsingResponse_thenRejectsResult` |
| Cùng event được gửi lại, không giữ hàng hai lần | `ReservationConsumerIT` | `givenDuplicateEvent_whenConsuming_thenKeepsSingleReservationEffect` |
| Luồng API qua nhiều thành phần hoàn tất | `CreateOrderReservationFlowIT` | `givenInventoryAvailable_whenPostingOrder_thenEventuallyConfirmsOrder` |

**Yêu cầu bổ sung:** với mỗi ca, viết một dòng mô tả **fixture**, một dòng về **Act** và ít nhất một assertion có thể chứng minh phần **Then**. Tên gọi `KeepsSingleReservationEffect` chỉ được chấp nhận nếu có bằng chứng từ state/effect ledger hoặc provider idempotency, không chỉ từ Kafka consumer count.

### Bài tập sửa tên chưa tốt

Hãy đề xuất tên tốt hơn cho các trường hợp:

1. `testRetry()` — Inventory trả 503 hai lần, sau đó 200; hệ thống giữ nguyên key và cập nhật đơn `CONFIRMED`.
2. `testDb()` — một đơn đã ghi được rollback khi ghi outbox thất bại.
3. `testApi()` — POST body có `quantity=0` trả 400, không ghi đơn.
4. `testEvent()` — consumer nhận event cũ không có `reservationMode` và mặc định `STANDARD`.
5. `testDuplicate()` — xử lý lại cùng `eventId` nhưng không gây hai hiệu ứng giữ hàng.

Đáp án tham khảo:

```text
1. givenInventory503Then200_whenReserving_thenEventuallyConfirmsOrder
2. givenOutboxInsertFails_whenCreatingOrder_thenTransactionRollsBack
3. givenZeroQuantity_whenPostingOrder_thenReturns400WithoutPersistence
4. givenLegacyEventWithoutMode_whenConsuming_thenDefaultsToStandard
5. givenDuplicateEvent_whenConsuming_thenKeepsSingleReservationEffect
```

## 16. Checklist rà soát tên trước khi merge

- [ ] Tên class cho biết thành phần hoặc ranh giới tích hợp chính.
- [ ] Tên method nêu được điều kiện phân biệt, hành động/tương tác và outcome.
- [ ] Outcome mang ý nghĩa nghiệp vụ hoặc bằng chứng quan sát được; tránh `works`, `isOk`, `test1`.
- [ ] Tên không tuyên bố đã kiểm tra DB, Kafka hoặc HTTP thật nếu thực tế chỉ dùng mock.
- [ ] Assertions thực sự chứng minh phần `Then` trong tên.
- [ ] Với transaction, tên phân biệt flush/mapping với commit/rollback thật.
- [ ] Với bất đồng bộ, tên phân biệt đã gửi, đã nhận và đã hoàn tất xử lý.
- [ ] Với retry và idempotency, tên không hứa “exactly-once” khi thiếu chứng cứ về hiệu ứng nghiệp vụ.
- [ ] `@DisplayName`, `@Nested` và tên ca tham số hiển thị rõ trong JUnit/CI.
- [ ] Tên fixture/helper nói rõ dữ liệu hoặc hành động, không giấu nhiều side effect.
- [ ] Business key/correlation ID đủ riêng để test chạy lặp hoặc song song.
- [ ] Quy ước `*IT` và `@Tag` khớp cấu hình build/CI; tên và nhãn có thể tìm kiếm ổn định.

## 17. Tổng kết

Đặt tên cho kiểm thử tích hợp là cách ghi lại **hợp đồng đã được kiểm chứng** ngay tại vị trí người đọc thường nhìn thấy đầu tiên. Một bộ test có tên class thể hiện đúng ranh giới, method theo **điều kiện → tương tác → hành vi mong đợi**, và `@DisplayName` dễ đọc sẽ giúp người phát triển định vị lỗi nhanh trong JUnit và CI. Kết hợp quy ước tên với Spring TestContext, Testcontainers, fixture rõ ràng, transaction được kiểm tra đúng điểm commit và assertions bất đồng bộ có bằng chứng sẽ khiến bài kiểm thử vừa dễ bảo trì vừa đáng tin cậy khi hệ thống gồm nhiều thành phần thật.
