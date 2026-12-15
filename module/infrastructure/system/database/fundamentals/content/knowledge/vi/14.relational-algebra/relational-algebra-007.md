# Nối tự nhiên: ý nghĩa lý thuyết và sự phụ thuộc tên thuộc tính

## 1. Một phép nối ngắn gọn nhưng dễ đổi nghĩa

Giả sử một hệ thống quản lý học tập có hai bảng:

- `students(student_id, full_name, status)`: `status` biểu thị **trạng thái tài khoản học viên**, chẳng hạn `ACTIVE` hoặc `INACTIVE`.
- `enrollments(enrollment_id, student_id, course_id, status)`: `status` biểu thị **trạng thái của lượt đăng ký**, chẳng hạn `ENROLLED`, `COMPLETED` hoặc `CANCELLED`.

Ta muốn lấy các lượt đăng ký kèm tên học viên. Một câu lệnh trông rất tiện:

```sql
SELECT *
FROM students NATURAL JOIN enrollments;
```

Người mới học có thể tưởng phép nối sẽ dựa vào `student_id`. Thực tế, **`NATURAL JOIN` tự chọn tất cả các cột trùng tên giữa hai phía**. Trong ví dụ này, nó đòi **cả `student_id` và `status` bằng nhau**. Nhưng hai cột `status` mô tả hai loại trạng thái khác nhau; kết quả có thể rỗng hoặc thiếu hàng một cách khó phát hiện.

Đó là lý do chương **Đại số quan hệ** của **DATABASE_FUNDAMENTALS** cần một bài riêng về **nối tự nhiên (*natural join*)**: phép toán có định nghĩa toán học rõ ràng, nhưng khi chuyển sang SQL, việc suy ra điều kiện nối từ **tên thuộc tính** tạo ra sự phụ thuộc vào cấu trúc lược đồ.

Trong phạm vi nền tảng cơ sở dữ liệu quan hệ và phi quan hệ, khóa, ràng buộc, SQL, giao dịch và thiết kế kho dữ liệu của học phần, người học cần phân biệt **phép nối về mặt lý thuyết** với **lựa chọn cú pháp phù hợp trong ứng dụng thực tế**.

Sau bài học, bạn có thể:

1. Định nghĩa nối tự nhiên bằng điều kiện bằng nhau trên **mọi thuộc tính chung tên**.
2. Tính kết quả nối tự nhiên bằng tay, kể cả trường hợp có nhiều thuộc tính chung.
3. Giải thích vì sao kết quả chỉ giữ **một bản sao** của mỗi thuộc tính dùng để nối.
4. Phân biệt `NATURAL JOIN`, `JOIN ... USING (...)` và `JOIN ... ON ...`.
5. Dự đoán hậu quả khi đổi tên, thêm cột hoặc vô tình dùng lại tên cột.
6. Phân biệt ngữ nghĩa tập hợp của đại số quan hệ với ngữ nghĩa đa tập và `NULL` của SQL.
7. Lựa chọn cách viết truy vấn dễ kiểm soát, kiểm thử và bảo trì.

Các ví dụ SQL dùng **PostgreSQL**; các nguyên lý chính áp dụng rộng rãi cho hệ quản trị quan hệ, còn cú pháp và một số chi tiết triển khai phải đối chiếu theo DBMS.

---

## 2. Nhắc lại các thành phần cần biết của đại số quan hệ

Trong **đại số quan hệ** (*relational algebra*), một quan hệ là tập các bộ (*tuples*) trên những thuộc tính xác định. Mỗi toán tử nhận một hoặc nhiều quan hệ và trả về một quan hệ, giúp ghép những phép biến đổi thành biểu thức phức tạp.

| Ký hiệu | Tên | Tác dụng khái quát |
| --- | --- | --- |
| `σ` (*sigma*) | Chọn (*selection*) | Giữ các hàng thỏa điều kiện |
| `π` (*pi*) | Chiếu (*projection*) | Giữ các thuộc tính cần thiết |
| `×` | Tích Descartes (*Cartesian product*) | Ghép mọi hàng của hai quan hệ |
| `ρ` (*rho*) | Đổi tên (*rename*) | Đặt lại tên quan hệ/thuộc tính cho phù hợp |
| `⋈` | Nối (*join*), khi không có điều kiện thường chỉ nối tự nhiên trong ký hiệu bài học | Ghép các bộ tương thích trên thuộc tính chung |
| `∪`, `−` | Hợp, hiệu | Kết hợp/loại các bộ theo quy tắc tập hợp |

Ví dụ, với quan hệ `Students(student_id, full_name)`, phép:

\[
\pi_{\text{student\_id}}(\text{Students})
\]

lấy thuộc tính `student_id`. Trong đại số quan hệ **tập hợp**, các bộ trùng nhau không được giữ nhiều lần; SQL thông thường có quy tắc khác, sẽ được nói ở mục 9.

Phép nối tự nhiên có thể được giải thích bằng cách kết hợp **tích Descartes, lọc theo thuộc tính chung và chiếu loại bản sao thuộc tính nối**.

## 3. Định nghĩa chính xác của nối tự nhiên

Giả sử có hai quan hệ:

\[
R(A,B,C),\qquad S(B,C,D).
\]

Hai quan hệ có **tập thuộc tính chung tên** là `{B,C}`.

Nối tự nhiên:

\[
R\bowtie S
\]

chỉ giữ các cặp bộ `r` thuộc R và `s` thuộc S thỏa:

\[
r.B=s.B \quad\text{và}\quad r.C=s.C.
\]

Kết quả có lược đồ thuộc tính:

\[
(A,B,C,D).
\]

Trong kết quả, `B` và `C` **mỗi thuộc tính chỉ xuất hiện một lần**, thay vì có `R.B` và `S.B` thành hai cột riêng.

### 3.1. Diễn đạt bằng ngôn ngữ tập hợp

Gọi `attrs(R)` và `attrs(S)` là tập thuộc tính; đặt:

\[
J=\operatorname{attrs}(R)\cap\operatorname{attrs}(S).
\]

Nối tự nhiên lấy các bộ trong R và S sao cho các giá trị **bằng nhau trên tất cả thuộc tính thuộc J**, sau đó hợp nhất những thuộc tính chung thành một thuộc tính trong kết quả.

Có thể viết khái niệm:

\[
R\bowtie S
=
\{\,r\cup s
\mid r\in R,\ s\in S,\
r[J]=s[J]\,\}.
\]

Ở đây `r∪s` là phép hợp hai ánh xạ thuộc tính–giá trị khi chúng tương thích, **không** phải phép `UNION` hai bảng của SQL. Việc so sánh `r[J]=s[J]` biểu thị bằng nhau trên **mọi** thuộc tính trong J.

Có thể hình dung phép nối như việc thực hiện `R × S`, lọc bằng các điều kiện bằng nhau ở mỗi thuộc tính chung, rồi loại các cột trùng theo tên. Khi dùng tích Descartes để xây biểu thức hình thức, cần đổi tên/định danh các bản sao thuộc tính đủ rõ để không nhầm `R.B` với `S.B`.

### 3.2. Phép nối tự nhiên không “tự biết” khóa ngoại

DBMS không xác định điều kiện nối tự nhiên bằng cách đọc:

- `PRIMARY KEY` của bảng nào;
- `FOREIGN KEY` tham chiếu bảng nào;
- quan hệ 1–1 hay 1–N trên sơ đồ ER;
- cột nào “có vẻ là ID”;
- cột nào được ứng dụng xem là khóa nghiệp vụ.

**Điều kiện được suy ra từ các cột cùng tên** có mặt ở cả hai phía. Nếu cột cùng tên không liên quan về ý nghĩa, nối tự nhiên vẫn cố dùng chúng; nếu cột có ý nghĩa liên kết nhưng **khác tên**, nối tự nhiên không tự tìm ra mối liên hệ ấy.

