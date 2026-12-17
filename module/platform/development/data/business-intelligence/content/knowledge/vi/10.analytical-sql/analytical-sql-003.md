# Phân biệt COUNT(*), COUNT(cột) và COUNT(DISTINCT cột) khi có giá trị NULL

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích chính xác sự khác nhau giữa `COUNT(*)`, `COUNT(cột)` và `COUNT(DISTINCT cột)`, đặc biệt khi cột chứa `NULL`.
2. Tính bằng tay kết quả ba cách đếm trên dữ liệu đơn hàng, cả khi có `WHERE`, `GROUP BY` và nhiều bản ghi cùng một khách hàng.
3. Phân biệt **số dòng**, **số giá trị có dữ liệu** và **số giá trị duy nhất có dữ liệu**, rồi liên hệ đến định nghĩa KPI trong Business Intelligence (BI).
4. Nhận diện lỗi đếm sau `JOIN`, lỗi đếm điều kiện bằng `CASE`, và lỗi cộng các kết quả `COUNT(DISTINCT)` ở nhiều nhóm.
5. Thiết kế truy vấn và tiêu chí đối soát cho báo cáo Excel, Power BI, Tableau hoặc Looker dựa trên dữ liệu SQL.

## 1. Tại sao một câu lệnh COUNT có thể làm sai KPI?

Trong hệ thống **BUSINESS_INTELLIGENCE**, nhóm phân tích dùng SQL để chuẩn hóa chỉ số, lập mô hình dữ liệu, kiểm tra chất lượng và tạo bảng dữ liệu cho dashboard. Những câu hỏi nhìn có vẻ gần nhau thực ra khác nhau:

- “Có bao nhiêu **đơn hàng** hoàn thành?” → đếm đơn hợp lệ theo khóa và mức hạt.
- “Bao nhiêu đơn có **mã khách hàng**?” → đếm các đơn có `customer_id` khác `NULL`.
- “Có bao nhiêu **khách hàng được nhận diện khác nhau** đã mua?” → đếm mã khách duy nhất, bỏ `NULL`.
- “Bao nhiêu đơn **chưa gắn được khách hàng**?” → đếm các dòng có `customer_id IS NULL`.

Nếu gọi `COUNT(customer_id)` là số khách hàng, người đọc sẽ nhầm **số đơn đã gắn mã khách** thành **số khách khác nhau**. Nếu gọi `COUNT(DISTINCT customer_id)` là tổng người mua bao gồm khách vãng lai, báo cáo sẽ bỏ qua các đơn thiếu mã và không thể tự suy ra số người mua ẩn danh. Vì vậy, phép đếm phải gắn với **đối tượng nghiệp vụ, mức hạt và phạm vi lọc**.

## 2. NULL và ba quy tắc COUNT

`NULL` trong SQL biểu thị giá trị **không có/không xác định/không áp dụng theo quy ước dữ liệu**, không đồng nghĩa với số `0`, chuỗi có nội dung `'NULL'` hay một mã khách hàng cụ thể.

| Biểu thức | Đếm đối tượng nào? | Xử lý `NULL` | Có loại giá trị trùng? |
|---|---|---|---|
| `COUNT(*)` | **Số dòng** của tập dữ liệu sau lọc | Vẫn đếm dòng dù một hoặc tất cả cột của dòng là `NULL` | **Không** |
| `COUNT(customer_id)` | Số dòng có **biểu thức** `customer_id` khác `NULL` | Bỏ những dòng `customer_id IS NULL` | **Không** |
| `COUNT(DISTINCT customer_id)` | Số **giá trị customer_id khác nhau và khác NULL** | Bỏ `NULL` | **Có** |

**Quy tắc tổng quát:** `COUNT(biểu_thức)` chỉ đếm những lần biểu thức trả về giá trị **khác `NULL`**. `DISTINCT` bên trong `COUNT` còn loại các giá trị trùng nhau trước khi đếm. `COUNT(*)` không đánh giá một cột cụ thể và không bỏ dòng vì có giá trị thiếu.

Ví dụ rất nhỏ:

~~~sql
-- Một cột có các giá trị: 'KH01', 'KH01', NULL, 'KH02', NULL
-- Kết quả tương ứng:
-- COUNT(*)                  = 5
-- COUNT(customer_id)        = 3
-- COUNT(DISTINCT customer_id) = 2
~~~

