# Sử dụng join, tổng hợp và truy vấn con trong biến đổi dữ liệu

Một phép biến đổi SQL có thể chạy thành công nhưng cho số liệu sai khi ghép các bảng có mức chi tiết khác nhau. Tổng giá trị đơn hàng có thể tăng gấp đôi sau khi join với dòng hàng; khách hàng không có đơn có thể biến mất vì một điều kiện đặt sai chỗ; dữ liệu thiếu có thể bị biểu diễn thành số 0 và bị hiểu là đã đầy đủ.

Trong Data Engineering, SQL thường xây lớp dữ liệu chuẩn hóa và lớp phục vụ của kho dữ liệu hoặc lakehouse. Join, tổng hợp và truy vấn con là các thành phần cơ bản của những phép biến đổi đó, dù được thực thi trực tiếp, quản lý bằng dbt hay chạy trên engine SQL của một hệ thống như Spark. Mục tiêu của bài này là viết truy vấn đúng với mức chi tiết và ngữ nghĩa dữ liệu trước khi tối ưu thực thi.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Chọn kiểu join phù hợp và dự đoán số dòng đầu ra từ quan hệ khóa.
- Giải thích vì sao join có thể nhân số liệu trước khi tổng hợp.
- Sử dụng `GROUP BY`, `HAVING` và tổng hợp có điều kiện.
- Phân biệt `COUNT(*)`, `COUNT(cột)`, `SUM` và cách xử lý `NULL`.
- Dùng truy vấn con, `EXISTS`, `NOT EXISTS` và CTE để biểu diễn biến đổi rõ ràng.
- Kiểm tra đầu ra bằng khóa, số dòng và số liệu đối chiếu thay vì chỉ nhìn trạng thái chạy thành công.

## 2. Bộ dữ liệu xuyên suốt và quy ước nghiệp vụ

### 2.1. Mức chi tiết của từng bảng

Ví dụ sử dụng ba bảng:

| Bảng | Một dòng đại diện cho | Khóa |
|---|---|---|
| `customers` | Một khách hàng | `customer_id` |
| `orders` | Một đơn hàng ở trạng thái hiện tại trong bộ dữ liệu | `order_id` |
| `order_items` | Một dòng sản phẩm trong đơn | `(order_id, line_no)` |

`orders.customer_id` có thể rỗng trong ví dụ. Mỗi đơn có thể có nhiều dòng hàng. Giá trị tiền dùng số thập phân với phần lẻ bằng 0, đơn vị VND. `order_amount` là giá trị ở đầu đơn, không phải giá trị của mỗi dòng hàng.

Trạng thái `paid` chỉ là điều kiện chọn trong bài. Tổng giá trị các đơn `paid` không được tự gọi là doanh thu kế toán; ví dụ chưa có quy tắc về giao hàng, hoàn tiền hoặc ghi nhận kế toán.

### 2.2. Dữ liệu mẫu

Các câu lệnh dưới đây dùng cú pháp SQL phổ biến, với literal ngày theo dạng `DATE 'YYYY-MM-DD'`. Khi áp dụng, điều chỉnh literal ngày, kiểu dữ liệu và cú pháp tạo bảng theo engine. Tạo bộ bảng trong môi trường học tập riêng; các truy vấn tiếp theo sử dụng đúng dữ kiện này.

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER,
    order_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL,
    order_amount DECIMAL(18, 0)
);

CREATE TABLE order_items (
    order_id INTEGER NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(18, 0),
    PRIMARY KEY (order_id, line_no)
);

INSERT INTO customers (customer_id, customer_name) VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO orders
    (order_id, customer_id, order_date, status, order_amount)
VALUES
    (101, 1,    DATE '2025-05-01', 'paid',     100000),
    (102, 3,    DATE '2025-05-01', 'canceled',  50000),
    (103, 2,    DATE '2025-05-01', 'paid',     200000),
    (104, 2,    DATE '2025-05-01', 'paid',       NULL),
    (105, NULL, DATE '2025-05-01', 'paid',      80000);

INSERT INTO order_items (order_id, line_no, quantity, unit_price)
VALUES
    (101, 1, 2,  30000),
    (101, 2, 1,  40000),
    (103, 1, 2, 100000),
    (104, 1, 1,   NULL),
    (105, 1, 1,  80000);
