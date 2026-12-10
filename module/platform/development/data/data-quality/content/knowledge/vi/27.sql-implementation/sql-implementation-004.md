# Chọn bản ghi đại diện bằng hàm cửa sổ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **bản ghi đại diện** khác **bản ghi đầu tiên trong kết quả truy vấn** và khác **bản ghi có thẩm quyền nghiệp vụ** như thế nào.
2. Xác định đúng **grain, namespace/tenant, source version, thời điểm chốt (as-of), điều kiện hợp lệ, authoritative source và thứ tự ưu tiên** trước khi dùng hàm cửa sổ.
3. Viết PostgreSQL với `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` để sinh **ứng viên được xếp hạng**, giữ mọi raw emissions và chứng cứ về các dòng không được chọn.
4. Phân biệt `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `FIRST_VALUE`, `LAST_VALUE`, `LAG` và `LEAD`; hiểu khi nào các hàm này **không** thay thế kiểm trùng hay kiểm xung đột.
5. Thiết kế **deterministic tie-breaker** nhưng không nhầm thứ tự kỹ thuật ổn định với bằng chứng nghiệp vụ rằng một phiên bản là đúng.
6. Xử lý **retry, same-version conflict, cross-source precedence, late/future events, CDC DELETE/tombstone và NULL**, không loại nhầm bản ghi lịch sử hợp lệ.
7. Dùng **CTE, bảng audit, manifest hai chiều và release gate** để tách candidate representative, approved current row, withheld conflict và logical deletion.
8. Tối ưu hàm cửa sổ trên tập lớn bằng **composite indexes, lọc trước khi rank, incremental/current-state architecture và EXPLAIN**, không đánh đổi nguồn/chất lượng lấy latency.
9. Dùng Java 17 mô phỏng chính sách thứ tự chọn đại diện và kiểm độc lập kết quả SQL ở phạm vi fixture.
10. Thiết kế **regression tests, bài tập SQL và chỉ số DQ** để phát hiện lỗ hổng do chọn sai group, trật tự không xác định, dữ liệu không đủ hoặc sửa lỗi bằng `DISTINCT`.

**Bối cảnh học tập:** Đây là bài độc lập thuộc chương **Triển khai với SQL**, module **DATA_QUALITY**. Module tập trung đánh giá dữ liệu theo sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, thực hành profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline với **SQL và Java**. Chọn bản ghi đại diện là thao tác phổ biến trước khi lập bảng current-state, báo cáo hoặc join, nhưng nếu chọn tùy tiện thì một truy vấn chạy đúng cú pháp có thể **che mất dữ liệu sai**.

> **Nguyên tắc trung tâm:** `ROW_NUMBER()=1` chỉ trả một dòng mỗi phân vùng **theo thứ tự mà bạn định nghĩa**. Nó không khẳng định dòng ấy đã đúng source truth, không chứng minh tập đầu vào đầy đủ và không chữa xung đột nếu nhiều dòng cùng vị trí nghiệp vụ. Hãy **định nghĩa chính sách chọn – kiểm lỗi trong nhóm – ghi chứng cứ – mới xét công bố**.

**Phạm vi:** Mã SQL sử dụng **PostgreSQL**; mã Java sử dụng **JDK 17**. Dữ liệu, tên nguồn, thời điểm, mức ưu tiên và ngưỡng trong bài là **fixture tổng hợp**, không phải một quy tắc được phép áp trực tiếp cho hợp đồng nguồn hoặc chính sách công ty. Các câu lệnh phân loại và phê duyệt chỉ **mô phỏng quyết định**, không cập nhật hệ thống production.

## 1. “Đại diện” thực chất đại diện cho tập nào?

Hãy xem một staging table có nhiều emissions cho cùng đơn hàng:

```text
TENANT-A / O-101 / ERP / V1 / amount 12,000 cents
TENANT-A / O-101 / ERP / V2 / amount 12,500 cents
```

Nếu sản phẩm **lưu lịch sử phiên bản**, cả hai là hai bản hợp lệ. Nếu sản phẩm là **trạng thái hiện hành** (*current-state*), có thể cần một bản V2 khi nguồn cho phép V2 thay V1. Nếu báo cáo chốt ngày 08/12 được xây **as-of trước khi V2 có hiệu lực**, bản V1 vẫn là đại diện đúng cho báo cáo thời điểm đó.

Không thể trả lời “chọn dòng mới nhất” trước khi biết:

- **Khóa nhóm** là `(tenant,order_id)` hay `(tenant,order_id,source_version)`?
- Đầu vào là **source events**, delivery retries hay các lần tính lại của pipeline?
- Nguồn nào có **thẩm quyền** trong trường hợp ERP/đối tác cùng gửi dữ liệu?
- Thứ tự “mới nhất” dựa vào **source revision, event time, effective time, ingestion time** hay **ingestion ID**?
- Có **DELETE/tombstone** và records đến sau cutoff không?
- Mọi dòng trong nhóm có cùng business values không, hay có conflict?
- Một đại diện được dùng để **xem xét**, hay đã đủ điều kiện đưa vào dữ liệu cuối?

### 1.1. Bốn loại “bản đại diện”

| Loại | Ví dụ | Có được tự công bố? |
| --- | --- | --- |
| **Diagnostic exemplar** | Một dòng bất kỳ giúp hiển thị nhóm trùng | Không; dùng điều tra |
| **Technical deterministic representative** | Dòng đầu theo total `ORDER BY` | Chưa; ổn định không chứng minh đúng |
| **Business-selected candidate** | Bản từ nguồn có authority, phiên hợp lệ mới nhất | Cần rule/coverage/conflict gates |
| **Approved published representative** | Candidate đã qua DQ và approval, ghi lineage | Có thể theo policy, nếu toàn bộ gate đạt |

Hệ thống cần ghi rõ trạng thái của từng loại. Một query SQL trả một dòng **không tự biến nó thành bản đã được phê duyệt**.

### 1.2. Đừng xóa raw evidence khi cần một current view

```mermaid
flowchart LR
    A["Immutable raw emissions + expected manifest"] --> B["Key / schema / time validation"]
    B --> C["Source precedence + ranking policy"]
    C --> D["ROW_NUMBER candidates"]
    C --> E["Top-tier conflict & retry audit"]
    D --> F{"Completeness / conflict / delete gates"}
    E --> F
    F -->|"Approved current UPSERT"| G["Versioned current-state publish"]
    F -->|"Latest approved DELETE"| H["Tombstone, no active row"]
    F -->|"Conflict / incomplete"| I["Withhold + restricted evidence"]
    G --> J["DQ metrics, lineage & monitoring"]
    H --> J
    I --> J
```

Không dùng `DELETE FROM raw WHERE row_number>1` như một cách “làm sạch”, vì có thể xóa **retry trace, source corrections và chứng cứ mâu thuẫn**. Một current table được derive là **một projection có phiên bản** của raw ledger.

## 2. Hàm cửa sổ làm gì trong PostgreSQL?

Hàm cửa sổ tính kết quả trên các dòng liên quan **mà không co chúng thành một dòng như `GROUP BY`**:

```sql
SELECT
    tenant_id,
    raw_order_id,
    source_revision,
    source_event_at,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,raw_order_id
        ORDER BY source_revision DESC,source_event_at DESC
    ) AS rn
FROM example_events;
```

Đoạn này là **mẫu cú pháp** trên bảng giả định `example_events`; fixture thực được tạo ở các mục sau. Phép `PARTITION BY` xác định nhóm, `ORDER BY` xác định thứ tự **bên trong nhóm**.

### 2.1. So sánh các hàm xếp hạng

Giả sử một nhóm có ba rows với priority scores `(90,90,80)`:

| Score | `ROW_NUMBER()` | `RANK()` | `DENSE_RANK()` |
| ---: | ---: | ---: | ---: |
| 90 | 1 | 1 | 1 |
| 90 | 2 | 1 | 1 |
| 80 | 3 | 3 | 2 |

- `ROW_NUMBER` luôn gán **một số khác nhau** cho từng dòng, nhưng nếu `ORDER BY` chưa phân định được hai dòng score 90, **dòng nào nhận 1 không được bảo đảm ổn định**.
- `RANK` giữ hạng bằng nhau cho ties, sau tie nhảy bậc (`1,1,3`).
- `DENSE_RANK` giữ ties và không nhảy bậc (`1,1,2`).

**Đừng dùng `RANK=1` nếu cần đúng một dòng**, vì khi có tie nó có thể trả nhiều dòng. **Đừng dùng `ROW_NUMBER=1` để che tie** khi nội dung của hai dòng mâu thuẫn.

### 2.2. Thứ tự trong `OVER` không phải thứ tự xuất kết quả

```sql
SELECT
    tenant_id,raw_order_id,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id
        ORDER BY raw_order_id
    ) AS rn
FROM example_events
ORDER BY tenant_id DESC,rn ASC;
```

`ORDER BY` bên trong `OVER` phục vụ phép tính; `ORDER BY` ngoài cùng quyết định **thứ tự hiển thị** của kết quả. Không suy từ vị trí vật lý của rows, thứ tự `INSERT` hay index scan rằng các dòng sẽ ổn định khi không có `ORDER BY` bên ngoài.

### 2.3. Không đặt window function trực tiếp trong `WHERE` cùng tầng

Sai trong PostgreSQL:

```sql
-- Sai: window functions không dùng trực tiếp tại WHERE.
SELECT *
FROM example_events
WHERE ROW_NUMBER() OVER (
    PARTITION BY tenant_id,raw_order_id
    ORDER BY source_revision DESC
)=1;
```

Đúng bằng CTE:

```sql
WITH ranked AS (
    SELECT e.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id,raw_order_id
            ORDER BY source_revision DESC,source_event_at DESC
        ) AS rn
    FROM example_events AS e
)
SELECT *
FROM ranked
WHERE rn=1;
```

PostgreSQL không dùng cú pháp `QUALIFY` như một số hệ quản trị khác; nếu đọc tài liệu từ hệ khác, dùng **CTE/subquery** hoặc dialect được xác nhận.

## 3. Khóa phân vùng (PARTITION BY) là một hợp đồng dữ liệu

Ví dụ cùng mã `O-100` có ở TENANT-A và TENANT-B. Nếu partition chỉ bằng `raw_order_id`:

```sql
ROW_NUMBER() OVER (
    PARTITION BY raw_order_id
    ORDER BY source_revision DESC
)
```

ta có thể chọn **một tenant và bỏ tenant còn lại**. Đây là lỗi độ đầy đủ và ranh giới dữ liệu nghiêm trọng, không chỉ là lỗi performance.

### 3.1. Ba grain dễ nhầm

| Sản phẩm | Khóa nhóm | Mục đích |
| --- | --- | --- |
| Event delivery dedup | `tenant,source_system,source_event_id` | Chỉ gộp cùng sự kiện phát lại |
| Immutable version ledger | `tenant,canonical_order_id,source_system,source_revision` | Một phiên nguồn, phát hiện same-version conflict |
| Current-state logical order | `tenant,canonical_order_id` | Chọn bản hiện hành/tombstone theo policy |

**Không thể chọn một `PARTITION BY` chung cho cả ba.** Nếu chọn current grain rồi xóa mọi `rn>1` ở raw, có thể xóa các phiên bản cần audit và tạo nghĩa vụ retention/sự cố.

### 3.2. Khi không đủ khóa, không đoán đại diện

`NULL`, chuỗi trắng, placeholder `N/A` hoặc khóa chưa được xác minh:

```text
raw_order_id = NULL
canonical_order_id = NULL
evaluation_state = INVALID_KEY / UNKNOWN
```

Không gom tất cả `NULL` vào một nhóm và gọi dòng đầu là “đơn hàng đại diện”. Nên **kiểm key validity trước khi chạy ranking**, ghi nhóm chưa thể chọn riêng và theo dõi coverage.

### 3.3. Chuẩn hóa có phiên bản

Trong fixture, chuẩn hóa đơn giản `NULLIF(BTRIM(raw_order_id),'')` với rule `trim-v1`, được giả định business owner đã phê duyệt. **Không tự áp bỏ dấu Unicode, xóa leading zeros, chuyển lowercase hoặc sửa dấu gạch** nếu chưa kiểm tác động. Phép chuẩn hóa có thể làm hai raw keys khác nhau thành một canonical key; cần lưu **raw values + rule version + collision evidence**.

## 4. Chính sách xếp hạng: ưu tiên nguồn, phiên và thời gian nào?

### 4.1. Không dùng “mới tới trước/thứ tự id” thay business authority

Một ví dụ minh họa:

```text
TENANT-A / O-103
PARTNER revision 5, amount 30,000 cents
ERP     revision 4, amount 31,000 cents
```

Nếu hợp đồng quy định **ERP authoritative** cho amount, so `revision` giữa hai nguồn **không cùng sequence namespace** rồi chọn PARTNER V5 là sai. Policy mẫu chọn:

1. Chỉ records **có khóa, source event time và validity hợp lệ**, effective đúng cutoff.
2. **Nguồn có thẩm quyền** hơn trước (`ERP` rank 1, `PARTNER` rank 2) theo policy version.
3. Trong **cùng nguồn**, chọn `source_revision` cao hơn.
4. Nếu vẫn cùng tier, cân nhắc `effective_at` và `source_event_at` theo semantics đã chốt.
5. Chỉ sau khi **top-tier content không mâu thuẫn**, dùng `ingested_at` và `row_id` để chọn deterministic exemplar.

Thứ tự cụ thể là **hợp đồng giả lập**, không phải lựa chọn luôn đúng cho mọi pipeline. Một source authority rank có thể khác cho fields, datasets và thời kỳ hiệu lực; cần metadata có thẩm quyền.

### 4.2. Vì sao `ORDER BY ingested_at DESC` dễ sai?

`ingested_at` là lúc pipeline **nhận** record, không phải lúc source chỉnh sửa. Một retry của sự kiện cũ tới ngày 10 có thể muộn hơn correction mới nhưng **không phải source mới hơn**. Tương tự, `MAX(source_revision)` xuyên ERP/PARTNER có thể vô nghĩa. Dùng **source authority + version within source + effective/as-of policy**, còn ingest time thường chỉ là tie-break kỹ thuật hoặc freshness signal.

### 4.3. Cần một total order để tái lập, nhưng không phải để chấp nhận conflict

Ví dụ:

```sql
ORDER BY
    source_priority ASC,
    source_revision DESC,
    effective_at DESC,
    source_event_at DESC NULLS LAST,
    ingested_at ASC,
    row_id ASC
```

Khi `row_id` duy nhất trong evaluation snapshot, đây là **total technical order**. Nếu hai top-tier rows có amounts khác nhau, kết quả `rn=1` vẫn chỉ là **một dòng chọn tùy ý ở điểm business chưa giải quyết**, cho dù lựa chọn ổn định qua hai lần chạy. Phải **withhold** hoặc dùng correction/authority policy có bằng chứng.

### 4.4. Trạng thái DELETE không được hạ ưu tiên chỉ vì thiếu amount

Một tombstone CDC V2 có `operation='DELETE'` và `amount_cents=NULL`. Nếu query ưu tiên `amount IS NOT NULL` hoặc `operation='UPSERT'` trước source revision, có thể chọn sai V1 và **hồi sinh một đơn hàng đã xóa**. Tombstone hợp lệ phải tham gia ranking theo version/effective policy như mọi event, rồi áp phép chiếu “không có active row” nếu nó thắng.

## 5. Fixture xuyên suốt: 19 emissions, 10 logical orders

Giả định data product lưu **current order state** của hai tenants. Mốc đánh giá cố định:

```text
evaluation_as_of = 2026-12-10T12:00:00Z
canonicalization_policy = trim-v1
source_priority_policy = source-authority-demo-v1
ERP priority = 1 (authoritative)
PARTNER priority = 2 (secondary)
source_revision = positive integer within each source system
business current key = (tenant_id, canonical_order_id)
```

### 5.1. Toàn bộ 19 dòng tổng hợp

| Row | Tenant / raw order | Source | Rev | Operation | Amount cents | Ghi chú |
| --- | --- | --- | ---: | --- | ---: | --- |
| 1 | A / O-100 | ERP | 1 | UPSERT | 10.000 | Sự kiện gốc |
| 2 | A / O-100 | ERP | 1 | UPSERT | 10.000 | Retry **cùng source event** và nội dung |
| 3 | A / O-101 | ERP | 1 | UPSERT | 12.000 | Lịch sử |
| 4 | A / O-101 | ERP | 2 | UPSERT | 12.500 | Correction có revision cao hơn |
| 5 | A / O-102 | ERP | 1 | UPSERT | 20.000 | Same-revision content A |
| 6 | A / O-102 | ERP | 1 | UPSERT | **22.000** | Same-revision content B, **conflict** |
| 7 | A / O-103 | PARTNER | **5** | UPSERT | 30.000 | Source priority 2 |
| 8 | A / O-103 | **ERP** | 4 | UPSERT | **31.000** | Source priority 1, được ưu tiên |
| 9 | A / O-104 | ERP | 1 | UPSERT | 40.000 | Trước khi xóa |
| 10 | A / O-104 | ERP | 2 | **DELETE** | NULL | Tombstone hợp lệ |
| 11 | A / O-105 | ERP | 3 | UPSERT | 50.000 | Same-tier version |
| 12 | A / O-105 | ERP | 3 | UPSERT | **55.000** | Same-tier conflict; technical tie |
| 13 | A / O-106 | ERP | 1 | UPSERT | 60.000 | Có hiệu lực trước as-of |
| 14 | A / O-106 | ERP | 2 | UPSERT | 62.000 | **Effective sau as-of** |
| 15 | **B** / O-100 | ERP | 1 | UPSERT | 7.000 | Tenant khác, được giữ riêng |
| 16 | A / O-107 | ERP | 1 | UPSERT | 8.000 | **Thiếu `source_event_at`** |
| 17 | A / O-107 | ERP | 1 | UPSERT | 8.000 | Phiên có event timestamp hợp lệ |
| 18 | A / O-108 | ERP | 1 | UPSERT | 9.000 | Raw key `O-108` |
| 19 | A / ` O-108 ` | ERP | 1 | UPSERT | 9.000 | Chỉ trùng sau **TRIM** |

**Trạng thái dự kiến trong snapshot (chưa phải kết quả chạy SQL):**

```text
Raw captured emissions:                         19
Rows invalid because source_event_at NULL:       1 (row 16)
Rows future-effective beyond as-of:               1 (row 14)
Candidate rows eligible for ranking:            17
Distinct logical (tenant,canonical_order) keys: 10
Canonical groups with >1 eligible row:           7
Canonical extra eligible emissions:              7
Top-tier conflicting logical keys:               2 (O-102,O-105)
Latest accepted DELETE tombstones:               1 (O-104)
Proposed active representative keys:             7
```

Các rows 16 và 14 được **giữ trong raw capture**; row 16 có lỗi validity, row 14 là future-effective và có thể trở thành candidate ở cutoff khác. Hai nhóm O-102/O-105 **không được tự có current value** nếu chưa giải quyết xung đột, dù ranking vẫn có thể cho một dòng `rn=1`. **7 proposed active** chưa là 7 published rows vì release gates/approval vẫn cần.

### 5.2. Chi tiết đại diện mong đợi

| Current logical key | Candidate row | Lý do | Đầu ra policy |
| --- | ---: | --- | --- |
| A/O-100 | 1 | Hai retries cùng event/payload; earliest capture làm tie-break | `PROPOSED_ACTIVE` |
| A/O-101 | 4 | ERP revision 2 mới hơn revision 1 | `PROPOSED_ACTIVE` |
| A/O-102 | 5 hoặc 6 theo ranking | ERP rev 1 có content conflict | **WITHHELD_CONFLICT** |
| A/O-103 | 8 | ERP authoritative hơn PARTNER | `PROPOSED_ACTIVE` |
| A/O-104 | 10 | ERP rev 2 DELETE mới hơn UPSERT | **DELETE_TOMBSTONE** |
| A/O-105 | 11 hoặc 12 theo ranking | Same-tier differing amount | **WITHHELD_CONFLICT** |
| A/O-106 | 13 | Rev 2 chưa hiệu lực tại as-of | `PROPOSED_ACTIVE` |
| B/O-100 | 15 | Khác tenant A/O-100 | `PROPOSED_ACTIVE` |
| A/O-107 | 17 | Row 16 thiếu event time | `PROPOSED_ACTIVE`, kèm invalid-source finding |
| A/O-108 | 18 | Raw `O-108` và ` O-108 ` tương đương theo `trim-v1` | `PROPOSED_ACTIVE`, lưu collision evidence |

Không coi **7 proposed active rows** là một kết luận dữ liệu đã publish. Nếu một rule critical yêu cầu **không có bất kỳ invalid raw event** trong batch, row 16 có thể **chặn cả batch** dù O-107 còn một candidate hợp lệ.

## 6. PostgreSQL: lược đồ raw, priority policy và snapshot

Các đoạn SQL sau được viết cho **PostgreSQL**, dùng một database sandbox riêng. Các câu `CREATE TABLE/INSERT/CREATE VIEW` ở những mục tiếp theo **phụ thuộc thứ tự**; không chạy trong production, không copy dữ liệu khách hàng thật vào fixture.

### 6.1. Giữ raw emissions không ép uniqueness theo business key

```sql
CREATE TABLE dq_win_raw_emissions (
    row_id           BIGINT PRIMARY KEY,
    batch_id         TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    raw_order_id     TEXT,
    source_system    TEXT NOT NULL,
    source_revision  INTEGER NOT NULL
        CHECK (source_revision>0),
    source_event_id  TEXT NOT NULL,
    source_event_at  TIMESTAMPTZ,
    effective_at     TIMESTAMPTZ NOT NULL,
    ingested_at      TIMESTAMPTZ NOT NULL,
    operation        TEXT NOT NULL
        CHECK (operation IN ('UPSERT','DELETE')),
    amount_cents     BIGINT,
    payload_marker   TEXT NOT NULL,
    CHECK (
        (operation='DELETE' AND amount_cents IS NULL)
        OR (operation='UPSERT' AND amount_cents>=0)
    )
);
```

**Vì sao không đặt `UNIQUE(tenant_id,raw_order_id)`?** Raw cần ghi nhận retry, nhiều phiên V1/V2, nguồn đối tác và cùng-key conflicts. Nếu ngăn INSERT raw row 2 hoặc row 6, ta mất chứng cứ **thực sự có hai emissions**. **Final-state table** có thể enforce khóa đại diện sau khi chọn và kiểm, nhưng raw capture phải tách biệt theo retention/security policy.

### 6.2. Bảng source authority có phiên bản

```sql
CREATE TABLE dq_win_source_priorities (
    policy_version  TEXT NOT NULL,
    source_system   TEXT NOT NULL,
    source_priority INTEGER NOT NULL
        CHECK (source_priority>0),
    authority_ref   TEXT NOT NULL,
    PRIMARY KEY (policy_version,source_system),
    UNIQUE (policy_version,source_priority)
);

