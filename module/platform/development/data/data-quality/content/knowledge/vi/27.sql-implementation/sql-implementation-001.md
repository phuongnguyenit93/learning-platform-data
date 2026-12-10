# Kiểm tra giá trị thiếu và logic ba giá trị với NULL

Một pipeline kiểm tra dữ liệu báo **“không có số tiền âm”** sau câu SQL `WHERE NOT (amount_minor > 0)`. Tuy nhiên, một đơn hàng thực tế lại **không có `amount_minor`**. Bản ghi ấy không xuất hiện trong kết quả kiểm tra. Vì sao? Với SQL, biểu thức `NULL > 0` không phải `FALSE` mà là **`UNKNOWN`**; phủ định `UNKNOWN` vẫn là `UNKNOWN`. Mệnh đề `WHERE` chỉ giữ hàng có điều kiện **`TRUE`**, nên hàng thiếu tiền đã bị bỏ qua.

Nếu đánh đồng `NULL` với `0`, chuỗi rỗng với giá trị không có, hoặc “bản ghi chưa tới” với “trường thiếu trong bản ghi đã tới”, một báo cáo kiểm tra có thể trông xanh nhưng vẫn bỏ lọt lỗi nghiệp vụ. Ngược lại, coi mọi `NULL` đều sai sẽ đưa những trường **hợp lệ khi để trống** vào quarantine không cần thiết.

Bài **“Kiểm tra giá trị thiếu và logic ba giá trị với NULL”** thuộc chương **Triển khai với SQL**, mô-đun **DATA_QUALITY**. Theo mục tiêu mô-đun, ta đánh giá dữ liệu qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, bằng data profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và SQL/Java — không chỉ xem kiểu dữ liệu. Bài học dùng **PostgreSQL 15+** làm hệ quy chiếu SQL cụ thể, tập trung vào cách biểu đạt **missingness và ba giá trị logic chính xác** trong cả phép kiểm và pipeline.

> **Nguyên tắc:** Một biểu thức chưa xác định **không phải PASS và cũng không tự động là FAIL**. Phải phân biệt `TRUE`, `FALSE`, `UNKNOWN`; sau đó ánh xạ chúng sang **kết quả kiểm tra nghiệp vụ có định nghĩa**, thường là `PASS`, `FAIL` hoặc `UNKNOWN/BLOCK`. Nếu trường bắt buộc bị thiếu, kiểm **`IS NULL` rõ ràng** thay vì hy vọng toán tử `>`, `=`, `<>` hoặc `NOT` tự phát hiện lỗi.

Mọi event, ngưỡng, amount và kết quả trong bài là **fixture giả định**, không đại diện dữ liệu của tổ chức cụ thể. Các đoạn SQL tạo bảng chỉ dành cho **database/schema thử nghiệm được phép sử dụng**, không chạy tác động trên production.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **SQL NULL**, chuỗi rỗng, chuỗi toàn khoảng trắng, sentinel, JSON key vắng mặt, JSON `null`, trường tùy chọn và **bản ghi nguồn chưa tới**.
2. Giải thích chính xác logic ba giá trị (**TRUE, FALSE, UNKNOWN**) với `NOT`, `AND`, `OR` và phép so sánh thông thường.
3. Chỉ ra vì sao `WHERE`, `JOIN ON`, `HAVING`, `CASE WHEN` và `CHECK` ứng xử khác nhau khi biểu thức là `UNKNOWN`.
4. Dùng `IS NULL`, `IS NOT NULL`, `IS [NOT] DISTINCT FROM` và `IS [NOT] TRUE/FALSE/UNKNOWN` đúng tình huống.
5. Tránh bẫy `= NULL`, `<> NULL`, `NOT IN` chứa `NULL`, `LEFT JOIN` bị biến thành inner join và `COUNT(column)` bỏ qua `NULL`.
6. Thiết kế **required/optional/conditional completeness** với phạm vi, mẫu số, chuẩn hóa whitespace, trạng thái phụ thuộc và các trường hợp không xác định.
7. Tính **`COUNT(*)`, `COUNT(expr)`, `COUNT(DISTINCT expr)`, `FILTER`, `SUM`, `AVG`, `BOOL_AND`** mà không để `NULL` làm sai báo cáo.
8. Dựng fixture **14 sự kiện nguồn kỳ vọng, 12 đã nhận**, trong đó **4 accepted, 8 quarantined, 9 rule violations trên 8 event lỗi**.
9. Viết SQL PostgreSQL 15+ từ schema, raw events, normalized flags, decisions và accepted facts tới **manifest/field completeness, key/value parity**.
10. Viết Java 17+ mô phỏng ba giá trị logic và đánh giá trường bắt buộc/điều kiện với kết quả đối soát được.
11. Thiết kế monitoring, policy gate, evidence và kiểm thử trường hợp biên mà không nhầm **test execution PASS** với **data ready**.

## 2. “Thiếu dữ liệu” không chỉ có một hình thức

| Tình huống | Ví dụ | Có là SQL `NULL`? | Cách xử lý |
|---|---|---|---|
| Trường SQL không có giá trị | `customer_id IS NULL` | **Có** | Kiểm requiredness theo hợp đồng |
| Chuỗi rỗng | `customer_id=''` | Không | Có thể coi missing sau normalization |
| Chuỗi toàn dấu cách | `customer_id='   '` | Không | `BTRIM`/normalization theo policy |
| Chuỗi sentinel | `customer_id='N/A'` | Không | Mapping theo source/version, không tự suy |
| Số 0 | `amount_minor=0` | Không | Hợp lệ hay không tùy loại giao dịch |
| JSON thiếu key | `{}` thiếu `customer_id` | SQL extraction có thể trả NULL | Giữ bằng chứng key presence |
| JSON chứa literal `null` | `{"customer_id":null}` | **JSON null** là JSON value | Phân biệt trước khi dùng `->>` |
| Field tùy chọn chưa khai báo | `promo_code=NULL` | Có thể | Không gọi lỗi nếu optional |
| Field bắt buộc theo trạng thái | Email khi `FULFILLED` | Có thể thiếu | Kiểm trạng thái trước và điều kiện |
| Trạng thái nghiệp vụ cũng `NULL` | `status_code=NULL` | Có | Quyết định email required chưa biết; xử lý dependency |
| Không có source event nào cho một expected key | 12/14 event kỳ vọng | **Không phải row có NULL** | Dùng manifest/anti-join nguồn, không dùng `COUNT(column)` |
| Event đến sau cutoff | Missing ở as-of, eventual nhận đủ | Không nhất thiết | Đo on-time và eventual riêng |
| Reference không match | Merchant key không có effective row | Không nhất thiết | Join/anti-join và versioned reference |
| Chưa chạy rule | Không có observation | Không phải field NULL | `MISSING_MEASUREMENT`, không phải PASS |

**“Có một bản ghi nhưng field `NULL`”** khác với **“chưa hề có bản ghi”**. Phép kiểm `IS NULL` chỉ có thể đánh giá những rows thực sự được đọc. Nếu manifest nguồn dự kiến 14 unique events nhưng raw chỉ có 12, một query trên raw **không thể tự sinh ra hai rows còn thiếu để kiểm `customer_id IS NULL`**.

### 2.1. Semantics quyết định missingness

Ví dụ:

- `contact_email` có thể **optional** cho `SUBMITTED`, **required** cho `FULFILLED`.
- `promo_code` có thể optional trong mọi trạng thái.
- `amount_minor=0` có thể hợp lệ với một loại adjustment, nhưng không hợp lệ với `SALE` theo quy tắc minh họa.
- `order_status='CANCELLED'` có thể hợp lệ trong domain khác; trong **fixture này** tập status hợp lệ chỉ gồm `SUBMITTED` và `FULFILLED`.

Không thay **business definition** bằng quy tắc kỹ thuật chung như “mọi chuỗi rỗng và mọi số 0 đều sai”. Data Owner/Steward phải quản lý định nghĩa; SQL chỉ thực thi đúng phiên bản đã được duyệt.

## 3. Fixture xuyên suốt: 14 expected, 12 observed

Ta giả định:

```text
data_product         = orders_curated
source_system        = ORDER_API
tenant               = T1
source_snapshot_id   = snap-W0-v1
source_window_utc    = [2026-12-10T10:00:00Z,
                        2026-12-10T10:10:00Z)
source_cutoff_utc    = 2026-12-10T10:16:00Z
source_manifest      = CLOSED, VERIFIED
expected_unique      = 14
observed_raw_unique  = 12
expected P0/P1       = 7/7
observed P0/P1       = 6/6
event_kind           = SALE for every observed event
valid_status         = SUBMITTED, FULFILLED
required_customer    = normalized nonblank for all events
required_amount      = non-NULL and >0 for SALE
required_email       = nonblank only when FULFILLED
accepted_to_fact     = exact business key/amount/currency
```

Mười hai events:

| Event | Partition | Status | Customer | Email | Amount VND minor | Nhận xét |
|---|---|---|---|---|---:|---|
| E001 | P0 | SUBMITTED | C001 | `NULL` | 10.000 | **Hợp lệ**: email optional |
| E002 | P0 | FULFILLED | C002 | a@example.test | 20.000 | Hợp lệ |
| E003 | P0 | FULFILLED | **`NULL`** | b@example.test | 30.000 | Thiếu customer |
| E004 | P0 | FULFILLED | **`'   '`** | **`NULL`** | 40.000 | Thiếu customer **và** email |
| E005 | P0 | SUBMITTED | C005 | `NULL` | **`NULL`** | Thiếu amount |
| E006 | P0 | SUBMITTED | C006 | `NULL` | **0** | Amount SALE không hợp lệ |
| E007 | P1 | FULFILLED | C007 | **`'   '`** | 70.000 | Thiếu email theo status |
| E008 | P1 | FULFILLED | C008 | c@example.test | **-500** | Amount SALE không hợp lệ |
| E009 | P1 | SUBMITTED | **`' C009 '`** | `NULL` | 90.000 | Hợp lệ sau trim |
| E010 | P1 | **`NULL`** | C010 | `NULL` | 100.000 | Thiếu status; email required chưa xác định |
| E011 | P1 | **CANCELLED** | C011 | `NULL` | 110.000 | Status không thuộc enum fixture |
| E012 | P1 | FULFILLED | C012 | d@example.test | 120.000 | Hợp lệ |

Ở đây `NULL` trong bảng là **giá trị SQL NULL thực**, không phải text `'NULL'`. Email `NULL` của E001/E005/E006/E009 là **được phép** vì status `SUBMITTED`. E004 gây **hai vi phạm trên cùng một event**, nên không được cộng số rule violations rồi gọi đó là số bản ghi lỗi unique.

### 3.1. Các kết quả cần đúng

| Chỉ số | Kỳ vọng |
|---|---:|
| Source unique coverage | **12/14 = 85,7143%** |
| Customer SQL NULL thực | **1** (E003) |
| Customer blank-only | **1** (E004) |
| Customer semantic missing | **2** (E003, E004) |
| Customer completeness | **10/12 = 83,3333%** |
| Amount SQL NULL | **1** (E005) |
| Amount `>0` TRUE/FALSE/UNKNOWN | **9 / 2 / 1** |
| Status NULL / invalid enum | **1 / 1** |
| Status thuộc tập hợp lệ | **10/12** |
| FULFILLED events | **6** |
| FULFILLED email missing | **2** (E004, E007) |
| Conditional email completeness | **4/6 = 66,6667%** |
| Unique accepted / quarantined | **4 / 8** |
| Rule violation occurrences | **9**, trên **8 event lỗi** |
| Accepted/observed | **4/12 = 33,3333%** |
| Usable/expected | **4/14 = 28,5714%** |
| Accepted-to-fact keys | **4** |
| Accepted-to-fact total VND | **240.000** |
| Accepted-to-fact key/value diff | **0** |

**Không tự gán amount/ID/quality cho hai expected events chưa đến nguồn.** Nếu manifest chỉ cho expected counts theo partition, báo **missing count=1 ở P0 và 1 ở P1**; không bịa E013/E014 là những IDs chưa tới.

## 4. SQL NULL là gì về mặt logic?

Trong SQL, `NULL` biểu diễn **giá trị không có/không được xác định** trong một biểu thức; không phải một giá trị thông thường có thể so bằng `=`. Ba giá trị của **SQL search condition**:

- `TRUE`: biểu thức đúng.
- `FALSE`: biểu thức sai.
- `UNKNOWN`: SQL không thể kết luận đúng/sai từ các operand có `NULL`.

Trong PostgreSQL, kiểu `BOOLEAN` nhận `TRUE`, `FALSE` và `NULL`; khi đưa vào ngữ cảnh logic, boolean `NULL` ứng với **`UNKNOWN`**. Đây không phải giá trị chuỗi `'UNKNOWN'`.

Ví dụ:

```sql
SELECT
    5 > 0                    AS ordinary_true,
    5 < 0                    AS ordinary_false,
    NULL::INTEGER > 0        AS unknown_comparison,
    NULL::INTEGER = NULL     AS unknown_equality,
    NULL::INTEGER <> NULL    AS unknown_inequality,
    NULL::INTEGER IS NULL    AS explicit_null_test;
```

Kết quả ba phép so sánh chứa `NULL` là **SQL NULL** (nghĩa logic UNKNOWN); phép cuối `IS NULL` trả **TRUE**.

### 4.1. “NULL bằng NULL” không dùng toán tử `=`

Hai giá trị đều thiếu không chứng minh chúng là cùng một thông tin:

```sql
SELECT
  (NULL::TEXT = NULL::TEXT)
      AS equality_unknown,
  (NULL::TEXT IS NULL)
      AS explicit_missing_true,
  (NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT)
      AS null_safe_same_true,
  (NULL::TEXT IS DISTINCT FROM NULL::TEXT)
      AS null_safe_different_false;
```

`IS NOT DISTINCT FROM` là một **phép so null-safe**, hữu ích cho diff/versioned reconciliation. Nó không có nghĩa hai `NULL` bất kỳ về nghiệp vụ phải được coi là cùng một business key.

### 4.2. Không suy ý nghĩa từ biểu diễn trên màn hình

Một client SQL có thể hiển thị `NULL` bằng ô trống, chữ `(null)` hoặc ký hiệu khác. Một ô trống do client render **không chứng minh** cột có chuỗi rỗng. Hãy truy vấn `IS NULL` và xuất typed diagnostics; không dựa vào screenshot.

## 5. Bảng chân trị của NOT, AND và OR

### 5.1. Phủ định

| A | `NOT A` |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| **UNKNOWN** | **UNKNOWN** |

Tương đương SQL:

```sql
SELECT
    NOT TRUE                 AS false_result,
    NOT FALSE                AS true_result,
    NOT NULL::BOOLEAN        AS unknown_result;
```

### 5.2. Phép AND

| A | B=TRUE | B=FALSE | B=UNKNOWN |
|---|---|---|---|
| **TRUE** | TRUE | FALSE | UNKNOWN |
| **FALSE** | FALSE | FALSE | FALSE |
| **UNKNOWN** | UNKNOWN | FALSE | UNKNOWN |

**FALSE AND UNKNOWN = FALSE** vì chỉ cần một vế FALSE thì cả hội chắc chắn sai.

### 5.3. Phép OR

