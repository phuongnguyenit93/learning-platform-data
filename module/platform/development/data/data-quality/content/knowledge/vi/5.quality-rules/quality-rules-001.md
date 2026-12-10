# Chuyển tiêu chí nghiệp vụ thành quy tắc kiểm tra

## 1. Từ mong đợi nghiệp vụ đến điều kiện có thể đánh giá

Một nhóm kinh doanh thường phát biểu mong đợi bằng ngôn ngữ tự nhiên:

> “Báo cáo doanh thu phải dùng đơn hàng đầy đủ, đúng tiền, không trùng và cập nhật kịp thời.”

Phát biểu này mô tả **mục tiêu** nhưng chưa đủ để triển khai thành mã kiểm tra. Kỹ sư dữ liệu vẫn cần biết “đầy đủ” là những trường nào, “đúng tiền” đối chiếu với nguồn nào, “không trùng” theo khóa và thời gian nào, “kịp thời” là bao nhiêu phút, và lỗi sẽ khiến pipeline dừng hay chỉ cảnh báo.

**Quy tắc chất lượng dữ liệu (Data Quality Rule)** là một phép kiểm tra có định nghĩa, phạm vi và cách xử lý rõ ràng, có thể trả lời một câu hỏi cụ thể bằng bằng chứng có thể tái hiện. Trong module **DATA_QUALITY**, quy tắc cần phản ánh cả sáu chiều: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Kiểm tra kiểu dữ liệu hay regex là một phần của quy tắc hợp lệ, nhưng một dữ liệu đúng kiểu vẫn có thể sai tiền, bị trùng hoặc đến muộn.

Ví dụ, thay vì “đơn hàng phải có thông tin khách”, có thể viết:

**“Với các đơn loại REGISTERED trong snapshot ngày báo cáo, customer_id sau loại khoảng trắng biên phải khác rỗng; mọi vi phạm được cách ly và phải có mã lỗi DQ-ORD-003.”**

Phát biểu thứ hai xác định **đối tượng, điều kiện áp dụng, phép đánh giá và phản ứng khi lỗi**, nên có thể triển khai thống nhất bằng SQL hoặc Java.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Tách một tiêu chí nghiệp vụ mơ hồ thành những quy tắc kiểm tra nhỏ, có thể kiểm thử.
2. Xác định grain, khóa nghiệp vụ, nguồn tham chiếu, trường hợp ngoại lệ và mẫu số của mỗi quy tắc.
3. Định nghĩa kết quả `PASS`, `FAIL`, `NOT_APPLICABLE` và `NOT_EVALUATED`.
4. Xây dựng rule catalog có phiên bản, chủ sở hữu, ngưỡng, độ nghiêm trọng và hành động khi vi phạm.
5. Viết SQL/Java thực thi quy tắc, tổng hợp chỉ số và gắn vào quality gate của pipeline.
6. Đề xuất bộ ca kiểm thử bao gồm null, biên, bản ghi trùng, đến muộn và trường hợp không đủ dữ liệu đối soát.

## 2. Quy trình chuyển đổi tiêu chí thành quy tắc

Một luồng triển khai thực tế gồm các bước:

```mermaid
flowchart TD
    A["Tiêu chí nghiệp vụ: dữ liệu nào dùng để quyết định gì?"] --> B["Xác định dữ liệu, grain, population, SLA"]
    B --> C["Làm rõ định nghĩa, ngoại lệ, nguồn tham chiếu"]
    C --> D["Tách thành các quy tắc nguyên tử"]
    D --> E["Định nghĩa PASS / FAIL / N/A / chưa đánh giá"]
    E --> F["Chọn số đo, ngưỡng và severity"]
    F --> G["Chọn hành động: cảnh báo / quarantine / chặn publish"]
    G --> H["Cài SQL / Java, kiểm thử và phiên bản hóa"]
    H --> I["Giám sát, điều tra, phản hồi về nguồn"]
    I -. "Điều chỉnh quy tắc theo bằng chứng" .-> C
```

| Bước | Câu hỏi cần chốt | Đầu ra cụ thể |
|---|---|---|
| **1. Mục đích sử dụng** | Báo cáo, API hoặc quyết định nào phụ thuộc dữ liệu? | Consumer, độ quan trọng và mức sai lệch chấp nhận được. |
| **2. Phạm vi** | Mỗi dòng là đơn hàng, dòng hàng hay phiên bản sự kiện? Kiểm tra ở thời điểm nào? | Dataset, grain, population, batch/window. |
| **3. Ngữ nghĩa** | Trường nào bắt buộc? Giá trị nào là hợp lệ? Đối chiếu với cái gì? | Data contract, khóa, đơn vị, từ điển và ngoại lệ. |
| **4. Điều kiện** | Kết quả đạt/trượt được quyết định bằng biểu thức nào? | Rule ID, điều kiện, dữ liệu tham chiếu. |
| **5. Đo lường** | Đếm lỗi theo dòng hay lượt kiểm tra? Mẫu số nào? | Metric, coverage, ngưỡng, SLA/SLO. |
| **6. Phản ứng** | Lỗi nào chặn, lỗi nào cảnh báo? Ai sửa? | Severity, owner, quarantine/gate, runbook. |
| **7. Vận hành** | Có thể tái hiện và so sánh qua các lần chạy không? | Rule version, kiểm thử, log kết quả, dashboard. |

Một quy tắc được coi là triển khai được khi hai người độc lập, sử dụng cùng dữ liệu và cùng phiên bản quy tắc, có thể thu được **kết quả tương đương**. Điều này đòi hỏi tránh những cụm mơ hồ như “đủ mới”, “giá trị hợp lý”, “trùng bất thường” nếu chưa có tiêu chí định lượng hoặc quy trình xác minh.

## 3. Ví dụ xuyên suốt: dữ liệu đơn hàng

