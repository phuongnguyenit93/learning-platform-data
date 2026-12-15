# Phân biệt bảng cơ sở, bảng dẫn xuất và kết quả truy vấn

Khi làm việc với SQL, chúng ta thường nhìn thấy những ô dữ liệu được sắp thành hàng và cột. Tuy nhiên, **cùng một hình thức bảng trên màn hình có thể đại diện cho những đối tượng rất khác nhau**: một bảng thực sự lưu dữ liệu trong cơ sở dữ liệu, một bảng tạm được hình thành bên trong câu truy vấn hoặc một tập hàng vừa được trả về cho ứng dụng.

Phân biệt các khái niệm này giúp người học trả lời chính xác: **dữ liệu được lưu ở đâu, tồn tại bao lâu, do ai quản lý, có cập nhật được không, và khi dữ liệu gốc thay đổi thì kết quả có thay đổi theo không?**

Bài thuộc chương **Mô hình quan hệ** của **DATABASE_FUNDAMENTALS**. Nó nối các khái niệm về bảng, khóa và ràng buộc toàn vẹn với SQL cơ bản; đồng thời đặt nền cho chuẩn hóa, giao dịch, truy cập đồng thời, chỉ mục và cách chọn, kết nối, vận hành hệ quản trị cơ sở dữ liệu (DBMS). Ví dụ sử dụng cú pháp **PostgreSQL** để có thể chạy và quan sát; các DBMS khác có thể có cú pháp hoặc khả năng cập nhật view, materialized view khác nhau.

## 1. Ba khái niệm phải nhận diện được

### 1.1. Bảng cơ sở (*base table*)

**Bảng cơ sở** là bảng được định nghĩa trong lược đồ cơ sở dữ liệu, có tên, các cột, kiểu dữ liệu và thường có các ràng buộc. Các hàng của bảng được DBMS quản lý trong nơi lưu trữ của cơ sở dữ liệu. Bảng cơ sở là nguồn dữ liệu mà nhiều câu truy vấn có thể đọc hoặc thay đổi.

Ví dụ, bảng `customers` lưu khách hàng; bảng `orders` lưu đơn hàng. Chúng có thể được tạo bằng `CREATE TABLE` và được thao tác thông qua `INSERT`, `SELECT`, `UPDATE`, `DELETE`.

> “Cơ sở” mô tả **loại đối tượng dữ liệu**, không khẳng định bảng là nguồn dữ liệu ban đầu hay không bao giờ được tạo từ một truy vấn. Một bảng được tạo bằng `CREATE TABLE ... AS SELECT` vẫn trở thành một bảng lưu trữ độc lập sau khi lệnh hoàn tất.

Bảng cơ sở thường tồn tại qua nhiều phiên làm việc, cho đến khi bị xóa hoặc thay đổi có chủ đích. Một số DBMS cũng có **temporary base table**: đây vẫn là một đối tượng bảng có lưu dữ liệu, nhưng vòng đời bị giới hạn theo phiên hoặc giao dịch. Do đó, không nên định nghĩa “bảng cơ sở” đơn giản là “bảng tồn tại mãi mãi”.

### 1.2. Bảng dẫn xuất (*derived table*)

Theo nghĩa **cụ thể trong SQL**, *derived table* là biểu thức truy vấn con `SELECT` được đặt trong mệnh đề `FROM` để câu truy vấn bên ngoài dùng như một nguồn hàng và cột.

```sql
SELECT d.order_id, d.total_amount
FROM (
    SELECT order_id, SUM(quantity * unit_price) AS total_amount
    FROM order_items
    GROUP BY order_id
) AS d
WHERE d.total_amount >= 150000;
```

Trong ví dụ trên, tập hàng có tên tạm `d` được **dẫn xuất** bằng cách nhóm các dòng hàng rồi tính tổng; câu truy vấn ngoài lọc tập hàng đó.

Đặc điểm cần nhớ:

- Có thể gồm các phép lọc, chiếu cột, nối bảng, nhóm, tổng hợp và tính toán.
- Được sử dụng **trong phạm vi câu SQL chứa nó**, không tự tạo một bảng vĩnh viễn có tên `d` trong lược đồ.
- Tên `d` là **bí danh (alias)** để tham chiếu cột như `d.total_amount`.
- DBMS có quyền tối ưu, hợp nhất hoặc thực hiện các bước trung gian; **không được mặc định nó luôn tạo một bản sao vật lý riêng trong bộ nhớ hay trên đĩa**.
- Truy vấn con trong `FROM` có thể dẫn xuất từ một hoặc nhiều bảng cơ sở, view hay biểu thức truy vấn khác.

Trong lý thuyết quan hệ, cách nói “quan hệ dẫn xuất” (*derived relation*) có nghĩa rộng hơn: quan hệ được xác định từ các quan hệ khác thông qua các phép toán quan hệ. Trong SQL thực hành, cần phân biệt nghĩa rộng ấy với **cú pháp cụ thể `FROM (SELECT ...) AS alias`**. Một view cũng biểu diễn một truy vấn dẫn xuất, nhưng không được gọi là “derived table” theo cùng ý nghĩa cú pháp ở mọi tài liệu.

### 1.3. Kết quả truy vấn (*query result* / *result set*)

**Kết quả truy vấn** là các hàng và cột mà một lệnh `SELECT` tạo ra hoặc trả về cho thành phần gọi, chẳng hạn trình duyệt cơ sở dữ liệu, driver hoặc API của ứng dụng.

```sql
SELECT order_id, status
FROM orders
WHERE status = 'paid'
ORDER BY order_id;
```

Một công cụ SQL thường hiển thị kết quả dưới dạng lưới giống hệt bảng cơ sở, nhưng lưới này **không có nghĩa DBMS vừa tạo một bảng lưu trữ mới**. Kết quả tồn tại theo vòng đời truy vấn và cơ chế driver/ứng dụng: có thể được stream, được buffer, được hiển thị hoặc được copy vào bộ nhớ ứng dụng. Những lựa chọn thực thi đó không làm nó thành đối tượng bảng có tên trong lược đồ.

