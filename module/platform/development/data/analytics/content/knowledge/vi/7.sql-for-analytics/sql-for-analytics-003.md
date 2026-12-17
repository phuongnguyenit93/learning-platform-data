# Tổng hợp bằng GROUP BY và phân biệt WHERE với HAVING

> **Nguyên tắc:** `WHERE` chọn **những dòng dữ liệu được đưa vào phép tổng hợp**; `GROUP BY` gộp các dòng theo khóa; `HAVING` chọn **những nhóm sau khi đã tổng hợp**. Để trả lời đúng câu hỏi kinh doanh, cần chọn đúng đơn vị đếm, bộ lọc, cách nhóm và ý nghĩa của chỉ số trước khi viết SQL.

Trong chương **SQL cho phân tích** của module **DATA_ANALYTICS**, SQL giúp chuyển câu hỏi kinh doanh thành dữ liệu có cấu trúc để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo bằng Python hoặc R, từ đó đề xuất hành động có căn cứ. `GROUP BY` là một kỹ thuật nền tảng để biến dữ liệu từng giao dịch thành KPI theo ngày, thành phố, nhóm người dùng hoặc chiến dịch. Sự khác biệt giữa `WHERE` và `HAVING` quyết định **số nào được tính vào KPI** và **nhóm nào xuất hiện trong kết quả**.

**Mục tiêu học tập:** Sau bài này, bạn có thể (1) viết truy vấn nhóm và tính chỉ số; (2) giải thích thứ tự xử lý logic của `WHERE`, `GROUP BY` và `HAVING`; (3) phân biệt lọc dòng với lọc nhóm; (4) xử lý `NULL`, mẫu số và đếm trùng; (5) kiểm tra số tổng hợp bằng truy vấn đối soát; (6) áp dụng vào một câu hỏi kinh doanh thực tế.

## 1. Bắt đầu từ câu hỏi kinh doanh và đơn vị quan sát

Một nền tảng cho thuê cần biết:

> “Trong hai ngày 01–02/12/2026, mỗi thành phố có bao nhiêu **đơn đặt chỗ tạo trong kỳ đang ở trạng thái xác nhận tại thời điểm trích xuất**? Thành phố nào có ít nhất hai đơn như vậy?”

Trước khi viết SQL, phải xác định:

| Thành phần | Định nghĩa trong bài |
|---|---|
| Đơn vị quan sát (*grain*) | Một dòng đại diện cho một đơn đặt chỗ, khóa `booking_id` duy nhất. |
| Thời gian | Ngày tạo đơn `booked_date` thuộc 01–02/12/2026, bao gồm cả hai ngày. |
| Trạng thái | `status = 'confirmed'` tại **thời điểm trích xuất**. |
| Nhóm so sánh | `city`, mỗi đơn thuộc đúng một thành phố. |
| Chỉ số chính | `COUNT(*)` sau khi đã lọc đơn đủ điều kiện, do bảng có một dòng/đơn. |
| Điều kiện chọn nhóm | Chỉ hiển thị thành phố có **ít nhất 2 đơn xác nhận**. |
| Hạn chế diễn giải | Đây không phải “số đơn được xác nhận lần đầu trong hai ngày”; muốn đo chỉ số đó cần trường thời điểm chuyển trạng thái hoặc lịch sử sự kiện. |

Việc phân biệt **ngày tạo đơn** và **ngày xác nhận** rất quan trọng. Một truy vấn SQL có thể chạy hoàn toàn hợp lệ nhưng trả lời sai câu hỏi nếu dùng nhầm mốc thời gian.

## 2. Bộ dữ liệu mẫu tự chứa

Toàn bộ dữ kiện dưới đây là **dữ liệu giả định phục vụ học tập**, không phải dữ liệu thật của doanh nghiệp. Mã minh họa theo cú pháp **PostgreSQL**; các hệ quản trị khác có thể khác nhẹ ở cách tạo bảng tạm, kiểu ngày hoặc hàm làm tròn.

