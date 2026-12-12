# Static state, singleton và nguy cơ nhiễm test

Một integration test gọi `POST /api/v1/orders` và kỳ vọng dịch vụ ghi một đơn hàng, phát đúng một `OrderCreated` rồi trả `201 Created`. Khi chạy riêng, bài kiểm luôn xanh. Khi chạy sau bài kiểm khác, nó đôi khi trả `409 Conflict`; khi CI chạy bốn worker song song, lại xuất hiện lỗi thiếu event. PostgreSQL trong từng bài được seed đúng, nhưng một bộ nhớ đệm `static Map` hoặc Spring `@Service` singleton vẫn giữ dữ liệu từ lần chạy trước. Người viết tăng timeout hoặc thêm `Thread.sleep`, song lỗi không biến mất: **đây là nhiễm trạng thái giữa các bài kiểm thử (test contamination), không đơn thuần là chậm trễ.**

**Static state, singleton và nguy cơ nhiễm test** là chủ đề thuộc chương **Cô lập và thực thi song song**, trong mô-đun `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu của mô-đun là học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để duy trì bộ test ổn định trong CI. Bài này tập trung vào **những trạng thái có vòng đời vượt quá một test invocation**, làm cho bài kiểm hôm nay phụ thuộc dữ liệu hoặc lịch thực thi của bài kiểm khác.

Một test thực sự cô lập không có nghĩa mỗi method phải chạy trong một JVM/container mới. Cô lập nghĩa là **đọc và ghi chỉ những tài nguyên đã được xác định là của chính test**, hoặc biết cách khôi phục trạng thái chia sẻ về một baseline nhất quán trước khi test kế tiếp quan sát. Static state và singleton đôi khi hoàn toàn phù hợp với production; điều cần kiểm là **chúng có được thiết kế an toàn dưới nhiều requests và nhiều test scenarios hay không**.

**Sau bài học, người học có thể:**

- Phân biệt `static field`, `static final`, singleton object, Spring singleton bean, test instance `PER_CLASS` và bộ nhớ ngoài JVM.
- Giải thích vì sao trạng thái của static map, global clock, singleton cache, mock invocation history hoặc bean mutable có thể tồn tại giữa các tests.
- Nhận diện test pass khi chạy riêng nhưng fail khi chạy cả suite, chạy đảo thứ tự hoặc chạy song song.
- Đánh giá ba vấn đề độc lập: **test isolation**, **thread safety** và **correctness của production singleton**.
- Tạo fixture theo test invocation, tenant, scenario/run ID; kiểm cleanup ngay cả sau exception/timeout.
- Sử dụng JUnit 5, Spring TestContext và PostgreSQL Testcontainers để tái tạo và kiểm nhiễm state.
- Dùng `@DirtiesContext`, `@ResourceLock`, reset hooks, context boundaries và external resource ownership đúng mục đích — không dùng chúng để che thiết kế sai.
- Tránh leak từ `ThreadLocal`, MDC, Spring Security context, static mocking, schedulers, listeners, Kafka groups, Redis keys và Testcontainers lifecycle.
- Viết assertion phát hiện cross-test/cross-tenant contamination và giữ suite ổn định trong CI parallel execution.

## 1. Nhận diện test contamination từ triệu chứng

Một test có thể phụ thuộc vào state của test khác mà không hề tham chiếu trực tiếp method kia:

```text
Test A:
  tạo orderId = "order-001"
  chạm cache singleton
  test pass

Test B:
  cũng dùng orderId = "order-001"
  database được cleanup
  nhưng cache singleton vẫn ghi "processed"
  service bỏ qua request B
  test fail khi chạy sau A

Chạy riêng B:
  singleton cache còn rỗng
  B pass
```

Để chẩn đoán, so sánh ba chế độ:

| Cách chạy | Kết quả ví dụ | Gợi ý |
|---|---|---|
| Chỉ chạy `TestB` | PASS | State bắt đầu sạch |
| Chạy `TestA` rồi `TestB` | FAIL | Order dependency; có state sống qua method |
| Chạy `TestB` rồi `TestA` | PASS | Thứ tự quan trọng |
| Chạy A/B song song | Không ổn định | Có race và/hoặc state chung |
| Chạy trong JVM fork riêng | PASS | State có thể nằm trong JVM/classloader |
| Chạy JVM fork riêng nhưng shared Redis | Vẫn FAIL | State ở ngoài JVM |
| Chạy trên CI 4 shards | FAIL ngẫu nhiên | Shared database, cache, broker, artifact hoặc time |

Đây mới là **dấu hiệu**, chưa phải kết luận. Lỗi chỉ xuất hiện trong suite còn có thể do shared database rows, open transactions, asynchronous callbacks, leaked system properties, môi trường context cache, resource limits hoặc thứ tự event. Hãy kiểm **đường đi của trạng thái** trước khi khẳng định do `static`.

### 1.1. Ba câu hỏi cần tách

1. **Trạng thái có tồn tại qua nhiều test methods không?** Đây là lifecycle/isolation.
2. **Nhiều threads cùng truy cập trạng thái có an toàn không?** Đây là thread-safety/concurrency.
3. **Trạng thái chung có đúng business scope không?** Đây là ownership và multi-tenant correctness.

Một `ConcurrentHashMap` giải quyết một số race ở cấp cấu trúc dữ liệu, **không** giải quyết việc tenant A và tenant B dùng chung cache key. Ngược lại, map được tạo mới mỗi test có thể cô lập, nhưng trong một test nhiều workers vẫn cần thread-safety.

## 2. Static state tồn tại theo classloader, không theo test method

Trong Java, một `static` field thuộc class đã được load bởi một classloader. Khi một `JUnit test method` kết thúc, JVM **không tự xóa** static fields. Khi test class chạy lại trong cùng test JVM/classloader, giá trị cũ thường vẫn tồn tại.

```java
final class ProcessedRequests {
    static final Set<String> IDS =
        ConcurrentHashMap.newKeySet();

    static boolean markFirst(String requestId) {
        return IDS.add(requestId);
    }
}
```

`static final` chỉ ngăn **gán lại tham chiếu `IDS`**; nó không làm Set trở nên bất biến. `IDS.add(...)` thay đổi state dùng chung giữa mọi callers tới class đó trong cùng classloader.

### 2.1. Vòng đời gần đúng

```mermaid
flowchart TD
    F["Gradle/JUnit test JVM"] --> CL["Classloader"]
    CL --> S["Static fields"]
    CL --> C["Spring ApplicationContext cache"]
    C --> B["Singleton beans"]
    F --> T1["Test A invocation"]
    F --> T2["Test B invocation"]
    T1 --> S
    T2 --> S
    T1 --> B
    T2 --> B
    S --> L["State may survive test method"]
    B --> L
```

Thực tế Java classloading, forks và test engines phức tạp hơn sơ đồ: cùng một tên class do **hai classloaders** load có thể có hai bản static state khác nhau; JVM fork/process khác có bộ nhớ riêng. Test framework có thể thay context caching/reuse theo cấu hình. Đừng viết khẳng định tuyệt đối “mọi static field đều được chia sẻ giữa mọi CI workers”: phạm vi phụ thuộc process/classloader.

### 2.2. Các biến thể static cần cảnh giác

| Khai báo | Có thể tạo nhiễm state? | Vì sao |
|---|---|---|
| `static int counter` | Có | Counter sống qua invocations |
| `static final Map<K,V>` | Có | Tham chiếu final, nội dung mutable |
| `static final List<?>` mutable | Có | Thêm/xóa phần tử |
| `static final String CONST` | Thường không | Immutable constant |
| `static Clock CLOCK` | Có | Tests có thể đổi clock global |
| `static Locale currentLocale` | Có | Thay behavior ở test khác |
| `static Mockito MockedStatic<?>` | Có nếu lifecycle sai | Mocking scope/cleanup |
| `static ThreadLocal<T>` | Có | Giá trị gắn với long-lived threads |
| `static final AtomicInteger` | Có | Atomic nhưng không reset theo test |
| `static cache with TTL` | Có | TTL/time không đồng nghĩa cleanup |
| `static scheduled executor` | Có | Tasks chạy sau test và giữ resources |

Không phải mọi static state đều sai. Các bảng tra cứu bất biến, regex patterns immutable, constants và stateless utility methods thường ổn. Vấn đề nằm ở **mutable, externally visible state thiếu scope và lifecycle**, không nằm ở keyword tự thân.

## 3. Spring singleton khác Java static singleton thế nào?

Trong Spring, mặc định một bean `@Component`, `@Service` hoặc `@Repository` có **singleton scope đối với một ApplicationContext**: có một instance bean cho mỗi bean definition trong context đó. Nó không nhất thiết là một instance duy nhất toàn JVM hoặc toàn cluster.

```java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Order create(CreateOrderCommand command) {
        return repository.save(mapToOrder(command));
    }
}
```

Đây là singleton thường **an toàn hơn** nếu chỉ chứa dependencies và không giữ mutable per-request data. Ngược lại:

```java
@Service
public class UnsafeOrderService {
    private UUID currentTenantId;

    public Order create(
            UUID tenantId, CreateOrderCommand command) {

        currentTenantId = tenantId;
        return persistForTenant(currentTenantId, command);
    }
}
```

Hai HTTP requests có thể xen vào giữa gán và đọc `currentTenantId`, gây cross-tenant write. Đây vừa là bug production concurrency vừa khiến integration test dùng cùng Spring context bị nhiễm dữ liệu.

### 3.1. So sánh phạm vi

| Trạng thái | Phạm vi thường gặp | Tự reset sau `@Test`? |
|---|---|---|
| Local variable trong method | Một invocation | Có khi method return |
| Instance field test với JUnit `PER_METHOD` | Một test instance | Test instance mới mặc định |
| Instance field test với `PER_CLASS` | Một test class | Không giữa methods |
| `static` field | Classloader/JVM | Không |
| Spring singleton bean | Một `ApplicationContext` | Không nếu context cache/reuse |
| Spring prototype bean | Một lần lấy bean | Không tự an toàn nếu bị singleton giữ |
| Spring request-scoped bean | Request scope khi dùng đúng | Kết thúc request theo framework |
| `ThreadLocal` | Một thread | Không nếu thread sống/reuse |
| PostgreSQL rows | Database/schema | Không |
| Redis cache | Redis server/namespace | Không |
| Kafka topic/consumer group | Broker/group offsets | Không |
| Object storage key | Bucket/prefix | Không |

Một `@DirtiesContext` có thể đóng context và khiến beans của context đó được tạo lại lần sau. Nó **không** xóa static fields trong class, PostgreSQL rows, Redis keys, Kafka messages hay các global system properties.

## 4. Tình huống nghiệp vụ: static idempotency cache làm test B sai

Một triển khai sai cho idempotency:

```java
final class InMemoryIdempotency {
    static final Set<String> SEEN =
        ConcurrentHashMap.newKeySet();

    boolean firstTime(String operationKey) {
        return SEEN.add(operationKey);
    }
}
```

Test A gọi `firstTime("charge-17")` → true. Test B được seed database mới nhưng cũng gọi `firstTime("charge-17")` → false; service tưởng B là duplicate và bỏ xử lý. Tệ hơn, nếu hai tenants dùng cùng operation key, production có thể bỏ nhầm giao dịch hợp lệ của tenant khác.

### 4.1. Vì sao dùng `ConcurrentHashMap` vẫn sai?

`ConcurrentHashMap.newKeySet()` giúp thao tác `add` atomic đối với tập shared, nhưng **key thiếu tenant/business scope** và **lifetime không phù hợp với durable idempotency**. Nếu JVM restart, map bị mất; nếu quá nhiều transactions, map không tự có retention. Với thanh toán/messaging, thường cần một **durable idempotency ledger** có unique constraint và trạng thái outcome ở database hoặc giải pháp được thiết kế rõ.

```sql
CREATE TABLE processed_operations (
    tenant_id UUID NOT NULL,
    operation_key TEXT NOT NULL,
    outcome VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_key)
);
```

Schema ví dụ. Transaction, retention, payload conflict checks và operation outcome policy còn phải được xác định. Một unique key ở DB không tự bảo đảm exactly-once side effect với external HTTP provider.

### 4.2. Test cần assert điều gì?

- Cùng `tenantId+operationKey` retry → một logical effect.
- Hai tenants khác nhau có cùng operationKey → độc lập theo domain contract.
- JVM/Spring context restart → durable idempotency vẫn đúng.
- Static map bị xóa giữa tests không được che thiếu DB ledger.
- Test A và B chạy đảo thứ tự, song song, trên DB fixtures riêng → không nhiễm.
- Nếu business contract dùng request payload digest, same key + different payload phải fail rõ, không reuse response sai.

**Đừng “sửa” việc nhiễm bằng cách gọi `SEEN.clear()` trong tất cả production requests.** Điều đó có thể làm mất idempotency đang xử lý của request khác; test chỉ được reset test-owned state ở ranh giới thử nghiệm hoặc thay đổi architecture.

## 5. Mutable singleton cache: tên khác, cùng vấn đề

```java
@Service
public class ProductPriceCache {

