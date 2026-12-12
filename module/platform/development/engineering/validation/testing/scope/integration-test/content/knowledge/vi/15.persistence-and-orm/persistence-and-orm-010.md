# Phân biệt hành vi của database giả lập với database mục tiêu

Một service dùng Spring Data JPA có thể vượt qua toàn bộ test với H2, nhưng thất bại khi triển khai lên PostgreSQL: câu SQL dùng `jsonb` không được hỗ trợ như dự kiến, unique constraint hoạt động khác với dữ liệu `NULL`, truy vấn không có `ORDER BY` trả thứ tự khác, hoặc hai transaction cùng cập nhật tồn kho tạo ra lost update. Tình huống nguy hiểm hơn là **test xanh giả**: bài test đã chứng minh một mô hình database đơn giản hoạt động, nhưng được diễn giải thành “ứng dụng tương thích và an toàn trên database production”.

**Phân biệt hành vi của database giả lập với database mục tiêu** là xác định rõ hệ thống kiểm thử đang chạy với đối tượng nào, mức độ trung thực của nó tới đâu và những bảo đảm nào cần được kiểm chứng trên đúng database engine/version/configuration. Không phải bài test nào cũng cần PostgreSQL thật, nhưng những bài kiểm tra SQL, constraint, transaction, locking, migration và hiệu ứng lưu trữ không nên chỉ dựa trên mô phỏng khi các khác biệt đó có thể ảnh hưởng kết quả.

Bài thuộc chương **Persistence và ORM** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, tập trung vào thiết kế kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài. Các ví dụ sử dụng JUnit Jupiter, Spring TestContext, Spring Boot, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test đủ trung thực mà vẫn ổn định trong CI.

**Sau bài học, người học cần có thể:**

- Phân loại mock repository, database in-memory, compatibility mode và database mục tiêu thật.
- Chỉ ra rủi ro khi dùng H2/SQLite thay cho PostgreSQL trong các test persistence.
- Xác định điều gì được chứng minh bởi unit test, JPA slice test và API → database integration test.
- Viết test trên đúng PostgreSQL engine với migration, driver, transaction và constraint thật.
- Thiết kế test concurrency, JSONB/UUID, timezone, encoding và cleanup không gây false positive.
- Chọn chiến lược CI cân bằng tốc độ, chi phí hạ tầng và độ trung thực.

## 1. “Database giả lập” có thể chỉ nhiều thứ rất khác nhau

Trong thực tế, cùng từ *fake database* đôi khi được dùng cho bốn đối tượng:

| Cấp độ | Ví dụ | Điều chạy thật | Điều **chưa được chứng minh** |
|---|---|---|---|
| **Mock repository** | Mockito trả `Optional.of(order)` | Java service, verification/stubbing | SQL, mapping, driver, constraint, transaction database |
| **Fake in-memory repository** | `Map<UUID, Order>` tự viết | Business flow với state trong RAM | ORM, isolation, persistence, crash recovery |
| **Database engine khác** | H2, HSQLDB, SQLite | Một SQL engine thật, nhưng không phải engine đích | Toàn bộ SQL dialect/locking/types/index/collation của PostgreSQL |
| **Compatibility mode** | H2 `MODE=PostgreSQL` | H2 với một số behavior/syntax điều chỉnh | Không biến H2 thành PostgreSQL hoặc sao chép đầy đủ MVCC, planner, extension |
| **Target database** | PostgreSQL container cùng version mục tiêu | PostgreSQL engine, driver, schema, SQL/transaction semantics | Topology, network, volume, extension và workload production nếu test chưa mô phỏng |

Không nên gọi H2 là một mock: H2 là một database có parser, engine và transaction thật. Nhưng **một engine thật không đồng nghĩa nó là engine đích**. Mức fidelity phải được mô tả bằng những ranh giới cụ thể, không chỉ dùng nhãn “integration test”.

### 1.1. Bản đồ ranh giới kiểm thử

```mermaid
flowchart LR
    TEST["JUnit test"] --> APP["OrderService"]
    APP --> REPO["OrderRepository interface"]
    REPO --> CHOICE{"Implementation nào?"}
    CHOICE --> MOCK["Mockito / fake Map"]
    CHOICE --> H2["H2 / SQLite engine"]
    CHOICE --> PG["PostgreSQL JDBC + engine"]
    PG --> MIG["Migration, constraint, lock, isolation"]
    PG --> OBS["Committed state / event outbox"]
```

Nếu mục tiêu chỉ là “không cho đặt hàng khi `quantity <= 0`”, fake repository có thể phù hợp. Nếu mục tiêu là “hai request đồng thời không ghi trùng idempotency key trên PostgreSQL”, mock hoặc H2 chỉ là bằng chứng rất yếu.

### 1.2. Độ trung thực phải đi cùng phạm vi tuyên bố

Một cách đặt tên dễ đọc:

- `OrderPricingTest`: kiểm quy tắc tính tiền bằng các collaborator kiểm soát.
- `OrderRepositoryH2Test`: kiểm logic đơn giản với H2, không tuyên bố parity với PostgreSQL.
- `OrderRepositoryPostgresIT`: kiểm SQL/mapping trên PostgreSQL thật.
- `OrderApiPostgresIT`: kiểm HTTP → service → repository → PostgreSQL và committed state.
- `OrderOutboxBrokerIT`: kiểm DB commit/outbox → broker → consumer.

Tên không tạo ra độ trung thực; **cấu hình thực tế và assertion** mới quyết định. Test có chữ `Postgres` nhưng datasource bị Spring Boot thay bằng H2 vẫn có thể xanh giả.

## 2. Vì sao database in-memory thường làm test nhanh nhưng có thể che lỗi?

Một database in-memory hoặc mock có thể:

- Khởi động nhanh hơn container có network/database process riêng.
- Không cần Docker hoặc service external.
- Phù hợp test cần phản hồi nhanh và số lượng lớn case input.
- Dễ cô lập khi tạo instance mới cho mỗi test.
- Làm rõ business rule khi không muốn kéo transaction/SQL vào bài test.

Những ưu điểm ấy là thật. Vấn đề là khi dùng kết quả từ tầng này để khẳng định hành vi **chỉ có database mục tiêu mới xác định đúng**.

Ví dụ H2 trong compatibility mode có thể hỗ trợ một phần cú pháp PostgreSQL; điều đó không bảo đảm:

- PostgreSQL `jsonb` operators, index và kiểu dữ liệu có cùng semantics.
- Locking `FOR UPDATE`, `NOWAIT`, `SKIP LOCKED` chạy đúng như PostgreSQL.
- Isolation level/MVCC và cạnh tranh transaction giống nhau.
- `ON CONFLICT`, `RETURNING`, sequence/identity generation tương đương trong mọi tình huống.
- Collation, case folding, Unicode, timezone và kiểu timestamp cho kết quả giống.
- Migration sử dụng extensions, triggers, functions hoặc partial indexes hoạt động đúng.
- Error code/SQLState và thời điểm ném exception giống.

**Hướng sử dụng hợp lý:** giữ unit/fake test nhanh ở tầng business rule, nhưng dùng PostgreSQL thật cho những test mà kết quả phụ thuộc PostgreSQL.

## 3. Mức fidelity theo khía cạnh, không theo tên công cụ

Một bảng đánh giá trước khi chọn database cho test:

| Rủi ro cần kiểm | Mock/fake | H2/SQLite | PostgreSQL thật |
|---|---|---|---|
| Quy tắc `quantity >= 1` trong Java | Phù hợp | Có thể nhưng thường không cần | Không cần cho mọi biến thể |
| Ánh xạ entity/table/column | Không | Chỉ kiểm với dialect engine giả lập | Kiểm đúng với PostgreSQL mapping |
| SQL syntax của ứng dụng | Không | Có thể khác | Có |
| Native query với JSONB/CTE/upsert | Không | Có thể hỗ trợ khác/không đầy đủ | Có |
| Constraint UNIQUE/FK/CHECK thực tế | Không | Có engine riêng, semantics khác tùy tính năng | Có |
| Deferred constraint lúc commit | Không | Có thể không tương đương | Có |
| Transaction isolation và row locks | Không | Chỉ semantics engine đó | Có |
| Query planner/index/performance | Không | Không tương đương | Có, nhưng cần dữ liệu/thống kê thích hợp |
| Driver JDBC/R2DBC thực | Không | Driver khác | Có, nếu dùng đúng driver |
| Migration/extension/trigger của PostgreSQL | Không | Thường khác | Có, khi môi trường đã cấu hình |
| API → service → DB committed state | Không | Kiểm trên engine khác | Có |
| Tương tác nhiều service/network deployment | Không | Không đủ | Chỉ một phần; cần stack/deployment test |

**Gợi ý quyết định:** hỏi “lỗi nào phải bị test này bắt?” trước khi hỏi “nên dùng H2 hay Testcontainers?”. Nếu câu trả lời liên quan SQL/transaction/DDL/locking của PostgreSQL, chọn engine mục tiêu.

## 4. SQL dialect: cùng một repository API có thể sinh SQL khác

ORM trừu tượng hóa một phần SQL, nhưng bản thân Hibernate/Spring Data vẫn phải tạo câu SQL cho một **dialect** cụ thể. Ngoài ra, project có thể dùng native query, `JdbcTemplate` hoặc migration SQL tường minh.

Ví dụ schema PostgreSQL:

```sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_ref TEXT NOT NULL,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    total_amount NUMERIC(14,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_order_tenant_ref
        UNIQUE (tenant_id, external_ref),
    CONSTRAINT ck_order_total_nonnegative
        CHECK (total_amount >= 0)
);

CREATE INDEX idx_order_attributes_gin
    ON purchase_orders USING GIN (attributes);
```

Một truy vấn PostgreSQL có thể dùng JSONB:

```sql
SELECT id, attributes ->> 'priority' AS priority
FROM purchase_orders
WHERE attributes @> '{"source":"mobile"}'::jsonb
  AND tenant_id = :tenant_id;
```

Các toán tử `->>` và `@>`, kiểu `JSONB`, GIN index và cast `::jsonb` là những thành phần có semantics PostgreSQL. Một engine khác có thể:

- Không hỗ trợ cú pháp.
- Hỗ trợ tên operator nhưng khác coercion/indexing.
- Lưu JSON như chuỗi, mất phân biệt kiểu dữ liệu.
- Không hỗ trợ cùng index hoặc planner behavior.
- Chấp nhận schema giả lập đã được sửa để test chạy, khiến migration production không được kiểm.

### 4.1. “Test xanh” có thể do test không chạy cùng câu SQL

Một project dùng:

```java
@Query(
    value = """
        SELECT * FROM purchase_orders
        WHERE attributes @> CAST(:filter AS jsonb)
        """,
    nativeQuery = true
)
List<OrderEntity> findByJsonFilter(String filter);
```

Nếu H2 test gọi một repository method khác và bỏ qua native query này, nó không chứng minh production query đúng. **Độ phủ chỉ có ý nghĩa khi chạy chính đường SQL cần bảo vệ.**

Không nên duy trì hai bản query production/test khác nhau chỉ để test H2 xanh nếu mục tiêu là kiểm tương thích với PostgreSQL. Làm vậy đang kiểm hai implementation.

### 4.2. Một số khác biệt dialect cần tìm trong code

| Chủ đề | PostgreSQL có đặc trưng đáng kiểm | Vì sao test engine khác dễ bỏ sót |
|---|---|---|
| JSONB | Operators, cast, GIN, containment | Có thể dùng text/JSON implementation khác |
| Upsert | `INSERT ... ON CONFLICT ... DO UPDATE` | Syntax và conflict target khác |
| Returning | `RETURNING id, created_at` | Chế độ trả generated values khác |
| UUID | Native `uuid` | Có thể lưu binary/char/string |
| Array | PostgreSQL arrays và operators | Mapping JDBC/SQL khác |
| CTE | `WITH`, recursive/`MATERIALIZED` behavior | Planner/syntax khác |
| Enum | PostgreSQL enum type hoặc string column | Mapping và migration khác |
| Partial index | `WHERE ...` ở index definition | Engine khác có thể không hỗ trợ |
| Expression index | Index trên expression/collation | Planner/type semantics khác |
| Case-insensitive search | `ILIKE`, collations, `citext` extension | Cách so sánh khác |
| Row locks | `FOR UPDATE`, `SKIP LOCKED` | Transaction/lock model khác |

Không phải ứng dụng nào cũng dùng các tính năng này. Đối với test portability, hãy liệt kê **những feature project đang dùng**, tránh biến một bài persistence test thành một benchmark không liên quan.

## 5. Kiểu dữ liệu và mapping ORM không hoàn toàn di động

Một entity Java có thể nhìn giống nhau trên nhiều database:

```java
@Entity
@Table(name = "purchase_orders")
class PurchaseOrder {

    @Id
    private UUID id;

    @Column(name = "external_ref", nullable = false)
    private String externalRef;

    @Column(name = "total_amount", precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at")
    private OffsetDateTime createdAt;

    // Constructors, getters, mapping khác...
}
```

Nhưng giá trị lưu, độ chính xác và cách đọc lại phụ thuộc database engine, column type, JDBC driver, Hibernate dialect và phiên bản mapping.

| Loại dữ liệu | Rủi ro khi test trên DB giả lập | Điều nên kiểm trên PostgreSQL |
|---|---|---|
| `UUID` | Lưu dạng text/binary hoặc coercion khác | Round-trip UUID, index/constraint, generated ID |
| `NUMERIC(p,s)` / `BigDecimal` | Rounding, overflow hoặc precision khác | Decimal scale, boundary và constraint |
| `TIMESTAMPTZ` | Chuyển zone/offset khác | Instant lưu/đọc đúng, session timezone |
| `TIMESTAMP` không zone | Có thể bị hiểu như instant | LocalDateTime semantics theo contract |
| `JSONB` | Lưu chuỗi raw thay vì JSON canonicalized | Query, type, field access và null semantics |
| `TEXT`/`VARCHAR` | Độ dài và collation khác | Truncation/error, Unicode round-trip |
| `BOOLEAN` | Giá trị numeric/string coercion khác | SQL mapping và default |
| `ENUM` | Chế độ mapping khác | Giá trị không hợp lệ và migration enum |
| `BYTEA`/LOB | Blob/streaming implementation khác | Binary round-trip, size limits |
| Generated columns | Expression/default do DB xử lý | Giá trị sau SQL/commit và reload |

### 5.1. Timestamp với timezone không có nghĩa database lưu tên timezone

Với PostgreSQL, `TIMESTAMPTZ` biểu diễn thời điểm theo cơ chế timestamp with time zone, nhưng không lưu nguyên tên zone như `Asia/Ho_Chi_Minh`. Cách hiển thị phụ thuộc timezone của session. Test cần quyết định liệu contract cần giữ **instant** hay giữ **múi giờ do người dùng chọn** trong một cột riêng.

Ví dụ một assertion nên tập trung vào instant:

```java
OffsetDateTime expected =
    OffsetDateTime.parse("2026-12-12T10:00:00+07:00");

OffsetDateTime actual = repository.loadTimestamp(orderId);

assertThat(actual.toInstant())
    .isEqualTo(expected.toInstant());
```

