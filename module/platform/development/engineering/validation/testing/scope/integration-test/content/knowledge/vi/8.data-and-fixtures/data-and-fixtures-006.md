# Đặt lại trạng thái bằng cleanup, transaction hoặc tài nguyên mới

## 1. Vì sao integration test cần chiến lược đặt lại trạng thái?

Một integration test có thể đi qua HTTP API, service, PostgreSQL, Kafka, HTTP client và tiến trình xử lý nền. Mỗi thành phần có thể để lại trạng thái: bản ghi đơn hàng, tồn kho đã thay đổi, outbox chưa phát, offset của consumer group, request journal của HTTP stub hoặc job đang chờ retry.

Nếu test thứ nhất tạo đơn hàng và test thứ hai giả định bảng `orders` trống, test thứ hai có thể thất bại dù logic nghiệp vụ đúng. Nếu một bài test chạy riêng thành công nhưng fail khi chạy cả suite, nguyên nhân thường là **trạng thái test trước đó chưa được cô lập hoặc đặt lại đúng phạm vi**.

Trong chương **Dữ liệu và fixture** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, bài này tập trung thiết kế kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài; sử dụng JUnit, Spring TestContext, Testcontainers, fixture và transaction để tạo bộ kiểm thử ổn định trong CI.

Có ba chiến lược chính:

1. **Cleanup:** giữ môi trường, xóa hoặc hoàn nguyên đúng dữ liệu mà test sở hữu.
2. **Transaction rollback:** chạy thao tác trong transaction do test kiểm soát, sau đó rollback thay đổi.
3. **Tài nguyên mới:** cung cấp database, schema, container, topic, stub hoặc namespace riêng cho test, class hay CI job; kết thúc thì bỏ toàn bộ tài nguyên đó.

Không có một lựa chọn tốt nhất cho mọi tình huống. Điều quan trọng là hiểu **transaction nào sở hữu thay đổi**, **tác dụng phụ nào nằm ngoài transaction**, và **tài nguyên nào được chia sẻ**.

### Kết quả học tập

Sau bài, bạn có thể:

- Chọn cách đặt lại trạng thái dựa trên ranh giới nghiệp vụ và vòng đời test.
- Phân biệt rollback của repository test với cleanup cho HTTP integration test chạy qua server thật.
- Viết fixture có định danh và cleanup an toàn, kể cả khi assertion thất bại.
- Dùng PostgreSQL Testcontainers và Spring TestContext mà không làm context giữ kết nối tới container đã dừng.
- Cô lập Kafka topic/consumer group, HTTP stub journal và background worker.
- Xây quy ước chạy test độc lập, tuần tự và song song trong CI.

## 2. Bản đồ trạng thái cần đặt lại

Trước khi chọn kỹ thuật, xác định các thành phần có **trạng thái thay đổi được**.

| Thành phần | Trạng thái sau test | Cách quan sát | Cách đặt lại phù hợp |
| --- | --- | --- | --- |
| PostgreSQL | `orders`, `order_items`, `outbox_events`, stock thay đổi | SQL qua `JdbcTemplate` hoặc repository | Rollback, cleanup theo khóa, schema/container mới |
| Database sequence | Giá trị auto-increment đã tiến lên | Sinh ID mới | Không giả định ID bắt đầu từ 1; dùng tài nguyên mới nếu cần reset thực sự |
| Kafka broker | Records còn trong log, topic test | Kafka consumer theo topic/offset | Topic/container mới, correlation ID, retention theo môi trường |
| Kafka consumer group | Committed offsets, assignment | Consumer group state | Group ID riêng hoặc môi trường mới |
| HTTP stub | Recorded requests, scenario state, stub mappings | WireMock request journal/verification | Reset có kiểm soát hoặc stub instance mới |
| Spring context | Singleton state, cache, scheduler, client pools | Bean state/context lifecycle | Reset bean state hoặc tạo context mới có mục đích |
| External API | Email đã gửi, payment sandbox đã ghi | API/provider test sandbox | Stub; nếu buộc gọi sandbox, cần định danh và cleanup của provider |
| File/cache/job | File tạm, cache entry, job pending | Filesystem, queue, job store | Temp directory, xóa theo key, môi trường mới |

**Rollback PostgreSQL không đảo ngược message đã publish lên Kafka**, HTTP request đã đến hệ thống ngoài hoặc file đã ghi. Chúng nằm ở các ranh giới khác nhau. Không nên gọi mọi cách đặt lại trạng thái là “rollback” nếu thực tế đang xóa row sau commit hoặc hủy container.

### Sơ đồ trách nhiệm

