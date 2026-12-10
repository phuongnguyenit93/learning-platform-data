# Thiết kế luồng cách ly, sửa lỗi và xử lý lại

**Chương:** Thực hành tổng hợp  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt  
**Công nghệ lab:** PostgreSQL 14+ (SQL), Java 17+, mô hình xử lý sự kiện theo lô hoặc streaming.  
**Đối tượng:** Data engineer, backend engineer, data steward, domain owner và người vận hành data pipeline.

Một bản ghi sai không nên được **âm thầm loại bỏ**, nhưng cũng không nên đi thẳng vào báo cáo chỉ vì có thể parse thành JSON hoặc chèn được vào bảng. Nếu gặp event giao hàng có số lượng âm, dữ liệu nguồn không khớp với hệ quản lý kho, hoặc hai payload khác nhau cùng khai một source revision, hệ thống `DATA_QUALITY` cần **giữ bằng chứng**, cách ly tác động và giúp người chịu trách nhiệm sửa lỗi, sau đó xử lý lại **đúng một nghiệp vụ** mà không nhân bản giao hàng, ghi đè lịch sử hay làm mất các event đến muộn.

Bài thực hành tích hợp sáu chiều chất lượng dữ liệu — **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** — thành một luồng làm việc từ source manifest, data profiling, quy tắc SQL/Java đến quarantine, repair, replay, revalidation, publication và vận hành. Trọng tâm không chỉ là tạo bảng `dead_letter`: người học phải chứng minh đầu vào **không mất**, quyết định cách ly **có căn cứ**, bản sửa **đúng thẩm quyền**, và lần chạy lại **không tạo tác động nghiệp vụ trùng**.

Mọi dữ liệu, tên, ngày, định danh, số liệu và đường dẫn logic bên dưới đều **giả lập** phục vụ học tập. Các SQL mẫu là PostgreSQL-specific; Java dùng Java 17+. Không áp dụng các câu lệnh repair/publish lên dữ liệu thật khi chưa có quyền và kế hoạch rollback. Những đoạn code ghi chú là *fragment* cần các thành phần orchestration phù hợp, không có tuyên bố đã chạy production integration tests.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **technical DLQ**, **business quarantine**, **pending reference**, **source-gap incident**, **execution CHECK_ERROR** và **accepted dataset**.
2. Xác định bốn lớp identity khác nhau: physical receipt, business event, source revision và side-effect operation.
3. Thiết kế hồ sơ cách ly có đủ raw evidence, fingerprint, rule/policy version, snapshot, detection time, owner, security controls và audit.
4. Giải thích khi nào `FAIL` đã được chứng minh, khi nào `UNKNOWN` do thiếu nguồn/reference/checker, và khi nào cần `HOLD`/`BLOCK`.
5. Dựng fixture SQL có **số distinct observed bằng expected nhưng tập key khác nhau**, nhận ra lỗi mà `COUNT(*)` không phát hiện.
6. Viết SQL tìm event thiếu/thừa, NULL required field, giá trị vô lý, sai reference, conflict cùng revision và event đến muộn.
7. Thiết kế rule router theo **mức độ, độ tin cậy chứng cứ và tính hoàn chỉnh của reference**, không chọn ngẫu nhiên bản ghi cuối.
8. Cài mô hình trạng thái quarantine với những chuyển trạng thái có preconditions, ownership và version/fencing.
9. Tách correction bản ghi đơn lẻ, correction nguồn, replay của input snapshot và recompute downstream data product.
10. Sử dụng Java 17+ cho typed rules, deterministic case identity, safe validation, nullable values và idempotent dispatch.
11. Lựa chọn giao thức đảm bảo an toàn giữa ingest, quarantine ledger, outbox, Kafka offsets, check results và target publication.
12. Phân tích crash/retry/race conditions, tránh mất finding hoặc double-effect sau restart.
13. Thiết lập acceptance criteria cho **release**: đủ expected keys, rule execution coverage, no critical finding, source/reference snapshots khớp.
14. Giữ kết quả **historical on-time FAIL** kể cả khi correction/replay làm current data đúng.
15. Đo quarantine volume, dwell time, recovery correctness, replay error rate và sự tiến bộ nguồn mà không làm sai mẫu số.
16. Thực hiện 60 ca kiểm thử biên, bài tập có lời giải và mini-project end-to-end.

## 1. Kết quả cuối của bài thực hành

### 1.1. Sản phẩm cần thiết kế

Xây một `Shipment Quality Control` cho những sự kiện giao hàng thuộc source `FULFILLMENT`. Mỗi logical shipment có thể xuất hiện nhiều lần do retry; source có thể phát revision tăng dần khi sửa. Hệ thống phục vụ báo cáo giao hàng chỉ được công bố tập **current, verified, usable shipments** theo contract đã phê duyệt.

~~~mermaid
flowchart TD
    S[Authoritative producer + source manifest] --> I[Durable intake: raw receipt + snapshot]
    I --> P[Profiling, identity, revision and rule checks]
    P --> V{Kết quả kiểm chứng?}
    V -->|Đủ chứng cứ + PASS| A[Candidate accepted, chưa publish]
    V -->|Đã xác nhận vi phạm| Q[Business quarantine case + evidence]
    V -->|Reference/source chưa final| H[Pending/HOLD + dependency]
    V -->|Checker/transport hỏng| E[CHECK_ERROR + retry execution]
    S --> X[Expected source IDs/manifest finality]
    X --> G[Expected-vs-observed keyset reconciliation]
    G --> Q
    Q --> R[Review + approved source correction]
    H --> R
    R --> O[Durable correction/replay request + outbox]
    O --> F[Idempotent replay on pinned versions]
    F --> P
    A --> Z{Mandatory checks and full keyset ready?}
    Z -->|Có| U[Publish versioned usable snapshot]
    Z -->|Không| H
    U --> M[Monitoring + historical SLA/audit]
    M --> S
~~~

Luồng này có hai loại vòng lặp: **sửa dữ liệu/sự kiện đã hỏng** và **sửa quy tắc/producer để ngăn tái diễn**. Chỉ replay cùng raw payload lỗi nhiều lần mà không sửa nguyên nhân sẽ gây retry storm; chỉ sửa code producer mà không tái kiểm dữ liệu lịch sử sẽ giữ báo cáo cũ sai.

### 1.2. Định nghĩa “hoàn thành”

Một incident/quarantine case không được coi là resolved chỉ vì đã:

- Gửi message sang DLQ.
- Đặt cờ `reprocessed=true`.
- Chạy một câu `UPDATE` trên bảng báo cáo.
- Chuyển Kafka offset sang sau event lỗi.
- Nhận HTTP 200 khi gọi replay.
- Có 0 errors trong các rule **đã chạy**, trong khi một số mandatory rule chưa chạy.

Điều kiện tối thiểu: evidence đủ, source/action được phê duyệt, correction có revision đúng, replay idempotent và có audit, các nguồn bắt buộc đã final, exact expected keyset được đối soát, all mandatory checks đầy đủ, critical failures được xử lý theo risk policy, consumer nhìn thấy đúng **phiên bản kết quả** và original deadline được giữ.

## 2. Những khái niệm thường bị đánh đồng

| Thành phần | Khi nào dùng | Điều nó **không** tự chứng minh |
| --- | --- | --- |
| **Technical DLQ** | Deserialize fail, broker unavailable, schema incompatibility khiến không parse/route được. | Event sai nghiệp vụ hoặc cần loại khỏi expected business population. |
| **Business quarantine** | Đã có evidence về rule FAIL/conflict theo policy, không cho event tác động downstream. | Source đã được sửa; case có thể tồn tại nhiều ngày. |
| **Pending/HOLD** | Source manifest, reference dimension, late parent, owner decision chưa đủ chứng cứ. | Event definitely invalid; `UNKNOWN` ≠ `FAIL`. |
| **CHECK_ERROR** | SQL timeout, crash, mất quyền, reference service outage khi checker chạy. | Có 0 business violations; execution error cần retry/incident. |
| **Expected missing event** | Authoritative expected key đã final nhưng raw không có receipt. | Có raw payload để đưa vào DLQ; cần gap case/reconciliation. |
| **Correction** | Thay giá trị theo thẩm quyền nguồn, bảo toàn revision/audit. | Tự động đạt chất lượng ở mọi reference/snapshot mới. |
| **Replay** | Xử lý lại một sự kiện/correction theo idempotent operation. | “Exactly once” external side effect hoặc snapshot cũ được phục hồi. |
| **Revalidation** | Chạy lại mandatory rules trên candidate + required references/expected keys. | Đã publish; release gate là bước khác. |
| **Publication** | Trỏ consumer sang verified immutable output version. | Historical SLA tự đổi thành PASS. |

### 2.1. Bốn grain bắt buộc phân biệt

~~~text
physical receipt =
  tenant + source + topic/partition/offset/epoch
  or durable database intake receipt_id

logical business identity =
  tenant + source + business_date + shipment_id

source revision identity =
  logical business identity + source_revision

external side-effect identity =
  domain operation ID + effect type + authorized version
~~~

Cùng một logical shipment có hai receipts cùng revision/fingerprint → có thể là retry hợp lệ. Cùng shipment/revision nhưng **hai fingerprint khác nhau** → conflict cần owner xác minh. Hai revisions hợp lệ cho cùng shipment → lịch sử correction, không phải hai shipment. Ngược lại, hai lần trừ tồn kho thật phải đối soát ở **side-effect ledger**, không thể kết luận từ raw record count.

### 2.2. Phân biệt nguyên nhân với phát hiện

Một sự kiện có `quantity=-2` là confirmed rule violation nếu contract yêu cầu giao hàng có quantity dương. Nhưng nguồn gốc có thể do UI nhập âm, producer mapping đổi dấu, lỗi dữ liệu của warehouse, hoặc transformation làm đảo dấu. **Quarantine decision** là bảo vệ output; **RCA** tìm boundary đầu tiên phát sinh sai; **source corrective action** sửa boundary được chứng minh. Không gán owner chịu lỗi chỉ từ nơi quan sát event.

### 2.3. Định nghĩa luật nghiệp vụ của lab

Trên mỗi `(tenant,source,business_date,shipment_id)`:

- `status='DELIVERED'` yêu cầu `delivered_qty` **không NULL và lớn hơn 0**.
- `source_revision` là integer dương, revision lớn hơn chỉ là correction hợp lệ theo source contract và phải giữ revision history.
- Mỗi `(logical identity,source_revision)` chỉ được có **một canonical fingerprint**; exact retries cùng fingerprint có thể collapse khi tạo current view.
- Số lượng giao hàng phải khớp **Warehouse Management System (WMS) authoritative snapshot**, theo cùng shipment/unit/cutoff.
- `warehouse_id` phải đối chiếu với reference snapshot có trạng thái final, và temporal matching; reference chưa final → `PENDING_REFERENCE`.
- Source manifest là **nguồn expected-keyset độc lập**. Một shipment không tồn tại ở raw vẫn là missing nếu source manifest đã final.
- Deadline dữ liệu của business date `2026-12-08` là `2026-12-09 08:00:00+07`. Late delivery làm historical timeliness FAIL, dù correction về sau hợp lệ.
- Quarantine rule critical không cho vào accepted candidate; PENDING không được nâng thành PASS nhờ retry hoặc elapsed timeout.

Trong production cần contract về units/currency, allowed delivery state transitions, source revisions, warehouse SCD effective time, owner của WMS truth và retention, không suy từ cột tên giống nhau.

## 3. Bộ dữ liệu giả lập: cùng số lượng nhưng sai tập khóa

### 3.1. Golden case có chủ đích đánh lừa COUNT

Source `FULFILLMENT` có manifest final của tenant A: **8 shipment IDs cần có**, từ `S101` đến `S108`. Ingestion có **11 physical receipts** nhưng chỉ có **8 observed distinct shipment IDs**: `S101...S107` và `S109`. Vì vậy `observed_count=expected_count=8` trong khi **S108 thiếu và S109 thừa**. Đây là lý do không dùng count equality làm bằng chứng completeness.

| Shipment | Physical receipt IDs | Revision(s) | Quantity | Vấn đề |
| --- | --- | --- | --- | --- |
| **S101** | 1, 2 | r1, r1 | 1, 1 | Exact retry với fingerprint giống nhau. |
| **S102** | 3 | r1 | SQL NULL | DELIVERED required quantity missing. |
| **S103** | 4 | r1 | −2 | Invalid positive quantity rule. |
| **S104** | 5 | r1 | 5 | WMS authoritative quantity4 → accuracy mismatch. |
| **S105** | 6, 7 | r1, r1 | 4, 5 | Same-revision conflicting fingerprints. |
| **S106** | 8, 9 | r1, r2 | 2, 3 | Legitimate correction candidate; current r2. |
| **S107** | 10 | r1 | 3 | Late by 2h and warehouse reference pending. |
| **S108** | không có | — | expected2 | Missing expected source ID; không có raw receipt để đưa vào DLQ. |
| **S109** | 11 | r1 | 1 | Unexpected extra source ID, phải xác định nguyên nhân routing. |

**Quy tắc xử lý ban đầu:** S102/S103/S104/S105/S109 có confirmed reasons để cách ly; S107 `HOLD` vì warehouse reference chưa final và có confirmed timeliness failure; S108 là `MISSING_EXPECTED` incident; S101 và S106 là hai current accepted **candidates** sau khi kiểm điều kiện. Các trạng thái này là ví dụ policy của lab, không phải quyết định vĩnh viễn cho mọi hệ thống.

### 3.2. PostgreSQL: lưu raw receipts bất biến

~~~sql
-- PostgreSQL 14+; chạy tuần tự trong MỘT session lab.
-- TEMP tables chỉ tồn tại trong session tạo ra chúng.
CREATE TEMP TABLE dq_shipment_receipt (
  receipt_id BIGINT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT,
  source_revision INT,
  payload_fingerprint TEXT,
  status TEXT,
  delivered_qty BIGINT,
  unit TEXT,
  warehouse_id TEXT,
  event_at TIMESTAMPTZ,
  ingested_at TIMESTAMPTZ
);

INSERT INTO dq_shipment_receipt VALUES
 (1,'A','FULFILLMENT',DATE '2026-12-08',
  'S101',1,'fp101','DELIVERED',1,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:00+07',
  TIMESTAMPTZ '2026-12-08 09:01+07'),
 (2,'A','FULFILLMENT',DATE '2026-12-08',
  'S101',1,'fp101','DELIVERED',1,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:00+07',
  TIMESTAMPTZ '2026-12-08 09:02+07'),
 (3,'A','FULFILLMENT',DATE '2026-12-08',
  'S102',1,'fp102','DELIVERED',NULL,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:10+07',
  TIMESTAMPTZ '2026-12-08 09:11+07'),
 (4,'A','FULFILLMENT',DATE '2026-12-08',
  'S103',1,'fp103','DELIVERED',-2,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:20+07',
  TIMESTAMPTZ '2026-12-08 09:21+07'),
 (5,'A','FULFILLMENT',DATE '2026-12-08',
  'S104',1,'fp104','DELIVERED',5,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:30+07',
  TIMESTAMPTZ '2026-12-08 09:31+07'),
 (6,'A','FULFILLMENT',DATE '2026-12-08',
  'S105',1,'fp105a','DELIVERED',4,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:40+07',
  TIMESTAMPTZ '2026-12-08 09:41+07'),
 (7,'A','FULFILLMENT',DATE '2026-12-08',
  'S105',1,'fp105b','DELIVERED',5,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:40+07',
  TIMESTAMPTZ '2026-12-08 09:42+07'),
 (8,'A','FULFILLMENT',DATE '2026-12-08',
  'S106',1,'fp106r1','DELIVERED',2,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:50+07',
  TIMESTAMPTZ '2026-12-08 09:51+07'),
 (9,'A','FULFILLMENT',DATE '2026-12-08',
  'S106',2,'fp106r2','DELIVERED',3,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:50+07',
  TIMESTAMPTZ '2026-12-08 10:30+07'),
 (10,'A','FULFILLMENT',DATE '2026-12-08',
  'S107',1,'fp107','DELIVERED',3,'PCS','W-C',
  TIMESTAMPTZ '2026-12-08 06:00+07',
  TIMESTAMPTZ '2026-12-09 10:00+07'),
 (11,'A','FULFILLMENT',DATE '2026-12-08',
  'S109',1,'fp109','DELIVERED',1,'PCS','W-X',
  TIMESTAMPTZ '2026-12-08 11:00+07',
  TIMESTAMPTZ '2026-12-08 11:01+07');
~~~

Để giữ khả năng điều tra, raw receipt không có `UNIQUE(shipment_id)` và không bị xóa sau quarantine. `payload_fingerprint` là **nhãn synthetic**, không phải chữ ký/hash bảo mật thực tế. Production cần canonical payload bytes, hashing/possibly HMAC theo classification, schema/revision version, key rotation và collision policy. Raw payload có thể chứa PII: lưu ở kho mã hóa với access logging, không dump vào finding hoặc dashboard.

### 3.3. Expected scope độc lập với raw

~~~sql
CREATE TEMP TABLE dq_required_scope (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_required_scope VALUES
 ('A','FULFILLMENT',DATE '2026-12-08',TRUE),
 ('B','FULFILLMENT',DATE '2026-12-08',TRUE),
 ('C','FULFILLMENT',DATE '2026-12-08',TRUE);

CREATE TEMP TABLE dq_source_manifest (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  source_snapshot_id TEXT,
  manifest_state TEXT NOT NULL,
  expected_distinct_ids BIGINT,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_source_manifest VALUES
 ('A','FULFILLMENT',DATE '2026-12-08',
  'SRC-S1','COMPLETE',8),
 ('B','FULFILLMENT',DATE '2026-12-08',
  NULL,'PENDING',NULL);

CREATE TEMP TABLE dq_expected_shipment (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  source_snapshot_id TEXT NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    source_snapshot_id,shipment_id
  )
);

INSERT INTO dq_expected_shipment
SELECT 'A','FULFILLMENT',DATE '2026-12-08',
       'S' || n::TEXT,'SRC-S1'
FROM generate_series(101,108) AS n;
~~~

Tenant B là required source nhưng manifest `PENDING`; tenant C required nhưng **không có manifest**. Nếu quay quanh `FROM dq_shipment_receipt`, cả B/C biến mất. Nếu manifest authoritative xác nhận `COMPLETE expected0` thì observed0 có thể hợp lệ, nhưng `0/0` không có tỷ lệ phần trăm tự nhiên: nên biểu diễn `N/A` và giữ chứng cứ source finality.

### 3.4. Tham chiếu WMS và warehouse parent

~~~sql
CREATE TEMP TABLE dq_wms_truth (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  wms_qty BIGINT NOT NULL,
  unit TEXT NOT NULL,
  ref_snapshot_id TEXT NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    shipment_id,ref_snapshot_id
  )
);

INSERT INTO dq_wms_truth VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','S101',1,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S102',2,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S103',2,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S104',4,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S105',4,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S106',3,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S107',3,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S108',2,'PCS','WMS-R1');

CREATE TEMP TABLE dq_warehouse_reference (
  tenant_id TEXT NOT NULL,
  warehouse_id TEXT NOT NULL,
  reference_snapshot_id TEXT NOT NULL,
  reference_state TEXT NOT NULL,
  valid_from DATE,
  valid_to DATE,
  PRIMARY KEY(tenant_id,warehouse_id,reference_snapshot_id)
);

INSERT INTO dq_warehouse_reference VALUES
 ('A','W-A','WH-R1','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-B','WH-R1','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-C','WH-R1','PENDING',NULL,NULL);
~~~

WMS quantities ở `WMS-R1` được **giả định authoritative và complete** cho expected shipments A trong fixture. Warehouse `W-C` ở reference `WH-R1` vẫn `PENDING`, nên không thể kết luận S107 có valid parent hoặc confirmed orphan. `W-X` của S109 không có reference row, nhưng S109 vốn đã **unexpected source key**. Không bỏ qua một lỗi chỉ vì có lỗi khác; ghi nhiều findings trên cùng shipment rồi chọn overall disposition có precedence.

### 3.5. Golden đếm sơ bộ

~~~sql
SELECT COUNT(*) AS physical_receipts,
       COUNT(DISTINCT shipment_id) AS observed_distinct_ids,
       COUNT(DISTINCT (shipment_id,source_revision))
           AS observed_distinct_revisions,
       COUNT(*) FILTER (
         WHERE shipment_id IS NULL
       ) AS null_business_id_receipts
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08';
~~~

Kỳ vọng:

~~~text
physical_receipts          = 11
observed_distinct_ids      = 8
observed_distinct_revisions= 9
null_business_id_receipts  = 0
manifest expected IDs      = 8
missing expected ID        = S108
unexpected extra ID        = S109
~~~

`COUNT(DISTINCT (shipment_id,source_revision))` là cú pháp PostgreSQL row expression; không giả sẽ tương thích mọi dialect. `COUNT DISTINCT` bỏ/biến đổi semantics với NULL theo kiểu dữ liệu/cấu trúc; cần rule riêng cho `shipment_id IS NULL` và `source_revision IS NULL`. Trong fixture các ID/revision hiện diện đều non-NULL.

**Bẫy trung tâm:** `8 observed = 8 expected` là **COUNT_MATCH_ONLY**, tuyệt đối chưa là PASS. Hai bộ ID khác nhau dù số lượng bằng nhau; sự khác nhau phải được tìm bằng exact set comparisons.

## 4. Data profiling và exact source reconciliation

### 4.1. Phép đối soát hai chiều

~~~sql
WITH expected_ids AS (
  SELECT tenant_id,source_system,business_date,shipment_id
  FROM dq_expected_shipment
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND source_snapshot_id='SRC-S1'
),
observed_ids AS (
  SELECT DISTINCT tenant_id,source_system,business_date,shipment_id
  FROM dq_shipment_receipt
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND shipment_id IS NOT NULL
),
missing_ids AS (
  SELECT * FROM expected_ids EXCEPT SELECT * FROM observed_ids
),
extra_ids AS (
  SELECT * FROM observed_ids EXCEPT SELECT * FROM expected_ids
)
SELECT 'MISSING_EXPECTED' AS finding,shipment_id FROM missing_ids
UNION ALL
SELECT 'EXTRA_OBSERVED',shipment_id FROM extra_ids
ORDER BY finding,shipment_id;
~~~

Kỳ vọng chính xác **hai dòng**: `MISSING_EXPECTED S108` và `EXTRA_OBSERVED S109`. Source A `SRC-S1 COMPLETE` làm kết luận raw membership có căn cứ. Nếu expected snapshot chưa final, missing finding là `PENDING_SOURCE_FINALITY` thay vì source defect confirmed; đừng dựa vào bảng expected vừa tổng hợp từ chính raw đang kiểm để “chứng minh” completeness.

### 4.2. Bắt buộc thấy cả source hoàn toàn im lặng

