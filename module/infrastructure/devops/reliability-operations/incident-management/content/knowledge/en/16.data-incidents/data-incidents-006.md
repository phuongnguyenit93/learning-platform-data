# Ứng phó lỗi migration và thay đổi schema không tương thích

Một lần triển khai schema thành công ở database vẫn có thể gây sự cố ngay sau đó: ứng dụng cũ đọc cột vừa bị đổi tên, worker nền tiếp tục ghi theo định dạng cũ, migration giữ khóa khiến API timeout, hoặc backfill làm sai dữ liệu dù tất cả câu lệnh đều chạy xong. Trong sự cố kiểu này, quyết định “rollback ngay” nghe hợp lý nhưng có thể nguy hiểm nếu **schema mới đã nhận ghi hợp lệ** mà ứng dụng cũ không hiểu hoặc nếu thay đổi dữ liệu **không thể đảo ngược bằng một lệnh down migration**.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**, phục vụ năng lực phát hiện và phân cấp tác động, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập.

> **Nguyên tắc:** Ứng phó lỗi migration phải bảo vệ đồng thời ba thứ: **khả năng phục vụ của các phiên bản ứng dụng còn đang chạy**, **tính đúng đắn của dữ liệu đã được commit**, và **khả năng quay lại/tiến tới một trạng thái tương thích đã kiểm chứng**. “Migration tool báo success”, “pod Ready” hoặc “rollback code hoàn tất” không tự chứng minh ba điều này.

Các tên trạng thái, mốc thời gian, mức SEV và ví dụ PostgreSQL dưới đây là **minh họa huấn luyện**, không phải quy trình production được ủy quyền. Mọi thay đổi DDL/DML, dừng job, rollback, restore hoặc sửa dữ liệu phải được người có thẩm quyền phê duyệt theo policy, có đánh giá rủi ro và kế hoạch kiểm chứng.

## 1. Hiểu đúng ba lớp thay đổi thường bị gộp thành “migration”

### 1.1. DDL, chuyển đổi dữ liệu và chuyển đổi ứng dụng là ba công việc khác nhau

| Lớp | Ví dụ | Có thể thất bại thế nào? |
|---|---|---|
| **Schema / DDL** | Thêm/xóa/đổi tên cột, sửa kiểu, thêm constraint/index, đổi view, phân vùng bảng | Khóa bảng, timeout, schema không tương thích, constraint reject ghi, index lỗi |
| **Data migration / backfill** | Sao chép giá trị sang cột mới, đổi đơn vị, hợp nhất entity, gán khóa ngoại, rebuild projection | Ghi sai, ghi một phần, mất thông tin cũ, retry trùng, khối lượng WAL lớn |
| **Application / consumer rollout** | Đổi ORM model, SQL, serializer, prepared statements, CDC schema, job/export | App cũ gặp cột mất, app mới giả định dữ liệu đã đầy, worker/đối tác không hiểu event mới |

Một sự cố có thể bắt đầu từ DDL nhưng phần khó xử lý nhất lại là **dữ liệu đã được chuyển đổi hoặc ghi sau DDL**. Vì vậy, phải xác định chính xác **bước nào đã commit** và **phiên bản nào còn hoạt động**, không chỉ xem “migration số 42 đang chạy”.

### 1.2. Những từ cần phân biệt trong incident

- **Migration declared complete:** công cụ đánh dấu một bước đã hoàn tất theo semantics của nó.
- **Schema applied:** catalog database đã phản ánh thay đổi; có thể một phần thay đổi đã commit.
- **Backfill complete:** dữ liệu thuộc phạm vi chuyển đổi đã được điền; chưa mặc nhiên đúng.
- **Compatibility verified:** phiên bản ứng dụng, worker, query, báo cáo, CDC đang được hỗ trợ vẫn đọc/ghi đúng.
- **User recovery verified:** hành trình người dùng được phục vụ với dữ liệu đúng, đủ, đủ mới và ổn định.
- **Rollback app:** đưa code hoặc feature flag về phiên bản trước; **không tự đảo DDL/DML**.
- **Down migration:** cố gắng đảo schema; **không bảo đảm khôi phục dữ liệu bị xóa hoặc chuyển đổi mất thông tin**.
- **Roll-forward:** sửa schema/code/data để tiến tới một trạng thái tương thích mới mà không cố trả mọi thứ về quá khứ.

Một trong những lỗi điều phối phổ biến nhất là nói “đã rollback” nhưng không nêu **đã rollback cái gì**, ai xác nhận và dữ liệu đang ở trạng thái nào.

## 2. Lập ma trận tương thích phiên bản trước khi chọn cách khống chế

### 2.1. Ma trận ứng dụng–schema

Giả sử hai phiên bản ứng dụng `App v1` và `App v2`, cùng hai trạng thái database `Schema S1` và `Schema S2`.

| Phối hợp | Cần xác minh | Ví dụ nguy cơ |
|---|---|---|
| **App v1 + S1** | Baseline cũ có hoạt động đúng không? | Có thể ổn nếu dữ liệu chưa bị sửa bởi v2 |
| **App v1 + S2** | S2 còn giữ cột, default, constraint và semantics v1 cần không? | Rename/drop cột, `NOT NULL` mới khiến v1 insert lỗi |
| **App v2 + S1** | App mới có thể khởi chạy trước khi schema mở rộng không? | SQL tham chiếu cột mới chưa tồn tại |
| **App v2 + S2** | Dữ liệu cũ đã backfill đủ và semantics mới đúng chưa? | App v2 đọc `NULL` hoặc giá trị chưa chuyển đổi |
| **Worker/ETL/CDC cũ + S2** | Consumer ngoài API đã chuyển chưa? | Batch đêm, ORM migration job, BI view hoặc connector phá vỡ |

Trong một rollout cuốn chiếu, **App v1 + S2** và **App v2 + S2** có thể cùng tồn tại hàng phút hoặc lâu hơn. Ngay cả khi ứng dụng chính đã nâng hết, job chạy theo lịch tuần, đối tác xuất file, read replica, prepared statement cache hoặc worker ít traffic có thể vẫn dùng schema cũ.

Không mặc định “phiên bản cũ đã hết” từ việc một deployment cho thấy 100% pod mới; cần kiểm tra **mọi đường đọc/ghi và tác vụ phụ**.

### 2.2. Tương thích đọc và ghi phải đánh giá riêng

Một thay đổi có thể đọc được nhưng ghi lỗi:

- Thêm cột `NOT NULL` không có giá trị phù hợp cho writer cũ: **INSERT bị từ chối**.
- App cũ đọc được view chứa cột mới, nhưng serializer không hiểu kiểu enum vừa thêm.
- App mới dùng cột mới nhưng backfill mới một phần: **đọc sai hoặc thiếu**.
- App cũ tiếp tục ghi cột cũ trong khi app mới chỉ đọc cột mới: **dữ liệu phân kỳ**.
- Cấu trúc response API vẫn hợp lệ nhưng tính toán tiền/thuế đã đổi semantics: **đúng kiểu nhưng sai nghiệp vụ**.

Cần ghi **read-compatibility**, **write-compatibility** và **data-semantic compatibility**, thay vì một trường `compatible: true`.

### 2.3. Luồng triển khai minh họa

```mermaid
flowchart LR
    A["App v1 + Schema S1"] --> B["Expand schema S1.1 (tương thích cũ)"]
    B --> C["App v1 và v2 cùng hoạt động"]
    C --> D["Backfill + đối soát có kiểm soát"]
    D --> E["App/worker/consumer mới đọc ghi ổn định"]
    E --> F["Chờ hết rollback horizon + dependencies cũ"]
    F --> G["Contract schema S2"]
```

Điểm quan trọng: **Contract** (xóa cột cũ, ép ràng buộc, xóa view compatibility) phải diễn ra sau khi không còn consumer cần giao diện cũ và dữ liệu mới đã được kiểm chứng. Nếu phải rollback từ giữa luồng, cần biết **mốc nào còn tương thích ngược**.

## 3. Những thay đổi schema dễ gây incident

