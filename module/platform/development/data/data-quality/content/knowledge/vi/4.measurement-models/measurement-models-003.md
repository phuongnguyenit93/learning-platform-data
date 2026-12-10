# Phân biệt tỷ lệ bản ghi lỗi và tỷ lệ lần kiểm tra thất bại

## 1. Vì sao hai tỷ lệ chất lượng dữ liệu có thể khác nhau?

Giả sử hệ thống giám sát **DATA_QUALITY** thông báo rằng **50% bản ghi có lỗi**, trong khi dashboard quy tắc lại ghi nhận **26,09% lượt kiểm tra thất bại**. Hai kết quả hoàn toàn có thể cùng đúng. Lý do là chúng sử dụng **đơn vị đếm và mẫu số khác nhau**:

- **Tỷ lệ bản ghi lỗi (record error rate):** phần trăm bản ghi có **ít nhất một** vi phạm chất lượng dữ liệu trong tập quy tắc đang xét.
- **Tỷ lệ lượt kiểm tra thất bại (check failure rate):** phần trăm các **lượt đánh giá quy tắc đã thực thi** trả về kết quả `FAIL`.

Một đơn hàng có thể vừa thiếu `customer_id`, vừa có số tiền âm và đến muộn. Nếu cả ba quy tắc được áp dụng, đơn hàng này góp **một bản ghi lỗi** nhưng tạo **ba lượt kiểm tra thất bại**. Nếu một quy tắc chỉ áp dụng cho đơn hàng trả góp, không phải mọi đơn hàng đều có số lượt đánh giá bằng nhau.

Trong chương **Mô hình đo lường**, bài học này giúp người học xác định đúng tử số và mẫu số; viết SQL/Java tính hai tỷ lệ; phân biệt kết quả `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`; đo độ bao phủ kiểm tra; tránh đếm trùng do retry; và dùng số đo để phát hiện bất thường, cô lập bản ghi lỗi, kiểm soát chất lượng pipeline.

> **Phạm vi thuật ngữ:** “lượt kiểm tra” ở đây là một quy tắc đánh giá **một bản ghi** trong một lần chạy và một phiên bản bộ quy tắc. Nếu một quy tắc đánh giá **toàn bộ tập dữ liệu** và chỉ trả về một kết quả, đó là *kiểm tra cấp dataset* với đơn vị đo riêng. Không trộn hai loại vào cùng mẫu số.

## 2. Xác định đơn vị quan sát trước khi tính toán

Giả sử batch `B-101` có tập bản ghi đầu vào `R` với `N` dòng. Mỗi dòng có `row_key` riêng để truy vết, ngay cả khi hai dòng mang cùng khóa nghiệp vụ `order_id`. Bộ quy tắc có thể bao gồm:

| Mã quy tắc | Chiều chất lượng | Nội dung kiểm tra | Cách áp dụng |
|---|---|---|---|
| `DQ-COMP` | Đầy đủ | Có `customer_id` bắt buộc. | Mọi đơn thuộc phạm vi. |
| `DQ-VALID` | Hợp lệ | `amount >= 0` và tiền tệ được hỗ trợ. | Các đơn thuộc loại giao dịch áp dụng. |
| `DQ-TIME` | Kịp thời | Độ trễ tiếp nhận không quá 30 phút. | Bản ghi có yêu cầu SLA tiếp nhận. |
| `DQ-UNIQ` | Duy nhất | Khóa nghiệp vụ không trùng trong snapshot. | Tính trên tập liên quan rồi gắn kết quả cho từng dòng. |
| `DQ-CONS` | Nhất quán | Tổng đơn khớp chi tiết theo công thức đã thống nhất. | Các đơn có đủ thông tin liên quan. |
| `DQ-ACC` | Chính xác | Giá trị khớp chứng từ hoặc nguồn đối soát đáng tin. | Các dòng đủ điều kiện đối soát, có độ bao phủ audit riêng. |

Như vậy, sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** đều có thể được theo dõi. Tuy nhiên, điều kiện hợp lệ về định dạng **không chứng minh** giá trị chính xác so với thực tế; độ trễ của dữ liệu cũng là vấn đề khác với sai nội dung.

### Các trạng thái kết quả cần phân biệt

| Trạng thái | Ý nghĩa | Tính vào mẫu số “lượt kiểm tra đã đánh giá”? |
|---|---|---|
| `PASS` | Quy tắc được áp dụng, đã thực thi và dữ liệu đạt. | **Có** |
| `FAIL` | Quy tắc được áp dụng, đã thực thi và dữ liệu không đạt. | **Có** |
| `NOT_APPLICABLE` | Theo hợp đồng, quy tắc không áp dụng cho dòng này. | **Không** |
| `NOT_EVALUATED` | Quy tắc đáng lẽ phải chạy nhưng chưa cho kết quả, ví dụ lỗi kỹ thuật. | **Không**, nhưng phải tính thiếu coverage |

