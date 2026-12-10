# Lập kế hoạch nạp bù và xác minh sau sự cố

## Mục tiêu bài học

Trong hệ thống **DATA_QUALITY**, “nạp bù” (*backfill*) không đơn giản là chạy lại một đoạn ETL hoặc `INSERT` các bản ghi thiếu. Sau một sự cố gián đoạn, lỗi mapping, retry trùng hoặc thay đổi nguồn tham chiếu, pipeline có thể cùng lúc **thiếu ID, giữ phiên bản cũ, nhân đôi bản ghi, chứa ID không thuộc nguồn và phân loại sai quarantine**. Chỉ so sánh tổng số hàng hoặc tổng số tiền có thể bỏ sót lỗi do các sai lệch triệt tiêu nhau.

Bài thuộc chương **Vận hành và cải tiến**, chủ đề **“Lập kế hoạch nạp bù và xác minh sau sự cố”**, giúp người học thiết kế và vận hành một quy trình phục hồi dữ liệu có thể chứng minh: **đúng nguồn, đúng khóa, đúng thời điểm, đúng rule version, không làm mất lịch sử và không gây thêm lỗi cho consumer**. Nội dung liên hệ sáu chiều chất lượng dữ liệu — **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** — bằng SQL (PostgreSQL 14+), Java 17, đối soát, quality gate và runbook sự cố.

Sau bài học, bạn có thể:

1. Xác định **blast radius** theo source partition, tenant, cửa sổ sự kiện, checkpoint và consumer; viết tiêu chí vào/ra trước khi chạy backfill.
2. Phân biệt **repair lỗi vận chuyển/xử lý** với **sửa nội dung sai ngay từ nguồn**; không tự “chữa” dữ liệu source bằng biến đổi không có phê duyệt.
3. Chọn **snapshot nguồn có thẩm quyền** và manifest độc lập, bao gồm exact expected IDs, revision, số lượng, tổng theo đơn vị, thời điểm final.
4. Lập **dry-run repair plan** dạng thao tác có khóa, tính trước tác động và bảo vệ quyền truy cập/quota.
5. Phân loại thiếu, stale, duplicate deliveries, unexpected IDs, thiếu quarantine và late data; giữ reason codes khác nhau.
6. Thiết kế backfill **idempotent**, chống replay cũ ghi đè correction mới và chống ghi trùng khi sink retry.
7. Xác minh trước/sau theo **logical key + source revision + amounts + quality outcome** và kiểm đúng **quy tắc DQ đã được phê duyệt**.
8. Tách **run hoàn tất kỹ thuật**, **source reconciliation**, **quality gate** và **consumer publish approval**.
9. Kiểm soát tải lên hệ thống trong quá trình backfill: hạn mức, lock/fencing, shadow staging, canary, rollback, checkpoint và hậu kiểm.
10. Đo SLA thật sau phục hồi; không biến bản ghi đến trễ thành đúng hạn bằng cách thay timestamp lịch sử.
11. Tạo bằng chứng cho incident review: kế hoạch, trạng thái phê duyệt, snapshot refs, change ledger, before/after metrics và consumer acknowledgements.
12. Tổ chức bài tập thực hành SQL/Java trên bộ dữ liệu nhỏ nhưng đủ các trường hợp nghiệp vụ quan trọng.

**Giả định và phạm vi:** Các order IDs, tenant, tiền VND, timestamp, nguồn ledger/reference và ngưỡng quality trong bài đều là **fixture giả định**; không phải dữ liệu khách hàng thật hay policy áp dụng sẵn cho production. PostgreSQL dùng TEMP tables trong một session; Java 17 dùng thư viện chuẩn. Mã minh họa không có transaction xuyên hệ phân tán, phân quyền production hoặc chữ ký số. Các bước QA học thuật, vận hành trên hệ thật và phê duyệt triển khai cần làm riêng.

---

## 1. Điều đầu tiên: xác định chính xác thứ gì đã hỏng

Một incident data quality có thể tác động nhiều lớp:

| Lớp | Ví dụ | Backfill có thể làm gì? | Điều không được tự làm |
| --- | --- | --- | --- |
| **Ingestion** | Rớt offset/partition, không nhận E02. | Replay exact source IDs, kiểm checkpoint. | Giả count từ target bằng count source. |
| **Transformation** | E03 còn số tiền phiên bản cũ. | Tái tính từ snapshot/revision đúng và đối chiếu. | Tự thay business truth khi owner chưa xác nhận. |
| **Deduplication** | E04 được ghi hai lần do retry. | Loại duplicate **khỏi projection hiện hành**, lưu raw audit. | Xóa mất bằng chứng retry. |
| **Routing** | E15 chất lượng không đạt nhưng không có quarantine. | Tạo quarantine record đúng reason, evidence. | Lặng lẽ đẩy E15 vào accepted. |
| **Contamination** | E99 không có trong manifest nhưng xuất hiện ở accepted. | Cô lập, truy ngược và loại khỏi current projection. | Xóa vật lý evidence khi chưa RCA/retention. |
| **Reference/master** | Parent FK chưa final hoặc sai effective time. | Giữ UNKNOWN; revalidate khi nguồn truth đủ. | Gắn orphan FAIL giả hoặc PASS giả. |
| **Timeliness** | E10 đến sau deadline dù đã phục hồi. | Giữ SLA breach và original received_at. | Ghi đè timestamp để report “đúng hạn”. |
| **Consumer** | Dữ liệu sai đã công bố trước incident. | Phát bản correction/retraction và ACK tracking. | Coi database đích sửa xong là đóng incident. |

**Mấu chốt:** Backfill chỉ khôi phục pipeline state theo nguồn có thẩm quyền. Nếu chính nguồn đã có bản ghi thiếu trường bắt buộc hoặc tiền tệ không hợp lệ, kết quả đúng của backfill có thể là **quarantine đầy đủ**, không phải “100% data PASS”.

### 1.1. Phân biệt những tập dữ liệu dễ bị trộn

- **Source manifest:** danh sách logical events đáng lẽ có, nguồn snapshot và revision, được chứng nhận độc lập.
- **Raw delivery log:** từng lần nhận/gửi, có thể retry, duplicate, replay và arrival time khác nhau.
- **Canonical accepted projection:** mỗi logical event hợp lệ được xuất đúng một lần theo contract.
- **Quarantine projection:** các logical events không đủ điều kiện accepted, phải giữ reason/evidence.
- **Finding ledger:** kết quả từng event–rule qua nhiều evaluation revisions, kể cả vấn đề đã sửa.
- **Run summary:** số lượng, quality rates, expected ID coverage, hard/soft findings, trạng thái xử lý và gate.
- **Consumer output:** bản đã phát hành, revision, excluded ID manifest và ACK.

Không được **cộng raw deliveries rồi gọi là source logical events**. Một event được retry ba lần vẫn là một business event; nhưng ba lần giao hàng cần giữ lại để điều tra hạ tầng.

### 1.2. Bốn mốc thời gian ảnh hưởng quyết định

1. **Event time:** thời điểm nghiệp vụ phát sinh, quyết định thuộc kỳ nào.
2. **Source revision/commit time:** nguồn chân lý đã duyệt phiên bản nào.
3. **Ingestion/received time:** bản ghi thực đến pipeline khi nào; dùng kiểm timeliness.
4. **Assessment/publish time:** DQ job và consumer đã nhận phiên bản nào.

Ví dụ event E10 thuộc W2 lúc **09:00+07**, pipeline nhận lúc **09:22+07**, SLA là **10 phút**. Khi backfill hoàn tất lúc 11:00, E10 vẫn có **SLA breach 12 phút vượt deadline**, không trở thành on-time. Nếu downstream có reporting cutoff 09:15, cần xác minh consumer bị ảnh hưởng và công bố late-correction.

---

## 2. Trình tự phục hồi an toàn

~~~mermaid
flowchart TD
  A["Sự cố được phát hiện, khoanh vùng nguồn và consumer"] --> B["Freeze source snapshot + manifest / offsets / policy"]
  B --> C["Baseline: exact ID sets, counts, sums, revisions, DQ verdicts"]
  C --> D["Dry-run: tạo repair plan và impact/rollback manifest"]
  D --> E{"Đủ nguồn truth, quyền và phê duyệt?"}
  E -->|Không| H["HOLD_EVIDENCE, không backfill mù"]
  E -->|Có| F["Canary / bounded chunks / staging / idempotent keys"]
  F --> G["Verify exact reconciliation + quality + source completeness"]
  G --> I{"Đạt exit criteria?"}
  I -->|Không| J["Rollback/hold, giữ audit và điều tra tiếp"]
  I -->|Có| K["Atomic cutover/versioned release theo approval"]
  K --> L["Downstream comparison, consumer ACK, monitoring"]
  L --> M["Incident postmortem và prevention actions"]
~~~

**Không được đảo thứ tự:** “chạy lại trước, xem count sau” là cách làm rủi ro khi thiếu source manifest, rule version hoặc rollback. Đặc biệt, không chạy backfill toàn lịch sử chỉ vì job có thể chạy lại.

### 2.1. Entry criteria tối thiểu

- Incident/severity/owner và phạm vi được duyệt; pipeline có cơ chế chống write conflict.
- Source snapshot **đã finalized** hoặc có chính sách xử lý provisional/late rõ.
- Source manifest độc lập: expected IDs, partitions, counts, checksum/offsets, amount unit.
- Target snapshot **trước khi sửa** được đóng băng, audit giữ retry/extras.
- Rule catalog và reference snapshot **versioned**, effective dates thống nhất.
- Đã phân loại sự cố transport/transform/quality; missing source truth không bị gắn PASS.
- Có **dry-run diff** với dự kiến thao tác, giới hạn rows/amount, tenant scope.
- Có cơ chế ghi staging, idempotency, fencing, retry và rollback/compensation.
- Có consumer owner và tiêu chuẩn release/partial/quarantine đã phê duyệt.

### 2.2. Exit criteria không chỉ là “SQL chạy thành công”

- **Source coverage:** mọi exact expected event ID được phân loại đúng accepted hoặc quarantine; không có unexpected current ID.
- **Multiplicity:** với mỗi logical key trong current projection đúng một record; raw retries được lưu riêng.
- **Content parity:** đúng source revision, amount/currency và reference key theo snapshot authority.
- **Conservation:** số lượng và tổng có cùng **grain, currency, window, tenant**, không dùng tổng trừ lẫn nhiều đơn vị tiền.
- **Rule execution coverage:** đầy đủ expected event×rule verdict; không lấp UNKNOWN bằng 0 FAIL.
- **Quarantine:** đủ mọi invalid event, reason codes, source refs, replay path, owner.
- **Timeliness:** tất cả original SLA breaches được giữ, kể cả bản được backfill.
- **Consumer:** corrected revision, excluded-key manifest, approvals và ACK.
- **Audit:** plan/run ID, before/after dataset versions, diff/decision, operator/owner, rollback plan.
- **Monitoring:** hậu kiểm sau cutover, không có CDC drift hay lỗi mới do backfill.

---

## 3. Fixture sự cố: 16 nguồn canonical, tám thao tác sửa

Tạo **16 logical orders** E01–E16 thuộc **hai windows W1/W2** và **hai tenants A/B**, mỗi group có đúng **4 source IDs**. Số tiền là `n×100.000 VND` với `n=1..16`. Do đó tổng source là:

\[
100.000 \times (1+2+\cdots+16)
=13.600.000\text{ VND}.
\]

Mỗi source record có **logical ID, source revision, customer ID, currency, amount, ledger amount, event time, received time**. Trong fixture, `amount_vnd` và `ledger_amount_vnd` là **giá trị quy đổi về VND do nguồn đối soát độc lập đã cung cấp**, còn `currency` là nhãn tiền tệ khai báo của transaction; E15 có nhãn `XXX` sai nhưng vẫn có **giá trị đối soát VND** được giữ riêng. Vì vậy phép cộng 13.600.000 VND chỉ có nghĩa trên **cột normalized amount đã được source xác thực**, **không có nghĩa có thể cộng trực tiếp nguyên số tiền với các currency khác nhau**. Trong production, nếu nhãn currency không hợp lệ khiến conversion không có thẩm quyền, phải đặt normalized amount vào UNKNOWN/HOLD, không suy số VND từ payload tùy tiện. Bộ dữ liệu có **hai lỗi nguồn cần quarantine**, không được backfill thành accepted:

- **E06:** thiếu `customer_id` ⇒ completeness FAIL; số tiền **600.000 VND**.
- **E15:** currency `XXX` không thuộc whitelist VND/USD ⇒ validity FAIL; số tiền **1.500.000 VND**.

Có **14 source-valid** orders với tổng tiền **11.500.000 VND**, và **2 source-invalid** orders với tổng **2.100.000 VND**. Source E10 nhận lúc 09:22 dù event lúc 09:00 ⇒ **một breach timeliness**; đây là warning phải giữ và vẫn nằm trong accepted theo chính sách minh họa, **không** tự thay SLA khi nạp bù.

### 3.1. Manifest theo cửa sổ và tenant

| Window | Tenant | Source IDs | Expected count | Source amount |
| --- | --- | --- | ---: | ---: |
| W1 | A | E01–E04 | 4 | **1.000.000** |
| W1 | B | E05–E08 | 4 | **2.600.000** |
| W2 | A | E09–E12 | 4 | **4.200.000** |
| W2 | B | E13–E16 | 4 | **5.800.000** |
| **Tổng** | | **16 IDs** | **16** | **13.600.000** |

Source snapshot final là `SRC-CANONICAL-v2`, policy `DQ-v1`, reference `CUSTOMER-REF-v1`, assessment `2026-12-10 11:00+07`. E03/E10 có source revision2; các IDs khác revision1. **Không** đếm revision2 thành event mới.

### 3.2. Trạng thái đích *trước* incident repair

- **Missing accepted:** E02 và E12 hoàn toàn thiếu.
- **Stale values:** E03 còn `250.000` thay vì canonical `300.000`; E10 còn `900.000` thay vì `1.000.000`, revision1 thay vì revision2.
- **Duplicate physical deliveries:** E04 và E13 mỗi ID xuất hiện **hai lần** ở accepted do retry.
- **Unexpected accepted:** E99 có **999.000 VND**, không thuộc source manifest, cần cô lập.
- **Missing quarantine:** E15 chưa có quarantine row; E06 đã được quarantine đúng.
- **Late history:** E10 đến muộn thật, không sửa `received_at`.

Sau khi trừ hai missing valid source events (200.000 + 1.200.000), cộng hai stale deltas (-50.000 -100.000), hai retry amounts (400.000 +1.300.000) và unexpected E99 (+999.000), đích accepted trước sửa có:

\[
11.500.000-1.400.000-150.000
+1.700.000+999.000
=\boxed{12.649.000\text{ VND}}.
\]

Accepted có **15 physical rows**, nhưng chỉ **13 distinct IDs** (trong đó **E99 ngoài nguồn**) và **12 distinct expected accepted IDs**. Quarantine trước sửa chỉ có **E06: 600.000 VND**, còn thiếu E15.

**Bẫy thường gặp:** tổng 15 accepted rows gần 14 expected accepted rows không nói lên bản ghi nào sai. Ngay cả nếu một số amount bù trừ khiến tổng trùng, exact ID/revision checks vẫn phải phát hiện lỗi.

### 3.3. Tám thao tác phục hồi đã được định nghĩa trước

| Hành động | Logical event | Chi tiết | Kết quả đích |
| --- | --- | --- | --- |
| **INSERT_MISSING** | E02 | Insert canonical 200.000. | Accepted có E02. |
| **INSERT_MISSING** | E12 | Insert canonical 1.200.000. | Accepted có E12. |
| **REPLACE_STALE** | E03 | Revision1→2, 250.000→300.000. | Accepted khớp source. |
| **REPLACE_STALE** | E10 | Revision1→2, 900.000→1.000.000. | Giữ original received_at, SLA breach. |
| **EXCLUDE_RETRY** | E04 | Loại duplicate physical retry khỏi current projection. | Raw audit vẫn còn. |
| **EXCLUDE_RETRY** | E13 | Tương tự E04. | Raw audit vẫn còn. |
| **EXCLUDE_UNEXPECTED** | E99 | Cô lập ID ngoài manifest. | Không tự coi E99 là valid source. |
| **INSERT_QUARANTINE** | E15 | Thêm reason `BAD_CURRENCY` và evidence. | Quarantine đủ 2 IDs. |