~~~sql
WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(*) AS physical_receipts,
         COUNT(DISTINCT shipment_id) AS observed_ids
  FROM dq_shipment_receipt
  GROUP BY tenant_id,source_system,business_date
)
SELECT req.tenant_id,req.business_date,
       man.manifest_state,man.source_snapshot_id,
       man.expected_distinct_ids,
       COALESCE(obs.physical_receipts,0) AS physical_receipts,
       COALESCE(obs.observed_ids,0) AS observed_ids,
       CASE
         WHEN man.tenant_id IS NULL THEN 'MISSING_MANIFEST'
         WHEN man.manifest_state <> 'COMPLETE'
           THEN 'PENDING_SOURCE_FINALITY'
         WHEN man.expected_distinct_ids IS NULL
           THEN 'UNKNOWN_EXPECTED_COUNT'
         WHEN COALESCE(obs.observed_ids,0)
              = man.expected_distinct_ids
           THEN 'COUNT_MATCH_MUST_CHECK_KEYSET'
         ELSE 'COUNT_MISMATCH'
       END AS stage
FROM dq_required_scope AS req
LEFT JOIN dq_source_manifest AS man
  ON man.tenant_id=req.tenant_id
 AND man.source_system=req.source_system
 AND man.business_date=req.business_date
LEFT JOIN observed AS obs
  ON obs.tenant_id=req.tenant_id
 AND obs.source_system=req.source_system
 AND obs.business_date=req.business_date
WHERE req.required
ORDER BY req.tenant_id;
~~~

Kỳ vọng A `COUNT_MATCH_MUST_CHECK_KEYSET` (nhưng thực tế mismatch), B `PENDING_SOURCE_FINALITY` và C `MISSING_MANIFEST`. A không thể PASS chỉ dựa count match. B/C không thể PASS vì observed0: mỗi required source scope phải xuất hiện trong evaluation plan **kể cả không có hàng raw**.

### 4.3. Phát hiện exact retries, conflicts và corrections

~~~sql
SELECT shipment_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_payloads,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS null_fingerprint_receipts
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
GROUP BY shipment_id,source_revision
ORDER BY shipment_id,source_revision;
~~~

Đọc theo grain `(shipment_id,source_revision)`:

| Nhóm | Receipts | Distinct fingerprints | Kết luận |
| --- | ---: | ---: | --- |
| S101/r1 | 2 | 1 | Exact retry candidate. |
| S105/r1 | 2 | 2 | Source revision conflict. |
| S106/r1 | 1 | 1 | Phiên bản trước. |
| S106/r2 | 1 | 1 | Correction candidate, cần source revision contract. |
| Các nhóm khác | 1 mỗi nhóm | 1 | Chưa có conflict ở grain này. |

Nếu `payload_fingerprint IS NULL`, không kết luận exact retries từ `COUNT(DISTINCT)` vì SQL không tính NULL như fingerprint hợp lệ. Cùng fingerprint về mặt hash cũng cần canonicalization/version và collision control; demo label không đủ cryptographic integrity.

### 4.4. Dựng current candidates sau khi tách conflict

~~~sql
WITH per_revision AS (
  SELECT tenant_id,source_system,business_date,
         shipment_id,source_revision,
         COUNT(DISTINCT payload_fingerprint)
           AS fingerprint_count,
         COUNT(*) FILTER (
           WHERE payload_fingerprint IS NULL
         ) AS missing_fingerprints
  FROM dq_shipment_receipt
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
  GROUP BY tenant_id,source_system,business_date,
           shipment_id,source_revision
),
bad_shipment AS (
  SELECT DISTINCT tenant_id,source_system,business_date,shipment_id
  FROM per_revision
  WHERE shipment_id IS NULL
     OR source_revision IS NULL
     OR fingerprint_count <> 1
     OR missing_fingerprints > 0
),
nonconflicted AS (
  SELECT r.*
  FROM dq_shipment_receipt AS r
  WHERE r.tenant_id='A'
    AND r.source_system='FULFILLMENT'
    AND r.business_date=DATE '2026-12-08'
    AND r.shipment_id IS NOT NULL
    AND r.source_revision IS NOT NULL
    AND NOT EXISTS (
      SELECT 1 FROM bad_shipment AS b
      WHERE b.tenant_id=r.tenant_id
        AND b.source_system=r.source_system
        AND b.business_date=r.business_date
        AND b.shipment_id=r.shipment_id
    )
)
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,shipment_id
)
  shipment_id,source_revision,receipt_id,
  status,delivered_qty,unit,warehouse_id,
  event_at,ingested_at
FROM nonconflicted
ORDER BY tenant_id,source_system,business_date,shipment_id,
         source_revision DESC,receipt_id DESC;
~~~

Kết quả **7 current nonconflicted raw candidates**: S101, S102, S103, S104, S106, S107 và S109. Chúng chưa đạt quality gate: S102 NULL, S103 negative, S104 accuracy mismatch, S107 reference pending/late, S109 unexpected. `DISTINCT ON` là PostgreSQL-specific; chọn revision cao nhất **chỉ** khi source contract cho phép, không đơn thuần do bản ghi đến cuối. S105 vẫn có expected key nhưng đang quarantine, không bị xóa khỏi reconciliation.

### 4.5. Mẫu số theo đúng business grain

~~~text
physical input receipts                    = 11
observed distinct raw shipment IDs         =  8
expected distinct shipment IDs             =  8
exact source keyset equality               = FALSE
distinct current nonconflicted candidates  =  7
current candidates also in expected set    =  6
confirmed acceptable initial current IDs  =  2
~~~

Hai current IDs không bị vướng critical rule trong fixture là S101, S106. Tỷ lệ accepted expected `2/8=25%` là của **fixture cố tình chứa nhiều lỗi**, không phải benchmark production. S107 match WMS quantity nhưng warehouse reference chưa final, không được thêm vào usable set. S109 là extra, không thuộc expected denominator. Không cộng quarantine extras vào partition của expected business IDs.

## 5. Sáu chiều DATA_QUALITY trên cùng tập sự kiện

### 5.1. Completeness: expected membership và required fields

Hai loại cần kiểm riêng: **S108 hoàn toàn thiếu raw receipt** dù authoritative manifest final; **S102 có raw receipt nhưng quantity SQL NULL**. Chúng khác nhau về grain và remediation.

~~~sql
SELECT shipment_id,receipt_id
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
  AND status='DELIVERED'
  AND delivered_qty IS NULL;
~~~

Kỳ vọng S102/receipt3. S108 **không thể** xuất hiện trong query raw `IS NULL` vì không có row để kiểm. Phải dùng cả source anti-join và field completeness; ràng buộc database `NOT NULL` cũng không bảo đảm source gửi đủ các expected business IDs.

### 5.2. Validity: quantity dương đối với DELIVERED

~~~sql
SELECT shipment_id,receipt_id,delivered_qty,
       CASE
         WHEN status IS NULL THEN 'MISSING_STATUS'
         WHEN status <> 'DELIVERED' THEN 'CHECK_STATUS_CONTRACT'
         WHEN delivered_qty IS NULL THEN 'MISSING_REQUIRED_QTY'
         WHEN delivered_qty <= 0 THEN 'INVALID_DELIVERED_QTY'
         ELSE 'PASS_QTY_VALIDITY'
       END AS qty_rule
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
ORDER BY receipt_id;
~~~

S102 `MISSING_REQUIRED_QTY`, S103 `INVALID_DELIVERED_QTY`. S104 quantity5 dương nên validity theo rule này PASS **nhưng accuracy FAIL**. S105 phải kiểm cross-receipt conflicts chứ không chỉ rule per physical receipt. Status khác DELIVERED cần domain-specific rule; không gán NOT_APPLICABLE mù quáng cho unknown status.

### 5.3. Accuracy: so authoritative WMS independent snapshot

~~~sql
-- Candidates đã được lựa chọn sau revision/conflict rules.
WITH current_candidate(shipment_id,delivered_qty,unit) AS (
  VALUES
    ('S101',1::BIGINT,'PCS'),
    ('S102',NULL::BIGINT,'PCS'),
    ('S103',-2::BIGINT,'PCS'),
    ('S104',5::BIGINT,'PCS'),
    ('S106',3::BIGINT,'PCS'),
    ('S107',3::BIGINT,'PCS'),
    ('S109',1::BIGINT,'PCS')
)
SELECT c.shipment_id,c.delivered_qty,w.wms_qty,
       CASE
         WHEN w.shipment_id IS NULL THEN 'UNKNOWN_WMS_REFERENCE'
         WHEN c.delivered_qty IS NULL THEN 'MISSING_QTY'
         WHEN c.unit IS DISTINCT FROM w.unit THEN 'UNIT_MISMATCH'
         WHEN c.delivered_qty IS DISTINCT FROM w.wms_qty
           THEN 'WMS_QTY_MISMATCH'
         ELSE 'PASS_ACCURACY'
       END AS accuracy
FROM current_candidate AS c
LEFT JOIN dq_wms_truth AS w
  ON w.tenant_id='A'
 AND w.source_system='FULFILLMENT'
 AND w.business_date=DATE '2026-12-08'
 AND w.shipment_id=c.shipment_id
 AND w.ref_snapshot_id='WMS-R1'
ORDER BY c.shipment_id;
~~~

S104 quantity5 khác WMS4; S102 NULL, S103 khác truth; S109 không có WMS truth và đã extra. S101/S106/S107 khớp value WMS. S105 chưa đủ điều kiện vào candidate vì same-revision conflict. Production cần WMS reference snapshot final/effective time/unit; mất ref do outage không phải source accuracy FAIL mà có thể `PENDING_REFERENCE`.

### 5.4. Consistency: warehouse parent phải có finality

~~~sql
SELECT r.shipment_id,r.warehouse_id,
       CASE
         WHEN w.warehouse_id IS NULL
           THEN 'UNKNOWN_PARENT_REFERENCE'
         WHEN w.reference_state <> 'COMPLETE'
           THEN 'PENDING_WAREHOUSE_REFERENCE'
         WHEN r.business_date < w.valid_from
           OR r.business_date >= w.valid_to
           THEN 'INVALID_EFFECTIVE_DATE'
         ELSE 'PASS_PARENT'
       END AS parent_state
FROM dq_shipment_receipt AS r
LEFT JOIN dq_warehouse_reference AS w
  ON w.tenant_id=r.tenant_id
 AND w.warehouse_id=r.warehouse_id
 AND w.reference_snapshot_id='WH-R1'
WHERE r.tenant_id='A'
  AND r.source_system='FULFILLMENT'
  AND r.business_date=DATE '2026-12-08'
ORDER BY r.receipt_id;
~~~

S107/W-C → `PENDING_WAREHOUSE_REFERENCE`, chưa được xác nhận orphan. S109/W-X unknown parent và extra source ID. Production với Slowly Changing Dimension có thể một child match hai parent versions tại cùng effective instant; `matched_parent_versions>1` là consistency ambiguity, không `LIMIT 1` để che fanout.

### 5.5. Uniqueness: exact retry khác revision conflict

S101 two identical receipts là delivery retry candidate; S106 two authorized revisions là correction candidate; S105 cùng revision nhưng khác canonical payload → quarantine logical shipment để owner quyết. **Không suy đã trừ kho hai lần từ raw duplicate**: muốn kiểm duplicate external side effects phải có stock-adjustment operation ledger với operation ID và transactional/idempotency semantics.

### 5.6. Timeliness: event time, ingest time và usable time

~~~sql
WITH policy AS (
  SELECT TIMESTAMPTZ '2026-12-09 08:00+07'
           AS original_deadline
)
SELECT r.shipment_id,r.event_at,r.ingested_at,
       EXTRACT(EPOCH FROM (r.ingested_at-r.event_at))
         AS ingest_lag_seconds,
       EXTRACT(EPOCH FROM (r.ingested_at-p.original_deadline))
         AS seconds_after_deadline
FROM dq_shipment_receipt AS r
CROSS JOIN policy AS p
WHERE r.tenant_id='A'
  AND r.source_system='FULFILLMENT'
  AND r.business_date=DATE '2026-12-08'
  AND r.shipment_id='S107';
~~~

S107 có **28 giờ ingestion lag = 100.800 giây**, **2 giờ sau original deadline = 7.200 giây**. `verified_usable_at` có thể muộn hơn vì reference pending; business-ready timeliness cần tính riêng. Correction/backfill làm current record đúng **không được viết lại** historical `on_time_at_original_deadline=FALSE`.

### 5.7. Nhiều findings, một case-level disposition

S107 có confirmed timeliness FAIL và warehouse reference PENDING. Policy lab chọn `HOLD` cho current publication cho tới khi reference final và owner quyết định late exception. Các findings vẫn được giữ riêng ở rule ledger; không xóa late finding nếu sau đó warehouse được xác nhận. `HOLD` là business decision, không phải SQL checker failure. Nếu checker SQL timeout, cần thêm `CHECK_ERROR` của attempt, không tự đưa sự kiện vào quarantine như một violation đã xác minh.

## 6. Routing policy: lỗi, pending và checker failure

### 6.1. Bảng quyết định ưu tiên có giải thích

| Điều kiện đã xác minh | Case/attempt state | Quyết định | Có retry cùng raw payload không? |
| --- | --- | --- | --- |
| Payload không parse được; raw bytes còn | `TECHNICAL_DLQ` | Giữ byte hash/headers/broker coordinates, yêu cầu sửa parser/schema. | Sau khi sửa parser/contract version. |
| S102 `DELIVERED.qty=NULL` | `QUARANTINED` + `COMPLETE/FAIL` | Không đưa vào accepted. | Sau khi source correction xuất hiện. |
| S103 qty âm | `QUARANTINED` + `COMPLETE/FAIL` | Finding `INVALID_DELIVERED_QTY`. | Chỉ sau approved correction. |
| S104 qty5, WMS-R1=4 | `QUARANTINED` + `COMPLETE/FAIL` | Finding `WMS_QTY_MISMATCH`. | Sau source/reference được xác minh sửa. |
| S105 same revision two payloads | `QUARANTINED` + `COMPLETE/FAIL` | Không last writer; owner xử lý conflict. | Có revision/waiver hợp lệ kèm audit. |
| S107 W-C reference PENDING | `PENDING_REFERENCE` + `UNKNOWN` cho parent | HOLD, giữ original timeliness FAIL. | Re-evaluate khi reference final. |
| S108 source final nhưng expected raw absent | `MISSING_EXPECTED` | Source gap case, **không có raw DLQ**. | Yêu cầu authoritative source replay. |
| S109 observed ngoài expected keyset | `QUARANTINED_EXTRA` | Điều tra tenant/route/manifest mismatch. | Chỉ sau resolve scope. |
| Source B manifest PENDING | `PENDING_SOURCE` | HOLD required source scope. | Chờ source finality. |
| Source C không có manifest | `MISSING_MANIFEST` | HOLD + alert source authority. | Chưa có event để replay. |
| SQL timeout/network failure | `CHECK_ERROR` trên **execution attempt** | UNKNOWN; stop promotion, retry bounded. | Retry checker, không coi data invalid. |
| All checks COMPLETE/PASS và source final | `CANDIDATE_READY` | Chờ global keyset/rules trước publish. | Không cần duplicate replay. |

Ưu tiên ví dụ: **confirmed critical FAIL, rồi UNKNOWN critical evidence, cuối cùng verified PASS** trong release gate. FAIL có thể BLOCK ngay nhưng nếu scan chưa complete, total invalid count vẫn UNKNOWN. UNKNOWN không đồng nghĩa không lỗi; source/reference chưa final không nên bị gán confirmed data violation chỉ để dashboard có số.

### 6.2. Rule finding, evaluation và disposition là ba lớp

~~~text
Rule findings:
  shipment=S107, rule=TIMELINESS, outcome=FAIL
  shipment=S107, rule=WAREHOUSE_PARENT, outcome=UNKNOWN

Rule evaluation:
  rule versions, eligible population, snapshots, state,
  exact counts if COMPLETE, CHECK_ERROR/PENDING otherwise

Case disposition:
  shipment=S107, state=PENDING_REFERENCE, release=HOLD
~~~

Nếu lưu mỗi case chỉ một `error_code`, finding thứ hai dễ bị mất và khó giải thích tại sao release vẫn HOLD khi đã sửa một lỗi. Giữ toàn bộ findings trong rule/evaluation ledger; case-level state là tổng hợp theo policy và owner approvals.

### 6.3. Partial scan không được xem là complete

Giả sử scanner phát hiện S102, S103, S104 có lỗi, sau đó SQL timeout trước S105:

~~~text
measurement_state = PARTIAL_WITH_CONFIRMED_FAIL
known_violating_shipment_ids = {S102,S103,S104}
invalid_total = UNKNOWN
release_gate = BLOCKED (confirmed critical findings)
execution_attempt = CHECK_ERROR, retry according to policy
~~~

Không lưu `invalid_total=3` như exact count của toàn source snapshot. Nếu checker chưa thấy lỗi nhưng timeout, outcome UNKNOWN/HOLD, không PASS. Đây là khác biệt giữa **quality of data** và **availability of quality checker**.

## 7. Hồ sơ cách ly: bằng chứng đủ để sửa và replay

### 7.1. Quarantine envelope bắt buộc

| Nhóm | Trường thiết yếu | Lý do |
| --- | --- | --- |
| **Source scope** | tenant, source, business date, source snapshot/manifest ID. | Không so nhầm population/tenant. |
| **Physical provenance** | broker/topic/partition/offset/epoch hoặc durable receipt ID, ingestion time. | Trace retries, offsets và mất message. |
| **Logical identity** | shipment ID, source revision, canonical key version. | Phân biệt retry/correction. |
| **Raw evidence** | restricted raw payload URI, byte length, digest, schema ID, encryption ref. | Reproduce không sửa raw. |
| **Canonical evidence** | canonicalization version và fingerprint. | Phát hiện same-revision payload conflict. |
| **Rule evidence** | rule ID/version, policy, input/ref snapshot, observed/expected, checked-at, attempt ID. | Vì sao case fail hoặc pending. |
| **Lifecycle** | case ID, state, version, owner, detected/review timestamps, SLA. | Chống race, giữ trách nhiệm. |
| **Repair** | source authority, approved correction ID, revision, reviewer, rollback. | Không tự sửa theo user input. |
| **Replay** | durable request ID, idempotency token, processor version, attempt/result. | Không nhân external side effects. |
| **Security** | data class, authorized roles/purpose, retention, legal hold, erasure suppression. | Không biến DLQ thành kho PII vô hạn. |

Raw bytes có thể lưu immutable trong encrypted evidence store, case chỉ lưu restricted pointer/hash. Retention, legal hold, GDPR/local privacy rules và erasure/subject rights phải được domain/security owner xét; không cứ “phục vụ debug” mà giữ raw vĩnh viễn. Nếu bản ghi đã bị xóa hợp pháp, cần **suppression tombstone**/audit cho replay controller để không tái xuất từ backup trái policy.

### 7.2. JSON envelope minh họa

~~~json
{
  "case_id": "QC-S105-R1-CONFLICT-S1",
  "case_type": "REVISION_CONFLICT",
  "tenant_id": "A",
  "source_system": "FULFILLMENT",
  "business_date": "2026-12-08",
  "shipment_id": "S105",
  "source_revision": 1,
  "source_snapshot_id": "SRC-S1",
  "receipt_refs": ["receipt:6", "receipt:7"],
  "raw_payload_refs": ["secure:raw-6", "secure:raw-7"],
  "canonical_fingerprints": ["fp105a", "fp105b"],
  "canonicalization_version": "synthetic-v1",
  "rule_id": "ONE_FINGERPRINT_PER_REVISION",
  "rule_version": 1,
  "policy_version": "DQ-P1",
  "measurement_state": "COMPLETE",
  "outcome": "FAIL",
  "reason_code": "SAME_REVISION_DIFFERENT_PAYLOAD",
  "state": "QUARANTINED",
  "owner_ref": "fulfillment-owner",
  "security_classification": "RESTRICTED",
  "approved_repair_id": null,
  "replay_request_id": null
}
~~~

`fp105a`/`fp105b` là demo labels, không phải secure hashes. `SRC-S1` trong JSON tự nó không là evidence snapshot đã thực sự được pin ở input source. Production phải xác nhận transaction snapshot/manifest provenance, broker coordinates hoặc immutable upstream export theo hệ thống sử dụng.

### 7.3. Missing gap S108 không có receipt

~~~json
{
  "case_id": "GAP-S108-S1",
  "case_type": "MISSING_EXPECTED",
  "shipment_id": "S108",
  "source_snapshot_id": "SRC-S1",
  "expected_manifest_ref": "manifest:A/FULFILLMENT/2026-12-08/S1",
  "raw_receipt_refs": [],
  "measurement_state": "COMPLETE",
  "outcome": "FAIL",
  "reason_code": "EXPECTED_BUSINESS_KEY_ABSENT",
  "state": "SOURCE_GAP_BLOCKED",
  "next_action": "REQUEST_AUTHORIZED_SOURCE_REPLAY"
}
~~~

Không tạo fake raw event S108 với default quantity0 chỉ để đẩy qua DLQ. Source gap case phải có **expected key chứng minh bởi manifest final** và quy trình source owner tìm event/outbox/CDC log. Có thể tách source-gap ledger khỏi quarantine ledger về mặt lưu trữ.

## 8. Vòng đời có preconditions và trách nhiệm

### 8.1. State machine chuẩn

~~~text
DETECTED
  -> EVIDENCE_CAPTURED
  -> QUARANTINED (confirmed FAIL)
       -> REPAIR_PROPOSED
       -> REPAIR_APPROVED
       -> REPLAY_QUEUED
       -> REPLAYING
       -> REVALIDATING
       -> READY_TO_RELEASE
       -> RELEASED

DETECTED -> PENDING_EVIDENCE -> REVALIDATING
REVALIDATING -> QUARANTINED (still FAIL)
REVALIDATING -> PENDING_EVIDENCE (still UNKNOWN)
RELEASED -> REOPENED (new evidence/regression)
CHECK_ERROR is an execution-attempt state, not fake PASS
~~~

`CLOSED_NOT_DEFECT` có thể dùng khi owner xác nhận rule/checker sai và policy được versioned lại, nhưng evidence và approval phải giữ. Không cho `QUARANTINED → RELEASED` trực tiếp bằng thao tác admin thiếu revalidation; không chuyển `PENDING_EVIDENCE` thành PASS chỉ vì hết thời gian.

### 8.2. Transition guards

