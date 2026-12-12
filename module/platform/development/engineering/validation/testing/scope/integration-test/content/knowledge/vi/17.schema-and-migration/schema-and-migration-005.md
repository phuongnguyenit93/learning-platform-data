# Tách dữ liệu seed của test khỏi migration sản phẩm

## 1. Vấn đề: tại sao database “khởi động được” chưa đủ?

Một integration test của Spring Boot có thể tạo PostgreSQL bằng Testcontainers, khởi động application context, chạy Flyway migrations, sau đó dùng JUnit gửi HTTP request tới API. Nhưng nếu các dữ liệu chỉ dùng để kiểm thử lại được nhét vào migration sản phẩm, kết quả sẽ gây nhầm lẫn:

- CI thấy sẵn khách hàng `C-TEST` và sản phẩm `SKU-DEMO` nên test luôn xanh, dù không tự tạo fixture.
- Staging và production cũng nhận những bản ghi `TEST` ngoài ý muốn nếu cùng chạy migrations.
- Test pass khi chạy một mình nhưng fail khi cả suite cùng sửa/xóa những bản ghi seed dùng chung.
- Mỗi lần chạy test không biết dữ liệu nào đến từ migration, dữ liệu nào do case trước để lại.
- Developer sửa lại một migration đã được triển khai chỉ để sửa fixture, khiến checksum của Flyway/Liquibase không còn khớp.

Đây là một lỗi **phân chia trách nhiệm dữ liệu**, không chỉ là lỗi vị trí file. Migration chịu trách nhiệm đưa **schema và dữ liệu sản phẩm bắt buộc** đến một trạng thái có phiên bản, có thể triển khai. Test seed/fixture chịu trách nhiệm tạo **điều kiện ban đầu riêng của phép kiểm thử**, có vòng đời ngắn và phải cô lập được.

Bài học thuộc chương **Schema và migration** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Chúng ta học kiểm thử tích hợp tương tác thực giữa API, service, database, messaging và dependency ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **schema migration**, **product reference data**, **data backfill** và **test seed/fixture**.
2. Xác định dữ liệu nào được phép đi vào Flyway/Liquibase migration và dữ liệu nào chỉ được tạo trong test.
3. Thiết kế vòng đời: container mới → migrate schema → seed test → execute/verify → rollback hoặc cleanup.
4. Tổ chức `@Sql`, JUnit setup, `JdbcTemplate`, repository fixture và Testcontainers mà không làm bẩn migration sản phẩm.
5. Phân biệt rollback của `@DataJpaTest`/`@JdbcTest` với dữ liệu commit qua HTTP `RANDOM_PORT`.
6. Test migration trên database sạch **và** đường nâng cấp từ schema/dữ liệu cũ.
7. Xử lý fixture trùng khóa, chạy song song, data ownership, Kafka/outbox và cleanup trong CI.
8. Review PR và từ chối các cách “seed cho nhanh” làm production hoặc kiểm thử mất độ tin cậy.

## 2. Bốn loại thay đổi dữ liệu không được đánh đồng

| Loại | Ai sở hữu? | Khi nào tồn tại? | Ví dụ | Đặt ở đâu? |
| --- | --- | --- | --- | --- |
| **Schema migration** | Sản phẩm/đội DB | Tồn tại sau deployment | Tạo bảng `orders`, thêm index, ràng buộc FK | Flyway/Liquibase migration sản phẩm |
| **Dữ liệu tham chiếu bắt buộc** | Sản phẩm/domain | Cần cho mọi môi trường phù hợp | Mã trạng thái `CREATED`, `PAID`, `CANCELLED` nếu thực sự là domain reference | Migration hoặc cơ chế quản lý reference data có version được thống nhất |
| **Data migration / backfill** | Sản phẩm/đội vận hành | Chuyển đổi dữ liệu đang tồn tại | Điền `normalized_email` từ `email`, chuyển mã trạng thái cũ | Migration/backfill có kế hoạch, an toàn cho dữ liệu hiện hữu |
| **Test seed / fixture** | Từng test hoặc test suite | Chỉ trong vòng đời kiểm thử | Customer `IT-...`, SKU cụ thể, order cần có để test | `src/test/resources`, setup JUnit hoặc test fixture factory |

**Dữ liệu tham chiếu** không phải tự động đồng nghĩa với “seed của test”. Nếu bảng `order_status_codes` là thành phần bắt buộc để ứng dụng production có thể chạy, việc thêm các mã nghiệp vụ ổn định có thể là **product migration hợp lệ**. Nếu một order mẫu `ORD-TEST-001` chỉ phục vụ assertion của JUnit, nó không được là dữ liệu sản phẩm bắt buộc.

Một số hệ thống giữ reference data trong một dịch vụ cấu hình riêng hoặc catalog được vận hành độc lập, không seed bằng migration. Điều quan trọng là **quyền sở hữu và vòng đời**, không phải bắt buộc mọi reference data phải được viết thành SQL.

### Câu hỏi quyết định nhanh

Hãy hỏi lần lượt:

1. **Production hoàn toàn không chạy test có cần bản ghi này không?** Nếu không, không nên đặt trong migration sản phẩm.
2. **Bản ghi có mang mã định danh giả, email, số tiền, khách hàng hoặc API token chỉ để test không?** Đó là fixture.
3. **Thay bản ghi này có làm thay đổi hợp đồng nghiệp vụ ở mọi môi trường không?** Có thể là reference data, cần version/review như thay đổi sản phẩm.
4. **Nó xuất hiện vì cần chuyển dữ liệu cũ sang cấu trúc mới?** Đó là backfill, không phải fixture.
5. **Nó phải được reset giữa hai JUnit methods không?** Nếu có, gần như chắc chắn nên do test quản lý.

## 3. Sơ đồ vòng đời đúng: migration không sở hữu fixture

~~~mermaid
flowchart TD
    A["JUnit/CI bắt đầu"] --> B["PostgreSQL Testcontainers"]
    B --> C["Flyway / Liquibase: product migrations"]
    C --> D["Schema + reference data cần thiết"]
    D --> E["Fixture do test sở hữu"]
    E --> F["API/service/repository thật"]
    F --> G["Assert DB, HTTP, outbox, Kafka theo scope"]
    G --> H["Rollback / cleanup theo owner / hủy DB"]
    H --> I["Test kết thúc"]
    X["Production deployment"] --> Y["Cùng product migrations"]
    Y --> Z["Production schema + product data"]
    E -. "Không đi vào" .-> Z
~~~

Đường production và đường test **chia sẻ nguồn migration sản phẩm**, vì chính schema thật là thứ integration test cần xác minh. Nhưng chúng **không chia sẻ nguồn fixture chỉ phục vụ test**.

Mẫu tư duy:

~~~text
Kết quả test đáng tin cậy
= (migration sản phẩm thật, có version)
+ (dữ liệu domain bắt buộc, được quản lý rõ)
+ (fixture riêng do test thiết lập)
+ (phép gọi API/service thật cần kiểm chứng)
+ (assertion sau transaction và cleanup đúng vòng đời)
~~~

Nếu thay migration thật bằng `hibernate.hbm2ddl.auto=create` trong mọi test, test có thể bỏ sót lỗi version migration; ngược lại nếu đưa dữ liệu giả vào migration để tránh viết fixture, nó không còn kiểm soát được môi trường và khiến test phụ thuộc state ẩn.

## 4. Ví dụ xuyên suốt: hệ thống đơn hàng

Một ứng dụng Spring Boot xử lý:

~~~mermaid
flowchart LR
    H["POST /orders"] --> S["OrderService"]
    S --> P[("PostgreSQL: products, orders")]
    S --> O[("outbox_events")]
    O --> K["Outbox publisher → Kafka"]
    S --> E["Shipping HTTP client"]
    E --> W["Shipping stub trong test"]
~~~

Giả định:

- Khi nhận `POST /orders`, service kiểm tra tồn kho trong `products`.
- Trong cùng một PostgreSQL transaction, nó tạo `orders`, `order_items`, trừ stock và ghi `outbox_events`.
- Một publisher đọc outbox để gửi event `OrderCreated` sang Kafka.
- Chi phí vận chuyển lấy từ HTTP client thật hoặc được thay ở ranh giới test phù hợp.
- Mọi test tạo `sku` và `requestKey` riêng để tránh chạm fixture khác.

**Schema**, khóa ngoại, check constraint, unique request key và trạng thái nghiệp vụ là phần sản phẩm. Một sản phẩm `IT-SKU-...`, customer giả `C-IT`, order cần cho test retry là fixture của **một bài test**, không phải migration.

## 5. Cấu trúc tài nguyên tách bạch Flyway và fixture

Ví dụ logical của một dự án sử dụng Flyway:

~~~text
src/
  main/
    resources/
      db/
        migration/
          V1__create_order_tables.sql
          V2__seed_order_status_codes.sql
          V3__add_order_request_index.sql
  test/
    resources/
      fixtures/
        order-repository-seed.sql
        order-repository-extra-cases.sql
      application-it.yml
  test/
    java/
      example/
        OrderRepositoryIT.java
        OrderApiIT.java
~~~

Ý nghĩa:

- `src/main/resources/db/migration/`: các migration có version mà production phải chạy.
- `src/test/resources/fixtures/`: dữ liệu chỉ dành cho test, được áp dụng **tường minh** bằng `@Sql` hoặc JUnit setup.
- `application-it.yml`: cấu hình test như profile và flags; không chứa password thật hoặc một “database shared” mặc định nguy hiểm.
- Các lớp JUnit quyết định fixture nào và khi nào được tạo/dọn.

Đây chỉ là **mẫu tổ chức dự án**, không yêu cầu tạo những file này trong công việc hiện tại. Khi áp dụng, tên folder có thể khác, nhưng **không đặt fixture test vào location mà Flyway quét như migration sản phẩm**. Nếu config của Flyway là `classpath:db/migration`, việc thêm `src/test/resources/db/migration/V99__seed_test.sql` có thể khiến nó chạy trong test và gây nhầm quyền sở hữu hoặc che vấn đề schema. Tệ hơn, nếu file test bị copy nhầm vào artifact sản phẩm, seed còn có thể đi theo deployment.

### Thứ tự khởi tạo cần bảo đảm

~~~text
1. PostgreSQL container start và sẵn sàng.
2. Spring lấy JDBC URL/user/password từ container.
3. Flyway/Liquibase chạy tất cả product migrations đã cấu hình.
4. Test infrastructure được khởi tạo.
5. Fixture test được chèn, có transaction/lifecycle phù hợp.
6. JUnit gọi repository hoặc HTTP API và assert.
7. Test rollback, xóa dữ liệu do mình sở hữu hoặc hủy database riêng.
~~~

Một `@BeforeAll` gọi `jdbc.update(...)` có thể xảy ra quá muộn, quá sớm hoặc sai transaction tùy setup; đừng giả định nó luôn là nơi tốt nhất để seed. Chọn `@Sql`, `@BeforeEach` hoặc một fixture factory có lifecycle được kiểm tra cụ thể.

## 6. Migration sản phẩm: chỉ schema và reference data thực sự cần

### 6.1. Ví dụ V1 tạo bảng và constraint thật

Một product migration giả định `V1__create_order_tables.sql` cho PostgreSQL:

~~~sql
CREATE TABLE order_status_codes (
    code VARCHAR(20) PRIMARY KEY,
    label VARCHAR(100) NOT NULL
);

