# Phân loại quy tắc theo trường, bản ghi, tập dữ liệu và quan hệ

## Mục tiêu bài học

Trong chương **Quy tắc chất lượng** của module **DATA_QUALITY**, chúng ta đánh giá dữ liệu theo sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Một quy tắc kiểm tra đơn lẻ không thể thay thế cả hệ thống kiểm soát chất lượng: giá trị có thể đúng định dạng nhưng sai nghiệp vụ, các bản ghi hợp lệ riêng lẻ có thể bị trùng khi ghép thành tập, và dữ liệu đã qua kiểm tra vẫn có thể khác sổ thanh toán.

Bài này phân loại quy tắc theo **phạm vi dữ liệu cần quan sát**:

1. **Trường (field/column)** – kiểm tra một giá trị trong ngữ cảnh một cột.
2. **Bản ghi (record/row)** – kiểm tra mối liên hệ giữa các trường trong cùng bản ghi.
3. **Tập dữ liệu (dataset/table/batch)** – kiểm tra nhiều bản ghi trong một tập hoặc toàn bộ tập.
4. **Quan hệ (relationship/cross-dataset)** – kiểm tra tính đúng đắn giữa bảng, thực thể hoặc hệ thống.

Sau bài học, người học có thể chọn đúng cấp kiểm tra, mô tả luật bằng dữ liệu có phiên bản, viết kiểm tra SQL và Java, đo tỷ lệ vi phạm, phát hiện bất thường, quy định mức xử lý và đặt quality gate trong pipeline.

## 1. Bốn cấp quy tắc bổ sung cho nhau

### 1.1. Cấp quy tắc là gì?

**Cấp quy tắc (rule scope)** trả lời câu hỏi: *Để xác định một trường hợp vi phạm, ta phải đọc bao nhiêu dữ liệu và từ đâu?* Đây là một cách phân loại **khác** với sáu chiều chất lượng. Một chiều có thể được đo ở nhiều cấp.

| Cấp | Dữ liệu cần quan sát | Ví dụ quy tắc | Chiều thường liên quan |
| --- | --- | --- | --- |
| **Trường** | Một giá trị và metadata của cột | `amount_vnd IS NOT NULL`, `currency IN ('VND', 'USD')` | Đầy đủ, hợp lệ |
| **Bản ghi** | Nhiều trường trên một dòng | `status = 'PAID'` phải có `paid_at`; ngày hoàn tiền không được trước ngày thanh toán | Hợp lệ, nhất quán, kịp thời |
| **Tập dữ liệu** | Nhiều dòng, khóa, phân vùng, lần nạp | Không có hai đơn hàng hiện hành cùng `order_id`; nhận đủ số sự kiện nguồn công bố | Duy nhất, đầy đủ, kịp thời |
| **Quan hệ** | Hai bảng/thực thể/hệ thống hoặc nhiều tầng pipeline | `customer_id` phải tìm thấy trong danh mục; số tiền đơn khớp sổ thanh toán | Nhất quán, chính xác, đầy đủ |

Không nên gắn cứng “mỗi cấp = một chiều”. Chẳng hạn **đầy đủ** có thể là một ô `NULL` (trường), một đơn thanh toán thiếu thông tin bắt buộc (bản ghi), một ngày không có dữ liệu (tập dữ liệu) hoặc tập khóa đơn hàng nguồn bị mất khi đẩy sang warehouse (quan hệ/đối soát pipeline).

~~~mermaid
flowchart TB
    R["Hợp đồng chất lượng: nghiệp vụ + SLA + nguồn thẩm quyền"]
    R --> F["Trường: giá trị đơn lẻ"]
    R --> B["Bản ghi: liên hệ giữa các trường"]
    R --> D["Tập dữ liệu: khóa, số lượng, phân bố, thời gian"]
    R --> X["Quan hệ: FK, đối soát giữa hệ thống"]
    F --> Q["Báo cáo lỗi theo mã quy tắc"]
    B --> Q
    D --> Q
    X --> Q
    Q --> G{"Quality gate"}
    G -->|PASS / WARN| P["Tập dữ liệu đủ điều kiện sử dụng"]
    G -->|BLOCK| Z["Cách ly / điều tra / sửa / replay"]
~~~

**Quy tắc thuộc cấp thấp không đảm bảo cấp cao.** Ví dụ mỗi `order_id` đều khác rỗng nhưng hai dòng có cùng `order_id`; đó là lỗi duy nhất ở cấp tập dữ liệu. Mọi `customer_id` đều đúng định dạng nhưng một số mã không tồn tại ở hệ thống khách hàng; đó là lỗi ở cấp quan hệ.

### 1.2. Grain và scope phải rõ trước khi thiết kế luật

Một bảng có thể lưu **một đơn hàng hiện hành**, **một phiên bản đơn hàng**, hoặc **mỗi sự kiện thay đổi trạng thái**. Quy tắc khóa duy nhất khác nhau tương ứng:

- Bảng đơn hiện hành: một `order_id` có tối đa một dòng.
- Bảng lịch sử: khóa có thể là `(order_id, version)`.
- Event stream/CDC: mỗi `event_id` duy nhất; cùng `order_id` có thể hợp lệ xuất hiện nhiều lần theo thời gian.

Tương tự, quy tắc “sự kiện đến trong 30 phút” phải nói rõ đo **`ingested_at - event_at`**; quy tắc “bảng mới trong 10 phút” đo **`as_of - thời điểm cập nhật gần nhất`**. Không nên cùng gọi cả hai là `freshness`.

Luật còn phải có **phạm vi áp dụng**: dataset, môi trường, nguồn, phân vùng ngày, trạng thái nghiệp vụ, nhóm khách hàng hoặc thời điểm chốt. Khi nguồn vừa thay đổi contract, không thể dùng dữ liệu lịch sử của schema cũ làm baseline mà không điều chỉnh.

## 2. Cấp trường: kiểm tra miền giá trị của từng cột

Một quy tắc cấp trường thường kiểm tra **một giá trị** theo định nghĩa đã công bố:

| Loại | Ví dụ | Lưu ý |
| --- | --- | --- |
| Bắt buộc | `order_id` không được `NULL` hoặc toàn khoảng trắng | Cần định nghĩa giá trị placeholder như `'N/A'` có được coi là rỗng không. |
| Kiểu và định dạng | Mã ngày có thể parse thành ngày hợp lệ; mã tiền tệ có định dạng chuẩn | Regex đúng không chứng minh mã có thực. |
| Miền giá trị | `currency` thuộc mã tiền được hỗ trợ | Miền phải được quản trị và có phiên bản. |
| Khoảng giá trị | `amount_vnd > 0` với đơn thu tiền | Hoàn tiền có thể âm hợp lệ nếu là loại giao dịch khác. |
| Quy tắc chuỗi | Không có dấu cách thừa ở mã định danh chuẩn hóa | Không sửa dữ liệu gốc âm thầm khi chưa có chính sách. |

Ví dụ với đơn hàng thu tiền, định nghĩa `AMOUNT_POSITIVE`:

\[
\text{pass}(r)=
\begin{cases}
1 & \text{nếu } r.\text{amount\_vnd} \neq NULL \text{ và }r.\text{amount\_vnd}>0\\
0 & \text{còn lại}
\end{cases}
\]

Trong SQL, so sánh với `NULL` cho kết quả **UNKNOWN**; `WHERE amount_vnd > 0` không đếm các giá trị `NULL` là sai. Nếu cột bắt buộc, phải viết rõ `amount_vnd IS NULL OR amount_vnd <= 0` cho tập vi phạm. Không thể thay điều này bằng `COALESCE(amount_vnd, 0)` trong mọi nghiệp vụ: mã lỗi “thiếu” và “âm/zero” có thể cần cách khắc phục khác nhau.

Chỉ số phổ biến:

\[
\text{field\_invalid\_pct}=100\times\frac{\text{số dòng có ô vi phạm luật}}{\text{số dòng đủ điều kiện áp dụng luật}}.
\]

Mẫu số phải được ghi rõ: **toàn bộ dòng được kiểm tra** hay **chỉ dòng có giá trị**. Nếu `status='NEW'` được phép chưa có `customer_id` thì phép đo “khách hàng bắt buộc” cần lọc đúng trạng thái hoặc chuyển sang quy tắc cấp bản ghi.

## 3. Cấp bản ghi: kiểm tra ngữ nghĩa giữa các trường

Quy tắc cấp bản ghi đọc **nhiều thuộc tính của một dòng** hoặc điều kiện phụ thuộc trạng thái. Ví dụ:

- Nếu `status='PAID'` thì `paid_at` bắt buộc; với `status='CANCELLED'` trong mô hình đơn hàng **chưa từng được thanh toán**, `paid_at` phải rỗng. Hệ thống hỗ trợ hủy sau thanh toán cần định nghĩa khác.
- `delivery_at >= created_at` khi cả hai thời điểm tồn tại, với quy định múi giờ cụ thể.
- `currency='VND'` thì `amount_vnd` lưu theo VND, không được hiểu nhầm là USD.
- `discount_amount <= subtotal_amount` với đơn giá hợp lệ; nếu có khoản giảm vượt giá sản phẩm, cần nghiệp vụ chấp nhận trước khi đổi luật.

Một cách biểu diễn:

\[
\text{status}=\text{PAID}
\Rightarrow \text{paid\_at IS NOT NULL}.
\]

Trong SQL nên viết quy tắc dưới dạng **phủ định của điều kiện hợp lệ** hoặc liệt kê trực tiếp điều kiện vi phạm, bảo đảm xử lý `NULL` rõ ràng. Quy tắc bản ghi nên có **mã lỗi** riêng để phân biệt với một lỗi trường đơn lẻ. Một dòng có thể vi phạm nhiều quy tắc; đây là thông tin hữu ích khi chẩn đoán, nhưng không được cộng số lượt vi phạm thành số dòng lỗi.

## 4. Cấp tập dữ liệu: quy tắc về tập, khóa và phân vùng

Những kiểm tra cần nhìn qua nhiều dòng được xếp ở cấp **dataset**:

| Nhóm | Ví dụ | Chú ý khi tính |
| --- | --- | --- |
| Duy nhất | `order_id` không lặp trong bảng đơn hiện hành | Kiểm tra theo đúng grain; CDC có thể cho phép nhiều phiên bản. |
| Đầy đủ theo tập | Số sự kiện ingest khớp manifest của nguồn tại kỳ chốt | `0 NULL` không chứng minh nhận đủ dòng hay phân vùng. |
| Phân bố | Tỷ trọng kênh `WEB/APP/STORE` không dịch chuyển bất thường so với baseline | Bất thường là **tín hiệu điều tra**, không tự động là lỗi. |
| Giới hạn số lượng | Không có lô nhận ít hơn 70% mức kỳ vọng sau khi cửa sổ đã chốt | Lưu lượng nhỏ hoặc ngày nghỉ có thể hợp lệ. |
| Toàn vẹn theo thời gian | Phân vùng ngày hôm qua hiện diện trước hạn SLA | Cần bảng phân vùng **dự kiến**, không chỉ nhóm hiện có. |
| Tổng hợp nghiệp vụ | Tổng tiền nhóm đạt chuẩn trong khoảng được khai báo | Tổng bằng nhau không đảm bảo tập khóa giống nhau. |

Khi có khóa trùng, cần phân biệt:

- **Số nhóm khóa trùng:** có bao nhiêu `order_id` có `COUNT(*) > 1`.
- **Số dòng thuộc nhóm trùng:** tất cả dòng mang khóa bị trùng, gồm cả bản sao “đầu”.
- **Số dòng trùng dư:** tổng `COUNT(*) - 1` ở mỗi nhóm khóa trùng theo giả định chỉ một dòng được phép tồn tại.

Một tập có ba dòng mang cùng mã tạo **1 nhóm trùng**, **3 dòng thuộc nhóm trùng**, **2 dòng dư**. Những con số này có ý nghĩa khác nhau trong cảnh báo và đánh giá tác động.

## 5. Cấp quan hệ: tham chiếu và đối soát giữa dữ liệu

Cấp quan hệ kiểm tra một thông tin so với **bảng hoặc hệ thống khác**:

- **Tính toàn vẹn tham chiếu:** `customer_id` của đơn phải tồn tại trong `customers` tại snapshot nghiệp vụ phù hợp.
- **Nhất quán trạng thái:** đơn thanh toán không được thiếu giao dịch thanh toán tương ứng sau khi đã hết cửa sổ đồng bộ.
- **Đối soát chính xác:** `amount_vnd` trong đơn bằng giá trị đã xác minh từ sổ thanh toán, với cùng khóa giao dịch, đơn vị tiền, kỳ chốt và trạng thái.
- **Bảo toàn dữ liệu qua pipeline:** khóa hoặc số sự kiện trong một lớp dữ liệu có mặt đủ ở lớp tiếp theo theo thiết kế biến đổi.
- **Quan hệ nhiều bảng:** tổng chi tiết hóa đơn khớp tổng đầu hóa đơn sau khi áp dụng giảm giá, thuế và làm tròn thống nhất.

Sự vắng mặt tạm thời do **độ trễ đồng bộ** không nhất thiết là sai; quy tắc cần có thời hạn chờ, watermark và tiêu chuẩn chốt. Đối soát bằng `INNER JOIN` sẽ ẩn các khóa chỉ tồn tại ở một phía: để đo coverage phải bổ sung `LEFT JOIN`, `FULL OUTER JOIN` hoặc kiểm tra anti-join.

**Accuracy không thể suy ra từ validity**. Số tiền 50.000 VND là số dương hợp lệ nhưng vẫn sai nếu sổ xác nhận 55.000 VND. Nguồn được dùng để đối soát phải là nguồn có thẩm quyền được nghiệp vụ xác nhận.

## 6. Thực hành PostgreSQL: dữ liệu và bốn cấp kiểm tra

Các đoạn SQL sau dùng **PostgreSQL**, chạy tuần tự trong **một session**. Đây là dữ liệu giả định để học: mỗi dòng `raw_orders` là **một sự kiện nguồn được nhận**; trong một lô, mỗi `order_id` chỉ được phép xuất hiện một lần. Ta dùng UTC để minh họa ngày sự kiện. Trong hệ thống thực, nếu ngày nghiệp vụ theo Việt Nam, phải thống nhất `Asia/Ho_Chi_Minh` ở nguồn, partition, manifest và dashboard.

### 6.1. Khởi tạo dữ liệu

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    status        text,
    amount_vnd    numeric(14, 2),
    currency      text,
    event_at      timestamptz,
    ingested_at   timestamptz,
    paid_at       timestamptz
);

INSERT INTO raw_orders
    (ingest_row_id, batch_id, order_id, customer_id, status,
     amount_vnd, currency, event_at, ingested_at, paid_at)
VALUES
    (1, 'b001', 'E001', 'C01', 'PAID', 120000, 'VND',
     '2026-12-09 08:00+00', '2026-12-09 08:02+00', '2026-12-09 08:01+00'),
    (2, 'b001', 'E002', 'C02', 'PAID',  80000, 'VND',
     '2026-12-09 08:10+00', '2026-12-09 08:13+00', '2026-12-09 08:11+00'),
    (3, 'b001', 'E003',  NULL, 'PAID',  45000, 'VND',
     '2026-12-09 08:20+00', '2026-12-09 08:25+00', '2026-12-09 08:21+00'),
    (4, 'b001', 'E004', 'C99', 'PAID',  90000, 'VND',
     '2026-12-09 08:30+00', '2026-12-09 08:32+00', '2026-12-09 08:31+00'),
    (5, 'b001', 'E005', 'C03', 'PAID',   -200, 'VND',
     '2026-12-09 08:40+00', '2026-12-09 08:42+00', '2026-12-09 08:41+00'),
    (6, 'b001', 'E005', 'C03', 'PAID',   -200, 'VND',
     '2026-12-09 08:40+00', '2026-12-09 08:43+00', '2026-12-09 08:41+00'),
    (7, 'b001', 'E006', 'C04', 'CANCELLED', 25000, 'VND',
     '2026-12-09 08:50+00', '2026-12-09 08:52+00', '2026-12-09 08:51+00'),
    (8, 'b001', 'E007', 'C05', 'PAID',  70000, 'VND',
     '2026-12-09 09:00+00', '2026-12-09 10:10+00', '2026-12-09 09:01+00'),
    (9, 'b001', 'E008', 'C01', 'PAID',  50000, 'VND',
     '2026-12-09 09:10+00', '2026-12-09 09:13+00', '2026-12-09 09:12+00'),
    (10,'b001', 'E009', 'C02', 'PAID',  60000, 'VND',
     '2026-12-09 09:20+00', '2026-12-09 09:22+00', '2026-12-09 09:21+00');

CREATE TEMP TABLE customers (
    customer_id text PRIMARY KEY
);

INSERT INTO customers(customer_id)
VALUES ('C01'), ('C02'), ('C03'), ('C04'), ('C05');

CREATE TEMP TABLE payment_ledger (
    order_id text PRIMARY KEY,
    verified_amount_vnd numeric(14, 2) NOT NULL
);

INSERT INTO payment_ledger(order_id, verified_amount_vnd)
VALUES
    ('E001', 120000),
    ('E002',  80000),
    ('E007',  70000),
    ('E008',  55000),
    ('E009',  60000);
~~~

Tập mẫu có **10 dòng**. Lỗi được cố ý tạo ra: E003 thiếu khách hàng; E004 tham chiếu khách C99 không tồn tại; E005 lặp hai dòng và số tiền âm; E006 có trạng thái CANCELLED nhưng đã có `paid_at`, vi phạm **chính sách minh họa**; E007 đến muộn 70 phút; E008 khác sổ thanh toán 5.000 VND. Một số dòng có nhiều lỗi đồng thời.

### 6.2. Chuẩn hóa khóa và đếm tần suất trước khi kiểm tra

~~~sql
CREATE TEMP VIEW normalized_orders AS
SELECT
    r.*,
    NULLIF(UPPER(BTRIM(order_id)), '') AS order_key,
    NULLIF(UPPER(BTRIM(customer_id)), '') AS customer_key,
    (event_at AT TIME ZONE 'UTC')::date AS event_date,
    COUNT(*) OVER (
        PARTITION BY batch_id, NULLIF(UPPER(BTRIM(order_id)), '')
    ) AS copies_in_batch
