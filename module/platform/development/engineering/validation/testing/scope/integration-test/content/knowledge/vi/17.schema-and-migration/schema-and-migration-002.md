# Kiểm tra chuỗi migration với Flyway hoặc Liquibase

> **Chương:** Schema và migration  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và dependency bên ngoài. Nội dung sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng bộ test tái lập được trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao phải kiểm tra **cả chuỗi migration từ phiên bản đầu đến hiện tại** và đường **nâng cấp từ schema cũ có dữ liệu**, thay vì chỉ xác minh bảng cuối cùng tồn tại.
2. Phân biệt migration **versioned**, **repeatable**, bảng lịch sử, checksum, thứ tự chạy và cơ chế khóa của Flyway hoặc Liquibase.
3. Thiết kế một chuỗi PostgreSQL `V1 → V2 → V3`, trong đó mỗi bước có tiền điều kiện, thay đổi schema và bằng chứng kiểm chứng riêng.
4. Viết integration test JUnit + PostgreSQL Testcontainers cho cả **fresh install** và **staged upgrade**, với dữ liệu thật được ghi ở phiên bản cũ rồi tiếp tục dùng được sau nâng cấp.
5. Kiểm tra migration chạy đúng lúc khởi động Spring Boot, trước khi API/service/repository xử lý request; tránh để Hibernate tự tạo schema và che lỗi thiếu migration.
6. Phân biệt **migration history hợp lệ**, **schema thực tế đúng**, **dữ liệu được bảo toàn** và **hành vi nghiệp vụ đúng**; mỗi mức cần assertion riêng.
7. Nhận diện checksum mismatch, missing/out-of-order migration, lỗi constraint với dữ liệu cũ, partial failure, đồng thời nhiều instance và những điều không nên tự động sửa trên CI.
8. Đề xuất cách kiểm tra đường nâng cấp an toàn với Liquibase, transaction, rollback/recovery và thay đổi expand–migrate–contract.

## 1. Vì sao chỉ nhìn schema cuối cùng là chưa đủ?

Hãy tưởng tượng `Order API` được phát triển qua ba lần thay đổi:

```text
V1: Tạo customers và orders
V2: Thêm currency, CHECK(quantity > 0), index
V3: Tạo outbox_events để phát OrderCreated tới Kafka
```

Nếu một developer tự tạo bảng `orders` bằng tay để chạy test, ứng dụng có thể hoạt động dù `V1` bị thiếu. Nếu Hibernate tự `ddl-auto=update` khi khởi động, nó có thể thêm `currency` và che lỗi thiếu `V2`. Nếu test chỉ hỏi bảng `outbox_events` tồn tại, nó không phát hiện trường hợp bảng được tạo bằng migration sai lịch sử hoặc dữ liệu cũ bị mất khi nâng cấp.

**Kiểm tra chuỗi migration** trả lời những câu hỏi rộng hơn:

- Từ **database trống**, công cụ có chạy đúng thứ tự tất cả các thay đổi bắt buộc?
- Từ **database đang ở version cũ**, việc nâng cấp có giữ nguyên dữ liệu có ý nghĩa?
- Lịch sử có ghi đúng version, checksum và trạng thái thành công, hay chỉ vô tình có bảng đúng tên?
- Migration có tạo đủ constraint/index/foreign key chứ không chỉ một subset các cột?
- Khởi động lại ứng dụng hoặc gọi migrate lần nữa có **không áp dụng lại sai** các versioned changes?
- Khi bước nâng cấp lỗi, hệ thống có dừng an toàn và báo chính xác nguyên nhân?
- Sau migration, API/service/repository có thực sự đọc/ghi đúng schema và commit đúng nghiệp vụ?

Một hệ thống có thể có **schema cuối cùng nhìn giống nhau** nhưng đã đi qua lịch sử dữ liệu khác, làm mất dữ liệu hoặc bỏ qua một bước backfill quan trọng. Vì vậy không thể thay migration-chain test bằng một câu `SELECT COUNT(*) FROM information_schema.tables`.

## 2. Phân biệt những khái niệm nền tảng

### 2.1. Versioned migration

Một migration được đánh số phiên bản, ví dụ Flyway:

```text
src/main/resources/db/migration/
├── V1__create_customers_and_orders.sql
├── V2__add_currency_and_quantity_check.sql
└── V3__create_outbox_events.sql
```

Các phiên bản được công cụ sắp xếp theo **version ordering**, không nên dựa vào thứ tự trả về của filesystem. Sau khi một migration versioned đã được triển khai thành công ở môi trường dùng chung, nội dung của nó nên được coi là **bất biến**. Khi cần thay đổi thêm, tạo migration mới.

### 2.2. Repeatable migration

Flyway còn hỗ trợ script repeatable, thường có tên như:

```text
R__refresh_order_summary_view.sql
```

Một repeatable migration có thể được áp dụng lại khi **checksum nội dung thay đổi**, phù hợp cho một số view/function hoặc đối tượng có thể tái tạo an toàn. Nó khác versioned migration:

| Thuộc tính | Versioned | Repeatable |
| --- | --- | --- |
| Định danh | Version xác định như `1`, `2`, `3` | Description/name và nội dung script |
| Thời điểm áp dụng thông thường | Một lần cho mỗi version trong lịch sử | Khi chưa có hoặc nội dung thay đổi theo cơ chế công cụ |
| Thứ tự | Theo version | Theo quy tắc repeatable, thông thường sau pending versioned |
| Phù hợp | Thêm cột, chuyển dữ liệu, constraint, index, bảng | View/function có thể replace; một số dữ liệu tham chiếu có kiểm soát |
| Rủi ro | Sửa script cũ gây checksum mismatch | Viết script không idempotent có thể gây sai khi chạy lại |

Một `R__...` **không phải** giải pháp cho backfill dữ liệu nghiệp vụ một lần. Nếu mỗi lần chạy lại script làm tăng balance hoặc nhân đôi dữ liệu, repeatable có thể phá hủy trạng thái.

### 2.3. Migration history

Với Flyway mặc định trên PostgreSQL, lịch sử thường nằm trong bảng `flyway_schema_history`. Các cột như `installed_rank`, `version`, `description`, `type`, `script`, `checksum` và `success` giúp công cụ phát hiện thay đổi, thứ tự và lỗi.

Với Liquibase, bảng lịch sử mặc định là `DATABASECHANGELOG`, và `DATABASECHANGELOGLOCK` hỗ trợ điều phối các lần cập nhật. Liquibase định danh changeSet theo tổ hợp các thuộc tính như `id`, `author` và vị trí changelog; cấu hình có thể ảnh hưởng đến định danh này.

Không được coi bảng lịch sử là **bằng chứng duy nhất**: nó cho thấy công cụ đã ghi nhận thay đổi, nhưng không thay thế việc quan sát schema, dữ liệu và hành vi ứng dụng. Schema có thể bị sửa tay sau khi migration chạy.

### 2.4. Validate, migrate, baseline, repair, rollback