CREATE TABLE products (
    sku VARCHAR(100) PRIMARY KEY,
    price NUMERIC(14, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(120) NOT NULL UNIQUE,
    customer_id VARCHAR(60) NOT NULL,
    status VARCHAR(20) NOT NULL
        REFERENCES order_status_codes(code),
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    sku VARCHAR(100) NOT NULL REFERENCES products(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, sku)
);

CREATE TABLE outbox_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    request_key VARCHAR(120) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    published BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events(published, id);
~~~

V1 chứa DDL và constraint mang ý nghĩa production. Một integration test chạy PostgreSQL thật có thể phát hiện việc service ghi `quantity=0` hoặc `stock=-1` bị DB từ chối, điều mà mock repository không kiểm tra được.

### 6.2. V2 thêm reference data có quyền sở hữu sản phẩm

Giả sử mã trạng thái được mô hình hóa thành bảng tham chiếu, application production **cần** nó để tạo order:

~~~sql
-- V2__seed_order_status_codes.sql
INSERT INTO order_status_codes(code, label) VALUES
    ('CREATED', 'Đã tạo'),
    ('PAID', 'Đã thanh toán'),
    ('CANCELLED', 'Đã hủy');
~~~

Đây là migration sản phẩm hợp lệ **nếu** các mã trạng thái và nhãn thuộc contract domain chung của mọi môi trường. Trường hợp application lưu trạng thái bằng enum/check constraint hoặc lấy catalog từ nguồn khác, không cần tạo bảng/thêm seed này chỉ vì ví dụ.

Một migration versioned sẽ được Flyway quản lý lịch sử/chạy một lần theo version. Không chỉnh lại file V2 đã triển khai chỉ để đổi nhãn hoặc thêm case test; hãy tạo migration sản phẩm mới khi domain thật thay đổi.

### 6.3. Điều tuyệt đối không đưa vào migration sản phẩm

~~~sql
-- PHẢN VÍ DỤ: dữ liệu chỉ dùng trong JUnit, không thuộc production.
INSERT INTO products(sku, price, stock)
VALUES ('IT-ONLY-BOOK', 100000.00, 100);

INSERT INTO orders(
    request_key, customer_id, status, total_amount
)
VALUES ('IT-ORDER-001', 'CUSTOMER-TEST', 'CREATED', 100000.00);
~~~

Nếu các lệnh này xuất hiện trong migration chính, production có thể nhận sản phẩm và order giả. Một số hệ thống có demo data được phát hành như một tính năng sản phẩm riêng; khi đó nó phải được quản lý như một quyết định sản phẩm/môi trường có kiểm soát, **không** được ngụy trang thành fixture JUnit.

## 7. Test fixture: phải thuộc về ca kiểm thử và có oracle rõ ràng

Fixture tốt mô tả điều kiện đầu vào cần thiết và hỗ trợ assertion độc lập.

Ví dụ test “tạo đơn giảm stock và ghi outbox” cần:

- Một SKU đủ stock, giá 100.000.
- Request key mới chưa xuất hiện trong DB.
- Một customer ID giả hợp lệ theo business contract.
- Một shipping quote đã kiểm soát bằng HTTP stub hoặc adapter test phù hợp.
- Không có outbox event tương ứng trước request.

Sau POST thành công, assertion cần:

- `orders` có chính xác một row theo request key.
- `total_amount` bằng expected theo quy tắc giá + shipping.
- `stock` giảm đúng.
- `order_items` có đúng SKU/quantity.
- `outbox_events` có đúng một event và payload/khoá correlation đúng.

Một fixture đã có sẵn order hoàn chỉnh từ migration sẽ **che** lỗi “request không thật sự tạo order”. Nếu seed của bài test tự tạo row output cần assert, test rất dễ xanh giả.

### Phân loại fixture theo vòng đời

| Dữ liệu | Vòng đời phù hợp | Cách dọn |
| --- | --- | --- |
| Bản ghi được tạo để test repository đơn giản | Trong transaction test | Rollback sau method |
| Bản ghi cho HTTP request xử lý ở server thread | Được commit trước HTTP call | Cleanup theo owner hoặc DB riêng |
| Row được test mong đợi service tạo | Output của test, không phải fixture đầu vào | Assert rồi cleanup |
| Kafka record do test publish | Test case/event riêng | Isolated topic/group, retention/cleanup |
| WireMock response mapping | Trong test stub scope | Reset stub journal hoặc stub riêng |
| Reference data sản phẩm | Tồn tại sau migration | Không dọn như fixture |
| Dữ liệu backfill lịch sử | Snapshot/setup migration test riêng | Hủy database snapshot khi xong |

Một phép test có thể dùng **hai loại dữ liệu** cùng lúc: reference codes do product migration quản lý và SKU riêng do JUnit quản lý. Đừng xóa dữ liệu reference chung trong teardown chỉ vì chúng hiện diện khi test chạy.

## 8. @Sql: chọn script seed tường minh thay vì location migration

Với một repository test nhỏ, có thể tạo file `src/test/resources/fixtures/order-repository-seed.sql`:

~~~sql
INSERT INTO products(sku, price, stock)
VALUES ('IT-REPO-SKU-001', 150000.00, 7);

-- Có thể thêm đúng những rows mà repository query cần,
-- không tạo hàng loạt dữ liệu "toàn hệ thống" không dùng tới.
~~~

Rồi khai báo script bằng `@Sql`:

~~~java
@Sql(
    scripts = "classpath:fixtures/order-repository-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
~~~

`@Sql` là cơ chế Spring TestContext chạy SQL trong bối cảnh test; script này **không phải một Flyway migration** và không tham gia Flyway schema history.

### Có cần @Sql cleanup script riêng?

Câu trả lời phụ thuộc test transaction:

- Với `@DataJpaTest`/`@JdbcTest` transactional mặc định, `@Sql` thường có thể chạy trong test-managed transaction; khi rollback, fixture và thay đổi của method được hoàn tác. Không cần ghi một cleanup SQL dọn các row vừa rollback.
- Nếu test tắt transaction hoặc dùng `@Commit`, fixture có thể tồn tại sau test, cần cleanup.
- Với `@SpringBootTest(RANDOM_PORT)`, server xử lý HTTP request trong transaction khác; rollback ở test method **không rollback side effect đã commit bên server**.
- Nếu dùng `@SqlConfig(transactionMode=ISOLATED)`, script chạy trong transaction riêng và commit; khi đó không thể chỉ trông chờ rollback transaction method.
- Nếu fixture có Kafka message, file S3 hoặc HTTP stub request journal, rollback PostgreSQL không dọn được các tài nguyên đó.

**Kết luận:** phải xác định script chạy **trong transaction nào**, không xem `@Sql` là lệnh “seed rồi tự dọn” bất kể bối cảnh.

## 9. Repository integration test: Flyway chạy thật, @Sql seed trong transaction test

Mục tiêu: chứng minh migration V1/V2 có tạo đúng schema/reference data, và `@Sql` chỉ thêm fixture của repository test.

Ví dụ sau giả định dự án có Spring Boot, Flyway, JDBC, JUnit Jupiter, AssertJ, PostgreSQL driver và Testcontainers; Spring Boot JDBC slice phải thực sự bật Flyway auto-configuration. Cấu hình `spring.flyway.enabled=true` chỉ có tác dụng khi Flyway dependency và auto-configuration tương ứng hiện diện.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.jdbc.Sql;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@JdbcTest(properties = "spring.flyway.enabled=true")
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Sql(
    scripts = "classpath:fixtures/order-repository-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class OrderSeedRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void productReferenceAndFixtureAreSeparated() {
        Integer statusCodes = jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_status_codes",
            Integer.class
        );

        Integer fixtureCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM products WHERE sku = ?",
            Integer.class, "IT-REPO-SKU-001"
        );

        assertThat(statusCodes).isEqualTo(3);
        assertThat(fixtureCount).isEqualTo(1);
    }

    @Test
    void eachMethodStartsWithItsOwnFixture() {
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, "IT-REPO-SKU-001"
        );
        assertThat(stock).isEqualTo(7);

        jdbc.update(
            "UPDATE products SET stock = 4 WHERE sku = ?",
            "IT-REPO-SKU-001"
        );

        assertThat(jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, "IT-REPO-SKU-001"
        )).isEqualTo(4);
        // @JdbcTest test transaction rollback -> method tiếp theo
        // không giữ trạng thái stock=4 từ method này.
    }
}
~~~

### Đọc đúng phạm vi chứng minh

- PostgreSQL thật được khởi động với URL/port động.
- Nếu Flyway đang được auto-configure, V1/V2 chạy trước khi test bắt đầu; test đọc cả bảng reference và product fixture.
- `@Sql` áp fixture trước mỗi test method trong test-managed transaction mặc định; rollback đưa DB về trạng thái trước method.
- Mỗi method tự định nghĩa kỳ vọng và không cần dựa vào thứ tự thực thi giữa các JUnit methods.
- `@DirtiesContext(AFTER_CLASS)` là lựa chọn vòng đời để hạn chế tái sử dụng cached Spring context trỏ tới container class-scoped đã dừng; nó có chi phí và không cần áp máy móc cho mọi test.
- Nếu project dùng Flyway location khác, migration cần đúng cấu hình của ứng dụng. Nếu Flyway không auto-configured trong slice do phiên bản/điều kiện, **test phải fail hoặc setup migration tường minh**, không âm thầm dùng Hibernate tự tạo schema.

