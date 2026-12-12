# Xác minh nâng cấp từ schema cũ có dữ liệu

## 1. Bài toán thực tế: migration xanh trên database rỗng chưa đủ

Trong chương **Schema và migration** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp xây dựng bộ test ổn định trong CI. Với schema migration, một tương tác quan trọng là **mã ứng dụng và SQL mới phải chạy đúng trên database đang chứa dữ liệu do phiên bản cũ để lại**.

Hãy xét hệ thống quản lý đơn hàng. Phiên bản cũ có bảng `purchase_orders` chỉ lưu `total_cents`, mặc định mọi đơn hàng là USD nhưng chưa có cột `currency_code`. Phiên bản mới hỗ trợ nhiều loại tiền tệ và yêu cầu `currency_code` không được null.

Một test tạo database rỗng rồi chạy toàn bộ migration đến phiên bản mới có thể xanh. Tuy nhiên, môi trường đang chạy thực tế có thể chứa:

- Hàng triệu order cũ không có `currency_code`.
- Dữ liệu đã bị nhập từ công cụ legacy, có khoảng trống/giá trị bất thường.
- Các bản ghi quan hệ tới order qua khóa ngoại.
- Ứng dụng phiên bản cũ vẫn đang ghi trong thời gian rolling deployment.
- Index, constraint, migration history và dữ liệu tích lũy qua nhiều bản phát hành.

Nếu migration thêm cột `NOT NULL` mà không backfill hoặc thiết kế default đúng, việc nâng cấp có thể thất bại. Nếu backfill gán nhầm loại tiền, migration có thể **thành công về mặt SQL** nhưng làm sai dữ liệu nghiệp vụ. Nếu ứng dụng cũ không còn ghi được trong lúc triển khai, một thay đổi “đúng trên database mới” vẫn là thay đổi không tương thích.

> **Năng lực cần đạt:** dựng được một database ở **phiên bản schema cũ**, chèn dữ liệu đại diện **trước nâng cấp**, chạy **đúng chuỗi migration mới**, rồi kiểm tra bảo toàn dữ liệu, khả năng đọc/ghi, tính tương thích, lịch sử migration và cách xử lý khi có sự cố.

Trong bài này, ta dùng **Flyway, JUnit Jupiter, PostgreSQL Testcontainers và JDBC** để diễn đạt một quy trình có thể tự động hóa. Các nguyên tắc về snapshot, dữ liệu legacy, version path, assertion và CI cũng áp dụng khi dự án dùng Liquibase hoặc công cụ migration khác.

## 2. Phân biệt ba loại test thường bị đánh đồng

| Loại kiểm thử | Trạng thái database ban đầu | Thực hiện | Có thể kết luận |
| --- | --- | --- | --- |
| **Fresh install** | Database/schema rỗng | Chạy toàn bộ migration từ đầu đến bản mới nhất | Hệ thống dựng được schema mới trên DB sạch. |
| **Upgrade with existing data** | Schema phiên bản cũ **đã có dữ liệu** | Chạy những migration còn thiếu, giữ lại dữ liệu cũ | Đường nâng cấp từ phiên bản đã chọn hoạt động với dataset đã thử. |
| **Backward/rolling compatibility** | DB đang ở trạng thái mở rộng hoặc mới; code cũ và mới cùng tồn tại theo kế hoạch | Cho writer/reader cũ và mới thực thi trên các mốc triển khai | Hai phiên bản ứng dụng tương thích ở giai đoạn đã kiểm tra. |

Ba kiểm thử bổ sung nhau, không thay thế nhau. Một job chỉ chạy fresh install **không chứng minh** historic data được xử lý. Một upgrade test chỉ nâng từ V1 lên V3 không chứng minh mọi đường nâng từ V0/V2 hoặc schema đã bị drift ngoài kế hoạch. Một migration chỉ chạy thành công cũng không chứng minh ứng dụng cũ còn tương thích trong rolling deployment.

### 2.1. Mô hình đường nâng cấp

```mermaid
flowchart TD
    A["Tạo PostgreSQL test database rỗng"] --> B["Chạy migration đến schema V1"]
    B --> C["Dùng SQL/logic phiên bản cũ chèn dữ liệu legacy"]
    C --> D["Chụp snapshot và bất biến trước nâng cấp"]
    D --> E["Chạy migration V2 rồi V3 thực tế"]
    E --> F{"Flyway migrate/validate thành công?"}
    F -->|Không| G["Lưu logs, migration history, trạng thái DB"]
    F -->|Có| H["Kiểm tra ID, giá trị, khóa ngoại, backfill, constraint"]
    H --> I["Thử đường đọc/ghi của ứng dụng mới"]
    I --> J["Thử đường ghi ứng dụng cũ nếu rolling"]
    J --> K["Migrate lại / restart, kiểm tra không đổi bất ngờ"]
    K --> L["Báo cáo CI: path, versions, dữ liệu, bằng chứng"]
```

Chỉ “SQL chạy không ném exception” là điều kiện **cần** ở bước E–F. Giá trị lớn nhất của upgrade test nằm ở những assertion sau migration, nhất là các dữ liệu **đáng lẽ không được thay đổi**.

## 3. Chọn baseline cũ nào để kiểm chứng?

Không được tùy ý tạo một bảng “giống giống schema cũ” rồi kết luận nâng cấp production an toàn. Cần xác định **phiên bản schema thật đã được phát hành** và những đường nâng cấp thực tế được hỗ trợ.

Ví dụ lịch phát hành:

| Bản ứng dụng | Schema tối đa đã được sử dụng | Dữ liệu tồn tại trước khi nâng cấp | Đường được hỗ trợ |
| --- | --- | --- | --- |
| App 1.0 | V1 | Order USD, chưa có `currency_code` | V1 → V2 → V3 |
| App 1.1 | V2 | Một số order có `currency_code`, một số còn null | V2 → V3 |
| App 2.0 | V3 | Cột tiền tệ bắt buộc; dữ liệu mới có nhiều currency | Cài mới hoặc sử dụng tiếp V3 |

Đây là ma trận **minh họa**. Tên bản và schema version của sản phẩm thực cần được lấy từ lịch sử triển khai của dự án, không suy từ timestamp hoặc folder một cách ngẫu nhiên.

Với từng đường nâng cấp, cần trả lời:

1. **Bản cũ đã chạy những migration nào?** Xem schema history và artifact migration của bản phát hành cũ.
2. **Code cũ có thể đang ghi khi migration chạy không?** Điều này quyết định có cần expand–contract nhiều giai đoạn hay phải bảo trì/dừng ghi.
3. **Dữ liệu cũ có hợp lệ theo ràng buộc mới không?** Cần quy tắc backfill dựa trên nghiệp vụ, không chỉ điền giá trị để thỏa `NOT NULL`.
4. **Các phiên bản database/extension/driver có khác nhau không?** Đừng chỉ cố định image latest rồi gọi đó là mô phỏng production.
5. **Ai quyết định trường hợp nâng cấp không được hỗ trợ?** Phải có thông báo rõ hoặc kế hoạch trung gian, không tự bỏ qua migration.

Nếu hệ thống chỉ bảo đảm nâng cấp từ hai phiên bản phát hành gần nhất, ma trận CI có thể tập trung vào các baseline ấy và kiểm tra fresh install riêng. Nếu người dùng có thể offline nhiều năm rồi nâng trực tiếp, cần thêm nhiều snapshot/schema cũ hoặc quy trình nâng tuần tự được kiểm chứng.

## 4. Dataset legacy: dữ liệu phải có khả năng làm migration sai

Một dataset chỉ có một order bình thường thường không phát hiện sai sót. Dataset tốt phải đại diện cho những nhánh xử lý và dữ liệu biên.

