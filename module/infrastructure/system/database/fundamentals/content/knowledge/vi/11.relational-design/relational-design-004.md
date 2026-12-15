# Ánh xạ quan hệ nhiều–nhiều bằng bảng liên kết

Một học viên có thể đăng ký nhiều khóa học, và một khóa học có thể có nhiều học viên. Nếu chỉ tạo hai bảng `students` và `courses`, ta sẽ đặt quan hệ đăng ký ở đâu? Đặt `course_id` trong bảng học viên chỉ biểu diễn thuận tiện **một** khóa học mỗi người; đặt `student_id` trong bảng khóa học lại chỉ biểu diễn **một** học viên mỗi khóa. Lưu một danh sách ID phân tách bằng dấu phẩy trong một cột có thể trông tiện nhưng làm việc truy vấn, kiểm tra khóa ngoại, chống trùng và cập nhật trở nên khó khăn.

Trong mô hình quan hệ, cách thiết kế thông dụng để biểu diễn quan hệ **nhiều–nhiều (many-to-many, M:N)** là tạo **bảng liên kết (junction table)**: một hàng trong bảng này ghi nhận *một cặp thực thể đang có quan hệ với nhau*. Bảng liên kết còn được gọi là *associative table*, *bridge table* hoặc, khi mối liên kết có nhiều thuộc tính và ý nghĩa riêng, *associative entity*.

Bài thuộc chương **Thiết kế quan hệ** của **DATABASE_FUNDAMENTALS**. Chúng ta sẽ đi từ yêu cầu nghiệp vụ và sơ đồ ER sang bảng, khóa, ràng buộc toàn vẹn và truy vấn SQL; sau đó xét các vấn đề chuẩn hóa, giao dịch, truy cập đồng thời, chỉ mục và những đánh đổi khi kết nối hoặc vận hành cơ sở dữ liệu. Các đoạn SQL thực hành sử dụng **PostgreSQL**. Nguyên lý M:N áp dụng cho nhiều DBMS quan hệ, nhưng cú pháp tạo bảng, chỉ mục, UPSERT và loại lỗi có thể khác.

## 1. Nhận diện quan hệ nhiều–nhiều từ nghiệp vụ

**Lực lượng kết hợp (cardinality)** mô tả số thực thể ở một phía có thể liên hệ với một thực thể ở phía còn lại.

Trong ví dụ học viên–khóa học:

- Với **một học viên**, có thể có **nhiều khóa học** họ đã đăng ký.
- Với **một khóa học**, có thể có **nhiều học viên** đã đăng ký.
- Một học viên vừa tạo tài khoản có thể **chưa đăng ký khóa nào**.
- Một khóa học mới có thể **chưa có học viên**.

Ký hiệu khái niệm:

```text
HỌC VIÊN (0..N)  <---- đăng ký ---->  (0..N) KHÓA HỌC
```

Ở đây `0..N` cho phép phía tương ứng tham gia từ không đến nhiều mối liên kết. **M:N không tự động có nghĩa mỗi học viên buộc phải học ít nhất một khóa, hoặc mỗi khóa buộc phải có ít nhất một học viên**. Giới hạn tối thiểu 0 hay 1 phải được xác định riêng theo nghiệp vụ.

### 1.1. Phân biệt 1:1, 1:N và M:N

| Loại liên kết | Ví dụ | Điều kiện để nhận diện | Ánh xạ quan hệ thường gặp |
| --- | --- | --- | --- |
| **1:1** | Mỗi hồ sơ có tối đa một cấu hình riêng | Một phía liên kết tối đa một phía kia và ngược lại | Khóa ngoại có `UNIQUE` hoặc cùng khóa chính, theo tính tùy chọn |
| **1:N** | Một khách có nhiều đơn; mỗi đơn thuộc một khách | Một bản ghi con chỉ trỏ về một bản ghi cha | Cột FK trong bảng phía N |
| **M:N** | Một học viên học nhiều khóa; mỗi khóa có nhiều học viên | Cả hai phía đều có thể kết nối với nhiều bản ghi phía kia | **Bảng liên kết** mang ít nhất hai khóa ngoại |

Câu hỏi quan trọng là **“một đối tượng có thể liên quan tối đa bao nhiêu đối tượng khác?”**, không phải hiện tại đang có bao nhiêu bản ghi. Một lớp hôm nay chỉ có một người học chưa làm quan hệ thành 1:1 nếu yêu cầu cho phép ngày mai có nhiều người.

### 1.2. Những ví dụ M:N ngoài học viên–khóa học

- **Sản phẩm – danh mục:** một sản phẩm có thể nằm trong nhiều danh mục; một danh mục có nhiều sản phẩm.
- **Người dùng – vai trò:** một người dùng có thể có nhiều vai trò; một vai trò được cấp cho nhiều người.
- **Tác giả – sách:** một cuốn sách có nhiều tác giả; một tác giả viết nhiều sách.
- **Bác sĩ – ca trực:** một bác sĩ có nhiều ca; một ca có thể có nhiều bác sĩ.
- **Nhân viên – dự án:** nhân viên tham gia nhiều dự án; dự án có nhiều nhân viên.

Có thể dùng bảng `product_categories`, `user_roles`, `book_authors` hoặc `project_members`. Điểm chung là **một hàng liên kết biểu diễn một quan hệ cụ thể**, còn các đối tượng hai phía vẫn có bảng riêng.

## 2. Bảng liên kết biến một M:N thành hai quan hệ 1:N