FROM raw_orders AS r;
~~~

Trong ví dụ, `UPPER(BTRIM(...))` biểu diễn chính sách khóa không phân biệt chữ hoa/thường và khoảng trắng ở hai đầu. Trong môi trường thật, không áp chính sách này tùy tiện nếu định danh có phân biệt chữ hoa/thường. Với khóa rỗng, các dòng `NULL` có thể nằm chung window; vì vậy ta chỉ áp luật trùng khi `order_key IS NOT NULL`.

### 6.3. Tạo bảng vi phạm có mã, cấp và mức nghiêm trọng

~~~sql
CREATE TEMP VIEW rule_violations AS
-- FIELD: cột bắt buộc và miền giá trị
SELECT ingest_row_id, batch_id,
       'FIELD'::text AS scope, 'CUSTOMER_REQUIRED'::text AS rule_code,
       'BLOCK'::text AS severity
FROM normalized_orders
WHERE customer_key IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'AMOUNT_POSITIVE', 'BLOCK'
FROM normalized_orders
WHERE amount_vnd IS NULL OR amount_vnd <= 0

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'ORDER_ID_REQUIRED', 'BLOCK'
FROM normalized_orders
WHERE order_key IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'STATUS_ALLOWED', 'BLOCK'
FROM normalized_orders
WHERE (status IN ('NEW', 'PAID', 'CANCELLED')) IS NOT TRUE

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'CURRENCY_VND', 'BLOCK'
FROM normalized_orders
WHERE currency IS DISTINCT FROM 'VND'

-- RECORD: quan hệ giữa nhiều trường trong cùng bản ghi.
-- Đây là mô hình giả định chỉ cho phép CANCELLED trước thanh toán.
UNION ALL
SELECT ingest_row_id, batch_id, 'RECORD', 'CANCELLED_WITH_PAID_AT', 'BLOCK'
FROM normalized_orders
WHERE status = 'CANCELLED' AND paid_at IS NOT NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'RECORD', 'PAID_WITHOUT_PAID_AT', 'BLOCK'
FROM normalized_orders
WHERE status = 'PAID' AND paid_at IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'RECORD', 'LATE_ARRIVAL', 'WARN'
FROM normalized_orders
WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
  AND ingested_at - event_at > INTERVAL '30 minutes'

-- DATASET: không thể phát hiện trùng khóa khi chỉ nhìn một dòng.
UNION ALL
SELECT ingest_row_id, batch_id, 'DATASET', 'DUPLICATE_ORDER_ID', 'BLOCK'
FROM normalized_orders
WHERE order_key IS NOT NULL AND copies_in_batch > 1

-- RELATIONSHIP: customer_id tồn tại nhưng không có bản ghi tham chiếu.
UNION ALL
SELECT o.ingest_row_id, o.batch_id,
       'RELATIONSHIP', 'ORPHAN_CUSTOMER', 'BLOCK'
FROM normalized_orders AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = o.customer_key
  );
~~~

Ở đây `CUSTOMER_REQUIRED` được áp cho mọi dòng trong ví dụ. Một hệ thống cho phép khách vãng lai hoặc giỏ hàng `NEW` có thể cần điều kiện theo trạng thái, chuyển sang cấp RECORD. Không nên coi mã luật và cấp luật là bất biến khi ý nghĩa nghiệp vụ đổi.

Bảng `rule_violations` lưu **một dòng cho mỗi lượt vi phạm**. Bản ghi E005 (dòng 5 và 6) vừa có `AMOUNT_POSITIVE` vừa có `DUPLICATE_ORDER_ID`; mỗi dòng xuất hiện hai lần. Nếu chỉ đếm số lượt vi phạm, dễ kết luận sai về số bản ghi cần xử lý.

### 6.4. Đếm lượt vi phạm và số dòng ảnh hưởng đúng cách

~~~sql
SELECT scope, rule_code, severity, COUNT(*) AS violations
FROM rule_violations
GROUP BY scope, rule_code, severity
ORDER BY scope, rule_code;

WITH summary AS (
    SELECT
        (SELECT COUNT(*) FROM raw_orders) AS checked_rows,
        (SELECT COUNT(*) FROM rule_violations) AS violation_occurrences,
        (SELECT COUNT(DISTINCT ingest_row_id) FROM rule_violations)
            AS affected_rows,
        (SELECT COUNT(DISTINCT ingest_row_id)
         FROM rule_violations
         WHERE severity = 'BLOCK') AS blocked_rows
)
SELECT
    *,
    ROUND(100.0 * affected_rows / NULLIF(checked_rows, 0), 2)
        AS affected_pct,
    ROUND(100.0 * blocked_rows / NULLIF(checked_rows, 0), 2)
        AS blocked_pct
FROM summary;
~~~

**Kết quả tham chiếu đối với các luật trong view:**

| Mã luật | Cấp | Mức | Lượt vi phạm |
| --- | --- | --- | ---: |
| `CUSTOMER_REQUIRED` | FIELD | BLOCK | 1 |
| `AMOUNT_POSITIVE` | FIELD | BLOCK | 2 |
| `CANCELLED_WITH_PAID_AT` | RECORD | BLOCK | 1 |
| `LATE_ARRIVAL` | RECORD | WARN | 1 |
| `DUPLICATE_ORDER_ID` | DATASET | BLOCK | 2 |
| `ORPHAN_CUSTOMER` | RELATIONSHIP | BLOCK | 1 |
| **Tổng** | | | **8** |

Ba luật `ORDER_ID_REQUIRED`, `STATUS_ALLOWED` và `CURRENCY_VND` không phát sinh vi phạm trong bộ mẫu; `PAID_WITHOUT_PAID_AT` cũng bằng 0. Với tổng **10 dòng**, ta có **8 lượt vi phạm trên 6 dòng khác nhau (60%)**. Trong đó **5 dòng bị ít nhất một luật BLOCK (50%)**: 3, 4, 5, 6, 7; **1 dòng chỉ có cảnh báo WARN**: dòng 8. Tổng lượt vi phạm **không phải** tỷ lệ 80% dòng lỗi.

