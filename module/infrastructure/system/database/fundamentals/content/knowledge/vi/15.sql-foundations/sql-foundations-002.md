# Các nhóm lệnh định nghĩa, truy vấn, thao tác, phân quyền và giao dịch

> **Chương:** Nền tảng SQL  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một nền tảng học trực tuyến cần **tạo bảng học viên và khóa học**, **tìm các khóa đã đăng ký**, **ghi thêm đăng ký**, **quy định ai được xem hoặc sửa dữ liệu**, đồng thời **bảo đảm đăng ký học và giữ chỗ thành công hoặc thất bại cùng nhau**. Các công việc đó đều có thể liên quan đến SQL, nhưng không thuộc cùng một nhóm lệnh.

SQL (**Structured Query Language**) là ngôn ngữ dùng để mô tả cấu trúc, đọc và thay đổi dữ liệu, quản lý một phần quyền truy cập và điều khiển giao dịch trong hệ quản trị cơ sở dữ liệu quan hệ (RDBMS). Để dễ học, tài liệu thường chia SQL thành năm nhóm: **DDL, DQL, DML, DCL và TCL**.

Các nhóm này là **cách phân loại sư phạm phổ biến**, không phải một ranh giới cứng áp dụng giống hệt cho mọi hệ quản trị. Chẳng hạn, `SELECT` đôi khi được xếp vào DML theo nghĩa rộng, và một số thao tác quản trị có thể được gọi bằng những tên nhóm khác. Điều quan trọng là hiểu **câu lệnh làm gì, ảnh hưởng đến cấu trúc hay dữ liệu nào, ai được phép chạy và có cần giao dịch không**.

Bài học sử dụng cú pháp **PostgreSQL** để minh họa. MySQL, SQL Server, SQLite, Oracle và các hệ quản trị khác có thể khác về cú pháp, quyền, cách tự động commit và mức hỗ trợ một số lệnh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chức năng và ví dụ đại diện cho **DDL, DQL, DML, DCL, TCL**.
2. Tạo và điều chỉnh bảng bằng `CREATE`, `ALTER`; hiểu tác dụng và rủi ro của `DROP`, `TRUNCATE`.
3. Viết `SELECT` với `WHERE`, `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY` và `LIMIT`.
4. Thêm, sửa, xóa dữ liệu bằng `INSERT`, `UPDATE`, `DELETE`; dùng `RETURNING` và xử lý xung đột trong PostgreSQL.
5. Giải thích `GRANT`, `REVOKE`, vai trò (role) và nguyên tắc **phân quyền tối thiểu**.
6. Sử dụng `BEGIN`, `COMMIT`, `ROLLBACK` và `SAVEPOINT` để kiểm soát các thao tác trong một giao dịch.
7. Nhận diện các vấn đề thực tế về `NULL`, ràng buộc, đồng thời, câu lệnh nguy hiểm và khác biệt giữa DBMS.

## 1. Bức tranh tổng quan về năm nhóm lệnh

| Nhóm | Tên đầy đủ | Mục đích chính | Lệnh tiêu biểu |
|---|---|---|---|
| **DDL** | Data Definition Language | Định nghĩa và thay đổi cấu trúc/đối tượng dữ liệu | `CREATE`, `ALTER`, `DROP`, `TRUNCATE` (cách phân loại tùy tài liệu) |
| **DQL** | Data Query Language | Truy vấn, kết hợp, lọc và tổng hợp dữ liệu | `SELECT` |
| **DML** | Data Manipulation Language | Thêm, cập nhật, xóa dữ liệu trong các bảng | `INSERT`, `UPDATE`, `DELETE`, `MERGE` ở DBMS hỗ trợ |
| **DCL** | Data Control Language | Cấp và thu hồi quyền truy cập đối tượng dữ liệu | `GRANT`, `REVOKE` |
| **TCL** | Transaction Control Language | Xác định ranh giới và điểm kiểm soát giao dịch | `BEGIN`/`START TRANSACTION`, `COMMIT`, `ROLLBACK`, `SAVEPOINT` |

Một sơ đồ đơn giản:

```mermaid
flowchart TD
    SQL["SQL"]
    SQL --> DDL["DDL\nĐịnh nghĩa cấu trúc"]
    SQL --> DQL["DQL\nĐọc và truy vấn"]
    SQL --> DML["DML\nThay đổi dữ liệu"]
    SQL --> DCL["DCL\nCấp/thu quyền"]
    SQL --> TCL["TCL\nĐiều khiển giao dịch"]
    DDL --> SCHEMA["Bảng, cột, ràng buộc, chỉ mục"]
    DQL --> RESULT["Kết quả truy vấn"]
    DML --> ROWS["Hàng dữ liệu"]
    DCL --> ACCESS["Quyền truy cập"]
    TCL --> TX["Commit hoặc rollback"]
```

Ví dụ ghép với nền tảng học trực tuyến:

- **DDL:** tạo bảng `students` và `enrollments`.
- **DQL:** liệt kê học viên đang học khóa SQL.
- **DML:** thêm một lượt đăng ký mới.
- **DCL:** cho tài khoản báo cáo chỉ được đọc các bảng cần thiết.
- **TCL:** khi đăng ký, vừa trừ chỗ còn trống vừa ghi lượt đăng ký như **một giao dịch**.

### Phân loại theo mục đích, không chỉ theo việc có dùng từ khóa SQL

Một câu `SELECT` bình thường đọc dữ liệu, nhưng `SELECT ... FOR UPDATE` còn lấy khóa hàng để phối hợp ghi. Một `CREATE TABLE` thay đổi lược đồ, nhưng có thể được thực hiện trong một giao dịch ở PostgreSQL. Một lệnh `INSERT ... RETURNING` vừa thay đổi dữ liệu vừa trả một kết quả.

Vì thế, **DDL/DQL/DML/DCL/TCL giúp định hướng**, còn cách lệnh thực thi, khóa và quyền phụ thuộc DBMS cùng ngữ cảnh giao dịch.

## 2. Bộ dữ liệu thực hành xuyên suốt

Giả sử hệ thống quản lý:

- **Học viên**: mỗi học viên có email duy nhất.
- **Khóa học**: mỗi khóa có mã duy nhất và số chỗ còn lại.
- **Đăng ký**: một học viên đăng ký tối đa một lần vào một khóa trong mô hình minh họa; đăng ký có trạng thái.

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "đăng ký"
    COURSES ||--o{ ENROLLMENTS : "được đăng ký"
    STUDENTS {
        bigint student_id PK
        varchar full_name
        varchar email UK
    }
    COURSES {
        bigint course_id PK
        varchar course_code UK
        integer seats_remaining
    }
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint student_id FK
        bigint course_id FK
        varchar status
    }
