# Dạng chuẩn thứ ba (3NF) và phụ thuộc bắc cầu

Trong một bảng nhân viên, nếu mỗi hàng vừa lưu mã phòng ban, tên phòng ban và số điện thoại phòng ban, thông tin của cùng một phòng sẽ bị lặp trên rất nhiều hàng. Khi số điện thoại phòng thay đổi, hệ thống phải sửa mọi hàng liên quan; chỉ cần bỏ sót một hàng là dữ liệu trở nên mâu thuẫn.

**Dạng chuẩn thứ ba (Third Normal Form – 3NF)** giúp tổ chức dữ liệu quan hệ để hạn chế những kiểu lặp như vậy. Điểm mấu chốt là nhận diện **phụ thuộc hàm (functional dependency)** và **phụ thuộc bắc cầu (transitive dependency)**: thông tin về một thực thể có thể đang bị lưu nhờ một thuộc tính trung gian thuộc thực thể khác.

Bài thuộc chương **Chuẩn hóa dữ liệu** của module **DATABASE_FUNDAMENTALS**. Mục tiêu là hiểu đúng tiêu chuẩn 3NF, biết cách tách bảng, giữ tính toàn vẹn và triển khai SQL, đồng thời thấy được giới hạn của chuẩn hóa khi xây dựng và vận hành cơ sở dữ liệu.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Diễn giải ký hiệu phụ thuộc hàm `X → Y` và phân biệt nó với sự trùng hợp trong dữ liệu mẫu.
2. Phát hiện phụ thuộc bắc cầu gây dư thừa và các **bất thường khi thêm, sửa, xóa** dữ liệu.
3. Áp dụng điều kiện 3NF chính xác: với mọi phụ thuộc hàm không tầm thường `X → A`, **`X` là siêu khóa** hoặc **`A` là thuộc tính khóa (prime attribute)**.
4. Tách bảng vi phạm 3NF thành các bảng có khóa chính, khóa ngoại và ràng buộc phù hợp.
5. Hiểu yêu cầu **kết hợp lại không mất thông tin** (*lossless join*) và **bảo toàn phụ thuộc** (*dependency preservation*).
6. Phân biệt 2NF, 3NF và BCNF, tránh khẳng định rằng mọi phụ thuộc bắc cầu đều tự động vi phạm 3NF.

## 2. Nền tảng: phụ thuộc hàm và khóa

### 2.1. Phụ thuộc hàm là một quy tắc về dữ liệu

Trong một lược đồ quan hệ `R`, viết:

```text
X → Y
```

để nói rằng: **nếu hai hàng có cùng giá trị ở tất cả thuộc tính thuộc `X` thì chúng phải có cùng giá trị ở tất cả thuộc tính thuộc `Y`**. `X` và `Y` có thể là một thuộc tính hoặc một tập thuộc tính.

Ví dụ, theo quy tắc nghiệp vụ của công ty:

```text
employee_id → employee_name, department_id
department_id → department_name, department_phone
```

Điều này có nghĩa:

- Một `employee_id` nhận diện một nhân viên, từ đó xác định tên và mã phòng ban.
- Một `department_id` xác định tên và số điện thoại chính thức của **phòng ban đó**, bất kể có bao nhiêu nhân viên thuộc phòng.

Một phụ thuộc hàm là **ràng buộc ngữ nghĩa được giả định đúng với mọi trạng thái hợp lệ**, không phải nhận xét rằng một cột “chưa tình cờ trùng” trong ba hàng đang xem.

Ví dụ, nếu bảng hiện có ba người với ba số điện thoại khác nhau, chưa thể kết luận `employee_phone → employee_id` là phụ thuộc hàm đúng: số điện thoại có thể được dùng chung, thay đổi hoặc chưa được cấp.

### 2.2. Tập thuộc tính, siêu khóa và khóa ứng viên

Các khái niệm nền:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Định thức (determinant)** | Vế trái `X` trong phụ thuộc hàm `X → Y` | `department_id` trong `department_id → department_name` |
| **Siêu khóa (superkey)** | Tập thuộc tính đủ phân biệt duy nhất mọi hàng hợp lệ | `employee_id`; hoặc `(employee_id, department_id)` nếu `employee_id` đã duy nhất |
| **Khóa ứng viên (candidate key)** | Siêu khóa **tối thiểu**: bỏ bất kỳ thành phần nào sẽ không còn đủ định danh | `employee_id` trong ví dụ đang xét |
| **Khóa chính (primary key)** | Một khóa ứng viên được chọn và khai báo làm định danh chính trong SQL | `PRIMARY KEY (employee_id)` |
| **Thuộc tính khóa (prime attribute)** | Thuộc tính xuất hiện trong **ít nhất một** khóa ứng viên | `employee_id`; có thể có nhiều thuộc tính khóa nếu nhiều khóa ứng viên |
| **Thuộc tính không khóa (non-prime attribute)** | Không xuất hiện trong bất kỳ khóa ứng viên nào | `department_name` trong ví dụ nhân viên |

**Chú ý:** thuật ngữ “thuộc tính khóa” trong định nghĩa 3NF nghĩa là thành viên của **bất kỳ khóa ứng viên nào**, không chỉ của khóa chính mà nhóm phát triển chọn.

### 2.3. Phụ thuộc tầm thường và không tầm thường

Phụ thuộc `X → A` là **tầm thường** nếu `A` đã thuộc `X`. Ví dụ:

```text
(employee_id, department_id) → employee_id
```

luôn đúng về mặt logic và không tạo vấn đề chuẩn hóa.

Ngược lại:

```text
department_id → department_name
```

là **không tầm thường** nếu `department_name` không thuộc vế trái. Điều kiện 3NF được kiểm tra trên các phụ thuộc **không tầm thường**.

## 3. Phụ thuộc bắc cầu hình thành thế nào?

Xét một bảng `EMPLOYEE_DIRECTORY` gộp dữ liệu nhân viên và phòng ban:

| employee_id | employee_name | department_id | department_name | department_phone |
|---:|---|---|---|---|
| 101 | An | D10 | Nền tảng dữ liệu | 028-1001 |
| 102 | Bình | D10 | Nền tảng dữ liệu | 028-1001 |
| 103 | Chi | D20 | Hạ tầng | 028-2001 |
| 104 | Dũng | D10 | Nền tảng dữ liệu | 028-1001 |

