# Phát hiện trùng lặp theo khóa bằng GROUP BY và HAVING

Một bảng đơn hàng có **18 dòng**, nhưng nguồn thực sự gửi **14 sự kiện định danh khác nhau**. Trong đó, ba sự kiện được giao lại nguyên vẹn do retry; một sự kiện được giao lại **với payload khác**; hai cặp sự kiện khác ID lại cùng mô tả một giao dịch nghiệp vụ. Nếu chỉ chạy:

```sql
SELECT order_id, COUNT(*)
FROM raw_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

ta sẽ thấy nhiều nhóm “trùng”, nhưng không biết nhóm nào là **retry bình thường**, nhóm nào là **xung đột không được phép chọn đại**, và nhóm nào thật sự vi phạm quy tắc **mỗi giao dịch nghiệp vụ chỉ xuất hiện một lần**. Xóa tất cả dòng trùng, dùng `DISTINCT` bừa bãi hoặc giữ dòng mới nhất có thể làm mất dấu vết nguồn, sai tiền và khiến pipeline trông “đạt” dù chưa xử lý nguyên nhân.

Bài **“Phát hiện trùng lặp theo khóa bằng GROUP BY và HAVING”** thuộc chương **Triển khai với SQL**, mô-đun **DATA_QUALITY**. Phạm vi mô-đun đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** bằng data profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý dữ liệu lỗi và kiểm soát pipeline với SQL/Java. Trong bài này, **uniqueness** được kiểm bằng PostgreSQL 15+ theo đúng **business grain và source identity**, đồng thời kết nối kết quả với completeness, accuracy, consumer readiness, quarantine và bằng chứng kiểm toán.

> **Nguyên tắc cốt lõi:** `GROUP BY ... HAVING COUNT(*) > 1` là phép phát hiện **nhóm có nhiều dòng theo khóa được chọn**. Nó **không tự trả lời** những dòng đó có cùng sự kiện, cùng thực thể, retry vô hại, cập nhật hợp lệ hay giao dịch bị nhân bản. Định nghĩa khóa, population, namespace, thời gian, payload/version và hậu quả sử dụng phải được chốt **trước khi** ra quyết định xóa/giữ/quarantine.

Các dữ liệu, ngưỡng và con số trong bài là fixture giả định phục vụ học tập. SQL tạo bảng chỉ chạy trong **database/schema thử nghiệm được phép sử dụng**, không thực hiện trực tiếp trên production.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt **physical duplicate row**, **delivery retry**, **source event-ID conflict**, **business-key duplicate**, **entity match** và **legitimate correction/version**.
2. Xác định grain, namespace, source window, tenant, event kind, trạng thái và **phạm vi thời gian của uniqueness**.
3. Viết `GROUP BY`/`HAVING` để tìm khóa có nhiều dòng, đếm **nhóm trùng, số dòng liên quan và số dòng vượt mức một**.
4. Dùng `COUNT(*)`, `COUNT(DISTINCT ...)`, `FILTER`, `ARRAY_AGG`, `STRING_AGG` và `MIN/MAX` đúng ngữ nghĩa.
5. Tránh nhầm lẫn `WHERE` với `HAVING`, `NULL` với khóa rỗng, normalization với dedup, hoặc row count với business-event count.
6. Thiết kế quy trình hai tầng: **kiểm event identity + hash/payload trước**, rồi **kiểm uniqueness theo business key** trên canonical events không xung đột.
7. Không chọn `ROW_NUMBER()=1` tùy ý khi hai facts mâu thuẫn và chưa có chính sách source-authoritative.
8. Dựng fixture PostgreSQL gồm **15 events kỳ vọng, 18 attempts, 14 event IDs, 3 retries giống hệt, 1 event-ID conflict, 2 duplicate business-key groups**, đi tới **9 accepted + 5 quarantined**.
9. Kiểm `manifest→observed event keys→decision→accepted facts`, đối soát chính xác khóa/giá trị và lưu provenance.
10. Mô tả idempotency, global uniqueness, cross-window/late events, CDC corrections, concurrent writes, indexes và chi phí group-by.
11. Viết Java 17+ để phân nhóm theo identity/business grain, nhận biết payload conflict, thống kê và kiểm các số trong fixture.
12. Thiết kế test/monitor/alert, đánh giá rủi ro theo consumer và 20 bài thực hành có lời giải.

## 2. “Trùng” là một kết luận phụ thuộc khóa

Cùng một bảng có thể được xem qua nhiều grain:

| Grain | Khóa ví dụ | Trùng có nghĩa gì? |
|---|---|---|
| **Delivery attempt** | `tenant,source,delivery_id` | Một attempt ID được gửi/ghi lặp trái contract |
| **Source event identity** | `tenant,source,event_id` | Một event có nhiều attempts; có thể benign retry hoặc conflict |
| **Business event** | `tenant,source,order_id,event_kind` | Nhiều distinct event IDs cùng mô tả SALE_CONFIRMED cho một order |
| **Entity** | `tenant,customer_id` | Một khách hàng có thể có rất nhiều orders, hoàn toàn hợp lệ |
| **Correction/version** | `tenant,source,event_id,source_version` | Những versions khác nhau có thể là history hợp lệ |
| **Fact publication** | `snapshot,tenant,source,event_id` | Một accepted event tạo nhiều facts trong một revision |
| **Cross-window ledger** | `tenant,source,order_id,event_kind` qua nhiều windows | Vi phạm global business invariant, nếu hợp đồng áp dụng xuyên thời gian |

Ví dụ **hai sự kiện E007 và E013** có `order_id='O007'`, `event_kind='SALE_CONFIRMED'`, nhưng có **hai event IDs khác nhau** và amounts khác nhau. Đây là **duplicate business group mâu thuẫn**, không phải hai retries của một event ID.

Ngược lại **D002/R002** có cùng source event ID E002, cùng business identity, cùng payload: đây có thể là **at-least-once delivery retry** mà sink phải xử lý idempotent, không phải hai giao dịch để cộng tiền hai lần.

### 2.1. Định nghĩa grain trước khi viết SQL

Fixture chọn:

```text
raw attempt identity:
  source_snapshot_id + tenant_id + source_system + delivery_id

source event identity:
  source_snapshot_id + tenant_id + source_system + event_id

business uniqueness:
  source_snapshot_id + tenant_id + source_system
  + normalized_order_id + event_kind

consumer accepted fact identity:
  source_snapshot_id + tenant_id + source_system + event_id

consumer accepted business uniqueness:
  source_snapshot_id + tenant_id + source_system
  + normalized_order_id + event_kind
```

**Source snapshot** được dùng để cô lập bài thực hành. Nếu contract đòi uniqueness **xuyên snapshots/ngày**, không đưa snapshot vào business key cuối cùng khi kiểm global ledger. Ngược lại, khi một event được phép có nhiều revisions, phải bổ sung **version/effective-time semantics** trước khi gọi mọi lặp lại là lỗi.

### 2.2. Khóa ghép phải đủ và không thừa

- Bỏ `tenant_id`: cùng order ID ở hai tenants bị ghép sai.
- Bỏ `source_system` khi mỗi source có namespace riêng: có thể tạo false duplicate; nhưng với integration xuyên source có thể cần **canonical global identity** khác.
- Bỏ `event_kind`: CREATED và CANCELLED của cùng order bị coi là một.
- Thêm `delivery_id` vào khóa nghiệp vụ: sẽ **che tất cả lỗi trùng giao dịch** vì mỗi retry có ID giao riêng.
- Thêm `event_id` vào business key: E007/E013 trở thành hai nhóm khác và duplicate không được phát hiện.
- Thêm `amount_minor` để định nghĩa “trùng”: hai giao dịch cùng business key nhưng **amount khác** sẽ không bị đánh dấu, trong khi chúng chính là tình huống nguy hiểm nhất.

**Khóa dùng để phát hiện và các thuộc tính dùng để đối chiếu nội dung là hai bộ khác nhau.**

## 3. Các loại trùng cần phân biệt trong Data Quality

| Loại | Dấu hiệu | Điều gì được làm? |
|---|---|---|
| **Identical delivery retry** | Same event ID + cùng fingerprint và typed payload, nhiều delivery IDs | Giữ audit attempts; xử lý effect một lần |
| **Same-ID different-payload conflict** | Same event ID nhưng hash/typed payload khác mà không có correction protocol | **BLOCK/QUARANTINE** identity, không tự chọn |
| **Business-key duplicate** | Hai distinct stable event IDs cùng business grain | **QUARANTINE/triage** theo chính sách; không cộng cả hai |
| **Exact physical row repeat** | Các cột được xét giống hệt | Xem lại delivery semantics; row metadata thường khác |
| **Legitimate lifecycle event** | Cùng order, khác event kind hoặc version đúng contract | Không gán duplicate nhầm |
| **Authorized correction** | Source version tăng, supersedes hợp lệ, ordering có authority | Áp dụng version policy, lưu history |
| **Entity near-duplicate** | Hai customer có tên/địa chỉ giống | Entity matching có evidence, không chỉ `GROUP BY` |
| **Ingestion artifact** | Fan-out join nhân rows | Sửa join/reference cardinality; không đổ lỗi source |
| **Republished fact** | Cùng event qua nhiều publication revisions | Pin revision; không cộng hai lần |
| **Missing business key** | Order ID NULL/blank | Lỗi requiredness, không tự coi mọi NULL là một thực thể |

**Một nhóm có `COUNT(*)=2` không đủ để biết nên chọn `MIN`, `MAX`, `ROW_NUMBER` hay chặn cả nhóm.** Muốn lựa chọn cần **nguồn có thẩm quyền** xác nhận revision mới đúng hoặc business rules về duplicate handling.

## 4. Fixture: 15 source expected, 18 attempts, 14 event IDs

Nguồn `ORDER_API` của tenant `T1` cam kết gửi 15 source events duy nhất trong một cửa sổ UTC. Raw receiver giữ **mọi delivery attempts**, không xóa retries trước khi lập bằng chứng.

```text
source_snapshot_id      source-W0-v1
tenant                  T1
source                  ORDER_API
source_window           [2026-12-10T10:00:00Z,
                         2026-12-10T10:10:00Z)
source_receipt_cutoff   2026-12-10T10:16:00Z
verified manifest       expected unique source event IDs = 15
expected partitions     P0=8, P1=7
observed unique IDs     P0=8, P1=6 (total 14)
delivery attempts       18
extra attempts          4
identical benign retries 3: E002, E004, E012
same-ID payload conflict 1: E009
business duplicate groups 2: O007, O010
business-ambiguous events 4: E007,E013,E010,E014
stable accepted events  9
quarantined events      5
```

Bảng source unique event IDs:

| Event ID | Order ID | Partition | Amount VND minor | Ghi chú |
|---|---|---|---:|---|
| E001 | O001 | P0 | 1.000 | Hợp lệ |
| E002 | O002 | P0 | 2.000 | Thêm một retry giống hệt |
| E003 | O003 | P0 | 3.000 | Hợp lệ |
| E004 | O004 | P0 | 4.000 | Thêm một retry giống hệt |
| E005 | O005 | P0 | 5.000 | Hợp lệ |
| E006 | O006 | P0 | 6.000 | Hợp lệ |
| E007 | **O007** | P0 | 7.000 | Trùng business key với E013 |
| E008 | O008 | P0 | 8.000 | Hợp lệ |
| E009 | O009 | P1 | **9.000** | Retry cùng ID nhưng amount **9.500** |
| E010 | **O010** | P1 | 10.000 | Trùng business key với E014 |
| E011 | O011 | P1 | 11.000 | Hợp lệ |
| E012 | O012 | P1 | 12.000 | Thêm một retry giống hệt |
| E013 | **O007** | P1 | 13.000 | Business duplicate của E007 |
| E014 | **O010** | P1 | 14.000 | Business duplicate của E010 |

**Tất cả 14 events có `event_kind='SALE_CONFIRMED'` và `currency='VND'`.** E009 có hai payloads trong cùng event version 1, **không được xem là correction versioned**. E007/E013 và E010/E014 không có liên kết supersedes; cũng không được mặc định chọn bản có `amount_minor` lớn hơn.

### 4.1. Phân rã 18 attempts

```text
first delivery attempts:
  D001 ... D014                 14

additional deliveries:
  R002 = identical payload of E002
  R004 = identical payload of E004
  R009 = same event E009, amount 9500 vs 9000
         and different payload fingerprint
  R012 = identical payload of E012

total: 14 + 4 = 18
distinct source event IDs: 14
```

Nếu dùng `COUNT(*)` trên bảng attempts để đo source completeness, ta được **18/15=120%** — sai vì mẫu số là **unique source event IDs**, không phải delivery attempts.

### 4.2. Các con số phải nhất quán

| Đơn vị đếm | Kết quả |
|---|---:|
| Attempts | **18** |
| Distinct source event IDs | **14** |
| Extra attempts trên first deliveries | **4** |
| Event IDs có ≥2 attempts | **4** |
| Benign retry event IDs | **3** |
| Conflicting event IDs | **1** |
| Distinct raw business keys (gồm E009 xung đột) | **12** |
| Stable event IDs sau loại conflict | **13** |
| Business keys của stable events | **11** |
| Business keys bị duplicate | **2** |
| Stable events thuộc duplicate groups | **4** |
| Excess stable events trên “một ID/một business key” | **2** |
| Accepted distinct events | **9** |
| Quarantined distinct events | **5** |
| Accepted fact keys | **9** |
| Accepted amount total | **52.000 VND** |
| Expected unique source events | **15** |
| Missing source event count | **1** |
| Accepted/observed unique | **9/14 ≈ 64,2857%** |
| Accepted/expected unique | **9/15 = 60%** |

Bài intentionally quarantine **cả hai events của mỗi business-ambiguous group**. Quy tắc này bảo thủ, thích hợp khi không có nguồn sửa có thẩm quyền. Một domain có chính sách correction/void xác thực có thể chọn khác, nhưng phải version hóa, đối soát và lưu evidence.

## 5. Công thức GROUP BY/HAVING cơ bản

Mẫu chuẩn:

```sql
SELECT
  business_key,
  COUNT(*) AS rows_in_group