```sql
-- Chạy trong một phiên PostgreSQL. Bảng tạm chỉ tồn tại trong phiên này.
CREATE TEMP TABLE rental_bookings (
    booking_id       INTEGER PRIMARY KEY,
    customer_id      VARCHAR(10) NOT NULL,
    city             VARCHAR(30) NOT NULL,
    status           VARCHAR(12) NOT NULL,
    booked_date      DATE NOT NULL,
    gross_amount_vnd BIGINT
);

INSERT INTO rental_bookings
    (booking_id, customer_id, city, status, booked_date, gross_amount_vnd)
VALUES
    (101, 'U01', 'Ho Chi Minh', 'confirmed', DATE '2026-12-01', 400000),
    (102, 'U02', 'Ho Chi Minh', 'confirmed', DATE '2026-12-01', 600000),
    (103, 'U01', 'Ho Chi Minh', 'cancelled', DATE '2026-12-01', 300000),
    (104, 'U03', 'Ho Chi Minh', 'confirmed', DATE '2026-12-02', 250000),
    (105, 'U04', 'Ha Noi',      'confirmed', DATE '2026-12-01', 700000),
    (106, 'U05', 'Ha Noi',      'confirmed', DATE '2026-12-02', 500000),
    (107, 'U06', 'Ha Noi',      'pending',   DATE '2026-12-02', 200000),
    (108, 'U07', 'Da Nang',     'confirmed', DATE '2026-12-01', 350000),
    (109, 'U08', 'Da Nang',     'confirmed', DATE '2026-12-02', NULL),
    (110, 'U09', 'Da Nang',     'cancelled', DATE '2026-12-02', 150000);
```

Bảng có **10 đơn**, trong đó **7 đơn hiện có trạng thái `confirmed`**, **2 đơn `cancelled`**, **1 đơn `pending`**. Có **một đơn xác nhận thiếu giá trị `gross_amount_vnd`** (đơn 109). Số tiền này là giá trị đặt chỗ được lưu trong nguồn mẫu, **không mặc định là doanh thu đã ghi nhận hay lợi nhuận**.

### Truy vấn kiểm tra dữ liệu trước khi tổng hợp

```sql
SELECT
    COUNT(*) AS all_bookings,
    COUNT(DISTINCT booking_id) AS distinct_booking_ids,
    SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END)
        AS confirmed_bookings
FROM rental_bookings;
```

Kết quả dự kiến: `all_bookings = 10`, `distinct_booking_ids = 10` và `confirmed_bookings = 7`. Đây là kiểm tra quan trọng: `COUNT(*)` chỉ đại diện cho “số đơn” khi grain của bảng thực sự là **một dòng trên mỗi đơn**.

## 3. GROUP BY làm gì?

`GROUP BY` gom các dòng có cùng giá trị khóa nhóm rồi tạo **một dòng kết quả cho mỗi nhóm**. Trong mỗi nhóm, các hàm tổng hợp tính trên các dòng thuộc nhóm đó.

```sql
SELECT
    city,
    COUNT(*) AS total_bookings
FROM rental_bookings
GROUP BY city
ORDER BY total_bookings DESC, city;
```

Kết quả:

| city | total_bookings |
|---|---:|
| Ho Chi Minh | 4 |
| Da Nang | 3 |
| Ha Noi | 3 |

Truy vấn này **chưa lọc trạng thái**. Nó đếm tổng số đơn ở từng thành phố: 4 + 3 + 3 = **10**. Để đếm đơn xác nhận, cần thêm điều kiện phù hợp.

### Những hàm tổng hợp thường dùng

| Hàm | Công dụng | Điểm cần nhớ |
|---|---|---|
| `COUNT(*)` | Đếm tất cả dòng trong nhóm | Bao gồm dòng có cột khác bằng `NULL`. |
| `COUNT(gross_amount_vnd)` | Đếm dòng có giá trị số tiền **không NULL** | Không đồng nghĩa số đơn; đơn 109 không được tính. |
| `COUNT(DISTINCT customer_id)` | Đếm số khách khác nhau trong nhóm | Bỏ qua `NULL`; hai đơn của cùng khách chỉ tính một khách. |
| `SUM(gross_amount_vnd)` | Cộng các số tiền có giá trị | Bỏ qua `NULL`; nếu tất cả đầu vào đều `NULL`, kết quả là `NULL`. |
| `AVG(gross_amount_vnd)` | Trung bình các số tiền có giá trị | Bỏ qua `NULL`, nên mẫu số là `COUNT(gross_amount_vnd)`. |
| `MIN(...)` và `MAX(...)` | Giá trị nhỏ nhất, lớn nhất của nhóm | Dùng được với ngày và nhiều kiểu dữ liệu phù hợp. |

Ví dụ: nếu chỉ lọc đơn xác nhận của **Da Nang**, có 2 đơn nhưng một đơn thiếu giá trị tiền; `COUNT(*) = 2`, `COUNT(gross_amount_vnd) = 1` và `SUM(gross_amount_vnd) = 350000`. Không được diễn giải 350.000 đồng là toàn bộ giá trị đơn đã được xác nhận nếu chưa xử lý giá trị thiếu.

