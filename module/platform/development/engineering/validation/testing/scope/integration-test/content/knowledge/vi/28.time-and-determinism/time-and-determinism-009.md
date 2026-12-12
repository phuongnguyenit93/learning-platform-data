# Kiểm chứng test lặp lại được mà vẫn phát hiện lỗi tương tác thực

## 1. Vấn đề: test chạy ổn định nhưng đã kiểm tra đúng hệ thống chưa?

Trong chương **Thời gian và tính xác định** thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu của kiểm thử tích hợp là xác minh tương tác **thật** giữa API, service, database, messaging và phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu phải giúp bộ test đáng tin trong CI, nhưng “đáng tin” không chỉ đồng nghĩa với “luôn xanh”.

Một dịch vụ hóa đơn phát thông báo khi tới hạn:

```text
HTTP / scheduler
       |
       v
InvoiceReminderService
       |    Clock
       v
PostgreSQL: invoices + reminder_outbox
       |
       v
NotificationDispatcher ---> HTTP notification provider
```

Nhóm gặp hai kiểu thất bại đối nghịch:

- **Test không lặp lại được:** lúc chạy trước 00:00 thì pass, sau 00:00 thì fail; Kafka consumer chạy chậm trên CI; ID cố định va chạm dữ liệu cũ; HTTP provider sandbox phản hồi khác nhau. Đây là các nguồn không xác định chưa được kiểm soát.
- **Test luôn xanh nhưng không phát hiện bug:** mock `InvoiceRepository`, mock `Clock`, mock `NotificationGateway` và chỉ kiểm tra `verify(gateway).send(...)`; khi SQL migration sai, transaction không commit, serializer đổi trường JSON hoặc endpoint HTTP ký sai header, test vẫn xanh. Đây là **ảo giác an toàn** do bỏ qua ranh giới tích hợp.

Mục tiêu của bài là đạt đồng thời:

1. **Tính lặp lại:** cùng precondition, đầu vào và phép đo thì kết luận phù hợp vẫn như nhau qua nhiều lần chạy, không phụ thuộc may rủi thời gian hoặc thứ tự test.
2. **Tính phát hiện:** bài test đủ thực để thất bại khi có lỗi về SQL, transaction, schema, serialization, HTTP, broker, tính nhất quán hoặc điều kiện thời gian mà nó tuyên bố bảo vệ.
3. **Tính chẩn đoán:** khi đỏ, biết là lỗi nghiệp vụ, giao thức, đồng hồ, tài nguyên hay harness; không phải chỉ thấy một `Thread.sleep`/timeout thất bại.
4. **Tính duy trì:** test nhanh vừa đủ cho CI, có tài nguyên riêng, giới hạn chờ hữu hạn và bằng chứng có thể tái hiện.

> **Nguyên tắc trọng tâm:** kiểm soát các **nguồn không xác định không thuộc hợp đồng** (đồng hồ, randomness, fixture, trigger, thứ tự), nhưng **giữ thật các ranh giới mà lỗi tích hợp có thể xuất hiện** (database, transaction, HTTP serialization, messaging, storage). Không cố làm mọi thứ thành mock để đạt kết quả xanh.

## 2. “Lặp lại được” và “thực” là hai trục độc lập

Hai câu hỏi khác nhau:

- **Repeatability:** chạy cùng scenario lần nữa, nó có cùng kết luận đúng/sai không?
- **Fidelity:** sự tương tác được test có đại diện cho cách ứng dụng thực sự làm việc không?

| Thiết kế test | Tính lặp lại | Khả năng phát hiện lỗi tích hợp |
| --- | --- | --- |
| Mockito toàn bộ repository + gateway | Thường cao | Thấp với SQL, transaction và HTTP. |
| Gọi cloud production, dùng `Instant.now()`, ngủ cố định | Có thể thấp | Có ranh giới thật nhưng nhiễm tài nguyên/ngoại cảnh cao. |
| PostgreSQL Testcontainers + Clock cố định + HTTP fake ở tầng giao thức | Cao nếu cô lập đúng | Cao với SQL/transaction/HTTP wire contract được giữ thật. |
| Kafka Testcontainers + consumer thật + await điều kiện, IDs riêng | Cao hơn dùng sleep/offset chung | Phát hiện broker/serialization/consumer/commit thực. |
| Sandbox provider + credentials/policy riêng, test có hợp đồng rõ | Phụ thuộc môi trường | Có thể phát hiện đặc tính riêng của provider không mô phỏng ở local. |

**Không có “100% deterministic integration test” theo nghĩa mọi thread scheduling, network packet và Docker startup đều giống hệt.** Mục tiêu thiết thực là **deterministic verdict**: khi hệ thống đáp ứng hợp đồng trong ngân sách đã định, test cho một kết quả ổn định; khi một bất biến bị phá, test báo lỗi có bằng chứng.

### 2.1. Tính xác định thuộc về điều gì?

Một test có thể không xác định về **thứ tự event arrival** nhưng vẫn xác định về **kết quả nghiệp vụ**:

```text
Hai message notifications xử lý theo thứ tự A,B hoặc B,A
  -> projection cuối vẫn có đúng hai records, không trùng ID
  -> test assert tập hợp kết quả, không assert thứ tự tình cờ.
```

Ngược lại, khi contract **có yêu cầu thứ tự** (ví dụ event version 1 trước version 2 trong cùng partition), phải kiểm chứng thứ tự có căn cứ, không thay bằng `containsExactlyInAnyOrder` chỉ để test xanh.

### 2.2. Điều cần bất biến, điều được phép thay đổi

| Thuộc tính | Có thường cần bất biến? | Ví dụ assertion |
| --- | --- | --- |
| Business result | Có | Một invoice đủ điều kiện tạo đúng một reminder intent. |
| Tính toàn vẹn bytes/fields | Có | JSON event chứa invoiceId, tenantId, deadline đúng. |
| Transaction atomicity | Có | Invoice state và outbox intent cùng commit hoặc rollback. |
| Mã lỗi nghiệp vụ | Có, theo hợp đồng | 409 khi version conflict, 404 khi ID không có. |
| UUID của fixture | Không phải giá trị cố định toàn suite | Mỗi test cấp ID mới rồi assert dùng **đúng** ID đó. |
| Cổng host Testcontainers | Không | Lấy mapped port động, không hardcode 5432. |
| Thời điểm scheduler thread chạy | Không, trừ test scheduler | Gọi service có chủ đích hoặc await outcome. |
| Thứ tự rows không có `ORDER BY` | Không | Assert set hoặc sắp xếp có chủ đích. |
| Thời lượng chạy chính xác tới millisecond | Không trong functional CI | Deadline hữu hạn; SLO/performance test riêng. |

## 3. Chọn ranh giới tích hợp để vừa nhanh vừa phát hiện lỗi

```mermaid
flowchart LR
    J["JUnit test"] --> S["Spring service thực"]
    S --> C["Clock giả lập được điều khiển"]
    S --> JDB["Spring JDBC/JPA thực"]
    JDB --> PG[("PostgreSQL Testcontainers")]
    S --> OUT["Outbox/consumer thực"]
    OUT --> HTTP["RestClient thật"]
    HTTP --> STUB[("MockWebServer/WireMock")]
    STUB -. "Ghi request journal" .-> J
```

**Điểm thay thế hợp lý:** đồng hồ và **service cuối cùng nằm ngoài quyền kiểm soát** như email/payment provider có thể là fake HTTP server. Nhưng đoạn code ứng dụng dựng request, serialize JSON, mở transaction, persist dữ liệu và gọi client thực vẫn phải được chạy.

### 3.1. Ma trận “giữ thật – giả lập – bằng chứng”

| Test | Giữ thật | Kiểm soát/thay thế | Phát hiện được |
| --- | --- | --- | --- |
| SQL integration | Repository, JDBC, PostgreSQL migration | Clock, fixture, PostgreSQL container riêng | Query sai, constraint/transaction không đúng. |
| HTTP adapter | RestClient/WebClient, serializer, headers, HTTP socket | MockWebServer/WireMock | Sai method/path/header/body, status mapping, timeout/retry. |
| API → DB | Controller, security theo phạm vi, service, DB | Clock, ID/fixture, downstream HTTP stub | Binding, validation, transaction, response contract. |
| DB → Kafka → projection | Publisher, broker Kafka, consumer, database | Testcontainers broker, IDs, clock, trigger | Serializer/deserializer, offsets, commit, eventual projection. |
| Storage | SDK S3 thực, object store S3-compatible | MinIO Testcontainers | Bucket/key, PUT/GET/HEAD/LIST/DELETE, bytes và metadata. |
| Cloud contract | SDK và provider sandbox thật | Tài nguyên/credentials test được cô lập | IAM/KMS/region/provider-specific behavior. |

**Không** dùng MinIO để kết luận đầy đủ về AWS KMS, hoặc MockWebServer để kết luận provider production thật sự hỗ trợ idempotency. Các test này bảo vệ **phạm vi đã giữ thật**, không thay thế mọi dạng contract test.

### 3.2. Khả năng phát hiện phải được chứng minh, không chỉ tuyên bố

Một bài test tốt nên có ít nhất một **đối chứng lỗi**:

- Đổi query `<= deadline` thành `< deadline`: test boundary đúng thời điểm phải đỏ.
- Bỏ unique constraint outbox: concurrent duplicate test phải đỏ.
- Bỏ `@Transactional` hoặc tách hai writes: rollback test phải đỏ.
- Đổi `Content-Type`/JSON property: HTTP request assertion phải đỏ.
- Đổi routing key Kafka: consumer/projection test phải đỏ.

Không cần **chạy mutation testing toàn dự án trong một bài học**; đây là cách lập luận khi viết test oracle. Nếu một lỗi đúng ranh giới vừa nêu không làm test đỏ, nó chưa kiểm chứng điều đang được tuyên bố.

## 4. Nguồn gây bất định và cách phân loại

| Nguồn bất định | Ví dụ | Cách kiểm soát | Giới hạn |
| --- | --- | --- | --- |
| Wall clock | `Instant.now()` đổi giữa hai asserts | Inject `java.time.Clock` | DB `now()`/broker time có thể vẫn là đồng hồ khác. |
| Timezone/DST | LocalDate lệch khi CI chạy ở UTC | Khai báo business `ZoneId` và test mốc DST | Không thay đổi được quy luật múi giờ của mọi provider. |
| Random | UUID, dữ liệu property tests | Seed ổn định khi cần, UUID riêng khi isolation | UUID cố định toàn suite gây collision. |
| Concurrent scheduling | Hai threads chạy theo thứ tự khác | Latch/barrier ở đúng checkpoint | Không giả lập mọi lịch thực thi. |
| Network latency | HTTP broker/MinIO phản hồi muộn | Test server local + bounded deadline | Không đo được latency production. |
| Async delivery | Consumer commit chậm hơn test | Await predicate đã commit | Không dùng sleep để suy event bị mất. |
| DB state | Fixture cũ, sequence/identity | Container/schema/IDs riêng, cleanup | Shared static container vẫn có state giữa tests. |
| Test order | Test A để lại dữ liệu cho B | Mỗi test độc lập; chạy đảo thứ tự | Một phép chạy xanh chưa chứng minh không phụ thuộc thứ tự. |
| Host environment | Locale, TZ, Docker CPU, OS | Explicit config; pin images/BOM | Khó tái tạo hoàn toàn production hardware. |
| Third-party policy | API limits, IAM, tokens | Local HTTP fake + sandbox contract | Fake không phải provider thật. |

**Nguyên tắc chọn điều khiển:** thay đổi **một nguồn tại một thời điểm** khi cần cô lập nguyên nhân; nếu muốn test biến thiên thật (retries, failover, async ordering), tạo **biến thiên có chủ đích** và assert outcome ổn định.

## 5. Thời gian không chỉ có một đồng hồ

Trong integration test, ít nhất bốn loại thời gian có thể cùng tồn tại:

1. **Business/application time:** service dùng `Clock.instant()` để quyết định invoice đã tới hạn chưa.
2. **Database time:** `CURRENT_TIMESTAMP`/`now()` của PostgreSQL; trong PostgreSQL, `now()`/`transaction_timestamp()` phản ánh **thời điểm bắt đầu transaction**, không phải clock đang tiến liên tục trong transaction dài.
3. **Broker/external time:** timestamps của Kafka record, token expiry, provider TTL, Object Lock, retry headers.
4. **Monotonic elapsed time:** `System.nanoTime()`, clock đo deadline/latency trong một JVM.

Không được freeze Clock của Java rồi tuyên bố **mọi** thời gian của PostgreSQL/Kafka/HTTP provider cũng bị freeze. Khi hai clocks bất đồng, test vẫn có thể flaky.

### 5.1. Chọn một nguồn thời gian cho quyết định nghiệp vụ

Nếu luật là “gửi reminder khi `invoice.dueAt <= now`”, hãy lấy `now` từ `Clock` được inject **một lần** rồi truyền giá trị đó vào SQL:

```java
Instant now = clock.instant();
jdbc.query("""
        SELECT id FROM invoices
        WHERE status = 'OPEN'
          AND due_at <= ?
        """, mapper, Timestamp.from(now));
```

Cách này tránh một nhánh Java so theo fake Clock trong khi SQL dùng PostgreSQL `now()` theo real time. Nếu production **cố ý** dùng DB clock làm nguồn chuẩn, phải thiết kế test theo semantics DB, không thay yên lặng một nguồn thời gian khác.

### 5.2. Dùng `Instant` cho mốc, `Duration` cho khoảng, `ZoneId` cho quy tắc địa phương

- `Instant` lưu mốc tuyệt đối cho expiry/deadline; DB cột `TIMESTAMPTZ` tương ứng.
- `Duration` lưu “sau 15 phút” nếu hợp đồng nói khoảng thời gian tuyệt đối.
- `LocalDate` + `ZoneId` diễn tả “đầu ngày làm việc tại Asia/Ho_Chi_Minh” hoặc timezone doanh nghiệp được chọn.
- `Period`/lịch địa phương xử lý “cùng ngày tháng sau”, khác cộng cố định 30×24 giờ.

