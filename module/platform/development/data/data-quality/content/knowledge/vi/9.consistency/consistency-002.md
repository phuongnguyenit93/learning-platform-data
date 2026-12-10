# Nhất quán giữa bản ghi chi tiết và dữ liệu tổng hợp

## 1. Vì sao hai tổng bằng nhau vẫn chưa chứng minh dữ liệu nhất quán?

Một báo cáo doanh thu trong hệ thống **DATA_QUALITY** có thể cho thấy:

- Tổng tiền tính từ **các dòng hàng**: **550** đơn vị tiền.
- Tổng tiền trong **bảng đơn hàng tổng hợp**: cũng **550**.

Nhìn vào hai số đó, nhóm vận hành dễ kết luận dữ liệu đã khớp. Nhưng bên trong có thể tồn tại **một đơn lệch tiền, một đơn không có bản ghi tổng hợp và một bản ghi tổng hợp không có dòng chi tiết**. Những sai lệch này **triệt tiêu nhau ở tổng cuối cùng**.

**Tính nhất quán (consistency)** đo mức độ các biểu diễn dữ liệu tuân thủ cùng quan hệ đã quy định: giữa các trường, giữa dòng chi tiết và dữ liệu tổng hợp, giữa hai hệ thống hoặc giữa các thời điểm xử lý. Nó khác với:

- **Đầy đủ:** có nhận đủ dòng, đơn, batch và phân vùng dự kiến hay không?
- **Hợp lệ:** kiểu, miền, trạng thái và định dạng có đúng hợp đồng không?
- **Chính xác:** dữ liệu có khớp hóa đơn, sổ cái hoặc sự kiện thực tế đã xác minh không?
- **Duy nhất:** cùng một khóa có bị nhân bản không?
- **Kịp thời:** dữ liệu có đến và được làm mới đúng SLA không?

Đối soát chi tiết–tổng hợp thuộc trọng tâm chương **Tính nhất quán**, nhưng để có kết luận đáng tin cậy phải phối hợp cả năm chiều còn lại. Một phép `SUM` bằng nhau chỉ là **bằng chứng cần kiểm tra thêm**, không thay thế được việc xác minh khóa, grain, phạm vi, trạng thái và thời điểm của dữ liệu.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định đúng **grain** của bản ghi chi tiết, bản ghi tổng hợp và khóa nhóm đối soát.
2. Viết một **hợp đồng tổng hợp** rõ ràng: bộ lọc, công thức, đơn vị, làm tròn, thời gian và ngoại lệ.
3. Phân biệt **lệch giá trị**, **thiếu chi tiết**, **thiếu bản tổng hợp**, **trùng bản ghi** và **chưa thể đánh giá**.
4. Dùng **PostgreSQL** để tính lại tổng từ chi tiết, `FULL OUTER JOIN` và đo sai lệch ở từng nhóm.
5. Dùng **Java 17/BigDecimal** để tổng hợp, đối soát và xuất mã lý do có thể truy vết.
6. Thiết lập metric, coverage, quality gate, cảnh báo bất thường, quarantine và replay idempotent.

## 2. Bắt đầu bằng grain và khóa nghiệp vụ

Một hệ thống bán hàng có thể lưu đồng thời:

| Lớp dữ liệu | Grain | Khóa nhận diện | Ví dụ giá trị |
|---|---|---|---|
| **Dòng chi tiết** `order_items` | Một dòng hàng của một đơn trong một snapshot. | `(batch_id, source_system, order_id, line_id)` | 2 sản phẩm × 100, giảm 10. |
| **Tổng hợp theo đơn** `order_headers` | Một đơn trong cùng snapshot. | `(batch_id, source_system, order_id)` | Tổng đơn 240. |
| **Tổng hợp theo ngày và nguồn** `daily_sales` | Một ngày nghiệp vụ, một nguồn, một loại tiền. | `(business_date, source_system, currency_code)` | Tổng các đơn hoàn tất trong ngày. |
| **Báo cáo toàn hệ thống** | Một kỳ/đơn vị tiền sau chuẩn hóa. | `(period, metric_version, reporting_currency)` | Tổng doanh thu kỳ. |

**Grain** trả lời “một dòng đại diện cho cái gì?”. Nếu chi tiết ở mức **dòng hàng**, còn bảng tổng hợp ở mức **đơn**, không thể JOIN hai bảng thô theo `order_id` rồi `SUM(header.total_amount)`: một đơn có ba dòng hàng sẽ khiến tổng đơn bị cộng **ba lần**.

### 2.1. Khóa nghiệp vụ khác khóa tiếp nhận

`ingest_row_id` giúp truy vết từng hàng được nhận, kể cả bản ghi bị lặp. Nhưng khóa dùng để kiểm tra chi tiết–tổng hợp thường là `source_system + order_id` trong cùng `batch_id`. Hai nguồn có thể cùng sử dụng `order_id = '1001'` cho hai đơn hoàn toàn khác nhau; gộp chỉ theo `order_id` sẽ cho kết quả sai.

Nếu dữ liệu là **CDC/sự kiện nhiều phiên bản**, cùng một `order_id` có thể hợp lệ ở nhiều event. Khi đó cần xác định snapshot “bản mới nhất có hiệu lực tại cutoff” trước khi đối soát. Không chọn ngẫu nhiên một bản bằng `MAX(updated_at)` nếu nhiều event cùng timestamp mà không có quy tắc thứ tự ổn định.

### 2.2. Trạng thái và population

Một bộ lọc minh họa: chỉ tổng hợp **dòng hàng đang được tính tiền** và các đơn thuộc các trạng thái được công nhận là hợp lệ tại mốc chốt. Đơn `CANCELLED` hoặc dòng hàng đã hoàn trả cần có chính sách riêng; nếu một phía bao gồm và phía kia loại bỏ, hai tổng sẽ lệch dù cả hai pipeline riêng lẻ đều tính đúng.

Trước khi chạy, cần cố định:

1. `dataset_id`, `batch_id` hoặc kỳ báo cáo.
2. `source_system` và đơn vị tiền `currency_code`.
3. Quy tắc chọn phiên bản/current state và **cutoff/watermark** của cả hai nguồn.
4. Trạng thái được tính vào metric và cách xử lý hủy, hoàn tiền, phí/thuế.
5. Phiên bản công thức, số chữ số thập phân và chính sách làm tròn.
6. Manifest hoặc số lượng kỳ vọng để phát hiện trường hợp **cả chi tiết lẫn tổng hợp đều vắng mặt**.

## 3. Định nghĩa hợp đồng tổng hợp trước khi viết SQL

Trong bài này, một dòng hàng có:

- `quantity`: số lượng nguyên dương.
- `unit_price`: đơn giá không âm.
- `line_discount`: **tổng tiền giảm của cả dòng**, không phải giảm giá trên mỗi đơn vị.

Theo contract đào tạo:

\[
\mathrm{LineNet}
= \mathrm{quantity}\times\mathrm{unit\_price}
-\mathrm{line\_discount}
\]