    private final Map<String, BigDecimal> prices =
        new ConcurrentHashMap<>();

    public BigDecimal getPrice(String sku) {
        return prices.computeIfAbsent(
            sku, this::loadPriceFromDatabase
        );
    }
}
```

Nếu price thực sự phụ thuộc vào `tenantId`, `currency`, `priceListRevision` và `effectiveDate`, key chỉ có `sku` không đủ. Khi TestA seed giá VND và TestB seed giá USD, cache mang giá cũ sang test B dù DB đã thay.

### 5.1. Cache key và lifecycle là contract

| Lỗi | Ví dụ | Khắc phục |
|---|---|---|
| Key thiếu tenant | `sku=ABC` trùng giữa tenants | Key gồm tenant + SKU |
| Key thiếu version | Giá đổi nhưng cache cũ | Versioned key/invalidation |
| Cache singleton xuyên tests | DB cleanup nhưng cache không reset | Per-test context/explicit test-owned invalidation |
| Cache không thread-safe | `HashMap` concurrent mutation | Thread-safe implementation |
| Cache không TTL | Memory growth | Capacity/expiry policy |
| TTL dùng wall-clock | Test phụ thuộc thời gian thực | Injectable ticker/Clock nếu phù hợp |
| Store mutable DTO | Consumer thay object trong cache | Immutable snapshot/defensive copy |
| Invalidation async | Test đọc trước event | Wait observable completion/invalidation marker |

Nếu cache là production component, một integration test cần kiểm **cache invalidation theo nghiệp vụ**; chỉ clear cache trong `@BeforeEach` sẽ giúp test cô lập nhưng có thể che bug invalidation. Phải có bài kiểm cache behavior riêng, và bài kiểm nghiệp vụ khác có thể dùng key/tenant isolation.

## 6. Shared mutable state trong Spring singleton và request concurrency

Một singleton có thể không dùng `static` vẫn sai:

```java
@Service
final class UnsafeReportService {
    private final ArrayList<String> currentRows =
        new ArrayList<>();

    String export(UUID tenantId) {
        currentRows.clear();
        currentRows.addAll(loadRowsForTenant(tenantId));
        return String.join(",", currentRows);
    }
}
```

Request A đang dựng report cho tenant A; request B gọi `clear()` rồi thêm rows của tenant B. Output của A có thể chứa B hoặc thiếu rows. `synchronized` toàn service có thể tạm che race nhưng làm giảm concurrency và không giải quyết scope sai; sửa đúng hơn là local variable theo request:

```java
@Service
final class SaferReportService {

    String export(UUID tenantId) {
        List<String> rows =
            List.copyOf(loadRowsForTenant(tenantId));

        return String.join(",", rows);
    }
}
```

### 6.1. Stateless singleton là lựa chọn mặc định tốt

Các beans có thể được chia sẻ nếu chúng chứa immutable configuration và thread-safe collaborators; dữ liệu request-specific như tenant ID, result buffer, locale, current user, retry count hoặc last error nên truyền bằng arguments, local variables, request context đúng scope hoặc domain state bền vững. Không đặt chúng vào mutable singleton fields chỉ để “tiện truy cập từ nhiều methods”.

### 6.2. Atomic field vẫn có thể là contamination

`AtomicInteger totalProcessed` trong singleton đếm đúng dưới concurrent increments, nhưng khi TestB assert `totalProcessed==1` sau TestA đã tăng 8 lần, vẫn fail. Atomicity khác reset/ownership. Nếu đây là monitoring metric có chủ ý tích lũy, test nên so delta theo scenario chứ không assert global absolute value, hoặc dùng registry test-owned.

## 7. Không dựa vào thứ tự JUnit tests để dựng fixture

Một anti-pattern:

```java
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class OrderFlowIT {

    static UUID orderId;

    @Test
    @Order(1)
    void createsOrder() {
        orderId = createOrder();
    }

    @Test
    @Order(2)
    void cancelsOrder() {
        cancelOrder(orderId);
    }
}
```

Chạy `cancelsOrder` riêng có thể fail vì `orderId=null`; parallel test execution hoặc retry method đơn lẻ dễ làm behavior bất ngờ. Đây là **stateful scenario chia qua nhiều tests**, làm test không còn độc lập.

### 7.1. Phân biệt một test workflow với hai tests độc lập

Nếu cần kiểm create → cancel thật sự, gom thành **một test scenario** có setup/action/assertion/cleanup đầy đủ:

```java
@Test
void createThenCancelKeepsAuditInvariant() {
    UUID orderId = createOwnedOrder();

    cancelOrder(orderId);

    assertThat(readCommittedStatus(orderId))
        .isEqualTo("CANCELLED");
    assertThat(readOutboxTypes(orderId))
        .contains("OrderCreated", "OrderCancelled");
}
```

Một test khác có thể kiểm cancel of already-created order nhưng phải tự tạo fixture `ACTIVE` của nó; không dựa vào test trước. `@TestMethodOrder` có use-case hợp lệ cho stateful acceptance sequences, nhưng không nên dùng như phương án mặc định để truyền fixture giữa integration tests.

## 8. JUnit 5 test instance lifecycle: `PER_METHOD` và `PER_CLASS`

JUnit Jupiter mặc định dùng một **test class instance mới cho mỗi test method** (`PER_METHOD`), nhưng `static fields` vẫn chia sẻ; Spring ApplicationContext cũng có thể được cache. Nếu cấu hình `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, **instance fields** còn được dùng lại giữa methods.

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureIT {
    final List<String> seen = new ArrayList<>();

    @Test
    void first() {
        seen.add("A");
    }

    @Test
    void second() {
        assertThat(seen).isEmpty(); // Không còn được đảm bảo.
    }
}
```

Test outcomes không nên phụ thuộc method order. `PER_CLASS` thường được dùng khi cần non-static `@BeforeAll` hoặc fixture đắt, nhưng tăng trách nhiệm với mutable instance fields, đặc biệt nếu JUnit parallel mode được bật.

### 8.1. `@BeforeEach` không reset mọi thứ

`@BeforeEach` của một test method có thể reset **test instance field**, nhưng không tự dọn Spring singleton, static caches, DB rows, Kafka offsets, HTTP stub journals hoặc async tasks. Nếu cleanup/reset thất bại trong `@AfterEach`, JUnit vẫn có thể chạy test tiếp và để state sai. Thiết kế fixture ownership và kiểm cleanup failure rõ ràng.

### 8.2. `@Nested`, parameterized tests và extensions

`@Nested` classes có thể dùng outer test instance; `@ParameterizedTest` chạy nhiều invocations có cùng test class/extension/configuration tùy lifecycle. `@RegisterExtension static` và static counters là nguồn state chia sẻ tiềm ẩn. Khi dùng parallel invocations, một extension collector phải key theo `ExtensionContext.getUniqueId()` hoặc logical scenario ID, không giữ một global list cho mọi test.

## 9. Spring TestContext cache: bean có thể sống qua nhiều test classes

Spring TestContext Framework cache `ApplicationContext` theo các thông tin configuration (classes, profiles, properties, initializers/customizers, parent, web context...). Hai classes có **cache key tương thích** có thể reuse cùng context để giảm thời gian boot. Lợi ích lớn là giảm chi phí khởi tạo, nhưng singleton beans, `CacheManager`, schedulers và client pools có thể giữ state từ TestA sang TestB.

```text
Test A (@SpringBootTest, profile=it)
        |
        +-- ApplicationContext #1
             +-- PriceCache singleton
             +-- OrderService singleton
             +-- DataSource
             +-- background executor

Test B (compatible context cache key)
        |
        +-- ApplicationContext #1 REUSED
             +-- SAME PriceCache and OrderService instances
```

**Không giả** rằng mọi `@SpringBootTest` classes luôn có cùng context hoặc luôn tách context; cache key, context hierarchy, dynamic properties, bean overrides và runtime quyết định điều đó.

### 9.1. `@DirtiesContext` có tác dụng gì?

`@DirtiesContext` đánh dấu context để TestContext đóng/loại khỏi cache theo mode, giúp test sau tạo context mới khi cần:

```java
@SpringBootTest
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class ChangesContextScopedConfigurationIT {
    // Intentionally changes state of context-scoped components.
}
```

Dùng khi test cố ý làm bẩn context-level state mà không thể restore an toàn. Nhưng nó **không** xóa Java static fields ngoài beans, committed PostgreSQL rows, Redis keys, Kafka messages, object storage hay JVM system properties. Nó cũng không đảm bảo thread tự tạo bằng `new Thread` được dừng nếu bean không quản lý lifecycle.

Context refresh tốn kém và có thể che lỗi thực của production singleton. Thường nên ưu tiên **đúng key/ownership/cleanup** hoặc scoped fixtures hơn `@DirtiesContext` toàn suite.

### 9.2. Context cache và Testcontainers phải cùng lifecycle

Một static JUnit `@Container` thường sống trong phạm vi class. Nếu container đã stop nhưng Spring context còn cached, TestB reuse `DataSource` trỏ tới mapped port cũ → `Connection refused`. Cần container đủ dài cho cached context, hoặc đóng/không reuse context khi backend đã stop. Spring Boot `@ServiceConnection` có thể giúp wiring với version phù hợp nhưng không xóa nghĩa vụ quản lý lifetime. Không hardcode mapped ports dùng chung giữa CI workers.

### 9.3. Context cache vẫn có thể giữ memory leaks

Singleton bean chứa `List<UUID> seenOrders`, test listener hoặc `ScheduledExecutorService` có thể tăng dần qua nhiều classes. `@DirtiesContext` giải phóng bean đúng nếu lifecycle method cleanup được thực hiện; còn static registry hay executor không được destroy có thể vẫn giữ reference đến classloader/context. Cần kiểm references/tasks thực tế.

## 10. Reset cache hay kiểm invalidation?

Một `CacheManager`, local cache hoặc Redis cache vừa là hạ tầng cần test vừa là nguồn nhiễm state. Phân biệt:

1. **Test cache correctness**: kiểm hit, miss, invalidation, TTL, tenant key và concurrent updates.
2. **Test một feature khác**: cần baseline không bị cache cũ chi phối.

```java
@Test
void changingPriceInvalidatesCachedValue() {
    UUID tenant = createOwnedTenant();
    String sku = createOwnedProduct(tenant);

    BigDecimal before = service.priceOf(tenant, sku);
    service.changePrice(
        tenant, sku, new BigDecimal("29.90")
    );
    BigDecimal after = service.priceOf(tenant, sku);

    assertThat(after)
        .isEqualByComparingTo("29.90");
}
```

Không gọi `cache.clear()` giữa `changePrice` và `priceOf`, vì sẽ che bug invalidation. Cleanup test-owned cache entries **sau assertions** và sau khi workers dừng là việc khác.

### 10.1. Test-only reset hook phải theo scenario

```java
interface TestStateResetter {
    void resetScenario(UUID scenarioId);
}
```

`clearAll()` có thể xóa cache entries của TestB khi TestA cleanup, đặc biệt trong JUnit parallel. Tốt hơn là key theo tenant/scenario/version, reset chỉ own keys, hoặc dùng isolated cache instance/namespace. Nếu cache production là global và không hỗ trợ key scoping, một test suite phải serialize/fork để tránh contamination hoặc sửa thiết kế.

### 10.2. Atomic và thread-safe cache vẫn có nguy cơ sai business scope

`ConcurrentHashMap` ngăn một số race dữ liệu, nhưng không ngăn reuse giá của tenant A cho tenant B khi key chỉ là `sku`. TTL không cứu được lỗi trong khoảng cache còn hiệu lực. Test phải xác minh key dimensions đúng business contract.

## 11. Global configuration: Locale, TimeZone, System properties và Clock

Test có thể gọi `System.setProperty`, `Locale.setDefault`, `TimeZone.setDefault`, `System.setOut` hoặc thay một `static Clock`. Những thao tác này có thể ảnh hưởng **toàn JVM**, không tự reset sau method.

```java
@Test
void formatsAmountWithVietnameseLocale() {
    Locale previous = Locale.getDefault();

    try {
        Locale.setDefault(
            Locale.forLanguageTag("vi-VN")
        );
        assertThat(formatAmount(1234L))
            .isNotBlank();
    } finally {
        Locale.setDefault(previous);
    }
}
```

`try/finally` khôi phục giá trị trước test, nhưng **không bảo vệ test chạy song song**: TestB có thể đọc default Locale trong lúc TestA tạm thay. Khi có thể, inject `Locale`, `ZoneId`, `Clock` và configuration qua bean/method arguments. Với JVM-wide API không thay được, dùng `@ResourceLock` hoặc isolate JVM, không thêm `Thread.sleep`.

### 11.1. Không tin rằng restore system property đã hồi phục hết side effect

Nếu TestA đổi `api.baseUrl`, singleton HTTP client có thể đã đọc và cache endpoint khi khởi tạo. Restore `System.property` không đổi client object đã tạo. Việc reset phải xét initialization/lifecycle của components. Tương tự, `TimeZone.setDefault` không làm datasource/server JVM khác tự đổi timezone.

### 11.2. Lưu snapshot của initial state đúng cách

Với system property, phân biệt property ban đầu **không tồn tại** và property có chuỗi rỗng; trong `finally` dùng `System.clearProperty` khi giá trị ban đầu null, hoặc `System.setProperty` khi có. Nhưng nếu tests cùng mutate property song song, save/restore không đủ; cần serialization.

## 12. ThreadLocal, MDC và Spring Security context leak theo thread pool

`ThreadLocal` không chia sẻ giá trị trực tiếp giữa các threads, nhưng một worker thread thường được **tái sử dụng** qua nhiều tasks. Nếu task A set tenant và quên cleanup, task B trên cùng worker có thể đọc tenant A:

```java
static final ThreadLocal<UUID> TENANT =
    new ThreadLocal<>();

