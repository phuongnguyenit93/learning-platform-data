# Đọc dữ liệu bằng JDBC theo lô và quản lý tài nguyên

**Chương:** Triển khai với Java  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một job kiểm tra chất lượng dữ liệu có thể cần đọc hàng triệu bản ghi từ PostgreSQL, kiểm tra các quy tắc nghiệp vụ và ghi kết quả. Cách đơn giản nhất—`SELECT *`, dùng JDBC gom mọi row vào `List` rồi kiểm ở Java—rất dễ gây **OutOfMemoryError**, giữ connection quá lâu, chiếm chỗ trong connection pool, làm nghẽn pipeline và khiến một lần kiểm tra dở dang bị báo nhầm thành “0 lỗi”. Ngược lại, một ứng dụng dùng `setFetchSize(500)` vẫn có thể nạp quá nhiều dữ liệu, đọc các snapshots không nhất quán hoặc bỏ các record lỗi nếu chưa hiểu **JDBC driver, transaction, cursor, pagination, quản lý tài nguyên và trạng thái phép đo**.

Bài này hướng dẫn cách **đọc dữ liệu theo lô với JDBC** đúng cả về kỹ thuật lẫn **`DATA_QUALITY`**: bảo vệ độ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Những ví dụ kết hợp Java 17+, JDBC 4.2, SQL PostgreSQL, data profiling, quy tắc, chỉ số, phát hiện dữ liệu bất thường, quản lý bản ghi lỗi và giám sát pipeline. Người học cũng được hướng dẫn cân nhắc `fetchSize`, server-side cursor, phân trang theo khóa (keyset), đọc theo từng scope độc lập, backpressure, retry, connection pools và các resource limits.

