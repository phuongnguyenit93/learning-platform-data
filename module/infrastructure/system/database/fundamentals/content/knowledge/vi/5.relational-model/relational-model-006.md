# Tập hợp trong lý thuyết quan hệ và dữ liệu trùng trong kết quả SQL

Một ứng dụng có ba đơn hàng, trong đó hai đơn thuộc cùng một khách hàng. Khi truy vấn danh sách khách hàng đã đặt hàng, tên khách ấy có thể xuất hiện **hai lần**. Điều này có mâu thuẫn với định nghĩa **quan hệ là một tập hợp các bộ, không có phần tử trùng nhau** hay không?

Câu trả lời là **không**. Lý thuyết quan hệ sử dụng **ngữ nghĩa tập hợp** (*set semantics*), còn phần lớn truy vấn SQL mặc định sử dụng **ngữ nghĩa đa tập** (*bag/multiset semantics*): cùng một hàng kết quả có thể xuất hiện nhiều lần. Sự khác biệt nhỏ về mặt hình thức này ảnh hưởng trực tiếp tới `SELECT`, `JOIN`, `DISTINCT`, `GROUP BY`, `COUNT`, `UNION` và độ chính xác của báo cáo.

Bài học thuộc chương **Mô hình quan hệ** của **DATABASE_FUNDAMENTALS**. Việc hiểu dữ liệu trùng giúp người học thiết kế khóa và ràng buộc đúng, viết SQL đáng tin cậy, nhận diện lỗi nhân bản ghi khi kết nối bảng và tổng hợp số liệu trong cả hệ thống giao dịch lẫn kho dữ liệu phân tích.

Sau bài học, người học có thể:

- Phân biệt **tập hợp** với **đa tập** và giải thích vì sao phép chiếu trong đại số quan hệ khác với `SELECT` mặc định của SQL.
- Phân biệt **bản ghi trùng thật sự**, **giá trị thuộc tính lặp hợp lệ** và **hàng kết quả bị lặp do truy vấn**.
- Chọn đúng giữa `SELECT DISTINCT`, `GROUP BY`, `EXISTS`, `UNION` và `UNION ALL`.
- Tránh đếm hoặc cộng tiền hai lần khi `JOIN` qua quan hệ một–nhiều hay nhiều–nhiều.
- Kiểm tra tính duy nhất bằng khóa và ràng buộc, đồng thời đọc kết quả SQL một cách có chủ đích.

## 1. Tập hợp là gì trong mô hình quan hệ?

Trong toán học, **tập hợp** là bộ sưu tập các phần tử, mỗi phần tử chỉ được tính **một lần**, dù được viết lặp lại:

```text
{1, 2, 2, 3} = {1, 2, 3}
```

Một **quan hệ (relation)** trong lý thuyết quan hệ là tập hợp các **bộ (tuple)** gồm những giá trị thuộc các thuộc tính xác định. Chẳng hạn quan hệ `Orders(order_id, customer_id)` có thể chứa:

| order_id | customer_id |
| ---: | ---: |
| 101 | 1 |
| 102 | 1 |
| 103 | 2 |

Ba bộ `(101, 1)`, `(102, 1)`, `(103, 2)` **khác nhau** vì ít nhất một thuộc tính khác nhau. Việc giá trị `customer_id = 1` xuất hiện hai lần **không làm hai bộ trở thành trùng nhau**. Hai đơn hàng có thể cùng một khách hàng; đó là một liên kết một–nhiều hợp lệ.

Trong mô hình quan hệ thuần túy:

- **Bộ không trùng hoàn toàn:** cùng một bộ không thể là hai phần tử khác nhau của quan hệ.
- **Bộ không có vị trí cố định:** quan hệ không định nghĩa “hàng thứ nhất” hoặc “hàng cuối”.
- **Khóa** là tập thuộc tính đủ để xác định một bộ; chẳng hạn `order_id` là khóa nếu mỗi đơn có ID riêng.
- Một **phép chiếu** (*projection*) chọn một số thuộc tính của quan hệ và trả về một **tập hợp** các bộ mới, do đó không giữ các bộ trùng sau chiếu.

Ví dụ, phép chiếu `customer_id` từ `Orders` theo lý thuyết quan hệ là:

```text
Orders = {(101, 1), (102, 1), (103, 2)}

π_customer_id(Orders) = {(1), (2)}
```

Mặc dù có hai đơn của khách 1, kết quả chiếu chỉ chứa khách 1 **một lần** vì kết quả vẫn là tập hợp.

> **Phân biệt hai ý:** Hai hàng có **cùng một giá trị ở một cột** chưa chắc là hai bộ trùng; chỉ khi **mọi thuộc tính trong bộ đang xét** đều trùng thì chúng là cùng một phần tử theo ngữ nghĩa tập hợp.

## 2. SQL thường thao tác trên đa tập (*bag*) thay vì tập hợp thuần túy

