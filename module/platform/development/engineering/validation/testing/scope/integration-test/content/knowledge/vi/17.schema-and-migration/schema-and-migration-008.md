# Đối chiếu schema thực tế với mapping và truy vấn ứng dụng

## Mục tiêu học tập

Một ứng dụng Spring Boot có thể khởi động thành công, các entity Java trông đúng và một số repository test vẫn xanh, nhưng vẫn lỗi khi chạy trên database thật: cột đã đổi tên, kiểu `NUMERIC` mất chữ số thập phân, foreign key không được tạo, truy vấn native dùng tên bảng cũ hoặc một index quan trọng biến mất sau migration. Nguyên nhân là **schema thực tế**, **mapping ORM** và **truy vấn mà ứng dụng thực thi** không còn thống nhất.

Bài học này thuộc chương **Schema và migration** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu chung của module là kiểm thử tích hợp các tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài; bài này tập trung chứng minh sự khớp nhau giữa migration, PostgreSQL, JPA/Hibernate và các đường truy vấn nghiệp vụ. Chúng ta dùng JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và dữ liệu cô lập để bộ test chạy ổn định trong CI.

Học xong, bạn có thể:

- Phân biệt **schema mong đợi**, **schema vật lý sau migration** và **mapping/SQL thực thi**.
- Thiết kế kiểm thử đối chiếu ba nguồn này, thay vì chỉ dựa vào việc Spring khởi động hoặc Hibernate `validate`.
- Đọc và kiểm tra bảng, cột, kiểu, `NULL/NOT NULL`, precision/scale, khóa, constraint và index trong PostgreSQL.
- Viết test round-trip qua JPA, kiểm SQL trực tiếp qua `JdbcTemplate` và xác minh JPQL/native query thực sự trả dữ liệu đúng.
- Phát hiện schema drift, migration thiếu, lệch naming strategy, khác biệt H2/PostgreSQL và sai khác giữa môi trường local với CI.
- Kiểm thử nâng cấp schema có dữ liệu lịch sử, cùng chiến lược expand–migrate–contract khi triển khai nhiều phiên bản ứng dụng.

## 1. Ba nguồn sự thật phải được đối chiếu

Xét chức năng thu phí định kỳ: mỗi `Subscription` thuộc một `Organization`, có mã tham chiếu, số tiền, trạng thái và ngày tính phí tiếp theo.

~~~mermaid
flowchart LR
    M["Migration đã áp dụng"] --> D["Schema vật lý trong PostgreSQL"]
    E["Entity JPA / Hibernate mapping"] --> Q["SQL do ORM tạo"]
    R["JPQL, derived query, native SQL"] --> Q
    Q --> D
    D --> A["Dữ liệu đọc/ghi thật"]
    A --> C["Hợp đồng API / nghiệp vụ"]
~~~

Các nguồn cần hiểu đúng:

| Nguồn | Ví dụ | Được coi là đúng khi nào? |
| --- | --- | --- |
| Migration (`Flyway`/`Liquibase`) | `CREATE TABLE subscriptions (...)`, `ALTER TABLE ...` | File migration đã chạy **đúng phiên bản, đúng schema, đúng database** |
| Schema vật lý | `information_schema` và `pg_catalog` | Bảng/cột/constraint/index thực sự tồn tại như mong đợi |
| Mapping ORM | `@Table`, `@Column`, `@JoinColumn`, `@Enumerated` | Hibernate sinh SQL đúng; dữ liệu round-trip qua JDBC/JPA vẫn đúng |
| Query ứng dụng | Derived query, JPQL, native query, view/stored function | Query chạy được trên schema vừa migration và trả đúng tập kết quả |
| Contract nghiệp vụ | “Mã duy nhất trong tổ chức”, “tiền giữ hai số lẻ” | Constraint và luồng service/API thực thi đúng |

**Không có một phép kiểm nào bao phủ tất cả.** `spring.jpa.hibernate.ddl-auto=validate` hữu ích để phát hiện nhiều sai lệch về bảng/cột/kiểu, nhưng mức xác minh constraint, index, default, check, collation hoặc query native phụ thuộc provider/phiên bản và không nên được giả định là đầy đủ. Ngược lại, chỉ query catalog thấy cột tồn tại chưa chứng minh Hibernate đang đọc đúng cột ấy.

## 2. Hợp đồng dữ liệu ví dụ

Hệ thống quản lý gói đăng ký có hai bảng: `organizations` và `subscriptions`.

| Trường vật lý | Kiểu PostgreSQL | Ràng buộc và ý nghĩa |
| --- | --- | --- |
| `organizations.id` | `BIGINT` identity | Khóa chính |
| `organizations.name` | `VARCHAR(120)` | Không được null |
| `subscriptions.id` | `BIGINT` identity | Khóa chính |
| `subscriptions.organization_id` | `BIGINT` | Không null; FK tới `organizations(id)` |
| `subscriptions.external_ref` | `VARCHAR(64)` | Không null; duy nhất trong mỗi tổ chức |
| `subscriptions.billing_amount` | `NUMERIC(14,2)` | Không null; tiền có hai chữ số thập phân |
| `subscriptions.status` | `VARCHAR(24)` | Chỉ nhận `ACTIVE`, `PAUSED`, `CANCELLED` |
| `subscriptions.next_billing_at` | `TIMESTAMPTZ` | Có thể null; thời điểm tiếp theo, lưu theo instant |

Ứng dụng có truy vấn nghiệp vụ “tìm subscription đang hoạt động của một tổ chức đến hạn tính phí trước một thời điểm”. Truy vấn này cần đúng association, kiểu thời gian, enum, điều kiện và index phù hợp.