Trường `NULL` trong dữ liệu nguồn **không tự động đồng nghĩa** với `NOT_APPLICABLE`. Ví dụ, thiếu khóa bắt buộc phải tạo `FAIL` trong quy tắc completeness; còn một quy tắc dành riêng cho hợp đồng trả góp có thể `NOT_APPLICABLE` trên đơn tiền mặt. Logic này cần được định nghĩa rõ trong data contract và version của bộ quy tắc.

## 3. Công thức và diễn giải

### 3.1. Tỷ lệ bản ghi lỗi

Gọi `E` là tập bản ghi **phân biệt** có ít nhất một lượt kiểm tra `FAIL` trong phạm vi quy tắc được công bố. Khi đó:

\[
\text{Record Error Rate}(\%)=100\times\frac{|E|}{N}
\]

**Tử số** là số `row_key` phân biệt có ≥ 1 lỗi. Một dòng vi phạm năm quy tắc vẫn chỉ được đếm **một** lần. **Mẫu số** là số bản ghi trong population đầu vào đã xác định (batch, nguồn, ngày, phiên bản snapshot), bao gồm cả dòng chưa có kết quả kiểm tra. Không được loại các dòng đưa vào quarantine rồi lấy tập “sạch” làm mẫu số.

Nếu `N = 0`, tỷ lệ là **không xác định (N/A)**; đồng thời cần kiểm tra manifest hoặc lịch batch để xem dữ liệu có bị thiếu không. Nếu một số dòng chưa được chạy các phép kiểm tra bắt buộc, có thể báo **record error rate quan sát được**, nhưng không được diễn giải những dòng chưa phát hiện lỗi là “đã đạt đầy đủ”.

### 3.2. Tỷ lệ lượt kiểm tra thất bại

Gọi `A` là tập các lượt đánh giá có kết quả `PASS` hoặc `FAIL`, và `F` là các lượt trong `A` trả về `FAIL`. Khi đó:

\[
\text{Check Failure Rate}(\%)=100\times\frac{|F|}{|A|}
\]

**Tử số** là số kết quả `FAIL` cấp cặp `(row_key, rule_id)`. **Mẫu số** là số lượt kiểm tra đã thực thi và phân loại được thành `PASS` hoặc `FAIL`. Không tính `NOT_APPLICABLE` và `NOT_EVALUATED` vào mẫu số này. Nếu `|A| = 0`, trả `N/A`.

Chỉ khi có `K` quy tắc đều áp dụng và được thực thi đúng **một lần cuối cùng** cho mọi dòng thì mới có `|A| = N × K`. Với các rule chỉ áp dụng có điều kiện, kiểm tra thiếu, batch trống hoặc lỗi job, không được lấy `N × K` thay cho số lượt có kết quả thật.

### 3.3. Các chỉ số liên quan nhưng không tương đương

| Chỉ số | Tử số | Mẫu số | Câu hỏi |
|---|---|---|---|
| **Record error rate** | Dòng có ít nhất một `FAIL` | Dòng đầu vào thuộc phạm vi | Bao nhiêu dòng bị ảnh hưởng? |
| **Check failure rate** | Lượt kiểm tra `FAIL` | Lượt `PASS` + `FAIL` | Bao nhiêu lượt đánh giá thất bại? |
| **Rule-specific failure rate** | Lượt `FAIL` của rule `q` | Lượt đã đánh giá của rule `q` | Quy tắc nào gây lỗi nhiều? |
| **Check coverage** | Lượt bắt buộc đã có `PASS`/`FAIL` | Lượt **kỳ vọng phải chạy** | Pipeline đã đo đủ chưa? |
| **Batch presence/volume** | Batch/dòng đã nhận | Batch/dòng dự kiến theo lịch, manifest | Có thiếu dữ liệu nguồn không? |
| **Technical execution failure rate** | Lần chạy kiểm tra lỗi kỹ thuật | Số lần chạy dự kiến | Công cụ giám sát có vận hành được không? |

Một job SQL gặp timeout là **lỗi kỹ thuật thực thi**; bản thân timeout không chứng minh dữ liệu vi phạm rule. Tách lỗi đo lường khỏi lỗi dữ liệu là điều kiện cần để chất lượng báo cáo có ý nghĩa.

## 4. Ví dụ tính toán với tám bản ghi

Batch có **8 bản ghi**, áp dụng ba quy tắc cấp dòng: `C` (đầy đủ), `V` (hợp lệ) và `T` (kịp thời). Rule `T` **không áp dụng** cho `r7`; tất cả lượt còn lại đều chạy xong.

| Bản ghi | C: Đầy đủ | V: Hợp lệ | T: Kịp thời | Dòng lỗi? | Lượt FAIL |
|---|---|---|---|---|---:|
| `r1` | PASS | PASS | PASS | Không | 0 |
| `r2` | **FAIL** | **FAIL** | PASS | Có | 2 |
| `r3` | PASS | **FAIL** | **FAIL** | Có | 2 |
| `r4` | PASS | PASS | PASS | Không | 0 |
| `r5` | **FAIL** | PASS | PASS | Có | 1 |
| `r6` | PASS | PASS | **FAIL** | Có | 1 |
| `r7` | PASS | PASS | NOT_APPLICABLE | Không, với các rule áp dụng | 0 |
| `r8` | PASS | PASS | PASS | Không | 0 |
| **Tổng** | **2 FAIL / 8 lượt** | **2 FAIL / 8 lượt** | **2 FAIL / 7 lượt** | **4 dòng lỗi / 8 dòng** | **6 FAIL / 23 lượt** |