Đây là đặc điểm lý thuyết quan trọng nhất và cũng là nguồn rủi ro lớn nhất trong SQL thực tế.

### 3.3. Mọi thuộc tính chung đều tham gia điều kiện

Trong ví dụ `R(A,B,C)` và `S(B,C,D)`, nối tự nhiên không được phép chỉ kiểm tra `B` rồi bỏ qua `C`.

Nếu chỉ muốn nối theo `B`, cần dùng một **nối có điều kiện** (*theta join/equijoin*) hoặc đổi tên thuộc tính không muốn tham gia trước khi nối; trong SQL, dùng `JOIN ... USING (B)` hoặc `JOIN ... ON R.B = S.B`.

## 4. Tính nối tự nhiên bằng tay với ví dụ nhỏ

Xét quan hệ `Departments(department_id, department_name)`:

| department_id | department_name |
| ---: | --- |
| 10 | Kỹ thuật |
| 20 | Dữ liệu |
| 30 | Vận hành |

Và `Employees(employee_id, department_id, full_name)`:

| employee_id | department_id | full_name |
| ---: | ---: | --- |
| 101 | 10 | An |
| 102 | 10 | Bình |
| 103 | 20 | Chi |

Hai quan hệ có **đúng một** tên thuộc tính chung: `department_id`.

### 4.1. Chọn những cặp tương thích

- Department 10 ghép với nhân viên 101 và 102.
- Department 20 ghép với nhân viên 103.
- Department 30 **không ghép với nhân viên nào**.

Phép nối tự nhiên:

\[
\text{Departments}\bowtie\text{Employees}
\]

cho:

| department_id | department_name | employee_id | full_name |
| ---: | --- | ---: | --- |
| 10 | Kỹ thuật | 101 | An |
| 10 | Kỹ thuật | 102 | Bình |
| 20 | Dữ liệu | 103 | Chi |

Hãy nhận ra hai điểm:

1. `department_id` trong kết quả chỉ có **một cột**, mặc dù có mặt ở cả hai quan hệ đầu vào.
2. Quan hệ kết quả có **ba** bộ; bộ department 30 không xuất hiện vì đây là **nối trong** (*inner natural join*), chỉ giữ những cặp khớp.

### 4.2. Sơ đồ trực quan

```mermaid
flowchart LR
    D["Departments<br/>department_id, department_name"]
    E["Employees<br/>employee_id, department_id, full_name"]
    J["Nối tự nhiên<br/>đối chiếu department_id"]
    O["Kết quả<br/>department_id, department_name,<br/>employee_id, full_name"]
    D --> J
    E --> J
    J --> O
```

Nối tự nhiên **không tự giới hạn một kết quả cho mỗi khoa/phòng**. Nếu một phòng có mười nhân viên, kết quả sẽ có mười bộ tương ứng khi ghép với phòng đó. Bội số phải đọc từ dữ liệu và khóa thực tế, không từ tên toán tử.

## 5. SQL tương ứng: NATURAL JOIN trong PostgreSQL

Để thực hành, tạo các bảng sau trong một cơ sở dữ liệu thử nghiệm mới.

### 5.1. Tạo bảng và dữ liệu

```sql
CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY,
    department_name TEXT NOT NULL
);

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL
                  REFERENCES departments(department_id),
    full_name TEXT NOT NULL
);

INSERT INTO departments(department_id, department_name)
VALUES
    (10, 'Kỹ thuật'),
    (20, 'Dữ liệu'),
    (30, 'Vận hành');

INSERT INTO employees(employee_id, department_id, full_name)
VALUES
    (101, 10, 'An'),
    (102, 10, 'Bình'),
    (103, 20, 'Chi');
```

### 5.2. Thực hiện nối tự nhiên

```sql
SELECT *
FROM departments NATURAL JOIN employees
ORDER BY department_id, employee_id;
```

Kết quả là ba hàng đã tính ở mục 4. PostgreSQL hiểu `NATURAL JOIN` như một nối trong tự suy ra **tất cả** cặp cột trùng tên. Ở đây chỉ có `department_id`.

Dạng có từ khóa đầy đủ cũng có thể viết:

```sql
SELECT *
FROM departments NATURAL INNER JOIN employees;
```

**Không đặt thêm `ON` hoặc `USING` cho một `NATURAL JOIN`** trong cú pháp thông thường của PostgreSQL: `NATURAL` đã tự quyết định tập cột nối. Nếu muốn chỉ định điều kiện, hãy bỏ `NATURAL` và dùng `USING` hoặc `ON`.

### 5.3. So sánh với USING

Với cấu trúc hiện tại, truy vấn dưới đây có cùng điều kiện ghép:

```sql
SELECT *
FROM departments
JOIN employees USING (department_id)
ORDER BY department_id, employee_id;
```

Khác biệt quan trọng là `USING (department_id)` **nêu rõ** cột nào được dùng để nối. Nếu ngày mai hai bảng cùng được thêm một cột tên `status`, truy vấn này vẫn chỉ nối theo `department_id`.

`USING` có thể có nhiều cột:

```sql
-- Ví dụ cú pháp nếu các cột này có mặt ở cả hai phía:
-- JOIN some_table USING (tenant_id, employee_id)
```

Cũng giống `NATURAL JOIN`, `USING` thường cho **một bản sao** của mỗi cột liệt kê trong `USING` ở kết quả `SELECT *`.

### 5.4. So sánh với ON

```sql
SELECT
    e.employee_id,
    e.full_name,
    d.department_id,
    d.department_name
FROM employees AS e
JOIN departments AS d
  ON e.department_id = d.department_id
ORDER BY d.department_id, e.employee_id;
```

Ở đây:

- Điều kiện `e.department_id = d.department_id` xuất hiện tường minh.
- Tên cột có thể **khác nhau** ở hai phía: không bắt buộc cùng tên.
- Người viết quyết định cột nào xuất hiện bằng `SELECT`.
- Khi cần thêm điều kiện, có thể bổ sung chúng ở `ON` mà không phụ thuộc các tên cột ngẫu nhiên giống nhau.

**Trong SQL ứng dụng cần bảo trì**, `JOIN ... ON ...` hoặc `JOIN ... USING (...)` thường dễ kiểm soát ý nghĩa hơn `NATURAL JOIN`.

## 6. Bẫy lớn nhất: cột chung tên nhưng khác ý nghĩa

Bây giờ chuyển sang một bộ dữ liệu học tập mới, độc lập với ví dụ phòng ban.

### 6.1. Hai cột status không nói về cùng một thứ

`students.status` biểu thị **tình trạng tài khoản học viên**:

- `ACTIVE`: có thể sử dụng tài khoản.
- `INACTIVE`: tài khoản tạm không hoạt động.

`enrollments.status` biểu thị **tình trạng lượt đăng ký khóa học**:

- `ENROLLED`: đang đăng ký.
- `COMPLETED`: đã hoàn thành.
- `CANCELLED`: đã hủy.

Cùng tên `status` nhưng **khác miền ý nghĩa**.

### 6.2. Tạo bảng, dữ liệu và FK

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    status TEXT NOT NULL
           CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TABLE courses (
    course_id INTEGER PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL
               REFERENCES students(student_id),
    course_id INTEGER NOT NULL
              REFERENCES courses(course_id),
    status TEXT NOT NULL
           CHECK (status IN ('ENROLLED', 'COMPLETED', 'CANCELLED'))
);

INSERT INTO students(student_id, full_name, status)
VALUES
    (1, 'An', 'ACTIVE'),
    (2, 'Bình', 'ACTIVE'),
    (3, 'Chi', 'INACTIVE');

INSERT INTO courses(course_id, course_name)
VALUES
    (10, 'SQL cơ bản'),
    (20, 'Thiết kế dữ liệu');