void runAs(UUID tenantId, Runnable action) {
    UUID previous = TENANT.get();

    try {
        TENANT.set(tenantId);
        action.run();
    } finally {
        if (previous == null) {
            TENANT.remove();
        } else {
            TENANT.set(previous);
        }
    }
}
```

Restore previous thích hợp với nested scopes; `remove()` đúng khi không có previous. Nhưng identity/authorization thật phải được validate ở boundary, không tin arbitrary caller tự set tenant.

### 12.1. MDC (Mapped Diagnostic Context)

`MDC.put("tenant",...)` và `MDC.put("traceId",...)` có thể để lại tags từ request cũ trong thread pool. Trong `@Async`, `TaskDecorator` thường copy MDC sang thread khác; phải snapshot, set và restore/clear trong `finally`. Test kiểm hai requests tuần tự trên **cùng worker thread** để chứng minh không có MDC leak; và kiểm parallel threads không lẫn correlation ID.

### 12.2. Spring `SecurityContextHolder`

`SecurityContextHolder` thường giữ context theo thread. `@WithMockUser` trong JUnit test thread không tự truyền identity cho một arbitrary `ExecutorService` task; real HTTP test cũng cần auth headers của từng request. Nếu custom context propagation không clear sau task, request B có thể kế thừa principal A. Dùng explicit authenticated identity hoặc Spring Security helpers đúng version, đồng thời kiểm authorization ở service boundary.

### 12.3. Tránh static `ThreadLocal<Connection>` tự quản lý

Spring transaction management đã điều phối binding của connection/session theo transaction context. Một static ThreadLocal tự giữ JDBC Connection dễ gây leak, tiếp tục dùng connection closed, sai tenant hoặc phá transaction boundaries. Nếu code buộc dùng ThreadLocal cho tracing, chỉ giữ metadata nhỏ và cleanup đúng.

## 13. Async workers và scheduled tasks viết sau khi test kết thúc

Một test chỉ gọi `@Async`/scheduler và assert ngay có thể xong khi task còn chạy. Sau khi TestA cleanup DB fixture, worker A commit row muộn và làm TestB fail:

```text
Test A: seed order-A
Test A: submit async notification
Test A: assert HTTP 202
Test A: cleanup rows/return
Test B: seed order-B
Worker A: delayed INSERT from order-A
Test B: count(outbox) unexpectedly = 2
```

**Không dùng sleep** để “đợi thêm chút cho chắc”. Cần signal theo **business completion**: `CompletableFuture`, outbox processed ledger, JobExecution terminal, callback/hook hoặc Awaitility với bounded timeout.

### 13.1. Ownership và cleanup order

1. Gắn task với test-owned `scenarioId`/job ID.
2. Chờ terminal success/failure theo contract; thu exceptions từ futures.
3. Cancel/stop test-owned tasks/consumers/relay nếu còn chạy.
4. `shutdown`/`awaitTermination` executor, kiểm bounded deadline.
5. Cleanup DB/cache/broker rows theo owner sau khi không còn writer.
6. Đóng clients/container/test context theo lifecycle.
7. Không cho background callbacks ghi vào test collector đã đóng.

`shutdownNow()` và `Future.cancel(true)` chỉ cố interrupt tasks; JDBC/network blocking I/O có thể không dừng ngay. Bổ sung driver/query/socket timeouts và kiểm quiescence.

### 13.2. `static ScheduledExecutorService` là nguy cơ đặc biệt

Nếu scheduler static sống qua context stop, nó có thể giữ references đến beans của context cũ và tiếp tục thực thi tasks. Nên quản lý scheduler dưới Spring lifecycle hoặc test fixture scope, không tạo daemon thread static mà không có đường dừng.

## 14. Mockito mocks, spies, bean replacements và static mocking

Một mock giữ invocation history và stubbing. Chia sẻ một mock giữa tests làm `verifyNoInteractions`/`verify(mock, times(1))` bị ảnh hưởng từ calls trước:

```java
class SharedMockIT {
    static final NotificationClient CLIENT =
        Mockito.mock(NotificationClient.class);

    @Test
    void first() {
        CLIENT.send("order-a");
        verify(CLIENT).send("order-a");
    }

    @Test
    void second() {
        verifyNoInteractions(CLIENT); // FAIL after first.
    }
}
```

### 14.1. Reset mocks có caveat

`Mockito.reset(mock)` xóa stubbings và interactions, nhưng có thể phá test khác đang gọi cùng bean khi chạy parallel. `Mockito.clearInvocations(mock)` giữ stubbing nhưng reset history, vẫn sai nếu hai tests thật sự share mock runtime. Ưu tiên mock test-owned; khi override Spring bean trong cached context, hiểu reset policy theo Spring/Boot version.

`@MockBean` có ở nhiều Spring Boot versions; `@MockitoBean` được dùng ở Spring Framework mới. Đừng mặc định reset behavior giống nhau giữa major versions. Một bean override có thể ảnh hưởng cache key Spring context; test phải review wiring và lifecycle.

### 14.2. Static mocks phải close

```java
@Test
void legacyStaticClockIsScoped() {
    try (MockedStatic<LegacyClock> mocked =
            Mockito.mockStatic(LegacyClock.class)) {

        mocked.when(LegacyClock::now)
            .thenReturn(Instant.EPOCH);

        assertThat(service.currentTime())
            .isEqualTo(Instant.EPOCH);
    }
}
```

Không lưu static `MockedStatic` handle rồi reuse. Instrumentation/static mock có scope/thread nuances; nếu code async chạy thread khác, không suy rằng static mock sẽ có hiệu lực ở mọi worker. Khi có thể, inject `Clock` thay vì static clock.

## 15. Parameterized tests và `PER_CLASS`: contamination trong cùng class

`@TestInstance(PER_CLASS)` làm instance fields tồn tại qua test methods, bao gồm parameterized invocations:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class InvoiceCasesIT {
    private final List<UUID> invoices =
        new ArrayList<>();

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 3})
    void createsInvoice(int quantity) {
        invoices.add(createInvoice(quantity));
        assertThat(invoices).hasSize(1);
    }
}
```

Giả định list rỗng mỗi invocation là sai, kể cả các tests chạy tuần tự. Dùng local `UUID invoiceId` và fixture per invocation. Nếu một scenario cố ý tích lũy dữ liệu qua các steps, gom thành một method/`DynamicTest` scenario có lifecycle rõ; đừng gọi các invocations ấy independent tests.

### 15.1. Immutable instance fields thường an toàn

`private final PricingPolicy policy` nếu stateless/immutable không gây leak dù `PER_CLASS`. Vấn đề là mutable state + assumptions về identity/ordering, không phải annotation này tự thân.

## 16. Static reset hooks: khi nào dùng và khi nào không

`@AfterEach void cleanup() { LegacyRegistry.clear(); }` có thể tạm hữu ích cho một legacy static registry chỉ thuộc test đó, khi suite chạy tuần tự và không có callbacks còn sống. Nhưng `clear()` global giữa hai tests parallel có thể xóa state của TestB. Nếu reset trước assertion, nó còn có thể che bug thật.

### 16.1. Reset đúng thứ tự khi bắt buộc

1. Hoàn tất business assertions và đọc committed outcomes.
2. Stop/join mọi workers thuộc test, không để async writer sống.
3. Remove **chỉ** records/keys của test từ registry, nếu API hỗ trợ.
4. Restore system properties/locale/clock/mock scopes ban đầu.
5. Release connections, scheduler, message consumers và executor handles.
6. Verify no active test-owned tasks/callbacks còn lại.
7. Chỉ khi không thể scope state, serialize/fork JVM riêng và ghi rõ vì sao.

Một test không thể reset global state an toàn trong parallel suite nên được isolate bằng resource lock hoặc separate fork; không tắt parallel cho cả repository nếu chỉ một test có vấn đề.

### 16.2. Reset đúng tầng

- `cache.clear` không rollback committed PostgreSQL rows.
- Test thread rollback không xóa static cache.
- `@DirtiesContext` không reset Java global locale.
- New JUnit test instance không reset Spring singleton.
- New JVM process không xóa Redis/Kafka state.
- Testcontainers restart DB không tự clear JUnit class/static mocks.

Mỗi loại state cần ownership/cleanup ở **đúng ranh giới lifetime**.

## 17. Chọn ranh giới cô lập theo loại tài nguyên

Cô lập không đồng nghĩa “mọi thứ phải tạo mới” mà là **lifetime + owner + reset contract** của mỗi state rõ ràng:

| State/resource | Owner hợp lý | Cách cô lập | Rủi ro còn lại |
|---|---|---|---|
| Local variables | Một method call | Không shared reference | Mutable object bị escape |
| JUnit fixture object | Test invocation | `PER_METHOD`, per-case factory | Static collaborators |
| Spring request data | HTTP request | Request scope/local arguments | Singleton field/ThreadLocal leak |
| Spring singleton state | ApplicationContext/business cache | Key theo tenant/version hoặc context isolation | Cache invalidation |
| Java static registry | Classloader/JVM | Không giữ mutable request data; scoped reset/fork | Process-wide mutable globals |
| ThreadLocal/MDC | Thread/request execution | Restore/clear trong finally | Thread reuse/context propagation |
| In-memory test mock | Test/consumer scenario | New mock, reset at owned boundary | Shared cached mock bean |
| PostgreSQL rows | Tenant/run/schema | Unique IDs, committed cleanup | Async writer sau cleanup |
| Redis keys | Scenario namespace | Scoped prefix/TTL | `FLUSHDB` của test khác |
| Kafka records | Topic/partition/group | Test-owned topic/group/event IDs | Shared broker/rebalance |
| HTTP stub journal | Stub instance/scenario | Reset recorded calls theo owner | Other test concurrently using stub |
| Object storage | Test run prefix/version | Scoped key, delete owned objects | Stale event/client |
| Scheduler/worker | Logical job/run ID | Cancel/join per job | Concurrent worker still committing |
| Testcontainers | Test class/context/suite | Correct container lifetime | Context cache stale endpoint |
| CI artifact | Test invocation | Unique name + restricted path | Background writer later overwrites |