Kết quả mong đợi sau sửa: **14 accepted rows/14 unique valid IDs/11.500.000 VND**; **2 quarantine rows/2 unique invalid IDs/2.100.000 VND**. Hợp nhất đúng 16 source IDs, tổng **13.600.000 VND**; **0 missing, 0 unexpected, 0 stale, 0 current duplicate**, nhưng vẫn có **2 source-quality failures** và **1 SLA breach**. Không tự đánh dấu `PASS_FULL` nếu consumer contract yêu cầu không có quarantine.

---

## 4. PostgreSQL: tạo nguồn có thẩm quyền và manifest

Tất cả SQL sử dụng **PostgreSQL 14+** với `CREATE TEMP TABLE/VIEW`. Chạy các khối lần lượt trong **một session PostgreSQL thử nghiệm**, không cần bảng production. Những data refs là chuỗi minh họa, không phải bằng chứng kỹ thuật đã ký. Không dùng script này trên hệ thật.

### 4.1. Bảng source snapshot và dữ liệu giả lập

~~~sql
CREATE TEMP TABLE dq_source_orders (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL CHECK (
        source_revision>=1
    ),
    customer_id text,
    amount_vnd numeric(16,0) NOT NULL,
    ledger_amount_vnd numeric(16,0) NOT NULL,
    currency text NOT NULL,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (window_id,tenant_id,event_id)
);

WITH numbered AS (
    SELECT
        n,
        'E'||LPAD(n::text,2,'0') AS event_id,
        CASE WHEN n<=8 THEN 'W1'
             ELSE 'W2'
        END AS window_id,
        CASE
            WHEN n BETWEEN 1 AND 4
              OR n BETWEEN 9 AND 12
                THEN 'A'
            ELSE 'B'
        END AS tenant_id,
        CASE WHEN n<=8
             THEN DATE '2026-12-09'
             ELSE DATE '2026-12-10'
        END AS business_date
    FROM GENERATE_SERIES(1,16) AS g(n)
)
INSERT INTO dq_source_orders (
    window_id,tenant_id,event_id,source_revision,
    customer_id,amount_vnd,ledger_amount_vnd,
    currency,event_time,received_at,source_record_ref
)
SELECT
    window_id,tenant_id,event_id,
    CASE WHEN n IN (3,10) THEN 2 ELSE 1 END,
    CASE
        WHEN n=6 THEN NULL::text
        WHEN tenant_id='A' THEN 'A01'
        ELSE 'B01'
    END,
    (n*100000)::numeric,
    (n*100000)::numeric,
    CASE WHEN n=15 THEN 'XXX'
         ELSE 'VND'
    END,
    (business_date::text||' 09:00:00+07')
        ::timestamptz,
    CASE
        WHEN n=10 THEN
            TIMESTAMPTZ '2026-12-10 09:22:00+07'
        ELSE
            (business_date::text||' 09:05:00+07')
                ::timestamptz
    END,
    'source:SRC-CANONICAL-v2:'||event_id
FROM numbered;
~~~

Nguồn E10 có `received_at 09:22`, không phải 09:05; E03 và E10 revision2, các record khác revision1. Kiểm:

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS source_rows,
    COUNT(DISTINCT event_id) AS distinct_ids,
    SUM(amount_vnd) AS source_amount_vnd,
    MAX(source_revision) AS max_revision
FROM dq_source_orders
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

Mỗi group **4 logical events**. E03 thuộc W1/A, E10 thuộc W2/A, nên chỉ hai nhóm A có max source revision2.

### 4.2. Manifest độc lập với đích

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    snapshot_id text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_event_ids text[] NOT NULL,
    expected_count integer NOT NULL,
    expected_amount_vnd numeric(16,0) NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (snapshot_id,window_id,tenant_id),
    CHECK (expected_count=CARDINALITY(expected_event_ids))
);

INSERT INTO dq_source_manifest VALUES
    ('SRC-CANONICAL-v2','W1','A',
     ARRAY['E01','E02','E03','E04'],
     4,1000000,
     TIMESTAMPTZ '2026-12-09 10:00:00+07'),
    ('SRC-CANONICAL-v2','W1','B',
     ARRAY['E05','E06','E07','E08'],
     4,2600000,
     TIMESTAMPTZ '2026-12-09 10:00:00+07'),
    ('SRC-CANONICAL-v2','W2','A',
     ARRAY['E09','E10','E11','E12'],
     4,4200000,
     TIMESTAMPTZ '2026-12-10 10:00:00+07'),
    ('SRC-CANONICAL-v2','W2','B',
     ARRAY['E13','E14','E15','E16'],
     4,5800000,
     TIMESTAMPTZ '2026-12-10 10:00:00+07');
~~~

Ở fixture, manifest là bốn declarations độc lập; trong production nó phải đến từ authoritative source offsets/manifest service, không tạo từ target đang kiểm. Mỗi `expected_event_ids` có 4 IDs và được finalized trước `assessment_as_of 2026-12-10 11:00+07`.

**Lưu ý:** `CARDINALITY` không chứng minh mảng unique; cần kiểm duplicate IDs trong manifest array. Với hàng trăm triệu events, không lưu tất cả IDs vào một SQL array: dùng manifest partitions/segments và external exact key reconciliation.

### 4.3. Gắn lý do quality và SLA riêng biệt

~~~sql
CREATE TEMP VIEW dq_source_classified AS
SELECT
    s.*,
    CASE
        WHEN s.customer_id IS NULL
          OR BTRIM(s.customer_id)=''
            THEN 'MISSING_CUSTOMER'
        WHEN s.amount_vnd<=0
            THEN 'AMOUNT_NOT_POSITIVE'
        WHEN s.currency NOT IN ('VND','USD')
            THEN 'BAD_CURRENCY'
        ELSE 'VALID'
    END AS source_quality_reason,
    CASE
        WHEN s.received_at >
             s.event_time+INTERVAL '10 minutes'
            THEN 'LATE_SLA'
        ELSE 'ON_TIME'
    END AS timeliness_state,
    CASE
        WHEN s.customer_id IS NULL
          OR BTRIM(s.customer_id)=''
          OR s.amount_vnd<=0
          OR s.currency NOT IN ('VND','USD')
            THEN 'QUARANTINE'
        ELSE 'ACCEPT'
    END AS required_route
FROM dq_source_orders s;

SELECT
    required_route,
    COUNT(*) AS events,
    SUM(amount_vnd) AS amount_vnd
FROM dq_source_classified
GROUP BY required_route
ORDER BY required_route;

SELECT event_id,timeliness_state
FROM dq_source_classified
WHERE timeliness_state='LATE_SLA';
~~~

Kỳ vọng `ACCEPT:14 / 11.500.000 VND`; `QUARANTINE:2 / 2.100.000 VND`; một dòng late `E10`. Rule applicability ở đây được cố tình rút gọn cho quyết định routing: các chiều **accuracy, consistency, uniqueness** cần kiểm bổ sung bằng sổ cái/master source và rule assignments phiên bản hóa; bài sẽ không gọi “quality full pass” chỉ từ ba predicates này.

---

## 5. PostgreSQL: mô phỏng đích trước phục hồi

### 5.1. Accepted physical deliveries có retry và stale state

~~~sql
CREATE TEMP TABLE dq_delivery_before (
    delivery_id text PRIMARY KEY,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL,
    amount_vnd numeric(16,0) NOT NULL,
    currency text NOT NULL,
    source_record_ref text NOT NULL
);

INSERT INTO dq_delivery_before
SELECT
    'raw-'||s.event_id,
    s.window_id,s.tenant_id,s.event_id,
    CASE WHEN s.event_id IN ('E03','E10')
        THEN 1 ELSE s.source_revision
    END,
    CASE
        WHEN s.event_id='E03' THEN 250000::numeric
        WHEN s.event_id='E10' THEN 900000::numeric
        ELSE s.amount_vnd
    END,
    s.currency,s.source_record_ref
FROM dq_source_classified s
WHERE s.required_route='ACCEPT'
  AND s.event_id NOT IN ('E02','E12');

-- Hai bản giao lại vật lý, không tạo logical order mới.
INSERT INTO dq_delivery_before
SELECT
    'retry-'||event_id,
    window_id,tenant_id,event_id,
    source_revision,amount_vnd,currency,source_record_ref
FROM dq_delivery_before
WHERE event_id IN ('E04','E13')
  AND delivery_id LIKE 'raw-%';

-- Một ID ngoài manifest, phải được cô lập trước cutover.
INSERT INTO dq_delivery_before VALUES
    ('raw-E99','W2','B','E99',1,
     999000,'VND','untrusted:unexpected:E99');
~~~

E03/E10 mang **amount/revision cũ**, nhưng source_record_ref trong row trước sửa trỏ tới tên canonical v2. Đây là **metadata lineage không đáng tin**, phải bị phát hiện bởi kiểm revision/content consistency; không thể chỉ dựa vào việc ref text trông hợp lệ. Trong hệ thật cần source revision ref immutable có authority.

### 5.2. Quarantine chỉ có một trong hai invalid events

~~~sql
CREATE TEMP TABLE dq_quarantine_before (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL,
    amount_vnd numeric(16,0) NOT NULL,
    reason_code text NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (window_id,tenant_id,event_id)
);

INSERT INTO dq_quarantine_before
SELECT
    window_id,tenant_id,event_id,
    source_revision,amount_vnd,
    source_quality_reason,source_record_ref
FROM dq_source_classified
WHERE event_id='E06';
~~~

E15 bị thiếu quarantine dù source manifest đã xác nhận nó tồn tại. **Không** xử lý bằng cách bỏ E15 khỏi denominator hoặc “nhét” E15 vào accepted cho đủ count.

### 5.3. Đếm physical rows, logical IDs và amounts trước sửa

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT event_id) AS distinct_delivered_ids,
    SUM(amount_vnd) AS accepted_raw_amount_vnd
FROM dq_delivery_before
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(DISTINCT event_id) AS raw_distinct_ids,
    SUM(amount_vnd) AS raw_accepted_amount_vnd
FROM dq_delivery_before;

SELECT
    COUNT(*) AS quarantine_rows,
    SUM(amount_vnd) AS quarantine_amount_vnd
FROM dq_quarantine_before;
~~~

Kỳ vọng:

| Scope | Physical accepted rows | Distinct IDs accepted | Physical accepted amount |
| --- | ---: | ---: | ---: |
| W1/A | **4** | **3** | **1.150.000** |
| W1/B | **3** | **3** | **2.000.000** |
| W2/A | **3** | **3** | **2.900.000** |
| W2/B | **5** | **4** (gồm E99) | **6.599.000** |
| **Tổng** | **15** | **13** | **12.649.000** |

Quarantine trước sửa **1 row / 600.000 VND**. Các tổng physical không biểu diễn đúng business grain vì retry và E99. **Tuyệt đối không dùng chính những số này làm expected counts cho backfill.**

---

## 6. Phát hiện chênh lệch và tạo repair plan từ dữ liệu

Một kế hoạch tốt phải được **tái sinh từ đúng source snapshot + target snapshot**, không chỉ là bảng thao tác do người vận hành gõ tay. Cần xuất **action key, cause, evidence, expected source revision, affected scope, precondition và approval** để người khác xác minh.

### 6.1. Source manifest phải khớp chính source snapshot

~~~sql
WITH expected_ids AS (
    SELECT
        m.window_id,m.tenant_id,e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
source_ids AS (
    SELECT window_id,tenant_id,event_id
    FROM dq_source_orders
),
missing_from_source AS (
    SELECT * FROM expected_ids
    EXCEPT SELECT * FROM source_ids
),
unexpected_in_source AS (
    SELECT * FROM source_ids
    EXCEPT SELECT * FROM expected_ids
)
SELECT 'SOURCE_MISSING' AS issue,* FROM missing_from_source
UNION ALL
SELECT 'SOURCE_UNEXPECTED',* FROM unexpected_in_source;
~~~

Kỳ vọng **0 dòng**. Đếm và tổng nguồn theo manifest:

~~~sql
SELECT
    m.window_id,m.tenant_id,
    m.expected_count,
    COUNT(s.event_id) AS observed_count,
    m.expected_amount_vnd,
    COALESCE(SUM(s.amount_vnd),0) AS observed_amount_vnd
FROM dq_source_manifest m
LEFT JOIN dq_source_orders s
  ON s.window_id=m.window_id
 AND s.tenant_id=m.tenant_id
GROUP BY
    m.window_id,m.tenant_id,
    m.expected_count,m.expected_amount_vnd
HAVING m.expected_count<>COUNT(s.event_id)
    OR m.expected_amount_vnd
        <>COALESCE(SUM(s.amount_vnd),0);
~~~

Kỳ vọng **0 dòng lệch**. Kết hợp hai phép kiểm: **cùng count/sum không chứng minh cùng exact ID set**; `EXCEPT` có set semantics nên vẫn cần kiểm duplicate source và manifest entries.

### 6.2. Đếm sự kiện trùng trong source manifest

~~~sql
SELECT
    m.window_id,m.tenant_id,e.event_id,
    COUNT(*) AS occurrences
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_event_ids) AS e(event_id)
GROUP BY m.window_id,m.tenant_id,e.event_id
HAVING COUNT(*)<>1;
~~~

Kỳ vọng **0 dòng**. Với source quy mô lớn, kiểm toàn exact ID set thường được chuyển sang nguồn dữ liệu/bảng chuyên biệt, external hash partitioning hoặc Merkle/checksum có thẩm quyền; manifest cần đủ thông tin để phát hiện ID hoán đổi, duplicate và missing partition.

### 6.3. Chuẩn hóa bản giao trùng bằng *ranking*, không chọn ngẫu nhiên

~~~sql
CREATE TEMP VIEW dq_delivery_ranked AS
SELECT
    d.*,
    ROW_NUMBER() OVER (
        PARTITION BY
            d.window_id,d.tenant_id,d.event_id
        ORDER BY
            CASE
                WHEN d.delivery_id LIKE 'raw-%' THEN 0
                ELSE 1
            END,
            d.delivery_id
    ) AS rn,
    COUNT(*) OVER (
        PARTITION BY
            d.window_id,d.tenant_id,d.event_id
    ) AS delivery_group_size
FROM dq_delivery_before d;

SELECT
    window_id,tenant_id,event_id,
    COUNT(*) AS physical_rows
FROM dq_delivery_before
GROUP BY window_id,tenant_id,event_id
HAVING COUNT(*)>1
ORDER BY window_id,tenant_id,event_id;
~~~

Hai duplicate groups là **E04 và E13**, mỗi nhóm có hai physical rows. `rn=1` đại diện candidate giữ lại **chỉ trong fixture**. Production phải chọn theo immutable source revision, authoritative offset, valid time và business precedence; **không** mặc định tên delivery bắt đầu bằng `raw-` luôn đáng tin hơn bản retry. Khi duplicate payloads khác nhau, cần xử lý conflict/HOLD thay vì chọn bừa bản đầu.

### 6.4. Tạo view kế hoạch với tám hành động

~~~sql
CREATE TEMP VIEW dq_repair_plan AS
WITH expected_accept AS (
    SELECT *
    FROM dq_source_classified
    WHERE required_route='ACCEPT'
),
expected_quarantine AS (
    SELECT *
    FROM dq_source_classified
    WHERE required_route='QUARANTINE'
),
canonical_delivered AS (
    SELECT *
    FROM dq_delivery_ranked
    WHERE rn=1
)
-- 1. Expected valid nhưng không có accepted key.
SELECT
    'INSERT_MISSING'::text AS action_code,
    e.window_id,e.tenant_id,e.event_id,
    NULL::text AS delivery_id,
    'EXPECTED_ACCEPTED_ID_NOT_DELIVERED'::text
        AS reason_code
FROM expected_accept e
LEFT JOIN canonical_delivered d
  ON d.window_id=e.window_id
 AND d.tenant_id=e.tenant_id
 AND d.event_id=e.event_id
WHERE d.event_id IS NULL

UNION ALL

-- 2. Có key nhưng content/source revision đã cũ.
SELECT
    'REPLACE_STALE',
    e.window_id,e.tenant_id,e.event_id,
    d.delivery_id,
    'SOURCE_REVISION_OR_CONTENT_MISMATCH'
FROM expected_accept e
JOIN canonical_delivered d
  ON d.window_id=e.window_id
 AND d.tenant_id=e.tenant_id
 AND d.event_id=e.event_id