INSERT INTO enrollments(
    enrollment_id, student_id, course_id, status
) VALUES
    (101, 1, 10, 'ENROLLED'),
    (102, 1, 20, 'COMPLETED'),
    (103, 2, 10, 'ENROLLED'),
    (104, 3, 10, 'CANCELLED');
```

Bộ dữ liệu có **bốn lượt đăng ký hợp lệ**, vì mọi `student_id` và `course_id` đều tham chiếu đến hàng tồn tại.

### 6.3. NATURAL JOIN đã thêm điều kiện nào?

Truy vấn sau trông có vẻ hợp lý:

```sql
SELECT COUNT(*) AS row_count
FROM students NATURAL JOIN enrollments;
```

Nhưng hai bảng có chung **hai** tên thuộc tính:

```text
students:    student_id, full_name, status
enrollments: enrollment_id, student_id, course_id, status

Tập thuộc tính chung = {student_id, status}
```

Vì vậy, nối tự nhiên tương đương về **điều kiện lọc cặp hàng** với:

```sql
SELECT COUNT(*) AS row_count
FROM students AS s
JOIN enrollments AS e
  ON s.student_id = e.student_id
 AND s.status = e.status;
```

Ở bộ dữ liệu này, các trạng thái `ACTIVE/INACTIVE` không trùng với `ENROLLED/COMPLETED/CANCELLED`, nên **kết quả là 0 hàng**.

Tất cả FK đều hợp lệ; các lượt đăng ký vẫn tồn tại. Truy vấn trả 0 là do **nối thêm hai cột status khác nghĩa**, không phải do bảng thiếu dữ liệu hoặc FK sai.

### 6.4. Truy vấn đúng theo ý định nghiệp vụ

Muốn nối học viên với lượt đăng ký, chỉ dùng `student_id`:

```sql
SELECT
    s.student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.course_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e
  ON s.student_id = e.student_id
ORDER BY e.enrollment_id;
```

| student_id | full_name | student_status | enrollment_id | course_id | enrollment_status |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | An | ACTIVE | 101 | 10 | ENROLLED |
| 1 | An | ACTIVE | 102 | 20 | COMPLETED |
| 2 | Bình | ACTIVE | 103 | 10 | ENROLLED |
| 3 | Chi | INACTIVE | 104 | 10 | CANCELLED |

Hoặc, do hai cột liên kết cùng tên:

```sql
SELECT
    student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e USING (student_id)
ORDER BY e.enrollment_id;
```

Cả hai cách **đặt tên rõ ràng** và trả về **bốn lượt đăng ký**.

**Bài học cốt lõi:** Tên cột trùng nhau chỉ là sự trùng về **ký hiệu**, chưa chứng minh hai cột cùng diễn đạt một sự thật nghiệp vụ.

## 7. Một thay đổi lược đồ có thể làm đổi kết quả truy vấn cũ

Rủi ro đáng chú ý nhất của `NATURAL JOIN` là **phụ thuộc ẩn vào tập tên cột**. Người viết truy vấn không cần sửa dòng SQL nào mà điều kiện nối vẫn có thể thay đổi sau khi lược đồ thay đổi.

### 7.1. Mô phỏng trước và sau khi có cột status

Không cần thay đổi các bảng thật. Ta tạo hai view có tập cột khác nhau:

```sql
CREATE VIEW enrollments_before_status AS
SELECT enrollment_id, student_id, course_id
FROM enrollments;

CREATE VIEW enrollments_with_status AS
SELECT enrollment_id, student_id, course_id, status
FROM enrollments;
```

Bây giờ chạy:

```sql
SELECT COUNT(*) AS n
FROM students NATURAL JOIN enrollments_before_status;
-- 4: chỉ có student_id trùng tên.

SELECT COUNT(*) AS n
FROM students NATURAL JOIN enrollments_with_status;
-- 0: student_id và status đều trùng tên, nhưng giá trị status khác nghĩa.
```

Trong hai câu lệnh, cấu trúc `NATURAL JOIN` giống hệt nhau; chỉ khác các **thuộc tính có mặt ở nguồn bên phải**.

Nếu một ứng dụng ban đầu có bảng đăng ký chưa có `status`, sau đó thêm cột `status` cho mục đích hoàn toàn khác, truy vấn `NATURAL JOIN` cũ có thể **im lặng mất dữ liệu**.

### 7.2. Thêm các cột có tên phổ biến

Tên như `id`, `name`, `code`, `status`, `created_at`, `updated_at` hay `tenant_id` thường xuất hiện ở nhiều bảng.

- `id` bên bảng khách có thể là mã khách, còn `id` bên bảng đơn là mã đơn: hai tên trùng nhưng không phải một khóa nối.
- `created_at` trên hai bảng thường là thời điểm **hai bản ghi khác nhau** được tạo. Yêu cầu hai timestamp bằng nhau là điều kiện không mong muốn.
- `status` của một người học và `status` của một lượt đăng ký không cùng miền giá trị.
- `tenant_id` có thể thật sự cần tham gia khóa liên kết đa thuê bao, nhưng điều đó phải được **quy định tường minh**, không phó mặc cho một sự trùng tên ngẫu nhiên.

Hãy tránh suy nghĩ “thêm cột không liên quan sẽ không ảnh hưởng truy vấn nối”. Điều đó **đúng với điều kiện `ON`/`USING` được chỉ định rõ**, nhưng có thể **sai với `NATURAL JOIN`**.

### 7.3. Đổi tên cột cũng có thể làm mất điều kiện nối

Chiều ngược lại cũng nguy hiểm: khi một cột chung tên được đổi tên ở một phía, điều kiện bằng nhau trên cột đó **biến mất** khỏi `NATURAL JOIN`.

Tệ hơn, nếu sau khi đổi tên **không còn cột nào trùng tên**, phép nối tự nhiên trở thành một **tích Descartes** theo ngữ nghĩa lý thuyết và SQL, có khả năng nhân số hàng lên rất lớn.

Một thay đổi tên chỉ nhằm cải thiện mã nguồn có thể tác động trực tiếp đến **số hàng và nội dung truy vấn** nếu hệ thống dựa vào `NATURAL JOIN`.

## 8. Trường hợp có nhiều thuộc tính chung

Nối tự nhiên có thể rất thuận tiện về mặt lý thuyết khi hai quan hệ cố ý có chung một **khóa ghép**.

Giả sử:

```text
OrderLines(
    order_id, line_no, product_id, quantity
)

