# Thực thể yếu và sự phụ thuộc vào thực thể chủ

Trong một hệ thống bán hàng, mỗi **đơn hàng** có một mã riêng, chẳng hạn `order_id = 1001`. Nhưng một **dòng hàng** trong đơn có thể chỉ được đánh số `line_no = 1`, `2`, `3`. Dòng số 1 của đơn 1001 và dòng số 1 của đơn 1002 là hai bản ghi khác nhau. Chỉ nhìn vào `line_no`, ta không thể biết đang nói đến dòng hàng nào; phải biết **dòng đó thuộc đơn hàng nào**.

Đây là trường hợp điển hình của **thực thể yếu (weak entity)** trong mô hình thực thể–liên kết (**Entity–Relationship, ER**). Một thực thể yếu không có khóa định danh đầy đủ chỉ từ các thuộc tính của chính nó theo mô hình khái niệm đang xét. Nó được nhận diện nhờ khóa của một **thực thể chủ** và một **khóa bộ phận** của bản thân.

Bài thuộc chương **Mô hình thực thể** trong module **DATABASE_FUNDAMENTALS**. Người học sẽ kết nối mô hình ER với bảng quan hệ, khóa chính và khóa ngoại, ràng buộc toàn vẹn, chuẩn hóa và giao dịch SQL khi triển khai thực thể yếu.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt **thực thể mạnh**, **thực thể yếu**, **thực thể chủ** và **quan hệ định danh**.
2. Giải thích vì sao **khóa bộ phận (partial key)** không đủ duy nhất trên toàn bộ tập thực thể.
3. Đọc và vẽ mô hình ER thể hiện sự phụ thuộc định danh và sự tham gia bắt buộc của thực thể yếu.
4. Chuyển một mô hình ER có thực thể yếu thành bảng SQL với **khóa chính ghép** và **khóa ngoại** phù hợp.
5. Lựa chọn xử lý xóa, cập nhật, sinh khóa và truy cập đồng thời theo quy tắc nghiệp vụ.
6. Tránh nhầm lẫn giữa **thực thể yếu**, bảng có khóa ngoại và bảng liên kết nhiều–nhiều.

## 2. Khái niệm nền tảng

### 2.1. Thực thể mạnh và thực thể chủ

**Thực thể mạnh (strong entity)** là loại thực thể có thể được định danh bằng một khóa của chính nó, không cần ghép khóa của một thực thể khác vào khóa định danh. Ví dụ, trong mô hình bán hàng:

- `ORDER` có khóa `order_id`, chẳng hạn `1001`.
- `PRODUCT` có khóa `product_id`, chẳng hạn `501`.

Khi một thực thể cung cấp thành phần khóa để định danh thực thể yếu, nó là **thực thể chủ (owner entity)** trong quan hệ đó. Thực thể chủ không nhất thiết phải là thực thể mạnh trong mọi mô hình phức tạp; một thực thể yếu có thể làm chủ của một thực thể yếu cấp sâu hơn.

### 2.2. Thực thể yếu

**Thực thể yếu (weak entity)** có **định danh phụ thuộc** vào thực thể chủ: tập thuộc tính dùng để nhận diện nó chỉ trở thành duy nhất khi kết hợp với khóa của chủ.

Ví dụ một đơn hàng có các dòng:

| order_id | line_no | product_id | quantity |
|---:|---:|---:|---:|
| 1001 | 1 | 501 | 2 |
| 1001 | 2 | 502 | 1 |
| 1002 | 1 | 503 | 3 |

Trong bảng này, `line_no = 1` xuất hiện hai lần. Cặp `(order_id, line_no)` mới phân biệt được từng dòng.

Với quy tắc “mỗi đơn có nhiều dòng, nhưng số dòng không lặp **trong cùng một đơn**”:

- `ORDER` là **thực thể chủ**.
- `ORDER_LINE` là **thực thể yếu**.
- `line_no` là **khóa bộ phận** của `ORDER_LINE`.
- `(order_id, line_no)` là **khóa định danh đầy đủ** của dòng hàng.

### 2.3. Khóa bộ phận không phải khóa chính độc lập

**Khóa bộ phận (partial key, discriminator)** là thuộc tính hoặc nhóm thuộc tính phân biệt các thực thể yếu **thuộc cùng một chủ**. Nó không nhất thiết duy nhất trên toàn hệ thống.

Trong ví dụ, `line_no` có thể lặp giữa các đơn hàng. Chỉ tổ hợp `(order_id, line_no)` phải duy nhất.

Một khóa bộ phận có thể gồm **nhiều thuộc tính**, ví dụ `(section_code, seat_no)` trong một sơ đồ chỗ ngồi phụ thuộc vào rạp chiếu. Khi đó khóa định danh đầy đủ bao gồm **khóa chủ cộng toàn bộ các thuộc tính của khóa bộ phận**.

### 2.4. Quan hệ định danh và tham gia toàn phần

**Quan hệ định danh (identifying relationship)** nối thực thể yếu với chủ sở hữu mà nó cần để được định danh. Theo mô hình ER kinh điển:

- Mỗi thể hiện của thực thể yếu phải có **một thực thể chủ tương ứng**.
- Sự tham gia của thực thể yếu vào quan hệ định danh là **toàn phần (total participation)**: không có dòng hàng không thuộc đơn nào.
- Một thực thể chủ thường có thể sở hữu **nhiều** thực thể yếu, và tùy nghiệp vụ cũng có thể **không có** thực thể yếu nào tại một thời điểm.