### Nhóm theo nhiều cột

```sql
SELECT
    booked_date,
    status,
    COUNT(*) AS bookings
FROM rental_bookings
GROUP BY booked_date, status
ORDER BY booked_date, status;
```

Mỗi nhóm được xác định bởi **cặp (`booked_date`, `status`)**, không chỉ theo ngày. Kết quả có năm nhóm:

| booked_date | status | bookings |
|---|---|---:|
| 2026-12-01 | cancelled | 1 |
| 2026-12-01 | confirmed | 4 |
| 2026-12-02 | cancelled | 1 |
| 2026-12-02 | confirmed | 3 |
| 2026-12-02 | pending | 1 |

Tổng là 1 + 4 + 1 + 3 + 1 = **10**. Đổi khóa nhóm sẽ đổi grain của **bảng kết quả**.

## 4. WHERE và HAVING khác nhau ở thời điểm lọc

Một cách nhìn hữu ích về **thứ tự xử lý logic**:

```mermaid
flowchart TD
    A["FROM / JOIN: tạo tập dòng nguồn"] --> B["WHERE: lọc từng dòng trước khi nhóm"]
    B --> C["GROUP BY: tạo các nhóm"]
    C --> D["Tính các biểu thức tổng hợp cho từng nhóm"]
    D --> E["HAVING: loại các nhóm không đủ điều kiện"]
    E --> F["SELECT: tạo cột kết quả"]
    F --> G["ORDER BY / LIMIT: sắp xếp và giới hạn kết quả"]
```

Đây là **mô hình logic để hiểu ý nghĩa truy vấn**, không phải cam kết hệ quản trị thực thi vật lý từng bước theo đúng thứ tự đó. Bộ tối ưu hóa SQL có thể thay đổi kế hoạch chạy nhưng phải giữ ngữ nghĩa kết quả.

| Tiêu chí | `WHERE` | `HAVING` |
|---|---|---|
| Thời điểm logic | **Trước** `GROUP BY` | **Sau** `GROUP BY` và tính tổng hợp |
| Lọc đối tượng | **Dòng nguồn** | **Nhóm tổng hợp** |
| Điều kiện điển hình | `status = 'confirmed'`, `booked_date >= ...` | `COUNT(*) >= 2`, `SUM(gross_amount_vnd) >= ...` |
| Có dùng hàm tổng hợp trực tiếp? | **Không**, không thể `WHERE COUNT(*) >= 2` trong cùng mức truy vấn | **Có**, ví dụ `HAVING COUNT(*) >= 2` |
| Mục đích chính | Quy định **những quan sát nào được tính** | Quy định **những nhóm nào được hiển thị** |

Cú pháp nền tảng:

```sql
SELECT
    group_column,
    AGGREGATE_FUNCTION(measure_column) AS metric
FROM source_table
WHERE row_condition
GROUP BY group_column
HAVING aggregate_condition
ORDER BY metric DESC;
```

Nếu chỉ cần lọc dòng, dùng `WHERE`. Nếu cần tiêu chí trên **kết quả tổng hợp**, dùng `HAVING`. Không phải truy vấn nào cũng cần cả hai.

## 5. Ví dụ xuyên suốt: Thành phố nào có ít nhất hai đơn xác nhận?

Trả lời đúng câu hỏi ở mục 1:

```sql
SELECT
    city,
    COUNT(*) AS confirmed_orders,
    COUNT(DISTINCT customer_id) AS distinct_customers,
    SUM(gross_amount_vnd) AS known_gross_vnd,
    COUNT(gross_amount_vnd) AS orders_with_amount
FROM rental_bookings
WHERE booked_date >= DATE '2026-12-01'
  AND booked_date <  DATE '2026-12-03'
  AND status = 'confirmed'
GROUP BY city
HAVING COUNT(*) >= 2
ORDER BY confirmed_orders DESC, known_gross_vnd DESC;
```

| city | confirmed_orders | distinct_customers | known_gross_vnd | orders_with_amount |
|---|---:|---:|---:|---:|
| Ho Chi Minh | 3 | 3 | 1.250.000 | 3 |
| Ha Noi | 2 | 2 | 1.200.000 | 2 |
| Da Nang | 2 | 2 | 350.000 | 1 |

**Giải thích từng bước:**

