# Cập nhật test khi API, schema hoặc hành vi nghiệp vụ thay đổi

> **Chương:** Chẩn đoán và bảo trì  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một thay đổi nhỏ ở API có thể làm hỏng một đường đi dữ liệu rất dài. Ví dụ, trường `customerId` được đổi thành `customerReference`, database thêm unique constraint theo tenant, và quy tắc nghiệp vụ mới yêu cầu khách hàng chỉ được đặt một đơn đang mở cho cùng mã tham chiếu. Nếu chỉ sửa DTO và làm cho test cũ compile, suite có thể xanh nhưng không còn chứng minh hợp đồng mới. Nếu chỉ cập nhật expected status từ 200 thành 202, test có thể vô tình chấp nhận hành vi sai. Nếu migration chỉ được chạy trên database trống, dữ liệu production hiện hữu có thể không chuyển đổi được.

**Bảo trì test là một phần của thay đổi sản phẩm.** Mỗi khi API contract, schema hoặc business rule đổi, cần xác định invariant nào được giữ, invariant nào được thay thế, consumers nào bị ảnh hưởng và bằng chứng nào cần cập nhật. Mục tiêu không phải giữ mọi test cũ sống bằng mọi giá; mục tiêu là giữ lại những bằng chứng còn đúng, thay đổi những oracle đã lỗi thời một cách có chủ đích và bổ sung tests cho rủi ro mới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại thay đổi thành API contract, persistence/schema, domain behavior, integration configuration hoặc test-only refactor.
2. Truy vết thay đổi từ entry point tới DB, event và external dependencies.
3. Lập impact map nối requirement, code, migration, tests và consumers.
4. Cập nhật request/response fixtures mà vẫn giữ backward/forward compatibility cần thiết.
5. Thiết kế migration theo expand–migrate–contract và test trên dữ liệu có sẵn.
6. Thay đổi assertions theo business invariant mới thay vì nới lỏng assertion để CI xanh.
7. Phân biệt test đang lỗi vì sản phẩm regression với test fixture, contract hoặc setup đã lỗi thời.
8. Dùng JUnit 5, Spring TestContext, MockMvc, PostgreSQL Testcontainers và contract fixtures đúng phạm vi.
9. Kiểm thử consumer cũ/new producer và producer cũ/new consumer khi rollout không đồng thời.
10. Bảo trì builders, factories, SQL fixtures, test data và snapshots mà không che bug.
11. Xử lý flaky tests, shared state, parallel execution và test migrations an toàn.
12. Tạo quy trình review/CI để mỗi thay đổi API/schema/business rule có bằng chứng kiểm thử phù hợp.

## 1. Test là bằng chứng cho hợp đồng, không phải bản sao của implementation

Một integration test tốt trả lời: **nếu một thành phần thay đổi, hệ thống còn giữ đúng hành vi mà caller hoặc business owner đã cam kết không?**

Hãy phân biệt ba thứ:

- **Implementation detail:** class name, method nội bộ, thứ tự gọi helper, tên biến, cấu trúc package.
- **Observable contract:** HTTP method/path/status/schema, DB constraint và persisted state, message schema, external request, authorization result.
- **Business invariant:** điều kiện đúng của domain, ví dụ tổng tiền khớp dòng hàng, một idempotency key chỉ tạo một logical operation, tenant A không sửa dữ liệu tenant B.

Nếu refactor đổi tên `OrderMapper` nhưng output không đổi, không cần sửa test chỉ vì tên class. Nếu API đổi field `amount` từ JSON string sang number, consumer có thể bị ảnh hưởng; phải cập nhật contract fixtures và compatibility tests. Nếu business rule đổi từ “một đơn mở” sang “nhiều đơn mở nhưng không trùng idempotency key”, expected state phải được cập nhật và test scenario mới phải phản ánh rule đó.

### Bốn câu hỏi trước khi sửa test

1. **Điều gì đã thay đổi?** Contract, invariant, schema hay chỉ implementation?
2. **Ai phụ thuộc vào điều đó?** API clients, database readers, message consumers, provider adapters, batch jobs?
3. **Bằng chứng cũ nào còn đúng?** Có thể giữ nguyên assertion nào?
4. **Bằng chứng mới nào cần có?** Test nào sẽ fail nếu implementation không thực hiện change đúng?

Đừng bắt đầu bằng việc sửa assertion đang đỏ. Hãy bắt đầu bằng change description/acceptance criteria và đối chiếu với failure.

## 2. Phân loại thay đổi để biết test nào phải xem lại

| Loại thay đổi | Ví dụ | Test surface cần rà soát |
|---|---|---|
| API request | Field rename, required/optional, type, validation | Controller, JSON binding, validation, client contracts |
| API response | Status code, pagination, error schema | HTTP integration, API consumer fixtures |
| API semantics | Idempotency, partial update, authorization | Service + HTTP + DB state |
| DB schema | Column type/scale, nullability, index, FK, unique | Migration, repository, transaction tests |
| Domain behavior | Pricing, eligibility, state transition | Unit + integration tests quanh rule |
| Event schema | Field/version/header/partition key | Producer serializer, consumer compatibility, broker |
| External provider | URL, auth, timeout, amount unit | HTTP client, request/response contract, retry |
| Time policy | Expiry, business date, retention | Clock fixtures, SQL boundary, scheduler |
| Security | Claim, tenant mapping, role/permission | Authentication + authorization + DB ownership |
| Test infrastructure | Container image, JDK, framework version | Test lifecycle, startup/readiness, CI reliability |
| Refactor test support | Builder, fixture factory, cleanup helper | Tất cả callers của helper và isolation |

Một PR có thể chứa nhiều loại thay đổi. Ví dụ “thêm currency” đồng thời ảnh hưởng API validation, amount calculation, DB precision, event payload và provider adapter. Hãy chia thành các boundary có owner, không gắn nhãn chung “update integration tests”.

## 3. Impact map: truy vết từ requirement tới bằng chứng

Trước khi chỉnh file test, tạo bảng:

| Requirement/change ID | Contract/invariant | Thành phần | Test hiện có | Test cần cập nhật/bổ sung |
|---|---|---|---|---|
| API-014 | `customerReference` là field public | Controller/DTO | `OrderApiIT` | Request fixture + validation |
| DB-022 | Unique theo `(tenant_id, customer_reference)` | Migration/repository | `OrderRepositoryIT` | Migration dữ liệu cũ + concurrent insert |
| BIZ-031 | Cho phép nhiều đơn mở, nhưng key không được lặp | Domain/service | `OrderServiceTest` | State transition + duplicate key |
| EVT-009 | Event v2 thêm `customerReference` | Outbox/consumer | `OrderEventIT` | Producer JSON + old consumer fixture |
| AUTH-006 | Tenant lấy từ principal | Security/repository | `OrderSecurityIT` | Cross-tenant regression |

### Một change có thể tác động gián tiếp

Schema column rename không chỉ ảnh hưởng entity:

```mermaid
flowchart TD
    A["Requirement: rename customer_id"] --> B["HTTP request/response DTO"]
    A --> C["Domain model"]
    A --> D["JPA/JDBC mapping"]
    A --> E["DB migration + indexes"]
    A --> F["Outbox/event schema"]
    E --> G["Legacy data/backfill"]
    F --> H["Consumers and replay fixtures"]
    B --> I["API contract tests"]
    D --> J["PostgreSQL integration tests"]
    G --> J
    H --> K["Compatibility tests"]
```

Sơ đồ là bản đồ impact, không có nghĩa mọi thay đổi field đều cần đổi tất cả nodes. Hãy ghi “not affected” với lý do khi một boundary đã được xác minh không bị tác động; đừng bỏ qua consumers chỉ vì compiler không biết tới chúng.

## 4. Đánh giá test cũ: giữ, sửa, thay hoặc bỏ

Mỗi test liên quan thay đổi nên được xếp vào một trong bốn quyết định:

| Quyết định | Khi nào | Ví dụ |
|---|---|---|
| **Keep** | Invariant không đổi, test vẫn quan sát đúng contract | Tenant A không được đọc order B |
| **Update** | Contract/input/expected thay đổi nhưng mục tiêu test còn đúng | Request fixture đổi field name |
| **Replace** | Test cũ gắn chặt implementation hoặc không còn chứng minh invariant | Mock call-order test thay bằng DB state assertion |
| **Remove** | Requirement đã bị loại bỏ và không còn consumer/compatibility obligation | Test cho endpoint đã sunset sau migration hoàn tất |

**Không xóa test chỉ vì nó khó sửa.** Trước khi bỏ, kiểm tra test có đang bảo vệ backward compatibility, data migration, rollback hoặc một incident regression trước đây không. Nếu test trở nên redundant, ghi test khác đang cung cấp bằng chứng tương đương.

### Khi nào một test “lỗi thời”?