FROM some_table
WHERE <population_filter>
GROUP BY business_key
HAVING COUNT(*) > 1;
```

Điểm cần đọc từng dòng:

- `FROM` chọn **bảng chứa grain nào**: attempts hay unique events?
- `WHERE` lọc **từng row trước khi nhóm**.
- `GROUP BY` chọn **đúng khóa uniqueness**.
- `COUNT(*)` đếm số rows **trong nhóm**.
- `HAVING` lọc **các nhóm sau aggregation**.
- `ORDER BY`/`LIMIT` chỉ chọn thứ tự/hiển thị, không thay định nghĩa duplicate.

### 5.1. Tại sao truy vấn ban đầu có thể gây báo động giả?

```sql
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(*) AS attempts
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(*)>1
ORDER BY order_id;
```

Trên bảng attempts, các khóa **O002, O004, O007, O009, O010, O012** đều có `COUNT(*)=2`: **sáu nhóm**. Nhưng:

- O002/O004/O012 là benign retries.
- O009 là cùng event ID nhưng payload conflict.
- O007/O010 là hai business duplicates từ **distinct event IDs**.

Do đó câu SQL phát hiện **nhóm có nhiều attempts theo business key**, không phải “sáu giao dịch trùng nghiêm trọng”.

### 5.2. COUNT(DISTINCT event_id) giúp tách hai grain

```sql
SELECT
    tenant_id,source_system,
    order_id,event_kind,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT event_id) AS distinct_event_ids,
    ARRAY_AGG(DISTINCT event_id ORDER BY event_id)
      AS event_ids
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY
    tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1
ORDER BY order_id;
```

Kỳ vọng chỉ **O007 và O010**:

```text
O007  attempts=2  distinct_event_ids=2  {E007,E013}
O010  attempts=2  distinct_event_ids=2  {E010,E014}
```

Đây là **candidate business duplicates**. Vẫn phải kiểm **same-ID conflict E009** ở tầng identity riêng; `COUNT(DISTINCT event_id)>1` **không phát hiện** E009 conflict vì cả hai attempts có cùng event ID.

## 6. WHERE và HAVING không hoán đổi tùy ý

SQL xử lý logic cơ bản theo thứ tự:

```text
FROM / JOIN
   ↓
WHERE — loại rows trước nhóm
   ↓
GROUP BY — tạo groups
   ↓
HAVING — lọc groups theo aggregate
   ↓
SELECT
   ↓
ORDER BY / LIMIT
```

Ví dụ đúng để tìm các nhóm có hơn một **distinct** source event ID thuộc `SALE_CONFIRMED`:

```sql
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(DISTINCT event_id) AS unique_events
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND event_kind='SALE_CONFIRMED'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

**`WHERE`** giới hạn nguồn/snapshot/loại event **trước** khi nhóm; **`HAVING`** kiểm `COUNT(DISTINCT event_id)>1` **sau** nhóm.

### 6.1. Bẫy: WHERE lọc quá sớm làm mất duplicate

```sql
-- Không đúng nếu cần xác minh order bị nhân giao dịch
-- ở cả hai loại trạng thái, bởi WHERE đã loại mất
-- những rows không phải SALE_CONFIRMED.
WHERE event_kind='SALE_CONFIRMED'
```

Một business policy khác có thể yêu cầu **một SALE_CONFIRMED mỗi order**, thì filter này đúng. Nhưng nếu policy là “không có duplicate order reference trên toàn source”, filter sẽ che events ở kind khác. **Kết luận phụ thuộc contract, không phụ thuộc cú pháp.**

### 6.2. Bẫy: HAVING COUNT(*) > 1 trên SELECT đã DISTINCT?

```sql
WITH distinct_event AS (
  SELECT DISTINCT
      tenant_id,source_system,event_id,
      order_id,event_kind
  FROM dqdup_attempt
  WHERE source_snapshot_id='source-W0-v1'
)
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(*) AS unique_event_rows
FROM distinct_event
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(*)>1;
```

Câu này trả hai business groups của fixture, nhưng **không kiểm same-ID/different-payload conflict**, vì `DISTINCT` chỉ trên các cột đã chọn có thể **âm thầm bỏ sự khác biệt amount/hash**. Đúng quy trình phải xác minh **mọi attempt thuộc cùng event ID đồng nhất** trước khi chọn một representative.

## 7. Ba số lượng khác nhau: nhóm, affected events, excess rows

Với `GROUP BY key HAVING COUNT(*)>1`, ít nhất có ba metric:

1. **`duplicate_group_count`:** số business keys có nhiều events.
2. **`affected_event_count`:** số distinct events thuộc các nhóm ấy.
3. **`excess_event_count`:** tổng `COUNT(*)−1` theo từng duplicate group (chỉ là số vượt ngưỡng một event/key).

Với O007 và O010, mỗi nhóm có 2 events:

\[
duplicate\_group\_count = 2
\]

\[
affected\_event\_count = 2+2=4
\]

\[
excess\_event\_count = (2-1)+(2-1)=2.
\]

**Không gọi excess=2 là “hai event nên xóa”.** Khi hai events mâu thuẫn, nếu chưa có nguồn xác minh, **cả bốn events đang bị ảnh hưởng và cần quarantine**.

### 7.1. Tỷ lệ nào đúng?

Trên **13 stable source events** sau loại xung đột E009, có **11 business-key groups**:

\[
duplicate\_group\_rate=\frac{2}{11}\approx18.1818\%.
\]

\[
affected\_stable\_event\_rate=\frac{4}{13}\approx30.7692\%.
\]

\[
excess\_stable\_event\_rate=\frac{2}{13}\approx15.3846\%.
\]

Cả ba đúng theo mẫu số tương ứng, **nhưng biểu đạt khác nhau**. Không tự cộng 4 business-ambiguous events và 1 ID-conflicted event rồi chia cho attempts 18 để gọi là “business duplicate rate”.

### 7.2. Retry share là metric khác

\[
extra\_attempts=18-14=4;
\]

\[
extra\_attempt\_share=\frac{4}{18}\approx22.2222\%.
\]

Trong đó có 3 benign retry attempts và 1 conflicting attempt. **Extra attempt** khác **trùng business event** và khác **source event missing**.

## 8. NULL, blank và business key không xác định

Một SQL `GROUP BY order_id` thường gom các rows có `NULL` trong cùng một nhóm. Nếu có 100 records thiếu `order_id`, câu:

```sql
SELECT order_id,COUNT(*)
FROM raw_data
GROUP BY order_id
HAVING COUNT(*)>1;
```

có thể trả **một nhóm NULL với 100 rows**. Đó là **100 events thiếu business key**, không chứng minh tất cả 100 events là **một giao dịch trùng**.

### 8.1. Kiểm requiredness trước khi tìm duplicates

```sql
SELECT
    COUNT(*) FILTER (
      WHERE order_id IS NULL
    ) AS sql_null_key,
    COUNT(*) FILTER (
      WHERE order_id IS NOT NULL
        AND BTRIM(order_id)=''
    ) AS blank_key,
    COUNT(*) FILTER (
      WHERE NULLIF(BTRIM(order_id),'') IS NULL
    ) AS semantic_missing_key
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1';
```

Fixture có **0** vì các order IDs hợp lệ. Trong production, quarantine `MISSING_BUSINESS_KEY` trước khi tính uniqueness theo normalized key.

### 8.2. Chuẩn hóa có thể gây va chạm

Ví dụ `' O007 '` và `'O007'` có thể là cùng order nếu source contract quy định trim ASCII spaces. Nhưng:

- `LOWER(order_id)` có thể gộp hai IDs thực sự khác nếu source **case-sensitive**.
- Loại dấu/chuyển Unicode normalization có thể làm merge sai.
- `COALESCE(order_id,'UNKNOWN')` gộp các nguồn thiếu ID thành một key giả.
- `BTRIM` mặc định trong PostgreSQL không thay toàn bộ Unicode normalization policy.

**Phải version normalization**, lưu raw key, normalized key và rule/collation version để RCA. Khóa trùng phải dựa trên business contract, không phải heuristic tùy ý.

### 8.3. COUNT(DISTINCT) và NULL

`COUNT(DISTINCT order_id)` bỏ qua `NULL` với một expression. Đừng dùng nó một mình để đo completeness hay khẳng định không có missing keys. Với business key ghép, hãy kiểm từng thành phần required trước và không để aggregate trên nullable tuple tạo hiểu nhầm.

## 9. Exact duplicate không giống entity matching

Hai event IDs có cùng:

```text
tenant/source/order_id/event_kind
```

là **exact business-key duplicate** theo contract của bài. Nhưng hai khách hàng có:

```text
"Nguyễn Văn A" và "Nguyen Van A"
```

chỉ là **candidate entity match**. Entity matching đòi normalization, token similarity, reference evidence, threshold và human review; `GROUP BY name` không chứng minh hai người là một.

**Không dùng dedup SQL để gộp khách hàng/thương nhân chỉ vì tên, email hoặc số điện thoại gần giống**, trừ khi đã có authoritative key hoặc quy trình entity resolution được phê duyệt.

## 10. Đặc tả chất lượng của fixture

### 10.1. Input contract

```yaml
source_contract:
  dataset: order_event_attempts
  snapshot: source-W0-v1
  tenant: T1
  source: ORDER_API
  source_event_id_grain: tenant+source+event_id
  delivery_id_grain: tenant+source+delivery_id
  business_grain: tenant+source+order_id+event_kind
  event_kind: SALE_CONFIRMED
  amount_unit: VND minor
  source_version: 1
  manifest:
    expected_unique_source_events: 15
    expected_partitions: {P0: 8, P1: 7}
    closed_verified: true
    source_cutoff_utc: 2026-12-10T10:16:00Z
  retry_policy:
    same_event_same_fingerprint_and_typed_payload: benign
    same_event_conflicting_payload_without_revision: BLOCK
  business_duplicate_policy:
    distinct_event_ids_same_business_key: quarantine_all
    authorized_correction_without_proof: not_allowed
```

Đây là **mẫu bài học**, không phải SLA pháp lý. Nếu business thực sự cho phép nhiều `SALE_CONFIRMED` trên cùng order (ví dụ partial fulfillment), **khóa phải thay đổi** để gồm installment/line/event subtype, không cố “sửa” lỗi bằng `DISTINCT`.

### 10.2. Output contract

```text
source receipt:
  expected unique = 15
  observed unique = 14
  source gap = 1 by manifest count

identity validation:
  benign retry IDs = 3
  conflicting IDs = 1 (E009)

business uniqueness among stable identities:
  stable events = 13
  business groups = 11
  duplicate groups = 2
  ambiguous affected events = 4

decisions:
  accepted = 9
  quarantine = 5 (1 conflict + 4 ambiguous)
  raw→decision key parity = PASS

accepted fact candidate:
  events = 9
  sum amount_minor VND = 52000
  accepted→fact key/value parity = PASS

Finance full-settlement readiness:
  BLOCK because source gap and unresolved duplicates/conflict
```

**Kết quả accepted fact parity PASS** chỉ chứng minh **9 accepted events** được vật hóa đúng; không chứng minh toàn bộ 15 expected events đầy đủ hoặc source không còn lỗi.

## 11. PostgreSQL 15+: schema lưu manifest và attempts

Các câu lệnh từ đây chỉ sử dụng **bảng tiền tố `dqdup_*` trong môi trường thử nghiệm**. Chạy theo thứ tự từ DDL đến seed, profiling, decisions, fact, reconciliation. Không chạy lệnh ghi này trên production.

### 11.1. Manifest expected độc lập

```sql
CREATE TABLE dqdup_manifest (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    part_id TEXT NOT NULL,
    expected_unique BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    source_cutoff TIMESTAMPTZ NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,part_id
    ),
    CHECK (expected_unique>=0)
);
```

**Manifest** là bằng chứng về số unique event IDs kỳ vọng theo partition. Nó **không chứa toàn bộ expected ID set** trong fixture. Vì vậy ta biết missing count=1 trong P1 nhưng **không thể suy chính xác event ID nào chưa đến**.

### 11.2. Bảng mọi delivery attempts

```sql
CREATE TABLE dqdup_attempt (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    delivery_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    order_id TEXT,
    event_kind TEXT,
    event_version INTEGER NOT NULL,
    amount_minor NUMERIC(20,0),
    currency_code TEXT,
    event_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,delivery_id
    ),
    CHECK (event_version>0),
    CHECK (BTRIM(delivery_id)<>''),
    CHECK (BTRIM(event_id)<>'')
);
```

Tại sao `event_id NOT NULL` nhưng `order_id` nullable? Bảng ở đây giả định receiver đã lấy được **source event identity** từ delivery envelope; giữ `order_id` nullable để có thể phát hiện lỗi business key. Nếu thật sự thiếu `event_id`, phải giữ bản tin trong **landing/quarantine envelope keyed by delivery_id** và reason `MISSING_EVENT_ID`; không silently drop vì không insert được vào stage keyed.

**Fingerprint** là dấu vết payload; fixture dùng nhãn `hash-E009-v1`, không phải hash mật mã tính từ bytes thật. Production cần checksum/fingerprint thực, typed-field comparison và correction protocol để tránh false confidence hoặc va chạm/biến đổi serialization.

### 11.3. Quyết định và accepted facts