1. `WHERE` giữ các dòng có ngày tạo đơn từ **01/12 đến trước 03/12** và `status = 'confirmed'`. Trong dữ liệu mẫu có 7 dòng thỏa điều kiện.
2. `GROUP BY city` chia 7 dòng thành ba nhóm thành phố.
3. `COUNT(*)` đếm 3, 2, 2; `SUM` cộng các giá trị tiền có mặt trong từng nhóm.
4. `HAVING COUNT(*) >= 2` chỉ giữ nhóm có ít nhất hai dòng đủ điều kiện. **Cả ba nhóm** đều đạt.
5. `ORDER BY` xếp nhóm có số đơn lớn hơn trước; với hai nhóm cùng hai đơn, nhóm có giá trị tiền đã biết cao hơn đứng trước.

Nếu thay `HAVING COUNT(*) >= 2` bằng `HAVING COUNT(*) >= 3`, chỉ còn **Ho Chi Minh**. Các đơn của Ha Noi và Da Nang không bị xóa khỏi bảng nguồn; chỉ **hai dòng kết quả nhóm** bị lọc khỏi báo cáo.

### Vì sao không viết WHERE COUNT(*) >= 2?

```sql
-- SAI: Hàm tổng hợp không hợp lệ trong WHERE ở cùng mức truy vấn.
SELECT city, COUNT(*)
FROM rental_bookings
WHERE COUNT(*) >= 2
GROUP BY city;
```

Ở thời điểm `WHERE` được đánh giá về mặt logic, các nhóm và kết quả `COUNT(*)` chưa được hình thành.

### Vì sao không dùng HAVING để thay WHERE?

Một điều kiện như `status = 'confirmed'` đang xác định **dòng nào đủ điều kiện để tính KPI**. Nếu nhóm theo `city`, trong mỗi thành phố có thể có cả `confirmed` và `cancelled`; không tồn tại một `status` duy nhất đại diện cho nhóm. Nhiều hệ quản trị sẽ báo lỗi khi viết `HAVING status = 'confirmed'` mà không nhóm theo `status`; một số cấu hình cho cú pháp lỏng hơn nhưng kết quả không đáng tin về ngữ nghĩa.

Để đếm **chỉ các đơn xác nhận**, hãy lọc `status` ở `WHERE` trước khi tổng hợp. `HAVING` dùng cho điều kiện **trên kết quả nhóm**, ví dụ “ít nhất hai đơn”.

## 6. Hai bài toán nhìn gần giống nhưng cho kết quả khác nhau

### Bài toán A: Chọn **đơn có tiền từ 500.000 đồng** rồi đếm

```sql
SELECT
    city,
    COUNT(*) AS large_confirmed_orders
FROM rental_bookings
WHERE status = 'confirmed'
  AND booked_date >= DATE '2026-12-01'
  AND booked_date <  DATE '2026-12-03'
  AND gross_amount_vnd >= 500000
GROUP BY city
ORDER BY city;
```

Kết quả:

| city | large_confirmed_orders |
|---|---:|
| Ha Noi | 2 |
| Ho Chi Minh | 1 |

`WHERE gross_amount_vnd >= 500000` loại từng đơn nhỏ hơn 500.000 và loại cả đơn có `NULL` ở trường số tiền, vì so sánh với `NULL` không cho kết quả `TRUE`. Da Nang không có đơn nào thỏa nên **không xuất hiện** thành một nhóm bằng 0.

### Bài toán B: Chọn **thành phố có tổng giá trị đã biết từ 1 triệu đồng**

```sql
SELECT
    city,
    COUNT(*) AS confirmed_orders,
    SUM(gross_amount_vnd) AS known_gross_vnd
FROM rental_bookings
WHERE status = 'confirmed'
  AND booked_date >= DATE '2026-12-01'
  AND booked_date <  DATE '2026-12-03'
GROUP BY city
HAVING SUM(gross_amount_vnd) >= 1000000
ORDER BY known_gross_vnd DESC;
```

Kết quả:

| city | confirmed_orders | known_gross_vnd |
|---|---:|---:|
| Ho Chi Minh | 3 | 1.250.000 |
| Ha Noi | 2 | 1.200.000 |

Hai câu hỏi **khác bản chất**: bài toán A chọn **đơn lớn** trước khi đếm; bài toán B cộng giá trị các **đơn đủ điều kiện** trước khi chọn **thành phố có tổng lớn**.