Từ một mối liên hệ M:N giữa `students` và `courses`, tạo bảng thứ ba `enrollments`:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "có đăng ký"
    COURSES ||--o{ ENROLLMENTS : "được đăng ký"
    STUDENTS {
        bigint student_id PK
        string full_name
        string email
    }
    COURSES {
        bigint course_id PK
        string course_code
        string course_title
    }
    ENROLLMENTS {
        bigint student_id PK
        bigint course_id PK
        datetime enrolled_at
        string status
        decimal grade_percent
    }
```

Trong sơ đồ, `student_id` và `course_id` của `ENROLLMENTS` cùng tạo thành **khóa chính ghép**. Mỗi cột này đồng thời là **khóa ngoại (foreign key, FK)** tham chiếu bảng tương ứng. Việc ghi hai thuộc tính là `PK` trong sơ đồ có ý nghĩa *hai cột kết hợp thành một khóa*, không phải từng cột riêng lẻ đều là khóa chính độc lập.

Một cách nhìn khác:

```text
students
student_id | full_name
-----------+----------
1          | An
2          | Bình
3          | Chi

courses
course_id | course_title
----------+------------------
10        | SQL cơ bản
20        | Mô hình dữ liệu
30        | Giao dịch và khóa
40        | Chỉ mục cơ sở dữ liệu

enrollments
student_id | course_id | status
-----------+-----------+----------
1          | 10        | active
1          | 20        | completed
2          | 10        | completed
2          | 30        | active
```

Kết quả này biểu diễn:

- An học khóa 10 và 20.
- Bình học khóa 10 và 30.
- Chi hiện không đăng ký khóa nào.
- Khóa 40 hiện không có học viên.
- Khóa 10 có cả An và Bình.

**Không cần sao chép tên học viên hoặc tên khóa học vào từng dòng đăng ký**. Các tên này có nguồn dữ liệu riêng và có thể được lấy bằng `JOIN` khi đọc. Bảng liên kết chỉ cần ghi thông tin nhận diện mối quan hệ và những thuộc tính *thuộc chính mối quan hệ đó*.

### 2.1. Một hàng liên kết có ý nghĩa gì?

Hàng `(student_id = 1, course_id = 10)` có nghĩa: **học viên 1 có một quan hệ đăng ký với khóa học 10** trong mô hình đang xét.

Hai khóa ngoại độc lập bảo vệ hai điều:

1. Học viên 1 phải tồn tại trong `students`.
2. Khóa học 10 phải tồn tại trong `courses`.

Khóa chính ghép bảo vệ điều thứ ba: **không có hai hàng liên kết trùng đúng cặp học viên–khóa học**.

Tuy nhiên, khóa chính không tự kiểm tra người học có đủ điều kiện đăng ký, khóa còn chỗ hay học viên đã thanh toán. Những điều kiện đó là **quy tắc nghiệp vụ bổ sung**.

## 3. Vì sao không đặt danh sách ID vào một cột?

Một thiết kế dễ mắc lỗi:

```text
students(
    student_id,
    full_name,
    course_ids = "10,20,30"
)
```

hoặc:

```text
students(
    student_id,
    course_1,
    course_2,
    course_3
)
```

Những cách này có thể gây:

- **Giới hạn số lượng cứng:** xuất hiện khóa thứ tư thì thêm cột gì?
- **Khó kiểm tra tham chiếu:** DBMS không thể áp dụng `FOREIGN KEY` thông thường cho *từng ID bên trong chuỗi phân tách*.
- **Khó tìm kiếm và thống kê:** lọc chính xác ID 10 có thể lẫn ID 110 nếu tìm chuỗi không đúng.
- **Khó cập nhật từng quan hệ:** cần thao tác chuỗi/mảng; dễ tạo trùng hoặc làm mất phần tử khác.
- **Dữ liệu lặp khó chuẩn hóa:** muốn lưu ngày đăng ký và trạng thái của mỗi khóa sẽ phải tự gắn thêm cấu trúc khó kiểm soát.
- **Khó đồng thời:** hai yêu cầu thêm khóa khác nhau có thể ghi đè toàn bộ danh sách nếu xử lý read–modify–write không an toàn.

Các kiểu `ARRAY` hoặc JSON của DBMS có thể lưu danh sách và hỗ trợ một số truy vấn. Điều đó **không tự biến cách lưu thành sai**; với vài tình huống đọc/ghi toàn bộ danh sách nhỏ nó có thể là lựa chọn vật lý hợp lý. Nhưng khi cần khóa ngoại, tính duy nhất theo cặp, thuộc tính riêng của quan hệ và thao tác từng liên kết, **bảng liên kết là cách ánh xạ quan hệ thông dụng và dễ áp dụng ràng buộc hơn**.

## 4. Tạo ba bảng với PostgreSQL

Bộ ví dụ dưới đây giả định môi trường thực hành chưa có các bảng trùng tên. Ta đặt tên khóa chính nhất quán, dùng `NOT NULL` cho thuộc tính bắt buộc và `CHECK` cho trạng thái/điểm.

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  TEXT NOT NULL
               CHECK (btrim(full_name) <> ''),
    email      TEXT UNIQUE
);

CREATE TABLE courses (
    course_id    BIGINT PRIMARY KEY,
    course_code  TEXT NOT NULL UNIQUE,
    course_title TEXT NOT NULL
                 CHECK (btrim(course_title) <> '')
);

CREATE TABLE enrollments (
    student_id    BIGINT NOT NULL,
    course_id     BIGINT NOT NULL,
    enrolled_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status        TEXT NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'completed', 'cancelled')),
    grade_percent NUMERIC(5, 2)
                  CHECK (grade_percent BETWEEN 0 AND 100),

    CONSTRAINT pk_enrollments
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_enrollments_course
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT completed_requires_grade
        CHECK (status <> 'completed' OR grade_percent IS NOT NULL)
);
```

**Giải thích cấu trúc:**

| Thành phần | Vì sao cần? |
| --- | --- |
| `students.student_id PRIMARY KEY` | Định danh mỗi học viên; ngăn trùng và `NULL` |
| `courses.course_id PRIMARY KEY` | Định danh mỗi khóa học |
| `enrollments.student_id` và `course_id` | Hai khóa ngoại mô tả hai đầu của quan hệ |
| `PRIMARY KEY (student_id, course_id)` | Mỗi học viên đăng ký mỗi khóa **tối đa một hàng** trong mô hình hiện tại |
| `enrolled_at DEFAULT CURRENT_TIMESTAMP` | Ngày giờ quan hệ đăng ký được ghi nhận khi không nhập tường minh |
| `status` | Trạng thái của **lượt đăng ký**, không phải trạng thái toàn cục của học viên hay khóa |
| `grade_percent` | Điểm của **học viên trong khóa cụ thể** |
| `completed_requires_grade` | Nếu trạng thái `completed` thì không được để thiếu điểm |
| `ON DELETE RESTRICT` | Không cho xóa học viên/khóa khi còn bản ghi đăng ký tham chiếu |

Ví dụ chọn `ON DELETE RESTRICT` vì giả định muốn **bảo vệ lịch sử học tập**; nó không phải chính sách mặc định phù hợp với mọi nghiệp vụ. Một hệ cần xóa tự động mối liên kết có thể cân nhắc `ON DELETE CASCADE`, với đánh giá tác động được trình bày ở phần sau.

### 4.1. Vì sao điểm số nằm ở bảng liên kết?

`grade_percent` không thuộc **học viên nói chung**: An có thể đạt 90 điểm môn A nhưng 70 điểm môn B. Nó cũng không thuộc **khóa học nói chung**: nhiều học viên có các điểm khác nhau trong cùng một khóa.

Vì vậy, điểm phụ thuộc vào **cặp (học viên, khóa học)**, hoặc vào **một lần học cụ thể** nếu cho phép học lại. Đây là thuộc tính của **quan hệ**. Tương tự:

- `joined_at` của người dùng với nhóm.
- `assigned_at` của nhân viên với dự án.
- `quantity` của sản phẩm trong một đơn hàng (khi bảng liên kết mô tả dòng đơn).
- `sort_order` của sản phẩm bên trong một danh mục.

Khi mối liên kết có nhiều trạng thái và thuộc tính riêng, ta thường gọi nó là **thực thể liên kết (associative entity)**: một đối tượng nghiệp vụ được định danh hoặc nhận biết thông qua quan hệ của hai thực thể khác.

### 4.2. Quy tắc điểm đang bảo đảm điều gì?

Ràng buộc:

```sql
CHECK (status <> 'completed' OR grade_percent IS NOT NULL)
```

yêu cầu điểm tồn tại khi đã hoàn tất khóa. Vì `status NOT NULL` và chỉ nhận một trong ba giá trị, quy tắc không bị `UNKNOWN` do trạng thái thiếu.

Nhưng ràng buộc **chưa cấm** hàng `status = 'active'` có `grade_percent` khác `NULL`, ví dụ trường hợp điểm tạm. Nếu nghiệp vụ muốn tuyệt đối không có điểm khi còn đang học, cần ràng buộc mạnh hơn. **Không tự thêm quy tắc không có trong yêu cầu**.

## 5. Nạp bộ dữ liệu và kiểm tra các liên kết

```sql
INSERT INTO students (student_id, full_name, email) VALUES
    (1, 'An',   'an@example.test'),
    (2, 'Bình', 'binh@example.test'),
    (3, 'Chi',  NULL);

INSERT INTO courses (course_id, course_code, course_title) VALUES
    (10, 'SQL-BASE',  'SQL cơ bản'),
    (20, 'DATA-MOD',  'Mô hình dữ liệu'),
    (30, 'DB-TX',     'Giao dịch và khóa'),
    (40, 'DB-INDEX',  'Chỉ mục cơ sở dữ liệu');

INSERT INTO enrollments (
    student_id, course_id, status, grade_percent
) VALUES
    (1, 10, 'active',    NULL),
    (1, 20, 'completed', 90.00),
    (2, 10, 'completed', 85.00),
    (2, 30, 'active',    NULL);
```

Từ đây có **3 học viên, 4 khóa học và 4 quan hệ đăng ký**. Không phải có `3 × 4 = 12` lượt đăng ký: 12 là số **cặp khả dĩ** nếu mỗi người có thể đăng ký mỗi khóa, còn hiện tại chỉ có 4 cặp thực sự tồn tại.

### 5.1. Truy vấn bảng liên kết trực tiếp

```sql
SELECT student_id, course_id, status, grade_percent
FROM enrollments
ORDER BY student_id, course_id;
```

| `student_id` | `course_id` | `status` | `grade_percent` |
| ---: | ---: | --- | ---: |
| 1 | 10 | active | `NULL` |
| 1 | 20 | completed | 90.00 |
| 2 | 10 | completed | 85.00 |
| 2 | 30 | active | `NULL` |

Các cặp khóa này bảo vệ liên kết; những tên mô tả được lưu ở hai bảng đầu và chỉ lấy khi cần.

### 5.2. Truy vấn có tên học viên và tên khóa

```sql
SELECT
    s.full_name,
    c.course_title,
    e.status,
    e.grade_percent
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
ORDER BY e.student_id, e.course_id;
```

Kết quả:

| Học viên | Khóa học | Trạng thái | Điểm |
| --- | --- | --- | ---: |
| An | SQL cơ bản | active | `NULL` |
| An | Mô hình dữ liệu | completed | 90.00 |
| Bình | SQL cơ bản | completed | 85.00 |
| Bình | Giao dịch và khóa | active | `NULL` |

Đường đi của truy vấn là **`students → enrollments → courses`**. SQL không cần một cú pháp JOIN đặc biệt cho “nhiều–nhiều”; chỉ cần hai phép nối dựa trên khóa ngoại.

## 6. Những câu truy vấn thường gặp với quan hệ M:N

### 6.1. Các khóa học của một học viên

```sql
SELECT c.course_id, c.course_title, e.status
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 1
ORDER BY c.course_id;
```

Kết quả: An có `SQL cơ bản` và `Mô hình dữ liệu`. Trong các truy vấn kiểu này, `student_id` là điều kiện lọc quan trọng và liên quan trực tiếp tới cách đặt khóa/index.

### 6.2. Những học viên đăng ký một khóa

```sql
SELECT s.student_id, s.full_name, e.status
FROM enrollments AS e
JOIN students AS s ON s.student_id = e.student_id
WHERE e.course_id = 10
ORDER BY s.student_id;
```

Kết quả: An và Bình cùng thuộc khóa `SQL cơ bản`.

### 6.3. Đếm khóa đã đăng ký, kể cả học viên chưa đăng ký

```sql
SELECT
    s.student_id,
    s.full_name,
    COUNT(e.course_id) AS enrollment_count
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
GROUP BY s.student_id, s.full_name
ORDER BY s.student_id;
```

| Học viên | `enrollment_count` |
| --- | ---: |
| An | 2 |
| Bình | 2 |
| Chi | 0 |

Dùng **`LEFT JOIN`** vì muốn giữ cả Chi dù chưa có hàng nào ở `enrollments`. Dùng `COUNT(e.course_id)`, không dùng `COUNT(*)`: một học viên không có đăng ký vẫn tạo ra **một hàng nối rỗng** sau `LEFT JOIN`, và `COUNT(*)` sẽ đếm hàng ấy thành 1.

### 6.4. Đếm học viên mỗi khóa, kể cả khóa chưa có ai

```sql
SELECT
    c.course_id,
    c.course_title,
    COUNT(e.student_id) AS student_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_title
ORDER BY c.course_id;
```

| Khóa học | `student_count` |
| --- | ---: |
| SQL cơ bản | 2 |
| Mô hình dữ liệu | 1 |
| Giao dịch và khóa | 1 |
| Chỉ mục cơ sở dữ liệu | 0 |

Ở đây ta đếm **số bản ghi liên kết**. Vì khóa ghép ngăn lặp cùng cặp học viên–khóa học, mỗi học viên được đếm tối đa một lần trong từng khóa của mô hình hiện tại.

### 6.5. Chỉ đếm đăng ký đang hoạt động

Nếu muốn vẫn hiển thị các khóa **không có đăng ký `active`**, đưa điều kiện lọc vào `ON` của `LEFT JOIN`:

```sql
SELECT
    c.course_id,
    c.course_title,
    COUNT(e.student_id) AS active_students
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
   AND e.status = 'active'
GROUP BY c.course_id, c.course_title
ORDER BY c.course_id;
```

Kết quả: khóa 10 có 1 `active` (An); khóa 20 có 0; khóa 30 có 1 (Bình); khóa 40 có 0.

Nếu thay `AND e.status = 'active'` trong `ON` bằng `WHERE e.status = 'active'`, các khóa không có hàng phù hợp có thể bị **loại khỏi kết quả** vì điều kiện `WHERE` trên phần nối rỗng nhận `UNKNOWN`, không phải `TRUE`. Đây là một lỗi thường gặp với `LEFT JOIN`.

### 6.6. Học viên chưa đăng ký một khóa cụ thể

Có thể dùng `NOT EXISTS`:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.course_id = 10
)
ORDER BY s.student_id;
```

Kết quả: **Chi**. An và Bình đã có hàng liên kết với khóa 10.

Trường hợp không có **bất cứ đăng ký nào**:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
)
ORDER BY s.student_id;
```