| Dạng dữ liệu trước nâng cấp | Tại sao cần? | Điều muốn phát hiện |
| --- | --- | --- |
| Order hợp lệ đã lưu lâu | Bảo đảm ID và dữ liệu lịch sử còn nguyên | Migration xóa/recreate bảng hoặc cập nhật sai tất cả hàng. |
| Order có `total_cents = 0` | Kiểm tra dữ liệu biên hợp lệ | Lệnh backfill coi số 0 như null hoặc bỏ sót. |
| Hai order cùng customer, status khác | Kiểm tra điều kiện xử lý đúng | Update nhầm trạng thái hoặc làm mất hàng. |
| Timestamp có múi giờ/biên ngày | Phát hiện lỗi chuyển kiểu/thời gian | Đổi thời điểm tuyệt đối ngoài ý muốn. |
| Chuỗi Unicode, khoảng trắng, độ dài biên nếu schema có | Kiểm tra mapping/text normalization | Truncate hay encoding lỗi. |
| Bản ghi child có foreign key | Xác minh toàn vẹn quan hệ | Drop/recreate khóa chính hoặc orphan child. |
| Dữ liệu trùng business key (nếu schema cũ cho phép) | Thử thêm unique constraint mới | Migration fail có kiểm soát hoặc kế hoạch dedup đúng. |
| Hàng có trường mới đã được điền ở phiên bản trung gian | Bảo vệ dữ liệu đã được bổ sung | Backfill ghi đè giá trị hiện có. |
| Dữ liệu từ các tenant/currency khác nhau nếu có | Phát hiện phép gán mặc định sai | Lẫn tenant hoặc quy đổi tiền tệ sai. |

**Quan trọng:** không tự chèn dữ liệu vô hiệu vào V1 nếu V1 đã có constraint cấm dữ liệu đó rồi gọi đây là dataset “thực tế”. Test cần phân biệt dữ liệu **hợp lệ theo schema cũ** với dữ liệu drift do thao tác thủ công hoặc lỗi nhập liệu; hai nhóm có chiến lược xử lý khác nhau.

### 4.1. Chụp bất biến trước nâng cấp

Trước migration, lấy bằng chứng có thể so sau:

- Số hàng của từng bảng quan trọng, phân bố theo status/tenant.
- Tập ID/khóa nghiệp vụ và khóa ngoại.
- Tổng `total_cents`, hoặc checksum/hash có canonicalization phù hợp.
- Trường dữ liệu phải giữ nguyên: tên, thời gian, status, amount.
- Kết quả các query cũ tiêu biểu.
- Metadata schema/historical migration version.

**Chỉ đếm số hàng là chưa đủ**: hai dòng có thể bị tráo amount mà count không đổi. Với dataset nhỏ trong test, so toàn bộ object snapshot bằng ID là rõ ràng nhất. Với dữ liệu lớn, kiểm tra aggregate và sample được chọn có chủ đích, đồng thời dùng cơ chế đối soát mạnh hơn nếu mức rủi ro đòi hỏi.

## 5. Ví dụ migration thực tế: V1 → V2 → V3

Giả sử toàn bộ order lịch sử của phiên bản V1 đều dùng **USD**; đây là một **điều kiện nghiệp vụ đã được xác nhận** trong ví dụ. Nếu dữ liệu lịch sử thực tế có cả EUR/VND hoặc currency nằm ở bảng khác, **không được** gán hàng loạt USD; phải xây bảng quy đổi/backfill tương ứng và kiểm tra riêng.

### 5.1. V1: schema cũ đã chạy production

File Flyway **minh họa** `src/main/resources/db/migration/V1__create_purchase_orders.sql`:

```sql
CREATE TABLE purchase_orders (
    id          UUID         PRIMARY KEY,
    customer_id UUID         NOT NULL,
    status      VARCHAR(16)  NOT NULL,
    total_cents BIGINT       NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,

    CONSTRAINT ck_purchase_total_non_negative
        CHECK (total_cents >= 0),
    CONSTRAINT ck_purchase_status
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);
```

Bảng chưa có `currency_code`. Một câu insert hợp lệ của ứng dụng cũ:

```sql
INSERT INTO purchase_orders
    (id, customer_id, status, total_cents, created_at)
VALUES
    (:id, :customerId, 'PAID', 1250,
     TIMESTAMPTZ '2026-01-01T10:00:00Z');
```

Cú pháp `:id` và `:customerId` ở đây là **named parameter minh họa của JDBC/Spring**, không phải lệnh SQL thuần dùng trực tiếp trong psql; bài test Java ở phần sau sử dụng `PreparedStatement` với dấu hỏi `?`.

### 5.2. V2: mở rộng schema mà không phá khả năng ghi cũ

File `V2__add_order_currency_nullable.sql`:

```sql
ALTER TABLE purchase_orders
    ADD COLUMN currency_code VARCHAR(3);
```

Đây là bước **expand**: cột mới chưa bắt buộc. Code V1 dùng danh sách cột rõ ràng như trong ví dụ vẫn có thể insert mà không cung cấp currency. Code V2 có thể bắt đầu ghi `currency_code` đối với order mới trong khi hệ thống triển khai dần.

Thêm nullable column thường đơn giản về mặt cấu trúc, nhưng thời gian khóa/ảnh hưởng production vẫn phụ thuộc engine, phiên bản, kích thước bảng, DDL cụ thể và tình trạng transaction dài; không tuyên bố thao tác này “luôn zero downtime”.

### 5.3. V3: backfill, default cho writer cũ rồi mới siết constraint

File `V3__backfill_currency_and_enforce.sql`:

```sql
-- Chỉ đúng vì V1 trong ví dụ chỉ tạo order USD.
-- Default hỗ trợ writer V1 không truyền currency_code.
ALTER TABLE purchase_orders
    ALTER COLUMN currency_code SET DEFAULT 'USD';

-- Giữ nguyên giá trị đã được code V2 ghi, chẳng hạn EUR.
UPDATE purchase_orders
SET currency_code = 'USD'
WHERE currency_code IS NULL;

ALTER TABLE purchase_orders
    ALTER COLUMN currency_code SET NOT NULL;

ALTER TABLE purchase_orders
    ADD CONSTRAINT ck_purchase_currency_format
        CHECK (currency_code ~ '^[A-Z]{3}$');
```

Điểm cần quan sát:

1. `WHERE currency_code IS NULL` tránh ghi đè `EUR` hoặc currency đã được bản trung gian V2 ghi.
2. `DEFAULT 'USD'` cho phép writer cũ không biết cột mới tiếp tục insert giá trị hợp lệ **chỉ vì hợp đồng cũ của ví dụ bảo đảm mọi order V1 là USD**.
3. `NOT NULL` đặt sau backfill để dữ liệu cũ không vi phạm constraint.
4. `CHECK` chỉ xác nhận **định dạng ba chữ hoa**, **không** chứng minh mã tiền tệ hợp lệ theo danh mục ISO hoặc các phép quy đổi tiền tệ đúng.
5. Ràng buộc format phải được kiểm tra khi ứng dụng mới ghi cả `USD` và `EUR`, và khi cố gắng ghi `null`/giá trị sai.

**Đây là đường nâng cấp đơn giản cho một phiên bản cũ đã xác định.** Nếu writer cũ thực sự có thể ghi đơn không phải USD, default trong ví dụ có thể làm sai dữ liệu. Nếu một hệ thống cho phép mixed currency, cần dữ liệu nguồn đáng tin để xác định đúng từng hàng, thậm chí phải dừng/giới hạn một số thao tác cho đến khi backfill hoàn tất.

### 5.4. Thời điểm đặt constraint không tách rời cách triển khai

Với PostgreSQL, lệnh `ALTER TABLE ... SET NOT NULL` hoặc thêm constraint có thể yêu cầu kiểm tra bảng/lock gây ảnh hưởng đáng kể. Với bảng rất lớn, một kế hoạch nhiều giai đoạn có thể cần:

- Backfill theo batch, theo khóa chính/ID hoặc khoảng thời gian, để giảm transaction quá lớn.
- Chỉ chuyển code mới sang đọc/ghi cột mới sau khi đã có chiến lược tương thích.
- Thêm/check constraint theo chiến lược online của PostgreSQL, ví dụ cân nhắc `NOT VALID` rồi `VALIDATE CONSTRAINT` khi áp dụng được cho loại constraint đang dùng.
- Điều chỉnh lock timeout/statement timeout và monitor long-running transaction.
- Đánh giá index build: `CREATE INDEX CONCURRENTLY` có ràng buộc giao dịch và không được chạy trong một transaction block thông thường; nếu dùng Flyway cần migration/config không giao dịch phù hợp.

Những kỹ thuật tối ưu online migration phải được thử trên đúng phiên bản PostgreSQL/khối lượng dữ liệu. Một test vài hàng trên CI xác minh **tính đúng**, chưa đủ để bảo đảm **thời gian lock** của một bảng production nhiều triệu hàng.

## 6. Flyway migration history và tính toàn vẹn của đường nâng cấp

Flyway lưu thông tin migration đã chạy trong **schema history table** (thường là `flyway_schema_history` khi dùng cấu hình mặc định). Test upgrade cần kiểm tra **lịch sử thật**, không chỉ nhìn cột mới xuất hiện.

| Tình huống | Kỳ vọng |
| --- | --- |
| Chạy đến V1 lần đầu | History có V1 thành công; DB mang schema cũ. |
| Chèn dữ liệu qua API/JDBC V1 | Dữ liệu tồn tại và hợp lệ trong schema V1. |
| Chạy tiếp V2, V3 | History ghi nhận V2/V3 thành công; không chạy lại V1. |
| Khởi động lại và gọi `migrate()` | Không thực thi lại migration versioned đã thành công nếu không có migration mới; dữ liệu vẫn giữ nguyên. |
| Sửa nội dung V1 đã phát hành | `validate` có thể phát hiện checksum mismatch với migration đã chạy. |
| Chèn version mới nhưng thứ tự/filename sai | Framework áp dụng quy tắc version/order; CI cần phát hiện lỗi naming/history trước deploy. |

**Không nên sửa nội dung migration đã deploy chỉ để test nâng cấp xanh.** Với migration versioned đã phát hành, hãy thêm migration mới để sửa dữ liệu/schema khi thích hợp. Sửa V1 có thể khiến fresh install chạy với V1 mới nhưng database production vẫn mang V1 cũ; kết quả fresh và upgrade ngày càng khác nhau.

### 6.1. `migrate`, `validate`, `baseline` và `repair` khác nhau

- `migrate()`: áp dụng các migration chưa được chạy theo cấu hình và version path.
- `validate()`: so migration resolved với lịch sử đã thực thi; phát hiện các kiểu drift/checksum/version bất nhất mà công cụ hỗ trợ.
- `baseline()`/`baselineOnMigrate`: đánh dấu một database/schema hiện có bắt đầu được Flyway quản lý ở một version nhất định, **không tự thực thi lại** các migration cũ. Chỉ dùng khi onboarding database cũ đã được đối chiếu schema chặt chẽ.
- `repair()`: sửa thông tin lịch sử ở những tình huống Flyway cho phép; **không** chứng minh SQL migration đã phục hồi dữ liệu hoặc tự sửa thay đổi schema bị sai.

**Không bật `baselineOnMigrate = true` hoặc gọi `repair()` để nuốt lỗi setup của test.** Một upgrade test đáng tin phải thất bại khi checksum/version hoặc schema cũ không đúng với tiền đề. Nếu cần xử lý database tồn tại không có history, hãy thiết kế bài kiểm tra baseline riêng, so DDL/schema trước khi gán version.

## 7. JUnit 5 + PostgreSQL Testcontainers: kiểm tra V1 có dữ liệu nâng lên V3

Ví dụ dưới đây kiểm tra một **chuỗi nâng cấp thật** bằng cách sử dụng chính các file Flyway trong classpath. Chúng ta cố ý **không** dùng `@SpringBootTest` hoặc `@DataJpaTest` trong ví dụ này, vì auto-migration khi Spring context khởi tạo có thể đưa schema thẳng lên V3 **trước khi test chèn dữ liệu V1**.

### 7.1. Quy ước file và dependency

Giả định dự án Java 17+, JUnit Jupiter, Flyway, PostgreSQL JDBC driver, Testcontainers PostgreSQL/JUnit Jupiter, Spring JDBC (chỉ dùng cho `DriverManagerDataSource` trong harness), AssertJ và Docker.

Các file migration **mang tính minh họa** ở thư mục classpath:

```text
src/main/resources/db/migration/
  V1__create_purchase_orders.sql
  V2__add_order_currency_nullable.sql
  V3__backfill_currency_and_enforce.sql
```

Tên script, thứ tự, version và nội dung phải **đúng các migration mà ứng dụng thật sẽ chạy**. Nếu test tự tái hiện logic migration bằng những câu SQL khác với production, nó chỉ kiểm tra bản sao của thuật toán, không xác nhận migration artifact phát hành.

### 7.2. Test hoàn chỉnh: seed dữ liệu trên V1 trước khi gọi migrate V3

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import javax.sql.DataSource;