| A | B=TRUE | B=FALSE | B=UNKNOWN |
|---|---|---|---|
| **TRUE** | TRUE | TRUE | TRUE |
| **FALSE** | TRUE | FALSE | UNKNOWN |
| **UNKNOWN** | TRUE | UNKNOWN | UNKNOWN |

**TRUE OR UNKNOWN = TRUE** vì chỉ cần một vế TRUE thì cả tuyển chắc chắn đúng.

### 5.4. Chạy bảng chân trị trực tiếp với PostgreSQL

```sql
WITH v(label,flag) AS (
  VALUES
    ('T',TRUE),
    ('F',FALSE),
    ('U',NULL::BOOLEAN)
)
SELECT
    a.label AS a,
    b.label AS b,
    a.flag AND b.flag AS and_result,
    a.flag OR  b.flag AS or_result,
    NOT a.flag AS not_a
FROM v a CROSS JOIN v b
ORDER BY a.label,b.label;
```

Có chín cặp A×B. Nếu công cụ hiển thị kết quả trống cho UNKNOWN, dùng thêm:

```sql
WITH v(label,flag) AS (
  VALUES ('T',TRUE),
         ('F',FALSE),
         ('U',NULL::BOOLEAN)
)
SELECT
    label,
    CASE
      WHEN flag IS TRUE THEN 'TRUE'
      WHEN flag IS FALSE THEN 'FALSE'
      ELSE 'UNKNOWN'
    END AS explicit_truth
FROM v;
```

**Điểm cần nhớ:** Dùng `CASE WHEN expr THEN ... ELSE ...` trực tiếp có thể gom **FALSE và UNKNOWN** vào cùng nhánh `ELSE`. Khi báo cáo quy tắc chất lượng, nên **tách cả ba** nếu UNKNOWN cần xử lý riêng.

## 6. WHERE chỉ giữ điều kiện TRUE

Định nghĩa thực dụng:

```text
WHERE expression = TRUE      → giữ row
WHERE expression = FALSE     → loại row
WHERE expression = UNKNOWN   → cũng loại row
```

Ví dụ trên fixture nếu muốn phát hiện những amount không dương:

```sql
SELECT event_id,amount_minor
FROM dqnull_raw_event
WHERE amount_minor<=0
ORDER BY event_id;
```

Kết quả chỉ **E006 (0)** và **E008 (-500)**. **E005 (NULL) không xuất hiện**, vì `NULL<=0` là UNKNOWN.

Câu kiểm đúng nếu `amount_minor` **bắt buộc đối với SALE**:

```sql
SELECT event_id,amount_minor,
       CASE
         WHEN amount_minor IS NULL
           THEN 'MISSING_AMOUNT'
         WHEN amount_minor<=0
           THEN 'INVALID_SALE_AMOUNT'
         ELSE 'PASS'
       END AS amount_rule
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND event_kind='SALE'
  AND (
      amount_minor IS NULL
      OR amount_minor<=0
  )
ORDER BY event_id;
```

Kết quả **E005=MISSING_AMOUNT**, **E006/E008=INVALID_SALE_AMOUNT**. SQL này **không phụ thuộc vào `UNKNOWN`** để đại diện cho lỗi missing.

### 6.1. `NOT (x>0)` không đồng nghĩa “x không hợp lệ”

```sql
SELECT event_id,amount_minor
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND NOT (amount_minor>0)
ORDER BY event_id;
```

Chỉ ra E006/E008; E005 vẫn bị loại vì `NOT UNKNOWN = UNKNOWN`. Muốn kiểm “số tiền bắt buộc và dương”:

```sql
WHERE amount_minor IS NULL
   OR amount_minor<=0
```

Tuy nhiên predicate này chỉ phù hợp với **event_kind SALE** theo hợp đồng của fixture. Refund/credit có thể có domain rule khác; kiểm event_kind hợp lệ trước.

## 7. IS NULL và IS NOT NULL: kiểm hiện diện chính xác

Thay vì:

```sql
-- SAI về ý nghĩa: không phát hiện SQL NULL.
WHERE customer_id = NULL

-- CŨNG SAI: không phát hiện SQL NULL.
WHERE customer_id <> NULL
```

Dùng:

```sql
SELECT event_id
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND customer_id IS NULL;
```

Kỳ vọng chỉ **E003**. Để kiểm non-null:

```sql
SELECT COUNT(*) AS non_null_customer_rows
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND customer_id IS NOT NULL;
```

Kết quả **11** — nhưng **E004 vẫn là chuỗi toàn dấu cách**, nên chưa đạt semantic completeness.

### 7.1. IS TRUE, IS FALSE, IS UNKNOWN

PostgreSQL hỗ trợ đánh giá trực tiếp truth category:

```sql
SELECT
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS TRUE
  ) AS positive_true,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS FALSE
  ) AS positive_false,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS UNKNOWN
  ) AS positive_unknown
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Kỳ vọng **9 TRUE, 2 FALSE, 1 UNKNOWN**. Tổng **9+2+1=12**, vì đã chia trọn population. Nếu chỉ đếm TRUE/FALSE, một hàng chưa được phân loại sẽ biến mất khỏi mẫu số.

### 7.2. Kiểm biểu thức bool không đồng nghĩa kiểm business value

`(amount_minor>0) IS UNKNOWN` chỉ nói kết quả so sánh chưa xác định; ở predicate đơn giản này nguyên nhân là `amount_minor IS NULL`. Nhưng với biểu thức phức tạp chứa nhiều nullable operands, phải xác định **operand nào thiếu** và dùng reason code thích hợp. Không viết một nhãn `UNKNOWN` chung rồi mất khả năng sửa nguồn.

## 8. Dùng IS DISTINCT FROM để so sánh null-safe

Toán tử `IS DISTINCT FROM` và `IS NOT DISTINCT FROM` **luôn trả TRUE hoặc FALSE**, không trả UNKNOWN do `NULL`.

| A | B | `A = B` | `A IS DISTINCT FROM B` | `A IS NOT DISTINCT FROM B` |
|---|---|---|---|---|
| 5 | 5 | TRUE | FALSE | TRUE |
| 5 | 7 | FALSE | TRUE | FALSE |
| 5 | NULL | UNKNOWN | TRUE | FALSE |
| NULL | 5 | UNKNOWN | TRUE | FALSE |
| NULL | NULL | UNKNOWN | FALSE | TRUE |

SQL:

```sql
WITH pairs(a,b) AS (
  VALUES
    (5::INTEGER,5::INTEGER),
    (5,7),
    (5,NULL::INTEGER),
    (NULL::INTEGER,5),
    (NULL::INTEGER,NULL::INTEGER)
)
SELECT
    a,b,
    a=b AS ordinary_equal,
    a IS DISTINCT FROM b AS changed,
    a IS NOT DISTINCT FROM b AS same_value
FROM pairs;
```

### 8.1. Dùng trong source→fact reconciliation

Khi so một giá trị trước/sau biến đổi:

```sql
WHERE source_amount IS DISTINCT FROM fact_amount
   OR source_currency IS DISTINCT FROM fact_currency
```

Nếu một phía NULL và phía kia có giá trị, phép kiểm trả **TRUE** và không bỏ qua mismatch. Tuy nhiên, nếu **cả hai phía amount đều NULL**, `IS DISTINCT FROM` trả FALSE. Điều đó **không chứng minh hợp lệ** nếu amount là trường bắt buộc: cần kiểm `source_amount IS NULL` như một **requiredness gate riêng**.

### 8.2. Không dùng null-safe equality để “ghép tất cả NULL keys”

`a.event_id IS NOT DISTINCT FROM b.event_id` có thể match hai hàng cùng `NULL event_id`. Nếu có nhiều rows NULL ở hai phía, join có thể thành **many-to-many fan-out**. Business identity phải được kiểm **non-null và unique trước khi join**, không biến missing key thành khóa hợp lệ.

## 9. NOT IN có NULL: bẫy điển hình

Một biểu thức:

```sql
SELECT
    x,
    x IN (10,NULL) AS in_result,
    x NOT IN (10,NULL) AS not_in_result
FROM (
  VALUES
    (10::INTEGER),
    (20::INTEGER),
    (NULL::INTEGER)
) AS t(x);
```

Cho kết quả:

| x | `x IN (10,NULL)` | `x NOT IN (10,NULL)` |
|---|---|---|
| 10 | TRUE | FALSE |
| 20 | UNKNOWN | **UNKNOWN** |
| NULL | UNKNOWN | UNKNOWN |

Với x=20, SQL không thể kết luận `20 <> NULL`; biểu thức `NOT IN` là UNKNOWN. Vì vậy:

```sql
SELECT x
FROM (VALUES (10),(20)) AS t(x)
WHERE x NOT IN (10,NULL);
```

**Không trả hàng nào**, mặc dù 20 không bằng 10.

### 9.1. Subquery NOT IN còn nguy hiểm hơn

Giả sử danh sách ID đã xử lý vô tình chứa một `NULL`:

```sql
SELECT r.event_id
FROM dqnull_raw_event r
WHERE r.event_id NOT IN (
  SELECT processed_id
  FROM some_result_table
);
```

Nếu `some_result_table.processed_id` có `NULL`, các IDs **không match** có thể không được trả về do UNKNOWN. Không coi “anti list rỗng” là bằng chứng không thiếu events.

**Cách an toàn thường dùng:**

```sql
SELECT r.event_id
FROM dqnull_raw_event r
WHERE r.source_snapshot_id='snap-W0-v1'
  AND NOT EXISTS (
    SELECT 1
    FROM dqnull_decision d
    WHERE d.source_snapshot_id=r.source_snapshot_id
      AND d.tenant_id=r.tenant_id
      AND d.source_system=r.source_system
      AND d.event_id=r.event_id
  );
```

`NOT EXISTS` hỏi liệu có **một dòng thỏa điều kiện hay không**; nó không chịu bẫy một giá trị NULL lạc vào projection của `NOT IN`. **Nhưng điều kiện join vẫn phải dùng business identity đúng**, không tự coi các ID NULL là hợp lệ.

### 9.2. Khi nào NOT IN vẫn phù hợp?

Nếu tập giá trị **đã được chứng minh không chứa NULL** bằng schema/constraint và scope, `NOT IN` có thể hợp lệ. Không nhất thiết cấm cú pháp; cần **kiểm giả định**. Trong RCA, nếu anti-join cho kết quả bất thường, hãy kiểm nguồn `NULL` bên phải trước khi kết luận không có missing key.

## 10. JOIN ON khi khóa NULL và LEFT JOIN mất hàng

### 10.1. JOIN chỉ nhận cặp có ON là TRUE

Nếu:

```sql
ON a.customer_id = b.customer_id
```

và một phía `customer_id IS NULL`, predicate là UNKNOWN, **không match**. Đây thường là điều mong muốn khi key bắt buộc và NULL là lỗi cần quarantine. Không cố `COALESCE(customer_id,'UNKNOWN')` ở cả hai phía vì hàng trăm records thiếu key sẽ bị ghép sai thành một thực thể giả.

### 10.2. Điều kiện bảng phải được đặt đúng chỗ

Ví dụ minh họa có reference customer:

```sql
WITH customer_ref(customer_id,is_active) AS (
    VALUES
      ('C001',TRUE),
      ('C002',TRUE),
      ('C009',FALSE)
)
SELECT r.event_id,r.customer_id,
       x.is_active
FROM dqnull_raw_event r
LEFT JOIN customer_ref x
  ON x.customer_id=
     NULLIF(BTRIM(r.customer_id),'')
 AND x.is_active=TRUE
WHERE r.source_snapshot_id='snap-W0-v1'
ORDER BY r.event_id;
```

Phép join giữ **tất cả raw events**, nhưng reference không có/không active cho nhiều keys. Nếu chuyển `x.is_active=TRUE` từ `ON` sang `WHERE`, những hàng thiếu reference bị loại: `LEFT JOIN` có thể hành xử như **INNER JOIN** trong thực tế.

### 10.3. Tìm reference không match nhưng không gộp với missing customer

```sql
WITH customer_ref(customer_id,is_active) AS (
    VALUES ('C001',TRUE),('C002',TRUE),('C009',FALSE)
)
SELECT r.event_id,
       NULLIF(BTRIM(r.customer_id),'') AS customer_key
FROM dqnull_raw_event r
LEFT JOIN customer_ref x
  ON x.customer_id=
       NULLIF(BTRIM(r.customer_id),'')
 AND x.is_active=TRUE
WHERE r.source_snapshot_id='snap-W0-v1'
  AND NULLIF(BTRIM(r.customer_id),'') IS NOT NULL
  AND x.customer_id IS NULL
ORDER BY r.event_id;
```

Chỉ kiểm **nonblank customer key** ở lớp reference để không báo E003/E004 vừa `MISSING_CUSTOMER` vừa `REFERENCE_NOT_FOUND` như hai nguyên nhân độc lập. Kết quả “not active” và “not found” có thể cần reason khác nhau; truy vấn gộp chúng thành **no enabled reference match** và phải có query riêng nếu policy phân biệt.

**Lưu ý:** reference trong ví dụ chỉ có ba rows để minh họa join, **không** phải source-of-truth đầy đủ của fixture. Không dùng nó để thay đổi 4 accepted events đã định nghĩa; cần pinned reference snapshot thật và rules riêng trước khi thêm reference gate vào quyết định.

## 11. CHECK constraint và bẫy UNKNOWN được chấp nhận

PostgreSQL `CHECK` coi constraint đạt khi biểu thức **TRUE hoặc UNKNOWN**; chỉ **FALSE** bị từ chối. Đây là một trong những khác biệt quan trọng nhất giữa `CHECK` và quy tắc validation “required + valid”.

### 11.1. Demo bằng bảng TEMP trong sandbox

```sql
CREATE TEMP TABLE dqnull_check_weak (
    amount_minor NUMERIC(20,0),
    CHECK (amount_minor>0)
);

INSERT INTO dqnull_check_weak(amount_minor)
VALUES (10000),(NULL);

SELECT * FROM dqnull_check_weak;
```

**Cả 10000 và NULL được chấp nhận**. Vì `NULL>0` trả UNKNOWN, không phải FALSE.

Một cách diễn đạt chắc chắn hơn:

```sql
CREATE TEMP TABLE dqnull_check_strict (
    amount_minor NUMERIC(20,0) NOT NULL,
    CHECK (amount_minor>0)
);
```

Hoặc:

```sql
CREATE TEMP TABLE dqnull_check_strict_explicit (
    amount_minor NUMERIC(20,0),
    CHECK (
      amount_minor IS NOT NULL
      AND amount_minor>0
    )
);
```

### 11.2. Tại sao không đặt NOT NULL ở mọi raw field?

Ở **curated/fact** cho sự kiện accepted, `NOT NULL` là defense in depth hợp lý. Nhưng ở **raw landing**, từ chối toàn bộ event ngay khi parse field `NULL` có thể khiến pipeline **mất bằng chứng nguồn và che source gap**. Một thiết kế thường an toàn hơn:

```text
raw immutable / attempts:
  preserve NULL or malformed payload with ingest provenance
      ↓
validation:
  missing/invalid reason code
      ↓
quarantine:
  restricted evidence + responsible owner
      ↓
accepted curated:
  enforce NOT NULL, domain CHECK, uniqueness, parity
