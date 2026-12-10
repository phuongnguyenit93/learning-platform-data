# Lưu kết quả kiểm tra và mẫu lỗi có thể truy vết

## Mục tiêu bài học

Trong hệ thống **DATA_QUALITY**, phát hiện dữ liệu thiếu, sai định dạng hoặc trùng lặp chỉ là bước đầu. Nếu pipeline chỉ in một dòng log như `invalid_count=9` rồi ghi đè bảng kết quả ở lần chạy tiếp theo, người vận hành không thể trả lời: **bản ghi nào sai, sai theo phiên bản quy tắc nào, lấy từ snapshot nào, ai đã sửa, kiểm tra lại lúc nào và consumer nào có thể bị ảnh hưởng?** Một chỉ số đẹp hơn sau sửa chữa cũng không chứng minh dữ liệu gốc chưa từng vi phạm SLA hay không từng được công bố sai.

Chủ đề **“Lưu kết quả kiểm tra và mẫu lỗi có thể truy vết”**, thuộc chương **Triển khai với SQL**, hướng dẫn xây dựng **sổ kết quả kiểm tra có định danh và phiên bản**, lưu **findings** độc lập với **error samples**, liên kết tới source evidence và tổ chức reconciliation, audit, quyền truy cập. Bài dùng **PostgreSQL 14+** để xây dựng fixture chạy được trong cùng một session và **Java 17** để đối chiếu logic, kết hợp cả sáu chiều chất lượng: **đầy đủ (completeness), hợp lệ (validity), chính xác (accuracy), nhất quán (consistency), duy nhất (uniqueness) và kịp thời (timeliness)**.

Sau bài học, người học có thể:

1. Phân biệt **source records**, **rule verdicts**, **verified findings**, **error samples**, **run summaries**, **reconciliation decisions** và **audit events**.
2. Định nghĩa khóa truy vết từ **run → snapshot → tenant → logical business key/revision → rule/version → reason/evidence → action**.
3. Lưu kết quả **PASS/FAIL/UNKNOWN/NOT_APPLICABLE** với đúng scope, eligibility, mẫu số và provenance; không làm biến mất missing measurements.
4. Viết SQL bảo toàn lịch sử qua retry, reprocessing và corrections; phân biệt **write-once**, **idempotent replay** và **sửa đổi một trạng thái nghiệp vụ**.
5. Tạo **mẫu lỗi chọn có chủ đích** để điều tra mà **không nhầm** với tổng số lỗi hoặc mẫu thống kê suy luận population.
6. Dùng source manifest độc lập và ma trận expected rules để phát hiện source/key gaps, JOIN fanout và rule không chạy.
7. Kiểm tra trước/sau correction bằng **12 đơn hàng × 2 source snapshots × 7 rules**, liên kết cùng event IDs nhưng giữ hai phiên bản bằng chứng.
8. Tạo quality gate từ source coverage, unknown evidence, hard findings và quarantined records; giữ audit khi mở lại vụ việc.
9. Thiết kế bảo vệ PII, ACL/tenant isolation, retention, deletion, encryption và quyền công bố thông tin theo độ nhạy.
10. Kiểm tra logic với Java 17, golden tests và runbooks cho mất evidence, duplicate retry, tombstone và source correction.

**Phạm vi và giả định:** Những ID, tenant, amounts, rule thresholds, thời gian, checksum/ref và sự kiện trong bài là **dữ liệu giả định** phục vụ giảng dạy. Mã source reference trong fixture là **opaque identifier minh họa**, không phải đường dẫn tới dữ liệu thật hay bằng chứng mã hóa. Chương trình chưa tự thiết lập kho lưu trữ audit bất biến, phân quyền production hoặc xác thực truth source nghiệp vụ; những năng lực này cần được xây dựng và đánh giá riêng.

---

## 1. Vì sao chỉ lưu tổng số FAIL là không đủ?

Giả sử vào ngày 09/12, pipeline ghi `9 rule findings`; sau correction ngày 10/12 chỉ còn `5 findings`. Nếu ghi đè cùng một bản ghi:

- Không truy được **9 findings ban đầu**, những event đã phát hành hoặc đã quarantine.
- Không biết giảm từ 9→5 do **source correction**, **rule change**, **thay mẫu số** hay **lỗi job không chạy**.
- Một event bị **hai rules** không thể phân biệt với hai events mỗi event sai một rule.
- Không biết **5 findings còn lại** là lỗi cũ chưa sửa hay lỗi mới phát sinh.
- Không chứng minh hai runs sử dụng cùng expected IDs, tenant scope và reference snapshot.
- Không có nguồn đối chiếu để khắc phục đúng bản ghi, xác nhận rollback hoặc audit.

Một mô hình lưu kết quả nên giữ **hai trục thời gian**:

- **Business/event time:** thời điểm sự kiện thuộc nghiệp vụ; dùng để chọn SLA và reference có hiệu lực.
- **Processing/assessment time:** thời điểm source được nhận, rule được thực thi và verdict được ghi.

Nếu correction đến sau deadline, đừng biến event đã muộn thành on-time bằng cách sửa cột timestamp lịch sử. Hãy lưu correction revision và quyết định mới cạnh bản kết quả cũ.

### 1.1. Ba cấp kết quả, ba câu hỏi khác nhau

| Cấp | Ví dụ khóa | Câu hỏi |
| --- | --- | --- |
| **Run** | `run_id=R1`, `snapshot=S1`, `policy=v1` | Chạy gì, trên nguồn nào, đã đủ evidence và hoàn tất chưa? |
| **Event–rule verdict** | `(R1,A,E03,AMOUNT_POSITIVE)` | Rule trả PASS/FAIL/UNKNOWN/N/A cho logical event nào, vì sao? |
| **Error sample** | `(R1,A,E03)` với liên kết đến hai findings | Event nào được đưa vào gói điều tra, vì sao chọn, có đủ reason codes không? |

**Finding** là một verified rule violation (`verdict=FAIL`) và phải được lưu **đầy đủ** theo scope đã cam kết. **Error sample** là tập con của findings/events để thao tác điều tra, có thể chọn theo mức độ rủi ro. Không giảm số findings gốc chỉ vì sample size có giới hạn.

### 1.2. Trạng thái verdict và điều kiện bằng chứng

| Verdict | Nghĩa | Có tính vào eligible? | Có phải finding đã xác minh? |
| --- | --- | --- | --- |
| **PASS** | Đã đánh giá đúng rule, evidence đầy đủ và không vi phạm. | Có | Không |
| **FAIL** | Có vi phạm đúng điều kiện áp dụng, có reason/evidence. | Có | **Có** |
| **UNKNOWN** | Thuộc scope, nhưng thiếu source/reference/rule evidence để kết luận. | Có | **Chưa** |
| **NOT_APPLICABLE** | Rule không áp dụng với business unit này. | Không | Không |
| **NOT_EVALUATED** | Đáng lẽ có verdict nhưng engine không tạo/không chạy. | Phải đối chiếu từ expected set. | Không được mặc định PASS |

Trong bài, riêng rule kiểm **khóa ngoại customer** cho bản ghi thiếu `customer_id` trả **NOT_APPLICABLE**, trong khi rule **customer required** trả **FAIL**. Hai kết quả không mâu thuẫn: rule required kiểm sự hiện diện, rule FK chỉ có nghĩa khi có khóa để kiểm tra.

### 1.3. Bảo đảm truy vết tối thiểu

Một kết quả đủ hữu ích cần liên kết:

1. `run_id` + run attempt/processing version.
2. `source_snapshot_id`, source manifest version, source offset/checkpoint.
3. `tenant_id` và namespace/source system.
4. `logical_event_id`, `source_revision`, event/ingest time.
5. `rule_id`, `rule_version` và applicability/grain.
6. `verdict`, `reason_code`, evidence reference, evaluator version.
7. `rule_owner`, CDE criticality, downstream consumer scope.
8. `sample_selection_version` nếu event có mặt trong gói mẫu.
9. `quarantine/correction/exception status` và người phê duyệt.
10. `published_revision`/consumer ACK nếu dữ liệu từng được chia sẻ.

Nếu chỉ lưu SQL query text mà không lưu source version, **không thể tái tạo chính xác kết quả** khi upstream data đổi. Nếu chỉ lưu source rows nhưng không lưu rule version, replay có thể ra verdict khác.

---

## 2. Thiết kế dữ liệu: tách nguồn, kết luận, mẫu và audit

### 2.1. Sơ đồ quan hệ

~~~mermaid
flowchart TD
    M["Source manifest / expected IDs"] --> R["DQ run registry"]
    S["Versioned source snapshots"] --> V["Event x rule verdicts"]
    P["Versioned rule catalog"] --> V
    A["Reference authority snapshot"] --> V
    R --> V
    V --> F["All verified findings (FAIL)"]
    F --> Q["Record-level risk-ranked sample"]
    R --> U["Run summary and coverage / gate"]
    V --> U
    M --> U
    R --> L["Append-only audit events"]
    F --> L
    Q --> L
    U --> C["Quarantine / corrected publish / consumer ACK"]
    C --> L
~~~

Đây là sơ đồ **khái niệm**: demo lưu mọi thứ trong bảng TEMP, không có message broker hoặc ACL thật. Trong production, một event có thể có nhiều findings, nhiều samples qua các phiên bản chạy; không được lẫn **khóa logic bản ghi** với **khóa của lần đánh giá rule**.

### 2.2. Các bảng và khóa

| Bảng | Grain / primary key | Vai trò |
| --- | --- | --- |
| `dq_source_manifest` | `(snapshot_id,tenant_id)` | Expected IDs và finality do source độc lập cung cấp. |
| `dq_source_orders` | `(snapshot_id,tenant_id,event_id)` | Source snapshot giả định có version và opaque ref. |
| `dq_rule_catalog` | `(rule_id,rule_version)` | Business definition, risk, ownership. |
| `dq_run_registry` | `run_id` | Snapshot, policy/ref version, as-of, lifecycle. |
| `dq_rule_results` | `(run_id,tenant_id,event_id,rule_id)` | Một verdict cho từng expected event×rule. |
| `dq_findings` | `(run_id,tenant_id,event_id,rule_id)` | Tất cả verified FAIL và stable finding ID. |
| `dq_error_samples` | `(run_id,tenant_id,event_id)` | Tập các records được chọn để điều tra. |
| `dq_run_summary` | `(run_id,tenant_id)` | Counter, rate, hard veto, coverage. |
| `dq_audit_events` | `audit_event_id` | Dấu vết trạng thái/correction/decision có actor/time. |

**Một row trong `dq_rule_results` không bằng một business record**, vì mỗi record có nhiều rules. **Một finding không bằng một sample**; sample có thể gộp nhiều reason codes trên cùng record. **Một run không nhất thiết bằng một source snapshot** trong production: có thể replay cùng snapshot dưới policy version mới, phải tạo run mới với run ID riêng.

### 2.3. Chống ghi đè lịch sử theo đúng identity

Trong hệ thống thật:

- `run_id` xác định **một evaluation attempt bất biến** với source snapshot, evaluator version và policy version cố định.
- Cùng bản ghi source có thể xuất hiện trong R1 và R2; hai verdicts **đều phải tồn tại**.
- Một correction tạo **source_revision mới** và snapshot mới; không UPDATE `R1` thành kết quả của R2.
- Retry write cho cùng `run_id + event_id + rule_id` phải **idempotent**, nhưng nếu nội dung khác phải **BLOCK_CONFLICT**, không lặng lẽ bỏ qua.
- Khi cần hủy/đính chính kết luận cũ, dùng **superseding decision record** với reason/approver; không xóa findings đã phát hành.
- Retention/redaction theo luật và hợp đồng bảo mật; “append-only” **không có nghĩa giữ PII vô thời hạn**.

---

## 3. Fixture hai lần kiểm tra trước và sau sửa chữa

Ta dùng **12 SETTLED orders** của hai tenant A/B trong cùng business window 09/12/2026, mỗi tenant **6 events**. Có hai source snapshots:

| Snapshot | Run ID | As-of | Ý nghĩa |
| --- | --- | --- | --- |
| **S1** | **R1** | 09/12/2026 09:30 +07 | Nguồn ban đầu, chưa sửa. |
| **S2** | **R2** | 10/12/2026 10:20 +07 | Nguồn sau 3 bản correction đã duyệt. |

Trong cả hai, manifest expected IDs **E01–E06** cho A và **E07–E12** cho B. Tổng mỗi snapshot vẫn **12 logical events**. Điều đó **không có nghĩa** payload và source revisions giống nhau.

### 3.1. Bảy quy tắc đại diện sáu chiều

| Rule ID | Chiều DQ | Applicability | FAIL khi | Risk minh họa |
| --- | --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | Completeness | Mọi SETTLED order | customer_id thiếu/rỗng. | P1 review |
| `AMOUNT_POSITIVE` | Validity | Mọi SETTLED order | amount NULL hoặc ≤0. | **P0 hard** |
| `CURRENCY_ALLOWED` | Validity | Mọi SETTLED order | currency NULL hoặc ngoài VND/USD. | P1 review |
| `LEDGER_MATCH` | Accuracy | Ledger đã có authority | amount khác ledger_amount. | **P0 hard** |
| `CUSTOMER_FK` | Consistency | customer_id hiện diện và master đủ evidence | Không có parent hợp lệ trong tenant. | P1 review |
| `ORDER_KEY_UNIQUE` | Uniqueness | Mọi SETTLED order | business_order_key trùng namespace snapshot/tenant. | P1 quarantine |
| `RECEIVED_ON_TIME` | Timeliness | Event/received time có evidence | received_at > event_time + 10 phút. | P1 review |

Ví dụ giả định `ledger_amount=100` là truth authority cho mọi đơn. Trong production phải xác minh nguồn ledger độc lập, currency, precision và business time; không được tạo “truth” từ cùng amount của source đang kiểm rồi tự tuyên bố accuracy 100%.

### 3.2. Những bản ghi có vi phạm

| Event | Tenant | S1 (R1) | S2 (R2) |
| --- | --- | --- | --- |
| **E02** | A | Thiếu customer ID → CUSTOMER_REQUIRED FAIL, FK N/A. | ID đã sửa thành A01 → các rule PASS. |
| **E03** | A | Amount=-20, ledger=100 → **AMOUNT_POSITIVE + LEDGER_MATCH FAIL**. | Amount sửa thành 100 → cả hai PASS. |
| **E05, E06** | A | Cùng business key A-DUP → mỗi event một ORDER_KEY_UNIQUE FAIL. | **Chưa sửa**, còn hai findings. |
| **E08** | B | Amount=90, ledger=100 → LEDGER_MATCH FAIL. | **Chưa sửa**, vẫn FAIL. |
| **E09** | B | Currency=XXX → CURRENCY_ALLOWED FAIL. | Sửa thành VND → PASS. |
| **E10** | B | Customer=C999 không thuộc master B → CUSTOMER_FK FAIL. | **Chưa sửa**, vẫn FAIL. |
| **E11** | B | Received 09:25, event 09:00 → RECEIVED_ON_TIME FAIL. | **Chưa sửa**, vẫn FAIL. |

**E03 có hai findings nhưng chỉ một affected event**. Giữ đầy đủ reason codes ở findings; khi chọn E03 vào error sample, chỉ tạo **một sample record** và liên kết cả hai findings.

### 3.3. Số đếm đã thiết kế trước để kiểm thử

| Mục | S1 / R1 | S2 / R2 |
| --- | ---: | ---: |
| Business events | **12** | **12** |
| Rule families | **7** | **7** |
| Verdict rows | **84** | **84** |
| PASS verdicts | **74** | **79** |
| FAIL / finding occurrences | **9** | **5** |
| UNKNOWN | **0** | **0** |
| NOT_APPLICABLE | **1** | **0** |
| Eligible rule observations | **83** | **84** |
| Distinct affected events | **8** | **5** |
| Distinct all-rules-clean events | **4** | **7** |
| P0 hard findings | **3** | **1** |