**Giới hạn:** hai test ở trên chưa gửi HTTP, chưa chứng minh transaction commit của service hoặc Kafka. Chúng bảo vệ ranh giới **migration → seed → JdbcTemplate/repository**. Với các đường tích hợp sâu hơn, cần test riêng với server và dependency thật.

## 10. Ba cách seed fixture và cách chọn

| Cách | Ưu điểm | Rủi ro | Khi dùng |
| --- | --- | --- | --- |
| `@Sql` script trong test resources | Dễ đọc, lặp lại được, không dính migration | Dữ liệu tĩnh dễ trùng khóa khi DB dùng chung | Repository slice, fixture nhỏ, rollback mặc định |
| JUnit `@BeforeEach` + `JdbcTemplate`/repository | Có thể tạo ID/UUID riêng, seed theo input | Phải hiểu transaction và cleanup | HTTP integration, suite parallel |
| Factory/builder test với domain APIs | Dễ biểu đạt quan hệ và invariant, dùng lại | Có thể kích hoạt business side effect không mong muốn | Fixture nhiều bảng, khi cần dữ liệu hợp lệ theo domain |
| SQL snapshot/database template test riêng | Thiết lập khối dữ liệu lớn hiệu quả | Snapshot stale; cần version hóa cùng schema | Migration upgrade test, performance test |
| Container/schema mới mỗi test | Cô lập mạnh, không cần cleanup từng row | Chi phí startup/memory cao | Test phá dữ liệu, migration, race khó dọn |

**Không có một cách tốt nhất cho mọi case.** Định hướng là “fixture càng gần test càng tốt, lifecycle càng rõ càng tốt, không dùng migration sản phẩm để che setup”.

### Fixture factory phải tránh điều gì?

- Dùng singleton/global counter tạo IDs mà test song song tranh chấp.
- Gắn cứng `C-TEST`, `SKU-DEMO` vào DB dùng chung nhiều class.
- Gọi API nghiệp vụ để tạo một fixture rồi vô tình phát Kafka/email trước khi bắt đầu assertion chính.
- Lấy data production thật rồi copy thành `seed.sql` chưa xử lý thông tin nhạy cảm.
- Tạo một dataset cực lớn cho mọi test chỉ để vài case cần một row.
- Seed luôn cả expected output của nghiệp vụ, làm test không còn biết chính service đã tạo gì.

## 11. HTTP integration test: seed phải commit trước request thật

Khi test `@SpringBootTest(webEnvironment = RANDOM_PORT)`, Spring Boot khởi động HTTP server trong tiến trình test nhưng request thường được xử lý ở **server thread** khác thread JUnit. Transaction của phương thức test, nếu có, không bao trùm transaction do server tạo. Vì vậy:

- Nếu JUnit insert fixture trong một transaction **chưa commit**, service xử lý HTTP có thể **không thấy dữ liệu**.
- Nếu server tạo order rồi commit, `@Transactional` trên test method **không tự rollback order đó**.
- Nếu JUnit chạy lại test nhưng fixture có key cố định, bản ghi từ lần chạy trước có thể tạo unique constraint error.
- Nếu Kafka publisher chạy nền trong lúc teardown xóa outbox, kết quả dễ bị race.

Giải pháp: tạo fixture có **owner ID riêng**, bảo đảm dữ liệu đầu vào đã commit trước HTTP call, sau đó cleanup đúng thứ tự FK; hoặc dùng một database/container dành riêng cho bài test.

### 11.1. Ví dụ Spring Boot + JdbcTemplate + PostgreSQL Testcontainers

Ví dụ giả định ứng dụng có `POST /orders`, sử dụng đúng bảng `products`, `orders`, `order_items` và `outbox_events` từ migration V1. Hợp đồng minh họa: hai sản phẩm đơn giá 125.000, phí vận chuyển test cố định 0, tổng đơn bằng 250.000. Publisher outbox bị dừng **chỉ trong test này** để tránh task nền tranh chấp.

Property `app.outbox.publisher.enabled=false` và interface `ShippingQuoteClient` là cấu hình/kiểu **giả định do ứng dụng định nghĩa**, không phải tính năng Spring Boot mặc định. Trong dự án thực, thay bằng flag và adapter thực tế hoặc HTTP stub thích hợp.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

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
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.flyway.enabled=true",
        "spring.jpa.hibernate.ddl-auto=validate",
        "app.outbox.publisher.enabled=false"
    }
)
class OrderSeedHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // Chỉ adapter HTTP ngoài scope bị thay.
    @MockitoBean ShippingQuoteClient shipping;

    private String sku;
    private String requestKey;

    @BeforeEach
    void seedCommittedFixture() {
        sku = "IT-SKU-" + UUID.randomUUID();
        requestKey = "IT-REQ-" + UUID.randomUUID();

        // Không @Transactional trên test method:
        // JdbcTemplate update bình thường sẽ commit theo
        // JDBC auto-commit nếu không có transaction bao quanh.
        jdbc.update(
            "INSERT INTO products(sku, price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 5
        );

        when(shipping.quote("HCM", 2))
            .thenReturn(BigDecimal.ZERO);
    }

    @Test
    void createsOrderAndOutboxFromItsOwnFixture() {
        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", "C-IT",
            "destinationZone", "HCM",
            "items", List.of(
                Map.of("sku", sku, "quantity", 2)
            )
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Integer remaining = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );

        assertThat(orderCount).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("250000.00");
        assertThat(remaining).isEqualTo(3);
        assertThat(outboxCount).isEqualTo(1L);
    }

    @AfterEach
    void cleanupOnlyOwnedData() {
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_key = ?",
                requestKey
            );
            jdbc.update(
                "DELETE FROM order_items WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
                requestKey
            );
            jdbc.update(
                "DELETE FROM orders WHERE request_key = ?",
                requestKey
            );
        }

        if (sku != null) {
            jdbc.update(
                "DELETE FROM products WHERE sku = ?",
                sku
            );
        }
    }
}
~~~

### 11.2. Điều kiện và giới hạn của đoạn mã

Để thực thi thực tế, cần ứng dụng có `OrderController`, `ShippingQuoteClient.quote(zone, quantity)`, JPA entity, migrations, các dependency và Spring version hỗ trợ `@MockitoBean`. Trên Spring Boot/Spring Framework đời cũ, annotation mock trong test có thể khác; dùng API phù hợp với phiên bản dự án.

