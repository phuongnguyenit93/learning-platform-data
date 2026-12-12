# Chạy riêng, chạy toàn suite và đảo thứ tự để tìm dependency ẩn

## 1. Một test xanh riêng lẻ chưa chứng minh test độc lập

Trong chương **Cô lập và thực thi song song** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là thiết kế integration test để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp suite ổn định trong CI.

Hãy hình dung một test kiểm tra API tạo hóa đơn:

```text
InvoiceApiIntegrationTest
  -> POST /invoices
  -> InvoiceService
  -> PostgreSQL
  -> outbox event
  -> HTTP response 201
```

Khi chạy riêng, test pass. Khi chạy cả suite, test có lúc fail vì:

- Một test trước đã tạo invoice dùng cùng mã `INV-001`.
- Test khác thay đổi `TimeZone.setDefault(...)` và không khôi phục.
- Kafka consumer từ test trước vẫn đang chạy và lấy event của test hiện tại.
- Một static cache giữ `tenantId` cũ.
- Một `MockWebServer` còn request trong queue, khiến test sau đọc nhầm response.
- Test method được chạy song song và cùng gọi `TRUNCATE invoices`.
- Spring TestContext tái sử dụng context có bean giữ endpoint của container đã dừng.
- Một test chạy sau giả định sequence database bắt đầu từ 1.

Những vấn đề này là **hidden test dependencies** — phụ thuộc giữa các tests không thể hiện trong tên test hoặc dữ liệu đầu vào trực tiếp.

Mục tiêu bài học là phát hiện và loại bỏ các phụ thuộc đó bằng ba cách chạy có chủ đích:

1. **Chạy riêng:** kiểm tra một test có đủ precondition và cleanup không.
2. **Chạy toàn suite:** tìm shared state, resource collision, lifecycle và tác động thứ tự.
3. **Đảo thứ tự/ngẫu nhiên hóa:** tìm test đang dựa vào một test khác chạy trước hoặc để lại state.

Sau bài, người học có thể xác định ownership của fixture, cô lập database/HTTP/Kafka/filesystem, quản lý Spring context và background threads, bật parallel execution an toàn, lưu seed để tái hiện lỗi và phân biệt lỗi sản phẩm với lỗi test harness.

> **Nguyên tắc:** mỗi test phải tự thiết lập dữ liệu và điều kiện nó cần, quan sát đúng tài nguyên nó sở hữu, rồi kết thúc mọi công việc do nó khởi tạo. Chạy riêng, chạy suite và đảo thứ tự là ba phép thử bổ sung cho nhau; không phép nào thay thế hai phép còn lại.

## 2. Hidden dependency là gì?

Một test có hidden dependency khi kết quả của nó phụ thuộc vào **trạng thái do một test khác tạo ra** hoặc vào một yếu tố môi trường không được khai báo/kiểm soát.

### 2.1. Phụ thuộc dữ liệu

| Ví dụ | Vì sao nguy hiểm | Dấu hiệu |
| --- | --- | --- |
| Cùng `email = user@example.test` trong DB | Unique constraint bị tranh chấp | Chạy riêng pass, suite fail duplicate key. |
| Test B cần row do test A tạo | B không tự chuẩn bị fixture | Đảo thứ tự thì B fail. |
| Sequence/identity được giả định bắt đầu từ 1 | Các tests trước đã consume sequence | Assert ID cố định fail khi chạy suite. |
| Query không filter tenant/test ID | Đọc nhầm rows cũ | Count lớn hơn dự kiến, test phụ thuộc thứ tự. |
| Dùng chung dedupe/idempotency key | Provider fake hoặc DB coi request mới là duplicate | Test sau không tạo effect. |

### 2.2. Phụ thuộc trạng thái process/JVM

- Static mutable field, singleton cache hoặc global registry.
- `System.setProperty`, `System.setProperties`, `Locale.setDefault`, `TimeZone.setDefault`.
- Default `Clock`/timezone/charset hoặc system environment.
- System properties thay đổi mà không restore.
- Thread-local/security context không được clear.
- Random seed hoặc generator dùng chung.
- Shutdown hook, singleton executor, metrics registry hoặc logging appender được đăng ký nhiều lần.

### 2.3. Phụ thuộc resource bên ngoài

- Database schema/container dùng chung và không cleanup.
- Kafka topic/consumer group/offset được tái sử dụng.
- Mock HTTP server/request queue chia sẻ giữa các tests.
- File path cố định, thư mục tạm hoặc port cố định.
- Cloud bucket/prefix/key dùng chung.
- Background scheduler, listener hoặc polling worker tiếp tục chạy sau test.
- Spring context cache chứa bean giữ resource lifecycle ngắn hơn context.

### 2.4. Phụ thuộc thứ tự và thời gian

- Test B chỉ pass sau test A vì A đã seed dữ liệu.
- Test được viết với `@Order` để dựa vào side effect.
- Test so sánh với `Instant.now()` nhiều lần.
- Test ngủ 1 giây và giả định consumer đã xử lý.
- Test phụ thuộc timezone của máy hoặc ngày hiện tại.
- Test async kết thúc trước worker, rồi worker thay đổi state của test tiếp theo.

**Điểm quan trọng:** test order dependency không chỉ xuất hiện khi có `@TestMethodOrder`. JUnit mặc định có thể dùng thứ tự deterministic nhưng không được đảm bảo là một thứ tự business mà test được phép dựa vào. Suite chạy theo thứ tự hiện tại không chứng minh các tests độc lập.

## 3. Ba phép chạy trả lời ba câu hỏi khác nhau

| Cách chạy | Câu hỏi | Những lỗi dễ tìm |
| --- | --- | --- |
| Một test riêng lẻ | Test có tự chuẩn bị và tự kết thúc không? | Thiếu fixture, phụ thuộc suite state, cleanup thiếu, context config sai. |
| Cả class/suite | Tests có can thiệp lẫn nhau không? | Trùng IDs, shared tables, static state, context cache, worker còn sống. |
| Đảo/ngẫu nhiên thứ tự | Có test nào cần test khác chạy trước không? | Dữ liệu được tạo ở test khác, sequence giả định, global config bị rò. |
| Parallel execution | Tests có chia sẻ resource không an toàn không? | Race trong fixture/cleanup, lock contention, shared mock queue, pool exhaustion. |
| Repeated run | Failure có phụ thuộc timing hoặc state tồn dư không? | Flaky scheduling, async late writes, container reuse, random input. |

### 3.1. Chạy riêng là bước chẩn đoán, không phải chứng nhận cuối

Nếu test fail cả khi chạy riêng, lỗi có thể ở chính logic, configuration hoặc môi trường. Nếu pass riêng nhưng fail trong suite, tìm tương tác giữa tests và resource lifecycle. Nếu chỉ fail khi chạy song song, tập trung vào shared state và race; nếu fail khi đảo thứ tự, tập trung vào state do test trước để lại.

### 3.2. Một ma trận kết quả hữu ích

| Chạy riêng | Suite tuần tự | Đảo thứ tự | Song song | Hướng điều tra |
| --- | --- | --- | --- | --- |
| Fail | Fail | Fail | Fail | Bug trong test/ứng dụng hoặc precondition môi trường. |
| Pass | Fail | Fail | Fail | Shared state, cleanup hoặc suite lifecycle. |
| Pass | Pass | Fail | Fail | Dependency vào thứ tự cụ thể. |
| Pass | Pass | Pass | Fail | Resource race hoặc component không thread-safe. |
| Pass | Pass | Pass | Pass | Bằng chứng tốt hơn, nhưng vẫn cần lặp lại và kiểm tra oracle. |

Ma trận này định hướng điều tra, không phải quy tắc suy luận tuyệt đối. Ví dụ, một test có thể fail song song do database pool quá nhỏ dù ứng dụng không có data race; cần kiểm tra root cause trước khi thay đổi production logic.

## 4. Vòng đời của một integration test

Một test độc lập cần quản lý bốn giai đoạn:

```mermaid
flowchart TD
    A["Allocate resources"] --> B["Arrange: create owned fixture"]
    B --> C["Act: invoke real integration boundary"]
    C --> D["Assert committed/business result"]
    D --> E["Stop async work and release resources"]
    E --> F["Cleanup only owned data"]
    F --> G["Verify no work/resource leaks"]
```

### 4.1. Arrange: tạo dữ liệu mà test sở hữu

Tạo ID riêng cho mỗi test, insert fixture qua migration/schema thật và ghi nhận chính xác IDs đã tạo. Không giả định dữ liệu mặc định của database hoặc test khác.

### 4.2. Act: gọi đúng boundary cần kiểm tra

Gọi service bean qua Spring proxy, gửi HTTP qua client thật, publish vào broker thật hoặc chạy SQL thật tùy mục tiêu. Không mock chính component đang được kiểm chứng.

### 4.3. Assert: đọc state từ đúng nguồn

Nếu cần kiểm tra commit, query bằng transaction/connection độc lập sau khi operation kết thúc. Nếu cần kiểm tra HTTP, đọc request journal; nếu cần kiểm tra consumer, query projection đã commit; không chỉ verify method call.

### 4.4. Teardown: ngừng việc trước khi xóa dữ liệu

Chờ hoặc cancel background tasks, shutdown executor/listener/server thuộc test, sau đó xóa child rows trước parent rows. Nếu worker còn chạy, cleanup có thể xóa fixture trong lúc worker đang dùng và tạo failure cho test kế tiếp.

**Cleanup không phải lúc nào cũng là rollback.** Với HTTP/Kafka/cloud side effect đã xảy ra, transaction test rollback không thể thu hồi nó. Cần fake resource, idempotency hoặc namespace riêng.