Gộp hai runs có **168 verdict rows**, **153 PASS**, **14 FAIL**, **1 N/A**. Đây là **hai lần đánh giá trên hai snapshots**, không phải 24 business orders độc lập. Đừng cộng 12+12 rồi báo source có 24 orders nếu scope là business window duy nhất.

### 3.4. Mẫu lỗi phục vụ điều tra

Quy tắc chọn mẫu *có chủ đích*, không ngẫu nhiên: chọn tối đa **3 affected events mỗi run**, ưu tiên **có hard failure**, sau đó **số reason codes** giảm dần, cuối cùng theo tenant/event ID ổn định.

| Run | Chọn sample events | Số finding liên kết vào samples | Toàn bộ findings của run |
| --- | --- | ---: | ---: |
| R1 | **E03, E08, E02** | **4** | **9** |
| R2 | **E08, E05, E06** | **3** | **5** |

**Mẫu này không dùng ước lượng tỷ lệ lỗi population**, vì cố ý ưu tiên severity. Dashboard phải cho thấy `sampled_event_count=3` và `full_finding_count=9/5` riêng biệt. Những findings không được chọn vào sample **vẫn phải được lưu** và truy xuất.

---

## 4. PostgreSQL: tạo source snapshots và manifest độc lập

Các đoạn SQL dùng PostgreSQL 14+, **TEMP tables/views**, chạy liên tiếp **trong cùng một session**; không tạo bảng production và không ghi dữ liệu thật. Trước khi chạy, hệ thống phải có quyền tạo TEMP objects. Để tránh sửa môi trường thật, không dùng credentials hay bảng có tên trùng domain thực.

### 4.1. Manifest có source ID set, không chỉ COUNT

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_unique integer NOT NULL
        CHECK (expected_unique>=0),
    expected_event_ids text[] NOT NULL,
    source_snapshot_ref text NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (snapshot_id,tenant_id),
    CHECK (
        expected_unique
          = CARDINALITY(expected_event_ids)
    )
);

INSERT INTO dq_source_manifest VALUES
    ('S1','A',6,
     ARRAY['E01','E02','E03','E04','E05','E06'],
     'manifest-ref:S1:A',
     TIMESTAMPTZ '2026-12-09 09:27:00+07'),
    ('S1','B',6,
     ARRAY['E07','E08','E09','E10','E11','E12'],
     'manifest-ref:S1:B',
     TIMESTAMPTZ '2026-12-09 09:27:00+07'),
    ('S2','A',6,
     ARRAY['E01','E02','E03','E04','E05','E06'],
     'manifest-ref:S2:A',
     TIMESTAMPTZ '2026-12-10 10:10:00+07'),
    ('S2','B',6,
     ARRAY['E07','E08','E09','E10','E11','E12'],
     'manifest-ref:S2:B',
     TIMESTAMPTZ '2026-12-10 10:10:00+07');
~~~

Ở fixture, `expected_event_ids` là một **danh sách nhỏ được khai báo độc lập**. Trong production, không nên lưu hàng trăm triệu IDs vào một array; dùng manifest segments, Merkle/index/checksum và source offsets kèm cơ chế truy xuất exact keys. **Không sinh expected bằng cách đếm target đang kiểm.** Array đủ phần tử không bảo đảm unique: muốn kiểm expected ID set, còn phải phát hiện IDs trùng trong array.

### 4.2. Nguồn với source revision và opaque reference

~~~sql
CREATE TEMP TABLE dq_source_orders (
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL
        CHECK (source_revision>=1),
    business_order_key text NOT NULL,
    customer_id text,
    amount numeric(14,2),
    ledger_amount numeric(14,2),
    currency text,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (snapshot_id,tenant_id,event_id)
);

WITH numbered AS (
    SELECT
        n,
        'E'||LPAD(n::text,2,'0') AS event_id,
        CASE WHEN n<=6 THEN 'A'
             ELSE 'B'
        END AS tenant_id
    FROM generate_series(1,12) AS x(n)
),
snapshots AS (
    SELECT 'S1'::text AS snapshot_id
    UNION ALL
    SELECT 'S2'
),
source_rows AS (
    SELECT
        s.snapshot_id,
        n.tenant_id,n.event_id,
        CASE
            WHEN s.snapshot_id='S2'
             AND n.n IN (2,3,9) THEN 2
            ELSE 1
        END AS source_revision,
        CASE WHEN n.n IN (5,6) THEN 'A-DUP'
             ELSE 'ORD-'||n.event_id
        END AS business_order_key,
        CASE
            WHEN n.n=2 AND s.snapshot_id='S1'
                THEN NULL::text
            WHEN n.n=10 THEN 'C999'
            WHEN n.tenant_id='A' THEN 'A01'
            ELSE 'B01'
        END AS customer_id,
        CASE
            WHEN n.n=3 AND s.snapshot_id='S1'
                THEN -20.00::numeric
            WHEN n.n=8 THEN 90.00::numeric
            ELSE 100.00::numeric
        END AS amount,
        100.00::numeric AS ledger_amount,
        CASE
            WHEN n.n=9 AND s.snapshot_id='S1'
                THEN 'XXX'
            ELSE 'VND'
        END AS currency,
        TIMESTAMPTZ '2026-12-09 09:00:00+07'
            AS event_time,
        CASE
            WHEN n.n=11 THEN
                TIMESTAMPTZ '2026-12-09 09:25:00+07'
            ELSE
                TIMESTAMPTZ '2026-12-09 09:05:00+07'
        END AS received_at
    FROM numbered n
    CROSS JOIN snapshots s
)
INSERT INTO dq_source_orders
SELECT
    snapshot_id,tenant_id,event_id,source_revision,
    business_order_key,customer_id,amount,
    ledger_amount,currency,event_time,received_at,
    'record-ref:'||snapshot_id||':'||tenant_id
        ||':'||event_id||':rev'||source_revision::text
FROM source_rows;
~~~

`source_record_ref` là **opaque pointer mang tính minh họa**, không phải checksum, đường dẫn tải PII hay chữ ký số. Trong production, cần nguồn cấp ID bất biến và/hoặc versioned object handle; nội dung thật bảo vệ bằng ACL, encryption và retention policy. Đừng dùng hash thường của email/phone để giả vờ ẩn danh: các định danh ít entropy có thể bị đoán.

### 4.3. Kiểm đúng 12 business keys mỗi snapshot

~~~sql
SELECT
    snapshot_id,tenant_id,
    COUNT(*) AS received_rows,
    COUNT(DISTINCT event_id) AS unique_events,
    MIN(source_revision) AS min_revision,
    MAX(source_revision) AS max_revision
FROM dq_source_orders
GROUP BY snapshot_id,tenant_id
ORDER BY snapshot_id,tenant_id;

SELECT
    snapshot_id,COUNT(*) AS source_rows,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM dq_source_orders
GROUP BY snapshot_id
ORDER BY snapshot_id;
~~~

Mỗi nhóm `(S1,A)`, `(S1,B)`, `(S2,A)`, `(S2,B)` có **6 rows**. S1 tất cả revision1; S2 riêng E02/E03/E09 revision2. Vì `event_id` là namespace của tenant, `COUNT(DISTINCT event_id)` chỉ có ý nghĩa toàn cục trong **fixture**; dữ liệu thực cần composite business key.

### 4.4. Kiểm exact source IDs: anti-join hai chiều

~~~sql
WITH expected AS (
    SELECT m.snapshot_id,m.tenant_id,
           k.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS k(event_id)
),
observed AS (
    SELECT
        snapshot_id,tenant_id,event_id
    FROM dq_source_orders
),
missing AS (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM observed
),
unexpected AS (
    SELECT * FROM observed
    EXCEPT
    SELECT * FROM expected
)
SELECT 'MISSING_SOURCE_EVENT' AS issue,* FROM missing
UNION ALL
SELECT 'UNEXPECTED_SOURCE_EVENT',* FROM unexpected;
~~~

**Kết quả kỳ vọng: 0 dòng sai khác.** Query `EXCEPT` có **set semantics** và không bắt duplicate IDs trong manifest array; cần kiểm riêng uniqueness của expected list và uniqueness của source key. Với source thật, phải xét completeness của **manifest itself** so với danh mục expected tenants/partitions và xử lý source corrections/late arrivals có version.

### 4.5. Source revision ≠ thời điểm event

E02/E03/E09 S2 có revision2 nhưng `event_time` vẫn ngày 09/12: đó là **bản sửa cho nghiệp vụ cũ**, không phải ba orders mới. Nếu tính source event population bằng cách cộng tất cả revisions, sẽ sai **12→24**. Muốn đo số bản ghi nghiệp vụ tại một thời điểm, chọn **snapshot/corrected revision state**; muốn audit lịch sử, lưu cả hai snapshots và liên kết.

---

## 5. PostgreSQL: rule catalog và reference authority

### 5.1. Danh mục rule có version và owner

~~~sql
CREATE TEMP TABLE dq_rule_catalog (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    effective_from timestamptz NOT NULL,
    PRIMARY KEY (rule_id,rule_version)
);