**Record error rate:** `4 / 8 × 100 = 50%`. Có bốn dòng `r2, r3, r5, r6` bị ảnh hưởng; `r2` và `r3` không bị đếm hai lần dù mỗi dòng vi phạm hai quy tắc.

**Check failure rate:** `(2 + 2 + 2) / (8 + 8 + 7) × 100 = 6/23 × 100 ≈ 26,09%`. Trong 24 cặp bản ghi–quy tắc tiềm năng có **23** lượt đã đánh giá và **một** lượt `NOT_APPLICABLE`. Có `23 − 6 = 17` lượt `PASS`.

Tỷ lệ thất bại riêng: `C = 2/8 = 25%`, `V = 2/8 = 25%`, `T = 2/7 ≈ 28,57%`. Trung bình cộng ba tỷ lệ khoảng **26,19%**, không bằng tỷ lệ chung **26,09%**: mỗi rule có mẫu số khác nhau. Để gộp đúng, **cộng tử số và mẫu số trước khi chia**.

### Có thể check failure rate lớn hơn record error rate không?

**Có.** Giả sử 10 bản ghi được nhận, nhưng một rule chuyên biệt chỉ áp dụng cho 1 bản ghi; lượt kiểm tra duy nhất thất bại. Khi đó record error rate trên tập 10 dòng là **1/10 = 10%**, còn check failure rate của rule đó là **1/1 = 100%**. Vì vậy **không có quy luật tỷ lệ này luôn cao hơn tỷ lệ kia**; chúng khác đơn vị và phạm vi áp dụng.

Một thay đổi rule set cũng có thể làm tỷ lệ kiểm tra biến động mà chất lượng nguồn chưa đổi: bổ sung 20 quy tắc dễ đạt có thể làm mẫu số tăng mạnh, khiến check failure rate giảm dù số dòng lỗi giữ nguyên. Báo cáo xu hướng cần lưu `rule_set_version`.

## 5. Thiết kế dữ liệu để đếm đúng và có thể truy vết

Một mô hình tối thiểu tách tập bản ghi, các phép kiểm tra kỳ vọng và kết quả thực tế:

| Bảng logic | Đơn vị một hàng (grain) | Trường chính |
|---|---|---|
| `dq_run_rows` | Một bản ghi đầu vào trên mỗi `run_id` | `run_id`, `row_key`, `batch_id`, `source_system`. |
| `dq_expected_checks` | Một cặp dòng–rule dự kiến của một rule set | `run_id`, `row_key`, `rule_id`, `rule_set_version`, `applicable`. |
| `dq_check_results` | Kết quả **cuối cùng** của cặp dòng–rule | `run_id`, `row_key`, `rule_id`, `rule_set_version`, `outcome`, `checked_at`, `reason_code`. |
| `dq_run_metrics` | Tổng hợp theo run / dataset / scope | Số dòng, số dòng lỗi, lượt đã đánh giá, lượt FAIL, độ bao phủ. |

`row_key` phải phân biệt **từng dòng được nhận**, không sử dụng `order_id` làm khóa kỹ thuật nếu hai dòng trùng đơn cũng cần được phát hiện. Với luồng CDC nhiều phiên bản, grain phải chỉ rõ snapshot/sự kiện/phiên bản trước khi tính uniqueness.

Đặt **ràng buộc duy nhất** trên `(run_id, row_key, rule_id, rule_set_version)` của kết quả cuối cùng. Khi job thử lại cùng một phép kiểm tra ba lần, nên lưu lịch sử attempts riêng, sau đó chọn một kết quả cuối cùng theo chính sách rõ ràng; không được biến ba lần retry thành ba lỗi dữ liệu.

```mermaid
flowchart TD
    A["Dòng đầu vào: row_key duy nhất"] --> B["Quy tắc kỳ vọng + điều kiện áp dụng"]
    B --> C["Thực thi rule và ghi kết quả cuối cùng"]
    C --> D["PASS / FAIL / N/A / NOT_EVALUATED"]
    D --> E["Gom theo row_key có >= 1 FAIL"]
    D --> F["Đếm mọi lượt PASS và FAIL"]
    E --> G["Record error rate"]
    F --> H["Check failure rate"]
    B --> I["Tập expected checks"]
    D --> J["Lượt thực tế đã có kết quả"]
    I --> K["Check coverage"]
    J --> K
    G --> L["Quality gate, dashboard, điều tra và replay"]
    H --> L
    K --> L
```

**Quan trọng:** nếu dòng đầu vào bị bỏ qua hoàn toàn vì một lỗi pipeline, việc chỉ đếm trong `dq_check_results` sẽ khiến dòng đó biến mất khỏi mẫu số. Hãy lấy population từ `dq_run_rows` và đo coverage riêng.