\[
\mathrm{ExpectedOrderTotal}(o)
= \sum_{\ell\in\mathrm{IncludedLines}(o)}
\mathrm{LineNet}(\ell)
\]

\[
\mathrm{Difference}(o)
=\mathrm{DeclaredOrderTotal}(o)
-\mathrm{ExpectedOrderTotal}(o)
\]

Quy tắc nhất quán về giá trị áp dụng khi **hai phía có đúng một đối tượng ở grain yêu cầu**, tất cả dòng cần tính đã hợp lệ và hai bên có **cùng tiền tệ**:

\[
\mathrm{PASS}
\iff |\mathrm{Difference}(o)|\leq \epsilon
\]

Với ví dụ, `epsilon = 0.01` theo đơn vị tiền đào tạo. **Đây là ngưỡng giả định**, không phải chính sách dùng mặc định cho VND hoặc mọi trường hợp tài chính. Với doanh thu đã chốt theo đồng nguyên và `numeric(18,2)`, doanh nghiệp có thể yêu cầu khớp tuyệt đối; với thuế, tỷ giá và phí, ngưỡng cần dựa trên quy tắc làm tròn đã được phê duyệt.

**Lưu ý về làm tròn:** `SUM(ROUND(line_amount, 2))` và `ROUND(SUM(line_amount), 2)` không luôn bằng nhau. Phải ghi rõ làm tròn ở cấp dòng, cấp đơn hay cuối kỳ, đồng thời không dùng `float/double` để cộng tiền nếu cần giá trị thập phân chính xác. Trong ví dụ SQL và Java, các giá trị là `numeric`/`BigDecimal` và đã ở đơn vị thập phân phù hợp.

### 3.1. Những điều không được để `SUM` che khuất

| Tình huống | Vì sao nguy hiểm? | Cách xử lý |
|---|---|---|
| `quantity = NULL` ở một dòng | `SUM` có thể bỏ kết quả null và tổng chỉ còn từ các dòng khác. | Có rule completeness/validity; **không chứng nhận** đối soát nếu thiếu đầu vào. |
| `line_id` trùng trong một đơn | Dòng có thể bị cộng hai lần. | Kiểm tra uniqueness trên grain chi tiết trước khi cộng. |
| Bảng tổng hợp có hai dòng cho cùng đơn | JOIN có thể nhân kết quả hoặc tạo hai bản tuyên bố tổng. | Kiểm tra uniqueness ở phía header; không chọn `MAX(total)` để che trùng. |
| Hai đơn khác tiền tệ | Tổng số học có thể khớp nhưng không có nghĩa kinh tế. | Nhóm theo tiền tệ, hoặc quy đổi có tỷ giá/nguồn/thời gian được phê duyệt. |
| Header có thuế/phí, chi tiết chỉ gồm hàng hóa | Công thức hai phía khác nhau. | Chuẩn hóa định nghĩa metric trước khi đánh giá. |
| Một phía là snapshot 10:00, phía kia 09:45 | Đơn đến muộn hoặc cập nhật trạng thái gây lệch. | Đồng bộ watermark/cutoff; gắn cờ chưa đủ dữ kiện khi cần. |
| Nguồn không gửi cả chi tiết và header | Không có hàng nào để `FULL JOIN` phát hiện. | So với manifest/expected keys và SLA nguồn. |

## 4. Ví dụ: tổng toàn bộ bằng nhau nhưng ba loại lỗi cùng tồn tại

Giả sử snapshot `B-001` có tám dòng hàng, cùng nguồn `WEB` và cùng tiền tệ `VND`. Tất cả dòng dưới đây đều hợp lệ theo công thức của bài.

### 4.1. Dữ liệu chi tiết

| Đơn | Dòng | Số lượng | Đơn giá | Giảm giá dòng | Line net |
|---|---|---:|---:|---:|---:|
| `O01` | `L1` | 2 | 100 | 10 | **190** |
| `O01` | `L2` | 1 | 50 | 0 | **50** |
| `O02` | `L1` | 3 | 40 | 20 | **100** |
| `O03` | `L1` | 1 | 80 | 0 | **80** |
| `O03` | `L2` | 2 | 30 | 5 | **55** |
| `O04` | `L1` | 1 | 15 | 0 | **15** |
| `O05` | `L1` | 2 | 25 | 0 | **50** |
| `O05` | `L2` | 1 | 10 | 0 | **10** |
| **Tổng** | **8 dòng** | **13** | | | **550** |

Tổng tính từ chi tiết:

- `O01 = 190 + 50 = 240`.
- `O02 = 100`.
- `O03 = 80 + 55 = 135`.
- `O04 = 15`.
- `O05 = 50 + 10 = 60`.

### 4.2. Dữ liệu header và kết quả đối soát

Bảng tổng hợp chứa các đơn `O01`, `O02`, `O03`, `O05` và `O06`:

| Đơn | Tổng từ chi tiết | Tổng header | Sai lệch header − detail | Kết quả |
|---|---:|---:|---:|---|
| `O01` | 240 | 240 | 0 | **PASS** |
| `O02` | 100 | 100 | 0 | **PASS** |
| `O03` | 135 | 130 | −5 | **FAIL — TOTAL_MISMATCH** |
| `O04` | 15 | Không có | N/A | **NOT_EVALUATED — MISSING_HEADER** |
| `O05` | 60 | 60 | 0 | **PASS** |
| `O06` | Không có | 20 | N/A | **NOT_EVALUATED — MISSING_DETAIL** |
| **Toàn bộ** | **550** | **550** | **0** | **Không được kết luận đạt** |

Tổng từ header là `240 + 100 + 130 + 60 + 20 = 550`, **bằng tổng từ chi tiết**. Nhưng:

1. `O03` có lệch thực sự **5**.
2. `O04` thiếu bản tổng hợp, trị giá **15** ở phía chi tiết.
3. `O06` có tổng hợp **20** nhưng không có dòng chi tiết.

Ba sai lệch tự bù nhau: `−5 −15 +20 = 0` (khi lấy **header trừ detail** trên toàn bộ population). Việc đối soát **ở từng đơn** mới phát hiện vấn đề.

Đây cũng là ví dụ phân biệt **lỗi có bằng chứng so sánh** và **không đủ dữ kiện để so sánh**: `O03` là `FAIL` của rule tiền; `O04` và `O06` là `NOT_EVALUATED` của phép so sánh tiền **nhưng phải đồng thời tạo `FAIL` ở rule hiện diện đối tượng tương ứng**.

### 4.3. Mẫu số đúng cho metric

Trên sáu khóa đơn phân biệt ở hợp của hai phía:

- **3 PASS**, **1 FAIL**, **2 NOT_EVALUATED** cho rule so sánh tổng tiền.
- **Reconciliation failure rate among evaluated** = `1 / (3 + 1) = 25%`.
- **Evaluation coverage trên sáu khóa quan sát được** = `(3 + 1) / 6 ≈ 66,67%`.
- **Observed error rate riêng của rule tiền trên các khóa quan sát** = `1 / 6 ≈ 16,67%`.
- Nếu gộp thêm các rule riêng `MISSING_HEADER` và `MISSING_DETAIL`, **3/6** đơn có ít nhất một vấn đề quan sát được, tức **50%**, nhưng đó là **bộ quy tắc khác**, không phải tỷ lệ riêng của rule so sánh tiền.