| Chuyển trạng thái | Điều kiện | Quyền chịu trách nhiệm |
| --- | --- | --- |
| DETECTED → EVIDENCE_CAPTURED | Case + raw/expected ref, rule và snapshot provenance persisted. | Intake/evaluation service. |
| EVIDENCE_CAPTURED → QUARANTINED | Critical COMPLETE/FAIL hoặc owner-reviewed policy decision. | DQ policy engine/steward. |
| EVIDENCE_CAPTURED → PENDING_EVIDENCE | Source/reference chưa final hoặc checker incomplete. | Rule orchestrator. |
| QUARANTINED → REPAIR_PROPOSED | RCA và bản sửa cụ thể có owner. | Source engineer/steward. |
| REPAIR_PROPOSED → REPAIR_APPROVED | Verified source truth, revision plan, security, tests/rollback approved. | Domain/source owner. |
| REPAIR_APPROVED → REPLAY_QUEUED | Durable request + idempotency identity + outbox commit. | Trusted repair controller. |
| REPLAY_QUEUED → REPLAYING | Worker lease/fencing token và pinned versions hợp lệ. | Replay worker. |
| REPLAYING → REVALIDATING | Effects durable, coverage and attempt recorded. | Replay worker + controller. |
| REVALIDATING → READY_TO_RELEASE | Mandatory rules complete, no critical failures/unknown, keysets match. | DQ gate. |
| READY_TO_RELEASE → RELEASED | Versioned candidate promotion and required approval/audit. | Release authority. |
| RELEASED → REOPENED | Reference change, correction, regression invalidates result. | Incident owner/policy engine. |

Một correction thay đổi expected membership hoặc rule policy có thể đòi **evaluation ID mới** cho population/snapshot mới. Không ghép metrics từ hai snapshots vào cùng run rồi tuyên chúng cùng đại diện một tập dữ liệu.

### 8.3. State version, fencing và optimistic lock

Hai owner có thể cùng xem S105, một người approve correction A, người kia approve B. `UPDATE state='APPROVED' WHERE case_id=...` không có version kiểm soát có thể ghi đè decision. Cần `state_version`, approved change ref và compare-and-set; stale approval bị từ chối. Khi worker lease chuyển qua người khác, fencing generation chặn worker cũ ghi `RELEASED`.

## 9. PostgreSQL: thiết kế quarantine ledger có thể kiểm toán

### 9.1. Tại sao không nên chỉ tạo bảng `error_records`?

Một bảng `(event_id,error_message,payload,status)` thường thiếu source snapshot, reference version, rule provenance và per-attempt audit; replay worker có thể chọn nhầm latest data; admin sửa `status` không để lại lịch sử; data bị lỗi và CHECK_ERROR bị trộn. Mô hình tối thiểu nên có:

~~~text
raw receipt evidence (immutable)
  -> quarantine case (logical ID + snapshot + state)
  -> case-to-receipt links (0..N, including missing-source 0)
  -> rule finding/evaluation instances
  -> processing attempts
  -> repair proposal/approval
  -> transition audit + transactional outbox
  -> replay attempts and output quality verification
~~~

Raw receipt giữ nguồn gốc; case giữ current lifecycle; attempt ghi mỗi lần checker/replay chạy; audit/outbox giữ state transitions. **Không coi một bảng case thay thế source manifest hoặc mandatory rule registry.**

### 9.2. Case table và case-to-receipt links

~~~sql
CREATE TEMP TABLE dq_quarantine_case (
  case_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  source_snapshot_id TEXT NOT NULL,
  case_type TEXT NOT NULL,
  state TEXT NOT NULL,
  state_version BIGINT NOT NULL DEFAULT 0,
  policy_version TEXT NOT NULL,
  owner_ref TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  last_transition_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  CHECK (state_version >= 0),
  UNIQUE (
    tenant_id,source_system,business_date,shipment_id,
    source_snapshot_id,case_type,policy_version
  )
);

CREATE TEMP TABLE dq_case_receipt (
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  receipt_id BIGINT NOT NULL REFERENCES dq_shipment_receipt(receipt_id),
  PRIMARY KEY(case_id,receipt_id)
);
~~~

Case IDs trong lab dùng text đọc được để học; production nên dùng deterministic opaque case identity dựa trên length-prefixed canonical tuple/HMAC hoặc stable UUID + unique semantic DB constraint. **Không** chỉ dùng shipment ID làm global unique key: cùng ID có thể xuất hiện ở nhiều tenant/source/date/snapshot/policy versions.

### 9.3. Finding, execution attempt, audit và outbox

~~~sql
CREATE TEMP TABLE dq_rule_finding (
  finding_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  evaluation_id TEXT NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  input_snapshot_id TEXT NOT NULL,
  reference_snapshot_id TEXT,
  measurement_state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  reason_code TEXT NOT NULL,
  evidence_ref TEXT NOT NULL,
  checked_at TIMESTAMPTZ NOT NULL,
  UNIQUE(evaluation_id,rule_id,reason_code,case_id)
);

CREATE TEMP TABLE dq_case_attempt (
  attempt_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  attempt_type TEXT NOT NULL,
  worker_generation BIGINT NOT NULL,
  input_snapshot_id TEXT NOT NULL,
  processor_version TEXT NOT NULL,
  started_at TIMESTAMPTZ NOT NULL,
  ended_at TIMESTAMPTZ,
  execution_state TEXT NOT NULL,
  error_code TEXT,
  diagnostic_ref TEXT
);

CREATE TEMP TABLE dq_case_audit (
  audit_event_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  from_state TEXT NOT NULL,
  to_state TEXT NOT NULL,
  new_state_version BIGINT NOT NULL,
  actor_ref TEXT NOT NULL,
  decision_ref TEXT NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL,
  UNIQUE(case_id,new_state_version)
);

CREATE TEMP TABLE dq_case_outbox (
  outbox_event_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  state_version BIGINT NOT NULL,
  event_type TEXT NOT NULL,
  protected_payload_ref TEXT NOT NULL,
  delivery_state TEXT NOT NULL DEFAULT 'PENDING',
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  delivered_at TIMESTAMPTZ,
  UNIQUE(case_id,state_version,event_type)
);
~~~

Trong production, cần ACL/tenant row-level security, retention/partitioning, schema migrations, audit append-only permissions, driver/pool transaction policy, indexes theo query, foreign keys và throughput budget. Một privileged admin không nên sửa/xóa audit tùy tiện. Outbox `delivered_at` là **delivery acknowledgment**, không phải proof consumer/external side effect đã exactly-once; receiver vẫn cần inbox/dedupe.

### 9.4. Khởi tạo seven case identities của fixture

~~~sql
INSERT INTO dq_quarantine_case (
  case_id,tenant_id,source_system,business_date,
  shipment_id,source_snapshot_id,case_type,
  state,policy_version,owner_ref
) VALUES
 ('Q-S102','A','FULFILLMENT',DATE '2026-12-08',
  'S102','SRC-S1','MISSING_QTY','QUARANTINED','DQ-P1','dq-steward'),
 ('Q-S103','A','FULFILLMENT',DATE '2026-12-08',
  'S103','SRC-S1','INVALID_QTY','QUARANTINED','DQ-P1','dq-steward'),
 ('Q-S104','A','FULFILLMENT',DATE '2026-12-08',
  'S104','SRC-S1','WMS_MISMATCH','QUARANTINED','DQ-P1','fulfillment-owner'),
 ('Q-S105','A','FULFILLMENT',DATE '2026-12-08',
  'S105','SRC-S1','REVISION_CONFLICT','QUARANTINED','DQ-P1','fulfillment-owner'),
 ('Q-S107','A','FULFILLMENT',DATE '2026-12-08',
  'S107','SRC-S1','REFERENCE_PENDING','PENDING_EVIDENCE','DQ-P1','warehouse-steward'),
 ('Q-S108','A','FULFILLMENT',DATE '2026-12-08',
  'S108','SRC-S1','MISSING_EXPECTED','SOURCE_GAP_BLOCKED','DQ-P1','source-owner'),
 ('Q-S109','A','FULFILLMENT',DATE '2026-12-08',
  'S109','SRC-S1','EXTRA_UNEXPECTED','QUARANTINED','DQ-P1','source-owner');

INSERT INTO dq_case_receipt VALUES
 ('Q-S102',3),
 ('Q-S103',4),
 ('Q-S104',5),
 ('Q-S105',6),('Q-S105',7),
 ('Q-S107',10),
 ('Q-S109',11);
~~~

S108 case có **zero** receipt links nhưng đủ expected source manifest/ID evidence. S105 có **two** physical receipts nhưng một logical case. S107 `PENDING_EVIDENCE` chứ không confirmed parent invalid. Những records trên giả lập state đã đi qua preflight/triage; production phải tạo chúng **cùng durable evidence/finding trong transaction** và audit transition, không insert ad-hoc như lab.

### 9.5. Đếm case theo trạng thái, không đếm physical records

~~~sql
SELECT c.state,c.case_type,
       COUNT(DISTINCT c.case_id) AS logical_cases,
       COUNT(cr.receipt_id) AS linked_physical_receipts
FROM dq_quarantine_case AS c
LEFT JOIN dq_case_receipt AS cr ON cr.case_id=c.case_id
GROUP BY c.state,c.case_type
ORDER BY c.state,c.case_type;
~~~

Tổng **7 logical cases**, **7 linked physical receipts** (S105 hai, S108 không). Không lấy tổng linked receipts làm số distinct invalid business IDs; và không cộng S109 extra vào denominator expected8. Với source-gaps, `COUNT(cr.receipt_id)=0` là đúng, không có nghĩa case không tồn tại.

### 9.6. Ghi findings có provenance: một case nhiều reasons

~~~sql
INSERT INTO dq_rule_finding VALUES
 ('F-S102','Q-S102','EV-S1','DELIVERED_QTY_REQUIRED',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'MISSING_REQUIRED_QTY','secure:reason-S102',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S103','Q-S103','EV-S1','DELIVERED_QTY_POSITIVE',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'INVALID_DELIVERED_QTY','secure:reason-S103',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S104','Q-S104','EV-S1','WMS_QTY_MATCH',1,
  'SRC-S1','WMS-R1','COMPLETE','FAIL',
  'WMS_QTY_MISMATCH','secure:reason-S104',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S105','Q-S105','EV-S1','REVISION_FINGERPRINT_UNIQUE',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'SAME_REVISION_DIFFERENT_PAYLOAD','secure:reason-S105',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S107-PARENT','Q-S107','EV-S1','WAREHOUSE_PARENT',1,
  'SRC-S1','WH-R1','PENDING','UNKNOWN',
  'PENDING_WAREHOUSE_REFERENCE','secure:reason-S107-parent',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S107-LATE','Q-S107','EV-S1','INGEST_ON_TIME',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'LATE_AFTER_ORIGINAL_DEADLINE','secure:reason-S107-late',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S108','Q-S108','EV-S1','SOURCE_KEYSET',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'MISSING_EXPECTED_KEY','secure:manifest-S1-S108',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S109','Q-S109','EV-S1','SOURCE_KEYSET',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'EXTRA_UNEXPECTED_KEY','secure:reason-S109',
  TIMESTAMPTZ '2026-12-09 11:00+07');
~~~

Kỳ vọng **8 findings trên 7 cases** vì S107 có hai rule results. `COMPLETE` ở đây là từng rule/case đơn lẻ; **không tự chứng minh** tất cả mandatory source rule evaluations toàn dataset đã chạy. Những metrics tổng phải được lưu trong rule evaluation ledger riêng với expected rule coverage.

## 10. Durable intake, transaction và outbox

### 10.1. Ingest không được mất raw chỉ vì rule fail

~~~text
1. Receive broker message or batch source row.
2. Validate minimal trusted envelope and source identity.
3. Persist immutable raw receipt, coordinates and digest.
4. Evaluate DQ rules against pinned policy/reference snapshots.
5. Persist findings, cases, routing decisions and outbox events.
6. Commit local durable transaction.
7. Only then acknowledge broker offset/checkpoint.
8. Reconcile retries by unique physical and semantic identities.
~~~

Business rule FAIL không phải lý do silently drop event hoặc ném exception tạo retry storm không có durable progress. Nếu database commit thất bại thì không ack offset; khi worker restart, idempotent ingest phải giữ đúng evidence. Nếu ack offset trước khi raw/finding durable, một crash có thể làm mất record.

### 10.2. Physical identity trên Kafka

~~~text
broker cluster
topic generation or topic ID
topic and partition
offset
source snapshot/log epoch
raw payload digest
processing attempt ID (separate dimension)
~~~

Tổ hợp cluster/topic identity/partition/offset thường xác định một Kafka record trong log hiện tại. Nhưng topic recreation/cluster migration có thể tái sử dụng offset; cần generation hoặc broker-supplied identity theo contract. Processing attempt ID không phải physical receipt ID: một message có thể được kiểm nhiều lần. CDC/RDBMS dùng source transaction-log coordinates/LSN/binlog epoch theo semantics của connector.

### 10.3. Unique intake positions và digest integrity

~~~sql
CREATE TEMP TABLE dq_intake_position (
  cluster_ref TEXT NOT NULL,
  topic_identity TEXT NOT NULL,
  partition_no INT NOT NULL,
  record_offset BIGINT NOT NULL,
  raw_digest TEXT NOT NULL,
  receipt_id BIGINT NOT NULL
    REFERENCES dq_shipment_receipt(receipt_id),
  PRIMARY KEY(
    cluster_ref,topic_identity,partition_no,record_offset
  ),
  UNIQUE(receipt_id)
);

INSERT INTO dq_intake_position VALUES
 ('lab-kafka','fulfillment-generation-1',0,101,'digest-demo-1',1),
 ('lab-kafka','fulfillment-generation-1',0,102,'digest-demo-2',2),
 ('lab-kafka','fulfillment-generation-1',0,103,'digest-demo-3',3)
ON CONFLICT DO NOTHING;
~~~

`ON CONFLICT DO NOTHING` chỉ minh họa duplicate transport replay: production phải **đọc lại existing digest/receipt identity** sau conflict. Nếu cùng physical coordinate nhưng bytes khác, đó là integrity/security incident; không bỏ qua silent. Raw receipt + intake coordinate nên được tạo cùng một DB transaction trước khi ack source.

### 10.4. State transition dùng CAS, audit và outbox atomic

Sau khi RCA đủ evidence, steward đề nghị chuyển S105 `QUARANTINED → REPAIR_PROPOSED`. SQL CTE tạo audit và outbox **chỉ nếu** case state/version khớp:

~~~sql
BEGIN;

WITH moved AS (
  UPDATE dq_quarantine_case
  SET state='REPAIR_PROPOSED',
      state_version=state_version+1,
      last_transition_at=clock_timestamp()
  WHERE case_id='Q-S105'
    AND state='QUARANTINED'
    AND state_version=0
  RETURNING case_id,state_version
),
audited AS (
  INSERT INTO dq_case_audit (
    audit_event_id,case_id,from_state,to_state,
    new_state_version,actor_ref,decision_ref,occurred_at
  )
  SELECT 'AUD-S105-1',case_id,
         'QUARANTINED','REPAIR_PROPOSED',
         state_version,'fulfillment-steward',
         'secure:review-S105',clock_timestamp()
  FROM moved
  RETURNING case_id
)
INSERT INTO dq_case_outbox (
  outbox_event_id,case_id,state_version,
  event_type,protected_payload_ref
)
SELECT 'OUT-S105-1',moved.case_id,moved.state_version,
       'CASE_REPAIR_PROPOSED','secure:outbox-S105-1'
FROM moved
JOIN audited USING (case_id);

COMMIT;
~~~

Kỳ vọng case version0→1, một audit row và một outbox event. Nếu concurrent transition làm state/version không còn khớp, `moved` trả 0 rows → không tạo outbox; caller phải xác minh affected rows/`RETURNING` và báo conflict, **không** tự tuyên đã chuyển. Authorizations/approved transition policies cần được enforce ngoài demo SQL: các chuỗi actor/decision trong lab không phải bằng chứng xác thực.

### 10.5. Outbox gửi ít nhất một lần, receiver phải idempotent

~~~sql
-- PostgreSQL: chỉ là bước lấy 10 pending events.
-- Dispatcher thật cần claim/lease transaction và ACK.
SELECT outbox_event_id,case_id,state_version,
       event_type,protected_payload_ref
FROM dq_case_outbox
WHERE delivery_state='PENDING'
ORDER BY created_at,outbox_event_id
LIMIT 10
FOR UPDATE SKIP LOCKED;
~~~

`FOR UPDATE SKIP LOCKED` phải dùng trong transaction của worker, thường **claim** công việc rồi commit ngắn, không giữ database transaction mở trong khi chờ API/network quá lâu. Sau publish có ack, cập nhật delivery state. Nếu crash sau publish nhưng trước ack, event sẽ được gửi lại. Receiver/inbox dedupe theo `outbox_event_id` và business idempotency key; outbox không tự đảm bảo remote side effect exactly once.

### 10.6. Kafka transaction và PostgreSQL transaction khác phạm vi

Kafka transactional read-process-write + source offsets có thể đạt exactly-once Kafka-visible processing trong phạm vi được hỗ trợ khi output và offsets cùng Kafka cluster, consumer isolation được cấu hình đúng. Nhưng một Kafka transaction **không** thường bao trùm PostgreSQL và WMS external side effects.

~~~text
Kafka receive
  -> PostgreSQL transaction:
       raw receipt + finding/case + outbox
  -> commit PostgreSQL
  -> ack Kafka offset
  -> async outbox dispatch with retries
  -> idempotent consumer inbox/operation ledger
~~~

Crash sau DB commit nhưng trước offset ack → Kafka nhận lại; unique physical coordinate/case IDs giúp xử lý an toàn. Crash trước DB commit → retry sẽ ghi lại; không ack sớm. Nếu ack Kafka trước DB commit, mất kết nối/rollback có thể làm **mất raw và finding**. Không gọi “exactly-once stock adjustment” chỉ vì dùng Kafka producer transaction.

### 10.7. Database transaction không loại bỏ mọi race

Hai workers có thể lập case cùng semantic key. Unique constraint ngăn tạo hai cases theo same source snapshot/type/policy, nhưng khi một worker gặp conflict phải **so source payload/finding** chứ không `DO NOTHING` và âm thầm bỏ. Two-step “SELECT rồi INSERT” có TOCTOU race; dùng unique constraints/transactional upsert và compare-and-set. Khi source revision thay đổi giữa scan và publish, phải pin snapshot hoặc tạo evaluation version mới, không ghép metrics của hai populations.

## 11. Giao dịch sửa lỗi: thẩm quyền và repair proposal

### 11.1. Correction proposal khác thay raw trực tiếp

Owner xác minh S102 cần qty2 từ WMS-R1. Một repair proposal chứa source evidence và proposed new revision, nhưng chỉ source-authorized controller/producer được phát correction. **Không** dùng `UPDATE dq_shipment_receipt SET delivered_qty=2 WHERE shipment_id='S102'` vì sẽ xóa dấu vết raw NULL và phá replay determinism.

~~~sql
CREATE TEMP TABLE dq_repair_proposal (
  repair_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL
    REFERENCES dq_quarantine_case(case_id),
  source_authority_ref TEXT NOT NULL,
  new_source_revision INT,
  correction_payload_ref TEXT NOT NULL,
  correction_digest TEXT NOT NULL,
  proposal_reason TEXT NOT NULL,
  approval_state TEXT NOT NULL,
  approved_by_ref TEXT,
  approved_at TIMESTAMPTZ,
  expected_input_snapshot_id TEXT NOT NULL,
  policy_version TEXT NOT NULL,
  CHECK (
    approval_state <> 'APPROVED'
    OR (approved_by_ref IS NOT NULL AND approved_at IS NOT NULL)
  )
);

INSERT INTO dq_repair_proposal VALUES
 ('REP-S102','Q-S102','fulfillment-owner',
  2,'secure:correction-S102-rev2','digest-demo-S102',
  'Correct missing delivered quantity using authoritative WMS',
  'PROPOSED',NULL,NULL,'SRC-S1','DQ-P1');
~~~

Đây chưa phải approved repair. Production phải kiểm authenticated domain owner, role/scope, source current revision, request expiry, secure payload evidence, retention/erasure constraints và code/policy version. Các chuỗi source authority trong lab **không** phải chữ ký hoặc token.

### 11.2. Mỗi loại lỗi cần bản sửa khác nhau

| Case | Có thể sửa thế nào? | Điều kiện trước replay |
| --- | --- | --- |
| Q-S102 | Source tạo authorized revision2 qty2. | WMS-R1 verified, owner approval, raw r1 giữ. |
| Q-S103 | Source revision2 qty2 sau xác định negative mapping. | Đảm bảo không nhầm hợp lệ return/adjustment. |
| Q-S104 | Source revision2 qty4 hoặc sửa reference nếu WMS sai. | Independent truth/effective time được xác nhận. |
| Q-S105 | Owner giải quyết revision1 conflict, phát revision2 có fencing. | Không xóa hai r1 raws; ghi authorized decision. |
| Q-S107 | Warehouse W-C reference final, xử lý late policy. | Historical SLA FAIL vẫn lưu. |
| Q-S108 | Producer xuất/replay expected event bị mất hoặc approved manifest correction. | Audit original gap, provenance, timing. |
| Q-S109 | Điều tra extra key do wrong route/tenant/source manifest. | Không tự chuyển tenant/namespace nếu chưa được phép. |

Trong hệ dùng CDC mutable source, Kafka compacted state hoặc event-sourcing, revision semantics khác nhau. Lab giả định monotonic revisions; production không được tự tăng revision cho một event chỉ vì có quyền SQL write ở downstream.

### 11.3. Nếu source và WMS reference mâu thuẫn

Đối với S104, producer qty5, WMS-R1 qty4. Trước sửa:

1. Xác nhận WMS snapshot final và cutoff/effective date đúng shipment.
2. Xác nhận full tenant/source/shipment ID, unit PCS, signed quantity và warehouse.
3. Kiểm WMS có revision R2 mới, hoặc upstream invoice/store update chưa đồng bộ không.
4. Domain owner kết luận giá trị nào authoritative; lưu evidence và RCA.
5. Nếu WMS sai, tạo **reference snapshot/version mới** rồi re-evaluate impacted scopes.
6. Nếu producer sai, emit correction có source revision/transactional audit đúng.

Không chọn một bên tùy tiện; nếu source/reference disputed, để `PENDING_OWNER_REVIEW`, tránh sửa sai thành sai khác.

### 11.4. Source approval và separation of duties

Data steward có thể đề xuất remediation; source/domain owner quyết business truth. Với high-impact data, người approve có thể khác người deploy, có security/privacy approver. AI/rule engine chỉ có thể đề xuất patch; không tự thay authoritative shipment/stock record bằng dữ liệu do người dùng cung cấp chưa xác minh. Approval có authenticated principal, scope, purpose, change ref, expiry, tests và rollback.

### 11.5. Stale repair không được dispatch

Nếu source đã chuyển sang SRC-S2 và S102 được sửa, proposal dựa trên SRC-S1 có thể stale. Controller phải so current source generation, case state_version, authorized source revision, policy, erasure/retention flag và replay purpose. Nếu mismatch, trả `STALE_REPAIR_PLAN` để rebase/re-review, không overwrite value mới.

## 12. Replay và xử lý lại: đúng dữ liệu, đúng hiệu lực, đúng một tác động

### 12.1. Bốn thao tác khác nhau cần đặt tên chính xác