import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.MigrationVersion;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class HistoricalSchemaUpgradeIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    record OrderRow(
            UUID id,
            UUID customerId,
            String status,
            long totalCents,
            String currencyCode,
            Instant createdAt) {
    }

    private static DataSource dataSource() {
        // Chỉ dùng trong test; production nên có connection pool phù hợp.
        return new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
        );
    }

    private static Flyway flywayToV1(DataSource ds) {
        return Flyway.configure()
                .dataSource(ds)
                .locations("classpath:db/migration")
                .target(MigrationVersion.fromVersion("1"))
                .load();
    }

    private static Flyway flywayToLatest(DataSource ds) {
        return Flyway.configure()
                .dataSource(ds)
                .locations("classpath:db/migration")
                .load();
    }

    private static void insertLegacyOrder(
            DataSource ds,
            UUID orderId,
            UUID customerId,
            String status,
            long totalCents,
            Instant createdAt) throws SQLException {

        String sql = """
                insert into purchase_orders(
                    id, customer_id, status, total_cents, created_at
                ) values (?, ?, ?, ?, ?)
                """;

        try (Connection cn = ds.getConnection();
             PreparedStatement ps = cn.prepareStatement(sql)) {
            ps.setObject(1, orderId);
            ps.setObject(2, customerId);
            ps.setString(3, status);
            ps.setLong(4, totalCents);
            ps.setObject(
                    5,
                    OffsetDateTime.ofInstant(createdAt, ZoneOffset.UTC)
            );
            assertThat(ps.executeUpdate()).isEqualTo(1);
        }
    }

    private static void insertNewCurrencyOrder(
            DataSource ds,
            UUID orderId,
            UUID customerId,
            String currency) throws SQLException {

        try (Connection cn = ds.getConnection();
             PreparedStatement ps = cn.prepareStatement("""
                     insert into purchase_orders(
                         id, customer_id, status, total_cents,
                         created_at, currency_code
                     ) values (?, ?, 'NEW', 2800,
                              TIMESTAMPTZ '2026-02-01T00:00:00Z', ?)
                     """)) {
            ps.setObject(1, orderId);
            ps.setObject(2, customerId);
            ps.setString(3, currency);
            assertThat(ps.executeUpdate()).isEqualTo(1);
        }
    }

    private static List<OrderRow> readOrders(
            DataSource ds) throws SQLException {
        List<OrderRow> orders = new ArrayList<>();

        try (Connection cn = ds.getConnection();
             PreparedStatement ps = cn.prepareStatement("""
                     select id, customer_id, status, total_cents,
                            currency_code, created_at
                     from purchase_orders
                     order by id
                     """);
             ResultSet rs = ps.executeQuery()) {

            while (rs.next()) {
                orders.add(new OrderRow(
                        (UUID) rs.getObject("id"),
                        (UUID) rs.getObject("customer_id"),
                        rs.getString("status"),
                        rs.getLong("total_cents"),
                        rs.getString("currency_code"),
                        rs.getObject(
                                "created_at", OffsetDateTime.class
                        ).toInstant()
                ));
            }
        }
        return orders;
    }

    @Test
    void upgradesRealLegacyRowsAndPreservesOldAndNewWriters()
            throws SQLException {

        DataSource ds = dataSource();
        UUID customerA = UUID.randomUUID();
        UUID customerB = UUID.randomUUID();
        UUID oldPaid = UUID.randomUUID();
        UUID oldZero = UUID.randomUUID();
        Instant time1 = Instant.parse("2026-01-01T10:00:00Z");
        Instant time2 = Instant.parse("2026-01-02T12:00:00Z");

        // 1. Tạo schema V1 nhưng CHƯA chạy V2/V3.
        Flyway historical = flywayToV1(ds);
        historical.migrate();
        historical.validate();

        // 2. Seed qua đúng cột mà writer V1 biết.
        insertLegacyOrder(
                ds, oldPaid, customerA, "PAID", 1250L, time1
        );
        insertLegacyOrder(
                ds, oldZero, customerB, "NEW", 0L, time2
        );

        // 3. Nâng cấp schema V1 -> V2 -> V3 trên database
        //    đã có hai hàng hợp lệ của phiên bản cũ.
        Flyway latest = flywayToLatest(ds);
        latest.migrate();
        latest.validate();

        assertThat(latest.info().current().getVersion().getVersion())
                .isEqualTo("3");

        // 4. Kiểm tra toàn bộ dữ liệu lịch sử:
        //    ID, customer, status, amount, timestamp giữ nguyên.
        //    Currency được backfill đúng theo hợp đồng V1 = USD.
        assertThat(readOrders(ds)).containsExactlyInAnyOrder(
                new OrderRow(
                        oldPaid, customerA, "PAID",
                        1250L, "USD", time1
                ),
                new OrderRow(
                        oldZero, customerB, "NEW",
                        0L, "USD", time2
                )
        );

        // 5. Writer cũ chưa biết currency_code vẫn INSERT được
        //    nhờ default USD của V3.
        UUID writtenByOldVersion = UUID.randomUUID();
        insertLegacyOrder(
                ds, writtenByOldVersion, customerA,
                "NEW", 500L, time2
        );

        // 6. Writer mới khai báo currency tường minh.
        UUID writtenByNewVersion = UUID.randomUUID();
        insertNewCurrencyOrder(
                ds, writtenByNewVersion, customerA, "EUR"
        );

        assertThat(readOrders(ds))
                .extracting(OrderRow::currencyCode)
                .containsExactlyInAnyOrder(
                        "USD", "USD", "USD", "EUR"
                );

        // 7. Migrate lại: các version đã chạy không được
        //    âm thầm sửa/mất dữ liệu lịch sử.
        List<OrderRow> beforeSecondRun = readOrders(ds);
        latest.migrate();
        latest.validate();
        assertThat(readOrders(ds))
                .containsExactlyInAnyOrderElementsOf(beforeSecondRun);
    }
}
```

**Điều kiện để chạy:** Flyway phải tìm thấy ba script trong `classpath:db/migration`, PostgreSQL driver/phiên bản Flyway hỗ trợ PostgreSQL được khai báo đúng (ở các phiên bản Flyway module hóa database support, có thể cần module PostgreSQL tương ứng), Docker hoạt động, và container được tạo trên database mới. Không dùng cấu hình tự động của Spring Boot để chạy V3 trước test. `DriverManagerDataSource` chỉ dùng cho test nhỏ, không phải cấu hình pooling được khuyến nghị trong production.

### 7.3. Vì sao đây là upgrade test chứ không phải fresh-install test?

- Test **dừng ở V1** bằng cấu hình Flyway `target` trước khi tạo fixture.
- Fixture được chèn bằng **câu SQL hợp lệ của V1**, không sử dụng cột mới.
- Test tiếp tục dùng **cùng database** khi gọi Flyway đến bản mới nhất.
- Test so **tất cả trường cũ** cùng quy tắc backfill sau migration.
- Test gọi writer cũ và writer mới sau nâng cấp, xác minh default/constraint.
- Test chạy lại `migrate()` và `validate()` để bảo vệ history và dữ liệu.

Chạy riêng một lần `Flyway.configure().load().migrate()` trên database rỗng không thể tạo ra cùng bằng chứng.

### 7.4. Mức độ chứng minh của ví dụ

Bài test trên **không** chứng minh thời gian nâng cấp đủ ngắn cho bảng hàng triệu hàng, không chứng minh zero-downtime giữa hai cụm ứng dụng, không thử Kafka/HTTP, không kiểm tra mọi phiên bản baseline và không chứng minh mọi thứ đều an toàn khi mất điện đúng lúc DDL. Những rủi ro đó cần các bài test bổ sung với môi trường và dữ liệu thích hợp.

Mặt khác, bài test đã cung cấp bằng chứng mạnh hơn việc chỉ assert cột `currency_code` tồn tại: nó đối chiếu dữ liệu legacy, thứ tự migration, khả năng ghi của old/new writer và việc chạy lại migration không làm thay đổi dữ liệu.

## 8. Bổ sung bài test cho V2 → V3 với dữ liệu mới và cũ xen kẽ

Một đường nâng cấp V1 → V3 thành công vẫn có thể bỏ sót bug khi nâng từ V2: ở V2, code mới có thể đã ghi `EUR`, trong khi hàng cũ chưa được backfill còn `NULL`.

Một fixture V2 phù hợp:

```sql
-- Bảng đã ở V2, currency_code vẫn nullable.
INSERT INTO purchase_orders
    (id, customer_id, status, total_cents, created_at, currency_code)
VALUES
    ('00000000-0000-4000-8000-000000000101',
     '00000000-0000-4000-8000-000000000201',
     'NEW', 1250, TIMESTAMPTZ '2026-01-05T10:00:00Z', NULL),
    ('00000000-0000-4000-8000-000000000102',
     '00000000-0000-4000-8000-000000000201',
     'PAID', 3250, TIMESTAMPTZ '2026-01-06T10:00:00Z', 'EUR');