Giả sử doanh nghiệp nhận đơn bán hàng từ `WEB`, `POS` và `PARTNER`. Báo cáo doanh thu cuối ngày sử dụng bảng snapshot `staging_orders`. Để dễ học, mỗi dòng của bảng này biểu diễn **một đơn đang được ghi nhận trong một batch**. Các cột minh họa:

| Cột | Ý nghĩa | Lưu ý |
|---|---|---|
| `batch_id` | Mã batch tiếp nhận. | Dùng xác định phạm vi đo và replay. |
| `ingest_row_id` | ID kỹ thuật riêng của từng dòng nhận. | Hai bản ghi trùng đơn vẫn có hai ID riêng. |
| `source_system` | Nguồn phát sinh đơn. | Chuẩn hóa theo danh mục nguồn. |
| `order_id` | Mã đơn hàng trong nguồn. | Khóa nghiệp vụ ghép với `source_system`. |
| `order_type` | `REGISTERED` hoặc `GUEST`. | Quyết định `customer_id` có bắt buộc không. |
| `customer_id` | Mã khách hàng có tài khoản. | Bắt buộc với `REGISTERED`, không áp dụng với `GUEST`. |
| `total_amount` | Tổng tiền đơn theo quy tắc kế toán đã thống nhất. | Ví dụ minh họa dùng `numeric`, không dùng số thực dấu phẩy động cho tiền. |
| `currency` | Mã tiền tệ. | Ví dụ này giả định chỉ cho phép `VND`. |
| `items_amount` | Tổng trước giảm giá của các dòng hàng đã tính. | Cần bảo đảm nguồn tổng hợp không tự làm mất dòng. |
| `discount_amount` | Tổng giảm giá. | Không được âm theo contract ví dụ. |
| `tax_amount` | Tổng thuế. | Xác định đã gồm trong `total_amount` hay chưa. |
| `shipping_fee` | Phí vận chuyển. | Được cộng vào tổng theo giả định ví dụ. |
| `source_updated_at` | Thời điểm nguồn cập nhật đơn. | Dùng đo độ trễ nhận, chuẩn hóa múi giờ. |
| `ingested_at` | Thời điểm pipeline tiếp nhận. | Do ingestion ghi, không lấy từ đồng hồ ứng dụng người dùng. |

**Giả định nghiệp vụ cho bài này:** dữ liệu là các đơn bán thông thường, không gồm hoàn tiền; `total_amount` không âm; công thức tổng là `items_amount − discount_amount + tax_amount + shipping_fee`; đơn `REGISTERED` phải có `customer_id`. Giới hạn thời gian nhận là **30 phút**; sai lệch tiền được phép **tối đa 0,01 đơn vị** do làm tròn đã thống nhất. Các giả định này chỉ phục vụ minh họa, phải thay theo hợp đồng thực tế trước khi chạy trong sản xuất.

### Khóa và phạm vi uniqueness

Trong **một snapshot batch**, cặp `(source_system, order_id)` phải duy nhất. Vì thế hai dòng có cùng cặp khóa trong cùng `batch_id` đều phải được đánh dấu vi phạm, dù các trường khác nhau. Không dùng `ingest_row_id` làm khóa nghiệp vụ để kiểm tra trùng: nó vốn khác nhau cho mọi dòng được nhận.

Nếu hệ thống nguồn gửi nhiều sự kiện CDC hợp lệ trên cùng đơn, rule uniqueness phải đổi **grain**: ví dụ duy nhất theo `(source_system, order_id, event_version)` hoặc chọn bản hiện hành rồi mới kiểm tra. Lấy rule của snapshot áp cho toàn bộ lịch sử sự kiện sẽ tạo lỗi giả.

## 4. Chuyển sáu chiều chất lượng thành các rule nguyên tử

Một yêu cầu có thể tạo ra **nhiều rule** để biết chính xác nguyên nhân lỗi:

| Yêu cầu nghiệp vụ | Chiều DQ | Rule có thể thực thi | Cấp đo / nguồn đối soát |
|---|---|---|---|
| Mọi đơn phải có mã đơn. | Đầy đủ | `DQ-ORD-001`: `order_id` không null/chuỗi trắng. | Mỗi dòng đầu vào. |
| Mã khách bắt buộc cho đơn có tài khoản. | Đầy đủ | `DQ-ORD-002`: chỉ với `REGISTERED`, `customer_id` không rỗng. | Mỗi dòng thuộc population áp dụng. |
| Loại đơn phải nằm trong danh mục. | Hợp lệ | `DQ-ORD-003`: `order_type IN ('REGISTERED','GUEST')`. | Mỗi dòng; lỗi loại đơn phải ghi nhận rõ. |
| Số tiền bán hợp lệ. | Hợp lệ | `DQ-ORD-004`: `total_amount >= 0` và `currency = 'VND'`. | Mỗi dòng bán theo contract. |
| Không được tính doanh thu hai lần cho cùng đơn. | Duy nhất | `DQ-ORD-005`: `(source_system, order_id)` không trùng trong snapshot. | Tập batch trước khi gắn cờ cho từng dòng. |
| Tổng tiền khớp các thành phần. | Nhất quán | `DQ-ORD-006`: chênh lệch so với công thức tổng không quá 0,01. | Mỗi đơn có đủ thành phần; không chứng minh số tiền là đúng thực tế. |
| Đơn đến đủ nhanh để đưa vào dashboard. | Kịp thời | `DQ-ORD-007`: `0 <= ingested_at − source_updated_at <= 30 phút`. | Mỗi thay đổi đơn; thêm rule freshness công bố ở cấp dataset. |
| Tiền khớp chứng từ đã xác nhận. | Chính xác | `DQ-ORD-008`: số tiền khớp chứng từ tham chiếu có thẩm quyền. | Chỉ các đơn có chứng từ được đối soát; đo coverage riêng. |
| Nguồn phải gửi đủ batch hằng ngày. | Đầy đủ / vận hành | `DQ-BATCH-001`: nhận đúng batch theo lịch hoặc manifest. | **Cấp batch**, không phải dòng đơn. |