ShippedLines(
    order_id, line_no, shipped_quantity
)
```

Ở đây `order_id` và `line_no` là khóa của **một dòng đơn hàng cụ thể**. Nếu thiết kế chỉ muốn ghép những dòng đã được vận chuyển vào dòng đơn tương ứng, cả hai cột đều cần bằng nhau.

### 8.1. Dữ liệu mẫu

`OrderLines`:

| order_id | line_no | product_id | quantity |
| ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 |
| 1001 | 2 | 20 | 1 |
| 1002 | 1 | 10 | 3 |

`ShippedLines`:

| order_id | line_no | shipped_quantity |
| ---: | ---: | ---: |
| 1001 | 1 | 2 |
| 1002 | 1 | 1 |

Nối tự nhiên:

\[
\text{OrderLines}\bowtie\text{ShippedLines}
\]

cho:

| order_id | line_no | product_id | quantity | shipped_quantity |
| ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 | 2 |
| 1002 | 1 | 10 | 3 | 1 |

Dòng `(1001,2)` không xuất hiện vì chưa có hàng giao tương ứng.

### 8.2. SQL mô phỏng bằng VALUES

Để tránh thêm bảng ngoài ví dụ chính, có thể dùng hai biểu thức `VALUES`:

```sql
WITH order_lines(order_id, line_no, product_id, quantity) AS (
    VALUES
        (1001, 1, 10, 2),
        (1001, 2, 20, 1),
        (1002, 1, 10, 3)
),
shipped_lines(order_id, line_no, shipped_quantity) AS (
    VALUES
        (1001, 1, 2),
        (1002, 1, 1)
)
SELECT *
FROM order_lines NATURAL JOIN shipped_lines
ORDER BY order_id, line_no;
```

Kết quả gồm hai hàng. Trong **bài tập lý thuyết**, đây là ví dụ phù hợp để hiểu `⋈` trên một tập tên cột chung có chủ đích.

Tuy nhiên, trong **mã ứng dụng**, cách viết tường minh thường an toàn hơn:

```sql
WITH order_lines(order_id, line_no, product_id, quantity) AS (
    VALUES
        (1001, 1, 10, 2),
        (1001, 2, 20, 1),
        (1002, 1, 10, 3)
),
shipped_lines(order_id, line_no, shipped_quantity) AS (
    VALUES
        (1001, 1, 2),
        (1002, 1, 1)
)
SELECT *
FROM order_lines
JOIN shipped_lines USING (order_id, line_no)
ORDER BY order_id, line_no;
```

Bây giờ dù bảng vận chuyển có thêm cột `quantity` hoặc `product_id` để phục vụ nghiệp vụ riêng, điều kiện ghép vẫn **chỉ sử dụng `order_id` và `line_no`**.

### 8.3. Nối theo một phần khóa ghép gây ghép sai

Nếu chỉ nối theo `line_no`, dòng số 1 của đơn 1001 sẽ có thể ghép nhầm dòng số 1 của đơn 1002; nếu chỉ nối theo `order_id`, dòng 1 và dòng 2 của cùng đơn có thể ghép sai nhau.

**Một cột có cùng tên chưa đủ chứng minh đó là toàn bộ khóa liên kết.** Phải hiểu **khóa ghép** và bội số nghiệp vụ trước khi viết điều kiện nối.

## 9. Các khác biệt giữa đại số quan hệ và SQL thực tế

Đại số quan hệ cổ điển và `NATURAL JOIN` của SQL liên hệ trực tiếp, nhưng không đồng nhất trong mọi chi tiết.

### 9.1. Quan hệ là tập; kết quả SQL thường là đa tập

Trong đại số quan hệ tập hợp, mỗi bộ xuất hiện **một lần**. SQL mặc định làm việc theo ngữ nghĩa **đa tập (*bag semantics*)**: các hàng trùng giá trị có thể cùng xuất hiện nhiều lần, trừ khi ta yêu cầu loại trùng, chẳng hạn bằng `DISTINCT`.

Ví dụ độc lập:

```sql
SELECT COUNT(*) AS joined_rows
FROM (VALUES (1), (1)) AS a(k)
NATURAL JOIN (VALUES (1), (1), (1)) AS b(k);
-- 6
```

Bảng A có hai hàng `k=1`, bảng B có ba hàng `k=1`. SQL ghép **mỗi bản sao ở A với mỗi bản sao ở B**, tạo `2 × 3 = 6` hàng.

Nếu coi A và B là **tập hợp** đơn thuần, cả hai chỉ có một bộ `(1)` và kết quả nối theo tập hợp chỉ có một bộ như vậy.

Nếu muốn loại các hàng trùng sau `JOIN`:

```sql
SELECT DISTINCT k
FROM (VALUES (1), (1)) AS a(k)
NATURAL JOIN (VALUES (1), (1), (1)) AS b(k);
-- Một hàng: k = 1.
```

**Không nên mặc định `NATURAL JOIN` trong SQL tự có `DISTINCT`.** Chọn `DISTINCT` cũng phải hiểu vì sao các hàng lặp xuất hiện; trong ứng dụng, việc đếm sai có thể do quan hệ 1–N thật sự, chứ không phải “dữ liệu thừa” nên loại.

### 9.2. NULL không hoạt động như một giá trị bình thường

Trong lý thuyết quan hệ, ta thường mô tả bằng nhau trên các thuộc tính chung như các giá trị được xác định rõ. SQL có `NULL` và logic ba giá trị.

Với `NATURAL JOIN` thông thường, điều kiện bằng nhau **không cho TRUE** khi hai giá trị của một thuộc tính nối đều là `NULL`.

Ví dụ:

```sql
SELECT *
FROM (
    VALUES
        (1, NULL::INTEGER),
        (2, 10)
) AS a(id, code)
NATURAL JOIN (
    VALUES
        (1, NULL::INTEGER),
        (2, 10)
) AS b(id, code)
ORDER BY id;
```

Kết quả chỉ có:

| id | code |
| ---: | ---: |
| 2 | 10 |

Cặp `id=1, code=NULL` không khớp, vì điều kiện `NULL = NULL` cho `UNKNOWN`, không phải `TRUE`. `NATURAL JOIN` không tự động dùng phép so sánh “cùng NULL thì coi là khớp”.

Nếu nghiệp vụ thật sự yêu cầu so sánh NULL như một trạng thái tương đương, PostgreSQL hỗ trợ biểu thức tường minh `IS NOT DISTINCT FROM`:

```sql
SELECT a.id, a.code
FROM (
    VALUES (1, NULL::INTEGER), (2, 10)
) AS a(id, code)
JOIN (
    VALUES (1, NULL::INTEGER), (2, 10)
) AS b(id, code)
  ON a.id = b.id
 AND a.code IS NOT DISTINCT FROM b.code
ORDER BY a.id;
```

Truy vấn sau có thể giữ cả `id=1` và `id=2`. Đây **không phải** ngữ nghĩa mặc định của `NATURAL JOIN`; chỉ dùng khi quy tắc nghiệp vụ thực sự coi hai giá trị thiếu là tương đương để ghép.

### 9.3. NATURAL JOIN không xác định thứ tự hàng

Không có `ORDER BY`, SQL không bảo đảm thứ tự các hàng trả về. Nhiều ví dụ trong bài dùng `ORDER BY` để kết quả dễ so sánh. Không dựa vào vị trí hàng để nhận diện thứ tự đăng ký hoặc thứ tự sự kiện.

### 9.4. Sự tương thích của kiểu và tên cột

Hai cột chung tên phải có kiểu và toán tử so sánh phù hợp để DBMS thực hiện điều kiện ghép. Nếu các kiểu không thể so sánh, câu lệnh có thể **báo lỗi**, thay vì tự chuyển một cách “thông minh”.

Tên cột trong SQL còn chịu quy tắc chuẩn hóa định danh và dấu ngoặc kép của từng DBMS. PostgreSQL thông thường chuyển định danh không đặt dấu kép về chữ thường; định danh có dấu kép có thể phân biệt cách viết. Không nên dùng khác biệt chữ hoa/chữ thường hoặc dấu kép như một cách “né” điều kiện `NATURAL JOIN`.

## 10. Điều gì xảy ra nếu không có cột chung?

Trong đại số quan hệ, nếu:

\[
\operatorname{attrs}(R)\cap\operatorname{attrs}(S)=\varnothing,
\]

không còn điều kiện bằng nhau nào cần kiểm tra. Mọi cặp bộ đều tương thích, nên:

\[
R\bowtie S=R\times S.
\]

**Nối tự nhiên trở thành tích Descartes** nếu hai lược đồ không có tên thuộc tính chung.

Ví dụ PostgreSQL:

```sql
SELECT COUNT(*) AS row_count
FROM (VALUES (1), (2)) AS a(student_id)
NATURAL JOIN
     (VALUES ('A'), ('B'), ('C')) AS b(course_code);
-- 2 × 3 = 6.
```

Đây là kết quả hợp lệ của quy tắc nối tự nhiên, nhưng có thể là lỗi nghiêm trọng nếu người viết **tưởng rằng hai bảng có một cột khóa liên kết**.

Nếu hai cột có cùng ý nghĩa nhưng tên khác nhau, ví dụ `a.student_id` và `b.learner_id`, `NATURAL JOIN` không biết chúng phải bằng nhau. Cần viết:

```sql
-- Ví dụ nguyên tắc cho hai bảng có cột tên khác nhau:
SELECT a.student_id, b.enrollment_id
FROM table_a AS a
JOIN table_b AS b
  ON a.student_id = b.learner_id;