## 5. Fixture phải có ownership rõ ràng

Một fixture tốt trả lời được:

- Ai tạo tài nguyên này?
- Test nào được phép đọc/sửa/xóa nó?
- ID/key nào định danh duy nhất tài nguyên?
- Khi test fail, ai vẫn chịu trách nhiệm cleanup?
- Có async worker nào còn tham chiếu tới nó không?

### 5.1. Dùng ID riêng thay vì giá trị cố định toàn suite

```java
record InvoiceFixture(
        UUID tenantId,
        UUID invoiceId,
        String externalReference) {}

InvoiceFixture createInvoiceFixture(JdbcTemplate jdbc) {
    UUID tenantId = UUID.randomUUID();
    UUID invoiceId = UUID.randomUUID();
    String reference = "it-" + UUID.randomUUID();

    jdbc.update("""
            INSERT INTO invoices(
                id, tenant_id, external_reference, status)
            VALUES (?, ?, ?, 'OPEN')
            """, invoiceId, tenantId, reference);

    return new InvoiceFixture(
            tenantId, invoiceId, reference);
}
```

Test sử dụng giá trị trả về làm expected values:

```java
@Test
void createsInvoiceForItsOwnTenant() {
    InvoiceFixture fixture = createInvoiceFixture(jdbc);

    invoiceService.issue(fixture.invoiceId());

    assertThat(readInvoiceTenant(fixture.invoiceId()))
            .isEqualTo(fixture.tenantId());
}
```

ID có thể khác giữa các lần chạy mà kết luận vẫn giống nhau. **Determinism không yêu cầu mọi UUID phải giống nhau**; nó yêu cầu test chỉ quan sát đúng tài nguyên nó đã tạo và kết quả nghiệp vụ tương ứng.

### 5.2. Dedupe key là identity nghiệp vụ, không phải ID test ngẫu nhiên

Không nhầm lẫn:

| Loại identity | Mục đích | Ví dụ |
| --- | --- | --- |
| `testRunId` | Namespace cho một CI run | UUID của pipeline. |
| `invoiceId` | Identity của fixture/business entity | UUID riêng của hóa đơn. |
| `eventId` | Identity của một event | UUID lưu trong outbox. |
| `idempotencyKey` | Nhận diện cùng một business operation qua retries | `invoice:<id>:issued-email`. |
| `consumerGroup` | Nhóm xử lý Kafka | Group riêng theo suite/test class. |

Một idempotency key cần ổn định **qua retries của cùng operation**, nhưng phải khác với operation hợp lệ khác. Tạo key random mới mỗi retry làm mất khả năng deduplicate; dùng một key cố định cho mọi tests lại gây va chạm giữa tests.

### 5.3. Không dựa vào sequence value

Tránh:

```java
assertThat(insertedId).isEqualTo(1L);
```

Sequence PostgreSQL không tự quay về giá trị đầu khi transaction rollback; các tests trước có thể đã consume sequence. Nếu contract yêu cầu ID cụ thể, cấp ID tường minh; nếu không, assert ID có tồn tại/đúng liên kết và dùng ID thực được trả về.

### 5.4. Seed dữ liệu không đồng nghĩa với ID cố định

Random seed có thể giúp tái tạo payload/property input. Identity của rows/resources trong shared infrastructure vẫn nên được namespaced theo test hoặc test run. Ghi seed khi fail, nhưng đừng dùng một invoice ID, Kafka key hay bucket object key chung cho mọi pipeline.

## 6. Cô lập PostgreSQL: container, schema, transaction và cleanup

### 6.1. Container riêng theo class hay dùng chung theo suite?

| Chiến lược | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| Container riêng cho từng method | Isolation mạnh | Startup chậm, nhiều Docker resources. |
| Container riêng cho class | Cân bằng lifecycle và tốc độ | Methods vẫn chia sẻ database state. |
| Container dùng chung cả suite | Startup một lần, nhanh hơn | Phải cô lập schema/IDs và cleanup rất kỹ. |
| Database/schema riêng mỗi test | Data isolation tốt | Quản lý migration/search_path/datasource phức tạp hơn. |

Không có một lựa chọn đúng cho mọi module. Với phần lớn integration suites, PostgreSQL container theo class hoặc suite có thể phù hợp; **fixture vẫn phải riêng theo method** và mọi test phải cleanup state nó sở hữu.

### 6.2. Testcontainers không tự làm database sạch giữa test methods

Ví dụ:

```java
@Testcontainers
@SpringBootTest
class InvoiceRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username", postgres::getUsername);
        registry.add(
                "spring.datasource.password", postgres::getPassword);
    }
}
```

Static container thường được chia sẻ giữa các test methods trong class theo JUnit Testcontainers extension. Row/schema state vẫn tồn tại trong suốt vòng đời container. Nếu nhiều classes chia sẻ một static/singleton container theo cấu hình riêng, phạm vi state còn rộng hơn; không suy từ annotation `@Container` rằng mỗi test method được cấp database mới.

### 6.3. Cô lập theo test ID và cleanup theo ownership

```java
final class InvoiceFixtureOwner {
    private final JdbcTemplate jdbc;
    private final List<UUID> invoiceIds = new ArrayList<>();

    InvoiceFixtureOwner(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    UUID create(UUID tenantId) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(id, tenant_id, status)
                VALUES (?, ?, 'OPEN')
                """, id, tenantId);
        invoiceIds.add(id);
        return id;
    }

    void cleanup() {
        for (UUID id : invoiceIds) {
            jdbc.update(
                    "DELETE FROM invoice_outbox WHERE invoice_id = ?",
                    id);
            jdbc.update(
                    "DELETE FROM invoices WHERE id = ?", id);
        }
        invoiceIds.clear();
    }
}
```

Đây là helper minh họa; trong JUnit có thể quản lý qua extension hoặc `@BeforeEach`/`@AfterEach`. Cleanup child rows trước parent để tôn trọng foreign keys. Nếu test có nhiều tables, dùng fixture object giữ toàn bộ IDs và xóa đúng thứ tự dependency.

**Không** chạy `DELETE FROM invoices` hoặc `TRUNCATE ... CASCADE` trên database dùng chung khi tests khác có thể đang chạy. Một test có thể xóa fixture của test khác dù hai tests dùng IDs riêng.

### 6.4. Test transaction và worker thread

`@Transactional` trên test method thường gắn transaction với thread chạy test và rollback ở cuối. Dữ liệu chưa commit có thể không nhìn thấy từ worker thread/HTTP server thread dùng connection riêng.

Với test xuyên threads:

1. Tạo fixture bằng auto-commit hoặc transaction ngắn đã commit.
2. Gọi service qua Spring bean để transaction production bắt đầu/commit thật.
3. Chờ workers hoàn tất.
4. Query committed state bằng connection/transaction mới.
5. Cleanup fixture theo IDs sở hữu.

Không dùng outer test rollback làm bằng chứng service transaction atomic; transaction topology có thể khác production.

### 6.5. Reset sequence và trạng thái DB một cách có chủ đích

Nếu một test thực sự cần sequence bắt đầu ở giá trị cụ thể, reset phải nằm trong database/schema riêng của test và không chạy đồng thời với tests khác đang insert. Thường tốt hơn là bỏ giả định về sequence, vì giá trị sequence là implementation detail chứ không phải business contract.

## 7. Spring TestContext cache và shared application context

Spring TestContext có thể cache `ApplicationContext` giữa các test classes có cùng cấu hình. Điều này tăng tốc nhưng cũng khiến singleton beans và resource lifecycle được chia sẻ.

### 7.1. Những gì thường bị chia sẻ

- Singleton service/repository beans.
- Mutable in-memory cache/registry.
- `Clock`, scheduler, executor hoặc listener container.
- HTTP client giữ base URL/connection pool.
- Mock beans và trạng thái Mockito reset.
- Datasource/Hikari connection pool.
- Bean chứa `MockWebServer` hoặc resource container.

### 7.2. Context cache không phải fixture cache có ownership

Một Spring bean singleton có thể giữ `lastTenantId` từ test A rồi test B đọc nhầm nếu bean có mutable state. Service singleton nên stateless hoặc state được quản lý theo request/DB; đừng dùng application bean làm chỗ chứa dữ liệu test.

Ví dụ sai:

```java
@Component
class CurrentInvoiceCache {
    private UUID lastInvoiceId;

    void remember(UUID id) {
        lastInvoiceId = id;
    }

    UUID current() {
        return lastInvoiceId;
    }
}
```

Nếu test A gọi `remember(A)` rồi test B giả định `current()` rỗng, B phụ thuộc context state. Sửa bằng cách bỏ mutable global state, inject scoped/request context đúng semantics hoặc reset một cách tường minh nếu cache là behavior hợp lệ cần kiểm tra.

### 7.3. Dùng `@DirtiesContext` khi context thực sự bị hỏng

`@DirtiesContext` yêu cầu Spring loại context khỏi cache và đóng nó sau test/class theo mode được chọn. Nó hữu ích khi test cố ý thay đổi cấu hình singleton không thể reset an toàn, hoặc làm context không còn dùng được.

Không thêm `@DirtiesContext` cho mọi test chỉ để che state leak:

- Tốn thời gian khởi tạo Spring context.
- Không xóa rows trong database container dùng chung.
- Không thu hồi side effects đã gửi tới Kafka/HTTP/cloud.
- Không đảm bảo thread tự tạo đã dừng nếu bean không quản lý lifecycle đúng.

Ưu tiên resource ownership/cleanup; dùng `@DirtiesContext` cho context lifecycle có lý do cụ thể.