## 6. PostgreSQL: tính hai tỷ lệ với dữ liệu minh họa

Đoạn SQL dưới đây chạy độc lập trong PostgreSQL, mô tả đúng bảng mục 4. CTE `checks` biến ba cột rule thành các hàng kết quả kiểm tra; `EXISTS` đếm số bản ghi lỗi đúng **một lần**:

```sql
WITH sample_rows(row_key, comp, valid, timely) AS (
    VALUES
        ('r1', 'PASS', 'PASS', 'PASS'),
        ('r2', 'FAIL', 'FAIL', 'PASS'),
        ('r3', 'PASS', 'FAIL', 'FAIL'),
        ('r4', 'PASS', 'PASS', 'PASS'),
        ('r5', 'FAIL', 'PASS', 'PASS'),
        ('r6', 'PASS', 'PASS', 'FAIL'),
        ('r7', 'PASS', 'PASS', 'NOT_APPLICABLE'),
        ('r8', 'PASS', 'PASS', 'PASS')
),
checks AS (
    SELECT s.row_key, x.rule_id, x.outcome
    FROM sample_rows AS s
    CROSS JOIN LATERAL (
        VALUES ('C', s.comp), ('V', s.valid), ('T', s.timely)
    ) AS x(rule_id, outcome)
),
totals AS (
    SELECT
        (SELECT COUNT(*) FROM sample_rows) AS input_rows,
        (SELECT COUNT(*)
         FROM sample_rows AS s
         WHERE EXISTS (
             SELECT 1 FROM checks AS c
             WHERE c.row_key = s.row_key AND c.outcome = 'FAIL'
         )) AS error_rows,
        COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL'))
            AS evaluated_checks,
        COUNT(*) FILTER (WHERE outcome = 'FAIL')
            AS failed_checks,
        COUNT(*) FILTER (WHERE outcome = 'NOT_APPLICABLE')
            AS not_applicable_checks
    FROM checks
)
SELECT
    input_rows, error_rows, evaluated_checks, failed_checks,
    not_applicable_checks,
    ROUND(100.0 * error_rows / NULLIF(input_rows, 0), 2)
        AS record_error_rate_pct,
    ROUND(100.0 * failed_checks / NULLIF(evaluated_checks, 0), 2)
        AS check_failure_rate_pct
FROM totals;
```

Kết quả kỳ vọng:

| input_rows | error_rows | evaluated_checks | failed_checks | not_applicable_checks | record_error_rate_pct | check_failure_rate_pct |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 4 | 23 | 6 | 1 | 50,00 | 26,09 |

## 7. PostgreSQL: tính trên dữ liệu pipeline thực

Giả định:

- `dq_run_rows` có một dòng duy nhất cho mỗi `(run_id, row_key)`;
- `dq_check_results` có một kết quả cuối cho mỗi `(run_id, row_key, rule_id, rule_set_version)` và `outcome` thuộc bốn trạng thái đã định nghĩa;
- tham số `:run_id` và `:rule_set_version` được truyền từ scheduler/job;
- tất cả kết quả kiểm tra đều tham chiếu dòng đầu vào hợp lệ.

```sql
WITH population AS (
    SELECT row_key
    FROM dq_run_rows
    WHERE run_id = :run_id
),
results AS (
    SELECT row_key, rule_id, outcome
    FROM dq_check_results
    WHERE run_id = :run_id
      AND rule_set_version = :rule_set_version
),
by_row AS (
    SELECT
        p.row_key,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome IN ('PASS', 'FAIL')
        ) AS evaluated_checks,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'FAIL'
        ) AS failed_checks,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_checks,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'NOT_EVALUATED'
        ) AS not_evaluated_checks
    FROM population AS p
    LEFT JOIN results AS r ON r.row_key = p.row_key
    GROUP BY p.row_key
)
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (WHERE failed_checks > 0) AS error_rows,
    COALESCE(SUM(evaluated_checks), 0) AS evaluated_checks,
    COALESCE(SUM(failed_checks), 0) AS failed_checks,
    COALESCE(SUM(not_applicable_checks), 0) AS not_applicable_checks,
    COALESCE(SUM(not_evaluated_checks), 0) AS not_evaluated_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE failed_checks > 0)
        / NULLIF(COUNT(*), 0), 2
    ) AS record_error_rate_pct,
    ROUND(
        100.0 * SUM(failed_checks)
        / NULLIF(SUM(evaluated_checks), 0), 2
    ) AS check_failure_rate_pct
FROM by_row;
```

**Những điểm phải kiểm tra khi tích hợp:**