Hai điểm thường gây nhầm:

1. `COUNT(1)` và `COUNT(0)` đếm các hằng số **khác NULL**, nên cho kết quả như `COUNT(*)` với cùng tập dòng. `COUNT(0)` **không** đếm số giá trị bằng 0. Không có quy tắc chung rằng `COUNT(1)` luôn nhanh hơn `COUNT(*)`; tối ưu hóa tùy hệ quản trị.
2. `SELECT DISTINCT customer_id` trên một tập có `NULL` có thể trả về **một dòng NULL** như một giá trị hiển thị riêng; nhưng `COUNT(DISTINCT customer_id)` **không tính NULL**. Đây là khác biệt giữa phép loại trùng trong kết quả truy vấn và phép đếm giá trị đã biết.

Để lọc dòng thiếu dữ liệu, dùng `IS NULL` hoặc `IS NOT NULL`:

~~~sql
WHERE customer_id IS NULL
WHERE customer_id IS NOT NULL
~~~

Trong SQL, `customer_id = NULL` không kiểm tra được trường hợp thiếu: phép so sánh với `NULL` thường cho giá trị logic **UNKNOWN**, và `WHERE` chỉ giữ điều kiện **TRUE**. Tương tự, `customer_id <> 'KH01'` không bao gồm những dòng có `customer_id IS NULL`.

## 3. Dữ liệu ví dụ xuyên suốt: đơn hàng theo hai cửa hàng

Giả sử có bảng `demo_orders` với **mức hạt một dòng cho một đơn hàng**, `order_id` duy nhất. Dữ liệu dưới đây **hoàn toàn giả định**, dùng để học truy vấn. `NULL` ở `customer_id` là **chưa xác định mã khách**; `NULL` ở `voucher_code` là **không có mã khuyến mại được ghi nhận**. Doanh thu tính bằng VND và chưa dùng để kết luận tài chính.

| order_id | store_id | customer_id | voucher_code | net_revenue_vnd | order_status |
|---|---|---|---|---:|---|
| O101 | A | KH01 | SPRING | 200.000 | COMPLETED |
| O102 | A | KH02 | NULL | 150.000 | COMPLETED |
| O103 | A | **NULL** | NULL | 100.000 | COMPLETED |
| O104 | A | KH01 | WELCOME | 250.000 | COMPLETED |
| O105 | B | KH02 | SPRING | 300.000 | COMPLETED |
| O106 | B | KH03 | NULL | 180.000 | COMPLETED |
| O107 | B | **NULL** | SPRING | 120.000 | COMPLETED |
| O108 | B | KH04 | NULL | 400.000 | COMPLETED |
| O109 | B | **NULL** | NULL | 50.000 | CANCELLED |

Như vậy, bảng **gốc có 9 dòng**, nhưng chỉ **8 đơn hoàn thành**; O109 phải bị loại nếu KPI yêu cầu đơn đã hoàn thành. Với báo cáo có quy tắc trạng thái khác, cần đổi bộ lọc chứ không mặc định mọi dòng trong nguồn đều là đơn hợp lệ.

### 3.1. Tạo bảng thử trong môi trường thực hành

Mã SQL dưới đây dùng cú pháp quen thuộc với nhiều hệ quản trị; nếu nền tảng có quy định riêng về kiểu dữ liệu hoặc tạo bảng, hãy điều chỉnh cho phù hợp. Chạy trong môi trường học tập, không trên bảng vận hành.

~~~sql
CREATE TABLE demo_orders (
    order_id VARCHAR(10) PRIMARY KEY,
    store_id VARCHAR(10) NOT NULL,
    customer_id VARCHAR(20) NULL,
    voucher_code VARCHAR(20) NULL,
    net_revenue_vnd DECIMAL(12, 0) NOT NULL,
    order_status VARCHAR(20) NOT NULL
);

INSERT INTO demo_orders
    (order_id, store_id, customer_id, voucher_code, net_revenue_vnd, order_status)