| Thao tác | Tác động | Rủi ro nếu gọi nhầm |
| --- | --- | --- |
| **Re-evaluate** | Chạy rules mới trên cùng immutable snapshot. | Nếu reference/policy đổi không khai, kết quả mất tính so sánh. |
| **Reprocess** | Áp lại transform/quality computation từ input receipts đã pin. | Không tự sửa raw payload cũ. |
| **Source correction/replay** | Producer phát authorized corrected revision hoặc gửi lại missing event. | Có thể tạo double side effect nếu dùng op ID sai. |
| **Backfill/rebuild** | Xây lại historical partitions/serving candidate và published version. | Không được overwrite immutable history/SLA. |

S102 NULL không nên được “sửa” bằng replay cùng invalid raw dưới rule v1. Cần approved correction từ producer hoặc xử lý dữ liệu thiếu theo chính sách nghiệp vụ. S108 source missing cần **producer outbox/CDC replay** vì raw receipt không tồn tại. S107 thiếu warehouse reference có thể chỉ cần reference finality rồi **re-evaluate**, không cần producer gửi lại chính shipment nếu payload đã đúng.

### 12.2. Replay request identity khác processing attempt identity

~~~text
replay_request_id =
  stable semantic request (case, correction, target input snapshot,
                           processor/rule versions, purpose)

replay_attempt_id =
  a unique run/worker execution of that request

business_effect_id =
  source-authorized operation identity for external stock update
~~~

Cùng request có thể có attempts 1,2,3 sau crash. Không tạo ba business stock adjustments chỉ vì có ba attempts. Một replay request mới có scope/policy khác có thể cần **new evaluation version** dù source event ID vẫn vậy. Retention/privacy erasure làm request bị chặn vĩnh viễn hoặc cần human review.

### 12.3. Table cho replay và business effects

~~~sql
CREATE TEMP TABLE dq_replay_request (
  replay_id TEXT PRIMARY KEY,
  repair_id TEXT NOT NULL
    REFERENCES dq_repair_proposal(repair_id),
  target_input_snapshot TEXT NOT NULL,
  processor_version TEXT NOT NULL,
  policy_version TEXT NOT NULL,
  replay_purpose TEXT NOT NULL,
  request_state TEXT NOT NULL,
  worker_generation BIGINT NOT NULL DEFAULT 0,
  result_evaluation_ref TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  UNIQUE(
    repair_id,target_input_snapshot,processor_version,
    policy_version,replay_purpose
  )
);

CREATE TEMP TABLE dq_business_effect_ledger (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_operation_id TEXT NOT NULL,
  effect_type TEXT NOT NULL,
  authoritative_effect_ref TEXT NOT NULL,
  effect_state TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY(
    tenant_id,source_system,business_operation_id,effect_type
  )
);
~~~

`dq_business_effect_ledger` chỉ minh họa identity constraint. External stock/WMS side effects cần atomicity/idempotent inbox ở hệ **thực sự ghi kho**; bảng trong data quality database không tự chứng minh WMS đã thực hiện đúng một operation. Có thể replay **evaluation/serving candidate mà không phát bất kỳ external side effect**; mặc định nên chọn chế độ này cho data repair analytics.

### 12.4. Giao thức replay an toàn qua các bước

~~~text
PREPARE
  verify repair APPROVED, signed authority and current case version
  verify privacy suppression/retention and tenant scope
  pin raw/correction payload, input/reference/policy snapshots
  derive stable replay_request_id, idempotency key

CLAIM
  acquire worker lease with fencing generation
  mark replay attempt RUNNING, record worker/version/started_at

EXECUTE
  read immutable source/correction evidence
  validate schema/identity/current revision and source truth
  rebuild deterministic candidate in isolated staging
  persist findings and per-key processing result idempotently

VERIFY
  run mandatory six-dimensional rules over full expected scope
  compare source-to-candidate exact business keysets
  retain historical timeliness and old evaluation snapshots
  record COMPLETE/FAIL/PENDING/CHECK_ERROR explicitly

COMMIT
  persist new candidate/evaluation version and approval evidence
  mark request complete atomically with accepted chunk checkpoint
  publish versioned pointer only when global gates pass
~~~

Nếu sau PREPARE current source S2 đã lên S3, job cần pin snapshot đúng hoặc invalidate/rebase. Replay một phần không được nói COMPLETE; S108 missing required source không “biến mất” vì đã reprocess hết seven observed IDs.

### 12.5. Các tình huống crash và việc phải làm

| Crash point | Dấu vết có thể có | Recovery |
| --- | --- | --- |
| Trước raw durable | Không có receipt/case. | Kafka/source retry, không ack offset. |
| Raw committed, chưa tạo case | Receipt có nhưng mandatory eval missing. | Reconcile inbox/work manifest; schedule missing check. |
| Case + outbox committed, chưa publish outbox | PENDING event. | Retry dispatcher. |
| Outbox sent, chưa mark delivered | Receiver có thể đã thấy. | Resend cùng event ID, receiver dedupe. |
| Repair APPROVED, chưa replay | Durable approved request exists. | Worker claim khi lease hợp lệ. |
| Replay ghi 5/8 rows rồi chết | Partial staging/chunk checkpoints. | Idempotent re-run missing chunks, full reconciliation. |
| Worker A timed out, B được lease; A thức dậy | Stale worker vẫn có old token. | Fencing generation reject A writes. |
| Candidate built, chưa global gate | Unpublished candidate version. | Revalidate mandatory scope; không publish. |
| Pointer published, notification failed | Consumer may see new data. | Retry notification outbox, don't republish effect. |
| Source corrected after deadline | Current data đúng, historical SLA late. | Retain both evaluations; no rewriting original deadline. |

### 12.6. Checkpoint không được tiến trước findings

Mẫu lỗi:

~~~text
process receipts [1..500]
persist cursor=500
crash before findings for receipt470 are durable
restart from receipt501
receipt470 never receives DQ finding
~~~

Đúng hơn: persist **chunk result + findings + cursor** trong cùng local database transaction, hoặc theo idempotent outbox/inbox protocol và reconciliation. Nếu source và output nằm ở hai databases, một local transaction không atomic trên cả hai; cần snapshot pinning, effect ledger, replay và completion verification. `last_cursor=500` là **technical progress**, không phải “500/500 required business IDs PASS”.

### 12.7. Keyset và group boundaries

~~~sql
-- PostgreSQL: deterministic pagination by unique physical ID.
SELECT receipt_id,shipment_id,source_revision
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
  AND receipt_id > 5
ORDER BY receipt_id
LIMIT 3;
~~~

Trả receipt IDs 6,7,8 trên fixture. Nhưng phân chunk theo physical receipt ID có thể chia S101 retries hoặc S105 conflict vào **hai chunks**. Không cộng `COUNT(DISTINCT shipment_id)` từng chunk để ra global unique count; dùng sharding theo stable canonical business key hoặc durable per-key aggregation/global SQL reconciliation. Pagination trên mutable live table cũng có nguy cơ miss rows được insert với ID nhỏ hơn cursor; cần immutable/pinned input snapshot.

### 12.8. Sửa nguồn muộn phải khởi tạo evaluation mới

Giả sử producer phát `SRC-S2` gồm S102/r2 qty2, S103/r2 qty2, S104/r2 qty4, S105/r2 qty4, S108/r1 qty2; warehouse reference W-C hoàn tất ở `WH-R2`. Đó mới là **candidate repair plan**, chưa tự bảo đảm hoàn tất:

- S105/r1 conflicting raws vẫn tồn tại; cần owner-approved resolution/supersession, không coi r2 tự xóa lịch sử.
- S108 xuất hiện sau original deadline: historical completeness/timeliness S1 vẫn FAIL.
- S109 raw extra vẫn cần source routing resolution/quarantine; không tự xóa hoặc thay tenant.
- S107 đã late ở S1; WH-R2 có thể làm current consistency PASS nhưng historical timeliness FAIL.
- Các mandatory rules phải chạy lại trên SRC-S2/WMS-R1/WH-R2/policy version đã duyệt; không trộn outcomes của SRC-S1 vào SRC-S2.

Muốn thực hành nhiều snapshots trong **một** bảng append-only, cần thêm explicit `snapshot-to-receipt-membership` hoặc immutable snapshot partitions/versioned export; truy vấn `WHERE business_date=...` đơn thuần **không pin được** SRC-S1 khi đã append corrections của SRC-S2. Bản lab ban đầu là hình chụp SRC-S1 trước khi thêm records; đây là hợp đồng thực hành quan trọng.

## 13. Java 17+: value objects và deterministic rule evaluation

### 13.1. Trusted scope khác raw shipment content

Một `DqScope` được controller cấp sau authentication/authorization:

~~~java
import java.time.LocalDate;

public record DqScope(
        String tenantId,
        String sourceSystem,
        LocalDate businessDate,
        String sourceSnapshotId,
        String policyVersion) {

    public DqScope {
        require(tenantId,"tenantId");
        require(sourceSystem,"sourceSystem");
        require(sourceSnapshotId,"sourceSnapshotId");
        require(policyVersion,"policyVersion");
        if (businessDate == null) {
            throw new IllegalArgumentException(
                "businessDate required");
        }
    }

    private static void require(String s,String key) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(
                key + " required");
        }
    }
}
~~~

DTO hợp lệ **không thay** security context. Một user tự gửi `tenantId="A"` không tự được đọc A hoặc sửa source. Database query còn cần bind full scope, role/purpose check và row-level security (nếu dùng). Không ghi sensitive tenant/user identifiers thô trong shared logs.

### 13.2. Raw DTO cần giữ SQL NULL để phát hiện lỗi

~~~java
import java.time.Instant;

public record ShipmentRow(
    String shipmentId,
    Integer sourceRevision,
    String payloadFingerprint,
    String status,
    Long deliveredQty,
    String unit,
    String warehouseId,
    Instant eventAt,
    Instant ingestedAt) {
}
~~~

Các fields có thể NULL vì **raw data bản thân là đối tượng kiểm**, không phải object đã valid. Không throw ngay khi `deliveredQty=null` rồi bỏ event: cần tạo finding, cách ly và giữ raw evidence. Các trường metadata bắt buộc cho routing như tenant/source/receipt ID được parse/validate ở trusted envelope layer; thiếu chúng có thể vào technical DLQ có restricted origin evidence.

### 13.3. JDBC ánh xạ numeric NULL không thành zero

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ShipmentJdbcMapper {
    private ShipmentJdbcMapper() {}

    public static Long nullableLong(
            ResultSet rs,String column) throws SQLException {
        long value = rs.getLong(column);
        return rs.wasNull() ? null : value;
    }

    public static Integer nullableInt(
            ResultSet rs,String column) throws SQLException {
        int value = rs.getInt(column);
        return rs.wasNull() ? null : value;
    }

    public static ShipmentRow fromRow(ResultSet rs)
            throws SQLException {
        java.time.OffsetDateTime occurred =
            rs.getObject(
                "event_at",java.time.OffsetDateTime.class);
        java.time.OffsetDateTime received =
            rs.getObject(
                "ingested_at",java.time.OffsetDateTime.class);
        return new ShipmentRow(
            rs.getString("shipment_id"),
            nullableInt(rs,"source_revision"),
            rs.getString("payload_fingerprint"),
            rs.getString("status"),
            nullableLong(rs,"delivered_qty"),
            rs.getString("unit"),
            rs.getString("warehouse_id"),
            occurred == null ? null : occurred.toInstant(),
            received == null ? null : received.toInstant()
        );
    }
}
~~~

Các giá trị `getObject OffsetDateTime` được đọc một lần và có kiểm NULL. `timestamptz` trên pgJDBC có thể ánh xạ sang `OffsetDateTime` theo JDBC 4.2, nhưng driver/version cần test. Với SQL `timestamp without time zone`, không tự gán UTC cho local fields khi chưa có zone policy. `ResultSet.getLong` trả 0 cho SQL NULL: phải gọi `wasNull()` ngay sau getter, nếu không S102 bị nhận sai là qty0.

### 13.4. Finding types: outcome không lẫn blocking decision

~~~java
import java.util.Objects;

public enum DqOutcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}

public enum FindingTreatment {
    HARD_BLOCK,
    REQUIRE_EVIDENCE,
    TRACK_HISTORICAL_SLA
}

public record DqFinding(
    String ruleId,
    String reasonCode,
    DqOutcome outcome,
    FindingTreatment treatment) {

    public DqFinding {
        Objects.requireNonNull(ruleId);
        Objects.requireNonNull(reasonCode);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(treatment);
    }
}
~~~

`DqOutcome.FAIL` nói rule không đạt; `FindingTreatment` nói **cách xử lý theo policy**. Chẳng hạn S107 late luôn có historical TIMELINESS FAIL nhưng policy có thể cho phép đưa dữ liệu late đã được kiểm chứng vào current product với một approved late exception; không được xóa FAIL khỏi ledger. S107 W-C pending vẫn HOLD cho tới reference final.

### 13.5. Reference evidence là input được cấp từ trusted store

~~~java
public enum ReferenceFinality {
    COMPLETE, PENDING, MISSING
}

public record WmsExpected(
    ReferenceFinality finality,
    Long expectedQty,
    String expectedUnit,
    String referenceSnapshotId) {
}

public record WarehouseCheck(
    ReferenceFinality finality,
    boolean temporalParentMatched,
    String referenceSnapshotId) {
}
~~~

`ReferenceFinality.MISSING` biểu thị **không có reference đủ tin cậy**, khác với một reference dataset đã final và xác nhận thật sự **không có key**. Nếu muốn gán orphan FAIL, cần thêm `reference_snapshot_final=true` và exact lookup result `matched=false`. Một missing HTTP response/DB timeout phải là checker error, không được tạo `ReferenceFinality.COMPLETE` với null value.

### 13.6. Java rule engine: có findings theo nhiều chiều

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ShipmentRules {
    private ShipmentRules() {}

    public static List<DqFinding> evaluate(
            ShipmentRow row,
            boolean isExpectedKey,
            WmsExpected wms,
            WarehouseCheck warehouse,
            Instant originalDeadline) {
        Objects.requireNonNull(row);
        Objects.requireNonNull(wms);
        Objects.requireNonNull(warehouse);
        Objects.requireNonNull(originalDeadline);

        List<DqFinding> out = new ArrayList<>();
        if (!isExpectedKey) {
            out.add(fail("SOURCE_KEYSET",
                "EXTRA_UNEXPECTED_KEY"));
        }

        if (row.shipmentId() == null
                || row.shipmentId().isBlank()) {
            out.add(fail("BUSINESS_KEY",
                "MISSING_SHIPMENT_ID"));
        }
        if (row.sourceRevision() == null
                || row.sourceRevision() < 1) {
            out.add(fail("SOURCE_REVISION",
                "INVALID_SOURCE_REVISION"));
        }

        if (!"DELIVERED".equals(row.status())) {
            out.add(fail("DELIVERY_STATUS",
                "MISSING_OR_UNEXPECTED_STATUS"));
        } else if (row.deliveredQty() == null) {
            out.add(fail("QTY_REQUIRED",
                "MISSING_REQUIRED_QTY"));
        } else if (row.deliveredQty() <= 0L) {
            out.add(fail("QTY_POSITIVE",
                "INVALID_DELIVERED_QTY"));
        }

        if (wms.finality() != ReferenceFinality.COMPLETE) {
            out.add(pending("WMS_ACCURACY",
                "WMS_REFERENCE_NOT_FINAL"));
        } else if (wms.expectedQty() == null
                || wms.expectedUnit() == null) {
            out.add(pending("WMS_ACCURACY",
                "WMS_TRUTH_UNAVAILABLE"));
        } else if (row.deliveredQty() != null
                && (!wms.expectedQty().equals(row.deliveredQty())
                    || !wms.expectedUnit().equals(row.unit()))) {
            out.add(fail("WMS_ACCURACY",
                "WMS_QUANTITY_OR_UNIT_MISMATCH"));
        }

        if (warehouse.finality()
                != ReferenceFinality.COMPLETE) {
            out.add(pending("WAREHOUSE_PARENT",
                "WAREHOUSE_REFERENCE_PENDING"));
        } else if (!warehouse.temporalParentMatched()) {
            out.add(fail("WAREHOUSE_PARENT",
                "CONFIRMED_INVALID_PARENT"));
        }

        if (row.eventAt() == null || row.ingestedAt() == null) {
            out.add(fail("TIME_REQUIRED",
                "MISSING_EVENT_OR_INGEST_TIME"));
        } else if (row.ingestedAt().isAfter(originalDeadline)) {
            out.add(new DqFinding(
                "INGEST_ON_TIME",
                "LATE_AFTER_ORIGINAL_DEADLINE",
                DqOutcome.FAIL,
                FindingTreatment.TRACK_HISTORICAL_SLA));
        }
        return List.copyOf(out);
    }

    private static DqFinding fail(
            String rule,String code) {
        return new DqFinding(
            rule,code,DqOutcome.FAIL,
            FindingTreatment.HARD_BLOCK);
    }

    private static DqFinding pending(
            String rule,String code) {
        return new DqFinding(
            rule,code,DqOutcome.UNKNOWN,
            FindingTreatment.REQUIRE_EVIDENCE);
    }
}
~~~

**Giới hạn:** đây là **per-current-row** checker. Nó không thể phát hiện S105 same-revision conflicts, S108 expected-but-absent hoặc missing source B/C bằng cách duyệt rows hiện có. Những rules đó phải dùng **group-level SQL/expected registry** từ mục 4. WMS/warehouse reference ở đây giả định đã được đọc đúng snapshot/tenant/role; Java không tự chứng minh provenance.

### 13.7. Routing không được xóa các findings sau khi tổng hợp

~~~java
import java.util.List;

public final class DqRouter {
    private DqRouter() {}

    public enum Disposition {
        QUARANTINE,
        HOLD,
        ACCEPT_CANDIDATE
    }

    public static Disposition route(List<DqFinding> findings) {
        boolean hardFail = findings.stream().anyMatch(
            f -> f.outcome() == DqOutcome.FAIL
                && f.treatment()
                    == FindingTreatment.HARD_BLOCK);
        if (hardFail) {
            return Disposition.QUARANTINE;
        }
        boolean pending = findings.stream().anyMatch(
            f -> f.outcome() == DqOutcome.UNKNOWN
                || f.treatment()
                    == FindingTreatment.REQUIRE_EVIDENCE);
        if (pending) {
            return Disposition.HOLD;
        }
        return Disposition.ACCEPT_CANDIDATE;
    }
}
~~~

Với S107, historical late FAIL có treatment `TRACK_HISTORICAL_SLA`, warehouse PENDING khiến router HOLD. **Không** tự công bố READY vì `ACCEPT_CANDIDATE` chỉ là result per row; global mandatory source/rule gate còn có thể FAIL. Nếu policy xác định late is a hard release violation, đổi treatment qua approved policy version; **đừng thay outcome để che sự kiện đã trễ**.

## 14. Java 17+: deterministic identity, JDBC và safe replay plans

### 14.1. Tạo case ID bền vững, không nối chuỗi dễ nhập nhằng

Ví dụ `tenant="AB",shipment="C"` và `tenant="A",shipment="BC"` có thể tạo cùng chuỗi khi nối không dấu phân cách. Dùng **length-prefixed encoding** với đủ semantic fields rồi hash:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class StableCaseIds {
    private StableCaseIds() {}

    public static String deterministicCaseId(
            DqScope scope,
            String shipmentId,
            String caseType) {
        if (scope == null || shipmentId == null
                || shipmentId.isBlank()
                || caseType == null || caseType.isBlank()) {
            throw new IllegalArgumentException(
                "Missing semantic case identity");
        }

        try {
            ByteArrayOutputStream buffer =
                new ByteArrayOutputStream();
            try (DataOutputStream out =
                     new DataOutputStream(buffer)) {
                writePart(out,"DQ_CASE_ID_V1");
                writePart(out,scope.tenantId());
                writePart(out,scope.sourceSystem());
                writePart(out,scope.businessDate().toString());
                writePart(out,shipmentId);
                writePart(out,scope.sourceSnapshotId());
                writePart(out,scope.policyVersion());
                writePart(out,caseType);
            }
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(buffer.toByteArray());
            return "QC-" + HexFormat.of().formatHex(digest);
        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "Cannot derive deterministic case ID",e);
        }
    }

    private static void writePart(
            DataOutputStream out,String s) throws IOException {
        byte[] b = s.getBytes(StandardCharsets.UTF_8);
        out.writeInt(b.length);
        out.write(b);
    }
}
~~~

SHA-256 là collision-resistant digest, **không phải encryption hoặc anonymization**; nếu IDs dễ đoán, public case ID có thể bị enumeration bằng dictionary. Production cân nhắc HMAC với quản lý key/version hoặc random opaque ID + unique semantic DB constraint. `shipmentId=NULL` phải được xử lý qua invalid-key/physical receipt case, không giả một valid business identity.

### 14.2. JDBC reader chỉ mở đúng source scope

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.function.Consumer;
import javax.sql.DataSource;

public final class PgShipmentReader {
    private PgShipmentReader() {}

    private static final String SQL = """
        SELECT shipment_id,source_revision,payload_fingerprint,
               status,delivered_qty,unit,warehouse_id,
               event_at,ingested_at
        FROM dq_shipment_receipt
        WHERE tenant_id=?
          AND source_system=?
          AND business_date=?
        ORDER BY receipt_id
        """;