Ví dụ:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate dueDate = LocalDate.of(2026, 12, 31);
Instant cutoff = dueDate
        .plusDays(1)
        .atStartOfDay(businessZone)
        .toInstant();
```

Đoạn này minh họa cutoff **đầu ngày kế tiếp** khi business rule diễn đạt “hết ngày 31/12 theo giờ địa phương”; không mặc định `dueDate.atStartOfDay()` là hết hạn tại cuối ngày. Với múi giờ có DST, ngày lịch có thể không đúng 24 giờ; test cả transition và ngày địa phương nếu luật có liên quan.

## 6. `java.time.Clock`: fake logic thời gian, giữ thật đường DB

Sử dụng `Clock` qua constructor injection:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ReminderEligibility {
    private final Clock clock;

    public ReminderEligibility(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isDue(Instant dueAt) {
        return !dueAt.isAfter(clock.instant());
    }
}
```

Test boundary:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-01-02T12:00:00Z"),
        ZoneOffset.UTC);
ReminderEligibility eligibility =
        new ReminderEligibility(fixed);

assertThat(eligibility.isDue(
        Instant.parse("2026-01-02T11:59:59Z")))
        .isTrue();
assertThat(eligibility.isDue(
        Instant.parse("2026-01-02T12:00:00Z")))
        .isTrue();
assertThat(eligibility.isDue(
        Instant.parse("2026-01-02T12:00:01Z")))
        .isFalse();
```

Đây là một unit-level boundary check rất nhanh. Nhưng để phát hiện SQL sai, cần **chạy điều kiện tương đương qua PostgreSQL thật** trong integration test. Fake Clock giúp test DB ổn định, **không thay DB bằng mock**.

### 6.1. Clock cố định tránh “test chỉ fail qua nửa đêm”

Không nên:

```java
LocalDate today = LocalDate.now();
createInvoiceDueAt(today);
Thread.sleep(3000);
assertReminderCreated();
```

Nếu test chạy ở hai timezone hoặc qua 00:00, `today` thay đổi. Dùng một `Instant` mốc và timezone business được khai báo; tạo invoice đã quá hạn/chưa đến hạn tương đối với mốc đó. Không lấy một lần `Instant.now()` ở fixture rồi một lần khác trong service.

### 6.2. Cẩn thận với clock dùng chung trong Spring context cache

Một `MutableClock` có thể hỗ trợ test nhiều mốc nhưng nếu là singleton bean dùng chung, test chạy song song sẽ thay đổi thời gian của nhau. Lựa chọn:

- Dùng `Clock.fixed` immutable ở scope class/context riêng.
- Truyền thời gian minh bạch như tham số của use case được phép điều khiển nếu API thiết kế như vậy.
- Dùng mutable clock nhưng tắt parallel execution cho class, reset ở `@BeforeEach` và không chia sẻ với worker còn chạy.
- Nếu cần mỗi test có clock riêng, tạo context/bean scope phù hợp; đừng để shared mutable static field âm thầm ảnh hưởng suite khác.

Để tránh coupling, bài thực hành xuyên PostgreSQL bên dưới ưu tiên **immutable fixed Clock**.

## 7. Bài toán xuyên suốt: nhắc hóa đơn tới hạn bằng outbox

Giả sử mỗi hóa đơn mở được nhận **một thông báo nhắc đầu tiên** khi `dueAt <= now`. Khi job được kích hoạt lần nữa hoặc nhiều replicas gọi đồng thời, không được tạo thêm reminder intent cho cùng hóa đơn; notification provider có thể nhận nhiều delivery attempts nhưng phải dùng cùng idempotency key.

### 7.1. Đặc tả hợp đồng

```text
Given:
  invoice OPEN, due_at <= business clock -> đủ điều kiện
  invoice OPEN, due_at > business clock  -> chưa đủ điều kiện
  invoice PAID                       -> không đủ điều kiện

When:
  enqueuer chạy qua Spring service thực, dùng PostgreSQL thật

Then:
  mỗi invoice đủ điều kiện có đúng một reminder_outbox row
  nếu enqueuer chạy lại không có thêm row
  outbox thuộc đúng tenant/invoice
  delivered_at còn NULL trước dispatch
  provider nhận đúng HTTP JSON + Idempotency-Key
  sau response success, row được mark delivered
```

Một biến thể hợp đồng có thể cho nhiều reminders theo kỳ; khi đó `dedupe_key` phải gồm `reminder_cycle_id` hoặc business date, không mặc định một lần trong cả vòng đời invoice.

### 7.2. PostgreSQL schema dùng migration thật

```sql
CREATE TABLE invoices (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('OPEN', 'PAID', 'CANCELLED')),
    due_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE reminder_outbox (
    event_id UUID PRIMARY KEY,
    invoice_id UUID NOT NULL REFERENCES invoices(id),
    dedupe_key VARCHAR(180) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ
);

CREATE INDEX idx_invoices_tenant_due
    ON invoices (tenant_id, due_at, id)
    WHERE status = 'OPEN';
```

Test dùng **PostgreSQL Testcontainers** với migration giống ứng dụng; không tự tạo bảng bằng Hibernate `ddl-auto=create` rồi kết luận migration production đúng. Cột `TIMESTAMPTZ` lưu mốc thời gian tuyệt đối, không giữ tên timezone gốc; quy tắc local business phải được áp trước khi lưu/so deadline.

**Bất biến:**

- `UNIQUE(dedupe_key)` chặn double-enqueue ngay cả khi hai transactions chạy song song.
- `invoice_id` là foreign key thật; không enqueue cho invoice không tồn tại.
- `created_at` do application truyền vào từ `Clock` đang được kiểm soát trong test.
- `delivered_at` ban đầu NULL; đánh dấu delivered là một bước riêng với external provider.
- Database transaction chỉ bảo vệ các DB writes, **không** commit nguyên tử cùng HTTP request.

### 7.3. Đường xử lý và thời gian

```mermaid
sequenceDiagram
    participant T as JUnit / Scheduler
    participant C as Clock
    participant S as ReminderEnqueuer
    participant DB as PostgreSQL
    participant D as ReminderDispatcher
    participant H as HTTP Provider
    T->>S: enqueueDue(tenantId)
    S->>C: instant() -> fixed business now
    S->>DB: SELECT invoices due_at <= now
    DB-->>S: eligible rows
    S->>DB: INSERT outbox ON CONFLICT DO NOTHING
    S->>DB: COMMIT
    T->>D: dispatch(invoiceId)
    D->>DB: SELECT committed outbox
    D->>H: POST Idempotency-Key + JSON
    H-->>D: 202 Accepted
    D->>DB: UPDATE delivered_at