INSERT INTO dq_win_source_priorities (
    policy_version,source_system,
    source_priority,authority_ref
) VALUES
(
    'source-authority-demo-v1','ERP',1,
    'synthetic:authority/ERP-orders'
),
(
    'source-authority-demo-v1','PARTNER',2,
    'synthetic:authority/PARTNER-orders'
);
```

`UNIQUE(policy_version,source_priority)` làm thứ tự ưu tiên nguồn **không hòa** trong fixture, tránh so revision xuyên hai nguồn có cùng priority. Đây là **giả định kiểm thử**, không phải mọi thực tế luôn có quan hệ authority tuyến tính. Nguồn có thẩm quyền có thể thay đổi theo **field/dataset/validity period**, cần mô hình policy chi tiết hơn và owner approval.

### 6.3. Mốc đánh giá được pin, không lấy giờ hệ thống mỗi truy vấn

```sql
CREATE TABLE dq_win_evaluation_runs (
    evaluation_run_id       TEXT PRIMARY KEY,
    batch_id                TEXT NOT NULL UNIQUE,
    manifest_version        TEXT NOT NULL,
    source_priority_policy  TEXT NOT NULL,
    canonicalization_policy TEXT NOT NULL,
    evaluation_as_of        TIMESTAMPTZ NOT NULL,
    input_snapshot_ref      TEXT NOT NULL,
    scope_finalized         BOOLEAN NOT NULL
);

INSERT INTO dq_win_evaluation_runs (
    evaluation_run_id,batch_id,manifest_version,
    source_priority_policy,canonicalization_policy,
    evaluation_as_of,input_snapshot_ref,scope_finalized
) VALUES (
    'EVAL-20261210-1200','B-1','M-1',
    'source-authority-demo-v1','trim-v1',
    TIMESTAMPTZ '2026-12-10 12:00:00+00',
    'synthetic:source-snapshot/B-1',TRUE
);
```

Trong production, `scope_finalized` phải do **manifest/producer authority** và capture completeness hỗ trợ, không phải một cờ do consumer tự gán. `input_snapshot_ref` cần trỏ đến immutable object/version/checkpoint có thể tái lập. Các giá trị `synthetic:...` trong bài không là evidence thật.

### 6.4. Manifest kỳ vọng theo logical identity

```sql
CREATE TABLE dq_win_expected_orders (
    manifest_version   TEXT NOT NULL,
    tenant_id          TEXT NOT NULL,
    canonical_order_id TEXT NOT NULL,
    expected_ref       TEXT NOT NULL,
    PRIMARY KEY (
        manifest_version,tenant_id,canonical_order_id
    )
);

INSERT INTO dq_win_expected_orders (
    manifest_version,tenant_id,canonical_order_id,expected_ref
) VALUES
('M-1','TENANT-A','O-100','synthetic:expected/A-100'),
('M-1','TENANT-A','O-101','synthetic:expected/A-101'),
('M-1','TENANT-A','O-102','synthetic:expected/A-102'),
('M-1','TENANT-A','O-103','synthetic:expected/A-103'),
('M-1','TENANT-A','O-104','synthetic:expected/A-104'),
('M-1','TENANT-A','O-105','synthetic:expected/A-105'),
('M-1','TENANT-A','O-106','synthetic:expected/A-106'),
('M-1','TENANT-A','O-107','synthetic:expected/A-107'),
('M-1','TENANT-A','O-108','synthetic:expected/A-108'),
('M-1','TENANT-B','O-100','synthetic:expected/B-100');
```

**Tại sao manifest gồm cả O-104 bị DELETE?** Manifest này định nghĩa **10 logical identities có lịch sử được quan sát**, không phải “10 active orders hiện tại”. Current-state sau tombstone có thể hợp lệ khi **không có active row** cho O-104; sự vắng mặt đó không mặc định là thiếu dữ liệu.

## 7. PostgreSQL: nạp 19 emissions minh họa

### 7.1. Dữ liệu nguồn tổng hợp

```sql
INSERT INTO dq_win_raw_emissions (
    row_id,batch_id,tenant_id,raw_order_id,
    source_system,source_revision,source_event_id,
    source_event_at,effective_at,ingested_at,
    operation,amount_cents,payload_marker
) VALUES
-- O-100, two deliveries of the exact same event.
(1,'B-1','TENANT-A','O-100',
 'ERP',1,'E100',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:01:00+00',
 'UPSERT',10000,'P-100-10K'),
(2,'B-1','TENANT-A','O-100',
 'ERP',1,'E100',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:11:00+00',
 'UPSERT',10000,'P-100-10K'),

-- O-101, an approved newer source revision.
(3,'B-1','TENANT-A','O-101',
 'ERP',1,'E101V1',
 TIMESTAMPTZ '2026-12-08 09:00:00+00',
 TIMESTAMPTZ '2026-12-08 09:00:00+00',
 TIMESTAMPTZ '2026-12-08 09:01:00+00',
 'UPSERT',12000,'P-101-V1'),
(4,'B-1','TENANT-A','O-101',
 'ERP',2,'E101V2',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:01:00+00',
 'UPSERT',12500,'P-101-V2'),

-- O-102, conflicting payloads at same ERP revision.
(5,'B-1','TENANT-A','O-102',
 'ERP',1,'E102A',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:01:00+00',
 'UPSERT',20000,'P-102-A'),
(6,'B-1','TENANT-A','O-102',
 'ERP',1,'E102B',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:01:00+00',
 'UPSERT',22000,'P-102-B'),

-- O-103, ERP authority outranks PARTNER revision.
(7,'B-1','TENANT-A','O-103',
 'PARTNER',5,'E103PARTNER',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:01:00+00',
 'UPSERT',30000,'P-103-PARTNER'),
(8,'B-1','TENANT-A','O-103',
 'ERP',4,'E103ERP',
 TIMESTAMPTZ '2026-12-09 07:00:00+00',
 TIMESTAMPTZ '2026-12-09 07:00:00+00',
 TIMESTAMPTZ '2026-12-09 07:01:00+00',
 'UPSERT',31000,'P-103-ERP'),

-- O-104, deletion tombstone with higher revision.
(9,'B-1','TENANT-A','O-104',
 'ERP',1,'E104V1',
 TIMESTAMPTZ '2026-12-08 07:00:00+00',
 TIMESTAMPTZ '2026-12-08 07:00:00+00',
 TIMESTAMPTZ '2026-12-08 07:01:00+00',
 'UPSERT',40000,'P-104-V1'),
(10,'B-1','TENANT-A','O-104',
 'ERP',2,'E104V2DELETE',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:01:00+00',
 'DELETE',NULL,'P-104-TOMBSTONE'),

-- O-105, identical business precedence/time, different money.
(11,'B-1','TENANT-A','O-105',
 'ERP',3,'E105A',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:01:00+00',
 'UPSERT',50000,'P-105-A'),
(12,'B-1','TENANT-A','O-105',
 'ERP',3,'E105B',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:02:00+00',
 'UPSERT',55000,'P-105-B'),

-- O-106, V2 observed but not yet effective as of 10 Dec noon.
(13,'B-1','TENANT-A','O-106',
 'ERP',1,'E106V1',
 TIMESTAMPTZ '2026-12-09 12:00:00+00',
 TIMESTAMPTZ '2026-12-09 12:00:00+00',
 TIMESTAMPTZ '2026-12-09 12:01:00+00',
 'UPSERT',60000,'P-106-V1'),
(14,'B-1','TENANT-A','O-106',
 'ERP',2,'E106V2',
 TIMESTAMPTZ '2026-12-10 10:00:00+00',
 TIMESTAMPTZ '2026-12-11 00:00:00+00',
 TIMESTAMPTZ '2026-12-10 10:01:00+00',
 'UPSERT',62000,'P-106-V2'),

-- B/O-100 is not A/O-100.
(15,'B-1','TENANT-B','O-100',
 'ERP',1,'E-B100',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:01:00+00',
 'UPSERT',7000,'P-B100'),

-- O-107, malformed event time plus a valid source event.
(16,'B-1','TENANT-A','O-107',
 'ERP',1,'E107BAD',
 NULL,
 TIMESTAMPTZ '2026-12-09 15:00:00+00',
 TIMESTAMPTZ '2026-12-09 15:01:00+00',
 'UPSERT',8000,'P-107-V1'),
(17,'B-1','TENANT-A','O-107',
 'ERP',1,'E107GOOD',
 TIMESTAMPTZ '2026-12-09 15:00:00+00',
 TIMESTAMPTZ '2026-12-09 15:00:00+00',
 TIMESTAMPTZ '2026-12-09 15:02:00+00',
 'UPSERT',8000,'P-107-V1'),

-- O-108, approved trim-v1 equivalence, raw spellings differ.
(18,'B-1','TENANT-A','O-108',
 'ERP',1,'E108A',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:01:00+00',
 'UPSERT',9000,'P-108-V1'),
(19,'B-1','TENANT-A',' O-108 ',
 'ERP',1,'E108B',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:02:00+00',
 'UPSERT',9000,'P-108-V1');
```

**Dữ liệu nhạy cảm:** Không chép raw payload/PII vào `payload_marker`; các marker ở đây là ký hiệu tổng hợp giúp so nội dung. Trong production cần authoritative source event version, checksum/content identity đúng bytes, source lineage và quyền truy cập evidence tách biệt.

### 7.2. Số lượng bản ghi, phiên và tenants

```sql
SELECT
    COUNT(*) AS captured_emissions,
    COUNT(DISTINCT tenant_id) AS tenant_n,
    COUNT(*) FILTER (
        WHERE source_event_at IS NULL
    ) AS missing_event_time_n,
    COUNT(*) FILTER (
        WHERE operation='DELETE'
    ) AS tombstone_emissions_n
FROM dq_win_raw_emissions
WHERE batch_id='B-1';
```

**Kỳ vọng:** `19 captured`, `2 tenants`, `1 missing event time`, `1 DELETE emission`.

### 7.3. Vì sao không đặt `now()` thay evaluation_as_of?

Nếu ngày hôm nay chạy query khi V2/O-106 **đã có hiệu lực**, ta sẽ chọn row 14, khác với báo cáo chốt 10/12. Cả hai có thể đúng **ở hai as-of khác nhau**; muốn tái lập, phải ghi mốc cutoff, source snapshot, policy versions và expected manifest. `NOW()` phụ thuộc giờ chạy và làm **kết quả historical không tái lập**.

## 8. PostgreSQL: precheck và phân loại điều kiện xét

### 8.1. Canonicalization và source policy audit

```sql
CREATE VIEW dq_win_input_audit AS
SELECT
    v.evaluation_run_id,
    v.evaluation_as_of,
    v.manifest_version,
    v.canonicalization_policy,
    r.*,
    NULLIF(BTRIM(r.raw_order_id),'')
        AS canonical_order_id,
    p.source_priority,
    CASE
        WHEN NULLIF(BTRIM(r.raw_order_id),'') IS NULL
            THEN 'INVALID_KEY'
        WHEN r.source_event_at IS NULL
            THEN 'INVALID_EVENT_TIME'
        WHEN p.source_priority IS NULL
            THEN 'UNKNOWN_SOURCE_AUTHORITY'
        WHEN r.source_event_at>v.evaluation_as_of
            OR r.ingested_at>v.evaluation_as_of
            THEN 'AFTER_EVALUATION_SNAPSHOT'
        WHEN r.effective_at>v.evaluation_as_of
            THEN 'FUTURE_EFFECTIVE'
        ELSE 'ELIGIBLE'
    END AS input_state
FROM dq_win_raw_emissions AS r
JOIN dq_win_evaluation_runs AS v
  ON v.batch_id=r.batch_id
LEFT JOIN dq_win_source_priorities AS p
  ON p.policy_version=v.source_priority_policy
 AND p.source_system=r.source_system;
```

**Vì sao `LEFT JOIN` source priority?** Một source chưa được phân quyền phải hiện ra `UNKNOWN_SOURCE_AUTHORITY`, không bị `INNER JOIN` vô tình loại khỏi population rồi tạo dashboard “100% hợp lệ” giả.

### 8.2. Kết quả precheck theo từng trạng thái

```sql
SELECT
    input_state,
    COUNT(*) AS emission_n,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids
FROM dq_win_input_audit
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY input_state
ORDER BY input_state;
```

**Kỳ vọng:**

| `input_state` | Dòng | `row_ids` |
| --- | ---: | --- |
| `ELIGIBLE` | **17** | Mọi row trừ 14 và 16 |
| `FUTURE_EFFECTIVE` | **1** | 14 |
| `INVALID_EVENT_TIME` | **1** | 16 |

Không coi row 14 là “sai dữ liệu”: nó đã được nhận nhưng **chưa có hiệu lực ở cutoff**. Row 16 là **record chưa đủ temporal evidence**, không được âm thầm bỏ khỏi DQ báo cáo.

### 8.3. Quy tắc NULL và thời gian

`NULLS LAST` trong `ORDER BY` chỉ xác định vị trí NULL, **không chứng minh NULL là giá trị hợp lệ**. Trong ví dụ, `source_event_at IS NULL` được phân loại **INVALID_EVENT_TIME** trước ranking. Việc cho NULL vào cuối rồi vẫn lấy `rn=1` khi cả nhóm đều NULL có thể tạo đại diện thiếu căn cứ.

Tương tự, đừng lấy `MAX(ingested_at)` để chọn row “mới nhất” khi source truth thực sự là `effective_at/revision`; latency, backfill và retry có thể đảo thứ tự.

### 8.4. Chỉ lấy tập đã qua precheck để rank

```sql
CREATE VIEW dq_win_eligible AS
SELECT *
FROM dq_win_input_audit
WHERE input_state='ELIGIBLE';
```

**Lưu ý về tính đầy đủ:** `dq_win_eligible` là **input để rank**, không phải một bảng đã PASS DQ. Dataset gốc vẫn có 19 emissions, gồm hai dòng cần quyết định khác. Nếu pipeline tính tỷ lệ lỗi chỉ trên `eligible=17` mà không nhắc tới raw 19 rows thì mẫu số đã bị cắt.

## 9. PostgreSQL: xếp hạng bằng ROW_NUMBER và DENSE_RANK

### 9.1. View xếp hạng theo chính sách nghiệp vụ

```sql
CREATE VIEW dq_win_ranked AS
SELECT
    e.*,
    ROW_NUMBER() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,
            canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS rn,
    DENSE_RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,
            canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC
    ) AS precedence_tier,
    COUNT(*) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,
            canonical_order_id
    ) AS eligible_group_size
FROM dq_win_eligible AS e;
```

**Hai cửa sổ có mục đích khác nhau:**

- `rn` tạo **một ứng viên kỹ thuật** cho mỗi current logical key, với tổng thứ tự có `row_id`.
- `precedence_tier` gom những dòng **ngang nhau ở lớp quyền nguồn + revision**. Hai dòng cùng tier vẫn có thể khác event time, ingestion time hoặc content; phải **kiểm xung đột trước khi accept**.
- `eligible_group_size` đếm số emissions đủ điều kiện của mỗi key, không phải số source identities hay số order customers.

**Không đặt `row_id` vào `DENSE_RANK` của business tier**: nếu đặt, mỗi row có một rank riêng, che mất sự thật rằng O-102/O-105 có **hai rows cùng source authority+revision nhưng giá trị mâu thuẫn**.

### 9.2. Xem các ứng viên rn=1

```sql
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    operation,amount_cents,
    precedence_tier,eligible_group_size
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND rn=1
ORDER BY tenant_id,canonical_order_id;
```

**Kỳ vọng:** **10 rows**, mỗi logical key một dòng. Những `row_id` được chọn theo total order:

| Key | `rn=1` row | Nhận xét |
| --- | ---: | --- |
| A/O-100 | 1 | Earliest receive của hai exact retries |
| A/O-101 | 4 | ERP revision 2 |
| A/O-102 | 6 | Event time muộn hơn nhưng **xung đột same revision** |
| A/O-103 | 8 | ERP authority cao hơn PARTNER |
| A/O-104 | 10 | Tombstone V2 |
| A/O-105 | 11 | Ingestion sớm hơn khi mọi business sort key bằng nhau, **xung đột** |
| A/O-106 | 13 | V2 row 14 future-effective đã loại |
| A/O-107 | 17 | Row 16 thiếu source event time |
| A/O-108 | 18 | Canonical equivalent, earliest ingestion |
| B/O-100 | 15 | Tenant B tách biệt |

Đây **chưa phải bảng active orders**. Nếu viết `INSERT INTO final SELECT ... WHERE rn=1` ngay lúc này, O-102/O-105 sẽ có **một giá trị nghiệp vụ chưa chứng minh đúng**, còn O-104 có DELETE tombstone cần xử lý như **không active**.

### 9.3. Xem toàn bộ top-tier để phát hiện tie

```sql
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    source_event_at,ingested_at,
    operation,amount_cents,payload_marker,
    rn,precedence_tier
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND precedence_tier=1
ORDER BY tenant_id,canonical_order_id,row_id;
```

**Top-tier có 14 rows**, không phải 10: O-100/O-102/O-105/O-108 mỗi nhóm có 2 rows trong top tier, còn sáu groups có một top row. O-101/O-103/O-104 có historical/lower-priority rows nhưng chỉ một row ở top tier; O-106 row14 future bị loại trước ranking.

### 9.4. Không nhầm tie do business priority với tie do kỹ thuật

O-105 có cùng ERP/revision/effective/event time; `ROW_NUMBER` chọn row 11 vì `ingested_at` sớm hơn, nhưng **amount 50.000 vs 55.000** là conflict. Không phải cứ thêm `row_id ASC` là đã giải quyết xong một tranh chấp dữ liệu. **DENSE_RANK** giúp giữ top tier để kiểm đúng những trường hợp này.

## 10. PostgreSQL: ngăn chọn sai khi top-tier payload mâu thuẫn

### 10.1. Phân nhóm content ở lớp business priority cao nhất

```sql
CREATE VIEW dq_win_group_decisions AS
WITH group_stats AS (
    SELECT
        evaluation_run_id,tenant_id,canonical_order_id,
        COUNT(*) AS eligible_emissions,
        COUNT(*) FILTER (
            WHERE precedence_tier=1
        ) AS top_tier_emissions,
        COUNT(DISTINCT ROW(
            operation,amount_cents,payload_marker
        )) FILTER (
            WHERE precedence_tier=1
        ) AS top_business_content_variants,
        COUNT(DISTINCT raw_order_id) FILTER (
            WHERE precedence_tier=1
        ) AS top_raw_key_spellings
    FROM dq_win_ranked
    GROUP BY
        evaluation_run_id,tenant_id,canonical_order_id
),
chosen AS (
    SELECT
        evaluation_run_id,tenant_id,
        canonical_order_id,
        row_id,source_system,source_revision,
        operation,amount_cents,payload_marker
    FROM dq_win_ranked
    WHERE rn=1
)
SELECT
    g.evaluation_run_id,
    g.tenant_id,g.canonical_order_id,
    c.row_id AS proposed_row_id,
    c.source_system AS proposed_source,
    c.source_revision AS proposed_revision,
    c.operation AS proposed_operation,
    c.amount_cents AS proposed_amount_cents,
    g.eligible_emissions,
    g.top_tier_emissions,
    g.top_business_content_variants,
    g.top_raw_key_spellings,
    CASE
        WHEN g.top_business_content_variants<>1
            THEN 'WITHHELD_CONFLICT'
        WHEN c.operation='DELETE'
            THEN 'DELETE_TOMBSTONE'
        ELSE 'PROPOSED_ACTIVE'
    END AS decision_state