Kết quả cũng là Chi. Các câu `NOT EXISTS` trực tiếp biểu diễn ý nghĩa “không tồn tại liên kết”, thay vì dựng dữ liệu `NULL` giả trong bảng liên kết.

### 6.7. Học viên tham gia ít nhất hai khóa

```sql
SELECT e.student_id, COUNT(*) AS course_count
FROM enrollments AS e
GROUP BY e.student_id
HAVING COUNT(*) >= 2
ORDER BY e.student_id;
```

Kết quả: học viên 1 và 2, mỗi người 2 khóa. Nếu chỉ đếm trạng thái `active`, phải bổ sung `WHERE e.status = 'active'` trước `GROUP BY`; không nên coi đăng ký đã hủy và đang hoạt động luôn mang cùng một ý nghĩa thống kê.

## 7. Lựa chọn khóa chính: khóa ghép hay khóa thay thế?

Có hai cách phổ biến để định danh hàng liên kết.

### 7.1. Phương án A — khóa chính ghép hai khóa ngoại

Cách đã dùng:

```sql
PRIMARY KEY (student_id, course_id)
```

**Ưu điểm:**

- Thể hiện trực tiếp quy tắc “mỗi học viên–khóa học có tối đa một liên kết”.
- Không cần cột ID bổ sung chỉ để định danh một cặp.
- PostgreSQL tạo chỉ mục phù hợp cho ràng buộc khóa chính.
- Truy vấn theo đầy đủ cặp khóa và theo tiền tố `student_id` thường thuận lợi.

**Đánh đổi:**

- Nếu bảng khác cần tham chiếu một lượt đăng ký, phải mang **hai cột FK** tương ứng.
- Nếu nghiệp vụ cho phép **nhiều lượt học lại cùng khóa**, cặp đơn giản không còn đủ để định danh từng lượt.
- Nếu “đăng ký” trở thành thực thể có vòng đời phức tạp, một khóa ổn định độc lập có thể thuận tiện hơn.

Dùng khóa ghép khi cặp liên kết **thật sự duy nhất theo thời gian và phạm vi mô hình**, và không cần nhiều phiên bản của cùng cặp.

### 7.2. Phương án B — khóa thay thế và ràng buộc duy nhất theo cặp

Một thiết kế thay thế:

```sql
-- Một phương án THAY THẾ, không phải bảng enrollments
-- cần tạo thêm trong mô hình ban đầu.
CREATE TABLE enrollments_with_id (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id    BIGINT NOT NULL REFERENCES students(student_id),
    course_id     BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_enrollment_pair
        UNIQUE (student_id, course_id)
);
```

`enrollment_id` là **khóa thay thế (surrogate key)**; `UNIQUE (student_id, course_id)` vẫn bảo vệ quy tắc nghiệp vụ “không trùng cặp”.

**Lỗi cần tránh:** thêm `enrollment_id PRIMARY KEY` rồi **bỏ `UNIQUE (student_id, course_id)`** khi quy tắc vẫn yêu cầu mỗi cặp có một đăng ký. Nếu bỏ duy nhất theo cặp, DBMS có thể chấp nhận:

```text
enrollment_id | student_id | course_id
--------------+------------+----------
100           | 1          | 10
101           | 1          | 10
```

Hai hàng có ID khác nhau nhưng mô tả cùng một mối liên kết, làm thống kê và kiểm tra trạng thái dễ sai.

### 7.3. So sánh hai phương án