Da Nang bị loại ở bài toán B vì tổng **số tiền đã ghi nhận** chỉ 350.000 đồng. Tuy nhiên, một đơn xác nhận còn thiếu số tiền nên **không đủ cơ sở khẳng định tổng giá trị thực tế của thành phố này dưới 1 triệu đồng**.

Nếu yêu cầu nghiệp vụ là **chỉ đánh giá thành phố có số tiền của tất cả đơn xác nhận đã đầy đủ**, có thể dùng điều kiện bổ sung:

```sql
HAVING COUNT(*) >= 2
   AND COUNT(gross_amount_vnd) = COUNT(*)
   AND SUM(gross_amount_vnd) >= 1000000
```

Điều kiện thứ hai đánh dấu mức đầy đủ dữ liệu, không tự điền tiền còn thiếu bằng 0. Dùng nó trong truy vấn `GROUP BY city` tương ứng, không chạy riêng đoạn `HAVING`.

## 7. Tính tỷ lệ: Cẩn thận bộ lọc làm biến mất mẫu số

Câu hỏi mới: “Trong số **tất cả đơn được tạo** ở mỗi thành phố trong hai ngày, tỷ lệ đơn đang xác nhận là bao nhiêu?”

Nếu đặt `WHERE status = 'confirmed'`, các đơn hủy và chờ sẽ bị loại khỏi **mẫu số**; mỗi nhóm còn lại chỉ chứa đơn xác nhận, tỷ lệ sẽ thành **100%**, không phản ánh tỷ lệ trên mọi đơn đã tạo.

Cách đúng là giữ tất cả đơn trong kỳ và **tổng hợp có điều kiện**:

```sql
SELECT
    city,
    COUNT(*) AS total_bookings,
    SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END)
        AS confirmed_bookings,
    ROUND(
        100.0 * SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        1
    ) AS confirmed_rate_pct
FROM rental_bookings
WHERE booked_date >= DATE '2026-12-01'
  AND booked_date <  DATE '2026-12-03'
GROUP BY city
ORDER BY total_bookings DESC, city;
```

| city | total_bookings | confirmed_bookings | confirmed_rate_pct |
|---|---:|---:|---:|
| Ho Chi Minh | 4 | 3 | 75,0% |
| Da Nang | 3 | 2 | 66,7% |
| Ha Noi | 3 | 2 | 66,7% |

`SUM(CASE WHEN ... THEN 1 ELSE 0 END)` đếm đơn thỏa điều kiện **trong mỗi nhóm**, nhưng không xóa các dòng khác khỏi `COUNT(*)`. `NULLIF(COUNT(*), 0)` giúp tránh chia cho 0 khi biểu thức được tái sử dụng trong báo cáo có cấu trúc khác; với nhóm hiện hữu từ bảng này, `COUNT(*)` vốn đã lớn hơn 0.

**Lưu ý:** Nếu cột `status` có `NULL`, biểu thức `CASE` ở trên coi chúng là chưa xác nhận trong mẫu số. Đó là một lựa chọn nghiệp vụ cần được ghi rõ; có thể phải tách nhóm “không rõ trạng thái” thay vì ngầm coi là thất bại.

## 8. Dùng HAVING cho nhiều tiêu chí; dùng CTE khi cần giải thích rõ

Yêu cầu: “Lấy thành phố có **ít nhất 2 đơn xác nhận**, có **đủ số tiền cho các đơn đó** và tổng giá trị tiền đã ghi nhận từ **1.000.000 đồng**.”

```sql
SELECT
    city,
    COUNT(*) AS confirmed_orders,
    SUM(gross_amount_vnd) AS known_gross_vnd
FROM rental_bookings
WHERE status = 'confirmed'
  AND booked_date >= DATE '2026-12-01'
  AND booked_date <  DATE '2026-12-03'
GROUP BY city
HAVING COUNT(*) >= 2
   AND COUNT(gross_amount_vnd) = COUNT(*)
   AND SUM(gross_amount_vnd) >= 1000000
ORDER BY known_gross_vnd DESC;
```

Chỉ còn **Ho Chi Minh** và **Ha Noi**, vì cả hai thỏa ba điều kiện. Dùng `HAVING COUNT(gross_amount_vnd) = COUNT(*)` để tách tiêu chuẩn **độ đầy đủ** khỏi tiêu chuẩn **ngưỡng giá trị**.

Một lựa chọn khác, dễ mở rộng khi báo cáo có nhiều KPI, là dùng **CTE** để tạo bảng tổng hợp rồi lọc ở truy vấn bên ngoài:

```sql
WITH city_metrics AS (
    SELECT
        city,
        COUNT(*) AS confirmed_orders,
        COUNT(gross_amount_vnd) AS orders_with_amount,
        SUM(gross_amount_vnd) AS known_gross_vnd
    FROM rental_bookings
    WHERE status = 'confirmed'
      AND booked_date >= DATE '2026-12-01'
      AND booked_date <  DATE '2026-12-03'
    GROUP BY city
)
SELECT
    city, confirmed_orders, known_gross_vnd
FROM city_metrics
WHERE confirmed_orders >= 2
  AND orders_with_amount = confirmed_orders
  AND known_gross_vnd >= 1000000
ORDER BY known_gross_vnd DESC;
```

Ở **truy vấn ngoài**, `WHERE confirmed_orders >= 2` là hợp lệ vì `confirmed_orders` lúc này đã trở thành **cột thông thường của kết quả CTE**. Đây không phải `WHERE COUNT(*)` ở cùng mức truy vấn.

CTE cũng giúp viết rõ tên chỉ số và tổ chức kiểm tra khi SQL dài; bản thân việc dùng CTE không bảo đảm truy vấn luôn chạy nhanh hơn. Hiệu năng phụ thuộc hệ quản trị, dữ liệu, chỉ mục và kế hoạch thực thi.

## 9. Các lỗi thường gặp với GROUP BY, WHERE và HAVING

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `WHERE COUNT(*) >= 2` | Sai cú pháp/ngữ nghĩa vì tổng hợp chưa hình thành trong `WHERE`. | Dùng `HAVING COUNT(*) >= 2` hoặc nhóm trong CTE rồi lọc ở truy vấn ngoài. |
| Chọn cột không nhóm, không tổng hợp | `SELECT city, customer_id, COUNT(*) ... GROUP BY city` không có một `customer_id` duy nhất cho nhóm. | Thêm khóa nhóm nếu đúng mục tiêu hoặc tổng hợp trường theo quy tắc rõ ràng. |
| Đổi `WHERE status = 'confirmed'` thành `HAVING` | Các dòng không đạt điều kiện có thể vẫn tham gia tính KPI hoặc truy vấn bị lỗi. | Lọc dòng đủ điều kiện trong `WHERE`; lọc ngưỡng nhóm trong `HAVING`. |
| Đếm dòng sau khi join một-nhiều | Một đơn có 3 dòng thanh toán có thể thành 3 dòng, làm `COUNT(*)` tăng ảo. | Kiểm tra grain và join, tiền tổng hợp bảng con hoặc đếm distinct khóa theo câu hỏi. |
| Dùng `COUNT(amount)` như số đơn | Các đơn thiếu tiền bị loại khỏi phép đếm. | Dùng `COUNT(*)` nếu một dòng/đơn; báo `COUNT(amount)` riêng như độ phủ dữ liệu. |
| Lấy `SUM(amount)` khi có tiền thiếu rồi gọi là tổng doanh thu | Tổng có thể thiếu và số tiền đặt chỗ không nhất thiết là doanh thu. | Đặt tên đúng, đo tỷ lệ đầy đủ, dùng nguồn tài chính nếu cần doanh thu. |
| Dùng `HAVING COUNT(*) >= 2` mà không kiểm tra cỡ nhóm | Nhóm cỡ 2 có thể biến động mạnh giữa các ngày. | Báo cỡ mẫu, kỳ đo, phân khúc; không tự suy kết quả nhân quả. |
| Nhầm ngày đặt với ngày xác nhận | Chọn sai cohort và báo sai KPI. | Thống nhất timestamp và định nghĩa trạng thái trước khi lọc. |
| Dùng `BETWEEN` cho timestamp ngày | Có thể làm thiếu giờ/phút/giây cuối ngày hoặc đếm chồng mốc biên. | Dùng khoảng nửa mở `>= start AND < next_day` với timezone thống nhất. |
| Coi biến mất khỏi `GROUP BY` là bằng 0 | Nhóm không có dòng phù hợp sẽ **không xuất hiện** ở kết quả. | Muốn hiển thị nhóm 0, bắt đầu từ bảng danh mục thành phố rồi `LEFT JOIN` dữ liệu đã tổng hợp và `COALESCE` phù hợp. |
| Tin vào thứ tự không có `ORDER BY` | Thứ tự kết quả thay đổi khi kế hoạch truy vấn thay đổi. | Thêm `ORDER BY` rõ ràng; không xem `GROUP BY` là sắp xếp. |

### Chú ý về NULL, alias và khả năng chạy trên hệ quản trị khác