Không dùng một thao tác `resetAll()` để giả mọi loại state có thể dọn được; đặc biệt data durable và external side effects phải được kiểm qua business boundary.

### 17.1. Hai khái niệm “shared” khác nhau

**Có thể chia sẻ hạ tầng** (một PostgreSQL container cho 50 tests) nhưng **không chia sẻ dữ liệu** (mỗi test tenant/run/operation keys riêng). Ngược lại, tạo 50 Spring contexts riêng trong cùng JVM **vẫn chia sẻ Java static field**, environment/system properties và có thể cùng một Redis broker. Thiết kế isolation phải theo ownership từng tầng, không theo số contexts/containers một cách hình thức.

### 17.2. Một rule ngắn

Nếu TestA có thể thay đổi thứ mà TestB quan sát mà **không qua contract của hệ thống đang kiểm**, có rủi ro nhiễm test. Để loại bỏ, hoặc không cho A/B dùng chung state ấy, hoặc bảo đảm state có scope/restore rõ, hoặc biến tương tác đó thành một scenario có chủ đích và có assertion về contention.

## 18. JUnit 5 parallel execution: thread-safe không thay isolation

JUnit Jupiter có cơ chế chạy methods/classes song song, nhưng mặc định và cách bật phụ thuộc engine/configuration; không tự khẳng định mọi project đều bật parallel. Ví dụ `junit-platform.properties` (tham khảo, không cần sửa file ngoài bài này):

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

Thiết lập này cho phép JUnit lên lịch nhiều tests cùng lúc; **không bảo đảm** tất cả luôn chạy đồng thời hoặc có bốn DB connections rảnh. `@TestInstance(PER_CLASS)` và một số configurations/lifecycle annotations có thể ảnh hưởng default execution mode; khi cần, đặt `@Execution(CONCURRENT)`/`@Execution(SAME_THREAD)` có chủ đích.

### 18.1. JUnit chạy parallel tạo ra các interleavings mới

```text
Test A  /  Test B
---------------------------
A: clear static cache
           B: put key B
A: put key A
           B: assert B exists -> pass
A: assert key count == 1 -> FAIL
---------------------------
Different run:
A: put key A
           B: clear static cache
A: assert key A exists -> FAIL
```

Một `ConcurrentHashMap` không gặp data race/crash, nhưng hai tests vẫn phá assumptions của nhau bằng reset/clear toàn cục. Chỉ làm thread-safe là chưa đủ.

### 18.2. Random test order dùng để tìm dependency

Có thể chạy suite với randomized method/class order và nhiều repeat seeds để phát hiện hidden dependency; nhưng đổi order không chứng minh đã sửa. Lưu test order/seed khi fail. Khi stress parallel, thực sự cần xác minh fixture isolation và terminal state thay vì tăng `Thread.sleep`.

### 18.3. Không tắt parallel cho cả suite để che một test

Nếu một test sử dụng shared global Locale hoặc static registry không thể isolate, cho **chính tài nguyên** đó một resource lock; không buộc mọi unrelated tests chạy tuần tự nếu không cần. Đồng thời giữ riêng một test kiểm production singleton dưới concurrent requests, vì cách khóa tests có thể che race trong production.

## 19. JUnit `@ResourceLock` và `@Isolated`: công cụ, không phải bản sửa business state

JUnit Jupiter cung cấp `@ResourceLock` để điều phối tests tranh cùng tài nguyên có tên; `ResourceAccessMode.READ` cho phép nhiều readers, `READ_WRITE` yêu cầu exclusive access với những tests khác tuân cùng lock name.

```java
@ResourceLock(
    value = "jvm-default-locale",
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void modifiesDefaultLocale() {
    Locale original = Locale.getDefault();

    try {
        Locale.setDefault(
            Locale.forLanguageTag("vi-VN")
        );
        verifyLocaleDependentOutput();
    } finally {
        Locale.setDefault(original);
    }
}
```

Một test **khác cũng đọc** default locale nên khai `@ResourceLock(value="jvm-default-locale", mode=READ)` nếu cần không chạy cùng mutation. Resource locks là phối hợp **trong cùng JUnit execution engine/launcher scope** theo semantics của framework, **không** khóa process bên ngoài, Gradle forks độc lập hoặc CI runners khác nhau. Mọi tests dùng resource phải thống nhất tên lock; nếu TestB không tham gia, lock của A không bảo vệ B.

### 19.1. `@Isolated` khi test không thể cùng chạy với các test khác

`@Isolated` từ JUnit Jupiter đánh dấu test class cần được thực thi độc lập so với các test classes khác trong cùng engine run (theo phiên bản/framework semantics). Nó có thể là biện pháp tạm cho mã legacy mutate global JVM, nhưng không thay một separate JVM process và không reset Redis/PostgreSQL. Chỉ dùng cho những trường hợp đã phân tích rủi ro, không thay mọi `@SpringBootTest` bằng `@Isolated`.

### 19.2. Lock và cleanup dùng cùng nhau

`@ResourceLock` ngăn interleaving với tests hợp tác, nhưng sau khi test A release lock, static/cache/global state vẫn có thể còn giá trị cũ. Phải restore/cleanup. Ngược lại, cleanup hoàn hảo nhưng được thực hiện **trong lúc test khác đang chạy** vẫn tạo race; vì vậy cần cả scope/lifecycle và serialization khi shared state là bất khả tránh.

## 20. PostgreSQL Testcontainers: tạo environment thật, không assume state sạch

Ví dụ phụ thuộc Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Dependencies/module coordinates có thể thay đổi theo Spring Boot/Testcontainers major versions; pin phiên bản tương thích bằng BOM, kiểm Java/JUnit versions của project thật. Ví dụ không nhằm thay công việc build/test ở STEP 4.

### 20.1. Spring Boot integration test class

```java
@Testcontainers
@SpringBootTest(
    classes = OrdersApplication.class,
    properties = "spring.main.lazy-initialization=false"
)
class OrderIsolationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired OrderService service;
    @Autowired JdbcTemplate jdbc;
}
```

`OrdersApplication`, `OrderService` và schema migrations là prerequisites. Testcontainers đưa lên PostgreSQL engine thật để kiểm unique constraints, transaction isolation và rollback semantics. Nhưng **static container field chỉ làm container shared trong class**; nó không tự reset DB giữa methods, cũng không làm singleton beans rỗng lại.

### 20.2. Migrations và cleanup

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_id TEXT NOT NULL,
    status VARCHAR(24) NOT NULL,
    UNIQUE (tenant_id, external_id)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL
        REFERENCES orders(id),
    event_type TEXT NOT NULL
);
```

Bật migrations của application/test environment đúng cách; đừng gọi `ddl-auto=create-drop` vô điều kiện trên shared CI database. Test nên dùng tenant IDs mới và dọn outbox trước orders theo FK; nếu có async relay, stop/join relay trước cleanup.

## 21. Tái hiện lỗi singleton cache bằng hai scenarios cùng JVM

Ví dụ application có một cache sai:

```java
@Service
final class UnsafeTenantOrderCache {

    private final Map<String, Boolean> processed =
        new ConcurrentHashMap<>();

    boolean markFirst(UUID tenantId, String externalId) {
        return processed.putIfAbsent(
            externalId, Boolean.TRUE
        ) == null;
    }
}
```

`tenantId` được truyền nhưng **bỏ khỏi key**. Hai tenants khác nhau cùng external ID không nên va chạm. Test nên có một scenario kiểm **tương tác hai tenants trên cùng service bean** thay vì chỉ chạy một tenant rồi clear cache:

```java
@Test
void identicalExternalIdsFromDifferentTenantsAreIndependent() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();
    String externalId = "same-logical-order";

    assertThat(orderCache.markFirst(tenantA, externalId))
        .isTrue();

    assertThat(orderCache.markFirst(tenantB, externalId))
        .isTrue();
}
```

Test này **sẽ fail** trên implementation sai và nên tiếp tục fail cho đến khi sửa key. Dùng hai tenant IDs riêng để tránh phụ thuộc TestA/TestB order. Một cách đúng cho local cache khi phù hợp:

```java
record OperationKey(UUID tenantId, String externalId) {}

@Service
final class ScopedOrderCache {

    private final Set<OperationKey> processed =
        ConcurrentHashMap.newKeySet();

