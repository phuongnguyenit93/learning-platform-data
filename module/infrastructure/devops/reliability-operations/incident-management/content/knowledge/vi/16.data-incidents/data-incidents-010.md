# Đối soát dữ liệu và xác nhận tính toàn vẹn sau khôi phục

Một database có thể khởi động thành công sau restore nhưng vẫn chưa sẵn sàng phục vụ: giao dịch đã ACK không có trong recovery point, dữ liệu giữa hai bảng không còn khớp, object storage thiếu file, event bị replay trùng, sequence lùi hoặc cache vẫn giữ trạng thái cũ. Các kiểm tra kỹ thuật như checksum, số dòng và trạng thái replication rất cần thiết, nhưng mỗi kiểm tra chỉ chứng minh một phần. Muốn tuyên bố dữ liệu đã phục hồi, đội cần xác định **nguồn chuẩn**, **điểm nhất quán**, **phạm vi đối soát**, **bất biến nghiệp vụ** và **mức độ bao phủ bằng chứng**.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung hướng dẫn đội ứng cứu phối hợp sau khôi phục: phân loại dữ liệu tốt/sai/thiếu/chưa rõ, đối chiếu các nguồn dữ liệu, phát hiện mất/trùng/lệch phiên bản, xác minh quan hệ và side effects, thiết kế repair/replay có kiểm soát, điều phối Incident Command, truyền thông, xác nhận recovery gates, viết postmortem không đổ lỗi và cải tiến diễn tập.

> **Nguyên tắc:** “Restore thành công” là một mốc hạ tầng; **“dữ liệu đúng, đủ và có thể tin cậy” là kết luận phải được chứng minh**. Một con số COUNT bằng nhau không chứng minh hai tập bản ghi giống nhau. Checksum giống nhau không chứng minh dữ liệu đúng nghiệp vụ nếu nguồn gốc đã sai. Lag bằng 0 không chứng minh không có event bị bỏ qua. Hãy đối soát nhiều lớp và ghi rõ phần nào đã xác minh, phần nào còn nghi ngờ.

Các dữ liệu, số lượng, mốc thời gian, SQL và trạng thái trong bài là ví dụ đào tạo. Không có lệnh repair/restore/replay nào được ủy quyền sẵn. Mọi sửa dữ liệu, ghi bù, merge nhánh, phát lại giao dịch hoặc thay đổi nguồn chuẩn cần chủ dữ liệu và approver theo policy, có dry-run, audit, điều kiện tiền kiểm và kế hoạch kiểm chứng sau thao tác.

## 1. Đối soát sau khôi phục trả lời những câu hỏi nào?

### 1.1. Sáu chiều cần chứng minh

| Chiều | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| **Completeness — đầy đủ** | Có đủ entity, giao dịch, event và file thuộc phạm vi không? | Key-set comparison, transaction IDs, manifest, event sequence |
| **Accuracy — chính xác** | Giá trị có đúng theo nguồn và quy tắc nghiệp vụ không? | Ledger, approved source, business invariants, version |
| **Consistency — nhất quán** | Các bảng, dịch vụ và bản sao có thỏa quan hệ/cùng trạng thái không? | FK, aggregate checks, cross-system reconciliation |
| **Durability — bền vững** | Các ghi đã được xác nhận có còn tồn tại sau recovery không? | Commit evidence, WAL/backup lineage, audit, transaction journal |
| **Uniqueness — không trùng** | Một ý định nghiệp vụ có bị ghi hoặc thực hiện nhiều lần không? | Idempotency key, event ID, unique business reference |
| **Freshness — đủ mới** | Dữ liệu đã đến đúng thời điểm/consumer theo hợp đồng chưa? | Source version, checkpoint, replay watermark, freshness SLO |

Không một truy vấn đơn lẻ nào chứng minh được cả sáu chiều. Cần xác định các chiều bắt buộc cho từng hành trình, ví dụ thanh toán cần uniqueness, accuracy, durability; báo cáo cần completeness, freshness và cutoff.

### 1.2. Restore và reconciliation là hai giai đoạn

```mermaid
flowchart TD
    A["Restore backup / PITR / rebuild"] --> B["Technical validation"]
    B --> C["Chốt source of truth và consistency point"]
    C --> D["Đối soát key sets, versions và digests"]
    D --> E["Đối soát business invariants và side effects"]
    E --> F["Phân loại mismatch, missing, duplicate, unknown"]
    F --> G["Repair/replay có phê duyệt"]
    G --> H["Re-run validation và kiểm tra phần không bị ảnh hưởng"]
    H --> I{"Recovery gates đạt?"}
    I -->|"Chưa"| F
    I -->|"Đạt"| J["Cutover / monitoring / handoff"]
```

Technical validation trả lời database có cấu trúc vận hành được không. Reconciliation trả lời dữ liệu có khớp những điều hệ thống và nghiệp vụ yêu cầu không. Hai giai đoạn có thể chạy song song một phần nhưng **không được bỏ qua cổng kiểm tra dữ liệu trước khi mở traffic nhạy cảm**.

## 2. Xác định source of truth trước khi so sánh

### 2.1. Không phải bản nào cũng là chuẩn

Nguồn chuẩn có thể là database giao dịch sau restore đã được xác minh; sổ cái append-only hoặc hệ thống ledger độc lập; event log/outbox đã được xác nhận tính đầy đủ; hệ thống đối tác có transaction reference; bản snapshot known-good tại consistency point; quy trình nghiệp vụ được business/data owner chấp thuận.

Replica, cache, search index, warehouse và báo cáo thường là **consumer/projection**; chúng có thể trễ, biến đổi, lọc hoặc tổng hợp dữ liệu. Không dùng chúng làm nguồn chuẩn nếu hợp đồng dữ liệu không quy định như vậy.

### 2.2. Ma trận nguồn chuẩn theo miền