**Phân biệt tính nhất quán và tính chính xác:** công thức `total_amount = items − discount + tax + shipping` chỉ xác nhận các thành phần trong hệ thống phù hợp nhau. Nếu cả tổng và chi tiết cùng sai so với hóa đơn, rule consistency vẫn có thể `PASS`. Để đo accuracy cần **nguồn kiểm chứng độc lập hoặc chứng từ đã xác nhận**, cùng đơn vị, thời điểm và định nghĩa số tiền.

**Đơn vị đo là một phần của rule.** Một rule kiểm tra lần nhập dữ liệu đầu vào không được tùy tiện gộp với rule chạy một lần cho cả batch. Chỉ số tỷ lệ lỗi bản ghi và tỷ lệ lượt kiểm tra thất bại cũng có mẫu số khác nhau.

## 5. Viết đặc tả rule đủ để người khác triển khai

Một rule nên được lưu trong catalog có phiên bản, thay vì chỉ nằm trong một biểu thức SQL không có ngữ cảnh. Ví dụ **đặc tả minh họa**, không phải nội dung cấu hình được áp dụng tự động:

```yaml
rule_id: DQ-ORD-002
version: "1.0.0"
name: "Mã khách hàng bắt buộc cho đơn có tài khoản"
dataset: staging_orders
scope: record
grain: "một đơn trong một snapshot batch"
applicable_when: "order_type = 'REGISTERED'"
preconditions:
  - "order_type nằm trong danh mục REGISTERED/GUEST"
assertion: "customer_id IS NOT NULL AND BTRIM(customer_id) <> ''"
quality_dimension: completeness
severity: critical
metric:
  name: registered_customer_completeness_pct
  numerator: "số đơn REGISTERED đạt assertion"
  denominator: "số đơn REGISTERED đã được đánh giá"
threshold: "100%"
on_failure: quarantine_row
on_not_evaluated: block_quality_certification
owner: "Đội nghiệp vụ khách hàng"
technical_owner: "Đội vận hành pipeline đơn hàng"
evidence: ["batch_id", "ingest_row_id", "rule_id", "version", "reason_code"]
```

Các trường quan trọng thường bị bỏ sót:

- **`rule_id` và `version`:** ổn định để truy vết; khi thay đổi logic, cập nhật phiên bản, không viết đè quá khứ mà không lưu lại.
- **`scope`, `grain` và `population`:** một dòng đơn, một sự kiện hay một snapshot; bao gồm nguồn/loại giao dịch/khoảng thời gian nào.
- **`applicable_when` và `preconditions`:** khi nào rule thật sự cần chạy; khác với việc một giá trị bắt buộc bị thiếu.
- **`assertion`:** biểu thức đánh giá có quy tắc xử lý `NULL`, đơn vị, độ chính xác và múi giờ xác định.
- **`metric`, `threshold`:** tử số, mẫu số và cách làm tròn. Nên lưu số gốc để tổng hợp chính xác.
- **`severity` và `on_failure`:** tác động nghiệp vụ, hành động ở cấp dòng/batch và owner nhận sự cố.
- **`evidence`:** tham chiếu đến dữ liệu gốc và mã lỗi; bảo vệ dữ liệu cá nhân khỏi log/cảnh báo không phân quyền.

Không nhất thiết mọi rule đều có ngưỡng 100%. Một trường phục vụ đối soát tài chính có thể yêu cầu 100%, trong khi ngưỡng freshness 95% có thể là SLO được nghiệp vụ chấp nhận. **Threshold là điều kiện đánh giá tập dữ liệu hoặc quality gate; assertion là điều kiện từng đối tượng.** Không đánh đồng hai khái niệm.

## 6. Quy định rõ PASS, FAIL và hai trạng thái chưa có kết quả

Hai kiểu xử lý không tương đương:

| Trạng thái | Diễn giải | Cách tính chỉ số kiểm tra |
|---|---|---|
| `PASS` | Rule áp dụng, dữ liệu đạt assertion. | Có trong mẫu số lượt đã kiểm tra. |
| `FAIL` | Rule áp dụng, dữ liệu vi phạm assertion. | Có trong tử số lỗi và mẫu số lượt đã kiểm tra. |
| `NOT_APPLICABLE` | Rule không áp dụng theo điều kiện nghiệp vụ đã quy định. | Không tính là `PASS`, không tính vào mẫu số rule áp dụng. |
| `NOT_EVALUATED` | Rule cần chạy nhưng không có kết quả đáng tin, ví dụ lỗi tham chiếu hoặc timeout. | Không xem là dữ liệu đạt; phải giảm coverage và có hành động xử lý. |

Ví dụ:

- `order_type = GUEST` → rule `customer_id` bắt buộc là `NOT_APPLICABLE`.
- `order_type = REGISTERED` và `customer_id` null → `FAIL`.
- `order_type = UNKNOWN` → rule **loại đơn hợp lệ** là `FAIL`; rule phụ thuộc loại đơn có thể là `NOT_EVALUATED` cho đến khi phân loại được. Cần ghi nguyên nhân, không lén biến thành `PASS`.
- Rule accuracy yêu cầu chứng từ, nhưng service chứng từ mất kết nối → có thể `NOT_EVALUATED`. Nếu nguồn chứng từ không bao phủ đơn đó theo chính sách audit, cần có trạng thái eligibility/missing reference riêng và theo dõi coverage.

**SQL có logic ba giá trị**: phép so sánh với `NULL` thường tạo `UNKNOWN`. Viết `WHERE total_amount >= 0` rồi đếm các dòng còn lại sẽ **bỏ qua** dòng null. Với trường bắt buộc, hãy dùng `CASE WHEN total_amount IS NOT NULL AND total_amount >= 0 THEN 'PASS' ELSE 'FAIL' END` để null được tính rõ ràng là vi phạm.

## 7. SQL PostgreSQL: thực thi bộ rule trên một batch