    boolean markFirst(UUID tenantId, String externalId) {
        return processed.add(
            new OperationKey(tenantId, externalId)
        );
    }
}
```

Đây là sửa **scope key**, chưa đủ cho durable idempotency nếu process restart; production design vẫn có thể cần PostgreSQL ledger/Redis có TTL/outcome policy.

### 21.1. Test không nên dùng `@DirtiesContext` để làm test sai thành xanh

Nếu có `@DirtiesContext` giữa hai tenants hoặc gọi `processed.clear()` trước tenant B, test sẽ không còn khám phá cross-tenant leak. **Giữ cùng singleton trong một test** là thiết kế đúng để bắt bug. Sau khi check business contract, có thể cleanup scoped state theo owner.

### 21.2. Test hai requests đồng thời

Một test nâng cao dùng `CountDownLatch ready=2`/`start=1` để hai worker service/API calls cùng tranh một logical key; kết quả phải theo idempotency domain. Latch bắt đầu đồng thời **không** chứng minh cả hai đã tới cùng DB read; muốn tái tạo read–write race phải có controlled probe tại boundary tương ứng. Cần await cả hai futures/exception, kiểm committed rows và cleanup worker resources.

## 22. `@Transactional` test method không cách ly worker commits

Spring TestContext test-managed transaction thường gắn ThreadLocal của **JUnit test thread**. Nếu test dùng `@Transactional`, seed fixture nằm trong chưa-commit transaction mà ExecutorService worker không thấy; hoặc test tự query state chưa commit và tưởng production commit đã xong.

```java
@Test
@Transactional
void misleadingAsyncTest() throws Exception {
    jdbc.update(
        "INSERT INTO orders (...) VALUES (...)"
    );

    // Worker runs in a different thread/transaction.
    Future<?> f = executor.submit(
        () -> service.processOrder(testOrderId)
    );

    f.get(5, TimeUnit.SECONDS);
}
```

Đây là **anti-pattern minh họa** (SQL `...` không phải runnable code). Khi kiểm worker transaction:

1. Seed/commit data trước khi submit tasks.
2. Không dùng `@Transactional` bọc toàn JUnit method nếu cần committed visibility.
3. Inject Spring-managed service bean qua proxy.
4. Worker tự mở/commit/rollback transaction đúng framework.
5. Chờ Future/completion marker sau commit.
6. Query committed state qua connection/transaction mới.
7. Cleanup data đã commit theo tenant/run owner.

Test method rollback **không** tự rollback DB writes của async worker, và không xóa static/singleton cache.

## 23. Fixture lifecycle phải bao gồm cả asynchronous effects

Một test scenario có thể sở hữu:

```text
scenarioId    = UUID per test invocation
tenantId      = UUID per test invocation
orderIds      = generated/per-scenario
eventIds      = stable within retry
outboxRows    = per-scenario
kafkaGroupId  = test-owned if broker shared
redisPrefix   = it/<ci-run>/<scenario>
uploadPrefix  = it/<ci-run>/<scenario>
executor      = test-owned or application-owned monitored
```

Quy tắc:

- **Trong cùng scenario**: reuse keys cần có contention/idempotency.
- **Giữa scenarios**: khác namespaces, không xóa state của nhau.
- **Sau assert**: stop/join workers, rồi delete rows/objects/messages theo ownership.
- **Sau fail**: `finally` vẫn cleanup; bounded cancellation và diagnostics.
- **Sau process crash**: container/test namespace teardown là fallback, nhưng report state trước khi xóa nếu cần.
- **Khi cần replay**: log synthetic seed, logical IDs, schema version; không hardcode database-generated sequence IDs.

### 23.1. `@BeforeEach`/`@AfterEach` không được chạy kiểu phá parallel

```java
@BeforeEach
void prepare() {
    databaseCleaner.deleteAllOrders(); // BAD on shared DB.
}
```

TestA có thể xóa rows mà TestB vừa seed. Thay bằng `createTestTenant()`/scoped fixtures, với cleanup theo `tenantId`/`scenarioId`; tốt hơn nữa là per-test schema/database hoặc container khi thực sự không thể scope.

### 23.2. Kiểm cleanup mà không dùng shared destructive query

Sau khi test-owned workers quiescent, assert `COUNT(*) WHERE tenant_id = :ownedTenant` bằng 0 khi đã cleanup. Đừng assert toàn bảng rỗng nếu DB chia sẻ. Không `TRUNCATE`/`DROP SCHEMA` ngoài namespace được test sở hữu.

## 24. Kafka/RabbitMQ, Redis và test state ngoài JVM

Static cache không giải thích mọi failure. Trong integration test pipeline, có rất nhiều **global state nằm ngoài process**:

| Dependency | State dễ nhiễm | Isolation strategy |
|---|---|---|
| Kafka | Topic records, consumer group offsets, committed transactions | Unique group/topic/test event IDs |
| RabbitMQ | Queue messages, bindings, DLQ content | Test-owned queue/exchange keys |
| Redis | Cache keys, distributed locks, rate-limit counters | Namespaced keys/DB/container |
| PostgreSQL | Committed rows, sequences, advisory locks | Tenant/schema IDs, transaction cleanup |
| HTTP stub | Recorded request history, stateful scenarios | Per-scenario stub reset/instance |
| Object storage | Uploaded objects, versions, presigned URLs | Unique prefix, owner cleanup |
| Scheduler | Registered cron triggers, job instance metadata | Test-owned job IDs and shutdown |

### 24.1. Kafka consumer group là state bền vững

Nếu TestA và TestB dùng cùng `group.id` trên shared topic, offsets/rebalance có thể làm TestB không nhận record như dự kiến. New JVM không reset Kafka group offsets. Một test cần chọn rõ: test đúng **offset replay** của group hay chỉ kiểm consumer handler contract. Nếu chỉ test handler, dùng group IDs/consumer instances test-owned; nếu kiểm replay, giữ group ID có chủ đích trong **một scenario** và làm sạch theo policy.

### 24.2. Redis `FLUSHDB` không phải cleanup an toàn

Trên shared Redis Testcontainer/environment, `FLUSHDB` xóa dữ liệu của mọi test dùng database đó. Dùng prefix test-owned và `SCAN`/tracked keys để delete đúng owner, hoặc container/Redis DB riêng nếu framework thích hợp. Trong Redis Cluster, logical DB separation có giới hạn; không dựa vào số DB để giải quyết toàn bộ isolation.

### 24.3. HTTP stub request journal cũng là mutable singleton

Một WireMock instance có recorded requests; nếu TestA và TestB dùng chung, verify `exactly(1)` có thể đếm calls của cả hai. Reset journal khi stub chỉ test-owned hoặc dùng correlation-specific matching; đừng reset global stub giữa lúc TestB gọi provider. Với MockWebServer, requests nằm trong queue cho tới khi consumed; test phải tránh rút request không thuộc scenario.

## 25. Snapshot và các forms của false positive

Một test có thể pass vì state từ test khác khiến expected count xuất hiện sẵn:

```java
@Test
void receivesOneOrderEvent() {
    await().untilAsserted(() ->
        assertThat(readEventCount("OrderCreated"))
            .isEqualTo(1)
    );
}
```

Nếu TestA đã để lại đúng một event, TestB có thể pass **trước khi request mới được xử lý**. Cần filter theo `scenarioId`/`eventId`, wait for completion of **current** action, rồi assert exact set:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        assertThat(readProcessedEventIds(scenarioId))
            .containsExactlyInAnyOrder(expectedEventId);
    });
```

`scenarioId` là test-owned key/correlation. Với asynchronous delivery có retries, **một row tồn tại** không chứng minh duplicate thứ hai đã xử lý; nếu test nhắm vào deduplication, phải đợi tất cả expected delivery attempts terminal. Cũng đừng dùng `Thread.sleep` để khẳng định không có event: negative assertion cần producer/relay quiescence hoặc bounded observation semantics.

### 25.1. Không chỉ so count toàn hệ thống

`COUNT(*)=3` có thể che duplicate ID A và thiếu ID B nếu không có unique constraint. Nên assert exact per-scenario ID set, business values, status transitions, outbox/inbox keys và tenant ownership. Khi fixture có seeded random IDs, log logical test keys để replay, không đoán từ sequence database.

## 26. Tái hiện nhiễm test bằng thứ tự A → B, B → A và parallel

Lỗi nhiễm thường chỉ xuất hiện khi có *execution history*. Dùng ma trận tối thiểu:

```text
B alone                -> PASS?
A alone                -> PASS?
A then B, same JVM     -> FAIL?
B then A, same JVM     -> PASS?
A/B parallel           -> Non-deterministic?
A/B in separate JVMs   -> PASS?
A/B separate JVMs
  but shared PostgreSQL -> FAIL?
```

Nếu A → B fail còn B → A pass, tìm state A để lại. Nếu separate JVMs khắc phục lỗi, nghi static/Spring context/ThreadLocal; nếu JVM mới mà vẫn fail, nghi database, Redis, Kafka, object storage hoặc side effect tồn đọng.

### 26.1. Demo static state (cố ý sai)

```java
final class CounterGlobal {
    static final AtomicInteger COUNT =
        new AtomicInteger();

    static int increment() {
        return COUNT.incrementAndGet();
    }
}

class CounterIsolationDemo {

    @Test
    void scenarioA() {
        assertThat(CounterGlobal.increment())
            .isEqualTo(1);
    }

    @Test
    void scenarioB() {
        assertThat(CounterGlobal.increment())
            .isEqualTo(1);
    }
}
```

**Đây là bài demo cố tình fail nếu hai methods cùng chạy trong một classloader**: static counter không reset giữa methods. `AtomicInteger` làm increment atomic, không tạo per-test isolation. Test class như trên **không** được thêm vào CI regression suite với kỳ vọng cả hai đều xanh. Để kiểm production global counter, assert delta per scenario/behavior theo contract hoặc tạo counter instance per invocation.

### 26.2. Test order randomization và repeatability

Randomize method/class order và chạy lại với seed/order được lưu khi fail; điều này giúp tìm dependencies nhưng **không sửa** lỗi. Rút gọn failure sequence để xác định test nào để lại state. `@RepeatedTest` cũng có thể phơi lộ cache/leak qua repeated invocations; đừng assume mỗi repetition có JVM/context mới.

## 27. Canary keys để phát hiện test lẫn state

Tạo một **synthetic, test-owned** canary:

```text
Scenario A:
    tenant=A, orderKey=it/A/<uuid>
    traceAlias=trace-A

Scenario B:
    tenant=B, orderKey=it/B/<uuid>
    traceAlias=trace-B

Assertions for B:
    cannot see A's business rows
    does not inherit A's principal/trace
    does not count A's outbox messages
    does not clear A's active work
```

Nếu một cache stale entry vẫn tồn tại nhưng filtered query không thấy, test data isolation có thể pass trong khi memory growth/leak còn. Bổ sung capacity/retention/owner metrics khi cần. Không cho canary trở thành real secret/PII trong CI logs.

### 27.1. Đừng tạo collision ngoài chủ đích

Hai tests cùng dùng `externalOrderId="order-001"` **trong một tenant cố định** trên shared DB có thể đúng là duplicate theo unique constraint. Mỗi scenario phải có tenant/run isolation; chỉ reuse business ID khi đang cố tình kiểm idempotency hoặc cùng-key contention **bên trong một scenario**.

## 28. Kiểm ThreadLocal leak trên cùng một worker thread

```java
@Test
void reusedWorkerDoesNotInheritTenant()
        throws Exception {

    ExecutorService pool =
        Executors.newSingleThreadExecutor();

    UUID tenantA = UUID.randomUUID();

    try {
        Future<?> first = pool.submit(() -> {
            tenantContext.runAs(tenantA, () -> {
                assertThat(tenantContext.current())
                    .isEqualTo(tenantA);
            });
        });

        first.get(5, TimeUnit.SECONDS);

        Future<UUID> second = pool.submit(
            tenantContext::current
        );

        assertThat(second.get(5, TimeUnit.SECONDS))
            .isNull();

    } finally {
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
            5, TimeUnit.SECONDS
        )).isTrue();
    }
}
```

`tenantContext` là test/application adapter giả định; phải có implementation `runAs/current`. Single-thread executor bảo đảm hai tasks được chạy tuần tự trên worker reuse, giúp phát hiện missing `remove()`. Thêm case `runAs` ném unchecked exception, rồi task tiếp theo vẫn không được giữ tenant cũ. Với MDC hoặc Spring Security principal, test tương tự theo contract. Với WebFlux/Reactor, chú ý subscriber context khác ThreadLocal; không block event loop bằng sleep.

## 29. Resource leak và quan sát quiescence

Một test có thể dọn rows đúng nhưng để Hikari connections, Kafka listeners hoặc scheduled workers sống. Theo dõi:

| Dấu hiệu | Nghi ngờ | Observation |
|---|---|---|
| Executor thread count tăng qua từng class | Thread leak | Active/terminated task owners |
| Hikari active không về baseline | Connection/transaction leak | Pool active, pending, timeouts |
| Kafka group members còn tăng | Consumer không stop | Group/client lifecycle |
| Cache size tăng mãi | TTL/eviction hoặc scope sai | Owned keys, capacity |
| PostgreSQL locks kéo dài | Uncommitted transactions | DB locks, waiters |
| Test A writes xuất hiện sau cleanup | Callback còn sống | Scenario ID + timestamp |
| Context reuse trỏ port đã dừng | Testcontainers lifecycle | DataSource endpoint |
| JUnit XML có evidence test B trong A | Shared collector | Test invocation ID |

Không bắt mọi global metric về zero nếu framework có thread pools/cache hợp lệ; so **test-owned resources** với baseline sau bounded quiescence.

### 29.1. Một diagnostic payload an toàn

```json
{
  "scenarioAlias": "it-order-17",
  "phase": "after-cleanup",
  "ownedPendingTasks": 0,
  "ownedDbRows": 0,
  "ownedOutboxRows": 0,
  "ownedCacheEntries": 0,
  "executorTerminated": true
}
```

Chỉ ghi observed values thật, không gán `executorTerminated=true` nếu `awaitTermination` timeout. Không log real customer identifiers hoặc credentials.

## 30. CI process isolation và JVM forks

Một CI pipeline có thể chạy nhiều Gradle/Maven test JVM processes và shards. Mỗi JVM/classloader thường có static fields khác nhau, **nhưng PostgreSQL/Redis/Kafka có thể vẫn được chia sẻ**:

```mermaid
flowchart TD
    CI["CI Pipeline"] --> S1["Shard 1 / JVM 1"]
    CI --> S2["Shard 2 / JVM 2"]
    S1 --> ST1["Static map #1"]
    S2 --> ST2["Static map #2"]
    S1 --> DB["Shared PostgreSQL"]
    S2 --> DB
    S1 --> K["Shared Kafka"]
    S2 --> K
    S1 --> R["Shared Redis"]
    S2 --> R
```

Separate JVM forks có thể che static contamination, nhưng không chứng minh singleton an toàn khi hai production requests chạy trong **cùng JVM**. Nếu tests chỉ fail khi nhiều forks/shards, nghi external state/key/cleanup race.

### 30.1. Gradle example

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    maxParallelForks = 2
    forkEvery = 0
}
```

`maxParallelForks` điều khiển số JVM forks song song; `forkEvery` thuộc lifecycle forks theo test classes. Đây là cơ chế khác JUnit parallel threads **trong** một JVM. Không giả số forks = số active JDBC connections hoặc số Kubernetes/CI workers.

### 30.2. CI namespace có hai cấp

```text
CI_RUN_ID  = pipeline-20261212
SHARD_ID   = shard-03
SCENARIO   = UUID new per invocation