INSERT INTO dq_rule_catalog VALUES
    ('CUSTOMER_REQUIRED','v1','COMPLETENESS',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('AMOUNT_POSITIVE','v1','VALIDITY',
     TRUE,'payment-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CURRENCY_ALLOWED','v1','VALIDITY',
     FALSE,'commerce-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('LEDGER_MATCH','v1','ACCURACY',
     TRUE,'payment-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CUSTOMER_FK','v1','CONSISTENCY',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('ORDER_KEY_UNIQUE','v1','UNIQUENESS',
     FALSE,'orders-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('RECEIVED_ON_TIME','v1','TIMELINESS',
     FALSE,'pipeline-oncall',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

Hai rules Validity được bảo quản riêng. Không gộp “đạt Validity” bằng trung bình hai percentages nếu chưa quy định overlap và hard veto. Một rule version chỉ có nghĩa khi **predicate, eligibility, normalization, thresholds và reference mapping** bất biến theo version đó.

### 5.2. Master/reference đã finalized trong fixture

~~~sql
CREATE TEMP TABLE dq_customer_master (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    active boolean NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,customer_id),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_master VALUES
    ('A','A01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','B01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_reference_snapshots (
    snapshot_id text PRIMARY KEY,
    reference_snapshot_id text NOT NULL,
    finalized boolean NOT NULL,
    finalized_at timestamptz NOT NULL
);

INSERT INTO dq_reference_snapshots VALUES
    ('S1','customer-master-v1',TRUE,
     TIMESTAMPTZ '2026-12-09 09:09:00+07'),
    ('S2','customer-master-v1',TRUE,
     TIMESTAMPTZ '2026-12-10 10:09:00+07');
~~~

`C999` không thuộc tenant B; vì reference trong fixture được đánh dấu final và source ID có mặt, `CUSTOMER_FK` trên E10 là **FAIL đã xác minh**. Nếu master chưa finalized hay lookup có nhiều candidates do hiệu lực chồng nhau, **không mặc định FAIL**; cần trạng thái UNKNOWN/AMBIGUOUS và quality hold.

### 5.3. Run registry phải tồn tại trước khi ghi verdict

~~~sql
CREATE TEMP TABLE dq_run_registry (
    run_id text PRIMARY KEY,
    snapshot_id text NOT NULL,
    policy_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    evaluator_version text NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    state text NOT NULL CHECK (
        state IN (
            'RUNNING','RECONCILED',
            'HOLD_EVIDENCE','FAILED'
        )
    ),
    completed_at timestamptz
);

INSERT INTO dq_run_registry VALUES
    ('R1','S1','v1','customer-master-v1',
     'evaluator-v1',
     TIMESTAMPTZ '2026-12-09 09:30:00+07',
     'RUNNING',NULL),
    ('R2','S2','v1','customer-master-v1',
     'evaluator-v1',
     TIMESTAMPTZ '2026-12-10 10:20:00+07',
     'RUNNING',NULL);
~~~

**Run ID không được tái sử dụng cho đầu vào khác.** Cùng snapshot có thể được kiểm dưới một rule version khác bằng một run mới. Khi có crash, có thể retry đúng run_id **chỉ khi** xác nhận source/versions/expected records và outcome digest không đổi; nếu thay definition thì tạo run mới, lưu quan hệ supersession.

## 6. PostgreSQL: sinh verdicts có lý do và truy vết từng event–rule

### 6.1. Tính duplicate-group features trước khi đánh giá

~~~sql
CREATE TEMP VIEW dq_source_features AS
SELECT
    s.*,
    COUNT(*) OVER (
        PARTITION BY
            s.snapshot_id,s.tenant_id,s.business_order_key
    ) AS business_key_group_size
FROM dq_source_orders s;
~~~

`business_key_group_size` của E05/E06 = **2** trong mỗi snapshot; các records khác = 1. Nếu sau này xóa E05, engine tăng dần phải tái kiểm **E06** dù payload E06 không đổi. Nhóm unique phải định nghĩa đúng tenant/business grain; không dùng `COUNT(DISTINCT)` sau khi JOIN sai rồi che tình trạng duplicate.

### 6.2. Tạo view tính toán trước khi chèn ledger

~~~sql
CREATE TEMP VIEW dq_computed_verdicts AS
SELECT
    r.run_id,f.snapshot_id,f.tenant_id,f.event_id,
    f.source_revision,f.source_record_ref,
    c.rule_id,c.rule_version,c.dimension,c.hard_block,
    r.assessment_as_of AS checked_at,
    v.verdict,v.reason_code,
    CASE
        WHEN c.rule_id='LEDGER_MATCH'
            THEN 'ledger-ref:'||f.snapshot_id||':'
                         ||f.tenant_id||':'||f.event_id
        WHEN c.rule_id='CUSTOMER_FK'
            THEN r.reference_snapshot_id
        ELSE f.source_record_ref
    END AS evidence_ref
FROM dq_source_features f
JOIN dq_run_registry r
  ON r.snapshot_id=f.snapshot_id
 AND r.state='RUNNING'
LEFT JOIN dq_reference_snapshots rs
  ON rs.snapshot_id=f.snapshot_id
CROSS JOIN LATERAL (
    VALUES
      (
        'CUSTOMER_REQUIRED'::text,
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'REQUIRED_ID_MISSING'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'AMOUNT_POSITIVE',
        CASE
            WHEN f.amount IS NULL OR f.amount<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.amount IS NULL OR f.amount<=0
                THEN 'AMOUNT_NOT_POSITIVE'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'CURRENCY_ALLOWED',
        CASE
            WHEN f.currency IS NULL
              OR f.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.currency IS NULL
              OR f.currency NOT IN ('VND','USD')
                THEN 'CURRENCY_NOT_ALLOWED'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'LEDGER_MATCH',
        CASE
            WHEN f.ledger_amount IS NULL
                THEN 'UNKNOWN'
            WHEN f.amount IS DISTINCT FROM f.ledger_amount
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.ledger_amount IS NULL
                THEN 'LEDGER_EVIDENCE_MISSING'
            WHEN f.amount IS DISTINCT FROM f.ledger_amount
                THEN 'AMOUNT_LEDGER_MISMATCH'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'CUSTOMER_FK',
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN rs.finalized IS DISTINCT FROM TRUE
              OR rs.finalized_at>r.assessment_as_of
                THEN 'UNKNOWN'
            WHEN NOT EXISTS (
                SELECT 1
                FROM dq_customer_master m
                WHERE m.tenant_id=f.tenant_id
                  AND m.customer_id=f.customer_id
                  AND m.active
                  AND f.event_time>=m.valid_from
                  AND f.event_time<m.valid_to
            ) THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'NO_PARENT_KEY_TO_CHECK'
            WHEN rs.finalized IS DISTINCT FROM TRUE
              OR rs.finalized_at>r.assessment_as_of
                THEN 'REFERENCE_NOT_FINAL'
            WHEN NOT EXISTS (
                SELECT 1 FROM dq_customer_master m
                WHERE m.tenant_id=f.tenant_id
                  AND m.customer_id=f.customer_id
                  AND m.active
                  AND f.event_time>=m.valid_from
                  AND f.event_time<m.valid_to
            ) THEN 'PARENT_NOT_FOUND'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'ORDER_KEY_UNIQUE',
        CASE
            WHEN f.business_key_group_size>1
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.business_key_group_size>1
                THEN 'DUPLICATE_ORDER_KEY'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'RECEIVED_ON_TIME',
        CASE
            WHEN f.received_at >
                 f.event_time+INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.received_at >
                 f.event_time+INTERVAL '10 minutes'
                THEN 'SLA_LATE_ARRIVAL'
            ELSE 'CHECK_OK'
        END
      )
) AS v(rule_id,verdict,reason_code)
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version=r.policy_version
 AND c.effective_from<=f.event_time;
~~~

**Một verdict luôn phải có reason code**, kể cả khi PASS hoặc N/A, nhưng reason code không phải mô tả raw payload. Với dữ liệu nhạy cảm, `reason_code='PARENT_NOT_FOUND'` an toàn hơn đưa email, số giấy tờ hoặc toàn bộ payload vào error log.

**Caveat:** Mã `ledger-ref:...` là **định danh minh họa**, không chứng minh ledger thật độc lập. Chỉ trong fixture ta giả định ledger và customer master đã final. Với production cần authority snapshot, evidence tamper protection, reference temporal coverage, checksums và quyền truy cập. Nếu reference chưa final, trả UNKNOWN, không gọi missing parent là FAIL đã xác minh.

### 6.3. Bảng lưu verdicts: primary key ngăn duplicate replay

~~~sql
CREATE TEMP TABLE dq_rule_results (
    run_id text NOT NULL REFERENCES dq_run_registry(run_id),
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    checked_at timestamptz NOT NULL,
    verdict text NOT NULL CHECK (
        verdict IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (run_id,tenant_id,event_id,rule_id),
    FOREIGN KEY (rule_id,rule_version)
        REFERENCES dq_rule_catalog(rule_id,rule_version)
);

INSERT INTO dq_rule_results (
    run_id,snapshot_id,tenant_id,event_id,
    source_revision,source_record_ref,
    rule_id,rule_version,dimension,checked_at,
    verdict,reason_code,evidence_ref
)
SELECT
    run_id,snapshot_id,tenant_id,event_id,
    source_revision,source_record_ref,
    rule_id,rule_version,dimension,checked_at,
    verdict,reason_code,evidence_ref
FROM dq_computed_verdicts;
~~~

Không có lệnh `DELETE` hoặc `UPDATE` trên `dq_rule_results` trong bài. Một run có **một verdict cho mỗi event×rule**; run mới có hàng riêng. Để phục hồi sau crash, đừng chỉ `ON CONFLICT DO NOTHING` khi có nội dung thay đổi: phải kiểm checksum/fingerprint phiên bản source/rule/evidence và đối chiếu **toàn bộ expected verdict set**, nếu không có thể bỏ qua conflicting evaluations.

Trong production nên enforce thêm FK tới source version/tenant và constraint rule assignment version. Demo chỉ áp policy `v1` trên hai runs, tránh làm DDL quá dài.

### 6.4. Đọc lại số lượng và mẫu số cho từng run

~~~sql
SELECT
    run_id,verdict,
    COUNT(*) AS result_rows
FROM dq_rule_results
GROUP BY run_id,verdict
ORDER BY run_id,verdict;

SELECT
    run_id,
    COUNT(*) AS verdict_rows,
    COUNT(DISTINCT (tenant_id,event_id)) AS unique_events,
    COUNT(DISTINCT rule_id) AS applied_rules
FROM dq_rule_results
GROUP BY run_id
ORDER BY run_id;
~~~

Kỳ vọng:

| Run | PASS | FAIL | UNKNOWN | N/A | Tổng verdicts |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 | **74** | **9** | 0 | **1** | **84** |
| R2 | **79** | **5** | 0 | **0** | **84** |
| **Cả hai runs** | **153** | **14** | **0** | **1** | **168** |

Mẫu số 84 là **12 source events × 7 rules** cho mỗi run; số **eligible rule observations** R1=83, R2=84. Không nhầm tổng 168 verdicts với 168 business records.

### 6.5. SQL kiểm exact source lineage của một event

~~~sql
SELECT
    v.run_id,v.snapshot_id,
    v.tenant_id,v.event_id,
    v.source_revision,v.source_record_ref,
    v.rule_id,v.rule_version,
    v.verdict,v.reason_code,
    v.evidence_ref,v.checked_at
FROM dq_rule_results v
WHERE v.event_id='E03'
ORDER BY v.run_id,v.rule_id;
~~~

Kết quả **14 verdict rows** (7 rules ở R1 và 7 ở R2). Hai hard rules `AMOUNT_POSITIVE` và `LEDGER_MATCH` là FAIL ở R1; ở R2 cả hai PASS. `source_revision` tăng từ 1→2 và `source_record_ref` trỏ tới S2; **đây là sửa source**, không phải đổi rule v1.

---

## 7. Lưu mọi finding, không chỉ những lỗi được chọn làm mẫu

### 7.1. Findings là tập con verified FAIL của verdict ledger

~~~sql
CREATE TEMP TABLE dq_findings (
    finding_id text PRIMARY KEY,
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    hard_block boolean NOT NULL,
    reason_code text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    evidence_ref text NOT NULL,
    found_at timestamptz NOT NULL,
    UNIQUE (run_id,tenant_id,event_id,rule_id),
    FOREIGN KEY (run_id,tenant_id,event_id,rule_id)
        REFERENCES dq_rule_results(
            run_id,tenant_id,event_id,rule_id
        )
);

INSERT INTO dq_findings (
    finding_id,run_id,tenant_id,event_id,
    rule_id,rule_version,hard_block,
    reason_code,source_revision,source_record_ref,
    evidence_ref,found_at
)
SELECT
    'finding:'||v.run_id||':'||v.tenant_id
        ||':'||v.event_id||':'||v.rule_id,
    v.run_id,v.tenant_id,v.event_id,
    v.rule_id,v.rule_version,c.hard_block,
    v.reason_code,v.source_revision,
    v.source_record_ref,v.evidence_ref,v.checked_at
FROM dq_rule_results v
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version=v.rule_version
WHERE v.verdict='FAIL';
~~~

Finding ID chứa `run_id`, vì thế **cùng lỗi chưa sửa** ở R1 và R2 có hai **observation IDs riêng**. Để nhóm chúng thành một incident dài hạn, dùng `issue_fingerprint` dựa trên **tenant + logical key + rule identity + normalized reason** và quản lý mở/đóng episode riêng. **Đừng sử dụng finding ID làm khóa nghiệp vụ của incident vĩnh viễn**, vì mỗi run có observation mới.

**Production note:** `finding_id` trong ví dụ là chuỗi ghép từ các ID giả lập không nhạy cảm; nếu business key là PII, hãy dùng opaque generated ID và giữ mapping có ACL, không nhét email/phone vào URL hoặc logs.

### 7.2. Kiểm số findings và affected event identities

~~~sql
SELECT
    run_id,tenant_id,
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT event_id) AS affected_events,
    COUNT(*) FILTER (WHERE hard_block)
        AS hard_findings
FROM dq_findings
GROUP BY run_id,tenant_id
ORDER BY run_id,tenant_id;
~~~

| Run / tenant | Findings | Distinct affected IDs | Hard findings |
| --- | ---: | ---: | ---: |
| R1 / A | **5** | **4** | **2** |
| R1 / B | **4** | **4** | **1** |
| R2 / A | **2** | **2** | **0** |
| R2 / B | **3** | **3** | **1** |

Tổng R1 **9 findings trên 8 distinct affected event IDs**, R2 **5 trên 5**. Một câu SQL đếm `COUNT(*)` của findings không phải `COUNT(DISTINCT event_id)` khi event có nhiều vi phạm.

### 7.3. Source và rule references phải được phân biệt

Một finding cần cả:

- **Source lineage:** `source_snapshot_id` (qua run), `source_revision`, `source_record_ref`, tenant và event ID.
- **Rule lineage:** `rule_id/version`, applicability, owner, evaluator version.
- **Evidence lineage:** `evidence_ref` tới ledger/master/manifest với source/effective time.
- **Finding event:** khi nào thấy, lý do chuẩn hóa, severity, trạng thái xử lý (trong workflow riêng).
- **Downstream lineage:** consumer nào đã nhận data version nào; nếu correction cần retraction.

Trong fixture, `source_record_ref` và `evidence_ref` là **chuỗi minh họa**, không được coi là artifact proof. **Truy vết không đồng nghĩa tự động tin tưởng nguồn**: phải xác thực immutability/authority của evidence và quyền truy xuất.

---

## 8. Tạo mẫu lỗi theo record để phục vụ điều tra

### 8.1. Một sample event giữ tất cả reason codes

Không nên chọn top 3 **finding rows** nếu một event có nhiều findings, vì có thể chỉ lưu một phần lý do. Ta gom theo `(run_id,tenant_id,event_id)`, xếp hạng theo mức độ trọng yếu rồi chọn ba **event identities**.

~~~sql
CREATE TEMP TABLE dq_error_samples (
    sample_id text PRIMARY KEY,
    run_id text NOT NULL REFERENCES dq_run_registry(run_id),
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    sample_rank integer NOT NULL CHECK (sample_rank>=1),
    selection_policy text NOT NULL,
    has_hard_finding boolean NOT NULL,
    finding_count integer NOT NULL CHECK (finding_count>0),
    reason_rule_ids text[] NOT NULL,
    finding_refs text[] NOT NULL,
    source_record_ref text NOT NULL,
    selected_at timestamptz NOT NULL,
    UNIQUE (run_id,tenant_id,event_id),
    UNIQUE (run_id,sample_rank)
);

WITH by_event AS (
    SELECT
        f.run_id,f.tenant_id,f.event_id,
        BOOL_OR(f.hard_block) AS has_hard,
        COUNT(*)::integer AS finding_count,
        ARRAY_AGG(f.rule_id ORDER BY f.rule_id)
            AS reason_rule_ids,
        ARRAY_AGG(f.finding_id ORDER BY f.rule_id)
            AS finding_refs,
        MIN(f.source_record_ref) AS source_record_ref
    FROM dq_findings f
    GROUP BY f.run_id,f.tenant_id,f.event_id
),
ranked AS (
    SELECT
        b.*,
        ROW_NUMBER() OVER (
            PARTITION BY b.run_id
            ORDER BY b.has_hard DESC,
                     b.finding_count DESC,
                     b.tenant_id,b.event_id
        ) AS rank_in_run
    FROM by_event b
)
INSERT INTO dq_error_samples (
    sample_id,run_id,tenant_id,event_id,
    sample_rank,selection_policy,
    has_hard_finding,finding_count,
    reason_rule_ids,finding_refs,
    source_record_ref,selected_at
)
SELECT
    'sample:'||a.run_id||':'||a.tenant_id
        ||':'||a.event_id,
    a.run_id,a.tenant_id,a.event_id,
    a.rank_in_run::integer,
    'RISK_RANKED_V1',
    a.has_hard,a.finding_count,
    a.reason_rule_ids,a.finding_refs,
    a.source_record_ref,r.assessment_as_of
FROM ranked a
JOIN dq_run_registry r
  ON r.run_id=a.run_id
WHERE a.rank_in_run<=3;
~~~

**Kết quả có đúng 6 sample rows**, ba cho R1, ba cho R2. `ARRAY_AGG` giữ mọi `reason_rule_ids` của event được chọn, không tách E03 thành hai sample records. Trong hệ thống thật, sample quota còn có thể theo tenant/risk group, privacy class, incident severity và reviewer capacity.

### 8.2. Kiểm mẫu và đếm tổng phải được báo riêng

~~~sql
SELECT
    run_id,sample_rank,tenant_id,event_id,
    has_hard_finding,finding_count,
    reason_rule_ids,finding_refs,
    source_record_ref
FROM dq_error_samples
ORDER BY run_id,sample_rank;

SELECT
    r.run_id,
    (SELECT COUNT(*)
     FROM dq_findings f
     WHERE f.run_id=r.run_id) AS full_findings,
    (SELECT COUNT(*)
     FROM dq_error_samples s
     WHERE s.run_id=r.run_id) AS sampled_events,
    (SELECT COALESCE(SUM(s.finding_count),0)
     FROM dq_error_samples s
     WHERE s.run_id=r.run_id) AS sampled_findings
FROM dq_run_registry r
ORDER BY r.run_id;
~~~

Kỳ vọng:

| Run | Sample rank 1 | Rank 2 | Rank 3 | Full findings | Sampled findings |
| --- | --- | --- | --- | ---: | ---: |
| **R1** | E03 (2 hard) | E08 (1 hard) | E02 (required) | **9** | **4** |
| **R2** | E08 (1 hard) | E05 (unique) | E06 (unique) | **5** | **3** |

**Đây là mẫu rủi ro có chủ đích**, **không phải mẫu SRS**. Do đã ưu tiên hard violations, không được lấy 3 sampled events và suy tỷ lệ FAIL của source 12 events; cũng không được nói “chỉ còn 3 lỗi” vì `sampled_events=3`. Mọi finding ngoài sample vẫn nằm trong `dq_findings`.

### 8.3. Mẫu phải truy ngược được đến đầy đủ findings

~~~sql
SELECT
    s.run_id,s.sample_rank,
    s.tenant_id,s.event_id,
    s.finding_count,
    f.rule_id,f.reason_code,f.hard_block,
    f.source_revision,f.source_record_ref,
    f.evidence_ref
FROM dq_error_samples s
JOIN dq_findings f
  ON f.run_id=s.run_id
 AND f.tenant_id=s.tenant_id
 AND f.event_id=s.event_id
ORDER BY s.run_id,s.sample_rank,f.rule_id;
~~~

Kết quả **7 dòng**: **4 findings được chọn của R1** và **3 của R2**, trong **6 sample event identities**. Nếu `sample.finding_count` khác số findings join được theo source/run, đó là **lỗi sample lineage**. Không ghi bản sao raw customer data trong mẫu khi không thực sự cần; reviewer có thể tra nguồn qua `source_record_ref` có kiểm ACL và audit.

### 8.4. Tại sao phải version hóa chính sách lấy mẫu?

Nếu R3 thay `RISK_RANKED_V1` thành `RANDOM_STRATIFIED_V2`, khác biệt sample IDs **không có nghĩa** tập source errors đã đổi. Lưu selection policy, seed/inclusion probabilities nếu suy luận thống kê, quota per stratum và reviewer obligations. Đối với mẫu risk-ranked như bài, **không** giả tạo confidence interval, vì không có xác suất inclusion thống kê cho mọi records.

---

## 9. Đối soát toàn vẹn trước khi xác nhận run

### 9.1. Kiểm exact expected IDs và tính duy nhất cả hai phía

~~~sql
WITH expected AS (
    SELECT m.snapshot_id,m.tenant_id,
           x.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS x(event_id)
),
expected_duplicates AS (
    SELECT snapshot_id,tenant_id,event_id
    FROM expected
    GROUP BY snapshot_id,tenant_id,event_id
    HAVING COUNT(*)>1
),
source_duplicates AS (
    SELECT snapshot_id,tenant_id,event_id
    FROM dq_source_orders
    GROUP BY snapshot_id,tenant_id,event_id
    HAVING COUNT(*)>1
)
SELECT 'DUPLICATE_MANIFEST_ID' AS issue,*
FROM expected_duplicates
UNION ALL
SELECT 'DUPLICATE_SOURCE_ID',*
FROM source_duplicates;
~~~

Kết quả kỳ vọng **0 dòng**. Ở demo `dq_source_orders` đã có PRIMARY KEY, nhưng kiểm tra này nhấn mạnh **manifest array chưa có unique constraint từng phần tử**. Nếu expected list có duplicate, tính `CARDINALITY` bằng expected_count sẽ không đủ.

### 9.2. Run-scoped source và verdict coverage

~~~sql
CREATE TEMP VIEW dq_scope_coverage AS
WITH expected AS (
    SELECT
        r.run_id,r.assessment_as_of,
        m.snapshot_id,m.tenant_id,
        m.expected_unique,m.finalized_at
    FROM dq_run_registry r
    JOIN dq_source_manifest m
      ON m.snapshot_id=r.snapshot_id
),
received AS (
    SELECT
        r.run_id,s.tenant_id,
        COUNT(*) AS source_rows,
        COUNT(DISTINCT s.event_id) AS unique_events
    FROM dq_run_registry r
    JOIN dq_source_orders s
      ON s.snapshot_id=r.snapshot_id
    GROUP BY r.run_id,s.tenant_id
),
evaluated AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS verdict_rows,
        COUNT(DISTINCT event_id) AS evaluated_events
    FROM dq_rule_results
    GROUP BY run_id,tenant_id
)
SELECT
    e.run_id,e.snapshot_id,e.tenant_id,
    e.expected_unique,
    COALESCE(src.source_rows,0) AS source_rows,
    COALESCE(src.unique_events,0) AS unique_events,
    COALESCE(v.verdict_rows,0) AS verdict_rows,
    COALESCE(v.evaluated_events,0) AS evaluated_events,
    q.required_rules,
    CASE
        WHEN e.finalized_at>e.assessment_as_of
            THEN 'HOLD_MANIFEST_NOT_FINAL'
        WHEN COALESCE(src.source_rows,0)<>e.expected_unique
          OR COALESCE(src.unique_events,0)<>e.expected_unique
            THEN 'BLOCK_SOURCE_GAP_OR_DUPLICATE'
        WHEN COALESCE(v.evaluated_events,0)<>e.expected_unique
          OR COALESCE(v.verdict_rows,0)
                 <>e.expected_unique*q.required_rules
            THEN 'HOLD_RULE_EXECUTION_INCOMPLETE'
        ELSE 'COVERED'
    END AS coverage_state
FROM expected e
LEFT JOIN received src
  ON src.run_id=e.run_id
 AND src.tenant_id=e.tenant_id
LEFT JOIN evaluated v
  ON v.run_id=e.run_id
 AND v.tenant_id=e.tenant_id
CROSS JOIN LATERAL (
    SELECT COUNT(*) AS required_rules
    FROM dq_rule_catalog c
    JOIN dq_run_registry r
      ON r.run_id=e.run_id
    WHERE c.rule_version=r.policy_version
) q;
~~~

Kỳ vọng bốn scope `(R1,A)`, `(R1,B)`, `(R2,A)`, `(R2,B)` đều **COVERED**, có **6 source IDs và 42 verdicts cho mỗi scope**, expected rules=7.

**Bốn counters không chứng minh mọi cặp event×rule đúng.** Phải so **ma trận expected event IDs × approved rule IDs** với actual result keys, kiểm bất kỳ missing/extra keys và duplicate. `COVERED` trong view là preflight sơ bộ, không tự đủ quyền publish.

### 9.3. Đối chiếu event×rule identity bằng phép tập hợp

~~~sql
WITH expected AS (
    SELECT
        r.run_id,m.tenant_id,
        e.event_id,c.rule_id
    FROM dq_run_registry r
    JOIN dq_source_manifest m
      ON m.snapshot_id=r.snapshot_id
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
    JOIN dq_rule_catalog c
      ON c.rule_version=r.policy_version
),
actual AS (
    SELECT
        run_id,tenant_id,event_id,rule_id
    FROM dq_rule_results
),
missing AS (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT
    SELECT * FROM expected
)
SELECT 'MISSING_VERDICT' AS issue,*
FROM missing
UNION ALL
SELECT 'UNEXPECTED_VERDICT',*
FROM unexpected;
~~~

**Kết quả kỳ vọng: 0 dòng.** Với run nào thiếu một rule, query phải báo MISSING_VERDICT dù các rules khác PASS 100%. PostgreSQL `EXCEPT` bỏ duplicate; PK và count check vẫn cần thiết để phát hiện duplicate source/manifest, thay vì chỉ phép tập hợp.

### 9.4. Finding count phải bằng verified FAIL count

~~~sql
WITH expected AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS expected_findings
    FROM dq_rule_results
    WHERE verdict='FAIL'
    GROUP BY run_id,tenant_id
),
actual AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS persisted_findings
    FROM dq_findings
    GROUP BY run_id,tenant_id
)
SELECT
    e.run_id,e.tenant_id,
    e.expected_findings,
    COALESCE(a.persisted_findings,0) AS persisted_findings