- `GROUP BY` thường đặt các dòng có khóa nhóm `NULL` vào **cùng một nhóm**. Điều đó không có nghĩa mọi khách hàng thiếu `customer_id` là cùng một người; cần quy tắc chất lượng dữ liệu riêng.
- `COUNT(DISTINCT customer_id)` loại trừ `NULL`; `COUNT(*)` vẫn đếm dòng. Hai phép tính chỉ trả lời cùng một câu hỏi khi định nghĩa và dữ liệu hỗ trợ.
- Trong PostgreSQL, alias tạo ở `SELECT` có thể dùng trong `ORDER BY`, nhưng **không dựa vào alias đó trong `HAVING` tại cùng mức**. Viết `HAVING COUNT(*) >= 2` hoặc dùng CTE để lọc alias ở bên ngoài.
- Một số hệ quản trị có cú pháp `FILTER (WHERE ...)` cho phép tổng hợp có điều kiện, nhưng `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` dễ chuyển đổi giữa nhiều hệ hơn.
- Với cột timestamp có giờ và timezone, nên chuẩn hóa mốc ngày tại cùng múi giờ nghiệp vụ. Dữ liệu mẫu dùng kiểu `DATE` để tập trung vào cách tổng hợp.

## 10. Kiểm tra kết quả tổng hợp trước khi ra quyết định

Với số liệu trong bài, hãy kiểm tra ba điều:

**(1) Tổng nhóm bằng tổng dòng đủ điều kiện**, khi một đơn chỉ thuộc một nhóm thành phố.

```sql
SELECT COUNT(*) AS confirmed_rows
FROM rental_bookings
WHERE status = 'confirmed'
  AND booked_date >= DATE '2026-12-01'
  AND booked_date <  DATE '2026-12-03';
```

Kết quả là **7**, phải bằng 3 + 2 + 2 trong bảng nhóm.

**(2) Không có nhóm bất thường do khóa trống hoặc bản ghi trùng.** Bảng mẫu có `booking_id` là khóa chính và `city NOT NULL`, nhưng dữ liệu thực tế có thể không có ràng buộc đó. Khi dùng bảng sự kiện chứa nhiều dòng cho một đơn, cần xác định lại grain trước khi tính `COUNT(*)`.

**(3) Kết quả có trả lời đúng câu hỏi kinh doanh không?** `7` ở ví dụ là **số đơn tạo trong kỳ và đang xác nhận lúc trích xuất**, chưa phải số lượt xác nhận mới phát sinh trong kỳ. Nếu nhóm vận hành muốn đo số sự kiện xác nhận mới, phải dùng `first_confirmed_at` hoặc lịch sử trạng thái phù hợp, và tổng có thể khác.

Để phục vụ thử nghiệm, phân khúc hoặc dự báo bằng Python/R, có thể lấy bảng `city_metrics` làm đầu vào **nếu** đơn vị, trạng thái, thời gian và chất lượng dữ liệu đã đúng với thiết kế phân tích. Một báo cáo có tỷ lệ chuyển đổi cao hơn không tự chứng minh thay đổi giao diện đã gây ra mức tăng; kiểm định tác động vẫn cần thiết kế phù hợp.

## 11. Mẫu chuyển câu hỏi sang câu truy vấn

Trước khi viết một truy vấn `GROUP BY`, điền các thành phần sau:

```text
1. Quyết định kinh doanh sẽ dùng bảng tổng hợp này để làm gì?
2. Mỗi dòng ở nguồn đại diện cho điều gì (grain, khóa duy nhất)?
3. Những dòng nào được tính? (điều kiện WHERE)
4. Đơn vị nhóm là gì? (các cột GROUP BY)
5. Chỉ số cần tính là COUNT(*), COUNT(DISTINCT ...),
   SUM, AVG hay công thức có điều kiện?
6. Nhóm nào đủ điều kiện xuất hiện? (điều kiện HAVING)
7. NULL, bản ghi trùng, timezone và ngày trễ được xử lý thế nào?
8. Kiểm tra đối soát tổng nhóm với tổng nguồn ra sao?
9. Có được phép diễn giải kết quả là sự khác biệt,
   xu hướng, tác động nhân quả hay chỉ là mô tả?
```

Sự phân biệt ở mục 3–6 là chìa khóa để chuyển **yêu cầu kinh doanh** thành **SQL đúng nghĩa**.

## 12. Bài tập tự kiểm tra