~~~mermaid
flowchart TD
    A["Bắt đầu integration test"] --> B["Tạo fixture, cấu hình dependency"]
    B --> C["Chạy API / service / consumer"]
    C --> D["Assert output và tác dụng phụ"]
    D --> E{"Trạng thái thuộc transaction test?"}
    E -->|"Có"| F["Rollback transaction test"]
    E -->|"Không, có định danh sở hữu"| G["Cleanup theo ID / correlation"]
    E -->|"Không thể reset an toàn"| H["Hủy schema/container/topic/stub riêng"]
    F --> I["Test tiếp theo có trạng thái độc lập"]
    G --> I
    H --> I
~~~

Sơ đồ là khung ra quyết định, không bắt buộc chỉ chọn một cách: có thể rollback cho repository test, cleanup HTTP stub journal và hủy Kafka container khi lớp test kết thúc.

## 3. So sánh ba chiến lược

| Tiêu chí | Cleanup | Transaction rollback | Tài nguyên mới |
| --- | --- | --- | --- |
| Nguyên lý | Xóa hoặc hoàn nguyên có chủ đích sau test | Không commit thay đổi của transaction do test sở hữu | Tách môi trường, rồi thu hồi cả môi trường |
| Chi phí chạy | Thường thấp, dùng chung dependency | Thường thấp, nhanh khi cùng transaction | Cao hơn vì khởi động/cấp phát resource |
| Điều kiện bắt buộc | Biết chính xác row/key và tác vụ nền liên quan | Mọi thay đổi muốn hoàn tác nằm trong cùng transaction | Có quyền tạo/thu hồi và cấu hình endpoint riêng |
| HTTP qua server khác thread | Phù hợp nếu cleanup sau khi request và worker hoàn tất | **Không rollback được transaction của server** | Phù hợp, nhất là các luồng có side effect rộng |
| Kafka / HTTP ngoài | Cần cleanup riêng theo topic/journal hoặc correlation | Không thể rollback trực tiếp | Topic/container/stub mới giúp cô lập rõ |
| Chạy song song | An toàn khi dọn đúng phần sở hữu | An toàn nếu transaction và tài nguyên không tranh dữ liệu | Dễ cô lập nhất nhưng tốn tài nguyên |
| Rủi ro | Xóa nhầm dữ liệu, thứ tự FK, background race | Test “xanh giả” vì chưa commit hoặc không thấy after-commit | Lifecycle/context cache sai, startup chậm, quá tải CI |
| Khi ưu tiên | Test API với fixture nhận diện được | Test repository/service cùng transaction | Test tích hợp nhiều thành phần, trạng thái khó reset |

**Quy tắc lựa chọn nhanh:** nếu test phải xác minh commit, rollback thật, constraint sau commit hoặc hành vi `afterCommit`, đừng dựa vào rollback của chính test method để chứng minh các đặc tính đó. Hãy cho SUT chạy transaction thật rồi quan sát trạng thái; dùng cleanup hoặc tài nguyên mới để đặt lại môi trường.

## 4. Bước đầu tiên: phân loại dữ liệu và quyền sở hữu

Trong nghiệp vụ đặt hàng minh họa:

- **Reference data:** mã trạng thái, cấu hình danh mục hoặc quy tắc giá chung được migration/seed chuẩn bị. Test tạo đơn thường **không sở hữu** dữ liệu này.
- **Test fixture:** customer tổng hợp, SKU riêng, giá và tồn kho ban đầu, request key. Test chủ động tạo chúng để kích hoạt hành vi.
- **Actual output:** `orders`, `order_items`, stock sau khi đặt, `outbox_events`, Kafka event, HTTP request đến Email API. Những thứ này do SUT tạo sau `Act`.

Đối với cleanup, cả fixture và output liên quan của test có thể cần được xóa; reference data dùng chung phải được giữ nguyên.

| Loại | Ví dụ | Owner | Cleanup sau test? |
| --- | --- | --- | --- |
| Reference | `tax_profiles['ZONE-A']` do migration tạo | Môi trường hoặc migration | Không xóa trong từng method |
| Fixture | `products.sku = 'SKU-it-...'` | Test method | Có, nếu dùng DB chung |
| Fixture | `Idempotency-Key = 'req-it-...'` | Test method | Không phải resource riêng; dùng để định danh output |
| Output | `orders` và `outbox_events` theo request key | SUT tạo, test sở hữu phạm vi quan sát | Có, sau khi assertion hoàn tất |
| Output | `OrderCreated` mang `eventId` | SUT tạo trong Kafka | Dùng topic/group riêng hoặc bỏ broker test |
| Output | Stub nhận `POST /emails` | SUT gọi, test kiểm tra qua journal | Reset journal hoặc bỏ stub instance |

Khi test chạy song song, `DELETE FROM orders` không có điều kiện có thể xóa dữ liệu của một test khác. Tốt hơn dùng `requestKey` hoặc resource riêng để phân định quyền sở hữu.

## 5. Chiến lược A: cleanup có chủ đích

### 5.1. Cleanup theo khóa sở hữu thay vì xóa toàn bảng

