# Đối soát dữ liệu sau phép ghép, tổng hợp và khử trùng lặp

Trong chương **Chất lượng và truy vết** của module **DATA_PROCESSING**, một pipeline có thể chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu bằng Java Collections, Stream API, SQL hay công cụ xử lý batch/streaming. Một bước chạy xong và không ném ngoại lệ **chưa chứng minh dữ liệu đầu ra đúng**: phép join có thể nhân đôi bản ghi, phép khử trùng lặp có thể chọn sai phiên bản, phép tổng hợp có thể bỏ sót nhóm hoặc đếm trùng giá trị.

**Đối soát dữ liệu (data reconciliation)** là quá trình so sánh đầu vào, đầu ra và những biến đổi được phép xảy ra giữa các công đoạn. Ta đặt ra các **bất biến** (invariant) về số bản ghi, khóa, số tiền, tập bản ghi bị loại và mối quan hệ nguồn–đích, rồi kiểm tra chúng trên từng batch hoặc cửa sổ dữ liệu. Kết quả đối soát cần được lưu cùng **lineage** (thông tin truy vết) để giải thích một bản ghi hoặc một tổng số được tạo từ nguồn và quy tắc nào.

Sau bài này, bạn sẽ:

- Phân biệt số dòng, số khóa duy nhất, số nhóm, số bản ghi bị lọc và số bản ghi bị thay thế khi dedup.
- Phát hiện **join fan-out**, khóa ghép không khớp và mất bản ghi do `INNER JOIN`.
- Khử trùng lặp theo thứ tự ưu tiên xác định, đối soát kết quả trước/sau dedup.
- Đối soát số lượng và tổng số tiền qua join, `GROUP BY` và Java Stream API.
- Thiết kế báo cáo kiểm chứng theo `batchId`, quy tắc xử lý, snapshot và lineage.
- Hiểu các tình huống đặc biệt về `NULL`, số thập phân, dữ liệu đến muộn, retry, restart và partition phân tán.

## 1. Đối soát khác gì kiểm tra hợp lệ?

**Validation** thường trả lời: "Một bản ghi có đúng định dạng và quy tắc nghiệp vụ không?" Ví dụ `orderId` không rỗng, `amountVnd` là số không âm và `customerId` có cấu trúc hợp lệ.

**Reconciliation** trả lời: "Sau khi biến đổi, toàn bộ tập dữ liệu có còn đúng và đầy đủ theo mục đích xử lý không?" Ví dụ:

- Nguồn có 6 sự kiện thuộc 5 đơn hàng; sau khi chọn phiên bản mới nhất phải còn 5 đơn, với 1 sự kiện cũ bị thay thế.
- Trong 5 đơn còn lại, 4 đơn tìm thấy khách hàng, 1 đơn không tìm được; bản ghi không khớp phải được ghi nhận.
- Tổng giá trị đơn hàng là 360.000 VND; tổng các đơn ghép thành công là 290.000 VND, phần chưa ghép là 70.000 VND.
- Báo cáo theo phân khúc khách hàng phải có tổng 290.000 VND; nếu ra 450.000 VND thì có thể đã nhân bản dòng khi join.

**Lineage** bổ sung câu trả lời: "Dòng báo cáo 210.000 VND của phân khúc A đến từ những đơn nào, phiên bản dữ liệu nào và quy tắc tổng hợp nào?"

```mermaid
flowchart LR
    A["Raw events"] --> B["Chuẩn hóa + kiểm tra"]
    B --> C["Dedup theo orderId"]
    C --> D["Join khách hàng"]
    D --> E["Aggregate theo segment"]
    E --> F["Báo cáo"]
    B -. "Số lỗi / dữ liệu cách ly" .-> Q["Audit + quarantine"]
    C -. "Số dòng loại + key/version" .-> Q
    D -. "Matched / unmatched / fan-out" .-> Q
    E -. "Count + sum theo nhóm" .-> Q
    Q --> R["Reconciliation report + lineage"]
```

Đối soát không nhất thiết yêu cầu **số dòng bằng nhau ở mọi bước**. Lọc, dedup, join một-nhiều và group by có thể thay đổi cardinality một cách hợp lệ. Điều quan trọng là biết trước **quy tắc thay đổi nào được phép** và chứng minh từng thay đổi đó.

## 2. Dữ liệu mẫu xuyên suốt bài

Giả sử ta đọc các sự kiện thay đổi đơn hàng, sau đó cần ghép thông tin khách hàng và tổng hợp doanh thu theo phân khúc. Tập sự kiện gốc:

| ingest_seq | order_id | customer_id | amount_vnd | version_no |
| ---: | --- | --- | ---: | ---: |
| 1 | O-101 | C01 | 100000 | 1 |
| 2 | O-101 | C01 | 120000 | 2 |
| 3 | O-102 | C02 | 80000 | 1 |
| 4 | O-103 | C03 | 50000 | 1 |
| 5 | O-104 | C99 | 70000 | 1 |
| 6 | O-105 | C01 | 40000 | 1 |

`O-101` xuất hiện hai lần do được cập nhật từ 100.000 lên 120.000 VND. Theo quy tắc bài toán, phiên bản có `version_no` lớn nhất phải thắng; nếu phiên bản bằng nhau, dùng `ingest_seq` lớn hơn làm khóa phân giải cuối. `ingest_seq` phải duy nhất và ổn định trong snapshot đang đối soát.

Bảng tra cứu khách hàng:

| customer_id | segment |
| --- | --- |
| C01 | A |
| C02 | B |
| C03 | A |

`C99` không tồn tại trong danh mục khách hàng. Tình huống này được giữ lại có chủ đích để kiểm tra kết quả **unmatched**.