FROM group_stats AS g
JOIN chosen AS c
  ON c.evaluation_run_id=g.evaluation_run_id
 AND c.tenant_id=g.tenant_id
 AND c.canonical_order_id=g.canonical_order_id;
```

**Đặc biệt quan trọng:**

- `COUNT(DISTINCT ROW(...))` ở đây so **ba trường business content được fixture khai báo**. `payload_marker` chỉ là marker dữ liệu mẫu; production phải dùng **tập field/authority rules được xác nhận**, có thể còn status, currency, customer, address, account permissions, source metadata, v.v.
- Chỉ so content trong **precedence_tier=1**. ERP V2 khác ERP V1 là lịch sử/correction, **không phải conflict same-revision**. PARTNER V5 khác ERP V4 được xử lý bởi chính sách authority đã chốt, nhưng vẫn có thể là **cross-source discrepancy cần audit**.
- `top_raw_key_spellings>1` cần lưu evidence chuẩn hóa; nó **không tự tạo conflict** nếu canonicalization đã được approved và business payload cùng nghĩa.
- `top_tier_emissions>1` không tự là lỗi critical; cần phân biệt **identical retry, canonical equivalence, conflicting values**.

### 10.2. Phân loại toàn bộ logical keys

```sql
SELECT
    tenant_id,canonical_order_id,
    proposed_row_id,
    eligible_emissions,
    top_tier_emissions,
    top_business_content_variants,
    decision_state
FROM dq_win_group_decisions
WHERE evaluation_run_id='EVAL-20261210-1200'
ORDER BY tenant_id,canonical_order_id;
```

**Kỳ vọng:** 7 `PROPOSED_ACTIVE` (A/O-100, A/O-101, A/O-103, A/O-106, A/O-107, A/O-108, B/O-100), 1 `DELETE_TOMBSTONE` (A/O-104), 2 `WITHHELD_CONFLICT` (A/O-102 và A/O-105).

### 10.3. Tóm tắt decision by state

```sql
SELECT
    decision_state,
    COUNT(*) AS logical_key_n,
    ARRAY_AGG(
        tenant_id || '/' || canonical_order_id
        ORDER BY tenant_id,canonical_order_id
    ) AS business_keys
FROM dq_win_group_decisions
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY decision_state
ORDER BY decision_state;
```

| Decision | Distinct logical keys | Ý nghĩa |
| --- | ---: | --- |
| `PROPOSED_ACTIVE` | **7** | Candidate đủ điều kiện nhóm, chưa toàn bộ approval |
| `DELETE_TOMBSTONE` | **1** | Latest authorized mutation xóa |
| `WITHHELD_CONFLICT` | **2** | Không thể công bố số tiền theo chính sách đã chọn |

Không báo “10 đơn hàng đã publish” chỉ vì `ROW_NUMBER=1` cho 10 dòng. **Trạng thái quyết định đi sau ranking**.

### 10.4. Khi mọi row top tier giống content

O-100 có 2 emissions của **cùng source event ID E100** và content như nhau. O-108 có 2 source event IDs khác nhau nhưng, theo fixture, canonical ID và business payload là tương đương sau `trim-v1`. **Không nên gọi cả hai là cùng một loại retry**:

- O-100: **at-least-once delivery retry** có thể chứng minh bằng source event identity + content equality.
- O-108: **hai emissions khác source event IDs**, raw spelling khác nhau nhưng canonical equivalent theo approved transform; phải lưu normalization provenance.

Một logic `first row wins` làm mất sự khác biệt này. Một record được chọn đại diện **không được xóa lý do và bằng chứng của các dòng còn lại**.

## 11. PostgreSQL: giám sát duplicate groups và evidence

### 11.1. Đếm số nhóm có nhiều emissions và số dòng dư

```sql
WITH grouped AS (
    SELECT
        evaluation_run_id,
        tenant_id,canonical_order_id,
        COUNT(*) AS n
    FROM dq_win_eligible
    GROUP BY
        evaluation_run_id,tenant_id,canonical_order_id
)
SELECT
    SUM(n) AS eligible_rows,
    COUNT(*) AS logical_key_n,
    COUNT(*) FILTER (
        WHERE n>1
    ) AS multi_emission_key_n,
    COALESCE(
        SUM(n-1) FILTER (WHERE n>1),0
    ) AS extra_emission_n,
    ROUND(
        100.0 * COALESCE(
            SUM(n-1) FILTER (WHERE n>1),0
        ) / NULLIF(SUM(n),0),2
    ) AS extra_emission_share_pct
FROM grouped
WHERE evaluation_run_id='EVAL-20261210-1200';
```

**Kỳ vọng:** `eligible_rows=17`, `logical_key_n=10`, `multi_emission_key_n=7`, `extra_emission_n=7`, **extra emission share≈41,18%**. Đây là tỷ lệ emissions dư **sau các điều kiện as-of/validity**; khác với tỷ lệ raw captured (19) và không diễn giải là tỷ lệ **7 khách hàng sai**.

### 11.2. Giữ đầy đủ thứ tự và row references cho mỗi nhóm

```sql
SELECT
    tenant_id,canonical_order_id,
    COUNT(*) AS eligible_emissions,
    ARRAY_AGG(
        row_id ORDER BY rn
    ) AS ranked_row_ids,
    ARRAY_AGG(
        payload_marker ORDER BY rn
    ) AS ranked_content_refs,
    ARRAY_AGG(
        source_system || '/V' || source_revision
        ORDER BY rn
    ) AS source_versions
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY tenant_id,canonical_order_id
ORDER BY tenant_id,canonical_order_id;
```

**Không dùng `ARRAY_AGG` không giới hạn trên production hot key có hàng triệu emissions**: nó có thể chiếm memory lớn. Với dữ liệu lớn, ghi **exact group count + bounded sample + restricted full-evidence reference**, dùng paging/streaming để xem chi tiết.

### 11.3. Tách event retry khỏi same-revision conflict

```sql
SELECT
    tenant_id,source_system,source_event_id,
    COUNT(*) AS delivery_emissions,
    COUNT(DISTINCT ROW(
        raw_order_id,source_revision,
        source_event_at,effective_at,
        operation,amount_cents,payload_marker
    )) AS distinct_event_payloads,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids
FROM dq_win_raw_emissions
WHERE batch_id='B-1'
GROUP BY
    tenant_id,source_system,source_event_id
HAVING COUNT(*)>1
ORDER BY tenant_id,source_system,source_event_id;
```

**Kỳ vọng:** một source event `TENANT-A/ERP/E100` với **2 delivery emissions**, **1 distinct event payload** và rows [1,2]. Nếu có cùng event ID nhưng **hai khác biệt về payload**, cần flag `EVENT_ID_CONTENT_CONFLICT`, không cho `DO NOTHING` che mất source integrity failure.

### 11.4. Kiểm raw spelling variants sau canonicalization

```sql
SELECT
    tenant_id,canonical_order_id,
    COUNT(DISTINCT raw_order_id)
        AS distinct_raw_spellings,
    ARRAY_AGG(DISTINCT raw_order_id)
        AS raw_examples
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY tenant_id,canonical_order_id
HAVING COUNT(DISTINCT raw_order_id)>1;
```

**Kỳ vọng:** A/O-108 với `O-108` và ` O-108 `. Những raw examples là **dữ liệu test giả**; trong production cần field-level redaction và quyền truy cập theo classification, không đưa raw customer/business identifiers lên metrics công khai.

### 11.5. Báo lỗi row-level riêng khỏi nhóm được chọn

```sql
SELECT
    row_id,tenant_id,raw_order_id,
    source_event_id,input_state