**Ví dụ chạy thực hành chính dùng PostgreSQL + pgJDBC**. `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, `try-with-resources` là giao diện JDBC chung; **cơ chế stream/prefetch/cursor của từng driver không giống nhau**. Các truy vấn có ghi `PostgreSQL` không được giả là SQL portable cho MySQL, SQL Server, Oracle hoặc BigQuery. Những số liệu và customer/transaction IDs trong bài đều **synthetic**; không dùng thông tin người dùng thật hay tiền thật. Khi triển khai production phải kiểm driver version, session settings, quyền truy cập, chính sách bảo mật và SLA đã được phê duyệt.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Mô tả vòng đời `DataSource → Connection → PreparedStatement → ResultSet` và trách nhiệm sở hữu/đóng của từng tài nguyên.
2. Phân biệt `fetchSize`, JDBC batch write, OFFSET/LIMIT pagination, keyset pagination, chunking, server cursor và streaming.
3. Dùng `try-with-resources` để đóng JDBC objects đúng cả khi đọc thành công lẫn khi exception xuất hiện.
4. Đọc hàng triệu records bằng **bộ nhớ giới hạn** thay vì gọi `ResultSet` → `List` toàn bộ.
5. Cấu hình PostgreSQL pgJDBC forward-only cursor đúng những điều kiện quan trọng (transaction, auto-commit, fetch size) và **xác minh** behavior thực tế.
6. Dùng `PreparedStatement` với các giá trị bind typed; thực hiện scoping theo tenant/source/business date, tránh SQL injection và cross-tenant reads.
7. Hiểu `READ COMMITTED`, `REPEATABLE READ` và nhất quán snapshot khi đọc một cursor so với nhiều pages/transactions.
8. Chọn deterministic ordering, composite cursor, immutable source snapshot hoặc snapshot attestation khi làm keyset pagination.
9. Kiểm soát deadlines, query timeout, cancellation, job cancel, connection pool, backpressure và read replica lag.
10. Phân biệt raw physical receipts, logical business IDs, source revisions, duplicates, conflicts và chính sách bản ghi lỗi.
11. Tạo metrics `rows_seen`, `eligible_count`, `invalid_count`, `missing_count`, `check_error` với **denominator** và measurement state đúng.
12. Dùng `rs.wasNull()` hoặc nullable typed getters, tránh biến NULL thành 0; đọc timestamp theo logical type và time zone.
13. Thiết kế lỗi runtime thành `CHECK_ERROR/UNKNOWN`; không công bố `COMPLETE/PASS` từ một phần dữ liệu.
14. Viết automated tests cho 60 ca biên; từ nguồn vắng hoàn toàn đến cursor lỗi, retry, late arrival, duplicate revision và timeout.
15. Tích hợp kết quả JDBC vào quality gate có chứng cứ, versioning, audit, backfill/replay và rollback.

## 1. “Đọc dữ liệu theo lô” nghĩa là gì?

Đọc theo lô có **ít nhất bốn** nghĩa thường bị trộn:

| Thuật ngữ | Định nghĩa đúng | Ví dụ | Có tự bảo đảm đọc hết không? |
| --- | --- | --- | --- |
| **JDBC fetch size** | Gợi ý driver lấy tối đa khoảng N rows mỗi network fetch; behavior phụ thuộc driver. | `statement.setFetchSize(500)`. | **Không**. Cursor/driver, query và consumer vẫn quan trọng. |
| **Server-side cursor** | Server giữ trạng thái truy vấn, client nhận rows dần. | pgJDBC cursor-based fetch. | **Không**. Transaction/connection/timeout có thể cắt giữa chừng. |
| **SQL pagination** | Mỗi trang là một SELECT có giới hạn. | `LIMIT 500` + keyset cursor. | **Không**. Phải duyệt mọi trang trên snapshot nhất quán. |
| **JDBC batch write** | Gom nhiều `INSERT/UPDATE/DELETE` để gửi theo batch. | `addBatch()/executeBatch()`. | Không phải cơ chế đọc; có semantics transaction/partial failure riêng. |
| **Business batch** | Tập sự kiện theo một kỳ/tenant/source/snapshot. | `A/CHECKOUT/2026-12-09`. | Chỉ khi expected source/manifest/keys đã được đối soát. |
| **Chunk checkpoint** | Đánh dấu tập khóa/partition xử lý xong để tiếp tục. | Page sequence, key bounds. | Chỉ khi checkpoints được commit với evidence đúng. |

**Bài học trung tâm:** hoàn tất một JDBC cursor hoặc một vòng lặp `while (rs.next())` không chứng minh dữ liệu nguồn đã đầy đủ. Nó chỉ chứng minh client đã nhận hết rows của **một query/transaction trong trạng thái được quan sát**. Muốn kết luận completeness cần **expected source registry, authoritative manifest, snapshot, eligible keys và đối chiếu**.

### 1.1. Hai chiều độc lập: hiệu năng và tính đúng DQ

Một triển khai đúng cần đáp ứng đồng thời:

~~~text
Operational correctness:
  bounded memory, connection count and lifespan
  no leaked ResultSet/Statement/Connection
  deterministic cancellation and timeout behavior
  safe recovery, observability and authorization

Data-quality correctness:
  expected business population covered
  consistent source/reference/policy snapshot
  no silently skipped or counted-twice logical keys
  rule failures distinguished from checker failures
  accepted/quarantine/hold decisions traceable
~~~

Ví dụ vòng lặp đọc 999/1.000 rows rồi mất mạng có thể ghi 0 violations vì chưa gặp dòng xấu; **không** được phát hành `PASS`. Ngược lại, query trả đầy đủ 1.000 rows nhưng có exact retries thì cũng không tự có 1.000 distinct business IDs.

### 1.2. Kiến trúc đề xuất

~~~mermaid
flowchart TD
    A[Expected source and rule inventory] --> B[Pin source, reference, policy snapshots]
    B --> C[Authorize tenant, source and business window]
    C --> D[Acquire bounded JDBC connection]
    D --> E[Read-only transaction and prepared SELECT]
    E --> F[Driver fetch/cursor or keyset pages]
    F --> G[Bounded row consumer and DQ validators]
    G --> H[Bounded findings/aggregate metrics]
    H --> I[Exact expected-key and mandatory-rule reconciliation]
    I --> J{Complete, valid and supported by evidence?}
    J -->|Yes| K[Versioned DQ outcome and release policy]
    J -->|No, violation| L[FAIL or QUARANTINE with evidence]
    J -->|Check failed or missing| M[CHECK_ERROR/PENDING and HOLD]
    K --> N[Release connection, publish safe metrics]
    L --> N
    M --> N
~~~

Không giữ **transaction đọc dài** trong lúc gọi API bên ngoài, ghi tệp xuất lớn, gửi notification hoặc chờ analyst phản hồi. Khi cần side effects, dùng những giai đoạn tách biệt và một state/evidence store có giao thức idempotent.

## 2. Vòng đời JDBC và quyền sở hữu tài nguyên

### 2.1. Các object liên quan

| Object | Mục đích | Chủ sở hữu nên đóng? |
| --- | --- | --- |
| `DataSource` | Cung cấp connections, có thể là pool. | Application/pool lifecycle quản lý; **không** tự đóng mỗi lần query. |
| `Connection` | Một session/transaction với database. | Một unit-of-work sở hữu, `close()` trong `finally`/try-with-resources. |
| `PreparedStatement` | SQL đã chuẩn bị với bound values. | Unit-of-work đóng sau khi hoàn tất. |
| `ResultSet` | Iterator JDBC trên results. | Đóng sau khi duyệt, trước statement/connection. |
| `InputStream/Reader` từ một cột | Đọc large objects nếu có. | Quản lý vòng đời riêng theo driver; không giữ sau khi ResultSet đóng. |
| `Transaction` | Không phải `AutoCloseable` riêng trong JDBC core. | Commit/rollback đúng contract; đóng connection không thay một explicit result decision. |
| `ExecutorService` khi dùng network timeout | Thread pool của ứng dụng. | Application lifecycle quản lý, không tạo thread pool mỗi record. |

**Nguyên tắc:** ai tạo/mượn resource ở scope nào thì scope đó phải có cleanup đáng tin. Trong connection pool, `Connection.close()` thường **trả connection về pool**, không nhất thiết đóng socket; nhưng không thể bỏ `close()` vì “pool sẽ tự thu hồi”.

### 2.2. Đúng: try-with-resources lồng nhau

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class SimpleJdbcReader {
    private SimpleJdbcReader() {}

    public static long countRows(DataSource source)
            throws SQLException {
        try (Connection c = source.getConnection();
             PreparedStatement ps =
                 c.prepareStatement("SELECT COUNT(*) FROM dq_receipts");
             ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException(
                    "COUNT(*) returned no result row");
            }
            return rs.getLong(1);
        }
    }
}
~~~

Đoạn này là ví dụ **resource closure**, không phải phép kiểm `completeness`; `SELECT COUNT(*)` vẫn chỉ đếm observed receipts trong snapshot đang đọc. Trong Java, resources trong try-with-resources được đóng **theo thứ tự ngược lại**: `ResultSet` → `PreparedStatement` → `Connection`. Exceptions phát sinh trong cleanup có thể được gắn vào **suppressed exceptions** của lỗi chính; log/error handling phải giữ cả thông tin lỗi gốc và cleanup error, không ghi đè.

### 2.3. Sai: trả về ResultSet từ method đã đóng connection

~~~java
// SAI: ResultSet trả ra đã phụ thuộc Connection
// vừa được close khi thoát try-with-resources.
public static ResultSet broken(DataSource ds)
        throws SQLException {
    try (Connection c = ds.getConnection();
         PreparedStatement ps =
             c.prepareStatement("SELECT 1")) {
        return ps.executeQuery();
    }
}
~~~

Giải pháp: **duyệt và xử lý ResultSet bên trong scope** nơi connection/statement còn sống; hoặc trả DTO/materialized summary **đã được giới hạn**. Không giữ `ResultSet` trong asynchronous callback sau khi method return mà không kiểm lifecycle.

### 2.4. Sai: tạo connection/statement cho từng row

~~~java
// SAI: N+1 database queries và pool exhaustion.
for (String customerId : customerIds) {
    try (Connection c = source.getConnection();
         PreparedStatement ps = c.prepareStatement(
             "SELECT status FROM customers WHERE id=?")) {
        ps.setString(1,customerId);
        // one round trip per customer ...
    }
}
~~~

Tối ưu: **set-based join/anti-join trong database**, batch lookup đã giới hạn, hoặc snapshot reference được cache/versioned trong phạm vi đã được phép. Tuy nhiên bỏ `tenant_id` khỏi join để “chạy nhanh hơn” có thể tạo false parent, cross-tenant match và rò dữ liệu.

### 2.5. Không chia sẻ Connection/ResultSet giữa threads

Vòng đời transaction, cursor position, statement cancel và JDBC driver state thường **không an toàn** nếu nhiều threads cùng sử dụng chung `Connection`/`ResultSet` theo cách tùy tiện. Một worker scan nên sở hữu connection riêng trong một scope rõ. Nếu dùng parallelism, chia **đúng những key ranges/partitions không chồng nhau**, giới hạn connections bằng pool, đối chiếu cuối cùng theo expected manifest để không mất/đếm trùng. Không đặt static `Connection` dùng chung cho mọi DQ threads.

## 3. Tại sao SELECT * rồi gom List là nguy hiểm?

### 3.1. Đo độ lớn theo heap, không chỉ row count

Nếu 5 triệu rows, mỗi row sau khi deserialize sang Java/objects trung bình chiếm 600 bytes (giả định), lưu hết cần tối thiểu:

\[
5.000.000\times600\ \text{bytes}
=3\ \text{GB}
\]

chưa tính array/list overhead, strings, JDBC buffers, GC copies hoặc concurrent jobs. `fetchSize=500` **không** ngăn lỗi nếu loop làm `allRows.add(mapRow(rs))` đến hết rồi giữ toàn bộ 5 triệu objects.

~~~java
// SAI cho unbounded table; fetchSize không giới hạn List.
var allRows = new java.util.ArrayList<Object>();
while (rs.next()) {
    allRows.add(rs.getObject("payload"));
}
~~~

### 3.2. Đúng: xử lý tăng dần và giữ bounded state

~~~java
// Khung tư duy, callback validate() phải được thiết kế
// với bounded memory và không log raw customer data.
long rowsSeen = 0;
while (rs.next()) {
    rowsSeen++;
    // validate current row, update counters,
    // write findings to bounded buffer/evidence store
    // using separate controlled unit of work.
}
~~~

Nếu rule cần exact distinct count trên millions keys, một `HashSet` chứa toàn bộ IDs có thể **vẫn** gây OOM dù không materialize rows. Hướng thay thế: đặt `COUNT(DISTINCT)`/anti-join trên server (đúng snapshot/grain); dùng sorted streaming với previous-key nếu query có global deterministic order; hoặc dùng disk-backed/external-state với unique constraints và bounded write batches. **Không** lấy approximate sketch cho critical uniqueness hard gate nếu policy đòi exact.

### 3.3. Projection, predicate, ordering và index

Đọc những cột validator thật sự cần, thay vì `SELECT *` chứa PII, JSON blob, binary objects và hidden large fields. Scope truy vấn:

~~~sql
-- PostgreSQL pattern: một required business day/source.
SELECT receipt_id,logical_event_id,source_revision,
       payload_fingerprint,event_type,
       amount_minor,currency,occurred_at,ingested_at
FROM dq_receipts
WHERE tenant_id=?
  AND source_system=?
  AND business_date=?
ORDER BY logical_event_id,source_revision,receipt_id;
~~~

Đặt các values bằng `PreparedStatement` và typed binds. Không tự thêm `LIMIT` để “giảm memory” rồi kết luận đã kiểm hết; khi cần pagination phải duyệt **mọi page** trên consistent snapshot. Query có `ORDER BY` có thể sort/spill trên server; kiểm plan/index phù hợp. Streaming giảm client heap **không** làm query join/sort tự nhẹ hơn ở database.

## 4. Bộ dữ liệu thực hành: raw receipts khác business keys

Để đo chất lượng đúng, ta dùng một fixture PostgreSQL với **9 physical receipts** nhưng chỉ **6 distinct logical event IDs**, một exact retry, một legitimate correction và một conflict trong cùng source revision.

### 4.1. Grain và identity

| Identity | Mục đích | Ví dụ |
| --- | --- | --- |
| `receipt_id` | Mỗi bản tin vật lý nhận được | 1–9 |
| `(tenant,source,date,logical_event_id)` | Business ID của event trong scope quy định | E101 |
| `source_revision` | Source version của logical event | E105 rev1, rev2 |
| `payload_fingerprint` | Phân biệt exact retry và same-revision conflict | E103 fp-a/fp-b |
| `source_snapshot_id` | Authoritative immutable input view | S1 |
| `rule_id,rule_version` | Ý nghĩa phép đo theo policy | PAID_AMOUNT_NONNEGATIVE/v1 |
| `check_run_id` | Execution attempt của checker | run-001 |

Physical receipt khác không nhất thiết là business operation khác. Source event correction rev2 không đồng nghĩa phải tạo payment mới. Nếu event ID phải unique toàn lịch sử, đừng tùy tiện thêm `business_date` vào identity để cho phép trùng qua ngày.

### 4.2. Tạo raw receipts không chặn retry hợp lệ

~~~sql
-- PostgreSQL lab trong một session cô lập.
CREATE TEMP TABLE dq_receipts (
  receipt_id BIGINT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT,
  source_revision INTEGER,
  payload_fingerprint TEXT,
  event_type TEXT,
  amount_minor BIGINT,
  currency TEXT,
  occurred_at TIMESTAMPTZ,
  ingested_at TIMESTAMPTZ
);

INSERT INTO dq_receipts VALUES
 (1,'A','CHECKOUT',DATE '2026-12-09',
  'E101',1,'fp-101','PAID',100,'VND',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:00:02+07'),
 (2,'A','CHECKOUT',DATE '2026-12-09',
  'E101',1,'fp-101','PAID',100,'VND',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:01:00+07'),
 (3,'A','CHECKOUT',DATE '2026-12-09',
  'E102',1,'fp-102','PAID',-5,'VND',
  TIMESTAMPTZ '2026-12-09 09:02:00+07',
  TIMESTAMPTZ '2026-12-09 09:02:03+07'),
 (4,'A','CHECKOUT',DATE '2026-12-09',
  'E103',1,'fp-103-a','PAID',300,'VND',
  TIMESTAMPTZ '2026-12-09 09:03:00+07',
  TIMESTAMPTZ '2026-12-09 09:03:04+07'),
 (5,'A','CHECKOUT',DATE '2026-12-09',
  'E103',1,'fp-103-b','PAID',301,'VND',
  TIMESTAMPTZ '2026-12-09 09:03:00+07',
  TIMESTAMPTZ '2026-12-09 09:03:05+07'),
 (6,'A','CHECKOUT',DATE '2026-12-09',
  'E104',1,'fp-104','PAID',NULL,'VND',
  TIMESTAMPTZ '2026-12-09 09:04:00+07',
  TIMESTAMPTZ '2026-12-09 09:04:01+07'),
 (7,'A','CHECKOUT',DATE '2026-12-09',
  'E105',1,'fp-105-r1','PAID',900,'VND',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-09 09:05:01+07'),
 (8,'A','CHECKOUT',DATE '2026-12-09',
  'E105',2,'fp-105-r2','PAID',1000,'VND',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-09 09:06:00+07'),
 (9,'A','CHECKOUT',DATE '2026-12-09',
  'E106',1,'fp-106','REFUND',-70,'VND',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-10 00:10:00+07');
~~~

`payload_fingerprint` trong fixture chỉ là **nhãn minh họa**. Production cần canonical serialization, hash algorithm/version, đúng grain và collision controls; không lấy `fp-...` làm cryptographic hash. Raw receipt table append-only không đặt `UNIQUE (tenant,event_id)` làm mất retries/corrections hợp lệ.

### 4.3. Authoritative manifests và expected keys

~~~sql
CREATE TEMP TABLE dq_expected_scopes (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY (tenant_id,source_system,business_date)
);

INSERT INTO dq_expected_scopes VALUES
 ('A','CHECKOUT',DATE '2026-12-09',TRUE),
 ('B','CHECKOUT',DATE '2026-12-09',TRUE),
 ('C','CHECKOUT',DATE '2026-12-09',TRUE);

CREATE TEMP TABLE dq_source_manifest (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  manifest_state TEXT NOT NULL,
  source_snapshot_id TEXT,
  expected_distinct_keys BIGINT,
  PRIMARY KEY (tenant_id,source_system,business_date)
);

INSERT INTO dq_source_manifest VALUES
 ('A','CHECKOUT',DATE '2026-12-09','COMPLETE','S1',6),
 ('B','CHECKOUT',DATE '2026-12-09','PENDING',NULL,NULL);

CREATE TEMP TABLE dq_expected_keys (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,logical_event_id
  )
);

INSERT INTO dq_expected_keys VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101'),
 ('A','CHECKOUT',DATE '2026-12-09','E102'),
 ('A','CHECKOUT',DATE '2026-12-09','E103'),
 ('A','CHECKOUT',DATE '2026-12-09','E104'),
 ('A','CHECKOUT',DATE '2026-12-09','E105'),
 ('A','CHECKOUT',DATE '2026-12-09','E106');
~~~

`B` có manifest PENDING, zero raw; `C` nằm trong required source registry nhưng không có manifest lẫn raw. Hai scope này **biến mất** nếu query chỉ duyệt raw rows. `A` manifest COMPLETE với expected6 nhưng raw có same-revision conflict và validity defects nên không thể toàn bộ PASS.

### 4.4. SQL profiling cơ bản

~~~sql
-- PostgreSQL.
SELECT COUNT(*) AS physical_receipts,
       COUNT(DISTINCT logical_event_id)
         AS distinct_business_ids,
       COUNT(DISTINCT (
         logical_event_id,source_revision
       )) AS distinct_event_revisions
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09';
~~~

Kỳ vọng `physical_receipts=9`, `distinct_business_ids=6`, `distinct_event_revisions=7`. Row constructor `COUNT(DISTINCT (...))` là PostgreSQL-specific; khi port cần kiểm hỗ trợ và NULL semantics. Ba counts chưa xác định liệu E103 conflict, E104 missing amount hay E102 invalid.

### 4.5. Findings dự kiến

| Event | Receipt(s) | Ý nghĩa |
| --- | --- | --- |
| E101 | 1,2 | Exact retry: một logical event. |
| E102 | 3 | `PAID` amount âm -5 → validity FAIL. |
| E103 | 4,5 | Same event/revision, fingerprints khác → CONFLICT/HOLD. |
| E104 | 6 | `PAID` amount NULL → completeness FAIL. |
| E105 | 7,8 | Source correction rev1→rev2, current amount 1000 nếu hợp đồng cho phép. |
| E106 | 9 | REFUND âm hợp lệ theo giả định; late ingestion ~15h05m. |
| B/09 | none | Manifest PENDING → UNKNOWN. |
| C/09 | none | Required scope thiếu manifest → UNKNOWN/MISSING_RESULT. |

Ví dụ E106 âm được phép là **policy giả lập cho REFUND**, không phải quy tắc tài chính phổ quát. Demo dùng các IDs vô danh; không log dữ liệu thật khi chạy profiling hoặc đọc nhiều rows từ production.

## 5. JDBC fetch size: một gợi ý, không phải giới hạn tổng

### 5.1. setFetchSize thực chất ảnh hưởng điều gì?

`Statement.setFetchSize(int)` là **hint cho JDBC driver** về số lượng rows nên lấy khi cần thêm dữ liệu. Nó **không**:

- Thêm `LIMIT N` vào SQL.
- Đảm bảo network packet có đúng N rows.
- Bảo đảm driver dùng server-side cursor.
- Thay đổi `ResultSet.next()` để tự dừng sau N rows.
- Ngăn application lưu cả triệu rows vào `List`.
- Chứng minh toàn bộ source manifest đã được xử lý.
- Tự động commit checkpoint hoặc giải phóng connection sau mỗi fetch.

Giá trị `500` có thể tạo những round trips khác nhau tùy driver, result set type, transaction và cấu hình. Đánh giá bằng memory profiler/network traffic/driver diagnostics và query plan trong môi trường thực.

### 5.2. PostgreSQL pgJDBC: điều kiện quan trọng cho cursor fetch

Với pgJDBC hiện đại, cursor-based fetching thường yêu cầu:

1. `Connection` đang ở transaction hợp lệ: **auto-commit false**. Khi auto-commit true, transaction có thể kết thúc và cursor thông thường không được duy trì như mong đợi.
2. `ResultSet.TYPE_FORWARD_ONLY`. Scrollable result sets có thể cần cache/materialization khác.
3. `setFetchSize(n)` với **n dương** trên statement, ví dụ 500.
4. Câu SELECT/statement và driver thực sự hỗ trợ cursor fetching trong trường hợp đó; các flags/protocol settings có thể tác động, cần kiểm tại runtime.
5. **Đọc trọn cursor trước khi kết thúc transaction**. Commit/rollback sớm có thể đóng portal/cursor.
6. Không giữ transaction/cursor trong khi chờ người dùng, gọi HTTP hoặc xử lý chậm không giới hạn.

~~~java
// PostgreSQL pgJDBC: các bước cốt lõi.
connection.setAutoCommit(false);
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT receipt_id FROM dq_receipts ORDER BY receipt_id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {
    ps.setFetchSize(500);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long receiptId = rs.getLong(1);
            // Bounded processing; không add vào unbounded List.
        }
    }
}
// Caller phải commit/rollback và close connection đúng ownership.
~~~

Đây là fragment chứ không phải method có đủ cleanup; mục 7–10 sẽ có implementation đầy đủ. Đừng bật `autoCommit=false` trên connection pool rồi quên rollback/restore; một session leak transaction có thể giữ database resources, snapshots và locks.

### 5.3. Không nhầm driver prefetch với SQL LIMIT

SQL:

~~~sql
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY receipt_id;
~~~

trả 9 rows logic trong snapshot, dù fetch size được cấu hình 1, 2, 500 hay lớn hơn khi driver thực sự fetch toàn bộ. Nếu sửa thành `LIMIT 2`, database chỉ trả 2 rows—đó là **thay đổi tập dữ liệu**, không phải chỉ “tuning batch read”.

### 5.4. setMaxRows là một giới hạn khác

`Statement.setMaxRows(100)` giới hạn số rows JDBC ResultSet nhận theo contract JDBC; dùng để ngăn truy vấn khám phá trả quá lớn có thể hợp lý, **nhưng không dùng cho exact full-scope DQ validation rồi báo PASS**. Một phía source có 100.000 expected keys không thể được xác minh bằng 100 rows tình cờ trả về.

### 5.5. Khi nào điều chỉnh fetchSize?

| Tình huống | Cân nhắc | Không được suy |
| --- | --- | --- |
| Fetch size rất nhỏ | Nhiều round trips, network latency tăng. | “Đọc đúng hơn” vì từng row. |
| Fetch size rất lớn | Client buffers/heap và thời gian fetch tăng. | “Ít round trip là tối ưu” dưới mọi tải. |
| Rows rất rộng | 500 rows có thể chiếm nhiều MB, nhất là JSON/LOB. | 500 luôn là số an toàn. |
| Consumer validation chậm | Cursor/transaction kéo dài, vacuum/pool áp lực. | Chậm đồng nghĩa completeness tốt hơn. |
| Nhiều tenants đồng thời | Cần giới hạn pool và workloads. | Mỗi tenant cứ mở một connection là tốt. |
| Driver không dùng cursor | Có thể materialize nhiều rows dù setFetchSize. | Hint đủ để chứng minh bounded heap. |

Đo **row width p95**, heap, GC, DB/server cursor memory, query p95, connection holding time và per-tenant fairness. Không có một fetch size “chuẩn” cho mọi `DATA_QUALITY` pipelines.

## 6. Khác biệt driver: PostgreSQL, MySQL, SQL Server, Oracle

### 6.1. Ma trận chọn cơ chế đọc

| Driver/engine | Hướng đọc nhiều rows | Điểm bắt buộc kiểm |
| --- | --- | --- |
| **PostgreSQL pgJDBC** | Transaction, auto-commit false, forward-only, positive fetch size để dùng cursor path khi hỗ trợ. | Kết nối, portal lifetime, row buffering, transaction isolation và driver version. |
| **MySQL Connector/J** | Cursor-based fetching thường cần `useCursorFetch=true`, server prepared statements và positive fetch size; có streaming mode riêng ở một số versions/configs. | Driver version/flags, server prepared statement support, connection bị chiếm khi stream, query timeout. |
| **SQL Server Microsoft JDBC Driver** | `responseBuffering=adaptive` và streaming ResultSet behavior theo driver; `fetchSize` không cùng nghĩa với pgJDBC. | Server cursor/resultset type, adaptive buffering, memory usage và isolation. |
| **Oracle JDBC** | Row prefetch và `setFetchSize` ảnh hưởng số rows mỗi fetch; cursor/resultset behavior và LOB fetching có tính chất riêng. | Oracle driver/row prefetch, LOB size, session fetch options, resource lifetime. |
| **H2/SQLite JDBC trong test** | Behavior cursor/buffering khác, nhiều khi toàn result materialized. | Không dùng kết quả memory/cursor từ test DB thay chứng cứ production driver. |

**Lưu ý BigQuery:** không coi một GoogleSQL client hoặc BigQuery Storage Read API là JDBC fetch-size semantics tương tự PostgreSQL; BigQuery thường có query jobs và page/read APIs khác. Bài này tập trung Java JDBC vào RDBMS, không giả mọi data store có một server cursor giống nhau.

### 6.2. MySQL streaming đặc thù

Với một số versions Connector/J, `useCursorFetch` và `useServerPrepStmts` phải được cấu hình cho cursor fetch với positive fetch size; một cơ chế legacy dùng special fetch size value (như `Integer.MIN_VALUE`) để stream row by row trong forward-only result sets. Không coi những flags này là portable JDBC hoặc bất biến qua mọi version. Hãy xem **driver manual đúng version** tại thời điểm triển khai, test actual memory, throughput, auto-commit và concurrent statements.

Một result set đang stream trên MySQL connection có thể khiến **không thể chạy query khác trên cùng connection** cho đến khi rows được tiêu thụ/đóng. Không thiết kế validator gọi lookup SQL cùng connection trong `while(rs.next())`; dùng set-based join trước, hoặc bounded reference snapshot/connection riêng có pool budget.

### 6.3. SQL Server response buffering và TDS

Microsoft JDBC Driver có adaptive response buffering để tránh nạp mọi result vào JVM trong nhiều trường hợp. Nhưng actual behavior còn phụ thuộc statement options, result types, LOB access và server cursor settings. Không bật `setFetchSize(500)` rồi tuyên “server giữ đúng 500 rows” vì driver có thể fetch/buffer theo TDS packets hoặc internal strategies.

### 6.4. Oracle prefetch và LOB

Prefetch 100 rows chỉ có lợi nếu rows vừa phải. Một row chứa large CLOB/BLOB có thể làm memory tăng đáng kể hoặc cần streaming `Reader/InputStream` riêng. Không giữ LOB streams sau khi cursor/resultset đóng. Với DQ rules chỉ cần structural metrics, tránh chọn full payload/LOB khi có thể dùng SQL extraction/typed columns có quyền và snapshot.

### 6.5. Nguyên tắc thử driver bằng chứng

Một phiếu kiểm driver nên lưu:

~~~text
engine + server version
JDBC driver artifact + version
JDBC URL properties (redacted)
resultset type / concurrency
autoCommit / transaction isolation / readOnly
fetchSize / network timeout / query timeout
SQL query revision + row width + row count
client peak heap / GC / round trips
connection holding time / server resource cost
observed cursor/fetch behavior
DQ result counts + source snapshot + measurement state
~~~

Không ghi credentials/JDBC secrets vào benchmark artifact. Nếu không chứng minh được cursor behavior, kết luận trung thực “cấu hình fetch hint nhưng streaming mode chưa được xác nhận”, không khẳng định chắc chắn.

## 7. Transaction, snapshot và consistency khi đọc nhiều hàng

### 7.1. READ COMMITTED có thể thấy các snapshots khác nhau

Trong PostgreSQL, mỗi statement thông thường dưới `READ COMMITTED` nhận snapshot của riêng statement. Một SELECT đơn stream rows trong một cursor không giống việc chạy 20 câu `SELECT LIMIT/OFFSET` liên tiếp: 20 câu riêng có thể nhìn thấy rows mới committed giữa chừng. Một key mới xuất hiện giữa pages có thể khiến OFFSET skip/duplicate. Ngay cả khi data có `ORDER BY` deterministic, **snapshot drift** vẫn có thể làm set cuối không đại diện một thời điểm nhất quán.

### 7.2. REPEATABLE READ hữu ích nhưng có chi phí

Đọc nhiều queries trong **một PostgreSQL REPEATABLE READ transaction** cung cấp snapshot ổn định cho transaction. Tuy nhiên:

- Transaction đọc dài có thể giữ old row versions lâu, gây vacuum pressure/bloat.
- Connection pool bị chiếm trong suốt lần scan.
- SQL cho expected manifest và raw phải cùng consistency scope; source bên ngoài database vẫn cần snapshot/finality riêng.
- Read replica có thể chậm hơn authoritative source dù snapshot repeatable.
- Không được gọi external systems rồi coi response thuộc cùng DB snapshot.

**Lựa chọn 1:** một transaction ngắn với set-based server-side comparisons/aggregates khi SQL có thể làm tốt. **Lựa chọn 2:** bounded cursor scan trong một transaction có timeout/lease. **Lựa chọn 3:** checkpointed independent keyset chunks trên **immutable versioned source snapshot** (không dựa vào live mutable table). Mỗi giải pháp phải chứng minh coverage và failure recovery.

### 7.3. Khi nào commit, rollback?

Nếu giao dịch chỉ đọc và công việc thành công, `commit()` có thể được dùng để kết thúc transaction rõ ràng; nếu exception hoặc cancellation, `rollback()`. Nhưng **không commit DQ PASS trong cùng transaction chỉ vì SELECT hoàn thành**: rule outcomes, expected manifest/finality, external reference và mandatory executions phải được đối soát.

Nếu dùng read-only transaction, cần biết `Connection.setReadOnly(true)` theo JDBC có thể chỉ là hint/tác động theo driver/DB; nó không thay authorization từ database/role. Trong một system có connection pool, mượn và trả connection đúng scope, không quên reset các settings nếu pool không làm thay. Ví dụ sau dùng connection riêng từ `DataSource` và đóng ngay sau scan.

### 7.4. Snapshot đọc và snapshot nghiệp vụ

~~~text
DB transaction snapshot:
  rows visible to database transaction

Authoritative source snapshot:
  source event batch/offset ranges/manifest version

Reference snapshot:
  FX rate / parent / dimension version used by rule

Business output candidate snapshot:
  exact rows proposed for consumer serving
~~~

`REPEATABLE READ` trên một PostgreSQL session **không** chứng minh source producer đã gửi đủ, không chốt Kafka offsets và không bảo đảm reference service bên ngoài nhất quán. Mỗi DQ decision cần gắn **đúng những snapshot IDs** để tránh dùng PASS trên S1 xác nhận candidate S2.

### 7.5. Transaction isolation không thay check idempotency

Một worker bị retry có thể đọc cùng rows hai lần hoặc job 1 và 2 cùng chạy. `REPEATABLE READ` không tự ngăn:

- Hai worker cùng phát một side effect.
- Hai evaluation attempts tạo duplicate output.
- Quarantine findings được ghi nhiều lần.

Dùng durable unique constraints trên **evaluation ledger** theo `(scope,rule_version,input_snapshot_id)` và/or run id semantics; atomic upsert/outbox khi cần. Retry phải **làm lại an toàn**, không tự “exactly once” chỉ vì transaction đọc ổn định.

## 8. Java 17+: Scope, quyền truy cập và typed parameters

### 8.1. Một scope phải được định nghĩa tường minh

Thay vì hàm `scan(String sql)` chấp nhận arbitrary input, thiết kế `Scope` có tenant, source và business date:

~~~java
import java.time.LocalDate;

public record DqScope(
        String tenantId,
        String sourceSystem,
        LocalDate businessDate,
        String sourceSnapshotId) {

    public DqScope {
        if (tenantId == null || tenantId.isBlank()
                || sourceSystem == null
                || sourceSystem.isBlank()
                || businessDate == null
                || sourceSnapshotId == null
                || sourceSnapshotId.isBlank()) {
            throw new IllegalArgumentException(
                "Incomplete DQ scope/snapshot");
        }
    }
}
~~~

`DqScope` là value object, **không thay authorization**. Trusted security context phải kiểm owner/role/purpose/source/tenant; client không được tự chọn tenant A để đọc records tenant A nếu chưa có quyền.

### 8.2. Bind tham số typed; không nối SQL từ request

**Sai:**

~~~java
String sql = "SELECT * FROM dq_receipts WHERE tenant_id='"
    + userInputTenant + "'"; // SQL injection risk
~~~

**Đúng về cú pháp và data scope:**

~~~java
String sql = """
    SELECT receipt_id,logical_event_id,event_type,
           amount_minor
    FROM dq_receipts
    WHERE tenant_id=?
      AND source_system=?
      AND business_date=?
    ORDER BY receipt_id
    """;

try (PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setString(1,scope.tenantId());
    ps.setString(2,scope.sourceSystem());
    ps.setDate(3,java.sql.Date.valueOf(scope.businessDate()));
    // Execute and consume inside owning Connection scope.
}
~~~

`PreparedStatement` bind **values**, không bind schema/table/column identifiers. Khi cần chọn asset động, trusted catalog phải map approved IDs thành fixed/allowlisted SQL templates; không ghép table name lấy từ HTTP request.

### 8.3. PostgreSQL TEMP tables chỉ tồn tại trong một session

Fixture mục 4 dùng `CREATE TEMP TABLE`. JDBC `DataSource.getConnection()` ở session khác **không nhìn thấy** bảng temp được tạo từ psql session riêng. Để chạy Java lab:

- Tạo fixture **trên chính Connection** dùng để scan, không đóng giữa bước tạo/đọc; hoặc
- Tạo bảng trong một **schema lab riêng** và DataSource được cấp quyền đúng; hoặc
- Viết test fixture loader được tiêm vào cùng transaction/session.

Các classes bên dưới dùng `dq_receipts`; khi chạy thực phải bảo đảm table visibility. Không tự tạo schema production từ Java scan để “sửa” lỗi không thấy temp table.

### 8.4. Tenant filter và quyền truy cập phải cùng đúng

Trong hệ multi-tenant, có thể bổ sung row-level security nhưng vẫn phải bind **full business scope**. Nếu join parent dimension, thêm tenant, source và effective-time join predicates đúng contract. Bỏ tenant equality để query nhanh hơn có thể gây false parent, fanout và data leak.

## 9. Java 17+: bounded scanner với try-with-resources

### 9.1. Dữ liệu trả về chỉ là physical metrics

~~~java
public record RawScanCounts(
        long physicalReceipts,
        long paidPhysicalReceipts,
        long negativePaidPhysicalReceipts,
        long nullAmountPaidPhysicalReceipts) {

    public RawScanCounts {
        if (physicalReceipts < 0 || paidPhysicalReceipts < 0
                || negativePaidPhysicalReceipts < 0
                || nullAmountPaidPhysicalReceipts < 0
                || paidPhysicalReceipts > physicalReceipts) {
            throw new IllegalArgumentException(
                "Invalid raw scan counts");
        }
    }
}
~~~

Tên `PhysicalReceipts` có chủ đích: chúng không đại diện distinct business IDs và không là final DQ denominator khi raw có retries/revisions.

### 9.2. Repository đọc dần trong PostgreSQL transaction

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class PgRawReceiptScanner {
    private PgRawReceiptScanner() {}

    private static final String SQL = """
        SELECT receipt_id,event_type,amount_minor
        FROM dq_receipts
        WHERE tenant_id=?
          AND source_system=?
          AND business_date=?
        ORDER BY receipt_id
        """;

    public static RawScanCounts readAll(
            DataSource dataSource, DqScope scope)
            throws SQLException {
        try (Connection c = dataSource.getConnection()) {
            c.setReadOnly(true);
            c.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ);
            c.setAutoCommit(false);

            try {
                long rows = 0, paid = 0;
                long negative = 0, missingAmount = 0;

                try (PreparedStatement ps =
                         c.prepareStatement(
                            SQL,
                            ResultSet.TYPE_FORWARD_ONLY,
                            ResultSet.CONCUR_READ_ONLY)) {
                    ps.setString(1,scope.tenantId());
                    ps.setString(2,scope.sourceSystem());
                    ps.setDate(
                        3,Date.valueOf(scope.businessDate()));

                    // pgJDBC: transaction + forward-only
                    // + positive fetch size for cursor path.
                    ps.setFetchSize(500);
                    ps.setQueryTimeout(60);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            if (Thread.currentThread()
                                    .isInterrupted()) {
                                throw new SQLException(
                                    "DQ scan interrupted","57014");
                            }
                            rows = Math.addExact(rows,1);
                            String eventType =
                                rs.getString("event_type");
                            if ("PAID".equals(eventType)) {
                                paid = Math.addExact(paid,1);
                                long amount =
                                    rs.getLong("amount_minor");
                                if (rs.wasNull()) {
                                    missingAmount =
                                        Math.addExact(missingAmount,1);
                                } else if (amount < 0) {
                                    negative =
                                        Math.addExact(negative,1);
                                }
                            }
                        }
                    }
                }

                c.commit(); // End read transaction.
                return new RawScanCounts(
                    rows,paid,negative,missingAmount);
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

Kỳ vọng với 9 receipts trong cùng connection/schema lab:

~~~text
physicalReceipts=9
paidPhysicalReceipts=8
negativePaidPhysicalReceipts=1 (E102)
nullAmountPaidPhysicalReceipts=1 (E104)
~~~

Code này **không trả DQ PASS**; nó không xác minh source snapshot ID ở SQL, chưa giải quyết source revisions/conflicts và không thấy expected scopes B/C. Nó là scan primitive được orchestration sử dụng. Production nên pin snapshot tại database/data source và gắn attestation với check run.

### 9.3. SQLException không được chuyển thành count đã đo đủ

Nếu SQL/network fail sau 5 rows, catch rollback rồi **ném lỗi lên controller**:

~~~text
measurement_state = CHECK_ERROR
outcome = UNKNOWN
rows_seen_partial = 5 (diagnostic only)
total_rows = UNKNOWN
release = HOLD when mandatory
~~~

Không trả `new RawScanCounts(5,3,0,0)` như thể đã hoàn tất. `setQueryTimeout(60)` có driver-dependent behavior và không nhất thiết là hard deadline cho toàn quá trình đọc nhiều fetches; cần job lease/deadline/cancellation ở tầng điều phối.

### 9.4. Scanner chỉ đo những gì nó thực sự kiểm

`"PAID".equals(eventType)` an toàn với Java null nhưng **không tự phát hiện event_type=NULL/unknown**. Production phải chạy rule về event_type validity riêng và không lấy raw paid receipts làm eligible business operation count nếu có retries/revisions. Bất kỳ reviewer nào thêm DQ metric mới cần chỉ ra đúng denominator/grain/snapshot.

### 9.5. Connection state với pool

Trong method trên, Connection do scanner mượn và sở hữu, `close()` trả về pool. Pool/driver có chính sách reset `autoCommit/readOnly/isolation/schema/timeZone` riêng; phải kiểm pool configuration/driver. Nếu caller cung cấp và sở hữu connection thì **không** được tự close/commit nó; hoặc dùng API rõ ownership khác. Không tạo static Connection dùng chung cho nhiều worker threads.

## 10. Ánh xạ ResultSet mà không làm mất ý nghĩa NULL

### 10.1. getLong/getInt có bẫy với SQL NULL

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class JdbcNullableValues {
    private JdbcNullableValues() {}

    public static Long nullableLong(
            ResultSet rs, String column)
            throws SQLException {
        long value = rs.getLong(column);
        return rs.wasNull() ? null : value;
    }

    public static Integer nullableInt(
            ResultSet rs, String column)
            throws SQLException {
        int value = rs.getInt(column);
        return rs.wasNull() ? null : value;
    }
}
~~~

Với `ResultSet.getLong("amount_minor")`, SQL NULL cho primitive `0`; `rs.wasNull()` phải gọi ngay sau getter cần kiểm. Nếu không, E104 amount NULL có thể bị xem là **0 hợp lệ**, làm completeness/validity PASS giả. Vấn đề nghiêm trọng hơn khi `invalid_count=NULL` vì checker chưa chạy nhưng Java đưa về 0 rồi tự mở quality gate.

### 10.2. Mô hình DTO đúng logical types

~~~java
import java.time.OffsetDateTime;

public record ReceiptRow(
    long receiptId,
    String logicalEventId,
    Integer sourceRevision,
    String payloadFingerprint,
    String eventType,
    Long amountMinor,
    String currency,
    OffsetDateTime occurredAt,
    OffsetDateTime ingestedAt) {
}
~~~

Với PostgreSQL `timestamptz` và pgJDBC có hỗ trợ JDBC 4.2:

~~~java
ReceiptRow row = new ReceiptRow(
    rs.getLong("receipt_id"),
    rs.getString("logical_event_id"),
    JdbcNullableValues.nullableInt(rs,"source_revision"),
    rs.getString("payload_fingerprint"),
    rs.getString("event_type"),
    JdbcNullableValues.nullableLong(rs,"amount_minor"),
    rs.getString("currency"),
    rs.getObject("occurred_at",OffsetDateTime.class),
    rs.getObject("ingested_at",OffsetDateTime.class)
);
~~~

Đoạn code nằm **bên trong** scope ResultSet đang mở. `OffsetDateTime` biểu diễn instant + offset, nhưng không chứa IANA timezone ID; muốn business day theo `Asia/Ho_Chi_Minh` phải chuyển qua `ZoneId`/calendar policy. Nếu column là SQL `timestamp without time zone` hoặc MySQL DATETIME, đừng tự ánh xạ thành UTC instant khi không có nguồn timezone.

### 10.3. Data finding khác infrastructure failure

~~~java
public enum RecordDecision {
    ACCEPT, WARN, REJECT, QUARANTINE, HOLD
}

public enum MeasurementState {
    COMPLETE,
    PARTIAL_WITH_CONFIRMED_FAIL,
    PENDING,
    CHECK_ERROR,
    MISSING_RESULT
}

public enum RuleOutcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}
~~~

E104 `amount_minor=NULL` → một **data-level missing finding**; mất connection khi fetch record E104 → **CHECK_ERROR/UNKNOWN**, khác nhau. Nếu đã phát hiện E102 amount âm rồi mất kết nối trước khi hoàn thành, biết có ít nhất một confirmed violation nhưng **không biết tổng**; ghi `PARTIAL_WITH_CONFIRMED_FAIL`/`FAIL` theo chính sách, đồng thời ghi cause `CHECK_ERROR` của execution attempt. Không tuyên scan complete.

### 10.4. Java không tự khắc phục dữ liệu conflict

Một callback nhận E103 fingerprint `fp-103-a` rồi E103 `fp-103-b` **không được** chọn “last row wins” chỉ vì record đến sau trong ResultSet. Phải so full `(tenant,source,business ID,revision)` và canonical fingerprint; cùng revision với different payload → `QUARANTINE/HOLD`. Java validation phải bảo toàn evidence và không tự overwrite source row bằng value cuối cùng.

### 10.5. Cẩn thận với string equality và Unicode

Java `String.equals` phân biệt case/code point sequence; SQL collation có thể case-/accent-insensitive. Nếu DQ key canonicalization theo Java nhưng SQL `GROUP BY` theo collation khác, exact distinct count sẽ lệch. Giữ **versioned canonical key** và check byte/codepoint/casefold normalization theo business domain, không giả JDBC làm SQL và Java tự so giống nhau.

### 10.6. Đừng giữ DTO unbounded hoặc raw log

~~~java
// SAI: streaming chỉ trên network, không trên heap.
List<ReceiptRow> all = new ArrayList<>();
while (rs.next()) {
    all.add(mapReceipt(rs)); // grows with total rows
}
~~~

Trả về **summary nhỏ đã xác minh** hoặc stream tới một **bounded sink**. Không log `row.toString()` trên dữ liệu thật vì có thể chứa identifiers, amounts, timestamps, metadata nhạy cảm. Dùng `run_id`, reason code, opaque evidence reference và policy cho phép.

## 11. Stream theo thứ tự business key mà không tạo HashSet vô hạn

### 11.1. Vì sao thứ tự là một phần của thuật toán?

Để phát hiện exact retries và same-revision fingerprint conflicts mà không chứa tất cả event IDs trong `HashMap`, có thể yêu cầu SQL order:

~~~sql
-- PostgreSQL. Null business IDs cần được phân loại riêng.
SELECT logical_event_id,source_revision,
       receipt_id,payload_fingerprint,event_type,
       amount_minor
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id NULLS FIRST,
         source_revision NULLS FIRST,
         receipt_id;
~~~

Nếu rows cùng logical ID nằm liên tiếp, Java có thể giữ **state cho ID hiện hành** và flush khi ID đổi. Nhưng SQL sorting có thể cần disk sort/hash/temporary resources trên server; index phù hợp giúp giảm chi phí. `NULLS FIRST` là PostgreSQL syntax; portability cần dialect adapter.

### 11.2. Group-level streaming phải giữ conflict flag

Một state machine mỗi logical ID:

~~~text
start group for E103
  read receipt4: revision1, fingerprint fp-103-a
  read receipt5: revision1, fingerprint fp-103-b
  classify same-revision conflict
  group_result = QUARANTINE
on next ID:
  persist bounded group summary/evidence
  reset group state
~~~

Nếu một event có hàng triệu receipts/revisions, ngay cả `Map<revision,fingerprint>` mỗi group vẫn có thể to. Cần **mức giới hạn cho revisions per event**, lưu evidence vào durable store hoặc thực hiện SQL group-by trước để chỉ stream aggregated conflict rows. Bounded memory phải được chứng minh với input pathologically large, không chỉ average.

### 11.3. PostgreSQL SQL pre-aggregation cho exact retry/conflict

~~~sql
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_fingerprints,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS missing_fingerprint_rows
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision
ORDER BY logical_event_id,source_revision;
~~~

Kỳ vọng:

- E101/rev1: 2 receipts, 1 fingerprint → **exact retry candidate**.
- E103/rev1: 2 receipts, 2 fingerprints → **same-revision conflict**.
- E105 rev1 và rev2 là **hai source revisions** khác nhau.

`COUNT(DISTINCT fingerprint)` bỏ NULL nên phải đếm missing fingerprint riêng. Không dùng 0 fingerprints để khẳng định all retries identical; đó có thể là **checker/data completeness issue**.

### 11.4. Một group hoàn tất không đồng nghĩa một source hoàn tất

Khi Java flush nhóm E106 cuối cùng, nó đã xử lý hết các rows query trả. Nhưng nếu source manifest B đang PENDING hoặc source C thiếu manifest, **batch overall chưa đầy đủ**. Expected inventory ở cấp source/tenant/day được kiểm **ngoài** ResultSet raw.

### 11.5. ORDER BY full-key tránh lẫn data sau migration

Nếu event key unique chỉ trong tenant/source/date, query scope phải đúng trước khi group; nếu grouping cross-tenant, order phải chứa tenant/source/date và logical ID. Collation khác có thể làm `'abc'` và `'ABC'` cạnh nhau hoặc so bằng nhau; canonicalization phải thống nhất với semantic identity. Nếu SQL order khác Java comparator, không được giả sorted streaming hợp lệ.

## 12. Keyset pagination: một cách đọc theo lô khác

### 12.1. OFFSET và keyset khác bản chất

~~~sql
-- PostgreSQL: OFFSET có thể phải đi qua nhiều rows.
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY receipt_id
OFFSET 1000000 LIMIT 500;

-- Keyset theo receipt_id stable trong một immutable snapshot:
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND receipt_id > 1000
ORDER BY receipt_id
LIMIT 500;
~~~

OFFSET lớn có thể cần skip nhiều rows trước page cần lấy; keyset dùng predicate theo last key có thể hiệu quả với index. Nhưng **keyset không tự tạo consistent snapshot**: nếu rows mới chèn với key nhỏ hơn last cursor hoặc bị xóa/cập nhật giữa pages, bạn có thể skip/miss so với một as-of. Cần immutable input snapshot, pinned cutoff, hoặc transaction-level snapshot khi phù hợp.

### 12.2. Cursor phải phản ánh ORDER BY đầy đủ

Nếu order `(business_date,logical_event_id,source_revision,receipt_id)`, cursor chỉ có `receipt_id` là sai. Với PostgreSQL composite comparison:

~~~sql
-- Pattern trên full identity order, khi các cột NOT NULL.
SELECT business_date,logical_event_id,
       source_revision,receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND (
       business_date,logical_event_id,
       source_revision,receipt_id
      ) > (
       DATE '2026-12-09','E103',1,5
      )
ORDER BY business_date,logical_event_id,
         source_revision,receipt_id
LIMIT 500;
~~~

**Giới hạn quan trọng:** row comparison với NULL không cho thứ tự hoàn chỉnh như `NULLS FIRST`; sample trên giả khóa cursor non-NULL. Nếu source raw có null business ID/revision, cần **phân loại invalid keys trước** hoặc dùng total-order encoding có null markers, không âm thầm skip. Khi business_date constant, có thể rút thành `(logical_event_id,revision,receipt_id)`, nhưng vẫn phải giữ mọi tie-breakers.

### 12.3. Java 17+ một page có query template cố định

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class PgReceiptPages {
    private PgReceiptPages() {}

    public static List<Long> readReceiptIdsPage(
            Connection connection,
            DqScope scope,
            Long afterReceiptId,
            int pageSize) throws SQLException {
        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException(
                "Page size must be 1..1000");
        }
        if (afterReceiptId != null
                && afterReceiptId < 0L) {
            throw new IllegalArgumentException(
                "Negative cursor not allowed");
        }

        final String base = """
            SELECT receipt_id
            FROM dq_receipts
            WHERE tenant_id=?
              AND source_system=?
              AND business_date=?
            """;
        final String sql = base +
            (afterReceiptId == null
                ? " ORDER BY receipt_id LIMIT ?"
                : " AND receipt_id > ?"
                  + " ORDER BY receipt_id LIMIT ?");

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setString(1,scope.tenantId());
            ps.setString(2,scope.sourceSystem());
            ps.setDate(
                3,Date.valueOf(scope.businessDate()));
            int i = 4;
            if (afterReceiptId != null) {
                ps.setLong(i++,afterReceiptId);
            }
            ps.setInt(i,pageSize);
            ps.setQueryTimeout(30);

            List<Long> page = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    page.add(rs.getLong("receipt_id"));
                }
            }
            return List.copyOf(page);
        }
    }
}
~~~

Đoạn code trả **một page có tối đa 1.000 IDs**, không toàn bộ data. `readReceiptIdsPage` sử dụng **Connection do caller sở hữu**, nên cố ý **không đóng/commit connection**; orchestrator phải giữ snapshot, duyệt các pages đến khi kết thúc, kiểm page count và source manifest trước khi gọi scan complete. Không tạo một triệu `List` bằng cách cộng mọi pages lại.

### 12.4. Page boundary và row-count correctness

Ví dụ pageSize3 trên 9 receipts:

~~~text
page1: receipt IDs 1,2,3 -> cursor3
page2: 4,5,6 -> cursor6
page3: 7,8,9 -> cursor9
page4: [] -> end-of-query
~~~

Điều này chỉ đúng khi snapshot/row visibility ổn định; nếu giữa page1/page2 có insert với receipt_id2.5 hoặc một source correction làm update sort key, keyset có thể miss/duplicate. Nếu receipt IDs auto-generated increasing nhưng late upstream events vẫn có earlier business date, không thể suy source finality từ current max ID.

### 12.5. Đừng dùng page count làm completeness denominator

Một run đọc 3 pages nhưng page3 bị lỗi có thể có `rows_seen_partial=6`; không dùng `last_cursor=6` để suy “6/6 business keys PASS”. Page cursor là **technical progress marker**, không phải business completeness evidence. Muốn restart, lưu stable snapshot ID, query/rule version, cursor và per-chunk acceptance atomically; replay idempotently và reconcile final expected set.

## 13. Chia chunks, checkpoint và crash recovery

### 13.1. Một checkpoint đúng chứa gì?

~~~text
job_id / run_id / attempt_id
tenant/source/business period
source_snapshot_id / reference_snapshot_id
rule_id / rule_version / policy_version
query_revision / parameter types / collation
chunk_lower_bound / chunk_upper_bound
last_processed_full_key (if ordered)
chunk_result_state / finding-ledger checkpoint
processed_unique_chunk_id
checked_at / worker lease token / fencing generation
~~~

Một row `last_receipt_id=600` **không đủ**: sau restart, source có thể đã thêm event ID nhỏ hơn 600 vào snapshot live, hoặc policy/reference đã đổi. Checkpoint đúng phải gắn **immutable/pinned snapshot** và kết quả đã lưu.

### 13.2. Commit cursor trước metrics gây mất dữ liệu

~~~text
read rows 1..500
persist last_cursor=500
process fails before writing finding for row 470
restart from 501
row 470 was never evaluated
~~~

Checkpoint tiến trước durable DQ findings. Thiết kế an toàn:

~~~text
1. Read a deterministic chunk on immutable snapshot.
2. Derive findings and measured coverage for chunk.
3. Commit findings + chunk completion + next cursor atomically
   in a durable output ledger, or use idempotent keys
   with transactional outbox/replay reconciliation.
4. Only then acknowledge chunk completion.
5. Retry incomplete chunks using same semantic version.
~~~

Nếu source và DQ output ở hai databases hoặc có external side effects, một local JDBC transaction **không atomic trên cả hai**. Cần idempotent operation keys, durable ledger và reconciliation; không hứa exactly once chỉ vì cursor stable.

### 13.3. Chunk range dùng half-open bounds

~~~text
chunk1: receipt_id >= 1 AND receipt_id < 4
chunk2: receipt_id >= 4 AND receipt_id < 7
chunk3: receipt_id >= 7 AND receipt_id < 10
~~~

Chia theo hash bucket của business key cũng được nếu hash algorithm, bucket-count, normalization và version **ổn định** giữa retries; không đổi số buckets giữa chừng mà chưa invalidate work manifest. Key gaps không tự là missing source events; expected source registry quyết định membership.

### 13.4. Các receipts cùng business ID có thể qua nhiều chunks

Chia theo receipt_id có thể làm E101 retry, E103 conflicting fingerprints và E105 revisions rơi vào các chunks khác nhau. Tính distinct IDs riêng từng chunk rồi **cộng** có thể double-count. Có hai hướng:

- Shard theo **business key** được chuẩn hóa có version để mọi revisions của một ID về cùng owner chunk; hoặc
- Stage durable per-key results rồi làm **global reconciliation** sau khi đọc receipt chunks.

Không gọi global uniqueness/completeness PASS sau khi các chunks riêng rẽ hoàn tất mà chưa kiểm cross-chunk.

### 13.5. Fencing tránh stale workers ghi đè

Nếu worker A timeout, scheduler giao chunk cho worker B; sau đó A tỉnh lại và cũng ghi result. Lease generation/fencing token + unique chunk/semantic evaluation keys giúp reject stale writer. Run states:

~~~text
PENDING -> LEASED -> RUNNING -> PREPARED
  -> COMMITTED -> VERIFIED

timeout or JDBC error -> RETRYABLE_ERROR / CHECK_ERROR
stale lease result -> REJECT_STALE_RESULT
~~~

Durability nằm trong task/evaluation ledger, **không** trong transaction JDBC đọc lâu. Không để `Connection` mở trong khi chờ worker lease.

### 13.6. Bounded buffers và backpressure

~~~text
read window: up to 500 receipts in client memory
validation: deterministic CPU-only rules, bounded state
finding buffer: at most 200 safe finding references
flush: separate bounded output transaction/pool
checkpoint: persisted with chunk results
~~~

Một `LinkedBlockingQueue` không giới hạn giữa reader và writer có thể OOM dù reader dùng server cursor. Dùng bounded queues/permits và explicit backpressure; kiểm per-worker memory và aggregate pool budget. Source read và output write qua hai DB connections **không** tự atomic; idempotent replay và final exact reconciliation vẫn bắt buộc.

## 14. JDBC executeBatch() không phải batch read

### 14.1. addBatch/executeBatch dùng cho ghi

~~~java
// Fragment ghi finding ledger ở connection đầu ra riêng.
// Bảng, indexes, rights và idempotency policy đã được tạo trước.
String sql = """
    INSERT INTO dq_finding_ledger
      (evaluation_id,rule_id,logical_event_id,reason_code)
    VALUES (?,?,?,?)
    ON CONFLICT (
      evaluation_id,rule_id,logical_event_id,reason_code
    ) DO NOTHING
    """;

try (PreparedStatement ps =
         outputConnection.prepareStatement(sql)) {
    for (Finding f : boundedFindings) {
        ps.setString(1,f.evaluationId());
        ps.setString(2,f.ruleId());
        ps.setString(3,f.logicalEventId());
        ps.setString(4,f.reasonCode());
        ps.addBatch();
    }
    int[] updates = ps.executeBatch();
    // Verify durable output transaction and coverage.
}
~~~

PostgreSQL-specific fragment: `Finding`, `outputConnection`, `boundedFindings` là các inputs đã được quản lý ở scope khác. Trong production unique key thường cần **tenant/source/input snapshot/rule version** hoặc semantic versioning; `ON CONFLICT DO NOTHING` có thể che payload conflicts nếu unique key thiếu thông tin. Không coi một finding bị bỏ qua là acceptable nếu cùng key mà reason/evidence khác.

### 14.2. BatchUpdateException và partial updates

`executeBatch()` có thể trả update counts hoặc `SUCCESS_NO_INFO`, và có thể ném `BatchUpdateException` với partial update counts. Autocommit/driver/transaction quyết định statements nào đã thành công trước lỗi. Không dựa một array counts để tuyên “tất cả findings đã durable”; commit, read back chunk IDs, kiểm output ledger và reprocess idempotently.

### 14.3. Đừng ghi output bằng statement khác trong streaming connection

Một số drivers chặn statements khác khi ResultSet đang stream; trên PostgreSQL read-only transaction cũng không cho writes. Một mô hình phù hợp:

~~~text
SOURCE:
  read-only JDBC connection with bounded cursor

OUTPUT:
  separate connection/transaction for durable DQ finding chunks

CONTROLLER:
  pinned source snapshot + idempotent output keys
  checkpoint atomicity + final keyset reconciliation
~~~

Không “sửa” sự cố statement bằng việc bật auto-commit trên source connection rồi mất cursor/snapshot consistency.

## 15. Nguồn hoàn toàn vắng vẫn phải được kiểm

### 15.1. Expected-left thay vì observed-left

~~~sql
-- PostgreSQL: fixture mục 4.
WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(*) AS physical_receipts,
         COUNT(DISTINCT logical_event_id)
           AS observed_business_ids
  FROM dq_receipts
  WHERE business_date=DATE '2026-12-09'
  GROUP BY tenant_id,source_system,business_date
)
SELECT e.tenant_id,e.source_system,e.business_date,
       m.manifest_state,m.source_snapshot_id,
       m.expected_distinct_keys,
       COALESCE(o.physical_receipts,0)
         AS physical_receipts,
       COALESCE(o.observed_business_ids,0)
         AS observed_business_ids,
       CASE
         WHEN m.tenant_id IS NULL THEN 'MISSING_MANIFEST'
         WHEN m.manifest_state <> 'COMPLETE' THEN 'PENDING'
         WHEN m.expected_distinct_keys IS NULL
           THEN 'UNKNOWN_EXPECTED_COUNT'
         WHEN COALESCE(o.observed_business_ids,0)
              = m.expected_distinct_keys
           THEN 'COUNT_MATCH_NEEDS_KEYSET_AND_RULE_CHECK'
         ELSE 'COUNT_MISMATCH'
       END AS check_stage
FROM dq_expected_scopes AS e
LEFT JOIN dq_source_manifest AS m
  ON m.tenant_id=e.tenant_id
 AND m.source_system=e.source_system
 AND m.business_date=e.business_date
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.business_date=e.business_date
WHERE e.required
ORDER BY e.tenant_id;
~~~

Kỳ vọng:

- **A:** 9 physical receipts, 6 business IDs, expected6 → `COUNT_MATCH_NEEDS_KEYSET_AND_RULE_CHECK`, **không** PASS vì conflict/validity.
- **B:** 0 observed, manifest PENDING → `PENDING/UNKNOWN`.
- **C:** 0 observed, required manifest absent → `MISSING_MANIFEST/UNKNOWN`.

Java scanner chỉ duyệt raw rows của A **không biết** B/C phải tồn tại. Controller phải có expected source inventory, khởi tạo mandatory rule expectations kể cả khi source không gửi một dòng nào và đối chiếu expected-vs-executed checker coverage.

### 15.2. Distinct COUNT không chứng minh keyset đúng

~~~sql
WITH actual AS (
  SELECT DISTINCT tenant_id,source_system,business_date,
         logical_event_id
  FROM dq_receipts
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
    AND logical_event_id IS NOT NULL
),
missing AS (
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  EXCEPT SELECT * FROM actual
),
extra AS (
  SELECT * FROM actual
  EXCEPT
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT 'MISSING' AS difference,* FROM missing
UNION ALL
SELECT 'EXTRA' AS difference,* FROM extra
ORDER BY difference,logical_event_id;
~~~

Kỳ vọng 0 missing/extra **raw IDs** cho A, nhưng E103 conflicted nên raw presence chưa thành usable accepted data. Source raw completeness, mandatory rule coverage và curated-data readiness là **ba kết luận khác nhau**.

### 15.3. NULL business key là finding riêng

~~~sql
SELECT COUNT(*) FILTER (
         WHERE logical_event_id IS NULL
       ) AS null_business_keys,
       COUNT(*) FILTER (
         WHERE source_revision IS NULL
       ) AS null_revision_rows,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS null_fingerprint_rows
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09';
~~~

Kỳ vọng 0/0/0 trên fixture. Một mutation cần chèn invalid NULL key để chứng minh `COUNT(DISTINCT)` không được dùng che rows lỗi. `NOT IN (SELECT key FROM raw)` có nullable subquery có thể trả UNKNOWN, dẫn tới missing keys bị bỏ.

### 15.4. COMPLETE expected0 khác source im lặng

Nếu authoritative manifest xác nhận `expected_distinct_keys=0` và observed0, đó là `COMPLETE_ZERO`; tỷ lệ `0/0` undefined/N/A, không tự 100%. Nếu manifest absent/PENDING hoặc checker error, 0 observed là `UNKNOWN`, không phải PASS.

## 16. Uniqueness: retry, revision và conflict

### 16.1. Per-revision fingerprint checks

~~~sql
-- PostgreSQL. Đếm missing fingerprint riêng.
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_fingerprints,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS null_fingerprints
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision
ORDER BY logical_event_id,source_revision;
~~~

E101/revision1: 2 receipts cùng fingerprint; E103/revision1: 2 fingerprints → **CONFLICT**. E105 rev1/rev2 là hai source revisions, không tự là duplicate business effect. Source contract phải xác nhận revision ordering và payload canonicalization.

### 16.2. Không dùng “last receipt wins” khi có conflict

~~~sql
-- NGUY HIỂM nếu chưa phân loại same-revision conflict.
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,logical_event_id
)
  logical_event_id,amount_minor,source_revision
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY tenant_id,source_system,business_date,
         logical_event_id,source_revision DESC,
         receipt_id DESC;
~~~

Query trên chọn E103 amount301 vì receipt5 đến sau, nhưng đó là **same-revision payload conflict**, không phải một correction hợp lệ. Không dùng transaction isolation/ORDER BY để “giải” conflict nghiệp vụ.

### 16.3. Tạo logical current candidates sau conflict check

~~~sql
WITH per_revision AS (
  SELECT tenant_id,source_system,business_date,
         logical_event_id,source_revision,
         COUNT(DISTINCT payload_fingerprint)
           AS fingerprints,
         COUNT(*) FILTER (
           WHERE payload_fingerprint IS NULL
         ) AS null_fingerprints
  FROM dq_receipts
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  GROUP BY tenant_id,source_system,business_date,
           logical_event_id,source_revision
),
bad_event AS (
  SELECT DISTINCT tenant_id,source_system,business_date,
         logical_event_id
  FROM per_revision
  WHERE logical_event_id IS NULL
     OR source_revision IS NULL
     OR fingerprints <> 1
     OR null_fingerprints > 0
),
good_receipts AS (
  SELECT r.*
  FROM dq_receipts AS r
  WHERE r.tenant_id='A'
    AND r.source_system='CHECKOUT'
    AND r.business_date=DATE '2026-12-09'
    AND r.logical_event_id IS NOT NULL
    AND r.source_revision IS NOT NULL
    AND NOT EXISTS (
      SELECT 1
      FROM bad_event AS b
      WHERE b.tenant_id=r.tenant_id
        AND b.source_system=r.source_system
        AND b.business_date=r.business_date
        AND b.logical_event_id=r.logical_event_id
    )
),
current_event AS (
  SELECT DISTINCT ON (
    tenant_id,source_system,business_date,logical_event_id
  )
    logical_event_id,event_type,amount_minor,currency,
    source_revision,receipt_id
  FROM good_receipts
  ORDER BY tenant_id,source_system,business_date,
           logical_event_id,source_revision DESC,
           receipt_id DESC
)
SELECT * FROM current_event ORDER BY logical_event_id;
~~~

Kỳ vọng 5 current candidates E101/E102/E104/E105/E106; E103 bị HOLD. Đây là selection **chưa áp business validity/accuracy**; E102 âm, E104 missing amount vẫn là vi phạm. `DISTINCT ON` là PostgreSQL-specific; chọn revision cao nhất đòi source revision contract có thứ tự đáng tin.

### 16.4. Exact retry không phải double charge

Hai E101 physical receipts không chứng minh business đã tạo hai payment charges. Cần external operation ledger/provider attestation theo business operation identity, tránh suy “exactly once” từ JDBC fetch/transaction/dedup raw. External effects không nằm trong atomic transaction chỉ đọc.

## 17. Validity và completeness trên current candidates

### 17.1. Điều kiện minh họa

Giả sử business contract yêu cầu `PAID` có `amount_minor >= 0`; `REFUND` có policy khác, có thể âm. Với 4 PAID current candidates sau khi giữ E103 conflict:

~~~text
E101 PAID 100  -> valid
E102 PAID -5   -> invalid
E104 PAID NULL -> missing required
E105 PAID 1000 -> valid corrected revision
E103 HELD conflict -> NOT verified current candidate
~~~

`eligible_paid_current=4` là mẫu số của **rule đo current nonconflicted PAID candidates**, khác 8 raw PAID receipts. Tổng release vẫn FAIL/HOLD vì E103 conflict và E102/E104 violations.

### 17.2. Query đếm theo business current candidate

~~~sql
-- PostgreSQL: minh họa after-current-selection rule.
WITH current_candidates(
  logical_event_id,event_type,amount_minor
) AS (
  VALUES ('E101','PAID',100::BIGINT),
         ('E102','PAID',-5::BIGINT),
         ('E104','PAID',NULL::BIGINT),
         ('E105','PAID',1000::BIGINT),
         ('E106','REFUND',-70::BIGINT)
)
SELECT
  COUNT(*) FILTER (
    WHERE event_type='PAID'
  ) AS eligible_paid_ids,
  COUNT(*) FILTER (
    WHERE event_type='PAID' AND amount_minor IS NULL
  ) AS missing_paid_amount_ids,
  COUNT(*) FILTER (
    WHERE event_type='PAID' AND amount_minor < 0
  ) AS negative_paid_amount_ids
FROM current_candidates;
~~~

Kỳ vọng `eligible_paid_ids=4`, `missing_paid_amount_ids=1`, `negative_paid_amount_ids=1`. CTE VALUES mô phỏng output current stage; production phải lấy từ verified current query/ledger đã phân loại conflicts. Không bỏ `amount_minor IS NULL` khỏi denominator chỉ vì toán tử `<0` trả UNKNOWN.

### 17.3. Phân biệt outcome với trạng thái đo

| Tình huống | Measurement state | Rule outcome |
| --- | --- | --- |
| Quét đủ, không violation | `COMPLETE` | `PASS` |
| Quét đủ, E102 negative | `COMPLETE` | `FAIL` |
| Một phần thấy E102 rồi timeout | `PARTIAL_WITH_CONFIRMED_FAIL` + SQL failure evidence | `FAIL`, total UNKNOWN |
| B chưa manifest finality | `PENDING` | `UNKNOWN` |
| C expected nhưng không có manifest | `MISSING_RESULT`/`PENDING` | `UNKNOWN` |
| Checker mất kết nối/quyền | `CHECK_ERROR` | `UNKNOWN` |
| Optional field không áp dụng | `COMPLETE` với `NOT_APPLICABLE` per rule | Không cộng vào eligible denominator |

Một confirmed critical violation có thể **chặn release** dù full count chưa biết; nhưng không được bịa “tổng lỗi = 1” nếu cursor chưa chạy hết.

### 17.4. Java classifier đơn giản, không được throw vì data lỗi

~~~java
public enum AmountState {
    PASS, MISSING, NEGATIVE, NOT_APPLICABLE
}

public final class DqAmountRule {
    private DqAmountRule() {}

    public static AmountState classify(
            String eventType, Long amountMinor) {
        if (!"PAID".equals(eventType)) {
            return AmountState.NOT_APPLICABLE;
        }
        if (amountMinor == null) {
            return AmountState.MISSING;
        }
        return amountMinor < 0L
            ? AmountState.NEGATIVE
            : AmountState.PASS;
    }
}
~~~

Đoạn classifier này **giả định** eventType đã được validate ở rule khác. Nếu eventType=NULL/unknown, không được gán NOT_APPLICABLE rồi bỏ row khỏi overall validity scope; production phải có separate `EVENT_TYPE_REQUIRED/VALID_ENUM` rule và đưa `UNKNOWN_EVENT_TYPE` vào checker coverage.

## 18. Accuracy: JDBC đọc theo lô nhưng phải so với nguồn tham chiếu

### 18.1. Validity không thay thế accuracy

Giả sử ledger là nguồn độc lập với `dq_receipts`, được pin tại reference snapshot `LEDGER-S1`. E102 có `PAID amount=-5`, không đạt validity rule, nhưng nếu ledger cũng ghi -5 thì phép so accuracy có thể khớp. Ngược lại E105 corrected amount1000 có thể không khớp ledger expected950. **Một giá trị hợp định dạng và không âm chưa chắc chính xác.**

~~~sql
-- PostgreSQL fixture. E103 chưa được đo accuracy:
-- nó đang HOLD do conflicting same-revision payloads.
CREATE TEMP TABLE dq_authoritative_amount (
  logical_event_id TEXT PRIMARY KEY,
  expected_amount_minor BIGINT NOT NULL,
  expected_currency TEXT NOT NULL,
  reference_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_authoritative_amount VALUES
 ('E101',100,'VND','LEDGER-S1'),
 ('E102',-5,'VND','LEDGER-S1'),
 ('E104',400,'VND','LEDGER-S1'),
 ('E105',950,'VND','LEDGER-S1'),
 ('E106',-70,'VND','LEDGER-S1');
~~~

Đây là reference fixture cho **một tenant/source/day đã xác định**; production cần compound identity đầy đủ, reference finality/effective-time và currency/amount-unit semantics. Không chép raw amount sang “reference” rồi tuyên nó chính xác.

### 18.2. So giá trị theo business key và nullable state

~~~sql
-- Ví dụ nhận current candidates sau conflict handling.
WITH current_candidates(
  logical_event_id,event_type,amount_minor,currency
) AS (
  VALUES ('E101','PAID',100::BIGINT,'VND'),
         ('E102','PAID',-5::BIGINT,'VND'),
         ('E104','PAID',NULL::BIGINT,'VND'),
         ('E105','PAID',1000::BIGINT,'VND'),
         ('E106','REFUND',-70::BIGINT,'VND')
),
ledger AS (
  SELECT * FROM dq_authoritative_amount
  WHERE reference_snapshot_id='LEDGER-S1'
),
diff AS (
  SELECT COALESCE(c.logical_event_id,l.logical_event_id)
           AS logical_event_id,
         CASE
           WHEN c.logical_event_id IS NULL
             THEN 'MISSING_CURRENT_SOURCE'
           WHEN l.logical_event_id IS NULL
             THEN 'EXTRA_CURRENT_SOURCE'
           WHEN c.amount_minor IS NULL
             THEN 'MISSING_REQUIRED_AMOUNT'
           WHEN c.currency IS NULL
             THEN 'MISSING_REQUIRED_CURRENCY'
           WHEN c.amount_minor IS DISTINCT FROM
                l.expected_amount_minor
             THEN 'AMOUNT_MISMATCH'
           WHEN c.currency IS DISTINCT FROM
                l.expected_currency
             THEN 'CURRENCY_MISMATCH'
           ELSE 'PASS'
         END AS status
  FROM current_candidates AS c
  FULL OUTER JOIN ledger AS l
    ON l.logical_event_id=c.logical_event_id
)
SELECT * FROM diff
WHERE status <> 'PASS'
ORDER BY logical_event_id;
~~~

Kỳ vọng E104 `MISSING_REQUIRED_AMOUNT` và E105 `AMOUNT_MISMATCH`. E103 không có trong current candidates do source conflict; phải ghi `NOT_EVALUABLE/PENDING_CONFLICT` riêng trong evaluation ledger, **không** xóa E103 khỏi expected source keys hoặc coi nó đã PASS. E102 có thể accuracy-equal nhưng validity FAIL.

### 18.3. N+1 query sẽ chiếm connection quá lâu

Nếu JDBC duyệt một triệu receipts rồi gọi `SELECT ledger_amount WHERE id=?` từng dòng, sẽ tạo một triệu database round trips và có thể giữ nguồn cursor/transaction rất lâu. Khi cùng DB và source/reference snapshots tương thích, ưu tiên **set-based JOIN/anti-join**; nếu ledger nằm ngoài, dùng reference snapshot đã được cấp quyền và versioned/bounded lookup. Đừng gọi HTTP từng row trong read transaction, nhất là khi source có kết nối tối đa thấp.

## 19. Consistency: parent reference và temporal join

### 19.1. Một parent chưa tìm thấy có thể vẫn đang chờ

~~~sql
CREATE TEMP TABLE dq_customer_link (
  logical_event_id TEXT PRIMARY KEY,
  customer_ref TEXT NOT NULL
);

INSERT INTO dq_customer_link VALUES
 ('E101','C1'),('E102','C2'),('E104','C4'),
 ('E105','C5'),('E106','C6');

CREATE TEMP TABLE dq_customer_reference (
  customer_ref TEXT PRIMARY KEY,
  valid_from DATE NOT NULL,
  valid_to DATE NOT NULL,
  CHECK (valid_to > valid_from)
);

INSERT INTO dq_customer_reference VALUES
 ('C1',DATE '2026-01-01',DATE '2027-01-01'),
 ('C2',DATE '2026-01-01',DATE '2027-01-01'),
 ('C4',DATE '2026-01-01',DATE '2027-01-01'),
 ('C5',DATE '2026-01-01',DATE '2027-01-01');

SELECT l.logical_event_id,l.customer_ref,
       CASE WHEN p.customer_ref IS NULL
              THEN 'UNRESOLVED_PARENT'
            ELSE 'PARENT_MATCHED'
       END AS reference_state
FROM dq_customer_link AS l
LEFT JOIN dq_customer_reference AS p
  ON p.customer_ref=l.customer_ref
 AND DATE '2026-12-09' >= p.valid_from
 AND DATE '2026-12-09' < p.valid_to
ORDER BY l.logical_event_id;
~~~

E106/C6 chưa match. Nếu authoritative customer reference snapshot còn `PENDING`, result chỉ là `PENDING_REFERENCE`; khi finality xác nhận mà C6 vẫn không có thì mới là confirmed orphan. `LEFT JOIN` giữ row child còn thiếu; nếu dời predicate `p.valid_from` ra ngoài `WHERE`, chính các rows cần báo lỗi có thể biến mất.

### 19.2. SCD validity overlaps và fanout

Với Slowly Changing Dimension, có thể một child match hai parent versions chồng nhau. Phải đếm matched parent versions: 0 = missing/pending, 1 = hợp lệ, trên 1 = `AMBIGUOUS_PARENT_OVERLAP`. Thêm `LIMIT 1` hoặc chọn random parent để query nhanh hơn là **đổi ngữ nghĩa**, không phải tối ưu.

### 19.3. Không cross-tenant JOIN khi dùng JDBC service account

Trong production, foreign key grain thường chứa tenant, source, business identity và event/reference effective time. Một service account được đọc nhiều tenants càng phải bind tenant scope và join đầy đủ các khóa; không dùng quyền DB rộng làm lý do bỏ điều kiện. Findings và parent refs cũng phải được hạn chế hiển thị theo tenant/role/purpose.

## 20. Timeliness: event instant, ingest instant và ngày nghiệp vụ

### 20.1. Tính elapsed lag theo cùng instant semantics

~~~sql
-- PostgreSQL: TIMESTAMPTZ biểu diễn instants.
SELECT logical_event_id,receipt_id,
       occurred_at,ingested_at,
       EXTRACT(
         EPOCH FROM (ingested_at - occurred_at)
       ) AS ingestion_lag_seconds
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id,receipt_id;
~~~

E106 lag khoảng **15 giờ 05 phút = 54.300 giây**. Với exact retry E101, receipt thứ hai đến chậm hơn receipt đầu. Rule timeliness phải xác định đo **first valid arrival**, **latest revision arrival**, hay **mỗi physical receipt**. Không cộng các độ trễ của retries rồi chia làm average business latency nếu source contract yêu cầu first-arrival SLA.

### 20.2. Java 17: local-day half-open instant bounds

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public final class DqDayWindow {
    private DqDayWindow() {}

    public record InstantRange(
            Instant startInclusive,
            Instant endExclusive) {
        public InstantRange {
            if (startInclusive == null || endExclusive == null
                    || !startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                    "Invalid instant window");
            }
        }
    }

    public static InstantRange localDay(
            LocalDate day, ZoneId zone) {
        if (day == null || zone == null) {
            throw new IllegalArgumentException(
                "Calendar day and zone are required");
        }
        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1)
            .atStartOfDay(zone).toInstant();
        return new InstantRange(start,end);
    }

    public static long elapsedSeconds(InstantRange range) {
        return Duration.between(
            range.startInclusive(),
            range.endExclusive()).getSeconds();
    }
}
~~~

Theo timezone rules kỳ vọng cho `America/New_York`, local day 08/03/2026 dài 23 giờ, local day 01/11/2026 dài 25 giờ. Vì vậy **không** lấy start UTC instant cộng cứng 86.400 giây cho mọi ngày địa phương. `atStartOfDay(zone)` có quy tắc xử lý midnight gap nếu có; domain yêu cầu reject local-time gap/overlap phải kiểm riêng qua `ZoneRules.getValidOffsets` và nguồn offset.

### 20.3. Calendar SLA khác elapsed lag

~~~text
ingestion_lag =
  first_ingested_instant - event_instant

business_readiness_lateness =
  verified_ready_instant - original_business_deadline_instant

business_deadline_instant =
  local calendar deadline resolved using approved business zone
~~~

Backfill sửa E102 sau deadline có thể làm **current validity PASS** nhưng historical `on_time_at_original_deadline` vẫn FAIL. Không thay deadline gốc bằng lần publish mới hoặc dùng `DATE(ingested_at)` để thay business date trong source reconciliation.

### 20.4. Ngày nhận và ngày nghiệp vụ không hoán đổi được

E106 có business_date09 nhưng ingest ngày10. Query chỉ lấy rows `DATE(ingested_at)=business_date` sẽ bỏ E106. Có thể dùng ingestion-time index để tìm newly arrived receipts cần recheck affected business periods, nhưng DQ completeness vẫn phải đối chiếu **business-date expected keys** và source manifest.

### 20.5. JDBC timestamp types

Với PostgreSQL `timestamptz` và pgJDBC, `getObject("occurred_at", OffsetDateTime.class)` được dùng khi driver/JDBC mapping hỗ trợ; lấy `.toInstant()` trước khi tính elapsed lag. Với `timestamp without time zone`, MySQL DATETIME hay SQL Server datetime2, giá trị chỉ là local fields: cần known timezone and offset policy. Không ép về UTC implicit qua `LocalDateTime.atZone(ZoneId.systemDefault())` vì host timezone có thể khác source.

## 21. Phân biệt lỗi dữ liệu với lỗi JDBC, driver và cơ sở dữ liệu

### 21.1. Bảng phân loại lỗi

| Biểu hiện | Data-quality interpretation | Hướng xử lý |
| --- | --- | --- |
| E102 `PAID` amount âm trong row đọc thành công | `VALIDITY_FAIL`, measurement có thể COMPLETE | Finding/REJECT/HOLD theo policy. |
| E104 amount NULL | `COMPLETENESS_FAIL` cho required field | Giữ missing reason, không đổi thành 0. |
| E103 same revision hai fingerprints | `UNIQUENESS/CONSISTENCY_CONFLICT` | Quarantine/hard gate. |
| Source B expected nhưng manifest pending | `PENDING/UNKNOWN` | Chờ finality và retry check. |
| Source C required nhưng manifest vắng | `MISSING_RESULT/UNKNOWN` | Điều tra source registry/manifest. |
| JDBC timeout / connection lost giữa cursor | `CHECK_ERROR/UNKNOWN` | Rollback/close và retry từ snapshot. |
| JDBC cannot cast time value | `CHECK_ERROR` nếu adapter/schema lỗi; `INVALID_TIME` nếu raw value không hợp lệ đã được parse-safe | Phân biệt per-row invalid vs infrastructure mapping failure. |
| Database out of space / permissions | `CHECK_ERROR/UNKNOWN` | Incident/permission remediation; không PASS. |
| Client cancellation | `CANCELLED/UNKNOWN` (run lifecycle) | Cleanup, checkpoint/rerun theo policy. |
| Test không chạy nhưng expected mandatory | `MISSING_RESULT/UNKNOWN` | Block release. |

### 21.2. SQLState và SQLException types

JDBC cung cấp `SQLException.getSQLState()`, `getErrorCode()`, cause, chained exceptions và các subclasses như `SQLTransientException`, `SQLNonTransientException`, `SQLRecoverableException`, `SQLTimeoutException`. Không quyết định retry chỉ bằng một boolean hoặc thông điệp text:

- SQLState class `08` thường chỉ connection exception, nhưng state/driver/server/version cần được xác minh.
- Serialization/deadlock error có thể retry nếu **cùng logical snapshot/operation** và idempotency được bảo vệ.
- Syntax error, thiếu quyền, mismatch schema không nên retry liên tục như transient outage.
- Query timeout có thể do heavy plan, locking, network hoặc service load; cần giới hạn attempts/backoff và alert.
- `BatchUpdateException` có thể chứa partial update counts; check write-side ledger trước retry.

### 21.3. Java: bảo toàn cause và không ngụy tạo success

~~~java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class DqJdbcFailures {
    private static final Logger LOG =
        Logger.getLogger(DqJdbcFailures.class.getName());

    public static void recordFailure(
            String safeRunId, SQLException e) {
        // Never log raw SQL bind values, PII or credentials.
        LOG.log(Level.WARNING,
            "DQ JDBC failure run=" + safeRunId
            + " sqlState=" + e.getSQLState()
            + " vendorCode=" + e.getErrorCode());
        // Persist run_state=CHECK_ERROR, outcome=UNKNOWN,
        // and access-controlled diagnostic reference.
    }
}
~~~

Logger ví dụ không in stack trace/message có thể chứa raw bind values. Trong môi trường có secured logging, stack trace có thể được lưu ở restricted diagnostic sink với redaction/retention. Không ghi raw JDBC URL, tokens, user identifiers vào shared metrics.

### 21.4. Retry có điều kiện, không retry vô hạn

~~~text
max_attempts = reviewed configuration
backoff = exponential with bounded jitter
retry only classified transient/recoverable errors
resume only on pinned source/reference/policy snapshot
idempotent chunk + finding ledger keys required
never assume prior partial effects absent
check lease/fencing token before commit
alert after retry budget exhausted
~~~

Không tự chạy một query sống trên source đã thay đổi rồi append results vào cùng `evaluation_id` cũ; đó có thể là **hai populations khác nhau**. Nếu snapshot thay đổi, tạo new evaluation version hoặc re-evaluate toàn affected scope theo contract.

### 21.5. Query timeout chưa phải job deadline

`setQueryTimeout(30)` có thể chặn/cancel một statement theo driver semantics, nhưng stream nhiều fetches + xử lý consumer + output writes có thể kéo dài lâu hơn. Controller cần **wall-clock deadline**, cancellation token, lease expiration, connection pool acquire timeout và safe interrupt handling. Nếu job hết deadline, ghi `CHECK_ERROR/CANCELLED`, dừng phát hành, đóng statements/connections và requeue đúng scope; không giữ thread âm thầm chạy sau khi task đã báo completed.

### 21.6. Statement.cancel và thread interruption

`Statement.cancel()` gửi yêu cầu hủy, không bảo đảm server đã giải phóng mọi resources tức thì. `Thread.interrupt()` đơn độc không làm tất cả blocking JDBC calls dừng ngay. Thiết kế cancellation có timeout/connection abort theo driver, cleanup đáng tin và không dùng shared connection đang phục vụ request khác. Khi mất kết nối không thể xác định output side effects đã commit, phải readback durable ledger và reconcile trước retry.

## 22. Connection pool, backpressure và giới hạn tài nguyên

### 22.1. Pool không phải bộ đệm vô hạn

Giả sử connection pool tối đa 20, mỗi job JDBC giữ một connection để stream trong 15 phút. Nếu scheduler đồng thời chạy 100 tenants, 80 jobs còn lại có thể phải đợi và ứng dụng khác không lấy được connection. Chỉ tăng pool lên 100 có thể làm database cạn workers/memory/I/O và **giảm throughput tổng**. Phải phối hợp:

~~~text
max_worker_concurrency
source_read_pool_size
output_write_pool_size
connection_acquire_timeout
per-tenant fairness/priority
max transaction duration
query timeout + end-to-end job deadline
bounded read and finding queues
retry budget / jitter / circuit breaker
~~~

Các limits phải được chọn bằng capacity testing trên tải thật và priority của critical DQ gates; không có cấu hình số cố định cho mọi service.

### 22.2. Bounded semaphore trước khi mượn connection

~~~java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

public final class BoundedDqExecutor {
    private final Semaphore slots;

    public BoundedDqExecutor(int maxConcurrentScans) {
        if (maxConcurrentScans < 1) {
            throw new IllegalArgumentException(
                "maxConcurrentScans must be positive");
        }
        this.slots = new Semaphore(
            maxConcurrentScans,true);
    }

    public <T> T withScanSlot(Callable<T> work)
            throws Exception {
        Objects.requireNonNull(work);
        slots.acquire();
        try {
            return work.call(); // Owns and closes its JDBC connection.
        } finally {
            slots.release();
        }
    }
}
~~~

Semaphore này chỉ giới hạn concurrent scans **trong một JVM instance**; nếu 12 pods cùng deploy, global connection cap có thể bị vượt. Hệ phân tán cần distributed work scheduler/lease quotas hoặc pool sizes phối hợp theo toàn deployment. `slots.acquire()` có thể chờ vô hạn; production nên cân nhắc `tryAcquire(timeout)` với deadline/cancellation/priority để không treo request lâu.

### 22.3. DataSource per workload khi cần

Tách **read pool** và **write pool** giúp tránh reader giữ tất cả connections khiến findings không commit được. Nhưng nếu cả hai pool dùng chung database server, phải budget **tổng** số sessions, I/O và memory. Một job có thể chờ output pool trong khi giữ read cursor, gây deadlock-like resource starvation; bounded queue và staged phases giúp tách transactions.

### 22.4. Connection leak detection là tín hiệu, không là cách sửa

Pool leak detection có thể cảnh báo connection checkout quá lâu, nhưng streaming query dài hợp lệ cũng có thể vượt threshold. Không tắt cảnh báo vì “job scan luôn lâu”; thay vào đó đo connection-hold time, statement duration, cursor fetch intervals, idle-in-transaction time và kiểm release đúng exception paths.

### 22.5. Không làm việc lâu trong ResultSet callback

Callback chỉ nên parse/validate đơn giản, cập nhật counters, hoặc đưa **finding reference** vào bounded sink có backpressure. Tránh:

- Gửi email/HTTP per row.
- Đợi bên thứ ba hoặc manual approval.
- Chạy full table scan khác trên cùng connection.
- Serialize một object graph/JSON blob lớn không giới hạn.
- Ghi log toàn bộ row; tracing per row làm overload logging system.
- Retry vô hạn từ callback khi source cursor đang mở.

Chuyển external lookups sang pre-joined reference snapshots hoặc independent bounded stages, lưu replay/idempotency state để duy trì semantics.

### 22.6. Read replica: giảm tải nhưng có thể stale

Đọc DQ trên replica có thể giảm tải primary, nhưng một replica đang lag chưa có snapshot S2 dù candidate output đã build từ S2. `PASS` trên replica S1 **không chứng minh S2 đạt chất lượng**. DQ evaluation phải ghi source snapshot/replica replay position và xác nhận required data đã được replay; nếu không, `PENDING_REFERENCE/CHECK_ERROR` theo nguyên nhân, không tự gọi `PASS`.

## 23. Khi nào nên xử lý bằng SQL thay vì kéo dữ liệu vào Java?

### 23.1. Data profiling aggregates nên cân nhắc pushdown

SQL database có thể thực hiện set-based aggregates, joins và indexes trong môi trường đã có data:

~~~sql
-- PostgreSQL, chỉ physical profiling trong fixture.
SELECT event_type,
       COUNT(*) AS physical_receipts,
       COUNT(*) FILTER (
         WHERE amount_minor IS NULL
       ) AS null_amount_rows,
       COUNT(*) FILTER (
         WHERE amount_minor < 0
       ) AS negative_amount_rows
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY event_type
ORDER BY event_type;
~~~

Kỳ vọng PAID 8 receipts, trong đó 1 null amount và 1 negative, REFUND 1 receipt amount âm. **Không** lấy physical metrics thay business grain. Với millions records, SQL aggregation thường đỡ network/JVM CPU hơn streaming tất cả raw rows chỉ để đếm; nhưng query có `GROUP BY/COUNT(DISTINCT)` vẫn có server CPU/I/O/spill cost và phải đúng snapshot.

### 23.2. Khi streaming Java là hợp lý

Java JDBC theo lô hữu ích khi:

- Rule là một state machine hoặc transformer khó biểu diễn an toàn trong SQL, nhưng data scope/snapshot ổn định.
- Cần dùng approved Java validation library/schema với precise error codes.
- Cần serial canonicalization đã được versioned và Golden tested.
- Cần chuyển bounded records sang một validated staging service có idempotent chunks.
- Database không hỗ trợ function cần thiết và nguồn data có volume được budget.

Ngược lại, nếu chỉ cần `COUNT(NULL)`, `MIN/MAX`, `NOT EXISTS`/`JOIN` và query có thể dùng index tốt, thường nên xem SQL pushdown trước. Đừng dùng Java N+1 queries để thay một join có full tenant/source/date scope.

### 23.3. Lấy first error nhanh khác đếm đủ tất cả errors

~~~sql
-- Early-failure screening trên một scope.
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND event_type='PAID'
  AND (amount_minor IS NULL OR amount_minor < 0)
LIMIT 1;
~~~

Nếu có row, rule **có confirmed failure** và critical gate có thể BLOCK. Nhưng không thể báo `invalid_total=1` nếu đã dừng sau row đầu; tổng lỗi **UNKNOWN** đến khi full scan hoặc exact aggregate hoàn thành. Nếu query timeout trước khi tìm error, không có row ≠ no errors.

### 23.4. Đọc hết ResultSet không bảo đảm Source COMPLETE

Một full table scanner có thể kết thúc thành công khi upstream producer chưa gửi 40% expected IDs. Phải có:

~~~text
authoritative expected source/day scope grid
source manifest state and expected keyset
input snapshot ID/finality
all mandatory rules expected and executed
no critical rule failure
source to candidate keyset reconciliation
evaluation/checker execution evidence
~~~

Nếu thiếu bất cứ mandatory evidence nào, kết quả `PENDING/CHECK_ERROR/MISSING_RESULT` hoặc `FAIL` theo chính sách—không tự “100%” vì query đã duyệt hết rows đã thấy.

### 23.5. SQL plan và JDBC fetch cùng tạo tổng chi phí

Một query có `ORDER BY logical_event_id` mà không có index có thể sort 100 triệu rows trên server **trước** khi client nhận batch đầu tiên; fetchSize500 không giảm sorting cost. Dùng `EXPLAIN (ANALYZE, BUFFERS)` trên lab/safe workload, kiểm partition pruning, sort spills, estimated vs actual cardinality, index/seq scan. `EXPLAIN ANALYZE` thực sự chạy SELECT, và DML nếu áp vào DML, nên không dùng như dry-run cho writes production.

### 23.6. Giới hạn bộ nhớ theo row width, không phải N cố định

Giả sử 500 rows, mỗi decoded DTO 20 KB, chỉ một fetch/buffer đã khoảng 10 MB chưa tính overhead. Nếu 10 workers đồng thời, client memory + driver buffers có thể cao. Đo byte-size distribution (p50/p95/p99), JSON/LOB size, output queue occupancy, GC pause và peak RSS; giới hạn number of wide columns trong projection. Nếu driver materialize whole result, tuning setFetchSize cần được thay bằng driver-specific streaming path hoặc keyset chunks có contract.

## 24. Từ JDBC metrics đến kết quả DATA_QUALITY có chứng cứ

### 24.1. Ba cấp trạng thái khác nhau

| Cấp | Đối tượng | Kết quả |
| --- | --- | --- |
| **Row decision** | Logical event/field | `ACCEPT/WARN/REJECT/QUARANTINE/HOLD` và reason. |
| **Rule evaluation** | Rule/version trên eligible IDs, snapshot | `COMPLETE/PARTIAL/PENDING/CHECK_ERROR/MISSING_RESULT`, counts/outcome. |
| **Product release** | Candidate và mandatory source/rule inventory | `READY/BLOCKED/HOLD` theo hard gates. |

Một JDBC Connection được đóng sạch là operational success, **không làm** E102 negative amount hợp lệ. `COMPLETE/FAIL` là đã đo đủ và thấy data lỗi, còn `CHECK_ERROR/UNKNOWN` nghĩa là checker không có đủ evidence. Hai tình huống cần runbook khác nhau.

### 24.2. Evaluation ledger phải có grain rõ

~~~text
tenant_id / source_system / business_period
input_snapshot_id / reference_snapshot_id
rule_id / rule_version / policy_version
eligibility contract / business-key grain
attempt_id / check_run_id
started_at / completed_at / checked_as_of
eligible_distinct_keys / invalid_distinct_keys
measurement_state / outcome / reason_summary
evidence_ref / authorizing_owner
~~~

Một attempt có thể bị retry nhiều lần. Accepted evaluation cho một scope/rule/snapshot có thể chỉ có một approved current version, nhưng attempt audit phải giữ các lần thử. Không trộn `run_id` (execution) với `event_id` (business event).

### 24.3. NULL count khác zero thật

~~~sql
-- PostgreSQL lab.
CREATE TEMP TABLE dq_rule_results (
  evaluation_id TEXT PRIMARY KEY,
  source_snapshot_id TEXT NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INTEGER NOT NULL,
  measurement_state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  eligible_count BIGINT,
  invalid_count BIGINT,
  CHECK (eligible_count IS NULL OR eligible_count >= 0),
  CHECK (invalid_count IS NULL OR invalid_count >= 0),
  CHECK (
    measurement_state <> 'COMPLETE'
    OR (
      eligible_count IS NOT NULL
      AND invalid_count IS NOT NULL
      AND invalid_count <= eligible_count
    )
  )
);
~~~

`invalid_count=0` chỉ có nghĩa khi `measurement_state='COMPLETE'`, expected population đúng và all mandatory check instances executed. Với `PENDING/CHECK_ERROR`, `invalid_count=NULL` là UNKNOWN; Java phải ánh xạ nullable như mục 10. Schema constraints trên chỉ bảo vệ một phần, không tự chốt source/referential correctness.

### 24.4. Hard gates cần kiểm expected inventory

~~~text
required_sources_covered?
source_manifests_final?
source/current/accepted business keys reconciled?
mandatory_rule_instances_all_present?
no CHECK_ERROR/PENDING for critical rules?
no confirmed critical DQ failures?
reference/policy snapshots match candidate?
historical SLA and privacy checks passed?
~~~

Nếu all required evidence đạt policy thì candidate có thể READY. Nếu critical confirmed violation thì BLOCKED; nếu thiếu evidence thì HOLD/UNKNOWN. Không dùng weighted quality score để bù mất source hoặc critical duplicate business effect.

### 24.5. SQL assertion phải làm CI thất bại thật

~~~sql
-- PostgreSQL lab: cố ý RAISE EXCEPTION vì fixture có
-- E102 negative PAID amount và E104 missing amount.
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM dq_receipts
    WHERE tenant_id='A'
      AND source_system='CHECKOUT'
      AND business_date=DATE '2026-12-09'
      AND event_type='PAID'
      AND (
        amount_minor IS NULL OR amount_minor < 0
      )
  ) THEN
    RAISE EXCEPTION
      'DQ hard gate: PAID amount finding exists';
  END IF;
END
$$;
~~~

Block **cố ý FAIL trong lab**. Một `SELECT mismatches` có thể trả row nhưng client vẫn exit0; trong CI phải propagate SQL errors thành nonzero process status, ví dụ `psql -X -v ON_ERROR_STOP=1`. Assertion này chỉ kiểm một validity rule, chưa thay hoàn chỉnh mandatory source/rule quality gate.

### 24.6. Không chạy checker là MISSING_RESULT

Nếu expected mandatory rule `SOURCE_COMPLETENESS` nhưng Java worker không được schedule, không có result row. Không tính trung bình các results hiện có rồi tuyên tất cả PASS: so exact expected rule instances với actual run/evaluation ledger. `MISSING_RESULT` là thiếu phép đo, không phải “0 lỗi”.

## 25. Quan sát vận hành: đo hiệu năng cùng chất lượng

### 25.1. Những metrics phải có mẫu số và scope

| Metric/SLI | Định nghĩa/điều kiện |
| --- | --- |
| `jdbc_connections_in_use` | Connections đang checkout theo source/output pool. |
| `jdbc_connection_wait_p95` | Thời gian chờ mượn connection, kể cả timeout. |
| `jdbc_statement_execution_p95` | Query revision, driver, dataset và tải tương đương. |
| `jdbc_scan_wall_time_p95` | Fetch + consumer, không chỉ executeQuery. |
| `jdbc_physical_rows_per_second` | Physical rows/s, không là business operations/s. |
| `jdbc_peak_heap_bytes` | Heap/RSS/GC theo worker concurrency. |
| `jdbc_fetch_round_trips` | Số fetch thực nếu driver hỗ trợ telemetry; không đoán rowCount÷fetchSize. |
| `jdbc_transaction_hold_seconds` | Thời gian giữ DB transaction/snapshot. |
| `jdbc_query_timeout_count` | Lỗi checker, không là count bản ghi DQ fail. |
| `jdbc_retry_attempts` | Số attempts, không được cộng như unique business events. |
| `source_manifest_coverage` | Verified final manifests / expected required scopes. |
| `mandatory_rule_coverage` | Completed mandatory evaluations / expected rule instances. |
| `business_key_coverage` | Matched distinct expected keys / expected distinct keys. |
| `invalid_business_key_rate` | Distinct eligible invalid IDs / distinct eligible IDs. |
| `conflicted_event_count` | Logical IDs có same-revision payload conflicts. |
| `last_verified_snapshot_age` | Độ tuổi source snapshot cuối thực sự được kiểm. |
| `source_to_usable_lag` | Ready at vs business deadline. |
| `late_revalidation_lag` | Correction received tới affected-period verification. |

Đừng đo latency p95 chỉ trên runs thành công mà **bỏ** timed-out attempts khỏi dashboard; latency có thể xanh giả vì toàn run khó đã fail. Đặt checker error/coverage ngay cạnh latency. Raw receipt, business key và DQ violation là các mẫu số khác nhau.

### 25.2. Run evidence phục vụ audit

~~~text
safe check_run_id and asset/scope refs
source_snapshot_id / reference_snapshot_id
rule_version / policy_version / SQL revision
JVM and JDBC driver versions
fetch strategy / batch size / resultset type
connection transaction isolation and scope
started_at / ended_at / row progression
physical receipts and distinct ID counts separately
expected and executed source/rule instances
measurement_state / outcome / evidence_ref
~~~

Gắn string `sourceSnapshotId="S1"` vào Java DTO **chưa chứng minh** connection thực đọc data S1; cần source snapshot attestation theo data architecture. Log chỉ safe references và aggregate metrics, không raw PII, tokens, database credentials.

### 25.3. Tenant fairness và read replica lag

Tenant A 100 triệu receipts có thể chiếm mọi connections khiến tenant B nghìn rows không được kiểm đúng hạn. Dùng bounded global work manifests/priority/per-tenant quotas, nhưng kết quả cuối phải reconcile expected source scopes. Read replica có thể chưa replay snapshot S2; PASS trên S1 không xác minh candidate S2, dù JDBC query hoàn thành nhanh.

### 25.4. Alert phối hợp nhiều tín hiệu

Một incident rule có thể:

~~~text
IF mandatory_evaluation_coverage < 100%
  OR critical_checker_errors > 0
  OR source_manifest_required_coverage < 100%
THEN release = HOLD

IF confirmed_critical_dq_violations > 0
THEN release = BLOCKED

Operational alerts:
  pool checkout p95, queue depth, transaction age,
  GC pressure, source-to-usable SLA, stale snapshot age.
~~~

Đây là policy minh họa, thresholds thực cần được owner phê duyệt. Không biến một batch `0 rows` thành PASS khi expected scope không có manifest.

## 26. Benchmark tuning nhưng giữ nguyên logic DQ

### 26.1. So fetch sizes trên cùng snapshot

Benchmark candidates `128`, `500`, `2000` với **cùng source snapshot, SQL projection/order, policy và concurrency**. Đo row count, exact findings IDs/reasons, keyset equality, peak heap, network round trips, query/scan p95, connection hold, DB CPU/I/O/temp spills, pool wait và retry errors. Cần so cả write-side ingest throughput nếu index mới được thêm.

### 26.2. Bảng giả định, không phải số đo thực

| Chỉ số | Fetch128 | Fetch500 | Fetch2000 |
| --- | ---: | ---: | ---: |
| Physical receipts | 1.000.000 | 1.000.000 | 1.000.000 |
| Distinct logical IDs | 990.000 | 990.000 | 990.000 |
| Exact finding IDs | 1.200 | 1.200 | 1.200 |
| JVM peak heap | 220 MB | 310 MB | 610 MB |
| Scan wall-time p95 | 48 s | 29 s | 27 s |
| Connection hold p95 | 48 s | 29 s | 27 s |
| Mandatory rule coverage | 100% | 100% | 100% |

Đây là **số liệu hoàn toàn giả lập**. Nếu JVM heap limit512MB, fetch2000 có thể không phù hợp dù scan p95 thấp; với wide JSON/LOB rows, thậm chí fetch128 cũng có thể quá lớn. Không có “fetchSize tối ưu” chung.

### 26.3. Sampling khác full mandatory DQ check

Exploratory profiling có thể sample để xem distribution/drift và ghi `PROVISIONAL/SAMPLED` cùng error bounds. Nhưng không dùng sample để xác nhận exact source completeness hoặc critical uniqueness gate. `LIMIT 1` tìm thấy lỗi chứng minh có confirmed violation, **không** chứng minh tổng chỉ có một lỗi; `LIMIT 100` không thấy lỗi **không** chứng minh full PASS.

### 26.4. Query plan và JDBC fetch cùng tiêu tài nguyên

Query `ORDER BY logical_event_id` thiếu index có thể sort hàng trăm triệu rows trên server trước khi client nhận batch đầu. `setFetchSize(500)` không giảm SQL sort/join. Kiểm `EXPLAIN (ANALYZE,BUFFERS)` trong lab/safe workload: pruning, estimated vs actual rows, index/seq scan, temp spills. `EXPLAIN ANALYZE` thực thi query; không dùng như dry run cho production DML.

### 26.5. Tối ưu phải đo end-to-end usable data

Nếu index giảm query time 20 phút xuống 2 phút nhưng làm ingestion trễ thêm 30 phút, **business timeliness có thể xấu đi**. Đo từ source expected→verified usable snapshot→consumer deadline. Nếu critical checker timeout, trạng thái `CHECK_ERROR/UNKNOWN` và HOLD theo policy, không tắt rule hoặc chỉ đọc sample để giữ SLA đẹp.

## 27. Các anti-patterns cần tránh

| Anti-pattern | Vì sao nguy hiểm | Thực hành đúng |
| --- | --- | --- |
| `SELECT *` trên bảng 100M rows | LOB/PII, network, heap tăng. | Projection và approved scope. |
| `setFetchSize(500)` rồi `List.add` toàn bộ | OOM dù cursor fetch. | Bounded state/aggregates. |
| `setFetchSize` với autoCommit=true trên pgJDBC nhưng giả cursor | Driver có thể buffer rộng. | Test effective cursor path, transaction. |
| Return `ResultSet` sau khi Connection close | Cursor/ResultSet invalid. | Consume inside try-with-resources. |
| Không đóng Connection khi dùng pool | Pool exhausted. | Scoped ownership và close luôn. |
| Share một Connection giữa workers | Transaction/resultset collision. | One connection per unit-of-work. |
| Query parent từng raw row | N+1 round trips, giữ cursor lâu. | Set-based join/reference snapshot. |
| `getLong` không gọi `wasNull()` | Missing thành 0 hợp lệ. | Nullable numeric mapping. |
| Chỉ GROUP BY raw receipts | Retry bị đếm nhiều. | Stable business key và revision policy. |
| `DISTINCT ON` chọn “last receipt” ở conflict | Same-revision corruption bị che. | Detect fingerprint conflicts trước. |
| `NOT IN` với nullable subquery | Missing IDs biến mất. | NOT EXISTS và invalid key check. |
| Chỉ query actual rows | Expected source hoàn toàn vắng bị mất. | Expected source/manifest registry. |
| Dùng `LIMIT 100` rồi báo full PASS | Scope không đầy đủ. | Duyệt full snapshot hoặc exact SQL reconciliation. |
| OFFSET qua mutable live table | Duplicate/missed pages. | Stable snapshot + keyset/full order. |
| Checkpoint cursor trước findings | Crash mất violations. | Atomic/idempotent chunk output+checkpoint. |
| SUM per-chunk distinct | Double-count ID qua chunks. | Global reconciliation hoặc business-key sharding. |
| Gọi REST API bên trong read cursor | Long transaction/pool pressure. | Stage reference snapshot, async bounded workflow. |
| Retry SQL fail rồi append vào cùng evaluation | Mix source snapshots/duplicate output. | Pin snapshot, idempotent ledger and fencing. |
| Gọi all SQL errors “data invalid” | Sai root cause/release. | CHECK_ERROR vs rule finding. |
| Bỏ timeout executions khỏi metrics | p95 thành xanh giả. | Coverage/errors alongside latency. |
| Read replica lag nhưng dùng PASS S1 cho S2 | Stale attestation. | Match snapshot/replay position. |
| Không kiểm SQL/Java Unicode/timestamp semantics | Diff business IDs/buckets. | Canonical contract, typed timezones. |
| Log `ReceiptRow` nguyên vẹn | Privacy/security leak. | Safe reason codes, opaque evidence refs. |
| Tăng pool vô hạn để giảm waiting | DB overload, overall SLA xấu. | Bounded concurrency and quotas. |
| Checker không chạy nhưng result mặc định 0 | Missing_result thành PASS. | Expected mandatory registry, UNKNOWN/HOLD. |

## 28. Sáu mươi ca kiểm thử biên cho JDBC và DATA_QUALITY

Mỗi test cần ghi `test_id`, source/reference/policy snapshots, required scope, expected state, SQL/Java execution status, findings và evidence. Các tests dưới đây dùng **synthetic data**; nếu một test không được thực thi thì test coverage thất bại, không được coi là “0 lỗi”.

### 28.1. Nhóm A — JDBC lifecycle, fetch và memory (T01–T15)

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | `DataSource.getConnection()` thất bại. | CHECK_ERROR, không create empty PASS. |
| **T02** | `ResultSet` trả khỏi method sau khi Connection đóng. | Test phát hiện invalid lifecycle; sửa consume-in-scope. |
| **T03** | SQL lỗi giữa `rs.next()`. | try-with-resources đóng resources; rollback, UNKNOWN total. |
| **T04** | `ResultSet.close()` cũng ném SQLException. | Giữ original failure và suppressed cleanup errors. |
| **T05** | 5 triệu rows materialize vào ArrayList. | Bounded-memory guard FAIL; không cho job OOM. |
| **T06** | Fetch hint500 nhưng driver buffer toàn result. | Driver-behavior test phát hiện; không tuyên streaming. |
| **T07** | pgJDBC autoCommit=true. | Không giả server cursor path đang hoạt động. |
| **T08** | pgJDBC forward-only + transaction + positive fetchSize. | Xác minh runtime cursor behavior/heap. |
| **T09** | `setFetchSize(0)` theo driver. | Không giả 0 là batch-sized streaming. |
| **T10** | `setMaxRows(100)` trên expected1000 IDs. | Không cho full DQ PASS chỉ vì ResultSet hết. |
| **T11** | Wide JSON/LOB row với fetchSize2000. | Benchmark memory, adjust projection/fetch. |
| **T12** | Stream LOB Reader rồi đóng ResultSet trước khi đọc xong. | Detect invalid resource lifecycle. |
| **T13** | 50 workers giữ 50 DB sessions trong pool20. | Concurrency limited, fair wait/timeout. |
| **T14** | Một Connection chia giữa hai threads đọc cursors. | Reject/serialize; independent owned scopes. |
| **T15** | Statement cancelled trong lúc fetch. | CHECK_ERROR/CANCELLED, no stale PASS; cleanup verified. |

### 28.2. Nhóm B — Keyset, transactions và checkpoint (T16–T30)

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T16** | READ COMMITTED, rows inserted giữa OFFSET pages. | Snapshot drift được phát hiện; no exact PASS. |
| **T17** | Keyset pageSize3 trên immutable receipts1..9. | Pages 1–3, 4–6, 7–9; terminal empty page. |
| **T18** | Keyset cursor chỉ receipt ID nhưng ORDER BY composite. | Reject cursor thiếu tie-breakers. |
| **T19** | Cursor key nullable. | Invalid-null handling/total order, không skip âm thầm. |
| **T20** | Late source row với business_date cũ sau checkpoint. | Affected source snapshot re-evaluation; không giả job hoàn tất. |
| **T21** | Checkpoint500 ghi trước findings for row470. | Detect lost finding; atomic chunk completion. |
| **T22** | Worker A stale lease ghi sau worker B. | Fencing từ chối stale result. |
| **T23** | Source revision E105 r1/r2 ở hai chunks. | Global/business-key aggregation giữ current version đúng. |
| **T24** | E103 conflict hai receipts ở hai chunks. | Cross-chunk conflict detected, not last-writer-wins. |
| **T25** | E101 exact retry chia chunks. | Business event counted once; physical twice. |
| **T26** | REPEATABLE READ transaction mở rất lâu. | Alert transaction hold, vacuum/pool pressure. |
| **T27** | Code commit transaction trước khi ResultSet đọc hết. | Cursor invalid or incomplete scan detected. |
| **T28** | Replica S1 chưa replay source S2. | PASS S1 cannot approve S2. |
| **T29** | Output DB commit trạng thái không rõ sau network drop. | Read back ledger/idempotency before retry. |
| **T30** | Retry chunk với changed rule_version. | New evaluation identity, không ghép metrics cũ. |

### 28.3. Nhóm C — Sáu chiều DATA_QUALITY (T31–T45)

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T31** | 9 raw receipts và 6 logical IDs. | Hai counts giữ grain riêng. |
| **T32** | Expected keys E101–E106, raw actual exact set match. | Raw keyset MATCH, chưa PASS toàn sản phẩm. |
| **T33** | Source B PENDING, observed0. | PENDING/UNKNOWN, không 0/0 PASS. |
| **T34** | Source C required, manifest vắng. | MISSING_MANIFEST/UNKNOWN. |
| **T35** | Verified manifest expected0, raw0. | COMPLETE_ZERO, rate 0/0 N/A. |
| **T36** | PAID E104 amount NULL. | Required completeness FAIL; wasNull true. |
| **T37** | PAID E102 amount -5. | Validity FAIL, mặc dù ledger có thể đồng nhất. |
| **T38** | E103 cùng revision khác fingerprint. | QUARANTINE/HOLD, không chọn receipt cuối. |
| **T39** | E101 exact retry same fingerprint. | Retry count1 extra receipt, không confirmed charge trùng. |
| **T40** | E105 revision1 900, revision2 1000. | Source correction current1000 nếu revision contract cho phép. |
| **T41** | Ledger expected950 cho E105. | Accuracy mismatch, không gộp với validity. |
| **T42** | Customer C6 chưa có parent finality. | PENDING_REFERENCE, không confirmed orphan vội. |
| **T43** | Two overlapping SCD parent versions. | Consistency FAIL fanout, không LIMIT 1. |
| **T44** | E106 business_date09, ingested day10. | Timeliness lag 54.300s, không bị lọc mất. |
| **T45** | Late correction hiện tại PASS nhưng deadline cũ đã lỡ. | Historical on-time FAIL được giữ. |

### 28.4. Nhóm D — Failure, monitoring và governance (T46–T60)

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T46** | `getLong(invalid_count)` đọc SQL NULL. | wasNull, UNKNOWN, không 0. |
| **T47** | SQLException sau 8/9 receipts. | CHECK_ERROR/UNKNOWN total, không PASS. |
| **T48** | Partial scan phát hiện E102 trước timeout. | Confirmed FAIL, total invalid UNKNOWN. |
| **T49** | Permission error trên reference table. | CHECK_ERROR, không coi reference empty. |
| **T50** | JDBC driver trả local timestamp nhầm UTC. | Semantic regression/timeliness FAIL; pin types/zone. |
| **T51** | Consumer callback gọi REST mất 30s mỗi row. | Long-tx alert; use bounded separate stage. |
| **T52** | Bounded queue đầy. | Reader backpressure/cancel-safe, không OOM. |
| **T53** | Worker retries 100 lần vì SQL syntax error. | Non-transient classification; bounded retry/alert. |
| **T54** | Connection leak sau RuntimeException. | try-with-resources returns pool connection. |
| **T55** | Run expected10 mandatory checks, executed9. | MISSING_RESULT/HOLD dù 9 PASS. |
| **T56** | SELECT finds E102 but test runner exit0. | Assertion/CI failure propagation. |
| **T57** | Query with LIMIT100 faster than full scan. | Không so cùng scope; reject “optimization”. |
| **T58** | Log raw ReceiptRow/customer email. | Privacy/security failure; redact and restrict. |
| **T59** | All checks quick but source snapshot stale. | PENDING/UNKNOWN; read replica attestation required. |
| **T60** | Weighted score99.9%, one critical duplicate operation. | BLOCK; hard gate independent. |

### 28.5. Năm drills cần thực hành

**Drill A — Cursor dies before last page**

~~~text
input: 9 receipts, pageSize3, immutable snapshot S1
mutate: throw SQLException during page3 after receipt7
expected: partial progress only, no COMPLETE/PASS;
  cleanup + retry same S1 and idempotent ledger
~~~

**Drill B — Null numeric amount**

~~~text
input: E104 PAID amount_minor=NULL
mutate: mapper uses getLong without wasNull
expected: golden test rejects false value0;
  reported MISSING_REQUIRED_AMOUNT
~~~

**Drill C — Split same-revision conflict**

~~~text
input: E103 receipt4 and receipt5 in different chunks
mutate: per-chunk latest wins, no cross-chunk compare
expected: global conflict detected; QUARANTINE/HOLD
~~~

**Drill D — Source completely absent**

~~~text
input: required source C has no manifest/receipts
mutate: query GROUP BY raw receipts only
expected: source C not silently lost from DQ report;
  MISSING_MANIFEST/UNKNOWN and HOLD
~~~

**Drill E — Stale source / reference snapshots**

~~~text
input: DQ evaluation pass on source S1
mutate: candidate product built from source S2
expected: snapshot mismatch; new S2 evaluation
  required before release, prior evidence retained
~~~

Các drills chạy với dữ liệu synthetic và test harness cô lập. Nếu test runner không thực thi drill, không xác nhận PASS. Không làm chaos trên production/pool đang phục vụ người dùng.

## 29. Bài tập thực hành

### Bài tập A — Tài nguyên JDBC và dữ liệu lớn

Một service quét 5 triệu rows, mỗi decoded object giả định 600 bytes, JVM heap limit1GB:

~~~java
List<Object> all = new ArrayList<>();
while (rs.next()) {
    all.add(rs.getObject("payload"));
}
~~~

**Yêu cầu:**

1. Vì sao `setFetchSize(500)` không ngăn OOM trong code?
2. Tính memory tối thiểu giả định khi giữ 5 triệu objects (chưa tính overhead).
3. Viết lại kiến trúc chỉ giữ bounded state.
4. Nêu ba JDBC resources phải close và thứ tự close.
5. Vì sao không return ResultSet từ try-with-resources đã đóng Connection?
6. Nếu SQLException xảy ra giữa vòng lặp, DQ state nào đúng?
7. Thêm ba metrics vận hành cần đo.
8. Nếu mỗi row có CLOB 2MB thì fetchSize500 còn an toàn không?

### Bài tập B — Driver fetch, transaction và pagination

Một developer viết:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setFetchSize(500);
    ResultSet rs = ps.executeQuery();
    // no ResultSet.close; autoCommit defaults true
}
~~~

**Yêu cầu:**

1. Điều kiện pgJDBC cursor-based fetch còn thiếu?
2. Sửa resource closure và flow transaction cho Java17.
3. So `fetchSize=500` và SQL `LIMIT 500`.
4. Vì sao `setMaxRows(500)` có thể làm sai quality gate?
5. MySQL Connector/J có thể khác pgJDBC ở cấu hình nào?
6. Đọc 1M rows bằng OFFSET lớn hoặc keyset có đánh đổi gì?
7. Chọn READ COMMITTED hay REPEATABLE READ khi đọc nhiều pages?
8. Nếu ORDER BY id nhưng IDs thay đổi sau page1 thì sao?

### Bài tập C — Sáu chiều DQ từ fixture chín receipts

~~~text
physical receipts=9; distinct logical IDs=6
distinct event revisions=7; expected A IDs=E101..E106
B manifest=PENDING; C manifest=MISSING
~~~

**Yêu cầu:**

1. Vì sao 9/6 không là completeness rate?
2. E101/E103/E105 khác nhau về retries/revisions thế nào?
3. PAID current nonconflicted eligible IDs bao nhiêu, invalid nào?
4. E105 current1000 vs ledger950: chiều DQ nào FAIL?
5. E106 parent C6 chưa có finality: kết luận nào đúng?
6. E106 đến muộn bao nhiêu giây?
7. E102 âm nhưng khớp ledger: validity vs accuracy?
8. Java đọc đủ 9 raw rows nhưng B/C không được kiểm: overall completeness?
9. E103 HOLD: usable current candidates còn bao nhiêu trước validity rules?
10. Đề xuất SQL anti-join kiểm keyset hai chiều.

### Bài tập D — Checkpoint và recovery

~~~text
source snapshot S1 immutable
chunk1 receipt IDs 1..3
chunk2 receipt IDs 4..6
chunk3 receipt IDs 7..9

after chunk2:
  last_cursor persisted as 6
  finding for receipt5 NOT persisted
worker crashes
~~~

**Yêu cầu:**

1. Checkpoint sai làm mất violation như thế nào?
2. Giao thức commit chunk results + cursor đúng?
3. Source snapshot đổi S2: resume cursor6 với same evaluation ID được không?
4. Vì sao SUM per-chunk distinct có thể double-count?
5. Thiết kế unique idempotency key cho findings.
6. Worker cũ thức lại sau khi lease giao worker mới: làm gì?
7. Output DB commit không rõ sau network failure: retry INSERT ngay an toàn không?
8. Cách chia chunks giảm cross-chunk logical event state?

### Bài tập E — JDBC nullable values và time semantics

~~~text
E104.amount_minor = SQL NULL
E106.occurred_at = 2026-12-09 09:05+07
E106.ingested_at = 2026-12-10 00:10+07
business_timezone = Asia/Ho_Chi_Minh
future test timezone = America/New_York
~~~

**Yêu cầu:**

1. `rs.getLong("amount_minor")` trả primitive nào cho E104?
2. API nào phân biệt SQL NULL và numeric0?
3. Vì sao `LocalDateTime` không tự là UTC instant?
4. E106 ingestion lag bao nhiêu theo fixture?
5. Tạo local-day window từ `LocalDate.atStartOfDay(ZoneId)` như thế nào?
6. Vì sao New York có local day 23/25h?
7. Checker lỗi khi parse timestamp: data FAIL hay CHECK_ERROR?
8. Backfill sửa nguồn ngày12: historical on-time có tự PASS không?

### Bài tập F — Tuning, monitoring và fail-closed gate

~~~text
fetch128: 48s p95, 220MB heap
fetch500: 29s p95, 310MB heap
fetch2000: 27s p95, 610MB heap
JVM heap limit=512MB
mandatory rule instances=2000
completed instances=1920
CHECK_ERROR count=50
MISSING_RESULT count=30
~~~

**Yêu cầu:**

1. Fetch candidate nào cần loại theo heap budget?
2. Tính mandatory rule coverage.
3. Vì sao 29s p95 không đủ chứng minh release ready?
4. Nêu bốn resource metrics và bốn DQ metrics.
5. Query trả zero findings vì checker chưa chạy: trạng thái nào?
6. Confirmed critical invalid row trước timeout: có thể chặn release không?
7. Vì sao latency phải ghi cả timed-out attempts?
8. Đề xuất cải thiện không tăng heap hoặc bỏ records.

### Bài tập G — Thiết kế DATA_QUALITY production

~~~text
100 required tenant/source/day scopes
96 authoritative manifests verified COMPLETE
2000 mandatory rule instances
1920 completed, 50 CHECK_ERROR, 30 MISSING_RESULT
100 million physical receipts per day
98 million distinct business operations per day
late corrections arrive up to 72 hours
source read pool=20 connections
output write pool=10 connections
12 app pods running concurrent scanners
~~~

**Yêu cầu:**

1. Tính manifest và mandatory rule coverage.
2. Có thể tuyên completeness hoặc batch READY không?
3. Giải thích 100M vs 98M mà không đoán 2M exact duplicates.
4. Thiết kế pinned snapshot + chunk manifest + idempotent finding ledger.
5. Giới hạn concurrency toàn deployment, không chỉ một JVM.
6. Timeout/interrupt/retry handling tránh mất findings.
7. Lập lịch revalidation cho late corrections trong 72h.
8. Đề xuất sáu DQ dimensions và một rule/signal mỗi chiều.
9. Nêu ít nhất 10 SLI/SLO cần giám sát cùng query latency.
10. Viết executive summary có release verdict và kế hoạch tiếp.

## 30. Đáp án gợi ý và giải thích

### Đáp án A — Resource lifecycle và memory

1. `setFetchSize(500)` chỉ là hint cho driver/network fetch. Vòng lặp vẫn `all.add(...)` mỗi row, nên toàn bộ 5 triệu objects ở heap đến hết. Streaming không đồng nghĩa bounded memory nếu consumer lưu mọi row.
2. \(5.000.000 \times 600 = 3.000.000.000\) bytes ≈ **3 GB decimal**, vượt heap limit1GB, chưa kể object/List/GC overhead.
3. Dùng `try (Connection; PreparedStatement; ResultSet)`, typed projection, full tenant/source/business-date scope; duyệt từng row, cập nhật bounded counters/validator hoặc bounded finding queue. Đẩy exact distinct/grouping sang database hoặc durable per-key stage nếu cần; tránh unbounded HashSet.
4. Đóng `ResultSet`, `PreparedStatement`, `Connection` theo thứ tự ngược khai báo; try-with-resources tự đóng, cả khi exception. Nếu stream cột LOB, quản lý reader/stream theo lifecycle driver.
5. `ResultSet` phụ thuộc statement/connection; sau close, kết quả không còn sống. Consume trong owning scope hoặc trả materialized bounded DTO/summary.
6. `CHECK_ERROR/UNKNOWN` cho phép đo chưa hoàn tất; nếu đã thấy critical data violation trước lỗi, giữ confirmed finding nhưng total UNKNOWN và release HOLD/BLOCK theo policy. Không trả partial counts như complete.
7. Ví dụ `peak_heap_bytes`, `connection_hold_p95`, `query_timeout_count`, `connection_pool_wait_p95`, `mandatory_rule_coverage`.
8. Không thể khẳng định. 500 × 2MB ≈ **1GB raw payload** trước decode/LOB buffers/overheads; phải projection loại LOB nếu rule không cần, đọc LOB stream có kiểm soát, giảm fetch size và benchmark driver.

### Đáp án B — Fetch, transaction và pagination

1. pgJDBC cursor fetch thường cần autoCommit false, forward-only ResultSet, positive fetch size và SELECT được driver hỗ trợ. Code thiếu explicit transaction policy; không thể giả cursor path đang dùng.
2. Tạo Connection trong try-with-resources, cấu hình read-only/isolation/autocommit trước query, PreparedStatement forward-only với bound values, fetchSize dương, nested ResultSet try-with-resources, duyệt đủ, commit/rollback và close. Xem `PgRawReceiptScanner` mục 9; driver/pool settings phải được xác minh.
3. `setFetchSize(500)` có thể chia network fetch, ResultSet vẫn chứa mọi rows từ query khi duyệt hết. `LIMIT 500` thay SQL result set thành tối đa 500 rows; không dùng một page làm full quality check.
4. `setMaxRows(500)` cắt kết quả. Dù cursor hết, expected business population có thể lớn hơn 500; phải báo PARTIAL hoặc kiểm đủ qua một phương án khác.
5. MySQL Connector/J có `useCursorFetch`, server prepared statements và streaming mode tùy version; không copy pgJDBC flags cho tất cả drivers.
6. OFFSET lớn có chi phí skip và dễ lệch khi rows đổi giữa pages; keyset hiệu quả với stable sorted key/index nhưng vẫn cần immutable snapshot/transaction isolation, complete tie-breaker và global reconciliation.
7. READ COMMITTED có thể thấy các committed snapshots mới qua mỗi statement; REPEATABLE READ trong một transaction giữ snapshot ổn định trong PostgreSQL nhưng long transaction gây vacuum/pool cost. Immutable versioned source chunks thường tốt hơn cho job nhiều giờ.
8. Key changes/inserts/deletes có thể tạo gaps hoặc duplicate pages; pin snapshot, giữ full stable key/cursor hoặc invalidate/restart evaluation.

### Đáp án C — DQ trên fixture

1. 9 là physical receipts, 6 là distinct business IDs; `9/6=150%` là tỷ số hai grains khác nhau, **không** là completeness. Expected A=6; raw exact keyset matches E101..E106, nhưng product readiness FAIL/HOLD do conflict và invalid data.
2. E101 có two receipts cùng revision/fingerprint → exact retry candidate. E103 cùng revision nhưng fingerprints khác → conflict/quarantine. E105 revisions1 và2 có payload changed → correction theo source policy, current amount1000.
3. Sau khi HOLD E103, có 4 current PAID candidates E101/E102/E104/E105. E102 negative → validity FAIL; E104 NULL → required amount missing. E101/E105 valid theo nonnegative rule.
4. E105 current1000 vs authoritative ledger950 → **accuracy mismatch**. Nó có thể PASS PAID nonnegative validity nhưng FAIL accuracy.
5. Nếu customer reference chưa final, C6 missing hiện tại là `PENDING_REFERENCE/UNKNOWN`, không xác nhận orphan. Sau finality và still absent mới confirmed consistency failure.
6. `2026-12-09 09:05+07` đến `2026-12-10 00:10+07` = **15 giờ 05 phút = 54.300 giây**.
7. E102 -5 có thể equal ledger -5, nên accuracy comparator khớp nhưng validity rule `amount>=0` FAIL. Kết quả mỗi chiều phải lưu riêng.
8. Không. A raw đã đọc hết nhưng B required source PENDING và C missing manifest; batch-level completeness `UNKNOWN/HOLD` theo policy.
9. Trước validity checks, 5 non-conflicted current candidates E101/E102/E104/E105/E106. Sau các rule có thể ít accepted hơn; không gọi 5 “valid current” khi E102/E104 còn lỗi.
10. Dùng `expected EXCEPT actual` cho missing, `actual EXCEPT expected` cho extra, full compound key; với null source IDs, báo `INVALID_NULL_KEY` riêng và kiểm multiplicity/accepted decision ledger. SQL mẫu tại mục 15.

### Đáp án D — Checkpoint và recovery

1. Cursor=6 được lưu trước khi finding for receipt5 durable. Restart từ7 làm receipt5 không còn được xử lý dù source snapshot không đổi; violation mất vĩnh viễn.
2. Derive findings/coverage cho chunk trên pinned S1, commit findings + chunk completion + next cursor **atomically** trong output ledger (hoặc dùng idempotent outbox với reconciliation), rồi ack checkpoint. Retry incomplete chunks.
3. **Không tự tiếp tục** vào S2 dưới same evaluation: source membership/revisions có thể đổi. Tạo evaluation version mới hoặc execute changed-source invalidation/revalidation với semantic snapshot contract rõ.
4. E101, E103 và E105 có multiple receipts/revisions; distinct logical IDs có thể xuất hiện ở nhiều chunks. SUM distinct-per-chunk có thể đếm cùng ID nhiều lần. Global distinct/merge hoặc partition theo business key.
5. Ví dụ `(tenant_id,source_system,business_date,logical_event_id,rule_id,rule_version,source_snapshot_id,reason_code)` khi policy một finding/reason/entity; attempt/chunk ledger có khóa riêng. Nếu finding evidence/payload khác với cùng key, phải kiểm conflict/version, không DO NOTHING che sai khác.
6. Lease/fencing generation token để reject stale worker; durable task ledger ghi accepted owner/chunk state.
7. Không tự an toàn. Read back durable output ledger/checkpoint, phân loại committed vs unknown, idempotently retry under same snapshot/version/unique constraints.
8. Có thể shard theo stable canonical business key để cùng revisions về một owner chunk; hoặc stage durable per-key aggregation và global cross-chunk reconciliation sau raw receipt scan.

### Đáp án E — Nullable values và time

1. `rs.getLong("amount_minor")` trả primitive `0L` khi SQL NULL, nhưng đó **không phải dữ liệu gốc**.
2. `rs.wasNull()` ngay sau `getLong` để xác nhận NULL, hoặc dùng driver-supported typed nullable getters đã test. Lưu `Long` nullable và measurement state rõ.
3. `LocalDateTime` chỉ chứa local wall-clock fields, không mang offset hoặc IANA timezone. Source offset thiếu có thể mơ hồ trong DST; không tự gán UTC hay system default zone.
4. E106 lag `15h05m=54.300s` trên instants, không phải một ngày tròn vì business date là ngày09.
5. Lấy `start=day.atStartOfDay(zone).toInstant()` và `end=day.plusDays(1).atStartOfDay(zone).toInstant()`, query `occurred_at>=start AND occurred_at<end` với bound instant typed; không `BETWEEN ...23:59:59`.
6. DST spring forward có ngày23h và fall back có ngày25h ở New York theo timezone rules; phải lấy boundaries từ `ZoneId`, không cộng cứng24h.
7. Nếu raw timestamp text parse-safe mà malformed, `INVALID_TIMESTAMP` là finding. Nếu JDBC driver/schema/permission làm checker crash, `CHECK_ERROR/UNKNOWN`, không gán mọi lỗi parse là data invalid.
8. Không. Sửa dữ liệu hiện tại có thể đưa current validity tới PASS sau revalidation, nhưng original business deadline đã lỡ vẫn là historical timeliness FAIL/late.

### Đáp án F — Performance và fail-closed

1. `fetch2000` với peak610MB đã vượt heap limit512MB trong benchmark giả lập; không chọn nó chỉ vì p95 thấp nhất. Cần xét GC/RSS/parallelism, nên ngay cả fetch500 cũng phải benchmark đủ tải.
2. `1920/2000=96%` mandatory completion coverage; 80 instances chưa complete (50 CHECK_ERROR,30 MISSING_RESULT).
3. Query scan p95 chỉ đo execution speed. Source manifests, exact business keyset, 80 missing/error checks và critical data findings vẫn chưa được chứng minh; release HOLD.
4. Resources: heap p95/peak, connection hold p95, pool wait p95, timeout count, scan p95/CPU/I/O. DQ: source coverage, mandatory rule coverage, invalid eligible-key rate, conflict quarantines, last verified snapshot age, readiness lateness.
5. `MISSING_RESULT/UNKNOWN` nếu checker chưa chạy; không “0 violations” hay `COMPLETE/PASS`.
6. Có. Confirmed critical invalid row ⇒ BLOCKED theo policy ngay cả khi scan chưa hoàn tất; total invalid count vẫn UNKNOWN, attempt SQL error cần ghi.
7. Nếu bỏ timed-out attempts, p95 success-only có thể giảm vì jobs nặng đã fail. Hiển thị error rate/coverage và incomplete attempts cạnh latency.
8. Giảm projection/LOB, SQL predicate/index đúng scope, pushdown aggregates, bounded parallelism, reuse reference snapshot, optimize JOIN/Sort, đồng thời xác minh exact findings/coverage không đổi.

### Đáp án G — Kiến trúc production

1. Source manifest coverage `96/100=96%`, mandatory rule completion `1920/2000=96%`; còn 4 source scopes và 80 mandatory instances không đủ evidence.
2. **Không**. Batch-level required sources và rules chưa full, nên status HOLD/UNKNOWN, kể cả scanner hoàn tất raw receipts đã nhận.
3. 100M physical receipts vs 98M distinct operations là hai grains; chênh2M có thể gồm exact retries, legitimate corrections, conflicting revisions, source rebroadcasts hoặc other invalids. Không thể khẳng định cả2M là exact duplicates/duplicate payments.
4. Pin authoritative source/reference/policy snapshots; tạo deterministic chunk work manifest với full key bounds; ghi idempotent findings, chunk completion và cursor cùng durable transaction/outbox; cuối kỳ so exact expected↔accepted keysets và mandatory execution coverage.
5. Tổng 12 pods có thể vượt source pool nếu mỗi pod tự cho 20 scans. Định nghĩa **global concurrency budget** theo DB capacity, distributed leases/semaphores hoặc scheduler quotas, chia per-pod pool sizing, ưu tiên critical tenants và giới hạn read/write combined DB load.
6. Phân loại SQLState/retryability; bounded backoff+jitter, job deadlines, cancel/rollback/close, fencing stale workers, snapshot-pin và idempotent replay; không catch SQLException rồi return empty findings.
7. Late corrections ≤72h phải route theo **business date/source identity**, đánh dấu affected past partitions và re-evaluate dependent rule/reference snapshots; giữ old evaluation/historical deadline, invalidated cached PASS, không chỉ scan ingest-day mới nhất.
8. Completeness: expected keyset/required fields. Validity: event enum/nonnegative PAID amount. Accuracy: ledger amount per business ID. Consistency: parent temporal match. Uniqueness: same-revision fingerprint conflict/operation-effect ledger. Timeliness: event→first ingestion lag và verified ready time vs original deadline.
9. Ít nhất 10: connection usage, connection wait p95, scan wall p95, query timeout rate, heap/GC, transaction hold p95, rows/sec physical, source manifest coverage, mandatory rule coverage, exact business key coverage, conflict quarantine rate, reference snapshot age, source-to-usable lag, late recheck lag, read replica lag.
10. Executive summary mẫu:

   > Bộ dữ liệu giả lập có 100 triệu physical receipts và 98 triệu distinct business operations/ngày; chúng tôi chưa coi chênh lệch này là 2 triệu duplicate business effects. Hiện mới xác minh 96/100 required source manifests và hoàn tất 1.920/2.000 mandatory DQ instances; 50 checks lỗi và 30 checks chưa có result. Do đó chưa đủ bằng chứng công bố full data readiness, release giữ trạng thái HOLD. Đề xuất tiếp tục xác minh nguồn và mandatory rules còn thiếu, triển khai chunk checkpoint/fencing với idempotent findings, kiểm thử driver streaming theo giới hạn pool toàn deployment, và tái kiểm lịch sử đối với late corrections trong 72 giờ trước khi xem xét publish.

Trong mọi phương án, query p95 hoặc weighted DQ score không thể bù một critical missing business event hoặc CHECK_ERROR chưa xử lý.

## 31. Checklist triển khai JDBC batch reader an toàn

### 31.1. Data scope và hợp đồng nghiệp vụ

- [ ] `tenant/source/business_date` đã được xác định từ trusted configuration/auth context.
- [ ] Source manifest/finality và expected source/day scopes độc lập với raw rows.
- [ ] Đã pin `source_snapshot_id`, `reference_snapshot_id` và policy/rule version thực tế.
- [ ] Business identity grain phân biệt receipt, logical event, revision và operation effect.
- [ ] Raw exact retries, legitimate corrections, same-revision conflicts được xử lý tách biệt.
- [ ] Null logical IDs/revision/fingerprint không bị âm thầm bỏ qua.
- [ ] Mẫu số của từng rule là eligible distinct business IDs theo contract, không tùy tiện `COUNT(*)` raw.
- [ ] Golden fixture expected keyset và exact two-way reconciliation có test.
- [ ] Có rule cho source hoàn toàn im lặng; expected-empty khác pending-empty.
- [ ] Timeliness dùng event/ingest/ready instants, business calendar và deadline đúng zone.
- [ ] Source/reference snapshot mismatch không thể phát hành PASS.

### 31.2. JDBC lifecycle và bộ nhớ

- [ ] `DataSource` được cấu hình ngoài code, secrets không hardcode.
- [ ] `Connection` có owner rõ, close đúng scope kể cả exceptions.
- [ ] `PreparedStatement` và `ResultSet` nằm trong try-with-resources.
- [ ] Query chỉ lấy approved columns, không `SELECT *`/LOB nếu không cần.
- [ ] SQL binds typed và full tenant/source/date predicates.
- [ ] Không return `ResultSet` ngoài owning connection/statement scope.
- [ ] Không share mutable Connection/ResultSet giữa concurrent workers.
- [ ] `getLong/getInt` kiểm `wasNull()` cho nullable fields/metrics.
- [ ] Không materialize all rows/HashSet unbounded chỉ vì fetch size nhỏ.
- [ ] Finding buffers/queues có bounds và backpressure.
- [ ] Peak heap, GC, row widths và driver buffers đã được benchmark.
- [ ] Java nullable/timestamp/Unicode contract khớp source SQL types và policy.

### 31.3. Driver, cursor, isolation và pagination

- [ ] JDBC driver và server versions được ghi, cursor path test thực.
- [ ] pgJDBC streaming nếu dùng có transaction/autoCommit false, forward-only, positive fetch size.
- [ ] MySQL/SQL Server/Oracle options không bị sao chép mù từ PostgreSQL.
- [ ] `setFetchSize` được hiểu là hint, không là SQL LIMIT/full scan proof.
- [ ] `setMaxRows`/`LIMIT` không âm thầm cắt full critical population.
- [ ] Isolation level và source snapshot nhất quán trên mọi queries/pages.
- [ ] Pagination có deterministic full-key ordering/tie-breakers.
- [ ] Cursor nullability/ordering/collation được kiểm.
- [ ] Page terminal logic và exact expected coverage được test.
- [ ] Long transactions/vacuum/replica lag/pool holding time có budget.
- [ ] Client fetch/statement/query timeout/job deadline được phân biệt.
- [ ] Cancel/interrupt/rollback/close và suppressed exceptions được xử lý.

### 31.4. Chunking, output và idempotency

- [ ] Chunk boundaries non-overlapping, stable và versioned.
- [ ] Cross-chunk duplicates/revisions/conflicts có global reconciliation.
- [ ] Finding ledger keys đúng semantic identity; không dùng `DO NOTHING` để che conflict.
- [ ] Output findings và checkpoint có atomic/idempotent commit strategy.
- [ ] Crash giữa read và write không gây silent lost finding.
- [ ] Retries cùng source/reference/policy snapshot, attempt IDs được audit.
- [ ] Stale worker writes bị fencing/lease token từ chối.
- [ ] Unknown commit outcome được reconcile bằng durable output ledger.
- [ ] Không gọi external side effects trong source read cursor.
- [ ] Output writer có riêng pool quota/transaction budget.
- [ ] Exactly-once business effects có ledger/reconciliation riêng khi cần.

### 31.5. Monitoring và release controls

- [ ] Expected mandatory rule registry có checks đã chạy/missing/error counts.
- [ ] SQL error/PENDING/MISSING_RESULT được ghi rõ, không convert zero.
- [ ] Confirmed critical failure có thể chặn ngay nhưng count partial vẫn UNKNOWN.
- [ ] Driver/SQL errors được phân loại retryable vs nonretryable.
- [ ] `CHECK_ERROR` sau timeout không được gọi PASS.
- [ ] SQL assertion/CI failure propagation được test bằng mutation cố ý sai.
- [ ] p50/p95/p99 có success/error/timeout coverage, không chỉ success-only.
- [ ] Pool wait/usage, query/cursor durations, peak heap, throughput được giám sát.
- [ ] Source-to-usable lateness và late correction recheck lag được đo.
- [ ] Privacy, tenant isolation, secure evidence refs và retention được kiểm.
- [ ] Canary/shadow evaluation có scope, owner approval, rollback/last-known-good plan.

## 32. Mini-project: một batch reader JDBC có khả năng kiểm toán

### 32.1. Mục tiêu

Thiết kế một **`DATA_QUALITY` scanner** trên Java 17+ và PostgreSQL để đọc hàng loạt receipts với bộ nhớ có giới hạn, giữ đúng snapshot, phát hiện lỗi và viết evaluation records có thể kiểm chứng. Dùng bộ fixture synthetic ở mục 4; không chạy trên production hoặc file bất kỳ ngoài bài lab do người học tự quản lý.

### 32.2. Các bước thực hành

1. Tạo PostgreSQL lab schema hoặc load temp fixture **trên chính JDBC Connection** sẽ đọc; kiểm đúng 9 physical receipts, 6 distinct IDs và 7 distinct revisions.
2. Tạo expected scope/source manifest và expected keys theo mục 4; kiểm B PENDING, C missing manifest.
3. Thiết kế `DataSource` với pool nhỏ có giới hạn và permissions chỉ đọc source; không hardcode credentials.
4. Cài một `DqScope` có tenant/source/date/snapshot; authorization không dựa vào client tự chọn tenant.
5. Cài `PgRawReceiptScanner` với try-with-resources, forward-only result set, positive fetch size, read-only transaction và rollback trên exception.
6. Chạy 3 cấu hình fetch size trên cùng fixture, ghi physical counts bằng nhau. Trên fixture nhỏ, **không** khẳng định configuration nào nhanh hơn production.
7. Đọc nullable `amount_minor` và test E104 `NULL` không biến thành 0.
8. Tính raw physical PAID metrics riêng, sau đó dùng SQL/Java business-key reconciliation để xác định E101 retry, E103 conflict, E105 correction.
9. Tạo các current candidates loại E103 conflict; kiểm 4 current PAID IDs, E102 invalid và E104 missing.
10. Tạo ledger/reference snapshot cho E105 expected950; xác nhận accuracy mismatch dù current amount1000 không âm.
11. Tạo customer reference với C6 chưa có; ghi `PENDING_REFERENCE` khi parent reference finality chưa verified.
12. Tính E106 first ingestion lag54.300s, giữ business date09 dù ingest ngày10.
13. Viết keyset pagination với composite/stable cursor theo policy; test pageSize3 trên immutable S1.
14. Tiêm SQLException sau một phần pages và kiểm `CHECK_ERROR`, total UNKNOWN, close resources, no result PASS.
15. Tiêm crash sau checkpoint nhưng trước finding commit; kiểm durable idempotent replay không mất E103 conflict.
16. Tách output finding ledger và source read transactions, giới hạn queues/pools, dùng unique semantic IDs/fencing.
17. Tạo mandatory evaluation registry và SQL quality gate có assertion fail với E102/E104; xác minh tests chạy ít nhất một lần.
18. Tạo structured monitoring report với heap, query latency, pool wait, source coverage, mandatory rule coverage, conflicts, stale snapshots và business lateness.
19. Viết runbook retry, cancellation, safe logs, privacy/retention, canary và rollback.
20. Lập bảng đối chiếu hoàn chỉnh: source expected keys, raw/business/current counts, finding reasons, measurement states và release verdict.

### 32.3. Kết quả golden cần đạt

~~~text
raw physical receipts for A:               9
distinct logical IDs for A:                6
distinct event revisions for A:            7
exact retry:                                E101
same-revision fingerprint conflict:         E103
legitimate revision candidate:              E105 rev2
raw PAID physical receipts:                 8
raw PAID negative physical rows:            1 (E102)
raw PAID NULL amount physical rows:         1 (E104)
safe current candidates before validity:   5
safe current PAID eligible IDs:            4
current PAID negative IDs:                  1 (E102)
current PAID missing amount IDs:            1 (E104)
ledger amount mismatch:                     E105
unresolved parent:                          E106 (PENDING ref)
late event:                                 E106 (54300s)
source B:                                   PENDING/UNKNOWN
source C:                                   MISSING_MANIFEST/UNKNOWN
JDBC mid-fetch failure:                     CHECK_ERROR/UNKNOWN
SQL hard-gate assertion:                    FAIL as expected
release while critical findings unresolved: BLOCKED/HOLD
~~~

### 32.4. Đầu ra người học nên nộp

~~~text
architecture diagram and data-grain contract
source/read pool and transaction policy
Java classes for scope, scanner, rule classification
SQL fixtures and source/expected reconciliation
keyset pagination and safe checkpoint pseudocode
60 test-case outcomes and mutation evidence
resource benchmark with same-result proof
monitoring and quality-gate report
privacy/security controls and rollback plan
~~~

Danh sách mô tả deliverables **trong môi trường thực hành của học viên**, không yêu cầu Worker hiện tại tạo thêm bất kỳ tệp repository nào. Các SQL/Java fragments có thể cần ghép vào project lab và cấu hình dependencies/driver phù hợp; bài này không tuyên đã chạy compile/integration tests.

### 32.5. Rubric đề xuất

| Tiêu chí | Điểm |
| --- | ---: |
| Full scope/expected manifests và business grain | 20 |
| JDBC resource lifecycle, typed params và bounded heap | 20 |
| Cursor/isolation/keyset checkpoint consistency | 15 |
| Sáu chiều DQ, rules và expected-keyset reconciliation | 20 |
| Error taxonomy, idempotent outputs và hard gates | 15 |
| Performance, monitoring, privacy và runbook | 10 |
| **Tổng** | **100** |

Điểm đánh giá học tập **không** cho phép lấy performance cao bù một missing critical business event, source reference chưa final hoặc JDBC checker error chưa được giải quyết.

## 33. Tổng kết

- **JDBC fetch size là hint về cách driver lấy rows**, không là SQL LIMIT, không tự tạo server cursor và không bảo đảm memory bounded nếu application gom toàn bộ rows.
- **try-with-resources và ownership rõ ràng** giúp đóng ResultSet, PreparedStatement, Connection kể cả khi lỗi; Connection của pool vẫn phải được close để trả về pool.
- **PostgreSQL pgJDBC cursor read cần transaction phù hợp, autoCommit=false, forward-only và positive fetch size** trong các trường hợp driver hỗ trợ; MySQL, SQL Server, Oracle có cơ chế streaming/prefetch riêng.
- **Read-only và REPEATABLE READ không xác nhận source đã đầy đủ**: cần authoritative expected source manifest, stable input/reference/policy snapshots và mandatory checker coverage.
- **Đọc theo pages/chunks phải bảo toàn mọi business keys**: stable order, complete cursor, immutable snapshot, atomic/idempotent finding output, fencing và global reconciliation.
- **Không đồng nhất raw receipts với operations**: fixture có 9 receipts, 6 logical IDs, exact retry E101, conflict E103, revision correction E105. Chỉ đếm rows sẽ làm sai completeness/uniqueness.
- **SQL NULL không phải numeric zero**: `ResultSet.getLong/getInt` cần `wasNull()` khi nullable, nếu không E104 amount NULL có thể bị nhận sai là amount0 hợp lệ.
- **Dữ liệu lỗi khác lỗi checker**: confirmed bad record tạo FAIL/quarantine theo rule; mất kết nối, timeout, no execution tạo `CHECK_ERROR/MISSING_RESULT/UNKNOWN`, không “zero violations”.
- **Six DQ dimensions cần đúng grain và reference**: completeness theo expected keyset, validity theo policy, accuracy theo ledger, consistency theo parent temporal match, uniqueness theo event/revision/operation identity, timeliness theo instants và original business deadline.
- **Tối ưu phải đo toàn pipeline**: JDBC scan p95, pool saturation, heap, SQL plan, index/write amplification và source-to-usable lateness; nhanh hơn nhưng mất rows hoặc tăng source delay không phải tối ưu hợp lệ.
- **Quality release cần chứng cứ**: exact source↔candidate keysets, mandatory rules đã chạy, failures được ghi đúng, critical hard gates rõ, source/reference snapshots khớp và privacy/tenant access được giữ.

Trong `DATA_QUALITY`, đọc dữ liệu bằng JDBC theo lô là thiết kế **đúng tài nguyên + đúng tập dữ liệu + đúng bằng chứng đo lường**. Chỉ khi cả ba vững chắc, kết quả giám sát pipeline và quyết định phát hành mới đáng tin cậy.