Trong sản xuất, tập khóa **kỳ vọng** phải lấy từ manifest/nguồn có thẩm quyền: nếu cả hai phía cùng thiếu `O07`, phép hợp hai bảng trên **không thể biết có `O07`**. Không dùng 6 khóa trong ví dụ làm mẫu số mặc định cho mọi batch.

## 5. PostgreSQL: bài toán minh họa chạy độc lập bằng CTE

Truy vấn sau sử dụng `VALUES` để tạo tám dòng chi tiết và năm header, rồi **gom chi tiết trước khi JOIN**. Không JOIN header với từng dòng chi tiết để cộng `order_total`.

```sql
WITH detail(
    batch_id, source_system, order_id, line_id,
    quantity, unit_price, line_discount
) AS (
    VALUES
        ('B-001','WEB','O01','L1',2,100.00::numeric,10.00::numeric),
        ('B-001','WEB','O01','L2',1, 50.00,0.00),
        ('B-001','WEB','O02','L1',3, 40.00,20.00),
        ('B-001','WEB','O03','L1',1, 80.00,0.00),
        ('B-001','WEB','O03','L2',2, 30.00,5.00),
        ('B-001','WEB','O04','L1',1, 15.00,0.00),
        ('B-001','WEB','O05','L1',2, 25.00,0.00),
        ('B-001','WEB','O05','L2',1, 10.00,0.00)
),
headers(batch_id, source_system, order_id, declared_total) AS (
    VALUES
        ('B-001','WEB','O01',240.00::numeric),
        ('B-001','WEB','O02',100.00),
        ('B-001','WEB','O03',130.00),
        ('B-001','WEB','O05', 60.00),
        ('B-001','WEB','O06', 20.00)
),
detail_totals AS (
    SELECT batch_id, source_system, order_id,
           COUNT(*) AS line_count,
           SUM(quantity * unit_price - line_discount) AS detail_total
    FROM detail
    GROUP BY batch_id, source_system, order_id
),
header_totals AS (
    SELECT batch_id, source_system, order_id, declared_total
    FROM headers
)
SELECT
    COALESCE(d.order_id, h.order_id) AS order_id,
    d.line_count,
    d.detail_total,
    h.declared_total AS header_total,
    h.declared_total - d.detail_total AS difference,
    CASE
        WHEN d.order_id IS NULL THEN 'MISSING_DETAIL'
        WHEN h.order_id IS NULL THEN 'MISSING_HEADER'
        WHEN ABS(h.declared_total - d.detail_total) <= 0.01
            THEN 'PASS'
        ELSE 'TOTAL_MISMATCH'
    END AS reason_code,
    SUM(COALESCE(d.detail_total, 0)) OVER ()
        AS all_detail_total,
    SUM(COALESCE(h.declared_total, 0)) OVER ()
        AS all_header_total
FROM detail_totals AS d
FULL OUTER JOIN header_totals AS h
  ON d.batch_id = h.batch_id
 AND d.source_system = h.source_system
 AND d.order_id = h.order_id
ORDER BY order_id;
```

Kết quả theo thứ tự `O01`–`O06` lần lượt là `PASS`, `PASS`, `TOTAL_MISMATCH`, `MISSING_HEADER`, `PASS`, `MISSING_DETAIL`. Hai cột tổng toàn bộ **đều là 550** ở mỗi hàng kết quả, nhưng chúng **không được dùng thay cho trạng thái từng đơn**.

### Vì sao `FULL OUTER JOIN` quan trọng?

- `INNER JOIN` chỉ trả các đơn tồn tại ở **cả hai phía**, âm thầm loại `O04` và `O06`.
- `LEFT JOIN` từ chi tiết giữ `O04` nhưng không phát hiện `O06`.
- `FULL OUTER JOIN` giữ cả hai loại bản ghi mồ côi, cho phép phân biệt thiếu detail và thiếu header.

Truy vấn `FULL OUTER JOIN` vẫn **không phát hiện khóa mà cả hai phía cùng thiếu**; cần kiểm tra manifest hoặc expected-order population. Và truy vấn minh họa giả định **header là duy nhất, các dòng chi tiết hợp lệ và cùng snapshot**; với dữ liệu thực tế phải kiểm tra những tiền đề đó trước khi gọi kết quả là nhất quán.

## 6. PostgreSQL: đối soát an toàn trên dữ liệu pipeline

Giả định đã có hai bảng được chốt **cùng `batch_id`, watermark và phiên bản quy tắc**:

```text
dq_detail_current(
    batch_id text,
    source_system text,
    order_id text,
    line_id text,
    quantity integer,
    unit_price numeric(18,2),
    line_discount numeric(18,2),
    currency_code text,
    item_state text
)

dq_header_current(
    batch_id text,
    source_system text,
    order_id text,
    declared_total numeric(18,2),
    currency_code text,
    header_state text
)
```

Contract ví dụ chỉ đối soát `item_state = 'INCLUDED'` và `header_state IN ('OPEN','PAID')`. Nếu doanh nghiệp có trạng thái khác, phải xác nhận trước khi áp dụng. Các khóa `batch_id`, `source_system`, `order_id` bắt buộc có nội dung theo rule completeness/validity; nếu thiếu khóa, ghi lỗi **KEY_MISSING** và không chứng nhận batch, thay vì loại dòng đó trong âm thầm.

Đoạn SQL dưới đây **kiểm tra dữ liệu trong nhóm trước khi so tiền**:

```sql
WITH eligible_detail AS (
    SELECT *
    FROM dq_detail_current
    WHERE batch_id = :batch_id
      AND item_state = 'INCLUDED'
),
eligible_header AS (
    SELECT *
    FROM dq_header_current
    WHERE batch_id = :batch_id
      AND header_state IN ('OPEN', 'PAID')
),
detail_by_order AS (
    SELECT
        batch_id, source_system, order_id,
        COUNT(*) AS detail_rows,
        COUNT(DISTINCT line_id) AS distinct_line_ids,
        COUNT(*) FILTER (
            WHERE line_id IS NULL OR BTRIM(line_id) = ''
               OR quantity IS NULL OR quantity <= 0
               OR unit_price IS NULL OR unit_price < 0
               OR line_discount IS NULL OR line_discount < 0
               OR currency_code IS NULL OR BTRIM(currency_code) = ''
               OR (quantity IS NOT NULL AND unit_price IS NOT NULL
                   AND line_discount IS NOT NULL
                   AND line_discount > quantity * unit_price)
        ) AS invalid_detail_rows,
        COUNT(DISTINCT currency_code) AS currency_count,
        MIN(currency_code) AS detail_currency,
        SUM(
            CASE
                WHEN quantity > 0 AND unit_price >= 0
                     AND line_discount >= 0
                     AND line_discount <= quantity * unit_price
                THEN quantity * unit_price - line_discount
                ELSE NULL
            END
        ) AS recomputed_total
    FROM eligible_detail
    GROUP BY batch_id, source_system, order_id
),
header_by_order AS (
    SELECT
        batch_id, source_system, order_id,
        COUNT(*) AS header_rows,
        COUNT(*) FILTER (
            WHERE declared_total IS NULL OR declared_total < 0
               OR currency_code IS NULL OR BTRIM(currency_code) = ''
        ) AS invalid_header_rows,
        MAX(declared_total) AS declared_total,
        MAX(currency_code) AS header_currency
    FROM eligible_header
    GROUP BY batch_id, source_system, order_id
),
joined AS (
    SELECT
        COALESCE(d.batch_id, h.batch_id) AS batch_id,
        COALESCE(d.source_system, h.source_system) AS source_system,
        COALESCE(d.order_id, h.order_id) AS order_id,
        d.detail_rows, d.distinct_line_ids, d.invalid_detail_rows,
        d.currency_count, d.detail_currency, d.recomputed_total,
        h.header_rows, h.invalid_header_rows,
        h.header_currency, h.declared_total,
        CASE
            WHEN d.order_id IS NULL THEN 'MISSING_DETAIL'
            WHEN h.order_id IS NULL THEN 'MISSING_HEADER'
            WHEN h.header_rows <> 1 THEN 'DUPLICATE_HEADER'
            WHEN d.invalid_detail_rows > 0
                 OR d.detail_rows <> d.distinct_line_ids
                 OR d.currency_count <> 1
                 OR h.invalid_header_rows > 0
                THEN 'INVALID_RECONCILIATION_INPUT'
            WHEN d.detail_currency <> h.header_currency
                THEN 'CURRENCY_MISMATCH'
            WHEN ABS(h.declared_total - d.recomputed_total) > 0.01
                THEN 'TOTAL_MISMATCH'
            ELSE 'OK'
        END AS reason_code
    FROM detail_by_order AS d
    FULL OUTER JOIN header_by_order AS h
      ON d.batch_id = h.batch_id
     AND d.source_system = h.source_system
     AND d.order_id = h.order_id
)
SELECT
    batch_id, source_system, order_id,
    detail_rows, header_rows,
    recomputed_total, declared_total,
    declared_total - recomputed_total AS difference,
    CASE
        WHEN reason_code = 'OK' THEN 'PASS'
        WHEN reason_code IN ('TOTAL_MISMATCH', 'CURRENCY_MISMATCH')
            THEN 'FAIL'
        ELSE 'NOT_EVALUATED'
    END AS reconciliation_outcome,
    reason_code
FROM joined
ORDER BY source_system, order_id;
```

**Điểm cần hiểu chính xác:**

1. `COUNT(DISTINCT line_id)` phát hiện trùng hoặc thiếu ID dòng khi so với `COUNT(*)`. Nếu có phiên bản CDC nhiều lần cho một dòng, chỉ chạy trên **snapshot current đã được xác nhận**, không lặng lẽ `DISTINCT` các sự kiện trước khi kiểm soát trùng.
2. `SUM(...)` bỏ qua `NULL`. Vì vậy query tính `invalid_detail_rows` **riêng** và từ chối chứng nhận khi có dòng không đủ dữ kiện; không dùng tổng phần còn lại để đánh PASS.
3. `MAX(declared_total)` trong `header_by_order` **chỉ là chỗ giữ giá trị để trả một hàng**. Khi `header_rows > 1`, kết quả bị đánh dấu `DUPLICATE_HEADER` và **không** lấy `MAX` làm header đúng.
4. `currency_count = 1` và `detail_currency = header_currency` đảm bảo không cộng số lượng tiền khác đơn vị. Nếu phải quy đổi, cần rule tỷ giá có thời gian hiệu lực và nguồn tham chiếu được quản trị.
5. `MISSING_HEADER` và `MISSING_DETAIL` là **NOT_EVALUATED của phép so tổng tiền**, nhưng nên sinh thêm **FAIL của rule hiện diện đối tượng** để quản lý completeness cấp đơn.
6. Truy vấn giả định khóa nguồn/đơn ở cả hai bảng đã được xác minh. Nếu có `source_system` hoặc `order_id` bị `NULL`, điều kiện JOIN bằng `=` sẽ không khớp; phải kiểm tra lỗi khóa **trước** bước này.
7. Nếu một đơn có **0 dòng thuộc tập INCLUDED** nhưng header hợp lệ, `MISSING_DETAIL` chỉ chính xác khi contract **bắt buộc** mọi header phải có ít nhất một dòng tính tiền. Nếu nghiệp vụ cho phép đơn không có dòng, định nghĩa một kết quả riêng (ví dụ `NOT_APPLICABLE`) sau khi xác nhận.

### 6.1. Kiểm tra khóa chưa đủ điều kiện trước khi đối soát

Không được âm thầm lọc các dòng thiếu khóa khỏi phép so, rồi coi phần còn lại là toàn bộ batch:

```sql
SELECT
    'DETAIL' AS data_side,
    COUNT(*) AS invalid_key_rows
FROM dq_detail_current
WHERE batch_id = :batch_id
  AND item_state = 'INCLUDED'
  AND (
       source_system IS NULL OR BTRIM(source_system) = ''
    OR order_id IS NULL OR BTRIM(order_id) = ''
    OR line_id IS NULL OR BTRIM(line_id) = ''
  )
UNION ALL
SELECT
    'HEADER' AS data_side,
    COUNT(*) AS invalid_key_rows
FROM dq_header_current
WHERE batch_id = :batch_id
  AND header_state IN ('OPEN','PAID')
  AND (
       source_system IS NULL OR BTRIM(source_system) = ''
    OR order_id IS NULL OR BTRIM(order_id) = ''
  );
```

Nếu `invalid_key_rows > 0`, ghi lỗi riêng và không chứng nhận toàn bộ batch đã đối soát đủ. Lựa chọn quarantine theo dòng hay chặn toàn partition phụ thuộc mức độ nghiêm trọng, nghĩa nghiệp vụ của khóa và thỏa thuận với consumer.

## 7. Các sai lệch kinh điển trong hệ thống có nhiều lớp tổng hợp

### 7.1. Fanout khi JOIN bảng chi tiết với header

Ví dụ `O01` có hai dòng hàng và header `declared_total = 240`. Truy vấn sai:

```sql
-- SAI cho bài toán tính tổng header: mỗi header bị lặp theo số dòng hàng.
SELECT SUM(h.declared_total)
FROM dq_header_current AS h
JOIN dq_detail_current AS d
  ON d.batch_id = h.batch_id
 AND d.source_system = h.source_system
 AND d.order_id = h.order_id
WHERE h.batch_id = :batch_id
  AND h.order_id = 'O01';
-- Có thể cho 480 thay vì 240 vì O01 có hai dòng chi tiết.
```