WHERE d.source_revision IS DISTINCT FROM e.source_revision
   OR d.amount_vnd IS DISTINCT FROM e.amount_vnd
   OR d.currency IS DISTINCT FROM e.currency
   OR d.source_record_ref
        IS DISTINCT FROM e.source_record_ref

UNION ALL

-- 3. Delivery retry thứ hai không thuộc current projection.
SELECT
    'EXCLUDE_RETRY',
    d.window_id,d.tenant_id,d.event_id,
    d.delivery_id,
    'DUPLICATE_PHYSICAL_DELIVERY'
FROM dq_delivery_ranked d
WHERE d.rn>1

UNION ALL

-- 4. Delivery key không thuộc accepted source population.
SELECT
    'EXCLUDE_UNEXPECTED',
    d.window_id,d.tenant_id,d.event_id,
    d.delivery_id,
    'UNEXPECTED_ACCEPTED_ID'
FROM dq_delivery_ranked d
LEFT JOIN expected_accept e
  ON e.window_id=d.window_id
 AND e.tenant_id=d.tenant_id
 AND e.event_id=d.event_id
WHERE e.event_id IS NULL

UNION ALL

-- 5. Bản ghi nguồn invalid nhưng quarantine chưa nhận.
SELECT
    'INSERT_QUARANTINE',
    e.window_id,e.tenant_id,e.event_id,
    NULL::text,
    'MISSING_REQUIRED_QUARANTINE'
FROM expected_quarantine e
LEFT JOIN dq_quarantine_before q
  ON q.window_id=e.window_id
 AND q.tenant_id=e.tenant_id
 AND q.event_id=e.event_id
WHERE q.event_id IS NULL;
~~~

Mỗi action có **logical event key** và `delivery_id` khi cần loại/sửa physical row cụ thể. Với source-invalid xuất hiện nhầm ở accepted, `EXCLUDE_UNEXPECTED` cũng có thể trả chúng, sau đó `INSERT_QUARANTINE` riêng; cần dedup action theo target row ID và bảo vệ audit.

### 6.5. Đọc dry-run report, tuyệt đối chưa mutate production

~~~sql
SELECT
    action_code,
    COUNT(*) AS actions
FROM dq_repair_plan
GROUP BY action_code
ORDER BY action_code;

SELECT
    action_code,window_id,tenant_id,
    event_id,delivery_id,reason_code
FROM dq_repair_plan
ORDER BY window_id,tenant_id,event_id,action_code;
~~~

Kỳ vọng:

| Action | Số lượng | IDs |
| --- | ---: | --- |
| INSERT_MISSING | **2** | E02, E12 |
| REPLACE_STALE | **2** | E03, E10 |
| EXCLUDE_RETRY | **2** | E04, E13 |
| EXCLUDE_UNEXPECTED | **1** | E99 |
| INSERT_QUARANTINE | **1** | E15 |
| **Tổng** | **8** | |

**Bốn scope:** W1/A có 3 thao tác; W1/B không có thao tác; W2/A có 2; W2/B có 3. Kế hoạch này không tạo action nhằm “sửa” E06/E15 thành hợp lệ: E06 đã quarantine, E15 chỉ cần **thêm quarantine evidence**.

### 6.6. Đóng băng bản kế hoạch để tránh TOCTOU

Trong production, **view động** `dq_repair_plan` có thể trả kết quả khác nếu source/target thay đổi giữa dry run và write. Hãy đóng băng thành **approved plan artifact** với:

- `incident_id`, `plan_revision`, `source_snapshot_id`, `target_snapshot_id`, cutoff/offsets.
- Exact action keys và **precondition**: current revision/hash/value, expected source revision/hash/value.
- Expected row/amount impacts, max affected tenants/partitions, execution budget.
- Scope có hợp đồng publish/quarantine và SLA cần giữ.
- Approval actor, expiry, maintenance window và rollback pointer.
- Hash/checksum/signature của plan metadata theo hệ an toàn đã phê duyệt.
- Idempotency key trên mỗi action, source evidence pointer và change audit.

Mỗi write phải kiểm precondition ngay trong transaction; nếu target đã đổi giữa lúc lập kế hoạch và thực thi, **không force overwrite** mà dừng/re-diff. Không dùng source data từ thời điểm A với expected manifest ở thời điểm B.

---

## 7. Thực thi mô phỏng có kiểm soát trên *staging*

Để giữ nguyên before snapshot phục vụ audit, bài tạo `dq_delivery_after` và `dq_quarantine_after` bằng một transaction thử nghiệm, rồi thao tác **chỉ trên staging**. Phần này minh họa idempotent semantics và exactness; không phải cơ chế swap production xuyên các storage systems.

### 7.1. Chuẩn bị shadow projection và thực thi theo plan

~~~sql
BEGIN;

CREATE TEMP TABLE dq_delivery_after (
    LIKE dq_delivery_before INCLUDING ALL
);

INSERT INTO dq_delivery_after
SELECT * FROM dq_delivery_before;

-- Exclude extra physical deliveries from CURRENT projection.
-- Bảng dq_delivery_before vẫn giữ raw audit evidence.
DELETE FROM dq_delivery_after d
USING dq_repair_plan p
WHERE p.action_code IN (
        'EXCLUDE_RETRY','EXCLUDE_UNEXPECTED'
    )
  AND p.delivery_id=d.delivery_id;

-- Restore content and revision from the approved source.
UPDATE dq_delivery_after d
SET
    source_revision=s.source_revision,
    amount_vnd=s.amount_vnd,
    currency=s.currency,
    source_record_ref=s.source_record_ref
FROM dq_source_classified s
JOIN dq_repair_plan p
  ON p.window_id=s.window_id
 AND p.tenant_id=s.tenant_id
 AND p.event_id=s.event_id
WHERE p.action_code='REPLACE_STALE'
  AND p.delivery_id=d.delivery_id;

-- Fill missing accepted event identities.
INSERT INTO dq_delivery_after (
    delivery_id,window_id,tenant_id,event_id,
    source_revision,amount_vnd,currency,
    source_record_ref
)
SELECT
    'backfill-'||s.event_id,
    s.window_id,s.tenant_id,s.event_id,
    s.source_revision,s.amount_vnd,s.currency,
    s.source_record_ref
FROM dq_source_classified s
JOIN dq_repair_plan p
  ON p.window_id=s.window_id
 AND p.tenant_id=s.tenant_id
 AND p.event_id=s.event_id
WHERE p.action_code='INSERT_MISSING';

-- Enforce exact logical identity on the repaired projection.
CREATE UNIQUE INDEX dq_after_unique_logical_key
ON dq_delivery_after(
    window_id,tenant_id,event_id
);

-- Clone quarantine and add only missing invalid source IDs.
CREATE TEMP TABLE dq_quarantine_after (
    LIKE dq_quarantine_before INCLUDING ALL
);

INSERT INTO dq_quarantine_after
SELECT * FROM dq_quarantine_before;

INSERT INTO dq_quarantine_after (
    window_id,tenant_id,event_id,source_revision,
    amount_vnd,reason_code,source_record_ref
)
SELECT
    s.window_id,s.tenant_id,s.event_id,
    s.source_revision,s.amount_vnd,
    s.source_quality_reason,s.source_record_ref
FROM dq_source_classified s
JOIN dq_repair_plan p
  ON p.window_id=s.window_id
 AND p.tenant_id=s.tenant_id
 AND p.event_id=s.event_id
WHERE p.action_code='INSERT_QUARANTINE';

COMMIT;
~~~

**Lưu ý an toàn:**

- Đây là **chạy một lần để tạo staging** trong session. Chạy lại toàn bộ `CREATE TEMP TABLE` lần hai sẽ bị lỗi vì bảng đã có; idempotency production nằm ở **stable action keys + precondition-based writes**, không phải “có thể chạy lại nguyên script CREATE TABLE bao nhiêu lần cũng được”.
- `dq_delivery_before` và `dq_quarantine_before` vẫn giữ nguyên; việc loại E99 và retry chỉ làm sạch **projection after**, không xóa audit nguồn.
- `CREATE UNIQUE INDEX` sau sửa giúp phát hiện projection còn duplicate. Nếu thất bại, transaction phải rollback; không được bỏ unique constraint để hợp thức hóa kết quả.
- Ở production cần durable staging, transaction isolation, lock/fencing và cutover atomically theo storage boundary, cùng outbox cho consumer restatement; TEMP transaction chỉ là phép diễn tập.

### 7.2. Kết quả sau sửa và bảo toàn số lượng/tiền

~~~sql
SELECT
    'ACCEPT'::text AS route,
    COUNT(*) AS logical_events,
    COUNT(DISTINCT event_id) AS distinct_ids,
    SUM(amount_vnd) AS amount_vnd
FROM dq_delivery_after
UNION ALL
SELECT
    'QUARANTINE',
    COUNT(*),
    COUNT(DISTINCT event_id),
    SUM(amount_vnd)
FROM dq_quarantine_after;

SELECT
    window_id,tenant_id,
    COUNT(*) AS accepted_count,
    SUM(amount_vnd) AS accepted_amount_vnd
FROM dq_delivery_after
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

Kỳ vọng:

| Route | Logical rows | Distinct IDs | Amount VND |
| --- | ---: | ---: | ---: |
| **ACCEPT** | **14** | **14** | **11.500.000** |
| **QUARANTINE** | **2** | **2** | **2.100.000** |
| **Gộp hai route** | **16** | **16** | **13.600.000** |

Theo scope: W1/A **4 accepted/1.000.000**, W1/B **3/2.000.000**, W2/A **4/4.200.000**, W2/B **3/4.300.000**. Hai quarantine đều nằm tenant B ở hai windows khác nhau.

### 7.3. Đối soát exact IDs và content parity của accepted

~~~sql
WITH expected AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_source_classified
    WHERE required_route='ACCEPT'
),
actual AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_delivery_after
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
)
SELECT 'ACCEPT_MISSING' AS issue,* FROM missing
UNION ALL
SELECT 'ACCEPT_UNEXPECTED',* FROM unexpected;

SELECT
    s.window_id,s.tenant_id,s.event_id,
    s.source_revision AS expected_revision,
    d.source_revision AS actual_revision,
    s.amount_vnd AS expected_amount_vnd,
    d.amount_vnd AS actual_amount_vnd
FROM dq_source_classified s
JOIN dq_delivery_after d
  ON d.window_id=s.window_id
 AND d.tenant_id=s.tenant_id
 AND d.event_id=s.event_id
WHERE s.required_route='ACCEPT'
  AND (
        s.source_revision
            IS DISTINCT FROM d.source_revision
     OR s.amount_vnd
            IS DISTINCT FROM d.amount_vnd
     OR s.currency
            IS DISTINCT FROM d.currency
     OR s.source_record_ref
            IS DISTINCT FROM d.source_record_ref
  );
~~~

Cả hai query phải trả **0 dòng sai khác**. Nếu chỉ so amounts, E03/E10 có thể trùng ngẫu nhiên sau transformation khác và revision vẫn sai. Nên so **exact key + revision + authoritative content + evidence** dưới cùng canonicalization, không dùng tổng tiền làm điều kiện duy nhất.

### 7.4. Đối soát exact quarantine và nguyên nhân

~~~sql
WITH expected AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_source_classified
    WHERE required_route='QUARANTINE'
),
actual AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_quarantine_after
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
)
SELECT 'QUARANTINE_MISSING' AS issue,* FROM missing
UNION ALL
SELECT 'QUARANTINE_UNEXPECTED',* FROM unexpected;

SELECT
    s.event_id,
    s.source_quality_reason AS expected_reason,
    q.reason_code AS actual_reason
FROM dq_source_classified s
JOIN dq_quarantine_after q
  ON q.window_id=s.window_id
 AND q.tenant_id=s.tenant_id
 AND q.event_id=s.event_id
WHERE s.required_route='QUARANTINE'
  AND (
       s.source_quality_reason
           IS DISTINCT FROM q.reason_code
    OR s.source_revision
           IS DISTINCT FROM q.source_revision
    OR s.amount_vnd
           IS DISTINCT FROM q.amount_vnd
    OR s.source_record_ref
           IS DISTINCT FROM q.source_record_ref
  );
~~~

Kỳ vọng **0 dòng sai khác**. Sau sửa E06 giữ `MISSING_CUSTOMER` và E15 có `BAD_CURRENCY`. **Quarantine đủ không có nghĩa source quality đã tốt lên**; nó chỉ chứng minh pipeline đã định tuyến và lưu bằng chứng đúng.

### 7.5. Đối soát hai route cùng nhau, không double count

~~~sql
WITH routed AS (
    SELECT
        window_id,tenant_id,event_id,
        amount_vnd,'ACCEPT'::text AS route
    FROM dq_delivery_after
    UNION ALL
    SELECT
        window_id,tenant_id,event_id,
        amount_vnd,'QUARANTINE'
    FROM dq_quarantine_after
),
expected AS (
    SELECT
        window_id,tenant_id,event_id,
        amount_vnd
    FROM dq_source_orders
),
unexpected_or_missing AS (
    (
        SELECT
            window_id,tenant_id,event_id
        FROM routed
        EXCEPT
        SELECT
            window_id,tenant_id,event_id
        FROM expected
    )
    UNION ALL
    (
        SELECT
            window_id,tenant_id,event_id
        FROM expected
        EXCEPT
        SELECT
            window_id,tenant_id,event_id
        FROM routed
    )
)
SELECT * FROM unexpected_or_missing;
~~~

Kỳ vọng **0 dòng**, nhưng `EXCEPT` một mình không bắt duplicated rows. Phải kèm:

~~~sql
SELECT window_id,tenant_id,event_id,
       COUNT(*) AS route_occurrences
FROM (
    SELECT window_id,tenant_id,event_id
    FROM dq_delivery_after
    UNION ALL
    SELECT window_id,tenant_id,event_id
    FROM dq_quarantine_after
) x
GROUP BY window_id,tenant_id,event_id
HAVING COUNT(*)<>1;
~~~

Kỳ vọng **0 dòng**. Đây là invariant **mỗi expected source ID đi đúng một route**, với thêm reason/content equality và source manifest coverage. Nếu một ID vừa accepted vừa quarantine, counts có thể tổng hợp sai dù từng bảng riêng không có duplicate.

---

## 8. Chứng nhận kết quả bằng bộ assertions có thể tái lập

### 8.1. Assert các counts và amounts đã phê duyệt

~~~sql
DO $$
DECLARE
    source_n bigint;
    source_amount numeric;
    accepted_n bigint;
    accepted_amount numeric;
    quarantine_n bigint;
    quarantine_amount numeric;
    after_duplicate_count bigint;
BEGIN
    SELECT COUNT(*),SUM(amount_vnd)
    INTO source_n,source_amount
    FROM dq_source_orders;

    SELECT COUNT(*),SUM(amount_vnd)
    INTO accepted_n,accepted_amount
    FROM dq_delivery_after;

    SELECT COUNT(*),SUM(amount_vnd)
    INTO quarantine_n,quarantine_amount
    FROM dq_quarantine_after;

    SELECT COUNT(*) INTO after_duplicate_count
    FROM (
        SELECT window_id,tenant_id,event_id
        FROM (
            SELECT window_id,tenant_id,event_id
            FROM dq_delivery_after
            UNION ALL
            SELECT window_id,tenant_id,event_id
            FROM dq_quarantine_after
        ) all_routes
        GROUP BY window_id,tenant_id,event_id
        HAVING COUNT(*)<>1
    ) duplicate_keys;

    IF source_n<>16 OR source_amount<>13600000
      OR accepted_n<>14 OR accepted_amount<>11500000
      OR quarantine_n<>2 OR quarantine_amount<>2100000
      OR after_duplicate_count<>0 THEN
        RAISE EXCEPTION
            'Backfill count/amount/unique invariants failed';
    END IF;

    RAISE NOTICE
        'Backfill fixture: 16 source = 14 accept + 2 quarantine';
END $$;
~~~

**Đây là kiểm thử fixture**, chưa phải chứng nhận data quality production. Bất kỳ thao tác thay đổi source IDs/rules phải đi kèm update golden tests đã được chủ sở hữu nghiệp vụ duyệt. Source và target sums ở đây cùng currency VND; **không cộng tiền của VND/USD/EUR trong cùng amount**.

### 8.2. Assert đúng tám thao tác đã lập kế hoạch