```

Trong functional integration test, ta **chủ động gọi** `enqueueDue` và `dispatch` thay vì chờ cron. Điều này kiểm tra logic và boundary thật nhưng **không chứng minh** scheduler production tự gọi đúng thời điểm. Test scheduler trigger cần được tách riêng.

## 8. Spring service thực: Clock điều khiển input, PostgreSQL thực thi SQL

Một implementation minh họa (Java 17+, Spring JDBC):

```java
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReminderEnqueuer {

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public ReminderEnqueuer(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public int enqueueDue(UUID tenantId) {
        Instant businessNow = clock.instant(); // đọc đúng một lần

        List<UUID> eligible = jdbc.query("""
                SELECT id FROM invoices
                WHERE tenant_id = ?
                  AND status = 'OPEN'
                  AND due_at <= ?
                ORDER BY id
                """,
                (rs, index) ->
                        rs.getObject("id", UUID.class),
                tenantId, Timestamp.from(businessNow));

        int inserted = 0;
        for (UUID invoiceId : eligible) {
            String key = "invoice:" + invoiceId
                    + ":first-reminder";

            inserted += jdbc.update("""
                    INSERT INTO reminder_outbox(
                        event_id, invoice_id, dedupe_key,
                        created_at, delivered_at)
                    VALUES (?, ?, ?, ?, NULL)
                    ON CONFLICT (dedupe_key) DO NOTHING
                    """,
                    UUID.randomUUID(), invoiceId, key,
                    Timestamp.from(businessNow));
        }

        return inserted;
    }
}
```

Phần **không được fake** ở đây là `JdbcTemplate`, SQL query, unique constraint, DB transaction và schema; phần được điều khiển là `Clock.instant()`.

**Điều cần hiểu:** `UUID.randomUUID()` tạo `event_id` cho mỗi insert attempt nhưng `dedupe_key` ổn định theo invoice. Nếu hai transactions cùng enqueue, một attempt có thể sinh UUID khác rồi bị unique constraint bỏ qua. Điều đó hợp lý vì chỉ row thắng mới tồn tại. Không dùng một random UUID mới làm **dedupe key** mỗi lần retry.

Nếu service chạy trên dữ liệu lớn, pattern “SELECT nhiều invoice → INSERT từng row” có thể tốn memory và có contention; production có thể dùng `INSERT ... SELECT ... ON CONFLICT DO NOTHING`/batching/claim theo cursor. Bài này ưu tiên một flow dễ quan sát và test, không khẳng định throughput production.

### 8.1. Vì sao filter `tenant_id` thuộc hợp đồng?

Trong suite dùng chung PostgreSQL container, một test có hóa đơn tới hạn của tenant A không nên enqueue nhầm hóa đơn tenant B đang được test khác tạo. `tenantId` là scope nghiệp vụ/trusted scheduler parameter; với HTTP request, phải xác minh authenticated tenant trước khi dùng, không nhận query parameter chưa được ủy quyền.

### 8.2. Test oracle không phải “INSERT không ném lỗi”

Sau khi gọi service, cần kiểm tra:

1. Return count đúng số **mới** được enqueue.
2. `reminder_outbox` có **đúng invoice IDs** đã đủ điều kiện.
3. Dedupe key đúng theo invoice, không trùng qua retries.
4. `created_at` tương ứng fixed business time.
5. `delivered_at IS NULL` trước dispatch.
6. Không có row cho invoice chưa tới hạn hoặc đã PAID.

Một test chỉ `assertDoesNotThrow(() -> enqueueDue(...))` có thể xanh dù SQL lọc sai status/deadline hoặc insert vào schema sai.

## 9. HTTP adapter thật, provider fake tại ranh giới mạng

Ta muốn kiểm chứng cách ứng dụng gửi request thật, nhưng không muốn gửi email/SMS tới người dùng hoặc phụ thuộc network provider sandbox trong mọi PR.

### 9.1. Adapter dùng Spring RestClient thực

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class NotificationHttpClient {

    private final RestClient http;

    public NotificationHttpClient(
            RestClient.Builder builder, URI baseUri) {
        this.http = builder
                .baseUrl(baseUri.toString())
                .build();
    }

    public void notifyInvoice(
            UUID invoiceId, String idempotencyKey) {
        http.post()
                .uri("/v1/reminders")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(Map.of(
                        "invoiceId", invoiceId.toString(),
                        "kind", "FIRST_REMINDER"))
                .retrieve()
                .toBodilessEntity();
    }
}
```

`RestClient` cần Spring Framework 6.1+ và HTTP/Jackson converter phù hợp. Test cần giữ **bean/adapter thực** để kiểm tra method `POST`, path, `Content-Type`, JSON fields và idempotency key. MockWebServer/WireMock thực hiện HTTP socket thật trong test nhưng **không tự là provider sản xuất**.

### 9.2. Dispatcher đọc outbox đã commit rồi gọi provider

```java
import java.sql.Timestamp;
import java.time.Clock;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReminderDispatcher {

    record Pending(UUID invoiceId, String dedupeKey) {}

    private final JdbcTemplate jdbc;
    private final NotificationHttpClient provider;
    private final Clock clock;

    public ReminderDispatcher(
            JdbcTemplate jdbc,
            NotificationHttpClient provider,
            Clock clock) {
        this.jdbc = jdbc;
        this.provider = provider;
        this.clock = clock;
    }

    public boolean dispatchOne(UUID invoiceId) {
        List<Pending> rows = jdbc.query("""
                SELECT invoice_id, dedupe_key
                FROM reminder_outbox
                WHERE invoice_id = ?
                  AND delivered_at IS NULL
                """,
                (rs, index) -> new Pending(
                        rs.getObject("invoice_id", UUID.class),
                        rs.getString("dedupe_key")),
                invoiceId);

        if (rows.isEmpty()) {
            return false;
        }

        Pending pending = rows.get(0);
        provider.notifyInvoice(
                pending.invoiceId(), pending.dedupeKey());

        int marked = jdbc.update("""
                UPDATE reminder_outbox
                SET delivered_at = ?
                WHERE invoice_id = ?
                  AND dedupe_key = ?
                  AND delivered_at IS NULL
                """,
                Timestamp.from(clock.instant()),
                pending.invoiceId(),
                pending.dedupeKey());
        return marked == 1;
    }
}
```

**Giới hạn được nêu rõ:** đoạn này có thể gửi hai HTTP requests nếu hai dispatchers chạy đồng thời hoặc worker crash sau khi provider xử lý nhưng trước khi đánh dấu `delivered_at`. Idempotency key giúp **provider có cơ chế dedup** xử lý retries của cùng logical operation; nó **không tự hoạt động** nếu provider không hỗ trợ. Production nên bổ sung claim/lease/outbox worker hoặc consumer coordination, retries/backoff, reconciliation và test race riêng.

Vì gọi HTTP **ngoài** một transaction dài, ta không giữ database row lock xuyên network; tuy nhiên update marker và external provider vẫn **không commit nguyên tử**. Test bình thường minh họa interaction; test fault/retry cần kiểm tra trường hợp response mất và logical effect count tại provider.

### 9.3. Đừng “fake” adapter để làm test xanh

Sai khi mục tiêu là xác minh HTTP serialization:

```java
@MockBean NotificationHttpClient provider;
verify(provider).notifyInvoice(invoiceId, key);
```

Đoạn này không gửi HTTP, không dùng Jackson, không kiểm tra URL/path/header, không phát hiện provider trả 409/503. Mockito vẫn phù hợp cho **unit test service orchestration** khi mục tiêu nhỏ hơn, nhưng không đủ cho test tương tác mạng mà bài đang thiết kế.

## 10. Integration harness: Spring TestContext, PostgreSQL và HTTP server cục bộ

Ví dụ sử dụng:

- JUnit Jupiter, Spring Boot Test, Spring JDBC và PostgreSQL driver.
- PostgreSQL Testcontainers + JUnit extension.
- AssertJ.
- MockWebServer (OkHttp): local HTTP server có request journal.
- Spring `RestClient` thực với JSON converter.
- Clock bất biến cố định ở `2026-01-02T12:00:00Z`.

### 10.1. Test configuration với bean Clock riêng

```java
import java.io.IOException;
import java.net.URI;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.client.RestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties = {
        "reminder.scheduler-enabled=false",
        "spring.datasource.hikari.maximum-pool-size=6"
})
@Import(ReminderIntegrationIT.IntegrationBeans.class)
@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class ReminderIntegrationIT {

    private static final Instant FROZEN =
            Instant.parse("2026-01-02T12:00:00Z");

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProps(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class IntegrationBeans {

        @Bean
        @Primary
        Clock deterministicClock() {
            return Clock.fixed(
                    FROZEN, ZoneOffset.UTC);
        }

        @Bean(destroyMethod = "shutdown")
        MockWebServer fakeProvider() throws IOException {
            MockWebServer server = new MockWebServer();
            server.start();
            return server;
        }

        @Bean
        @Primary
        NotificationHttpClient localNotificationClient(
                MockWebServer fakeProvider) {
            return new NotificationHttpClient(
                    RestClient.builder(),
                    fakeProvider.url("/").uri());
        }
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired ReminderEnqueuer enqueuer;
    @Autowired ReminderDispatcher dispatcher;
    @Autowired MockWebServer fakeProvider;

    final List<UUID> createdInvoices = new ArrayList<>();

    UUID insertInvoice(
            UUID tenant, Instant dueAt, String status) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO invoices(
                    id, tenant_id, status, due_at)
                VALUES (?, ?, ?, ?)
                """,
                id, tenant, status, Timestamp.from(dueAt));
        createdInvoices.add(id);
        return id;
    }

    @AfterEach
    void cleanup() {
        // Mọi test data đã commit; không có outer test transaction.
        // Cleanup theo IDs do chính test tạo, con trước cha.
        for (UUID invoiceId : createdInvoices) {
            jdbc.update("""
                    DELETE FROM reminder_outbox
                    WHERE invoice_id = ?
                    """, invoiceId);
            jdbc.update("""
                    DELETE FROM invoices
                    WHERE id = ?
                    """, invoiceId);
        }
        createdInvoices.clear();
    }

    // Các @Test từ mục 11–13 thuộc class này.
}
```

**Giả định bắt buộc để ví dụ phù hợp:**

- Ứng dụng test có Spring Boot application, quét `ReminderEnqueuer`/`ReminderDispatcher` và migration ở mục 7; không có scheduler riêng ngoài ý muốn làm thay đổi dữ liệu trong lúc test.
- Các beans production cung cấp `Clock`/`NotificationHttpClient` nếu có được ưu tiên thấp hơn `@Primary` test beans, và không có lỗi tạo bean do thiếu properties trong production config. Trong dự án thực có thể dùng `@ConditionalOnProperty` hoặc test profile để tắt cấu hình provider live.
- `NotificationHttpClient` là adapter class, không tự gửi HTTP tới production khi khởi tạo.
- `MockWebServer` là local server được tạo cùng Spring context, nên URL chỉ tính sau khi `start()` thành công; tránh hardcode port hoặc nối host thủ công.
- `@Execution(SAME_THREAD)` chỉ ngăn các method **trong class này** chạy song song theo JUnit configuration; nếu các class khác cùng DB/context/resources, vẫn cần isolation ở cấp suite.

**Không dùng `@Transactional` trên test method** nếu cần service thật commit outbox rồi dispatcher ở connection khác đọc được. Test transaction rollback cuối method cũng không thể rollback HTTP đã gửi.

### 10.2. Vì sao Clock là `@Primary` chứ không phải mock?

`Clock.fixed` là một implementation thực của Java time API với hành vi xác định, không cần Mockito. Service gọi `clock.instant()` như production; chỉ **nguồn thời gian** thay đổi. Test vẫn đi qua SQL và business logic thật.

Với production, có thể khai báo:

```java
@Configuration(proxyBeanMethods = false)
class ApplicationTimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Bean test `@Primary` được inject thay Clock production, còn database không bị thay. Khi production cần quyền điều khiển mốc thời gian từ database, hãy giữ nguyên nguồn DB và test tương ứng; không sửa hành vi production chỉ để các test dễ viết.

### 10.3. Cách biết test thực sự kết nối PostgreSQL Testcontainers

`@DynamicPropertySource` inject URL/username/password của container; điều này quan trọng vì nếu cấu hình test vô tình trỏ vào local/shared database thì:

- Dữ liệu test có thể gây hỏng/mất dữ liệu người khác.
- Kết quả phụ thuộc bảng/rows tồn dư.
- Migration/schema có thể khác CI.
- Test có thể xanh do state cũ thay vì row vừa tạo.

Có thể assert các DB-specific capabilities như PostgreSQL `TIMESTAMPTZ`/unique constraint, hoặc query `SELECT current_database(), version()` trong diagnostic với dữ liệu an toàn; không nên chỉ kiểm tra bean `JdbcTemplate` khác null rồi tuyên bố đã sử dụng PostgreSQL thật.

## 11. Test ranh giới thời gian bằng PostgreSQL, không chỉ unit logic

### 11.1. Ba mốc: trước, đúng và sau deadline

```java
@Test
void enqueuesOnlyOpenInvoicesDueAtOrBeforeFrozenTime() {

    UUID tenant = UUID.randomUUID();
    UUID before = insertInvoice(
            tenant, FROZEN.minusSeconds(1), "OPEN");
    UUID exactly = insertInvoice(
            tenant, FROZEN, "OPEN");
    UUID after = insertInvoice(
            tenant, FROZEN.plusSeconds(1), "OPEN");
    UUID paid = insertInvoice(
            tenant, FROZEN.minusSeconds(100), "PAID");

    int newlyEnqueued = enqueuer.enqueueDue(tenant);
    assertThat(newlyEnqueued).isEqualTo(2);

    List<UUID> actual = jdbc.query("""
            SELECT r.invoice_id
            FROM reminder_outbox r
            JOIN invoices i ON i.id = r.invoice_id
            WHERE i.tenant_id = ?
            """,
            (rs, rowNum) ->
                    rs.getObject("invoice_id", UUID.class),
            tenant);

    assertThat(actual)
            .containsExactlyInAnyOrder(before, exactly)
            .doesNotContain(after, paid);

    Long pending = jdbc.queryForObject("""
            SELECT count(*)
            FROM reminder_outbox r
            JOIN invoices i ON i.id = r.invoice_id
            WHERE i.tenant_id = ?
              AND r.delivered_at IS NULL
            """, Long.class, tenant);
    assertThat(pending).isEqualTo(2L);
}
```

**Bằng chứng:**

1. `Clock.fixed` làm `now` được giữ cố định xuyên suốt test.
2. Query PostgreSQL thật nhận `TIMESTAMPTZ` và filter `due_at <= ?`.
3. Hóa đơn đúng bằng deadline được bao gồm; chỉ một lỗi `<` thay `<=` là test đỏ.
4. Hóa đơn đã PAID không tạo reminder, dù dueAt đã qua.
5. Assertion kiểm tra **identity chính xác** và cardinality, không chỉ `count > 0`.

**Lưu ý precision:** Java `Instant` có nanoseconds; PostgreSQL `TIMESTAMPTZ` lưu theo độ chính xác thường đến microsecond. Test trên dùng **mốc nguyên giây** để tránh một assert nanosecond vô ý bị round/truncate. Khi business yêu cầu sub-microsecond precision, phải xác định rõ normalization/rounding; không tự coi DB giữ nguyên nanoseconds.

### 11.2. Tái chạy cùng use case không tạo outbox trùng

```java
@Test
void runningSameEnqueueTwiceHasSameFinalBusinessResult() {

    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(60), "OPEN");

    int first = enqueuer.enqueueDue(tenant);
    int second = enqueuer.enqueueDue(tenant);

    assertThat(first).isEqualTo(1);
    assertThat(second).isZero();

    Long rows = jdbc.queryForObject("""
            SELECT count(*) FROM reminder_outbox
            WHERE invoice_id = ?
            """, Long.class, invoice);
    assertThat(rows).isEqualTo(1L);

    String key = jdbc.queryForObject("""
            SELECT dedupe_key
            FROM reminder_outbox
            WHERE invoice_id = ?
            """, String.class, invoice);
    assertThat(key).isEqualTo(
            "invoice:" + invoice + ":first-reminder");

    Instant persistedCreatedAt = jdbc.queryForObject("""
            SELECT created_at FROM reminder_outbox
            WHERE invoice_id = ?
            """,
            (rs, rowNum) ->
                    rs.getTimestamp("created_at").toInstant(),
            invoice);
    assertThat(persistedCreatedAt).isEqualTo(FROZEN);
}
```

**Cùng kết quả nghiệp vụ không có nghĩa mọi giá trị runtime giống nhau.** `event_id` ở mỗi lần chạy test mới có thể khác vì invoice ID là UUID mới, nhưng bất biến **một row đúng invoice/key/time** vẫn giống nhau. Đòi hardcode cùng event ID across test runs thường dẫn đến va chạm và phá isolation.

### 11.3. Kiểm chứng timestamp không bị ảnh hưởng timezone của JVM

Thử đổi environment timezone của CI không nên làm mốc `Instant` bị dịch khi ghi/query `TIMESTAMPTZ`. Cần kiểm tra cách code convert `Timestamp`, datasource driver/session timezone và kiểu DB. Nếu business dùng `LocalDate`, chuyển theo một `ZoneId` cụ thể, không dùng timezone mặc định ẩn.

Không dùng `TimeZone.setDefault(...)` toàn JVM trong test parallel: nó là global mutable state và có thể phá test khác. Một timezone-specific suite nên dùng process config rõ hoặc code truyền `ZoneId` qua dependency.

## 12. Test cạnh tranh chạy lại: kiểm soát thời gian không thay unique constraint

Dù Clock cố định, hai schedulers/replicas có thể cùng enqueue một invoice:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as PostgreSQL
    A->>DB: SELECT OPEN due invoices
    B->>DB: SELECT OPEN due invoices
    DB-->>A: invoice X
    DB-->>B: invoice X
    A->>DB: INSERT outbox dedupe_key=K
    B->>DB: INSERT outbox dedupe_key=K
    Note over DB: UNIQUE(dedupe_key) chỉ cho một row commit
```

Test sequential `enqueueDue` hai lần bảo vệ duplicate retry cơ bản, nhưng để kiểm tra **concurrent duplicates**, dùng hai threads và DB thật.

### 12.1. Hai threads, một invoice, một outbox row

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void twoWorkersCanEnqueueSameInvoiceWithoutDuplicateRow()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(60), "OPEN");

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<Integer> work = () -> {
        ready.countDown();
        if (!start.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "test gate timed out");
        }
        return enqueuer.enqueueDue(tenant);
    };

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Integer> a = pool.submit(work);
        Future<Integer> b = pool.submit(work);
        assertThat(ready.await(10, TimeUnit.SECONDS))
                .isTrue();
        start.countDown();

        int countA = a.get(20, TimeUnit.SECONDS);
        int countB = b.get(20, TimeUnit.SECONDS);
        assertThat(countA + countB).isEqualTo(1);

        Long rows = jdbc.queryForObject("""
                SELECT count(*)
                FROM reminder_outbox
                WHERE invoice_id = ?
                """, Long.class, invoice);
        assertThat(rows).isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                10, TimeUnit.SECONDS)).isTrue();
    }
}
```

**Tại sao đúng ranh giới?** `enqueuer` là Spring bean thật có `@Transactional`, gọi từ hai threads độc lập. Câu `INSERT ... ON CONFLICT DO NOTHING` và unique constraint được PostgreSQL áp dụng khi transactions tranh nhau. Clock cố định chỉ loại bỏ thay đổi thời điểm đủ điều kiện, **không giả lập DB concurrency**.

**Giới hạn:** start gate bảo đảm cả hai tasks sẵn sàng rồi được phép chạy, không bảo đảm `SELECT` của hai threads đến DB đúng cùng nanosecond. Nhưng kết quả độc nhất row vẫn được kiểm chứng trên DB thật. Khi muốn tái hiện lock conflict cụ thể, cần thêm hook/barrier ở checkpoint transaction phù hợp thay vì tăng số threads vô hạn.

### 12.2. Tại sao không đặt `@Transactional` lên chính test?

Nếu JUnit chuẩn bị invoice trong test-managed transaction chưa commit, threads khác có thể không thấy invoice. Ngược lại, nếu test rollback cuối method thì producer/consumer async có thể không thấy outbox trước khi transaction kết thúc.

Đặt fixture ở transaction/auto-commit đã hoàn tất, chạy service qua Spring proxy, chờ hai futures kết thúc và **chỉ sau đó** query dữ liệu committed. Cleanup vì transactions đã commit không tự bị rollback.

## 13. Test tương tác HTTP thật: request journal, không chỉ lời gọi method

Trong `ReminderIntegrationIT`, provider fake là **HTTP server đang lắng nghe cổng động**. Adapter `NotificationHttpClient` thật thực hiện một POST qua Spring `RestClient`; body được Jackson serialize.

### 13.1. Một invoice đủ hạn, một request đúng giao thức

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;

@Test
void publishesRealHttpRequestWithStableBusinessIdentity()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(60), "OPEN");
    int requestCountBefore = fakeProvider.getRequestCount();

    assertThat(enqueuer.enqueueDue(tenant)).isEqualTo(1);

    fakeProvider.enqueue(
            new MockResponse().setResponseCode(202));

    assertThat(dispatcher.dispatchOne(invoice)).isTrue();

    RecordedRequest request =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("POST");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/reminders");
    assertThat(request.getHeader("Content-Type"))
            .startsWith("application/json");
    assertThat(request.getHeader("Idempotency-Key"))
            .isEqualTo(
                    "invoice:" + invoice + ":first-reminder");

    var json = new ObjectMapper()
            .readTree(request.getBody().readUtf8());
    assertThat(json.path("invoiceId").asText())
            .isEqualTo(invoice.toString());
    assertThat(json.path("kind").asText())
            .isEqualTo("FIRST_REMINDER");

    assertThat(fakeProvider.getRequestCount())
            .isEqualTo(requestCountBefore + 1);

    Instant deliveredAt = jdbc.queryForObject("""
            SELECT delivered_at
            FROM reminder_outbox
            WHERE invoice_id = ?
            """,
            (rs, row) ->
                    rs.getTimestamp("delivered_at")
                            .toInstant(),
            invoice);
    assertThat(deliveredAt).isEqualTo(FROZEN);
}
```