Giả sử công ty quy định: mỗi nhân viên thuộc đúng một phòng tại một thời điểm, và mỗi mã phòng xác định duy nhất tên cùng số điện thoại chính thức. Khi đó:

```text
employee_id   → employee_name, department_id
department_id → department_name, department_phone
-------------------------------------------------
employee_id   → department_name, department_phone
```

Dòng cuối được suy ra nhờ **tính bắc cầu của phụ thuộc hàm**:

```text
Nếu A → B và B → C thì A → C.
```

Ở đây có chuỗi:

```mermaid
flowchart LR
    A["employee_id\nKhóa ứng viên"] --> B["department_id\nĐịnh thức trung gian"]
    B --> C["department_name,\ndepartment_phone"]
```

Các thuộc tính `department_name` và `department_phone` phụ thuộc vào khóa nhân viên **thông qua `department_id`**. Nhưng `department_id` **không phải siêu khóa của bảng nhân viên**, vì nhiều nhân viên có thể cùng thuộc phòng D10. Tên và điện thoại phòng ban cũng **không thuộc khóa ứng viên nào** theo giả định của ví dụ.

Đó là kiểu **phụ thuộc bắc cầu của thuộc tính không khóa thông qua một định thức không phải siêu khóa**, khiến lược đồ này vi phạm 3NF.

**Không đồng nhất mọi chuỗi `A → B → C` với lỗi 3NF.** Phụ thuộc bắc cầu là tính chất suy diễn của phụ thuộc hàm; nó chỉ chỉ ra vi phạm 3NF khi xét thêm vai trò của vế trái và thuộc tính vế phải theo tiêu chuẩn chính thức ở phần 5.

## 4. Vì sao bảng gộp tạo ra bất thường dữ liệu?

### 4.1. Bất thường khi cập nhật (*update anomaly*)

Phòng D10 đổi số điện thoại từ `028-1001` thành `028-9999`. Nếu dữ liệu phòng ban nằm trên mỗi hàng nhân viên, ứng dụng phải sửa **tất cả các hàng có `department_id = 'D10'`**.

Nếu nhân viên 101 được sửa nhưng 102 và 104 chưa sửa, cùng một mã phòng D10 sẽ xuất hiện với **nhiều số điện thoại**, trái với phụ thuộc `department_id → department_phone`.

### 4.2. Bất thường khi thêm (*insertion anomaly*)

Công ty muốn tạo phòng mới D30 trước khi tuyển nhân viên. Nếu chỉ có bảng nhân viên gộp, không có hàng nhân viên nào để chứa thông tin phòng D30. Cố thêm một hàng “nhân viên giả” sẽ sai ngữ nghĩa và có thể vi phạm khóa chính hoặc các trường bắt buộc.

### 4.3. Bất thường khi xóa (*deletion anomaly*)

Nếu nhân viên Chi là người duy nhất ở D20 và ta xóa hàng của Chi, toàn bộ thông tin **tên và số điện thoại của phòng D20** cũng biến mất khỏi bảng, dù phòng đó vẫn tồn tại về mặt nghiệp vụ.

| Thao tác | Vấn đề ở bảng gộp | Nguyên nhân |
|---|---|---|
| Cập nhật số điện thoại phòng | Có thể phải sửa nhiều hàng và tạo bản sao mâu thuẫn | Thuộc tính phòng bị lặp theo nhân viên |
| Thêm phòng chưa có nhân viên | Không có nơi lưu phòng độc lập | Vòng đời phòng và nhân viên bị buộc chung |
| Xóa nhân viên cuối cùng của phòng | Có thể làm mất thông tin phòng | Dữ liệu phòng nằm trong hàng nhân viên |

Chuẩn hóa nhắm tới **cấu trúc gây bất thường** này, thay vì chỉ viết thêm mã ứng dụng để đồng bộ nhiều bản sao.

## 5. Điều kiện chính thức của dạng chuẩn thứ ba (3NF)

Một lược đồ quan hệ `R` đạt **3NF** nếu đối với **mọi phụ thuộc hàm không tầm thường `X → A`**, trong đó `A` là **một thuộc tính**, có **ít nhất một** điều kiện sau đúng:

1. **`X` là siêu khóa của `R`**, hoặc
2. **`A` là thuộc tính khóa (*prime attribute*)**, nghĩa là `A` thuộc ít nhất một khóa ứng viên của `R`.

Đây là tiêu chuẩn chính xác hơn cách nói nhập môn “mọi thuộc tính không khóa phải phụ thuộc vào khóa, toàn bộ khóa và không phụ thuộc bắc cầu qua thuộc tính không khóa”.

### 5.1. Áp dụng vào bảng nhân viên

Với lược đồ:

```text
R(employee_id, employee_name, department_id, department_name, department_phone)
```

và các phụ thuộc hàm đã nêu, `employee_id` là khóa ứng viên duy nhất theo giả định bài toán.

Kiểm tra hai nhóm phụ thuộc:

| Phụ thuộc hàm | Vế trái là siêu khóa? | Vế phải là thuộc tính khóa? | Kết luận |
|---|---|---|---|
| `employee_id → employee_name` | Có | Không cần xét thêm | Đạt |
| `employee_id → department_id` | Có | Không cần xét thêm | Đạt |
| `department_id → department_name` | **Không** | **Không** | **Vi phạm 3NF** |
| `department_id → department_phone` | **Không** | **Không** | **Vi phạm 3NF** |

Tính duy nhất của `employee_id` **không sửa được** vi phạm do định thức `department_id` gây ra.

### 5.2. 3NF không đơn giản là “mọi vế trái phải là khóa”

Nếu phát biểu rằng **mọi phụ thuộc hàm không tầm thường đều phải có siêu khóa ở vế trái**, ta đang mô tả điều kiện của **BCNF** (*Boyce–Codd Normal Form*), mạnh hơn 3NF.