Ví dụ dưới đây sử dụng `staging_orders` với các cột mục 3; các amount là kiểu `numeric`, timestamp là `timestamptz`. `:batch_id` là tham số của job, không phải cú pháp tham số cố định của PostgreSQL client. Quy tắc `DQ-ORD-006` chỉ minh họa consistency theo công thức đã thống nhất.

```sql
WITH scoped AS (
    SELECT *
    FROM staging_orders
    WHERE batch_id = :batch_id
),
keyed AS (
    SELECT
        s.*,
        COUNT(*) OVER (
            PARTITION BY batch_id, source_system, order_id
        ) AS key_occurrences
    FROM scoped AS s
),
evaluated AS (
    SELECT
        batch_id, ingest_row_id, source_system, order_id,
        CASE
            WHEN order_id IS NOT NULL AND BTRIM(order_id) <> ''
            THEN 'PASS' ELSE 'FAIL'
        END AS id_status,
        CASE
            WHEN order_type IN ('REGISTERED', 'GUEST')
            THEN 'PASS' ELSE 'FAIL'
        END AS order_type_status,
        CASE
            WHEN order_type = 'GUEST' THEN 'NOT_APPLICABLE'
            WHEN order_type = 'REGISTERED' THEN
                CASE
                    WHEN customer_id IS NOT NULL
                     AND BTRIM(customer_id) <> ''
                    THEN 'PASS' ELSE 'FAIL'
                END
            ELSE 'NOT_EVALUATED'
        END AS customer_status,
        CASE
            WHEN total_amount IS NOT NULL
             AND total_amount >= 0
             AND currency = 'VND'
            THEN 'PASS' ELSE 'FAIL'
        END AS amount_status,
        CASE
            WHEN source_system IS NOT NULL
             AND BTRIM(source_system) <> ''
             AND order_id IS NOT NULL
             AND BTRIM(order_id) <> ''
             AND key_occurrences = 1
            THEN 'PASS' ELSE 'FAIL'
        END AS uniqueness_status,
        CASE
            WHEN total_amount IS NOT NULL
             AND items_amount IS NOT NULL
             AND discount_amount IS NOT NULL
             AND tax_amount IS NOT NULL
             AND shipping_fee IS NOT NULL
             AND ABS(
                 total_amount
                 - (items_amount - discount_amount
                    + tax_amount + shipping_fee)
             ) <= 0.01
            THEN 'PASS' ELSE 'FAIL'
        END AS consistency_status,
        CASE
            WHEN source_updated_at IS NOT NULL
             AND ingested_at IS NOT NULL
             AND ingested_at >= source_updated_at
             AND ingested_at - source_updated_at <= INTERVAL '30 minutes'
            THEN 'PASS' ELSE 'FAIL'
        END AS timeliness_status
    FROM keyed
)
SELECT
    e.batch_id, e.ingest_row_id, e.source_system, e.order_id,
    x.rule_id, '1.0.0' AS rule_version, x.outcome
FROM evaluated AS e
CROSS JOIN LATERAL (
    VALUES
        ('DQ-ORD-001', e.id_status),
        ('DQ-ORD-002', e.customer_status),
        ('DQ-ORD-003', e.order_type_status),
        ('DQ-ORD-004', e.amount_status),
        ('DQ-ORD-005', e.uniqueness_status),
        ('DQ-ORD-006', e.consistency_status),
        ('DQ-ORD-007', e.timeliness_status)
) AS x(rule_id, outcome)
ORDER BY e.ingest_row_id, x.rule_id;
```

**Vì sao thiết kế như vậy?**

1. `keyed` đếm trùng trên **toàn bộ batch trước khi tách các nhóm lỗi**; hai dòng cùng `source_system/order_id` đều nhận `FAIL` ở uniqueness. Nếu dùng nhiều phiên bản CDC, phải đổi logic theo grain đã phê duyệt.
2. `CROSS JOIN LATERAL VALUES` chuyển các cột kết quả thành nhiều hàng `(ingest_row_id, rule_id, outcome)`. Một dòng có thể mang nhiều lỗi để người vận hành xử lý nguyên nhân.
3. Kiểm tra `customer_id` chỉ áp dụng với `REGISTERED`; mã loại đơn lạ được phát hiện bởi rule loại đơn và không cho phép suy ra “khách vãng lai”.
4. Kiểm tra tiền dùng `numeric`; ngưỡng chênh lệch 0,01 chỉ có ý nghĩa khi đã thống nhất đơn vị, quy tắc làm tròn và biểu diễn tiền ở từng nguồn. Công thức là **nhất quán nội bộ**, không phải accuracy đối chiếu thực tế.
5. Giới hạn 30 phút đo **độ trễ tiếp nhận**. Bảng phục vụ BI có thể vẫn cũ do lỗi job công bố dù ingestion đúng hạn; cần thêm rule freshness cấp dataset.

### 7.1. Lưu kết quả và tổng hợp mẫu số

Trong sản xuất, có thể ghi kết quả của truy vấn trên vào `dq_rule_results` với grain duy nhất `(run_id, ingest_row_id, rule_id, rule_version)`; giữ thêm `batch_id` và metadata nguồn. `dq_run_rows` là danh sách **toàn bộ dòng đầu vào** theo `run_id`, mỗi `ingest_row_id` một dòng. Ví dụ tổng hợp bằng SQL:

```sql
WITH population AS (
    SELECT ingest_row_id
    FROM dq_run_rows
    WHERE run_id = :run_id
),
final_results AS (
    SELECT ingest_row_id, rule_id, outcome
    FROM dq_rule_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
by_row AS (
    SELECT
        p.ingest_row_id,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome IN ('PASS', 'FAIL')
        ) AS checks_evaluated,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'FAIL'
        ) AS checks_failed
    FROM population AS p
    LEFT JOIN final_results AS r
      ON r.ingest_row_id = p.ingest_row_id
    GROUP BY p.ingest_row_id
)
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (WHERE checks_failed > 0) AS rows_with_errors,
    COALESCE(SUM(checks_evaluated), 0) AS evaluated_checks,
    COALESCE(SUM(checks_failed), 0) AS failed_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE checks_failed > 0)
        / NULLIF(COUNT(*), 0), 2
    ) AS record_error_pct,
    ROUND(
        100.0 * SUM(checks_failed)
        / NULLIF(SUM(checks_evaluated), 0), 2
    ) AS check_failure_pct
FROM by_row;
```