```

Các ví dụ dưới đây được trình bày theo thứ tự: **tạo cấu trúc → tạo dữ liệu mẫu → đọc → sửa → phân quyền → giao dịch**. Để thử thực tế, hãy dùng một **cơ sở dữ liệu thực hành**, không chạy nguyên văn các lệnh ghi/xóa trong môi trường sản xuất.

## 3. DDL — Định nghĩa và thay đổi cấu trúc dữ liệu

**DDL (Data Definition Language)** mô tả cấu trúc mà dữ liệu phải tuân theo. Trong cơ sở dữ liệu quan hệ, đây là các đối tượng như bảng, cột, kiểu dữ liệu, khóa, ràng buộc, view và chỉ mục.

### 3.1. CREATE TABLE: tạo bảng và khai báo ràng buộc

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
        CHECK (BTRIM(full_name) <> ''),
    email VARCHAR(200) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(24) NOT NULL UNIQUE,
    title VARCHAR(150) NOT NULL,
    seats_remaining INTEGER NOT NULL DEFAULT 0
        CHECK (seats_remaining >= 0)
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(12) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);
```

Trong DDL này:

| Thành phần | Chức năng |
|---|---|
| `CREATE TABLE` | Tạo đối tượng bảng |
| `BIGINT`, `VARCHAR`, `INTEGER`, `TIMESTAMPTZ` | Chọn kiểu dữ liệu |
| `GENERATED ALWAYS AS IDENTITY` | Cho DBMS cấp mã số định danh kỹ thuật |
| `PRIMARY KEY` | Định danh một hàng, duy nhất và không `NULL` |
| `NOT NULL` | Bắt buộc cột có giá trị |
| `UNIQUE` | Bảo vệ giá trị/tổ hợp giá trị không trùng theo quy tắc DBMS |
| `REFERENCES` | Tạo khóa ngoại, yêu cầu hàng được tham chiếu tồn tại |
| `CHECK` | Kiểm tra điều kiện hợp lệ của giá trị/hàng |
| `DEFAULT` | Giá trị mặc định khi chèn và không cung cấp giá trị cho cột |

Ví dụ, `seats_remaining` phải là số nguyên **không âm**. `UNIQUE(student_id, course_id)` cấm một học viên có hai hàng đăng ký cùng một khóa. **Tạo bảng không có nghĩa bảng đã có dữ liệu**: nếu chưa chèn hàng, bảng có thể hoàn toàn rỗng.

### 3.2. ALTER TABLE: thay đổi lược đồ đã tồn tại

Giả sử sản phẩm cần lưu mô tả cho mỗi khóa học:

```sql
ALTER TABLE courses
ADD COLUMN description TEXT;
```

Bảng `courses` giờ có thêm cột `description`. Với thiết kế ở trên, những hàng cũ nhận `NULL` cho cột mới nếu chưa được điền giá trị. Đây là **thay đổi lược đồ**; các hàng trước đó vẫn tồn tại.

Có thể thêm ràng buộc hoặc đổi thiết kế theo yêu cầu:

```sql
ALTER TABLE courses
ADD CONSTRAINT ck_course_code_nonblank
CHECK (BTRIM(course_code) <> '');
```

Nhưng với hệ thống đã có dữ liệu, lệnh thêm ràng buộc có thể **thất bại nếu các hàng cũ vi phạm**, hoặc ảnh hưởng thời gian khóa và tải ghi. Cần kiểm tra dữ liệu, ứng dụng và kế hoạch triển khai trước khi thay đổi lược đồ.

### 3.3. CREATE INDEX: hỗ trợ truy vấn

```sql
CREATE INDEX idx_enrollments_course_status
ON enrollments (course_id, status);
```

Chỉ mục có thể giúp các truy vấn lọc theo `course_id` và `status` trong điều kiện thích hợp. Nó **không thay đổi số lượt đăng ký nghiệp vụ**. Đổi lại, chỉ mục tiêu tốn dung lượng và tăng chi phí cho một số thao tác ghi.

Không nên tạo chỉ mục theo thói quen. Hãy đo truy vấn và xem kế hoạch bằng `EXPLAIN` trước khi chọn cột và thứ tự cột.

### 3.4. DROP và TRUNCATE: những lệnh cần đặc biệt thận trọng

```sql
-- CHỈ LÀ VÍ DỤ NGUY HIỂM, KHÔNG CHẠY TRÊN DỮ LIỆU CẦN GIỮ:
DROP TABLE enrollments;

-- Xóa toàn bộ các hàng của một bảng, giữ cấu trúc bảng:
TRUNCATE TABLE enrollments;
```

- `DROP TABLE` xóa **đối tượng bảng**, cấu trúc và dữ liệu của bảng. Các ràng buộc phụ thuộc có thể ngăn thao tác hoặc dẫn đến hậu quả khác nếu dùng tùy chọn như `CASCADE`.
- `TRUNCATE` dọn các hàng trong bảng, thường khác `DELETE` về cách thực thi, khóa, trigger và khả năng lọc. Không có điều kiện `WHERE` như `DELETE`.
- `TRUNCATE` thường được xếp với DDL trong tài liệu nhập môn, nhưng phân loại và tính chất giao dịch khác nhau giữa các DBMS.
- Trong PostgreSQL, phần lớn DDL thông thường có thể nằm trong giao dịch và được rollback, bao gồm `TRUNCATE`. **Không được suy ra mọi DBMS hay mọi DDL đều có khả năng rollback giống vậy.**

**Nguyên tắc an toàn:** chỉ thao tác trên cơ sở dữ liệu thực hành; trước khi triển khai lệnh hủy dữ liệu thật, phải kiểm tra đối tượng, quyền, bản sao lưu, phụ thuộc và kế hoạch khôi phục.

### DDL không chỉ giới hạn ở bảng

Các câu lệnh như `CREATE VIEW`, `CREATE INDEX`, `CREATE SCHEMA` hoặc những thay đổi đối tượng khác cũng thuộc phạm vi định nghĩa dữ liệu theo cách gọi phổ biến. Tính năng và cú pháp có thể khác giữa các hệ quản trị.

## 4. Tạo dữ liệu mẫu để minh họa DML và DQL

Sau khi tạo ba bảng ở phần 3, ta chèn dữ liệu dùng xuyên suốt bài:

```sql
INSERT INTO students (full_name, email)
VALUES
    ('An',   'an@example.test'),
    ('Bình', 'binh@example.test');

INSERT INTO courses (course_code, title, seats_remaining)
VALUES
    ('SQL101', 'SQL căn bản',       1),
    ('DB201',  'Thiết kế dữ liệu',  2);
```

Trong bài, giả sử khóa `SQL101` đã có An đăng ký trước đó và **còn một chỗ**; `DB201` chưa có ai đăng ký và còn hai chỗ.

Thêm lượt đăng ký ban đầu của An mà **không đoán mã số tự sinh**:

```sql
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, c.course_id, 'ACTIVE'
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'an@example.test'
  AND c.course_code = 'SQL101';
```

Lúc này:

| Học viên | Khóa | Trạng thái | Chỗ còn lại của khóa |
|---|---|---|---:|
| An | SQL101 | ACTIVE | 1 |
| Bình | Chưa có đăng ký | — | — |
| — | DB201 | Chưa có đăng ký | 2 |