**Cách đúng:** gom chi tiết ở cấp `(batch_id, source_system, order_id)`, xác minh header là duy nhất ở grain đó rồi mới JOIN một–một. Nếu cần làm báo cáo cấp ngày, tổng hợp **từ đơn đã được đối soát** theo `business_date + currency_code + source_system`.

### 7.2. Hủy, hoàn tiền và thay đổi trạng thái

Một đơn có thể từng có hai dòng hàng, sau đó hoàn một phần hoặc hủy. Nếu header đã trừ hoàn tiền nhưng chi tiết vẫn gồm dòng hoàn, rule công thức gốc không phù hợp. Có các phương án tùy contract:

- Loại dòng hủy và chỉ tính dòng `INCLUDED`.
- Lưu các bút toán điều chỉnh âm riêng và tính **doanh thu thuần** theo nguyên tắc kế toán.
- Đối soát snapshot hiện hành và đối soát **số liệu biến động** theo sự kiện trong hai phép đo khác nhau.

Không lấy một biểu thức `SUM(price * quantity)` dùng chung cho cả gross sales, net sales và cash received. Chúng là **các metric khác nghĩa**, cần phiên bản rule và nguồn đối soát riêng.

### 7.3. Thời gian, độ trễ và trạng thái dữ liệu chưa hoàn tất

Một batch nhận chi tiết lúc 10:00 nhưng header cập nhật lúc 10:05 có thể lệch tạm thời. Cần policy:

- **Cutoff chung:** hai phía chứa tất cả sự kiện có hiệu lực trước cùng mốc hay không?
- **Allowed lateness:** dữ liệu đến muộn được chờ bao lâu, watermarks xác nhận đã đủ chưa?
- **As-of semantics:** dùng trạng thái tại cùng thời điểm hay dùng latest current?
- **Reconciliation mode:** kiểm tra sơ bộ liên tục hay kiểm tra cuối cùng sau khi đóng kỳ?

Chưa đủ watermark/manifest nên đánh `NOT_EVALUATED` với lý do `SNAPSHOT_INCOMPLETE`; **không** kết luận dữ liệu nguồn sai chỉ vì hai phía chưa đồng bộ. Nhưng cũng không được biến mọi sai lệch thành “đang chờ”: SLA quá hạn phải tạo cảnh báo timeliness và quality gate phù hợp.

### 7.4. Đơn vị tiền, tỷ giá, thuế và làm tròn

Không cộng `100 USD` và `100 VND` rồi so với `200` như thể cùng đơn vị. Nếu có báo cáo đa tiền tệ, phải chuyển đổi dựa trên:

- Đồng tiền gốc và đồng tiền báo cáo.
- Tỷ giá từ nguồn được phê duyệt, có `rate_version` và `effective_at`.
- Quy tắc làm tròn và số lẻ ở dòng/đơn/kỳ.
- Thời điểm dùng tỷ giá: đặt hàng, ghi nhận doanh thu hay thời điểm thanh toán.

Khi tính tiền bằng SQL, `numeric` tránh sai số nhị phân của kiểu floating-point; Java dùng `BigDecimal` và `compareTo`. Ngưỡng sai lệch nên tính bằng **đơn vị có nghĩa** (giá trị tuyệt đối, tỷ lệ tương đối hoặc cả hai) và phải xác nhận cách xử lý `0`.

## 8. Java 17: cộng chi tiết và đối soát header