```

Đoạn trên là **minh họa cú pháp**, không phải truy vấn chạy trên các bảng đã tạo trong bài vì `table_a` và `table_b` chưa được tạo.

**Quy tắc an toàn:** Nếu việc ghép hai bảng là điều kiện bắt buộc để trả lời câu hỏi nghiệp vụ, hãy **chỉ rõ điều kiện**. Đừng để một phép nối trở thành tích Descartes chỉ vì một cột bị đổi tên.

## 11. NATURAL INNER JOIN và NATURAL OUTER JOIN

Từ `NATURAL` có thể được dùng với các dạng nối ngoài khi DBMS hỗ trợ. Trong PostgreSQL có `NATURAL LEFT JOIN`, `NATURAL RIGHT JOIN` và `NATURAL FULL JOIN`.

### 11.1. NATURAL LEFT JOIN vẫn phụ thuộc tất cả cột chung tên

Với các bảng phòng ban và nhân viên:

```sql
SELECT
    department_id,
    department_name,
    employee_id,
    full_name
FROM departments NATURAL LEFT JOIN employees
ORDER BY department_id, employee_id;
```

Kết quả có thêm phòng ban 30:

| department_id | department_name | employee_id | full_name |
| ---: | --- | ---: | --- |
| 10 | Kỹ thuật | 101 | An |
| 10 | Kỹ thuật | 102 | Bình |
| 20 | Dữ liệu | 103 | Chi |
| 30 | Vận hành | NULL | NULL |

Ở `NATURAL LEFT JOIN`, hàng bên trái không có đối tác vẫn được giữ, còn các cột không khớp của phía phải là `NULL`.

Nhưng hãy nhớ: từ `NATURAL` **vẫn yêu cầu khớp trên tất cả cột chung tên**, không chỉ cột FK mong đợi.

### 11.2. Cột status trùng tên khiến LEFT JOIN trông như “không có đăng ký”

Với `students` và `enrollments` ở mục 6:

```sql
SELECT
    student_id,
    full_name,
    enrollment_id
FROM students NATURAL LEFT JOIN enrollments
ORDER BY student_id;
```

Dù có bốn lượt đăng ký, vì `student_id` **và `status`** cùng được so sánh nên không có cặp hàng nào khớp. Kết quả sẽ giữ **ba học viên**, mỗi người có `enrollment_id = NULL`. Điều này dễ khiến báo cáo hiển thị **“không có đăng ký nào”** dù dữ liệu có thật.

Cách viết đúng theo yêu cầu là:

```sql
SELECT
    s.student_id,
    s.full_name,
    e.enrollment_id,
    e.status AS enrollment_status
FROM students AS s
LEFT JOIN enrollments AS e
  ON s.student_id = e.student_id
ORDER BY s.student_id, e.enrollment_id;
```

Truy vấn này trả bốn hàng tương ứng bốn lượt đăng ký, với các trạng thái giữ đúng ngữ nghĩa.

### 11.3. Đếm hàng sau LEFT JOIN

Với phòng ban:

```sql
SELECT
    COUNT(*) AS rows_after_join,
    COUNT(employee_id) AS actual_employees
FROM departments NATURAL LEFT JOIN employees;
-- rows_after_join = 4
-- actual_employees = 3
```

`COUNT(*)` đếm cả hàng phòng ban 30 được giữ lại do `LEFT JOIN`, còn `COUNT(employee_id)` không đếm hàng có `employee_id NULL`.

Trong các truy vấn nối ngoài, hãy đếm **khóa không NULL của bảng con** nếu muốn biết số bản ghi con thật sự tồn tại.

### 11.4. Cột dùng để nối được hợp nhất ở kết quả

Với `NATURAL JOIN` và `USING`, mỗi tên cột nối thường chỉ xuất hiện **một lần** ở kết quả `SELECT *`. Trong các phép nối ngoài, giá trị kết hợp của cột khóa nối phải được hiểu theo phía có dữ liệu: với `LEFT JOIN`, giá trị cột nối đến từ phía trái ở hàng không khớp; với `FULL JOIN`, PostgreSQL có thể tạo cột kết quả chung từ giá trị không NULL ở hai phía theo ngữ nghĩa của nối ngoài.

Vì lý do dễ hiểu và dễ bảo trì, với `FULL OUTER JOIN` có yêu cầu tổng hợp khóa hoặc so khớp phức tạp, nên viết rõ `JOIN ... ON ...` và cách chọn giá trị bằng `COALESCE` khi cần, thay vì dựa vào `SELECT *` và phỏng đoán về cột đã hợp nhất.

## 12. So sánh ba cách nối trong thực tế

| Tiêu chí | `NATURAL JOIN` | `JOIN ... USING (cột)` | `JOIN ... ON điều_kiện` |
| --- | --- | --- | --- |
| Chọn cột nối | **Tự động:** mọi tên chung | **Tường minh:** tên cột liệt kê | **Tường minh:** biểu thức điều kiện |
| Hai cột nối cần cùng tên? | Có | Có | Không |
| Nối theo nhiều cột? | Có, tự chọn mọi tên chung | Có, liệt kê rõ | Có, kết hợp điều kiện |
| Nếu thêm cột cùng tên | **Có thể đổi điều kiện nối** | Điều kiện liệt kê không đổi | Điều kiện viết ra không đổi |
| Nếu không có cột chung | Thành tích Descartes | Không thể dùng `USING` với tên không tồn tại | Có thể chỉ rõ cột khác tên hoặc điều kiện khác |
| Kết quả `SELECT *` có gộp cột khóa? | Có | Có đối với cột liệt kê | Thông thường giữ cột từ cả hai phía |
| Dễ đọc ý định nghiệp vụ? | Thấp trong schema thay đổi | Khá rõ | Rõ nhất khi điều kiện phức tạp |
| Khi nên dùng | Minh họa lý thuyết, truy vấn kiểm soát chặt lược đồ | Hai phía có cùng tên khóa và muốn viết gọn | Phần lớn ứng dụng cần tính rõ ràng và ổn định |

Một quy tắc lựa chọn đơn giản:

- Dùng **`USING (student_id)`** khi hai bảng cùng đặt tên khóa `student_id`, và người đọc cần biết chính xác cột nối.
- Dùng **`ON s.student_id = e.student_id`** khi cần tên khác nhau, điều kiện thêm, hoặc muốn thể hiện đầy đủ ngữ nghĩa.
- Dùng **`NATURAL JOIN`** chủ yếu trong học thuật, truy vấn thăm dò có schema được kiểm soát, hoặc hoàn cảnh mà **tất cả tên cột chung được bảo đảm có cùng ngữ nghĩa** và thay đổi schema được kiểm thử nghiêm ngặt.

`NATURAL JOIN` không “sai” về toán học. Nó **ít tường minh hơn** trong hệ thống mà tên cột và lược đồ có thể thay đổi.

## 13. Tên thuộc tính là một phần của hợp đồng truy vấn

### 13.1. Thực chất NATURAL JOIN là một hợp đồng ngầm

Khi viết:

```sql
SELECT *
FROM A NATURAL JOIN B;
```

ta đang ngầm cam kết rằng:

> **Mọi tên cột trùng nhau trong A và B đều mang cùng ý nghĩa, thuộc cùng miền so sánh và đều phải bằng nhau để hai hàng được ghép.**

Hợp đồng này **không xuất hiện dưới dạng danh sách cột** ngay trong truy vấn. Muốn kiểm tra phải đọc lược đồ tại thời điểm thực thi.

Trong ứng dụng tồn tại nhiều năm, người sửa bảng có thể không biết một truy vấn khác đang nối tự nhiên. Một cột mới phục vụ báo cáo có thể âm thầm thay đổi điều kiện nối của ứng dụng cũ.

### 13.2. SELECT * làm rủi ro lan sang cấu trúc kết quả

Khi lược đồ thay đổi, không chỉ số hàng mà cả **danh sách cột và thứ tự cột trong `SELECT *`** có thể thay đổi. Đặc biệt, `NATURAL JOIN` hợp nhất các tên chung; một cột trước đó xuất hiện riêng ở một bên có thể trở thành cột nối được hợp nhất khi bên kia thêm cột cùng tên.

Những đoạn code dựa vào **vị trí cột**, export CSV, schema của API, báo cáo BI hoặc một view trung gian có thể bị ảnh hưởng.

Để giảm rủi ro:

```sql
SELECT
    s.student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e
  ON s.student_id = e.student_id;