Để đơn giản hóa ví dụ, `seats_remaining` ở dữ liệu ban đầu **đã biểu thị số chỗ còn lại sau lượt đăng ký của An**. Trong hệ thống thật, mọi luồng đăng ký/hủy phải giữ số chỗ này nhất quán bằng một quy trình giao dịch đã được thiết kế. Không được vừa chèn đăng ký vừa trừ chỗ theo nhiều đường ghi không kiểm soát.

**Lưu ý:** ba lệnh `INSERT` ở phần này thuộc **DML**, dù được dùng để chuẩn bị dữ liệu cho các truy vấn.

## 5. DQL — Đọc, lọc, nối và tổng hợp dữ liệu

**DQL (Data Query Language)** thường gắn với lệnh `SELECT`. Nó mô tả **kết quả cần lấy**, còn DBMS quyết định kế hoạch truy cập và xử lý để tạo kết quả.

### 5.1. SELECT: chọn cột cần đọc

```sql
SELECT student_id, full_name, email
FROM students
ORDER BY student_id;
```

`SELECT *` có thể hữu ích khi khám phá dữ liệu, nhưng với API và truy vấn vận hành nên cân nhắc **chỉ lấy những cột cần thiết**. Việc chọn rõ cột giúp tránh truyền dữ liệu thừa và giảm phụ thuộc khi lược đồ thay đổi.

### 5.2. WHERE: lọc hàng theo điều kiện

```sql
SELECT course_code, title, seats_remaining
FROM courses
WHERE seats_remaining > 0
ORDER BY course_code;
```

`WHERE` giữ các hàng có điều kiện là **TRUE**. Nếu điều kiện liên quan `NULL`, SQL có thể cho kết quả **UNKNOWN**, và những hàng đó không được giữ lại.

Để tìm giá trị vắng mặt:

```sql
SELECT course_code
FROM courses
WHERE description IS NULL;
```

Truy vấn này chỉ chạy sau khi đã thực hiện `ALTER TABLE ... ADD COLUMN description` ở phần 3.2. Không dùng `WHERE description = NULL`, vì so sánh thông thường với `NULL` không trả `TRUE`.

### 5.3. JOIN: ghép dữ liệu từ nhiều bảng

```sql
SELECT
    s.full_name,
    c.course_code,
    c.title,
    e.status
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
WHERE e.status = 'ACTIVE'
ORDER BY s.full_name, c.course_code;
```

Với dữ liệu mẫu ban đầu, kết quả có **An – SQL101 – ACTIVE**. `JOIN` ghép bằng khóa ngoại với khóa chính, thay vì phải sao chép tên học viên và tên khóa trong từng dòng đăng ký.

`INNER JOIN` chỉ giữ hàng có phần ghép phù hợp. `LEFT JOIN` giữ các hàng phía trái ngay cả khi phía phải không có bản ghi tương ứng.

### 5.4. GROUP BY và HAVING: nhóm và lọc nhóm

Đếm số lượt đăng ký của từng khóa, kể cả khóa chưa có học viên:

```sql
SELECT
    c.course_code,
    COUNT(e.enrollment_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code
ORDER BY c.course_code;
```

Kết quả ban đầu:

| course_code | enrollment_count |
|---|---:|
| DB201 | 0 |
| SQL101 | 1 |

**Vì sao dùng `COUNT(e.enrollment_id)` mà không phải `COUNT(*)`?** Sau `LEFT JOIN`, khóa không có đăng ký vẫn tạo một hàng kết quả với các cột `e.*` là `NULL`. `COUNT(*)` đếm cả hàng này và có thể trả 1; `COUNT(e.enrollment_id)` chỉ đếm các đăng ký có thật.

Chỉ lấy các khóa có **ít nhất một đăng ký**:

```sql
SELECT
    c.course_code,
    COUNT(e.enrollment_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code
HAVING COUNT(e.enrollment_id) >= 1;
```

- `WHERE` lọc **hàng trước bước nhóm**, theo cách hiểu logic của truy vấn.
- `HAVING` lọc **nhóm sau khi tổng hợp**.

Không thể đơn giản thay `HAVING COUNT(...) >= 1` bằng `WHERE COUNT(...) >= 1` trong truy vấn tổng hợp thông thường.

### 5.5. ORDER BY và LIMIT: thứ tự kết quả

```sql
SELECT course_code, title
FROM courses
ORDER BY course_code ASC
LIMIT 10;
```

Bảng quan hệ không bảo đảm thứ tự hàng mặc định. Nếu phân trang, nên có **thứ tự rõ và ổn định**, thường bổ sung khóa duy nhất khi cột sắp xếp có thể trùng nhau. `LIMIT` giới hạn số hàng trả về; cú pháp phân trang khác giữa các hệ quản trị.

### 5.6. Thứ tự xử lý logic của SELECT

Một cách dễ nhớ cho nhiều truy vấn cơ bản:

1. `FROM` và `JOIN`: xác định nguồn và phép nối.
2. `WHERE`: lọc hàng.
3. `GROUP BY`: tạo nhóm.
4. `HAVING`: lọc nhóm.
5. `SELECT`: tính và chọn biểu thức trả về.
6. `ORDER BY`: sắp xếp kết quả.
7. `LIMIT` hoặc cơ chế giới hạn tương ứng: lấy phần kết quả cần thiết.

Đây là **thứ tự logic để lý giải kết quả**, không phải cam kết thứ tự vật lý mà bộ tối ưu hóa DBMS thực hiện. Truy vấn phức tạp có thêm `DISTINCT`, cửa sổ (window functions), `UNION` và nhiều quy tắc khác.

### SELECT có luôn là thao tác “chỉ đọc”?

Một lệnh `SELECT` thông thường không sửa dữ liệu nghiệp vụ. Tuy nhiên, `SELECT ... FOR UPDATE` trong PostgreSQL có thể **khóa hàng** phục vụ phối hợp cập nhật. Các biểu thức gọi hàm có tác dụng phụ hoặc đọc đối tượng đặc biệt cũng làm khái niệm “chỉ đọc” cần được hiểu theo ngữ cảnh. Không dựa riêng vào từ khóa `SELECT` để quyết định toàn bộ quyền và tác động.

## 6. DML — Thêm, sửa và xóa các hàng dữ liệu

**DML (Data Manipulation Language)** thay đổi trạng thái dữ liệu trong các bảng. DML thường phải đáp ứng kiểu dữ liệu, khóa, `NOT NULL`, `CHECK` và các ràng buộc khác đã khai báo bằng DDL.

### 6.1. INSERT: thêm hàng

Ví dụ tạo một học viên mới:

```sql
INSERT INTO students (full_name, email)
VALUES ('Chi', 'chi@example.test')
RETURNING student_id, full_name, email;
```

`RETURNING` là cú pháp rất hữu ích của PostgreSQL: nó trả về giá trị của hàng vừa ghi, kể cả khóa kỹ thuật do DBMS cấp. Một số hệ quản trị có cơ chế tương tự với cú pháp khác.

Nếu thêm một email đã tồn tại, ràng buộc `UNIQUE(email)` ngăn hai hàng cùng giá trị theo quy tắc đối sánh của DBMS. Ứng dụng cần nhận biết và xử lý lỗi, không nên tự tạo hai hồ sơ rồi dự định sửa sau.