| Tiêu chí | PK ghép `(student_id, course_id)` | PK thay thế `enrollment_id` + `UNIQUE` theo cặp |
| --- | --- | --- |
| Ngăn cặp liên kết trùng | Có, trực tiếp qua PK | Có, nhờ `UNIQUE` bổ sung |
| Cần cột ID riêng | Không | Có |
| Bảng khác tham chiếu hàng liên kết | Mang hai cột FK | Có thể mang một `enrollment_id` |
| Thể hiện quy tắc nghiệp vụ | Nằm ngay trong PK | Nằm trong unique key |
| Chuyển sang nhiều lần đăng ký cùng khóa | Cần bổ sung thành phần định danh lượt | Cần thay/chỉnh unique theo phạm vi lượt |
| Chi phí chỉ mục/ghi | Phụ thuộc khóa và workload | Thường cần chỉ mục PK **và** unique theo cặp |

**Không có câu trả lời duy nhất cho mọi ứng dụng.** Điều quyết định là **định danh của mối quan hệ theo nghiệp vụ**, cách các bảng khác tham chiếu và nhu cầu lưu lịch sử.

## 8. Khi cho phép học lại: liên kết có nhiều lần thực hiện

Mô hình `enrollments` với `PRIMARY KEY (student_id, course_id)` chỉ cho **một hàng trên mỗi cặp**. Nếu một học viên học lại cùng khóa trong hai kỳ, yêu cầu nghiệp vụ đã khác: ta cần phân biệt **các lượt học**.

Có thể dùng bảng `enrollment_attempts`:

```sql
CREATE TABLE enrollment_attempts (
    attempt_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id   BIGINT NOT NULL REFERENCES students(student_id),
    course_id    BIGINT NOT NULL REFERENCES courses(course_id),
    attempt_no   INTEGER NOT NULL CHECK (attempt_no > 0),
    started_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status       TEXT NOT NULL
                 CHECK (status IN ('active', 'completed', 'cancelled')),

    CONSTRAINT uq_attempt_per_pair
        UNIQUE (student_id, course_id, attempt_no)
);
```

Khi đó có thể có:

| `attempt_id` | `student_id` | `course_id` | `attempt_no` | `status` |
| ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 10 | 1 | completed |
| 2 | 1 | 10 | 2 | active |

Hai hàng thuộc **cùng cặp học viên–khóa học** nhưng là **hai lượt học khác nhau**. `attempt_id` định danh lượt cụ thể, trong khi `UNIQUE (student_id, course_id, attempt_no)` ngăn trùng số lần trong cùng cặp.

Nếu nghiệp vụ yêu cầu **mỗi cặp chỉ có tối đa một lượt `active` tại một thời điểm**, PostgreSQL có thể thêm một chỉ mục duy nhất một phần:

```sql
CREATE UNIQUE INDEX ux_one_active_attempt_per_pair
ON enrollment_attempts (student_id, course_id)
WHERE status = 'active';
```

Đây là **cú pháp PostgreSQL**. Không phải DBMS nào cũng hỗ trợ partial/filtered unique index theo cùng cách. Chỉ mục này ngăn hai hàng `active` cùng cặp, nhưng **không tự quy định** các bước hợp lệ khi chuyển giữa `active`, `completed` và `cancelled`; quy trình nghiệp vụ vẫn phải xử lý transaction và lỗi xung đột.

### 8.1. Quan hệ và sự kiện liên kết không phải lúc nào cũng trùng nhau

“Người dùng có vai trò quản trị viên” là **quan hệ đang có hiệu lực**. “Người dùng được cấp vai trò ngày nào, bị thu hồi ngày nào, được cấp lại bao nhiêu lần” là **lịch sử sự kiện/các đợt hiệu lực** của quan hệ.

Hai kiểu câu hỏi đòi hỏi mô hình khác nhau:

- **Tồn tại liên kết hiện tại?** Một bảng `user_roles(user_id, role_id)` duy nhất theo cặp có thể đủ.
- **Lưu lịch sử cấp–thu hồi?** Cần hàng phiên bản/đợt hiệu lực hoặc bảng sự kiện; khóa và ràng buộc phải phản ánh thời gian, không chỉ cặp.

Tương tự, “sinh viên có từng học khóa này” và “sinh viên hiện có một lượt học đang hoạt động” không nên gộp thành cùng một cờ boolean nếu cần audit.

## 9. Khóa ngoại, xóa dữ liệu và ý nghĩa lịch sử

Hai khóa ngoại trong bảng liên kết ngăn quan hệ “mồ côi” (*orphan*): một `student_id` hoặc `course_id` không tồn tại trong bảng đích.

Một số ví dụ để dự đoán, đã được comment vì chúng gây lỗi trên dữ liệu mẫu:

```sql
-- Lỗi FK: không có student_id 999.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (999, 10);

-- Lỗi FK: không có course_id 999.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (1, 999);

-- Lỗi PK: cặp (1, 10) đã tồn tại.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (1, 10);

-- Lỗi NOT NULL: thiếu khóa một phía.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (1, NULL);
```

### 9.1. `ON DELETE RESTRICT`, `CASCADE` và `SET NULL`

| Chính sách FK | Khi xóa thực thể cha | Có thể phù hợp khi |
| --- | --- | --- |
| `RESTRICT` hoặc chính sách không cho xóa khi còn tham chiếu | Từ chối xóa nếu bảng liên kết còn hàng trỏ đến | Cần giữ lịch sử hoặc phải xử lý liên kết trước |
| `CASCADE` | Tự xóa các hàng liên kết tham chiếu theo cơ chế FK | Mối liên kết không có giá trị sau khi thực thể cha bị xóa |
| `SET NULL` | Đặt FK ở hàng con thành `NULL` khi cha bị xóa | Quan hệ tùy chọn được thiết kế cho phép thiếu FK |

Trong bảng `enrollments` với khóa chính ghép và hai FK `NOT NULL`, **`ON DELETE SET NULL` thường không phù hợp**: muốn xóa cha sẽ cố đặt thành phần khóa liên kết về `NULL`, xung đột với tính bắt buộc/khóa chính của nó.

Nếu lịch sử đăng ký có ý nghĩa kiểm toán, xóa học viên hoặc khóa học vật lý là một quyết định nhạy cảm. Có thể dùng trạng thái `archived`/`inactive`, tách dữ liệu lịch sử, ẩn danh theo chính sách bảo vệ dữ liệu hoặc quy trình xóa có điều kiện. **Soft delete không tự làm FK nhận biết “không còn hoạt động”**: FK vẫn xem hàng cha tồn tại về mặt dữ liệu, nên các quy tắc “không cho đăng ký khóa đã đóng” cần kiểm tra bổ sung.

### 9.2. `ON DELETE CASCADE` không phải lúc nào cũng nguy hiểm, nhưng phải có chủ đích

Với mối liên kết như `article_tags(article_id, tag_id)`, khi bài viết bị xóa, có thể hợp lý để xóa các hàng gắn thẻ mà không xóa thực thể `tags`. Khi đó `CASCADE` từ `articles` đến `article_tags` thuận tiện.

Ngược lại, nếu quan hệ liên kết chứa điểm thi, lịch sử đóng phí hay sự kiện cần lưu, xóa tự động có thể làm mất dấu vết quan trọng. Hãy chọn hành vi xóa theo **vòng đời dữ liệu thực tế**, không dựa trên thói quen luôn chọn một phương án.

## 10. Thao tác thêm, sửa, gỡ liên kết

### 10.1. Thêm một đăng ký mới

```sql
INSERT INTO enrollments (student_id, course_id)
VALUES (3, 40)
RETURNING student_id, course_id, status, enrolled_at;
```

Câu lệnh thêm quan hệ Chi–khóa Chỉ mục, với `status = 'active'` và thời điểm `enrolled_at` mặc định.

**Nếu dùng bộ dữ liệu mẫu cho các bài tập tiếp theo**, không chạy lệnh này trước khi tính các kết quả đếm được mô tả ở mục 6, hoặc nhớ rằng kết quả đã thay đổi. Có thể thử an toàn trong transaction rồi hoàn tác:

```sql
BEGIN;

INSERT INTO enrollments (student_id, course_id)
VALUES (3, 40);

SELECT student_id, course_id
FROM enrollments
WHERE student_id = 3;

ROLLBACK;
```

Sau `ROLLBACK`, bảng trở lại trạng thái mẫu ban đầu, miễn là không có thay đổi độc lập khác.

### 10.2. Đổi trạng thái của mối liên kết