Test này bảo vệ các lỗi mà Mockito `verify(provider).notifyInvoice(...)` không phát hiện:

- HTTP method sai (`GET` thay vì `POST`).
- URL path sai.
- Thiếu/méo `Content-Type` hoặc `Idempotency-Key`.
- Serializer đổi tên trường `invoiceId` thành `invoice_id` ngoài contract.
- Dispatcher chỉ ghi marker mà không gửi request.
- Dispatcher gửi HTTP nhưng không cập nhật DB marker sau khi provider phản hồi.

**Giới hạn kết luận:** response `202` chỉ xác nhận test HTTP fake đã chấp nhận request; nó không chứng minh notification provider thật đã gửi email cho người nhận. Provider sandbox/contract tests cần riêng khi semantics của 202, TTL idempotency hay authentication có ý nghĩa.

### 13.2. Test không được lệ thuộc số request trước đó

`MockWebServer.getRequestCount()` là counter của server instance có thể sống xuyên các test method. Nếu assert cứng `requestCount == 1`, test sẽ phụ thuộc thứ tự chạy. Ở ví dụ trên ta lưu **baseline** và assert tăng đúng một.

Với request queue, test nên tiêu thụ đúng requests mà nó tạo, chạy tuần tự nếu chia sẻ queue, hoặc tạo một server **riêng cho mỗi method**. Không để một request tồn lại từ test trước làm test sau đọc nhầm header/body.

### 13.3. Tính xác định không có nghĩa chặn mọi lỗi HTTP

Nếu adapter sai path hoặc thiếu header, test phải đỏ. Không viết HTTP fake trả 202 cho mọi request rồi chỉ assert `delivered_at != null`; như vậy serializer/header có thể hỏng mà test vẫn xanh. Phần response có thể giả, nhưng **điều kiện match request** và assertions phải đủ chặt theo contract.

## 14. Fault injection: cố tình thay đổi response, giữ kết quả có thể giải thích

Một bộ test chỉ có success path không cho thấy chuyện gì xảy ra khi provider trả 503 hoặc response bị mất. Để giữ khả năng lặp lại, **định nghĩa rõ kịch bản lỗi** thay vì hi vọng network Docker thỉnh thoảng lỗi.

### 14.1. Response 503 không được đánh dấu delivered

```java
import org.springframework.web.client.RestClientResponseException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void providerFailureLeavesOutboxUndelivered()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(30), "OPEN");

    enqueuer.enqueueDue(tenant);
    fakeProvider.enqueue(
            new MockResponse().setResponseCode(503));

    assertThatThrownBy(() ->
            dispatcher.dispatchOne(invoice))
            .isInstanceOf(RestClientResponseException.class);

    Long pending = jdbc.queryForObject("""
            SELECT count(*) FROM reminder_outbox
            WHERE invoice_id = ? AND delivered_at IS NULL
            """, Long.class, invoice);
    assertThat(pending).isEqualTo(1L);

    RecordedRequest failedAttempt =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);
    assertThat(failedAttempt).isNotNull();
    assertThat(failedAttempt.getHeader(
            "Idempotency-Key"))
            .isEqualTo(
                    "invoice:" + invoice + ":first-reminder");
}
```

**Tại sao scenario xác định?** Fake provider trả 503 **theo test setup**, không dựa vào Internet đang chập chờn. Transaction/marker nằm trên PostgreSQL thật và exception đi qua `RestClient` thật; test kiểm tra kết quả DB sau khi request thất bại.

Lưu ý rằng 503 không đủ để kết luận provider **chưa tạo effect**. Một gateway có thể thực thi thao tác rồi trả 503 do lỗi sau khi ghi, hoặc response trung gian bị mất. Nếu muốn kiểm tra “không gửi hai email dù retry”, cần **fake có business-effect ledger**, không chỉ MockWebServer với danh sách response.

### 14.2. Retry cùng key sau lỗi không rõ

Một test fault recovery với dispatcher minh họa:

```java
@Test
void retriesUseSameHttpKeyAndEventuallyMarkDelivered()
        throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(30), "OPEN");
    enqueuer.enqueueDue(tenant);

    fakeProvider.enqueue(
            new MockResponse().setResponseCode(503));
    fakeProvider.enqueue(
            new MockResponse().setResponseCode(202));

    assertThatThrownBy(() ->
            dispatcher.dispatchOne(invoice))
            .isInstanceOf(RestClientResponseException.class);

    assertThat(dispatcher.dispatchOne(invoice)).isTrue();

    RecordedRequest first =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);
    RecordedRequest second =
            fakeProvider.takeRequest(3, TimeUnit.SECONDS);

    assertThat(first).isNotNull();
    assertThat(second).isNotNull();
    assertThat(second.getHeader("Idempotency-Key"))
            .isEqualTo(first.getHeader("Idempotency-Key"));
    assertThat(second.getBody().readUtf8())
            .isEqualTo(first.getBody().readUtf8());

    assertThat(dispatcher.dispatchOne(invoice)).isFalse();
}
```

Đoạn này giả định HTTP client **không có retry tự động** đối với status 503; nếu ứng dụng production có retry filter/SDK, số attempts quan sát có thể khác và test phải match **policy retry thực**. Giá trị chính là cùng business key/payload qua attempts, và DB marker chỉ cập nhật sau một response được chấp nhận.

**Không kết luận “logical effect = 1” chỉ từ hai requests có cùng key.** Điều đó đòi provider thực sự hỗ trợ idempotency; cần test fake có dedup semantics và/hoặc provider sandbox contract.

### 14.3. Fake provider có effect ledger để bắt duplicate thật

Một HTTP fake có thể lưu:

```java
Set<String> acceptedKeys =
        java.util.concurrent.ConcurrentHashMap.newKeySet();
AtomicInteger logicalEffects = new AtomicInteger();

// Bên trong HTTP fake handler/Dispatcher:
String key = request.getHeader("Idempotency-Key");
if (acceptedKeys.add(key)) {
    logicalEffects.incrementAndGet();
}
// Có thể trả 503 ở attempt đầu, 202 ở attempt sau.
```

Đây là **snippet mô tả handler** (không phải một phương thức JUnit hoàn chỉnh). Test phải đợi/ghi nhận **cả hai HTTP attempts thực sự tới handler**, rồi assert `logicalEffects == 1`. Nếu kiểm tra effect count ngay sau khi request thứ hai mới được schedule, một duplicate xảy ra muộn có thể chưa kịp được quan sát.

Một provider fake tốt còn so **payload/hash** của cùng key: cùng key với payload khác phải bị báo conflict theo contract, không tự coi hai operations mâu thuẫn là tương đương.

### 14.4. Fault injection có vị trí, không chỉ có status code

| Điểm lỗi | Cách tạo xác định | Oracle |
| --- | --- | --- |
| Trước request HTTP | Fake adapter/transport trả connection error có kiểm soát | Không mark delivered; error được phân loại. |
| Sau provider effect, trước response | Fake effect ledger ghi nhận rồi trả 503/đóng response | Retry cùng key, một logical effect nếu provider hỗ trợ. |
| Sau response 202, trước DB marker | Test fault hook ở dispatcher trước UPDATE | Outbox còn pending; recovery không phát effect trùng. |
| SQL insert outbox lỗi | Fixture/constraint failure trong transaction | Transaction rollback đúng; không tạo một phần. |
| Consumer chậm | Gate/latch trước commit projection | Bounded await chưa đạt cho đến release; sau release hội tụ. |
| DLT/terminal error | Poison payload/schema có chủ đích | Error state/record rõ; fail-fast không chờ vô ích. |

Test fault injection phải có chủ sở hữu hook/scope rõ, giải phóng gate ở `finally` và không biến production behavior thành code phụ thuộc tests. Không kill container một cách ngẫu nhiên rồi gọi kết quả 503 “đủ giống production”.

## 15. Giữ transaction thực nhưng kiểm soát điểm commit

Một trong những nguồn false positive lớn nhất là test JUnit dùng `@Transactional` rồi nhìn thấy uncommitted state từ chính connection đó.

### 15.1. Transaction test không tương đương transaction service

```java
@Transactional
@Test
void riskyTest() {
    enqueuer.enqueueDue(tenantId);
    // Có thể thấy outbox row qua cùng transaction,
    // dù transaction sẽ rollback khi test kết thúc.
}
```

Nếu `enqueueDue` tham gia test-managed transaction, method return **không đồng nghĩa với commit**. Worker ở thread khác có thể không thấy row; Kafka/HTTP side effects không rollback cùng DB. Kết quả test thay đổi theo transaction topology so với production.

### 15.2. Kiểm tra committed visibility

Thay vì bọc JUnit method trong transaction:

1. Chèn fixture qua JDBC connection/transaction đã commit.
2. Gọi service bean qua Spring proxy, để `@Transactional` tự commit.
3. Sau method return, dùng query mới đọc outbox.
4. Chạy dispatcher/consumer ở boundary riêng, có điều kiện chờ nếu async.
5. Dọn dữ liệu đã commit bằng teardown sở hữu IDs; đừng trông chờ rollback mặc định.

### 15.3. Kiểm thử rollback không được dựa vào outer test rollback

Ví dụ muốn chứng minh insert invoice và insert outbox **atomic**:

```text
BEGIN transaction của production service
  INSERT invoice
  INSERT outbox -> lỗi constraint giả lập
ROLLBACK

Assertion bằng connection mới:
  invoice không tồn tại
  outbox không tồn tại
```

Nếu test method bọc cả flow trong rollback mặc định, test có thể xanh **ngay cả khi service insert invoice ở một transaction độc lập commit sai**; phải fault-inject tại ranh giới service thật và quan sát committed state sau failure.

Đối với PostgreSQL, có thể dùng migration/fixture constraint để ép lỗi tại bước thứ hai hoặc một test-only fault hook được chèn **đúng sau DB write thứ nhất**. Không tự tạo mock repository rồi nói rằng đã kiểm chứng transaction rollback thật.

### 15.4. Thời gian commit và timestamp

`created_at = Clock.instant()` trong ví dụ là **business timestamp được ghi theo service**, không nhất thiết chính là thời điểm PostgreSQL commit. `now()` trong PostgreSQL phản ánh transaction start, còn `clock_timestamp()` phản ánh wall clock thực tại thời điểm gọi; hai khái niệm khác nhau.

Nếu hợp đồng đòi “event phải được giao sau commit”, kiểm tra **visibility/after-commit callback/outbox** chứ không suy từ việc `created_at` bằng trước/sau một mốc milliseconds. Timestamp không phải lock/transaction barrier.

## 16. Chờ kết quả bất đồng bộ mà không đoán thời gian

Đối với Kafka/SSE/async jobs, việc Kafka consumer xử lý xong ngay tại một mốc `Thread.sleep(200)` không được bảo đảm. Functional integration test phải dựa trên **predicate trạng thái**:

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await("reminder projection for " + invoiceId)
        .atMost(Duration.ofSeconds(20))
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            List<ReminderProjection> actual =
                    projectionRepository.findByInvoice(invoiceId);
            assertThat(actual)
                    .containsExactly(expectedProjection);
        });
```

Snippet giả định `ReminderProjection`/`projectionRepository` là components thực đã được thiết kế cho một read model; không phải phần của schema outbox tối giản ở mục 7. Nếu read model dùng PostgreSQL, query phải quan sát **dữ liệu đã commit** qua transaction phù hợp, không giữ một snapshot/cache cũ trong toàn bộ vòng polling.

**Đặt điều kiện cụ thể:** đúng invoice ID/tenant, status, version, payload/checksum, cardinality, không chỉ `count() > 0`. Một row cũ từ test khác không thể làm predicate pass.

### 16.1. Awaitility chỉ giúp xác định kết luận, không làm hệ thống chạy nhanh

Nếu consumer đúng nhưng mất 700 ms để xử lý, await sẽ kết thúc sau khi điều kiện đạt thay vì ngủ cứng 5 giây. Nếu Kafka broker hỏng, await sẽ timeout và test thất bại **có giới hạn**.

Tuy nhiên, một test pass với `atMost(20s)` **không chứng minh** p99 production latency dưới 20 giây. Cần performance/telemetry test với nhiều mẫu và tải đại diện cho SLO.

### 16.2. Tránh `ignoreExceptions()` quá rộng

Nếu query projection ném `BadSqlGrammarException` vì migration sai, đó **không phải** “eventual consistency cần chờ thêm”. Nếu test cấu hình Awaitility bỏ qua mọi exception, nó sẽ che lỗi SQL/permission rồi chỉ timeout sau 20 giây.

Nên phân loại:

- **Transient theo hợp đồng:** projection chưa có, version thấp, job PENDING.
- **Terminal:** job FAILED_PERMANENTLY, poison message đã được đưa vào DLT.
- **Infrastructure/config error:** SQL sai, topic chưa tạo, credentials bị từ chối, port endpoint sai.

Với terminal state có bằng chứng, dùng fail-fast condition (nếu Awaitility version hỗ trợ); với SQL/config error, để exception nổi lên ngay trừ khi có retry policy rõ.

### 16.3. Positive liveness không chứng minh safety vĩnh viễn

Một predicate `projection.status == 'PAID'` đúng ở lần poll thứ ba không có nghĩa event stale sẽ không ghi đè trạng thái về `NEW` ở lần poll thứ tư. Khi cần chứng minh không hồi quy version:

1. Dùng test điều khiển **thứ tự xử lý** event v2 rồi v1.
2. Đợi cả hai deliveries/attempts thực sự hoàn thành.
3. Assert final projection giữ version cao nhất.
4. Kết hợp DB version guard/invariant, không chỉ quan sát trạng thái trong một cửa sổ ngắn.

**Safety** và **liveness** là hai tính chất khác nhau; await success là một quan sát hữu hạn của liveness, không tự bảo đảm safety mọi lịch chạy.

## 17. Messaging: giữ Kafka broker và consumer thật, kiểm soát fixture/đích quan sát

Một hệ thống có thể có:

```mermaid
flowchart LR
    DB[("PostgreSQL + outbox")] --> PUB["Outbox publisher"]
    PUB --> K[("Kafka Testcontainers")]
    K --> CON["Spring @KafkaListener"]
    CON --> PROJ[("Projection DB")]
    PROJ --> ASSERT["JUnit/Awaitility query committed state"]
