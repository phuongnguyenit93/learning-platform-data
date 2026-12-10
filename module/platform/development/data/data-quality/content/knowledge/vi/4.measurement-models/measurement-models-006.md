# Tổng hợp chỉ số theo cột, bảng và quy trình dữ liệu

## Mục tiêu bài học

Trong module **DATA_QUALITY**, chất lượng dữ liệu được đánh giá theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Đo một tỷ lệ `NULL` hay kiểm tra kiểu dữ liệu là chưa đủ: một cột có thể đầy đủ nhưng sai miền giá trị, một bảng có nhiều dòng hợp lệ nhưng chứa khóa trùng, và một pipeline chạy thành công về kỹ thuật nhưng vẫn công bố số liệu sai.

Bài học thuộc chương **Mô hình đo lường** tập trung vào cách xây dựng, tính toán và **tổng hợp chỉ số chất lượng** ở ba cấp độ:

1. **Cột:** mỗi trường dữ liệu có bao nhiêu giá trị thiếu hoặc không đáp ứng quy tắc?
2. **Bảng/tập dữ liệu:** bao nhiêu bản ghi đáp ứng *đồng thời* các quy tắc; khóa, quan hệ và tổng số bản ghi có đáng tin cậy?
3. **Quy trình dữ liệu (pipeline):** dữ liệu được nhận, kiểm tra, đối soát và sẵn sàng công bố với độ đầy đủ, độ trễ và độ ổn định như thế nào?

Sau bài học, người học có thể định nghĩa **tử số, mẫu số, mức hạt và thời điểm chốt** cho từng chỉ số; viết SQL đo từng cấp; dùng Java đánh giá ngưỡng chất lượng; tránh tính trùng lỗi hoặc tính trung bình tỷ lệ sai; thiết kế giám sát và quy trình xử lý khi chỉ số vượt ngưỡng.

## 1. Từ phép kiểm tra đơn lẻ đến mô hình đo lường ba tầng

Một kiến trúc đo lường đơn giản:

~~~mermaid
flowchart TD
    A["Raw / nguồn: dữ liệu + manifest"] --> B["Hồ sơ theo cột"]
    B --> C["Kiểm tra bản ghi và quan hệ ở cấp bảng"]
    C --> D["Đối soát / kiểm soát qua từng bước pipeline"]
    D --> E{"Quality gate"}
    E -->|PASS / WARN| F["Công bố dữ liệu đủ điều kiện"]
    E -->|BLOCK| G["Quarantine, điều tra, replay"]
    B --> H["Kho số đo + dashboard"]
    C --> H
    D --> H
    E --> H
~~~

Ba tầng **liên quan nhưng không đồng nhất**. Việc 95% ô dữ liệu bắt buộc có giá trị không đảm bảo 95% dòng hoàn chỉnh; khi nhiều luật cùng lỗi trên một dòng, tổng lỗi lớn hơn số dòng lỗi. Thêm nữa, tỷ lệ bảng đạt chuẩn không chứng minh toàn bộ nguồn đã được nhận hoặc được công bố đúng giờ.

| Tầng | Đơn vị quan sát | Ví dụ metric | Câu hỏi nghiệp vụ |
| --- | --- | --- | --- |
| **Cột** | Một ô thuộc một cột, trong tập dòng được xác định | `missing_pct`, `valid_pct`, phân bố, tỷ lệ giá trị ngoài miền | Trường `amount_vnd` có thiếu hoặc sai giá trị không? |
| **Bảng** | Bản ghi, khóa nghiệp vụ, quan hệ hoặc toàn bộ tập | `complete_row_pct`, `rule_pass_pct`, số khóa trùng, số khóa ngoại không khớp | Có bao nhiêu đơn hàng đủ điều kiện sử dụng? |
| **Pipeline** | Sự kiện nguồn, lô, lần chạy, phân vùng, bước xử lý, cửa sổ thời gian | `receive_coverage_pct`, `stage_pass_pct`, `reconciliation_pct`, độ mới, p95 độ trễ, tỷ lệ run đạt SLA | Dữ liệu có được xử lý và sẵn sàng sử dụng đúng kỳ vọng không? |

**Nguyên tắc quan trọng:** mọi chỉ số phải ghi rõ **đo cái gì**, **trên tập nào**, **tại thời điểm nào** và **khi nào dữ liệu được coi là đủ để chốt**. Cùng tên “completeness” nhưng completeness của *ô dữ liệu*, *dòng*, *sự kiện nguồn*, *phân vùng* và *bước pipeline* sử dụng những mẫu số khác nhau.

## 2. Định nghĩa chỉ số trước khi tính

Một metric có thể được mô tả bằng hợp đồng đo lường:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `metric_id` | Tên ổn định, không phụ thuộc nhãn dashboard | `orders.amount.valid_pct` |
| `dataset` và `grain` | Tập dữ liệu và đơn vị được đếm | Dòng nhận vào của bảng `raw_orders` |
| `numerator` / `denominator` | Tử số/mẫu số chính xác | Số dòng `amount_vnd > 0` / tổng dòng được kiểm tra |
| `filters` | Quy tắc chọn tập đo | Chỉ giao dịch thuộc partition/ngày chốt |
| `dimensions` | Chiều phân tích | Ngày, nguồn, kênh, trạng thái, phiên bản schema |
| `time_semantics` | Mốc thời gian và múi giờ | Ngày sự kiện theo UTC, `as_of` của lần chốt |
| `rule_version` | Phiên bản định nghĩa phép đo | `v1`: số tiền đơn hàng dương |
| `owner` và `threshold` | Chủ sở hữu, ngưỡng, độ nghiêm trọng | Data owner; lỗi amount bắt buộc bằng 0 |
| `lineage` | Liên kết ngược về nguồn và run | `run_id`, `batch_id`, manifest và phiên bản pipeline |

Với mọi tỷ lệ, công thức cơ bản là:

\[
\text{Tỷ lệ (\%)} = 100 \times \frac{\text{số đơn vị thỏa điều kiện}}{\text{số đơn vị đủ điều kiện được đo}}
\]

