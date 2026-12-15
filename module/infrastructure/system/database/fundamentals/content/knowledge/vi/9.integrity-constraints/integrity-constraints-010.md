# Thời điểm kiểm tra ràng buộc và giới hạn phụ thuộc hệ quản trị

Giả sử hệ thống quản lý đào tạo có hai bảng: `departments` (khoa) và `employees` (nhân viên). Mỗi nhân viên phải thuộc một khoa đã tồn tại. Nhóm lập trình cần nhập một lô dữ liệu mới, nhưng dữ liệu đầu vào lại liệt kê **nhân viên trước khi liệt kê khoa**.

Nếu cơ sở dữ liệu kiểm tra khóa ngoại ngay khi thêm nhân viên, lệnh đầu tiên sẽ thất bại. Nếu hệ quản trị cho phép **hoãn kiểm tra (defer)** đến cuối giao dịch, ứng dụng có thể chèn nhân viên trước, chèn khoa sau rồi xác nhận giao dịch khi mọi mối quan hệ đều hợp lệ.

Đây là lý do việc biết **có những ràng buộc gì** vẫn chưa đủ. Ta còn cần biết **ràng buộc được kiểm tra vào lúc nào**, **ai quyết định thời điểm đó** và **hệ quản trị đang dùng có hỗ trợ cơ chế tương ứng hay không**.

Bài học thuộc phần **Ràng buộc toàn vẹn** của nền tảng cơ sở dữ liệu. Nội dung kết nối thiết kế bảng, khóa chính/khóa ngoại, `CHECK`, `UNIQUE` với SQL, giao dịch, truy cập đồng thời, di chuyển dữ liệu và vận hành nhiều hệ quản trị như PostgreSQL, MySQL, SQLite và SQL Server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **kiểm tra ngay (immediate)** và **kiểm tra hoãn (deferred)**.
- Phân biệt thời điểm **thực thi từng thao tác**, **kết thúc câu lệnh SQL** và **xác nhận giao dịch bằng `COMMIT`**.
- Nhận biết những loại ràng buộc có thể hoãn trong PostgreSQL và những giới hạn quan trọng của MySQL, SQLite và SQL Server.
- Hiểu vì sao `INSERT` thành công chưa chắc đồng nghĩa một giao dịch có ràng buộc hoãn sẽ `COMMIT` thành công.
- Chọn cách thiết kế luồng nhập dữ liệu, đổi giá trị duy nhất và thêm ràng buộc vào bảng có dữ liệu cũ.
- Xử lý lỗi toàn vẹn an toàn trong môi trường có nhiều giao dịch chạy đồng thời.

## 2. Ôn lại: ràng buộc toàn vẹn bảo vệ điều gì?

**Ràng buộc toàn vẹn (integrity constraint)** là quy tắc mà hệ quản trị cơ sở dữ liệu sử dụng để từ chối hoặc giới hạn các thay đổi làm dữ liệu vi phạm điều kiện đã khai báo.

| Ràng buộc | Quy tắc thường bảo vệ | Ví dụ |
|---|---|---|
| `PRIMARY KEY` | Một hàng có định danh duy nhất và các thành phần khóa không `NULL`. | Mỗi sinh viên có một `student_id` riêng. |
| `UNIQUE` | Không trùng giá trị hoặc tổ hợp giá trị theo ngữ nghĩa so sánh và `NULL` của hệ quản trị. | Mã học phần `course_code` phải duy nhất. |
| `NOT NULL` | Thuộc tính bắt buộc có giá trị. | `employees.full_name` không được thiếu. |
| `FOREIGN KEY` | Giá trị tham chiếu phải có quan hệ hợp lệ với khóa được tham chiếu, theo quy tắc khóa ngoại. | `employees.department_id` trỏ tới một khoa tồn tại. |
| `CHECK` | Giá trị/hàng phải thỏa biểu thức kiểm tra được khai báo. | `quantity > 0` hoặc `price >= 0`. |

Ví dụ một bảng hàng hóa:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);
```

Ở đây DBMS có thể ngăn mã hàng trùng, thiếu giá và giá âm. Tuy nhiên, câu SQL trên **chưa nói được mọi thứ về thời điểm kiểm tra**. Khi có nhiều bước cập nhật, câu hỏi là: liệu hệ thống có cho phép một trạng thái **tạm thời chưa hợp lệ bên trong giao dịch** nhưng bảo đảm trạng thái cuối cùng hợp lệ hay không?

Ngoài ra, ràng buộc có phạm vi giới hạn. Chẳng hạn `CHECK (stock >= 0)` giúp ngăn lưu tồn kho âm, nhưng không tự định nghĩa đầy đủ luồng đặt hàng, giữ hàng, thanh toán và hoàn đơn. Những quy tắc liên quan nhiều bảng, nhiều thời điểm hoặc nhiều dịch vụ cần thiết kế bổ sung.

## 3. Ba mốc thời gian dễ nhầm lẫn

Trong quá trình thực thi giao dịch, cần phân biệt ít nhất ba mốc:

1. **Trong khi thực thi một câu lệnh:** DBMS đang xử lý các hàng hoặc thay đổi cụ thể. Một số kiểm tra có thể diễn ra ngay khi DBMS xử lý một hàng.
2. **Khi câu lệnh hoàn tất:** một số hệ quản trị kiểm tra điều kiện khi trạng thái sau cả câu lệnh đã được xác định.
3. **Khi giao dịch kết thúc:** các ràng buộc được phép hoãn có thể đợi cho tới `COMMIT`; nếu không hợp lệ, giao dịch không được xác nhận.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant DB as DBMS
    App->>DB: BEGIN
    App->>DB: INSERT / UPDATE thứ nhất
    Note over DB: Kiểm tra ngay có thể diễn ra ở đây
    App->>DB: INSERT / UPDATE thứ hai
    App->>DB: COMMIT
    Note over DB: Kiểm tra các ràng buộc đang được hoãn
    alt Tất cả điều kiện hợp lệ
        DB-->>App: COMMIT thành công
    else Còn vi phạm
        DB-->>App: Lỗi, giao dịch không được xác nhận
    end
```

**Không nên đồng nhất “immediate” với đúng một mốc kiểm tra cho mọi DBMS.** Theo ngữ nghĩa chuẩn SQL, nhiều kiểm tra immediate được mô tả tại ranh giới câu lệnh; nhưng các engine có thể kiểm tra sớm hơn trong quá trình xử lý hàng. Ví dụ, PostgreSQL kiểm tra một số ràng buộc `UNIQUE` **không deferrable** ngay trong quá trình thêm hoặc sửa hàng, chứ không luôn đợi đến cuối câu lệnh.