### 7.4. Dynamic properties và container lifecycle

Nếu Spring context cache giữ bean datasource/client được cấu hình bằng mapped port của container, container phải sống ít nhất bằng thời gian context đó được sử dụng. Không dừng container trong `@AfterEach` rồi để class khác tái dùng context có URL cũ.

Lựa chọn an toàn có thể là:

- Container static/shared với lifecycle tương ứng context/suite.
- Context riêng cho resource lifecycle riêng.
- Testcontainers JDBC URL hoặc Spring Boot service connection theo version/stack, với ownership rõ.

Đừng trộn container method-scoped với context singleton được cache qua nhiều methods/classes mà không kiểm tra lifecycle.

## 8. Global state của JVM: system properties, timezone, locale và static fields

### 8.1. Restore system property trong `finally`

```java
@Test
void readsCustomProviderEndpoint() {
    String key = "notification.provider.base-url";
    String previous = System.getProperty(key);
    try {
        System.setProperty(
                key, "http://localhost:18080");
        // Tạo context/client riêng và kiểm tra config.
    } finally {
        if (previous == null) {
            System.clearProperty(key);
        } else {
            System.setProperty(key, previous);
        }
    }
}
```

Snippet chỉ minh họa cách khôi phục property; trong Spring context đã khởi tạo, thay system property **không nhất thiết** làm bean `@Value`/configuration được bind lại. Cần tạo context mới hoặc dùng `@DynamicPropertySource`/test properties thích hợp. Không giả định thay property sau khi context cache đã dựng sẽ đổi endpoint của bean cũ.

### 8.2. Timezone/Locale là trạng thái global

Nếu một test bắt buộc đổi timezone JVM:

```java
TimeZone previous = TimeZone.getDefault();
try {
    TimeZone.setDefault(
            TimeZone.getTimeZone("UTC"));
    // Test code phụ thuộc JVM default timezone.
} finally {
    TimeZone.setDefault(previous);
}
```

Test tương tự cần tránh chạy song song với test khác đọc timezone mặc định. Tốt hơn là truyền `ZoneId`/`Locale` tường minh vào code. `TimeZone.setDefault` và `Locale.setDefault` ảnh hưởng toàn JVM, không chỉ test thread.

### 8.3. Static mutable state và cache

Các biến `static` thường tồn tại qua test methods/classes trong cùng JVM:

- Static map cache tenant/authorization.
- Static counter trong fake provider.
- Static mutable `Clock`.
- Static `ObjectMapper` bị cấu hình thêm module ở test.
- Static registry chứa handlers/metrics.

Nếu test dùng static state, reset state trong lifecycle được đảm bảo và bảo vệ concurrency; hoặc tốt hơn tạo instance riêng. Không dựa vào classloader mới để reset trừ khi test harness thực sự tạo classloader mới.

### 8.4. ThreadLocal và security context

`ThreadLocal`/`SecurityContextHolder` có thể giữ principal từ request trước nếu executor tái sử dụng thread và code không clear context. Khi test async:

- Xác định framework có truyền context sang worker thread không.
- Dùng wrapper/decorator chính thức nếu contract yêu cầu propagation.
- Clear context trong `finally` sau mỗi task nếu code sở hữu nó.
- Assert tenant/user của request hiện tại, không chỉ status 200.

Không truyền `SecurityContext` bằng static mutable variable; hai requests song song có thể chạy dưới identity sai.

## 9. HTTP fake server, request queue và port phải có ownership

### 9.1. Shared MockWebServer có thể làm test sau đọc request của test trước

```java
@BeforeAll
static void startServer() throws IOException {
    server = new MockWebServer();
    server.start();
}

@Test
void sendsCreateRequest() throws Exception {
    // enqueue response and assert request
}

@Test
void sendsUpdateRequest() throws Exception {
    // queue may still contain response/request state
}
```

Một server dùng chung class không sai nếu test quản lý queue và journal có chủ đích. Nhưng nếu mỗi test enqueue response rồi không consume request, method sau có thể lấy nhầm request cũ. Counter `getRequestCount()` cũng là counter cumulative, không mặc định reset về 0 trước mỗi method.

### 9.2. Server riêng theo method

Nếu cần isolation mạnh, khởi tạo server trong `@BeforeEach` và tắt trong `@AfterEach`:

```java
class NotificationClientIT {
    MockWebServer server;
    NotificationHttpClient client;

    @BeforeEach
    void startServer() throws IOException {
        server = new MockWebServer();
        server.start();
        client = new NotificationHttpClient(
                RestClient.builder(),
                server.url("/").uri());
    }

    @AfterEach
    void stopServer() throws IOException {
        if (server != null) {
            server.shutdown();
        }
    }
}
```

Đây là pattern cho test không dùng Spring context cache giữ client bean giữa methods. Nếu client được inject từ singleton Spring bean, tạo server mới sau context khởi tạo sẽ không tự đổi base URL của client; hãy dùng dynamic property/context lifecycle hoặc server sống cùng context.

### 9.3. Dynamic port, không hardcode cổng

Dùng `server.url("/")` hoặc Testcontainers mapped port. Không giả định cổng 8080/5432/9092 luôn trống trên CI, đặc biệt khi nhiều test classes/jobs chạy song song. Port động cũng tránh test process vô tình gọi service khác đang nghe cổng cố định trên máy.

### 9.4. HTTP client có connection pool cũng có lifecycle

Spring `RestClient` thường dùng request factory/client transport bên dưới. Nếu request factory sở hữu connection pool/threads, cần đóng theo API/lifecycle của implementation; không tạo một client mới mỗi test mà không quản lý resources. Ngược lại, client singleton giữ connection tới server đã shutdown cũng tạo lỗi connection refused ở test kế tiếp.

### 9.5. Assert theo baseline nếu resource được chia sẻ

Nếu server bắt buộc sống xuyên nhiều tests:

1. Ghi `requestCountBefore`.
2. Thực hiện đúng operation test.
3. Đợi/đọc đúng số request mới.
4. Assert request ID/key thuộc fixture của test.
5. Tiêu thụ request queue theo thứ tự cần thiết.
6. Xác nhận không còn in-flight task trước method tiếp theo.

Baseline không thay thế isolation nếu nhiều tests cùng ghi server song song. Trong trường hợp đó, cần server riêng, routing theo unique key hoặc `@ResourceLock` cho resource dùng chung.

## 10. Kafka, consumer groups và background workers

### 10.1. Shared topic không đồng nghĩa shared test data an toàn

Kafka topic có thể chứa records của nhiều tests; nếu consumer group được chia sẻ, offsets cũng được chia sẻ. Một test có thể:

- Đọc record do test khác publish.
- Bỏ lỡ record vì group offset đã tiến qua.
- Nhận duplicate do consumer restart/redelivery.
- Thấy projection đã được test trước tạo.
- Xóa topic hoặc reset offsets trong khi test khác đang dùng.

**Cô lập theo identity:** dùng event ID/aggregate ID/testRunId riêng, filter projection theo đúng IDs, và consumer group riêng khi contract/test topology cho phép. Không chỉ assert topic có một message.

### 10.2. Topic/group riêng hay dùng chung?

| Cách | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| Topic riêng mỗi test | Test cần isolation tối đa, broker hỗ trợ tạo topic nhanh | Cleanup topic, quota và thời gian tạo topic. |
| Topic riêng mỗi class | Nhiều tests cùng kiểm tra một event contract | Vẫn cần event IDs riêng và quản lý offsets. |
| Topic chung, group riêng | Kiểm tra nhiều consumer độc lập cùng nhận events | Test phải filter đúng event IDs, tránh đọc records cũ. |
| Topic/group chung | Chỉ khi đang test semantics shared group/partition | Không reset offset/delete topic giữa các tests song song. |

Group ID riêng giúp tách offset, nhưng **không tách topic data**; consumer group mới có thể đọc lại records cũ nếu `auto.offset.reset=earliest`. Vì vậy cần event ID/test namespace và readiness/offset policy rõ.

### 10.3. Đợi listener hoàn tất trước cleanup

Không cleanup invoice ngay sau khi publisher trả về nếu Kafka listener vẫn đang xử lý. Chờ projection/processed-event marker theo ID riêng bằng bounded await; nếu test cần xác nhận listener không xử lý nữa, dừng container/listener có lifecycle và chờ stop hoàn tất.

Không chỉ gọi `listenerContainer.stop()` rồi giả định thread đã ngừng tức thì; API có thể hỗ trợ callback/timeout hoặc cần chờ trạng thái stopped. Theo version Spring Kafka thực tế, dùng lifecycle method phù hợp và giữ deadline.

### 10.4. Consumer async không được chia sẻ mutable fixture list thiếu đồng bộ

Một test có thể thêm ID vào `ArrayList` trong main thread trong khi listener callback đọc/xóa list ở worker thread. `ArrayList` không thread-safe. Chọn:

- Không chia sẻ collection; truyền IDs qua message/DB.
- Dùng concurrent collection khi thực sự cần.
- Đồng bộ rõ bằng latch/queue.
- Chờ worker kết thúc trước khi teardown.

Đừng dùng `ConcurrentHashMap` để che một ownership model sai; vẫn phải định nghĩa ai tạo, ai xóa và khi nào không còn worker dùng resource.

### 10.5. Scheduler định kỳ có thể làm fixture biến mất giữa test

Nếu `@Scheduled` job thật đang bật trong Spring context, nó có thể claim/expire/cleanup rows do test tạo. Trong test logic worker, thường tắt scheduler bằng property và gọi worker trực tiếp; có riêng scheduler integration test nếu cần xác minh trigger. Nếu mục tiêu là kiểm tra scheduler chạy trong context, dùng namespace/test data riêng và lifecycle được điều khiển, không để lịch nền chạy vô tình.