**Đa tập** giống tập hợp nhưng có thêm **số lần xuất hiện** (*multiplicity*) của từng phần tử.

```text
Tập hợp:    {1, 2}
Đa tập:     {1, 1, 2}
Số lần xuất hiện của 1 trong đa tập: 2
```

Một truy vấn SQL thông thường giữ những hàng kết quả giống nhau nếu chúng phát sinh từ nhiều hàng đầu vào. Đây là lý do kết quả có thể có các dòng bằng nhau dù những bản ghi gốc có khóa chính khác nhau.

Ví dụ:

```sql
SELECT customer_id
FROM orders;
```

Kết quả bao gồm ba hàng (thứ tự hiển thị không được bảo đảm nếu thiếu `ORDER BY`):

| customer_id |
| ---: |
| 1 |
| 1 |
| 2 |

Ở SQL, `SELECT` mặc định tương đương ý tưởng `SELECT ALL` — **giữ các hàng trùng trong kết quả**. Muốn yêu cầu loại các hàng giống nhau trong những cột được chọn, dùng `DISTINCT`:

```sql
SELECT DISTINCT customer_id
FROM orders;
```

| customer_id |
| ---: |
| 1 |
| 2 |

Bảng so sánh:

| Khía cạnh | Mô hình quan hệ theo tập hợp | SQL thường gặp |
| --- | --- | --- |
| Đơn vị dữ liệu | Bộ thuộc quan hệ. | Hàng trong bảng hoặc kết quả truy vấn. |
| Một bộ trùng toàn bộ | Không được xuất hiện hai lần trong một quan hệ toán học. | Kết quả truy vấn có thể chứa nhiều hàng giống nhau; bảng SQL không có ràng buộc duy nhất cũng có thể lưu hàng trùng. |
| Phép chọn thuộc tính | Phép chiếu `π` loại bộ trùng theo định nghĩa tập hợp. | `SELECT` giữ hàng trùng theo mặc định. |
| Loại trùng | Tự nhiên theo ngữ nghĩa tập hợp. | `SELECT DISTINCT`, `UNION` hoặc thao tác phù hợp. |
| Thứ tự | Không có thứ tự nội tại. | Cũng không bảo đảm thứ tự nếu không `ORDER BY`. |
| Giá trị thiếu | Quan hệ toán học thuần túy không có cơ chế `NULL` của SQL. | SQL có `NULL` và logic ba trị, với quy tắc riêng khi khử trùng. |

Trong trao đổi thực tế, người ta thường gọi bảng SQL là “quan hệ”; cách nói này hữu ích, nhưng **SQL không hiện thực hoàn toàn y nguyên mô hình quan hệ toán học**. Cần lưu ý cả ngữ nghĩa đa tập và `NULL`.

## 3. Bộ dữ liệu minh họa dùng xuyên suốt bài học

Hãy dùng hệ thống bán hàng đơn giản gồm **khách hàng**, **đơn hàng** và **dòng sản phẩm trong đơn**. Các câu lệnh dưới đây sử dụng cú pháp SQL quan hệ phổ biến; việc thực thi cụ thể có thể cần điều chỉnh nhỏ theo DBMS.

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    amount      DECIMAL(12, 2) NOT NULL CHECK (amount >= 0)
);

CREATE TABLE order_items (
    order_id   INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);

INSERT INTO customers (customer_id, full_name)
VALUES (1, 'An'), (2, 'Bình'), (3, 'Chi');

INSERT INTO orders (order_id, customer_id, amount)
VALUES (101, 1, 300.00),
       (102, 1, 150.00),
       (103, 2, 90.00);

INSERT INTO order_items (order_id, product_id, quantity)
VALUES (101, 501, 2),
       (101, 502, 1),
       (102, 503, 1),
       (103, 501, 1);
```

Dữ liệu có ý nghĩa:

- Khách **An** (`customer_id = 1`) có hai đơn: **101** và **102**.
- Khách **Bình** (`customer_id = 2`) có một đơn: **103**.
- Khách **Chi** (`customer_id = 3`) chưa có đơn.
- Đơn **101** có hai dòng sản phẩm; đơn **102** và **103** mỗi đơn có một dòng.
- Các giá trị `amount` là **tổng tiền cấp đơn** trong ví dụ. Chúng không phải số tiền trên từng dòng `order_items`.

Ràng buộc `PRIMARY KEY` bảo đảm các `order_id` khác nhau và mỗi cặp `(order_id, product_id)` chỉ xuất hiện một lần trong `order_items`. Điều này không ngăn `customer_id` lặp trong `orders`, bởi vì **một khách được phép đặt nhiều đơn**.

## 4. Phép chiếu trong đại số quan hệ khác `SELECT` mặc định như thế nào?

Trong đại số quan hệ, **phép chọn** (*selection*, `σ`) lọc các bộ theo điều kiện, còn **phép chiếu** (*projection*, `π`) chọn các thuộc tính.

Với quan hệ đơn hàng:

```text
Orders(order_id, customer_id, amount)
(101, 1, 300)
(102, 1, 150)
(103, 2,  90)

