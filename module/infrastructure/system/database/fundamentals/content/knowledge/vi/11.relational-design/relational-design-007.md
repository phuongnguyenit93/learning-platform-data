# Ánh xạ thực thể yếu và quan hệ tự tham chiếu

Trong mô hình thực thể–liên kết (Entity–Relationship, **ER**), không phải mọi thực thể đều có một khóa định danh độc lập, và không phải mọi quan hệ đều nối hai loại thực thể khác nhau. Một **dòng hàng** có thể chỉ được phân biệt bằng số thứ tự *trong đơn hàng chủ*. Một **nhân viên** có thể báo cáo cho *một nhân viên khác* trong cùng tập nhân viên. Cả hai trường hợp cần được biểu diễn đúng khi chuyển từ sơ đồ ER thành bảng và ràng buộc SQL.

Bài này thuộc chương **Thiết kế quan hệ** của module **DATABASE_FUNDAMENTALS**. Trọng tâm là **quy tắc ánh xạ** từ mô hình ER sang mô hình quan hệ cho hai tình huống:

1. **Thực thể yếu (weak entity)**: định danh của thực thể con phụ thuộc vào khóa của thực thể chủ.
2. **Quan hệ tự tham chiếu (recursive/unary relationship)**: các vai trò trong quan hệ thuộc cùng **một loại thực thể**, như nhân viên–người quản lý, môn học–môn tiên quyết, người dùng–người theo dõi.

Người học sẽ thực hành khóa chính ghép, khóa ngoại (kể cả khóa ngoại tham chiếu chính bảng), tính bắt buộc của quan hệ, `JOIN` có bí danh, truy vấn đệ quy và các kiểm soát không thể chỉ giải quyết bằng khóa ngoại.

## 1. Đọc yêu cầu nghiệp vụ trước khi thiết kế bảng

Khi chuyển ER sang SQL, cần trả lời các câu hỏi về **định danh**, **vai trò** và **bội số** (*cardinality*).

| Câu hỏi | Ví dụ | Tác động tới thiết kế |
|---|---|---|
| Mỗi hàng biểu diễn điều gì? | Một dòng hàng trong một đơn | Xác định loại thực thể cần ánh xạ |
| Có khóa độc lập không? | `line_no` chỉ duy nhất trong đơn | Cần khóa chủ cộng khóa bộ phận |
| Chủ là ai? | Đơn hàng chứa dòng hàng | Cần FK tới đơn hàng |
| Có bao nhiêu đối tượng tham gia quan hệ? | Một nhân viên có một quản lý trực tiếp, có nhiều cấp dưới | Chọn FK tự tham chiếu theo quan hệ 1–N |
| Hai đầu quan hệ có cùng kiểu thực thể không? | Nhân viên quản lý nhân viên | Dùng cùng một bảng với **hai vai trò** khác nhau |
| Quy tắc nào thuộc nhiều hàng? | Không được tồn tại chu trình quản lý | Cần kiểm tra bổ sung ngoài FK thông thường |
| Khi xóa một hàng, chuyện gì xảy ra? | Xóa đơn hàng, xóa người quản lý | Chọn chính sách xóa theo vòng đời nghiệp vụ |

Sơ đồ ER là mô hình **khái niệm**; bảng SQL là mô hình **logic/triển khai**. Một bản ánh xạ tốt cần giữ được ngữ nghĩa của ER bằng khóa, ràng buộc và các quy trình nghiệp vụ phù hợp. Không thể suy ra toàn bộ quy tắc chỉ từ việc vẽ mũi tên giữa các bảng.

## 2. Nguyên tắc ánh xạ thực thể yếu

### 2.1. Vì sao thực thể yếu cần khóa chủ?

Giả sử đơn hàng `ORDER` có khóa `order_id`. Dòng hàng `ORDER_LINE` có thuộc tính `line_no`, chỉ phân biệt các dòng **trong cùng một đơn**:

| order_id | line_no | product_code | quantity |
|---:|---:|---|---:|
| 1001 | 1 | KB01 | 2 |
| 1001 | 2 | MS01 | 1 |
| 1002 | 1 | MN01 | 3 |

`line_no = 1` không duy nhất trên toàn bộ bảng. Vì vậy, một hàng của `ORDER_LINE` được định danh bằng **(order_id, line_no)**.

- **Thực thể chủ (owner)**: `ORDER`, tự có khóa `order_id`.
- **Thực thể yếu (weak entity)**: `ORDER_LINE`, cần chủ để định danh.
- **Khóa bộ phận (partial key/discriminator)**: `line_no`, duy nhất trong phạm vi một chủ.
- **Quan hệ định danh (identifying relationship)**: liên kết với `ORDER` góp phần tạo định danh của `ORDER_LINE`.
- **Tham gia toàn phần ở phía yếu**: mọi dòng hàng phải thuộc về một đơn có thật.

Theo ký pháp Chen, thực thể yếu thường được vẽ bằng **chữ nhật kép** và quan hệ định danh bằng **hình thoi kép**. Khi triển khai thành bảng, điều quan trọng là nhìn thấy **thành phần khóa chủ ở khóa chính của con**, đồng thời có **khóa ngoại** tham chiếu chủ.

### 2.2. Quy tắc chuyển đổi

Với một thực thể yếu có một chủ:

1. Tạo bảng của **thực thể chủ** với khóa chính của nó.
2. Tạo bảng của **thực thể yếu** với các thuộc tính riêng.
3. Thêm **toàn bộ thành phần khóa chính của chủ** vào bảng yếu.
4. Đặt **khóa chính của bảng yếu = khóa của chủ + khóa bộ phận**.
5. Tạo **khóa ngoại** từ thành phần khóa chủ trong bảng yếu tới bảng chủ.
6. Quy định giá trị bắt buộc và chính sách xóa/cập nhật theo nghiệp vụ.

Diễn đạt dạng quan hệ:

```text
ORDER(
    order_id,
    ordered_at,
    status
)
PK: (order_id)

ORDER_LINE(
    order_id,
    line_no,
    product_code,
    quantity,
    unit_price
)
PK: (order_id, line_no)
FK: (order_id) -> ORDER(order_id)
```

Một khóa chính SQL không nhận giá trị `NULL`. Vì vậy, thành phần `order_id` nằm trong khóa chính ghép đã không thể thiếu; khóa ngoại còn bảo đảm tồn tại đơn hàng chủ.

### 2.3. Sơ đồ ER sau ánh xạ

```mermaid
erDiagram
    ORDERS ||--o{ ORDER_LINES : "định danh và sở hữu"
    ORDERS {
        bigint order_id PK
        date ordered_on
        varchar status
    }
    ORDER_LINES {
        bigint order_id PK, FK
        int line_no PK
        varchar product_code
        int quantity
        decimal unit_price
    }
```