VALUES
    ('O101', 'A', 'KH01', 'SPRING', 200000, 'COMPLETED'),
    ('O102', 'A', 'KH02', NULL,     150000, 'COMPLETED'),
    ('O103', 'A', NULL,   NULL,     100000, 'COMPLETED'),
    ('O104', 'A', 'KH01', 'WELCOME',250000, 'COMPLETED'),
    ('O105', 'B', 'KH02', 'SPRING', 300000, 'COMPLETED'),
    ('O106', 'B', 'KH03', NULL,     180000, 'COMPLETED'),
    ('O107', 'B', NULL,   'SPRING', 120000, 'COMPLETED'),
    ('O108', 'B', 'KH04', NULL,     400000, 'COMPLETED'),
    ('O109', 'B', NULL,   NULL,      50000, 'CANCELLED');
~~~

**Lưu ý:** chữ `NULL` trong phần `INSERT` là từ khóa SQL, **không đặt trong dấu nháy đơn**. Nếu viết `'NULL'`, hệ quản trị sẽ lưu một chuỗi ký tự có nội dung “NULL”, và `COUNT(cột)` có thể đếm nó như một giá trị đã biết.

## 4. Chạy ba phép đếm trên cùng một phạm vi

### 4.1. Đếm toàn bảng trước khi lọc

~~~sql
SELECT
    COUNT(*)                    AS all_rows,
    COUNT(customer_id)          AS rows_with_customer,
    COUNT(DISTINCT customer_id) AS unique_known_customers
FROM demo_orders;
~~~

| all_rows | rows_with_customer | unique_known_customers |
|---:|---:|---:|
| **9** | **6** | **4** |

Giải thích: bảng có 9 đơn, trong đó O103, O107 và O109 không có `customer_id` nên `COUNT(customer_id) = 9 - 3 = 6`. Sáu dòng có mã tạo thành tập `{KH01, KH02, KH03, KH04}`, nên `COUNT(DISTINCT customer_id) = 4`. Hai đơn có `KH01` và hai đơn có `KH02` vẫn được đếm nhiều lần bởi `COUNT(customer_id)`.

### 4.2. Chỉ đếm đơn hoàn thành

~~~sql
SELECT
    COUNT(*)                    AS completed_orders,
    COUNT(customer_id)          AS orders_with_customer,
    COUNT(DISTINCT customer_id) AS distinct_known_customers,
    COUNT(voucher_code)         AS orders_with_voucher,
    COUNT(DISTINCT voucher_code) AS distinct_voucher_codes,
    COUNT(*) - COUNT(customer_id) AS orders_without_customer
FROM demo_orders
WHERE order_status = 'COMPLETED';
~~~

| completed_orders | orders_with_customer | distinct_known_customers | orders_with_voucher | distinct_voucher_codes | orders_without_customer |
|---:|---:|---:|---:|---:|---:|
| **8** | **6** | **4** | **4** | **2** | **2** |

Phân tích:

- `COUNT(*) = 8`: có tám dòng trạng thái `COMPLETED`, bất kể khách hàng hay mã khuyến mại có `NULL`.
- `COUNT(customer_id) = 6`: sáu đơn có mã khách. O103 và O107 không có mã nên bị bỏ qua.
- `COUNT(DISTINCT customer_id) = 4`: các mã KH01, KH02, KH03, KH04; **không chứng minh chỉ có bốn người thực sự mua**, vì hai đơn chưa nhận diện có thể do một hoặc nhiều người khác thực hiện.
- `COUNT(voucher_code) = 4`: bốn đơn dùng mã là O101, O104, O105, O107.
- `COUNT(DISTINCT voucher_code) = 2`: chỉ có hai mã SPRING và WELCOME.
- `COUNT(*) - COUNT(customer_id) = 2`: hai đơn không gắn mã khách, tức **25%** trong tám đơn hoàn thành.

Điểm đáng chú ý: loại O109 khiến `COUNT(*)` giảm từ 9 xuống 8, nhưng `COUNT(customer_id)` vẫn là 6, vì O109 vốn có `customer_id IS NULL`. Nhìn mỗi một KPI có thể không phát hiện ra sai bộ lọc trạng thái; cần kiểm tra **cả phạm vi dòng**.

## 5. GROUP BY: NULL vẫn tạo nhóm, nhưng COUNT(cột) có thể bằng 0

### 5.1. Đếm theo cửa hàng

~~~sql
SELECT
    store_id,
    COUNT(*)                    AS completed_orders,
    COUNT(customer_id)          AS orders_with_customer,
    COUNT(DISTINCT customer_id) AS distinct_known_customers