```

Sau khi chạy V3, cần assert:

| Order | Trước V3 | Sau V3 | Điều được bảo vệ |
| --- | --- | --- | --- |
| `...0101` | `currency_code = NULL` | `USD` | Hàng V1 chưa được backfill nay có giá trị đúng. |
| `...0102` | `currency_code = EUR` | `EUR` | Dữ liệu đã có không bị ghi đè thành USD. |

**Không** copy toàn bộ lớp test ở mục 7 rồi chỉ thay literal version; nên tạo helper harness nhận baseline `MigrationVersion`, fixture khác nhau và assertion riêng. Mỗi test cần database/schema sạch tương ứng: nếu nhiều test method chạy trong **cùng PostgreSQL container/schema**, một method đã migrate lên V3 có thể làm method “V2 baseline” không còn điểm xuất phát hợp lệ.

Các lựa chọn cô lập gồm một container riêng theo test/class, một database mới trong container được quản lý, hoặc schema riêng có cấu hình Flyway và datasource nhất quán. Đừng chỉ xóa hàng bằng `DELETE` rồi coi schema đã quay từ V3 về V2.

## 9. Thử constraint và tính toàn vẹn sau khi nâng cấp

Một schema mới đúng cần vừa bảo toàn dữ liệu cũ vừa **ngăn dữ liệu mới không hợp lệ**:

| Kiểm tra | Cách thử | Kỳ vọng |
| --- | --- | --- |
| `NOT NULL` của `currency_code` | Insert tường minh `NULL` vào currency sau V3 | PostgreSQL từ chối. |
| `CHECK` mã tiền tệ | Insert `'US'` hoặc `'usd'` | Bị từ chối theo regex ba chữ hoa. |
| Default cho old writer | Insert không liệt kê `currency_code` | Giá trị được gán `USD` theo hợp đồng legacy của ví dụ. |
| New writer | Insert `EUR` hợp lệ | Ghi được và đọc lại đúng. |
| Primary key | Insert hai row cùng ID | Hàng thứ hai bị từ chối. |
| `total_cents >= 0` cũ | Cố ghi số âm | Constraint V1 vẫn còn hiệu lực. |
| Data preservation | So snapshot old rows trước/sau | Không mất hàng, không thay amount/status/time/ID. |

Ví dụ thử vi phạm constraint bằng JDBC:

```java
assertThatThrownBy(() -> {
    try (Connection cn = ds.getConnection();
         PreparedStatement ps = cn.prepareStatement("""
                 insert into purchase_orders(
                     id, customer_id, status, total_cents,
                     created_at, currency_code
                 ) values (?, ?, 'NEW', 100,
                          TIMESTAMPTZ '2026-02-01T00:00:00Z', NULL)
                 """)) {
        ps.setObject(1, UUID.randomUUID());
        ps.setObject(2, UUID.randomUUID());
        ps.executeUpdate();
    }
}).isInstanceOf(SQLException.class);
```

Đoạn trích giả định đang ở test sau V3, `ds` là datasource test, AssertJ `assertThatThrownBy` có import tương ứng. Khi cần assert chính xác constraint bị vi phạm, có thể kiểm tra PostgreSQL SQLState hoặc tên constraint bằng `PSQLException`/metadata sau khi đã tách lỗi JDBC wrapper phù hợp. Không nên kiểm tra toàn bộ message tiếng Anh của driver vì dễ thay đổi giữa phiên bản.

**Một constraint test thất bại không đồng nghĩa dữ liệu cũ đã hỏng.** Cần tách test “schema ngăn input sai mới” khỏi test “migration bảo toàn dữ liệu đúng đã tồn tại”.

## 10. Xác minh tương thích ứng dụng cũ và mới theo expand–migrate–contract

Trong rolling deployment, một khoảng thời gian có thể tồn tại đồng thời **old app**, **new app** và **schema đang chuyển tiếp**. Bởi vậy schema mới cần được thiết kế theo thời gian, không chỉ ở trạng thái cuối.

```mermaid
sequenceDiagram
    participant O as Old app
    participant DB as PostgreSQL
    participant M as Migration runner
    participant N as New app
    O->>DB: INSERT order không có currency
    M->>DB: V2 ADD currency_code nullable
    O->>DB: INSERT theo kiểu cũ (vẫn hợp lệ)
    N->>DB: INSERT có currency_code
    M->>DB: V3 default + backfill + NOT NULL
    O->>DB: INSERT kiểu cũ nhận default USD
    N->>DB: INSERT với EUR hoặc USD rõ ràng
    Note over O,N: Chỉ giữ old writer nếu hợp đồng USD lịch sử vẫn đúng
```

Trong ví dụ, V3 vẫn có thể hỗ trợ old writer vì default USD đã được xác nhận. **Điều này không có nghĩa bất kỳ migration thêm NOT NULL nào cũng an toàn cho old app.** Khi không có default có ý nghĩa nghiệp vụ, phải giữ nullable cho đến khi old writer đã được gỡ hết hoặc triển khai một lớp tương thích khác.

### 10.1. Compatibility matrix tối thiểu

| Mốc triển khai | App V1 ghi thiếu currency | App V2 ghi currency | Reader V2 | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Schema V1 | Có | Không thể nếu cần cột mới | Chỉ tương thích nếu code hỗ trợ thiếu cột | Không deploy V2 giả định currency trước khi expand. |
| Schema V2 (cột nullable) | Có | Có | Phải xử lý hàng currency null hoặc có fallback đúng | Giai đoạn chuyển tiếp. |
| Schema V3 (default, backfill, NOT NULL) | Có, **vì V1 chỉ USD** | Có | Đọc mọi hàng có currency hợp lệ | Giai đoạn đã siết constraint. |

Tập compatibility phải được viết theo **hợp đồng thật** của code, không chỉ theo DDL. Ví dụ, reader V2 có thể không chịu được hàng `currency_code = NULL` dù database cho phép; khi đó cần chuẩn bị reader trước hoặc điều chỉnh thứ tự triển khai.

### 10.2. Vì sao cần test cả code cũ chứ không chỉ SQL “giống code cũ”?

Chạy câu `INSERT` cũ sau V3 là một kiểm tra cấu trúc hữu ích, nhưng chưa chứng minh toàn bộ ứng dụng cũ vẫn chạy:

- ORM cũ có thể dùng `select *` hoặc mapping yêu cầu số lượng cột khác.
- Query native cũ có thể bị ảnh hưởng khi đổi tên cột, index hoặc constraint.
- Code cũ có thể giả định giá trị enum/status không thay đổi.
- Trigger hoặc default có thể tạo side effect mà ứng dụng cũ không dự kiến.

Với thay đổi lớn hoặc triển khai không dừng ghi, nên có **consumer/contract integration test bằng artifact của bản ứng dụng cũ**, chạy against schema ở từng mốc. Chỉ sử dụng SQL mô phỏng writer cũ là bằng chứng hẹp hơn; phải ghi rõ giới hạn này trong báo cáo.

### 10.3. Bước contract phá vỡ tương thích cần được trì hoãn

Ví dụ nếu mục tiêu cuối là bỏ cột legacy `total_cents` để chuyển sang cấu trúc giá trị tiền tệ mới, **không drop cột ngay cùng lúc deploy reader mới** khi old app vẫn đọc nó. Quy trình thường là:

1. Expand: thêm cột/bảng/adapter mới ở trạng thái tương thích.
2. Migrate/backfill: điền dữ liệu mới, đối soát bất biến.
3. Deploy reader mới có thể đọc được cả dạng cũ/mới.
4. Chuyển writer sang ghi dạng mới, có thể dual-write ở một giai đoạn nếu thật sự cần.
5. Theo dõi dữ liệu và dừng hoàn toàn reader/writer cũ.
6. Contract: chỉ lúc đó mới xóa cột/constraint/index cũ theo kế hoạch.

Nếu có dual-write, phải kiểm tra trường hợp một write thành công và write kia thất bại; “hai cột được cập nhật trong cùng một DB transaction” khác với dual-write qua hai hệ thống độc lập. Với outbox/event schema, còn phải xét consumer cũ, replay và version payload.

## 11. Migration failure: PostgreSQL có transaction không có nghĩa mọi thứ tự rollback

PostgreSQL hỗ trợ nhiều thao tác DDL trong transaction. Flyway có thể chạy migration transactional khi loại statement và cấu hình cho phép. Tuy nhiên:

- Không phải tất cả DDL đều chạy được trong transaction thông thường, ví dụ `CREATE INDEX CONCURRENTLY`.
- Một migration chứa câu lệnh không transactional có thể để lại trạng thái trung gian khi lỗi.
- Lock timeout, deadlock, thiếu disk, quyền truy cập, dữ liệu vi phạm constraint và deploy song song đều có thể làm migration thất bại.
- Có thể có thay đổi ngoài database trong script/hook, vốn không được rollback cùng transaction DB.

Vì vậy, “migration thất bại thì database tự quay lại 100%” là một kết luận **không an toàn**.

### 11.1. Test failure-path hữu ích

Ví dụ thêm unique constraint cho cột business key mà schema cũ cho phép trùng:

```sql
-- Giả định migration mới muốn unique external_ref.
ALTER TABLE purchase_orders
    ADD CONSTRAINT uk_purchase_external_ref
    UNIQUE (external_ref);