| Miền dữ liệu | Nguồn có thể làm chuẩn | Nguồn phụ cần đối chiếu |
|---|---|---|
| **Thanh toán/số dư** | Ledger hoặc payment transaction record được phê duyệt | PSP/acquirer, bank statement, order DB, outbox |
| **Đơn hàng** | Order aggregate/transaction store theo lifecycle | Inventory, shipment, payment, customer notifications |
| **Tồn kho** | Inventory ledger/reservation event | Warehouse, shipment, order, physical count |
| **Tài liệu/tệp** | Object ID/version/hash trong storage contract | Metadata DB, upload audit, CDN/index |
| **Danh tính/quyền** | Identity/authorization source đã chỉ định | Cache, token, audit, downstream policy engine |
| **Phân tích/báo cáo** | Source transaction + cutoff/data contract | Warehouse, ETL, dashboard, materialized view |

Một nguồn có thể chuẩn cho một trường nhưng không chuẩn cho toàn entity. Ví dụ payment provider xác nhận capture, nhưng ledger nội bộ vẫn chuẩn cho cách ghi nhận kế toán. **Source of truth phải được định nghĩa theo trường và sự kiện nghiệp vụ**, không chỉ theo tên hệ thống.

### 2.3. Khi không có nguồn độc lập

Nếu chỉ còn một bản restore và không có ledger/event/backup khác, có thể xác minh tính nhất quán nội bộ, schema, constraints và các bất biến đã biết. Nhưng phải nói rõ **không thể chứng minh đầy đủ dữ liệu so với trạng thái trước incident** nếu thiếu chứng cứ độc lập. Đừng nâng mức tin cậy chỉ vì không tìm thấy mismatch.

## 3. Chọn consistency point để so sánh công bằng

### 3.1. Snapshot khác thời điểm tạo mismatch giả

Giả sử primary snapshot lúc 10:05 và replica snapshot lúc 10:00. Một order được commit 10:03 sẽ chỉ có ở primary. Kết quả “ONLY_ON_PRIMARY” không nhất thiết là mất dữ liệu trên replica; hai tập chưa được lấy tại cùng điểm nhất quán.

Trước khi so, ghi recovery point/time và transaction boundary; WAL/LSN/timeline hoặc log sequence; snapshot ID và consistency mode; event checkpoint/partition offsets; tenant/shard/partition scope; schema/data contract version; cutoff và timezone; writer đã freeze/quiesce/fence hay vẫn tiếp tục ghi.

### 3.2. Các loại consistency point

| Loại | Dùng khi | Hạn chế |
|---|---|---|
| **Transaction snapshot** | So bảng trong một DB dưới cùng snapshot semantics | Snapshot ở hai DB độc lập không tự đồng thời |
| **LSN/WAL position** | Physical replication/PITR có lineage tương thích | Timeline fork làm LSN đơn lẻ không đủ |
| **Transaction ID/commit marker** | Xác minh một tập giao dịch đã commit | Cần log/audit mapping và retention |
| **Event offset/watermark** | Stream/CDC theo partition | Offset mỗi partition khác nhau; event có thể bị skip/transform |
| **Business cutoff** | Báo cáo/sổ cái theo ngày/giờ chốt | Cần định nghĩa timezone, late-arriving events và correction |
| **Snapshot set/version** | Object store, search index hoặc nhiều volume | Cần chứng minh snapshot atomic/consistent giữa các thành phần |

### 3.3. Khi dữ liệu vẫn đang được ghi

Nếu không thể dừng toàn bộ write path, có thể dùng watermark/version fence hoặc snapshot consistent theo công cụ để chia dữ liệu thành: đã nằm trước recovery point; được commit sau recovery point nhưng đã được ghi nhận ở nguồn khác; đang in-flight hoặc trạng thái uncertain; phát sinh sau khi recovery target bắt đầu nhận traffic.

Không so hai bảng đang thay đổi tự do rồi gọi mọi khác biệt là corruption. Cần **cửa sổ đóng băng hoặc phương pháp chụp snapshot đã được kiểm chứng**.

## 4. Phân loại kết quả đối soát

### 4.1. Bảy loại kết quả

| Loại | Định nghĩa | Ví dụ |
|---|---|---|
| **MATCH** | Cùng key, version, giá trị chuẩn hóa và semantics | Order 101 cùng version và amount |
| **MISSING** | Entity kỳ vọng có nhưng vắng ở một phía tại cùng consistency point | Payment ledger entry có ở source nhưng thiếu ở restored DB |
| **EXTRA** | Entity có ở một phía nhưng không thuộc tập kỳ vọng | Projection có event đã bị hủy theo policy |
| **DUPLICATE** | Một business identity/event được ghi hoặc thực hiện nhiều lần ngoài contract | Payment capture trùng cùng idempotency intent |
| **VALUE MISMATCH** | Cùng entity nhưng giá trị khác | Amount, owner hoặc trạng thái không khớp |
| **VERSION/ORDER MISMATCH** | Phiên bản hoặc thứ tự event khác nhau | Consumer áp event cũ sau event mới |
| **UNKNOWN/NOT COMPARABLE** | Không đủ bằng chứng hoặc khác contract/point | Snapshot lệch thời gian, hash schema khác |

Không gộp UNKNOWN vào MATCH. Không xem EXTRA là có thể xóa ngay: bản ghi có thể được tạo hợp lệ sau recovery point và cần replay/merge.

### 4.2. Ma trận quyết định ban đầu

| Kết quả | Câu hỏi tiếp theo | Hành động an toàn ban đầu |
|---|---|---|
| MATCH | Có đủ coverage và invariants? | Ghi nhận phạm vi đã xác minh |
| MISSING | Có commit ACK? Có event/ledger độc lập? | Giữ evidence, xác định nguồn tái dựng |
| EXTRA | Có hợp lệ sau cutoff? Có side effect? | Không xóa tự động; phân loại transaction |
| DUPLICATE | Duplicate ở DB, event hay external side effect? | Ngăn phát sinh thêm, xác định canonical identity |
| VALUE MISMATCH | Quy tắc chuyển đổi/rounding/version nào áp dụng? | So field-level, không ghi đè toàn row |
| VERSION MISMATCH | Có replay out-of-order hoặc stale writer? | Kiểm tra sequence, timeline, idempotency |
| UNKNOWN | Thiếu nguồn, snapshot hay telemetry nào? | Giữ trạng thái unknown và gán owner thu thập |

### 4.3. Mức độ tin cậy và coverage