Đây là ví dụ yêu cầu repository method trả đúng kiểu, mapping và precision phù hợp. Nếu database làm tròn/truncate đơn vị thời gian, hãy xác định precision theo schema thay vì assert nanosecond không được DB bảo đảm.

### 5.2. `BigDecimal` và tiền tệ

Không dùng `double` để làm phép tính tiền nếu contract yêu cầu độ chính xác thập phân. Test với PostgreSQL `NUMERIC(14,2)` cần kiểm:

- Giá trị 0 và giá trị giới hạn.
- Scale/rounding policy khi nhập nhiều hơn hai chữ số thập phân.
- Negative values bị constraint từ chối.
- Tổng cộng không overflow precision.
- Serialization JSON và conversion sang `BigDecimal` đúng.

Nếu H2 làm tròn khác vì schema không tương đương, test có thể báo sai hoặc bỏ sót bug thực. Chạy chính migration PostgreSQL giúp giảm sai lệch đó.

## 6. Migration là một phần của hệ thống cần kiểm

Một test dùng Hibernate `ddl-auto=create-drop` sẽ có bảng do ORM tự sinh. Điều đó dễ chạy nhưng **không chứng minh Flyway/Liquibase migrations được áp dụng đúng** khi deploy.

Hãy phân biệt:

- **ORM metadata:** entity, mapping, converter, relation.
- **Migration:** phiên bản schema được triển khai, index, constraint, trigger, extension, seed data nếu có.
- **Database runtime:** SQL dialect, permissions, collation, extensions, timezone và isolation.
- **Application config:** datasource, dialect, transaction manager, schema namespace.

Một integration test thực trên PostgreSQL nên sử dụng schema do **cùng migration path** với ứng dụng thực tạo ra.

```mermaid
flowchart LR
    A["Testcontainers PostgreSQL target version"] --> B["Flyway/Liquibase migration"]
    B --> C["Database schema đã version"]
    D["Hibernate mapping"] --> E["Validate against schema"]
    C --> E
    E --> F["Repository/native SQL"]
    F --> G["Test constraint, query, commit"]
```

### 6.1. Cấu hình minh họa

```yaml
# application-it.yml: các thuộc tính minh họa của Spring Boot
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
```

Với strategy này, migration chuẩn bị schema, còn ORM có thể kiểm metadata mapping ở mức phù hợp. Tuy nhiên, `ddl-auto: validate` **không thay thế** test chức năng của index, trigger hoặc mọi ràng buộc; nó cũng không phát hiện mọi khác biệt hành vi SQL.

Không tạo một bộ DDL “dành riêng cho H2” rồi kết luận migration PostgreSQL đã chạy đúng. Nếu hệ thống có migration thực, cần test nó trên engine đích trước khi phát hành.

### 6.2. Extension và quyền tạo extension

PostgreSQL có thể sử dụng `pgcrypto`, `citext`, `uuid-ossp` hoặc extension khác. Nếu migration yêu cầu quyền đặc biệt mà container test chạy dưới user có quyền cao hơn production, test vẫn có thể xanh dù deploy thiếu quyền.

Muốn kiểm deployment fidelity cần thêm kiểm tra role/permission hoặc môi trường staging tương ứng, không chỉ PostgreSQL container chạy mặc định với user có quyền khác production.

## 7. Constraint khác nhau có thể thay đổi thời điểm lỗi xuất hiện

Các quy tắc dữ liệu cần được bảo vệ bằng **database constraints** khi rủi ro liên quan cạnh tranh/đồng bộ nhiều process:

- `PRIMARY KEY` và `UNIQUE`.
- `NOT NULL`.
- `FOREIGN KEY`.
- `CHECK`.
- Unique index có điều kiện hoặc expression.
- Deferred constraints được hỗ trợ.

### 7.1. Ví dụ unique theo tenant

```sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_ref TEXT NOT NULL,
    amount NUMERIC(14,2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT uq_tenant_external
        UNIQUE (tenant_id, external_ref)
);
```

Test phải assert **cùng tenant + cùng externalRef** bị từ chối, còn **khác tenant + cùng externalRef** hợp lệ theo contract. Nếu mock repository chỉ kiểm `existsByExternalRef()` trước khi save, nó không tái hiện race giữa hai request cùng tạo order.

### 7.2. `NULL` trong unique constraint không nên suy đoán

Trong PostgreSQL, unique constraint thông thường cho phép nhiều row có `NULL` trong cùng column, vì `NULL` được coi là distinct cho kiểm unique theo mặc định. PostgreSQL mới có tùy chọn `NULLS NOT DISTINCT` cho những trường hợp muốn coi NULL là trùng; behavior và availability phụ thuộc phiên bản/schema.

Nếu quy tắc nghiệp vụ coi NULL là một giá trị phải unique, cần thiết kế DDL phù hợp. Không suy luận behavior từ H2/SQLite vì engine/version khác có thể có quy tắc hoặc option khác.

### 7.3. Constraint được kiểm lúc flush hay commit?

```sql
CREATE TABLE reservation_refs (
    id UUID PRIMARY KEY,
    external_ref TEXT NOT NULL,
    CONSTRAINT uq_reservation_external
        UNIQUE (external_ref)
        DEFERRABLE INITIALLY DEFERRED
);
```

Với constraint hoãn kiểm tra như trên, hai row trùng `external_ref` có thể được INSERT/flush trong transaction và chỉ bị từ chối ở **COMMIT**.

| Điểm quan sát | Điều chứng minh | Giới hạn |
|---|---|---|
| `save(entity)` | Entity được đưa vào persistence workflow | SQL/constraint có thể chưa chạy |
| `flush()` | SQL cần đồng bộ đã được gửi | Deferred constraint có thể chưa được kiểm |
| Query cùng transaction | Row có thể được nhìn thấy trong transaction đó | Chưa chứng minh commit |
| `commit` thành công | Transaction được hoàn tất theo DB semantics | Async consumer chưa chắc xử lý |
| Đọc từ transaction mới | Committed state có thể được quan sát | Không mặc định kiểm mọi side effect |

Nếu `@DataJpaTest` rollback sau mỗi method, một bài chỉ flush sẽ không phát hiện đầy đủ lỗi ở commit. Cần bài test riêng để kiểm deferred constraint và service transaction thật.

## 8. Transaction isolation: database khác, kết luận khác

Trong hệ thống nhiều request, correctness phụ thuộc các transaction được cách ly như thế nào. Một database in-memory có thể chạy chỉ một connection trong test, làm biến mất race vốn xuất hiện trên PostgreSQL với pool nhiều connection.

Các hiện tượng cần biết:

| Hiện tượng | Mô tả | Ý nghĩa nghiệp vụ |
|---|---|---|
| Dirty read | Đọc giá trị transaction khác chưa commit | Dễ ra quyết định trên dữ liệu sẽ rollback |
| Non-repeatable read | Đọc một row hai lần ra kết quả khác do commit khác | Cần hiểu snapshot/isolation |
| Phantom read | Query cùng điều kiện trả thêm/bớt row | Ảnh hưởng kiểm count/range |
| Lost update | Hai thao tác đọc-cập nhật khiến một update bị ghi đè | Tồn kho, số dư, counter sai |
| Write skew | Hai transaction thỏa điều kiện riêng nhưng cùng phá invariant | Quy tắc có nhiều row/aggregate |
| Serialization failure | DB yêu cầu retry transaction do conflict | Cần retry policy ở transaction boundary |

### 8.1. PostgreSQL `READ COMMITTED` và `REPEATABLE READ`

Ở PostgreSQL:

- `READ COMMITTED` là isolation mặc định thông dụng; mỗi statement đọc dữ liệu committed theo snapshot được lấy cho statement đó. Transaction vẫn có thể thấy thay đổi của chính nó.
- `REPEATABLE READ` dùng snapshot nhất quán hơn cho transaction; có thể quan sát khác `READ COMMITTED` và trong một số conflict DB sẽ abort transaction.
- `SERIALIZABLE` nhằm tạo lịch thực thi tương đương tuần tự theo semantics của engine, nhưng transaction có thể fail với serialization error và cần retry ở cấp phù hợp.
- PostgreSQL tiếp nhận mức `READ UNCOMMITTED` với behavior gần `READ COMMITTED`; không dùng nó để kỳ vọng dirty read.

Những điểm này không có nghĩa mọi hiện tượng đều xảy ra ở mỗi transaction; để chứng minh một bug hoặc bảo đảm, cần thiết kế **hai transaction/connection độc lập** và điểm đồng bộ có chủ đích.

### 8.2. Sai lầm với test một transaction

Ví dụ test:

```java
@Test
@Transactional
void reserveStock() {
    var item = stockRepository.findById(sku).orElseThrow();
    item.setAvailable(item.getAvailable() - 1);
    entityManager.flush();

    assertThat(item.getAvailable()).isEqualTo(9);
}
```

Test này có thể xanh với H2 hoặc PostgreSQL, nhưng **không** kiểm hai request cùng đọc `available = 10` rồi cùng trừ một. Vì chỉ có một transaction, nó không đánh động race.

Cần tách mục tiêu:

- Đơn luồng: test mapping, validation, constraint và flush.
- Nhiều transaction: test competition, locks/optimistic versioning và business invariant.
- Nhiều process/worker: test isolation của queue/cache/DB ngoài JVM.

**Đừng đánh đồng việc đổi database sang PostgreSQL với việc đã kiểm concurrency.** Engine thật là điều kiện cần, nhưng phải tạo lịch tranh chấp thực tế.

## 9. Khóa, deadlock và `SKIP LOCKED`

PostgreSQL cung cấp row-level locking và nhiều câu SQL xử lý concurrency. Một ví dụ job dispatcher:

```sql
SELECT id
FROM outbox_events
WHERE published_at IS NULL
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT 20;
```

Hai worker có thể chọn các job chưa bị lock, bỏ qua những row đang bị lock bởi worker khác. Một bài dùng fake repository và vòng lặp `Map` có thể kiểm ordering/in-memory state nhưng không chứng minh locking semantics.

Những điểm phải kiểm với engine thật:

- Hai worker không xử lý cùng một outbox row trong tình huống cạnh tranh được thiết kế.
- Row lock thực sự giữ tới khi transaction kết thúc.
- Transaction timeout/deadlock được xử lý bằng retry hoặc error policy phù hợp.
- Thứ tự lấy row dựa trên `ORDER BY` rõ ràng, không dựa vào physical order.
- `SKIP LOCKED` có thể tạo một view không nhất quán của hàng đợi theo thời điểm, nên phù hợp workload kiểu queue chứ không phải mọi truy vấn nghiệp vụ.

### 9.1. Thiết kế test concurrency có điều phối

Một bài concurrency test tốt nên:

1. Khởi tạo fixture và commit trước khi bắt đầu worker.
2. Tạo **hai connection/transaction độc lập**, không dùng cùng `EntityManager` hoặc cùng test transaction.
3. Dùng `CountDownLatch`, `CyclicBarrier` hoặc hook test ở điểm đã được xác định để phối hợp thời điểm hai transaction.
4. Thực hiện hành động gây tranh chấp theo lịch rõ.
5. Đợi các operation hoàn tất với timeout hữu hạn.
6. Query **committed final state** ở transaction mới.
7. Assert invariant: không oversell, không double-booking, không xử lý cùng job.
8. Cleanup chỉ dữ liệu thuộc test.

```mermaid
sequenceDiagram
    participant T as JUnit Test
    participant A as Transaction A
    participant B as Transaction B
    participant PG as PostgreSQL
    T->>PG: Seed & commit stock = 1
    par Hai transaction độc lập
      A->>PG: Đọc/lock stock row
      B->>PG: Cạnh tranh đọc/lock row
    end
    A->>PG: Reserve / commit
    B->>PG: Reserve hoặc reject/retry theo contract
    T->>PG: SELECT committed final stock + reservations
    PG-->>T: Invariant đúng, không oversell
```

Không dùng `Thread.sleep(100)` để “ép hai transaction chạy đồng thời”: scheduling trên CI thay đổi. Các assertion “transaction B phải còn block sau đúng 50 ms” cũng dễ flaky; nếu phải test lock blocking, dùng đồng bộ điểm bắt đầu, deadline phù hợp và kiểm cuối cùng.

### 9.2. Tại sao Testcontainers không tự động giải quyết race?

Testcontainers cung cấp PostgreSQL thật, nhưng:

- Nếu test vẫn chạy tuần tự, không có race.
- Nếu service đang dùng một transaction duy nhất, các connection khác không tham gia.
- Nếu datasource pool chỉ cấp một connection, cạnh tranh có thể bị serialize ngoài ý muốn.
- Nếu các ID test khác nhau và không cùng tranh chấp invariant, không tạo conflict.
- Nếu chỉ assert kết quả in-memory, có thể bỏ qua committed state sai.

Concurrency test cần cả **môi trường đúng** lẫn **kịch bản đồng thời đúng**.

## 10. Ordering, collation và case sensitivity

Một truy vấn không có `ORDER BY` thường **không cam kết thứ tự các row**. Trên H2, test có thể luôn nhận thứ tự INSERT vì dataset nhỏ, dẫn đến giả định sai:

```java
List<OrderEntity> result = repository.findAll();

assertThat(result.get(0).getExternalRef())
    .isEqualTo("first-created"); // Bẫy nếu query không ORDER BY
```

Nếu contract yêu cầu “mới nhất trước”, cần query rõ:

```sql
SELECT *
FROM purchase_orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC;
```

Dùng cột ID làm tie-breaker khi `created_at` trùng nhau, nếu thứ tự ổn định là bắt buộc. Không dựa vào primary-key physical ordering trong database.

### 10.1. Unicode, collation và tìm kiếm không phân biệt hoa thường

Các giá trị như `Nguyễn`, `nguyễn`, `NFC/NFD` hoặc ký tự có dấu có thể có comparison/order khác nhau tùy collation, extension và query. Một H2 in-memory database không chứng minh:

- Index có collation đúng trên PostgreSQL.
- Unique constraint có chặn những giá trị được coi tương đương theo nghiệp vụ.
- Query `ILIKE`/`LOWER`/`citext` đúng với dữ liệu thật.
- Unicode normalization được thực hiện hay không.
- Pagination theo sort ổn định khi có ký tự đa ngôn ngữ.

Hãy xác định **business contract** trước: case-insensitive email có thể cần normalization hoặc type/index cụ thể; tên người dùng có thể cần giữ nguyên chính tả. Không tự coi tất cả Unicode tương đương bằng một phép lowercase.

## 11. Null, empty string, default và generated values

Một fake repository đơn giản thường lưu object Java **nguyên dạng**, trong khi database thật áp dụng:

- `NOT NULL`, `DEFAULT` và `CHECK`.
- Trigger tạo/cập nhật field.
- Column generation/computed expressions.
- Identity/sequence/UUID generation.
- Conversion giữa JSON `null`, SQL `NULL` và JSONB value `null`.
- Truncation/rounding hoặc lỗi khi dữ liệu vượt giới hạn.

Ví dụ SQL:

```sql
CREATE TABLE audit_records (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    action TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Một entity chưa flush có thể không phản ánh giá trị database default, tùy mapping/generation strategy. Nếu test nhắm vào generated value, hãy thực hiện SQL/flush rồi reload đúng cách; khi cần chứng minh committed state, hoàn tất transaction và đọc ở transaction mới.

### 11.1. `save` không cam kết đã commit

Trong JPA/Hibernate, persistence context có first-level cache và dirty checking:

```text
entity.setStatus("PAID")   -> object Java được sửa
repository.save(entity)   -> entity được quản lý/merge
entityManager.flush()     -> những SQL cần thiết được gửi
transaction commit        -> transaction hoàn tất thành công
new transaction SELECT    -> đọc committed state
```

`findById` trong cùng persistence context có thể trả về object đang managed mà không SELECT database mới. Để kiểm round-trip SQL trong transaction, dùng `flush → clear → query`; để kiểm durability/visibility, cần commit rồi đọc độc lập.

Đây là ranh giới thường bị bỏ qua khi so sánh H2 với PostgreSQL: **một test xanh giả có thể do cách viết assertion, không phải chỉ do engine giả lập**.

## 12. Cấu hình Spring Boot có thể âm thầm thay datasource

Trong Spring Boot, `@DataJpaTest` là một persistence test slice, thường chỉ nạp JPA entities, repositories và các thành phần persistence liên quan. Tùy dependencies/version/configuration, nó có thể thay datasource bằng **embedded test database** nếu có sẵn.

Ví dụ:

```java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository orders;

    // Không tự suy rằng đang dùng PostgreSQL chỉ vì
    // application.yml mặc định có JDBC URL PostgreSQL.
}
```

Để **không** tự thay datasource mà test đã cấu hình:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryPostgresIT {
    // Cần cấp PostgreSQL connection thật ở test runtime.
}
```

`replace = NONE` **không tự tạo container**. Nó chỉ xử lý cơ chế datasource replacement của test auto-configuration; vẫn cần PostgreSQL instance, driver, username/password, migration và readiness.

### 12.1. Các câu hỏi preflight trước khi tin kết quả

- Test đang chạy với JDBC URL và driver nào?
- Container PostgreSQL có thực sự khởi động không?
- `@ActiveProfiles("it")` đang dùng file nào, biến môi trường nào override?
- Có embedded H2 trên test classpath vô tình làm datasource bị thay không?
- Migration thực đã chạy trên datasource đó chưa?
- Hibernate dialect có khớp DB engine/version không?
- Có schema/search_path hoặc table trùng tên ở database khác không?
- Test đọc trên **cùng database** mà service ghi hay ở datasource khác?

Một assertion hoặc log trên connection metadata có thể là guardrail bổ sung để tránh “tên test là Postgres nhưng chạy H2”.

## 13. Dùng Testcontainers để chạy PostgreSQL mục tiêu

Một ví dụ Gradle Kotlin DSL cho dự án Spring Boot/JUnit đã có dependency management tương thích:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    // JDBC driver cần trong runtime application/test.
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Artifact minh họa dòng Testcontainers Java 1.x.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Flyway/Liquibase phụ thuộc cấu hình migration của dự án.
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Lưu ý phiên bản:** tên artifact/package Testcontainers có thể thay đổi giữa các major; chọn module/API theo phiên bản thực tế. `PostgreSQLContainer` khởi động PostgreSQL engine nhưng vẫn cần container runtime, image khả dụng, network và quyền phù hợp ở CI.

### 13.1. Ví dụ tích hợp JPA + PostgreSQL

Giả sử ứng dụng có entity `OrderEntity`, repository `OrderRepository` và Flyway migration tạo unique constraint `(tenant_id, external_ref)` cùng `amount >= 0`. Test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class OrderRepositoryPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", db::getJdbcUrl);
        properties.add("spring.datasource.username", db::getUsername);
        properties.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Test
    void uniqueReferenceIsScopedToTenant() {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();

        orders.saveAndFlush(
            new OrderEntity(UUID.randomUUID(), tenantA, ref,
                new BigDecimal("25.00"))
        );
        orders.saveAndFlush(
            new OrderEntity(UUID.randomUUID(), tenantB, ref,
                new BigDecimal("25.00"))
        );

        // Hai tenant khác nhau dùng cùng ref là hợp lệ.
        assertThat(
            orders.countByExternalRef(ref)
        ).isEqualTo(2L);
    }

    @Test
    void duplicateReferenceInSameTenantFailsAtSqlBoundary() {
        UUID tenant = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();

        orders.saveAndFlush(
            new OrderEntity(UUID.randomUUID(), tenant, ref,
                new BigDecimal("25.00"))
        );

        assertThatThrownBy(() ->
            orders.saveAndFlush(
                new OrderEntity(UUID.randomUUID(), tenant, ref,
                    new BigDecimal("30.00"))
            )
        ).isInstanceOf(DataIntegrityViolationException.class);
    }
}
```

Đây là **khung minh họa**, không phải chương trình độc lập: cần định nghĩa entity/repository, migrations, driver, phiên bản framework tương thích và import phù hợp. `countByExternalRef` là phương thức repository giả định được định nghĩa trong dự án.

### 13.2. Điều test trên chứng minh và chưa chứng minh

**Chứng minh trong điều kiện cấu hình đúng:**

- Câu SQL được Hibernate/JDBC gửi tới PostgreSQL thật.
- Unique constraint theo tenant hoạt động ở SQL boundary.
- Cùng ref khác tenant là hợp lệ theo migration.
- Exception được dịch qua Spring persistence layer theo cấu hình thực.

**Chưa chứng minh:**

- Service transaction đã commit; `@DataJpaTest` thường rollback test-managed transaction mặc định.
- Concurrent request tranh chấp cùng business key hoạt động đúng.
- Outbox event đã được gửi sau commit.
- Production chạy cùng timezone/collation/roles/topology.
- API HTTP đã map JSON đúng vào entity.

Sau lỗi unique/flush, transaction có thể đã rollback-only hoặc aborted. **Không tiếp tục query DB trong cùng transaction đã lỗi**. Một test method mới hoặc một transaction mới phù hợp sẽ giúp kiểm hậu quả.

### 13.3. Khi nào dùng `@ServiceConnection`?

Ở những phiên bản Spring Boot hỗ trợ Testcontainers service connections và có dependency tương ứng, có thể gắn `@ServiceConnection` lên container được nhận diện để cung cấp connection details cho Boot. Đây là một lựa chọn thay cho `@DynamicPropertySource` trong tình huống hỗ trợ.

Không giả định `@ServiceConnection` tồn tại/định nghĩa giống nhau ở mọi Boot version. Chọn một cách cấp connection thống nhất, đặc biệt khi dự án có cả JDBC datasource và R2DBC connection.

## 14. Test SQL đặc thù PostgreSQL bằng `JdbcTemplate`

Để kiểm một phần JSONB contract, có thể dùng `JdbcTemplate` thay vì buộc Hibernate map mọi toán tử. Mục đích là xác minh SQL thực thi đúng trên PostgreSQL mục tiêu.

Giả sử migration đã tạo `purchase_orders` như mục 4:

```java
@Test
void postgresJsonbQueryReturnsExpectedPriority() {
    UUID id = UUID.randomUUID();
    UUID tenant = UUID.randomUUID();
    String ref = "it-" + UUID.randomUUID();

    jdbc.update("""
        INSERT INTO purchase_orders (
            id, tenant_id, external_ref, attributes, total_amount
        )
        VALUES (?, ?, ?, CAST(? AS jsonb), ?)
        """,
        id, tenant, ref,
        "{\"priority\":\"high\",\"source\":\"mobile\"}",
        new BigDecimal("19.90")
    );

    String priority = jdbc.queryForObject("""
        SELECT attributes ->> 'priority'
        FROM purchase_orders
        WHERE id = ?
        """,
        String.class,
        id
    );

    assertThat(priority).isEqualTo("high");
}
```

Test này cần `JdbcTemplate` được inject và migration/table phù hợp. Nó kiểm cú pháp JSONB và giá trị trên PostgreSQL thật, **không** cần tạo một dialect H2 thay thế.

Khi source code production dùng một query JSONB cụ thể, bài test nên gọi chính repository/adapter thực, không chỉ một SQL gần giống viết lại trong test. Đoạn minh họa trên nhằm cho thấy cách xây assertion SQL.

### 14.1. Kiểm `ON CONFLICT` trong tình huống idempotency

Ví dụ PostgreSQL:

```sql
INSERT INTO purchase_orders (
    id, tenant_id, external_ref, attributes, total_amount
)
VALUES (
    :id, :tenant_id, :external_ref,
    CAST(:attributes AS jsonb), :total_amount
)
ON CONFLICT (tenant_id, external_ref)
DO NOTHING;
```

Một test hợp đồng có thể thực hiện hai lần cùng logical request, sau đó query DB và xác minh chỉ có một row với `(tenant_id, external_ref)`. Nhưng nếu mục tiêu là concurrency-safe idempotency, cần thêm test với hai transaction độc lập, bởi chạy tuần tự không mô phỏng được race.

Không mặc định `DO NOTHING` tương đương “trả cùng response ID lần trước”; application cần logic tra cứu ID đã tồn tại nếu đó là contract. Assertion phải kiểm cả database invariant và HTTP/service result.

## 15. Kiểm commit thật, không chỉ persistence context

Một test giả lập có thể “ghi” vào fake Map và đọc lại ngay, rồi được gọi là persistence integration. Với JPA, ngay cả trên PostgreSQL thật, test cũng có thể xanh giả vì:

- `save` chưa flush.
- `findById` trả entity đang managed trong first-level cache.
- Test `@Transactional` thấy dữ liệu chưa commit và cuối cùng rollback.
- Event listener `AFTER_COMMIT` không chạy vì không có commit.
- Constraint deferred chỉ được kiểm khi commit.

### 15.1. Test kiểm SQL round-trip

Dành cho mapping/query:

```java
OrderEntity order = orders.save(newOrder());
entityManager.flush();
UUID id = order.getId();
entityManager.clear();

