# Ánh xạ quan hệ một–nhiều bằng khóa ngoại

Trong cửa hàng trực tuyến, **một khách hàng có thể đặt nhiều đơn hàng**, nhưng **mỗi đơn hàng thuộc đúng một khách hàng**. Từ phát biểu nghiệp vụ này, ta phải thiết kế bảng sao cho cơ sở dữ liệu biết đơn hàng nào thuộc khách nào, ngăn tham chiếu đến khách không tồn tại và cho phép truy vấn từ khách tới tất cả đơn của họ.

Đây là quan hệ **một–nhiều (one-to-many, 1–N)**. Cách ánh xạ phổ biến nhất trong cơ sở dữ liệu quan hệ là đặt **khóa ngoại (foreign key, FK) ở bảng phía “nhiều”**, trỏ đến khóa chính hoặc một khóa duy nhất phù hợp ở bảng phía “một”.

Bài học thuộc chương **Thiết kế quan hệ** của mô-đun **DATABASE_FUNDAMENTALS**. Nó kết nối mô hình thực thể–quan hệ với cấu trúc bảng, khóa và ràng buộc toàn vẹn, SQL cơ bản, `JOIN`, chỉ mục, giao dịch và những lựa chọn khi vận hành hệ thống có nhiều bản ghi liên quan.

## 1. Hiểu đúng “một” và “nhiều” trong yêu cầu nghiệp vụ

Hãy bắt đầu bằng hai câu hỏi:

- **Từ một khách hàng nhìn sang đơn hàng:** có thể tìm thấy bao nhiêu đơn? **Không có, một hoặc nhiều đơn** (0..N).
- **Từ một đơn hàng nhìn sang khách hàng:** có thể tìm thấy bao nhiêu khách đặt đơn? Trong giả định này, **đúng một khách** (1).

Các con số này là **bội số quan hệ (cardinality)**; ký hiệu 0/1 ở đầu khoảng còn cho biết **tính tùy chọn hoặc bắt buộc (optionality)**.

| Hướng đọc | Quy tắc | Bội số |
| --- | --- | --- |
| Khách → Đơn | Một khách mới đăng ký có thể chưa đặt đơn; một khách khác đã đặt 12 đơn. | **0..N** |
| Đơn → Khách | Mọi đơn đã ghi phải có một khách hợp lệ. | **1..1** |