### 6.2. INSERT ... SELECT: thêm từ kết quả truy vấn

```sql
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, c.course_id, 'ACTIVE'
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'chi@example.test'
  AND c.course_code = 'DB201'
RETURNING enrollment_id, student_id, course_id;
```

Đây là DML dùng `SELECT` để xác định các giá trị nguồn. Nó cho thấy các nhóm lệnh không phải các “hộp” hoàn toàn tách biệt: DML có thể chứa truy vấn.

**Lưu ý về ví dụ:** thao tác này minh họa cú pháp, **chưa cập nhật `seats_remaining`**. Khi số chỗ là bất biến nghiệp vụ, phải dùng quy trình giao dịch đồng bộ cả hai thay đổi (xem phần TCL) hoặc thiết kế cách tính số chỗ khác; đừng áp dụng lệnh này như chức năng đăng ký hoàn chỉnh.

### 6.3. UPDATE: sửa những hàng phù hợp

```sql
UPDATE students
SET full_name = 'An Nguyễn'
WHERE email = 'an@example.test'
RETURNING student_id, full_name;
```

Điều kiện `WHERE` quyết định những hàng bị sửa. Nếu bỏ `WHERE`:

```sql
-- MINH HỌA NGUY HIỂM: có thể đổi tên của TẤT CẢ học viên.
UPDATE students
SET full_name = 'Không xác định';
```

Vì thế, khi chỉnh sửa dữ liệu thật, cần:

- Kiểm tra điều kiện bằng `SELECT` trước nếu thích hợp.
- Xác nhận số hàng dự kiến thay đổi.
- Sử dụng giao dịch cho thao tác cần kiểm soát hoặc có khả năng rollback.
- Cân nhắc các cập nhật đồng thời, đặc biệt nếu giá trị được tính dựa trên trạng thái đã đọc trước đó.

### 6.4. DELETE: xóa hàng

```sql
DELETE FROM enrollments
WHERE status = 'CANCELLED'
RETURNING enrollment_id, student_id, course_id;
```

Với dữ liệu mẫu chưa có lượt đăng ký `CANCELLED`, lệnh trên xóa **0 hàng**. Khi xóa dữ liệu có thật, cần xét khóa ngoại và chính sách giữ lịch sử. Đăng ký bị hủy có thể cần **giữ lại với trạng thái `CANCELLED`** thay vì xóa, nếu hệ thống cần kiểm toán.

Không nhầm:

- `DELETE FROM ... WHERE ...`: chọn hàng cần xóa theo điều kiện.
- `DELETE FROM ...` không có `WHERE`: có thể xóa toàn bộ hàng.
- `TRUNCATE TABLE ...`: dọn toàn bộ hàng theo cơ chế riêng, không hỗ trợ `WHERE`.
- `DROP TABLE ...`: xóa cả đối tượng bảng.

### 6.5. UPSERT: xử lý xung đột duy nhất

PostgreSQL hỗ trợ `INSERT ... ON CONFLICT`. Ví dụ, khi một sinh viên đã có đăng ký của cùng khóa, ta muốn bỏ qua bản ghi trùng:

```sql
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, c.course_id, 'ACTIVE'
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'an@example.test'
  AND c.course_code = 'SQL101'
ON CONFLICT (student_id, course_id) DO NOTHING
RETURNING enrollment_id;
```

Vì An đã đăng ký SQL101 trong dữ liệu mẫu, lệnh trả **0 hàng**. Điều đó **không có nghĩa vừa tạo lượt đăng ký thành công**; cần diễn giải rõ cho ứng dụng.

`ON CONFLICT DO UPDATE` cũng có thể được dùng khi nghiệp vụ yêu cầu cập nhật hàng đã có. Tuy nhiên, **trùng khóa không chứng minh dữ liệu đến từ yêu cầu mới là đúng để ghi đè**. Phải kiểm tra quy tắc trạng thái, quyền và tính idempotent trước khi cập nhật.

### 6.6. DML và ràng buộc là hai lớp bổ sung cho nhau

Ví dụ:

- Chèn đăng ký có `student_id` không tồn tại → bị khóa ngoại từ chối.
- Chèn hai đăng ký cùng cặp `(student_id, course_id)` → bị `UNIQUE` từ chối.
- Đặt `seats_remaining = -1` → bị `CHECK` từ chối.
- Cập nhật trạng thái sang mã ngoài tập khai báo → bị `CHECK` từ chối.

Những điều kiện này bảo vệ một số bất biến trong DBMS. Nhưng ràng buộc `CHECK (seats_remaining >= 0)` **không tự bảo đảm** số chỗ đã trừ khớp với mọi lượt đăng ký khi hai câu lệnh ghi chạy rời rạc. Đây là lý do phải hiểu TCL và đồng thời.

## 7. DCL — Quản lý quyền truy cập

**DCL (Data Control Language)** dùng để **cấp hoặc thu hồi quyền** đối với đối tượng dữ liệu. Mục tiêu không chỉ là ngăn truy cập trái phép, mà còn hạn chế một lỗi ứng dụng làm ảnh hưởng những phần dữ liệu nó không có nhiệm vụ sửa.

### 7.1. GRANT và REVOKE

Giả sử hệ thống có một vai trò chỉ dùng để báo cáo. Trong PostgreSQL, người quản trị hoặc chủ sở hữu có quyền phù hợp có thể thiết lập:

```sql
-- Vai trò nhóm không trực tiếp đăng nhập.
CREATE ROLE reporting_readonly NOLOGIN;

-- Giả sử các bảng nằm trong schema public.
GRANT USAGE ON SCHEMA public TO reporting_readonly;

GRANT SELECT ON TABLE
    students,
    courses,
    enrollments
TO reporting_readonly;
```

Một tài khoản đăng nhập đã tồn tại có thể được cấp vai trò nhóm theo chính sách hệ thống:

```sql
-- Minh họa: analyst_account phải đã được tạo và quản trị quyền hợp lệ.
GRANT reporting_readonly TO analyst_account;
```

Để thu hồi quyền đã cấp trực tiếp:

```sql
REVOKE SELECT ON TABLE enrollments
FROM reporting_readonly;
```

**Quan trọng:**

- `CREATE ROLE` là thao tác tạo đối tượng quản trị (thường được xếp vào DDL hoặc các lệnh quản trị), còn `GRANT`/`REVOKE` là các ví dụ DCL tiêu biểu.
- `NOLOGIN` nghĩa là vai trò nhóm không tự đăng nhập; quyền có thể được sử dụng thông qua cơ chế thành viên vai trò khi được cấp đúng.
- Một quyền bị `REVOKE` từ một vai trò **không nhất thiết bị mất hoàn toàn** nếu người dùng vẫn nhận quyền tương đương từ vai trò khác, `PUBLIC` hoặc cơ chế khác.
- Cấp `SELECT` trên các bảng hiện có **không tự cấp quyền trên mọi bảng tạo trong tương lai**. PostgreSQL có `ALTER DEFAULT PRIVILEGES` để quản lý quyền mặc định theo người tạo và schema, nếu cần.
- Quyền tạo vai trò, cấp quyền và quản lý membership phụ thuộc tài khoản thực hiện; những lệnh này không nhất thiết chạy được bằng tài khoản ứng dụng thông thường.