3NF cho phép thêm trường hợp **vế phải là thuộc tính khóa**, dù vế trái không phải siêu khóa. Ngoại lệ này quan trọng trong những lược đồ có **nhiều khóa ứng viên**.

### 5.3. Ví dụ đạt 3NF nhưng chưa đạt BCNF

Xét lược đồ trừu tượng:

```text
R(A, B, C)
F = { AB → C, C → B }
```

Theo các phụ thuộc đã cho, các khóa ứng viên là:

- `(A, B)`: từ `AB → C` suy ra đủ `A, B, C`.
- `(A, C)`: từ `C → B` suy ra đủ `A, B, C`.

`C` **không** là siêu khóa vì từ `C` chỉ suy ra `B` và `C`, không suy ra `A`. Tuy nhiên, `B` là **thuộc tính khóa** vì nó thuộc khóa ứng viên `(A, B)`.

Với phụ thuộc `C → B`:

- Vế trái `C` không phải siêu khóa.
- Vế phải `B` là thuộc tính khóa.

Vì vậy **3NF cho phép phụ thuộc này**, còn **BCNF không cho phép**. Ví dụ này nhắc rằng câu “3NF loại bỏ mọi phụ thuộc bắc cầu” chỉ là **mẹo nhớ gần đúng**, không phải định nghĩa đủ chính xác cho mọi lược đồ.

## 6. Phân biệt 1NF, 2NF, 3NF và BCNF

| Dạng chuẩn | Ý tưởng chính để kiểm tra | Vấn đề tiêu biểu |
|---|---|---|
| **1NF** | Thuộc tính có giá trị đơn theo miền dữ liệu đã mô hình hóa; tránh nhóm cột lặp biểu diễn nhiều giá trị cùng loại | `phone_1, phone_2, phone_3` hoặc một ô bị dùng để nhồi nhiều số điện thoại không được mô hình hóa |
| **2NF** | Đạt 1NF và không có thuộc tính **không khóa** phụ thuộc vào **một phần thực sự** của bất kỳ khóa ứng viên nào | `(student_id, course_id) → grade` nhưng `course_id → course_name` |
| **3NF** | Với mọi FD không tầm thường `X → A`, `X` là siêu khóa **hoặc** `A` là thuộc tính khóa | `department_id → department_name` trong bảng nhân viên, khi `department_id` không là siêu khóa và `department_name` không thuộc khóa |
| **BCNF** | Với mọi FD không tầm thường `X → A`, **`X` phải là siêu khóa** | Trường hợp 3NF có ngoại lệ thuộc tính khóa như `C → B` ở phần 5.3 |

Lược đồ đạt BCNF thì đạt 3NF; đạt 3NF thì đạt 2NF; đạt 2NF thì đạt 1NF, theo các định nghĩa thông dụng của chuẩn hóa quan hệ.

**Điểm dễ nhầm:** một bảng có khóa chính **một cột** thường không gặp phụ thuộc bộ phận của **khóa chính đó**, nhưng nếu còn **khóa ứng viên khác gồm nhiều cột**, phải xét cả các khóa ứng viên ấy khi kiểm tra 2NF. Với bảng nhân viên ở trên, ta giả định `employee_id` là **khóa ứng viên duy nhất**, vì thế nó không có vấn đề 2NF nhưng vẫn vi phạm 3NF.

## 7. Tách bảng nhân viên sang 3NF

### 7.1. Tách theo định thức tạo phụ thuộc bắc cầu

Từ phụ thuộc:

```text
department_id → department_name, department_phone
```

ta tạo bảng **`DEPARTMENTS`** để mỗi phòng chỉ lưu thông tin một lần. Bảng **`EMPLOYEES`** giữ thông tin nhân viên và mã phòng đang phụ thuộc:

```text
DEPARTMENTS(
    department_id,
    department_name,
    department_phone
)
PK: department_id

EMPLOYEES(
    employee_id,
    employee_name,
    department_id
)
PK: employee_id
FK: department_id -> DEPARTMENTS(department_id)
```

```mermaid
erDiagram
    DEPARTMENTS ||--o{ EMPLOYEES : "có nhân viên"
    DEPARTMENTS {
        varchar department_id PK
        varchar department_name
        varchar department_phone
    }
    EMPLOYEES {
        bigint employee_id PK
        varchar employee_name
        varchar department_id FK
    }
```

Sơ đồ trên cho phép một phòng có **0 hoặc nhiều nhân viên** và mỗi nhân viên **bắt buộc thuộc một phòng** trong phiên bản bài toán này. Nếu nghiệp vụ cho phép nhân viên chưa được phân phòng, cột `department_id` trong bảng `employees` có thể được thiết kế nullable, nhưng khi đó phải diễn giải lại quy tắc nghiệp vụ về trạng thái chưa phân phòng.

### 7.2. Điều gì thay đổi?

| Trước khi tách | Sau khi tách |
|---|---|
| Tên và điện thoại phòng xuất hiện trên mọi hàng nhân viên | Tên và điện thoại phòng chỉ có một hàng trong `departments` |
| Sửa điện thoại phòng phải cập nhật nhiều bản ghi nhân viên | Sửa **một** hàng phòng |
| Không lưu được phòng chưa có nhân viên một cách tự nhiên | Thêm `departments` mà chưa cần có `employees` |
| Xóa nhân viên cuối cùng có thể làm mất dữ liệu phòng | Xóa nhân viên không xóa hàng phòng |
| Cần kiểm soát trùng thông tin phòng theo ứng dụng | PK của `departments` và FK từ `employees` cưỡng chế liên kết |

**Chuẩn hóa không xóa liên hệ giữa nhân viên và phòng ban**. Nó làm cho mối liên hệ được biểu diễn bằng **khóa ngoại**, còn `JOIN` giúp lấy lại thông tin tổng hợp khi cần đọc.

## 8. Ví dụ SQL PostgreSQL từ thiết kế gộp đến 3NF

Các lệnh SQL dưới đây minh họa trên một **cơ sở dữ liệu thực hành trống**. Để tránh trùng bảng, phần minh họa dữ liệu gộp dùng tên `employee_directory_flat`; thiết kế chuẩn hóa dùng `departments` và `employees`.

### 8.1. Mô phỏng bảng gộp