Quy tắc `DUPLICATE_ORDER_ID` gắn cờ cả **2 dòng** mang E005; **số dòng dư** theo giả định một đơn chỉ xuất hiện một lần là **1**, tính như sau:

~~~sql
SELECT
    COUNT(*) FILTER (WHERE order_key IS NOT NULL)
      - COUNT(DISTINCT order_key) AS duplicate_excess_rows,
    COUNT(*) FILTER (
        WHERE order_key IS NOT NULL AND copies_in_batch > 1
    ) AS rows_in_duplicate_groups
FROM normalized_orders;
~~~

Những con số này chỉ có nghĩa khi `order_id` duy nhất trong phạm vi đang kiểm tra. Nếu uniqueness được định nghĩa theo `(source_system, order_id, version)` thì phải đổi `PARTITION BY` và phạm vi đếm tương ứng.

## 7. Đo cấp tập dữ liệu bằng manifest và phân vùng dự kiến

Đếm `NULL` hay kiểm tra trùng trên **những gì đã nhận** không tìm thấy một phân vùng hoàn toàn thất lạc. Giả sử nguồn công bố manifest có **3 sự kiện ngày 08/12** và **11 sự kiện ngày 09/12**; hệ thống ingest chỉ nhận được 10 dòng ngày 09/12. Mọi ngày đã được chốt và nguồn/đích sử dụng cùng múi giờ và cùng **grain sự kiện**.

~~~sql
CREATE TEMP TABLE source_manifest (
    event_date date PRIMARY KEY,
    expected_events bigint NOT NULL CHECK (expected_events >= 0)
);

INSERT INTO source_manifest VALUES
    ('2026-12-08', 3),
    ('2026-12-09', 11);

WITH observed AS (
    SELECT event_date, COUNT(*) AS received_events
    FROM normalized_orders
    WHERE event_date IS NOT NULL
    GROUP BY event_date
)
SELECT
    m.event_date,
    m.expected_events,
    COALESCE(o.received_events, 0) AS received_events,
    COALESCE(o.received_events, 0) - m.expected_events AS delta_events,
    ROUND(
        100.0 * COALESCE(o.received_events, 0)
              / NULLIF(m.expected_events, 0), 2
    ) AS received_coverage_pct,
    CASE
        WHEN o.event_date IS NULL AND m.expected_events > 0
            THEN 'MISSING_PARTITION'
        WHEN COALESCE(o.received_events, 0) <> m.expected_events
            THEN 'VOLUME_MISMATCH'
        ELSE 'VOLUME_MATCH'
    END AS dataset_rule_status
FROM source_manifest m
LEFT JOIN observed o USING (event_date)
ORDER BY m.event_date;
~~~

Kết quả:

| Ngày UTC | Nguồn kỳ vọng | Thực nhận | Chênh lệch | Kết quả |
| --- | ---: | ---: | ---: | --- |
| 08/12/2026 | 3 | 0 | -3 | `MISSING_PARTITION` |
| 09/12/2026 | 11 | 10 | -1 | `VOLUME_MISMATCH` |

Tổng độ phủ sự kiện theo manifest là `10/14 × 100 ≈ 71,43%`; đây là chỉ số bổ sung, **khác** `affected_pct` ở phần trước. Một dòng lỗi vẫn là một dòng *đã nhận*, nên hai chỉ số không thể cộng hoặc trừ trực tiếp để suy ra độ đầy đủ sau kiểm tra.

Các lỗi ở cấp dataset như `MISSING_PARTITION` có thể **không có `ingest_row_id` nào để gắn cờ**. Hệ thống quản lý vi phạm cần hỗ trợ `entity_type=PARTITION`, `entity_key=2026-12-08`, `rule_code` và snapshot/manifest. Nếu chỉ cho phép lỗi gắn với dòng, phân vùng rỗng sẽ biến mất khỏi báo cáo.

Nếu nguồn khai báo 0 sự kiện hợp lệ ở một ngày, tỷ lệ nhận thực tế trên kỳ vọng 0 là **không xác định**, còn quy tắc khớp số lượng có thể PASS nếu đích cũng là 0 và manifest xác thực đã chốt. Cần phân biệt **nguồn đã chốt không có sự kiện** với **pipeline mất kết nối nên không nhận được sự kiện**.

Ngoài các ngày có manifest, nên kiểm tra **ngày có dữ liệu nhưng không nằm trong manifest** bằng `LEFT JOIN` từ observed sang manifest. Điều này có thể báo sai partition, dữ liệu đến muộn, hoặc manifest thiếu và cần điều tra.

## 8. Đối soát quan hệ để đo tính chính xác

Các dòng không có vi phạm BLOCK ở phần 6 là **1, 2, 8, 9, 10**. Cả năm đều có `status = 'PAID'` và đủ điều kiện đối soát với `payment_ledger` trong ví dụ. Dùng `LEFT JOIN` để không làm mất các mã chưa có nguồn thanh toán; kiểm tra trên cùng snapshot nghiệp vụ.

~~~sql
CREATE TEMP VIEW reconciliation_results AS
SELECT
    o.ingest_row_id,
    o.order_key,
    o.amount_vnd,
    p.verified_amount_vnd,
    CASE
        WHEN p.order_id IS NULL THEN 'UNMATCHED'
        WHEN o.amount_vnd = p.verified_amount_vnd THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS reconcile_status
FROM normalized_orders o
LEFT JOIN payment_ledger p
    ON p.order_id = o.order_key
WHERE o.status = 'PAID'
  AND NOT EXISTS (
      SELECT 1
      FROM rule_violations v
      WHERE v.ingest_row_id = o.ingest_row_id
        AND v.severity = 'BLOCK'
  );

SELECT
    reconcile_status,
    COUNT(*) AS row_count
FROM reconciliation_results
GROUP BY reconcile_status
ORDER BY reconcile_status;
~~~

Kết quả: **4 MATCH, 1 MISMATCH, 0 UNMATCHED**; dòng E008 ghi 50.000 VND trong đơn và 55.000 VND trong ledger. Dù số tiền dương hợp lệ, dữ liệu **không chính xác** so với nguồn xác thực giả định. Tỷ lệ khớp **trên các bản ghi có đối tác đối soát** là `4/5 = 80%`.