1. `LEFT JOIN` từ population giữ cả dòng **chưa có kết quả rule** trong mẫu số record error rate. Nếu chỉ query bảng kết quả, tỷ lệ trên batch sẽ bị sai.
2. Nếu kết quả trùng do retry, số lượt `FAIL` sẽ bị đếm dư. Cần ràng buộc uniqueness hoặc bảng kết quả cuối đã được chọn.
3. `NOT_EVALUATED` chỉ được đếm ở truy vấn này **nếu tồn tại hàng kết quả với trạng thái đó**. Quy tắc kỳ vọng mà không có hàng kết quả phải được phát hiện ở bước coverage.
4. Batch rỗng cho `input_rows = 0` và `record_error_rate_pct = NULL`; không có lượt đánh giá cho `check_failure_rate_pct = NULL`. Không tự chuyển `NULL` thành `0` hoặc `100`.
5. Nếu một bản ghi có nhiều lỗi, `COUNT(*) FILTER (WHERE failed_checks > 0)` chỉ tăng một lần. Số lượt FAIL vẫn giữ nguyên để điều tra sâu theo rule.

### 7.1. Độ bao phủ các phép kiểm tra bắt buộc

Giả sử `dq_expected_checks` chứa một cặp dòng–quy tắc theo `run_id` và `rule_set_version`; `applicable = TRUE` chỉ những lượt **bắt buộc đánh giá**. So sánh danh sách này với kết quả cuối:

```sql
WITH expected AS (
    SELECT row_key, rule_id
    FROM dq_expected_checks
    WHERE run_id = :run_id
      AND rule_set_version = :rule_set_version
      AND applicable = TRUE
),
actual AS (
    SELECT row_key, rule_id, outcome
    FROM dq_check_results
    WHERE run_id = :run_id
      AND rule_set_version = :rule_set_version
)
SELECT
    COUNT(*) AS expected_applicable_checks,
    COUNT(*) FILTER (
        WHERE a.outcome IN ('PASS', 'FAIL')
    ) AS evaluated_checks,
    COUNT(*) FILTER (
        WHERE a.outcome IS NULL
           OR a.outcome NOT IN ('PASS', 'FAIL')
    ) AS missing_or_unevaluated_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE a.outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS check_coverage_pct
FROM expected AS e
LEFT JOIN actual AS a
  ON a.row_key = e.row_key
 AND a.rule_id = e.rule_id;
```

Truy vấn giả định **khóa duy nhất** ở cả `expected` và `actual`. Nếu xuất hiện kết quả ngoài danh sách expected, cần cảnh báo **orphan result**; không tự cộng chúng vào coverage. Khi không có lượt expected nào, coverage là `N/A`, không phải 100%.

### 7.2. Thống kê theo từng rule

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL'))
        AS evaluated_checks,
    COUNT(*) FILTER (WHERE outcome = 'FAIL')
        AS failed_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS failure_rate_pct
FROM dq_check_results
WHERE run_id = :run_id
  AND rule_set_version = :rule_set_version
GROUP BY rule_id
ORDER BY failed_checks DESC, rule_id;
```

Dashboard nên hiện **số lượt đã đánh giá** cùng với tỷ lệ. Quy tắc có 1/2 lượt thất bại (50%) tác động khác với quy tắc có 10.000/100.000 lượt thất bại (10%). Chỉ số rule-specific cũng cần gắn chiều chất lượng, mức nghiêm trọng và owner.

## 8. Java 17: hai tỷ lệ từ tập dòng và kết quả cuối

Hàm dưới đây nhận **toàn bộ khóa dòng đầu vào** và các kết quả rule cuối cùng, từ đó đếm bản ghi bị lỗi bằng một `Set`, đếm số lượt thất bại và bỏ các trạng thái không được đánh giá khỏi mẫu số. Nó cũng từ chối cặp dòng–rule trùng nhau để tránh lỗi đếm retry.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

public final class QualityRateCalculator {
    public enum Outcome {
        PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED
    }

    public record Check(
        String rowKey, String ruleId, Outcome outcome
    ) {}

    private record CheckKey(String rowKey, String ruleId) {}

    public record Metrics(
        long inputRows,
        long errorRows,
        long evaluatedChecks,
        long failedChecks,
        long notApplicableChecks,
        long notEvaluatedChecks,
        OptionalDouble recordErrorRatePct,
        OptionalDouble checkFailureRatePct
    ) {}

    private static OptionalDouble percent(long numerator, long denominator) {
        return denominator == 0
            ? OptionalDouble.empty()
            : OptionalDouble.of(100.0 * numerator / denominator);
    }

    public static Metrics calculate(
        Set<String> inputRowKeys,
        List<Check> finalChecks
    ) {
        Objects.requireNonNull(inputRowKeys);
        Objects.requireNonNull(finalChecks);

        Set<CheckKey> uniqueChecks = new HashSet<>();
        Set<String> errorRows = new HashSet<>();
        long evaluated = 0;
        long failed = 0;
        long notApplicable = 0;
        long notEvaluated = 0;

        for (Check check : finalChecks) {
            Objects.requireNonNull(check);
            Objects.requireNonNull(check.rowKey());
            Objects.requireNonNull(check.ruleId());
            Objects.requireNonNull(check.outcome());

            if (!inputRowKeys.contains(check.rowKey())) {
                throw new IllegalArgumentException(
                    "Result outside input population: " + check.rowKey());
            }
            if (!uniqueChecks.add(
                    new CheckKey(check.rowKey(), check.ruleId()))) {
                throw new IllegalArgumentException(
                    "Duplicate final check for row/rule");
            }

            switch (check.outcome()) {
                case PASS -> evaluated++;
                case FAIL -> {
                    evaluated++;
                    failed++;
                    errorRows.add(check.rowKey());
                }
                case NOT_APPLICABLE -> notApplicable++;
                case NOT_EVALUATED -> notEvaluated++;
            }
        }

        return new Metrics(
            inputRowKeys.size(),
            errorRows.size(),
            evaluated,
            failed,
            notApplicable,
            notEvaluated,
            percent(errorRows.size(), inputRowKeys.size()),
            percent(failed, evaluated)
        );
    }
}
```