```sql
CREATE TABLE employee_directory_flat (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    department_id VARCHAR(10) NOT NULL,
    department_name VARCHAR(100) NOT NULL,
    department_phone VARCHAR(30) NOT NULL
);

INSERT INTO employee_directory_flat
    (employee_id, employee_name, department_id,
     department_name, department_phone)
VALUES
    (101, 'An',  'D10', 'Nền tảng dữ liệu', '028-1001'),
    (102, 'Bình','D10', 'Nền tảng dữ liệu', '028-1001'),
    (103, 'Chi', 'D20', 'Hạ tầng',       '028-2001'),
    (104, 'Dũng','D10', 'Nền tảng dữ liệu', '028-1001');
```

Một ví dụ cập nhật **không đầy đủ** để thấy nguy cơ bất nhất:

```sql
-- Minh họa bất thường: chỉ một hàng D10 được thay số điện thoại.
UPDATE employee_directory_flat
SET department_phone = '028-9999'
WHERE employee_id = 101;
```

Từ lúc này, bảng ghi hai số điện thoại khác nhau cho cùng phòng D10, dù nghiệp vụ chỉ có **một số chính thức**.

Để phát hiện phòng có nhiều hơn một số điện thoại khác nhau:

```sql
SELECT
    department_id,
    COUNT(DISTINCT department_phone) AS different_phone_count
FROM employee_directory_flat
GROUP BY department_id
HAVING COUNT(DISTINCT department_phone) > 1;
```

Kết quả chứa `D10` với `different_phone_count = 2`. Đây là một cách tìm dấu hiệu bất nhất, nhưng **không thay thế chuẩn hóa**, vì tập dữ liệu vẫn có thể mâu thuẫn theo các quy tắc khác chưa được kiểm tra.

### 8.2. Tạo hai bảng chuẩn hóa

```sql
CREATE TABLE departments (
    department_id VARCHAR(10) PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL,
    department_phone VARCHAR(30) NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    department_id VARCHAR(10) NOT NULL,
    CONSTRAINT employees_department_fk
        FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);
```

Đây là hai bảng 3NF theo các phụ thuộc đã giả định:

- Trong `departments`: `department_id → department_name, department_phone`, với `department_id` là khóa chính.
- Trong `employees`: `employee_id → employee_name, department_id`, với `employee_id` là khóa chính.

Cả hai còn đạt **BCNF** xét trên các phụ thuộc đã nêu; đây là kết quả cụ thể của ví dụ, không phải lời hứa rằng mọi phép tách 3NF luôn sinh ra BCNF.

### 8.3. Nạp dữ liệu sạch

Vì bảng gộp đã được cố ý làm **bất nhất** ở phần 8.1, ta không thể chuyển toàn bộ số điện thoại sang bảng phòng mà không quyết định **giá trị nào đúng**. Trong thực tế phải đối chiếu nguồn dữ liệu chuẩn và xử lý mâu thuẫn trước khi di trú.

Ở đây giả định điện thoại chuẩn của D10 là `028-9999`:

```sql
INSERT INTO departments
    (department_id, department_name, department_phone)
VALUES
    ('D10', 'Nền tảng dữ liệu', '028-9999'),
    ('D20', 'Hạ tầng', '028-2001');

INSERT INTO employees (employee_id, employee_name, department_id)
VALUES
    (101, 'An',   'D10'),
    (102, 'Bình', 'D10'),
    (103, 'Chi',  'D20'),
    (104, 'Dũng', 'D10');
```

Có thể thêm phòng D30 **chưa có nhân viên**:

```sql
INSERT INTO departments
    (department_id, department_name, department_phone)
VALUES ('D30', 'An toàn thông tin', '028-3001');
```

Lúc này D30 tồn tại độc lập trong `departments`, không cần hàng nhân viên giả.

### 8.4. JOIN để đọc thông tin như một bảng gộp

```sql
SELECT
    e.employee_id,
    e.employee_name,
    d.department_id,
    d.department_name,
    d.department_phone
FROM employees AS e
JOIN departments AS d
    ON e.department_id = d.department_id
ORDER BY e.employee_id;
```

Truy vấn trả lại thông tin nhân viên kèm phòng ban ở dạng quen thuộc. Tất cả nhân viên D10 sẽ nhận cùng điện thoại `028-9999` từ **một** hàng phòng; không cần lưu ba bản sao ở ba nhân viên.

### 8.5. Các thao tác trở nên rõ nghĩa

```sql
-- Đổi số điện thoại phòng: sửa một hàng.
UPDATE departments
SET department_phone = '028-1111'
WHERE department_id = 'D10';

-- Chuyển nhân viên 104 sang phòng D20: sửa liên kết FK.
UPDATE employees
SET department_id = 'D20'
WHERE employee_id = 104;

-- Xóa nhân viên 103: phòng D20 vẫn được lưu.
DELETE FROM employees
WHERE employee_id = 103;
```

Nếu ứng dụng cố cập nhật `employees.department_id = 'D99'` khi D99 chưa tồn tại, FK sẽ từ chối. Quy tắc “mã phòng của nhân viên phải hợp lệ” được thực thi trong RDBMS.

### 8.6. Khi muốn xem cả phòng chưa có nhân viên

```sql
SELECT
    d.department_id,
    d.department_name,
    COUNT(e.employee_id) AS employee_count
FROM departments AS d
LEFT JOIN employees AS e
    ON e.department_id = d.department_id
GROUP BY d.department_id, d.department_name
ORDER BY d.department_id;
```

`LEFT JOIN` bảo đảm D30 vẫn xuất hiện với `employee_count = 0`. Dùng `COUNT(e.employee_id)` thay `COUNT(*)` vì hàng mở rộng với `NULL` phía nhân viên không được tính là một nhân viên thực sự.

## 9. Tách bảng phải bảo đảm kết hợp lại không mất thông tin

**Lossless join decomposition** nghĩa là khi tách một quan hệ theo những phụ thuộc hàm hợp lệ, phép nối tự nhiên trên các thuộc tính chung có thể khôi phục lại **đúng các bộ giá trị ban đầu**, không làm mất hàng và không sinh ra các tổ hợp “giả”.