~~~sql
SELECT
    action_code,
    COUNT(*) AS action_count
FROM dq_repair_plan
GROUP BY action_code
ORDER BY action_code;

SELECT
    COUNT(*) AS planned_actions
FROM dq_repair_plan;
~~~

Kỳ vọng tổng **8**; hai insert missing, hai stale replacements, hai retry exclusions, một unexpected exclusion, một quarantine insert. Nếu plan sau khi cutover tự tính lại trên bảng đã sửa sẽ ra 0, vì vậy **giữ immutable plan artifact trước cutover** để chứng minh đã làm gì; view demo vẫn tham chiếu before snapshot bất biến.

### 8.3. Kiểm chất lượng nguồn không được xóa sau backfill

~~~sql
SELECT
    source_quality_reason,
    COUNT(*) AS events,
    SUM(amount_vnd) AS amount_vnd
FROM dq_source_classified
GROUP BY source_quality_reason
ORDER BY source_quality_reason;

SELECT
    event_id,
    event_time,received_at,
    EXTRACT(EPOCH FROM (received_at-event_time))/60
        AS arrival_delay_minutes
FROM dq_source_classified
WHERE timeliness_state='LATE_SLA';
~~~

Kỳ vọng:

- `VALID:14`, `MISSING_CUSTOMER:1` (E06), `BAD_CURRENCY:1` (E15).
- `LATE_SLA:1` (E10), arrival delay **22 phút**, SLA **10 phút**, vượt **12 phút**.
- Original event/received times vẫn thuộc nguồn W2 và không bị viết lại khi backfill hoàn tất.

**Không kết luận E10 “đã đúng hạn sau replay”.** Nếu consumer cần dữ liệu trước cutoff 09:10, incident cũng cần restatement và báo cáo timeliness breach.

---

## 9. Chứng minh sáu chiều DQ — không chỉ kiểm đường đi accepted/quarantine

Phép nạp bù ở phần 7 chỉ chứng minh **pipeline đã khôi phục đúng projection theo hợp đồng routing**. Ta còn phải đánh giá quality rules trên cả 16 source logical records để thấy **hai nguồn không hợp lệ và một SLA late** vẫn còn.

### 9.1. Khai báo reference và catalog quy tắc có version

~~~sql
CREATE TEMP TABLE dq_customer_master (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,customer_id),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_master VALUES
    ('A','A01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','B01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_rule_catalog (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    PRIMARY KEY (rule_id,rule_version)
);

INSERT INTO dq_rule_catalog VALUES
    ('CUSTOMER_REQUIRED','DQ-v1','COMPLETENESS',
     TRUE,'identity-steward'),
    ('AMOUNT_POSITIVE','DQ-v1','VALIDITY',
     TRUE,'payment-owner'),
    ('CURRENCY_ALLOWED','DQ-v1','VALIDITY',
     TRUE,'commerce-owner'),
    ('LEDGER_MATCH','DQ-v1','ACCURACY',
     TRUE,'payment-owner'),
    ('CUSTOMER_FK','DQ-v1','CONSISTENCY',
     TRUE,'identity-steward'),
    ('EVENT_ID_UNIQUE','DQ-v1','UNIQUENESS',
     TRUE,'orders-owner'),
    ('RECEIVED_WITHIN_SLA','DQ-v1','TIMELINESS',
     FALSE,'pipeline-oncall');
~~~

**Giới hạn mô hình:** `dq_customer_master` và `ledger_amount_vnd` là nguồn truth được **giả định** trong fixture; hệ thật phải bảo đảm reference finalized, effective-dated, độc lập, chống chồng khoảng hiệu lực và truy vết authority. Catalog cho thấy timeliness là **soft warning**, còn thiếu customer/currency là hard source-quality findings. Các rule phiên bản `DQ-v1` phải giữ định nghĩa khi replay; đổi whitelist currency mà không đổi rule version sẽ làm trend sai.

### 9.2. Một verdict cho từng source event và rule

~~~sql
CREATE TEMP VIEW dq_full_source_verdicts AS
WITH feature AS (
    SELECT
        s.*,
        COUNT(*) OVER (
            PARTITION BY
                s.window_id,s.tenant_id,s.event_id
        ) AS source_id_group_size
    FROM dq_source_orders s
)
SELECT
    s.window_id,s.tenant_id,s.event_id,
    c.rule_id,c.rule_version,
    c.dimension,c.hard_block,
    v.verdict,v.reason_code
FROM feature s
CROSS JOIN LATERAL (
    VALUES
    (
        'CUSTOMER_REQUIRED'::text,
        CASE WHEN s.customer_id IS NULL
               OR BTRIM(s.customer_id)=''
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.customer_id IS NULL
               OR BTRIM(s.customer_id)=''
             THEN 'REQUIRED_ID_MISSING'
             ELSE 'CHECK_OK' END
    ),
    (
        'AMOUNT_POSITIVE',
        CASE WHEN s.amount_vnd IS NULL
               OR s.amount_vnd<=0
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.amount_vnd IS NULL
               OR s.amount_vnd<=0
             THEN 'AMOUNT_NOT_POSITIVE'
             ELSE 'CHECK_OK' END
    ),
    (
        'CURRENCY_ALLOWED',
        CASE WHEN s.currency IS NULL
               OR s.currency NOT IN ('VND','USD')
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.currency IS NULL
               OR s.currency NOT IN ('VND','USD')
             THEN 'CURRENCY_NOT_ALLOWED'
             ELSE 'CHECK_OK' END
    ),
    (
        'LEDGER_MATCH',
        CASE WHEN s.ledger_amount_vnd IS NULL
             THEN 'UNKNOWN'
             WHEN s.amount_vnd
                  IS DISTINCT FROM s.ledger_amount_vnd
             THEN 'FAIL'
             ELSE 'PASS' END,
        CASE WHEN s.ledger_amount_vnd IS NULL
             THEN 'LEDGER_EVIDENCE_MISSING'
             WHEN s.amount_vnd
                  IS DISTINCT FROM s.ledger_amount_vnd
             THEN 'AMOUNT_LEDGER_MISMATCH'
             ELSE 'CHECK_OK' END
    ),
    (
        'CUSTOMER_FK',
        CASE
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN NOT EXISTS (
                SELECT 1 FROM dq_customer_master m
                WHERE m.tenant_id=s.tenant_id
                  AND m.customer_id=s.customer_id
                  AND s.event_time>=m.valid_from
                  AND s.event_time<m.valid_to
            ) THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NO_PARENT_KEY_TO_CHECK'
            WHEN NOT EXISTS (
                SELECT 1 FROM dq_customer_master m
                WHERE m.tenant_id=s.tenant_id
                  AND m.customer_id=s.customer_id
                  AND s.event_time>=m.valid_from
                  AND s.event_time<m.valid_to
            ) THEN 'PARENT_NOT_FOUND'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'EVENT_ID_UNIQUE',
        CASE WHEN s.source_id_group_size>1
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.source_id_group_size>1
             THEN 'DUPLICATE_SOURCE_ID'
             ELSE 'CHECK_OK' END
    ),
    (
        'RECEIVED_WITHIN_SLA',
        CASE WHEN s.received_at >
                      s.event_time+INTERVAL '10 minutes'
             THEN 'FAIL'
             ELSE 'PASS' END,
        CASE WHEN s.received_at >
                      s.event_time+INTERVAL '10 minutes'
             THEN 'SLA_LATE_ARRIVAL'
             ELSE 'CHECK_OK' END
    )
) AS v(rule_id,verdict,reason_code)
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version='DQ-v1';
~~~

Bảng verdict dạng dài có **16×7=112 kết quả**. `EVENT_ID_UNIQUE` kiểm **source logical grain**, không phải raw physical deliveries đã retry. Ở production, nếu business identity là `(source_id,tenant_id,event_id)` hoặc cần `business_order_key` khác event ID, phải đổi rule grain/version đúng hợp đồng.

### 9.3. Tính lại rule measurements và findings

~~~sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable
FROM dq_full_source_verdicts
GROUP BY rule_id
ORDER BY rule_id;

SELECT
    COUNT(*) AS total_rule_verdicts,
    COUNT(*) FILTER (WHERE verdict='PASS') AS passed,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS failed,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS affected_events,
    COUNT(*) FILTER (
        WHERE hard_block AND verdict='FAIL'
    ) AS hard_findings
FROM dq_full_source_verdicts;
~~~

| Rule | PASS | FAIL | UNKNOWN | N/A |
| --- | ---: | ---: | ---: | ---: |
| CUSTOMER_REQUIRED | 15 | **1** | 0 | 0 |
| AMOUNT_POSITIVE | 16 | 0 | 0 | 0 |
| CURRENCY_ALLOWED | 15 | **1** | 0 | 0 |
| LEDGER_MATCH | 16 | 0 | 0 | 0 |
| CUSTOMER_FK | 15 | 0 | 0 | **1** |
| EVENT_ID_UNIQUE | 16 | 0 | 0 | 0 |
| RECEIVED_WITHIN_SLA | 15 | **1** | 0 | 0 |
| **Tổng** | **108** | **3** | **0** | **1** |

**112 verdicts = 108 PASS + 3 FAIL + 1 N/A**, eligible=111. Có **3 distinct affected events** E06/E10/E15, trong đó **2 hard source-quality findings** và **1 soft timeliness finding**. Mặc dù sau backfill target accepted đủ 14 source-valid IDs, không thể tự khai `source quality pass 100%`.

### 9.4. Mẫu số theo rule khác mẫu số theo routing

- `SOURCE_EXPECTED=16` là 16 logical events.
- `ROUTE_ACCEPT=14`, `ROUTE_QUARANTINE=2`, tổng đúng 16.
- `RULE_OBSERVATIONS=112`, nhưng `RULE_ELIGIBLE=111` vì E06 customer FK N/A.
- `RULE_PASS_SHARE=108/111≈97,30%`, **không phải tỷ lệ “đơn sạch”**.
- `FULL_RULE_CLEAN_EVENTS=13` nếu clean nghĩa **không FAIL/UNKNOWN ở bất kỳ required rule nào**: E06 (required), E10 (SLA) và E15 (currency) có FAIL. Nếu chính sách chỉ yêu cầu hard rules, có **14 source-hard-clean** và hai quarantine; nhưng E10 vẫn có breach mềm phải giữ.
- `SLA_LATE=1` là lỗi đã xảy ra, **không xóa sau khi ghi lại payload**.

Một dashboard chỉ hiển thị “quality 97,30%” có thể đánh lừa người dùng: **hai bản ghi bị quarantine và một SLA breach vẫn tồn tại**. Luôn có status và counts cùng số đo.

### 9.5. Kiểm execution coverage, không tin “0 finding”

~~~sql
WITH expected AS (
    SELECT
        s.window_id,s.tenant_id,s.event_id,
        r.rule_id
    FROM dq_source_orders s
    CROSS JOIN dq_rule_catalog r
    WHERE r.rule_version='DQ-v1'
),
actual AS (
    SELECT window_id,tenant_id,event_id,rule_id
    FROM dq_full_source_verdicts
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
)
SELECT 'MISSING_RULE_RESULT' AS issue,* FROM missing
UNION ALL
SELECT 'UNEXPECTED_RULE_RESULT',* FROM unexpected;
~~~

Kỳ vọng **0 dòng**. Production **expected rules phải đến từ independent approved assignments theo scope/effective time**, không lấy danh sách dựa trên những rule rows hiện có sau thất bại. Ngoài exact keys, cần xét duplicate verdict rows, reference authority and version integrity.

---

## 10. Quality gate sau backfill: kết quả tốt về pipeline vẫn có thể HOLD

### 10.1. Mô hình hai trục và bốn trạng thái

| Trục | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| **Pipeline reconciliation** | `RECONCILED` | Source manifest, accepted+quarantine, exact IDs, revisions, amounts, rule coverage khớp. |
| **Pipeline reconciliation** | `HOLD_EVIDENCE` | Nguồn/manifest/reference/rule execution chưa đủ. |
| **Quality decision** | `PASS_FULL` | Không vi phạm hợp đồng công bố trên toàn tập eligible. |
| **Quality decision** | `PARTIAL_PENDING_APPROVAL` | Có quarantined records hoặc quality warnings, cần consumer agreement và excluded manifest. |
| **Quality decision** | `BLOCK_PUBLISH` | Có hard findings chưa được xử lý theo policy hoặc không thể tách an toàn. |
| **Consumer state** | `ACK_PENDING` | Corrected revision chưa được downstream xác nhận. |

Trong fixture **source hard FAIL 2** đã được **cô lập trong quarantine**, nhưng **source quality không tự biến thành PASS**. Nếu consumer chấp nhận chỉ 14 accepted IDs với **explicit excluded IDs E06/E15** và timeliness warning E10, có thể xem là **PARTIAL_PENDING_APPROVAL**; không tự phát hành nếu hợp đồng yêu cầu all-source compliance.

### 10.2. Quyết định đúng theo business contract

Trước khi công bố bản sửa, thống nhất:

1. Có cho phép **partial publish** khi 2/16 source IDs bị quarantine không?
2. Có downstream nào cần nhìn thấy **14 accepted + 2 quarantine statuses**, thay vì một bảng 14 dòng im lặng?
3. Consumer đã nhận bản lỗi E99/retries/stale chưa, cần **retraction/restatement** đến đâu?
4. E10 late có làm vi phạm reporting cutoff, settlement SLA hoặc phạt hợp đồng không?
5. Reference/customer master đã final đúng as-of chưa?
6. Nếu consent/access policy thay đổi, corrections có được gửi tới mọi consumers như nhau không?
7. Ai phê duyệt release, ai kiểm ACK và khi nào đóng incident?

**Không tự mặc định “quarantine đủ nên PASS_FULL”.** Một pipeline có thể hoàn tất kỹ thuật nhưng vẫn cần quyết định của steward, payment owner và consumer.

### 10.3. Ví dụ kết quả báo cáo hai trục

~~~text
INCIDENT=INC-DQ-2026-1210
PLAN_REVISION=PLAN-v1
DATASET=orders_fixture
SOURCE_SNAPSHOT=SRC-CANONICAL-v2
REFERENCE_SNAPSHOT=CUSTOMER-REF-v1
RULE_POLICY=DQ-v1
ASSESSMENT_AS_OF=2026-12-10T11:00:00+07:00
SOURCE_EXPECTED_LOGICAL=16
SOURCE_EXPECTED_AMOUNT_VND=13600000
BEFORE_ACCEPTED_PHYSICAL=15
BEFORE_ACCEPTED_DISTINCT=13
BEFORE_QUARANTINE=1
PLANNED_ACTIONS=8
AFTER_ACCEPTED_LOGICAL=14
AFTER_ACCEPTED_AMOUNT_VND=11500000
AFTER_QUARANTINE_LOGICAL=2
AFTER_QUARANTINE_AMOUNT_VND=2100000
POST_REPAIR_MISSING=0
POST_REPAIR_UNEXPECTED=0
POST_REPAIR_STALE=0
POST_REPAIR_DUPLICATE_CURRENT=0
SOURCE_QUALITY_HARD_FINDINGS=2
SOURCE_TIMELINESS_BREACHES=1
SOURCE_RULE_VERDICTS=112
SOURCE_RULE_PASS=108
SOURCE_RULE_FAIL=3
SOURCE_RULE_UNKNOWN=0
SOURCE_RULE_NOT_APPLICABLE=1
SOURCE_ELIGIBLE_RULE_OBSERVATIONS=111
PIPELINE_STATE=RECONCILED
RELEASE_CANDIDATE=PARTIAL_PENDING_APPROVAL
EXCLUDED_SOURCE_IDS=E06,E15
LATE_SOURCE_IDS=E10
CONSUMER_ACK=ACK_PENDING
~~~

Dòng trên là **mẫu báo cáo**, không phải bằng chứng ký số. Khi đưa vào production, lưu immutable evaluation revision cùng source/manifest/checksum refs, approvals, operator identity, audit timestamps, rollback pointer và retention policy. Không đưa raw customer IDs, PII hay account secrets vào telemetry công khai.

---

## 11. Triển khai nạp bù thực tế: canary, idempotency, cutover

### 11.1. Ma trận lựa chọn chiến lược