Nếu mẫu số bằng **0**, chỉ số tỷ lệ thường là **không xác định** (biểu diễn `NULL` hoặc trạng thái `NO_DATA`), chứ không mặc định là 0% hay 100%. Đồng thời phải có chỉ số đo **nhóm/phân vùng thiếu** để một bảng rỗng không bị diễn giải nhầm là “không có lỗi”.

Các khái niệm thường nhầm lẫn:

- **Missing:** `NULL`, chuỗi trắng hoặc mã placeholder được nghiệp vụ coi là trống. Cần chuẩn hóa trước khi đếm.
- **Validity:** tuân thủ miền giá trị, ràng buộc, kiểu và quy tắc nghiệp vụ. `amount_vnd = 50000` có thể hợp lệ mà vẫn **không chính xác**.
- **Accuracy:** so giá trị với nguồn xác thực độc lập, có cùng khóa, đơn vị, thời điểm và trạng thái.
- **Consistency:** các bảng/hệ thống/quan hệ không mâu thuẫn, chẳng hạn mã khách hàng tồn tại ở bảng tham chiếu hoặc trạng thái đồng bộ giữa hai nguồn.
- **Uniqueness:** phải xác định khóa và mức hạt; nhiều sự kiện CDC của một đơn không tự động là lỗi trùng.
- **Timeliness:** phân biệt **latency** của từng sự kiện, **freshness** của tập dữ liệu và sự đúng hạn của một lần chạy pipeline.

Nếu đổi một trong các thành phần trên, chỉ số cũ và mới có thể không còn so sánh được; hãy tăng phiên bản metric và ghi chú thay đổi.

## 3. Dữ liệu thực hành: một lô đơn hàng

Phần SQL dùng **PostgreSQL** và chạy tuần tự trong **cùng một session** vì sử dụng bảng tạm. Đây là một lô mô phỏng ngày 10/12/2026, thời điểm ở UTC. Ta giả định **một dòng raw là một lần nhận sự kiện** và **mỗi `order_id` được kỳ vọng chỉ xuất hiện một lần trong lô**. Nếu hệ thống thực dùng CDC, phải thay quy tắc duy nhất bằng khóa sự kiện và phiên bản thích hợp.

### 3.1. Tạo nguồn thô

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    amount_vnd    numeric(14, 2),
    status        text,
    event_at      timestamptz,
    ingested_at   timestamptz
);

INSERT INTO raw_orders
 (ingest_row_id, batch_id, order_id, customer_id,
  amount_vnd, status, event_at, ingested_at)
VALUES
 (1,  'b001', 'O-100', 'C01', 120000, 'PAID',
  '2026-12-10 08:00+00', '2026-12-10 08:05+00'),
 (2,  'b001', 'O-101', 'C02',  85000, 'PAID',
  '2026-12-10 08:10+00', '2026-12-10 08:12+00'),
 (3,  'b001', 'O-102', NULL,  100000, 'PAID',
  '2026-12-10 08:20+00', '2026-12-10 08:22+00'),
 (4,  'b001', 'O-103', 'C03',   -200, 'PAID',
  '2026-12-10 08:30+00', '2026-12-10 08:31+00'),
 (5,  'b001', 'O-104', 'C04',  30000, 'UNKNOWN',
  '2026-12-10 08:40+00', '2026-12-10 08:43+00'),
 (6,  'b001', 'O-104', 'C04',  30000, 'UNKNOWN',
  '2026-12-10 08:40+00', '2026-12-10 08:44+00'),
 (7,  'b001', 'O-105', 'C05',  60000, 'PAID',
  '2026-12-10 09:00+00', '2026-12-10 10:10+00'),
 (8,  'b001', 'O-106', 'C06',  75000, 'PAID',
  '2026-12-10 09:30+00', '2026-12-10 09:35+00'),
 (9,  'b001', 'O-107', 'C07',   NULL, 'PAID',
  '2026-12-10 09:50+00', '2026-12-10 09:55+00'),
 (10, 'b001', 'O-108', 'C08',  50000, 'PAID',
  '2026-12-10 10:00+00', '2026-12-10 10:03+00');
~~~

Dữ liệu đã được thiết kế để chứa nhiều loại lỗi:

| Dòng | Hiện tượng | Quy tắc/chiều chất lượng |
| --- | --- | --- |
| 3 | Thiếu `customer_id` | Completeness |
| 4 | `amount_vnd = -200` với đơn hàng dương | Validity |
| 5 và 6 | Mã `O-104` lặp lại và trạng thái `UNKNOWN` | Uniqueness và validity; **mỗi dòng vi phạm hai quy tắc** |
| 7 | Sự kiện đến sau 70 phút, trong khi ngưỡng minh họa là 30 phút | Timeliness |
| 9 | Thiếu số tiền | Completeness và điều kiện tiền bắt buộc |
| 10 | Số tiền có thể sai dù dương, sẽ phát hiện bằng đối soát | Accuracy |

Trong ví dụ, luật về khách hàng, số tiền, trạng thái, thời điểm và trùng mã là **hard rules**: vi phạm khiến dòng chưa đủ điều kiện sang bước tiếp. Luật đến muộn là **warning**: có thể nhận nhưng cần cảnh báo/tính lại cửa sổ. Đây là **chính sách minh họa**, phải điều chỉnh theo yêu cầu sử dụng dữ liệu.

## 4. Tầng 1 — Đo chất lượng theo cột

### 4.1. Chuyển các phép đo thành chỉ số có mẫu số rõ ràng

Cho cột `c` trên tập `N` dòng:

\[
\text{missing\_pct}(c)=100\times\frac{\text{missing\_count}(c)}{N}
\]

\[
\text{valid\_pct}(c)=100\times\frac{\text{valid\_count}(c)}{N}
\]

Ở đây `valid_count` bao gồm **mọi dòng thỏa luật** và không mặc định coi `NULL` hợp lệ. Nếu muốn đo “hợp lệ trong các giá trị đã nhập”, mẫu số phải là **số giá trị không rỗng** và metric phải mang tên khác. Không được thay mẫu số trong dashboard rồi giữ nguyên tên chỉ số.