Với lược đồ gốc:

```text
R(employee_id, employee_name, department_id,
  department_name, department_phone)
```

tách thành:

```text
R1(department_id, department_name, department_phone)
R2(employee_id, employee_name, department_id)
```

Tập thuộc tính chung là `{department_id}`. Vì có phụ thuộc:

```text
department_id → department_name, department_phone
```

`department_id` xác định **toàn bộ `R1`**, nên đây là phép tách **không mất thông tin** theo tiêu chuẩn nhị phân kinh điển. Chỉ cần `JOIN` theo `department_id` là khôi phục được nội dung gốc **khi dữ liệu ban đầu tuân thủ các phụ thuộc đã giả định**.

> **Lưu ý về ví dụ di trú:** bảng `employee_directory_flat` ở phần 8.1 đã bị sửa để **cố ý vi phạm phụ thuộc hàm**. Không thể “chứng minh” phép tách tái tạo đúng cả những bản sao mâu thuẫn bằng một giá trị điện thoại chuẩn cho mỗi phòng. Muốn di trú về mô hình 3NF, trước hết phải xác định và sửa dữ liệu sai.

### 9.1. Tách sai có thể tạo hàng giả

Cho một quan hệ ghi sở thích màu của hai người:

| person_id | department_id | favorite_color |
|---:|---|---|
| 1 | D10 | Đỏ |
| 2 | D10 | Xanh |

Nếu tùy tiện tách thành:

```text
R1(person_id, department_id)
R2(department_id, favorite_color)
```

rồi nối theo `department_id`, kết quả thành:

| person_id | department_id | favorite_color |
|---:|---|---|
| 1 | D10 | Đỏ |
| 1 | D10 | **Xanh** |
| 2 | D10 | **Đỏ** |
| 2 | D10 | Xanh |

Hai hàng in đậm là **hàng giả** vì cùng phòng D10 không đồng nghĩa cùng sở thích màu. Ở đây **`department_id → favorite_color` không phải phụ thuộc hàm đúng**. Do đó, không thể tách chỉ vì thấy các hàng có chung mã phòng.

**Bài học:** quyết định tách phải dựa trên **phụ thuộc hàm thực sự** và tiêu chuẩn lossless join; tách bảng theo trực giác “cột nào giống nhau thì gom lại” có thể làm hỏng ý nghĩa dữ liệu.

## 10. Bảo toàn phụ thuộc sau khi tách

Một phép tách tốt còn nên **bảo toàn phụ thuộc (dependency preservation)**: các quy tắc phụ thuộc hàm đã xác định có thể được thực thi hoặc kiểm chứng trên từng quan hệ kết quả, **không phải thực hiện JOIN nhiều bảng để phát hiện vi phạm**.

Trong ví dụ nhân viên:

```text
employee_id → employee_name, department_id
department_id → department_name, department_phone
```

được giữ riêng:

- `employees.employee_id` là PK, bảo đảm `employee_id` xác định một hàng nhân viên.
- `departments.department_id` là PK, bảo đảm `department_id` xác định một hàng phòng.

`FOREIGN KEY` nối hai bảng để bảo đảm **mã phòng của nhân viên tồn tại**. Nó bảo vệ toàn vẹn tham chiếu, khác với việc kiểm tra phụ thuộc hàm trong từng bảng.

Bảng tóm tắt:

| Tiêu chí | Câu hỏi | Trong phép tách ví dụ |
|---|---|---|
| **Lossless join** | JOIN có tái tạo đúng nội dung hợp lệ không? | Có: nối bằng `department_id`, định thức của bảng phòng |
| **Dependency preservation** | Các phụ thuộc quan trọng còn có thể kiểm tra ở bảng riêng không? | Có: các FD được giữ bởi PK tương ứng |
| **Referential integrity** | Nhân viên có tham chiếu phòng không tồn tại không? | Không khi FK được bật và thực thi |
| **Bất biến nghiệp vụ khác** | Mọi quy tắc phức tạp đã được bảo đảm chưa? | Chưa chắc: vẫn cần các kiểm tra phù hợp khác |

Trong các bài toán phức tạp hơn, tách đến **BCNF** có thể làm mất khả năng bảo toàn một số phụ thuộc hàm bằng các kiểm tra cục bộ. Đây là một lý do **3NF** thường là mục tiêu thiết kế thực dụng: với phương pháp tổng hợp 3NF đúng, có thể tạo phép tách **không mất thông tin và bảo toàn phụ thuộc hàm**.

## 11. Quy trình kiểm tra và chuyển một lược đồ về 3NF

Có thể áp dụng quy trình sau để thiết kế hoặc đánh giá một bảng mới.

### Bước 1: Xác định ý nghĩa của một hàng

Viết rõ “một hàng là một **nhân viên**”, “một hàng là một **lần đăng ký môn học**” hay “một hàng là một **dòng hàng trong đơn**”. Nếu không xác định được đơn vị thông tin, rất dễ đưa vào cùng bảng các thuộc tính thuộc nhiều thực thể khác nhau.

### Bước 2: Liệt kê những phụ thuộc hàm được nghiệp vụ bảo đảm

Ví dụ:

```text
employee_id → employee_name, department_id
department_id → department_name, department_phone
```

Nên lấy quy tắc từ tài liệu nghiệp vụ và đối chiếu với người chịu trách nhiệm dữ liệu. Không suy FD chỉ từ vài giá trị mẫu.

### Bước 3: Tìm khóa ứng viên

Một cách tư duy là tính **bao đóng thuộc tính (attribute closure)**. Ký hiệu `X⁺` là tập tất cả thuộc tính suy ra được từ `X` nhờ các phụ thuộc hàm.

Trong ví dụ:

```text
{employee_id}⁺
= {employee_id, employee_name, department_id,
   department_name, department_phone}
```

Vì `employee_id` xác định tất cả thuộc tính của bảng và không thể bỏ bớt thành phần nào, đây là khóa ứng viên.

Ngược lại:

```text
{department_id}⁺
= {department_id, department_name, department_phone}
```

không chứa `employee_id` hay `employee_name`, nên `department_id` **không** là siêu khóa của bảng gộp.