### 3.1. Kiểm tra ngay (immediate)

Một ràng buộc ở chế độ **immediate** không cho phép ứng dụng hoàn tất câu lệnh hoặc thao tác vi phạm theo ngữ nghĩa mà DBMS áp dụng.

Hãy hình dung:

```text
BEGIN
  Chèn nhân viên tham chiếu department_id = 10
  Chèn khoa department_id = 10
COMMIT
```

Nếu khóa ngoại được kiểm tra ngay tại lệnh chèn nhân viên, lệnh đầu tiên bị từ chối vì khoa 10 chưa tồn tại. DBMS **không nhìn trước** để biết lệnh tiếp theo sẽ bổ sung khoa đó.

Cách tránh lỗi đơn giản nhất là **chèn bản ghi cha trước rồi mới chèn bản ghi con**, nếu quy trình cho phép. Khi thứ tự xử lý không thể đổi hoặc khi có vòng tham chiếu, cần cân nhắc các cơ chế khác.

### 3.2. Kiểm tra hoãn (deferred)

Một số hệ quản trị cho phép khai báo một số ràng buộc là **deferrable**. Khi được đặt ở chế độ **deferred**, ràng buộc có thể chưa cần thỏa ở từng bước trung gian nhưng phải thỏa tại thời điểm xác nhận giao dịch.

Ví dụ:

```text
BEGIN
  Hoãn kiểm tra FK theo cơ chế DBMS hỗ trợ
  Chèn nhân viên tham chiếu khoa 10 (chưa tồn tại)
  Chèn khoa 10
COMMIT -> hợp lệ vì khoa 10 đã tồn tại
```

Điều này **không đồng nghĩa với việc xóa ràng buộc hay cho phép lưu dữ liệu sai vĩnh viễn**. Ràng buộc vẫn có hiệu lực: nó chỉ được kiểm tra ở mốc muộn hơn.

Nếu quên chèn khoa, `COMMIT` sẽ thất bại. Một giao dịch vẫn có thể gặp lỗi do các ràng buộc **không được hoãn**, lỗi kiểu dữ liệu, thiếu quyền hoặc xung đột với giao dịch khác ngay ở bước trung gian.

### 3.3. Khả năng hoãn và trạng thái đang hoãn là hai thứ khác nhau

Các từ khóa quan trọng trong những DBMS hỗ trợ:

| Khai báo hoặc thao tác | Ý nghĩa |
|---|---|
| `NOT DEFERRABLE` | Ràng buộc không được chuyển sang kiểm tra hoãn. |
| `DEFERRABLE INITIALLY IMMEDIATE` | Có thể hoãn, nhưng lúc bắt đầu giao dịch thường ở chế độ kiểm tra ngay. |
| `DEFERRABLE INITIALLY DEFERRED` | Có thể hoãn và mặc định được kiểm tra tại cuối giao dịch. |
| `SET CONSTRAINTS ... DEFERRED` | Đổi chế độ của ràng buộc deferrable trong phạm vi giao dịch, nếu DBMS hỗ trợ. |
| `SET CONSTRAINTS ... IMMEDIATE` | Chuyển về kiểm tra ngay; một số DBMS sẽ kiểm tra lập tức các thay đổi đang chờ. |

Điểm then chốt: **khai báo `DEFERRABLE` mới chỉ tạo khả năng hoãn**. Không phải mọi ràng buộc deferrable đều đang được hoãn ở mọi giao dịch.

## 4. Ví dụ PostgreSQL: hoãn khóa ngoại đến COMMIT

PostgreSQL là ví dụ hữu ích vì hỗ trợ trực tiếp cú pháp `DEFERRABLE` cho một số loại ràng buộc.

### 4.1. Khai báo bảng và ràng buộc

```sql
-- PostgreSQL
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    department_name TEXT NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
        DEFERRABLE INITIALLY IMMEDIATE
);
```

Ràng buộc `fk_employee_department` là **khóa ngoại có thể hoãn**, nhưng mặc định vẫn **immediate**.

Nếu thực hiện giao dịch sau:

```sql
BEGIN;

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (101, 'Mai Anh', 10);

INSERT INTO departments(department_id, department_name)
VALUES (10, 'Khoa Công nghệ thông tin');

COMMIT;
```

Lệnh `INSERT` đầu tiên **bị từ chối** trong trạng thái dữ liệu giả định khoa 10 chưa tồn tại. Việc giao dịch có `BEGIN` và `COMMIT` không tự động hoãn kiểm tra.

### 4.2. Bật kiểm tra hoãn cho đúng ràng buộc

```sql
-- PostgreSQL: ví dụ chạy trên dữ liệu ban đầu chưa có mã 10 và 101.
BEGIN;

SET CONSTRAINTS fk_employee_department DEFERRED;

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (101, 'Mai Anh', 10);

INSERT INTO departments(department_id, department_name)
VALUES (10, 'Khoa Công nghệ thông tin');

COMMIT;
```

Kết quả mong đợi: giao dịch có thể `COMMIT`, vì lúc kiểm tra cuối cùng đã tồn tại khoa `10`.

Giải thích từng bước:

1. `BEGIN` mở giao dịch.
2. `SET CONSTRAINTS ... DEFERRED` chuyển **ràng buộc đã được khai báo deferrable** sang chế độ kiểm tra hoãn cho giao dịch hiện tại.
3. Lệnh thêm nhân viên tạm tạo tham chiếu chưa được thỏa.
4. Lệnh thêm khoa làm cho tham chiếu hợp lệ.
5. Khi `COMMIT`, DBMS xác nhận các điều kiện còn chờ và chỉ chấp nhận giao dịch nếu không còn vi phạm.

Nếu xóa lệnh thêm khoa nhưng giữ nguyên các bước còn lại, `COMMIT` thất bại do vi phạm khóa ngoại. **Lệnh `INSERT` đã trả thành công trong giao dịch chưa có nghĩa dữ liệu đó được cam kết bền vững.**

### 4.3. Chuyển lại IMMEDIATE để phát hiện lỗi sớm

PostgreSQL cho phép chuyển chế độ kiểm tra từ `DEFERRED` về `IMMEDIATE` trong giao dịch. Khi đó, các thay đổi chưa được kiểm tra sẽ được đánh giá tại thời điểm chuyển; nếu có vi phạm, câu lệnh chuyển chế độ thất bại và chế độ không được đổi.