Một bảng dẫn xuất là **đầu vào trung gian** cho một câu truy vấn bao ngoài; kết quả truy vấn là **đầu ra quan sát được** của câu truy vấn đã thực thi. Cùng một biểu thức `SELECT` có thể đóng vai trò tạo bảng dẫn xuất nếu đặt trong `FROM`, hoặc tạo kết quả cuối nếu gửi trực tiếp tới DBMS.

### 1.4. Sơ đồ quan hệ giữa các đối tượng

```mermaid
flowchart TD
    A["Bảng cơ sở: customers"] --> D["Biểu thức SELECT / JOIN / GROUP BY"]
    B["Bảng cơ sở: orders"] --> D
    C["Bảng cơ sở: order_items"] --> D
    D --> E["Bảng dẫn xuất d trong FROM"]
    E --> F["Câu SELECT bên ngoài"]
    F --> G["Kết quả truy vấn trả cho ứng dụng"]
    D -. "Lưu định nghĩa" .-> V["VIEW"]
    D -. "Lưu kết quả tại thời điểm làm mới" .-> M["MATERIALIZED VIEW"]
```

Các mũi tên biểu diễn **nguồn gốc logic của dữ liệu**, không khẳng định mọi truy vấn đều chạy tuần tự qua các bước vật lý này. Bộ tối ưu truy vấn có thể chọn một kế hoạch thực thi khác nhưng vẫn phải bảo toàn ngữ nghĩa được bảo đảm bởi SQL và DBMS.

## 2. Một ví dụ xuyên suốt: khách hàng và đơn mua sách

Giả sử hệ thống bán sách cần lưu khách hàng, sản phẩm, đơn hàng và dòng hàng. Mỗi đơn thuộc một khách; một đơn có thể gồm nhiều sản phẩm; số lượng mua phải dương và giá chốt tại thời điểm mua không âm.

### 2.1. Tạo các bảng cơ sở

Các lệnh dưới đây dành cho môi trường thực hành PostgreSQL trống, chưa có bốn bảng cùng tên.

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL
);