| Chiến lược | Khi phù hợp | Rủi ro cần bảo vệ |
| --- | --- | --- |
| **Full snapshot rebuild** | Tập dữ liệu nhỏ, deterministic, nguồn đóng băng, downtime/cutover được phép. | Chi phí lớn, nguy cơ xóa state mới đến, consumer cutover. |
| **Incremental diff-based patch** | Chỉ một số logical keys/partitions sai, source revisions xác minh. | Thiếu dependency invalidation, retries, chồng ghi CDC. |
| **Partition backfill** | Blast radius theo tenant/date rõ, partition có source manifest. | Partition boundary chồng, late windows, hot partitions. |
| **CDC replay từ checkpoint** | Log có offsets/revisions và semantics cập nhật rõ. | Retry/double effects, tombstones, reordering, retention cutoff. |
| **Shadow dual-run/canary** | Cần so old/new trước khi chuyển consumer. | Chi phí gấp đôi, nguồn dữ liệu drift, mixing policy versions. |
| **Manual business correction** | Nguồn truth sai, cần con người phê duyệt. | Không tự biến sửa nguồn thành replay transport. |

### 11.2. Idempotency key khác với source business key

Một phương án:

~~~text
repair_action_id =
  hash(incident_id, plan_revision, source_snapshot_id,
       scope_id, logical_event_key, action_type,
       expected_source_revision, target_delivery_id)
~~~

`hash` ở đây là **ký hiệu thiết kế**, không phải thuật toán ký/authentication. Hash không thay thế preconditions, authorization hay chống ghi chồng. Retry cùng `repair_action_id` và cùng payload phải no-op hoặc trả cùng kết quả; cùng key nhưng payload khác phải báo **CONFLICT**, không lặng lẽ `DO NOTHING`.

Một source event có thể có **nhiều physical deliveries**, vì vậy action loại retry phải có **target_delivery_id**; action update canonical record phải có **expected old revision/value/hash**; action insert phải có **absence precondition**. Chỉ khóa theo `event_id` có thể làm mất thao tác cần thực hiện.

### 11.3. Checklist trước khi chạy canary

- Freeze `source_snapshot_id`, manifest, policy/ref/evaluator versions.
- Đánh giá health của read replicas/DB, lock contention và available capacity.
- Định nghĩa một canary scope **nhỏ, có thể so exact IDs** (ví dụ W1/A trong fixture).
- Lưu baseline/source/target before snapshot IDs và expected plan actions.
- Max row/amount bounds, timeout, retry budget, backpressure và consumer impact budget.
- Tạo durable staging và rollback artifact; không chỉ dựa vào transaction rollback nếu các consumer đã thấy output.
- Ghi `canary_result=PASS/HOLD/ROLLBACK` kèm reviewer.
- Chỉ mở rộng sau khi canary khớp exact source keys, revisions và quality counts.

### 11.4. Luồng commit an toàn khi scale lớn

~~~text
1  Acquire incident/partition fencing token.
2  Validate approved plan revision and input digests.
3  Read immutable source/target snapshot or bounded partition.
4  For each action, compare target precondition:
   - expected old revision/hash/value or expected absence;
   - if mismatch -> CONFLICT, stop scope.
5  Apply to versioned staging/current projection idempotently.
6  Persist all rule verdicts, findings, quarantine and lineage.
7  Reconcile exact source/target IDs and per-rule outcomes.
8  Emit completion audit + outbox for consumer corrections.
9  Commit sink and checkpoint consistently within boundary.
10 Cut over only approved scope/revision; notify consumers.
11 Verify consumer readback and ACK; monitor CDC catch-up.
12 Release lock/fence after state and audit are durable.
~~~

Nếu DB, object store, Kafka và API consumer không dùng chung một transaction, cần **outbox/inbox, retry, idempotent consumers, exactly-once-effects design hoặc at-least-once + exact reconciliation**. Không hứa “exactly-once” chỉ vì có unique key trên một bảng.

### 11.5. Rollback không phải xóa audit

Khi rollback:
- Đưa **consumer pointer** về version last-known-good nếu được phép, không chỉnh source truth cũ.
- Giữ before/attempted-after, plan, error logs và finding evidence.
- Dừng các writers bị fencing; xử lý CDC mới đến bằng manifest/checkpoint.
- Đối soát consumer đang dùng phiên bản nào; nếu đã nhận bản sai, phát compensating event/retraction.
- Kiểm inventory và tiền theo cùng snapshots trước khi thử lại.
- Mở incident version mới nếu nguyên nhân đã khác.

Đừng tuyên bố rollback hoàn tất chỉ vì SQL `ROLLBACK` thành công trong một database: dữ liệu đã xuất tới warehouse/cache/API có thể phải được đính chính riêng.

### 11.6. Test race với nguồn thay đổi trong lúc backfill

Một trường hợp nguy hiểm: plan xác nhận E03 source revision2 amount300k; trước khi thực thi, nguồn nhận revision3 amount320k. Nếu vẫn apply revision2 vào current state mà không snapshot/revision policy, có thể **downgrade phiên bản nguồn**. Quyết định hợp lệ tùy contract:

- **Historical snapshot backfill:** ghi vào lịch sử đúng `SRC-v2` nhưng không tự ghi đè current projection v3; report versioned.
- **Current-state repair:** cập nhật plan và source snapshot sang v3, đánh giá lại dependencies và assertions.
- **CDC merge:** fencing/compare-and-set bảo vệ revision order, không cho v2 đè v3.

**Không dùng `source_revision>target_revision` như phép so duy nhất** nếu revision namespaces khác nhau giữa sources. Cần source identity, version lineage và ordering contract được phê duyệt.

---

## 12. Java 17: lập kế hoạch và đối chiếu độc lập

Đoạn Java dưới đây tạo **một bộ kiểm tra chéo độc lập với SQL**. Nó tự dựng source 16 records, raw target trước sửa, quarantine trước sửa, tự sinh plan và áp lên **các cấu trúc staging trong RAM** rồi assert exact IDs/content và source quality. **Không** kết nối DB production hoặc thực thi data mutation trên hệ thật. Giữ Java file tên `BackfillIncidentReconciliation.java` khi thực hành; lớp có `public static void main` và dùng thư viện chuẩn Java 17.