FROM demo_orders
WHERE order_status = 'COMPLETED'
GROUP BY store_id
ORDER BY store_id;
~~~

| store_id | completed_orders | orders_with_customer | distinct_known_customers |
|---|---:|---:|---:|
| A | **4** | **3** | **2** |
| B | **4** | **3** | **3** |
| **Tổng trực tiếp toàn bộ tập** | **8** | **6** | **4** |

Tổng số đơn và số đơn có mã khách theo cửa hàng có thể cộng trong dữ liệu này vì **mỗi đơn thuộc đúng một cửa hàng**. Nhưng cộng số khách duy nhất của A và B cho kết quả `2 + 3 = 5`, **khác 4 khách duy nhất toàn công ty**: KH02 xuất hiện ở cả A lẫn B.

**Quy tắc BI:** không cộng các `COUNT(DISTINCT customer_id)` của nhóm có thể trùng khách hàng để ra số khách duy nhất toàn công ty. Hãy đếm lại trên toàn bộ tập sau khi áp dụng bộ lọc tổng. Ngoại lệ là khi đã chứng minh các tập khách hàng của nhóm hoàn toàn không giao nhau.

### 5.2. GROUP BY chính cột có NULL

~~~sql
SELECT
    customer_id,
    COUNT(*)           AS orders_in_group,
    COUNT(customer_id) AS non_null_customer_ids_in_group
FROM demo_orders
WHERE order_status = 'COMPLETED'
GROUP BY customer_id;
~~~

| customer_id | orders_in_group | non_null_customer_ids_in_group |
|---|---:|---:|
| KH01 | 2 | 2 |
| KH02 | 2 | 2 |
| KH03 | 1 | 1 |
| KH04 | 1 | 1 |
| **NULL** | **2** | **0** |

`GROUP BY` đặt các dòng có giá trị khóa nhóm `NULL` vào **một nhóm** khi tổng hợp. Nhưng trong nhóm ấy, `COUNT(*)` vẫn đếm hai dòng, còn `COUNT(customer_id)` bằng 0 vì cả hai giá trị đều `NULL`. Việc chúng ở cùng nhóm `NULL` **không chứng minh hai đơn thuộc cùng một khách ẩn danh**.

### 5.3. DISTINCT đơn cột và DISTINCT một cặp cột

`COUNT(DISTINCT customer_id)` trả lời “bao nhiêu mã khách khác nhau trong toàn phạm vi?”. Nếu câu hỏi là “bao nhiêu **cặp cửa hàng–khách hàng được nhận diện**?”, thì hai lần xuất hiện cùng KH02 tại hai cửa hàng là **hai cặp khác nhau**.

Có thể dùng truy vấn con để đếm tổ hợp, vừa dễ kiểm tra vừa tránh phụ thuộc cú pháp `COUNT(DISTINCT a, b)` vốn khác nhau giữa các hệ quản trị:

~~~sql
SELECT COUNT(*) AS distinct_store_customer_pairs
FROM (
    SELECT DISTINCT store_id, customer_id
    FROM demo_orders
    WHERE order_status = 'COMPLETED'
      AND customer_id IS NOT NULL
) AS pairs;
-- Kết quả: 5 cặp (A-KH01, A-KH02, B-KH02, B-KH03, B-KH04).
~~~

Nếu bỏ điều kiện `customer_id IS NOT NULL`, `SELECT DISTINCT store_id, customer_id` còn có các cặp `(A, NULL)` và `(B, NULL)`, tạo **7 dòng kết quả**. Việc có nên xem “chưa xác định” là một nhóm báo cáo hay loại khỏi chỉ số khách hàng phải được định nghĩa rõ.

## 6. Đếm có điều kiện: CASE WHEN và NULL

Một nhu cầu thường gặp là tạo dashboard chất lượng dữ liệu: “Bao nhiêu đơn thiếu mã khách?”. Có ít nhất ba cách với dữ liệu hoàn thành:

~~~sql
SELECT
    COUNT(*) - COUNT(customer_id) AS missing_by_difference,
    COUNT(CASE
        WHEN customer_id IS NULL THEN 1
    END) AS missing_by_count_case,
    SUM(CASE
        WHEN customer_id IS NULL THEN 1
        ELSE 0
    END) AS missing_by_sum_case
FROM demo_orders
WHERE order_status = 'COMPLETED';
-- Cả ba đều bằng 2.
~~~