OrderEntity reloaded = orders.findById(id).orElseThrow();

assertThat(reloaded.getExternalRef())
    .isEqualTo(expectedRef);
```

Điều này buộc truy vấn qua DB trong cùng transaction phù hợp, nhưng **không chứng minh committed state**.

### 15.2. Test kiểm service transaction

Dành cho committed behavior:

1. Test method **không** mở transaction bao ngoài nếu cần service tự commit.
2. Gọi public `@Transactional` service method qua Spring-managed bean/proxy.
3. Đợi method đồng bộ hoàn tất thành công.
4. Đọc dữ liệu từ transaction/connection mới.
5. Assert database invariant, sau đó cleanup theo ownership.

Ví dụ giả định:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderCommitIT {

    @Autowired
    OrderService service;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void orderIsVisibleAfterServiceTransactionCompletes() {
        UUID tenant = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();

        UUID id = service.createOrder(tenant, ref);

        try {
            Long count = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM purchase_orders
                WHERE id = ? AND tenant_id = ? AND external_ref = ?
                """,
                Long.class, id, tenant, ref
            );

            assertThat(count).isEqualTo(1L);
        } finally {
            // Ví dụ chỉ phù hợp nếu không có bảng con/foreign key
            // cần xóa trước; thiết kế cleanup theo schema thực.
            jdbc.update(
                "DELETE FROM purchase_orders WHERE id = ? AND tenant_id = ?",
                id, tenant
            );
        }
    }
}
```

Đây là khung cho một project có `OrderService.createOrder` và datasource PostgreSQL thật đã cấu hình. Nếu service có transaction propagation đặc biệt, async flow hoặc Spring proxy self-invocation, cần xem lại ranh giới commit thay vì suy từ annotation.

### 15.3. Vì sao `@DataJpaTest` và `@SpringBootTest` đều có vai trò?

- `@DataJpaTest`: kiểm mapping/repository/SQL với feedback tương đối nhanh, thích hợp rollback test transaction khi chỉ cần xác minh SQL boundary.
- `@SpringBootTest`: kiểm service wiring và transaction/application behavior xuyên nhiều lớp; có thể thêm MockMvc/API và PostgreSQL.
- Không thay thế tất cả repository tests bằng full application context; cũng không dùng JPA slice rollback để tuyên bố event sau commit đã được phát.

## 16. Database giả lập thường che khác biệt về quyền và kết nối

Test H2 local có thể mở một connection duy nhất mà không cần authentication/network. Production PostgreSQL có:

- Tài khoản với quyền riêng cho migration và application.
- Schema/search_path và quyền truy cập table/sequence.
- SSL/TLS hoặc network policy.
- Pool connections với timeout, max size và session settings.
- Transaction isolation/read-only settings.
- Connection reset khi trả lại pool.
- Statement timeout hoặc lock timeout.
- Extension và collation availability.

Một container PostgreSQL mặc định cũng **không sao chép đầy đủ topology production**, nhưng nó cho phép kiểm JDBC driver, SQL dialect và engine semantics tốt hơn H2.

Khi lỗi cần kiểm là quyền truy cập hoặc cấu hình network, cần môi trường mô phỏng role/TLS/topology phù hợp hoặc một deployment smoke test. Không suy luận “chạy trên PostgreSQL container” nghĩa là đã kiểm replication, failover hoặc proxy.

## 17. Từ database đến outbox và messaging

Một ứng dụng có thể tạo order và outbox record trong **cùng transaction** để publisher gửi event về sau. Đây là nơi khác biệt giữa fake và database thật trở nên đáng kể:

```mermaid
sequenceDiagram
    participant T as Integration Test
    participant S as OrderService
    participant DB as PostgreSQL
    participant P as Outbox Publisher
    participant MQ as Broker
    participant C as Consumer
    T->>S: createOrder(request)
    S->>DB: BEGIN
    S->>DB: INSERT order
    S->>DB: INSERT outbox
    S->>DB: COMMIT
    DB-->>S: Commit OK
    S-->>T: orderId
    P->>DB: Read committed outbox
    P->>MQ: Publish event
    MQ->>C: Deliver
    C->>C: Process side effect
```

Một fake repository có thể kiểm logic tạo hai object, nhưng không chứng minh **atomicity** của order + outbox write. Một JPA test rollback cũng không nhất thiết làm `AFTER_COMMIT` listener chạy.

Ma trận kiểm đúng:

| Mục tiêu | Test cần |
|---|---|
| Có tạo order/outbox object trước persist? | Unit test có thể đủ |
| Order và outbox row commit cùng nhau? | PostgreSQL thật, transaction thật |
| Rollback khi outbox insert thất bại? | PostgreSQL thật, kiểm không có committed row |
| Publisher đọc outbox chưa publish? | DB thật và worker/publisher phù hợp |
| Broker đã nhận event? | Broker thật hoặc test contract client phù hợp |
| Consumer idempotent khi duplicate event? | Broker + downstream state và ID riêng |

Khi test broker, dùng event/correlation ID riêng cho invocation, chờ kết quả cuối có timeout (ví dụ Awaitility) và không dùng sleep cố định. Không yêu cầu dựng Kafka cho mọi JPA mapping test; mỗi nhóm test cần ranh giới đúng mục tiêu.

## 18. Fixture phải phản ánh constraint thật và tránh va chạm

Một fake repository có thể chứa một dataset sạch tuyệt đối. Production có nhiều tenants, Unicode, giá trị null, dữ liệu lịch sử, duplicate logical requests, concurrent updates và timezones khác nhau.

### 18.1. Fixture hợp đồng tối thiểu

Ví dụ:

```text
testRunId         = mã lượt CI
workerId          = shard/worker khi có
testInvocationId  = UUID mới cho mỗi lần chạy test
tenantId          = UUID riêng khi kịch bản cần cô lập tenant
externalRef       = it-<testInvocationId>
idempotencyKey    = idem-<testInvocationId>
eventId           = UUID riêng cho logical event
```

Các quy tắc:

- Giữ nguyên idempotency key khi cố ý retry **cùng request**, nhưng đổi key giữa các logical requests.
- Giữ nguyên event ID khi cố ý test **duplicate delivery**, nhưng đổi ID giữa các test/worker.
- Seed dữ liệu bằng SQL/fixture helper có ownership rõ; không phụ thuộc record có sẵn.
- Không đo thứ tự khi query thiếu `ORDER BY`.
- Khi kiểm concurrency, tạo đúng điểm tranh chấp thay vì chỉ tạo nhiều ID độc lập.
- Cleanup có giới hạn theo tenant/ref/ID hoặc dùng database/container riêng.
- Không chạy `TRUNCATE` toàn bảng trên datasource dùng chung giữa worker.

### 18.2. Transaction test và cleanup

Rollback tự động thuận tiện cho repository test, nhưng không bao phủ:

- Service transaction độc lập đã commit.
- HTTP request xử lý trong server thread khác.
- Outbox/broker/Redis side effect.
- `REQUIRES_NEW` hoặc async task.
- Database/schema thay đổi ngoài transaction test.

Khi test phải commit, nên dùng `try/finally`/lifecycle cleanup phù hợp và báo rõ nếu cleanup thất bại. Nếu CI bị kill cứng, cleanup trong test không được bảo đảm chạy; cần cơ chế cleanup cấp job/container hoặc TTL cho tài nguyên sống lâu.

### 18.3. Test run độc lập với thứ tự

Một bài test chất lượng phải chạy được:

- Riêng lẻ.
- Trong cả suite.
- Sau một bài test khác đã dùng database.
- Lặp nhiều lần.
- Song song với một số worker.
- Trên CI không có dữ liệu cá nhân của lập trình viên.

Nếu một test “chỉ chạy được khi chạy đầu tiên”, thường có vấn đề fixture, cleanup, context cache hoặc lifecycle container chứ không phải lý do để tắt parallel.

## 19. CI với PostgreSQL Testcontainers: fidelity và giới hạn

Một pipeline integration test nên bảo đảm:

| Điều kiện | Vì sao cần |
|---|---|
| PostgreSQL image/version được pin hợp lý | Tránh hành vi/DDL thay đổi bất ngờ |
| Docker/container runtime khả dụng | Testcontainers có thể tạo server thật |
| JDBC driver/ORM version tương thích | SQL, type mapping và exception translation đúng |
| Migration từ source được chạy | Test schema sát với schema deploy |
| Database locale/timezone/extensions khi liên quan | Tránh khác biệt collation/time |
| Network/mapped port động | Không xung đột khi nhiều worker |
| Đủ CPU/RAM/disk | Tránh startup timeout và OOM |
| Isolation theo test/worker | Không đọc/xóa nhầm state |
| Log/test reports/container diagnostics | Có dữ liệu chẩn đoán khi test fail |
| Lifecycle container và Spring context cache tương thích | Tránh datasource cached trỏ tới container đã dừng |

### 19.1. Lỗi container lifecycle và Spring TestContext cache

Một `@Container static` do Testcontainers JUnit extension quản lý thường có vòng đời một **test class**; trong khi Spring TestContext có thể cache application context qua nhiều test classes có cấu hình tương thích. Nếu context cached giữ datasource tới container đã dừng, lớp test sau có thể fail khi chạy suite dù chạy riêng xanh.

Chọn một chiến lược:

- Container và context có vòng đời đồng bộ theo class.
- Container cấp suite/nhóm test được quản lý rõ ràng để cache context an toàn.
- Context được làm mới khi datasource cần đổi; không lạm dụng `@DirtiesContext` vì chi phí startup.
- Fixture được reset/cô lập nếu nhiều bài test dùng một database container.

`@DirtiesContext` loại context khỏi cache, **không** tự xóa row đã commit hoặc message của broker.

### 19.2. Không cần khởi động PostgreSQL cho tất cả test

Phân tầng:

| Tầng CI | Database | Mục tiêu |
|---|---|---|
| Fast unit | Mock/fake repository | Domain logic, boundary values |
| ORM slice | PostgreSQL Testcontainers cho các mapping/query quan trọng | SQL, constraints, schema |
| API integration | Spring Boot + PostgreSQL | Controller → service → DB/commit |
| Concurrency suite | PostgreSQL với nhiều transaction | Locks, isolation, idempotency |
| Outbox/messaging | PostgreSQL + broker | Atomicity, publish/consume |
| Deployment smoke | Environment được triển khai | Credential, network, migrations/permissions |

Mục tiêu là **fidelity đúng rủi ro** chứ không làm mọi test nặng bằng nhau.

## 20. Những anti-pattern gây false positive

| Anti-pattern | Vì sao sai | Cách cải thiện |
|---|---|---|
| “Chạy H2 nên chắc chắn chạy PostgreSQL” | Engine và dialect khác | Bổ sung test trên PostgreSQL thật |
| H2 `MODE=PostgreSQL` được coi là PostgreSQL | Chỉ có mức compatibility có giới hạn | Test schema/query/constraint trên target engine |
| Mock `repository.save` rồi tuyên bố đã kiểm persistence | Không có SQL/transaction | Dùng repository và DB thật |
| Dùng `ddl-auto=create-drop` thay migration thật | Schema test khác deploy | Chạy Flyway/Liquibase thực |
| `@DataJpaTest` vô tình chọn embedded DB | Kiểm sai engine | `replace = NONE` và datasource động |
| Assert entity getter sau `save` | Chỉ kiểm object managed | Flush + clear/query; commit khi cần |
| Test tất cả bên trong một transaction rollback | Không kiểm commit/AFTER_COMMIT | Service transaction riêng và committed-state assertion |
| Test chỉ một thread rồi tuyên bố concurrency-safe | Không có race | Hai transaction/connection và synchronization |
| Dùng `Thread.sleep` tạo tranh chấp | Timing phụ thuộc CI | Barrier/latch và kiểm final invariant |
| Query không `ORDER BY` nhưng assert thứ tự | DB không bảo đảm ordering | Sort và tie-breaker rõ |
| Giả định collation/Unicode giống mọi DB | Locale/engine khác | Test trên target config |
| Dùng một `test-order` cho mọi worker | Unique conflicts và cleanup đụng nhau | UUID/namespace theo invocation |
| `TRUNCATE` trên database dùng chung | Xóa dữ liệu của worker khác | Cleanup theo ownership hoặc DB riêng |
| Kiểm exception tại `save` khi DB chỉ kiểm ở commit | Sai ranh giới | Flush/commit đúng thời điểm |
| Dùng JSON text trên H2 để “giả” PostgreSQL JSONB | Không kiểm operator/index/semantics | PostgreSQL JSONB test |
| Khởi động Testcontainers nhưng service dùng datasource khác | False sense of fidelity | Kiểm connection metadata/URL/profile |
| Pin image nhưng bỏ extension/permission/timezone | Container chưa đủ giống production | Tạo test riêng cho các yếu tố liên quan |
| Bỏ test Postgres vì CI thiếu Docker | Mất kiểm tra rủi ro thật | Cấp runner phù hợp và báo lỗi hạ tầng rõ |

## 21. Bài thực hành: tìm lỗi H2 xanh nhưng PostgreSQL đỏ

**Bối cảnh:** dịch vụ Checkout chạy PostgreSQL production. Một số test repository dùng H2; CI báo xanh, nhưng deploy gặp lỗi khi ghi order có JSONB metadata, hai worker nhận cùng idempotency key và điều kiện ràng buộc bị kiểm ở commit.