```

Nếu `event_id` bản thân NULL, có thể không tạo được row trong keyed raw table có PK. Cần một **landing attempts/quarantine envelope** có `delivery_id` không NULL để giữ payload và reason `MISSING_EVENT_ID`, thay vì bỏ mất sự kiện không có business key.

### 11.3. CHECK enum không bắt NULL nếu không có NOT NULL

```sql
CREATE TEMP TABLE dqnull_status_weak (
  status_code TEXT CHECK (
    status_code IN ('SUBMITTED','FULFILLED')
  )
);
```

`status_code=NULL` vẫn được cho phép bởi `CHECK`. Nếu status bắt buộc, cần `NOT NULL` hoặc `CHECK(status_code IS NOT NULL AND ...)`. Trong raw stage, giữ NULL rồi đánh giá/quarantine với reason sẽ giúp RCA.

## 12. COALESCE, NULLIF và BTRIM dùng đúng mục đích

### 12.1. NULLIF(BTRIM(x),'') chuẩn hóa blank

```sql
SELECT
  event_id,
  customer_id,
  NULLIF(BTRIM(customer_id),'')
    AS normalized_customer,
  NULLIF(BTRIM(customer_id),'') IS NULL
    AS missing_customer
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

- E003: `customer_id=NULL` → normalized NULL.
- E004: `customer_id='   '` → `BTRIM` thành `''` → `NULLIF(...,'')` thành NULL.
- E009: `' C009 '` → `'C009'`, vẫn có giá trị.

**Cần giữ raw value** cho audit. Normalization tạo **cột dẫn xuất**, không xóa evidence có khoảng trắng bất thường.

### 12.2. BTRIM không phải chuẩn hóa mọi whitespace Unicode

`BTRIM(text)` mặc định loại bỏ các ký tự **space theo định nghĩa của PostgreSQL** ở hai đầu, không tự bảo đảm xử lý toàn bộ tab/NBSP/Unicode whitespace theo mọi locale/source. Nếu source có loại whitespace đặc biệt, cần normalization policy rõ, test theo encoding/collation/version. Không mặc định `String.strip()` của Java và `BTRIM()` của PostgreSQL giống nhau với mọi Unicode.

### 12.3. COALESCE cho presentation khác với coalesce cho validation

Hợp lý khi xuất báo cáo:

```sql
SELECT
  event_id,
  COALESCE(
    NULLIF(BTRIM(customer_id),''),
    '[MISSING]'
  ) AS customer_display
FROM dqnull_raw_event;
```

Nhưng nếu viết:

```sql
COALESCE(amount_minor,0) AS amount_minor
```

trước khi tính completeness, E005 bị biến thành **0** và nguồn lỗi thực **MISSING_AMOUNT** bị che. Khi có zero hợp lệ ở domain khác, sai lệch càng khó phát hiện.

**Nếu buộc phải imputate**, lưu riêng `raw_amount_minor`, `imputed_amount_minor`, `imputation_rule_version` và `was_imputed`; consumer phải duyệt việc dùng giá trị suy diễn. Không coi giá trị điền thay là accuracy được xác minh.

### 12.4. COALESCE không xử lý chuỗi rỗng

`COALESCE('', 'MISSING')` trả chuỗi rỗng, vì `''` không phải NULL trong PostgreSQL. Muốn gộp blank theo định nghĩa:

```sql
COALESCE(NULLIF(BTRIM(customer_id),''),'[MISSING]')
```

**DBMS khác có thể có quy tắc chuỗi rỗng khác**; bài này khẳng định hành vi của PostgreSQL 15+.

## 13. Conditional requiredness: khi điều kiện phụ thuộc cũng NULL

Quy tắc fixture:

```text
IF status_code = 'FULFILLED'
  THEN contact_email must be nonblank
ELSE IF status_code = 'SUBMITTED'
  THEN email is optional
ELSE
  status is missing/invalid → do not silently infer policy
```

SQL thiếu xử lý `NULL` dễ dùng:

```sql
WHERE status_code='FULFILLED'
  AND contact_email IS NULL
```

Sai theo business rule vì:

1. **E007** có email toàn dấu cách, không phải SQL NULL.
2. **E010** status NULL: điều kiện `status='FULFILLED'` UNKNOWN. Không thể tự nói email optional.
3. **E011** status CANCELLED: chưa thuộc chính sách hợp lệ; phải lỗi status trước.

### 13.1. Predicate an toàn cho email conditional

```sql
SELECT
    event_id,status_code,contact_email,
    (
      status_code IS NOT DISTINCT FROM 'FULFILLED'
      AND NULLIF(BTRIM(contact_email),'') IS NULL
    ) AS missing_required_email
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

Kết quả `TRUE` chỉ cho **E004 và E007**. Với E010 status NULL, `IS NOT DISTINCT FROM 'FULFILLED'` trả **FALSE** chứ không UNKNOWN. Nhưng **E010 không được gọi PASS**: một **rule riêng `MISSING_STATUS`** phải chặn.

### 13.2. Đếm denominator conditional đúng cách

```sql
SELECT
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
  ) AS applicable_fulfilled,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(contact_email),'') IS NULL
  ) AS missing_email,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(contact_email),'') IS NOT NULL
  ) AS present_email,
  COUNT(*) FILTER (
    WHERE status_code IS NULL
  ) AS unknown_dependency_status,
  COUNT(*) FILTER (
    WHERE status_code IS NOT NULL
      AND status_code NOT IN ('SUBMITTED','FULFILLED')
  ) AS invalid_dependency_status
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Kỳ vọng: **6 applicable, 2 missing, 4 present, 1 unknown status, 1 invalid status**. `4/6` là **completeness trên sáu events xác định đã FULFILLED**, không được báo “mọi sự kiện đã được đánh giá email required” vì có hai events với status chưa hợp lệ.

## 14. COUNT(*), COUNT(column) và COUNT(DISTINCT)

SQL aggregate có đặc điểm:

- `COUNT(*)` đếm **tất cả rows**, dù có nullable columns.
- `COUNT(expression)` chỉ đếm rows mà expression **không NULL**.
- `COUNT(DISTINCT expression)` đếm **các giá trị phân biệt và không NULL** đối với một expression.
- `GROUP BY nullable_column` tạo **một nhóm** cho các rows có NULL trong grouping column.
- `SUM/AVG/MIN/MAX(expression)` thông thường bỏ qua NULL operands; khi không có giá trị phù hợp, nhiều aggregate trả NULL chứ không phải 0.

### 14.1. Trên customer_id của fixture

```sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(customer_id) AS sql_non_null_customers,
    COUNT(NULLIF(BTRIM(customer_id),''))
      AS semantic_present_customers,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL
    ) AS sql_null_customers,
    COUNT(*) FILTER (
      WHERE customer_id IS NOT NULL
        AND BTRIM(customer_id)=''
    ) AS blank_only_customers
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Expected:

```text
all_rows                    = 12
sql_non_null_customers      = 11
semantic_present_customers  = 10
sql_null_customers          = 1
blank_only_customers        = 1
```

Nếu dùng `COUNT(customer_id)/COUNT(*)=11/12` sẽ báo 91,67% đầy đủ — **cao hơn** semantic completeness `10/12=83,33%` vì đã đếm E004 blank như có customer.

### 14.2. COUNT(email) không xét điều kiện nghiệp vụ

```sql
SELECT
    COUNT(contact_email) AS raw_non_null_email,
    COUNT(NULLIF(BTRIM(contact_email),''))
      AS nonblank_email
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Kết quả **5** raw non-null và **4** nonblank. Nhưng **completeness required email phải lấy `4/6`**, không dùng `4/12` hay `4/5` vì trường chỉ bắt buộc khi `FULFILLED`.

### 14.3. Count distinct và NULL

```sql
SELECT
    COUNT(DISTINCT customer_id)
      AS distinct_raw_customer_values,
    COUNT(DISTINCT NULLIF(BTRIM(customer_id),''))
      AS distinct_normalized_nonblank
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Nếu source có nhiều `NULL`/blank hoặc khác whitespace, hai số có thể khác. **`COUNT(DISTINCT)` không phải kiểm missingness**; phải đo missing và uniqueness theo **đúng business key** riêng.

## 15. Aggregate boolean có thể che UNKNOWN

Một phép kiểm tưởng như tiện:

```sql
SELECT
    BOOL_AND(amount_minor>0) AS all_amounts_positive
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Trong fixture có E006/E008 FALSE nên kết quả FALSE. Nhưng hãy tưởng tượng mọi amount khác đều dương, chỉ E005 `NULL`: PostgreSQL aggregate `BOOL_AND` **bỏ qua NULL operands**, nên có thể trả **TRUE** dù một hàng chưa được kiểm.

### 15.1. Không chữa bằng COALESCE ở ngoài aggregate

```sql
COALESCE(BOOL_AND(amount_minor>0),FALSE)
```

Nếu aggregate có nhiều TRUE và một UNKNOWN, `BOOL_AND` có thể đã trả TRUE; `COALESCE` ở ngoài **không phát hiện NULL bị bỏ qua**.

### 15.2. Dùng total categories hoặc COALESCE trước khi aggregate

Nếu chính sách `NULL amount = vi phạm` và scope toàn SALE:

```sql
SELECT
    BOOL_AND(
      COALESCE(amount_minor>0,FALSE)
    ) AS every_sale_amount_required_positive
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Hoặc minh bạch hơn:

```sql
SELECT
  COUNT(*) AS assessed,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS TRUE
  ) AS valid_amount,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS FALSE
  ) AS invalid_nonpositive_amount,
  COUNT(*) FILTER (
    WHERE (amount_minor>0) IS UNKNOWN
  ) AS missing_or_unknown_amount
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Kết quả **12/9/2/1**. Bảng phân loại **TRUE/FALSE/UNKNOWN** tốt hơn một boolean tổng khi cần reason và denominator cho DQ.

### 15.3. Tập rỗng khác với toàn bộ đều PASS

Một aggregate không có hàng đầu vào có thể cho:

```sql
SELECT
  COUNT(*) AS rows_count,
  SUM(amount_minor) AS amount_sum,
  BOOL_AND(amount_minor>0) AS all_positive
FROM dqnull_raw_event
WHERE source_snapshot_id='no-such-snapshot';
```

`COUNT(*)=0`, còn `SUM` và `BOOL_AND` là NULL. Nếu nguồn **expected=0/observed=0** và verified, có thể là `EMPTY_VALID` theo hợp đồng; nếu expected>0 mà không nhận event, phải **BLOCK_SOURCE_MISSING**. **Không dùng `COALESCE(SUM(...),0)` để đánh đồng nguồn không gửi với tổng tiền bằng 0**.

## 16. GROUP BY, ORDER BY và UNIQUE với NULL

### 16.1. GROUP BY gom NULL vào cùng nhóm

```sql
SELECT
    status_code,
    COUNT(*) AS events
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
GROUP BY status_code
ORDER BY status_code NULLS FIRST;
```

Kết quả:

```text
NULL         1
CANCELLED    1
FULFILLED    6
SUBMITTED    4
```

Đây là **nhóm thống kê**, không nói hai rows có NULL status là “cùng một status nghiệp vụ xác thực”.

### 16.2. Default UNIQUE có thể cho nhiều NULL

Trong PostgreSQL 15+, một unique constraint thông thường coi các NULL là phân biệt cho mục đích uniqueness:

```sql
CREATE TEMP TABLE dqnull_default_unique (
  external_id TEXT UNIQUE
);

INSERT INTO dqnull_default_unique(external_id)
VALUES (NULL),(NULL);
```

Hai NULL có thể được insert. PostgreSQL 15+ có tùy chọn:

```sql
CREATE TEMP TABLE dqnull_strict_unique (
  external_id TEXT UNIQUE NULLS NOT DISTINCT
);
```

Ở bảng này, hai NULL cùng cột sẽ xung đột uniqueness. **Nhưng nếu business key bắt buộc, `NOT NULL` vẫn là điều kiện nền tảng**; “chỉ được một NULL” không có nghĩa nhận được một event thiếu identity hợp lệ.

### 16.3. ORDER BY cần diễn đạt NULL positioning

```sql
ORDER BY amount_minor NULLS LAST
```

Điều này chỉ ảnh hưởng **thứ tự hiển thị/sort**, không biến NULL thành amount. Khi xuất top/bottom anomalies, hãy ghi cách xử lý missing; đừng vô tình coi NULL là giá trị cực đại/cực tiểu.

## 17. JSONB: key vắng mặt khác JSON null, cả hai khác chuỗi "null"

Khi nguồn là JSON, phải phân biệt:

```json
{}
{"customer_id": null}
{"customer_id": ""}
{"customer_id": "null"}
{"customer_id": "C001"}
```

Trong PostgreSQL `jsonb`, cú pháp `payload ? 'customer_id'` kiểm **key tồn tại**; `payload->'customer_id'` có thể nhận JSON null hoặc SQL NULL nếu key không có; `payload->>'customer_id'` cho text và thường trả SQL NULL với JSON null/missing key.

### 17.1. SQL phân loại không làm mất bằng chứng

```sql
WITH p(label,payload) AS (
  VALUES
    ('absent','{}'::JSONB),
    ('json_null','{"customer_id":null}'::JSONB),
    ('empty','{"customer_id":""}'::JSONB),
    ('string_null','{"customer_id":"null"}'::JSONB),
    ('value','{"customer_id":"C001"}'::JSONB)
)
SELECT
    label,
    payload ? 'customer_id' AS has_key,
    JSONB_TYPEOF(payload->'customer_id') AS json_type,
    payload->>'customer_id' AS extracted_text,
    NULLIF(BTRIM(
      payload->>'customer_id'
    ),'') IS NULL AS semantic_missing_basic
FROM p
ORDER BY label;
```

| label | has_key | json_type | extracted_text | Basic missing |
|---|---|---|---|---|
| absent | FALSE | SQL NULL | SQL NULL | TRUE |
| json_null | TRUE | `null` | SQL NULL | TRUE |
| empty | TRUE | `string` | `''` | TRUE |
| string_null | TRUE | `string` | `'null'` | **FALSE** |
| value | TRUE | `string` | `'C001'` | FALSE |

Nếu source contract xem string `'null'` là sentinel thiếu, cần **rule mapping có source/version**. Không tự coi mọi chữ “null” trong văn bản là missing; có domain cho phép literal đó.

### 17.2. Không flatten JSON rồi quên structural error

Nếu schema bắt buộc **key phải tồn tại**, `{}` và `{"customer_id":null}` có thể có **hai loại vi phạm khác nhau**: `MISSING_KEY` và `EXPLICIT_NULL`. `->>` trả NULL cho cả hai, nên nếu chỉ lưu extracted text thì không thể phân tích root cause. Lưu raw JSON/manifest hoặc per-field presence/type flags.

### 17.3. JSON array/object và “không có phần tử”

Một field `items=[]` là **array rỗng**, không phải SQL NULL; có hợp lệ hay không phụ thuộc số line items tối thiểu. Một field object thiếu `items` là structural missing. Định nghĩa quality rule phải nêu **field path, JSON type, requiredness và min cardinality**, không chỉ `IS NULL`.

## 18. Câu hỏi đầu tiên khi lập chỉ số: mẫu số là gì?

Có ba lớp population cần tách:

1. **Expected source population** theo manifest: **14 unique events**.
2. **Observed raw population**: **12 unique events thực có**.
3. **Conditional scope**: ví dụ **6 events status FULFILLED** khi kiểm email.

Các công thức:

\[
\mathrm{source\_coverage}
=\frac{\mathrm{observed\ unique}}{\mathrm{verified\ expected\ unique}}
=\frac{12}{14}\approx85.7143\%.
\]

\[
\mathrm{customer\_completeness}
=\frac{\mathrm{observed\ with\ normalized\ customer}}
{\mathrm{observed\ unique}}
=\frac{10}{12}\approx83.3333\%.
\]

\[
\mathrm{conditional\_email\_completeness}
=\frac{\mathrm{FULFILLED\ with\ nonblank\ email}}
{\mathrm{known\ FULFILLED}}
=\frac{4}{6}\approx66.6667\%.
\]

\[
\mathrm{decision\_coverage}
=\frac{\mathrm{accepted}+\mathrm{quarantined}}
{\mathrm{observed}}
=\frac{4+8}{12}=100\%.
\]

\[
\mathrm{usable\_vs\_expected}
=\frac{\mathrm{accepted}}
{\mathrm{verified\ expected}}
=\frac{4}{14}\approx28.5714\%.
\]

**Decision coverage 100% không chứng minh source coverage 100%.** Nó chỉ nói mọi event đã quan sát được đã nhận quyết định. Hai source events thiếu không thể bị xử lý như field NULL của một row đã tới.

### 18.1. Denominator=0 không tự được diễn giải 100%

`NULLIF(denominator,0)` giúp tránh division by zero:

```sql
SELECT observed_unique::NUMERIC
       / NULLIF(expected_unique,0)
       AS receipt_ratio
FROM some_metrics;
```

Nhưng kết quả NULL của phép chia khi denominator=0 **không tự là `EMPTY_VALID`**. Nếu manifest chứng minh chu kỳ không có expected events và observed cũng 0, dùng trạng thái `EMPTY_VALID` theo policy; nếu không có manifest thì `UNKNOWN_MANIFEST`; nếu expected 0 nhưng observed>0, có thể là `UNEXPECTED_SOURCE`.

## 19. SQL PostgreSQL 15+: dựng bảng fixture

Các câu SQL từ đây tạo **bảng riêng mang tiền tố `dqnull_*` trong sandbox/database thử nghiệm**. Thứ tự chạy: **DDL → seed manifest/raw → profiling → views → decisions → facts → reconciliation**. Không chạy tạo/insert trên production để “thử ví dụ”.

### 19.1. Source manifest (expected độc lập)

```sql
CREATE TABLE dqnull_manifest (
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

**Manifest phải được source owner xác minh**, không lấy `COUNT(raw)` làm expected. Nếu không có expected key inventory, chỉ kết luận được **missing count**, không biết cụ thể những key nào vắng.

### 19.2. Raw unique events giữ nullable business fields

```sql
CREATE TABLE dqnull_raw_event (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    status_code TEXT,
    customer_id TEXT,
    contact_email TEXT,
    amount_minor NUMERIC(20,0),
    event_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    )
);
```

`event_id` ở bảng **deduplicated keyed raw** phải non-null do PK. Nếu ingestion thật gặp missing event ID, lưu ở **landing attempts/quarantine riêng** có `delivery_id`, hash và raw evidence. Đừng để DB constraint làm mất record mà manifest vẫn kỳ vọng.

`amount_minor` là **số nguyên VND minor units** trong fixture, không được tính bằng `DOUBLE PRECISION` cho đối soát tài chính. Event kind scope là `SALE`; chính sách cho refund có thể khác.

### 19.3. Decisions và accepted fact output

```sql
CREATE TABLE dqnull_decision (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    primary_reason TEXT,
    rule_version TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    FOREIGN KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ) REFERENCES dqnull_raw_event(
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    CHECK (
      disposition IN ('ACCEPTED','QUARANTINED')
    ),
    CHECK (
      (disposition='ACCEPTED'
        AND primary_reason IS NULL)
      OR
      (disposition='QUARANTINED'
        AND primary_reason IS NOT NULL)
    )
);