Trong `COUNT(CASE WHEN ... THEN 1 END)`, nếu điều kiện sai, `CASE` trả `NULL` do không có `ELSE`; vì thế chỉ những dòng thỏa điều kiện được đếm.

**Lỗi rất phổ biến:**

~~~sql
SELECT
    COUNT(CASE
        WHEN customer_id IS NULL THEN 1
        ELSE 0
    END) AS wrong_missing_count
FROM demo_orders
WHERE order_status = 'COMPLETED';
-- Kết quả = 8, KHÔNG phải 2.
~~~

Ở đây cả `1` và `0` đều **khác NULL**, nên `COUNT` đếm mọi dòng. Nếu cần dùng `ELSE 0`, hãy dùng `SUM` thay vì `COUNT`. Đối với một số hệ quản trị hỗ trợ cú pháp `FILTER`, có thể viết `COUNT(*) FILTER (WHERE customer_id IS NULL)`, nhưng khả năng hỗ trợ cú pháp phụ thuộc nền tảng.

### 6.1. Điều kiện so sánh và logic ba giá trị

~~~sql
-- Chỉ đếm các đơn hoàn thành có mã khách khác KH01:
SELECT COUNT(*) AS other_identified_orders
FROM demo_orders
WHERE order_status = 'COMPLETED'
  AND customer_id <> 'KH01';
-- Kết quả: 4.

-- Nếu cần tính cả đơn chưa xác định khách:
SELECT COUNT(*) AS other_or_unknown_orders
FROM demo_orders
WHERE order_status = 'COMPLETED'
  AND (customer_id <> 'KH01' OR customer_id IS NULL);
-- Kết quả: 6.
~~~

Hai dòng có `customer_id NULL` không thỏa `customer_id <> 'KH01'`, vì kết quả so sánh là `UNKNOWN`. Đừng xem `UNKNOWN` như `FALSE` trong mọi phép tính, hoặc tự thay `NULL` bằng chuỗi “không biết” trong cột mã khách: `COALESCE(customer_id, 'UNKNOWN')` khiến `COUNT(DISTINCT ...)` đếm thêm một nhãn giả, có nguy cơ va chạm mã và không cho biết số khách thật sự.

### 6.2. Tỷ lệ thiếu dữ liệu

Tỷ lệ đơn thiếu mã khách trong tập hoàn thành:

~~~sql
SELECT
    COUNT(*) AS completed_orders,
    COUNT(*) - COUNT(customer_id) AS orders_missing_customer,
    100.0 * (COUNT(*) - COUNT(customer_id))
          / NULLIF(COUNT(*), 0) AS missing_customer_pct
FROM demo_orders
WHERE order_status = 'COMPLETED';
-- 8 đơn, 2 đơn thiếu mã, tỷ lệ 25.0%.
~~~

`100.0` thể hiện phép tính phần trăm với phần thập phân ở nhiều hệ quản trị; `NULLIF(COUNT(*), 0)` tránh chia cho 0. Với tập rỗng, phần trăm **không xác định** thay vì mặc định 0%. Kiểu số, cách làm tròn và cú pháp có thể khác giữa các hệ quản trị.

## 7. JOIN có thể làm COUNT(*) khác “số đơn hàng”

Mọi phép `COUNT` được thực hiện trên **tập dòng mà truy vấn tạo ra**. Sau khi `JOIN` bảng một-nhiều, một đơn có thể xuất hiện nhiều lần.

Ví dụ độc lập về dòng chi tiết cho ba đơn trong bảng mẫu:

| order_id | Số dòng sản phẩm tương ứng |
|---|---:|
| O101 | 2 |
| O102 | 1 |
| O105 | 3 |
| **Tổng dòng sản phẩm** | **6** |

Giả sử bảng `demo_order_items` có **một dòng trên mỗi `item_id`** và đúng sáu dòng như trên. Khi `INNER JOIN` ba đơn này với bảng dòng sản phẩm:

~~~sql
SELECT
    COUNT(*)                    AS joined_rows,
    COUNT(o.customer_id)        AS known_customer_rows,
    COUNT(DISTINCT o.order_id)  AS distinct_orders,
    COUNT(DISTINCT o.customer_id) AS distinct_known_customers