Mỗi kết luận nên có phạm vi đã so (tenant, bảng, partition, thời gian, số entity); nguồn dữ liệu và consistency point; phương pháp so (key, version, digest, aggregate, business invariant); số mismatch, số unknown và tỷ lệ bao phủ; nguồn log có bị sampling hoặc thiếu đoạn không; người xác minh và thời điểm; điều kiện khiến kết luận có thể thay đổi.

“Đã đối soát 100%” chỉ dùng khi mẫu số, phạm vi và coverage được định nghĩa. Không lấy 100% số bản ghi được scan ở một bảng làm 100% toàn hệ thống.

## 5. Đối soát theo nhiều lớp: từ key tới bất biến nghiệp vụ

### 5.1. Lớp 1 — Schema và data contract

Xác nhận hai phía cùng định nghĩa bảng/cột, kiểu và precision; null/default/enum semantics; timezone, đơn vị tiền, encoding; soft-delete/hard-delete và retention; tenant scope, partition/shard; mapping key và version; filter/transform của CDC; các trường được phép khác nhau theo thiết kế.

Nếu một bên lưu cents và bên kia lưu decimal units, hash raw bytes sẽ khác dù giá trị có thể tương đương; cần canonicalization đã được phê duyệt.

### 5.2. Lớp 2 — Key-set completeness

So tập khóa chính/business key để tìm có ở nguồn nhưng thiếu ở target; có ở target nhưng không có trong nguồn; duplicate key; null/invalid key; tenant/key mapping sai; entity orphan do thiếu parent.

COUNT tổng không đủ. Hai tập có thể cùng 1.000.000 row nhưng một bên thiếu 500 ID và thừa 500 ID khác.

### 5.3. Lớp 3 — Version và transaction ordering

So entity version hoặc optimistic-lock version; transaction/commit ID; event sequence và partition offset; update timestamp chỉ khi semantics/clock đáng tin; timeline/epoch của nhánh dữ liệu; idempotency key và deduplication record.

Không dùng timestamp làm thứ tự tuyệt đối khi clock skew hoặc timestamp có độ phân giải thấp. Version tăng đơn điệu chỉ có ý nghĩa trong phạm vi key/aggregate mà nó bảo vệ.

### 5.4. Lớp 4 — Giá trị và digest

So field-level hoặc digest trên dữ liệu đã chuẩn hóa. Quy tắc canonicalization phải xác định cột nào tham gia; thứ tự field; encoding/normalization; NULL và default; decimal scale/rounding; timezone/precision; JSON key order; soft-delete/version metadata; thuật toán hash và version của quy tắc.

Hash là công cụ phát hiện khác biệt, không phải bằng chứng tuyệt đối chống collision hoặc chứng minh dữ liệu gốc đúng.

### 5.5. Lớp 5 — Business invariants

Ví dụ: tổng debit/credit theo ledger phải cân bằng theo quy tắc kế toán; tổng payment capture trừ refund phải khớp trạng thái thanh toán; order đã shipped phải có shipment reference hợp lệ; reservation không vượt tồn kho khả dụng theo chính sách; một idempotency key không tạo nhiều payment capture; tenant A không có record tham chiếu owner của tenant B; metadata file phải tham chiếu object/version tồn tại; event sequence không vi phạm thứ tự nhân quả.

Bất biến phải được định nghĩa bởi **data/business owner**, không tự suy ra từ một query kỹ thuật.

## 6. Đối soát quan hệ giữa database và hệ thống phụ thuộc

### 6.1. Cross-system consistency map

```mermaid
flowchart LR
    O["Order DB"] --> P["Payment ledger/provider"]
    O --> I["Inventory / reservation"]
    O --> S["Shipment / fulfillment"]
    O --> E["Outbox / event stream"]
    E --> C["CDC / consumer"]
    C --> X["Search / analytics"]
    F["Object storage"] <--> M["File metadata DB"]
    ID["Identity / authorization"] --> O
```

Database restore có thể tạo ra một trạng thái đúng nội bộ nhưng sai so với hệ thống ngoài. Ví dụ payment provider đã capture nhưng DB restore quay về trước trạng thái capture; hoặc metadata DB còn row nhưng object đã bị xóa.

### 6.2. Các cặp đối soát quan trọng

| Cặp hệ thống | Khóa đối chiếu | Bất biến |
|---|---|---|
| Order ↔ Payment | order ID, payment intent, provider reference | Không có capture/refund trùng; trạng thái khớp |
| Order ↔ Inventory | order line, SKU, reservation ID | Reservation/shipment đúng với vòng đời order |
| DB metadata ↔ Object store | object ID, version, hash, size | Mọi metadata active trỏ tới object đúng |
| DB ↔ Outbox/CDC | transaction ID, event ID, sequence | Mỗi thay đổi cần phát có event tương ứng theo contract |
| Queue ↔ Consumer sink | partition/offset, event ID, entity version | Không bỏ qua, trùng hoặc áp sai thứ tự |
| Identity ↔ Cache/token | subject, policy version, revocation ID | Quyền đã thu hồi không tiếp tục được dùng |
| Ledger ↔ Bank/provider | transaction reference, settlement batch | Số tiền và trạng thái settlement khớp |

### 6.3. Eventual consistency cần cutoff và watermark

Một consumer chậm 2 phút không nhất thiết là dữ liệu sai. Cần biết freshness objective; watermark đã xử lý; partition nào còn backlog; event lỗi/DLQ và cách retry; consumer có filter hoặc transform không; snapshot của sink có cùng cutoff với source không.

Không gọi mismatch nếu consumer còn trong cửa sổ eventual consistency hợp lệ. Nhưng nếu event đã bị skip hoặc quá hạn freshness SLO, phải ghi rõ vi phạm.

## 7. PostgreSQL: truy vấn đọc để phát hiện mismatch

Các ví dụ dưới đây dùng SQL đọc trong môi trường đối soát được cấp quyền. Tên bảng/cột là giả định. Query có thể tốn tài nguyên trên bảng lớn; cần scope theo tenant/partition, index phù hợp, giới hạn và chạy trên snapshot/replica đã được phê duyệt. Không chạy truy vấn scan nặng trên production đang quá tải.

### 7.1. Tìm key có ở nguồn nhưng thiếu ở target