```

Đoạn trên là **tình huống giả định**: schema V1–V3 trong bài chưa có `external_ref`, vì vậy muốn thử thật cần một baseline khác hoặc migration bổ sung tạo cột đó trước. Đừng copy trực tiếp câu SQL này vào V3 minh họa.

Trong database cũ có hai row cùng `external_ref`, việc tạo unique constraint phải bị từ chối (hoặc dữ liệu cần được xử lý theo chính sách hợp lệ trước đó). Test có thể kiểm tra:

1. Migration báo đúng lỗi dữ liệu và không âm thầm xóa một bản ghi để “thành công”.
2. History phản ánh trạng thái thất bại theo cơ chế Flyway và PostgreSQL/version đang dùng.
3. Dữ liệu nguồn vẫn được đối soát; nếu có thay đổi nửa chừng, báo rõ trạng thái và kế hoạch phục hồi.
4. Sau khi có một migration sửa dữ liệu được duyệt hoặc chính sách dedup đúng, nâng cấp lại theo quy trình kiểm soát.

**Không tự dùng `repair()` hoặc `clean()` trên dữ liệu production** để làm pipeline xanh. `clean()` có thể xóa schema objects và dữ liệu; test harness chỉ được dọn **database test do nó sở hữu**.

### 11.2. Kiểm tra tính lặp lại: phân biệt no-op migrate với script idempotent

Sau khi một versioned migration thành công, Flyway sẽ không thông thường chạy lại cùng version trong các lần `migrate()` sau. Test gọi migrate lần hai rồi dữ liệu giữ nguyên chứng minh **history và cơ chế orchestration** hoạt động trong kịch bản đó.

Điều ấy **không chứng minh từng file SQL tự idempotent nếu bị chạy hai lần bằng công cụ khác**. Ví dụ `ALTER TABLE ... ADD COLUMN currency_code` có thể lỗi khi chạy hai lần. Với migration versioned, không bắt buộc mọi DDL phải có `IF NOT EXISTS`; điều quan trọng là history không bị sửa, deployment áp dụng đúng một lần, và có chiến lược phục hồi sau các trường hợp thất bại một phần.

## 12. Schema drift: database cũ không giống lịch sử công bố

Một môi trường production có thể bị thay đổi bằng thao tác thủ công:

- Một cột được thêm trực tiếp nhưng không có record Flyway.
- Index/constraint bị xóa tạm để xử lý sự cố rồi không được khôi phục.
- Column type khác ở một tenant hoặc môi trường.
- Script V1 bị chỉnh sau khi deploy.
- Schema history có version không tồn tại trong artifact ứng dụng hiện tại.

Một test nâng cấp từ V1 được tạo **sạch bằng script V1 hiện tại** sẽ không tự tái hiện tất cả kiểu drift đã tồn tại trong production.

### 12.1. Hai nguồn baseline và mục đích của chúng

| Nguồn baseline | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Replay migration cũ từ artifact đã phát hành** | Dễ tự động hóa, dữ liệu giả an toàn, xác định được version path | Không có drift ngoài kế hoạch và có thể thiếu dữ liệu edge case thực. |
| **Snapshot đã ẩn danh/tối giản hóa từ môi trường cũ** | Gần cấu trúc và phân bố dữ liệu ngoài thực tế hơn | Có rủi ro PII, quyền truy cập, kích thước, extensions và dữ liệu nhạy cảm. |

Trong hệ thống rủi ro cao, có thể dùng cả hai: CI chạy replay + fixture đối chứng ở mỗi PR; một job kiểm chứng nâng cấp trên snapshot đã xử lý bảo mật chạy trước phát hành. **Không sao chép trực tiếp database production đầy đủ về CI công khai**, không bỏ qua anonymization và quyền truy cập chỉ vì test migration cần dữ liệu “thật”.

### 12.2. Không đánh tráo checksum bằng cách sửa script lịch sử

Khi phát hiện V1 tại local khác V1 production, phải xác định nguyên nhân và tạo quy trình điều chỉnh có kiểm soát. Việc đổi Flyway checksum/history để che khác biệt có thể làm mất khả năng giải thích schema đã được tạo như thế nào. Một báo cáo migration test đáng tin cần ghi version, tên script, checksum hoặc fingerprint phù hợp, database image/version và commit.

## 13. Dữ liệu lớn: migration nhanh trên 2 hàng chưa chứng minh an toàn production

Ví dụ test ở mục 7 chủ yếu là **correctness test**. Production có 50 triệu hàng có các vấn đề khác:

- `UPDATE ... WHERE currency_code IS NULL` có thể lock nhiều row, tạo WAL lớn, tăng replication lag.
- Thêm constraint/index có thể giữ lock hoặc scan bảng lâu.
- Một transaction backfill quá lớn có thể kéo dài rollback và gây timeout.
- Long-running reader/writer có thể chặn DDL.
- Chạy nhiều instance ứng dụng đồng thời thực thi migration có thể tranh chấp lock hoặc làm startup chậm.

### 13.1. Backfill theo batch và restartability

Khi dữ liệu lớn, có thể tách thành:

1. Migration DDL mở rộng schema, giữ tương thích.
2. Job backfill idempotent theo batch, có cursor/progress/metrics và điều kiện chỉ cập nhật hàng cần thiết.
3. Job đối soát số hàng, null count và các tổng nghiệp vụ.
4. Migration đặt constraint sau khi dữ liệu đã hoàn tất và writer cũ được quản lý.

Ví dụ điều kiện update restart-safe:

```sql
UPDATE purchase_orders
SET currency_code = 'USD'
WHERE currency_code IS NULL;
```

Đoạn trên chỉ **idempotent về giá trị** trong giả định V1 chỉ USD; khi chạy lại, nó không thay hàng đã có currency. Nhưng nếu chạy toàn bảng rất lớn, câu lệnh vẫn có thể gây lock/WAL/scan đáng kể. Batch phải được giới hạn rõ theo ID hoặc cách chia ổn định, có retry/backoff và kiểm tra progress; không chỉ thêm `LIMIT` vào một câu `UPDATE` PostgreSQL rồi kỳ vọng cú pháp SQL giống `SELECT`.

### 13.2. Các phép đo cần tách khỏi correctness CI

| Thuộc tính | Ví dụ phép đo | Nơi kiểm tra |
| --- | --- | --- |
| Tính đúng | Không mất ID, số hàng, amount, status | CI migration integration test. |
| Độ lớn batch | Số rows/batch, duration, retry rate | Backfill job test/benchmark. |
| Lock impact | Wait time, lock modes, blocked queries | Staging/performance rehearsal. |
| WAL/replication | WAL generated, replica lag, disk growth | Môi trường dữ liệu đại diện. |
| Migration runtime | Thời gian nâng V1/V2 lên V3 với nhiều bản ghi | Pre-release performance rehearsal. |
| Recovery | Dừng giữa batch, chạy lại không phá dữ liệu | Fault-injection test riêng. |

Không đặt một ngưỡng runtime millisecond quá chặt cho migration test chạy trên CI chia sẻ tài nguyên, vì nó dễ flaky mà không dự đoán được tác động trên production. CI correctness nên có timeout chống treo; kế hoạch rollout cần rehearsal hiệu năng trên dữ liệu đại diện.

## 14. Kiểm thử schema mới với ứng dụng Spring Boot và ORM

Ví dụ JUnit trực tiếp ở mục 7 không khởi tạo application context. Sau khi migration thành công, vẫn cần bài test ở tầng **Spring service/repository** để kiểm tra mapping JPA/JDBC và transaction nghiệp vụ.

### 14.1. Tách quyền sở hữu migration khỏi startup Spring

Nếu `@SpringBootTest` auto-run Flyway khi context khởi tạo, có hai kiểu harness hợp lệ:

- **Test A – orchestration/schema upgrade:** JDBC + Flyway + Testcontainers tự quản lý database và thứ tự migration như mục 7, không cho Spring auto-migrate trước khi seed V1.
- **Test B – application compatibility:** sử dụng một database đã nâng cấp được cấp vào Spring context, để application hoạt động với schema V3, đồng thời kiểm tra query/transaction/business behavior. Việc khởi tạo context và datasource cần được sắp xếp để không auto-migrate sai thời điểm.

Khi muốn chạy cả hai trong một vòng lifecycle, có thể dùng cơ chế initializer/test extension cấp database và thực hiện upgrade **trước khi Spring context được refresh**, hoặc tạo harness launcher riêng. Nếu chỉ viết:

```java
@SpringBootTest
@Test
void upgradeTest() {
    // Tạo dữ liệu V1 ở đây...
}
```

thì rất có thể đã quá muộn: Flyway auto-configuration có thể chạy V3 ngay khi context được dựng, trước body của test method. **Không** dùng `spring.flyway.enabled=false` một cách tùy tiện rồi quên khôi phục migration trong test application compatibility; hãy ghi rõ ai thực hiện migration ở từng bài test.

### 14.2. Những assertion ứng dụng sau migration

Với `@SpringBootTest` nối datasource schema V3:

1. Repository JPA đọc được order legacy bằng ID; `Instant`, enum status và amount không đổi.
2. Service xử lý được order legacy `currency_code = USD` mà không có `NullPointerException` hoặc lỗi mapping.
3. HTTP `GET /orders/{id}` trả representation mới đúng, không mất dữ liệu lịch sử.
4. Service tạo order EUR qua transaction thật và hàng mới lưu `EUR`; truy vấn từ connection độc lập nhìn thấy sau commit.
5. Nếu hệ thống publish event/outbox, payload schema và consumer có khả năng đọc các bản ghi legacy; đây là contract riêng cần test khi thuộc phạm vi.
6. Validation/constraint bảo vệ input null/sai nhưng **không** chặn luồng ghi của ứng dụng cũ trong các giai đoạn còn hỗ trợ.

**Cẩn thận với `@Transactional` ở test method:** một test-managed transaction rollback cuối test có thể làm query nhìn thấy hàng chưa commit rồi cho kết quả xanh giả. Với bài cần chứng minh transaction service đã commit, gọi service từ test không mang transaction, hoặc quản lý `TestTransaction` có chủ đích; dọn fixture theo ID sau khi đã quan sát trạng thái commit thực.

## 15. Tổ chức CI để tránh “test có chạy nhưng đường upgrade không được chạy”

Một pipeline đủ tốt cần minh bạch về **baseline**, **đường nâng cấp** và **bằng chứng**:

```text
Pipeline: schema-upgrade-integration
  - PostgreSQL image/version pinned theo dự án
  - Test path: V1 -> V2 -> V3
  - Test path: V2 -> V3
  - Fresh install V1 -> V3 (job riêng)
  - Đối soát row count / ID / value / constraints
  - App compatibility smoke (job riêng hoặc stage tiếp)
  - JUnit report + Flyway history + DB logs khi fail