Nhánh `o{` thể hiện đơn hàng có thể có **0 đến nhiều** dòng khi còn ở trạng thái nháp. Phía dòng hàng tham gia bắt buộc: mỗi dòng có đúng một đơn hàng chủ trong thiết kế này. Nếu nghiệp vụ quy định “đơn đã xác nhận phải có ít nhất một dòng”, đây là quy tắc **thêm vào** cần kiểm tra khi chuyển trạng thái; FK từ dòng về đơn không bảo đảm chủ luôn có con.

## 3. Ví dụ SQL hoàn chỉnh cho thực thể yếu

Ví dụ thực hành dùng **PostgreSQL** trong cơ sở dữ liệu trống. Các hệ quản trị khác có thể khác về cách tạo ID, sửa ràng buộc và thông báo lỗi.

### 3.1. Định nghĩa lược đồ

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED'))
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_code VARCHAR(30) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,

    CONSTRAINT order_lines_pk
        PRIMARY KEY (order_id, line_no),

    CONSTRAINT order_lines_order_fk
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
        ON DELETE CASCADE,

    CONSTRAINT order_lines_line_no_positive
        CHECK (line_no > 0),

    CONSTRAINT order_lines_quantity_positive
        CHECK (quantity > 0),

    CONSTRAINT order_lines_unit_price_nonnegative
        CHECK (unit_price >= 0)
);
```

Có hai ràng buộc khác nhau và đều cần thiết:

- `PRIMARY KEY (order_id, line_no)` ngăn hai dòng **cùng một đơn** có cùng số dòng.
- `FOREIGN KEY (order_id)` ngăn dòng tham chiếu **đơn hàng không tồn tại**.

`CHECK` xử lý giá trị trong một hàng; nó không thay thế khóa chính hoặc khóa ngoại.

Chính sách `ON DELETE CASCADE` chỉ để minh họa **xóa vật lý đơn nháp cùng dòng hàng**. Với đơn đã xác nhận hoặc cần giữ hồ sơ kế toán, hệ thực tế có thể cấm xóa vật lý và dùng trạng thái hủy để lưu lịch sử.

### 3.2. Thêm dữ liệu

```sql
INSERT INTO orders (order_id, ordered_on)
VALUES
    (1001, DATE '2026-12-01'),
    (1002, DATE '2026-12-02');

INSERT INTO order_lines
    (order_id, line_no, product_code, quantity, unit_price)
VALUES
    (1001, 1, 'KB01', 2, 350000),
    (1001, 2, 'MS01', 1, 180000),
    (1002, 1, 'MN01', 3, 2200000);
```

Hai dòng có `line_no = 1` hoàn toàn hợp lệ vì thuộc hai đơn khác nhau.

### 3.3. Tìm dòng bằng khóa đầy đủ

```sql
SELECT order_id, line_no, product_code, quantity, unit_price
FROM order_lines
WHERE order_id = 1001
  AND line_no = 1;
```

Kết quả chỉ có một dòng: `(1001, 1, 'KB01', 2, 350000.00)`. Truy vấn chỉ theo `line_no = 1` có thể trả nhiều dòng vì **khóa bộ phận không duy nhất toàn bảng**.

### 3.4. Truy vấn liên kết tới chủ

```sql
SELECT
    o.order_id,
    o.ordered_on,
    l.line_no,
    l.product_code,
    l.quantity * l.unit_price AS line_total
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.order_id = 1001
ORDER BY l.line_no;
```

Kết quả có hai dòng với `line_total` lần lượt là **700000** và **180000**. Nếu cần tổng đơn theo dữ liệu hiện có:

```sql
SELECT
    o.order_id,
    COALESCE(SUM(l.quantity * l.unit_price), 0) AS order_total
FROM orders AS o
LEFT JOIN order_lines AS l
    ON l.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id;
```

Tổng là **880000**. `LEFT JOIN` vẫn trả đơn hàng khi chưa có dòng; `COALESCE` đưa tổng rỗng về 0.

### 3.5. Kiểm thử lỗi ràng buộc

Hai câu lệnh sau **được dự kiến sẽ thất bại**; chạy riêng từng câu để quan sát thông báo lỗi:

```sql
-- Sai vì (1001, 1) đã có trong bảng.
INSERT INTO order_lines
    (order_id, line_no, product_code, quantity, unit_price)
VALUES (1001, 1, 'ALT01', 1, 100000);

-- Sai vì orders không có order_id = 9999.
INSERT INTO order_lines
    (order_id, line_no, product_code, quantity, unit_price)
VALUES (9999, 1, 'KB01', 1, 100000);
```

Lệnh đầu vi phạm `PRIMARY KEY`; lệnh sau vi phạm `FOREIGN KEY`. Nếu chạy trong một giao dịch tường minh PostgreSQL, lỗi có thể khiến giao dịch phải `ROLLBACK` trước khi thử lệnh tiếp theo.

## 4. Thực thể yếu nhiều cấp và khóa ngoại ghép

Sự phụ thuộc định danh có thể đi qua nhiều cấp:

- `BUILDING` có khóa `building_id`.
- `ROOM` chỉ có `room_no` duy nhất **trong một tòa nhà**.
- `SEAT` chỉ có `seat_no` duy nhất **trong một phòng**.

Ánh xạ:

```text
BUILDING: PK (building_id)
ROOM:     PK (building_id, room_no)
          FK (building_id) -> BUILDING
SEAT:     PK (building_id, room_no, seat_no)
          FK (building_id, room_no) -> ROOM