## 11. Threads, executors và async task phải được kết thúc

### 11.1. Không để thread do test tạo sống sang test kế tiếp

```java
ExecutorService executor =
        Executors.newFixedThreadPool(2);
try {
    Future<?> task = executor.submit(
            () -> notificationWorker.runOne());
    task.get(10, TimeUnit.SECONDS);
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(
            5, TimeUnit.SECONDS)) {
        throw new IllegalStateException(
                "Executor did not terminate");
    }
}
```

`shutdownNow()` gửi interrupt tới worker; nó không đảm bảo task đang block trong JDBC/network sẽ dừng nếu code/driver không phản hồi interrupt. Cần timeouts ở JDBC/HTTP, cancellation hợp lệ và diagnostics cho thread còn sống.

### 11.2. Không dùng common ForkJoinPool cho task có lifecycle của test

`CompletableFuture.runAsync(...)` không truyền executor thường dùng common pool. Test khó sở hữu/stop task đó; task có thể chạy tiếp sau khi test kết thúc. Truyền executor riêng:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    CompletableFuture<Void> result =
            CompletableFuture.runAsync(
                    () -> worker.runOne(), executor);
    result.get(10, TimeUnit.SECONDS);
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(
            5, TimeUnit.SECONDS)) {
        throw new IllegalStateException(
                "Executor did not terminate");
    }
}
```

Quản lý `shutdown`/`awaitTermination` bằng `try/finally` tương thích cả Java 17. Trên Java 19+ có thể dùng các executor/resource APIs phù hợp nếu project đã pin version.

### 11.3. Async callback có thể ghi DB sau assertion

Một pattern sai:

```java
service.startAsyncProcessing(invoiceId);
assertThat(readStatus(invoiceId)).isEqualTo("PENDING");
// Test kết thúc, worker vẫn tiếp tục và update DONE sau đó.
```

Test kế tiếp có thể thấy `DONE` và fail. Nếu test muốn kiểm tra trạng thái pending trước khi xử lý, gate worker có chủ đích; sau assertion, release gate và chờ task dừng trước cleanup. Nếu muốn kiểm tra completion, await `DONE` và chờ callback kết thúc trước teardown.

### 11.4. Test timeout không tự rollback external work

Khi `Future.get(10s)` timeout, task có thể vẫn đang chạy. Không cleanup DB rows hoặc shutdown container ngay khi chưa xử lý task. Thực hiện cancellation/interrupt, chờ bounded termination, ghi trạng thái worker; nếu task không dừng, fail teardown và giữ diagnostics.

## 12. JUnit 5: thứ tự mặc định, random order và parallel execution

### 12.1. Đừng viết test phụ thuộc method order

Ví dụ sai:

```java
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class InvoiceWorkflowIT {
    @Test
    @Order(1)
    void createsInvoice() {
        // Inserts invoice INV-1
    }

    @Test
    @Order(2)
    void issuesPreviouslyCreatedInvoice() {
        // Assumes first test ran and left INV-1
    }
}
```

Hai tests này thực chất là **một scenario workflow** bị chia làm hai methods. Test thứ hai không tự tạo precondition; chạy riêng sẽ fail và đảo thứ tự cũng fail.

Giải pháp: gộp workflow thành một test nếu các bước thuộc cùng scenario, hoặc mỗi test tự tạo fixture độc lập:

```java
@Test
void issuesAnOpenInvoice() {
    UUID invoiceId = fixtures.openInvoice();
    invoiceService.issue(invoiceId);
    assertThat(readStatus(invoiceId)).isEqualTo("ISSUED");
}
```

### 12.2. Bật random order để phát hiện phụ thuộc thứ tự

JUnit Jupiter cung cấp random orderers cho method và class. Có thể cấu hình trong `junit-platform.properties`:

```properties
junit.jupiter.testmethod.order.default = org.junit.jupiter.api.MethodOrderer$Random
junit.jupiter.testclass.order.default = org.junit.jupiter.api.ClassOrderer$Random
junit.jupiter.execution.order.random.seed = 20261212
```

Tên property/behavior phụ thuộc phiên bản JUnit Platform/Jupiter được dự án sử dụng; kiểm tra docs theo version đã pin. Seed cố định giúp replay thứ tự trong cùng môi trường/version, không đảm bảo thread scheduling hoặc external data giống hệt. Khi muốn tìm nhiều order, chạy với **nhiều seed** ở pipeline chuyên biệt và ghi lại seed fail.

Không nhất thiết bật random order cho toàn bộ suite ngay nếu suite có nhiều test cũ phụ thuộc state và diagnostics chưa sẵn sàng. Có thể bắt đầu từ một package/class, sửa các dependencies rồi mở rộng.

### 12.3. Chạy song song có chủ đích

JUnit Jupiter mặc định không nhất thiết chạy methods/classes song song. Khi bật, cấu hình có thể là:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
junit.jupiter.execution.parallel.config.fixed.max-pool-size = 8
```

Đây là cấu hình minh họa; chọn parallelism theo CPU, Docker capacity, DB pool, broker và tài nguyên thực. Nếu 4 test classes đều tạo Kafka/PostgreSQL containers lớn, tăng parallelism có thể làm CI chậm hơn do resource contention.

### 12.4. Chỉ bật concurrency khi resource ownership rõ

Một test class có static MockWebServer, mutable fixture list hoặc database `TRUNCATE` không nên tự động chạy concurrent. Trước khi bật:

1. Mỗi test sở hữu IDs/namespace riêng.
2. Không có global mutable state hoặc đã serialize access.
3. Containers/context/server lifecycle đủ dài.
4. Executor/listener tasks được dừng.
5. DB pool đủ connection cho số transactions concurrent.
6. Không có cleanup toàn bảng/schema dùng chung.

`@Execution(CONCURRENT)` chỉ cho phép JUnit chạy test concurrently; nó không làm code thread-safe.

### 12.5. `@ResourceLock` cho global resource không thể cô lập

Nếu một test bắt buộc đổi system properties hoặc timezone JVM, có thể khóa tài nguyên giữa các tests:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
        value = "JVM_DEFAULT_TIMEZONE",
        mode = ResourceAccessMode.READ_WRITE)
class DefaultTimezoneIntegrationIT {
    // Tests đổi TimeZone.getDefault() trong try/finally.
}
```

Các tests khác cần cùng key `JVM_DEFAULT_TIMEZONE` để phối hợp khóa. `@ResourceLock` chỉ bảo vệ tests được JUnit nhận diện và dùng cùng lock name; nó không khóa code production chạy nền ngoài JUnit hoặc process khác. Ưu tiên tránh global mutation thay vì dựa vào lock.

### 12.6. `@Isolated` cho class cần chạy riêng trong JUnit

JUnit Jupiter có `@Isolated` để yêu cầu class không chạy song song với các tests khác trong cùng test plan (tùy version Jupiter). Hữu ích cho test legacy phải đổi global state khó kiểm soát. Đây là biện pháp khoanh vùng, không thay thế cleanup và không cô lập database/cloud resources khỏi process khác/CI job khác.

### 12.7. Không dùng `@TestMethodOrder` làm cơ chế sửa hidden dependency

Gán `@Order(1..N)` có thể làm suite xanh trở lại nhưng giữ nguyên dependency. Dùng ordering chỉ khi thứ tự là **một phần behavior được test trong cùng scenario**; còn các test methods độc lập phải tự thiết lập preconditions.

### 12.8. Chạy class/suite nhiều lần với seed được ghi nhận

Khi random order fail, ghi:

```text
JUnit version: <pinned version>
Random order seed: 20261212
Test class/method: InvoiceWorkflowIT.issuesAnOpenInvoice
Previous executed test: <reported method>
Fixture IDs: <test-owned IDs>
Container versions: PostgreSQL/Kafka tags
Failure: <root cause, not only assertion line>
```

Sau khi replay thành công, viết regression test độc lập và giữ randomization ở CI/nightly để phát hiện dependency mới. Đừng xóa seed/đổi order cho đến khi suite xanh.

## 13. Resource locks trong JUnit: khóa đúng tài nguyên dùng chung

### 13.1. Dùng cùng một key cho tất cả tests đụng tới global resource

Ví dụ một test đổi default timezone:

```java
@ResourceLock(
        value = "JVM_DEFAULT_TIMEZONE",
        mode = ResourceAccessMode.READ_WRITE)
@Test
void formatsTimestampInUtc() {
    TimeZone previous = TimeZone.getDefault();
    try {
        TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
        // Assertions phụ thuộc JVM default timezone.
    } finally {
        TimeZone.setDefault(previous);
    }
}
```

Test khác **chỉ đọc** timezone cũng nên khai báo cùng resource key với mode phù hợp (ví dụ READ), nếu nó chạy dưới cùng JUnit engine và cần tránh bị test WRITE đổi trạng thái trong lúc thực thi. Resource lock coordination chỉ hiệu quả khi mọi tests liên quan cùng dùng một key; đặt tên key khác nhau cho cùng resource thì không khóa được nhau.

### 13.2. Khóa shared file hoặc server

```java
@ResourceLock(
        value = "SHARED_LEGACY_EXPORT_DIRECTORY",
        mode = ResourceAccessMode.READ_WRITE)