```sql
CREATE TABLE dqdup_decision (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    reason_code TEXT,
    rule_version TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    CHECK (
      disposition IN ('ACCEPTED','QUARANTINED')
    ),
    CHECK (
      (disposition='ACCEPTED' AND reason_code IS NULL)
      OR
      (disposition='QUARANTINED' AND reason_code IS NOT NULL)
    )
);

CREATE TABLE dqdup_fact (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    UNIQUE (
      source_snapshot_id,tenant_id,source_system,
      order_id,event_kind
    ),
    CHECK (publication_revision>0),
    CHECK (BTRIM(order_id)<>''),
    CHECK (BTRIM(event_kind)<>'')
);
```

Unique constraint trên accepted `order_id,event_kind` là **defense in depth cho fixture và snapshot**, nhưng **không thay full-stream uniqueness**. Nếu hai snapshots cùng business key được publish ở hai thời điểm, mỗi snapshot vẫn có thể đạt local unique; cần **global/consumer ledger** riêng.

## 12. PostgreSQL: seed manifest 15 unique expected

```sql
INSERT INTO dqdup_manifest (
    source_snapshot_id,tenant_id,source_system,
    part_id,expected_unique,
    manifest_closed,manifest_verified,
    source_cutoff,manifest_ref
)
VALUES
('source-W0-v1','T1','ORDER_API',
 'P0',8,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1'),
('source-W0-v1','T1','ORDER_API',
 'P1',7,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1');
```

Mỗi partition manifest đã verified. Nếu manifest chưa verified, không kết luận completeness FINAL từ số 15 trong demo; trạng thái đúng là `UNKNOWN_MANIFEST` cho tới khi có evidence authoritative.

## 13. PostgreSQL: seed 14 first delivery attempts

```sql
INSERT INTO dqdup_attempt (
    source_snapshot_id,tenant_id,source_system,
    delivery_id,event_id,part_id,order_id,
    event_kind,event_version,amount_minor,
    currency_code,event_at,received_at,
    payload_fingerprint
)
SELECT
    'source-W0-v1','T1','ORDER_API',
    'D'||LPAD(i::TEXT,3,'0'),
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=8 THEN 'P0' ELSE 'P1' END,
    CASE
      WHEN i=13 THEN 'O007'
      WHEN i=14 THEN 'O010'
      ELSE 'O'||LPAD(i::TEXT,3,'0')
    END,
    'SALE_CONFIRMED',
    1,
    (i*1000)::NUMERIC(20,0),
    'VND',
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + i*INTERVAL '20 seconds',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
      + i*INTERVAL '1 second',
    'hash-E'||LPAD(i::TEXT,3,'0')||'-v1'
FROM GENERATE_SERIES(1,14) AS g(i);
```

Khi mới insert 14 rows, có 14 distinct `event_id` và **12 distinct business groups** (O007, O010 mỗi nhóm hai events). Khoảng thời gian event và received đều trong cửa sổ/cutoff giả định; source snapshot được coi bất biến.

### 13.1. Không gộp E007/E013 bằng `ORDER BY received_at`

E013 có cùng `order_id='O007'` nhưng amount 13.000, còn E007 amount 7.000. E013 được nhận sau không chứng minh nó thay E007. Nếu source gửi correction hợp lệ phải có **source_event_version, supersedes identity, effective order và authorization**, không suy từ ingest timestamp.

## 14. PostgreSQL: seed 3 benign retries và 1 conflict

```sql
INSERT INTO dqdup_attempt (
    source_snapshot_id,tenant_id,source_system,
    delivery_id,event_id,part_id,order_id,
    event_kind,event_version,amount_minor,
    currency_code,event_at,received_at,
    payload_fingerprint
)
SELECT
    source_snapshot_id,tenant_id,source_system,
    'R'||SUBSTRING(event_id FROM 2),
    event_id,part_id,order_id,
    event_kind,event_version,
    CASE
      WHEN event_id='E009'
        THEN 9500::NUMERIC(20,0)
      ELSE amount_minor
    END,
    currency_code,event_at,
    TIMESTAMPTZ '2026-12-10T10:13:00Z'
      + SUBSTRING(event_id FROM 2)::INT
        * INTERVAL '1 second',
    CASE
      WHEN event_id='E009'
        THEN 'hash-E009-v2'
      ELSE payload_fingerprint
    END
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND delivery_id IN ('D002','D004','D009','D012');
```

Kết quả **18 attempts**:

- E002: D002/R002, cùng order/amount/currency/version/hash.
- E004: D004/R004, cùng payload.
- E012: D012/R012, cùng payload.
- E009: D009=9.000 VND/hash v1; R009=9.500 VND/hash v2 **trong cùng event_version 1**.

**Không xem `hash-E009-v2` là correction hợp lệ chỉ vì tên nhãn chứa “v2”**. Tên fingerprint không phải nguồn sự thật về source revision; `event_version` vẫn 1 và thiếu supersedes protocol. Cần chặn E009 như `PAYLOAD_CONFLICT`.

### 14.1. Kiểm nhanh attempts và unique source event identities

```sql
SELECT
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT (
      tenant_id,source_system,event_id
    )) AS source_event_ids,
    COUNT(*)-
      COUNT(DISTINCT (
        tenant_id,source_system,event_id
      )) AS extra_attempts
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND received_at<=
    TIMESTAMPTZ '2026-12-10T10:16:00Z';
```

Kỳ vọng:

```text
delivery_attempts = 18
source_event_ids  = 14
extra_attempts    = 4
```

Trong fixture, `tenant_id,source_system,event_id` đều non-null nên `COUNT(DISTINCT (tuple))` có ý nghĩa đúng. Trong production có nullable key, **kiểm requiredness trước**, không dùng số distinct làm source truth cho những rows thiếu identity.

## 15. Tầng 1: GROUP BY event_id kiểm cùng identity

Câu `HAVING COUNT(*)>1` theo source identity tìm event IDs có nhiều attempts:

```sql
SELECT
    tenant_id,source_system,event_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT payload_fingerprint)
      AS fingerprints,
    COUNT(DISTINCT (
      part_id,order_id,event_kind,
      event_version,amount_minor,currency_code,event_at
    )) AS typed_payload_variants,
    ARRAY_AGG(delivery_id ORDER BY received_at,delivery_id)
      AS delivery_ids,
    MIN(received_at) AS first_received_at,
    MAX(received_at) AS last_received_at
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,event_id
HAVING COUNT(*)>1
ORDER BY event_id;
```

Expected:

| Event ID | Attempts | Fingerprints | Typed variants | Loại |
|---|---:|---:|---:|---|
| E002 | 2 | 1 | 1 | Benign retry |
| E004 | 2 | 1 | 1 | Benign retry |
| E009 | 2 | **2** | **2** | **PAYLOAD_CONFLICT** |
| E012 | 2 | 1 | 1 | Benign retry |

### 15.1. Vì sao kiểm cả fingerprint lẫn typed payload?

- Hash khác nhau có thể phản ánh serialization/field khác; cần điều tra.
- Hash giống nhau **không phải chứng minh tuyệt đối** nếu canonicalization/mật mã không đủ độ tin cậy.
- Typed payload phải gồm các trường authoritative liên quan: order ID, kind, version, amount, currency, event time, reference version nếu có.
- Metadata vận chuyển như `received_at` hoặc `delivery_id` **được phép khác** giữa retries và không thuộc semantic payload equality.
- Nếu source có correction protocol, các versions khác nhau có thể là **history hợp lệ**, nhưng không thuộc một identity/version bất biến.

**Một rule “chỉ so payload_hash” chưa đủ để đánh giá điều kiện nghiệp vụ; một rule “chỉ so amount” cũng chưa đủ.**

### 15.2. Phân loại retry vs conflict bằng HAVING FILTER

```sql
WITH event_groups AS (
    SELECT
      tenant_id,source_system,event_id,
      COUNT(*) AS attempts,
      COUNT(DISTINCT payload_fingerprint)
        AS fingerprints,
      COUNT(DISTINCT (
        part_id,order_id,event_kind,
        event_version,amount_minor,currency_code,event_at
      )) AS typed_versions
    FROM dqdup_attempt
    WHERE source_snapshot_id='source-W0-v1'
    GROUP BY tenant_id,source_system,event_id
)
SELECT
  COUNT(*) FILTER (
    WHERE attempts>1
      AND fingerprints=1
      AND typed_versions=1
  ) AS benign_retry_event_ids,
  COUNT(*) FILTER (
    WHERE fingerprints>1 OR typed_versions>1
  ) AS conflicting_event_ids,
  SUM(attempts-1) AS extra_attempts
FROM event_groups;
```

Expected **3 benign event IDs, 1 conflict event ID, 4 extra attempts**.

**Không gộp mọi attempts thừa vào “source business duplicate”**. Bên nhận cần giữ delivery ACK/retry evidence để khẳng định xử lý idempotent.

## 16. Tạo view canonical event profile đã kiểm conflict

Một event-level profile giữ **một row/event ID**, nhưng **không âm thầm chấp nhận** conflicting versions. Ta chỉ dùng representative value cho event **không conflict**. Với event conflict, các cột `MIN(...)` trong view là **giá trị phụ trợ để phân loại**, không được publish.

```sql
CREATE VIEW dqdup_event_profile AS
WITH g AS (
  SELECT
    source_snapshot_id,tenant_id,source_system,event_id,
    MIN(part_id) AS part_id,
    MIN(order_id) AS order_id,
    MIN(event_kind) AS event_kind,
    MIN(amount_minor) AS amount_minor,
    MIN(currency_code) AS currency_code,
    MIN(event_version) AS event_version,
    COUNT(*) AS attempts,
    COUNT(DISTINCT part_id) AS partitions_seen,
    COUNT(DISTINCT payload_fingerprint) AS fingerprints,
    COUNT(DISTINCT (
      order_id,event_kind,event_version,
      amount_minor,currency_code,event_at
    )) AS typed_payloads
  FROM dqdup_attempt
  WHERE source_snapshot_id='source-W0-v1'
  GROUP BY
    source_snapshot_id,tenant_id,
    source_system,event_id
)
SELECT
  g.*,
  NULLIF(BTRIM(order_id),'') AS order_key,
  (
    partitions_seen>1
    OR fingerprints>1
    OR typed_payloads>1
  ) AS identity_conflict
FROM g;
```

Tất cả events có `attempts≥1`; E009 có `identity_conflict=TRUE`. Nếu event key thiếu, upstream landing/quarantine phải giữ bản tin và chặn canonicalization; bảng fixture đã giả định event ID non-null.

### 16.1. Kiểm view

```sql
SELECT
  event_id,order_key,attempts,
  fingerprints,typed_payloads,
  identity_conflict
FROM dqdup_event_profile
ORDER BY event_id;
```

Kết quả có **14 rows**. E002/E004/E012 có attempts=2, hashes1, typed1, conflictFALSE. E009 có attempts=2, hashes2, typed2, conflictTRUE. Mười events còn lại có attempts1.

### 16.2. Tại sao không dùng SELECT DISTINCT tất cả cột?

`SELECT DISTINCT *` trên delivery attempts vẫn giữ D002/R002 vì `delivery_id`/`received_at` khác. Nếu bỏ các cột đó rồi DISTINCT theo event ID **và amount**, E009 vẫn có hai rows. Nếu DISTINCT **chỉ theo event ID**, E009 có vẻ “sạch” nhưng **che payload conflict**.

Đúng thứ tự: **count/check all attempts → phân loại same-ID conflict → chỉ canonicalize những event không mâu thuẫn**.

## 17. Tầng 2: GROUP BY business key trên stable events

Chỉ những event IDs **không conflict** và có business key đầy đủ mới được đưa vào kiểm uniqueness theo business key:

```sql
CREATE VIEW dqdup_business_profile AS
SELECT
    source_snapshot_id,tenant_id,source_system,
    order_key,event_kind,
    COUNT(*) AS distinct_event_ids,
    ARRAY_AGG(event_id ORDER BY event_id)
      AS event_ids,
    MIN(amount_minor) AS min_amount_minor,
    MAX(amount_minor) AS max_amount_minor
FROM dqdup_event_profile
WHERE NOT identity_conflict
  AND order_key IS NOT NULL
  AND event_kind IS NOT NULL
GROUP BY
    source_snapshot_id,tenant_id,source_system,
    order_key,event_kind;
```

**Một row trong `dqdup_event_profile` = một distinct source event ID.** Vì thế `COUNT(*)` ở view `dqdup_business_profile` đếm **distinct stable event IDs**, không đếm delivery attempts.

### 17.1. HAVING tìm groups thật sự có ≥2 stable IDs

```sql
SELECT
    tenant_id,source_system,order_key,event_kind,
    COUNT(*) AS distinct_event_ids,
    ARRAY_AGG(event_id ORDER BY event_id)
      AS event_ids,
    MIN(amount_minor) AS min_amount,
    MAX(amount_minor) AS max_amount
FROM dqdup_event_profile
WHERE source_snapshot_id='source-W0-v1'
  AND NOT identity_conflict
  AND order_key IS NOT NULL
  AND event_kind IS NOT NULL
GROUP BY
    tenant_id,source_system,order_key,event_kind
HAVING COUNT(*)>1
ORDER BY order_key;
```

Expected:

```text
O007  2  {E007,E013}  min=7000   max=13000
O010  2  {E010,E014}  min=10000  max=14000
```

**Hai nhóm này có amount khác**, nên không được gọi “exact duplicate payload” hoặc auto-merge mà không có source authority.

### 17.2. Tìm groups có value conflict

```sql
SELECT
    order_key,event_kind,
    COUNT(*) AS events,
    COUNT(DISTINCT amount_minor)
      AS amount_variants,
    MIN(amount_minor) AS min_amount,
    MAX(amount_minor) AS max_amount
FROM dqdup_event_profile
WHERE source_snapshot_id='source-W0-v1'
  AND NOT identity_conflict
  AND order_key IS NOT NULL
  AND event_kind IS NOT NULL
GROUP BY order_key,event_kind
HAVING COUNT(*)>1
   AND COUNT(DISTINCT amount_minor)>1
ORDER BY order_key;
```