Để đo đầy đủ đối soát phải tính thêm:

- `reconciliation_coverage_pct = matched_keys / eligible_rows`, trong đó *matched_keys* gồm dòng `MATCH` và `MISMATCH`.
- `accuracy_match_pct = exact_value_matches / matched_keys`, chỉ đo trên những dòng có giá trị nguồn đối chiếu.
- `unmatched_count` gồm các khóa không tìm thấy, theo hướng **nguồn đơn → ledger**, và kiểm tra chiều ngược nếu nghiệp vụ yêu cầu phải có mọi giao dịch sổ.

Khi có thanh toán từng phần, hoàn tiền hoặc nhiều lần thanh toán cho một đơn, không thể `JOIN` một mã đơn với một dòng ledger như mẫu này; phải thống nhất **grain và phép tổng hợp** trước khi so số tiền. Đừng gắn mọi chênh lệch tạm thời thành lỗi chính xác khi chưa quá hạn đồng bộ.

## 9. Cài quy tắc trong Java theo cùng mã và phạm vi

SQL phù hợp để profiling hàng loạt, kiểm tra uniqueness và join nhiều bảng; Java thuận tiện khi cần kiểm tra tức thời tại ingest hoặc service. Quy tắc ở tầng Java và SQL nên dùng **cùng `rule_code`, phiên bản và policy** để kết quả nhất quán.