```

Các trường hợp được đưa vào có chủ đích:

- Đơn 101 có hai dòng hàng để minh họa quan hệ một-nhiều.
- Khách hàng 3 chỉ có đơn bị hủy, khách hàng 4 không có đơn.
- Đơn 104 đã `paid` nhưng thiếu giá trị đầu đơn và đơn giá dòng hàng.
- Đơn 105 thiếu liên kết khách hàng, nhưng vẫn tồn tại trong bảng đơn.
- Đơn 102 không có dòng hàng trong bộ dữ liệu; bài không giả định mọi đơn bị hủy đều có chi tiết.

Không được sửa dữ liệu thiếu thành 0 chỉ để phép tính trông hoàn chỉnh. Truy vấn cần chỉ ra phạm vi có thể tính và những giá trị chưa biết.

## 3. Join: ghép theo quan hệ và dự đoán số dòng

### 3.1. Inner join giữ những cặp khớp

```sql
SELECT
    o.order_id,
    c.customer_name,
    o.status,
    o.order_amount
FROM orders AS o
INNER JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Kết quả có các đơn 101, 102, 103 và 104. Đơn 105 không có khóa khách hàng để khớp nên không xuất hiện.

Vì `customers.customer_id` duy nhất, mỗi đơn khớp tối đa một khách hàng. Nếu bảng khách hàng có nhiều phiên bản mà truy vấn không chọn phiên bản phù hợp, mỗi đơn có thể khớp nhiều dòng. Tên bảng không bảo đảm quan hệ nhiều-một; cần kiểm chứng khóa và mức chi tiết thực tế.

### 3.2. Left join giữ tất cả dòng bên trái

```sql
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Cả năm đơn đều được giữ. Đơn 105 có `customer_name = NULL` vì không khớp. Nếu có một `customer_id` khác null nhưng không tồn tại trong `customers`, kết quả cũng có tên null. Hai nguyên nhân này cần được phân loại riêng nếu dùng để theo dõi chất lượng.

```sql
SELECT
    o.order_id,
    CASE
        WHEN o.customer_id IS NULL THEN 'missing_customer_id'
        WHEN c.customer_id IS NULL THEN 'customer_not_found'
        ELSE 'matched'
    END AS customer_link_status
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id;
```

Điều kiện `NULL = NULL` không cho kết quả đúng trong phép so sánh thông thường. Vì vậy, không nên dự đoán hai khóa rỗng sẽ tự khớp nhau.

### 3.3. Vị trí điều kiện quyết định dòng nào còn lại

Muốn giữ mọi khách hàng và chỉ nối đơn `paid`, đặt điều kiện của phía đơn trong `ON`:

```sql
SELECT
    c.customer_id,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| `customer_id` | `order_id` |
|---:|---:|
| 1 | 101 |
| 2 | 103 |
| 2 | 104 |
| 3 | NULL |
| 4 | NULL |

Nếu chuyển điều kiện thành:

```sql
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
```

các dòng không có đơn phù hợp bị loại vì điều kiện với null không được đánh giá là đúng. Khách hàng 3 và 4 biến mất. Cách viết này có thể phù hợp khi thực sự chỉ cần người có đơn `paid`, nhưng không đáp ứng yêu cầu giữ tất cả khách hàng.

Một điều kiện lọc toàn bộ kết quả thuộc `WHERE`; một điều kiện xác định dòng nào của phía phải được phép khớp trong left join thường thuộc `ON`. Cần quyết định theo nghĩa mong muốn, không theo thói quen đặt tất cả điều kiện ở một chỗ.

### 3.4. Join nhiều-nhiều và cross join

Nếu một khóa xuất hiện `m` lần bên trái và `n` lần bên phải, join theo khóa đó có thể tạo `m × n` cặp. Nếu thiếu điều kiện nối, cross join tạo mọi cặp dòng giữa hai bảng.