Giả sử hai tập snapshot đã được đưa vào môi trường đối soát cô lập và cùng consistency point:

```sql
SELECT s.entity_id
FROM source_snapshot AS s
LEFT JOIN restored_snapshot AS r
  ON r.entity_id = s.entity_id
WHERE r.entity_id IS NULL
ORDER BY s.entity_id
LIMIT 100;
```

Đây chỉ là danh sách mẫu. Cần xác nhận uniqueness/non-null của key, scope tenant, filter, snapshot time và tổng số mismatch. Nếu target có record mới hợp lệ sau snapshot thì so sánh này chưa đủ điều kiện kết luận thiếu.

### 7.2. Tìm key có ở target nhưng không có ở nguồn

```sql
SELECT r.entity_id
FROM restored_snapshot AS r
LEFT JOIN source_snapshot AS s
  ON s.entity_id = r.entity_id
WHERE s.entity_id IS NULL
ORDER BY r.entity_id
LIMIT 100;
```

EXTRA có thể là event hợp lệ phát sinh sau recovery point, dữ liệu được tạo ở nhánh mới hoặc bản ghi trùng. Không xóa tự động.

### 7.3. So version và digest

```sql
SELECT
    s.entity_id,
    s.entity_version AS source_version,
    r.entity_version AS restored_version,
    s.value_digest AS source_digest,
    r.value_digest AS restored_digest
FROM source_snapshot AS s
JOIN restored_snapshot AS r
  ON r.entity_id = s.entity_id
WHERE s.entity_version IS DISTINCT FROM r.entity_version
   OR s.value_digest IS DISTINCT FROM r.value_digest
ORDER BY s.entity_id
LIMIT 100;
```

Digest phải được tạo cùng thuật toán, version canonicalization và field scope. Nếu khác schema hoặc data contract, so digest raw có thể tạo false positive.

### 7.4. Kiểm tra duplicate theo business key

```sql
SELECT
    tenant_id,
    idempotency_key,
    COUNT(*) AS record_count
FROM payment_intents_snapshot
GROUP BY tenant_id, idempotency_key
HAVING COUNT(*) > 1
ORDER BY record_count DESC
LIMIT 100;
```

Một duplicate key có thể là lỗi, nhưng cũng cần hiểu semantics: có hệ thống lưu nhiều attempt cho cùng intent, trong khi chỉ được có một successful capture. Phải đối chiếu bảng ledger/provider và business contract.

### 7.5. Kiểm tra quan hệ orphan

```sql
SELECT
    child.order_id,
    COUNT(*) AS orphan_rows
FROM order_lines_snapshot AS child
LEFT JOIN orders_snapshot AS parent
  ON parent.order_id = child.order_id
WHERE parent.order_id IS NULL
GROUP BY child.order_id
ORDER BY orphan_rows DESC
LIMIT 100;
```

Query chỉ có ý nghĩa nếu cùng tenant/scope và cùng consistency point, và quan hệ thực sự yêu cầu parent tồn tại. Soft-delete, archival hoặc partition scope có thể làm kết quả cần diễn giải khác.

### 7.6. Tóm tắt count và aggregate như tín hiệu sàng lọc

```sql
SELECT
    tenant_id,
    COUNT(*) AS row_count,
    SUM(amount_minor_units) AS total_minor_units,
    MIN(created_at) AS earliest_created_at,
    MAX(created_at) AS latest_created_at
FROM orders_snapshot
GROUP BY tenant_id
ORDER BY tenant_id;
```

Aggregate giúp phát hiện bất thường nhanh, nhưng tổng giống nhau không chứng minh từng entity đúng. SUM có thể bỏ qua NULL; tiền cần đơn vị, currency, trạng thái và cutoff rõ ràng. Với bảng lớn, dùng partition/bucket và kế hoạch truy vấn được duyệt.

## 8. Thiết kế digest và kiểm tra theo bucket

### 8.1. Tại sao chia bucket?

Với hàng tỷ entity, so từng row hoặc xuất toàn bộ key có thể quá tốn kém và lộ dữ liệu. Chia theo tenant, partition, key range hoặc hash bucket giúp xác định vùng mismatch để điều tra sâu.

Một quy trình: chọn khóa phân vùng ổn định và cùng quy tắc hai phía; chốt consistency point và schema/data contract; tính row count, key range, version watermark và digest theo bucket; so bucket summary; mở rộng key-level comparison trong phạm vi nhỏ; so field-level và business invariant cho mismatch; lưu thuật toán, version, timestamp và coverage.

### 8.2. Digest phải có canonicalization

Ví dụ quy tắc digest cho một order có thể gồm tenant_id, order_id, entity_version, currency, amount_minor_units, order_status và deleted_at. Trước khi hash, chuẩn hóa thứ tự field, encoding UTF-8, NULL marker, decimal representation, timezone và JSON serialization. Không hash các trường volatile như last_seen_at nếu data contract cho phép khác nhau.

### 8.3. Collision và false positive

Hash ngắn, serialization không ổn định hoặc field scope sai có thể che mismatch hoặc tạo mismatch giả. Dùng thuật toán phù hợp, quản lý version canonicalization, và coi digest là **bằng chứng sàng lọc**. Với record trọng yếu, so field-level/ledger/invariant thay vì chỉ dựa vào hash.

## 9. Đối soát giao dịch đã ACK và trạng thái không chắc chắn

### 9.1. Bốn nhóm giao dịch

| Nhóm | Mô tả | Xử lý |
|---|---|---|
| **Confirmed committed** | Có bằng chứng commit/ledger/provider | Phải hiện diện hoặc có phương án phục hồi được duyệt |
| **Confirmed failed before commit** | Có bằng chứng request bị từ chối/rollback | Không replay như giao dịch thành công |
| **Uncertain** | Client timeout/reset, thiếu response hoặc audit không đầy đủ | Đối chiếu transaction/idempotency/provider trước retry |
| **Reconstructed** | Tái tạo từ event/ledger/đối tác | Kiểm tra thứ tự, idempotency và side effects |

Client timeout không chứng minh transaction thất bại. Server trả 500 sau commit cũng không chứng minh transaction rollback. Cần **transaction reference và source evidence**.