**Hai tỷ lệ khác nhau:** `record_error_pct` đếm mỗi dòng bị ảnh hưởng một lần; `check_failure_pct` đếm tất cả các lượt `FAIL`. Không cộng số lỗi từ các rule rồi chia cho số dòng để gọi là tỷ lệ dòng lỗi. Truy vấn giả định đã khử retry về **một kết quả cuối cùng** của mỗi cặp dòng–rule–version; thiếu hoặc trùng khóa kết quả làm sai số đo.

Phải đo thêm **check coverage** bằng cách đối chiếu danh sách lượt rule **kỳ vọng phải chạy** với các kết quả `PASS`/`FAIL`. Một dòng không hề được kiểm tra vẫn nằm trong mẫu số dòng đầu vào, nhưng sẽ chưa có `FAIL` quan sát được. Không được gọi nó là dòng “sạch”. Batch không có dòng cần báo `N/A` cho tỷ lệ chưa đủ mẫu số và kiểm tra lịch/manifest riêng.

## 8. Hai rule cần thiết kế tham chiếu độc lập

### 8.1. Accuracy: so với chứng từ đã xác minh

Giả sử bảng `verified_invoices` lưu một chứng từ đã duyệt cho mỗi `(source_system, order_id)` với `invoice_amount`, `currency` và thời điểm hiệu lực. Chỉ đối soát khi có chứng từ phù hợp. Một ví dụ phát hiện chênh lệch:

```sql
SELECT
    s.batch_id, s.ingest_row_id, s.source_system, s.order_id,
    s.total_amount, v.invoice_amount
FROM staging_orders AS s
JOIN verified_invoices AS v
  ON v.source_system = s.source_system
 AND v.order_id = s.order_id
 AND v.is_approved = TRUE
 AND v.currency = s.currency
WHERE s.batch_id = :batch_id
  AND s.total_amount IS NOT NULL
  AND v.invoice_amount IS NOT NULL
  AND ABS(s.total_amount - v.invoice_amount) > 0.01;
```

**Điều kiện để phép đối soát có nghĩa:** `verified_invoices` phải có tối đa một chứng từ phù hợp cho mỗi khóa ở thời điểm đối soát, hoặc quy định rõ cách chọn bản hiện hành. Nguồn đơn hàng cũng phải không trùng theo grain tương ứng; nếu không, phép join có thể nhân số bản ghi và làm sai kết quả. Cần thống nhất nghĩa của số tiền (đã gồm thuế, phí, hoàn tiền?), đơn vị và thời điểm.

Đo **audit coverage**: số đơn đủ điều kiện có chứng từ và đã đối soát / tổng số đơn cần được đối soát. Tỷ lệ accuracy trên **các đơn đã đối soát** không thể tự được coi là tỷ lệ chính xác của mọi đơn; mẫu có thể thiên lệch. Nếu service hóa đơn không sẵn sàng, đánh dấu rule là `NOT_EVALUATED` và cảnh báo coverage, thay vì `PASS`.

### 8.2. Freshness của dữ liệu đã công bố

`DQ-ORD-007` đo `ingested_at − source_updated_at`, tức độ trễ **nhận dữ liệu**. Báo cáo cuối ngày cần một rule cấp dataset khác: “Bản doanh thu ngày `D` được công bố trước mốc giờ `T` và có đủ batch/partition dự kiến”. Cần đối chiếu `published_at`, partition mới nhất, watermark của dữ liệu nguồn và manifest. Không chỉ dựa vào `MAX(ingested_at)` vì có thể một vài dòng mới đến mà phần lớn dữ liệu vẫn thiếu.

Hai loại rule khác scope: **cấp dòng** (một sự kiện có đến trễ không?) và **cấp dataset** (bảng công bố có đầy đủ và mới đúng SLA không?). Chúng nên có ID, mẫu số và quality gate riêng.

## 9. Java 17: triển khai kiểm tra độc lập với vận hành pipeline