| Thay đổi | Rủi ro tương thích | Rủi ro dữ liệu/hiệu năng |
|---|---|---|
| **Drop/rename column** | SQL, ORM, view, job, prepared statement cũ không tìm thấy cột | Dữ liệu cũ có thể mất; rollback app không mang cột về |
| **Đổi kiểu (type conversion)** | Decoder/driver không tương thích, query cast sai | Tràn số, mất precision, chuyển đổi không khả nghịch, scan/rewrite lớn |
| **Thêm `NOT NULL` / CHECK / FK** | Writer cũ không cung cấp dữ liệu hợp lệ | Dữ liệu lịch sử chưa đạt constraint, lock/validation có thể lâu |
| **Thêm unique constraint/index** | Ghi trùng hợp lệ trước đây bị từ chối | Duplicates lịch sử khiến build thất bại, index invalid cần xử lý |
| **Đổi default** | App cũ dựa vào default cũ, app mới dựa default mới | Dữ liệu mới có ý nghĩa khác nhau qua thời gian |
| **Thêm/đổi enum hoặc trạng thái** | App cũ không hiểu một giá trị mới dù column tồn tại | Consumer xử lý sai nhánh, workflow không thể đảo |
| **Đổi khóa chính/khóa ngoại** | API/ORM/CDC dựa ID cũ bị lỗi | Mapping không một-một, orphan, sai tenant |
| **Đổi bảng phân vùng / routing** | Query chỉ đọc partition cũ | Thiếu/nhân bản dữ liệu, khóa sai, retention rủi ro |
| **Migration trigger/dual-write** | Hai phiên bản cùng ghi đường khác nhau | Đệ quy, duplicate, race, thứ tự cập nhật sai |
| **Thay view/materialized view** | Consumer phụ thuộc tên và kiểu cột | Kết quả stale, thiếu nhóm dữ liệu hoặc sai tổng |
| **Thay schema CDC/event** | Consumer cũ không decode/deserialize | DLQ, backlog, skip event, sai projection downstream |

Không phải mọi thay đổi trên đều nguy hiểm trong mọi engine/version. Ví dụ một số phiên bản PostgreSQL tối ưu việc thêm cột với default hằng nên không cần rewrite toàn bảng, nhưng vẫn có **DDL lock và yêu cầu tương thích**; không suy từ tối ưu đó rằng thao tác luôn không gây gián đoạn.

## 4. Các đường gây ảnh hưởng cần vẽ trước khi can thiệp

### 4.1. Bản đồ ảnh hưởng từ schema đến người dùng

```mermaid
flowchart TD
    D["DDL / schema version / migration runner"] --> DB["Primary DB"]
    DB --> API["API/ORM - phiên bản cũ và mới"]
    DB --> W["Batch/worker/scheduler"]
    DB --> R["Read replica/cache/view"]
    DB --> CDC["Outbox/CDC/connector"]
    CDC --> Q["Queue / events"]
    Q --> PROJ["Search / Analytics / Đối tác"]
    API --> UX["Hành trình người dùng"]
    W --> UX
    R --> UX
    PROJ --> UX
    DB --> AUD["Audit/WAL/backup"]
```

Một thay đổi thành công ở primary có thể gây lỗi ở **một replica chưa áp dụng WAL**, một worker chưa restart hoặc connector không hiểu schema mới. Phải biết hệ thống nào là **nguồn chuẩn**, đâu là projection/cache và ai là owner của mỗi đường phụ thuộc.

### 4.2. Thu thập metadata theo chiều đúng

| Chiều | Dữ liệu cần lấy | Câu hỏi |
|---|---|---|
| **Thay đổi** | Migration ID, checksum, thứ tự step, SQL/logic, version công cụ | Bước nào đã start/commit/failed? |
| **Ứng dụng** | Versions, feature flags, pod/worker, canary/region | Còn code nào dùng hợp đồng cũ? |
| **Database** | Schema catalog, constraint/index state, DB role, transaction/lock | DDL đang giữ lock, đã commit chưa, có phần không áp dụng? |
| **Dữ liệu** | Khóa entity, before/after, backfill checkpoint, bất biến, transaction IDs | Tập nào đúng/sai/chưa chuyển đổi? |
| **Replication/CDC** | WAL/LSN, standby apply, slot/queue, consumer schema, DLQ | Bản mới đã lan đến đâu? |
| **Nghiệp vụ** | Hành trình, deadline, lỗi commit, tính tiền, quyền tenant | Hậu quả đã xác nhận và rủi ro khó đảo ngược là gì? |
| **Thẩm quyền** | IC, DBA/data owner, người phê duyệt rollback/DDL, security | Ai có quyền dừng, sửa hoặc mở lại? |

Cần ghi cả **điều chưa biết**: một migration runner đánh dấu `failed` không chứng minh “không có DDL nào đã commit”, và một log `success` không chứng minh mọi bản ghi đúng.

## 5. Triage: xác định lớp đang hỏng thay vì chỉ đọc lỗi SQL

### 5.1. Bảng đối chiếu triệu chứng và giả thuyết

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng xác minh |
|---|---|---|
| `column does not exist` / `relation does not exist` | App chạy trước DDL, schema/search_path khác, rename/drop, replica chưa bắt kịp | App version, node/role DB, catalog của từng đích |
| `null value violates not-null constraint` | Writer cũ chưa truyền trường, backfill/default chưa phù hợp | Version writer, DDL constraint, dữ liệu và INSERT shape |
| `duplicate key violates unique constraint` | Dữ liệu lịch sử trùng, retry không idempotent, migration tạo key mới sai | Tập khóa trùng, transaction IDs, thời điểm constraint có hiệu lực |
| `invalid input value for enum` / cast error | Giá trị mới không được DB/app decoder hiểu | Enum/schema, version client, serialization path |
| API latency/timeout tăng đúng lúc DDL | DDL chờ/giữ lock, table scan/rewrite, WAL/IO pressure | Wait events, blocking sessions, migration step, CPU/IO |
| Job backfill “xong” nhưng kết quả sai | Mapping sai, race với ghi mới, skip/duplicate, thiếu idempotency | Reconciliation theo key/version và checkpoint |
| API OK nhưng CDC/analytics thiếu | Connector/schema registry mismatch, WAL/queue lag, consumer fail | DLQ, apply offset, schema version và nguồn chuẩn |
| Rollback app khiến lỗi tăng | Schema hoặc dữ liệu mới không còn tương thích v1 | Compatibility matrix, writes do v2 thực hiện, feature state |
| Một tenant lỗi, phần còn lại bình thường | Phân vùng/feature flag/row-level constraint khác nhau | Tenant routing, schema version, dữ liệu cũ chưa chuyển |
| Metric đẹp nhưng user data sai | Vi phạm bất biến mà không có 5xx | So sánh key/version, nghiệp vụ, transaction reconciliation |

Một error message là **triệu chứng tại điểm phát hiện**, không luôn là **nguyên nhân gốc**. Ví dụ `column does not exist` trên một read replica có thể do **apply lag**, không phải primary chưa chạy migration.

### 5.2. Sáu câu hỏi đầu tiên

1. **Người dùng đang không làm được gì?** Đọc, ghi, hoàn tất đơn, thanh toán, xuất báo cáo hay tính toán đúng?
2. **Bước schema/data migration nào gần đây?** Đang chạy, đã commit, thất bại hay mới chuẩn bị?
3. **Có đồng thời App v1 và v2 không?** Kể cả job/consumer chạy hiếm và phiên bản vùng khác?
4. **Có nguy cơ dữ liệu đang tiếp tục bị ghi sai/xóa không?** Nếu có, xác định biện pháp containment đã được ủy quyền.
5. **Điểm nào bảo đảm an toàn để rollback?** Schema tương thích, dữ liệu đã ghi, snapshot và quyền phê duyệt.
6. **Cần bằng chứng nào để xác nhận phục hồi?** Hành trình người dùng, data correctness, replication và deadline.

Không chờ tìm root cause hoàn chỉnh mới gán owner, phân cấp tạm thời hoặc ngăn một luồng ghi phá hủy đang hoạt động theo quyền hạn.

## 6. Phân cấp severity và ưu tiên khi schema migration gây lỗi

### 6.1. Severity dựa tác động, không dựa lỗi của migration tool

Các yếu tố nên xét:

- Bao nhiêu **người dùng, tenant, vùng và hành trình** bị lỗi; đếm theo đối tượng đủ điều kiện.
- Hành trình trọng yếu có bị **mất khả dụng** không?
- Có **mất dữ liệu, ghi sai tiền, sai quyền, sai tenant** hoặc ảnh hưởng bất khả nghịch không?
- Một số phiên bản app còn ghi dữ liệu theo schema cũ, gây phân kỳ không?
- Sự cố còn **đang lan rộng** vì rollout, backfill, CDC hoặc scheduler?
- Có deadline thanh toán, chốt sổ, nghĩa vụ báo cáo/đối tác hoặc an toàn?
- Độ chắc chắn về phạm vi và nguồn quan sát đến đâu?