Ví dụ sau nhận các dòng chi tiết và header đã được chọn từ **cùng snapshot**, với các khóa nghiệp vụ đã qua rule completeness. Nó nhóm theo `(sourceSystem, orderId)`, phát hiện trùng `lineId` và header trước khi so sánh, dùng `BigDecimal` để tính tiền.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DetailSummaryReconciler {
    public enum Outcome { PASS, FAIL, NOT_EVALUATED }

    public record Key(String sourceSystem, String orderId) {}

    public record Detail(
        Key key, String lineId, int quantity,
        BigDecimal unitPrice, BigDecimal lineDiscount,
        String currency
    ) {}

    public record Header(
        Key key, BigDecimal declaredTotal, String currency
    ) {}

    public record Result(
        Key key, Outcome outcome, String reasonCode,
        BigDecimal detailTotal, BigDecimal headerTotal
    ) {}

    private static final BigDecimal TOLERANCE = new BigDecimal("0.01");

    private static final class Bucket {
        final Set<String> lineIds = new HashSet<>();
        BigDecimal total = BigDecimal.ZERO;
        String currency;
        int invalidRows;

        void add(Detail d) {
            if (d.lineId() == null || d.lineId().isBlank()
                    || !lineIds.add(d.lineId())) {
                invalidRows++;
            }
            if (d.currency() == null || d.currency().isBlank()) {
                invalidRows++;
            } else if (currency == null) {
                currency = d.currency();
            } else if (!currency.equals(d.currency())) {
                invalidRows++;
            }

            if (d.quantity() <= 0 || d.unitPrice() == null
                    || d.lineDiscount() == null
                    || d.unitPrice().signum() < 0
                    || d.lineDiscount().signum() < 0) {
                invalidRows++;
                return;
            }

            BigDecimal gross = d.unitPrice()
                .multiply(BigDecimal.valueOf(d.quantity()));
            if (d.lineDiscount().compareTo(gross) > 0) {
                invalidRows++;
                return;
            }
            total = total.add(gross.subtract(d.lineDiscount()));
        }
    }

    private static void requireKey(Key key) {
        if (key == null || key.sourceSystem() == null
                || key.sourceSystem().isBlank()
                || key.orderId() == null || key.orderId().isBlank()) {
            throw new IllegalArgumentException(
                "Missing business key; route this row to key validation");
        }
    }

    public static List<Result> reconcile(
        List<Detail> details, List<Header> headers
    ) {
        Objects.requireNonNull(details);
        Objects.requireNonNull(headers);
        Map<Key, Bucket> byDetail = new LinkedHashMap<>();
        Map<Key, List<Header>> byHeader = new HashMap<>();

        for (Detail d : details) {
            Objects.requireNonNull(d);
            requireKey(d.key());
            byDetail.computeIfAbsent(d.key(), k -> new Bucket()).add(d);
        }
        for (Header h : headers) {
            Objects.requireNonNull(h);
            requireKey(h.key());
            byHeader.computeIfAbsent(
                h.key(), k -> new ArrayList<>()).add(h);
        }

        Set<Key> keys = new LinkedHashSet<>(byDetail.keySet());
        keys.addAll(byHeader.keySet());

        List<Result> results = new ArrayList<>();
        for (Key key : keys) {
            Bucket detail = byDetail.get(key);
            List<Header> headerList = byHeader.get(key);

            if (detail == null) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "MISSING_DETAIL", null, headerList.get(0).declaredTotal()));
                continue;
            }
            if (headerList == null) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "MISSING_HEADER", detail.total, null));
                continue;
            }
            if (headerList.size() != 1) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "DUPLICATE_HEADER", detail.total, null));
                continue;
            }
            Header header = headerList.get(0);
            if (detail.invalidRows > 0 || detail.currency == null
                    || header.declaredTotal() == null
                    || header.declaredTotal().signum() < 0
                    || header.currency() == null
                    || header.currency().isBlank()) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "INVALID_INPUT", detail.total, header.declaredTotal()));
                continue;
            }
            if (!detail.currency.equals(header.currency())) {
                results.add(new Result(
                    key, Outcome.FAIL,
                    "CURRENCY_MISMATCH", detail.total, header.declaredTotal()));
                continue;
            }

            BigDecimal delta = header.declaredTotal().subtract(detail.total);
            if (delta.abs().compareTo(TOLERANCE) > 0) {
                results.add(new Result(
                    key, Outcome.FAIL, "TOTAL_MISMATCH",
                    detail.total, header.declaredTotal()));
            } else {
                results.add(new Result(
                    key, Outcome.PASS, "OK",
                    detail.total, header.declaredTotal()));
            }
        }
        return List.copyOf(results);
    }
}
```

**Giới hạn có chủ đích:**

- Hàm chỉ nên nhận **một batch/snapshot đã cố định**. `Key` trong ví dụ gồm nguồn và mã đơn vì batch đã được chọn trước; nếu truyền nhiều batch cùng lúc phải thêm `batchId` vào key.
- `requireKey` ném lỗi với khóa thiếu để **không âm thầm làm mất dòng**. Orchestrator phải bắt lỗi ở bước xác minh khóa, ghi vi phạm completeness/validity và đưa dòng vào luồng xử lý phù hợp **trước khi chứng nhận reconciliation**; không catch rồi bỏ qua mà vẫn báo `PASS`.
- Nếu `Bucket` có dòng sai hoặc trùng, tổng tạm tính **không được dùng để kết luận PASS**. Kết quả `INVALID_INPUT` là `NOT_EVALUATED` của rule đối soát; cần các rule chi tiết riêng trả `FAIL` để quy trách nhiệm.
- `MISSING_HEADER` và `MISSING_DETAIL` cũng không chứng minh giá trị tiền sai; chúng tạo `NOT_EVALUATED` cho phép so sánh nhưng là dấu hiệu lỗi completeness/quan hệ đối tượng.
- Java `BigDecimal.compareTo` so sánh giá trị số chính xác; không dùng `double` hay `BigDecimal.equals` để so các số chỉ khác scale nếu contract coi `10.0` và `10.00` tương đương.

Với bộ dữ liệu ở mục 4, sau khi nạp vào `Detail`/`Header` cùng snapshot, hàm trả **3 PASS**, **1 FAIL/TOTAL_MISMATCH**, **1 NOT_EVALUATED/MISSING_HEADER** và **1 NOT_EVALUATED/MISSING_DETAIL**.

## 9. Đo lường độ nhất quán và độ bao phủ

Một dashboard không nên chỉ lưu tỷ lệ tổng khớp. Nó cần **đơn vị đếm, mẫu số và loại sự cố**:

| Chỉ số | Tử số | Mẫu số | Ý nghĩa |
|---|---|---|---|
| **Reconciliation pass rate** | Số đơn `PASS` khi hai phía đủ dữ kiện | Số đơn `PASS + FAIL` | Trong phần so sánh được, bao nhiêu đơn khớp? |
| **Reconciliation failure rate** | Số đơn `FAIL` ở quan hệ so sánh | Số đơn `PASS + FAIL` | Tỷ lệ lệch thực sự trong tập đã đánh giá. |
| **Reconciliation coverage** | Số đơn `PASS + FAIL` | Số đơn **kỳ vọng phải đối soát** | Có đủ thông tin để xác minh bao nhiêu đơn? |
| **Missing-header rate** | Số khóa kỳ vọng thiếu header | Số khóa kỳ vọng | Lớp tổng hợp thiếu bao nhiêu đơn? |
| **Missing-detail rate** | Số khóa kỳ vọng thiếu detail | Số khóa kỳ vọng | Dòng nguồn bị thiếu bao nhiêu đơn? |
| **Duplicate-key rate** | Số nhóm khóa có dòng trùng | Số nhóm/dòng ở grain đã xác định | Có thể bị nhân số tiền ở join/aggregate không? |
| **Absolute discrepancy** | `SUM(ABS(header_total − detail_total))` trên các cặp đủ dữ kiện | Đơn vị tiền; báo thêm số đơn | Độ lệch bị che bởi các sai số trái dấu là bao nhiêu? |
| **Batch/source presence** | Batch hoặc partition đã nhận đầy đủ | Batch/partition theo manifest | Cả hai phía có bị thiếu cùng lúc không? |

Ví dụ `O03` lệch 5, nên **tổng sai lệch tuyệt đối trên các cặp đã đánh giá** là 5. Nếu chỉ tính `ABS(SUM(header_total) − SUM(detail_total))` trên toàn bộ sáu đơn, kết quả là **0**, che cả sai lệch giá trị và thiếu bản ghi.

Đối soát theo cấp đơn nên kèm:

- **Số lượng**: số dòng hàng, tổng quantity, số đơn phân biệt.
- **Tổng tiền**: theo tiền tệ, trạng thái và kỳ nghiệp vụ.
- **Phân bố sai lệch**: mức tuyệt đối, tỷ lệ so với header (chỉ khi mẫu số có ý nghĩa), các nhóm vượt ngưỡng.
- **Độ bao phủ**: đơn kỳ vọng, đơn hiện diện ở mỗi phía, đơn có đủ dữ kiện, đơn không đủ dữ kiện.
- **Nguồn/version**: `run_id`, `rule_version`, `aggregation_version`, `snapshot_cutoff`, `source_watermark`.

### 9.1. SQL đo từ tập khóa kỳ vọng

Giả sử `dq_expected_order_keys` có một dòng cho mỗi đơn cần đối soát trong `run_id`; `dq_reconciliation_results` lưu **một kết quả cuối** của rule đối soát theo cùng `run_id` và khóa đơn. Hai bảng phải được ràng buộc uniqueness để JOIN không nhân bản:

```sql
WITH expected AS (
    SELECT source_system, order_id
    FROM dq_expected_order_keys
    WHERE run_id = :run_id
),
outcomes AS (
    SELECT source_system, order_id, outcome, reason_code
    FROM dq_reconciliation_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.source_system, e.order_id,
        r.outcome, r.reason_code
    FROM expected AS e
    LEFT JOIN outcomes AS r
      ON r.source_system = e.source_system
     AND r.order_id = e.order_id
)
SELECT
    COUNT(*) AS expected_orders,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED' OR outcome IS NULL
    ) AS missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE reason_code = 'MISSING_HEADER'
    ) AS missing_header,
    COUNT(*) FILTER (
        WHERE reason_code = 'MISSING_DETAIL'
    ) AS missing_detail,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS','FAIL')), 0
        ), 2
    ) AS failure_rate_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS reconciliation_coverage_pct