Resource prefix:
  it/<CI_RUN_ID>/<SHARD_ID>/<SCENARIO>/

Within scenario:
  duplicate business key when testing idempotency

Across scenarios:
  avoid shared mutable business IDs/cache keys/consumer group
```

Thêm retry attempt/UUID khi CI rerun cùng run ID. JUnit `@ResourceLock` không khóa processes/shards bên ngoài cùng engine; shared external resource phải được namespace, cấp riêng hoặc serialized ở orchestration layer.

## 31. Kiểm production singleton đúng, không chỉ reset cho test xanh

Cần hai nhóm kiểm thử khác nhau:

**Isolation test** kiểm TestB không nhìn thấy state của TestA khi chúng độc lập. **Concurrency correctness test** kiểm hai operations có quyền tranh **cùng** resource business vẫn cho kết quả đúng trong cùng singleton/DB transaction.

### 31.1. Một singleton test nên giữ cùng bean instance

```java
@Test
void twoTenantsCannotShareOrderCacheEntry() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();
    String key = "same-business-key";

    boolean firstA = cache.markFirst(tenantA, key);
    boolean firstB = cache.markFirst(tenantB, key);

    assertThat(firstA).isTrue();
    assertThat(firstB).isTrue();
}
```

Nếu chèn `cache.clear()` giữa A và B hoặc dùng `@DirtiesContext` để thay bean, test không còn bắt được lỗi thiếu tenant trong cache key. Một production idempotency/cache implementation cần key scope đúng; nếu effect đòi durable guarantee, phải kiểm database ledger sau restart, không chỉ `ConcurrentHashMap`.

### 31.2. Test concurrent requests cần synchronization đúng vị trí

Hai `Future` cùng start gate giúp cùng bắt đầu gần nhau, nhưng chưa chắc cùng đọc phiên bản DB. Nếu muốn tái tạo read–modify–write race, đặt test-only barrier **sau read, trước write** và không đặt sau `SELECT FOR UPDATE` lock trên cùng row (sẽ tạo deadlock giả). Đợi cả futures terminal, kiểm committed DB invariant và exact outbox/event IDs.

## 32. Mười lăm câu hỏi isolation cho bất kỳ resource nào

1. Ai tạo state?
2. Ai đọc/ghi? Threads/processes nào?
3. Lifetime của state là method, context, JVM hay external system?
4. Key có đủ tenant, scenario, business revision và region không?
5. Hai tests có thể dùng cùng key ngoài chủ đích không?
6. Cache còn state sau khi DB cleanup không?
7. Worker async còn viết sau test method không?
8. Cleanup có xóa dữ liệu của test khác không?
9. Có state ở ThreadLocal, static singleton, DI bean và broker cùng lúc không?
10. Test fail/timeout/kill process thì ai cleanup?
11. JUnit locks có bao phủ mọi processes không?
12. Assertions dùng exact per-scenario IDs hay global counts?
13. Error evidence có ghi attempt/owner mà không lộ PII không?
14. Có test chính production behavior trên cùng singleton với nhiều requests không?
15. Test chạy riêng, đảo thứ tự, full suite và parallel có cùng business invariants không?

Nếu chỉ trả lời “test được bọc `@Transactional`”, đó không giải quyết phần lớn câu hỏi.

## 33. Scenario helper sở hữu resources và cleanup đúng thứ tự

```java
final class OrderScenario implements AutoCloseable {

    private final UUID tenantId = UUID.randomUUID();
    private final List<Future<?>> workers = new ArrayList<>();
    private final OrderTestRepository repo;
    private final ExecutorService pool;

    OrderScenario(
            OrderTestRepository repo,
            ExecutorService pool) {
        this.repo = repo;
        this.pool = pool;
    }

    UUID tenantId() {
        return tenantId;
    }

    void track(Future<?> task) {
        workers.add(task);
    }

    @Override
    public void close() throws Exception {
        for (Future<?> task : workers) {
            if (!task.isDone()) task.cancel(true);
        }

        pool.shutdownNow();

        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test workers still active"
            );
        }

        repo.deleteOutboxForTenant(tenantId);
        repo.deleteOrdersForTenant(tenantId);
    }
}
```

`OrderTestRepository` là test helper giả định, xóa rows theo tenant owner và FK order. `pool` trong ví dụ phải **thuộc scenario**; không shutdown application-shared executor. Nếu worker không dừng trong deadline, đừng xóa rows trong lúc task có thể ghi thêm; báo cleanup failure và để test-owned container teardown xử lý. Không nuốt cleanup errors.

### 33.1. Một test không được xóa tất cả rows sau class

`@AfterAll` gọi `TRUNCATE orders CASCADE` trên shared DB có thể chạy khi test class khác đang dùng database. Xóa theo owned tenant/scenario, hoặc chỉ teardown entire database/schema khi không còn dependents và namespace nằm trong quyền sở hữu test.

## 34. Ma trận kiểm thử cô lập state và parallel execution

Các tình huống sau được phân theo tầng. Không cần chạy tất cả dưới dạng end-to-end: nhiều lỗi có thể bắt bằng JUnit/Spring context-level tests trước khi chạy tới PostgreSQL hoặc Kafka thật.

| ID | Tình huống | Bằng chứng/assertion |
|---|---|---|
| I01 | Hai tests dùng chung `static int` | Không dựa vào counter tuyệt đối |
| I02 | `static final Map` có mutation | Test xác nhận map tồn tại qua methods |
| I03 | Static registry `clear` trong parallel | Không xóa entries test khác |
| I04 | Global `AtomicInteger` thread-safe | Vẫn cần scope hoặc delta |
| I05 | `@TestInstance(PER_CLASS)` mutable list | Mỗi test invocation độc lập |
| I06 | `PER_METHOD` nhưng static field chung | Không nhầm new test instance với static reset |
| I07 | Parameterized invocations chia fixture | Per-invocation IDs hoặc lifecycle có chủ đích |
| I08 | `@Nested`/static JUnit extension | Collector theo invocation |
| I09 | Spring context cache reuse | Singleton state không nhiễm unrelated test |
| I10 | Test đổi active profile/properties | Cache key và config rõ |
| I11 | `@DirtiesContext` sau class | Context mới, static/DB vẫn đúng scope |
| I12 | Dùng `@DirtiesContext` để che cache bug | Same-bean business test vẫn fail khi sai |
| I13 | JUnit `@ResourceLock` cho Locale | Có mutual exclusion với tests tham gia |
| I14 | `@Isolated` cho legacy global state | Scope/limitations được ghi rõ |
| I15 | Two Gradle JVM forks | Static maps tách, DB/Redis vẫn shared |
| I16 | Two CI shards same tenant | Tránh collision bằng scenario namespace |
| I17 | Same external ID in two tenants | No cross-tenant cached response |
| I18 | Two requests same tenant/same operation key | Idempotency đúng contract |
| I19 | Singleton chứa `currentTenantId` | Concurrent requests không lẫn tenant |
| I20 | Singleton mutable report buffer | Không trộn rows từ requests |
| I21 | `ConcurrentHashMap` key thiếu tenant | Test phát hiện leakage |
| I22 | Cache key thiếu currency/revision | Không dùng giá cũ/sai scope |
| I23 | Cache invalidation sau price change | Không clear cache giữa hành động cần kiểm |
| I24 | Cache TTL qua time boundary | Clock/ticker và retention đúng |
| I25 | Cache returns mutable DTO | Defensive copy/immutable snapshot |
| I26 | Global `Locale` mutate + restore | Không để test khác đọc intermediate state |
| I27 | `System.setProperty` ảnh hưởng client config | Bean state/config source đúng |
| I28 | `TimeZone.setDefault` dưới parallel | Resource lock hoặc injected zone |
| I29 | Static clock mock chưa close | Test sau thấy clock đúng |
| I30 | Shared Mockito mock invocations | Không tính calls TestA vào TestB |
| I31 | Mock reset trong khi TestB đang gọi | Không làm mất stubbing/invocations |
| I32 | `ThreadLocal` tenant sau success | Worker reuse không giữ tenant |
| I33 | `ThreadLocal` tenant sau exception | Finally restore/remove |
| I34 | MDC trace trong worker pool | Request B không giữ trace A |
| I35 | Spring Security principal trong async | Không dùng identity sai |
| I36 | `@Transactional` test seed chưa commit | Workers thấy committed fixture |
| I37 | Worker commit sau test rollback | Cleanup committed rows theo owner |
| I38 | PostgreSQL sequence gaps | Không hardcode sequence IDs |
| I39 | TestA `@AfterEach` truncate DB | Không xóa TestB's rows |
| I40 | Unique operation key giữa CI shards | Key scope/owner đúng |
| I41 | DB lock chưa release sau test | Connection/transaction cleanup |
| I42 | Hikari pool active tăng qua suite | Không leak connections |
| I43 | `@Scheduled` worker chạy sau teardown | Stop/join, no late writes |
| I44 | `@Async` future trả trước business commit | Chờ terminal outcome đúng |
| I45 | Kafka group offsets từ test khác | Group/topic isolation |
| I46 | Kafka duplicate event/inbox | Đợi cả hai deliveries terminal |
| I47 | Redis `FLUSHDB` trên shared container | Cleanup scoped keys |
| I48 | Redis distributed lock stale owner | Không dựa vào JVM static lock |
| I49 | WireMock recorded requests từ TestA | TestB chỉ đếm own calls |
| I50 | Object storage prefix bị reuse | No overwrite/cleanup cross-worker |
| I51 | Spring context trỏ container đã stop | Lifetime/cache alignment |
| I52 | Static scheduler giữ context đã đóng | Shutdown và no thread leak |
| I53 | Test pass vì event cũ count==1 | Exact event IDs per scenario |
| I54 | Same JVM A→B vs B→A | Không order dependency |
| I55 | Parallel tests nhưng executor size 1 | Không fake race/await deadlock |
| I56 | Lỗi chỉ trong suite/CI | Có resource ownership diagnostics |
| I57 | Cleanup timeout bị nuốt | Test reports leaked worker |
| I58 | Metrics global counter không reset | Assert scenario-specific delta |
| I59 | Report evidence trộn scenarios | Collector per invocation |
| I60 | Repeated randomized order run | Stable domain invariants |
| I61 | Connection string/credential bị log | Safe diagnostics only |
| I62 | Same logical case seed trên hai shards | Payload replay, physical IDs độc lập |
| I63 | MockMvc dùng singleton app + two requests | Auth/tenant response đúng |
| I64 | Concurrent static cache invalidation | No cross-scenario clear |
| I65 | Test failure trước cleanup | Finally/teardown vẫn đúng |
| I66 | Fork/test process bị kill | Container/namespace cleanup fallback |
| I67 | Reuse a global static `Set` for already-seen emails | Không bleed tenant/business scope |
| I68 | `Testcontainers @Container` per-class + cached context | Không connect stale mapped port |
| I69 | Test-only probe global latch | Scope by scenario, no cross-test release |
| I70 | One test's reset makes another false green | Ownership-aware cleanup |

### 34.1. Đặt mỗi tình huống ở tầng phù hợp

- **JUnit unit/integration harness (I01–I08, I13–I15, I26–I35):** kiểm static, test lifecycle, locks và ThreadLocal với thời gian chạy ngắn.
- **Spring component/context (I09–I12, I17–I25, I30–I32):** kiểm same bean và domain scope, không phải cứ new context mới pass.
- **PostgreSQL/Testcontainers (I36–I44, I51, I63, I68):** kiểm commit, uniqueness, pool và container lifecycle.
- **External systems (I45–I50, I62):** dùng Kafka/Redis/stub/storage tương ứng, với test-owned resources.
- **CI/property tests (I53–I70):** kiểm order dependence, parallelism, cleanup, diagnostics và replay.

Ma trận này là định hướng coverage, không phải danh sách API tests bắt buộc cho mọi dự án. Chọn những rủi ro thật của hệ thống và **giữ tuyên bố giới hạn** cho từng bài.

## 35. Bảng chẩn đoán và quy trình khoanh vùng nhiễm state

| Triệu chứng | Giả thuyết hàng đầu | Xác minh |
|---|---|---|
| Test B fail sau A, nhưng pass riêng | Static/singleton/cache | Repeat A→B/B→A, inspect keys |
| B fail sau A dù Spring context khác | Static/external state | Context ID vs JVM/static/DB |
| Chạy JVM fork mới là hết lỗi | In-memory JVM state | Static/MDC/context lifecycle |
| Chạy JVM mới vẫn lỗi | Shared DB/Redis/Kafka | Tenant/topic/group and cleanup |
| Không fail tuần tự, chỉ fail song song | Cleanup race/thread safety | Trace writes, shared reset hooks |
| Cross-tenant data xuất hiện trong response | Singleton field/key thiếu tenant | Same-bean concurrent requests |
| Count toàn DB quá lớn | Fixtures từ tests khác | Query per scenario ID |
| Kafka event thiếu ở test B | Shared consumer group offsets | Group assignment/offsets |
| Kafka duplicate trong test B | TestA pending relay hoặc retries | Event IDs and terminal attempts |
| `Connection refused` trên suite | Cached context trỏ stopped container | DataSource mapped port |
| Hikari pool exhaustion | Leaked connections/long transactions | Active/pending, thread dump |
| MDC trace ID sai | Worker ThreadLocal chưa clear | Same executor thread replay |
| Authentication subject sai | SecurityContext propagation leak | Worker principal before/after |
| `@DirtiesContext` làm suite chậm | Context churn lớn | Cache hit/miss và init cost |
| Cache clear làm test B fail | Global reset không scoped | Cleanup owner IDs |
| TestB pass trước khi event thực đến | Existing stale event | Correlate exact event ID |
| Global Locale thay đổi khi test khác chạy | JVM-wide mutation | Resource lock/DI |
| Mockito verify thấy calls cũ | Shared mock invocation history | Mock lifecycle/reset |
| Thread count tăng sau suite | Static executor/lifecycle leak | Active tasks and shutdown |
| Same seed tạo key trùng trong CI | Physical ID gắn seed cố định | Separate namespace |
| Database rows xuất hiện sau cleanup | Async writer còn chạy | Stop/join before delete |

### 35.1. Quy trình điều tra từng tầng

1. **Tái hiện:** chạy B riêng, A→B, B→A, rồi A/B parallel trong cùng JVM; ghi test IDs và failure stage.
2. **Xác định scope:** static/classloader, Spring context, ThreadLocal, DB, Redis, broker hoặc object storage.
3. **Ghi đúng business IDs:** tenant, scenario, operation/event aliases và keys đã được phép log; tránh raw PII.
4. **Quan sát state:** kiểm committed rows, cache keys, active workers, listener offsets và instance identity.
5. **Đối chiếu lifetimes:** test method return, context eviction, JVM fork, container stop và async callback completion.
6. **Tìm writer ngoài owner:** ai đã insert/clear/reset/schedule tại thời điểm TestB fail?
7. **Sửa root cause:** stateless singleton, scoped cache key, per-test mock, injection/cleanup hoặc isolated external namespace.
8. **Bổ sung regression:** same-bean cross-tenant case và sequence/parallel tests để bug không tái xuất.
9. **Kiểm toàn suite:** chạy parallel cùng CI sharding/versions; quan sát leaks/cleanup.
10. **Giữ diagnostics vừa đủ:** không dump credentials, full HTTP payload hoặc static maps chứa PII.

### 35.2. Cẩn thận với timeouts

`Thread.sleep(1000)` và tăng timeout không giải quyết cache key sai. Với asynchronous effects, dùng Awaitility/bounded futures dựa trên business outcome, sau đó stop writers và cleanup. Với deadlock pool/lock, timeout là **tín hiệu để điều tra**, không phải phần được phép “ignore và tiếp tục”.

## 36. Bài thực hành tổng hợp: hai tenants, cùng singleton, nhiều CI workers

**Bối cảnh:** hệ thống đặt hàng có `OrderService` singleton, `@Cacheable` đọc giá, PostgreSQL `orders`/`order_outbox`, Kafka consumer xử lý `OrderCreated` và Redis dùng cho rate limiting. Hai tenants A/B có sản phẩm cùng SKU nhưng giá khác nhau; các tests chạy trên CI bốn shards.

### 36.1. Business contract

```text
Given:
  Tenant A has product SKU-7, price=1000.
  Tenant B has product SKU-7, price=2000.
  Each tenant has its own rate limit and order keys.
  Same Spring context processes both tenants.