Ví dụ Java 17+ sau chỉ dùng thư viện chuẩn. Hàm kiểm tra một dòng xử lý **FIELD**, **RECORD**, **RELATIONSHIP**; hàm kiểm tra tập xử lý **DATASET**. Quy tắc quan hệ minh họa bằng một `Set` khách hàng đã được tải từ snapshot thích hợp. Trong hệ thống thật, phải quản lý freshness và phiên bản của snapshot này.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class RuleScopes {
    enum Scope { FIELD, RECORD, DATASET, RELATIONSHIP }
    enum Severity { BLOCK, WARN }

    record Order(
        long rowId, String orderId, String customerId,
        String status, BigDecimal amountVnd,
        Instant eventAt, Instant ingestedAt, Instant paidAt
    ) {}

    record Violation(long rowId, Scope scope, String code,
                     Severity severity) {}

    static String key(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static List<Violation> checkRows(
            List<Order> rows, Set<String> knownCustomers) {
        List<Violation> issues = new ArrayList<>();
        Map<String, Integer> frequencies = new HashMap<>();

        for (Order order : rows) {
            String orderKey = key(order.orderId());
            if (orderKey != null) {
                frequencies.merge(orderKey, 1, Integer::sum);
            }
        }

        for (Order order : rows) {
            String orderKey = key(order.orderId());
            String customerKey = key(order.customerId());

            if (orderKey == null) {
                issues.add(new Violation(order.rowId(),
                    Scope.FIELD, "ORDER_ID_REQUIRED", Severity.BLOCK));
            }
            if (customerKey == null) {
                issues.add(new Violation(order.rowId(),
                    Scope.FIELD, "CUSTOMER_REQUIRED", Severity.BLOCK));
            } else if (!knownCustomers.contains(customerKey)) {
                issues.add(new Violation(order.rowId(),
                    Scope.RELATIONSHIP, "ORPHAN_CUSTOMER", Severity.BLOCK));
            }
            if (order.amountVnd() == null ||
                    order.amountVnd().compareTo(BigDecimal.ZERO) <= 0) {
                issues.add(new Violation(order.rowId(),
                    Scope.FIELD, "AMOUNT_POSITIVE", Severity.BLOCK));
            }
            if ("CANCELLED".equals(order.status()) &&
                    order.paidAt() != null) {
                issues.add(new Violation(order.rowId(),
                    Scope.RECORD, "CANCELLED_WITH_PAID_AT", Severity.BLOCK));
            }
            if ("PAID".equals(order.status()) && order.paidAt() == null) {
                issues.add(new Violation(order.rowId(),
                    Scope.RECORD, "PAID_WITHOUT_PAID_AT", Severity.BLOCK));
            }
            if (order.eventAt() != null && order.ingestedAt() != null &&
                Duration.between(order.eventAt(), order.ingestedAt())
                    .compareTo(Duration.ofMinutes(30)) > 0) {
                issues.add(new Violation(order.rowId(),
                    Scope.RECORD, "LATE_ARRIVAL", Severity.WARN));
            }
            if (orderKey != null && frequencies.get(orderKey) > 1) {
                issues.add(new Violation(order.rowId(),
                    Scope.DATASET, "DUPLICATE_ORDER_ID", Severity.BLOCK));
            }
        }
        return List.copyOf(issues);
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-12-09T08:40:00Z");
        List<Order> rows = List.of(
            new Order(5, "E005", "C03", "PAID",
                new BigDecimal("-200"), t,
                t.plus(Duration.ofMinutes(2)), t.plusSeconds(60)),
            new Order(6, "E005", "C03", "PAID",
                new BigDecimal("-200"), t,
                t.plus(Duration.ofMinutes(3)), t.plusSeconds(60))
        );
        List<Violation> issues = checkRows(rows, Set.of("C03"));
        System.out.println(issues);
    }
}
~~~

Chạy ví dụ Java sẽ tạo **4 lượt vi phạm**: ở mỗi dòng 5 và 6 có `AMOUNT_POSITIVE` và `DUPLICATE_ORDER_ID`. Đó là **4 lượt** trên **2 dòng**. Mã Java minh họa các cấp kiểm tra, **chưa bao phủ toàn bộ luật của SQL** (như kiểm tra đồng tiền, domain trạng thái, manifest hoặc đối soát sổ); trong sản phẩm, bộ luật cần thống nhất và có kiểm tra đồng bộ kết quả giữa các điểm thực thi.

Kiểm tra uniqueness bằng `Map` yêu cầu nhìn **cả tập**; nó không thể kết luận trùng ngay khi chỉ nhận một sự kiện nếu chưa có state hoặc lookup. Với streaming, có thể cần lưu trạng thái khóa, watermark và thời gian giữ state; việc retry hoặc CDC sẽ đổi chính sách phát hiện trùng.

## 10. Định nghĩa quy tắc bằng metadata có thể quản trị

Không nên chỉ lưu câu SQL/Java rồi mất đi lý do nghiệp vụ của nó. Mỗi luật nên có một **hợp đồng**:

| Thuộc tính | Ví dụ | Vì sao cần |
| --- | --- | --- |
| `rule_id` và `version` | `orders.amount_positive@v1` | Biết chính xác logic đã dùng ở mỗi lần chạy. |
| `scope` và `dimension` | `FIELD`, `VALIDITY` | Tách cấp áp dụng với chiều chất lượng. |
| `dataset` / `grain` | `raw_orders`, dòng ingest | Xác định đơn vị đếm và khóa. |
| `predicate` và `eligibility` | `amount_vnd > 0` cho đơn thu tiền | Không áp luật sai đối tượng, nhất là hoàn tiền. |
| `severity` | `BLOCK` | Biết hậu quả khi vi phạm. |
| `owner` | Chủ sở hữu dữ liệu đơn hàng | Có người xác minh/sửa khi phát sinh sự cố. |
| `threshold` và `window` | 0 hard errors / partition đã chốt | Tránh cảnh báo giả với phân vùng chưa hoàn tất. |
| `evidence` | `run_id`, `ingest_row_id`, manifest, snapshot ledger | Đủ dữ kiện để điều tra và replay. |
| `remediation` | Quarantine → sửa nguồn → replay → đối soát | Chỉ số phải dẫn đến hành động. |

Một số phép kiểm tra không trả về danh sách dòng, như thiếu phân vùng hoặc drift phân bố. Lưu `entity_type` và `entity_key` theo cấp: **FIELD** có cột và ID dòng, **RECORD** có ID dòng, **DATASET** có partition/batch, **RELATIONSHIP** có tập khóa tham chiếu và snapshot đối soát.

Bảng lỗi cần tối thiểu `rule_id`, `rule_version`, `scope`, `severity`, `dataset`, `entity_type`, `entity_key`, `batch_id`, `detected_at` và thông tin bằng chứng. Không ghi payload nhạy cảm tràn lan vào nhãn metric hoặc log; giữ chi tiết trong kho quarantine có phân quyền.

## 11. Mức độ nghiêm trọng, ngưỡng và quality gate

Một cách tổ chức kiểm soát thực tế:

| Phân loại | Điều kiện mẫu | Hành động |
| --- | --- | --- |
| **BLOCK – lỗi định danh/cốt lõi** | Thiếu `order_id`, tiền sai miền ở đơn thanh toán, trùng đơn hiện hành | Cách ly dòng; chặn đưa dữ liệu chưa đúng vào curated. |
| **BLOCK – thiếu tập hoặc sai đối soát** | Manifest thiếu phân vùng kỳ chốt, thiếu khóa nguồn, sai số tiền sổ thanh toán | Chặn công bố batch/tập bị ảnh hưởng; điều tra và đối soát lại. |
| **WARN – rủi ro trễ** | Sự kiện đến muộn quá 30 phút nhưng nghiệp vụ có chính sách xử lý late event | Cảnh báo backlog, xác định cửa sổ cần tính lại. |
| **MONITOR – bất thường chưa xác minh** | Tỷ trọng kênh thay đổi mạnh so với baseline | Kiểm tra mùa vụ, lịch bán hàng, chiến dịch; nâng mức nếu có bằng chứng lỗi. |

Ngưỡng trên chỉ là minh họa; phải được **data owner** duyệt theo nhu cầu sử dụng. Một quy tắc thiếu trường có thể là BLOCK cho dữ liệu tài chính nhưng chỉ WARN cho cột mô tả không bắt buộc.

Trong hệ thống có bốn cấp quy tắc, **quality gate** cần quyết định ở phạm vi phù hợp:

- **Gate theo dòng:** dòng bị BLOCK chuyển quarantine; dòng hợp lệ đi tiếp nếu pipeline hỗ trợ công bố một phần.
- **Gate theo batch/partition:** chặn toàn bộ kỳ nếu có lỗi trọng yếu, mất phân vùng hoặc sai đối soát khiến tổng hợp không đáng tin.
- **Gate theo hệ thống/nguồn:** tạm dừng pipeline khi schema nguồn thay đổi không tương thích hoặc mất đối chiếu nguồn có thẩm quyền.

**Không công bố 5 dòng “còn sạch” nếu hợp đồng yêu cầu batch phải toàn vẹn và đã có bằng chứng mất phân vùng.** Việc cho phép công bố một phần phải là quyết định nghiệp vụ rõ ràng, có dấu vết và ghi trạng thái dữ liệu cuối cùng.

### 11.1. Cách chọn metric không đánh đồng lượt vi phạm và bản ghi

| Metric | Công thức | Khi nào hữu ích |
| --- | --- | --- |
| `rule_occurrences` | `COUNT(*)` trên bảng lỗi | Xem số lần luật được kích hoạt. |
| `affected_rows` | `COUNT(DISTINCT ingest_row_id)` | Xem số bản ghi bị ảnh hưởng bởi ít nhất một luật gắn dòng. |
| `hard_failed_rows` | Số ID dòng có `severity=BLOCK` | Quyết định khả năng vượt kiểm tra hard rules. |
| `dataset_gap_events` | `expected_events - received_events` khi thiếu | Đo số sự kiện thiếu so với manifest, cùng grain. |
| `relationship_unmatched_count` | Số khóa cần đối chiếu nhưng không tìm thấy | Xem coverage của quan hệ giữa các hệ thống. |
| `accuracy_match_pct` | Số dòng khớp giá trị / số dòng có đối tác đối soát | Đo accuracy trên tập đã ghép; báo coverage riêng. |
| `late_pct` | Dòng quá SLA / dòng có hai timestamp hợp lệ | Theo dõi timeliness. |

Nếu một tỷ lệ có mẫu số 0 thì trả `NULL`/`NO_DATA` và cần quy tắc kiểm tra riêng khi tập dữ liệu lẽ ra phải không rỗng. Khi gộp nhiều nhóm hoặc ngày, **cộng tử số và mẫu số rồi mới chia**; đừng lấy trung bình phần trăm nếu các nhóm khác kích thước.

## 12. Phát hiện bất thường và giám sát quy tắc qua pipeline

Một luật xác định như `amount_vnd > 0` cho kết luận rõ theo chính sách. Phân bố số tiền thay đổi bất thường, số đơn hàng tăng gấp ba hoặc p95 latency tăng mạnh là **tín hiệu bất thường**. Chỉ nên chuyển từ cảnh báo sang kết luận lỗi khi đã đối chiếu với sự kiện nghiệp vụ và nguồn thẩm quyền.

Quy trình giám sát tối thiểu:

1. Khi bắt đầu run, ghi `run_id`, nguồn, partition, phiên bản schema, rule set và mốc thời gian kỳ vọng.
2. Sau ingest, đo profiling theo cột và kiểm tra quy tắc trường/bản ghi, thống kê lỗi theo mã luật.
3. Trước publish, kiểm tra theo tập (uniqueness, số dòng và manifest), theo quan hệ (FK, ledger) và theo cửa sổ thời gian.
4. Tạo báo cáo **PASS / WARN / BLOCK**, kèm mẫu số, số lượt vi phạm, số dòng ảnh hưởng, bằng chứng và mức nghiêm trọng.
5. Cảnh báo đúng chủ sở hữu, ghi mã quy tắc và khóa partition; không gửi lại cùng lỗi vô hạn trong quá trình retry.
6. Khi có lỗi, khoanh vùng → quarantine → sửa nguồn hoặc logic → replay idempotent → đối soát lại → cho phép công bố theo policy.
7. Lưu lịch sử để theo dõi lỗi lặp lại và xu hướng theo `source_system`, `batch_id`, `rule_version`, ngày, nhóm nghiệp vụ.

Cần theo dõi cả **độ mới của bảng đích** và **độ trễ từng sự kiện**. Một luồng có sự kiện mới nhận gần đây vẫn có thể còn backlog dài giờ, và một pipeline chạy thành công 100% số lần vẫn có thể thiếu cả partition nếu không kiểm tra đối chiếu với manifest.

## 13. Bài tập thực hành

Dùng bảng `raw_orders`, `customers`, `payment_ledger`, `source_manifest` và các view vừa tạo:

1. **Phân loại:** xác định cấp phù hợp cho sáu quy tắc: số tiền dương; CANCELLED không có `paid_at`; khóa đơn duy nhất; số sự kiện ngày 08/12 đúng manifest; khách hàng tồn tại; số tiền đơn khớp ledger. Giải thích vì sao sáu chiều chất lượng không phải bốn cấp.
2. **Chạy SQL:** tạo `rule_violations`; kiểm chứng **8 lượt vi phạm, 6 dòng ảnh hưởng, 5 dòng bị BLOCK**. Đếm số dòng chỉ có WARN và nêu hành động phù hợp.
3. **Phân biệt uniqueness:** so kết quả số dòng thuộc nhóm trùng với số dòng dư; thay vì một cặp E005, tạo ba lần nhận E005 để quan sát các chỉ số.
4. **Kiểm tra thiếu tập:** chạy manifest query để phát hiện 08/12 thiếu toàn bộ partition và 09/12 thiếu một sự kiện. Giải thích vì sao `COUNT(customer_id IS NULL)` không thể nhận diện hai sự cố này.
5. **Đối soát accuracy:** giải thích vì sao E008 vượt FIELD rule `AMOUNT_POSITIVE` nhưng vẫn trượt quan hệ với ledger. Nếu ledger chưa đồng bộ, nên phân loại `UNMATCHED` ở giai đoạn nào?
6. **Thiết kế điều kiện:** sửa chính sách để `NEW` được phép thiếu `customer_id` còn `PAID` bắt buộc. Xác định cấp mới của quy tắc và cách cập nhật mẫu số tỷ lệ.
7. **Đổi grain:** giả định nguồn chuyển sang CDC lưu nhiều trạng thái của một đơn. Đề xuất khóa uniqueness, chính sách late event và điều kiện so sánh manifest với số sự kiện.
8. **Giám sát và phục hồi:** đưa ra quality gate cho lô `b001`; mô tả quy trình khắc phục E004, E005, E008 và các ngày thiếu từ nguồn, cùng chỉ số cần tính lại sau replay.

### Đáp án tham chiếu

Với chính các quy tắc và điều kiện của ví dụ: E003 bị FIELD; E004 bị RELATIONSHIP; E005 (hai dòng) bị FIELD và DATASET; E006 bị RECORD; E007 chỉ bị WARN về thời gian; E008 chỉ được phát hiện sai **accuracy** sau khi đối soát ledger. Tổng bảng lỗi trước đối soát là **8 lượt vi phạm trên 6 dòng**, có **5 dòng BLOCK**, 2 dòng thuộc nhóm khóa trùng và 1 dòng trùng dư. Manifest cho biết **08/12 nhận 0/3**, **09/12 nhận 10/11**, nên độ phủ của hai partition là **10/14 ≈ 71,43%**. Đối soát năm dòng PAID không có BLOCK ghi nhận **4 MATCH / 5**, tức 80% trên tập so sánh được. Lô này **không đạt điều kiện công bố nguyên trạng** theo chính sách BLOCK đã nêu.

## Ghi nhớ

**Cấp trường** kiểm tra giá trị đơn lẻ; **cấp bản ghi** kiểm tra liên hệ giữa các trường; **cấp tập dữ liệu** kiểm tra số lượng, khóa, phân bố và phân vùng; **cấp quan hệ** kiểm tra tham chiếu và đối soát giữa các hệ thống. Một cơ chế kiểm soát DATA_QUALITY đáng tin cậy cần đủ cả bốn cấp, gắn từng quy tắc với sáu chiều chất lượng, phạm vi, grain, phiên bản, mẫu số và hành động xử lý. Khi lỗi xảy ra, phải phân biệt **lượt vi phạm, dòng ảnh hưởng, nhóm/partition bị thiếu và sai lệch với nguồn có thẩm quyền** để không làm sai kết luận và quyết định công bố.