```sql
BEGIN;

UPDATE enrollments
SET status = 'completed',
    grade_percent = 93.00
WHERE student_id = 1
  AND course_id = 10;

SELECT student_id, course_id, status, grade_percent
FROM enrollments
WHERE student_id = 1 AND course_id = 10;

ROLLBACK;
```

Ở đây cập nhật hai cột **của quan hệ**, không sửa `students` hay `courses`. Ràng buộc `completed_requires_grade` yêu cầu đã hoàn thành phải có điểm; có thể cập nhật đồng thời trạng thái và điểm trong một lệnh.

### 10.3. Gỡ liên kết

```sql
BEGIN;

DELETE FROM enrollments
WHERE student_id = 1 AND course_id = 10;

SELECT student_id, course_id
FROM enrollments
WHERE student_id = 1 AND course_id = 10;

ROLLBACK;
```

`DELETE` trên bảng liên kết chỉ xóa **quan hệ** này, không xóa học viên 1 hay khóa học 10. Nếu nghiệp vụ yêu cầu lịch sử hủy đăng ký, nên xét cập nhật `status = 'cancelled'` hoặc mô hình sự kiện thay vì xóa vật lý.

### 10.4. Phân biệt “không có liên kết” và “liên kết đã hủy”

Một học viên chưa từng đăng ký khóa 10 có **không có hàng** `(student_id, course_id)` trong `enrollments`. Một học viên đã đăng ký rồi hủy có thể vẫn có **một hàng `status = 'cancelled'`**. Đây là hai trạng thái khác nhau:

| Tình huống | Biểu diễn trong mô hình có lịch sử trạng thái |
| --- | --- |
| Chưa từng đăng ký | Không có hàng liên kết |
| Đang học | Có hàng `active` |
| Đã hoàn tất | Có hàng `completed` và điểm |
| Đã hủy | Có hàng `cancelled` |

Nếu xóa hàng để “hủy”, ta sẽ mất khả năng phân biệt “chưa từng đăng ký” với “đã đăng ký rồi hủy” trừ khi có nguồn sự kiện khác. Chọn `DELETE` hay `UPDATE` cần dựa trên yêu cầu lưu lịch sử.

## 11. Tránh đăng ký trùng khi nhiều yêu cầu đến cùng lúc

Giả sử hai request cùng muốn đăng ký An vào khóa 10.

Một cách kiểm tra chỉ ở ứng dụng có thể xảy ra như sau:

1. Request A hỏi “cặp (1,10) đã tồn tại chưa?” và thấy chưa (giả sử bảng chưa có cặp).
2. Request B cũng hỏi và thấy chưa.
3. Cả A và B đều cố chèn.

Nếu không có ràng buộc duy nhất tại DBMS, hai bản ghi trùng có thể được tạo. Đây là **race condition** do kiểm tra–ghi không nguyên tử ở tầng ứng dụng.

Khóa chính ghép hoặc `UNIQUE (student_id, course_id)` bảo vệ trường hợp này ngay cả khi nhiều kết nối ghi đồng thời. Một request có thể bị từ chối hoặc phải chờ giao dịch khác; **ứng dụng phải xử lý lỗi xung đột phù hợp**, thay vì coi kết quả kiểm tra trước là bảo đảm.

### 11.1. `ON CONFLICT DO NOTHING` cho yêu cầu đăng ký idempotent

Trong PostgreSQL, nếu quy tắc là “nếu cặp đã tồn tại thì không tạo lại”, ta có thể viết:

```sql
INSERT INTO enrollments (student_id, course_id)
VALUES (1, 10)
ON CONFLICT (student_id, course_id) DO NOTHING
RETURNING student_id, course_id;
```

Vì mẫu đã có cặp `(1,10)`, kết quả `RETURNING` là **0 hàng**; không có lượt đăng ký trùng được tạo. Khi cặp chưa tồn tại và FK hợp lệ, câu lệnh có thể chèn và trả hàng mới.

**Không nên nhầm `DO NOTHING` với “đăng ký chắc chắn thành công theo nghiệp vụ”.** Nó chỉ cho biết không phát sinh lỗi xung đột theo ràng buộc được xử lý; cặp cũ có thể ở trạng thái `cancelled`. Nếu người dùng muốn **đăng ký lại**, phải thiết kế quy trình thay đổi trạng thái, tái kích hoạt hay tạo lượt mới dựa trên quy tắc học lại.

### 11.2. Các bất biến trên nhiều hàng cần cơ chế bổ sung

Khóa chính chỉ ngăn **trùng cặp**, không bảo vệ giới hạn “mỗi khóa tối đa 30 học viên đang hoạt động”. Nếu hai request cùng thấy còn một chỗ và cùng chèn, cả hai có thể thành công nếu không có cơ chế điều phối.

Một hướng triển khai là **transaction khóa hàng khóa học** để tuần tự hóa các thao tác ảnh hưởng sức chứa cho đúng khóa:

```text
BEGIN
  Khóa hàng courses[course_id] để đồng bộ các thao tác nhận chỗ.
  Đếm số đăng ký active và kiểm tra quota.
  Nếu còn chỗ và học viên đủ điều kiện:
      chèn/cập nhật một hàng enrollments.
  Nếu không đủ điều kiện:
      từ chối và rollback.
COMMIT
```

Đây là **quy trình khái niệm**, không phải SQL chạy ngay. Nó chỉ an toàn nếu **mọi luồng ghi làm tăng số chỗ dùng đều tuân thủ cùng cơ chế khóa/quy tắc**, xử lý lỗi và transaction phù hợp. Hệ thực tế còn có thể dùng bộ đếm chỗ với cập nhật có điều kiện, mức cô lập mạnh hơn hoặc cơ chế booking chuyên dụng. `CHECK` thông thường trên một hàng bảng liên kết không đủ để đếm các hàng khác.

## 12. Chỉ mục cho hai hướng truy vấn của bảng liên kết

Vì cả hai phía đều có thể tìm danh sách liên quan, thường xuất hiện hai nhóm truy vấn:

- **Theo học viên:** “An đang học những khóa nào?” dùng `WHERE student_id = 1`.
- **Theo khóa học:** “Khóa SQL cơ bản có những ai?” dùng `WHERE course_id = 10`.

Trong PostgreSQL, `PRIMARY KEY (student_id, course_id)` tạo một **chỉ mục B-tree** theo thứ tự đó. Nó thường hữu ích cho điều kiện có `student_id` hoặc đầy đủ cặp khóa, nhưng **không mặc nhiên tối ưu cho mọi truy vấn chỉ lọc `course_id`**.

Một chỉ mục bổ sung thường cần xem xét:

```sql
CREATE INDEX idx_enrollments_course_student
ON enrollments (course_id, student_id);
```

Với chỉ mục này, truy vấn học viên theo khóa có thể tìm các hàng liên kết theo `course_id` rồi lấy `student_id` để nối sang bảng học viên.

### 12.1. Vì sao không tự động thêm mọi chỉ mục?

| Chỉ mục | Truy vấn được nhắm tới | Đánh đổi |
| --- | --- | --- |
| PK `(student_id, course_id)` | Tìm cặp, liệt kê khóa theo học viên | Phát sinh khi khai báo PK |
| `(course_id, student_id)` | Liệt kê học viên theo khóa, thao tác FK từ phía khóa | Tốn thêm dung lượng và chi phí cập nhật |
| `(course_id, status)` | Đếm/lọc học viên theo khóa và trạng thái | Chỉ đáng cân nhắc nếu workload có yêu cầu |
| `(student_id, status)` | Truy vấn khóa đang học của học viên | Có thể giúp một số truy vấn, nhưng không phải luôn cần |

Trên PostgreSQL, khi tạo FK, DBMS **không tự động tạo chỉ mục cho mọi cột ở phía bảng tham chiếu**. Bảng cha thường đã có chỉ mục PK/unique cho khóa đích; còn ở bảng liên kết nên xem xét chỉ mục theo chiều truy vấn và thao tác xóa/cập nhật hàng cha.

Dùng:

```sql
EXPLAIN
SELECT s.student_id, s.full_name
FROM enrollments AS e
JOIN students AS s ON s.student_id = e.student_id
WHERE e.course_id = 10;
```