| Hoạt động | Mục đích | Rủi ro khi lạm dụng |
| --- | --- | --- |
| `migrate` / Liquibase `update` | Áp dụng thay đổi còn thiếu | Có thể fail hoặc tác động dữ liệu thật |
| `validate` | So khớp lịch sử, script/checksum và trạng thái theo công cụ | Không chứng minh mọi invariant nghiệp vụ |
| Baseline | Ghi nhận điểm bắt đầu cho database đã có schema trước khi đưa migration tool vào quản lý | Có thể che thiếu lịch sử nếu tự baseline database trống/sai version |
| Flyway `repair` | Sửa metadata lịch sử trong tình huống được phân tích | Có thể che checksum mismatch do sửa migration đã phát hành |
| Liquibase rollback | Hoàn tác changeSet theo khả năng/cấu hình rollback | Không phải mọi thay đổi hoặc dữ liệu có thể đảo ngược an toàn |
| Flyway `clean` / xóa schema | Xóa đối tượng schema thuộc phạm vi công cụ | Nguy hiểm với dữ liệu dùng chung/production; không dùng như fixture cleanup |

**Nguyên tắc:** CI phải **phát hiện và báo lỗi** nếu lịch sử sai. Không tự chạy `repair`, `clean`, `clearCheckSums` hoặc baseline để làm build “xanh” khi chưa xác định nguyên nhân.

## 3. Sơ đồ các mức bằng chứng của migration-chain test

```mermaid
flowchart TD
    A["PostgreSQL mới từ Testcontainers"] --> B["Run V1"]
    B --> C["Kiểm tra bảng V1 và history"]
    C --> D["Seed dữ liệu hợp lệ theo schema V1"]
    D --> E["Run pending V2 + V3"]
    E --> F{"Upgrade thành công?"}
    F -->|"Không"| G["FAIL: kiểm tra dữ liệu cũ,<br/>script, transaction, checksum"]
    F -->|"Có"| H["Kiểm tra history, constraint,<br/>index, foreign key, dữ liệu giữ nguyên"]
    H --> I["Gọi migrate lần nữa"]
    I --> J["Xác nhận versioned scripts<br/>không áp dụng lại"]
    J --> K["Khởi chạy ứng dụng<br/>với schema mới"]
    K --> L["API/service/DB integration assertions"]
```

Có **hai loại test bổ sung**:

- **Fresh install:** tạo database mới, chạy **toàn bộ** migration của commit hiện tại, rồi chạy service/API.
- **Upgrade:** dựng **phiên bản lịch sử cũ**, tạo dữ liệu đại diện, chạy những migration mới và kiểm chứng kết quả.

Một bài fresh-install test không bắt được mọi lỗi dữ liệu cũ. Ngược lại, một bài upgrade chỉ từ V2 lên V3 chưa chứng minh được môi trường mới có thể chạy trọn chuỗi từ V1.

## 4. Thiết kế chuỗi migration V1 → V2 → V3

### 4.1. Hợp đồng nghiệp vụ mẫu

Giả sử Order API quản lý:

- Customer có `id` và `email` duy nhất.
- Order có `request_id` duy nhất để hỗ trợ idempotency, `quantity` và `total_minor`.
- V2 thêm `currency` với chính sách sản phẩm hiện hành **chỉ bán USD**, bổ sung kiểm tra `quantity > 0` và index để truy vấn.
- V3 bổ sung `outbox_events` cho ý định phát `OrderCreated` đến Kafka.

**Giới hạn mô hình:** Đây là một ví dụ đơn giản, chưa mô tả catalog, promotion, tax, inventory, multi-currency, order items hoặc cơ chế giữ hàng thực tế. Khi sử dụng trong dự án, migration phải phản ánh nghiệp vụ/schema thật.

### 4.2. V1 — tạo dữ liệu gốc

File `db/migration/V1__create_customers_and_orders.sql`:

```sql
CREATE TABLE customers (
    id    UUID PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE orders (
    id          UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    customer_id UUID NOT NULL REFERENCES customers(id),
    quantity    INTEGER NOT NULL,
    total_minor BIGINT NOT NULL,
    status      VARCHAR(30) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Sau V1:

- `customers` và `orders` phải tồn tại.
- Foreign key của `orders.customer_id` phải tham chiếu khách hàng thật.
- `orders.request_id` phải duy nhất.
- Chưa có `orders.currency`, chưa có constraint `quantity > 0` và chưa có `outbox_events`.

Điều kiện cuối là hữu ích để xác định **bước V2/V3 có thực sự mang thay đổi**, thay vì schema đã bị tạo sẵn trước khi migration.

### 4.3. V2 — mở rộng schema và ràng buộc

File `db/migration/V2__add_currency_and_quantity_check.sql`:

```sql
ALTER TABLE orders
    ADD COLUMN currency CHAR(3) NOT NULL DEFAULT 'USD';

ALTER TABLE orders
    ADD CONSTRAINT ck_orders_quantity_positive
    CHECK (quantity > 0);

CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at);
```

Bài test cần xác minh:

1. Các row đã tồn tại từ V1 có `currency='USD'` theo chính sách **giả định**.
2. `quantity=0`/`quantity<0` bị PostgreSQL từ chối.
3. Index `ix_orders_customer_created` tồn tại trong catalog.
4. Không có customer/order cũ nào bị mất hoặc đổi sai request ID.

**Quan trọng:** Default USD chỉ an toàn vì ví dụ giả định mọi đơn cũ đều dùng USD. Nếu dữ liệu cũ có nhiều loại tiền, thêm default như trên có thể **làm sai ý nghĩa nghiệp vụ** dù migration chạy thành công. Khi đó cần backfill dựa trên dữ liệu authoritative hoặc một quy trình chuyển đổi khác.

V2 cũng có thể **thất bại với dữ liệu cũ** nếu một order V1 có `quantity=0`. Đây là lý do phải thử đường nâng cấp với fixture đại diện, không chỉ chạy trên database trống.

### 4.4. V3 — ghi outbox cùng đơn hàng

File `db/migration/V3__create_outbox_events.sql`:

```sql
CREATE TABLE outbox_events (
    event_id    UUID PRIMARY KEY,
    order_id    UUID NOT NULL REFERENCES orders(id),
    event_type  VARCHAR(120) NOT NULL,
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_outbox_order
    ON outbox_events(order_id);
```

V3 tạo nơi lưu **ý định phát sự kiện**. Sau đó service phải ghi `orders` và `outbox_events` trong cùng transaction khi contract yêu cầu atomicity. Có bảng outbox **không có nghĩa** Kafka broker đã nhận sự kiện hoặc consumer đã xử lý.

### 4.5. Chọn fixture nâng cấp đúng mục đích

Để kiểm tra V1 → V3, test nên seed khi **chỉ V1 được áp dụng**:

```text
customer.id = một UUID riêng
customer.email = it-{UUID}@example.test
order.id = một UUID riêng
order.request_id = một UUID riêng
order.quantity = 2
order.total_minor = 3000
order.status = CREATED
```

Dữ liệu này hợp lệ theo V1 **và** hợp lệ với ràng buộc V2. Vì vậy nếu upgrade thất bại, ta có thể tập trung vào migration code/tool/config thay vì một fixture cố ý vi phạm rule mới.

Bên cạnh đường happy path, nên có **test upgrade âm riêng** seed `quantity=0` ở V1 để xác minh migration phát hiện dữ liệu cũ không tương thích và ứng dụng không lặng lẽ bỏ qua lỗi. Hai case này không nên chia sẻ cùng database vì sau lỗi DDL, trạng thái transaction/history có thể cần xử lý riêng.

## 5. Flyway: kiểm tra chuỗi theo từng giai đoạn với Testcontainers

### 5.1. Vì sao test này không dùng Spring Boot auto-migrate?

Để quan sát riêng trạng thái **sau V1 nhưng trước V2**, cần kiểm soát trực tiếp thời điểm Flyway chạy. Nếu dùng `@SpringBootTest` mặc định với Flyway auto-configuration, Spring Boot thường chạy **tất cả migration đang pending trước khi test method bắt đầu**. Khi đó ta không còn điểm thuận tiện để seed dữ liệu theo cấu trúc V1.

Vì vậy, test **staged upgrade** dưới đây là JUnit + Testcontainers + Flyway API **không khởi động Spring Boot application context**. Một test `@SpringBootTest` riêng ở phần sau sẽ chứng minh ứng dụng thực sự auto-migrate và xử lý API.

### 5.2. Dependencies và cấu hình giả định

Dự án Spring Boot/Gradle có thể dùng:

```kotlin
dependencies {
    implementation("org.flywaydb:flyway-core")
    // Với nhiều phiên bản Flyway hiện đại, PostgreSQL cần module này.
    implementation("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Các phiên bản dependency cần được quản lý đồng bộ bằng BOM/dependency management của dự án. Module `flyway-database-postgresql` và API có thể khác tùy phiên bản Flyway; kiểm tra bộ version được dự án hỗ trợ. Bài học không chạy build hoặc tạo những file SQL này trên hệ thống; đây là **các ví dụ nội dung để áp dụng vào project**.

### 5.3. Lớp test thực hành

Đây là cấu trúc một test end-to-end cho **chuỗi migration tại database**, gồm:

- Tạo PostgreSQL trống.
- Chỉ chạy V1.
- Chèn dữ liệu cũ và xác nhận.
- Chạy các migration pending lên version mới nhất.
- Kiểm tra dữ liệu được bảo toàn, constraint mới hoạt động, lịch sử đầy đủ.
- Chạy migrate lần nữa và xác minh không tái áp dụng versioned changes.

```java
import java.util.List;
import java.util.UUID;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
class OrderMigrationChainIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void upgradesFromV1ToLatestWithoutLosingOldOrders() {
        var dataSource = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
        var jdbc = new JdbcTemplate(dataSource);

        // BƯỚC 1: chỉ áp dụng migration version 1.
        Flyway v1 = Flyway.configure()
                .dataSource(dataSource)
                .locations("classpath:db/migration")
                .target("1")
                .load();

        v1.migrate();

        List<String> firstVersions = jdbc.queryForList("""
                SELECT version
                FROM flyway_schema_history
                WHERE success = TRUE AND version IS NOT NULL
                ORDER BY installed_rank
                """, String.class);
        assertThat(firstVersions).containsExactly("1");

        Integer oldTables = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name IN ('customers', 'orders')
                """, Integer.class);
        assertThat(oldTables).isEqualTo(2);

        // BƯỚC 2: seed dữ liệu theo schema V1. JdbcTemplate ở đây
        // không nằm trong test transaction, các INSERT được commit.
        UUID customerId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        String email = "it-" + customerId + "@example.test";

        jdbc.update("""
                INSERT INTO customers(id, email) VALUES (?, ?)
                """, customerId, email);
        jdbc.update("""
                INSERT INTO orders(
                    id, request_id, customer_id,
                    quantity, total_minor, status)
                VALUES (?, ?, ?, 2, 3000, 'CREATED')
                """, orderId, requestId, customerId);

        Integer beforeUpgrade = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM orders WHERE id = ? AND request_id = ?
                """, Integer.class, orderId, requestId);
        assertThat(beforeUpgrade).isEqualTo(1);

        // BƯỚC 3: nâng cấp bằng CHÍNH các migration còn lại.
        Flyway latest = Flyway.configure()
                .dataSource(dataSource)
                .locations("classpath:db/migration")
                .load();

        latest.migrate();
        latest.validate();

        // BƯỚC 4: lịch sử đầy đủ và đúng thứ tự.
        List<String> versions = jdbc.queryForList("""
                SELECT version
                FROM flyway_schema_history
                WHERE success = TRUE AND version IS NOT NULL
                ORDER BY installed_rank
                """, String.class);
        assertThat(versions).containsExactly("1", "2", "3");

        // BƯỚC 5: dữ liệu từ V1 còn nguyên, currency được backfill
        // theo contract cụ thể của ví dụ (đơn cũ đều là USD).
        var stored = jdbc.queryForMap("""
                SELECT request_id, customer_id, quantity,
                       total_minor, currency, status
                FROM orders WHERE id = ?
                """, orderId);

        assertThat(stored.get("request_id")).isEqualTo(requestId);
        assertThat(stored.get("customer_id")).isEqualTo(customerId);
        assertThat(((Number) stored.get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(((Number) stored.get("total_minor")).longValue())
                .isEqualTo(3000L);
        assertThat(stored.get("currency").toString().trim())
                .isEqualTo("USD");
        assertThat(stored.get("status")).isEqualTo("CREATED");

        // BƯỚC 6: kiểm tra constraint mới bằng thao tác PostgreSQL.
        assertThatThrownBy(() -> jdbc.update("""
                INSERT INTO orders(
                    id, request_id, customer_id,
                    quantity, total_minor, status)
                VALUES (?, ?, ?, 0, 100, 'CREATED')
                """, UUID.randomUUID(), UUID.randomUUID(), customerId))
            .isInstanceOf(DataIntegrityViolationException.class);

        // BƯỚC 7: V3 thật sự tạo outbox_events.
        Integer outboxTable = jdbc.queryForObject("""
                SELECT COUNT(*) FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'outbox_events'
                """, Integer.class);
        assertThat(outboxTable).isEqualTo(1);

        // BƯỚC 8: gọi migrate lần nữa không được cài lại
        // versioned scripts hay làm mất dữ liệu.
        latest.migrate();

        List<String> versionsAfterSecondRun = jdbc.queryForList("""
                SELECT version
                FROM flyway_schema_history
                WHERE success = TRUE AND version IS NOT NULL
                ORDER BY installed_rank
                """, String.class);
        assertThat(versionsAfterSecondRun)
                .containsExactly("1", "2", "3");

        Integer preserved = jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders
                WHERE id = ? AND request_id = ?
                """, Integer.class, orderId, requestId);
        assertThat(preserved).isEqualTo(1);
    }
}
```

### 5.4. Vì sao bài test có nhiều assertion?

- `firstVersions` bảo đảm **đã thật sự dừng ở V1** trước khi seed, không vô tình chạy V2/V3 quá sớm.
- `beforeUpgrade` là bằng chứng fixture cũ tồn tại **trước** khi nâng cấp.
- `latest.migrate()` áp dụng các script còn thiếu từ **cùng classpath** mà ứng dụng dùng; không dựng bảng mới thủ công.
- `latest.validate()` kiểm tra tương thích giữa lịch sử và migration resources theo công cụ.
- `versions` kiểm tra version theo thứ tự; nếu source được thêm version mới, expected cần được cập nhật có chủ đích.
- Query row sau upgrade chứng minh dữ liệu V1 **không biến mất**, đồng thời V2 đã backfill currency theo policy.
- Negative constraint test chứng minh PostgreSQL **thực thi** quy tắc mới, không chỉ có tên migration trong history.
- `outboxTable` xác minh cấu trúc V3.
- `latest.migrate()` lần hai phải không tạo lại versioned changes hoặc xóa row cũ.

**Điều chưa chứng minh:** API/controller chạy đúng, service ghi outbox cùng order trong một transaction, Kafka nhận event, hoặc upgrade chạy được với **mọi** dữ liệu cũ từng tồn tại. Đây là phần việc của các bài test bổ sung.

### 5.5. Điều kiện để ví dụ chạy được

- Test classpath chứa chính xác các script `V1`, `V2`, `V3` được liệt kê trong bài. Nếu còn các migration versioned khác, phải điều chỉnh expected versions.
- Script cũ V1 tạo bảng `public` và không có database object ngoài phạm vi. Nếu schema được cấu hình khác, phải kiểm tra `current_schema()`/Flyway `schemas` thay vì hardcode `public`.
- Ví dụ **không đặt repeatable migration** vào bộ ba script đang thử. Nếu project có `R__...`, repeatable có thể chạy theo lịch riêng khi Flyway migrate; cần tính đến chúng trong setup/validation và không assert tổng số history row bằng đúng ba.
- Test có PostgreSQL container riêng và không dùng `@Transactional` trên JUnit method. Không đưa thao tác migration/truncate vào DB chia sẻ với các test khác.
- Mã status, tên cột, policy USD và kiểu dữ liệu là của **schema ví dụ**, không tự động trùng ứng dụng thật.

## 6. Test fresh install qua Spring Boot: migration phải chạy trước API

Bài staged test trên kiểm chứng chuỗi SQL và dữ liệu upgrade. Để khẳng định **ứng dụng thật** sử dụng chính các migration đó, cần một bài test riêng khởi động Spring Boot với database mới.

### 6.1. Profile integration

Ví dụ `application-integration.yml`:

```yaml
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
  sql:
    init:
      mode: never
```

Ở đây:

- Flyway là **nguồn tạo/thay đổi schema**.
- Nếu ứng dụng dùng Hibernate/JPA, `ddl-auto=validate` kiểm tra một phần mapping nhưng không tự thêm bảng/cột. Nếu ứng dụng chỉ dùng JDBC, thuộc tính JPA không có ý nghĩa và có thể bỏ.
- Không dùng `schema.sql` hoặc Hibernate `create/update` để che thiếu migration.
- Nếu migration đi qua một datasource riêng với user khác, cần kiểm soát **cùng schema/connection target**; API repository không được trỏ sang database khác.

### 6.2. JUnit test HTTP → DB sau migration

Giả sử ứng dụng có `POST /orders` nhận `customerId`, `requestId`, `quantity`. Khi thành công:

- Service tính `total_minor` theo price policy minh họa và lưu một order.
- Service lưu một outbox event `OrderCreated` cùng transaction.
- API trả HTTP `201 Created` sau khi transaction DB đã commit.
- Schema được tạo qua ba script Flyway mẫu.

```java
import java.util.Map;
import java.util.UUID;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderApiAfterMigrationIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired Flyway flyway;
    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    @Test
    void servesOrdersAgainstMigratedFreshDatabase() {
        // Bảo đảm application context đã dùng Flyway.
        flyway.validate();
        Integer successful = jdbc.queryForObject("""
                SELECT COUNT(*) FROM flyway_schema_history
                WHERE version IN ('1','2','3') AND success = TRUE
                """, Integer.class);
        assertThat(successful).isEqualTo(3);

        UUID customerId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        jdbc.update("""
                INSERT INTO customers(id, email)
                VALUES (?, ?)
                """, customerId, "it-" + customerId + "@example.test");

        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("customerId", customerId.toString(),
                           "requestId", requestId.toString(),
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);

            Integer orderRows = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM orders
                    WHERE customer_id = ? AND request_id = ?
                      AND quantity = 2 AND currency = 'USD'
                    """, Integer.class, customerId, requestId);
            assertThat(orderRows).isEqualTo(1);

            Integer eventRows = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM outbox_events e
                    JOIN orders o ON o.id = e.order_id
                    WHERE o.request_id = ?
                      AND e.event_type = 'OrderCreated'
                    """, Integer.class, requestId);
            assertThat(eventRows).isEqualTo(1);
        } finally {
            // Chỉ xóa dữ liệu do test sở hữu theo thứ tự FK.
            jdbc.update("""
                    DELETE FROM outbox_events WHERE order_id IN
                    (SELECT id FROM orders WHERE request_id = ?)
                    """, requestId);
            jdbc.update("DELETE FROM orders WHERE request_id = ?",
                    requestId);
            jdbc.update("DELETE FROM customers WHERE id = ?",
                    customerId);
        }
    }
}
```

**Mẫu cần ứng dụng phù hợp:** Controller, service, transaction, migration, security, mã tính tiền và outbox writer không được cung cấp bởi JUnit; phải là implementation của project. Nếu service trả trước commit hoặc xử lý async, expected timing phải được thiết kế lại, ví dụ 202 + polling.

### 6.3. Những bằng chứng riêng của bài API

1. Spring Boot kết nối vào PostgreSQL Testcontainers mới.
2. Flyway đã áp dụng đúng các version **trước khi context/API được dùng**.
3. API HTTP và business service thực hoạt động trên schema do migration tạo.
4. Order và outbox được lưu thành công, có thể đọc từ JDBC **sau response**.
5. Cleanup giữ nguyên ownership theo customer/request ID.

Tuy nhiên, một row outbox mới chỉ chứng minh **ý định phát event đã commit**, không chứng minh Kafka broker hoặc consumer đã nhận. Nếu mục tiêu integration bao gồm messaging, cần bài Kafka Testcontainers/relay/consumer riêng và assert downstream với deadline.

### 6.4. Transaction của JUnit không phải transaction của HTTP server

Với `RANDOM_PORT`, HTTP request được server xử lý trong thread và transaction riêng. `@Transactional` trên test JUnit **không tự rollback** thao tác server đã commit.

Vì vậy ví dụ không gắn `@Transactional` cho JUnit method, seed customer bằng JDBC đã commit trước HTTP request và cleanup trong `finally`. Nếu seed fixture trong một transaction chưa commit rồi gửi HTTP, server có thể không nhìn thấy customer theo isolation mặc định.

## 7. Liquibase: kiểm tra cùng ý tưởng bằng changeSet/changelog

Flyway và Liquibase đều có thể quản lý thứ tự schema changes, nhưng cách định danh/lưu lịch sử khác. Không chạy cả hai tool cùng sở hữu **một tập bảng** nếu không có kiến trúc ownership rõ.

### 7.1. Ví dụ Liquibase changelog

Thay vì tên file `V1__...`, Liquibase có thể dùng master changelog bao gồm các changeSet được chia file:

```yaml
databaseChangeLog:
  - include:
      file: db/changelog/001-create-customers-and-orders.yaml
  - include:
      file: db/changelog/002-add-currency-and-constraints.yaml
  - include:
      file: db/changelog/003-create-outbox.yaml
```

Một changeSet minh họa cho V2:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-currency"
      author: "platform-team"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: currency
                  type: char(3)
                  defaultValue: USD
                  constraints:
                    nullable: false
        - addCheckConstraint:
            tableName: orders
            constraintName: ck_orders_quantity_positive
            checkConstraint: "quantity > 0"
```

**Lưu ý tính tương thích:** Bộ change type Liquibase hỗ trợ cụ thể có thể phụ thuộc edition, version và database; `addCheckConstraint` không có sẵn giống nhau ở mọi bản Liquibase. Khi dùng bản không hỗ trợ, có thể tạo check constraint bằng change type SQL phù hợp với PostgreSQL. Mẫu YAML này **minh họa cấu trúc**, không phải cam kết chạy trên mọi Liquibase edition.

Một phương án dùng SQL trong changeSet:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-check"
      author: "platform-team"
      changes:
        - sql:
            sql: |
              ALTER TABLE orders
              ADD CONSTRAINT ck_orders_quantity_positive
              CHECK (quantity > 0);
```

Hai ví dụ V2 ở trên là **phương án thay thế**, không được áp dụng cả hai vào cùng schema vì sẽ tạo constraint trùng tên.

### 7.2. Lịch sử và cách nhận diện

Liquibase ghi metadata changeSet đã chạy vào `DATABASECHANGELOG`, với các field như `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `ORDEREXECUTED`, `MD5SUM` và `EXECTYPE` tùy version/DB. `DATABASECHANGELOGLOCK` hỗ trợ khóa để tránh nhiều process cùng sửa schema.

Một bài test có thể:

- Chạy changelog trên PostgreSQL mới và kiểm tra số changeSet được áp dụng theo ID/author/file.
- Seed dữ liệu ở phiên bản cũ, rồi chạy changelog mới và kiểm tra dữ liệu còn nguyên.
- Validate/đối chiếu changeSet/checksum.
- Kiểm tra schema thực bằng `information_schema` hoặc PostgreSQL catalog.
- Khởi động Spring Boot + Liquibase và test API sau migration.

Đừng chỉ assert số dòng trong `DATABASECHANGELOG` bằng một số cứng nếu dự án còn context/label, changeSet có `runOnChange` hoặc các callback. Điều quan trọng là **các changeSet bắt buộc đã chạy chính xác và không có lỗi**.

### 7.3. `runOnChange` và `runAlways` không tương đương versioned migration

Liquibase có các tùy chọn như `runOnChange` hoặc `runAlways`. Chúng hữu ích trong những tình huống cụ thể, nhưng có thể khiến changeSet chạy lại. Không dùng chúng cho một backfill có tác dụng không idempotent rồi giả định nó giống một versioned migration chạy đúng một lần.

**Quyết định quan trọng hơn công cụ:** mỗi schema object/dữ liệu cần được thay đổi theo lịch sử minh bạch, có phương án kiểm tra từ bản cũ và có chủ sở hữu rõ.

## 8. Fresh install và upgrade cần những bộ dữ liệu khác nhau

### 8.1. Fresh install test

```text
PostgreSQL sạch
  -> migration V1, V2, V3
  -> schema hiện tại
  -> Spring Boot context + HTTP API
  -> kiểm tra response, DB và outbox
```

Phù hợp chạy ở mọi pull request vì phát hiện migration thiếu, SQL syntax sai, dependency không được khai báo hoặc cấu hình Flyway/Liquibase không hoạt động trên engine thật.

### 8.2. Upgrade test

```text
PostgreSQL sạch
  -> migration đến version cũ (V1)
  -> tạo dữ liệu representative theo schema cũ
  -> apply pending V2/V3
  -> kiểm tra dữ liệu cũ, constraint, index và API mới
```

Phù hợp khi thay đổi schema có tác động đến row cũ, default, backfill, nullable, unique, foreign key, enum hoặc kiểu dữ liệu.

### 8.3. Không chỉ thử duy nhất phiên bản cũ gần nhất

Nếu production đang có nhiều deployment version, có thể cần ma trận:

| Xuất phát | Đích | Mục tiêu |
| --- | --- | --- |
| Database trống | V3 | Fresh install |
| V1 có dữ liệu hợp lệ | V3 | Đi qua V2+V3, bảo toàn dữ liệu |
| V2 có dữ liệu thực tế | V3 | Nâng cấp gần nhất |
| V1 có dữ liệu vi phạm rule V2 | V3 | Fail có chẩn đoán hoặc backfill theo kế hoạch |
| V2 có data volume lớn | V3 | Kiểm soát lock, duration và backfill hiệu năng |
| V2 trong rolling deployment | V3 với app cũ/new | Tính tương thích giữa code và schema trong rollout |

Không cần chạy mọi đường mỗi lần commit nếu quá đắt. Có thể chạy **fresh install** trong PR và chạy **upgrade matrix** có rủi ro cao theo pipeline chuyên biệt; nhưng đừng bỏ qua path đang tồn tại trong production.

### 8.4. Expand–migrate–contract

Với rolling deployment, migration cần tương thích tạm thời với nhiều version ứng dụng:

```text
EXPAND:
  Thêm cột/bảng nullable hoặc cấu trúc mới, chưa phá code cũ.

MIGRATE:
  Backfill/chuyển đọc-ghi, xác minh dữ liệu và ứng dụng.

CONTRACT:
  Bỏ đường cũ sau khi không còn instance/consumer phụ thuộc.
```

Ví dụ không nên đổi tên cột `status` rồi xóa cột cũ cùng lúc khi vẫn có pod version cũ. Test schema mới chỉ với ứng dụng mới chưa chứng minh pod cũ vẫn hoạt động trong rollout. Nếu đây là yêu cầu triển khai, cần compatibility test riêng với đúng cặp app/schema version.

## 9. Kiểm tra dữ liệu cũ trước khi thêm constraint

### 9.1. Khi `CHECK(quantity > 0)` gặp row cũ

Trong V1, cột `quantity INTEGER NOT NULL` vẫn cho phép `quantity=0`. Nếu production có những row này, V2:

```sql
ALTER TABLE orders
    ADD CONSTRAINT ck_orders_quantity_positive
    CHECK (quantity > 0);
```

có thể thất bại do dữ liệu cũ vi phạm constraint. PostgreSQL **không tự sửa dữ liệu nghiệp vụ** để thỏa CHECK.

Ba hướng xử lý phải được quyết định theo nghiệp vụ:

1. **Chặn triển khai và xử lý dữ liệu trước:** báo row vi phạm, có runbook/backfill được phê duyệt.
2. **Backfill có căn cứ:** ví dụ đánh dấu order lỗi/cancel theo policy, không đặt quantity=1 tùy tiện.
3. **Phân kỳ migration:** thêm ràng buộc theo cơ chế của PostgreSQL như `NOT VALID` khi phù hợp, sửa row cũ rồi `VALIDATE CONSTRAINT`; phải hiểu phạm vi enforce đối với row mới và row cũ.

Không nên thêm `NOT VALID` rồi tuyên bố tất cả dữ liệu lịch sử đã được bảo vệ. Phải có bước validation hoặc kiểm tra tương đương khi mục tiêu yêu cầu.

### 9.2. Test âm cho dữ liệu cũ

Tách một test với PostgreSQL container/schema **riêng**:

1. Chạy V1.
2. Insert order `quantity=0` (V1 cho phép).
3. Thử nâng cấp V2.
4. Kỳ vọng migration **fail** hoặc có bước xử lý data được thiết kế.
5. Đọc lỗi/chẩn đoán mà không tự sửa history để ép pass.
6. Không tái sử dụng database này cho test thành công nếu migration đã để lại trạng thái lỗi.

Đây là bài test một **failure mode có chủ đích**, không phải bài fresh install thường ngày.

### 9.3. Backfill phải có oracle độc lập

Nếu thêm `currency` theo default USD, phải dựa trên business rule “mọi order cũ dùng USD”. Nếu không, migration có thể chạy trơn tru nhưng tạo **dữ liệu sai ý nghĩa**. Một bài upgrade test nên có fixture trước V2 với nhiều trường hợp thật (region, legacy type, status) và expected currency theo bảng quy tắc nghiệp vụ.

**“Migration SQL thành công” khác “migration dữ liệu đúng”.**

## 10. Thứ tự, checksum và lịch sử: các lỗi CI phải bắt

| Tình huống | Dấu hiệu | Ứng xử đúng |
| --- | --- | --- |
| Thiếu V2 trong artifact | V1,V3 có thể không đáp ứng yêu cầu; history/version gap | Fail test chuỗi, sửa packaging/source |
| V2 được thêm sau khi môi trường đã ở V3 | Out-of-order hoặc mismatch theo policy | Phân tích chiến lược; không bật `outOfOrder` mù quáng |
| Sửa nội dung V1 đã chạy | Checksum mismatch/validation fail | Tạo migration mới hoặc quy trình sửa lịch sử được phê duyệt |
| Hai script có cùng version | Conflict khi scan migration | Sửa naming/version trước deploy |
| Database có schema nhưng không có history | Migration tool có thể coi là non-empty unmanaged schema | Baseline có kiểm soát; không auto baseline mọi database |
| Wrong `locations` | Không tìm thấy migration hoặc đọc sai thư mục | Kiểm tra classpath/packaging/profile |
| Chỉ sử dụng H2 trong test | Migration SQL PostgreSQL có thể không hợp lệ trên H2 | PostgreSQL Testcontainers |
| Hibernate `ddl-auto=update` bật | Schema bị sửa ngoài migration history | Dùng migration làm nguồn sự thật, validate ORM |
| Migration chạy bằng user thiếu quyền | DDL fail nhưng application user vẫn có thể SELECT cũ | Tách migration permission và chẩn đoán lỗi |
| Database dùng schema/search_path khác | History ở schema A, table ở schema B | Kiểm tra connection/current_schema và Flyway/Liquibase target |
| CI chạy song song chung một schema | Dễ tranh chấp DDL/history/fixture | Database/schema riêng, hoặc cơ chế locking/ownership rõ |
| Repeatable không idempotent | Chạy lại làm thay đổi dữ liệu sai | Thiết kế repeatable an toàn hoặc dùng versioned |
| Checksum khác vì build lọc resource | Local pass, CI fail | Packaging deterministic, không sửa file bằng scripts sau deploy |
| Migration lỗi nhưng test tự repair/clean | Mất tín hiệu lỗi thật, có thể mất dữ liệu | Fail có chẩn đoán, sửa nguyên nhân |

### 10.1. Không suy ra thứ tự từ số dòng history

Với Flyway, `installed_rank` thể hiện thứ tự cài đặt và `version` thể hiện version của versioned migration; repeatable có thể có `version = NULL`. Liquibase có cách lưu/định danh riêng. Vì vậy test nên:

- Assert **những version/changeSet bắt buộc** đã thành công.
- Kiểm tra ordering khi mục tiêu là trình tự nâng cấp.
- Không lấy “số row history = số file SQL” làm nguyên lý chung.
- Không dùng một query Flyway history cho Liquibase mà không đổi mô hình.

### 10.2. Không tự động bật out-of-order để chữa lỗi

Một tổ chức có thể chủ đích cho phép migration chèn vào phiên bản thấp hơn đã phát hành, nhưng điều này cần policy và test riêng. Nếu migration V2 được bổ sung khi database đã có V3, bật `outOfOrder=true` mà không phân tích tác động có thể làm lịch sử khác nhau giữa môi trường.

**Cách an toàn thông thường:** versioned migrations đã phát hành không bị chèn/sửa vô tội vạ; thêm migration mới theo version lớn hơn và xét tính tương thích dữ liệu.

## 11. Transaction, partial failure và recovery

### 11.1. Transactional DDL không phải ở đâu cũng như nhau

PostgreSQL hỗ trợ transaction cho nhiều thao tác DDL thông thường, nhưng không phải mọi operation hoặc mọi công cụ có thể chạy trong cùng transaction. Ví dụ một số thao tác tạo index theo chế độ đặc biệt có yêu cầu transaction khác; SQL script hỗn hợp có thể gặp giới hạn.

Vì vậy cần phân biệt:

- **Migration transaction:** DDL/DML trong một bước có được rollback atomic khi lỗi không?
- **Business transaction:** service có commit cả `orders` và `outbox_events` cùng nhau không?
- **Test transaction:** JUnit rollback có bao trùm thao tác nào, và có che lỗi deployment không?

Đừng mặc định “PostgreSQL hỗ trợ transactional DDL” nghĩa là **mọi chuỗi nhiều file** được commit hoặc rollback như một transaction duy nhất. Việc group nhiều migrations vào một transaction phụ thuộc khả năng database, loại SQL và cấu hình tool.

### 11.2. Cách test failure recovery có kiểm soát

Trong một database test riêng, có thể:

1. Chạy V1 hợp lệ.
2. Tạo một migration V2 giả lập cố ý lỗi trong **bộ fixture migration dành riêng cho bài test**.
3. Gọi migrate, assert tool báo lỗi.
4. Xác minh schema/history có trạng thái phù hợp cơ chế rollback của engine/tool.
5. Sửa nguyên nhân trong **một đường thử tách biệt** và chứng minh recovery theo runbook.

Đừng nhét một migration cố ý sai vào **classpath migration production** hoặc sửa V2 đã phát hành để thử nghiệm, vì sẽ làm hỏng tất cả bài fresh install. Trong bài này ta không tạo test fixture migration ngoài file Markdown được giao; phần trên là hướng dẫn xây dựng bài test ở project.

### 11.3. Đồng thời nhiều application instance khởi động

Khi nhiều instance ứng dụng cùng kết nối vào database và chạy migration, Flyway/Liquibase có cơ chế khóa/điều phối riêng theo database/tool. Nhưng timeout, process bị kill hoặc quyền DB không đúng vẫn có thể gây lỗi. Một integration test concurrency migration nên có:

- Database/test schema riêng.
- Hai runner có phiên bản migration tương thích.
- Giới hạn thời gian chờ rõ ràng.
- Assert cuối cùng chỉ có một chuỗi history hợp lệ và schema đúng.
- Không chạy thử trên staging/production dùng chung nếu chưa được cấp quyền và có phương án khôi phục.

Trong nhiều kiến trúc production, nhóm dùng một migration job riêng trước khi rollout application để giảm cạnh tranh DDL lúc startup. Điều đó cũng cần được phản ánh trong CI.

### 11.4. Rollback không có nghĩa phục hồi dữ liệu đã mất

Rollback script của Liquibase hoặc phương án undo/recovery của tool có giới hạn. Nếu migration đã `DROP COLUMN` chứa dữ liệu, việc tạo lại cột trống **không phục hồi giá trị cũ**. Quy trình khôi phục có thể cần backup/snapshot, point-in-time recovery và kế hoạch deployment.

Test nên kiểm tra **khả năng giữ dữ liệu và forward recovery** trước; không coi lệnh rollback là bảo hiểm mặc định cho mọi thay đổi phá hủy.

## 12. CI: tổ chức bộ test theo rủi ro và chi phí

### 12.1. Các mức kiểm tra đề xuất

| Tầng CI | Môi trường | Kiểm tra | Tần suất gợi ý |
| --- | --- | --- | --- |
| Migration scan/validate | Migration resources và metadata phù hợp | Naming, version/checksum, script hợp lệ theo khả năng tool | Mỗi PR |
| Fresh-install DB integration | PostgreSQL Testcontainers mới | Chạy toàn chuỗi + schema/constraints/history | Mỗi PR quan trọng |
| API integration | Spring Boot + PostgreSQL thật | Migration xong trước HTTP; persistence/transaction đúng | Mỗi PR theo suite |
| Staged upgrade | V1/V2 fixture có dữ liệu → latest | Bảo toàn dữ liệu, backfill, rule mới | Với thay đổi schema/data |
| Negative/recovery | DB test cô lập | Constraint dữ liệu cũ, migration fail và chẩn đoán | Theo rủi ro, nightly hoặc release |
| Rolling compatibility | App cũ/mới và schema theo các giai đoạn | Không phá instance/consumer cũ | Khi rollout không đồng thời |
| Performance/lock | Database chứa dữ liệu đủ lớn | DDL lock, thời gian migration, resource | Trước thay đổi nặng |
| Messaging integration | DB + outbox + Kafka Testcontainers | Event được publish/consume và đúng semantics | Khi ranh giới messaging thay đổi |

Đây là một **gợi ý tổ chức**, không phải checklist bắt buộc mọi team phải chạy full suite trên từng commit. Mục tiêu là cân bằng **tốc độ CI** với các ranh giới rủi ro thực.

### 12.2. Khai báo integration test task

Nếu dự án đặt test class đuôi `IT`, Gradle phải thực sự khám phá chúng. Một lệnh minh họa:

```powershell
./gradlew test --tests "*OrderMigrationChainIT"
```

Lệnh chỉ hoạt động khi class nằm trong source set và test task phù hợp, không bị exclude. Nhiều repository sử dụng task `integrationTest` riêng; khi đó chạy task do build project định nghĩa. Không được kết luận bài test đã chạy chỉ vì compile test thành công.

### 12.3. Chia sẻ container hay tạo mới?

- Một PostgreSQL container mới theo **test class** giúp kiểm tra chuỗi từ trạng thái sạch và giảm phụ thuộc test khác.
- Dùng chung container có thể giảm startup nhưng cần **database/schema riêng** cho mỗi test nhóm hoặc chiến lược reset có sở hữu rõ.
- `static @Container` trong JUnit thường sống theo class; Spring TestContext có thể cache context lâu hơn. Nếu datasource trong cached context trỏ vào container đã dừng, bài sau có thể lỗi `Connection refused`. Dùng `@DirtiesContext(AFTER_CLASS)` khi container sống theo class, hoặc quản lý shared lifecycle nhất quán.
- Không dùng `Flyway.clean()` hoặc `TRUNCATE ... CASCADE` trên một DB chia sẻ chỉ để làm fixture cleanup; nếu cần reset, hủy đúng container/schema do suite sở hữu.

### 12.4. Readiness và timeouts

PostgreSQL đã mở cổng không đồng nghĩa migration đã hoàn tất. API chỉ nên được coi ready khi schema có thể phục vụ đúng phiên bản. Test nên đợi theo lifecycle/tool readiness, không dùng `Thread.sleep` cố định.

Nếu kịch bản còn Kafka relay hoặc consumer, việc outbox có row chưa chứng minh projection đã hội tụ. Cần test messaging riêng với deadline, topic/group/correlation ID được cô lập.

### 12.5. Báo cáo khi fail

Một migration-chain failure report có ích nên ghi:

```text
Starting schema version: V1
Target version: V3
Migration tool: Flyway (hoặc Liquibase)
Database engine: PostgreSQL test container
Failed migration: V2__add_currency_and_quantity_check.sql
Category: checksum / syntax / data constraint / connection / lock
Fixture key: requestId=<safe test UUID>
Schema target: public
Evidence: migration history + constrained SQL result
Sensitive data: redacted
```

Không log mật khẩu, access token hoặc payload chứa dữ liệu cá nhân. Khi kiểm tra nguyên nhân, tách **lỗi script/schema** khỏi **lỗi quyền DB/container/CI runner** và lỗi nghiệp vụ sau migration.

## 13. Những hiểu nhầm thường gặp

### 13.1. “Có bảng rồi thì migration pass”

Có bảng đúng tên không chứng minh constraint, index, history, checksum hoặc dữ liệu đã backfill đúng. Cần ít nhất **history + schema + data + hành vi ứng dụng** theo phạm vi.

### 13.2. “Hibernate validate là đủ”

`ddl-auto=validate` có thể phát hiện một số mismatch entity mapping, nhưng không tạo migration và không nhất thiết kiểm tra mọi index, foreign key, view, trigger hay dữ liệu chuyển đổi. Nó bổ sung cho Flyway/Liquibase, không thay thế.

### 13.3. “Chạy fresh database pass thì production upgrade chắc pass”

Database trống không có legacy rows. Một constraint mới có thể fail trên dữ liệu cũ, hoặc default/backfill tạo semantic bug. Cần test staged upgrade với dữ liệu đại diện.

### 13.4. “Nếu migration lỗi thì repair/clean”

`repair`/`clean`/`clearCheckSums` có thể làm mất tín hiệu lỗi hoặc phá dữ liệu. CI nên fail và báo nguyên nhân; thao tác sửa lịch sử cần quy trình riêng, không phải nhánh fallback tự động.

### 13.5. “V1 có thể được sửa cho gọn”

V1 đã chạy trên một database dùng chung thì sửa nó có thể làm môi trường mới và cũ khác checksum/schema. Thông thường phải tạo version mới với thay đổi bổ sung.

### 13.6. “Repeatable migration tương tự seed fixture JUnit”

Repeatable phục vụ database object hoặc logic có thể cập nhật theo checksum. Fixture JUnit phải gắn với test case, có ownership và cleanup riêng. Không đưa random test order/customer vào repeatable migration của ứng dụng.

### 13.7. “Migration xong thì outbox đã phát Kafka”

V3 chỉ tạo bảng; service còn phải ghi event vào transaction, relay phải gửi qua broker và consumer phải xử lý. Đây là ba ranh giới khác nhau.

### 13.8. “Flyway và Liquibase dùng cùng nhau càng an toàn”

Hai công cụ cùng sửa một schema có thể trùng thay đổi và hai lịch sử cạnh tranh. Chỉ dùng đồng thời khi chia rõ ownership hoặc có kế hoạch di chuyển công cụ được kiểm chứng.

### 13.9. “Chạy migration ở @BeforeEach của mỗi test sẽ cô lập tốt”

Không nên áp dụng cả chuỗi versioned migration lặp lại trên cùng một schema đã tồn tại. Dùng container/schema mới cho fresh install hoặc fixture riêng trên schema đã được migrate. Migration và fixture có vòng đời khác nhau.

## 14. Bài tập: kiểm tra chuỗi migration cho Enrollment Service

**Bối cảnh:** Một nền tảng học tập có `POST /enrollments`, Spring Boot, PostgreSQL và transactional outbox.

Thiết kế ba bước:

```text
V1: courses(id, capacity), enrollments(id, learner_id, course_id)
V2: thêm enrollment.state; UNIQUE(learner_id, course_id);
    thêm seats_reserved, CHECK(seats_reserved >= 0)
V3: tạo outbox_events cho EnrollmentCreated
```

### 14.1. Bài toán đặt ra

1. Tạo migration V1, V2, V3 theo Flyway **hoặc** các changeSet tương ứng theo Liquibase.
2. Viết test fresh install chạy toàn chuỗi trên PostgreSQL mới, kiểm tra bảng, unique constraint, CHECK và history.
3. Viết staged upgrade: chạy V1, tạo một course và enrollment hợp lệ, rồi nâng lên V3. Kiểm tra enrollment cũ vẫn còn và nhận state/default đúng theo hợp đồng.
4. Thêm upgrade test âm khi V1 chứa hai enrollment trùng cặp `(learner_id, course_id)`. V2 sẽ xử lý chúng thế nào?
5. Khởi động Spring Boot với database đã migrate và gọi `POST /enrollments` thật; assert row enrollment + outbox transaction.
6. Đề xuất cách deploy nếu app phiên bản cũ vẫn ghi enrollment mà chưa có `state`.
7. Giải thích vì sao `outbox_events` tồn tại không đồng nghĩa Kafka consumer đã xử lý.
8. Thiết kế cleanup theo `courseId`/`requestId` riêng thay vì truncate database dùng chung.

### 14.2. Bảng expected evidence

| Kịch bản | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| Fresh install | DB mới → V1,V2,V3 | History đầy đủ, bảng và constraints đúng |
| Upgrade tốt | V1 → seed enrollment → V2,V3 | Không mất enrollment cũ; state/backfill đúng |
| Upgrade có dữ liệu trùng | V1 chứa duplicate → V2 | Fail có chẩn đoán hoặc có kế hoạch deduplicate được kiểm chứng |
| Repeat migration | Gọi migrate/update lần nữa | Không nhân đôi versioned effects |
| API thành công | POST qua server thật sau migration | HTTP đúng; enrollment + outbox đã commit |
| API bị từ chối vì full | POST vào course hết chỗ | Không có enrollment/outbox mới; seats không đổi |
| Event được publish | Chạy relay + Kafka thật | Kafka record đúng schema và correlation ID |
| Consumer cập nhật projection | Publish/consume xong | Read model hội tụ đúng qua polling |

### 14.3. Một hướng giải cho dữ liệu upgrade

Khi thêm `UNIQUE(learner_id, course_id)` mà dữ liệu cũ có duplicate, **không được tự ý xóa một row bất kỳ**. Cần quy tắc nghiệp vụ quyết định bản ghi hợp lệ, chuyển trạng thái hoặc hợp nhất dữ liệu liên quan. Migration có thể:

1. Phát hiện các nhóm duplicate và xuất báo cáo.
2. Có bước xử lý được chấp thuận với tiêu chí giữ row.
3. Bổ sung unique constraint sau khi dữ liệu đã đáp ứng.
4. Test lại trạng thái đăng ký và các bảng/event tham chiếu.

Một SQL query phát hiện duplicate để sử dụng trong bước phân tích:

```sql
SELECT learner_id, course_id, COUNT(*) AS duplicate_count
FROM enrollments
GROUP BY learner_id, course_id
HAVING COUNT(*) > 1;
```

Query này chỉ **phát hiện** xung đột, không được coi là logic deduplication hoàn chỉnh.

### Câu hỏi tự đánh giá

1. **Vì sao migration-history table chưa đủ để chứng minh schema đúng?** Vì database có thể bị sửa tay hoặc migration không thể hiện đúng invariant nghiệp vụ.
2. **Vì sao test phải seed dữ liệu trước khi chạy V2?** Để kiểm tra đường nâng cấp thật và bảo toàn/chuyển đổi legacy data.
3. **Điều gì xảy ra nếu sửa V1 đã được deploy?** Có thể phát sinh checksum mismatch và sự khác biệt giữa môi trường cũ/mới.
4. **Repeatable khác versioned ở điểm nào?** Có thể chạy lại theo checksum/semantics của tool, nên phải thiết kế nội dung an toàn.
5. **Vì sao Flyway `repair` không nên là bước CI tự động?** Vì có thể che sai lệch lịch sử thay vì sửa nguyên nhân.
6. **Vì sao integration test cần PostgreSQL thật thay H2?** Vì dialect, DDL, constraint, lock và dữ liệu có thể khác.
7. **`@Transactional` JUnit có rollback HTTP server transaction không?** Không, nếu HTTP request chạy ở thread/transaction server riêng.
8. **Vì sao V3 tạo outbox chưa chứng minh Kafka?** Vì tạo bảng, ghi event và broker/consumer processing là các bước khác nhau.
9. **Vì sao cần staged test với dữ liệu sai?** Để xác minh khả năng fail an toàn hoặc backfill theo kế hoạch trước khi triển khai.
10. **Vì sao không dùng chung database test cho nhiều migration runners?** Có nguy cơ race ở schema/history và xóa dữ liệu của nhau.

## 15. Checklist trước khi đưa migration-chain test vào CI

- [ ] Tôi dùng **đúng database engine/dialect mục tiêu** (ví dụ PostgreSQL Testcontainers).
- [ ] Migration versioned/changelog được quản lý trong source và có thứ tự nhất quán.
- [ ] Bài fresh-install bắt đầu từ database thực sự sạch, không dựa vào bảng đã có.
- [ ] Bài staged-upgrade có trạng thái version cũ **thật** và seed dữ liệu trước khi apply version mới.
- [ ] Tôi kiểm tra dữ liệu cũ có được bảo toàn hoặc backfill theo quy tắc authoritative.
- [ ] Migration history và checksum/changeSet được xác minh nhưng **không** thay cho kiểm tra schema.
- [ ] Constraint, index, foreign key và default quan trọng được kiểm tra trên database thật.
- [ ] Tôi có bài test negative cho dữ liệu cũ vi phạm ràng buộc mới khi thay đổi có rủi ro.
- [ ] Script đã phát hành không bị sửa để né checksum; thay đổi mới có version/changeSet mới.
- [ ] Repeatable/`runOnChange` chỉ dùng khi nội dung có khả năng chạy lại an toàn.
- [ ] Không có Hibernate `ddl-auto=create/update` hoặc `schema.sql` che migration thật trong bài kiểm tra này.
- [ ] Spring Boot thực sự chạy Flyway/Liquibase **trước khi** service/repository/API phục vụ request.
- [ ] DataSource migration và DataSource ứng dụng cùng schema/database dự kiến, hoặc tách quyền có chủ đích.
- [ ] Bài API test kiểm tra hành vi HTTP + dữ liệu đã commit sau migration, không chỉ `contextLoads()`.
- [ ] Bài transaction/outbox không suy từ row outbox rằng Kafka đã nhận event.
- [ ] Tôi không dùng `repair`, `clean`, baseline hoặc xóa history tự động để làm CI pass.
- [ ] Vòng đời Spring context cache và Testcontainers container không trỏ vào dependency đã dừng.
- [ ] Test chạy song song có database/schema/fixture ownership rõ; không xóa resource chung.
- [ ] Với rolling deployment, đã xét compatibility của app cũ và schema mới khi cần.
- [ ] CI có timeout, readiness và failure report phân biệt lỗi migration, dữ liệu cũ và hạ tầng.
- [ ] Logs không lộ password, token, PII hoặc dữ liệu production.
- [ ] Kết quả test ghi rõ **fresh install**, **upgrade path**, **migration tool** và **version range** được xác minh.

## Ghi nhớ

Kiểm tra migration không dừng ở “bảng đã tồn tại”. Một bộ integration test đáng tin cậy phải chứng minh **chuỗi thay đổi từ database sạch**, **đường nâng cấp từ phiên bản cũ có dữ liệu**, **lịch sử/checksum đúng**, **constraint và dữ liệu sau migration hợp lệ**, đồng thời **ứng dụng thật hoạt động trên schema đó**. Với Flyway hoặc Liquibase, JUnit và PostgreSQL Testcontainers, hãy phân tách bài **staged-upgrade** khỏi bài **Spring Boot fresh-start/API**, giữ migration versioned bất biến, xác minh backfill bằng oracle nghiệp vụ và không tự sửa lịch sử để che lỗi. Đó là nền tảng để schema, transaction, API và messaging phối hợp an toàn qua các lần triển khai và trên CI.