Expected **O007/O010**. Nếu two events trùng business key **và cùng amount**, chúng vẫn có thể là business duplicates; **same amount không chứng minh giao dịch là một**. Rule `HAVING COUNT(*)>1` vẫn là chính; payload comparison chỉ cung cấp mức độ mâu thuẫn.

## 18. SQL: tính chính xác duplicate metrics từ business profile

```sql
SELECT
    COUNT(*) AS stable_business_groups,
    SUM(distinct_event_ids)
      AS stable_event_ids,
    COUNT(*) FILTER (
      WHERE distinct_event_ids>1
    ) AS duplicate_groups,
    COALESCE(
      SUM(distinct_event_ids) FILTER (
        WHERE distinct_event_ids>1
      ),0
    ) AS affected_events,
    COALESCE(
      SUM(distinct_event_ids-1) FILTER (
        WHERE distinct_event_ids>1
      ),0
    ) AS excess_events
FROM dqdup_business_profile
WHERE source_snapshot_id='source-W0-v1';
```

Expected:

```text
stable_business_groups = 11
stable_event_ids       = 13
duplicate_groups       = 2
affected_events        = 4
excess_events          = 2
```

### 18.1. Không chia cho mẫu số không cùng grain

Một quality scorecard nên ghi:

```text
business_dup_group_rate      = 2/11  = 18.1818%
affected_stable_event_rate   = 4/13  = 30.7692%
excess_stable_event_rate     = 2/13  = 15.3846%
conflicted_event_rate        = 1/14  = 7.1429%
extra_attempt_share          = 4/18  = 22.2222%
```

Đừng dùng `duplicate_groups/18 attempts` rồi so với mục tiêu thiết kế trên `event IDs`; khác đơn vị. Nếu một rule chỉ áp dụng cho `SALE_CONFIRMED`, mẫu số phải là số events trong đúng scope, không lẫn CANCELLED/REFUND.

### 18.2. Không cộng tỷ lệ rời rạc thành tổng lỗi

Hai sets **business duplicate affected events** và **event-ID conflicted events** không overlap trong fixture vì ta loại conflict trước. Nhưng trong nguồn thật, một event có thể vừa conflict vừa thuộc group business duplicate theo một attempt. **Không mặc định `sum(metric counts)` = unique failed events**; cần `COUNT(DISTINCT event_id)` của tập event failure evidence, hoặc event–rule association cho mọi violations.

## 19. SQL: tạo một hàng phân loại cho mỗi source event ID

Ta gán reason có thứ tự:

1. `PAYLOAD_CONFLICT` cho cùng event ID/khác typed payload hoặc hash.
2. `MISSING_BUSINESS_KEY` nếu order/event kind không đủ.
3. `AMBIGUOUS_BUSINESS_DUPLICATE` nếu group có hơn một stable event ID.
4. `UNKNOWN_BUSINESS_PROFILE` nếu đáng ra group phải có nhưng join thiếu.
5. `ACCEPTED` nếu không có lỗi.

```sql
CREATE VIEW dqdup_classified AS
SELECT
    p.source_snapshot_id,
    p.tenant_id,
    p.source_system,
    p.event_id,
    p.part_id,
    p.order_key,
    p.event_kind,
    p.amount_minor,
    p.currency_code,
    p.attempts,
    p.identity_conflict,
    COALESCE(b.distinct_event_ids,0)
      AS stable_business_group_size,
    CASE
      WHEN p.identity_conflict
        THEN 'PAYLOAD_CONFLICT'
      WHEN p.order_key IS NULL
        OR p.event_kind IS NULL
        THEN 'MISSING_BUSINESS_KEY'
      WHEN b.distinct_event_ids IS NULL
        THEN 'UNKNOWN_BUSINESS_PROFILE'
      WHEN b.distinct_event_ids>1
        THEN 'AMBIGUOUS_BUSINESS_DUPLICATE'
      ELSE NULL
    END AS primary_reason
FROM dqdup_event_profile p
LEFT JOIN dqdup_business_profile b
  ON b.source_snapshot_id=p.source_snapshot_id
 AND b.tenant_id=p.tenant_id
 AND b.source_system=p.source_system
 AND b.order_key=p.order_key
 AND b.event_kind=p.event_kind;
```

**Không tự cho ACCEPTED khi b không match ngoài ý muốn.** `UNKNOWN_BUSINESS_PROFILE` cần fail-closed ở production; reason code này là guard phát hiện lỗi trong quality evaluator.

### 19.1. Kết quả phân loại

```sql
SELECT
    COALESCE(primary_reason,'ACCEPTED') AS outcome,
    COUNT(*) AS distinct_source_event_ids
FROM dqdup_classified
GROUP BY 1
ORDER BY 1;
```

Expected:

```text
ACCEPTED                        9
AMBIGUOUS_BUSINESS_DUPLICATE    4
PAYLOAD_CONFLICT                1
TOTAL                          14
```

**O007 và O010 mỗi nhóm quarantine cả hai events.** E009 quarantine vì event identity conflict, không bị giữ amount 9.000 hay 9.500 tùy ý.

### 19.2. Liệt kê 9 accepted event IDs

```sql
SELECT
    event_id,order_key,amount_minor
FROM dqdup_classified
WHERE primary_reason IS NULL
ORDER BY event_id;
```

Expected:

```text
E001 O001  1000
E002 O002  2000
E003 O003  3000
E004 O004  4000
E005 O005  5000
E006 O006  6000
E008 O008  8000
E011 O011 11000
E012 O012 12000
```

Sum \(1+2+3+4+5+6+8+11+12=52\) nghìn VND minor.

## 20. SQL: giữ toàn bộ affected keys và reasons

### 20.1. Tìm các events cần review theo business group

```sql
SELECT
    c.order_key,c.event_kind,
    c.event_id,c.amount_minor,
    c.primary_reason,
    b.event_ids AS affected_event_set
FROM dqdup_classified c
JOIN dqdup_business_profile b
  ON b.source_snapshot_id=c.source_snapshot_id
 AND b.tenant_id=c.tenant_id
 AND b.source_system=c.source_system
 AND b.order_key=c.order_key
 AND b.event_kind=c.event_kind
WHERE b.distinct_event_ids>1
ORDER BY c.order_key,c.event_id;
```

Expected E007/E013 và E010/E014, kèm **mỗi nhóm đầy đủ event IDs**. Khi tạo ticket RCA, có thể đưa group key, count, min/max amount, source hash evidence và owner vào case mà không cần copy raw payload không kiểm soát.

### 20.2. Tìm conflicting attempts ngay từ raw

```sql
SELECT
    event_id,delivery_id,order_id,
    amount_minor,event_version,
    payload_fingerprint,received_at
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND event_id IN (
    SELECT event_id
    FROM dqdup_event_profile
    WHERE identity_conflict
  )
ORDER BY event_id,received_at,delivery_id;
```

Expected D009 và R009 với **amount 9000 vs 9500**. **Không** loại D009 khỏi raw evidence khi phát hiện R009; cả hai là chứng cứ cần source producer giải thích.

### 20.3. Primary reason không nhất thiết đủ cho mọi lỗi

Nếu production cho phép một event vừa có `MISSING_BUSINESS_KEY` vừa `INVALID_AMOUNT`, view `primary_reason` chỉ giữ reason ưu tiên. Nên có thêm bảng `(snapshot,event_id,rule_id,rule_version,details,evidence_ref)` để lưu **tất cả violations**, và bảng decision riêng để ra **một disposition/event**. Không cộng số violations của các rules thành unique failed events.

## 21. SQL: ghi decisions và bảo toàn sự kiện nguồn

```sql
INSERT INTO dqdup_decision (
    source_snapshot_id,tenant_id,source_system,
    event_id,disposition,reason_code,
    rule_version,decided_at
)
SELECT
    source_snapshot_id,tenant_id,source_system,
    event_id,
    CASE
      WHEN primary_reason IS NULL
        THEN 'ACCEPTED'
      ELSE 'QUARANTINED'
    END,
    primary_reason,
    'dq-unique-v1',
    TIMESTAMPTZ '2026-12-10T10:18:00Z'
FROM dqdup_classified;
```

Trong demo chỉ chạy insert **một lần**. Production cần source/run/version/evidence identities và idempotent write semantics; không dùng `ON CONFLICT DO NOTHING` để che một `same-run ID / different source payload`.

### 21.1. Kiểm decision counts

```sql
SELECT
    COUNT(*) AS decision_events,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPTED'
    ) AS accepted,
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    ) AS quarantined,
    COUNT(*) FILTER (
      WHERE reason_code='PAYLOAD_CONFLICT'
    ) AS id_conflicts,
    COUNT(*) FILTER (
      WHERE reason_code='AMBIGUOUS_BUSINESS_DUPLICATE'
    ) AS business_ambiguous
FROM dqdup_decision
WHERE source_snapshot_id='source-W0-v1';
```

Expected:

```text
decision_events  = 14
accepted         = 9
quarantined      = 5
id_conflicts     = 1
business_ambiguous = 4
```

**Đã quyết định 14/14 observed events** không có nghĩa nguồn cung cấp đầy đủ 15 expected events.

### 21.2. Raw event key→decision key parity

```sql
WITH raw_ids AS (
  SELECT
    source_snapshot_id,tenant_id,
    source_system,event_id
  FROM dqdup_event_profile
),
decision_ids AS (
  SELECT
    source_snapshot_id,tenant_id,
    source_system,event_id
  FROM dqdup_decision
),
diff AS (
  SELECT CASE
      WHEN r.event_id IS NULL
        THEN 'DECISION_WITHOUT_RAW'
      WHEN d.event_id IS NULL
        THEN 'RAW_WITHOUT_DECISION'
      ELSE 'MATCH'
    END AS result
  FROM raw_ids r
  FULL OUTER JOIN decision_ids d
    ON d.source_snapshot_id=r.source_snapshot_id
   AND d.tenant_id=r.tenant_id
   AND d.source_system=r.source_system
   AND d.event_id=r.event_id
)
SELECT result,COUNT(*) AS event_ids
FROM diff GROUP BY result ORDER BY result;
```

Kỳ vọng chỉ **MATCH=14**. Đếm `COUNT(decision)=COUNT(raw)` không đủ vì một key thiếu và một key thừa có thể triệt tiêu số lượng.

## 22. SQL: accepted-only facts với hai uniqueness constraints

**Fact** của fixture phải có một row per accepted source event và một row per business key trong scope. Nếu cố insert cả E007 và E013 vào fact, unique business key constraint giúp ngăn một số dạng lỗi, nhưng **không bảo đảm provenance** nên phải có quality gate trước.

```sql
INSERT INTO dqdup_fact (
    source_snapshot_id,tenant_id,source_system,
    event_id,order_id,event_kind,
    amount_minor,currency_code,publication_revision
)
SELECT
    c.source_snapshot_id,c.tenant_id,
    c.source_system,c.event_id,
    c.order_key,c.event_kind,
    c.amount_minor,c.currency_code,1
FROM dqdup_classified c
JOIN dqdup_decision d
  ON d.source_snapshot_id=c.source_snapshot_id
 AND d.tenant_id=c.tenant_id
 AND d.source_system=c.source_system
 AND d.event_id=c.event_id
WHERE d.disposition='ACCEPTED'
  AND c.primary_reason IS NULL;
```

Expected **9 fact candidate rows**, no duplicate business key. Trong production, transaction/outbox/revision/consumer ACL quyết định publication; **bảng fact có dữ liệu không có nghĩa Finance được phép quyết toán**.

### 22.1. Check duplicate business keys ngay trên fact

```sql
SELECT
    tenant_id,source_system,
    order_id,event_kind,
    COUNT(*) AS fact_rows
FROM dqdup_fact
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(*)>1;
```

Kỳ vọng **không row**. Unique constraint đã chặn dạng lỗi này **trong snapshot**, nhưng query vẫn hữu ích khi audit hệ thống/warehouse không có constraint hoặc đối soát giữa layers.

### 22.2. Check count và total theo currency

```sql
SELECT
    currency_code,
    COUNT(*) AS accepted_fact_events,
    SUM(amount_minor) AS amount_minor_total
FROM dqdup_fact
WHERE source_snapshot_id='source-W0-v1'
GROUP BY currency_code;
```

Expected:

```text
VND   9   52000
```

Đây là **tổng của 9 accepted facts**, không phải tổng authoritative của 15 source expected events. Một event đã quarantine E009 có hai amounts; không thể dùng tổng raw attempts để tính settlement.

## 23. SQL: accepted→fact exact key/value reconciliation

`COUNT(*)` và `SUM(amount)` có thể bằng nhau dù keys khác hoặc amounts sai bù trừ. Dùng full outer comparison trên **cùng approved snapshot/revision**:

```sql
WITH accepted AS (
  SELECT
    c.source_snapshot_id,
    c.tenant_id,c.source_system,
    c.event_id,c.order_key AS order_id,
    c.event_kind,c.amount_minor,
    c.currency_code
  FROM dqdup_classified c
  JOIN dqdup_decision d
    ON d.source_snapshot_id=c.source_snapshot_id
   AND d.tenant_id=c.tenant_id
   AND d.source_system=c.source_system
   AND d.event_id=c.event_id
  WHERE d.disposition='ACCEPTED'
    AND c.primary_reason IS NULL
),
facts AS (
  SELECT
    source_snapshot_id,tenant_id,source_system,
    event_id,order_id,event_kind,
    amount_minor,currency_code
  FROM dqdup_fact
),
diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL
        THEN 'EXTRA_FACT_KEY'
      WHEN f.event_id IS NULL
        THEN 'MISSING_FACT_KEY'
      WHEN a.order_id IS DISTINCT FROM f.order_id
        OR a.event_kind IS DISTINCT FROM f.event_kind
        OR a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency_code IS DISTINCT FROM f.currency_code
        THEN 'VALUE_OR_BUSINESS_KEY_MISMATCH'
      ELSE 'MATCH'
    END AS parity_result
  FROM accepted a
  FULL OUTER JOIN facts f
    ON a.source_snapshot_id=f.source_snapshot_id
   AND a.tenant_id=f.tenant_id
   AND a.source_system=f.source_system
   AND a.event_id=f.event_id
)
SELECT parity_result,COUNT(*) AS event_ids
FROM diff
GROUP BY parity_result
ORDER BY parity_result;
```