Một migration hỏng ở bảng log không trọng yếu có thể khác hoàn toàn migration đổi khóa của hệ thanh toán. Severity theo **policy chính thức**, không đặt quy tắc “DDL error = SEV1”. Khi có dấu hiệu sai dữ liệu nhạy cảm, phải kích hoạt nhánh security/privacy tương ứng.

### 6.2. Priority hành động có thể cao dù hiện mới ảnh hưởng nhỏ

Một thay đổi chưa làm mất khả dụng diện rộng nhưng **sắp chạy contract step xóa cột** có thể cần hành động ưu tiên cao để dừng lịch tiếp theo. Ngược lại, một DDL lock đã giải phóng nhưng các bản ghi tiền sai còn tồn tại thì ưu tiên chuyển sang **data reconciliation**. Không hạ mức chỉ vì query latency trở lại bình thường nếu correctness chưa đạt.

### 6.3. Ghi riêng các trạng thái

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `severity_current` | Theo policy, tạm thời | Mức tác động hiện tại được đánh giá |
| `severity_peak` | Mức cao nhất đã xác nhận | Lịch sử không mất khi giảm tác động |
| `incident_state` | `investigating / mitigating / monitoring / resolved` | Giai đoạn xử lý |
| `migration_state` | `planned / executing / partial / applied / blocked` | Tiến độ thay đổi DB |
| `data_state` | `confirmed_good / suspect / corrupted / unknown` | Tính đúng đắn dữ liệu theo phạm vi |
| `compatibility_state` | `v1+S2=FAIL; v2+S2=PASS` | Tương thích của từng nhóm |
| `confidence` | Thấp/trung bình/cao | Chất lượng bằng chứng |

Một trường `migration_status=SUCCESS` không thay được toàn bộ bảng trạng thái này.

## 7. DDL lock và “migration treo”: đánh giá trước khi hủy

### 7.1. Vì sao DDL nhỏ vẫn làm outage?

Một số lệnh `ALTER TABLE` cần khóa mạnh ở PostgreSQL. Nếu transaction đang đọc/ghi giữ lock xung đột, DDL có thể **chờ**. Những transaction đến sau lại có thể bị xếp hàng sau yêu cầu khóa DDL, dẫn tới **lock queue amplification** và API timeout ngay cả khi chưa có schema change nào hoàn tất.

Các rủi ro khác:

- Scan hoặc rewrite bảng lớn làm I/O/CPU tăng, WAL tăng mạnh.
- Constraint validation tạo tải, backlog và contention.
- Index build cạnh tranh tài nguyên; trạng thái build có thể để lại artifact.
- DDL ở primary được nhân bản sang standby, làm replay chậm; query đọc dài trên standby có thể gây recovery conflict.
- Transaction DDL dài giữ lock lâu do gộp quá nhiều bước trong một transaction.
- Migration runner có timeout/lease nhưng DB transaction vẫn đang xử lý hoặc đang rollback.

**Không suy “DDL đơn giản” = “không cần xem lock”**; semantics tùy lệnh, dữ liệu và phiên bản DB.

### 7.2. PostgreSQL: quan sát session đang chờ khóa

Các ví dụ SQL chỉ dành cho **quan sát read-only**, theo quyền giám sát được phê duyệt. Không chạy full-table scan, DML, terminate session hay thay cấu hình trong bài tập. Thông tin `application_name`, session và query có thể nhạy cảm; lưu có kiểm soát.

```sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS transaction_age,
    now() - a.query_start AS query_age,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
  AND (
      a.wait_event_type = 'Lock'
      OR cardinality(pg_blocking_pids(a.pid)) > 0
  )
ORDER BY transaction_age DESC NULLS LAST
LIMIT 50;
```

**Giải thích:** `pg_blocking_pids` xác định PID liên quan tới chặn khóa theo thời điểm quan sát. `query_age` chỉ có nghĩa trong ngữ cảnh trạng thái session; một session `idle in transaction` có thể giữ lock dù câu SQL cuối đã ngừng chạy. Phải phân biệt **blocker**, **waiter**, transaction owner và tác động nếu rollback.

### 7.3. PostgreSQL: quan sát nhóm khóa chưa được cấp

```sql
SELECT
    l.pid,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    a.application_name,
    a.state,
    a.wait_event_type
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a ON a.pid = l.pid
WHERE NOT l.granted
ORDER BY l.pid
LIMIT 50;
```

`pg_locks` có thể phản ánh lock đang chờ trên đối tượng khác quan hệ bảng; `relation_name` có thể NULL. Đây không phải công cụ dựng đầy đủ dependency graph hay bằng chứng session nào “có lỗi”. Không hủy mọi PID có `granted=false` để làm giảm số khóa: chính phiên chờ có thể không phải nguồn chặn.

### 7.4. Thận trọng khi cân nhắc hủy DDL hay transaction

Trước khi cancel/terminate (bằng công cụ được ủy quyền), cần hỏi:

- DDL **chưa được cấp khóa**, đang chạy, hay đã commit một số step?
- DB có hỗ trợ **transactional DDL** cho thao tác này không? Lệnh nào không thể chạy trong transaction block?
- Hủy sẽ rollback bao lâu, có bỏ lại index invalid hoặc cấu trúc dở không?
- Có transaction nghiệp vụ cần hoàn tất trước; có side effects ngoài DB không?
- Nếu DDL bị hủy, app v2 có cần schema mới để hoạt động không?
- Có cách **dừng rollout/traffic** ít nguy hiểm hơn không?
- Ai có thẩm quyền can thiệp và kế hoạch xác minh sau đó?

Ở PostgreSQL, `CREATE INDEX CONCURRENTLY` là ví dụ có semantics riêng, **không chạy trong transaction block** và thất bại có thể để lại **index không hợp lệ** cần xử lý theo quy trình. Không coi trạng thái runner `FAILED` là bằng chứng mọi artifact đã tự biến mất.

## 8. Kiểm tra schema, constraint và index bằng truy vấn đọc

### 8.1. Thực tế schema so với kỳ vọng của ứng dụng

Giả định có quyền đọc catalog phù hợp và biến `:schema_name` / `:table_name` được công cụ truy vấn truyền dưới dạng parameter đáng tin:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = :schema_name
  AND table_name   = :table_name
ORDER BY ordinal_position;
```

Đây là snapshot catalog **trên node/kết nối hiện tại**. Với replica, read routing hoặc schema theo tenant, phải xác định đúng node và `search_path`. Không dùng kết quả primary để chứng minh mọi consumer trên replica đều đã thấy cùng schema.

### 8.2. Xác minh constraint và trạng thái validation

```sql
SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    convalidated AS is_validated
FROM pg_constraint
WHERE conrelid = to_regclass(:qualified_table)
ORDER BY conname;
```

`:qualified_table` là tên bảng được chủ hệ thống cung cấp (ví dụ chuỗi định danh đã kiểm soát). `convalidated=false` có thể xuất hiện trong quá trình áp constraint theo kiểu `NOT VALID`. Không suy “không validated” nghĩa là **không kiểm tra các ghi mới**: với một số loại constraint như CHECK/FK được thêm theo `NOT VALID`, dữ liệu hiện hữu chưa được validate nhưng dữ liệu mới vẫn có thể bị kiểm tra. Phải hiểu loại constraint và phiên bản DB.

### 8.3. Xác minh trạng thái index sau migration

```sql
SELECT
    indexrelid::regclass AS index_name,
    indisvalid AS is_valid,
    indisready AS is_ready