Cross join có thể hữu ích khi chủ động tạo lưới ngày × cửa hàng. Nhưng trong biến đổi nghiệp vụ, thiếu một phần khóa ghép thường tạo nhiều dòng ngoài ý muốn. Ví dụ, `order_id` chỉ duy nhất trong từng chi nhánh thì nối bằng riêng `order_id` là chưa đủ.

## 4. Tổng hợp: quyết định một dòng đầu ra đại diện cho gì

### 4.1. Group by xác định mức chi tiết mới

```sql
SELECT
    order_date,
    status,
    COUNT(*) AS order_count,
    COUNT(order_amount) AS known_amount_count,
    SUM(order_amount) AS known_amount_sum
FROM orders
GROUP BY order_date, status
ORDER BY order_date, status;
```

Một dòng đầu ra đại diện cho một cặp ngày và trạng thái. Với bộ dữ liệu:

| Ngày | Trạng thái | Số đơn | Số đơn có giá trị | Tổng phần giá trị đã biết |
|---|---|---:|---:|---:|
| 2025-05-01 | canceled | 1 | 1 | 50.000 |
| 2025-05-01 | paid | 4 | 3 | 380.000 |

380.000 VND là tổng ba giá trị đã biết của đơn `paid`, chưa phải tổng đầy đủ vì đơn 104 chưa có giá trị.

Các cột không tổng hợp trong danh sách chọn thường cần thuộc khóa nhóm theo cách viết SQL tương thích rộng. Không nên dựa vào hành vi chọn một giá trị tùy ý của engine khi cột không được xác định rõ bởi nhóm.

### 4.2. COUNT và SUM có cách xử lý null khác nhau

- `COUNT(*)` đếm số dòng.
- `COUNT(cột)` đếm số dòng mà cột không null.
- `COUNT(DISTINCT cột)` đếm giá trị khác nhau không null theo quy tắc engine.
- `SUM(cột)` bỏ qua giá trị null; khi không có giá trị không null để cộng, thông thường trả null.

Đối với left join từ khách hàng, dùng `COUNT(*)` có thể đếm cả dòng được sinh để giữ khách hàng không khớp. Muốn đếm đơn, nên đếm khóa không null của phía đơn:

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_row_count,
    COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Khách hàng 3 và 4 đều có `joined_row_count = 1`, nhưng `paid_order_count = 0`.

### 4.3. COALESCE cần giữ đúng nghĩa

`COALESCE(x, 0)` chọn 0 khi `x` null. Điều đó hợp lý cho tổng của một tập không có đơn, nếu nghiệp vụ định nghĩa kết quả là 0. Nó không tự hợp lý cho một đơn đã tồn tại nhưng thiếu giá trị.

Có thể cung cấp kết quả chỉ khi toàn bộ đơn trong nhóm đều có giá trị:

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS paid_order_count,
    COUNT(o.order_id) - COUNT(o.order_amount) AS missing_amount_count,
    CASE
        WHEN COUNT(o.order_id) = COUNT(o.order_amount)
            THEN COALESCE(SUM(o.order_amount), 0)
        ELSE NULL
    END AS complete_paid_order_amount
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Kết quả:

| Khách hàng | Số đơn paid | Số đơn thiếu giá trị | Tổng chỉ khi đầy đủ |
|---:|---:|---:|---:|
| 1 | 1 | 0 | 100.000 |
| 2 | 2 | 1 | NULL |
| 3 | 0 | 0 | 0 |
| 4 | 0 | 0 | 0 |

Truy vấn phân biệt “không có đơn” với “có đơn nhưng chưa biết giá trị”. Đơn 105 không thuộc nhóm khách hàng nào vì khóa khách hàng rỗng; cần theo dõi nó riêng, không coi bảng tổng hợp này đã bao phủ toàn bộ đơn `paid`.

### 4.4. Tổng hợp có điều kiện

Muốn tính nhiều loại chỉ số trong cùng nhóm, có thể dùng `CASE` trong hàm tổng hợp:

```sql
SELECT
    order_date,
    SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END) AS paid_count,
    SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) AS canceled_count,
    SUM(
        CASE
            WHEN status = 'paid' AND order_amount IS NULL THEN 1
            ELSE 0
        END
    ) AS paid_missing_amount_count
FROM orders
GROUP BY order_date;
```