```

Liệt kê các cột trả về giúp **hợp đồng kết quả** rõ ràng, thay vì để nó tự mở rộng theo `SELECT *`.

### 13.3. Alias bảng không thay đổi quy tắc chọn cột của NATURAL JOIN

`AS s` và `AS e` giúp đặt tên tham chiếu cho hai nguồn, nhưng **không** làm `NATURAL JOIN` thôi nhìn các cột chung tên. Muốn thay tên thuộc tính tham gia nối, phải **đổi tên thuộc tính đầu vào** hoặc chọn `ON/USING`.

Ví dụ:

```sql
-- Vẫn ghép theo student_id VÀ status:
SELECT COUNT(*)
FROM students AS s NATURAL JOIN enrollments AS e;
```

Không nên nhầm **đổi tên bảng** với **đổi tên cột**.

### 13.4. Vai trò của phép đổi tên ρ trong đại số quan hệ

Trong lý thuyết, phép `ρ` cho phép đổi tên thuộc tính. Nếu hai quan hệ dùng tên khác nhau cho **cùng một ý nghĩa**, có thể đổi tên để nối tự nhiên theo tên mới. Ngược lại, nếu hai thuộc tính vô tình cùng tên nhưng khác nghĩa, có thể đổi tên một thuộc tính để **ngăn** nó tham gia nối tự nhiên.

Ví dụ SQL dùng phép chiếu tạo tên mới:

```sql
SELECT COUNT(*) AS row_count
FROM students
NATURAL JOIN (
    SELECT
        enrollment_id,
        student_id,
        course_id,
        status AS enrollment_status
    FROM enrollments
) AS e;
-- 4 vì lúc này tên chung chỉ còn student_id.
```

Cách này minh họa tính phụ thuộc **tên thuộc tính** rất rõ. Tuy nhiên, trong mã ứng dụng thông thường, nếu thật sự chỉ muốn ghép theo `student_id`, nên viết `USING (student_id)` hoặc `ON` ngay từ đầu thay vì đổi tên chỉ để `NATURAL JOIN` hoạt động.

## 14. Khóa, FK và bội số: NATURAL JOIN không sửa được mô hình dữ liệu

### 14.1. FK hợp lệ nhưng phép nối vẫn có thể sai

Ở ví dụ học viên, `enrollments.student_id` tham chiếu đúng `students.student_id`. Mọi FK hợp lệ, nhưng `NATURAL JOIN` cho 0 hàng vì thêm điều kiện status.

Do đó:

- **Ràng buộc toàn vẹn tham chiếu** đảm bảo mỗi FK không NULL trỏ đến hàng có khóa phù hợp.
- **Điều kiện nối** quyết định những cặp hàng nào được đưa vào kết quả.
- **Tên thuộc tính chung** không thay thế hiểu biết về PK/FK và ý nghĩa nghiệp vụ.

Không thể nói “có FK nên NATURAL JOIN sẽ tự dùng đúng FK”. Hai cơ chế hoàn toàn khác nhau.

### 14.2. Nối nhiều–một và một–nhiều

`departments.department_id` là PK; mỗi nhân viên có một `department_id` trỏ đến một phòng. Khi nối nhân viên với phòng theo đúng FK–PK, một nhân viên ghép tối đa một phòng, nhưng một phòng có thể xuất hiện nhiều lần trong kết quả theo số nhân viên.

Với hai bảng `employees` và `departments`:

\[
\text{số hàng inner join} = 3
\]

ở dữ liệu minh họa, không phải số phòng là 3 vì trùng ngẫu nhiên, mà vì **ba nhân viên đều có phòng hợp lệ**. Nếu một phòng có 50 nhân viên, nó xuất hiện trong 50 hàng kết quả.

Không suy luận rằng phép nối tự nhiên “tự loại hàng trùng” hoặc “trả một hàng cho mỗi khóa chung”.

### 14.3. Không nhân bản sai khi ghép nhiều bảng

Giả sử `enrollments` có nhiều hàng cho một học viên và `student_messages` cũng có nhiều hàng cho một học viên. Ghép đồng thời cả hai bảng con theo `student_id` có thể nhân số hàng thành tích số lượng lượt đăng ký × số tin nhắn cho cùng học viên.

Đó là vấn đề **bội số của JOIN**, xảy ra với `NATURAL JOIN`, `USING` hoặc `ON` nếu điều kiện đúng theo khóa nhưng hai phía cùng có nhiều hàng.

Khi cần đếm, hãy xác định:

- Một hàng trước JOIN biểu diễn gì?
- Một hàng sau JOIN biểu diễn gì?
- Mục tiêu là đếm học viên, lượt đăng ký, tin nhắn hay cặp đăng ký–tin nhắn?
- Có nên tổng hợp mỗi bảng con **trước khi JOIN** không?

Đừng chỉ thêm `DISTINCT` để che giấu việc chọn sai mức hạt.

## 15. Kiểm thử và đánh giá truy vấn khi schema thay đổi

### 15.1. Kiểm thử bằng dữ liệu có tên cột cố ý trùng nhau

Khi đánh giá một câu lệnh nối, nên thử:

1. Hai bảng chỉ có **khóa mong đợi** trùng tên.
2. Hai bảng có **thêm một cột cùng tên nhưng khác nghĩa**.
3. Cột khóa được **đổi tên** ở một phía.
4. Không còn cột nào chung tên.
5. Dữ liệu có `NULL` ở cột nối.
6. Một khóa phía “một” có nhiều hàng ở phía “nhiều”.
7. Một phía không có hàng khớp, đặc biệt với `LEFT JOIN`.

Những ca kiểm thử này cho thấy `NATURAL JOIN` có thể đổi điều kiện và số hàng ngay cả khi phần văn bản truy vấn không đổi.

### 15.2. Dùng EXPLAIN nhưng đừng nhầm nhanh với đúng

PostgreSQL cho phép xem kế hoạch:

```sql
EXPLAIN
SELECT
    s.student_id, s.full_name, e.enrollment_id
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id;
```

Kế hoạch có thể dùng nested loop, hash join, merge join hay phương án khác tùy số liệu và chỉ mục. Tuy nhiên, **truy vấn chạy nhanh nhưng nối theo cột status sai vẫn là truy vấn sai**.

Ưu tiên thứ tự:

1. **Đúng ngữ nghĩa và số hàng**.
2. **Đúng điều kiện khóa và bộ lọc**.
3. **Đúng cấu trúc kết quả**.
4. **Đo và tối ưu hiệu năng** bằng chỉ mục, thống kê và kế hoạch thực thi.

### 15.3. Chỉ mục trên khóa nối

Trong PostgreSQL, `PRIMARY KEY` thường có chỉ mục hỗ trợ, còn FK ở phía con **không tự tạo một chỉ mục chỉ vì khai báo `REFERENCES`**. Với truy vấn thường lọc và nối theo `student_id`, có thể cân nhắc:

```sql
CREATE INDEX idx_enrollments_student_id
    ON enrollments(student_id);