### 9.2. Idempotency và deduplication

Idempotency key cần gắn với một ý định nghiệp vụ ổn định; scope key theo tenant/client/operation như contract quy định; lưu trạng thái và kết quả xử lý đủ lâu qua cửa sổ retry; consumer phải xử lý event trùng theo semantics; không tái sử dụng key cho hai ý định khác nhau; kiểm tra side effect ở payment/provider trước khi replay.

Deduplication sai cũng có thể làm mất giao dịch hợp lệ nếu hai yêu cầu khác nhau dùng chung key. Chỉ merge theo key khi quy tắc business identity đã được định nghĩa.

### 9.3. Reconciliation của external side effects

Database không thể tự rollback payment capture, email, shipment, object upload, webhook hoặc quyền đã cấp. Với mỗi loại, xác định ID giao dịch ở hệ ngoài; đối chiếu trạng thái hiện tại và lịch sử; xác định action nào đã xảy ra, action nào pending; chọn replay, reversal, compensation hoặc no-op; xin phê duyệt từ owner nghiệp vụ; ghi audit và đối chiếu lại sau thao tác.

Không tạo một script “replay tất cả” cho mọi side effect.

## 10. Reconciliation sau restore khi có CDC, queue và replica

### 10.1. Consumer checkpoint không chứng minh completeness

Một queue có thể hết backlog nhưng một event đã bị skip hoặc dead-letter. Một checkpoint tiến qua event không có nghĩa sink apply thành công. Cần kiểm tra event ID/sequence và source transaction; partition offsets, consumer checkpoint; DLQ/retry logs và schema errors; sink apply result và entity version; ordering và duplicate; snapshot initial load và watermark; freshness SLO và user-facing read path.

### 10.2. So source, outbox và sink

Nếu outbox trong database và event broker được dùng để phát sự kiện, đối chiếu giao dịch DB nào cần event; outbox row có tồn tại và trạng thái publish; event ID có trong broker hoặc archive; consumer có apply thành công; sink có đúng entity version; retry có tạo duplicate side effect không.

Một sự kiện đã publish nhưng database restore về trước commit có thể gây tình huống sink có event mà source DB không có. Cần quyết định nguồn chuẩn và replay/compensation theo contract.

### 10.3. Replica và read model

Đối với physical replica, xác minh timeline/LSN và replay point trước khi so snapshot. Với logical replication, xác minh publication/filter/schema mapping. Với search/cache/warehouse, có thể cần rebuild projection từ source chuẩn sau khi giữ được version/cutoff. **Lag bằng 0 không thay thế key-set và invariant reconciliation**.

## 11. Chọn chiến lược repair: khôi phục đúng mà không phá phần lành

### 11.1. Bốn hướng xử lý

| Hướng | Khi phù hợp | Cổng an toàn |
|---|---|---|
| **No-op / monitor** | Khác biệt giải thích được theo eventual consistency/data contract | Có consistency point và owner xác nhận |
| **Replay/rebuild** | Có source event đầy đủ, thứ tự và idempotency | Dry-run, checkpoint, giới hạn batch, duplicate guard |
| **Selective repair** | Biết chính xác key/field sai và nguồn chuẩn | Allowlist, version precondition, audit, dry-run diff |
| **Restore lại** | Nguồn/target hiện tại không đáng tin hoặc corruption rộng | Recovery point mới, backup chain, RPO approval, isolation |

Không chọn repair theo số dòng mismatch đơn thuần. Một mismatch trong ledger có thể nghiêm trọng hơn hàng triệu row của một cache có thể rebuild.

### 11.2. Quy trình selective repair

1. Định nghĩa tập affected IDs, tenant, field và version.
2. Xác định authoritative value và evidence source.
3. Tạo allowlist bất biến có owner phê duyệt.
4. Kiểm tra precondition: row hiện tại vẫn là version đã phân loại, không có update mới.
5. Tạo dry-run diff: before/after, số dòng, side effects.
6. Thử trên recovery clone/staging có dữ liệu phù hợp.
7. Phê duyệt thực thi và giới hạn concurrency/batch.
8. Lưu audit, actor, timestamp, request/transaction ID.
9. Chạy lại key/version/invariant checks.
10. Kiểm tra phần không nằm trong allowlist không bị thay đổi.

Nếu precondition không còn đúng, **dừng và phân loại lại**, không ép update.

### 11.3. Vì sao không dùng UPDATE hàng loạt theo một điều kiện rộng?

Một điều kiện như status = 'PENDING' có thể bắt cả các giao dịch hợp lệ mới phát sinh sau recovery. Một bảng đang nhận ghi có thể thay đổi giữa lúc scan và repair. Cần version guard, transaction boundary, scope tenant và phương pháp concurrency được chủ dữ liệu duyệt.

### 11.4. Khi nào rebuild projection an toàn hơn sửa từng row?

Nếu source transaction/ledger đúng, search index hoặc materialized view có thể được rebuild từ source chuẩn với watermark rõ. Nhưng phải xét tải nguồn, event ordering, duplicate, side effects và thời gian stale. Rebuild projection **không được gửi lại thanh toán hoặc email** nếu consumer có side effect ngoài DB.

## 12. PostgreSQL: quan sát integrity và constraints

Các truy vấn ví dụ dưới đây chỉ đọc catalog hoặc dữ liệu trong môi trường được cấp quyền. Phiên bản, quyền và schema thực tế có thể khác. Query trên bảng lớn cần scope, index và tài nguyên phù hợp; không scan production quá tải.

### 12.1. Kiểm tra constraint validation state

```sql
SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    convalidated AS is_validated
FROM pg_constraint
WHERE conrelid = to_regclass(:qualified_table)
ORDER BY conname;
```

convalidated=false cần được DBA diễn giải theo loại constraint và cách thêm; không tự kết luận dữ liệu mới không được kiểm tra hoặc constraint không có tác dụng.

### 12.2. Kiểm tra index validity

```sql
SELECT
    indexrelid::regclass AS index_name,
    indisvalid AS is_valid,
    indisready AS is_ready
FROM pg_index
WHERE indrelid = to_regclass(:qualified_table)
ORDER BY index_name;
```