When:
  A creates order A-1.
  B creates order B-1.
  A changes product price and creates A-2.

Then:
  A-1 uses price 1000.
  B-1 uses price 2000.
  A-2 uses updated price after invalidation.
  Order rows are isolated by tenant.
  Outbox events reference correct tenant/order.
  No cached tenant/principal/trace leaks.
```

### 36.2. Thiết kế sai để phát hiện

```java
@Service
final class UnsafePricingService {

    private final Map<String, BigDecimal> cache =
        new ConcurrentHashMap<>();

    BigDecimal price(UUID tenantId, String sku) {
        return cache.computeIfAbsent(
            sku,
            ignored -> loadFromDb(tenantId, sku)
        );
    }
}
```

`ConcurrentHashMap` vẫn thread-safe, nhưng cache key thiếu tenant. Test trong cùng Spring context chạy A trước B sẽ bắt bug. Nếu TestB được cho riêng context và cache rỗng, nó có thể pass giả.

### 36.3. Một cách sửa thiết kế

```java
record PriceKey(UUID tenantId, String sku, long revision) {}

@Service
final class ScopedPricingService {

    private final ConcurrentMap<PriceKey, BigDecimal> cache =
        new ConcurrentHashMap<>();

    BigDecimal price(
            UUID tenantId, String sku, long revision) {

        PriceKey key =
            new PriceKey(tenantId, sku, revision);

        return cache.computeIfAbsent(
            key,
            ignored -> loadFromDb(tenantId, sku)
        );
    }
}
```

Bài tập yêu cầu quyết định **revision** được cấp thế nào, invalidation khi giá đổi và behavior của retry. Key theo revision là một lựa chọn; không mặc định vô hạn versions trong cache — cần eviction/TTL/size policy. Nếu `loadFromDb` trả null, `computeIfAbsent` không cache null, nên missing product behavior phải được định nghĩa rõ.

### 36.4. JUnit integration test kiểm cả A và B trong cùng method

```java
@Test
void cachedPricesDoNotLeakBetweenTenants() {
    UUID tenantA = createTenantWithProduct(
        "SKU-7", new BigDecimal("10.00")
    );
    UUID tenantB = createTenantWithProduct(
        "SKU-7", new BigDecimal("20.00")
    );

    BigDecimal a = pricing.price(
        tenantA, "SKU-7", 1L
    );

    BigDecimal b = pricing.price(
        tenantB, "SKU-7", 1L
    );

    assertThat(a).isEqualByComparingTo("10.00");
    assertThat(b).isEqualByComparingTo("20.00");
}
```

`createTenantWithProduct` là helper giả định tạo/commit rows qua PostgreSQL; `pricing` là Spring-managed bean, **không phải object new mỗi call**. Test không gọi `cache.clear()` giữa A và B. Khi failure, ghi tenant aliases/versions, không ghi sensitive tenant/customer details.

### 36.5. Mở rộng với two concurrent HTTP requests

Trong `@SpringBootTest(webEnvironment=RANDOM_PORT)`, hai clients gửi requests vào **cùng singleton** với auth riêng, mỗi request có `tenantId` riêng. Dùng CountDownLatch ready/start để tránh submit tuần tự nhưng không tuyên bố same-read race nếu chưa instrument tại boundary.

Assert:
- Response status/error code của mỗi client đúng.
- Không có cross-tenant records trong committed PostgreSQL rows.
- Không có event của A mang subject/order của B.
- JWT/auth headers không bị reuse giữa requests/threads.
- Price cache key được tạo theo tenant/revision.
- Background workers đã terminal trước cleanup.
- Một integration test khác, chạy sau đó trong same context, có state independent của riêng mình.

### 36.6. Mở rộng CI bốn shards

```text
CI_RUN_ID   = pipeline-17
SHARD_ID    = 0..3
SCENARIO_ID = UUID per invocation

PostgreSQL:
  tenantId per scenario
  order IDs per scenario

Redis:
  it/<run>/<shard>/<scenario>/rate-limit

Kafka:
  group-id per scenario (if consumer isolation needed)
  event ID per logical operation

Object storage:
  it/<run>/<shard>/<scenario>/