FROM expected e
LEFT JOIN actual a
  ON a.run_id=e.run_id
 AND a.tenant_id=e.tenant_id
WHERE e.expected_findings
      <>COALESCE(a.persisted_findings,0);
~~~

Kết quả **0 dòng sai khác**. Nếu chỉ kiểm bằng số, có thể một finding bị sai reason/ref được thay bằng finding khác mà tổng vẫn bằng nhau; thêm **exact key + field/evidence comparison** cho production (source ref, rule version, reason, source_revision, evidence_ref).

### 9.5. Sample count phải khớp toàn bộ finding_refs

~~~sql
SELECT
    s.run_id,s.tenant_id,s.event_id,
    s.finding_count,
    CARDINALITY(s.finding_refs) AS refs_in_sample,
    COUNT(f.finding_id) AS findings_joined
FROM dq_error_samples s
LEFT JOIN dq_findings f
  ON f.run_id=s.run_id
 AND f.tenant_id=s.tenant_id
 AND f.event_id=s.event_id
GROUP BY
    s.run_id,s.tenant_id,s.event_id,
    s.finding_count,s.finding_refs
HAVING s.finding_count<>CARDINALITY(s.finding_refs)
    OR s.finding_count<>COUNT(f.finding_id);
~~~

Kỳ vọng **0 dòng**. Nên kiểm thêm `finding_refs` mỗi ref thực sự có trong `dq_findings`, không chỉ cardinality; bộ mẫu không được chứa reference của tenant khác.

## 10. Lưu bản tổng hợp run và quyết định publication gate

### 10.1. Run summary khác với sample summary

Bảng `dq_run_summary` có grain **(run_id, tenant_id)**. Có thể tạo bằng aggregation từ **full verdict ledger** và independent source coverage, tuyệt đối không tính từ `dq_error_samples`.

~~~sql
CREATE TEMP VIEW dq_run_summary AS
WITH counts AS (
    SELECT
        v.run_id,v.tenant_id,
        COUNT(*) AS verdict_rows,
        COUNT(*) FILTER (
            WHERE v.verdict='PASS'
        ) AS pass_count,
        COUNT(*) FILTER (
            WHERE v.verdict='FAIL'
        ) AS fail_count,
        COUNT(*) FILTER (
            WHERE v.verdict='UNKNOWN'
        ) AS unknown_count,
        COUNT(*) FILTER (
            WHERE v.verdict='NOT_APPLICABLE'
        ) AS na_count,
        COUNT(DISTINCT v.event_id) FILTER (
            WHERE v.verdict='FAIL'
        ) AS affected_events,
        COUNT(*) FILTER (
            WHERE c.hard_block AND v.verdict='FAIL'
        ) AS hard_findings
    FROM dq_rule_results v
    JOIN dq_rule_catalog c
      ON c.rule_id=v.rule_id
     AND c.rule_version=v.rule_version
    GROUP BY v.run_id,v.tenant_id
),
sample_counts AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS sampled_events,
        SUM(finding_count) AS sampled_findings
    FROM dq_error_samples
    GROUP BY run_id,tenant_id
)
SELECT
    q.run_id,q.snapshot_id,q.tenant_id,
    q.expected_unique,q.source_rows,q.unique_events,
    q.verdict_rows AS coverage_verdict_rows,
    q.required_rules,q.coverage_state,
    COALESCE(c.pass_count,0) AS pass_count,
    COALESCE(c.fail_count,0) AS fail_count,
    COALESCE(c.unknown_count,0) AS unknown_count,
    COALESCE(c.na_count,0) AS na_count,
    COALESCE(c.affected_events,0) AS affected_events,
    COALESCE(c.hard_findings,0) AS hard_findings,
    COALESCE(s.sampled_events,0) AS sampled_events,
    COALESCE(s.sampled_findings,0) AS sampled_findings,
    ROUND(
        100.0*COALESCE(c.pass_count,0)
        /NULLIF(
            COALESCE(c.pass_count,0)
             +COALESCE(c.fail_count,0)
             +COALESCE(c.unknown_count,0),
            0
        ),2
    ) AS verified_pass_share_pct,
    CASE
        WHEN COALESCE(c.hard_findings,0)>0
            THEN 'BLOCK_PUBLISH'
        WHEN q.coverage_state<>'COVERED'
          OR COALESCE(c.unknown_count,0)>0
            THEN 'HOLD_EVIDENCE'
        WHEN COALESCE(c.fail_count,0)>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM dq_scope_coverage q
LEFT JOIN counts c
  ON c.run_id=q.run_id AND c.tenant_id=q.tenant_id
LEFT JOIN sample_counts s
  ON s.run_id=q.run_id AND s.tenant_id=q.tenant_id;
~~~

**Đây là view tính toán, chưa phải bản báo cáo bất biến production**. Trong production, nên đóng băng `run_summary` hoặc lưu immutable report revision sau khi đối soát, kèm checksum/digest, source manifest, policy version và consumer approvals. Không được để dashboard query “current state” rồi tự làm thay đổi báo cáo R1 khi source S2 sửa.

### 10.2. Báo cáo bốn scope có thể kiểm toán

~~~sql
SELECT
    run_id,tenant_id,
    expected_unique,source_rows,
    coverage_verdict_rows,required_rules,
    pass_count,fail_count,unknown_count,na_count,
    affected_events,hard_findings,
    sampled_events,sampled_findings,
    verified_pass_share_pct,
    coverage_state,publication_gate
FROM dq_run_summary
ORDER BY run_id,tenant_id;
~~~

| Run / tenant | PASS | FAIL | N/A | Affected events | Hard findings | Selected events | Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **R1/A** | 36 | 5 | **1** | **4** | **2** | **2** | BLOCK_PUBLISH |
| **R1/B** | 38 | 4 | 0 | **4** | **1** | **1** | BLOCK_PUBLISH |
| **R2/A** | 40 | 2 | 0 | **2** | **0** | **2** | HOLD_RECORD_QUARANTINE |
| **R2/B** | 39 | 3 | 0 | **3** | **1** | **1** | BLOCK_PUBLISH |

Giải thích: mỗi tenant có 6 events×7 rules=42 verdicts/run. R1/A gồm **36 PASS + 5 FAIL + 1 N/A**, R1/B **38 PASS + 4 FAIL**, R2/A **40 PASS + 2 FAIL**, R2/B **39 PASS + 3 FAIL**. Việc mỗi run lấy 3 sample events được phân phối theo độ rủi ro: R1 chọn **2 của A, 1 của B**; R2 chọn **2 của A, 1 của B**.

Tại R2/A, không còn P0 hard failures nhưng E05/E06 vẫn duplicate ⇒ HOLD_RECORD_QUARANTINE. Tại R2/B, E08 còn amount≠ledger ⇒ BLOCK_PUBLISH, dù total finding count đã giảm từ R1/B=4 xuống 3.

### 10.3. Vì sao run RECONCILED vẫn có thể BLOCK_PUBLISH?

- `RECONCILED` nghĩa **báo cáo kiểm tra đầy đủ, đúng nguồn/rule scope và lưu đủ evidence**.
- `BLOCK_PUBLISH` nghĩa **đã thấy verified hard-rule violations**, không cho công bố theo chính sách.
- `HOLD_RECORD_QUARANTINE` nghĩa có soft findings, cần giữ records/scope bị ảnh hưởng hoặc có partial release approval.
- `HOLD_EVIDENCE` nghĩa chưa có đủ bằng chứng để phân loại data quality.
- `PASS_FULL` yêu cầu mọi required controls được đánh giá với evidence đủ và không còn violation cản phát hành.

**Không lẫn run execution state với publication decision.** Một lần chạy hoàn thành đúng có thể phát hiện ra dữ liệu xấu nghiêm trọng. Ngược lại một run thiếu rules không thể được PASS chỉ vì không có findings.

### 10.4. So hai lần đánh giá theo cùng logical keys

~~~sql
WITH before AS (
    SELECT tenant_id,event_id,rule_id
    FROM dq_findings WHERE run_id='R1'
),
after AS (
    SELECT tenant_id,event_id,rule_id
    FROM dq_findings WHERE run_id='R2'
),
comparison AS (
    SELECT
        COALESCE(b.tenant_id,a.tenant_id) AS tenant_id,
        COALESCE(b.event_id,a.event_id) AS event_id,
        COALESCE(b.rule_id,a.rule_id) AS rule_id,
        CASE
            WHEN b.rule_id IS NOT NULL
             AND a.rule_id IS NULL THEN 'RESOLVED'
            WHEN b.rule_id IS NULL
             AND a.rule_id IS NOT NULL THEN 'NEW'
            ELSE 'STILL_FAILING'
        END AS transition
    FROM before b
    FULL OUTER JOIN after a
      ON a.tenant_id=b.tenant_id
     AND a.event_id=b.event_id
     AND a.rule_id=b.rule_id
)
SELECT transition,COUNT(*) AS findings
FROM comparison
GROUP BY transition
ORDER BY transition;
~~~

Kết quả:

| Transition | Finding occurrences | Giải thích |
| --- | ---: | --- |
| **RESOLVED** | **4** | E02 required, E03 amount+ledger, E09 currency. |
| **STILL_FAILING** | **5** | E05/E06 uniqueness, E08 ledger, E10 FK, E11 timeliness. |
| **NEW** | **0** | Không phát sinh finding mới trong fixture. |

Đây là so sánh khi **policy v1/eligibility và business scope** không đổi. Nếu thay rule version, cần **fixed-policy replay/bridge**, không thể gọi sự biến mất của một finding là source correction chỉ vì nó không còn ở lần chạy mới.

### 10.5. So source revisions của các event đã sửa

~~~sql
SELECT
    a.tenant_id,a.event_id,
    a.source_revision AS before_revision,
    b.source_revision AS after_revision,
    a.source_record_ref AS before_ref,
    b.source_record_ref AS after_ref
FROM dq_source_orders a
JOIN dq_source_orders b
  ON b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id
WHERE a.snapshot_id='S1'
  AND b.snapshot_id='S2'
  AND a.source_revision<>b.source_revision
ORDER BY a.tenant_id,a.event_id;
~~~

Kỳ vọng chỉ **E02, E03, E09** tăng `source_revision=1→2`. R1 vẫn giữ lỗi, R2 lưu verdict mới, không ghi đè bản gốc. E08 và E10 **vẫn sai** ở cả hai snapshots; một system báo “R2 cải thiện 44%” nhưng không chỉ rõ resolved vs remaining không đủ để điều hành correction.

---

## 11. Audit ledger, xác nhận run và quyền công bố

### 11.1. Kiểm thử điều kiện trước khi chuyển run thành RECONCILED

~~~sql
DO $$
DECLARE
    r1_count bigint;
    r2_count bigint;
    r1_fail bigint;
    r2_fail bigint;
    r1_sample bigint;
    r2_sample bigint;
BEGIN
    SELECT COUNT(*) INTO r1_count
    FROM dq_rule_results WHERE run_id='R1';

    SELECT COUNT(*) INTO r2_count
    FROM dq_rule_results WHERE run_id='R2';

    SELECT COUNT(*) INTO r1_fail
    FROM dq_findings WHERE run_id='R1';

    SELECT COUNT(*) INTO r2_fail
    FROM dq_findings WHERE run_id='R2';

    SELECT COUNT(*) INTO r1_sample
    FROM dq_error_samples WHERE run_id='R1';

    SELECT COUNT(*) INTO r2_sample
    FROM dq_error_samples WHERE run_id='R2';

    IF r1_count<>84 OR r2_count<>84
      OR r1_fail<>9 OR r2_fail<>5
      OR r1_sample<>3 OR r2_sample<>3 THEN
        RAISE EXCEPTION
            'DQ fixture counts do not match oracle';
    END IF;

    IF EXISTS (
        SELECT 1 FROM dq_scope_coverage
        WHERE coverage_state<>'COVERED'
    ) THEN
        RAISE EXCEPTION
            'Source or rule execution not covered';
    END IF;

    IF EXISTS (
        SELECT 1 FROM dq_rule_results
        GROUP BY run_id,tenant_id,event_id,rule_id
        HAVING COUNT(*)<>1
    ) THEN
        RAISE EXCEPTION
            'Duplicate event-rule outcome';
    END IF;

    RAISE NOTICE
        'DQ fixture is reconciled: R1=9 and R2=5 findings';