CREATE TABLE products (
    product_id   BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on  DATE NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('pending', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

Trong đó:

- `customers.customer_id` và `orders.order_id` là **khóa chính** để định danh từng hàng.
- `orders.customer_id` là **khóa ngoại** tham chiếu khách hàng tồn tại.
- Khóa chính ghép `(order_id, product_id)` của `order_items` quy định mỗi sản phẩm có một dòng trong mỗi đơn. Nếu nghiệp vụ cần nhiều dòng cho cùng một sản phẩm, phải thay thiết kế khóa.
- `CHECK` và `NOT NULL` chặn một số giá trị không hợp lệ; chúng không tự bảo đảm mọi quy tắc liên bảng hay transaction của nghiệp vụ.

Đây là ví dụ **mô hình quan hệ được chuẩn hóa ở mức phù hợp**: khách hàng và sản phẩm có bảng riêng, còn dòng đơn hàng mang giá chốt `unit_price` để giữ ý nghĩa lịch sử, độc lập với giá niêm yết hiện tại.

### 2.2. Nạp bộ dữ liệu nhỏ

```sql
INSERT INTO customers (customer_id, full_name) VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi');

INSERT INTO products (product_id, product_name) VALUES
    (10, 'Sách SQL'),
    (11, 'Sổ tay');

INSERT INTO orders (order_id, customer_id, ordered_on, status) VALUES
    (101, 1, DATE '2026-12-01', 'paid'),
    (102, 1, DATE '2026-12-03', 'pending'),
    (103, 2, DATE '2026-12-03', 'paid');

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
    (101, 10, 2, 100000.00),
    (101, 11, 1,  50000.00),
    (102, 11, 3,  50000.00),
    (103, 10, 1, 100000.00);
```

Trạng thái các đơn:

| `order_id` | Khách | `status` | Tổng từ dòng hàng |
| --- | --- | --- | ---: |
| 101 | An | `paid` | 250.000 |
| 102 | An | `pending` | 150.000 |
| 103 | Bình | `paid` | 100.000 |

Tổng được tính từ `quantity × unit_price`. Đây là **giá trị tính được**, chưa phải một cột lưu sẵn trong bảng `orders`.

## 3. Khi đọc một bảng cơ sở, kết quả vẫn là kết quả truy vấn

Xét câu lệnh:

```sql
SELECT order_id, customer_id, status
FROM orders
ORDER BY order_id;
```

Kết quả:

| `order_id` | `customer_id` | `status` |
| ---: | ---: | --- |
| 101 | 1 | paid |
| 102 | 1 | pending |
| 103 | 2 | paid |

Hai đối tượng cần phân biệt:

1. **`orders`** vẫn là bảng cơ sở đã được khai báo và lưu trong DBMS.
2. Ba hàng trên màn hình là **kết quả của lệnh `SELECT`** lấy từ `orders`; chúng chỉ gồm những cột đã yêu cầu.

Nếu bỏ `status` khỏi danh sách `SELECT`, kết quả không còn cột trạng thái, dù cột `orders.status` vẫn tồn tại trong bảng cơ sở. Tương tự, nếu thêm `WHERE` để chỉ lấy đơn đã thanh toán thì kết quả có ít hàng hơn, nhưng không làm mất các đơn khác trong bảng.

Vì vậy, **truy vấn trực tiếp từ bảng cơ sở không biến kết quả của truy vấn thành bảng cơ sở**. Đây là sự phân biệt cơ bản khi nhìn dữ liệu qua một công cụ quản trị SQL.

## 4. Bảng dẫn xuất: đặt một truy vấn bên trong `FROM`

Yêu cầu mới: “Tính tổng từng đơn, rồi chỉ giữ các đơn có tổng từ 150.000 trở lên”.

### 4.1. Truy vấn con tạo bảng dẫn xuất

```sql
SELECT
    totals.order_id,
    totals.total_amount
FROM (
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM order_items AS oi
    GROUP BY oi.order_id
) AS totals
WHERE totals.total_amount >= 150000
ORDER BY totals.order_id;
```

Phần trong `FROM (...) AS totals` tạo bảng dẫn xuất logic gồm:

| `order_id` | `total_amount` |
| ---: | ---: |
| 101 | 250.000 |
| 102 | 150.000 |
| 103 | 100.000 |

Câu truy vấn bên ngoài áp dụng `WHERE totals.total_amount >= 150000` nên trả về:

| `order_id` | `total_amount` |
| ---: | ---: |
| 101 | 250.000 |
| 102 | 150.000 |

Quan sát hai vai trò:

- `totals` là **tên tạm để biểu diễn kết quả của truy vấn con** trong câu lệnh đang chạy.
- Hai hàng cuối cùng là **kết quả của toàn bộ truy vấn**, được gửi cho client.

Không có lệnh `CREATE TABLE totals`; chạy một câu `SELECT * FROM totals` độc lập sau đó sẽ không tìm thấy bảng `totals`, trừ khi tồn tại một đối tượng thật cùng tên được tạo riêng.

### 4.2. Bảng dẫn xuất có thể kết hợp nhiều bảng

Yêu cầu: “Hiển thị tên khách, mã đơn và tổng tiền của những đơn đã thanh toán”.

```sql
SELECT
    c.full_name,
    d.order_id,
    d.total_amount
FROM customers AS c
JOIN (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
) AS d
    ON d.customer_id = c.customer_id
ORDER BY d.order_id;
```

Kết quả dự kiến:

| `full_name` | `order_id` | `total_amount` |
| --- | ---: | ---: |
| An | 101 | 250.000 |
| Bình | 103 | 100.000 |

Các bước logic:

1. Lọc các đơn có `status = 'paid'`.
2. Nối với các dòng hàng theo `order_id`.
3. Gom theo đơn và khách, tính `SUM` thành `total_amount`.
4. Dùng bảng dẫn xuất `d` nối với `customers` để lấy tên.
5. Trả các cột và sắp xếp như yêu cầu của client.

Dù ta diễn giải theo từng bước, PostgreSQL có thể **gộp hoặc đẩy các phép toán** khi tối ưu. Không được suy từ cách viết rằng truy vấn con bắt buộc được thực thi xong, lưu thành bảng vật lý rồi mới bắt đầu câu ngoài.

### 4.3. Điều kiện và phạm vi cột

Một bảng dẫn xuất cung cấp cho truy vấn ngoài **chỉ những cột mà truy vấn con xuất ra**. Trong ví dụ trên, câu ngoài dùng được `d.order_id`, `d.customer_id` và `d.total_amount`; không thể dùng `d.ordered_on` nếu truy vấn con chưa chọn cột đó.

Tên cột được đặt bằng `AS` giúp dễ tham chiếu. Nên dùng alias cho derived table dù một số phiên bản DBMS cho phép bỏ qua trong những trường hợp nhất định. Tên alias chỉ tồn tại trong **phạm vi câu lệnh**, không trở thành tên bảng trong schema.

Nếu một truy vấn con có `GROUP BY`, cần hiểu cột nào hợp lệ trong `SELECT`. Những cột không được nhóm thường phải nằm trong biểu thức tổng hợp hoặc được DBMS xác định là phụ thuộc hàm theo khả năng hỗ trợ của nó. Ví dụ chọn `order_id` và tổng tiền, không chọn ngẫu nhiên tên sản phẩm ở cùng nhóm đơn.

## 5. CTE: đặt tên cho biểu thức trung gian trong một câu lệnh

**Common Table Expression (CTE)** được khai báo bằng `WITH`. Nó giúp biểu thức trung gian dễ đọc và có thể tham chiếu trong phạm vi câu SQL theo cú pháp DBMS.

Ví dụ câu `JOIN` với tổng đơn đã thanh toán có thể viết:

```sql
WITH paid_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.full_name,
    p.order_id,
    p.total_amount
FROM paid_totals AS p
JOIN customers AS c ON c.customer_id = p.customer_id
ORDER BY p.order_id;
```

Kết quả vẫn là hai hàng: An / 101 / 250.000 và Bình / 103 / 100.000.

So với derived table trong `FROM`:

| Cú pháp | Cách đặt tên | Phạm vi sử dụng | Vai trò thường gặp |
| --- | --- | --- | --- |
| `FROM (SELECT ...) AS d` | Alias `d` ngay sau truy vấn con | Câu truy vấn chứa `FROM` | Dùng kết quả con làm nguồn hàng để lọc, nối, tổng hợp tiếp |
| `WITH d AS (SELECT ...) ...` | Tên CTE `d` ở đầu câu lệnh | Câu lệnh `WITH` tương ứng | Chia truy vấn phức tạp thành các bước logic dễ đọc, có thể tham chiếu theo quy tắc DBMS |

**CTE không tự tạo bảng cơ sở hay một bảng tạm tồn tại qua nhiều câu SQL.** Trong PostgreSQL, bộ tối ưu có thể inline hoặc materialize CTE tùy điều kiện và lựa chọn thực thi. Chữ “materialize” trong **kế hoạch thực thi** cũng không có nghĩa nó đã tạo ra một `MATERIALIZED VIEW` bền vững trong schema.

CTE còn có dạng đệ quy (`WITH RECURSIVE`), dùng cho những bài toán như cây phân cấp, nhưng đó là một chủ đề khác; không cần hiểu CTE đệ quy để phân biệt ba khái niệm của bài này.

## 6. View: lưu định nghĩa truy vấn, thường không lưu các hàng kết quả

Một **view thông thường** là đối tượng có tên trong schema, được tạo từ một định nghĩa truy vấn. Nó cung cấp giao diện đọc có thể tái sử dụng qua nhiều câu SQL, thường hữu ích để tập trung một phép nối, phép tính hoặc danh sách cột.

```sql
CREATE VIEW paid_order_totals AS
SELECT
    o.order_id,
    o.customer_id,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id, o.customer_id;
```

Sau đó, một câu truy vấn khác có thể đọc:

```sql
SELECT
    c.full_name,
    v.order_id,
    v.total_amount
FROM paid_order_totals AS v
JOIN customers AS c
    ON c.customer_id = v.customer_id
ORDER BY v.order_id;
```

Trong PostgreSQL, **view thông thường lưu định nghĩa**; khi truy vấn view, hệ thống xét dữ liệu theo trạng thái nhìn thấy bởi câu truy vấn/giao dịch tại thời điểm thực thi. Nó không tự giữ một bảng đầy đủ các tổng tiền được cập nhật riêng sau mỗi thay đổi.

### View và derived table khác nhau ở đâu?

- **Derived table** là truy vấn con trong `FROM` của **một câu lệnh**; tên alias không tồn tại sau câu lệnh.
- **View** là đối tượng **được tạo và đặt tên trong schema**, có thể được gọi bởi nhiều câu lệnh cho đến khi bị xóa hoặc thay đổi.
- Cả hai đều biểu diễn dữ liệu **dẫn xuất bằng truy vấn**; chúng khác nhau ở **cách khai báo, phạm vi tên và khả năng tái sử dụng**.
- View không đồng nghĩa bảng cơ sở vì nó thường **không có tập hàng lưu trữ độc lập**. Tuy nhiên, tên view vẫn có trong danh mục đối tượng DBMS.
- Quyền truy cập qua view và ngữ nghĩa bảo mật phụ thuộc cấu hình/DBMS; không nên cho rằng chỉ tạo view là đã tự động che mọi dữ liệu nhạy cảm.

### Có thể cập nhật view không?

Không đúng khi phát biểu “mọi view đều chỉ đọc”. **Một số view đơn giản có thể cập nhật được**, ví dụ view chọn các cột từ một bảng theo những điều kiện nhất định; quy tắc cụ thể tùy DBMS.

Ngược lại, view `paid_order_totals` chứa `SUM`, `JOIN` và `GROUP BY`; trên PostgreSQL, nó **không tự động hỗ trợ cập nhật trực tiếp** như một bảng cơ sở thông thường. Một câu như:

```sql
-- Không phải thao tác cập nhật hợp lệ trực tiếp với
-- view tổng hợp này theo cơ chế tự động của PostgreSQL:
UPDATE paid_order_totals
SET total_amount = 999999
WHERE order_id = 101;
```

không làm phép tính tổng trở thành giá trị tùy ý có thể ghi ngược vào các dòng `order_items`. Nếu muốn sửa số lượng hoặc giá đã ghi của một dòng hàng, cần cập nhật **bảng cơ sở** theo transaction và quy tắc nghiệp vụ. Trong một số hệ có trigger/rule hỗ trợ, có thể tự định nghĩa thao tác ghi qua view, nhưng phải xử lý ngữ nghĩa một cách tường minh.

## 7. Materialized view: lưu lại kết quả đã tính ở một thời điểm

**Materialized view** khác view thường ở chỗ DBMS **lưu dữ liệu đã tính** của truy vấn. Điều này có thể giúp truy vấn tổng hợp nhanh hơn, nhưng phải quản lý việc làm mới dữ liệu và chi phí lưu trữ.

Trong PostgreSQL:

```sql
CREATE MATERIALIZED VIEW paid_order_totals_mv AS
SELECT
    o.order_id,
    o.customer_id,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id, o.customer_id
WITH DATA;
```

Ngay sau khi tạo với dữ liệu ví dụ, `paid_order_totals_mv` có kết quả tương ứng đơn 101 và 103.

```sql
SELECT order_id, customer_id, total_amount
FROM paid_order_totals_mv
ORDER BY order_id;
```

Nếu sau đó đơn 102 được chuyển trạng thái thành `paid` trong bảng cơ sở, một lần đọc **view thường** sẽ tính đến bản ghi mới theo snapshot của truy vấn. Nhưng `paid_order_totals_mv` trên PostgreSQL vẫn chứa **kết quả của lần làm mới gần nhất**, cho tới khi gọi:

```sql
REFRESH MATERIALIZED VIEW paid_order_totals_mv;
```

Sau khi refresh hoàn tất và nhìn thấy thay đổi đã commit, dữ liệu của materialized view có thể gồm đơn 102 với tổng 150.000. Cơ chế refresh, thời điểm cập nhật, cách quản lý khóa, sự cho phép truy vấn đồng thời và tính năng cập nhật gia tăng **khác nhau giữa các DBMS**; không nên giả định mọi materialized view tự đồng bộ ngay sau mỗi `INSERT`/`UPDATE`.

### Vậy materialized view có phải bảng cơ sở?

Materialized view **lưu các hàng vật lý**, nhưng vẫn là **một loại đối tượng riêng với ngữ nghĩa duy trì dữ liệu theo truy vấn**. Không nên đánh đồng nó với bảng cơ sở chỉ vì cả hai chiếm dung lượng lưu trữ. Tùy DBMS, materialized view có thể hỗ trợ chỉ mục và những lựa chọn refresh riêng.

Bảng cơ sở thông thường được thay đổi theo các thao tác dữ liệu trực tiếp và ràng buộc của nó; materialized view thường được cập nhật thông qua **cơ chế refresh/maintenance** được DBMS hỗ trợ. Muốn xem catalog hay chính sách cập nhật phải xét loại đối tượng thực tế.

## 8. `CREATE TABLE AS SELECT`: truy vấn tạo ra một bảng cơ sở mới

Một điểm dễ nhầm: *một bảng được tạo từ kết quả truy vấn có còn là bảng cơ sở không?* Có, nếu câu lệnh thực sự **tạo một đối tượng bảng lưu dữ liệu độc lập**.

Ví dụ PostgreSQL:

```sql
CREATE TABLE paid_order_snapshot AS
SELECT
    order_id,
    customer_id,
    total_amount
FROM paid_order_totals;
```

Sau lệnh này:

- `paid_order_snapshot` là **bảng được lưu và đặt tên** trong schema.
- Dữ liệu khởi tạo của nó có nguồn gốc từ **một kết quả `SELECT`**.
- Các lần cập nhật về sau lên `orders` hoặc `order_items` **không tự làm mới** `paid_order_snapshot`.
- Có thể `INSERT`/`UPDATE`/`DELETE` trên bảng mới nếu đáp ứng quyền và những ràng buộc được định nghĩa.
- `CREATE TABLE ... AS SELECT` trong PostgreSQL **không tự sao chép toàn bộ khóa, khóa ngoại, chỉ mục hay constraint của nguồn**. Khi dùng cho dữ liệu nghiệp vụ, phải chủ động kiểm tra và bổ sung.

Do đó, cần phân biệt **nguồn gốc dữ liệu** với **loại đối tượng được tạo ra**. Một lệnh `SELECT` tự nó không lưu thành bảng; `CREATE TABLE ... AS SELECT` là lệnh tạo bảng có lưu kết quả tại thời điểm thực thi.

### Bảng tạm (`TEMP TABLE`) cũng là đối tượng khác

Ví dụ:

```sql
CREATE TEMP TABLE paid_order_work AS
SELECT *
FROM paid_order_totals;

SELECT * FROM paid_order_work;
```

`paid_order_work` được lưu dưới dạng một **bảng tạm có tên** và có thể được truy vấn bởi những câu lệnh tiếp theo trong phạm vi phiên/giao dịch theo quy tắc DBMS. Nó **không giống derived table**, vì derived table chỉ có phạm vi của một câu truy vấn; cũng không giống CTE dù cả ba đều hay dùng cho dữ liệu trung gian.

**Lưu ý về môi trường thực hành:** những câu `CREATE VIEW`, `CREATE MATERIALIZED VIEW`, `CREATE TABLE AS` và `CREATE TEMP TABLE` ở trên đều tạo đối tượng có tên. Khi chạy lại toàn bộ bài trên cùng schema mà chưa xóa các đối tượng cũ, câu `CREATE` có thể báo đã tồn tại. Đây là hành vi bình thường, không liên quan tới bản chất derived table.

## 9. Bảng so sánh tổng hợp

| Đặc điểm | Bảng cơ sở | Bảng dẫn xuất trong `FROM` | Kết quả `SELECT` | View thường | Materialized view |
| --- | --- | --- | --- | --- | --- |
| **Ví dụ** | `orders` | `FROM (...) AS d` | Hàng trả về cho client | `paid_order_totals` | `paid_order_totals_mv` |
| **Có đối tượng tên trong schema?** | Có | Không; alias chỉ cục bộ | Không, trừ khi lệnh khác lưu lại | Có | Có |
| **Lưu dữ liệu riêng?** | Có, theo cơ chế DBMS | Không phải bảng bền vững; có thể có dữ liệu trung gian vật lý khi thực thi | Không phải bảng bền vững; client/engine có thể buffer | Thường chỉ lưu định nghĩa | Có, lưu kết quả đã tính |
| **Phạm vi tồn tại** | Theo vòng đời bảng; có ngoại lệ bảng tạm | Câu SQL chứa nó | Lần thực thi và vòng đời kết quả ở client | Đến khi thay đổi/xóa view | Đến khi thay đổi/xóa hoặc refresh theo cơ chế DBMS |
| **Cách thay đổi dữ liệu** | `INSERT`, `UPDATE`, `DELETE` có kiểm soát | Sửa nguồn rồi chạy lại truy vấn; không là mục tiêu ghi độc lập | Chạy truy vấn mới; sửa bản sao client không tự đổi DB | Qua nguồn; một số view đơn giản cập nhật được | Qua refresh/maintenance được hỗ trợ |
| **Độ mới của dữ liệu khi đọc** | Theo trạng thái transaction/snapshot được thấy | Được xác định trong lần thực thi truy vấn | Đúng với lần truy vấn đã tạo kết quả | Theo trạng thái nguồn mà truy vấn view nhìn thấy | Theo lần làm mới cuối, có thể cũ |
| **Khóa/ràng buộc** | Có thể khai báo PK, FK, `CHECK`… | Không tự tạo PK/FK riêng cho alias | Không mang ràng buộc bảng có thể thực thi | Tùy DBMS; không nên mặc định kế thừa mọi constraint | Tùy DBMS; không tương đương toàn bộ constraint của bảng cơ sở |
| **Mục đích chính** | Lưu và bảo vệ dữ liệu nghiệp vụ | Tổ chức truy vấn thành phép tính trung gian | Trả lời câu hỏi của ứng dụng | Tái sử dụng định nghĩa truy vấn | Lưu sẵn kết quả tốn kém để đọc nhanh hơn |

**Trục phân biệt quan trọng:** một đối tượng có **tên lưu trong schema** hay chỉ là **tập hàng của lần thực thi**; nó **có dữ liệu riêng** hay chỉ có **định nghĩa truy vấn**; và nó **được làm mới theo cơ chế nào**.

## 10. Kết quả SQL và quan hệ toán học có hoàn toàn giống nhau?

Trong **mô hình quan hệ lý thuyết**, quan hệ được hiểu như **tập hợp các bộ giá trị (tuples)**. Tập hợp không có bản ghi trùng hệt và không có thứ tự tự nhiên. SQL thực hành có vài khác biệt cần lưu ý:

1. `SELECT` thông thường có thể trả **hàng trùng nhau** (bag/multiset semantics).
2. SQL có giá trị **`NULL`**, tạo ra ngữ nghĩa logic ba giá trị trong nhiều phép so sánh.
3. Không được giả định **thứ tự hàng** nếu không có `ORDER BY` ở **truy vấn ngoài cùng đang trả kết quả**.
4. SQL có thêm các biểu thức tổng hợp, hàm cửa sổ, kiểu dữ liệu và cơ chế thực thi cụ thể.

### 10.1. Ví dụ về bản ghi trùng

Bảng `order_items` ở bộ dữ liệu mẫu chứa `product_id` là 10 ở hai đơn, 11 ở hai đơn. Câu truy vấn:

```sql
SELECT product_id
FROM order_items
ORDER BY product_id;
```

trả về bốn hàng:

```text
10
10
11
11
```

Nếu cần danh sách mã sản phẩm duy nhất:

```sql
SELECT DISTINCT product_id
FROM order_items
ORDER BY product_id;
```

kết quả chỉ còn 10 và 11. **`DISTINCT` áp dụng trên những cột/biểu thức đang được chọn**, chứ không phải luôn trên khóa chính của bảng nguồn.

### 10.2. Ví dụ về thứ tự

```sql
SELECT order_id
FROM orders;
```

Không có cam kết trả 101, 102, 103 theo đúng thứ tự đó. Dù chạy vài lần thấy giống nhau, một chỉ mục mới, kế hoạch thực thi mới hoặc số lượng dữ liệu thay đổi có thể làm thứ tự kết quả khác.

Muốn dùng “hai đơn mới nhất”, phải viết tiêu chí sắp xếp rõ ràng và bổ sung khóa để phá hòa nếu cần:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

Kết quả từ dữ liệu mẫu là đơn 103, rồi 102 vì cùng ngày 03/12 và được sắp theo `order_id DESC`. **`ORDER BY` đặt trong truy vấn con hoặc định nghĩa view không tự bảo đảm thứ tự cuối cùng của một câu `SELECT` bên ngoài**; hãy viết `ORDER BY` ở nơi trả kết quả cho client.

### 10.3. Ví dụ về `NULL`

Giả sử một bảng khác có cột `shipped_at` cho phép `NULL` khi đơn chưa giao. Cần dùng:

```sql
WHERE shipped_at IS NULL
```

thay cho `shipped_at = NULL`, vì phép so sánh thông thường với `NULL` cho kết quả `UNKNOWN` chứ không phải `TRUE`. Điều này áp dụng cả khi dữ liệu đến từ bảng cơ sở, derived table hay view.

Những khác biệt trên lý giải vì sao không nên đồng nhất hoàn toàn “quan hệ” của lý thuyết với “lưới kết quả” mà công cụ SQL hiển thị.

## 11. Tính cập nhật và transaction: các kết quả không sống cùng nhịp

Giả sử người dùng đang xem tổng các đơn đã thanh toán:

- **Bảng cơ sở `orders`** giữ trạng thái hiện hành của từng đơn theo transaction và quy tắc DBMS.
- **Derived table** được đánh giá như một phần của câu truy vấn mới; biểu thức của nó dựa vào những hàng nguồn mà câu truy vấn được phép nhìn.
- **View thường** cũng được truy vấn lại trên nguồn theo quy tắc nhìn dữ liệu của câu SQL/giao dịch, trừ những cơ chế cache/optimization cụ thể không thay đổi ngữ nghĩa quan sát đã được bảo đảm.
- **Materialized view** có thể phản ánh dữ liệu tại thời điểm refresh trước đó.
- **Result set đã trả cho ứng dụng** không tự đổi trên màn hình chỉ vì một transaction khác vừa commit; muốn xem trạng thái mới cần truy vấn lại hoặc có cơ chế cập nhật giao diện riêng.

Một ví dụ kiểm chứng an toàn với transaction: sau khi tạo view, có thể thực thi trong phiên PostgreSQL:

```sql
BEGIN;

UPDATE orders
SET status = 'paid'
WHERE order_id = 102;

-- Câu này, trong cùng transaction, nhìn thấy thay đổi mà chính nó đã ghi.
SELECT order_id, total_amount
FROM paid_order_totals
ORDER BY order_id;

ROLLBACK;
```

Trong thời gian transaction đang mở, truy vấn view từ **cùng transaction** sẽ có thêm đơn 102 / 150.000 (nếu các dòng hàng mẫu không bị thay đổi). Sau `ROLLBACK`, trạng thái `orders` trở lại `pending` với đơn 102. Truy vấn view bên ngoài transaction sau rollback lại trả hai đơn đã thanh toán ban đầu.

Thí nghiệm này **không chứng minh tất cả transaction khác nhìn thấy cập nhật chưa commit**. Những transaction khác bị chi phối bởi mức isolation, snapshot và ngữ nghĩa của DBMS.

### Khi nhiều người chạy truy vấn cùng lúc

Ở PostgreSQL với mức `READ COMMITTED`, hai câu `SELECT` riêng có thể nhìn thấy những snapshot khác nhau nếu giao dịch khác commit giữa hai lần đọc. Với mức cô lập mạnh hơn như `REPEATABLE READ`, cùng một transaction có những bảo đảm snapshot khác. Vì vậy, phát biểu “view luôn hiện trạng thái mới nhất” chỉ là cách nói tắt và cần giới hạn theo **ảnh chụp dữ liệu mà câu truy vấn được phép nhìn**.

Với materialized view, vấn đề **độ trễ refresh** tồn tại bên cạnh vấn đề transaction isolation. Khi thiết kế hệ thống đơn hàng, không nên dùng một báo cáo materialized chưa làm mới để quyết định còn hàng hay đã thanh toán tại thời điểm giao dịch.

## 12. Chỉ mục, tối ưu và chi phí thực thi

Một derived table hoặc view có thể trông như bảng vì ta viết `SELECT` từ nó, nhưng hiệu năng không tự động giống truy vấn trên một bảng lưu sẵn.

### 12.1. Truy vấn dẫn xuất thường tận dụng được chỉ mục bảng nguồn

Truy vấn tổng tiền theo đơn trong ví dụ truy cập `orders` và `order_items`. Khóa chính `orders(order_id)` và `order_items(order_id, product_id)` ở PostgreSQL được hỗ trợ bởi chỉ mục phù hợp cho việc kiểm tra khóa; chỉ mục khóa ghép của `order_items` có thể giúp truy cập dòng hàng theo tiền tố `order_id` tùy kế hoạch.

Một ví dụ để xem kế hoạch:

```sql
EXPLAIN
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id;
```

`EXPLAIN` hiển thị **kế hoạch dự kiến**; nó có thể gồm quét bảng, quét chỉ mục, hash join hoặc hash aggregate tùy số hàng và thống kê. Với bộ dữ liệu chỉ vài hàng, quét tuần tự có thể là lựa chọn tốt. Không nên thêm chỉ mục dựa trên một sơ đồ lý thuyết mà chưa đo truy vấn thực.

### 12.2. View không phải cache hiệu năng mặc định

Một view thường giúp tái sử dụng SQL nhưng **không tự đảm bảo tiết kiệm chi phí tính `SUM` hoặc `JOIN`**. Bộ tối ưu có thể biến đổi định nghĩa view và câu truy vấn bao ngoài để tìm kế hoạch phù hợp.

Materialized view giúp giảm công việc tính lại khi đọc nhưng tốn thêm **dung lượng và chi phí refresh**. Nếu số liệu cần mới theo từng transaction, chi phí duy trì hoặc độ trễ có thể khiến nó không phù hợp.

### 12.3. Dẫn xuất trong câu truy vấn không quyết định toàn bộ kế hoạch vật lý

DBMS có thể:

- Đẩy điều kiện lọc xuống gần bảng nguồn.
- Thay đổi thứ tự thực thi các phép nối theo ngữ nghĩa hợp lệ.
- Dùng bộ nhớ tạm hay tệp tạm để nhóm/sắp xếp khi cần.
- Chọn thực thi inline hoặc materialize một biểu thức trung gian dựa vào quy tắc/tùy chọn tối ưu.

Một bước “materialize” trong `EXPLAIN` là **chi tiết thực thi của một lần chạy**, không biến alias `d` thành bảng cơ sở có thể dùng trong câu SQL khác.

## 13. Nên dùng đối tượng nào cho từng nhu cầu?

| Nhu cầu | Lựa chọn khởi đầu | Lý do |
| --- | --- | --- |
| Lưu đơn hàng, khách hàng, dòng hàng và ràng buộc | **Bảng cơ sở** | Cần lưu dữ liệu nghiệp vụ, định nghĩa khóa, kiểm tra toàn vẹn và cập nhật qua transaction |
| Chia một câu `SELECT` thành hai bước logic ngắn | **Derived table trong `FROM`** | Dùng kết quả trung gian ngay trong một câu SQL mà không tạo đối tượng |
| Diễn đạt nhiều bước truy vấn phức tạp cho dễ đọc | **CTE** | Đặt tên các phần truy vấn; không cần bảng lưu độc lập |
| Nhiều API cần dùng lại cùng phép tính hoặc cách hiển thị cột | **View** | Có định nghĩa tái sử dụng và được quản lý trong schema |
| Báo cáo tổng hợp tốn kém, cho phép độ trễ làm mới | **Materialized view** hoặc hệ thống tổng hợp phù hợp | Lưu sẵn kết quả cho đọc nhanh, có chính sách refresh |
| Lưu ảnh chụp kết quả để đối soát/nghiên cứu tại một thời điểm | **`CREATE TABLE AS SELECT`**, bảng snapshot hoặc cơ chế lưu trữ được quản lý | Có bản dữ liệu độc lập, phải hiểu giới hạn ràng buộc và cập nhật |
| Biến đổi dữ liệu tạm qua nhiều câu SQL trong một phiên | **Temporary table** khi cần | Giữ hàng trung gian giữa các câu SQL, theo phạm vi vòng đời được DBMS cho phép |
| Chỉ gửi danh sách đơn đã thanh toán cho giao diện | **Kết quả `SELECT`** | Không cần lưu bảng mới; ứng dụng nhận các hàng cần thiết |

Khi chọn công cụ, nên hỏi: **cần lưu giữ hay chỉ tính tạm? cần tái sử dụng định nghĩa hay kết quả? dữ liệu mới tới mức nào? và ràng buộc/transaction đặt ở đâu?**

## 14. Những nhầm lẫn thường gặp

| Nhận định sai | Điều cần hiểu |
| --- | --- |
| “Hễ nhìn thấy lưới hàng/cột là một bảng cơ sở.” | Công cụ SQL trình bày result set giống bảng, nhưng nó không phải đối tượng lưu trữ trong schema. |
| “`FROM (SELECT ...) AS d` tạo bảng `d` trong cơ sở dữ liệu.” | `d` là alias trong phạm vi câu lệnh; DBMS có thể tối ưu mà không tạo bảng vật lý bền vững. |
| “CTE là bảng tạm.” | CTE là cấu trúc truy vấn có tên; temporary table là đối tượng bảng có vòng đời được DBMS quản lý. |
| “View và materialized view là một.” | View thường lưu định nghĩa; materialized view lưu kết quả của lần tính/refresh theo cơ chế cụ thể. |
| “Tạo view giúp mọi câu SQL nhanh hơn.” | View không phải bộ đệm vật lý mặc định; truy vấn vẫn cần thực thi trên dữ liệu nguồn. |
| “Bảng tạo bằng `CREATE TABLE AS SELECT` vẫn tự theo kịp nguồn.” | Bảng mới độc lập; muốn đồng bộ phải có logic hoặc quy trình cập nhật phù hợp. |
| “Bảng tạo từ truy vấn luôn kế thừa khóa ngoại/khóa chính.” | Với `CREATE TABLE AS` trong PostgreSQL, không tự sao chép đầy đủ các ràng buộc và chỉ mục từ nguồn. |
| “Không có `ORDER BY` nhưng kết quả luôn theo khóa chính.” | SQL không cam kết thứ tự nếu truy vấn trả kết quả không chỉ rõ `ORDER BY`. |
| “`SELECT` không thể có hàng trùng vì quan hệ là tập hợp.” | SQL mặc định có thể trả hàng trùng; `DISTINCT` loại trùng theo cột được chọn. |
| “Bất kỳ view nào cũng cập nhật được bằng `UPDATE`.” | Khả năng cập nhật phụ thuộc cấu trúc view và DBMS; view tổng hợp thường không tự cập nhật được. |
| “Một câu truy vấn lặp lại chắc chắn ra kết quả y hệt.” | Transaction khác có thể commit giữa hai lần đọc; cần hiểu snapshot/isolation, đồng thời quy tắc sắp xếp. |
| “Dùng materialized view để kiểm tra tồn kho thời gian thực là an toàn.” | Dữ liệu materialized có thể cũ; quyết định nghiệp vụ cần nguồn nhất quán phù hợp. |

## 15. Bài thực hành tự kiểm chứng

Dùng đúng bốn bảng và dữ liệu ở mục 2; thực hiện lần lượt, rồi giải thích **đối tượng nào đang được tạo** và **các hàng nào là kết quả truy vấn**.

**Bài 1 – Đọc bảng cơ sở.**

```sql
SELECT order_id, status
FROM orders
ORDER BY order_id;
```

Câu hỏi: `orders` có mấy hàng? Kết quả `SELECT` có trở thành bảng mới không? Nếu chỉ chọn `order_id` thì cột `status` của bảng cơ sở có bị xóa không?

**Bài 2 – Tạo derived table trong `FROM`.**

```sql
SELECT t.order_id, t.total_amount
FROM (
    SELECT order_id, SUM(quantity * unit_price) AS total_amount
    FROM order_items
    GROUP BY order_id
) AS t
WHERE t.total_amount > 100000
ORDER BY t.order_id;
```

Dự đoán kết quả rồi chạy. Câu hỏi: alias `t` còn dùng được trong một câu `SELECT` khác sau đó không?

**Bài 3 – Thay derived table bằng CTE.**

Viết lại bài 2 theo dạng `WITH order_totals AS (...) SELECT ...`. So sánh số hàng và giá trị với bài 2. Nếu kết quả khác nhau, hãy kiểm tra biểu thức điều kiện `> 100000`, không nhầm với `>= 100000`.

**Bài 4 – So sánh view và kết quả truy vấn.**

Tạo view `paid_order_totals` như mục 6. Chạy:

```sql
SELECT order_id, total_amount
FROM paid_order_totals
ORDER BY order_id;
```

View có tên trong schema không? Hai hàng trả về cho client có phải bảng `paid_order_totals` được lưu vật lý không?

**Bài 5 – Quan sát sự thay đổi theo transaction.**

Tạo `paid_order_totals_mv` như mục 7, rồi chạy:

```sql
BEGIN;

UPDATE orders
SET status = 'paid'
WHERE order_id = 102;

SELECT order_id, total_amount
FROM paid_order_totals
ORDER BY order_id;

SELECT order_id, total_amount
FROM paid_order_totals_mv
ORDER BY order_id;

ROLLBACK;
```

Dự đoán vì sao view thường nhìn thấy đơn 102 trong cùng transaction, trong khi materialized view vừa tạo trước đó chưa có đơn 102. Sau rollback, truy vấn lại view và kiểm tra trạng thái đơn 102.

**Bài 6 – Tự giải thích đối tượng.**

Điền vào bảng:

| Tên hoặc biểu thức | Loại đối tượng | Có tồn tại sau câu lệnh? | Dữ liệu đổi khi nguồn đổi? |
| --- | --- | --- | --- |
| `orders` | ? | ? | ? |
| `FROM (SELECT ...) AS t` | ? | ? | ? |
| `WITH order_totals AS (...)` | ? | ? | ? |
| `paid_order_totals` | ? | ? | ? |
| `paid_order_totals_mv` | ? | ? | ? |
| `paid_order_snapshot` | ? | ? | ? |
| Các hàng hiển thị của `SELECT` | ? | ? | ? |

### Đáp án gợi ý để tự đối chiếu

- Bài 1: `orders` có 3 hàng. Kết quả `SELECT` có 3 hàng nhưng không tạo bảng mới. Bỏ cột khỏi danh sách `SELECT` chỉ thay đổi cột trả về.
- Bài 2: tổng lớn hơn 100.000 thuộc đơn **101 = 250.000** và **102 = 150.000**; đơn 103 đúng bằng 100.000 nên không thỏa `>`. `t` không tồn tại sau câu SQL.
- Bài 3: CTE cùng điều kiện có kết quả giống bài 2; một CTE không tự lưu thành đối tượng trong schema.
- Bài 4: view là đối tượng có tên; trên PostgreSQL, view thường lưu định nghĩa truy vấn, còn hai hàng hiển thị là kết quả của lần đọc.
- Bài 5: view thường phản ánh bản ghi chưa commit của **chính transaction đang đọc**; materialized view chưa được refresh nên vẫn phản ánh lần tính trước. Rollback đưa `orders.status` của đơn 102 trở lại `pending`.
- Bài 6: bảng cơ sở có tên và lưu dữ liệu; derived table/CTE có tên cục bộ; view lưu định nghĩa; materialized view lưu kết quả tại lần refresh; bảng snapshot lưu độc lập; result set là đầu ra của một lần thực thi.

## 16. Những điều cần nhớ

1. **Bảng cơ sở** có lược đồ và hàng dữ liệu được DBMS quản lý. Khóa, kiểu dữ liệu, ràng buộc và transaction bảo vệ cách dữ liệu nghiệp vụ được lưu và thay đổi.
2. **Bảng dẫn xuất trong `FROM`** là cách dùng kết quả một truy vấn con như nguồn dữ liệu trung gian của một truy vấn lớn hơn. Alias của nó không trở thành đối tượng lưu trữ.
3. **Kết quả truy vấn** là những hàng và cột sinh ra khi thực thi `SELECT` và được trả cho client; bản thân việc xem kết quả không tạo bảng cơ sở.
4. **CTE** và **view** đều giúp tổ chức truy vấn, nhưng CTE nằm trong phạm vi câu lệnh, còn view được đặt tên trong schema và tái sử dụng.
5. **Materialized view** có dữ liệu đã tính cần được làm mới; **`CREATE TABLE AS SELECT`** tạo bảng có dữ liệu độc lập; **temporary table** là bảng có vòng đời hạn chế.
6. Kết quả được nhìn thấy phụ thuộc vào **câu SQL, transaction snapshot, nguồn dữ liệu và cơ chế refresh**. Kết quả SQL còn có thể chứa hàng trùng, `NULL` và không có thứ tự được bảo đảm nếu thiếu `ORDER BY`.

Khi gặp một tên hoặc lưới dữ liệu lạ, hãy hỏi: **đó là đối tượng lưu trong schema, biểu thức trung gian, hay đầu ra của một truy vấn?** Sau đó hỏi tiếp **nó lấy dữ liệu từ đâu, tồn tại bao lâu và ai chịu trách nhiệm làm mới hoặc cập nhật?** Trả lời được những câu ấy là nền tảng để thiết kế SQL đúng, tối ưu có căn cứ và tránh nhầm lẫn giữa dữ liệu lưu trữ với dữ liệu chỉ được tính ra khi đọc.