π_customer_id(Orders) = {(1), (2)}
```

Ngược lại, SQL:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id;
```

trả ra **ba hàng** với `customer_id` lần lượt là `1, 1, 2`. Đây là **phép chiếu đa tập**: mỗi bản ghi đầu vào tạo một hàng đầu ra, kể cả khi chúng có cùng giá trị ở cột được chọn.

Muốn tiến gần ngữ nghĩa phép chiếu tập hợp, dùng:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Kết quả là `1, 2`, mỗi giá trị một lần.

### `DISTINCT` so sánh toàn bộ các cột được chọn

Xem hai câu truy vấn:

```sql
-- Chỉ xét cột customer_id khi loại trùng.
SELECT DISTINCT customer_id
FROM orders;

-- Xét cả cặp (order_id, customer_id) khi loại trùng.
SELECT DISTINCT order_id, customer_id
FROM orders;
```

Câu đầu trả **hai** hàng. Câu thứ hai trả **ba** hàng, vì `order_id` đã khác nhau theo khóa chính. `DISTINCT` **không có nghĩa chọn một hàng tùy ý cho mỗi `customer_id`** khi còn chọn thêm nhiều cột; nó khử trùng theo **toàn bộ bộ giá trị đầu ra**.

Nếu cần “mỗi khách một đơn gần nhất”, yêu cầu đó phải được diễn đạt bằng tiêu chí thời gian và quy tắc chọn hàng (ví dụ `ROW_NUMBER()` hoặc truy vấn thích hợp), **không thể chỉ thêm `DISTINCT` một cách tùy tiện**.

## 5. Phân biệt bốn dạng “trùng dữ liệu”

Trong thực tế, “có dữ liệu trùng” có thể nói đến những tình huống rất khác nhau.

| Tình huống | Ví dụ | Có nhất thiết là lỗi? | Hướng xử lý |
| --- | --- | --- | --- |
| **Lặp giá trị của một thuộc tính không khóa** | Hai đơn `101` và `102` đều có `customer_id = 1`. | **Không.** Đây là liên kết một–nhiều hợp lệ. | Giữ nguyên; hiểu bội số của mối quan hệ. |
| **Hai hàng SQL trùng mọi giá trị được lưu** | Một bảng nhập thô không có khóa chứa hai hàng `('A', 10)`. | Tùy ý nghĩa; thường đáng kiểm tra. | Xác định khóa thực thể/sự kiện và dùng ràng buộc hoặc quy trình nạp phù hợp. |
| **Hai bản ghi khác ID nhưng cùng thực thể nghiệp vụ** | Hai tài khoản khác `customer_id` nhưng thực ra là một khách hàng. | Có thể là lỗi chất lượng dữ liệu. | Đối soát khóa nghiệp vụ, quy tắc định danh và quy trình gộp; `DISTINCT` theo ID không sửa được. |
| **Hai hàng kết quả giống nhau sau `SELECT`/`JOIN`** | `SELECT customer_id FROM orders` trả `1` hai lần. | Thường là hệ quả truy vấn hợp lệ. | Quyết định bài toán cần đơn hàng, khách duy nhất, số lượt hay một tổng hợp khác. |

Một bảng SQL **không khai báo khóa** có thể lưu hai hàng hoàn toàn giống nhau. Ngược lại, bảng có `PRIMARY KEY` vẫn có thể cho kết quả trùng sau khi **không chọn cột khóa**.

Ví dụ minh họa bảng nhập liệu chưa có ràng buộc:

```sql
CREATE TABLE import_codes (
    code VARCHAR(20)
);

INSERT INTO import_codes (code)
VALUES ('X01'), ('X01'), ('X02');

SELECT code FROM import_codes;
-- Có thể trả: X01, X01, X02.
```

Điều đó **không mâu thuẫn với lý thuyết quan hệ**: SQL cho phép những trường hợp mà mô hình quan hệ tập hợp thuần túy không cho phép. Nếu nghiệp vụ yêu cầu mỗi mã chỉ xuất hiện một lần, nên định nghĩa khóa hoặc `UNIQUE` phù hợp trên bảng đích.

## 6. `JOIN` tạo ra bội số hàng như thế nào?

Kết quả `JOIN` có thể có nhiều hàng cùng giá trị vì quan hệ giữa các bảng là **một–nhiều** hoặc **nhiều–nhiều**. Hãy xét:

```sql
SELECT c.customer_id,
       c.full_name,
       o.order_id,
       i.product_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS i
  ON i.order_id = o.order_id
ORDER BY c.customer_id, o.order_id, i.product_id;
```