```sql
-- PostgreSQL: đoạn minh họa độc lập về ý nghĩa.
BEGIN;
SET CONSTRAINTS fk_employee_department DEFERRED;

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (102, 'Quốc Bình', 9999);

-- Nếu khoa 9999 chưa tồn tại, lệnh dưới sẽ báo lỗi:
SET CONSTRAINTS fk_employee_department IMMEDIATE;

-- Sau lỗi cần xử lý giao dịch theo trạng thái DBMS.
ROLLBACK;
```

Kỹ thuật này có thể hữu ích khi ứng dụng muốn phát hiện lỗi ở **một mốc có chủ đích trước `COMMIT`**, nhưng không thay thế việc xử lý mọi lỗi ở `COMMIT` hoặc những ràng buộc khác.

### 4.4. Không cần hoãn nếu có thứ tự ghi phù hợp

Với cùng dữ liệu, cách đơn giản thường là:

```sql
BEGIN;

INSERT INTO departments(department_id, department_name)
VALUES (10, 'Khoa Công nghệ thông tin');

INSERT INTO employees(employee_id, full_name, department_id)
VALUES (101, 'Mai Anh', 10);

COMMIT;
```

Thứ tự **cha trước, con sau** tránh tạo trạng thái tham chiếu sai ngay từ đầu. Nên ưu tiên cách này nếu quy trình nhập liệu và kiến trúc cho phép. **Hoãn ràng buộc là công cụ xử lý nhu cầu cụ thể, không phải yêu cầu mặc định cho mọi khóa ngoại.**

## 5. Ví dụ PostgreSQL: đổi chỗ hai giá trị UNIQUE

Một ứng dụng đặt chỗ có bảng `seat_assignments`, mỗi người dùng chỉ giữ một ghế và một ghế chỉ được cấp cho một người.

### 5.1. Tạo khóa duy nhất có thể hoãn

```sql
-- PostgreSQL
CREATE TABLE seat_assignments (
    user_id BIGINT PRIMARY KEY,
    seat_no INTEGER NOT NULL,
    CONSTRAINT uq_seat_no UNIQUE (seat_no)
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO seat_assignments(user_id, seat_no)
VALUES (1, 101), (2, 102);
```

Trạng thái ban đầu:

| user_id | seat_no |
|---:|---:|
| 1 | 101 |
| 2 | 102 |

Yêu cầu: **đổi chỗ hai người**, người `1` sang ghế `102` và người `2` sang ghế `101`.

Nếu cập nhật người 1 trước khi giải phóng ghế 102, một ràng buộc `UNIQUE` đang kiểm tra ngay có thể chặn lệnh đầu tiên vì ghế 102 vẫn thuộc người 2.

### 5.2. Hoãn UNIQUE trong phạm vi một giao dịch

```sql
-- PostgreSQL
BEGIN;
SET CONSTRAINTS uq_seat_no DEFERRED;

UPDATE seat_assignments
SET seat_no = 102
WHERE user_id = 1;

UPDATE seat_assignments
SET seat_no = 101
WHERE user_id = 2;

COMMIT;
```

Tại thời điểm giữa hai lệnh, dữ liệu trong phạm vi giao dịch **tạm thời trùng ghế 102**. Nhưng khi `COMMIT`, kết quả cuối cùng là:

| user_id | seat_no |
|---:|---:|
| 1 | 102 |
| 2 | 101 |

Giao dịch có thể được chấp nhận vì ràng buộc `UNIQUE` đã thỏa tại mốc kiểm tra.

**Giới hạn:** cách này phụ thuộc vào DBMS cho phép `UNIQUE DEFERRABLE`. Không được sao chép nguyên câu SQL sang MySQL, SQLite hoặc SQL Server rồi giả định chúng hỗ trợ tương đương.

### 5.3. Vì sao không dùng DEFERRABLE cho mọi UNIQUE?

Ràng buộc hoãn có đánh đổi về xử lý lỗi, tối ưu và khả năng phối hợp với tính năng khác. Ví dụ, trong PostgreSQL, **ràng buộc duy nhất đang được khai báo deferrable không thể dùng làm trọng tài (*arbiter*) cho `INSERT ... ON CONFLICT DO UPDATE`** theo cơ chế upsert đó.

Với mã tài khoản, mã SKU hoặc khóa được cập nhật bình thường, một `UNIQUE` không deferrable có thể phù hợp hơn. Nếu cần đổi chỗ giá trị mà không có deferrable, có thể phải thiết kế một quy trình khác — chẳng hạn dùng giá trị trung gian được quản lý an toàn hoặc thay đổi cách định danh — và kiểm tra kỹ ràng buộc trong mọi bước.

## 6. Những ràng buộc không phải lúc nào cũng được phép hoãn

### 6.1. Không suy diễn từ khả năng hoãn FOREIGN KEY sang CHECK và NOT NULL

Trong **PostgreSQL**, các loại ràng buộc có thể khai báo `DEFERRABLE` gồm **`UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY` và `EXCLUDE`**. **`NOT NULL` và `CHECK` không hỗ trợ cơ chế hoãn tương tự**: chúng được kiểm tra ngay khi hàng được thêm hoặc sửa, thay vì được đưa vào danh sách đợi tới `COMMIT`.

Ví dụ:

```sql
-- PostgreSQL: CHECK và NOT NULL được kiểm tra ngay.
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);
```

Không thể mong rằng:

```text
BEGIN
  UPDATE inventory SET available = -5 ...
  UPDATE inventory SET available = 0 ...
COMMIT
```

sẽ được chấp nhận chỉ vì trạng thái cuối cùng không âm. Lệnh đầu tiên vi phạm `CHECK` và bị từ chối ngay theo hành vi của PostgreSQL.

Đối với cùng một giao dịch, bạn vẫn có thể **tính toán trong ứng dụng rồi ghi giá trị cuối cùng hợp lệ**, hoặc chọn một câu lệnh cập nhật không tạo giá trị trung gian sai.

### 6.2. CHECK gặp NULL: UNKNOWN không phải FALSE

Hãy xét:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

Nếu `quantity` là `NULL`, biểu thức `quantity > 0` cho kết quả logic `UNKNOWN`. Theo ngữ nghĩa `CHECK` thông dụng của SQL, ràng buộc **không từ chối giá trị chỉ vì `UNKNOWN`**; nó từ chối khi biểu thức `FALSE`.