```

Việc thêm chỉ mục phải dựa vào kích thước, workload và kế hoạch; không đồng nghĩa mọi truy vấn đều tự nhanh hơn. Đặc biệt, chỉ mục **không sửa được** điều kiện ngầm do `NATURAL JOIN` chọn sai.

### 15.4. Các quy tắc rà soát mã nguồn

Trong một pull request có nối bảng, người rà soát nên hỏi:

- Các cột ghép thực sự có **cùng ý nghĩa** không?
- Khóa ghép đã được liệt kê đủ chưa?
- Có điều kiện không liên quan bị đưa vào vì **trùng tên** không?
- Nếu thêm cột `status` hoặc `created_at`, truy vấn có còn đúng không?
- Với `LEFT JOIN`, điều kiện `WHERE` có loại các hàng chưa khớp ngoài ý muốn không?
- `SELECT *` có tạo phụ thuộc vào cấu trúc đầu ra không?
- Phép nối làm thay đổi mức hạt hay nhân số hàng như thế nào?

Một quy ước nhóm hữu ích là **không dùng `NATURAL JOIN` trong mã nghiệp vụ dài hạn** nếu không có lý do rõ và kiểm thử schema đầy đủ; với đại số quan hệ trong bài học, vẫn cần hiểu và tính đúng phép toán.

## 16. Lỗi thường gặp và cách khắc phục

| Nhầm lẫn | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “NATURAL JOIN tự tìm FK” | Nó nối theo **mọi tên cột chung**, không theo metadata FK | Dùng `ON`/`USING` từ quan hệ nghiệp vụ |
| “Tên giống nhau nghĩa là cùng ý nghĩa” | Hai bảng có thể cùng `status`, `id`, `created_at` nhưng khác ý nghĩa | Soát ngữ nghĩa từng cột |
| “NATURAL JOIN chỉ dùng một khóa” | Nếu có nhiều cột chung, nó đòi khớp **tất cả** | Ghi rõ danh sách khóa |
| “Thêm một cột không ảnh hưởng JOIN cũ” | Cột mới cùng tên có thể trở thành **điều kiện mới** | Dùng `USING/ON` và kiểm thử migration |
| “Đổi tên cột chỉ là chuyện trình bày” | Đổi tên có thể xóa điều kiện tự nhiên | Dùng điều kiện tường minh |
| “Không có cột chung thì trả 0” | Không có điều kiện lọc nên thành tích Descartes | Kiểm tra schema và điều kiện |
| “Hai NULL ở cột nối sẽ khớp” | `NULL = NULL` không TRUE trong SQL | Chỉ dùng `IS NOT DISTINCT FROM` khi nghiệp vụ yêu cầu |
| “NATURAL JOIN loại các hàng trùng” | SQL mặc định là **đa tập** | Hiểu bội số; chỉ dùng `DISTINCT` khi đúng ý nghĩa |
| “NATURAL LEFT JOIN luôn lấy đúng số con” | Điều kiện ngầm sai có thể làm con không khớp; `COUNT(*)` còn tính hàng không khớp | Dùng `LEFT JOIN ON`, `COUNT(child_pk)` |
| “Cùng tên `line_no` là đủ để nối” | `line_no` có thể chỉ duy nhất bên trong một đơn | Nối theo cả `order_id` và `line_no` |
| “Tên bảng alias ngăn nối theo status” | Alias bảng không đổi các tên cột | Đổi tên cột ở đầu vào hoặc dùng `ON/USING` |
| “Truy vấn nhanh nghĩa là truy vấn đúng” | Optimizer không biết ý định người dùng | Kiểm tra dữ liệu đầu ra trước khi tối ưu |
| “SELECT * an toàn vì chỉ thay cột mới” | NATURAL JOIN có thể vừa thay điều kiện vừa thay schema kết quả | Liệt kê cột, alias rõ ý nghĩa |

## 17. Bài tập thực hành

Các bài dưới đây dùng bảng `departments`/`employees` ở mục 5 và `students`/`enrollments` ở mục 6, hoặc những quan hệ nhỏ được cung cấp riêng. Hãy **dự đoán kết quả trước**, rồi chạy SQL kiểm tra.

### Bài 1 — Tính nối tự nhiên bằng tay

Cho:

```text
R(A, B)
(1, 10)
(2, 10)
(3, 20)

S(B, C)
(10, 'x')
(10, 'y')
(30, 'z')
```

**Yêu cầu:** Viết lược đồ và tất cả bộ của `R ⋈ S`.

**Đáp án gợi ý:** Lược đồ `(A,B,C)`, kết quả có bốn bộ:

```text
(1, 10, 'x')
(1, 10, 'y')
(2, 10, 'x')
(2, 10, 'y')
```

Bộ `R(3,20)` không có đối tác; bộ `S(30,'z')` cũng vậy.

### Bài 2 — Nhiều tên thuộc tính chung

Cho:

```text
R(id, status, value)
(1, 'OPEN', 100)
(2, 'OPEN', 200)

S(id, status, note)
(1, 'CLOSED', 'a')
(2, 'OPEN', 'b')
```

**Câu hỏi:** Có bao nhiêu bộ trong `R ⋈ S`? Điều kiện nào được dùng?

**Gợi ý:** Chỉ một bộ `(id=2,status='OPEN',value=200,note='b')`. Phép nối so cả `id` và `status`, nên hàng `id=1` không khớp dù ID bằng nhau.

### Bài 3 — Nối khi không có thuộc tính chung

Cho `A(x)` có hai bộ và `B(y)` có ba bộ, không có thuộc tính chung.

**Câu hỏi:** Nối tự nhiên cho bao nhiêu bộ nếu các bộ đầu vào phân biệt và đều được ghép? Vì sao?

**Gợi ý:** Sáu bộ, vì `A ⋈ B = A × B` khi tập tên thuộc tính chung rỗng.

### Bài 4 — Dự đoán từ truy vấn SQL thật

Chạy trên bộ dữ liệu học viên:

```sql
SELECT COUNT(*) AS n
FROM students NATURAL JOIN enrollments;
```

và:

```sql
SELECT COUNT(*) AS n
FROM students JOIN enrollments USING (student_id);
```

**Câu hỏi:** Hai kết quả là bao nhiêu? Hãy kể tên các cột trùng.

**Gợi ý:** `NATURAL JOIN` trả **0** vì trùng `student_id` và `status`; `USING(student_id)` trả **4** vì chỉ dùng ID học viên.

### Bài 5 — Đổi lược đồ mà không đổi truy vấn

Hai view `enrollments_before_status` và `enrollments_with_status` có cùng dữ liệu liên kết, nhưng view thứ hai có thêm cột `status`.

**Yêu cầu:** Giải thích vì sao `students NATURAL JOIN enrollments_before_status` trả bốn hàng, còn phiên bản với `enrollments_with_status` trả không hàng nào.

**Gợi ý:** Tập thuộc tính chung đã thay đổi từ `{student_id}` thành `{student_id,status}`. `NATURAL JOIN` phụ thuộc **tên cột hiện có**, không phụ thuộc một danh sách khóa cố định.

### Bài 6 — Phân biệt JOIN ON và USING

Viết hai câu SQL nối `students` và `enrollments` theo `student_id`, một dùng `USING`, một dùng `ON`. Chỉ xuất `student_id`, `full_name`, `enrollment_id` và **hai trạng thái có alias khác nhau**.

**Gợi ý:**

```sql
SELECT student_id,
       s.full_name,
       s.status AS student_status,
       e.enrollment_id,
       e.status AS enrollment_status
FROM students s
JOIN enrollments e USING (student_id);
```

```sql
SELECT s.student_id,
       s.full_name,
       s.status AS student_status,
       e.enrollment_id,
       e.status AS enrollment_status
FROM students s
JOIN enrollments e
  ON s.student_id = e.student_id;