Sơ đồ ER bằng ký pháp chân quạ (*crow's foot*):

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    CUSTOMERS {
        bigint customer_id PK
        string full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
```

Ký hiệu bên cạnh `CUSTOMERS` là **đúng một** khách cho mỗi đơn; bên cạnh `ORDERS` là **không hoặc nhiều** đơn cho mỗi khách. Tên `CUSTOMERS`/`ORDERS` chỉ là tên bảng minh họa; điều quan trọng là **quy tắc nghiệp vụ được thể hiện đúng theo cả hai chiều**.

**Phân biệt:** quan hệ 1–N ở đây không có nghĩa tất cả khách phải có ít nhất một đơn. Nếu bài toán yêu cầu “khách VIP phải từng có đơn”, cần cơ chế kiểm tra bổ sung; khóa ngoại từ đơn sang khách **không tự bảo đảm mỗi khách có con**.

## 2. Vì sao khóa ngoại nằm ở phía “nhiều”?

Giả sử dữ liệu:

**Bảng `customers` (phía một):**

| customer_id | full_name |
| ---: | --- |
| 10 | Lan |
| 20 | Minh |
| 30 | Hoa |

**Bảng `orders` (phía nhiều):**

| order_id | customer_id | status |
| ---: | ---: | --- |
| 501 | 10 | confirmed |
| 502 | 10 | shipped |
| 503 | 20 | draft |

Đơn 501 và 502 đều thuộc khách 10. Đơn 503 thuộc khách 20. Khách 30 chưa có đơn.

**Chỉ một cột `orders.customer_id` là đủ để thể hiện quan hệ:** mỗi hàng đơn hàng lưu mã khách mà nó thuộc về. Nhiều hàng đơn có thể dùng cùng mã khách, nhưng mỗi hàng đơn chỉ có **một giá trị `customer_id`** theo mô hình này.

```text
customers                      orders
-------------                  -----------------------
customer_id PK                 order_id PK
10  Lan            <---------- 501 | customer_id = 10
                    <---------- 502 | customer_id = 10
20  Minh           <---------- 503 | customer_id = 20
30  Hoa                       (chưa có đơn)
```

### 2.1. Thiết kế không nên dùng các cột lặp ở phía một

Ví dụ sau **không linh hoạt**:

```text
customers(
  customer_id,
  full_name,
  order_id_1,
  order_id_2,
  order_id_3
)
```

Nó đặt giới hạn giả định “mỗi khách tối đa ba đơn”, tạo nhiều ô trống, gây khó khăn khi khách có đơn thứ tư và làm truy vấn/kiểm tra toàn vẹn phức tạp. Cũng không nên lưu chuỗi `'501,502'` trong một cột của `customers` rồi coi đó là quan hệ đầy đủ: DBMS khó áp đặt khóa ngoại cho từng phần tử chuỗi, tìm kiếm và cập nhật dễ sai.

Giải pháp quan hệ là để **mỗi đơn thành một hàng ở bảng `orders`**, mang một khóa ngoại `customer_id`. Số đơn của khách được biểu diễn bằng **số hàng con tham chiếu** chứ không phải số cột lặp.

### 2.2. Khóa ngoại tham chiếu cái gì?

Một **khóa ngoại** chứa giá trị phải tương ứng với một khóa được phép tham chiếu của bảng cha, thường là **khóa chính** hoặc **khóa duy nhất** đáp ứng điều kiện của DBMS.

Trong ví dụ:

- `customers.customer_id` là **khóa chính (PK)**: duy nhất, không `NULL` trong bảng khách.
- `orders.order_id` là **khóa chính riêng của bảng đơn**.
- `orders.customer_id` là **khóa ngoại (FK)** tham chiếu `customers.customer_id`.
- `orders.customer_id` **không cần duy nhất**: nhiều đơn khác nhau phải được phép trỏ đến cùng khách.

Điều này dẫn đến một nguyên tắc thực dụng: **mỗi bảng cần xác định riêng khóa nhận diện hàng của mình và khóa dùng để liên kết với bảng khác**. Một cột có thể đồng thời là PK và FK trong một số mô hình khác, nhưng điều đó không phải mẫu điển hình của 1–N.

## 3. Ánh xạ thành bảng SQL

Dưới đây là một lược đồ SQL minh họa trên hệ quản trị quan hệ hỗ trợ `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL` và `CHECK`, chẳng hạn PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'shipped')),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Khóa ngoại đặt tại **`orders`**, tức phía N. Cụm `FOREIGN KEY (...) REFERENCES ...` tạo **ràng buộc toàn vẹn tham chiếu (referential integrity)**:

- Nếu `orders.customer_id = 10` thì `customers` phải có `customer_id = 10`, theo cơ chế kiểm tra của DBMS.
- Không thể gán `orders.customer_id = 999` nếu không có khách 999, trừ những cơ chế trì hoãn kiểm tra ràng buộc hợp lệ được DBMS hỗ trợ và vẫn phải thỏa ở thời điểm kiểm tra bắt buộc.
- `customer_id BIGINT NOT NULL` buộc **mỗi đơn phải có mã khách** trong thiết kế này.
- Không cần viết `UNIQUE (customer_id)` ở bảng `orders`: như vậy sẽ chặn khách có hơn một đơn, khiến ý nghĩa 1–N bị phá vỡ.

Có thể viết khóa ngoại ngắn ngay sau khai báo cột:

```sql
customer_id BIGINT NOT NULL REFERENCES customers(customer_id)
```

Hai cách khai báo đều nhằm diễn đạt cùng quan hệ một cột. Với khóa ngoại **ghép nhiều cột**, khai báo dạng `FOREIGN KEY (col1, col2)` thường dễ thấy và ít gây nhầm hơn.

### 3.1. Chèn dữ liệu và quan sát ràng buộc

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (10, 'Lan'),
    (20, 'Minh'),
    (30, 'Hoa');

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES
    (501, 10, '2026-12-10 09:00:00', 'confirmed'),
    (502, 10, '2026-12-11 14:20:00', 'shipped'),
    (503, 20, '2026-12-12 10:00:00', 'draft');
```

Sau đó, câu chèn:

```sql
-- Minh họa thao tác bị từ chối do không có customer_id = 999:
INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES (504, 999, '2026-12-12 15:00:00', 'draft');
```

sẽ vi phạm khóa ngoại trong hệ quản trị đang thực thi ràng buộc. Đó là cơ chế giúp ngăn **đơn mồ côi (orphan order)**: một đơn trỏ đến khách không tồn tại.

Nếu cần chuyển đơn 503 từ khách 20 sang khách 10, phép cập nhật theo giả định nghiệp vụ cho phép chuyển quyền sở hữu là:

```sql
UPDATE orders
SET customer_id = 10
WHERE order_id = 503;
```

Khóa ngoại kiểm tra khách 10 **có tồn tại**, nhưng không tự đánh giá “người đang thao tác có quyền chuyển đơn không” hoặc “đơn đã thanh toán có được phép chuyển không”. Các quy tắc đó phải được kiểm soát trong tầng nghiệp vụ và cơ chế giao dịch/phân quyền thích hợp.

## 4. 1–N bắt buộc và 1–N tùy chọn khác nhau thế nào?

Có hai tình huống thường gặp:

1. **Mỗi đơn phải thuộc một khách:** bảng đơn chứa `customer_id NOT NULL`.
2. **Một nhân viên có thể chưa được xếp vào phòng ban:** bảng nhân viên chứa `department_id` **cho phép `NULL`**.

### 4.1. Ví dụ: nhân viên được phép chưa có phòng ban

```sql
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    department_id BIGINT,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);
```

Ở đây:

- Một phòng ban có thể có **0..N nhân viên**.
- Một nhân viên có thể thuộc **0..1 phòng ban**.
- Giá trị `employees.department_id IS NULL` có thể biểu thị “chưa được phân phòng” theo quy tắc đã xác định.
- Nếu `department_id` khác `NULL`, giá trị ấy phải trỏ đến phòng ban hợp lệ.

```mermaid
erDiagram
    DEPARTMENTS |o--o{ EMPLOYEES : "may_assign"
```

Ký hiệu tùy chọn ở phía `DEPARTMENTS` thể hiện một nhân viên có thể **không có phòng ban**. Không nên chỉ nhìn có/không khóa ngoại mà bỏ qua `NOT NULL`, vì chính nó làm thay đổi ràng buộc số lượng cha tối thiểu ở một quan hệ FK đơn giản.

### 4.2. NULL có nghĩa là “không có cha” hay “không biết cha”?

SQL chỉ biểu diễn rằng **chưa có giá trị xác định** tại cột. Với `employees.department_id`, nghiệp vụ có thể quy định đó là “chưa được phân phòng”. Nếu phải phân biệt “chưa phân”, “đang điều chuyển” và “dữ liệu nhập thiếu”, có thể cần trạng thái riêng.

Trong khóa ngoại **một cột**, hàng con có FK `NULL` thường được chấp nhận nếu cột cho `NULL`: ràng buộc không yêu cầu một hàng cha tương ứng cho giá trị thiếu. Với FK ghép nhiều cột, hành vi kiểm tra `NULL` còn phụ thuộc quy tắc `MATCH` của hệ quản trị; xem phần khóa ghép.

### 4.3. Ràng buộc theo hai chiều không đối xứng

| Quy tắc nghiệp vụ | Ràng buộc biểu diễn đơn giản | Có tự được đảm bảo? |
| --- | --- | --- |
| Đơn phải có một khách | `orders.customer_id NOT NULL` kết hợp FK. | **Có**, đối với sự tồn tại của khách. |
| Một đơn không được có hai khách theo cột FK này | Mỗi hàng đơn có một giá trị `customer_id`. | **Có** trong mô hình đã chọn. |
| Một khách có thể có nhiều đơn | Không đặt `UNIQUE` lên `orders.customer_id`. | **Có thể xảy ra**, DBMS không áp giới hạn một đơn. |
| Một khách bắt buộc có ít nhất một đơn | Không có điều kiện đơn giản tương đương trong FK của đơn. | **Không**; cần kiểm tra bổ sung. |
| Chỉ nhân viên đang hoạt động mới được có đơn phụ trách | FK đến nhân viên xác nhận **tồn tại**, không xác nhận trạng thái. | **Không**; cần quy tắc nghiệp vụ. |

**Tóm tắt:** FK bảo vệ hướng **con → cha tồn tại**. Nó không tự chứng minh rằng mỗi cha có con, hay mọi cặp cha–con đều hợp lệ theo những điều kiện nghiệp vụ động.

## 5. Khi nào UNIQUE làm biến dạng bội số?

Xem hai khai báo:

```sql
-- Cho phép nhiều đơn thuộc cùng một khách:
customer_id BIGINT NOT NULL REFERENCES customers(customer_id)

-- Thêm ràng buộc sau sẽ NGĂN một khách có nhiều đơn:
UNIQUE (customer_id)
```

Vì `UNIQUE(customer_id)` không cho hai hàng đơn sử dụng cùng mã khách khi mã không `NULL`, một khách chỉ có **tối đa một** đơn trong bảng. Đó là quan hệ tối đa 1–1 từ khách sang đơn, **không còn là 1–N** theo ý định ban đầu.

Ràng buộc `UNIQUE(order_id, customer_id)` **không thay thế** `UNIQUE(customer_id)`: vì `order_id` vốn đã duy nhất, cặp này cũng duy nhất nhưng **không giới hạn** số đơn của mỗi khách.

Một cách kiểm tra thiết kế: **thử chèn hai hàng con có FK giống nhau và PK khác nhau**. Nếu nghiệp vụ cho phép nhưng DDL từ chối, hãy kiểm tra ràng buộc `UNIQUE`, khóa chính ghép hoặc các điều kiện khác có vô tình khóa mất phía “nhiều” hay không.

## 6. Truy vấn từ phía nhiều sang phía một và ngược lại

### 6.1. Từ đơn hàng đến khách hàng: INNER JOIN

```sql
SELECT
    o.order_id,
    o.status,
    c.customer_id,
    c.full_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Trên dữ liệu mẫu trước khi chạy câu `UPDATE` chuyển khách của đơn 503, kết quả:

| order_id | status | customer_id | full_name |
| ---: | --- | ---: | --- |
| 501 | confirmed | 10 | Lan |
| 502 | shipped | 10 | Lan |
| 503 | draft | 20 | Minh |

Trong quan hệ bắt buộc với FK hợp lệ, mỗi đơn sẽ nối với đúng một khách theo khóa duy nhất. Không nên nối theo `full_name`: tên có thể trùng hoặc thay đổi.

### 6.2. Từ khách hàng đến đơn: LEFT JOIN để giữ cả cha không có con

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | full_name | order_id | status |
| ---: | --- | ---: | --- |
| 10 | Lan | 501 | confirmed |
| 10 | Lan | 502 | shipped |
| 20 | Minh | 503 | draft |
| 30 | Hoa | NULL | NULL |

Vì khách 30 **không có đơn**, `LEFT JOIN` vẫn giữ khách ấy và điền `NULL` ở các cột bên phải. Ngược lại, `INNER JOIN` sẽ **không** hiển thị khách 30.

**Lưu ý:** `LEFT JOIN` có thể tạo nhiều hàng cho một khách có nhiều đơn; đây là kết quả tự nhiên của quan hệ 1–N, không có nghĩa bảng `customers` chứa nhiều bản ghi khách 10.

### 6.3. Đếm số con: COUNT(*) và COUNT(khóa con)

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

| customer_id | full_name | order_count |
| ---: | --- | ---: |
| 10 | Lan | 2 |
| 20 | Minh | 1 |
| 30 | Hoa | 0 |

Dùng `COUNT(o.order_id)` vì cột khóa chính đơn hàng **khác `NULL` ở hàng con có thật**. Với khách không có đơn, hàng do `LEFT JOIN` tạo có `o.order_id IS NULL`, nên kết quả đếm là 0. Nếu dùng `COUNT(*)`, khách 30 sẽ bị đếm thành **1 hàng kết quả nối** dù không có đơn thật.

### 6.4. Chỉ tìm cha chưa có con: NOT EXISTS

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả là khách **30 — Hoa**. Đây là bài toán “không tồn tại đơn của khách”, phù hợp với `NOT EXISTS`; không nên phụ thuộc vào `NOT IN` khi một cột phía phải có thể chứa `NULL`.

## 7. Xóa hoặc đổi mã cha: các chính sách toàn vẹn tham chiếu

Giả sử muốn xóa khách 10 nhưng họ có hai đơn. DBMS phải được cấu hình để biết nên **chặn**, **xóa các đơn liên quan**, hay **bỏ liên kết**. Lựa chọn này không chỉ là vấn đề cú pháp mà là quyết định về **vòng đời và lưu trữ dữ liệu nghiệp vụ**.

Những hành động phổ biến của khóa ngoại:

| Hành động | Khi xóa hàng cha | Khi nào thường cân nhắc |
| --- | --- | --- |
| `ON DELETE RESTRICT` | Chặn xóa cha nếu còn con tham chiếu. | Đơn hàng/nhật ký phải giữ lịch sử gắn với khách, không được mất liên kết. |
| `ON DELETE NO ACTION` | Nếu còn vi phạm FK tại thời điểm kiểm tra bắt buộc, thao tác không thể hoàn tất. | Cần kiểm soát toàn vẹn; hành vi thời điểm kiểm tra có thể khác `RESTRICT` khi DBMS hỗ trợ ràng buộc trì hoãn. |
| `ON DELETE CASCADE` | Xóa các hàng con liên quan cùng thao tác theo cơ chế DBMS. | Phần tử phụ thuộc chỉ có ý nghĩa khi cha tồn tại, như một số bản ghi phụ trợ hoặc dòng tạm. |
| `ON DELETE SET NULL` | Đặt FK của con thành `NULL`. | Quan hệ tùy chọn, con được phép tồn tại không có cha. |
| `ON DELETE SET DEFAULT` | Gán FK của con bằng giá trị mặc định. | Chỉ phù hợp khi DBMS hỗ trợ, và giá trị mặc định vẫn thỏa FK; ít khi là đáp án mặc định. |

### 7.1. Ví dụ bảo vệ lịch sử đơn

```sql
CREATE TABLE orders_restrict_demo (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
        ON DELETE RESTRICT
);
```

Nếu bảng demo có một đơn trỏ đến khách 10, xóa khách 10 bị chặn bởi FK này. Không được suy ra điều đó cấm xóa toàn bộ khách có các đơn trong **mọi bảng**: kết quả phụ thuộc các FK hiện có và dữ liệu thực tế.

**Đơn hàng tài chính hoặc dữ liệu kiểm toán thường không nên bị xóa hàng loạt theo thao tác xóa khách.** Cần thiết kế chính sách giữ dữ liệu, ẩn/xóa thông tin cá nhân đúng quy định, ẩn danh hóa khi phù hợp và cách bảo toàn lịch sử thay vì chọn `CASCADE` theo thói quen.

### 7.2. Ví dụ quan hệ tùy chọn với SET NULL

```sql
CREATE TABLE employee_assignments_demo (
    assignment_id BIGINT PRIMARY KEY,
    employee_id BIGINT NOT NULL,
    department_id BIGINT,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
        ON DELETE SET NULL
);
```

Nếu phòng ban bị xóa, tham chiếu `department_id` của những hàng liên quan có thể được đặt `NULL`, trong khi hàng phân công vẫn tồn tại. `SET NULL` chỉ thực thi được khi cột thực sự cho phép `NULL` và những ràng buộc khác không cấm.

**Không viết `ON DELETE SET NULL` cho `orders.customer_id NOT NULL` nếu mục tiêu là giữ đơn nhưng bỏ khách**, vì chính `NOT NULL` làm trạng thái sau xóa không hợp lệ; cần thiết kế lại nghiệp vụ chứ không chỉ đổi một từ khóa.

### 7.3. ON UPDATE cũng cần quyết định

Nếu mã định danh khách được đổi trong DBMS, `ON UPDATE RESTRICT`/`NO ACTION`, `CASCADE` và những hành động hỗ trợ khác quyết định cách kiểm tra/cập nhật các con. Tuy nhiên, khóa chính nội bộ thường được thiết kế **ổn định**, nên cách đơn giản nhất nhiều khi là **không đổi khóa**, chỉ thay các thuộc tính khách.

Không nên dùng `ON UPDATE CASCADE` như lý do để thường xuyên đổi các ID mà hệ thống bên ngoài, URL, bản ghi log hoặc kho dữ liệu đang tham chiếu. Cơ chế FK chỉ quản lý các tham chiếu **trong phạm vi DBMS và ràng buộc đã khai báo**.

## 8. Quan hệ 1–N và giao dịch: những thao tác phải nhất quán

Giả sử ứng dụng tạo **khách mới và đơn hàng đầu tiên**. Vì `orders.customer_id` tham chiếu `customers.customer_id`, thứ tự thao tác thông thường là **tạo khách trước rồi tạo đơn**, hoặc dùng cơ chế xử lý ràng buộc trì hoãn nếu DBMS và quy trình cho phép.

Ví dụ minh họa trong một giao dịch:

```sql
BEGIN;

INSERT INTO customers (customer_id, full_name)
VALUES (40, 'Bình');

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES (505, 40, '2026-12-13 08:00:00', 'draft');

COMMIT;
```

Nếu thao tác thứ hai thất bại và giao dịch được **ROLLBACK**, việc tạo khách cũng có thể được hủy theo quy tắc giao dịch của DBMS, tránh dữ liệu dở dang mà quy trình không mong muốn. Trong ứng dụng thật, cần xử lý lỗi và rollback rõ ràng; không nên cho rằng mỗi câu lệnh trong mọi cấu hình tự tạo thành một giao dịch đa bước.

### 8.1. FK không tự kiểm tra mọi điều kiện “cha–con”

Ví dụ, một đơn chỉ được tạo cho **khách đang hoạt động**. FK xác nhận có hàng khách tương ứng, nhưng không kiểm tra thuộc tính `active` hoặc quyền của người dùng đang tạo đơn. Kiểm tra nghiệp vụ có thể nằm tại dịch vụ, trigger, stored procedure hoặc cơ chế DBMS khác tùy kiến trúc.

Nếu quy tắc phải đúng dưới truy cập đồng thời, cần thiết kế mức cô lập, khóa/đồng bộ hoặc thao tác nguyên tử phù hợp, tránh việc khách bị vô hiệu hóa giữa lúc ứng dụng kiểm tra và ghi đơn.

### 8.2. Cha không có con có được xóa không?

Với `RESTRICT`, một khách **không có đơn** thường có thể bị xóa nếu không còn ràng buộc khác ngăn lại. Một khách **có đơn** sẽ bị chặn. Nếu ứng dụng muốn “xóa mềm” khách, có thể thêm trạng thái `deleted_at` hoặc `is_active` thay cho xóa vật lý, nhưng cần hiểu: **FK vẫn trỏ đến hàng cha còn tồn tại**, kể cả khi hàng đó được đánh dấu ngừng hoạt động.

### 8.3. Khi nhập dữ liệu cũ

Nếu `orders` đã có các dòng tham chiếu `customer_id` không tồn tại, thêm FK vào bảng có dữ liệu có thể thất bại hoặc đòi hỏi bước xác minh theo cơ chế DBMS. Cần kiểm tra dữ liệu mồ côi, lập danh sách bản ghi sai, xác định nguồn sự thật và di trú có kiểm soát. Không nên tự tạo những khách giả để “qua ràng buộc” nếu làm sai ý nghĩa nghiệp vụ.

## 9. Chỉ mục cho khóa ngoại: đúng dữ liệu chưa chắc đủ nhanh

Khóa chính của bảng cha thường có chỉ mục do DBMS tạo theo thiết kế. Nhưng **không có bảo đảm chung rằng DBMS tự tạo chỉ mục cho mọi khóa ngoại ở bảng con**. Việc truy vấn từ khách sang đơn, kiểm tra xóa cha hoặc các phép nối có thể hưởng lợi từ một chỉ mục trên FK của phía N.

Ví dụ, hệ thống thường chạy:

```sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 10
ORDER BY ordered_at DESC, order_id DESC;
```

Có thể cân nhắc:

```sql
CREATE INDEX idx_orders_customer_ordered
ON orders(customer_id, ordered_at DESC, order_id DESC);
```

Chỉ mục này được **đề xuất để đánh giá**, không phải bắt buộc cho mọi bảng. Trình tối ưu có thể sử dụng nó để lọc theo `customer_id` và phục vụ sắp xếp theo `ordered_at`/`order_id`, tùy hệ quản trị, dữ liệu và kế hoạch thực thi.

| Cân nhắc | Tác động |
| --- | --- |
| Bảng có rất nhiều đơn cho nhiều khách | Chỉ mục theo `customer_id` có thể giúp lọc và nối. |
| Bảng ít bản ghi | Quét bảng đôi khi rẻ hơn dùng chỉ mục. |
| Thường xem đơn mới nhất của một khách | Chỉ mục ghép với cột thời gian có thể hữu ích. |
| Nhiều thao tác chèn/cập nhật | Thêm chỉ mục làm tăng chi phí ghi và dung lượng. |
| Xóa hoặc cập nhật khóa phía cha | DBMS cần kiểm tra tham chiếu phía con; chỉ mục phù hợp có thể giảm công kiểm tra. |

Kết luận bằng **thử nghiệm và `EXPLAIN`/kế hoạch thực thi trên DBMS thực tế**, không mặc định rằng có FK thì truy vấn sẽ tự nhanh hoặc FK tự đồng nghĩa với index.

## 10. Biến thể quan trọng: khóa ngoại ghép trong hệ nhiều cửa hàng

Giả sử mỗi cửa hàng cấp mã khách **cục bộ**, nên cửa hàng A và B đều có thể có `customer_no = 10`. Khi đó chỉ lưu `orders.customer_no` không đủ nhận diện khách toàn hệ thống. Quan hệ 1–N phải được xác định bằng **cặp giá trị**.

```sql
CREATE TABLE store_customers (
    store_id BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    PRIMARY KEY (store_id, customer_no)
);

CREATE TABLE store_orders (
    store_id BIGINT NOT NULL,
    order_no BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    PRIMARY KEY (store_id, order_no),
    FOREIGN KEY (store_id, customer_no)
        REFERENCES store_customers(store_id, customer_no)
);
```

Những điều cần chú ý:

1. Bảng khách có khóa ghép `(store_id, customer_no)`.
2. Bảng đơn có khóa riêng `(store_id, order_no)`, nên số đơn chỉ cần duy nhất **trong một cửa hàng**.
3. FK ghép `(store_id, customer_no)` yêu cầu đơn trỏ đến **khách đúng cửa hàng**, không vô tình liên kết khách số 10 của A sang khách số 10 của B.
4. `store_id` và `customer_no` đều `NOT NULL`, tránh ý nghĩa thiếu dữ liệu trong quan hệ bắt buộc.

### 10.1. NULL trong khóa ngoại ghép

Trong SQL, với FK ghép mà một hoặc nhiều cột cho `NULL`, hành vi kiểm tra còn phụ thuộc quy tắc so khớp (*MATCH*) và mức hỗ trợ DBMS. Theo `MATCH SIMPLE` thường gặp, nếu **bất kỳ thành phần nào của FK ghép là `NULL`**, ràng buộc có thể không yêu cầu một bản ghi cha khớp. `MATCH FULL` có quy tắc chặt hơn đối với tổ hợp một phần `NULL`, nhưng mức hỗ trợ tùy hệ.

Vì vậy, với một quan hệ **bắt buộc**, cách dễ hiểu và an toàn là khai báo **`NOT NULL` cho mọi thành phần FK ghép**, ngoài việc kiểm tra khả năng của DBMS.

### 10.2. Khóa ngoại không đủ để bảo vệ mọi ranh giới tenant

FK ghép giúp bảo vệ liên kết đúng cửa hàng trong **lược đồ được khai báo**. Nhưng điều đó không thay thế **kiểm soát quyền truy cập theo tenant**, lọc đầu vào hay chính sách phân quyền. Backend vẫn phải bảo đảm tài khoản ở cửa hàng A không thể truy cập đơn của B bằng cách đoán bộ khóa.

Khi đưa dữ liệu lên kho phân tích, cũng phải giữ đủ phạm vi định danh hoặc thông tin nguồn; chỉ có `order_no` có thể gây gộp nhầm hai đơn từ hai cửa hàng.

## 11. Những trường hợp không nên vội dùng FK một–nhiều đơn giản

### 11.1. Khi một con có thể liên quan đến nhiều cha

“Một học viên học nhiều khóa, một khóa có nhiều học viên” là **N–N**, không thể được biểu diễn đầy đủ bằng một cột `courses.student_id` hay `students.course_id` nếu cần nhiều mối liên kết.

Cách phổ biến là thêm **bảng liên kết (junction table)**:

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);
```

Đây là mẫu minh họa **giả định hai bảng `students` và `courses` đã tồn tại** với khóa tương ứng. Bảng liên kết biến quan hệ N–N thành **hai quan hệ 1–N** để lưu từng lần liên kết.

Nếu học viên được đăng ký lại nhiều kỳ, `PRIMARY KEY (student_id, course_id)` có thể chưa đủ; phải thêm kỳ/lần đăng ký hoặc dùng ID cho mỗi sự kiện đăng ký.

### 11.2. Khi quan hệ cần lưu lịch sử

Nếu nhân viên có thể chuyển phòng ban nhiều lần, cột `employees.department_id` chỉ mô tả **phòng ban hiện tại**. Muốn biết lịch sử thì có thể cần `employee_department_history(employee_id, department_id, valid_from, valid_to)`.

Mỗi hàng lịch sử cũng có FK đến nhân viên và phòng ban, nhưng phải định nghĩa thêm **khóa hàng lịch sử**, quy tắc ngày hiệu lực và việc có cho phép các khoảng thời gian chồng nhau không.

### 11.3. Khi quy tắc một–nhiều thay đổi theo thời gian

Ví dụ ban đầu “mỗi dự án có đúng một quản lý” sau này thành “một dự án có nhiều quản lý theo vai trò”. Nếu vẫn lưu một `manager_id` trong `projects` sẽ mất khả năng biểu diễn yêu cầu mới. Nên xác định rõ **bội số tại thời điểm thiết kế**, rồi xem các dấu hiệu có thể phát triển thành N–N hoặc quan hệ có lịch sử.

Không nhất thiết phải tạo bảng liên kết từ đầu cho mọi quan hệ có khả năng thay đổi; điều quan trọng là hiểu **giả định 1–N đang được áp dụng** và hậu quả khi giả định ấy không còn đúng.

## 12. Các lỗi thiết kế và truy vấn thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đặt `order_id_1`, `order_id_2`, ... trong bảng khách. | Số đơn không cố định, khó tìm kiếm và kiểm tra. | Đặt `customer_id` làm FK trong mỗi hàng đơn. |
| Lưu danh sách ID con dưới dạng chuỗi CSV. | Khó khóa ngoại, khó nối và sửa từng quan hệ. | Một hàng ở phía N mang một FK. |
| Đặt `UNIQUE (orders.customer_id)`. | Mỗi khách chỉ có tối đa một đơn. | Bỏ UNIQUE trên FK nếu nghiệp vụ cho phép nhiều đơn. |
| Quên `NOT NULL` cho quan hệ con phải có cha. | Có thể có đơn không gắn khách. | Khai báo `NOT NULL` kết hợp FK. |
| Tưởng FK bảo đảm mỗi cha có ít nhất một con. | Khách không có đơn vẫn hợp lệ. | Kiểm tra nghiệp vụ hoặc thiết kế ràng buộc bổ sung nếu cần. |
| `INNER JOIN` để liệt kê mọi khách. | Mất khách chưa có đơn. | Dùng `LEFT JOIN` khi cần giữ cả cha không có con. |
| `COUNT(*)` sau `LEFT JOIN` để đếm đơn. | Cha không có con bị đếm thành 1. | Dùng `COUNT(child.pk)`. |
| Dùng `CASCADE` theo mặc định cho giao dịch lịch sử. | Có thể xóa hàng loạt dữ liệu cần giữ. | Xác định chính sách vòng đời trước. |
| `SET NULL` trên FK `NOT NULL`. | Trạng thái sau xóa vi phạm ràng buộc. | Chỉ dùng khi liên kết tùy chọn và cột nullable. |
| Cho rằng FK tự tạo chỉ mục con trên mọi DBMS. | Truy vấn và kiểm tra xóa cha có thể chậm. | Đánh giá index theo tải, thống kê và kế hoạch thực thi. |
| Dùng ID cục bộ không kèm cửa hàng/tenant. | Liên kết nhầm khách của nguồn khác. | Dùng FK ghép hoặc định danh toàn cục. |
| Thay FK bằng xác nhận ở giao diện. | Yêu cầu khác hoặc tiến trình đồng thời có thể ghi sai. | Dùng ràng buộc DBMS kết hợp kiểm tra nghiệp vụ. |

## 13. Quy trình tự kiểm tra khi ánh xạ 1–N

Trước khi tạo bảng, có thể dùng checklist:

1. **Đặt tên hai loại thực thể:** ví dụ `Customer` và `Order`.
2. **Viết quy tắc theo hai chiều:** một khách có bao nhiêu đơn; một đơn có bao nhiêu khách?
3. **Xác định tính bắt buộc:** đơn bắt buộc có khách hay được phép chưa gắn?
4. **Xác định khóa định danh của mỗi bảng:** `customers.customer_id` và `orders.order_id`.
5. **Đặt FK ở phía N:** `orders.customer_id`; trỏ đến khóa phù hợp của phía 1.
6. **Xác định `NOT NULL`, `UNIQUE`, `CHECK`:** không vô tình tạo 1–1; kiểm soát giá trị thiếu.
7. **Thiết kế hành vi xóa và đổi khóa:** giữ lịch sử, cho phép bỏ liên kết hay xóa theo cha?
8. **Kiểm tra truy vấn mẫu:** đơn → khách bằng `JOIN`; khách → mọi đơn bằng `LEFT JOIN`; cha chưa có con bằng `NOT EXISTS`.
9. **Xác định chỉ mục cần đo đạc:** truy vấn theo FK, sắp theo thời gian, khối lượng dữ liệu và tần suất ghi.
10. **Thử dữ liệu biên:** hai con cùng cha, cha không con, con trỏ sai cha, FK `NULL`, xóa cha còn con, ID trùng khác tenant.

Nếu một tình huống hợp lệ của nghiệp vụ **không thể ghi vào bảng** hoặc một tình huống sai **vẫn ghi được mà không bị phát hiện**, hãy quay lại kiểm tra bội số, tính tùy chọn và ràng buộc liên quan.

## 14. Bài tập vận dụng có lời giải

### Bài 1 — Chọn phía đặt khóa ngoại

“Một tác giả có thể viết nhiều bài đăng; mỗi bài đăng có đúng một tác giả.” Cần đặt FK ở bảng nào?

**Đáp án:** đặt `posts.author_id` trong bảng `posts` (phía nhiều), trỏ đến `authors.author_id` (phía một), và khai báo `NOT NULL` nếu bài đăng bắt buộc có tác giả.

### Bài 2 — Phân biệt 0..N và 1..N

Một khách mới tạo tài khoản nhưng chưa có đơn hàng. Điều này có vi phạm `orders.customer_id NOT NULL REFERENCES customers(customer_id)` không?

**Đáp án:** Không. FK kiểm tra **mỗi đơn có khách hợp lệ**, không bắt buộc **mỗi khách phải có đơn**. Một khách 0 đơn là hợp lệ với quy tắc 0..N.

### Bài 3 — Phát hiện UNIQUE làm sai bội số

Trong bảng đơn, lập trình viên viết:

```sql
customer_id BIGINT NOT NULL UNIQUE
    REFERENCES customers(customer_id)
```

Điều gì xảy ra khi một khách đặt đơn thứ hai?

**Đáp án:** Câu chèn đơn thứ hai trùng `customer_id` bị ràng buộc `UNIQUE` ngăn lại. Nếu nghiệp vụ yêu cầu 1–N, không đặt UNIQUE đơn cột trên FK này.

### Bài 4 — Chọn JOIN phù hợp

Yêu cầu: liệt kê **mọi khách**, kể cả khách chưa đặt đơn, kèm mã đơn nếu có. Chọn `INNER JOIN` hay `LEFT JOIN`?

**Đáp án:** `LEFT JOIN` từ `customers` sang `orders`; nó giữ hàng phía trái không có hàng con khớp và trả `NULL` ở các cột đơn. Một khách có nhiều đơn xuất hiện nhiều hàng kết quả.

### Bài 5 — Đếm đúng số đơn

Trong dữ liệu mẫu, khách Hoa có 0 đơn. Vì sao `COUNT(*)` sau `LEFT JOIN` trả 1 cho khách ấy, và phải đổi thành gì?

**Đáp án:** `LEFT JOIN` tạo **một hàng kết quả** cho Hoa với các cột `orders` là `NULL`. `COUNT(*)` đếm hàng kết quả ấy; dùng `COUNT(o.order_id)` để chỉ đếm đơn thật.

### Bài 6 — Khi xóa cha

Một đơn có giá trị tài chính cần giữ lịch sử. Tại sao `ON DELETE CASCADE` từ khách sang đơn có thể nguy hiểm?

**Đáp án:** Xóa khách sẽ kéo theo xóa đơn liên quan, có thể mất chứng từ lịch sử. Cần chọn chính sách phù hợp như hạn chế xóa vật lý, xóa mềm, xử lý dữ liệu cá nhân có kiểm soát hoặc mô hình giữ lịch sử theo quy tắc áp dụng.

### Bài 7 — FK tùy chọn

Một nhân viên chưa thuộc phòng ban nào nhưng vẫn phải tồn tại trong hệ thống. Hãy viết phần định nghĩa cột và FK phù hợp.

**Đáp án minh họa:**

```sql
department_id BIGINT,
FOREIGN KEY (department_id)
    REFERENCES departments(department_id)
```

Không thêm `NOT NULL` vào `department_id`. Nếu có giá trị thì phải trỏ đến phòng ban hợp lệ; nếu `NULL` thì theo mô hình này nhân viên chưa được phân phòng.

### Bài 8 — Khóa ngoại ghép

Hai cửa hàng cùng có `customer_no = 10`. Một đơn của cửa hàng A phải liên kết đúng khách số 10 của A. Một FK chỉ trên `customer_no` có đủ không?

**Đáp án:** Không, nếu số khách chỉ duy nhất trong mỗi cửa hàng. Dùng bộ `(store_id, customer_no)` để tham chiếu khóa ghép tương ứng, hoặc định danh khách toàn cục được quản lý rõ ràng.

### Bài 9 — Thiếu ràng buộc nghiệp vụ

Hệ thống yêu cầu **mỗi đơn đã `confirmed` phải có ít nhất một dòng hàng**. Bảng `order_items` đã có FK tới `orders`. Điều kiện đã được bảo đảm chưa?

**Đáp án:** Chưa. FK bảo đảm **nếu có dòng thì đơn tham chiếu tồn tại**, không bảo đảm từ phía đơn đã xác nhận có ít nhất một dòng. Cần quy tắc xác nhận có kiểm tra nhất quán hoặc cơ chế DBMS phù hợp.

### Bài 10 — Chỉ mục trên FK

Ứng dụng thường lấy 20 đơn mới nhất của một khách. Có nên mặc định cho rằng FK trên `orders.customer_id` tự tạo chỉ mục tối ưu không?

**Đáp án:** Không. Cần kiểm tra DBMS và kế hoạch thực thi; có thể cân nhắc chỉ mục ghép như `(customer_id, ordered_at DESC, order_id DESC)`, rồi đánh giá chi phí ghi và lợi ích truy vấn trên tải thực.

### Bài 11 — Phân loại quan hệ

Một sinh viên có thể tham gia nhiều câu lạc bộ và một câu lạc bộ có nhiều sinh viên. Có thể dùng duy nhất `students.club_id` để lưu đầy đủ quan hệ không?

**Đáp án:** Không nếu một sinh viên có nhiều câu lạc bộ. Đó là N–N; thường dùng bảng liên kết `memberships(student_id, club_id, ...)` với hai FK, tức hai quan hệ 1–N nối qua bảng liên kết.

## Ghi nhớ

**Ánh xạ 1–N bằng khóa ngoại:** bảng ở **phía nhiều** lưu FK tham chiếu đến khóa hợp lệ của bảng ở **phía một**. Những hàng con khác nhau có thể trỏ đến cùng cha; khóa ngoại bảo vệ việc tham chiếu **cha tồn tại**, còn `NOT NULL` quyết định con có bắt buộc có cha hay không.

Khi triển khai, tránh `UNIQUE` không chủ đích trên FK phía nhiều; dùng `LEFT JOIN` nếu cần giữ cả cha không có con, `COUNT(child.pk)` để đếm số con, và chọn `ON DELETE`/`ON UPDATE` theo vòng đời nghiệp vụ. **FK không tự bảo đảm mỗi cha phải có con, không tự thực thi mọi quy tắc nghiệp vụ, không thay thế phân quyền/giao dịch và không đồng nghĩa với một chỉ mục phù hợp trên mọi DBMS.**