Nếu `quantity` là dữ liệu bắt buộc, phải thêm `NOT NULL`:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Như vậy **thời điểm kiểm tra** và **điều kiện được coi là vi phạm** là hai câu hỏi riêng. Hoãn hay không hoãn không thể sửa một ràng buộc được viết sai ý nghĩa nghiệp vụ.

### 6.3. NULL, collation và tính duy nhất tùy DBMS

Một cột có `UNIQUE` thường vẫn có thể chấp nhận **nhiều giá trị `NULL`** trên nhiều DBMS, nhưng số lượng `NULL` được phép và tùy chọn thay đổi theo sản phẩm. Chẳng hạn:

- PostgreSQL mặc định coi các `NULL` là khác nhau đối với nhiều ràng buộc duy nhất; từ những phiên bản hỗ trợ, có thể chọn `UNIQUE NULLS NOT DISTINCT`.
- MySQL và SQLite thường cho phép nhiều `NULL` trong cột `UNIQUE`.
- SQL Server có ngữ nghĩa khác với nhiều hệ ở các tình huống `UNIQUE` cho phép `NULL`; đôi khi cần chỉ mục lọc (*filtered index*) để đạt quy tắc mong muốn.

Ngoài `NULL`, **collation** ảnh hưởng việc hai chuỗi như `Hoa` và `hoa` có bị xem là trùng hay không. Tính duy nhất không chỉ phụ thuộc thời điểm kiểm tra, mà còn phụ thuộc **định nghĩa thế nào là “bằng nhau”**.

## 7. FOREIGN KEY, ON DELETE và thời điểm kiểm tra

### 7.1. NO ACTION và RESTRICT không phải luôn giống nhau

Trong định nghĩa khóa ngoại, các hành động `ON DELETE`/`ON UPDATE` thường gặp gồm:

| Hành động | Ý tưởng |
|---|---|
| `NO ACTION` | Không tự thay đổi hàng liên quan; nếu tham chiếu không hợp lệ tại thời điểm kiểm tra, thao tác/giao dịch phải thất bại. |
| `RESTRICT` | Ngăn thao tác đang làm mất tham chiếu hợp lệ theo thời điểm mà DBMS áp dụng; ở một số DBMS cơ chế này không được hoãn. |
| `CASCADE` | Khi bản ghi cha bị thay đổi/xóa theo hành động cấu hình, các bản ghi con liên quan được cập nhật/xóa theo quy tắc. |
| `SET NULL` | Đặt khóa ngoại ở bảng con thành `NULL` nếu cột và ràng buộc khác cho phép. |
| `SET DEFAULT` | Đặt giá trị mặc định phù hợp nếu DBMS hỗ trợ và giá trị mới thỏa khóa ngoại. |

Trong **PostgreSQL**, `NO ACTION` có thể được kiểm tra hoãn nếu khóa ngoại được khai báo deferrable và đặt ở chế độ deferred; `RESTRICT` không được hoãn theo cách đó. Trong **MySQL InnoDB**, `NO ACTION` về cơ bản được xử lý ngay như `RESTRICT` vì không hỗ trợ kiểm tra khóa ngoại deferred.

Do đó, không nên khẳng định hai tên hành động này luôn có ý nghĩa hoàn toàn giống nhau trên mọi sản phẩm. Cần kiểm tra **cả loại hành động tham chiếu lẫn khả năng hoãn của FK**.

### 7.2. Tham chiếu NULL trong FOREIGN KEY

Với khóa ngoại một cột, nếu cột tham chiếu được phép `NULL`, một hàng có giá trị `NULL` thông thường **không bị bắt buộc phải khớp một hàng cha**.

```sql
CREATE TABLE tickets (
    ticket_id BIGINT PRIMARY KEY,
    assigned_employee_id BIGINT NULL,
    FOREIGN KEY (assigned_employee_id)
        REFERENCES employees(employee_id)
);
```

Ticket chưa được phân công có thể có `assigned_employee_id = NULL`. Nếu nghiệp vụ bắt buộc ticket luôn phải có người phụ trách, thêm `NOT NULL` hoặc một mô hình trạng thái phù hợp.

Khóa ngoại kết hợp có thêm các quy tắc về thành phần `NULL` (như `MATCH SIMPLE` hay các biến thể); **mức hỗ trợ khác nhau theo DBMS**. Không nên suy từ ví dụ một cột sang mọi khóa ngoại nhiều cột.

## 8. So sánh giới hạn giữa các hệ quản trị

Không có một bộ khả năng `DEFERRABLE` đồng nhất cho mọi SQL DBMS. Bảng dưới đây tập trung vào hành vi quan trọng khi chọn cách triển khai; các ví dụ cần được kiểm tra theo **phiên bản, storage engine và cấu hình thực tế**.

| DBMS | Hoãn kiểm tra FOREIGN KEY tới COMMIT? | Hoãn UNIQUE/PK? | Điểm cần chú ý |
|---|---|---|---|
| **PostgreSQL** | Có, khi FK được khai báo `DEFERRABLE` và chế độ phù hợp. | Có, với `UNIQUE`/`PRIMARY KEY` deferrable. | `CHECK`, `NOT NULL` không deferrable; `SET CONSTRAINTS` thay đổi chế độ trong giao dịch. |
| **MySQL (InnoDB)** | Không hỗ trợ FK deferred theo cách chuẩn SQL. | Không hỗ trợ `UNIQUE/PK DEFERRABLE` tương tự. | FK được kiểm tra ngay; `CHECK` thực sự được thực thi ở MySQL 8.0.16 trở lên. |
| **SQLite** | Có, nếu bật kiểm tra FK và FK được khai báo deferred hoặc dùng cơ chế hoãn phù hợp. | Không hỗ trợ kiểu `UNIQUE/PK DEFERRABLE` tương đương PostgreSQL. | `PRAGMA foreign_keys` phụ thuộc từng kết nối; các điều kiện về thời điểm bật pragma rất quan trọng. |
| **SQL Server** | Không có cơ chế `DEFERRABLE INITIALLY DEFERRED` theo chuẩn SQL. | Không có `UNIQUE/PK DEFERRABLE` tương đương. | Có các chế độ bật/tắt và kiểm tra tính tin cậy của constraint; đây **không phải** deferral tới COMMIT. |

### 8.1. PostgreSQL: kiểm tra khả năng hoãn từ catalog

Sau khi tạo bảng, có thể xem metadata:

```sql
-- PostgreSQL: ví dụ với bảng employees đã tạo ở trên.
SELECT conname,
       contype,
       condeferrable,
       condeferred,
       convalidated
FROM pg_constraint
WHERE conrelid = 'employees'::regclass
ORDER BY conname;
```

Các cột quan trọng:

- `condeferrable`: ràng buộc **có thể** hoãn hay không.
- `condeferred`: chế độ **ban đầu** có được đặt deferred hay không; không đại diện cho chế độ hiện thời của mọi giao dịch.
- `convalidated`: ràng buộc đã được **xác thực trên dữ liệu hiện có** hay chưa.
- `contype`: loại ràng buộc, với mã tùy hệ catalog và phiên bản.

Không nên chỉ nhìn tên constraint hoặc mặc định rằng mọi FK trong PostgreSQL đều có thể hoãn. **Khả năng hoãn phải được khai báo khi tạo constraint**, nếu cần có thể thay đổi theo cú pháp `ALTER TABLE` mà DBMS hỗ trợ.

### 8.2. MySQL (InnoDB): bật/tắt kiểm tra FK không phải deferred

Trong MySQL InnoDB, khóa ngoại thông thường được kiểm tra khi thay đổi dữ liệu và không có chế độ chuẩn `SET CONSTRAINTS ... DEFERRED`.

MySQL có biến `foreign_key_checks` để bật hoặc tắt kiểm tra khóa ngoại trong một số ngữ cảnh quản trị. **Tắt kiểm tra không giống hoãn tới `COMMIT`**:

- Dữ liệu sai có thể được ghi vào trong lúc kiểm tra bị tắt.
- **Bật lại kiểm tra không tự quét và xác thực mọi dữ liệu được chèn khi kiểm tra tắt.**
- Kết quả có thể là các hàng vi phạm FK vẫn tồn tại sau đó.

Vì vậy không nên xem thao tác tắt kiểm tra là cách triển khai bình thường cho quy trình giao dịch nghiệp vụ. Với lô nhập dữ liệu, ưu tiên **sắp xếp thứ tự cha–con**, dùng bảng staging, kiểm tra dữ liệu nguồn và cơ chế chuyển đổi có kiểm soát.

### 8.3. SQLite: FK phụ thuộc cấu hình từng kết nối

SQLite hỗ trợ khai báo khóa ngoại có thể deferred, chẳng hạn:

```sql
-- SQLite: ví dụ khai báo khóa ngoại deferred.
CREATE TABLE team_members (
    member_id INTEGER PRIMARY KEY,
    team_id INTEGER NOT NULL,
    FOREIGN KEY (team_id)
        REFERENCES teams(team_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

Khối SQL trên giả định bảng `teams(team_id)` đã được tạo với khóa phù hợp. **Khai báo `DEFERRABLE` thôi chưa đủ** nếu kiểm tra FK đang bị tắt ở kết nối đang thao tác.

Trước khi bắt đầu giao dịch, cần kiểm tra cấu hình:

```sql
-- SQLite: chạy ngoài giao dịch.
PRAGMA foreign_keys = ON;
PRAGMA foreign_keys;
```

SQLite áp dụng `PRAGMA foreign_keys` theo từng kết nối; giá trị mặc định có thể thay đổi tùy cách build/cấu hình. Thao tác đổi thiết lập bên trong một giao dịch đang mở **không có tác dụng như người dùng thường mong đợi**, nên hãy bật đúng trước khi mở giao dịch và xác minh giá trị được trả về.

SQLite còn có `PRAGMA defer_foreign_keys` trong những phiên bản hỗ trợ để hoãn kiểm tra FK trong phạm vi một giao dịch. Điều này **không biến mọi `UNIQUE` hoặc `CHECK` thành deferred**. Ngoài ra, hành động `RESTRICT` có thể gây lỗi ngay khi thay đổi hàng liên quan, kể cả trong một số tình huống FK được khai báo deferred.

Khi đánh giá dữ liệu hiện có, có thể dùng `PRAGMA foreign_key_check` để tìm vi phạm FK; cần hiểu ý nghĩa kết quả và bảo đảm kết nối đang kiểm tra đúng tệp cơ sở dữ liệu.

### 8.4. SQL Server: disable/untrusted khác với hoãn

SQL Server hỗ trợ nhiều loại constraint và có khả năng bật/tắt hoặc thay đổi trạng thái kiểm tra một số loại ràng buộc. Trong những thao tác quản trị, một constraint có thể trở thành **untrusted** nếu dữ liệu cũ chưa được xác thực theo cách SQL Server yêu cầu.

Điểm phân biệt:

- **Deferred check:** cho phép trạng thái trung gian không hợp lệ nhưng vẫn bắt buộc hợp lệ trước khi giao dịch được xác nhận.
- **Disable hoặc không xác thực dữ liệu cũ:** có thể để dữ liệu vi phạm tồn tại và không tự động kiểm tra lại khi bật theo những chế độ nhất định.

Đó là hai chính sách khác nhau, không nên thay thế lẫn nhau chỉ vì “đều tạm không báo lỗi”.

## 9. Thêm ràng buộc vào bảng đã có dữ liệu: kiểm tra hiện tại và tương lai

Một vấn đề vận hành khác là **khi thêm constraint vào bảng đang chứa hàng triệu bản ghi, DBMS có kiểm tra tất cả dữ liệu lịch sử ngay không?**

Hãy xét bảng `invoices` đã chứa các hóa đơn nhiều năm trước. Nhóm phát triển muốn thêm quy tắc tổng tiền không âm:

```sql
-- Ví dụ thông thường; giả định bảng invoices và total_amount đã tồn tại.
ALTER TABLE invoices
ADD CONSTRAINT chk_invoice_total_nonnegative
CHECK (total_amount >= 0);
```

Tùy hệ quản trị, thao tác thêm constraint có thể cần **quét dữ liệu hiện có**, giữ một số loại khóa và thất bại nếu còn hóa đơn âm. Thời gian thực hiện và khả năng làm trực tuyến phụ thuộc DBMS, loại constraint, kích thước bảng và phiên bản.

### 9.1. PostgreSQL: NOT VALID và VALIDATE CONSTRAINT

Với một số loại constraint như **`CHECK` và `FOREIGN KEY`**, PostgreSQL hỗ trợ cách thêm ràng buộc **`NOT VALID`**, sau đó xác thực dữ liệu cũ ở một bước riêng:

```sql
-- PostgreSQL: minh họa trên bảng invoices có sẵn.
ALTER TABLE invoices
ADD CONSTRAINT chk_invoice_total_nonnegative
CHECK (total_amount >= 0) NOT VALID;