Kết quả minh họa:

| customer_id | full_name | order_id | product_id |
| ---: | --- | ---: | ---: |
| 1 | An | 101 | 501 |
| 1 | An | 101 | 502 |
| 1 | An | 102 | 503 |
| 2 | Bình | 103 | 501 |

**Đơn 101 xuất hiện hai lần** vì đơn đó có hai dòng sản phẩm. Đây là kết quả chính xác cho câu hỏi **“Những dòng sản phẩm nào thuộc các đơn hàng?”**.

Nhưng nếu chỉ chọn tên khách:

```sql
SELECT c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS i
  ON i.order_id = o.order_id
ORDER BY c.full_name;
```

thì kết quả gồm **An, An, An, Bình**. Số lần xuất hiện của tên An ở đây phản ánh **ba dòng sản phẩm liên quan qua `JOIN`**, không phải ba khách hàng khác nhau và cũng không phải ba đơn hàng.

Có thể hình dung đơn 101 khớp **một** hàng `orders` với **hai** hàng `order_items`, nên sau `JOIN` nó tạo **hai hàng kết quả**. Với các phép `JOIN` tiếp theo, bội số có thể tăng nữa tùy số bản ghi khớp.

> Nếu bỗng thấy số hàng sau `JOIN` tăng mạnh, trước tiên hãy hỏi: **mỗi hàng ở bên trái khớp bao nhiêu hàng ở bên phải?** Không nên vội thêm `DISTINCT` khi chưa biết bội số đó có đúng với nghiệp vụ không.

### Sai điều kiện `JOIN` có thể nhân dữ liệu nghiêm trọng hơn

Nếu bỏ nhầm điều kiện kết nối và tạo **tích Descartes** (*Cartesian product*), mọi hàng bên trái được ghép với mọi hàng bên phải. Ví dụ `customers` có 3 hàng và `orders` có 3 hàng thì phép kết hợp không có điều kiện có thể tạo **9 hàng**, thay vì 3 hàng hợp lệ theo quan hệ khách–đơn.

Một số `JOIN` hợp lệ vẫn tạo nhiều hàng do quan hệ N–N; vì vậy **số lượng tăng không tự chứng minh truy vấn sai**. Cần so với ý nghĩa một hàng đầu ra phải đại diện cho điều gì.

## 7. Bội số ảnh hưởng ra sao đến `COUNT` và `SUM`?

Đây là nguồn lỗi số liệu rất thường gặp.

### 7.1. Đếm đơn sau khi `JOIN` với dòng sản phẩm

Giả sử cần đếm **số đơn hàng của từng khách**. Nếu nối cả `order_items` rồi đếm `order_id`:

```sql
SELECT c.customer_id,
       COUNT(o.order_id) AS counted_rows
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Kết quả là:

| customer_id | counted_rows |
| ---: | ---: |
| 1 | 3 |
| 2 | 1 |
| 3 | 0 |

**An chỉ có hai đơn** nhưng kết quả là **3** vì đơn 101 được đếm hai lần theo số dòng sản phẩm.

Nếu chỉ muốn đếm đơn, một cách gọn và rõ nhất là **không `JOIN` bảng `order_items` khi không cần**:

```sql
SELECT c.customer_id,
       COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Kết quả đúng là `(1, 2)`, `(2, 1)`, `(3, 0)`.

Nếu vẫn phải `JOIN` nhiều bảng và có lý do để đếm đơn riêng biệt, có thể dùng:

```sql
SELECT c.customer_id,
       COUNT(DISTINCT o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Vì `order_id` định danh một đơn, `COUNT(DISTINCT o.order_id)` đếm số ID đơn **khác nhau**. Cần nhận thức rõ điều mình đang đếm: **số đơn**, **số dòng sản phẩm**, **số khách** hay **số đơn vị hàng** là những chỉ số khác nhau.

### 7.2. `COUNT(*)` khác `COUNT(column)`

Với `LEFT JOIN`, khách Chi không có đơn vẫn tạo **một hàng kết quả** với các cột phía `orders` là `NULL`.

```sql
SELECT c.customer_id,
       COUNT(*) AS rows_after_join,
       COUNT(o.order_id) AS orders_found
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

| customer_id | rows_after_join | orders_found |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 2 | 1 | 1 |
| 3 | 1 | 0 |

- `COUNT(*)` đếm **số hàng trong nhóm**, kể cả hàng có `NULL`.
- `COUNT(o.order_id)` chỉ đếm hàng có `o.order_id` **không `NULL`**.
- `COUNT(DISTINCT o.order_id)` đếm **giá trị ID khác nhau và không `NULL`**.

Nếu dùng `COUNT(*)` để đếm đơn qua `LEFT JOIN`, khách chưa mua gì có thể bị tính nhầm là có một đơn.

### 7.3. `SUM` có thể nhân tiền