FROM joined;
```

Truy vấn này **không tự phát hiện** kết quả thuộc khóa **ngoài** tập expected; cần thêm anti-join `dq_reconciliation_results` → `dq_expected_order_keys` để phát hiện orphan results. Nếu `expected_orders = 0` thì trả `NULL/N/A` cho các tỷ lệ và kiểm tra lại manifest thay vì mặc định “100% nhất quán”.

**Đừng suy ra chất lượng tổng thể từ một mẫu đã được lọc lỗi:** nếu 100 đơn ban đầu nhưng chỉ 60 đơn đủ dữ kiện để so và cả 60 đều PASS, tỷ lệ pass trong phần đã đánh giá là **100%**, song coverage chỉ **60%**. Cần báo cả hai và cân nhắc quality gate chưa đủ điều kiện công bố.

## 10. Giám sát pipeline, cách ly lỗi và xử lý bất thường

Một pipeline có thể vận hành qua các giai đoạn:

```mermaid
flowchart TD
    A["Raw detail + raw header + manifest"] --> B["Data profiling và kiểm tra khóa"]
    B --> C["Chọn snapshot/cutoff và trạng thái đúng"]
    C --> D["Kiểm tra duplicate, NULL, currency, công thức dòng"]
    D --> E["GROUP BY đúng grain"]
    E --> F["FULL OUTER JOIN các nhóm"]
    F --> G["PASS / FAIL / NOT_EVALUATED + reason"]
    G --> H["Metric: mismatch + missing + coverage"]
    H --> I{"Quality gate và SLA đạt?"}
    I -->|Đạt| J["Publish dữ liệu đã xác minh"]
    I -->|Không đạt| K["Quarantine, cảnh báo, owner xử lý"]
    K --> L["Sửa nguồn/mapping + replay idempotent"]
    L --> C