```

Đây là mẫu bố cục job, **không** phải một đoạn cấu hình CI thực thi độc lập.

### 15.1. Bảo đảm isolation của từng path

Nếu ba test cùng dùng một database:

1. Test fresh install chạy đến V3.
2. Test upgrade V1 muốn chạy `target(V1)` trên database đó.
3. Lịch sử đã ở V3 nên test thứ hai không còn tiền đề.

Không cố “quay V3 về V1” bằng xóa Flyway history hoặc `clean()` trong cùng database dùng chung. Tốt hơn là cấp **một schema/database sạch cho từng path** hoặc tách test container và quản lý lifecycle rõ. Có thể tái sử dụng container engine để tiết kiệm startup, nhưng mỗi test path phải có boundary đủ sạch và Flyway history độc lập.

### 15.2. Lưu thông tin chẩn đoán

Khi upgrade fail, lưu:

| Bằng chứng | Câu hỏi được trả lời |
| --- | --- |
| JUnit/test report | Bài test/đường nâng cấp nào thất bại? |
| Flyway migration log/history | V1/V2/V3 nào đã chạy, checksum và lỗi ở script nào? |
| PostgreSQL container stdout/stderr | Database có sẵn sàng, có lỗi engine/permission/disk không? |
| PostgreSQL version, image digest, driver và Flyway version | CI có tái hiện được môi trường không? |
| Snapshot/aggregate dữ liệu giả trước và sau | Có mất/sai dữ liệu hay constraint thay đổi không? |
| SQLState/constraint name | Lỗi là syntax, unique, foreign key, not-null hay quyền? |
| Thời gian/locks/backfill progress | Failure do data quality hay tài nguyên/khóa? |

Lưu artifact có quyền đọc phù hợp và retention có giới hạn. Không xuất mật khẩu, token, dữ liệu khách hàng hay snapshot production chưa được anonymize vào CI console. Nếu lỗi xảy ra trước khi PostgreSQL container được tạo, ưu tiên Docker/Testcontainers startup logs; không giả định có `docker logs` để đọc.

### 15.3. Cổng merge/release phù hợp

Khi một pull request thêm migration, tối thiểu nên chạy **fresh install** và **một hoặc nhiều đường nâng cấp có dữ liệu**, không chỉ kiểm tra cú pháp SQL. Với thay đổi phá vỡ compatibility hoặc backfill lớn, cần thêm rehearsal trước release. Nếu job pass nhưng không thực thi test upgrade (ví dụ thiếu tag, class naming pattern sai hoặc container bị skip), báo cáo phải chỉ rõ số test chạy để tránh một “green build” vô nghĩa.

## 16. Các anti-pattern làm upgrade test xanh giả

1. **Chỉ chạy migration trên DB rỗng.** Bỏ qua null, dữ liệu lạ, khóa ngoại và backfill.
2. **Seed fixture sau khi đã migrate lên bản mới.** Không thực sự kiểm tra old → new.
3. **Tự tạo lại schema cũ bằng DDL viết lại cho test.** Có thể khác với artifact V1 thật đã deploy.
4. **Đặt `hibernate.hbm2ddl.auto=create` hoặc `create-drop`.** ORM có thể xóa/tạo schema thay vì Flyway nâng cấp dữ liệu.
5. **Dùng H2 cho SQL PostgreSQL-specific.** Có thể bỏ sót dialect, khóa, type và constraint khác biệt.
6. **Chỉ so số hàng.** Không phát hiện amount, status hoặc key bị thay đổi.
7. **Backfill default mang tính đoán mò.** Gán USD cho mọi đơn chỉ vì muốn `NOT NULL` pass khi dữ liệu có nhiều currency.
8. **Chạy test mới trên schema V3 rồi tuyên bố code cũ tương thích.** Phải có bài kiểm tra old writer/reader thực theo mốc hỗ trợ.
9. **Sửa migration V1 lịch sử hoặc dùng `repair()` để che drift.** Có thể khiến fresh install và production upgrade đi qua hai schema không giống nhau.
10. **Giả định mọi DDL rollback nguyên tử.** Non-transactional migration, side effect và crash có thể để lại trạng thái trung gian.
11. **Chạy nhiều đường upgrade trên cùng schema không reset version.** Một path có thể bị “skip” vì history đã ở bản cuối.
12. **Nhầm `flush` với `commit` trong test Spring.** Test nhìn thấy dữ liệu chưa commit hoặc rollback ở cuối.
13. **Chỉ test trên hai hàng rồi kết luận zero downtime.** Cần lock/performance rehearsal cho bảng lớn.
14. **Không kiểm tra khi chạy lại migration.** Bỏ sót lỗi lịch sử/checksum hoặc side effect của repeatable migrations.
15. **Đăng logs/snapshot có dữ liệu production lên artifact công khai.** Vi phạm an toàn dữ liệu và không cần thiết cho correctness test.

## 17. Bài tập tình huống

### Tình huống A — Migration thành công trên DB mới nhưng fail ở production

Team viết:

```sql
ALTER TABLE purchase_orders
ADD COLUMN currency_code VARCHAR(3) NOT NULL;
```

Database mới không có hàng nên DDL chạy được. Production có một triệu order cũ, không có currency.

**Câu hỏi:** sai lầm kiểm thử là gì?

**Gợi ý:** chỉ test fresh install, không test upgrade có dữ liệu. Cần expand nullable, backfill theo nguồn nghiệp vụ đáng tin, sau đó đặt default/constraint theo chiến lược rolling deployment. Viết test từ V1 đã seed order rồi chạy V2/V3 và so dữ liệu.

### Tình huống B — Backfill ghi đè đơn EUR

Sau khi V2 đã deploy, một số writer mới lưu `EUR`. V3 có:

```sql
UPDATE purchase_orders SET currency_code = 'USD';
```

**Câu hỏi:** tại sao migration hoàn tất không ném lỗi mà hệ thống vẫn sai?

**Gợi ý:** SQL cập nhật cả hàng đã có currency; constraint chỉ kiểm tra format và không phát hiện giá trị đổi từ EUR thành USD. Cần `WHERE currency_code IS NULL` khi hợp đồng cho phép, fixture V2 trộn null/EUR và assertion toàn bộ dữ liệu trước–sau.

### Tình huống C — Rolling deployment làm old app không insert được

V3 thêm `NOT NULL` nhưng không có default. Old app vẫn chỉ insert `id, customer_id, status, total_cents, created_at`.

**Gợi ý:** old writer sẽ thiếu giá trị bắt buộc và nhận lỗi. Nếu old app chỉ ghi USD như hợp đồng ví dụ, default có thể là biện pháp tương thích; nếu không thể suy currency an toàn, phải trì hoãn constraint hoặc triển khai compat layer/chuyển writer trước. Test old app SQL sau V3 thay vì chỉ test new app.

### Tình huống D — Test nâng V1 chỉ test trên V3

`@SpringBootTest` tự chạy Flyway trước `@Test`. Trong test body, nhóm chèn order rồi gọi `flyway.migrate()` lần nữa.

**Gợi ý:** test chưa bao giờ chèn dữ liệu dưới schema V1. Phải điều khiển migration **trước khi Spring context auto-upgrade**, ví dụ dùng JUnit/Testcontainers/Flyway trực tiếp như mục 7 hoặc một initializer riêng có thứ tự rõ.

### Tình huống E — Migrate lại xanh nhưng câu SQL không chạy được hai lần

Lần đầu V2 thêm cột thành công. Lần thứ hai `Flyway.migrate()` không làm gì và pass. Người viết kết luận SQL `ALTER TABLE ADD COLUMN` “idempotent”.

**Gợi ý:** chỉ chứng minh versioned migration được history điều phối để không chạy lại. Tính idempotent nếu chạy file SQL thủ công hai lần là khái niệm khác; không đánh đồng hai điều.

### Tình huống F — Migration mới thêm unique constraint, dữ liệu cũ trùng key

Môi trường local không có hàng trùng nên pass; môi trường legacy có nhiều row cùng external reference.

**Gợi ý:** thêm fixture duplicate **hợp lệ theo schema cũ** ở một test failure-path, xác minh migration dừng có kiểm soát. Nếu nghiệp vụ cần dedup, phải có rule xác định record giữ lại, đối soát dữ liệu và thực hiện trước constraint; không dùng `repair()` để bỏ qua.

### Tình huống G — PostgreSQL có hàng triệu order, CI pass trong 1 giây

Một câu backfill cập nhật mọi row trong một transaction; staging ghi nhận replication lag và lock contention.

**Gợi ý:** correctness test nhỏ không dự đoán lock/WAL/time của production. Thiết kế batch/restartability, benchmark trên dữ liệu đại diện, đo lock/replication và có rollback/forward-fix plan được diễn tập trước release.

### Bài thực hành tổng hợp

Hãy mở rộng ví dụ V1–V3 theo các yêu cầu:

1. **Đường V1 → V3:** seed ít nhất 5 order cũ có status/amount/time khác nhau; assert giữ nguyên mọi field cũ và tất cả currency đúng.
2. **Đường V2 → V3:** seed một hàng `NULL`, một hàng `EUR`, một hàng `USD`; khẳng định chỉ hàng null được backfill.
3. **Constraint test:** trên V3 thử currency null/giá trị sai và xác nhận PostgreSQL từ chối bằng loại lỗi phù hợp; thử old writer không ghi currency để kiểm tra default.
4. **Compatibility test:** chạy câu SQL hoặc artifact app V1 và app V2 trên đúng mốc schema được hỗ trợ; ghi rõ điều gì mỗi bản có thể đọc/ghi.
5. **Rerun/history:** migrate lại, validate, so snapshot; giả lập một checksum mismatch trong database **test riêng** và quan sát việc validate báo lỗi.
6. **Scale rehearsal:** mô tả kế hoạch backfill 10 triệu rows với batch nhỏ, retry, progress metrics và assertion đối soát, không nhất thiết chạy tải thật trong PR CI.

Với từng bài, ghi **Given – When – Then**, migration version khởi đầu, state dữ liệu **trước** nâng cấp, phiên bản PostgreSQL và loại bằng chứng có thể quan sát. Nêu rõ các điều chưa được chứng minh, đặc biệt hiệu năng production và khả năng chịu lỗi khi crash.

## 18. Checklist kiểm chứng nâng cấp trước khi đưa vào CI

- [ ] Đã xác định những đường version upgrade được hỗ trợ và artifact migration lịch sử.
- [ ] Test thực sự dừng ở schema version cũ **trước khi seed dữ liệu**.
- [ ] Fixture hợp lệ theo schema cũ, gồm bản ghi đối chứng/edge case và dữ liệu liên quan qua FK khi cần.
- [ ] Các câu SQL/migration chạy trong test đúng file/version triển khai thật, không phải bản sao được viết lại.
- [ ] PostgreSQL version, extension, driver và Flyway/Liquibase được quản lý phù hợp với production.
- [ ] Đã đối chiếu số hàng, ID, business key, amount, status, timestamp và dữ liệu không được phép đổi.
- [ ] Backfill theo quy tắc nghiệp vụ được xác nhận, không gán default đoán mò.
- [ ] Với phiên bản trung gian, các giá trị đã tồn tại không bị backfill ghi đè.
- [ ] Các constraint và index mới được kiểm tra bằng dữ liệu hợp lệ/bất hợp lệ.
- [ ] Đã kiểm tra old writer và new writer theo compatibility matrix khi triển khai rolling.
- [ ] Đã phân biệt fresh install, upgrade có dữ liệu và application compatibility.
- [ ] Flyway history/`validate` phản ánh đúng các version; migrate lặp lại không làm thay đổi dữ liệu bất ngờ.
- [ ] Không dùng `repair`, `baselineOnMigrate` hoặc `clean` để che lỗi trong test upgrade.
- [ ] Có test failure-path khi dữ liệu cũ vi phạm constraint mới và cách phục hồi có kiểm soát.
- [ ] Có chiến lược cô lập database/schema cho từng đường nâng cấp, không dùng chung history đã lên version cuối.
- [ ] Test application sau nâng cấp kiểm tra ORM/API và commit đúng ranh giới, không nhầm `flush` với `commit`.
- [ ] Với bảng lớn, có rehearsal backfill/locks/disk/WAL/replication ngoài correctness CI.
- [ ] CI lưu logs, versions, migration history và report có thể tái hiện, không lộ secrets hoặc dữ liệu production.
- [ ] Đã xác định **bằng chứng nào còn thiếu** trước khi cho phép deploy release.

## Kết luận

Kiểm thử nâng cấp schema đáng tin phải bắt đầu từ **database cũ đã có dữ liệu** rồi mới áp dụng migration mới. Với Flyway và PostgreSQL Testcontainers, ta có thể dừng ở V1, tạo order theo hợp đồng cũ, nâng qua V2–V3 và đối chiếu toàn bộ dữ liệu, default, constraint, writer cũ/mới và migration history. Điều quan trọng là không đánh đồng một migration “chạy không lỗi” với sự đúng đắn nghiệp vụ, không đánh đồng fresh install với upgrade, và không đánh đồng correctness trên dataset nhỏ với zero-downtime production. Khi bổ sung compatibility matrix, test failure-path, đối soát dữ liệu, chiến lược expand–migrate–contract và giám sát CI, nhóm có thể phát hành schema an toàn hơn mà vẫn bảo vệ các luồng tích hợp của API, service, persistence và messaging.