    public static long readWithinTransaction(
            DataSource source,
            DqScope scope,
            Consumer<ShipmentRow> consume)
            throws SQLException {
        Objects.requireNonNull(source);
        Objects.requireNonNull(scope);
        Objects.requireNonNull(consume);

        try (Connection c = source.getConnection()) {
            c.setReadOnly(true);
            c.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ);
            c.setAutoCommit(false);
            try {
                long rows = 0L;
                try (PreparedStatement ps = c.prepareStatement(
                         SQL,
                         ResultSet.TYPE_FORWARD_ONLY,
                         ResultSet.CONCUR_READ_ONLY)) {
                    ps.setString(1,scope.tenantId());
                    ps.setString(2,scope.sourceSystem());
                    ps.setDate(3,Date.valueOf(scope.businessDate()));
                    ps.setFetchSize(256); // pgJDBC cursor hint.
                    ps.setQueryTimeout(60);
                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            consume.accept(
                                ShipmentJdbcMapper.fromRow(rs));
                            rows = Math.addExact(rows,1L);
                        }
                    }
                }
                c.commit();
                return rows;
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

`DataSource` ở đây do caller cấu hình và authorize. `pgJDBC` cursor-based fetch thường cần transaction `autoCommit=false`, forward-only ResultSet và positive fetch size; các drivers khác có semantics/prefetch riêng. **Lưu ý nghiêm trọng:** query lab chỉ lọc scope và PostgreSQL REPEATABLE READ transaction snapshot; nó **chưa** enforce `sourceSnapshotId` bằng SQL vì fixture là một bảng raw đơn thời điểm. Production phải dùng immutable snapshot relation, source version/manifest membership, export transaction hoặc CDC log pinning phù hợp. Không hứa đã đọc SRC-S1 chỉ vì `DqScope.sourceSnapshotId()` có giá trị ấy.

### 14.3. Không làm side effects trong Consumer

Mẫu `Consumer<ShipmentRow>` nên là CPU-only validator + bounded local metrics hoặc ghi durable chunk theo giao thức bên ngoài. **Không** gọi WMS/REST và ghi external stock mỗi row trong transaction đọc dài: có thể lock/pool pressure, N+1 queries, duplicated calls sau rollback và unpredictable retry. Nếu cần reference, tải approved snapshot/perform set-based JOIN trước hoặc bounded lookup stage với provenance. Không lưu mọi row vào `ArrayList`/`HashMap` vô hạn; `setFetchSize(256)` chỉ là fetch hint, không giới hạn heap nếu consumer tự gom dữ liệu.

### 14.4. Bounded scan không bằng global DQ completeness

Method trên có thể trả `rows=11` nhưng cần mandatory independent source manifest và exact keyset check để thấy S108 missing, B/C absent. Nó cũng không tự phát hiện S105 cross-receipt conflict nếu consumer chỉ xử lý từng row. Để kiểm full stream:

~~~text
physical reader (bounded memory)
  -> per-revision aggregation (SQL or durable per-key state)
  -> expected source keyset reconciliation (SQL anti-join)
  -> reference WMS/warehouse checks on pinned snapshots
  -> finding/evaluation ledger
  -> case routing
  -> global release gate
~~~

Nếu `SQLException` xảy ra sau 8/11 rows, method rollback và throw; orchestrator ghi `CHECK_ERROR/UNKNOWN total`, không lấy 8 làm full coverage. Vi phạm chắc chắn đã thấy có thể BLOCK, nhưng exact total invalid remains UNKNOWN.

### 14.5. Replay request phải có đủ preconditions

~~~java
import java.util.Objects;

public record ReplayPreconditions(
    String repairId,
    String expectedSourceSnapshot,
    String currentSourceSnapshot,
    String approvedProcessorVersion,
    String policyVersion,
    boolean ownerApproved,
    boolean rawEvidenceAvailable,
    boolean privacyReplayPermitted,
    boolean originalCaseStillOpen,
    boolean workerLeaseValid) {

    public ReplayPreconditions {
        Objects.requireNonNull(repairId);
        Objects.requireNonNull(expectedSourceSnapshot);
        Objects.requireNonNull(currentSourceSnapshot);
        Objects.requireNonNull(approvedProcessorVersion);
        Objects.requireNonNull(policyVersion);
    }
}

public enum ReplayDecision {
    READY_TO_QUEUE,
    STALE_SOURCE_SNAPSHOT,
    APPROVAL_REQUIRED,
    EVIDENCE_OR_PERMISSION_MISSING,
    STATE_OR_LEASE_CONFLICT
}

public final class ReplayPreflight {
    private ReplayPreflight() {}

    public static ReplayDecision decide(ReplayPreconditions p) {
        if (!p.expectedSourceSnapshot()
                .equals(p.currentSourceSnapshot())) {
            return ReplayDecision.STALE_SOURCE_SNAPSHOT;
        }
        if (!p.ownerApproved()) {
            return ReplayDecision.APPROVAL_REQUIRED;
        }
        if (!p.rawEvidenceAvailable()
                || !p.privacyReplayPermitted()) {
            return ReplayDecision.EVIDENCE_OR_PERMISSION_MISSING;
        }
        if (!p.originalCaseStillOpen()
                || !p.workerLeaseValid()) {
            return ReplayDecision.STATE_OR_LEASE_CONFLICT;
        }
        return ReplayDecision.READY_TO_QUEUE;
    }
}
~~~

Đây là **pure decision helper**, không thay trusted server-side authentication, signed approval/evidence validation, DB CAS lock hay replay execution. Fields boolean phải do hệ tin cậy xác nhận, **không** lấy từ HTTP client tự khai. `READY_TO_QUEUE` chỉ cho phép tạo durable replay request theo transaction/outbox, không cho publish ngay.

### 14.6. Không dùng internal retry làm business operation mới

Một người nhấn replay cho S105 ba lần, server có thể nhận 3 HTTP calls nhưng phải dùng **một approved request identity** nếu payload/scope/version giống nhau. Nếu replay purpose khác, vẫn phải có idempotency và source business effect ledger riêng. Đừng dùng `UUID.randomUUID()` làm stock adjustment operation ID mỗi attempt: nó cho phép cùng shipment bị xử lý ba lần như ba giao hàng hợp lệ.

## 15. Thực hành correction ở SRC-S2 mà không sửa SRC-S1

### 15.1. Snapshot membership phải rõ trước khi append

Vì bảng `dq_shipment_receipt` dùng cho fixture SRC-S1 **không có column snapshot ID**, trước khi nạp correction hãy tạo membership giữ nguyên bộ receipts ban đầu:

~~~sql
CREATE TEMP TABLE dq_snapshot_receipt (
  source_snapshot_id TEXT NOT NULL,
  receipt_id BIGINT NOT NULL
    REFERENCES dq_shipment_receipt(receipt_id),
  PRIMARY KEY(source_snapshot_id,receipt_id)
);

INSERT INTO dq_snapshot_receipt
SELECT 'SRC-S1',receipt_id
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08';
~~~

Query dùng `JOIN dq_snapshot_receipt ON source_snapshot_id='SRC-S1'` sẽ giữ nguyên membership của S1 nếu bảng raw sau đó append rows mới. Nhưng **membership chỉ giải quyết row set**, không tự chứng minh source manifest finality hay truth của reference; phải có manifest/source snapshot attestation riêng. Không xóa hoặc update old raw S1 để làm sửa.

### 15.2. Approved correction proposals cho new source revisions

Để minh họa nguồn đã xác thực, giả định domain owner phê duyệt:

~~~text
S102 r2 delivered_qty=2, W-A
S103 r2 delivered_qty=2, W-A
S104 r2 delivered_qty=4, W-B
S105 r2 delivered_qty=4, W-B
  plus explicit authorized supersession of conflicted r1
S108 r1 delivered_qty=2, W-C
  producer sends previously missing expected ID late
S107 W-C reference moves PENDING -> COMPLETE at WH-R2
S109 remains out-of-scope raw evidence, not accepted
~~~

S105 r2 **không tự xóa** source r1 conflict. Cần source owner decision và ledger ghi tại sao r2 là authorized correction/supersession. S108 correction/late arrival phải có original source manifest relation; không tự bịa một event chỉ vì được expected.

### 15.3. Tạo proposed serving target riêng, không phải raw evidence

~~~sql
-- Synthetic target để người học chạy quality checks;
-- KHÔNG phải bằng chứng producer đã publish SRC-S2.
CREATE TEMP TABLE dq_candidate_s2 (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  source_revision INT NOT NULL,
  delivered_qty BIGINT NOT NULL,
  unit TEXT NOT NULL,
  warehouse_id TEXT NOT NULL,
  candidate_snapshot_id TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,
    candidate_snapshot_id,shipment_id
  )
);

INSERT INTO dq_candidate_s2 VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','S101',1,1,'PCS','W-A','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S102',2,2,'PCS','W-A','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S103',2,2,'PCS','W-A','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S104',2,4,'PCS','W-B','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S105',2,4,'PCS','W-B','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S106',2,3,'PCS','W-B','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S107',1,3,'PCS','W-C','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S108',1,2,'PCS','W-C','CAND-S2');
~~~

**Quan trọng:** bảng `dq_candidate_s2` chỉ là **expected target/what-if**. Nó chưa được sinh từ approved source events và không thay missing source manifest/replay evidence. Nếu hệ thống cho phép người vận hành tự nhập expected rows vào target rồi quality check, keyset có thể xanh giả dù producer chưa gửi event. Production phải gắn mỗi target row vào authorized source revision/repair_id, input snapshot/receipt/CDC coordinate, và verify full source-to-output provenance.

### 15.4. Reference snapshot mới cho W-C

~~~sql
INSERT INTO dq_warehouse_reference VALUES
 ('A','W-A','WH-R2','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-B','WH-R2','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-C','WH-R2','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01');
~~~

Nếu warehouse registry thực chưa final thì **không được tự insert COMPLETE** như trên. Đây là simulation “source owner đã xác minh WH-R2”. `WH-R1` vẫn giữ W-C PENDING và kết quả historical S1 không bị ghi đè.

### 15.5. Chạy exact set diff trên proposed target

~~~sql
WITH expected AS (
  SELECT shipment_id
  FROM dq_expected_shipment
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND source_snapshot_id='SRC-S1'
),
candidate AS (
  SELECT shipment_id
  FROM dq_candidate_s2
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND candidate_snapshot_id='CAND-S2'
),
missing AS (
  SELECT * FROM expected EXCEPT SELECT * FROM candidate
),
extra AS (
  SELECT * FROM candidate EXCEPT SELECT * FROM expected
)
SELECT 'MISSING' AS reason,shipment_id FROM missing
UNION ALL
SELECT 'EXTRA',shipment_id FROM extra;
~~~

Kỳ vọng **0 result rows** trong *target fixture*. Tuy nhiên expected set đang tham chiếu SRC-S1; production phải chứng minh source corrected snapshot `SRC-S2` có authoritative manifest tương thích hoặc changed membership được duyệt. Zero set difference của một **bảng do ta tự viết VALUES** không đủ để publish nếu source replay, conflict resolution và expected rule coverage vẫn thiếu.

### 15.6. Verify WMS và warehouse reference trên target

~~~sql
SELECT c.shipment_id,c.delivered_qty,w.wms_qty,
       CASE
         WHEN w.shipment_id IS NULL THEN 'MISSING_WMS_TRUTH'
         WHEN c.delivered_qty
              IS DISTINCT FROM w.wms_qty
           OR c.unit IS DISTINCT FROM w.unit
           THEN 'WMS_MISMATCH'
         WHEN wh.warehouse_id IS NULL
           THEN 'MISSING_WAREHOUSE'
         WHEN wh.reference_state <> 'COMPLETE'
           THEN 'PENDING_WAREHOUSE'
         WHEN c.business_date < wh.valid_from
           OR c.business_date >= wh.valid_to
           THEN 'INVALID_WAREHOUSE_EFFECTIVE_DATE'
         ELSE 'PASS_CANDIDATE_VALUES'
       END AS check_stage
FROM dq_candidate_s2 AS c
LEFT JOIN dq_wms_truth AS w
  ON w.tenant_id=c.tenant_id
 AND w.source_system=c.source_system
 AND w.business_date=c.business_date
 AND w.shipment_id=c.shipment_id
 AND w.ref_snapshot_id='WMS-R1'
LEFT JOIN dq_warehouse_reference AS wh
  ON wh.tenant_id=c.tenant_id
 AND wh.warehouse_id=c.warehouse_id
 AND wh.reference_snapshot_id='WH-R2'
WHERE c.candidate_snapshot_id='CAND-S2'
ORDER BY c.shipment_id;
~~~

Kỳ vọng 8 rows `PASS_CANDIDATE_VALUES` theo **giả định** WMS-R1 và WH-R2 authoritative. Đây là rule về candidate values, không thay đầy đủ privacy, timeliness, source corrections/manifest và replay tests. Đặc biệt S107 và S108 vẫn trễ original deadline hoặc xuất hiện sau thời điểm kiểm historical.

### 15.7. Historical timeline không được sửa

~~~text
original business date          = 2026-12-08
original readiness deadline     = 2026-12-09T08:00+07
S107 ingested in S1             = 2026-12-09T10:00+07
S107 historical late            = 7200 seconds
S108 absent at deadline         = historical missing/late
S2 target may be value-correct  = TRUE after verified replay
S1 historical on-time           = FALSE
~~~

Nếu business owner cho phép late current correction với một time-limited waiver, record `APPROVED_LATE_EXCEPTION` ở policy/incident ledger, không cập nhật historical `late_count=0`. Một target có đủ key sau backfill không làm producer ban đầu giao đúng hạn.

### 15.8. Đối soát source raw extra S109 vẫn cần xử lý

S109 còn ở raw S1 A nhưng không thuộc expected source A. Không silently drop evidence hoặc “rename” tenant A thành B khi chưa có authorization. Source owner có thể xác minh misrouting, tạo authoritative source change/partition mapping và error ledger. Nếu release gate yêu cầu input raw exact equality, **S109 unresolved tiếp tục BLOCK** dù `dq_candidate_s2` tự cho exact expected keyset. Đây là bài học phân biệt **proposed serving target** với **verified source-to-output reconciliation**.

## 16. Mandatory rule registry: checker không chạy cũng là lỗ hổng

### 16.1. Expected rule instances phải tồn tại độc lập với results

Một job có thể chạy 5 rules thành công và bỏ hẳn 3 rules critical. Nếu chỉ tính `SUM(pass)/COUNT(existing_results)`, dashboard có thể báo “100% PASS” trong khi **điều bắt buộc chưa được đo**. Tạo registry of expected `(tenant,source,business_day,rule,rule_version)` từ policy, không từ observed findings.

~~~sql
CREATE TEMP TABLE dq_required_rule (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    rule_id,rule_version
  )
);

INSERT INTO dq_required_rule VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','QTY_VALIDITY',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','WMS_ACCURACY',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','REVISION_UNIQUE',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','WAREHOUSE_PARENT',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','INGEST_TIMELINESS',1,TRUE),
 ('B','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,TRUE),
 ('C','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,TRUE);
~~~

Registry này có **8 mandatory instances**. Trong production, mỗi rule còn phải lưu applicability, eligibility grain, severity/criticality, threshold, owner, policy version, reference finality và source expected manifest. Nếu có rule không áp dụng theo policy, phải có `NOT_APPLICABLE` verified, không xóa nó khỏi expected registry để làm percentage đẹp.

### 16.2. Evaluation result có nullable counts và state rõ

~~~sql
CREATE TEMP TABLE dq_rule_result (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  source_snapshot_id TEXT,
  reference_snapshot_id TEXT,
  policy_version TEXT NOT NULL,
  measurement_state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  eligible_business_keys BIGINT,
  invalid_business_keys BIGINT,
  evidence_ref TEXT NOT NULL,
  checked_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    rule_id,rule_version
  ),
  CHECK (
    eligible_business_keys IS NULL
    OR eligible_business_keys >= 0
  ),
  CHECK (
    invalid_business_keys IS NULL
    OR invalid_business_keys >= 0
  ),
  CHECK (
    measurement_state <> 'COMPLETE'
    OR (
      eligible_business_keys IS NOT NULL
      AND invalid_business_keys IS NOT NULL
      AND invalid_business_keys <= eligible_business_keys
    )
  )
);
~~~

Ở production, bảng current accepted evaluation nên có `evaluation_id/input_snapshot_id/policy_version` trong semantic primary key hoặc separate immutable attempts + approved pointer. Demo một-row-per-rule chưa phù hợp giữ nhiều historical versions cùng lúc; dùng TEMP lab đơn giản để minh họa **expected-left comparison**.

### 16.3. Nạp result đã biết và cố ý để thiếu

~~~sql
INSERT INTO dq_rule_result VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',8,1,
  'secure:keyset-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','QTY_VALIDITY',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',6,2,
  'secure:qty-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','WMS_ACCURACY',1,
  'SRC-S1','WMS-R1','DQ-P1','COMPLETE','FAIL',6,3,
  'secure:wms-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','REVISION_UNIQUE',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',8,1,
  'secure:revision-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','WAREHOUSE_PARENT',1,
  'SRC-S1','WH-R1','DQ-P1','PENDING','UNKNOWN',NULL,NULL,
  'secure:warehouse-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','INGEST_TIMELINESS',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',7,1,
  'secure:timeliness-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('B','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,
  NULL,NULL,'DQ-P1','PENDING','UNKNOWN',NULL,NULL,
  'secure:source-B-pending',TIMESTAMPTZ '2026-12-09 11:10+07');
~~~

`SOURCE_KEYSET invalid_business_keys=1` ở A đếm **missing expected S108** theo expected denominator8; extra S109 được lưu **riêng** trong source-extra finding/case, không lén cộng ngoài eligibility vào numerator. `QTY_VALIDITY` tính 6 current nonconflicted expected IDs (loại S105 conflict và S109 extra), S102/S103 invalid. `WMS_ACCURACY` trong lab quy định missing/negative amount cũng là **nonmatching usable quantity** nên count3 S102/S103/S104; quy tắc khác có thể dùng NOT_EVALUABLE cho invalid field, phải versioned rõ. `INGEST_TIMELINESS` đếm 7 observed expected business IDs, invalid1 S107; S108 missing bị SOURCE_KEYSET báo riêng. S105 timeliness có thể đo từ physical receipts dù không được đưa vào usable current candidate.

### 16.4. Expected-left query cho mọi required rule

~~~sql
SELECT e.tenant_id,e.source_system,e.business_date,
       e.rule_id,e.rule_version,
       COALESCE(r.measurement_state,'MISSING_RESULT')
         AS measurement_state,
       COALESCE(r.outcome,'UNKNOWN') AS outcome,
       r.eligible_business_keys,
       r.invalid_business_keys,
       r.source_snapshot_id,r.reference_snapshot_id
FROM dq_required_rule AS e
LEFT JOIN dq_rule_result AS r
  ON r.tenant_id=e.tenant_id
 AND r.source_system=e.source_system
 AND r.business_date=e.business_date
 AND r.rule_id=e.rule_id
 AND r.rule_version=e.rule_version
WHERE e.required
ORDER BY e.tenant_id,e.rule_id;
~~~

Kỳ vọng:

~~~text
8 mandatory instances
7 stored results
5 COMPLETE results (A: keyset, quantity, WMS,
                    revision, timeliness)
2 PENDING results (A: warehouse, B: source keyset)
1 MISSING_RESULT (C: source keyset)
5 COMPLETE/FAIL results
mandatory completion coverage = 5/8 = 62.5%
~~~

Không dùng `7/8=87,5%` làm mandatory **completion** vì hai results `PENDING` chưa hoàn thành. Không dùng `invalid_business_keys=NULL` thành 0 cho warehouse/B/C. Java `getLong` trên SQL NULL phải dùng `wasNull`; nếu không một checker chưa chạy dễ thành “0 invalid”.

### 16.5. Summary gate bằng SQL

~~~sql
WITH required_states AS (
  SELECT
    COALESCE(r.measurement_state,'MISSING_RESULT') AS state,
    COALESCE(r.outcome,'UNKNOWN') AS outcome
  FROM dq_required_rule AS e
  LEFT JOIN dq_rule_result AS r
    ON r.tenant_id=e.tenant_id
   AND r.source_system=e.source_system
   AND r.business_date=e.business_date
   AND r.rule_id=e.rule_id
   AND r.rule_version=e.rule_version
  WHERE e.required
)
SELECT COUNT(*) AS required_count,
       COUNT(*) FILTER (
         WHERE state='COMPLETE'
       ) AS complete_count,
       COUNT(*) FILTER (
         WHERE state='PENDING'
       ) AS pending_count,
       COUNT(*) FILTER (
         WHERE state='MISSING_RESULT'
       ) AS missing_result_count,
       COUNT(*) FILTER (
         WHERE state='COMPLETE' AND outcome='FAIL'
       ) AS confirmed_failed_rules,
       CASE
         WHEN COUNT(*) FILTER (
           WHERE state='COMPLETE' AND outcome='FAIL'
         ) > 0 THEN 'BLOCKED_CONFIRMED_DEFECT'
         WHEN COUNT(*) FILTER (
           WHERE state <> 'COMPLETE'
         ) > 0 THEN 'HOLD_INCOMPLETE_EVIDENCE'
         WHEN COUNT(*) FILTER (
           WHERE outcome <> 'PASS'
         ) > 0 THEN 'HOLD_NON_PASS_RESULTS'
         ELSE 'RULE_RESULTS_ONLY_READY_FOR_OTHER_GATES'
       END AS rule_gate
FROM required_states;
~~~

Kỳ vọng `BLOCKED_CONFIRMED_DEFECT` và đồng thời 3 chưa-complete checks. **Không** hiểu rule gate ở đây là toàn bộ release gate: còn phải xác minh source keyset membership, confirmed extra handling, source/reference versions, approved conflict resolution, privacy và candidate provenance. Nếu expected rule registry rỗng, cần explicit error; một SQL aggregate `COUNT(*)=0` không được mặc nhiên là “no rules needed”.

### 16.6. Source manifest finality vẫn là gate riêng

Registry hiện có required scope A/B/C. B và C chưa có authority final; một producer chỉ sửa A không làm global product READY nếu B/C còn bắt buộc. Khi source manifests final expected0, cần distinguish confirmed empty scope, không dùng `0/0 =100%`. Nếu source operator xóa B/C khỏi required registry để làm gate xanh, phải có approved scope/policy change with audit; không silently narrow population.

## 17. Gate phát hành: verified candidate khác READY/RELEASED

### 17.1. Bốn cấp bằng chứng phải cùng đúng

| Cấp | Đối tượng | Điều cần xác minh |
| --- | --- | --- |
| **Intake completeness** | Required source scopes/raw receipts. | Manifest final, expected raw keyset, no unresolved gap/extra. |
| **Data quality** | Rules trên logical business IDs. | All mandatory evaluations COMPLETE và approved outcomes/exceptions. |
| **Candidate provenance** | New corrected serving snapshot. | Mỗi row trace về authorized raw/correction, source/ref/policy versions. |
| **Release authorization** | Consumer-visible product version. | Privacy, impact owner, rollback, SLA history, communication. |

Không cho `CAND-S2 exact expected keys` thay `SRC-S2 producer proof`. Nếu chỉ chạy SQL trên bảng target được tự tay gõ, ta đã kiểm bảng gõ chứa tám IDs, chưa kiểm producer thực phát đủ tám authorized shipments.

### 17.2. Java 17+: so expected rule instances, không chỉ counts

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public enum EvaluationState {
    COMPLETE, PENDING, CHECK_ERROR, MISSING_RESULT
}

public record MandatoryResult(
        EvaluationState state,
        DqOutcome outcome,
        String inputSnapshotId,
        String policyVersion) {

    public MandatoryResult {
        Objects.requireNonNull(state);
        Objects.requireNonNull(outcome);
    }
}

public record ReleaseEvidence(
        Set<String> expectedRuleInstanceIds,
        Map<String,MandatoryResult> actualResults,
        Set<String> authorizedWaivedRuleIds,
        boolean requiredSourceManifestsFinal,
        boolean sourceInputKeysetsReconciled,
        boolean candidateKeysetsReconciled,
        boolean sourceCorrectionProvenanceValid,
        boolean referenceSnapshotsFinal,
        boolean snapshotsAndPoliciesMatch,
        boolean noUnresolvedCriticalSourceConflicts,
        boolean privacyChecksPassed,
        boolean ownerApprovalAvailable) {

    public ReleaseEvidence {
        expectedRuleInstanceIds =
            Set.copyOf(expectedRuleInstanceIds);
        actualResults = Map.copyOf(actualResults);
        authorizedWaivedRuleIds =
            Set.copyOf(authorizedWaivedRuleIds);
    }
}
~~~