Java hữu ích cho ingestion API/message khi cần phát hiện lỗi trước lúc ghi vào bảng chuẩn. Ví dụ dưới đây đánh giá một tập đơn; kiểm tra trùng được tính **trên toàn bộ tập snapshot**, sau đó trả về danh sách kết quả có mã rule. Để giữ ví dụ ngắn gọn, Java minh họa năm rule; consistency và accuracy có thể chạy ở bước đối soát dữ liệu đã được chuẩn hóa.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class OrderRuleEngine {
    enum Outcome { PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED }

    record Order(
        String rowKey,
        String sourceSystem,
        String orderId,
        String orderType,
        String customerId,
        BigDecimal totalAmount,
        String currency,
        Instant sourceUpdatedAt,
        Instant ingestedAt
    ) {}

    record BusinessKey(String sourceSystem, String orderId) {}
    record Result(String rowKey, String ruleId, Outcome outcome) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    private static void add(
        List<Result> results, Order order, String ruleId, Outcome outcome
    ) {
        results.add(new Result(order.rowKey(), ruleId, outcome));
    }

    public static List<Result> evaluateSnapshot(List<Order> orders) {
        Objects.requireNonNull(orders);
        Map<BusinessKey, Integer> occurrences = new HashMap<>();

        // Tính uniqueness trên toàn snapshot, trước khi đánh giá theo dòng.
        for (Order order : orders) {
            Objects.requireNonNull(order);
            BusinessKey key = new BusinessKey(
                order.sourceSystem(), order.orderId());
            occurrences.merge(key, 1, Integer::sum);
        }

        List<Result> results = new ArrayList<>();
        for (Order order : orders) {
            add(results, order, "DQ-ORD-001",
                present(order.orderId()) ? Outcome.PASS : Outcome.FAIL);

            boolean validType =
                "REGISTERED".equals(order.orderType())
                || "GUEST".equals(order.orderType());
            add(results, order, "DQ-ORD-003",
                validType ? Outcome.PASS : Outcome.FAIL);

            Outcome customerOutcome;
            if ("GUEST".equals(order.orderType())) {
                customerOutcome = Outcome.NOT_APPLICABLE;
            } else if ("REGISTERED".equals(order.orderType())) {
                customerOutcome = present(order.customerId())
                    ? Outcome.PASS : Outcome.FAIL;
            } else {
                customerOutcome = Outcome.NOT_EVALUATED;
            }
            add(results, order, "DQ-ORD-002", customerOutcome);

            boolean validAmount = order.totalAmount() != null
                && order.totalAmount().signum() >= 0
                && "VND".equals(order.currency());
            add(results, order, "DQ-ORD-004",
                validAmount ? Outcome.PASS : Outcome.FAIL);

            BusinessKey key = new BusinessKey(
                order.sourceSystem(), order.orderId());
            boolean unique = present(order.sourceSystem())
                && present(order.orderId())
                && occurrences.get(key) == 1;
            add(results, order, "DQ-ORD-005",
                unique ? Outcome.PASS : Outcome.FAIL);

            boolean timely = false;
            if (order.sourceUpdatedAt() != null
                    && order.ingestedAt() != null) {
                Duration lag = Duration.between(
                    order.sourceUpdatedAt(), order.ingestedAt());
                timely = !lag.isNegative()
                    && lag.compareTo(Duration.ofMinutes(30)) <= 0;
            }
            add(results, order, "DQ-ORD-007",
                timely ? Outcome.PASS : Outcome.FAIL);
        }
        return List.copyOf(results);
    }
}
```

Với `REGISTERED` và `customerId = null`, rule khách hàng trả `FAIL`; với `GUEST` nó trả `NOT_APPLICABLE`. Cặp khóa trùng được đếm trên tất cả dòng trước khi gắn kết quả. Tương tự SQL, rule timeliness không chỉ xét khoảng chênh lệch ≤ 30 phút mà còn yêu cầu thời điểm nhận **không trước** thời điểm cập nhật nguồn.

Đoạn Java giả định dữ liệu đã được parse thành `BigDecimal` và `Instant`. Nếu chuỗi tiền hoặc thời gian không parse được, ingestion phải ghi lỗi parse/hợp lệ trước khi xây `Order` hoặc tạo trạng thái lỗi theo contract; **không tự đổi chuỗi sai thành 0 hoặc thời điểm hiện tại**. Với số tiền, dùng `BigDecimal` và quy tắc scale/rounding đã thống nhất, tránh `double`.

Khi triển khai thật, thêm `run_id`, `batch_id`, `rule_version`, `reason_code` và các tham số cấu hình; tránh hardcode quy tắc khác nhau giữa SQL và Java. Các kiểm tra tập lớn nên thực hiện ở nơi tối ưu (SQL/stream processor), không giữ cả dataset trong bộ nhớ chỉ để đếm trùng.

## 10. Từ rule tới metric và quality gate

Một rule trả lời “từng đối tượng đạt hay không”; một **metric** cho biết “bao nhiêu đối tượng đạt trong phạm vi đã chọn”; **quality gate** quyết định dữ liệu có đủ điều kiện tiếp tục tới bước phục vụ hay không.

\[
\text{Rule Pass Rate}(\%)=
100\times\frac{\text{số lượt PASS của rule}}
{\text{số lượt PASS + FAIL của rule}}
\]

\[
\text{Record Error Rate}(\%)=
100\times\frac{\text{số dòng có ít nhất một FAIL}}
{\text{tổng dòng đầu vào thuộc population}}
\]

Không lấy số lượt `FAIL` chia cho số bản ghi để gọi là tỷ lệ bản ghi lỗi: một dòng có thể sai nhiều rule. Một bộ đánh giá chưa chạy đủ có thể có số lỗi quan sát được rất thấp nhưng **coverage kém**; luôn công bố số lượt kỳ vọng, đã đánh giá, chưa đánh giá và tập `NOT_APPLICABLE`.

Ví dụ cấu hình quyết định cho dashboard doanh thu (chỉ mang tính minh họa):

| Rule / tín hiệu | Ngưỡng | Phản ứng đề xuất |
|---|---|---|
| `DQ-ORD-001` thiếu khóa đơn | Không chấp nhận dòng thiếu khóa trong dữ liệu phục vụ. | Quarantine dòng, ghi bằng chứng và yêu cầu nguồn sửa. |
| `DQ-ORD-004` tiền không hợp lệ | Dòng sai không được cộng doanh thu. | Cách ly; cảnh báo nếu tỷ lệ lỗi vượt ngưỡng chủ dữ liệu duyệt. |
| `DQ-ORD-005` trùng khóa | Không công bố snapshot chưa giải quyết trùng. | Chặn vùng dữ liệu bị ảnh hưởng, kiểm tra replay và CDC. |
| `DQ-ORD-006` đối soát tổng tiền | Đảm bảo đạt ngưỡng trên tập áp dụng. | Điều tra công thức, thuế/phí và cách làm tròn. |
| `DQ-ORD-007` nhận đúng hạn | ≥ 95% thay đổi đến trong 30 phút. | Cảnh báo nguồn và queue; kiểm tra freshness công bố riêng. |
| `DQ-ORD-008` đối soát chứng từ | Ngưỡng accuracy và coverage được chủ dữ liệu phê duyệt. | Cảnh báo thiếu chứng từ; có thể chặn tài liệu tài chính quan trọng. |
| `DQ-BATCH-001` thiếu batch | Batch đến đúng lịch, đủ theo manifest. | Không chứng nhận dữ liệu khi batch vắng mặt. |

Chọn hành động dựa trên **tác động**: một mã giao dịch thiếu có thể chặn dòng, một lỗi định dạng ở trường mô tả tùy chọn có thể chỉ cảnh báo. Cách ly dòng lỗi cần lưu raw payload có phân quyền và thông tin nguyên nhân; không âm thầm bỏ dữ liệu rồi báo “100% đạt”.

```mermaid
flowchart LR
    A["Ingest + raw lineage"] --> B["Đánh giá rule version cố định"]
    B --> C{"Rule áp dụng và chạy đủ?"}
    C -->|Chưa đủ| D["Coverage alert / chờ đánh giá"]
    C -->|Đủ| E{"Quality gate đạt?"}
    E -->|Đạt| F["Publish dữ liệu được chứng nhận"]
    E -->|Không đạt| G["Quarantine / chặn vùng ảnh hưởng / cảnh báo"]
    G --> H["Owner sửa nguồn / mapping / contract"]
    H --> I["Replay idempotent và kiểm tra lại"]
    I --> B
    F --> J["Giám sát freshness, phân phối và phản hồi consumer"]
    J -. "Phát hiện vấn đề mới" .-> B