để xem kế hoạch dự kiến. Với dữ liệu mẫu chỉ 4 hàng liên kết, bộ tối ưu có thể chọn **sequential scan** ngay cả khi tồn tại chỉ mục, vì quét bảng nhỏ rẻ hơn. Không kết luận chỉ mục “vô dụng” dựa vào bộ dữ liệu vài hàng; cũng không tạo index hàng loạt mà không đo hiệu năng, tần suất ghi và kích thước thực.

### 12.2. Thứ tự cột của khóa ghép có ý nghĩa

`(student_id, course_id)` và `(course_id, student_id)` đều ngăn trùng cặp, nhưng thứ tự trong chỉ mục B-tree có thể ảnh hưởng truy vấn lọc theo **tiền tố**. Vì vậy chọn thứ tự khóa ghép có thể dựa trên đường đọc phổ biến; những truy vấn quan trọng ở chiều ngược lại thường cần chỉ mục bổ sung.

Không được nhầm thứ tự các cột chỉ mục với hướng của quan hệ M:N: **quan hệ nghiệp vụ không đổi**, chỉ có đường truy cập vật lý có thể khác.

## 13. Bảng liên kết và chuẩn hóa dữ liệu

Một mục tiêu của thiết kế quan hệ là giữ mỗi sự thật ở nơi thích hợp:

- **Họ tên học viên** phụ thuộc `student_id`: lưu trong `students`.
- **Tên khóa học** phụ thuộc `course_id`: lưu trong `courses`.
- **Ngày đăng ký, trạng thái, điểm** thuộc về sự kết hợp học viên–khóa (hoặc lượt học): lưu trong `enrollments`.

Nếu tạo một bảng phẳng:

```text
student_id | full_name | course_id | course_title | grade_percent
-----------+-----------+-----------+--------------+--------------
1          | An        | 10        | SQL cơ bản   | NULL
1          | An        | 20        | Mô hình ...  | 90
2          | Bình      | 10        | SQL cơ bản   | 85
```

ta có thể gặp:

1. **Bất thường cập nhật:** đổi tên khóa SQL phải sửa mọi hàng chứa tên khóa đó.
2. **Bất thường chèn:** không thể tạo một khóa học chưa có học viên nếu mọi hàng phải có cả hai đầu.
3. **Bất thường xóa:** xóa lượt đăng ký cuối cùng có thể làm mất luôn thông tin định nghĩa khóa.
4. **Dư thừa:** tên học viên lặp theo số khóa đăng ký.

Tách `students`, `courses`, `enrollments` giúp các phụ thuộc dữ liệu rõ ràng và tránh nhiều dạng bất thường theo trực giác của **chuẩn hóa**.

### 13.1. Phụ thuộc hàm trong mô hình một lần đăng ký

Với `PRIMARY KEY (student_id, course_id)`, ta kỳ vọng:

```text
student_id                 → full_name      (trong students)
course_id                  → course_title   (trong courses)
(student_id, course_id)    → enrolled_at, status, grade_percent
                             (trong enrollments)
```

Nếu chuyển sang mô hình cho phép **nhiều lượt học**, phụ thuộc ở dòng cuối sẽ **không còn đúng** nếu chỉ dùng hai cột: phải bổ sung `attempt_id`/`attempt_no` để định danh một lượt. Quy tắc dữ liệu phải thay đổi theo nghiệp vụ, không chỉ theo sở thích đặt khóa.

### 13.2. Không nhét thuộc tính không đúng phạm vi vào bảng liên kết

Ví dụ `student_birth_date` không thuộc từng lần đăng ký và nên ở `students`. Ngược lại, `enrolled_at` không có ý nghĩa riêng ở `students` nếu người học tham gia nhiều khóa vào những ngày khác nhau.

Một phép thử đơn giản: “Nếu An đổi tên, cần sửa một hàng hay tất cả các hàng đăng ký?” Nếu cần sửa nhiều hàng đăng ký, rất có thể dữ liệu đang bị lặp ở sai nơi.

## 14. Phân biệt M:N với các mô hình liên quan

### 14.1. Quan hệ M:N không nhất thiết có thuộc tính bổ sung

`article_tags(article_id, tag_id)` có thể chỉ cần hai khóa ngoại và khóa chính ghép, không cần `status` hay `created_at` nếu nghiệp vụ không cần. Đừng thêm trường chỉ vì một mẫu code quen thuộc.

### 14.2. Quan hệ tự liên kết M:N

Một người dùng có thể theo dõi nhiều người và được nhiều người theo dõi. Đây là M:N **giữa các hàng của cùng một bảng**:

```sql
CREATE TABLE app_accounts (
    account_id BIGINT PRIMARY KEY,
    screen_name TEXT NOT NULL
);

CREATE TABLE account_follows (
    follower_id BIGINT NOT NULL
                REFERENCES app_accounts(account_id),
    followed_id BIGINT NOT NULL
                REFERENCES app_accounts(account_id),
    followed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (follower_id, followed_id),
    CHECK (follower_id <> followed_id)
);
```

Hai cột FK cùng trỏ đến `app_accounts` nhưng có **vai trò khác nhau**. Đổi chỗ chúng sẽ đảo chiều quan hệ. `(1,2)` nghĩa là tài khoản 1 theo dõi 2; không suy ra tài khoản 2 tự động theo dõi lại 1.

### 14.3. Quan hệ ba ngôi không luôn phân tách được thành ba M:N độc lập

Giả sử nghiệp vụ ghi “**giảng viên A dạy khóa X cho nhóm học viên G**”. Đây có thể là một **quan hệ ba ngôi (ternary relationship)** với ý nghĩa gắn đồng thời ba thực thể. Nếu tách thành ba bảng M:N độc lập (`teachers_courses`, `teachers_groups`, `courses_groups`), ta có thể tạo ra các bộ kết hợp không hề được phân công.

Khi cần bảo toàn chính xác *bộ ba*, một bảng như `teaching_assignments(teacher_id, course_id, group_id, ...)` với khóa và ràng buộc phù hợp có thể tốt hơn. Không có quy tắc rằng mọi quan hệ nhiều phía đều nên tách thành các M:N hai phía mà không mất ngữ nghĩa.

### 14.4. Bảng liên kết có thể trở thành thực thể nghiệp vụ độc lập

`enrollments` ban đầu chỉ ghi một cặp. Khi phát triển, nó có thể có:

- Số chứng nhận và trạng thái phê duyệt.
- Lịch sử thanh toán, hoàn phí.
- Nhiều lượt thi, điểm thành phần.
- Người phê duyệt, thời gian xác nhận.
- Quy tắc chuyển trạng thái và lưu trữ.

Khi đó, mô hình nên xem **lượt đăng ký** là thực thể có định danh và vòng đời, được liên kết với học viên và khóa học. Bảng vẫn thực hiện vai trò nối hai phía, nhưng **không còn chỉ là một bảng “hai cột ID”**.

## 15. Ứng dụng, API và mô hình nhiều–nhiều

Một API có thể trả về dữ liệu dạng danh sách:

```json
{
  "student_id": 1,
  "full_name": "An",
  "courses": [
    {"course_id": 10, "status": "active"},
    {"course_id": 20, "status": "completed"}
  ]
}
```

Điều này **không có nghĩa cơ sở dữ liệu bắt buộc lưu một mảng courses trong hàng students**. API có thể ghép từ ba bảng rồi trả về JSON. **Mô hình lưu trữ và mô hình trình bày cho client có thể khác nhau**.

Một số lưu ý khi xây API:

- **Thêm liên kết:** gọi thao tác có tham số `student_id`, `course_id`, kiểm tra quyền và xử lý xung đột khóa.
- **Liệt kê liên kết:** đọc từ bảng liên kết với `JOIN` và lọc trạng thái đúng yêu cầu; phân trang nếu danh sách dài.
- **Gỡ liên kết:** phân biệt xóa vật lý với cập nhật `cancelled`/thu hồi.
- **Thêm hàng loạt:** cần quyết định toàn bộ lô phải thành công cùng nhau hay có thể chấp nhận kết quả từng phần; dùng transaction khi cần nguyên tử.
- **Kiểm tra quyền:** chỉ tồn tại FK không có nghĩa học viên được phép tự đăng ký mọi khóa; quyền truy cập và điều kiện khóa học nằm ở tầng nghiệp vụ/DBMS tùy thiết kế.