Với dữ liệu minh họa, tổng giá trị ba đơn là:

```text
300 + 150 + 90 = 540
```

Câu truy vấn sau **sai đối với mục tiêu tổng tiền cấp đơn**:

```sql
SELECT SUM(o.amount) AS wrong_total
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id;
```

Kết quả là **840**, vì `amount = 300` của đơn 101 bị nhân hai: `300 + 300 + 150 + 90`.

Để tính tổng tiền từ giá trị **cấp đơn hàng**, truy vấn đúng là:

```sql
SELECT SUM(amount) AS correct_total
FROM orders;
-- 540.00
```

Không nên sửa ví dụ trên bằng `SUM(DISTINCT o.amount)`. Lệnh này loại **giá trị số tiền trùng nhau**, không phải loại **đơn hàng trùng nhau**. Nếu hai đơn khác nhau cùng có giá trị 300, `SUM(DISTINCT amount)` chỉ cộng 300 một lần và gây thiếu tiền.

**Nguyên tắc:** Trước khi tính tổng, hãy xác định **grain** — mỗi hàng đại diện cho **một đơn**, **một dòng sản phẩm**, **một giao dịch thanh toán** hay một sự kiện khác. Tổng hợp dữ liệu ở đúng mức grain, hoặc tổng hợp trước khi nối sang bảng có thể nhân hàng.

## 8. Khi nào nên dùng `DISTINCT`, `GROUP BY` và `EXISTS`?

Ba công cụ này có thể cho các kết quả nhìn giống nhau trong một bài toán đơn giản, nhưng chúng **diễn đạt ý định khác nhau**.

### 8.1. `DISTINCT`: cần các bộ giá trị khác nhau

Câu hỏi: **“Những mã khách hàng nào từng phát sinh đơn?”**

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Kết quả: **1, 2**. Đây là đúng mục đích loại các `customer_id` lặp trong kết quả.

### 8.2. `GROUP BY`: cần thống kê theo nhóm

Câu hỏi: **“Mỗi khách có bao nhiêu đơn và tổng tiền là bao nhiêu?”**

```sql
SELECT c.customer_id,
       c.full_name,
       COUNT(o.order_id) AS order_count,
       COALESCE(SUM(o.amount), 0) AS total_amount
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

| customer_id | full_name | order_count | total_amount |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 450.00 |
| 2 | Bình | 1 | 90.00 |
| 3 | Chi | 0 | 0.00 |

`GROUP BY` tạo **một nhóm cho mỗi bộ giá trị nhóm**; các hàm tổng hợp tính số liệu trong từng nhóm. `COALESCE` biến kết quả `SUM` bằng `NULL` ở khách không có đơn thành 0 cho mục đích hiển thị.

Nếu chỉ nhóm theo `full_name`, hai khách cùng tên có thể bị gộp thành một nhóm. Vì thế nên nhóm theo **định danh thực thể**, và thêm tên để hiển thị.

### 8.3. `EXISTS`: chỉ cần biết có bản ghi liên quan hay không

Câu hỏi: **“Những khách nào đã từng đặt ít nhất một đơn?”**

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả: **An** và **Bình**, mỗi khách một dòng, vì truy vấn ngoài đi qua bảng `customers` có khóa duy nhất và `EXISTS` chỉ kiểm tra **có ít nhất một bản ghi khớp**.

Cách khác là `JOIN` rồi `DISTINCT`, nhưng `EXISTS` thường diễn đạt ý định “có hay không” trực tiếp hơn và không tạo bội số hàng trung gian như một phép `JOIN` thông thường. Hiệu năng thực tế còn tùy DBMS và kế hoạch thực thi.

| Mục đích | Công cụ phù hợp | Lý do |
| --- | --- | --- |
| Liệt kê các cặp giá trị **khác nhau** | `SELECT DISTINCT` | Loại hàng giống nhau trên các biểu thức được chọn. |
| Tính số lượng, tổng, trung bình **theo nhóm** | `GROUP BY` với hàm tổng hợp | Diễn đạt phép thống kê, không chỉ loại trùng. |
| Lọc thực thể **có hoặc không có** quan hệ liên quan | `EXISTS` / `NOT EXISTS` | Diễn đạt điều kiện tồn tại, tránh nhân hàng do `JOIN`. |
| Đếm số thực thể khác nhau sau `JOIN` có bội số | `COUNT(DISTINCT key)` khi thích hợp | Đếm theo khóa đúng của thực thể cần thống kê. |
| Cần hiển thị toàn bộ các sự kiện | Không dùng `DISTINCT` một cách tùy tiện | Các hàng lặp có thể đại diện cho các sự kiện thật khác nhau. |

## 9. `UNION` và `UNION ALL`: tập hợp và đa tập trong phép hợp

Khi ghép kết quả hai truy vấn, cách chọn toán tử quyết định có giữ bản ghi trùng hay không.

```sql
-- Danh sách khách từ hai nhóm đơn hàng, giữ mọi lần xuất hiện.
SELECT customer_id
FROM orders
WHERE order_id IN (101, 102)