FROM dq_win_input_audit
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND input_state<>'ELIGIBLE'
ORDER BY row_id;
```

Kỳ vọng **row 14 FUTURE_EFFECTIVE**, **row 16 INVALID_EVENT_TIME**. **Không** gắn row 14 là invalid nguồn nếu business schedule cho phép có hiệu lực ngày 11; cũng không im lặng bỏ row 16 khỏi báo cáo lỗi vì O-107 còn row 17 hợp lệ.

## 12. PostgreSQL: kiểm manifest và tập ứng viên theo hai chiều

### 12.1. Expected→actual logical keys (không mất source identities)

```sql
WITH actual AS (
    SELECT DISTINCT
        evaluation_run_id,tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    e.tenant_id,e.canonical_order_id,e.expected_ref
FROM dq_win_expected_orders AS e
LEFT JOIN actual AS a
  ON a.tenant_id=e.tenant_id
 AND a.canonical_order_id=e.canonical_order_id
WHERE e.manifest_version='M-1'
  AND a.canonical_order_id IS NULL
ORDER BY e.tenant_id,e.canonical_order_id;
```

**Kỳ vọng:** 0 missing logical keys trong fixture. Đây là kết luận về **khóa nguồn đã quan sát**, không phải 10 active outputs đã được công bố.

### 12.2. Actual→expected logical keys

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    a.tenant_id,a.canonical_order_id
FROM actual AS a
LEFT JOIN dq_win_expected_orders AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=a.tenant_id
 AND e.canonical_order_id=a.canonical_order_id
WHERE e.canonical_order_id IS NULL
ORDER BY a.tenant_id,a.canonical_order_id;
```

**Kỳ vọng:** 0 unexpected logical keys. Tuy nhiên `WITHHELD_CONFLICT` vẫn tồn tại, và precheck còn một `INVALID_EVENT_TIME`; **biên giới expected/actual khớp không thay thế quality gates**.

### 12.3. Nếu manifest gồm active-only keys?

Nếu một hợp đồng manifest định nghĩa **chỉ những đơn hàng hiện hành**, O-104 có DELETE nên mẫu số **không được sao chép nguyên 10 logical historical keys**. Cần khai báo hợp đồng khác:

```text
historical logical identities (incl. tombstones): 10
eligible top-tier current state decisions:       10
approved current active rows after corrections:  policy-dependent
proposed active in fixture, before approval:      7
confirmed deleted identity:                        1
withheld conflicting identities:                   2
```

Một báo cáo **7 active rows so với 10 historical IDs ⇒ 30% missing** là sai nếu thiếu O-104 là **xóa hợp lệ** và O-102/O-105 là **cố ý withhold chờ giải quyết**. Đối soát phải dùng expected active-state semantics (nếu có nguồn authoritative), không suy từ raw row count.

## 13. SQL release gate: không publish chỉ nhờ ranking

### 13.1. Gom precheck, conflict và snapshot evidence

```sql
WITH input_quality AS (
    SELECT
        evaluation_run_id,
        COUNT(*) AS captured_rows,
        COUNT(*) FILTER (
            WHERE input_state='INVALID_EVENT_TIME'
        ) AS invalid_event_time_rows,
        COUNT(*) FILTER (
            WHERE input_state='INVALID_KEY'
        ) AS invalid_key_rows,
        COUNT(*) FILTER (
            WHERE input_state='UNKNOWN_SOURCE_AUTHORITY'
        ) AS unknown_authority_rows,
        COUNT(*) FILTER (
            WHERE input_state='FUTURE_EFFECTIVE'
        ) AS future_effective_rows
    FROM dq_win_input_audit
    GROUP BY evaluation_run_id
),
group_quality AS (
    SELECT
        evaluation_run_id,
        COUNT(*) AS logical_keys,
        COUNT(*) FILTER (
            WHERE decision_state='WITHHELD_CONFLICT'
        ) AS conflicted_keys,
        COUNT(*) FILTER (
            WHERE decision_state='DELETE_TOMBSTONE'
        ) AS tombstone_keys,
        COUNT(*) FILTER (
            WHERE decision_state='PROPOSED_ACTIVE'
        ) AS proposed_active_keys
    FROM dq_win_group_decisions
    GROUP BY evaluation_run_id
)
SELECT
    v.evaluation_run_id,v.scope_finalized,
    i.captured_rows,i.invalid_event_time_rows,
    i.invalid_key_rows,i.unknown_authority_rows,
    i.future_effective_rows,
    g.logical_keys,g.conflicted_keys,
    g.tombstone_keys,g.proposed_active_keys,
    CASE
        WHEN NOT v.scope_finalized
            THEN 'UNASSESSED_SCOPE_NOT_FINAL'
        WHEN i.invalid_event_time_rows>0
          OR i.invalid_key_rows>0
          OR i.unknown_authority_rows>0
          OR g.conflicted_keys>0
            THEN 'BLOCK_CRITICAL_DQ'
        ELSE 'ELIGIBLE_FOR_SEPARATE_RELEASE_APPROVAL'
    END AS batch_gate
FROM dq_win_evaluation_runs AS v
JOIN input_quality AS i
  ON i.evaluation_run_id=v.evaluation_run_id
JOIN group_quality AS g
  ON g.evaluation_run_id=v.evaluation_run_id
WHERE v.evaluation_run_id='EVAL-20261210-1200';
```

**Kỳ vọng:** batch gate **`BLOCK_CRITICAL_DQ`** vì row 16 thiếu event time và O-102/O-105 có conflict; còn **1 future-effective** là trạng thái lịch trình, không tự là invalid. **Bài này chọn chính sách critical toàn batch để minh họa**; nếu hệ hỗ trợ partial publish, phải có hợp đồng partition/key-level approval, downstream semantics và các exception rõ ràng.

### 13.2. Một current-state table chỉ cho các bản đã approved

```sql
CREATE TABLE dq_win_current_approved (
    publication_version    TEXT NOT NULL,
    tenant_id              TEXT NOT NULL,
    canonical_order_id     TEXT NOT NULL,
    representative_row_id  BIGINT NOT NULL
        REFERENCES dq_win_raw_emissions(row_id),
    effective_operation    TEXT NOT NULL
        CHECK (effective_operation IN ('UPSERT','DELETE')),
    amount_cents           BIGINT,
    evaluation_run_id      TEXT NOT NULL
        REFERENCES dq_win_evaluation_runs(evaluation_run_id),
    business_approval_ref  TEXT NOT NULL,
    approved_at            TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        publication_version,tenant_id,canonical_order_id
    ),
    CHECK (
        (effective_operation='DELETE' AND amount_cents IS NULL)
        OR (effective_operation='UPSERT' AND amount_cents>=0)
    )
);
```

**Không có `INSERT` vào bảng này trong fixture.** Batch gate đang BLOCK nên chỉ cho phép **preview candidates/triage**. `PRIMARY KEY` bảo đảm không có hai approved rows cùng current key trong một publication version, nhưng **không tự chứng minh candidate hay approval đúng**.

### 13.3. Xem preview mà không nhầm với publish

```sql
SELECT
    tenant_id,canonical_order_id,
    proposed_row_id,proposed_operation,
    proposed_amount_cents,decision_state
FROM dq_win_group_decisions
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND decision_state='PROPOSED_ACTIVE'
ORDER BY tenant_id,canonical_order_id;
```

Kết quả có **7 rows** với label **PROPOSED**, không phải `APPROVED`. Đừng tạo dashboard “7 records corrected” từ preview query này; người học phải phân biệt **đã chọn tạm**, **đã giải quyết conflict**, **đã approved** và **đã publish đến consumer**.

### 13.4. Cổng đầy đủ hơn phải bắt đầu từ evaluation run và expected manifest

Query ở mục 13.1 tập trung minh họa **input validity và top-tier conflicts**. Nếu pipeline nhận **không có emission nào**, các CTE tổng hợp trên dữ liệu thực tế có thể không có hàng để join; không được hiểu việc “query không trả kết quả” là PASS. Một cổng production cần **luôn xuất trạng thái theo evaluation_run và khung expected**, kể cả khi dữ liệu nhận về bằng 0:

```sql
WITH run_scope AS (
    SELECT *
    FROM dq_win_evaluation_runs
    WHERE evaluation_run_id='EVAL-20261210-1200'
),
expected AS (
    SELECT e.tenant_id,e.canonical_order_id
    FROM run_scope AS v
    JOIN dq_win_expected_orders AS e
      ON e.manifest_version=v.manifest_version
),
actual AS (
    SELECT DISTINCT tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
),
frame AS (
    SELECT
        (SELECT COUNT(*) FROM expected)
            AS expected_key_n,
        (SELECT COUNT(*) FROM actual)
            AS actual_key_n,
        (
            SELECT COUNT(*)
            FROM expected AS e
            LEFT JOIN actual AS a
              ON a.tenant_id=e.tenant_id
             AND a.canonical_order_id=e.canonical_order_id
            WHERE a.canonical_order_id IS NULL
        ) AS missing_key_n,
        (
            SELECT COUNT(*)
            FROM actual AS a
            LEFT JOIN expected AS e
              ON e.tenant_id=a.tenant_id
             AND e.canonical_order_id=a.canonical_order_id
            WHERE e.canonical_order_id IS NULL
        ) AS unexpected_key_n
),
input_stats AS (
    SELECT
        evaluation_run_id,
        COUNT(*) AS captured_n,
        COUNT(*) FILTER (
            WHERE input_state IN (
                'INVALID_KEY',
                'INVALID_EVENT_TIME',
                'UNKNOWN_SOURCE_AUTHORITY'
            )
        ) AS invalid_or_unknown_n
    FROM dq_win_input_audit
    GROUP BY evaluation_run_id
),
decision_stats AS (
    SELECT
        evaluation_run_id,
        COUNT(*) FILTER (
            WHERE decision_state='WITHHELD_CONFLICT'
        ) AS conflicting_key_n
    FROM dq_win_group_decisions
    GROUP BY evaluation_run_id
)
SELECT
    v.evaluation_run_id,
    f.expected_key_n,f.actual_key_n,
    f.missing_key_n,f.unexpected_key_n,
    COALESCE(i.captured_n,0) AS captured_n,
    COALESCE(i.invalid_or_unknown_n,0)
        AS invalid_or_unknown_n,
    COALESCE(d.conflicting_key_n,0)
        AS conflicting_key_n,
    CASE
        WHEN NOT v.scope_finalized
          OR f.expected_key_n=0
          OR i.evaluation_run_id IS NULL
          OR d.evaluation_run_id IS NULL
            THEN 'UNASSESSED_MISSING_FRAME_OR_EVALUATION'
        WHEN f.missing_key_n>0
          OR f.unexpected_key_n>0
          OR i.invalid_or_unknown_n>0
          OR d.conflicting_key_n>0
            THEN 'BLOCK_CRITICAL_DQ'
        ELSE 'ELIGIBLE_FOR_SEPARATE_RELEASE_APPROVAL'
    END AS full_scope_gate
FROM run_scope AS v
CROSS JOIN frame AS f
LEFT JOIN input_stats AS i
  ON i.evaluation_run_id=v.evaluation_run_id
LEFT JOIN decision_stats AS d
  ON d.evaluation_run_id=v.evaluation_run_id;
```

**Kỳ vọng fixture:** expected keys=10, actual keys=10, missing=0, unexpected=0, invalid/unknown=1, conflicting keys=2, vì thế `full_scope_gate=BLOCK_CRITICAL_DQ`. **Phạm vi fixture không rỗng:** câu truy vấn này chủ ý yêu cầu có expected keys và input rows; nếu hệ thật cho phép empty batch hợp lệ thì phải có **manifest declared zero-count được phê duyệt** và branch `PASS_EMPTY_FINALIZED` riêng, không mặc định `expected_key_n=0` là PASS hoặc FAIL.

**Lưu ý giới hạn:** Dù query xuất một hàng cho evaluation run trong bảng, điều đó không tự chứng minh mọi **expected source files/partitions/rule evaluations** đã được kiểm. Phải bổ sung independent coverage kiểm theo manifest, authority/integrity của snapshots và các critical gates khác. Không được coi cờ `scope_finalized=TRUE` trong fixture là bằng chứng production.

## 14. So sánh ROW_NUMBER, RANK và DENSE_RANK trong một nhóm có tie

### 14.1. Đếm top-tier rows bằng RANK thay vì chọn đại diện ngay

```sql
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY source_priority,source_revision DESC
    ) AS business_rank,
    DENSE_RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY source_priority,source_revision DESC
    ) AS business_dense_rank
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
ORDER BY tenant_id,canonical_order_id,row_id;
```

O-102 có hai rows cùng ERP/revision1 → cả hai được `business_rank=1`. O-105 cũng vậy, dù amount khác nhau. O-101 có ERP revision2 rank1 và ERP revision1 ở rank2; O-103 ERP priority1 rank1, PARTNER priority2 rank2 dù revision5>4.

### 14.2. Vì sao không dùng `WHERE business_rank=1` để chọn một row?

`RANK=1` giữ **mọi dòng đồng hạng**. Trong fixture, 10 logical groups có **14 top-tier rows**. Với một bảng final mà hợp đồng đòi một current value/key, 14 rows đó **chưa phải đầu ra đúng**.

Ngược lại, `ROW_NUMBER=1` luôn trả một row/key nhưng có thể **ẩn xung đột**. Thiết kế đúng dùng:

```text
RANK/DENSE_RANK business tier
   -> kiểm content consistency ở top tier
ROW_NUMBER full deterministic order
   -> chọn một technical exemplar
CASE + approval/retention/source coverage
   -> quyết định publish/withhold/delete
```

### 14.3. Khi thứ tự được chốt tới row_id

```sql
SELECT
    row_id,source_revision,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS row_n
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-105';
```

Row 11 nhận `row_n=1` nhờ ingestion sớm hơn, row 12 nhận 2. **Điều đó chỉ bảo đảm thứ tự**, không hề giải quyết amount 50.000/55.000. Trong cùng dữ liệu, query `dq_win_group_decisions` phải vẫn cho `WITHHELD_CONFLICT`.

### 14.4. Top N mỗi nhóm và nguy cơ “top 3” méo nghĩa

```sql
WITH ranked AS (
    SELECT
        tenant_id,canonical_order_id,row_id,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id,canonical_order_id
            ORDER BY source_revision DESC,row_id ASC
        ) AS rn
    FROM dq_win_eligible
)
SELECT *
FROM ranked
WHERE rn<=3;
```

Đây là kỹ thuật hợp lệ để lấy **tối đa ba rows kỹ thuật mỗi group** cho giao diện/kiểm thử, nhưng không thể lấy `rn<=3` làm **toàn bộ evidence** nếu group có một triệu emissions. Khi cần đầy đủ, lưu **counts, content summary và full evidence ref**; top N là sample có giới hạn.

## 15. FIRST_VALUE và LAST_VALUE: đọc value khác với chọn row

### 15.1. FIRST_VALUE trả cùng “giá trị hàng đầu” trên nhiều rows

```sql
SELECT
    tenant_id,canonical_order_id,row_id,
    FIRST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS first_candidate_row_id
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-101';
```

**Kỳ vọng:** cả rows 3 và 4 đều nhận `first_candidate_row_id=4`. **Hai rows vẫn tồn tại trong kết quả**. `FIRST_VALUE` không giống `ROW_NUMBER=1` về số lượng rows trả ra. Nếu join từ kết quả `FIRST_VALUE` sang bảng khác mà quên dedup groups, có thể **nhân dữ liệu downstream**.

### 15.2. LAST_VALUE có cạm bẫy window frame

Trong PostgreSQL khi có `ORDER BY`, default frame liên quan đến hàng hiện tại và peers; `LAST_VALUE` thường trả **last value trong frame hiện tại**, không nhất thiết “last của toàn partition”. Muốn thực sự xem cuối partition theo total order:

```sql
SELECT
    row_id,
    LAST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
        ROWS BETWEEN
            UNBOUNDED PRECEDING
            AND UNBOUNDED FOLLOWING
    ) AS partition_last_row_id
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-100';
```

Theo thứ tự fixture, O-100 có row 1 trước row 2 ⇒ `partition_last_row_id=2` trên cả hai rows. Nếu không chỉ định frame đúng, người học có thể thấy row 1 trả `LAST_VALUE=1` rồi nhầm đã tìm “bản cuối cùng của nhóm”.

### 15.3. Ràng buộc frame không chữa sai policy

Ngay cả khi `LAST_VALUE` trả đúng row cuối về kỹ thuật, nó **không chứng minh** đó là bản chính xác. Nếu business nói source revision cao nhất, “last row” theo ingestion time có thể là retry cũ. Chọn hàm đúng nhưng order sai vẫn là bug chất lượng dữ liệu.

### 15.4. Tránh ghép cột từ nhiều thứ tự khác nhau

Một anti-pattern:

```sql
SELECT
    tenant_id,canonical_order_id,
    MAX(source_revision) AS version,
    MAX(amount_cents) AS amount
FROM dq_win_eligible
GROUP BY tenant_id,canonical_order_id;
```

`MAX(source_revision)` và `MAX(amount_cents)` có thể đến từ **hai rows khác nhau**; kết quả tổng hợp là một “bản ghi tổng hợp tưởng tượng” chưa từng tồn tại. Với O-103, PARTNER revision5 và ERP amount31.000 sẽ bị ghép vào một đối tượng **PARTNER V5/31.000** giả. Hãy chọn **toàn bộ row** bằng approved ranking, rồi kiểm content/lineage, không ghép mỗi cột từ một hàm aggregate tùy ý.

## 16. LAG và LEAD: hiểu lịch sử thay vì chỉ chọn current

### 16.1. Xem thay đổi trong cùng nguồn

```sql
SELECT
    tenant_id,canonical_order_id,
    source_system,source_revision,
    row_id,operation,amount_cents,
    LAG(source_revision) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id,source_system
        ORDER BY source_revision ASC,row_id ASC
    ) AS previous_revision,
    LAG(amount_cents) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id,source_system
        ORDER BY source_revision ASC,row_id ASC
    ) AS previous_amount_cents,
    LEAD(source_revision) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id,source_system
        ORDER BY source_revision ASC,row_id ASC
    ) AS following_revision
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id IN ('O-101','O-104')
ORDER BY canonical_order_id,source_revision;
```

Với O-101, V2 nhìn thấy previous V1 amount12.000; với O-104, V2 DELETE nhìn thấy V1 UPSERT. **LAG/LEAD chỉ cho record trước/sau theo thứ tự khai báo**, không tự chứng minh source revision có authority hay mọi revision trung gian đều hiện diện.

### 16.2. Không LAG giữa hai hệ có revision namespaces khác nhau

ERP revision4 và PARTNER revision5 của O-103 **không phải chuỗi V4→V5 cùng nguồn**. Nếu partition `LAG` chỉ theo tenant/order, ta có thể diễn giải sai rằng PARTNER V5 cập nhật ERP V4. Trong audit temporal/version, **partition by source_system** trừ khi có một nguồn ordering toàn cục được business xác nhận.

### 16.3. Tìm gaps trong revision sequences

```sql
WITH version_steps AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,source_system,
        source_revision
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
),
with_previous AS (
    SELECT
        *,
        LAG(source_revision) OVER (
            PARTITION BY
                tenant_id,canonical_order_id,source_system
            ORDER BY source_revision
        ) AS previous_revision
    FROM version_steps
)
SELECT *
FROM with_previous
WHERE previous_revision IS NOT NULL
  AND source_revision<>previous_revision+1;
```

Kỳ vọng có thể **không có gaps** trong các keys chứa nhiều revisions của fixture, nhưng `O-103/ERP V4` đứng một mình **không chứng minh V1–V3 chưa từng tồn tại**. Câu SQL chỉ phát hiện gaps **giữa những revisions đã quan sát**; nếu hợp đồng yêu cầu completeness từ V1 thì cần **independent expected sequence/source manifest**, không tự PASS vì không thấy hàng trước.

### 16.4. Tạo interval hiệu lực: cần kiểm conflict trước

Một mô hình lịch sử có thể tạo:

```sql
WITH clean_versions AS (
    -- Placeholder for already reconciled, one row
    -- per (tenant,order,source,revision).
    SELECT
        tenant_id,canonical_order_id,
        source_system,source_revision,
        effective_at,operation
    FROM dq_win_ranked
    WHERE evaluation_run_id='EVAL-20261210-1200'
      AND precedence_tier>=1
      AND tenant_id='TENANT-A'
      AND canonical_order_id='O-104'
),
intervals AS (
    SELECT
        *,
        LEAD(effective_at) OVER (
            PARTITION BY
                tenant_id,canonical_order_id,source_system
            ORDER BY source_revision
        ) AS valid_to_exclusive
    FROM clean_versions
)
SELECT *
FROM intervals
ORDER BY source_revision;
```

Với O-104 trong fixture, có hai revisions nên ví dụ hiển thị V1 `valid_to=V2 effective_at` và V2 `valid_to=NULL` (đang là tombstone). **Không áp công thức thô này lên nhóm O-102/O-105** khi còn same-version conflicts, hoặc một nguồn có effective_at không tăng theo revision: cần kiểm monotonic intervals, overlap, tie và business rule trước khi materialize SCD history. Tên `clean_versions` ở đây mô tả **điều kiện cần của thuật toán**, không phải bằng chứng mọi key trong `dq_win_ranked` đã sạch.

## 17. As-of/time travel: representative thay đổi theo mốc kiểm

### 17.1. Source revision cao nhất không phải lúc nào cũng hiệu lực

Ở `2026-12-10T12:00:00Z`:

```text
A/O-106 V1 effective 09 Dec noon -> eligible
A/O-106 V2 effective 11 Dec midnight -> future-effective
Representative as-of 10 Dec noon: row 13 (V1)
```

Nếu đánh giá snapshot mới `2026-12-11T12:00:00Z`, với cùng source records và đã xác minh các revision, row14 có thể trở thành representative V2. **Không sửa ngược report đã chốt ngày 10 để luôn dùng phiên mới nhất** trừ khi hợp đồng yêu cầu restatement có version.

### 17.2. Event time, effective time, ingestion time và processing time

| Trường | Ý nghĩa | Có nên làm thứ tự mặc định? |
| --- | --- | --- |
| `source_event_at` | Khi sự kiện nguồn xảy ra | Hữu ích trong cùng nguồn nếu semantics rõ |
| `effective_at` | Khi trạng thái business bắt đầu có hiệu lực | Cốt lõi cho as-of current-state |
| `ingested_at` | Khi pipeline ghi event | Không thay thế source order |
| `evaluation_as_of` | Mốc chốt quan sát | Phải pin cho replay/historical result |
| `published_at` | Khi bản đại diện được công bố | Không làm nguồn event tự mới hơn |

Một source event có thể đến muộn, có `event_at` cũ nhưng `ingested_at` mới. Với hệ tài chính, bảo hiểm hoặc báo cáo snapshot, có thể có **bitemporal semantics** (event/effective vs ingestion/known-at) và chính sách restatement. Không dùng một `MAX(timestamp)` duy nhất cho mọi câu hỏi.

### 17.3. Late arrival khác future-effective

`FUTURE_EFFECTIVE` là event đã được thấy nhưng business validity ở tương lai. `LATE_ARRIVAL` là event có business event time cũ nhưng ingestion muộn hơn kỳ vọng. Một event có thể vừa “late” so SLA, vừa hợp lệ cho một restatement. Cần lưu:

```text
event time
received/committed time
effective time
watermark/finalization cutoff
evaluation as-of
restatement policy and version
```

Nếu report đã **FINAL** và event đến muộn, bản corrected có thể khác bản cũ nhưng phải đánh giá timeliness breach, consumers và versions riêng; không lặng lẽ overwrite một báo cáo đã gửi.

### 17.4. Thiếu historical snapshot ⇒ không tái lập được

Nếu source raw được cập nhật in-place hoặc một source event bị thay payload mà không có version, chạy lại cùng SQL ngày 11 có thể cho kết quả khác ngày 10. **Đừng tuyên historical query reproducible** chỉ vì có `WHERE effective_at<=:as_of`. Cần immutable raw snapshot, policy/normalizer version, source event lineage và expected manifest.

## 18. DISTINCT ON và ROW_NUMBER: chọn cú pháp theo bằng chứng

PostgreSQL hỗ trợ:

```sql
SELECT DISTINCT ON (
    tenant_id,canonical_order_id
)
    tenant_id,canonical_order_id,
    row_id,operation,amount_cents
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
ORDER BY
    tenant_id,canonical_order_id,
    source_priority ASC,
    source_revision DESC,
    effective_at DESC,
    source_event_at DESC,
    ingested_at ASC,
    row_id ASC;
```

### 18.1. Khi nào DISTINCT ON phù hợp?

`DISTINCT ON` trả **hàng đầu tiên trong mỗi nhóm theo `ORDER BY`** và có thể gọn/hiệu quả nếu query/index thuận lợi. Nhưng:

- Các cột nhóm trong `DISTINCT ON` phải tương thích với phần đầu `ORDER BY` theo quy tắc PostgreSQL.
- Nếu không có thứ tự đủ phân định, “first row” **không xác định chắc chắn**.
- Nó cũng không phát hiện same-revision conflict nếu chỉ lấy dòng đầu.
- Cú pháp là **đặc thù PostgreSQL**, không portable như `ROW_NUMBER` trong các DB hỗ trợ window chuẩn.

### 18.2. Đừng dùng hai câu SQL tương đương về số rows để chứng minh kết quả đúng

Nếu cả `DISTINCT ON` và `ROW_NUMBER=1` cho 10 rows, đó mới là **số lượng nhóm**. Phải so **row IDs theo chính sách**, **same-tier variants**, **invalid/future statuses**, **manifest coverage** và release gate. Hai thuật toán cùng sai theo một `ORDER BY` vẫn có thể trả một tập 10 hàng giống nhau.

### 18.3. Trong trường hợp nào dùng ROW_NUMBER tốt hơn?

`ROW_NUMBER` linh hoạt hơn khi:

- Cần `rn=1` đồng thời giữ `rn=2,3,...` để audit.
- Cần `DENSE_RANK`/`COUNT OVER`/`LAG` cùng một window pipeline.
- Cần portable SQL hoặc multi-stage scoring/group verdicts.
- Cần đánh giá **tie trước final selection**.

Để tối ưu, hãy kiểm `EXPLAIN (ANALYZE,BUFFERS)` có thẩm quyền; không khẳng định hàm nào luôn nhanh hơn mà không benchmark trên workload thực.

## 19. Chọn representative để xem, để sửa và để công bố: ba workflow

### 19.1. Điều tra lỗi: exemplar có thể tùy ý nhưng phải ghi rõ

Một triage dashboard có thể lấy một `row_id` làm ví dụ, chẳng hạn thấp nhất:

```sql
SELECT
    tenant_id,canonical_order_id,
    MIN(row_id) AS example_row_id,
    COUNT(*) AS emission_n
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY tenant_id,canonical_order_id
HAVING COUNT(*)>1;
```

`MIN(row_id)` ở đây chỉ là **exemplar để hiển thị**, không được đặt tên cột `correct_row_id` hay `business_truth`. Nó có thể là bản cũ/phiên sai hoặc record từ nguồn ít thẩm quyền. Cần cung cấp full evidence/ref cho các rows khác khi triage.

### 19.2. Sửa lỗi: phát hiện cùng-key conflict và yêu cầu oracle

Với O-102/O-105, việc sửa có thể cần:

- Xác nhận nguồn ERP đã phát bao nhiêu sự kiện ở một revision và có vi phạm event contract không.
- Đối chiếu ledger/authoritative reference hoặc source correction mới có version.
- Giữ hai amounts như evidence, ghi status `WITHHELD_CONFLICT`.
- Chỉ áp winner khi có một **approved correction rule/version + source evidence**; không dùng `MAX(amount)` tự động.
- Regenerate downstream current-state/reports theo input snapshot được pin và QA.

### 19.3. Công bố: cần tách candidate và approved source

Một workflow nên có các trạng thái:

```text
RAW_CAPTURED
INPUT_EVALUATED
RANKED_CANDIDATE
TOP_TIER_CONSISTENCY_CHECKED
WITHHELD_CONFLICT / INVALID / FUTURE_EFFECTIVE
BUSINESS_APPROVED
PUBLISHED_VERSIONED
CONSUMER_ACKNOWLEDGED (nếu yêu cầu)
```

**Không dùng một cờ `is_latest=true` làm đại diện cho tất cả trạng thái này.** Nó che việc một record chỉ mới được rank, chưa có oracle/approval và thậm chí có thể đã bị DELETE.

## 20. “Bản ghi đầy đủ nhất” là một chính sách khác

Trong một dataset hồ sơ khách hàng, ta có thể muốn giữ bản có nhiều trường hợp lệ nhất. Ví dụ:

```sql
SELECT
    record_id,tenant_id,customer_key,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,customer_key
        ORDER BY
            (
                CASE WHEN email_valid THEN 1 ELSE 0 END
              + CASE WHEN phone_valid THEN 1 ELSE 0 END
              + CASE WHEN address_valid THEN 1 ELSE 0 END
            ) DESC,
            source_priority ASC,
            source_event_at DESC,
            record_id ASC
    ) AS rn
FROM validated_customer_records;
```

**Đây là mẫu cú pháp với bảng giả định**, không phải lời khuyên chọn “càng nhiều field càng đúng”. Ba cờ `*_valid` phải đến từ quy tắc DQ có thẩm quyền; việc email không rỗng không chứng minh email chính xác, và address_valid có thể kém quan trọng hơn identity verified. Với dữ liệu cần accuracy cao, **source trust và verified identity** thường là gate bắt buộc, không chỉ là một thành phần score.

### 20.1. Tie về completeness không được giải quyết bằng ID tùy ý

Hai hồ sơ đều có 3/3 trường non-null nhưng một có email của người khác. Chọn ID nhỏ hơn cho ổn định sẽ không làm dữ liệu đúng. Cần **field-level authority**, conflicts và review. Có thể trả `NEEDS_REVIEW` thay vì ép một winner.

### 20.2. Đừng tự tổng hợp một hàng “Frankenstein”

```sql
-- ANTI-PATTERN: các cột có thể đến từ nhiều rows,
-- tạo bản ghi chưa từng tồn tại.
SELECT
    tenant_id,customer_key,
    MAX(email) AS email,
    MAX(phone) AS phone,
    MAX(address) AS address
FROM validated_customer_records
GROUP BY tenant_id,customer_key;
```

Nếu muốn **survivorship per-field**, phải có policy rõ cho mỗi thuộc tính, source lineage và correlation constraints. Khi đó đầu ra là **một composite resolved record** với field provenance, **không gọi là “chọn một bản ghi đại diện nguyên bản”**.

### 20.3. Những trường hợp cần giữ nhiều bản ghi

Một đơn hàng có nhiều shipment lines là quan hệ **one-to-many hợp lệ**; gộp lại bằng `ROW_NUMBER PARTITION BY order_id` sẽ làm mất shipments. Nếu muốn một hàng/order để tính revenue, hãy **aggregate shipment facts đúng grain rồi join order**; không chọn ngẫu nhiên một shipment đại diện và nhân/trừ tiền.

## 21. Kết quả đại diện là một projection có phiên bản

### 21.1. Lưu đủ lineage để replay lựa chọn

Một approved current row nên có:

```text
publication_version
evaluation_run_id
source snapshot/manifest version
tenant + canonical business key
representative raw row ID
source system + source revision + source event ID
source_event_at / effective_at / evaluation_as_of
canonicalization policy version
source priority policy version
top-tier content conflict finding state
quality rule set/build/reference version
business approval ref + time
source file/object/version/offset evidence
```

Nếu chỉ giữ `amount_cents` và xóa `source_revision`/`row_id`, việc giải thích sau này vì sao hai report versions khác nhau gần như không thể tái lập.

### 21.2. Không lẫn source event ID và emission row ID

O-100 có hai emissions 1 và 2, nhưng **cùng `source_event_id=E100`**. Hai row IDs không đồng nghĩa **hai business events**. Ngược lại O-108 có hai source_event_ids E108A/E108B nhưng cùng canonical value và content marker; không được gọi là retry cùng event nếu nguồn không chứng minh.

### 21.3. Publication version và as-of không thay thế nhau

Hai lần publish cùng as-of có thể khác nhau do:

- Source snapshot được sửa/corrected sau xác minh.
- Normalization policy từ `trim-v1` sang `trim-v2` được phê duyệt.
- Authority mapping hoặc critical rule được sửa.
- Một conflicting pair được business adjudicate.

Nên có `publication_version` bất biến, `supersedes`, diff audit và consumer notification khi cần. Không overwrite một PDF/dashboard/report đã gửi rồi tuyên “chưa từng sai”.

## 22. Hiệu năng: WindowAgg và sắp xếp trên tập lớn

### 22.1. Chi phí cơ bản của WINDOW

Để `ROW_NUMBER() PARTITION BY tenant,key ORDER BY priority,version,time`, engine thường cần input được sắp theo các cột phân nhóm/thứ tự (qua sort hoặc index path phù hợp). Với \(N\) rows, comparison sort thường được mô hình hóa gần \(O(N\log N)\); nếu input đã có thứ tự phù hợp hoặc partition pruning tốt, có thể giảm thêm công việc. Chi phí thật phụ thuộc:

- Số rows, distinct keys và **max group size**.
- Chiều rộng khóa, collation, NULL fractions và canonicalization function.
- Memory/sort spill/temp I/O.
- Parallelism, network redistribution nếu hệ phân tán.
- Index/selectivity, cache, concurrent writes và VACUUM.
- Số lớp window với **những `ORDER BY` khác nhau**, có thể phải sort thêm.

**Không đo tốc độ chỉ bằng dòng trả ra:** Một query trả 10 rows có thể đã quét/sort 100 triệu rows; đầu ra nhỏ không nghĩa chi phí nhỏ.

### 22.2. Kiểm execution plan đã được phê duyệt

```sql
EXPLAIN (ANALYZE,BUFFERS,VERBOSE)
SELECT
    tenant_id,canonical_order_id,
    row_id,rn,precedence_tier
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND rn=1;
```

Với 19 rows fixture, PostgreSQL có thể chọn **Seq Scan + Sort + WindowAgg** và chạy rất nhanh; không tạo “benchmark” từ ví dụ nhỏ. Trong production, `EXPLAIN ANALYZE` **thực sự chạy truy vấn** và có thể gây I/O; phải đo ở môi trường/chi phí được duyệt.

Các trường plan hữu ích:

| Trường/node | Câu hỏi |
| --- | --- |
| `Seq Scan` / `Index Scan` | Đọc bao nhiêu rows/partitions? |
| `Sort` / `Incremental Sort` | Có sort nhiều keys hoặc spill xuống disk? |
| `WindowAgg` | Window đã xử lý bao nhiêu rows? |
| `actual vs estimated rows` | Statistics/cardinality có sai đáng kể? |
| `Buffers read/hit` | Cache hay storage là bottleneck? |
| `temp read/written` | Sort spill, memory pressure |
| `Rows Removed by Filter` | Lọc quá muộn hay sớm có đúng semantics? |
| `Execution Time` | Độ trễ trên điều kiện thử nghiệm cụ thể |

### 22.3. Index hợp với access pattern, không phải một phép màu

```sql
CREATE INDEX dq_win_raw_batch_key_idx
ON dq_win_raw_emissions (
    batch_id,tenant_id,
    (BTRIM(raw_order_id)),
    source_system,
    source_revision DESC,
    effective_at DESC,
    source_event_at DESC,
    ingested_at ASC,
    row_id ASC
);

CREATE INDEX dq_win_raw_event_identity_idx
ON dq_win_raw_emissions (
    batch_id,tenant_id,
    source_system,source_event_id
);
```

Chỉ tạo index nếu workload thực có lợi; index tăng **write amplification, storage, WAL/bloat và vacuum cost**. `source_priority` nằm ở bảng policy join nên index trên raw `source_system` **không tự sắp được theo priority rank**; planner có thể vẫn sort sau join. Nếu materialize priority/canonical fields để tối ưu, cần pin **policy version** và reprocess khi policy đổi, không để một giá trị cached lỗi thời làm chọn sai source.

### 22.4. Lọc trước ranking nhưng giữ coverage audit

Lọc `batch_id`, tenant, cutoff và validity **trước** window có thể giảm input. Tuy nhiên:

- Phải còn **audit của rows bị loại** và expected source manifest.
- Không lọc `operation='UPSERT'` trước rank vì sẽ làm mất DELETE tombstone.
- Không lọc `source_system='ERP'` nếu có key chỉ tồn tại PARTNER và hợp đồng cho phép fallback.
- Không lọc `amount_cents IS NOT NULL` trước chọn current vì DELETE hợp lệ có NULL amount.
- Không loại records same-version conflicting bằng `DISTINCT` trước tính content variants.

Nhanh hơn nhờ **bỏ hẳn dữ liệu lỗi** không phải một cải tiến được chấp nhận.

## 23. Window trên streaming, phân vùng và CDC

### 23.1. Không phải mỗi microbatch đều chứa toàn bộ lịch sử

Nếu hôm nay microbatch chỉ có ERP V1 của O-101 còn V2 đã nằm ở batch trước, chạy `ROW_NUMBER` trên **microbatch hiện tại** có thể chọn V1 làm current, **hạ phiên**. Cần:

```text
incoming new source events
+ authoritative active/history state by full logical key
+ watermark/replay horizon/version contract
-> compare and update current candidate atomically
```

Với CDC, một key có thể đi qua nhiều partitions hoặc source versions. **Batch-local uniqueness không chứng minh global current-state correctness**.

### 23.2. Partitioning và global winner

Nếu physical partition theo `ingested_day`, cùng key O-101 có V1 ở 08/12 và V2 ở 09/12. Mỗi partition tự chọn `rn=1` vẫn cho **hai đại diện**, không phải một current row. Cần **global merge by logical key** hoặc current key registry có atomicity.

Mặt khác, nếu partition theo `tenant+hash(canonical_order)`, cùng key có thể được co-locate để rank, nhưng tenant hot keys và rebalancing có thể tạo skew. **Partition key phải phục vụ correctness scope** chứ không chỉ data distribution.

### 23.3. Tombstone, rollback và out-of-order delivery

Nếu O-104 V2 DELETE đến trước V1 UPSERT do network:

```text
arrival first:  V2 DELETE
arrival second: V1 UPSERT
```

Không dùng `last-write-wins by ingested_at` vì nó hồi sinh order sau DELETE. Chọn theo **source revision/effective policy**; V1 là stale event. Nếu source revision không monotonic hoặc mất source snapshot, cần reject/withhold chứ không tự áp arrival order.

### 23.4. Checkpoint và idempotency

```text
read source event
 -> validate envelope + canonicalize
 -> compare source revision/authority and tie/conflict policy
 -> update current state / append audit findings / outbox
 -> durable commit
 -> checkpoint/ack source progress
```

Nếu ack source trước durable sink, crash có thể **mất record**. Nếu sink commit trước ack nhưng không idempotent, retry tạo **duplicate rows/notifications**. Cần transactional coordination, compare-and-swap/unique keys và idempotency ledger có version, không chỉ tin broker quảng cáo exactly-once.

### 23.5. State TTL và retention

Không để key state hết hạn sau 7 ngày khi nguồn cho phép backfill/replay 90 ngày mà vẫn tuyên **global uniqueness/currentness**. Nhưng giữ raw PII vô hạn cũng có rủi ro retention; nên tách **minimal non-sensitive key-state/evidence** với raw payload và định nghĩa theo governance policy. Khi không có đủ lịch sử, công bố **HISTORY_SCOPE_UNVERIFIED**, không giả PASS.

## 24. Một source correction khác với một technical tie-break

Khi O-102 ERP V1 có amounts 20.000/22.000:

- Nếu producer xác nhận phát nhầm E102B, ghi correction event/version có bằng chứng hoặc event invalidation theo policy; sau đó re-evaluate.
- Nếu accounting ledger cho biết E102B là giá trị đúng, vẫn phải xác định **vì sao revision không đổi**; một source data contract có thể đã bị vi phạm.
- Nếu không có oracle, giữ **WITHHELD_CONFLICT**. Không dùng timestamp muộn hơn làm bằng chứng accuracy.
- Nếu đã xuất bản sai trước đó, correction có thể cần **report restatement, audit và consumer notification**.

Một `ROW_NUMBER=1` ổn định bằng row_id thấp nhất **không thay quy trình source correction**. Quyền lựa chọn bản đại diện nằm ở **quy tắc nghiệp vụ và nguồn có thẩm quyền**, không phải ở một tính chất tiện lợi của SQL.

## 25. Java 17: đối chiếu quy tắc chọn đại diện độc lập với SQL

Ví dụ dưới dùng **JDK 17 thuần**, không cần JDBC hoặc thư viện ngoài. Nó xây lại fixture **19 emissions** để:

- Dùng đồng hồ `Instant` cố định thay vì `Instant.now()`.
- Kiểm valid event timestamp, as-of, source authority và canonicalization.
- Nhóm bằng **`(tenant,canonical_order_id)`**.
- Xếp cùng thứ tự **source priority → revision → effective time → event time → ingestion time → row ID**.
- **Kiểm mọi top-tier content signatures** trước khi chấp nhận một winner kỹ thuật.
- Trả riêng `PROPOSED_ACTIVE`, `DELETE_TOMBSTONE` và `WITHHELD_CONFLICT`.
- Đối soát tập khóa với **manifest độc lập**, không lấy observed data làm expected.
- Assert số lượng rows, trạng thái và các row IDs theo đúng fixture SQL.

Đây là **mô hình kiểm logic**, không đọc/xóa dữ liệu hay phát hành bất kỳ current table nào; các dấu thời gian và mức authority được khai báo tổng hợp.

### 25.1. Mã Java hoàn chỉnh

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RepresentativeWindowPolicyDemo {
    enum Op { UPSERT, DELETE }

    enum InputState {
        ELIGIBLE,
        INVALID_KEY,
        INVALID_EVENT_TIME,
        UNKNOWN_SOURCE_AUTHORITY,
        AFTER_EVALUATION_SNAPSHOT,
        FUTURE_EFFECTIVE
    }

    enum Decision {
        PROPOSED_ACTIVE,
        DELETE_TOMBSTONE,
        WITHHELD_CONFLICT
    }

    record Emission(
        int rowId,
        String tenant,
        String rawOrderId,
        String sourceSystem,
        int sourceRevision,
        String sourceEventId,
        Instant sourceEventAt,
        Instant effectiveAt,
        Instant ingestedAt,
        Op operation,
        Long amountCents,
        String payloadMarker
    ) {}

    record LogicalKey(
        String tenant,
        String canonicalOrderId
    ) {}

    record BusinessSignature(
        Op operation,
        Long amountCents,
        String payloadMarker
    ) {}

    record DecisionLine(
        LogicalKey key,
        int proposedRowId,
        int eligibleEmissions,
        int topTierEmissions,
        int topBusinessContentVariants,
        int topRawKeySpellings,
        Decision decision
    ) {}

    record Summary(
        int captured,
        int eligible,
        int invalidEventTime,
        int futureEffective,
        int logicalKeys,
        int duplicateGroups,
        int extraEmissions,
        int topTierTotal,
        int proposedActive,
        int tombstones,
        int withheldConflicts,
        boolean expectedKeysMatch
    ) {}

    static Instant ts(String raw) {
        return raw==null ? null : Instant.parse(raw);
    }

    static Emission e(
        int id,String tenant,String rawOrder,
        String source,int revision,String eventId,
        String eventAt,String effectiveAt,String ingestedAt,
        Op op,Long amount,String marker
    ) {
        return new Emission(
            id,tenant,rawOrder,source,revision,eventId,
            ts(eventAt),ts(effectiveAt),ts(ingestedAt),
            op,amount,marker
        );
    }

    static List<Emission> fixture() {
        return List.of(
            e(1,"TENANT-A","O-100","ERP",1,"E100",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:01:00Z",
                Op.UPSERT,10000L,"P-100-10K"),
            e(2,"TENANT-A","O-100","ERP",1,"E100",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:11:00Z",
                Op.UPSERT,10000L,"P-100-10K"),
            e(3,"TENANT-A","O-101","ERP",1,"E101V1",
                "2026-12-08T09:00:00Z",
                "2026-12-08T09:00:00Z",
                "2026-12-08T09:01:00Z",
                Op.UPSERT,12000L,"P-101-V1"),
            e(4,"TENANT-A","O-101","ERP",2,"E101V2",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:01:00Z",
                Op.UPSERT,12500L,"P-101-V2"),
            e(5,"TENANT-A","O-102","ERP",1,"E102A",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:01:00Z",
                Op.UPSERT,20000L,"P-102-A"),
            e(6,"TENANT-A","O-102","ERP",1,"E102B",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:01:00Z",
                Op.UPSERT,22000L,"P-102-B"),
            e(7,"TENANT-A","O-103","PARTNER",5,
                "E103PARTNER",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:01:00Z",
                Op.UPSERT,30000L,"P-103-PARTNER"),
            e(8,"TENANT-A","O-103","ERP",4,
                "E103ERP",
                "2026-12-09T07:00:00Z",
                "2026-12-09T07:00:00Z",
                "2026-12-09T07:01:00Z",
                Op.UPSERT,31000L,"P-103-ERP"),
            e(9,"TENANT-A","O-104","ERP",1,
                "E104V1",
                "2026-12-08T07:00:00Z",
                "2026-12-08T07:00:00Z",
                "2026-12-08T07:01:00Z",
                Op.UPSERT,40000L,"P-104-V1"),
            e(10,"TENANT-A","O-104","ERP",2,
                "E104V2DELETE",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:01:00Z",
                Op.DELETE,null,"P-104-TOMBSTONE"),
            e(11,"TENANT-A","O-105","ERP",3,
                "E105A",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:01:00Z",
                Op.UPSERT,50000L,"P-105-A"),
            e(12,"TENANT-A","O-105","ERP",3,
                "E105B",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:02:00Z",
                Op.UPSERT,55000L,"P-105-B"),
            e(13,"TENANT-A","O-106","ERP",1,
                "E106V1",
                "2026-12-09T12:00:00Z",
                "2026-12-09T12:00:00Z",
                "2026-12-09T12:01:00Z",
                Op.UPSERT,60000L,"P-106-V1"),
            e(14,"TENANT-A","O-106","ERP",2,
                "E106V2",
                "2026-12-10T10:00:00Z",
                "2026-12-11T00:00:00Z",
                "2026-12-10T10:01:00Z",
                Op.UPSERT,62000L,"P-106-V2"),
            e(15,"TENANT-B","O-100","ERP",1,
                "E-B100",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:01:00Z",
                Op.UPSERT,7000L,"P-B100"),
            e(16,"TENANT-A","O-107","ERP",1,
                "E107BAD",
                null,
                "2026-12-09T15:00:00Z",
                "2026-12-09T15:01:00Z",
                Op.UPSERT,8000L,"P-107-V1"),
            e(17,"TENANT-A","O-107","ERP",1,
                "E107GOOD",
                "2026-12-09T15:00:00Z",
                "2026-12-09T15:00:00Z",
                "2026-12-09T15:02:00Z",
                Op.UPSERT,8000L,"P-107-V1"),
            e(18,"TENANT-A","O-108","ERP",1,
                "E108A",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:01:00Z",
                Op.UPSERT,9000L,"P-108-V1"),
            e(19,"TENANT-A"," O-108 ","ERP",1,
                "E108B",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:02:00Z",
                Op.UPSERT,9000L,"P-108-V1")
        );
    }

    static final Map<String,Integer> SOURCE_PRIORITY =
        Map.of("ERP",1,"PARTNER",2);

    static String canonicalOrder(String raw) {
        if (raw==null) return null;
        // Same fixture semantics as PostgreSQL
        // BTRIM(raw): strip ASCII space at both ends.
        int left=0;
        int right=raw.length();
        while (left<right && raw.charAt(left)==' ') {
            left++;
        }
        while (right>left
                && raw.charAt(right-1)==' ') {
            right--;
        }
        if (left==right) return null;
        return raw.substring(left,right);
    }

    static InputState classify(
        Emission e,Instant asOf
    ) {
        if (canonicalOrder(e.rawOrderId())==null) {
            return InputState.INVALID_KEY;
        }
        if (e.sourceEventAt()==null) {
            return InputState.INVALID_EVENT_TIME;
        }
        if (!SOURCE_PRIORITY.containsKey(e.sourceSystem())) {
            return InputState.UNKNOWN_SOURCE_AUTHORITY;
        }
        if (e.sourceEventAt().isAfter(asOf)
                || e.ingestedAt().isAfter(asOf)) {
            return InputState.AFTER_EVALUATION_SNAPSHOT;
        }
        if (e.effectiveAt().isAfter(asOf)) {
            return InputState.FUTURE_EFFECTIVE;
        }
        return InputState.ELIGIBLE;
    }

    static final Comparator<Emission> REPRESENTATIVE_ORDER =
        Comparator
            .comparingInt(
                (Emission e) -> SOURCE_PRIORITY.get(
                    e.sourceSystem()
                )
            )
            .thenComparing(
                Comparator.comparingInt(
                    Emission::sourceRevision
                ).reversed()
            )
            .thenComparing(
                Emission::effectiveAt,
                Comparator.reverseOrder()
            )
            .thenComparing(
                Emission::sourceEventAt,
                Comparator.reverseOrder()
            )
            .thenComparing(Emission::ingestedAt)
            .thenComparingInt(Emission::rowId);

    static Set<LogicalKey> expectedManifest() {
        // Independent synthetic manifest: never
        // derive expected keys from observed rows.
        return Set.of(
            new LogicalKey("TENANT-A","O-100"),
            new LogicalKey("TENANT-A","O-101"),
            new LogicalKey("TENANT-A","O-102"),
            new LogicalKey("TENANT-A","O-103"),
            new LogicalKey("TENANT-A","O-104"),
            new LogicalKey("TENANT-A","O-105"),
            new LogicalKey("TENANT-A","O-106"),
            new LogicalKey("TENANT-A","O-107"),
            new LogicalKey("TENANT-A","O-108"),
            new LogicalKey("TENANT-B","O-100")
        );
    }

    static void check(
        String label,boolean condition
    ) {
        if (!condition) {
            throw new AssertionError(
                "Failed assertion: " + label
            );
        }
    }

    static void equal(
        String label,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + " actual=" + actual
            );
        }
    }

    static Summary evaluate(
        List<Emission> rows,
        Instant asOf,
        Set<LogicalKey> expected
    ) {
        Map<InputState,Integer> inputCounts =
            new EnumMap<>(InputState.class);
        Map<LogicalKey,List<Emission>> groups =
            new HashMap<>();

        for (Emission row : rows) {
            InputState state=classify(row,asOf);
            inputCounts.merge(state,1,Integer::sum);
            if (state!=InputState.ELIGIBLE) {
                System.out.printf(
                    "row=%d input=%s%n",row.rowId(),state
                );
                continue;
            }
            LogicalKey key=new LogicalKey(
                row.tenant(),
                canonicalOrder(row.rawOrderId())
            );
            groups.computeIfAbsent(
                key,k -> new ArrayList<>()
            ).add(row);
        }

        int duplicateGroups=0;
        int extraEmissions=0;
        int topTierTotal=0;
        Map<Decision,Integer> decisions =
            new EnumMap<>(Decision.class);
        List<DecisionLine> results=new ArrayList<>();

        for (var group : groups.entrySet()) {
            List<Emission> ordered =
                new ArrayList<>(group.getValue());
            ordered.sort(REPRESENTATIVE_ORDER);
            Emission chosen=ordered.get(0);

            if (ordered.size()>1) {
                duplicateGroups++;
                extraEmissions+=ordered.size()-1;
            }

            int winningAuthority=SOURCE_PRIORITY.get(
                chosen.sourceSystem()
            );
            int winningRevision=chosen.sourceRevision();
            List<Emission> topTier=new ArrayList<>();
            for (Emission row : ordered) {
                if (SOURCE_PRIORITY.get(
                        row.sourceSystem()
                    )==winningAuthority
                    && row.sourceRevision()==winningRevision) {
                    topTier.add(row);
                }
            }
            topTierTotal+=topTier.size();

            Set<BusinessSignature> signatures =
                new HashSet<>();
            Set<String> rawSpellings = new HashSet<>();
            for (Emission row : topTier) {
                signatures.add(new BusinessSignature(
                    row.operation(),row.amountCents(),
                    row.payloadMarker()
                ));
                rawSpellings.add(row.rawOrderId());
            }

            Decision decision =
                signatures.size()!=1
                ? Decision.WITHHELD_CONFLICT
                : chosen.operation()==Op.DELETE
                    ? Decision.DELETE_TOMBSTONE
                    : Decision.PROPOSED_ACTIVE;

            decisions.merge(decision,1,Integer::sum);
            results.add(new DecisionLine(
                group.getKey(),chosen.rowId(),
                ordered.size(),topTier.size(),
                signatures.size(),rawSpellings.size(),
                decision
            ));
        }

        results.sort(
            Comparator
                .comparing(
                    (DecisionLine r) -> r.key().tenant()
                )
                .thenComparing(
                    r -> r.key().canonicalOrderId()
                )
        );
        Map<LogicalKey,Integer> expectedRows =
            Map.ofEntries(
                Map.entry(
                    new LogicalKey("TENANT-A","O-100"),1
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-101"),4
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-102"),6
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-103"),8
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-104"),10
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-105"),11
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-106"),13
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-107"),17
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-108"),18
                ),
                Map.entry(
                    new LogicalKey("TENANT-B","O-100"),15
                )
            );

        for (DecisionLine line : results) {
            equal(
                "chosen representative " + line.key(),
                line.proposedRowId(),expectedRows.get(
                    line.key()
                )
            );
            System.out.printf(
                "%s/%s proposed_row=%d emissions=%d "
                    + "top_tier=%d signatures=%d "
                    + "raw_spellings=%d decision=%s%n",
                line.key().tenant(),
                line.key().canonicalOrderId(),
                line.proposedRowId(),
                line.eligibleEmissions(),
                line.topTierEmissions(),
                line.topBusinessContentVariants(),
                line.topRawKeySpellings(),
                line.decision()
            );
        }
        check(
            "tenants and manifest coverage",
            groups.keySet().equals(expected)
        );

        int eligible=inputCounts.getOrDefault(
            InputState.ELIGIBLE,0
        );
        return new Summary(
            rows.size(),
            eligible,
            inputCounts.getOrDefault(
                InputState.INVALID_EVENT_TIME,0
            ),
            inputCounts.getOrDefault(
                InputState.FUTURE_EFFECTIVE,0
            ),
            groups.size(),duplicateGroups,extraEmissions,
            topTierTotal,
            decisions.getOrDefault(
                Decision.PROPOSED_ACTIVE,0
            ),
            decisions.getOrDefault(
                Decision.DELETE_TOMBSTONE,0
            ),
            decisions.getOrDefault(
                Decision.WITHHELD_CONFLICT,0
            ),
            groups.keySet().equals(expected)
        );
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T12:00:00Z"
        );
        Summary s=evaluate(
            fixture(),asOf,expectedManifest()
        );
        equal("captured",s.captured(),19);
        equal("eligible",s.eligible(),17);
        equal("invalid event time",s.invalidEventTime(),1);
        equal("future-effective",s.futureEffective(),1);
        equal("logical keys",s.logicalKeys(),10);
        equal("duplicate groups",s.duplicateGroups(),7);
        equal("extra emissions",s.extraEmissions(),7);
        equal("top-tier emissions",s.topTierTotal(),14);
        equal("proposed active",s.proposedActive(),7);
        equal("tombstones",s.tombstones(),1);
        equal("conflicts",s.withheldConflicts(),2);
        check("expected set",s.expectedKeysMatch());

        System.out.printf(
            "TOTAL captured=%d eligible=%d invalid_time=%d "
                + "future=%d keys=%d dup_groups=%d extras=%d "
                + "top_tier_rows=%d proposed=%d tombstone=%d "
                + "conflict=%d manifest_match=%s%n",
            s.captured(),s.eligible(),s.invalidEventTime(),
            s.futureEffective(),s.logicalKeys(),
            s.duplicateGroups(),s.extraEmissions(),
            s.topTierTotal(),s.proposedActive(),
            s.tombstones(),s.withheldConflicts(),
            s.expectedKeysMatch()
        );
    }
}
```

### 25.2. Kết quả kỳ vọng theo policy

```text
row=14 input=FUTURE_EFFECTIVE
row=16 input=INVALID_EVENT_TIME