### 4.2. SQL profiling bốn cột nghiệp vụ

Ta chuẩn hóa ý nghĩa rỗng bằng `BTRIM`. `order_id` và `customer_id` hợp lệ khi không rỗng; `amount_vnd` hợp lệ khi dương; `status` hợp lệ nếu thuộc tập `NEW`, `PAID`, `CANCELLED`.

~~~sql
CREATE TEMP VIEW column_quality AS
SELECT
    c.column_name,
    COUNT(*) AS checked_values,
    COUNT(*) FILTER (WHERE c.is_missing) AS missing_values,
    COUNT(*) FILTER (WHERE c.is_valid IS TRUE) AS valid_values,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE c.is_missing)
              / NULLIF(COUNT(*), 0), 2
    ) AS missing_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE c.is_valid IS TRUE)
              / NULLIF(COUNT(*), 0), 2
    ) AS valid_pct
FROM raw_orders AS r
CROSS JOIN LATERAL (
    VALUES
      ('order_id',
       NULLIF(BTRIM(r.order_id), '') IS NULL,
       NULLIF(BTRIM(r.order_id), '') IS NOT NULL),
      ('customer_id',
       NULLIF(BTRIM(r.customer_id), '') IS NULL,
       NULLIF(BTRIM(r.customer_id), '') IS NOT NULL),
      ('amount_vnd',
       r.amount_vnd IS NULL,
       r.amount_vnd IS NOT NULL AND r.amount_vnd > 0),
      ('status',
       r.status IS NULL OR BTRIM(r.status) = '',
       COALESCE(r.status IN ('NEW', 'PAID', 'CANCELLED'), FALSE))
) AS c(column_name, is_missing, is_valid)
GROUP BY c.column_name;

SELECT *
FROM column_quality
ORDER BY column_name;
~~~

Kết quả dự kiến:

| Cột | Số ô được kiểm tra | Thiếu | Hợp lệ | Tỷ lệ thiếu | Tỷ lệ hợp lệ |
| --- | ---: | ---: | ---: | ---: | ---: |
| `order_id` | 10 | 0 | 10 | 0% | 100% |
| `customer_id` | 10 | 1 | 9 | 10% | 90% |
| `amount_vnd` | 10 | 1 | 8 | 10% | 80% |
| `status` | 10 | 0 | 8 | 0% | 80% |

Một cột không rỗng vẫn có thể không hợp lệ: `status` có **0 ô thiếu** nhưng **2 giá trị `UNKNOWN` không hợp lệ**. Cột số tiền có **1 ô `NULL`** và **1 ô âm** nên tỷ lệ hợp lệ còn 80%.

### 4.3. Tổng hợp ở mức ô cần chú thích rõ

Nếu coi bốn cột trên đều bắt buộc và cùng trọng số, số ô được kiểm tra là **4 × 10 = 40**, tổng ô thiếu là **2**, nên **cell completeness** là:

\[
100\times\frac{40-2}{40}=95\%
\]

Tính bằng **tổng tử số / tổng mẫu số**, không lấy trung bình các tỷ lệ khi các cột có mẫu số khác nhau. Nếu muốn gán trọng số riêng cho cột quan trọng, cần công khai các trọng số và lý do nghiệp vụ.

Tuy nhiên, **95% ô đầy đủ không tương đương 95% dòng đầy đủ**: hai ô thiếu nằm ở hai bản ghi khác nhau, nên chỉ **8/10 dòng (80%)** có đủ cả bốn trường. Chỉ số theo dòng phải đo bằng phép **AND** trên tất cả trường bắt buộc, ở tầng 2.

## 5. Tầng 2 — Tổng hợp theo bản ghi và theo bảng

### 5.1. Tạo trạng thái của từng dòng

Cấp bảng cần phân biệt:

- **Số vi phạm:** một dòng có thể xuất hiện nhiều lần do nhiều luật.
- **Số dòng vi phạm phân biệt:** một dòng bị đếm một lần dù trượt nhiều luật.
- **Số khóa trùng dư:** tổng số dòng có khóa hợp lệ trừ số khóa phân biệt, **khác** số dòng thuộc các nhóm khóa trùng.
- **Số dòng đạt tất cả hard rules:** có thể vào bước đối soát tiếp theo.
- **Số dòng đến muộn:** là cảnh báo độc lập, không nhất thiết làm thất bại các hard rules.

Tạo view với khóa nghiệp vụ đã chuẩn hóa; giả định `order_id` phải duy nhất trong một `batch_id`:

~~~sql
CREATE TEMP VIEW order_row_checks AS
WITH grouped AS (
    SELECT
        r.*,
        NULLIF(UPPER(BTRIM(r.order_id)), '') AS order_key,
        COUNT(*) OVER (
            PARTITION BY
                r.batch_id, NULLIF(UPPER(BTRIM(r.order_id)), '')
        ) AS copies_in_batch
    FROM raw_orders r
)
SELECT
    g.*,
    (
        g.order_key IS NULL
        OR NULLIF(BTRIM(g.customer_id), '') IS NULL
        OR g.amount_vnd IS NULL
        OR g.amount_vnd <= 0
        OR (g.status IN ('NEW', 'PAID', 'CANCELLED')) IS NOT TRUE
        OR g.event_at IS NULL
        OR g.ingested_at IS NULL
        OR (g.order_key IS NOT NULL AND g.copies_in_batch > 1)
    ) AS hard_failed,
    (
        g.event_at IS NOT NULL
        AND g.ingested_at IS NOT NULL
        AND g.ingested_at - g.event_at > INTERVAL '30 minutes'
    ) AS late_arrival
FROM grouped g;
~~~

Vì dùng `OR`, một dòng có nhiều lỗi vẫn chỉ có **một trạng thái `hard_failed = TRUE`**. Ví dụ `O-104` có hai dòng trùng, cả hai đồng thời có trạng thái `UNKNOWN`; không nên đưa ra tổng “4 dòng lỗi” bằng cách cộng số lỗi trùng với số lỗi trạng thái.