Kết quả là 4 đơn `paid`, 1 đơn `canceled`, 1 đơn `paid` thiếu giá trị. `ELSE 0` ở đây là đóng góp bằng 0 vào phép đếm theo điều kiện, không phải thay giá trị tiền thiếu bằng 0.

### 4.5. WHERE và HAVING lọc ở các mức khác nhau

`WHERE` chọn dòng đầu vào trước tổng hợp; `HAVING` chọn nhóm sau tổng hợp.

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM orders
WHERE status = 'paid'
  AND customer_id IS NOT NULL
GROUP BY customer_id
HAVING COUNT(*) >= 2;
```

Chỉ khách hàng 2 được trả về, với hai đơn `paid`. Nếu yêu cầu là hai đơn có giá trị đã biết, điều kiện đếm phải đổi; đơn 104 đang thiếu giá trị nhưng vẫn là một đơn `paid` theo dữ kiện.

## 5. Bẫy phổ biến: tổng giá trị đầu đơn sau join dòng hàng

### 5.1. Truy vấn sai do thay đổi mức chi tiết

```sql
SELECT
    SUM(o.order_amount) AS incorrect_paid_amount
FROM orders AS o
INNER JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.status = 'paid';
```

Đơn 101 xuất hiện hai lần do có hai dòng hàng. Tổng phần giá trị biết trở thành:

```text
100.000 + 100.000 + 200.000 + NULL + 80.000
= 480.000 VND theo cách SUM bỏ qua NULL
```

Trong khi tổng phần giá trị biết ở bảng đơn chỉ là 380.000 VND. Lỗi xuất phát từ việc cộng giá trị ở mức đơn trên đầu ra mức dòng hàng.

`SUM(DISTINCT o.order_amount)` không phải cách sửa đúng. Hai đơn khác nhau có cùng giá trị vẫn phải được cộng riêng, nhưng `DISTINCT` sẽ gộp chúng theo giá trị tiền. Cần sửa mức chi tiết và quan hệ, không xóa trùng các con số.

### 5.2. Không join nếu không cần dữ liệu phía chi tiết

Nếu chỉ cần tổng từ đầu đơn, dùng trực tiếp bảng `orders`. Nếu cần kiểm tra đơn có ít nhất một dòng hàng, dùng `EXISTS` để không nhân dòng:

```sql
SELECT
    SUM(o.order_amount) AS known_paid_amount_with_items
FROM orders AS o
WHERE o.status = 'paid'
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.order_id
  );
```

Trong bộ mẫu, cả bốn đơn `paid` đều có dòng hàng nên tổng phần biết là 380.000 VND. Sự tồn tại dòng hàng chưa chứng minh chi tiết đầy đủ hoặc đơn giá hợp lệ; đơn 104 vẫn có dữ liệu thiếu.

### 5.3. Tổng hợp chi tiết trước khi join

Muốn so giá trị đầu đơn với chi tiết, đưa `order_items` về một dòng/đơn trước:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        SUM(CASE WHEN unit_price IS NULL THEN 1 ELSE 0 END)
            AS missing_price_count,
        SUM(quantity * unit_price) AS known_item_amount
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_amount,
    COALESCE(t.item_count, 0) AS item_count,
    t.known_item_amount,
    CASE
        WHEN t.order_id IS NULL THEN 'missing_lines'
        WHEN t.missing_price_count > 0 THEN 'incomplete_lines'
        WHEN o.order_amount IS NULL THEN 'missing_header_amount'
        WHEN o.order_amount = t.known_item_amount THEN 'matched'
        ELSE 'mismatch'
    END AS amount_check_status
FROM orders AS o
LEFT JOIN item_totals AS t
    ON t.order_id = o.order_id
WHERE o.status = 'paid'
ORDER BY o.order_id;
```

Các đơn 101, 103 và 105 có trạng thái `matched`. Đơn 104 là `incomplete_lines`. Thứ tự các nhánh `CASE` quyết định trạng thái ưu tiên khi nhiều lỗi cùng tồn tại. Nếu cần ghi mọi lỗi thay vì một trạng thái ưu tiên, nên tạo các cờ kiểm tra riêng.