Index invalid có thể ảnh hưởng query plan và uniqueness enforcement theo trạng thái cụ thể. Không tự drop/rebuild khi chưa kiểm tra phụ thuộc và write impact.

### 12.3. Kiểm tra duplicate theo khóa

```sql
SELECT
    tenant_id,
    business_key,
    COUNT(*) AS duplicate_count
FROM recovery_snapshot
GROUP BY tenant_id, business_key
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC
LIMIT 100;
```

Truy vấn giả định business key phải unique theo data contract. Nếu bảng lưu lịch sử/version hoặc multiple attempts thì duplicate theo cột đó có thể hợp lệ.

### 12.4. Kiểm tra orphan theo quan hệ

```sql
SELECT
    c.parent_id,
    COUNT(*) AS orphan_count
FROM child_snapshot AS c
LEFT JOIN parent_snapshot AS p
  ON p.parent_id = c.parent_id
WHERE p.parent_id IS NULL
GROUP BY c.parent_id
ORDER BY orphan_count DESC
LIMIT 100;
```

Cần xét soft-delete, archival, partition scope và tenant key. Quan hệ đúng có thể cần join cả tenant_id, không chỉ ID đơn lẻ.

### 12.5. Đếm theo bucket có scope

```sql
SELECT
    tenant_id,
    date_trunc('day', created_at) AS day_bucket,
    COUNT(*) AS rows_in_bucket,
    SUM(amount_minor_units) AS amount_total
FROM recovery_snapshot
WHERE created_at >= :window_start
  AND created_at < :window_end
GROUP BY tenant_id, date_trunc('day', created_at)
ORDER BY tenant_id, day_bucket;
```

Đây là tín hiệu sàng lọc; currency, status, timezone và cutoff cần đưa vào contract. Không so tổng tiền của các currency khác nhau hoặc bỏ qua refund/cancelled state.

## 13. Xác định phạm vi và mức tin cậy sau reconciliation

### 13.1. Bản đồ coverage

Ghi theo chiều tenant/customer segment; database/schema/table/partition; khoảng thời gian và recovery point; loại transaction/event; replica/region/consumer; object/file/version; business invariant; nguồn evidence và độ mới telemetry.

Một báo cáo “đã scan 98%” cần nói rõ 98% của mẫu số nào và 2% chưa kiểm tra nằm ở đâu.

### 13.2. Confidence level

| Mức | Tiêu chí minh họa |
|---|---|
| **High** | Source of truth rõ, consistency point tương đương, key/version coverage đầy đủ, invariant độc lập đạt |
| **Medium** | Phạm vi chính đã so, nhưng còn consumer hoặc dữ liệu phụ chưa đủ chứng cứ |
| **Low** | Nguồn chuẩn chưa rõ, snapshot lệch, audit thiếu hoặc telemetry stale |
| **Unknown** | Không có cơ sở đủ tin cậy để kết luận |

Mức tin cậy áp dụng theo **phạm vi**, không nhất thiết toàn incident có một giá trị duy nhất. Có thể confidence high cho order DB nhưng low cho external payment settlement.

### 13.3. Không che unknown bằng tỷ lệ trung bình

Nếu 99,9% record khớp nhưng 0,1% còn lại là payment high-value, kết luận tổng thể không thể chỉ nói “99,9% OK”. Báo cáo cần phân tầng theo **mức trọng yếu và hậu quả**, ngoài số lượng.

## 14. Incident Command trong giai đoạn đối soát

### 14.1. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Severity, phạm vi, ưu tiên, nhịp cập nhật, quyết định chuyển recovery gates |
| **Recovery/DBA Lead** | Recovery point, backup lineage, database state, snapshot và technical validation |
| **Data Reconciliation Lead** | Source of truth, key/version/digest, mismatch classification, coverage |
| **Business/Data Owner** | Invariants, nguồn nghiệp vụ, conflict resolution và chấp thuận sửa |
| **Application/Integration Owner** | Idempotency, outbox/CDC, queue, cache, downstream side effects |
| **Security/Privacy Owner** | Tenant isolation, access, sensitive data, audit và disclosure |
| **Impact/Observability Lead** | SLI, sample coverage, telemetry freshness, user journey |
| **Communications/Scribe** | Decision log, known/unknown, stakeholder update và handoff |

Đội nhỏ có thể kiêm nhiệm, nhưng người đề xuất repair, người phê duyệt và người xác minh nên được truy vết riêng cho dữ liệu trọng yếu.

### 14.2. Quyết định trong bridge

IC cần biết phạm vi nào đã xác minh và phạm vi nào chưa; mismatch có phải expected lag hay data correctness issue; có giao dịch đã ACK, payment hoặc side effect không; repair/replay có làm thay đổi nguồn chuẩn hoặc phát sinh duplicate; ai phê duyệt và ai có quyền thực hiện; tiêu chí dừng, rollback repair và kiểm tra sau thao tác; thông điệp hiện tại và mốc cập nhật tiếp.

Không để các nhóm chạy nhiều script repair song song trên cùng dữ liệu mà không có một reconciliation owner.

## 15. Truyền thông khi chưa thể khẳng định dữ liệu đã đúng

### 15.1. Cách nói dựa trên bằng chứng

| Không nên nói | Nên nói |
|---|---|
| “Restore xong nên dữ liệu an toàn” | “Database đã restore; đối soát key/version và giao dịch đã ACK đang tiếp tục” |
| “COUNT hai bảng bằng nhau nên đủ” | “Số lượng khớp; đang kiểm tra tập key, giá trị và bất biến nghiệp vụ” |
| “Không còn lag nên CDC đúng” | “Checkpoint đạt watermark; đang kiểm tra event bị skip, duplicate và sink state” |
| “Không thấy mismatch nghĩa là không có lỗi” | “Trong phạm vi đã kiểm tra chưa thấy mismatch; phần chưa có coverage được liệt kê riêng” |
| “Đã repair 100%” | “Tập ID đã được phê duyệt và sửa đã qua kiểm tra; phạm vi còn lại đang được theo dõi” |
| “Payment provider khớp nên ledger đúng” | “Provider status đã đối chiếu; ledger và nghiệp vụ nội bộ đang được xác nhận theo contract” |