Với dữ liệu mẫu, **5 dòng hard_failed** là dòng 3, 4, 5, 6 và 9; **5 dòng vượt kiểm tra hard rules** là 1, 2, 7, 8, 10. Dòng 7 đến muộn nhưng vẫn ở tập đủ điều kiện kiểm tra tiếp.

### 5.2. Tính bảng tổng hợp

~~~sql
SELECT
    batch_id,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
          AND NULLIF(BTRIM(customer_id), '') IS NOT NULL
          AND amount_vnd IS NOT NULL
          AND NULLIF(BTRIM(status), '') IS NOT NULL
    ) AS complete_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS hard_failed_rows,
    COUNT(*) FILTER (WHERE NOT hard_failed) AS hard_pass_rows,
    COUNT(*) FILTER (WHERE late_arrival) AS late_rows,
    COUNT(DISTINCT order_key) AS distinct_nonblank_orders,
    COUNT(*) FILTER (WHERE order_key IS NOT NULL)
      - COUNT(DISTINCT order_key) AS duplicate_excess_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE NOT hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS hard_pass_pct
FROM order_row_checks
GROUP BY batch_id;
~~~

Bảng `b001` có:

| Metric | Kết quả |
| --- | ---: |
| `raw_rows` | 10 |
| `complete_rows` | 8 |
| `hard_failed_rows` | 5 |
| `hard_pass_rows` | 5 |
| `hard_pass_pct` | 50% |
| `late_rows` | 1 |
| `distinct_nonblank_orders` | 9 |
| `duplicate_excess_rows` | 1 |

Ở đây tỷ lệ **complete rows = 80%** khác tỷ lệ **hard rule pass = 50%**. Dòng đủ trường vẫn có thể sai số tiền, sai trạng thái hoặc trùng khóa.

Để đo **toàn bộ dòng thuộc nhóm khóa trùng**, thay vì số dòng trùng dư, dùng:

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE order_key IS NOT NULL AND copies_in_batch > 1
    ) AS rows_in_duplicate_groups
FROM order_row_checks;
~~~

Kết quả là **2**, vì cả hai dòng mang mã `O-104` thuộc nhóm trùng; số dòng dư sau khi giữ lại *một dòng đại diện hợp lệ* về lý thuyết là **1**. Trong hệ thống thực, không được tùy tiện giữ một dòng khi bản thân bản ghi chưa hợp lệ hoặc khi trùng là dữ liệu CDC có phiên bản.

### 5.3. Liên hệ với sáu chiều chất lượng

| Chiều | Ví dụ chỉ số cấp bảng | Cần bổ sung điều gì? |
| --- | --- | --- |
| **Đầy đủ** | Tỷ lệ dòng có đủ trường bắt buộc | Đối chiếu số dòng/partition với manifest để phát hiện **mất cả bản ghi**. |
| **Hợp lệ** | Tỷ lệ dòng đạt đồng thời các quy tắc miền giá trị | Quy tắc phụ thuộc trạng thái, ví dụ hoàn tiền có thể âm hợp lệ nếu mô hình cho phép. |
| **Chính xác** | Tỷ lệ giá trị khớp nguồn có thẩm quyền | Chỉ xét tập đối soát được; ghi nhận riêng dữ liệu không khớp khóa. |
| **Nhất quán** | Tỷ lệ khóa ngoại tồn tại, số cặp bản ghi bất đồng | Kiểm tra cùng mốc thời gian/snapshot để tránh báo lỗi do trễ đồng bộ. |
| **Duy nhất** | Số dòng thuộc nhóm khóa trùng và số dòng trùng dư | Xác định `grain` và chính sách CDC/retry. |
| **Kịp thời** | Tỷ lệ dòng vượt ngưỡng trễ; độ mới của partition | Phân biệt thời điểm sự kiện, thời điểm ingest và thời điểm công bố. |

Nếu cần chỉ số tổng quan của bảng, **tỷ lệ dòng đạt toàn bộ hard rules** là trực quan nhất. Nhưng vẫn phải hiển thị chi tiết theo từng luật: một điểm số đơn lẻ không cho biết lỗi nằm ở số tiền, mã định danh hay trễ dữ liệu.

## 6. Tầng 3 — Tổng hợp theo từng bước pipeline

Pipeline thường có các bước **nhận dữ liệu → kiểm tra → đối soát → chuẩn bị công bố → quality gate**. Ở mỗi bước, mẫu số khác nhau, nên phải lưu số đếm gốc theo cùng `run_id` hoặc `batch_id`.

### 6.1. Đối soát tính chính xác với nguồn có thẩm quyền

Giả sử sổ thanh toán của cùng mốc chốt ghi tiền đã trả cho năm đơn vượt qua hard rules. Phần này chỉ để minh họa; trong thực tế phải chọn đúng phiên bản giao dịch, loại tiền tệ, hoàn tiền/phí và thời điểm đối soát.

~~~sql
CREATE TEMP TABLE paid_ledger (
    order_id text PRIMARY KEY,
    ledger_amount_vnd numeric(14, 2) NOT NULL
);

INSERT INTO paid_ledger (order_id, ledger_amount_vnd)
VALUES
    ('O-100', 120000),
    ('O-101',  85000),
    ('O-105',  60000),
    ('O-106',  75000),
    ('O-108',  49000);

CREATE TEMP VIEW valid_orders AS
SELECT *
FROM order_row_checks
WHERE NOT hard_failed;

CREATE TEMP VIEW reconciled_orders AS
SELECT
    v.*,
    l.ledger_amount_vnd,
    CASE
        WHEN l.order_id IS NULL THEN 'UNMATCHED'
        WHEN v.amount_vnd = l.ledger_amount_vnd THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS reconciliation_status
FROM valid_orders v
LEFT JOIN paid_ledger l
  ON l.order_id = v.order_key;

SELECT
    reconciliation_status,
    COUNT(*) AS rows_in_status
FROM reconciled_orders
GROUP BY reconciliation_status
ORDER BY reconciliation_status;
~~~