- Test mong response field cũ, trong khi API contract đã version/breaking change được chấp thuận.
- Test assert một call sequence nội bộ không còn là yêu cầu.
- Test sử dụng schema giả đã khác migration thật.
- Test fixture chứa trạng thái không còn hợp lệ theo domain.
- Test kiểm tra một policy đã bị thay thế, nhưng không còn compatibility window.

Test không lỗi thời chỉ vì implementation mới làm test fail. Nếu invariant vẫn còn, fail là tín hiệu cần sửa code hoặc test setup, không phải tự động đổi expected.

## 5. Quy trình cập nhật test theo từng thay đổi

Một workflow có thể lặp lại:

1. **Đọc change contract:** ticket/spec/ADR/migration/provider release notes.
2. **Xác định invariant trước và sau:** viết ví dụ input → expected output/state.
3. **Tạo impact map:** liệt kê callers, DB readers/writers, event consumers và external dependencies.
4. **Chạy baseline:** test liên quan trước khi sửa, ghi failure hiện tại và report.
5. **Cập nhật fixtures/contracts:** chỉ thay format/schema có chủ đích; giữ fixtures cũ nếu cần compatibility.
6. **Cập nhật unit tests:** kiểm tra logic thuần, edge cases và business decision.
7. **Cập nhật integration tests:** xác minh boundary thật, migration, transaction và persisted state.
8. **Thêm compatibility/regression tests:** phiên bản cũ/mới, data cũ/mới, retry hoặc rollback.
9. **Chạy test scope tăng dần:** focused class → module suite → CI pipeline cần thiết.
10. **Review test diff:** kiểm tra assertion có bị xóa/nới lỏng và fixtures có đúng authority.
11. **Ghi residual risk:** dependency/consumer chưa thể kiểm chứng trong PR.

### Không nhất thiết chạy toàn bộ suite sau mọi chỉnh sửa nhỏ

Sau khi đổi fixture helper, chạy tất cả callers của helper và suite liên quan. Sau khi đổi migration/DB type, chạy migration + repository/transaction tests trên DB engine thật. Khi thay API contract public, chạy provider/consumer contract tests và smoke cần thiết. Chọn test theo impact map, nhưng trước merge phải đáp ứng CI policy của repository.

## 6. Thay đổi API request: rename field có thể là breaking change

Giả sử API v1 nhận:

```json
{
  "customerId": "CUS-100",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ]
}
```

API v2 muốn dùng tên rõ nghĩa hơn:

```json
{
  "customerReference": "CUS-100",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ]
}
```

Nếu đổi trực tiếp DTO mà không có compatibility layer, client v1 có thể gửi `customerId` và nhận 400, hoặc Jackson ignore unknown field khiến `customerReference` thành null rồi lỗi ở tầng khác. Cần quyết định:

- API version mới có bắt buộc không?
- Trong thời gian migration có chấp nhận cả hai tên không?
- Nếu cả hai field cùng có nhưng giá trị khác nhau thì reject hay ưu tiên một field?
- Khi nào ngừng hỗ trợ tên cũ?
- Response/event có dùng cùng tên hay một contract riêng?

### DTO tương thích có kiểm soát

Một cách tiếp cận tạm thời là dùng DTO nhận cả hai field, sau đó canonicalize thành một domain value. Ví dụ dưới đây minh họa **chính sách reject conflict**, không nên để alias tồn tại vô thời hạn:

```java
public record CreateOrderV1CompatibleRequest(
    String customerId,
    String customerReference,
    List<LineRequest> items
) {
    public String canonicalCustomerReference() {
        if (customerId != null
                && customerReference != null
                && !customerId.equals(customerReference)) {
            throw new IllegalArgumentException(
                "Conflicting customer identifiers");
        }
        String value = customerReference != null
            ? customerReference
            : customerId;
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "customerReference is required");
        }
        return value;
    }
}
```

Trong code thật, tránh đặt tên DTO “V1Compatible” nếu đây là API v2 lâu dài; dùng DTO/version adapter có naming phù hợp và thêm metric/log để biết còn client nào gửi alias cũ. Không log giá trị PII nếu không cần.

### Tests cần cập nhật

| Scenario | Expected |
|---|---|
| Chỉ `customerReference` | Accept |
| Chỉ `customerId` trong compatibility window | Accept và canonicalize |
| Cả hai cùng giá trị | Accept theo policy |
| Cả hai khác giá trị | 400/validation error |
| Cả hai absent/null/blank | Reject |
| Alias cũ sau khi sunset | Reject theo API version policy |

Không chỉ đổi một JSON fixture sang field mới; giữ fixture cũ cho compatibility test tới khi obligation kết thúc.

## 7. API response: status, field presence và semantics

Thay đổi response có thể làm caller cũ hỏng dù server compile và controller test pass.

| Thay đổi | Câu hỏi compatibility |
|---|---|
| 200 → 202 | Caller có hiểu async/polling operation không? |
| Field required → optional | Consumer cũ có dereference null không? |
| Number → string | Client deserializer có chấp nhận type mới không? |
| Rename/remove field | Có versioning/deprecation window không? |
| Error body đổi schema | SDK/client có parse error code không? |
| Pagination cursor đổi | Consumer có lặp/mất records không? |

### Response contract fixture

Giữ các response mẫu dưới dạng fixture versioned:

```json
{
  "apiVersion": "2",
  "orderId": "00000000-0000-0000-0000-000000000123",
  "customerReference": "CUS-100",
  "status": "PENDING_PAYMENT",
  "total": {
    "amount": "309999.50",
    "currency": "USD"
  }
}
```

Contract test nên xác minh field names/types, nullability, status semantics và các invariant được public. Nếu response total là string decimal, consumer phải parse decimal chứ không convert sang binary float. Fixture không nên được copy từ response của chính test run rồi dùng lại làm expected; expected phải là contract được review.