class LegacyExportIntegrationIT {
    // Các tests dùng một thư mục cố định của hệ thống cũ.
}
```

Đây là giải pháp khoanh vùng khi resource chưa thể chuyển sang temp directory riêng. Về lâu dài, nên cấp path riêng theo test để không cần serialize. `@ResourceLock` không khóa một process khác hoặc CI job khác đang ghi cùng thư mục.

### 13.3. `@Isolated` không phải công cụ cô lập database

```java
@Isolated
class ChangesGlobalRuntimeConfigurationIT {
    // Test thay system properties, timezone hoặc registry global.
}
```

`@Isolated` yêu cầu class không chạy song song với tests khác trong cùng JUnit test plan theo semantics của phiên bản Jupiter. Nó **không**:

- Tạo database/container riêng.
- Xóa dữ liệu test cũ.
- Ngăn một Kafka consumer process khác ghi vào DB.
- Dừng thread do test tạo.
- Cô lập resource giữa các JVM/CI workers.

### 13.4. Không khóa toàn bộ suite nếu chỉ một resource cần khóa

Nếu một test đổi timezone JVM, khóa riêng `JVM_DEFAULT_TIMEZONE`; đừng đặt toàn bộ suite ở `SAME_THREAD` chỉ để né một global mutation. Nhưng nếu nhiều global resources thực sự không thể cô lập, việc serialize có thể là biện pháp tạm thời trong khi refactor ownership.

## 14. Tổ chức fixture và cleanup bằng JUnit lifecycle/extension

### 14.1. `@BeforeEach`/`@AfterEach` cho fixture theo method

```java
class InvoiceServiceIT {
    @Autowired JdbcTemplate jdbc;

    UUID tenantId;
    UUID invoiceId;

    @BeforeEach
    void arrange() {
        tenantId = UUID.randomUUID();
        invoiceId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(id, tenant_id, status)
                VALUES (?, ?, 'OPEN')
                """, invoiceId, tenantId);
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
                "DELETE FROM invoice_outbox WHERE invoice_id = ?",
                invoiceId);
        jdbc.update(
                "DELETE FROM invoices WHERE id = ?",
                invoiceId);
    }

    @Test
    void issuesOnlyItsOwnInvoice() {
        // Act + assert với invoiceId của method hiện tại.
    }
}
```

Jupiter chạy `@BeforeEach`/`@AfterEach` cho từng test method, nhưng nếu test methods cùng class chạy concurrent thì các instance/lifecycle và field sharing phụ thuộc `@TestInstance` lifecycle/config. Mặc định JUnit Jupiter dùng `PER_METHOD`; nếu đổi sang `PER_CLASS`, fields instance có thể được dùng chung giữa methods và cần đồng bộ. Không đổi lifecycle sang `PER_CLASS` để tiết kiệm object mà bỏ qua thread safety.

### 14.2. Cleanup phải chạy cả khi assertion fail

`@AfterEach` được gọi sau method failure theo lifecycle JUnit thông thường, nhưng nếu setup thất bại giữa chừng, teardown phải xử lý fixture chưa hoàn tất. Ghi nhận IDs ngay khi tạo thành công; cleanup phải an toàn khi ID chưa có hoặc row đã bị xóa.

Ví dụ:

```java
UUID invoiceId;

@BeforeEach
void create() {
    invoiceId = UUID.randomUUID();
    jdbc.update("INSERT INTO invoices(id, status) VALUES (?, 'OPEN')",
            invoiceId);
}

@AfterEach
void remove() {
    if (invoiceId != null) {
        jdbc.update(
                "DELETE FROM invoices WHERE id = ?",
                invoiceId);
    }
}
```

Trong schema thật có foreign keys/outbox rows, cleanup phải xóa children đúng thứ tự hoặc dùng một owner fixture biết dependency graph. Không `catch` mọi lỗi cleanup rồi bỏ qua; cleanup failure thường là bằng chứng resource leak hoặc ownership sai.

### 14.3. Dùng JUnit extension khi nhiều tests chia sẻ cùng quy tắc lifecycle

Một extension có thể tạo `testRunId`, temp directory hoặc resource owner cho mỗi method, rồi cleanup trong `AfterEachCallback`. Lợi ích là:

- Không lặp code setup/teardown.
- Ownership và failure handling tập trung.
- Dễ thêm diagnostics khi cleanup không hoàn tất.

Nhưng extension **không được** tự tạo một database transaction bao quanh toàn bộ test nếu test cần commit visibility ở worker thread. Nó chỉ quản lý resource theo đúng lifecycle đã thiết kế.

### 14.4. Test fixture builder không nên chứa state của test khác

Một fixture builder nên là stateless hoặc instance theo test:

```java
final class InvoiceFixtureBuilder {
    private final JdbcTemplate jdbc;

    InvoiceFixtureBuilder(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    InvoiceFixture openInvoice(UUID tenantId) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(id, tenant_id, status)
                VALUES (?, ?, 'OPEN')
                """, id, tenantId);
        return new InvoiceFixture(tenantId, id, "it-" + id);
    }
}
```

Không đặt `lastCreatedInvoice` static trong builder rồi cho test sau lấy lại. Trả fixture object rõ ràng để test caller sở hữu ID.

## 15. Database isolation khi chạy nhiều tests đồng thời

### 15.1. Một database, IDs riêng là điều kiện cần nhưng không phải lúc nào cũng đủ

Hai tests có IDs riêng vẫn có thể tương tác qua:

- Query thiếu tenant/filter ID.
- Unique constraints trên một field business cố định.
- Shared aggregate/sequence/advisory lock.
- Global table cleanup hoặc `TRUNCATE`.
- Trigger/function cập nhật bảng tổng hợp dùng chung.
- Background job quét mọi rows đang pending.
- Database-level configuration hoặc shared schema migration.

Nếu test worker claim “mọi pending jobs”, nó có thể lấy job của test khác dù job IDs riêng. Khi đó cần schema/database/queue partition riêng hoặc một cách giới hạn workload có trong contract; không sửa production query chỉ để lọc theo test ID nếu đó không phải behavior sản phẩm.

### 15.2. Schema riêng cho mỗi test class/run

Với PostgreSQL có thể cấp schema riêng, chạy migration vào schema đó và cấu hình connection `search_path`/datasource đúng. Điều này giúp tránh bảng cùng tên va chạm, nhưng phải bảo đảm:

- Mọi connections trong pool dùng cùng schema.
- Flyway/Liquibase tạo history table trong schema tương ứng.
- Spring context không tái dùng datasource trỏ schema cũ.
- Cleanup schema chỉ diễn ra khi không còn worker/connection sử dụng.

Schema riêng không tự cô lập Kafka topic, HTTP fake, filesystem hay external cloud.

### 15.3. Không `TRUNCATE` shared tables trong parallel suite

Một test gọi `TRUNCATE invoices CASCADE` có thể xóa rows mà test khác đang đọc hoặc update. Dùng delete theo IDs sở hữu, schema riêng hoặc database riêng. Reset toàn bảng chỉ an toàn khi database hoàn toàn thuộc test đó và không có tests khác/async workers cùng truy cập.

### 15.4. Transaction rollback không thay thế fixture ownership

Test transaction rollback giúp dọn writes thuộc transaction đó, nhưng:

- Không rollback writes đã commit từ worker thread/`REQUIRES_NEW`.
- Không rollback HTTP/Kafka/cloud side effects.
- Không xóa sequence increments.
- Không ngăn background worker đọc/claim data đã commit.
- Không giải quyết test data do test khác tạo.

Nếu cần kiểm tra cross-thread commit, để production service commit thật rồi cleanup theo IDs; không dùng test rollback để che transaction boundary.

### 15.5. Database advisory locks cũng là shared resource

Nếu ứng dụng dùng PostgreSQL advisory lock để phối hợp workers, tests có thể tranh cùng lock key dù fixture IDs khác. Khóa transaction-scoped tự được nhả khi transaction kết thúc; session-scoped có lifecycle theo connection. Khi test fail, kiểm tra transaction/connection đã đóng và không giữ session lock trong pool. Không tự ý reset toàn bộ advisory locks trên DB dùng chung.

## 16. Parallel execution và connection pool

### 16.1. Số test threads phải phù hợp với DB pool

Ví dụ JUnit chạy 4 tests song song, mỗi test có thể cần hai transactions chồng lấp để kiểm tra concurrency. Nếu Hikari `maximumPoolSize=4`, một số workers có thể phải chờ connection; barrier có thể timeout trước khi cả hai transaction đến được checkpoint.

Lập ngân sách:

```text
JUnit parallelism: 4 test methods
DB connections per method at peak: 2
Other context/admin usage: 1-2
Pool maximum: choose above expected peak with headroom
```

Đây chỉ là cách tính capacity, không phải khuyến nghị tăng pool lên một con số cố định. Hãy đo active/idle/pending connections và cân nhắc giới hạn DB Testcontainer. Quá nhiều parallel tests có thể làm database container bị CPU/IO contention và kéo dài toàn suite.

### 16.2. Test không được tự tuần tự hóa mà không biết

Một test concurrency tạo hai threads nhưng dùng Hikari pool size 1. Worker A lấy connection và chờ latch; worker B chưa lấy được connection nên không thể tới latch. Test timeout do harness, không phải DB lock.

Thêm sanity check `pg_backend_pid()` hoặc cấu hình pool đủ để xác minh các transactions thật sự dùng sessions riêng khi mục tiêu là concurrency.

### 16.3. Hạn chế test song song trên shared singleton state

Nếu test class có:

- Một `MockWebServer` shared queue.
- Một mutable `ArrayList` lưu fixture IDs.
- Một `Clock` có thể advance.
- Một singleton fake provider với counter/reset.
- Một `@TestInstance(PER_CLASS)` mutable fields.

thì cần instance riêng, concurrent data structures có ownership rõ hoặc JUnit resource lock/serialization. `synchronized` trên một test helper có thể làm suite tuần tự nhưng không bảo vệ process khác; hãy chọn đúng phạm vi lock.

### 16.4. Đừng nhầm throughput với tính độc lập

Một suite chạy nhanh hơn khi parallel không có nghĩa tests độc lập hơn. Nếu test đỏ khi parallel nhưng xanh tuần tự, đó là tín hiệu phải điều tra, không nên tắt parallel mode vĩnh viễn để che bug. Có thể giữ một số classes serialized vì global resource chưa thay thế được, nhưng ghi rõ lý do và phạm vi.

## 17. Filesystem, temporary directory và cloud resource

### 17.1. Dùng temp directory riêng cho mỗi test

Jupiter cung cấp `@TempDir`:

```java
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;