Giả sử mỗi test sinh `requestKey` và SKU riêng:

~~~java
String requestKey = "it-order-" + UUID.randomUUID();
String sku = "SKU-" + UUID.randomUUID();
~~~

Sau khi gửi `POST /orders` và kiểm tra kết quả, xóa theo thứ tự khóa ngoại:

~~~sql
DELETE FROM outbox_events
WHERE order_id IN (
    SELECT id FROM orders WHERE request_key = :requestKey
);

DELETE FROM order_items
WHERE order_id IN (
    SELECT id FROM orders WHERE request_key = :requestKey
);

DELETE FROM orders WHERE request_key = :requestKey;
DELETE FROM products WHERE sku = :sku;
~~~

SQL trên là sơ đồ thao tác theo bảng giả định; `:requestKey` và `:sku` thể hiện **named parameters**, cần dùng `NamedParameterJdbcTemplate` hoặc thay bằng placeholder `?` của `JdbcTemplate`. Với schema thật, phải xử lý các bảng con khác, foreign key và audit đã được thiết kế. Không xóa các row tham chiếu dùng chung.

### 5.2. Đặt cleanup trong lifecycle của JUnit

Một integration test chạy trên JUnit 5 có thể tạo fixture bằng `@BeforeEach` và cleanup bằng `@AfterEach`. Trong các trường hợp JUnit quản lý được vòng đời, callback cleanup vẫn được gọi sau khi assertion fail hoặc test bị abort theo cơ chế JUnit.

Tuy nhiên, `@AfterEach` **không bảo đảm chạy** nếu tiến trình JVM bị kill cưỡng bức, máy CI mất nguồn hay runner bị hủy đột ngột. Với resource sống ngoài tiến trình, cần cơ chế thu hồi riêng theo job ID hoặc TTL.

### 5.3. Mẫu test HTTP + PostgreSQL với cleanup