TENANT-A/O-100 proposed_row=1  decision=PROPOSED_ACTIVE
TENANT-A/O-101 proposed_row=4  decision=PROPOSED_ACTIVE
TENANT-A/O-102 proposed_row=6  decision=WITHHELD_CONFLICT
TENANT-A/O-103 proposed_row=8  decision=PROPOSED_ACTIVE
TENANT-A/O-104 proposed_row=10 decision=DELETE_TOMBSTONE
TENANT-A/O-105 proposed_row=11 decision=WITHHELD_CONFLICT
TENANT-A/O-106 proposed_row=13 decision=PROPOSED_ACTIVE
TENANT-A/O-107 proposed_row=17 decision=PROPOSED_ACTIVE
TENANT-A/O-108 proposed_row=18 decision=PROPOSED_ACTIVE
TENANT-B/O-100 proposed_row=15 decision=PROPOSED_ACTIVE

TOTAL captured=19 eligible=17 invalid_time=1 future=1
      keys=10 dup_groups=7 extras=7 top_tier_rows=14
      proposed=7 tombstone=1 conflict=2 manifest_match=true
```

Chương trình in chi tiết **emissions/top-tier/signatures/raw spellings** trên mỗi dòng; bảng trên lược bớt các cột đó để dễ đọc. Thứ tự input errors sẽ theo `List` của fixture; thứ tự decision lines được sort theo tenant/key. Không đối chiếu bằng chuỗi output đã cắt bớt khi chạy thử.

### 25.3. Giới hạn của mã Java

- Có source-policy map và 19 items hardcoded; không kiểm chữ ký source/manifest hoặc nguồn ERP thật.
- `payloadMarker` chỉ là ký hiệu tổng hợp; không chứng minh nội dung bytes hay field-level identity.
- `Map<LogicalKey,List<Emission>>` giữ mọi data trong memory; **không phù hợp** nguyên trạng cho hàng trăm triệu emissions.
- Cùng `Instant` nhưng chưa thể hiện lịch nghiệp vụ/timezone/calendar nếu policy dùng effective business days.
- Không xử lý source policy có cùng priority, temporal authority intervals hoặc field-specific priorities.
- Chưa có external persistence, transaction, checkpoint, restore, outbox hay idempotent final sink.
- Chưa quyết định global batch release; demo chỉ kiểm **logic candidate**.
- Không thực thi các thao tác xóa, auto repair hay thay đổi báo cáo.

**Điểm cần học:** Có thể viết một bộ kiểm độc lập để đối chiếu **10 representative row IDs và 7/1/2 verdict counts** với SQL. Nhưng số liệu fixture **không phải kết quả chạy kiểm trên hệ production**; bước Content QA/kiểm thực thi và kiểm môi trường được thực hiện riêng theo quy trình.

## 26. Từ bảng nhỏ sang hàng trăm triệu dòng: cách chọn mà không mất kiểm soát

### 26.1. Full window scan là phương án tham chiếu, không phải lúc nào cũng chạy mỗi phút

Một current-state service nhận vài nghìn events mới mỗi phút nhưng có hàng trăm triệu rows lịch sử. Chạy lại `ROW_NUMBER` trên **toàn history** mỗi phút có thể rất tốn tài nguyên. Có hai hướng:

| Cách | Lợi ích | Điều kiện và rủi ro |
| --- | --- | --- |
| **Batch full snapshot window** | Reproduce, audit toàn source frame, đơn giản về semantics | Cần đủ data, sort/shuffle lớn và snapshots |
| **Incremental key-state candidate** | Chỉ xử lý keys vừa thay đổi | State phải đủ history/retractions, atomicity, as-of logic và audit |
| **Indexed per-key lookup** | Tốt cho số keys nhỏ cụ thể | Không thay toàn bộ completeness/duplicate audit |
| **Materialized approved current** | Read queries nhanh | Phải làm mới đúng version và không lẫn preview với approved |

Giải pháp thường kết hợp **incremental serving** với **periodic independent full/stratified verification**, theo policy và chi phí. Nếu việc kiểm critical yêu cầu exact full scope, **mẫu chỉ giúp đánh giá hiệu năng** chứ không thay verdict release-grade.

### 26.2. Khi một đơn hàng có hàng triệu retries

Một `ROW_NUMBER` phải xem toàn bộ nhóm dù chỉ cần một representative. Có thể preaggregate cùng source event ID **sau khi** kiểm content integrity:

```text
raw emissions per source event
    -> exact event-payload fingerprint comparison
    -> event duplicate count + evidence refs
    -> one event candidate only when all copies equivalent
    -> business-source version ranking
    -> conflict/version/cutoff gate