### 12.1. Chương trình hoàn chỉnh

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public class BackfillIncidentReconciliation {

    enum ActionCode {
        INSERT_MISSING,
        REPLACE_STALE,
        EXCLUDE_RETRY,
        EXCLUDE_UNEXPECTED,
        INSERT_QUARANTINE
    }

    enum Rule {
        CUSTOMER_REQUIRED(true),
        AMOUNT_POSITIVE(true),
        CURRENCY_ALLOWED(true),
        LEDGER_MATCH(true),
        CUSTOMER_FK(true),
        EVENT_ID_UNIQUE(true),
        RECEIVED_WITHIN_SLA(false);

        final boolean hard;
        Rule(boolean hard) { this.hard = hard; }
    }

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    record Scope(String window,String tenant) {}

    record Key(String window,String tenant,String eventId) {
        Scope scope() {
            return new Scope(window,tenant);
        }
    }

    record Source(
        Key key,int revision,String customerId,
        BigDecimal amount,BigDecimal ledger,
        String currency,Instant eventAt,Instant receivedAt,
        String sourceRef
    ) {}

    record Delivery(
        String deliveryId,Key key,int revision,
        BigDecimal amount,String currency,String sourceRef
    ) {}

    record Quarantine(
        Key key,int revision,BigDecimal amount,
        String reason,String sourceRef
    ) {}

    record Repair(
        ActionCode code,Key key,String deliveryId
    ) {}

    static final class Counts {
        long pass,fail,unknown,na,hard;

        void add(Verdict verdict,boolean hardRule) {
            switch (verdict) {
                case PASS -> pass=Math.addExact(pass,1);
                case FAIL -> {
                    fail=Math.addExact(fail,1);
                    if (hardRule) hard=Math.addExact(hard,1);
                }
                case UNKNOWN ->
                    unknown=Math.addExact(unknown,1);
                case NOT_APPLICABLE ->
                    na=Math.addExact(na,1);
            }
        }

        long total() {
            return Math.addExact(
                Math.addExact(pass,fail),
                Math.addExact(unknown,na)
            );
        }

        long eligible() {
            return Math.addExact(
                Math.addExact(pass,fail),unknown
            );
        }
    }

    static void require(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static BigDecimal money(long value) {
        return BigDecimal.valueOf(value);
    }

    static String id(int n) {
        return String.format(Locale.ROOT,"E%02d",n);
    }

    static Source source(int n) {
        String window=n<=8 ? "W1" : "W2";
        String tenant=n<=4 || n>=9 && n<=12
            ? "A" : "B";
        String eventId=id(n);
        Key key=new Key(window,tenant,eventId);

        String businessDate=window.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        Instant eventAt=Instant.parse(
            businessDate+"T02:00:00Z"
        );
        Instant receivedAt=Instant.parse(
            businessDate+(n==10
                ? "T02:22:00Z" : "T02:05:00Z")
        );

        return new Source(
            key,
            n==3 || n==10 ? 2 : 1,
            n==6 ? null
                : tenant.equals("A") ? "A01" : "B01",
            money(n*100000L),
            money(n*100000L),
            n==15 ? "XXX" : "VND",
            eventAt,receivedAt,
            "source:SRC-CANONICAL-v2:"+eventId
        );
    }

    static List<Source> sourceSnapshot() {
        List<Source> rows=new ArrayList<>();
        for (int n=1;n<=16;n++) rows.add(source(n));
        return List.copyOf(rows);
    }

    // Manifest được khai báo độc lập với target received.
    static Map<Scope,Set<String>> expectedIds() {
        Map<Scope,Set<String>> m=new HashMap<>();
        m.put(
            new Scope("W1","A"),
            Set.of("E01","E02","E03","E04")
        );
        m.put(
            new Scope("W1","B"),
            Set.of("E05","E06","E07","E08")
        );
        m.put(
            new Scope("W2","A"),
            Set.of("E09","E10","E11","E12")
        );
        m.put(
            new Scope("W2","B"),
            Set.of("E13","E14","E15","E16")
        );
        return Map.copyOf(m);
    }

    static String qualityReason(Source s) {
        if (s.customerId()==null
                || s.customerId().trim().isEmpty()) {
            return "MISSING_CUSTOMER";
        }
        if (s.amount()==null || s.amount().signum()<=0) {
            return "AMOUNT_NOT_POSITIVE";
        }
        if (s.currency()==null
                || !Set.of("VND","USD")
                    .contains(s.currency())) {
            return "BAD_CURRENCY";
        }
        return "VALID";
    }

    static boolean accepted(Source s) {
        return qualityReason(s).equals("VALID");
    }

    static Delivery fromSource(
        String deliveryId,Source s
    ) {
        return new Delivery(
            deliveryId,s.key(),s.revision(),
            s.amount(),s.currency(),s.sourceRef()
        );
    }

    static List<Delivery> deliveredBefore(
        List<Source> source
    ) {
        List<Delivery> rows=new ArrayList<>();
        for (Source s:source) {
            if (!accepted(s)) continue;
            if (Set.of("E02","E12")
                    .contains(s.key().eventId())) continue;

            String eventId=s.key().eventId();
            int revision=Set.of("E03","E10")
                    .contains(eventId)
                ? 1 : s.revision();
            BigDecimal amount=eventId.equals("E03")
                ? money(250000)
                : eventId.equals("E10")
                    ? money(900000)
                    : s.amount();

            rows.add(new Delivery(
                "raw-"+eventId,s.key(),
                revision,amount,s.currency(),s.sourceRef()
            ));
        }

        for (String eventId:List.of("E04","E13")) {
            Delivery base=rows.stream()
                .filter(d->d.key().eventId().equals(eventId))
                .findFirst().orElseThrow();

            rows.add(new Delivery(
                "retry-"+eventId,
                base.key(),base.revision(),
                base.amount(),base.currency(),
                base.sourceRef()
            ));
        }

        rows.add(new Delivery(
            "raw-E99",
            new Key("W2","B","E99"),
            1,money(999000),"VND",
            "untrusted:unexpected:E99"
        ));
        return List.copyOf(rows);
    }

    static Map<Key,Quarantine> quarantineBefore(
        List<Source> source
    ) {
        Map<Key,Quarantine> q=new HashMap<>();
        for (Source s:source) {
            if (s.key().eventId().equals("E06")) {
                q.put(s.key(),new Quarantine(
                    s.key(),s.revision(),s.amount(),
                    qualityReason(s),s.sourceRef()
                ));
            }
        }
        return q;
    }

    static Map<Key,Source> indexSources(
        List<Source> source,boolean wantAccepted
    ) {
        Map<Key,Source> indexed=new HashMap<>();
        for (Source s:source) {
            if (accepted(s)!=wantAccepted) continue;
            require(
                indexed.putIfAbsent(s.key(),s)==null,
                "SOURCE_DUPLICATE_KEY"
            );
        }
        return indexed;
    }

    static Map<Key,List<Delivery>> groupDeliveries(
        List<Delivery> deliveries
    ) {
        Map<Key,List<Delivery>> groups=new HashMap<>();
        for (Delivery d:deliveries) {
            groups.computeIfAbsent(
                d.key(),k->new ArrayList<>()
            ).add(d);
        }

        Comparator<Delivery> keepPriority=
            Comparator.<Delivery>comparingInt(
                d->d.deliveryId().startsWith("raw-")
                    ? 0 : 1
            ).thenComparing(Delivery::deliveryId);

        groups.values().forEach(
            list->list.sort(keepPriority)
        );
        return groups;
    }

    static boolean equalsCanonical(
        Delivery d,Source s
    ) {
        return d.revision()==s.revision()
            && d.amount().compareTo(s.amount())==0
            && d.currency().equals(s.currency())
            && d.sourceRef().equals(s.sourceRef());
    }

    static List<Repair> makePlan(
        Map<Key,Source> acceptedSource,
        Map<Key,Source> invalidSource,
        List<Delivery> before,
        Map<Key,Quarantine> quarantineBefore
    ) {
        Map<Key,List<Delivery>> groups=
            groupDeliveries(before);
        List<Repair> actions=new ArrayList<>();

        for (Source expected:acceptedSource.values()) {
            Key key=expected.key();
            List<Delivery> delivered=
                groups.getOrDefault(key,List.of());

            if (delivered.isEmpty()) {
                actions.add(new Repair(
                    ActionCode.INSERT_MISSING,key,null
                ));
            } else {
                Delivery current=delivered.get(0);
                if (!equalsCanonical(current,expected)) {
                    actions.add(new Repair(
                        ActionCode.REPLACE_STALE,
                        key,current.deliveryId()
                    ));
                }

                for (int i=1;i<delivered.size();i++) {
                    actions.add(new Repair(
                        ActionCode.EXCLUDE_RETRY,
                        key,delivered.get(i).deliveryId()
                    ));
                }
            }
        }

        for (Map.Entry<Key,List<Delivery>> entry
                :groups.entrySet()) {
            if (acceptedSource.containsKey(entry.getKey()))
                continue;

            for (Delivery d:entry.getValue()) {
                actions.add(new Repair(
                    ActionCode.EXCLUDE_UNEXPECTED,
                    d.key(),d.deliveryId()
                ));
            }
        }

        for (Source invalid:invalidSource.values()) {
            if (!quarantineBefore.containsKey(
                    invalid.key())) {
                actions.add(new Repair(
                    ActionCode.INSERT_QUARANTINE,
                    invalid.key(),null
                ));
            }
        }

        actions.sort(
            Comparator.comparing(
                (Repair a)->a.code().name()
            ).thenComparing(a->a.key().eventId())
        );
        return List.copyOf(actions);
    }

    static BigDecimal sumDelivery(
        Iterable<Delivery> rows
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Delivery d:rows) {
            sum=sum.add(d.amount());
        }
        return sum;
    }

    static BigDecimal sumQuarantine(
        Iterable<Quarantine> rows
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Quarantine q:rows) {
            sum=sum.add(q.amount());
        }
        return sum;
    }

    static void checkMoney(
        BigDecimal actual,long expected,String message
    ) {
        require(
            actual.compareTo(money(expected))==0,
            message
        );
    }

    static Verdict evaluate(
        Source s,Rule rule,
        Map<Key,Source> allSource,
        boolean referenceFinal
    ) {
        return switch (rule) {
            case CUSTOMER_REQUIRED ->
                s.customerId()==null
                || s.customerId().trim().isEmpty()
                    ? Verdict.FAIL : Verdict.PASS;

            case AMOUNT_POSITIVE ->
                s.amount()==null
                || s.amount().signum()<=0
                    ? Verdict.FAIL : Verdict.PASS;

            case CURRENCY_ALLOWED ->
                s.currency()==null
                || !Set.of("VND","USD")
                    .contains(s.currency())
                    ? Verdict.FAIL : Verdict.PASS;

            case LEDGER_MATCH ->
                s.ledger()==null
                    ? Verdict.UNKNOWN
                    : s.amount()==null
                    || s.amount().compareTo(s.ledger())!=0
                        ? Verdict.FAIL : Verdict.PASS;

            case CUSTOMER_FK -> {
                if (s.customerId()==null
                    || s.customerId().trim().isEmpty()) {
                    yield Verdict.NOT_APPLICABLE;
                }
                if (!referenceFinal) yield Verdict.UNKNOWN;

                boolean present=
                    s.key().tenant().equals("A")
                    && s.customerId().equals("A01")
                    || s.key().tenant().equals("B")
                    && s.customerId().equals("B01");
                yield present ? Verdict.PASS : Verdict.FAIL;
            }

            case EVENT_ID_UNIQUE ->
                allSource.containsKey(s.key())
                    ? Verdict.PASS : Verdict.UNKNOWN;

            case RECEIVED_WITHIN_SLA ->
                s.receivedAt().isAfter(
                    s.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                ) ? Verdict.FAIL : Verdict.PASS;
        };
    }

    static void checkManifest(
        List<Source> source
    ) {
        Map<Scope,Set<String>> missing=new HashMap<>();
        expectedIds().forEach(
            (scope,ids)->missing.put(
                scope,new HashSet<>(ids)
            )
        );

        for (Source s:source) {
            Set<String> ids=missing.get(s.key().scope());
            require(
                ids!=null && ids.remove(s.key().eventId()),
                "SOURCE_NOT_IN_MANIFEST_OR_DUPLICATE"
            );
        }

        for (Set<String> ids:missing.values()) {
            require(ids.isEmpty(),"SOURCE_MANIFEST_GAP");
        }
    }

    public static void main(String[] args) {
        List<Source> source=sourceSnapshot();
        checkManifest(source);

        Map<Key,Source> expectedAccepted=
            indexSources(source,true);
        Map<Key,Source> expectedInvalid=
            indexSources(source,false);

        List<Delivery> before=deliveredBefore(source);
        Map<Key,Quarantine> qBefore=
            quarantineBefore(source);

        require(
            source.size()==16
            && expectedAccepted.size()==14
            && expectedInvalid.size()==2,
            "SOURCE_SCOPE"
        );

        require(before.size()==15,"BEFORE_PHYSICAL");
        require(
            groupDeliveries(before).size()==13,
            "BEFORE_DISTINCT"
        );
        checkMoney(
            sumDelivery(before),12649000,
            "BEFORE_RAW_AMOUNT"
        );
        require(qBefore.size()==1,"QUARANTINE_BEFORE");
        checkMoney(
            sumQuarantine(qBefore.values()),600000,
            "QUARANTINE_BEFORE_AMOUNT"
        );

        List<Repair> plan=makePlan(
            expectedAccepted,expectedInvalid,
            before,qBefore
        );
        Map<ActionCode,Integer> actions=
            new EnumMap<>(ActionCode.class);

        for (Repair p:plan) {
            actions.merge(p.code(),1,Integer::sum);
        }
        require(
            plan.size()==8
            && actions.get(ActionCode.INSERT_MISSING)==2
            && actions.get(ActionCode.REPLACE_STALE)==2
            && actions.get(ActionCode.EXCLUDE_RETRY)==2
            && actions.get(
                ActionCode.EXCLUDE_UNEXPECTED
            )==1
            && actions.get(
                ActionCode.INSERT_QUARANTINE
            )==1,
            "PLAN_COUNTS"
        );

        Map<String,Delivery> after=new LinkedHashMap<>();
        for (Delivery d:before) {
            require(
                after.putIfAbsent(d.deliveryId(),d)==null,
                "PHYSICAL_DELIVERY_ID_DUPLICATE"
            );
        }

        Map<Key,Quarantine> qAfter=
            new HashMap<>(qBefore);

        for (Repair action:plan) {
            Key key=action.key();
            switch (action.code()) {
                case EXCLUDE_RETRY,EXCLUDE_UNEXPECTED -> {
                    require(
                        after.remove(action.deliveryId())!=null,
                        "EXCLUSION_TARGET_MISSING"
                    );
                }

                case REPLACE_STALE -> {
                    Source s=expectedAccepted.get(key);
                    require(s!=null,"STALE_SOURCE_MISSING");
                    Delivery old=after.get(action.deliveryId());
                    require(
                        old!=null && old.key().equals(key),
                        "STALE_PRECONDITION"
                    );
                    after.put(
                        action.deliveryId(),
                        fromSource(action.deliveryId(),s)
                    );
                }

                case INSERT_MISSING -> {
                    Source s=expectedAccepted.get(key);
                    require(s!=null,"INSERT_SOURCE_MISSING");
                    String deliveryId="backfill-"+key.eventId();
                    require(
                        after.putIfAbsent(
                            deliveryId,
                            fromSource(deliveryId,s)
                        )==null,
                        "INSERT_CONFLICT"
                    );
                }

                case INSERT_QUARANTINE -> {
                    Source s=expectedInvalid.get(key);
                    require(s!=null,"INVALID_SOURCE_MISSING");
                    require(
                        qAfter.putIfAbsent(
                            key,new Quarantine(
                                key,s.revision(),s.amount(),
                                qualityReason(s),s.sourceRef()
                            )
                        )==null,
                        "QUARANTINE_CONFLICT"
                    );
                }
            }
        }

        Set<Key> actualAccepted=new HashSet<>();
        for (Delivery d:after.values()) {
            Source expected=expectedAccepted.get(d.key());
            require(
                expected!=null
                && equalsCanonical(d,expected),
                "AFTER_CONTENT_MISMATCH"
            );
            require(
                actualAccepted.add(d.key()),
                "AFTER_DUPLICATE_LOGICAL_KEY"
            );
        }
        require(
            actualAccepted.equals(expectedAccepted.keySet()),
            "AFTER_ACCEPTED_ID_SET"
        );

        for (Map.Entry<Key,Quarantine> entry:
                qAfter.entrySet()) {
            Source s=expectedInvalid.get(entry.getKey());
            Quarantine q=entry.getValue();
            require(
                s!=null
                && q.revision()==s.revision()
                && q.amount().compareTo(s.amount())==0
                && q.reason().equals(qualityReason(s))
                && q.sourceRef().equals(s.sourceRef()),
                "AFTER_QUARANTINE_CONTENT_MISMATCH"
            );
        }
        require(
            qAfter.keySet().equals(expectedInvalid.keySet()),
            "AFTER_QUARANTINE_ID_SET"
        );

        Set<Key> routeUnion=new HashSet<>(actualAccepted);
        for (Key k:qAfter.keySet()) {
            require(
                routeUnion.add(k),
                "SOURCE_ID_IN_TWO_ROUTES"
            );
        }
        require(
            routeUnion.size()==16
            && after.size()==14
            && qAfter.size()==2,
            "ROUTE_CARDINALITY"
        );

        checkMoney(
            sumDelivery(after.values()),11500000,
            "AFTER_ACCEPTED_AMOUNT"
        );
        checkMoney(
            sumQuarantine(qAfter.values()),2100000,
            "AFTER_QUARANTINE_AMOUNT"
        );

        Counts verdicts=new Counts();
        Set<Key> affected=new HashSet<>();
        Set<Key> clean=new HashSet<>();

        Map<Key,Source> allSource=new HashMap<>();
        for (Source s:source) {
            require(
                allSource.putIfAbsent(s.key(),s)==null,
                "DUPLICATE_SOURCE_EVENT"
            );
        }

        for (Source s:source) {
            boolean failed=false;
            boolean unknown=false;
            for (Rule rule:Rule.values()) {
                Verdict v=evaluate(
                    s,rule,allSource,true
                );
                verdicts.add(v,rule.hard);
                if (v==Verdict.FAIL) failed=true;
                if (v==Verdict.UNKNOWN) unknown=true;
            }
            if (failed) affected.add(s.key());
            if (!failed && !unknown) clean.add(s.key());
        }

        require(
            verdicts.total()==112
            && verdicts.pass==108
            && verdicts.fail==3
            && verdicts.unknown==0
            && verdicts.na==1
            && verdicts.eligible()==111
            && verdicts.hard==2
            && affected.size()==3
            && clean.size()==13,
            "DQ_RULE_ORACLE"
        );

        long late=source.stream().filter(
            s->s.receivedAt().isAfter(
                s.eventAt().plus(
                    Duration.ofMinutes(10)
                )
            )
        ).count();
        require(late==1,"SLA_LATE_COUNT");

        Source e10=source.stream().filter(
            s->s.key().eventId().equals("E10")
        ).findFirst().orElseThrow();
        require(
            Duration.between(
                e10.eventAt(),e10.receivedAt()
            ).toMinutes()==22,
            "E10_ORIGINAL_LATENESS"
        );

        long totalVnd=0;
        for (Source s:source) {
            totalVnd=Math.addExact(
                totalVnd,s.amount().longValueExact()
            );
        }
        require(totalVnd==13600000,"SOURCE_TOTAL_VND");

        System.out.println(
            "SOURCE=16 AMOUNT_VND=13600000 "
            +"EXPECTED_ACCEPT=14 EXPECTED_QUARANTINE=2"
        );
        System.out.println(
            "BEFORE_ACCEPT_PHYSICAL=15 DISTINCT=13 "
            +"AMOUNT_VND=12649000 QUARANTINE=1"
        );
        System.out.printf(
            Locale.ROOT,
            "PLAN INSERT_MISSING=%d REPLACE_STALE=%d "
            +"EXCLUDE_RETRY=%d EXCLUDE_UNEXPECTED=%d "
            +"INSERT_QUARANTINE=%d TOTAL=%d%n",
            actions.get(ActionCode.INSERT_MISSING),
            actions.get(ActionCode.REPLACE_STALE),
            actions.get(ActionCode.EXCLUDE_RETRY),
            actions.get(ActionCode.EXCLUDE_UNEXPECTED),
            actions.get(ActionCode.INSERT_QUARANTINE),
            plan.size()
        );
        System.out.println(
            "AFTER_ACCEPT=14 AMOUNT_VND=11500000 "
            +"QUARANTINE=2 AMOUNT_VND=2100000 "
            +"MISSING=0 EXTRA=0 STALE=0"
        );
        System.out.printf(
            Locale.ROOT,
            "DQ_VERDICTS=%d PASS=%d FAIL=%d "
            +"UNKNOWN=%d N_A=%d HARD=%d "
            +"AFFECTED=%d CLEAN=%d LATE=%d%n",
            verdicts.total(),verdicts.pass,
            verdicts.fail,verdicts.unknown,
            verdicts.na,verdicts.hard,
            affected.size(),clean.size(),late
        );
        System.out.println(
            "ALL_BACKFILL_ASSERTIONS_PASS"
        );
    }
}
~~~

### 12.2. Kết quả Java kỳ vọng

~~~text
SOURCE=16 AMOUNT_VND=13600000 EXPECTED_ACCEPT=14 EXPECTED_QUARANTINE=2
BEFORE_ACCEPT_PHYSICAL=15 DISTINCT=13 AMOUNT_VND=12649000 QUARANTINE=1
PLAN INSERT_MISSING=2 REPLACE_STALE=2 EXCLUDE_RETRY=2 EXCLUDE_UNEXPECTED=1 INSERT_QUARANTINE=1 TOTAL=8
AFTER_ACCEPT=14 AMOUNT_VND=11500000 QUARANTINE=2 AMOUNT_VND=2100000 MISSING=0 EXTRA=0 STALE=0
DQ_VERDICTS=112 PASS=108 FAIL=3 UNKNOWN=0 N_A=1 HARD=2 AFFECTED=3 CLEAN=13 LATE=1
ALL_BACKFILL_ASSERTIONS_PASS
~~~

**Thận trọng với kết quả PASS:** Demo Java tạo snapshot trong RAM và thực hiện staging map operations. Nó **không thực hiện SQL**, không thử failure sau partial DB commit, không có distributed transaction, production ACL, ledger truth độc lập hay consumer ACK. Nội dung Java/SQL đều dựa vào cùng business casebook; muốn kiểm chứng thực tế phải có golden source/expected results được owner phê duyệt và chạy integration test trên DB/JDK phù hợp.

### 12.3. Những khác biệt dễ gây sai giữa Java và PostgreSQL

- PostgreSQL `numeric` và Java `BigDecimal` dùng đúng đơn vị VND; với nhiều currency phải tách group trước khi `SUM`.
- `BigDecimal.compareTo` so giá trị, không phụ thuộc scale 100.0 vs 100.00; `equals` có thể coi khác do scale.
- `String.trim()` và SQL `BTRIM` không hoàn toàn tương đương trên Unicode whitespace; cần contract chuẩn hóa xác định.
- Java `Map<Key,Source>` dùng `record` immutable key; PostgreSQL `PRIMARY KEY (window_id,tenant_id,event_id)` áp logical namespace tương đương.
- Java plan có thể chạy nhiều lần từ same before snapshot ra cùng keys, nhưng **apply lại trên after** cần idempotency checks; không chạy double insert hoặc dùng action cũ khi target revision đã đổi.
- PostgreSQL và Java dùng cùng dữ liệu E10 event-time UTC 02:00 = **09:00+07**; không dùng timezone mặc định máy để tính SLA.
- Java source enum `EVENT_ID_UNIQUE` trong demo dùng uniqueness đã được `indexSources`/`allSource` bảo vệ, không phát hiện duplicate raw deliveries ở source. Production uniqueness cần business-key/namespace và authoritative key group state.
- `sourceRef` chỉ là opaque label minh họa: không thể chứng minh cryptographic integrity bằng cách so một chuỗi tự tạo.

---

## 13. Giới hạn tải và tính toán rủi ro khi backfill lớn

### 13.1. Dự báo impact từ dry-run, không phán đoán theo số row

Một kế hoạch production phải có ít nhất:

| Chỉ số | Câu hỏi |
| --- | --- |
| `expected_source_keys` | Có bao nhiêu logical IDs trong các partition? |
| `physical_deliveries_to_scan` | Bao nhiêu raw deliveries cần đọc, gồm retry? |
| `actions_by_type` | Insert/update/exclude/quarantine bao nhiêu thao tác? |
| `read_bytes/write_bytes` | Khối lượng IO và chi phí materialized views? |
| `unique_group_count` | State memory cho dedup/uniqueness có bền vững? |
| `affected_tenants/windows` | Phạm vi blast radius có vượt approval không? |
| `source_version_age` | Manifest đã final, retention có cho replay không? |
| `consumer_lag` | Các consumer đang dùng dataset revision nào? |
| `throughput_limit` | DB quotas, log growth, batch rate, RPO/RTO? |
| `rollback_budget` | Có thể đưa current pointer về bản ổn định không? |
| `audit_size` | Findings/plan/action records có lưu bền và truy vết? |
| `quality_thresholds` | Hard veto, missing evidence, partial publish contract? |

Fixture có tám actions nhưng không từ đó suy chi phí 100 triệu records. Một `INSERT_MISSING` cũng có thể kích hoạt tham chiếu và reaggregation trên nhiều bảng; một `EXCLUDE_RETRY` có thể ảnh hưởng downstream event-driven consumers cần retraction.

### 13.2. Bounded chunking có bảo toàn identity

Một phương án xử lý batch:

~~~text
for each approved source partition:
    verify snapshot and fence token
    stream canonical keys in stable order
    read bounded target index for that partition
    compute diff using exact logical key and revision
    persist plan chunk with checksum/sequence
    execute chunk with conditional writes
    persist all repair outcomes and evidence
    checkpoint only after source/target/plan parity
    if mismatch: HOLD partition; do not advance
after all chunks:
    reconcile global exact manifest and quality gates
    perform controlled publish/cutover
~~~

Nếu dùng `OFFSET/LIMIT` trên bảng đang có concurrent writes, bạn có thể bỏ sót hoặc lặp records; ưu tiên snapshot isolation, keyset/partition iterator hoặc CDC checkpoint boundary. Một loại memory budget chỉ giới hạn **chunk size** nhưng không giới hạn unique group state hay backlog; kiểm cả hash tables và queue inflight.