~~~mermaid
erDiagram
    ORGANIZATIONS ||--o{ SUBSCRIPTIONS : "organization_id"
    ORGANIZATIONS {
        BIGINT id PK
        VARCHAR name
    }
    SUBSCRIPTIONS {
        BIGINT id PK
        BIGINT organization_id FK
        VARCHAR external_ref
        NUMERIC billing_amount
        VARCHAR status
        TIMESTAMPTZ next_billing_at
    }
~~~

Quy tắc nghiệp vụ còn yêu cầu unique theo **cặp** `(organization_id, external_ref)`. Hai tổ chức khác nhau được dùng cùng `external_ref`, nhưng một tổ chức không được tạo hai subscription cùng mã. Nếu migration nhầm thành `UNIQUE(external_ref)`, những test chỉ tạo dữ liệu cho một tổ chức khó phát hiện lỗi.

## 3. Migration SQL minh họa cho PostgreSQL

Một migration `V1__create_subscriptions.sql` trong một project Flyway có thể chứa:

~~~sql
CREATE TABLE organizations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE subscriptions (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    external_ref VARCHAR(64) NOT NULL,
    billing_amount NUMERIC(14, 2) NOT NULL,
    status VARCHAR(24) NOT NULL,
    next_billing_at TIMESTAMP WITH TIME ZONE,

    CONSTRAINT fk_subscriptions_organization
        FOREIGN KEY (organization_id)
        REFERENCES organizations(id),

    CONSTRAINT uq_subscriptions_org_ref
        UNIQUE (organization_id, external_ref),

    CONSTRAINT ck_subscriptions_status
        CHECK (status IN ('ACTIVE', 'PAUSED', 'CANCELLED'))
);

CREATE INDEX idx_subscriptions_due
    ON subscriptions(organization_id, status, next_billing_at);
~~~

Điểm cần đọc chính xác:

- `TIMESTAMP WITH TIME ZONE` là cách viết dài của PostgreSQL `TIMESTAMPTZ`. PostgreSQL lưu thời điểm, không lưu nguyên nhãn múi giờ mà client đã gửi. Mapping với Java `Instant` cần được kiểm bằng giá trị thời gian thực tế.
- PostgreSQL tạo index để hỗ trợ `PRIMARY KEY` và `UNIQUE`, nhưng **không tự thêm index trên cột ở phía tham chiếu chỉ vì có foreign key**.
- `CHECK` giới hạn status ở database, bảo vệ cả đường ghi JDBC/native SQL nằm ngoài JPA.
- Composite unique không đồng nghĩa với unique riêng `external_ref`.
- Index `(organization_id, status, next_billing_at)` được chọn theo truy vấn dự kiến; có tồn tại index không đồng nghĩa PostgreSQL sẽ dùng nó cho mọi dataset.

Ví dụ dùng cú pháp PostgreSQL. Nếu production sử dụng MySQL, SQL Server hoặc Oracle, cần dùng đúng DDL và catalog của hệ quản trị đó; kiểm thử H2 ở compatibility mode không được coi là tương đương tuyệt đối.

### Migration là một lịch sử có thứ tự

Trong dự án thực tế, các file migration thường tồn tại qua nhiều phiên bản. Một migration có thể bổ sung cột, đổi type, tạo index hoặc chuyển dữ liệu. Test đối chiếu schema phải chạy **toàn bộ lịch sử áp dụng có liên quan**, không chỉ tạo bảng trực tiếp bằng Hibernate và tuyên bố migration hợp lệ.

Khi dùng Flyway:

1. Test khởi tạo database sạch.
2. Flyway áp dụng migration đúng thứ tự.
3. Hibernate khởi tạo với `ddl-auto=validate`.
4. Repository thực ghi/đọc và query nghiệp vụ.
5. Các assertion schema/catalog kiểm điều Hibernate không cam kết xác minh.

Nếu migration lỗi, test nên **thất bại tại bootstrap**, thay vì tự chữa bằng `ddl-auto=create` hoặc `update`.

## 4. Mapping JPA tham chiếu để đối chiếu

### 4.1. Organization

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "organizations")
public class OrganizationEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id")
    private Long id;

    @Column(name = "name", nullable = false, length = 120)
    private String name;

    protected OrganizationEntity() {}

    public OrganizationEntity(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
~~~

### 4.2. Subscription

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import jakarta.persistence.*;

enum SubscriptionStatus {
    ACTIVE, PAUSED, CANCELLED
}

@Entity
@Table(
    name = "subscriptions",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_subscriptions_org_ref",
        columnNames = {"organization_id", "external_ref"})
)
public class SubscriptionEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id")
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "organization_id",
        nullable = false,
        foreignKey = @ForeignKey(
            name = "fk_subscriptions_organization"))
    private OrganizationEntity organization;

    @Column(name = "external_ref", nullable = false, length = 64)
    private String externalRef;

    @Column(
        name = "billing_amount",
        nullable = false, precision = 14, scale = 2)
    private BigDecimal billingAmount;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private SubscriptionStatus status;

    @Column(name = "next_billing_at")
    private Instant nextBillingAt;

    protected SubscriptionEntity() {}

    public SubscriptionEntity(
            OrganizationEntity organization,
            String externalRef,
            BigDecimal billingAmount,
            SubscriptionStatus status,
            Instant nextBillingAt) {
        this.organization = organization;
        this.externalRef = externalRef;
        this.billingAmount = billingAmount;
        this.status = status;
        this.nextBillingAt = nextBillingAt;
    }

    public Long getId() { return id; }
    public OrganizationEntity getOrganization() { return organization; }
    public String getExternalRef() { return externalRef; }
    public BigDecimal getBillingAmount() { return billingAmount; }
    public SubscriptionStatus getStatus() { return status; }
    public Instant getNextBillingAt() { return nextBillingAt; }
}
~~~

Từng annotation có vai trò riêng:

| Mapping | Giả định cần đối chiếu với schema |
| --- | --- |
| `@Table(name="subscriptions")` | Tên bảng, schema và quyền truy cập đúng |
| `@Column(name="external_ref")` | Cột vật lý, kiểu VARCHAR, length |
| `@Column(precision=14,scale=2)` | SQL thực có `NUMERIC(14,2)` |
| `@Enumerated(STRING)` | Giá trị raw trong DB là `ACTIVE`, không phải ordinal `0` |
| `@JoinColumn(name="organization_id")` | FK nằm ở bảng `subscriptions` và trỏ đúng PK |
| `@UniqueConstraint` | Thể hiện ý định ở mapping; cần xác minh unique thật sau migration |
| `Instant` | JDBC/Hibernate chuyển đổi đúng instant và precision |
| `GenerationType.IDENTITY` | Khóa được DB cấp, phù hợp identity DDL |

Các annotation về constraint cũng có thể được ORM dùng khi **tự sinh schema**, nhưng trong quy trình migration-first, **DDL đang chạy** mới quyết định database có thực thi constraint hay không.

### 4.3. Repository và truy vấn nghiệp vụ

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface OrganizationRepository
        extends JpaRepository<OrganizationEntity, Long> {
}

interface SubscriptionRepository
        extends JpaRepository<SubscriptionEntity, Long> {

    Optional<SubscriptionEntity> findByExternalRef(
            String externalRef);

    @Query("""
        SELECT s
        FROM SubscriptionEntity s
        WHERE s.organization.id = :organizationId
          AND s.status = :status
          AND s.nextBillingAt <= :cutoff
        ORDER BY s.id
        """)
    List<SubscriptionEntity> findDue(
            @Param("organizationId") Long organizationId,
            @Param("status") SubscriptionStatus status,
            @Param("cutoff") Instant cutoff);
}
~~~

`findByExternalRef` trong ví dụ trên chỉ phù hợp nếu mã toàn cục là unique hoặc caller chấp nhận nhiều kết quả. **Vì hợp đồng thực tế là unique theo tổ chức**, phương thức này dễ sai nghiệp vụ: hai organization có thể có cùng mã, khiến phương thức trả `Optional` gặp nhiều hàng. Repository nên dùng truy vấn đúng composite key:

~~~java
Optional<SubscriptionEntity>
    findByOrganizationIdAndExternalRef(
        Long organizationId, String externalRef);
~~~

Trong project thực tế, hãy **không giữ lại** phương thức `findByExternalRef` khi mã chỉ unique theo tổ chức. Đưa cả ca “hai tổ chức cùng mã” vào test để bắt sai khác giữa giả định repository và schema. Các snippet trên chỉ minh họa cách nhìn nhận truy vấn cũ và truy vấn cần dùng.

`JPQL` dùng **tên entity/property Java**, còn native SQL dùng **tên bảng/cột vật lý**. Nhầm hai không gian tên là nguồn lỗi thường thấy sau khi đổi tên field hoặc table. Derived query cũng cần kiểm trên data fixture để chắc chắn truy vấn được sinh phản ánh đúng scope của nghiệp vụ.

## 5. Ma trận đối chiếu: kiểm gì ở tầng nào?

| Rủi ro | Kiểm tra catalog/DDL | Kiểm tra JPA | Kiểm tra query ứng dụng |
| --- | --- | --- | --- |
| Sai bảng hoặc cột | `information_schema.tables/columns` | `save → flush → clear → find` | Native SQL/JPQL chạy thật |
| Sai kiểu/scale tiền | `numeric_precision`, `numeric_scale` | Round-trip `123.45` | Phép lọc/sắp xếp tiền nếu có |
| Sai nullability | `is_nullable` và negative insert SQL | Validation + flush | API lỗi đúng hợp đồng |
| Sai FK | `pg_constraint` hoặc SQL negative | Association, `@JoinColumn` | Query theo organization đúng |
| Sai unique scope | `pg_constraint` + hai tenant fixture | Repository save duplicate | Find theo composite key |
| Sai enum | CHECK constraint và raw SQL | `@Enumerated(STRING)` | Filter theo enum |
| Sai timestamp | `data_type`, giá trị raw | `Instant` round-trip | So sánh `<= cutoff` ở biên |
| Thiếu index | `pg_indexes` | Không phải vấn đề mapping | `EXPLAIN` hoặc benchmark khi có mục tiêu hiệu năng |
| Cột mới chưa backfill | Kiểm dữ liệu lịch sử | Deserialize entity version mới | Query logic với null/default |
| Query native dùng tên cũ | SQL thực sẽ lỗi | Không phải lỗi annotation | Chạy query trong integration test |

Một test chỉ assertion `repository.count() > 0` có thể bỏ sót hầu hết rủi ro trong bảng. Hãy đặt fixture và assertion đủ phân biệt trường hợp đúng/sai.

## 6. Dựng test trên PostgreSQL thật bằng Testcontainers

Ví dụ sử dụng Spring Boot hỗ trợ `@ServiceConnection` (Spring Boot 3.1+), JUnit Jupiter, Spring Data JPA và Flyway:

~~~java
import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@TestPropertySource(properties = {
    "spring.jpa.hibernate.ddl-auto=validate",
    "spring.flyway.enabled=true"
})
class SubscriptionSchemaIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrganizationRepository organizations;
    @Autowired SubscriptionRepository subscriptions;
    @Autowired EntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    // Các test ở những mục tiếp theo đặt trong lớp này.
}
~~~

Để chạy được ví dụ, project cần starter JPA/test, driver PostgreSQL, Flyway PostgreSQL support tương ứng phiên bản, `spring-boot-testcontainers`, Testcontainers PostgreSQL và JUnit Jupiter. Migration SQL được đặt ở vị trí mà Flyway đang cấu hình, thường là `classpath:db/migration`. Các tên package/import, phương thức repository và fixture cần ghép vào codebase thực.

**Tại sao chọn cấu hình này?**

1. `@DataJpaTest` chạy các thành phần JPA/repository trong Spring TestContext.
2. `@AutoConfigureTestDatabase(replace=NONE)` tránh việc datasource bị thay bằng database nhúng.
3. `@ServiceConnection` cung cấp kết nối tới PostgreSQL container.
4. Flyway áp dụng migration; Hibernate `validate` đối chiếu nhiều thuộc tính mapping cơ bản với schema đã tồn tại.
5. `JdbcTemplate` cho phép đọc raw SQL và metadata để kiểm ngoài khả năng validate của Hibernate.

`@DataJpaTest` thường mở transaction cho mỗi test rồi rollback mặc định. Điều này tốt cho test mapping đồng bộ, nhưng **chưa chứng minh commit thực** hoặc event `AFTER_COMMIT`. Các test cần commit, HTTP thật, messaging và concurrency phải đặt ở nhóm tích hợp tương ứng với cleanup rõ ràng.

## 7. Round-trip JPA: dữ liệu Java phải khớp dữ liệu SQL

Test sau tạo một organization và một subscription, ép Hibernate gửi SQL, xóa cache cấp một rồi đọc lại cả JPA và JDBC.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;

@Test
void mappingAndPhysicalColumnsAgree() {
    OrganizationEntity organization =
        organizations.save(new OrganizationEntity("Nhóm A"));

    Instant due = Instant.parse("2026-05-10T08:30:00Z");

    SubscriptionEntity newSubscription =
        new SubscriptionEntity(
            organization,
            "SUB-001",
            new BigDecimal("125.60"),
            SubscriptionStatus.ACTIVE,
            due);

    subscriptions.save(newSubscription);
    entityManager.flush(); // SQL chạy trong transaction hiện tại

    Long id = newSubscription.getId();
    Long organizationId = organization.getId();
    entityManager.clear(); // bỏ managed entities ở cache cấp một

    SubscriptionEntity loaded =
        subscriptions.findById(id).orElseThrow();

    assertThat(loaded.getExternalRef()).isEqualTo("SUB-001");
    assertThat(loaded.getBillingAmount())
        .isEqualByComparingTo("125.60");
    assertThat(loaded.getStatus())
        .isEqualTo(SubscriptionStatus.ACTIVE);
    assertThat(loaded.getNextBillingAt()).isEqualTo(due);
    assertThat(loaded.getOrganization().getId())
        .isEqualTo(organizationId);

    Map<String, Object> row = jdbc.queryForMap("""
        SELECT organization_id, external_ref,
               billing_amount, status
        FROM subscriptions
        WHERE id = ?
        """, id);

    assertThat(((Number) row.get("organization_id")).longValue())
        .isEqualTo(organizationId);
    assertThat(row.get("external_ref")).isEqualTo("SUB-001");
    assertThat((BigDecimal) row.get("billing_amount"))
        .isEqualByComparingTo("125.60");
    assertThat(row.get("status")).isEqualTo("ACTIVE");
}
~~~

Kết quả ở hai đường đọc cho biết:

- Cột `organization_id` có giá trị FK đúng, không chỉ là association đã được gán trong bộ nhớ.
- Hibernate lưu và đọc `BigDecimal` đúng; PostgreSQL thực có giá trị `NUMERIC` chính xác.
- `@Enumerated(EnumType.STRING)` lưu literal `ACTIVE`.
- Cột timestamp đọc được lại thành đúng `Instant` của fixture.
- SQL vật lý chạy được với tên bảng/cột dự kiến.

**Phân biệt flush và commit:** `entityManager.flush()` khiến SQL cần thiết được thực thi nhưng không commit. Sau `clear()`, truy vấn mới trong **cùng transaction** vẫn nhìn thấy dữ liệu chưa commit. Test `@DataJpaTest` thường rollback sau khi kết thúc; vì thế round-trip ở đây xác minh mapping và SQL, không xác minh client khác đã nhìn thấy dữ liệu sau commit.

### Dữ liệu biên giúp bắt lỗi schema

Dùng fixture như `125.60`, `0.01` và `999999999999.99` theo giới hạn `NUMERIC(14,2)` để thấy mất scale/tràn giá trị. Chú ý tổng số chữ số của `NUMERIC(14,2)` là 14, gồm 12 chữ số phần nguyên và 2 chữ số phần thập phân. Không dùng `double` để tạo số tiền expected rồi kết luận JPA làm tròn sai.

Với timestamp, thử giá trị có offset khác UTC, vùng DST hoặc độ chính xác nano khi nghiệp vụ cần. PostgreSQL lưu timestamp với độ chính xác microsecond; nếu input Java có nanosecond không chia hết cho microsecond, phải định nghĩa quy tắc làm tròn/chuẩn hóa trong hợp đồng. Ở ví dụ trên timestamp có độ chính xác giây nên assert trực tiếp ổn định.

## 8. Đọc metadata của schema vật lý

### 8.1. Bảng và cột

`information_schema.columns` cho phép kiểm nhiều thuộc tính SQL tiêu chuẩn. Ví dụ:

~~~java
@Test
void schemaContainsExpectedMoneyColumn() {
    var actual = jdbc.queryForMap("""
        SELECT data_type, is_nullable,
               numeric_precision, numeric_scale
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'subscriptions'
          AND column_name = 'billing_amount'
        """);

    assertThat(actual.get("data_type")).isEqualTo("numeric");
    assertThat(actual.get("is_nullable")).isEqualTo("NO");
    assertThat(((Number) actual.get("numeric_precision")).intValue())
        .isEqualTo(14);
    assertThat(((Number) actual.get("numeric_scale")).intValue())
        .isEqualTo(2);
}
~~~

Nếu ứng dụng dùng schema riêng không nằm trong `current_schema()`, hãy dùng tên schema chính xác từ cấu hình/migration. PostgreSQL `search_path` có thể làm các câu query không có schema qualifier trỏ sang schema khác; một test tốt phải biết **kết nối đang đọc bảng ở schema nào**.

Có thể dùng câu kiểm metadata cho cột thời gian:

~~~sql
SELECT data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = current_schema()
  AND table_name = 'subscriptions'
  AND column_name = 'next_billing_at';
~~~

Với DDL ví dụ, `data_type` thường là `timestamp with time zone` và `is_nullable` là `YES`. Khi dự án cần timezone/precision chính xác, hãy đối chiếu cả dữ liệu round-trip, không chỉ so sánh chuỗi tên kiểu.

### 8.2. Primary key, foreign key, unique và check constraint

PostgreSQL `pg_constraint` lưu thông tin constraint. Test dưới đây xác minh tên và loại constraint ở bảng mong đợi:

~~~java
@Test
void physicalConstraintsExist() {
    String sql = """
        SELECT conname, contype
        FROM pg_constraint
        WHERE conrelid = 'subscriptions'::regclass
        """;

    var constraints = jdbc.query(sql, (rs, i) ->
        Map.entry(
            rs.getString("conname"),
            rs.getString("contype")));

    assertThat(constraints)
        .contains(
            Map.entry("subscriptions_pkey", "p"),
            Map.entry("fk_subscriptions_organization", "f"),
            Map.entry("uq_subscriptions_org_ref", "u"),
            Map.entry("ck_subscriptions_status", "c"));
}
~~~

Ở PostgreSQL, `contype` có thể là `p` (primary key), `f` (foreign key), `u` (unique), `c` (check). Tên khóa chính mặc định `subscriptions_pkey` phụ thuộc DDL/đặt tên; nếu migration đặt tên khác thì assert tên migration công bố. Khi có nhiều schema cùng tên bảng, nên dùng tên đủ schema trong `'schema.subscriptions'::regclass` hoặc xác định `search_path` cho test.

**Chỉ biết constraint có tên đúng vẫn chưa đủ.** Một FK tên đúng có thể trỏ sai bảng/cột do migration được viết sai. Với yêu cầu chặt, kiểm thêm định nghĩa qua `pg_get_constraintdef(oid)`, hoặc kiểm hành vi bằng SQL negative test.

### 8.3. Index thực tế

~~~java
@Test
void dueIndexIsPresentWithExpectedColumns() {
    String definition = jdbc.queryForObject("""
        SELECT indexdef
        FROM pg_indexes
        WHERE schemaname = current_schema()
          AND tablename = 'subscriptions'
          AND indexname = 'idx_subscriptions_due'
        """, String.class);

    assertThat(definition)
        .contains("(organization_id, status, next_billing_at)");
}
~~~

Đây là kiểm tra sự tồn tại/cột index. Nó **không chứng minh query thực sự dùng index**. PostgreSQL có thể chọn sequential scan trên bảng nhỏ hoặc khi độ chọn lọc thấp. Nếu yêu cầu hiệu năng quan trọng, bổ sung `EXPLAIN (ANALYZE, BUFFERS)` trong môi trường test có lượng dữ liệu đại diện, hoặc benchmark có ngưỡng thực tế, không ép một kế hoạch duy nhất bằng assertion cứng.

## 9. Kiểm tra constraint bằng hành vi, không chỉ bằng metadata

### 9.1. Foreign key phải được database thực thi

Một writer dùng JDBC có thể bypass mọi validation JPA. Dùng nó để xác minh chính PostgreSQL từ chối FK sai:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.dao.DataIntegrityViolationException;