```

Nếu cùng event ID có hai payload khác nhau, không được collapse bằng `DISTINCT ON` trước khi ghi `EVENT_ID_CONTENT_CONFLICT`. Nếu preaggregate xóa nhóm sai, window chạy nhanh hơn nhưng **bằng chứng đã bị hủy**.

### 26.3. Local top-1 không đủ khi một logical key nằm nhiều worker

Trong distributed SQL/Spark-like engines:

```text
Partition P1: O-101 V1
Partition P2: O-101 V2

Local ROW_NUMBER=1 in each partition
  -> still two local winners

Global merge by (tenant,canonical_order)
  -> choose V2 under policy
  -> verify top-tier conflicts across all workers
```

**Partition pruning, salting, shuffle và top-N pushdown** chỉ hợp lệ nếu giữ được **global logical key semantics**. Một random salt có thể chia O-105 conflicting amounts sang hai buckets, khiến mỗi worker chỉ thấy một row và đều “PASS”. Cần final aggregation/merge theo original key.

### 26.4. Bounded evidence thay vì ARRAY_AGG khổng lồ

Với nhóm có 5 triệu emissions, dùng `ARRAY_AGG(row_id)` có thể làm out-of-memory. Giữ:

```text
logical key + source authority/version
exact total emission count
exact content variant count (or explicit unverified)
earliest/latest source/ingest timestamps
bounded sample row IDs
reference to immutable full error evidence
rule/model/policy/evaluation run versions
group completeness and audit state
```

**Không gọi số content variants là exact** nếu chỉ dùng approximate hash/count-distinct sketch; phải phân biệt kết quả exact và approximate. Nếu audit chưa hoàn tất, verdict **UNASSESSED**.

### 26.5. Batch-level consistency khi có nhiều consumer queries

Một query ranking trên snapshot A, query conflict trên snapshot B và publish trên snapshot C có thể **dùng ba tập rows khác nhau** nếu source liên tục ghi. Cần một **consistent snapshot/evaluation run** hoặc transactional materialization có version. Trong PostgreSQL, isolation/transaction snapshot, MVCC và materialized datasets có vai trò; **không suy tính nhất quán chỉ từ việc ba câu SQL chạy gần nhau**.

### 26.6. Materialize candidate audit có identity

Một hệ lớn có thể lưu:

```text
evaluation_run_id
tenant + canonical business key
proposed row ID
source authority rule version
top-tier content variants
input validity/manifest coverage state
decision state
evidence reference
evaluated_at and evaluator version
```

Sử dụng khóa nghiệp vụ như `(evaluation_run_id,tenant,canonical_order_id)` cho bảng decision giúp chống duplicate findings khi retry. Nhưng nếu cùng khóa có conflict, **không overwrite decision bằng lần xử lý sau thiếu evidence**; dùng versioned evaluation và terminal/approval state.

## 27. DQ metrics và monitor cho lựa chọn bản đại diện

### 27.1. Thống kê có grain và mẫu số rõ

| Metric | Đơn vị/mẫu số | Ý nghĩa |
| --- | --- | --- |
| `captured_emissions_n` | Raw delivery rows | Số lần nhận, gồm retry |
| `invalid_key_rows_n` | Raw rows | Thiếu/invalid business key |
| `invalid_event_time_rows_n` | Raw rows | Chưa có chứng cứ thời gian |
| `future_effective_rows_n` | Raw rows | Event có hiệu lực sau cutoff |
| `eligible_rank_rows_n` | Rows sau precheck | Tập đưa vào window |
| `logical_key_n` | Distinct tenant+canonical key | Mẫu số current logical groups |
| `multi_emission_group_n` | Distinct keys | Groups có >1 eligible emission |
| `extra_emission_n` | Eligible rows | Tổng `group_size−1` |
| `top_tier_content_conflict_n` | Distinct keys | Cùng tier business, content khác |
| `normalization_variant_group_n` | Distinct keys | Nhiều raw forms cùng canonical key |
| `retry_event_group_n` | Source event identities | Duplicate delivery cùng event ID |
| `proposed_active_key_n` | Logical keys | Candidate chưa phải published |
| `delete_tombstone_key_n` | Logical keys | Latest approved candidate là DELETE |
| `withheld_key_n` | Logical keys | Không thể chọn chính xác |
| `manifest_missing_key_n` | Expected key set | Thiếu key có thẩm quyền |
| `manifest_unexpected_key_n` | Actual key set | Key không dự kiến |
| `window_evaluation_coverage_pct` | Expected partitions/rules | Độ phủ đánh giá |
| `ranking_policy_version` | Policy dimension | Theo dõi drift và reproducibility |
| `query_p95_seconds` | Evaluation runs | Tail latency |
| `sort_spill_bytes_n` | Temp I/O | Tắc nghẽn memory/sort |
| `publication_approval_pending_n` | Candidate key set | Công việc governance chưa xong |

**Metric keys không được chứa PII, account numbers hoặc raw payload.** Nếu tenant groups nhỏ, dashboard cũng cần quyền và kiểm small-cell privacy. Record-level evidence giữ qua restricted refs.

### 27.2. Ví dụ tính tỷ lệ đúng mẫu số

Fixture có 17 rows đủ điều kiện, 7 extra emissions:

\[
\text{Extra-emission share}
=\frac{7}{17}\times100\%\approx41{,}18\%.
\]

Với 10 logical keys, có 2 top-tier conflicts:

\[
\text{Conflict-key share}
=\frac{2}{10}\times100\%=20\%.
\]

Đây là **hai metric khác đơn vị**. Không gọi “41,18% đơn hàng bị sai amount” hay “20% tiền bị sai”. Một current logical key có thể có nhiều emissions nhưng là retry hợp lệ; conflict keys là một **subset nguyên nhân cần xử lý**, không phải tổng thiệt hại tài chính.

### 27.3. Một ranking pipeline cần hơn nhãn PASS/FAIL

```text
PASS_EXACT_FULL_SCOPE
FAIL_CRITICAL_CONTENT_CONFLICT
FAIL_INVALID_EVENT_OR_KEY
UNASSESSED_EXPECTED_PARTITION_MISSING
UNASSESSED_POLICY_OR_REFERENCE_UNKNOWN
EVALUATION_ERROR
PROPOSED_NOT_YET_APPROVED
PUBLISHED_WITH_AUTHORIZED_EXCEPTION
```

Nếu 100 expected partitions chỉ có 99 partitions có dữ liệu, một query trên 99 partitions có thể `rn=1` cho mọi group mà vẫn **không chứng minh full global current-state**. Missing partition phải là **UNASSESSED/FAIL theo chính sách**, không được mặc định có 0 duplicates.

### 27.4. Monitor chính thuật toán quyết định

Nên theo dõi:

- Tỷ lệ `source_priority_policy` bị thiếu/mất authority.
- Số top-tier same revision conflicts theo nguồn/tenant/time.
- Số trường hợp `row_id` phải giải quyết tie nghiệp vụ; việc này có thể báo tăng source ambiguity.
- Số records bị loại do `NULL source_event_at` hoặc future cutoffs.
- Chênh lệch candidate row IDs khi chạy lại **cùng immutable snapshot + policy version**.
- Số business correction decisions đã approved nhưng current projection chưa rebuild.
- Số DELETE tombstones bị downstream làm “sống lại”.
- Last successful evaluation time và metrics collector freshness.

Một metric `0 conflicts` khi pipeline **ngừng chạy** không phải PASS. Có monitor **collector liveness** và coverage của rule/pipeline.

## 28. Runbook khi chọn đại diện sai

### 28.1. Bước 1 — xác định artifact và source versions

```text
incident_id
evaluation_run_id
source snapshot and manifest version
tenant + canonical logical key
policy/build/canonicalization versions
ranking SQL/query hash and parameter as-of
candidate representative row IDs
top-tier content audit and approval refs
published artifact versions and consumers
```

Không chỉ giữ một ảnh screenshot “O-103 amount khác hôm qua”. Cần xác định **bản đã công bố, thời điểm as-of, source revision và query version** để tái hiện chính xác.

### 28.2. Bước 2 — phân biệt nguyên nhân

| Dấu hiệu | Nhánh điều tra |
| --- | --- |
| Chọn TENANT-B cho TENANT-A | `PARTITION BY` sai namespace, isolation incident |
| Chọn PARTNER V5 thay ERP V4 | Source authority comparator sai |
| Chọn UPSERT V1 sau DELETE V2 | Tombstone bị lọc/rank sai |
| Chọn V2 O-106 tại cutoff 10/12 | Future-effective filter thiếu |
| Chọn O-105 row11 và công bố 50k | Same-tier conflict gate bị bypass |
| Chọn row16 với event time NULL | Validity gate hoặc NULL order sai |
| Chọn một shipment thay order | Grain join sai, không phải ranking bug đơn thuần |
| Khi rerun cùng snapshot, row ID khác | Nondeterministic ORDER BY / snapshot/version drift |
| Report revenue tăng nhưng row counts khớp | Fan-out hoặc amount fidelity, cần per-key reconciliation |

### 28.3. Bước 3 — cô lập và sửa có bằng chứng

1. Đặt bản published artifact bị nghi vấn vào `INVALID/RETRACTED` theo policy, chặn phát hành tiếp nếu critical.
2. Giữ raw evidence/manifest, source event IDs, conflicting values và approval versions theo retention.
3. Chạy lại precheck/group conflict ở **cùng snapshot/as-of** để xác nhận root cause.
4. Nếu authority rule sai, lấy business approval và publish policy version mới.
5. Nếu source same-version conflict, yêu cầu source correction/ledger adjudication, không lấy arbitrary winner.
6. Rebuild current projection **thành phiên bản mới**, không overwrite silently.
7. Đối soát exact key identity/content/DELETE semantics và DQ gates.
8. Regenerate reports/caches/derived data đã dùng winner sai; thông báo consumers theo mức độ ảnh hưởng.
9. Thêm regression test cho chính trường hợp đã xảy ra.

### 28.4. Bước 4 — xác nhận đã sửa đến downstream

Đừng đóng incident chỉ vì query SQL đã đổi:

```text
source policy/source correction approved
new candidate decision verified
new current-state publication version created
old version invalidated with audit
dependent reports/materializations rebuilt
recipient/cache invalidations checked
business effect evidence reviewed
remaining unknowns assigned owners
```

**Một winner đúng trong staging không tự sửa bản PDF/BI extract đã gửi**; cần lineage/version và các task remediation riêng.

## 29. Sai lầm thường gặp với window functions

| Anti-pattern | Tại sao sai | Cách sửa |
| --- | --- | --- |
| `PARTITION BY order_id` không có tenant | Có thể bỏ bản ghi tenant khác | Full namespace/logical key |
| `ORDER BY ingested_at DESC` cho mọi use case | Retry đến sau có thể thắng correction | Version/effective/source authority |
| Chỉ `ROW_NUMBER=1` rồi coi là đúng | Che conflicting values | Top-tier content audit + gate |
| `RANK=1` rồi tin mỗi group một dòng | Ties trả nhiều rows | Chọn candidate sau group audit |
| `DENSE_RANK` kèm row_id | Che business ties | Business precedence rank riêng |
| `MAX(version),MAX(amount)` | Hai giá trị có thể từ hai rows khác nhau | Chọn whole row + authoritative fields |
| `SUM(DISTINCT amount)` để chữa fan-out | Xóa các orders khác nhau cùng amount | Correct join grain/reconciliation |
| `SELECT DISTINCT` trên raw | Mất retry/content conflict evidence | Immutable emission ledger |
| Bỏ `DELETE` trước ranking | Hồi sinh bản đã xóa | Tombstone phải tham gia ranking |
| `COALESCE(event_time,'infinity')` | NULL có thể thắng mọi event | Explicit invalid/unknown |
| `NULLS LAST` thay validation | Một nhóm toàn NULL vẫn có rn=1 | Rule validity trước ranking |
| `LAST_VALUE` default frame | Trả last trong frame hiện tại | Explicit frame to unbounded following |
| `FIRST_VALUE` coi như chỉ một row | Vẫn nhiều rows, join có thể nhân data | `rn=1` hoặc distinct group đúng nghĩa |
| `QUALIFY` copy từ dialect khác | Không chạy PostgreSQL thuần | CTE/subquery |
| Lọc source ERP trước check authority fallback | Key chỉ có PARTNER sẽ mất | Apply policy per group, audit alternatives |
| So revision number xuyên source | Namespaces không chung | Source authority precedence |
| Chọn newest trước cutoff filter | Future version thắng historical | Precheck as-of trước ranking |
| Xóa row `rn>1` khỏi raw | Mất lịch sử/forensics | Projection/tombstone riêng |
| `INSERT final` từ candidates dù conflict | Publish giá trị sai | Critical release gate |
| Full window mỗi giây trên toàn history | Tốn I/O/sort | Incremental state + independent audit |
| Local top1 theo ingest partition | Hai winners cho một key toàn cục | Global merge/registry |
| Test chỉ số output rows | Counts có thể khớp khi key mất/trùng | Two-way manifest anti-joins |
| Bỏ NULL-key rows để query sạch | Không báo validity errors | Raw precheck count/failed state |
| Thay policy mà không pin version | Rerun không tái lập | Versioned policy/snapshot |
| Source_priority missing bị INNER JOIN làm mất | Tạo false coverage | LEFT JOIN + UNKNOWN state |
| Benchmark chỉ P95, bỏ coverage | Nhanh hơn vì skip partitions | Exact findings/coverage diff |
| Giữ raw IDs/PII trong metrics | Privacy/retention risk | Aggregates + restricted evidence |
| Sample top3 được coi full conflict evidence | Che variant hiếm | Exact count + bounded sample + full ref |
| Coi temporary candidate đã approved | Governance/release bug | Separate decision and approval states |

## 30. Ma trận 90 tình huống kiểm thử SQL window và representative policy

Mỗi test phải chỉ rõ **input snapshot, manifest, tenant, logical key, as-of, source priority version, canonicalization version, expected decision và nguồn chứng cứ**. Test hiệu năng phải so **cùng phạm vi và đúng kết quả**, không chỉ wall-clock time.

| ID | Tình huống/mutation | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Fixture B-1 có 19 emissions | `captured=19`; không coi 19 current orders |
| T02 | Có hai tenants A/B | `tenant_n=2`; namespace được tách |
| T03 | Row 16 thiếu `source_event_at` | `INVALID_EVENT_TIME`, không silently drop finding |
| T04 | Row 14 V2 effective 11/12, as-of 10/12 | `FUTURE_EFFECTIVE` |
| T05 | Precheck as-of fixture | `eligible=17` |
| T06 | Expected manifest M-1 có 10 keys | Đối chiếu theo 10 logical identities |
| T07 | Eligible tập chứa 10 distinct logical keys | `logical_key_n=10` |
| T08 | Có 7 groups nhiều hơn một eligible emission | `multi_emission_group_n=7` |
| T09 | Tổng extra eligible emissions | `extra_emission_n=7` |
| T10 | Extra emission share | `7/17≈41,18%`; đúng denominator |
| T11 | A/O-100 hai rows cùng event ID | Một retry group, payload consistent |
| T12 | A/O-100 proposed row | Row 1 theo earliest ingestion |
| T13 | A/O-101 V1/V2 cùng ERP | Row 4 V2 được xếp đầu |
| T14 | A/O-102 ERP same revision, diff amount | `WITHHELD_CONFLICT` dù có rn=1 |
| T15 | A/O-102 technical rn=1 row | Row 6 do event time mới hơn, không tự publish |
| T16 | A/O-103 PARTNER V5 vs ERP V4 | Row 8 ERP thắng theo authority |
| T17 | A/O-104 UPSERT V1, DELETE V2 | Row 10 là tombstone |
| T18 | A/O-104 chỉ lọc UPSERT trước ranking | Test FAIL vì hồi sinh V1 |
| T19 | A/O-105 cùng source/revision/event time, amounts khác | `WITHHELD_CONFLICT` |
| T20 | A/O-105 rank có ingestion tie-break | Row 11 technical winner, không business truth |
| T21 | A/O-106 row14 chưa có hiệu lực | Row 13 V1 representative ở cutoff |
| T22 | B/O-100 trùng raw ID với A/O-100 | Hai logical keys riêng |
| T23 | A/O-107 row16 invalid, row17 valid | Proposed row17, invalid finding vẫn tồn tại |
| T24 | A/O-108 raw `O-108` vs ` O-108 ` | Một canonical key theo `trim-v1` |
| T25 | A/O-108 top business signature identical | Row18 proposed, giữ raw variant evidence |
| T26 | Source event E100 có hai deliveries | `delivery_emissions=2`, content variants=1 |
| T27 | Cùng E100 nhưng changed amount trong retry | `EVENT_ID_CONTENT_CONFLICT` |
| T28 | Thay O-108 second marker bằng khác value | Conflict trong top tier |
| T29 | Normalizer `trim-v1` đổi sang rule khác | Recompute/diff groups with rule version |
| T30 | Key raw NULL/blank trong group | Invalid key, không tạo một source identity |
| T31 | `PARTITION BY order_id` thiếu tenant | Negative test bắt cross-tenant false grouping |
| T32 | `PARTITION BY tenant,order,source_revision` cho current view | Versioned groups không tự tạo one-current key |
| T33 | `ORDER BY ingested_at DESC` chọn retry muộn | Test không chấp nhận làm source truth |
| T34 | `ORDER BY revision DESC` trước authority | O-103 sai winner, test FAIL |
| T35 | Bổ sung `row_id ASC` ở cuối ORDER BY | Deterministic technical order |
| T36 | Chỉ ORDER BY revision khi hai rows bằng rev | ROW_NUMBER top row không ổn định |
| T37 | `RANK=1` dùng làm one-row/group | Có thể trả nhiều top-tier rows |
| T38 | `DENSE_RANK=1` theo authority+revision | Giữ tất cả top-tier same-version rows |
| T39 | Thêm row_id vào business DENSE_RANK | Test bắt tie bị che |
| T40 | Top-tier tổng fixture | 14 rows |
| T41 | Top-tier content variants O-102 | 2 ⇒ WITHHELD |
| T42 | Top-tier content variants O-105 | 2 ⇒ WITHHELD |
| T43 | Top-tier content variants O-100 | 1, retry equivalent |
| T44 | Top-tier raw spelling variants O-108 | 2, canonicalization evidence |
| T45 | Full group decision counts | 7 proposed active / 1 tombstone / 2 withheld |
| T46 | Dùng `FIRST_VALUE` trên O-101 | Hai rows đều hiển thị first candidate row 4 |
| T47 | `FIRST_VALUE` trả cùng ID rồi join back không dedup | Join may multiply records; test detects |
| T48 | `LAST_VALUE` default frame | Không mặc định là last toàn partition |
| T49 | `LAST_VALUE` full frame O-100 | Cả hai rows có partition_last=2 |
| T50 | Dùng `MAX(version),MAX(amount)` với O-103 | Chặn composite record không có source row |
| T51 | `LAG` O-101 ERP V2 | Previous revision V1 |
| T52 | `LAG` O-104 DELETE V2 | Previous operation UPSERT V1 |
| T53 | `LAG` xuyên ERP/PARTNER revisions | Không diễn giải như một sequence chung |
| T54 | Gaps query chỉ có V4 observed | Không chứng minh V1–V3 đều tồn tại |
| T55 | Dùng `LEAD` xây interval trên O-104 | V1 valid_to = V2 effective timestamp |
| T56 | Dùng `LEAD` trên same-version conflicts chưa giải quyết | Reject/withhold interval materialization |
| T57 | As-of đúng bằng effective_at V2 | V2 may become eligible theo inclusive lower bound |
| T58 | At as-of trước effective_at V2 1 giây | V2 chưa eligible |
| T59 | As-of chuyển sang 11/12 và snapshot phù hợp | O-106 V2 có thể trở thành candidate |
| T60 | Late event ingestion time sau cutoff | Không nhập vào historical known-at snapshot nếu policy cấm |
| T61 | Raw source snapshot thay đổi sau publish | Không tuyên rerun cùng as-of tái lập nếu thiếu version |
| T62 | Tombstone rank cao nhất có amount NULL | Không lọc bằng amount NOT NULL |
| T63 | `ROW_NUMBER` trực tiếp trong WHERE | PostgreSQL syntax invalid; dùng CTE |
| T64 | Dùng `QUALIFY` từ dialect khác | PostgreSQL thuần dùng CTE/subquery |
| T65 | `DISTINCT ON` không có ORDER BY đầy đủ | Không chứng minh deterministic winner |
| T66 | DISTINCT ON vs ROW_NUMBER cùng 10 rows | Cần compare IDs + conflict gates, không chỉ count |
| T67 | Expected→eligible identity anti-join | 0 missing keys trong fixture |
| T68 | Eligible→expected anti-join | 0 unexpected keys trong fixture |
| T69 | Raw row count bằng expected trong mutation missing+retry | Set anti-joins phát hiện missing |
| T70 | Full-scope manifest thiếu partition | `UNASSESSED`, không exact PASS |
| T71 | Source priority rule thiếu mapping cho source mới | `UNKNOWN_SOURCE_AUTHORITY`, không join-drop |
| T72 | `scope_finalized=false` | Không eligible release, report unassessed |
| T73 | Input hoàn toàn rỗng nhưng có expected keys | Gate không được trả PASS hoặc mất output vô giải thích |
| T74 | Fixture có invalid time1 + conflicts2 | `BLOCK_CRITICAL_DQ` |
| T75 | Chỉ chọn 7 `PROPOSED_ACTIVE` rows | Không ghi approved/published count |
| T76 | Approved final primary key cùng key/version | Không được có hai current rows trong một publication version |
| T77 | Publish chỉ vì preview có 7 rows | Test chặn thiếu independent approval/gate |
| T78 | Tài liệu raw bị xóa với `rn>1` | Audit/forensics regression FAIL |
| T79 | Preaggregate theo event nhưng mất conflict variants | Test chặn silent source discrepancy |
| T80 | Local top1 trên hai physical partitions chứa cùng key | Global merge required |
| T81 | Salt cùng key qua nhiều workers không final aggregate | False PASS detected |
| T82 | Cùng evaluation snapshot và policy, đổi order input | Winner/verdict phải ổn định |
| T83 | Chỉ đổi ingest timestamps của same-tier conflict | `WITHHELD_CONFLICT` không đổi |
| T84 | Retry sau checkpoint thất bại | Idempotent sink prevents duplicate publish |
| T85 | `EXPLAIN ANALYZE` trên fixture nhỏ | Không suy speedup trên 100M rows |
| T86 | Index khác policy priority sort | Planner có thể vẫn sort sau join |
| T87 | Extra rows 7/17 bị báo là 41,18% customer errors | Metric grain/wording test FAIL |
| T88 | Query trả zero conflicts nhưng collector stale | UNKNOWN/STALE, không green |
| T89 | Audit log chứa raw customer PII/token | Privacy/data minimization test FAIL |
| T90 | Corrected representative published nhưng downstream report dùng old version | Remediation còn pending, không đóng toàn bộ incident |

### 30.1. Bốn mutation tests quan trọng

**Mutation 1 — deterministic nhưng sai:** O-105 row 11 và row 12 amounts khác, thay ingestion time để row 12 nhận `rn=1`. Kết quả chính sách vẫn **WITHHELD_CONFLICT**, không được chuyển sang `PROPOSED_ACTIVE` chỉ vì winner đổi.

**Mutation 2 — nguồn có thẩm quyền:** Đảo source priority ERP/PARTNER trong một **policy version được phê duyệt riêng** và chạy lại O-103. Đầu ra có thể đổi; test phải yêu cầu **policy version/approval và downstream diff**, không coi thay đổi do thứ tự rows là bình thường.

**Mutation 3 — hồi sinh sau DELETE:** Đưa row10 V2 DELETE vào fixture nhưng thêm `WHERE operation='UPSERT'` trước ranking. Test phải phát hiện O-104 V1 bị chọn sai; không tự publish “active” khi latest source mutation là tombstone.

**Mutation 4 — completeness bù số lượng:** Bỏ expected A/O-101 và thêm actual A/O-999, tổng số distinct keys có thể giữ 10, nhưng **hai chiều manifest anti-join** phải tìm missing và unexpected, dù `ROW_NUMBER=1` vẫn cho một dòng/key.

### 30.2. Cần positive tests để tránh engine luôn BLOCK

Nếu tất cả tests chỉ có conflicts, một implementation **trả BLOCK cho mọi trường hợp** vẫn có thể được coi là đúng. Phải có ca clean: O-101 V2 được chọn khi đủ authority/as-of, B/O-100 giữ riêng, O-108 canonical equivalent có chứng cứ theo `trim-v1` và O-104 DELETE được thể hiện là **deleted đúng** thay vì bị coi là missing.

## 31. Bài tập thực hành

### 31.1. Phần A — hiểu đúng representative và window

1. Giải thích sự khác nhau giữa **diagnostic exemplar**, **technical representative**, **business-selected candidate** và **approved published row**.
2. Vì sao `ROW_NUMBER()=1` không chứng minh chosen row đã đúng nghiệp vụ?
3. Với hai tenants cùng `O-100`, tại sao `PARTITION BY raw_order_id` sai? Khóa `PARTITION BY` đúng cho current-state order ở fixture là gì?
4. Cho ba scores 90,90,80, hãy tính `ROW_NUMBER`, `RANK` và `DENSE_RANK` theo score giảm dần; kết quả nào có thể không ổn định nếu không có tie-break?
5. Phân biệt `source_event_at`, `effective_at`, `ingested_at` và `evaluation_as_of` qua trường hợp một event đến muộn.
6. Vì sao `MAX(source_revision)` và `MAX(amount_cents)` không đảm bảo tạo đại diện có thật?
7. Vì sao không nên dùng `DISTINCT` hoặc xóa `rn>1` trên raw table?
8. Một nhóm có toàn bộ `source_event_at=NULL`. Có được chọn `rn=1` bằng `NULLS LAST,row_id ASC` và gọi hợp lệ không?

### 31.2. Phần B — fixture, SQL precheck và ranking

9. Đếm số raw emissions, number of tenants, rows thiếu event time và DELETE emissions trong fixture.
10. Vì sao row 14 bị loại khỏi tập xét tại as-of 10/12 dù đã được ingest trước mốc đánh giá?
11. Viết SQL lấy `input_state` và danh sách row IDs theo trạng thái từ `dq_win_input_audit`.
12. Viết truy vấn `ROW_NUMBER` lấy một candidate theo `(evaluation_run_id,tenant,canonical_order)` với source priority và revision đúng thứ tự.
13. Liệt kê 10 candidate `row_id` từ `dq_win_ranked` theo thứ tự key, kể cả tombstone và conflicted keys.
14. Viết SQL dùng `DENSE_RANK` theo source priority+revision để giữ toàn bộ top-tier, không đặt `row_id` trong thứ tự business.
15. Có bao nhiêu top-tier rows? Những nhóm nào có nhiều hơn một top-tier row?
16. Viết SQL phân loại hai groups có same-tier content conflict; giải thích vì sao O-101 và O-103 không bị coi là conflict top-tier.

### 31.3. Phần C — FIRST_VALUE, LAST_VALUE, LAG/LEAD và as-of

17. Viết SQL `FIRST_VALUE(row_id)` cho O-101 và dự đoán giá trị trên rows 3,4. Vì sao không giảm còn một row?
18. Viết SQL `LAST_VALUE(row_id)` trên O-100 với frame toàn partition; dự đoán giá trị và giải thích default frame nguy hiểm.
19. `RANK=1` có thể trả nhiều rows cho một business key không? Khi nào nên dùng nó thay `ROW_NUMBER=1`?
20. Viết SQL dùng `LAG` lấy previous ERP revision và previous amount cho O-101. Tại sao không trộn ERP và PARTNER vào một sequence revision?
21. Nếu O-104 V2 là DELETE, tại sao không nên lọc `amount_cents IS NOT NULL` trước khi xếp hạng?
22. Với O-106, representative tại `2026-12-10T12:00:00Z` là row nào? Nếu đổi `as_of` thành 11/12 12:00 thì điều gì có thể thay đổi?
23. Giải thích vì sao `LEAD(effective_at)` trên nhóm O-102/O-105 chưa resolve conflict có thể tạo lịch sử không đáng tin.
24. So sánh `DISTINCT ON` và `ROW_NUMBER` về portability, determinism và khả năng audit.

### 31.4. Phần D — coverage, release gate và quy mô

25. Tính `eligible_rows`, `logical_key_n`, `multi_emission_key_n`, `extra_emission_n` và tỷ lệ extra/eligible.
26. Manifest M-1 có mấy logical keys? Viết SQL expected→eligible anti-join, nêu kết quả fixture.
27. Viết SQL eligible→expected anti-join. Hai chiều cùng 0 rows có đủ để nói dữ liệu đã PASS tất cả chất lượng chưa?
28. Vì sao `O-104` không active không đồng nghĩa expected historical key bị missing?
29. Tính số `PROPOSED_ACTIVE`, `DELETE_TOMBSTONE`, `WITHHELD_CONFLICT`; batch gate phải là gì theo giả định critical?
30. Một query aggregate gate chỉ bắt đầu từ actual rows, input rỗng thì trả không hàng. Vì sao cần evaluation-run-driven/expected-driven gate?
31. Nếu bảng được partition theo ingest day, hai phiên của O-101 nằm ở hai partitions, local `rn=1` có tạo được một current row toàn hệ thống không? Nêu giải pháp.
32. Nêu ít nhất năm thứ cần đo trong `EXPLAIN`/benchmark trước khi khẳng định window optimization nhanh hơn.

### 31.5. Phần E — correction, test và vận hành

33. O-102 được technical ranking chọn row6 vì mới hơn, nhưng same revision amounts khác nhau. Quyết định đúng và hướng xử lý?
34. O-105 có identical authority/revision/effective/event times nhưng khác amount. `row_id ASC` giải quyết được điều gì và không giải quyết được điều gì?
35. O-103 PARTNER revision5 và ERP revision4: tại sao vẫn chọn row8? Điều kiện nào khiến chính sách phải được xem xét lại?
36. Một pipeline đổi `TRIM` thành bỏ dấu/leading zeros, làm nhiều raw keys va chạm. Phải xác minh và lưu thông tin gì?
37. Một system dùng `ON CONFLICT DO NOTHING` trong final table. Rủi ro gì nếu cùng source event ID nhưng payload khác?
38. Viết một test mutation làm số output rows không đổi nhưng identity coverage sai; các query nào phát hiện?
39. Nếu thấy report revenue sai sau khi chọn đại diện O-104, những nơi nào phải kiểm để kết luận đã sửa tận downstream?
40. Soạn một **scope/quality/performance report** ngắn cho fixture có captured, eligible, candidates, conflicts, tombstones, manifest, gate, source policy, mốc as-of, metrics hiệu năng chưa đo và người chịu trách nhiệm.

## 32. Đáp án và giải thích

### 32.1. Phần A — câu 1–8

1. **Exemplar** chỉ dùng minh họa một nhóm lỗi. **Technical representative** là dòng đầu theo total ordering, có thể chưa đúng business. **Business-selected candidate** dùng source authority/version/effective rule nhưng còn DQ gates. **Approved published row** đã qua kiểm oracle, completeness, conflict, approval và ghi version/lineage; bốn khái niệm có **căn cứ và hậu quả khác nhau**.
2. `ROW_NUMBER` chỉ tính thứ tự. Hai rows cùng source revision nhưng khác amount vẫn có thể nhận 1 và 2 nhờ `ingested_at`/`row_id`. SQL không biết **nguồn nào đúng** nếu business chưa khai báo authority; cần top-tier content audit và release gate.
3. O-100 của A và B là **hai logical identities khác nhau**; partition chỉ raw ID sẽ gộp sai tenant. Khóa current trong fixture: `(evaluation_run_id,tenant_id,canonical_order_id)`; evaluation run pin source snapshot/policy. Khi xét dữ liệu product xuyên nhiều runs, cần thêm publication version/scope tương ứng.
4. Theo score DESC: hai rows score90 có `ROW_NUMBER=(1,2)` **theo một thứ tự bất kỳ nếu chỉ ORDER BY score**, `RANK=(1,1)` và `DENSE_RANK=(1,1)`; score80 nhận `ROW_NUMBER=3,RANK=3,DENSE_RANK=2`. Không có tie-break, **row nào nhận ROW_NUMBER 1/2 không ổn định**.
5. `source_event_at` là lúc nguồn phát sự kiện; `effective_at` là lúc sự kiện bắt đầu có hiệu lực; `ingested_at` là lúc pipeline nhận; `evaluation_as_of` là snapshot cần diễn giải. Một event xảy ra ngày 08 nhưng đến ngày 10 **late** có thể được phép restate report, không nhất thiết là phiên “mới hơn” một event của ngày 09.
6. Hai `MAX` là **hai phép chọn riêng theo cột**, không cam kết đến từ cùng row. Ví dụ O-103: max revision5 (PARTNER) nhưng max amount31.000 (ERP), tạo một combination chưa có trong source. Phải chọn **whole authoritative row**, rồi kiểm field fidelity.
7. `DISTINCT`/xóa `rn>1` làm mất **retry count, cùng event khác payload, same-version conflict, canonical raw variants, old versions và tombstones**. Nên giữ raw immutable, chỉ tạo versioned current projection và record evidence theo retention policy.
8. **Không.** `NULLS LAST` chỉ xếp vị trí NULL, không biến giá trị không rõ thành source event time có authority. Nếu toàn nhóm NULL, cần `INVALID_EVENT_TIME/UNASSESSED`, không gọi đại diện current đã được xác minh.

### 32.2. Phần B — câu 9–16

9. Raw fixture: **19 captured emissions**, **2 tenants**, **1 missing source_event_at** (row16), **1 DELETE** (row10). Đây là counts từ `dq_win_raw_emissions`, không phải current logical order count.
10. Row14 có event/ingestion timestamp trước cutoff, nhưng `effective_at=2026-12-11T00:00:00Z` **muộn hơn** `evaluation_as_of=2026-12-10T12:00:00Z`. State `FUTURE_EFFECTIVE`, giữ trong raw và không rank ở snapshot này.
11. SQL:

```sql
SELECT
    input_state,
    COUNT(*) AS row_n,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids
FROM dq_win_input_audit
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY input_state
ORDER BY input_state;
```

**Kỳ vọng:** `ELIGIBLE=17`, `FUTURE_EFFECTIVE=1` (14), `INVALID_EVENT_TIME=1` (16). Trong production, invalid rows phải có error code/evidence refs; không đưa full raw payload vào metrics.

12. SQL xếp hạng:

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                evaluation_run_id,
                tenant_id,
                canonical_order_id
            ORDER BY
                source_priority ASC,
                source_revision DESC,
                effective_at DESC,
                source_event_at DESC,
                ingested_at ASC,
                row_id ASC
        ) AS rn
    FROM dq_win_eligible AS e
)
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    operation,amount_cents
FROM ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND rn=1
ORDER BY tenant_id,canonical_order_id;
```

**Kỳ vọng:** 10 technical candidates. **Không được INSERT final** chỉ từ `rn=1`; trước đó cần conflict/DELETE/manifest gates.

13. Candidate IDs theo key: A/O-100→1; A/O-101→4; A/O-102→6; A/O-103→8; A/O-104→10; A/O-105→11; A/O-106→13; A/O-107→17; A/O-108→18; B/O-100→15. **O-102/O-105 là technical rows bị WITHHELD**, O-104 là tombstone.
14. SQL giữ business tiers:

```sql
SELECT
    tenant_id,canonical_order_id,row_id,
    source_system,source_revision,
    DENSE_RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC
    ) AS business_tier
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200';
```

Đặt query vào CTE rồi lọc `business_tier=1` để xem toàn bộ top tier; **không thêm ingested_at/row_id vào `DENSE_RANK`** vì sẽ chia business tie thành các technical ranks riêng.
15. Có **14 top-tier rows** trên 10 groups. Bốn nhóm có hơn một top-tier row: **A/O-100**, **A/O-102**, **A/O-105**, **A/O-108**, mỗi nhóm hai rows. Những group khác có một top-tier row; O-103 ERP và PARTNER không ngang priority.
16. SQL xung đột:

```sql
WITH grouped AS (
    SELECT
        tenant_id,canonical_order_id,
        COUNT(DISTINCT ROW(
            operation,amount_cents,payload_marker
        )) AS content_variants
    FROM dq_win_ranked
    WHERE evaluation_run_id='EVAL-20261210-1200'
      AND precedence_tier=1
    GROUP BY tenant_id,canonical_order_id
)
SELECT *
FROM grouped
WHERE content_variants>1
ORDER BY tenant_id,canonical_order_id;
```