### Bước 4: Kiểm tra các phụ thuộc không tầm thường

Với mỗi phụ thuộc `X → A`, hỏi:

- `A` đã thuộc `X` chưa? Nếu có thì phụ thuộc là tầm thường.
- Nếu không, **`X` có phải siêu khóa không?**
- Nếu không, **`A` có thuộc ít nhất một khóa ứng viên không?**
- Nếu cả hai câu sau đều “không”, lược đồ **vi phạm 3NF**.

Nên tách vế phải nhiều thuộc tính thành các FD một thuộc tính để kiểm tra chính xác, ví dụ `department_id → department_name, department_phone` thành hai phụ thuộc.

### Bước 5: Tạo các quan hệ mới theo định thức phù hợp

Với phụ thuộc phòng ban, tạo `DEPARTMENTS` để lưu thông tin của phòng một lần; giữ `department_id` trong `EMPLOYEES` làm khóa ngoại. Nếu bài toán có nhiều phụ thuộc chồng chéo, cần phương pháp tổng hợp 3NF hệ thống hơn thay vì “cứ tách được là tách”.

### Bước 6: Kiểm chứng lossless join và dependency preservation

Không đủ để mỗi bảng sau khi tách “trông gọn”. Phải xác minh:

- Nối lại có sinh hàng giả hoặc làm mất thông tin không?
- Các phụ thuộc quan trọng có được bảo toàn không?
- Đã giữ đủ khóa chính, khóa ngoại và thuộc tính bắt buộc chưa?

### Bước 7: Tạo SQL, xử lý dữ liệu cũ và thử thao tác

Tạo DDL và migration theo trình tự phù hợp. Kiểm tra dữ liệu cũ vi phạm FD, xử lý xung đột, di chuyển bảng chủ trước bảng con nếu FK yêu cầu; thử thêm, sửa, xóa và JOIN.

Trong hệ đang vận hành, phải cân nhắc **giao dịch**, khóa khi di trú, đồng bộ ứng dụng, độ trễ và kế hoạch chuyển đổi từng bước.

## 12. Ví dụ với khóa ghép: phân biệt 2NF và 3NF

Xét bảng đăng ký môn học giả định:

```text
ENROLLMENT_FLAT(
    student_id,
    course_id,
    course_title,
    instructor_id,
    instructor_name,
    grade
)
```

**Quy tắc của ví dụ:** mỗi sinh viên đăng ký mỗi môn tối đa một lần; mỗi môn có **một giảng viên phụ trách được xác định** trong phạm vi dữ liệu này; một giảng viên có thể phụ trách nhiều môn. Nếu chương trình thực tế có nhiều học kỳ, lớp học phần hoặc lịch sử giảng viên khác nhau, mô hình phải bổ sung các thuộc tính thực thể tương ứng như `course_offering_id` hoặc `term_id`.

Các phụ thuộc:

```text
(student_id, course_id) → grade
course_id              → course_title, instructor_id
instructor_id          → instructor_name
```

Khóa ứng viên của bảng gộp theo giả định là `(student_id, course_id)`.

### 12.1. Vấn đề 2NF xuất hiện trước

`course_title` và `instructor_id` phụ thuộc vào riêng `course_id`, vốn là **một phần** của khóa ứng viên ghép. Đây là **phụ thuộc bộ phận**, khiến bảng vi phạm 2NF.

Tách thành:

```text
ENROLLMENTS(student_id, course_id, grade)
COURSES(course_id, course_title, instructor_id, instructor_name)
```

giúp loại phụ thuộc bộ phận của bảng đăng ký.

### 12.2. Vấn đề 3NF vẫn còn ở bảng COURSES

Trong `COURSES`, ta có:

```text
course_id     → instructor_id
instructor_id → instructor_name
```

`instructor_id` không là siêu khóa vì một giảng viên có thể dạy nhiều môn; `instructor_name` không thuộc khóa ứng viên. Đây là **phụ thuộc bắc cầu** làm bảng `COURSES` vi phạm 3NF.

Tách tiếp:

```text
INSTRUCTORS(instructor_id, instructor_name)
COURSES(course_id, course_title, instructor_id)
ENROLLMENTS(student_id, course_id, grade)
```

Ví dụ SQL:

```sql
CREATE TABLE instructors (
    instructor_id BIGINT PRIMARY KEY,
    instructor_name VARCHAR(100) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    course_title VARCHAR(150) NOT NULL,
    instructor_id BIGINT NOT NULL REFERENCES instructors(instructor_id)
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id VARCHAR(20) NOT NULL REFERENCES courses(course_id),
    grade NUMERIC(4, 2),
    PRIMARY KEY (student_id, course_id),
    CHECK (grade IS NULL OR grade BETWEEN 0 AND 10)
);
```

Bảng `enrollments` ở đây minh họa **lược đồ tối thiểu** nên chưa khai báo FK từ `student_id` tới bảng `students`, vì bảng ấy chưa được tạo trong ví dụ độc lập này. Trong hệ hoàn chỉnh, nên tạo bảng `students` và khai báo FK tương ứng.

**Kết luận quan trọng:** 2NF xử lý **phụ thuộc bộ phận**; 3NF còn yêu cầu xem xét các phụ thuộc qua **định thức không phải siêu khóa**. Chỉ tách bảng theo một phần của khóa ghép chưa chắc đã đạt 3NF.

## 13. 3NF không thay thế ràng buộc và giao dịch

Sau khi tách bảng, hệ thống vẫn cần kiểm soát dữ liệu:

- **`PRIMARY KEY`**: định danh phòng và nhân viên, ngăn mã trùng.
- **`FOREIGN KEY`**: ngăn nhân viên tham chiếu phòng không tồn tại.
- **`NOT NULL`**: kiểm soát thuộc tính bắt buộc.
- **`UNIQUE`**: bảo vệ mã hoặc thuộc tính khác được nghiệp vụ xác định là duy nhất.
- **`CHECK`**: kiểm soát điều kiện từng hàng, ví dụ phần trăm phải nằm từ 0 đến 100.
- **Giao dịch và kiểm soát đồng thời**: bảo vệ quy trình gồm nhiều câu lệnh khi các phiên cùng thay đổi dữ liệu.

