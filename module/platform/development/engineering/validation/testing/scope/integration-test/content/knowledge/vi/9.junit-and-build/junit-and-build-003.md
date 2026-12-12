# Fixture bằng lifecycle callback hoặc JUnit extension

## 1. Mục tiêu: chuẩn bị đúng dữ liệu, đúng thời điểm, đúng phạm vi

Một bài kiểm thử tích hợp tốt không chỉ có assertion đúng. Nó còn cần môi trường và dữ liệu đầu vào đủ xác định để khi thất bại, ta biết lỗi xuất phát từ hệ thống đang kiểm tra thay vì dữ liệu của bài test trước. Trong JUnit 5 (JUnit Jupiter), hai cơ chế thường dùng để xây dựng fixture là **lifecycle callback** như `@BeforeEach` và `@AfterEach`, và **JUnit extension** thông qua `@ExtendWith`, `@RegisterExtension` cùng những interface mở rộng.

Bài thuộc chương **JUnit và build**, trong phạm vi module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu của module là thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và dependency bên ngoài. Ta thực hành với **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu** để có bộ test ổn định trên CI.

Sau bài học, bạn có thể:

- Phân biệt **test fixture**, **hạ tầng test** và **trạng thái nghiệp vụ**; chọn vòng đời tương ứng.
- Hiểu thời điểm chạy của `@BeforeAll`, `@BeforeEach`, `@AfterEach`, `@AfterAll` và các callback trong JUnit extension.
- Biết khi nào để fixture ngay trong test, trích sang factory/helper, dùng callback hay xây extension tái sử dụng.
- Tạo extension quản lý HTTP stub có vòng đời theo từng test và cung cấp resource qua `ParameterResolver`.
- Tích hợp fixture với Spring TestContext, PostgreSQL/Kafka Testcontainers và transaction mà không làm sai kiểm chứng commit.
- Ngăn dữ liệu tồn dư, test phụ thuộc thứ tự, rò socket/container và các tình huống flaky trong CI.

**Nguyên tắc:** fixture cần làm rõ điều kiện **Given**, giữ ranh giới tích hợp đang kiểm chứng là thật và chỉ sống đủ lâu cho những ca cần dùng.

## 2. Ba khái niệm cần tách: infrastructure, fixture và assertion

Giả sử ứng dụng Order nhận `POST /orders`, ghi đơn và outbox trong PostgreSQL, publisher gửi `order.created` qua Kafka; consumer gọi Inventory HTTP và cập nhật đơn thành `CONFIRMED` hoặc `REJECTED`.

```mermaid
flowchart LR
    TEST["JUnit test"] --> API["Order API / Service"]
    API --> DB[("PostgreSQL")]
    DB --> OUT["Outbox Publisher"]
    OUT --> K[("Kafka")]
    K --> CON["Reservation Consumer"]
    CON --> HTTP["Inventory HTTP stub"]
    CON --> DB
```

Trong ví dụ này, mỗi loại tài nguyên phục vụ một mục tiêu:

| Loại | Ví dụ | Phạm vi sống hợp lý | Bằng chứng |
| --- | --- | --- | --- |
| **Infrastructure** | PostgreSQL Testcontainer, Kafka Testcontainer, HTTP stub server | Một class, suite hoặc test JVM nếu được cô lập | Dependency thật sẵn sàng và reachable |
| **Fixture dữ liệu** | Đơn `PENDING`, outbox event, Kafka event, HTTP stub mapping | Theo từng test hoặc trường hợp tham số | Điều kiện đầu vào được tạo chính xác |
| **Trạng thái runtime** | Retry counter, consumer offset, stub request journal, scheduler job | Phải reset/cô lập theo test | Test không phụ thuộc ca chạy trước |
| **Hành động (Act)** | Gửi HTTP request, gọi service, publish Kafka event | Trong test hoặc helper có tên rõ | Tương tác đúng boundary |
| **Assertion (Then)** | HTTP status, dữ liệu đã commit, message được xử lý, idempotency | Sau Act, có thể dùng polling cho async | Hành vi nghiệp vụ đúng hợp đồng |

Không gọi mọi đoạn mã setup là “fixture”. Khởi tạo PostgreSQL là chuẩn bị hạ tầng; chèn một hàng `orders` để test consumer mới là fixture nghiệp vụ. Phân biệt này giúp không khởi động cả broker chỉ để tạo một test order.

Một fixture tốt trả lời ba câu: **dữ liệu nào**, **do ai sở hữu**, **được dọn lúc nào**. Một helper tên `setupEverything()` âm thầm ghi database, gửi Kafka và mở HTTP server khiến các câu hỏi đó khó trả lời.

## 3. Dòng thời gian của JUnit Jupiter

JUnit 5 cung cấp các annotation lifecycle cho mã thuộc test class:

| Annotation | Thời điểm gọi | Mục đích thường dùng |
| --- | --- | --- |
| `@BeforeAll` | Một lần trước các test trong container/lớp tương ứng | Tạo dữ liệu tham chiếu bất biến, chuẩn bị tài nguyên theo class |
| `@BeforeEach` | Trước **mỗi lần thực thi** test | Tạo fixture riêng, reset stub, gán ID/cấu hình cho ca |
| `@Test` / `@ParameterizedTest` | Chạy nội dung ca | Act và Assert theo hợp đồng |
| `@AfterEach` | Sau **mỗi lần thực thi** test | Cleanup dữ liệu bên ngoài transaction, kiểm tra tài nguyên đã đóng |
| `@AfterAll` | Một lần sau các test của container/lớp tương ứng | Dọn tài nguyên sở hữu ở scope class |

Đường đi đơn giản cho **một test method**:

```mermaid
flowchart TD
    A["@BeforeAll: một lần cho class"] --> B["Extension BeforeEachCallback"]
    B --> C["@BeforeEach: fixture mỗi test"]
    C --> D["Extension BeforeTestExecutionCallback"]
    D --> E["@Test / @ParameterizedTest"]
    E --> F["Extension AfterTestExecutionCallback"]
    F --> G["@AfterEach: cleanup mỗi test"]
    G --> H["Extension AfterEachCallback"]
    H --> I{"Còn test?"}
    I -->|Có| B
    I -->|Không| J["@AfterAll: một lần cho class"]
```