class FileStorageIT {
    @TempDir
    Path temporaryDirectory;

    @Test
    void writesFileInsideItsOwnDirectory() throws Exception {
        Path file = temporaryDirectory.resolve("invoice.json");
        Files.writeString(file, "{\"status\":\"OPEN\"}");
        assertThat(Files.readString(file))
                .contains("\"OPEN\"");
    }
}
```

`@TempDir` tạo thư mục được quản lý theo scope JUnit và dọn theo lifecycle; nếu test mở file handle/async upload còn chạy, hãy đóng/chờ nó trước khi cleanup. Đừng dùng `target/test-output/invoice.json` cố định cho mọi tests.

### 17.2. File name cố định và current working directory

Một test ghi `./export.csv` có thể ghi đè file do test khác tạo hoặc file trong working directory của CI agent. Dùng `@TempDir`, path tuyệt đối từ fixture và assert file nằm trong directory sở hữu. Không giả định current working directory luôn là module root.

### 17.3. Port và socket resources

Không hardcode local port. Bind server tới port 0 hoặc dùng helper/container mapped port; lấy port thực sau khi start. Sau test, shutdown server/socket và chờ worker dừng trước khi tái sử dụng.

### 17.4. Object storage: bucket/prefix riêng

Với MinIO/S3-compatible tests:

- Bucket riêng theo suite hoặc prefix unique theo test.
- Object key chứa test-owned invoice/event ID.
- Cleanup chỉ xóa prefix do test tạo.
- Chờ async multipart/upload task hoàn tất trước cleanup.
- Không xóa toàn bucket nếu tests khác đang chạy.
- Không giả định `ListObjects` trả thứ tự ổn định nếu API không cam kết; sort theo key khi order không thuộc contract.

Bucket/prefix unique cô lập data, nhưng endpoint/credentials/client bean vẫn phải có lifecycle tương thích Spring context.

### 17.5. Cloud sandbox không được dùng chung resource key cố định

Nếu cần provider-specific contract tests, tạo namespace theo test run, giới hạn IAM principal/quota và cleanup. Khi cleanup thất bại, ghi resource identifiers đã mask và có cơ chế TTL/garbage collection riêng; đừng cho test tự xóa bucket/prefix của pipeline khác.

## 18. Test context, profiles và cấu hình môi trường

### 18.1. Test profiles không tự cô lập data

`application-test.yml` có thể chọn PostgreSQL Testcontainers, fake provider và disable scheduler. Nhưng hai tests cùng profile vẫn có thể chia sẻ database/context/queues. Profile là **cấu hình**, không phải data isolation.

### 18.2. Dynamic properties phải gắn với lifecycle của resource

`@DynamicPropertySource` đọc URL/port của container khi Spring context khởi tạo. Nếu container dừng rồi được tạo lại với port khác nhưng context vẫn cache, bean cũ có thể giữ endpoint không còn hợp lệ. Chọn container scope phù hợp context hoặc tạo context mới khi resource endpoint thay đổi.

### 18.3. Không mutate environment sau khi context đã bind

Thay `System.setProperty` sau khi Spring context đã khởi tạo không nhất thiết làm `@ConfigurationProperties`/`@Value` beans đổi. Dùng dynamic property registration trước context startup, test property source hoặc context riêng. Restore system properties vẫn cần thiết vì các contexts khác có thể đọc lại chúng.

### 18.4. Test context caching và `@DirtiesContext`

Spring cache context theo merged configuration. `@DirtiesContext` có thể làm context bị đóng và tạo lại, nhưng không xóa data trong container static/shared. Nếu một class dừng container nhưng context vẫn cache, lỗi có thể xuất hiện ở class sau. Cần kiểm tra **cả hai lifecycles**: Spring context và Testcontainers resource.

### 18.5. Profile/config phải rõ ràng khi chạy test riêng

Một test có thể pass trong suite do test launcher truyền profile/property, nhưng fail khi chạy riêng vì property chỉ nằm trong build task hoặc environment của suite. Ghi các properties thiết yếu trong test configuration/annotation hoặc build task có chủ đích; tránh phụ thuộc shell environment không được khai báo.

## 19. Quy trình chạy riêng, chạy suite và đảo thứ tự

### 19.1. Bắt đầu từ một test method cụ thể

Khi một test đỏ trong CI:

1. Chạy riêng method đó với cùng JDK, profile và dependency versions.
2. Giữ lại input/fixture IDs và seed nếu có.
3. Kiểm tra nó tự tạo tất cả rows/resources cần thiết.
4. Xác nhận teardown không dựa vào test trước.
5. Nếu vẫn đỏ, điều tra logic/test harness/môi trường của chính method.

Không đổi fixture/expected values giữa lần chạy riêng và lần chạy suite ngay từ đầu; nếu thay nhiều thứ cùng lúc, mất khả năng so sánh.

### 19.2. Chạy toàn class rồi toàn package/suite

Nếu method chạy riêng pass:

- Chạy cả class theo cấu hình bình thường để tìm shared fields/lifecycle.
- Chạy package/module suite để tìm Spring context cache, static state và resource dùng chung.
- So sánh logs của test fail với test ngay trước đó, nhưng đừng mặc định test liền trước là thủ phạm.
- Tìm mọi test có cùng business key, table cleanup, topic/group, system property, file path, port hoặc singleton bean.

**Test trước tạo state** có thể là nguyên nhân; cũng có thể test sau làm lộ resource đã bị một worker nền để lại từ lâu.

### 19.3. Chạy đảo thứ tự/random order

Khi test fail do order:

1. Ghi seed/order đã fail.
2. Replay đúng seed và version JUnit để tái hiện.
3. Tìm test nào tạo/đổi state mà test hiện tại đọc.
4. Thay dependency bằng fixture setup độc lập hoặc resource scope riêng.
5. Chạy lại method riêng, class, suite và random order.
6. Giữ regression test độc lập và lưu seed fail trong CI artifact.

Không sửa bằng cách thêm `@Order` để đưa test phụ thuộc lên trước test seed. Điều đó chỉ làm dependency ẩn ổn định hơn.

### 19.4. Chạy song song sau khi suite đã độc lập tuần tự

Random order và parallel execution kiểm tra hai loại vấn đề khác nhau:

- Random order tìm dependency vào **thứ tự**.
- Parallel execution tìm race trong **thời gian chồng lấp/shared resources**.

Một suite random order pass vẫn có thể fail parallel do static counter không thread-safe; một suite parallel pass với thứ tự cố định vẫn có thể phụ thuộc vào dữ liệu test trước. Chạy cả hai khi mục tiêu CI yêu cầu.

### 19.5. Thử lặp nhiều lần khi nghi ngờ flakiness

Lặp một test/class có thể phát hiện async task late write, timing hoặc state contamination. Khi fail:

- Giữ first failure.
- Ghi seed, order, resource IDs, environment và thread/worker state.
- Không tự động bỏ qua failure nếu lần chạy sau pass.
- Tìm race bằng barrier/latch hoặc fault injection nếu có thể.
- Chỉ sau khi sửa mới dùng repeated run để xác minh độ ổn định.

Repeated run không thay thế test oracle; mock sai boundary 100 lần vẫn là mock sai boundary.

## 20. JUnit order randomization: seed để replay, không phải để che lỗi

### 20.1. Cấu hình random order theo version đã pin

Ví dụ trong `junit-platform.properties`:

```properties
junit.jupiter.testmethod.order.default = org.junit.jupiter.api.MethodOrderer$Random
junit.jupiter.testclass.order.default = org.junit.jupiter.api.ClassOrderer$Random
junit.jupiter.execution.order.random.seed = 20261212
```

Nếu dự án cấu hình orderer qua annotation riêng hoặc test engine khác, xác minh cấu hình thực sự được nạp. Một file properties đặt nhầm classpath có thể khiến suite vẫn chạy theo order mặc định.

### 20.2. Seed cố định hữu ích cho replay, nhưng cần nhiều seed để khám phá

Một seed cố định giúp lặp lại thứ tự mà JUnit chọn trong môi trường tương ứng. Để khám phá nhiều permutation:

```text
CI PR:
  run suite with configured seed A
Nightly:
  run suite with seed B
  run suite with seed C
  run suite with seed D
On failure:
  store seed + ordered test identifiers + JUnit version