Ví dụ, nếu một nghiệp vụ chuyển nhân viên sang phòng mới đồng thời xóa phòng cũ, các thao tác phải được sắp xếp và chốt theo quy tắc nhất quán. Chuẩn hóa giúp mỗi thông tin có vị trí quản lý rõ, nhưng **không tự quyết định mức cô lập của giao dịch, quyền truy cập hay cách xử lý lỗi**.

### 13.1. Vấn đề NULL và giả định phụ thuộc hàm

Phụ thuộc hàm là khái niệm của mô hình quan hệ logic. Trong SQL thực tế, `NULL` biểu thị giá trị không biết hoặc thiếu, và các phép so sánh với `NULL` có logic ba giá trị. Vì thế, khi chuyển một FD thành ràng buộc SQL, phải xác định **cột nào bắt buộc**, **cách xử lý giá trị thiếu** và **quy tắc duy nhất của RDBMS**.

Một cột `UNIQUE` cho phép `NULL` có thể xử lý nhiều giá trị thiếu theo cách khác nhau giữa các hệ. `PRIMARY KEY` không cho giá trị `NULL`; nếu một mã thực sự là định danh bắt buộc, cần chọn ràng buộc phù hợp và kiểm tra ý nghĩa dữ liệu đầu vào.

### 13.2. Không phải mọi FD đều được RDBMS tự hiểu

Viết lược đồ không làm hệ quản trị “suy luận” mọi quy tắc từ tài liệu nghiệp vụ. Nếu chỉ tạo bảng `employee_directory_flat` với `employee_id PRIMARY KEY`, PostgreSQL **không tự biết** `department_id → department_phone`. Các hàng cùng phòng hoàn toàn có thể có hai số điện thoại khác nhau.

Sau khi chuẩn hóa, `department_id` được đặt làm PK của bảng `departments`, giúp ràng buộc phụ thuộc theo mô hình đã thiết kế. Trong các lược đồ khác, một số FD phức tạp có thể cần `UNIQUE`, bảng bổ sung, trigger hoặc logic giao dịch, tùy khả năng biểu đạt và kiểm tra của hệ quản trị.

## 14. Chuẩn hóa và phi chuẩn hóa có chủ đích

3NF giúp giảm dư thừa và bất thường, nhưng không có nghĩa **mọi truy vấn trên bảng 3NF luôn nhanh nhất**. Khi muốn xem tên phòng cạnh tên nhân viên, ứng dụng phải `JOIN`; đây là thao tác thường gặp và các RDBMS hỗ trợ tốt khi có khóa/chỉ mục thích hợp, nhưng vẫn có chi phí cần đo.

Một số hệ thống **phi chuẩn hóa (denormalization)** sau khi có mô hình nguồn chuẩn để phục vụ đọc nhanh hoặc báo cáo:

- Bảng tổng hợp doanh thu theo ngày.
- Bản sao tên phòng được đưa vào một mô hình đọc chuyên biệt.
- Materialized view được làm mới theo lịch hoặc theo sự kiện.
- Kho dữ liệu phân tích dùng lược đồ sao để tối ưu một tập truy vấn.

Việc phi chuẩn hóa có thể hợp lý nếu có **nguồn sự thật**, chiến lược cập nhật đồng bộ, giới hạn độ trễ và giám sát sai lệch. Nó tạo ra trách nhiệm vận hành mới: dữ liệu bản sao có thể không cập nhật tức thì.

**Không nhầm dữ liệu lịch sử với bản sao dư thừa.** Ví dụ, một đơn hàng lưu **địa chỉ giao hàng tại thời điểm đặt** không nhất thiết vi phạm ý nghĩa chuẩn hóa khi địa chỉ ấy là một **sự kiện lịch sử**, khác với địa chỉ hiện tại của khách hàng. Quyết định phải dựa trên ngữ nghĩa thuộc tính và phụ thuộc hàm thực sự.

## 15. Ngộ nhận thường gặp về 3NF

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Chỉ cần có khóa chính thì bảng đạt 3NF.” | Khóa chính không ngăn các FD như `department_id → department_phone` trong cùng bảng nhân viên. |
| “Mọi phụ thuộc bắc cầu đều vi phạm 3NF.” | Cần xét điều kiện chính thức: vế trái là siêu khóa **hoặc** vế phải là thuộc tính khóa. |
| “3NF bắt buộc vế trái của mọi FD phải là khóa.” | Đây là yêu cầu của **BCNF** với các FD không tầm thường, mạnh hơn 3NF. |
| “Tách càng nhiều bảng càng chuẩn.” | Tách không đúng có thể sinh bộ giả, mất thông tin hoặc làm mất khả năng bảo toàn phụ thuộc. |
| “Có bảng con và khóa ngoại nghĩa là đã đạt 3NF.” | Phải kiểm tra FD **bên trong từng quan hệ** còn lại. |
| “Bảng có khóa chính một cột thì chắc chắn 3NF.” | Vẫn có thể có phụ thuộc bắc cầu qua cột không phải siêu khóa. |
| “Chuẩn hóa tự giải quyết mọi lỗi dữ liệu.” | Vẫn cần PK, FK, `NOT NULL`, `CHECK`, giao dịch và quy tắc nghiệp vụ. |
| “3NF luôn làm truy vấn nhanh hơn.” | Hiệu năng phụ thuộc mẫu truy vấn, chỉ mục, quy mô dữ liệu và kế hoạch thực thi. |
| “Đã tách bảng là mọi cột trùng nội dung đều sai.” | Có những giá trị lịch sử hoặc bản sao phục vụ đọc có chủ đích, phải xét ngữ nghĩa và vận hành. |

## 16. Bài tập tự kiểm tra

### Bài 1. Tìm phụ thuộc bắc cầu

Bảng `BOOKS(book_id, title, publisher_id, publisher_name)` có các phụ thuộc:

```text
book_id      → title, publisher_id
publisher_id → publisher_name
```

Giả sử `book_id` là khóa ứng viên duy nhất; một nhà xuất bản phát hành nhiều sách.