-- Sau khi rà soát và sửa các hàng cũ không hợp lệ:
ALTER TABLE invoices
VALIDATE CONSTRAINT chk_invoice_total_nonnegative;
```

Ý nghĩa:

1. `ADD ... NOT VALID` không làm ngay một lượt quét xác thực mọi hàng cũ theo cách thêm thông thường.
2. **Các hàng mới được thêm hoặc cập nhật sau đó vẫn phải tuân theo constraint**, theo ngữ nghĩa hỗ trợ của PostgreSQL; đây không phải “tắt mọi kiểm tra”.
3. `VALIDATE CONSTRAINT` kiểm tra dữ liệu cũ, và sẽ thất bại nếu vẫn có hàng vi phạm.
4. Sau khi xác thực thành công, metadata constraint được đánh dấu đã kiểm tra trên dữ liệu hiện có.

**Đây không phải chế độ `DEFERRABLE`.** `NOT VALID` nói về **việc có kiểm tra dữ liệu đã tồn tại khi triển khai constraint hay không**; `DEFERRED` nói về **thời điểm kiểm tra trong giao dịch**. Hai khái niệm hoàn toàn khác.

Lưu ý quan trọng: không thể mặc định áp dụng `NOT VALID` trực tiếp cho mọi dạng `PRIMARY KEY` và `UNIQUE` ở PostgreSQL. Với những ràng buộc đó, chiến lược migration có thể cần xây chỉ mục riêng, kiểm tra trùng và chuyển ràng buộc theo các khả năng `ALTER TABLE` được hỗ trợ.

### 9.2. Quy trình thêm ràng buộc an toàn

Với bảng dữ liệu lớn, một quy trình tổng quát là:

1. **Khảo sát dữ liệu hiện có:** tìm hàng trùng, giá trị thiếu, khóa ngoại mồ côi hoặc giá trị ngoài phạm vi.
2. **Xác định quy tắc nghiệp vụ và cách sửa:** có thể bổ sung khóa cha, điều chỉnh dữ liệu hoặc xử lý các trường hợp ngoại lệ đã được xác nhận.
3. **Chọn cách triển khai theo DBMS:** tạo ràng buộc trực tiếp, triển khai `NOT VALID`, dùng chỉ mục tạo trước, hoặc chia nhỏ migration khi công nghệ cho phép.
4. **Ngăn dữ liệu sai mới phát sinh:** bảo đảm luồng ghi hiện tại tuân thủ quy tắc, tránh chỉ sửa dữ liệu cũ trong khi lỗi vẫn tiếp diễn.
5. **Xác thực dữ liệu lịch sử:** chạy bước kiểm tra và đo mức ảnh hưởng đến hệ đang phục vụ người dùng.
6. **Kiểm tra sau triển khai:** metadata trạng thái ràng buộc, kế hoạch truy vấn, lỗi ứng dụng, độ trễ và khả năng rollback.

Việc tạo hoặc xác thực constraint có thể gây khóa bảng, I/O và chi phí CPU. **Không nên chạy một migration hàng triệu bản ghi trong giờ cao điểm chỉ vì câu SQL trông ngắn.**

## 10. Thời điểm kiểm tra ảnh hưởng thế nào đến giao dịch và truy cập đồng thời?

### 10.1. Hoãn kiểm tra không có nghĩa tránh được xung đột

Giả sử hai giao dịch cùng muốn ghi `sku = 'SP-100'` vào bảng có `UNIQUE`. Dù ràng buộc được hoãn, cả hai giao dịch **không thể cùng hoàn tất trong trạng thái vi phạm duy nhất**.

Một giao dịch có thể phải chờ, gặp lỗi khi xác nhận hoặc thất bại sớm hơn, tùy cơ chế của DBMS. **Deferred constraint không bảo đảm `COMMIT` luôn thành công**, cũng không loại bỏ khóa chờ, deadlock hoặc nhu cầu thử lại giao dịch.

Với PostgreSQL, các mã SQLSTATE như `23505` (`unique_violation`), `23503` (`foreign_key_violation`), `23514` (`check_violation`) và `23502` (`not_null_violation`) có thể giúp ứng dụng phân biệt lỗi toàn vẹn. Các DBMS khác có mã lỗi riêng; không nên xử lý mọi lỗi như một trường hợp “dữ liệu trùng”.

### 10.2. Ràng buộc bảng không tự bảo vệ mọi quy tắc đa hàng

Giả sử kho còn 1 đơn vị sản phẩm. Hai người cùng đặt hàng, mỗi người đọc giá trị tồn kho `1` trước khi cập nhật. Một `CHECK (stock >= 0)` không thay thế hoàn toàn một quy trình chống bán vượt kho.

Một cách tiếp cận trên DBMS có ngữ nghĩa giao dịch phù hợp là **cập nhật có điều kiện**:

```sql
UPDATE products
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
```

Ứng dụng phải bảo đảm `:quantity` là số nguyên dương, kiểm tra **số dòng được cập nhật** và thực hiện tạo đơn trong cùng phạm vi giao dịch phù hợp. Nếu cập nhật 0 dòng, phải xử lý như hết hàng/không tìm thấy sản phẩm thay vì tiếp tục tạo đơn đã xác nhận.

Đối với các quy tắc như “tổng số ghế đang đặt không vượt sức chứa của lớp”, DBMS không phải lúc nào cũng cho phép diễn đạt trực tiếp bằng `CHECK` tham chiếu nhiều hàng hoặc nhiều bảng. Có thể cần thiết kế **mô hình dữ liệu khác, cập nhật nguyên tử, khóa, trigger hoặc mức cô lập giao dịch thích hợp**.

### 10.3. Kiểm tra trước ở ứng dụng vẫn có thể gặp race condition

Mẫu không an toàn nếu chỉ dựa vào kiểm tra ở ứng dụng:

```text
Ứng dụng A: SELECT xem sku SP-100 đã tồn tại chưa -> chưa
Ứng dụng B: SELECT xem sku SP-100 đã tồn tại chưa -> chưa
Ứng dụng A: INSERT sku SP-100
Ứng dụng B: INSERT sku SP-100
```

Nếu DBMS có ràng buộc `UNIQUE` đúng trên `sku`, ít nhất một thao tác/giao dịch sẽ phải thất bại hoặc bị xử lý xung đột theo ngữ nghĩa hệ quản trị, bảo vệ tính duy nhất. **Không thay ràng buộc DBMS bằng một câu `SELECT` kiểm tra trước**.

Kiểm tra ở ứng dụng vẫn hữu ích để hiện thông báo thân thiện; nhưng DBMS phải thực thi điều kiện toàn vẹn quan trọng trong phạm vi dữ liệu nó quản lý.

### 10.4. Lỗi COMMIT và nguy cơ xử lý hai lần

Khi constraint deferred, ứng dụng có thể thấy hai lệnh `INSERT` thành công rồi nhận lỗi ở `COMMIT`. Vì vậy:

- **Chỉ báo nghiệp vụ thành công sau khi giao dịch được xác nhận thành công.**
- Không gửi sự kiện “đơn đã tạo” hoặc xác nhận thanh toán không thể hoàn tác trước khi bảo đảm tính nhất quán cần thiết.
- Khi giao tiếp mạng bị timeout đúng lúc `COMMIT`, ứng dụng có thể chưa biết giao dịch đã hoàn tất hay chưa; cần thiết kế **idempotency key**, truy vấn trạng thái và quy trình thử lại phù hợp.
- Nếu sự kiện phải đi cùng dữ liệu, cân nhắc mô hình **transactional outbox** trong phạm vi một DBMS hỗ trợ giao dịch, rồi phát sự kiện sau khi ghi bền vững.

Hoãn ràng buộc trong **một DBMS** cũng không tạo ra giao dịch ACID xuyên các dịch vụ thanh toán, email hoặc nhiều cơ sở dữ liệu độc lập. Phạm vi và cam kết của từng lớp phải được ghi rõ.

## 11. Những lỗi nhận thức thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Có `BEGIN` là mọi constraint chỉ kiểm tra khi `COMMIT`.” | Chỉ những ràng buộc có thể hoãn và đang được đặt `DEFERRED` mới theo cơ chế kiểm tra hoãn đó. |
| “`DEFERRABLE` nghĩa là đang deferred.” | `DEFERRABLE` cho phép chuyển; `INITIALLY IMMEDIATE` vẫn bắt đầu ở chế độ kiểm tra ngay. |
| “Lệnh `INSERT` thành công thì bản ghi chắc chắn đã hợp lệ và bền vững.” | Có thể còn kiểm tra deferred ở `COMMIT`, và trước khi commit dữ liệu chưa được xác nhận bền vững. |
| “Có thể dùng `SET CONSTRAINTS` để hoãn mọi `CHECK` và `NOT NULL`.” | PostgreSQL không hỗ trợ hoãn hai loại đó; các DBMS khác có giới hạn riêng. |
| “MySQL có thể tắt `foreign_key_checks`, vậy tức là hỗ trợ FK deferred.” | Tắt kiểm tra có thể để dữ liệu sai tồn tại; bật lại không tự xác thực toàn bộ dữ liệu cũ. |
| “`NOT VALID` và `DEFERRABLE` là hai cách viết của cùng tính năng.” | `NOT VALID` nói về xác thực dữ liệu lịch sử; `DEFERRABLE` nói về thời điểm kiểm tra trong giao dịch. |
| “`CHECK(quantity > 0)` chắc chắn cấm `NULL`.” | `CHECK` có thể coi `UNKNOWN` là hợp lệ; cần `NOT NULL` nếu dữ liệu bắt buộc. |
| “`NO ACTION` và `RESTRICT` luôn có timing giống nhau.” | Khác biệt có thể xuất hiện trong PostgreSQL, SQLite và các hệ khác; cần xem tài liệu thực tế. |
| “Constraint bảo đảm toàn vẹn của mọi dịch vụ.” | Ràng buộc DBMS chủ yếu bảo vệ dữ liệu trong phạm vi nó quản lý, không tự điều phối hệ thống bên ngoài. |

## 12. Checklist khi thiết kế và triển khai ràng buộc

Trước khi đưa một constraint vào hệ thống, hãy trả lời lần lượt:

1. **Định nghĩa nghiệp vụ:** quy tắc thật sự là gì? Ví dụ “một SKU duy nhất toàn hệ thống” khác “một SKU duy nhất trong một kho”.
2. **Phạm vi dữ liệu:** quy tắc áp dụng cho một cột, một hàng, nhiều hàng, nhiều bảng hay nhiều dịch vụ?
3. **Loại ràng buộc:** dùng `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL` hay `CHECK`? Có cần kết hợp?
4. **Ngữ nghĩa giá trị:** `NULL`, collation, kiểu dữ liệu và đơn vị đo có làm điều kiện thay đổi không?
5. **Thời điểm kiểm tra:** cần ngay trong câu lệnh hay có lý do nghiệp vụ chính đáng để cho phép trạng thái trung gian tạm thời?
6. **Khả năng DBMS:** sản phẩm/phiên bản hỗ trợ deferrable cho **loại constraint đó** không? Có khác biệt theo storage engine hoặc cấu hình kết nối?
7. **Cách dữ liệu được ghi:** có thể sắp xếp thứ tự thao tác để không cần deferred không? Có cần giao dịch và khóa để chống race condition không?
8. **Triển khai trên dữ liệu cũ:** cần quét hàng triệu bản ghi không? Có `NOT VALID`, validate riêng hoặc công cụ migration trực tuyến phù hợp không?
9. **Kịch bản lỗi:** ứng dụng làm gì khi lỗi ở `INSERT`, `UPDATE`, `SET CONSTRAINTS` hoặc `COMMIT`? Có báo thành công quá sớm không?
10. **Vận hành và kiểm chứng:** có kiểm thử vi phạm, đồng thời, độ trễ, rollback và hành vi sau nâng cấp DBMS không?

Một thiết kế ràng buộc tốt cần **đủ chặt để từ chối trạng thái sai**, nhưng cũng phải **có quy trình thay đổi dữ liệu hợp lệ** mà không đòi hỏi vô hiệu hóa kiểm tra ngoài tầm kiểm soát.

## 13. Tự kiểm tra qua tình huống

**Tình huống 1 — Chèn con trước cha.** PostgreSQL có khóa ngoại `DEFERRABLE INITIALLY IMMEDIATE`. Ứng dụng mở giao dịch, chèn nhân viên tham chiếu khoa chưa tồn tại rồi mới chèn khoa, nhưng không gọi `SET CONSTRAINTS`. Có thành công không?

**Gợi ý:** theo giả định khoa chưa tồn tại, lệnh chèn nhân viên thất bại khi FK ở trạng thái immediate. Cần chèn khoa trước, hoặc chuyển FK deferrable sang deferred trong giao dịch.

**Tình huống 2 — Quên dữ liệu cha.** Một giao dịch hoãn FK, chèn nhân viên tham chiếu khoa 9000 nhưng không bao giờ tạo khoa 9000. Lệnh `INSERT` báo thành công. Điều gì xảy ra ở `COMMIT`?

**Gợi ý:** `COMMIT` thất bại do còn vi phạm khóa ngoại; dữ liệu không được xác nhận thành công.

**Tình huống 3 — Đổi chỗ ghế.** Hai người đang giữ ghế 101 và 102. Nhóm phát triển muốn cập nhật người thứ nhất sang ghế 102 trước, rồi người thứ hai sang ghế 101. Cần kiểm tra gì trước khi dùng `UNIQUE DEFERRABLE`?

**Gợi ý:** DBMS có hỗ trợ `UNIQUE DEFERRABLE` không, constraint đã được khai báo deferrable chưa, giao dịch có thực sự chuyển sang deferred không, và các thay đổi cuối cùng có hợp lệ không? Với MySQL/SQLite/SQL Server cần chiến lược khác.

**Tình huống 4 — CHECK âm rồi sửa lại.** PostgreSQL có `CHECK (available >= 0)`. Trong một giao dịch, ứng dụng muốn tạm đặt `available = -3` rồi tăng lên `0` trước `COMMIT`. Có được không?

**Gợi ý:** không theo cơ chế CHECK của PostgreSQL; lệnh ghi trạng thái âm bị từ chối ngay. Cần thiết kế thao tác cập nhật tránh giá trị sai trung gian.

**Tình huống 5 — MySQL và dữ liệu cũ.** Quản trị viên tắt `foreign_key_checks` để nhập dữ liệu con chưa có cha, rồi bật lại. Có thể khẳng định tất cả FK của dữ liệu đã nhập đều hợp lệ không?

**Gợi ý:** không. Bật lại không tự quét tất cả dữ liệu nhập khi kiểm tra tắt. Cần kiểm tra tham chiếu, làm sạch dữ liệu và dùng quy trình nhập an toàn.

**Tình huống 6 — SQLite nhiều kết nối.** Kết nối A đã bật `PRAGMA foreign_keys = ON`. Kết nối B từ pool mở sau đó có tự được bảo đảm bật FK theo cùng trạng thái không?

**Gợi ý:** không nên giả định. Cấu hình FK của SQLite gắn với **từng kết nối**, cần đặt/kiểm tra đúng ở thời điểm khởi tạo mỗi kết nối, trước khi bắt đầu giao dịch.

**Tình huống 7 — NOT VALID.** PostgreSQL thêm `CHECK (total_amount >= 0) NOT VALID` trên bảng hóa đơn đang có dữ liệu cũ. Các hóa đơn mới có được phép ghi tổng tiền âm trước khi chạy `VALIDATE CONSTRAINT` không?

**Gợi ý:** không. Ràng buộc mới vẫn được áp dụng cho dữ liệu mới hoặc các hàng được cập nhật theo quy tắc của PostgreSQL; `NOT VALID` chủ yếu trì hoãn bước xác thực toàn bộ dữ liệu lịch sử.

**Tình huống 8 — UNIQUE gặp NULL.** Một cột `email` có `UNIQUE` nhưng cho phép `NULL`. Có thể kết luận chắc chắn DBMS nào cũng chỉ cho một hàng `NULL` không?

**Gợi ý:** không. Quy tắc `NULL` trong ràng buộc duy nhất khác giữa DBMS và tùy cơ chế tùy chọn. Phải chọn `NOT NULL`, `UNIQUE` và chính sách giá trị thiếu dựa trên nghiệp vụ.

**Tình huống 9 — Ứng dụng xác nhận thành công sớm.** Giao dịch sử dụng FK deferred. Sau khi lệnh `INSERT` thành công, ứng dụng gửi email “đã đăng ký” rồi mới chạy `COMMIT`, và `COMMIT` thất bại. Vấn đề nằm ở đâu?

**Gợi ý:** sự kiện bên ngoài đã xảy ra **trước khi giao dịch được xác nhận**. Cần đổi trình tự hoặc thiết kế outbox/idempotency, tránh thông báo nghiệp vụ thành công khi chưa có cam kết dữ liệu.

**Tình huống 10 — Đổi NO ACTION sang RESTRICT.** Nhóm phát triển nghĩ hai từ khóa luôn tương đương và thay `NO ACTION` bằng `RESTRICT` trong một FK deferrable. Có thể gây thay đổi hành vi không?

**Gợi ý:** có thể. Ví dụ PostgreSQL cho phép hoãn kiểm tra `NO ACTION` của FK phù hợp, trong khi `RESTRICT` không hoãn theo cách đó. Phải xem tài liệu DBMS và kiểm thử thao tác cập nhật/xóa cha thực tế.

## Tổng kết

**Ràng buộc toàn vẹn** quyết định một trạng thái dữ liệu có hợp lệ hay không; **thời điểm kiểm tra ràng buộc** quyết định lúc nào DBMS phải phát hiện và từ chối trạng thái không hợp lệ. Với ràng buộc immediate, lỗi có thể xảy ra ngay trong câu lệnh hoặc ở ranh giới câu lệnh tùy loại ràng buộc/DBMS. Với ràng buộc deferred được hỗ trợ, một giao dịch có thể chứa trạng thái trung gian chưa hợp lệ nhưng **phải thỏa ràng buộc khi xác nhận**.

**Không có khả năng deferrable giống nhau ở mọi hệ quản trị.** PostgreSQL cho phép hoãn một số khóa và ràng buộc tham chiếu; MySQL InnoDB không cung cấp cùng cơ chế; SQLite hỗ trợ deferred cho FK với điều kiện cấu hình phù hợp; SQL Server có cơ chế quản trị trạng thái constraint nhưng không phải cú pháp deferrable của chuẩn SQL.

Khi thiết kế hệ thống, hãy phân biệt rõ **hoãn kiểm tra trong giao dịch**, **không xác thực dữ liệu cũ khi triển khai constraint**, và **tắt kiểm tra hoàn toàn**. Cùng với khóa, `NULL`, giao dịch, chỉ mục và cơ chế đồng thời, việc chọn **đúng thời điểm kiểm tra trên đúng DBMS** là nền tảng để vừa bảo vệ dữ liệu vừa triển khai thay đổi một cách an toàn.