Sơ đồ giản lược để thấy **những điểm mở rộng chính**. Extension `BeforeAllCallback` chạy trước callback `@BeforeAll`; `AfterAllCallback` chạy sau `@AfterAll`. Các `TestInstanceFactory`, `TestInstancePostProcessor`, interceptor, callback trên interface/superclass, quy tắc thứ tự của nhiều extension và các trường hợp lỗi có thể bổ sung bước. Nếu có Spring, **SpringExtension** còn phối hợp với những `TestExecutionListener` của Spring TestContext.

### 3.1. PER_METHOD và PER_CLASS khác nhau thế nào?

Mặc định JUnit Jupiter dùng `TestInstance.Lifecycle.PER_METHOD`: mỗi test method có **một đối tượng test class mới**. Điều đó giúp instance fields không tình cờ giữ state từ test khác.

```java
class OrderRepositoryIT {
    private String externalId;

    @BeforeEach
    void setUp() {
        externalId = "it-order-" + UUID.randomUUID();
    }
}
```

Với `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, một test instance được dùng chung giữa các method. Khi đó `@BeforeAll` và `@AfterAll` có thể là **instance methods**; tuy nhiên mutable fields dùng chung dễ gây test phụ thuộc thứ tự hoặc race khi chạy song song.

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PerClassExample {
    @BeforeAll
    void initializeOnce() {
        // Chỉ tạo tài nguyên class-scoped nếu thực sự cần.
    }
}
```

**Không bật PER_CLASS chỉ để tránh viết `static`**. Hãy chọn theo resource lifecycle và mức độ an toàn của trạng thái chia sẻ. Một instance field chỉ nên giữ fixture per-test nếu `@BeforeEach` gán lại đầy đủ và test không cùng thay đổi field trong chế độ chạy song song.

### 3.2. @ParameterizedTest cũng chạy lifecycle callback cho từng lượt

Mỗi bộ arguments của `@ParameterizedTest` là một lần thực thi test với các callback before/after tương ứng. Nếu gọi fixture DB ở `@BeforeEach`, nó sẽ được tạo **mỗi invocation**. Đây là điều tốt khi các ca cần dữ liệu độc lập, nhưng tốn chi phí nếu `@BeforeEach` lại chạy migration hoặc khởi động cả một container.

`@Nested` nhóm điều kiện; nested class có lifecycle callbacks riêng, cộng với callbacks của các cấp cha theo mô hình JUnit. Khi cần chia sẻ một điều kiện với nhiều method, hãy đặt fixture ở mức scope hẹp nhất có ích.

## 4. Khi nào nên tạo fixture trực tiếp trong test?

Đối với dữ liệu chỉ có một lần dùng, cách rõ ràng nhất thường là giữ trong chính test:

```java
@Test
void givenDuplicateExternalId_whenSavingOrder_thenDatabaseRejectsInsert() {
    String externalId = "it-" + UUID.randomUUID();
    orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));

    assertThatThrownBy(() ->
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId))
    ).isInstanceOf(DataIntegrityViolationException.class);
}
```

Mã minh họa giả định có unique constraint thực trên `external_order_id`, repository, entity fixture và Spring exception translation tương ứng. Vì mục đích là **test trùng key**, đặt hai lệnh tạo order cạnh assertion giúp người đọc hiểu chính xác nguyên nhân lỗi.

Không cần đẩy những thao tác riêng biệt này vào `@BeforeEach` chỉ vì đội phát triển muốn mọi test có phương thức `setUp()`. Nếu trong class có test “không có order” hoặc “DB rỗng”, setup mặc định tạo order sẽ làm hỏng ý nghĩa của chúng.

Khi có nhiều test cần cùng cấu trúc nhưng dữ liệu khác nhau, trích **builder/factory**:

```java
final class OrderFixtures {
    static Order pendingOrder(String externalId) {
        return new Order(
            UUID.randomUUID(),
            externalId,
            "BOOK-1",
            2,
            OrderStatus.PENDING
        );
    }
}
```

`OrderFixtures` ở đây chỉ tạo object **chưa persist**. Tên `pendingOrder()` mô tả trạng thái dữ liệu; helper khác như `persistPendingOrder()` mới có quyền ghi DB. Tách tạo object khỏi side effect giúp test quyết định lúc nào mở transaction và có cần flush/commit hay không.

## 5. Dùng @BeforeEach cho fixture dữ liệu của một lớp repository

Đây là dạng sử dụng phổ biến khi toàn bộ class có một điều kiện Given giống nhau: mọi test đều bắt đầu với một order đã được ghi trong PostgreSQL test.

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
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    String externalId;

    @BeforeEach
    void givenExistingPendingOrder() {
        externalId = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));
        entityManager.clear();
    }

    @Test
    void whenFindingByExternalId_thenReloadedOrderIsPending() {
        Order reloaded = orders.findByExternalOrderId(externalId)
            .orElseThrow();
        assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PENDING);
    }

    @Test
    void whenFindingUnknownExternalId_thenReturnsEmpty() {
        assertThat(orders.findByExternalOrderId("unknown-" + UUID.randomUUID()))
            .isEmpty();
    }
}
```

Các tên entity/repository, constructor, schema và import thuộc hệ thống ví dụ; bạn phải bổ sung dependency JUnit Jupiter, Spring Data JPA, Testcontainers, PostgreSQL driver, AssertJ cùng migration/schema thực tế.

**Điều được chứng minh:** `saveAndFlush()` và truy vấn lại trên PostgreSQL thực kiểm tra SQL, mapping, constraint và hành vi repository trong **transaction của test**.

**Điều chưa được chứng minh:** dữ liệu đã commit sau khi HTTP request thành công. Với `@DataJpaTest`, mặc định Spring bọc test trong transaction và rollback khi kết thúc. `entityManager.clear()` chỉ làm sạch persistence context, không tạo commit độc lập.

Nên giữ `@BeforeEach` ngắn, làm một việc rõ ràng. Nếu một lớp có cả test cần DB rỗng và test cần order đã tồn tại, tách `@Nested` hoặc đặt fixture vào test liên quan thay vì luôn tạo order.

## 6. @AfterEach: dọn đúng thứ mình sở hữu

`@AfterEach` phù hợp để dọn những resource **mỗi test đã mở**: file tạm, HTTP stub request journal, database rows đã commit từ thread khác, trạng thái của fake server hoặc tài nguyên cần close.

Ví dụ hình thức:

```java
class TemporaryFileIT {
    Path workDir;

    @BeforeEach
    void createDirectory() throws IOException {
        workDir = Files.createTempDirectory("order-it-");
    }