Kết quả chuẩn sau khử trùng lặp là 5 đơn:

| order_id | customer_id | amount_vnd |
| --- | --- | ---: |
| O-101 | C01 | 120000 |
| O-102 | C02 | 80000 |
| O-103 | C03 | 50000 |
| O-104 | C99 | 70000 |
| O-105 | C01 | 40000 |

Các mốc đối soát dự kiến:

| Công đoạn | Số dòng | Tổng amount_vnd | Giải thích |
| --- | ---: | ---: | --- |
| Sự kiện gốc | 6 | 460000 | Có hai phiên bản của O-101 |
| Sau dedup | 5 | 360000 | Bỏ phiên bản cũ trị giá 100000 |
| Ghép thành công | 4 | 290000 | O-104 không có khách hàng |
| Không ghép được | 1 | 70000 | Phải ghi vào audit/quarantine |
| Tổng hợp A | 3 đơn | 210000 | O-101, O-103, O-105 |
| Tổng hợp B | 1 đơn | 80000 | O-102 |

Những con số này là **kỳ vọng kiểm chứng** của dữ liệu mẫu, chưa phải một chính sách chấp nhận lỗi. Trong môi trường nghiệp vụ nghiêm ngặt, chỉ một bản ghi không tìm được khách hàng đã có thể khiến batch bị chặn xuất bản.

## 3. Xác định các bất biến cho từng phép biến đổi

### 3.1. Khử trùng lặp

Với tập đầu vào hợp lệ, một phiên bản thắng cho mỗi khóa nghiệp vụ và không có bước lọc khác:

\[
\text{rawRows} = \text{selectedRows} + \text{supersededRows}
\]

Trong ví dụ: **6 = 5 + 1**.

Cần kiểm tra cả:

- `selectedRows = COUNT(DISTINCT order_id)`, nếu `order_id` không được `NULL` và khóa đã chuẩn hóa nhất quán.
- Không có `order_id` nào còn xuất hiện nhiều hơn một lần sau dedup.
- Bản ghi được giữ là bản có phiên bản lớn nhất theo thứ tự lựa chọn đã công bố.
- Mọi bản ghi bị thay thế phải có dấu vết `order_id`, `ingest_seq` và lý do loại.

**Không so trực tiếp tổng tiền trước và sau dedup** rồi bắt chúng bằng nhau: sự kiện cũ có thể là một giá trị trạng thái đã bị thay thế. Ở đây `460000 - 360000 = 100000` là thay đổi **được giải thích** bằng phiên bản cũ của O-101, không phải lỗi thất thoát doanh thu.

Nếu có thêm bước reject dữ liệu sai, cần tách các tập không giao nhau:

\[
\text{rawRows} =
\text{rejectedRows} + \text{supersededRows} + \text{selectedRows}
\]

Chỉ dùng công thức này khi mỗi dòng gốc được phân loại **đúng một** trạng thái. Không gộp lẫn `filtered` (loại theo nghiệp vụ), `skipped` (bỏ qua do lỗi) và `superseded` (phiên bản cũ), vì nguyên nhân và ảnh hưởng đến chất lượng rất khác nhau.

### 3.2. Phép ghép (join)

Với `LEFT JOIN` từ tập đơn đã dedup sang danh mục khách hàng **có tối đa một dòng cho mỗi `customer_id`**:

\[
\text{dedupRows} = \text{matchedRows} + \text{unmatchedRows}
\]

\[
\text{dedupAmount} = \text{matchedAmount} + \text{unmatchedAmount}
\]

Với dữ liệu mẫu: **5 = 4 + 1** và **360000 = 290000 + 70000**.

Hai đẳng thức chỉ đúng theo cách cộng này khi cột số tiền không bị biến đổi và mỗi đơn tạo **đúng một dòng** sau `LEFT JOIN`. Nếu bảng khách hàng có nhiều dòng cho một `customer_id`, join có thể nhân dòng. Nếu muốn join một-nhiều có chủ đích, phải định nghĩa cách phân bổ giá trị hoặc tổng hợp ở grain phù hợp.

`INNER JOIN` chỉ xuất các dòng ghép thành công; vậy **4** dòng và **290000** VND không thể dùng làm toàn bộ số đơn/doanh thu sau dedup. Phải đối soát thêm các dòng bị loại do không khớp.

### 3.3. Tổng hợp (aggregation)

Giả sử mỗi đơn ghép thành công thuộc đúng một `segment`:

\[
\sum_{\text{segment}} \text{orderCount} = \text{matchedRows}
\]

\[
\sum_{\text{segment}} \text{revenueVnd} = \text{matchedAmount}
\]

Ở ví dụ: **3 + 1 = 4** và **210000 + 80000 = 290000**.

Đồng thời kiểm tra số nhóm, khóa nhóm hợp lệ, khoảng thời gian/snapshot, quy tắc xử lý `NULL` và kiểu số. Nếu group theo nhiều chiều, phải xác định rõ mỗi bản ghi có đóng góp vào bao nhiêu nhóm; với báo cáo đa cấp có subtotal, không được cộng subtotal và dòng chi tiết lần nữa.

## 4. Ví dụ SQL có thể thực hành trên PostgreSQL

Mục này tạo **bảng tạm** chỉ phục vụ phiên thực hành và chạy các câu đối soát. PostgreSQL hỗ trợ `ROW_NUMBER()`, `FILTER` và `EXCEPT ALL` cần dùng về sau.

### 4.1. Tạo nguồn kiểm thử