Đối với bảng mục 4, đầu vào gồm tám `rowKey` và 24 kết quả cặp dòng–rule cho kết quả: `inputRows = 8`, `errorRows = 4`, `evaluatedChecks = 23`, `failedChecks = 6`, `notApplicableChecks = 1`. `OptionalDouble.empty()` biểu diễn mẫu số bằng 0; khi xuất báo cáo cần chuyển sang `NULL` hoặc `N/A` theo hợp đồng giao diện.

**Giới hạn của ví dụ:** hàm chỉ tổng hợp các **lượt đã có bản ghi kết quả**, chưa phát hiện rule bắt buộc **hoàn toàn thiếu hàng kết quả**. Để tính coverage, phải truyền danh sách expected checks hoặc đối soát bằng SQL ở mục 7.1. Trong thực tế, lọc theo `run_id`, `rule_set_version` trước khi gọi hàm; với dữ liệu lớn, ưu tiên tổng hợp bằng SQL/stream processor thay vì giữ toàn bộ lịch sử trong RAM.

## 9. Diễn giải theo nguồn, sản phẩm, khu vực và thời gian

Khi phân nhóm đánh giá, tỷ lệ toàn bộ có thể che một nguồn bị lỗi nặng. Ví dụ:

| Nguồn | Dòng đầu vào | Dòng lỗi | Record error rate | Lượt đã đánh giá | Lượt FAIL | Check failure rate |
|---|---:|---:|---:|---:|---:|---:|
| `WEB` | 8.000 | 1.600 | 20,00% | 24.000 | 2.000 | 8,33% |
| `POS` | 2.000 | 100 | 5,00% | 4.000 | 150 | 3,75% |
| **Tổng** | **10.000** | **1.700** | **17,00%** | **28.000** | **2.150** | **7,68%** |

**Không** lấy trung bình cộng `20%` và `5%` để ra record error rate toàn bộ; cần lấy `(1.600+100)/(8.000+2.000) = 17%`. Cũng không lấy trung bình đơn giản hai check failure rate; phải dùng `2.150/28.000 ≈ 7,68%`.

Số rule áp dụng cho các nguồn có thể khác nhau. Chẳng hạn `POS` chỉ chạy hai chiều còn `WEB` chạy ba chiều thì một check failure rate thấp hơn có thể phản ánh **coverage thấp hơn**, không có nghĩa chất lượng thật sự tốt hơn. Khi chia theo sản phẩm hoặc khu vực, phải xác định **grain**: một đơn hàng gồm nhiều dòng sản phẩm sẽ bị đếm lại nếu gán toàn bộ đơn cho mỗi mặt hàng. Muốn tổng hợp các nhóm không chồng lấn, cân nhắc grain **dòng đơn** hoặc có quy tắc phân bổ rõ ràng.

### Theo dõi biến động khi thay đổi bộ quy tắc

Giả sử hôm qua chạy ba rule, hôm nay bổ sung mười rule mà hầu hết đều đạt. Tỷ lệ lượt kiểm tra thất bại có thể giảm chỉ vì **mẫu số tăng**, dù không có bản ghi nào được sửa. Ngược lại, khi thêm rule phát hiện lỗi trước đây bị bỏ sót, tỷ lệ dòng lỗi có thể tăng dù dữ liệu nguồn không thay đổi.

Để so sánh qua thời gian, luôn lưu `dataset_id`, `run_id`, `batch_id`, `rule_set_version`, danh sách rule đang hoạt động, điều kiện áp dụng, số dòng đầu vào, tử số/mẫu số, độ bao phủ và thời điểm chạy. Nên so cùng loại nguồn, mùa vụ, khung giờ hoặc sản phẩm nếu đặc tính nguồn khác nhau.

## 10. Dùng hai tỷ lệ trong giám sát và quality gate

Hai chỉ số nên được dùng **kết hợp với nhau**, cùng số lượng lỗi, mức nghiêm trọng, độ mới dữ liệu và coverage. Ví dụ chính sách minh họa:

| Điều kiện | Ý nghĩa | Phản ứng có thể chọn |
|---|---|---|
| Bất kỳ dòng nào thiếu khóa giao dịch hoặc trùng khóa không giải quyết được | Lỗi nghiêm trọng dù tỷ lệ thấp. | Quarantine/chặn công bố phần liên quan, điều tra nguồn. |
| Record error rate tổng vượt 2% | Tỷ lệ dòng bị ảnh hưởng đáng kể. | Cảnh báo owner và drill down theo nguồn/nhóm. |
| Check failure rate của một rule quan trọng vượt 5% | Quy tắc đó có vấn đề trên các lượt đã chạy. | Điều tra nguyên nhân theo `rule_id`. |
| Check coverage bắt buộc dưới 100% | Không đủ bằng chứng chất lượng. | Không đánh dấu batch “đã đánh giá đủ”; xem tình trạng job. |
| Batch không có dữ liệu đúng lịch | Thiếu dữ liệu, kể cả không thấy lượt `FAIL`. | Cảnh báo volume/freshness, kiểm tra ingestion và manifest. |

Ngưỡng trên chỉ để thực hành; cần điều chỉnh theo SLA, độ quan trọng của dữ liệu, chi phí sai sót và khả năng xử lý. Một dòng sai trong giao dịch tiền lớn có thể nghiêm trọng hơn nhiều dòng thiếu mô tả không bắt buộc.

**Quy trình phản ứng:**

1. Xác nhận population, phiên bản rule, sự hiện diện của batch và độ bao phủ; loại trừ lỗi hạ tầng làm thiếu phép kiểm tra.
2. Dùng **record error rate** để định lượng số dòng chịu ảnh hưởng; dùng **check failure rate theo rule** để tìm kiểu lỗi nổi bật.
3. Truy nguyên `row_key`, `rule_id`, `reason_code`, batch và hệ thống nguồn; bảo vệ dữ liệu nhạy cảm, tránh đổ payload cá nhân vào log công khai.
4. Phân loại lỗi nguồn, lỗi mapping, lỗi tính toán hay lỗi giám sát; phân công owner phù hợp.
5. Sửa có kiểm soát, chạy lại (replay) **idempotent**, đối soát số dòng và số lượt, tránh tạo bản ghi trùng do tái xử lý.
6. Theo dõi lại bản công bố, dữ liệu đến muộn, coverage và tỷ lệ theo từng chiều chất lượng trước khi đóng sự cố.

Một chỉ số phụ giúp đánh giá mức **chồng lấn vi phạm**:

\[
\text{Failures per affected record}
=\frac{\text{số lượt FAIL}}{\text{số bản ghi có ít nhất một FAIL}}
\]

Ở ví dụ tám dòng: `6/4 = 1,5` lượt FAIL trên một dòng lỗi. Chỉ số này không trực tiếp nói lên mức nghiêm trọng vì chịu ảnh hưởng bởi số lượng và cách chia nhỏ rule; nếu không có dòng lỗi, phép chia không xác định.

## 11. Các sai lầm thường gặp

| Sai lầm | Tại sao sai | Cách khắc phục |
|---|---|---|
| `COUNT(FAIL)/COUNT(rows)` rồi gọi là tỷ lệ bản ghi lỗi | Một dòng lỗi nhiều rule có thể khiến kết quả vượt 100%. | Đếm dòng phân biệt có ≥ 1 `FAIL`. |
| Dùng số dòng trong bảng kết quả làm population | Dòng không được kiểm tra sẽ biến mất. | Dùng bảng bản ghi đầu vào và `LEFT JOIN`. |
| Đếm mỗi lần retry là một lỗi dữ liệu | Cùng một lỗi bị đếm lặp. | Chọn kết quả cuối duy nhất theo run/dòng/rule/version. |
| Xem `NOT_APPLICABLE` là `PASS` | Làm mẫu số lượt đánh giá phình to, tỷ lệ `FAIL` thấp giả. | Loại khỏi lượt đã đánh giá; theo dõi applicability riêng. |
| Xem `NOT_EVALUATED` là `PASS` | Che giấu thiếu coverage. | Đối chiếu expected checks và cảnh báo incomplete. |
| Cộng tỷ lệ của nhiều rule để ra tỷ lệ dòng lỗi | Dòng có nhiều lỗi bị đếm nhiều lần. | Tính theo `row_key` và bộ quy tắc đang xét. |
| Trung bình tỷ lệ nguồn mà không cân theo mẫu số | Phản ánh sai quy mô thực tế. | Tổng tử số / tổng mẫu số ở cùng grain. |
| Trộn rule cấp dataset với rule cấp dòng | Không có mẫu số/đơn vị nhất quán. | Tách `rule_scope` và đo riêng. |
| Thấy `0` lỗi khi batch không có dòng rồi báo đạt | Không có dữ liệu để kết luận. | Trả `N/A`, kiểm tra batch presence và volume. |
| Chỉ báo phần trăm mà bỏ số lượng và severity | Có thể đánh giá sai tác động thật. | Hiện cả numerator, denominator, coverage, rule và owner. |

## 12. Thực hành

### Bài 1 — Một dòng có nhiều lỗi