### 21.1. Yêu cầu thực hành

Thiết kế ba nhóm test, mỗi nhóm trả lời một câu hỏi khác nhau.

**Nhóm A — Business rules nhanh**

- Dùng fake repository hoặc test service không cần database.
- Kiểm `quantity > 0`, giá trị tiền không âm, trạng thái chuyển đổi hợp lệ.
- Không tuyên bố group A kiểm SQL, migration hay locking.

**Nhóm B — Persistence contract trên PostgreSQL**

- Tạo PostgreSQL Testcontainers với version mục tiêu.
- Chạy migration thật.
- Kiểm UUID/`NUMERIC`/`TIMESTAMPTZ`/JSONB round-trip.
- Kiểm unique key `(tenant_id, external_ref)` và `CHECK(amount >= 0)`.
- Kiểm native query dùng JSONB và `ORDER BY` có tie-breaker.
- Kiểm dữ liệu bị từ chối ở flush hoặc commit đúng như schema quy định.

**Nhóm C — Nhiều transaction và API integration**

- Gọi service/API qua Spring context với transaction thật.
- Tạo hai transaction độc lập tranh chấp cùng idempotency key.
- Đợi cả hai kết thúc và query committed final state.
- Kiểm chỉ có một order hợp lệ theo contract và lỗi/trả kết quả đúng.
- Nếu outbox liên quan, kiểm order/outbox atomicity rồi broker/consumer ở bài test riêng.
- Cleanup theo test invocation ID, không xóa dữ liệu của nhóm khác.

### 21.2. Ma trận acceptance

| Mã | Scenario | Bằng chứng cần có |
|---|---|---|
| P01 | Mapping `UUID` | UUID round-trip trên PostgreSQL |
| P02 | `NUMERIC(14,2)` | Precision/scale và boundary đúng |
| P03 | `TIMESTAMPTZ` | Instant đúng qua read/write |
| P04 | JSONB containment | Native query thực trả đúng row |
| P05 | Unique theo tenant | Cùng tenant trùng ref fail, khác tenant thành công |
| P06 | Check amount | Amount âm bị DB từ chối |
| P07 | Deferred constraint | Commit lỗi dù flush có thể qua |
| P08 | Migration | Schema/version/extension phù hợp |
| P09 | Sorted pagination | `ORDER BY` và tie-breaker ổn định |
| P10 | Two transactions | Invariant không bị phá khi tranh chấp |
| P11 | API → DB | HTTP response và committed row nhất quán |
| P12 | Rollback | Không còn row/outbox từ transaction lỗi |
| P13 | Retry cùng key | Không tạo duplicate logical order |
| P14 | Concurrent CI workers | Fixture không trùng, cleanup đúng owner |
| P15 | Error mapping | Constraint conflict trả mã lỗi nghiệp vụ theo contract |
| P16 | DB engine guard | Test chứng minh đã kết nối PostgreSQL mục tiêu |

### 21.3. Tự đánh giá

1. Vì sao H2 ở `MODE=PostgreSQL` không được xem là PostgreSQL?
2. Nếu JPA entity test xanh trên H2, còn những phần nào của migration/SQL chưa được chứng minh?
3. Vì sao unique key phải được kiểm bằng database constraint thay vì chỉ `existsBy...()` rồi save?
4. `@AutoConfigureTestDatabase(replace = NONE)` có tự khởi động container không?
5. Nếu `saveAndFlush` chạy thành công nhưng deferred constraint fail ở commit, bài test cần thay đổi ranh giới assertion thế nào?
6. Vì sao `@Transactional` ở test method có thể che lỗi service commit?
7. Để kiểm `SKIP LOCKED`, hai worker phải có những transaction/connection như thế nào?
8. Vì sao `ORDER BY created_at DESC` có thể chưa đủ ổn định nếu timestamp trùng?
9. PostgreSQL `TIMESTAMPTZ` có giữ nguyên tên timezone của người dùng không?
10. Vì sao đổi physical naming strategy có thể phá migration dù JSON DTO không đổi?
11. Testcontainers PostgreSQL có tự kiểm được network/TLS/permissions của deployment không?
12. Khi chạy suite song song, cách nào bảo đảm cleanup không ảnh hưởng worker khác?
13. Một test mock repository có thể được giữ lại khi nào và nên được đặt tên ra sao?
14. Test API → DB xanh nhưng không hề publish event có chứng minh messaging đúng không?

## 22. Checklist trước khi tin một persistence integration test

- [ ] Đã xác định rõ database mục tiêu và những behavior phụ thuộc engine.
- [ ] Test phân biệt mock/fake, in-memory database, compatibility mode và target engine.
- [ ] Không dùng một test H2 để tuyên bố đã chứng minh dialect PostgreSQL.
- [ ] Có test trên đúng version PostgreSQL cho những query/constraint quan trọng.
- [ ] JDBC/R2DBC driver, ORM dialect và Spring profile thực sự hướng tới datasource mục tiêu.
- [ ] `@DataJpaTest` không vô tình thay datasource bằng embedded database.
- [ ] Migration thực được chạy; schema không chỉ được tạo bởi ORM test.
- [ ] Index, trigger, extensions và permissions được kiểm khi thuộc rủi ro nghiệp vụ.
- [ ] Dữ liệu `UUID`, `NUMERIC`, timestamps, Unicode và JSONB được round-trip đúng.
- [ ] Constraint được kiểm tại ranh giới flush/commit tương ứng.
- [ ] Assertion không chỉ đọc object managed trong persistence context.
- [ ] Bài cần committed state sử dụng transaction/connection đọc phù hợp.
- [ ] Test concurrency có ít nhất hai transaction thật và đồng bộ điểm tranh chấp.
- [ ] Query có `ORDER BY` và tie-breaker nếu contract yêu cầu thứ tự.
- [ ] Collation, case sensitivity và normalization được kiểm theo policy dữ liệu.
- [ ] Fixture có ID riêng cho invocation và tenant/worker khi cần.
- [ ] Cleanup chỉ tác động dữ liệu test sở hữu; không xóa cả DB dùng chung.
- [ ] Spring context cache và Testcontainers lifecycle tương thích.
- [ ] Test outbox/broker phân biệt commit, publish ack và consumer side effect.
- [ ] CI runner có container runtime, image và tài nguyên phù hợp.
- [ ] Log lỗi chỉ ra SQLState, transaction boundary, migration, JDBC URL và correlation ID khi cần, không lộ secret.
- [ ] Fast unit tests và DB integration tests được phân tầng để tối ưu phản hồi.
- [ ] Tên test/độ phủ phản ánh đúng những gì thực sự đã chạy.

## Kết luận

**Database giả lập có giá trị khi mục tiêu là phản hồi nhanh hoặc kiểm quy tắc độc lập với engine**, nhưng nó không thể thay thế bằng chứng về SQL dialect, kiểu dữ liệu, migration, constraint, transaction isolation, locking và committed state của database mục tiêu. Đặc biệt, một test H2 xanh — kể cả khi bật compatibility mode — không đủ để kết luận service hoạt động đúng trên PostgreSQL.

Chiến lược đáng tin là kết hợp các tầng: dùng mock/fake cho business rules, dùng JPA/JDBC test với **PostgreSQL Testcontainers và migration thật** cho persistence contract, rồi mở rộng sang service/API và các transaction đồng thời khi rủi ro yêu cầu. Khi bảo vệ đúng ranh giới bằng assertion sau SQL/commit, fixture có ownership, cleanup an toàn và CI được cấp hạ tầng tương thích, nhóm phát triển sẽ phát hiện lỗi tích hợp thực thay vì chỉ nhận được cảm giác an tâm từ những bài test xanh giả.