```sql
CREATE TEMP TABLE raw_orders (
    ingest_seq BIGINT PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount_vnd NUMERIC(18, 0) NOT NULL,
    version_no INTEGER NOT NULL
);

CREATE TEMP TABLE customers (
    customer_id TEXT PRIMARY KEY,
    segment TEXT NOT NULL
);

INSERT INTO raw_orders
    (ingest_seq, order_id, customer_id, amount_vnd, version_no)
VALUES
    (1, 'O-101', 'C01', 100000, 1),
    (2, 'O-101', 'C01', 120000, 2),
    (3, 'O-102', 'C02',  80000, 1),
    (4, 'O-103', 'C03',  50000, 1),
    (5, 'O-104', 'C99',  70000, 1),
    (6, 'O-105', 'C01',  40000, 1);

INSERT INTO customers(customer_id, segment)
VALUES
    ('C01', 'A'),
    ('C02', 'B'),
    ('C03', 'A');
```

Primary key ở bảng `customers` bảo vệ giả thiết **một `customer_id` chỉ có một dòng** trong bản chụp danh mục này. Dữ liệu lịch sử dạng SCD Type 2 có thể có nhiều phiên bản cho cùng khách hàng; muốn join chính xác phải chọn phiên bản theo khoảng hiệu lực (`valid_from`/`valid_to`) hoặc chọn snapshot thích hợp.

### 4.2. Chọn bản ghi thắng bằng cửa sổ `ROW_NUMBER()`

```sql
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY version_no DESC, ingest_seq DESC
        ) AS rn
    FROM raw_orders r
)
SELECT ingest_seq, order_id, customer_id, amount_vnd, version_no
FROM ranked
WHERE rn = 1
ORDER BY order_id;
```

Kết quả gồm 5 dòng và tổng 360.000 VND. `PARTITION BY order_id` xác định khóa dedup; `ORDER BY version_no DESC, ingest_seq DESC` xác định ai thắng. Vì `ingest_seq` duy nhất, thứ tự chọn không mơ hồ trong dữ liệu mẫu.

Không nên thay `ROW_NUMBER()` bằng một phép `DISTINCT` vô điều kiện. `DISTINCT` chỉ loại các hàng trùng theo **toàn bộ cột được chọn**, không quyết định bản ghi nào là phiên bản mới nhất của một khóa nghiệp vụ.

### 4.3. Đối soát số lượng và tiền sau dedup, join

```sql
WITH ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY version_no DESC, ingest_seq DESC
           ) AS rn
    FROM raw_orders r
),
dedup AS (
    SELECT order_id, customer_id, amount_vnd
    FROM ranked
    WHERE rn = 1
),
joined AS (
    SELECT
        d.order_id, d.amount_vnd,
        c.customer_id AS matched_customer_id,
        c.segment
    FROM dedup d
    LEFT JOIN customers c
        ON d.customer_id = c.customer_id
)
SELECT
    (SELECT COUNT(*) FROM raw_orders) AS raw_rows,
    (SELECT COUNT(*) FROM dedup) AS dedup_rows,
    (SELECT COUNT(*) FROM raw_orders)
      - (SELECT COUNT(*) FROM dedup) AS superseded_rows,
    (SELECT COUNT(*) FROM joined) AS left_join_rows,
    (SELECT COUNT(*) FROM joined
        WHERE matched_customer_id IS NOT NULL) AS matched_rows,
    (SELECT COUNT(*) FROM joined
        WHERE matched_customer_id IS NULL) AS unmatched_rows,
    (SELECT COALESCE(SUM(amount_vnd), 0)
        FROM dedup) AS dedup_amount,
    (SELECT COALESCE(SUM(amount_vnd), 0)
        FROM joined
        WHERE matched_customer_id IS NOT NULL) AS matched_amount,
    (SELECT COALESCE(SUM(amount_vnd), 0)
        FROM joined
        WHERE matched_customer_id IS NULL) AS unmatched_amount;
```

Kết quả dự kiến:

```text
raw_rows         = 6
dedup_rows       = 5
superseded_rows  = 1
left_join_rows   = 5
matched_rows     = 4
unmatched_rows   = 1
dedup_amount     = 360000
matched_amount   = 290000
unmatched_amount = 70000
```

Trong một job thực, không nên tính `supersededRows = rawRows - dedupRows` nếu còn reject/skip hoặc một sự kiện gốc bị phân loại theo trạng thái khác. Hãy thống kê từ **danh sách quyết định dedup thực tế** (ví dụ `rn > 1`) và có counter riêng cho từng loại bản ghi.

### 4.4. Tổng hợp sau join và đối soát tổng

```sql
WITH ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY version_no DESC, ingest_seq DESC
           ) AS rn
    FROM raw_orders r
),
dedup AS (
    SELECT order_id, customer_id, amount_vnd
    FROM ranked
    WHERE rn = 1
)
SELECT c.segment,
       COUNT(*) AS order_count,
       SUM(d.amount_vnd) AS revenue_vnd
FROM dedup d
JOIN customers c ON c.customer_id = d.customer_id
GROUP BY c.segment
ORDER BY c.segment;
```

Kết quả:

```text
segment | order_count | revenue_vnd
--------+-------------+------------
A       | 3           | 210000
B       | 1           |  80000
```

**Đọc kết quả theo grain:** một dòng báo cáo biểu diễn **một segment**, trong khi một dòng nguồn sau dedup biểu diễn **một order**. Vì vậy `GROUP BY` làm giảm số dòng từ 4 đơn khớp xuống 2 nhóm, nhưng vẫn bảo toàn `order_count = 4` và `revenue_vnd = 290000`.

## 5. Phát hiện join fan-out và mất bản ghi