Cụm “toàn phần” nói về **phía thực thể yếu**. Nó **không tự có nghĩa** rằng mọi đơn hàng đều bắt buộc có ít nhất một dòng hàng.

## 3. Nhận diện thực thể yếu trên sơ đồ ER

Theo ký pháp **Chen**, thực thể yếu thường được vẽ bằng **hình chữ nhật kép**, quan hệ định danh bằng **hình thoi kép**, và khóa bộ phận bằng **gạch dưới nét đứt**. Đường nối kép từ thực thể yếu tới quan hệ định danh thể hiện tham gia toàn phần.

Khi dùng ký pháp **Crow's Foot** hoặc các công cụ ERD khác, hình dạng và nét nối có thể không giống Chen. Điều cần bảo toàn là **ý nghĩa**: quan hệ nào cấp thành phần định danh, khóa gồm những thuộc tính nào và phía nào bắt buộc tham gia.

Ví dụ sơ đồ quan hệ mô tả dưới đây dùng Mermaid:

```mermaid
erDiagram
    ORDER ||--o{ ORDER_LINE : "định danh và sở hữu"
    PRODUCT ||--o{ ORDER_LINE : "được tham chiếu"
    ORDER {
        bigint order_id PK
        date ordered_on
        varchar status
    }
    ORDER_LINE {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
    PRODUCT {
        bigint product_id PK
        varchar product_name
    }
```

Sơ đồ này thể hiện:

- **Một dòng hàng thuộc đúng một đơn hàng**.
- **Một đơn hàng có thể có từ không đến nhiều dòng hàng** trong giai đoạn tạo nháp.
- `order_id` trong `ORDER_LINE` vừa là thành phần **khóa chính** vừa là **khóa ngoại** tới `ORDER`.
- `PRODUCT` được tham chiếu để biết sản phẩm trong dòng hàng; nó **không tham gia khóa định danh của dòng** trong thiết kế này.

Mermaid ERD không mô tả trọn bộ ký pháp Chen dành cho thực thể yếu. Vì vậy, cần đọc cả **khóa ghép**, **ràng buộc sở hữu** và nhãn “định danh và sở hữu” để hiểu mô hình khái niệm.

### Minh họa bằng hai đơn hàng

```text
ORDER 1001
 ├── ORDER_LINE (1001, 1) -> sản phẩm 501
 └── ORDER_LINE (1001, 2) -> sản phẩm 502

ORDER 1002
 └── ORDER_LINE (1002, 1) -> sản phẩm 503
```

Số dòng `1` xuất hiện dưới hai đơn hàng nhưng hai dòng vẫn khác nhau nhờ `order_id`.

## 4. Sự phụ thuộc định danh và sự phụ thuộc tồn tại

Hai ý này gần nhau nhưng cần phân biệt.

**Phụ thuộc định danh (identification dependency)** nghĩa là một thể hiện được nhận diện thông qua khóa của thực thể khác. Ví dụ, tên gọi “dòng số 2” chỉ có nghĩa đầy đủ khi biết **đơn hàng nào**.

**Phụ thuộc tồn tại (existence dependency)** nghĩa là về mặt nghiệp vụ, thể hiện không được tồn tại độc lập với chủ. Ví dụ, một dòng hàng không thể tồn tại nếu đơn hàng chứa nó không còn hợp lệ trong mô hình lưu trữ.

Trong mô hình ER yếu điển hình, cả hai cùng xuất hiện. Tuy nhiên:

- Một thực thể có thể **phụ thuộc tồn tại** mà vẫn có **định danh riêng**. Ví dụ, `INVOICE` có `invoice_id` duy nhất toàn hệ thống, đồng thời bắt buộc tham chiếu `CUSTOMER`; điều đó chưa đủ để gọi `INVOICE` là thực thể yếu theo nghĩa định danh.
- Một quan hệ **bắt buộc** hoặc một khóa ngoại `NOT NULL` **không tự động** biến bảng con thành thực thể yếu.
- **`ON DELETE CASCADE`** diễn đạt một chính sách xóa trong SQL; riêng việc có cascade cũng **không chứng minh** thực thể là yếu.

Do đó, để nhận diện thực thể yếu, hãy hỏi đồng thời: **bản ghi này là gì, nó được định danh bằng gì, và quan hệ với chủ mang ý nghĩa gì?**

## 5. Chuyển thực thể yếu từ ER sang mô hình quan hệ

Quy tắc ánh xạ điển hình cho thực thể yếu có **một chủ**:

1. Tạo bảng cho thực thể chủ với khóa chính riêng.
2. Tạo bảng cho thực thể yếu, chứa các thuộc tính của nó.
3. Sao chép **các cột khóa chính của chủ** sang bảng yếu để làm **khóa ngoại**.
4. Kết hợp khóa chủ với **khóa bộ phận** để tạo **khóa chính ghép** ở bảng yếu.
5. Đặt các thành phần định danh là **không NULL**; cân nhắc chính sách xóa/cập nhật theo vòng đời nghiệp vụ.

| Thành phần trong mô hình ER | Thành phần khi triển khai SQL |
|---|---|
| Chủ `ORDER` có `order_id` | `orders(order_id PRIMARY KEY)` |
| Thực thể yếu `ORDER_LINE` | Bảng `order_lines` |
| Quan hệ định danh | `order_lines.order_id` tham chiếu `orders.order_id` |
| Khóa bộ phận `line_no` | Cột `order_lines.line_no` |
| Khóa đầy đủ của thực thể yếu | `PRIMARY KEY (order_id, line_no)` |
| Sự tham gia bắt buộc của dòng hàng | `order_id` nằm trong PK nên không được `NULL`; FK phải hợp lệ |
| Xử lý khi xóa chủ | Chọn `CASCADE`, `RESTRICT` hoặc cơ chế vòng đời khác theo nghiệp vụ |