### 15.2. Mẫu cập nhật nội bộ

> **15:10 ICT — INC-DATA-RECON-EXAMPLE — Đang xác minh sau restore**
>
> **Đã xác nhận:** Recovery target đã qua technical validation. Snapshot source và target được chốt ở cùng consistency point tới 14:50 ICT. Key-set comparison của order trong các tenant ưu tiên đã hoàn tất.
>
> **Kết quả:** Có 12 order missing ở target, 3 entity version mismatch và 2 payment intent cần đối chiếu provider. Chưa có kết luận về toàn bộ dữ liệu ngoài phạm vi này.
>
> **Hành động:** Data owner xác minh nguồn chuẩn và allowlist repair; application owner kiểm tra retry/idempotency; integration owner đối chiếu outbox/consumer; IC giữ cổng mở rộng traffic.
>
> **Mức tin cậy:** Medium cho order set đã kiểm tra; Low cho settlement và object storage đang chờ bằng chứng.
>
> **Cập nhật tiếp:** Sau selective repair dry-run, business invariant validation và kiểm tra phần không nằm trong allowlist.

Thông báo khách hàng cần nêu rõ chức năng/dữ liệu nào còn đang xác minh, hướng dẫn đã được nghiệp vụ duyệt và thời điểm cập nhật tiếp. Không đưa dữ liệu cá nhân, transaction IDs hoặc mismatch details nhạy cảm ra kênh rộng.

## 16. Hồ sơ reconciliation và runbook

### 16.1. YAML incident record minh họa

Đây là mẫu học tập, không phải schema production:

```yaml
incident_id: INC-DATA-RECON-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: validating

recovery:
  source_of_truth: "Order transaction store"
  recovery_point: "14:50 ICT"
  consistency_point_verified: true
  backup_chain_verified: true
  restore_technical_validation: pass

scope:
  tenants_in_scope: "Tenant nhóm ưu tiên"
  tables_and_partitions: "Orders, order_lines, payments"
  time_window: "14:00-15:00 ICT"
  total_expected_entities: "Được định nghĩa theo snapshot manifest"
  compared_entities: "Đang đo"
  coverage: "Chưa kết luận toàn hệ thống"

reconciliation:
  method: key_set_version_digest_invariants
  canonicalization_version: "v2"
  missing_count: 12
  extra_count: unknown
  duplicate_count: unknown
  value_mismatch_count: 3
  unknown_count: "Đang phân loại"
  external_side_effects: under_review
  confidence_by_domain:
    orders: medium
    payments: low
    object_storage: unknown

repair:
  approved_allowlist_reference: pending
  dry_run_reference: pending
  version_precondition: required
  idempotency_verified: pending
  repair_authorized: false
  post_repair_validation: pending

response:
  incident_commander: ic-oncall
  recovery_lead: dba-oncall
  reconciliation_lead: data-oncall
  business_owner: orders-owner
  communications_owner: comms-oncall

recovery_gates:
  key_set_complete: pending
  business_invariants_pass: pending
  acknowledged_transactions_reconciled: pending
  cdc_and_downstream_pass: pending
  unaffected_scope_unchanged: pending
  user_journeys_pass: pending
```

Dùng unknown/pending khi thiếu bằng chứng, không thay bằng 0 hoặc false. Hồ sơ thật cần timestamp có timezone, evidence IDs, quyền truy cập, người phê duyệt và phạm vi chính xác.

### 16.2. Mã giả đối soát và repair gate

```text
scope = define_tenants_tables_partitions_and_time_window()
source = identify_authoritative_business_source()
point = establish_comparable_consistency_point(source, restored_target)

if not point.is_comparable:
    classify_results_as_not_comparable()
    collect_missing_snapshot_or_watermark_evidence()
else:
    compare_schema_contract_and_key_sets()
    compare_entity_versions_and_canonical_digests()
    validate_business_invariants_and_external_effects()
    classify_match_missing_extra_duplicate_mismatch_unknown()

if repair_is_needed:
    build_approved_allowlist()
    verify_version_preconditions_and_idempotency()
    run_dry_run_on_isolated_target()
    obtain_data_owner_and_required_approvals()
    execute_scoped_repair_with_audit()
    rerun_all_relevant_reconciliation_checks()

verify_unaffected_scope_and_downstream_consumers()
record_coverage_confidence_unknowns_and_residual_owners()
open_traffic_only_after_required_recovery_gates_pass()
```

Mã giả không chạy SQL/DML, không tự phê duyệt và không thay thế data repair runbook.

## 17. Cổng xác nhận tính toàn vẹn sau khôi phục

### 17.1. Recovery gates

| Cổng | Bằng chứng tối thiểu | Không đủ |
|---|---|---|
| **G1 — Source/point** | Source of truth, recovery point, snapshot consistency và scope rõ | Chỉ có một backup ID |
| **G2 — Completeness** | Key-set/transaction/event coverage và missing/extra đã phân loại | COUNT bằng nhau |
| **G3 — Accuracy** | Version, field/digest và canonicalization được kiểm tra | Hash không cùng quy tắc |
| **G4 — Business invariants** | Ledger, balance, order, inventory, tenant và relationship rules đạt | Database process healthy |
| **G5 — Uniqueness/ordering** | Duplicate, idempotency, sequence và event order được xác minh | Queue backlog bằng 0 |
| **G6 — Cross-system** | Payment, object, outbox/CDC, search/cache/partner được đối soát theo contract | Một DB duy nhất khớp |
| **G7 — Repair safety** | Allowlist, version guard, approval, audit, dry-run và post-check | Script chạy exit code 0 |
| **G8 — User outcome** | Hành trình đọc/ghi đúng, freshness và quyền truy cập phù hợp | API trả 200 |
| **G9 — Coverage/handoff** | Unknown/residual có owner, deadline, confidence và trigger | Phần chưa kiểm tra bị bỏ qua |

### 17.2. Hạ mức và đóng incident

- Giữ incident ở trạng thái điều tra/mitigation khi còn mismatch trọng yếu, uncertain commit hoặc source of truth chưa rõ.
- Có thể chuyển monitoring khi các hành trình ưu tiên đã đúng và phần tồn dư có owner, trigger tái escalation và chấp thuận theo policy.
- Chỉ tuyên bố resolved khi các recovery gates bắt buộc đạt hoặc residual risk được chấp thuận chính thức.
- Giữ peak severity và lịch sử tác động theo policy.
- Ghi rõ coverage và confidence theo miền, không chỉ một kết luận toàn cục.