Một lỗi thường gặp là danh mục khách hàng có **hai dòng cho C01** (do import trùng hoặc dữ liệu lịch sử chưa chọn phiên bản). Khi đó hai đơn O-101 và O-105 đều ghép với hai dòng C01, làm kết quả tăng từ 4 lên **6 dòng khớp**. Tổng số tiền bị cộng thêm `120000 + 40000 = 160000`, trở thành **450000 VND**.

### 5.1. Kiểm tra cardinality phía danh mục trước khi join

```sql
WITH suspicious_customers(customer_id, segment) AS (
    VALUES
        ('C01', 'A'),
        ('C01', 'A'),
        ('C02', 'B'),
        ('C03', 'A')
)
SELECT customer_id, COUNT(*) AS copies
FROM suspicious_customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Truy vấn phát hiện `C01` có hai dòng. Với bảng chuẩn sản xuất, nên có unique constraint hoặc kiểm tra khóa duy nhất theo **khóa thực sự dùng để join**. Nếu danh mục là SCD Type 2, khóa duy nhất có thể là tổ hợp `(customer_id, effective_version)` và quy tắc join theo ngày hiệu lực; chỉ ép unique trên `customer_id` sẽ làm mất lịch sử hợp lệ.

### 5.2. Kiểm tra số dòng đầu ra theo mỗi khóa nguồn

Với join mong đợi một-một hoặc nhiều-một:

```sql
-- Minh họa khi dữ liệu dedup đã được lưu trong bảng dedup_orders.
SELECT
    d.order_id,
    COUNT(*) AS output_rows
FROM dedup_orders d
LEFT JOIN customers c ON c.customer_id = d.customer_id
GROUP BY d.order_id
HAVING COUNT(*) <> 1;
```

Đây là truy vấn **mẫu áp dụng cho bảng `dedup_orders` đã được tạo trong pipeline**, không phải bảng tạm của phần 4. Với `LEFT JOIN`, khóa không khớp vẫn tạo **một dòng** có các cột bên phải `NULL`. Do đó kiểm tra `COUNT(*) <> 1` tìm fan-out/thiếu khóa nguồn đầu vào chứ **không phát hiện** dòng không khớp; cần thống kê `c.customer_id IS NULL` riêng.

### 5.3. Khi cần `INNER JOIN`

Nếu nghiệp vụ chỉ công nhận đơn thuộc khách hàng hợp lệ, `INNER JOIN` có thể là lựa chọn đúng, nhưng nhất thiết lưu số lượng đơn không ghép và doanh thu liên quan. Có thể dùng `LEFT JOIN` để phát hiện và tách:

```sql
WITH latest AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY version_no DESC, ingest_seq DESC
           ) AS rn
    FROM raw_orders
)
SELECT d.order_id, d.customer_id, d.amount_vnd
FROM latest d
LEFT JOIN customers c ON c.customer_id = d.customer_id
WHERE d.rn = 1
  AND c.customer_id IS NULL