```

```mermaid
erDiagram
    BUILDINGS ||--o{ ROOMS : "có"
    ROOMS ||--o{ SEATS : "có"
    BUILDINGS {
        bigint building_id PK
    }
    ROOMS {
        bigint building_id PK, FK
        int room_no PK
    }
    SEATS {
        bigint building_id PK, FK
        int room_no PK, FK
        int seat_no PK
    }
```

SQL triển khai:

```sql
CREATE TABLE buildings (
    building_id BIGINT PRIMARY KEY
);

CREATE TABLE rooms (
    building_id BIGINT NOT NULL,
    room_no INTEGER NOT NULL CHECK (room_no > 0),
    PRIMARY KEY (building_id, room_no),
    FOREIGN KEY (building_id) REFERENCES buildings(building_id)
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

Nếu viết FK cho `SEATS` chỉ theo `room_no`, ta không thể phân biệt phòng 101 của tòa nhà A với phòng 101 của tòa nhà B. **Khóa ngoại ghép phải tham chiếu đủ bộ thuộc tính định danh của chủ được chọn**.

Một thực thể yếu cũng có thể có **khóa thay thế (surrogate key)** như `seat_id` nếu việc tham chiếu bên ngoài cần mã ổn định. Khi đó vẫn phải giữ `UNIQUE (building_id, room_no, seat_no)` nếu quy tắc nghiệp vụ quy định số ghế không trùng trong một phòng, cùng các FK bảo vệ chủ. Việc thêm ID tự sinh không làm mất đi quy tắc sở hữu trong nghiệp vụ.

## 5. Quan hệ tự tham chiếu là gì?

Một **quan hệ tự tham chiếu** (self-referencing, recursive hoặc unary relationship trong ER) có **các đầu tham gia là cùng một loại thực thể**, nhưng **vai trò** của các đầu khác nhau.

Ví dụ: “**Nhân viên A quản lý nhân viên B**”.

- A và B đều thuộc loại `EMPLOYEE`.
- A đóng vai **manager** (người quản lý).
- B đóng vai **subordinate** (người được quản lý).

Quan hệ này không đòi hỏi tạo hai bảng `MANAGERS` và `EMPLOYEES` nếu cả hai vai trò đều là nhân viên trong cùng tập thực thể. Thông thường, chỉ cần **một bảng `employees`** với FK tham chiếu trở lại bảng đó.

```mermaid
flowchart TB
    CEO["Nhân viên 1: Giám đốc"]
    MGR["Nhân viên 2: Trưởng nhóm"]
    DEV1["Nhân viên 3: Lập trình viên A"]
    DEV2["Nhân viên 4: Lập trình viên B"]
    CEO -->|"quản lý"| MGR
    MGR -->|"quản lý"| DEV1
    MGR -->|"quản lý"| DEV2
```

Đối với quan hệ tự tham chiếu, bắt buộc ghi rõ **vai trò, số lượng liên kết và chiều quan hệ**. Hai đầu cùng loại thực thể không có nghĩa chúng mang ý nghĩa đối xứng.

## 6. Ánh xạ quan hệ tự tham chiếu một–nhiều (1–N)

### 6.1. Quy tắc

Với quy tắc:

- Mỗi nhân viên có **tối đa một người quản lý trực tiếp**.
- Một người quản lý có thể quản lý **nhiều nhân viên**.
- Giám đốc cao nhất có thể **không có quản lý**.

Ánh xạ bằng cách thêm **FK tự tham chiếu** `manager_id` trên cùng bảng `employees`:

```text
EMPLOYEE(
    employee_id,
    full_name,
    manager_id
)
PK: (employee_id)
FK: (manager_id) -> EMPLOYEE(employee_id)
```

`manager_id` là thành phần nằm ở phía **N** (các nhân viên được quản lý). Nó có thể `NULL` nếu cho phép nhân viên cấp cao không có người quản lý.

### 6.2. Tạo bảng SQL

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    manager_id BIGINT,

    CONSTRAINT employees_manager_fk
        FOREIGN KEY (manager_id)
        REFERENCES employees(employee_id),

    CONSTRAINT employees_not_own_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

`FOREIGN KEY` kiểm tra rằng một `manager_id` khác `NULL` phải chỉ đến nhân viên đang tồn tại. `CHECK` chặn **một hàng tự quản lý chính mình**. Nhưng `CHECK` này **không chặn chu trình nhiều hàng** như A → B → C → A; sẽ xử lý ở phần sau.

Dữ liệu mẫu:

```sql
INSERT INTO employees (employee_id, full_name, manager_id)
VALUES (1, 'Giám đốc', NULL);

INSERT INTO employees (employee_id, full_name, manager_id)
VALUES
    (2, 'Trưởng nhóm', 1),
    (3, 'Lập trình viên A', 2),
    (4, 'Lập trình viên B', 2),
    (5, 'Chuyên viên tài chính', 1);
```

Chèn hàng cấp cao nhất trước giúp các FK tham chiếu đã tồn tại tại thời điểm thêm. Nếu cần dữ liệu có tham chiếu vòng trong giao dịch, một số hệ như PostgreSQL cung cấp tùy chọn hoãn kiểm tra FK được khai báo `DEFERRABLE`; tuy nhiên sơ đồ **cây quản lý đúng nghĩa** thường không nên có vòng.

### 6.3. Đọc nhân viên cùng tên người quản lý bằng self JOIN

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Điểm then chốt là **hai bí danh** `e` và `m`:

- `e` biểu diễn hàng giữ vai trò **nhân viên**.
- `m` biểu diễn hàng giữ vai trò **người quản lý**.

`LEFT JOIN` giữ cả giám đốc có `manager_id IS NULL`, với `manager_name` là `NULL`. Nếu dùng `INNER JOIN`, giám đốc không có quản lý sẽ bị loại khỏi kết quả.

Để tìm cấp dưới trực tiếp của người có mã 2:

```sql
SELECT employee_id, full_name
FROM employees
WHERE manager_id = 2
ORDER BY employee_id;
```

Truy vấn trả về nhân viên 3 và 4. Đây chỉ là **một cấp**; muốn lấy toàn bộ hậu duệ cần truy vấn đệ quy hoặc một mô hình lưu quan hệ phân cấp khác.

## 7. Truy vấn nhiều cấp bằng đệ quy

Với cấu trúc nhân viên có cấp quản lý, truy vấn thông thường với một lần `JOIN` chỉ lấy một bước. PostgreSQL hỗ trợ **`WITH RECURSIVE`** để đi qua nhiều cấp.

Ví dụ lấy toàn bộ cấp dưới của giám đốc (nhân viên 1), kèm độ sâu:

```sql
WITH RECURSIVE hierarchy AS (
    -- Gốc, độ sâu 0.
    SELECT
        employee_id,
        manager_id,
        full_name,
        0 AS depth,
        ARRAY[employee_id] AS visited
    FROM employees
    WHERE employee_id = 1

    UNION ALL

    -- Mở rộng tới những người có manager_id trỏ về nút đã thăm.
    SELECT
        e.employee_id,
        e.manager_id,
        e.full_name,
        h.depth + 1,
        h.visited || e.employee_id
    FROM employees AS e
    JOIN hierarchy AS h
      ON e.manager_id = h.employee_id
    WHERE NOT (e.employee_id = ANY(h.visited))
)
SELECT employee_id, full_name, depth
FROM hierarchy
ORDER BY depth, employee_id;
```

Kết quả với dữ liệu mẫu:

| employee_id | full_name | depth |
|---:|---|---:|
| 1 | Giám đốc | 0 |
| 2 | Trưởng nhóm | 1 |
| 5 | Chuyên viên tài chính | 1 |
| 3 | Lập trình viên A | 2 |
| 4 | Lập trình viên B | 2 |

Mảng `visited` lưu các ID trên đường đi để **tránh đi lặp vô hạn** nếu dữ liệu bị tạo thành chu trình. Với mô hình một người quản lý trực tiếp mỗi nhân viên, một cấu trúc phân cấp đúng không có chu trình. Với đồ thị tổng quát có nhiều đường tới cùng đỉnh, cần cân nhắc quy tắc loại trùng kết quả và chi phí truy vấn.

**Truy vấn đệ quy không thay thế ràng buộc cấm chu trình khi ghi.** Nó giúp đọc và có thể hỗ trợ kiểm tra dữ liệu, nhưng không tự ngăn ứng dụng tạo chu trình ở một thao tác cập nhật.

### Cân nhắc chỉ mục

Khóa chính thường có chỉ mục hỗ trợ tra cứu `employee_id`. Truy vấn tìm con thường xuyên theo `manager_id` có thể hưởng lợi từ chỉ mục:

```sql
CREATE INDEX idx_employees_manager
ON employees(manager_id);
```

Không mặc định mọi FK đều có chỉ mục ở phía bảng con. Việc thêm chỉ mục cần dựa trên kế hoạch thực thi và tải truy cập thực tế, vì chỉ mục có chi phí lưu trữ và cập nhật.

## 8. Tính toàn vẹn của quan hệ tự tham chiếu 1–N

### 8.1. Có quản lý hay không?

`manager_id` cho phép `NULL` nếu chấp nhận những người đứng đầu không có quản lý. Nếu nghiệp vụ yêu cầu mọi nhân viên đều có người quản lý, ta có thể cân nhắc `NOT NULL`, nhưng khi đó cần giải quyết **người đứng đầu cấp cao nhất** hoặc thay đổi mô hình. Không nên áp `NOT NULL` máy móc rồi tạo một nhân viên “quản lý chính mình” để lách lỗi; điều đó tạo chu trình và thường sai nghiệp vụ.

### 8.2. Xóa người quản lý

Một số tùy chọn FK cho `manager_id`:

| Chính sách | Tác động điển hình | Khi nào cân nhắc |
|---|---|---|
| `ON DELETE NO ACTION` (thường mặc định) | Ngăn xóa khi còn tham chiếu không được xử lý; thời điểm kiểm tra phụ thuộc định nghĩa FK | Muốn bắt buộc tổ chức lại nhân sự trước khi xóa |
| `ON DELETE SET NULL` | Cấp dưới mất quản lý trực tiếp, thành `manager_id = NULL` | Cho phép tạm thời chưa có quản lý và cần xử lý sau |
| `ON DELETE CASCADE` | Xóa nhân viên có thể kéo theo **xóa các cấp dưới**, thậm chí cả cây | Hiếm khi thích hợp với hồ sơ nhân sự thực tế |
| Xóa logic hoặc chuyển trạng thái | Giữ hồ sơ và lịch sử quan hệ theo quy tắc nghiệp vụ | Thường phù hợp khi cần kiểm toán |

Trong ví dụ trên, FK không khai báo `ON DELETE` nên áp dụng hành vi mặc định của PostgreSQL (`NO ACTION`). Để xóa người quản lý có cấp dưới, ứng dụng nên **chuyển cấp dưới tới quản lý mới** hoặc thực hiện một quy trình tổ chức lại phù hợp.

### 8.3. Chu trình quản lý

`CHECK (manager_id <> employee_id)` chỉ chặn **chu trình dài một cạnh**. Nó **không** chặn:

```text
Nhân viên 2 -> quản lý 3
Nhân viên 3 -> quản lý 2
```

Hai FK đều có thể hợp lệ vì nhân viên 2 và 3 đều tồn tại. Muốn cấu trúc là **cây hoặc rừng cây không chu trình**, phải có quy tắc bổ sung:

- Khi gán quản lý mới, kiểm tra người quản lý được chọn **không nằm trong tập cấp dưới** của chính nhân viên đang được chuyển.
- Thực hiện kiểm tra và cập nhật trong một **giao dịch** có kiểm soát đồng thời, vì hai giao dịch kiểm tra riêng rẽ rồi cập nhật có thể cùng tạo thành vòng.
- Có thể dùng cơ chế khóa, mức cô lập phù hợp hoặc thiết kế cấu trúc phân cấp chuyên biệt; nếu dùng trigger, cũng phải xét tình huống cập nhật đồng thời.

**Không nên khẳng định khóa ngoại tự tham chiếu mặc nhiên bảo đảm không có chu trình.**

## 9. Ánh xạ quan hệ tự tham chiếu một–một (1–1)

Một quan hệ tự tham chiếu có thể có quy tắc **mỗi người có tối đa một người hướng dẫn kèm cặp và mỗi người chỉ kèm tối đa một người** tại một thời điểm. Cả hai vai trò đều là nhân viên.

Có thể thêm FK `buddy_id` vào `employees` và áp `UNIQUE` cho cột này, nếu quan hệ **có hướng** (A được kèm bởi B) và muốn giới hạn một người kèm nhiều nhất một người.

Ví dụ bảng độc lập:

```sql
CREATE TABLE mentorship_pairs_one_to_one (
    mentee_id BIGINT PRIMARY KEY REFERENCES employees(employee_id),
    mentor_id BIGINT NOT NULL UNIQUE REFERENCES employees(employee_id),
    CHECK (mentee_id <> mentor_id)
);
```

Bảng này biểu diễn mỗi `mentee_id` tối đa xuất hiện một lần và mỗi `mentor_id` tối đa xuất hiện một lần **ở vai trò mentor**.

Tuy nhiên, nó **không** ngăn một nhân viên đồng thời là mentor trong một hàng và mentee trong hàng khác, cũng không tự bắt buộc “đôi bên phải đồng ý” hoặc “A kèm B thì B kèm A”. Những quy tắc đó phải được mô hình hóa rõ hơn nếu nghiệp vụ cần.

Nếu quan hệ là **đối xứng** (ví dụ kết bạn hai chiều), lưu một FK ở mỗi phía dễ dẫn tới thông tin mâu thuẫn. Với quan hệ đối xứng, một **bảng cặp có thứ tự chuẩn** thường dễ kiểm soát hơn (xem phần 11).

## 10. Ánh xạ quan hệ tự tham chiếu nhiều–nhiều (N–M)

Xét “**môn học A yêu cầu hoàn thành môn học B trước**”. Một môn có thể cần nhiều môn tiên quyết; một môn có thể là môn tiên quyết cho nhiều môn khác. Đây là quan hệ **N–M tự tham chiếu**, có hướng.

Mô hình cần:

- `COURSE` có khóa `course_id`.
- Bảng `COURSE_PREREQUISITE` gồm hai FK **đều tham chiếu bảng `COURSE`**, mỗi cột đóng vai trò khác nhau.
- Khóa chính ghép `(course_id, prerequisite_course_id)` ngăn khai báo trùng một cạnh.

```mermaid
flowchart LR
    DB["DB101: Cơ sở dữ liệu"] -->|"cần học trước"| SQL["SQL201: SQL nâng cao"]
    MATH["MATH100: Toán cơ sở"] -->|"cần học trước"| SQL
    SQL -->|"cần học trước"| DATA["DATA301: Kho dữ liệu"]
```

Trong sơ đồ minh họa, mũi tên thể hiện **thứ tự từ môn tiên quyết tới môn phụ thuộc**.

### 10.1. SQL tạo quan hệ N–M tự tham chiếu

```sql
CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    title VARCHAR(150) NOT NULL
);

CREATE TABLE course_prerequisites (
    course_id VARCHAR(20) NOT NULL,
    prerequisite_course_id VARCHAR(20) NOT NULL,

    PRIMARY KEY (course_id, prerequisite_course_id),

    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (prerequisite_course_id) REFERENCES courses(course_id),

    CHECK (course_id <> prerequisite_course_id)
);
```

Ở đây `course_id` là **môn cần điều kiện**, còn `prerequisite_course_id` là **môn phải học trước**. Nếu hoán đổi hai cột, ý nghĩa bị đảo. Khi một bảng tham chiếu hai lần tới cùng một bảng, **tên cột và vai trò** phải thật rõ ràng.

### 10.2. Chèn dữ liệu và truy vấn

```sql
INSERT INTO courses (course_id, title)
VALUES
    ('DB101', 'Cơ sở dữ liệu'),
    ('MATH100', 'Toán cơ sở'),
    ('SQL201', 'SQL nâng cao'),
    ('DATA301', 'Kho dữ liệu');

INSERT INTO course_prerequisites
    (course_id, prerequisite_course_id)
VALUES
    ('SQL201', 'DB101'),
    ('SQL201', 'MATH100'),
    ('DATA301', 'SQL201');
```

Lấy **môn tiên quyết trực tiếp** của SQL201:

```sql
SELECT
    c.course_id,
    c.title,
    p.course_id AS prerequisite_id,
    p.title AS prerequisite_title
FROM course_prerequisites AS cp
JOIN courses AS c ON c.course_id = cp.course_id
JOIN courses AS p ON p.course_id = cp.prerequisite_course_id
WHERE c.course_id = 'SQL201'
ORDER BY p.course_id;
```

Hai bí danh `c` và `p` đều trỏ về bảng `courses` nhưng giữ hai vai trò khác nhau. Kết quả gồm **DB101** và **MATH100**.

Để tìm **toàn bộ môn tiên quyết trực tiếp và gián tiếp** của DATA301:

```sql
WITH RECURSIVE needed AS (
    SELECT prerequisite_course_id
    FROM course_prerequisites
    WHERE course_id = 'DATA301'

    UNION

    SELECT cp.prerequisite_course_id
    FROM course_prerequisites AS cp
    JOIN needed AS n ON cp.course_id = n.prerequisite_course_id
)
SELECT c.course_id, c.title
FROM needed AS n
JOIN courses AS c ON c.course_id = n.prerequisite_course_id
ORDER BY c.course_id;
```

`UNION` loại các ID trùng trong tập kết quả đệ quy; truy vấn này sẽ dừng với **số môn hữu hạn**, kể cả khi dữ liệu bất ngờ có chu trình. Kết quả gồm `SQL201`, `DB101` và `MATH100`. Tuy nhiên, `UNION` không tự loại vấn đề chu trình khỏi **dữ liệu lưu**.

### 10.3. Tránh chu trình môn tiên quyết

Ràng buộc `CHECK (course_id <> prerequisite_course_id)` chặn một môn yêu cầu **chính nó**. Nhưng không chặn vòng dài hơn:

```text
A cần B
B cần C
C cần A
```

Hai FK đều có thể hợp lệ nếu các môn tồn tại. Nếu nghiệp vụ yêu cầu đồ thị môn tiên quyết **không chu trình** (*directed acyclic graph, DAG*), cần:

1. Khi thêm cạnh `A → B` (A cần B), kiểm tra rằng **B chưa có chuỗi tiên quyết dẫn ngược về A**.
2. Chặn cập nhật tạo vòng trong **một giao dịch** kiểm soát ghi đồng thời.
3. Dùng truy vấn đệ quy hoặc cấu trúc hỗ trợ tính toán quan hệ đạt tới (*reachability*) nếu cần, kèm chiến lược khóa/cô lập phù hợp.

Chỉ chạy truy vấn kiểm tra trước khi ghi **không đủ an toàn khi có nhiều giao dịch đồng thời**, vì kết quả kiểm tra có thể không còn đúng tại thời điểm chốt. Đây là trường hợp cần kết hợp thiết kế quan hệ với giao dịch và kiểm soát đồng thời.

## 11. Quan hệ có hướng và vô hướng giữa hai hàng cùng bảng

Không phải mọi quan hệ tự tham chiếu đều có hướng:

- **Có hướng:** A quản lý B; A theo dõi B; môn A cần môn B.
- **Vô hướng/đối xứng:** A và B là bạn bè (nếu hệ thống coi quan hệ kết bạn là hai chiều).

Với quan hệ có hướng `FOLLOW(user_id, follows_user_id)`, hai cặp `(A, B)` và `(B, A)` thể hiện **hai hành vi khác nhau**; có thể cùng tồn tại.

Với quan hệ bạn bè đối xứng, `(A, B)` và `(B, A)` thường thể hiện **cùng một quan hệ**. Một cách tránh ghi trùng bằng SQL PostgreSQL là lưu **cặp theo thứ tự chuẩn**, ví dụ `user_low_id < user_high_id`:

```sql
CREATE TABLE app_users (
    user_id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

CREATE TABLE friendships (
    user_low_id BIGINT NOT NULL REFERENCES app_users(user_id),
    user_high_id BIGINT NOT NULL REFERENCES app_users(user_id),

    PRIMARY KEY (user_low_id, user_high_id),
    CHECK (user_low_id < user_high_id)
);
```

Ứng dụng chuẩn hóa cặp trước khi ghi bằng cách đặt ID nhỏ vào `user_low_id`. Với hai ID số, có thể tạo từ `LEAST(a, b)` và `GREATEST(a, b)` ở PostgreSQL; sau đó `CHECK` chặn cặp đảo thứ tự và tự kết bạn, PK chặn trùng.

Ví dụ lấy bạn của người dùng 10 ở cả hai phía:

```sql
SELECT
    CASE
        WHEN user_low_id = 10 THEN user_high_id
        ELSE user_low_id
    END AS friend_id
FROM friendships
WHERE user_low_id = 10 OR user_high_id = 10
ORDER BY friend_id;
```

Nếu nghiệp vụ yêu cầu **lời mời kết bạn có trạng thái chờ, đồng ý hoặc từ chối**, có thể cần các thuộc tính trạng thái, vai trò người gửi và quy trình chuyển trạng thái. Cấu trúc cặp chuẩn chỉ giải quyết **định danh một quan hệ vô hướng đã tồn tại**.

## 12. Bảng quy tắc ánh xạ theo bội số và vai trò

| Mô hình ER | Cách biểu diễn quan hệ thường gặp | Khóa và ràng buộc đáng chú ý |
|---|---|---|
| **Thực thể yếu** với khóa bộ phận | Bảng con chứa khóa chủ và thuộc tính riêng | PK = khóa chủ + khóa bộ phận; FK tới chủ; tham gia bắt buộc |
| **Tự tham chiếu 1–N** | Cột FK tham chiếu chính bảng ở phía nhiều | Ví dụ `manager_id REFERENCES employees(employee_id)`; `NULL` nếu cho phép gốc |
| **Tự tham chiếu 1–1 có hướng** | FK tự tham chiếu có `UNIQUE` hoặc bảng cặp riêng | Xem tính bắt buộc, tránh tự nối, vai trò khác nhau |
| **Tự tham chiếu N–M có hướng** | Bảng liên kết với **hai FK cùng tham chiếu một bảng** | PK ghép theo hai vai trò; kiểm tra cặp trùng và tự nối |
| **Tự tham chiếu đối xứng** | Bảng cặp chuẩn hóa theo thứ tự hoặc cơ chế tương đương | Chặn hai chiều trùng và cặp một người với chính mình |
| **Chuỗi phụ thuộc qua nhiều cấp** | Nhiều bảng yếu nối tiếp hoặc quan hệ tự tham chiếu | FK ghép đầy đủ; kiểm tra chu trình nếu yêu cầu không vòng |

Các cách trên là **mẫu thông dụng**, không phải cách ánh xạ duy nhất. Ví dụ, quan hệ tự tham chiếu nhiều–nhiều có thể có thuộc tính riêng như `assigned_on`, `relationship_type`, hoặc `created_by`, lúc đó chúng thuộc **bảng liên kết**.

### Kiểm tra số lượng trước khi đặt UNIQUE

Một sai lầm phổ biến là đặt `UNIQUE (manager_id)` ở bảng `employees`. Điều này khiến **mỗi người quản lý chỉ được có tối đa một cấp dưới**, vô tình biến quan hệ 1–N thành 1–1. Với quan hệ nhiều–một từ nhân viên sang quản lý, `manager_id` **được phép lặp**.

Ngược lại, trong bảng `mentorship_pairs_one_to_one`, `mentor_id UNIQUE` là có chủ đích vì mỗi người hướng dẫn chỉ kèm **tối đa một người**. Ràng buộc phải phản ánh **bội số đã mô hình hóa**, không phải thói quen sử dụng chỉ mục.

## 13. Hai kiểu quan hệ có thể xuất hiện cùng nhau

Xét hệ thống lưu công việc dạng phân cấp và danh sách các bước của công việc:

- `TASK` có `task_id` là khóa độc lập.
- Một `TASK` có thể có `parent_task_id` trỏ tới một `TASK` khác: **tự tham chiếu 1–N**.
- Mỗi `TASK_STEP` được định danh bởi `(task_id, step_no)`: **thực thể yếu** của `TASK`.

```mermaid
erDiagram
    TASKS ||--o{ TASKS : "chứa nhiệm vụ con"
    TASKS ||--o{ TASK_STEPS : "có bước"
    TASKS {
        bigint task_id PK
        bigint parent_task_id FK
        varchar task_name
    }
    TASK_STEPS {
        bigint task_id PK, FK
        int step_no PK
        varchar instruction
    }
```

SQL:

```sql
CREATE TABLE tasks (
    task_id BIGINT PRIMARY KEY,
    parent_task_id BIGINT REFERENCES tasks(task_id),
    task_name VARCHAR(100) NOT NULL,
    CHECK (parent_task_id IS NULL OR parent_task_id <> task_id)
);

CREATE TABLE task_steps (
    task_id BIGINT NOT NULL REFERENCES tasks(task_id),
    step_no INTEGER NOT NULL CHECK (step_no > 0),
    instruction VARCHAR(500) NOT NULL,
    PRIMARY KEY (task_id, step_no)
);
```

Hai mối quan hệ hoạt động khác nhau:

- `tasks.parent_task_id` **không tham gia khóa chính** `tasks.task_id`: nó chỉ là FK tự tham chiếu để xây cây nhiệm vụ; mỗi nhiệm vụ vẫn có ID riêng.
- `task_steps.task_id` **tham gia khóa chính ghép** của bảng bước: bản thân số bước chỉ có ý nghĩa trong phạm vi một nhiệm vụ chủ.

Đây cũng là ví dụ cho thấy **bảng có FK trỏ về một bảng khác**, **bảng có FK trỏ về chính mình**, và **thực thể yếu** là các đặc trưng cần phân biệt ở cấp mô hình.

### Truy vấn vừa đệ quy vừa lấy thực thể yếu

Có thể lấy các bước thuộc một nhiệm vụ và toàn bộ nhiệm vụ con của nó:

```sql
WITH RECURSIVE subtree AS (
    SELECT task_id, parent_task_id, 0 AS depth
    FROM tasks
    WHERE task_id = 50

    UNION ALL

    SELECT child.task_id, child.parent_task_id, parent.depth + 1
    FROM tasks AS child
    JOIN subtree AS parent
      ON child.parent_task_id = parent.task_id
)
SELECT
    t.task_id,
    t.depth,
    s.step_no,
    s.instruction
FROM subtree AS t
LEFT JOIN task_steps AS s ON s.task_id = t.task_id
ORDER BY t.depth, t.task_id, s.step_no;
```

Truy vấn này giả định **cây nhiệm vụ không có chu trình**; nếu ứng dụng cho phép vòng, `UNION ALL` có thể tiếp tục lặp cho đến khi bị ngắt hoặc cạn tài nguyên. Trong hệ sản xuất, cần chặn chu trình khi ghi hoặc dùng truy vấn có cơ chế theo dõi đường đi như ví dụ `employees` ở phần 7.

`LEFT JOIN` giữ nhiệm vụ không có bước nào, hữu ích khi báo cáo cây đang ở trạng thái nháp.

## 14. Ràng buộc mà PK, FK và CHECK chưa bao quát

Khi thiết kế lược đồ, cần biết giới hạn của cơ chế được chọn:

| Yêu cầu | PK/FK/CHECK thông thường đã đủ? | Hướng bổ sung |
|---|---|---|
| Một dòng hàng phải thuộc đơn có thật | **Có**: FK bắt buộc tới đơn | `NOT NULL`, FK và khóa chính phù hợp |
| Số dòng không trùng trong một đơn | **Có**: PK/UNIQUE ghép | `PRIMARY KEY (order_id, line_no)` |
| Một người không tự quản lý chính mình | **Có**: CHECK trên cùng hàng | `CHECK (manager_id <> employee_id)` kèm xử lý `NULL` |
| Không có vòng A → B → C → A trong cây | **Chưa** | Kiểm tra đường đi và kiểm soát ghi đồng thời |
| Một đơn đã xác nhận có ít nhất một dòng | **Chưa** | Kiểm tra khi chuyển trạng thái trong giao dịch |
| Hai giao dịch không cùng cấp `line_no` mới | PK ngăn lưu trùng; **chưa** bảo đảm cả hai thao tác đều thành công | Cấp số có điều phối hoặc bắt lỗi và retry |
| Chuyển chủ mà vẫn giữ cùng định danh của đối tượng | Tùy cách chọn khóa | Cân nhắc ID ổn định và `UNIQUE` trên định danh nghiệp vụ |
| Xóa người quản lý không làm mất hồ sơ cấp dưới | Tùy chính sách FK | `NO ACTION`, `SET NULL`, chuyển quản lý, xóa logic |

### Ví dụ cạnh tranh khi sinh khóa bộ phận

Nếu hai phiên đồng thời thực hiện:

```sql
SELECT COALESCE(MAX(line_no), 0) + 1
FROM order_lines
WHERE order_id = 1001;
```

cả hai có thể cùng nhận số 3. `PRIMARY KEY (order_id, line_no)` sẽ từ chối một lần chèn trùng, nhưng **không tự cấp lại số mới** cho giao dịch bị lỗi. Cần cơ chế cấp số theo chủ, giao dịch với khóa thích hợp, hoặc retry có giới hạn.

Điều quan trọng là phân biệt **bảo vệ tính toàn vẹn cuối cùng** với **bảo đảm nghiệp vụ chạy thành công khi có cạnh tranh**.

## 15. Chỉ mục và hiệu năng của hai kiểu ánh xạ

### Thực thể yếu

Khóa chính `(order_id, line_no)` thường được hỗ trợ bằng chỉ mục duy nhất ở các RDBMS phổ biến. Trong PostgreSQL, chỉ mục B-tree nhiều cột có thể hỗ trợ truy vấn lọc theo cột đầu `order_id` và lọc theo cả hai cột:

```sql
SELECT * FROM order_lines WHERE order_id = 1001;
SELECT * FROM order_lines WHERE order_id = 1001 AND line_no = 2;
```

Khóa ghép dài có thể tăng kích thước chỉ mục và FK ở bảng khác tham chiếu. Đối với mô hình có nhiều cấp hoặc đối tượng bị chuyển chủ thường xuyên, nên đánh giá việc dùng surrogate key mà vẫn giữ ràng buộc duy nhất nghiệp vụ.

### Quan hệ tự tham chiếu

Bảng `employees` có khóa chính `employee_id`; truy vấn từ nhân viên tới quản lý tra khóa chính. Ngược lại, truy vấn từ quản lý tới cấp dưới lọc `manager_id` và có thể cần chỉ mục bổ sung.

Bảng `course_prerequisites` có PK `(course_id, prerequisite_course_id)` phù hợp để lấy danh sách môn tiên quyết của một môn. Để tìm “môn nào đang phụ thuộc vào DB101”, có thể cân nhắc:

```sql
CREATE INDEX idx_course_prerequisites_reverse
ON course_prerequisites(prerequisite_course_id);
```

Không thể kết luận một chỉ mục luôn được dùng hoặc luôn cải thiện hiệu năng; cần kiểm tra `EXPLAIN`, kích thước dữ liệu, độ chọn lọc, tần suất đọc/ghi và hành vi cụ thể của RDBMS.

### Khi dữ liệu phân cấp rất lớn

Mô hình **adjacency list** với `parent_id`/`manager_id` dễ cập nhật và dễ hiểu, nhưng việc duyệt nhiều cấp có thể tốn chi phí ở cây sâu và truy vấn lặp lại nhiều. Có thể đánh giá:

- **Closure table**: lưu trước các cặp tổ tiên–hậu duệ; đọc quan hệ nhiều cấp nhanh hơn trong một số tải nhưng cập nhật phức tạp hơn.
- **Materialized path**: lưu đường đi của nút; thuận tiện tra toàn bộ nhánh, nhưng di chuyển nhánh phải cập nhật đường đi.
- **Nested sets**: mã hóa khoảng thứ tự; phù hợp một số kiểu đọc nhưng cập nhật cây có thể tốn kém.
- **Graph database**: có thể có lợi khi quan hệ nhiều loại và thao tác duyệt đường đi phức tạp.

Đây là các lựa chọn dựa trên **tải công việc**; không có phương án thắng tuyệt đối.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng sửa |
|---|---|---|
| Dùng `line_no` làm PK toàn bảng `order_lines` | Không cho phép hai đơn cùng có dòng số 1 | PK ghép `(order_id, line_no)` |
| Chỉ thêm `order_id` vào bảng yếu mà không tạo FK | Có thể lưu dòng hàng mồ côi | Tạo FK tới bảng chủ |
| Dùng khóa chủ + khóa bộ phận nhưng không bảo vệ duy nhất | Có thể trùng định danh nghiệp vụ | Khai báo PK/UNIQUE ghép |
| Lập hai bảng riêng `managers` và `employees` cho cùng loại thực thể mà không có lý do nghiệp vụ | Dễ nhân đôi thông tin nhân viên | Dùng một bảng, FK tự tham chiếu có vai trò rõ |
| `JOIN employees` với chính nó mà không phân biệt bí danh | Dễ viết sai điều kiện hoặc khó hiểu vai trò | Dùng bí danh `e`, `m` |
| Dùng `INNER JOIN` khi cần giữ nhân viên gốc | Mất hàng không có quản lý | Dùng `LEFT JOIN` |
| Thêm `UNIQUE(manager_id)` cho quan hệ quản lý 1–N | Mỗi quản lý bị giới hạn một cấp dưới | Không ép duy nhất FK ở phía N |
| Chặn `employee_id = manager_id` rồi cho rằng cây không có chu trình | Vòng dài vẫn có thể tồn tại | Kiểm tra đường đi và quản lý đồng thời |
| Tự coi hai chiều của kết bạn là hai bản ghi độc lập | Quan hệ đối xứng bị nhân đôi | Chuẩn hóa thứ tự cặp hoặc cơ chế tương đương |
| Dùng `ON DELETE CASCADE` cho toàn bộ cây nhân viên | Có thể xóa dây chuyền dữ liệu quan trọng | Thiết kế chính sách xóa theo vòng đời |
| Dùng `MAX(line_no) + 1` mà không xử lý tranh chấp | Các phiên cùng cấp một số | Khóa/giao dịch hoặc retry |
| Bỏ một cột khi JOIN bằng khóa ngoại ghép | Có thể nối sang nhầm chủ | Nối đủ các thành phần FK |

## 17. Quy trình kiểm tra mô hình trước khi triển khai

Với mỗi thực thể yếu hoặc quan hệ tự tham chiếu, có thể rà soát theo trình tự:

1. **Phát biểu quy tắc bằng ngôn ngữ nghiệp vụ.** “Dòng số 1 chỉ duy nhất trong một đơn”; “mỗi nhân viên có tối đa một quản lý trực tiếp”.
2. **Ghi rõ vai trò hai đầu quan hệ.** Tách `manager`/`subordinate` và `course`/`prerequisite`; đừng chỉ ghi “liên quan tới”.
3. **Xác định khóa và bội số.** Khóa bộ phận, khóa chủ, 1–1, 1–N hay N–M; quan hệ có hướng hay đối xứng.
4. **Lập bảng và FK.** Bảng yếu nhận khóa chủ; quan hệ tự tham chiếu 1–N đặt FK trên cùng bảng; N–M dùng bảng liên kết.
5. **Đặt PK/UNIQUE/NOT NULL/CHECK phù hợp.** Bảo vệ đúng phạm vi duy nhất, giá trị bắt buộc và điều kiện trong hàng.
6. **Đánh giá điều kiện vượt quá ràng buộc thông thường.** Chu trình, số lượng con tối thiểu, giới hạn nghiệp vụ nhiều hàng, sinh ID đồng thời.
7. **Xác định vòng đời.** Khi xóa/chuyển chủ, xóa người quản lý hoặc đổi liên kết, dữ liệu con phải được xử lý thế nào?
8. **Thử tình huống biên và đo truy vấn.** Hai chủ có cùng khóa bộ phận; một nhân viên gốc; hai người đổi quản lý cùng lúc; cây nhiều cấp; truy vấn ngược theo FK.

Mô hình ER tốt là bản mô tả **có thể chuyển thành ràng buộc và thao tác dữ liệu có thể kiểm chứng**, chứ không chỉ là sơ đồ đẹp.

## 18. Bài tập tự kiểm tra

### Bài 1. Ánh xạ thực thể yếu

Một khách sạn có nhiều phòng. Mã phòng `room_no` chỉ duy nhất **trong một khách sạn**. Bảng `HOTELS` có `hotel_id` duy nhất toàn hệ thống.

**Yêu cầu:** Đề xuất bảng `ROOMS` gồm `hotel_id`, `room_no`, `capacity`; khai báo PK, FK và điều kiện sức chứa dương.

**Một đáp án:**

```sql
CREATE TABLE hotels (
    hotel_id BIGINT PRIMARY KEY
);

CREATE TABLE hotel_rooms (
    hotel_id BIGINT NOT NULL,
    room_no VARCHAR(10) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    PRIMARY KEY (hotel_id, room_no),
    FOREIGN KEY (hotel_id) REFERENCES hotels(hotel_id)
);
```

**Giải thích:** `room_no` là khóa bộ phận; `(hotel_id, room_no)` là định danh đầy đủ; FK bảo đảm phòng thuộc khách sạn có thật.

### Bài 2. Phân loại quan hệ tự tham chiếu

Một người dùng có thể theo dõi nhiều người và được nhiều người theo dõi. Cả hai đầu là người dùng.

**Câu hỏi:** Đây là 1–N hay N–M? Nên đặt FK tự tham chiếu trên `users` hay tạo bảng liên kết?

**Gợi ý đáp án:** Đây là **N–M có hướng**. Nên có bảng `follows(follower_id, followed_id)` với hai FK tới `users(user_id)`, PK `(follower_id, followed_id)` và `CHECK (follower_id <> followed_id)` nếu không cho tự theo dõi.

### Bài 3. Đọc kết quả self JOIN

Trong bảng `employees`, ba hàng là:

```text
employee_id | full_name | manager_id
----------- | --------- | ----------
1           | An        | NULL
2           | Bình      | 1
3           | Chi       | 2
```

Chạy:

```sql
SELECT e.full_name AS employee, m.full_name AS manager
FROM employees AS e
LEFT JOIN employees AS m ON m.employee_id = e.manager_id
ORDER BY e.employee_id;
```

**Đáp án:** `(An, NULL)`, `(Bình, An)`, `(Chi, Bình)`. Dùng `LEFT JOIN` giữ cả An, người không có quản lý.

### Bài 4. Tìm ràng buộc còn thiếu

Một bảng `course_prerequisites(course_id, prerequisite_course_id)` có hai FK tới `courses(course_id)` và `PRIMARY KEY (course_id, prerequisite_course_id)`.

**Câu hỏi:** Hai FK và PK đã ngăn môn A yêu cầu chính A hoặc chu trình A → B → C → A chưa?

**Gợi ý đáp án:** **Chưa.** Có thể thêm `CHECK (course_id <> prerequisite_course_id)` để cấm cạnh tự nối; các chu trình dài hơn vẫn cần kiểm soát đường đi và cập nhật đồng thời.

### Bài 5. Phân biệt thực thể yếu và quan hệ tự tham chiếu

Cho hai bảng:

```sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    parent_category_id BIGINT REFERENCES categories(category_id)
);

CREATE TABLE category_labels (
    category_id BIGINT NOT NULL REFERENCES categories(category_id),
    label_no INTEGER NOT NULL,
    label_text VARCHAR(100) NOT NULL,
    PRIMARY KEY (category_id, label_no)
);
```

**Yêu cầu:** Trong mô hình này, đâu là quan hệ tự tham chiếu, đâu là thực thể yếu?

**Gợi ý đáp án:** `categories.parent_category_id` biểu diễn **quan hệ tự tham chiếu 1–N** giữa các danh mục; `category_labels` là triển khai phù hợp của **thực thể yếu** định danh bởi `(category_id, label_no)`.

### Bài 6. Phân tích giao dịch

Hai người cùng thêm dòng mới vào đơn 1001 và đều tính `MAX(line_no) + 1`.

**Câu hỏi:** Điều gì có thể xảy ra dù bảng đã có khóa chính ghép? Nên xử lý thế nào?

**Gợi ý đáp án:** Hai giao dịch có thể chọn cùng số dòng; một giao dịch bị từ chối vì trùng PK. PK bảo vệ dữ liệu, nhưng ứng dụng cần **cấp số có điều phối** hoặc **retry có kiểm soát** sau xung đột.

## 19. Ghi nhớ

- **Ánh xạ thực thể yếu:** bảng yếu chứa khóa chủ, khóa bộ phận; khóa chính thường là **tổ hợp hai phần**, và FK tham chiếu về chủ. Có thể dùng mã thay thế nếu vẫn giữ các ràng buộc duy nhất và phụ thuộc nghiệp vụ.
- **Ánh xạ tự tham chiếu 1–N:** một bảng có FK tới **chính bảng đó**; các bí danh `JOIN` diễn đạt vai trò người quản lý và cấp dưới. `NULL` ở FK có thể đại diện nút gốc.
- **Ánh xạ tự tham chiếu N–M:** bảng liên kết có **hai FK tới cùng bảng**, phân biệt vai trò và hướng; dùng PK ghép ngăn ghi trùng cạnh.
- **Định danh, tham chiếu và cấu trúc không chu trình là ba vấn đề khác nhau**: PK/FK bảo vệ các quy tắc trực tiếp, nhưng chu trình dài và các điều kiện nhiều hàng đòi hỏi cơ chế bổ sung có xét giao dịch đồng thời.
- **Chọn chính sách xóa, chỉ mục và cách truy vấn từ nghiệp vụ thực tế** để vừa giữ toàn vẹn dữ liệu vừa đáp ứng nhu cầu kết nối và vận hành kho dữ liệu.

Nắm vững hai kiểu ánh xạ này giúp chuyển sơ đồ ER sang SQL chính xác, xây dựng mô hình phân cấp và liên kết dữ liệu đáng tin cậy, đồng thời nhận biết những giới hạn mà ràng buộc SQL thông thường chưa đủ giải quyết.