### 17.3. Trigger tái escalation

Mismatch mới xuất hiện khi consumer bắt kịp; duplicate payment/order hoặc side effect; business invariant sai sau repair; CDC/DLQ phát hiện event bị skip; object metadata/hash không khớp; writer cũ hoặc nhánh dữ liệu khác vẫn phát sinh update; version precondition fail trong repair; telemetry hoặc snapshot không còn so sánh được; phát hiện dữ liệu ngoài phạm vi ban đầu.

## 18. Diễn tập và postmortem không đổ lỗi

### 18.1. Sáu bài tabletop

**Bài tập A — COUNT bằng nhau nhưng key-set khác.** Hai snapshot cùng 1 triệu dòng; một bên thiếu 100 ID và thừa 100 ID khác. Nhóm phải phát hiện bằng key-set comparison và báo cáo coverage.

**Bài tập B — Snapshot lệch thời điểm.** Primary snapshot mới hơn replica 5 phút trong khi writes tiếp tục. Nhóm xác định consistency point và phân loại kết quả not comparable thay vì corruption.

**Bài tập C — Restore DB đúng nhưng payment provider đã capture.** Nhóm đối chiếu intent/reference/ledger, xử lý uncertain commit và tránh capture trùng.

**Bài tập D — CDC checkpoint tiến nhưng sink thiếu event.** Nhóm kiểm tra DLQ, skip policy, event IDs và entity version; đề xuất replay idempotent.

**Bài tập E — Selective repair gặp cập nhật mới.** Allowlist được duyệt nhưng row version đã thay đổi sau dry-run. Nhóm phải dừng, không ghi đè và xin phân loại lại.

**Bài tập F — Digest mismatch do canonicalization.** Hai hệ thống khác JSON ordering/decimal/timezone. Nhóm chứng minh mismatch giả, chuẩn hóa contract và giữ evidence.

### 18.2. Câu hỏi postmortem

- Recovery point có được chọn trước thời điểm dữ liệu sai và có nguồn chuẩn rõ không?
- Có consistency point tương đương cho từng hệ thống/partition không?
- Vì sao chỉ COUNT/hash tổng được dùng thay key/version/invariant?
- Business invariants có owner và phiên bản contract không?
- Có coverage cho transaction ACK, event/DLQ, payment/object và tenant isolation?
- Digest/canonicalization có được version hóa và kiểm thử?
- Repair có allowlist, dry-run, version precondition, idempotency và audit?
- Có cơ chế phát hiện duplicate external side effects?
- Người dùng có bị thông báo “đã phục hồi” trước khi validation hoàn tất?
- Phần unknown/residual có owner, hạn và trigger tái escalation?
- Runbook có thể chạy trong môi trường cô lập với dữ liệu đại diện không?
- Công cụ reconciliation có bảo vệ PII và giới hạn tải production không?

Hành động cải tiến cần có **owner, deadline và tiêu chí nghiệm thu**: data contract registry, invariant catalog, reconciliation automation, event audit coverage, idempotency tests, backup/PITR drills, cross-system snapshots, repair tooling có dry-run/version guard, dashboard coverage/confidence và tabletop định kỳ. Tập trung sửa điều kiện hệ thống và quy trình, không quy lỗi cho cá nhân.

## 19. Checklist đối soát và xác nhận tính toàn vẹn

- [ ] Xác định **source of truth** theo từng miền/trường/sự kiện, không mặc định replica hoặc backup mới nhất.
- [ ] Chốt **recovery point, consistency point, snapshot, timeline/watermark và timezone**.
- [ ] Định nghĩa phạm vi **tenant, bảng, partition, thời gian, event và object**.
- [ ] Xác minh data contract: schema, units, NULL/default, timezone, delete và transforms.
- [ ] So **key sets** để tìm missing/extra/duplicate, không chỉ so COUNT.
- [ ] So **entity version, transaction ID, event sequence và idempotency key**.
- [ ] Dùng digest có **canonicalization/version/field scope** giống nhau.
- [ ] Kiểm tra business invariants, foreign relationships, ledger/balance và tenant isolation.
- [ ] Đối soát cross-system: payment, inventory, object store, outbox/CDC, queue, cache, search và partner.
- [ ] Phân biệt **MATCH, MISSING, EXTRA, DUPLICATE, VALUE MISMATCH, VERSION MISMATCH, UNKNOWN**.
- [ ] Ghi **coverage, confidence và telemetry freshness** theo miền.
- [ ] Không gọi unknown là match; không gọi phần chưa kiểm tra là verified good.
- [ ] Transaction đã ACK/uncertain được đối soát trước retry/replay.
- [ ] Repair có source chuẩn, allowlist, version precondition, dry-run, idempotency, approval và audit.
- [ ] Re-run validation sau repair và xác minh phần không nằm trong allowlist không đổi.
- [ ] CDC/replica đã kiểm tra DLQ, skipped events, ordering, sink apply và freshness SLO.
- [ ] External side effects có owner xử lý reversal/compensation/replay.
- [ ] Recovery gates có người xác nhận; user journey và correctness được kiểm tra end-to-end.
- [ ] Truyền thông nêu phạm vi đã xác minh và phần chưa biết, không khẳng định quá chứng cứ.
- [ ] Residual work có owner/hạn/trigger; postmortem và tabletop tạo hành động cải tiến.

**Ghi nhớ:** Đối soát sau khôi phục không phải là một phép đếm hoặc một checksum. Hãy chốt **nguồn chuẩn và điểm nhất quán**, so key/version/digest, kiểm tra bất biến nghiệp vụ và các hệ thống phụ thuộc, phân loại mọi mismatch cùng mức tin cậy, rồi repair có giới hạn và kiểm tra lại. Chỉ khi **dữ liệu đúng, đủ, không trùng ngoài contract và hành trình người dùng được xác minh**, đội mới có cơ sở tuyên bố tính toàn vẹn đã phục hồi.