END $$;
~~~

Điều kiện trên là **kiểm fixture tối thiểu**, chưa tự thay thế các phép set equality ở phần 9 và field/evidence parity. Production phải có **write batch atomic, reviewer approval, source/checksum validation và canary replay** trước khi coi run là reconciled.

### 11.2. Đổi trạng thái run mà không thay verdict/finding lịch sử

~~~sql
UPDATE dq_run_registry
SET state='RECONCILED',
    completed_at=assessment_as_of
WHERE run_id IN ('R1','R2')
  AND state='RUNNING';

SELECT
    run_id,snapshot_id,policy_version,
    state,completed_at
FROM dq_run_registry
ORDER BY run_id;
~~~

Kỳ vọng cả hai run `RECONCILED`. `completed_at=assessment_as_of` trong fixture là thời điểm xử lý **đã khai báo**; production phải sử dụng thời gian hoàn tất thật của transaction, không tự backdate để giấu SLA breach.

**Chi tiết quan trọng:** View `dq_computed_verdicts` ở phần 6 lọc `state='RUNNING'` vì dùng để tính dữ liệu khi chuẩn bị ghi. Sau khi cập nhật state, view đó không trả rows cho R1/R2; **bằng chứng vẫn nằm trong `dq_rule_results` và `dq_findings`**, các queries sau dùng persisted tables. Đây là hành vi có chủ đích: query tính tạm không phải immutable ledger.

### 11.3. Event audit append-only của run và correction

~~~sql
CREATE TEMP TABLE dq_audit_events (
    audit_event_id bigint GENERATED ALWAYS
        AS IDENTITY PRIMARY KEY,
    run_id text NOT NULL REFERENCES dq_run_registry(run_id),
    business_event_id text NOT NULL,
    event_type text NOT NULL,
    actor_id text NOT NULL,
    audit_time timestamptz NOT NULL,
    details jsonb NOT NULL,
    UNIQUE (run_id,business_event_id,event_type)
);

INSERT INTO dq_audit_events (
    run_id,business_event_id,event_type,
    actor_id,audit_time,details
)
SELECT
    r.run_id,'__RUN__','RUN_RECONCILED',
    'fixture-runner',r.completed_at,
    JSONB_BUILD_OBJECT(
        'source_snapshot',r.snapshot_id,
        'rule_policy',r.policy_version,
        'reference_snapshot',r.reference_snapshot_id,
        'evaluator',r.evaluator_version
    )
FROM dq_run_registry r
WHERE r.state='RECONCILED';

INSERT INTO dq_audit_events (
    run_id,business_event_id,event_type,
    actor_id,audit_time,details
)
SELECT
    'R2',b.event_id,'SOURCE_CORRECTION_OBSERVED',
    'fixture-runner',r.assessment_as_of,
    JSONB_BUILD_OBJECT(
        'old_revision',a.source_revision,
        'new_revision',b.source_revision,
        'old_source_ref',a.source_record_ref,
        'new_source_ref',b.source_record_ref
    )
FROM dq_source_orders a
JOIN dq_source_orders b
  ON b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id
JOIN dq_run_registry r
  ON r.run_id='R2'
WHERE a.snapshot_id='S1'
  AND b.snapshot_id='S2'
  AND b.source_revision>a.source_revision;

SELECT
    run_id,event_type,COUNT(*) AS audit_count
FROM dq_audit_events
GROUP BY run_id,event_type
ORDER BY run_id,event_type;
~~~

Kết quả: **1 RUN_RECONCILED event ở R1**, **1 RUN_RECONCILED và 3 SOURCE_CORRECTION_OBSERVED ở R2**. Những actor/time là **giả định fixture**, không có chữ ký số hay bảo đảm chống sửa. Production cần audit service/bảo vệ write credentials, access logs, immutable storage hoặc WORM khi áp dụng, retention/legal hold và kiểm người phê duyệt thay vì tự ghi `actor_id` từ client tùy ý.

### 11.4. Ghi nhận trạng thái sửa chữa không được xóa findings

Một incident workflow riêng có thể dùng:

| Trường | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| `issue_id` | ISSUE-A-E03-AMOUNT | Ổn định qua nhiều runs nếu cùng business violation. |
| `finding_refs` | R1/E03/AMOUNT + R1/E03/LEDGER | Một event có nhiều findings. |
| `state` | OPEN → CORRECTION_APPLIED → VERIFIED → CLOSED | Không tự chuyển CLOSED khi job chỉ nhận payload mới. |
| `correction_ref` | record-ref:S2:A:E03:rev2 | Opaque link tới source revision mới. |
| `verified_by` | business owner/steward | Có approval, không tự nhận từ engine. |
| `consumer_ack` | ACK_PENDING/ACKED | Kết quả đã phát hành trước có thể cần restatement. |
| `exception/waiver` | Scope và expiry | Không xóa original violated counters. |

**Tránh workflow update findings thành PASS**. Findings là bằng chứng **R1 đã FAIL**; R2 có verdict PASS theo rule mới chạy. Incident có thể CLOSED khi xác minh corrected data và downstream ACK, nhưng không làm lịch sử R1 biến mất.

---

## 12. Quản trị quyền truy cập và vòng đời bằng chứng

### 12.1. Lưu metadata tối thiểu, raw payload ở kho bảo vệ

Một error sample thường được đọc bởi nhiều người. Nếu copy toàn bộ JSON đơn hàng chứa PII vào dashboard/chat alert, quyền chia sẻ và retention trở nên khó kiểm soát. Hướng tối thiểu:

- Giữ `tenant_id`, opaque `source_record_ref`, revision, rule/reason IDs.
- Chỉ giữ field-level **safe aggregates**, ví dụ `amount_negative=true`, không bắt buộc lưu số tài khoản.
- Đưa raw evidence vào kho mã hóa có ACL, audit truy cập và giới hạn mục đích.
- Khi reviewer mở ref, kiểm lại tenant authorization và quyền xem field nhạy cảm.
- Không đưa raw source vào URL query string, logs, error pages hoặc metrics labels cardinality cao.
- Có quy trình redaction/dedup, deletion request, retention và legal hold rõ.
- Không gọi MD5/SHA256 không salt trên email/phone là “ẩn danh”; small-domain identifiers có thể đoán.
- Nếu phải kiểm integrity, dùng source-native signed metadata hoặc keyed digest phù hợp với chính sách và quản lý keys.

### 12.2. Phân quyền theo vai trò và tenant

| Vai trò | Quyền nên cân nhắc |
| --- | --- |
| **Data quality service** | Ghi run/verdict/finding và đọc input được phân quyền; không tự sửa nghiệp vụ. |
| **Data steward** | Xem findings/related evidence cho scope phụ trách, gán reason/adjudication. |
| **Business owner** | Phê duyệt rule/threshold/exception và publish risk trong phạm vi. |
| **On-call operator** | Xem run health và safe metadata, kích hoạt replay/correction; không nhất thiết được xem PII. |
| **Consumer** | Xem trạng thái gate, approved aggregate và correction manifest; không mặc định thấy raw samples. |
| **Auditor** | Read-only historical lineage với retention và purpose controls. |

Trong PostgreSQL production, có thể dùng **RLS**, views đã masking, scoped roles, KMS và audit extensions tùy kiến trúc; **không copy lệnh TEMP trong bài rồi cho là đã bảo vệ tenant isolation**. Các kiểm soát thực cần threat model và test vượt quyền, kể cả indirect leakage qua counts/labels.

### 12.3. Retention không được phá tính tái lập

Một chính sách có thể có các lớp khác nhau:

- **Run summary và quality decisions:** giữ theo yêu cầu audit/business contract.
- **Rule verdict/finding metadata:** giữ đủ để tái lập và RCA; partition/TTL có kiểm soát.
- **Raw payload/reference blobs:** thời hạn ngắn hơn nếu nhạy cảm; encryption, ACL và legal holds.
- **Error samples:** giới hạn mục đích reviewer, purge khi hết hạn, không lưu bản sao ngoài ý muốn.
- **Source manifest/offsets/version hashes:** đủ để xác minh historical completeness và lineage.
- **Correction/consumer acknowledgement:** giữ theo nghĩa vụ dữ liệu tài chính/contract.

Khi không thể giữ payload gốc vì yêu cầu bảo mật, lưu **bằng chứng thay thế có thẩm quyền** (versioned source attestations, signed hashes hoặc redacted canonical features) và công bố **giới hạn replay**. Không hứa “reproducible forever” nếu required inputs đã bị xóa hợp lệ.

### 12.4. Bảo đảm tính bất biến thật sự cần nhiều hơn PRIMARY KEY

PRIMARY KEY chỉ chống hai rows cùng key, **không ngăn UPDATE hoặc DELETE**. Muốn write-once/tamper-resistant cần thiết kế storage, roles, append-only enforcement, WORM/retention, transaction log, approvals, audit integrity và separation of duties. **`dq_rule_results` là mô phỏng append-only vì bài không thực thi UPDATE/DELETE trên bảng**, không có nghĩa bảng TEMP vốn bất biến.

---

## 13. Idempotency, crash recovery và versioning

### 13.1. Cùng run ID: replay giống hệt hay conflict?

| Tình huống | Xử lý an toàn |
| --- | --- |
| Retry gửi lại **y hệt** một verdict row | Cho phép no-op **sau** khi xác minh cùng source/rule/evidence/version. |
| Cùng key nhưng verdict/reason khác | **CONFLICT**, HOLD và mở incident; không silently overwrite. |
| Source correction cùng event ID | **Run mới** gắn source revision mới, không sửa R1. |
| Rule predicate/threshold đổi | Rule version mới và run mới, lưu old/new outcomes. |
| Reference snapshot đổi | Run/evidence version mới, invalidate affected child checks. |
| CDC delete/tombstone | Retract active state, lưu deletion evidence và re-evaluate related groups. |
| Crash sau ghi verdict, trước ghi findings | Không nâng run state; retry idempotent hoặc rebuild atomically. |
| Crash sau checkpoint, trước ghi output | Phải recover/replay từ checkpoint nhất quán, không mất output. |

### 13.2. Tránh dùng `ON CONFLICT DO NOTHING` một cách mù quáng

Ví dụ **kiểm conflict trước retry** với cùng persisted key:

~~~sql
-- Kiểm nếu view recomputed cho RUNNING attempts
-- khác persisted verdicts. Sau RECONCILED, muốn replay
-- phải tạo attempt/run mới hoặc truy cập snapshot
-- bằng engine độc lập, không tái dùng view đã filter state.
SELECT
    old.run_id,old.tenant_id,old.event_id,old.rule_id,
    old.verdict AS persisted_verdict,
    new.verdict AS recomputed_verdict,
    old.reason_code AS persisted_reason,
    new.reason_code AS recomputed_reason
FROM dq_rule_results old
JOIN dq_computed_verdicts new
  ON new.run_id=old.run_id
 AND new.tenant_id=old.tenant_id
 AND new.event_id=old.event_id
 AND new.rule_id=old.rule_id
WHERE old.verdict IS DISTINCT FROM new.verdict
   OR old.reason_code IS DISTINCT FROM new.reason_code
   OR old.source_revision<>new.source_revision
   OR old.source_record_ref IS DISTINCT FROM
      new.source_record_ref;
~~~

**Sau phần 11.2**, R1/R2 đã RECONCILED nên view `dq_computed_verdicts` không trả rows; query ở trên chỉ minh họa **kỹ thuật so conflict khi run vẫn ở RUNNING**, không phải một retroactive replay proof sau khi chạy hết bài. Để test sau completion, phải chạy evaluator độc lập trên source snapshots dưới run ID/attempt mới và so exact output sets/fields. Không gọi kết quả 0 rows là “verified replay” nếu thực tế không có rows để so.

### 13.3. Transaction outline cho production

~~~text
BEGIN TRANSACTION
  1. Claim run ID + fixed source snapshot/manifest/version
  2. Validate expected scope and reference finality
  3. Stage event-rule verdicts with unique immutable keys
  4. Compare staged conflicts against committed rows
  5. Persist every verdict and full verified finding set
  6. Build risk-ranked investigation samples
  7. Reconcile exact expected IDs and rule assignments
  8. Persist coverage/run summary and publication gate
  9. Append audit event / outbox for consumer notifications
 10. Commit data, checkpoint and run state consistently
COMMIT
~~~

Trong hệ phân tán khó có một transaction xuyên DB/Kafka/object store, nên cần **outbox/inbox, idempotent sinks, checkpoint fencing, retry và independent reconciliation**. Đừng tuyên bố exactly-once chỉ vì PK chặn insert duplicate; duplicate source effects hoặc lost notification vẫn có thể xảy ra.

## 14. Java 17: đánh giá độc lập và kiểm tra truy vết