ORDER BY d.order_id;
```

Đầu ra chỉ có `O-104 / C99 / 70000`. Pipeline có thể đặt item này vào **quarantine** để làm giàu sau, hoặc đánh dấu batch thất bại. Không tự gán doanh thu chưa ghép vào một nhóm khác trừ khi quy tắc nghiệp vụ cho phép và được ghi nhận.

## 6. Khử trùng lặp phải có chính sách xác định

### 6.1. Chọn đúng khóa nghiệp vụ và ý nghĩa "trùng"

Có ít nhất ba loại trùng cần phân biệt:

| Trường hợp | Khóa thường xét | Cách xử lý |
| --- | --- | --- |
| Cùng sự kiện được gửi lại do retry | `eventId` hoặc idempotency key | Giữ một lần áp dụng cùng một sự kiện |
| Nhiều phiên bản của một thực thể | `orderId` + version/timestamp có thứ tự | Chọn phiên bản thắng hoặc dựng lịch sử |
| Hai giao dịch khác nhau có trường giống nhau | Khóa giao dịch/ID nguồn riêng biệt | Giữ cả hai nếu thật sự là hai giao dịch |

Ví dụ hai đơn có cùng `customerId` và `amountVnd` **không** phải bản ghi trùng nếu `orderId` khác. Ngược lại, sự kiện retry có `eventId` giống nhau là trùng về giao nhận dù nội dung có thể được phát lại.

### 6.2. Quy tắc chọn phiên bản

Khi muốn lấy trạng thái hiện tại:

1. Xác định khóa danh tính, ví dụ `orderId` đã chuẩn hóa.
2. Chọn thứ tự ưu tiên: `version_no` tăng dần; nếu bằng nhau, `ingest_seq` tăng dần.
3. Đảm bảo khóa phụ ổn định và duy nhất hoặc xử lý công khai trường hợp hòa.
4. Giữ bản ghi thắng, ghi lại các bản ghi bị thay thế và lý do.
5. Kiểm tra không còn khóa trùng và phiên bản thắng đúng theo quy tắc.

**Cảnh báo:** `ingest_seq` biểu thị thứ tự tiếp nhận, không đương nhiên là thứ tự phát sinh sự kiện. Nếu nguồn gửi đến lệch thứ tự, chỉ dùng "bản ghi đến sau" có thể chọn dữ liệu cũ. Khi có CDC hoặc bản cập nhật có số phiên bản, nên ưu tiên version/sequence có ý nghĩa từ nguồn. Nếu có tombstone/delete event, phải định nghĩa cách xử lý xóa, thay vì coi một bản ghi có trường rỗng là phiên bản mới nhất hợp lệ.

### 6.3. Kết quả khử trùng lặp khác phép loại trùng `distinct()`

Trong Java Stream API, `distinct()` dựa vào `equals()/hashCode()` của đối tượng. Nó không tự biết "mỗi `orderId` chỉ giữ bản có `version_no` lớn nhất". Với hai record khác amount hoặc version, `distinct()` thông thường vẫn giữ cả hai. Cần thuật toán nhóm theo khóa và phép so sánh phiên bản có chủ đích.

## 7. Ví dụ Java 17: đối soát bằng Collections và Stream API

Đoạn Java sau có thể chạy độc lập với **JDK 17**, mô phỏng đầy đủ `dedup → join → aggregation → reconciliation`. Để giữ phép tính tiền tệ chính xác, dùng `BigDecimal` và không cập nhật bộ đếm chung từ `parallelStream()`.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class ReconciliationExample {
    record RawOrder(long ingestSeq, String orderId, String customerId,
                    BigDecimal amountVnd, int versionNo) {}

    record Customer(String id, String segment) {}

    record Stats(long count, BigDecimal amountVnd) {
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                amountVnd.add(other.amountVnd)
            );
        }
    }

    static BigDecimal money(long vnd) {
        return BigDecimal.valueOf(vnd);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    public static void main(String[] args) {
        List<RawOrder> raw = List.of(
            new RawOrder(1, "O-101", "C01", money(100000), 1),
            new RawOrder(2, "O-101", "C01", money(120000), 2),
            new RawOrder(3, "O-102", "C02", money(80000), 1),
            new RawOrder(4, "O-103", "C03", money(50000), 1),
            new RawOrder(5, "O-104", "C99", money(70000), 1),
            new RawOrder(6, "O-105", "C01", money(40000), 1)
        );

        Map<String, Customer> customers = Map.of(
            "C01", new Customer("C01", "A"),
            "C02", new Customer("C02", "B"),
            "C03", new Customer("C03", "A")
        );

        Comparator<RawOrder> newestFirst =
            Comparator.comparingInt(RawOrder::versionNo)
                      .thenComparingLong(RawOrder::ingestSeq);

        // 1. Chọn một phiên bản thắng trên mỗi orderId.
        Map<String, RawOrder> latestByOrderId = new HashMap<>();
        for (RawOrder order : raw) {
            latestByOrderId.merge(
                order.orderId(),
                order,
                (oldValue, newValue) ->
                    newestFirst.compare(oldValue, newValue) >= 0
                        ? oldValue : newValue
            );
        }

        int supersededRows = raw.size() - latestByOrderId.size();
        BigDecimal dedupAmount = latestByOrderId.values().stream()
            .map(RawOrder::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // 2. Mỗi đơn còn lại chỉ tra cứu một khách hàng.
        Map<String, Stats> bySegment = new TreeMap<>();
        List<String> unmatchedOrderIds = new ArrayList<>();
        long matchedRows = 0L;
        BigDecimal matchedAmount = BigDecimal.ZERO;
        BigDecimal unmatchedAmount = BigDecimal.ZERO;

        for (RawOrder order : latestByOrderId.values()) {
            Customer customer = customers.get(order.customerId());
            if (customer == null) {
                unmatchedOrderIds.add(order.orderId());
                unmatchedAmount = unmatchedAmount.add(order.amountVnd());
                continue;
            }

            matchedRows++;
            matchedAmount = matchedAmount.add(order.amountVnd());
            bySegment.merge(
                customer.segment(),
                new Stats(1, order.amountVnd()),
                Stats::plus
            );
        }

        // 3. Đối soát cả số dòng và giá trị tiền.
        long groupCount = bySegment.values().stream()
            .mapToLong(Stats::count).sum();
        BigDecimal groupAmount = bySegment.values().stream()
            .map(Stats::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        require(raw.size() == latestByOrderId.size() + supersededRows,
                "Sai số bản ghi sau dedup");
        require(latestByOrderId.size()
                    == matchedRows + unmatchedOrderIds.size(),
                "Sai số bản ghi sau join");
        require(dedupAmount.compareTo(
                    matchedAmount.add(unmatchedAmount)) == 0,
                "Sai tổng tiền sau join");
        require(groupCount == matchedRows,
                "Sai số đơn sau aggregate");
        require(groupAmount.compareTo(matchedAmount) == 0,
                "Sai tổng tiền sau aggregate");

        System.out.printf(
            "raw=%d, dedup=%d, superseded=%d%n",
            raw.size(), latestByOrderId.size(), supersededRows
        );
        System.out.printf(
            "matched=%d, unmatched=%d, dedupAmount=%s%n",
            matchedRows, unmatchedOrderIds.size(), dedupAmount
        );
        bySegment.forEach((segment, stats) ->
            System.out.printf(
                "%s: count=%d, amount=%s%n",
                segment, stats.count(), stats.amountVnd()
            )
        );
        System.out.println("unmatchedOrderIds=" + unmatchedOrderIds);
    }
}
```

Kết quả (thứ tự của danh sách `unmatchedOrderIds` có thể không được đảm bảo trong dữ liệu tổng quát vì `HashMap` không giữ thứ tự):

```text
raw=6, dedup=5, superseded=1
matched=4, unmatched=1, dedupAmount=360000
A: count=3, amount=210000
B: count=1, amount=80000
unmatchedOrderIds=[O-104]
```

Giải thích:

- `Map.merge` chọn bản có `versionNo` lớn nhất và dùng `ingestSeq` làm khóa phân giải.
- `Map.of` đảm bảo danh mục ví dụ không thể chứa hai khóa giống nhau; trong thực tế phải kiểm tra **nguồn dữ liệu trước khi xây map** để không làm mất dấu sự cố danh mục bị trùng.
- `TreeMap` chỉ giúp in các nhóm theo thứ tự tên; thứ tự duyệt `HashMap` không được dùng làm tiêu chí chọn phiên bản.
- `BigDecimal.compareTo(...) == 0` đối chiếu giá trị số học. `BigDecimal.equals` còn so cả scale, ví dụ `1.0` và `1.00` có thể bị xem là khác.
- `require` khiến job báo lỗi tường minh nếu bất biến vi phạm. Với pipeline production, thay bằng kết quả audit có `runId` và mức độ nghiêm trọng, đồng thời chỉ xuất bản dữ liệu khi vượt qua các quality gate bắt buộc.

**Lưu ý về tính chất join trong ví dụ:** `Map<String, Customer>` biểu diễn quan hệ nhiều đơn → một khách hàng. Nếu dữ liệu danh mục có nhiều dòng cho cùng `customerId` nhưng pipeline cần giữ tất cả, không thể dùng map thường để âm thầm làm mất bản ghi; phải phân loại quan hệ và thực hiện join đúng grain.

## 8. Đối soát tổng hợp: cẩn thận với kiểu số và `NULL`

### Tiền tệ và độ chính xác

Đối với doanh thu, ưu tiên SQL `NUMERIC/DECIMAL` và Java `BigDecimal`, hoặc giá trị nguyên theo đơn vị nhỏ nhất nếu miền giá trị và phép đổi đơn vị được xác định rõ. Tránh `double` cho phép tính tài chính do sai số biểu diễn nhị phân.

Với phép tổng hợp có chuyển đổi tỷ giá hoặc làm tròn, phải so sánh theo **quy tắc làm tròn**:

- Tổng sau chuyển đổi từng dòng rồi làm tròn có thể khác chuyển đổi tổng rồi mới làm tròn.
- Nếu nghiệp vụ yêu cầu làm tròn từng giao dịch, giá trị chuẩn để đối soát phải là **tổng các giá trị đã làm tròn đúng quy tắc**, không phải một phép tính khác chỉ gần bằng.
- Nếu dùng `double` cho số liệu đo lường không đòi hỏi chính xác tuyệt đối, có thể chấp nhận sai số có ngưỡng đã được nghiệp vụ xác nhận; không tùy tiện cho phép chênh lệch đối với tổng tiền.

### `NULL` và giá trị mặc định

Trong SQL:

```sql
SELECT COUNT(*) AS row_count,
       COUNT(amount_vnd) AS non_null_amount_count,
       COALESCE(SUM(amount_vnd), 0) AS total_amount
FROM raw_orders;
```

`COUNT(*)` đếm tất cả hàng; `COUNT(column)` bỏ qua `NULL`. `SUM(column)` bỏ qua giá trị `NULL` và có thể trả `NULL` nếu không có giá trị nào để cộng. Trong dữ liệu mẫu, `amount_vnd` là `NOT NULL`; với nguồn khác cần kiểm tra riêng số giá trị thiếu. Không dùng `COALESCE` để che dữ liệu quan trọng bị thiếu khi chính sách yêu cầu báo lỗi.

Với join, trường khóa phía bên phải `NULL` thường được dùng để xác định unmatched. Nếu khóa phía phải có thể `NULL`, cần chọn một cột nhận diện không-null theo schema hoặc thiết kế phép kiểm tra khác. Cũng phải quy định cách so `NULL` trên khóa join và cách chuẩn hóa chữ hoa/thường, khoảng trắng, ký tự Unicode.

### Đối soát theo từng phân đoạn

Chỉ so tổng toàn hệ thống có thể bỏ sót lỗi bù trừ: vùng A thiếu 100.000 VND trong khi vùng B dư đúng 100.000 VND thì tổng chung vẫn khớp. Hãy so ở nhiều grain:

| Grain đối soát | Câu hỏi |
| --- | --- |
| Toàn batch | Tổng số dòng/số tiền có khớp? |
| Ngày hoặc giờ | Có lệch ranh giới thời gian, dữ liệu đến muộn? |
| Khách hàng / vùng / phân khúc | Có nhóm nào thiếu, dư hoặc bị đổi nhãn? |
| Khóa nghiệp vụ | Có item mất, trùng, sai phiên bản, sai giá trị? |
| Partition / worker | Có dữ liệu giao nhau giữa các partition? |

Nếu dữ liệu đích và nguồn đều đủ chi tiết, có thể dùng `FULL OUTER JOIN` theo khóa hoặc `EXCEPT ALL` hai chiều để phát hiện khác biệt của cả tập, thay vì chỉ so tổng:

```sql
-- Minh họa khi đã có hai bảng cùng schema: expected_rows và actual_rows.
SELECT order_id, amount_vnd FROM expected_rows
EXCEPT ALL
SELECT order_id, amount_vnd FROM actual_rows;

SELECT order_id, amount_vnd FROM actual_rows
EXCEPT ALL
SELECT order_id, amount_vnd FROM expected_rows;
```

`EXCEPT ALL` giữ số lần xuất hiện trong phần chênh lệch, hữu ích để tìm bản ghi dư/trùng. Hai bảng trong ví dụ phải được đọc từ **cùng phạm vi thời gian và snapshot tương đương**, đồng thời kiểu dữ liệu và quy tắc chuẩn hóa phải giống nhau.

## 9. Thiết kế audit và lineage cho mỗi lần chạy

Mỗi lần đối soát nên có mã `runId` hoặc `batchId` và metadata đủ để tái hiện phép tính:

| Trường thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| `run_id` | `orders-2026-11-28-v3` | Ghép các chỉ số thuộc cùng một lần chạy |
| `source_snapshot` | Commit/LSN, file checksum hoặc version | Biết chính xác phạm vi dữ liệu đầu vào |
| `rule_version` | `dedup-v2`, `join-v5` | Giải thích logic đã dùng |
| `stage` | `raw`, `dedup`, `join`, `aggregate` | Xác định công đoạn gây lệch |
| `partition_id` | `2026-11-28/HCM` | Phát hiện lỗi phân vùng hoặc chồng lặp |
| `input_count` / `output_count` | 6 / 5 | Đối soát số dòng |
| `filtered_count` / `superseded_count` / `rejected_count` | 0 / 1 / 0 | Phân biệt nguyên nhân thay đổi |
| `matched_count` / `unmatched_count` | 4 / 1 | Chất lượng ghép và mất liên kết |
| `input_sum` / `output_sum` | Theo grain của bước | Kiểm tra bảo toàn hoặc biến đổi số tiền |
| `validation_status` | `PASS`, `WARN`, `FAIL` | Quyết định có được xuất bản không |

Lineage ở mức bản ghi có thể ghi:

```text
report(segment=A, revenue=210000)
  ├─ O-101 / winning ingest_seq=2 / amount=120000
  ├─ O-103 / winning ingest_seq=4 / amount=50000
  └─ O-105 / winning ingest_seq=6 / amount=40000

O-101 / ingest_seq=1 / amount=100000
  └─ superseded bởi ingest_seq=2

O-104 / ingest_seq=5 / amount=70000
  └─ unmatched customer C99 → quarantine
```

Không cần nhúng toàn bộ danh sách hàng triệu ID vào một dòng báo cáo. Có thể lưu *manifest* chứa nguồn/partition/version, bảng mapping `output_key → source_keys`, log quyết định loại, bộ đếm và checksum theo partition. Lineage phải cân bằng khả năng truy vết với chi phí lưu trữ và quyền truy cập dữ liệu nhạy cảm.

### Quality gate trước khi xuất bản

Một ví dụ chính sách:

1. **FAIL** nếu có khóa trùng sau dedup hoặc join một-một bị fan-out.
2. **FAIL** nếu tổng đầu ra khác tổng đầu vào được kỳ vọng sau khi hạch toán đầy đủ các bản ghi bị loại.
3. **FAIL hoặc QUARANTINE** nếu có unmatched, tùy hợp đồng nghiệp vụ; không bỏ qua im lặng.
4. **WARN** nếu số bản ghi giảm hoặc tăng bất thường so với kỳ vọng lịch sử, ngay cả khi bất biến cứng vẫn đúng.
5. **PUBLISH** khi các gate bắt buộc đạt và ghi lại số liệu audit cùng mã phiên bản.

Với dữ liệu mẫu, **một unmatched là tình huống có chủ đích**. Nếu chính sách yêu cầu `unmatchedCount = 0`, batch mẫu phải ở trạng thái `FAIL` hoặc `WAITING_REPAIR`, dù các phép cộng vẫn đúng.

## 10. Dữ liệu đến muộn, retry, batch và streaming

### Batch và restart

Trong batch, cùng một công đoạn có thể được chạy lại sau khi DB lỗi hoặc worker dừng. Nếu ghi vào bảng đích mà không có unique key/upsert phù hợp, dữ liệu có thể tăng gấp đôi trong khi đầu vào không đổi. Đối soát cần kèm:

- `runId`, snapshot hoặc khoảng dữ liệu đầu vào được cố định.
- Khóa duy nhất của output theo grain (`orderId` hoặc `segment + businessDate`).
- Chính sách `INSERT`, `UPSERT`, replace partition hoặc staging + publish atomically.
- Điểm checkpoint gắn với dữ liệu đã commit; tránh đánh dấu hoàn thành trước khi writer thành công.
- Quy tắc không tính lặp các item đã được xử lý từ lần chạy trước.

**Không coi "restart thành công" là đồng nghĩa "exactly-once end-to-end"** khi pipeline có file, HTTP API hoặc nhiều hệ thống đích không cùng transaction. Cần idempotency và đối soát độc lập ở hệ thống nhận.

### Streaming và dữ liệu đến muộn

Với sự kiện liên tục:

```text
Event source → normalize → dedup(eventId / orderId+version)
             → join dimension theo thời điểm hiệu lực
             → window aggregate
             → sink upsert/retract → reconciliation
```

Các câu hỏi bắt buộc:

- **Event time hay processing time?** Đơn xảy ra lúc 23:59 nhưng đến hệ thống lúc 00:02 sẽ thuộc ngày nào?
- **Watermark / allowed lateness?** Khi nào một cửa sổ được coi là đủ dữ liệu để báo cáo?
- **Correction / retraction?** Khi `O-101` đổi từ 100.000 sang 120.000, phải cộng **chênh lệch 20.000** hoặc phát hành lại giá trị tổng tương ứng, không cộng nguyên 120.000 vào số cũ.
- **State TTL?** Nếu dedup state bị xóa quá sớm, một sự kiện retry đến trễ có thể bị nhận lại như sự kiện mới.
- **Dimension version?** Phân khúc của khách hàng có thể đổi từ A sang B; join cần quy tắc "giá trị hiện tại" hay "giá trị tại thời điểm sự kiện".

Đối soát streaming thường phải chỉ rõ **độ hoàn thiện của cửa sổ** và chính sách cập nhật kết quả. Không thể bắt tổng ở cửa sổ đang mở bằng một snapshot cuối ngày chưa hoàn tất.

### Phân tán nhiều worker

Nếu mỗi worker dedup chỉ trên partition của mình nhưng cùng một `orderId` xuất hiện ở hai partition, toàn cụm có thể giữ **hai bản ghi thắng**. Cần bảo đảm partition theo đúng khóa dedup, hoặc thực hiện một bước hợp nhất/kiểm tra uniqueness toàn cục. Với tổng hợp phân tán, so sánh tổng cục bộ trước/sau shuffle và tổng cuối để phát hiện partition thiếu hoặc double-count.