### 7.2. Nguyên tắc phân quyền tối thiểu

| Thành phần | Nhu cầu điển hình | Quyền nên cân nhắc |
|---|---|---|
| Dịch vụ báo cáo | Chỉ đọc các bảng/khung nhìn phục vụ báo cáo | `SELECT` trên đúng đối tượng |
| Dịch vụ đăng ký học | Đọc học viên/khóa, tạo lượt đăng ký và giữ chỗ | Các quyền `SELECT`/`INSERT`/`UPDATE` cần thiết, có thể qua thủ tục kiểm soát |
| Công cụ di chuyển lược đồ | Thay đổi bảng/ràng buộc | Quyền quản trị đối tượng phù hợp trong thời gian triển khai |
| Nhân viên hỗ trợ | Tra cứu và chỉnh một số trường được phê duyệt | Vai trò ứng dụng và chính sách DBMS tương ứng |

**Không nên dùng tài khoản chủ sở hữu toàn bộ cơ sở dữ liệu cho mọi yêu cầu từ ứng dụng.** Cũng cần chú ý:

- Quyền ở **schema** và quyền ở **table** là các lớp khác nhau.
- Quyền truy cập bảng **không thay thế** kiểm tra phạm vi dữ liệu, ví dụ người dùng chỉ được xem học viên thuộc tổ chức của mình; có thể cần chính sách cấp hàng (RLS) và kiểm tra quyền nghiệp vụ.
- Thông tin đăng nhập không được đưa nguyên văn vào mã nguồn hoặc tài liệu công khai.
- Thay đổi quyền trên hệ thống đang chạy phải xét những kết nối và dịch vụ nào đang phụ thuộc quyền đó.

### 7.3. REVOKE không giống DELETE

`REVOKE SELECT` **thu hồi quyền đọc**; nó không xóa dữ liệu bảng. `DELETE` **xóa hàng dữ liệu**; nó không trực tiếp thu hồi quyền của một vai trò. Hai lệnh có mục đích khác nhau và cần phân biệt khi đánh giá tác động.

## 8. TCL — Kiểm soát ranh giới giao dịch

**Giao dịch (transaction)** là đơn vị thao tác cần được quản lý cùng nhau. Các lệnh TCL cho phép xác định khi nào thay đổi trở thành chính thức hoặc bị hủy.

Các lệnh thường gặp:

| Lệnh | Ý nghĩa |
|---|---|
| `BEGIN` hoặc `START TRANSACTION` | Bắt đầu giao dịch rõ ràng |
| `COMMIT` | Xác nhận các thay đổi hợp lệ trong giao dịch |
| `ROLLBACK` | Hủy các thay đổi chưa commit của giao dịch |
| `SAVEPOINT name` | Đánh dấu một điểm phục hồi bên trong giao dịch |
| `ROLLBACK TO SAVEPOINT name` | Hoàn tác thay đổi sau savepoint, giữ giao dịch tiếp tục |
| `RELEASE SAVEPOINT name` | Bỏ một savepoint; không tương đương `COMMIT` toàn giao dịch |

### 8.1. Một giao dịch đơn giản

Giả sử muốn sửa tên hiển thị cho một học viên nhưng chưa chắc cần giữ thay đổi:

```sql
BEGIN;

UPDATE students
SET full_name = 'Bình Trần'
WHERE email = 'binh@example.test';

-- Trong chính giao dịch này, truy vấn có thể nhìn thấy thay đổi vừa thực hiện.
SELECT full_name
FROM students
WHERE email = 'binh@example.test';

ROLLBACK;
```

Vì lệnh cuối là `ROLLBACK`, cập nhật tên chưa commit được hủy. Nếu thay lệnh cuối bằng `COMMIT` và giao dịch thành công, thay đổi sẽ được xác nhận.

Ở nhiều công cụ kết nối, chế độ **autocommit** có thể tự commit từng câu lệnh độc lập. Khi cần nhiều thao tác thành **một đơn vị**, hãy xác định rõ giao dịch thay vì giả định client sẽ giữ mọi câu lệnh trong cùng một giao dịch.

### 8.2. SAVEPOINT: hoàn tác một phần

```sql
BEGIN;

UPDATE students
SET full_name = 'An Nguyễn'
WHERE email = 'an@example.test';

SAVEPOINT before_optional_change;

UPDATE students
SET full_name = 'An A.'
WHERE email = 'an@example.test';

ROLLBACK TO SAVEPOINT before_optional_change;

COMMIT;
```

Sau `COMMIT`, tên được giữ là **An Nguyễn**, vì cập nhật `An A.` xảy ra **sau savepoint** đã bị hoàn tác. Savepoint không làm thay đổi vừa tạo trở nên vĩnh viễn; **chỉ COMMIT toàn giao dịch** mới xác nhận các thay đổi chưa bị rollback.

Trong PostgreSQL, khi một câu lệnh gây lỗi bên trong giao dịch, cần xử lý trạng thái lỗi phù hợp (thường rollback giao dịch, hoặc quay lại savepoint đã tạo đúng cách). Không được tiếp tục chạy các lệnh như thể giao dịch vẫn bình thường.

### 8.3. ACID liên quan thế nào?

Bốn tính chất thường được nhắc đến cùng giao dịch:

- **Atomicity — tính nguyên tử:** nhóm thao tác được xem như một đơn vị; thất bại cần được xử lý sao cho không công bố trạng thái chỉ hoàn thành một phần.
- **Consistency — tính nhất quán:** giao dịch phải duy trì các ràng buộc và bất biến đã được mô hình hóa/thực thi; DBMS không tự biết mọi quy tắc nghiệp vụ chưa khai báo.
- **Isolation — tính cô lập:** điều phối những giao dịch đồng thời; mức cô lập ảnh hưởng dữ liệu được quan sát và các bất thường có thể xảy ra.
- **Durability — tính bền vững:** thay đổi đã commit được DBMS duy trì theo cơ chế lưu trữ/khôi phục và cấu hình độ bền áp dụng.

`BEGIN`/`COMMIT` không thay thế các ràng buộc chính xác, thiết kế khóa hoặc việc xử lý lỗi và retry ở ứng dụng.

## 9. Ví dụ phối hợp DML + TCL: đăng ký và giữ chỗ

Đây là trường hợp cho thấy vì sao cần phân biệt nhóm lệnh nhưng cũng phải **kết hợp** chúng.

### 9.1. Vấn đề nếu ghi rời rạc

Giả sử SQL101 còn đúng **1 chỗ**. Khi Bình đăng ký, hệ thống cần:

1. Kiểm tra và giảm `seats_remaining` của `SQL101` từ 1 xuống 0.
2. Thêm một hàng vào `enrollments` cho Bình và SQL101.
3. Nếu không tìm thấy học viên, hết chỗ hoặc bị trùng đăng ký, **không được mất một chỗ oan**.