UNION ALL

SELECT customer_id
FROM orders
WHERE order_id = 103;
```

Từ bộ dữ liệu minh họa, kết quả đa tập là **1, 1, 2**.

Đổi `UNION ALL` thành `UNION`:

```sql
SELECT customer_id
FROM orders
WHERE order_id IN (101, 102)

UNION

SELECT customer_id
FROM orders
WHERE order_id = 103;
```

Kết quả chỉ còn **1, 2**. Theo mặc định, `UNION` loại hàng trùng trong kết quả hợp; `UNION ALL` giữ mọi lần xuất hiện.

| Phép toán | Ngữ nghĩa thường dùng | Ví dụ ý nghĩa |
| --- | --- | --- |
| `UNION` | Hợp có loại hàng trùng; gần với phép hợp tập hợp. | Danh sách khách duy nhất từ hai nguồn đã được chuẩn hóa khóa. |
| `UNION ALL` | Hợp giữ mọi hàng; số lần xuất hiện được cộng từ các nhánh. | Gom các giao dịch/sự kiện từ nhiều nguồn khi mỗi hàng có ý nghĩa. |
| `INTERSECT` | Lấy hàng xuất hiện ở cả hai kết quả; thường loại trùng theo mặc định. | Các mã xuất hiện trong cả hai tập kết quả. |
| `EXCEPT` | Lấy hàng có ở truy vấn trái nhưng không có ở truy vấn phải; thường loại trùng theo mặc định. | Các mã có trong danh sách A nhưng vắng mặt ở B. |

Các hệ quản trị khác nhau về khả năng hỗ trợ và cú pháp của `INTERSECT`, `EXCEPT`, các biến thể `ALL` và một số thao tác tương ứng. Khi triển khai, cần kiểm tra theo **DBMS và phiên bản cụ thể**.

**Chú ý:** `UNION ALL` phù hợp khi muốn giữ mọi sự kiện, nhưng nếu cùng một sự kiện bị pipeline nạp hai lần, phải xử lý tính lặp theo **ID sự kiện/khóa nghiệp vụ**, chứ không mặc nhiên coi mọi bản ghi giống nhau là có thể xóa.

## 10. `NULL`, so sánh và khử trùng có điểm gì đặc biệt?

Trong SQL, `NULL` thường biểu diễn giá trị chưa biết hoặc không hiện diện. Biểu thức `NULL = NULL` **không cho kết quả `TRUE`** trong logic SQL ba trị; vì vậy dùng `IS NULL` để kiểm tra giá trị thiếu.

Tuy nhiên, khi `DISTINCT` hoặc các phép tập hợp khử trùng, các giá trị `NULL` ở vị trí tương ứng được **xem là không phân biệt được** cho mục đích xác định hàng trùng. Ví dụ, nếu một cột có các giá trị:

```text
NULL
NULL
'A'
'A'
'B'
```

thì:

```sql
SELECT DISTINCT value_column
FROM example_values;
```

trong hệ SQL phù hợp có thể trả **ba hàng**: một `NULL`, `'A'` và `'B'`. Đây là mô tả hành vi, giả định có bảng `example_values` như trên; bảng này không nằm trong lược đồ bán hàng đã tạo.

Các quy tắc liên quan:

- `GROUP BY value_column` cũng thường gom các `NULL` vào **cùng một nhóm**.
- `COUNT(*)` đếm tất cả hàng, kể cả hàng có `NULL`.
- `COUNT(value_column)` bỏ qua `NULL`.
- `COUNT(DISTINCT value_column)` đếm các giá trị **khác nhau và không `NULL`**.
- `UNIQUE` trên một cột của bảng có thể có quy tắc xử lý nhiều `NULL` **khác nhau theo DBMS, phiên bản và cấu hình**. Không nên lấy quy tắc `DISTINCT` để suy ra quy tắc `UNIQUE` ở mọi hệ.

Ngoài `NULL`, tiêu chí “hai chuỗi giống nhau” còn có thể chịu ảnh hưởng của **collation**, quy tắc hoa/thường, dấu và chuẩn hóa Unicode. Khi đếm khách hàng theo email hoặc mã, cần xác định rõ **định nghĩa trùng về mặt nghiệp vụ**, không chỉ dựa vào phép khử trùng mặc định.

## 11. Vì sao khóa chính và `UNIQUE` không thay thế `DISTINCT`?

Khóa và ràng buộc bảo vệ dữ liệu **khi ghi**; `DISTINCT` quy định các hàng **khi đọc kết quả**.

`PRIMARY KEY (order_id)` trong bảng `orders` bảo đảm không có hai bản ghi có cùng `order_id`. Nhưng truy vấn:

```sql
SELECT customer_id
FROM orders;
```

vẫn được phép trả hai hàng `1`, vì hai **đơn hàng khác nhau** có cùng khách.

Ngược lại, nếu bảng đầu vào không bảo đảm duy nhất theo khóa nghiệp vụ, truy vấn:

```sql
SELECT DISTINCT customer_id, full_name
FROM customers;
```

không thể phát hiện chắc chắn hai `customer_id` khác nhau có phải là **cùng một người ngoài đời** hay không. `DISTINCT` chỉ xét bộ giá trị được chọn, không biết danh tính thật hay các quy tắc xác minh.

Nên phân vai như sau:

1. **`PRIMARY KEY`:** chặn trùng **định danh hàng** và không cho khóa chính `NULL`.
2. **`UNIQUE`:** giới hạn trùng ở **một hoặc nhiều thuộc tính theo quy tắc DBMS**, phù hợp với khóa nghiệp vụ khi được thiết kế đúng.
3. **`FOREIGN KEY`:** bảo đảm quan hệ tham chiếu hợp lệ; **không** tự hạn chế số bản ghi con tham chiếu một bản ghi cha.
4. **`DISTINCT`:** loại **các hàng kết quả trùng ở các biểu thức được chọn**.
5. **Kiểm tra chất lượng dữ liệu:** xác định liệu nhiều bản ghi khác ID có phải một thực thể/sự kiện nghiệp vụ hay không.

Ví dụ, nếu hệ thống nhập khách từ nhiều nguồn và muốn ngăn cùng một **mã khách hàng chuẩn hóa** được lưu hai lần, ràng buộc duy nhất trên **mã đã chọn** phù hợp hơn so với việc thêm `DISTINCT` vào mọi báo cáo. Các thao tác ghi đồng thời cũng phải được xử lý theo ràng buộc và cơ chế DBMS, vì “kiểm tra trước rồi chèn” riêng lẻ có thể gặp tranh chấp.

## 12. Thứ tự hàng có liên quan đến tính trùng không?

**Không.** Cả quan hệ toán học và kết quả SQL thông thường đều không mang thứ tự bảo đảm nếu không nêu rõ.

Hai lần chạy:

```sql
SELECT customer_id FROM orders;
```

có thể hiển thị `1, 1, 2` hoặc một thứ tự khác tùy kế hoạch thực thi, chỉ mục, tình trạng dữ liệu và DBMS. `DISTINCT` cũng không có nghĩa kết quả sẽ được **sắp xếp**.

Để cần thứ tự, dùng:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id, order_id;
```