`expectedRuleInstanceIds` phải chứa tenant/source/business period/rule/version/input snapshot, không chỉ `WMS_ACCURACY`. `authorizedWaivedRuleIds` đến từ trusted, time-limited, scoped waiver ledger; không phải client input, và một số critical rules không thể waiver theo compliance policy.

### 17.3. Gate có thứ tự quyết định rõ

~~~java
public enum ReleaseDecision {
    BLOCK_CONFIRMED_FAILURE,
    HOLD_INCOMPLETE_EVIDENCE,
    READY_FOR_OWNER_RELEASE_APPROVAL
}

public final class GlobalReleaseGate {
    private GlobalReleaseGate() {}

    public static ReleaseDecision evaluate(ReleaseEvidence e) {
        if (e.expectedRuleInstanceIds().isEmpty()) {
            return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
        }
        for (var entry : e.actualResults().entrySet()) {
            if (entry.getValue().state()
                    == EvaluationState.COMPLETE
                && entry.getValue().outcome()
                    == DqOutcome.FAIL
                && !e.authorizedWaivedRuleIds()
                    .contains(entry.getKey())) {
                return ReleaseDecision.BLOCK_CONFIRMED_FAILURE;
            }
        }
        if (!e.actualResults().keySet()
                .equals(e.expectedRuleInstanceIds())) {
            return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
        }
        if (!e.requiredSourceManifestsFinal()
                || !e.sourceInputKeysetsReconciled()
                || !e.candidateKeysetsReconciled()
                || !e.sourceCorrectionProvenanceValid()
                || !e.referenceSnapshotsFinal()
                || !e.snapshotsAndPoliciesMatch()
                || !e.noUnresolvedCriticalSourceConflicts()
                || !e.privacyChecksPassed()
                || !e.ownerApprovalAvailable()) {
            return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
        }
        for (var entry : e.actualResults().entrySet()) {
            MandatoryResult r = entry.getValue();
            if (r.state() != EvaluationState.COMPLETE
                    || (r.outcome() != DqOutcome.PASS
                        && !(r.outcome() == DqOutcome.FAIL
                            && e.authorizedWaivedRuleIds()
                                .contains(entry.getKey())))) {
                return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
            }
        }
        return ReleaseDecision.READY_FOR_OWNER_RELEASE_APPROVAL;
    }
}
~~~

**Giới hạn/rủi ro:** gate minh họa dùng flags do trusted orchestration cung cấp; code không tự đọc authoritative manifests, kiểm waiver expiry/approval, hoặc kiểm mỗi `MandatoryResult.inputSnapshotId/policyVersion` khớp candidate. Production cần enforce expected rule version/snapshot equality, no duplicate results, non-waivable critical rules, scoped waivers và source-to-output evidence. Nếu bỏ checks, các flags có thể forged; `READY_FOR_OWNER_RELEASE_APPROVAL` cũng chưa tự publish.

### 17.4. Waiver giữ nguyên kết quả lịch sử

S107 có `INGEST_TIMELINESS FAIL` ở S1. Một business owner có thể cho dùng dữ liệu trễ đã được verified ở current product theo approved exception, nhưng waiver cần:

~~~text
waiver ID and approved rule/version
tenant/source/business window and source snapshot
reason, impact, owner and auth evidence
effective/expiry dates, risk acceptance
review, revocation, rollback conditions
historical finding preserved = TRUE
~~~

Waiver không được cho user thường bỏ qua privacy access, corrupted source identity hoặc duplicate stock effect nếu policy cấm. Báo cáo historical SLA tiếp tục ghi late, không trừ sự kiện trễ khỏi denominator.

### 17.5. Versioned candidate promotion

~~~text
data_product = shipment_daily_verified
currently_published = PUB-S0
candidate = CAND-S2
gate_evaluation = EVAL-S2
required_source_evidence = approved
owner_release_approval = signed

atomic CAS pointer: PUB-S0 -> PUB-S2
same transaction: audit + notification outbox
retain old published version, reason and rollback ref
~~~

Nếu concurrent pipeline đã publish PUB-S3, compare-and-set từ PUB-S0 phải fail; không overwrite newer authorized version. Promotion data product **không** thực hiện lại warehouse stock movement. Notification fail sau pointer commit → retry outbox idempotently, không republish external effects.

### 17.6. Rollback không biến bad snapshot thành healthy

Đưa consumer về last-known-good chỉ có ý nghĩa nếu snapshot đó thực sự tương thích business contract và đủ source expected keys ở thời điểm dùng. Nếu snapshot cũ thiếu events, phải gắn degraded/provisional, không tự báo PASS. Rollback không đảo nguồn correction hoặc external WMS effects; cần riêng compensating action và audit.

## 18. Giám sát quarantine, repair và replay

### 18.1. SLI theo tầng với grain rõ

| Metric | Định nghĩa/mẫu số | Không được hiểu thành |
| --- | --- | --- |
| `raw_physical_receipts` | Broker deliveries theo source/period. | Số business shipments. |
| `source_expected_key_coverage` | Observed distinct expected IDs / expected IDs. | Usable verified data coverage. |
| `source_manifest_coverage` | Final source manifests / required scopes. | 0 observed = complete. |
| `mandatory_check_coverage` | COMPLETE rule instances / required instances. | 7 stored results / 8 required là 87,5% complete. |
| `quarantine_business_key_rate` | Distinct quarantined eligible IDs / expected eligible IDs. | Physical receipt failure rate. |
| `quarantine_entry_rate` | New confirmed logical cases per cohort/time. | Số errors thực giảm nếu rate giảm. |
| `quarantine_backlog_age` | Age active cases theo severity/owner. | Chỉ dwell của cases đã closed. |
| `pending_reference_age` | Cases đợi authoritative reference finality. | Confirmed orphan. |
| `source_gap_count` | Missing expected keys sau manifest final. | Row count với NULL required. |
| `same_revision_conflict_count` | Distinct IDs cùng revision khác canonical fingerprint. | Double external effects. |
| `replay_verified_rate` | Replays verified / eligible requests. | HTTP 200 success. |
| `replay_attempts_per_request` | Attempts của cùng stable replay ID. | Số correction operations mới. |
| `outbox_delivery_lag` | ACK − durable creation, theo event type. | Business effect exactly once. |
| `checker_error_rate` | Execution CHECK_ERROR / checker attempts. | Confirmed bad records. |
| `source_to_usable_lag` | Verified ready instant vs business deadline. | Chỉ ingest latency. |
| `post_fix_recurrence_rate` | Same verified causal defect sau fix / eligible cohort. | Ticket reopens về historical records. |
| `privacy_replay_block_count` | Block vì erasure/retention/permission. | Retryable outage. |

Tất cả metrics phải phân loại tenant/source/asset/policy/rule/cohort và measurement state, nhưng giới hạn high-cardinality labels. Không đặt raw shipment ID, email hoặc invoice ref vào metrics tags công khai.

### 18.2. SQL backlog query không nhân case theo receipts

~~~sql
SELECT state,
       COUNT(*) AS distinct_cases,
       MIN(created_at) AS oldest_created_at,
       MAX(last_transition_at) AS newest_change_at
FROM dq_quarantine_case
GROUP BY state
ORDER BY state;
~~~

Nếu **đã chạy ví dụ CAS** mục 10.4: QUARANTINED4 (S102/S103/S104/S109), REPAIR_PROPOSED1 (S105), PENDING_EVIDENCE1 (S107), SOURCE_GAP_BLOCKED1 (S108). Nếu chưa chạy CAS, QUARANTINED5 và không có REPAIR_PROPOSED. Một lab có stateful SQL phải nêu rõ bước nào đã chạy; không khẳng định hai kết quả đồng thời.

### 18.3. Đóng case không được điều khiển chỉ bằng TTL

Một S105 critical pending 14 ngày cần escalation, audit, retention handling và owner RCA; không tự RELEASE để giảm backlog. Có thể xóa raw theo retention/erasure policy nhưng vẫn giữ restricted suppression/audit metadata phù hợp để ngăn replay trái phép. Dwell p95 của closed cases có survivorship bias; phải hiển thị cả active backlog age/overdue severity.

### 18.4. Replay success cao chưa chắc đã sửa nguồn

~~~text
case detected -> repair proposal -> approved correction
-> source correction observed -> replay verified
-> source/candidate keysets reconciled
-> all mandatory rules COMPLETE
-> consumer-ready snapshot published
-> no recurrence across agreed observation window
~~~

Nếu replay liên tục thành công nhưng producer vẫn emit S104 quantity5 mỗi ngày, tổ chức chỉ **chữa triệu chứng**. Đo source validation, WMS accuracy mismatches, revision conflict rate và recurrence sau producer rollout; tách ra khỏi metrics operational throughput.

### 18.5. Alert storm cần dedupe nhưng không mất severity

Một missing source batch có thể tạo hàng chục nghìn per-key alerts. Gộp thành canonical source incident khi cùng causal signature, nhưng giữ distinct affected business IDs, source scopes và owner. Khi đã acknowledged, giới hạn duplicate notifications; không mute một new critical privacy/uniqueness rule chỉ vì xảy ra ở cùng source.

## 19. Security, privacy và governance cho luồng cách ly

### 19.1. Quarantine có thể chứa dữ liệu nhạy cảm hơn output

Curated product có thể đã mask customer IDs, còn raw quarantine có full payload không hợp lệ hoặc nhầm tenant. Do đó **DLQ không được mặc định công khai cho mọi engineer**. Thiết kế cần:

- Mã hóa raw evidence store và key management, separation of duties.
- Role/attribute-based access theo tenant/source/purpose, audit khi truy cập.
- Opaque `case_id/evidence_ref` trên dashboards, chỉ hiện safe reason codes.
- Retention khác nhau cho raw, audit, incident metadata và business effects.
- Legal hold/erasure requests, suppression tombstones và backup handling.
- Authentication, replay approval, idempotency và per-case rate limits.
- Data residency khi DLQ broker/region khác source.
- Payload size/schema/malware validation cho malformed events trước khi render.

SHA-256 của một email hay shipment ID dễ đoán là **pseudonym**, không mặc nhiên anonymous. Muốn chống enumeration nên dùng HMAC/keyed tokenization với rotation/ACL, nhưng vẫn cần quy định truy cập đúng vì có thể re-identify qua metadata.

### 19.2. Least privilege theo vai trò

| Vai trò | Được phép | Không tự được phép |
| --- | --- | --- |
| Ingestion worker | Ghi immutable receipts, ack offset sau durable commit. | Rewrite raw source history. |
| DQ checker | Đọc scoped source/ref, ghi findings/evaluations. | Approve source correction. |
| Data steward | Review findings/impact, đề xuất repair. | Bypass domain owner cho critical change. |
| Source owner | Xác minh business truth và authorized revision. | Bỏ qua privacy/legal hold. |
| Replay controller | Validate approved repair, queue idempotent request, fence workers. | Tạo external stock effect tùy ý. |
| Release authority | Promote verified immutable candidate. | Chuyển CHECK_ERROR thành PASS. |
| Consumer/analyst | Xem status/output theo quyền. | Đọc raw quarantine PII trái purpose. |

Khi dữ liệu có tác động tồn kho/tài chính, nên có review độc lập giữa người sửa và người cho phép release. Automation giảm công việc lặp lại, không thay accountability.

### 19.3. Replay API là bề mặt tấn công

Một API `POST /cases/{id}/replay` không tự được phép chỉ vì caller biết ID:

~~~text
authenticate caller and authorize tenant/source/purpose
load case state and state_version from trusted ledger
verify approved source repair and authority
check input/policy/ref snapshots and erasure/retention flags
derive stable replay request ID on server
enforce per-case concurrency and retry budget
persist durable request and outbox in one transaction
return opaque scoped request reference
~~~

Không nhận arbitrary SQL/raw payload URL/redirect từ client làm source truth. Với remote evidence pointers phải phòng SSRF, enforce allowlist/signed access, kiểm size và privacy. Không lộ sự tồn tại case tenant khác trong error responses.

### 19.4. Erasure/retention có thể cấm replay

Nếu raw evidence đã được xóa theo chính sách hợp lệ, replay controller phải trả `PRIVACY_REPLAY_PROHIBITED` hoặc state tương đương. Không restore raw từ dead-letter backup trái policy. Suppression marker chỉ lưu metadata được phép để ngăn xử lý lại. Một gap case có thể giải quyết bằng documented non-replayable exception, không tự fabricate event.

### 19.5. Audit khác raw business data

Audit ghi actor, action, signed decision ref, version, timestamp, scope và outcome. Nếu stack trace chứa SQL bind values/PII, không copy vào audit stream nhiều người xem. Chỉ log reason code và protected diagnostic ref; chi tiết ở restricted incident store theo retention.

## 20. Failure injection: kiểm hệ thống vẫn đúng khi hỏng

### 20.1. Một ca test cần expected postconditions

~~~text
injection point / fault type
input source/reference/policy snapshots
expected durable receipts and cases
expected source offset and checkpoint state
expected user-visible release decision
expected retry budget and attempt counts
expected external side effects and audit
expected security and retention behavior
~~~

Không chỉ test “service không crash”. Nếu test bị skip vì source unavailable/quyền thiếu, mark `NOT_EXECUTED` và mandatory test coverage incomplete, không “0 failures → PASS”.

### 20.2. Ack broker trước database commit

**Sai:** ack Kafka offset, sau đó insert raw/findings, rồi commit. Tiêm kill giữa ack và DB commit: Kafka coi message đã xử lý, database có thể không có receipt hoặc finding; về sau manifest có thể phát hiện gap nhưng broker retention có thể đã hết. **Đúng:** durable intake/case/outbox commit trước ack, với dedupe khi offset bị redeliver.

### 20.3. Crash sau DB commit nhưng trước broker ack

Kafka gửi lại cùng physical coordinate; database unique constraint và case semantic identity phải ngăn nhân đôi. Kiểm digest của record đã tồn tại; cùng coordinate nhưng bytes khác là integrity alert. Nếu dùng random UUID mới cho mọi attempt, replay có thể tạo nhiều cases/stock effects không hợp lệ.

### 20.4. SQL timeout giữa scan

Checker thấy S102/S103 violations rồi mất DB ở receipt6: ghi confirmed findings đã durable (nếu transaction strategy cho phép) nhưng **invalid_total UNKNOWN**; execution attempt CHECK_ERROR. Không lấy `2/6` làm tỷ lệ của all expected8; không publish. Retry đúng snapshot và idempotent finding keys.

### 20.5. Reference WMS outage

Khi WMS-R1 final và matching truth có sẵn, S104 quantity5 vs4 là accuracy FAIL. Nếu WMS query timeout trước khi nhận truth, không bịa expected0 rồi gọi mismatch; đó là CHECK_ERROR/UNKNOWN. WH-R1 W-C PENDING khiến S107 parent UNKNOWN, không xác nhận orphan trước khi final.

### 20.6. Stale worker và hai approvals cùng lúc

Worker A có lease generation4 cho Q-S105; A timeout, B nhận generation5. Sau đó A thức lại cố ghi `REPLAY_COMPLETE`. Fencing phải reject A. Hai approvers cùng thao tác case version0; CAS bảo đảm chỉ một transition/version có thể được commit, người còn lại phải review latest state/evidence.

### 20.7. Reference thay đổi ngay trước publish

Candidate dựa WMS-R1 nhưng rule policy mới yêu cầu WMS-R2. Không dùng prior PASS R1 để publish theo R2; pin approved ref snapshot hoặc invalidate/re-run affected checks. Tương tự source correction SRC-S2 xuất hiện khi scanner vẫn dùng SRC-S1, không trộn outputs hai populations trong một evaluation ID.

### 20.8. External effect commit không rõ

Replay controller gọi WMS stock adjustment, network mất trước response. Không biết WMS commit chưa → **không** gửi lại với operation ID mới. Truy provider operation ledger/status theo stable business effect ID; retry cùng key nếu WMS idempotent hoặc thực hiện reconciliation/compensation được owner duyệt.

### 20.9. Dashboard vẫn dùng old cache

PUB-S2 đã verified nhưng dashboard cache vẫn trỏ PUB-S0: user thấy S108 missing. Release cần versioned pointer, cache invalidation, notification và consumer revalidation. Không replay nguồn thêm lần nữa chỉ vì notification outbox fail; retry message idempotently.

### 20.10. Raw đã bị xóa theo privacy retention

Replay job thấy evidence ref suppressed: trả permanent policy failure/approved alternative, không lấy raw từ backup bị cấm hoặc fabricate default. Count trong replay failure/policy metrics, không xếp vào retryable outage để tạo vô hạn attempts.

## 21. RCA và cải tiến nguồn sau khi cách ly

### 21.1. Cách ly giảm tác động; RCA loại bỏ nguyên nhân

| Case | Nguyên nhân **cần chứng minh** | Correction | Preventive control |
| --- | --- | --- | --- |
| S102 NULL | Source mapping/import bỏ required field. | Authorized r2 qty2. | Server-side required-field invariant, contract test. |
| S103 negative | Return sign hoặc quantity mapping sai. | r2 qty2 sau RCA. | Status-specific qty validation, return semantics. |
| S104 WMS mismatch | Source mapping hoặc reference snapshot sai. | Reconcile truth rồi sửa bên đúng. | Independent WMS-to-source reconciliation. |
| S105 conflict | Hai producer updates tranh revision không fencing. | Owner-approved r2/supersession. | Atomic revision assignment/optimistic concurrency. |
| S107 pending ref + late | Warehouse reference/queue đến chậm. | Final WH-R2 + revalidate/late exception. | Reference finality and source-to-usable SLA. |
| S108 expected missing | Outbox/CDC gap, source/connector drop hoặc manifest sai. | Producer replay or approved manifest repair. | Source keyset/outbox/offset audit. |
| S109 unexpected | Tenant/source misrouting hoặc stale manifest. | Authorized route/rejection correction. | Source tenant scoping and key membership gate. |

Các nguyên nhân trong bảng là **hypotheses**. Phải trace producer→ingest→transform→serving cùng authoritative source/ref snapshots để tìm boundary đầu tiên bị sai, dùng controlled reproduction và owner approval. Nếu transformation làm sai value, sửa tại transform/contract; không ép producer sửa raw vốn đúng.

### 21.2. Tránh cải thiện giả bằng cách giấu lỗi

`COALESCE(delivered_qty,0)` che S102 missing và tạo qty0 invalid; `ABS(-2)` che S103 sign semantics; `DISTINCT` che S105 conflicting payload; `last receipt wins` chọn source truth ngẫu nhiên; tạo S108 từ expected registry mà không có source authority là **fabricated data**. Cải thiện phải giảm source defects mà vẫn bảo toàn completeness/revisions/audit/consumer correctness.

### 21.3. Sau repair phải có recurrence control

Nếu replay liên tục làm source hiện usable nhưng producer vẫn emit S104 qty5 mỗi ngày, chỉ đang chữa triệu chứng. Đo confirmed producer invalid emission, source manifest coverage, WMS quantity diffs, revision collisions, corrected/rejected operations, mandatory checker coverage, late-arrival SLA và post-fix recurrence theo causal signature/source version. Không kết luận “chất lượng tốt hơn” chỉ vì quarantine count giảm sau khi tắt rule.

### 21.4. Timeline minh họa cho một source correction

~~~text
T0: producer emits S104 qty5
T1: ingestion stores SRC-S1 receipt
T2: DQ finds WMS-R1 expected4, case QUARANTINED
T3: owner confirms first wrong boundary in producer
T4: producer deploys qty mapping fix
T5: authorized S104 r2 qty4 and repair evidence arrive
T6: replay builds candidate with pinned source/reference versions
T7: mandatory rules + full keysets verified, owner approves
T8: consumer version promoted and notification delivered
T9: recurrence check on future producer events
~~~

Không được lấy T4 deploy làm T7 verification: historical S104 r1 vẫn sai, T5/T6 có thể crash và các required B/C scopes còn pending. Một case-level fix không chứng minh whole data product ready.

## 22. Anti-patterns: cách thiết kế có vẻ chạy được nhưng sai ngữ nghĩa

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Chỉ kiểm JSON schema, không kiểm business rule/reference. | Quantity5 hợp format nhưng WMS4. | Six-dimensional DQ và authoritative WMS compare. |
| Ghi `error_message` và xóa raw. | Không reproduce/RCA, mất source evidence. | Restricted immutable raw + provenance refs. |
| Coi DLQ là nơi bỏ tất cả records khó xử lý. | Missing S108 không có raw; upstream loss không được phát hiện. | Source manifest/expected-keyset gap ledger. |
| Coi mọi reference miss là invalid. | S107 WH-R1 pending bị gán orphan sai. | PENDING_REFERENCE until finality. |
| Coi SQL timeout là 0 invalid. | Checker lỗi thành false PASS. | CHECK_ERROR/UNKNOWN và retry bounded. |
| Tính completeness bằng observed/expected counts đơn thuần. | 8/8 trông PASS dù S108 missing/S109 extra. | Exact expected↔observed set difference. |
| Dùng `COUNT(*)` raw làm số business operations. | S101 retry, S106 revision bị double-count. | Logical key/current-revision grain. |
| `DISTINCT`/last-write-wins che S105 conflict. | Chọn payload không có thẩm quyền. | Per-revision fingerprint conflict + quarantine. |
| `COALESCE(NULL,0)` làm mất required-field finding. | S102 có thể bị coi hợp lệ giả. | Nullable DTO, `wasNull()` và explicit finding. |
| `ABS(-2)` không kiểm return semantics. | S103 được “sửa” thành2 không có authority. | RCA/source correction có owner evidence. |
| `ON CONFLICT DO NOTHING` không so digests. | Same key/different bytes bị che. | Unique + compare payload hash/content/version. |
| ACK Kafka offset trước durable finding. | Crash làm mất event lỗi. | DB commit trước ack, dedupe replay. |
| DB commit rồi giả external WMS effect exactly once. | Replay có thể trừ kho trùng. | External operation ledger/idempotency/reconciliation. |
| Lưu tất cả rows trong Java List vì setFetchSize nhỏ. | OOM, DB connection giữ lâu. | Bounded cursor, SQL group/global reconciliation. |
| Cursor tiến trước finding commit. | Crash bỏ qua record lỗi. | Atomic chunk results+cursor hoặc idempotent replay. |
| SUM per-chunk distinct counts. | Một shipment có revisions qua chunks bị đếm nhiều. | Stable business-key sharding hoặc global distinct. |
| Stale worker vẫn ghi result. | Race, pointer quay lùi. | Lease fencing generation và CAS. |
| Source correction chỉ UPDATE curated table. | Raw producer vẫn sai, historical audit mất. | Approved source revision + replay/backfill. |
| Rerun old payload mãi không có correction. | Poison retry storm. | Stop, owner repair hoặc dependency revalidation. |
| Dùng source snapshot string trong JSON làm proof. | Có thể đọc khác population. | Immutable source membership/transaction attestation. |
| Xóa S109 khỏi raw để exact keys xanh. | Che extra source data và mất audit. | Explicit quarantine/routing owner resolution. |
| Tạo S108 từ expected key không có source event. | Bịa business fact. | Producer authoritative replay/source correction. |
| Publish S2 target VALUES rồi báo source fixed. | Không chứng minh producer đã phát corrections. | Source-to-target provenance/manifest verification. |
| Đổi historical late thành PASS sau backfill. | SLA/reporting gian lệch. | Retain original deadline, separate current/historical. |
| Chỉ xem results hiện có, bỏ mandatory missing. | 5 rules chạy thành “100%”. | Expected rule registry + left join. |
| Weighted score bù critical identity conflict. | Rủi ro duplicate external effect. | Non-waivable hard gates theo policy. |
| Waiver không có scope/expiry/approver. | Bỏ kiểm soát vĩnh viễn. | Versioned/time-limited approved waiver. |
| Đưa raw PII vào shared DLQ/dashboard. | Privacy/security incident. | Encrypted evidence store, scoped refs, retention. |
| Replay sau erasure từ backup cũ. | Vi phạm retention/erasure. | Suppression tombstone, policy-based denial. |
| Đếm ticket/case CLOSED làm success. | Producer vẫn sai, new events vẫn quarantine. | Verified source fix, recurrence và consumer recovery. |