**Nếu khóa chính của chủ đã là khóa ghép**, các thành phần khóa đó thường cũng phải tham gia khóa định danh đầy đủ của thực thể yếu. Không được tự bỏ một thành phần chỉ vì tên có vẻ dư thừa.

## 6. Thực hành SQL: đơn hàng và các dòng hàng

Các ví dụ tiếp theo dùng **PostgreSQL**. Để chạy tuần tự, hãy bắt đầu trong một cơ sở dữ liệu thực hành chưa có các bảng tên `orders`, `products` và `order_lines`. Cú pháp và thông báo lỗi có thể khác ở MySQL, SQL Server, SQLite hoặc Oracle.

### Bước 1: Tạo bảng chủ, danh mục sản phẩm và bảng yếu

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT',
    CONSTRAINT orders_status_allowed
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED'))
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,

    CONSTRAINT order_lines_pk
        PRIMARY KEY (order_id, line_no),

    CONSTRAINT order_lines_order_fk
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE CASCADE,

    CONSTRAINT order_lines_product_fk
        FOREIGN KEY (product_id)
        REFERENCES products(product_id)
        ON DELETE RESTRICT,

    CONSTRAINT order_lines_line_no_positive
        CHECK (line_no > 0),

    CONSTRAINT order_lines_quantity_positive
        CHECK (quantity > 0),

    CONSTRAINT order_lines_price_nonnegative
        CHECK (unit_price >= 0)
);
```

Ở đây, `order_lines` **không có một cột đơn lẻ được khai báo làm khóa chính**. Cặp `(order_id, line_no)` là định danh đầy đủ.

Ràng buộc có những vai trò khác nhau:

| Ràng buộc | Bảo đảm |
|---|---|
| `PRIMARY KEY (order_id, line_no)` | Trong cùng một đơn, không có hai dòng trùng số; các thành phần không `NULL` |
| `FOREIGN KEY (order_id)` | Dòng chỉ tham chiếu tới đơn hàng có thật |
| `ON DELETE CASCADE` tại FK của đơn | Xóa vật lý đơn hàng sẽ xóa vật lý các dòng thuộc đơn trong ví dụ này |
| `FOREIGN KEY (product_id)` | Sản phẩm được tham chiếu phải có trong danh mục |
| `ON DELETE RESTRICT` tại FK sản phẩm | Ngăn xóa sản phẩm đang được dòng hàng tham chiếu |
| Các `CHECK` | Số dòng và số lượng dương; đơn giá không âm |

**Lưu ý:** `unit_price` ở `order_lines` là **đơn giá tại thời điểm lập dòng hàng**, có thể khác giá hiện tại của sản phẩm. Lưu đơn giá tại dòng để bảo toàn thông tin giao dịch là một lựa chọn nghiệp vụ có chủ đích.

### Bước 2: Chèn dữ liệu theo đúng thứ tự phụ thuộc

```sql
INSERT INTO orders (order_id, ordered_on, status)
VALUES
    (1001, DATE '2026-12-01', 'DRAFT'),
    (1002, DATE '2026-12-02', 'DRAFT');

INSERT INTO products (product_id, product_name)
VALUES
    (501, 'Bàn phím'),
    (502, 'Chuột'),
    (503, 'Màn hình');

INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 501, 2, 450000),
    (1001, 2, 502, 1, 200000),
    (1002, 1, 503, 1, 2500000);
```

Hai dòng `(1001, 1)` và `(1002, 1)` đều hợp lệ vì thuộc **hai chủ khác nhau**. Nếu chỉ có `line_no` mà thiếu `order_id`, không thể chỉ ra dòng nào cần cập nhật.

### Bước 3: Truy vấn một thực thể yếu bằng khóa đầy đủ

```sql
SELECT
    order_id, line_no, product_id, quantity, unit_price
FROM order_lines
WHERE order_id = 1001
  AND line_no = 1;
```

Kết quả là đúng một hàng:

| order_id | line_no | product_id | quantity | unit_price |
|---:|---:|---:|---:|---:|
| 1001 | 1 | 501 | 2 | 450000.00 |

Trong khi đó:

```sql
SELECT order_id, line_no, product_id
FROM order_lines
WHERE line_no = 1
ORDER BY order_id;
```

sẽ trả **hai hàng**, vì `line_no` chỉ là khóa bộ phận.

### Bước 4: Kết hợp với chủ và danh mục sản phẩm

```sql
SELECT
    o.order_id,
    o.ordered_on,
    l.line_no,
    p.product_name,
    l.quantity,
    l.unit_price,
    l.quantity * l.unit_price AS line_total
FROM orders AS o
JOIN order_lines AS l
    ON l.order_id = o.order_id
JOIN products AS p
    ON p.product_id = l.product_id