@Test
void databaseRejectsUnknownOrganizationId() {
    assertThatThrownBy(() -> jdbc.update("""
        INSERT INTO subscriptions (
            organization_id, external_ref, billing_amount,
            status, next_billing_at
        )
        VALUES (?, ?, ?, ?, NULL)
        """,
        -999999L, "SUB-BROKEN",
        new BigDecimal("10.00"), "ACTIVE"))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

Fixture phải đảm bảo ID kiểm thử không tồn tại. Với schema cô lập và IDENTITY sinh ID dương, `-999999` phù hợp cho ví dụ, nhưng test thực tế nên tạo namespace/fixture đảm bảo điều kiện đó một cách rõ ràng.

### 9.2. Unique đúng theo tổ chức

~~~java
@Test
void uniqueScopeIsPerOrganization() {
    OrganizationEntity a =
        organizations.save(new OrganizationEntity("Org A"));
    OrganizationEntity b =
        organizations.save(new OrganizationEntity("Org B"));

    subscriptions.save(new SubscriptionEntity(
        a, "SUB-SHARED",
        new BigDecimal("20.00"),
        SubscriptionStatus.ACTIVE, null));
    subscriptions.saveAndFlush(new SubscriptionEntity(
        b, "SUB-SHARED",
        new BigDecimal("25.00"),
        SubscriptionStatus.PAUSED, null));

    assertThat(subscriptions.count()).isEqualTo(2L);
}
~~~

Cùng một mã ở hai tổ chức phải **được phép**, chứng minh constraint không quá chặt. Viết thêm test riêng chèn cùng mã **trong một tổ chức** và assert PostgreSQL từ chối; nên đặt negative test trong transaction độc lập và kết thúc bằng rollback.

~~~java
@Test
void duplicateExternalRefWithinOrganizationIsRejected() {
    OrganizationEntity org =
        organizations.save(new OrganizationEntity("Org C"));
    Long orgId = org.getId();

    jdbc.update("""
        INSERT INTO subscriptions (
            organization_id, external_ref,
            billing_amount, status
        ) VALUES (?, 'SUB-DUP', 10.00, 'ACTIVE')
        """, orgId);

    assertThatThrownBy(() -> jdbc.update("""
        INSERT INTO subscriptions (
            organization_id, external_ref,
            billing_amount, status
        ) VALUES (?, 'SUB-DUP', 11.00, 'PAUSED')
        """, orgId))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

**Cẩn thận với PostgreSQL transaction sau lỗi:** Sau một statement gây vi phạm constraint, transaction thường ở trạng thái aborted và cần rollback; đừng tiếp tục query trong **chính transaction lỗi** để assert trạng thái sau cùng. Nếu cần kiểm dữ liệu trước/sau failure ở commit thực, thực hiện ở các transaction riêng với cleanup rõ ràng.

### 9.3. NOT NULL, enum và CHECK

Cần kiểm một số đường ghi qua JDBC:

- `organization_id = NULL` phải bị từ chối.
- `status = 'UNKNOWN'` phải bị CHECK constraint từ chối.
- `billing_amount = NULL` phải bị từ chối.
- Mã dài hơn giới hạn thực `VARCHAR(64)` phải thất bại hoặc được ứng dụng validation từ chối trước khi ghi.
- Khi service/API nhận dữ liệu lỗi, kiểm status HTTP đã quy ước và bảo đảm không phát event “SubscriptionCreated”.

Đưa mỗi lỗi vào test độc lập. Không phụ thuộc vào nguyên văn exception message của PostgreSQL vì nó thay đổi theo driver/phiên bản/localization. Nếu nghiệp vụ cần phân biệt constraint cụ thể, có thể đọc SQLSTATE/constraint name ở lớp chuyển đổi exception thích hợp, nhưng test public API nên ưu tiên mã lỗi ổn định theo hợp đồng.

## 10. Truy vấn ứng dụng phải chạy được và đúng nghĩa

Một repository method có thể compile nhưng sai ở runtime hoặc trả nhiều/ít row hơn mong đợi.

### 10.1. JPQL/derived query trên dữ liệu phân biệt

Với `findDue(organizationId, ACTIVE, cutoff)`, fixture nên có:

| Organization | Mã | Status | Next billing | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| A | `A-DUE` | `ACTIVE` | Trước cutoff | Có |
| A | `A-FUTURE` | `ACTIVE` | Sau cutoff | Không |
| A | `A-PAUSED` | `PAUSED` | Trước cutoff | Không |
| B | `B-DUE` | `ACTIVE` | Trước cutoff | Không |
| A | `A-NO-DATE` | `ACTIVE` | `NULL` | Không theo query hiện tại |

Có thể viết test chạy repository thực:

~~~java
@Test
void findDueFiltersByOrganizationStatusAndTime() {
    OrganizationEntity a =
        organizations.save(new OrganizationEntity("A"));
    OrganizationEntity b =
        organizations.save(new OrganizationEntity("B"));

    Instant cutoff = Instant.parse("2026-06-10T00:00:00Z");
    Instant before = cutoff.minusSeconds(3600);
    Instant after = cutoff.plusSeconds(3600);

    subscriptions.save(new SubscriptionEntity(
        a, "A-DUE", new BigDecimal("10.00"),
        SubscriptionStatus.ACTIVE, before));

    subscriptions.save(new SubscriptionEntity(
        a, "A-FUTURE", new BigDecimal("10.00"),
        SubscriptionStatus.ACTIVE, after));

    subscriptions.save(new SubscriptionEntity(
        a, "A-PAUSED", new BigDecimal("10.00"),
        SubscriptionStatus.PAUSED, before));

    subscriptions.save(new SubscriptionEntity(
        b, "B-DUE", new BigDecimal("10.00"),
        SubscriptionStatus.ACTIVE, before));

    subscriptions.save(new SubscriptionEntity(
        a, "A-NO-DATE", new BigDecimal("10.00"),
        SubscriptionStatus.ACTIVE, null));

    entityManager.flush();
    entityManager.clear();

    var results = subscriptions.findDue(
        a.getId(), SubscriptionStatus.ACTIVE, cutoff);

    assertThat(results)
        .extracting(SubscriptionEntity::getExternalRef)
        .containsExactly("A-DUE");
}
~~~

Một dữ liệu chỉ có “một bản ghi hợp lệ” sẽ không phát hiện query quên điều kiện organization/status/time. Hãy seed đủ cả **positive và negative rows** để chứng minh semantics, và so sánh **tập kết quả** theo thứ tự đã quy định (`ORDER BY`), không suy ra thứ tự ngẫu nhiên do DB trả về.

### 10.2. Native SQL, view và stored function

Native SQL dùng tên vật lý:

~~~sql
SELECT s.external_ref, s.billing_amount
FROM subscriptions s
WHERE s.organization_id = :organizationId
  AND s.status = 'ACTIVE'
ORDER BY s.id;
~~~

Một migration đổi `billing_amount` thành `amount_due` có thể khiến JPQL mapping đã được cập nhật nhưng native query, view, procedure hoặc projection cũ vẫn tham chiếu tên cũ. Hibernate `validate` không bảo đảm đã thực thi mọi native query. Vì vậy:

1. Liệt kê những truy vấn SQL/JPQL mà đường nghiệp vụ quan trọng sử dụng (repository, custom DAO, reporting, batch job).
2. Tạo fixture ít nhất một hàng hợp lệ và một số hàng loại trừ.
3. Thực thi truy vấn **thực**, kiểm số hàng, field, alias, kiểu giá trị và thứ tự.
4. Nếu có pagination, chạy query trang đầu/trang cuối và `countQuery` tương ứng.
5. Nếu có projection/interface mapping, kiểm alias đúng property và nullability đúng contract.

Với PostgreSQL, alias không được đặt trong dấu ngoặc kép thường chuyển về lowercase; projection dùng tên camelCase hoặc mapping tự động có thể hành xử khác giữa driver/tooling. Test phải kiểm giá trị projection, không chỉ “query không ném exception”.

### 10.3. Kiểu và timezone khi truy vấn khoảng thời gian

`next_billing_at <= :cutoff` so sánh *instant* trên cột `TIMESTAMPTZ`. Test các biên đúng bằng cutoff, sớm hơn một giây, muộn hơn một giây và null để thấy semantics `<=`/`<`. Tránh dùng `LocalDateTime.now()` mà không quy ước timezone vì cùng chữ giờ có thể chỉ những instant khác nhau giữa CI và máy developer.

## 11. Vì sao Hibernate validate vẫn chưa đủ?

Trong test, cấu hình:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
~~~

là khởi đầu tốt. Nhưng cần hiểu giới hạn.

| Vấn đề | Validate có thể phát hiện? | Test bổ sung nên có |
| --- | --- | --- |
| Bảng hoặc cột mapping bị thiếu | Thường có | Startup test sau migration, round-trip |
| Một số mismatch kiểu JDBC/SQL | Tùy dialect/provider | Metadata + giá trị biên |
| Unique/FK/CHECK thiếu hoặc sai | Không nên dựa vào validate | `pg_constraint` và negative SQL |
| Index thiếu hoặc sai cột | Không nên dựa vào validate | `pg_indexes`, benchmark khi cần |
| Sai default hoặc collation | Không nên dựa vào validate | Catalog, insert bỏ cột, sort/case test |
| Migration dữ liệu lịch sử sai | Không | Upgrade migration test |
| JPQL/native query chưa được gọi | Có thể phát hiện một số lỗi lúc bootstrap, không phải tất cả | Thực thi query quan trọng |
| Schema ứng dụng dùng nhầm namespace | Có thể lọt nếu schema khác trùng cấu trúc | Kiểm `current_schema()`, `search_path` và dữ liệu target |
| Quy tắc phân quyền trong query | Không | Fixture nhiều tenant/owner và API/service test |

Nếu bật `ddl-auto=update` trong nhóm test migration, Hibernate có thể tự sửa schema bị thiếu và làm test xanh giả. Với mục tiêu đối chiếu **migration thực tế**, hãy để migration quản lý schema và dùng `validate`/`none` phù hợp, tránh schema generation làm thay việc của migration.

## 12. Schema drift giữa local, CI và production

*Schema drift* là trạng thái database thực tế khác với lịch sử migration/schema được kỳ vọng. Một số nguyên nhân:

- Developer sửa bảng thủ công trên local nhưng không tạo migration.
- CI dùng snapshot cũ hoặc bỏ một migration.
- Flyway đang trỏ nhầm schema/database, trong khi Hibernate query theo `search_path` khác.
- Có hai service cùng ghi chung bảng nhưng nâng cấp ở thời điểm khác nhau.
- Local dùng H2, CI dùng PostgreSQL: kiểu dữ liệu, constraint, locking và SQL khác.
- Một migration `CREATE INDEX CONCURRENTLY` hoặc DDL đặc biệt chạy với điều kiện transaction không phù hợp và bị bỏ qua/xử lý lỗi.
- Database production có cấu hình collation, extension, timezone hoặc role khác môi trường test.

### Quy trình phát hiện drift

~~~mermaid
flowchart TD
    A["Database test sạch"] --> B["Chạy toàn bộ migration"]
    B --> C{"Migration thành công?"}
    C -->|Không| F["Fail build, xem version/migration"]
    C -->|Có| D["Khởi tạo Hibernate validate"]
    D --> E{"Mapping khớp?"}
    E -->|Không| F
    E -->|Có| G["Kiểm catalog constraint/index/type"]
    G --> H["Round-trip JPA + query thực"]
    H --> I{"Contract & dữ liệu đúng?"}
    I -->|Không| F
    I -->|Có| J["Pass nhóm integration schema"]
~~~

Các bước này chạy với **database test độc lập**, không tự động sửa database dùng chung hay production. Khi cần điều tra drift ở môi trường vận hành, dùng quyền read-only, so sánh có kiểm soát và tuân thủ quy trình change management; không bật Hibernate auto-update để “chữa” database trực tiếp.

## 13. Kiểm thử migration nâng cấp có dữ liệu lịch sử

Test trên database trống chỉ chứng minh **fresh install**. Một thay đổi như đổi tên cột hoặc thêm NOT NULL có thể chạy tốt trên database sạch nhưng thất bại khi production có dữ liệu.

Ví dụ đang có schema V1:

~~~sql
CREATE TABLE subscriptions (
    id BIGINT PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    external_ref VARCHAR(64) NOT NULL,
    billing_amount NUMERIC(14, 2) NOT NULL
);
~~~

Bạn muốn thêm `status` không null và default `ACTIVE`. Phương án migration cần tính tới dữ liệu lịch sử; ví dụ PostgreSQL:

~~~sql
ALTER TABLE subscriptions
    ADD COLUMN status VARCHAR(24);

UPDATE subscriptions
SET status = 'ACTIVE'
WHERE status IS NULL;

ALTER TABLE subscriptions
    ALTER COLUMN status SET NOT NULL;

ALTER TABLE subscriptions
    ADD CONSTRAINT ck_subscriptions_status
    CHECK (status IN ('ACTIVE', 'PAUSED', 'CANCELLED'));
~~~

Câu SQL trên chỉ minh họa một thay đổi, chưa phải migration dùng nguyên xi cùng với V1 ở mục 3 vì V1 ở đó **đã có** status. Trong một project, mỗi chuỗi phiên bản cần được xây dựng nhất quán.

Test **upgrade path** nên:

1. Tạo schema ở phiên bản cũ bằng migration cũ trong database test riêng.
2. Seed dữ liệu lịch sử (null, giá trị trùng, boundary, nhiều organization).
3. Chạy migration mới lên đúng schema đó.
4. Xác minh bảng/cột/index/constraint và dữ liệu trước đó được giữ/chuẩn hóa đúng.
5. Chạy ứng dụng phiên bản mới, đọc dữ liệu qua JPA và query nghiệp vụ.
6. Với triển khai rolling, xác minh phiên bản ứng dụng cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp được hỗ trợ.

### Expand–migrate–contract

Khi nhiều instance phiên bản khác nhau cùng hoạt động, đổi schema có thể phải chia nhiều đợt:

| Giai đoạn | Hoạt động điển hình | Test cần có |
| --- | --- | --- |
| **Expand** | Thêm cột mới nullable, index hoặc view tương thích | App cũ vẫn đọc/ghi được; app mới nhận được schema |
| **Migrate** | Backfill dữ liệu, dual-write/dual-read có quy tắc | Giá trị hai cột nhất quán; không mất bản ghi |
| **Contract** | Chuyển hoàn toàn sang cột mới, bỏ cột cũ sau khi app cũ không dùng nữa | Query/mapper cũ không còn phụ thuộc, migration sạch |

Không xóa cột cũ ngay trong release mà phiên bản đang chạy vẫn còn native SQL tham chiếu cột đó. Trước khi thực hiện contract, cần test từng query quan trọng và biết version nào còn truy cập schema cũ.

## 14. Schema và truy vấn không chỉ có vấn đề đúng/sai chức năng

### 14.1. Query planner và index

Một index có thể tồn tại nhưng truy vấn vẫn chậm. Nếu query lọc `organization_id`, `status`, `next_billing_at`, thứ tự cột và độ chọn lọc ảnh hưởng khả năng dùng index. Có thể dùng:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM subscriptions
WHERE organization_id = 10
  AND status = 'ACTIVE'
  AND next_billing_at <=
      TIMESTAMPTZ '2026-06-10 00:00:00+00'
ORDER BY id;
~~~

**Lưu ý:** `EXPLAIN ANALYZE` thật sự chạy query; với SELECT này tương đối an toàn trong database test, nhưng với DML cần transaction/rollback phù hợp. Kế hoạch SQL phụ thuộc thống kê, kích thước dữ liệu, tham số, vacuum/analyze và cấu hình PostgreSQL. Đừng buộc test chức năng fail chỉ vì planner chọn sequential scan trên vài bản ghi fixture. Nếu có performance contract, dùng benchmark trên dữ liệu đại diện và ngưỡng latency/query count.

### 14.2. Schema permission và search_path

Ứng dụng có thể chạy bằng DB user khác user migration. Database chứa đúng bảng nhưng runtime role không có `SELECT/INSERT/UPDATE`, hoặc đường tìm kiếm schema sai. Với luồng production-critical, có thể thêm integration test khởi chạy app bằng **role ứng dụng** đã được provision đúng quyền, seed/migrate bằng role migration riêng. Điều đó bắt lỗi mà test chỉ sử dụng superuser PostgreSQL container không thấy.

### 14.3. View, trigger, generated column và default

Nếu schema có trigger cập nhật `updated_at`, generated column, partitioning, view hoặc default từ database, hãy thiết kế test quan sát **giá trị sau SQL/commit**, không chỉ Java entity ngay sau `save`. Hibernate có thể cần reload/refresh để thấy giá trị DB tạo. Không dùng `@ColumnDefault` để suy ra default thực tế của migration; kiểm SQL khi insert bỏ cột rồi đọc lại bằng connection phù hợp.

## 15. Đưa đối chiếu schema vào luồng API/service và messaging

`@DataJpaTest` chứng minh ORM/DB tương tác thực, nhưng một bộ kiểm thử tích hợp đầy đủ còn cần chứng minh các tầng phía trên dùng schema đúng.

Ví dụ một API `POST /api/subscriptions`:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as Controller
    participant S as SubscriptionService
    participant R as JPA Repository
    participant D as PostgreSQL
    participant B as Outbox/Broker
    C->>A: POST organizationId, externalRef, amount
    A->>S: Validate, create
    S->>R: save(Subscription)
    R->>D: INSERT subscriptions
    D-->>R: ID / constraint result
    S->>D: INSERT outbox (nếu dùng)
    D-->>S: Commit
    S-->>A: ID, status
    A-->>C: 201 + Location
    B->>D: Đọc outbox đã commit
~~~

Những assertion quan trọng:

- Request hợp lệ tạo row có organization FK, tiền, status đúng; GET đọc lại phản ánh **database đã commit**.
- Request có organization không tồn tại, amount sai hoặc externalRef trùng trong cùng organization bị từ chối theo mã lỗi API đã quy ước.
- Row lỗi không xuất hiện và event thành công không được phát sau rollback.
- Nếu service dùng native query/reporting, test thực thi query đó trên **schema migration mới nhất**.
- Nếu có outbox, kiểm schema bảng outbox, FK/unique/correlation ID và event được publish sau commit theo contract.
- Khi consumer ở phiên bản cũ, kiểm payload/serialized schema tương thích; một migration DB thành công không tự bảo đảm event contract không thay đổi.

Với `@SpringBootTest + @AutoConfigureMockMvc`, nếu test mở `@Transactional` thì controller/service synchronous có thể tham gia test transaction và rollback cuối test, che các hành vi sau commit. Nếu mục tiêu là xác minh commit/outbox, hãy dùng transaction thật của service, HTTP `RANDOM_PORT` khi phù hợp, và **cleanup tường minh** dữ liệu đã commit.

## 16. Chiến lược fixture và độ ổn định trong CI

Test schema thường có nhiều negative case và migration test; cần cô lập mạnh để tránh test này làm ảnh hưởng test kia.

1. **Database đúng dialect:** Testcontainers PostgreSQL/MySQL tương đương production; không lấy H2 làm bằng chứng cuối cho migration có tính đặc thù SQL.
2. **Schema sạch cho fresh migration:** mỗi suite/container/schema do test quản lý; Flyway chạy cùng files release.
3. **Dữ liệu lịch sử cho upgrade:** fixture mô phỏng version cũ, checksum/định dạng rõ ràng, chạy migration mới rồi xác minh.
4. **Khác biệt dữ liệu có chủ ý:** hai organization, cùng mã khác organization, null/không null, `ACTIVE`/`PAUSED`, trước/sau thời điểm cutoff.
5. **Flush/clear:** với JPA mapping, buộc phát SQL và đọc lại ngoài persistence context cấp một.
6. **Negative SQL test độc lập:** lỗi FK/unique/CHECK trên PostgreSQL để transaction lỗi rollback trước khi test truy vấn khác.
7. **Transaction đúng biên:** `@DataJpaTest` rollback thường phù hợp; request HTTP thật hoặc `REQUIRES_NEW` có thể commit dữ liệu cần cleanup.
8. **Không phụ thuộc ID liên tiếp:** sequence/identity PostgreSQL có thể tăng kể cả khi transaction rollback.
9. **Không phụ thuộc thứ tự test:** mỗi fixture có namespace/ID riêng; không dùng database test chia sẻ bừa bãi.
10. **Thời gian có giới hạn:** async outbox/message dùng polling có deadline; không `Thread.sleep` cố định.
11. **Không đọc data production:** tránh gắn Testcontainers test vào môi trường shared; dữ liệu nhạy cảm không nên nằm trong SQL log CI.
12. **Không test chỉ bằng startup:** phải thực hiện repository query quan trọng và catalog assertion để có bằng chứng về hành vi.

Với migration lớn, có thể tách pipeline:

- **Smoke schema**: database trống → migrate → Hibernate validate → các test mapping trọng điểm.
- **Upgrade schema**: seed dữ liệu phiên bản trước → migrate → kiểm dữ liệu và compatibility.
- **Application integration**: API/service → SQL thật → trạng thái committed → outbox/message theo contract.
- **Performance checks**: query plan, index và benchmark trên dữ liệu đại diện, tách khỏi phần lớn test chức năng nếu chi phí cao.

## 17. Tình huống chẩn đoán thường gặp

| Dấu hiệu | Khả năng nguyên nhân | Cách xác minh |
| --- | --- | --- |
| Hibernate báo thiếu column `externalRef` | Naming strategy/migration đặt `external_ref` khác mapping | Kiểm annotation, catalog và SQL log |
| Local pass nhưng CI không tìm thấy bảng | Flyway chưa chạy, sai schema/search_path hoặc H2 khác PostgreSQL | Kiểm datasource, migration history và `current_schema()` |
| Lưu tiền `125.60` nhưng đọc lại `126` | Scale/type SQL hoặc converter sai | Metadata `numeric_scale` và round-trip raw SQL |
| Repository query trả subscription của tenant khác | Quên filter `organization_id` hoặc unique scope sai | Seed hai organization có mã trùng |
| Duplicate code bị từ chối ngay cả giữa hai tổ chức | UNIQUE tạo trên `external_ref` riêng | Catalog constraint + test same-code/different-organization |
| Không thể deserialize enum cũ | Rename constant hoặc đổi ORDINAL/STRING | Seed raw value lịch sử, test migration |
| Native query lỗi sau deploy | Column/table đổi tên, query/view chưa cập nhật | Thực thi native query trong integration test |
| Application boot okay nhưng FK không tồn tại | Hibernate validate không đảm bảo kiểm constraint | `pg_constraint` + negative insert |
| API trả 500 cho duplicate | DB constraint có nhưng exception mapping HTTP thiếu | Full-stack API test với duplicate fixture |
| Query chậm sau migration | Index thiếu, sai thứ tự cột hoặc stats thay đổi | `pg_indexes`, `EXPLAIN ANALYZE` với dữ liệu đại diện |
| Test đọc đúng ngay sau `save` nhưng DB lệch | First-level cache che lỗi, chưa flush/commit | `flush`/`clear`, JDBC query và transaction mới |

Bảng này là điểm bắt đầu để tìm nguyên nhân. Không sửa migration bằng cách đoán từ exception; luôn quan sát schema và query thật ở đúng database.

## 18. Bài thực hành

**Bối cảnh:** Một hệ thống thuê bao quản lý `Organization` và `Subscription`, cần bảo đảm migration PostgreSQL, JPA mapping và query tìm subscription đến hạn cùng một hợp đồng.

Thực hiện các bước:

1. Tạo migration PostgreSQL cho hai bảng và các constraint/index ở mục 3.
2. Viết entity Java và repository JPA ở mục 4, dùng `Instant` và `BigDecimal` đúng ý nghĩa nghiệp vụ.
3. Tạo `@DataJpaTest` + PostgreSQL Testcontainers + Flyway và bật `ddl-auto=validate`, bảo đảm test không thay datasource bằng H2.
4. Viết round-trip test `save → flush → clear → findById`; so sánh FK, `NUMERIC(14,2)`, enum string và timestamp bằng cả JPA và JDBC.
5. Dùng `information_schema`/`pg_constraint`/`pg_indexes` xác minh tên cột, kiểu, scale, FK, composite unique, CHECK và index.
6. Viết negative test độc lập cho FK không tồn tại, duplicate trong cùng organization, status lạ và giá trị null ở cột bắt buộc.
7. Seed hai organization và các subscription before/after cutoff, status khác nhau; assert `findDue` chỉ trả đúng tập dự kiến.
8. Nếu có native SQL, view hay DTO projection, thực thi chúng với schema mới; không chỉ khởi động ApplicationContext.
9. Tạo một upgrade migration minh họa từ schema cũ có dữ liệu sang schema mới; bảo đảm dữ liệu lịch sử vẫn đọc được qua repository.
10. Với API và outbox, viết thêm integration test request thật, kiểm DB sau commit và event theo contract; cleanup dữ liệu đã commit.

**Tiêu chí hoàn thành:** Test chứng minh được **schema vật lý sau migration**, **mapping ORM**, **truy vấn nghiệp vụ** và **dữ liệu thực** khớp nhau trên PostgreSQL. Mỗi lỗi constraint được phát hiện ở database; các query trả kết quả đúng trên fixture phân biệt; test chạy lặp độc lập trong CI.

## 19. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đã dùng DB đúng dialect production? | Container PostgreSQL hoặc DB tương đương |
| Schema được tạo bởi migration thật? | Flyway/Liquibase chạy trước Hibernate validate |
| Có tránh Hibernate auto-update che migration sai? | `ddl-auto=validate`/`none` phù hợp |
| Bảng/cột và schema namespace được xác minh? | Catalog + raw SQL theo đúng `search_path` |
| Kiểu/scale/timezone có được kiểm bằng giá trị? | Metadata + round-trip với fixture biên |
| PK/FK/unique/CHECK có thực sự tồn tại? | `pg_constraint` + negative insert JDBC |
| Index quan trọng có đúng cột? | `pg_indexes`; plan/benchmark khi cần |
| JPQL/derived query có chạy với fixture phân biệt? | Nhiều tenant/status/cutoff, assertion tập kết quả |
| Native SQL, view và projection có được chạy thật? | Integration test trên schema migration |
| Có kiểm upgrade từ dữ liệu lịch sử? | Migration test trên schema và fixture phiên bản cũ |
| Có phân biệt flush/clear với commit? | Quan sát DB trong và sau transaction phù hợp |
| Có cleanup và cô lập dữ liệu CI? | UUID/namespace riêng, rollback hoặc cleanup đúng |
| Có kiểm tác dụng phụ sau commit nếu nghiệp vụ yêu cầu? | API/service/outbox/message test với container |

**Ghi nhớ:** Migration nói **database cần trở thành gì**, mapping nói **Hibernate tin rằng database là gì**, còn truy vấn thực thể hiện **ứng dụng đang dùng database như thế nào**. Kiểm thử tích hợp đáng tin cậy phải đối chiếu cả ba trên **schema thực tế sau migration**, dùng fixture đủ phân biệt để phát hiện sai khác về dữ liệu, ràng buộc, quan hệ và hành vi truy vấn.