### 13.3. Canary không được thành kiểu “giữ phần lỗi ở production”

Canary `W1/A` trong fixture có ba actions (E02 missing, E03 stale, E04 retry). Sau canary, expected scope A phải có **4 accepted IDs/1.000.000 VND**, 0 stale/dup; nhưng W2/A vẫn thiếu E12 và stale E10 cho tới khi rollout. Hãy đánh dấu canary `scope_approved=W1/A` riêng, **không** đổi global dataset `RECONCILED` trước khi các scope còn lại hoàn tất.

Khi rollout các tenant/windows khác, kiểm:

- Mỗi chunk/partition không vượt plan action set.
- Đủ source ID coverage đúng snapshot; không “nâng count” bằng E99.
- Không lẫn records của hai rule versions hoặc source snapshot revisions.
- Output idempotent khi retry và có recovery sau partial failure.
- Backpressure/lock budget không gây sự cố cho pipeline đang chạy.
- Consumer nhận đúng revision đã duyệt, không nhìn thấy nửa bảng cũ/nửa bảng mới.

---

## 14. Bảo toàn bằng chứng và trách nhiệm vận hành

### 14.1. Hồ sơ incident phải trả lời “ai, khi nào, nguồn nào”

Một hồ sơ backfill tối thiểu:

| Thành phần | Nội dung |
| --- | --- |
| Incident header | ID, severity, phát hiện lúc nào, on-call, business owner. |
| Scope | Source systems, tenant/windows/partitions, consumers, data sensitivity. |
| Source authority | Snapshot/manifest refs, offsets, checksums, finality, retention. |
| Rule/evidence | DQ policy, rule versions, reference/ledger snapshots, evaluator version. |
| Baseline | Before raw deliveries, duplicates, missing, stale, unexpected, quarantine. |
| Repair plan | Immutable action keys, preconditions, approval, dry-run impact. |
| Execution | Chunk IDs, fencing token, retries, conflict/error log, checkpoints. |
| Validation | Exact ID/content/amount/route conservation, zero drift, rule outcomes. |
| Quality gate | Hard/soft findings, unknown evidence, partial exclusions, owner signoff. |
| Consumer | Published revision, correction/retraction manifest, ACK and residual risks. |
| Follow-up | RCA, root-cause fix, SLO, prevention work, owner and deadlines. |

**Không dùng raw payload hoặc PII trong run metrics mặc định.** Lưu opaque source refs với ACL, encryption, purpose limitation, audit và retention/legal hold. Nếu source payload bị xóa hợp lệ, phải ghi rõ giới hạn replay, không tuyên bố có thể tái tạo vô hạn.

### 14.2. Quản trị quyền ghi và phân tách trách nhiệm

- **Pipeline operator:** thực thi approved plan trong scope; không tự sửa master business truth.
- **Data steward:** thẩm định DQ findings, quarantine reason, affected consumers và exception.
- **Source owner:** xác nhận source manifest/snapshot và correction version.
- **Security/privacy owner:** giới hạn raw evidence access, tenant isolation, deletion/retention.
- **Business/consumer owner:** phê duyệt partial publish và xác nhận downstream corrections.
- **Auditor:** xem lịch sử run/plan/decision read-only.

Một on-call có quyền chạy lại job không nhất thiết có quyền **xóa findings, thay rule threshold hoặc cấp phép publish partial**. Đặt RBAC, change approvals, audit và emergency break-glass có giám sát.

### 14.3. Không xóa findings quá khứ sau khi sửa projection

Có thể lưu:
- `BEFORE_R1`: evaluated source/target findings tại 2026-12-10 10:30+07 trước incident repair, sau khi source W2 finalized và E10 đã nhận.
- `AFTER_R2`: evaluated corrected projection, same source policy, new run revision.
- `SOURCE_QUALITY`: E06/E15 hard invalid và E10 late vẫn tồn tại.
- `CONSUMER_RESTATEMENT`: version nào đã thay, ai ACK, khi nào.

Một finding `E03_REVISION_STALE` có thể được đánh dấu **RESOLVED_IN_R2** ở incident tracker nhưng không bị UPDATE thành PASS trong ledger R1. Nếu cần xóa raw payload vì retention, bảo toàn metadata có thẩm quyền theo policy mà không giữ dữ liệu nhạy cảm trái phép.

---

## 15. Runbook khi nạp bù không diễn ra như kế hoạch

### 15.1. Tình huống A — Count đã đúng nhưng vẫn mất bản ghi

**Triệu chứng:** Target báo 14 accepted rows, đúng với expected 14, nhưng người dùng không tìm thấy E12.

1. Ghim source snapshot/manifest ID và target projection revision, không query target “hiện hành” mơ hồ.
2. So **exact composite IDs** của accepted với expected accepted set.
3. Kiểm duplicate physical deliveries: hai rows E04 có thể làm count tăng bù cho E12 thiếu.
4. Kiểm E99 unexpected có thể làm count tăng bù cho một key thiếu.
5. Kiểm row-numbering/dedup precedence và source_revision.
6. Đối chiếu per-scope expected counts/sums và exact keys, không chỉ grand total.
7. Nếu thiếu source authority, HOLD, không tự tạo fake record.
8. Sửa plan và re-run canary trên approved source snapshot.
9. Ghi diff gốc và corrected diff, operator approval.
10. Sau cutover, kiểm consumer readback của E12.

**Điểm học:** `COUNT(*)=expected` là điều kiện cần ở một số báo cáo, **không** thay phép so tập khóa và content parity.

### 15.2. Tình huống B — Retry sau crash nhân đôi E04/E13

**Triệu chứng:** Backfill job chạy lại sau timeout, accepted physical rows tăng nhưng source manifest không đổi.

1. Kiểm `run_id`, source/target snapshot, action_id và fencing token của attempt trước.
2. Kiểm rows nào đã commit và checkpoint/outbox có tiến cùng transaction không.
3. So `target_delivery_id` và logical key; đừng chọn latest arbitrary.
4. Nếu cùng action + payload + precondition, phép retry phải no-op hoặc trả committed result.
5. Nếu cùng action ID nhưng values khác, báo **CONFLICT**, không dùng `ON CONFLICT DO NOTHING` làm bằng chứng thành công.
6. Nếu retry bị viết như event business mới, loại khỏi current projection nhưng **giữ raw delivery evidence**.
7. Rebuild/reconcile per-scope counters từ source IDs, không chỉ trừ “2 rows” theo cảm tính.
8. Kiểm downstream đã thấy duplicate chưa; có thể cần retraction.
9. Kiểm full finding ledger để không bỏ lỗi uniqueness trên physical delivery.
10. Chốt incident chỉ sau source/target/consumer parity.

### 15.3. Tình huống C — Source quality không đạt nhưng operator muốn ép PASS_FULL

**Triệu chứng:** Nạp đủ 16 IDs qua accepted+quarantine, source invalid E06/E15 vẫn còn; dashboard được yêu cầu hiển thị 100% quality.

1. Tách **transport completeness=16/16** khỏi **source full quality**.
2. Giữ E06/E15 trong quarantine với exact source refs/reason codes; không tự sửa customer/currency.
3. Giữ 112 rule verdicts, 3 FAIL, 1 N/A, hard findings2 và SLA breach1.
4. Kiểm consumer contract có hỗ trợ publish 14 accepted và excluded-key manifest 2 IDs không.
5. Nếu không có approval partial, state phải là HOLD/BLOCK, không PASS_FULL.
6. Bảo đảm alerts về source-quality issue không bị tắt sau pipeline-repair incident.
7. Giao source owner xử lý E06/E15 qua business correction riêng.
8. Nếu source correction phát hành v3, tạo run mới, không UPDATE verdict của source v2.
9. Consumer từng nhận E15 accepted nhầm phải nhận retraction/ACK.
10. Đóng pipeline incident và source-quality incident **theo tiêu chí riêng**.

### 15.4. Tình huống D — Có nguồn revision mới trong khi đang backfill

**Triệu chứng:** E03 source revision3 xuất hiện sau khi duyệt plan trên revision2.

1. Xác nhận intended target là historical S2 hay current latest.
2. Đánh dấu plan precondition không còn đúng cho current projection.
3. Dừng chunk chứa E03; không để revision2 ghi đè revision3.
4. Ghim CDC offsets/changelog source, confirm revision monotonicity per key namespace.
5. Với historical S2, ghi vào partition/revision riêng; current pointer giữ v3.
6. Với current repair, tạo plan revision mới, đối chiếu E03 và affected dependencies.
7. Re-evaluate amount/ledger and quality rules dưới cùng reference as-of.
8. Kiểm ảnh hưởng sang aggregate sums và consumer correction history.
9. Cập nhật rollback manifest và approval.
10. Đối soát full exact IDs sau khi catch up các commits mới.

### 15.5. Tình huống E — E10 vẫn bị báo late sau khi dữ liệu đã được khôi phục

Đây **không nhất thiết là lỗi**. E10 có event time 09:00, nhận 09:22, nên SLA 10 phút đã vi phạm; backfill lúc 11:00 không thể làm sự kiện “đến đúng hạn” trong quá khứ. Hãy phân biệt:

- **Processing/replay lag:** thời gian từ khi quyết định backfill đến khi target được sửa.
- **Original ingestion timeliness:** event time đến received_at gốc.
- **Data availability SLA:** khi nào consumer có snapshot đúng và đủ.
- **Correction latency:** từ finding/incident đến repaired revision/ACK.

Một báo cáo có thể đạt **source completeness=100% sau nạp bù** nhưng vẫn **SLA violation=1**. Xóa vi phạm lịch sử sẽ làm dữ liệu giám sát sai và che nguyên nhân.

### 15.6. Tình huống F — Quarantine E15 được thêm nhưng consumer vẫn thiếu “một order”

Đây là câu hỏi về **contract**, không chỉ SQL:

1. Xác nhận source manifest E15 có mặt và quality reason `BAD_CURRENCY`.
2. Kiểm quarantine projection đã chứa E15 theo đúng source revision.
3. Kiểm accepted view có cố ý loại E15 theo approved rule không.
4. Nếu consumer cần account for **all 16 IDs**, cung cấp **route-status manifest** thay vì chỉ accepted14.
5. Nếu consumer cần 16 values để settle tiền, yêu cầu owner **sửa currency truth**, không tự lấy E15 làm VND hợp lệ.
6. Báo rõ partial release exclusions và thời gian hẹn correction/ACK theo policy.
7. Kiểm retention của source raw evidence tránh mất khả năng audit.

---

## 16. Giám sát phục hồi và cải tiến sau sự cố

### 16.1. Dashboard phải hiển thị đồng thời source, pipeline và quality

| Nhóm | Chỉ số | Kỳ vọng fixture sau sửa |
| --- | --- | --- |
| **Coverage** | Expected logical IDs | **16** |
| **Route coverage** | Accepted + quarantine IDs | **14 + 2 = 16** |
| **Missing IDs** | Expected \ minus routed | **0** |
| **Unexpected IDs** | Routed \ minus expected | **0** |
| **Multiplicity** | Duplicate logical IDs across current routes | **0** |
| **Revision/content** | Stale/mismatched rows | **0** |
| **Value conservation** | Source normalized VND = accepted + quarantine VND | **13,6m = 11,5m + 2,1m** |
| **Source-quality** | Required invalid source IDs | **2 (E06, E15)** |
| **Timeliness** | Original late events | **1 (E10)** |
| **Rule execution** | Expected source event×rule verdicts | **112** |
| **Source DQ** | PASS / FAIL / UNKNOWN / N/A | **108 / 3 / 0 / 1** |
| **Plan execution** | Controlled repair actions | **8** |
| **Publication** | State | **PARTIAL_PENDING_APPROVAL** |
| **Consumer ACK** | Corrected revision acknowledgements | **Theo từng consumer, chưa giả định đã nhận** |

Không để số `post_repair_missing=0` thay thế số `quality_invalid=2` hoặc `late=1`. Một dashboard ghi “0 DQ errors” khi đã route invalid vào quarantine là không đúng; phải phân biệt **active accepted errors**, **source violations** và **quarantine backlog**.

### 16.2. Hậu kiểm theo nhiều mốc, tránh incident tái phát

Sau khi cutover có thể theo dõi:

- **Ngay sau cutover:** exact ID/revision parity, source manifest, quality gate và consumer readback.
- **Sau source CDC catch-up:** chứng minh không có events mới bị mất/nhân do replay/lag.
- **Qua reporting cutoff:** không có dashboard/billing group bị tạo sai bởi late events.
- **Qua chu kỳ consumer processing:** xác nhận corrections/retractions được consume idempotently.
- **Qua một chu kỳ business SLA:** kiểm alerts về source completeness, drift, quarantine và reference freshness không tái phát.

Không ấn định mốc cố định cho mọi hệ thống; cadence phụ thuộc RPO/RTO, consumer batch schedules và data contract.

### 16.3. SLO và alert phục vụ phòng ngừa

| SLO / metric | Tín hiệu và hành động |
| --- | --- |
| `source_to_target_coverage` | Thấp hơn ngưỡng/hard mismatch ⇒ HOLD và điều tra missing manifest/offset. |
| `duplicate_delivery_rate` | Tăng sau retry storm ⇒ kiểm idempotency/dedup. |
| `stale_revision_count` | Có current state thấp hơn canonical ⇒ chặn version downgrade. |
| `unexpected_key_count` | >0 ở critical scope ⇒ quarantine contamination/RCA. |
| `quarantine_reconciliation_rate` | Missing invalid source IDs ⇒ chặn publish dù accepted count khớp. |
| `event_time_to_available_latency` | Vượt deadline ⇒ giữ breach và consumer impact. |
| `repair_plan_conflict_rate` | Tăng ⇒ kế hoạch stale hoặc concurrent writers. |
| `backfill_chunk_lag` | Tăng ⇒ giới hạn tải, backpressure, kiểm checkpoint. |
| `rule_execution_coverage` | Rule missing ⇒ HOLD, không kết luận quality PASS. |
| `consumer_correction_ack_lag` | Chưa ACK ⇒ không đóng incident downstream. |

Hệ thống nên cảnh báo dựa trên **số nguyên/counters và source evidence** trước khi đánh giá ngưỡng phần trăm đã làm tròn. Không biến metric `quarantine_count` thành nhãn high-cardinality chứa source ID/PII.

### 16.4. Postmortem phải có nguyên nhân và hành động phòng ngừa

Một RCA cho fixture có thể tách:

- **Gốc ingestion:** vì sao E02/E12 không được vận chuyển; offset/cursor/checkpoint nào sai?
- **Gốc transform/versioning:** vì sao E03/E10 vẫn revision1 dù source v2 final?
- **Gốc dedup:** vì sao retry E04/E13 được ghi thành current rows?
- **Gốc data routing:** vì sao E15 không được ghi quarantine?
- **Gốc contamination:** E99 đến từ source nào và tại sao bypass manifest gate?
- **Gốc observability:** vì sao hệ thống chỉ giám sát count/tổng tiền, không có exact-set assertions?
- **Gốc consumer contract:** ai đã nhận version lỗi, và correction notifications đi đến đâu?

Prevention actions có thể là source manifest gate trước publish, idempotent sink keys, exact revision compare, rule coverage, quarantine parity, chaos tests cho retry và canary/rollback drill. **Đừng đóng postmortem bằng “đã backfill xong” nếu chưa sửa nguyên nhân tái phát.**

---

## 17. Golden tests và mutation tests trước khi tự động hóa

### 17.1. Golden cases cho fixture