```

Khi muốn kiểm chứng **serializer, topic, consumer group, offset và transaction propagation**, không nên mock `KafkaTemplate` rồi đòi khẳng định event có thể tới consumer thật. Dùng Kafka Testcontainers cho một số đường đi quan trọng, trong khi vẫn kiểm soát:

- IDs invoice/event/tenant của fixture.
- Schema event và expected payload.
- Topic/group thuộc test run hoặc class khi kiến trúc cho phép.
- Consumer readiness trước publish, hoặc policy offset reset có chủ đích.
- Điểm phát event (chủ động gọi publisher sau DB commit).
- Predicate projection đã commit, deadline và logs khi timeout.

### 17.1. Testcontainers Kafka – ví dụ cấu hình

Với Testcontainers version hỗ trợ `org.testcontainers.kafka.KafkaContainer`:

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.junit.jupiter.Container;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@Container
static final KafkaContainer kafka = new KafkaContainer(
        DockerImageName.parse(
                "apache/kafka-native:3.8.0"));

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
}
```

Đây là **phần cấu hình minh họa cho một test class Kafka riêng**, không được dán thêm một `@DynamicPropertySource` cùng tên vào class PostgreSQL hiện có mà không ghép đúng cấu hình/lifecycle. Image/API và modules phụ thuộc version Testcontainers được dự án pin. Đừng dùng image `latest` khiến CI thay đổi ngầm.

### 17.2. Điều kiện readiness trước khi gửi message

Một nhóm Kafka mới có thể chưa được assign partitions khi test publish. Nếu cấu hình consumer `auto-offset-reset=latest` và chưa có committed offset, một event phát trước assignment có thể không được tiêu thụ. Cách kiểm soát:

- Khởi tạo topic trước khi gửi, hoặc để Spring KafkaAdmin quản lý topic đúng config test.
- Dùng group ID khác với tests khác, kiểm soát offset policy; với group mới, `earliest` có thể cần thiết.
- Nếu mục tiêu là live event delivery sau consumer ready, chờ listener container có assignment bằng test helper/probe, **sau đó** publish.
- Không trộn nhiều tests với group/topic shared và cùng fixed IDs.
- Dùng cùng aggregate key theo schema khi business yêu cầu per-aggregate ordering; không suy có global order giữa nhiều partitions.

**Đừng tự tạo một test điều kiện sai:** publish trước khi listener sẵn sàng rồi assert consumer nhất định không nhận event. Consumer có thể sẵn sàng rất nhanh và nhận hợp lệ. Muốn kiểm thử trạng thái “chưa xử lý”, cần gate/tạm dừng listener có chủ đích.

### 17.3. Kafka at-least-once và câu hỏi “lặp lại”

Một event có thể được giao lại khi consumer commit DB thành công nhưng offset chưa commit. Test nên cố ý gửi cùng `eventId` hai lần và kiểm tra dedup/unique business key ở projection, không chỉ đếm `@KafkaListener` gọi một lần.

```text
Given eventId=E, invoiceId=I, version=1
When producer gửi E hai lần qua Kafka test broker
Then consumer process cả deliveries theo test probe/offset evidence
And projection có đúng một logical effect cho E/I
```

**Cẩn thận:** gửi hai records rồi assert projection có một row ngay **không chứng minh** record thứ hai đã được xử lý. Cần đợi listener probe/processed-attempt metric hoặc hoàn tất offset tương ứng trước khi chốt assertion safety.

### 17.4. Test dữ liệu đã commit, không test cache của một transaction

Nếu consumer chạy ở thread khác, outbox row phải đã được commit trước khi publisher đọc; projection update cũng phải commit trước khi query quan sát. Spring test-managed `@Transactional` có thể giữ dữ liệu chưa commit và làm consumer “không bao giờ thấy event”. Hãy để production service tự quản lý transaction và đọc từ kết nối độc lập.

## 18. Virtual time: dùng đúng với reactive pipeline, không thay network thật

Một test có logic `Mono.delay`/`Flux.interval`/backoff scheduler có thể chạy lâu nếu dùng real wall time, nhưng Reactor cung cấp virtual scheduler khi operator dùng schedulers được virtualize.

### 18.1. Reactor `StepVerifier.withVirtualTime`

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void reactiveDelayCanBeVerifiedWithVirtualTime() {
    StepVerifier.withVirtualTime(() ->
            Mono.just("reminder-due")
                    .delayElement(Duration.ofHours(2)))
            .expectSubscription()
            .expectNoEvent(Duration.ofMinutes(119))
            .thenAwait(Duration.ofMinutes(1))
            .expectNext("reminder-due")
            .verifyComplete();
}
```

**Lưu ý quan trọng:** publisher được tạo **bên trong supplier** của `withVirtualTime`. Nếu `Mono.delay`/`Flux.interval` đã được tạo từ trước và giữ scheduler thực, virtual time có thể không thay được scheduler đó, khiến test chờ real time hoặc cho kết luận sai. Reactor version/operator/cách khởi tạo schedulers cần được kiểm tra khi dùng virtual time.

### 18.2. Virtual time và real integration khác nhau

| Boundary | Có thể điều khiển bằng virtual time? | Cần cách kiểm tra khác |
| --- | --- | --- |
| `Mono.delay` trên scheduler được virtualize | Có | StepVerifier/virtual scheduler. |
| Retry/backoff thuần Reactor | Có nếu pipeline scheduler được virtualize | Test attempts/error order. |
| `Clock.instant()` business code | Dùng fake Clock, không tự theo Reactor virtual time | Inject Clock/advance có kiểm soát. |
| PostgreSQL `now()` | Không | Truyền fixed Instant, điều chỉnh fixture/DB clock semantics. |
| Kafka broker/consumer process thật | Không | Testcontainers + await trạng thái/event. |
| HTTP provider socket/timeout thật | Không tự động | Fake HTTP server/fault proxy + bounded real timeout. |
| Spring `@Scheduled` trên scheduler production | Không tự được Reactor virtualize | Test scheduler/Clock/TaskScheduler phù hợp. |

Đừng “tăng virtual clock hai giờ” rồi kỳ vọng Kafka, PostgreSQL hay HTTP request đang chạy ngoài JVM tự hoàn tất. **Virtual time chỉ kiểm soát schedulers mà test thật sự thay thế**, không phải mọi subsystem có khái niệm thời gian.

### 18.3. `expectNoEvent` không phải chứng cứ hệ thống phân tán không phát event

Trong một pure Reactor pipeline, `expectNoEvent` trước mốc delay giúp kiểm tra phát tín hiệu đúng lịch virtual scheduler. Khi ứng dụng thực phát Kafka event trên thread khác, `expectNoEvent` không tự chứng minh broker không có record nếu publisher không được nối vào pipeline đang test.

Test “không phát notification trước hạn” nên kiểm tra **PostgreSQL outbox không có row** khi `Clock` ở trước deadline (như mục 11), và nếu có scheduler thực thì kiểm tra đường publish ở ranh giới tương ứng. Đừng lấy absence trong một stream giả làm chứng cứ business no-send.

## 19. Timezone, DST, precision và leap: những case dễ bị bỏ qua

### 19.1. Mốc tuyệt đối khác ngày giờ địa phương

Ví dụ yêu cầu “nhắc hóa đơn lúc 09:00 theo giờ TP.HCM”. Code nên xác định:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate date = LocalDate.of(2026, 1, 2);
Instant reminderAt = date
        .atTime(9, 0)
        .atZone(businessZone)
        .toInstant();
```

Test cần biết reminderAt là `Instant` nào và so theo business zone, không phụ thuộc `ZoneId.systemDefault()` của laptop/CI. Nếu ứng dụng phục vụ nhiều tenant ở nhiều timezone, mỗi tenant phải có vùng giờ được lưu/kiểm soát, không tự dùng timezone server.

### 19.2. DST: một giờ có thể không tồn tại hoặc lặp lại

Ở một số vùng như `America/New_York`, khi chuyển sang daylight saving time, một giờ local có thể **không tồn tại**; khi quay lại standard time, một khoảng giờ có thể có **hai offsets**.

Test nên có:

- Mốc ngay trước/sau lần chuyển DST.
- Local time nằm trong gap/overlap theo `ZoneRules` của timezone.
- Quy tắc khi local time không tồn tại: chuyển sang giờ hợp lệ kế tiếp, từ chối lịch, hay quy định nghiệp vụ khác.
- Quy tắc khi local time xuất hiện hai lần: chọn offset trước/sau hoặc chạy tác vụ một lần theo business date.

Ví dụ biểu diễn lịch:

```java
ZoneId zone = ZoneId.of("America/New_York");
LocalDate date = LocalDate.of(2026, 3, 8);
LocalDateTime twoThirty =
        date.atTime(2, 30); // Giờ local rơi vào DST gap

List<ZoneOffset> validOffsets = zone
        .getRules()
        .getValidOffsets(twoThirty);

assertThat(validOffsets).isEmpty();
```

Đây là test đối với timezone rules của JDK/tzdata hiện có; nếu hệ thống cần kết quả lịch lịch sử tuyệt đối ổn định giữa các JDK khác tzdata, hãy pin runtime/tzdata version phù hợp và ghi rõ scope. Không trộn fixture `LocalDateTime` không có zone với `Instant` rồi gọi kết quả là lỗi Kafka timing.

### 19.3. Timestamp database có độ chính xác khác Java

`Instant` có nanosecond resolution về mặt kiểu dữ liệu; PostgreSQL `TIMESTAMPTZ` thường lưu đến microsecond. Các mốc:

```text
2026-01-02T12:00:00.000000000Z
2026-01-02T12:00:00.000000001Z
2026-01-02T12:00:00.000001000Z
```

có thể bị làm tròn/cắt theo DB/driver. Khi test đúng deadline, tạo fixture ở precision được hợp đồng hỗ trợ; nếu cần so xấp xỉ, xác định tolerance rõ (ví dụ cùng microsecond), không dùng `isCloseTo(..., within(10 seconds))` vô căn cứ khiến lọt lỗi “gửi sớm 9 giây”.

### 19.4. `System.nanoTime` để đo khoảng, `Instant` để biểu diễn mốc

`Instant.now()`/`Clock.instant()` là wall time, có thể bị hệ thống/NTP điều chỉnh. Đo elapsed trong cùng JVM nên dùng monotonic source như:

```java
long startedNanos = System.nanoTime();
// call under test
Duration elapsed = Duration.ofNanos(
        System.nanoTime() - startedNanos);
```

Không dùng elapsed measurement này làm điều kiện chính xác tới vài milliseconds trong functional CI. Với SLO, đo phân phối nhiều samples và tách startup/warmup khỏi operation latency; với cross-service durations, cần xử lý clock skew giữa hosts/tracing.

## 20. Randomness, seed và uniqueness: hai nhu cầu trái chiều

### 20.1. Seed cố định khi cần tái hiện dữ liệu ngẫu nhiên

Ví dụ property-based generator hoặc fuzzer:

```java
long seed = 0x5EED_2026L;
java.util.Random random =
        new java.util.Random(seed);
int count = random.nextInt(500);

// In seed khi scenario thất bại để replay.
```

Seed cố định giúp tái tạo **input sequence** trong cùng thuật toán/runtime, nhưng không tự kiểm soát thread scheduling, HTTP, DB commit order hoặc random state của thư viện khác. Property-testing framework có thể có shrinking/seed reporting riêng; hãy dùng cách replay do framework cung cấp.

### 20.2. Không dùng ID cố định cho resources dùng chung

```java
UUID invoiceId = UUID.fromString(
        "00000000-0000-0000-0000-000000000001");
```

Nếu mọi test sử dụng cùng invoiceId trong shared DB/tenant, chúng có thể tranh nhau, bị duplicate key, hoặc pass nhờ outbox cũ. Đối với integration test có side effects/committed fixtures, dùng `UUID.randomUUID()` cho **identity tài nguyên**, rồi lấy chính ID đó làm expected value.

### 20.3. Cách kết hợp seed và isolation

Chọn seed ổn định để tái tạo **payload, enum, amount, thứ tự thao tác** khi cần; đồng thời chọn namespace/test-run ID riêng cho tài nguyên bên ngoài:

```text
seed: 20260102
dataset: amounts/statuses từ seed -> replay được
runId: ngẫu nhiên mỗi CI run
invoiceId: UUID riêng theo test
eventId: UUID riêng theo business event
expected: amount/status đúng theo seed, identity đúng ID đã cấp
```

Không ghi một seed có thể tái tạo được rồi cho phép tài nguyên cloud sandbox bị trùng key giữa hai pipelines. Seed là công cụ chẩn đoán input, namespace là công cụ cô lập state; chúng có mục tiêu khác nhau.

### 20.4. Bất định có chủ đích cũng cần test

Một hệ thống phân tán có thể nhận hai events theo hai thứ tự. Kiểm thử nên thay đổi thứ tự có chủ đích:

```text
Test 1: event v1 -> event v2, expect state v2.
Test 2: event v2 -> event v1, expect state v2.
Test 3: event v2 -> event v2 duplicate, expect one effect.
```

Mục tiêu không phải cố bắt toàn bộ lịch chạy ngẫu nhiên; là kiểm tra **các hoán vị có ý nghĩa nghiệp vụ** và invariant chung. Với business rule có thứ tự bắt buộc, test phải xác minh order chứ không “sort dữ liệu để luôn pass”.

## 21. Isolation: fixture, container, context và test order

Một test có Clock cố định nhưng vẫn flaky nếu dùng chung database, consumer group hoặc HTTP request queue không có ownership rõ.

### 21.1. Chiến lược cô lập từ hẹp đến rộng

| Cấp cô lập | Cơ chế | Phù hợp khi | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Business identity | Tenant ID/invoice ID/event ID riêng mỗi test | Các tables dùng chung, queries có filter đúng | Không pass nhờ row khác; cleanup theo ID. |
| Database schema | Schema riêng cho class/run | Nhiều tests thao tác các bảng cùng tên | Migration/search_path/datasource nhất quán. |
| Database/container | PostgreSQLContainer riêng cho class/suite | Cần isolation mạnh hoặc test tác động schema | Chi phí startup, context lifecycle. |
| Broker | Topic/group riêng hoặc Kafka container riêng | Test offsets/delivery/poison event | Không đọc events cũ hoặc tranh consumer group. |
| HTTP provider | MockWebServer riêng mỗi method hoặc có request journal baseline | Test retry/fault và headers/body | Không lẫn response queue/requests giữa tests. |
| Cloud sandbox | Bucket/prefix/credentials riêng cho run | Provider-specific contract checks | Cleanup không đụng production/shared prefix. |

**Có Testcontainers không đồng nghĩa dữ liệu luôn sạch:** `static @Container` được chia sẻ giữa test methods; mỗi method vẫn phải tạo IDs mới và cleanup. Nếu dùng container reuse giữa các lần chạy, state có thể còn lại lâu hơn. Không coi một lần pass sau khi Docker vừa khởi động là bằng chứng test không phụ thuộc state.

### 21.2. Cô lập event time và fixture time

Một hệ thống có hai nhóm thời gian:

- **Fixture timestamp:** `due_at`, `created_at`, `expires_at`, `updated_at` — dữ liệu test cấp vào.
- **Observation/poll time:** lúc test query projection, timeout của HTTP client, Kafka offset, Docker readiness.

Mốc fixture có thể fixed, nhưng deadline chờ async vẫn phải dùng **real elapsed time** có giới hạn. Nếu mock cả scheduler của Awaitility bằng fake Clock của service, bạn có thể làm timeout không bao giờ kết thúc hoặc khiến test không xử lý thật.

### 21.3. Spring context cache và Clock bean

Spring TestContext cache context theo cấu hình. Nếu class A có test-specific Clock mutable hoặc HTTP endpoint đã shutdown, class B có thể dùng context cũ nếu cùng key cấu hình:

- Prefer immutable `Clock.fixed` trong context.
- Tách test configuration/`@Import`/profiles theo đúng scope.
- Nếu container bị stop trước khi cache context hết vòng đời, chọn shared container sống đủ lâu hoặc `@DirtiesContext` đúng lúc; không lạm dụng mỗi method.
- Nếu dùng mutable test clock, reset/isolated context trước mỗi method và kiểm soát parallelism.
- Không đặt `Clock` test vào một static singleton global được nhiều test suites cùng thay đổi.

### 21.4. Test teardown phải đợi background work ngừng

Nếu JUnit xóa invoice ngay khi method kết thúc trong lúc Kafka consumer đang xử lý cùng ID, consumer có thể bị foreign-key error hoặc tạo late event cho test sau. Với async scenario:

1. Dùng unique correlation/tenant/partition namespace.
2. Đợi workflow về terminal state hoặc stop listener/worker có chủ đích.
3. Xác nhận không còn tasks sở hữu fixture đó nếu cleanup cần.
4. Xóa child rows trước parent rows trong DB.
5. Không `TRUNCATE` shared tables khi tests khác còn chạy.

Nếu cleanup thất bại, không `catch(Exception ignored)` rồi báo test thành công; teardown failure có thể làm suite đỏ ở testcase sau một cách khó hiểu.

## 22. Kiểm chứng **chính tính lặp lại** thay vì chỉ chạy một lần

Một lần pass chưa chứng minh test ổn định. Muốn đánh giá độ lặp lại, cần chạy cùng scenario có chủ đích qua nhiều iterations, theo dõi failures và phân biệt data contamination với bug concurrency thật.

### 22.1. `@RepeatedTest` và điều kiện dùng đúng

JUnit Jupiter hỗ trợ:

```java
import org.junit.jupiter.api.RepeatedTest;

@RepeatedTest(20)
void repeatedEnqueueKeepsOneRowPerNewInvoice() {
    UUID tenant = UUID.randomUUID();
    UUID invoice = insertInvoice(
            tenant, FROZEN.minusSeconds(1), "OPEN");

    assertThat(enqueuer.enqueueDue(tenant)).isEqualTo(1);
    assertThat(enqueuer.enqueueDue(tenant)).isZero();

    Long rows = jdbc.queryForObject("""
            SELECT count(*) FROM reminder_outbox
            WHERE invoice_id = ?
            """, Long.class, invoice);
    assertThat(rows).isEqualTo(1L);
}
```

`@AfterEach` ở harness chạy sau mỗi repetition và dọn đúng ID đã tạo, nên test không đòi “mỗi lần lặp database phải trống hoàn toàn”. Giữ `@Execution(SAME_THREAD)` nếu dùng shared HTTP server/clock hoặc fixture list mutable; nếu chạy parallel repetitions, phải thay cấu trúc fixture tracking bằng thread-safe isolation riêng.

**Đừng lạm dụng 20 repetitions trên mọi PR test nếu chi phí lớn.** Có thể chọn một bài đại diện trong merge gate, test sâu hơn ở nightly pipeline. Nếu test fail 1/20, vẫn là failure cần điều tra, không xóa iteration thua rồi lấy 19 pass làm bằng chứng đã ổn.

### 22.2. Chạy đảo thứ tự test, môi trường sạch và môi trường bẩn có chủ đích

Các kiểu kiểm tra bổ sung:

1. Chạy một test riêng lẻ.
2. Chạy cả class theo thứ tự bình thường.
3. Chạy cả suite theo thứ tự được shuffle hoặc thứ tự khác.
4. Chạy lại trong một JVM/context đã warm.
5. Chạy trong CI từ container/database mới.
6. Chạy test parallel mode khi thực tế CI có dùng và tài nguyên đã được cô lập.

Nếu chỉ chạy riêng test A thì xanh nhưng chạy sau B thì đỏ, đừng tăng timeout ngay; điều tra DB rows, HTTP queue, Clock mutable, static caches, Kafka offsets và background threads còn sống.

### 22.3. Phân tích fail rate đúng cách

Giả sử test pass 99/100 lần. Điều đó chứng minh **có ít nhất một tình huống failure** trong 100 lần, không chứng minh “đạt 99% độ tin cậy” cho production. Failure có thể là test harness bug hoặc product race hiếm, cần xem stack trace/correlation/event sequence.

Tỷ lệ pass nhiều lần có ích để phát hiện flakiness trong một môi trường, nhưng không thay được **test oracle mạnh**: một test mock toàn bộ repository có thể pass 1000/1000 mà vẫn không phát hiện migration sai.

### 22.4. “Deterministic verdict” không đồng nghĩa kết quả từng run trùng từng byte

Hai CI runs có thể:

```text
Run A: invoiceId=2f..., postgresPort=55412, duration=1.2s
Run B: invoiceId=89..., postgresPort=55908, duration=1.8s
```

nhưng cùng kết luận:

```text
2 invoices eligible -> 2 outbox records
same invoice enqueued twice -> only 1 outbox record
HTTP POST -> correct path/header/JSON
error 503 -> marker remains pending
```

Đó là một kiểu lặp lại **theo hợp đồng**, có ý nghĩa hơn việc cố ép port/UUID/duration cố định.

## 23. Kiểm chứng test đủ nhạy với lỗi thật

Đây là phần dễ bị quên khi nhóm đã làm suite “xanh liên tục”: cần chứng minh nếu **lỗi thuộc phạm vi** xuất hiện, bài test sẽ **đỏ**.

### 23.1. Ma trận lỗi giả định và test nào phải bắt

| Lỗi đưa vào có chủ đích | Test cần đỏ | Tại sao |
| --- | --- | --- |
| `due_at <= ?` đổi thành `due_at < ?` | Test boundary ở mục 11 | Invoice đúng deadline bị bỏ qua. |
| Bỏ `status='OPEN'` | Test OPEN/PAID | Invoice PAID bị gửi reminder sai. |
| Bỏ `tenant_id=?` | Test multi-tenant | Service enqueue invoices tenant khác. |
| Bỏ unique `dedupe_key`/thay key ngẫu nhiên | Test repeated/concurrent enqueue | Xuất hiện hai outbox rows. |
| Bỏ `@Transactional` ở workflow nhiều writes | Rollback/failure injection test | Một phần DB writes commit khi phần khác lỗi. |
| Bỏ `Idempotency-Key` header | HTTP request journal test | Header thiếu. |
| Đổi JSON `invoiceId` sang `id` | HTTP JSON assertion | Consumer/provider contract bị phá. |
| Mark delivered **trước** khi gọi HTTP | Test provider 503 | Marker sẽ sai `delivered_at NOT NULL`. |
| Đổi topic/group/serializer Kafka | Kafka Testcontainers flow | Consumer không nhận hoặc parse event sai. |
| Đọc projection từ bảng source thay vì read model | API/read model integration test | Không phát hiện projection lag/mapping. |
| Bỏ timeout ở một call đang chờ lock/network | Fault-injection deadline test | Suite treo hoặc vượt ngân sách bảo vệ. |

Đây không phải đề nghị sửa production code bừa bãi. Có thể kiểm tra bằng mutation testing trên branch/test sandbox hoặc reasoning theo “mutant”: **nếu thay dòng này thành lỗi X, assertion nào đỏ?** Khi không trả lời được, test chưa đủ mạnh ở boundary đó.

### 23.2. Hai mẫu kiểm chứng ngược

**Positive control:** data hợp lệ, provider trả 202, DB committed; test phải pass.

**Negative control:** cùng scenario nhưng provider trả 503 hoặc SQL có lỗi hợp đồng; test phải fail **đúng assertion/exception** (hoặc xác nhận một fallback được phép), không vô tình pass.

Ví dụ một test chỉ check:

```java
assertThat(dispatcher).isNotNull();
```

sẽ pass ngay cả khi client gửi URL sai, provider 503 hoặc bảng outbox không tồn tại. Thay bằng request journal + DB marker assertions ở mục 13–14.

### 23.3. Tránh “sửa” test bằng cách nới oracle quá mức

Nếu test thường đỏ vì thứ tự kết quả không ổn định, có hai trường hợp:

- **Order không nằm trong contract:** dùng `containsExactlyInAnyOrder` hoặc sắp xếp kết quả theo business key.
- **Order là contract:** ví dụ versioned event theo aggregate, không được bỏ kiểm tra thứ tự chỉ để test xanh; sửa publisher/consumer/partitioning hoặc test harness theo đúng semantics.

Nếu test đỏ vì mốc deadline chênh millisecond:

- Kiểm tra timezone/precision/truncation thực, rồi xác định tolerance hợp đồng.
- Không tăng tolerance từ 1 ms lên 1 phút nếu điều đó cho phép gửi reminder sớm 59 giây trái nghiệp vụ.

**Kết luận:** tính lặp lại không được mua bằng cách giảm độ nhạy đến mức bug thật cũng pass.

## 24. Chiến lược CI: nhanh, kiểm soát được và giữ bằng chứng

Một CI pipeline có thể chia:

| Lớp | Chạy khi nào | Mục tiêu chính | Ranh giới |
| --- | --- | --- | --- |
| Unit + pure time tests | Mọi PR | Logic deadline/DST/seed/rounding | Clock giả, không DB. |
| PostgreSQL integration | Mọi PR | Migrations, SQL, transaction, unique/concurrent | PostgreSQL Testcontainers. |
| HTTP adapter integration | Mọi PR | JSON/headers/path/status/retry policy | RestClient thật + HTTP fake. |
| Kafka/async integration | PR quan trọng hoặc suite phù hợp | Broker/consumer/schema/offset/DB commit | Kafka + DB Testcontainers, bounded await. |
| Full API orchestration | PR theo phạm vi | Security/filter, serialization, DB, downstream stub | `@SpringBootTest` + HTTP app thực khi cần. |
| Cloud/provider contract | Scheduled/release gate | IAM/KMS/real provider idempotency/sandbox | Account test riêng; secret/resource controls. |
| Load/chaos/soak | Nightly/release/performance | Tail latency, outage, leak, saturation | Tải/môi trường đại diện, telemetry. |

### 24.1. Pin phiên bản để hạn chế biến thiên môi trường

- Khóa/bảo trì versions PostgreSQL/Kafka/MinIO images đã được CI xác nhận, thay vì dùng `latest` ngẫu nhiên.
- Dùng BOM/dependency lock phù hợp cho Spring Boot, Testcontainers, JDBC driver, Jackson, Awaitility.
- Cố định JDK major, locale/timezone theo nhu cầu; khi tests nhạy tzdata, ghi version môi trường.
- Dùng dynamic host/port từ Testcontainers, không hardcode những giá trị có thể va chạm giữa CI jobs.
- Kiểm soát migrations; nếu test chạy schema “gần giống” production nhưng tạo tay bỏ constraints, sẽ đánh mất fidelity.

### 24.2. Readiness khác `sleep`

Nếu container đã khởi động process nhưng database/broker chưa ready, test có thể fail connection refused. Testcontainers wait strategy và Spring context initialization có thể giúp chờ **service readiness** theo API/health check, thay vì `Thread.sleep(3000)` sau Docker start.