    @AfterEach
    void deleteDirectory() throws IOException {
        if (workDir != null) {
            try (Stream<Path> files = Files.walk(workDir)) {
                for (Path path : files.sorted(
                        Comparator.reverseOrder()
                ).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
```

Ví dụ trên sử dụng `Stream.toList()` (Java 16+) để liệt kê file; nếu dự án dùng Java cũ hơn, dùng cách duyệt tương đương. Với nhu cầu thư mục tạm thông thường, **`@TempDir` của JUnit Jupiter** dễ và an toàn hơn vì JUnit có thể quản lý việc tạo/dọn:

```java
@Test
void writesReportToTemporaryDirectory(@TempDir Path workDir)
        throws IOException {
    Path report = workDir.resolve("report.txt");
    Files.writeString(report, "ok");
    assertThat(Files.readString(report)).isEqualTo("ok");
}
```

Không viết `@AfterEach` chỉ để dọn dữ liệu mà `@DataJpaTest` đã rollback mặc định. Ngược lại, với `@SpringBootTest(webEnvironment = RANDOM_PORT)` hoặc Kafka listener, request/event có thể chạy ở **thread và transaction khác**. Rollback của transaction JUnit **không thu hồi** những thay đổi đã commit ở thread đó; cleanup phải có cơ chế thực tế.

### 6.1. Chống teardown gây hại cho test khác

Nếu suite chạy song song trên cùng database, tránh `TRUNCATE orders` trong `@AfterEach`: nó có thể xóa order đang dùng trong test khác. Hãy dùng `externalOrderId` riêng hoặc database/schema riêng cho suite. Khi cần xóa theo `orderId`, phải xét FK, outbox, retry table và **đợi worker bất đồng bộ hoàn tất**.

`@AfterEach` không phải chỗ giấu lỗi: nếu cleanup thất bại, hãy để JUnit báo lỗi đó cùng đủ thông tin chẩn đoán. Tuy nhiên cần tránh việc một cleanup exception gây khó nhận ra lỗi nghiệp vụ gốc; giữ teardown đơn giản và chỉ làm với những resource thực sự thuộc test.

## 7. @BeforeAll và @AfterAll: chỉ cho thứ dùng chung an toàn

Mở rộng một database hoặc Kafka broker cho cả test class có lợi khi startup tốn thời gian. Trong Testcontainers JUnit Jupiter extension, `@Container` trên field **static** được quản lý theo class; trên instance field thường được quản lý theo method.

```java
@Testcontainers
class SharedKafkaIT {
    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
        );

    @BeforeAll
    static void explainLifecycle() {
        // Kafka container do JUnit Testcontainers extension quản lý.
        // Không cần tự gọi kafka.start()/kafka.stop() ở đây.
    }

    @Test
    void publishesEvent() {
        // Dùng kafka.getBootstrapServers() cho client trong host JVM.
    }
}
```

API cụ thể của Kafka container phụ thuộc phiên bản Testcontainers và artifact tương ứng; các phiên bản mới có thể dùng `ConfluentKafkaContainer`. Ví dụ dùng hình thức phổ biến để minh họa vòng đời; đồng bộ class và image với phiên bản thư viện dự án.

Đặt `@BeforeAll` cho fixture **bất biến** như định nghĩa dữ liệu tham chiếu hoặc chuẩn bị topic có thể dùng chung; không đặt order mang trạng thái `PENDING` làm dữ liệu chung nếu nhiều test cùng cập nhật nó. Một data fixture bị hai test thay đổi sẽ làm kết quả phụ thuộc thứ tự.

Để tự quản lý một server class-scoped, dùng `@BeforeAll` start và `@AfterAll` stop có thể hợp lý. Nhưng với resource đã có extension quản lý (Testcontainers, WireMock JUnit extension, `@TempDir`), đừng quản lý vòng đời **thêm lần nữa**: dễ tạo double start/stop hoặc giữ socket sai thời điểm.

## 8. Khi callback bắt đầu trở nên quá tải

`@BeforeEach` trực tiếp đủ tốt khi fixture nhỏ và chỉ phục vụ một class. Độ phức tạp tăng khi có nhiều lớp test cùng cần:

- HTTP stub start trên port động, reset mappings sau từng test, và tự stop.
- Fixture được inject vào test method mà không dùng biến static.
- Mỗi test mở/đóng một tài nguyên cần cleanup chắc chắn.
- Nhiều bước setup có thể thất bại, cần quản lý phạm vi và đóng resource.
- Muốn mô tả **quy tắc chung** của cả suite mà không lặp callback ở từng class.

Đây là những trường hợp có thể dùng **JUnit extension**. Extension không nhất thiết tốt hơn callback; nó là công cụ đóng gói một trách nhiệm có tính **xuyên lớp** và vòng đời rõ ràng.

| Tiêu chí | Lifecycle callback trong test class | JUnit extension |
| --- | --- | --- |
| Phạm vi phù hợp | Một class hoặc nhóm test lồng nhau | Dùng lại qua nhiều class |
| Dữ liệu nghiệp vụ cụ thể | Dễ đọc ngay tại test | Có nguy cơ giấu Given nếu extension tạo quá nhiều |
| Quản lý port/resource | Làm được, nhưng lặp mã | Callback, Store, ParameterResolver tái sử dụng |
| Truyền resource | Instance field hoặc `@BeforeEach` | ParameterResolver/field qua cơ chế riêng |
| Tính mở rộng | Đơn giản, ít abstraction | Tốt nếu có trách nhiệm thống nhất |
| Tương tác với Spring | Bean được `@Autowired` trong test | Phải xét SpringExtension, context và transaction listener |
| Khả năng chẩn đoán | Bước setup dễ nhìn | Cần tên extension, log và lỗi rõ |

**Quy tắc chọn:** dữ liệu nghiệp vụ đặc thù nên **hiện rõ gần test**; cơ chế khởi tạo/đóng một tài nguyên lặp lại giữa nhiều test mới đáng gói thành extension.

## 9. Các interface quan trọng của JUnit Jupiter Extension

JUnit Jupiter cho phép extension tham gia các điểm trong lifecycle:

| Interface | Điểm chạy hoặc chức năng | Ví dụ sử dụng |
| --- | --- | --- |
| `BeforeAllCallback` | Trước `@BeforeAll` cho container test | Start tài nguyên theo class |
| `AfterAllCallback` | Sau `@AfterAll` | Stop tài nguyên theo class |
| `BeforeEachCallback` | Trước `@BeforeEach` | Tạo HTTP stub mỗi test |
| `AfterEachCallback` | Sau `@AfterEach` | Đóng HTTP stub mỗi test |
| `BeforeTestExecutionCallback` | Ngay trước thực thi test method | Đo thời gian riêng phần Act/Assert |
| `AfterTestExecutionCallback` | Ngay sau thực thi test method | Thu thập kết quả/thời gian |
| `ParameterResolver` | Hỗ trợ inject tham số được JUnit giải quyết | Cung cấp HTTP stub, dữ liệu test tùy biến |
| `TestInstancePostProcessor` | Xử lý test instance vừa được tạo | Inject tài nguyên theo quy ước riêng |
| `TestWatcher` | Nhận thông báo kết quả test | Ghi thông tin lỗi/metric, không phải cơ chế cleanup duy nhất |
| `InvocationInterceptor` | Bao quanh những điểm thực thi | Chỉ dùng khi thật sự cần thay đổi cách invoke |

`ExtensionContext` cung cấp thông tin test đang chạy và `Store` để lưu state theo scope thay vì dùng static mutable map toàn cục. Tránh nhét nhiều vai trò vào một extension lớn quản lý cả DB, Kafka, HTTP, business fixture và assertion; chia thành những thành phần có trách nhiệm rõ.

### 9.1. Đăng ký extension

Có hai hình thức thông dụng:

```java
@ExtendWith(InventoryStubExtension.class)
class InventoryClientIT {
    // Extension được JUnit khởi tạo từ class.
}
```

Hoặc:

```java
class InventoryClientIT {
    @RegisterExtension
    static final SomeConfiguredExtension extension =
        new SomeConfiguredExtension(/* cấu hình cho class này */);
}
```

`@ExtendWith` phù hợp khi extension được khai báo theo class; `@RegisterExtension` phù hợp với instance đã cấu hình. Việc dùng static hay instance field của `@RegisterExtension` ảnh hưởng callbacks có thể chạy ở cấp class: instance extension được đăng ký sau khi test instance tồn tại và không thể mặc định đảm nhiệm mọi callback class-level theo cách giống static extension.

## 10. Ví dụ đầy đủ: extension quản lý WireMock theo từng test

**Mục tiêu:** mỗi test có HTTP stub riêng, sử dụng socket HTTP thật và không ảnh hưởng test khác. Extension cung cấp `WireMockServer` như tham số test method. Đây là một **HTTP adapter integration test**, nghĩa là HTTP client của Order chạy thật còn Inventory là stub server.

### 10.1. Viết extension

```java
public final class InventoryStubExtension
        implements BeforeEachCallback, AfterEachCallback, ParameterResolver {

    private static final ExtensionContext.Namespace NAMESPACE =
        ExtensionContext.Namespace.create(InventoryStubExtension.class);
    private static final String SERVER = "inventory-server";

    private ExtensionContext.Store store(ExtensionContext context) {
        return context.getStore(NAMESPACE);
    }

    @Override
    public void beforeEach(ExtensionContext context) {
        WireMockServer server =
            new WireMockServer(wireMockConfig().dynamicPort());
        server.start();
        store(context).put(SERVER, server);
    }

    @Override
    public boolean supportsParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        return parameterContext.getParameter().getType()
            .equals(WireMockServer.class);
    }

    @Override
    public Object resolveParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        WireMockServer server =
            store(extensionContext).get(SERVER, WireMockServer.class);
        if (server == null) {
            throw new ParameterResolutionException(
                "Inventory HTTP stub has not started"
            );
        }
        return server;
    }

    @Override
    public void afterEach(ExtensionContext context) {
        WireMockServer server =
            store(context).remove(SERVER, WireMockServer.class);
        if (server != null) {
            server.stop();
        }
    }
}
```

Đoạn Java trên lược bỏ imports; sử dụng JUnit Jupiter `BeforeEachCallback`, `AfterEachCallback`, `ParameterResolver`, `ParameterContext`, `ExtensionContext`, `ParameterResolutionException` và WireMock 3.x. `Store` ở đây thuộc **method invocation context**, nên resource của mỗi lần chạy test độc lập với method khác. Với JUnit version mới có API quản lý resource tự đóng trong Store, có thể dùng cơ chế đó; code minh họa chủ động đóng trong `afterEach` để thể hiện rõ chủ sở hữu.

**Điều cần chú ý:** extension có thể resolve `WireMockServer` cho bất kỳ parameter đúng type trong phạm vi đã đăng ký. Nếu class còn một extension khác cùng trả lời `supportsParameter` cho type ấy, JUnit có thể báo xung đột resolver; hãy thu hẹp type/annotation hoặc tránh resolver chồng lấn.

### 10.2. Dùng extension với client HTTP thật

```java
@ExtendWith(InventoryStubExtension.class)
class InventoryHttpClientIT {

    @Test
    void givenInventory503_whenReserving_thenClientClassifiesRetryableError(
            WireMockServer inventory) {

        inventory.stubFor(post(urlEqualTo("/reservations"))
            .willReturn(aResponse().withStatus(503)));

        RestClient restClient = RestClient.builder()
            .baseUrl(inventory.baseUrl())
            .build();

        InventoryHttpClient client =
            new InventoryHttpClient(restClient);

        assertThatThrownBy(() ->
            client.reserve("order-1", "BOOK-1", 2)
        ).isInstanceOf(InventoryTemporarilyUnavailable.class);

        inventory.verify(
            1, postRequestedFor(urlEqualTo("/reservations"))
        );
    }
}
```

`InventoryHttpClient`, `reserve(...)`, exception được chuẩn hóa và payload ở đây là **API minh họa**. Nếu code thực có retry tự động, số lần gọi không nhất thiết là một; phải thay assertion theo hợp đồng retry của dự án. Không cấu hình client khác production nếu mục đích test là kiểm tra timeout/proxy/TLS; hãy dùng cùng HTTP client factory hoặc adapter thực.

Extension này rất thích hợp cho **client adapter test** vì client có thể tạo **sau khi** stub start, dựa trên `inventory.baseUrl()`.

### 10.3. Giới hạn: đừng dùng per-test stub cho Spring bean đã tạo từ trước

Với `@SpringBootTest`, Spring context và singleton HTTP client thường được khởi tạo **trước lúc test method chạy**. Nếu extension chỉ start WireMock trong `BeforeEachCallback`, một bean đã bind `inventory.base-url` ở lúc tạo context sẽ không tự đổi URL theo từng test.

Đối với full Spring integration test, hãy chọn một trong những hướng có vòng đời phù hợp:

- HTTP stub chạy **theo class/context**, sẵn sàng trước lúc bean Spring cần lấy base URL; inject dynamic endpoint vào Spring context bằng cơ chế hợp lệ.
- Dùng Spring test configuration / dependency injection cung cấp client được cấu hình theo test, nếu kiến trúc cho phép.
- Tách HTTP adapter test dùng per-method extension như trên khỏi full-flow test dùng stub có vòng đời dài hơn và reset đúng giữa các ca.

Không cố giải quyết sai lifecycle bằng cách để singleton HTTP client giữ một địa chỉ port cũ rồi tăng timeout.

## 11. JUnit extension có thể tạo fixture dữ liệu đến mức nào?

Một extension quản lý resource là hợp lý; một extension lén tạo dữ liệu nghiệp vụ cho mọi test thường làm nội dung Given trở nên khó thấy.

Ví dụ không nên có:

```java
@ExtendWith(AllDependenciesAndBusinessDataExtension.class)
class OrderIT {
    @Test
    void returns400WhenSkuMissing() {
        // Không biết extension đã tạo sẵn bao nhiêu đơn
        // hoặc phát những event Kafka nào.
    }
}
```

Một thiết kế tốt hơn:

```java
@ExtendWith(InventoryStubExtension.class)
class InventoryClientIT {
    @Test
    void rejectsMissingReservationId(WireMockServer inventory) {
        inventory.stubFor(post(urlEqualTo("/reservations"))
            .willReturn(okJson("""
                {"reservationId":null,"status":"RESERVED"}
                """)));

        // Act/Assert về response không hợp lệ ở ngay test.
    }
}
```

**Đóng gói cơ chế, giữ tình huống ở gần test:** extension start/stop HTTP stub; test quyết định response nào cần mô phỏng. Với PostgreSQL, factory tạo order object; test quyết định persist hay không, trong transaction nào.

## 12. Kết hợp Spring TestContext và Testcontainers đúng vòng đời

Một bài integration test qua HTTP/service/database có thể dùng `@SpringBootTest`, Testcontainers và `@DynamicPropertySource`:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CreateOrderHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dynamicDatabaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @LocalServerPort
    int port;

    @Autowired
    JdbcTemplate jdbc;

    String externalId;

    @BeforeEach
    void chooseUniqueBusinessKey() {
        externalId = "it-" + UUID.randomUUID();
    }

    @Test
    void givenValidRequest_whenPostingOrder_thenOrderIsCommitted() {
        RestClient http = RestClient.builder()
            .baseUrl("http://localhost:" + port)
            .build();

        ResponseEntity<String> response = http.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "externalOrderId", externalId,
                "sku", "BOOK-1",
                "quantity", 2
            ))
            .retrieve()
            .toEntity(String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);

        Integer count = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        );
        assertThat(count).isEqualTo(1);
    }
}
```

Đây là **khung minh họa** giả định `POST /orders` trả 202, bảng `orders` có cột `external_order_id`, ứng dụng đã chạy migration, và mọi dependency cần thiết đều được cấu hình phù hợp. Nếu ứng dụng tự động chạy outbox publisher/consumer, test cần cô lập hoặc điều khiển những bean đó, tránh race khi fixture bị cleanup.

Trong ví dụ này, `@BeforeEach` chỉ sinh **ID riêng**; HTTP request được xử lý trong server thread và transaction của service. Kết quả phải được kiểm tra **sau commit**. Không dựa vào `@Transactional` trên test method để rollback các row mà server thread đã commit.

### 12.1. SpringExtension không thay thế fixture nghiệp vụ

`@SpringBootTest` sử dụng Spring TestContext tích hợp với JUnit Jupiter qua `SpringExtension`. Spring lo context loading, dependency injection, các test execution listeners và transaction test khi có cấu hình phù hợp; JUnit lo method lifecycle và extension callbacks.

Những cơ chế này **có thể tương tác** nhưng không đồng nghĩa:

- `@Autowired` cấp bean của Spring vào test; `ParameterResolver` cấp tham số của extension theo contract JUnit.
- `@DynamicPropertySource` đăng ký endpoint động cho Spring khi context được dựng; `@BeforeEach` chỉ chạy khi sắp thực thi test.
- `@Transactional` trong test Spring có thể bọc một số thao tác fixture/test trong test-managed transaction; service gọi từ HTTP server/consumer thường chạy ở transaction khác.
- Spring context có thể được **cache giữa test class**. Nếu container của class A đã dừng nhưng cached datasource vẫn trỏ vào port A, class B có thể thất bại dù container B đã start.

Chọn container có vòng đời ít nhất bằng context đang dùng hoặc làm cho context của các lớp phụ thuộc container riêng được tách biệt. Không tạo shared static resource rồi giả định mọi test song song có thể thay đổi nó an toàn.

### 12.2. @Sql và các cơ chế Spring-native

Khi fixture là dữ liệu SQL tĩnh, `@Sql` có thể dễ đọc hơn tự viết một JUnit extension:

```java
@DataJpaTest
@Sql("/fixtures/reference-products.sql")
class ProductRepositoryIT {

    @Test
    void findsReferenceProduct() {
        // Dữ liệu tham chiếu được nạp theo Spring test configuration.
    }
}
```

Script ở đây là **ví dụ về đường dẫn** cần có trong dự án. Không giả định nó được tạo sẵn. `@Sql` có ngữ nghĩa transaction theo cấu hình Spring TestContext; script thực thi trong test transaction có thể rollback, còn `@SqlConfig(transactionMode = ISOLATED)` dùng transaction riêng và có thể commit dữ liệu, yêu cầu cleanup thích hợp. Đừng chọn ISOLATED chỉ để “làm cho dữ liệu nhìn thấy được” mà không hiểu vòng đời commit.

Nếu cần builder dữ liệu nghiệp vụ phức tạp hoặc trạng thái thay đổi theo parameter, factory Java thường dễ kiểm soát hơn một script SQL dài.

## 13. Transaction, asynchronous work và cleanup là ba câu chuyện khác nhau

Với repository slice, `@DataJpaTest` thường rollback dữ liệu sau từng test. Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP request chạy ở thread khác. Với Kafka listener, consumer cũng có vòng đời xử lý/transaction riêng.

```mermaid
sequenceDiagram
    participant J as JUnit test
    participant H as HTTP Server thread
    participant D as PostgreSQL
    participant K as Kafka Consumer
    J->>J: @BeforeEach sinh externalId
    J->>H: POST /orders
    H->>D: BEGIN / INSERT order + outbox / COMMIT
    H-->>J: HTTP 202
    K->>D: Update trạng thái / COMMIT
    J->>D: Đọc kết quả đã commit
    J->>J: @AfterEach cleanup theo scope
```

**Hệ quả:** `@AfterEach` dọn dữ liệu không được chạy trước khi consumer/publisher hoàn tất phần việc mà test cần kiểm tra. Nếu xóa order trước khi retry worker hoạt động, worker có thể tạo dữ liệu mới hoặc báo lỗi ngoại lai sau khi test kết thúc.

Đối với HTTP/Kafka integration:

1. Dùng `externalId`, `orderId`, `eventId` riêng cho test.
2. Kích hoạt đúng workflow, chờ điều kiện nghiệp vụ có giới hạn (`Awaitility`).
3. Truy vấn kết quả từ transaction/kết nối độc lập sau commit.
4. Nếu suite chia sẻ database/broker, cleanup **chỉ dữ liệu test sở hữu** hoặc dùng schema/database riêng.
5. Chờ background task quiescent hoặc cô lập scheduler trước khi teardown.

Không dùng `Thread.sleep(5000)` để “đảm bảo” consumer đã chạy. Sử dụng polling:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

`loadCommittedOrderStatus` là helper minh họa, phải truy vấn đúng nguồn đã commit. Ngưỡng timeout phụ thuộc tốc độ và policy thực của CI; không dùng thời gian chờ để che lỗi kết nối hoặc lỗi fixture.

## 14. Fixture cho Kafka, HTTP stub và stateful dependency

Khi test messaging hoặc dependency HTTP, fixture có thể nằm ngoài database:

| Thành phần | Fixture đầu vào | Trạng thái dễ rò | Cách cô lập |
| --- | --- | --- | --- |
| PostgreSQL | Order/outbox/reference data | Rows, FK, migration, lock | Rollback đúng transaction, key riêng, schema/container riêng |
| Kafka | Topic, event `order.created`, consumer group | Message cũ, offset, retry/DLQ | Group/topic/event ID phù hợp, chờ subscription |
| WireMock | Stub `POST /reservations` 200/503 | Mappings, scenarios, request journal | Per-test server hoặc reset có kiểm soát |
| Redis/cache | Lock, cache key, TTL | Key/lock từ ca trước | Key prefix riêng, reset theo scope |
| Scheduler | Retry job, next retry time | Job chờ thực thi sau test | Fake clock/scheduler kiểm soát hoặc job scope riêng |
| Spring singleton | Circuit breaker, map cache, HTTP client | State/cache hoặc base URL cũ | Context/resource lifecycle phù hợp |

### 14.1. Một test Kafka cần readiness và ID độc lập

Fixture tốt có thể tạo:

```java
String suiteId = UUID.randomUUID().toString().replace("-", "");
String groupId = "order-it-" + suiteId;
String eventId = UUID.randomUUID().toString();
```

Nhưng chỉ sinh một `groupId` chưa đủ: app consumer phải **thật sự dùng giá trị đó**, topic và partition/offset phải được cấu hình, consumer assignment cần sẵn sàng trước khi publish. Nếu nhiều test dùng chung Kafka broker, consumer cũ có thể đọc message của test khác; cân nhắc broker/topic riêng khi cần xác minh side effect.

Đặt việc tạo topic/khởi động broker vào class- hoặc suite-level infrastructure. Đặt `eventId`, payload và kỳ vọng xử lý trong per-test fixture. Không gửi sẵn mọi event từ `@BeforeAll` rồi để test sau phụ thuộc thứ tự xử lý.

### 14.2. HTTP stub stateful

Một test WireMock trả `503` hai lần rồi `200` sẽ thay đổi scenario state. Nếu stub server được chia sẻ, test sau có thể bắt đầu ở trạng thái `recovered` và xanh dù không thử retry.

Giải pháp: dùng server riêng theo test như extension ở mục 10, hoặc reset mappings, scenarios và request journal có kiểm soát trong `@BeforeEach`. Nếu test chạy song song trên **một** server, `resetAll()` của test A có thể xóa stub của test B; lúc đó cần server riêng, port riêng hoặc hạn chế parallelism.

### 14.3. Không giả định transaction rollback dọn mọi thứ

Ngay cả khi database rollback, event đã publish lên Kafka hoặc HTTP call đã gửi ra dependency bên ngoài **không tự rollback**. Các side effect này cần idempotency key, cô lập hạ tầng, khả năng đối soát và một fixture/cleanup policy phù hợp. Test đặt tên `givenDuplicateEvent_thenSingleReservationEffect` phải kiểm chứng hiệu ứng nghiệp vụ, không chỉ số request HTTP.

## 15. Thứ tự của nhiều extension và lỗi phối hợp lifecycle

Khi đăng ký nhiều extension, đừng giả định mọi callback chạy theo thứ tự ta mong muốn mà không kiểm tra quy tắc JUnit. Với nhóm extension “bao quanh” một thao tác, callback trước và sau có thể có **wrapping order**: phần trước chạy theo một thứ tự, phần sau chạy thứ tự ngược để đóng resource theo kiểu stack.

Các rủi ro:

- Extension A cần resource do B tạo nhưng A chạy trước B.
- Một `ParameterResolver` và Spring resolver cùng nhận một tham số.
- Một extension tạo server `per-test` nhưng Spring bean đã cache URL cũ.
- Một `@AfterEach` tự stop container do `@Container` cũng quản lý.
- Một extension tạo fixture global trong `BeforeAll` nhưng test parallel làm thay đổi dữ liệu đó.

Nếu có dependency giữa các extension, hãy **mô tả rõ và đăng ký theo cơ chế có thứ tự được JUnit hỗ trợ** hoặc gộp vào một extension có trách nhiệm hạ tầng thống nhất. Không dựa vào thứ tự phản chiếu của trường/class một cách vô thức; khi JUnit hoặc Spring upgrade, thứ tự tiềm ẩn có thể thay đổi.

### 15.1. Failure ở setup và cleanup

Khi fixture setup thất bại, một test phải **fail rõ nguyên nhân setup**, không giả vờ bài kiểm thử nghiệp vụ thất bại. Extension nên:

- Ghi lỗi khởi động resource với tên và port/context hữu ích.
- Đóng resource đã start một phần nếu setup không hoàn tất.
- Giữ state trong `ExtensionContext.Store` có scope rõ; tránh static map không được dọn.
- Không nuốt exception cleanup nếu nó báo resource leak quan trọng.

`TestWatcher` có thể dùng để thêm thông tin chẩn đoán nhưng không phải chỗ duy nhất dọn resource. Cleanup phải gắn với vòng đời `AfterEachCallback`, `AfterAllCallback`, `CloseableResource` hoặc API quản lý resource phù hợp phiên bản JUnit.

## 16. Đặt tên fixture và callback giúp test đọc như đặc tả

Một bộ test dễ đọc hơn nếu tên fixture thể hiện dữ liệu và hành vi:

| Tránh | Nên dùng |
| --- | --- |
| `setUpEverything()` | `givenPendingOrder()`, `startInventoryStub()` |
| `createData()` | `pendingOrderWithExternalId(...)` |
| `mockResponse()` | `inventoryReturns503Then200()` |
| `cleanupDatabase()` (xóa không điều kiện) | `deleteOrdersOwnedByTest(...)` |
| `getStatus()` | `loadCommittedOrderStatus(...)` |
| `testRetry()` | `givenInventory503_whenConsuming_thenSchedulesRetry()` |

Không bắt buộc mọi `@BeforeEach` tên `setUp` hoặc mọi `@AfterEach` tên `tearDown`. Phương thức lifecycle có thể có tên mô tả việc thực hiện, giúp người đọc thấy **ai tạo** fixture và **ai dọn** resource. Nếu dữ liệu chỉ phục vụ một test, hãy giữ gần test, ngay cả khi có trùng vài dòng.

Một builder/factory test data nên hạn chế random vô tội vạ. UUID dùng để cô lập ID là hợp lý; nhưng trạng thái, quantity, thời gian và thứ tự retry cần xác định để tái hiện lỗi. Nếu kiểm tra expiry, inject `Clock` để điều khiển business time; không để mỗi lần test chạy một ngày khác sinh ra kết quả khác.

## 17. Tổ chức build và CI để lifecycle hoạt động đúng

Các cấu hình trong code chỉ có giá trị nếu build chạy đúng test engine và tạo đúng môi trường.

**Điều kiện nền:**

- JUnit Jupiter API và runtime/engine được khai báo; trên Gradle, task `Test` chạy JUnit Platform (ví dụ `useJUnitPlatform()`).
- Testcontainers Java/JUnit Jupiter module và các module PostgreSQL/Kafka tương thích với phiên bản đang dùng.
- Spring Boot test dependencies phù hợp với phiên bản Spring TestContext, JUnit và driver database.
- Docker-compatible runtime được runner cung cấp, đủ quyền truy cập, image cache/pull và tài nguyên.
- Test report và container logs được giữ khi job thất bại.

Một ví dụ gắn nhãn suite:

```java
@Tag("integration")
@Testcontainers
@SpringBootTest
class OrderReservationFlowIT {
    // ...
}
```

`@Tag("integration")` chỉ có tác dụng lọc nếu build/CI thực sự cấu hình tag filter. Hậu tố `*IT` là một quy ước: Maven Failsafe có thể được cấu hình chạy loại test này ở pha `integration-test`/`verify`, còn Gradle cần task/source set integration test nếu muốn tách riêng. Đừng ghi nhận rằng `./gradlew integrationTest` luôn tồn tại; nó chỉ chạy khi project đã định nghĩa task tương ứng.

### 17.1. Không đặt chi phí khởi động lớn trong @BeforeEach một cách vô thức

Khởi động lại Kafka và PostgreSQL cho mỗi method sẽ kéo dài suite. Nếu test có thể cô lập dữ liệu theo method và dùng chung dependency, tạo container theo class hoặc suite; dùng `@BeforeEach` chỉ để seed dữ liệu nhỏ, reset stub state và chọn business key riêng.

Tuy nhiên, test migration cần chứng minh đường đi từ database sạch có thể yêu cầu container/schema độc lập. Không tối ưu nó bằng cách sử dụng schema đã được migration từ lần chạy trước.

### 17.2. Bài test xanh khi chạy đơn lẻ chưa đủ

Sau khi thay fixture lifecycle, chạy các dạng kiểm tra phù hợp:

1. Test riêng: xác minh thiết lập/cleanup cơ bản.
2. Các test trong class: tìm trạng thái rò giữa method.
3. Các class trong suite: phát hiện Spring context cache hoặc shared container bị dừng.
4. Đổi thứ tự/chạy lặp khi có dấu hiệu phụ thuộc thứ tự.
5. Chạy trên CI runner sạch: xác minh không dựa vào dữ liệu/container còn lại trên laptop.

Không cần thêm test đơn vị chỉ để xác minh callback đơn giản gọi đúng helper; hãy dùng integration test thực thể hiện kết quả và kiểm tra lifecycle ở các điểm dễ gây lỗi.

## 18. Bảng quyết định: callback, factory, extension hay framework?

| Nhu cầu thực tế | Cách nên cân nhắc | Tại sao? |
| --- | --- | --- |
| Một test cần một order khác thường | Arrange trực tiếp trong method | Given sát assertion, không có side effect ẩn |
| Nhiều test dùng cấu trúc Order giống nhau | Fixture factory/builder | Tái sử dụng tạo object, mỗi test tự chọn persist |
| Mọi test trong một class cần order ban đầu | `@BeforeEach` | Điều kiện chung, scope per-method |
| Cần dọn file/socket mỗi method | `@AfterEach`, `@TempDir` hoặc extension chuyên dụng | Cleanup theo vòng đời sở hữu |
| Một resource nặng được dùng cho một class | Static `@Container` hoặc `@BeforeAll`/ `@AfterAll` | Tránh khởi động lặp, có chủ sở hữu rõ |
| Nhiều class cần cùng cơ chế stub HTTP | JUnit extension với Store/ParameterResolver | Mã lifecycle dùng lại, có isolation per-test |
| Spring bean cần endpoint động trước context init | `@DynamicPropertySource`, `@ServiceConnection` khi hỗ trợ | Cấp endpoint đúng thời điểm tạo bean |
| Dữ liệu SQL tham chiếu tĩnh trong Spring test | `@Sql` hoặc migration seed rõ ràng | Dễ audit SQL và ranh giới transaction |
| App gọi HTTP/Kafka thực và commit ngoài test transaction | Fixture per-test + cleanup/namespace độc lập | Rollback JUnit không dọn được side effect |
| Bộ test chạy song song có trạng thái global | Container/schema/stub riêng hoặc serialize nhóm liên quan | Ngăn test xóa/reset tài nguyên lẫn nhau |

**Không có một “framework fixture” chung tốt cho mọi test.** Tách phần hạ tầng lặp lại vào extension hoặc support code, còn dữ liệu nghiệp vụ và kỳ vọng nên thể hiện ở test.

## 19. Bài thực hành theo ba bước

### Bước A — Lifecycle callback cho repository

Tạo `OrderRepositoryIT` dùng PostgreSQL Testcontainers; sử dụng `@BeforeEach` để tạo một đơn `PENDING` với ID riêng. Viết hai test: truy vấn lại order và kiểm tra unique constraint trên `externalOrderId`. Chứng minh `@DataJpaTest` rollback dữ liệu fixture, nhưng **không gọi đó là bằng chứng commit**.

### Bước B — Extension cho HTTP stub

Tạo `InventoryStubExtension` triển khai `BeforeEachCallback`, `AfterEachCallback` và `ParameterResolver`. Viết ba ca dùng HTTP client thật:

| Tình huống | Stub | Kỳ vọng |
| --- | --- | --- |
| Thành công | 200 + reservation hợp lệ | Response được parse đúng |
| Lỗi tạm thời | 503 | Client phân loại lỗi retryable theo contract |
| Dữ liệu sai | 200 + `reservationId=null` | Không xác nhận thành công sai |

Chạy các ca đổi thứ tự và song song ở mức phù hợp; chứng minh mỗi method có stub, port và request journal riêng. Nếu muốn dùng `@SpringBootTest`, giải thích vì sao extension per-method không tự đổi được base URL của một Spring singleton đã khởi tạo trước.

### Bước C — Full-flow có transaction và consumer

Chạy một test Order API → PostgreSQL/outbox → Kafka → Inventory stub → PostgreSQL. Fixture tạo `externalOrderId` và `eventId` riêng. Dùng Awaitility chờ trạng thái `CONFIRMED`, kiểm tra outbox và idempotency key. Nếu test dùng cùng broker/database với những test khác, ghi rõ cơ chế namespace/topic/group hoặc cleanup sau khi worker đã hoàn tất.

### Câu hỏi tự kiểm tra

1. `@BeforeEach` khác `BeforeEachCallback` của extension ở thời điểm chạy và trách nhiệm ra sao?
2. Vì sao `@BeforeAll` tạo sẵn một đơn `PENDING` có thể khiến các test chạy song song ảnh hưởng lẫn nhau?
3. Vì sao `@DataJpaTest` có thể rollback order do `@BeforeEach` tạo nhưng không rollback order do HTTP server thread tạo?
4. Khi nào nên đưa fixture vào test method thay vì extension?
5. Tại sao extension start HTTP stub trong `BeforeEachCallback` có thể không phù hợp với một Spring HTTP client singleton?
6. `ExtensionContext.Store` giúp gì so với một `static Map` để lưu resource?
7. Khi JUnit và Spring cùng cung cấp `ParameterResolver`, điều gì có thể xảy ra?
8. Dùng `@AfterEach` gọi `TRUNCATE` toàn bảng trong suite chạy song song có thể gây lỗi gì?
9. Nếu Kafka listener tiếp tục retry sau khi test teardown, fixture hoặc dữ liệu nào có thể bị thay đổi bất ngờ?
10. Vì sao tách fixture infrastructure khỏi fixture nghiệp vụ giúp chẩn đoán flaky trên CI?

## 20. Checklist trước khi merge bộ fixture

- [ ] Phân biệt được infrastructure, dữ liệu Given, runtime state và assertion.
- [ ] `@BeforeEach` chỉ tạo fixture cần cho các test trong scope, không tự động gửi event không liên quan.
- [ ] `@BeforeAll` chỉ chuẩn bị tài nguyên/dữ liệu chia sẻ an toàn.
- [ ] `@AfterEach` / `@AfterAll` dọn đúng resource do test/class sở hữu, không phá test khác.
- [ ] Extension có trách nhiệm duy nhất; sử dụng `ExtensionContext.Store` hoặc cơ chế quản lý resource có scope rõ.
- [ ] Không có xung đột `ParameterResolver` hoặc thứ tự callback tiềm ẩn.
- [ ] Spring context không giữ endpoint của một container/stub đã stop.
- [ ] Mọi HTTP, Kafka, database dependency được dùng thật khi test tuyên bố kiểm chứng chúng.
- [ ] Fixture có ID riêng, không dựa vào dữ liệu của test khác.
- [ ] Hiểu rõ `@Transactional`, rollback và commit giữa test thread và HTTP/Kafka worker thread.
- [ ] Có cách cô lập topic/group, stub scenario, cache và scheduled jobs khi cần.
- [ ] Test bất đồng bộ chờ kết quả có giới hạn; không phụ thuộc `Thread.sleep` cố định.
- [ ] Build chạy JUnit Jupiter/Testcontainers đúng cấu hình và lưu report/log khi lỗi.
- [ ] Bộ test xanh khi chạy riêng, chạy cùng suite và trên runner sạch.
- [ ] Mã fixture giữ điều kiện Given dễ đọc, không giấu nghiệp vụ trong abstraction quá lớn.

## 21. Tổng kết

`@BeforeEach`, `@AfterEach`, `@BeforeAll` và `@AfterAll` phù hợp để biểu diễn fixture của **một test class** và những resource có phạm vi rõ. **JUnit extension** hữu ích khi cần tái sử dụng cơ chế khởi tạo/đóng tài nguyên, inject tham số hoặc áp dụng cùng quy tắc cho nhiều class. Hai cách cần phối hợp đúng với Spring TestContext và Testcontainers: infrastructure có vòng đời hợp lý; dữ liệu nghiệp vụ vẫn độc lập theo test; transaction và các side effect ngoài database phải được kiểm chứng, dọn dẹp riêng. Chọn fixture theo **quyền sở hữu, vòng đời và khả năng quan sát** sẽ giúp các bài kiểm thử tích hợp chạy nhanh hơn, dễ đọc hơn và ổn định hơn trên CI.