FROM demo_orders AS o
JOIN demo_order_items AS i
  ON i.order_id = o.order_id
WHERE o.order_status = 'COMPLETED'
  AND o.order_id IN ('O101', 'O102', 'O105');
-- joined_rows             = 6
-- known_customer_rows     = 6
-- distinct_orders         = 3
-- distinct_known_customers= 2 (KH01, KH02)
~~~

Trong truy vấn này:

- `COUNT(*) = 6` đếm **dòng kết quả JOIN**, không phải số đơn.
- `COUNT(o.customer_id) = 6` vì mã khách được lặp theo số dòng sản phẩm.
- `COUNT(DISTINCT o.order_id) = 3` đếm **đơn duy nhất** còn lại sau JOIN.
- `COUNT(DISTINCT o.customer_id) = 2` đếm KH01 và KH02, nhưng không khắc phục những lỗi khác của mô hình.

Nếu lấy doanh thu ở cấp đơn từ bảng `o` rồi `SUM` sau JOIN:

~~~text
Đúng ở cấp đơn: O101 + O102 + O105
              = 200.000 + 150.000 + 300.000 = 650.000 VND

Sai sau JOIN:  2 × 200.000 + 1 × 150.000 + 3 × 300.000
              = 1.450.000 VND
Chênh lệch:   800.000 VND
~~~

`COUNT(DISTINCT o.order_id)` có thể sửa **phép đếm số đơn**, nhưng **không tự sửa phép SUM tiền**. Không dùng `SUM(DISTINCT o.net_revenue_vnd)` để “chống nhân bản”, bởi hai đơn khác nhau có cùng số tiền sẽ bị coi như một. Cách đúng là bảo toàn mức hạt: tính doanh thu ở cấp đơn trước, hoặc tổng hợp dòng sản phẩm theo `order_id` trước khi JOIN, tùy mục đích.

**LEFT JOIN cũng cần cẩn thận:** với một đơn không có dòng sản phẩm khớp, `LEFT JOIN` vẫn có thể tạo một dòng kết quả với các cột bên phải là `NULL`. Khi đó `COUNT(*)` đếm dòng đơn, còn `COUNT(i.item_id)` bằng 0 nếu `item_id` chỉ có giá trị ở dòng thực sự khớp. Đặt điều kiện của bảng `i` ở `WHERE` thay vì `ON` có thể làm mất các dòng không khớp, khiến `LEFT JOIN` hành xử giống lọc kết quả của `INNER JOIN` đối với điều kiện đó.

## 8. WHERE, GROUP BY, HAVING và tập rỗng

Một truy vấn có `WHERE` và `GROUP BY` thường được hiểu theo thứ tự logic: chọn nguồn và JOIN → lọc bằng `WHERE` → nhóm bằng `GROUP BY` → tính aggregate → lọc nhóm bằng `HAVING` → chọn/hiển thị kết quả. Trình tối ưu có thể thực thi bằng cách khác nhưng phải giữ ngữ nghĩa truy vấn.

~~~sql
SELECT
    store_id,
    COUNT(*) AS completed_orders
FROM demo_orders
WHERE order_status = 'COMPLETED'
GROUP BY store_id
HAVING COUNT(*) >= 4
ORDER BY store_id;
-- A: 4; B: 4.
~~~

`WHERE` loại O109 **trước khi đếm**. `HAVING` chỉ giữ những nhóm đã có ít nhất bốn đơn hoàn thành. Dùng `WHERE` để lọc bản ghi và `HAVING` để lọc điều kiện tổng hợp, tránh nhầm hai mức.

### Trường hợp không có dòng nào

~~~sql
SELECT
    COUNT(*) AS n_rows,
    COUNT(customer_id) AS n_known,
    COUNT(DISTINCT customer_id) AS n_distinct_known
FROM demo_orders
WHERE order_status = 'NOT_A_REAL_STATUS';
-- Một dòng kết quả: 0 | 0 | 0
~~~

Nhưng nếu thêm `GROUP BY store_id` vào tập rỗng, truy vấn **không có nhóm nào và trả về 0 dòng**, khác với một dòng chứa ba số 0. Sự khác biệt này có thể ảnh hưởng thẻ KPI khi dashboard không nhận được bản ghi nào. Khi đặt giá trị mặc định để hiển thị, cần giữ riêng ý nghĩa **“0 thực sự”**, **“không có nhóm”** và **“chưa có dữ liệu cập nhật”**.