FROM pg_index
WHERE indrelid = to_regclass(:qualified_table)
ORDER BY index_name;
```

Một index có `indisvalid=false` có thể là artifact của build chưa hoàn tất/thất bại; không giả định optimizer sử dụng nó hoặc có thể xóa an toàn ngay. Cần DBA xem trạng thái chính xác, phụ thuộc, tác động ghi và kế hoạch rebuild/cleanup được phê duyệt.

### 8.4. Quan sát áp lực nhân bản khi migration tạo WAL

Trên primary phù hợp:

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

Lag có thể tăng khi migration/batch tạo nhiều WAL hoặc standby bị nghẽn replay. `replay_lag` có thể NULL; không coi NULL là 0. LSN chỉ so khi đúng timeline/lineage, và replication bắt kịp **không chứng minh dữ liệu nghiệp vụ đúng**.

### 8.5. Giới hạn bằng chứng catalog

Catalog cho biết **cấu trúc hiện tại**, không kể toàn bộ lịch sử: DDL nào đã được commit trước/sau một lần retry, giá trị nào đã bị chuyển đổi mất thông tin, hay app nào vẫn dùng prepared statements cũ. Cần kết hợp:

- Migration runner/audit và transaction timeline;
- App/deployment history;
- DB logs, lock and wait metrics;
- Schema registry/connector state;
- Data before/after, backup/restore candidates;
- Kết quả kiểm thử nghiệp vụ và các ID đã commit.

Không gửi nguyên query chứa thông tin nhạy cảm sang kênh công khai chỉ để hỏi nguyên nhân.

## 9. Thao tác khống chế: dừng ở đâu để không tạo thêm lỗi dữ liệu?

### 9.1. Bảng chọn containment

| Tình huống | Biện pháp có thể cân nhắc | Điều kiện/rủi ro |
|---|---|---|
| App mới lỗi với schema chưa mở rộng | Dừng rollout mới, route về app đã biết tương thích khi có căn cứ | Phiên bản cũ có còn tương thích với dữ liệu mới không? |
| App cũ lỗi vì cột bị rename/drop | Giảm traffic tới app cũ; phục hồi compatibility layer hoặc roll-forward schema theo duyệt | App cũ có đang ghi và gây corruption? |
| Migration DDL đang chờ/giữ lock | Tạm hoãn các bước kế tiếp, DBA điều phối transaction/DDL đúng quyền | Hủy/rollback có thể giữ tài nguyên và trạng thái dở |
| Backfill đang ghi sai | Dừng writer/job gây sai và retry path, bảo toàn audit | Dừng scheduler không dừng task đang chạy; kiểm tra in-flight |
| Constraint mới làm lỗi INSERT cũ | Tạm chặn writer không tương thích hoặc cung cấp giá trị hợp lệ theo thiết kế | Không nới constraint một cách mù quáng nếu bảo vệ tính đúng đắn |
| CDC không hiểu event/schema mới | Cô lập event lỗi, giữ queue/DLQ và sửa mapping | Không skip offset hoặc xóa DLQ để giảm lag |
| Migration tạo quá nhiều WAL/load | Giảm batch/concurrency được ủy quyền, hạn chế report cạnh tranh | Cần xét deadline, backlog/retention và primary/replica capacity |
| Đã mất/corrupt dữ liệu | Bảo vệ bản đúng, snapshot và log; lập phương án sửa/restore riêng | Không restore đè toàn DB khi có ghi hợp lệ sau snapshot |

Khống chế có thể được thực hiện **trước khi xác định nguyên nhân gốc hoàn chỉnh** nếu cần ngăn hại khẩn trong quyền đã cấp. Nhưng **không lấy quyền dừng một job làm quyền sửa hoặc phục hồi dữ liệu hàng loạt**.

### 9.2. Xác minh thực sự đã dừng

- Đã dừng **scheduler** chưa đủ; job hiện tại hoặc worker clone có thể vẫn chạy.
- Đã rollback **deployment** chưa đủ; prepared statement/session cũ hoặc consumer khác còn dùng schema mới/cũ.
- Đã vô hiệu **feature flag** chưa đủ; propagation lag, request in-flight hoặc cached config có thể còn ghi.
- **Control plane ACK** khác với **không còn commit sai**.
- DB connection giảm không chứng minh **dữ liệu đúng** hoặc migration step chưa commit.

Cần log **command sent, ACK, transaction cuối, last bad commit, containment verified** và phạm vi quan sát để không cắt mất cửa sổ ảnh hưởng.

### 9.3. Bảo vệ phần dữ liệu chưa bị ảnh hưởng

Không restore toàn bộ database về trước migration khi một nhóm bản ghi đã bị chuyển đổi sai và các tenant khác vẫn có ghi hợp lệ. Nên:

1. Xác định writer/version, cửa sổ, tenant và tập entity nguy cơ.
2. Bảo toàn snapshot, WAL/CDC, audit và schema hiện tại.
3. Xác định **confirmed corrupted / potentially affected / verified unaffected / unknown**.
4. Đánh dấu dữ liệu không được phép sửa bằng **allowlist ID, cột, version** trong kế hoạch repair.
5. Thử repair trên bản tách biệt; xem diff ngoài allowlist.
6. Kiểm tra optimistic concurrency/precondition để không ghi đè cập nhật mới hợp lệ.
7. Đối soát downstream, cache, index và giao dịch đã gửi đối tác.

Không coi phần bù của tập đã tìm thấy sai là **verified unaffected** nếu audit chưa đủ độ bao phủ.

## 10. Chiến lược triển khai tương thích: expand → migrate → contract

### 10.1. Một ví dụ đơn giản: chuyển `orders.status_text` sang `orders.status_code`

Giả định ứng dụng v1 lưu trạng thái ở `status_text`. Nhóm muốn dùng `status_code` trong v2. Cách chuyển trực tiếp bằng rename/drop sẽ khiến v1 lỗi khi cả hai phiên bản còn chạy.

Một kế hoạch theo pha:

| Pha | Schema/data | Ứng dụng/consumer | Cổng kiểm tra |
|---|---|---|---|
| **E1 — Expand** | Thêm `status_code` dạng cho phép giá trị chưa có; giữ `status_text` | v1 tiếp tục hoạt động, v2 chưa bắt buộc đọc field mới | App v1 đọc/ghi bình thường, DDL lock chấp nhận |
| **E2 — Compatible write** | Thiết kế đồng bộ hai biểu diễn hoặc chuyển đổi đáng tin trong transaction/đường event | v1 và v2 cùng được hỗ trợ có điều kiện | Không lệch giá trị mới, không duplicate/race |
| **M1 — Backfill** | Chuyển các record lịch sử theo mapping có version | Job có checkpoint, retry idempotent, giới hạn tài nguyên | Đủ coverage, invariant và counts theo ID |
| **M2 — Read switch** | `status_code` đã có trên tập đủ điều kiện | v2 đọc mã mới, có fallback/khả năng quan sát theo thiết kế | Khớp source, không mất hành trình hoặc enum mismatch |
| **C1 — Drain old consumers** | Giữ hai field tạm thời | Tắt/upgrade v1, batch, BI, CDC/export cũ | Không còn reader/writer dựa `status_text` |
| **C2 — Contract** | Chỉ lúc an toàn mới xem xét xóa field cũ, siết constraint | v2 và consumer đã tương thích | Rollback horizon kết thúc, có recovery plan, validation |

**Dual-write không tự động an toàn.** Hai ghi riêng biệt không cùng transaction có thể lệch; trigger có thể tạo vòng lặp; old writer không biết field mới. Tùy dữ liệu, có thể dùng **một nguồn chuẩn và derived projection**, transaction atomic nếu cùng DB, outbox với idempotent consumer hoặc compatibility view có thiết kế rõ. Mọi lựa chọn phải kiểm chứng ordering, retry và lỗi giữa chừng.

### 10.2. Sơ đồ kiểm chứng qua từng pha

```mermaid
flowchart TD
    A["Baseline v1/S1 đúng"] --> B["Expand schema, giữ giao diện cũ"]
    B --> C{"v1 còn đọc/ghi đúng?"}
    C -->|"Không"| X["Dừng rollout, containment và xem compatibility"]
    C -->|"Có"| D["Chuyển writer với kiểm chứng atomicity/idempotency"]
    D --> E["Backfill giới hạn, checkpoint và đối soát"]
    E --> F{"Coverage, correctness, freshness đạt?"}
    F -->|"Không"| Y["Pause backfill, giữ dữ liệu và sửa mapping"]
    F -->|"Có"| G["Switch reader, quan sát mọi consumer"]
    G --> H{"Còn reader/writer phụ thuộc schema cũ?"}
    H -->|"Có"| I["Giữ compatibility, cập nhật phụ thuộc"]
    I --> H
    H -->|"Không"| J["Phê duyệt contract sau rollback horizon"]
    J --> K["Contract từng bước, xác minh dữ liệu và user journeys"]