Expected **MATCH=9**, không missing/extra/value mismatch. `IS DISTINCT FROM` phát hiện khi một phía nullable, khác với `<>` trả UNKNOWN. Vì accepted facts bắt buộc có business key/amount, requiredness cần có gate trước comparison.

### 23.1. Đừng bỏ event ID khỏi join kiểm parity

Nếu join accepted và facts chỉ theo `order_id`, một row thay source event ID nhưng cùng business key có thể **match sai**. Parity phải kiểm **event identity** rồi so business key/amount/currency, không chỉ join theo business identifier.

## 24. SQL: source completeness độc lập với duplicates

Verified source manifest kỳ vọng:

```text
P0 expected unique source event IDs = 8
P1 expected unique source event IDs = 7
GLOBAL = 15
```

Raw attempts có nhiều retries nhưng distinct event IDs:

```text
P0 observed unique = 8
P1 observed unique = 6
GLOBAL = 14
```

### 24.1. Manifest→observed per partition

```sql
WITH observed AS (
  SELECT
    source_snapshot_id,tenant_id,source_system,
    part_id,
    COUNT(*) AS observed_unique_event_ids
  FROM dqdup_event_profile
  GROUP BY
    source_snapshot_id,tenant_id,source_system,part_id
)
SELECT
    m.part_id,m.expected_unique,
    COALESCE(o.observed_unique_event_ids,0)
      AS observed_unique,
    m.expected_unique-
      COALESCE(o.observed_unique_event_ids,0)
      AS missing_count,
    CASE
      WHEN m.manifest_closed AND m.manifest_verified
        THEN COALESCE(o.observed_unique_event_ids,0)::NUMERIC
          / NULLIF(m.expected_unique,0)
      ELSE NULL
    END AS receipt_coverage,
    CASE
      WHEN NOT m.manifest_closed OR NOT m.manifest_verified
        THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0
        THEN 'ZERO_EXPECTED_REQUIRES_POLICY'
      WHEN m.expected_unique<>
        COALESCE(o.observed_unique_event_ids,0)
        THEN 'BLOCK_SOURCE_GAP_OR_EXTRA'
      ELSE 'PASS_COUNT'
    END AS source_gate
FROM dqdup_manifest m
LEFT JOIN observed o
  ON o.source_snapshot_id=m.source_snapshot_id
 AND o.tenant_id=m.tenant_id
 AND o.source_system=m.source_system
 AND o.part_id=m.part_id
WHERE m.source_snapshot_id='source-W0-v1'
ORDER BY m.part_id;
```

Expected:

```text
P0 expected 8, observed 8, gap 0, 100%, PASS_COUNT
P1 expected 7, observed 6, gap 1, 85.7143%, BLOCK
```

Global `14/15≈93.3333%`, chưa đạt Finance full-source. **Không đồng nhất source missing count=1 với duplicate excess=2**: chúng là các population/identity issues khác nhau. Đừng xóa hai duplicate events để làm raw count bằng expected.

### 24.2. Missing partition cả manifest lẫn raw

Câu `LEFT JOIN` bắt partition **nằm trong verified manifest**, nhưng không tự phát hiện partition **source đáng lẽ phải khai báo mà lại thiếu khỏi manifest**. Production cần source inventory độc lập với manifest và đối soát hai chiều `required partitions↔manifest↔raw`. Nếu expected=0 và observed=0, `0/0` không được mặc định 100%; cần `EMPTY_VALID` có evidence/policy.

### 24.3. Không tự suy một missing ID

Manifest ở đây chỉ cung cấp **expected count P1=7**. Ta có 6 observed IDs ở P1 nhưng không biết ID thứ bảy. Không được tự tạo E015 hoặc đo amount/quality cho event chưa nhận.

## 25. SQL: giữ metric và bằng chứng với denominator đúng

Một dashboard nên tách:

| Metric | Numerator | Denominator | Kết quả |
|---|---:|---:|---|
| Source receipt coverage | 14 observed IDs | 15 verified expected IDs | **93,3333%** |
| Duplicate attempt share | 4 extra attempts | 18 attempts | **22,2222%** |
| Benign retry event IDs | 3 | 14 observed IDs | **21,4286%** |
| Conflicting event ID rate | 1 | 14 observed IDs | **7,1429%** |
| Duplicate business group rate | 2 | 11 stable business groups | **18,1818%** |
| Affected stable event rate | 4 | 13 stable events | **30,7692%** |
| Excess stable event rate | 2 | 13 stable events | **15,3846%** |
| Decision coverage | 14 decision IDs | 14 observed event IDs | **100%** |
| Quarantine unique-event rate | 5 | 14 observed event IDs | **35,7143%** |
| Accepted share of observed | 9 | 14 observed event IDs | **64,2857%** |
| Accepted share of expected | 9 | 15 expected source IDs | **60%** |
| Accepted→fact parity | 9 matching keys | 9 accepted | **PASS** |

**Không gọi benign retries “duplicate data to delete” nếu receiver đã idempotent**. Nhưng cần giám sát retry rate vì sudden spike có thể báo source/connectivity issues.

### 25.1. Không đếm failed rows theo số rule violations

Nếu E009 vừa conflicting payload và thuộc một group duplicate trên một attempt, một rule engine có thể tạo **hai violation records cho một event**. Quarantine unique rate vẫn phải đếm `COUNT(DISTINCT event_id)`, không cộng hai rule violation occurrences.

### 25.2. Versioned metric manifest

```yaml
metric:
  id: dq.business_duplicate_affected_rate
  version: v1
  dataset: order_event_attempts
  source_snapshot: source-W0-v1
  tenant: T1
  source: ORDER_API
  source_window_utc: "[10:00Z,10:10Z)"
  event_identity: tenant+source+event_id
  business_key:
    - tenant
    - source
    - normalized_order_id
    - event_kind
  source_profile: only identity-nonconflicting events
  numerator: stable events in business key groups of size > 1
  denominator: all stable events with valid business keys
  value: 4/13
  measurement_status: FINAL
  rule_version: dq-unique-v1
  evidence_ref: restricted://dq/duplicate-W0-v1
```

**Mẫu số không bao gồm E009** vì identity chưa nhất quán; phải báo **separate conflict metric** để không che lỗi. Nếu dashboard không hiển thị excluded scope, tỷ lệ 4/13 dễ bị hiểu sai thành “chỉ bốn events có vấn đề”.

## 26. ROW_NUMBER: hỗ trợ điều tra, không phải phán quyết

`ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` có ích để nhìn attempts thứ nhất/thứ hai:

```sql
SELECT
    event_id,delivery_id,received_at,
    amount_minor,payload_fingerprint,
    ROW_NUMBER() OVER (
      PARTITION BY
        source_snapshot_id,tenant_id,source_system,event_id
      ORDER BY received_at,delivery_id
    ) AS arrival_rank
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
ORDER BY event_id,arrival_rank;
```

Với E009, D009 có rank1 và R009 rank2. **Rank1 không đồng nghĩa đúng**. Nếu order ID same but distinct event IDs, `ROW_NUMBER() PARTITION BY order_id` sẽ **giữ một, bỏ một** dù amounts khác; đó là hành động nghiệp vụ chưa được phép.

### 26.1. Khi nào mới được chọn canonical winner?

Chỉ khi có **policy authoritative** ví dụ:

- Source gửi `correction_version` với monotonic sequence đã được xác thực.
- Mỗi correction ghi `supersedes_event_id`/revision link và effective time.
- Producer xác nhận valid correction/cancel semantics.
- Data Owner phê duyệt rule deterministic tie-break.
- Full lineage của bản cũ và mới được giữ.
- Affected facts được restate có version và consumer notification.
- Conflict/reordered/missing versions vẫn fail-closed.

Khi đó `ROW_NUMBER ORDER BY source_version DESC, authoritative_sequence DESC` có thể là **một phần** cách triển khai. Không thay bằng `ORDER BY received_at DESC` nếu late delivery/clock skew không cho biết version nào đúng.

## 27. DISTINCT và ON CONFLICT không phải công cụ xóa lỗi chất lượng

### 27.1. SELECT DISTINCT có thể che đúng chỗ cần tìm

```sql
SELECT DISTINCT
    tenant_id,source_system,order_id,event_kind
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1';
```

Trả **12 business-key groups**, nhưng mất **số group members, payload variants và event IDs**. Nếu đem kết quả này vào fact, O007/O010 bị hợp nhất mà không biết amount nào đúng. **Projection DISTINCT** thích hợp cho một tập nhãn/candidates, không phải quyết định authoritative dedup.

### 27.2. INSERT ... ON CONFLICT DO NOTHING

Một sink có:

```sql
INSERT INTO some_fact (...)
VALUES (...)
ON CONFLICT DO NOTHING;
```

có thể tránh lỗi unique constraint nhưng không chứng minh dữ liệu mới giống dữ liệu cũ. Nếu event mới có amount khác mà business key đã tồn tại, `DO NOTHING` **nuốt conflict**, làm source tưởng gửi thành công. Cần **checksum/evidence comparison, explicit conflict status, incident**, transaction/revision policy.

### 27.3. DELETE duplicate rows theo arbitrary ranking

```sql
-- Không áp dụng trên dữ liệu thật:
-- DELETE all rows where ROW_NUMBER() > 1
```

Đây là hành động **không thể khôi phục nếu thiếu raw archive/audit**; dễ xóa event có authority cao hơn và phá replay. Thiết kế nên ưu tiên **immutable attempts + versioned decisions + accepted-only projection**.

## 28. Tính kịp thời, CDC và trùng xuyên batch

### 28.1. Window uniqueness vs global uniqueness

Giả sử O007 xuất hiện W0 và lặp trong W1. Câu:

```sql
GROUP BY source_snapshot_id,tenant_id,order_id
HAVING COUNT(*)>1
```

có thể cho **không nhóm nào trùng** vì mỗi snapshot có một O007. Nếu business contract yêu cầu chỉ một SALE_CONFIRMED **trên toàn lịch sử**, phải kiểm trong **global canonical ledger** hoặc indexed state có retention phù hợp, không chỉ trên từng batch.

### 28.2. Late events

Một late event với event time thuộc W0 nhưng đến trong W1:

- Đo **on-time receipt** theo cutoff W0; không rewrite SLA history.
- Gắn event vào đúng business window theo event-time policy.
- Kiểm uniqueness với **existing global key ledger**, không chỉ “dòng mới”.
- Nếu conflict, quarantine và mở incident; không publish duplicate.
- Nếu approved correction, tạo revision, invalidate derived metrics và restate nếu cần.

### 28.3. CDC update là duplicate hay version?

Cùng `order_id` qua INSERT/UPDATE/DELETE có thể là **đời sống bình thường** của entity. Nếu grain là **CDC change events**, khóa có thể là `source_transaction_id + log_sequence`; nhiều records cho một order là hợp lệ.

Nếu grain là **current order snapshot**, cần materialize latest **approved** state theo ordering source-authoritative. Nếu grain là **SALE_CONFIRMED event**, business invariant có thể là một confirmation mỗi order. **Không đem một GROUP BY của bảng snapshot áp cho bảng change log và kết luận mọi update là duplicate.**

### 28.4. Replayed source corrections

Khi source phát correction:

```text
old event ID / version / amount
  → correction link, authorized sequence
  → invalidate affected prior decisions
  → rerun exact identity + business key gates
  → compare accepted facts
  → publish revision if consumer approves
  → retain original audit/incident history
```

Một correction hợp lệ có thể khiến duplicate group giảm, nhưng **không sửa kết quả historical observation tại cutoff**. Báo **on-time vs eventual correctness** riêng.

## 29. Concurrent writes và database constraints

Một pattern dễ lỗi:

```text
Worker A: SELECT COUNT(*) WHERE business_key=K → 0
Worker B: SELECT COUNT(*) WHERE business_key=K → 0
Worker A: INSERT fact(K)  → success
Worker B: INSERT fact(K)  → success nếu không có constraint
```

Hai workers đều “đã check” nhưng cùng tạo duplicate. Vì thế **query kiểm trước insert không thay thế unique constraint/transaction**.

### 29.1. Phối hợp hai lớp

1. **Quality gate**: kiểm source identity, manifest, normalized business group và authorization.
2. **Database constraint**: enforce unique accepted business key trong scope/ledger.
3. **Transaction/retry protocol**: atomic publish, explicit conflict handling, idempotent run keys.
4. **Audit**: mỗi rejected write có `reason_code + source evidence`, không silently drop.

### 29.2. Scope của UNIQUE rất quan trọng

Fixture `dqdup_fact` có `UNIQUE(snapshot,tenant,source,order_id,event_kind)`. Nếu contract yêu cầu global uniqueness qua tất cả snapshots, phải có **bảng registry** keyed `(tenant,source,order_id,event_kind)` không bao gồm snapshot, hoặc design equivalent có authority/version semantics. Không thêm global uniqueness một cách máy móc nếu partial shipments hay legitimate repeated events được cho phép.

### 29.3. PostgreSQL NULL trong UNIQUE