```

Không cần chạy hàng nghìn permutations trên mọi PR. Chọn số seed theo chi phí suite và rủi ro. Khi replay, dùng cùng test discovery/classpath/JUnit version vì thay đổi tập tests hoặc engine có thể làm sequence order khác.

### 20.3. Seed random input khác seed random order

Một property-based test có thể có seed riêng của generator; JUnit random order có seed của orderer. Ghi riêng:

```text
orderSeed = 20261212
dataSeed  = 0x5EED2026
testRunId = <unique CI run UUID>
```

Order seed tái tạo cách sắp test; data seed tái tạo input được generator tạo; testRunId tách resources. Đừng gộp chúng thành một số rồi không biết cần replay phần nào.

### 20.4. Random order không tự đảo thứ tự trong một workflow test

Nếu một test method gọi ba bước API tuần tự, JUnit random order không đảo thứ tự ba bước đó. Nếu cần kiểm tra permutation trong workflow, tạo tests/property cases riêng cho thứ tự event/action, hoặc điều khiển sequence trong một scenario có chủ đích.

## 21. Chẩn đoán hidden dependencies qua dấu hiệu thực tế

| Triệu chứng | Nguồn có thể chia sẻ | Cách xác minh |
| --- | --- | --- |
| Duplicate key chỉ khi suite | Fixed fixture ID/business key | Tìm mọi inserts dùng cùng key; cấp ID riêng. |
| Test query thấy nhiều rows hơn dự kiến | Query thiếu tenant/test ID hoặc cleanup thiếu | Query theo fixture ID và kiểm tra data ownership. |
| Chạy riêng pass, đảo thứ tự fail | Test trước seed/cache/property | Replay order seed; kiểm tra previous test và state diff. |
| Chạy tuần tự pass, parallel fail | Mutable singleton, shared queue, TRUNCATE, connection pool | Thread dump, resource keys, DB sessions, request journal. |
| Một test nhận HTTP response của test khác | MockWebServer response queue dùng chung | Server per method hoặc baseline/unique request ID. |
| Kafka consumer xử lý event cũ | Shared group/offset/topic | Event IDs, group offsets, auto-offset-reset. |
| Test sau nhận endpoint đã shutdown | Spring context cache + container lifecycle mismatch | Context cache key, mapped port, container state. |
| Test timezone fail sau test khác | Global TimeZone/Locale/system property | Ghi previous value, restore, ResourceLock hoặc loại bỏ global mutation. |
| Test fail sau khi method đã pass | Async worker còn sống/late write | Thread dump, task future, consumer/listener lifecycle. |
| Chỉ fail trên CI | Port/TZ/locale/CPU/Docker resources khác | Environment metadata, explicit configuration, readiness. |
| Test suite xanh nhưng có test bị skip | Build/test discovery/filter | JUnit XML, count tests, task/tag configuration. |
| Test cleanup xóa dữ liệu test khác | Global DELETE/TRUNCATE | SQL logs, schema/tenant scope, cleanup owner. |
| Chạy lại cùng seed vẫn không tái hiện | External state/version/timing không được ghi | Dependency versions, external IDs, request/event trace, test order. |

### 21.1. Lưu snapshot thông tin hữu ích khi failure

```text
Test: InvoiceWorkflowIT.issuesAnOpenInvoice
Execution mode: sequential / concurrent
JUnit order seed: <seed>
Previous test: <class.method>
Test run ID: <uuid>
Tenant/invoice IDs: <owned identifiers>
Spring context: <configuration/profile identity>
PostgreSQL: <image/version/schema>
Kafka topic/group/offset: <test-owned metadata>
HTTP server: <mapped port/request baseline>
Async tasks: <running/completed/cancelled>
Failure: <root exception + assertion>
Cleanup: <resources deleted or remaining>
```

Đây là mẫu diagnostics, không phải log từ một lần chạy cụ thể. Mask IDs nếu dữ liệu không phải fixture giả; không ghi credentials, access tokens hoặc PII.

### 21.2. Chụp thread dump khi test bị treo

Nếu suite treo, thread dump có thể cho thấy:

- Test thread đang đợi `Future.get`.
- Worker thread đang đợi connection từ Hikari.
- Kafka listener đang block trong callback.
- Thread đang chờ monitor/lock của static resource.
- HTTP client đang chờ response không timeout.

Thread dump giúp phân biệt deadlock JVM, pool starvation và external wait; nó không tự chứng minh database deadlock. Khi cần, kết hợp PostgreSQL `pg_stat_activity`/`pg_locks`, Hikari metrics và broker consumer lag.

## 22. Những anti-pattern khiến suite xanh giả

1. **Test B đọc row do test A tạo.** Chạy riêng hoặc đảo thứ tự sẽ lộ dependency.
2. **Dùng IDs/business keys cố định toàn suite.** Unique conflicts và dedupe collision.
3. **Query không filter tenant/fixture ID.** Có thể đọc state của test khác.
4. **Cleanup bằng `TRUNCATE` trên shared database.** Xóa fixture đang được test khác sử dụng.
5. **Bọc mọi integration test trong `@Transactional`.** Che commit visibility và worker thread behavior.
6. **Dùng `@Order` để suite xanh.** Giữ dependency vào thứ tự.
7. **Tắt random order vì một test đỏ.** Bỏ phép phát hiện hidden state.
8. **Tắt parallel vĩnh viễn khi có race.** Không điều tra shared resource/bug.
9. **Dùng `@DirtiesContext` cho mọi test.** Tăng chi phí nhưng không xóa DB/Kafka/cloud state.
10. **Dừng Testcontainer sau mỗi method trong khi Spring context cache vẫn giữ bean.** Bean trỏ endpoint cũ.
11. **Dùng static mutable fixture builder.** State rò qua methods.
12. **Đổi `TimeZone`/`System` property không restore.** Global JVM state ảnh hưởng tests sau.
13. **Dùng shared MockWebServer queue mà không consume requests.** Test sau đọc nhầm response.
14. **Dùng consumer group chung và reset offset giữa tests.** Đọc/bỏ lỡ events của nhau.
15. **Không dừng executor/listener/background job.** Late write phá test sau.
16. **Dùng common pool rồi không thể quản lý task.** Task có thể sống qua test.
17. **Dọn fixture trước khi worker kết thúc.** Tạo FK errors/late updates.
18. **Hardcode port/path/file name.** Collision trên CI.
19. **Giả định sequence bắt đầu ở 1.** Fail khi test trước đã insert.
20. **Seed random cố định nhưng resource IDs cũng cố định.** Replay được input nhưng không isolation.
21. **Chỉ chạy test riêng rồi kết luận suite ổn.** Không tìm cross-test dependency.
22. **Chỉ chạy suite tuần tự.** Không tìm race do overlap.
23. **Chỉ chạy parallel nhưng giữ order cố định.** Có thể bỏ sót dependency thứ tự.
24. **Assert count chung thay vì exact IDs.** Row cũ có thể làm test pass.
25. **Nuốt cleanup exception.** Rò resource mà không có failure.
26. **Dùng retry JUnit để biến lần chạy đỏ thành build xanh.** Che flakiness.
27. **Dùng `@ResourceLock` nhưng các tests liên quan dùng key khác.** Không có coordination thật.
28. **Dùng `@Isolated` rồi giả định process khác cũng bị khóa.** Phạm vi chỉ trong JUnit test plan.
29. **Dùng mutable singleton `Clock`/cache trong parallel tests.** Test thay state của nhau.
30. **Build xanh nhưng 0 integration tests được thực thi.** Không có bằng chứng suite chạy.

## 23. Bài tập thực hành và lời giải định hướng

### Tình huống A — Test B chỉ pass sau test A

Test A tạo invoice `INV-100`; test B issue invoice đó nhưng không tự tạo fixture.

**Hướng giải:** gộp workflow nếu là một scenario hoặc để test B tự tạo invoice. Chạy B riêng và đảo thứ tự để xác minh dependency đã biến mất.

### Tình huống B — Chạy cả suite bị duplicate email

Nhiều tests insert cùng `user@example.test`; chạy riêng từng test đều pass.

**Hướng giải:** tạo email/test identity riêng cho mỗi test hoặc namespace theo testRunId. Assert bằng ID do fixture trả về, không dùng một giá trị cố định cho toàn suite.

### Tình huống C — Chỉ fail khi parallel

Hai methods cùng dùng static `MockWebServer` và enqueue response khác nhau; một test lấy response của test kia.

**Hướng giải:** server riêng theo method hoặc serialize đúng resource bằng cùng `@ResourceLock`. Tốt hơn là request routing có ID và lifecycle rõ; kiểm tra request journal và không còn in-flight tasks.

### Tình huống D — Test sau nhận dữ liệu đã bị cleanup

Test A chạy `TRUNCATE invoices`; test B đang chờ đọc invoice do chính B tạo.

**Hướng giải:** cleanup theo owned IDs hoặc database/schema riêng. Không dùng global truncate trên shared resource.

### Tình huống E — Spring bean vẫn gọi port cũ

Test class dừng MockWebServer trong `@AfterEach`; Spring context cached giữ singleton client trỏ port đó.

**Hướng giải:** cho server sống cùng context, hoặc tạo context/client riêng theo lifecycle. Đừng thay endpoint bằng system property sau khi context đã bind.

### Tình huống F — Random order fail nhưng fixed order pass

Test B cần static cache do test A điền.

**Hướng giải:** bỏ shared mutable cache hoặc reset theo ownership; B phải tự chuẩn bị precondition. Giữ seed fail làm regression evidence.

### Tình huống G — Test Kafka đọc event cũ

Consumer group dùng chung từ các test trước và offset reset về earliest.

**Hướng giải:** group/topic namespace phù hợp, event IDs riêng, filter projection theo exact ID, chờ listener hoàn tất trước cleanup.

### Tình huống H — Async worker update sau khi test kết thúc

Test gọi `runAsync` trên common pool, assert pending rồi return. Worker hoàn tất sau đó và sửa DB.

**Hướng giải:** executor do test sở hữu, Future có deadline, gate nếu cần kiểm tra pending, release và await worker trước teardown. Không để background task sống qua test.

### Tình huống I — `@Transactional` test không thấy row ở worker

Fixture được insert trong test transaction chưa commit; worker dùng connection khác.

**Hướng giải:** commit fixture trước khi worker chạy, không đặt outer transaction lên test xuyên threads; query committed state sau khi futures hoàn tất.

### Tình huống J — Chạy random order seed cố định vẫn có flakiness

Test dùng seed cho JUnit order nhưng thread scheduling, Kafka delivery và UUID/resource state vẫn thay đổi.

**Hướng giải:** ghi riêng order seed, data seed, testRunId; dùng latches/await, IDs riêng, resource isolation và fault injection. Order seed chỉ replay thứ tự test, không điều khiển mọi nguồn bất định.

### Tình huống K — `@DirtiesContext` không sửa được duplicate DB rows

Spring context mới được tạo nhưng PostgreSQL static container vẫn giữ rows từ test trước.

**Hướng giải:** cleanup DB fixture theo IDs hoặc schema/database riêng; `@DirtiesContext` chỉ quản lý Spring context cache.

### Tình huống L — Test đổi timezone làm test khác fail

Một test đặt default timezone UTC rồi assertion fail trước khi restore.

**Hướng giải:** restore trong `finally`, dùng timezone tường minh nếu có thể, và dùng cùng `@ResourceLock` key cho tests phải truy cập global timezone. Không để global mutation chạy song song thiếu coordination.

### Tình huống M — Suite xanh tuần tự nhưng đỏ song song do pool

Mỗi test cần hai DB connections; parallelism cao làm Hikari pool hết connection.

**Hướng giải:** đo pool active/pending, tính peak connections, giảm parallelism hoặc điều chỉnh pool có căn cứ. Phân biệt pool timeout với PostgreSQL deadlock; không chỉ tăng test timeout.

### Tình huống N — Test chạy riêng pass, cả suite fail vì sequence

Assertion yêu cầu `id=1`, nhưng tests trước đã consume sequence.

**Hướng giải:** bỏ giả định sequence, dùng ID được trả về; nếu contract cần ID cụ thể thì cấp ID tường minh trong schema/test.

### Tình huống O — Test file export ghi đè nhau

Mọi tests ghi `./export.csv` trong working directory chung.

**Hướng giải:** dùng `@TempDir` hoặc path namespaced theo test; đóng file handles và chờ async export hoàn tất trước cleanup.

### Tình huống P — Test chạy được riêng nhưng thiếu profile

Suite launcher đặt profile `integration`, còn chạy riêng từ IDE không nạp profile nên client trỏ endpoint mặc định.

**Hướng giải:** khai báo test profile/properties trong cấu hình test hoặc runner được quản lý; ghi lại configuration cần thiết, tránh phụ thuộc shell state ẩn.

### Tình huống Q — Test order được “sửa” bằng `@Order`

Nhóm đặt test seed luôn chạy trước test consumer để suite xanh.

**Hướng giải:** nếu là một workflow, gộp vào một test; nếu là hai test độc lập, test consumer tự tạo event/fixture. Randomize order lại để xác minh.

### Tình huống R — Test async chờ consumer nhưng cleanup xóa event

Test xóa outbox row ngay sau khi publisher gửi message, consumer chưa commit projection.

**Hướng giải:** chờ processed marker/projection theo event ID, hoặc dừng consumer theo lifecycle rõ trước cleanup. Không xóa shared outbox/topic giữa tests song song.

### Bài thực hành tổng hợp: tìm và loại bỏ dependency ẩn

1. Chọn một integration test hiện pass khi chạy riêng.
2. Ghi lại mọi resource nó chạm: DB tables, IDs, context beans, HTTP server, Kafka topics/groups, files, system properties và async tasks.
3. Chạy method riêng, cả class và package/suite; ghi kết quả và môi trường.
4. Bật random method/class order với seed có thể replay; ghi test order khi fail.
5. Chạy parallel mode ở mức nhỏ sau khi fixture/resource ownership đã rõ.
6. Nếu fail, phân loại data collision, global state, context lifecycle, background work, pool contention hay external resource.
7. Tạo fixture IDs riêng, cleanup đúng ownership và stop workers.
8. Viết regression assertion chứng minh test không cần state từ test khác.
9. Chạy lại method riêng, suite bình thường, random order nhiều seed và parallel mode.
10. Lưu diagnostics; xác nhận không có tests bị skip và không có cleanup/resource leak.

Với mỗi bước, ghi **Given – When – Then**, tài nguyên được sở hữu, test execution mode, expected committed state, seed/order, deadline và failure evidence. Mục tiêu không phải làm mọi test chạy cùng lúc bằng mọi giá; mục tiêu là các tests độc lập thật và những resource dùng chung được quản lý minh bạch.

## 24. Checklist trước khi kết luận suite không có hidden dependency

- [ ] Test method có thể chạy riêng mà không cần test khác seed dữ liệu.
- [ ] Test tạo fixture của chính nó và giữ IDs/business keys đã tạo.
- [ ] Không dùng email, invoice ID, event ID hoặc idempotency key cố định cho toàn suite.
- [ ] Random seed cho input được phân biệt với testRunId/resource namespace.
- [ ] Assertions filter theo exact IDs/tenant/version, không chỉ count chung.
- [ ] Cleanup chỉ xóa rows/resources do test sở hữu; không truncate shared tables.
- [ ] Fixture đã commit trước khi worker thread/HTTP server/Kafka consumer cần đọc.
- [ ] Transaction topology của test tương ứng boundary cần kiểm chứng; outer test rollback không che commit.
- [ ] Testcontainers container scope tương thích Spring context lifecycle.
- [ ] Database/schema/sequence state không được giả định sạch giữa test methods.
- [ ] Spring singleton beans không giữ mutable per-test state.
- [ ] `@DirtiesContext` chỉ dùng khi context lifecycle thật sự cần reset; không dùng để che DB/Kafka state.
- [ ] Dynamic properties/endpoints được đăng ký trước context startup và container sống đủ lâu.
- [ ] System properties, TimeZone, Locale, static registries và ThreadLocal được restore/clear.
- [ ] Nếu global resource không thể cô lập, tests liên quan dùng cùng `@ResourceLock` key hoặc `@Isolated` với phạm vi phù hợp.
- [ ] `@TestInstance(PER_CLASS)` không chia sẻ mutable fields giữa concurrent methods thiếu đồng bộ.
- [ ] MockWebServer/WireMock request queues, counters và response queues có ownership/baseline rõ.
- [ ] Kafka topics/groups/offsets/event IDs được cô lập; consumer không đọc event cũ của test khác.
- [ ] Scheduler/background workers/listeners/executors dừng hoặc hoàn tất trước cleanup.
- [ ] Không dùng common pool cho task cần lifecycle ownership nếu không có cách quản lý phù hợp.
- [ ] Futures/latches/HTTP/DB waits có timeout hữu hạn và teardown xử lý task còn chạy.
- [ ] Files dùng `@TempDir` hoặc namespace riêng; ports được bind động; cloud bucket/prefix riêng.
- [ ] Parallelism phù hợp DB pool, Docker capacity, broker và HTTP fake resources.
- [ ] Test suite chạy bình thường, chạy đảo/random order và replay được seed fail.
- [ ] Random order seed và random data seed được ghi riêng; không nhầm seed với deterministic scheduling.
- [ ] Parallel execution được kiểm tra sau khi resource ownership rõ, không dùng để che shared state.
- [ ] Repeated runs giữ first failure; không dùng retry JUnit để biến flaky test thành pass.
- [ ] Có diagnostics: previous test/order seed, fixture IDs, context/resource lifecycle, thread state và root cause.
- [ ] Test chạy thật trong CI; report xác nhận số integration tests được thực thi, không phải 0.
- [ ] Kết luận nêu rõ giới hạn: tests trong cùng JUnit JVM không tự cô lập process/CI jobs khác.

## Kết luận

Một integration test pass khi chạy riêng chỉ chứng minh nó hoạt động trong **một trạng thái cụ thể**. Chạy toàn suite giúp phát hiện dữ liệu, context, global state và worker bị chia sẻ; đảo/ngẫu nhiên thứ tự tìm test phụ thuộc vào state do test trước để lại; parallel execution làm lộ race trên tài nguyên dùng chung. Ba cách chạy này cần được kết hợp với repeated runs và diagnostics, thay vì dùng một thứ tự cố định để giữ suite xanh.

Để loại bỏ hidden dependencies, mỗi test cần **fixture ownership rõ ràng**, IDs/namespace riêng, transaction boundary đúng, cleanup chỉ trên tài nguyên của mình và lifecycle đầy đủ cho Spring context, Testcontainers, HTTP server, Kafka consumer, executor, filesystem và cloud resources. JUnit random order/seed giúp tái hiện thứ tự; `@ResourceLock`/`@Isolated` có thể khoanh vùng global resources nhưng không thay thế isolation giữa processes hoặc CI jobs. Parallel execution chỉ đáng tin khi DB pool và shared state đã được tính đến.

**Tiêu chí cuối cùng:** test chạy riêng, trong suite, đảo thứ tự và song song đều tự chuẩn bị được điều kiện cần, chỉ quan sát resource nó sở hữu, kết thúc công việc trước cleanup và thất bại đúng khi contract bị vi phạm. Khi một test chỉ xanh nhờ test khác chạy trước, một container cũ, một cache global hoặc một worker còn sống, đó chưa phải suite ổn định; đó là một dependency cần được tìm ra và loại bỏ.