Làm hai câu lệnh độc lập có thể khiến hệ thống giảm chỗ nhưng không chèn được đăng ký. Hai kết nối cùng kiểm tra còn chỗ trước khi cập nhật cũng có thể gặp lỗi cạnh tranh.

### 9.2. Dùng một giao dịch và cập nhật có điều kiện

Trong PostgreSQL, ví dụ sau dùng **data-modifying CTE** và `RETURNING`. Bài toán giả định mỗi người đăng ký một khóa tối đa một lần, và **mọi đường cấp/hủy chỗ** đều tuân theo cùng quy tắc quản lý số chỗ.

```sql
BEGIN;

WITH target_student AS (
    SELECT student_id
    FROM students
    WHERE email = 'binh@example.test'
),
reserved_seat AS (
    UPDATE courses
    SET seats_remaining = seats_remaining - 1
    WHERE course_code = 'SQL101'
      AND seats_remaining > 0
      AND EXISTS (SELECT 1 FROM target_student)
    RETURNING course_id
)
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, r.course_id, 'ACTIVE'
FROM target_student AS s
CROSS JOIN reserved_seat AS r
RETURNING enrollment_id, student_id, course_id;

-- ỨNG DỤNG PHẢI KIỂM TRA: chỉ COMMIT khi có đúng một đăng ký thành công.
COMMIT;
```

**Điểm then chốt:** dòng `COMMIT` phía trên minh họa nhánh **thành công**. Trong ứng dụng thật, không được luôn chạy `COMMIT` bất kể kết quả:

- Nếu câu `INSERT ... RETURNING` tạo **1 hàng**, giao dịch có thể commit khi mọi điều kiện nghiệp vụ khác đã thỏa.
- Nếu tạo **0 hàng**, phải xác định nguyên nhân (không có học viên, không có khóa, hết chỗ...) và **rollback hoặc xử lý rõ ràng**, không báo thành công.
- Nếu vi phạm `UNIQUE(student_id, course_id)` do đăng ký trùng, câu lệnh có thể lỗi, khiến giao dịch PostgreSQL cần `ROLLBACK`. Khi rollback, việc trừ chỗ chưa commit cũng bị hoàn tác.
- Nếu hai kết nối cố trừ chỗ cuối cùng, `UPDATE ... WHERE seats_remaining > 0` là thao tác cập nhật có điều kiện trên hàng khóa học. Ở PostgreSQL với cách khóa hàng và cô lập thông thường như `READ COMMITTED`, điều kiện có thể được đánh giá lại khi tranh chấp cùng hàng, tránh cả hai cùng trừ chỗ thành số âm theo mẫu này.

**Ràng buộc `CHECK(seats_remaining >= 0)` vẫn hữu ích nhưng không đủ một mình**: nó cấm số âm, không chứng minh mọi đăng ký và số chỗ luôn khớp nếu các đường ghi khác bỏ qua quy trình.

### 9.3. Bản đồ nhóm lệnh trong ví dụ

| Thành phần | Nhóm chính | Tác dụng |
|---|---|---|
| `CREATE TABLE courses` | DDL | Tạo cột `seats_remaining` và ràng buộc |
| `SELECT student_id ...` | DQL | Tìm học viên cần đăng ký |
| `UPDATE courses` | DML | Giảm số chỗ khi còn chỗ |
| `INSERT INTO enrollments` | DML | Tạo lượt đăng ký |
| `BEGIN`, `COMMIT` hoặc `ROLLBACK` | TCL | Gộp và xác nhận/hủy cả quy trình |
| `GRANT` trên những bảng liên quan | DCL | Cho dịch vụ quyền thực hiện các thao tác được phép |

Đây là **sự phối hợp giữa các nhóm SQL**, không phải “chọn đúng một nhóm duy nhất” cho một chức năng nghiệp vụ.

## 10. TCL và đồng thời: những điều dễ hiểu sai

### 10.1. Hai truy vấn trong cùng giao dịch có nhất thiết thấy cùng dữ liệu?

**Không nhất thiết.** Trong PostgreSQL ở mức mặc định **READ COMMITTED**, mỗi câu lệnh thường có ảnh chụp dữ liệu đã commit tại lúc bắt đầu câu lệnh. Nếu giao dịch khác commit giữa hai lần `SELECT`, hai kết quả có thể khác nhau.

Ở mức `REPEATABLE READ`, các truy vấn thông thường trong một giao dịch quan sát một ảnh chụp ổn định hơn đối với các giao dịch khác, đồng thời vẫn thấy thay đổi do chính giao dịch mình thực hiện. Những chi tiết về mức cô lập và lỗi cạnh tranh khác nhau giữa DBMS.

Ví dụ cú pháp PostgreSQL:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS student_count
FROM students;

SELECT COUNT(*) AS enrollment_count
FROM enrollments;

COMMIT;
```

Không mặc định một giao dịch `READ COMMITTED` sẽ đọc một ảnh chụp không đổi trong toàn bộ thời gian.

### 10.2. Giao dịch không tự biến thao tác ngoài DB thành nguyên tử

Nếu ứng dụng commit đăng ký trong PostgreSQL rồi gửi email hoặc gọi cổng thanh toán, `ROLLBACK` của SQL **không thể tự hoàn tác email đã gửi hoặc giao dịch ở dịch vụ ngoài**. Những quy trình đó có thể cần:

- Idempotency để tránh xử lý lặp.
- Outbox để ghi thông điệp cần phát trong cùng giao dịch nguồn.
- Retry và cơ chế phát hiện lỗi.
- Quy trình bù trừ khi các hệ thống ngoài đã thực hiện một phần.

Đừng nhầm phạm vi giao dịch **bên trong DBMS** với một giao dịch phân tán bao phủ mọi dịch vụ.

### 10.3. DDL có nằm trong giao dịch không?

Ở PostgreSQL, nhiều lệnh như `CREATE TABLE` và `ALTER TABLE` có thể rollback trong giao dịch. Nhưng một số thao tác quản trị có giới hạn riêng; ví dụ `CREATE INDEX CONCURRENTLY` không được chạy bên trong một khối giao dịch thông thường.

Một số DBMS khác có cơ chế **implicit commit** khi thực hiện nhiều lệnh DDL. Vì vậy, trước khi viết script di chuyển lược đồ, cần kiểm tra tài liệu của **DBMS và phiên bản đang dùng**, không suy từ bảng phân loại DDL/TCL.

## 11. Kết quả, số hàng ảnh hưởng và lỗi SQL

Một câu lệnh chạy không báo lỗi **không nhất thiết đạt mục tiêu nghiệp vụ**.

| Tình huống | Điều có thể xảy ra | Ứng dụng cần làm |
|---|---|---|
| `SELECT` trả 0 hàng | Không có dữ liệu khớp điều kiện | Phân biệt “không tìm thấy” với lỗi hệ thống |
| `UPDATE ... WHERE ...` ảnh hưởng 0 hàng | Không có hàng khớp, điều kiện phiên bản sai hoặc trạng thái đã đổi | Kiểm tra kỳ vọng, có thể đọc lại |
| `DELETE ... WHERE ...` ảnh hưởng 0 hàng | Không có hàng cần xóa | Không tự báo đã xóa thành công nếu nghiệp vụ cần tồn tại |
| `INSERT ... ON CONFLICT DO NOTHING` trả 0 hàng | Bị bỏ qua vì xung đột hoặc nguồn `SELECT` không có hàng | Kiểm tra kết quả và nguyên nhân |
| `INSERT` vi phạm khóa ngoại/UNIQUE | DBMS từ chối thao tác | Xử lý lỗi, rollback giao dịch phù hợp |
| `COMMIT` thất bại do xung đột hoặc ràng buộc trì hoãn | Giao dịch không xác nhận như kỳ vọng | Nhận diện lỗi và quyết định retry/khôi phục |

`RETURNING` của PostgreSQL và thông tin số hàng bị ảnh hưởng từ trình điều khiển là công cụ hữu ích, nhưng phải được diễn giải theo **bất biến nghiệp vụ**. Ví dụ, với thao tác đăng ký, “0 hàng được chèn” không đồng nghĩa “đăng ký đã hoàn tất”.

### Các mã lỗi và ngoại lệ

PostgreSQL dùng các mã trạng thái SQL (SQLSTATE) để phân loại lỗi như vi phạm duy nhất, khóa ngoại hoặc lỗi tuần tự hóa. Ứng dụng nên **bắt lỗi theo loại có cấu trúc** khi có thể, thay vì phân tích chuỗi thông báo lỗi theo ngôn ngữ. Thông điệp kỹ thuật cho nội bộ và thông báo cho người dùng nên được tách biệt.

## 12. Tránh SQL injection và câu lệnh thao tác không an toàn

Việc hiểu nhóm lệnh không đủ để đảm bảo an toàn. Khi ứng dụng xây dựng câu SQL từ dữ liệu người dùng, phải dùng **truy vấn tham số hóa (parameterized query)** thay vì nối chuỗi trực tiếp.

Ví dụ trình bày dưới dạng **mã giả**, vì cú pháp placeholder phụ thuộc driver:

```text
SAI:
sql = "SELECT * FROM students WHERE email = '" + userInput + "'"