**Kỳ vọng:** **O-102 và O-105**. O-101 V1 thấp hơn V2, O-103 PARTNER thấp authority hơn ERP; khác content **ở tier thấp hơn** không tự là same-tier conflict, nhưng lineage/discrepancies vẫn nên được giám sát. `payload_marker` trong fixture chỉ là giả lập content identity.

### 32.3. Phần C — câu 17–24

17. SQL:

```sql
SELECT
    row_id,
    FIRST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS selected_first
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-101';
```

Rows 3 và 4 đều hiển thị **`selected_first=4`**; `FIRST_VALUE` **không** co hai rows thành một. Muốn đúng một candidate/key, phải dùng `ROW_NUMBER=1` hoặc một group selection đúng nghĩa.

18. SQL:

```sql
SELECT
    row_id,
    LAST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
        ROWS BETWEEN
            UNBOUNDED PRECEDING
            AND UNBOUNDED FOLLOWING
    ) AS last_row_in_partition
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-100';
```

**Kỳ vọng:** rows1/2 đều có `last_row_in_partition=2`. Default frame của `LAST_VALUE` theo `ORDER BY` thường kết thúc ở current row/peers, nên **không** tự trả cuối toàn partition.

19. **Có.** `RANK=1` sẽ trả mọi row có cùng precedence (ví dụ top-tier hai rows của O-105). Dùng `RANK`/`DENSE_RANK` khi cần **nhìn/kiểm ties và top-tier content**; dùng `ROW_NUMBER` sau khi có total order để lấy một technical candidate. Cần quality gate độc lập trước publish.
20. SQL:

```sql
SELECT
    row_id,source_revision,amount_cents,
    LAG(source_revision) OVER (
        PARTITION BY
            evaluation_run_id,tenant_id,
            canonical_order_id,source_system
        ORDER BY source_revision,row_id
    ) AS previous_revision,
    LAG(amount_cents) OVER (
        PARTITION BY
            evaluation_run_id,tenant_id,
            canonical_order_id,source_system
        ORDER BY source_revision,row_id
    ) AS previous_amount
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-101'
ORDER BY source_revision;
```

V2 row4 có previous_revision=1 và previous_amount=12.000 cents. ERP/PARTNER có **revision sequences khác**, không coi PARTNER V5 là phiên tiếp theo ERP V4 nếu không có source ordering chung được công nhận.
21. DELETE tombstone V2 của O-104 có `amount_cents=NULL` theo schema. Nếu lọc `amount IS NOT NULL` trước window, V2 mất và V1 UPSERT row9 được chọn, khiến hệ **hồi sinh order đã xóa**.
22. Tại as-of **10/12 12:00 UTC**, O-106 row14 V2 chưa hiệu lực nên representative **row13 V1**. Tại **11/12 12:00 UTC**, nếu snapshot/version/ingestion policy cho phép và không có source corrections khác, V2 row14 **có thể** thắng. Muốn tái lập, phải pin đúng source snapshot và evaluation run mới, không chỉ thay `NOW()` tùy ý.
23. `LEAD(effective_at)` giả định một chuỗi versions hợp lệ với thứ tự không mâu thuẫn. O-102/O-105 có **hai payload cùng version nhưng khác amount**, nên “mỗi version một row” chưa đạt; tạo intervals trực tiếp từ rows đó có thể sinh zero-length/overlapping periods hoặc chọn source value tùy ý. Resolve/quarantine trước.
24. `ROW_NUMBER` chuẩn SQL window được nhiều DB hỗ trợ, dùng tốt khi cần ranking, top-N và audit. `DISTINCT ON` là tiện ích PostgreSQL lấy một row/group, cần `ORDER BY` prefix và total order rõ, có thể phù hợp với index. **Cả hai** không tự bảo đảm business truth hay top-tier conflict-free; phải kiểm plan và semantic equivalence, không suy speedup/accuracy từ số rows.

### 32.4. Phần D — câu 25–32

25. `eligible_rows=17`; `logical_key_n=10`; `multi_emission_key_n=7`; `extra_emission_n=7`; extra/eligible `7/17≈41,18%`. Không coi 7/17 là tỷ lệ orders bị sai, vì **emission rows và business keys khác grain**.
26. Manifest **M-1 có 10 logical keys**. SQL:

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    e.tenant_id,e.canonical_order_id
FROM dq_win_expected_orders AS e
LEFT JOIN actual AS a
  ON a.tenant_id=e.tenant_id
 AND a.canonical_order_id=e.canonical_order_id
WHERE e.manifest_version='M-1'
  AND a.canonical_order_id IS NULL;
```

**Kỳ vọng:** 0 missing keys. Tuy nhiên O-102/O-105 vẫn bị withheld nên **không có hai approved current values**, khác với source key coverage.
27. Actual→expected:

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    a.tenant_id,a.canonical_order_id
FROM actual AS a
LEFT JOIN dq_win_expected_orders AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=a.tenant_id
 AND e.canonical_order_id=a.canonical_order_id
WHERE e.canonical_order_id IS NULL;
```

**Kỳ vọng:** 0 unexpected keys. Hai phép anti-join cùng 0 chỉ nói **identity sets match** theo manifest; chưa kiểm validity, amount fidelity, same-revision conflict, DELETE semantics, cutoffs và publish approvals.
28. O-104 có đủ source history V1 UPSERT và V2 DELETE. Nếu contract historical identity, expected key vẫn **tồn tại**; trong current-state **không có active row** là đúng sau tombstone. Cần distinguish `DELETED` vs `MISSING_SOURCE_KEY`, không báo completeness FAIL chỉ vì current active count thấp hơn historical IDs.
29. `PROPOSED_ACTIVE=7`, `DELETE_TOMBSTONE=1`, `WITHHELD_CONFLICT=2`. Theo critical all-batch policy bài học, **`BLOCK_CRITICAL_DQ`** vì 2 conflicts và 1 invalid event time, dù manifest identity sets đều đầy đủ.
30. Nếu query bắt đầu từ actual và không có actual rows, `GROUP BY` có thể trả không hàng; dashboard có thể bỏ qua như “không vi phạm” thay vì báo **missing data**. Cần bắt đầu từ **authoritative evaluation run và expected manifest**, dùng `LEFT JOIN` để giữ expected even absent actual, kiểm `scope_finalized` và có branch `UNASSESSED` khi không đủ frame.
31. Không. Hai partitions có thể mỗi nơi trả một local winner: V1 và V2 cùng O-101. Cần **global merge theo `(tenant,canonical order)`**, hoặc transactional current-state key registry được cập nhật đúng authority/version/CDC policy, đồng thời giữ audit conflicts và historical scope.
32. Ít nhất năm: **actual vs estimated rows**, `Sort/WindowAgg` plan, **temp spill bytes/method**, `Buffers read/hit`, **execution time P50/P95/P99**, input/partition coverage, CPU, memory peak, index scan/selectivity, concurrent load, WAL/write amplification và key distribution. Không suy từ 19 fixture rows ra workload production.

### 32.5. Phần E — câu 33–40

33. O-102 được technical comparator xếp row6 trước row5 vì event time muộn hơn, nhưng **cả hai là ERP revision1** có amounts 20.000 và 22.000 cents. Quyết định **WITHHELD_CONFLICT**. Kiểm event contract/producer ledger, source correction/version và independent business authority; không chọn row6 chỉ vì thời gian muộn hơn.
34. `row_id ASC` (cùng `ingested_at ASC`) làm kết quả **deterministic**: trong fixture row11 đứng trước row12. Nó **không** xác định amount50.000 hay 55.000 đúng. Vì cùng authority/revision/effective/event mà content khác, phải **WITHHELD_CONFLICT** và ghi đầy đủ chứng cứ.
35. Chính sách `source-authority-demo-v1` nói **ERP priority 1**, PARTNER priority 2; revision4 của ERP và revision5 của PARTNER **không chung sequence**, nên chọn ERP row8. Cần review lại nếu business owner thay authority, ERP mất hiệu lực cho dataset/field, reference/contract được sửa hoặc cần phân biệt time-effective authority; phải có policy version và regression/diff, không đảo số tự ý.
36. Cần **raw key samples/versions, distinct canonical key counts, newly collided groups, invalid keys, source conflicts, data-product owners, canonicalization rule version, effective date, migration plan, approval, downstream indexes/consumers**. Không ghi đè `canonical_key` cũ rồi xóa raw; một transform mới có thể gộp hai business IDs khác nhau.
37. `ON CONFLICT DO NOTHING` chỉ che second insert; nếu cùng source event ID mà payload khác, **source integrity violation có thể biến mất**. Cần **compare-on-conflict** (event identity, immutable source version, payload content), log `EVENT_ID_CONTENT_CONFLICT` và quarantine/withhold. Nếu exact retry identical, có thể idempotently suppress **final side effect** nhưng vẫn audit attempts.
38. Mutation: bỏ expected A/O-101 khỏi actual và thêm A/O-999, tổng distinct keys vẫn **10**. Dùng **expected→actual anti-join** tìm O-101 thiếu; **actual→expected** tìm O-999 bất ngờ. Group/`ROW_NUMBER=1` count không bảo vệ identity coverage.
39. Kiểm raw source V1/V2 và authority, conflict audit, tombstone precedence, candidate/proposed decision, **approved publication version**, các bảng/API active state, materialized reports, dashboard extracts, caches/exports và consumer notification/ack. Nếu chỉ sửa SQL mà report cũ vẫn chứa V1 amount, **remediation chưa hoàn tất**.
40. Báo cáo tham khảo:

```text
DATA_QUALITY / representative selection (synthetic)
Evaluation run: EVAL-20261210-1200
Snapshot: synthetic:source-snapshot/B-1
As-of: 2026-12-10T12:00:00Z
Source priority policy: source-authority-demo-v1
Canonicalization policy: trim-v1
Manifest M-1: 10 historical logical keys

Input:
  19 raw captured emissions
  17 eligible for ranking
   1 INVALID_EVENT_TIME (row16)
   1 FUTURE_EFFECTIVE (row14)
  10 distinct eligible logical keys (tenant-scoped)

Ranking and conflict:
  10 technical row_number winners
  14 top-tier emissions across ten keys
   7 eligible multi-emission groups, 7 extra emissions
   7 PROPOSED_ACTIVE, 1 DELETE_TOMBSTONE
   2 WITHHELD_CONFLICT (A/O-102, A/O-105)

Manifest:
  expected-minus-observed 0
  observed-minus-expected 0
  full source file/partition authority:
    only synthetic fixture assertion, NOT PRODUCTION VERIFIED

Release:
  batch gate BLOCK_CRITICAL_DQ
  approved/published final rows: 0 in this lesson
  source correction pending for 2 conflict groups
  row16 validity remediation pending

Performance:
  query P95, CPU, memory, temp I/O: NOT MEASURED
  selected index / plan changes: NEED BENCHMARK

Owners:
  source/ERP data steward
  data product business owner
  DQ rule/quality owner
  data platform/release owner
  security/privacy and report consumers as relevant

Next:
  verify source authority and versioned input coverage
  adjudicate conflicting same-revision payloads
  revalidate invalid event timestamp
  compare candidate and group-audit results
  approve and publish only a new version
  rebuild downstream reports if an older version was wrong
```

**Báo cáo này chỉ mô phỏng fixture**, không thay cho một incident record có chữ ký/nguồn thẩm quyền. Không ghi `PASS_EXACT_FULL_SCOPE` hoặc một P95 giả khi chưa thực thi/đo trên hệ thực.

## 33. Checklist triển khai chọn bản ghi đại diện an toàn

### 33.1. Định nghĩa grain, nguồn, thời điểm

- [ ] Có **mục tiêu rõ**: exemplar để debug, representative kỹ thuật, current business state hay composite resolved record.
- [ ] Xác định đúng `PARTITION BY` từ business key và **tenant/namespace**; không dùng raw ID toàn cục thiếu scope.
- [ ] Phân biệt source event identity, delivery retry, source revision và current logical identity.
- [ ] Giữ toàn bộ raw emissions/lineage theo retention; không xóa `rn>1` để “sạch dữ liệu”.
- [ ] Có **expected manifest** độc lập với observed rows, cùng as-of và source snapshot.
- [ ] Kiểm expected source files/partitions, not just logical keys mà đã nhận.
- [ ] Ghi effective time, event time, ingestion time, evaluation as-of riêng.
- [ ] Có **source authority policy version** và sequence/revision semantics **trong từng nguồn**.
- [ ] Không coi `MAX(revision)` xuyên hai source systems là thứ tự global nếu không có hợp đồng.
- [ ] Có canonicalization rule version, raw spelling evidence và collision cases.
- [ ] NULL/blank/malformed keys và event timestamps được phân loại trước ranking.
- [ ] Phân biệt late events, future-effective events và source-invalid events.
- [ ] Không thay `evaluation_as_of` bằng giờ hiện tại trong historical evaluation nếu cần tái lập.

### 33.2. Hàm cửa sổ và thứ tự kỹ thuật

- [ ] `ROW_NUMBER` có đủ `PARTITION BY` và **total deterministic `ORDER BY`**.
- [ ] Thứ tự ưu tiên phản ánh **business source authority → revision → temporal semantics**, không phải ingestion arrival mặc định.
- [ ] Có `row_id`/unique stable tie-break cuối cùng **chỉ để tái lập** khi các điều kiện nghiệp vụ ngang nhau.
- [ ] `RANK`/`DENSE_RANK` được dùng để nhìn business ties, không dùng `RANK=1` như bảo đảm một row.
- [ ] Không đưa unique row ID vào business-tier `DENSE_RANK` làm mất ties.
- [ ] Giữ toàn bộ **top-tier content variants** trước khi chấp nhận một candidate.
- [ ] Dùng `COUNT(DISTINCT ROW(...))` hoặc phép kiểm semantic có thẩm quyền để bắt conflicting fields.
- [ ] Khi top-tier có conflicting amounts/status/currency, đánh `WITHHELD_CONFLICT`, không chọn tùy ý.
- [ ] Khi top tier có hai retries giống nhau, có source-event identity/integrity chứng minh.
- [ ] Khi canonical raw variants khác nhau nhưng nội dung cùng nghĩa, lưu normalization decision evidence.
- [ ] Khi latest authorized event là `DELETE`, ghi tombstone; không lọc `amount IS NOT NULL` trước rank.
- [ ] `FIRST_VALUE` không làm giảm số rows; tránh join nhân dòng.
- [ ] `LAST_VALUE` có explicit frame khi cần last toàn partition.
- [ ] `LAG/LEAD` chỉ chạy trên source sequence/clean history đã có thứ tự được xác minh.
- [ ] Dùng CTE/subquery để lọc window result trong PostgreSQL, không dùng `WHERE ROW_NUMBER()...`.
- [ ] `DISTINCT ON` có compatible `ORDER BY` và không thay conflict/release validation.

### 33.3. Chứng cứ, kiểm chất lượng và phát hành

- [ ] Bảng raw giữ source event IDs, retries, revision, object/source versions, policy/ingest provenance.
- [ ] Mọi selected representative có `proposed_row_id`, policy version và source snapshot ref.
- [ ] DQ findings giữ exact group size và contents/conflict evidence; không chỉ một selected row.
- [ ] Đo `captured`, `eligible`, `future`, `invalid`, `logical keys` theo mẫu số riêng.
- [ ] Đo `top-tier conflicts`, multi-emission groups, extra rows và raw normalization variants.
- [ ] Expected→actual và actual→expected anti-joins giữ missing/unexpected keys.
- [ ] Expected empty batch được xác nhận riêng qua declared zero-count, không suy “không có lỗi” từ 0 rows.
- [ ] Group verdicts tách **PROPOSED_ACTIVE/DELETE_TOMBSTONE/WITHHELD_CONFLICT**.
- [ ] Critical release gate bắt invalid data, source authority missing, conflicts và incomplete scope.
- [ ] `scope_finalized` có producer/manifest authority, không là flag consumer tự gán.
- [ ] Current approved table có unique logical key theo **publication version**, approval và lineage.
- [ ] Không INSERT từ preview `rn=1` khi batch gate BLOCK.
- [ ] Nếu cho partial publication, contract nêu key/partition scope, affected consumers và exceptions.
- [ ] Corrections tạo version mới, không overwrite historical report/data without trace.
- [ ] Business owner xử lý same-version conflicts; reviewer riêng xác minh source truth khi cần.
- [ ] Thông báo/rebuild downstream materialized reports nếu old representative đã được dùng.

### 33.4. Hiệu năng, mở rộng và kiểm chứng

- [ ] Có baseline exact group audit trên snapshot đại diện trước khi tối ưu.
- [ ] Dùng `EXPLAIN (ANALYZE,BUFFERS)` theo quyền/môi trường được duyệt; giữ query plan/version.
- [ ] Kiểm Sort/WindowAgg, actual rows, temp spill, buffers, memory, CPU và P95/P99.
- [ ] Composite/expression indexes phục vụ access pattern, nhưng đánh đổi với write amplification.
- [ ] Không giả index raw theo source_system tự sắp đúng source_priority từ bảng join.
- [ ] Filter partitions/batch/as-of **sớm** nhưng vẫn ghi audit của rows không eligible.
- [ ] Partitioning không làm mất cross-partition current key/authority semantics.
- [ ] Khi local preaggregate retries, còn **content variants + exact counts + evidence**.
- [ ] Distributed local top1 có final global key merge và conflict check.
- [ ] Không đưa full `ARRAY_AGG` của hot keys vào memory; dùng bounded sample + full restricted evidence ref.
- [ ] Incremental key-state có history đủ replay horizon, CDC ordering và atomic commit/ack.
- [ ] Nếu index/state/manifest chưa đủ, báo `UNASSESSED/UNKNOWN` thay vì exact PASS.
- [ ] Dual-run old/new algorithm so **chosen row IDs, group verdict sets, missing keys và coverage**, không chỉ counts.
- [ ] Benchmark ghi hardware, data distribution, concurrency, source snapshot/policy version và resource budget.
- [ ] Không báo speedup/P95 chưa đo; fixture nhỏ không dự đoán throughput trên 100M rows.
- [ ] Test phát hiện lựa chọn không ổn định khi đảo order input hoặc thay kế hoạch thực thi.

### 33.5. Governance, bảo mật và vận hành

- [ ] Raw order/customer IDs, payload và PII không vào public dashboards/log labels; evidence có restricted refs.
- [ ] Tenant isolation và source authorization được enforce ở DB/API/object storage, không chỉ UI.
- [ ] Các source policy/normalization changes có approval, migration dry run và versioned impact diff.
- [ ] Incident runbook phân biệt ranking bug, source conflict, CDC tombstone và completeness gap.
- [ ] Không dùng source event time NULL, unknown authority hoặc stale policy để ép một representative giả.
- [ ] Có regression tests cho source priority, tie, same-version conflict, DELETE, future-effective, tenant và raw variants.
- [ ] Có positive tests của nguồn sạch để policy không BLOCK tất cả.
- [ ] Phát hiện metrics collector stale và missing source partitions; “0 lỗi” không tự là PASS.
- [ ] Phân biệt **technical fix**, **publication correction** và **consumer remediation** trước khi đóng incident.
- [ ] Kết luận bài thực hành chỉ là **fixture-level evidence**, chưa phải Content QA hay production certification.

## 34. Ghi nhớ

Hàm cửa sổ giúp chọn bản ghi đại diện một cách **tường minh và có thể tái lập**, nhưng `ROW_NUMBER()=1` chỉ trả **một hàng kỹ thuật cho mỗi partition**. Tính đúng đến từ **khóa nhóm được định nghĩa rõ, nguồn có thẩm quyền, phiên bản và thời gian hiệu lực, kiểm tra same-tier content, expected manifest và quyết định phê duyệt**. `RANK`/`DENSE_RANK` cho thấy các giá trị ngang hạng; `FIRST_VALUE` và `LAST_VALUE` cần được hiểu cùng window frame; `LAG`/`LEAD` hỗ trợ lịch sử nhưng không tự chữa dữ liệu thiếu hoặc mâu thuẫn.

Trong fixture **DATA_QUALITY**, **19 raw emissions** gồm **17 candidate-eligible rows**, **1 invalid event timestamp** và **1 future-effective record**. Các dòng đủ điều kiện thuộc **10 logical tenant/order keys**, có **7 nhóm nhiều emissions**. `ROW_NUMBER` trả **10 technical candidate rows**, nhưng top-tier audit chỉ cho **7 active proposals**, **1 DELETE tombstone** và **2 keys WITHHELD_CONFLICT**. Manifest có đủ 10 historical keys không làm batch PASS: theo chính sách critical của bài, **invalid row và two conflicts buộc BLOCK release**; không có hàng nào trong fixture được tuyên đã publish.

Quy trình đáng tin là **trusted snapshot/manifest → validate key/time/source authority → versioned canonicalization → ROW_NUMBER candidates + DENSE_RANK business ties → content conflict and tombstone audit → expected/actual reconciliation → release gate/approval → versioned current projection → downstream verification**. **Một dòng đứng đầu không nhất thiết là dòng đúng; tối ưu triển khai SQL có giá trị khi nó giữ được cả tính chính xác, khả năng giải thích và bằng chứng về những dòng không được chọn.**