Batch có **10 dòng** và **4 rule**, tất cả rule chạy đủ trên tất cả dòng. Có ba dòng lỗi: `a` vi phạm 3 rule; `b` vi phạm 2 rule; `c` vi phạm 1 rule. Bảy dòng còn lại đều `PASS`.

**Yêu cầu:** tính record error rate, check failure rate, số lượt `FAIL` trung bình trên một dòng bị ảnh hưởng; giải thích vì sao `6/10` không phải tỷ lệ bản ghi lỗi.

### Bài 2 — Thiếu kiểm tra

Batch có **100 dòng**, mỗi dòng phải chạy **2 quy tắc bắt buộc**. Pipeline chỉ thu được kết quả `PASS`/`FAIL` của **150** trong tổng **200** lượt kỳ vọng; có **15** lượt `FAIL` trên **12** bản ghi phân biệt.

**Yêu cầu:** tính hai tỷ lệ quan sát được và coverage; giải thích vì sao không thể chứng nhận 88 dòng còn lại là hoàn toàn sạch.

### Bài 3 — Viết SQL/Java

1. Từ mô hình `dq_run_rows` và `dq_check_results`, viết SQL trả về `input_rows`, `error_rows`, `evaluated_checks`, `failed_checks`, record error rate và check failure rate theo từng `run_id`.
2. Viết truy vấn tìm các dòng có **ít nhất hai** rule `FAIL`, gắn mã nguồn và mã rule để điều tra.
3. Nâng cấp `QualityRateCalculator` để nhận tập expected checks; trả `OptionalDouble.empty()` cho coverage nếu không có lượt nào được kỳ vọng.
4. Một rule accuracy chỉ chạy khi có chứng từ đối soát: mô tả cách xác định `applicable` và vì sao phải công bố thêm tỷ lệ bao phủ đối soát.
5. Một batch có `input_rows = 0` nhưng không có `FAIL`: quy trình giám sát phải báo trạng thái gì?

### Đáp án đối chiếu

**Bài 1:** tổng lượt đã đánh giá `10 × 4 = 40`; tổng `FAIL = 3+2+1 = 6`. Record error rate `3/10 = 30%`; check failure rate `6/40 = 15%`; số lượt FAIL mỗi dòng bị ảnh hưởng `6/3 = 2`. `6/10 = 60%` biểu thị **lượt FAIL trên 100 dòng**, là đơn vị đo khác, không phải tỷ lệ dòng có lỗi.

**Bài 2:** check failure rate `15/150 = 10%`; record error rate quan sát được `12/100 = 12%`; coverage `150/200 = 75%`. Có **50** lượt bắt buộc chưa trả kết quả; các dòng chưa quan sát thấy lỗi có thể vẫn chưa được kiểm tra đủ. Chỉ khi coverage đạt hoặc có ngoại lệ được chấp thuận mới có cơ sở chứng nhận dữ liệu theo policy.

**Bài 3:** tìm dòng nhiều lỗi bằng `GROUP BY row_key HAVING COUNT(*) FILTER (WHERE outcome='FAIL') >= 2`, nhưng trước đó phải lọc `run_id` và `rule_set_version`. Với accuracy, mẫu số lượt check đã đánh giá là số dòng **được audit**; tỷ lệ bao phủ audit dùng số dòng được kiểm chứng / tổng dòng thuộc tập dự kiến đối soát. Batch rỗng cần cảnh báo volume/batch presence và trả `N/A` cho tỷ lệ không có mẫu số.

## 13. Checklist đưa vào vận hành

1. **Xác định grain**: dòng nguồn, dòng nghiệp vụ, event hay dataset; không trộn số lượt retry và lượt rule.
2. **Giữ population nguyên vẹn**: lưu số dòng đầu vào trước khi lọc lỗi và kết quả quarantine.
3. **Phiên bản hóa rule set**: lưu `run_id`, `rule_id`, `rule_set_version` và điều kiện applicability.
4. **Phân biệt kết quả**: `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`, timeout và lỗi hạ tầng.
5. **Đo coverage**: đối chiếu kết quả thực tế với lượt bắt buộc kỳ vọng, bao gồm lượt hoàn toàn thiếu.
6. **Lưu tử số và mẫu số**: tổng hợp có trọng số, drill down theo nguồn/sản phẩm/khu vực và mức nghiêm trọng.
7. **Kết nối giám sát pipeline**: theo dõi volume, freshness, tỷ lệ lỗi, trạng thái job, xử lý bản ghi lỗi và replay idempotent.

**Ghi nhớ:** **Tỷ lệ bản ghi lỗi** trả lời câu hỏi *“Bao nhiêu dòng bị ảnh hưởng ít nhất một lần?”*; **tỷ lệ lượt kiểm tra thất bại** trả lời *“Bao nhiêu phép đánh giá đã thực hiện trả về FAIL?”*. Cần công bố cả hai cùng **độ bao phủ, số lượng tuyệt đối, bộ quy tắc và phạm vi đo** để đưa ra quyết định chất lượng dữ liệu đáng tin cậy.