WHERE o.order_id = 1001
ORDER BY l.line_no;
```

Kết quả:

| order_id | line_no | product_name | quantity | unit_price | line_total |
|---:|---:|---|---:|---:|---:|
| 1001 | 1 | Bàn phím | 2 | 450000.00 | 900000.00 |
| 1001 | 2 | Chuột | 1 | 200000.00 | 200000.00 |

Khóa ngoại đến `PRODUCT` phục vụ **liên kết tham chiếu**; nó không phải thành phần bắt buộc của khóa định danh dòng hàng. Một dòng có thể được sửa thành sản phẩm khác mà vẫn là **dòng số 1 của đơn 1001**, nếu quy tắc nghiệp vụ cho phép.

### Bước 5: Thử lỗi trùng định danh

Chạy riêng lệnh sau sau khi đã nạp dữ liệu:

```sql
-- Thất bại: dòng số 1 của đơn 1001 đã tồn tại.
INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (1001, 1, 503, 1, 2500000);
```

RDBMS sẽ từ chối do vi phạm `order_lines_pk`. Thay đổi `product_id` không giúp một **cặp định danh bị trùng** trở nên hợp lệ.

### Bước 6: Thử lỗi thiếu thực thể chủ

```sql
-- Thất bại: không có đơn hàng 9999.
INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (9999, 1, 501, 1, 450000);
```

Giá trị `(9999, 1)` chưa trùng khóa chính, nhưng vẫn **không hợp lệ** vì `order_id = 9999` không tồn tại ở bảng `orders`. Đây là vai trò của **khóa ngoại**, khác với vai trò kiểm tra duy nhất của khóa chính.

### Bước 7: Minh họa phụ thuộc vòng đời

Với `ON DELETE CASCADE` trong lược đồ ở bước 1, xóa đơn hàng sẽ xóa các dòng thuộc đơn đó. Có thể thử trong một giao dịch rồi khôi phục:

```sql
BEGIN;

DELETE FROM orders
WHERE order_id = 1001;

-- Không còn dòng thuộc đơn 1001 trong giao dịch hiện tại.
SELECT order_id, line_no
FROM order_lines
WHERE order_id = 1001;

-- Khôi phục cả đơn và các dòng đã xóa ở trên.
ROLLBACK;
```

Sau `ROLLBACK`, dữ liệu mẫu trở lại trạng thái trước khi thử. Không nên mặc định sử dụng `CASCADE` trong hệ thống sản xuất: với đơn đã thanh toán hoặc hồ sơ phục vụ kiểm toán, nghiệp vụ thường yêu cầu **giữ lịch sử**, **hủy logic** hoặc **cấm xóa vật lý**.

Các câu lệnh minh họa lỗi ở bước 5 và 6 cần chạy **riêng**. Trong PostgreSQL, nếu một lệnh lỗi bên trong giao dịch tường minh, giao dịch có thể rơi vào trạng thái lỗi và cần `ROLLBACK` trước khi tiếp tục.

## 7. Mỗi thực thể yếu phải có chủ, nhưng không phải mỗi chủ đều phải có con

Đây là điểm rất dễ nhầm khi đọc sơ đồ ER.

### Ràng buộc ở phía thực thể yếu

Vì dòng hàng cần đơn hàng để tồn tại và định danh, mỗi hàng `order_lines` phải có một `order_id` hợp lệ:

```sql
order_id BIGINT NOT NULL
    REFERENCES orders(order_id)