Chương trình dưới đây dùng **Java 17 và thư viện chuẩn**, tự dựng 12 logical orders ở hai snapshots, phát **verdicts**, **findings** và **sample events** theo cùng policy, nhưng **không đọc kết quả SQL**. Mục đích là kiểm chéo logic và những bất biến quan trọng, không phải thay thế PostgreSQL, nguồn truth hay hệ quản lý audit production.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public class TraceableQualityResultLedger {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    record Rule(
        String id,String dimension,boolean hard
    ) {}

    record Order(
        String snapshot,String tenant,String eventId,
        int sourceRevision,String businessKey,
        String customerId,BigDecimal amount,
        BigDecimal ledgerAmount,String currency,
        Instant eventAt,Instant receivedAt,
        String sourceRef
    ) {}

    record Outcome(Verdict verdict,String reason) {}

    record Result(
        String run,String tenant,String eventId,
        String ruleId,Verdict verdict,String reason,
        int sourceRevision,String sourceRef
    ) {}

    record Finding(
        String run,String tenant,String eventId,
        String ruleId,String reason,boolean hard,
        int sourceRevision,String sourceRef
    ) {}

    record Sample(
        String run,int rank,String tenant,
        String eventId,boolean hard,
        int findingCount,List<String> reasonRuleIds
    ) {}

    record Candidate(
        String run,String tenant,String eventId,
        boolean hard,int findingCount,
        List<String> reasonRuleIds
    ) {}

    static class Counts {
        int pass,fail,unknown,notApplicable;

        void add(Verdict v) {
            switch (v) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
            }
        }

        int total() {
            return pass+fail+unknown+notApplicable;
        }

        int eligible() {
            return pass+fail+unknown;
        }
    }

    static final List<Rule> RULES = List.of(
        new Rule(
            "CUSTOMER_REQUIRED","COMPLETENESS",false
        ),
        new Rule(
            "AMOUNT_POSITIVE","VALIDITY",true
        ),
        new Rule(
            "CURRENCY_ALLOWED","VALIDITY",false
        ),
        new Rule(
            "LEDGER_MATCH","ACCURACY",true
        ),
        new Rule(
            "CUSTOMER_FK","CONSISTENCY",false
        ),
        new Rule(
            "ORDER_KEY_UNIQUE","UNIQUENESS",false
        ),
        new Rule(
            "RECEIVED_ON_TIME","TIMELINESS",false
        )
    );

    static void require(boolean condition,String message) {
        if (!condition)
            throw new AssertionError(message);
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static String eventId(int n) {
        return String.format(
            java.util.Locale.ROOT,"E%02d",n
        );
    }

    static Order create(String snapshot,int n) {
        String tenant=n<=6 ? "A" : "B";
        String id=eventId(n);
        boolean corrected=snapshot.equals("S2")
            && (n==2 || n==3 || n==9);
        int revision=corrected ? 2 : 1;

        String businessKey=(n==5 || n==6)
            ? "A-DUP" : "ORD-"+id;

        String customer=n==2 && snapshot.equals("S1")
            ? null : n==10 ? "C999"
                : tenant.equals("A") ? "A01" : "B01";

        BigDecimal amount=n==3
                && snapshot.equals("S1")
            ? money("-20.00")
            : n==8 ? money("90.00")
            : money("100.00");

        String currency=n==9 && snapshot.equals("S1")
            ? "XXX" : "VND";

        Instant eventAt=Instant.parse(
            "2026-12-09T02:00:00Z"
        );
        Instant receivedAt=Instant.parse(
            n==11 ? "2026-12-09T02:25:00Z"
                  : "2026-12-09T02:05:00Z"
        );

        String sourceRef="record-ref:"+snapshot+":"
            +tenant+":"+id+":rev"+revision;

        return new Order(
            snapshot,tenant,id,revision,
            businessKey,customer,amount,money("100.00"),
            currency,eventAt,receivedAt,sourceRef
        );
    }

    static List<Order> sourceRows() {
        List<Order> rows=new ArrayList<>();
        for (String snapshot : List.of("S1","S2")) {
            for (int n=1;n<=12;n++) {
                rows.add(create(snapshot,n));
            }
        }
        return List.copyOf(rows);
    }

    static String key(Order e) {
        return e.snapshot()+"|"+e.tenant()
            +"|"+e.businessKey();
    }

    static Map<String,Integer> duplicateGroupSizes(
        List<Order> rows
    ) {
        Map<String,Integer> counts=new HashMap<>();
        for (Order e:rows)
            counts.merge(key(e),1,Integer::sum);
        return counts;
    }

    static Outcome out(Verdict v,String reason) {
        return new Outcome(v,reason);
    }

    static Outcome evaluate(
        Order e,Rule rule,
        Map<String,Integer> duplicateSizes,
        boolean referenceFinal
    ) {
        return switch (rule.id()) {
            case "CUSTOMER_REQUIRED" -> {
                boolean missing=e.customerId()==null
                    || e.customerId().trim().isEmpty();
                yield missing
                    ? out(Verdict.FAIL,"REQUIRED_ID_MISSING")
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "AMOUNT_POSITIVE" -> {
                boolean invalid=e.amount()==null
                    || e.amount().signum()<=0;
                yield invalid
                    ? out(Verdict.FAIL,"AMOUNT_NOT_POSITIVE")
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "CURRENCY_ALLOWED" -> {
                boolean invalid=e.currency()==null
                    || !Set.of("VND","USD")
                        .contains(e.currency());
                yield invalid
                    ? out(Verdict.FAIL,"CURRENCY_NOT_ALLOWED")
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "LEDGER_MATCH" -> {
                if (e.ledgerAmount()==null)
                    yield out(
                        Verdict.UNKNOWN,
                        "LEDGER_EVIDENCE_MISSING"
                    );
                boolean mismatch=e.amount()==null
                    || e.amount().compareTo(
                        e.ledgerAmount()
                    )!=0;
                yield mismatch
                    ? out(
                        Verdict.FAIL,
                        "AMOUNT_LEDGER_MISMATCH"
                    )
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "CUSTOMER_FK" -> {
                if (e.customerId()==null
                        || e.customerId().trim().isEmpty())
                    yield out(
                        Verdict.NOT_APPLICABLE,
                        "NO_PARENT_KEY_TO_CHECK"
                    );
                if (!referenceFinal)
                    yield out(
                        Verdict.UNKNOWN,
                        "REFERENCE_NOT_FINAL"
                    );
                boolean parentExists =
                    e.tenant().equals("A")
                    && e.customerId().equals("A01")
                    || e.tenant().equals("B")
                    && e.customerId().equals("B01");
                yield parentExists
                    ? out(Verdict.PASS,"CHECK_OK")
                    : out(Verdict.FAIL,"PARENT_NOT_FOUND");
            }

            case "ORDER_KEY_UNIQUE" ->
                duplicateSizes.getOrDefault(key(e),0)>1
                    ? out(
                        Verdict.FAIL,
                        "DUPLICATE_ORDER_KEY"
                    )
                    : out(Verdict.PASS,"CHECK_OK");

            case "RECEIVED_ON_TIME" ->
                e.receivedAt().isAfter(
                    e.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                )
                    ? out(
                        Verdict.FAIL,
                        "SLA_LATE_ARRIVAL"
                    )
                    : out(Verdict.PASS,"CHECK_OK");

            default -> throw new IllegalArgumentException(
                "UNKNOWN_RULE_"+rule.id()
            );
        };
    }

    static String runId(String snapshot) {
        return snapshot.equals("S1") ? "R1" : "R2";
    }

    static List<Result> verdicts(
        List<Order> rows,
        Map<String,Integer> groupSizes
    ) {
        List<Result> result=new ArrayList<>();
        for (Order e:rows) {
            for (Rule rule:RULES) {
                Outcome outcome=evaluate(
                    e,rule,groupSizes,true
                );
                result.add(new Result(
                    runId(e.snapshot()),
                    e.tenant(),e.eventId(),rule.id(),
                    outcome.verdict(),outcome.reason(),
                    e.sourceRevision(),e.sourceRef()
                ));
            }
        }
        return List.copyOf(result);
    }

    static List<Finding> findings(List<Result> rows) {
        Map<String,Boolean> hardByRule=
            new HashMap<>();
        for (Rule r:RULES)
            hardByRule.put(r.id(),r.hard());

        List<Finding> findings=new ArrayList<>();
        for (Result r:rows) {
            if (r.verdict()!=Verdict.FAIL) continue;
            findings.add(new Finding(
                r.run(),r.tenant(),r.eventId(),
                r.ruleId(),r.reason(),
                hardByRule.get(r.ruleId()),
                r.sourceRevision(),r.sourceRef()
            ));
        }
        return List.copyOf(findings);
    }

    static List<Sample> samples(
        List<Finding> allFindings
    ) {
        Map<String,List<Finding>> byRunEvent=
            new TreeMap<>();

        for (Finding f:allFindings) {
            String k=f.run()+"|"+f.tenant()
                    +"|"+f.eventId();
            byRunEvent.computeIfAbsent(
                k,x->new ArrayList<>()
            ).add(f);
        }

        Map<String,List<Candidate>> byRun=
            new TreeMap<>();

        for (List<Finding> group:byRunEvent.values()) {
            Finding first=group.get(0);
            List<String> reasons=group.stream()
                .map(Finding::ruleId)
                .sorted().toList();

            Candidate c=new Candidate(
                first.run(),first.tenant(),
                first.eventId(),
                group.stream().anyMatch(Finding::hard),
                group.size(),reasons
            );
            byRun.computeIfAbsent(
                c.run(),x->new ArrayList<>()
            ).add(c);
        }

        List<Sample> chosen=new ArrayList<>();
        for (Map.Entry<String,List<Candidate>>
                entry:byRun.entrySet()) {
            List<Candidate> ranked=entry.getValue();
            ranked.sort((a,b)->{
                int cmp=Boolean.compare(
                    b.hard(),a.hard()
                );
                if (cmp!=0) return cmp;

                cmp=Integer.compare(
                    b.findingCount(),a.findingCount()
                );
                if (cmp!=0) return cmp;

                cmp=a.tenant().compareTo(b.tenant());
                if (cmp!=0) return cmp;

                return a.eventId().compareTo(
                    b.eventId()
                );
            });

            for (int i=0;i<Math.min(3,ranked.size());i++) {
                Candidate c=ranked.get(i);
                chosen.add(new Sample(
                    c.run(),i+1,c.tenant(),
                    c.eventId(),c.hard(),
                    c.findingCount(),c.reasonRuleIds()
                ));
            }
        }
        return List.copyOf(chosen);
    }

    static Counts counts(
        List<Result> results,String run,String tenant
    ) {
        Counts c=new Counts();
        for (Result r:results) {
            if (r.run().equals(run)
                    && (tenant==null
                        || r.tenant().equals(tenant)))
                c.add(r.verdict());
        }
        return c;
    }

    static int hardFindings(
        List<Finding> findings,
        String run,String tenant
    ) {
        return (int)findings.stream()
            .filter(f->f.run().equals(run)
                && f.tenant().equals(tenant)
                && f.hard())
            .count();
    }

    static void checkScope(
        List<Result> results,
        List<Finding> findings,
        String run,String tenant,
        int pass,int fail,int na,int hard
    ) {
        Counts c=counts(results,run,tenant);
        require(
            c.pass==pass && c.fail==fail
            && c.unknown==0 && c.notApplicable==na
            && c.total()==42,
            "SCOPE_COUNTER_"+run+"_"+tenant
        );
        require(
            hardFindings(findings,run,tenant)==hard,
            "SCOPE_HARD_"+run+"_"+tenant
        );
    }

    static void checkRule(
        List<Result> results,String run,
        String ruleId,int pass,int fail,int na
    ) {
        Counts c=new Counts();
        for (Result r:results)
            if (r.run().equals(run)
                    && r.ruleId().equals(ruleId))
                c.add(r.verdict());

        require(
            c.pass==pass && c.fail==fail
            && c.unknown==0 && c.notApplicable==na
            && c.total()==12,
            "RULE_COUNTER_"+run+"_"+ruleId
        );
    }

    static int affectedIds(
        List<Finding> findings,String run
    ) {
        return (int)findings.stream()
            .filter(f->f.run().equals(run))
            .map(Finding::eventId)
            .distinct().count();
    }

    public static void main(String[] args) {
        List<Order> source=sourceRows();
        Map<String,Integer> duplicates=
            duplicateGroupSizes(source);
        List<Result> results=verdicts(source,duplicates);
        List<Finding> findings=findings(results);
        List<Sample> samples=samples(findings);

        require(source.size()==24,"SOURCE_SNAPSHOTS");
        require(RULES.size()==7,"RULE_CATALOG");
        require(results.size()==168,"RESULT_COUNT");

        Set<String> resultKeys=new HashSet<>();
        for (Result r:results) {
            String key=r.run()+"|"+r.tenant()
                +"|"+r.eventId()+"|"+r.ruleId();
            require(
                resultKeys.add(key),
                "DUPLICATE_EVENT_RULE_KEY"
            );
        }

        Counts r1=counts(results,"R1",null);
        Counts r2=counts(results,"R2",null);
        require(
            r1.total()==84 && r1.pass==74
            && r1.fail==9 && r1.unknown==0
            && r1.notApplicable==1,
            "R1_TOTALS"
        );
        require(
            r2.total()==84 && r2.pass==79
            && r2.fail==5 && r2.unknown==0
            && r2.notApplicable==0,
            "R2_TOTALS"
        );

        require(
            affectedIds(findings,"R1")==8
            && affectedIds(findings,"R2")==5,
            "DISTINCT_AFFECTED"
        );

        checkScope(results,findings,"R1","A",36,5,1,2);
        checkScope(results,findings,"R1","B",38,4,0,1);
        checkScope(results,findings,"R2","A",40,2,0,0);
        checkScope(results,findings,"R2","B",39,3,0,1);

        // Golden: mỗi run có 12 evaluations cho từng rule.
        checkRule(
            results,"R1","CUSTOMER_REQUIRED",11,1,0
        );
        checkRule(
            results,"R1","AMOUNT_POSITIVE",11,1,0
        );
        checkRule(
            results,"R1","CURRENCY_ALLOWED",11,1,0
        );
        checkRule(
            results,"R1","LEDGER_MATCH",10,2,0
        );
        checkRule(
            results,"R1","CUSTOMER_FK",10,1,1
        );
        checkRule(
            results,"R1","ORDER_KEY_UNIQUE",10,2,0
        );
        checkRule(
            results,"R1","RECEIVED_ON_TIME",11,1,0
        );

        checkRule(
            results,"R2","CUSTOMER_REQUIRED",12,0,0
        );
        checkRule(
            results,"R2","AMOUNT_POSITIVE",12,0,0
        );
        checkRule(
            results,"R2","CURRENCY_ALLOWED",12,0,0
        );
        checkRule(
            results,"R2","LEDGER_MATCH",11,1,0
        );
        checkRule(
            results,"R2","CUSTOMER_FK",11,1,0
        );
        checkRule(
            results,"R2","ORDER_KEY_UNIQUE",10,2,0
        );
        checkRule(
            results,"R2","RECEIVED_ON_TIME",11,1,0
        );

        require(samples.size()==6,"SAMPLE_ROWS");
        List<String> r1Sample=samples.stream()
            .filter(s->s.run().equals("R1"))
            .map(Sample::eventId).toList();
        List<String> r2Sample=samples.stream()
            .filter(s->s.run().equals("R2"))
            .map(Sample::eventId).toList();

        require(
            r1Sample.equals(List.of("E03","E08","E02")),
            "R1_RISK_SAMPLE"
        );
        require(
            r2Sample.equals(List.of("E08","E05","E06")),
            "R2_RISK_SAMPLE"
        );

        int r1SampleFindings=samples.stream()
            .filter(s->s.run().equals("R1"))
            .mapToInt(Sample::findingCount).sum();
        int r2SampleFindings=samples.stream()
            .filter(s->s.run().equals("R2"))
            .mapToInt(Sample::findingCount).sum();

        require(
            r1SampleFindings==4
            && r2SampleFindings==3,
            "SAMPLE_REFERENCES"
        );

        // E03: hai FAIL ở R1, không còn FAIL ở R2.
        require(
            findings.stream().filter(
                f->f.run().equals("R1")
                    && f.eventId().equals("E03")
            ).count()==2,
            "E03_MULTI_RULE"
        );
        require(
            findings.stream().noneMatch(
                f->f.run().equals("R2")
                    && f.eventId().equals("E03")
            ),
            "E03_CORRECTION"
        );

        // Source correction: chỉ E02/E03/E09 có revision2.
        List<String> revisions=source.stream()
            .filter(o->o.snapshot().equals("S2")
                    && o.sourceRevision()==2)
            .map(Order::eventId).sorted().toList();
        require(
            revisions.equals(List.of("E02","E03","E09")),
            "CORRECTION_REVISIONS"
        );

        // Thiếu truth/ref => UNKNOWN, không PASS giả.
        Order original=create("S1",1);
        Order withoutLedger=new Order(
            original.snapshot(),original.tenant(),
            original.eventId(),original.sourceRevision(),
            original.businessKey(),original.customerId(),
            original.amount(),null,original.currency(),
            original.eventAt(),original.receivedAt(),
            original.sourceRef()
        );

        Rule ledger=RULES.stream().filter(
            r->r.id().equals("LEDGER_MATCH")
        ).findFirst().orElseThrow();

        Rule fk=RULES.stream().filter(
            r->r.id().equals("CUSTOMER_FK")
        ).findFirst().orElseThrow();

        require(
            evaluate(
                withoutLedger,ledger,duplicates,true
            ).verdict()==Verdict.UNKNOWN,
            "LEDGER_UNKNOWN_NOT_PASS"
        );
        require(
            evaluate(
                original,fk,duplicates,false
            ).verdict()==Verdict.UNKNOWN,
            "REF_UNKNOWN_NOT_PASS"
        );
        require(
            evaluate(
                create("S1",2),fk,duplicates,true
            ).verdict()==Verdict.NOT_APPLICABLE,
            "FK_MISSING_KEY_MUST_BE_NA"
        );

        System.out.printf(
            "R1 events=12 verdicts=%d PASS=%d FAIL=%d "
            +"NA=%d affected=%d samples=%d linked=%d%n",
            r1.total(),r1.pass,r1.fail,
            r1.notApplicable,affectedIds(findings,"R1"),
            r1Sample.size(),r1SampleFindings
        );
        System.out.printf(
            "R2 events=12 verdicts=%d PASS=%d FAIL=%d "
            +"NA=%d affected=%d samples=%d linked=%d%n",
            r2.total(),r2.pass,r2.fail,
            r2.notApplicable,affectedIds(findings,"R2"),
            r2Sample.size(),r2SampleFindings
        );
        System.out.println(
            "ALL_TRACEABILITY_FIXTURE_CHECKS_PASS"
        );
    }
}
~~~

### 14.1. Output Java 17 kỳ vọng

~~~text
R1 events=12 verdicts=84 PASS=74 FAIL=9 NA=1 affected=8 samples=3 linked=4
R2 events=12 verdicts=84 PASS=79 FAIL=5 NA=0 affected=5 samples=3 linked=3
ALL_TRACEABILITY_FIXTURE_CHECKS_PASS
~~~

Java kiểm **độc lập các số đếm trước/sau correction**, bốn tenant/run scopes, đủ 14 cặp run×rule, các nguồn revision2 và sample rank. Code không thực sự ghi vào PostgreSQL hoặc chứng nhận truth nguồn; chức năng lưu/đọc lại/supersession có thể dùng golden cases này như **đầu vào cho integration test**. Trong production cần bổ sung schema contract, source identities xuyên partitions, quyền truy cập evidence, fail recovery và consistency giữa SQL/Java.

### 14.2. Những bất biến cần so ở mức record, không chỉ tổng

- `(snapshot_id,tenant_id,event_id,source_revision)` từ Java phải bằng source snapshot của SQL.
- `(run_id,tenant_id,event_id,rule_id,verdict,reason)` phải khớp từng row.
- Với `LEDGER_MATCH`, NULL truth phải UNKNOWN và `BigDecimal.compareTo` phải so đúng currency/scale.
- Với `CUSTOMER_FK`, thiếu key ⇒ N/A; reference chưa final ⇒ UNKNOWN; key không tồn tại trên master final ⇒ FAIL.
- Với `ORDER_KEY_UNIQUE`, group size theo **snapshot và tenant**, không chỉ order-key text.
- Với `RECEIVED_ON_TIME`, timezone UTC của Java phải tương ứng `09:00+07` ở PostgreSQL.
- Với samples, phải khớp **selected event IDs và toàn bộ reasonRuleIds**, không chỉ sample count.
- Với findings, một event có thể có nhiều violations; không nhân `affected_event_count`.
- Với run, phải kiểm expected event×rule coverage và source manifest; 0 findings **không** tự bảo đảm job đã chạy.

Nếu Java và SQL cùng sai business definition, chúng vẫn có thể khớp. Vì vậy test truth phải có **business owner/reference authority** độc lập, không chỉ hai chương trình đồng thuận.

---

## 15. Giám sát chất lượng của chính hệ thống lưu kết quả

### 15.1. Bốn lớp chỉ số

| Lớp | Metric | Khi nào báo động |
| --- | --- | --- |
| **Source/coverage** | expected IDs vs observed IDs, missing manifests, CDC gaps, late source versions | Nhận dữ liệu nhưng không đủ source evidence. |
| **Rule execution** | expected event×rule vs persisted verdict, unknown_count, rule version drift | Rule thất bại, timeout, bị bỏ qua hoặc tính sai scope. |
| **Evidence storage** | persisted findings vs FAIL verdicts, sample refs missing, write/retry conflicts, audit lag | Đã đánh giá nhưng mất findings hoặc truy vết đứt đoạn. |
| **Outcome/remediation** | hard findings, affected keys, quarantine age, correction cycle time, consumer ACK lag | Lỗi thật chưa xử lý hoặc consumer vẫn sử dụng revision sai. |

### 15.2. Mẫu truy vấn cảnh báo thiếu findings/samples

~~~sql
WITH finding_counts AS (
    SELECT run_id,COUNT(*) AS finding_rows
    FROM dq_findings GROUP BY run_id
),
verdict_fail_counts AS (
    SELECT
        run_id,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS fail_verdicts
    FROM dq_rule_results
    GROUP BY run_id
),
sample_counts AS (
    SELECT
        run_id,
        COUNT(*) AS sample_events,
        COALESCE(SUM(finding_count),0)
            AS linked_findings
    FROM dq_error_samples
    GROUP BY run_id
)
SELECT
    r.run_id,
    COALESCE(f.finding_rows,0) AS persisted_findings,
    COALESCE(v.fail_verdicts,0) AS evaluated_failures,
    COALESCE(s.sample_events,0) AS sampled_events,
    COALESCE(s.linked_findings,0) AS sampled_findings,
    CASE
        WHEN COALESCE(f.finding_rows,0)
             <>COALESCE(v.fail_verdicts,0)
            THEN 'ALERT_FINDING_LOSS'
        WHEN COALESCE(s.linked_findings,0)
             >COALESCE(f.finding_rows,0)
            THEN 'ALERT_SAMPLE_LINEAGE'
        ELSE 'STORAGE_COUNTERS_RECONCILED'
    END AS storage_state
FROM dq_run_registry r
LEFT JOIN finding_counts f
  ON f.run_id=r.run_id
LEFT JOIN verdict_fail_counts v
  ON v.run_id=r.run_id
LEFT JOIN sample_counts s
  ON s.run_id=r.run_id
ORDER BY r.run_id;
~~~

Kỳ vọng cả R1/R2 `STORAGE_COUNTERS_RECONCILED`. Đây chỉ là **counter-level guardrail**; sai mapping refs vẫn có thể lọt khi counts bằng nhau. Cần exact set diff, checksums và kiểm integrity/audit độc lập.

### 15.3. Chỉ số SLA phục vụ hoạt động

Theo dõi:

- `time_to_detect`: source event đến lúc phát finding.
- `time_to_persist`: verdict tính xong đến khi append vào ledger.
- `time_to_quarantine`: FAIL xác minh đến khi record bị giữ.
- `time_to_correct`: finding đến source revision mới được duyệt.
- `time_to_verify`: correction đến khi new run đối soát PASS/approved exception.
- `consumer_ack_lag`: corrected release đến consumer xác nhận.
- `late_event_fraction` và `reference_staleness`.
- `orphan_sample_refs`, `missing_manifest_scopes`, `rule_execution_coverage`.
- `audit_integrity_checks` và retention violations.

Không biến một incident thành “đã giải quyết” chỉ vì R2 có ít findings. Có thể consumer đã nhận source S1, vẫn phải gửi correction/retraction và kiểm ACK.

## 16. Runbook: truy vết và khắc phục bốn tình huống

### 16.1. Tình huống A — R1 có 9 findings, R2 còn 5

**Dấu hiệu:** Dashboard báo `FAIL 9→5` sau correction; business owner hỏi “những lỗi nào đã được sửa, dữ liệu cũ từng đi đâu?”.

Thao tác:

1. Ghim `run_id=R1/R2`, source `S1/S2`, rule version `v1` và reference snapshot.
2. Kiểm source manifest 12 expected IDs ở cả hai, bốn tenant/snapshot manifests đều final.
3. So kết quả `dq_rule_results` và `dq_findings`, **không** chỉ tổng count.
4. Dùng full outer join phần 10.4 để phân loại **4 resolved / 5 still failing / 0 new**.
5. Xác nhận E02/E03/E09 có `source_revision 1→2`, không phải bị lọc mất khỏi báo cáo.
6. Với E03, xác nhận cả `AMOUNT_POSITIVE` và `LEDGER_MATCH` đã PASS theo source/ledger authority.
7. Với E08/E10/E11, giữ incident OPEN và chưa đổi thành resolved.
8. Với E05/E06, xác nhận duplicate key ở tenant A vẫn còn.
9. Kiểm bản S1 từng được consumer nào nhận; nếu có, phát correction/restatement có version.
10. Ghi owner approval, consumer ACK và lịch sử SLA. Không xóa findings R1.

**Đầu ra cần có:** bảng chuyển trạng thái theo exact keys, danh sách refs của 3 corrections, affected consumer set và open-issue backlog.

### 16.2. Tình huống B — mẫu lỗi có 3 records nhưng dashboard báo 9 findings

**Dấu hiệu:** Reviewer nhìn gói sample R1 gồm E03/E08/E02, hỏi vì sao chỉ thấy 3 records trong khi full report nói 9 errors.

Thao tác:

1. Xác nhận `selection_policy=RISK_RANKED_V1`, quota 3 affected events/run.
2. Kiểm sample rows có key riêng theo **run/tenant/event**.
3. Mở `reason_rule_ids` và `finding_refs` cho từng event.
4. E03 mang **hai findings**, vì vậy 3 sample events liên kết **4 findings**.
5. Kiểm tất cả 9 findings vẫn tồn tại trong `dq_findings`.
6. Truy vấn full findings không có sample để bổ sung xử lý phần còn lại.
7. Đưa nhãn rõ **SAMPLED_FOR_TRIAGE**, không dùng để suy tỷ lệ population.
8. Kiểm ACL nguồn khi mở record ref; không gửi payload thô cho group chat.
9. Giữ `sample_version` nếu thay đổi ranking/quota.
10. Mở rộng quota bằng quyết định review, không “xóa bớt” full findings.

### 16.3. Tình huống C — tham chiếu chưa finalized nhưng engine lưu PASS

**Dấu hiệu:** Một record có customer ID nhưng nguồn master chưa chốt, song `CUSTOMER_FK` được ghi PASS hoặc FAIL xác minh.

Thao tác:

1. Kiểm `reference_snapshot_id` và `finalized_at` so với `assessment_as_of`.
2. Kiểm source event_time, valid_from/valid_to của parent và tenant.
3. Nếu reference chưa final, trả **UNKNOWN/REFERENCE_NOT_FINAL**, không tự PASS/FAIL.
4. Kiểm có một hoặc nhiều candidates trong temporal reference; ambiguous phải giữ riêng.
5. Xác định bao nhiêu verdict bị ảnh hưởng; không chỉ một record mẫu.
6. Giữ run `HOLD_EVIDENCE` nếu required rule chưa được xác minh.
7. Khi master finalized, tạo **run/version mới**, không sửa verdict cũ thành PASS.
8. Kiểm exact event×rule comparison, source/source revision unchanged.
9. Báo source/reference owners nếu có CDC gap/late master delivery.
10. Ghi correction decision và audit rõ người/nguồn chứng nhận.

### 16.4. Tình huống D — retry khiến findings bị ghi hai lần

**Dấu hiệu:** Một job crash sau ghi một phần verdict/finding và được chạy lại với cùng ID.

Thao tác:

1. Khóa nguồn bằng `run_id + snapshot/ref/policy/evaluator version`.
2. Phân biệt retry **cùng nội dung** với re-evaluation ra verdict khác.
3. Kiểm PK `(run_id,tenant_id,event_id,rule_id)` và source revision.
4. Nếu row giống hệt, có thể no-op write sau khi so checksum/evidence.
5. Nếu khác reason/verdict/source ref, trả **CONFLICT**, không dùng upsert che sai.
6. Kiểm finding count khớp FAIL verdict count; không sót một nửa transaction.
7. Kiểm sample refs còn trỏ đúng full findings.
8. Nâng checkpoint/run state **sau** khi output và audit/outbox được commit.
9. Đối soát source manifest + exact event×rule expected set.
10. Nếu không thể chứng minh nhất quán, rebuild từ immutable source snapshot dưới run mới và lưu incident.

**Không gọi một hệ thống “exactly-once” chỉ vì `UNIQUE` ngăn duplicate rows**. Phải thử cả source duplicates, partial writes, sink retry, DB crash và external consumer notifications.

---

## 17. Golden tests, property tests và mutation tests

### 17.1. Golden cases

| Case | Dữ liệu / lỗi giả lập | Kết quả cần giữ |
| --- | --- | --- |
| G01 | S1 có 12 IDs, A/B mỗi 6. | Source manifest exact keys khớp. |
| G02 | S2 có cùng IDs, ba revisions tăng. | Không đếm thành 24 business orders. |
| G03 | Bảy rules áp với 12 events mỗi run. | Mỗi run 84 verdict rows. |
| G04 | E02 S1 không có customer_id. | CUSTOMER_REQUIRED FAIL, CUSTOMER_FK N/A. |
| G05 | E02 S2 đã có A01. | Cả required và FK PASS. |
| G06 | E03 S1 amount -20/ledger100. | Hai P0 findings, một affected event. |
| G07 | E03 S2 amount100. | Hai P0 failures R1→R2 resolved. |
| G08 | E08 amount90/ledger100 ở cả hai. | LEDGER_MATCH FAIL trong R1/R2. |
| G09 | E09 S1 currency XXX, S2 VND. | Currency FAIL→PASS, revision2. |
| G10 | E10 customer C999 thuộc B. | FK FAIL trên master final. |
| G11 | E05/E06 cùng business key A-DUP. | Hai uniqueness violations mỗi run. |
| G12 | E11 nhận 09:25, event 09:00. | Timeliness FAIL cả hai runs. |
| G13 | Reference chưa final. | FK UNKNOWN, không PASS/FAIL giả. |
| G14 | Ledger truth NULL. | Accuracy UNKNOWN, không PASS tự động. |
| G15 | S1 full counters. | PASS74, FAIL9, N/A1, UNKNOWN0. |
| G16 | S2 full counters. | PASS79, FAIL5, N/A0, UNKNOWN0. |
| G17 | Gộp verdicts của hai runs. | 168 rows, FAIL14, PASS153. |
| G18 | S1 distinct affected event IDs. | 8 IDs, không phải 9. |
| G19 | S2 distinct affected event IDs. | 5 IDs. |
| G20 | R1/A findings. | 5 findings, 4 affected, hard2. |
| G21 | R1/B findings. | 4 findings, 4 affected, hard1. |
| G22 | R2/A findings. | 2 findings, 2 affected, hard0. |
| G23 | R2/B findings. | 3 findings, 3 affected, hard1. |
| G24 | Mẫu R1. | E03,E08,E02, 4 linked findings. |
| G25 | Mẫu R2. | E08,E05,E06, 3 linked findings. |
| G26 | E03 có hai reasons nhưng một sample record. | Không tạo duplicate sample ID. |
| G27 | Mẫu chỉ giữ 3 events/R1. | All 9 full findings vẫn tồn tại. |
| G28 | R1→R2 finding transitions. | RESOLVED4, STILL_FAILING5, NEW0. |
| G29 | R2/A không có hard fail, vẫn có duplicates. | HOLD_RECORD_QUARANTINE. |
| G30 | R1/A,R1/B,R2/B có hard failures. | BLOCK_PUBLISH. |
| G31 | Một expected event không có result. | Source/rule coverage HOLD. |
| G32 | Một verdict bị ghi hai lần. | PK hoặc duplicate check FAIL. |
| G33 | Một finding bị thiếu dù FAIL verdict tồn tại. | Finding-loss reconciliation FAIL. |
| G34 | Sample có ref sang tenant khác. | ACL/lineage test FAIL. |
| G35 | Expected manifest array chứa duplicate ID. | Manifest duplicate check FAIL. |
| G36 | Rule v2 replay trên S1. | Run mới, giữ R1/v1 immutable. |
| G37 | Retry cùng key nhưng reason khác. | Conflict/HOLD, không overwrite. |
| G38 | Consumer đã nhận S1. | Correction/ACK vẫn cần sau S2. |
| G39 | Data subject deletion hợp lệ. | Raw payload retention xử lý, audit metadata theo policy. |
| G40 | Missing evidence nhưng zero findings. | Không được tự PASS_FULL. |
| G41 | Reference join có hai active parents. | Ambiguity/fanout được phát hiện. |
| G42 | Record có sensitive ID. | Error sample dùng opaque reference và ACL. |
| G43 | State RECONCILED nhưng hard findings. | Gate vẫn có thể BLOCK. |
| G44 | E11 được sửa payload muộn. | Không xóa timeliness breach lịch sử. |

Các ca G01–G30 được phản ánh bởi fixture, SQL và Java; những ca còn lại là **yêu cầu kiểm thử production**, không tuyên bố đã có môi trường tích hợp hay đã chạy hết.

### 17.2. Bất biến nên bảo vệ bằng constraint/test

- **No duplicate outcome:** tối đa một verdict cho mỗi `(run_id,tenant_id,event_id,rule_id)`.
- **Conservation:** `PASS+FAIL+UNKNOWN+N/A = expected evaluated units` khi rule scope đầy đủ.
- **Scope coverage:** source manifest exact IDs khớp observed, không chỉ count.
- **Finding subset:** mọi finding phải trỏ tới một verdict **FAIL** cùng version.
- **Sample subset:** mọi sample phải trỏ tới affected event trong cùng run/tenant.
- **Reason completeness:** sample giữ đủ reason/finding references của event đã chọn.
- **No cross-run overwrite:** R2 không xóa lịch sử R1.
- **Correction identity:** thay source revision không tạo business event mới.
- **Version consistency:** không đổi policy v1 nhưng giữ cùng version string.
- **Missing evidence handling:** UNKNOWN/HOLD, không dùng 0 FAIL suy PASS.
- **Hard veto:** verified P0 FAIL không thể bị điểm trung bình che.
- **Audit lineage:** mỗi run/decision/correction có actor, timestamp, immutable reference.
- **Privacy:** sample/ref không rò raw PII; kiểm quyền khi dereference.
- **Recovery:** checkpoint nhất quán với persisted results và outbox.

### 17.3. Mutation tests — sai mà vẫn rất dễ lọt

Cố tình thay đổi để golden tests phải bắt lỗi:

1. Đổi `COUNT(DISTINCT event_id)` thành `COUNT(*)` trong affected count ⇒ R1 báo 9 thay vì 8.
2. Xóa `run_id` khỏi PK findings ⇒ R1/R2 giẫm lên nhau.
3. Chọn top 3 **finding rows** thay vì **event identities** ⇒ E03 có thể chiếm nhiều quota.
4. Chỉ lưu sample rows, bỏ full findings ⇒ không thể chứng minh R1 có 9 lỗi.
5. Bỏ `tenant_id` khỏi customer master lookup ⇒ cross-tenant matching sai.
6. Đổi `customer_id IS NULL` thành `customer_id=''` ⇒ bỏ sót E02.
7. Dùng `amount<>ledger_amount` với ledger NULL ⇒ bỏ UNKNOWN.
8. Đổi `received_at > event_time+10m` thành ≥ ⇒ biên thời hạn sai.
9. Dùng current source record thay source ref theo run ⇒ R1 trông như R2.
10. Bỏ exact event×rule coverage ⇒ run thiếu một rule nhưng vẫn RECONCILED.
11. Chấp nhận source manifest chưa final ⇒ source gap bị che.
12. Upsert `DO UPDATE SET verdict='PASS'` vào R1 sau correction ⇒ hỏng audit.
13. Quên sample reason refs của E03 ⇒ chỉ thấy một trong hai P0 findings.
14. Coi `RECONCILED` là `PASS_FULL` ⇒ hard gate bị vượt.
15. Không phân biệt selection policy risk-ranked và random ⇒ misuse thống kê.

---

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ lưu tổng số lỗi mỗi ngày. | Không biết record/rule/source nào sai. | Persist run×event×rule verdicts. |
| Lưu sample mà bỏ full findings. | Tỷ lệ và coverage sai, không thể RCA toàn tập. | Findings đầy đủ, sample là tập con. |
| Dùng một hàng findings cho toàn bộ record. | Mất từng reason/rule version. | Multi-finding per record. |
| Lấy số samples làm số lỗi. | Under-count và bỏ sót hard issues. | Báo sample vs full riêng. |
| Dùng top-N theo severity rồi gọi random. | Ước lượng prevalence lệch. | Ghi selection design và limits. |
| Thay verdict R1 thành PASS sau S2. | Xóa bằng chứng lịch sử. | Append run và source revision mới. |
| Không ghi source snapshot/reference version. | Re-run ra kết quả không tái lập. | Versioned provenance. |
| Không ghi rule version/owner. | Không rõ policy đã áp. | Rule catalog và effective interval. |
| Không kiểm expected IDs. | Mất bản ghi không nhận mà không biết. | Independent source manifest. |
| `COUNT(*)` sau JOIN fanout. | Findings/amounts nhân đôi. | Unique grain và reference ambiguity QA. |
| Chỉ tính `COUNT(DISTINCT)`, bỏ rule identities. | Mất nhiều lỗi trên cùng event. | Giữ findings và distinct affected riêng. |
| Thiếu source/ref evidence coi PASS. | Công bố sai. | UNKNOWN/HOLD_EVIDENCE. |
| FK NULL coi parent-not-found FAIL. | Đếm trùng completeness và consistency. | N/A FK, FAIL required. |
| Kết quả query view thay persisted ledger. | Run đã hoàn tất không còn historical evidence. | Write-once verdict store. |
| Tăng checkpoint trước hoàn tất state. | Mất/double events sau crash. | Atomicity/outbox/reconciliation. |
| `ON CONFLICT DO NOTHING` không so payload. | Che conflicting outcomes. | Idempotency key + compare digest/evidence. |
| `RECONCILED` được hiểu là quality PASS. | Vượt hard gate. | Run state khác publish decision. |
| Chỉ xem R2 không xem R1. | Không biết đã publish source sai. | Supersession và consumer ACK. |
| Không giữ timeliness breach sau backfill. | SLA trở nên đẹp giả. | Original event/receive/publish times. |
| Đặt customer raw ID trong sample URL. | Lộ PII/cross-tenant leakage. | Opaque refs + scoped ACL. |
| Xem PK như WORM/tamper-proof. | Dữ liệu vẫn có thể UPDATE/DELETE. | Roles, immutable storage, audit integrity. |
| Xóa evidence không xét retention/hold. | Không đáp ứng audit hoặc riêng tư. | Data lifecycle và legal policy. |
| Tính status chỉ trên kết quả đã persist. | Rule job thiếu hoàn toàn không hiển thị. | Expected rule×scope matrix. |
| Dùng one-size-fits-all error sample quota. | P0 rare groups bị thiếu đại diện. | Risk/tenant quotas + independent full store. |

---

## 19. Bài tập thực hành

Dùng các TEMP tables/views đã tạo trong bài (`dq_source_manifest`, `dq_source_orders`, `dq_rule_catalog`, `dq_reference_snapshots`, `dq_run_registry`, `dq_rule_results`, `dq_findings`, `dq_error_samples`, `dq_scope_coverage`, `dq_run_summary` và `dq_audit_events`). Chạy theo thứ tự trong cùng session. Khi thử lỗi giả lập, dùng CTE hoặc tạo run thử nghiệm riêng để không xóa dữ liệu R1/R2.

1. **Khái niệm:** giải thích vì sao metric `FAIL=9` không đủ cho RCA.
2. **Grain:** phân biệt một source logical event với một event×rule verdict.
3. **Run ID:** tại sao R1 và R2 phải khác ID dù kiểm cùng 12 business events?
4. **Snapshot:** `S1` khác `S2` ở những trường nào?
5. **Source revision:** liệt kê các event có revision2 trong S2.
6. **Reference:** `source_record_ref` là gì? Vì sao không nên copy raw payload vào sample?
7. **Manifest:** expected IDs và expected count phục vụ kiểm gì?
8. **Set equality:** giải thích vì sao COUNT=6 vẫn có thể sai expected IDs.
9. **Reference state:** trong trường hợp nào `CUSTOMER_FK` phải UNKNOWN?
10. **N/A:** tại sao E02 S1 FK là N/A nhưng customer required FAIL?
11. **Rules:** kể tên 7 rules và 6 chiều chất lượng tương ứng.
12. **Hard veto:** hai rules P0 trong fixture là gì?
13. **Source counts:** đếm records theo `(snapshot_id,tenant_id)`.
14. **Verdicts:** tại sao mỗi run có 84 verdict rows?
15. **Baseline:** R1 có bao nhiêu PASS, FAIL, UNKNOWN, N/A?
16. **Corrected:** R2 có bao nhiêu PASS, FAIL, UNKNOWN, N/A?
17. **Global:** tổng verdicts cả hai runs bằng bao nhiêu?
18. **Eligible:** tại sao R1 chỉ có 83 eligible rule observations?
19. **E03:** truy vấn hai FAIL của E03 ở R1 và PASS ở R2.
20. **E08:** tìm ledger mismatch còn tồn tại ở cả hai runs.
21. **E10:** vì sao C999 là FK FAIL, không UNKNOWN trong fixture?
22. **Uniqueness:** E05/E06 tạo mấy duplicate groups và failed records?
23. **Timeliness:** E11 đến muộn bao nhiêu phút so với SLA?
24. **Findings:** đếm findings theo run, tenant, rule.
25. **Affected IDs:** tại sao R1 có 9 findings nhưng 8 affected IDs?
26. **After correction:** tại sao R2 còn 5 findings/5 affected?
27. **Reason codes:** nêu ý nghĩa `AMOUNT_LEDGER_MISMATCH`, `PARENT_NOT_FOUND` và `SLA_LATE_ARRIVAL`.
28. **Finding ID:** vì sao phải chứa run ID hoặc evaluation revision?
29. **Finding FK:** kiểm một finding phải có verdict gốc với status gì?
30. **Sampling:** vì sao chọn event identities thay vì top-N finding rows?
31. **Sample R1:** liệt kê E03/E08/E02 theo rank và reason count.
32. **Sample R2:** liệt kê E08/E05/E06 theo rank và reason count.
33. **Sample links:** tính số finding_refs tổng cho từng run.
34. **Bias:** tại sao sample risk-ranked không dùng ước lượng prevalence?
35. **Source lineage:** truy từ sample E03 tới source revision/ref và all reason codes.
36. **Manifest duplicate:** viết query tìm duplicate event IDs trong manifest array.
37. **Missing event:** thử loại E12 khỏi observed CTE; phép đối soát phải ra gì?
38. **Missing rule:** giả lập bỏ một verdict của R1/E03; expected matrix phát hiện thế nào?
39. **JOIN fanout:** một reference master có hai active parent rows gây ảnh hưởng gì?
40. **Scope coverage:** tại sao bốn tenant/run scopes có 42 verdicts mỗi scope?
41. **R1 scope:** tính hard findings R1/A và R1/B.
42. **R2 scope:** tại sao R2/A HOLD nhưng R2/B BLOCK?
43. **Transitions:** chỉ ra bốn findings RESOLVED.
44. **Still failing:** liệt kê năm findings chưa sửa ở R2.
45. **New findings:** từ R1→R2 có finding mới không?
46. **Run state:** giải thích RECONCILED khác PASS_FULL.
47. **Audit:** R2 có bao nhiêu `SOURCE_CORRECTION_OBSERVED` events?
48. **Privacy:** nếu customer_id thật là số giấy tờ, xử lý sample và finding ID ra sao?
49. **Idempotency:** nếu retry gửi cùng key/verdict nhưng source_ref khác, được bỏ qua không?
50. **Crash:** job ghi verdict xong nhưng findings chưa đủ, run có thể RECONCILED không?
51. **Retention:** raw evidence và metadata nên có retention giống nhau không?
52. **Corrected publish:** nếu consumer đã nhận S1, S2 phải làm gì ngoài re-check?
53. **Unknown:** thiếu ledger_amount có được kết luận mismatch FAIL không?
54. **Cross-version:** rule v2 được áp hồi tố, nên tạo run và bridge thế nào?
55. **Java:** chạy `TraceableQualityResultLedger` và xác minh sample rank, affected IDs và golden counters.
56. **Property test:** đề xuất test “finding count = FAIL verdict count” theo exact key.
57. **Security:** đề xuất bài kiểm RLS/tenant isolation cho error samples.
58. **Efficiency:** chọn index/partition cho run_id, tenant_id, event_id và rule_id; đánh đổi insert latency.
59. **Metric:** tại sao 153 PASS/167 eligible rule observations trên hai runs không phải tỷ lệ 12 orders sạch?
60. **Đề tổng kết:** thiết kế một bản report hoàn chỉnh cho R2 với full findings, 3 samples, source/ref/rule versions, hard gate, open issues và consumer correction plan.

### Đáp án nhanh

- **Định danh nguồn:** 12 business events mỗi snapshot, 6 tenant A và 6 tenant B. S1/R1 và S2/R2 là hai đánh giá khác nhau của **cùng 12 logical IDs**; S2 có source_revision2 cho **E02/E03/E09**.
- **Bảy rule families:** CUSTOMER_REQUIRED, AMOUNT_POSITIVE, CURRENCY_ALLOWED, LEDGER_MATCH, CUSTOMER_FK, ORDER_KEY_UNIQUE, RECEIVED_ON_TIME. AMOUNT_POSITIVE và LEDGER_MATCH là **hard P0 trong fixture**.
- **R1:** 84 verdicts gồm **74 PASS / 9 FAIL / 0 UNKNOWN / 1 N/A**, eligible 83; **9 findings/8 affected IDs**.
- **R2:** 84 verdicts gồm **79 PASS / 5 FAIL / 0 UNKNOWN / 0 N/A**, eligible 84; **5 findings/5 affected IDs**.
- **Gộp cả hai runs:** 168 verdict rows, 153 PASS, 14 FAIL, 1 N/A, 0 UNKNOWN; nhưng đây không phải 24 orders khác nhau.
- **Theo scope:** R1/A 36 PASS,5 FAIL,1 N/A,2 hard; R1/B 38 PASS,4 FAIL,0 N/A,1 hard; R2/A 40 PASS,2 FAIL,0 N/A,0 hard; R2/B 39 PASS,3 FAIL,0 N/A,1 hard.
- **Samples:** R1 chọn E03 (2 findings), E08 (1), E02 (1) ⇒ 3 events/4 findings linked. R2 chọn E08 (1), E05 (1), E06 (1) ⇒ 3 events/3 findings linked. **Tất cả findings gốc** vẫn có 9/5.
- **Resolved:** E02/CUSTOMER_REQUIRED, E03/AMOUNT_POSITIVE, E03/LEDGER_MATCH, E09/CURRENCY_ALLOWED = **4**. **Still failing 5:** E05/E06 uniqueness, E08 ledger, E10 FK, E11 timeliness; **new 0**.
- **Gate:** R1/A, R1/B, R2/B **BLOCK_PUBLISH** do có P0 hard findings; R2/A **HOLD_RECORD_QUARANTINE** do duplicates chưa sửa. Cả hai runs có thể **RECONCILED** khi evidence được kiểm đủ, nhưng không có nghĩa đã PASS_FULL.
- **Traceability:** từ `sample_id` đến `finding_refs`, qua `run_id + tenant + event + rule/version`, từ đó đến `source_record_ref/source_revision` và `evidence_ref`. Source/ref trong fixture chỉ là chuỗi minh họa, cần authorization khi production dereference.
- **Audit events:** R1 có một event RUN_RECONCILED; R2 có một RUN_RECONCILED và ba SOURCE_CORRECTION_OBSERVED.
- **Privacy/recovery:** giữ raw payload ở kho có ACL, dùng opaque refs; kiểm source/rule/result lineage, versioned corrections, idempotency, atomic checkpoint/outbox và downstream ACK.

## Ghi nhớ

**Lưu kết quả chất lượng dữ liệu không phải lưu một con số FAIL hoặc một vài dòng mẫu.** Hãy lưu **đầy đủ verdicts theo run–event–rule**, biến FAIL đã xác minh thành **findings có reason/evidence**, rồi tạo **samples là tập con có chính sách chọn rõ ràng**. Mọi kết quả cần truy ngược tới **source snapshot, manifest, tenant, revision, rule/version, reference authority và assessment time**. Khi sửa dữ liệu, **ghi run và source revision mới** chứ không xóa lịch sử vi phạm; khi retry, kiểm đúng nội dung chứ không chỉ bỏ qua duplicate keys. Cuối cùng, **run RECONCILED không đồng nghĩa dữ liệu PASS_FULL**, và **khả năng truy vết phải đi cùng phân quyền, retention, bảo vệ dữ liệu nhạy cảm và audit integrity**. Đó là nền tảng để kết quả SQL của **DATA_QUALITY** có thể được tin dùng trong điều tra, giám sát và quyết định công bố dữ liệu.