## 9. Chọn phép COUNT theo đúng câu hỏi BI

| Câu hỏi báo cáo | Cách tính gợi ý | Điều kiện cần kiểm tra |
|---|---|---|
| Có bao nhiêu đơn hoàn thành? | `COUNT(*)` trên fact có một dòng/đơn sau lọc, hoặc `COUNT(DISTINCT order_id)` nếu mô hình đang ở cấp chi tiết khác | Mức hạt, trạng thái, trùng ID, kỳ báo cáo |
| Bao nhiêu đơn có mã khách? | `COUNT(customer_id)` ở mức một dòng/đơn | `customer_id` thật sự biểu thị mã đã biết, không dùng mã giả |
| Bao nhiêu mã khách khác nhau đã mua? | `COUNT(DISTINCT customer_id)` | Loại đơn hủy, kiểm tra định danh khách, chấp nhận bỏ `NULL` |
| Bao nhiêu đơn chưa nhận diện khách? | `COUNT(*) - COUNT(customer_id)` hoặc đếm điều kiện `IS NULL` | Mức hạt không bị nhân bởi JOIN |
| Bao nhiêu đơn có mã khuyến mại? | `COUNT(voucher_code)` | Một đơn có thể có nhiều mã? Nếu có phải chọn mức hạt hoặc dùng distinct `order_id` |
| Có bao nhiêu mã khuyến mại khác nhau? | `COUNT(DISTINCT voucher_code)` | Chuẩn hóa chữ hoa/thường và quy tắc mã có hiệu lực |
| Bao nhiêu cặp cửa hàng–khách đã phát sinh? | `SELECT DISTINCT store_id, customer_id` rồi đếm dòng, loại `NULL` theo quy ước | Cặp có được coi là duy nhất qua kỳ không? |

### Ghi nhận quy tắc trước khi làm dashboard

Mỗi KPI cần ít nhất: **tên**, **câu hỏi nghiệp vụ**, **mức hạt**, **bộ lọc trạng thái**, **cột/biểu thức đếm**, **xử lý `NULL`**, **khóa định danh**, **kỳ báo cáo**, **người phê duyệt**, **nguồn dữ liệu** và **ví dụ đầu vào/kết quả mong đợi**. Nếu không ghi các yếu tố này, hai trang báo cáo dùng chung tên “khách hàng” nhưng áp dụng `COUNT(customer_id)` và `COUNT(DISTINCT customer_id)` có thể ra số khác nhau mà không ai nhận ra sai định nghĩa.

Trong Excel, số dòng có thể được đếm bằng nhiều công thức khác nhau, nhưng công thức `COUNTA` và cách Excel xử lý ô trống không mặc nhiên tương đương mọi tình huống `COUNT(cột)` của SQL. Khi đưa dữ liệu SQL vào Power BI, Tableau hoặc Looker, cần xác nhận **measure đếm ở cấp nào**, quy tắc loại `NULL`, ảnh hưởng của quan hệ bảng và bộ lọc; không suy rằng một chỉ số đặt tên “Distinct customers” đã được thực thi đúng nếu chưa đối soát.

### Kiểm tra chất lượng trước khi công bố

1. **Đúng đối tượng:** `order_id` là duy nhất ở cấp fact đơn, hoặc đã quy định cách xử lý trùng.
2. **Đúng tập dữ liệu:** số đơn `COMPLETED` được kiểm tra độc lập với nguồn; đơn hủy không nằm trong kết quả.
3. **Quan hệ hợp lệ:** sau JOIN, đếm distinct `order_id` để biết có nhân dòng; kiểm tra tổng tiền từ fact đúng mức hạt.
4. **Kiểm tra NULL:** `COUNT(*) - COUNT(customer_id)` bằng kết quả `COUNT(CASE WHEN customer_id IS NULL THEN 1 END)` khi áp dụng cùng phạm vi.
5. **Không cộng DISTINCT tùy tiện:** tổng mã khách toàn công ty tính lại trực tiếp; lưu ý mã khách xuất hiện nhiều cửa hàng.
6. **Độ mới và truy vết:** báo cáo nêu mốc dữ liệu đã chốt, phiên bản quy tắc KPI và nguồn có thể đối chiếu.