```

Chạy các scenarios song song và thêm deliberate failure/timeout. Không xóa shared table, `FLUSHDB` Redis hoặc reset Kafka group của shard khác. Thêm diagnostic báo `ownedDbRows=0` và `ownedTasks=0` **sau** cleanup, với giá trị thật. Nếu một test còn worker không dừng, fail cleanup và quarantine test-owned container/namespace thay vì phá resources khác.

### 36.7. Tiêu chí hoàn thành lab

- Test A/B pass cùng Spring singleton/context, không cần `@DirtiesContext` giữa hai tenants.
- Việc sửa cache key có test bắt bug cũ.
- Committed rows, outbox và consumer applied effects đúng tenant.
- Threads/Context/Redis/Kafka groups được cấp owner rõ.
- Không còn late writes sau teardown.
- Chạy riêng, toàn suite, đảo thứ tự và parallel đều giữ invariant.
- Lỗi khi inject cố ý state leak được phát hiện với safe diagnostic đủ replay.

## 37. Quyết định khắc phục: đổi thiết kế, reset hay isolate?

Một lỗi chỉ xuất hiện khi tests chạy song song có thể sửa bằng nhiều cách, nhưng mức giá và khả năng che bug khác nhau:

| Biện pháp | Khi phù hợp | Điều **không** giải quyết |
|---|---|---|
| Stateless service / immutable data | State vốn thuộc một request | Không xóa data durable cũ |
| Key cache theo tenant/version | Business state có scope rõ | Không xử lý sai invalidation policy |
| DI `Clock`/`Locale`/configuration | Tránh mutate global JVM | Không điều phối external broker |
| Fixture ID/tenant per invocation | Tests có thể share database engine | Không chống worker viết sau cleanup |
| Scoped cleanup theo scenario | Data có owner rõ | Không rollback side effect đã gửi |
| Test-owned mock/stub | API contract tests | Không thay real provider semantics |
| Await and quiesce async tasks | Cleanup gặp delayed work | Không tự làm business operation idempotent |
| `@ResourceLock` | Một JVM test engine dùng global resource | Không khóa forks/CI shards khác |
| `@Isolated` | Legacy class cần cách ly ở JUnit level | Không đổi external resource scope |
| `@DirtiesContext` | Context-level mutation khó restore | Không xóa static/Redis/Kafka/DB |
| Separate JVM fork | Classloader/JVM static khó reset | Không xóa shared DB/cache/broker |
| Per-test container | Dependency state khó scope, test cần engine thật | Chi phí startup/CPU và không sửa design production |
| Shared container + per-scenario namespace | Parallel CI tiết kiệm resources | Cần cleanup và policy chặt |
| Durable idempotency ledger | Restart/retry cần state xuyên process | External effects vẫn cần idempotency/reconciliation |
| Disable all parallel execution | Biện pháp cách ly tạm cho suite legacy | Che race và kéo dài CI |

### 37.1. Ưu tiên sửa nguyên nhân production trước

Nếu bug nằm ở `currentTenantId` mutable field của singleton, **đổi sang request-local variable** là sửa đúng. Nếu bug do TestA để lại fixture order ngoài phạm vi, sửa test ownership. Nếu cache thiếu tenant, sửa key. Nếu thread pool callback còn sống, sửa completion/teardown. `@DirtiesContext` chỉ nên là biện pháp có lý do khi context thực sự bị thay đổi không thể restore.

### 37.2. Một test phải nói rõ phạm vi chứng minh

- “Cùng test method, hai tenants dùng một singleton bean: không cross-tenant leak” khác với “hai tests chạy ở contexts khác nhau đều pass”.
- “Hai executor threads nhận đúng principal/tenant” khác với “hai HTTP authenticated clients đi qua real web server”.
- “Một PostgreSQL container tách dữ liệu theo tenant” khác với “một PostgreSQL instance hoàn toàn mới per test”.
- “JVM forks không có static contamination” khác với “distributed cache behavior đúng”.
- “Worker finished” khác với “outbox event đã publish và consumer applied”.

Tuyên bố kiểm thử phải bám vào boundary quan sát thật, không phóng đại từ một test chỉ chạy tuần tự.

## 38. Câu hỏi tự đánh giá

1. Test contamination là gì? Vì sao nó có thể xảy ra dù database đã được cleanup?
2. Một `static field` sống theo test method hay classloader/JVM?
3. `static final Map` có chắc bất biến không?
4. Sự khác nhau giữa Spring singleton và Java static singleton là gì?
5. `@TestInstance(PER_METHOD)` có làm Spring singleton được tạo mới mỗi method không?
6. `@TestInstance(PER_CLASS)` thay đổi vòng đời instance fields thế nào?
7. `@ParameterizedTest` dùng cùng mutable field có thể gây nhiễm ra sao?
8. Vì sao `ConcurrentHashMap` có thể thread-safe nhưng vẫn cross-tenant?
9. Một singleton chứa `currentTenantId` gây rủi ro gì khi hai HTTP requests đồng thời?
10. Tại sao local variables phù hợp hơn mutable singleton fields cho request state?
11. `AtomicInteger` bảo đảm điều gì và không bảo đảm điều gì?
12. Vì sao static idempotency map không đủ cho restart/remote service retries?
13. Cache key cần những dimensions nào khi giá phụ thuộc tenant, currency và revision?
14. Vì sao clear cache trước khi assert có thể che bug invalidation?
15. Spring TestContext cache tái sử dụng `ApplicationContext` như thế nào?
16. Hai `@SpringBootTest` classes có luôn chia sẻ cùng một context không?
17. `@DirtiesContext` có xóa Java static map không?
18. `@DirtiesContext` có reset Kafka group offsets hoặc PostgreSQL rows không?
19. Vì sao JUnit static `@Container` đôi khi xung đột Spring cached context?
20. Tại sao context cleanup không đảm bảo tự tạo thread đã dừng?
21. `@ResourceLock` bảo vệ phạm vi nào?
22. Một resource lock JUnit có bảo vệ hai Gradle forks/CI shards không?
23. Khi nào dùng `@Isolated` thay vì `@ResourceLock`?
24. Vì sao restore `Locale.setDefault` trong finally chưa đủ khi tests parallel?
25. `System.setProperty` có thể làm singleton client trỏ nhầm endpoint thế nào?
26. ThreadLocal có thể giữ tenant cũ khi worker thread được reuse vì sao?
27. Khi nào cần `ThreadLocal.remove()` và khi nào nên restore previous value?
28. MDC trace ID và Spring SecurityContext có thể leak qua executor thế nào?
29. `@WithMockUser` của JUnit thread có tự đi vào arbitrary worker thread không?
30. Vì sao Mockito mock có thể giữ invocation history giữa tests?
31. Reset shared mock trong parallel suite có thể làm sai test khác thế nào?
32. Static mocking với `MockedStatic` cần được cleanup bằng cơ chế nào?
33. `@Transactional` ở test method có tự rollback writes của worker threads không?
34. Vì sao fixture phải commit trước khi worker đọc?
35. TestA cleanup rows khi scheduler còn chạy gây lỗi gì cho TestB?
36. Vì sao `Future.cancel(true)` không bảo đảm JDBC call đã dừng?
37. Shared Redis `FLUSHDB` trên CI có an toàn không?
38. Hai Kafka tests dùng cùng consumer group có thể ảnh hưởng nhau thế nào?
39. Vì sao một event cũ làm test `COUNT(*)==1` pass giả?
40. Làm sao phân biệt bug static JVM với bug shared PostgreSQL?
41. Chạy A→B, B→A và hai tests parallel giúp điều tra khác nhau ra sao?
42. Vì sao JVM fork mới có thể che production singleton bug?
43. Test cùng business seed có cần cùng physical tenant ID trên mọi shard không?
44. Khi nào một container shared là phù hợp hơn per-test container?
45. Một `@AfterAll` truncate toàn DB có thể tạo race với class khác không?
46. Phạm vi cleanup nào an toàn nhất cho test-owned order/outbox data?
47. Test canary theo tenant/scenario cần kiểm những side effects nào?
48. Vì sao `@DirtiesContext` toàn suite làm CI chậm nhưng chưa chắc tăng độ đúng?
49. Nếu cache đúng scope nhưng memory vẫn tăng vô hạn, còn cần kiểm gì?
50. Làm thế nào chứng minh một test không nhiễm state test khác **và** vẫn bắt được bug concurrency production?

## 39. Checklist trước khi bật kiểm thử tích hợp song song trong CI

- [ ] Từng test có business invariant và resource owner rõ ràng.
- [ ] Static fields/registries có mutable state đã được rà soát.
- [ ] `static final` collections không bị coi nhầm là immutable.
- [ ] Stateless Spring singleton được ưu tiên cho per-request logic.
- [ ] Không lưu tenant, current user, request buffer hoặc last error trong mutable singleton field.
- [ ] Cache keys chứa đủ tenant, business identity, currency/version khi contract yêu cầu.
- [ ] Cache invalidation có test riêng, không clear giữa action và assertion.
- [ ] State có chủ ý tích lũy (metrics/cache) được assert theo delta/owned keys, không absolute global count.
- [ ] `@TestInstance` lifecycle được chọn rõ khi có mutable instance fields.
- [ ] `@ParameterizedTest`/`@Nested`/extensions không chia sẻ fixture ngoài ý muốn.
- [ ] Test methods độc lập, không dựa vào `@Order` để truyền state.
- [ ] Một workflow stateful create→cancel nằm trong cùng scenario hoặc có preconditions/cleanup rõ.
- [ ] Spring TestContext cache key/lifecycle được hiểu cho các test classes chính.
- [ ] `@DirtiesContext` chỉ dùng khi cần, không coi là cleanup mọi thứ.
- [ ] Testcontainers lifetime đủ dài cho cached Spring contexts còn sống.
- [ ] Không hardcode mapped container ports cho nhiều CI workers.
- [ ] Global `Locale`, `TimeZone`, `System.properties`, log config và static Clock được hạn chế.
- [ ] Nếu buộc mutate JVM globals, restore trong `finally` và serialize tests liên quan.
- [ ] `@ResourceLock` names/access modes được dùng nhất quán trên các tests cùng resource.
- [ ] Không giả JUnit resource locks bảo vệ Gradle forks hoặc CI shards khác nhau.
- [ ] `@Isolated` chỉ dùng với lý do và phạm vi rõ.
- [ ] `ThreadLocal` tenant/context được restore/remove sau success và exception.
- [ ] MDC trace/correlation được cleanup khi executor worker reuse.
- [ ] Spring SecurityContext không vô tình truyền principal test A sang task B.
- [ ] Không rely vào `@WithMockUser` của test thread cho real HTTP clients khác thread.
- [ ] Mutable mock invocation history và stubbing có scope theo test hoặc reset policy rõ.
- [ ] Static mocks `MockedStatic` được close trong `try-with-resources`.
- [ ] Reset shared mock không chạy đồng thời với test khác dùng mock.
- [ ] Test-owned thread pools có bounded shutdown/await termination.
- [ ] Background `@Async`/`@Scheduled` jobs được chờ terminal hoặc dừng trước cleanup.
- [ ] Cleanup failure được báo rõ, không nuốt timeout.
- [ ] Mọi HTTP/database/message assertions chờ đúng business completion boundary.
- [ ] Không dùng `Thread.sleep` làm bằng chứng task đã hoàn tất.
- [ ] PostgreSQL fixture rows đã commit trước khi worker threads đọc.
- [ ] Không dựa vào test-thread `@Transactional` để rollback worker commits.
- [ ] DB cleanup dùng tenant/run/scenario predicate, không `TRUNCATE` shared table.
- [ ] FK cleanup order được hiểu, outbox/inbox rows dọn theo owner.
- [ ] Unique constraints và indexes vẫn bật như production risk.
- [ ] Không hardcode sequence-generated IDs; đọc IDs thực từ DB.
- [ ] Redis cache keys/locks có test-owned namespace và cleanup đúng phạm vi.
- [ ] Không `FLUSHDB` Redis chia sẻ hoặc xóa topic/group Kafka của test khác.
- [ ] Kafka topics/consumer groups/event IDs có ownership rõ.
- [ ] WireMock/HTTP stub journals không trộn records từ nhiều tests.
- [ ] Object storage keys/versions có prefix do CI run/shard/scenario sở hữu.
- [ ] Test khác không thể đọc hoặc xóa data của test hiện tại ngoài business contract.
- [ ] Test dùng cùng Spring singleton để kiểm cross-tenant independence có chủ đích.
- [ ] Có test concurrent requests nếu production singleton phải thread-safe.
- [ ] JUnit parallel configuration và Gradle parallel forks được hiểu là hai tầng khác nhau.
- [ ] Suite chạy cùng JVM, đảo thứ tự A→B/B→A, repeat và parallel không đổi invariant.
- [ ] Separate JVM/process tests được dùng khi cần phân biệt state trong/ngoài JVM.
- [ ] Kết quả expected/actual được kiểm exact per-scenario IDs, không chỉ global COUNT.
- [ ] False positive do stale event/cache được loại trừ bằng correlation/terminal markers.
- [ ] Test fixture seed độc lập với physical namespace của CI worker.
- [ ] Fault injection hooks/CountDownLatch/Barriers có scope theo scenario, không static global.
- [ ] Active workers, connection pool, cache owner keys và consumer handles được quan sát khi lỗi.
- [ ] Không upload full HTTP payload/credential/PII để debug contamination.
- [ ] Exception/timeout ghi đủ owner, failure stage, context ID và config aliases an toàn.
- [ ] Không khắc phục flaky test bằng tăng sleep/timeout trước khi xác định root cause.
- [ ] Phân biệt bài kiểm isolation của tests với bài kiểm correctness của production singleton.
- [ ] Người đọc biết test đã chứng minh điều gì và còn giả định gì về JVM/context/broker.

## Kết luận

**Nhiễm test xảy ra khi một bài kiểm nhìn thấy trạng thái không thuộc quyền sở hữu của nó hoặc chịu ảnh hưởng từ tác vụ còn sống của bài trước.** Java `static` fields, Spring singleton beans, global configuration, ThreadLocal, Mockito mocks, context cache và schedulers đều có thể giữ trạng thái lâu hơn một test invocation. `ConcurrentHashMap`, `AtomicInteger` hoặc `@Transactional` chỉ xử lý một khía cạnh nhất định; không tự tạo per-test isolation.

Cách khắc phục bền vững là **đưa dữ liệu request vào local variables/immutable objects, đặt key cache và idempotency theo đúng business scope, tạo fixture per scenario, chờ async workers hoàn tất và cleanup đúng resource owner**. JUnit `@ResourceLock` hoặc `@Isolated` hữu ích khi bắt buộc thao tác tài nguyên chung trong một test engine; `@DirtiesContext` hữu ích với context-level mutation nhưng không thay reset static, database, Redis hay Kafka. Nhiều CI JVM forks có thể có static memory riêng trong khi vẫn dùng chung external state, vì vậy parallel execution phải được đánh giá ở cả hai tầng.

Trong **integration test bằng JUnit, Spring TestContext và PostgreSQL Testcontainers**, hãy kiểm cùng một Spring singleton xử lý độc lập nhiều tenants và đồng thời nhiều requests, assert committed database rows/outbox/event IDs theo đúng scenario, rồi chạy lại tests đơn lẻ, đảo thứ tự và song song. Khi mọi state có phạm vi, lifetime và đường cleanup rõ ràng, bộ test vừa bắt được lỗi concurrency thật của hệ thống vừa tránh **false positive, false negative và flakiness do chính các bài kiểm thử làm nhiễm lẫn nhau**.