```

Hai truy vấn trả cùng các hàng ở bộ dữ liệu đã cho.

### Bài 7 — NULL trong cột nối

Hai quan hệ đều có bộ `(id=1,code=NULL)` và bộ `(id=2,code=10)`.

**Câu hỏi:** `NATURAL JOIN` giữ những bộ nào? Nếu nghiệp vụ yêu cầu hai giá trị NULL của `code` được coi là cùng nhóm để ghép, có thể diễn đạt thế nào trong PostgreSQL?

**Gợi ý:** Chỉ giữ bộ `(2,10)` trong nối tự nhiên; dùng `ON a.id=b.id AND a.code IS NOT DISTINCT FROM b.code` nếu quy tắc nghiệp vụ cho phép khớp NULL.

### Bài 8 — Một dòng đơn có khóa ghép

Có `OrderLines(order_id,line_no,quantity)` và `ShipmentLines(order_id,line_no,shipped_quantity)`.

**Câu hỏi:** Vì sao chỉ `USING(line_no)` không đủ? Viết điều kiện phù hợp.

**Gợi ý:** Số dòng chỉ duy nhất trong một đơn; phải dùng `USING(order_id,line_no)` hoặc `ON o.order_id=s.order_id AND o.line_no=s.line_no`.

### Bài 9 — LEFT JOIN và COUNT

Bảng `departments` có ba phòng, `employees` có ba người thuộc hai phòng. Chạy:

```sql
SELECT COUNT(*) AS total_rows,
       COUNT(employee_id) AS employees_found
FROM departments NATURAL LEFT JOIN employees;
```

**Câu hỏi:** Vì sao kết quả là `4` và `3`?

**Gợi ý:** Phòng 10 ghép với hai nhân viên, phòng 20 với một, phòng 30 được giữ một hàng không khớp. `COUNT(*)` đếm cả hàng được giữ; `COUNT(employee_id)` không đếm `NULL`.

### Bài 10 — Rà soát một truy vấn có nguy cơ thay nghĩa

Một hệ thống có `orders(order_id,customer_id,status,created_at)` và `payments(payment_id,order_id,status,created_at)`. Một nhà phát triển viết:

```sql
SELECT *
FROM orders NATURAL JOIN payments;
```

**Yêu cầu:** Chỉ ra điều kiện nối thật, đánh giá vì sao sai lệch, và viết lại truy vấn để tìm các thanh toán thuộc đơn, giữ rõ cả trạng thái và thời điểm.

**Gợi ý:** Phép nối tự nhiên kiểm tra đồng thời `order_id`, `status`, `created_at`; trong khi trạng thái và thời điểm của đơn và thanh toán khác nghĩa. Cách diễn đạt rõ:

```sql
SELECT
    o.order_id,
    o.status AS order_status,
    o.created_at AS order_created_at,
    p.payment_id,
    p.status AS payment_status,
    p.created_at AS payment_created_at
FROM orders AS o
JOIN payments AS p
  ON p.order_id = o.order_id;
```

Đoạn này là bài tập độc lập; `orders` và `payments` chưa được tạo trong script của bài.

### Bài 11 — Cùng ID nhưng khác tên

Một hệ thống lưu `learners(learner_id,name)` và `attempts(attempt_id,student_id,score)`, trong đó `attempts.student_id` tham chiếu `learners.learner_id`.

**Câu hỏi:** Nếu hai bảng không có bất kỳ tên thuộc tính chung nào, `NATURAL JOIN` làm gì? Nên nối thế nào?

**Gợi ý:** Nó thành tích Descartes; nên dùng `ON attempts.student_id=learners.learner_id`. Tên khác nhau **không** làm mối liên hệ nghiệp vụ biến mất, nhưng làm `NATURAL JOIN` không suy ra được nó.

### Bài 12 — Đa tập và phép đếm

`A(k)` có hai hàng `k=1`, `B(k)` có ba hàng `k=1`.

**Câu hỏi:** `SELECT COUNT(*) FROM A NATURAL JOIN B` cho bao nhiêu hàng nếu A và B là bảng SQL với các bản sao như mô tả? Kết quả của đại số quan hệ trên **tập các bộ phân biệt** có bao nhiêu bộ?

**Gợi ý:** SQL trả **6** hàng; nối trên tập hợp phân biệt chỉ có **1** bộ `(1)`.

## 18. Quy trình an toàn trước khi dùng một phép JOIN

Khi cần kết hợp hai tập dữ liệu, có thể đi theo các bước sau:

1. **Xác định mức hạt của mỗi phía.** Một hàng là học viên, lượt đăng ký, dòng đơn hay sự kiện?
2. **Xác định khóa liên kết bằng nghiệp vụ.** Kiểm tra PK, FK, khóa ghép, tenant và thời điểm hiệu lực.
3. **Liệt kê mọi thuộc tính trùng tên.** Nếu dùng `NATURAL JOIN`, mỗi tên này đều thành điều kiện, dù có vẻ không liên quan.
4. **Kiểm tra những tên khác nhưng cùng ý nghĩa.** `NATURAL JOIN` sẽ bỏ qua chúng; `ON` cho phép chỉ rõ.
5. **Chọn cú pháp biểu đạt ý định.** Ưu tiên `USING` hoặc `ON` với danh sách cột tường minh.
6. **Xem xét NULL, bội số và nối ngoài.** Có giữ hàng không khớp không? Một ID ghép ra bao nhiêu hàng? Cần `COUNT(*)` hay `COUNT(child_pk)`?
7. **Chọn các cột đầu ra.** Đặt alias cho các thuộc tính khác nghĩa như `student_status` và `enrollment_status`; tránh phụ thuộc mù quáng vào `SELECT *`.
8. **Thử thay đổi schema.** Thêm một cột trùng tên hoặc đổi tên khóa có làm thay đổi truy vấn không?
9. **Kiểm thử kết quả trước khi tối ưu.** Chỉ sau khi đúng ngữ nghĩa mới xét chỉ mục và kế hoạch thực thi.

Với hai bảng học viên/đăng ký của bài, truy vấn có ý định tường minh và tương đối dễ bảo trì là:

```sql
SELECT
    s.student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.course_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.enrollment_id;
```

Ở đây, điều kiện liên kết là **một quyết định nghiệp vụ được viết ra rõ ràng**, không phụ thuộc việc sau này hai bảng có bao nhiêu thuộc tính trùng tên.

## 19. Tổng kết

**Nối tự nhiên** `R ⋈ S` kết hợp những bộ của hai quan hệ **bằng nhau trên toàn bộ thuộc tính cùng tên**, và kết quả chỉ giữ **một bản sao mỗi thuộc tính chung**. Nó có định nghĩa gọn và quan trọng trong đại số quan hệ, nhưng đem vào SQL ứng dụng sẽ tạo một hợp đồng ngầm với **tên cột của lược đồ tại thời điểm chạy**.

Bốn nguyên tắc cần ghi nhớ:

- **Cùng tên mới tự tham gia nối; không phải cứ có FK là NATURAL JOIN tự tìm đúng FK.**
- **Mọi tên chung đều tham gia điều kiện.** Hai cột `status` khác nghĩa có thể làm mất hàng; thêm hoặc đổi tên cột có thể làm truy vấn cũ đổi nghĩa.
- **Không có tên chung thì nối tự nhiên thành tích Descartes.** SQL còn có `NULL` và đa tập, nên kết quả thực tế có thể khác trực giác về tập hợp thuần túy.
- **Trong truy vấn nghiệp vụ, điều kiện nối tường minh thường an toàn hơn.** Dùng `JOIN ... USING (key)` khi khóa cùng tên hoặc `JOIN ... ON ...` khi cần điều kiện đầy đủ.

Hiểu rõ nối tự nhiên giúp người học đọc đúng biểu thức **đại số quan hệ**, đồng thời viết SQL bền vững khi thiết kế khóa, ràng buộc toàn vẹn, truy cập đồng thời, chỉ mục và xây dựng những nguồn dữ liệu đáng tin cậy của **DATABASE_FUNDAMENTALS**.