Trong năm dòng hợp lệ về cấu trúc và nghiệp vụ nội bộ, có **4 dòng `MATCH`**, **1 dòng `MISMATCH`** (`O-108`: raw = 50.000 VND, ledger = 49.000 VND), **0 dòng `UNMATCHED`**.

**Tỷ lệ chính xác trên tập đã đối soát được** là:

\[
\frac{4\ \text{dòng khớp}}{5\ \text{dòng có nguồn đối soát}} \times100 = 80\%
\]

Nếu nguồn thanh toán chỉ chứa ba khóa, không được tính hai dòng không tìm thấy khóa là “đúng” hoặc tự động tính là “sai giá trị”; phải ghi riêng **reconciliation coverage** và **unmatched count**. `LEFT JOIN` giữ các dòng chưa có đối tác, tránh `INNER JOIN` làm chúng biến mất khỏi chỉ số.

### 6.2. Phễu số lượng và tỷ lệ chuyển tiếp

Giả sử manifest nguồn xác nhận hệ thống đã phát ra **10 sự kiện raw** (bao gồm mọi lần nhận được kỳ vọng). Đây là cùng đơn vị sự kiện, vì vậy có thể đối chiếu `expected_events` với `received_events`. Đừng dùng số **đơn duy nhất** từ một nguồn để so trực tiếp với số **sự kiện** của nguồn khác.

~~~sql
WITH counters AS (
    SELECT
        10::bigint AS expected_events,
        (SELECT COUNT(*) FROM raw_orders) AS received_events,
        (SELECT COUNT(*) FROM order_row_checks
         WHERE hard_failed) AS rejected_at_validation,
        (SELECT COUNT(*) FROM valid_orders) AS validation_pass,
        (SELECT COUNT(*) FROM reconciled_orders
         WHERE reconciliation_status = 'MATCH') AS ready_for_publish,
        (SELECT COUNT(*) FROM reconciled_orders
         WHERE reconciliation_status = 'MISMATCH') AS amount_mismatch,
        (SELECT COUNT(*) FROM reconciled_orders
         WHERE reconciliation_status = 'UNMATCHED') AS unmatched_reference
)
SELECT
    *,
    ROUND(
        100.0 * received_events / NULLIF(expected_events, 0), 2
    ) AS receive_coverage_pct,
    ROUND(
        100.0 * validation_pass / NULLIF(received_events, 0), 2
    ) AS validation_pass_pct,
    ROUND(
        100.0 * ready_for_publish / NULLIF(validation_pass, 0), 2
    ) AS reconciliation_match_pct,
    ROUND(
        100.0 * ready_for_publish / NULLIF(received_events, 0), 2
    ) AS end_to_end_ready_pct
FROM counters;
~~~

Kết quả minh họa:

<escape> </escape>

| Bước | Tử số / mẫu số | Chỉ số |
| --- | --- | ---: |
| Nhận dữ liệu từ nguồn | 10 / 10 sự kiện nguồn | **100% receive coverage** |
| Qua kiểm tra hard rules | 5 / 10 dòng đã nhận | **50% validation pass** |
| Qua đối soát sổ thanh toán | 4 / 5 dòng đã qua kiểm tra | **80% reconciliation match** |
| Đủ điều kiện chuẩn bị công bố | 4 / 10 dòng raw đã nhận | **40% end-to-end ready** |

Trong trường hợp **cùng một tập dòng đi qua các bước loại trừ dần**, công thức sau hợp lệ:

\[
\text{Ready ratio} =
\frac{\text{validation pass}}{\text{received}}
\times
\frac{\text{reconciliation match}}{\text{validation pass}}
=50\%\times80\%=40\%.
\]

Đây là **tỷ lệ sẵn sàng công bố**, **không đồng nghĩa đã thực sự công bố 4 dòng**. Nếu quality gate có chính sách chặn toàn bộ batch khi còn lỗi quan trọng, batch `b001` phải ở trạng thái **BLOCK** và số dòng thực sự công bố của batch này là **0** cho đến khi xử lý/được phê duyệt theo chính sách.

Công thức nhân tỷ lệ **không áp dụng máy móc** nếu stage biến một sự kiện thành nhiều dòng (fan-out), gộp nhiều dòng thành một (aggregation), có bổ sung dữ liệu từ nguồn khác hoặc thay đổi hạt dữ liệu. Khi đó phải đo cả **input/output row counts**, **khóa phân biệt**, **số lượng kỳ vọng theo transformation** và **lineage**, thay vì gọi mọi tỷ lệ `output/input` là “tỷ lệ chất lượng”.

### 6.3. Tỷ lệ chạy thành công, độ mới và độ trễ là chỉ số riêng

Một pipeline có thể chạy đúng lịch nhưng dữ liệu sai; ngược lại một batch có thể cần replay để khôi phục dữ liệu đến muộn. Nên tách:

- **Run reliability:** `successful_runs / scheduled_eligible_runs` trong một cửa sổ đã chốt. “Successful” phải quy định rõ là thành công kỹ thuật hay vượt quality gate; nên có cả hai trạng thái riêng.
- **Coverage:** `received_events / source_expected_events`, cùng mức hạt và snapshot. Đây là chỉ số có thể lớn hơn 100% khi trùng sự kiện, không được cắt về 100% để che dữ liệu dư.
- **Event latency:** `ingested_at - event_at` của từng sự kiện; ghi p50, p95, p99, số sự kiện quá SLA. Đừng lấy trung bình p95 của từng batch để tạo p95 tổng.
- **Data freshness:** `as_of - max(event_at)` của dữ liệu hiện có ở **bước đang đo**. Freshness của raw không đại diện freshness của bảng đã công bố.
- **Publish timeliness:** số phút giữa thời hạn công bố và thời điểm công bố; có thể ghi `on_time_published_partitions / due_partitions`.
- **Reconciliation coverage:** số dòng khớp được khóa với nguồn tham chiếu / số dòng cần đối soát; tách khỏi tỷ lệ đúng giá trị trên tập đã ghép.

Ví dụ đo độ trễ sự kiện và độ mới raw tại một thời điểm xác định:

~~~sql
WITH sample AS (
    SELECT
        EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
            AS latency_minutes
    FROM raw_orders
    WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
)
SELECT
    COUNT(*) AS events_with_timestamps,
    COUNT(*) FILTER (WHERE latency_minutes > 30)
        AS late_over_30m_rows,
    ROUND(
        PERCENTILE_CONT(0.95)
            WITHIN GROUP (ORDER BY latency_minutes)::numeric, 2
    ) AS latency_p95_minutes
FROM sample;

SELECT
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10 10:15:00+00' - MAX(event_at)
    )) / 60.0 AS raw_event_freshness_minutes,
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10 10:15:00+00' - MAX(ingested_at)
    )) / 60.0 AS raw_ingest_freshness_minutes
FROM raw_orders;
~~~

Trong mẫu: **1/10 sự kiện** đến muộn quá 30 phút; giá trị `raw_event_freshness_minutes` là **15 phút**, còn `raw_ingest_freshness_minutes` là **5 phút**. Đây là hai ngữ nghĩa khác nhau. Nếu batch vẫn bị BLOCK, dữ liệu bảng công bố có thể cũ hơn nhiều dù raw trông “mới”.

Lưu ý `PERCENTILE_CONT` là phép đo trên tập quan sát hiện tại; dữ liệu có giá trị thời gian bất thường hoặc đồng hồ lệch phải được nhận diện và đánh dấu, không tự động ép độ trễ âm bằng 0 mà không điều tra.

## 7. Tổng hợp metric đúng: các bẫy phổ biến

### 7.1. Tổng tử số và mẫu số trước khi chia

Giả sử cột `amount_vnd` của hai phân vùng có:

| Phân vùng | Hợp lệ | Tổng dòng | Tỷ lệ |
| --- | ---: | ---: | ---: |
| A | 9 | 10 | 90% |
| B | 50 | 100 | 50% |

Trung bình cộng hai tỷ lệ là **70%**, nhưng tỷ lệ hợp lệ của **toàn bộ 110 dòng** là:

\[
100\times\frac{9+50}{10+100} \approx 53{,}64\%.
\]

Vì quy mô hai nhóm khác nhau, chỉ số tổng hợp phải dựa trên **số đếm có thể cộng được** và mẫu số tương ứng. Đừng lấy `AVG(valid_pct)` khi mỗi nhóm có quy mô khác nhau.

SQL minh họa phép gộp:

~~~sql
WITH per_group(group_name, valid_rows, checked_rows) AS (
    VALUES
        ('A', 9::bigint, 10::bigint),
        ('B', 50::bigint, 100::bigint)
)
SELECT
    SUM(valid_rows) AS total_valid,
    SUM(checked_rows) AS total_checked,
    ROUND(
        100.0 * SUM(valid_rows) / NULLIF(SUM(checked_rows), 0), 2
    ) AS weighted_valid_pct
FROM per_group;
~~~

### 7.2. Không cộng số lỗi khi các luật chồng lấn

Nếu dòng `O-104` vừa trùng mã vừa sai trạng thái, việc cộng **2 dòng trùng** và **2 dòng sai trạng thái** tạo ra **4 lượt vi phạm**, nhưng chỉ có **2 dòng vật lý** bị ảnh hưởng trong nhóm này.

Khi tổng hợp ở cấp bảng, hãy dùng một chỉ số `affected_rows` dựa trên tập **ID dòng phân biệt**:

~~~sql
SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS affected_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS affected_pct
FROM order_row_checks;
~~~

Nếu đã lưu lỗi dạng `(ingest_row_id, rule_code)`, sử dụng `COUNT(DISTINCT ingest_row_id)` để đo số dòng ảnh hưởng, còn `COUNT(*)` để đo số lượt vi phạm. Hai chỉ số trả lời hai câu hỏi khác nhau.

### 7.3. Chọn cách tổng hợp phù hợp loại metric

| Loại metric | Cách tổng hợp qua nhóm/partition/run | Sai lầm cần tránh |
| --- | --- | --- |
| Số dòng kiểm tra, số lỗi theo luật (trên nhóm không chồng lấn) | `SUM` các số đếm | Cộng cùng một dòng xuất hiện trong nhiều nhóm không loại trừ. |
| Tỷ lệ thiếu/hợp lệ | `SUM(numerator) / SUM(denominator)` | `AVG(percent)` trên các nhóm không cùng kích thước. |
| Số dòng lỗi bởi nhiều luật | Hợp nhất theo **ID bản ghi phân biệt** | Cộng số vi phạm của từng luật thành số dòng lỗi. |
| Số khóa trùng ở nhiều partition | So khóa trên phạm vi uniqueness đã khai báo | Gộp số khóa trùng nếu khóa có thể lặp hợp lệ giữa partition. |
| p95/p99 latency | Tính từ tập quan sát gộp hoặc cấu trúc phân vị có sai số xác định | Trung bình p95 của nhiều run. |
| Completeness theo nguồn | Đối soát manifest và scope khớp nhau | Đặt mẫu số bằng số dòng đã nhận nên mất nguồn không bị phát hiện. |
| Tỷ lệ run thành công | `successful_eligible_runs / eligible_runs` | Trộn run chưa chốt hoặc retry vào mẫu số mà không có quy tắc. |
| Accuracy | Số đối soát đúng / số đối soát được; ghi coverage riêng | Chỉ đếm dòng join được, bỏ qua khóa không tìm thấy. |

**Nghịch lý Simpson** có thể xảy ra khi tỷ trọng các nhóm thay đổi: tỷ lệ toàn bảng tăng dù từng nhóm không cải thiện (hoặc ngược lại). Vì thế dashboard nên cho phép xem theo nguồn, thời gian, kênh, mức nghiêm trọng và phiên bản rule, kèm số mẫu của mỗi nhóm.

### 7.4. Khi cần điểm số tổng hợp

Có thể tạo điểm tổng quát có trọng số, chẳng hạn:

\[
Q_{\mathrm{weighted}}
= \sum_{d=1}^{6} w_d \times Q_d,
\quad
\sum_{d=1}^{6} w_d = 1,\quad w_d\ge0.
\]

Trong đó `Q_d` được chuẩn hóa về cùng thang điểm và chỉ so sánh khi đủ căn cứ đo. Nhưng **không nên để điểm tổng che lỗi nghiêm trọng**: một batch có accuracy 50% có thể vẫn cho điểm cao nhờ các chiều khác. Do đó nên sử dụng **hai lớp quyết định**:

1. **Hard gate:** chặn công bố nếu có vi phạm luật bắt buộc (mã đơn, tiền, đối soát tài chính, thiếu phân vùng quan trọng...).
2. **Score/trend:** dùng điểm tổng hợp và chiều chất lượng để theo dõi cải thiện, ưu tiên điều tra và đánh giá SLA.

Nếu một chiều chưa đo được, hiển thị **NOT_MEASURED** thay vì gán mặc định 100 điểm; điểm tổng cần nêu rõ các chiều được bao phủ và chính sách xử lý metric thiếu.

## 8. Ra quyết định bằng Java

SQL chịu trách nhiệm thu thập số liệu có thể kiểm chứng. Lớp Java đọc kết quả, đối chiếu ngưỡng và tạo quyết định có lý do. Ví dụ sau dùng **Java 17+**, chỉ sử dụng thư viện chuẩn, mô tả chính sách minh họa **không cho công bố batch nếu có bất kỳ hard error hoặc lệch sổ thanh toán**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class QualityGate {
    enum Decision { PASS, WARN, BLOCK }

    record Metrics(
        long expectedEvents,
        long receivedEvents,
        long validationRejected,
        long validationPassed,
        long reconciledComparable,
        long amountMismatches,
        long unmatchedReferences,
        long lateEvents,
        long readyForPublish
    ) {}

    record Evaluation(Decision decision, List<String> reasons) {}

    static Evaluation evaluate(Metrics metrics) {
        List<String> reasons = new ArrayList<>();
        Decision decision = Decision.PASS;

        if (metrics.expectedEvents() != metrics.receivedEvents()) {
            decision = Decision.BLOCK;
            reasons.add("SOURCE_VOLUME_MISMATCH");
        }
        if (metrics.validationRejected() > 0) {
            decision = Decision.BLOCK;
            reasons.add("HARD_RULE_FAILURE");
        }
        if (metrics.amountMismatches() > 0) {
            decision = Decision.BLOCK;
            reasons.add("ACCURACY_MISMATCH");
        }
        if (metrics.unmatchedReferences() > 0) {
            decision = Decision.BLOCK;
            reasons.add("RECONCILIATION_UNMATCHED");
        }
        if (metrics.lateEvents() > 0) {
            reasons.add("LATE_ARRIVAL");
            if (decision == Decision.PASS) {
                decision = Decision.WARN;
            }
        }
        if (metrics.readyForPublish() > metrics.validationPassed()) {
            decision = Decision.BLOCK;
            reasons.add("INVALID_STAGE_COUNTS");
        }
        return new Evaluation(decision, List.copyOf(reasons));
    }

    public static void main(String[] args) {
        Metrics batch = new Metrics(
            10, // sự kiện nguồn kỳ vọng
            10, // dòng raw nhận được
             5, // dòng trượt hard rules
             5, // dòng qua hard rules
             5, // dòng có sổ thanh toán để đối soát
             1, // lệch số tiền
             0, // thiếu khóa đối soát
             1, // đến muộn
             4  // đủ điều kiện chuẩn bị công bố
        );
        System.out.println(evaluate(batch));
    }
}
~~~

Chương trình cho kết quả trạng thái **BLOCK** và các lý do `HARD_RULE_FAILURE`, `ACCURACY_MISMATCH`, `LATE_ARRIVAL`. `LATE_ARRIVAL` là cảnh báo nhưng không được ghi đè trạng thái BLOCK do lỗi nghiêm trọng.

Trong hệ thống sản xuất, nên thay ngưỡng cứng bằng cấu hình **versioned data contract**, đồng thời xác minh các số đo thuộc **cùng run, cùng snapshot và cùng chính sách**, xử lý thiếu metric/bảng rỗng, sự kiện đến sau thời điểm chốt, và quy tắc có cho phép **partial publish** hay không. Một quality gate phải lưu **ai phê duyệt ngoại lệ, vì sao, hết hiệu lực khi nào** nếu dữ liệu vẫn được công bố dù vượt ngưỡng.

## 9. Giám sát, truy vết và xử lý sự cố

### 9.1. Bộ metric tối thiểu cho dashboard

| Mức | Metric | Chiều cần xem | Khi xấu đi, kiểm tra gì? |
| --- | --- | --- | --- |
| Cột | `missing_pct`, `invalid_pct` | Cột, phiên bản schema, nguồn | Payload, mapping, contract, chuẩn hóa rỗng |
| Bảng | `hard_pass_pct`, `affected_rows` | Dataset, partition, rule version | Quy tắc bị vi phạm và danh sách khóa ảnh hưởng |
| Bảng | `duplicate_excess_rows`, `referential_mismatch_rows` | Khóa, partition, nhóm nghiệp vụ | Retry/CDC, join, định nghĩa entity |
| Pipeline | `receive_coverage_pct` | Run, nguồn, khoảng thời gian | Manifest, kết nối, sự kiện mất/dư |
| Pipeline | `stage_pass_pct`, `end_to_end_ready_pct` | Từng stage, batch | Stage nào loại dữ liệu; dòng vào/ra |
| Pipeline | `reconciliation_match_pct`, `unmatched_count` | Nguồn đối soát, kỳ chốt | Sổ tham chiếu, phiên bản, trạng thái |
| Pipeline | `latency_p95`, `freshness_minutes` | Dataset, partition, thời gian chốt | Queue/backlog, watermark, công bố bị trì hoãn |
| Vận hành | `gate_status`, `run_success_pct` | Pipeline, môi trường, SLA | Lỗi thực thi, chất lượng, replay và ngoại lệ |