Với dữ liệu mẫu hoàn thành: **số đơn = 8**, **số đơn có mã khách = 6**, **mã khách duy nhất = 4**, **đơn thiếu mã = 2**. Đây là bộ giá trị kiểm thử có thể dùng khi triển khai truy vấn hoặc một thẻ KPI trong môi trường học tập.

## 10. Bài thực hành tự kiểm tra

Xét **một bộ dữ liệu giả định riêng**, không cộng với ví dụ trên. Mỗi dòng là một đơn, `sale_id` không trùng; chỉ `DONE` được coi là hoàn tất.

| sale_id | store | customer_id | coupon | status |
|---|---|---|---|---|
| P1 | X | C1 | T1 | DONE |
| P2 | X | NULL | NULL | DONE |
| P3 | X | C2 | T1 | DONE |
| P4 | Y | C1 | NULL | DONE |
| P5 | Y | NULL | T2 | DONE |
| P6 | Y | C3 | NULL | DONE |
| P7 | Y | C4 | T2 | CANCELLED |

**Yêu cầu:**

1. Chỉ với các dòng `DONE`, tính `COUNT(*)`, `COUNT(customer_id)`, `COUNT(DISTINCT customer_id)`, `COUNT(coupon)` và `COUNT(DISTINCT coupon)`.
2. Đếm số đơn hoàn tất thiếu `customer_id` và tỷ lệ phần trăm so với các đơn hoàn tất.
3. Tính `COUNT(DISTINCT customer_id)` theo mỗi cửa hàng; giải thích vì sao không cộng hai kết quả để ra số khách duy nhất toàn tập.
4. Viết truy vấn `COUNT(CASE WHEN customer_id IS NULL THEN 1 END)` cho các đơn hoàn tất. Nếu đổi thành `ELSE 0`, kết quả thay đổi như thế nào?
5. Cho biết khác biệt giữa `COUNT(*)` khi tính **toàn bộ bảy dòng** và sau khi lọc `status = 'DONE'`. Nêu một trường hợp `LEFT JOIN` khiến `COUNT(*)` không còn phản ánh số đơn ban đầu.

### Gợi ý tự đối chiếu

- Sáu dòng `DONE` là P1–P6. `COUNT(*) = 6`; các mã khách không `NULL` là C1, C2, C1, C3 nên `COUNT(customer_id) = 4` và `COUNT(DISTINCT customer_id) = 3` (C1, C2, C3). `COUNT(coupon) = 3` (T1, T1, T2); `COUNT(DISTINCT coupon) = 2` (T1, T2).
- Hai dòng thiếu mã là P2 và P5: tỷ lệ **2/6 × 100% ≈ 33,33%**.
- X có C1, C2 nên distinct bằng **2**; Y có C1, C3 nên distinct bằng **2**; toàn tập chỉ có **3** mã vì C1 xuất hiện ở cả hai cửa hàng.
- `COUNT(CASE WHEN customer_id IS NULL THEN 1 END)` cho kết quả **2**; thêm `ELSE 0` làm tất cả dòng có giá trị không `NULL`, nên `COUNT` thành **6**. Có thể dùng `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` để được 2.
- Tính cả bản ghi `CANCELLED`: `COUNT(*) = 7`; sau lọc `DONE` còn **6**. Khi một đơn có nhiều dòng chi tiết ở bảng bên phải của `LEFT JOIN`, nó có thể bị nhân ra nhiều dòng; cần đếm distinct mã đơn hoặc tổng hợp chi tiết trước JOIN theo đúng mục tiêu.

## Ghi nhớ

**`COUNT(*)` đếm dòng; `COUNT(cột)` đếm dòng có giá trị cột khác `NULL`; `COUNT(DISTINCT cột)` đếm những giá trị cột duy nhất và khác `NULL`.** Kết quả luôn phụ thuộc vào tập bản ghi sau lọc, mức hạt và quan hệ JOIN. `GROUP BY` vẫn tạo một nhóm cho các giá trị `NULL`, nhưng `COUNT(cột)` trong nhóm đó bằng 0. Khi xây KPI và dashboard BI, hãy đặt rõ câu hỏi nghiệp vụ, kiểm tra dữ liệu thiếu, tái tính distinct ở cấp tổng và đối soát số liệu để không biến một phép đếm SQL đơn giản thành quyết định kinh doanh sai.