**Đừng chỉ dựa vào port TCP mở:** một broker Kafka có thể nhận socket nhưng topic/consumer group chưa sẵn sàng; một database có thể mở port nhưng migration chưa chạy. Readiness phải gắn với hành động mà test thực sự cần.

### 24.3. Timeout phân tầng

| Giới hạn | Ví dụ | Tại sao |
| --- | --- | --- |
| Database lock/statement timeout | 1–5 s theo scenario | Không để JDBC chờ mãi khi test sai. |
| HTTP connect/read/attempt timeout | Một ngân sách nhỏ có căn cứ | Không để client treo vì stub không trả response. |
| Awaitility `atMost` | 10–20 s với async test | Predicate phải đạt trong ngân sách CI. |
| `Future#get`/latch timeout | Lớn hơn đoạn công việc cụ thể | Chặn deadlock trong test harness. |
| JUnit `@Timeout`/CI task timeout | Bao ngoài các giới hạn dưới | Dừng test/job nếu harness mắc kẹt. |

Các giá trị là **ví dụ**, không phải SLO production. Tránh đặt JUnit timeout 3 giây trong khi Docker container cold start thường lâu hơn hoặc worker có `atMost(20s)`; cấu hình tầng timeout phải nhất quán.

### 24.4. Test CI xanh nhưng không chạy bài nào

Một số build tools lọc `*Test` nhưng không chạy `*IT`, hoặc profile integration tests không được bật. Build pass với **0 tests executed** không phải bằng chứng lặp lại hay phát hiện bug. Theo dõi JUnit XML/test summary, số lượng test, tags/tasks và CI artifacts; nếu suite integration quan trọng bị skip, merge gate phải phát hiện.

### 24.5. Test flaky không nên “fix” bằng retry test ngoài cùng

Một retry plugin chạy lại JUnit sau failure có thể hữu ích **tạm thời để thu thập bằng chứng**, nhưng không giải quyết vấn đề. Nếu lần đầu đỏ vì race/data leak, tự động retry rồi lấy kết quả cuối xanh sẽ che bug. Ghi rõ first-attempt failure và điều tra root cause; chỉ retry operation nghiệp vụ trong hệ thống nếu contract cho phép.

## 25. Chẩn đoán: làm sao biết test không lặp lại vì đâu?

### 25.1. Các triệu chứng thường gặp

| Hiện tượng | Khả năng lớn | Phép kiểm tra đầu tiên |
| --- | --- | --- |
| Chỉ fail lúc gần 00:00 | Dùng `LocalDate.now()`/timezone mặc định | Fixed Clock và business `ZoneId`, boundary before/at/after. |
| CI UTC đỏ, laptop ở múi giờ khác xanh | `ZoneId.systemDefault()`/`LocalDateTime` implicit conversion | UTC/tenant zone rõ ràng, TIMESTAMPTZ semantics. |
| Microsecond/nanosecond assertion đỏ | DB precision/driver rounding | Kiểm tra round-trip Timestamp, test precision được hỗ trợ. |
| Một test xanh riêng, đỏ cả suite | Shared DB rows, static state, MockWebServer queue, scheduler chạy nền | IDs ownership, request baseline, lifecycle. |
| Chạy nhiều lần đôi khi bị unique violation | Fixture identity cố định hoặc dedupe key sai | UUID mới, unique business key đúng phạm vi. |
| Awaitility timeout nhưng DB có row | Query sai tenant/version, snapshot/cache cũ | Last observed data, fresh transaction, assertion predicate. |
| Event tồn tại trong Kafka nhưng consumer không xử lý | Group offset, readiness, serializer/topic, listener lỗi | Topic/group/assignment/offset logs, DLT. |
| Consumer xử lý nhưng UI vẫn trả state cũ | Read model/cache chưa cập nhật hoặc API đọc sai datasource | Check projection DB, cache path, API response. |
| `Thread.sleep(1000)` local pass/CI fail | CI resource scheduling/async delivery khác | Await predicate với deadline + diagnostics. |
| Virtual-time test treo | Publisher/scheduler tạo ngoài supplier, dùng real scheduler | StepVerifier setup, scheduler ownership. |
| Provider HTTP 503 bị map thành “đã delivered” | Marker update trước HTTP hoặc exception bị nuốt | Fake response, marker query, request journal. |
| Số HTTP requests thay đổi giữa các tests | Shared server/request queue hoặc SDK retry không kiểm soát | New server/baseline, retry policy, bounded requests. |
| Test “dedup” pass nhưng có email trùng | Chỉ assert DB row, không đo external logical effect | Fake provider effect ledger, wait all attempts. |
| Build pass nhưng không chạy `*IT` | Test discovery/filter/task config | JUnit XML/Gradle/Maven report, count. |
| Spring client trỏ port container cũ | Context cache tái dùng với container đã dừng | Dynamic properties/context lifecycle, container ownership. |
| Race chỉ fail sau khi test khác chạy | Worker/consumer còn sống, cleanup quá sớm | Thread liveness, listener stop, namespaced fixtures. |

### 25.2. Ghi lại đúng dữ kiện cần để tái hiện

Khi test thất bại, log có chủ đích:

```text
Test: ReminderIntegrationIT.publishesRealHttpRequestWithStableBusinessIdentity
Scenario: provider returns 202 after committed outbox
Frozen time: 2026-01-02T12:00:00Z
Business zone: UTC
Tenant ID: <test-only UUID>
Invoice ID: <test-only UUID>
Expected dueAt: fixed time - 60 seconds
DB: PostgreSQLContainer postgres:16-alpine
DB isolation/transaction: application @Transactional, commit before dispatch
HTTP fake: localhost:<mapped port>
Expected: POST /v1/reminders, key=invoice:<ID>:first-reminder
Actual: <HTTP status, path, sanitized JSON field names>
Outbox: <count, dedupe key, delivered marker>
Await condition: <predicate/deadline/last observed row>
Seed: <value or not applicable>
CI environment: <JDK, Spring/Testcontainers/image versions>
```

Đây là **mẫu chẩn đoán**; không phải log từ một CI run đã thực hiện. Khi dùng dữ liệu thật, tenant/record IDs cũng có thể nhạy cảm, cần mask/hash và quản lý retention/permissions. Không log bearer tokens, presigned URLs, provider API secrets, dữ liệu thanh toán hoặc toàn bộ tài liệu người dùng.

### 25.3. Phân loại failure theo tầng

1. **Precondition failure:** thiếu migration, container chưa ready, fixture không commit, key/tenant sai.
2. **Business assertion failure:** invoice due/paid bị phân loại sai, dedup key sai, payload sai.
3. **Transport/infrastructure failure:** connection refused, timeout, SQLState, broker authorization, pool exhaustion.
4. **Observation failure:** assert quá sớm, query từ cache/snapshot cũ, event thứ hai chưa hoàn tất.
5. **Harness failure:** barrier/latch deadlock, test code dùng global state, MockWebServer response queue thiếu, cleanup race.

**Không** nuốt mọi exception rồi retry để “ổn định”. Khi DB schema sai, test phải fail gần nguyên nhân (SQL grammar) chứ không chờ đủ 20 giây rồi chỉ báo projection chưa xuất hiện.

### 25.4. Khoanh vùng bằng một thay đổi duy nhất

Một quy trình điều tra hiệu quả:

```text
1. Reproduce bằng cùng input/seed + same dependency versions.
2. Chạy riêng test, giữ nguyên Clock/fixture.
3. Chạy cả class/suite; so shared state và order.
4. Kiểm tra first failure và root cause, không chỉ retry result.
5. Tạm bật diagnostics: SQLState, consumer lag, outbox rows,
   sanitized HTTP journal, container readiness.
6. Chọn một giả thuyết: time, order, transaction, transport hoặc cache.
7. Sửa đúng ranh giới, thêm regression assertion.
8. Re-run sau sửa và kiểm tra test vẫn đỏ trước mutant/negative case.
```

Nếu test chỉ đỏ một lần và không thể tái hiện ngay, giữ event timeline, test fixture IDs, logs và build configuration thay vì xóa bài test hoặc tăng sleep.

## 26. Anti-pattern: hai cực đoan đều làm giảm chất lượng

1. **Mock tất cả dependencies** rồi tuyên bố đã kiểm chứng API → DB → broker → provider: chỉ còn unit test orchestration.
2. **Dùng production cloud** trong mọi PR: dễ tốn chi phí, lộ secrets, nhiễm state và phụ thuộc rate limit/network.
3. **Dùng `Instant.now()`/`LocalDate.now()` trực tiếp trong service** và test theo thời gian thực: lệch giữa hai lần đọc, lỗi qua nửa đêm.
4. **Freeze Java Clock rồi tin PostgreSQL `now()` cũng freeze:** hai đồng hồ không cùng nguồn.
5. **Dùng `Thread.sleep` để chờ event:** tốn thời gian và flaky.
6. **Dùng `Thread.sleep` để tạo race:** không đảm bảo các threads gặp đúng checkpoint.
7. **Poll bằng thao tác gây side effect:** Awaitility có thể gửi/enqueue nhiều lần.
8. **Không có `atMost` hoặc future timeout:** CI có thể treo vô hạn.
9. **Đợi quá ngắn rồi gọi là business violation:** timeout test khác SLO đã định.
10. **Dùng UUID cố định cho mọi tests:** collisions, data contamination.
11. **Dùng seed cố định và tin mọi concurrency scheduling đã deterministic:** seed không điều khiển thread order.
12. **Đặt barrier sau row lock của cùng resource:** test tự deadlock.
13. **Dùng `@Transactional` trên test async xuyên nhiều threads:** dữ liệu uncommitted không visible; rollback có thể che lỗi.
14. **Dùng `@DirtiesContext` sau mỗi method không có căn cứ:** kéo dài suite mà không giải quyết fixture ownership.
15. **Dùng `containsExactlyInAnyOrder` để che lỗi ordering có trong contract:** test mất khả năng phát hiện stale events.
16. **Assert `count()>0`:** test pass nhờ row cũ/sai tenant.
17. **Mock `RestClient` khi mục tiêu là kiểm tra HTTP JSON/header:** không có wire contract.
18. **Mock `KafkaTemplate` khi cần kiểm tra broker/consumer:** không có topic/serializer/offset.
19. **Cho fake provider trả 202 mọi request mà không verify path/body:** lỗi mapping vẫn pass.
20. **Coi request count là logical effect count:** retry hợp lệ có thể tạo nhiều attempts nhưng một effect.
21. **Assert effect count trước khi mọi attempts đã hoàn thành:** bỏ sót duplicate đến muộn.
22. **Bỏ qua provider idempotency contract:** thêm header không làm provider tự khử trùng.
23. **Tăng Awaitility timeout để che schema/config error:** không giải quyết nguyên nhân.
24. **Dùng virtual scheduler để chờ PostgreSQL/Kafka/HTTP thật:** thời gian ảo không điều khiển external process.
25. **Bắt tất cả exception rồi `ignoreExceptions()`:** mất root cause, biến lỗi cấu hình thành timeout.
26. **Bỏ JUnit test đỏ sau một retry xanh:** che flakiness/race.
27. **Không xem test report:** build xanh có thể đã skip integration tests.
28. **Dùng timestamp cố định làm object/business identity duy nhất:** hai operations cùng mốc thời gian có thể đụng key.
29. **Dọn database trước khi async worker kết thúc:** event trễ sửa/xóa fixture của test sau.
30. **Coi local MinIO/HTTP fake là bằng chứng mọi behavior cloud production đúng:** sai phạm vi fidelity.

## 27. Bài tập tình huống và lời giải định hướng

### Tình huống A — Reminder chỉ fail sau 00:00

Service dùng `LocalDate.now()` để tính ngày đến hạn, test tạo fixture từ `LocalDate.now()` trước khi gọi service. Test có lúc vượt qua nửa đêm giữa hai lần.

**Hướng giải:** inject `Clock`, đọc mốc một lần trong service, chuyển ngày theo `ZoneId` nghiệp vụ; test trước/đúng/sau mốc với fixed Clock. Tích hợp PostgreSQL để phát hiện SQL datetime predicate sai.

### Tình huống B — Unit test xanh khi migration thiếu index/constraint

Mockito repository trả danh sách invoices theo ý muốn, nhưng production table chưa có `UNIQUE(dedupe_key)`. Hai workers enqueue cùng reminder trùng.

**Hướng giải:** PostgreSQL Testcontainers + migration thật, chạy concurrent enqueue, assert chỉ một outbox row. Mock unit vẫn hữu ích cho orchestration nhưng không thay DB unique test.

### Tình huống C — CI chạy timezone UTC, laptop ở Việt Nam

Invoice dueAt lưu `TIMESTAMP WITHOUT TIME ZONE` từ `LocalDateTime.now()`; thời hạn bị lệch khi JDBC session timezone khác.

**Hướng giải:** xác định contract Instant vs local business time, dùng `TIMESTAMPTZ` cho mốc tuyệt đối, `ZoneId` để convert và test round-trip qua DB thật với môi trường timezone tường minh.

### Tình huống D — Kafka consumer chậm, `sleep(500)` gây flaky

Integration test publish event, ngủ 500 ms, assert read model; local pass, CI chậm thì fail.

**Hướng giải:** await projection **đúng ID/version/fields** với deadline hữu hạn, kiểm soát consumer readiness và offsets, lưu logs khi timeout. Không chỉ tăng sleep lên 10 giây.

### Tình huống E — Test HTTP luôn xanh dù JSON sai

Service mock `NotificationHttpClient` rồi `verify(send(...))`. Production client serializes `invoice_id` thay vì `invoiceId`.

**Hướng giải:** giữ client/RestClient/Jackson thật, gửi tới MockWebServer/WireMock, assert request method/path/Content-Type/JSON fields/idempotency header. Fake provider trả status có chủ đích.

### Tình huống F — Provider trả 503, DB vẫn đánh dấu delivered

Dispatcher update `delivered_at` trước khi gửi POST; khi provider lỗi, marker vẫn có giá trị.