## 23. Sáu mươi ca kiểm thử biên

Mỗi test cần mô tả `input fixture/permission`, expected state/outcome/denominator, cách assert, snapshot/rule version và evidence của việc thực thi. **Không được** xác nhận PASS cho test chưa chạy. Trong production cần chạy tests trên môi trường cách ly với synthetic data, không inject faults trực tiếp vào luồng giao hàng thật.

### 23.1. Nhóm A — Identity, completeness và six-dimensional rules (T01–T15)

| Test | Input/điều kiện | Kết quả bắt buộc |
| --- | --- | --- |
| **T01** | 11 physical receipts/8 distinct observed/8 expected. | COUNT_MATCH_ONLY, không PASS. |
| **T02** | Expected S108 vắng raw. | MISSING_EXPECTED case, 0 raw receipt links. |
| **T03** | Raw S109 ngoài expected set. | EXTRA_OBSERVED/quarantine, không đổi tenant mù. |
| **T04** | Source B required, manifest PENDING, raw0. | PENDING_SOURCE/UNKNOWN, no PASS. |
| **T05** | Source C required, không manifest/raw. | MISSING_MANIFEST/UNKNOWN, vẫn xuất hiện report. |
| **T06** | Manifest COMPLETE expected0, observed0. | Verified empty scope, ratio 0/0 N/A. |
| **T07** | S101 two identical receipts. | One logical shipment; exact retry, không double stock proof. |
| **T08** | S105 cùng r1 hai fingerprints. | QUARANTINE conflict; no last receipt wins. |
| **T09** | S106 r1 qty2, r2 qty3 authorized. | Current r2, giữ r1 history. |
| **T10** | S102 qty SQL NULL. | Completeness FAIL; Java nullable Long not zero. |
| **T11** | S103 qty−2 cho DELIVERED. | Validity FAIL, không ABS tự động. |
| **T12** | S104 qty5, WMS-R1 qty4. | Accuracy FAIL dù positivity PASS. |
| **T13** | S107 warehouse W-C pending. | Parent UNKNOWN/PENDING, không orphan confirmed. |
| **T14** | S107 ingested 10:00, deadline08:00. | 7.200s late, historical FAIL. |
| **T15** | Source WMS snapshot thay đổi trong evaluation. | Mismatch snapshot, invalidate/re-evaluate. |

### 23.2. Nhóm B — Quarantine evidence, lifecycle và triage (T16–T30)

| Test | Input/điều kiện | Kết quả bắt buộc |
| --- | --- | --- |
| **T16** | S105 case giữ 2 receipt refs. | Một logical case, all raw evidence retained. |
| **T17** | S108 case không có raw URI. | Missing gap persisted với manifest reference. |
| **T18** | Fingerprint label NULL ở same-revision group. | UNKNOWN/incomplete fingerprint evidence; no retry PASS. |
| **T19** | Cùng physical coordinate nhưng digest khác. | Integrity alert, không DO NOTHING che. |
| **T20** | Case type/tenant/source khác nhưng shipment ID giống. | Case identity unique theo full semantic tuple. |
| **T21** | Hai repairs đề xuất cùng case state_version. | Optimistic CAS chỉ một version chuyển được. |
| **T22** | QUARANTINED → RELEASED trực tiếp. | Transition guard reject; require revalidation. |
| **T23** | SQL checker timeout trên S104. | CHECK_ERROR/UNKNOWN, không source-invalid confirmed từ timeout. |
| **T24** | Scan thấy 2 bad keys rồi crash. | Confirmed findings giữ, invalid_total UNKNOWN. |
| **T25** | WH-R1 W-C PENDING và S107 late FAIL. | Hai findings riêng, disposition HOLD. |
| **T26** | Root-cause owner chưa xác minh WMS truth. | REPAIR_PROPOSED chưa APPROVED. |
| **T27** | Repair request chứa reference snapshot khác policy. | STALE/CONFLICT; review trước replay. |
| **T28** | Raw evidence bị xóa theo approved privacy policy. | Replay blocked, suppression marker observed. |
| **T29** | Incident audit có PII trong diagnostic message. | Redaction/privacy test FAIL, safe ref only. |
| **T30** | One case có multiple findings. | Rule ledger lưu đủ reason/outcome, không overwrite. |

### 23.3. Nhóm C — Durable intake, replay, crash và concurrency (T31–T45)

| Test | Input/điều kiện | Kết quả bắt buộc |
| --- | --- | --- |
| **T31** | Kafka ack trước DB commit rồi crash. | Test phát hiện lost data; implementation không được ack sớm. |
| **T32** | DB commit xong, chưa ack Kafka rồi crash. | Redelivery idempotent, không duplicate raw/case. |
| **T33** | Outbox đã sent nhưng chưa mark delivered. | Receiver inbox dedupe khi resend. |
| **T34** | `ON CONFLICT DO NOTHING` trên same key/different payload. | Contract test phát hiện conflict, không silent discard. |
| **T35** | Worker A old fencing generation ghi sau B. | Reject stale worker output. |
| **T36** | Repair S102 approved nhưng source đã chuyển snapshot. | ReplayPreflight STALE_SOURCE_SNAPSHOT. |
| **T37** | Replay S102 cùng request/payload 3 attempts. | One semantic replay, no duplicate business effect. |
| **T38** | Attempt tạo random operation ID mỗi retry. | Side-effect idempotency test FAIL. |
| **T39** | Checkpoint cursor500 trước khi finding470 durable. | Detect missing finding, atomic checkpoint required. |
| **T40** | Replay xử lý 5/8 candidate rows rồi crash. | Partial work, global completeness not PASS. |
| **T41** | Source S1→S2, reprocess uses unpinned live table. | Snapshot mix detected; rebase/new evaluation. |
| **T42** | S105 revisions/receipts nằm ở nhiều chunks. | Global conflict detection vẫn chính xác. |
| **T43** | SUM per-chunk distinct shipment IDs. | Reject double-count; global reconciliation. |
| **T44** | WMS effect commit unknown sau network drop. | Provider ledger lookup/idempotent retry, no new effect ID. |
| **T45** | Source correction and user requests replay concurrently. | Fencing/owner approval/semantic request dedupe. |

### 23.4. Nhóm D — Publication, governance, monitoring (T46–T60)

| Test | Input/điều kiện | Kết quả bắt buộc |
| --- | --- | --- |
| **T46** | 8 required, 5 COMPLETE, 2 PENDING, 1 MISSING. | Completion coverage 62,5%; no READY. |
| **T47** | Rule results keyset lacks required C/SOURCE_KEYSET. | Expected-left query returns MISSING_RESULT. |
| **T48** | 5 COMPLETE/FAIL and 3 incomplete results. | BLOCKED confirmed, incomplete evidence also reported. |
| **T49** | Zero expected rule instances due config error. | Gate HOLD, not vacuous all-pass. |
| **T50** | Mandatory rule has SQL NULL invalid count. | UNKNOWN vs measured 0; do not coerce. |
| **T51** | Proposed CAND-S2 matches expected8 but not source-proven. | Not publish, require source/correction lineage. |
| **T52** | Proposed S2 values all match WMS and WH-R2. | Candidate-value check PASS only, not global release. |
| **T53** | S107 late historical, current ref now final. | Historical late remains FAIL; current may need waiver. |
| **T54** | S109 raw extra unresolved after S2 target. | Source critical discrepancy still BLOCK/HOLD. |
| **T55** | Waiver without owner/scope/expiry. | Reject waiver, do not turn failure into PASS. |
| **T56** | Publisher CAS PUB-S0→PUB-S2 after PUB-S3 exists. | Reject stale promotion. |
| **T57** | Notification outbox failed after pointer commit. | Retry notification; do not redo business effect. |
| **T58** | Reporting excludes active quarantined cases from dwell p95. | Survivorship bias detection, backlog-age shown. |
| **T59** | Raw PII exposed via quarantine dashboard/API. | Privacy/security test fails, restrict/redact. |
| **T60** | Source checker missing, but weighted score99,9%. | Mandatory hard gate blocks/holds as appropriate. |

### 23.5. Năm failure-injection drills nên tự chạy

**Drill A — Expected count bằng observed count nhưng sai membership**

~~~text
source manifest expected={S101,...,S108}
observed raw={S101,...,S107,S109}
naive query: COUNT(DISTINCT)=8, expected=8
correct outcome: missing S108 + extra S109, FAIL
~~~

**Drill B — Một key không có raw payload**

~~~text
case S108 from expected registry, no receipt links
mutation: require receipt_id NOT NULL for every case
expected: schema/design test FAIL for source-gap support;
  keep separate gap case and request authoritative replay
~~~

**Drill C — Crash sau DB commit**

~~~text
same Kafka record redelivered due missing offset ack
mutation: new case ID random per processing attempt
expected: idempotency test FAIL; one receipt identity,
  one semantic case per snapshot/policy/type,
  no duplicate external effect
~~~

**Drill D — Mixed snapshots khi rebuild**

~~~text
SRC-S1 old receipts, SRC-S2 corrections appended
mutation: reprocess reads all by business_date only
expected: cross-snapshot contamination detected;
  use immutable snapshot membership/as-of policy
~~~

**Drill E — Quality gate thiếu mandatory check**

~~~text
8 required check instances
5 COMPLETE/FAIL, 2 PENDING, 1 MISSING_RESULT
mutation: score based only on completed runs
expected: confirmed failure BLOCK and incomplete
  required evidence shown; no READY
~~~

Nếu tester không thực sự inject fault hoặc không có test evidence, ghi `NOT_EXECUTED`. Một simulation chưa chạy không thể dùng làm chứng chỉ khả năng recovery của pipeline production.

## 24. Bài tập thực hành

### Bài tập A — Expected keys thay vì đếm rows

~~~text
manifest SRC-S1 expected S101..S108
raw physical receipt IDs 1..11
observed shipment IDs S101..S107 and S109
source B manifest=PENDING; source C manifest absent
~~~

**Yêu cầu:**

1. Tính physical receipt count, distinct observed IDs, expected IDs.
2. Vì sao observed count bằng expected count vẫn không PASS?
3. Viết SQL hai chiều tìm missing/extra shipment IDs bằng full key.
4. Đếm distinct observed source revisions; vì sao nhiều hơn observed IDs?
5. S108 có raw payload để chuyển DLQ không? Tạo loại case nào?
6. Source B/C xuất hiện thế nào trong quality report?
7. Nếu A expected0/final và raw0, tỷ lệ 0/0 là gì?
8. Nếu C không còn required, ai được thay scope registry?

### Bài tập B — Routing và findings

~~~text
S102 qty=NULL
S103 qty=-2
S104 qty=5, WMS qty=4
S105 same revision two payloads
S106 revision1=2, revision2=3
S107 warehouse W-C pending, ingestion late
S109 unexpected extra source key
~~~

**Yêu cầu:**

1. Nêu rule dimension và finding reason từng shipment.
2. S105 có thể chọn newest receipt làm truth không?
3. S106 nên có mấy logical shipments ở current snapshot?
4. S107 parent outcome và timeliness outcome khác nhau thế nào?
5. S109 và S108 khác nhau thế nào khi xử lý?
6. WMS-R1 bị outage lúc kiểm S104: có confirmed mismatch không?
7. Vì sao một case có multiple findings nhưng chỉ một disposition?
8. Định nghĩa bốn case states và transition guards.

### Bài tập C — JDBC, transaction và Kafka crash

~~~text
receive S105 receipt6
persist raw to PostgreSQL
find conflict with receipt7
write quarantine case and outbox
ack source offset
~~~

**Yêu cầu:**

1. Trình tự durability/ack đúng?
2. Crash sau DB commit nhưng trước source ack: recovery thế nào?
3. Crash sau source ack nhưng trước DB commit: lỗi gì?
4. Cùng Kafka coordinate nhưng different digest: giải pháp?
5. Outbox sent nhưng chưa ACK: tránh double effect thế nào?
6. Vì sao Kafka EOS không tự bảo đảm WMS stock adjustment exactly once?
7. Checkpoint cursor500 nhưng finding470 chưa durable có thể mất gì?
8. Hai workers cùng approve case version0: cần concurrency control nào?
9. Java ResultSet gặp SQL NULL quantity: vì sao không dùng primitive long trực tiếp?

### Bài tập D — Correction và replay

~~~text
SRC-S1:
S102 r1 NULL; S103 r1=-2
S104 r1=5 vs WMS4
S105 r1 conflicting payloads
S107 WH-R1 pending, historical late
S108 completely absent; S109 unexpected

SRC-S2: proposed authorized corrections
WH-R2: proposed final warehouse reference
~~~

**Yêu cầu:**

1. Khi nào chỉ re-evaluate, không cần source event mới?
2. Khi nào cần producer replay vì không có raw?
3. Nên sửa S102 bằng UPDATE raw hay source revision?
4. S105/r2 có tự xóa conflict r1 khỏi audit?
5. Vì sao CAND-S2 bảng tự nhập không chứng minh SRC-S2 correct?
6. S109 unresolved: release gate phải làm gì?
7. S107 historical late có tự PASS sau correction?
8. Kể năm preconditions trước khi dispatch replay.
9. Replay request có ba attempts: có thể tạo ba external stock effects không?

### Bài tập E — Global mandatory quality gate

~~~text
required rule instances=8
stored results=7
COMPLETE=5, all five FAIL
PENDING=2
MISSING_RESULT=1
A manifest COMPLETE, B PENDING, C MISSING
CAND-S2 has 8 manually constructed target rows
~~~

**Yêu cầu:**

1. Tính stored-result coverage và mandatory completion coverage.
2. Có được báo quality PASS khi five completed rules FAIL không?
3. B/C raw0 là zero violations hay trạng thái khác?
4. Vì sao target8 rows chưa đủ release?
5. SQL checker timeout, invalid count NULL: map Java thế nào?
6. Khi nào waiver historical late có thể được xem xét?
7. Phân biệt READY_FOR_OWNER_APPROVAL và RELEASED.
8. Expected registry rỗng: code có được `allMatch(PASS)` rồi publish?
9. Kể bốn release gates độc lập với rule counts.

### Bài tập F — Backlog, metrics và retention

~~~text
raw linked receipts in cases=7
logical cases=7
rule findings=8
before CAS: QUARANTINED=5, PENDING_EVIDENCE=1
            SOURCE_GAP_BLOCKED=1
~~~

**Yêu cầu:**

1. Vì sao 7 linked receipts không phải 7 bad expected business IDs?
2. Vì sao 8 findings trên 7 cases không là 8 shipments sai?
3. Sau CAS S105→REPAIR_PROPOSED, backlog states đổi thế nào?
4. Nêu tám SLI cần giám sát quarantine/replay/readiness.
5. Vì sao dwell p95 của CLOSED cases gây survivorship bias?
6. Raw evidence bị xóa hợp pháp: replay xử lý thế nào?
7. Consumer không có quyền đòi raw PII: response gì?
8. Nêu ba khác biệt technical DLQ vs business quarantine.

### Bài tập G — Thiết kế tích hợp production

~~~text
100 required tenant/source/day scopes
94 final authoritative source manifests
1500 expected mandatory DQ evaluations
1410 COMPLETE, 60 PENDING, 20 CHECK_ERROR, 10 MISSING_RESULT
400 active business quarantine cases
25 authorized repair proposals approved
20 replay requests VERIFIED, 5 PENDING
source-to-usable timeliness remains critical in one domain
Kafka source streams, PostgreSQL case ledger
12 pods running replay and checker workers
~~~

**Yêu cầu:**

1. Tính manifest coverage và mandatory completion coverage.
2. Có thể công bố toàn data product READY không? Vì sao?
3. Tính replay verification rate nếu mỗi approved proposal có một request.
4. Thiết kế Kafka+Postgres transaction/outbox/inbox/crash recovery.
5. Phân biệt stable case ID, replay request ID và external operation ID.
6. Giới hạn concurrency/fencing giữa 12 pods thế nào?
7. Thiết kế authority/retention/security policy cho quarantine.
8. Nêu một rule cho mỗi sáu chiều DATA_QUALITY.
9. Viết runbook cho missing source, bad WMS value, checker error và replay collision.
10. Viết executive summary không dùng 20 verified replays thay cho source/checker coverage.

## 25. Đáp án gợi ý và cách suy luận

### Đáp án A — Expected IDs và source im lặng

1. Có **11 physical receipts, 8 observed distinct shipment IDs, 8 expected distinct IDs**. Hai số8 bằng nhau chỉ là count equality.
2. Expected S101..S108, actual S101..S107/S109. Source **thiếu S108, thừa S109**; exact keysets không bằng nhau, mặc dù COUNT8=8.
3. SQL mẫu ở mục 4.1: tạo `expected_ids` từ authoritative manifest SRC-S1, `observed_ids` từ distinct raw scoped full tenant/source/date, dùng `expected EXCEPT actual` và `actual EXCEPT expected`. Đếm nguồn NULL IDs riêng; kiểm source snapshot đã pin.
4. Distinct source revisions là **9**: S106 có cả r1/r2, còn S101 retry và S105 conflict vẫn chỉ một revision ID mỗi shipment. Revisions khác business shipment IDs.
5. S108 không có raw receipt để đưa vào DLQ. Tạo **MISSING_EXPECTED source-gap case** với authoritative manifest/reference, yêu cầu source outbox/producer replay; không fabricate payload.
6. B PENDING và C MISSING_MANIFEST phải có result rows từ **expected required source registry**; observed0 không thành PASS/expected0.
7. Manifest authoritative COMPLETE expected0, raw0: explicit verified empty scope; rate `0/0=N/A`, không tự báo100%.
8. Thay required scope registry là thay policy/sản phẩm, cần domain/product owner phê duyệt, version/impact/consumer communication và audit; không tự xóa C để gate xanh.

### Đáp án B — Rule outcomes và disposition

1. S102 required field completeness FAIL; S103 DELIVERED qty validity FAIL; S104 WMS accuracy FAIL; S105 same-revision uniqueness/consistency conflict FAIL; S106 legitimate revision correction candidate; S107 warehouse consistency UNKNOWN/PENDING và historical timeliness FAIL; S109 unexpected source key extra/quarantine.
2. Không. Cùng revision1 hai fingerprints different có conflicting source truth. Owner phải xác nhận authority/supersession, không dùng newest receipt hoặc last-writer-wins.
3. Một logical shipment S106 current r2 qty3 nếu contract revision monotonic và authorized; hai physical versions vẫn tồn tại trong audit.
4. S107 WH-R1/W-C pending nghĩa parent rule chưa đủ reference evidence (`UNKNOWN`). Ingest after original deadline là fact đã xác nhận (`FAIL`, 7.200 giây); hai findings không triệt tiêu nhau.
5. S109 có raw nhưng ngoài expected scope → quarantine/route investigation. S108 expected nhưng không có raw → source-gap incident và producer replay request. Không chuyển chúng bằng cùng một “DLQ retry”.
6. Không. WMS query outage là `CHECK_ERROR/UNKNOWN`; khi WMS-R1 final thật sự cho S104=4 mới xác nhận amount mismatch.
7. Per-rule findings giữ các reason/evidence/outcomes; case-level disposition tổng hợp theo policy. Một S107 có late FAIL và parent PENDING nên HOLD; chỉ lưu một reason sẽ bỏ mất một nghĩa vụ.
8. Ví dụ `QUARANTINED → REPAIR_PROPOSED` cần RCA; `REPAIR_PROPOSED → REPAIR_APPROVED` cần source owner; `REPAIR_APPROVED → REPLAY_QUEUED` cần durable request/outbox; `REVALIDATING → READY_TO_RELEASE` cần complete mandatory rules/exact keyset. CAS/fencing và auth trên từng transition.

### Đáp án C — Durable transaction và crash

1. Persist raw receipt/coordinate, evaluate, persist findings/case/outbox, **commit database**, rồi ack source offset. Có unique/idempotent keys chống redelivery.
2. Kafka redeliver vì offset chưa ack; DB đã durable. So matching physical coordinate và digest, dedupe intake/case, không nhân stock effects; ack sau khi đã xác nhận state.
3. Broker đã tiến offset nhưng DB rollback chưa có raw/finding → possible permanent data loss. Thiết kế sai, cần đổi thứ tự.
4. Cùng coordinate nhưng digest khác là integrity conflict, không `ON CONFLICT DO NOTHING` bỏ qua. Alert/hold, điều tra topic generation/bytes/security.
5. Receiver dedupe trên outbox event ID/semantic effect ID; dispatcher có thể resend cùng identity. External stock service phải có transactionally enforced idempotency.
6. Kafka EOS chỉ bao trùm Kafka processing/offsets theo cấu hình phù hợp; không tự atomic với Postgres/WMS bên ngoài. Business effect identity và reconciliation ở WMS vẫn cần.
7. Cursor500 tiến trước finding470 durable → restart từ501 bỏ vĩnh viễn record470 và kết quả DQ sai. Commit findings+chunk completion+cursor atomic hoặc replay idempotent unfinished chunks.
8. `state_version` compare-and-set, approved change/ref and owner auth; worker lease/fencing generation chống stale writes.
9. JDBC `ResultSet.getLong` cho SQL NULL trả primitive0; gọi `wasNull()` ngay sau getter và dùng nullable `Long`. Nếu không S102 NULL có thể bị coi amount0 thay missing.

### Đáp án D — Correction, replay và historical truth