```

## 11. Kiểm thử quy tắc bằng các ca nghiệp vụ

Thay vì chỉ chạy một vài dòng “đẹp”, cần thiết kế **bộ ví dụ đối chứng** cho từng rule. Đây là kiểm thử hành vi của rule, không phải chỉ kiểm thử cú pháp SQL/Java.

| Ca | Dữ liệu/điều kiện | Kết quả mong đợi |
|---|---|---|
| **Hợp lệ cơ bản** | `REGISTERED`, mã khách có mặt, tiền dương, khóa duy nhất, nhận trong 10 phút. | Các rule tương ứng `PASS`. |
| **Thiếu khóa** | `order_id = NULL` hoặc toàn dấu cách. | `DQ-ORD-001 = FAIL`; không được coi uniqueness là đạt chỉ vì thiếu khóa. |
| **Khách vãng lai** | `order_type = GUEST`, `customer_id = NULL`. | `DQ-ORD-002 = NOT_APPLICABLE`. |
| **Thiếu khách đăng ký** | `order_type = REGISTERED`, `customer_id = ''`. | `DQ-ORD-002 = FAIL`. |
| **Loại đơn lạ** | `order_type = OTHER`. | `DQ-ORD-003 = FAIL`; rule phụ thuộc loại đơn `NOT_EVALUATED`. |
| **Số tiền âm** | `total_amount = -1`. | `DQ-ORD-004 = FAIL` theo contract đơn bán. |
| **Trùng dòng** | Hai `ingest_row_id` khác nhau cùng `source_system, order_id` trong batch. | Cả hai dòng `DQ-ORD-005 = FAIL`. |
| **Biên thời gian** | Đúng 30 phút; 30 phút 1 giây; timestamp nhận sớm hơn nguồn. | Lần lượt `PASS`, `FAIL`, `FAIL` ở timeliness. |
| **Thiếu thành phần tiền** | `discount_amount = NULL`. | `DQ-ORD-006 = FAIL` nếu tất cả thành phần là bắt buộc. |
| **Không có hóa đơn đối soát** | Không tìm được chứng từ do dịch vụ lỗi. | Không tự `PASS` accuracy; ghi chưa đánh giá/coverage. |
| **Batch rỗng** | Không có dòng nhận trong batch dự kiến. | Cảnh báo cấp batch; tỷ lệ dòng không đủ mẫu số, trả `N/A`. |

**Ba nguyên tắc khi xác minh:**

1. **Boundary tests:** kiểm tra sát ngưỡng độ dài, tiền và SLA, không chỉ vài giá trị nằm giữa miền.
2. **Null/unknown tests:** thử null, chuỗi rỗng, whitespace, ký tự Unicode, ngày/timestamp sai, mã danh mục chưa có.
3. **Integration tests:** nếu có join chứng từ, phải thử nhiều chứng từ cùng khóa, thiếu chứng từ, đổi phiên bản mapping và replay cùng batch; tránh nhân dòng hoặc đếm lỗi lặp.

Với dataset quan trọng, mỗi thay đổi rule nên có mẫu trước/sau, lý do phê duyệt, tác động đến những nhóm dữ liệu nào và kết quả thử trên dữ liệu lịch sử.

## 12. Bài thực hành: biến một yêu cầu còn mơ hồ thành rule catalog

Đội bán hàng nói: **“Đơn từ đối tác phải đầy đủ, không tính doanh thu sai và phải xuất hiện trên báo cáo trước 08:00 sáng hôm sau.”**

Giả sử có một batch snapshot đơn bán của ngày `D`, có dữ liệu `source_system`, `order_id`, `customer_id`, `order_type`, `total_amount`, `items_amount`, `discount_amount`, `tax_amount`, `shipping_fee`, `source_updated_at`, `ingested_at`; metadata publish có `published_at` và manifest nguồn.

**Nhiệm vụ:**

1. Tách câu trên thành ít nhất **bốn quy tắc nguyên tử**; xác định rule cấp dòng và rule cấp batch/dataset.
2. Với mỗi rule, ghi `rule_id`, chiều chất lượng, population, assertion, mẫu số metric, severity, owner và hành động.
3. Viết SQL phát hiện `order_id` thiếu hoặc chuỗi trắng, `total_amount` âm và khóa `(source_system, order_id)` trùng trong snapshot.
4. Với khách vãng lai không có `customer_id`, giải thích khi nào là `NOT_APPLICABLE` và khi nào là `FAIL`.
5. Giả sử có **100 đơn**, 6 đơn thiếu mã và 4 đơn sai tiền; trong đó **2 đơn vừa thiếu mã vừa sai tiền**. Tính tỷ lệ bản ghi lỗi từ hai rule này và tổng số lượt kiểm tra `FAIL`.
6. Batch nhận đúng hạn nhưng job công bố thất bại trước 08:00: rule nào phải phát hiện? Có nên đánh dấu “chất lượng đã đạt” vì ingestion đúng giờ không?
7. Viết các ca thử biên thời gian, kiểm tra snapshot trùng khóa và một tình huống replay cùng batch mà không làm tăng doanh thu.

### Gợi ý đáp án

- Các rule tối thiểu: `DQ-PARTNER-001` bắt buộc mã đơn; `DQ-PARTNER-002` số tiền và tiền tệ hợp lệ; `DQ-PARTNER-003` khóa đơn duy nhất; `DQ-PARTNER-004` tổng tiền khớp công thức; `DQ-PARTNER-BATCH-001` nhận đủ batch theo manifest; `DQ-PARTNER-PUBLISH-001` publish trước 08:00 với đủ partition/kỳ vọng. Có thể bổ sung accuracy đối soát hóa đơn.
- Rule `customer_id` phải phụ thuộc loại đơn đã được nghiệp vụ xác nhận. Với `GUEST` và contract cho phép vãng lai, kiểm tra mã khách là `NOT_APPLICABLE`; với `REGISTERED`, thiếu mã khách là `FAIL`. Nếu `order_type` không hợp lệ thì phải có rule phát hiện riêng.
- Số dòng bị ảnh hưởng phân biệt: `6 + 4 − 2 = 8`. **Record error rate = 8/100 = 8%**. Hai rule tạo **10 lượt FAIL**, dù chỉ 8 dòng lỗi. Nếu cả hai rule áp dụng và thực thi trên toàn bộ 100 đơn, `check failure rate = 10/(100 × 2) = 5%`.
- Nếu batch đến đúng giờ nhưng chưa publish trước 08:00, **freshness/publish SLA cấp dataset không đạt**. Rule độ trễ tiếp nhận cấp dòng có thể vẫn đạt; không lấy kết quả này để thay cho trạng thái công bố.
- Với replay, xác lập khóa nghiệp vụ và cơ chế upsert/merge idempotent; giữ `batch_id`, phiên bản sự kiện, lịch sử sửa, dữ liệu raw và kết quả rule theo phiên bản.

## 13. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách thiết kế đúng |
|---|---|---|
| “Dữ liệu phải đúng” nhưng không có nguồn chuẩn để đối chiếu. | Biến kiểm tra định dạng thành lời khẳng định accuracy. | Xác định nguồn tin cậy, thời điểm hiệu lực và audit coverage. |
| Không xác định grain và khóa. | Đánh dấu cập nhật CDC là trùng hoặc bỏ sót dòng lặp. | Ghi rõ snapshot/event/version và khóa nghiệp vụ. |
| Để `NULL` trôi qua điều kiện `WHERE`. | Giá trị thiếu không xuất hiện trong thống kê vi phạm. | Dùng điều kiện null rõ ràng và `CASE` kết quả. |
| Dùng cùng một rule với mọi loại giao dịch. | Đơn hoàn tiền/khách vãng lai bị đánh lỗi không đúng. | Định nghĩa `applicable_when` và điều kiện ngoại lệ. |
| Nhầm consistency với accuracy. | Công thức nội bộ khớp nhưng tiền vẫn sai chứng từ. | Tách rule công thức và rule đối soát độc lập. |
| Quy tắc chạy thiếu nhưng coi là đạt. | Dataset được công bố dù chưa có bằng chứng. | Đo expected checks và coverage, giữ `NOT_EVALUATED`. |
| Cập nhật rule nhưng không tăng phiên bản. | Xu hướng chất lượng mất tính so sánh. | Lưu rule set/version, mốc triển khai và lý do đổi. |
| Mọi lỗi đều làm dừng toàn bộ pipeline. | Ngưng công bố cả dữ liệu đúng vì lỗi ít quan trọng. | Phân severity, quarantine, gate theo tác động. |
| Lọc bản ghi lỗi trước khi đo chất lượng nguồn. | Chỉ số đạt cao giả và che khuyết điểm ingestion. | Giữ số dòng raw, tử số/mẫu số và số dòng loại. |
| Không có owner hoặc thông tin truy vết. | Cảnh báo tồn tại nhưng không ai sửa được. | Ghi `rule_id`, `reason_code`, `run_id`, owner và runbook. |

## 14. Checklist triển khai quy tắc chất lượng dữ liệu

1. **Ý nghĩa:** tiêu chí liên quan quyết định nghiệp vụ nào; “đúng”, “đủ”, “mới” được định nghĩa thế nào?
2. **Phạm vi:** biết rõ dataset, grain, khóa, thời điểm chụp, nguồn, dân số và điều kiện áp dụng.
3. **Assertion:** điều kiện có thể kiểm tra tự động, xử lý null và biên minh bạch; không ngầm đổi giá trị.
4. **Bằng chứng:** biết nguồn đối soát cho accuracy, công thức consistency, manifest cho completeness và watermark cho freshness.
5. **Kết quả:** phân biệt `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`; phát hiện lượt phải chạy nhưng không có kết quả.
6. **Metric:** công bố tử số/mẫu số, tỷ lệ theo rule, tỷ lệ bản ghi lỗi, check coverage và batch presence.
7. **Vận hành:** rule có version, severity, ngưỡng, owner, quality gate, quarantine, cảnh báo và replay idempotent.
8. **Xác minh:** kiểm thử tình huống hợp lệ, sai, thiếu, biên, trùng khóa, nguồn đối soát lỗi và thay đổi contract.

**Một tiêu chí nghiệp vụ chỉ thực sự thành quy tắc chất lượng khi mọi người hiểu giống nhau về tập dữ liệu, điều kiện đạt, cách tính, ngoại lệ và hành động xử lý.** Những quy tắc rõ ràng, có thể kiểm thử và có bằng chứng là nền tảng để giám sát chất lượng dữ liệu bằng SQL/Java, phát hiện bất thường và kiểm soát dữ liệu từ lúc thu thập đến lúc khai thác.