**Câu hỏi:** Bảng có vi phạm 3NF không? Nên tách thế nào?

**Đáp án gợi ý:** Có. `publisher_id` không là siêu khóa của `BOOKS`, còn `publisher_name` không phải thuộc tính khóa. Tách:

```text
PUBLISHERS(publisher_id PK, publisher_name)
BOOKS(book_id PK, title, publisher_id FK)
```

Tên nhà xuất bản được lưu một lần, sách tham chiếu bằng `publisher_id`.

### Bài 2. 2NF hay 3NF?

Cho `REGISTRATIONS(student_id, course_id, course_name, mark)`, khóa ứng viên `(student_id, course_id)`, với:

```text
(student_id, course_id) → mark
course_id → course_name
```

**Câu hỏi:** Vấn đề xuất hiện ở 2NF hay chỉ bắt đầu ở 3NF?

**Đáp án:** Bảng **đã vi phạm 2NF**, vì `course_name` là thuộc tính không khóa phụ thuộc vào **một phần `course_id`** của khóa ứng viên ghép. Tách `COURSES(course_id, course_name)` và `REGISTRATIONS(student_id, course_id, mark)`.

### Bài 3. Kiểm tra điều kiện 3NF chính thức

Cho `R(A, B, C)` với `F = {AB → C, C → B}`. Hai khóa ứng viên là `AB` và `AC`.

**Câu hỏi:** `C → B` có làm vi phạm 3NF không? Có làm vi phạm BCNF không?

**Đáp án:** Không vi phạm 3NF vì `B` thuộc một khóa ứng viên (`AB`), dù `C` không phải siêu khóa. Có vi phạm BCNF vì `C` không phải siêu khóa.

### Bài 4. Phân tích phép tách

Một bảng gốc có:

```text
R(order_id, customer_id, customer_name)
order_id    → customer_id
customer_id → customer_name
```

Giả sử mỗi đơn chỉ có một khách hàng và mỗi mã khách hàng ứng với một tên chuẩn. Đề xuất phép tách **không mất thông tin** và kiểm tra vì sao.

**Đáp án gợi ý:**

```text
ORDERS(order_id PK, customer_id FK)
CUSTOMERS(customer_id PK, customer_name)
```

Giao của hai quan hệ là `customer_id`, và `customer_id → customer_name`, nên `customer_id` xác định toàn bộ `CUSTOMERS`. Phép tách nhị phân này là **lossless** với các FD đã giả định.

### Bài 5. Bắt lỗi khi JOIN sau chuẩn hóa

Cho `departments(department_id PK, department_name)` và `employees(employee_id PK, department_id FK)`. Truy vấn nào lấy được **cả phòng chưa có nhân viên**?

A.

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
JOIN employees AS e ON d.department_id = e.department_id;
```

B.

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
LEFT JOIN employees AS e ON d.department_id = e.department_id;
```

**Đáp án:** **B**. `LEFT JOIN` giữ hàng phòng ban ở phía trái dù không có bản ghi nhân viên tương ứng; khi đó `employee_id` sẽ là `NULL`.

### Bài 6. Phân biệt thuộc tính hiện tại và thuộc tính lịch sử

Bảng `ORDERS` lưu `customer_id` và `shipping_address_at_purchase`. Khách hàng có thể thay đổi `current_address` trong `CUSTOMERS`.

**Câu hỏi:** Có phải địa chỉ giao hàng được lưu ở `ORDERS` nhất thiết là vi phạm 3NF không?

**Đáp án:** **Không nhất thiết**. `shipping_address_at_purchase` là dữ liệu lịch sử của **đơn hàng**; nó có thể khác địa chỉ hiện tại của khách. Nếu quy tắc là `order_id → shipping_address_at_purchase` thì lưu ở đơn có thể đúng. Cần mô tả ngữ nghĩa trước khi kết luận dữ liệu “trùng lặp” hay vi phạm chuẩn hóa.

### Bài 7. Câu hỏi tình huống

Một ứng dụng đang vận hành có 1 triệu bản ghi `employee_directory_flat` và phát hiện cùng `department_id` xuất hiện với các tên phòng khác nhau.

**Câu hỏi:** Có nên dùng ngay `SELECT DISTINCT department_id, department_name` rồi chèn vào `departments` không?

**Đáp án:** Không nên, vì cách đó có thể tạo **nhiều hàng mang cùng `department_id`** nhưng tên khác nhau, vi phạm khóa chính, hoặc che mất bất nhất. Trước hết phải xác định **nguồn chuẩn** cho mỗi phòng, xử lý dữ liệu lỗi, sau đó di trú theo kế hoạch có xác minh số hàng, khóa ngoại, quyền truy cập và tác động ghi đồng thời.

## 17. Ghi nhớ

- **Phụ thuộc hàm** là một quy tắc ngữ nghĩa: `X → Y` nghĩa là các hàng có cùng `X` phải có cùng `Y`.
- **Phụ thuộc bắc cầu** có thể làm các thuộc tính của thực thể khác bị lặp theo khóa của bảng hiện tại; hậu quả là bất thường khi **thêm, cập nhật và xóa**.
- **3NF chính thức:** với mọi FD không tầm thường `X → A`, `X` phải là **siêu khóa**, hoặc `A` phải là **thuộc tính khóa**. Ngoại lệ thuộc tính khóa là điểm phân biệt 3NF với BCNF.
- **Tách bảng đúng** cần bảo đảm **lossless join**, cố gắng **bảo toàn phụ thuộc**, và đặt PK/FK/`NOT NULL` thích hợp để bảo vệ dữ liệu.
- **Chuẩn hóa không thay thế vận hành:** giao dịch, chỉ mục, cập nhật đồng thời, migration và báo cáo phân tích vẫn phải được thiết kế theo nhu cầu thực tế.

Khi gặp một cột bị lặp trên nhiều hàng, đừng vội tách bảng chỉ vì thấy trùng giá trị. Hãy tìm **phụ thuộc hàm được nghiệp vụ bảo đảm**, xác định **khóa ứng viên và định thức**, đối chiếu với điều kiện 3NF rồi chọn phép tách có thể kiểm chứng bằng dữ liệu và SQL.