Thứ tự rõ ràng hơn vì khóa `order_id` giúp phân biệt hai đơn của khách 1. Khi loại trùng chỉ theo `customer_id`, có thể viết:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Nếu phải phân trang, cần `ORDER BY` có tiêu chí **ổn định và đủ phân biệt** các hàng. Kết quả sắp xếp theo cột không duy nhất có thể đổi vị trí những hàng cùng giá trị; trong môi trường dữ liệu thay đổi liên tục, còn cần cân nhắc phân trang theo khóa và nhất quán phiên đọc.

## 13. `DISTINCT` có chi phí — và không phải cách chữa mọi truy vấn sai

Để khử trùng, DBMS có thể cần **sắp xếp**, **băm/nhóm** hoặc dựa vào **chỉ mục/tính duy nhất đã biết**. Vì thế:

- Trên bảng lớn, `DISTINCT` có thể tiêu thụ thêm CPU, bộ nhớ hoặc dung lượng tạm.
- Nếu các cột chọn đã có tính duy nhất được DBMS nhận biết, hệ tối ưu có thể loại bỏ thao tác khử trùng không cần thiết.
- Nếu `JOIN` nhân dữ liệu hàng triệu lần do sai khóa, thêm `DISTINCT` bên ngoài có thể che kết quả trùng nhưng vẫn khiến truy vấn tốn nhiều tài nguyên.
- Nếu lệnh `SUM`/`COUNT` đã tính sai vì nhân hàng, một `DISTINCT` ở kết quả cuối **không sửa lại các phép cộng đã thực hiện**.
- Nếu cùng sự kiện được nạp hai lần nhưng có ID kỹ thuật khác nhau, `DISTINCT` trên toàn bộ hàng có thể không loại được.

Khi thấy kết quả trùng bất ngờ, kiểm tra theo thứ tự:

1. **Một hàng đầu ra đang đại diện cho gì?** Khách hàng, đơn hàng, dòng sản phẩm hay sự kiện?
2. **Khóa của đơn vị đó là gì?** `customer_id`, `order_id` hay `(order_id, product_id)`?
3. **Bảng đầu vào có bị lặp dữ liệu nghiệp vụ không?** Có ràng buộc duy nhất phù hợp không?
4. **Mỗi `JOIN` tạo bội số bao nhiêu?** Khóa kết nối có đủ cột, có join N–N không?
5. **Đang đếm/cộng ở đúng grain chưa?** Có đang lấy tổng tiền cấp đơn sau khi nối xuống cấp dòng sản phẩm không?
6. **Người dùng muốn “mỗi thực thể một dòng” hay “mỗi sự kiện một dòng”?** Từ đó mới chọn `EXISTS`, `GROUP BY`, `DISTINCT` hoặc giữ nguyên tất cả hàng.