Khi dùng ORM (Object–Relational Mapping), khai báo quan hệ `many-to-many` có thể khiến framework tự tạo bảng liên kết. Vẫn phải **kiểm tra lược đồ thật**: hai FK có `NOT NULL` không, có `UNIQUE` hoặc PK theo cặp không, hành vi xóa ra sao, có chỉ mục chiều ngược và bảng có đủ cột cho trạng thái liên kết không. Không nên mặc định ORM đã chọn đúng mọi quy tắc nghiệp vụ.

## 16. Nhiều–nhiều trong cơ sở dữ liệu phân tán

Bảng liên kết đặc biệt thuận tiện khi các bảng liên quan nằm trong cùng DBMS có transaction và FK. Khi dữ liệu được **phân mảnh (sharding)** qua nhiều nút hoặc nhiều dịch vụ độc lập, liên kết logic vẫn là M:N nhưng việc duy trì toàn vẹn có thể khó hơn:

- Một học viên có thể nằm ở shard theo `student_id`, khóa học theo `course_id`.
- Truy vấn “các học viên của khóa 10” có thể phải truy cập nhiều shard nếu bảng liên kết được phân phối theo học viên.
- Ràng buộc FK toàn cục hoặc transaction xuyên shard không phải DBMS nào cũng hỗ trợ như một DBMS quan hệ đơn nút.
- Có thể cần read model/đường truy vấn phụ, cơ chế đồng bộ dữ liệu và đối soát.

**Không phải cứ gặp M:N là phải sharding hoặc dùng NoSQL.** Với phần lớn hệ thống cơ bản, mô hình ba bảng quan hệ rõ ràng và chỉ mục phù hợp là điểm xuất phát hợp lý. Khi có số liệu thực tế về tải, dung lượng, độ trễ và yêu cầu nhất quán, mới cân nhắc kiến trúc phân tán.

## 17. Những lỗi thiết kế thường gặp

| Nhầm lẫn | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đặt `course_id` duy nhất trong bảng `students` | Một học viên chỉ biểu diễn được một khóa thuận tiện | Tạo `enrollments` cho M:N |
| Đặt `student_id` duy nhất trong bảng `courses` | Một khóa chỉ có một học viên | Dùng bảng liên kết |
| Lưu `"10,20,30"` trong một cột | Khó FK, đếm, lọc, cập nhật | Lưu một cặp trên mỗi hàng liên kết |
| Có hai FK nhưng không có PK/`UNIQUE` theo cặp | Có thể xuất hiện quan hệ trùng | Khóa ghép hoặc ID riêng cộng `UNIQUE` nghiệp vụ |
| Đặt `UNIQUE(student_id)` riêng | Mỗi học viên chỉ đăng ký được một khóa | Dùng `UNIQUE(student_id, course_id)` theo đúng cặp |
| Đặt `UNIQUE(course_id)` riêng | Một khóa chỉ có một học viên | Không ràng buộc mỗi phía thành duy nhất độc lập |
| Lưu `full_name` và `course_title` trong mỗi liên kết | Dư thừa, dễ sai khi đổi tên | Lấy từ bảng gốc bằng `JOIN` |
| Lưu `grade_percent` trong bảng `students` | Một học viên có nhiều điểm theo khóa | Đặt thuộc tính ở liên kết/lượt học |
| Chỉ dùng `COUNT(*)` sau `LEFT JOIN` | Đếm người/khóa không có liên kết thành 1 | Đếm khóa không `NULL` của bảng liên kết |
| Đặt điều kiện bảng phải vào `WHERE` khi cần giữ hàng rỗng | Vô tình loại hàng không có liên kết | Đặt điều kiện lọc phù hợp vào `ON` |
| Dùng kiểm tra tồn tại trong ứng dụng thay cho unique key | Hai request đồng thời có thể ghi trùng | Dùng PK/`UNIQUE` ở DBMS |
| `ON DELETE CASCADE` mọi nơi | Có thể mất lịch sử liên kết quan trọng | Chọn chính sách xóa theo vòng đời |
| Dùng PK cặp nhưng lại muốn lưu nhiều lượt học cùng khóa | Không lưu được lịch sử học lại | Thêm định danh lượt/phiên bản phù hợp |
| Chỉ có FK là đủ để giới hạn chỗ học | FK không đếm các hàng khác | Dùng transaction/điều phối quota |
| Thêm index cho mọi cột | Tốn lưu trữ và tăng chi phí ghi | Đo truy vấn rồi chọn chỉ mục cần thiết |

## 18. Bài thực hành: thiết kế và truy vấn quan hệ M:N

Dùng ba bảng và dữ liệu ở mục 4–5. Những bài làm thay đổi dữ liệu nên thực hiện trong transaction và `ROLLBACK` để giữ trạng thái mẫu cho các bài còn lại.

### Bài 1 — Nhận diện M:N

Một ứng dụng có:

- Một tác giả viết nhiều sách; một sách có nhiều tác giả.
- Một phòng họp có nhiều đặt lịch theo thời gian; mỗi đặt lịch chỉ dùng một phòng.
- Một nhân viên tham gia nhiều dự án; một dự án có nhiều nhân viên.

Hãy phân loại từng quan hệ và đề xuất tên bảng liên kết cho những quan hệ M:N.

**Gợi ý:** tác giả–sách và nhân viên–dự án là M:N; đặt lịch–phòng trong mô tả là N:1 từ lượt đặt lịch đến phòng. Có thể chọn `book_authors` và `project_members`, còn `room_bookings` mang FK `room_id`.

### Bài 2 — Thiết kế bảng liên kết cho tác giả–sách

Yêu cầu: mỗi tác giả–sách có tối đa một liên kết; cần lưu **thứ tự tên tác giả** trên một cuốn sách. Đề xuất DDL `authors`, `books`, `book_authors` với khóa ghép và cột `author_order`.

**Gợi ý:** `author_order` thuộc mối liên kết vì cùng một tác giả có thể đứng đầu trong sách này, thứ hai trong sách khác. Nếu thứ tự không được trùng trong cùng một sách, cần ràng buộc thích hợp như `UNIQUE(book_id, author_order)` và `CHECK(author_order > 0)`.

### Bài 3 — Truy vấn khóa học của Bình

Viết `SELECT` lấy tên khóa, trạng thái của `student_id = 2`, sắp theo `course_id`.

**Đáp án:**

```sql
SELECT c.course_title, e.status
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 2
ORDER BY c.course_id;
```

Kết quả: `SQL cơ bản / completed` và `Giao dịch và khóa / active`.

### Bài 4 — Đếm số liên kết kể cả không có

Viết một truy vấn đưa ra **tất cả học viên** và số khóa của họ; một truy vấn đưa ra **tất cả khóa** và số học viên đăng ký. Giải thích tại sao phải dùng `LEFT JOIN` và `COUNT(e.course_id)` hoặc `COUNT(e.student_id)`.

**Đáp án từ dữ liệu mẫu:** học viên An = 2, Bình = 2, Chi = 0; khóa 10 = 2, khóa 20 = 1, khóa 30 = 1, khóa 40 = 0.

### Bài 5 — Dự đoán lỗi ràng buộc

Câu nào bị DBMS từ chối và vì sao?

```sql
-- Thử từng lệnh trong transaction riêng:
INSERT INTO enrollments (student_id, course_id)
VALUES (1, 10);

INSERT INTO enrollments (student_id, course_id)
VALUES (999, 10);

INSERT INTO enrollments (student_id, course_id)
VALUES (1, 999);

INSERT INTO enrollments (student_id, course_id)
VALUES (NULL, 10);
```

**Đáp án:** lệnh 1 trùng PK cặp; lệnh 2 và 3 vi phạm FK ở phía học viên/khóa; lệnh 4 vi phạm `NOT NULL`/PK. Nếu chạy nhiều câu lỗi trong một transaction PostgreSQL, cần rollback hoặc savepoint đúng cách trước khi thử câu tiếp theo; các lệnh ở trên là những ca kiểm tra **độc lập**, không phải một script thực thi liên tục.

### Bài 6 — Thêm một đăng ký nhưng không ghi trùng

Viết lệnh chèn `(1, 10)` mà không tạo trùng hàng khi cặp đã tồn tại; quan sát `RETURNING`.