CREATE TABLE dqnull_fact (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    CHECK (publication_revision>0)
);
```

`dqnull_fact` trong bài chỉ là **candidate accepted output**, không chứng minh consumer đã nhận publication hoặc source đầy đủ. Dùng **reconciliation gate** để bảo đảm fact không chứa quarantined event và amount không thay.

## 20. SQL: seed manifest 14 và raw 12

### 20.1. Manifest: hai partitions, mỗi partition expected 7

```sql
INSERT INTO dqnull_manifest (
  source_snapshot_id,tenant_id,source_system,
  part_id,expected_unique,
  manifest_closed,manifest_verified,
  source_cutoff,manifest_ref
)
VALUES
('snap-W0-v1','T1','ORDER_API',
 'P0',7,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1'),
('snap-W0-v1','T1','ORDER_API',
 'P1',7,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1');
```

### 20.2. Sinh 12 rows với từng lỗi được kiểm soát

```sql
INSERT INTO dqnull_raw_event (
    source_snapshot_id,tenant_id,source_system,
    event_id,part_id,event_kind,status_code,
    customer_id,contact_email,amount_minor,
    event_at,received_at
)
SELECT
    'snap-W0-v1','T1','ORDER_API',
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=6 THEN 'P0' ELSE 'P1' END,
    'SALE',
    CASE
      WHEN i=10 THEN NULL
      WHEN i=11 THEN 'CANCELLED'
      WHEN i IN (2,3,4,7,8,12) THEN 'FULFILLED'
      ELSE 'SUBMITTED'
    END,
    CASE
      WHEN i=3 THEN NULL
      WHEN i=4 THEN '   '
      WHEN i=9 THEN ' C009 '
      ELSE 'C'||LPAD(i::TEXT,3,'0')
    END,
    CASE
      WHEN i=2 THEN 'a@example.test'
      WHEN i=3 THEN 'b@example.test'
      WHEN i=7 THEN '   '
      WHEN i=8 THEN 'c@example.test'
      WHEN i=12 THEN 'd@example.test'
      ELSE NULL
    END,
    CASE
      WHEN i=5 THEN NULL::NUMERIC(20,0)
      WHEN i=6 THEN 0::NUMERIC(20,0)
      WHEN i=8 THEN -500::NUMERIC(20,0)
      ELSE (i*10000)::NUMERIC(20,0)
    END,
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + i*INTERVAL '30 seconds',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
FROM GENERATE_SERIES(1,12) AS g(i);
```

Fixture **không chứa duplicate source event IDs**; bảng raw đại diện **12 unique events**. Trong hệ thống at-least-once thật cần **landing attempts**, kiểm **same-ID/same-hash retry** và **same-ID/different-hash conflict** trước khi dựng unique stage. Không dùng `DISTINCT ON` để tự chọn một payload khi xảy ra conflict.

### 20.3. Quick verification

```sql
SELECT
    part_id,
    COUNT(*) AS observed_unique,
    MIN(event_id) AS first_event,
    MAX(event_id) AS last_event
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
GROUP BY part_id
ORDER BY part_id;
```

Expected:

```text
P0  6  E001  E006
P1  6  E007  E012
```

**Hai events thiếu là thiếu theo số lượng kỳ vọng**, không có row ID hoặc amount trong fixture. Không được tự dựng ID E013/E014 để làm kiểm thử source parity nếu manifest không ghi chúng.

## 21. SQL: profiling trường thiếu trước khi ra quyết định

### 21.1. Tập các loại missing customer

```sql
SELECT
    event_id,
    CASE
      WHEN customer_id IS NULL THEN 'SQL_NULL'
      WHEN BTRIM(customer_id)='' THEN 'BLANK_ONLY'
      ELSE 'PRESENT'
    END AS customer_presence
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

E003=`SQL_NULL`; E004=`BLANK_ONLY`; E009=`PRESENT` sau khi trim. Khi băm/canonicalize business identity, hãy giữ **original bytes** và normalization rule version để người điều tra biết vì sao whitespace được coi missing.

### 21.2. TRUE/FALSE/UNKNOWN của amount

```sql
SELECT
    event_id,
    amount_minor,
    CASE
      WHEN (amount_minor>0) IS TRUE THEN 'TRUE'
      WHEN (amount_minor>0) IS FALSE THEN 'FALSE'
      ELSE 'UNKNOWN'
    END AS amount_positive_truth
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
ORDER BY event_id;
```

Kỳ vọng:

- `E005`: UNKNOWN do amount NULL.
- `E006,E008`: FALSE.
- Chín events còn lại: TRUE.

**Không ghi trạng thái E005 là FALSE** trong báo cáo truth-table; tuy nhiên **business rule required amount** sẽ đánh dấu **MISSING_AMOUNT=FAIL** ở tầng quyết định.

### 21.3. Tổng quan semantic missingness

```sql
SELECT
    COUNT(*) AS observed_unique,
    COUNT(customer_id) AS customer_sql_not_null,
    COUNT(
      NULLIF(BTRIM(customer_id),'')
    ) AS customer_semantic_present,
    COUNT(*) FILTER (
      WHERE NULLIF(BTRIM(customer_id),'') IS NULL
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_minor IS NULL
    ) AS missing_amount,
    COUNT(*) FILTER (
      WHERE amount_minor<=0
    ) AS invalid_nonpositive_amount,
    COUNT(*) FILTER (
      WHERE status_code IS NULL
    ) AS missing_status,
    COUNT(*) FILTER (
      WHERE status_code IS NOT NULL
        AND status_code NOT IN (
          'SUBMITTED','FULFILLED'
        )
    ) AS invalid_status
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1';
```

Expected `12,11,10,2,1,2,1,1`. Các metrics có population **observed unique=12**; source gap **2** phải lấy riêng từ manifest.

## 22. SQL: một view chuẩn hóa và bộ cờ không có UNKNOWN ngầm

Ta định nghĩa rõ **raw value**, **normalized value** và **các boolean flags chắc chắn TRUE/FALSE**. Mỗi flag được diễn giải theo hợp đồng:

- `missing_customer`: SQL NULL hoặc blank-only sau trim.
- `missing_status`: SQL NULL.
- `invalid_status`: có status nhưng ngoài enum.
- `missing_amount`: SQL NULL.
- `invalid_sale_amount`: amount có giá trị nhưng không dương, với SALE.
- `missing_fulfilled_email`: chỉ xét khi status xác định là FULFILLED.
- `invalid_event_kind`: event không thuộc SALE scope của fixture.
- `missing_event_time`: thiếu timestamp bắt buộc trong fixture.

### 22.1. View dùng chung cho nhiều phép kiểm

```sql
CREATE VIEW dqnull_flags AS
WITH normalized AS (
  SELECT
      r.*,
      NULLIF(BTRIM(r.customer_id),'')
        AS customer_norm,
      NULLIF(BTRIM(r.contact_email),'')
        AS email_norm
  FROM dqnull_raw_event r
)
SELECT
    n.*,
    (n.customer_norm IS NULL)
      AS missing_customer,
    (n.status_code IS NULL)
      AS missing_status,
    (
      n.status_code IS NOT NULL
      AND n.status_code NOT IN (
        'SUBMITTED','FULFILLED'
      )
    ) AS invalid_status,
    (n.amount_minor IS NULL)
      AS missing_amount,
    (
      n.amount_minor IS NOT NULL
      AND n.event_kind='SALE'
      AND n.amount_minor<=0
    ) AS invalid_sale_amount,
    (
      n.status_code IS NOT DISTINCT FROM 'FULFILLED'
      AND n.email_norm IS NULL
    ) AS missing_fulfilled_email,
    (n.event_kind IS DISTINCT FROM 'SALE')
      AS invalid_event_kind,
    (n.event_at IS NULL)
      AS missing_event_time
FROM normalized n;
```

Trong PostgreSQL, các cờ này có giá trị **TRUE hoặc FALSE** ngay cả khi một số source fields NULL, nhờ kiểm `IS NULL`/`IS NOT DISTINCT FROM` và điều kiện có vế guard `IS NOT NULL`. Cách dùng này phải được đối chiếu bằng unit tests trên NULL, blank và invalid enum.

### 22.2. Đếm riêng từng rule failure

```sql
SELECT
    COUNT(*) AS raw_unique,
    COUNT(*) FILTER (
      WHERE missing_customer
    ) AS missing_customer_n,
    COUNT(*) FILTER (
      WHERE missing_fulfilled_email
    ) AS missing_email_n,
    COUNT(*) FILTER (
      WHERE missing_amount
    ) AS missing_amount_n,
    COUNT(*) FILTER (
      WHERE invalid_sale_amount
    ) AS invalid_amount_n,
    COUNT(*) FILTER (
      WHERE missing_status
    ) AS missing_status_n,
    COUNT(*) FILTER (
      WHERE invalid_status
    ) AS invalid_status_n,
    COUNT(*) FILTER (
      WHERE invalid_event_kind
    ) AS invalid_kind_n,
    COUNT(*) FILTER (
      WHERE missing_event_time
    ) AS missing_event_time_n
FROM dqnull_flags
WHERE source_snapshot_id='snap-W0-v1';
```

Expected:

```text
raw_unique              = 12
missing_customer_n      = 2
missing_email_n         = 2
missing_amount_n        = 1
invalid_amount_n        = 2
missing_status_n        = 1
invalid_status_n        = 1
invalid_kind_n          = 0
missing_event_time_n    = 0
```

Tổng **2+2+1+2+1+1 = 9 violations**, nhưng **không** có 9 distinct failed events: E004 vi phạm hai rules. Các sự kiện còn lại vi phạm tối đa một rule trong fixture.

### 22.3. Kiểm cờ chắc chắn không NULL

```sql
SELECT COUNT(*) AS unknown_boolean_flags
FROM dqnull_flags
WHERE source_snapshot_id='snap-W0-v1'
  AND (
      missing_customer IS NULL
      OR missing_status IS NULL
      OR invalid_status IS NULL
      OR missing_amount IS NULL
      OR invalid_sale_amount IS NULL
      OR missing_fulfilled_email IS NULL
      OR invalid_event_kind IS NULL
      OR missing_event_time IS NULL
  );
```

Expected **0**. Nếu rule mới thêm operand nullable mà quên guard, test này phát hiện kết quả flag UNKNOWN ngoài ý muốn. Đừng dùng `COALESCE(flag,FALSE)` tràn lan vì có thể che rule không được đánh giá; phải biết vì sao operand NULL.

## 23. SQL: ưu tiên reason, nhưng giữ mọi violations

Khi một event vi phạm nhiều quy tắc, cần hai dạng kết quả:

1. **Primary reason** cho disposition/quarantine routing.
2. **Tập tất cả rule violations** để remediation đúng và số liệu chính xác.

Nếu chỉ lưu primary reason E004=`MISSING_CUSTOMER`, báo cáo “thiếu email” theo primary sẽ đếm **1 thay vì 2**. Cần giữ per-rule flags hoặc bảng `event_id,rule_id` cho tất cả violations.

### 23.1. Primary reason theo thứ tự nghiệp vụ đã duyệt

```sql
CREATE VIEW dqnull_assessed AS
SELECT
    f.*,
    CASE
      WHEN invalid_event_kind
        THEN 'INVALID_EVENT_KIND'
      WHEN missing_event_time
        THEN 'MISSING_EVENT_TIME'
      WHEN missing_status
        THEN 'MISSING_STATUS'
      WHEN invalid_status
        THEN 'INVALID_STATUS'
      WHEN missing_customer
        THEN 'MISSING_CUSTOMER'
      WHEN missing_amount
        THEN 'MISSING_AMOUNT'
      WHEN invalid_sale_amount
        THEN 'INVALID_SALE_AMOUNT'
      WHEN missing_fulfilled_email
        THEN 'MISSING_FULFILLED_EMAIL'
      ELSE NULL
    END AS primary_reason
FROM dqnull_flags f;
```

**Thứ tự ưu tiên là một phiên bản rule/policy**, không phải một truth-table tự nhiên. Fixture dùng `MISSING_CUSTOMER` trước `MISSING_FULFILLED_EMAIL`; một consumer khác có thể yêu cầu khác, nhưng phải được owner duyệt/version để không làm đổi trend âm thầm.

### 23.2. Đếm primary outcomes

```sql
SELECT
    COALESCE(
      primary_reason,'ACCEPTED'
    ) AS outcome,
    COUNT(*) AS unique_events
FROM dqnull_assessed
WHERE source_snapshot_id='snap-W0-v1'
GROUP BY 1
ORDER BY 1;
```

Expected:

```text
ACCEPTED                  4
INVALID_SALE_AMOUNT       2
INVALID_STATUS            1
MISSING_AMOUNT            1
MISSING_CUSTOMER          2
MISSING_FULFILLED_EMAIL   1
MISSING_STATUS            1
```

Tổng = **12**; quarantine events = **8**. Nhóm `MISSING_FULFILLED_EMAIL` primary chỉ có E007 vì E004 còn thiếu customer, nhưng **per-rule** missing email vẫn là 2.

### 23.3. So danh sách accepted

```sql
SELECT event_id
FROM dqnull_assessed
WHERE source_snapshot_id='snap-W0-v1'
  AND primary_reason IS NULL
ORDER BY event_id;
```

Expected **E001, E002, E009, E012**. E001 có email NULL nhưng `SUBMITTED`; không bị quarantine. E009 có khoảng trắng ngoài customer nhưng normalized key còn hợp lệ.

## 24. SQL: ghi decisions một cách rõ ràng và idempotent

```sql
INSERT INTO dqnull_decision (
    source_snapshot_id,tenant_id,source_system,
    event_id,disposition,primary_reason,
    rule_version,decided_at
)
SELECT
    source_snapshot_id,tenant_id,source_system,
    event_id,
    CASE
      WHEN primary_reason IS NULL
        THEN 'ACCEPTED'
      ELSE 'QUARANTINED'
    END AS disposition,
    primary_reason,
    'dq-null-rules-v1',
    TIMESTAMPTZ '2026-12-10T10:18:00Z'
FROM dqnull_assessed
WHERE source_snapshot_id='snap-W0-v1';
```

Trong fixture chỉ chạy insert **một lần**. Nếu production replay, không dùng `ON CONFLICT DO NOTHING` để im lặng giữ decision cũ khi **source/rule version đã đổi**. Phải có **run/revision namespace**, source hash/version và comparison; same run+same evidence có thể idempotent no-op, same run+different evidence phải **REJECT_CONFLICT**.

### 24.1. Confirm decision coverage

```sql
SELECT
    COUNT(*) AS assessed_unique,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPTED'
    ) AS accepted_unique,
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    ) AS quarantined_unique
FROM dqnull_decision
WHERE source_snapshot_id='snap-W0-v1';
```

Expected **12,4,8**. Đếm đủ không thay thế **exact key set comparison**; một row bị thiếu và một row thừa vẫn có thể cho cùng count.

### 24.2. Đối soát raw→decisions theo business key

```sql
WITH raw_keys AS (
  SELECT tenant_id,source_system,event_id
  FROM dqnull_raw_event
  WHERE source_snapshot_id='snap-W0-v1'
),
decision_keys AS (
  SELECT tenant_id,source_system,event_id
  FROM dqnull_decision
  WHERE source_snapshot_id='snap-W0-v1'
),
diff AS (
  SELECT
    CASE
      WHEN r.event_id IS NULL THEN 'DECISION_WITHOUT_RAW'
      WHEN d.event_id IS NULL THEN 'RAW_WITHOUT_DECISION'
      ELSE 'MATCH'
    END AS result
  FROM raw_keys r FULL OUTER JOIN decision_keys d
    ON d.tenant_id=r.tenant_id
   AND d.source_system=r.source_system
   AND d.event_id=r.event_id
)
SELECT result,COUNT(*) AS business_keys
FROM diff
GROUP BY result ORDER BY result;
```

Kỳ vọng chỉ **MATCH=12**; 0 missing/extra. Business key non-null/unique đã được enforce trong bảng fixture; ở raw landing ngoài đời thật cần kiểm identity conflicts trước.

## 25. SQL: source completeness từ manifest, không từ NULL columns

### 25.1. Mẫu số là expected partitions đã verified

```sql
WITH observed AS (
    SELECT
      source_snapshot_id,tenant_id,
      source_system,part_id,
      COUNT(*) AS observed_unique
    FROM dqnull_raw_event
    WHERE source_snapshot_id='snap-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
    GROUP BY
      source_snapshot_id,tenant_id,
      source_system,part_id
)
SELECT
    m.part_id,
    m.expected_unique,
    COALESCE(o.observed_unique,0)
      AS observed_unique,
    m.expected_unique-COALESCE(
      o.observed_unique,0
    ) AS missing_count,
    CASE
      WHEN NOT m.manifest_closed OR NOT m.manifest_verified
        THEN NULL
      ELSE
        COALESCE(o.observed_unique,0)::NUMERIC
        / NULLIF(m.expected_unique,0)
    END AS source_coverage,
    CASE
      WHEN NOT m.manifest_closed OR NOT m.manifest_verified
        THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0
        THEN CASE
          WHEN COALESCE(o.observed_unique,0)=0
            THEN 'EMPTY_VALID_REQUIRES_POLICY'
          ELSE 'UNEXPECTED_SOURCE'
        END
      WHEN COALESCE(o.observed_unique,0)
           <>m.expected_unique
        THEN 'BLOCK_SOURCE_GAP_OR_EXTRA'
      ELSE 'PASS_SOURCE_COUNT'
    END AS coverage_gate
FROM dqnull_manifest m
LEFT JOIN observed o
  ON o.source_snapshot_id=m.source_snapshot_id
 AND o.tenant_id=m.tenant_id
 AND o.source_system=m.source_system
 AND o.part_id=m.part_id
WHERE m.source_snapshot_id='snap-W0-v1'
ORDER BY m.part_id;
```

Expected:

```text
P0 expected=7 observed=6 missing=1
   coverage=0.857142857... BLOCK_SOURCE_GAP_OR_EXTRA
P1 expected=7 observed=6 missing=1
   coverage=0.857142857... BLOCK_SOURCE_GAP_OR_EXTRA
```

Global `12/14≈85,7143%`. Nếu manifest có số lượng nhưng không có key inventory, **“missing=1” là chênh lệch counts**, chưa biết ID. Query `LEFT JOIN` từ manifest bảo toàn partitions expected dù observed=0.

### 25.2. Tìm partition không có trong manifest

```sql
WITH actual_parts AS (
  SELECT DISTINCT
    source_snapshot_id,tenant_id,
    source_system,part_id
  FROM dqnull_raw_event
  WHERE source_snapshot_id='snap-W0-v1'
)
SELECT r.part_id AS unexpected_part
FROM actual_parts r
LEFT JOIN dqnull_manifest m
  ON m.source_snapshot_id=r.source_snapshot_id
 AND m.tenant_id=r.tenant_id
 AND m.source_system=r.source_system
 AND m.part_id=r.part_id
WHERE m.part_id IS NULL;
```

Expected **0 row**. Nếu có extra partition/tenant, không được bỏ qua để giữ coverage đẹp. **Source completeness** và **field completeness** phải được đo song song, không thay nhau.

### 25.3. On-time và eventual completeness khác nhau

Nếu hai events bổ sung tới sau cutoff 10:16Z, có thể source snapshot/version mới eventually complete. Nhưng observation của **as-of 10:16** vẫn thiếu 2; không rewrite historical coverage thành 100% để che SLA breach. Pin `received_at`, manifest version và as-of khi báo cáo.

## 26. SQL: accepted-only facts và đối soát null-safe

### 26.1. Chỉ materialize accepted events

```sql
INSERT INTO dqnull_fact (
    source_snapshot_id,tenant_id,source_system,
    event_id,amount_minor,currency_code,
    publication_revision
)
SELECT
    a.source_snapshot_id,a.tenant_id,
    a.source_system,a.event_id,
    a.amount_minor,'VND',1
FROM dqnull_assessed a
JOIN dqnull_decision d
  ON d.source_snapshot_id=a.source_snapshot_id
 AND d.tenant_id=a.tenant_id
 AND d.source_system=a.source_system
 AND d.event_id=a.event_id
WHERE a.source_snapshot_id='snap-W0-v1'
  AND d.disposition='ACCEPTED';
```

Do acceptance rules bảo đảm amount không NULL và >0 cho SALE, `dqnull_fact.amount_minor NOT NULL` đúng với fixture. Production cần **transaction/outbox, rule version và publication revision**, không chỉ insert một bảng fact rồi coi đã phát hành.

### 26.2. Exact key/value parity bằng FULL OUTER JOIN

```sql
WITH accepted AS (
    SELECT
      a.tenant_id,a.source_system,a.event_id,
      a.amount_minor,'VND'::TEXT AS currency_code
    FROM dqnull_assessed a
    JOIN dqnull_decision d
      ON d.source_snapshot_id=a.source_snapshot_id
     AND d.tenant_id=a.tenant_id
     AND d.source_system=a.source_system
     AND d.event_id=a.event_id
    WHERE a.source_snapshot_id='snap-W0-v1'
      AND d.disposition='ACCEPTED'
),
facts AS (
    SELECT tenant_id,source_system,event_id,
           amount_minor,currency_code
    FROM dqnull_fact
    WHERE source_snapshot_id='snap-W0-v1'
),
diff AS (
    SELECT
      COALESCE(a.event_id,f.event_id) AS event_id,
      CASE
        WHEN a.event_id IS NULL
          THEN 'EXTRA_FACT_KEY'
        WHEN f.event_id IS NULL
          THEN 'MISSING_FACT_KEY'
        WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
          OR a.currency_code IS DISTINCT FROM f.currency_code
          THEN 'VALUE_OR_CURRENCY_MISMATCH'
        ELSE 'MATCH'
      END AS result
    FROM accepted a FULL OUTER JOIN facts f
      ON a.tenant_id=f.tenant_id
     AND a.source_system=f.source_system
     AND a.event_id=f.event_id
)
SELECT result,COUNT(*) AS unique_keys
FROM diff
GROUP BY result
ORDER BY result;
```

Expected **MATCH=4**, không có extra/missing/mismatch. `IS DISTINCT FROM` giúp phát hiện một phía amount/currency NULL mà toán tử `<>` có thể bỏ qua. Nhưng trong accepted scope **source amount NULL đã phải bị chặn từ trước**.

### 26.3. Tổng amount accepted khác tổng amount raw

```sql
SELECT
    COUNT(*) AS fact_events,
    SUM(amount_minor) AS fact_amount_vnd_minor
FROM dqnull_fact
WHERE source_snapshot_id='snap-W0-v1'
  AND currency_code='VND';
```

Kỳ vọng **4 events, 240000 VND** (E001 10000 + E002 20000 + E009 90000 + E012 120000).

**Không coi 240000 là tổng số tiền authoritative của 14 expected source events**. Hai events chưa tới và tám quarantined chưa được chấp nhận, nên total settlement của kỳ **UNKNOWN/BLOCK** nếu consumer yêu cầu full population.

## 27. Thiết kế quality metric với trạng thái đo tách biệt

Một bảng metric không nên chỉ có `percent_missing`. Tối thiểu:

```text
metric_id, metric_version
source_snapshot, tenant, source, partition, window
population/grain
numerator, denominator, unknown_count
source_manifest_ref and verification state
normalization/rule/schema/reference version
as_of and finality
measurement_status
quality_status
evidence_ref and owner
```

Ví dụ:

| Metric | Numerator | Denominator | Trạng thái |
|---|---:|---:|---|
| Source receipt | 12 | 14 | FINAL, **FAIL threshold 100%** |
| Customer present | 10 | 12 | FINAL, 83,333% |
| Amount non-null | 11 | 12 | FINAL, 91,667% |
| Amount positive TRUE | 9 | 12 | FINAL; thêm 2 FALSE/1 UNKNOWN |
| Known valid status | 10 | 12 | FINAL, 83,333% |
| Fulfilled email present | 4 | 6 | FINAL trên applicable; status-dependency issues=2 |
| Decision coverage | 12 | 12 | FINAL, 100% |
| Accepted unique | 4 | 12 | FINAL, 33,333% |
| Usable vs expected | 4 | 14 | FINAL, 28,571% |
| Accepted→fact parity | 4 matching keys | 4 accepted | PASS, **không đồng nghĩa source READY** |

### 27.1. Viết SQL aggregate không che NULL

```sql
WITH counts AS (
  SELECT
    COUNT(*)::NUMERIC AS observed,
    COUNT(*) FILTER (
      WHERE NOT missing_customer
    )::NUMERIC AS customer_present,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
    )::NUMERIC AS fulfilled,
    COUNT(*) FILTER (
      WHERE status_code='FULFILLED'
        AND NOT missing_fulfilled_email
    )::NUMERIC AS fulfilled_email_present
  FROM dqnull_flags
  WHERE source_snapshot_id='snap-W0-v1'
)
SELECT
    customer_present,
    observed,
    customer_present/NULLIF(observed,0)
      AS customer_completeness,
    fulfilled_email_present,
    fulfilled,
    fulfilled_email_present/NULLIF(fulfilled,0)
      AS conditional_email_completeness
FROM counts;
```

Expected `10/12` và `4/6`. Nếu `fulfilled=0`, conditional ratio NULL nghĩa là **NO_APPLICABLE_POPULATION** theo policy, **không** tự suy đạt 100% và cũng không gán FAIL. Phải ghi metric status riêng.

### 27.2. Chỉ số “missing” cần phân tầng lý do

Một bảng tổng hợp nên tách:

```text
SOURCE_EVENT_NOT_RECEIVED = 2 expected counts
FIELD_SQL_NULL_CUSTOMER   = 1 observed event
FIELD_BLANK_CUSTOMER      = 1 observed event
FIELD_SQL_NULL_AMOUNT     = 1 observed event
FIELD_BLANK_EMAIL_IF_REQ  = 1 observed event
FIELD_NULL_EMAIL_IF_REQ   = 1 observed event
DEPENDENCY_NULL_STATUS    = 1 observed event
DEPENDENCY_INVALID_STATUS = 1 observed event
```

Không cộng tùy tiện các counts thành “9 unique events mất dữ liệu” vì có **overlap trên E004**, và hai source-missing events không thuộc observed set.

## 28. Tại sao không được thay UNKNOWN bằng PASS hoặc FAIL tùy tiện?

Ở tầng **truth-table**, giữ UNKNOWN là cần thiết. Ở tầng **business decision**, ánh xạ phụ thuộc tính bắt buộc:

| Tình huống | Truth/measurement | Business action |
|---|---|---|
| Required amount là NULL | `amount>0 = UNKNOWN` | **MISSING_AMOUNT → QUARANTINE/BLOCK** |
| Optional email là NULL, status SUBMITTED | Email presence FALSE | **ACCEPT** nếu rules khác PASS |
| Required email là NULL, status FULFILLED | Presence FALSE | **MISSING_FULFILLED_EMAIL** |
| Status là NULL | `status='FULFILLED' = UNKNOWN` | **MISSING_STATUS**; không suy optional |
| Ref lookup chưa có snapshot | Match count chưa đo | **UNKNOWN_REFERENCE_EVIDENCE**; không PASS |
| Manifest expected chưa xác minh | Denominator UNKNOWN | **UNKNOWN_SOURCE_COMPLETENESS** |
| Collector không chạy | Missing observation | **MISSING_MEASUREMENT** |
| Rule error/timeout | No trusted decision | **UNKNOWN_EXECUTION**; chặn nếu hard gate |
| Approved correction imputes value | Derived not authoritative | Giữ provenance và require approval |

**Đừng viết `COALESCE(condition,TRUE)` để “đỡ lỗi”** nếu condition là hard gate; có thể biến UNKNOWN thành PASS. Cũng không nên đánh FALSE tràn lan mà không ghi reason, vì remediation có thể cần phân biệt `MISSING` với `INVALID`.

### 28.1. Rule engine cần tổng hợp đa trạng thái

Một mô hình:

```text
rule_result:
  PASS
  FAIL
  UNKNOWN
  NOT_APPLICABLE
  NOT_RUN
  ERROR

row_decision:
  ACCEPTED
  QUARANTINED
  PENDING
  BLOCKED

measurement_status:
  FINAL
  PROVISIONAL
  UNKNOWN
  MISSING_MEASUREMENT
```

Cùng một event có email rule `NOT_APPLICABLE` vì status SUBMITTED, nhưng amount/customer rules `PASS`, nên ACCEPTED. Nếu status NULL, dependency rule `FAIL` và email applicability chưa xác định; không gộp vào NOT_APPLICABLE như đã biết chắc.

## 29. Java 17+: mô phỏng ba giá trị và rules giống SQL

Java dùng kiểu boolean nhị phân thông thường và `null` object, nên **không tự có SQL 3VL**. Khi đưa business rules sang Java service, cần định nghĩa rõ lớp truth-value và tránh `NullPointerException` hoặc diễn giải `null` là false không có căn cứ.

Đoạn code sau **chạy độc lập với JDK 17**, mô phỏng đúng 12 events và assert:

- `amount>0`: **9 TRUE, 2 FALSE, 1 UNKNOWN**;
- `NOT UNKNOWN = UNKNOWN`;
- Missing customer: **2**;
- FULFILLED: **6**, missing required email: **2**;
- Total rule violations: **9 trên 8 quarantined events**;
- Accepted **E001/E002/E009/E012**, accepted total **240000 VND**;
- Source expected 14, observed 12 → gap 2.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class NullThreeValuedQuality {
    enum Truth {
        TRUE, FALSE, UNKNOWN;

        Truth not() {
            return switch (this) {
                case TRUE -> FALSE;
                case FALSE -> TRUE;
                case UNKNOWN -> UNKNOWN;
            };
        }

        Truth and(Truth other) {
            if (this == FALSE || other == FALSE)
                return FALSE;
            if (this == UNKNOWN || other == UNKNOWN)
                return UNKNOWN;
            return TRUE;
        }

        Truth or(Truth other) {
            if (this == TRUE || other == TRUE)
                return TRUE;
            if (this == UNKNOWN || other == UNKNOWN)
                return UNKNOWN;
            return FALSE;
        }
    }

    record Raw(
        String eventId,
        String partition,
        String status,
        String customerId,
        String contactEmail,
        Long amountMinor
    ) {}

    record Result(
        String eventId,
        String disposition,
        String primaryReason,
        List<String> allViolations
    ) {}

    static String normalize(String value) {
        if (value == null) return null;
        String trimmed = value.strip();
        return trimmed.isEmpty() ? null : trimmed;
    }

    static Truth saleAmountPositive(Long amount) {
        if (amount == null) return Truth.UNKNOWN;
        return amount > 0
            ? Truth.TRUE : Truth.FALSE;
    }

    static Result evaluate(Raw r) {
        List<String> reasons = new ArrayList<>();

        // Status is a mandatory dependency.
        if (r.status() == null) {
            reasons.add("MISSING_STATUS");
        } else if (!Set.of(
            "SUBMITTED", "FULFILLED"
        ).contains(r.status())) {
            reasons.add("INVALID_STATUS");
        }

        if (normalize(r.customerId()) == null)
            reasons.add("MISSING_CUSTOMER");

        if (r.amountMinor() == null) {
            reasons.add("MISSING_AMOUNT");
        } else if (r.amountMinor() <= 0) {
            reasons.add("INVALID_SALE_AMOUNT");
        }

        if ("FULFILLED".equals(r.status())
                && normalize(r.contactEmail()) == null) {
            reasons.add("MISSING_FULFILLED_EMAIL");
        }

        String primary = reasons.isEmpty()
            ? null : reasons.get(0);
        String disposition = reasons.isEmpty()
            ? "ACCEPTED" : "QUARANTINED";

        return new Result(
            r.eventId(), disposition, primary,
            List.copyOf(reasons)
        );
    }

    static void must(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Raw> raw = List.of(
            new Raw("E001","P0","SUBMITTED",
                "C001",null,10000L),
            new Raw("E002","P0","FULFILLED",
                "C002","a@example.test",20000L),
            new Raw("E003","P0","FULFILLED",
                null,"b@example.test",30000L),
            new Raw("E004","P0","FULFILLED",
                "   ",null,40000L),
            new Raw("E005","P0","SUBMITTED",
                "C005",null,null),
            new Raw("E006","P0","SUBMITTED",
                "C006",null,0L),
            new Raw("E007","P1","FULFILLED",
                "C007","   ",70000L),
            new Raw("E008","P1","FULFILLED",
                "C008","c@example.test",-500L),
            new Raw("E009","P1","SUBMITTED",
                " C009 ",null,90000L),
            new Raw("E010","P1",null,
                "C010",null,100000L),
            new Raw("E011","P1","CANCELLED",
                "C011",null,110000L),
            new Raw("E012","P1","FULFILLED",
                "C012","d@example.test",120000L)
        );

        int expectedSourceUnique = 14;
        must(raw.size() == 12, "12 observed events");
        must(expectedSourceUnique - raw.size() == 2,
            "2 source events missing by manifest count");

        Truth unknown = saleAmountPositive(null);
        must(unknown == Truth.UNKNOWN,
            "SQL NULL comparison is UNKNOWN");
        must(unknown.not() == Truth.UNKNOWN,
            "NOT UNKNOWN = UNKNOWN");
        must(Truth.FALSE.and(Truth.UNKNOWN)
            == Truth.FALSE, "FALSE AND UNKNOWN");
        must(Truth.TRUE.and(Truth.UNKNOWN)
            == Truth.UNKNOWN, "TRUE AND UNKNOWN");
        must(Truth.TRUE.or(Truth.UNKNOWN)
            == Truth.TRUE, "TRUE OR UNKNOWN");
        must(Truth.FALSE.or(Truth.UNKNOWN)
            == Truth.UNKNOWN, "FALSE OR UNKNOWN");

        long positiveTrue = raw.stream().filter(
            r -> saleAmountPositive(r.amountMinor())
                == Truth.TRUE
        ).count();
        long positiveFalse = raw.stream().filter(
            r -> saleAmountPositive(r.amountMinor())
                == Truth.FALSE
        ).count();
        long positiveUnknown = raw.stream().filter(
            r -> saleAmountPositive(r.amountMinor())
                == Truth.UNKNOWN
        ).count();

        must(positiveTrue == 9,
            "9 positive amount TRUE");
        must(positiveFalse == 2,
            "2 nonpositive amount FALSE");
        must(positiveUnknown == 1,
            "1 missing amount UNKNOWN");

        long customerMissing = raw.stream().filter(
            r -> normalize(r.customerId()) == null
        ).count();
        long fulfilled = raw.stream().filter(
            r -> "FULFILLED".equals(r.status())
        ).count();
        long requiredEmailMissing = raw.stream().filter(
            r -> "FULFILLED".equals(r.status())
              && normalize(r.contactEmail()) == null
        ).count();

        must(customerMissing == 2,
            "two missing normalized customers");
        must(fulfilled == 6,
            "six fulfilled events");
        must(requiredEmailMissing == 2,
            "two required emails missing");

        List<Result> results = raw.stream()
            .map(NullThreeValuedQuality::evaluate)
            .toList();

        long accepted = results.stream().filter(
            r -> r.disposition().equals("ACCEPTED")
        ).count();
        long quarantined = results.stream().filter(
            r -> r.disposition().equals("QUARANTINED")
        ).count();
        long violations = results.stream()
            .mapToLong(r -> r.allViolations().size())
            .sum();

        must(accepted == 4, "four accepted events");
        must(quarantined == 8,
            "eight quarantined events");
        must(violations == 9,
            "nine rule violation occurrences");

        Map<String,Raw> rawById = raw.stream()
            .collect(Collectors.toMap(
                Raw::eventId, r -> r
            ));

        BigDecimal acceptedAmount = BigDecimal.ZERO;
        List<String> acceptedIds = new ArrayList<>();
        for (Result result : results) {
            if (result.disposition().equals("ACCEPTED")) {
                Raw r = rawById.get(result.eventId());
                acceptedIds.add(result.eventId());
                acceptedAmount = acceptedAmount.add(
                    BigDecimal.valueOf(r.amountMinor())
                );
            }
        }

        must(acceptedIds.equals(
            List.of("E001","E002","E009","E012")
        ), "accepted identities match SQL");
        must(acceptedAmount.compareTo(
            new BigDecimal("240000")
        ) == 0, "accepted amount = 240000 VND");

        Map<String,Long> primaryCounts =
            results.stream().filter(
                r -> r.primaryReason() != null
            ).collect(Collectors.groupingBy(
                Result::primaryReason,
                TreeMap::new,
                Collectors.counting()
            ));
        must(
            Objects.equals(
                primaryCounts.get("MISSING_CUSTOMER"),2L
            ), "2 primary missing customers"
        );
        must(
            Objects.equals(
                primaryCounts.get("INVALID_SALE_AMOUNT"),2L
            ), "2 primary invalid amounts"
        );
        must(
            Objects.equals(
                primaryCounts.get("MISSING_FULFILLED_EMAIL"),1L
            ), "1 primary email reason; two actual violations"
        );

        System.out.println(
            "Truth amount>0: TRUE="+positiveTrue+
            " FALSE="+positiveFalse+
            " UNKNOWN="+positiveUnknown
        );
        System.out.println(
            "Observed="+raw.size()+
            " Accepted="+accepted+
            " Quarantined="+quarantined+
            " Violations="+violations
        );
        System.out.println(
            "Accepted IDs="+acceptedIds+
            " Amount VND="+acceptedAmount
        );
        System.out.println(
            "PASS: NULL truth, requiredness, "
            + "conditional rules and exact counts"
        );
    }
}
```

### 29.1. Vì sao mô phỏng phải có kiểu Truth riêng?

Với một `Long amount` nullable, biểu thức Java `amount > 0` có thể gây lỗi do **auto-unboxing null**. Mã dùng `Truth.UNKNOWN` để giữ semantics của SQL và quyết định `MISSING_AMOUNT` riêng. Trong hệ thống production, có thể sử dụng kiểu kết quả phong phú hơn:

```text
ValidationResult:
  rule_id
  outcome: PASS | FAIL | UNKNOWN | NOT_APPLICABLE
  reason_code
  source_snapshot
  normalized_value_ref
  rule_version
  evidence_ref
```

Không dùng `Optional.empty()` một cách thiếu phân biệt cho **JSON key absent**, **JSON literal null**, **explicit blank** và **collector not run** nếu những khác biệt ấy ảnh hưởng source contract.

### 29.2. Giới hạn của Java fixture

- Java `String.strip()` và PostgreSQL `BTRIM()` không nhất thiết đồng nhất cho mọi Unicode. Fixture chỉ dùng ASCII spaces, nên kết quả trùng; production phải pin normalization spec và test chéo.
- Java code coi tất cả events là **SALE**, giống fixture SQL. REFUND/ADJUSTMENT cần rule set khác.
- E010 status NULL và E011 status invalid đều không được tự gán email optional; mã ghi lỗi dependency và quarantine.
- Code giữ một `primaryReason` nhưng có `allViolations`. Production cần bảng event–rule violations và source evidence.
- Java không kết nối database, không kiểm source raw hashes/retries, không phát real fact/publication, không chạy transaction/replay.
- Money dùng `Long` integer minor units trong mô hình; production cần kiểm overflow, currency/scale và có thể dùng `BigDecimal/BigInteger`.
- Code mô phỏng `expected=14` như con số từ verified manifest; không chứng minh manifest authoritative.

## 30. Các trường hợp bẫy ngoài NULL đơn giản

### 30.1. NULL trong khóa ghép

Nếu `(tenant_id,source_system,event_id)` là business key, một `event_id=NULL` khiến cả khóa **không thể dùng làm identity authoritative**. Không gán chung `'UNKNOWN'` cho tất cả. Landing attempts phải giữ ID vận chuyển riêng và quarantine; quyết định uniqueness chỉ chạy sau khi khóa đủ.

### 30.2. NULL trong phép cộng

```sql
SELECT
    10 + NULL::INTEGER AS unknown_sum,
    COALESCE(10 + NULL::INTEGER,0)
      AS imputed_zero;
```

Biểu thức đầu NULL, biểu thức sau 0 nhưng **0 là giá trị tự điền**, không phải kết quả tính toán đã xác minh. Với amount, điều này có thể làm sai reconciliation nghiêm trọng.

### 30.3. NULL trong phép nối chuỗi

```sql
SELECT
  'C-' || NULL::TEXT AS null_concat,
  CONCAT('C-',NULL::TEXT) AS concat_function;
```

Trong PostgreSQL, toán tử `||` trả NULL nếu operand NULL; hàm `CONCAT` có cách xử lý đối số NULL khác. Đừng tạo business key bằng cách nối các nullable fields mà không kiểm từng thành phần: hai bản ghi có thể bị gán cùng một key bị thiếu thông tin.

### 30.4. NULL trong phép chia và zero denominator

`numerator / NULLIF(denominator,0)` tránh lỗi chia cho 0, nhưng kết quả NULL phải đi cùng **measurement status**, không được tự điền 0% hay 100%.

### 30.5. NULL trong ngày giờ

`event_at=NULL` không đồng nghĩa event quá trễ. Không thể tính freshness/latency nếu thiếu event time; cần reason `MISSING_EVENT_TIME`. Nếu event time đúng nhưng `received_at` trễ, đó là timeliness, không phải field missing.

### 30.6. NULL và NaN là hai vấn đề khác

Với floating-point data, `NaN` không phải SQL NULL; cách so sánh/sắp xếp NaN phụ thuộc database. Đối với số tiền, dùng kiểu numeric có scale/precision đã duyệt và rule xác nhận domain; không dùng `IS NULL` để thay toàn bộ validation số học.

### 30.7. Sentinel từ upstream

Nguồn có thể gửi `customer_id='N/A'`, `'UNKNOWN'`, `'-'` hoặc số `-1`. Những giá trị này **không phải SQL NULL**; cần source-specific canonical mapping có version, ghi raw value và cảnh báo nếu sentinel xuất hiện ngoài contract. Một sentinel có thể là giá trị hợp lệ ở domain khác.

### 30.8. NULL do JOIN khác với NULL vốn có trong nguồn

Sau `LEFT JOIN`, field reference NULL có thể xuất hiện vì **không match**, hoặc vì row reference match nhưng field reference nullable. Muốn phân biệt, dùng **non-null reference PK**:

```sql
CASE
  WHEN ref.reference_id IS NULL THEN 'REFERENCE_MISSING'
  WHEN ref.business_field IS NULL THEN 'REFERENCE_FIELD_MISSING'
  ELSE 'REFERENCE_PRESENT'
END
```

Không chỉ kiểm `ref.business_field IS NULL` rồi gán mọi trường hợp thành cùng một root cause.

## 31. Hiệu năng, tính an toàn và cách triển khai thực tế

### 31.1. Fuse những kiểm tra cùng population

Thay vì 12 `SELECT COUNT(*)` riêng trên cùng snapshot, có thể dùng một aggregate với nhiều `COUNT(*) FILTER (...)`. Nhưng cần:

- Đủ cột cho mỗi rule, không dùng projected field đã bị impute che missing.
- Business identity đúng, không đếm delivery retries như unique source events.
- Không gộp source-manifest completeness vào field completeness của observed.
- Không gộp rule **trong trạng thái UNKNOWN** thành PASS.
- Lưu riêng metric versions, denominators và evidence.

### 31.2. Biểu thức normalization có thể được materialize

Nếu nhiều rules dùng `NULLIF(BTRIM(customer_id),'')`, có thể tạo normalized staging có version và lineage. Nhưng không overwrite raw; khi normalization policy đổi cần **re-evaluation/replay theo phiên bản**. Một expression index/partial index có thể giúp tìm blank, nhưng có chi phí ghi và không thay việc kiểm exact completeness theo source.

### 31.3. EXPLAIN chỉ đo kế hoạch, không chứng minh chất lượng

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS
)
SELECT
    COUNT(*) FILTER (
      WHERE customer_norm IS NULL
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE missing_fulfilled_email
    ) AS missing_required_email
FROM dqnull_flags
WHERE source_snapshot_id='snap-W0-v1';
```

`EXPLAIN ANALYZE` **thực thi query**; dùng SELECT an toàn trong sandbox. Trên production, benchmark có thể gây tải; phải có phép đo và quyền phù hợp. `BUFFERS` báo cache/read blocks, **không tự chứng minh source manifest hoặc rule semantics đúng**.

### 31.4. Exact critical rules không được thay bằng sampling

Một sample 1% có thể không gặp E005 dù amount NULL là hard failure. Sampling phù hợp với profiling xu hướng nếu owner cho phép, **không** thay kiểm source completeness, identity, amount accuracy, privacy và accepted→fact parity của consumer critical.

### 31.5. Monitoring phải phát hiện “không có measurement”

Nếu quality collector không chạy, một bảng metrics rỗng **không** nghĩa `0 NULL fields`. Cần biết expected evaluation schedule và ghi `MISSING_MEASUREMENT`, gửi alert tới owner. Không dùng `COALESCE(COUNT(failed),0)` trên bảng results rỗng để tuyên bố tất cả PASS khi chưa có run evidence.

## 32. Chuyển từ rule SQL sang quyết định dùng dữ liệu

Một pipeline có thể báo:

```text
SOURCE / receipt:
  verified manifest = 14
  observed unique   = 12
  missing by count  = 2
  source readiness  = BLOCK_FULL_COVERAGE

OBSERVED FIELD QUALITY:
  customer missing  = 2/12
  amount NULL       = 1/12
  amount nonpositive= 2/12
  status missing    = 1/12
  status invalid    = 1/12
  FULFILLED email missing = 2/6
  unique failed events = 8/12

DECISION:
  accepted          = 4
  quarantined       = 8
  violations        = 9
  accepted→fact diff= 0 keys/amount/currency

CONSUMER:
  Finance requiring full verified source
  and zero critical unresolved errors = BLOCK
  Any preview must be separately authorized,
  accepted-only, versioned and time-limited
```

**Một stage accepted→fact parity PASS không có nghĩa toàn nguồn đạt 100%.** Cần contract riêng cho từng consumer, Data Owner/Consumer Owner approvals và hard security/accuracy gates. Không cho preview nếu accepted projection còn mismatch, dù tỷ lệ null của toàn bảng trông nhỏ.

### 32.1. Chuyển lỗi thành công việc sửa đúng nơi

| Reason | Owner cần điều tra | Bằng chứng |
|---|---|---|
| SOURCE_MISSING_COUNT=2 | Source Producer/ingestion owner | Manifest vs observed keys/partition |
| MISSING_CUSTOMER | Source/Business Steward | Raw NULL/blank, source field semantics |
| MISSING_AMOUNT | Source Owner | Raw payload/version |
| INVALID_SALE_AMOUNT | Source Owner + domain owner | Signed amount, event kind |
| MISSING_FULFILLED_EMAIL | Source Producer + business owner | Status, email normalization |
| MISSING_STATUS/INVALID_STATUS | Source Producer | Enum/schema contract/version |
| FACT_KEY_VALUE_MISMATCH | Custodian/data product owner | Raw accepted vs fact multiset |
| UNKNOWN_RULE_EXECUTION | Platform/on-call | Job/run evidence |

Không xóa raw NULL hoặc thay 0 tùy ý để “đóng issue”. Sửa nguồn authoritative, quản lý correction version, chạy lại rule và fact, rồi xác nhận consumer revision/ACK.

## 33. Bộ kiểm thử SQL NULL và chất lượng

| ID | Điều kiện | Kỳ vọng |
|---|---|---|
| N01 | `NULL=5` | UNKNOWN |
| N02 | `NULL=NULL` | UNKNOWN |
| N03 | `NULL<>NULL` | UNKNOWN |
| N04 | `NULL IS NULL` | TRUE |
| N05 | `NULL IS NOT NULL` | FALSE |
| N06 | `NOT UNKNOWN` | UNKNOWN |
| N07 | `FALSE AND UNKNOWN` | FALSE |
| N08 | `TRUE AND UNKNOWN` | UNKNOWN |
| N09 | `TRUE OR UNKNOWN` | TRUE |
| N10 | `FALSE OR UNKNOWN` | UNKNOWN |
| N11 | `WHERE amount<=0` trên fixture | E006,E008; E005 bị bỏ |
| N12 | `amount IS NULL OR amount<=0` | E005,E006,E008 |
| N13 | `= NULL` để tìm missing | Không tìm đúng NULL |
| N14 | `IS DISTINCT FROM` với 5/NULL | TRUE |
| N15 | `IS NOT DISTINCT FROM` với NULL/NULL | TRUE |
| N16 | `x NOT IN (10,NULL)` khi x=20 | UNKNOWN |
| N17 | Anti-join `NOT EXISTS` | Không dính null in projection |
| N18 | LEFT JOIN đặt right filter trong WHERE | Có thể làm mất unmatched rows |
| N19 | `CHECK(amount>0)` với NULL | Chấp nhận (UNKNOWN) |
| N20 | `CHECK(amount IS NOT NULL AND amount>0)` | Chặn NULL |
| N21 | `COUNT(*)` trên 12 raw events | 12 |
| N22 | `COUNT(customer_id)` | 11 |
| N23 | `COUNT(NULLIF(BTRIM(customer_id),''))` | 10 |
| N24 | customer SQL NULL/blank | 1/1 |
| N25 | email raw nonnull/nonblank | 5/4 |
| N26 | status known valid | 10/12 |
| N27 | status NULL/invalid | 1/1 |
| N28 | fulfilled count | 6 |
| N29 | fulfilled email present/missing | 4/2 |
| N30 | amount>0 TRUE/FALSE/UNKNOWN | 9/2/1 |
| N31 | `BOOL_AND` với TRUE và NULL | Có thể TRUE, bỏ NULL |
| N32 | `COALESCE(BOOL_AND(...),FALSE)` | Không sửa việc bỏ NULL |
| N33 | source expected14/raw12 | Coverage 85,7143% |
| N34 | manifest P0/P1 expected7, raw6 | Gap1 mỗi partition |
| N35 | manifest chưa verified | UNKNOWN, không PASS |
| N36 | expected=0/raw=0 verified | EMPTY_VALID theo policy |
| N37 | expected>0/raw=0 | BLOCK_SOURCE_MISSING |
| N38 | raw status FULFILLED/email blank | Missing required email |
| N39 | raw status SUBMITTED/email NULL | Optional, không lỗi |
| N40 | status NULL/email NULL | MISSING_STATUS, không suy optional |
| N41 | status CANCELLED ngoài enum | INVALID_STATUS |
| N42 | E004 lỗi customer+email | 2 violations, 1 failed event |
| N43 | Total violations | 9 |
| N44 | Unique quarantined | 8 |
| N45 | Accepted IDs | E001,E002,E009,E012 |
| N46 | Accepted total amount | 240000 VND |
| N47 | Accepted→fact key/value diff | 0 |
| N48 | Accepted count=4 nhưng fact thay key | FULL OUTER diff FAIL |
| N49 | Accepted amount NULL cả source/fact | Requiredness FAIL dù null-safe compare “equal” |
| N50 | JSON key absent | `?` FALSE; `->>` SQL NULL |
| N51 | JSON literal null | `?` TRUE; `->>` SQL NULL |
| N52 | JSON literal string `"null"` | Text string, không SQL NULL |
| N53 | String `''` PostgreSQL | Không tự là SQL NULL |
| N54 | String `'   '` qua trim+NULLIF | Semantic missing |
| N55 | Literal status NULL trong GROUP BY | Một null group |
| N56 | Default PostgreSQL UNIQUE nhiều NULL | Có thể chấp nhận |
| N57 | `UNIQUE NULLS NOT DISTINCT` | NULLs được coi cùng để giới hạn uniqueness |
| N58 | Source event identity NULL trong landing | Preserve raw delivery evidence, không tự drop |
| N59 | Collector không chạy | MISSING_MEASUREMENT |
| N60 | Rule version đổi nhưng reuse decision cũ | Reject/cache invalidate |
| N61 | Late source events sau cutoff | Giữ on-time breach, đánh eventual mới |
| N62 | Field normalization Java/SQL lệch Unicode | Compatibility test FAIL |
| N63 | Customer reference row absent | Distinguish from raw missing customer |
| N64 | Reference field NULL nhưng ref row tồn tại | Distinguish from no join match |
| N65 | Critical amount missing nhưng aggregate sum có vẻ đúng | BLOCK hard gate |
| N66 | Two missing source events bị bịa IDs | Invalid evidence |
| N67 | E010 status NULL và email NULL | Lỗi status độc lập, email applicability unknown |
| N68 | Accepted→fact totals trùng nhưng keys khác | Reject count/sum-only parity |
| N69 | Empty input `SUM` | SQL NULL, không phải source total verified zero |
| N70 | Technical query runs successfully but data invalid | Execution PASS, consumer BLOCK |

Các test **N01–N20** là logic SQL, **N21–N32** là aggregate, **N33–N49** là quality contract/reconciliation, **N50–N70** là JSON, lifecycle, portability và các edge cases. Chạy SQL thực trên fixture và so **business-key-level expected outputs**, không chỉ xem query không báo lỗi.

## 34. Bài thực hành có lời giải

### 34.1. Bài tập A — `= NULL` hay `IS NULL`?

Viết câu SQL đếm customer ID thực sự là SQL NULL trong fixture.

**Đáp án A:**

```sql
SELECT COUNT(*) AS missing_sql_null
FROM dqnull_raw_event
WHERE source_snapshot_id='snap-W0-v1'
  AND customer_id IS NULL;
```

Expected **1** (E003). `WHERE customer_id=NULL` không trả E003 vì predicate UNKNOWN.

### 34.2. Bài tập B — Tính kết quả NOT UNKNOWN

`amount_minor=NULL`. Giá trị của `amount_minor>0` và `NOT(amount_minor>0)` là gì?

**Đáp án B:** Cả hai là **UNKNOWN**. `WHERE NOT (amount_minor>0)` **không chọn** event thiếu amount. Muốn tìm lỗi required amount phải kiểm `amount_minor IS NULL OR amount_minor<=0` cho SALE.

### 34.3. Bài tập C — Đọc bảng AND/OR

Đánh giá `FALSE AND UNKNOWN`, `TRUE AND UNKNOWN`, `FALSE OR UNKNOWN`, `TRUE OR UNKNOWN`.

**Đáp án C:** Lần lượt **FALSE, UNKNOWN, UNKNOWN, TRUE**. Các kết quả không được rút gọn UNKNOWN thành FALSE một cách tùy tiện.

### 34.4. Bài tập D — Phát hiện blank customer

Có 12 events; một customer NULL, một customer `'   '`. `COUNT(customer_id)` là bao nhiêu, semantic present bao nhiêu?

**Đáp án D:** `COUNT(customer_id)=11`, `COUNT(NULLIF(BTRIM(customer_id),''))=10`; semantic missing **2/12**, completeness **10/12=83,3333%**. Không coi whitespace-only là customer hợp lệ.

### 34.5. Bài tập E — Email optional và conditional

E001 status SUBMITTED, email NULL. E004 FULFILLED/email NULL. E007 FULFILLED/email blank.

**Đáp án E:** E001 **không lỗi email** vì optional; E004/E007 **MISSING_FULFILLED_EMAIL**. Trong toàn fixture, 6 FULFILLED, 4 email nonblank → **4/6=66,6667%** conditional completeness. E010 status NULL cần lỗi dependency riêng, không tự coi optional.

### 34.6. Bài tập F — Status NULL và câu WHERE

Query `WHERE status_code <> 'FULFILLED'` có chọn E010 status NULL không?

**Đáp án F:** **Không**, vì `NULL<>'FULFILLED'` là UNKNOWN. Nếu muốn phát hiện status missing dùng `status_code IS NULL`. `IS DISTINCT FROM 'FULFILLED'` sẽ trả TRUE với NULL nhưng **không nên dùng nó để hợp thức hóa trạng thái chưa biết**.

### 34.7. Bài tập G — Sai lầm NOT IN

`x=20`, subquery trả tập `(10,NULL)`. `x NOT IN (...)` là gì? Cách viết anti join an toàn?

**Đáp án G:** UNKNOWN, `WHERE` sẽ loại x=20. Dùng `NOT EXISTS` với điều kiện match trên business key đã kiểm non-null, hoặc lọc và chứng minh null-free ở phía subquery nếu vẫn dùng `NOT IN`.

### 34.8. Bài tập H — CHECK nullable

Một bảng có `CHECK(amount_minor>0)` mà không có `NOT NULL`. Insert amount NULL có bị từ chối không?

**Đáp án H:** Không; `CHECK` chấp nhận UNKNOWN. Với amount required, dùng `NOT NULL` và `CHECK(amount_minor>0)` ở accepted/fact stage. Raw stage nên giữ NULL và quarantine kèm reason.

### 34.9. Bài tập I — Đếm TRUE/FALSE/UNKNOWN của amount

Fixture có 12 amount, E005 NULL, E006=0, E008=-500, còn lại dương.

**Đáp án I:** `(amount>0)` TRUE=9, FALSE=2, UNKNOWN=1. Nếu chỉ đếm `WHERE amount<=0` sẽ thấy **2**, bỏ sót **1 missing amount**. Total assessed categories **9+2+1=12**.

### 34.10. Bài tập J — COALESCE che lỗi

Người vận hành tạo `clean_amount=COALESCE(amount_minor,0)` rồi tính số lần amount bị thiếu trên clean data.

**Đáp án J:** Missing amount E005 đã bị ẩn thành 0, nên không đo được requiredness đúng từ clean data. Cần giữ `raw_amount_minor` và cờ `was_imputed`; tính missingness **trước** imputation, dùng rule/policy version.

### 34.11. Bài tập K — Raw/source missing khác field missing

Verified source manifest expected 14 events; observed raw 12. Trong 12 events, có hai customer semantic missing.

**Đáp án K:** Source gap **14−12=2 events theo count**. Field missing customer **2 trong 12 observed events**. Hai loại lỗi **không đồng nhất**, không cộng thành “4 customer missing” vì nội dung của hai events chưa tới chưa biết.

### 34.12. Bài tập L — COUNT(DISTINCT) với NULL

Dữ liệu `(NULL,NULL,'A','A','B')`. `COUNT(*)`, `COUNT(value)` và `COUNT(DISTINCT value)`?

**Đáp án L:** **5, 3, 2**. `COUNT(value)` bỏ 2 NULL; `COUNT(DISTINCT)` đếm hai giá trị khác NULL là A/B. Không dùng distinct count để tuyên bố NULL keys hợp lệ.

### 34.13. Bài tập M — JSON absent và explicit null

Với `{}` và `{"customer_id":null}`, `payload->>'customer_id'` đều trả gì? Làm sao phân biệt?

**Đáp án M:** Cả hai thường trả **SQL NULL** khi dùng `->>`. Dùng `payload ? 'customer_id'` để biết key có tồn tại; có key và JSON `null` thì `JSONB_TYPEOF(payload->'customer_id')='null'`. Lưu raw evidence nếu cần phân loại root cause.

### 34.14. Bài tập N — Quarantine 8 events nhưng 9 violations

E004 vi phạm customer missing **và** fulfilled email missing; bảy events khác mỗi event một violation.

**Đáp án N:** Distinct failed events **8**, occurrences **9**. Dùng `COUNT(DISTINCT event_id)` cho tỷ lệ event lỗi; dùng bảng event–rule để báo số violations. `primary_reason` có thể chỉ đếm 8, không được dùng thay thống kê đầy đủ từng rule.

### 34.15. Bài tập O — Accepted set và amount

Xác định accepted IDs và tổng tiền VND khi chỉ cho phép status SUBMITTED/FULFILLED, customer nonblank, amount>0, email required nếu FULFILLED.

**Đáp án O:** Accepted: **E001,E002,E009,E012**. Tổng **10000+20000+90000+120000=240000 VND**. E009 hợp lệ sau trim. E004 bị quarantine dù amount dương; E005 thiếu amount; E010 thiếu status.

### 34.16. Bài tập P — COUNT facts bằng COUNT accepted nhưng key sai

Accepted có `E001,E002,E009,E012`; fact lại có `E001,E002,E008,E012`, cùng bốn rows.

**Đáp án P:** `COUNT` bằng nhưng **E009 missing fact** và **E008 extra fact**. `FULL OUTER JOIN` theo business key phát hiện mismatch; E008 còn là event amount không hợp lệ. Finance/consumer hard gate phải **BLOCK**.

### 34.17. Bài tập Q — NULL-safe equality không đủ cho requiredness

Source amount NULL; fact amount cũng NULL. `source_amount IS NOT DISTINCT FROM fact_amount` là TRUE. Có thể coi amount hợp lệ không?

**Đáp án Q:** **Không**. Hai NULL bằng nhau theo so sánh null-safe, nhưng amount required vẫn thiếu. Dùng `source_amount IS NULL`/`fact_amount IS NULL` và business rule riêng trước parity.

### 34.18. Bài tập R — BOOL_AND sai kỳ vọng

Một nhóm có amounts 10, 20 và NULL; query `BOOL_AND(amount>0)` trả gì trong PostgreSQL?

**Đáp án R:** Có thể trả **TRUE** vì aggregate bỏ qua NULL predicate. `COALESCE(BOOL_AND(...),FALSE)` bên ngoài không sửa tình huống này. Dùng `BOOL_AND(COALESCE(amount>0,FALSE))` nếu NULL phải fail, hoặc đếm TRUE/FALSE/UNKNOWN tường minh.

### 34.19. Bài tập S — Điều khoản consumer

Raw→decisions 12/12, accepted→fact 4/4 với key/value parity 0; nguồn expected 14. Finance yêu cầu source full và zero critical unresolved errors.

**Đáp án S:** **Finance BLOCK**. Decision coverage 100% và fact parity PASS chỉ có nghĩa những rows đã nhận và accepted được xử lý đúng. Còn source gap2 và tám quarantined events; không được phát full settlement.

### 34.20. Bài tập T — Kiểm thử NULL, blank và thời điểm

Một collector chạy đúng giờ nhưng không ghi metric customer completeness vì source manifest chưa verified. Nhóm phát triển muốn `COALESCE(metric_value,1.0)` để dashboard xanh.

**Đáp án T:** **Không được**. Missing metric/unknown denominator phải mang `UNKNOWN_MANIFEST` hoặc `MISSING_MEASUREMENT` tùy nguyên nhân, không tự đổi thành 100%. Thu thập manifest/source evidence, re-evaluate theo pinned rule/normalization version; consumer hard gate vẫn chặn nếu không đủ chứng cứ.

## 35. Runbook triển khai kiểm tra NULL có thể vận hành

1. **Chốt source contract:** dataset, tenant, source, unique event grain, source manifest, expected partitions, window/as-of.
2. **Thu raw bất biến:** giữ SQL NULL, blank, JSON key presence/type, source attempt/offset/hash.
3. **Xác minh source completeness:** manifest closed/verified; expected14 vs observed12; missing theo count khác field missing.
4. **Định nghĩa requiredness:** trường nào bắt buộc, optional hay conditional; dependency status và policy version.
5. **Chuẩn hóa dẫn xuất:** `NULLIF(BTRIM(...),'')` theo thống nhất encoding/whitespace; không overwrite raw.
6. **Kiểm truth categories:** TRUE/FALSE/UNKNOWN cho predicates có nullable operands.
7. **Kiểm required fields:** `IS NULL` rõ ràng; không dùng `=NULL` hoặc phủ định để phát hiện missing.
8. **Kiểm conditional field:** FULFILLED email required; NULL/invalid status là dependency issue riêng.
9. **Kiểm SQL hazards:** `NOT IN` null, JOIN ON, LEFT JOIN predicate placement, CHECK nullable, COUNT bỏ NULL.
10. **Đếm per-rule failures:** include reason, numerator/denominator, event grain và scope.
11. **Đếm distinct failed events:** không cộng violations overlapping thành số record.
12. **Ra decisions:** ACCEPTED/QUARANTINED/UNKNOWN có rule version, evidence/ref, owner.
13. **Kiểm raw→decisions key set:** không chỉ đối soát counts.
14. **Materialize accepted facts:** chỉ các event hợp lệ, amount/currency/PK constraints.
15. **Kiểm accepted→fact exact parity:** missing/extra keys, values/currencies và version.
16. **Tính consumer readiness:** source completeness, critical validity, timeliness, security, approvals.
17. **Xuất scorecard:** source gap, field missing, conditional denom, decision coverage, quarantine unique, metric FINAL/UNKNOWN.
18. **Điều tra và sửa:** source/reference owner, immutable correction, replay đúng source/rule versions.
19. **Thử regression:** SQL NULL, blank, sentinel, JSON absent/null, zero denominator, late arrivals, cache/revision.
20. **Theo dõi collector:** missing measurement không được dùng làm PASS; ghi audit và alert routing.

### 35.1. Báo cáo kết quả fixture

```text
Dataset/tenant/source : orders_curated / T1 / ORDER_API
Source snapshot        : snap-W0-v1
Manifest               : CLOSED, VERIFIED
Expected source unique : 14
Observed source unique : 12
Source gap             : 2 (one count each in P0/P1)
Source coverage        : 85.7143%

Observed NULL/semantic completeness:
  SQL NULL customer     = 1
  blank-only customer   = 1
  customer missing      = 2 / 12
  amount SQL NULL       = 1 / 12
  amount>0 TRUE/FALSE/U = 9 / 2 / 1
  status missing        = 1
  status invalid enum   = 1
  FULFILLED email       = 4 present / 6 applicable
  missing FULFILLED email = 2

Decision:
  ACCEPTED               = 4
  QUARANTINED            = 8
  total rule violations = 9 on 8 failed events
  primary accepted IDs  = E001,E002,E009,E012

Fact:
  accepted-only keys    = 4
  accepted VND minor    = 240000
  missing/extra/value diff = 0

Readiness:
  technical evaluation  = completed with failures found
  full-source consumer  = BLOCK
  remediation           = source gap + customer/email/
                          status/amount errors
```

## 36. Các sai lầm cần tránh

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Dùng `customer_id=NULL` | Không tìm được SQL NULL | `IS NULL` |
| Dùng `customer_id<>NULL` | UNKNOWN, không lọc đúng | `IS NOT NULL` hoặc null-safe comparison |
| Coi UNKNOWN là FALSE trong mọi rule | Mất phân loại nguyên nhân | Truth-table và reason rõ |
| `NOT (amount>0)` để tìm cả missing | Bỏ qua amount NULL | `IS NULL OR <=0` |
| Coi `COUNT(column)` là số rows | Bỏ qua SQL NULL | `COUNT(*)` + presence metrics |
| Coi blank là SQL NULL ở PostgreSQL | Thiếu customer bị bỏ sót | Normalize theo contract |
| Dùng `COALESCE(amount,0)` trước profiling | Che missing amount | Raw value + imputation provenance |
| Dùng `COALESCE(condition,TRUE)` | UNKNOWN thành PASS | Fail/UNKNOWN policy rõ |
| Dùng `COUNT(DISTINCT)` thay completeness | NULL bị bỏ, duplicate/missing trộn lẫn | Đo từng chiều |
| Coi `CHECK(amount>0)` chặn NULL | Dữ liệu thiếu vào fact | `NOT NULL` và domain CHECK |
| Quên `NULL` trong `NOT IN` subquery | Anti-join sai | `NOT EXISTS`/null-free proof |
| Đặt right-table condition trong WHERE sau LEFT JOIN | Mất unmatched rows | Đặt đúng ON và kiểm nonnull PK |
| Join hai NULL business keys | Ghép entities không có identity | Quarantine missing key |
| Dùng `IS NOT DISTINCT FROM` thay requiredness | Hai NULL được xem same | Separate required field check |
| `BOOL_AND` bỏ qua UNKNOWN | Tập có missing vẫn TRUE | Count TRUE/FALSE/UNKNOWN |
| Mất JSON presence/type khi `->>` | Không phân biệt absent với JSON null | `?` và `JSONB_TYPEOF` |
| Coi string `'null'` là NULL | Sai domain | Source-specific sentinel rule |
| Coi zero là missing toàn miền | Sai SALE/REFUND/adjustment | Event-type policy |
| Coi optional email NULL là lỗi | Quarantine sai | Conditional requiredness |
| Coi status NULL là “không FULFILLED” hợp lệ | Bỏ dependency issue | MISSING_STATUS |
| Đếm hai vi phạm E004 thành hai records | Error rate tăng sai | Unique event vs violation count |
| Dùng source rows làm expected manifest | Completeness giả 100% | Verified manifest independent |
| Gán hai source missing events thành field NULL | Bịa record chưa tới | Gap count riêng |
| Source expected=0, observed=0 → ratio 100% tự động | Sai với unverified manifest | EMPTY_VALID theo policy |
| `SUM` trên empty group rồi COALESCE 0 không có context | Nhầm nguồn không gửi với tổng bằng 0 | Measurement status/manifest |
| Chỉ so fact count bằng accepted count | Missing/extra keys bù nhau | FULL OUTER key/value parity |
| Xóa raw NULL để pipeline PASS | Mất forensic evidence | Immutable raw + quarantine |
| Thay rule/normalization mà không version | Không so trend/replay được | Rule/source version + change approval |
| Query chạy thành công nên data READY | Bỏ hard gates | Separate execution/quality/readiness |
| Collector không chạy, đếm 0 failed | Green dashboard giả | Monitor of monitor |
| Java `null` tự động coi như SQL FALSE | Sai 3VL và có thể NPE | Explicit tri-state/rule result |
| Java strip và SQL BTRIM mặc nhiên giống nhau | Drift theo Unicode | Cross-runtime normalization tests |
| Dùng approximate/sample thay hard checks | Bỏ critical missing/accuracy error | Exact full-scope checks |
| Không pin as-of source cutoff | On-time breach bị xóa | Immutable cutoff observation |

## 37. Ghi nhớ

**Kiểm tra giá trị thiếu và logic ba giá trị với NULL** cần bắt đầu bằng việc phân biệt **SQL NULL**, blank/sentinel/JSON missing, trường optional/conditional và **sự kiện nguồn chưa đến**. SQL so sánh với NULL thường trả **UNKNOWN**, không phải FALSE; `NOT UNKNOWN` vẫn UNKNOWN, và `WHERE` chỉ giữ TRUE. `CHECK` có thể chấp nhận UNKNOWN, `NOT IN` có NULL có thể không trả những hàng bạn kỳ vọng, `LEFT JOIN` có thể mất unmatched records nếu đặt điều kiện ở `WHERE`, còn `COUNT(column)` bỏ qua NULL.

Dùng **`IS NULL`**, **`NULLIF(BTRIM(...),'')`** khi hợp đồng coi blank là missing, **`IS DISTINCT FROM`** để diff null-safe và **`COUNT(*) FILTER (...)`** để phân loại TRUE/FALSE/UNKNOWN có mẫu số. Kiểm **requiredness trước**, **validity sau**, và với điều kiện như “email bắt buộc nếu FULFILLED”, phải **xử lý status NULL/invalid như một dependency issue** thay vì tự suy email optional.

Fixture minh họa **14 expected → 12 raw unique**, trong 12 observed có **2 customer semantic missing, 1 amount NULL, 2 nonpositive SALE amounts, 1 status NULL, 1 invalid status và 2 missing email trên 6 FULFILLED**. Có **9 rule violation occurrences trên 8 unique quarantined events**, chỉ **4 accepted (E001,E002,E009,E012)** và accepted facts **240.000 VND** đạt key/value parity. **Fact parity đúng không sửa được source gap2 hoặc các lỗi còn lại.** Một giải pháp Data Quality an toàn phải giữ nguyên bằng chứng, đo đúng mẫu số, phát hành đúng rule/source versions và **không bao giờ coi UNKNOWN hay MISSING_MEASUREMENT là dữ liệu đã được chứng minh hợp lệ**.