Giả sử Spring Boot ứng dụng có `POST /orders`, các bảng `products(sku, unit_price, stock)`, `orders(id, request_key, total_amount)` và `outbox_events(id, order_id, event_type)`. API nhận `customerId`, `items` và header `Idempotency-Key`, trả `201` sau transaction ghi order và outbox. Đây là **hợp đồng giả định để minh họa kỹ thuật**; cần chỉnh theo schema/API thực tế.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderCleanupIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    private String sku;
    private String requestKey;

    @BeforeEach
    void arrangeFixture() {
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "req-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 7
        );
    }

    @Test
    void createOrder_createsCommittedOutput() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ? AND e.event_type = 'OrderCreated'
            """,
            Long.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(orders).isEqualTo(1L);
        assertThat(events).isEqualTo(1L);
        assertThat(stock).isEqualTo(5);
    }

    @AfterEach
    void cleanupOwnedData() {
        if (requestKey != null) {
            jdbc.update(
                """
                DELETE FROM outbox_events
                WHERE order_id IN (
                    SELECT id FROM orders WHERE request_key = ?
                )
                """, requestKey
            );
            jdbc.update(
                """
                DELETE FROM order_items
                WHERE order_id IN (
                    SELECT id FROM orders WHERE request_key = ?
                )
                """, requestKey
            );
            jdbc.update("DELETE FROM orders WHERE request_key = ?", requestKey);
        }
        if (sku != null) {
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
    }
}
~~~

**Cách đọc ví dụ:** mỗi test tạo một SKU/request key riêng, gọi API thật qua HTTP rồi đọc database sau commit. `@AfterEach` xóa dữ liệu liên quan đến key của test dù assertion thất bại trong vòng đời JUnit bình thường. Dữ liệu tham chiếu chung không bị xóa.

**Giới hạn của ví dụ:**

- `app.outbox.publisher.enabled=false` là **property giả định của ứng dụng**, không phải cấu hình chuẩn của Spring Boot. Nó tắt tác vụ nền trong phạm vi test ghi order/outbox để tránh publisher tranh dữ liệu lúc cleanup. Nếu dự án không hỗ trợ, phải kiểm soát publisher hoặc tách môi trường theo cách khác.
- `@DirtiesContext(AFTER_CLASS)` giúp tránh Spring TestContext cache giữ datasource gắn với container class-scoped đã dừng trong những suite có cấu hình tương đương. Đây không phải giải pháp chung cho mọi trạng thái nhiễm chéo.
- Tên bảng, quan hệ và giao thức chỉ phục vụ minh họa. Ví dụ không thể chạy độc lập nếu chưa có ứng dụng, migration, dependency và API tương ứng.
- Cleanup có thể thất bại do DB mất kết nối hoặc foreign key khác; phải báo lỗi, không được nuốt exception.
- Nếu test chạy đồng thời dùng chung database, việc xóa theo key chỉ an toàn khi mọi row liên quan đều gắn định danh sở hữu rõ và background worker không còn đọc chúng.

### 5.4. Những thời điểm cleanup dễ gây race

Nếu API trả HTTP `201` rồi background publisher tiếp tục đọc `outbox_events`, một `@AfterEach` xóa row ngay có thể chặn publisher hoặc khiến Kafka test thất bại ngẫu nhiên.

Thứ tự hợp lý:

1. Dừng kích hoạt thêm công việc của test, nếu có.
2. Đợi các tác vụ cần kiểm tra hoàn tất bằng điều kiện với timeout.
3. Assert output và side effect.
4. Đóng consumer/stub client do test sở hữu hoặc quiesce worker.
5. Cleanup DB, HTTP journal và những trạng thái còn lại.
6. Dừng container theo vòng đời đã thiết kế.

Tránh dùng `Thread.sleep(2000)` để đoán worker đã xử lý xong: trên CI nhanh/chậm khác nhau, thời gian cố định là nguồn flaky.

## 6. Chiến lược B: transaction rollback

### 6.1. Rollback phù hợp khi mọi thay đổi cần hoàn tác cùng transaction test

Spring TestContext có thể mở transaction trước phương thức test và rollback sau khi method kết thúc, ví dụ test repository với `@DataJpaTest` hoặc test tích hợp được gắn `@Transactional` đúng cách.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.ActiveProfiles;

@DataJpaTest
@ActiveProfiles("test")
class ProductRepositoryIT {

    @Autowired ProductRepository products;

    @Test
    void canPersistAndQueryProductWithinTestTransaction() {
        var product = new Product("SKU-IT-1", "Bút", 12);

        products.saveAndFlush(product);

        var found = products.findBySku("SKU-IT-1");
        assertThat(found).isPresent();
        assertThat(found.get().getStock()).isEqualTo(12);

        // @DataJpaTest mặc định dùng transaction test và rollback sau method.
    }
}
~~~

Đoạn mã giả định có entity `Product` và repository `ProductRepository`. `@DataJpaTest` thường cấu hình database thay thế bằng embedded database nếu có; nếu mục tiêu là kiểm chứng PostgreSQL dialect, cần cấu hình dùng **PostgreSQL Testcontainers thật** thay cho embedded DB theo phiên bản Spring Boot đang sử dụng. Đừng khẳng định đã test PostgreSQL chỉ vì có annotation này.

Test này phù hợp kiểm tra entity mapping, SQL/repository và truy vấn trong transaction. Nó chưa chứng minh commit bền vững, event after-commit hoặc đường HTTP qua server.

### 6.2. Tại sao @Transactional không dọn được mọi request HTTP?

Giả sử bạn dùng:

~~~java
@Transactional
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiIT {
    @Test
    void createsOrder() {
        // Gọi POST /orders qua HTTP.
    }
}
~~~

Với `RANDOM_PORT`, JUnit method và HTTP server xử lý request ở **hai thread/transaction khác nhau**:

~~~mermaid
sequenceDiagram
    participant J as JUnit test transaction
    participant H as HTTP server transaction
    participant DB as PostgreSQL
    J->>DB: INSERT fixture chưa commit
    J->>H: POST /orders
    H->>DB: SELECT fixture
    Note over H,DB: Không chắc nhìn thấy row chưa commit
    H->>DB: INSERT orders và COMMIT
    H-->>J: HTTP 201
    J->>DB: ROLLBACK transaction test
    Note over H,DB: Orders được commit trên server không bị rollback
~~~

Vì server request dùng transaction riêng, rollback của JUnit method **không hoàn tác** thay đổi đã commit từ server. Thậm chí fixture được tạo trong transaction test chưa commit có thể không khả kiến cho request HTTP, tùy mức cô lập của database.

**Kết luận kỹ thuật:** khi test toàn bộ HTTP → service → PostgreSQL bằng `RANDOM_PORT`, nên dùng fixture đã commit và **cleanup theo owner** hoặc database/schema/container mới. Rollback test method phù hợp hơn khi thực sự kiểm tra thao tác chạy **bên trong cùng transaction**.

### 6.3. Rollback cũng có thể che mất loại lỗi bạn đang tìm

Nếu test method tự rollback sau khi `saveAndFlush()`, một số logic chỉ xảy ra ở commit có thể không chạy. Ví dụ callback `@TransactionalEventListener(phase = AFTER_COMMIT)`, ràng buộc database deferred hoặc code publish sau commit sẽ không được kiểm tra theo đúng đường đi production.

Chọn test có commit thật khi cần kiểm chứng:

- Tính nguyên tử của order + outbox sau commit.
- Rollback khi lệnh ghi outbox thất bại giữa transaction.
- Constraint chỉ xác định tại commit.
- Callback `afterCommit` và background publisher sau commit.
- Khả năng đọc từ transaction khác sau khi ghi.

Không dùng `@Commit` một cách tùy tiện chỉ để “thử chạy cho được” rồi quên cleanup. Một test có commit thật phải có phạm vi dữ liệu và teardown rõ hoặc chạy trong tài nguyên riêng.

### 6.4. Rollback không thu hồi tài nguyên ngoài PostgreSQL

| Tác dụng phụ | Rollback JDBC/JPA test có hoàn tác? |
| --- | --- |
| INSERT/UPDATE trong **cùng transaction** | Có, nếu transaction được quản lý và rollback đúng |
| HTTP server transaction đã commit ở thread khác | Không |
| Kafka record đã broker nhận | Không |
| HTTP request đã đến Email API | Không |
| File đã ghi hoặc cache ngoài transaction | Không tự động |
| Sequence PostgreSQL đã cấp ID | Không nhất thiết; sequence không phải “đếm lại từ đầu” khi rollback |
| Tác vụ async đã nhận job | Không tự động |

Nếu test của bạn đi qua nhiều ranh giới, rollback DB chỉ là một phần của chiến lược reset trạng thái.

## 7. Chiến lược C: tạo tài nguyên mới

Khi trạng thái phức tạp, khó dọn chính xác hoặc có worker nền, việc dùng resource riêng thường dễ suy luận hơn.

### 7.1. Các mức tài nguyên mới

| Mức cô lập | Ví dụ | Lợi ích | Chi phí |
| --- | --- | --- | --- |
| Theo method | DB/schema mới, WireMock instance mới, Kafka group ID riêng | Ít phụ thuộc chéo nhất | Startup và quản lý resource cao |
| Theo class | Một PostgreSQL container và Kafka broker cho lớp test | Độc lập giữa class, startup vừa phải | Các method trong class vẫn cần cô lập |
| Theo suite/JVM | Container dùng chung của test harness | Tăng tốc toàn suite | Dữ liệu và lifecycle phải được quản lý chặt |
| Theo CI job | Namespace/database tạm theo `runId` | Không đụng các job khác | Phải có cleanup khi job bị hủy |
| Theo pipeline stage | Môi trường staging/test cô lập | Kiểm chứng phối hợp nhiều dịch vụ | Đắt và chậm hơn, giới hạn số lượng |

**Tài nguyên mới không có nghĩa là mỗi test nhất thiết có container mới.** Một PostgreSQL container dùng chung cho cả class, nhưng mỗi method có schema/key riêng và cleanup, vẫn là chiến lược kết hợp hợp lý.

### 7.2. Ví dụ PostgreSQL container riêng theo lớp

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderWorkflowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Mỗi test vẫn phải tự tạo fixture riêng.
    // Không giả định các method có thứ tự cố định.
}
~~~

Đây là đoạn minh họa về lifecycle, không phải lớp test hoàn chỉnh. Container static được extension Testcontainers quản lý theo class. Cùng class có thể chạy nhiều method trên một DB nên các method vẫn cần fixture riêng, tránh dùng `SELECT COUNT(*)` toàn bảng và quản lý cleanup phù hợp.

Đặc biệt chú ý **Spring TestContext cache**: nếu context tồn tại lâu hơn container class-scoped, lớp sau có thể tái sử dụng datasource trỏ tới port đã đóng. Với chiến lược class-scoped, cần làm mới context đúng lúc hoặc đảm bảo các class không cache một context cũ trỏ tới container khác. `@DirtiesContext(AFTER_CLASS)` là một cách có mục đích, nhưng làm tăng chi phí tạo context; không nên áp dụng toàn bộ suite một cách máy móc.

### 7.3. Nếu dùng container chung theo JVM

Một lựa chọn để tối ưu tốc độ là để một harness duy nhất khởi động PostgreSQL container dùng chung trong cùng JVM test và không dừng sau mỗi class. Khi đó phải:

- Định nghĩa rõ **chủ sở hữu vòng đời**, tránh mỗi class tự stop container.
- Cố định cấu hình datasource để Spring context cache dùng hợp lệ.
- Dùng request key/schema khác nhau hoặc cleanup theo owner để tách dữ liệu giữa test.
- Không bật tái sử dụng container giữa nhiều phiên CI nếu không có cơ chế reset/ownership rõ.
- Bảo đảm các process/fork khác nhau không vô tình chia sẻ cùng môi trường ngoại vi.

Tài nguyên chia sẻ giúp giảm thời gian chạy nhưng chuyển trách nhiệm cô lập dữ liệu sang từng test.

## 8. Kafka, HTTP stub và tác dụng phụ ngoài transaction

### 8.1. Kafka không có “DELETE một record rồi rollback”

Log của Kafka hoạt động theo retention/compaction, không như bảng SQL nơi test có thể xóa đúng một row rồi coi môi trường sạch. Chiến lược hữu ích:

1. Dùng **topic riêng** theo class hoặc CI run khi cần cách ly mạnh.
2. Dùng **consumer group ID riêng** theo test hoặc scenario để không kế thừa committed offsets.
3. Dùng `eventId` hoặc `correlationId` mới cho mỗi event, chỉ assert record của test.
4. Quản lý consumer assignment và offset trước khi publish, đặc biệt với `auto.offset.reset=latest`.
5. Đóng producer/consumer và đợi listener dừng trước khi hủy topic/container.
6. Bỏ cả Kafka container khi scope kết thúc nếu đó là broker riêng của test.

Ví dụ minh họa định danh:

~~~java
String eventId = UUID.randomUUID().toString();
String groupId = "it-consumer-" + UUID.randomUUID();

// Đăng ký consumer với groupId riêng.
// Đợi partition được assign theo deadline.
// Publish event có eventId.
// Poll theo timeout và chỉ assert record cùng eventId.
// Đóng consumer/producers theo lifecycle đã sở hữu.
~~~

Đây là pseudocode về thứ tự thiết lập test, không phải Kafka client hoàn chỉnh. Nếu mục tiêu kiểm tra serialization, topic/key, producer/consumer và xử lý lặp, hãy dùng Kafka thật trong Testcontainers; nếu chỉ kiểm tra dữ liệu HTTP gửi ra, có thể stub dependency bên ngoài tùy phạm vi.

### 8.2. HTTP stub: reset journal hay dựng stub mới?

WireMock có request journal và scenario state riêng. Giả sử nhiều test cùng dùng `WireMockServer`:

- Khi suite chạy tuần tự và stub chỉ do một test dùng tại một thời điểm, có thể reset journal/scenario state giữa các method.
- Khi suite chạy song song, **không gọi `resetAll()` trên stub dùng chung**: một test có thể xóa request/mapping của test khác.
- Nếu không muốn điều phối, tạo **stub instance/port riêng** cho mỗi test, rồi cấu hình HTTP client của SUT dùng đúng port đó.
- Nếu dùng chung stub khi chạy song song, chỉ assert theo header `Idempotency-Key`/`X-Correlation-ID` riêng; tùy scenario state, vẫn có thể cần tách instance.

~~~java
void verifyOneEmail(WireMockServer stub, String eventId) {
    stub.verify(
        1,
        postRequestedFor(urlEqualTo("/emails"))
            .withHeader("Idempotency-Key", equalTo(eventId))
    );
}
~~~

Mã trên minh họa phép kiểm tra với WireMock; test thực tế phải khởi tạo server, import class/API phù hợp và trỏ client của ứng dụng đến stub. HTTP stub không ngăn được request đi ra môi trường thật nếu URL trong app bị cấu hình sai; cần khóa cấu hình test và kiểm tra endpoint đích.

### 8.3. Không dọn trước khi tác vụ nền đã hoàn tất

Một test HTTP thành công có thể trả về trong khi publisher vẫn đang gửi Kafka hoặc consumer đang retry email. Nếu cleanup xóa outbox, Kafka topic hoặc stub ngay khi nhận HTTP 201, test có thể fail ngẫu nhiên.

Đặt mốc hoàn thành theo hợp đồng:

~~~mermaid
sequenceDiagram
    actor J as JUnit test
    participant API as Order API
    participant DB as PostgreSQL
    participant P as Publisher
    participant K as Kafka
    J->>API: POST /orders
    API->>DB: COMMIT order + outbox
    API-->>J: HTTP 201
    P->>K: Publish OrderCreated
    K-->>J: Test consumer thấy eventId
    J->>J: Assert payload + DB state
    J->>P: Quiesce / stop publisher của test
    J->>DB: Cleanup theo requestKey
    J->>K: Đóng consumer/topic owned
~~~

Trong Java, chờ điều kiện với deadline hữu hạn (ví dụ Awaitility) thay vì dùng `Thread.sleep` cố định. Nếu cần chứng minh **không có** message cho input invalid, hãy kiểm tra cả nguồn outbox không được tạo và điều kiện nhánh xử lý đã kết thúc; quan sát “chưa có message trong 100 ms” không đủ mạnh.

## 9. Chọn chiến lược theo mục tiêu test

| Bài test | Mục tiêu | Đề xuất đặt lại trạng thái | Vì sao |
| --- | --- | --- | --- |
| Repository mapping | Query/constraint trong cùng transaction | Transaction rollback | Nhanh; phù hợp phạm vi persistence |
| Service với transaction test điều khiển | Kiểm tra xử lý dữ liệu chưa commit | Rollback + fixture rõ | Không cần giữ dữ liệu sau method |
| HTTP API + PostgreSQL qua `RANDOM_PORT` | Xác minh response và DB sau commit | Cleanup theo key hoặc DB riêng | Transaction server độc lập với test |
| Order + outbox atomicity | Commit cả hai/rollback cùng nhau | DB thật + lỗi có kiểm soát + cleanup/tài nguyên mới | Cần quan sát commit/rollback thật |
| Outbox publisher → Kafka | Event đúng topic/key/schema | Kafka topic/group/ID riêng, outbox fixture | Broker log không rollback theo JDBC |
| Kafka consumer → Email API | Gửi HTTP đúng, retry/idempotency | Kafka riêng + HTTP stub reset/instance riêng | Hai state nằm ngoài transaction DB |
| Concurrent stock update | Không oversell khi request đồng thời | DB/schema riêng hoặc fixture tách biệt | Cleanup chung có thể can thiệp race |
| Toàn hệ thống trong CI | Tương tác nhiều dependency | Container/namespace theo job + cleanup fallback | Trạng thái rộng, khó dọn từng phần |

Đừng cố tối ưu thời gian chạy bằng cách dùng rollback cho mọi test nếu điều đó làm **mất khả năng phát hiện lỗi transaction sau commit**. Ngược lại, đừng khởi tạo một PostgreSQL container mới cho từng phép assert nhỏ khi rollback có thể giải quyết đúng mục tiêu.

## 10. Thiết kế cho suite chạy song song và lặp lại

### 10.1. Kiểm soát quyền sở hữu dữ liệu

Với mỗi resource, trả lời:

- Ai tạo: test method, class, suite hay CI job?
- Ai được phép sửa: một test hay nhiều test?
- Khi nào chắc chắn không còn worker nào dùng resource?
- Khi test fail, callback cleanup nào có thể chạy?
- Khi JVM bị kill, cơ chế nào thu hồi resource ngoài tiến trình?

Một quy ước hữu ích là dùng định danh:

~~~text
CI runId:          ci-20261212-001
Test class:        OrderWorkflowIT
Test case:         createsOrder
Request key:       order-ci-20261212-001-<uuid>
Kafka eventId:     <uuid>
Kafka groupId:     it-order-<uuid>
Temp schema/topic: test_ci_20261212_001
~~~

Mục tiêu của ID không phải làm dữ liệu “ngẫu nhiên hóa cho có” mà là truy vết và bảo vệ tài nguyên thuộc test. Dữ liệu nghiệp vụ nên vẫn cố định, ví dụ đơn giá `125000` và số lượng `2`, để expected value dễ kiểm tra.

### 10.2. Cleanup idempotent và thất bại có ý nghĩa

Cleanup nên an toàn nếu chạy lại: `DELETE ... WHERE request_key = ?` có thể ảnh hưởng 0 row khi đã được dọn. Nhưng không được nuốt mọi lỗi SQL rồi nói môi trường sạch; lỗi foreign key hoặc DB disconnect có nghĩa còn trạng thái không xác định.

Khi có nhiều resource độc lập, có thể thử dọn từng resource và tổng hợp lỗi. Không để một exception khi đóng HTTP stub khiến bỏ qua việc dọn file tạm hay consumer, và cũng không được che mất exception chính của test.

### 10.3. Hủy CI job không giống JUnit aborted

- Với assertion fail hoặc JUnit `TestAbortedException` trong vòng đời được engine quản lý, `@AfterEach`/`@AfterAll` thường có cơ hội thực thi.
- Khi runner/JVM bị kill cưỡng bức, không có bảo đảm các callback đó chạy.
- Với container do Testcontainers quản lý, có cơ chế dọn trong điều kiện thông thường, nhưng cần hiểu cấu hình Docker/runner khi host gặp sự cố.
- Với cloud resource, namespace hay sandbox ngoài JVM, đặt **TTL/lease/janitor** hoặc job cleanup độc lập theo `runId`, không chỉ trông chờ `finally`.

Nếu pipeline bị fail ở bước test, cleanup vẫn phải cố gắng chạy mà không đổi kết quả test thành pass. Nếu cleanup thất bại, nên có báo cáo hoặc cảnh báo rõ ràng cho tài nguyên còn sót.

## 11. Bẫy thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `@Transactional` ở test HTTP rồi nghĩ order sẽ rollback | DB đã commit ở server thread, dữ liệu còn sót | Cleanup theo key hoặc DB riêng |
| Dùng transaction rollback để test after-commit | Callback không chạy, test thiếu phạm vi | Cho transaction nghiệp vụ commit thật |
| `TRUNCATE` toàn bảng trong `@BeforeEach` khi parallel | Test A xóa fixture test B | Tách schema/container hoặc cleanup theo owner |
| Cleanup xóa order trước khi publisher đọc | Kafka test flaky hoặc mất event | Dừng/chờ publisher rồi mới xóa |
| Tạo container class-scoped nhưng cached context sống lâu hơn | Lỗi connection refused ở class sau | Đồng bộ vòng đời context/container |
| Tái sử dụng Kafka consumer group | Record bị bỏ qua do offset cũ | Group riêng, kiểm soát assignment/offset |
| Reset WireMock dùng chung khi parallel | Mất mappings/journal của test khác | Stub riêng hoặc tách theo correlation ID |
| Dùng ID cố định `SKU-01` cho mọi test | Unique constraint, phụ thuộc thứ tự | ID riêng và fixture độc lập |
| Dùng UUID nhưng không cleanup hoặc hủy môi trường | DB phình to, job cũ tiếp tục chạy | Dọn theo ID hoặc bỏ container/namespace |
| Cleanup trước assertion cuối | Mất bằng chứng chẩn đoán lỗi | Assert rồi mới thu hồi |
| Nuốt exception cleanup | Suite có thể xanh giả trong khi tài nguyên còn sót | Báo teardown failure, giữ lỗi gốc |
| Test môi trường ngoài không có TTL | Tài nguyên mồ côi khi CI hủy | Ownership theo runId và cleanup bên ngoài |

## 12. Bài tập: chọn cleanup, rollback hay resource mới

Một Spring Boot service xử lý `POST /payments`. Nó ghi `payments` và `outbox_events` trong PostgreSQL, publisher gửi `PaymentCaptured` lên Kafka và consumer gọi Ledger API qua HTTP. Bộ test dùng JUnit, Spring TestContext và Testcontainers.

Hãy chọn cách đặt lại trạng thái cho các trường hợp:

1. Test `PaymentRepository` kiểm tra `findById` sau `saveAndFlush`, không cần dữ liệu commit sau method.
2. Test `POST /payments` qua HTTP thật cần kiểm tra response và row đã commit.
3. Test publisher gửi lại event khi Kafka mất kết nối.
4. Test consumer nhận lại cùng `eventId` và phải không tạo hai bút toán Ledger.
5. Test workflow toàn bộ gồm PostgreSQL, Kafka và HTTP stub, cần chạy song song với các lớp test khác.

### Gợi ý đáp án

| Trường hợp | Cách chính | Phần bổ sung |
| --- | --- | --- |
| 1. Repository | Transaction rollback | Dùng DB dialect thật nếu kiểm tra SQL/constraint PostgreSQL |
| 2. HTTP API | Cleanup theo payment/request key hoặc DB riêng | Fixture đã commit, assert sau response |
| 3. Kafka publisher | Topic/consumer group riêng, outbox fixture đã commit | Kiểm tra retry/outbox, đóng producer/consumer |
| 4. Consumer replay | Kafka eventId riêng + HTTP Ledger stub riêng | Kiểm tra idempotency, reset journal khi hoàn tất |
| 5. Full workflow | Resource/namespace theo class hoặc job | Tách Spring context lifecycle, cleanup fallback và timeout |

Một câu hỏi tự đánh giá quan trọng: **Nếu `@AfterEach` không chạy vì JVM bị kill, tài nguyên nào vẫn còn và ai sẽ dọn?** Nếu câu trả lời là “không rõ”, thiết kế test chưa đủ an toàn để chạy trong CI lâu dài.

## 13. Checklist trước khi chấp nhận một bộ test

- [ ] Mỗi state mutable được nhận diện theo database, broker, stub, cache, file hoặc task nền.
- [ ] Dữ liệu tham chiếu không bị xóa nhầm với fixture của test.
- [ ] Mỗi test có ID và fixture riêng; assertion không phụ thuộc test khác đã chạy.
- [ ] Với rollback, các thay đổi thực sự nằm trong transaction do test sở hữu.
- [ ] Test HTTP qua server thật không giả định rollback của JUnit method dọn transaction của request.
- [ ] Test cần kiểm tra commit/after-commit thực hiện commit thật rồi quan sát kết quả.
- [ ] Cleanup theo key đúng quan hệ khóa ngoại, không reset dữ liệu dùng chung khi parallel.
- [ ] Container và Spring ApplicationContext có lifecycle tương thích.
- [ ] Kafka topic/group/offset và WireMock state được cô lập theo quyền sở hữu.
- [ ] Async worker đã hoàn thành hoặc được dừng trước khi xóa tài nguyên liên quan.
- [ ] Teardown chạy sau khi assertion fail trong điều kiện JUnit quản lý được lifecycle.
- [ ] Có cách thu hồi độc lập khi CI runner/JVM bị kill.
- [ ] Cleanup có timeout, idempotent và không che lỗi gốc của test.
- [ ] Đã thử chạy một method, một class, cả suite và chế độ parallel nếu CI dùng.

**Nguyên tắc cốt lõi:** đặt lại trạng thái không chỉ là “xóa dữ liệu sau test”. **Cleanup** phù hợp khi dữ liệu có owner rõ; **transaction rollback** phù hợp khi thay đổi nằm trong một transaction do test quản lý; **tài nguyên mới** phù hợp khi trạng thái phức tạp hoặc không thể hoàn tác an toàn. Chọn đúng ranh giới và vòng đời cho từng cách là điều kiện để integration test có thể chạy độc lập, theo suite và ổn định trên CI.