1. S107 WH-R1 pending → khi WH-R2 final có thể **re-evaluate** parent rule trên cùng shipment payload; không nhất thiết producer phát lại raw. Nếu status/policy đổi, tạo new evaluation identity.
2. S108 không có raw, phải tìm authoritative producer record/outbox rồi replay/correct source; không tự gõ expected row làm truth.
3. S102 cần source-authorized correction/revision2 qty2 (theo lab), giữ r1 NULL/receipt3 trong raw/audit. Không UPDATE raw immutable để che finding.
4. Không. Old S105/r1 conflict vẫn có two raw fingerprints; r2 chỉ usable sau owner-approved supersession/resolution và revalidation.
5. `CAND-S2` được tạo từ SQL VALUES, nên có thể khớp expected/WMS dù producer không phát correction hoặc input raw extra chưa giải. Cần source-to-output lineage, authoritative manifest SRC-S2, approved correction receipts và operation ledger.
6. Q-S109 extra unresolved vẫn có thể BLOCK theo policy nguồn, dù serving target chứa đúng expected8. Owner phải xác minh misrouting/source manifest change và ghi approved disposition; không silently xóa khỏi raw.
7. Không. S107 ingestion trễ `7.200 giây` ở original deadline; current WH-R2 consistency có thể PASS, historical on-time vẫn FAIL, waiver phải có scoped owner approval.
8. Ví dụ approved source repair, case still open đúng version, source snapshot current khớp expected, permitted raw/evidence available, privacy replay allowed, worker lease valid, processor/rule version pinned, unique replay ID và no prohibited side effects.
9. Một stable replay request có thể ba attempts nhưng **không tạo ba business stock effects**; external side effect chỉ được thực hiện theo authorized operation identity exactly as business contract, với idempotency/reconciliation.

### Đáp án E — Mandatory rule gate

1. Stored results `7/8=87,5%` nhưng completion chỉ `5/8=62,5%`; 2 PENDING và 1 MISSING_RESULT không complete.
2. Không. Five completed rules FAIL đã đủ confirmed DQ blockers. Đồng thời three mandatory instances chưa complete; ghi hai loại evidence độc lập, không dùng score trung bình.
3. B source manifest PENDING nên raw0 là UNKNOWN; C thiếu manifest nên MISSING_MANIFEST/MISSING_RESULT. Không coi nguồn expected-empty khi chưa có authority final.
4. Target8 rows có thể là fabricated/proposed SQL values. Cần source correction/provenance, SRC-S2 manifest, no extra S109 unresolved, mandatory checks complete, reference/policy versions, original SLA and owner release.
5. Mapping SQL NULL bằng nullable `Long` + `rs.wasNull()`; nếu checker timeout thì `CHECK_ERROR/UNKNOWN`, invalid count UNKNOWN, không 0 hay PASS.
6. Historical lateness waiver chỉ khi business/risk owner phê duyệt cho tenant/source/period/rule version, lý do/expiry/impact, không vi phạm non-waivable controls; original SLA finding vẫn FAIL.
7. `READY_FOR_OWNER_APPROVAL` là gate kỹ thuật và evidence đủ để review; `RELEASED` là atomic published version pointer sau authorized approval/transaction, notifications/audit.
8. Không. Expected registry rỗng khi policy yêu cầu checks là configuration failure. Java `allMatch` trên empty list true, vì vậy phải reject empty expected work và so exact instance IDs.
9. Source manifests/keysets final; approved source-to-candidate corrections/lineage; reference snapshots complete and matching; privacy/authorization; no unresolved critical revisions; owner approval/rollback plan.

### Đáp án F — Metrics và privacy

1. Linked receipts7 gồm **hai receipts của một S105** và không có receipt nào cho missing S108. Trong seven cases còn S109 extra ngoài expected set; không thể lấy seven links làm seven defective expected keys.
2. S107 có hai findings (late FAIL, warehouse UNKNOWN) nhưng một logical case. Total findings8 != distinct affected shipment IDs7.
3. Trước CAS: QUARANTINED5 (S102/S103/S104/S105/S109), PENDING1 (S107), GAP1 (S108). Sau CAS S105→REPAIR_PROPOSED: QUARANTINED4, REPAIR_PROPOSED1, PENDING1, GAP1.
4. Ví dụ physical receipts, expected keyset coverage, mandatory rule completion, quarantine case entry/dwell, pending reference age, source gaps, conflict count, replay attempts/request, verified replays, outbox lag, checker error rate, source-to-usable lateness.
5. Cases đang treo không nằm trong closed-case dwell, nên p95 có thể cải thiện giả khi khó nhất không được giải quyết. Hiển thị backlog age/overdue severity cùng verified-resolution time.
6. Dùng suppression marker, policy-based permanent replay block và owner-approved alternative; không restore trái luật từ backup hay fabricate raw.
7. Reject unauthorized access với non-disclosing error; có thể cung cấp safe aggregate status/reason code theo role. Authenticate/authorize tenant/source/purpose, restricted evidence refs.
8. Technical DLQ là lỗi transport/parser/broker, raw bytes có thể chưa parse; business quarantine là parsed/identified data đã vi phạm domain rule; source gap S108 là expected event vắng hoàn toàn, không có raw; checker failure là execution UNKNOWN, không phải một loại bad business event.

### Đáp án G — Thiết kế production

1. Final manifest coverage `94/100=94%`. Mandatory completion coverage `1.410/1.500=94%`; còn 90 rules chưa COMPLETE, gồm 60 PENDING, 20 CHECK_ERROR và 10 MISSING_RESULT.
2. **Không.** Six source scopes chưa final, 90 required rules incomplete, 400 active cases và one critical timeliness domain chưa giải; release HOLD/BLOCK theo policy. Một số case critical confirmed FAIL đủ BLOCK ngay, dù checker coverage cũng thiếu.
3. Nếu mỗi approved proposal có đúng một eligible replay request thì verified rate `20/25=80%`, còn 5 PENDING. Cần biết source/version/eligibility để so thực; không dùng số approvals khi chúng có nhiều requests hoặc không đủ authorized scope.
4. Kafka receive → Postgres durable raw+case/finding+outbox transaction → commit → ack offset; duplicate Kafka after DB commit dedup physical coordinate/digest. Outbox at-least-once → consumer inbox/business op idempotency, monitor unknown WMS commits. Retry snapshot-pinned/poison budget và reconcile expected keys.
5. Case ID theo tenant/source/date/ID/snapshot/type/policy; replay request ID theo approved repair/target snapshot/processor-policy/purpose; external operation ID do authoritative warehouse/business contract cấp. Attempt ID khác cả ba, không tạo new external operation mỗi retry.
6. Global concurrency budget/scheduler leases theo DB/Kafka/WMS capacity; separate source/output pools, per-tenant fairness, bounded buffers/backpressure. Fencing generation + CAS reject stale workers trên 12 pods; không dùng semaphore per JVM làm global cap.
7. Source owner approval; encrypted restricted raw evidence, short-lived scoped refs; full audit and versioning; per-tenant ACL; legal hold/retention/erasure suppression; signed repair and dual control for high impact; replay API authentication and rate limits.
8. Completeness: exact expected source keys/required quantity; validity: DELIVERED qty>0; accuracy: WMS quantity reference; consistency: warehouse temporal parent; uniqueness: one canonical fingerprint per source revision plus external operation identity; timeliness: source-to-verified-usable by original deadline.
9. Runbook: intake/ack under durable transaction; pin scope/manifests; SQL expected↔observed and WMS diff; keep CHECK_ERROR vs confirmed violation distinct; quarantine/pending with safe evidence; RCA first wrong boundary; owner correction or source replay; idempotent transaction/outbox/fencing; mandatory checks and exact keysets on new snapshot; owner approved publication; consumer notification and recurrence monitoring.
10. Executive summary mẫu:

   > Hệ thống đang quản lý 100 required source scopes, trong đó 94 đã có authoritative final manifests (94%). Trong 1.500 mandatory quality evaluations, chỉ 1.410 hoàn tất (94%); 60 còn PENDING, 20 CHECK_ERROR và 10 MISSING_RESULT. Có 400 active quarantine cases cần phân loại impact và ownership. Dù 20/25 approved repair requests đã được xác minh (80% theo giả định 1:1), điều đó chưa chứng minh đầy đủ source/keyset hay rules; miền timeliness critical cũng chưa hết ảnh hưởng. Vì thế data product chưa thể được tuyên READY, cần HOLD/BLOCK theo policy. Ưu tiên hoàn thiện finality của sáu source scopes, sửa checker errors và missing runs, điều tra critical cases/side effects, reprocess bằng source revisions có chứng cứ, xác minh đầy đủ sáu chiều DQ và historical deadline rồi mới xem xét owner-approved release.

Một giải pháp thành công là **đúng dữ liệu, đúng chứng cứ và đúng tác động nghiệp vụ** sau crash/replay, không phải chỉ có số replay thành công lớn.

## 26. Checklist vận hành: trước khi quarantine, repair và publish

### 26.1. Source scope và data contract

- [ ] Đã định nghĩa tenant/source/business date và source-of-truth cho expected membership.
- [ ] Source manifest độc lập với raw receipts, finality có evidence.
- [ ] Missing expected scopes không bị observed-only queries bỏ quên.
- [ ] Physical receipt, logical business key, source revision và business side-effect operation phân biệt.
- [ ] Source snapshot và reference snapshots/policy versions được pin thực sự.
- [ ] Exact expected↔observed keys được đối soát **hai chiều**, không chỉ count equality.
- [ ] Null business IDs và invalid revision/fingerprint có rule riêng.
- [ ] Reference warehouse/WMS có authority, effective date, unit và snapshot contract.
- [ ] Business deadline có timezone/IANA calendar policy, historical SLA được bảo toàn.
- [ ] Six DQ dimensions có rule ID/version/severity/eligible grain và owner.

### 26.2. Quarantine case và evidence

- [ ] Critical confirmed FAIL được route quarantine, UNKNOWN reference được HOLD.
- [ ] Technical DLQ và business quarantine có reason/owner/lifecycle riêng.
- [ ] Source-gap case hỗ trợ **0 raw receipt links** nhưng có expected manifest reference.
- [ ] Case identity theo full tenant/source/date/key/snapshot/type/policy, không chỉ event ID.
- [ ] Raw URI, payload digest, schema ID và broker coordinates có access controls.
- [ ] Canonical fingerprint versioning/different payload conflict được phát hiện.
- [ ] Multiple rule findings không bị gộp làm mất evidence/measurement state.
- [ ] DQ CHECK_ERROR được ghi ở execution attempt, không là confirmed data FAIL.
- [ ] Audit transitions append-only, có actor/decision refs, timestamps và state version.
- [ ] Source PII, credentials và sensitive payload không bị log vào shared monitoring.
- [ ] Retention, legal hold, erasure/tombstone suppression có runbook.
- [ ] Quarantine storage không trở thành kho dữ liệu vĩnh viễn không owner.

### 26.3. Durable intake, transaction và concurrency

- [ ] Raw receipt/digest/coordinate được persisted trước source offset acknowledge.
- [ ] Case/finding/transition outbox và checkpoint có atomicity/idempotency strategy.
- [ ] Duplicate physical coordinate so digests, không `DO NOTHING` che mismatch.
- [ ] Kafka→DB→outbox boundaries được mô tả trung thực, không hứa distributed exactly-once.
- [ ] Receiver inbox/business effect ledger dedupe outbox retries.
- [ ] Replay request ID khác attempt ID và external business operation ID.
- [ ] Lease/fencing generation/optimistic CAS chống stale approvals/workers.
- [ ] Checkpoint không tiến trước durable finding/chunk completion.
- [ ] Cross-chunk ID/revision conflicts có global reconciliation.
- [ ] Bounded JDBC fetching/queues/concurrency/pool và safe timeout.
- [ ] Crash recovery test được thực thi cho trước/sau DB commit, source ack, outbox send, pointer publish.
- [ ] Poison retry có budget, backoff và escalation, không loop vô hạn.

### 26.4. Repair, reprocessing và backfill

- [ ] RCA chỉ ra first wrong boundary và source/reference evidence.
- [ ] Correction có source authority, approval, revision plan và rollback.
- [ ] Raw history S1 không bị UPDATE/delete chỉ để sửa view.
- [ ] Re-evaluate, reprocess, source replay và backfill được chọn đúng loại.
- [ ] Stale repair plans/snapshot mismatches bị reject và rebase.
- [ ] Source correction/replay có idempotent identity và effect ledger.
- [ ] External stock/tax/payment effects không bị replay như analytic transform.
- [ ] Reference PENDING được re-evaluate khi final mà không fabricate missing parent.
- [ ] Missing S108 được tìm ở source outbox/CDC, không tạo fake raw record.
- [ ] Extra S109 có owner resolution/waiver, không bỏ im lặng.
- [ ] All affected business periods, consumer caches và downstream exports có repair plan.
- [ ] Current corrected result không rewrite historical deadline hoặc original DQ verdict.

### 26.5. Release và vận hành

- [ ] Expected mandatory rule instances khớp exactly với executed evaluations.
- [ ] `COMPLETE/FAIL` khác `PENDING/UNKNOWN` và `CHECK_ERROR/UNKNOWN`.
- [ ] Invalid_count SQL NULL không thành primitive0/PASS trong Java.
- [ ] Critical FAIL/HOLD không bị weighted score hoặc missing checks che.
- [ ] Source manifests final và source raw keysets reconciled; candidate keyset cũng đúng.
- [ ] Target snapshot có source correction provenance, không chỉ manually constructed VALUES.
- [ ] Reference snapshots/canonicalization/policy versions match candidate.
- [ ] Approved waivers scoped, time-limited và non-waivable controls enforced.
- [ ] Privacy/tenant authorization được kiểm trên replay, diagnostics và publish.
- [ ] Release pointer CAS/versioning, audit/outbox notification và rollback được thử.
- [ ] Source-to-usable SLA và backlog/pending/replay metrics phân biệt physical/business grains.
- [ ] Producer source prevention và post-fix recurrence monitors được triển khai.
- [ ] Affected consumers được thông báo corrected version, original limitations và cách reopen.

## 27. Mini-project: từ raw bad event đến verified reprocessing

### 27.1. Bài toán nghiệm thu

Nhóm người học nhận event stream `FULFILLMENT` có 11 physical receipts, expected 8 logical shipments trong SRC-S1, cùng WMS-R1 và warehouse WH-R1. Tập observed có đúng tám IDs nhưng sai membership; năm IDs cần quarantine, một ID cần HOLD, một missing-source gap cần incident. Nhóm phải thiết kế **quy trình đủ chứng cứ và chịu được crash**, không chỉ một câu SQL lọc invalid rows.

### 27.2. Kịch bản thực hiện

1. **Định nghĩa contracts:** identity grain, source revision policy, reference truth, temporal parent, SLA timezone và critical rules.
2. **Tạo fixture:** chạy SQL mục 3 trong cùng PostgreSQL session. Xác nhận row count11, observed IDs8, distinct revisions9.
3. **Đọc source registry:** bắt đầu từ required scopes A/B/C và source manifests, không từ observed rows; B PENDING, C MISSING.
4. **Đối soát membership:** chạy `expected EXCEPT observed` và `observed EXCEPT expected` để thấy S108/S109.
5. **Nhóm revisions:** tìm S101 retry, S105 conflict, S106 correction; không last-write-wins với S105.
6. **Kiểm rules:** required quantity S102, positive S103, WMS mismatch S104, warehouse pending S107, timeliness S107.
7. **Xây cases:** 7 case identities và 8 findings; S108 case phải có zero receipt links.
8. **Quarantine envelope:** tạo protected raw refs/digests, source/reference snapshots, reason codes, owner và audit.
9. **Triển khai DB schema:** `dq_quarantine_case`, `dq_case_receipt`, `dq_rule_finding`, `dq_case_attempt`, `dq_case_outbox`, `dq_case_audit`.
10. **Cài Java DTO/rules:** `ShipmentRow` nullable numeric, `ShipmentRules`, `DqRouter`, stable case ID, and query scope with typed parameters.
11. **Cài durable intake:** raw+case+outbox atomic, Kafka ack after DB commit, idempotent duplicate handling.
12. **Tiêm crash:** sau DB commit, trước offset ack; outbox sent/no ACK; stale worker CAS; checkpoint before finding.
13. **Tạo repair proposal:** chọn S102/S103/S104/S105 từ verified source/reference, giữ raw originals.
14. **Pin target snapshot:** CAND-S2 dựa trên approved source corrections; nếu dùng SQL VALUES fixture, đánh dấu synthetic/unverified provenance.
15. **Verify sample candidate:** exact expected S101..S108, WMS quantity và WH-R2 parent. Không được coi điều này là chứng minh producer SRC-S2 đã phát.
16. **Giải S109 extra:** yêu cầu source owner xác định routing/source scope/manifest; quarantine until resolved. Không xóa raw evidence.
17. **Bảo toàn historical SLA:** S107 late7200s, S108 absent at deadline, owner waiver nếu policy cho current late corrections.
18. **Chạy mandatory rule registry:** 8 expected, 5 COMPLETE, 2 PENDING, 1 MISSING ban đầu. Không cho READY khi vẫn thiếu.
19. **Thử security:** một user tenant B không được xem raw case A; replay sau erasure bị chặn; no sensitive logs.
20. **Thiết kế publication:** versioned candidate pointer, CAS, owner approval, audit, outbox notification và safe rollback.
21. **Vận hành:** dashboard về source manifest coverage, rule completion, backlog age, replay verification, reference pending và source-to-usable lateness.
22. **RCA/retrospective:** mô tả source error prevention, recurrence monitors và consumer communication.

### 27.3. Golden expectations của SRC-S1

~~~text
source A: SRC-S1 manifest final, expected 8 shipment IDs
raw physical receipts:                    11
observed distinct shipment IDs:            8
distinct (shipment_id,source_revision):    9
source exact membership equality:          FALSE
missing expected:                          S108
unexpected extra:                          S109
exact retry:                               S101
source correction candidate:              S106 r2
revision conflict:                        S105 r1
required qty missing:                     S102
invalid qty:                              S103
WMS mismatch:                             S104
warehouse reference pending:              S107
ingestion late after original deadline:    S107 7200s
source B:                                  PENDING / UNKNOWN
source C:                                  MISSING_MANIFEST / UNKNOWN

logical cases:                              7
linked physical receipt refs:              7
rule findings:                              8
QUARANTINED before S105 CAS:                5
PENDING_EVIDENCE:                           1
SOURCE_GAP_BLOCKED:                         1

mandatory rule instances:                   8
stored results:                             7
COMPLETE:                                   5
PENDING:                                    2
MISSING_RESULT:                             1
mandatory completion:                      62.5%
initial product release:                   BLOCK/HOLD
~~~

Kỳ vọng của `CAND-S2` có 8 synthetic target rows phù hợp WMS-R1/WH-R2, **nhưng chưa là source-verified** và không tự thỏa release; owner phải cung cấp SRC-S2 authoritative replay evidence, giải quyết S109 và mandatory source B/C, xử lý approved lateness policy và chạy full rules. Nếu thiếu bước nào, kết luận vẫn không READY dù target query trả 0 mismatches.

### 27.4. Deliverables học viên nên nộp

~~~text
architecture dataflow and state machine
business key and source snapshot contract
PostgreSQL fixture + exact keyset SQL
six-dimensional DQ rules and reference provenance
quarantine schema, case evidence and secure audit
Java 17+ DTOs, router, stable case ID, JDBC reader
transaction/outbox/inbox/offset crash protocol
repair approval, replay request and worker fencing
proposed S2 target with clearly separated source proof
mandatory rule registry/gates and release decision
historical SLA and privacy/retention controls
60 tests including failure injections and test outcomes
monitoring, RCA, runbook, rollback and communication
~~~

Đây là danh sách deliverables trong môi trường thực hành của **người học**; bản bài viết hiện tại không tạo thêm repository files hay tuyên bố đã chạy CI/integration test. Các Java code snippets nằm ở các classes/files tương ứng nếu muốn compile thật; cần dependency JDBC driver, DataSource và safe lab database setup.

### 27.5. Rubric đánh giá

| Tiêu chí | Điểm |
| --- | ---: |
| Source scope, exact keysets, six-dimensional DQ | 20 |
| Quarantine evidence, lifecycle and privacy | 15 |
| Java/SQL implementation and nullable semantics | 15 |
| Durable transaction, outbox, idempotency and crash recovery | 20 |
| Source repair/replay and historical integrity | 15 |
| Mandatory release gate, monitoring and runbook | 10 |
| Consumer communication, rollback and RCA | 5 |
| **Tổng** | **100** |

Một bài lab nhận điểm tốt vẫn **không được** publish data nếu critical source gap, unverified reference, missing mandatory checks hoặc replay side-effect conflict còn tồn tại. Điểm số học tập không thay risk/authority policy.

## 28. Tổng kết

Thiết kế luồng cách ly và xử lý lại trong `DATA_QUALITY` là một bài toán **đúng sự thật nghiệp vụ dưới failure, concurrency và thay đổi dữ liệu**, không chỉ là “đưa message lỗi sang topic khác”:

- **Nguồn đầy đủ phải kiểm bằng expected membership.** 8 observed=8 expected vẫn sai khi S108 thiếu và S109 thừa. Source im lặng B/C cần hiện trong report.
- **Identity và phiên bản phải chính xác.** S101 retry không phải hai shipments; S106 r1/r2 là correction; S105 cùng revision với two payloads là conflict cần quarantine/owner.
- **Bằng chứng phải bảo toàn.** Raw restricted pointers, source coordinates, canonical fingerprints, rule/source/reference versions, audit và security classification phải đi cùng case. S108 missing không có raw receipt để DLQ.
- **Kết quả kiểm và trạng thái nghiệp vụ khác nhau.** Confirmed FAIL → quarantine/block; pending reference → HOLD; checker failure → CHECK_ERROR/UNKNOWN, không fake data FAIL hoặc PASS.
- **Sửa lỗi không được xóa lịch sử.** Authorized source correction giữ old raws, replay trên pinned versions, current candidate S2 đúng không biến historical S1/timeliness thành PASS.
- **Replay phải an toàn dưới crash.** Raw/case/outbox durable trước Kafka offset ack; idempotent request/consumer effects, fencing, checkpoint atomicity và global keyset reconciliation.
- **Một bảng target đẹp chưa đủ publish.** CAND-S2 VALUES khớp expected keys và WMS nhưng không tự chứng minh SRC-S2 producer đã phát corrections, S109 đã resolved hoặc source B/C đã final.
- **Mandatory evaluation coverage là một phần chất lượng.** 8 expected checks, 5 COMPLETE, 2 PENDING, 1 MISSING nghĩa chỉ **62,5% complete**, cùng confirmed failures nên release chưa READY.
- **Quarantine không là kho chứa vô hạn.** Bảo mật tenant/PII, retention/erasure suppression, approvals, audit và least privilege quan trọng ngang code.
- **Cải thiện dài hạn tại nguồn.** Mục tiêu là giảm source defects/escapes bằng producer invariants, reconciliations và kiểm soát revision/manifest, không chỉ tăng số cases được đóng hay số replays chạy thành công.

Một pipeline thực sự đáng tin cậy có thể trả lời: **bản ghi nào bị ảnh hưởng, vì sao, ai có quyền sửa, phiên bản nào được kiểm, lần xử lý lại có tạo tác động trùng không, tập dữ liệu có còn thiếu nguồn không, và người dùng có đang xem đúng snapshot không**. Khi các câu hỏi này có bằng chứng, việc quarantine–repair–replay mới trở thành một vòng kiểm soát chất lượng có thể kiểm toán và mở rộng an toàn.