Trong trường hợp retries và task được chạy lại do lỗi, output sink phải chống ghi lặp. Backpressure và giới hạn truy cập DB/API giúp giảm xác suất timeout và retry gây ra dữ liệu trung gian chồng chéo, nhưng **không thay thế** kiểm tra tính đúng.

## 11. Checklist kiểm chứng và chẩn đoán

| Lỗi quan sát | Nguyên nhân có thể | Kiểm tra trước tiên |
| --- | --- | --- |
| `joinRows > dedupRows` khi mong đợi 1:1 | Khóa dimension trùng, join predicate thiếu | `GROUP BY join_key HAVING COUNT(*) > 1` |
| `joinRows < dedupRows` sau `INNER JOIN` | Mất khóa không khớp | `LEFT JOIN` + `WHERE right_key IS NULL` |
| Dedup vẫn còn khóa trùng | Chọn sai key/grain, xử lý từng partition độc lập | Đếm `COUNT(*)` theo business key sau dedup |
| Dữ liệu mới bị thay bằng bản cũ | Ưu tiên sai timestamp/version, late event | So record thắng và thứ tự phát sinh tại nguồn |
| Tổng sau join lớn hơn trước join | Fan-out hoặc cộng trùng | So tiền và count theo từng orderId trước/sau |
| Tổng báo cáo bằng nhau nhưng nhóm lệch | Phân nhóm sai, chuyển nhãn, lỗi timezone | Đối soát theo `segment`/ngày/khóa |
| Khác biệt `1.0` và `1.00` khi so Java | `BigDecimal.equals` phụ thuộc scale | So `compareTo` hoặc chuẩn hóa scale có quy tắc |
| Batch chạy lại làm tăng số dòng | Sink không idempotent, checkpoint sai | Unique key, runId, log write/commit |
| Streaming tăng tổng sau correction | Cộng event update như giao dịch mới | Dedup theo event ID và phép retract/delta |
| Lệch ngẫu nhiên giữa các lần chạy | Không cùng snapshot, join dimension thay đổi | Chốt nguồn và dimension version, kiểm tra isolation |

Một trình tự điều tra hiệu quả là **định vị công đoạn đầu tiên có bất biến sai**, chọn một vài khóa bị lệch, lần theo lineage và kiểm tra nguyên nhân ở bước đó. Đừng chỉ sửa tổng cuối bằng một phép cộng bù mà không xác định bản ghi nguồn gây sai.

## 12. Bài tập thực hành

**Bài 1 — Đối soát dedup.** Từ dữ liệu mẫu, thêm một bản ghi `O-102` có `version_no = 2` và `amount_vnd = 90000`. Tính lại `rawRows`, `dedupRows`, `supersededRows`, `dedupAmount`, `matchedAmount` và hai tổng theo phân khúc. Nêu rõ bản cũ bị thay thế.

**Bài 2 — Join fan-out.** Thử bỏ unique constraint trên bảng khách hàng trong môi trường thực hành rồi thêm một dòng C01 trùng. Quan sát `joinRows`, `matchedRows` và tổng sau join. Viết câu SQL phát hiện cardinality sai trước khi thực hiện aggregate.

**Bài 3 — Java Stream API.** Mở rộng chương trình Java để lưu lại `List<RawOrder> superseded`, thống kê tổng số tiền của các phiên bản bị thay thế, rồi xuất kết quả đối soát theo `segment`. Chứng minh số dòng và tổng tiền đều khớp với kết quả SQL của cùng snapshot.

**Bài 4 — Đối soát theo khóa.** Tạo hai tập `expected_rows` và `actual_rows` có cùng tổng doanh thu nhưng hoán đổi doanh thu giữa hai đơn. Dùng `EXCEPT ALL` hai chiều hoặc `FULL OUTER JOIN` theo `order_id` để tìm bản ghi khác, giải thích vì sao chỉ so tổng không đủ.

**Bài 5 — Restart.** Sau khi ghi thành công một phần batch, mô phỏng lỗi và chạy lại. Thiết kế `runId`, unique key, transaction và audit để đảm bảo tổng đầu ra không tăng trùng; chỉ rõ cách nhận diện bản ghi đã commit.

**Bài 6 — Streaming correction.** Một cửa sổ đang có tổng 100.000 VND từ O-101 phiên bản 1. Sau đó nhận phiên bản 2 là 120.000 VND. Viết quy tắc cập nhật tổng bằng delta, kiểm tra khi một event bị gửi hai lần và khi bản cũ đến trễ hơn bản mới.

## Ghi nhớ

Đối soát sau **khử trùng lặp** phải chứng minh một khóa nghiệp vụ chỉ có bản ghi thắng và mọi phiên bản bị thay thế đều được giải thích. Đối soát sau **join** phải kiểm soát fan-out, khóa không khớp và sự thay đổi số dòng/giá trị. Đối soát sau **aggregate** phải kiểm tra tổng count và sum theo grain thích hợp, đồng thời so chi tiết theo khóa để phát hiện lỗi có thể bù trừ ở tổng toàn cục.

Trong **DATA_PROCESSING**, những phép kiểm chứng này giúp nối các bước Java Collections, Stream API, SQL, batch và streaming thành một pipeline có thể tin cậy. Hãy lưu metrics, snapshot, phiên bản quy tắc và lineage cho mỗi lần chạy; chỉ công bố kết quả khi các bất biến và quality gate bắt buộc đạt yêu cầu.