```

Pha contract cần runbook riêng. **Không gộp expand, backfill hàng triệu row và drop old column vào một migration không có cổng dừng**, đặc biệt nếu muốn zero/low downtime.

### 10.3. Backfill an toàn phải nghĩ đến cập nhật đồng thời

Một record được backfill lúc 10:00 có thể được người dùng sửa hợp lệ lúc 10:01. Job retry lúc 10:02 nếu dùng giá trị snapshot cũ có thể **ghi đè phiên bản mới**. Cần:

- Điều kiện version/commit marker, khóa idempotency và xử lý conflict.
- Chia batch có giới hạn và checkpoint bền vững.
- Đo progress theo **key coverage**, không chỉ số câu lệnh chạy thành công.
- Rà soát mapping và các giá trị không có phép chuyển đổi 1-1.
- Theo dõi WAL, lock, CPU/IO, lag replica và tác động OLTP.
- Đối soát giá trị mới với bất biến nghiệp vụ, không chỉ `IS NOT NULL`.
- Lưu before/after và quyền phê duyệt cho dữ liệu tài chính/nhạy cảm.

“Backfill complete” phải có nghĩa được định nghĩa: **đã quét**, **đã ghi**, **đã kiểm tra**, hay **đã nhìn thấy ở mọi consumer**? Các mốc này khác nhau.

## 11. Quyết định rollback, roll-forward hay giữ nguyên để khống chế

### 11.1. Ma trận quyết định

| Trạng thái | Có thể cân nhắc | Tránh suy diễn |
|---|---|---|
| Migration chưa commit, chỉ đang đợi lock | Xem xét hủy/chờ theo DBA, dừng release mới, giảm lock pressure | “Failed” = chắc chắn DB không đổi |
| Expand tương thích đã commit, app v2 lỗi | Rollback app/feature flag về v1 **nếu v1+S2 đã kiểm chứng** | Rollback app tự đảo DDL |
| Drop/rename phá v1, DDL đã commit | Roll-forward compatibility hoặc chuyển toàn bộ consumer theo plan | Chạy lại v1 sẽ tự hoạt động |
| Backfill mới một phần | Tạm dừng job, giữ checkpoint, sửa mapping/retry có điều kiện | Chạy lại toàn bộ an toàn dù không idempotent |
| Thay đổi kiểu làm mất precision/thông tin | Dùng nguồn tốt/audit, sửa chọn lọc có phê duyệt | Downcast tự khôi phục giá trị gốc |
| Thêm constraint phá writer cũ | Sửa writer hoặc kế hoạch constraint có kiểm soát | Thả constraint luôn an toàn dữ liệu |
| Index concurrent build thất bại | DBA kiểm tra artifact, plan và trạng thái index | Runner failed = không có index invalid |
| CDC/consumer phá vì schema version | Compatibility adapter, sửa decoder, reprocess có kiểm soát | Queue rỗng chứng minh downstream đúng |
| Failover trong khi migration đang chạy | Bảo toàn timeline, kiểm tra DDL/commit/replay/role | Replica có thể tự nhận mọi thay đổi |

**Rollback dữ liệu** có chi phí cao hơn rollback code. Nếu restore snapshot trước sự cố, mọi giao dịch hợp lệ xảy ra sau snapshot có thể mất; PITR thường nên được **thử ở môi trường cô lập** để dựng bản ứng viên/đối soát trước khi quyết định merge hoặc phục hồi.

### 11.2. Down migration không phải “undo” đáng tin cậy

Ví dụ rủi ro:

- `DROP COLUMN` có thể loại bỏ dữ liệu cũ.
- Đổi kiểu với làm tròn/cắt ngắn có thể làm mất precision.
- Hợp nhất hai entity hoặc hai bảng không có ánh xạ ngược duy nhất.
- Migration sửa tiền/đơn đã được gửi sang hệ thống đối tác.
- Thay enum và nghiệp vụ khiến giá trị mới không có tương đương cũ.
- Rollback schema trong khi App v2 vẫn ghi có thể tạo sự cố lần hai.

Muốn quay về trạng thái cũ cần chứng minh **reversibility của schema**, **reversibility của dữ liệu** và **compatibility của mọi writer/consumer**. Cùng một nút rollback không thể thay ba phép kiểm tra.

### 11.3. Quyền phê duyệt và điều kiện hành động

IC phối hợp:

- **Technical Lead / on-call** đề xuất lựa chọn và rủi ro.
- **DBA / Data Owner** xác minh trạng thái DDL, dữ liệu, backup, RPO.
- **Business owner** xác nhận mức chấp nhận gián đoạn hoặc chỉnh dữ liệu.
- **Security/Privacy** tham gia nếu sai quyền, tenant hoặc thông tin nhạy cảm.
- **Approver theo policy** quyết định thao tác vượt quyền, đặc biệt DDL phá dữ liệu/restore toàn cụm.

Nếu có emergency control đã được ủy quyền trước, có thể dùng để **khống chế tổn hại đang diễn ra**, với audit và hậu kiểm. Không tự dùng quyền shell để thay thế thẩm quyền phê duyệt.

## 12. Bảo toàn dữ liệu và bằng chứng trước khi sửa

### 12.1. Những thứ nên giữ

- **Migration manifest:** ID, checksum, các step, trạng thái runner, version script.
- **Catalog snapshot:** schema, constraint/index state, default, view/function, DB role.
- **Transaction/WAL/CDC:** mốc commit, event IDs, offsets, replication LSN/timeline nếu liên quan.
- **App/deploy:** version, feature flags, từng pool/worker, request/trace IDs, lỗi.
- **Data before/after:** khóa entity, tenant, cửa sổ, bản tốt ứng viên, kết quả bất biến.
- **Backup/PITR:** điểm khôi phục và kết quả test restore; **có backup không đồng nghĩa restore được**.
- **Side effects:** thanh toán, email, export, đối tác và những giao dịch đã ACK nhưng client timeout.
- **Decision log:** ai cho phép dừng, rollback, sửa dữ liệu; tại sao và phạm vi.
- **Tập dữ liệu:** confirmed bad, potential, unknown, verified unaffected theo điều kiện đo.
- **Telemetry coverage:** nguồn còn sống, sampling, độ mới của log và vùng chưa quan sát.

Không sao chép bản dump nhạy cảm lên incident chat không được phép. Bằng chứng phải có quyền truy cập, thời điểm, checksum/ID và retention theo quy trình của tổ chức.

### 12.2. Tách snapshot phục vụ điều tra với nguồn được phép phục hồi

Một snapshot chụp **sau khi migration lỗi** có thể đã chứa dữ liệu hỏng; nó vẫn hữu ích để rollback một thao tác repair hoặc điều tra timeline. Bản trước migration có thể **thiếu giao dịch hợp lệ phát sinh sau đó**. Vì vậy:

1. Không coi snapshot mới nhất là nguồn đúng.
2. Không coi snapshot cũ nhất là bản có thể khôi phục đè production.
3. Thử khôi phục trong môi trường cô lập với kiểm tra consistency point.
4. Dựng kế hoạch **selective merge / correction / backfill** theo source of truth và business invariants.
5. Kiểm soát phiên bản entity để không ghi đè cập nhật hợp lệ.
6. Xác minh downstream/đối tác sau khi sửa.

Một data repair thành công phải chứng minh **các bản ghi sai đã đúng** *và* **các bản ghi lành không bị sửa nhầm**.

## 13. Incident Command: phối hợp các luồng công việc

### 13.1. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Đánh giá tác động và severity, điều phối ưu tiên, người ra quyết định, nhịp cập nhật và tiêu chí recovery |
| **Release/Application Lead** | Lập ma trận phiên bản, xác định active writers/readers, rollback code/flag an toàn, kiểm tra client |
| **DBA/Schema Lead** | Kiểm tra lock, DDL commit state, catalog/index/constraint, WAL/replay, đề xuất xử lý schema |
| **Data/Backfill Lead** | Định lượng phạm vi đã chuyển đổi, mapping, checkpoint, tính đúng đắn và kế hoạch repair |
| **Impact/Observability Lead** | Đo user journey, tenant/vùng, phân biệt confirmed/potential/unknown và telemetry coverage |
| **Business Owner** | Xác nhận bất biến, deadline, nghĩa vụ và quyền sửa các kết quả nghiệp vụ |
| **Security/Privacy Lead** | Chỉ huy nhánh sai quyền/tenant/dữ liệu nhạy cảm theo policy |
| **Communications Lead / Scribe** | Ghi timeline, quyết định, đối tượng truyền thông, lần cập nhật tiếp |

Một nhóm nhỏ có thể kiêm vai trò; một sự cố phức tạp nên tách **containment**, **schema compatibility**, **data reconciliation**, **downstream** và **communications**. Tránh nhiều DBA/engineer chạy migration sửa đồng thời mà không có một Technical Lead điều phối.

### 13.2. Quy trình phối hợp

```mermaid
flowchart TD
    A["Báo lỗi sau deploy/migration"] --> B["IC xác minh impact, versions và schema state"]
    B --> C{"Có ghi sai/xóa sai hoặc nguy cơ lan nhanh?"}
    C -->|"Có"| D["Khống chế trong quyền, giữ WAL/audit/snapshot"]
    C -->|"Không rõ"| E["Điều tra DDL/lock/app/consumer song song"]
    D --> E
    E --> F["Lập ma trận app versions + schema + data state"]
    F --> G{"Phương án quay về có tương thích và bảo toàn dữ liệu?"}
    G -->|"Có, được duyệt"| H["Rollback phần phù hợp với verification gates"]
    G -->|"Không/chưa biết"| I["Roll-forward/compatibility layer có kiểm soát"]
    H --> J["Đối soát data, CDC, transaction và user journey"]
    I --> J
    J --> K{"Đạt correctness + availability + stability?"}
    K -->|"Chưa"| E
    K -->|"Có"| L["Monitoring/handoff, truyền thông và postmortem"]