ĐÚNG VỀ NGUYÊN TẮC:
sql = "SELECT student_id, full_name FROM students WHERE email = ?"
database.execute(sql, parameters = [userInput])
```

Lợi ích: giá trị đầu vào được xử lý như **dữ liệu**, không được ghép trực tiếp thành cú pháp SQL. Với một số phần thay đổi động như **tên bảng hoặc tên cột**, placeholder giá trị thường không dùng trực tiếp được; cần danh sách cho phép (allowlist) và cơ chế trích dẫn định danh của driver/DBMS.

Những thói quen an toàn khác:

- Chỉ cấp quyền cần thiết cho tài khoản ứng dụng.
- Với `UPDATE`/`DELETE`, kiểm tra `WHERE` và số hàng dự kiến.
- Kiểm tra ràng buộc ở DBMS, không chỉ ở giao diện.
- Dùng giao dịch khi nhiều bước phải nhất quán.
- Không chạy `DROP`, `TRUNCATE` hoặc thao tác dữ liệu hàng loạt khi chưa có kế hoạch kiểm tra/khôi phục.
- Không đưa mật khẩu hoặc khóa bí mật vào ví dụ SQL, nhật ký ứng dụng và bản commit mã nguồn.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| “SQL chỉ dùng để SELECT.” | SQL còn định nghĩa cấu trúc, sửa dữ liệu, phân quyền và điều khiển giao dịch. |
| “DDL thêm dữ liệu vào bảng.” | DDL chủ yếu định nghĩa/thay đổi cấu trúc; `INSERT` mới là DML thêm hàng. |
| “DQL là cách gọi bắt buộc trong mọi DBMS.” | DQL là nhóm phân loại dạy học phổ biến; nhiều tài liệu xếp `SELECT` vào DML theo nghĩa rộng. |
| “DML không thể chứa SELECT.” | `INSERT ... SELECT` và nhiều biểu thức DML có thể dùng kết quả truy vấn. |
| “Có `SELECT` thì luôn không tạo khóa/tác dụng phụ.” | `SELECT ... FOR UPDATE` có thể khóa hàng; hành vi còn phụ thuộc biểu thức/hàm. |
| “`WHERE column = NULL` tìm được giá trị NULL.” | Dùng `IS NULL`; so sánh thường với `NULL` trả UNKNOWN. |
| “`COUNT(*)` sau LEFT JOIN luôn là số hàng bảng phải.” | Nó đếm cả hàng bù khi không khớp; dùng `COUNT(khóa_không_NULL_của_bảng_phải)` khi đếm bản ghi thật. |
| “`UPDATE` không có WHERE chỉ sửa hàng đầu tiên.” | Nó có thể sửa **tất cả** các hàng. |
| “`DEFAULT 0` sẽ tự sửa `NULL` tường minh thành 0.” | Không; `NULL` tường minh vẫn có thể vi phạm `NOT NULL`. |
| “GRANT quyền cho một role là ai cũng được quyền.” | Quyền phụ thuộc membership, quyền schema/đối tượng và đường kế thừa quyền thực tế. |
| “REVOKE xóa những hàng mà người dùng được phép xem.” | REVOKE thu hồi quyền, không xóa dữ liệu. |
| “COMMIT và ROLLBACK là hai cách hoàn thành giống nhau.” | COMMIT xác nhận; ROLLBACK hoàn tác thay đổi chưa commit. |
| “Có BEGIN/COMMIT thì không cần ràng buộc.” | Giao dịch không tự biết mọi điều kiện nghiệp vụ; cần khóa, CHECK, FK, UNIQUE và logic đúng. |
| “Mọi câu DDL đều có thể rollback trên mọi DBMS.” | Quy tắc implicit commit và hỗ trợ DDL trong giao dịch khác nhau giữa các hệ quản trị. |
| “Một câu SQL trả 0 hàng nghĩa là đã thành công.” | Có thể không có hàng phù hợp; phải kiểm tra hậu điều kiện và kết quả nghiệp vụ. |

## 14. Quy trình chọn nhóm lệnh khi giải quyết yêu cầu

Khi nhận yêu cầu mới, có thể đặt câu hỏi theo trình tự:

| Câu hỏi | Hướng xử lý thường gặp |
|---|---|
| **Cấu trúc dữ liệu đã có đủ chưa?** | DDL: tạo/chỉnh bảng, khóa, ràng buộc, chỉ mục |
| **Cần xem dữ liệu gì?** | DQL: `SELECT`, lọc, JOIN, tổng hợp |
| **Cần thêm/sửa/xóa hàng nào?** | DML: `INSERT`, `UPDATE`, `DELETE` |
| **Tài khoản nào được phép thao tác?** | DCL: `GRANT`, `REVOKE`, vai trò |
| **Các thay đổi có cần cùng thành công/thất bại không?** | TCL: `BEGIN`, `COMMIT`, `ROLLBACK` |
| **Có thể có hai yêu cầu cùng lúc không?** | Xem giao dịch, khóa, ràng buộc duy nhất, mức cô lập và retry |
| **Làm sao xác minh kết quả?** | `RETURNING`, số hàng ảnh hưởng, `SELECT` kiểm chứng, kiểm thử ràng buộc |

Trong vận hành thực tế, một chức năng có thể cần **cả năm nhóm**: tạo lược đồ, truy vấn dữ liệu, thay đổi dữ liệu, cấp quyền và đóng giao dịch chính xác.

## 15. Bài tập tự kiểm tra

**Câu 1.** Hãy xếp `CREATE TABLE`, `SELECT`, `UPDATE`, `GRANT`, `COMMIT` vào năm nhóm lệnh tương ứng.

**Câu 2.** Tại sao lệnh `CREATE TABLE enrollments (...)` không đồng nghĩa bảng đã có các lượt đăng ký?

**Câu 3.** Lệnh `ALTER TABLE courses ADD COLUMN description TEXT` thay đổi lược đồ hay trạng thái hàng dữ liệu? Những hàng cũ có thể nhận giá trị gì ở cột mới?

**Câu 4.** Vì sao `SELECT` lấy tên học viên và khóa đăng ký cần dùng `JOIN`, thay vì bắt buộc lưu trùng tên ở `enrollments`?

**Câu 5.** Truy vấn `LEFT JOIN` đếm số đăng ký cho mỗi khóa. Vì sao nên dùng `COUNT(e.enrollment_id)` thay vì `COUNT(*)`?

**Câu 6.** Muốn lấy những khóa có ít nhất năm lượt đăng ký, nên lọc bằng `WHERE` hay `HAVING COUNT(...) >= 5`?

**Câu 7.** `UPDATE students SET full_name = 'A'` không có `WHERE` có thể gây chuyện gì?

**Câu 8.** `INSERT ... ON CONFLICT DO NOTHING RETURNING enrollment_id` trả 0 hàng. Có thể báo “vừa tạo đăng ký mới” không?

**Câu 9.** Nêu sự khác nhau giữa `DELETE FROM enrollments WHERE ...`, `TRUNCATE enrollments` và `DROP TABLE enrollments`.

**Câu 10.** Vai trò chỉ đọc được `GRANT SELECT` nhưng không được `GRANT INSERT`. Người dùng trong vai trò đó có thể thêm học viên chỉ vì họ xem được bảng không?

**Câu 11.** `REVOKE SELECT ON students FROM reporting_readonly` có xóa dữ liệu học viên không?

**Câu 12.** Sau khi `BEGIN`, một lệnh cập nhật chạy thành công nhưng giao dịch gọi `ROLLBACK`. Các thay đổi chưa commit có còn không?

**Câu 13.** Hai tiến trình cùng lấy chỗ cuối cho khóa SQL101. Vì sao câu `SELECT seats_remaining` trước rồi `UPDATE` không đủ an toàn? Cách sửa có thể là gì?

**Câu 14.** Khi chèn đăng ký và giảm chỗ còn lại là một nghiệp vụ, điều gì xảy ra nếu giảm chỗ thành công nhưng chèn đăng ký thất bại? TCL giúp thế nào?

**Câu 15.** Tại sao không nên ghép trực tiếp chuỗi email người dùng vào SQL `SELECT`? Nên sử dụng cơ chế nào?

**Câu 16.** Một script dùng `CREATE TABLE` rồi `ROLLBACK`. Có thể giả định bảng chắc chắn biến mất trên mọi DBMS không? Vì sao?

### Đáp án gợi ý

1. `CREATE TABLE` → **DDL**; `SELECT` → **DQL**; `UPDATE` → **DML**; `GRANT` → **DCL**; `COMMIT` → **TCL**.
2. Vì DDL tạo **cấu trúc và ràng buộc**; dữ liệu cần được chèn bằng DML hoặc nạp từ nguồn khác.
3. Đổi **lược đồ**; các hàng cũ có thể có `NULL` ở `description` theo khai báo không mặc định và cho phép NULL.
4. Vì tên hiện tại có nguồn ở `students`/`courses`; khóa ngoại cho phép kết hợp khi đọc, giảm dư thừa và nguy cơ cập nhật lệch.
5. Vì `COUNT(*)` đếm cả hàng không khớp được bổ sung bởi LEFT JOIN; `COUNT(e.enrollment_id)` chỉ đếm đăng ký có thật.
6. Dùng **`HAVING COUNT(...) >= 5`** để lọc kết quả theo số lượng của từng nhóm.
7. Có thể cập nhật **mọi hàng** trong bảng, không chỉ một học viên.
8. **Không.** 0 hàng cho biết không có lượt đăng ký mới được chèn; cần phân biệt xung đột với không có dữ liệu nguồn.
9. `DELETE ... WHERE` xóa hàng phù hợp; `TRUNCATE` dọn hàng của bảng theo cơ chế riêng và không có `WHERE`; `DROP` xóa đối tượng bảng.
10. **Không theo quyền SELECT đơn thuần.** Cần quyền ghi phù hợp hoặc cơ chế khác được ủy quyền theo thiết kế.
11. **Không.** Nó thu hồi quyền được cấp, không xóa các hàng.
12. **Không.** `ROLLBACK` hủy thay đổi chưa commit trong giao dịch.
13. Hai tiến trình có thể cùng đọc số chỗ cũ; dùng **`UPDATE ... WHERE seats_remaining > 0`** có điều kiện, kiểm tra số hàng ảnh hưởng và bảo vệ trong giao dịch phù hợp.
14. Nếu xử lý rời rạc, có thể mất chỗ oan. Gộp hai thao tác vào một giao dịch để **commit cùng nhau** hoặc **rollback khi thất bại**.
15. Vì có nguy cơ **SQL injection** và lỗi trích dẫn. Sử dụng **tham số hóa truy vấn**, không nối chuỗi dữ liệu thành cú pháp SQL.
16. **Không.** DDL transactional/implicit commit khác nhau giữa DBMS và từng loại lệnh; phải kiểm tra hệ quản trị đang dùng.

## Ghi nhớ

- **DDL** thiết kế cấu trúc; **DQL** truy vấn; **DML** thay đổi hàng; **DCL** quản lý quyền; **TCL** kiểm soát giao dịch.
- **Phân loại là công cụ học tập**, không thay thế việc hiểu hành vi từng lệnh trên DBMS cụ thể.
- Đọc đúng cần hiểu `JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `NULL` và thứ tự kết quả; ghi đúng cần biết `INSERT`, `UPDATE`, `DELETE`, `RETURNING`, khóa và ràng buộc.
- **Phân quyền tối thiểu** hạn chế tác động của sai sót và truy cập trái phép; `GRANT`/`REVOKE` không đồng nghĩa thao tác dữ liệu.
- **Giao dịch và đồng thời** bảo vệ những thay đổi nhiều bước; luôn kiểm tra số hàng ảnh hưởng và xử lý lỗi để không báo thành công giả.
- Khi triển khai thật, dùng **truy vấn tham số hóa, kiểm tra quyền, kế hoạch thay đổi lược đồ và phương án phục hồi**.