```

### 10.1. Chọn hành động theo nguyên nhân

| Mã nguyên nhân | Phát hiện | Phản ứng gợi ý |
|---|---|---|
| `TOTAL_MISMATCH` | Hai phía đủ dữ kiện, tổng lệch ngoài tolerance. | Khoanh vùng đơn; điều tra logic giá, chiết khấu, phí/thuế, version. |
| `MISSING_HEADER` | Có chi tiết nhưng không có tổng hợp tương ứng. | Kiểm tra job tổng hợp, trạng thái và thời điểm chốt; không tự tạo header 0. |
| `MISSING_DETAIL` | Header có nhưng không có chi tiết. | Kiểm tra luồng ingest chi tiết, bộ lọc trạng thái và manifest; không kết luận đơn không có hàng. |
| `DUPLICATE_HEADER` | Nhiều bản tổng hợp ở cùng grain. | Chặn nhân dòng; điều tra CDC/upsert và uniqueness. |
| `DUPLICATE_LINE` | Hai dòng mang cùng khóa dòng hàng trong snapshot. | Xác minh retry/sự kiện trùng; không `DISTINCT` tùy tiện nếu có sự kiện cập nhật hợp lệ. |
| `INVALID_RECONCILIATION_INPUT` | Số lượng, tiền, line ID hoặc currency không hợp lệ. | Cách ly/ghi rule lỗi gốc; không dùng `SUM` một phần làm bằng chứng. |
| `SNAPSHOT_INCOMPLETE` | Watermark/cutoff/manifest hai phía chưa đủ. | Đánh `NOT_EVALUATED`, chờ trong SLA rồi cảnh báo freshness nếu quá hạn. |

### 10.2. Cảnh báo bất thường theo nhóm

Các tín hiệu có thể theo dõi theo `source_system`, `business_date`, `currency_code`, sản phẩm và khu vực:

1. **Mismatch tăng sau khi đổi công thức chiết khấu** nhưng chỉ ở một sản phẩm: so phiên bản logic aggregate và chi tiết.
2. **Missing-header tăng dù số dòng chi tiết ổn định:** kiểm tra lịch/partition của job tổng hợp.
3. **Header-only tăng ở một đối tác:** có thể do partner gửi trước số tổng, chi tiết đến muộn hoặc lọc nhầm trạng thái.
4. **Absolute discrepancy tăng nhưng net discrepancy gần 0:** các lệch dương/âm đang bù nhau; cần phân tích ở đúng grain.
5. **`NOT_EVALUATED` tăng và tỷ lệ FAIL giảm:** không phải bằng chứng chất lượng cải thiện; có thể pipeline chưa đủ điều kiện đo.
6. **Batch cả hai phía rỗng:** chỉ có manifest/số lượng theo lịch mới phát hiện thiếu dữ liệu toàn bộ.

Với dữ liệu tài chính, nên ghi bằng chứng theo `run_id`, `batch_id`, `source_system`, `order_id`, `rule_id`, `rule_version`, `aggregation_version`, `reason_code`, số tiền hai phía, độ lệch và ID nhóm chi tiết. Không đưa thông tin nhạy cảm hoặc chứng từ nguyên bản lên kênh cảnh báo không phân quyền.

### 10.3. Replay và so sánh lịch sử

Một lần xử lý lại có thể:

- **Reproduce:** dùng cùng raw snapshot, cutoff, phiên bản công thức/rule và tham chiếu để tái tạo kết quả cũ.
- **Re-evaluate:** dùng công thức hoặc dữ liệu đã được sửa, **tạo kết quả mới** với version/run khác và so sánh trước–sau.

Nếu chỉ ghi đè tổng tiền cũ, khó xác định một thay đổi là sửa dữ liệu nguồn, thay công thức chiết khấu, bổ sung hàng đến muộn hay nhân bản khi retry. Dùng khóa idempotency cho việc nạp và lưu lịch sử các lần chạy, nhưng chỉ **một kết quả cuối** cho mỗi `(run, business_key, rule_version)` khi tính metric.

## 11. Bài thực hành

### Bài 1 — Tổng khớp nhưng lỗi vẫn tồn tại

Dùng dữ liệu mục 4:

1. Tính tổng từ tám dòng chi tiết, tổng năm header và lý do vì sao hai tổng bằng nhau.
2. Liệt kê các khóa `PASS`, `FAIL` và `NOT_EVALUATED` của rule `order_total`.
3. Tính failure rate trên các nhóm **đủ điều kiện so sánh** và coverage trên sáu khóa quan sát.
4. Nếu thêm rule “mỗi đơn bắt buộc có cả detail và header”, có bao nhiêu đơn **có ít nhất một lỗi**?
5. Vì sao `SUM(ABS(header_total − detail_total))` chỉ tính được ở các cặp có đủ dữ kiện, còn việc thiếu `O04/O06` phải có metric riêng?

### Bài 2 — Sai grain và duplicate

Đơn `O10` có ba dòng hàng giá trị thuần `100`, `80` và `20`; header `declared_total = 200`.

1. Điều gì xảy ra nếu JOIN header trực tiếp với ba dòng rồi tính `SUM(h.declared_total)`?
2. Nếu một dòng `line_id` bị nạp hai lần do retry, liệu `SUM` từ chi tiết có còn bằng 200 không? Phát hiện trùng bằng khóa nào?
3. Nếu bảng header có hai dòng cùng `(batch_id, source_system, order_id)` nhưng tổng đều 200, có nên lấy `MAX` hoặc `DISTINCT` rồi đánh PASS? Giải thích.
4. Nếu cả ba dòng hàng và header cùng nằm trong một bảng CDC nhiều phiên bản, quy tắc chốt snapshot cần cung cấp những trường và thứ tự xử lý nào?

### Bài 3 — Thiếu dữ liệu và SLA

Một batch theo manifest kỳ vọng **100 đơn**. Đến lúc đối soát, chỉ **90 đơn** có đủ chi tiết lẫn header, trong đó 85 khớp tiền và 5 lệch. Có thêm 6 đơn chỉ có chi tiết, 2 đơn chỉ có header; còn **2 đơn** không xuất hiện ở phía nào.

1. Tính failure rate trong 90 đơn đủ điều kiện, coverage trên 100 đơn kỳ vọng và số đơn chưa đánh giá.
2. Vì sao `FULL OUTER JOIN` không tìm ra 2 đơn vắng cả hai phía?
3. Đề xuất cách tạo `expected_order_keys` và chỉ số riêng cho missing-header/missing-detail; nếu số đơn ngoài manifest xuất hiện thì xử lý ra sao?
4. Nếu nguồn chi tiết đến muộn trong SLA, khi nào nên trả `NOT_EVALUATED` và khi nào cần cảnh báo hoặc chặn publish?

### Bài 4 — Viết SQL/Java

1. Viết PostgreSQL theo thứ tự: kiểm tra khóa → phân nhóm chi tiết → kiểm tra uniqueness header → `FULL OUTER JOIN` → phân loại lý do → tính metric.
2. Bổ sung vào Java `DetailSummaryReconciler` điều kiện **đúng một currency** ở cấp dòng và header; tạo test không thể đối soát `100 USD` với `100 VND`.
3. Thử các giá trị `NULL` ở `quantity` hoặc `unit_price` trong SQL, giải thích vì sao `SUM` có thể cho tổng phần còn lại và khi nào phải trả `NOT_EVALUATED`.
4. Thử tolerance `0.01` với hai số lệch đúng `0.01` và lệch `0.02`; nêu vai trò của quy tắc làm tròn.
5. Tạo hai ca `reproduce` và `re-evaluate` sau khi sửa công thức tính phí, kèm dữ liệu cần ghi để so sánh.

### Đáp án và gợi ý kiểm tra

**Bài 1:** tổng detail `550`, header `550`. `PASS = {O01,O02,O05}`, `FAIL = {O03}`, `NOT_EVALUATED = {O04,O06}`. Failure rate trong phần đánh giá được: `1/4 = 25%`; coverage trên sáu khóa quan sát: `4/6 ≈ 66,67%`. Nếu bộ rule còn coi thiếu một phía là lỗi hiện diện, ba đơn `O03/O04/O06` có vấn đề, tức `3/6 = 50%`. Nhưng lỗi thiếu counterpart không được tự biến thành `TOTAL_MISMATCH` có số tiền chênh đã xác minh.

**Bài 2:** JOIN chi tiết trực tiếp với header tạo ba hàng mang `declared_total=200`, nên `SUM(h.declared_total)=600`, sai so với 200. Phải aggregate detail trước; duplicate cần kiểm tra trên `(batch_id, source_system, order_id, line_id)` sau khi chọn đúng snapshot; hai header cùng grain là lỗi uniqueness, không dùng `MAX` che đi. Với CDC, cần version/order sự kiện, mốc hiệu lực, trạng thái tombstone và quy tắc tie-break ổn định.

**Bài 3:** tổng đủ điều kiện `90`, có `85 PASS`, `5 FAIL`, nên failure rate `5/90 ≈ 5,56%`. Coverage `90/100 = 90%`; **10 đơn chưa đánh giá** gồm 6 thiếu header, 2 thiếu detail và 2 vắng cả hai. Nếu hai phía khác kỳ/cutoff, không quy kết sai tiền trước khi hết thời gian cho phép, nhưng vẫn phải giám sát freshness và escalations theo SLA.

**Bài 4:** Với tolerance `0.01` và so `ABS(delta) <= 0.01`, chênh **đúng 0.01** là `PASS`; **0.02** là `FAIL`. Nếu giá trị chưa thống nhất scale/rounding, cần chuẩn hóa theo contract trước khi áp ngưỡng; không “sửa” dữ liệu bằng cách chọn tolerance đủ lớn để che lỗi.

## 12. Checklist triển khai đối soát chi tiết–tổng hợp

1. **Đúng grain:** xác định khóa từng dòng chi tiết, khóa đơn, khóa tổng hợp ngày và population kỳ vọng.
2. **Đúng phạm vi:** thống nhất batch, cutoff, trạng thái, nguồn, sản phẩm, tiền tệ, khoảng thời gian và phiên bản rule.
3. **Đúng công thức:** rõ số lượng, đơn giá, giảm giá, thuế/phí, hoàn tiền và cấp làm tròn; dùng `numeric/BigDecimal`.
4. **Dữ liệu đầu vào đủ tin cậy:** kiểm tra `NULL`, miền giá trị, duplicate, trạng thái và completeness trước khi `SUM`.
5. **JOIN không nhân bản:** aggregate chi tiết trước, kiểm tra header duy nhất, dùng `FULL OUTER JOIN` để phát hiện mồ côi.
6. **Phát hiện vắng toàn bộ:** đối chiếu manifest/expected keys, kiểm tra batch presence và completeness.
7. **Bốn trạng thái rõ ràng:** `PASS`, `FAIL`, `NOT_APPLICABLE` và `NOT_EVALUATED`; không coi kết quả chưa đánh giá là đạt.
8. **Metric có mẫu số đúng:** failure/pass rate trong phần so được, coverage trên tập kỳ vọng, sai lệch tuyệt đối, lỗi thiếu hai phía và số lượng ảnh hưởng.
9. **Giám sát được:** theo dõi biến động theo nguồn/khu vực/sản phẩm/kỳ; cảnh báo watermark, late data, duplicate và lỗi công thức.
10. **Sửa có kiểm soát:** giữ raw và lineage, reason code, owner, quality gate, quarantine, replay idempotent và lịch sử rule version.

**Ghi nhớ:** Nhất quán giữa bản ghi chi tiết và dữ liệu tổng hợp không có nghĩa là “hai tổng cuối cùng bằng nhau”. Hệ thống cần chứng minh **mỗi đối tượng ở đúng grain, đúng khóa, đúng phạm vi và đúng thời điểm** được tổng hợp theo cùng công thức, đồng thời xác định rõ đối tượng thiếu, trùng hoặc chưa đủ bằng chứng. Khi lưu cả sai lệch theo nhóm và độ bao phủ, DATA_QUALITY mới có thể phát hiện lỗi bị các tổng số triệt tiêu, xử lý bản ghi có vấn đề và kiểm soát pipeline SQL/Java đáng tin cậy.