```

Nếu một lệnh DDL đang làm nghẽn hàng nghìn request, có thể cần khống chế trước khi hoàn thành toàn bộ root-cause analysis; nhưng **hủy transaction hoặc DDL** vẫn phải xem rủi ro và quyền.

### 13.3. Timeline minh họa

| Thời điểm ICT | Phát hiện/quyết định | Điều cần chứng minh |
|---|---|---|
| **09:00** | Bắt đầu expand schema cho đơn hàng | Schema cũ vẫn phục vụ App v1 |
| **09:04** | DDL đợi lock, API checkout bắt đầu timeout | Có blocker chain hay do query khác? |
| **09:07** | IC mở incident, dừng rollout app v2 | Còn pod/worker nào đã chạy v2? |
| **09:12** | DBA đánh giá xử lý DDL theo quyền | DDL đã commit hay đang rollback? |
| **09:18** | Schema đạt trạng thái phù hợp, app v1 còn lỗi INSERT | Constraint/default đã khiến v1 không tương thích? |
| **09:24** | Chọn compatibility fix thay vì rollback schema mù quáng | Dữ liệu v2 đã ghi có bảo toàn được? |
| **09:40** | Checkout hai phiên bản kiểm tra end-to-end | Giao dịch timeout đã commit/trùng chưa? |
| **10:15** | Sau ổn định, chuyển monitoring có bàn giao | Backfill, CDC, replicas và dữ liệu tồn dư có owner? |

Các mốc là giả định, không phải SLA. Nếu sự cố thực có deadline nghiệp vụ hoặc policy cập nhật khác, dùng nhịp đã được phê duyệt.

## 14. Tám tình huống ứng cứu có tính phân biệt

### Tình huống A — Rename cột khi ứng dụng cũ còn sống

**Quan sát:** Migration đổi `customers.email` thành `customers.email_address`; 30% pods App v1 còn dùng `email` nên API lỗi.

**Phân loại:** **Incompatibility giữa app version và schema**, có thể gây availability; chưa có cơ sở nói mất dữ liệu.

**Ứng cứu:** Dừng rollout/route các phiên bản không tương thích; DBA/data owner xác minh DDL đã commit, compatibility adapter/roll-forward và dữ liệu. Không tự restore DB chỉ vì cột đổi tên.

**Khôi phục:** Kiểm tra đọc/ghi email qua mọi phiên bản còn phục vụ, worker/BI/CDC, dữ liệu có đủ và đúng; xác nhận không còn consumer bị bỏ sót.

### Tình huống B — Thêm `NOT NULL` khi writer cũ không gửi field

**Quan sát:** Cột `region_code` mới không cho NULL, một batch cũ ghi thiếu trường; INSERT bị từ chối. App v2 bình thường.

**Phân loại:** **Write compatibility failure** tập trung ở batch, không nhất thiết schema bị hỏng.

**Ứng cứu:** Pause batch nguy cơ, tìm contract và dữ liệu hợp lệ cần cung cấp; xem trạng thái constraint/default, tránh tự ý bỏ constraint nếu nó bảo vệ tính đúng đắn.

**Khôi phục:** Batch tạo record hợp lệ, các record thất bại được xử lý idempotent, không thiếu/trùng, không còn writer khác bị chặn.

### Tình huống C — DDL chờ lock tạo hàng dài timeout

**Quan sát:** `ALTER TABLE` ngắn trên lý thuyết nhưng chờ transaction báo cáo kéo dài, các request sau bị xếp hàng.

**Phân loại:** **Availability/performance incident do lock contention**, không tự kết luận corruption.

**Ứng cứu:** DBA xác định blocker/waiter, transaction owner và tác động hủy/chờ; IC ra quyết định theo policy, tránh kill session không rõ.

**Khôi phục:** Hết lock queue, API/DB latency và user journey phục hồi, schema step state rõ, không có transaction tiền pending chưa đối soát.

### Tình huống D — Backfill đổi đơn vị tiền sai

**Quan sát:** Migration chuyển `amount_cents` sang `amount_units` nhưng mapping chia sai hoặc làm tròn không phù hợp; nhiều row có kiểu hợp lệ nhưng số tiền sai.

**Phân loại:** **Data corruption**, không chỉ migration exception; có thể liên quan nghĩa vụ tài chính.

**Ứng cứu:** Ngăn job ghi sai và đường publish theo quyền, bảo toàn bản tốt/audit; xác định committed IDs, rule đúng và hệ thống đã tiêu thụ.

**Khôi phục:** Repair chọn lọc có phê duyệt và version precondition, đối soát tiền/đối tác, xác minh phần chưa sai không đổi. Không cho down migration tự động nếu precision đã mất.

### Tình huống E — Concurrent index build thất bại nhưng artifact còn

**Quan sát:** Migration runner báo thất bại trong `CREATE INDEX CONCURRENTLY`; query vẫn chậm, catalog thấy index `indisvalid=false`.

**Phân loại:** **Index migration chưa đạt**, cần xem ảnh hưởng hiệu năng và trạng thái artifact, không phải mất bảng.

**Ứng cứu:** DBA xác minh index state, lock/resource, kế hoạch xử lý/rebuild theo quy trình. Không tự đánh dấu migration complete, không drop bừa khi chưa biết phụ thuộc.

**Khôi phục:** Index cuối có trạng thái hợp lệ, workload query/insert không suy giảm, chạy lại theo điều kiện đã thử và được duyệt.

### Tình huống F — Enum mới khiến consumer cũ dừng xử lý

**Quan sát:** App v2 ghi `order_state=REVIEW_REQUIRED`, consumer v1 không có nhánh xử lý trạng thái này và DLQ tăng.

**Phân loại:** **Semantic incompatibility ở downstream** dù DB và API đều có thể 200.

**Ứng cứu:** Khoanh nhóm event, giữ DLQ/offset, cập nhật decoder/logic hoặc compatibility mapping có policy, không skip event chưa xử lý.

**Khôi phục:** Event IDs được apply đúng, không duplicate, ordering và business invariants đạt; dashboard/đối tác thấy trạng thái đúng, đủ mới.

### Tình huống G — App rollback nhưng schema và dữ liệu đã đổi

**Quan sát:** App v2 triển khai và ghi một số record theo field mới; app rollback về v1 ngay, rồi v1 đọc nhầm hoặc ghi thiếu dữ liệu mới.

**Phân loại:** **Rollback không an toàn do data/compatibility state**, nguy cơ sai dữ liệu mới.

**Ứng cứu:** Dừng rollback thêm nếu gây hại, đánh giá matrix v1+S2; lựa chọn roll-forward compatibility hoặc chuyển về phiên bản có thể đọc cả hai định dạng.

**Khôi phục:** Các record do v2 tạo được v1/v2 xử lý đúng theo kế hoạch, không mất ghi đã ACK; có cổng phê duyệt trước khi contract.

### Tình huống H — Migration hoàn tất primary nhưng read replica/CDC chậm

**Quan sát:** Primary đã có cột mới, standby hoặc logical consumer vẫn chưa áp dụng đủ thay đổi; API đọc một vùng báo lỗi/hiển thị cũ.

**Phân loại:** Có thể là **replication/apply lag hoặc incompatibility của consumer**, không mặc định phải chạy lại DDL.

**Ứng cứu:** Xác định đường đọc, timeline/LSN, trạng thái receiver/CDC, schema registry và tính đúng của read routing; chọn mitigation không làm quá tải primary.

**Khôi phục:** App từng vùng đọc/ghi đúng, replica/consumer bắt kịp mục tiêu, tập key/version khớp data contract; không chỉ thấy WAL lag giảm.

## 15. Truyền thông trong incident migration

### 15.1. Cập nhật cần tách điều đã xác nhận và giả thuyết

| Câu thiếu căn cứ | Cách viết tốt hơn |
|---|---|
| “DB bị hỏng do migration” khi API báo thiếu cột | “Một số phiên bản ứng dụng không tương thích với schema hiện tại; đang kiểm tra tác động dữ liệu” |
| “Rollback đã hoàn tất nên dữ liệu an toàn” | “Đã khôi phục phiên bản ứng dụng; đang xác minh những bản ghi đã commit và khả năng đọc/ghi tương thích” |
| “Không mất dữ liệu vì có backup” | “Có bản phục hồi ứng viên; đang thử restore và đối soát giao dịch trong cửa sổ sự cố” |
| “Migration success nên lỗi từ app” | “Runner báo áp dụng schema xong; đang kiểm tra constraint, client versions và dữ liệu nghiệp vụ” |
| “CDC đã bắt kịp nên không thiếu record” | “Tiến độ consumer đạt theo chỉ số; đang đối chiếu key/version và event đã bị reject” |
| “Bỏ constraint là sửa xong” | “Thay đổi constraint có thể khôi phục khả dụng nhưng cần đánh giá tính đúng đắn và quyền phê duyệt” |

### 15.2. Mẫu cập nhật nội bộ

> **09:26 ICT — INC-SCHEMA-EXAMPLE — Đang giảm thiểu**
>
> **Đã xác nhận:** Checkout vùng Đông có tỷ lệ thất bại tăng từ 09:04. Một số pod App v1 còn tạo INSERT không tương thích với constraint mới trên `orders`. Migration DDL đã hoàn tất phần schema, nhưng trạng thái batch và CDC đang kiểm chứng.
>
> **Điều chưa biết:** Bao nhiêu giao dịch client timeout thực tế đã commit; có các worker ít hoạt động còn dùng schema cũ không; có dữ liệu ghi sai không.
>
> **Mitigation:** Đã dừng rollout tiếp, cô lập đường write không tương thích và triển khai compatibility fix sau phê duyệt. Không restore database.
>
> **Workstreams:** App owner xác minh toàn bộ versions/flags; DBA kiểm tra constraint và lock; data owner đối soát transaction IDs; impact lead đo user journey; IC cập nhật severity và cadence.
>
> **Cập nhật tiếp:** Sau kiểm chứng ghi end-to-end và đối soát dữ liệu trong cửa sổ 09:04–09:26.

Đối với khách hàng, ưu tiên diễn đạt **chức năng nào bị ảnh hưởng, trạng thái xử lý, có cần tránh retry không nếu đã được nghiệp vụ phê duyệt và mốc cập nhật tiếp**. Không công bố SQL, dữ liệu cá nhân hoặc giả thuyết “mất tiền/mất dữ liệu” khi chưa có căn cứ.

### 15.3. Giữ một nguồn trạng thái chung

Khi nhiều nhóm cùng tham gia, một **communications lead** cần tổng hợp tình trạng từ IC, app, DBA, data và downstream. Tránh mỗi nhóm thông báo “đã xong” theo chỉ số riêng:

- App team nói code rollback xong.
- DBA nói DDL commit hoàn tất.
- Data team nói backfill còn một phần.
- CDC team nói consumer chưa decode được event mới.

Bản tin tổng thể chỉ xác nhận **recovery** sau khi các cổng có ý nghĩa nghiệp vụ đạt hoặc phần tồn dư được bàn giao minh bạch theo policy.

## 16. Hồ sơ runbook: ánh xạ quyền, tương thích, dữ liệu và quyết định

### 16.1. YAML mẫu dùng trong diễn tập

Ví dụ là **hồ sơ học tập**, không phải schema có hiệu lực hoặc lệnh vận hành:

```yaml
incident_id: INC-SCHEMA-COMPAT-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating

classification:
  severity_current: "Theo policy"
  severity_peak: "Lưu theo chính sách"
  confidence: medium
  affected_journey: checkout

change:
  migration_id: add-orders-region-code
  migration_runner_state: applied
  db_catalog_verified: true
  schema_version: S2
  data_backfill_state: incomplete
  last_known_good_app: v1

compatibility:
  app_v1_schema_s2:
    read: pass_in_sample
    write: fail_for_missing_region_code
  app_v2_schema_s2:
    read: pass_in_sample
    write: pass_in_sample
  legacy_batch_schema_s2: unknown
  cdc_subscribers: under_review

impact:
  affected_tenants: "Đang phân loại"
  acknowledged_transactions_reconciled: false
  potential_data_corruption: unknown
  replica_apply_state: under_review

containment:
  risky_rollout_paused: true
  incompatible_writer_fenced: pending
  schema_change_history_preserved: true
  evidence_and_backup_protected: true

decision:
  owner: incident-commander
  technical_lead: app-oncall
  data_owner: data-oncall
  database_owner: database-oncall
  selected_path: "Compatibility roll-forward"
  reason: "Rollback app về v1 chưa được chứng minh write-safe"
  database_restore_authorized: false
  next_review: "Sau khi kiểm tra v1/v2 và batch"

recovery_gates:
  no_new_incompatible_writes: pending
  affected_journeys_pass: pending
  data_invariants_pass: pending
  backfill_scope_reconciled: pending
  cdc_replica_consistency_pass: pending
  residual_work_has_owner: pending
```

Trong hồ sơ thật, dùng timestamps tuyệt đối có timezone, ID bằng chứng, quyền truy cập và mã phê duyệt. `unknown` và `pending` **không phải** `false` hay `PASS`. Không ghi dữ liệu bí mật/khách hàng vào tệp trạng thái chia sẻ rộng.

### 16.2. Mã giả kiểm soát quyết định

```text
impact = assess_user_journeys_and_data_harm()
changes = collect_migration_steps_and_actual_catalog()
versions = inventory_all_app_workers_consumers_and_routes()

if credible_ongoing_bad_writes_or_destructive_migration:
    request_authorized_containment()
    preserve_audit_wal_snapshots_and_inflight_ids()

matrix = evaluate_read_write_semantic_compatibility(
    versions, changes, real_data_state
)

if database_ddl_is_blocked_or_in_progress:
    ask_database_owner_for_safe_lock_and_commit_review()

if old_app_is_safe_with_current_schema_and_data:
    consider_scoped_app_rollback_with_approval()
else:
    consider_compatibility_roll_forward_with_approval()

if data_conversion_has_run:
    classify_confirmed_potential_unknown_and_verified_unaffected()
    dry_run_scoped_repair_on_isolated_candidate()
    do_not_restore_or_mass_update_without_separate_approval()

verify_current_and_legacy_user_journeys()
reconcile_acknowledged_transactions_and_downstream_cdc()
verify_no_new_bad_writes_and_stability()