Hãy dựa vào bảng mẫu 10 đơn ở mục 2. Nên tự viết truy vấn trước khi mở gợi ý.

**Bài 1 — GROUP BY cơ bản.** Viết truy vấn tính số đơn theo `city` **không lọc trạng thái**. Thành phố nào có nhiều đơn nhất?

**Bài 2 — WHERE hay HAVING?** Chỉ lấy thành phố có **ít nhất ba đơn đang xác nhận** trong hai ngày. Cần viết điều kiện `status = 'confirmed'` ở đâu và điều kiện `COUNT(*) >= 3` ở đâu? Có bao nhiêu thành phố đạt?

**Bài 3 — Tử số và mẫu số.** Tính tỷ lệ đơn hiện đang xác nhận trong **mọi đơn tạo trong kỳ** tại Da Nang. Vì sao thêm `WHERE status = 'confirmed'` vào truy vấn tỷ lệ sẽ gây hiểu nhầm?

**Bài 4 — COUNT(*) và COUNT(cột).** Sau khi lọc đơn đang xác nhận, tại Da Nang có bao nhiêu đơn, bao nhiêu đơn có giá trị tiền, tổng tiền đã biết và trung bình tiền trên các đơn **có giá trị**?

**Bài 5 — Lọc dòng hay lọc nhóm?** Bạn cần chọn thành phố có **tổng tiền đã biết của các đơn xác nhận từ 1.000.000 đồng**. Chọn `WHERE gross_amount_vnd >= 1000000` hay `HAVING SUM(gross_amount_vnd) >= 1000000`? Vì sao?

**Bài 6 — Xử lý quan hệ một-nhiều.** Một đơn có hai dòng thanh toán và được join với bảng đơn trước khi `GROUP BY city`. Vì sao `COUNT(*)` có thể sai? Hãy đề xuất cách chuẩn hóa đơn vị đếm.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** `SELECT city, COUNT(*) FROM rental_bookings GROUP BY city;` cho Ho Chi Minh 4, Ha Noi 3, Da Nang 3. **Ho Chi Minh** nhiều nhất.
- **Bài 2:** Dùng `WHERE status = 'confirmed'` và bộ lọc `booked_date` trước khi nhóm; dùng `GROUP BY city HAVING COUNT(*) >= 3`. Chỉ **Ho Chi Minh** với 3 đơn đạt.
- **Bài 3:** Da Nang có 3 đơn tạo trong kỳ, 2 đơn hiện xác nhận: **2/3 = 66,7%**. `WHERE status = 'confirmed'` loại đơn bị hủy khỏi mẫu số và có thể làm tỷ lệ thành 100%.
- **Bài 4:** `COUNT(*) = 2`, `COUNT(gross_amount_vnd) = 1`, `SUM(gross_amount_vnd) = 350000`, `AVG(gross_amount_vnd) = 350000`. Trung bình này **không** đại diện cho cả hai đơn vì có một giá trị thiếu.
- **Bài 5:** Cần `HAVING SUM(gross_amount_vnd) >= 1000000` sau `GROUP BY city`; `WHERE gross_amount_vnd >= 1000000` sẽ lọc **đơn riêng lẻ**, không kiểm tra tổng theo thành phố. Theo số tiền đã biết có Ho Chi Minh và Ha Noi đạt; phải lưu ý độ thiếu dữ liệu ở Da Nang.
- **Bài 6:** Join 1–n nhân bản dòng một đơn. Cần tiền tổng hợp thanh toán theo `booking_id` trước khi join, hoặc đếm `COUNT(DISTINCT booking_id)` khi đúng với mục tiêu; vẫn phải kiểm tra các phép tính tiền và bộ lọc sau join.

</details>

## Ghi nhớ

- **`WHERE` lọc dòng, `GROUP BY` tạo nhóm, `HAVING` lọc nhóm.**
- Cần xác định **grain, trạng thái, kỳ đo và mẫu số** trước khi chọn hàm tổng hợp.
- `COUNT(*)`, `COUNT(cột)`, `COUNT(DISTINCT cột)` và `SUM(cột)` trả lời những câu hỏi khác nhau, nhất là khi có `NULL` và join một-nhiều.
- Khi tỷ lệ cần mẫu số là **tất cả đơn**, dùng tổng hợp có điều kiện để đếm tử số mà không vô tình loại mẫu số.
- Kiểm tra tổng nhóm với nguồn và diễn giải kết quả đúng phạm vi; **SQL tính đúng không thể thay thế định nghĩa kinh doanh đúng**.