Một unique constraint mặc định của PostgreSQL có thể cho nhiều `NULL` ở cột nullable. PostgreSQL 15+ hỗ trợ `UNIQUE NULLS NOT DISTINCT` nhưng **không làm missing key trở thành business identity hợp lệ**. Với accepted fact, các khóa bắt buộc nên có `NOT NULL`/nonblank rules rõ ràng.

## 30. Index và hiệu năng của GROUP BY/HAVING

Một truy vấn với hàng trăm triệu attempts có thể tốn:

- full scan đọc raw;
- sort hoặc hash aggregate theo event ID và business key;
- memory cho distinct/aggregation state;
- spill sang temp disk;
- network shuffle nếu chạy distributed;
- skew do keys “hot” hoặc mọi NULL bị gom;
- cardinality estimation sai và join fan-out;
- repeated scans nếu mỗi rule chạy riêng.

### 30.1. Index theo access pattern

Ví dụ index cho lookup theo source snapshot và event identity:

```sql
CREATE INDEX dqdup_attempt_event_lookup_idx
ON dqdup_attempt (
  source_snapshot_id,tenant_id,source_system,event_id
);
```

Index hỗ trợ một số lookup/group patterns, nhưng **không bảo đảm planner dùng index** khi quét toàn snapshot; mỗi index tăng write overhead/storage. Nếu cần business key nhiều, có thể cân nhắc index theo normalized key dưới **source normalization policy**:

```sql
CREATE INDEX dqdup_attempt_business_lookup_idx
ON dqdup_attempt (
  source_snapshot_id,tenant_id,source_system,
  order_id,event_kind
);
```

Trong fixture order IDs đã canonical; với thực tế cần normalization consistent, expression/generated column và benchmark. Không index mọi biến thể key không cần thiết.

### 30.2. EXPLAIN đúng cách

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS,
    VERBOSE
)
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(DISTINCT event_id) AS event_ids
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

`EXPLAIN ANALYZE` **thực thi SELECT**; trên production phải chọn cửa sổ/hệ thống được phép, không chạy `EXPLAIN ANALYZE` DML như thể chỉ xem plan. Quan sát `Seq Scan/Index Scan, actual rows, HashAggregate/Sort, temp read/write, Buffers, Execution Time, parallel workers`. Không dùng runtime của fixture 18 rows để nội suy trực tiếp lên 100 triệu events.

### 30.3. Fused profiling

Có thể tính **attempts/unique IDs/conflict counts** cùng một pass theo source identity; sau đó **business group count** trên canonical event profile đã materialized. Không cần mỗi rule quét raw attempts 10 lần. Nhưng nếu materialize profile, phải giữ **source snapshot, hash/typed evidence, rule version và as-of** để cache không stale.

### 30.4. Exact vs approximate

HyperLogLog/sketch có thể giúp cảnh báo cardinality drift, nhưng **không chứng minh không có duplicate business key**. Một event bị cộng tiền hai lần có thể nằm dưới sai số HLL. Với settlement/security/critical uniqueness, cần exact key ledger/constraint/reconciliation; sampling không thay full-scope hard gate.

## 31. Java 17+: mô phỏng hai tầng identity và business key

Java thuần bộ nhớ bên dưới xác nhận fixture theo **source event identity trước, business key sau**, không dùng SQL database hoặc publication. Mục tiêu: chuyển cùng contract vào ứng dụng mà không nhầm attempts với source events.

Nó thực hiện:

- Sinh 14 first deliveries và 4 additional deliveries.
- Xác định same-event identical retries vs payload conflicts.
- Chỉ xét stable event identities cho business duplicates.
- Quarantine **E009** và toàn bộ **E007/E013/E010/E014**.
- Chấp nhận 9 events còn lại, tổng 52.000 VND.
- Kiểm source manifest 15 expected, observed 14 và assert counts.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class DuplicateKeyQualityGate {

    record EventId(
        String snapshot, String tenant,
        String source, String eventId
    ) {}

    record BusinessKey(
        String snapshot, String tenant,
        String source, String orderId,
        String eventKind
    ) {}

    record Payload(
        String partition, String orderId,
        String eventKind, int eventVersion,
        long amountMinor, String currency
    ) {}

    record Attempt(
        String snapshot, String tenant,
        String source, String deliveryId,
        String eventId, String partition,
        String orderId, String eventKind,
        int eventVersion, long amountMinor,
        String currency, String fingerprint
    ) {
        EventId id() {
            return new EventId(
                snapshot,tenant,source,eventId
            );
        }
        Payload payload() {
            return new Payload(
                partition,orderId,eventKind,
                eventVersion,amountMinor,currency
            );
        }
    }

    record EventProfile(
        EventId id,
        Attempt representative,
        int attempts,
        boolean identityConflict
    ) {}

    record Decision(
        EventId id, String disposition,
        String reason, long amountMinor
    ) {}

    static void check(
        boolean condition, String message
    ) {
        if (!condition)
            throw new AssertionError(message);
    }

    static String code(
        String prefix, int n
    ) {
        return prefix + String.format(
            Locale.ROOT,"%03d",n
        );
    }

    static String normalizedOrder(
        String raw
    ) {
        if (raw == null) return null;
        String value = raw.strip();
        return value.isEmpty() ? null : value;
    }

    static List<Attempt> fixture() {
        List<Attempt> all=new ArrayList<>();

        for (int i=1;i<=14;i++) {
            String event=code("E",i);
            String order =
                i==13 ? "O007" :
                i==14 ? "O010" :
                code("O",i);

            all.add(new Attempt(
                "source-W0-v1","T1","ORDER_API",
                code("D",i),event,
                i<=8?"P0":"P1",
                order,"SALE_CONFIRMED",1,
                i*1000L,"VND",
                "hash-"+event+"-v1"
            ));
        }

        for (int i : new int[]{2,4,9,12}) {
            String event=code("E",i);
            Attempt first=all.stream().filter(
                a -> a.eventId().equals(event)
                  && a.deliveryId().startsWith("D")
            ).findFirst().orElseThrow();

            all.add(new Attempt(
                first.snapshot(),first.tenant(),
                first.source(),code("R",i),
                first.eventId(),first.partition(),
                first.orderId(),first.eventKind(),
                first.eventVersion(),
                i==9 ? 9500L : first.amountMinor(),
                first.currency(),
                i==9 ? "hash-E009-v2" :
                        first.fingerprint()
            ));
        }

        return all;
    }

    static List<EventProfile> profile(
        List<Attempt> attempts
    ) {
        Map<EventId,List<Attempt>> byId =
            new HashMap<>();
        for (Attempt a : attempts) {
            check(a.eventId()!=null &&
                  !a.eventId().isBlank(),
                  "Missing source event ID: quarantine"
            );
            byId.computeIfAbsent(
                a.id(),ignored -> new ArrayList<>()
            ).add(a);
        }

        List<EventProfile> profiles =
            new ArrayList<>();

        for (var entry : byId.entrySet()) {
            List<Attempt> events=entry.getValue();
            events.sort(Comparator.comparing(
                Attempt::deliveryId
            ));

            Set<String> hashes=new HashSet<>();
            Set<Payload> typed=new HashSet<>();

            for (Attempt attempt : events) {
                hashes.add(attempt.fingerprint());
                typed.add(attempt.payload());
            }

            boolean conflict=
                hashes.size()>1 || typed.size()>1;

            // Representative values are publishable ONLY
            // for conflict-free event identities.
            profiles.add(new EventProfile(
                entry.getKey(),events.get(0),
                events.size(),conflict
            ));
        }

        profiles.sort(Comparator.comparing(
            p -> p.id().eventId()
        ));
        return profiles;
    }

    static List<Decision> decide(
        List<EventProfile> profiles
    ) {
        Map<BusinessKey,List<EventProfile>>
            businessGroups=new HashMap<>();

        for (EventProfile p : profiles) {
            if (p.identityConflict())
                continue;

            Attempt a=p.representative();
            String order=normalizedOrder(a.orderId());
            if (order==null || a.eventKind()==null)
                continue;

            BusinessKey key=new BusinessKey(
                a.snapshot(),a.tenant(),a.source(),
                order,a.eventKind()
            );
            businessGroups.computeIfAbsent(
                key,unused -> new ArrayList<>()
            ).add(p);
        }

        List<Decision> decisions=new ArrayList<>();
        for (EventProfile p : profiles) {
            Attempt a=p.representative();
            String order=normalizedOrder(a.orderId());

            String reason=null;
            if (p.identityConflict()) {
                reason="PAYLOAD_CONFLICT";
            } else if (order==null ||
                       a.eventKind()==null) {
                reason="MISSING_BUSINESS_KEY";
            } else {
                BusinessKey key=new BusinessKey(
                    a.snapshot(),a.tenant(),
                    a.source(),order,a.eventKind()
                );
                List<EventProfile> group=
                    businessGroups.get(key);
                if (group==null) {
                    reason="UNKNOWN_BUSINESS_PROFILE";
                } else if (group.size()>1) {
                    reason="AMBIGUOUS_BUSINESS_DUPLICATE";
                }
            }

            decisions.add(new Decision(
                p.id(),
                reason==null?"ACCEPTED":"QUARANTINED",
                reason,
                a.amountMinor()
            ));
        }

        return decisions;
    }

    public static void main(String[] args) {
        List<Attempt> attempts=fixture();

        check(attempts.size()==18,
            "18 delivery attempts");

        List<EventProfile> profiles=profile(
            attempts
        );
        check(profiles.size()==14,
            "14 distinct source event IDs");

        long extra=profiles.stream()
            .mapToLong(p -> p.attempts()-1)
            .sum();
        check(extra==4,"4 extra attempts");

        long benignRetryIds=profiles.stream()
            .filter(p -> p.attempts()>1
              && !p.identityConflict())
            .count();
        long conflictIds=profiles.stream()
            .filter(EventProfile::identityConflict)
            .count();

        check(benignRetryIds==3,
            "3 benign retry event identities");
        check(conflictIds==1,
            "one conflicting event identity");

        Map<BusinessKey,Integer> sizes=
            new HashMap<>();
        long stableEvents=0;
        for (EventProfile p : profiles) {
            if (p.identityConflict()) continue;
            stableEvents++;

            Attempt a=p.representative();
            BusinessKey k=new BusinessKey(
                a.snapshot(),a.tenant(),
                a.source(),
                normalizedOrder(a.orderId()),
                a.eventKind()
            );
            sizes.merge(k,1,Integer::sum);
        }

        check(stableEvents==13,
            "13 stable identity events");
        check(sizes.size()==11,
            "11 stable business-key groups");

        long dupGroups=sizes.values().stream()
            .filter(n -> n>1).count();
        long affected=sizes.values().stream()
            .filter(n -> n>1)
            .mapToLong(Integer::longValue).sum();
        long excess=sizes.values().stream()
            .filter(n -> n>1)
            .mapToLong(n -> n-1).sum();

        check(dupGroups==2,"2 duplicate groups");
        check(affected==4,"4 ambiguous events");
        check(excess==2,"2 excess stable events");

        List<Decision> decisions=decide(profiles);
        long accepted=decisions.stream().filter(
            d -> d.disposition().equals("ACCEPTED")
        ).count();
        long quarantined=decisions.stream().filter(
            d -> d.disposition().equals("QUARANTINED")
        ).count();

        check(accepted==9,"9 accepted events");
        check(quarantined==5,
            "5 quarantined events");

        Map<String,String> reasonById =
            new TreeMap<>();
        long acceptedAmount=0;
        List<String> acceptedIds=new ArrayList<>();

        for (Decision d : decisions) {
            if (d.reason()!=null) {
                reasonById.put(
                    d.id().eventId(),d.reason()
                );
            } else {
                acceptedIds.add(d.id().eventId());
                acceptedAmount=Math.addExact(
                    acceptedAmount,d.amountMinor()
                );
            }
        }

        check(acceptedIds.equals(List.of(
            "E001","E002","E003","E004",
            "E005","E006","E008","E011","E012"
        )), "accepted identities");
        check(acceptedAmount==52000,
            "accepted amount VND minor 52000");

        check(Objects.equals(
            reasonById.get("E009"),
            "PAYLOAD_CONFLICT"
        ),"same-ID changed payload must be blocked");

        for (String id : List.of(
            "E007","E010","E013","E014"
        )) {
            check(Objects.equals(
                reasonById.get(id),
                "AMBIGUOUS_BUSINESS_DUPLICATE"
            ), "ambiguous business group: "+id);
        }

        int manifestExpected=15;
        check(manifestExpected-profiles.size()==1,
            "source manifest gap 1 by count");

        System.out.println(
            "attempts="+attempts.size()+
            ", eventIDs="+profiles.size()+
            ", benignRetryIDs="+benignRetryIds+
            ", conflicts="+conflictIds
        );
        System.out.println(
            "business groups="+sizes.size()+
            ", duplicateGroups="+dupGroups+
            ", affected="+affected+
            ", excess="+excess
        );
        System.out.println(
            "accepted="+accepted+
            ", quarantined="+quarantined+
            ", acceptedAmountVND="+acceptedAmount
        );
        System.out.println(
            "PASS: two-stage identity/business "
            + "duplicate controls"
        );
    }
}
```

### 31.1. Java code không làm những gì?

- Không kết nối PostgreSQL hay lấy data thật; dùng fixture đầu vào.
- Không kiểm manifest authority/danh sách IDs hay source watermark.
- Không xử lý missing `event_id` từ transport envelope; nó assert để buộc caller quarantine.
- Không phê duyệt source correction/row winner cho conflicting events.
- Không thực hiện accepted→fact database transaction hoặc consumer publication.
- Không kiểm privacy/access/financial accuracy/reference integrity ngoài duplicate rules.
- `String.strip()` của Java và `BTRIM()` PostgreSQL có thể khác với Unicode whitespace; fixture ASCII dễ kiểm nhưng production phải pin normalized policy.
- `long` amount trong fixture là VND minor units; production cần kiểm overflow/currency scale và exact decimal rules.

**Java checker chứng minh cách phân lớp logic**; không thay unique constraint ở storage hoặc source-authoritative correction workflow.

## 32. Cơ chế xử lý lỗi, quarantine và recovery

### 32.1. Đối với benign retries

```text
D002 and R002
  same identity + same typed payload + same fingerprint
        ↓
  one canonical source event in quality decision
        ↓
  one accepted fact effect
        ↓
  both delivery envelopes retained in audit