```

Trong định nghĩa bảng thực hành, `order_id` nằm trong `PRIMARY KEY` nên vốn đã không được `NULL`. Ràng buộc `FOREIGN KEY` bảo đảm giá trị này có đơn hàng tương ứng.

**Kết quả:** không thể có dòng hàng “mồ côi” khi ràng buộc được thực thi bình thường.

### Ràng buộc ở phía thực thể chủ

Một đơn hàng **đang soạn** có thể chưa có dòng nào. Do đó `ORDER ||--o{ ORDER_LINE` phù hợp cho ví dụ: mỗi dòng thuộc một đơn, mỗi đơn có **0 đến nhiều** dòng.

Nếu quy tắc mới là “chỉ đơn ở trạng thái `PAID` mới bắt buộc có ít nhất một dòng”, chỉ dùng `FOREIGN KEY` ở bảng dòng hàng **chưa đủ**. Quy tắc này cần kiểm tra **sự tồn tại của ít nhất một hàng ở bảng con** và phối hợp trong giao dịch chuyển trạng thái đơn, hoặc dùng cơ chế khác phù hợp. `CHECK` trên mỗi hàng của `orders` thông thường cũng không thể trực tiếp đếm các dòng ở bảng khác.

### Phân biệt với quan hệ một–một

Một **hồ sơ chi tiết** có thể có khóa chính `profile_id` riêng nhưng bắt buộc thuộc một người dùng thông qua `user_id NOT NULL`. Quan hệ một–một hoặc một–nhiều **không quyết định** một thực thể có yếu hay không. Điều quyết định là **cách xác lập định danh trong mô hình khái niệm**.

## 8. Quan hệ định danh khác quan hệ tham chiếu thông thường

Xét hai quan hệ cùng xuất hiện trong mô hình bán hàng:

| Quan hệ | Khóa ở bảng con | Ý nghĩa |
|---|---|---|
| `ORDER` — `ORDER_LINE` | `order_lines.order_id` nằm trong **PK (order_id, line_no)** | Quan hệ **định danh**: khóa chủ góp phần định danh dòng |
| `PRODUCT` — `ORDER_LINE` | `order_lines.product_id` là FK nhưng **không thuộc PK** | Quan hệ **tham chiếu**: dòng ghi sản phẩm đang bán |

Nếu thêm `product_id` vào khóa chính dòng hàng như `PRIMARY KEY (order_id, product_id)`, ta đã **đổi quy tắc nghiệp vụ**: một đơn không thể có hai dòng khác nhau của cùng sản phẩm. Quy tắc ấy có thể hợp lý với một thiết kế khác, nhưng không phải hệ quả tất yếu của việc dòng hàng tham chiếu sản phẩm.

Một khóa ngoại có thể:

- Không thuộc khóa chính: quan hệ tham chiếu thông thường.
- Là **một phần của khóa chính**: thường gặp trong triển khai quan hệ định danh.
- Chính là **toàn bộ khóa chính**: có thể gặp ở thực thể mở rộng một–một, nhưng cần xem mô hình để biết có thực sự là quan hệ định danh hay không.

**Không dùng mỗi sự có mặt của FOREIGN KEY để suy ra loại thực thể.** Hãy phân tích ý nghĩa định danh trước rồi mới thiết kế SQL.

## 9. Lựa chọn chính sách xóa và cập nhật chủ

Thực thể yếu thường phụ thuộc vòng đời vào chủ, nhưng **quyết định xóa dữ liệu** phải dựa trên yêu cầu lưu trữ và kiểm toán.

| Cơ chế | Hành vi khái quát | Phù hợp khi |
|---|---|---|
| `ON DELETE CASCADE` | Xóa chủ sẽ xóa các hàng con đang tham chiếu | Dữ liệu con là thành phần có thể hủy cùng chủ, chẳng hạn giỏ hàng nháp |
| `ON DELETE RESTRICT` / `NO ACTION` | Ngăn xóa chủ khi còn hàng tham chiếu, tùy quy tắc và thời điểm kiểm tra của hệ quản trị | Cần bảo vệ hồ sơ con, tránh xóa dây chuyền |
| Xóa logic (*soft delete*) | Gắn trạng thái đã hủy/đã xóa mà vẫn giữ dữ liệu | Cần lịch sử giao dịch, kiểm toán hoặc khả năng khôi phục |
| Lưu trữ tách biệt (*archive*) | Di chuyển hoặc lưu bản lịch sử theo chính sách | Dữ liệu lâu năm và quy định lưu trữ cụ thể |

Không nên coi `ON DELETE CASCADE` là **bắt buộc** đối với mọi thực thể yếu. Đây là lựa chọn khi **chuyển mô hình khái niệm sang hành vi vận hành**.

Nếu thay đổi giá trị khóa của chủ, bảng con tham chiếu khóa ấy cũng phải được xử lý đúng, chẳng hạn bằng chính sách `ON UPDATE` phù hợp hoặc bằng cách giữ khóa chủ **ổn định**. Trong nhiều mô hình, mã chủ nên là giá trị ít hoặc không thay đổi.

## 10. Có thể dùng khóa thay thế cho thực thể yếu không?

Có. Trong **mô hình ER khái niệm**, `ORDER_LINE` vẫn được xem là thực thể yếu nếu định danh mang nghĩa nghiệp vụ là **“dòng số N của đơn hàng X”**. Khi triển khai SQL, nhóm phát triển có thể thêm một **mã định danh thay thế (surrogate key)** như `order_line_id` để đơn giản hóa việc tham chiếu.

Ví dụ thiết kế thay thế, sử dụng tên bảng khác để không xung đột với `order_lines` trong phần thực hành:

```sql
CREATE TABLE order_lines_with_id (
    order_line_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),

    CONSTRAINT order_lines_with_id_business_key
        UNIQUE (order_id, line_no),

    CONSTRAINT order_lines_with_id_line_no_positive
        CHECK (line_no > 0)
);
```

Trong thiết kế này:

- `order_line_id` là **khóa chính đơn** ở mức triển khai.
- `(order_id, line_no)` vẫn phải **duy nhất** theo nghiệp vụ.
- `order_id` vẫn phải tham chiếu đến một đơn hàng tồn tại.
- Nếu bỏ `UNIQUE (order_id, line_no)`, hai hàng có ID khác nhau nhưng cùng biểu thị “dòng số 1 của đơn 1001” có thể lọt vào cơ sở dữ liệu.

Hai cách đều hợp lý trong những hoàn cảnh khác nhau:

| Tiêu chí | Khóa chính ghép `(order_id, line_no)` | Khóa chính thay thế `order_line_id` + `UNIQUE` |
|---|---|---|
| Diễn đạt định danh nghiệp vụ trực tiếp | Rõ ràng ngay trong PK | Quy tắc nghiệp vụ nằm ở `UNIQUE` |
| Tham chiếu dòng từ bảng khác | Thường cần hai cột FK | Có thể chỉ cần một cột FK |
| Thay đổi số dòng | Ảnh hưởng các tham chiếu tới PK | ID ổn định hơn; vẫn phải bảo vệ `UNIQUE` |
| Số cột trong khóa/chỉ mục | Nhiều thành phần | PK đơn, thêm ràng buộc duy nhất |
| Tính phụ thuộc vào đơn | Thể hiện rõ ở PK và FK | Vẫn được giữ qua FK, `NOT NULL`, `UNIQUE` và quy tắc vòng đời |

**Không đồng nhất một khóa chính tự sinh với tính độc lập của thực thể trong nghiệp vụ.** Mô hình khái niệm và lựa chọn khóa vật lý có thể khác nhau, miễn là các quy tắc cần thiết vẫn được thực thi.

## 11. Thực thể yếu nhiều cấp và nhiều thực thể liên quan

### 11.1. Phụ thuộc định danh qua nhiều cấp

Ví dụ hệ thống quản lý nhà hát:

- `BUILDING` được nhận diện bằng `building_id`.
- `ROOM` được nhận diện bằng `(building_id, room_no)`.
- `SEAT` được nhận diện bằng `(building_id, room_no, seat_no)`.

`ROOM` là thực thể yếu so với `BUILDING`; `SEAT` có thể là thực thể yếu so với `ROOM`. Định danh của ghế kế thừa các thành phần định danh của phòng.

```mermaid
erDiagram
    BUILDING ||--o{ ROOM : "sở hữu phòng"
    ROOM ||--o{ SEAT : "sở hữu ghế"
    BUILDING {
        bigint building_id PK
    }
    ROOM {
        bigint building_id PK, FK
        int room_no PK
    }
    SEAT {
        bigint building_id PK, FK
        int room_no PK, FK
        int seat_no PK
    }
```

Ví dụ SQL minh họa:

```sql
CREATE TABLE buildings (
    building_id BIGINT PRIMARY KEY
);

CREATE TABLE rooms (
    building_id BIGINT NOT NULL REFERENCES buildings(building_id),
    room_no INTEGER NOT NULL CHECK (room_no > 0),
    PRIMARY KEY (building_id, room_no)
);

CREATE TABLE seats (
    building_id BIGINT NOT NULL,
    room_no INTEGER NOT NULL,
    seat_no INTEGER NOT NULL CHECK (seat_no > 0),
    PRIMARY KEY (building_id, room_no, seat_no),
    FOREIGN KEY (building_id, room_no)
        REFERENCES rooms(building_id, room_no)
);
```

Khóa ngoại ghép ở bảng `seats` bảo đảm ghế thuộc **đúng cặp tòa nhà – phòng**. Chỉ tham chiếu `room_no` là không đủ vì nhiều tòa nhà có thể cùng có phòng số 1.

### 11.2. Bảng liên kết nhiều–nhiều có phải luôn là thực thể yếu?

Ví dụ `ENROLLMENT(student_id, course_id, enrolled_on)` mô tả sinh viên đăng ký môn học. Hai khóa ngoại có thể cùng tạo **khóa chính ghép** `(student_id, course_id)`.

Tuy nhiên, đây trước hết là **thực thể liên kết (associative entity)** hoặc bảng biểu diễn quan hệ nhiều–nhiều. Có xem nó là thực thể yếu theo một quan hệ định danh trong mô hình khái niệm hay không còn phụ thuộc **ký pháp, cách xác định chủ và ý nghĩa nghiệp vụ**. Không có quy tắc rằng mọi bảng có khóa chính ghép từ các khóa ngoại đều đương nhiên là thực thể yếu ở mọi phương pháp ER.

Nếu nghiệp vụ cho phép học lại cùng môn ở nhiều học kỳ, `(student_id, course_id)` không còn đủ định danh; có thể cần thêm `term_id` hoặc mã lượt đăng ký. Đây là bằng chứng cho thấy **khóa phải được lựa chọn từ quy tắc nghiệp vụ**, không chỉ từ cách kết nối các bảng.

## 12. Chuẩn hóa và ràng buộc toàn vẹn quanh thực thể yếu

Thiết kế tách `ORDER` và `ORDER_LINE` giúp phân biệt dữ liệu ở hai mức:

- Thông tin **thuộc đơn hàng**: `ordered_on`, trạng thái, khách hàng, địa chỉ giao hàng theo thời điểm đặt.
- Thông tin **thuộc một dòng hàng**: `line_no`, sản phẩm, số lượng, đơn giá ở dòng.

Nếu lặp `ordered_on` và trạng thái đơn trong **mọi dòng**, việc cập nhật trạng thái có thể phải sửa nhiều hàng và gây bất nhất nếu sửa thiếu. Việc tách bảng giúp giảm lặp không cần thiết, phù hợp với nguyên tắc **chuẩn hóa** khi các phụ thuộc hàm ủng hộ thiết kế ấy.

Trong thiết kế `order_lines` ở phần 6, theo quy tắc đã chọn:

```text
(order_id, line_no) -> product_id, quantity, unit_price
order_id           -> ordered_on, status
product_id         -> product_name
```

Các mũi tên biểu thị **phụ thuộc hàm** theo ý nghĩa mô hình. Chúng giải thích vì sao `ordered_on` thuộc bảng đơn và `product_name` thuộc bảng danh mục sản phẩm. `unit_price` trong dòng hàng có thể là giá giao dịch lịch sử nên không nhất thiết phụ thuộc vào giá hiện tại của sản phẩm.

**Khóa ngoại** kiểm tra tồn tại của chủ và sản phẩm; **khóa chính** kiểm tra định danh duy nhất; **CHECK** kiểm tra các điều kiện từng hàng như số lượng dương. Mỗi ràng buộc có vai trò riêng và nên được kết hợp đúng chỗ.

### Một giới hạn quan trọng của ràng buộc bảng

Nếu yêu cầu **tổng tiền đơn** bằng tổng `SUM(quantity * unit_price)` của mọi dòng, đây là quy tắc liên quan **nhiều hàng**. Không nên giả định `CHECK` ở một hàng đơn có thể tự kiểm tra tổng hợp từ bảng con. Cần thiết kế giao dịch, tính toán khi truy vấn, trigger phù hợp hoặc cơ chế khác để bảo đảm số tổng và dữ liệu dòng không lệch nhau.

## 13. Sinh khóa bộ phận và xử lý truy cập đồng thời

Trong thực tế, ứng dụng cần tạo `line_no` cho dòng mới. Một ý tưởng phổ biến là:

```sql
-- Chỉ minh họa cách tính dễ gặp lỗi đồng thời.
SELECT COALESCE(MAX(line_no), 0) + 1
FROM order_lines
WHERE order_id = 1001;
```

Sau đó ứng dụng dùng số trả về để `INSERT`. Nếu **hai giao dịch** cùng đọc giá trị lớn nhất trước khi bên nào ghi, cả hai có thể chọn cùng số dòng. Một giao dịch sẽ thất bại do `PRIMARY KEY (order_id, line_no)`; nếu ứng dụng không xử lý lỗi, thao tác thêm dòng sẽ thất bại ngoài mong đợi.

Những hướng xử lý thường dùng:

1. **Chấp nhận xung đột và thử lại có kiểm soát:** giữ `PRIMARY KEY` làm cơ chế bảo vệ cuối cùng; khi phát sinh lỗi trùng do cạnh tranh, thực hiện lại thao tác sinh số dòng theo chính sách retry.
2. **Điều phối phát số theo từng đơn:** ví dụ đặt khóa phù hợp trên hàng `orders` trong cùng giao dịch trước khi tính số tiếp theo, và yêu cầu **mọi đường ghi** tuân thủ quy ước khóa.
3. **Dùng định danh thay thế:** nếu không cần số dòng liền nhau, có thể phát `order_line_id` độc lập, đồng thời giữ quy tắc thứ tự/nhãn dòng theo yêu cầu hiển thị.

Với PostgreSQL, một quy trình có thể **khóa hàng đơn trước**, rồi xác định số dòng tiếp theo và thêm dòng trong cùng giao dịch; tính đúng đắn của quy trình phụ thuộc mọi bên ghi đều tuân thủ giao thức khóa và mức cô lập thích hợp.

**Không coi thứ tự số dòng là định danh ổn định nếu người dùng được tùy ý đổi vị trí các dòng.** Có thể dùng `position` cho thứ tự hiển thị và một ID bất biến cho định danh, hoặc định nghĩa rõ việc đổi `line_no` có được phép không.

## 14. Khi nào nên chọn mô hình thực thể yếu?

Một thực thể yếu là lựa chọn phù hợp khi:

- Định danh có ý nghĩa **cục bộ trong phạm vi một chủ**: số dòng trong đơn, số phòng trong tòa nhà, số ghế trong phòng.
- Vòng đời của phần dữ liệu **gắn với một chủ xác định**.
- Khóa bộ phận ít thay đổi và việc tham chiếu bằng **khóa chủ + khóa bộ phận** là rõ ràng.
- Không có nhu cầu nghiệp vụ mạnh để nhận diện thực thể đó **độc lập** với chủ trên toàn hệ thống.

Cần cân nhắc mô hình khác khi:

- Một đối tượng có thể **chuyển chủ** mà vẫn được xem là **cùng một đối tượng**.
- Nhiều hệ thống bên ngoài cần tham chiếu thực thể bằng **một mã ổn định toàn cục**.
- Các thuộc tính được định danh nhờ chủ thường xuyên thay đổi, kéo theo nhiều khóa ngoại cần cập nhật.
- Nghiệp vụ cần quản lý đối tượng qua nhiều giai đoạn ngay cả khi chủ ban đầu bị xóa hoặc thay thế.

Ví dụ một **tài sản vật lý** có thể được chuyển giữa các kho. Nếu định danh bằng `(warehouse_id, local_asset_no)`, việc chuyển kho có thể làm đổi khóa. Mã `asset_id` độc lập có thể hợp lý hơn nếu tài sản phải giữ nguyên định danh qua nhiều lần chuyển. Còn vị trí xếp hàng trong kho có thể vẫn được mô hình hóa như dữ liệu phụ thuộc kho.

## 15. Những nhầm lẫn cần tránh

| Nhận định dễ nhầm | Cách hiểu đúng |
|---|---|
| “Mọi bảng có khóa ngoại đều là thực thể yếu.” | FK biểu diễn tham chiếu; thực thể yếu còn có **phụ thuộc định danh** vào chủ. |
| “Thực thể yếu không có bất kỳ khóa nào.” | Nó có **khóa đầy đủ**, nhưng khóa đó cần thêm khóa của chủ. |
| “Khóa bộ phận phải duy nhất toàn bảng.” | Nó chỉ cần phân biệt các thực thể yếu **cùng một chủ**, theo quy tắc đã chọn. |
| “Mỗi thực thể chủ phải có ít nhất một thực thể yếu.” | Tham gia toàn phần áp dụng cho **phía thực thể yếu**; chủ có thể có 0 con nếu nghiệp vụ cho phép. |
| “Có `ON DELETE CASCADE` là đủ để mô tả thực thể yếu.” | Cascade chỉ là chính sách xóa; cần thêm khóa, FK và ý nghĩa định danh. |
| “Dùng surrogate key thì không còn phụ thuộc chủ.” | Có thể vẫn phụ thuộc về nghiệp vụ; cần giữ FK và ràng buộc duy nhất cục bộ. |
| “Mọi FK trên bảng con đều phải nằm trong PK.” | Chỉ các thành phần tham gia **định danh** mới thuộc khóa; FK tới danh mục sản phẩm có thể nằm ngoài PK. |
| “Số dòng luôn khác nhau giữa mọi đơn hàng.” | `line_no` có thể lặp; cặp `(order_id, line_no)` mới là duy nhất. |
| “`MAX(line_no) + 1` luôn an toàn.” | Đọc và ghi đồng thời có thể trùng số; cần PK và xử lý tranh chấp phù hợp. |
| “Xóa chủ luôn phải cascade.” | Cần xét lịch sử, kiểm toán và vòng đời trước khi chọn hành vi xóa. |

## 16. Bài tập tự kiểm tra

### Bài 1. Xác định thực thể chủ và khóa bộ phận

Một công ty có nhiều chi nhánh. Mỗi chi nhánh đánh số các quầy giao dịch từ 1, 2, 3... Mã quầy chỉ duy nhất **trong một chi nhánh**. Bảng `BRANCH` có `branch_id` duy nhất toàn công ty.

**Yêu cầu:** Xác định thực thể mạnh/chủ, thực thể yếu, khóa bộ phận và khóa đầy đủ.

**Gợi ý đáp án:** `BRANCH` là chủ; `COUNTER` là thực thể yếu nếu quầy được định danh theo chi nhánh; `counter_no` là khóa bộ phận; khóa đầy đủ là `(branch_id, counter_no)`.

### Bài 2. Một hàng hợp lệ hay trùng khóa?

Cho `ORDER_LINE` với khóa chính `(order_id, line_no)` và dữ liệu đã có:

```text
(2001, 1)
(2001, 2)
(2002, 1)
```

Cho biết các cặp sau có bị trùng khóa không:

- `(2001, 1)`
- `(2002, 2)`
- `(2003, 1)`

**Gợi ý đáp án:** `(2001, 1)` trùng khóa; hai cặp còn lại **không trùng** xét theo PK. Tuy nhiên, để thêm `(2003, 1)` thành công, **đơn 2003 phải tồn tại** và các ràng buộc khác phải được đáp ứng.

### Bài 3. Viết khóa chính và khóa ngoại

Thiết kế gồm:

```text
HOTELS(hotel_id, hotel_name)
ROOMS(hotel_id, room_no, max_guests)
```

Mỗi phòng chỉ có mã `room_no` duy nhất trong một khách sạn; `max_guests` phải lớn hơn 0.

**Một đáp án SQL:**

```sql
CREATE TABLE hotels (
    hotel_id BIGINT PRIMARY KEY,
    hotel_name VARCHAR(100) NOT NULL
);

CREATE TABLE rooms (
    hotel_id BIGINT NOT NULL,
    room_no INTEGER NOT NULL,
    max_guests INTEGER NOT NULL CHECK (max_guests > 0),
    PRIMARY KEY (hotel_id, room_no),
    FOREIGN KEY (hotel_id) REFERENCES hotels(hotel_id)
);
```

Tại sao không đặt `PRIMARY KEY (room_no)`? Vì hai khách sạn có thể cùng có phòng số 101.

### Bài 4. Có phải thực thể yếu không?

Một bảng `INVOICES(invoice_id PRIMARY KEY, customer_id NOT NULL REFERENCES customers, total)` có `invoice_id` duy nhất trên toàn hệ thống. Hóa đơn luôn phải thuộc một khách hàng.

**Hỏi:** Chỉ dựa trên dữ kiện này, có thể khẳng định `INVOICE` là thực thể yếu không?

**Gợi ý đáp án:** **Không.** Hóa đơn có khóa định danh riêng `invoice_id`. Nó bắt buộc có quan hệ với khách hàng nhưng **không cần khóa khách hàng để định danh hàng** trong mô hình đã nêu. Sự phụ thuộc tồn tại không tự đồng nghĩa với phụ thuộc định danh.

### Bài 5. Phát hiện lỗi JOIN trên khóa ghép

Hệ thống nhiều công ty lưu `ROOMS(company_id, room_no)` với khóa chính ghép. Bảng `BOOKINGS` chứa `company_id` và `room_no` tham chiếu phòng. Một truy vấn dùng:

```sql
-- Sai trong mô hình có room_no chỉ duy nhất trong từng company.
SELECT *
FROM bookings AS b
JOIN rooms AS r
  ON r.room_no = b.room_no;
```

**Yêu cầu:** Sửa truy vấn.

**Gợi ý đáp án:**

```sql
SELECT *
FROM bookings AS b
JOIN rooms AS r
  ON r.company_id = b.company_id
 AND r.room_no = b.room_no;
```

Phải dùng đủ hai thành phần để tránh ghép một lượt đặt với phòng cùng số ở công ty khác.

### Bài 6. Trắc nghiệm

Phát biểu nào đúng nhất?

A. Thực thể yếu không thể có khóa chính khi chuyển thành bảng SQL.

B. Mọi hàng con có `ON DELETE CASCADE` đều là thực thể yếu.

C. Khóa bộ phận cùng với khóa thực thể chủ có thể tạo định danh đầy đủ của thực thể yếu.

D. Khóa bộ phận phải duy nhất trên toàn bộ cơ sở dữ liệu.

**Đáp án:** **C**. Các nhận định còn lại bỏ qua sự khác nhau giữa khóa đầy đủ, sự phụ thuộc định danh và chính sách xóa dữ liệu.

## 17. Ghi nhớ

**Thực thể yếu** là thực thể có **định danh phụ thuộc vào thực thể chủ** theo mô hình ER. Một **khóa bộ phận** chỉ phân biệt các thể hiện cùng chủ; cần kết hợp nó với **khóa của chủ** để tạo định danh đầy đủ. Quan hệ định danh thường đi kèm **tham gia toàn phần của thực thể yếu**, nghĩa là không thể có thể hiện yếu mà thiếu chủ tương ứng.

Khi triển khai RDBMS, mẫu thông dụng là **khóa chính ghép gồm khóa chủ và khóa bộ phận**, cùng **khóa ngoại** bảo vệ sự tồn tại của chủ. Tuy nhiên, có thể dùng **surrogate key** nếu vẫn duy trì các ràng buộc nghiệp vụ cần thiết. Quy tắc xóa, sinh số dòng, giao dịch và khả năng kiểm toán phải được thiết kế theo vòng đời thực tế.

Phân biệt được **phụ thuộc định danh**, **phụ thuộc tồn tại** và **quan hệ tham chiếu thông thường** là chìa khóa để vẽ ERD đúng, chọn khóa hợp lý, chuẩn hóa bảng và vận hành dữ liệu nhất quán.