record_current_severity_peak_severity_owner_and_next_update()
```

Đây là mã giả, không tự phê duyệt hay thực hiện bất kỳ DDL/DML nào. Chọn rollback và roll-forward dựa **bằng chứng tương thích/dữ liệu hiện tại**, không chỉ tốc độ thao tác.

## 17. Cổng kiểm chứng phục hồi trước khi hạ SEV hoặc đóng incident

### 17.1. Bảy cổng cần có

| Cổng | Bằng chứng tối thiểu | Không đủ để kết luận |
|---|---|---|
| **G1 — Schema state** | Catalog, constraint, index, migration steps đạt trạng thái được lựa chọn | Chỉ một dòng `migration success` |
| **G2 — Compatibility** | Các app/worker/consumer còn chạy đọc/ghi đúng với schema hiện tại | Một pod mới `Ready` |
| **G3 — User journey** | Người dùng/tenant/vùng bị ảnh hưởng hoàn tất thao tác theo SLO | API 200 một lần |
| **G4 — Data correctness** | Bất biến, key/version, transaction IDs và mapping sau backfill được đối soát | Đếm số hàng hoặc `NOT NULL` đơn lẻ |
| **G5 — Durability** | Ghi đã ACK trong cửa sổ được xác minh, không mất/trùng ngoài phương án được duyệt | Có backup hoặc WAL chưa thử |
| **G6 — Downstream/freshness** | CDC, replicas, index, report/đối tác nhận định dạng đúng và đủ mới | Queue lag=0, không còn lỗi trong app chính |
| **G7 — Stability/handoff** | Không còn đường lỗi đang hoạt động, đã qua cửa sổ rủi ro, việc tồn dư có owner và trigger tái escalation | Rollback/DDL kết thúc chưa đầy vài phút |

Một sự cố có thể chuyển `monitoring` theo policy khi kỹ thuật đã ổn nhưng còn xử lý hậu quả được quản lý rõ. Không gọi **resolved** nếu có dữ liệu tiền sai hoặc ghi đã ACK bị thiếu mà chưa có quyết định và người chịu trách nhiệm.

### 17.2. Điều kiện đánh giá lại severity

- **Nâng mức** khi phạm vi mở rộng, ghi sai/lộ dữ liệu, migration phá nhiều reader/writer, hoặc việc sửa tạo hậu quả khó đảo ngược.
- **Giữ mức** khi đã stop rollout nhưng vẫn có dữ liệu sai, transaction pending, CDC không tương thích hoặc rủi ro constraint chưa kiểm chứng.
- **Giảm tác động hiện tại** sau khi xác nhận hành trình, correctness và ổn định; nếu chính sách giữ severity đỉnh, cập nhật state/current impact thay vì đổi lịch sử.
- **Chuyển cấp lại** khi batch kế tiếp chạy lỗi, worker cũ hoạt động trở lại, lock queue tái xuất hiện, replication lag tăng hoặc bất biến sai trở lại.

Khi severity thay đổi, IC phải xem lại **lực lượng, cadence truyền thông, quyền phê duyệt và các đường chuyển cấp**.

## 18. Diễn tập ứng cứu và postmortem không đổ lỗi

### 18.1. Năm bài tập tabletop

**Bài tập A — Rename trong rolling deployment.** App v1 còn 30% traffic, schema đã drop cột cũ; một số request ghi mới đã commit. Nhóm xây ma trận v1/v2 × S2, quyết định rollback hay compatibility roll-forward và cách kiểm chứng dữ liệu.

**Bài tập B — DDL lock chain.** Migration `ALTER TABLE` chờ một transaction `idle in transaction` và checkout timeout tăng. Nhóm xác định blocker, quyền xử lý, rủi ro cancel và điều kiện hết ảnh hưởng.

**Bài tập C — Backfill sai tiền.** Script chuyển đơn vị tiền chạy 40%, có 2.000 order nghi sai và 100.000 order lành. Nhóm phân loại candidate/confirmed/unknown/verified unaffected, thiết kế selective repair không ghi đè dữ liệu lành.

**Bài tập D — Constraint bật sớm.** `NOT NULL` làm batch đêm thất bại, nhưng App v2 online vẫn tốt. Nhóm phải phát hiện dependency ít hoạt động, giữ retry/idempotency và quyết định cách khôi phục write compatibility.

**Bài tập E — CDC schema mismatch.** Primary và app OK, consumer cũ không hiểu enum mới; queue backlog tăng. Nhóm xác minh schema contract, tránh skip offset, lựa chọn adapter/upgrade và đối soát downstream.

Bài tập nên chấm theo **độ chính xác của bằng chứng, khả năng khoanh vùng, tác động dữ liệu sạch, quyền thao tác, quality of handoff và user recovery**, không theo việc nhớ tên một câu SQL.

### 18.2. Câu hỏi postmortem

- Vì sao migration không được chia **expand/migrate/contract** với cổng tương thích?
- Có kiểm thử **App v1 + S2** và **App v2 + S1/S2**, cả đọc lẫn ghi không?
- Danh sách worker/cron/CDC/BI/đối tác có đủ để quyết định contract không?
- Hệ thống có giới hạn lock/DDL time và thử migration trên dữ liệu đại diện không?
- Có phát hiện sớm **constraint/index state, long transaction, WAL/replication lag** không?
- Backfill có idempotency, version precondition, dry-run và đo invariants không?
- Có nhầm **rollback code**, **down schema** và **khôi phục dữ liệu** thành một thao tác không?
- Có đường truy cập backup/PITR đã thử ở môi trường cô lập không?
- Bước emergency pause/kill có đúng người được ủy quyền và có audit không?
- Vì sao người dùng hoặc một consumer downstream phát hiện sai trước monitor nghiệp vụ?
- Truyền thông có tách confirmed/potential/unknown và nêu mốc đánh giá mới không?
- Cần thêm công cụ gì để phát hiện **schema drift, version skew và các consumer ít hoạt động**?

Đầu ra phải có **owner, hạn và tiêu chí nghiệm thu**: compatibility tests, schema contract registry, migration linter, rollout gates, lock-timeout policy, backup/restore rehearsal, dry-run selective repair, validation SLI, on-call drill và quyền emergency control được diễn tập. Postmortem xem xét điều kiện hệ thống khiến quyết định khó, **không quy lỗi cho cá nhân** vì một giả định thiết kế chưa được tài liệu hóa.

## 19. Checklist ứng cứu lỗi migration/schema incompatibility

- [ ] Đã xác định **user journey, phạm vi tenant/vùng, thời điểm và rủi ro nghiệp vụ**.
- [ ] Đã tách **DDL/schema migration, backfill/data migration và app/consumer rollout**.
- [ ] Đã lấy **migration step/ID, trạng thái commit, catalog hiện tại, version ứng dụng và worker**.
- [ ] Có **ma trận đọc/ghi/semantic compatibility** cho những phiên bản đang tồn tại.
- [ ] Đã kiểm tra **DDL lock/blocker, transaction age, constraint/index state** bằng nguồn phù hợp.
- [ ] Đã xác định **schema trên đúng DB/node/replica** thay vì chỉ nhìn primary.
- [ ] Đã phân biệt **lỗi không truy cập, ghi sai, dữ liệu mất và dữ liệu chậm**.
- [ ] Đã phân cấp severity theo **hậu quả**, không theo mã lỗi của migration tool.
- [ ] Đã xác định **writer/job/CDC còn gây hại** và cách khống chế trong đúng thẩm quyền.
- [ ] Đã giữ **audit, WAL/CDC, snapshot, backup, transaction IDs và timeline quyết định**.
- [ ] Đã đánh giá phương án **rollback app, down migration, roll-forward, compatibility shim** với dữ liệu thật.
- [ ] Không khẳng định rollback app sẽ tự đảo schema/dữ liệu.
- [ ] Không restore toàn DB hoặc chạy DML hàng loạt khi chưa bảo vệ ghi hợp lệ sau snapshot.
- [ ] Backfill/repair có **allowlist, idempotency, version guard, checkpoint và dry-run diff**.
- [ ] Đã kiểm tra **constraint/default/enum/type**, old writers và consumers ít hoạt động.
- [ ] Đã xác minh **CDC/replica, DLQ, schema registry, views, BI và đối tác** khi liên quan.
- [ ] Đã đo **transaction ACK nhưng client timeout**, kiểm tra mất/trùng nếu thao tác nhạy cảm.
- [ ] Có **IC, DBA/data owner, application owner, impact lead và communications owner** phù hợp.
- [ ] Truyền thông tách **đã xác nhận / có nguy cơ / chưa biết**, nêu hành động và mốc tiếp.
- [ ] Sau mitigation, đã kiểm chứng **user journey, compatibility, data correctness, durability, freshness và stability**.
- [ ] Việc còn lại có **owner, deadline, trigger tái escalation**, không đóng chỉ vì runner báo success.
- [ ] Đã ghi cải tiến từ postmortem không đổ lỗi và diễn tập thực tế.

**Ghi nhớ:** Khi migration gây incident, câu hỏi không phải đơn giản **“làm sao hoàn tác script?”** mà là **“những phiên bản nào đang đọc/ghi trên schema nào, dữ liệu nào đã đổi thật, điểm khôi phục nào bảo toàn ghi hợp lệ và ai có quyền quyết định?”**. Tách schema, dữ liệu và code; ngăn tác động tiếp diễn; dùng ma trận tương thích và bằng chứng transaction; chọn rollback hoặc roll-forward có kiểm soát; và chỉ tuyên bố khôi phục khi **người dùng dùng được dịch vụ với dữ liệu đúng và các consumer quan trọng đã được xác minh**.