### Controller integration test

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiContractIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void v2RequestUsesCanonicalCustomerReference()
            throws Exception {
        String body = """
            {
              "customerReference": "CUS-100",
              "items": [
                {"sku":"SKU-A","quantity":2}
              ]
            }
            """;

        var result = mvc.perform(post("/api/v2/orders")
                .with(user("tenant-a"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        JsonNode response = mapper.readTree(
            result.getResponse().getContentAsString());
        assertThat(response.path("orderId").asText())
            .isNotBlank();
    }
}
```

Đây là skeleton: cần imports Spring Security Test/MockMvc/AssertJ, test auth phù hợp và endpoint thực. Test này xác minh một entry point trong Spring MVC; nếu cần chứng minh TCP/proxy/gateway, bổ sung HTTP test với `RANDOM_PORT` hoặc test ở tầng gateway. Không để request test tạo dữ liệu dùng chung mà không có cleanup.

## 8. API versioning: giữ compatibility có thời hạn

Một API change có thể được triển khai theo hai cách:

- **In-place compatible change:** thêm optional field, giữ field cũ, mở rộng enum theo policy đã thống nhất.
- **Breaking/versioned change:** đổi type, rename/remove field, thay semantics hoặc status theo version mới.

Không có quy tắc “thêm field luôn backward-compatible”. Một số consumers dùng strict JSON schema, constructor positional, generated SDK hoặc reject unknown fields. Hãy kiểm tra consumer thực tế.

### Consumer compatibility matrix

| Producer | Consumer | Câu hỏi cần kiểm thử |
|---|---|---|
| v1 | v1 | Baseline cũ còn hoạt động? |
| v2 | v1 | Consumer cũ có đọc payload mới? |
| v1 | v2 | Consumer mới có đọc payload cũ trong rollout? |
| v2 | v2 | Luồng hiện tại đúng? |
| v2 | v1 after sunset | Có ngăn compatibility obligation bị bỏ quên? |

### Fixtures theo version

Lưu fixture với tên version/contract rõ, ví dụ:

```text
src/test/resources/contracts/order-created/
  producer-v1/
    order-created-minimal.json
    order-created-with-nullable-fields.json
  producer-v2/
    order-created-minimal.json
    order-created-with-reference.json
```

Không ghi đè fixture v1 bằng payload v2 rồi xóa dấu vết lịch sử. Fixtures cũ là bằng chứng consumer mới còn đọc được dữ liệu đã được publish trước rollout; giữ chúng theo retention của contract, và bỏ khi version cũ đã sunset có kiểm chứng.

### Unknown fields và enum mới

Nếu consumer được thiết kế để bỏ qua unknown JSON fields, test payload v2 với consumer v1 và assert các business fields v1 vẫn đúng. Nếu enum mới có thể xuất hiện, phải chọn một trong các chính sách:

- Reject message và gửi dead-letter để điều tra.
- Map sang trạng thái unknown có semantics an toàn.
- Hỗ trợ giá trị mở rộng như string thay vì Java enum đóng.

Không tự map status không hiểu thành `PENDING` hoặc `PAID`; đó là default nguy hiểm nếu làm sai state machine.

## 9. Thay đổi database schema: migration phải chạy trên dữ liệu cũ

Một test migration chỉ khởi tạo database rỗng rồi chạy toàn bộ migrations có thể chứng minh “schema mới tạo được”. Nó **không** chứng minh một database đang chứa rows version cũ được migrate an toàn.

### Ví dụ đổi column `customer_id` thành `customer_reference`

Schema cũ:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id TEXT NOT NULL
);
```

Schema đích:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_reference TEXT NOT NULL
);
```

Không nên chỉ viết migration:

```sql
ALTER TABLE orders RENAME COLUMN customer_id
    TO customer_reference;
```

rồi kết luận an toàn nếu ứng dụng đang rollout rolling deployment và app v1 vẫn đọc/ghi `customer_id`. Rename ngay có thể làm app cũ lỗi khi vẫn chạy. Hãy xác định deployment strategy và compatibility window.

### Expand–migrate–contract

1. **Expand:** thêm cột mới nullable/compatible, index/constraint phù hợp; code tạm thời có thể đọc/ghi hai cột theo quy tắc rõ.
2. **Migrate:** backfill dữ liệu cũ, kiểm tra mismatch/null/duplicates, chuyển reader sang cột mới.
3. **Contract:** chỉ bỏ cột cũ sau khi writers/readers cũ đã được loại bỏ và có evidence.

### Migration mẫu có backfill

```sql
ALTER TABLE orders
    ADD COLUMN customer_reference TEXT;

UPDATE orders
   SET customer_reference = customer_id
 WHERE customer_reference IS NULL;

-- Sau khi backfill và validation đã hoàn tất ở phase phù hợp:
ALTER TABLE orders
    ALTER COLUMN customer_reference SET NOT NULL;
```

Đây là ví dụ cho database đã dừng/không có app cũ ghi đồng thời trong khoảng backfill. Với bảng lớn, production migration có thể cần batch backfill, dual-write, trigger hoặc job riêng để tránh lock dài. Test nên dùng đúng migration script production, không chép lại SQL tương tự trong test để tạo schema đích.

### Test migration trên dữ liệu legacy

Một quy trình Testcontainers:

1. Khởi động đúng PostgreSQL major/version mục tiêu.
2. Tạo schema/seed data theo migration version cũ (hoặc restore fixture snapshot đã version).
3. Chạy migration mới bằng Flyway/Liquibase đúng cách ứng dụng chạy.
4. Query rows cũ, xác minh backfill chính xác.
5. Kiểm tra null, duplicates, foreign keys, indexes và constraints.
6. Khởi động repository/application version mới và thực hiện read/write.
7. Nếu cần rolling deployment, chạy compatibility test app v1/schema expand và app v2/schema expand trong cùng phase.

**Không mock Flyway/Liquibase** trong test có mục tiêu chứng minh migration. Mock chỉ xác minh app gọi một interface, không chứng minh DDL có thể chạy trên PostgreSQL.

### Test data cần có trước migration

| Legacy row | Mục đích | Expected sau migration |
|---|---|---|
| `customer_id` bình thường | Backfill cơ bản | Cột mới bằng giá trị cũ |
| Unicode/reference có dấu | Encoding | Giữ canonical string |
| Giá trị trùng trong cùng tenant | Unique constraint mới | Có policy xử lý duplicate trước constraint |
| Null/blank nếu schema cũ cho phép | Data cleanup | Backfill/repair/reject có kế hoạch |
| Row có FK liên quan | Referential integrity | Relationships không đổi |
| Row rất dài/biên length | Column size | Không truncate âm thầm |

### Migration test phải kiểm tra cả fail path

Nếu unique index mới không tạo được vì duplicates legacy, migration nên fail rõ ràng hoặc có bước deduplicate được phê duyệt. Đừng catch exception trong migration rồi tiếp tục app startup với schema nửa vời. Test nên seed duplicate, chạy migration, assert lỗi/diagnostic mong đợi và kiểm tra transaction/DDL behavior theo database engine.

## 10. Cập nhật repository tests khi kiểu cột đổi

Giả sử `total_amount` chuyển từ `DOUBLE PRECISION` sang `NUMERIC(18,2)`. Các test cần xem lại:

- Entity/JDBC mapping từ `Double` sang `BigDecimal`.
- SQL projection/cast và aggregate (`SUM`) trả kiểu nào.
- Precision/scale ở insert, update và read-back.
- Sorting/filtering/range query trên cột mới.
- Migration của giá trị cũ (rounding policy, overflow).
- Event/provider adapter nhận canonical decimal.

### Integration test với PostgreSQL

```java
@SpringBootTest
@Testcontainers
class OrderAmountRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderRepository repository;

    @Test
    void amountRoundTripsUsingNumericPrecision() {
        UUID id = UUID.randomUUID();
        BigDecimal expected = new BigDecimal("1234567890123.45");

        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, customer_reference, total_amount)
            VALUES (?, ?, ?, ?)
            """, id, "tenant-it", "AMOUNT-" + id, expected);

        BigDecimal actual = jdbc.queryForObject("""
            SELECT total_amount FROM orders WHERE id = ?
            """, BigDecimal.class, id);

        assertThat(actual.compareTo(expected)).isZero();
    }
}
```

Skeleton trên giả định migration/schema và `OrderRepository` đã được cấu hình; imports, container properties và transaction fixture cần bổ sung theo project. Giá trị `1234567890123.45` phải nằm trong precision của column đã khai báo; nếu column là `NUMERIC(18,2)`, cần kiểm tra số chữ số tổng cộng phù hợp. Khi test scale là contract, assert thêm `actual.scale()`; khi chỉ giá trị số là invariant, dùng `compareTo` để không làm test phụ thuộc representation không cần thiết.

### Không chỉ thay Java type

Nếu test cũ dùng `Double` expected, thay thành `BigDecimal` nhưng vẫn tính expected bằng `new BigDecimal(doubleValue)` có thể mang sai số nhị phân vào test. Dùng decimal string hoặc integer minor units theo contract, ví dụ `new BigDecimal("123.45")`.

## 11. Unique constraint và concurrency thay đổi

Một thay đổi schema từ unique global `customer_reference` sang unique `(tenant_id, customer_reference)` thay đổi tính hợp lệ của dữ liệu:

- Hai tenants có thể dùng cùng reference.
- Một tenant không thể tạo reference trùng.
- Race giữa hai concurrent inserts vẫn phải được xử lý bởi DB constraint hoặc concurrency strategy, không chỉ pre-check trong service.

### Test hai tenant và duplicate cùng tenant

```java
@Test
void referenceIsUniqueWithinTenantOnly() {
    repository.save(order("tenant-a", "REF-100"));
    repository.save(order("tenant-b", "REF-100"));

    assertThat(repository.findByTenantAndReference(
        "tenant-a", "REF-100")).isPresent();
    assertThat(repository.findByTenantAndReference(
        "tenant-b", "REF-100")).isPresent();

    assertThatThrownBy(() ->
        repository.saveAndFlush(order("tenant-a", "REF-100")))
        .isInstanceOf(DataIntegrityViolationException.class);
}
```

Đây là skeleton JPA; `saveAndFlush`/exception wrapping tùy repository/provider. Nếu dùng JDBC, assert SQLState/constraint name ở adapter boundary. Cần query DB sau exception để bảo đảm transaction/test fixture được rollback hoặc reset.

### Race test phải thực sự đồng thời

Hai threads cùng check `existsByTenantAndReference()` trước khi insert rồi insert gần đồng thời. Một test tuần tự chỉ chứng minh unique constraint, không chứng minh race handling. Dùng barrier/latch để cả hai đi tới insert phase, hai transactions/connection riêng và một deadline hữu hạn; expected là một logical success và một conflict theo contract. Không assert thread nào “luôn thắng”.

## 12. Thay đổi hành vi nghiệp vụ: cập nhật invariant, không cập nhật câu trả lời cho vừa test

Giả sử trước đây hệ thống chỉ cho phép một đơn `OPEN` cho mỗi customer. Business rule mới cho phép nhiều đơn `OPEN`, nhưng một idempotency key chỉ được tạo một order.

Test cũ:

```java
@Test
void secondOpenOrderIsRejected() {
    service.create(orderRequest("CUS-1", "KEY-1"));

    assertThatThrownBy(() ->
        service.create(orderRequest("CUS-1", "KEY-2")))
        .isInstanceOf(ActiveOrderExistsException.class);
}
```

Nếu rule mới được chấp thuận, test trên phải được **thay** bằng:

```java
@Test
void differentIdempotencyKeysCanCreateTwoOpenOrders() {
    service.create(orderRequest("CUS-1", "KEY-1"));
    service.create(orderRequest("CUS-1", "KEY-2"));

    assertThat(repository.countOpenOrders("CUS-1"))
        .isEqualTo(2);
}
```

Và thêm test bảo vệ invariant còn lại:

```java
@Test
void sameIdempotencyKeyDoesNotCreateAnotherOrder() {
    var first = service.create(orderRequest("CUS-1", "KEY-1"));
    var second = service.create(orderRequest("CUS-1", "KEY-1"));

    assertThat(second.id()).isEqualTo(first.id());
    assertThat(repository.countByIdempotencyKey("KEY-1"))
        .isEqualTo(1);
}
```

Đây là code định hướng: implementation idempotency thực cần ràng buộc key theo tenant/operation/request fingerprint, lưu kết quả và xử lý concurrency. Không giả định key global nếu hợp đồng chỉ yêu cầu unique per tenant. Test cũ không đơn giản “sửa expected exception thành không exception”; phải bổ sung invariant thay thế để vẫn chống duplicate.

### Bảng chuyển đổi policy

| Điều kiện | Rule cũ | Rule mới | Test mới |
|---|---|---|---|
| Customer có một order OPEN | Reject | Allow | Two keys create two rows |
| Cùng idempotency key | Chưa rõ | Same logical request | Return same logical result |
| Cùng key, payload khác | Chưa rõ | Conflict | 409/no extra row |
| Different tenants, same key | Chưa rõ | Scope theo tenant | Tenant isolation |
| Concurrent same key | Có thể duplicate | One logical operation | DB unique/atomic claim |

Một change business rule cần update **domain tests, integration tests và database constraints** đồng bộ. Nếu code cho phép hai orders mở nhưng DB partial unique index vẫn chỉ cho một, service test pass còn PostgreSQL integration fail — đây là bằng chứng hữu ích về mismatch.

## 13. Cập nhật event schema và consumer tests

Một producer thay đổi event:

```json
{
  "eventId": "evt-100",
  "schemaVersion": 1,
  "orderId": "ord-100",
  "customerId": "CUS-100",
  "amount": "309999.50"
}
```

Phiên bản mới:

```json
{
  "eventId": "evt-100",
  "schemaVersion": 2,
  "orderId": "ord-100",
  "customerReference": "CUS-100",
  "total": {
    "amount": "309999.50",
    "currency": "USD"
  }
}
```

Đây không chỉ là rename field: `amount` giờ nằm trong object `total` và có currency. Consumer có thể phải thay mapping, validation, database projection và invoice calculation.

### Producer tests

- Xác minh event type, schema version, key/partition key và headers.
- Xác minh canonical amount/currency được lấy từ committed business state.
- Xác minh event chỉ được publish sau commit theo outbox flow.
- Giữ fixture v1 để chứng minh compatibility khi cần.

### Consumer tests

- Parse event v1 và v2 theo compatibility policy.
- Unknown schema version phải reject/DLQ/park theo policy, không tự default.
- Field thiếu/null có semantics rõ.
- Duplicate `eventId` không tạo business effect lặp.
- Replay event cũ không làm đổi business timestamp gốc.

### Contract fixture không nên dùng DTO production làm expected

Nếu producer và consumer cùng import một shared DTO rồi test serialize/deserialize round-trip, cả hai có thể cùng thay đổi và test vẫn xanh dù external contract đã bị breaking. Giữ **serialized JSON fixtures** đã review, versioned độc lập; chạy serializer/parser thực tế trên bytes/JSON đó. Shared schema artifact vẫn hữu ích, nhưng không thay bằng chứng về payload thực.

## 14. Cập nhật Testcontainers và Spring TestContext khi schema đổi

Khi migration mới được thêm, các integration tests thường cần một trong hai chiến lược:

1. **Fresh schema:** khởi động PostgreSQL Testcontainer và chạy toàn bộ migrations từ đầu để kiểm tra trạng thái cuối.
2. **Upgrade path:** tạo database tại migration version cũ, seed legacy data, sau đó migrate tới version mới.

Fresh schema không thay upgrade-path test khi migration có backfill, rename, unique constraint hoặc transform data.

### Test upgrade path bằng Flyway

Ví dụ skeleton với Flyway Java API:

```java
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;

class CustomerReferenceMigrationIT {
    @Test
    void backfillsExistingCustomerReferences() {
        try (PostgreSQLContainer<?> postgres =
                new PostgreSQLContainer<>("postgres:16-alpine")) {
            postgres.start();

            Flyway oldVersion = Flyway.configure()
                .dataSource(postgres.getJdbcUrl(),
                    postgres.getUsername(), postgres.getPassword())
                .locations("classpath:db/migration/legacy-fixture")
                .load();
            oldVersion.migrate();

            // Seed a row using the legacy schema/column.
            try (var connection = java.sql.DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(), postgres.getPassword());
                 var statement = connection.prepareStatement("""
                    INSERT INTO orders(id, customer_id)
                    VALUES (?, ?)
                    """)) {
                statement.setObject(1, UUID.randomUUID());
                statement.setString(2, "CUS-LEGACY-01");
                statement.executeUpdate();
            } catch (java.sql.SQLException ex) {
                throw new IllegalStateException(ex);
            }

            Flyway newVersion = Flyway.configure()
                .dataSource(postgres.getJdbcUrl(),
                    postgres.getUsername(), postgres.getPassword())
                .locations("classpath:db/migration/upgrade-fixture")
                .load();
            newVersion.migrate();

            // Query customer_reference and assert the legacy value survived.
        }
    }
}
```

**Đây là minh họa cách chia migration locations**, không phải cấu hình Flyway mặc định của mọi dự án. Không để hai Flyway instances dùng cùng schema history một cách tùy tiện; hãy cấu hình version/history và migration artifacts sao cho đúng production upgrade path. Một cách thực tế khác là tạo DB ở một Git tag/release cũ hoặc snapshot fixture có checksum/version rồi chạy migrations mới. Luôn dùng **đúng migration files** đã deploy.

### Cấu hình datasource trong Spring TestContext

Khi test dùng Spring Boot context, có thể inject container JDBC URL qua `@DynamicPropertySource` (hoặc `@ServiceConnection` nếu Spring Boot/Testcontainers version hỗ trợ). Đảm bảo:

- Container sống lâu hơn context đang giữ DataSource.
- Migrations chạy đúng profile/schema.
- Test không kết nối database local của developer khi container chưa start.
- Parallel classes không dùng cùng schema nếu cleanup có thể xóa lẫn.
- Container image tag/version được pin theo policy để tránh thay đổi behavior bất ngờ.

### Sau khi đổi schema, cập nhật SQL fixtures

Đừng chỉ thay tên column trong mọi SQL string bằng find/replace. Hãy rà:

- Insert fixtures và required columns mới.
- Query projection, join, sort, group-by và aggregate.
- FK/unique/index assumptions.
- Default values/trigger.
- Test cleanup queries và builders.
- Legacy fixture cần giữ để upgrade-path tests.

## 15. Fixture, builders và factories: cập nhật một lần nhưng không che semantics

Test suite lớn thường có nhiều cách tạo order: JSON fixture, builder Java, SQL seed, object mother và factory. Khi schema/domain thay đổi, một số helper có thể giữ default cũ và tạo ra object **compile được nhưng không hợp lệ**.

### Phân biệt ba loại test data helper

| Helper | Mục tiêu | Khi thay đổi |
|---|---|---|
| **Builder** | Tạo object tùy biến theo test | Default chỉ gồm field tối thiểu hợp lệ |
| **Mother/factory** | Tạo trạng thái nghiệp vụ quen thuộc | Tên factory nêu rõ trạng thái và semantics |
| **Fixture file** | Giữ serialized contract/version cụ thể | Versioned, không tự động đổi tất cả |

### Builder minh họa

```java
public final class OrderTestData {
    private String tenantId = "tenant-it";
    private String customerReference =
        "REF-" + UUID.randomUUID();
    private String currency = "USD";
    private BigDecimal total = new BigDecimal("10.00");
    private OrderStatus status = OrderStatus.PENDING_PAYMENT;

    public OrderTestData tenant(String value) {
        this.tenantId = value;
        return this;
    }

    public OrderTestData reference(String value) {
        this.customerReference = value;
        return this;
    }

    public OrderTestData total(String value) {
        this.total = new BigDecimal(value);
        return this;
    }

    public Order build() {
        return new Order(
            UUID.randomUUID(), tenantId, customerReference,
            currency, total, status);
    }
}
```

Ví dụ này giả định `Order` có constructor tương ứng; code thật cần điều chỉnh theo aggregate. Builder không nên tự bỏ qua validation hoặc gọi production business method để tính expected. Nếu builder default status đổi từ `DRAFT` sang `PENDING_PAYMENT`, hãy rà các tests đang phụ thuộc default và xem mỗi test có nên khai báo status tường minh không.

### Không để fixture factory làm mất ý nghĩa của test

Một test nói “order expired” nhưng factory mặc định dùng `Clock.systemUTC()` và tạo expiry theo now thật có thể flaky. Nên truyền thời điểm/Clock hoặc dùng mốc cố định cho test. Một factory `validOrder()` phải nêu rõ valid theo rule nào; không để tên generic che hidden defaults.

### Fixture contract không phải builder

JSON v1 fixture nên giữ field `customerId` để test consumer cũ. Không chạy script đổi mọi occurrence sang `customerReference`; builder cho domain model có thể dùng field canonical mới. Hai nguồn dữ liệu phục vụ mục đích khác nhau và có lifecycle khác nhau.

## 16. Assertion maintenance: thay đổi đúng chỗ, không nới lỏng

Khi test fail sau feature change, hãy đọc assertion và xác định nó đang bảo vệ:

- Exact contract (status, field, schema version).
- Business invariant (count, total, state transition).
- Persistence guarantee (constraint, transaction, ordering).
- Security guarantee (tenant/resource ownership).
- Implementation detail (call count, order, private helper).

### Ví dụ nới lỏng nguy hiểm

Test cũ:

```java
assertThat(response.statusCode()).isEqualTo(201);
assertThat(response.body().total()).isEqualByComparingTo("100.00");
```

Sửa thành:

```java
assertThat(response.statusCode()).isBetween(200, 299);
assertThat(response.body().total()).isNotNull();
```

để suite pass là mất hợp đồng. Nếu API thật sự thay status/amount semantics, viết assertion chính xác cho contract mới và test DB/event/provider consistency. Nếu chỉ implementation đổi, giữ nguyên expected behavior.

### Assertions nên kiểm tra ý nghĩa

- Với `BigDecimal`, dùng `compareTo` khi giá trị số là invariant; kiểm tra `scale` riêng nếu scale là contract.
- Với timestamp, so sánh `Instant` hoặc precision được lưu, không so sánh chuỗi có format khác nhau nếu format không phải contract.
- Với unordered result set, so sánh theo key/set nếu ordering không cam kết.
- Với ordered stream/pagination, giữ assertion ordering vì đó là contract.
- Với error, assert stable error code/category thay vì toàn bộ stack trace/message kỹ thuật nếu message không public.
- Với security, assert status **và** state không thay đổi ở DB/outbox.

### Test snapshots

Snapshot có ích cho payload lớn nhưng cần review diff có ý nghĩa. Không tự động update snapshot hàng loạt để “accept current output”. Trước khi accept:

1. Đối chiếu spec/ADR.
2. Xem field nào đổi và vì sao.
3. Giữ backward fixture nếu compatibility cần.
4. Assert các invariant Critical riêng, vì snapshot lớn dễ che thay đổi không liên quan.

## 17. Cập nhật mock/stub khi contract thay đổi

Mocks có thể trở nên lỗi thời vì method signature compile được sau adapter refactor nhưng stub trả response cũ.

### Phân loại

| Test double | Nên cập nhật khi | Điều nó không chứng minh |
|---|---|---|
| Mockito mock | Service port/API thay đổi | Network/serialization/provider |
| HTTP stub (WireMock/MockWebServer) | External JSON/status/headers đổi | Provider live behavior |
| Fake repository | Domain port thay đổi | SQL/constraint/transaction |
| In-memory broker | Event model đổi | Kafka partition/ack/rebalance |
| PostgreSQL Testcontainer | DB schema/migration đổi | Production DB data/traffic nếu không đại diện |

### Đừng mock một dependency trong test mà mục tiêu là kiểm chứng dependency đó

Nếu test có tên `OrderRepositoryPostgresIT`, nhưng `@MockBean OrderRepository` thay repository thật, test không còn chứng minh persistence. Nếu mục tiêu là service orchestration, mock có thể đúng; đổi tên test và không tính nó là database integration evidence.

### HTTP stub nên kiểm tra raw request

Khi provider đổi `amount` từ string sang integer minor units, test stub cần assert method/path/headers/body đúng bytes/JSON. Stub luôn trả 200 mà không inspect request sẽ không phát hiện adapter vẫn gửi format cũ.

## 18. Chẩn đoán test đỏ sau một thay đổi

Một test fail không tự nói rằng production code sai. Phân loại nguyên nhân trước khi chỉnh:

| Nhóm | Dấu hiệu | Cách xác minh |
|---|---|---|
| Product regression | Invariant/contract không còn đúng | Reproduce bằng input tối thiểu, đọc DB/HTTP/event state |
| Test expectation stale | Requirement đã đổi có chủ đích | Đối chiếu ticket/spec/ADR và owner approval |
| Fixture stale | Required field/default/schema mới chưa có | Validate fixture với contract mới, rà helper |
| Migration/schema mismatch | Column/index/constraint khác code | Chạy migrations thật trên DB engine mục tiêu |
| Environment failure | Docker/network/port/credentials | Kiểm tra health/readiness, không sửa assertion |
| Order/concurrency flake | Chỉ fail khi parallel/retry | Re-run isolated, inspect shared resources/race |
| Async timing | Poll/sleep không bounded hoặc không chờ terminal | Dùng event ID, Awaitility và deadline |
| Test double stale | Mock response không còn đúng provider contract | So với captured raw request/fixture version |
| Test harness regression | Test filter/discovery/context cache đổi | Kiểm tra executed count và lifecycle |

### Một trình tự chẩn đoán ngắn

1. Đọc **failure đầu tiên** và stack trace đầy đủ; các failures sau có thể chỉ là hậu quả.
2. Xác định assertion nào fail và giá trị actual/expected.
3. Kiểm tra requirement mới có thực sự thay đổi expected không.
4. Re-run một test class riêng với cùng DB/migration/fixture.
5. Thu persisted state, event/request payload và transaction outcome ở phía bên kia boundary.
6. Nếu chỉ fail khi parallel, điều tra ownership, shared context, test IDs, clock và external resources.
7. Chỉ sửa test sau khi biết test cũ đang bảo vệ invariant nào.

### Không sửa test trước khi đọc report

Đừng làm các việc sau khi chỉ thấy một CI run đỏ:

- Tăng timeout ngay mà chưa biết test đang chờ gì.
- Thêm retry quanh assertion để che race.
- Xóa `@Transactional`/thêm `@DirtiesContext` theo phỏng đoán.
- Bỏ assertion DB vì endpoint trả status đúng.
- Cập nhật tất cả snapshots/fixtures không review diff.
- Tắt test parallel hoặc Docker reuse trên toàn suite khi chưa xác định phạm vi ảnh hưởng.

## 19. Flaky test sau refactor: tìm nguồn nondeterminism

Một test bắt đầu flaky sau khi thay fixture/service có thể đến từ:

- Default timestamp dùng system clock.
- Random ID/reference đụng nhau hoặc không ghi vào cleanup manifest.
- Test classes dùng chung tenant/schema/topic.
- Consumer async chạy trễ sau teardown.
- Parallel tests chia sẻ mutable singleton/Clock/executor.
- Test dựa vào thứ tự execution không được bảo đảm.
- Container/DB startup readiness chỉ kiểm tra port.
- Test rollback không bao trùm HTTP server thread.

### Thu thập evidence

| Evidence | Câu hỏi |
|---|---|
| Test run ID/attempt | Có đang trộn artifact của lần chạy trước? |
| Test method timestamps | Fail ở cùng phase hay ngẫu nhiên? |
| Thread dump | Thread nào BLOCKED/WAITING? |
| DB rows/locks | Có data collision hoặc transaction chưa đóng? |
| Kafka group/offset | Consumer lag/rebalance/redelivery? |
| Container state/log | Restart/OOM/readiness failure? |
| Fixture IDs | Hai tests có cùng key không? |
| Test parallel config | Có race do shared state? |

### Re-run có chủ đích

Một test fail 1/20 lần nên được điều tra, không được gắn nhãn “flaky, ignore”. Tạo reproducible stress loop trên **test cô lập**, ghi seed/random input và concurrency schedule nếu có. Không tăng số lần retry trong CI rồi coi tần suất thấp là đã sửa.

## 20. Thay đổi domain state machine: cập nhật transition matrix

Khi business behavior thay đổi, cập nhật transition matrix trước test:

| State hiện tại | Command | Rule cũ | Rule mới | Test |
|---|---|---|---|---|
| DRAFT | submit | → PENDING | → REVIEW_REQUIRED | Unit + repository state |
| PENDING | approve | → APPROVED | → APPROVED nếu đủ limit | Positive + boundary |
| PENDING | reject | → REJECTED | Không đổi | Regression |
| APPROVED | cancel | Reject | Cho phép trước capture | State + outbox |
| CAPTURED | cancel | Không đổi | Refund workflow | Provider/compensation |

### Test transition tại hai mức

- Unit tests kiểm tra rule/state transition và error conditions.
- Integration tests kiểm tra persistence/version/optimistic locking, DB constraints, transaction và event side effects.

Không cần mọi cặp state/command đều chạy Testcontainers nếu domain transition thuần. Nhưng khi state transition tạo event hoặc thay đổi nhiều tables, ít nhất một integration test phải chứng minh **state đã commit và side effect cùng nhất quán**.

### Optimistic locking/version change

Nếu schema thêm `version` cho optimistic locking, test hai transactions đọc cùng version, một transaction commit, transaction còn lại update phải nhận conflict. Assert DB state không bị ghi đè và conflict được map thành response/domain error theo contract. Một unit test mock repository ném exception chỉ kiểm tra mapping; PostgreSQL integration test mới chứng minh version column/SQL thực hoạt động.

## 21. Data migration: fixture phải mô phỏng trạng thái thực

Migration có thể chạy trên hàng triệu rows với dữ liệu không hoàn hảo. Một fixture chỉ chứa một row đẹp không đủ kiểm tra backfill/constraint.

### Các chiều dữ liệu nên seed

- Legacy rows hợp lệ theo schema cũ.
- Duplicate keys mà schema mới sẽ cấm.
- Null/empty values nếu schema cũ cho phép.
- Unicode/whitespace/legacy encoding.
- Timestamp biên và timezone offsets.
- Giá trị numeric gần precision/scale giới hạn.
- Rows liên kết qua FK, soft-deleted records và archived data.
- Rows mới được ghi trong thời gian backfill nếu rollout có dual-write.

### Test migration không được sửa fixture cũ bằng tay

Giữ một fixture/snapshot đại diện **đúng schema version nguồn**. Chạy migration trên bản sao database/container, rồi so sánh kết quả với expected transformation được review. Nếu sửa fixture legacy để phù hợp schema mới, bạn đã xóa mất bằng chứng migration cần bảo vệ.

### Idempotency của data repair

Nếu backfill job có thể chạy lại, test hai lần:

1. Chạy backfill lần đầu, kiểm tra row count và values.
2. Chạy lại, xác minh không tạo duplicate, không overwrite giá trị đã được user chỉnh sửa và không phát event lặp.

Idempotency của migration/job là contract quan trọng khi deployment/retry có thể bị gián đoạn.

## 22. Consumer-driven contracts và compatibility gates

Khi một API/event có nhiều consumers, producer team không thể chỉ chạy test nội bộ và kết luận an toàn. Cần một cách kiểm chứng hợp đồng ở phía consumers.

### Các lựa chọn

| Cơ chế | Phù hợp | Giới hạn |
|---|---|---|
| Versioned JSON fixtures | Hợp đồng nhỏ, payload ổn định | Cần owner cập nhật/review |
| OpenAPI schema validation | HTTP request/response structure | Không chứng minh business semantics đầy đủ |
| Consumer-driven contract tool | Producer/consumer độc lập | Cần publish/version contract |
| Avro/Protobuf/Schema Registry compatibility | Event schema có registry | Compatibility setting không thay behavior tests |
| Provider sandbox | External API semantics | Có thể chậm/không ổn định, không phải mọi failure đều deterministic |

### Compatibility gate trước rollout

- Producer mới phải thỏa contracts của consumers còn active.
- Consumer mới phải đọc payload cũ trong retention/replay window.
- Nếu breaking change, version/rollout order/deprecation deadline rõ.
- Schema registry compatibility mode được chọn theo hướng rollout thực tế (backward, forward, full).
- Các consumers có owner/telemetry để biết còn dùng version cũ hay không.

**Đừng coi schema compatibility là business compatibility.** Hai payload cùng schema có thể thay ý nghĩa amount, timezone hoặc status; cần semantic assertions.

## 23. Cập nhật test khi thay external provider/API

Provider thay version có thể thay:

- endpoint path/API version/auth scopes.
- request field names, enum values, decimal units.
- error status/code/retryability.
- idempotency retention window.
- timeout/rate limit semantics.
- response field optionality hoặc asynchronous operation model.

### Checklist adapter

1. Lưu provider contract/version và sample payload đã scrub secrets.
2. Cập nhật HTTP stub fixtures cho success và error responses.
3. Assert outbound method/path/headers/body, đặc biệt idempotency key và amount/currency.
4. Kiểm tra deserialization khi field optional/unknown enum.
5. Kiểm tra retry policy không retry mutation unsafe.
6. Kiểm tra timeout sau khi provider có thể đã commit side effect.
7. Chạy provider sandbox/contract smoke nếu cần xác minh live compatibility.
8. Cập nhật monitoring/error mapping và runbook.

### Không cập nhật stub theo response mới một cách mù quáng

Nếu provider đổi status `PENDING` thành `PROCESSING`, trước tiên xác minh hai trạng thái có semantics tương đương không. Nếu khác, domain state machine, polling, webhook và invoice flow phải được cập nhật; chỉ đổi string trong fixture sẽ làm test xanh mà logic vẫn sai.

## 24. Test naming và test ownership sau khi contract đổi

Tên test cần mô tả **hành vi được bảo vệ**, không gắn cứng với implementation:

| Tên mơ hồ | Tên thể hiện contract |
|---|---|
| `testCreateOrder` | `createsOrderUsingCanonicalCustomerReference` |
| `testMigration` | `backfillsLegacyCustomerIdBeforeNewColumnBecomesRequired` |
| `testPayment` | `sendsProviderAmountInConfiguredMinorUnits` |
| `testEvent` | `consumerV2ReadsLegacyOrderCreatedPayload` |
| `testUpdate` | `sameIdempotencyKeyReturnsExistingLogicalOrder` |

Tên test dài vừa phải nhưng nói được **given/action/expected behavior**. Không đặt tên theo ticket tạm thời nếu test còn sống lâu hơn ticket.

### Gắn owner cho test boundary

Một test quan trọng nên biết team nào chịu trách nhiệm cập nhật khi contract thay đổi:

- API owner: request/response fixtures, OpenAPI, status/error semantics.
- Database owner: migration, constraint, query/persistence tests.
- Domain owner: business invariant/state machine.
- Event owner: schema/version/consumer compatibility.
- Platform/CI owner: Testcontainers, lifecycle, test execution.

Một boundary có thể có nhiều owners; chỉ định người chịu trách nhiệm chính cho test/contract để không có khoảng trống khi team đổi.

## 25. Cập nhật test trong CI theo impact, không theo cảm tính

Khi PR đổi API/schema/business rule, CI có thể chạy các test tiers:

| Tầng | Khi chạy | Test phù hợp |
|---|---|---|
| Unit/fast | Mọi PR | Domain rule, mappers, validation |
| Serialization/contract | Khi API/event schema đổi | JSON fixtures, OpenAPI/schema checks |
| PostgreSQL integration | Khi migration/repository/transaction đổi | Testcontainers, migration upgrade, constraints |
| Broker/provider integration | Khi message/client contract đổi | Kafka Testcontainers, HTTP stubs/sandbox |
| Full module suite | Trước merge theo policy | Regression toàn module |
| Release/nightly | Compatibility/upgrade paths dài | Old/new app, data snapshots, external provider |

### Impact-based test selection không được bỏ smoke Critical

Có thể dùng change detection để chạy suite liên quan nhanh hơn, nhưng dependency graph không phải lúc nào cũng đầy đủ: một DTO shared có thể ảnh hưởng consumers ngoài module. Duy trì một số Critical boundary tests ở PR/main để bắt thay đổi gián tiếp.

### Test result cần phản ánh test thực sự chạy

Sau khi cập nhật fixtures/test filters:

- Kiểm tra executed count không về 0.
- Kiểm tra không vô tình đánh dấu test `@Disabled`.
- Kiểm tra migration test có thật sự chạy trên PostgreSQL container.
- Kiểm tra test class không bị exclude khỏi source set/tag filter.
- Kiểm tra report của đúng run/attempt, không dùng artifact cũ.
- Kiểm tra failure không bị retry/ignore thành green.

### Khi thay đổi test runner/dependency version

JUnit, Spring Boot, Hibernate, PostgreSQL image hoặc Testcontainers version có thể thay lifecycle/driver/dialect behavior. Khi nâng version, không cập nhật mọi expected values ngay; chạy baseline, đọc release notes, xác định behavioral change và thêm một test nhỏ tái hiện semantics cần giữ.

## 26. Refactor test suite: làm giảm chi phí bảo trì

Nếu cùng một thay đổi API buộc sửa 70 file vì test tự tạo JSON inline, có thể cần một fixture strategy tốt hơn. Nhưng đừng gom tất cả vào một mega-builder khiến mỗi test khó đọc.

### Những cải tiến có thể cân nhắc

- Shared request factory cho các field ổn định; test vẫn override field đang kiểm tra.
- Fixture files có version khi là public contract.
- Test data builder cho domain objects, không thay thế serialized fixtures.
- SQL fixture/migration helper dùng schema thật.
- Một `@TestConfiguration` cho deterministic Clock/ID generator khi nhiều tests cần.
- Resource extension để tạo/cleanup owned resources theo test/run ID.
- Contract tests dùng assertion helper tập trung cho status/schema, nhưng giữ expected values rõ ở test.

### Tránh abstraction quá mức

Một helper tên `prepareEverythingAndRun()` có thể ẩn request, DB setup, auth, clock, broker và assertion. Khi fail, reviewer không biết test đang bảo vệ boundary nào. Ưu tiên helper nhỏ, tên mô tả hành động và test vẫn đọc được stimulus/oracle.

### Shared helper phải có test riêng khi logic đáng kể

Nếu builder tự canonicalize, migration helper tính version, hoặc fixture loader chọn payload theo compatibility mode, chính helper đó có thể chứa bug. Unit-test helper/contract selection và giữ integration test tối thiểu chứng minh đường đi thật.

## 27. Quy tắc review test diff khi API/schema/behavior thay đổi

Reviewer nên đọc thay đổi theo thứ tự:

1. **Spec/ADR:** contract/invariant mới là gì?
2. **Production diff:** API, domain, persistence, migration, event/provider đổi ở đâu?
3. **Test diff:** test cũ nào giữ/sửa/thay/bỏ, có lý do không?
4. **Fixture diff:** payload cũ có bị ghi đè? dữ liệu legacy có còn không?
5. **Assertion diff:** có nới lỏng status/range/count hoặc bỏ DB oracle không?
6. **Test level:** dependency cần thật có bị mock đi không?
7. **Compatibility:** consumer cũ/producer mới, data cũ/schema mới đã được xem xét?
8. **CI evidence:** test nào executed, DB engine/version nào, residual gaps nào?

### Red flags trong PR

- Chỉ cập nhật JSON request mẫu nhưng không cập nhật API contract.
- Xóa fixture v1 ngay khi thêm v2.
- Thay `assertEquals(expected, actual)` bằng `isNotNull()` để hết fail.
- Dùng H2 thay PostgreSQL cho migration/JSONB/constraint mà không có lý do.
- Mock repository trong test có tên `RepositoryIT`.
- Bỏ rollback/unique tests khi đổi schema.
- Chỉ test database trống sau migration.
- Cập nhật stub response nhưng không assert outbound request.
- Thêm retry để che flaky test thay vì tìm shared state/race.
- Xóa tests cũ mà không có bằng chứng tương đương.

## 28. Quy trình release và deprecation

Khi API/event/schema cũ cần được loại bỏ, test fixtures và tests cũ không nên biến mất ngay khi code mới merge.

### Một vòng đời có thể kiểm chứng

1. **Announce:** công bố field/version cũ deprecated, xác định consumers/owners.
2. **Observe:** thêm metrics/log an toàn để biết traffic/payload cũ còn tồn tại.
3. **Dual support:** producer/consumer hỗ trợ cả hai trong compatibility window.
4. **Migrate:** consumers chuyển sang version mới, data backfill hoàn tất.
5. **Gate:** kiểm tra không còn active consumer/writer cũ trong thời gian đủ dài.
6. **Contract:** bỏ alias/column/schema cũ bằng migration/release riêng.
7. **Retire fixtures:** giữ archived compatibility evidence theo retention; bỏ active tests khi obligation kết thúc có xác nhận.

### Deprecation tests

Nếu alias cũ phải bị loại bỏ vào ngày/version xác định, test cần có:

- Test alias cũ còn accept trong version compatibility window.
- Test alias cũ reject sau sunset/version bump.
- Test field mới vẫn hoạt động.
- Test response/error code có thông điệp ổn định theo contract.
- Migration/consumer tests chứng minh dữ liệu và payload cũ đã được xử lý.

Đừng dùng system date hiện tại trong test deprecation. Inject Clock/config version hoặc test API version cụ thể để test deterministic.

## 29. Bài thực hành có đáp án định hướng

**Bối cảnh:** Một nền tảng order/payment đang nâng API từ v1 lên v2, đổi column `customer_id` thành `customer_reference`, thay đổi rule cho phép nhiều đơn mở nhưng giữ idempotency, và nâng event từ schema v1 lên v2. PostgreSQL là database chính, outbox phát Kafka, payment provider dùng HTTP.

### Bài 1 — Lập impact map cho API rename

API v1 nhận `customerId`, API v2 nhận `customerReference`. Hãy liệt kê các thành phần và tests phải xem lại.

**Đáp án định hướng:** Controller/DTO/Jackson, validation, service canonicalization, repository/DB column, request fixtures, response schema, outbox event, consumer fixtures và SDK/contracts. Ghi rõ có compatibility alias không, conflict policy khi hai field cùng có và sunset condition.

### Bài 2 — Phân biệt implementation refactor và contract change

Developer đổi `OrderMapper` thành `OrderAssembler`, giữ nguyên JSON/DB behavior. Có cần update API integration test không?

**Đáp án định hướng:** Không nếu observable contract và business invariants không đổi. Có thể cần cập nhật unit tests phụ thuộc trực tiếp class cũ, nhưng không nên thay API expected chỉ vì implementation rename. Test API vẫn phải chứng minh response/persisted state.

### Bài 3 — Cập nhật request fixture mà giữ backward compatibility

Tạo fixtures:

- API v1 chỉ có `customerId`.
- API v2 chỉ có `customerReference`.
- Payload compatibility có cả hai field cùng giá trị.
- Payload conflict có hai giá trị khác nhau.

**Đáp án định hướng:** Giữ fixture v1 versioned; test v2 riêng; compatibility adapter canonicalize; conflict phải reject theo policy. Không overwrite fixture v1 bằng v2.

### Bài 4 — Thay đổi response type

Field `total` đổi từ JSON number sang decimal string. Hãy cập nhật provider/consumer contract tests và nêu consumer nào cần xem lại.

**Đáp án định hướng:** Kiểm tra generated SDK, mobile/web clients, downstream parsers và event consumers nếu share schema. Test string preserves exact decimal; không convert qua double. Nếu breaking, version API hoặc có migration window.

### Bài 5 — Migration trên dữ liệu legacy

Schema cũ có `customer_id`; schema mới thêm `customer_reference` và unique `(tenant_id, customer_reference)`. Seed normal rows, duplicates, nulls và Unicode. Viết upgrade-path test.

**Đáp án định hướng:** Chạy migrations thật từ version cũ trên PostgreSQL Testcontainers; xác minh backfill, duplicate handling, null policy, constraint creation và read/write app mới. Fresh database test không thay thế upgrade test.

### Bài 6 — Cập nhật precision từ Double sang BigDecimal

Một test cũ dùng `new BigDecimal(12.34d)`. Vì sao sai? Viết expected đúng và test round-trip PostgreSQL.

**Đáp án định hướng:** Constructor nhận double phản ánh binary floating-point approximation. Dùng `new BigDecimal("12.34")`, lưu `NUMERIC(p,s)`, query bằng BigDecimal và assert compareTo/scale theo contract.

### Bài 7 — Business rule thay đổi

Trước đây chỉ một order OPEN/customer; giờ cho nhiều order OPEN nhưng cùng idempotency key phải là một logical operation. Nêu test cũ nào replace, test mới nào add.

**Đáp án định hướng:** Replace test “second open order rejected” bằng test hai keys khác nhau tạo hai rows. Add same-key retry returns same result, same key/different payload conflict, tenant scoping và concurrent duplicate key test.

### Bài 8 — Event v2 và consumer v1

Producer đổi `amount` string thành `total.amount` + `currency`. Consumer v1 còn được chạy trong rollout. Thiết kế compatibility tests.

**Đáp án định hướng:** Giữ serialized fixtures v1/v2 độc lập; consumer mới đọc v1 và v2; producer mới được kiểm tra với consumer cũ hoặc contract validator; rollout có version/dual support. Schema parse pass chưa chứng minh semantics amount/currency.

### Bài 9 — Migration unique constraint thất bại

Legacy data có duplicate reference trong cùng tenant. Unique index mới không thể tạo. Hãy đề xuất failure policy và test.

**Đáp án định hướng:** Migration phải fail rõ hoặc có approved deduplication policy deterministic/auditable. Test seed duplicates, chạy migration thật, assert failure/diagnostic hoặc canonical survivor + audit, không nuốt exception.

### Bài 10 — Mock/stub stale

Payment provider đổi outbound amount từ decimal string sang integer minor units, nhưng HTTP stub luôn trả 200. Test nào đang thiếu?

**Đáp án định hướng:** Assert raw outbound method/path/headers/body, currency-specific scale, exact integer conversion và error/retry semantics. Stub luôn 200 không inspect request nên không bắt contract drift.

### Bài 11 — Test fail sau refactor

Một PostgreSQL IT fail `column customer_id does not exist`. Làm sao phân biệt test stale, migration không chạy hay code chưa cập nhật?

**Đáp án định hướng:** Xem migration version/history, schema thực qua metadata, app SQL/entity mapping, test profile/container. Kiểm tra contract approved. Không thay assertion hoặc bỏ test; xác định app/schema mismatch.

### Bài 12 — Flaky duplicate test

Một test duplicate idempotency pass khi chạy riêng nhưng fail khi parallel.

**Đáp án định hướng:** Kiểm tra key/tenant hard-coded, shared schema/cleanup, transaction isolation, race và unique constraint. Tạo IDs riêng, barrier để đồng bộ concurrency, hai DB connections thật và assert one logical result.

### Bài 13 — API deprecation

Field cũ vẫn được 20% clients gửi. Khi nào xóa compatibility alias và fixture v1?

**Đáp án định hướng:** Không dựa vào thời gian merge code. Cần owner/consumer inventory, telemetry trong window đủ dài, version/deprecation communication, confirmation không còn active callers và rollout plan. Giữ fixture archived theo policy khi cần audit.

### Bài 14 — Test tier selection

Một PR chỉ đổi label UI; PR khác đổi `NUMERIC` precision và outbox schema. Chọn suites cho mỗi PR.

**Đáp án định hướng:** UI label chủ yếu unit/snapshot/UI test ở boundary hiển thị. DB precision/outbox schema cần migration upgrade + PostgreSQL IT + producer/consumer compatibility tests; giữ Critical smoke ở PR.

### Bài 15 — Viết báo cáo test maintenance

Hoàn thiện mẫu:

```text
Change: API-014 / DB-022 / EVT-009
Contract before:
  customerId, customer_id, event schema v1
Contract after:
  customerReference, customer_reference, event schema v2
Preserved invariants:
  tenant ownership, exact amount, idempotency
Changed behavior:
  multiple open orders per customer
Tests kept:
  cross-tenant authorization, money precision
Tests updated:
  request/response fixtures, repository mapping
Tests replaced:
  single-open-order rejection
Tests added:
  same-key idempotency, migration backfill,
  v1/v2 consumer compatibility
Evidence:
  JUnit + Spring TestContext + PostgreSQL Testcontainers
Residual:
  old external consumers not yet verified
Owner:
  Orders API / DB / Events teams
```

**Tiêu chí đạt:** Reviewer biết invariant nào vẫn đúng, hành vi nào đã đổi, test nào được giữ/thay/thêm và consumers nào còn rủi ro.

## 30. Checklist nghiệm thu khi API, schema hoặc behavior thay đổi

### Phạm vi và contract

- [ ] Change được phân loại rõ: API, schema, domain behavior, event/provider hay test infrastructure.
- [ ] Acceptance criteria/ADR xác định contract trước và sau.
- [ ] Business invariants còn giữ và invariants bị thay thế được ghi riêng.
- [ ] Có impact map từ API tới service, DB, outbox, broker và external consumers.
- [ ] Nguồn sự thật của tenant, ID, amount, currency và timestamp được xác định.
- [ ] Consumers nội bộ/ngoài hệ thống và phiên bản đang chạy đã được xem xét.
- [ ] Compatibility/deprecation window có owner và điều kiện kết thúc.

### Test và fixtures

- [ ] Mỗi test liên quan có quyết định keep/update/replace/remove và lý do.
- [ ] Không xóa regression tests cũ mà không có bằng chứng thay thế.
- [ ] Request/response fixtures phản ánh contract mới.
- [ ] Fixtures version cũ vẫn tồn tại nếu compatibility/replay còn yêu cầu.
- [ ] Missing/null/empty/default/unknown enum được test theo semantics.
- [ ] Decimal/precision/timezone/Unicode được test ở các conversion boundaries.
- [ ] Expected values độc lập với production calculation.
- [ ] Builders/factories có default hợp lệ và không che hidden assumptions.
- [ ] Snapshot diffs được review; không auto-accept hàng loạt.
- [ ] Mock/stub được cập nhật nhưng không thay dependency thật ở boundary cần chứng minh.
- [ ] Outbound HTTP request được assert, không chỉ status response của stub.
- [ ] Event fixtures/consumer contracts có version rõ.

### Database và transaction

- [ ] Migrations thật chạy được trên database engine/version mục tiêu.
- [ ] Có fresh-schema test và upgrade-path test khi migration yêu cầu.
- [ ] Legacy data fixtures chứa null, duplicates, Unicode và boundary values phù hợp.
- [ ] Backfill/repair có expected transformation và idempotency test.
- [ ] Constraints/indexes/FK/defaults/query projections được rà soát.
- [ ] Numeric type/precision/scale và JDBC/JPA mapping khớp domain.
- [ ] Unique/concurrency changes có test race nếu invariant cần.
- [ ] Transaction/rollback/outbox được test ở DB thật.
- [ ] Test data isolation/cleanup theo tenant/run ID.
- [ ] Không dùng mock Flyway/Liquibase cho migration behavior tests.

### Business behavior và security

- [ ] State transition matrix được cập nhật.
- [ ] Positive, negative và boundary scenarios phản ánh rule mới.
- [ ] Idempotency same key/same payload và same key/different payload được xác định.
- [ ] Tenant ownership/authorization vẫn được kiểm tra qua DB state.
- [ ] Event/provider side effects khớp business state sau commit.
- [ ] External retry/timeout semantics không tạo duplicate side effect.
- [ ] Optimistic locking/concurrency behavior được kiểm tra khi schema/rule đổi.

### CI và review

- [ ] Test scope được chọn theo impact map và risk, không chỉ theo tên file.
- [ ] Critical boundary tests vẫn chạy ở tầng CI thích hợp.
- [ ] Test report xác nhận tests thực sự executed, không skipped/0 tests.
- [ ] Không có assertion bị nới lỏng chỉ để suite xanh.
- [ ] Failure được phân loại product regression, stale test/fixture, migration, infra hay flake.
- [ ] Parallel/repeated run được kiểm tra nếu thay đổi shared state/fixture.
- [ ] Residual compatibility risks có owner và kế hoạch kiểm chứng.
- [ ] PR description nêu test nào được giữ/sửa/thay/thêm/bỏ.
- [ ] Test naming mô tả observable behavior, không chỉ implementation detail.
- [ ] Release/deprecation evidence có trước khi bỏ fixture/test version cũ.

## 31. Tổng kết

**Cập nhật test khi API, schema hoặc hành vi nghiệp vụ thay đổi** là quá trình bảo toàn bằng chứng cho các hợp đồng và invariant của hệ thống trong suốt vòng đời sản phẩm. Một test đỏ có thể là regression thật, nhưng cũng có thể là fixture lỗi thời, migration chưa chạy hoặc test harness thay đổi. Một test xanh sau khi nới lỏng assertion có thể không còn bảo vệ điều gì quan trọng.

Hãy bắt đầu từ change contract, xác định invariant trước/sau và lập impact map qua API, service, database, messaging và provider. Phân loại mỗi test cũ thành keep, update, replace hoặc remove có lý do. Với API, giữ fixtures theo version và kiểm tra missing/null/type/status semantics. Với database, chạy migrations thật trên dữ liệu legacy bằng PostgreSQL Testcontainers, kiểm tra backfill, constraints, precision và rollback. Với business rule, cập nhật transition matrix và bổ sung tests cho invariant thay thế. Với events/providers, kiểm tra compatibility giữa versions và outbound request/consumer behavior.

JUnit và Spring TestContext giúp chạy các boundary tests trong ứng dụng thật; Testcontainers chứng minh SQL/migration/transaction trên database engine thật; fixtures versioned giữ lại bằng chứng tương thích; CI xác nhận đúng tests đã chạy. Không cần biến mọi thay đổi thành end-to-end test lớn. Chọn mức nhỏ nhất có thể chứng minh rủi ro, nhưng không mock dependency mà test đang có nhiệm vụ kiểm tra.

**Câu hỏi tự đánh giá:** Nếu một API field bị rename, test cũ nào còn bảo vệ compatibility? Nếu DB column đổi type, migration có chạy trên dữ liệu cũ không? Nếu business rule cho phép thêm một trạng thái, DB constraint và consumer event có đồng bộ không? Nếu test pass chỉ vì assertion bị nới lỏng, invariant nào còn được chứng minh? Một thay đổi test tốt phải trả lời bằng **contract trước/sau, impact map, fixtures có version, oracle ở phía bên kia boundary và residual risk được ghi rõ**.