Ví dụ đơn giản giả định `quantity` không null và dữ kiện có nghĩa hợp lệ. Trong dữ liệu thật cần thêm quy tắc về số lượng âm, trả hàng, giảm giá, thuế, phí và làm tròn trước khi dùng phép so sánh đầu đơn với chi tiết.

## 6. Truy vấn con và EXISTS

### 6.1. Truy vấn con trả về bảng

Một truy vấn con trong `FROM` có thể biểu diễn kết quả trung gian:

```sql
SELECT
    x.customer_id,
    x.paid_order_count
FROM (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count
    FROM orders
    WHERE status = 'paid'
      AND customer_id IS NOT NULL
    GROUP BY customer_id
) AS x
WHERE x.paid_order_count >= 2;
```

Nó cho kết quả như ví dụ `HAVING`, nhưng làm rõ kết quả trung gian một dòng/khách hàng. Với truy vấn lớn, có thể dùng CTE để đặt tên có ý nghĩa cho các bước.

### 6.2. Truy vấn con vô hướng

Một truy vấn con vô hướng được dùng như một giá trị. Ví dụ tìm đơn `paid` có giá trị lớn hơn trung bình các giá trị `paid` đã biết:

```sql
SELECT
    o.order_id,
    o.order_amount
FROM orders AS o
WHERE o.status = 'paid'
  AND o.order_amount > (
      SELECT AVG(p.order_amount)
      FROM orders AS p
      WHERE p.status = 'paid'
  );
```

Trung bình được tính từ 100.000, 200.000 và 80.000 vì `AVG` bỏ qua null: khoảng 126.666,67 VND. Chỉ đơn 103 được chọn. Đây là trung bình phần giá trị đã biết, không phải trung bình đầy đủ của cả bốn đơn `paid`.

Một truy vấn con đặt ở vị trí vô hướng không được tùy tiện trả nhiều dòng. Dùng hàm tổng hợp có thể tạo một giá trị, nhưng phải đúng câu hỏi; không dùng `MAX` chỉ để che việc dữ liệu đáng lẽ phải duy nhất.

### 6.3. Truy vấn con tương quan với EXISTS

`EXISTS` kiểm tra có ít nhất một dòng phù hợp; nó không bổ sung những dòng đó vào đầu ra.

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
```

Kết quả có khách hàng 1 và 2, mỗi người một dòng. Việc khách hàng 2 có hai đơn không nhân bản dòng khách hàng.

Từ khóa “tương quan” mô tả việc truy vấn con tham chiếu dòng bên ngoài. Không nên kết luận nó chắc chắn được thực thi chậm theo kiểu lặp từng dòng; optimizer có thể biến đổi kế hoạch. Cần xem kế hoạch và số liệu trên engine thực tế.

### 6.4. NOT EXISTS cho câu hỏi không có liên quan

Tìm khách hàng không có đơn `paid`:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
```

Kết quả có khách hàng 3 và 4. Khách hàng 3 có đơn bị hủy nhưng không có đơn `paid`, đúng với điều kiện.

Cần thận trọng với cách viết:

```sql
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
    WHERE o.status = 'paid'
)
```

Tập bên trong chứa null từ đơn 105. Với ngữ nghĩa SQL thông thường, `NOT IN` có null có thể khiến các phép kiểm tra không được đánh giá là đúng; trong bộ mẫu truy vấn này không trả khách hàng nào. `NOT EXISTS` biểu diễn trực tiếp câu hỏi và tránh bẫy null đó.

## 7. CTE giúp giữ mức chi tiết rõ giữa các bước

**CTE — Common Table Expression** là biểu thức truy vấn được đặt tên bằng `WITH`. Nó hữu ích để tách phạm vi đầu vào, tổng hợp và trình bày kết quả.