Có thể dùng các phép đếm đơn giản để khoanh vùng:

```sql
-- Có bao nhiêu đơn?
SELECT COUNT(*) AS all_orders
FROM orders;

-- Có bao nhiêu khách khác nhau từng đặt đơn?
SELECT COUNT(DISTINCT customer_id) AS ordering_customers
FROM orders;

-- Một khách có bao nhiêu đơn?
SELECT customer_id, COUNT(*) AS orders_per_customer
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
```

Kết quả bộ dữ liệu: **3 đơn**, **2 khách từng đặt**, và số đơn lần lượt của khách 1 và 2 là **2** và **1**. Những số khác nhau này đều đúng vì trả lời **ba câu hỏi khác nhau**.

## 14. Bài luyện tập: dự đoán kết quả trước khi chạy

Sử dụng đúng bộ dữ liệu ở mục 3.

### Câu 1: Có bao nhiêu hàng?

```sql
SELECT customer_id
FROM orders;
```

**Đáp án:** 3 hàng, gồm các giá trị `1, 1, 2` (không bảo đảm thứ tự nếu không `ORDER BY`). `SELECT` mặc định giữ bội số.

### Câu 2: Thêm `DISTINCT` thay đổi điều gì?

```sql
SELECT DISTINCT customer_id
FROM orders;
```

**Đáp án:** Còn 2 hàng: `1` và `2`. Hai đơn khác nhau của An tạo cùng giá trị ở phép chiếu `customer_id` nên được gộp thành một giá trị.

### Câu 3: Vì sao `DISTINCT` vẫn trả ba hàng?

```sql
SELECT DISTINCT order_id, customer_id
FROM orders;
```

**Đáp án:** `order_id` duy nhất theo PK. Ba cặp `(order_id, customer_id)` đều khác nhau.

### Câu 4: Khách An có mấy đơn sau khi nối chi tiết sản phẩm?

```sql
SELECT COUNT(*) AS joined_rows
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.customer_id = 1;
```

**Đáp án:** 3 **hàng kết quả sau nối**, gồm hai dòng của đơn 101 và một dòng của đơn 102. An có **2 đơn hàng**, nên nếu cần đếm đơn phải dùng truy vấn đúng grain hoặc `COUNT(DISTINCT o.order_id)`.

### Câu 5: Có thể dùng `SUM(DISTINCT amount)` để chữa lỗi nhân đơn không?

**Đáp án:** **Không.** Hai đơn thực sự khác nhau vẫn có thể có cùng số tiền. `SUM(DISTINCT amount)` loại các **giá trị tiền bằng nhau**, không định danh các đơn. Hãy tính từ dữ liệu cấp đơn hoặc tổng hợp lại đúng cấp trước khi nối.

### Câu 6: Vì sao khách Chi được đếm một hàng nhưng không có đơn?

```sql
SELECT c.customer_id,
       COUNT(*) AS matched_rows,
       COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.customer_id = 3
GROUP BY c.customer_id;
```

**Đáp án:** `LEFT JOIN` giữ một hàng của Chi, với cột `o.order_id` bằng `NULL`. Vì thế `COUNT(*) = 1` nhưng `COUNT(o.order_id) = 0`.

### Câu 7: Khi nào dùng `UNION ALL`?

**Đáp án:** Khi muốn **giữ tất cả hàng** từ các nhánh truy vấn, chẳng hạn các sự kiện giao dịch cần được tính đầy đủ. Nếu muốn hợp các bộ giá trị **duy nhất**, `UNION` phù hợp hơn. Trong pipeline dữ liệu, vẫn cần xử lý **sự kiện gửi lặp** dựa trên định danh và quy tắc nghiệp vụ.

---

**Ghi nhớ:** Trong lý thuyết quan hệ, một quan hệ là **tập hợp các bộ**, không có bộ trùng hệt nhau. Trong SQL, kết quả `SELECT` mặc định thường là **đa tập**, giữ các hàng giống nhau sau phép chiếu hoặc `JOIN`. Trùng ở cột không khóa có thể hoàn toàn hợp lệ; trùng kết quả có thể do chọn ít cột hoặc do bội số của liên kết. Muốn kết quả đúng, hãy bắt đầu từ **ý nghĩa mỗi hàng và khóa định danh**, rồi mới chọn `DISTINCT`, `GROUP BY`, `EXISTS` hay cách tổng hợp thích hợp.