```

Đừng xóa log retry nếu còn phục vụ replay, incident, audit và đối soát delivery ACK.

### 32.2. Đối với same-ID payload conflict

```text
D009 amount=9000 / fingerprint-v1
R009 amount=9500 / fingerprint-v2
same event_version=1, no approved supersedes
        ↓
PAYLOAD_CONFLICT
        ↓
quarantine E009 + all attempt evidence
        ↓
source owner verifies authoritative correction
        ↓
approved new version / deterministic replay
        ↓
revalidate event, business uniqueness, fact parity
```

**Không auto-choose R009** chỉ vì nhận muộn, và không copy `9500` sang accepted facts chưa được phê duyệt.

### 32.3. Đối với business-key ambiguity

```text
O007 → E007 (7000) and E013 (13000)
O010 → E010 (10000) and E014 (14000)
        ↓
two business groups violate 1 event per key
        ↓
quarantine both events in each group
        ↓
Data Owner + source producer investigate
        ↓
  authoritative cancel/supersedes/version proof?
        ├── YES: governed correction, replay, restate
        └── NO: remain quarantined
```

**Không dùng “lấy amount lớn nhất” làm business policy**. Việc dữ liệu sau sửa đạt uniqueness phải được chứng minh lại bằng exact keys.

### 32.4. Trạng thái nguồn vẫn có lỗi

Cùng lúc:

- source manifest coverage chỉ **14/15**;
- E009 có conflict;
- O007/O010 business ambiguity;
- nine accepted facts đối soát đúng.

Bên cung cấp data product có thể chuẩn bị **accepted-only preview** cho consumer cho phép, nhưng **Finance settlement requiring full-source/zero ambiguity phải BLOCK**. Consumer-specific waiver có scope/purpose, approvers, expiry và hard gates riêng; không xóa source breach.

## 33. Giám sát và cảnh báo theo ownership

| Metric | Owner/route | Phản ứng |
|---|---|---|
| `source_expected_vs_observed_unique` | Source Owner | Missing source/partition incident |
| `extra_attempts` và retry share | Producer/Platform | Kiểm retry storm/idempotency |
| `same_event_payload_conflicts` | Source Owner/Steward | **BLOCK identity**, kiểm correction |
| `duplicate_business_groups` | Data Owner/Domain Steward | Incident business grain, triage |
| `affected_unique_events` | Data Steward | Theo dõi tác động người dùng |
| `excess_events` | Steward/Platform | Capacity/duplicate trend, không dùng làm số rows để xóa |
| `missing_or_blank_business_keys` | Source Producer | Requiredness incident |
| `unexpected_partitions` | Source Owner/Custodian | Inventory mismatch |
| `decision_coverage` | Data Product Owner | Raw events chưa đánh giá |
| `accepted_fact_key_value_diff` | Data Custodian/Consumer Owner | **BLOCK** publication |
| `quarantine_age` | Steward/Incident Owner | Escalation/reprocess |
| `rule_version_drift` | Governance Steward | Bằng chứng/rules chưa tương thích |
| `metric_collector_health` | Platform On-call | **MISSING_MEASUREMENT** không được PASS |
| `late_duplicate_after_publication` | Source/Consumer Owners | Restate/ACK/cache invalidate |

### 33.1. Snapshot/as-of và metric FINAL

Mỗi observation phải lưu:

```text
source_snapshot_id
tenant/source/event_kind/cohort/window
source_manifest_ref and verification status
business_key_definition/version
normalization/version/collation
rule and reference versions
as_of / source cutoff / finality
attempt_count, source_event_count
identity_conflict_count
duplicate_business_group_count
affected_event_id_count
accepted/quarantined counts
evidence_ref / accountable owner
```

Nếu collector chưa chạy hoặc source snapshot chưa chốt, metric không nên là FINAL. **Không có duplicate alert** có thể nghĩa monitor bị lỗi, không phải dữ liệu đã được chứng minh duy nhất.

## 34. Ma trận kiểm thử GROUP BY/HAVING và correctness

| ID | Điều kiện | Kết quả kỳ vọng |
|---|---|---|
| U01 | 14 first deliveries | 14 attempts,14 IDs |
| U02 | Thêm R002,R004,R009,R012 | 18 attempts |
| U03 | Same-ID additional attempts | Extra attempts=4 |
| U04 | E002 identical retry | Benign |
| U05 | E004 identical retry | Benign |
| U06 | E012 identical retry | Benign |
| U07 | E009 9000 vs 9500, same version | PAYLOAD_CONFLICT |
| U08 | Hash same nhưng typed payload khác | Conflict |
| U09 | Hash khác nhưng typed payload same | Investigate/block per strict contract |
| U10 | Group by attempt order key COUNT(*)>1 | 6 candidate groups |
| U11 | Group by business key COUNT(DISTINCT event_id)>1 | O007,O010 |
| U12 | GROUP BY event ID HAVING COUNT(*)>1 | E002,E004,E009,E012 |
| U13 | E007/E013 same order/key | Business duplicate |
| U14 | E010/E014 same order/key | Business duplicate |
| U15 | E007/E013 amounts 7000/13000 | No automatic winner |
| U16 | E010/E014 amounts 10000/14000 | Quarantine both |
| U17 | Stable events after E009 exclusion | 13 |
| U18 | Stable business groups | 11 |
| U19 | Duplicate business groups | 2 |
| U20 | Business duplicate affected IDs | 4 |
| U21 | Excess stable events | 2 |
| U22 | Duplicate group rate | 2/11 |
| U23 | Affected event rate | 4/13 |
| U24 | Extra attempt share | 4/18 |
| U25 | Expected source unique15, observed14 | Missing count1 |
| U26 | P0 expected8 observed8 | PASS_COUNT |
| U27 | P1 expected7 observed6 | BLOCK_SOURCE_GAP |
| U28 | Manifest unverified | UNKNOWN_MANIFEST |
| U29 | Manifest expected0/observed0 | EMPTY_VALID needs policy |
| U30 | Manifest expected count with no key inventory | Cannot invent missing ID |
| U31 | Nullable order_id with 100 NULLs | MISSING_KEY, not one business entity |
| U32 | `order_id='   '` | MISSING_BUSINESS_KEY after normalization |
| U33 | Case-sensitive key lowercased without permission | Normalization contract violation |
| U34 | Wrongly omit tenant from GROUP BY | Potential false duplicates |
| U35 | Wrongly include delivery_id in business key | False negatives |
| U36 | Wrongly include amount in business key | O007/O010 false negatives |
| U37 | Group by source snapshot only when global uniqueness required | Cross-window miss |
| U38 | Authorized correction with valid supersedes | History/revision policy, not automatic duplicate |
| U39 | Source CDC updates under event-grain contract | Valid separate versions if defined |
| U40 | ROW_NUMBER newest receipt only | Not authoritative correction |
| U41 | DISTINCT event_id projection before conflict check | E009 conflict hidden |
| U42 | ON CONFLICT DO NOTHING on changed payload | Silent data loss; reject |
| U43 | Business group stable key profile LEFT JOIN missing unexpectedly | UNKNOWN/BLOCK |
| U44 | Decisions 9 accepted+5 quarantined | 14 distinct source IDs |
| U45 | Accepted IDs exact list | E001..E006,E008,E011,E012 |
| U46 | Accepted VND amount total | 52000 |
| U47 | Accepted→fact exact key/value diff | 0 |
| U48 | Fact loses E001, gains E013 | FULL OUTER mismatch |
| U49 | Fact amount changed but count same | Value mismatch |
| U50 | Fact two events same order key in one snapshot | UNIQUE constraint blocks |
| U51 | Global ledger absent but each snapshot unique | Cross-snapshot duplicate possible |
| U52 | Concurrent SELECT then INSERT without constraint | Race; reject architecture |
| U53 | Null business ID in accepted fact | NOT NULL/business required gate |
| U54 | 2 rule violations on same event | Unique failed-event count not 2 |
| U55 | Quarantine E009 evidence includes both deliveries | Preserved |
| U56 | Late source event after cutoff | Historical breach kept |
| U57 | Key normalization rule changes | Reprofile/version, don't reuse cache |
| U58 | Collector doesn't run | MISSING_MEASUREMENT |
| U59 | HLL near expected distinct | Does not prove exact uniqueness |
| U60 | Security incident despite duplicate counts low | Non-waivable BLOCK |
| U61 | Source with zero duplicates but source missing | Source still BLOCK |
| U62 | Fact keys match but Finance full source required | Finance still BLOCK |
| U63 | Data product preview accepted-only approved | Purpose/scope/expiry controls |
| U64 | Join with reference fan-out | Detect join cardinality rather than blame raw |
| U65 | Extra unexpected partition | Inventory incident |
| U66 | Duplicate group has two amount currencies | Block and investigate, no sum mixing |
| U67 | Repeated order ID but different event kind | Legitimate if contract says so |
| U68 | Same order from different source namespaces | Must decide cross-source canonical key policy |
| U69 | Same source version, different payload fingerprint | Conflict unless authoritative correction |
| U70 | Raw duplicate deletes before audit | Unacceptable evidence loss |

Khi kiểm thử, phải so **event IDs, group keys, reason codes, exact counts, source cutoff và amount parity**, không chỉ xem SQL có chạy thành công. Test execution PASS có thể đồng thời **chứng minh dataset vi phạm uniqueness**, khiến consumer readiness BLOCK.

## 35. Bài thực hành có lời giải

### 35.1. Bài tập A — Phát hiện raw groups có nhiều attempts

Có 18 attempts. Những business keys nào sẽ xuất hiện khi chạy `GROUP BY order_id HAVING COUNT(*)>1` trực tiếp trên attempts?

**Đáp án A:** **O002,O004,O007,O009,O010,O012** (6 groups, mỗi nhóm 2 attempts). Đây chưa phải 6 business duplicate groups: O002/O004/O012 retry, O009 identity conflict, O007/O010 business duplicate.

### 35.2. Bài tập B — Phân biệt source event identity và business identity

Với E007 và E013 cùng O007, hai `event_id` khác nhau. Với D002/R002 cùng E002, hai `delivery_id` khác nhau.

**Đáp án B:** E007/E013 là **hai source events cùng business key**; D002/R002 là **hai attempts cho cùng source event identity**. `COUNT(DISTINCT event_id)` của O007 là2, O002 là1. Không dùng `COUNT(*)` trên attempts để gọi cả hai là tương đương.

### 35.3. Bài tập C — Tính số attempts thừa

Có 18 deliveries, 14 distinct event IDs.

**Đáp án C:** `extra_attempts=18−14=4`; extra-attempt share `4/18=22.2222%`. Chỉ ba retries identical; một attempt E009 làm **payload conflict**, nên không gọi cả bốn là benign.

### 35.4. Bài tập D — Viết HAVING theo source identity

Muốn tìm event IDs được giao ≥2 lần nhưng không trộn tenants/sources.

**Đáp án D:**

```sql
SELECT
  tenant_id,source_system,event_id,
  COUNT(*) AS attempts
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,event_id
HAVING COUNT(*)>=2;
```

Expected E002,E004,E009,E012. Phải kiểm typed payload/hash trong mỗi group để phân loại.

### 35.5. Bài tập E — Khi nào COUNT(DISTINCT event_id)>1?

Nhóm order O010 có E010/E014, mỗi event một delivery. Nhóm O004 có D004/R004 cùng event E004.

**Đáp án E:** O010 có `COUNT(*)=2, COUNT(DISTINCT event_id)=2` → business duplicate; O004 có `COUNT(*)=2, COUNT(DISTINCT event_id)=1` → delivery retry. Để kết luận O004 benign phải kiểm same hash và typed payload.

### 35.6. Bài tập F — Tại sao E009 không được chọn mới nhất?

D009 amount9000 và R009 amount9500, cùng event ID/version1 nhưng hash khác.

**Đáp án F:** Đây là **same-ID payload conflict**. `MAX(received_at)` chỉ biết R009 đến sau, không chứng minh R009 đúng. Quarantine toàn event identity và giữ cả attempts; cần source-authoritative correction/supersedes protocol.

### 35.7. Bài tập G — Tính business duplicate metrics

Có 13 stable events, tạo 11 business keys. Hai keys mỗi key hai events.

**Đáp án G:** `duplicate_group_count=2`, affected events **4**, excess events **2**. Rates: `2/11≈18.1818%`, `4/13≈30.7692%`, `2/13≈15.3846%`. **Affected không đồng nghĩa excess**.

### 35.8. Bài tập H — Vì sao không xóa “excess=2”?

O007 có amounts7000/13000; O010 có10000/14000. Query tính excess=2.

**Đáp án H:** “Excess” chỉ đếm **số events vượt ngưỡng một per group**, không chỉ ra **bản nào đúng**. Khi amounts mâu thuẫn và chưa có authoritative version, quarantine **cả 4 events** của hai nhóm, không xóa hai dòng bằng `ROW_NUMBER`.

### 35.9. Bài tập I — Khóa ghép thiếu tenant

Tenant A và B đều có order_id O007, event kind SALE_CONFIRMED, nhưng đó là hai đơn khác.

**Đáp án I:** `GROUP BY order_id,event_kind` tạo false duplicate. Dùng `GROUP BY tenant_id,source_system,normalized_order_id,event_kind` nếu namespaces theo source. Nếu đang dedup xuyên source, phải xác định **global canonical order ID** riêng.

### 35.10. Bài tập J — Khóa ghép thừa amount

E007/O007/7000 và E013/O007/13000.

**Đáp án J:** `GROUP BY order_id,event_kind,amount_minor HAVING COUNT(*)>1` **không phát hiện** business duplicate O007 vì amounts khác. `amount_minor` là thuộc tính để **đối soát conflict**, không thuộc định nghĩa unique business key của fixture.

### 35.11. Bài tập K — NULL keys

Bảng thực tế có 100 events order_id NULL. `GROUP BY order_id HAVING COUNT(*)>1` có một nhóm NULL/100.

**Đáp án K:** Đó là **100 events thiếu business key**, không phải một transaction bị nhân 100 lần. Đo `missing_key_count=100`, quarantine theo requiredness; không `COALESCE(order_id,'UNKNOWN')` rồi merge.

### 35.12. Bài tập L — COUNT(*) và COUNT(DISTINCT)

O002 có hai delivery attempts của một event; O007 có hai events E007/E013.

**Đáp án L:** O002: attempts=2, distinct IDs=1. O007: attempts=2, distinct IDs=2. Đây là cách nhìn nhanh trước bước payload conflict/authorization; không thay full validation.

### 35.13. Bài tập M — SOURCE completeness và duplicate khác nhau

Verified manifest expected15 unique IDs, raw observed14; có 2 duplicate business groups và 4 extra attempts.

**Đáp án M:** Source receipt `14/15=93.3333%`, **thiếu một ID theo count**. Không cộng 4 retries vào observed làm thành18, không trừ 2 excess để suy source expected, và không tự bịa ID thiếu.

### 35.14. Bài tập N — Decision coverage

Sau kiểm tra, 9 accepted và 5 quarantined, raw observed14.

**Đáp án N:** Decision coverage `(9+5)/14=100%`. Source completeness vẫn `14/15=93.3333%`. Có **14 observed IDs có decision**, không chứng minh source đã giao đủ.

### 35.15. Bài tập O — Accepted amount

Accepted IDs E001,E002,E003,E004,E005,E006,E008,E011,E012; amount=i×1000 VND minor.

**Đáp án O:** `1000+2000+3000+4000+5000+6000+8000+11000+12000=52000 VND`. Không cộng D009/R009, E007/E013 hoặc E010/E014; chúng đang quarantine. Tổng accepted **không phải settlement total của 15 expected source events**.

### 35.16. Bài tập P — COUNT fact bằng nhưng khóa sai

Accepted có chín event keys. Fact cũng chín rows nhưng thiếu E001, lại có E013 đã quarantine.

**Đáp án P:** `COUNT` bằng nhưng **missing E001, extra E013**. `FULL OUTER JOIN` trên exact source event key phát hiện; **BLOCK**. Không chỉ kiểm total sum hoặc aggregate count.

### 35.17. Bài tập Q — Duplicate xuyên ngày

O012 xuất hiện W0 và W1, mỗi snapshot chỉ một event. Contract yêu cầu một SALE_CONFIRMED cho order trên toàn history.

**Đáp án Q:** `GROUP BY snapshot,order_id` trên từng ngày **bỏ sót**. Cần global business ledger/unique registry hoặc exact cross-window check, xử lý late-arrivals/authorized corrections. Scope phải nằm trong contract.

### 35.18. Bài tập R — Concurrent dedup

Hai workers cùng `SELECT NOT EXISTS` trước insert, đều thấy chưa có order key, rồi cùng insert.

**Đáp án R:** Đây là race TOCTOU; dùng DB unique constraint trên accepted business key scope/transaction conflict handling và quality evidence. Query pre-check không đủ để ngăn duplicate effects.

### 35.19. Bài tập S — Approximate distinct vs critical uniqueness

HLL estimate cho ra 12 distinct business keys gần raw, trong khi có E007/E013 cùng O007.

**Đáp án S:** Approximate cardinality có sai số; không chứng minh **không trùng một giao dịch critical**. Dùng exact business key group/index/constraint và accepted→fact parity trước settlement; HLL chỉ hỗ trợ trend/drift.

### 35.20. Bài tập T — Thiết kế một rule có thể kiểm toán

Một nhóm đề xuất “xóa dòng trùng bằng DISTINCT, ghi accepted=12 vì chỉ còn 12 order IDs”.

**Đáp án T:** Sai vì **12 raw business keys bao gồm E009 conflicting**, và số rows giảm do DISTINCT không chứng minh số events hợp lệ. Cần:
- verified manifest expected15/observed14;
- source event identity/hash/payload conflict detection;
- business grouping trên 13 stable events;
- quarantine E009 + bốn events thuộc O007/O010;
- accepted chỉ9, unique fact parity9/9, sum52000;
- source/version/rule/as-of evidence và owner/correction workflow.
Không cho Finance full-settlement READY khi source gap và duplicate/conflict còn unresolved.

## 36. Runbook SQL duplicate quality gate

1. **Định nghĩa population:** source snapshot, tenant, source, window, cutoff, event kind.
2. **Chốt business grain:** event ID có namespace nào; mỗi order được xác nhận mấy lần; correction semantics.
3. **Đọc verified source manifest:** expected unique event IDs và partition inventory.
4. **Giữ raw attempts bất biến:** delivery ID, event ID, typed payload, hash, timestamps, source version.
5. **Profile key requiredness:** NULL/blank/sentinel và normalization rules trước uniqueness.
6. **Phát hiện attempts trùng identity:** `GROUP BY tenant,source,event_id HAVING COUNT(*)>1`.
7. **Đối soát hashes/typed payloads:** benign retry vs same-ID conflict; không silent choose.
8. **Canonicalize stable event IDs:** giữ one event row nhưng trace tất cả delivery attempts.
9. **Group business keys:** `GROUP BY tenant,source,order_id,event_kind HAVING COUNT(*)>1` trên stable event grain.
10. **Tính ba duplicate metrics:** groups, affected event IDs, excess events với mẫu số riêng.
11. **Quarantine conflicts/ambiguity:** event IDs + reason + evidence, source owner và Data Steward.
12. **Ghi một decision/event:** accepted hoặc quarantined, pin source/rule versions.
13. **Đối soát raw event ID→decision ID:** full outer key difference, không chỉ counts.
14. **Materialize accepted-only facts:** PK event ID + unique business grain ở đúng scope.
15. **Đối soát accepted→fact:** full outer keys, amount/currency/status và revision parity.
16. **Đánh source completeness:** verified manifest P0/P1; receipt 14/15 không phải18/15.
17. **Ra consumer readiness:** Finance BLOCK khi source gap/critical duplicate unresolved; preview nếu được duyệt.
18. **Thông báo và khắc phục:** source producer giải thích conflict, domain owner xác nhận business duplicates, source correction có version.
19. **Revalidate affected windows:** global ledger, late events, reference/normalization changes, restatement.
20. **Lưu kết quả:** immutable observation theo as-of, source manifest, rule version, evidence refs, ticket/consumer ACK.
21. **Giám sát monitor:** missing measurement không là PASS; theo dõi retry storm, new conflicts, skew và p95 gate latency.
22. **Kiểm hồi quy:** 70 test cases đã nêu, đặc biệt 2 distinct IDs/1 business key, same-ID different payload, NULL key và concurrent insert.

### 36.1. Báo cáo kết quả fixture

```text
Dataset                  orders / T1 / ORDER_API
Source snapshot          source-W0-v1
Manifest                 CLOSED, VERIFIED
Expected source IDs      15 = P0(8) + P1(7)
Observed source IDs      14 = P0(8) + P1(6)
Source missing by count   1
Source receipt           93.3333%