```sql
WITH paid_orders AS (
    SELECT
        order_id,
        customer_id,
        order_amount
    FROM orders
    WHERE status = 'paid'
),
customer_totals AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count,
        COUNT(order_amount) AS known_amount_count,
        SUM(order_amount) AS known_amount_sum
    FROM paid_orders
    WHERE customer_id IS NOT NULL
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.paid_order_count, 0) AS paid_order_count,
    COALESCE(t.paid_order_count - t.known_amount_count, 0)
        AS missing_amount_count,
    CASE
        WHEN t.customer_id IS NULL THEN 0
        WHEN t.paid_order_count = t.known_amount_count
            THEN t.known_amount_sum
        ELSE NULL
    END AS complete_paid_order_amount
FROM customers AS c
LEFT JOIN customer_totals AS t
    ON t.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Mức chi tiết được giữ rõ:

```text
paid_orders: một dòng/đơn paid
→ customer_totals: một dòng/khách hàng có đơn paid và khóa không rỗng
→ đầu ra: một dòng/mỗi khách hàng trong customers
```

CTE không tự bảo đảm tạo bảng vật lý hoặc chỉ tính một lần. Engine có thể inline, materialize hoặc tối ưu theo cách riêng. Chọn CTE trước hết vì cách biểu đạt; tối ưu cần dựa trên kế hoạch thực thi và đo lường.

Trong dbt, một số bước có thể trở thành mô hình riêng với hợp đồng và kiểm tra. Không nhất thiết tách mọi CTE thành bảng: cần cân đối tái sử dụng, chi phí và khả năng truy vết.

## 8. Kiểm tra biến đổi trước khi công bố

### 8.1. Viết ra mức chi tiết và khóa đầu ra

Trước khi viết truy vấn, mô tả một dòng đại diện cho gì. Nếu yêu cầu là một dòng/khách hàng, kiểm tra khóa đầu ra duy nhất. Nếu một dòng/ngày/kênh, cả ngày và kênh là phần của khóa nhóm.

### 8.2. Dự đoán cardinality của từng join

Ghi quan hệ một-một, nhiều-một hoặc một-nhiều và bằng chứng khóa. Sau join, kiểm tra số dòng và số khóa khác nhau. Một mức tăng có thể đúng khi chuyển sang dòng hàng, nhưng phải được dự đoán.

### 8.3. Giữ số liệu lỗi và phần chưa liên kết

Đơn 105 không được biến mất khỏi kiểm soát chỉ vì bảng khách hàng không chứa nó. Đơn 104 không được trở thành 0 mà không có cờ thiếu. Có thể công bố sản phẩm phân tích theo chính sách chấp nhận, nhưng phải biết phạm vi bị loại hoặc chưa đầy đủ.

### 8.4. Đối soát cùng phạm vi và cùng nghĩa

Tổng trước và sau join chỉ nên so khi cùng đơn vị, mức chi tiết và điều kiện lọc. Khi nguồn còn cập nhật, cần cùng mốc dữ liệu hoặc snapshot phù hợp. So đầu đơn và dòng hàng chỉ có nghĩa khi đã thống nhất thuế, phí, giảm giá và làm tròn.

### 8.5. Tối ưu sau khi nghĩa đúng

Lọc phạm vi cần thiết, chọn cột cần dùng và tổng hợp về mức phù hợp có thể giảm công việc. Trên hệ phân tán, join và tổng hợp có thể gây shuffle; trên nền tảng khác, chỉ mục, phân vùng hoặc cơ chế tổ chức dữ liệu ảnh hưởng nhiều.

Không nên kết luận “truy vấn con luôn chậm hơn join” hoặc “CTE luôn nhanh hơn”. Các cách viết tương đương có thể được tối ưu giống nhau; các cách viết trông giống nhau có thể khác nghĩa. Dùng kế hoạch thực thi và thử với tải đại diện sau khi đã xác nhận tính đúng.

## 9. Bài tập thực hành

### 9.1. Đề bài

Dùng đúng bộ dữ liệu ở đầu bài. Không thêm dữ liệu, không coi null là 0 trong giá trị tiền chưa biết.

1. Viết truy vấn trả một dòng/khách hàng với số đơn `paid`, số đơn `paid` thiếu giá trị và tổng chỉ khi tất cả đơn `paid` của khách hàng có giá trị. Giữ khách hàng không có đơn `paid`.
2. Viết truy vấn tìm đơn `paid` không có liên kết khách hàng hợp lệ. Phân biệt thiếu khóa và khóa không tìm thấy.
3. Tính tổng phần giá trị đầu đơn đã biết của toàn bộ đơn `paid`; tính số đơn thiếu giá trị đi cùng.
4. Giải thích vì sao truy vấn join trực tiếp `orders` với `order_items` rồi cộng `order_amount` trả 480.000 VND.
5. Viết truy vấn tìm khách hàng không có đơn `paid`, bao gồm khách hàng chỉ có đơn bị hủy.
6. Nêu ít nhất ba kiểm tra cần có nếu đưa truy vấn số 1 vào lớp phục vụ.

Hãy tự viết và dự đoán kết quả trước khi đọc phần đối chiếu.

### 9.2. Phần tự đối chiếu

**Câu 1:** Có thể dùng truy vấn left join và `CASE` ở phần 4.3 hoặc CTE ở phần 7. Kết quả cho khách hàng 1, 2, 3, 4 lần lượt là số đơn `1, 2, 0, 0`; số thiếu giá trị `0, 1, 0, 0`; tổng đầy đủ `100.000, NULL, 0, 0`.

**Câu 2:**

```sql
SELECT
    o.order_id,
    CASE
        WHEN o.customer_id IS NULL THEN 'missing_customer_id'
        ELSE 'customer_not_found'
    END AS issue_type
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'paid'
  AND c.customer_id IS NULL;