| Test | Dữ liệu/điều kiện | Expected |
| --- | --- | --- |
| G01 | Source snapshot E01–E16. | **16 unique source IDs**. |
| G02 | 4 tenant/window scopes. | 4 IDs mỗi scope. |
| G03 | Manifest amounts. | 1,0m; 2,6m; 4,2m; 5,8m VND. |
| G04 | Total source normalized amount. | **13,6m VND**. |
| G05 | E03/E10 source revision2. | Hai source records revision2. |
| G06 | E06 thiếu customer. | Required FAIL, FK N/A, quarantine. |
| G07 | E15 currency XXX. | Currency FAIL, quarantine. |
| G08 | E10 nhận lúc 09:22, event09:00. | 22 phút, late 12 phút vượt SLA. |
| G09 | Source routing. | 14 accepted / 2 quarantine. |
| G10 | Expected accepted amount. | **11,5m VND**. |
| G11 | Expected quarantine amount. | **2,1m VND**. |
| G12 | Before accepted unique expected. | **12 expected valid IDs**. |
| G13 | Before physical accepted. | **15 deliveries**. |
| G14 | Before distinct accepted IDs. | **13**, gồm E99. |
| G15 | Before accepted raw amount. | **12,649m VND**. |
| G16 | Before quarantine. | 1 row E06, 600k VND. |
| G17 | Missing accepted. | E02, E12. |
| G18 | Stale amount/revision. | E03, E10. |
| G19 | Duplicate physical. | E04, E13 each twice. |
| G20 | Unexpected accepted. | E99, 999k VND. |
| G21 | Missing quarantine. | E15. |
| G22 | Plan action count. | **8**. |
| G23 | Plan action distribution. | Insert2, Replace2, Retry2, Extra1, Quarantine1. |
| G24 | Plan actions per scope. | W1/A3, W1/B0, W2/A2, W2/B3. |
| G25 | After accepted rows. | **14**, no duplicate business keys. |
| G26 | After accepted amount. | **11,5m VND**. |
| G27 | After quarantine. | 2 rows, **2,1m VND**. |
| G28 | After exact source ID-set diff. | 0 missing/0 unexpected. |
| G29 | After revision/content mismatch. | 0 rows. |
| G30 | After cross-route duplicate. | 0 IDs in two routes. |
| G31 | Source full rule observations. | **112**. |
| G32 | Source PASS/FAIL/UNKNOWN/N/A. | **108/3/0/1**. |
| G33 | Hard source quality findings. | **2** E06/E15. |
| G34 | Soft SLA finding. | **1** E10. |
| G35 | Source all-rule clean events. | **13**. |
| G36 | Pipeline reconciled. | Yes, but **PARTIAL_PENDING_APPROVAL**. |
| G37 | Source manifest missing partition. | HOLD; counts from target do not certify. |
| G38 | One missing expected rule verdict. | HOLD_RULE_EXECUTION. |
| G39 | Non-final ledger reference. | UNKNOWN, not PASS. |
| G40 | Same action retry, identical payload. | Idempotent no-op after comparison. |
| G41 | Same action key, different payload. | CONFLICT/HOLD. |
| G42 | Source updated revision3 mid-plan. | Revision fence prevents downgrade. |
| G43 | Crash after partial writes. | No premature checkpoint/RECONCILED. |
| G44 | Consumer already received E99. | Correction/retraction and ACK required. |
| G45 | E10 backfilled after SLA. | Original timeliness FAIL retained. |
| G46 | Source E15 currency unknown. | No unauthorized FX conversion. |
| G47 | Unexpected ID+missing ID offset counts. | Exact set diff still detects. |
| G48 | Wrong tenant ID with same event ID. | Composite key/tenant scope check fails. |
| G49 | Quarantine reason stale. | Exact reason/version parity fails. |
| G50 | Raw replay duplicates after cutover. | Current projection stays unique. |

**G01–G36** có oracle định lượng từ fixture, SQL và Java. **G37–G50** mô tả fault-injection/integration scenarios cần triển khai trong môi trường test của tổ chức; không tuyên bố đã thực sự chạy chúng hoặc có quyền trên production.

### 17.2. Mutation tests phải làm kiểm tra FAIL

1. Bỏ E02 và thêm E99 để giữ count vật lý gần bằng expected.
2. Chỉ so `SUM(amount)`, bỏ source ID/revision parity.
3. Dùng `COUNT(DISTINCT)` để “che” duplicate physical mà không RCA.
4. Đưa E15 vào accepted để đủ source count thay vì quarantine.
5. Thay source E06 customer_id thành A01 không có phê duyệt business owner.
6. Đổi E03 revision1→2 nhưng giữ amount250k.
7. Đổi E10 amount900k→1000k nhưng tự ghi nhận on-time.
8. Chạy update v2 lên source current v3, bỏ fencing.
9. Replay cùng action INSERT_MISSING hai lần mà không unique key.
10. `ON CONFLICT DO NOTHING` dù same key content khác.
11. Bỏ unexpected E99 khỏi *snapshot audit* thay vì chỉ loại current projection.
12. Manifest source lấy từ chính target cần kiểm.
13. Dùng `LEFT JOIN` rồi `COUNT(*)` placeholder thành source count.
14. Cộng tiền khác currency/unit sau khi source currency invalid.
15. Quên source lookup effective-time/tenant khi kiểm FK.
16. Coi missing ledger truth là source accuracy PASS.
17. Bỏ E10 soft FAIL khỏi quality report vì accepted14 đã đúng.
18. Tính clean record rate từ `PASS observations/112`.
19. Coi `RECONCILED` tương đương `PASS_FULL`.
20. Đổi rule whitelist currency nhưng không đổi policy version.
21. Tính expected action count từ target sau cutover rồi bỏ original plan.
22. Bỏ consumer correction ACK vì DB readback đã đúng.
23. Dùng rollback DB để giả downstream Kafka/API đã rollback.
24. Bỏ transaction/plan preconditions khi một worker khác đang ghi đích.

---

## 18. Bài tập thực hành

Làm bài trên fixture PostgreSQL trong một session (`dq_source_orders`, `dq_source_manifest`, `dq_source_classified`, `dq_delivery_before`, `dq_quarantine_before`, `dq_repair_plan`, `dq_delivery_after`, `dq_quarantine_after`, `dq_full_source_verdicts`) và Java `BackfillIncidentReconciliation`. Các bài mô phỏng lỗi nên dùng **CTE shadow hoặc snapshot thử nghiệm mới**, không thay đổi baseline gốc rồi so với expected values ban đầu.

1. **Khái niệm:** phân biệt backfill lỗi pipeline và correction lỗi source truth.
2. **Blast radius:** liệt kê ít nhất sáu yếu tố cần khoanh vùng khi xác nhận incident DQ.
3. **Grain:** khác nhau giữa physical delivery, logical event, source revision và event–rule verdict là gì?
4. **Manifest:** tại sao `expected_count` phải độc lập với target current count?
5. **Set parity:** tại sao tổng số IDs bằng nhau chưa chứng minh không thiếu hoặc có ID lạ?
6. **Snapshot:** source có revision mới trong lúc backfill thì phải xử lý thế nào?
7. **Temporal:** phân biệt event time, received time, assessment time và publish time.
8. **SLA:** E10 có event lúc 09:00 và nhận lúc 09:22; trễ bao nhiêu phút so với deadline?
9. **Source population:** đếm expected IDs theo window/tenant.
10. **Source value:** tính tổng normalized VND của 16 source events.
11. **Currency:** vì sao phép cộng VND source chỉ hợp lệ nếu normalized amount có authority?
12. **Quality:** E06 bị đánh giá sai ở chiều nào, vì sao phải quarantine?
13. **Quality:** E15 bị đánh giá sai ở chiều nào, vì sao không tự chọn VND?
14. **Completeness:** 14 accepted + 2 quarantine sau sửa có nghĩa tất cả 16 source records đều chất lượng tốt không?
15. **Identity:** vì sao E03/E10 source revision2 không làm tăng logical source count?
16. **Before missing:** xác định hai expected accepted IDs bị mất.
17. **Before stale:** xác định hai values/revisions còn cũ và chênh lệch.
18. **Before retry:** hai physical duplicate groups là gì?
19. **Before unexpected:** E99 có trong source manifest không? Cần làm gì với evidence?
20. **Before quarantine:** expected invalid event nào chưa có quarantine?
21. **Before raw count:** accepted có bao nhiêu physical rows?
22. **Before distinct count:** có bao nhiêu distinct event IDs trong accepted, bao nhiêu ID là source-valid?
23. **Before raw amount:** tính accepted physical sum trước sửa.
24. **Before quarantine:** có bao nhiêu rows và amount?
25. **Repair plan:** liệt kê năm action types.
26. **Repair plan:** tổng số actions của fixture bằng bao nhiêu?
27. **Plan by scope:** W1/A, W1/B, W2/A, W2/B có bao nhiêu thao tác?
28. **Plan precondition:** tại sao không được dùng cùng plan sau khi target đã thay source revision?
29. **Idempotency:** khi retry cùng action với cùng payload, nên trả kết quả gì?
30. **Conflicting retry:** cùng action key nhưng payload khác thì sao?
31. **Dry run:** một approved plan artifact cần những trường metadata nào?
32. **Canary:** chọn W1/A, expected accepted IDs/sum sau canary là bao nhiêu?
33. **Staging:** vì sao không sửa trực tiếp `dq_delivery_before` trong ví dụ?
34. **Duplicate cleanup:** tại sao phải giữ `raw retry` evidence dù current projection loại bớt?
35. **Unexpected ID:** E99 có nên bị xóa khỏi toàn bộ audit không?
36. **After accepted:** có bao nhiêu rows/distinct IDs và total VND?
37. **After quarantine:** có bao nhiêu rows/distinct IDs và total VND?
38. **Count conservation:** chứng minh 16=14+2 theo exact ID set.
39. **Value conservation:** chứng minh 13,6m=11,5m+2,1m VND theo normalized authoritative amount.
40. **Cross-route uniqueness:** query nào phát hiện một ID vừa accepted vừa quarantine?
41. **Revision check:** làm sao phát hiện amount khớp nhưng source revision stale?
42. **Quarantine check:** làm sao phát hiện reason đúng ID nhưng khác `source_quality_reason`?
43. **Rule catalog:** nêu bảy rules thuộc sáu chiều chất lượng.
44. **FK applicability:** E06 có CUSTOMER_FK verdict nào? Vì sao?
45. **Rule observations:** với 16 events×7 rules, có bao nhiêu verdicts?
46. **Rule outcomes:** tính PASS/FAIL/UNKNOWN/N/A và eligible từ nguồn.
47. **Distinct affected:** ba source events có ít nhất một rule FAIL là những IDs nào?
48. **Hard quality:** có bao nhiêu hard source-quality findings, thuộc hai IDs nào?
49. **All-rule clean:** có bao nhiêu source records không FAIL/UNKNOWN?
50. **Rule pass share:** tính 108/111; vì sao nó không phải tỷ lệ accepted source?
51. **Partial publish:** vì sao pipeline RECONCILED không tự đồng nghĩa PASS_FULL?
52. **Excluded manifest:** consumer chấp nhận 14 accepted cần thông tin nào về E06/E15?
53. **Consumer ACK:** nếu E99 đã từng được công bố, backfill DB xong có đủ không?
54. **Rollback:** khi đã gửi correction tới API, SQL rollback có tự thu hồi correction không?
55. **Race:** v3 xuất hiện khi plan v2 đang apply, phải dùng precondition/fencing nào?
56. **Privacy:** tại sao không nhúng customer PII vào source refs hoặc metrics labels?
57. **Java:** chương trình Java đối chiếu những counts, keys, amounts và revision nào?
58. **Fault injection:** thử mất một verdict trong rule ledger, bạn chặn publish thế nào?
59. **Prevention:** đề xuất ba kiểm soát giúp ngăn tái diễn E02/E12 missing, E04/E13 retries và E15 thiếu quarantine.
60. **Đề tổng kết:** thiết kế một quy trình backfill cho 20 triệu events/ngày trên nhiều tenants, có CDC late corrections, hard DQ rules, source manifest độc lập, staged cutover, rollback, bounded resource budgets, idempotent actions, per-rule evidence, consumer retractions và approval gates. Chỉ rõ thao tác nào được tự động hóa và thao tác nào cần business owner xác nhận.

### Đáp án nhanh và bộ số đối chiếu

**Source snapshot:** 16 logical IDs trong bốn scope, mỗi scope **4 IDs**. Manifest amounts: W1/A **1.000.000**, W1/B **2.600.000**, W2/A **4.200.000**, W2/B **5.800.000 VND**. Tổng normalized source **13.600.000 VND**. **E03/E10** source revision2; các record còn lại revision1. `amount_vnd` là giá trị normalized có authority giả định, **không** phải phép cộng tùy tiện tiền khác currency.

**Nguồn chất lượng:** E06 thiếu customer ID ⇒ `MISSING_CUSTOMER` quarantine **600.000 VND**. E15 có currency=XXX ⇒ `BAD_CURRENCY` quarantine **1.500.000 VND**. E10 late: event 09:00, received 09:22, trễ **22 phút**, vượt SLA 10 phút **12 phút**. **14 source-valid/11.500.000 VND**, **2 source-invalid/2.100.000 VND**.

**Trước sửa:**

| Sai lệch | IDs | Số thao tác | Giải thích |
| --- | --- | ---: | --- |
| Missing accepted | E02, E12 | **2** | Source-valid nhưng target thiếu. |
| Stale | E03, E10 | **2** | Amount 250k→300k; 900k→1.000k, revision1→2. |
| Retry duplicates | E04, E13 | **2** | Hai physical deliveries cho mỗi logical key. |
| Unexpected accepted | E99 | **1** | Ngoài source manifest, amount999k. |
| Missing quarantine | E15 | **1** | Source-invalid nhưng không có quarantine record. |
| **Tổng** | | **8** | Không đụng source truth E06/E15. |

Trước sửa accepted **15 physical rows / 13 distinct IDs / 12 distinct expected accepted IDs / 12.649.000 VND**; quarantine **1 ID E06 / 600.000 VND**. W1/A có **3 plan actions**, W1/B **0**, W2/A **2**, W2/B **3**.

**Sau sửa:** accepted **14 logical rows/14 unique IDs/11.500.000 VND**; quarantine **2 rows/2 unique IDs/2.100.000 VND**. Exact source IDs được phân loại đúng **16=14+2**, source normalized sum **13.600.000=11.500.000+2.100.000 VND**. Missing/unexpected/stale/current duplicates và cross-route duplicates đều **0**.

**Theo scope sau sửa:**

| Scope | Accepted | Accepted amount | Quarantine |
| --- | ---: | ---: | --- |
| W1/A | **4** | 1.000.000 VND | 0 |
| W1/B | **3** | 2.000.000 VND | 1 (E06) |
| W2/A | **4** | 4.200.000 VND | 0 |
| W2/B | **3** | 4.300.000 VND | 1 (E15) |

**Source DQ rule ledger:** **16×7=112 verdicts** gồm **108 PASS, 3 FAIL, 0 UNKNOWN, 1 N/A** (FK trên E06); eligible **111**; hard findings **2** (E06/E15), soft timeliness **1** (E10), distinct affected **3**. `108/111≈97,30%` chỉ là rule-observation verified PASS share. **13/16** source events không có FAIL/UNKNOWN trên toàn bảy rules; không nhầm với 14 source-valid theo **routing hard-rule contract**.

**Gate sau backfill:** Pipeline **RECONCILED**, source vẫn có hai quarantine và một breach timeliness. Đối với partial publish, trạng thái là **PARTIAL_PENDING_APPROVAL**, excluded IDs **E06/E15**, late ID **E10**, consumer ACK chưa giả định hoàn tất. Nếu hợp đồng không cho phát hành partial, phải HOLD/BLOCK theo owner decision.

**Bảo toàn và vận hành:** Manifest độc lập + exact key diff; compare source revision/content, accepted+quarantine route conservation, per-rule execution coverage, immutable action plan với preconditions, idempotent sinks, fencing, staged cutover, rollback/retraction, audit và consumer ACK. Không xóa source violations hoặc SLA history sau sửa pipeline.

## Ghi nhớ

**Nạp bù sau sự cố là một quá trình phục hồi có bằng chứng, không phải “chạy lại job cho đủ count”.** Bắt đầu bằng khoanh vùng incident và chốt **source snapshot/manifest độc lập**, phân biệt lỗi pipeline với lỗi nguồn, rồi tạo **dry-run action plan** có scope, preconditions, idempotency và rollback. Thực thi trên staging/chunks có kiểm soát, xác minh **exact ID set + source revision + content + quarantine reason + số lượng/tiền đúng grain** trước cutover; giữ mọi original findings, source timestamps và consumer impacts. Một pipeline có thể **RECONCILED** nhưng vẫn có **source-quality FAIL hoặc SLA breach**, nên không được tự cho `PASS_FULL`. Chất lượng vận hành của **DATA_QUALITY** chỉ đáng tin khi phục hồi đi cùng **approval gate, audit, theo dõi hậu kiểm và sửa nguyên nhân để sự cố không lặp lại**.