Raw delivery attempts    18
Extra attempts            4
Benign retry identities   3 (E002,E004,E012)
ID conflicts              1 (E009: 9000 vs 9500)

Stable identities        13
Stable business groups   11
Duplicate business keys   2 (O007,O010)
Ambiguous affected IDs    4
Excess stable events      2

Decisions:
  accepted                9
  quarantined             5
    PAYLOAD_CONFLICT      1 (E009)
    BUSINESS_DUPLICATE    4 (E007,E010,E013,E014)
  decision coverage      14/14 = 100%

Accepted fact:
  unique event keys       9
  unique business keys    9
  sum VND minor           52000
  key/value/currency diff 0

Readiness:
  accepted projection parity PASS
  full-source Finance settlement BLOCK
  source gap and conflict/ambiguity remain open
```

## 37. Sai lầm phổ biến và cách tránh

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Dùng `GROUP BY order_id` không có tenant/source | False duplicate xuyên namespace | Business grain đầy đủ |
| Nhầm attempt count với event ID count | Retry bị tính thành giao dịch | Two-stage identity check |
| `HAVING COUNT(*)>1` trên raw attempts là business duplicate | Báo sai 6 groups | `COUNT(DISTINCT event_id)` và stable events |
| Dùng `DISTINCT event_id` trước hash check | Che E009 changed payload | Hash + typed payload conflict preflight |
| Đưa amount vào business key | Mất O007/O010 duplicates | Amount là attribute comparison |
| Bỏ event kind khỏi key | Lifecycle hợp lệ thành duplicate | Event semantics trong key |
| Thêm delivery_id vào business key | Không còn tìm thấy duplicate | Attempt ID khác business ID |
| `NULL`/blank keys vào GROUP BY | Nhiều missing keys bị gộp một entity | Requiredness trước uniqueness |
| `COALESCE(order_id,'UNKNOWN')` | Ghép false business entity | Quarantine missing key |
| LOWER/trim tùy ý | Canonicalization false positives | Source normalization contract |
| Chọn `MIN/MAX(amount)` làm winner | Sai dữ liệu tiền | Authority/version/correction proof |
| Chọn newest received row | Late arrival không đồng nghĩa correct | Source authoritative sequence |
| Xóa rows theo ROW_NUMBER | Mất evidence | Immutable raw + decisions |
| `ON CONFLICT DO NOTHING` để che value mismatch | Silent data loss | Explicit conflict + audit |
| Bỏ conflicting event khỏi metric mà không báo | Rate trông đẹp | Separate conflict denominator |
| Cộng excess events thành số xóa | Xóa bản chưa biết sai/đúng | Count affected vs excess riêng |
| Chia duplicate groups cho attempts | Sai grain/metric | 2/11, 4/13, 4/18 riêng |
| Group chỉ trong từng batch khi invariant global | Bỏ cross-window duplicates | Global ledger/retained keys |
| Coi CDC update cùng order là duplicate | Quarantine sai | Version/effective event semantics |
| Join reference fan-out rồi blame nguồn | RCA sai | Source vs transformation attribution |
| Dùng approximate distinct cho settlement | False negative risk | Exact key check/constraint |
| Index mọi cột để tối ưu | Write amplification | Benchmark index plan thật |
| Query SELECT rồi INSERT không constraint | Concurrency duplicate | Transaction + unique index |
| Unique constraint có snapshot khi cần global | False PASS qua snapshots | Global unique registry |
| Kiểm count fact bằng count accepted | Missing/extra keys bù nhau | Full outer key/value parity |
| Fact parity PASS nên source đủ | Che 1 missing source ID | Verified manifest separately |
| Bịa ID còn thiếu từ count manifest | Sai evidence | Missing count only |
| Dùng source actual làm expected | Completeness tự100% | Verified manifest độc lập |
| Quarantine business conflicts nhưng publish one of pair | Bỏ hard gate | Quarantine both if no authority |
| Cập nhật result lịch sử sau correction | Che on-time breach | Immutable as-of observations |
| Rule key definition đổi nhưng metric ID giữ | So trend sai | Version metric/grain |
| Collector không chạy, không thấy duplicate | Green dashboard giả | MISSING_MEASUREMENT |
| Lưu mỗi aggregate, không giữ event IDs | Không điều tra/sửa được | Restricted per-event evidence |
| Đếm source missing như “business duplicate” | Trộn dimensions | Separate completeness/uniqueness |
| SQL chạy không lỗi nên consumer READY | Bỏ quality outcome | Consumer-specific hard gates |

## 38. Ghi nhớ

**Phát hiện trùng lặp theo khóa bằng `GROUP BY` và `HAVING`** chỉ chính xác khi **chọn đúng grain, namespace, population và chính sách version/correction**. Bắt đầu bằng kiểm **source event identity** theo `(tenant,source,event_id)` để tách **benign retries** khỏi **same-ID payload conflicts**; sau đó chỉ đưa **stable event IDs** vào `GROUP BY` business key và `HAVING COUNT(*)>1`. Đo riêng **số duplicate groups**, **distinct affected events**, **excess events** và **retry attempts**; không dùng một tỷ lệ chung cho bốn ý nghĩa.

Fixture cho thấy **15 expected unique source events, 18 delivery attempts, 14 observed event IDs**. Có **ba benign retries**, **một E009 payload conflict**, **hai duplicated business keys O007/O010 gây ảnh hưởng bốn distinct events**. Khi chưa có correction hợp lệ, quyết định **9 accepted/5 quarantined**; accepted-only facts có **9 keys, 52.000 VND, exact parity 0 mismatch**. Dẫu vậy, **source receipt chỉ 14/15≈93,3333%** và còn xung đột chưa giải quyết, nên **Finance full settlement vẫn BLOCK**.

**Không dùng `DISTINCT`, `ROW_NUMBER`, `MIN/MAX` hoặc `ON CONFLICT DO NOTHING` để tự quyết bản đúng khi nguồn và ý nghĩa nghiệp vụ chưa được xác minh.** Hệ thống Data Quality đáng tin phải giữ raw attempts, bảo toàn audit, quarantine ambiguity, đối soát exact keys/values, kiểm concurrency/global scope, áp dụng source-authoritative revisions và chỉ cho consumer dùng dữ liệu khi những quality gates tương ứng thực sự đạt.