**Hướng giải:** fake HTTP trả 503, query committed marker phải còn NULL; positive control 202 marker mới được set. Nếu provider outcome unknown, cần stable idempotency/reconcile, không coi 503 luôn là “chưa gửi”.

### Tình huống G — Hai HTTP requests nhưng chỉ một notification

Provider có idempotency; attempt đầu thực hiện effect rồi mất response, attempt hai dùng cùng key và nhận kết quả cũ. Test `requestCount == 1` thất bại dù behavior đúng.

**Hướng giải:** phân biệt attempts và business effects; fake provider có ledger theo key/payload, đợi cả hai requests hoàn tất, assert requests=2/effects=1. Kiểm tra contract provider thật ở sandbox nếu quan trọng.

### Tình huống H — Dùng cùng một UUID cho mọi test

Test A/B đều insert `invoiceId=000...001`, chạy riêng pass nhưng chạy suite gây unique violation hoặc tái sử dụng outbox.

**Hướng giải:** UUID riêng mỗi test, query theo exact ID/tenant; seed cố định chỉ dành cho dữ liệu cần replay, không biến shared resource key thành cố định toàn suite.

### Tình huống I — Test có fixed Clock vẫn fail

Service dùng injected Clock để tính thời hạn nhưng SQL query dùng `WHERE expires_at <= now()` theo PostgreSQL wall clock.

**Hướng giải:** chọn nguồn thời gian chung, truyền `Timestamp.from(clock.instant())` vào query nếu hợp đồng quy định application clock; hoặc nếu DB time là nguồn chuẩn, test fixture/clock theo DB semantics. Không trộn hai đồng hồ rồi coi là flaky ngẫu nhiên.

### Tình huống J — Nhóm dùng virtual time để “đợi” Kafka

`StepVerifier.withVirtualTime` advance 1 giờ nhưng consumer Kafka Testcontainers không cập nhật projection.

**Hướng giải:** virtual time chỉ điều khiển reactive schedulers được thay, không điều khiển broker/container. Với Kafka thật, trigger message thật và dùng bounded Awaitility query committed state. Dùng StepVerifier riêng cho pure Reactor delay/retry pipeline.

### Tình huống K — Hệ thống gửi reminder đúng lúc deadline nhưng test không bắt lỗi biên

Test chỉ tạo invoice due trước 10 phút và sau 10 phút. Developer đổi `<=` thành `<` mà test vẫn xanh.

**Hướng giải:** thêm invoice `due_at == fixedNow` và assert đủ điều kiện. Giữ precision phù hợp PostgreSQL để test không vô tình lệch nanosecond.

### Tình huống L — Spring context chứa mutable Clock global

Test A set Clock=2026-01-02, test B set Clock=2026-03-08; chạy parallel, đôi khi test A đọc giờ của B.

**Hướng giải:** immutable fixed Clock/context riêng hoặc scope isolation; nếu mutable Clock, reset/cấm chạy song song và đợi workers kết thúc trước khi thay clock. Đừng dùng static mutable singleton không có ownership.

### Tình huống M — Một integration test pass khi chạy riêng nhưng fail cả suite

Khi chạy cả suite, MockWebServer queue có response 503 từ test trước; test tiếp theo mong 202 nhưng nhận 503.

**Hướng giải:** HTTP fake server riêng theo method hoặc quản lý response queue/request journal có baseline và teardown rõ; chạy test đảo thứ tự để xác minh độc lập. Không đổi expected status của test sau để làm suite xanh.

### Tình huống N — Test xác nhận Kafka event tồn tại nhưng API vẫn cũ

Producer đã gửi event và broker nhận, nhưng consumer projection sai mapper; API đọc `status=PENDING`.

**Hướng giải:** xác định boundary đích là user-facing read model, await API/DB projection đúng ID/version/fields; test broker ACK đơn thuần không chứng minh consumer/projection. Giữ Kafka Testcontainers/consumer thật ở test end-to-end cần thiết.

### Tình huống O — Flaky test được “sửa” bằng retry JUnit

Một bài test fail 1/20 lần. Nhóm cài retry plugin chạy lại khi đỏ, ghi build xanh nếu lần hai pass.

**Hướng giải:** giữ first failure, lặp nhiều lần có seed/diagnostics, điều tra nguồn (clock, race, container readiness, shared rows, HTTP retry). Retry ngoài cùng có thể phục vụ thu thập bằng chứng tạm thời, không thay fix root cause.

### Tình huống P — Test assertion quá rộng

Test chỉ assert `reminder_outbox count >= 1`; một row cũ của tenant khác khiến test pass khi service không insert gì.

**Hướng giải:** unique tenant/invoice IDs, assert exact set of invoice IDs, dedupe keys, createdAt và pending marker; kiểm tra negative cases paid/future. Tách data isolation và oracle sensitivity.

### Tình huống Q — Docker image thay đổi ngầm

CI dùng `postgres:latest` và `apache/kafka:latest`; sau một lần cập nhật, test bắt đầu fail vì behavior/config thay.

**Hướng giải:** pin image tags/digests trong pipeline có kiểm soát, ghi phiên bản trong failure artifacts, nâng version bằng PR/suite chạy lại có chủ đích. Pin không phải không bao giờ cập nhật; là **cập nhật có bằng chứng** thay vì tự động ngầm.

### Tình huống R — Test chờ cả email lẫn DB nhưng dùng một điều kiện mơ hồ

Outbox `delivered_at` khác NULL nhưng provider chỉ trả 202 accepted; nhóm kết luận email đã đến.

**Hướng giải:** định nghĩa business outcome: “provider accepted” khác “email delivered to recipient”. Khi cần delivery receipt, dùng callback/status query hoặc provider contract test; không nâng nghĩa marker DB vượt hợp đồng.

### Bài thực hành tổng hợp: tự chứng minh reproducibility **và** fidelity

Xây bộ test theo tiến trình:

1. **Clock boundary:** fixed `Clock` ở một mốc UTC, test before/equal/after, trạng thái OPEN/PAID.
2. **PostgreSQL migration:** chạy schema thật, quan sát `TIMESTAMPTZ`/unique/FK semantics.
3. **Enqueue once:** một invoice đủ hạn, chạy service hai lần, đúng một outbox row.
4. **Concurrent enqueue:** hai workers chạy cùng tenant/invoice, unique key giữ một row.
5. **HTTP positive:** RestClient thật gửi tới MockWebServer, assert method/path/header/JSON và marker.
6. **HTTP negative:** fake trả 503, marker còn NULL; retry dùng cùng idempotency key/payload.
7. **Fault after effect:** fake provider ghi một business effect rồi trả lỗi, test hai attempts nhưng một logical effect theo contract.
8. **Async read model:** khi có Kafka/consumer thực, dùng Testcontainers + await đúng invoice/version, không sleep.
9. **Virtual-time unit:** thử reactive delay/retry trong supplier StepVerifier, không giả rằng nó điều khiển Kafka/DB.
10. **Timezone/DST:** test mốc địa phương, DST gap/overlap và precision timestamp theo hợp đồng.
11. **Order independence:** chạy từng test, cả class, suite đảo thứ tự, container warm/cold.
12. **Repeated execution:** lặp một số scenario với fixture IDs riêng, lưu first failure.
13. **Sensitivity check:** phân tích/chạy negative variants của `<=`, `status`, `Idempotency-Key`, JSON field và unique constraint.
14. **CI:** pin environment, giới hạn chờ, theo dõi test reports số cases thực thi.
15. **Scope statement:** ghi rõ những gì test local chứng minh và những đặc tính provider production còn cần sandbox contract.

Mỗi test cần có **Given – When – Then**, business time, dependency thật/giả, transaction boundary, IDs/namespace, expected observable state, deadline và failure diagnostics. Một test chạy nhanh và lặp lại nhưng không thể đỏ trước lỗi đúng phạm vi **chưa đủ chất lượng**.

## 28. Checklist: test có lặp lại được **và** phát hiện lỗi tương tác thật?

- [ ] Đã định nghĩa business contract, source of truth và observable state cần kiểm chứng.
- [ ] Phân biệt repeatability, fidelity và performance SLO; không gộp thành “test xanh”.
- [ ] Xác định những nguồn bất định không thuộc contract: Clock, randomness, scheduler, fixture, network, broker readiness.
- [ ] Chỉ fake/điều khiển nguồn thích hợp; giữ thật SQL/transaction/HTTP serializer/broker khi mục tiêu cần chúng.
- [ ] Business time đi qua `Clock` hoặc nguồn thời gian được định nghĩa rõ; không đọc `Instant.now()` rải rác.
- [ ] Fixed Clock không bị nhầm với PostgreSQL `now()` hay Kafka broker timestamp.
- [ ] Mốc Instant, Duration, LocalDate, ZoneId được chọn đúng ý nghĩa nghiệp vụ.
- [ ] Deadline test có before/equal/after và case âm, không chỉ một mốc “rất xa”.
- [ ] Datetime precision/rounding của PostgreSQL/JDBC đã được tính đến; không dùng tolerance tùy tiện.
- [ ] Test timezone/DST dùng vùng giờ rõ, không phụ thuộc timezone mặc định của máy chạy.
- [ ] Test Spring inject Clock cố định qua scope phù hợp; không chia sẻ mutable Clock giữa tests song song.
- [ ] PostgreSQL Testcontainers sử dụng migrations/constraints thật, không mock repository để tuyên bố đã test SQL.
- [ ] Test fixture đã commit trước khi worker/consumer chạy; không có outer test transaction vô tình che commit visibility.
- [ ] Service/adapter được gọi qua Spring bean/proxy thật nếu cần `@Transactional`.
- [ ] Outbox/operation dùng business key ổn định, unique constraint hoạt động với duplicate/concurrent calls.
- [ ] HTTP client thực được chạy tới fake HTTP server qua socket, có assertions method/path/header/JSON/status.
- [ ] HTTP fake request journal được cô lập theo method/class; response queues không nhiễm nhau.
- [ ] Provider fake không bị hiểu là bảo đảm provider live có idempotency/auth/KMS semantics giống hệt.
- [ ] Test failure response/trạng thái terminal; không chỉ happy path.
- [ ] Retry attempts giữ cùng business identity/payload; external logical effect được quan sát ở đúng boundary.
- [ ] Có bằng chứng mọi duplicate attempts cần test đã xử lý trước khi assert final effect count.
- [ ] Kafka/consumer/storage Testcontainers được dùng khi test thực sự nhắm broker/storage behavior; không thay bằng mock “tương đương”.
- [ ] Kafka topic/group/offset/readiness được cô lập và định nghĩa; không phụ thuộc thứ tự events cũ.
- [ ] Chờ async bằng Awaitility/StepVerifier phù hợp, có deadline; không dùng `Thread.sleep` cố định.
- [ ] Virtual time chỉ dùng cho schedulers thực sự được thay; không giả lập đồng hồ PostgreSQL/HTTP/Kafka.
- [ ] Predicate chờ đúng invoice/tenant/version/fields/cardinality, không chỉ `count > 0`.
- [ ] SQL/permission/config errors không bị `ignoreExceptions()` che rồi chỉ phát hiện bằng timeout.
- [ ] Test order và parallel mode đã được xét; mỗi fixture có identity/scope và cleanup rõ.
- [ ] Background workers/consumer đã hoàn tất hoặc được kiểm soát trước khi cleanup test data.
- [ ] Docker/JDK/Spring/Testcontainers/tzdata versions được pin hoặc ghi lại phù hợp.
- [ ] Connection/read/lock/Awaitility/JUnit timeouts có ngân sách nhất quán, hữu hạn.
- [ ] Seed được ghi lại cho dữ liệu ngẫu nhiên cần replay; resource IDs vẫn riêng để tránh collision.
- [ ] Có chạy repeated/đảo thứ tự/warm-cold ở phạm vi hợp lý, giữ first failure.
- [ ] Có negative control/mutant reasoning: lỗi `<=`, JSON header, transaction, unique constraint phải làm test đỏ.
- [ ] Không “fix” flakiness bằng cách bỏ assertions quan trọng, nới tolerance vô căn cứ hoặc retry JUnit vô hạn.
- [ ] CI report xác minh integration tests thật sự được thực thi; build xanh với 0 tests không phải bằng chứng.
- [ ] Logs/artifacts có test ID, fixed time, sanitized SQLState/request journal, last observed condition; không lộ secrets/PII.
- [ ] Báo cáo test nêu rõ **phạm vi được chứng minh và còn chưa được chứng minh** (cloud/provider/SLO/race hiếm).

## Kết luận

Một integration test tốt cần **lặp lại được** nhưng vẫn **đủ thực để phát hiện lỗi tương tác**. Thay thế tất cả dependencies bằng mocks có thể tạo bộ test rất xanh, nhưng lại bỏ sót SQL migration, transaction commit, HTTP serialization, Kafka delivery và state ngoài database. Ngược lại, gọi provider production, dùng đồng hồ thực và `Thread.sleep` cho mọi scenario có thể giữ một phần realism nhưng khiến kết quả khó tái hiện, khó chẩn đoán và không an toàn cho CI.

Cách tiếp cận cân bằng là **điều khiển đầu vào không xác định** — `Clock`, business IDs, seed, điểm trigger, các response lỗi được tạo có chủ đích — trong khi **giữ thật ranh giới cần bảo vệ** bằng Spring TestContext, PostgreSQL/Kafka/MinIO Testcontainers và HTTP client thật gọi fake server có request journal. Kiểm thử dựa trên trạng thái đã commit, business identity chính xác, điều kiện chờ hữu hạn và oracle đủ nhạy; sau đó chạy lặp/đảo thứ tự và kiểm tra negative controls để chứng minh test không chỉ “pass vì đã mock mất lỗi”.

**Tiêu chí cuối cùng:** khi ứng dụng đúng, bài test cho kết luận ổn định bất kể port Docker, UUID hay thứ tự scheduling không liên quan; khi một lỗi thuộc hợp đồng về thời gian, transaction, schema, serializer, messaging hay side effect xuất hiện, bài test **phải đỏ đúng nguyên nhân với bằng chứng có thể điều tra**. Đó mới là tính xác định có giá trị của kiểm thử tích hợp trong CI.