```

Chỉ đơn 105 được trả về, thuộc `missing_customer_id`. Điều kiện `c.customer_id IS NULL` dùng cột khóa không null của bảng khách hàng để nhận biết không khớp.

**Câu 3:**

```sql
SELECT
    COUNT(*) AS paid_order_count,
    COUNT(*) - COUNT(order_amount) AS missing_amount_count,
    SUM(order_amount) AS known_paid_order_amount
FROM orders
WHERE status = 'paid';
```

Kết quả: 4 đơn, 1 đơn thiếu giá trị, tổng phần biết 380.000 VND. Tổng này bao gồm đơn 105 vì câu hỏi là toàn bộ đơn `paid`, không chỉ những đơn liên kết được khách hàng.

**Câu 4:** Đơn 101 xuất hiện hai dòng nên giá trị 100.000 được cộng hai lần. Các giá trị biết khác là 200.000 và 80.000; null của đơn 104 không tham gia `SUM`. Tổng thành 480.000. Cần giữ phép tính ở mức đơn hoặc tổng hợp chi tiết về mức đơn trước khi join, tùy câu hỏi.

**Câu 5:** Dùng `NOT EXISTS` như phần 6.4, trả khách hàng 3 và 4. Dùng `NOT IN` trực tiếp với tập có null từ đơn 105 sẽ không cho kết quả mong muốn.

**Câu 6:** Kiểm tra một dòng/khách hàng ở đầu ra; khóa khách hàng nguồn duy nhất; khóa đơn không trùng; số và phạm vi đơn `paid`; theo dõi giá trị thiếu và đơn chưa liên kết; đối soát phần tổng có cùng phạm vi. Cũng cần lưu phiên bản logic, phạm vi đầu vào và thời điểm công bố để truy vết.

## 10. Câu hỏi tự kiểm tra

- Nếu một join tăng số dòng, làm sao phân biệt kết quả đúng với lỗi cardinality?
- Tại sao `COUNT(*)` sau left join có thể đếm một khách hàng không có đơn như một dòng?
- Khi nào thay null bằng 0 có nghĩa, và khi nào làm mất thông tin chất lượng?
- Vì sao `SUM(DISTINCT amount)` không sửa được lỗi cộng lặp theo đơn?
- Câu hỏi nào nên dùng `EXISTS` thay vì join rồi `DISTINCT`?
- Vì sao dùng cùng một truy vấn trong batch và luồng vẫn cần kiểm tra phạm vi và phiên bản đầu vào?

Một phép biến đổi SQL đáng tin bắt đầu từ mức chi tiết, khóa và nghĩa của dữ liệu thiếu. Khi join giữ đúng quan hệ, tổng hợp thể hiện đúng phạm vi và truy vấn con biểu đạt đúng câu hỏi, nhóm có thể xây các mô hình dữ liệu dễ kiểm tra, tái sử dụng và vận hành trong kho dữ liệu hoặc lakehouse.