- **Migration tạo schema**, `@BeforeEach` chỉ tạo **SKU dành riêng cho test**; không có `IT-REQ-...` trong product migrations.
- Không gắn `@Transactional` lên test method; dữ liệu được `JdbcTemplate` ghi theo auto-commit trong cấu hình thông thường. Với datasource có transaction manager hoặc setup riêng, phải kiểm tra transaction thật thay vì tin comment.
- Cùng lớp có các HTTP test khác thì mỗi method dùng `requestKey`/`sku` mới.
- `@AfterEach` xóa outbox, items, order rồi product theo thứ tự phụ thuộc khóa ngoại của schema minh họa.
- Cleanup không xóa `order_status_codes` do migration tạo.
- Nếu server phát Kafka event, có tác vụ bất đồng bộ hoặc các side effect khác, phải chờ chúng hoàn tất hoặc dùng resource isolation; xóa DB ngay khi worker còn sử dụng là race.
- `@AfterEach` không chắc chạy nếu CI runner bị kill, JVM crash hoặc mất kết nối Docker. Với container ephemeral, hủy DB giúp cleanup cuối cùng; với DB dùng chung, cần thêm TTL/cleanup fallback được quản lý.
- Nếu server xử lý request thất bại trước khi tạo order, cleanup vẫn nên an toàn khi không tìm thấy row. Một lỗi DB thật trong cleanup cần báo lỗi, không nuốt exception làm pipeline xanh giả.

**Điểm học thuật:** đây là integration test HTTP → service → PostgreSQL và outbox; shipping gateway được mock nên test **chưa** chứng minh mapping HTTP thật của adapter shipping. Bài riêng có thể giữ adapter đó thật và dùng HTTP stub.

## 12. @Sql có thể dùng cho HTTP test, nhưng cần chọn transaction mode rõ

Đôi khi fixture là dữ liệu tĩnh và bạn muốn dùng `@Sql` thay cho `@BeforeEach`. Với `@SpringBootTest(RANDOM_PORT)`, script setup phải **commit** trước HTTP request. Một cách là dùng `@SqlConfig(transactionMode = ISOLATED)`:

~~~java
@Sql(
    scripts = "classpath:fixtures/order-http-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@Sql(
    scripts = "classpath:fixtures/order-http-cleanup.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
~~~

Ví dụ yêu cầu các import tương ứng cho `@Sql` và `@SqlConfig`, cùng transaction manager/DataSource được Spring TestContext nhận diện. Test script được phép chạy trong transaction riêng và commit; teardown script cũng commit riêng.

**Không sao chép cách làm này một cách máy móc:**

1. Nếu các script dùng key cố định `IT-ORDER-001`, hai class chạy song song trên cùng DB có thể tranh chấp nhau.
2. Cleanup script phải xóa **đúng row của test**, không `TRUNCATE` bảng chung.
3. Nếu setup script commit và HTTP request fail trước cleanup, cần teardown/fallback.
4. `@Sql AFTER_TEST_METHOD` với transaction mode mặc định không bảo đảm dọn được mọi dữ liệu server đã commit nếu nó chạy trong một test transaction bị rollback hoặc bối cảnh transaction khác mong đợi.
5. Dynamic UUID trong Java fixture factory thường tốt hơn SQL script cố định cho HTTP test parallel.

Khi test chạy trên database/container riêng và không song song, SQL script có thể gọn. Khi môi trường dùng chung hoặc chạy nhiều workers, ưu tiên fixture có owner key động và transaction boundaries hiển thị rõ.

## 13. Vì sao không dùng Hibernate DDL để “thay cho migration”?

Trong Spring Boot/JPA, `spring.jpa.hibernate.ddl-auto` có các chế độ như `validate`, `none`, `create` và `create-drop`. Chúng không phục vụ cùng mục tiêu:

| Cấu hình | Ý nghĩa | Rủi ro trong integration test migration |
| --- | --- | --- |
| `validate` | Đối chiếu mapping entity với schema DB hiện tại trong phạm vi Hibernate hỗ trợ | Không kiểm chứng mọi index, trigger, grant hay data migration |
| `none` | Không để Hibernate tạo/thay schema | Cần migration thực sự tạo đủ bảng |
| `create` | Hibernate tạo schema theo mapping | Test có thể pass dù Flyway thiếu/viết sai DDL |
| `create-drop` | Tạo và drop schema theo lifecycle ORM | Không phản ánh đúng migration production |
| `update` | Hibernate cố cập nhật schema theo mapping | Có thể che drift migration, không là chiến lược versioned deployment |

Với test cần xác minh schema/migration, thường nên dùng:

~~~properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
~~~

Hoặc `ddl-auto=none` nếu không dùng JPA hoặc migration validation được kiểm soát theo cơ chế khác. **Không** kỳ vọng `validate` đảm bảo schema production hoàn toàn đúng; nó chủ yếu phát hiện khác biệt giữa ORM mapping và schema mà Hibernate nhận diện. Ví dụ index, data backfill và một số constraint vẫn cần kiểm tra bằng SQL/integration assertions.

Một `@DataJpaTest` có database nhúng H2 và `ddl-auto=create-drop` có thể chạy rất nhanh, nhưng đó không phải bằng chứng migration PostgreSQL thực được áp dụng. Với test có mục tiêu schema, dùng `@AutoConfigureTestDatabase(replace = NONE)` cùng PostgreSQL Testcontainers và thực thi chính migration triển khai.

## 14. Migration phải được thử theo hai đường: database sạch và nâng cấp

Nếu chỉ khởi động Testcontainers PostgreSQL trắng rồi chạy **tất cả** migration, bạn mới kiểm tra được “từ rỗng đến schema mới”. Production còn đường khác: “từ schema Vn đang chứa dữ liệu thật đến schema Vn+1”.

### 14.1. Đường A: bootstrap từ database rỗng

~~~text
New PostgreSQL container
    → Flyway migrate V1...Vn
    → kiểm tra schema_history và constraints
    → seed test fixtures riêng
    → chạy repository/API tests
    → drop DB/container
~~~

Các assertion nên có:

- Migration chạy hoàn tất, không lỗi checksum/version.
- Bảng/index/constraint quan trọng tồn tại trên PostgreSQL thật.
- Reference data cần cho sản phẩm hiện diện đúng.
- **Không** có SKU/customer/order `IT-...` chỉ dùng để test sau khi chạy migration xong và **trước** seed fixture.
- Lệnh INSERT/UPDATE từ service/repository thực tuân theo schema.

Một smoke test đơn giản có thể truy vấn ngay sau migration:

~~~sql
-- Trước khi áp test fixture:
SELECT COUNT(*) FROM products;
-- Kỳ vọng 0 nếu product migration không cung cấp catalog thực tế.

SELECT COUNT(*) FROM order_status_codes;
-- Kỳ vọng 3 theo ví dụ product reference data.

SELECT COUNT(*) FROM orders;
-- Kỳ vọng 0 trên database mới.
~~~

Trong hệ thống có catalog sản phẩm được nhập bởi cơ chế startup hợp lệ, `products=0` không bắt buộc; bài test cần dựa trên ownership của hệ thống, không áp một con số chung cho mọi application.

### 14.2. Đường B: upgrade từ phiên bản cũ có dữ liệu

~~~mermaid
flowchart TD
    A["Database sạch"] --> B["Chỉ apply migrations đến Vn-1"]
    B --> C["Seed historical data theo schema Vn-1"]
    C --> D["Chạy migration nâng cấp đến Vn"]
    D --> E["Assert dữ liệu cũ được giữ/chuyển đổi đúng"]
    E --> F["Assert application/repository Vn đọc/ghi được"]
    F --> G["Kiểm tra rollback plan và compatibility Vn-1/Vn"]
~~~

Điểm rất quan trọng: “historical data” được tạo bởi **test harness sau khi schema Vn−1 hiện diện**. Nó không phải một migration sản phẩm giả để chèn fixture. Chỉ dữ liệu backfill thật mới thuộc kế hoạch migration.

Ví dụ concept dùng Flyway API trên Testcontainers PostgreSQL:

~~~java
// Pseudocode: các bước trong một test với DB/container riêng.
Flyway toOld = Flyway.configure()
    .dataSource(jdbcUrl, username, password)
    .locations("classpath:db/migration")
    .target("2")
    .load();
toOld.migrate();

// INSERT historical order theo schema V2;
// đây là setup của test, không viết thành V2__test_fixture.sql.

Flyway toCurrent = Flyway.configure()
    .dataSource(jdbcUrl, username, password)
    .locations("classpath:db/migration")
    .load();
toCurrent.migrate();

// Kiểm tra row trước upgrade vẫn có, dữ liệu backfill đúng,
// constraint mới và application Vn hoạt động trên schema sau nâng cấp.
~~~

Đoạn mã này là **pseudocode cấu trúc**: cần import Flyway, connection/SQL, các version thực tế và quyền áp migration phù hợp. Nếu dự án dùng auto-Flyway của Spring Boot, phải tránh trường hợp context tự chạy tới latest trước khi test kịp tạo schema Vn−1. Với upgrade test kiểu này, kiểm soát Flyway lifecycle trực tiếp trong một test harness/DB riêng hoặc cấu hình rõ target migration cho từng giai đoạn.

### 14.3. Expand → migrate → contract

Khi production dùng rolling deployment, phiên bản app cũ và mới có thể cùng chạy trên một database. Không đổi tên/drop column đang được Vn−1 dùng chỉ vì test Vn xanh.

~~~text
EXPAND   : thêm cột/bảng nullable hoặc tương thích app cũ
MIGRATE  : deploy code hỗ trợ hai dạng, backfill, đối chiếu dữ liệu
CONTRACT : loại cột/logic cũ sau khi không còn reader/writer cũ
~~~

Đường kiểm thử nên bao gồm **old app SQL trên expanded schema**, new app SQL trên historical rows và thời điểm được phép áp NOT NULL/drop. Data fixture trong từng bài test giúp tạo đúng các tình huống lịch sử mà không làm bẩn migration sản phẩm.

## 15. Flyway, Liquibase và việc quản lý lịch sử migration

### 15.1. Flyway versioned migration

Các migration dạng `V1__...sql`, `V2__...sql` là phần lịch sử triển khai. Sau khi đã chạy ở môi trường chung, sửa nội dung cũ thường khiến Flyway checksum validation báo khác biệt.

**Không dùng `flyway repair` hoặc tắt validation chỉ để một PR sửa test fixture được xanh.** Điều đó che lỗi thay đổi lịch sử schema. Nếu product change hợp lệ, tạo migration mới. Nếu test cần dữ liệu khác, sửa **fixture test** thuộc test resources/factory.

Repeatable migrations (`R__...sql`) có thể chạy lại khi checksum/nội dung thay đổi, nên cũng không nên dùng chúng làm nơi chứa seed data tùy ý cho từng test method. Reference data quản lý bằng repeatable migration (nếu lựa chọn này được chấp nhận trong dự án) phải idempotent và có semantics deployment rõ; không phụ thuộc vào thứ tự thực thi test.

### 15.2. Liquibase changeset

Liquibase dùng changelog/changeset với lịch sử và checksum trong `DATABASECHANGELOG`. Nguyên tắc tương tự:

- Changeset product thuộc deployment phải có lịch sử ổn định và được review.
- Các dữ liệu chỉ dành cho JUnit không nên nhét vào product changelog.
- Liquibase contexts/labels có thể chọn phạm vi chạy, nhưng **không phải hàng rào an toàn duy nhất** nếu artifact/config production có khả năng kích hoạt nhầm test contexts.
- Nếu phải có changelog riêng cho test schema setup, hãy cấu hình location/classpath rõ và xác minh production package/CI không vô tình đưa nó vào. Phương án đơn giản hơn thường là dùng product changelog thật và seed qua `@Sql`/JUnit.

### 15.3. Clean, baseline và reset

- `flyway clean` xóa đối tượng trong schemas được cấu hình và có thể làm mất dữ liệu. **Chỉ dùng với database disposable đã được xác minh sở hữu**, không dùng như mẹo reset cho DB shared hoặc production.
- `baseline` là cơ chế tiếp nhận lịch sử có sẵn, không phải cách bỏ qua migration lỗi.
- Trong integration test, tạo PostgreSQL container mới rồi migrate từ đầu thường minh bạch hơn việc clean một database dùng chung.
- Với rollback migration, không giả định mọi DDL/data backfill có thể đảo ngược tự động. Cần đánh giá an toàn triển khai và phương án khôi phục dữ liệu.

## 16. Chạy suite song song: seed theo owner, không theo tên “test chung”

Giả sử CI chạy hai jobs hoặc JUnit parallel classes dùng chung một PostgreSQL test instance. Nếu chúng cùng seed `SKU-TEST`, cùng customer `C-TEST` và cùng request key `REQ-001`:

- Một job có thể gặp duplicate primary/unique key.
- Test A đọc hoặc update stock do test B tạo.
- Cleanup A xóa fixture đang được B sử dụng.
- Outbox/Kafka publisher gửi event từ case khác khiến test assertion sai.
- Một method pass riêng nhưng thất bại khi suite đổi thứ tự.

**Giải pháp:** data ownership thể hiện trong ID/namespace.

~~~java
String runKey = "IT-" + UUID.randomUUID();
String sku = runKey + "-SKU";
String requestKey = runKey + "-REQ";

// Mọi fixture và assertion dùng sku/requestKey riêng.
// Cleanup dùng đúng hai khóa ấy, không xóa toàn bảng.
~~~

Nếu object ID do database tạo, đọc ID sau INSERT/SAVE; đừng hard-code ID bằng 1 hoặc giả định identity sequence rollback theo transaction.

| Resource | Cách cô lập | Không nên |
| --- | --- | --- |
| PostgreSQL rows | Unique SKU/request key/customer key của test | `DELETE FROM products` không có WHERE |
| Schema/database | DB hoặc schema riêng khi test phá cấu trúc | `flyway clean` DB dùng chung |
| Flyway schema history | Chạy một migration owner per disposable DB | Hai worker migrate cùng DB không có điều phối |
| Kafka event | `eventId`/topic/group ID riêng | Assert một message “bất kỳ” từ topic dùng chung |
| WireMock/HTTP stub | Stub riêng hoặc correlation header | Reset shared journal giữa request song song |
| Transaction | Mỗi test hiểu rõ commit/rollback | Dựa vào thread/transaction của method khác |
| CI teardown | Container disposable hoặc cleanup theo owner | Chỉ dựa vào `@AfterEach` khi runner có thể chết |

Một số test như migration upgrade hoặc concurrency của DDL **nên dùng DB/container riêng**, không cố đạt parallelism cực đại trên một database chia sẻ. Chạy nhanh là tốt, nhưng không đánh đổi isolation và khả năng chẩn đoán.

## 17. Kiểm tra “seed không lọt vào production” một cách cụ thể

Một bài kiểm tra thiết kế quan trọng là **assert dữ liệu test không có trước bước fixture setup**.

### 17.1. Smoke check schema sau migration và trước seed

Trên database disposable vừa chạy migrations:

~~~sql
SELECT COUNT(*) FROM products
WHERE sku LIKE 'IT-%';

SELECT COUNT(*) FROM orders
WHERE request_key LIKE 'IT-%';
~~~

Đối với ứng dụng không tự có data test, hai query này phải trả 0 **trước khi JUnit seed**. Nhưng nó không thay thế chính sách review: một migration có thể chứa dữ liệu giả không bắt đầu bằng `IT-` hoặc có thể làm mất dữ liệu thật mà query này không phát hiện.

### 17.2. Assert history không chứa test fixture migration

Kiểm tra source tree, cấu hình runtime hoặc Flyway metadata bằng công cụ build/CI phù hợp: version migrations trong production location phải chỉ chứa thay đổi sản phẩm. Đừng nghĩ test có thể chứng minh hoàn toàn việc “không có fixture” chỉ bằng một query.

Một chính sách review có thể yêu cầu:

1. PR thêm `V...sql`/changeset phải ghi rõ mục đích sản phẩm, tính tương thích và phương án upgrade.
2. PR thêm seed cho JUnit phải đặt dưới test resources hoặc helper test package.
3. CI chạy migration trên PostgreSQL container rỗng **trước khi seed**.
4. CI chạy các test hành vi với fixture do từng class/method sở hữu.
5. Khi build artifact, đảm bảo test resources không được đóng gói vào runtime sản phẩm ngoài chủ đích.

**Không sử dụng database URL production để xác minh quy tắc này.** Mọi test schema/seed phải có endpoint test riêng hoặc disposable container.

## 18. Khi fixture trở thành nguồn gây false positive

Một ví dụ thường gặp: test gọi API tạo đơn và assert có một row `orders`, nhưng migration đã seed sẵn `request_key='REQ-TEST'`.

~~~sql
-- Phản ví dụ assertion quá yếu:
SELECT COUNT(*) FROM orders;
-- Trả 1 từ migration: test vẫn "xanh" dù API không ghi row nào.
~~~

Cách tốt hơn:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE request_key = :test_owned_request_key;
~~~

Và cần test fixture **không được tạo sẵn row đầu ra** mang request key đó.

Tương tự, nếu chỉ kiểm tra HTTP response `201`, một mock controller có thể trả status mà không có transaction thật. Với integration test API → DB, kiểm tra:

- Dữ liệu **trước request** (chỉ fixture hợp lệ).
- Dữ liệu **sau request** theo đúng owner key.
- Tác dụng phụ được phép: order, stock, outbox, Kafka khi thuộc phạm vi.
- Tác dụng phụ **không được phép**: không có extra order, duplicate outbox, thông điệp gửi ngoài ý muốn.
- Với lỗi giữa transaction, kiểm tra rollback thật, không chỉ HTTP status.

Một fixture factory nên tạo state ban đầu tối thiểu, không tạo luôn expected output của service. Khi muốn test idempotency với row đã tồn tại, đó là một kịch bản đặc biệt và phải seed rõ ràng **chính row đã tồn tại** như precondition, chứ không sử dụng row vô tình từ migration.

## 19. Ma trận lỗi và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Test chạy local pass nhưng CI thiếu SKU | Dữ liệu seed nằm trong DB local, không thuộc fixture | Test tự tạo fixture trên DB mới |
| Production/staging xuất hiện `C-TEST` | Test data được đưa vào migration sản phẩm | Tách fixture khỏi migration; xử lý dữ liệu đã phát hành theo quy trình an toàn |
| Flyway báo checksum mismatch | Sửa versioned migration cũ để đổi test data | Khôi phục lịch sử migration, thêm migration mới nếu là product change |
| JPA mapping pass dù migration thiếu bảng | Hibernate `ddl-auto=create` tạo schema | Chạy migration thật, `validate`/`none` |
| Test HTTP không thấy fixture | Seed chưa commit ở transaction test | Commit setup trước khi gửi request |
| Dữ liệu HTTP còn sau test | Chỉ rollback JUnit method | Cleanup theo owner hoặc DB disposable |
| `@Sql` cùng key fail khi parallel | Shared static fixture trong DB chung | UUID/namespace riêng hoặc DB riêng |
| Cleanup xóa row test khác | `TRUNCATE`/`DELETE` không giới hạn | WHERE theo key riêng và đúng FK |
| Migration nâng cấp fail với dữ liệu cũ | Chỉ test fresh schema | Test upgrade từ Vn−1 với historical fixtures |
| Test lặp bị lỗi unique constraint | Teardown thiếu hoặc seed không idempotent | Fixture ID riêng, cleanup và lifecycle rõ |
| Outbox event xuất hiện trước test | Seed dùng business API tạo side effect | Setup qua layer phù hợp hoặc cô lập publisher |
| Test Kafka nhận nhầm message | Event ID/group/topic chung | Correlation ID riêng, consumer isolation |
| Spring context trỏ vào DB đã dừng | Cached context sống lâu hơn class container | Điều chỉnh context/container lifecycle |
| Prod migration có data nhưng test cố xóa | Nhầm product reference data với fixture | Ghi rõ owner, không cleanup reference catalog |
| Dùng H2 không thấy lỗi PostgreSQL | Dialect, DDL, JSONB/constraint khác | PostgreSQL Testcontainers |

### Cách truy nguyên khi CI fail

Trước tiên xác nhận **DB endpoint đúng container**, không phải database dev được cấu hình trong profile. Sau đó kiểm tra migration history và phiên bản mới nhất, xem fixture được chèn ở phase nào và transaction nào. Cuối cùng, dùng owner key để đối chiếu dữ liệu trước/sau action, log các ID không nhạy cảm, và kiểm tra worker nền còn xử lý hay không.

Không in toàn bộ `Environment`, JDBC URL chứa credential, dữ liệu user thực, Kafka payload có PII hoặc secrets vào CI log chỉ để debug fixture.

## 20. Bài tập thực hành: tách seed khỏi migration đang trộn lẫn

Một project đang có:

~~~text
src/main/resources/db/migration/
    V1__create_order_tables.sql
    V2__insert_demo_customer_and_sku.sql
    V3__add_outbox_table.sql
src/test/java/.../OrderApiIT.java
~~~

V2 vừa tạo trạng thái sản phẩm dùng chung, vừa thêm customer `CUSTOMER-TEST` và SKU `SKU-TEST` để JUnit sử dụng. `OrderApiIT` không tự tạo dữ liệu, chạy `POST /orders` và assert tổng số row `orders` lớn hơn 0. Pipeline chạy được một lúc nhưng thất bại khi 2 jobs song song cùng dọn dữ liệu.

### Yêu cầu

1. Phân loại từng lệnh trong V2: **product reference data** hay **test fixture**?
2. Nếu V2 **chưa được deploy**, hãy nêu cách sửa cấu trúc trước khi release mà không đưa test fixture vào artifact sản phẩm.
3. Nếu V2 **đã deploy**, vì sao không được âm thầm sửa nội dung file cũ? Cần kế hoạch xử lý dữ liệu giả đã có trong môi trường sản phẩm như thế nào?
4. Thiết kế `@Sql` fixture cho repository test và giải thích cơ chế rollback mặc định.
5. Thiết kế `@BeforeEach` với UUID + `@AfterEach` cleanup cho HTTP `RANDOM_PORT` test.
6. Đặt assertion theo `requestKey` thay vì `COUNT(*)` toàn bảng.
7. Dùng PostgreSQL Testcontainers kiểm tra schema mới và migration upgrade từ V2 lên V3.
8. Nếu có Kafka/outbox publisher, mô tả cách cô lập hoặc chờ side effect.
9. Đề xuất guard CI để product migration không vô tình chứa những row `IT-...`.
10. Thiết kế một case thất bại giữa ghi `orders` và `outbox_events`, chứng minh transaction rollback trên PostgreSQL thật.

### Gợi ý đáp án

| Vấn đề | Hướng giải |
| --- | --- |
| Trạng thái domain | Giữ trong migration sản phẩm nếu production cần mã ổn định |
| Customer/SKU giả | Dời sang test resources hoặc Java fixture factory |
| V2 chưa deploy | Có thể sửa PR trước khi chốt lịch sử triển khai, chạy fresh/upgrade tests |
| V2 đã deploy | Không viết lại V2; lập migration/cleanup có kiểm soát nếu cần sửa dữ liệu production |
| Repository test | `@Sql` vào test transaction, rollback sau method |
| HTTP integration | UUID riêng, seed commit, cleanup theo owner sau response |
| Assertions | `WHERE request_key = ?`, kiểm tra cả forbidden side effects |
| Migration test | Fresh DB và DB V2 chứa historical data được nâng lên V3 |
| Kafka/outbox | Publisher lifecycle kiểm soát, event ID riêng, assert broker khi thuộc scope |
| CI | Test trên DB container mới, kiểm tra tài nguyên được đóng gói và migration history |

**Câu hỏi suy luận:** một JUnit test dùng `@Sql` để chèn SKU nhưng cũng cấu hình `spring.jpa.hibernate.ddl-auto=create-drop` và tắt Flyway, có chứng minh migration PostgreSQL product chạy đúng chưa? **Không.** Nó mới chứng minh schema Hibernate tạo đáp ứng test đó. Muốn kiểm tra migration, phải chạy chính migration product và xác minh schema, ràng buộc, data changes theo phiên bản thật.

## 21. Checklist trước khi chấp nhận integration test migration và seed

- [ ] Mỗi product migration có mục tiêu schema/reference/backfill thật, không chứa fixture JUnit.
- [ ] Dữ liệu tham chiếu được phân biệt với dữ liệu test và dữ liệu output.
- [ ] Migration files đã deploy không bị sửa chỉ để sửa test.
- [ ] Fixture nằm ngoài Flyway/Liquibase production locations.
- [ ] `@Sql` hoặc Java fixture setup được test gọi tường minh với lifecycle rõ.
- [ ] PostgreSQL Testcontainers dùng JDBC URL/port runtime, không hard-code endpoint.
- [ ] Flyway/Liquibase thực sự chạy migrations của sản phẩm trước fixture.
- [ ] JPA không tự tạo schema để che thiếu sót migration khi mục tiêu là migration test.
- [ ] Có test migration từ DB sạch, schema history và reference data.
- [ ] Có test nâng cấp từ schema/dữ liệu cũ cho thay đổi có rủi ro.
- [ ] Fixture tạo precondition tối thiểu, không tự tạo expected business output.
- [ ] Với repository slice, rollback và các trường hợp `@Commit` được hiểu rõ.
- [ ] Với HTTP `RANDOM_PORT`, fixture đã commit; rollback test method không được dùng thay cleanup server.
- [ ] Cleanup theo khóa owner, đúng thứ tự FK; không xóa data reference sản phẩm.
- [ ] Test chạy riêng, lặp lại và trong suite không phụ thuộc thứ tự method.
- [ ] Parallel tests có ID namespace riêng; không tranh fixture/truncate chung.
- [ ] Kafka/outbox/HTTP stub được cô lập hoặc có lifecycle chờ xử lý rõ.
- [ ] Không gọi production endpoint hoặc nhập test credentials vào repository.
- [ ] CI không in token, password hay dữ liệu cá nhân vào log.
- [ ] Khi lỗi teardown hoặc container chết, pipeline không báo xanh giả.
- [ ] Các test quan trọng assert DB sau commit, rollback và side effect, không chỉ HTTP status.
- [ ] Không áp `flyway clean`, `baseline` hoặc `repair` thiếu kiểm soát vào DB dùng chung.
- [ ] Kế hoạch expand–migrate–contract và tương thích old/new application được xét khi schema đổi.

**Nguyên tắc cốt lõi:** migration sản phẩm xác định **cấu trúc và dữ liệu bắt buộc của môi trường triển khai**; test seed xác định **đầu vào ngắn hạn, có chủ sở hữu của từng phép kiểm thử**. Chúng có thể cùng chạy trên PostgreSQL Testcontainers, nhưng phải khác nguồn, thời điểm áp dụng, cách version và cách cleanup. Khi giữ ranh giới đó rõ ràng, JUnit/Spring TestContext có thể xác minh cả schema thật, transaction, outbox và dữ liệu đầu ra mà không khiến production bị nhiễm fixture hay CI phụ thuộc trạng thái ngẫu nhiên.