Lưu metric dạng bản ghi có `metric_id`, `dimension_set`, `numerator`, `denominator`, `value`, `unit`, `rule_version`, `run_id`, `as_of`, `source_snapshot_id`, `status`. Đối với histogram/quantile, lưu cấu trúc thống kê hoặc mẫu có đủ thông tin để hợp nhất nếu cần. Dữ liệu từ metric store phải truy ngược được về phiên bản SQL/Java và quyết định gate.

### 9.2. Một quy trình phản hồi sự cố

Với batch `b001` ở ví dụ:

1. **Khoanh vùng:** xác định năm dòng hard_failed, một dòng sai sổ thanh toán và một dòng đến muộn. Không suy diễn số dòng lỗi tổng bằng cách cộng mọi cảnh báo vì có thể chồng lấn.
2. **Cách ly và ghi bằng chứng:** lưu `ingest_row_id`, khóa nghiệp vụ, `batch_id`, `rule_code`, ảnh chụp/phiên bản nguồn đối soát và thời điểm phát hiện; giữ payload gốc theo chính sách.
3. **Điều tra nguyên nhân:** `customer_id` thiếu, số tiền âm, `UNKNOWN`, retry tạo bản sao `O-104`, backlog làm `O-105` đến muộn, và sai khác số tiền `O-108`.
4. **Sửa nguồn có thẩm quyền:** không tự chuyển số âm sang dương, không tự chọn bừa bản sao và không thay tiền theo ledger nếu chưa xác nhận giao dịch/kỳ chốt.
5. **Replay idempotent:** nạp lại partition hoặc batch bị ảnh hưởng với cùng khóa/phiên bản, tính lại cả ba tầng metric; đối soát số lượng, tiền và khóa sau sửa.
6. **Kiểm tra trước công bố:** chỉ mở gate khi đáp ứng điều kiện đã duyệt; nếu có ngoại lệ, lưu người quyết định, phạm vi, thời hạn và tác động.
7. **Phòng ngừa tái diễn:** thêm contract/schema check, giới hạn retry, cảnh báo độ trễ, kiểm tra đối soát tự động; theo dõi biến động theo thời gian.

Dashboard có thể chỉ lưu nhãn nguồn, run, dataset, rule và nhóm nghiệp vụ. **Không đưa `order_id`, mã khách hàng hay payload nhạy cảm vào nhãn metric** vì cardinality cao và nguy cơ lộ dữ liệu; để định danh chi tiết trong kho quarantine/audit có phân quyền.

## 10. Bài tập áp dụng

Sử dụng bảng và view đã tạo trong bài:

1. **Đo theo cột:** chạy `column_quality` và giải thích vì sao `status` không thiếu giá trị nhưng chỉ đạt 80% hợp lệ. Thay `UNKNOWN` thành `PAID` ở một dòng để xem các tỷ lệ thay đổi thế nào.
2. **Đo theo bảng:** xác nhận số dòng `hard_failed`, `complete_rows` và `duplicate_excess_rows`. Giải thích vì sao hai dòng `O-104` vi phạm hai luật nhưng vẫn là hai dòng bị ảnh hưởng.
3. **Đo độ trễ:** chạy truy vấn p95 latency và phân biệt kết quả với `raw_event_freshness_minutes`. Nêu lý do vì sao dữ liệu có thể mới ở raw nhưng chưa sẵn sàng công bố.
4. **Đối soát accuracy:** thay số tiền sổ thanh toán của `O-108` thành 50.000 VND và tính lại `reconciliation_match_pct`. Bước hard validation có thay đổi không?
5. **Thiết kế manifest:** giả sử nguồn chỉ công bố **9 sự kiện** trong khi raw có **10 dòng**; `receive_coverage_pct` là bao nhiêu? Có thể kết luận lỗi trùng chỉ từ tỷ lệ này không?
6. **Gộp nhiều phân vùng:** từ hai nhóm có 9/10 và 50/100 giá trị hợp lệ, tính tỷ lệ tổng; giải thích vì sao không dùng trung bình cộng hai tỷ lệ.
7. **Quality gate:** chạy Java khi `validationRejected = 0`, `amountMismatches = 0`, `unmatchedReferences = 0`, `expectedEvents = receivedEvents` và `lateEvents = 1`. Quyết định là gì? Khi nào cần chặn do SLA thời gian thay vì chỉ cảnh báo?
8. **Thiết kế giám sát:** đề xuất một bản ghi metric cho `orders.amount.valid_pct` và `orders.pipeline.ready_pct`, gồm mẫu số, hạt, thời gian chốt, ngưỡng và đường dẫn về run/source.

### Kết quả tham chiếu

Bộ dữ liệu 10 dòng có **95% ô đầy đủ** khi xét bốn trường bắt buộc, nhưng chỉ **80% dòng đầy đủ**, **50% dòng qua hard rules**. Theo giả định một khóa trên một lô, có **1 dòng trùng dư**, **2 dòng thuộc nhóm khóa trùng**. Đối soát năm dòng qua validation cho **4 khớp / 5 được đối soát = 80%**, nên có **4/10 = 40% dòng raw đủ điều kiện chuẩn bị công bố**; quality gate minh họa vẫn **BLOCK** vì còn lỗi nghiêm trọng. Ví dụ gộp 9/10 với 50/100 tạo tỷ lệ **59/110 ≈ 53,64%**, không phải 70%.

## Ghi nhớ

Mô hình đo chất lượng có ý nghĩa khi đi từ **giá trị của cột → tính đúng của bản ghi/bảng → độ tin cậy xuyên suốt pipeline** với **mẫu số, hạt dữ liệu, thời điểm chốt và quy tắc nhất quán**. Hãy lưu **số đếm gốc** để gộp đúng, tính **dòng lỗi phân biệt** khi các luật chồng lấn, tách **độ đầy đủ/validity** khỏi **accuracy có nguồn đối soát**, và áp dụng **quality gate** theo ảnh hưởng nghiệp vụ. Đo lường tốt phải dẫn đến hành động: phát hiện, cách ly, sửa, replay, đối soát và giám sát liên tục.