**Gợi ý:** `INSERT ... ON CONFLICT (student_id, course_id) DO NOTHING RETURNING ...`. Nếu cặp có trạng thái `cancelled`, hãy giải thích vì sao “bỏ qua” có thể chưa đáp ứng yêu cầu đăng ký lại.

### Bài 7 — Lịch sử học lại

Học viên 1 hoàn tất khóa 10, rồi học lại trong năm sau. Thiết kế bảng cho phép lưu cả hai lượt và ngăn hai lượt cùng mang `attempt_no = 1`. Nếu mỗi cặp chỉ được có một lượt `active`, hãy bổ sung cách kiểm soát.

**Gợi ý:** dùng `attempt_id`, `attempt_no` và `UNIQUE(student_id, course_id, attempt_no)`; PostgreSQL có partial unique index cho `status = 'active'`.

### Bài 8 — Lỗi lọc trạng thái sau `LEFT JOIN`

So sánh:

```sql
-- A: có thể loại khóa không có active.
SELECT c.course_id, COUNT(e.student_id)
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE e.status = 'active'
GROUP BY c.course_id
ORDER BY c.course_id;

-- B: giữ cả khóa có 0 active.
SELECT c.course_id, COUNT(e.student_id)
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
   AND e.status = 'active'
GROUP BY c.course_id
ORDER BY c.course_id;
```

**Đáp án:** A chỉ hiển thị khóa 10 và 30 (mỗi khóa 1); B hiển thị cả 10, 20, 30, 40 với số active tương ứng 1, 0, 1, 0.

### Bài 9 — Chọn index

Giả sử 80% truy vấn lấy học viên theo `course_id`, 20% lấy các khóa theo `student_id`. Với `PRIMARY KEY (student_id, course_id)`, nên cân nhắc chỉ mục nào? Vì sao không thể kết luận index sẽ được sử dụng chỉ từ dữ liệu 4 hàng?

**Gợi ý:** thử `(course_id, student_id)` và đo `EXPLAIN`/độ trễ trên dữ liệu giống sản xuất. Chỉ mục khóa chính đã hỗ trợ nhiều truy vấn theo `student_id`; kế hoạch phụ thuộc thống kê và chi phí quét.

### Bài 10 — Chính sách xóa và bảo vệ lịch sử

Một trường có yêu cầu lưu điểm 5 năm sau khi học viên tốt nghiệp. Có nên đặt `ON DELETE CASCADE` từ `students` sang `enrollments` không? Nếu tài khoản phải ngừng truy cập nhưng điểm vẫn cần lưu, đề xuất cách tổ chức dữ liệu/trạng thái.

**Tiêu chí:** không đồng nhất “khóa tài khoản” với “xóa lịch sử”; cần chính sách lưu giữ, phân quyền và xử lý dữ liệu cá nhân phù hợp, không chỉ thay một tùy chọn FK.

### Bài 11 — Từ yêu cầu ba thực thể đến bảng đúng

Trong hệ tổ chức sự kiện: một diễn giả trình bày một chủ đề ở một phiên cụ thể. Cùng diễn giả và chủ đề có thể xuất hiện ở nhiều phiên. Vì sao ba bảng đôi `speakers_topics`, `topics_sessions`, `speakers_sessions` không đủ để khẳng định **bộ ba** cụ thể đã được phân công?

**Gợi ý:** cần một bảng gắn cả ba khóa hoặc một thực thể phân công phiên có định danh; ba liên kết từng cặp có thể tạo bộ ba giả khi JOIN.

### Bài 12 — Giải thích một lược đồ trước khi triển khai

Bạn nhận lược đồ:

```sql
CREATE TABLE project_members (
    project_id BIGINT NOT NULL,
    employee_id BIGINT NOT NULL,
    role_name TEXT NOT NULL,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (project_id, employee_id)
);
```

Hãy chỉ ra những ràng buộc còn thiếu, khi nào `role_name` ở bảng liên kết là hợp lý, và cách đổi nếu một nhân viên có thể giữ **nhiều vai trò đồng thời trong cùng dự án**.

**Gợi ý:** cần FK đến `projects` và `employees`. Với một vai trò mỗi cặp, `role_name` có thể nằm ở liên kết. Với nhiều vai trò mỗi cặp, khóa `(project_id, employee_id)` không cho nhiều hàng; phải định nghĩa thêm thực thể vai trò/khóa phù hợp và tránh tạo hai vai trò trùng.

## 19. Checklist khi ánh xạ quan hệ M:N

Trước khi chốt schema, hãy trả lời:

- [ ] Một thực thể phía A có thể liên hệ với nhiều thực thể phía B, **và ngược lại**?
- [ ] Giới hạn tối thiểu mỗi phía là 0 hay 1? Có yêu cầu nghiệp vụ bắt buộc tham gia không?
- [ ] Một hàng liên kết biểu diễn **quan hệ đang tồn tại**, một lượt thực hiện hay một sự kiện lịch sử?
- [ ] Có những thuộc tính như ngày bắt đầu, trạng thái, điểm, vai trò **thuộc riêng mối liên kết**?
- [ ] Hai FK có cùng kiểu/phạm vi khóa với bảng đích và có `NOT NULL` đúng yêu cầu?
- [ ] Khóa chính ghép có đủ không? Nếu dùng ID thay thế, đã thêm unique key nghiệp vụ chưa?
- [ ] Có được phép lặp cùng cặp theo thời gian, phiên bản hoặc vai trò không? Nếu có, khóa nào định danh từng lần?
- [ ] Chính sách xóa là `RESTRICT`, `CASCADE`, soft delete hay lưu sự kiện? Tác động đến lịch sử là gì?
- [ ] Các câu đọc quan trọng cần đi từ A sang B, B sang A hay tổng hợp toàn hệ?
- [ ] Đã xem xét chỉ mục **chiều ngược** của khóa ghép và đo kế hoạch thực thi?
- [ ] Các giới hạn nhiều hàng như quota hoặc tối đa N liên kết có **transaction/điều phối đồng thời** phù hợp không?
- [ ] Có bài thử cho không liên kết, một liên kết, nhiều liên kết, trùng cặp, FK không tồn tại và ghi đồng thời không?

## 20. Tổng kết

Một quan hệ **M:N** xuất hiện khi nhiều bản ghi ở phía thứ nhất có thể kết nối với nhiều bản ghi ở phía thứ hai. Trong mô hình quan hệ, **bảng liên kết** chuyển quan hệ này thành **hai quan hệ 1:N**: mỗi hàng liên kết chứa khóa tham chiếu đến một thực thể ở mỗi phía.

Bốn nguyên tắc quan trọng nhất:

1. **Tách thông tin thực thể khỏi thông tin của liên kết.** Tên học viên ở `students`, tên khóa học ở `courses`, trạng thái/điểm của lần đăng ký ở `enrollments`.
2. **Bảo vệ tính toàn vẹn bằng hai khóa ngoại và một quy tắc duy nhất phù hợp.** PK ghép `(student_id, course_id)` hoặc ID thay thế cộng `UNIQUE` là hai lựa chọn phổ biến cho mô hình một quan hệ mỗi cặp.
3. **Chọn khóa theo ý nghĩa nghiệp vụ.** Nếu có nhiều lượt học, quan hệ hiện tại và lịch sử là những đối tượng khác nhau; đừng để khóa ghép ngăn mất dữ liệu cần lưu.
4. **Thiết kế cả đường đọc và đường ghi.** `JOIN`, `LEFT JOIN`, `COUNT`, `NOT EXISTS`, chỉ mục hai chiều, transaction và xử lý xung đột đều là phần của một ánh xạ M:N có thể vận hành.

Câu hỏi quyết định không phải “có nên thêm một bảng trung gian cho đủ ba bảng?”, mà là **“mỗi hàng liên kết đại diện cho sự thật nào, tính duy nhất của sự thật ấy được xác định thế nào, và DBMS bảo vệ nó ra sao khi dữ liệu cùng thay đổi?”**. Khi trả lời rõ, ta có thể chuyển sơ đồ ER thành thiết kế quan hệ chính xác, có khả năng truy vấn và mở rộng mà không đánh đổi vô thức tính toàn vẹn.
